#!/usr/bin/env python3
"""Generates city.sculta: a 200x200-stud pastel city block map for Roblox (units: studs, Z-up).
Run: python3 gen_city.py > city.sculta && sculta-roblox build city.sculta --out-dir out --view iso"""
import random
random.seed(7)
out = []
def emit(s): out.append(s)

def mat(name, c, rough=0.8, extra=""):
    return f'mat("{name}", color=({c[0]},{c[1]},{c[2]}), roughness={rough}{extra})'

n = 0
def block(name, w, d, h, x, y, z0, m):
    """Axis-aligned box standing on z0 (bottom), centred on x,y."""
    emit(f'{name} = box({w},{d},{h}, at=({x},{y},{z0 + h/2})) | {m}')

ASPHALT = mat("asphalt", (0.07, 0.07, 0.08), 0.95)
GREY = mat("concrete", (0.72, 0.72, 0.73), 0.9)
PLATE = mat("sidewalk", (0.80, 0.80, 0.81), 0.9)
ROOF = mat("roof", (0.45, 0.47, 0.60), 0.6)
GLASS = mat("window", (0.25, 0.35, 0.55), 0.2)

# --- ground -------------------------------------------------------------
block("base", 200, 200, 2, 0, 0, -2, GREY)
block("plaza", 188, 188, 0.3, 0, 0, 0, PLATE)
block("spawn_deck", 100, 34, 2, -22, 117, -2, GREY)
block("spawn_plate", 92, 26, 0.3, -22, 117, 0, PLATE)

# --- roads --------------------------------------------------------------
def road(name, w, d, x, y):
    block(name, w, d, 0.2, x, y, 0.3, ASPHALT)
road("ring_n", 180, 8, 0, 86); road("ring_s", 180, 8, 0, -86)
road("ring_e", 8, 172, 86, 0); road("ring_w", 8, 172, -86, 0)
cx, cy, hw, hh = 0, 10, 52, 43
road("loop_n", 110, 6, cx, cy + hh); road("loop_s", 110, 6, cx, cy - hh)
road("loop_e", 6, 86, cx + hw, cy); road("loop_w", 6, 86, cx - hw, cy)
road("link_w", 28, 6, -69, cy); road("link_e", 28, 6, 69, cy)
road("link_s", 6, 40, 0, -66); road("link_n", 6, 30, 26, 71)
road("mid_v", 6, 80, 0, cy); road("mid_h", 40, 6, 0, cy - 14)

# --- buildings ----------------------------------------------------------
PAL = {
    "yellow": (0.98, 0.90, 0.50), "lav": (0.72, 0.66, 0.96), "pink": (0.96, 0.62, 0.60),
    "mint": (0.76, 0.90, 0.70), "sky": (0.76, 0.86, 0.96), "orange": (0.96, 0.72, 0.42),
    "cream": (0.93, 0.90, 0.80), "dark": (0.18, 0.18, 0.20), "white": (0.90, 0.91, 0.94),
}
def building(i, kind, x, y, w, d, h, roof=True):
    body = mat("wall_" + kind, PAL[kind], 0.8)
    block(f"b{i}_body", w, d, h, x, y, 0.3, body)
    if roof:
        block(f"b{i}_roof", w - 2, d - 2, 0.6, x, y, 0.3 + h, ROOF)
    # a window band on the south and east faces
    if h >= 6:
        block(f"b{i}_win_s", w - 4, 0.3, 2, x, y - d / 2 - 0.1, 0.3 + h * 0.45, GLASS)
        block(f"b{i}_win_e", 0.3, d - 4, 2, x + w / 2 + 0.1, y, 0.3 + h * 0.45, GLASS)

