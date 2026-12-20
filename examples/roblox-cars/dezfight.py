#!/usr/bin/env python3
"""DeZfight: remove every coincident face between the parts of a .glb.

Usage: python3 dezfight.py in.glb out.glb [--gap 0.0015] [--keep body]

Every part except the kept ones (default: body) is pulled inward along its
surface normals by --gap metres. Faces that used to touch another part
(an inlaid lamp against its recess, glass against its frame, a seat against
the cabin wall) end up separated, so no two parts share a plane and nothing
can z-fight, even at grazing angles or low depth precision.
Each part is offset as one welded closed solid, so its own pieces stay joined.
Needs numpy.
"""
import json, struct, sys, argparse
import numpy as np

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--gap", type=float, default=0.0015)
    ap.add_argument("--keep", action="append", default=None)
    a = ap.parse_args()
    keep = set(a.keep or ["body"])

    b = open(a.src, "rb").read()
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    off = 20 + jl
    bl = struct.unpack("<I", b[off:off + 4])[0]
    binbuf = bytearray(b[off + 8:off + 8 + bl])

    def view(i):
        acc = j["accessors"][i]; bv = j["bufferViews"][acc["bufferView"]]
        o = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[acc["componentType"]]
        k = {"VEC3": 3, "SCALAR": 1}[acc["type"]]
        assert bv.get("byteStride", 4 * k if dt == np.float32 else 0) in (0, 4 * k), "strided buffers unsupported"
        arr = np.frombuffer(binbuf, dt, acc["count"] * k, o)
        return arr.reshape(-1, k) if k > 1 else arr, o

    done = set()
    for nd in j["nodes"]:
        if "mesh" not in nd or nd.get("name") in keep:
            continue
        prims = j["meshes"][nd["mesh"]]["primitives"]
        pos_ids = sorted({p["attributes"]["POSITION"] for p in prims})
        if any(pid in done for pid in pos_ids):
            raise SystemExit(f"mesh of {nd.get('name')} is shared with a kept or already processed node")
        P = np.concatenate([view(pid)[0] for pid in pos_ids]).astype(np.float64)
        base = {pid: s for pid, s in zip(pos_ids, np.cumsum([0] + [view(q)[0].shape[0] for q in pos_ids])[:-1])}
        tris = np.concatenate([view(p["indices"])[0].astype(np.int64).reshape(-1, 3) + base[p["attributes"]["POSITION"]] for p in prims])

        # weld split vertices so the part offsets as one closed solid
        key = np.round(P / 1e-6).astype(np.int64)
        uniq, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        W = np.zeros((len(uniq), 3))
        np.add.at(W, inv, P)
        W /= np.bincount(inv, minlength=len(uniq))[:, None]
        T = inv[tris]

        # angle-weighted vertex normals plus each vertex's incident face normals
        v0, v1, v2 = W[T[:, 0]], W[T[:, 1]], W[T[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        ln = np.linalg.norm(fn, axis=1); ok = ln > 1e-14
        T, fn = T[ok], fn[ok] / ln[ok, None]
        N = np.zeros_like(W)
        for c in range(3):
            e1 = W[T[:, (c + 1) % 3]] - W[T[:, c]]; e2 = W[T[:, (c + 2) % 3]] - W[T[:, c]]
            cosang = np.einsum("ij,ij->i", e1, e2) / (np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1))
            np.add.at(N, T[:, c], fn * np.arccos(np.clip(cosang, -1, 1))[:, None])
        N /= np.maximum(np.linalg.norm(N, axis=1), 1e-14)[:, None]
        # scale so every incident face plane moves by ~gap (corners need more than gap)
        mind = np.ones(len(W))
        for c in range(3):
            np.minimum.at(mind, T[:, c], np.einsum("ij,ij->i", N[T[:, c]], fn))
        step = a.gap / np.clip(mind, 1 / 3, 1)
        Wn = W - N * step[:, None]

        newP = Wn[inv].astype(np.float32)
        for pid in pos_ids:
            arr, o = view(pid)
            seg = newP[base[pid]:base[pid] + arr.shape[0]]
            binbuf[o:o + seg.nbytes] = seg.tobytes()
            j["accessors"][pid]["min"] = seg.min(0).tolist()
            j["accessors"][pid]["max"] = seg.max(0).tolist()
            done.add(pid)

    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    out = bytearray(b"glTF") + struct.pack("<II", 2, 12 + 8 + len(js) + 8 + len(binbuf))
    out += struct.pack("<I", len(js)) + b"JSON" + js
    out += struct.pack("<I", len(binbuf)) + b"BIN\x00" + binbuf
    open(a.dst, "wb").write(out)

if __name__ == "__main__":
    main()
