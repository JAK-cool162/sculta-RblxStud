"""Build a mesh surface out of the fewest thin Roblox parts ("panels").

Used by T2P (every triangle, or merged flat faces) and by SecP (flat-faced pieces with no native shape).

1. Triangles of one closed shell are grouped into flat regions: neighbours in the same plane are merged.
2. Each region's outline is traced and straight runs are collapsed into single edges. A region with
   holes keeps its own triangles.
3. Plates are `thickness` thick and extend inward from the surface. Where two plates meet at a convex
   right angle, one plate's thin edge would lie in the plane of the other's visible face and z-fight,
   so exactly one of the two (the higher region id) is pulled back by `thickness` along that edge.
4. A rectangular region is one rotated Part. Otherwise the outline is sliced into strips along whichever
   of its edge directions gives the fewest parts (each strip is a rotated rectangle plus up to two right
   wedges), or triangulated if that is cheaper. merge=False always triangulates and makes every triangle
   wedges (classic triangle-to-wedges); its outline is still trimmed the same way, so it is just as safe.
"""
import numpy as np
import rbxcommon as rc

PLANE_COS = 1 - 1e-7
SLIVER = 0.002  # studs: faces narrower than this (about half a millimetre) are skipped
PLANE_D = 1e-5


def _regions(V, F, n, d, merge, mats):
    edges = {}
    for t, f in enumerate(F):
        for k in range(3):
            edges.setdefault(tuple(sorted((f[k], f[(k + 1) % 3]))), []).append(t)
    parent = np.arange(len(F))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    if merge:
        for owners in edges.values():
            if len(owners) == 2:
                a, b = owners
                if mats[a] == mats[b] and n[a] @ n[b] > PLANE_COS and abs(d[a] - d[b]) < PLANE_D:
                    ra, rb = find(a), find(b)
                    if ra != rb:
                        parent[ra] = rb
    roots = np.array([find(t) for t in range(len(F))])
    _, reg = np.unique(roots, return_inverse=True)
    return reg, edges


def _loops(tri_ids, F, reg, edges, V=None, normal=None):
    """Directed boundary loops of one region, each as [(vertex, neighbour_triangle_or_-1), ...].

    Where the outline touches itself at a vertex (a hole meeting the edge at one point), the walk takes the
    sharpest right turn, which splits it into separate simple loops."""
    out = {}
    for t in tri_ids:
        f = F[t]
        for k in range(3):
            a, b = f[k], f[(k + 1) % 3]
            owners = edges[tuple(sorted((a, b)))]
            other = [o for o in owners if o != t]
            if other and reg[other[0]] == reg[t]:
                continue
            out.setdefault(a, []).append((b, other[0] if len(other) == 1 else -1))
    if any(len(v) > 1 for v in out.values()) and V is None:
        return None
    loops = []
    while out:
        start = next(iter(out))
        loop, prev, v = [], None, start
        while v in out:
            choices = out[v]
            if len(choices) == 1 or prev is None:
                k = 0
            else:
                din = V[v] - V[prev]

                def turn(c):
                    dout = V[c[0]] - V[v]
                    return np.arctan2(np.cross(din, dout) @ normal, din @ dout)
                k = min(range(len(choices)), key=lambda i: turn(choices[i]))
            b, nb = choices.pop(k)
            if not choices:
                del out[v]
            loop.append((v, nb))
            prev, v = v, b
            if v == start:
                break
        if v != start:
            return None
        loops.append(loop)
    return loops


def _simplify(loop, V, reg=None, min_edge=5e-4):
    """Clean an outline before trimming: drop vertices where it runs straight on along the same neighbouring
    face, and collapse edges shorter than `min_edge` (boolean leftovers) that a trim would flip over."""
    def side(e):
        return -1 if e[1] < 0 else (reg[e[1]] if reg is not None else e[1])

    changed = True
    while changed and len(loop) > 3:
        changed = False
        for i in range(len(loop)):
            p, c, q = loop[i - 1], loop[i], loop[(i + 1) % len(loop)]
            a, b = V[c[0]] - V[p[0]], V[q[0]] - V[c[0]]
            la, lb = np.linalg.norm(a), np.linalg.norm(b)
            if side(p) == side(c) and np.linalg.norm(np.cross(a, b)) <= 1e-7 * la * lb and a @ b > 0:
                loop.pop(i)
                changed = True
                break
            if lb < min_edge and len(loop) > 3:
                # collapse edge c -> q into c; keep the neighbour of the longer side
                loop.pop((i + 1) % len(loop))
                changed = True
                break
    return loop


