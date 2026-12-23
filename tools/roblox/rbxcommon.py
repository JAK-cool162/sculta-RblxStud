"""Shared helpers for the Roblox converters (T2P, Blockify, SecP).

- load_glb(): read a .glb into parts (name, hub pivot, triangles in studs, per-triangle material).
- Roblox instances and a .rbxmx writer (the XML model format Studio opens with Insert from File).
- write_glb(): write triangle parts back to a .glb (used for SecP's MeshPart leftovers and previews).
- Geometry for Roblox WedgeParts (right-angle triangle -> wedge) shared by T2P and SecP.

Coordinates: glTF and Roblox are both Y-up with -Z forward, so axes map 1:1.
Lengths are converted from metres to studs with STUD_M metres per stud.
Needs numpy.
"""
import json
import struct
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

import numpy as np

STUD_M = 0.28  # metres per stud (Roblox's avatar scale; Studio's Import 3D uses the same)
MIN_SIZE = 0.001  # Roblox's smallest part dimension, in studs


# --------------------------------------------------------------------------- materials

@dataclass
class Mat:
    name: str
    color: tuple  # display sRGB, 0..1
    alpha: float = 1.0
    metallic: float = 0.0
    roughness: float = 0.5
    emissive: bool = False

    def roblox_material(self):
        """Pick the closest Roblox Material enum (name, token)."""
        if self.alpha < 0.999:
            return "Glass", 1568
        if self.emissive:
            return "Neon", 288
        if self.metallic >= 0.5:
            return "Metal", 1088
        return "SmoothPlastic", 272

    def color3uint8(self):
        r, g, b = (int(round(max(0.0, min(1.0, c)) * 255)) for c in self.color)
        return (0xFF << 24) | (r << 16) | (g << 8) | b

    def transparency(self):
        return round(1.0 - self.alpha, 3) if self.alpha < 0.999 else 0.0


def linear_to_srgb(c):
    c = max(0.0, min(1.0, float(c)))
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def srgb_to_linear(c):
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# --------------------------------------------------------------------------- glb in

@dataclass
class MeshPart:
    name: str
    pivot: np.ndarray  # hub/origin of the node, studs (world)
    tris: np.ndarray  # (N, 3, 3) world-space vertices, studs
    mat_ids: np.ndarray  # (N,) index into materials


def _glb_chunks(path):
    b = open(path, "rb").read()
    if b[:4] != b"glTF":
        raise SystemExit(f"{path}: not a binary glTF (.glb) file")
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    off = 20 + jl
    binbuf = b""
    if off < len(b):
        bl = struct.unpack("<I", b[off:off + 4])[0]
        binbuf = b[off + 8:off + 8 + bl]
    return j, binbuf


def _accessor(j, binbuf, i):
    a = j["accessors"][i]
    v = j["bufferViews"][a["bufferView"]]
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a["componentType"]]
    k = {"VEC3": 3, "VEC2": 2, "VEC4": 4, "SCALAR": 1}[a["type"]]
    o = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = v.get("byteStride")
    item = np.dtype(dt).itemsize * k
    if stride and stride != item:
        raw = np.frombuffer(binbuf, np.uint8, stride * (a["count"] - 1) + item, o)
        arr = np.stack([np.frombuffer(raw[s * stride:s * stride + item].tobytes(), dt) for s in range(a["count"])])
    else:
        arr = np.frombuffer(binbuf, dt, a["count"] * k, o)
    return arr.reshape(-1, k) if k > 1 else arr


