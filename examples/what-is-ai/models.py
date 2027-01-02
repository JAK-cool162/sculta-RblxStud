"""Write and build the Sculta models of the film. Characters face -Y here, which is +Z in the .glb."""
import math
import os
import random
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SCULTA = os.environ.get("SCULTA", os.path.join(HERE, "..", "..", "target", "release", "sculta"))


def v(*a):
    return "(" + ",".join(f"{x:.4f}" for x in a) + ")"


class Model:
    def __init__(self, name):
        self.name, self.lines = name, []

    def add(self, part, shape, colour, rough=0.6, glow=0, metal=0, smooth=True):
        part = part.replace("-", "m").replace(".", "p")  # names made from numbers
        tag = f"{part.split('_')[0]}_{len(self.lines)}"
        glow = f", emissive={v(*colour)}, emissive_strength={glow}" if glow else ""
        self.lines.append(f'{part} = {shape}{" | smooth(40)" if smooth else ""} | mat("{tag}", color={v(*colour)}, roughness={rough}, metallic={metal}{glow})')

    def ball(self, part, r, at, colour, **k):
        """An ellipsoid; r is one radius or three."""
        r = r if isinstance(r, tuple) else (r, r, r)
        self.add(part, f"sphere(1, segs=40, rings=24) | scale{v(*r)} | move{v(*at)}", colour, **k)

    def box(self, part, size, at, colour, bevel=0.0, rot=None, **k):
        b = f" | bevel(all, {bevel}, segs=4)" if bevel else ""
        r = f" | rot{v(*rot)}" if rot else ""
        self.add(part, f"box{v(*size)}{b}{r} | move{v(*at)}", colour, **k)

    def tube(self, part, pts, r, colour, **k):
        self.add(part, f"tube([{','.join(v(*p) for p in pts)}], r={r})", colour, **k)

    def text(self, part, text, height, at, colour, depth=0.04, **k):
        """Standing text, centred on `at`, readable from the front."""
        self.add(part, f'text3d("{text}", height={height}, depth={depth}) | rot(90,0,0) | align(x, center, {at[0]:.4f}) | align(y, max, {at[1]:.4f}) | align(z, center, {at[2]:.4f})',
                 colour, smooth=False, **k)

    def build(self):
        src = os.path.join(HERE, self.name + ".sculta")
        with open(src, "w", encoding="utf-8") as f:
            f.write("# Written by models.py\n" + "\n".join(self.lines) + "\n")
        p = subprocess.run([SCULTA, "eval", "--scene", "--out", os.path.join(HERE, self.name + ".glb"), src],
                           capture_output=True, text=True)
        if p.returncode:
            raise SystemExit(f"{self.name}: {p.stdout[-1500:]}{p.stderr[-1500:]}")


SKIN, HAIR, HOODIE = (0.96, 0.74, 0.58), (0.30, 0.13, 0.12), (1.0, 0.74, 0.16)
WHITE, DARK = (0.96, 0.96, 0.98), (0.05, 0.05, 0.08)
TEAL, CYAN, CORAL, GOLD, GREEN, RED, VIOLET = ((0.12, 0.72, 0.70), (0.35, 0.95, 1.0), (1.0, 0.42, 0.36), (1.0, 0.76, 0.22),
                                               (0.25, 0.88, 0.45), (1.0, 0.22, 0.22), (0.50, 0.36, 0.95))


