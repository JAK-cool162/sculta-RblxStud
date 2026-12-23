#!/usr/bin/env python3
"""Texture: give a .glb real image textures, chosen from its material names.

Usage: python3 texture.py car.glb car.textured.glb [--size 256] [--list]

Each material gets a small tiling PNG tinted with its own colour, wrapped around the part at real-world scale
(metres), plus a normal map where the surface has relief, and smooth shading across gentle curves:

  paint, body        fine metallic flake under a clear, glossy coat
  rubber, tyre       tread blocks
  carpet             loops of pile
  upholstery, seat   woven fabric with stitched channels     alcantara, suede   soft nap
  dash, steering     grained soft-touch plastic              carbon             2 x 2 twill weave
  rim, chrome, ...   brushed metal                           bumper, trim       fine grained plastic
  wood, stone, concrete, brick, grass                        for other kinds of model

Materials that already have a texture, and glass and lamps, are left alone. The images are stored inside the
.glb with normal texture coordinates, so Blender, Roblox's Import 3D and sculta-film all read them; parts, names,
pivots and geometry stay exactly the same. Needs numpy.
"""
import argparse
import struct
import sys
import zlib

import numpy as np
import rbxcommon as rc


# --------------------------------------------------------------------------- tiling patterns

def lattice(n, cells, seed):
    """Smooth random field in 0..1 that tiles: `cells` bumps across an n x n image."""
    g = np.random.default_rng(seed).random((cells, cells))
    x = np.arange(n) * cells / n
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    a, b = i % cells, (i + 1) % cells
    top = g[a][:, a] * (1 - f) + g[a][:, b] * f
    low = g[b][:, a] * (1 - f) + g[b][:, b] * f
    return top * (1 - f)[:, None] + low * f[:, None]


def grain(n, seed, cells=(8, 16, 32, 64)):
    out = sum(lattice(n, min(c, n), seed + c) / 2 ** k for k, c in enumerate(cells))
    return (out - out.min()) / np.ptp(out)


def axes(n):
    y, x = np.mgrid[0:n, 0:n] / n
    return x, y


def flat(n, seed):
    return np.ones((n, n)), None


# Each pattern returns (shade, height): shade multiplies the colour, height (or None) makes the normal map.

def flake(n, seed):
    r = np.random.default_rng(seed)
    return 0.965 + 0.07 * r.random((n, n)) * grain(n, seed), None


def tread(n, seed):
    x, y = axes(n)
    rib = np.abs((x * 4) % 1 - 0.5) < 0.40
    cut = np.abs((y * 8 + 0.5 * (np.floor(x * 4) % 2)) % 1 - 0.5) < 0.41
    h = (rib & cut).astype(float)
    return 0.72 + 0.28 * h + 0.12 * (grain(n, seed) - 0.5), h


def carpet(n, seed):
    r = grain(n, seed, (32, 64, 128))
    return 0.55 + 0.75 * r, r


def fabric(n, seed):
    x, y = axes(n)
    k = 32
    over = (np.floor(x * k) + np.floor(y * k)) % 2
    a, b = np.abs(np.sin(np.pi * x * k)), np.abs(np.sin(np.pi * y * k))
    h = np.where(over > 0, a, b)
    seam = np.minimum(1, np.abs((x * 2) % 1 - 0.5) / 0.035)
    return (0.78 + 0.3 * h) * (0.45 + 0.55 * seam), h * 0.35 + seam * 1.2


def suede(n, seed):
    g = grain(n, seed, (4, 8, 64, 128))
    return 0.85 + 0.3 * g, g * 0.3


def leather(n, seed):
    """Pebbled cells: distance to the nearest of a set of random points."""
    pts = np.random.default_rng(seed).random((220, 2))
    x, y = axes(n)
    best = np.full((2, n, n), 9.0)
    for px, py in pts:
        dx = np.abs(x - px)
        dy = np.abs(y - py)
        d = np.hypot(np.minimum(dx, 1 - dx), np.minimum(dy, 1 - dy))
        best = np.sort(np.concatenate([best, d[None]]), axis=0)[:2]
    h = np.clip((best[1] - best[0]) * 45, 0, 1)
    return 0.82 + 0.2 * h, h


def twill(n, seed):
    x, y = axes(n)
    k = 16
    i, j = np.floor(x * k), np.floor(y * k)
    warp = (i + j) % 4 < 2
    fx, fy = (x * k) % 1, (y * k) % 1
    h = np.where(warp, np.sin(np.pi * fx), np.sin(np.pi * fy))
    return np.where(warp, 1.9, 0.75) * (0.55 + 0.6 * h), h


