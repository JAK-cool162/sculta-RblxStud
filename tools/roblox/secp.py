#!/usr/bin/env python3
"""SecP: turn the pieces of a .glb that Roblox can build natively into real Parts; keep the rest as mesh.

Usage: python3 secp.py in.glb out.rbxmx [--meshes out_meshes.glb] [--max-panels 100] [--thickness 0.02]
                       [--stud-m 0.28] [--unanchored]

Every mesh part is split into its separate closed pieces (shells). Each shell is tested, in order, for:
  box      -> Part (Block), any rotation
  sphere   -> Part (Ball)
  cylinder -> Part (Cylinder), any axis (Roblox cylinders are smooth, so faceted ones become round)
  straight prism (a flat shape pushed straight along one axis: wedges, triangular or any-polygon slabs)
           -> its cap is sliced into the fewest rotated rectangles and wedges, each the prism's full height
Anything else that has flat faces is rebuilt from thin rotated panels (as T2P does, so a window pillar is
one rotated Part) when that takes at most --max-panels parts. Faceted curves (tyres, tori, round holes:
faces pointing in many directions) and anything over the limit have no good native equivalent and are
written to --meshes (default: <out>_meshes.glb). Use a large --max-panels (e.g. 5000) to panel a whole
car body while its wheels stay mesh. Import that file
with Studio's Import 3D using "Insert Using Scene Position" and it lands exactly on the native parts.
"""
import argparse
import os
import numpy as np
import rbxcommon as rc
import t2p

TOL_DIR = 1e-4  # normal parallel / perpendicular tolerance (cosine)
TOL_LEN = 1e-4  # studs


def _dir_clusters(n, area):
    """Group unit normals by direction. Returns list of (unit_dir, total_area, member indices)."""
    clusters = []
    for i in np.argsort(-area):
        for c in clusters:
            if n[i] @ c[0] > 1 - TOL_DIR:
                c[1] += area[i]
                c[2].append(i)
                break
        else:
            clusters.append([n[i].copy(), area[i], [i]])
    return clusters


def as_box(tris, V, n, area, vol):
    cl = _dir_clusters(n, area)
    if len(cl) != 6 or len(V) != 8:
        return None
    axes = []
    for d, _, _ in cl:
        if not any(abs(d @ a) > 1 - TOL_DIR for a in axes):
            axes.append(d)
    if len(axes) != 3 or max(abs(axes[0] @ axes[1]), abs(axes[0] @ axes[2]), abs(axes[1] @ axes[2])) > TOL_DIR:
        return None
    R = rc.right_handed(np.column_stack(axes))
    loc = V @ R
    lo, hi = loc.min(0), loc.max(0)
    size = hi - lo
    if abs(np.prod(size) - vol) > 1e-3 * max(vol, 1e-9):
        return None
    return dict(kind="Block", pos=R @ ((lo + hi) / 2), R=R, size=size)


def as_ball(tris, V, n, area, vol):
    if len(V) < 20:
        return None
    c = V.mean(0)
    r = np.linalg.norm(V - c, axis=1)
    if r.std() > 0.01 * r.mean():
        return None
    rm = r.mean()
    if abs(vol - 4 / 3 * np.pi * rm ** 3) > 0.12 * vol:  # faceted spheres are a little smaller
        return None
    return dict(kind="Ball", pos=c, R=np.eye(3), size=np.full(3, 2 * rm))


