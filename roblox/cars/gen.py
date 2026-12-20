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
    arches = ", ".join(vec(x, y, 0.32) for x in (ax, -ax) for y in (ty + 0.02, -ty - 0.02))
    s.add("body", f"box({f(L)}, {f(W)}, 0.52) | cut(box(0.98, 0.5, 0.76), at=[{arches}]) | move(0, 0, 0.6) | {red}")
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
    box(s, "seat_row", (0.5, 1.3, 0.18), (-0.1, 0, 1.08), grey)
    box(s, "seat_back", (0.14, 1.3, 0.4), (-0.38, 0, 1.3), grey)
    box(s, "seat_front", (0.5, 1.3, 0.18), (0.5, 0, 1.08), grey)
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
    arches = ", ".join(vec(x, y, 0.3) for x in (ax, -ax) for y in (ty + 0.02, -ty - 0.02))
    s.add("body", f"box({f(L)}, {f(W)}, 0.55) | bevel(vertical, 0.1, segs=2) | bevel(top_rim, 0.05, segs=2) | cut(cyl(0.45, 0.5, axis=y), at=[{arches}]) | move(0, 0, 0.6) | {blue}")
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

# ----------------------------------------------------------------------------- yellow supercar (lofted meshes + Parts)
def supercar():
    s = Scene()
    yel = mat("paint", (1.0, 0.82, 0.02), 0.35, 0.25)
    blk = mat("carbon", (0.05, 0.05, 0.06), 0.3, 0.4)
    glass = mat("glass", (0.05, 0.1, 0.14), 0.1, 0.05, alpha=0.85)
    tyre = mat("rubber", (0.04, 0.04, 0.05), 0.0, 0.9)
    rim = mat("rim", (0.1, 0.1, 0.12), 0.7, 0.35)
    lamp = mat("lamp", (1.0, 0.97, 0.8), emissive=(1.0, 0.95, 0.7))
    L, W = 4.8, 2.05; wr, ww = 0.37, 0.32; ax = 1.45; ty = W / 2 - 0.15

    def top(x):   # roofline height at x (front +x)
        pts = [(2.4, 0.40), (2.0, 0.5), (1.3, 0.62), (0.6, 0.82), (0.1, 1.12), (-0.5, 1.14), (-1.2, 1.0), (-1.9, 0.92), (-2.4, 0.86)]
        for (x1, z1), (x2, z2) in zip(pts, pts[1:]):
            if x2 <= x <= x1: return z2 + (z1 - z2) * (x - x2) / (x1 - x2)
        return pts[0][1] if x > 0 else pts[-1][1]
    def half(x):  # half width
        pts = [(2.4, 0.55), (2.1, 0.8), (1.5, 0.96), (0.8, 1.02), (-0.4, 1.02), (-1.4, 1.0), (-2.0, 0.98), (-2.4, 0.9)]
        for (x1, w1), (x2, w2) in zip(pts, pts[1:]):
            if x2 <= x <= x1: return w2 + (w1 - w2) * (x - x2) / (x1 - x2)
        return pts[0][1] if x > 0 else pts[-1][1]
    stations = [2.4, 2.1, 1.7, 1.3, 0.8, 0.3, -0.2, -0.7, -1.2, -1.7, -2.1, -2.4]
    zb = 0.22
    def section(x, shrink=1.0, lift=0.0, bottom=None):
        w = half(x) * shrink; zt = top(x) + lift; b = zb if bottom is None else bottom; h = zt - b
        # (y, z) corners, chamfered shoulders; loft is built along local z then turned so local z -> world +x
        poly = [(-w * 0.9, b), (w * 0.9, b), (w, b + h * 0.32), (w * 0.93, b + h * 0.72), (w * 0.62, zt), (-w * 0.62, zt), (-w * 0.93, b + h * 0.72), (-w, b + h * 0.32)]
        return poly
    def loft(stns, shrink=1.0, lift=0.0, bottom=None):
        # after rot(0,90,0): local (px, py, pz) -> world (pz, py, -px); so px = -z_world, py = y_world, stack position = x
        secs = []
        for x in stns:
            poly = section(x, shrink, lift, bottom)
            secs.append(f"({f(x)}, [" + ",".join(f"({f(-z)},{f(y)})" for y, z in poly) + "])")
        return "loft([" + ",".join(reversed(secs) if False else secs) + "]) | rot(0, 90, 0)"
    # loft stacks run along local z; sort ascending so the local +z is world +x
    asc = sorted(stations)
    arch_at = ", ".join(vec(x, y, wr) for x in (ax, -ax) for y in (ty + 0.05, -ty - 0.05))
    s.add("body", loft(asc) + f" | bevel(all, 0.025) | cut(cyl({f(wr + 0.1)}, 0.55, axis=y, segs=24), at=[{arch_at}]) | {yel}")
    cab = [x for x in asc if -1.2 <= x <= 0.8]
    s.add("glass", loft(cab, shrink=0.78, lift=0.012, bottom=0.8) + f" | {glass}")
    # side intakes, carbon skirts, splitter, diffuser, wing
    for yy in (1, -1):
        s.add("skirt", f"box(2.4, 0.12, 0.1) | move(0, {f(yy * 1.0)}, 0.3) | {blk}")
        s.add("intake", f"box(0.5, 0.05, 0.22) | rot(0, 0, {f(-yy * 18)}) | move(-0.55, {f(yy * 1.01)}, 0.66) | {blk}")
    s.add("splitter", f"box(0.35, {f(W - 0.6)}, 0.05) | move(2.3, 0, 0.2) | {blk}")
    s.add("diffuser", f"box(0.4, {f(W - 0.4)}, 0.14) | move(-2.35, 0, 0.3) | {blk}")
    for yy in (1, -1):
        s.add("headlight", f"box(0.4, 0.22, 0.03) | rot(0, 0, {f(-yy * 24)}) | move(2.0, {f(yy * 0.55)}, {f(top(2.0) + 0.012)}) | {lamp}")
        s.add("wing_post", f"box(0.1, 0.06, 0.34) | move(-2.2, {f(yy * 0.5)}, 1.05) | {blk}")
        s.add("wing_plate", f"box(0.5, 0.04, 0.16) | move(-2.25, {f(yy * 0.98)}, 1.28) | {blk}")
        s.add("mirror", f"box(0.14, 0.12, 0.09) | move(0.5, {f(yy * 0.88)}, {f(top(0.5) - 0.12)}) | {blk}")
    s.add("wing", f"box(0.55, {f(W - 0.1)}, 0.04) | rot(0, 6, 0) | move(-2.25, 0, 1.33) | {blk}")
    for yy in (0.42, -0.42):
        s.add("vent", f"box(0.55, 0.3, 0.03) | move(-1.25, {f(yy)}, {f(top(-1.25) + 0.008)}) | {blk}")
    for xx, yy in ((ax, ty), (ax, -ty), (-ax, ty), (-ax, -ty)):
        wheel(s, xx, yy, wr, ww, tyre, rim, 6, mat("rim", (0.02, 0.02, 0.03), 0.7, 0.35), hub=True)
    return s

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    sedan().write(f"{here}/sedan.sculta", "# Red Roblox-style sedan. Front is +x, z up, metres, about 4.3 m (15 studs). Generated by gen.py.")
    classic().write(f"{here}/classic.sculta", "# Light-blue classic saloon. Front is +x, z up, metres. Generated by gen.py.")
    supercar().write(f"{here}/supercar.sculta", "# Yellow supercar: lofted mesh body, Parts for wing, wheels and lights. Front is +x, z up, metres. Generated by gen.py.")
    print("wrote sedan, classic, supercar")