def mia():
    m = Model("mia")
    c = 1.06  # height of the middle of the head
    m.ball("head", (0.40, 0.37, 0.37), (0, 0, c), SKIN, rough=0.55)
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.ball(f"head_ear{side}", (0.05, 0.07, 0.08), (s * 0.395, 0.0, c - 0.04), SKIN)
        m.ball(f"head_eye{side}", (0.066, 0.035, 0.088), (s * 0.150, -0.338, c - 0.02), DARK, rough=0.12)
        m.ball(f"head_eye{side}_shine", (0.022, 0.012, 0.026), (s * 0.150 + 0.018, -0.372, c + 0.02), WHITE, glow=0.6)
        m.tube(f"head_lid{side}", [(s * 0.15 + 0.062 * math.cos(a), -0.368 + 0.02 * abs(math.cos(a)), c - 0.045 + 0.045 * math.sin(a))
                                  for a in [math.pi * i / 10 for i in range(11)]], 0.011, DARK)
        m.tube(f"head_brow{side}", [(s * (0.085 + 0.125 * i / 5), -0.352 + 0.030 * i / 5, c + 0.118 + 0.022 * math.sin(math.pi * i / 5)) for i in range(6)], 0.014, HAIR)
        m.ball(f"head_blush{side}", (0.055, 0.012, 0.034), (s * 0.235, -0.296, c - 0.125), (1.0, 0.52, 0.46), rough=0.8)
        m.ball(f"head_bun{side}", 0.155, (s * 0.30, 0.06, c + 0.37), HAIR, rough=0.5)
        m.add(f"head_band{side}", f"torus(0.095, 0.028) | rot(0,{s * 38},0) | move{v(s * 0.235, 0.05, c + 0.285)}", TEAL)
    m.ball("head_nose", 0.026, (0, -0.372, c - 0.075), (0.93, 0.62, 0.48))
    m.tube("head_smile", [(0.062 * math.cos(a), -0.352 + 0.008 * abs(math.cos(a)), c - 0.135 + 0.035 * math.sin(a))
                         for a in [math.pi + math.pi * i / 10 for i in range(11)]], 0.0095, (0.45, 0.14, 0.14))
    m.ball("head_talk", (0.052, 0.022, 0.046), (0, -0.338, c - 0.155), (0.42, 0.08, 0.10), rough=0.4)
    m.ball("head_talk_tongue", (0.030, 0.014, 0.018), (0, -0.353, c - 0.178), (0.95, 0.42, 0.42))
    m.ball("head_hair", (0.425, 0.40, 0.395), (0, 0.065, c + 0.045), HAIR, rough=0.5)
    rnd = random.Random(4)
    for i in range(7):  # fringe
        a = math.radians(-66 + 22 * i)
        m.ball(f"head_fringe{i}", (0.105, 0.075, 0.105 + rnd.random() * 0.025), (0.335 * math.sin(a), -0.315 * math.cos(a) + 0.01, c + 0.255 - 0.05 * abs(math.sin(a))), HAIR, rough=0.5)
    # body: a soft hoodie, arms at the sides, trousers and trainers
    m.add("body", "revolve([(0.0,0.30),(0.17,0.30),(0.215,0.34),(0.215,0.42),(0.185,0.55),(0.15,0.66),(0.10,0.73),(0.0,0.74)], segs=48) | scale(1,0.85,1)", HOODIE, rough=0.85)
    m.add("body_hood", f"torus(0.125, 0.052) | scale(1.1,1,0.9) | move{v(0, 0.01, 0.705)}", (0.95, 0.66, 0.10), rough=0.85)
    m.box("body_pocket", (0.20, 0.05, 0.10), (0, -0.160, 0.42), (0.95, 0.66, 0.10), bevel=0.02, rough=0.85)
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.tube(f"body_cord{side}", [(s * 0.045, -0.135, 0.68), (s * 0.05, -0.150, 0.62), (s * 0.05, -0.163, 0.56)], 0.009, WHITE)
        m.tube(f"arm{side}", [(s * 0.145, 0, 0.645), (s * 0.20, -0.01, 0.58), (s * 0.245, -0.03, 0.50), (s * 0.265, -0.05, 0.43)], 0.058, HOODIE, rough=0.85)
        m.ball(f"arm{side}_shoulder", 0.066, (s * 0.15, 0, 0.640), HOODIE, rough=0.85)
        m.ball(f"arm{side}_hand", 0.062, (s * 0.270, -0.055, 0.385), SKIN)
        m.tube(f"leg{side}", [(s * 0.09, 0, 0.34), (s * 0.095, 0, 0.20), (s * 0.095, 0, 0.07)], 0.075, (0.20, 0.24, 0.42), rough=0.85)
        m.ball(f"leg{side}_shoe", (0.085, 0.125, 0.062), (s * 0.10, -0.035, 0.058), WHITE)
        m.box(f"leg{side}_sole", (0.17, 0.25, 0.030), (s * 0.10, -0.035, 0.016), CORAL, bevel=0.012)
    m.build()