def _offset_polygon(P, offs, normal):
    """Move edge i (P[i] -> P[i+1]) inward by offs[i]; returns new vertices (may add steps)."""
    m = len(P)
    if not any(offs):
        return P
    inward = []
    for i in range(m):
        e = P[(i + 1) % m] - P[i]
        w = np.cross(normal, e)  # CCW loop around the outward normal: cross points inside
        inward.append(w / np.linalg.norm(w))
    out = []
    for i in range(m):
        j = i - 1  # previous edge ends at vertex i
        a0, ea = P[j] + inward[j] * offs[j], P[i] - P[j]
        b0, eb = P[i] + inward[i] * offs[i], P[(i + 1) % m] - P[i]
        cr = np.cross(ea, eb)
        if np.linalg.norm(cr) < 1e-9 * np.linalg.norm(ea) * np.linalg.norm(eb):
            out.append(P[i] + inward[j] * offs[j])
            if offs[i] != offs[j]:
                out.append(P[i] + inward[i] * offs[i])
            continue
        s = np.dot(np.cross(b0 - a0, eb), cr) / np.dot(cr, cr)
        out.append(a0 + ea * s)
    return np.array(out)


def _ear_clip(P2):
    """Triangulate a simple CCW polygon (2D). Returns index triples."""
    idx = list(range(len(P2)))
    tris = []

    def area2(a, b, c):
        return (P2[b][0] - P2[a][0]) * (P2[c][1] - P2[a][1]) - (P2[c][0] - P2[a][0]) * (P2[b][1] - P2[a][1])

    def inside(p, a, b, c):
        # points on the ear's boundary block it too: a notch corner exactly on the cut line would
        # otherwise let the ear reach outside the outline
        if any(np.allclose(P2[p], P2[q], atol=1e-12) for q in (a, b, c)):
            return False
        return area2(a, b, p) >= -1e-12 and area2(b, c, p) >= -1e-12 and area2(c, a, p) >= -1e-12

    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if area2(a, b, c) <= 1e-12:
                continue
            if any(inside(p, a, b, c) for p in idx if p not in (a, b, c)):
                continue
            tris.append((a, b, c))
            idx.pop(k)
            break
        else:
            return None  # degenerate outline: caller falls back to the region's own triangles
    if len(idx) == 3:
        tris.append(tuple(idx))
    return tris


def _is_rectangle(P):
    if len(P) != 4:
        return False
    for i in range(4):
        a, b = P[i - 1] - P[i], P[(i + 1) % 4] - P[i]
        if abs(a @ b) > 1e-6 * np.linalg.norm(a) * np.linalg.norm(b):
            return False
    return True


