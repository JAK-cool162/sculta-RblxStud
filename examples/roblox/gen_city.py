#!/usr/bin/env python3
"""Generates city.sculta: a detailed 200x200-stud pastel city map for Roblox (units: studs, Z-up).

  python3 gen_city.py > city.sculta
  sculta-roblox build city.sculta --out-dir out --format all --view iso

Big, plain shapes (ground, lots, building bodies, towers) are named parts, so exact boxes become
plain Roblox Parts. Small repeated detail (windows, lamps, trees, markings, ...) is merged per
material into `decor_*` meshes, which keeps the part count low. The script language limits a list
to 512 items, so those meshes are chunked.
"""
import math
import random

random.seed(11)
out = []

# --------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------
def fnum(x):
    s = f"{x:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def mat(name, c, rough=0.8, extra=""):
    return f'mat("{name}", color=({fnum(c[0])},{fnum(c[1])},{fnum(c[2])}), roughness={rough}{extra})'


def block(name, w, d, h, x, y, z0, m):
    """Axis-aligned named box standing on z0, centred on (x, y)."""
    out.append(f"{name} = box({fnum(w)},{fnum(d)},{fnum(h)}, at=({fnum(x)},{fnum(y)},{fnum(z0 + h / 2)})) | {m}")


class Union:
    """Collects small shapes of one material; emitted as <=480-item chunks (the list limit is 512)."""

    def __init__(self, name, m, tri_cap=18000):
        self.name, self.m, self.items = name, m, []

    def box(self, w, d, h, x, y, z0):
        self.items.append(("box", (w, d, h, x, y, z0 + h / 2)))

    def cyl(self, r, h, x, y, z0, segs=6, axis="z"):
        c = (x, y, z0 + h / 2) if axis == "z" else (x, y, z0)
        self.items.append(("cyl" + axis, (r, h, segs) + c))

    def cone(self, r0, r1, h, x, y, z0, segs=8):
        self.items.append(("cone", (r0, r1, h, segs, x, y, z0 + h / 2)))

    def sphere(self, r, x, y, z, segs=8, rings=5):
        self.items.append(("sph", (r, segs, rings, x, y, z)))

    def rcyl(self, r, h, x, y, z, rot, segs=5):
        self.items.append(("rcyl", (r, h, segs, x, y, z) + tuple(rot)))

    def emit(self):
        tmpl = {
            "box": ("box(a,b,c, at=(d,e,f))", "(a,b,c,d,e,f)"),
            "cylx": ('cyl(a,b,segs=c, axis="x", at=(d,e,f))', "(a,b,c,d,e,f)"),
            "cyly": ('cyl(a,b,segs=c, axis="y", at=(d,e,f))', "(a,b,c,d,e,f)"),
            "cylz": ("cyl(a,b,segs=c, at=(d,e,f))", "(a,b,c,d,e,f)"),
            "cone": ("cone(a,b,c,segs=d, at=(e,f,g))", "(a,b,c,d,e,f,g)"),
            "sph": ("sphere(a,segs=b,rings=c, at=(d,e,f))", "(a,b,c,d,e,f)"),
            "rcyl": ("cyl(a,b,segs=c, at=(d,e,f), rot=(g,h,i))", "(a,b,c,d,e,f,g,h,i)"),
        }
        # Same-kind runs go into one comprehension; kinds are '+'-joined, 480 items per mesh part.
        chunks, cur, count = [], {}, 0
        for kind, vals in self.items:
            cur.setdefault(kind, []).append(vals)
            count += 1
            if count >= 480:
                chunks.append(cur)
                cur, count = {}, 0
        if cur:
            chunks.append(cur)
        for i, ch in enumerate(chunks):
            parts = []
            for kind, rows in ch.items():
                expr, tup = tmpl[kind]
                body = ",".join("(" + ",".join(fnum(v) for v in r) + ")" for r in rows)
                parts.append(f"[{expr} for {tup} in [{body}]]")
            nm = self.name if len(chunks) == 1 else f"{self.name}_{i + 1}"
            out.append(f"{nm} = " + " + ".join(parts) + f" | {self.m}")


def rects_overlap(a, b, m=0.0):
    return not (a[2] + m <= b[0] or b[2] + m <= a[0] or a[3] + m <= b[1] or b[3] + m <= a[1])