def bit():
    """A small robot: shell, dark screen with a glowing face, floating arms, antenna."""
    m = Model("bit")
    shell, trim = (0.93, 0.95, 0.99), TEAL
    m.box("head", (0.50, 0.36, 0.38), (0, 0, 0.45), shell, bevel=0.11, rough=0.25)
    m.box("head_screen", (0.41, 0.06, 0.28), (0, -0.160, 0.45), (0.03, 0.05, 0.11), bevel=0.028, rough=0.12)
    y = -0.196
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.ball(f"head_eye{side}", (0.034, 0.010, 0.050), (s * 0.095, y, 0.478), CYAN, glow=2.6)
        m.tube(f"head_lid{side}", [(s * 0.095 + 0.036 * math.cos(a), y, 0.462 + 0.030 * math.sin(a)) for a in [math.pi * i / 8 for i in range(9)]], 0.0085, CYAN, glow=2.6)
        m.add(f"head_ear{side}", f"cyl(0.075, 0.05, axis=x) | bevel(outer_rim, 0.012, segs=3) | move{v(s * 0.265, 0, 0.45)}", trim, rough=0.35)
        m.ball(f"arm{side}", (0.045, 0.05, 0.095), (s * 0.255, -0.02, 0.185), shell, rough=0.25)
        m.ball(f"arm{side}_hand", 0.042, (s * 0.262, -0.035, 0.085), trim, rough=0.35)
        m.ball(f"foot{side}", (0.065, 0.085, 0.040), (s * 0.085, -0.02, 0.038), trim, rough=0.35)
    m.tube("head_smile", [(0.042 * math.cos(a), y, 0.392 + 0.022 * math.sin(a)) for a in [math.pi + math.pi * i / 8 for i in range(9)]], 0.0075, CYAN, glow=2.6)
    m.ball("head_talk", (0.036, 0.010, 0.028), (0, y, 0.382), CYAN, glow=2.6)
    m.ball("body", (0.175, 0.145, 0.145), (0, 0, 0.175), shell, rough=0.25)
    m.add("body_ring", "torus(0.150, 0.016) | scale(1.10,0.92,1) | move(0,0,0.155)", trim, rough=0.35)
    m.ball("body_light", (0.032, 0.014, 0.032), (0, -0.140, 0.200), GOLD, glow=2.5)
    m.tube("head_aerial", [(0, 0, 0.62), (0.01, 0, 0.69), (0.03, 0, 0.745)], 0.011, (0.55, 0.60, 0.68), metal=0.7, rough=0.3)
    m.ball("head_aerial_tip", 0.036, (0.032, 0, 0.765), CORAL, glow=1.8)
    m.build()