def _strips(loops2, axis_u):
    """Sweep-decompose a polygon (outer + hole loops, 2D) into trapezoids along direction axis_u.

    Returns pieces: ("rect", (u0, u1, v0, v1)) and ("tri", [(u, v) x3]) in the rotated (u, v) frame.
    """
    au = np.asarray(axis_u, float)
    av = np.array([-au[1], au[0]])
    edges = []
    for L in loops2:
        Q = np.column_stack([L @ au, L @ av])
        for i in range(len(Q)):
            a, b = Q[i], Q[(i + 1) % len(Q)]
            if abs(a[1] - b[1]) > 1e-9:
                edges.append((a, b) if a[1] < b[1] else (b, a))
    vs = np.unique(np.round(np.concatenate([np.column_stack([L @ au, L @ av])[:, 1] for L in loops2]), 9))
    traps = {}  # (left_edge, right_edge) -> open trapezoid [v0, v1]
    done = []
    for v0, v1 in zip(vs[:-1], vs[1:]):
        vm = (v0 + v1) / 2
        cross = []
        for ei, (a, b) in enumerate(edges):
            if a[1] < vm < b[1]:
                cross.append((a[0] + (vm - a[1]) * (b[0] - a[0]) / (b[1] - a[1]), ei))
        cross.sort()
        now = {}
        for k in range(0, len(cross) - 1, 2):
            key = (cross[k][1], cross[k + 1][1])
            if key in traps and abs(traps[key][1] - v0) < 1e-9:
                now[key] = [traps[key][0], v1]
            else:
                now[key] = [v0, v1]
        for key, span in traps.items():
            if key not in now or now[key][0] != span[0]:
                done.append((key, span))
        traps = now
    done += list(traps.items())

    def u_at(ei, v):
        a, b = edges[ei]
        return a[0] + (v - a[1]) * (b[0] - a[0]) / (b[1] - a[1])

    pieces = []
    for (el, er), (v0, v1) in done:
        l0, l1, r0, r1 = u_at(el, v0), u_at(el, v1), u_at(er, v0), u_at(er, v1)
        lo, hi = max(l0, l1), min(r0, r1)
        if hi - lo > 1e-9:
            pieces.append(("rect", (lo, hi, v0, v1)))
            if abs(l0 - l1) > 1e-9:
                pieces.append(("tri", [(l0, v0), (l1, v1), (lo, v0 if l0 < l1 else v1)] if l0 < l1
                               else [(l0, v0), (l1, v1), (lo, v1)]))
            if abs(r0 - r1) > 1e-9:
                pieces.append(("tri", [(r0, v0), (r1, v1), (hi, v0 if r0 > r1 else v1)] if r0 > r1
                               else [(r0, v0), (r1, v1), (hi, v1)]))
        else:
            quad = [(l0, v0), (r0, v0), (r1, v1), (l1, v1)]
            for tri in ([quad[0], quad[1], quad[2]], [quad[0], quad[2], quad[3]]):
                pieces.append(("tri", tri))
    return pieces


def _piece_cost(pieces):
    cost = 0
    for kind, g in pieces:
        if kind == "rect":
            cost += 1
        else:
            p = np.array(g)
            e = [p[1] - p[0], p[2] - p[1], p[0] - p[2]]
            right = any(abs(e[i] @ e[(i + 1) % 3]) < 1e-9 * np.linalg.norm(e[i]) * np.linalg.norm(e[(i + 1) % 3])
                        for i in range(3))
            area = abs(e[0][0] * -e[2][1] - e[0][1] * -e[2][0]) / 2
            cost += 0 if area < 1e-12 else (1 if right else 2)
    return cost


def _ccw(P2):
    return (P2[:, 0] * np.roll(P2[:, 1], -1) - np.roll(P2[:, 0], -1) * P2[:, 1]).sum() > 0


