#!/usr/bin/env python3
"""T2P: turn every triangle of a .glb into Roblox parts.

Usage: python3 t2p.py in.glb out.rbxmx [--thickness 0.02] [--raw] [--stud-m 0.28] [--unanchored]

Triangles that lie on the same flat face are merged first, and the face is rebuilt from as few parts
as possible: a rectangular face (a window pillar, a door panel) is one rotated Part. Otherwise rectangles
become Parts and the leftover triangles become two right-angle WedgeParts each (one if the triangle
already has a right angle). --raw skips the smart slicing: every flat face is triangulated and every
triangle becomes wedges (classic triangle-to-wedges).
Every piece is --thickness studs thick with its outer face on the original surface. At convex
edges each plate stops where its inner corner meets the bisector of the two faces, so plates never
overlap (no z-fighting); this leaves a hairline notch of about --thickness along outside edges.
Output: one Model holding a Model per mesh part, named after it. Open it in Studio with Insert from File.
"""
import argparse
import numpy as np
import rbxcommon as rc


def rectangle_pairs(tris, tol=1e-4):
    """Greedily pair adjacent coplanar triangles that form a rectangle. Returns (pairs, singles)."""
    V, F = rc.weld(tris)
    n, area = rc.tri_normals(tris)
    edge_owner = {}
    for t, f in enumerate(F):
        for k in range(3):
            e = tuple(sorted((f[k], f[(k + 1) % 3])))
            edge_owner.setdefault(e, []).append(t)
    used = np.zeros(len(F), bool)
    pairs = []
    order = np.argsort(-area)
    for t in order:
        if used[t] or not np.isfinite(n[t]).all():
            continue
        f = F[t]
        # the diagonal of a rectangle split in two is each triangle's longest edge
        k = max(range(3), key=lambda k: np.sum((V[f[(k + 1) % 3]] - V[f[k]]) ** 2))
        e = tuple(sorted((f[k], f[(k + 1) % 3])))
        for o in edge_owner.get(e, []):
            if o == t or used[o] or abs(n[t] @ n[o] - 1) > tol:
                continue
            quad = list(dict.fromkeys(list(f) + list(F[o])))
            if len(quad) != 4:
                continue
            apex_t = [v for v in f if v not in e][0]
            apex_o = [v for v in F[o] if v not in e][0]
            pa, pb, p1, p2 = V[e[0]], V[e[1]], V[apex_t], V[apex_o]
            # rectangle: both apexes have right angles and the diagonals bisect each other
            if (abs(np.dot(pa - p1, pb - p1)) < tol * max(1e-9, np.linalg.norm(pa - p1) * np.linalg.norm(pb - p1))
                    and np.allclose((pa + pb) / 2, (p1 + p2) / 2, atol=1e-5)):
                used[t] = used[o] = True
                pairs.append((p1, pa, p2, pb, n[t]))
                break
    singles = np.nonzero(~used)[0]
    return pairs, singles


def rect_part(p1, pa, p2, pb, normal, thickness):
    """Thin Part covering rectangle p1-pa-p2-pb (p1 and p2 opposite corners), outer face on the plane."""
    ex, ez = pa - p1, pb - p1
    sx, sz = np.linalg.norm(ex), np.linalg.norm(ez)
    X, Z = ex / sx, ez / sz
    Y = np.cross(Z, X)
    if Y @ normal < 0:
        Y = -Y
    R = np.column_stack([X, Y, np.cross(X, Y)])
    pos = (p1 + p2) / 2 - normal * (thickness / 2)
    return pos, R, np.array([sx, thickness, sz])


def convert(parts, mats, thickness=0.02, merge=True, anchored=True, name="T2P"):
    import panels
    root = rc.model(name)
    stats = {"WedgePart": 0, "Part": 0}
    for p in parts:
        grp = rc.model(p.name, pivot=p.pivot if p.name.startswith("wheel") else None)
        for cls, pos, R, size, m in panels.build(p.tris, thickness, merge, p.mat_ids):
            grp.children.append(rc.part(f"{p.name}_{'tri' if cls == 'WedgePart' else 'panel'}", pos, R, size,
                                        mats[m], cls=cls, anchored=anchored))
            stats[cls] += 1
        if grp.children:
            root.children.append(grp)
    return root, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--thickness", type=float, default=0.02, help="studs (default 0.02)")
    ap.add_argument("--raw", action="store_true", help="classic: triangulate every flat face, every triangle as wedges")
    ap.add_argument("--stud-m", type=float, default=rc.STUD_M)
    ap.add_argument("--unanchored", action="store_true")
    a = ap.parse_args()
    parts, mats = rc.load_glb(a.src, a.stud_m)
    import os
    root, st = convert(parts, mats, a.thickness, not a.raw, not a.unanchored,
                       os.path.splitext(os.path.basename(a.dst))[0])
    dropped, unresolved = rc.resolve_fights(root)
    rc.write_rbxmx(root, a.dst)
    print(f"{a.dst}: {rc.count_parts(root)} parts ({st['WedgePart']} WedgeParts + {st['Part']} Parts built, "
          f"{dropped} microscopic overlapping pieces removed) from {sum(len(p.tris) for p in parts)} triangles "
          f"in {len(parts)} mesh parts")
    if unresolved:
        raise SystemExit(f"error: {unresolved} overlapping faces between larger parts remain")


if __name__ == "__main__":
    main()