def as_cylinder(tris, V, n, area, vol):
    cl = _dir_clusters(n, area)
    caps = [(d, a) for d, a, _ in cl if any(d @ e < -1 + TOL_DIR and abs(a - ae) < 1e-3 * a for e, ae, _ in cl)]
    for axis, cap_area in sorted(caps, key=lambda x: -x[1]):
        if axis[np.argmax(np.abs(axis))] < 0:
            continue  # each cap pair once, positive axis
        side = [d for d, a, _ in cl if abs(d @ axis) < 1 - TOL_DIR]
        if len(side) < 12 or any(abs(d @ axis) > TOL_DIR for d in side):
            continue
        h = V @ axis
        levels = np.unique(np.round(h / TOL_LEN))
        if len(levels) != 2:
            continue
        mid = (h.min() + h.max()) / 2
        c = V.mean(0)
        c = c - axis * (c @ axis - mid)
        radial = V - c - np.outer(V @ axis - c @ axis, axis)
        r = np.linalg.norm(radial, axis=1)
        rim = r > 1e-6 * max(r.max(), 1e-12)  # caps may fan out from a centre point on the axis
        if rim.sum() < 24 or (~rim).sum() > 2:
            continue
        r = r[rim]
        if r.std() > 0.005 * r.mean():
            continue
        height = h.max() - h.min()
        nseg = int(rim.sum()) // 2
        poly_area = 0.5 * nseg * r.mean() ** 2 * np.sin(2 * np.pi / nseg)
        if abs(poly_area * height - vol) > 0.01 * vol:
            continue  # hollow tube or something with extra inside
        # Roblox cylinders run along the part's X axis
        X = axis
        Y = np.cross(X, [0, 1, 0] if abs(X[1]) < 0.9 else [1, 0, 0])
        Y /= np.linalg.norm(Y)
        R = np.column_stack([X, Y, np.cross(X, Y)])
        return dict(kind="Cylinder", pos=c, R=R, size=np.array([height, 2 * r.mean(), 2 * r.mean()]))
    return None


def as_prism(tris, V, n, area, vol):
    """Right prism along some cap normal. Returns cap triangles (bottom cap) and the height."""
    cl = _dir_clusters(n, area)
    for d, a, members in sorted(cl, key=lambda c: -c[1]):
        opp = [c for c in cl if c[0] @ d < -1 + TOL_DIR]
        if not opp or abs(opp[0][1] - a) > 1e-3 * a:
            continue
        if any(TOL_DIR < abs(c[0] @ d) < 1 - TOL_DIR for c in cl):
            continue
        h = V @ d
        levels = np.unique(np.round(h / TOL_LEN))
        if len(levels) != 2:
            continue
        height = h.max() - h.min()
        if abs(a * height - vol) > 1e-3 * vol:
            continue  # caps must be the full cross-section (no holes, nothing inside)
        cap = tris[members]  # top cap (normal +d)
        return dict(kind="Prism", cap=cap, axis=d, height=height)
    return None


def prism_parts(pr, mat, name, anchored):
    """Fill a right prism with the fewest Parts/WedgeParts: its cap is sliced like a T2P face, and every
    piece runs the full height of the prism, so the result is solid."""
    import panels
    return [rc.part(name, pos, R, size, mat, cls=cls, anchored=anchored)
            for cls, pos, R, size, _ in panels.build(pr["cap"], pr["height"])]


def is_curved(tris, mat_ids=None):
    """A faceted curve (tyre, torus, round hole...) rather than a flat-faced shape: its faces point in at least
    24 directions and at least 30% of its flat faces point somewhere new. Such pieces stay MeshParts."""
    import panels
    V, F = rc.weld(tris)
    n, area = rc.tri_normals(V[F])
    ok = area > 1e-12
    n = np.nan_to_num(n)
    d = np.einsum("ij,ij->i", n, V[F[:, 0]])
    reg, _ = panels._regions(V, F, n, d, True, np.zeros(len(F), int) if mat_ids is None else mat_ids)
    dirs = len(np.unique(np.round(n[ok] * 60).astype(int), axis=0))
    faces = len(np.unique(reg[ok]))
    return dirs >= 24 and dirs >= 0.3 * faces


def classify(tris):
    V, _ = rc.weld(tris)
    n, area = rc.tri_normals(tris)
    ok = area > 1e-12
    tris, n, area = tris[ok], n[ok], area[ok]
    vol = rc.signed_volume(tris)
    if vol <= 1e-9:
        return None
    for test in (as_box, as_ball, as_cylinder, as_prism):
        r = test(tris, V, n, area, vol)
        if r is not None:
            return r
    return None