def _decompose(loops3, normal, thickness, smart=True):
    """Fewest-parts cover of a flat region (outer loop + holes, already offset), as panels.
    smart=False: plain triangulation, every triangle as wedges (falls back to strips for faces with holes)."""
    import t2p
    o = loops3[0][0]
    ax = np.cross(normal, [1, 0, 0] if abs(normal[0]) < 0.9 else [0, 1, 0])
    ax /= np.linalg.norm(ax)
    ay = np.cross(normal, ax)
    loops2 = [np.column_stack([(L - o) @ ax, (L - o) @ ay]) for L in loops3]
    if not smart and len(loops3) == 1:
        P = loops3[0]
        idx = [(0, 1, 2)] if len(P) == 3 else _ear_clip(loops2[0] if _ccw(loops2[0]) else loops2[0][::-1])
        if idx is not None:
            if not _ccw(loops2[0]) and len(P) > 3:
                idx = [tuple(len(P) - 1 - i for i in t) for t in idx]
            out = []
            for i, j, k in idx:
                a, b, c = P[i], P[j], P[k]
                if np.cross(b - a, c - a) @ normal < 0:
                    b, c = c, b
                out += [("WedgePart",) + w for w in rc.triangle_to_wedges(a, b, c, thickness)]
            return out
    if len(loops3) == 1 and _is_rectangle(loops3[0]):
        P = loops3[0]
        pc = t2p.rect_part(P[0], P[1], P[2], P[3], normal, thickness)
        return [("Part",) + pc] if min(pc[2][0], pc[2][2]) >= rc.MIN_SIZE else []
    # candidate sweep directions: every distinct edge direction (longest first)
    dirs = []
    for L in loops2:
        for i in range(len(L)):
            e = L[(i + 1) % len(L)] - L[i]
            ln = np.linalg.norm(e)
            if ln > 1e-9:
                dirs.append((ln, e / ln))
    cand = []
    for ln, d in sorted(dirs, key=lambda x: -x[0]):
        for dd in (d, np.array([-d[1], d[0]])):
            if dd[0] < -1e-12 or (abs(dd[0]) <= 1e-12 and dd[1] < 0):
                dd = -dd
            if not any(abs(dd @ c) > 1 - 1e-9 for c in cand):
                cand.append(dd)
        if len(cand) >= 12:
            break
    best = None
    for au in cand:
        pieces = _strips(loops2, au)
        c = _piece_cost(pieces)
        if best is None or c < best[0]:
            best = (c, au, pieces)
    # plain triangulation is cheaper for small or curved facets
    if len(loops3) == 1:
        P = loops3[0]
        idx = [(0, 1, 2)] if len(P) == 3 else _ear_clip(loops2[0] if _ccw(loops2[0]) else loops2[0][::-1])
        if idx is not None:
            if not _ccw(loops2[0]) and len(P) > 3:
                idx = [tuple(len(P) - 1 - i for i in t) for t in idx]
            sub = np.array([[P[i], P[j], P[k]] for i, j, k in idx])
            pairs, singles = t2p.rectangle_pairs(sub)
            tri_out = [("Part",) + pc for pc in (t2p.rect_part(*q, thickness) for q in pairs)
                       if min(pc[2][0], pc[2][2]) >= rc.MIN_SIZE]
            for t in singles:
                a, b, c = sub[t]
                if np.cross(b - a, c - a) @ normal < 0:
                    b, c = c, b
                tri_out += [("WedgePart",) + w for w in rc.triangle_to_wedges(a, b, c, thickness)]
            if len(tri_out) < best[0]:
                return tri_out
    _, au, pieces = best
    av = np.array([-au[1], au[0]])

    def to3(u, v):
        p2 = u * au + v * av
        return o + p2[0] * ax + p2[1] * ay

    out = []
    for kind, g in pieces:
        if kind == "rect":
            u0, u1, v0, v1 = g
            if u1 - u0 < rc.MIN_SIZE or v1 - v0 < rc.MIN_SIZE:
                continue  # thinner than Roblox allows: padding it would overlap a neighbour
            pos, R, size = t2p.rect_part(to3(u0, v0), to3(u1, v0), to3(u1, v1), to3(u0, v1), normal, thickness)
            out.append(("Part", pos, R, size))
        else:
            a, b, c = (to3(*q) for q in g)
            if np.cross(b - a, c - a) @ normal < 0:
                b, c = c, b  # wedges extend inward from the face, so keep the face's outward winding
            for pos, R, size in rc.triangle_to_wedges(a, b, c, thickness):
                out.append(("WedgePart", pos, R, size))
    return out


