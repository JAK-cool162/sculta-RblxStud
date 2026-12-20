#!/usr/bin/env python3
"""Writes the three car scenes (sedan.sculta, classic.sculta, supercar.sculta) in this folder.

Cars face +x, z is up, metres, ground at z = 0. Plain boxes and axis-aligned cylinders are exported by sculta-roblox as native
Roblox Parts; anything bevelled, cut or lofted stays a mesh. So the blocky sedans are mostly Parts with a cut-out body shell
as a mesh, and the supercar is mostly meshes with Parts for the wing, wheels and lights.
"""
import math, os

def f(v): return f"{v:.3f}".rstrip("0").rstrip(".") if abs(v) > 1e-9 else "0"
def vec(*a): return "(" + ", ".join(f(x) for x in a) + ")"

class Scene:
    def __init__(self): self.lines = []; self.n = {}
    def name(self, base):
        self.n[base] = self.n.get(base, 0) + 1
        return base if self.n[base] == 1 else f"{base}_{self.n[base]}"
    def add(self, base, expr): self.lines.append(f"{self.name(base)} = {expr}")
    def raw(self, s): self.lines.append(s)
    def write(self, path, header):
        with open(path, "w") as fh: fh.write(header.rstrip() + "\n\n" + "\n".join(self.lines) + "\n")

def mat(name, rgb, metallic=0.0, rough=0.5, alpha=None, emissive=None):
    s = f'mat("{name}", color={vec(*rgb)}, metallic={f(metallic)}, roughness={f(rough)}'
    if alpha is not None: s += f", alpha={f(alpha)}"
    if emissive: s += f", emissive={vec(*emissive)}"
    return s + ")"

def box(sc, base, size, centre, m, rot=None, bevel=None):
    e = f"box({f(size[0])}, {f(size[1])}, {f(size[2])})"
    if bevel: e += f" | bevel(all, {f(bevel)})"
    if rot: e += f" | rot({f(rot[0])}, {f(rot[1])}, {f(rot[2])})"
    e += f" | move({f(centre[0])}, {f(centre[1])}, {f(centre[2])}) | {m}"
    sc.add(base, e)

def beam(sc, base, p, q, t, m):
    """A square-section Block from p to q (any direction)."""
    d = [q[i] - p[i] for i in range(3)]; L = math.sqrt(sum(x * x for x in d))
    b = math.degrees(math.acos(max(-1, min(1, d[2] / L)))); c = math.degrees(math.atan2(d[1], d[0]))
    mid = [(p[i] + q[i]) / 2 for i in range(3)]
    sc.add(base, f"box({f(t)}, {f(t)}, {f(L)}) | rot(0, {f(b)}, 0) | rot(0, 0, {f(c)}) | move({vec(*mid)}) | {m}")

def slab(sc, base, size, centre, pitch, m):
    """A thin Block tilted about y (pitch>0 leans the top toward -x, i.e. a raked windshield)."""
    sc.add(base, f"box({f(size[0])}, {f(size[1])}, {f(size[2])}) | rot(0, {f(pitch)}, 0) | move({vec(*centre)}) | {m}")

def wheel(sc, x, y, r, w, tyre, rim, spokes=5, spoke_m=None, hub=True):
    side = 1 if y > 0 else -1
    sc.add("tyre", f"cyl({f(r)}, {f(w)}, axis=y, segs=24) | move({vec(x, y, r)}) | {tyre}")
    sc.add("rim", f"cyl({f(r * 0.66)}, {f(w * 1.04)}, axis=y, segs=24) | move({vec(x, y, r)}) | {rim}")
    if spokes:
        for k in range(spokes):
            a = 360.0 * k / spokes
            sc.add("spoke", f"box({f(r * 1.18)}, {f(w * 0.18)}, {f(r * 0.1)}) | rot(0, {f(a)}, 0) | move({vec(x, y + side * w * 0.52, r)}) | {spoke_m}")
    if hub:
        sc.add("hubcap", f"cyl({f(r * 0.16)}, {f(w * 1.2)}, axis=y, segs=16) | move({vec(x, y, r)}) | {rim}")