# --------------------------------------------------------------------------------------------
# palette
# --------------------------------------------------------------------------------------------
PAL = {
    "yellow": (0.98, 0.90, 0.50), "lav": (0.72, 0.66, 0.96), "pink": (0.96, 0.62, 0.60),
    "mint": (0.76, 0.90, 0.70), "sky": (0.76, 0.86, 0.96), "orange": (0.96, 0.72, 0.42),
    "cream": (0.93, 0.90, 0.80), "dark": (0.20, 0.20, 0.23), "white": (0.90, 0.91, 0.94),
}
ASPHALT = mat("asphalt", (0.09, 0.09, 0.10), 0.95)
CONCRETE = mat("concrete", (0.70, 0.70, 0.72), 0.9)
ROOF = mat("roof", (0.45, 0.47, 0.60), 0.6)

# --------------------------------------------------------------------------------------------
# ground: asphalt base, raised sidewalk lots, outer rim and parapet
# --------------------------------------------------------------------------------------------
block("base", 200, 200, 2, 0, 0, -2, ASPHALT)

LOTS = {  # name: (x0, y0, x1, y1)
    "nw": (-82, 13, -55, 56), "n_left": (-82, 56, 23, 82), "n_right": (29, 56, 82, 82),
    "e_up": (55, 13, 82, 56), "e_low": (55, -36, 82, 7), "s_right": (3, -82, 82, -36),
    "s_left": (-82, -82, -3, -36), "w_low": (-82, -36, -55, 7),
    "in_left": (-49, -30, -3, 50), "in_right": (3, -30, 49, 50),
}
TONES = [0.80, 0.77, 0.83, 0.79, 0.82]
for i, (nm, (x0, y0, x1, y1)) in enumerate(LOTS.items()):
    t = TONES[i % len(TONES)]
    col = (0.50, 0.72, 0.42) if nm == "w_low" else (t, t, t + 0.01)
    block(f"lot_{nm}", x1 - x0, y1 - y0, 0.3, (x0 + x1) / 2, (y0 + y1) / 2, 0,
          mat("grass" if nm == "w_low" else "sidewalk", col, 0.95 if nm == "w_low" else 0.9))
RIM = mat("rim", (0.82, 0.82, 0.84), 0.9)
block("rim_s", 200, 10, 0.3, 0, -95, 0, RIM)
block("rim_w", 10, 180, 0.3, -95, 0, 0, RIM)
block("rim_e", 10, 180, 0.3, 95, 0, 0, RIM)
block("rim_n_l", 28, 10, 0.3, -86, 95, 0, RIM)
block("rim_n_r", 72, 10, 0.3, 64, 95, 0, RIM)
# parapet wall along the outer edge (open where the spawn deck joins)
WALL = mat("parapet_wall", (0.88, 0.88, 0.90), 0.9)
block("wall_s", 200, 1, 1.4, 0, -99.5, 0.3, WALL)
block("wall_w", 1, 198, 1.4, -99.5, 0, 0.3, WALL)
block("wall_e", 1, 198, 1.4, 99.5, 0, 0.3, WALL)
block("wall_n_l", 28, 1, 1.4, -86, 99.5, 0.3, WALL)
block("wall_n_r", 72, 1, 1.4, 64, 99.5, 0.3, WALL)

# --------------------------------------------------------------------------------------------
# shared detail unions
# --------------------------------------------------------------------------------------------
glass = Union("decor_windows", mat("window", (0.25, 0.38, 0.60), 0.2))
glass_t = Union("decor_tower_windows", mat("tower_window", (0.30, 0.45, 0.68), 0.15))
trim = Union("decor_trim", mat("trim", (0.86, 0.86, 0.88), 0.8))
plinth = Union("decor_plinths", mat("plinth", (0.36, 0.36, 0.40), 0.9))
roofs = Union("decor_roofs", ROOF)
darks = Union("decor_dark", mat("dark_metal", (0.17, 0.17, 0.20), 0.7))
awn_r = Union("decor_awning_red", mat("awning_red", (0.85, 0.30, 0.28), 0.8))
awn_b = Union("decor_awning_blue", mat("awning_blue", (0.30, 0.50, 0.85), 0.8))
awn_g = Union("decor_awning_green", mat("awning_green", (0.35, 0.70, 0.45), 0.8))
solar = Union("decor_solar", mat("solar", (0.14, 0.24, 0.50), 0.3, ", metallic=0.4"))
lanes = Union("decor_lane_marks", mat("lane_yellow", (0.96, 0.80, 0.15), 0.8))
zebra = Union("decor_crosswalks", mat("crosswalk", (0.93, 0.93, 0.93), 0.8))
lamp_glow = Union("decor_lamp_glow", mat("lamp", (1.0, 0.92, 0.6), 0.4, ", emissive=(1,0.9,0.5), emissive_strength=2"))
trunks = Union("decor_trunks", mat("bark", (0.42, 0.27, 0.18), 1.0))
canopy = Union("decor_canopy", mat("leaf", (0.27, 0.64, 0.30), 0.9))
canopy2 = Union("decor_canopy_light", mat("leaf_light", (0.45, 0.78, 0.38), 0.9))
bushes = Union("decor_bushes", mat("bush", (0.22, 0.52, 0.26), 0.95))
water = Union("decor_water", mat("water", (0.40, 0.70, 0.95, 0.7), 0.1, ", transmission=0.4"))
cones = Union("decor_cones", mat("cone", (0.98, 0.50, 0.10), 0.7))
stone = Union("decor_stone", mat("stone", (0.62, 0.62, 0.64), 0.9))
wheels = Union("decor_wheels", mat("tyre", (0.05, 0.05, 0.06), 0.9))
car_glass = Union("decor_car_glass", mat("car_glass", (0.20, 0.27, 0.38), 0.2))
CARCOL = {
    "red": (0.85, 0.15, 0.12), "blue": (0.25, 0.50, 0.90), "yellow": (0.95, 0.80, 0.20),
    "white": (0.92, 0.92, 0.94), "green": (0.25, 0.65, 0.40),
}
car_body = {k: Union(f"decor_car_{k}", mat(f"car_{k}", c, 0.4)) for k, c in CARCOL.items()}