def build(tris, thickness, merge=True, mat_ids=None):
    """Return panels [(cls, pos, R, size, mat_id)] for a set of triangles (studs).

    Pass all of a part's triangles at once (with mat_ids) so edges between materials are known.
    """
    if mat_ids is None:
        mat_ids = np.zeros(len(tris), int)
    tris, parent = rc.fix_tjunctions(tris)
    mat_ids = np.asarray(mat_ids)[parent]
    V, F = rc.weld(tris)
    n, area = rc.tri_normals(V[F])
    good = area > 1e-12
    n = np.nan_to_num(n)
    d = np.einsum("ij,ij->i", n, V[F[:, 0]])
    # flat faces are always merged for the outline work; `merge` picks smart vs plain triangulation
    reg, edges = _regions(V, F, n, d, True, mat_ids)
    thick, twin = _region_thickness(V, F, n, reg, good, thickness)

    # outlines per region: [(normal, mat, [loop: [(point, neighbour_region or -1, neighbour_normal)]])]
    regions = {}
    for r in np.unique(reg[good]):
        tri_ids = np.nonzero((reg == r) & good)[0]
        loops = _loops(tri_ids, F, reg, edges, V, n[tri_ids[0]])
        if loops is None:  # outline could not be traced: each triangle on its own
            sets = [[[(F[t][k], _nb(F, t, k, edges, reg, r)) for k in range(3)]] for t in tri_ids]
        else:
            sets = [[_simplify(L, V, reg) for L in loops]]
        regions[r] = (n[tri_ids[0]], int(mat_ids[tri_ids[0]]),
                      [[[(V[v], nb, reg[nb] if nb >= 0 else -1) for v, nb in L] for L in S] for S in sets])

    # vertices (rounded keys) and centroid of every region, for the bevel rule below
    reg_verts, reg_cent = {}, {}
    for r in regions:
        ids = np.nonzero((reg == r) & good)[0]
        reg_verts[r] = {tuple(k) for k in np.round(V[F[ids]].reshape(-1, 3) / 1e-6).astype(np.int64)}
        reg_cent[r] = V[F[ids]].reshape(-1, 3).mean(0)

    # region widths (2 x area / perimeter) and the regions across each region's edges
    width, nbrs = {}, {}
    for r, (normal, _, sets) in regions.items():
        A = Pm = 0.0
        nbrs[r] = set()
        for S in sets:
            for i, L in enumerate(S):
                P = np.array([p for p, _, _ in L])
                A += _area(P, normal) * (1 if i == 0 else -1)
                Pm += np.linalg.norm(np.roll(P, -1, 0) - P, axis=1).sum()
                nbrs[r] |= {rn for _, _, rn in L if rn >= 0}
        width[r] = 2 * A / max(Pm, 1e-12)

    def offset_loops(r, S):
        normal = regions[r][0]
        res = []
        for L in S:
            P = np.array([p for p, _, _ in L])
            offs = []
            for k, (pt, nb, rn) in enumerate(L):
                off = 0.0
                if nb >= 0 and (V[F[nb]].mean(0) - pt) @ normal < -1e-9:
                    # convex edge: stop where this plate's inner corner meets the bisector of the two faces,
                    # so neighbouring plates never overlap (at any angle, not just 90 degrees)
                    theta = np.arccos(np.clip(n[nb] @ normal, -1, 1))
                    t_edge = max(thick[r], thick[rn])
                    if width[rn] < 4 * t_edge:
                        # the face next door is a narrow bevel: also clear the faces beyond it
                        # (only faces that touch this edge's ends and fall away from this face's plane: those
                        # are the only plates that can reach this one past the bevel)
                        ends = {tuple(np.round(pt / 1e-6).astype(np.int64)),
                                tuple(np.round(L[(k + 1) % len(L)][0] / 1e-6).astype(np.int64))}
                        beyond = [q for q in nbrs[rn] - {r} if regions[q][0] @ normal < 1 - 1e-9
                                  and ends & reg_verts[q] and (reg_cent[q] - pt) @ normal < -1e-9]
                        for q in beyond:
                            theta = max(theta, np.arccos(np.clip(regions[q][0] @ normal, -1, 1)))
                        t_edge = max([t_edge] + [thick[q] for q in beyond])
                    off = t_edge * min(np.tan(theta / 2), 60.0)
                offs.append(off)
            res.append((P, _offset_polygon(P, offs, normal)))
        return res

    # thin faces: shrink plate depth (here and next door) until every pulled-in outline is still valid
    for _ in range(12):
        bad = set()
        for r, (normal, _, sets) in regions.items():
            for S in sets:
                if not all(_valid(P0, P1, normal) for P0, P1 in offset_loops(r, S)):
                    bad.add(r)
        if not bad:
            break
        for r in bad:
            for S in regions[r][2]:
                for L in S:
                    for _, nb, rn in L:
                        if rn >= 0:
                            thick[rn] = max(rc.MIN_SIZE, thick[rn] / 2)
            thick[r] = max(rc.MIN_SIZE, thick[r] / 2)

    out = []
    for r, (normal, mat, sets) in regions.items():
        if twin.get(r, -1) >= 0 and twin[r] < r and twin.get(twin[r]) == r:
            continue  # wall thinner than two minimum plates: its twin's single plate shows on both sides
        for S in sets:
            pairs = offset_loops(r, S)
            t_r = thick[r]
            if not all(_valid(P0, P1, normal) for P0, P1 in pairs):
                # cannot be trimmed even at the thinnest plate: build it untrimmed at minimum thickness rather
                # than leave a hole (any microscopic overlap left is removed by the final guard)
                pairs = [(P0, P0) for P0, _ in pairs]
                t_r = rc.MIN_SIZE
            loops3 = [P1 for _, P1 in pairs]
            loops3.sort(key=lambda P: -_area(P, normal))
            area = _area(loops3[0], normal) - sum(_area(h, normal) for h in loops3[1:])
            perim = sum(np.linalg.norm(np.roll(P, -1, 0) - P, axis=1).sum() for P in loops3)
            if area <= 1e-10 or 2 * area / perim < SLIVER:
                continue  # a sliver under SLIVER studs wide (a boolean leftover): too small to see
            out += [pc + (mat,) for pc in _decompose(loops3, normal, t_r, smart=merge)]
    return out


