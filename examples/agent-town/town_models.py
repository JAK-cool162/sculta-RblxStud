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

PIECES = 4  # files the town is split into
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
    for s in (-1, 1):  # gutters, paving joints, drains
        box(f"gutter{s + 1}", (0.18, 0.02, long), (s * 3.12, 0.006, mid), (0.22, 0.23, 0.29))
        box(f"edge{s + 1}", (0.16, 0.25, long), (s * 3.28, 0.005, mid), (0.92, 0.91, 0.88))
        box(f"joint_long{s + 1}", (0.02, 0.006, long), (s * 3.95, 0.112, mid), (0.60, 0.58, 0.58))
        for i in range(int(long / 1.2)):
            box(f"joint{s + 1}_{i}", (1.3, 0.006, 0.025), (s * 4.02, 0.112, BACK + 0.6 + 1.2 * i), (0.60, 0.58, 0.58))
        for i in range(int(long / 12)):
            for k in range(4):
                box(f"drain{s + 1}_{i}{k}", (0.20, 0.012, 0.05), (s * 3.05, 0.014, BACK + 5 + 12 * i + 0.1 * k), (0.08, 0.08, 0.11))
    for i in range(int(long / 16)):
        x, z = rnd.choice((-1.5, 1.5)), BACK + 9 + 16 * i
        m.add(f"cover{i}", f"cyl(0.34, 0.02, segs=28, at={v(x, -z, 0.006)})", (0.20, 0.21, 0.26), metal=0.2)
        m.add(f"cover{i}_ring", f"torus(0.27, 0.016, segs=28) | move{v(x, -z, 0.017)}", (0.42, 0.43, 0.50))
        for k in range(4):
            box(f"cover{i}_bar{k}", (0.36, 0.012, 0.03), (x, 0.018, z - 0.12 + 0.08 * k), (0.42, 0.43, 0.50))
    for j in range(3):  # zebra crossings
        for k in range(8):
            box(f"zebra{j}_{k}", (0.42, 0.012, 2.0), (-2.45 + 0.7 * k, 0.007, BACK + 20 + 48 * j), (0.94, 0.94, 0.92))
    paints = [(0.96, 0.52, 0.42), (0.99, 0.78, 0.38), (0.40, 0.72, 0.86), (0.72, 0.58, 0.92), (0.46, 0.80, 0.66), (0.97, 0.66, 0.74), (0.95, 0.90, 0.80)]
    cream, wood, iron = (0.97, 0.94, 0.88), (0.50, 0.34, 0.24), (0.20, 0.22, 0.30)
    flowers = [(1.0, 0.45, 0.55), (1.0, 0.82, 0.30), (0.95, 0.95, 1.0)]
    for s in (-1, 1):
        z, i = BACK + 2.0, 0
        while z < AHEAD - 4:
            w, h = rnd.uniform(4.2, 6.2), rnd.uniform(4.6, 9.5)
            c, t, x, mz = paints[(i * 3 + (s > 0)) % 7], f"{'l' if s < 0 else 'r'}{i}", s * 7.2, z + w / 2
            dark, trim = tuple(k * 0.62 for k in c), [CORAL, TEAL, GOLD, VIOLET][i % 4]
            out = lambda d: x - s * (2.3 + d)  # noqa: E731  a distance out from the wall
            box(f"house{t}", (4.6, h, w), (x, h / 2, mz), c, rough=0.8)
            box(f"base{t}", (4.7, 0.34, w + 0.04), (x, 0.25, mz), tuple(k * 0.5 for k in c), rough=0.9)
            # cornice: three steps with little blocks beneath
            for k, (d, y) in enumerate(((0.10, -0.16), (0.20, 0.0), (0.30, 0.15))):
                box(f"cornice{t}_{k}", (4.6 + 2 * d, 0.15, w + 0.12 * k), (x, h + y, mz), cream if k != 1 else dark, rough=0.7)
            for k in range(int(w / 0.45)):
                box(f"dentil{t}_{k}", (0.16, 0.14, 0.16), (out(0.09), h - 0.30, z + 0.25 + 0.45 * k), cream)
            box(f"band{t}", (0.10, 0.14, w), (out(0.04), 2.32, mz), cream)
            for k, q in enumerate((z + 0.14, z + w - 0.14)):  # corner stones
                for n in range(int((h - 0.8) / 0.52)):
                    box(f"quoin{t}_{k}{n}", (0.08, 0.30, 0.30 if n % 2 else 0.20), (out(0.02), 0.65 + 0.52 * n, q), cream)
            # roof: chimney with pots, or a water tank
            if i % 3 != 1:
                box(f"chimney{t}", (0.55, 1.0, 0.75), (x + s * 0.3, h + 0.7, z + w * 0.3), (0.70, 0.36, 0.30), rough=0.9)
                box(f"chimney{t}_cap", (0.67, 0.12, 0.87), (x + s * 0.3, h + 1.22, z + w * 0.3), dark)
                for k in (-0.18, 0.18):
                    m.add(f"chimney{t}_pot{k}", f"cyl(0.10, 0.28, segs=14, at={v(x + s * 0.3, -(z + w * 0.3 + k), h + 1.40)})", (0.80, 0.45, 0.34))
            else:
                m.add(f"tank{t}", f"cyl(0.55, 0.95, segs=24, at={v(x - s * 0.6, -mz, h + 1.15)})", wood, rough=0.9)
                m.add(f"tank{t}_lid", f"cone(0.64, 0.04, 0.38, segs=24, at={v(x - s * 0.6, -mz, h + 1.80)})", dark)
                for k in range(4):
                    box(f"tank{t}_leg{k}", (0.07, 0.55, 0.07), (x - s * 0.6 + 0.34 * (-1) ** k, h + 0.45, mz + 0.34 * (1 if k < 2 else -1)), iron)
                for k in (-0.25, 0.20):
                    m.add(f"tank{t}_hoop{k}", f"cyl(0.565, 0.05, segs=24, at={v(x - s * 0.6, -mz, h + 1.15 + k)})", iron)
            # windows: frame, glass, bars, sill, and shutters or flowers
            for fl in range(int((h - 2.6) / 1.5)):
                for k in range(3):
                    y, q, n = 3.1 + 1.5 * fl, z + w * (k + 0.5) / 3, f"win{t}_{fl}{k}"
                    lit = rnd.random() < 0.3
                    box(n + "frame", (0.08, 1.03, 0.90), (out(0.03), y, q), cream)
                    box(n, (0.05, 0.85, 0.72), (out(0.06), y, q), (1.0, 0.86, 0.52) if lit else (0.20, 0.32, 0.50), rough=0.15, glow=0.35 if lit else 0)
                    box(n + "bar", (0.03, 0.85, 0.05), (out(0.095), y, q), cream)
                    box(n + "rail", (0.03, 0.05, 0.72), (out(0.095), y + 0.06, q), cream)
                    box(n + "sill", (0.24, 0.08, 1.04), (out(0.11), y - 0.54, q), cream)
                    box(n + "head", (0.16, 0.10, 1.00), (out(0.07), y + 0.56, q), dark)
                    if (i + fl) % 3 == 0:
                        for e in (-1, 1):
                            box(f"{n}shut{e + 1}", (0.05, 0.92, 0.22), (out(0.05), y, q + e * 0.58), trim)
                            for r in range(5):
                                box(f"{n}slat{e + 1}{r}", (0.02, 0.03, 0.17), (out(0.085), y - 0.32 + 0.16 * r, q + e * 0.58), tuple(k2 * 0.75 for k2 in trim))
                    elif (i + fl) % 3 == 1:
                        box(n + "box", (0.24, 0.18, 0.80), (out(0.19), y - 0.42, q), wood)
                        for r in range(5):
                            m.add(f"{n}bud{r}", f"icosphere({0.085 if r % 2 else 0.10}, subdiv=1) | move{v(out(0.20), -(q - 0.30 + 0.15 * r), y - 0.28 + 0.03 * (r % 2))}", flowers[(i + r) % 3] if r % 2 else (0.30, 0.66, 0.34))
            # shop front: posts, panes with goods, a panelled door and a striped awning
            box(f"shop{t}", (0.08, 1.55, w * 0.60), (out(0.02), 1.15, z + w * 0.38), (0.16, 0.24, 0.38), rough=0.15)
            box(f"stall{t}", (0.14, 0.36, w * 0.62), (out(0.05), 0.35, z + w * 0.38), trim)
            for k in range(4):
                box(f"post{t}_{k}", (0.10, 1.62, 0.08), (out(0.05), 1.15, z + w * (0.08 + 0.2 * k)), cream)
            box(f"lintel{t}", (0.14, 0.12, w * 0.64), (out(0.05), 1.98, z + w * 0.38), cream)
            for k in range(6):
                box(f"goods{t}_{k}", (0.04, 0.16 + 0.10 * (k % 3), 0.18), (out(0.075), 0.64 + 0.05 * (k % 3), z + w * (0.13 + 0.10 * k)), flowers[k % 3] if k % 2 else trim)
            q = z + w * 0.83
            box(f"door{t}_frame", (0.10, 1.86, 1.02), (out(0.03), 1.05, q), cream)
            box(f"door{t}", (0.07, 1.68, 0.80), (out(0.07), 0.96, q), trim)
            box(f"door{t}_pane", (0.03, 0.72, 0.54), (out(0.11), 1.34, q), (1.0, 0.88, 0.58), glow=0.3)
            for k in (-0.19, 0.19):
                box(f"door{t}_panel{k}", (0.03, 0.44, 0.27), (out(0.11), 0.56, q + k), tuple(k2 * 0.75 for k2 in trim))
            m.ball(f"door{t}_knob", 0.045, (out(0.14), -(q + 0.32), 0.92), GOLD)
            box(f"step{t}", (0.42, 0.13, 1.15), (out(0.20), 0.17, q), (0.70, 0.68, 0.68))
            stripes = 12
            for k in range(stripes):
                aw, colour = w * 0.86 / stripes, trim if k % 2 else WHITE
                m.add(f"awn{t}_{k}", f"box(1.0, {aw:.3f}, 0.05) | rot(0,{s * -18},0) | move{v(out(0.48), -(z + w * 0.07 + aw * (k + 0.5)), 2.02)}", colour, rough=0.8, smooth=False)
                m.add(f"awn{t}_{k}hem", f"cyl({aw / 2:.3f}, 0.04, segs=14, axis=x, at={v(out(0.95), -(z + w * 0.07 + aw * (k + 0.5)), 1.84)})", colour, rough=0.8)
            # a hanging sign
            box(f"arm{t}", (0.62, 0.04, 0.04), (out(0.30), 2.78, z + 0.10), iron)
            m.add(f"disc{t}", f"cyl(0.25, 0.06, segs=24, axis=y, at={v(out(0.42), -(z + 0.10), 2.46)})", trim)
            m.add(f"disc{t}_in", f"cyl(0.18, 0.08, segs=24, axis=y, at={v(out(0.42), -(z + 0.10), 2.46)})", cream)
            # street furniture
            f = z - 0.25
            if i % 2:
                m.tube(f"trunk{t}", [(s * 3.95, -f, 0.1), (s * 3.92, -f - 0.04, 0.8), (s * 3.98, -f, 1.5)], 0.085, wood, rough=0.9)
                box(f"pit{t}", (0.66, 0.05, 0.66), (s * 3.95, 0.12, f), (0.34, 0.24, 0.18), rough=1.0)
                for k in range(9):
                    a, r = 2.4 * k, 0.42 if k else 0
                    m.add(f"leaf{t}_{k}", f"icosphere({rnd.uniform(0.36, 0.50):.2f}, subdiv=2) | move{v(s * 3.95 + r * math.cos(a), -f + r * math.sin(a), 1.85 + 0.09 * k)}", [(0.30, 0.68, 0.38), (0.38, 0.76, 0.40), (0.24, 0.60, 0.36)][k % 3], rough=0.9)
            else:
                m.add(f"pole{t}", f"cyl(0.045, 3.1, segs=12, at={v(s * 3.55, -f, 1.6)})", iron)
                m.add(f"pole{t}_foot", f"cone(0.15, 0.06, 0.42, segs=16, at={v(s * 3.55, -f, 0.30)})", iron)
                for k, y in enumerate((0.95, 2.75)):
                    m.add(f"pole{t}_ring{k}", f"torus(0.055, 0.022, segs=16) | move{v(s * 3.55, -f, y)}", GOLD)
                m.tube(f"pole{t}_arm", [(s * 3.55, -f, 3.05), (s * 3.52, -f, 3.34), (s * 3.30, -f, 3.42), (s * 3.12, -f, 3.30)], 0.030, iron)
                m.add(f"pole{t}_hat", f"cone(0.21, 0.05, 0.16, segs=20, at={v(s * 3.12, -f, 3.27)})", iron)
                m.ball(f"bulb{t}", 0.13, (s * 3.12, -f, 3.13), (1.0, 0.90, 0.66), glow=1.0)
                m.add(f"basket{t}", f"icosphere(0.17, subdiv=2) | move{v(s * 3.80, -f, 2.30)}", flowers[i % 3], rough=0.9)
                box(f"basket{t}_arm", (0.28, 0.03, 0.03), (s * 3.68, 2.52, f), iron)
            g, kind = z + w * 0.45, i % 4
            if kind == 0:  # bench
                for k in range(3):
                    box(f"bench{t}_s{k}", (0.11, 0.05, 1.3), (s * (3.72 + 0.14 * k), 0.50, g), wood)
                for k in range(2):
                    box(f"bench{t}_b{k}", (0.05, 0.11, 1.3), (s * 4.12, 0.68 + 0.16 * k, g), wood)
                for k in (-0.5, 0.5):
                    box(f"bench{t}_l{k}", (0.42, 0.38, 0.06), (s * 3.90, 0.29, g + k), iron)
            elif kind == 1:  # hydrant
                m.add(f"hyd{t}", f"cyl(0.11, 0.46, segs=18, at={v(s * 3.6, -g, 0.34)})", RED)
                m.ball(f"hyd{t}_cap", (0.13, 0.13, 0.10), (s * 3.6, -g, 0.58), RED)
                m.add(f"hyd{t}_arm", f"cyl(0.055, 0.36, segs=14, axis=y, at={v(s * 3.6, -g, 0.42)})", GOLD)
                m.add(f"hyd{t}_foot", f"cyl(0.16, 0.06, segs=18, at={v(s * 3.6, -g, 0.14)})", (0.66, 0.10, 0.12))
            elif kind == 2:  # letter box
                box(f"post{t}box", (0.40, 0.62, 0.40), (s * 3.7, 0.62, g), (0.20, 0.42, 0.86))
                m.add(f"post{t}top", f"cyl(0.20, 0.40, segs=22, axis=x, at={v(s * 3.7, -g, 0.93)})", (0.20, 0.42, 0.86))
                box(f"post{t}slot", (0.03, 0.05, 0.26), (s * 3.49, 0.86, g), DARK)
                for k in range(4):
                    box(f"post{t}leg{k}", (0.05, 0.22, 0.05), (s * 3.7 + 0.15 * (-1) ** k, 0.20, g + (0.15 if k < 2 else -0.15)), iron)
            else:  # planter
                box(f"tub{t}", (0.46, 0.40, 0.95), (s * 3.75, 0.31, g), cream)
                box(f"tub{t}_rim", (0.54, 0.07, 1.03), (s * 3.75, 0.52, g), dark)
                for k in range(7):
                    m.add(f"tub{t}_{k}", f"icosphere({rnd.uniform(0.13, 0.19):.2f}, subdiv=1) | move{v(s * 3.75 + 0.10 * (-1) ** k, -(g - 0.38 + 0.125 * k), 0.64)}", flowers[k % 3] if k % 2 else (0.30, 0.66, 0.34), rough=0.9)
            z += w + 0.35
            i += 1
    for c in range(PIECES):  # Sculta takes at most 4096 statements a script
        piece = models.Model(f"town{c}")
        piece.lines = m.lines[c::PIECES]
        piece.build()
    print("town:", len(m.lines), "parts")
    m = models.Model("far")  # a skyline too distant to move
    for i in range(54):
        a = 2 * math.pi * (i + 0.5) / 54
        h, r = rnd.uniform(9, 30), rnd.uniform(118, 135)
        m.add(f"tower{i}", f"box(11, 11, {h:.1f}) | rot(0,0,{math.degrees(a):.1f}) | move{v(r * math.cos(a), r * math.sin(a), h / 2 - 0.5)}", rnd.choice([(0.56, 0.72, 0.88), (0.62, 0.76, 0.92), (0.70, 0.74, 0.90)]), rough=0.9, smooth=False)
        for k in range(int(h / 2.2) - 1):
            m.add(f"tower{i}_{k}", f"box(11.2, 11.2, 0.55) | rot(0,0,{math.degrees(a):.1f}) | move{v(r * math.cos(a), r * math.sin(a), 2.2 * (k + 1))}", (0.44, 0.58, 0.80), rough=0.9, smooth=False)
    m.add("plain", "cyl(140, 0.1, segs=64, at=(0,0,-0.2))", (0.46, 0.72, 0.42), rough=0.95)
    m.build()