# ----------------------------------------------------------------------------- red sedan (all Parts but the body shell)
def sedan():
    s = Scene()
    red = mat("paint", (0.72, 0.18, 0.17), 0.1, 0.45)
    dark = mat("trim", (0.1, 0.12, 0.17), 0.0, 0.8)
    glass = mat("glass", (0.72, 0.85, 0.95), 0.0, 0.05, alpha=0.4)
    white = mat("plastic", (0.92, 0.93, 0.95), 0.0, 0.4)
    grey = mat("seat", (0.8, 0.82, 0.84), 0.0, 0.8)
    tyre = mat("rubber", (0.06, 0.06, 0.07), 0.0, 0.9)
    rim = mat("rim", (0.78, 0.8, 0.84), 0.6, 0.3)
    L, W = 4.3, 1.8; wr, ww = 0.36, 0.26; ax = 1.35; ty = W / 2 - 0.1
    # body shell with square wheel arches cut out: becomes one MeshPart
    # wheel arches cut just wide enough for the tyre, and only as deep as the tyre is wide, so the wheel fills the notch
    aw = 2 * wr + 0.1
    arches = ", ".join(vec(x, y, 0.24 + 0.5 * 0.66) for x in (ax, -ax) for y in (ty + 0.03, -ty - 0.03))
    s.add("body", f"box({f(L)}, {f(W)}, 0.52) | cut(box({f(aw)}, {f(ww + 0.08)}, 0.66), at=[{arches}]) | move(0, 0, 0.6) | {red}")
    # dark wheel-well liners behind the tyres close the notch from the inside
    for xx in (ax, -ax):
        for yy in (ty - ww / 2 - 0.05, -(ty - ww / 2 - 0.05)):
            box(s, "wheel_well", (aw, 0.04, 0.56), (xx, yy, 0.58), dark)
    # hood (two slabs with a seam) and boot lid
    for yy in (0.44, -0.44): box(s, "hood", (1.55, 0.86, 0.12), (1.3, yy, 0.92), red)
    box(s, "boot", (1.0, W - 0.04, 0.12), (-1.55, 0, 0.92), red)
    # cabin: floor pan to roof, pillars, glass
    box(s, "roof", (1.55, 1.64, 0.09), (-0.4, 0, 1.6), red)
    for yy in (0.8, -0.8):
        beam(s, "a_pillar", (0.58, yy, 0.98), (0.3, yy * 0.97, 1.56), 0.09, red)
        beam(s, "c_pillar", (-1.1, yy, 0.98), (-1.12, yy * 0.97, 1.56), 0.1, red)
        box(s, "door_sill", (1.7, 0.08, 0.1), (-0.25, yy, 1.0), red)
    slab(s, "windshield", (0.05, 1.5, 0.68), (0.44, 0, 1.28), -22, glass)
    slab(s, "rear_glass", (0.05, 1.5, 0.6), (-1.1, 0, 1.28), 22, glass)
    for yy in (0.81, -0.81): box(s, "side_glass", (1.5, 0.04, 0.5), (-0.3, yy, 1.28), glass)
    box(s, "seat_front", (0.45, 1.3, 0.18), (0.08, 0, 1.08), grey)
    box(s, "seat_front_back", (0.12, 1.3, 0.4), (-0.18, 0, 1.3), grey)
    box(s, "seat_rear", (0.45, 1.3, 0.18), (-0.72, 0, 1.08), grey)
    box(s, "seat_rear_back", (0.12, 1.3, 0.4), (-0.98, 0, 1.3), grey)
    # nose: bumper, grille, headlights
    box(s, "bumper_f", (0.3, W + 0.1, 0.22), (L / 2 + 0.05, 0, 0.4), dark)
    box(s, "bumper_r", (0.3, W + 0.1, 0.22), (-L / 2 - 0.05, 0, 0.4), dark)
    box(s, "grille", (0.06, 0.62, 0.3), (L / 2 + 0.01, 0, 0.7), white)
    box(s, "grille_dark", (0.07, 0.5, 0.2), (L / 2 + 0.012, 0, 0.7), dark)
    for yy in (0.66, -0.66):
        box(s, "headlight", (0.06, 0.34, 0.2), (L / 2 + 0.01, yy, 0.72), white)
        box(s, "taillight", (0.06, 0.34, 0.16), (-L / 2 - 0.01, yy, 0.74), mat("tail", (0.8, 0.05, 0.05), emissive=(0.5, 0, 0)))
    for xx, yy in ((ax, ty), (ax, -ty), (-ax, ty), (-ax, -ty)):
        wheel(s, xx, yy, wr, ww, tyre, rim, 5, dark)
    return s

