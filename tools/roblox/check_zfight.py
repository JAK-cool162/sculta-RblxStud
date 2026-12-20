#!/usr/bin/env python3
"""Report z-fighting between parts in a .glb or an .rbxmx (Roblox model) file.

Usage: python3 check_zfight.py FILE [FILE ...] [--meshes extra.glb ...] [--strict] [--stud-m 0.28]

Two faces from different parts are compared when they lie in the same plane and overlap with real area
(sharing only an edge or a corner does not count):
  visible z-fight  - they face the same way, or one uses a double-sided material: the renderer draws both
                     on the same spot and they flicker. Always a failure.
  touching         - they face opposite ways, pressed together (a lamp in its recess, two stacked bricks).
                     Neither is ever drawn over the other, so this cannot flicker. A failure only with --strict.
For .glb files each mesh node is a part. For .rbxmx files each Part/WedgePart is a part, rebuilt from its
CFrame, size and shape; --meshes adds the MeshPart .glb that goes with it (as written by SecP).
Exits 1 on any visible z-fight (or any touching face with --strict). Needs numpy.
"""
import argparse
import sys
from collections import defaultdict

import numpy as np
import rbxcommon as rc

COS = 1 - 1e-4
DIST = 1e-4  # studs for .rbxmx, model units for .glb


def double_sided_glb(path):
    j, _ = rc._glb_chunks(path)
    return [bool(m.get("doubleSided")) for m in j.get("materials", [])]


def load_faces(path, extra, stud_m):
    if path.lower().endswith(".rbxmx"):
        import preview
        T, pid, names = [], [], []
        for k, (cls, name, pos, R, size, shape, color, tr, mtok) in enumerate(preview.read_rbxmx(path)):
            inst = rc.Inst(cls, name, props=[("cframe", "CFrame", (pos, R)), ("Vector3", "size", size),
                                             ("token", "shape", shape)])
            t = rc.part_triangles(inst)
            T.append(t)
            pid.append(np.full(len(t), k))
            names.append(f"{name}#{k}")
        ds = [np.zeros(sum(len(t) for t in T), bool)]
        T = [np.concatenate(T)]
        pid = [np.concatenate(pid)]
    else:
        T, pid, ds, names = [], [], [], []
        extra = [path] + list(extra)
    for g in extra:
        parts, mats = rc.load_glb(g, stud_m)
        dsm = double_sided_glb(g) + [False]
        base = len(names)
        for i, p in enumerate(parts):
            T.append(p.tris)
            pid.append(np.full(len(p.tris), base + i))
            ds.append(np.array([dsm[m] if m < len(dsm) else False for m in p.mat_ids], bool))
            names.append(p.name)
    return np.concatenate(T), np.concatenate(pid), np.concatenate(ds), names


def _keys(x, q):
    """Bucket keys for a value, doubled near a bucket boundary so near-equal values always meet."""
    f = x / q
    r = np.round(f)
    out = {int(r)}
    if abs(f - r) > 0.5 - 1e-3:
        out.add(int(r + np.sign(f - r)))
    return out


def _separated(A, B, eps=1e-5):
    """2D triangles: True if a separating axis exists (touching along an edge or a point counts)."""
    for P in (A, B):
        for i in range(3):
            e = P[(i + 1) % 3] - P[i]
            ax = np.array([-e[1], e[0]])
            ln = np.linalg.norm(ax)
            if ln < 1e-15:
                continue
            ax /= ln
            pa, pb = A @ ax, B @ ax
            if pa.max() <= pb.min() + eps or pb.max() <= pa.min() + eps:
                return True
    return False


def check(T, pid, ds):
    n, area = rc.tri_normals(T)
    ok = area > 1e-10
    idx = np.nonzero(ok)[0]
    n = n[ok]
    d = np.einsum("ij,ij->i", n, T[ok, 0])
    # canonical orientation so opposite-facing coplanar faces share buckets
    flip = (n[:, 0] < -1e-9) | ((np.abs(n[:, 0]) <= 1e-9) & ((n[:, 1] < -1e-9) | ((np.abs(n[:, 1]) <= 1e-9) & (n[:, 2] < 0))))
    cn = np.where(flip[:, None], -n, n)
    cd = np.where(flip, -d, d)
    buckets = defaultdict(list)
    for k in range(len(idx)):
        for kx in _keys(cn[k, 0], 1e-3):
            for ky in _keys(cn[k, 1], 1e-3):
                for kz in _keys(cn[k, 2], 1e-3):
                    for kd in _keys(cd[k], 1e-3):
                        buckets[(kx, ky, kz, kd)].append(k)
    seen = set()
    visible, touching = [], []
    Ti, P_id, DS = T[idx], pid[idx], ds[idx]
    for members in buckets.values():
        if len(members) < 2:
            continue
        m = np.array(members)
        if len(np.unique(P_id[m])) < 2:
            continue
        ax = int(np.argmax(np.abs(cn[m[0]])))
        keep = [q for q in range(3) if q != ax]
        B = Ti[m][:, :, keep]
        lo, hi = B.min(1), B.max(1)
        for s0 in range(0, len(m), 256):
            rows = np.arange(s0, min(len(m), s0 + 256))
            cond = (P_id[m][rows, None] < P_id[m][None, :])
            cond &= np.all(lo[rows, None] < hi[None, :] - 1e-5, axis=2) & np.all(lo[None, :] < hi[rows, None] - 1e-5, axis=2)
            ra, rb = np.nonzero(cond)
            if len(ra) == 0:
                continue
            a_, b_ = m[rows[ra]], m[rb]
            dot = np.einsum("ij,ij->i", n[a_], n[b_])
            okp = np.abs(dot) >= COS
            dist_ab = np.abs(np.einsum("ikj,ij->ik", Ti[b_] - Ti[a_][:, :1], n[a_])).max(1)
            dist_ba = np.abs(np.einsum("ikj,ij->ik", Ti[a_] - Ti[b_][:, :1], n[b_])).max(1)
            okp &= (dist_ab <= DIST) & (dist_ba <= DIST)
            for a1, b1, dt in zip(a_[okp], b_[okp], dot[okp]):
                if (a1, b1) in seen:
                    continue
                seen.add((a1, b1))
                if _separated(Ti[a1][:, keep], Ti[b1][:, keep]):
                    continue
                rec = (int(P_id[a1]), int(P_id[b1]), Ti[a1].mean(0))
                (visible if dt > 0 or DS[a1] or DS[b1] else touching).append(rec)
    return visible, touching


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--meshes", nargs="*", default=[], help="MeshPart .glb files that go with an .rbxmx")
    ap.add_argument("--strict", action="store_true", help="also fail on touching (back-to-back) faces")
    ap.add_argument("--stud-m", type=float, default=rc.STUD_M)
    a = ap.parse_args()
    bad = 0
    for f in a.files:
        T, pid, ds, names = load_faces(f, a.meshes if f.lower().endswith(".rbxmx") else [], a.stud_m)
        vis, tch = check(T, pid, ds)
        print(f"{f}: visible z-fight overlaps={len(vis)}  touching faces={len(tch)}  ({len(names)} parts)")
        pairs = defaultdict(int)
        for p, q, _ in vis:
            pairs[(names[p], names[q])] += 1
        for (p, q), c in sorted(pairs.items(), key=lambda x: -x[1])[:10]:
            print(f"   FIGHT {p} <-> {q}: {c}")
        bad += len(vis) + (len(tch) if a.strict else 0)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