def brushed(n, seed):
    r = np.random.default_rng(seed).random((n, 1))
    long = 0.5 * lattice(n, 4, seed) + 0.5
    return 0.90 + 0.16 * r * long, None


def plastic(n, seed):
    g = grain(n, seed, (64, 128))
    return 0.93 + 0.12 * g, g * 0.5


def wood(n, seed):
    x, y = axes(n)
    bend = 0.35 * lattice(n, 3, seed)
    ring = np.abs(np.sin(np.pi * (x * 6 + bend * 3)))
    fibre = np.random.default_rng(seed).random((1, n)) * 0.5 + 0.5
    plank = np.minimum(1, np.abs((x * 2) % 1 - 0.5) / 0.012)
    return (0.62 + 0.38 * ring) * (0.8 + 0.25 * fibre) * (0.4 + 0.6 * plank), plank * 1.5 + ring * 0.2


def stone(n, seed):
    g = grain(n, seed)
    return 0.7 + 0.5 * g, g


def brick(n, seed):
    x, y = axes(n)
    row = np.floor(y * 8)
    u = x * 4 + 0.5 * (row % 2)
    inside = (np.abs(u % 1 - 0.5) < 0.47) & (np.abs((y * 8) % 1 - 0.5) < 0.44)
    tone = np.random.default_rng(seed).random((8, 4))[row.astype(int) % 8, np.floor(u).astype(int) % 4]
    g = grain(n, seed)
    return np.where(inside, 0.75 + 0.35 * tone + 0.15 * g, 1.5), inside * 2.0 + g * 0.5


def grass(n, seed):
    g = grain(n, seed, (16, 64, 128))
    return 0.45 + 0.9 * g, g


# words in the material's name -> (pattern, metres one tile covers, relief depth, extra material settings)
KINDS = [
    (("paint", "body"), flake, 0.25, 0, {"coat": 1.0, "metallic": 0.25, "roughness": 0.42}),
    (("rubber", "tyre", "tire"), tread, 0.22, 2.5, {}),
    (("carpet", "rug"), carpet, 0.12, 2.0, {}),
    (("alcantara", "suede"), suede, 0.20, 1.0, {}),
    (("upholstery", "seat", "fabric", "cloth"), fabric, 0.22, 1.6, {}),
    (("dash", "steering", "leather"), leather, 0.10, 1.2, {}),
    (("carbon",), twill, 0.10, 0.8, {"coat": 1.0, "roughness": 0.4}),
    (("rim", "chrome", "metal", "steel", "alumin", "exhaust", "iron"), brushed, 0.20, 0, {}),
    (("bumper", "trim", "rocker", "grille", "intake", "plastic", "bezel"), plastic, 0.12, 0.6, {}),
    (("wood", "plank", "timber"), wood, 1.0, 1.0, {}),
    (("brick",), brick, 1.0, 1.5, {}),
    (("concrete", "stone", "rock"), stone, 1.5, 1.5, {}),
    (("grass", "lawn"), grass, 1.0, 2.0, {}),
]


def kind_of(name):
    low = name.lower()
    # the word nearest the start decides, so "trim_black" is trim and "seat_metal" is a seat
    hits = [(low.find(w), k) for k in KINDS for w in k[0] if w in low]
    return min(hits, key=lambda h: h[0])[1] if hits else None


# --------------------------------------------------------------------------- images and geometry

def png(rgb):
    h, w, _ = rgb.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), rgb.reshape(h, -1)], axis=1).tobytes()

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def colour_image(rgb, shade):
    """Tint in linear light, so the average colour stays the material's own."""
    lin = np.array([rc.srgb_to_linear(c) for c in rgb]) * (shade / shade.mean())[..., None]
    lin = np.clip(lin, 0, 1)
    s = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    return np.round(s * 255).astype(np.uint8)


def normal_image(height, depth):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * depth
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * depth
    n = np.stack([-dx, dy, np.ones_like(dx)], axis=-1)  # glTF: green points up, rows run down
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return np.round((n * 0.5 + 0.5) * 255).astype(np.uint8)


def box_uv(tris, normals, tile):
    """Project each triangle along the axis it faces most, `tile` metres per repeat, upright where it can be."""
    axis = np.abs(normals).argmax(axis=1)
    x, y, z = tris[..., 0], tris[..., 1], tris[..., 2]
    side = np.sign(np.take_along_axis(normals, axis[:, None], 1))
    side[side == 0] = 1
    u = np.where(axis[:, None] == 0, -z * side, np.where(axis[:, None] == 1, x, x * side))
    v = np.where(axis[:, None] == 1, z * side, -y)
    return np.stack([u, v], axis=-1) / tile


