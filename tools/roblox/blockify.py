#!/usr/bin/env python3
"""Blockify: rebuild a .glb out of loose blocks for a voxel / brick look.

Usage: python3 blockify.py in.glb out.rbxmx [--voxel 0.25] [--stud-m 0.28] [--unanchored] [--no-merge]

Every mesh part is voxelized on one shared grid of --voxel stud cubes: a cell is filled when its centre is
inside the part, or the part's surface passes through it (so thin glass and trim still show up). A cylinder
becomes a stepped stack of blocks that reads as round from a distance. Each cell belongs to exactly one part
(the smaller part wins where two meet, so lamps and trim show over the body). Same-coloured cells of a part
are then merged greedily into the fewest boxes, so no two blocks ever overlap and nothing can z-fight.
Output: one Model holding a Model per mesh part; wheel Models pivot on their hubs.
"""
import argparse
import os
import numpy as np
import rbxcommon as rc


def voxelize(parts, voxel):
    allv = np.concatenate([p.tris.reshape(-1, 3) for p in parts])
    lo = np.floor(allv.min(0) / voxel) * voxel - voxel
    dims = np.ceil((allv.max(0) + voxel - lo) / voxel).astype(int) + 1
    owner = np.full(dims, -1, np.int32)
    matg = np.full(dims, -1, np.int32)
    vols = [abs(rc.signed_volume(p.tris)) for p in parts]
    # big parts first so small details (lamps, trim, glass) overwrite them
    for pi in np.argsort(vols)[::-1]:
        p = parts[pi]
        inside, inside_mat = _inside_cells(p, lo, dims, voxel)
        surf, surf_mat = _surface_cells(p, lo, dims, voxel)
        cells = inside | surf
        m = np.where(surf, surf_mat, inside_mat)
        owner[cells] = pi
        matg[cells] = m[cells]
    return owner, matg, lo


def _inside_cells(p, lo, dims, voxel):
    """Parity ray cast along +X through every (y, z) cell centre. Material = material of the entry face."""
    inside = np.zeros(dims, bool)
    mat = np.full(dims, -1, np.int32)
    T = p.tris
    # nudge rays off the cell centres by an irrational amount so none passes exactly through an edge
    ys = lo[1] + (np.arange(dims[1]) + 0.5) * voxel + 1.3e-6 * np.sqrt(2)
    zs = lo[2] + (np.arange(dims[2]) + 0.5) * voxel + 1.7e-6 * np.sqrt(3)
    xs = lo[0] + (np.arange(dims[0]) + 0.5) * voxel
    hits = {}
    for t, tri in enumerate(T):
        y0, y1 = tri[:, 1].min(), tri[:, 1].max()
        z0, z1 = tri[:, 2].min(), tri[:, 2].max()
        jy = np.nonzero((ys >= y0) & (ys <= y1))[0]
        jz = np.nonzero((zs >= z0) & (zs <= z1))[0]
        if len(jy) == 0 or len(jz) == 0:
            continue
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
        det = (by - ay) * (cz - az) - (cy - ay) * (bz - az)
        if abs(det) < 1e-14:
            continue
        Y, Z = np.meshgrid(ys[jy], zs[jz], indexing="ij")
        u = ((Y - ay) * (cz - az) - (cy - ay) * (Z - az)) / det
        v = ((by - ay) * (Z - az) - (Y - ay) * (bz - az)) / det
        ok = (u >= 0) & (v >= 0) & (u + v <= 1)
        X = ax + u * (bx - ax) + v * (cx - ax)
        for (iy, iz) in zip(*np.nonzero(ok)):
            hits.setdefault((jy[iy], jz[iz]), []).append((X[iy, iz], p.mat_ids[t]))
    for (iy, iz), h in hits.items():
        h.sort()
        for k in range(0, len(h) - 1, 2):
            sel = (xs >= h[k][0]) & (xs < h[k + 1][0])
            inside[sel, iy, iz] = True
            mat[sel, iy, iz] = h[k][1]
    return inside, mat


def _surface_cells(p, lo, dims, voxel):
    """Mark every cell a triangle passes through (dense barycentric sampling at under half a cell)."""
    surf = np.zeros(dims, bool)
    mat = np.full(dims, -1, np.int32)
    step = voxel * 0.35
    for t, (a, b, c) in enumerate(p.tris):
        n = int(np.ceil(max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b)) / step)) + 1
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing="ij")
        keep = i + j <= n
        u, v = i[keep] / n, j[keep] / n
        pts = a + np.outer(u, b - a) + np.outer(v, c - a)
        idx = np.floor((pts - lo) / voxel).astype(int)
        idx = np.clip(idx, 0, dims - 1)
        surf[idx[:, 0], idx[:, 1], idx[:, 2]] = True
        mat[idx[:, 0], idx[:, 1], idx[:, 2]] = p.mat_ids[t]
    return surf, mat


def greedy_boxes(mask):
    """Split a boolean grid into disjoint boxes (x, y, z, dx, dy, dz) covering exactly the True cells."""
    todo = mask.copy()
    boxes = []
    X, Y, Z = mask.shape
    for z in range(Z):
        for y in range(Y):
            x = 0
            while x < X:
                if not todo[x, y, z]:
                    x += 1
                    continue
                dx = 1
                while x + dx < X and todo[x + dx, y, z]:
                    dx += 1
                dy = 1
                while y + dy < Y and todo[x:x + dx, y + dy, z].all():
                    dy += 1
                dz = 1
                while z + dz < Z and todo[x:x + dx, y:y + dy, z + dz].all():
                    dz += 1
                todo[x:x + dx, y:y + dy, z:z + dz] = False
                boxes.append((x, y, z, dx, dy, dz))
                x += dx
    return boxes


def convert(parts, mats, voxel=0.25, merge=True, anchored=True, name="Blockify"):
    owner, matg, lo = voxelize(parts, voxel)
    root = rc.model(name)
    for pi, p in enumerate(parts):
        grp = rc.model(p.name, pivot=p.pivot if p.name.startswith("wheel") else None)
        for m in np.unique(matg[owner == pi]):
            mask = (owner == pi) & (matg == m)
            if merge:
                boxes = greedy_boxes(mask)
            else:
                boxes = [(x, y, z, 1, 1, 1) for x, y, z in zip(*np.nonzero(mask))]
            for x, y, z, dx, dy, dz in boxes:
                size = np.array([dx, dy, dz]) * voxel
                pos = lo + np.array([x, y, z]) * voxel + size / 2
                grp.children.append(rc.part(f"{p.name}_block", pos, np.eye(3), size, mats[m], anchored=anchored))
        if grp.children:
            root.children.append(grp)
    return root, int((owner >= 0).sum())


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--voxel", type=float, default=0.25, help="block size in studs (default 0.25)")
    ap.add_argument("--stud-m", type=float, default=rc.STUD_M)
    ap.add_argument("--no-merge", action="store_true", help="one Part per cell instead of merged boxes")
    ap.add_argument("--unanchored", action="store_true")
    a = ap.parse_args()
    parts, mats = rc.load_glb(a.src, a.stud_m)
    root, cells = convert(parts, mats, a.voxel, not a.no_merge, not a.unanchored,
                          os.path.splitext(os.path.basename(a.dst))[0])
    rc.write_rbxmx(root, a.dst)
    print(f"{a.dst}: {rc.count_parts(root)} blocks covering {cells} cells of {a.voxel} studs")


if __name__ == "__main__":
    main()