def room():
    m = Model("room")
    wall, wood = (0.34, 0.30, 0.66), (0.72, 0.50, 0.34)
    for i in range(11):
        k = 0.92 + 0.14 * ((i * 7) % 5) / 4
        m.box(f"floor{i}", (0.395, 5, 0.05), (-2 + 0.4 * i, 0.1, -0.025), tuple(x * k for x in wood), rough=0.5)
    m.box("ceiling", (4.6, 5, 0.1), (0, 0.1, 3.2), (0.40, 0.36, 0.72), rough=0.9)
    m.box("wall_back", (4.6, 0.1, 3.2), (0, 1.35, 1.6), wall, rough=0.9)
    m.box("wall_left", (0.1, 5, 3.2), (-1.95, 0.1, 1.6), (0.29, 0.26, 0.58), rough=0.9)
    m.box("wall_right", (0.1, 5, 3.2), (1.95, 0.1, 1.6), (0.29, 0.26, 0.58), rough=0.9)
    m.box("skirting", (4.6, 0.04, 0.12), (0, 1.28, 0.06), WHITE)
    m.add("rug", "cyl(0.85, 0.03, segs=64, at=(-0.35,-0.35,0.012))", (0.20, 0.55, 0.60), rough=0.95)
    m.add("rug2", "cyl(0.62, 0.03, segs=64, at=(-0.35,-0.35,0.018))", (0.85, 0.88, 0.90), rough=0.95)
    # window on a night city
    m.box("glass", (1.10, 0.02, 1.15), (0.85, 1.29, 1.72), (0.03, 0.04, 0.14), rough=0.15)
    rnd = random.Random(2)
    for i in range(8):
        h = 0.30 + rnd.random() * 0.50
        x = 0.385 + i * 0.133
        m.box(f"tower{i}", (0.12, 0.008, h), (x, 1.277, 1.15 + h / 2), (0.08, 0.09, 0.22))
        for j in range(int(h / 0.085)):
            for k in (-1, 1):
                if rnd.random() < 0.55:
                    m.box(f"lit{i}_{j}_{'a' if k < 0 else 'b'}", (0.028, 0.006, 0.034), (x + k * 0.027, 1.271, 1.205 + j * 0.08), (1.0, 0.78, 0.40), glow=1.3, smooth=False)
    m.ball("moon", (0.085, 0.01, 0.085), (1.16, 1.276, 2.10), (1.0, 0.95, 0.80), glow=1.5)
    for n, s, p in (("top", (1.24, 0.08, 0.07), (0.85, 1.27, 2.32)), ("low", (1.30, 0.16, 0.07), (0.85, 1.24, 1.12)), ("l", (0.07, 0.08, 1.2), (0.27, 1.27, 1.72)),
                    ("r", (0.07, 0.08, 1.2), (1.43, 1.27, 1.72)), ("mid", (0.035, 0.05, 1.15), (0.85, 1.27, 1.72))):
        m.box("frame_" + n, s, p, WHITE, bevel=0.01)
    # shelf with books
    m.box("shelf", (1.15, 0.24, 0.045), (-0.95, 1.18, 1.62), WHITE, bevel=0.01)
    x = -1.46
    for i in range(11):
        w, h = 0.035 + rnd.random() * 0.035, 0.20 + rnd.random() * 0.10
        m.box(f"book{i}", (w, 0.16, h), (x + w / 2, 1.18, 1.645 + h / 2), [CORAL, GOLD, TEAL, VIOLET, WHITE][i % 5], bevel=0.005)
        x += w + 0.006
    m.ball("cactus", (0.065, 0.065, 0.10), (-0.55, 1.17, 1.80), (0.25, 0.62, 0.36))
    m.add("cactus_pot", "cone(0.055, 0.075, 0.10, at=(-0.55,1.17,1.69))", CORAL)
    # posters: a simple network, and a star
    m.box("poster", (0.50, 0.02, 0.62), (-1.15, 1.285, 2.28), (0.10, 0.12, 0.30))
    for a, (px, pz) in enumerate([(-1.30, 2.42), (-1.30, 2.16), (-1.15, 2.50), (-1.15, 2.29), (-1.15, 2.08), (-1.0, 2.29)]):
        m.ball(f"poster_dot{a}", (0.034, 0.012, 0.034), (px, 1.272, pz), [CORAL, CORAL, GOLD, GOLD, GOLD, CYAN][a])
    for i in range(17):  # string of lights
        t = i / 16
        m.ball(f"bulb{i}", 0.026, (-1.8 + 3.6 * t, 1.22, 2.68 - 0.16 * math.sin(math.pi * ((t * 3) % 1))), (1.0, 0.82, 0.50), glow=3)
    # desk, laptop, lamp, mug
    m.box("desk", (1.30, 0.62, 0.05), (0.75, 0.10, 0.60), (0.95, 0.94, 0.93), bevel=0.015, rough=0.35)
    for i, (x, y) in enumerate([(0.17, -0.14), (1.33, -0.14), (0.17, 0.34), (1.33, 0.34)]):
        m.add(f"desk_leg{i}", f"cyl(0.024, 0.58, at={v(x, y, 0.29)})", (0.16, 0.16, 0.22))
    m.box("laptop", (0.40, 0.27, 0.018), (1.10, 0.14, 0.636), (0.70, 0.73, 0.78), bevel=0.006, metal=0.6, rough=0.35)
    m.box("laptop_lid", (0.40, 0.016, 0.27), (1.10, 0.31, 0.77), (0.70, 0.73, 0.78), bevel=0.006, rot=(-12, 0, 0), metal=0.6, rough=0.35)
    m.box("laptop_screen", (0.37, 0.004, 0.235), (1.10, 0.300, 0.772), (0.25, 0.55, 1.0), rot=(-12, 0, 0), glow=0.9)
    m.add("mug", "cyl(0.045, 0.10, at=(0.24,0.20,0.675)) | bevel(top_rim, 0.008)", CORAL, rough=0.3)
    m.ball("plant_leaf0", (0.10, 0.07, 0.30), (-1.45, 0.95, 0.72), (0.18, 0.58, 0.36))
    for i, (dx, r) in enumerate([(-0.14, -28), (0.14, 28), (-0.07, -12), (0.08, 14)]):
        m.add(f"plant_leaf{i + 1}", f"sphere(1, segs=32) | scale(0.07,0.05,0.27) | rot(0,{r},0) | move{v(-1.45 + dx, 0.90, 0.64)}", (0.20, 0.64 + 0.04 * i, 0.38))
    m.add("plant_pot", "cone(0.13, 0.18, 0.34, at=(-1.45,0.92,0.17))", WHITE)
    m.build()


