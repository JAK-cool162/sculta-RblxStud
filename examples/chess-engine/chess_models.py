"""The chess set, board and search tree, as Sculta models. The characters and rooms come from ../what-is-ai."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "what-is-ai"))
import models  # noqa: E402
from models import CORAL, CYAN, DARK, GOLD, GREEN, RED, TEAL, VIOLET, WHITE, v  # noqa: E402

Q = 0.27  # one square
IVORY, NAVY = (0.96, 0.90, 0.78), (0.16, 0.20, 0.46)

# outlines from the base up: (radius, height)
FOOT = [(0, 0), (0.095, 0), (0.098, 0.022), (0.078, 0.042), (0.066, 0.052)]
LATHE = {
    "P": FOOT + [(0.036, 0.085), (0.030, 0.135), (0.052, 0.148), (0.034, 0.160), (0.050, 0.185), (0.053, 0.208), (0.042, 0.235), (0.020, 0.250), (0, 0.253)],
    "R": FOOT + [(0.050, 0.085), (0.046, 0.185), (0.066, 0.200), (0.068, 0.255), (0.046, 0.255), (0.046, 0.235), (0, 0.235)],
    "B": FOOT + [(0.040, 0.090), (0.030, 0.190), (0.058, 0.204), (0.034, 0.218), (0.050, 0.250), (0.046, 0.285), (0.022, 0.325), (0.010, 0.335), (0.019, 0.350), (0.010, 0.366), (0, 0.368)],
    "Q": FOOT + [(0.044, 0.090), (0.032, 0.230), (0.062, 0.246), (0.038, 0.260), (0.066, 0.350), (0.050, 0.350), (0.036, 0.366), (0.018, 0.372), (0.022, 0.390), (0.012, 0.408), (0, 0.410)],
    "K": FOOT + [(0.046, 0.090), (0.034, 0.240), (0.064, 0.256), (0.040, 0.270), (0.062, 0.360), (0.050, 0.378), (0.018, 0.390), (0, 0.391)],
    "N": FOOT + [(0.058, 0.070), (0.050, 0.085), (0, 0.086)],
}
HORSE = [(-0.052, 0.075), (0.050, 0.075), (0.056, 0.140), (0.046, 0.215), (0.018, 0.272), (0.006, 0.305), (-0.014, 0.276), (-0.050, 0.250), (-0.088, 0.205), (-0.082, 0.176), (-0.050, 0.180), (-0.022, 0.186), (-0.044, 0.140)]


def xy(square):
    """Middle of a square like "e4"; White sits nearest the camera."""
    return ((ord(square[0]) - 97 - 3.5) * Q, (int(square[1]) - 1 - 3.5) * Q)


def board():
    m = models.Model("board")
    m.box("frame", (Q * 8 + 0.16, Q * 8 + 0.16, 0.09), (0, 0, -0.052), (0.30, 0.20, 0.42), bevel=0.025, rough=0.3)
    for f in range(8):
        for r in range(8):
            x, y = xy(f"{'abcdefgh'[f]}{r + 1}")
            m.box(f"sq{f}{r}", (Q * 0.985, Q * 0.985, 0.02), (x, y, -0.008), (0.86, 0.84, 0.95) if (f + r) % 2 else (0.42, 0.36, 0.78), rough=0.35, smooth=False)
    for i in range(2):  # the squares of the last move
        m.box(f"hl{i}", (Q * 0.985, Q * 0.985, 0.012), (0, 0, 0.002), GOLD, rough=0.4, glow=0.35, smooth=False)
    m.box("hit", (Q * 0.985, Q * 0.985, 0.012), (0, 0, 0.006), RED, rough=0.4, glow=0.9, smooth=False)
    for f, kind in enumerate("RNBQKBNR"):
        for rank, k, colour, face in ((1, kind, IVORY, 1), (2, "P", IVORY, 1), (7, "P", NAVY, -1), (8, kind, NAVY, -1)):
            sq = f"{'abcdefgh'[f]}{rank}"
            x, y = xy(sq)
            m.add(f"p_{sq}", f"revolve([{','.join(v(*p) for p in LATHE[k])}], segs=36) | move{v(x, y, 0)}", colour, rough=0.3)
            if k == "N":
                m.add(f"p_{sq}_horse", f"extrude2d([{','.join(v(*p) for p in HORSE)}], -0.030, 0.030) | rot(90,0,0) | rot(0,0,{-28 if face > 0 else -28}) | move{v(x, y, 0)}", colour, rough=0.3)
                m.ball(f"p_{sq}_eye", (0.040, 0.009, 0.009), (x - 0.032, y + 0.017, 0.232), DARK)
            if k == "K":
                m.box(f"p_{sq}_cross", (0.016, 0.016, 0.070), (x, y, 0.420), GOLD, rough=0.3)
                m.box(f"p_{sq}_bar", (0.050, 0.016, 0.016), (x, y, 0.428), GOLD, rough=0.3)
            if k == "Q":
                m.ball(f"p_{sq}_gem", 0.018, (x, y, 0.405), GOLD, rough=0.3)
    m.build()


def spots():
    """Places of the tree's nodes: {(): root, (i,): ..., (i, j): ..., (i, j, k): ...} as (x, height)."""
    out = {(): (0, 1.05)}
    for i in range(3):
        out[i,] = ((i - 1) * 0.78, 0.62)
        for j in range(3):
            out[i, j] = ((i - 1) * 0.78 + (j - 1) * 0.255, 0.18)
            for k in range(2):
                out[i, j, k] = (out[i, j][0] + (k - 0.5) * 0.115, -0.22)
    return out


def tree():
    m = models.Model("tree")
    size, colours = [0.085, 0.068, 0.052, 0.036], [CYAN, GOLD, VIOLET, WHITE]
    for key, (x, z) in spots().items():
        n, tag = len(key), "".join(map(str, key)) + "_"
        m.ball(f"n{tag}", size[n], (x, 0, z), tuple(c * 0.85 for c in colours[n]), rough=0.3)
        if key:
            px, pz = spots()[key[:-1]]
            m.tube(f"e{tag}", [(px, 0.02, pz), (x, 0.02, z)], [0, 0.014, 0.010, 0.007][n], (0.55, 0.60, 0.95), glow=0.25)
        for name, colour in (("good", GREEN), ("bad", RED)):
            m.ball(f"{name}{tag}", size[n] * 1.25, (x, 0, z), colour, glow=1.6)
    m.build()


def signs():
    m = models.Model("signs")

    def plate(part, text, size, w, colour, ink=WHITE):
        m.box(part, (w, 0.10, size * 1.85), (0, 0, 0), colour, bevel=0.035, rough=0.35)
        m.text(part + "_ink", text, size, (0, -0.045, 0), ink, depth=0.025)
    for i, n in enumerate(("20", "400", "8902", "197281")):
        plate(f"count{i}", n, 0.30, 0.45 + 0.24 * len(n), [TEAL, VIOLET, CORAL, GOLD][i], DARK if i == 3 else WHITE)
    plate("keep", "KEEP", 0.15, 0.64, (0.10, 0.55, 0.30))
    plate("skip1", "SKIP", 0.15, 0.64, (0.80, 0.16, 0.20))
    plate("skip2", "SKIP", 0.15, 0.64, (0.80, 0.16, 0.20))
    plate("better", "WHITE IS BETTER", 0.14, 1.85, (0.10, 0.55, 0.30))
    m.build()


def build():
    models.HERE = HERE
    board(), tree(), signs()


if __name__ == "__main__":
    build()