def wheel_uv(tris, normals, pivot, tile):
    """Around the axle (the sideways axis): along the tread, or outward on the side walls."""
    p = tris - pivot
    r = np.hypot(p[..., 1], p[..., 2])
    ang = np.arctan2(p[..., 1], p[..., 2])
    # keep the corners of each triangle on the same turn
    ang = ang[:, :1] + (ang - ang[:, :1] + np.pi) % (2 * np.pi) - np.pi
    radius = r.max()
    turns = max(1, round(2 * np.pi * radius / tile))
    u = ang / (2 * np.pi) * turns
    wall = np.abs(normals[:, 0]) > 0.7
    v = np.where(wall[:, None], r, p[..., 0]) / tile
    return np.stack([v, u], axis=-1)


def smooth_normals(tris, normals, degrees):
    """Per-corner normals: faces around a point that turn less than `degrees` from this one shade as one."""
    n, area = normals, np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1)
    _, F = rc.weld(tris, 1e-6)
    around = {}
    for t, f in enumerate(F):
        for v in f:
            around.setdefault(int(v), []).append(t)
    limit = np.cos(np.radians(degrees))
    out = np.repeat(n[:, None], 3, axis=1)
    for t, f in enumerate(F):
        for k, v in enumerate(f):
            near = np.array(around[int(v)])
            near = near[n[near] @ n[t] >= limit]
            total = (n[near] * area[near, None]).sum(0)
            size = np.linalg.norm(total)
            if size > 1e-12:
                out[t, k] = total / size
    return out


def convert(src, dst, size=256, smooth=32.0):
    """Write a textured copy of `src`. Returns {material name: pattern name}."""
    j, binbuf = rc._glb_chunks(src)
    if any(n.get("skin") is not None for n in j.get("nodes", [])):
        raise SystemExit(f"{src}: skinned models are not supported")
    buf = bytearray(binbuf)
    done, images = {}, {}
    j.setdefault("textures", [])
    j.setdefault("images", [])
    sampler = len(j.setdefault("samplers", []))
    j["samplers"].append({"wrapS": 10497, "wrapT": 10497, "magFilter": 9729, "minFilter": 9987})

    def store(data, **view):
        while len(buf) % 4:
            buf.append(0)
        j["bufferViews"].append({"buffer": 0, "byteOffset": len(buf), "byteLength": len(data), **view})
        buf.extend(data)
        return len(j["bufferViews"]) - 1

    def texture(rgb):
        data = png(rgb)
        if data not in images:
            j["images"].append({"bufferView": store(data), "mimeType": "image/png"})
            j["textures"].append({"source": len(j["images"]) - 1, "sampler": sampler})
            images[data] = len(j["textures"]) - 1
        return {"index": images[data]}

    def vectors(rows, kind):
        rows = np.asarray(rows, np.float32)
        acc = {"bufferView": store(rows.tobytes(), target=34962), "componentType": 5126, "count": len(rows),
               "type": kind}
        if kind == "VEC3":
            acc["min"], acc["max"] = rows.min(0).tolist(), rows.max(0).tolist()
        j["accessors"].append(acc)
        return len(j["accessors"]) - 1

    tiles = {}
    for i, m in enumerate(j.get("materials", [])):
        pbr = m.setdefault("pbrMetallicRoughness", {})
        base = pbr.get("baseColorFactor", [1, 1, 1, 1])
        kind = kind_of(m.get("name", ""))
        glows = max(m.get("emissiveFactor", [0])) > 0
        if kind is None or glows or m.get("alphaMode") == "BLEND" or "baseColorTexture" in pbr:
            continue
        _, pattern, tile, depth, extra = kind
        shade, height = pattern(size, 7)
        rgb = [rc.linear_to_srgb(c) for c in base[:3]]
        # the colour goes into the image and the factor becomes white: some importers ignore the factor
        pbr["baseColorTexture"] = texture(colour_image(rgb, shade))
        pbr["baseColorFactor"] = [1.0, 1.0, 1.0, base[3]]
        if height is not None and depth:
            m["normalTexture"] = texture(normal_image(height, depth))
        if "metallic" in extra:
            pbr["metallicFactor"] = extra["metallic"]
        if "roughness" in extra:
            pbr["roughnessFactor"] = extra["roughness"]
        if "coat" in extra:
            m.setdefault("extensions", {})["KHR_materials_clearcoat"] = {
                "clearcoatFactor": extra["coat"], "clearcoatRoughnessFactor": 0.03}
            used = j.setdefault("extensionsUsed", [])
            if "KHR_materials_clearcoat" not in used:
                used.append("KHR_materials_clearcoat")
        tiles[i] = tile
        done[m.get("name", f"material {i}")] = pattern.__name__

    names = {n["mesh"]: n.get("name", "") for n in j.get("nodes", []) if "mesh" in n}
    for mi, mesh in enumerate(j.get("meshes", [])):
        for pr in mesh["primitives"]:
            if pr.get("mode", 4) != 4:
                continue
            pos = rc._accessor(j, binbuf, pr["attributes"]["POSITION"]).astype(np.float64)
            idx = (rc._accessor(j, binbuf, pr["indices"]).astype(np.int64) if "indices" in pr
                   else np.arange(len(pos))).reshape(-1, 3)
            tris = pos[idx]
            normals = np.nan_to_num(rc.tri_normals(tris)[0])
            attrs = {"POSITION": vectors(tris.reshape(-1, 3), "VEC3"),
                     "NORMAL": vectors(smooth_normals(tris, normals, smooth).reshape(-1, 3), "VEC3")}
            tile = tiles.get(pr.get("material"))
            for name, acc in pr["attributes"].items():  # keep what we do not replace (colours, existing UVs)
                if name not in attrs and not (name == "TEXCOORD_0" and tile):
                    rows = rc._accessor(j, binbuf, acc)[idx.reshape(-1)]
                    old = j["accessors"][acc]
                    j["accessors"].append({**{k: old[k] for k in ("componentType", "type", "normalized") if k in old},
                                           "bufferView": store(rows.tobytes(), target=34962), "count": len(rows)})
                    attrs[name] = len(j["accessors"]) - 1
            if tile:
                round_part = "wheel" in names.get(mi, "").lower()
                hub = (pos.min(0) + pos.max(0)) / 2
                uv = wheel_uv(tris, normals, hub, tile) if round_part else box_uv(tris, normals, tile)
                attrs["TEXCOORD_0"] = vectors(uv.reshape(-1, 2), "VEC2")
            pr["attributes"] = attrs
            pr.pop("indices", None)
    drop_unused(j, buf)
    rc.write_glb_chunks(dst, j, buf)
    return done