# ----------------------------------------------------------------------------- blue classic (bevelled body = meshes, trim = Parts)
def classic():
    s = Scene()
    blue = mat("paint", (0.62, 0.82, 0.96), 0.05, 0.5)
    glass = mat("glass", (0.7, 0.85, 0.95), 0.0, 0.05, alpha=0.4)
    trim = mat("trim", (0.5, 0.52, 0.56), 0.2, 0.6)
    white = mat("plastic", (0.95, 0.95, 0.96), 0.0, 0.4)
    amber = mat("lamp", (1.0, 0.7, 0.1), emissive=(0.8, 0.5, 0.05))
    tyre = mat("rubber", (0.06, 0.06, 0.07), 0.0, 0.9)
    rim = mat("rim", (0.7, 0.72, 0.76), 0.6, 0.3)
    dark = mat("seat", (0.12, 0.12, 0.14), 0.0, 0.9)
    L, W = 4.6, 1.78; wr, ww = 0.34, 0.24; ax = 1.4; ty = W / 2 - 0.12
    arches = ", ".join(vec(x, y, wr) for x in (ax, -ax) for y in (ty + 0.04, -ty - 0.04))
    s.add("body", f"box({f(L)}, {f(W)}, 0.55) | bevel(vertical, 0.1, segs=2) | bevel(top_rim, 0.05, segs=2) | cut(cyl({f(wr + 0.07)}, {f(ww + 0.1)}, axis=y, segs=24), at=[{arches}]) | move(0, 0, 0.6) | {blue}")
    for xx in (ax, -ax):
        for yy in (ty - ww / 2 - 0.05, -(ty - ww / 2 - 0.05)):
            box(s, "wheel_well", (2 * (wr + 0.07), 0.04, 0.52), (xx, yy, 0.6), dark)
    s.add("hood", f"box(1.7, {f(W - 0.06)}, 0.1) | bevel(all, 0.03) | rot(0, -2.5, 0) | move(1.35, 0, 0.9) | {blue}")
    s.add("boot", f"box(1.1, {f(W - 0.06)}, 0.1) | bevel(all, 0.03) | move(-1.7, 0, 0.9) | {blue}")
    s.add("cabin", f"loft([(0.88, [(-1.35,-0.8),(0.55,-0.8),(0.55,0.8),(-1.35,0.8)]), (1.5, [(-1.1,-0.7),(0.2,-0.7),(0.2,0.7),(-1.1,0.7)])]) | bevel(all, 0.02) | {glass}")
    box(s, "roof", (1.5, 1.5, 0.08), (-0.45, 0, 1.54), blue, bevel=0.02)
    for yy in (0.72, -0.72):
        beam(s, "a_pillar", (0.52, yy * 1.1, 0.9), (0.2, yy, 1.52), 0.08, blue)
        beam(s, "c_pillar", (-1.32, yy * 1.1, 0.9), (-1.1, yy, 1.52), 0.1, blue)
        box(s, "chrome_strip", (3.9, 0.03, 0.04), (0, yy * 1.27, 0.7), white)
    box(s, "bumper_f", (0.22, W + 0.08, 0.16), (L / 2 + 0.06, 0, 0.42), trim)
    box(s, "bumper_r", (0.22, W + 0.08, 0.16), (-L / 2 - 0.06, 0, 0.42), trim)
    box(s, "plate", (0.04, 0.5, 0.12), (L / 2 + 0.18, 0, 0.4), white)
    box(s, "grille", (0.06, 0.6, 0.24), (L / 2 + 0.01, 0, 0.72), mat("trim", (0.15, 0.15, 0.17)))
    for yy in (0.62, -0.62):
        box(s, "headlight", (0.06, 0.3, 0.2), (L / 2 + 0.01, yy, 0.72), white)
        box(s, "indicator", (0.06, 0.12, 0.2), (L / 2 + 0.01, yy * 1.28, 0.72), amber)
        box(s, "taillight", (0.06, 0.34, 0.14), (-L / 2 - 0.01, yy, 0.76), mat("tail", (0.8, 0.05, 0.05), emissive=(0.5, 0, 0)))
        box(s, "mirror", (0.12, 0.1, 0.1), (0.35, yy * 1.35, 1.02), blue, bevel=0.02)
    box(s, "seat_f", (0.5, 1.2, 0.5), (0.0, 0, 1.0), dark)
    box(s, "seat_r", (0.5, 1.2, 0.5), (-0.8, 0, 1.0), dark)
    for xx, yy in ((ax, ty), (ax, -ty), (-ax, ty), (-ax, -ty)):
        wheel(s, xx, yy, wr, ww, tyre, rim, 5, trim)
    return s