def _quat_to_matrix(q):
    x, y, z, w = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def load_glb(path, stud_m=STUD_M):
    """Return (parts, materials). Each mesh node is one part; vertices are in world studs."""
    j, binbuf = _glb_chunks(path)
    mats = []
    for m in j.get("materials", []):
        pbr = m.get("pbrMetallicRoughness", {})
        bc = pbr.get("baseColorFactor", [1, 1, 1, 1])
        em = m.get("emissiveFactor", [0, 0, 0])
        mats.append(Mat(name=m.get("name", f"mat{len(mats)}"),
                        color=tuple(linear_to_srgb(c) for c in bc[:3]),
                        alpha=float(bc[3]) if m.get("alphaMode") == "BLEND" or bc[3] < 1 else 1.0,
                        metallic=float(pbr.get("metallicFactor", 1.0)),
                        roughness=float(pbr.get("roughnessFactor", 1.0)),
                        emissive=max(em) > 0.05))
    default_mat = len(mats)
    mats.append(Mat(name="default", color=(0.64, 0.64, 0.64)))

    nodes = j.get("nodes", [])
    scene = j.get("scenes", [{}])[j.get("scene", 0)] if j.get("scenes") else {"nodes": list(range(len(nodes)))}
    parts = []

    def walk(ni, parent_m):
        nd = nodes[ni]
        m = np.eye(4)
        if "matrix" in nd:
            m = np.array(nd["matrix"], dtype=float).reshape(4, 4).T
        else:
            if "scale" in nd:
                m = np.diag(list(nd["scale"]) + [1.0]) @ m
            if "rotation" in nd:
                r = np.eye(4)
                r[:3, :3] = _quat_to_matrix(nd["rotation"])
                m = r @ m
            if "translation" in nd:
                t = np.eye(4)
                t[:3, 3] = nd["translation"]
                m = t @ m
        world = parent_m @ m
        if "mesh" in nd:
            tris, mids = [], []
            for pr in j["meshes"][nd["mesh"]]["primitives"]:
                if pr.get("mode", 4) != 4:
                    continue
                P = _accessor(j, binbuf, pr["attributes"]["POSITION"]).astype(np.float64)
                I = (_accessor(j, binbuf, pr["indices"]).astype(np.int64) if "indices" in pr
                     else np.arange(len(P))).reshape(-1, 3)
                Pw = P @ world[:3, :3].T + world[:3, 3]
                if np.linalg.det(world[:3, :3]) < 0:
                    I = I[:, ::-1]
                tris.append(Pw[I])
                mids.append(np.full(len(I), pr.get("material", default_mat)))
            if tris:
                parts.append(MeshPart(name=nd.get("name", f"part{len(parts)}"),
                                      pivot=world[:3, 3] / stud_m,
                                      tris=np.concatenate(tris) / stud_m,
                                      mat_ids=np.concatenate(mids)))
        for c in nd.get("children", []):
            walk(c, world)

    for ni in scene.get("nodes", []):
        walk(ni, np.eye(4))
    return parts, mats


# --------------------------------------------------------------------------- geometry helpers

def weld(tris, tol=1e-5):
    """Weld (N,3,3) triangles -> (verts (V,3), faces (N,3))."""
    P = tris.reshape(-1, 3)
    key = np.round(P / tol).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return P[first], inv.reshape(-1, 3)


def fix_tjunctions(tris, tol=1e-6):
    """Split triangle edges at vertices that lie on them (T-junctions), so neighbouring faces share exact edges.

    Returns (triangles, parent index of each new triangle). Boolean results often have a vertex of one face
    halfway along the edge of another; tools that follow faces through shared edges would otherwise treat
    those two faces as unconnected."""
    V, F = weld(tris)
    faces = [(tuple(f), i) for i, f in enumerate(F)]
    out = []
    while faces:
        (a, b, c), parent = faces.pop()
        for (i, j, k) in ((a, b, c), (b, c, a), (c, a, b)):
            e = V[j] - V[i]
            L2 = e @ e
            if L2 < 1e-24:
                continue
            t = (V - V[i]) @ e / L2
            dist = np.linalg.norm(V - V[i] - np.outer(t, e), axis=1)
            cand = np.nonzero((t > 1e-9) & (t < 1 - 1e-9) & (dist < tol * max(1.0, np.sqrt(L2))))[0]
            cand = [v for v in cand if v not in (i, j, k)]
            if cand:
                v = min(cand, key=lambda q: abs(t[q] - 0.5))
                faces.append(((i, v, k), parent))
                faces.append(((v, j, k), parent))
                break
        else:
            out.append(((a, b, c), parent))
    out.sort(key=lambda x: x[1])
    return V[np.array([f for f, _ in out])], np.array([p for _, p in out])


def shells(tris, tol=1e-5):
    """Split triangles into edge-connected shells. Returns list of index arrays into tris."""
    if len(tris) == 0:
        return []
    _, F = weld(tris, tol)
    parent = np.arange(F.max() + 1)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, c in F:
        for u, v in ((a, b), (b, c)):
            ru, rv = find(u), find(v)
            if ru != rv:
                parent[ru] = rv
    roots = np.array([find(f[0]) for f in F])
    return [np.nonzero(roots == r)[0] for r in np.unique(roots)]