buildings = []  # (x0,y0,x1,y1) of every solid, for tree/lamp avoidance


def lot_of(x, y):
    for nm, (x0, y0, x1, y1) in LOTS.items():
        if x0 <= x <= x1 and y0 <= y <= y1:
            return nm
    return None


# --------------------------------------------------------------------------------------------
# buildings
# --------------------------------------------------------------------------------------------
def windows(x, y, w, d, h, z0, door=True, faces="SENW", target=glass, pane_h=1.5, pitch_floor=3.0):
    floors = max(1, int((h - 1.2) // pitch_floor))
    for face in faces:
        along = w if face in "SN" else d
        cols = max(1, int((along - 2) // 3.6))
        pitch = (along - 2) / cols
        pw = min(2.1, pitch - 1.0)
        for c in range(cols):
            off = -along / 2 + 1 + pitch * (c + 0.5)
            for k in range(floors):
                z = z0 + 1.3 + k * pitch_floor
                if door and face == "S" and k == 0 and abs(off) < 1.9:
                    continue
                if face == "S":
                    target.box(pw, 0.3, pane_h, x + off, y - d / 2 - 0.05, z)
                elif face == "N":
                    target.box(pw, 0.3, pane_h, x + off, y + d / 2 + 0.05, z)
                elif face == "E":
                    target.box(0.3, pw, pane_h, x + w / 2 + 0.05, y + off, z)
                else:
                    target.box(0.3, pw, pane_h, x - w / 2 - 0.05, y + off, z)


def building(i, kind, x, y, w, d, h, tiers=0):
    z0 = 0.3
    rect = (x - w / 2, y - d / 2, x + w / 2, y + d / 2)
    buildings.append(rect)
    body = mat("wall_" + kind, PAL[kind], 0.8)
    block(f"b{i}_body", w, d, h, x, y, z0, body)
    plinth.box(w + 0.5, d + 0.5, 0.9, x, y, z0)
    windows(x, y, w, d, h, z0)
    top = z0 + h
    # cornice + parapet
    trim.box(w + 0.6, d + 0.6, 0.4, x, y, top)
    for sx, sy, bw, bd in ((0, d / 2 - 0.2, w, 0.4), (0, -d / 2 + 0.2, w, 0.4),
                           (w / 2 - 0.2, 0, 0.4, d - 0.8), (-w / 2 + 0.2, 0, 0.4, d - 0.8)):
        trim.box(bw, bd, 0.7, x + sx, y + sy, top + 0.4)
    roofs.box(w - 1.2, d - 1.2, 0.2, x, y, top + 0.4)
    # door + awning on the south face
    darks.box(1.7, 0.3, 2.3, x, y - d / 2 - 0.05, z0)
    (awn_r, awn_b, awn_g)[i % 3].box(3.2, 1.3, 0.25, x, y - d / 2 - 0.7, z0 + 2.6)
    # optional upper tier (setback)
    rtop = top + 0.6
    if tiers and h >= 8:
        tw, td, th = w * 0.6, d * 0.6, 3.6
        block(f"b{i}_tier", tw, td, th, x, y, rtop, body)
        windows(x, y, tw, td, th, rtop, door=False, faces="SE", pitch_floor=3.6)
        trim.box(tw + 0.5, td + 0.5, 0.35, x, y, rtop + th)
        rtop += th + 0.35
    # rooftop clutter
    for _ in range(random.randint(1, 3)):
        ax = x + random.uniform(-w / 2 + 2, w / 2 - 2) * (0.5 if tiers else 1)
        ay = y + random.uniform(-d / 2 + 2, d / 2 - 2) * (0.5 if tiers else 1)
        if tiers and abs(ax - x) < w * 0.3 and abs(ay - y) < d * 0.3:
            ax = x + w * 0.38
        darks.box(2.0, 1.6, 1.1, ax, ay, rtop)
        darks.box(1.2, 1.0, 0.25, ax, ay, rtop + 1.1)
    if i % 3 == 0:  # water tank
        tx, ty = x - w / 2 + 2.2, y + d / 2 - 2.2
        trunks.cyl(1.1, 2.0, tx, ty, rtop, segs=8)
        for dx, dy in ((-0.7, -0.7), (0.7, -0.7), (-0.7, 0.7), (0.7, 0.7)):
            darks.box(0.15, 0.15, 1.0, tx + dx, ty + dy, rtop - 0.2 if False else rtop)
        stone.cone(1.25, 0.2, 0.7, tx, ty, rtop + 2.0, segs=8)
    if i % 4 == 1:  # antenna
        darks.cyl(0.09, 4.5, x + w / 2 - 1.5, y - d / 2 + 1.5, rtop, segs=5)
        darks.box(1.2, 0.08, 0.08, x + w / 2 - 1.5, y - d / 2 + 1.5, rtop + 3.8)


CITY = [
    ("yellow", -70, 68, 14, 14, 7, 0), ("lav", -67, 36, 18, 14, 7, 0), ("lav", -68, -60, 22, 18, 9, 1),
    ("yellow", -42, -64, 20, 14, 8, 0), ("pink", -14, -62, 16, 14, 12, 1), ("yellow", 32, -62, 20, 14, 8, 0),
    ("orange", 66, -62, 22, 16, 8, 0), ("mint", 68, -27, 16, 14, 10, 1), ("white", 69, -6, 12, 18, 5, 0),
    ("lav", 66, 24, 16, 14, 8, 0), ("pink", 68, 46, 16, 14, 11, 1), ("lav", 66, 72, 14, 14, 7, 0),
    ("yellow", -52, 68, 12, 12, 7, 0), ("lav", 13, 68, 12, 12, 8, 0), ("mint", 44, 68, 14, 12, 9, 1),
    ("cream", -34, 38, 14, 12, 7, 0), ("mint", 36, 32, 14, 12, 8, 0), ("lav", -36, -14, 12, 14, 6, 0),
    ("dark", 32, -14, 22, 18, 10, 0), ("white", -10, 24, 10, 8, 5, 0), ("yellow", 10, 40, 10, 9, 6, 0),
    ("sky", -22, 12, 10, 8, 5, 0), ("cream", 12, 10, 9, 8, 5, 0),
]
for i, (k, x, y, w, d, h, t) in enumerate(CITY):
    nm = lot_of(x, y)
    assert nm, f"building {i} outside lots"
    l = LOTS[nm]
    assert l[0] <= x - w / 2 and x + w / 2 <= l[2] and l[1] <= y - d / 2 and y + d / 2 <= l[3], f"building {i} leaves lot {nm}"
    building(i, k, x, y, w, d, h, t)
for i in range(len(buildings)):
    for j in range(i + 1, len(buildings)):
        assert not rects_overlap(buildings[i], buildings[j]), f"buildings {i},{j} overlap"

# --------------------------------------------------------------------------------------------
# twin towers on a shared podium, with skybridge, crown and antennas
# --------------------------------------------------------------------------------------------
TW = mat("wall_tower", PAL["sky"], 0.55)
block("tower_podium", 34, 17, 4, -12.5, 66, 0.3, mat("podium", (0.55, 0.60, 0.68), 0.7))
buildings.append((-29.5, 57.5, 4.5, 74.5))
plinth.box(34.8, 17.8, 0.8, -12.5, 66, 0.3)
darks.box(5, 0.3, 3, -12.5, 57.3, 0.3)  # lobby door
awn_b.box(9, 1.6, 0.3, -12.5, 56.6, 3.4)
for j, x in enumerate((-21.5, -4.5)):
    base = 4.3
    block(f"tower{j}_body", 15, 15, 52, x, 66, base, TW)
    windows(x, 66, 15, 15, 52, base, door=False, target=glass_t, pane_h=1.9, pitch_floor=3.4)
    for px in (-7.5, 7.5):  # corner piers
        for py in (-7.5, 7.5):
            trim.box(0.9, 0.9, 52.4, x + px, 66 + py, base)
    top = base + 52
    trim.box(16, 16, 0.6, x, 66, top)
    block(f"tower{j}_crown", 11, 11, 4, x, 66, top + 0.6, TW)
    trim.box(11.6, 11.6, 0.4, x, 66, top + 4.6)
    darks.box(4, 4, 2.5, x, 66, top + 5.0)
    darks.cyl(0.18, 9, x, 66, top + 7.5, segs=6)
    lamp_glow.sphere(0.45, x, 66, top + 16.7, segs=6, rings=4)
# skybridge + red banner between the towers
block("skybridge", 4.2, 5, 3.2, -13, 66, 30, mat("bridge", (0.60, 0.66, 0.74), 0.5))
glass.box(0.3, 3.2, 1.6, -10.9, 66, 30.8)
block("tower_banner", 0.5, 0.4, 24, -13, 57.4, 6, mat("banner", (0.85, 0.15, 0.15), 0.6))

# --------------------------------------------------------------------------------------------
# lane markings and crosswalks
# --------------------------------------------------------------------------------------------
ROADS_H = [(0, 86, -82, 82), (0, -86, -82, 82)]            # ring N/S: y, x-range
ROADS_V = [(86, 0, -82, 82), (-86, 0, -82, 82)]            # ring E/W
for (_, ry, a, b) in ROADS_H:
    for x in range(a + 3, b - 2, 7):
        lanes.box(3.2, 0.35, 0.05, x, ry, 0.0)
for (rx, _, a, b) in ROADS_V:
    for y in range(a + 3, b - 2, 7):
        lanes.box(0.35, 3.2, 0.05, rx, y, 0.0)
for y in (53, -33):                                        # inner loop N/S
    for x in range(-48, 49, 7):
        lanes.box(3.2, 0.3, 0.05, x, y, 0.0)
for x in (52, -52):                                        # inner loop E/W
    for y in range(-30, 51, 7):
        lanes.box(0.3, 3.2, 0.05, x, y, 0.0)
for y in range(-30, 51, 7):                                # centre street
    lanes.box(0.3, 3.2, 0.05, 0, y, 0.0)
for x in range(-80, -54, 6):                               # links
    lanes.box(3.0, 0.3, 0.05, x, 10, 0.0)
    lanes.box(3.0, 0.3, 0.05, -x, 10, 0.0)


def crosswalk_h(cx, cy, w=6.0):   # stripes run across a road that runs in x
    for k in range(-2, 3):
        zebra.box(0.9, w * 0.9, 0.05, cx + k * 1.8, cy, 0.0)


def crosswalk_v(cx, cy, w=6.0):
    for k in range(-2, 3):
        zebra.box(w * 0.9, 0.9, 0.05, cx, cy + k * 1.8, 0.0)


for (cx, cy) in ((-78, 10), (78, 10)):
    crosswalk_h(cx, cy)
for (cx, cy) in ((-52, 56), (52, 56), (-52, -36), (52, -36)):
    crosswalk_v(cx, cy, 6)
for (cx, cy) in ((0, 76), (0, -76)):
    crosswalk_v(cx, cy, 6)
for (cx, cy) in ((26, 76), (0, -42)):
    crosswalk_v(cx, cy)
crosswalk_h(-85.9 + 0, 70)  # west ring crossing near the park

# --------------------------------------------------------------------------------------------
# park: grass lot, dirt plaza, bare trees with branches, benches, paths, swings
# --------------------------------------------------------------------------------------------
dirt = Union("decor_dirt", mat("dirt", (0.45, 0.31, 0.21), 1.0))
dirt.box(17, 15, 0.1, -66, -24, 0.3)
paths = Union("decor_paths", mat("path", (0.78, 0.74, 0.66), 1.0))
paths.box(2.4, 42, 0.08, -78, -15, 0.3)
paths.box(24, 2.4, 0.08, -66, -6, 0.3)
benches = Union("decor_benches", mat("bench_wood", (0.55, 0.38, 0.22), 0.9))
for (bx, by, vert) in ((-75.5, -12, True), (-75.5, -24, True), (-60, -30, False), (-72, -33, False)):
    if vert:
        benches.box(0.9, 3, 0.25, bx, by, 0.3 + 0.9)
        benches.box(0.25, 3, 0.8, bx - 0.4, by, 0.3 + 1.0)
        darks.box(0.2, 0.2, 0.9, bx, by - 1.2, 0.3)
        darks.box(0.2, 0.2, 0.9, bx, by + 1.2, 0.3)
    else:
        benches.box(3, 0.9, 0.25, bx, by, 0.3 + 0.9)
        benches.box(3, 0.25, 0.8, bx, by - 0.4, 0.3 + 1.0)
        darks.box(0.2, 0.2, 0.9, bx - 1.2, by, 0.3)
        darks.box(0.2, 0.2, 0.9, bx + 1.2, by, 0.3)
for gx in range(3):
    for gy in range(3):
        tx, ty = -72 + gx * 6 + random.uniform(-0.6, 0.6), -29 + gy * 5.5 + random.uniform(-0.6, 0.6)
        trunks.cone(0.5, 0.22, 6.6, tx, ty, 0.3, segs=6)
        for k in range(3):  # three branches
            ang = random.uniform(0, 360)
            rx = random.choice((-35, 35))
            trunks.rcyl(0.22, 3.4, tx + math.cos(math.radians(ang)) * 0.9, ty + math.sin(math.radians(ang)) * 0.9,
                        0.3 + 5.0 + k * 0.5, (rx, random.uniform(-35, 35), ang), segs=5)
# swing set
SX, SY = -62, 2
for dx in (-3, 3):
    darks.rcyl(0.15, 4.2, SX + dx, SY - 1.0, 2.4, (-14, 0, 0), segs=5)
    darks.rcyl(0.15, 4.2, SX + dx, SY + 1.0, 2.4, (14, 0, 0), segs=5)
darks.rcyl(0.14, 6.6, SX, SY, 4.35, (0, 90, 0), segs=5)
for dx in (-1.2, 1.2):
    benches.box(0.9, 0.5, 0.15, SX + dx, SY, 1.3)
    darks.box(0.05, 0.05, 3.0, SX + dx - 0.35, SY, 1.4)
    darks.box(0.05, 0.05, 3.0, SX + dx + 0.35, SY, 1.4)
# hedge around the park
for k in range(8):
    bushes.sphere(1.2, -81 + 0 * k, -34 + k * 5.6, 0.3 + 0.8, segs=8, rings=4)

# --------------------------------------------------------------------------------------------
# central plaza fountain and parking lot with solar canopy
# --------------------------------------------------------------------------------------------
FX, FY = 12, -14
stone.cyl(5.2, 0.9, FX, FY, 0.3, segs=20)
water.cyl(4.6, 0.75, FX, FY, 0.4, segs=20)
stone.cyl(0.9, 2.6, FX, FY, 1.2, segs=10)
stone.cyl(2.0, 0.35, FX, FY, 2.4, segs=14)
water.cyl(1.7, 0.2, FX, FY, 2.75, segs=14)
buildings.append((FX - 5.4, FY - 5.4, FX + 5.4, FY + 5.4))

PX0, PX1, PY0, PY1 = 5, 21, -78, -44   # parking pad in s_right
asph_pad = Union("decor_parking_pad", mat("pad", (0.16, 0.16, 0.18), 0.95))
asph_pad.box(PX1 - PX0, PY1 - PY0, 0.06, (PX0 + PX1) / 2, (PY0 + PY1) / 2, 0.3)
stall_lines = Union("decor_stall_lines", mat("stall", (0.95, 0.95, 0.95), 0.8))
for k in range(5):
    stall_lines.box(0.18, 6, 0.04, PX0 + 1 + k * 3.7, -52, 0.36)
    stall_lines.box(0.18, 6, 0.04, PX0 + 1 + k * 3.7, -70, 0.36)
for row_y in (-52, -70):
    for k, col in zip(range(4), ("white", "blue", "red", "yellow")):
        if random.random() < 0.7:
            cx = PX0 + 2.85 + k * 3.7
            car_body[col].box(2.0, 4.4, 1.1, cx, row_y, 0.36 + 0.4)
            car_glass.box(1.8, 2.2, 0.8, cx, row_y, 0.36 + 1.5)
            for wx in (-0.95, 0.95):
                for wy in (-1.4, 1.4):
                    wheels.cyl(0.5, 0.35, cx + wx, row_y + wy, 0.36 + 0.5, segs=8, axis="x")
for k in range(2):                                           # solar canopy over the lower row
    for c in range(3):
        sx = PX0 + 3.0 + c * 5.0
        solar.box(4.6, 12.0, 0.25, sx, -70, 4.2 + k * 0.0)
        for dy in (-5.0, 5.0):
            darks.box(0.3, 0.3, 3.9, sx - 2.0, -70 + dy, 0.36)
    break
buildings.append((PX0, PY0, PX1, PY1))

# --------------------------------------------------------------------------------------------
# lamps, traffic lights, hydrants
# --------------------------------------------------------------------------------------------
lamps = []
for x in range(-76, 80, 14):
    lamps += [(x, 80.9), (x, -80.9)]
for y in range(-76, 80, 14):
    lamps += [(80.9, y), (-80.9, y)]
for x in range(-42, 46, 14):
    lamps += [(x, 48.2), (x, -28.2)]
for y in range(-24, 50, 14):
    lamps += [(47.8, y), (-47.8, y)]
lamp_count = 0
for (lx, ly) in lamps:
    if lot_of(lx, ly) is None:
        continue
    if any(rects_overlap((lx - 1, ly - 1, lx + 1, ly + 1), b) for b in buildings):
        continue
    darks.cyl(0.18, 6.5, lx, ly, 0.3, segs=6)
    dx = -1.0 if lx > 0 and abs(lx) > 60 else 1.0 if abs(lx) > 60 else 0
    dy = -1.0 if ly > 0 and abs(ly) > 60 and abs(lx) <= 60 else 1.0 if abs(ly) > 60 and abs(lx) <= 60 else 0
    darks.box(1.2 if dx else 0.3, 1.2 if dy else 0.3, 0.2, lx + dx * 0.5, ly + dy * 0.5, 6.7)
    lamp_glow.box(0.9 if dx else 0.5, 0.9 if dy else 0.5, 0.25, lx + dx * 0.9, ly + dy * 0.9, 6.45)
    lamp_count += 1
tl_g = Union("decor_signal_green", mat("signal_green", (0.2, 0.9, 0.4), 0.4, ", emissive=(0.2,1,0.4), emissive_strength=2"))
tl_r = Union("decor_signal_red", mat("signal_red", (0.95, 0.2, 0.2), 0.4, ", emissive=(1,0.2,0.2), emissive_strength=2"))
for (tx, ty, g) in ((49.6, -31.6, True), (-49.6, 51.6, True), (49.6, 51.6, False), (-49.6, -31.6, False)):
    darks.cyl(0.2, 5.2, tx, ty, 0.3, segs=6)
    darks.box(0.7, 0.7, 2.0, tx, ty, 5.5)
    (tl_g if g else tl_r).box(0.4, 0.2, 0.4, tx, ty - 0.45, 6.9)
hyd = Union("decor_hydrants", mat("hydrant", (0.85, 0.15, 0.12), 0.7))
for (hx, hy) in ((-81, 30), (81, -30), (-4, -81), (47, 18), (-47, 30), (30, 81)):
    hyd.cyl(0.35, 0.9, hx, hy, 0.3, segs=8)
    hyd.cone(0.45, 0.1, 0.3, hx, hy, 1.2, segs=8)

# --------------------------------------------------------------------------------------------
# trees and bushes on sidewalks
# --------------------------------------------------------------------------------------------
solids = buildings + [(-82, -36, -55, 7)]  # park lot is handled separately
placed = []
tries = 0
while len(placed) < 70 and tries < 4000:
    tries += 1
    nm = random.choice([k for k in LOTS if k != "w_low"])
    x0, y0, x1, y1 = LOTS[nm]
    x, y = random.uniform(x0 + 2, x1 - 2), random.uniform(y0 + 2, y1 - 2)
    r = (x - 2.8, y - 2.8, x + 2.8, y + 2.8)
    if any(rects_overlap(r, b, 0.6) for b in solids if b != (-82, -36, -55, 7)):
        continue
    if any(math.hypot(x - px, y - py) < 7 for px, py in placed):
        continue
    if any(math.hypot(x - lx, y - ly) < 1.8 for lx, ly in lamps):
        continue
    placed.append((x, y))
for k, (x, y) in enumerate(placed):
    kind = k % 4
    if kind == 3:  # bush cluster
        for dx, dy in ((-0.8, 0), (0.8, 0.3), (0, -0.8)):
            bushes.sphere(1.1, x + dx, y + dy, 0.3 + 0.8, segs=8, rings=4)
    elif kind == 2:  # conifer
        trunks.cyl(0.3, 1.4, x, y, 0.3, segs=6)
        for lvl, (r0, hh) in enumerate(((2.3, 2.4), (1.7, 2.2), (1.1, 2.0))):
            canopy.cone(r0, 0.05 if lvl == 2 else r0 * 0.35, hh, x, y, 1.7 + lvl * 1.7, segs=8)
    else:
        trunks.cyl(0.4, 2.4, x, y, 0.3, segs=6)
        (canopy if kind == 0 else canopy2).sphere(2.3, x, y, 0.3 + 4.0, segs=10, rings=6)
        (canopy if kind == 0 else canopy2).sphere(1.5, x + 1.4, y + 0.6, 0.3 + 3.4, segs=8, rings=5)

# --------------------------------------------------------------------------------------------
# cars on the roads
# --------------------------------------------------------------------------------------------
CARS = [  # x, y, along ('x'|'y'), colour
    (-60, 88, "x", "red"), (30, 88, "x", "white"), (-20, 84, "x", "blue"), (65, 84, "x", "yellow"),
    (-40, -88, "x", "green"), (10, -84, "x", "red"), (55, -88, "x", "white"),
    (88, 30, "y", "blue"), (84, -40, "y", "yellow"), (88, -10, "y", "red"), (-88, 40, "y", "white"),
    (-84, -20, "y", "green"), (-30, 53.8, "x", "blue"), (20, -33.8, "x", "yellow"), (52.8, 10, "y", "red"),
    (-70, 10.0, "x", "white"),
]
for (cx, cy, ax, col) in CARS:
    w, d = (4.4, 2.0) if ax == "x" else (2.0, 4.4)
    car_body[col].box(w, d, 1.0, cx, cy, 0.4)
    cw, cd = (2.2, 1.8) if ax == "x" else (1.8, 2.2)
    car_glass.box(cw, cd, 0.8, cx, cy, 1.4)
    for sx in (-1.4, 1.4):
        for sy in (-0.95, 0.95):
            if ax == "x":
                wheels.cyl(0.5, 0.35, cx + sx, cy + sy, 0.5, segs=8, axis="y")
            else:
                wheels.cyl(0.5, 0.35, cx + sy, cy + sx, 0.5, segs=8, axis="x")

# --------------------------------------------------------------------------------------------
# spawn deck: pad, barriers, cones, lines, cars
# --------------------------------------------------------------------------------------------
CONC = mat("concrete", (0.72, 0.72, 0.74), 0.9)
block("spawn_deck", 100, 34, 2, -22, 117, -2, CONC)
block("spawn_plate", 92, 26, 0.3, -22, 117, 0, mat("sidewalk", (0.80, 0.80, 0.81), 0.9))
block("spawn_pad", 8, 8, 0.25, -22, 117, 0.3, mat("spawn_teal", (0.20, 0.65, 0.65), 0.5, ", emissive=(0.1,0.5,0.5), emissive_strength=0.8"))
for k in range(-4, 5):
    lanes.box(3, 0.35, 0.05, -22 + k * 8, 105.5, 0.3)
for (bx, by) in ((-60, 128), (-45, 128), (-30, 128), (-10, 128), (5, 128), (16, 128), (-60, 106), (16, 106)):
    stone.box(4, 1.2, 1.2, bx, by, 0.3)
for (ox, oy) in ((-40, 112), (-36, 114), (-5, 110), (-3, 124), (-52, 122)):
    cones.cone(0.45, 0.08, 1.1, ox, oy, 0.3, segs=8)
    cones.box(1.0, 1.0, 0.1, ox, oy, 0.3)
for (cx, cy, col) in ((-27, 122, "red"), (-14, 122, "white")):
    car_body[col].box(4.4, 2.0, 1.0, cx, cy, 0.7)
    car_glass.box(2.2, 1.8, 0.8, cx, cy, 1.7)
    for sx in (-1.4, 1.4):
        for sy in (-0.95, 0.95):
            wheels.cyl(0.5, 0.35, cx + sx, cy + sy, 0.8, segs=8, axis="y")
lamp_glow.box(0.3, 0.3, 0.3, -22, 117, 3.0)

# --------------------------------------------------------------------------------------------
for u in (glass, glass_t, trim, plinth, roofs, darks, awn_r, awn_b, awn_g, solar, lanes, zebra, lamp_glow,
          trunks, canopy, canopy2, bushes, water, cones, stone, wheels, car_glass, dirt, paths, benches,
          tl_g, tl_r, hyd, asph_pad, stall_lines, *car_body.values()):
    if u.items:
        u.emit()

print("\n".join(out))
