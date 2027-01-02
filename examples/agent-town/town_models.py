"""Agent Town: street, signs, robot townsfolk, the wagon and the slop wave. Mia and Bit come from ../what-is-ai.

The wagon stays put and the town slides past it. +z in the film (-y here) is the way the wagon travels.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "what-is-ai"))
import models  # noqa: E402
from models import CORAL, CYAN, DARK, GOLD, GREEN, RED, TEAL, VIOLET, WHITE, v  # noqa: E402

BACK, AHEAD = -48, 96  # how far the town reaches behind and ahead of its own origin


def town():
    m = models.Model("town")
    rnd = random.Random(7)
    mid, long = (BACK + AHEAD) / 2, AHEAD - BACK

    def box(part, size, at, colour, **k):  # `at` is (x, height, distance ahead)
        m.box(part, (size[0], size[2], size[1]), (at[0], -at[2], at[1]), colour, smooth=False, **k)
    box("road", (6.4, 0.1, long), (0, -0.05, mid), (0.30, 0.32, 0.40), rough=0.8)
    for s in (-1, 1):
        box(f"kerb{s + 1}", (1.5, 0.22, long), (s * 3.95, 0.0, mid), (0.80, 0.78, 0.76), rough=0.9)
        box(f"grass{s + 1}", (30, 0.1, long), (s * 19.6, -0.02, mid), (0.42, 0.72, 0.36), rough=0.95)
        box(f"line{s + 1}", (0.12, 0.012, long), (s * 2.85, 0.004, mid), WHITE)
    for i in range(int(long / 3)):
        box(f"dash{i}", (0.15, 0.012, 1.5), (0, 0.004, BACK + 1 + 3 * i), GOLD)
    paints = [(0.96, 0.52, 0.42), (0.99, 0.78, 0.38), (0.40, 0.72, 0.86), (0.72, 0.58, 0.92), (0.46, 0.80, 0.66), (0.97, 0.66, 0.74), (0.95, 0.90, 0.80)]
    for s in (-1, 1):
        z, i = BACK + 2.0, 0
        while z < AHEAD - 4:
            w, h = rnd.uniform(4.2, 6.2), rnd.uniform(4.2, 9.5)
            c, t, x = paints[(i * 3 + (s > 0)) % 7], f"{'l' if s < 0 else 'r'}{i}", s * 7.2
            box(f"house{t}", (4.6, h, w), (x, h / 2, z + w / 2), c, rough=0.8)
            box(f"roof{t}", (4.9, 0.25, w + 0.3), (x, h + 0.1, z + w / 2), tuple(k * 0.62 for k in c), rough=0.8)
            front = x - s * 2.32
            for fl in range(int((h - 2.2) / 1.5)):
                for k in range(3):
                    box(f"win{t}_{fl}{k}", (0.06, 0.85, 0.72), (front, 2.9 + 1.5 * fl, z + w * (k + 0.5) / 3), (0.20, 0.32, 0.50) if rnd.random() < 0.7 else (1.0, 0.86, 0.52), rough=0.2)
            box(f"shop{t}", (0.08, 1.35, w * 0.72), (front, 0.95, z + w / 2), (0.16, 0.24, 0.38), rough=0.2)
            box(f"awn{t}", (0.95, 0.14, w * 0.82), (front - s * 0.42, 1.95, z + w / 2), [CORAL, TEAL, GOLD, VIOLET][i % 4], rough=0.7)
            if i % 2:
                m.add(f"trunk{t}", f"cyl(0.09, 1.3, segs=12, at={v(s * 3.9, -(z - 0.3), 0.7)})", (0.50, 0.34, 0.24))
                m.add(f"leaf{t}", f"icosphere(0.72, subdiv=2) | move{v(s * 3.9, -(z - 0.3), 1.85)}", (0.30, 0.68, 0.38), rough=0.9)
            else:
                m.add(f"pole{t}", f"cyl(0.05, 3.2, segs=12, at={v(s * 3.5, -(z - 0.2), 1.6)})", (0.26, 0.28, 0.36))
                m.ball(f"bulb{t}", 0.17, (s * 3.5, -(z - 0.2), 3.25), (1.0, 0.90, 0.66), glow=0.8)
            z += w + 0.35
            i += 1
    m.build()
    m = models.Model("far")  # a skyline too distant to move
    for i in range(54):
        a = 2 * math.pi * (i + 0.5) / 54
        h, r = rnd.uniform(9, 30), rnd.uniform(118, 135)
        m.add(f"tower{i}", f"box(11, 11, {h:.1f}) | rot(0,0,{math.degrees(a):.1f}) | move{v(r * math.cos(a), r * math.sin(a), h / 2 - 0.5)}", rnd.choice([(0.56, 0.72, 0.88), (0.62, 0.76, 0.92), (0.70, 0.74, 0.90)]), rough=0.9, smooth=False)
    m.add("plain", "cyl(140, 0.1, segs=64, at=(0,0,-0.2))", (0.46, 0.72, 0.42), rough=0.95)
    m.build()


def gates():
    """Arches over the road, lettered on both sides."""
    m = models.Model("gates")
    for part, text, size, colour, ink in (("town", "AGENT TOWN", 0.62, VIOLET, WHITE), ("video", "VIDEO STUDIO", 0.54, CORAL, WHITE), ("games", "GAME ARCADE", 0.57, TEAL, WHITE), ("shop", "SNACK SHOP", 0.62, GOLD, DARK), ("work", "AI JOBS", 0.80, (0.20, 0.48, 0.92), WHITE), ("bank", "BANK", 0.86, (0.16, 0.60, 0.36), WHITE)):
        for s in (-1, 1):
            m.box(f"{part}_leg{s + 1}", (0.42, 0.42, 3.6), (s * 3.1, 0, 1.8), tuple(k * 0.7 for k in colour), bevel=0.05)
        m.box(part + "_sign", (7.0, 0.5, 1.45), (0, 0, 4.1), colour, bevel=0.10, rough=0.4)
        m.text(part + "_front", text, size, (0, -0.24, 4.1), ink, depth=0.09)
        m.add(part + "_back", f'text3d("{text}", height={size}, depth=0.09) | rot(90,0,180) | align(x, center, 0) | align(y, min, 0.24) | align(z, center, 4.1)', ink, smooth=False)
        for i in range(9):
            m.ball(f"{part}_lamp{i}", 0.09, (-3.2 + 0.8 * i, 0, 4.92), (1.0, 0.92, 0.6), glow=1.5)
    # the ramp, and things standing by the gates
    m.add("ramp", "extrude2d([(0,0),(3.0,0),(3.0,1.05)], -1.3, 1.3) | rot(90,0,0) | rot(0,0,-90)", (0.98, 0.62, 0.20), rough=0.6, smooth=False)
    m.box("pit", (6.6, 22, 0.02), (0, -14.4, 0.02), (0.02, 0.02, 0.04), rough=1.0, smooth=False)
    for i in range(11):
        for k, y in enumerate((-3.5, -25.3)):
            m.box(f"pit_edge{k}{i}", (0.6, 0.3, 0.03), (-3.0 + 0.6 * i, y, 0.03), GOLD if i % 2 else DARK, smooth=False)
    m.box("reel", (1.5, 1.0, 0.95), (0, 0, 1.0), (0.16, 0.17, 0.24), bevel=0.06)
    m.add("reel_lens", "cyl(0.32, 0.5, axis=y, at=(0,-0.7,1.0))", (0.10, 0.45, 0.75), rough=0.1)
    for i, x in enumerate((-0.38, 0.38)):
        m.add(f"reel_wheel{i}", f"cyl(0.42, 0.22, axis=y, at=({x},0,1.85))", CORAL)
    m.add("reel_stand", "cone(0.55, 0.15, 0.6, at=(0,0,0.3))", (0.3, 0.3, 0.36))
    m.box("cabinet", (1.1, 0.9, 2.3), (0, 0, 1.15), VIOLET, bevel=0.06)
    m.box("cabinet_screen", (0.85, 0.06, 0.70), (0, -0.46, 1.55), (0.25, 0.85, 0.95), glow=0.8)
    m.box("cabinet_shelf", (1.0, 0.45, 0.12), (0, -0.55, 1.02), DARK, bevel=0.02)
    m.ball("cabinet_stick", 0.10, (-0.22, -0.58, 1.26), RED)
    m.add("cabinet_rod", "cyl(0.03, 0.2, at=(-0.22,-0.58,1.14))", WHITE)
    m.box("desk", (1.5, 0.7, 0.08), (0, 0, 0.78), (0.78, 0.56, 0.36), bevel=0.02)
    for k, x in enumerate((-0.66, 0.66)):
        m.box(f"desk_leg{k}", (0.08, 0.6, 0.76), (x, 0, 0.38), DARK)
    m.box("desk_screen", (1.15, 0.07, 0.72), (0, 0.10, 1.30), DARK, bevel=0.03)
    m.box("desk_glass", (1.05, 0.02, 0.62), (0, 0.055, 1.30), (0.30, 0.62, 0.98), glow=0.5)
    for k in range(4):
        m.box(f"desk_row{k}", (0.80 - 0.13 * (k % 3), 0.02, 0.05), (-0.06 - 0.065 * (k % 3), 0.035, 1.50 - 0.13 * k), WHITE, glow=0.8)
    m.box("desk_neck", (0.10, 0.08, 0.2), (0, 0.12, 0.88), DARK)
    m.box("fridge", (1.3, 0.9, 2.2), (0, 0, 1.1), RED, bevel=0.08)
    m.box("fridge_glass", (1.0, 0.06, 1.5), (0, -0.45, 1.25), (0.10, 0.14, 0.24), rough=0.1)
    for i in range(12):
        m.add(f"fridge_can{i}", f"cyl(0.085, 0.24, segs=20, at={v(-0.33 + 0.22 * (i % 4), -0.50, 0.78 + 0.45 * (i // 4))})", [GOLD, TEAL, CORAL, GREEN][(i * 3) % 4], metal=0.3, rough=0.3)
    m.build()


def folk():
    """Agents at work along the pavement: same family as Bit, in other colours."""
    m = models.Model("folk")
    for i, colour in enumerate([CORAL, GOLD, VIOLET, GREEN, TEAL, (1.0, 0.55, 0.75)]):
        p = f"a{i}_"
        m.box(p + "head", (0.62, 0.46, 0.46), (0, 0, 1.02), colour, bevel=0.12, rough=0.3)
        m.box(p + "screen", (0.50, 0.06, 0.32), (0, -0.21, 1.02), (0.03, 0.05, 0.11), bevel=0.03, rough=0.15)
        for s in (-1, 1):
            m.ball(f"{p}eye{s + 1}", (0.045, 0.014, 0.062), (s * 0.12, -0.246, 1.05), CYAN, glow=2.0)
            m.ball(f"{p}hand{s + 1}", 0.085, (s * 0.40, -0.10, 0.92 if s > 0 else 0.45), colour)
            m.ball(f"{p}foot{s + 1}", (0.11, 0.14, 0.07), (s * 0.13, -0.02, 0.07), DARK)
        m.ball(p + "body", (0.26, 0.21, 0.30), (0, 0, 0.45), WHITE, rough=0.35)
        m.tube(p + "aerial", [(0, 0, 1.22), (0, 0, 1.44)], 0.018, DARK)
        m.ball(p + "tip", 0.06, (0, 0, 1.47), colour, glow=0.8)
    m.build()


def wagon():
    m = models.Model("wagon")
    m.box("tub", (0.92, 1.62, 0.07), (0, 0, 0.245), (0.86, 0.12, 0.14), rough=0.3)
    for n, size, at in (("l", (0.07, 1.62, 0.34), (-0.46, 0, 0.40)), ("r", (0.07, 1.62, 0.34), (0.46, 0, 0.40)), ("f", (0.98, 0.07, 0.34), (0, -0.80, 0.40)), ("b", (0.98, 0.07, 0.34), (0, 0.80, 0.40))):
        m.box("tub_" + n, size, at, (0.92, 0.14, 0.16), bevel=0.02, rough=0.3)
    for n, pts in (("l", [(-0.46, -0.80, 0.58), (-0.46, 0.80, 0.58)]), ("r", [(0.46, -0.80, 0.58), (0.46, 0.80, 0.58)]), ("f", [(-0.48, -0.80, 0.58), (0.48, -0.80, 0.58)]), ("b", [(-0.48, 0.80, 0.58), (0.48, 0.80, 0.58)])):
        m.tube("tub_rim" + n, pts, 0.035, WHITE, rough=0.3)
    m.tube("tub_handle", [(0, -0.84, 0.30), (0, -1.15, 0.24), (0, -1.42, 0.30)], 0.028, DARK)
    m.tube("tub_grip", [(-0.15, -1.44, 0.31), (0.15, -1.44, 0.31)], 0.035, DARK)
    for i, (x, y) in enumerate([(-0.50, -0.55), (0.50, -0.55), (-0.50, 0.55), (0.50, 0.55)]):
        m.add(f"wheel{i}", f"cyl(0.20, 0.12, segs=36, axis=x) | bevel(outer_rim, 0.025, segs=3) | move{v(x, y, 0.20)}", DARK, rough=0.6)
        m.add(f"wheel{i}_hub", f"cyl(0.11, 0.14, segs=24, axis=x, at={v(x, y, 0.20)})", WHITE)
        m.box(f"wheel{i}_spoke", (0.15, 0.25, 0.05), (x, y, 0.20), GOLD)
    for i in range(16):
        m.box(f"spark{i}", (0.018, 0.30, 0.018), (0, 0, 0), (1.0, 0.62, 0.18), glow=5, smooth=False)
    for i in range(14):
        m.box(f"streak{i}", (0.016, 2.6, 0.016), (0, 0, 0), WHITE, glow=0.9, smooth=False)
    m.build()


def slop():
    """The wave: three rolling drums of goo, a daft face, and the junk it throws."""
    m = models.Model("slop")
    rnd = random.Random(11)
    goo = [(0.55, 0.78, 0.22), (0.44, 0.66, 0.18), (0.66, 0.50, 0.80), (0.86, 0.48, 0.66), (0.62, 0.84, 0.30)]
    for d, (height, back, r) in enumerate([(0.9, 0.0, 1.15), (2.5, 1.0, 1.45), (4.2, 1.9, 1.35)]):
        for i in range(30):
            a, x = rnd.uniform(0, 2 * math.pi), rnd.uniform(-4.4, 4.4)
            size = rnd.uniform(0.55, 1.05)
            m.add(f"roll{d}_{i}", f"icosphere({size:.2f}, subdiv=2) | move{v(x, back + r * 0.72 * math.cos(a), height + r * 0.72 * math.sin(a))}", goo[i % 5], rough=0.25)
    for s in (-1, 1):
        m.ball(f"face_eye{s + 1}", (0.72, 0.30, 0.80), (s * 1.0, -1.15, 3.35), WHITE, rough=0.15)
        m.ball(f"face_pupil{s + 1}", (0.28, 0.12, 0.32), (s * 0.85, -1.42, 3.20), DARK, rough=0.1)
        m.box(f"face_brow{s + 1}", (1.3, 0.25, 0.26), (s * 1.05, -1.30, 4.25), (0.24, 0.36, 0.10), bevel=0.06, rot=(0, s * -20, 0))
    m.ball("face_mouth", (1.35, 0.35, 0.62), (0, -1.15, 1.75), (0.26, 0.06, 0.12))
    for i in range(6):
        m.box(f"face_tooth{i}", (0.28, 0.14, 0.34), (-0.88 + 0.35 * i, -1.46, 2.02 - 0.05 * abs(i - 2.5)), WHITE, bevel=0.04)
    for i in range(18):
        c = [CORAL, TEAL, GOLD, VIOLET][i % 4]
        if i % 3 == 0:  # a phone with a play button
            m.box(f"junk{i}", (0.50, 0.08, 0.85), (0, 0, 0), DARK, bevel=0.03)
            m.add(f"junk{i}_play", "extrude2d([(-0.12,-0.16),(0.18,0),(-0.12,0.16)], -0.07, 0.07) | rot(90,0,0)", RED, glow=0.4, smooth=False)
        elif i % 3 == 1:
            m.text(f"junk{i}", ["SLOP", "SPAM", "COPY"][i % 9 // 3], 0.42, (0, 0, 0), c, depth=0.16)
        else:
            m.box(f"junk{i}", (0.42, 0.42, 0.42), (0, 0, 0), c, bevel=0.05)
    m.build()


def fx():
    """Particles, all built at the origin: glowing dust, stars, coins, play buttons, pixels, hearts, ticks."""
    m = models.Model("fx")
    bright = [(1.0, 0.80, 0.35), (0.35, 0.95, 1.0), (1.0, 0.50, 0.70), (0.70, 0.55, 1.0), (0.50, 1.0, 0.62)]
    for i in range(70):
        m.add(f"dust{i}_", "icosphere(0.022, subdiv=1)", bright[i % 5] if i % 2 else bright[0], glow=3.5)
    star = ",".join(f"({r * math.cos(a):.4f},{r * math.sin(a):.4f})" for k in range(8) for r, a in [((0.085, 0.022)[k % 2], math.pi * k / 4)])
    for i in range(60):
        m.add(f"star{i}_", f"extrude2d([{star}], -0.008, 0.008) | rot(90,0,0)", bright[i % 5], glow=2.6, smooth=False)
    for i in range(50):
        m.add(f"coin{i}_", "cyl(0.10, 0.026, segs=28, axis=y) | bevel(outer_rim, 0.006)", GOLD, metal=0.5, rough=0.25, glow=0.12)
        m.add(f"coin{i}_in", "cyl(0.065, 0.034, segs=24, axis=y)", (1.0, 0.86, 0.42), metal=0.5, rough=0.25, glow=0.12)
    for i in range(24):
        m.box(f"play{i}_", (0.26, 0.04, 0.18), (0, 0, 0), [RED, CORAL, VIOLET][i % 3], bevel=0.015)
        m.add(f"play{i}_tri", "extrude2d([(-0.035,-0.05),(0.055,0),(-0.035,0.05)], -0.03, 0.03) | rot(90,0,0)", WHITE, glow=0.5, smooth=False)
    for i in range(44):
        m.box(f"pix{i}_", (0.085, 0.085, 0.085), (0, 0, 0), bright[i % 5], glow=0.9, smooth=False)
    for i in range(20):
        m.tube(f"tick{i}_", [(-0.075, 0, 0.0), (-0.02, 0, -0.06), (0.10, 0, 0.085)], 0.020, (0.35, 1.0, 0.55), glow=1.2)
    for i in range(170):
        m.add(f"fire{i}_", "icosphere(0.045, subdiv=1)", bright[(i // 34) % 5], glow=5)
    m.build()


def build():
    models.HERE = HERE
    for f in (town, gates, folk, wagon, slop, fx):
        f()


if __name__ == "__main__":
    build()