def tri_normals(tris):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    area2 = np.linalg.norm(n, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        un = n / area2[:, None]
    return un, area2 / 2


def signed_volume(tris):
    return float(np.einsum("ij,ij->i", tris[:, 0], np.cross(tris[:, 1], tris[:, 2])).sum() / 6.0)


def right_handed(r):
    """Columns are right, up, back. Make det +1 by flipping the first column if needed."""
    r = np.array(r, dtype=float)
    if np.linalg.det(r) < 0:
        r[:, 0] = -r[:, 0]
    return r


# WedgePart local geometry (Roblox): size (sx, sy, sz); the cross-section in the YZ plane is the right
# triangle bottom-front (-sy/2, -sz/2), bottom-back (-sy/2, +sz/2), top-back (+sy/2, +sz/2):
# the full faces are the bottom (-Y) and the back (+Z); the slope faces up and forward (+Y, -Z).

def wedge_for_right_triangle(d, b, a, normal, thickness, flush=True):
    """Wedge whose triangular face is the right triangle (d, b, a) with the right angle at d.

    The wedge is `thickness` deep along the triangle normal. With flush=True its outer face lies on the
    triangle's plane (it extends inward, against `normal`); otherwise it is centred on the plane.
    Returns (pos, R, size) or None if degenerate.
    """
    zb = d - b
    ya = a - d
    sz, sy = np.linalg.norm(zb), np.linalg.norm(ya)
    if sz < MIN_SIZE or sy < MIN_SIZE:
        return None
    Z, Y = zb / sz, ya / sy
    X = np.cross(Y, Z)
    pos = d + Y * (sy / 2) - Z * (sz / 2)
    if flush:
        pos = pos - normal * (thickness / 2)
    return pos, np.column_stack([X, Y, Z]), np.array([thickness, sy, sz])


def triangle_to_wedges(p0, p1, p2, thickness, flush=True):
    """Split a triangle into two right triangles at the foot of the altitude onto its longest edge,
    and return one wedge for each (degenerate halves are dropped)."""
    pts = [np.asarray(p, float) for p in (p0, p1, p2)]
    n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
    ln = np.linalg.norm(n)
    if ln < 1e-12:
        return []
    n /= ln
    for k in range(3):  # a right angle at one corner: the triangle is a single wedge
        d, b, a = pts[k], pts[(k + 1) % 3], pts[(k + 2) % 3]
        u, v = b - d, a - d
        if abs(u @ v) <= 1e-9 * np.linalg.norm(u) * np.linalg.norm(v):
            w = wedge_for_right_triangle(d, b, a, n, thickness, flush)
            return [w] if w is not None else []
    edges = [(1, 2, 0), (2, 0, 1), (0, 1, 2)]  # (b, c, a): a is opposite edge bc
    b_i, c_i, a_i = max(edges, key=lambda e: np.sum((pts[e[1]] - pts[e[0]]) ** 2))
    a, b, c = pts[a_i], pts[b_i], pts[c_i]
    u = (c - b) / np.linalg.norm(c - b)
    d = b + np.dot(a - b, u) * u
    out = []
    for far in (b, c):
        w = wedge_for_right_triangle(d, far, a, n, thickness, flush)
        if w is not None:
            out.append(w)
    return out


def wedge_triangle(pos, R, size):
    """World-space corners of a wedge's triangular cross-section at its centre plane (for checks)."""
    _, sy, sz = size
    loc = np.array([[0, -sy / 2, -sz / 2], [0, -sy / 2, sz / 2], [0, sy / 2, sz / 2]])
    return loc @ R.T + pos


# --------------------------------------------------------------------------- roblox instances

_ref = [0]


def _next_ref():
    _ref[0] += 1
    return f"RBX{_ref[0]:08X}"


@dataclass(eq=False)
class Inst:
    cls: str
    name: str
    props: list = field(default_factory=list)  # (xml_type, name, value)
    children: list = field(default_factory=list)
    ref: str = field(default_factory=lambda: _next_ref())

    def get(self, name, default=None):
        for _, n, v in self.props:
            if n == name:
                return v
        return default

    def set(self, xml_type, name, value):
        """Set a property, replacing any existing value of that name."""
        self.props = [p for p in self.props if p[1] != name] + [(xml_type, name, value)]
        return self

    def add(self, *children):
        self.children.extend(children)
        return children[0] if len(children) == 1 else children


def cframe_xml(tag, name, pos, R):
    R = np.asarray(R, float)
    vals = list(pos) + [R[0, 0], R[0, 1], R[0, 2], R[1, 0], R[1, 1], R[1, 2], R[2, 0], R[2, 1], R[2, 2]]
    keys = ["X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22"]
    body = "".join(f"<{k}>{_num(v)}</{k}>" for k, v in zip(keys, vals))
    if tag == "OptionalCoordinateFrame":
        return f'<OptionalCoordinateFrame name="{name}"><CFrame>{body}</CFrame></OptionalCoordinateFrame>'
    return f'<CoordinateFrame name="{name}">{body}</CoordinateFrame>'


def _num(v):
    v = float(v)
    if abs(v) < 1e-12:
        v = 0.0
    return f"{v:.9g}"


def model(name, children=None, pivot=None):
    m = Inst("Model", name, children=children or [])
    if pivot is not None:
        m.props.append(("pivot", "WorldPivotData", (np.asarray(pivot, float), np.eye(3))))
    return m


PART_SHAPE = {"Ball": 0, "Block": 1, "Cylinder": 2}


def part(name, pos, R, size, mat, cls="Part", shape="Block", anchored=True):
    """A Roblox Part / WedgePart. R columns are the part's right, up and back axes (studs, world)."""
    size = np.maximum(np.asarray(size, float), MIN_SIZE)
    mname, mtoken = mat.roblox_material()
    p = Inst(cls, name)
    p.props += [
        ("bool", "Anchored", anchored),
        ("cframe", "CFrame", (np.asarray(pos, float), right_handed(R) if cls == "Part" else np.asarray(R, float))),
        ("Color3uint8", "Color3uint8", mat.color3uint8()),
        ("token", "Material", mtoken),
        ("Vector3", "size", size),
        ("float", "Transparency", mat.transparency()),
        ("token", "TopSurface", 0),
        ("token", "BottomSurface", 0),
        ("bool", "CastShadow", mat.alpha >= 0.999),
    ]
    if cls == "Part":
        p.props.append(("token", "shape", PART_SHAPE[shape]))
    if mat.emissive:
        p.props.append(("float", "Reflectance", 0.0))
    return p


def _prop_xml(t, name, v):
    if t == "raw":
        return v
    if t == "ref":
        return f'<Ref name="{name}">{v.ref if v is not None else "null"}</Ref>'
    if t == "double":
        return f'<double name="{name}">{_num(v)}</double>'
    if t == "source":
        return f'<ProtectedString name="{name}"><![CDATA[{v}]]></ProtectedString>'
    if t == "physics":
        density, friction, elasticity, fw, ew = v
        return (f'<PhysicalProperties name="{name}"><CustomPhysics>true</CustomPhysics>'
                f'<Density>{_num(density)}</Density><Friction>{_num(friction)}</Friction>'
                f'<Elasticity>{_num(elasticity)}</Elasticity><FrictionWeight>{_num(fw)}</FrictionWeight>'
                f'<ElasticityWeight>{_num(ew)}</ElasticityWeight></PhysicalProperties>')
    if t == "bool":
        return f'<bool name="{name}">{"true" if v else "false"}</bool>'
    if t == "string":
        return f'<string name="{name}">{escape(str(v))}</string>'
    if t in ("token", "int"):
        return f'<{t} name="{name}">{int(v)}</{t}>'
    if t == "float":
        return f'<float name="{name}">{_num(v)}</float>'
    if t == "Color3uint8":
        return f'<Color3uint8 name="{name}">{int(v)}</Color3uint8>'
    if t == "Vector3":
        return f'<Vector3 name="{name}"><X>{_num(v[0])}</X><Y>{_num(v[1])}</Y><Z>{_num(v[2])}</Z></Vector3>'
    if t == "cframe":
        return cframe_xml("CoordinateFrame", name, *v)
    if t == "pivot":
        return cframe_xml("OptionalCoordinateFrame", name, *v)
    raise ValueError(t)


def _inst_xml(inst, out, depth):
    pad = "  " * depth
    out.append(f'{pad}<Item class="{inst.cls}" referent="{inst.ref}">')
    props = "".join(_prop_xml(*p) for p in [("string", "Name", inst.name)] + inst.props)
    out.append(f"{pad}  <Properties>{props}</Properties>")
    for c in inst.children:
        _inst_xml(c, out, depth + 1)
    out.append(f"{pad}</Item>")


def write_rbxmx(root, path):
    out = ['<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" '
           'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
           'xsi:noNamespaceSchemaLocation="http://www.roblox.com/roblox.xsd" version="4">',
           "  <External>null</External>", "  <External>nil</External>"]
    _inst_xml(root, out, 1)
    out.append("</roblox>\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


def read_rbxmx_tree(path):
    """Parse an .rbxmx into Inst trees (one per top-level Item). Properties are kept as raw XML, except
    CFrame and size of parts, which are parsed so geometry can be read and changed."""
    import xml.etree.ElementTree as ET
    roots = []

    def conv(item):
        inst = Inst(item.get("class"), "")
        pr = item.find("Properties")
        for el in (pr if pr is not None else []):
            name = el.get("name")
            if el.tag == "string" and name == "Name":
                inst.name = el.text or ""
            elif el.tag == "CoordinateFrame" and name == "CFrame":
                v = [float(el.find(k).text) for k in ("X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12",
                                                      "R20", "R21", "R22")]
                inst.props.append(("cframe", "CFrame", (np.array(v[:3]), np.array(v[3:]).reshape(3, 3))))
            elif el.tag == "Vector3" and name in ("size", "Size"):
                inst.props.append(("Vector3", "size", np.array([float(el.find(k).text) for k in "XYZ"])))
            elif el.tag == "OptionalCoordinateFrame" and name == "WorldPivotData" and el.find("CFrame") is not None:
                c = el.find("CFrame")
                v = [float(c.find(k).text) for k in ("X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12",
                                                     "R20", "R21", "R22")]
                inst.props.append(("pivot", "WorldPivotData", (np.array(v[:3]), np.array(v[3:]).reshape(3, 3))))
            elif el.tag == "token" and name == "shape":
                inst.props.append(("token", "shape", int(el.text)))
            else:
                inst.props.append(("raw", name, ET.tostring(el, encoding="unicode").strip()))
        for c in item.findall("Item"):
            inst.children.append(conv(c))
        return inst

    for item in ET.parse(path).getroot().findall("Item"):
        roots.append(conv(item))
    return roots


def count_parts(inst):
    own = 1 if inst.cls in ("Part", "WedgePart") else 0
    return own + sum(count_parts(c) for c in inst.children)


# --------------------------------------------------------------------------- glb out

def write_glb_chunks(path, j, binbuf):
    """Write glTF JSON and its binary buffer as a .glb."""
    binbuf = bytearray(binbuf)
    while len(binbuf) % 4:
        binbuf.append(0)
    j["buffers"] = [{"byteLength": len(binbuf)}]
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    out = bytearray(b"glTF") + struct.pack("<II", 2, 28 + len(js) + len(binbuf))
    out += struct.pack("<I", len(js)) + b"JSON" + js + struct.pack("<I", len(binbuf)) + b"BIN\x00" + binbuf
    open(path, "wb").write(out)


def write_glb(path, groups, mats, stud_m=STUD_M):
    """groups: list of (name, pivot_studs, tris_studs (N,3,3), mat_ids (N,)). Flat-shaded, metres."""
    binbuf = bytearray()
    j = {"asset": {"version": "2.0", "generator": "sculta tools/roblox"},
         "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [],
         "materials": [], "accessors": [], "bufferViews": []}
    used = sorted({int(m) for _, _, _, mids in groups for m in mids})
    remap = {m: i for i, m in enumerate(used)}
    for m in used:
        mt = mats[m]
        e = {"name": mt.name, "pbrMetallicRoughness": {
            "baseColorFactor": [srgb_to_linear(c) for c in mt.color] + [mt.alpha],
            "metallicFactor": mt.metallic, "roughnessFactor": mt.roughness}}
        if mt.alpha < 0.999:
            e["alphaMode"] = "BLEND"
        if mt.emissive:
            e["emissiveFactor"] = [srgb_to_linear(c) for c in mt.color]
        j["materials"].append(e)

    def add(arr, target):
        while len(binbuf) % 4:
            binbuf.append(0)
        o = len(binbuf)
        binbuf.extend(arr.tobytes())
        j["bufferViews"].append({"buffer": 0, "byteOffset": o, "byteLength": arr.nbytes, "target": target})
        return len(j["bufferViews"]) - 1

    for name, pivot, tris, mids in groups:
        if len(tris) == 0:
            continue
        pivot_m = np.asarray(pivot, float) * stud_m
        prims = []
        for m in np.unique(mids):
            T = tris[mids == m] * stud_m - pivot_m
            P = T.reshape(-1, 3).astype(np.float32)
            n, _ = tri_normals(T)
            N = np.repeat(np.nan_to_num(n), 3, axis=0).astype(np.float32)
            idx = np.arange(len(P), dtype=np.uint32)
            pa = len(j["accessors"])
            j["accessors"].append({"bufferView": add(P, 34962), "componentType": 5126, "count": len(P),
                                   "type": "VEC3", "min": P.min(0).tolist(), "max": P.max(0).tolist()})
            j["accessors"].append({"bufferView": add(N, 34962), "componentType": 5126, "count": len(N),
                                   "type": "VEC3"})
            j["accessors"].append({"bufferView": add(idx, 34963), "componentType": 5125, "count": len(idx),
                                   "type": "SCALAR"})
            prims.append({"attributes": {"POSITION": pa, "NORMAL": pa + 1}, "indices": pa + 2,
                          "material": remap[int(m)]})
        j["meshes"].append({"name": name, "primitives": prims})
        node = {"name": name, "mesh": len(j["meshes"]) - 1}
        if np.any(np.abs(pivot_m) > 1e-9):
            node["translation"] = pivot_m.tolist()
        j["nodes"].append(node)
        j["scenes"][0]["nodes"].append(len(j["nodes"]) - 1)
    write_glb_chunks(path, j, binbuf)


# --------------------------------------------------------------------------- parts -> triangles (previews/tests)

def _box_tris():
    c = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1),
         (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return c[np.array(f)]


def _wedge_tris():
    # vertices: x in {-.5,.5}; (y,z) in {(-.5,-.5) bf, (-.5,.5) bb, (.5,.5) tb}
    v = np.array([[x, y, z] for x in (-.5, .5) for (y, z) in ((-.5, -.5), (-.5, .5), (.5, .5))])
    f = [(0, 2, 1), (3, 4, 5), (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (0, 3, 5), (0, 5, 2)]
    return v[np.array(f)]


def _cyl_tris(seg=24):
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ring = np.column_stack([np.cos(a), np.sin(a)]) * 0.5
    t = []
    for i in range(seg):
        p, q = ring[i], ring[(i + 1) % seg]
        L0, L1 = [-.5, p[0], p[1]], [-.5, q[0], q[1]]
        R0, R1 = [.5, p[0], p[1]], [.5, q[0], q[1]]
        t += [[L0, R0, R1], [L0, R1, L1], [[-.5, 0, 0], L1, L0], [[.5, 0, 0], R0, R1]]
    return np.array(t)


def _ball_tris(seg=16):
    t = []
    for i in range(seg // 2):
        th0, th1 = np.pi * i / (seg // 2), np.pi * (i + 1) / (seg // 2)
        for k in range(seg):
            p0, p1 = 2 * np.pi * k / seg, 2 * np.pi * (k + 1) / seg
            P = lambda th, ph: [0.5 * np.sin(th) * np.cos(ph), 0.5 * np.cos(th), 0.5 * np.sin(th) * np.sin(ph)]
            a, b, c, d = P(th0, p0), P(th0, p1), P(th1, p1), P(th1, p0)
            t += [[a, b, c], [a, c, d]]
    return np.array(t)


def _outward(t):
    """Wind every face of a convex unit shape away from its centroid."""
    c = t.reshape(-1, 3).mean(0)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    flip = np.einsum("ij,ij->i", n, t.mean(1) - c) < 0
    t = t.copy()
    t[flip] = t[flip][:, ::-1]
    return t


_SHAPES = {k: _outward(v) for k, v in
           {"Block": _box_tris(), "Wedge": _wedge_tris(), "Cylinder": _cyl_tris(), "Ball": _ball_tris()}.items()}
assert abs(signed_volume(_SHAPES["Block"]) - 1) < 1e-9 and abs(signed_volume(_SHAPES["Wedge"]) - 0.5) < 1e-9
assert signed_volume(_SHAPES["Cylinder"]) > 0.7 and signed_volume(_SHAPES["Ball"]) > 0.45


def part_triangles(inst):
    """Triangles (studs) of a Part/WedgePart instance, for previews and tests."""
    props = {n: v for _, n, v in inst.props}
    pos, R = props["CFrame"]
    size = props["size"]
    kind = "Wedge" if inst.cls == "WedgePart" else {0: "Ball", 1: "Block", 2: "Cylinder"}[props.get("shape", 1)]
    loc = _SHAPES[kind] * size
    return loc @ np.asarray(R).T + pos


def iter_parts(inst):
    if inst.cls in ("Part", "WedgePart"):
        yield inst
    for c in inst.children:
        yield from iter_parts(c)


# --------------------------------------------------------------------------- final z-fight guard

def resolve_fights(root, max_drop=0.02):
    """Remove microscopic parts that still overlap another part's face (floating-point leftovers).

    Runs the z-fight check on the finished model. For each visible overlap the smaller of the two parts is
    removed, but only if it is a sliver no wider than `max_drop` studs (5x that for a plate already at
    Roblox's minimum thickness, which only happens in sub-millimetre geometry); of two exact duplicates, and of
    two minimum-thickness plates on either side of one sub-millimetre wall, one is always removed (a Part
    renders from both sides). Anything else larger is reported as unresolved, never hidden. Returns (removed, unresolved).
    """
    import check_zfight as cz
    removed = 0
    for _ in range(10):
        insts = list(iter_parts(root))
        T, pid = [], []
        for k, p in enumerate(insts):
            t = part_triangles(p)
            T.append(t)
            pid.append(np.full(len(t), k))
        T, pid = np.concatenate(T), np.concatenate(pid)
        vis, _ = cz.check(T, pid, np.zeros(len(T), bool))
        if not vis:
            return removed, 0
        drop, unresolved = set(), 0
        for a, b, _ in vis:
            pa, pb = (dict((nm, v) for _, nm, v in insts[k].props) for k in (a, b))
            if (insts[a].cls == insts[b].cls and np.allclose(pa["size"], pb["size"], atol=1e-6)
                    and np.allclose(pa["CFrame"][0], pb["CFrame"][0], atol=1e-6)
                    and np.allclose(pa["CFrame"][1], pb["CFrame"][1], atol=1e-6)):
                drop.add(id(insts[b]))  # exact duplicate: one copy is enough
                continue
            sa, sb = pa["size"], pb["size"]
            if min(sa) <= MIN_SIZE * 1.01 and min(sb) <= MIN_SIZE * 1.01:
                # two minimum-thickness plates on the two sides of a wall thinner than any plate: one Part
                # shows from both sides, so the smaller one goes
                na = pa["CFrame"][1][:, int(np.argmin(sa))]
                nb = pb["CFrame"][1][:, int(np.argmin(sb))]
                if abs(na @ nb) > 0.9:
                    small = a if np.prod(np.sort(sa)[1:]) <= np.prod(np.sort(sb)[1:]) else b
                    drop.add(id(insts[small]))
                    continue
            k, s = (a, sa) if np.prod(np.sort(sa)[1:]) <= np.prod(np.sort(sb)[1:]) else (b, sb)
            # width (thickness is the smallest side); a plate already squeezed to Roblox's minimum thickness
            # only exists in sub-millimetre geometry, so it may be a little wider
            if np.sort(s)[1] <= (5 * max_drop if min(s) <= MIN_SIZE * 1.01 else max_drop):
                drop.add(id(insts[k]))
            else:
                unresolved += 1
        if not drop:
            return removed, unresolved
        removed += len(drop)

        def prune(inst):
            inst.children = [c for c in inst.children if id(c) not in drop]
            for c in inst.children:
                prune(c)
        prune(root)
    return removed, 0