def gates():
    """Arches over the road, lettered on both sides."""
    m = models.Model("gates")
    for part, text, size, colour, ink in (("town", "AGENT TOWN", 0.62, VIOLET, WHITE), ("video", "VIDEO STUDIO", 0.54, CORAL, WHITE), ("games", "GAME ARCADE", 0.57, TEAL, WHITE), ("shop", "SNACK SHOP", 0.62, GOLD, DARK), ("work", "AI JOBS", 0.80, (0.20, 0.48, 0.92), WHITE), ("bank", "BANK", 0.86, (0.16, 0.60, 0.36), WHITE)):
        for s in (-1, 1):
            m.box(f"{part}_leg{s + 1}", (0.42, 0.42, 3.6), (s * 3.1, 0, 1.8), tuple(k * 0.7 for k in colour), bevel=0.05)
            m.box(f"{part}_foot{s + 1}", (0.66, 0.66, 0.34), (s * 3.1, 0, 0.17), DARK, bevel=0.04)
            m.box(f"{part}_cap{s + 1}", (0.56, 0.56, 0.12), (s * 3.1, 0, 3.30), WHITE, bevel=0.03)
            for k in range(6):
                m.box(f"{part}_rib{s + 1}{k}", (0.47, 0.47, 0.06), (s * 3.1, 0, 0.65 + 0.46 * k), colour)
            m.tube(f"{part}_brace{s + 1}", [(s * 2.92, 0, 2.55), (s * 2.55, 0, 3.15), (s * 2.0, 0, 3.40)], 0.07, colour)
            m.ball(f"{part}_finial{s + 1}", 0.20, (s * 3.3, 0, 5.02), GOLD)
        for k, y in enumerate((3.45, 4.75)):
            m.box(f"{part}_mould{k}", (7.16, 0.62, 0.11), (0, 0, y), WHITE, bevel=0.03)
        m.box(part + "_sign", (7.0, 0.5, 1.45), (0, 0, 4.1), colour, bevel=0.10, rough=0.4)
        m.text(part + "_front", text, size, (0, -0.24, 4.1), ink, depth=0.09)
        m.add(part + "_back", f'text3d("{text}", height={size}, depth=0.09) | rot(90,0,180) | align(x, center, 0) | align(y, min, 0.24) | align(z, center, 4.1)', ink, smooth=False)
        for i in range(17):
            for k in (-1, 1):
                m.ball(f"{part}_dot{i}_{k + 1}", 0.045, (-3.2 + 0.4 * i, k * 0.33, 3.45), (1.0, 0.92, 0.6), glow=1.2)
        for i in range(13):
            m.ball(f"{part}_lamp{i}", 0.085, (-3.2 + 0.533 * i, 0, 4.90), (1.0, 0.92, 0.6), glow=1.5)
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
        for k in range(5):
            a = 2 * math.pi * k / 5
            m.add(f"reel_hole{i}{k}", f"cyl(0.095, 0.25, segs=18, axis=y, at={v(x + 0.24 * math.cos(a), 0, 1.85 + 0.24 * math.sin(a))})", DARK)
        m.add(f"reel_hub{i}", f"cyl(0.07, 0.29, segs=18, axis=y, at=({x},0,1.85))", GOLD)
        m.add(f"reel_rim{i}", f"torus(0.41, 0.03, segs=36) | rot(90,0,0) | move({x},-0.11,1.85)", WHITE)
    for k, (r, y, c) in enumerate(((0.40, -0.56, DARK), (0.37, -0.72, (0.30, 0.31, 0.40)), (0.40, -0.90, DARK))):
        m.add(f"reel_barrel{k}", f"cyl({r}, 0.14, segs=36, axis=y, at=(0,{y},1.0))", c)
    m.ball("reel_glass", (0.30, 0.08, 0.30), (0, -0.95, 1.0), (0.10, 0.45, 0.80), rough=0.05)
    m.ball("reel_shine", (0.06, 0.02, 0.06), (-0.11, -1.02, 1.12), WHITE, glow=1.0)
    m.ball("reel_tally", 0.06, (0.58, -0.52, 1.33), RED, glow=2.5)
    for k in range(5):
        m.box(f"reel_vent{k}", (0.03, 0.55, 0.04), (-0.755, 0, 0.75 + 0.11 * k), (0.42, 0.44, 0.54))
    for k in range(4):
        m.ball(f"reel_bolt{k}", 0.035, (0.66 * (-1) ** k, -0.50, 0.62 if k < 2 else 1.40), (0.72, 0.74, 0.80))
    m.add("reel_plate", "cyl(0.34, 0.08, segs=28, at=(0,0,0.50))", (0.3, 0.3, 0.36))
    for k in range(3):
        a = math.radians(90 + 120 * k)
        m.tube(f"reel_leg{k}", [(0.10 * math.cos(a), 0.10 * math.sin(a), 0.50), (0.62 * math.cos(a), 0.62 * math.sin(a), 0.03)], 0.045, (0.30, 0.30, 0.38))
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
    for s in (-1, 1):
        m.box(f"cabinet_side{s + 1}", (0.07, 1.06, 2.42), (s * 0.57, -0.04, 1.21), (0.98, 0.45, 0.62), bevel=0.02)
        m.box(f"cabinet_speaker{s + 1}", (0.26, 0.03, 0.10), (s * 0.28, -0.465, 2.01), DARK)
    m.box("cabinet_marquee", (1.06, 0.16, 0.30), (0, -0.42, 2.24), (1.0, 0.80, 0.30), bevel=0.02, glow=0.5)
    m.text("cabinet_name", "PLAY", 0.20, (0, -0.51, 2.24), (0.40, 0.14, 0.60), depth=0.03)
    m.box("cabinet_bezel", (0.98, 0.04, 0.84), (0, -0.445, 1.55), DARK, bevel=0.01)
    for k, (x, y, c) in enumerate(((-0.24, 0.10, WHITE), (0.02, -0.04, GOLD), (0.20, 0.16, CORAL), (0.05, 0.22, WHITE), (-0.14, -0.20, GREEN), (0.24, -0.18, GOLD))):
        m.box(f"cabinet_pixel{k}", (0.10, 0.02, 0.07), (x, -0.50, 1.55 + y), c, glow=1.5, smooth=False)
    for k in range(4):
        m.add(f"cabinet_button{k}", f"cyl(0.045, 0.04, segs=16, at={v(0.06 + 0.13 * (k % 2) + 0.05, -0.50 - 0.13 * (k // 2), 1.095)})", [GREEN, GOLD, CYAN, CORAL][k], glow=0.8)
    m.box("cabinet_door", (0.56, 0.03, 0.56), (0, -0.46, 0.52), (0.34, 0.24, 0.62), bevel=0.01)
    for k in (-0.12, 0.12):
        m.box(f"cabinet_coin{k}", (0.13, 0.03, 0.18), (k, -0.48, 0.60), DARK)
        m.box(f"cabinet_slot{k}", (0.02, 0.02, 0.10), (k, -0.50, 0.60), RED, glow=1.5)
    m.box("fridge", (1.3, 0.9, 2.2), (0, 0, 1.1), RED, bevel=0.08)
    m.box("fridge_glass", (1.0, 0.06, 1.5), (0, -0.45, 1.25), (0.10, 0.14, 0.24), rough=0.1)
    for i in range(12):
        m.add(f"fridge_lid{i}", f"cyl(0.070, 0.27, segs=18, at={v(-0.33 + 0.22 * (i % 4), -0.50, 0.78 + 0.45 * (i // 4))})", (0.82, 0.84, 0.88), metal=0.4)
        m.add(f"fridge_wrap{i}", f"cyl(0.088, 0.06, segs=20, at={v(-0.33 + 0.22 * (i % 4), -0.50, 0.78 + 0.45 * (i // 4))})", WHITE)
        m.add(f"fridge_can{i}", f"cyl(0.085, 0.24, segs=20, at={v(-0.33 + 0.22 * (i % 4), -0.50, 0.78 + 0.45 * (i // 4))})", [GOLD, TEAL, CORAL, GREEN][(i * 3) % 4], metal=0.3, rough=0.3)
    for k in range(3):
        m.box(f"fridge_shelf{k}", (1.0, 0.20, 0.035), (0, -0.50, 0.63 + 0.45 * k), (0.80, 0.82, 0.88))
    for s in (-1, 1):
        m.box(f"fridge_jamb{s + 1}", (0.08, 0.14, 1.66), (s * 0.54, -0.49, 1.25), WHITE, bevel=0.02)
        m.box(f"fridge_foot{s + 1}", (0.18, 0.7, 0.08), (s * 0.45, 0, 0.0), DARK)
    for k, y in enumerate((0.44, 2.06)):
        m.box(f"fridge_edge{k}", (1.16, 0.14, 0.08), (0, -0.49, y), WHITE, bevel=0.02)
    m.tube("fridge_handle", [(0.56, -0.57, 0.95), (0.56, -0.66, 1.00), (0.56, -0.66, 1.50), (0.56, -0.57, 1.55)], 0.025, (0.75, 0.77, 0.82))
    m.box("fridge_sign", (1.2, 0.12, 0.34), (0, -0.30, 2.38), (1.0, 0.82, 0.32), bevel=0.04, glow=0.4)
    m.text("fridge_name", "SNACKS", 0.19, (0, -0.37, 2.38), RED, depth=0.03)
    for k in range(5):
        m.box(f"fridge_grille{k}", (0.9, 0.03, 0.025), (0, -0.46, 0.14 + 0.055 * k), DARK)
    m.box("desk_keys", (0.55, 0.20, 0.03), (-0.1, -0.16, 0.835), WHITE, bevel=0.008)
    for k in range(24):
        m.box(f"desk_key{k}", (0.048, 0.040, 0.02), (-0.33 + 0.065 * (k % 8), -0.22 + 0.058 * (k // 8), 0.855), (0.55, 0.60, 0.74))
    m.ball("desk_mouse", (0.05, 0.075, 0.03), (0.32, -0.16, 0.84), WHITE)
    m.add("desk_mug", "cyl(0.06, 0.14, segs=22, at=(0.58,-0.12,0.89))", CORAL)
    m.add("desk_mug_ear", "torus(0.042, 0.013, segs=18) | rot(90,0,0) | move(0.65,-0.12,0.89)", CORAL)
    m.add("desk_pot", "cone(0.06, 0.085, 0.13, segs=20, at=(-0.60,-0.02,0.885))", (0.85, 0.50, 0.36))
    for k in range(6):
        a = math.pi * k / 3
        m.tube(f"desk_leaf{k}", [(-0.60, -0.02, 0.94), (-0.60 + 0.06 * math.cos(a), -0.02 + 0.06 * math.sin(a), 1.10), (-0.60 + 0.14 * math.cos(a), -0.02 + 0.14 * math.sin(a), 1.14)], 0.018, (0.34, 0.72, 0.40))
    for k in range(3):
        m.box(f"desk_drawer{k}", (0.36, 0.03, 0.18), (0.44, -0.33, 0.64 - 0.20 * k), (0.66, 0.46, 0.30), bevel=0.01)
        m.box(f"desk_pull{k}", (0.12, 0.03, 0.025), (0.44, -0.355, 0.64 - 0.20 * k), GOLD)
    m.box("desk_stack", (0.38, 0.56, 0.62), (0.44, -0.02, 0.44), (0.72, 0.51, 0.33))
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
        for s in (-1, 1):
            m.add(f"{p}ear{s + 1}", f"cyl(0.10, 0.07, segs=20, axis=x, at=({s * 0.335},0,1.02))", DARK)
            m.add(f"{p}ear{s + 1}_in", f"cyl(0.055, 0.09, segs=18, axis=x, at=({s * 0.335},0,1.02))", CYAN, glow=0.8)
            up = 0.92 if s > 0 else 0.45
            m.tube(f"{p}{'hand2' if s > 0 else 'sleeve'}_arm", [(s * 0.22, 0, 0.60), (s * 0.36, -0.03, (0.60 + up) / 2 - 0.05), (s * 0.40, -0.09, up)], 0.040, DARK)
            m.tube(f"{p}leg{s + 1}", [(s * 0.12, 0, 0.24), (s * 0.13, 0, 0.10)], 0.05, DARK)
        m.tube(p + "smile", [(0.06 * math.cos(t), -0.246, 0.95 + 0.025 * math.sin(t)) for t in [math.pi + math.pi * k / 8 for k in range(9)]], 0.009, CYAN, glow=1.5)
        m.add(p + "neck", "cyl(0.09, 0.10, segs=18, at=(0,0,0.77))", DARK)
        m.add(p + "belt", "torus(0.245, 0.022, segs=30) | scale(1,0.82,1) | move(0,0,0.37)", colour)
        m.add(p + "badge", "cyl(0.055, 0.03, segs=18, axis=y, at=(0,-0.20,0.53))", GOLD, glow=0.6)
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
    for s in (-1, 1):
        for k in range(7):  # slats and bolts
            y = -0.66 + 0.22 * k
            m.box(f"tub_rib{s + 1}{k}", (0.03, 0.05, 0.27), (s * 0.505, y, 0.40), (0.74, 0.09, 0.11), bevel=0.008)
            m.ball(f"tub_bolt{s + 1}{k}", 0.014, (s * 0.522, y, 0.50), (0.85, 0.86, 0.90))
        m.box(f"tub_stripe{s + 1}", (0.02, 1.50, 0.045), (s * 0.502, 0, 0.30), GOLD)
        m.box(f"tub_axle{s + 1}", (1.0, 0.06, 0.06), (0, s * 0.55, 0.20), DARK)
        m.ball(f"tub_lamp{s + 1}", (0.075, 0.05, 0.075), (s * 0.34, -0.85, 0.42), (1.0, 0.94, 0.72), glow=1.6)
        m.add(f"tub_lamp{s + 1}_rim", f"torus(0.078, 0.016, segs=24) | rot(90,0,0) | move({s * 0.34},-0.85,0.42)", (0.85, 0.86, 0.90))
        m.ball(f"tub_tail{s + 1}", (0.05, 0.03, 0.04), (s * 0.36, 0.85, 0.42), (1.0, 0.30, 0.20), glow=1.5)
    m.box("tub_plate", (0.34, 0.02, 0.15), (0, -0.845, 0.40), WHITE, bevel=0.01)
    m.text("tub_name", "AI-1", 0.09, (0, -0.86, 0.40), (0.14, 0.18, 0.34), depth=0.012)
    m.box("tub_mat", (0.76, 1.40, 0.03), (0, 0, 0.29), (0.20, 0.42, 0.62), bevel=0.01, rough=0.95)
    for k in range(6):
        m.box(f"tub_mat{k}", (0.76, 0.05, 0.034), (0, -0.60 + 0.24 * k, 0.29), (0.95, 0.90, 0.78), rough=0.95)
    for i, (x, y) in enumerate([(-0.50, -0.55), (0.50, -0.55), (-0.50, 0.55), (0.50, 0.55)]):
        m.add(f"wheel{i}", f"cyl(0.20, 0.12, segs=36, axis=x) | bevel(outer_rim, 0.025, segs=3) | move{v(x, y, 0.20)}", DARK, rough=0.6)
        m.add(f"wheel{i}_hub", f"cyl(0.11, 0.14, segs=24, axis=x, at={v(x, y, 0.20)})", WHITE)
        for k in range(3):
            m.add(f"wheel{i}_spoke{k}", f"box(0.145, 0.27, 0.035) | rot({60 * k},0,0) | move{v(x, y, 0.20)}", GOLD, smooth=False)
        m.add(f"wheel{i}_cap", f"cyl(0.035, 0.165, segs=16, axis=x, at={v(x, y, 0.20)})", RED)
        for k in range(18):
            m.add(f"wheel{i}_tread{k}", f"box(0.11, 0.028, 0.022) | move(0,0,0.197) | rot({20 * k},0,0) | move{v(x, y, 0.20)}", (0.06, 0.06, 0.09), smooth=False)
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