def stage():
    """The dark space where ideas are shown: a round platform and floating motes."""
    m = Model("stage")
    m.add("floor", "cyl(9, 0.1, segs=96, at=(0,0,-0.05))", (0.10, 0.09, 0.24), rough=0.35)
    m.add("back", "box(30, 0.2, 16, at=(0, 5, 7))", (0.13, 0.11, 0.32), rough=0.95)
    m.add("disc", "cyl(1.55, 0.06, segs=96, at=(0,0,0.03)) | bevel(top_rim, 0.02, segs=3)", (0.20, 0.17, 0.44), rough=0.3)
    m.add("disc_ring", "torus(1.56, 0.018, segs=96, rings=12) | move(0,0,0.035)", CYAN, glow=1.6)
    rnd = random.Random(8)
    for i in range(46):
        m.ball(f"mote{i % 3}_{i}", 0.010 + rnd.random() * 0.018, (rnd.uniform(-3.2, 3.2), 4.86, rnd.uniform(0.4, 6)), [CYAN, VIOLET, GOLD][i % 3], glow=1.6)
    m.build()


def machine():
    m = Model("machine")
    m.box("box", (1.0, 0.62, 0.72), (0, 0, 0), (0.90, 0.92, 0.97), bevel=0.11, rough=0.25)
    m.box("box_face", (0.74, 0.06, 0.46), (0, -0.300, 0), (0.03, 0.05, 0.11), bevel=0.025, rough=0.12)
    m.text("box_ai", "AI", 0.30, (0, -0.328, 0), CYAN, depth=0.02, glow=2.2)
    m.add("box_funnel", "pipe(0.25, 0.20, 0.16) | move(0,0,0.42)", TEAL, rough=0.35)
    for s in (-1, 1):
        m.add(f"box_side{'L' if s < 0 else 'R'}", f"pipe(0.16, 0.12, 0.16) | rot(0,90,0) | move{v(s * 0.54, 0, -0.14)}", TEAL, rough=0.35)
    m.build()