def drop_unused(j, buf):
    """Remove accessors and buffer views nothing refers to any more, and close the gaps in the data."""
    used = set()
    for mesh in j["meshes"]:
        for pr in mesh["primitives"]:
            used |= set(pr["attributes"].values()) | ({pr["indices"]} if "indices" in pr else set())
    for a in j.get("animations", []):
        for s in a["samplers"]:
            used |= {s["input"], s["output"]}
    new_acc = {old: i for i, old in enumerate(sorted(used))}
    for mesh in j["meshes"]:
        for pr in mesh["primitives"]:
            pr["attributes"] = {k: new_acc[v] for k, v in pr["attributes"].items()}
            if "indices" in pr:
                pr["indices"] = new_acc[pr["indices"]]
    for a in j.get("animations", []):
        for s in a["samplers"]:
            s["input"], s["output"] = new_acc[s["input"]], new_acc[s["output"]]
    j["accessors"] = [j["accessors"][i] for i in sorted(used)]
    holders = j["accessors"] + j.get("images", [])
    views = sorted({h["bufferView"] for h in holders if "bufferView" in h})
    data, moved = bytearray(), {}
    for i in views:
        v = dict(j["bufferViews"][i])
        while len(data) % 4:
            data.append(0)
        start = v.get("byteOffset", 0)
        v["byteOffset"] = len(data)
        data += buf[start:start + v["byteLength"]]
        moved[i] = (len(moved), v)
    for h in holders:
        if "bufferView" in h:
            h["bufferView"] = moved[h["bufferView"]][0]
    j["bufferViews"] = [v for _, v in moved.values()]
    buf[:] = data


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src")
    ap.add_argument("dst", nargs="?")
    ap.add_argument("--size", type=int, default=256, help="texture size in pixels (default 256)")
    ap.add_argument("--smooth", type=float, default=32.0, help="round off edges flatter than this many degrees")
    ap.add_argument("--list", action="store_true", help="only show which texture each material would get")
    a = ap.parse_args()
    if a.list:
        j, _ = rc._glb_chunks(a.src)
        for m in j.get("materials", []):
            k = kind_of(m.get("name", ""))
            print(f"{m.get('name', '?')}: {k[1].__name__ if k else '-'}")
        return
    if not a.dst:
        ap.error("give an output file (or --list)")
    if not 16 <= a.size <= 4096:
        ap.error("--size must be between 16 and 4096")
    done = convert(a.src, a.dst, a.size, a.smooth)
    if not done:
        sys.exit(f"{a.src}: no material name matches a texture (see --help)")
    print(f"{a.dst}: " + ", ".join(f"{k} = {v}" for k, v in sorted(done.items())))


if __name__ == "__main__":
    main()