# ----------------------------------------------------------------------------- yellow supercar (smooth lofted meshes + Parts)
def smooth_interp(pts, x):
    """Cosine interpolation through (x, value) points listed from front (large x) to back."""
    for (x1, v1), (x2, v2) in zip(pts, pts[1:]):
        if x2 <= x <= x1:
            t = (x1 - x) / (x1 - x2); t = (1 - math.cos(math.pi * t)) / 2
            return v1 + (v2 - v1) * t
    return pts[0][1] if x > 0 else pts[-1][1]

def supercar():
    s = Scene()
    yel = mat("paint", (1.0, 0.8, 0.0), 0.3, 0.2)
    blk = mat("carbon", (0.04, 0.04, 0.05), 0.3, 0.4)
    glass = mat("glass", (0.03, 0.07, 0.1), 0.1, 0.05, alpha=0.9)
    tyre = mat("rubber", (0.03, 0.03, 0.04), 0.0, 0.9)
    rimm = mat("rim", (0.06, 0.06, 0.07), 0.6, 0.35)
    lamp = mat("lamp", (1.0, 0.96, 0.75), emissive=(1.0, 0.92, 0.6))
    W = 2.1; wr, ww = 0.38, 0.34; ax = 1.5; ty = 0.84
    TOP = [(2.4, 0.42), (2.2, 0.46), (1.9, 0.52), (1.5, 0.58), (1.1, 0.66), (0.75, 0.82), (0.4, 1.02), (0.0, 1.15), (-0.5, 1.15), (-1.0, 1.07), (-1.5, 1.0), (-2.0, 0.95), (-2.4, 0.88)]
    WID = [(2.4, 0.78), (2.2, 0.93), (1.9, 1.02), (1.5, 1.06), (1.1, 1.06), (0.5, 1.04), (-0.2, 1.03), (-0.8, 1.06), (-1.4, 1.1), (-2.0, 1.08), (-2.4, 0.96)]
    top = lambda x: smooth_interp(TOP, x)
    half = lambda x: smooth_interp(WID, x)
    zb = 0.26
    def section(x, shrink=1.0, lift=0.0, bottom=None, pts=16, e=2.7):
        w = half(x) * shrink; zt = top(x) + lift; b = zb if bottom is None else bottom; h = zt - b
        poly = []
        for k in range(pts):
            t = -math.pi / 2 + 2 * math.pi * k / pts
            c, sn = math.cos(t), math.sin(t)
            u = 0.5 + 0.5 * math.copysign(abs(sn) ** (2 / e), sn)          # 0 bottom .. 1 top
            wy = w * math.copysign(abs(c) ** (2 / e), c) * (1 - 0.32 * u ** 1.6)   # tumblehome: roof narrower than hips
            poly.append((wy, b + h * u))
        return poly
    def loft(stns, **kw):
        secs = []
        for x in stns:
            poly = section(x, **kw)
            # after rot(0,90,0): local (px, py, pz) -> world (pz, py, -px), so px = -z_world, py = y_world, stack position = x
            secs.append(f"({f(x)}, [" + ",".join(f"({f(-z)},{f(y)})" for y, z in poly) + "])")
        return "loft([" + ",".join(secs) + "]) | rot(0, 90, 0)"
    def surface_z(x, y):
        """Height of the body's upper surface at (x, y), found on a fine cross-section."""
        poly = section(x, pts=96)
        best = None
        for (y1, z1), (y2, z2) in zip(poly, poly[1:] + poly[:1]):
            if z1 < zb + 0.3 and z2 < zb + 0.3: continue
            if (y1 - y) * (y2 - y) <= 0 and y1 != y2:
                z = z1 + (z2 - z1) * (y - y1) / (y2 - y1)
                best = z if best is None else max(best, z)
        return best if best is not None else top(x)
    def side_y(x, z):
        """Half width of the body at height z (outermost point of the section at that height)."""
        poly = section(x, pts=96); best = 0.0
        for (y1, z1), (y2, z2) in zip(poly, poly[1:] + poly[:1]):
            if (z1 - z) * (z2 - z) <= 0 and z1 != z2:
                yy = y1 + (y2 - y1) * (z - z1) / (z2 - z1); best = max(best, abs(yy))
        return best
    asc = [round(2.4 - 0.2 * i, 3) for i in range(25)][::-1]
    arch_at = ", ".join(vec(x, y, wr) for x in (ax, -ax) for y in (ty + 0.06, -ty - 0.06))
    s.add("body", loft(asc) + f" | cut(cyl({f(wr + 0.09)}, {f(ww + 0.12)}, axis=y, segs=24), at=[{arch_at}]) | {yel}")
    cab = [x for x in asc if -0.9 <= x <= 0.9]
    s.add("glass", loft(cab, shrink=0.8, lift=0.012, bottom=0.74) + f" | {glass}")
    # black front bumper with a wide intake, rocker sills, rear diffuser
    s.add("bumper", f"box(0.45, 1.75, 0.18) | bevel(all, 0.05, segs=2) | move(2.28, 0, 0.3) | {blk}")
    for yy in (0.55, -0.55):
        s.add("intake", f"box(0.05, 0.5, 0.12) | move(2.51, {f(yy)}, 0.3) | {mat('trim', (0.0, 0.0, 0.0))}")
    s.add("splitter", f"box(0.25, 1.5, 0.04) | move(2.55, 0, 0.17) | {blk}")
    for yy in (1, -1):
        s.add("rocker", f"box(2.0, 0.1, 0.12) | move(0, {f(yy * (side_y(0.0, 0.31) - 0.03))}, 0.31) | {blk}")
        s.add("side_intake", f"box(0.55, 0.05, 0.24) | rot(0, 0, {f(-yy * 14)}) | move(-0.65, {f(yy * (side_y(-0.65, 0.62) - 0.01))}, 0.62) | {blk}")
        s.add("headlight", f"box(0.42, 0.2, 0.03) | rot(0, 0, {f(-yy * 22)}) | move(2.0, {f(yy * 0.58)}, {f(surface_z(2.0, 0.58) + 0.006)}) | {lamp}")
        s.add("mirror", f"box(0.14, 0.1, 0.08) | move(0.45, {f(yy * (side_y(0.45, 0.78) + 0.01))}, 0.78) | {blk}")
        s.add("wing_post", f"box(0.1, 0.06, 0.34) | move(-2.15, {f(yy * 0.5)}, 1.05) | {blk}")
        s.add("wing_plate", f"box(0.5, 0.04, 0.16) | move(-2.2, {f(yy * 0.98)}, 1.3) | {blk}")
    s.add("diffuser", f"box(0.4, 1.5, 0.14) | move(-2.4, 0, 0.32) | {blk}")
    s.add("wing", f"box(0.55, {f(W - 0.1)}, 0.04) | rot(0, 6, 0) | move(-2.2, 0, 1.35) | {blk}")
    for yy in (0.4, -0.4):
        s.add("engine_vent", f"box(0.6, 0.3, 0.03) | move(-1.3, {f(yy)}, {f(surface_z(-1.3, yy) + 0.005)}) | {blk}")
    for xx, yy in ((ax, ty), (ax, -ty), (-ax, ty), (-ax, -ty)):
        wheel(s, xx, yy, wr, ww, tyre, rimm, 10, mat("rim", (0.1, 0.1, 0.12), 0.6, 0.35), hub=True)
    return s

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    sedan().write(f"{here}/sedan.sculta", "# Red Roblox-style sedan. Front is +x, z up, metres, about 4.3 m (15 studs). Generated by gen.py.")
    classic().write(f"{here}/classic.sculta", "# Light-blue classic saloon. Front is +x, z up, metres. Generated by gen.py.")
    supercar().write(f"{here}/supercar.sculta", "# Yellow supercar: lofted mesh body, Parts for wing, wheels and lights. Front is +x, z up, metres. Generated by gen.py.")
    print("wrote sedan, classic, supercar")