def convert(parts, mats, anchored=True, name="SecP", max_panels=100, thickness=0.02):
    import panels
    root = rc.model(name)
    leftovers = []
    stats = {"Block": 0, "Ball": 0, "Cylinder": 0, "Prism": 0, "Panels": 0, "mesh": 0}
    for p in parts:
        grp = rc.model(p.name, pivot=p.pivot if p.name.startswith("wheel") else None)
        keep = np.zeros(len(p.tris), bool)
        for sh in rc.shells(p.tris):
            mids = np.unique(p.mat_ids[sh])
            r = classify(p.tris[sh]) if len(mids) == 1 else None
            if r is None:
                # no native shape: thin panels if it is flat-faced and stays small, otherwise a MeshPart
                flat = max_panels > 0 and not is_curved(p.tris[sh], p.mat_ids[sh])
                pan = panels.build(p.tris[sh], thickness, True, p.mat_ids[sh]) if flat else []
                if 0 < len(pan) <= max_panels:
                    grp.children += [rc.part(f"{p.name}_panel", pos, R, size, mats[m], cls=cls, anchored=anchored)
                                     for cls, pos, R, size, m in pan]
                    stats["Panels"] += 1
                else:
                    keep[sh] = True
                    stats["mesh"] += 1
                continue
            mat = mats[mids[0]]
            stats[r["kind"]] += 1
            if r["kind"] == "Prism":
                grp.children += prism_parts(r, mat, p.name, anchored)
            else:
                grp.children.append(rc.part(p.name, r["pos"], r["R"], r["size"], mat, shape=r["kind"],
                                            anchored=anchored))
        if grp.children:
            root.children.append(grp)
        if keep.any():
            leftovers.append((p.name, p.pivot, p.tris[keep], p.mat_ids[keep]))
    return root, leftovers, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--meshes", help="where to write the pieces kept as mesh (default <out>_meshes.glb)")
    ap.add_argument("--max-panels", type=int, default=100,
                    help="largest number of panel parts a non-primitive piece may become before it is kept as "
                         "mesh instead (default 100; 0 keeps every such piece as mesh)")
    ap.add_argument("--thickness", type=float, default=0.02, help="panel thickness in studs (default 0.02)")
    ap.add_argument("--stud-m", type=float, default=rc.STUD_M)
    ap.add_argument("--unanchored", action="store_true")
    a = ap.parse_args()
    parts, mats = rc.load_glb(a.src, a.stud_m)
    base = os.path.splitext(a.dst)[0]
    root, leftovers, st = convert(parts, mats, not a.unanchored, os.path.basename(base), a.max_panels, a.thickness)
    dropped, unresolved = rc.resolve_fights(root)
    if unresolved:
        raise SystemExit(f"error: {unresolved} overlapping faces between larger parts remain")
    rc.write_rbxmx(root, a.dst)
    meshes = a.meshes or base + "_meshes.glb"
    if leftovers:
        rc.write_glb(meshes, leftovers, mats, a.stud_m)
    elif os.path.exists(meshes):
        os.remove(meshes)
    native = st["Block"] + st["Ball"] + st["Cylinder"] + st["Prism"]
    print(f"{a.dst}: {rc.count_parts(root)} native parts from {native} primitive pieces "
          f"(Block {st['Block']}, Ball {st['Ball']}, Cylinder {st['Cylinder']}, Prism {st['Prism']}) "
          f"and {st['Panels']} paneled pieces; {st['mesh']} pieces kept as mesh"
          + (f" -> {meshes} ({', '.join(n for n, *_ in leftovers)})" if leftovers else "")
          + (f"; {dropped} microscopic overlapping pieces removed" if dropped else ""))


if __name__ == "__main__":
    main()