city = [
    ("yellow", -70, 68, 14, 14, 7), ("lav", -67, 40, 18, 14, 7), ("lav", -68, -58, 22, 18, 9),
    ("yellow", -42, -66, 20, 14, 8), ("pink", -10, -64, 16, 14, 12), ("yellow", 30, -66, 20, 14, 8),
    ("orange", 62, -66, 22, 14, 8), ("mint", 68, -40, 16, 16, 9), ("mint", 66, -20, 18, 16, 10),
    ("white", 70, -2, 12, 16, 5), ("lav", 66, 28, 16, 14, 8), ("pink", 68, 52, 16, 14, 11),
    ("lav", 66, 72, 14, 14, 7), ("yellow", -50, 68, 12, 12, 7), ("lav", 20, 70, 14, 12, 8),
    ("mint", 44, 68, 14, 12, 9), ("sky", 56, 42, 8, 8, 6),
    # inner loop
    ("cream", -34, 36, 14, 12, 7), ("mint", 36, 30, 14, 12, 8), ("lav", -36, -8, 12, 14, 6),
    ("dark", 32, -15, 22, 18, 10), ("white", -10, 24, 10, 8, 5), ("yellow", 8, 34, 10, 9, 6),
    ("sky", -24, 8, 10, 8, 5), ("cream", 14, 12, 9, 8, 5),
]
for i, (k, x, y, w, d, h) in enumerate(city):
    building(i, k, x, y, w, d, h)

# twin towers
for j, x in enumerate((-21.5, -4.5)):
    body = mat("wall_tower", PAL["sky"], 0.6)
    block(f"tower{j}_body", 15, 15, 52, x, 62, 0.3, body)
    block(f"tower{j}_roof", 13, 13, 1, x, 62, 52.3, ROOF)
    block(f"tower{j}_cap", 6, 6, 3, x, 62, 53.3, ROOF)
    for f in range(6):
        block(f"tower{j}_band{f}", 11, 0.3, 3, x, 62 - 7.7, 6 + f * 8, GLASS)

# --- park with bare trees (west block) -----------------------------------
block("park_dirt", 22, 26, 0.1, -66, -20, 0.3, mat("dirt", (0.45, 0.30, 0.20), 1.0))
bare = [(-72 + (k % 3) * 6, -28 + (k // 3) * 6) for k in range(9)]
emit("bare_trees = [cyl(0.5, 6, segs=6, at=(x, y, 3.4)) for (x, y) in [" + ",".join(f"({x},{y})" for x, y in bare) + "]] | " + mat("bark", (0.42, 0.27, 0.18), 1.0))

# --- trees ---------------------------------------------------------------
free = [(-30, 60), (-8, 44), (38, 52), (-46, 20), (46, 0), (-44, -26), (-20, -30), (10, -30), (44, -30),
        (-58, -76), (-26, -76), (6, -76), (48, -76), (78, -78), (78, 78), (-78, 78), (-58, 28), (58, 14),
        (58, -50), (-22, 36), (22, -2), (0, -50), (-10, -8), (34, 8)]
trunks = ",".join(f"({x},{y})" for x, y in free)
emit(f"tree_trunks = [cyl(0.4, 2.2, segs=6, at=(x, y, 1.4)) for (x, y) in [{trunks}]] | " + mat("trunk", (0.42, 0.27, 0.18), 1.0))
emit(f"tree_canopy = [sphere(2.2, segs=10, rings=6, at=(x, y, 4.2)) for (x, y) in [{trunks}]] | " + mat("leaf", (0.25, 0.62, 0.28), 0.9))

# --- a few cars ----------------------------------------------------------
cars = [(-27, 114, "red"), (-40, 86, "red"), (20, -86, "sky"), (86, -30, "yellow")]
for i, (x, y, k) in enumerate(cars):
    col = {"red": (0.85, 0.15, 0.12), "sky": (0.3, 0.55, 0.9), "yellow": (0.95, 0.8, 0.2)}[k]
    block(f"car{i}_body", 4.2, 2, 1.1, x, y, 0.5, mat("car_" + k, col, 0.4))
    block(f"car{i}_cab", 2.2, 1.8, 0.9, x, y, 1.6, mat("car_glass", (0.2, 0.25, 0.35), 0.2))

print("\n".join(out))