def _valid(P0, P1, normal):
    """Pulled-in outline is usable: same vertex count, every edge keeps its direction, no self-crossing."""
    if len(P0) != len(P1):
        return _simple(P1, normal) and _area(P1, normal) > 1e-10
    e0 = np.roll(P0, -1, 0) - P0
    e1 = np.roll(P1, -1, 0) - P1
    if np.any(np.einsum("ij,ij->i", e0, e1) <= 0):
        return False
    return _simple(P1, normal)


def _simple(P, normal):
    ax = np.cross(normal, [1, 0, 0] if abs(normal[0]) < 0.9 else [0, 1, 0])
    ax /= np.linalg.norm(ax)
    ay = np.cross(normal, ax)
    Q = np.column_stack([P @ ax, P @ ay])
    m = len(Q)
    if m > 400:
        return True
    A, B = Q, np.roll(Q, -1, 0)
    for i in range(m):
        for j in range(i + 2, m):
            if i == 0 and j == m - 1:
                continue
            p, r = A[i], B[i] - A[i]
            q, s_ = A[j], B[j] - A[j]
            den = r[0] * s_[1] - r[1] * s_[0]
            if abs(den) < 1e-14:
                continue
            t = ((q - p)[0] * s_[1] - (q - p)[1] * s_[0]) / den
            u = ((q - p)[0] * r[1] - (q - p)[1] * r[0]) / den
            if 1e-9 < t < 1 - 1e-9 and 1e-9 < u < 1 - 1e-9:
                return False
    return True


def _region_thickness(V, F, n, reg, good, thickness):
    """Plate depth per region: at most `thickness`, and under half the distance to the wall behind it,
    so the two plates of a thin wall never meet inside it. Also returns, for walls too thin even for two
    minimum plates, the opposite face behind each one (only one of the two is then built)."""
    T = V[F]
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    out, twin = {}, {}
    for r in np.unique(reg[good]):
        ids = np.nonzero((reg == r) & good)[0]
        normal = n[ids[0]]
        behind = -1
        c = T[ids].mean(1, keepdims=True)
        mids = (T[ids] + np.roll(T[ids], -1, axis=1)) / 2
        pts = np.concatenate([c[:, 0], (T[ids] * 0.999 + c * 0.001).reshape(-1, 3),
                              (mids * 0.999 + c * 0.001).reshape(-1, 3)])
        dirv = -normal
        best = np.inf
        pv = np.cross(dirv, e2)
        det = np.einsum("ij,ij->i", e1, pv)
        mask = np.abs(det) > 1e-12
        mask[ids] = False
        for o in pts:
            tv = o - T[:, 0]
            with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                u = np.einsum("ij,ij->i", tv, pv) / det
                qv = np.cross(tv, e1)
                v = (qv @ dirv) / det
                t = np.einsum("ij,ij->i", e2, qv) / det
            with np.errstate(invalid="ignore"):
                hit = mask & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-7)
            if hit.any():
                k = np.argmin(np.where(hit, t, np.inf))
                if t[k] < best:
                    best, behind = t[k], reg[k]
        out[r] = max(rc.MIN_SIZE, min(thickness, 0.45 * best))
        if 0.45 * best < rc.MIN_SIZE and n[np.nonzero(reg == behind)[0][0]] @ normal < -0.99:
            twin[r] = behind
    return out, twin


def _area(P, normal):
    return abs(np.cross(P, np.roll(P, -1, 0)).sum(0) @ normal) / 2


def _nb(F, t, k, edges, reg, r):
    a, b = F[t][k], F[t][(k + 1) % 3]
    other = [o for o in edges[tuple(sorted((a, b)))] if o != t]
    return other[0] if len(other) == 1 and reg[other[0]] != r else -1