def ideas():
    """Plates, numbers and words, each built at the origin and moved into place by the film."""
    m = Model("ideas")

    def plate(part, text, size, w, colour, ink=WHITE, glow=0):
        m.box(part, (w, 0.10, size * 1.85), (0, 0, 0), colour, bevel=0.035, rough=0.35)
        m.text(part + "_ink", text, size, (0, -0.045, 0), ink, depth=0.025, glow=glow)
    plate("goal", "GOAL", 0.17, 0.80, GOLD, DARK)
    plate("outA", "PREDICTIONS", 0.165, 1.62, TEAL)
    plate("outB", "RECOMMENDATIONS", 0.125, 1.62, VIOLET)
    plate("outC", "DECISIONS", 0.165, 1.62, CORAL)
    m.text("year", "1955", 0.50, (0, 0, 0), GOLD, depth=0.20, metal=0.75, rough=0.25)
    m.text("name", "AI", 0.95, (0, 0, 0), CYAN, depth=0.22, rough=0.25, glow=0.5)
    plate("ruleA", "IF ROUND", 0.165, 1.25, (0.92, 0.93, 0.97), DARK)
    plate("ruleB", "GO LEFT", 0.165, 1.25, (0.92, 0.93, 0.97), DARK)
    plate("place", "DARTMOUTH", 0.165, 1.62, (0.05, 0.45, 0.28))
    for i, w in enumerate(["THE", "CAT", "SAT", "ON", "THE"]):
        plate(f"word{i}", w, 0.17, 0.60 if w != "ON" else 0.46, (0.92, 0.93, 0.97), DARK)
    m.box("slot", (0.66, 0.05, 0.34), (0, 0.06, 0), (0.05, 0.06, 0.16), bevel=0.02)
    m.text("slot_mark", "...", 0.22, (0, 0.03, 0), CYAN, depth=0.02, glow=2)
    for n, w, c in (("optA", "MAT", TEAL), ("optB", "SOFA", VIOLET), ("optC", "MOON", CORAL)):
        plate(n, w, 0.16, 0.66, c)
    m.box("claim", (1.90, 0.10, 1.00), (0, 0, 0), (0.92, 0.93, 0.97), bevel=0.05, rough=0.35)
    m.text("claim_a", "THE MOON IS", 0.17, (0, -0.045, 0.27), DARK, depth=0.025)
    m.text("claim_b", "MADE OF CHEESE", 0.15, (0, -0.045, 0.02), DARK, depth=0.025)
    m.text("claim_c", "TRUST ME", 0.13, (0, -0.045, -0.29), (0.05, 0.55, 0.30), depth=0.025)
    m.add("wrong", "union([box(1.15,0.10,0.17) | rot(0,45,0), box(1.15,0.10,0.17) | rot(0,-45,0)])", RED, rough=0.3, glow=0.5)
    m.build()


def bits():
    """Small things there are many of: examples to sort, meter cubes, and the network."""
    m = Model("bits")
    for i in range(10):
        if i % 2:
            m.box(f"item{i}", (0.21, 0.21, 0.21), (0, 0, 0), VIOLET, bevel=0.035, rough=0.35)
        else:
            m.ball(f"item{i}", 0.125, (0, 0, 0), GOLD, rough=0.35)
    m.box("trayL", (0.86, 0.34, 0.06), (0, 0, 0), GOLD, bevel=0.02, rough=0.35)
    m.box("trayR", (0.86, 0.34, 0.06), (0, 0, 0), VIOLET, bevel=0.02, rough=0.35)
    for row, n in (("A", 7), ("B", 2), ("C", 1)):
        for i in range(n):
            m.box(f"bar{row}{i}", (0.10, 0.10, 0.20), (0, 0, 0), dict(A=TEAL, B=VIOLET, C=CORAL)[row], bevel=0.02, glow=0.5)
    m.build()


LAYERS = [(3, 1.0, CORAL), (5, 0.34, GOLD), (5, -0.32, GOLD), (2, -0.98, CYAN)]  # nodes, height, colour


def node_at(layer, i):
    n, z, _ = LAYERS[layer]
    return ((i - (n - 1) / 2) * (0.52 if n == 3 else 0.42 if n == 5 else 0.70), 0.0, z)


def network():
    m = Model("net")
    rnd = random.Random(5)
    for a, (n, _, colour) in enumerate(LAYERS):
        for i in range(n):
            m.ball(f"node{a}_{i}", 0.105, node_at(a, i), tuple(c * 0.75 for c in colour), rough=0.3)
            m.ball(f"hot{a}_{i}", 0.125, node_at(a, i), colour, glow=2.2)
            if a + 1 < len(LAYERS):
                for j in range(LAYERS[a + 1][0]):
                    for w in range(2):  # the same connection with two weights, swapped while it learns
                        m.add(f"edge{w}_{a}_{i}_{j}", f"tube([{v(*node_at(a, i))},{v(*node_at(a + 1, j))}], r={rnd.choice([0.005, 0.009, 0.022])})", (0.55, 0.60, 0.95), rough=0.4, glow=0.25)
    for i in range(18):
        m.ball(f"pulse{i:02}", 0.036, (0, 0, 0), CYAN, glow=5)
    m.build()


def build():
    for f in (mia, bit, room, stage, machine, ideas, bits, network):
        f()


if __name__ == "__main__":
    build()
