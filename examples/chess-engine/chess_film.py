#!/usr/bin/env python3
"""Make how-chess-engines-work.mp4. Same commands as ../what-is-ai/film.py, whose cast, rooms and tools it uses.

The game is real (game.json); every move on the board and every score shown comes from that file.
"""
import json
import math
import os
import sys

import chess
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "what-is-ai"))
os.environ.setdefault("WORK", os.path.join(HERE, "work"))
import film as base  # noqa: E402
import finish  # noqa: E402
from chess_models import Q, spots, xy  # noqa: E402
from film import in_room, keys, node_at, on_stage, pop, step, when, LAYERS  # noqa: E402

GAME = json.load(open(os.path.join(HERE, "game.json"), encoding="utf-8"))
base.OUT = os.path.join(HERE, "how-chess-engines-work.mp4")
base.SCRIPT = [
    ("hook", "mia", "How do chess engines beat everybody?", None),
    ("hook", "bit", "No magic! They do three things.", None),
    ("ahead", "bit", "One: look ahead. After just two moves each, there are already 197,281 ways the game can go.", "One: look ahead. After just two moves each, there are already one hundred ninety-seven thousand, two hundred eighty-one ways the game can go."),
    ("prune", "bit", "Two: skip bad ideas. If one reply ruins a move, the engine stops checking that move. That's alpha-beta pruning.", "Two: skip bad ideas. If one reply ruins a move, the engine stops checking that move. That's alpha beta pruning."),
    ("score", "bit", "Three: score the board. Stockfish uses a small neural network, trained on millions of positions.", None),
    ("match", "bit", "Now watch a real game from 2024. White is Stockfish. Black is Torch, the engine made by Chess.com.", "Now watch a real game from twenty twenty-four. White is Stockfish. Black is Torch, the engine made by Chess dot com."),
    ("sac", "bit", "Move 21. Stockfish gives up a knight! Torch takes it, and the white pawns charge at the king.", "Move twenty-one. Stockfish gives up a knight! Torch takes it, and the white pawns charge at the king."),
    ("why", "mia", "Wait, it did that on purpose?", None),
    ("why", "bit", "Yep! Its search says the attack is worth more than the knight.", None),
    ("race", "bit", "Fast forward! Stockfish wins the piece back, trades queens, and keeps pushing.", None),
    ("mate", "bit", "And on move 61: checkmate!", "And on move sixty-one: checkmate!"),
    ("end", "bit", "But Torch got revenge! In December 2026, it beat Stockfish in the championship final.", "But Torch got revenge! In December twenty twenty-six, it beat Stockfish in the championship final."),
    ("end", "mia", "So: look ahead, skip bad moves, score the board. My turn!", None),
]
base.LEAD = {"ahead": 0.35, "prune": 0.35, "score": 0.35, "match": 0.4, "sac": 0.5, "race": 0.3, "mate": 0.5}
base.TAIL = {"ahead": 0.9, "prune": 0.8, "score": 0.8, "match": 0.6, "sac": 0.9, "race": 0.8, "mate": 2.2, "end": 2.8}
VS = ("STOCKFISH vs TORCH", "CCC 22 Rapid, March 2024")
base.PANEL = {"ahead": ("1. SEARCH", "Look ahead"), "prune": ("2. PRUNING", "Skip moves that already failed"), "score": ("3. EVALUATION", "A neural network scores it"),
              "match": VS, "sac": VS, "race": VS, "mate": VS}
finish.TITLE = ("A ONE-MINUTE GUIDE", "HOW CHESS\nENGINES WORK", 0.100)
finish.KEY = {"chess", "three", "ahead", "197,281", "skip", "alpha-beta", "pruning", "score", "neural", "network", "millions", "stockfish", "torch", "knight", "purpose", "attack", "checkmate", "revenge", "king", "queens"}
finish.SOURCES = ["Sources", "Game: CCC 22 Rapid, via ramachess.com", "Stockfish blog: Introducing NNUE evaluation", "Chess Programming Wiki: Alpha-Beta", "Chess.com News: Torch wins the 2026 CCC"]


# ---------------------------------------------------------------- the game
SAN = []  # the moves with their check and mate signs


def squares():
    """Where each piece stands after every half-move: {start square: [square or None, ...]}."""
    b = chess.Board()
    at = {chess.square_name(q): chess.square_name(q) for q in b.piece_map()}
    log, last = {p: [q] for p, q in at.items()}, [None]
    for san in GAME["moves"]:
        m = b.parse_san(san)
        a, z = chess.square_name(m.from_square), chess.square_name(m.to_square)
        gone = z if not b.is_en_passant(m) else z[0] + a[1]
        moved = [(a, z)]
        if b.is_castling(m):
            moved.append((("h" if z[0] == "g" else "a") + a[1], ("f" if z[0] == "g" else "d") + a[1]))
        for p, q in at.items():
            if q == gone:
                at[p] = None
        for x, y in moved:
            at[next(p for p, q in at.items() if q == x)] = y
        SAN.append(b.san(m))
        b.push(m)
        last.append((a, z))
        for p in log:
            log[p].append(at[p])
    assert b.is_checkmate()
    return log, last


LOG, LAST = squares()


def spot(square, lift=0.0):
    x, y = xy(square)
    return np.array([x, lift, -y])


def play(s, first, times, place, size=1.0, glide=0.16, tilt=None):
    """Show the board after `first` half-moves, then play one more at each of `times`."""
    s.models.append({"file": os.path.join(HERE, "board.glb"), "name": "board"})
    for p, log in LOG.items():
        home = spot(p)
        here = log[first]
        if here is None:
            s.put(f"board:p_{p}", move=[(0, (0, -40, 0))])
            continue
        move, there = [(0, spot(here) - home)], None
        for k, t in enumerate(times):
            a, z = log[first + k], log[first + k + 1]
            if a and z and a != z:
                move += [(t, spot(a) - home), (t + glide / 2, (spot(a) + spot(z)) / 2 - home + [0, 0.10, 0]), (t + glide, spot(z) - home)]
            if a and not z:
                there = (t + glide, a)
        k = {"ease": "linear"} if glide < 0.2 else {}
        if there:
            s.put(f"board:p_{p}", hinge=base.r3(home), size=keys([(0, 1), (there[0] - 0.05, 1), (there[0] + 0.04, 0)]), ease="linear")
        s.put(f"board:p_{p}", move=move, **k)
    for i in range(2):
        seen = [(0, LAST[first])] + [(t, LAST[first + k + 1]) for k, t in enumerate(times)]
        move = [(0, (0, -40, 0) if seen[0][1] is None else spot(seen[0][1][i]))]
        for t, m in seen[1:]:
            move += [(t, move[-1][1]), (t + 0.02, spot(m[i]))]
        s.put(f"board:hl{i}", move=move, ease="linear")
    if tilt:
        s.put("board:", axis=[1, 0, 0], turn=[[0, tilt]])
    s.put("board:", size=[[0, size]], move=[(0, place)])
    s.shot["played"] = [(0, first)] + [(t + glide, first + k + 1) for k, t in enumerate(times)]


def table(shot, first, times, glide=0.16, drift=0.25):
    """Bit in front of a big floating board, tipped towards the camera."""
    s, b = on_stage(shot)
    play(s, first, times, (0, 2.02, -0.1), size=0.93, glide=glide, tilt=52)
    for t in times if len(times) < 10 else times[::2]:
        s.sfx("step", t + glide, 0.30 if len(times) < 10 else 0.16, pitch=1.8)
    s.put("board:hit", move=[(0, (0, -40, 0))])
    s.tracks.insert(0, s.tracks.pop())
    s.cam(0, (-drift, 2.0, 6.15), (0, 1.66, 0), 40)
    s.cam(s.seconds, (drift, 1.95, 6.0), (0, 1.66, 0), 40)
    return s, b


def plays(shot):
    """Times of the half-moves in the four board shots (also used for the on-screen score)."""
    n, T = shot["name"], shot["seconds"]
    if n == "match":
        return 0, list(np.linspace(0.9, T - 0.7, 40)), 0.14
    if n == "sac":
        c = when(shot, "charge")
        return 40, [when(shot, "gives"), when(shot, "Torch takes") + 0.25, c - 0.35, c + 0.15, c + 0.65], 0.34
    if n == "race":
        return 45, list(np.linspace(0.5, T - 0.5, 73)), 0.09
    return 118, [0.35, 0.85, when(shot, "checkmate") - 0.15], 0.34


# ---------------------------------------------------------------- the shots
def hook(shot):
    s = in_room(shot)
    m = s.actor("mia", (-0.48, 0.03, 0.35), 10, seed=3)
    b = s.actor("bit", (0.66, 0.625, -0.10), -18, 0.90, seed=5)
    play(s, 40, [], (0.38, 0.665, 0.20), size=0.16)
    s.put("board:hit", move=[(0, (0, -40, 0))])
    m.arm("R", 0.2, 20, 95, hold=1.2)
    m.looks += [(0.3, 0), (0.7, 22)]
    t = shot["lines"][1][3]
    m.nod(t + 0.9)
    b.looks += [(t, 0), (t + 0.15, 14), (t + 0.35, -14), (t + 0.55, 0)]
    b.arm("R", t + 0.9, 120, 10, hold=0.8)
    b.hop(t + 0.9)
    s.cam(0, (0.02, 1.20, 5.2), (0.02, 1.05, 0), 40)
    s.cam(s.seconds, (0.06, 1.16, 4.6), (0.05, 1.0, 0), 40)
    return s


def grow_tree(s, at, scale, times):
    """The search tree; level n appears at times[n]. Returns {key: world place}."""
    s.models.append({"file": os.path.join(HERE, "tree.glb"), "name": "tree"})
    for key, (x, z) in spots().items():
        tag, t = "".join(map(str, key)) + "_", times[len(key)] + 0.03 * sum(k * 3 ** i for i, k in enumerate(key[::-1])) / 2
        s.put(f"tree:n{tag}", hinge=[x, z, 0], size=pop(t))
        if key:
            px, pz = spots()[key[:-1]]
            s.put(f"tree:e{tag}", hinge=[px, pz, 0], size=keys([(0, 0), (t - 0.05, 0), (t + 0.2, 1)]))


def finish_tree(s, at, scale):
    s.put("tree:", size=[[0, scale]], move=[(0, at)])


def sign_model(s, *show):
    s.models.append({"file": os.path.join(HERE, "signs.glb"), "name": "signs"})
    for n in ["count0", "count1", "count2", "count3", "keep", "skip1", "skip2", "better"]:
        if n not in show:
            s.put("signs:" + n, move=[(0, (0, -40, 0))])


def ahead(shot):
    s, b = on_stage(shot)
    t0 = when(shot, "look") - 0.1
    last = when(shot, "197")
    ts = list(np.linspace(t0, last - 0.9, 3)) + [last]
    grow_tree(s, None, None, [0.15, *(t for t in (ts[0], ts[1], ts[2]))])
    for w in ("good", "bad"):
        s.put(f"tree:{w}", move=[(0, (0, -40, 0))])
    finish_tree(s, (0, 2.22, 0), 0.98)
    sign_model(s, "count0", "count1", "count2", "count3")
    for i, t in enumerate(ts):
        s.put(f"signs:count{i}", size=pop(t, 1.0 if i < 3 else 1.1, gone=ts[i + 1] - 0.12 if i < 3 else None), move=[(0, (0, 1.48, 0.1))])
        s.chime(["C5", "E5", "G5", "C5+E5+G5+C6"][i], t, 0.28)
    b.arm("R", t0, 120, 0, hold=2.4)
    b.looks += [(0.3, 0), (0.6, 14)]
    b.hop(last + 0.1, 0.14)
    s.cam(0, (0.3, 2.0, 6.0), (0, 1.74, 0), 40)
    s.cam(s.seconds, (-0.15, 1.9, 5.7), (0, 1.70, 0), 40)
    return s


def prune(shot):
    s, b = on_stage(shot)
    bad, stop = when(shot, "one reply"), when(shot, "stops")
    grow_tree(s, None, None, [0.05, 0.10, 0.20, 0.30])
    # the first move checks out; the other two each fail at their first reply
    scan, hits = when(shot, "skip") - 0.2, {1: bad + 0.1, 2: stop + 1.0}
    order = [(0,), (0, 0), (0, 0, 0), (0, 0, 1), (0, 1), (0, 1, 0), (0, 1, 1), (0, 2), (0, 2, 0), (0, 2, 1)]
    for key, (x, z) in spots().items():
        tag = "".join(map(str, key)) + "_"
        good = [(0, 0)] + ([(scan + 0.13 * order.index(key), 1)] if key in order else [])
        red = [(0, 0)]
        for i, t in hits.items():
            if key == (i, 0, 0):
                red.append((t, 1))
            if key == (i, 0):
                red.append((t + 0.25, 1))
            if key == (i,):
                red.append((t + 0.5, 1))
        s.put(f"tree:good{tag}", hinge=[x, z, 0], size=step(good, 0.08), ease="linear")
        s.put(f"tree:bad{tag}", hinge=[x, z, 0], size=step(red, 0.08), ease="linear")
        if key and key[0] in hits and len(key) > 1 and key[1:2] != (0,) or key[1:] == (0, 1) and key[0] in hits:
            t = (stop + 0.15 if key[0] == 1 else hits[2] + 0.6) + 0.05 * key[1]
            for part in "ne":
                s.put(f"tree:{part}{tag}", move=[(0, (0, 0, 0)), (t, (0, 0, 0)), (t + 0.7, (0.1 * key[1], -4.5, 0.4))])
    finish_tree(s, (0, 2.22, 0), 0.98)
    sign_model(s, "keep", "skip1", "skip2")
    for n, x, t in (("keep", -0.78, scan + 1.4), ("skip1", 0, stop + 0.3), ("skip2", 0.78, hits[2] + 0.8)):
        s.put("signs:" + n, size=pop(t), move=[(0, (x, 1.62, 0.1))])
        if n == "keep":
            s.chime("E5 G5", t, 0.25)
        else:
            s.sfx("hit", t, 0.28, pitch=0.8)
    b.arm("R", scan, 120, 0, hold=1.3)
    b.looks += [(0.3, 0), (0.6, 14), (bad, 14), (bad + 0.2, 4)]
    b.arm("L", stop, 60, 80, hold=1.0)
    b.nod(stop)
    b.nod(hits[2] + 0.3)
    s.cam(0, (-0.3, 1.95, 5.8), (0, 1.72, 0), 40)
    s.cam(s.seconds, (0.25, 1.9, 5.7), (0, 1.70, 0), 40)
    return s


def score(shot):
    """Position in, network in the middle, verdict out. The position is the real one before move 21."""
    s, b = on_stage(shot)
    play(s, 40, [], (0, 2.62, -0.1), size=0.60, tilt=38)
    shot.pop("played")
    s.put("board:hit", move=[(0, (0, -40, 0))])
    s.tracks.insert(0, s.tracks.pop())
    s.model("net")
    T, out = s.seconds, when(shot, "trained")
    hot = {(a, i): [(0, 0)] for a, (n, *_) in enumerate(LAYERS) for i in range(n)}
    rnd = np.random.default_rng(3)
    paths = [[] for _ in range(18)]
    for t in np.arange(when(shot, "neural") - 0.3, T - 1.0, 1.15):
        lit = [0, 2]
        for a in range(4):
            ta = t + 0.27 * a
            for i in lit:
                hot[a, i] += [(ta, 1), (ta + 0.3, 0)]
            if a == 3:
                break
            nxt = [1] if a == 2 else sorted(rnd.choice(LAYERS[a + 1][0], 3, replace=False).tolist())
            for k, (i, j) in enumerate([(i, j) for i in lit for j in nxt][:6]):
                paths[a * 6 + k].append((ta + 0.02, node_at(a, i), node_at(a + 1, j)))
            lit = nxt
    for (a, i), k in hot.items():
        x, _, z = node_at(a, i)
        s.put(f"net:hot{a}_{i}", hinge=[x, z, 0], size=step(k, 0.05), ease="linear")
    for i, hops in enumerate(paths):
        size, move = [(0, 0)], [(0, (0, 0, 0))]
        for t, (x0, _, z0), (x1, _, z1) in hops:
            size += [(t, 0), (t + 0.02, 1), (t + 0.25, 1), (t + 0.27, 0)]
            move += [(t, (x0, z0, 0)), (t + 0.27, (x1, z1, 0))]
        s.put(f"net:pulse{i:02}", size=keys(size), move=move, ease="linear")
    s.put("net:edge1", move=[(0, (0, -40, 0))])
    s.put("net:", size=pop(when(shot, "small") - 0.1, 0.40), move=[(0, (0, 1.77, 0.1))])
    sign_model(s, "better")
    s.put("signs:better", size=pop(T - 1.5, 0.9), move=[(0, (0, 1.24, 0.1))])
    s.chime("C5 E5 G5", T - 1.5, 0.28)
    b.arm("R", when(shot, "score"), 120, 0, hold=1.5)
    b.looks += [(0.3, 0), (0.6, 14)]
    b.arm("R", out, 90, 30, hold=1.5)
    b.happy.append((T - 1.4, T))
    s.cam(0, (0.3, 2.0, 6.0), (0, 1.74, 0), 40)
    s.cam(T, (-0.15, 1.9, 5.7), (0, 1.70, 0), 40)
    return s


def match(shot):
    s, b = table(shot, *plays(shot))
    b.arm("R", 0.3, 120, 0, hold=1.2)
    b.looks += [(0.3, 0), (0.5, 12)]
    return s


def sac(shot):
    first, times, glide = plays(shot)
    s, b = table(shot, first, times, glide, drift=0.12)
    s.sfx("boom", times[0] + glide, 0.45, pitch=1.5)
    s.sfx("hit", times[1] + glide, 0.3)
    b.hop(times[0] + 0.3, 0.16)
    b.arm("R", times[0], 130, 0, hold=1.2)
    b.arm("L", times[0], 130, 0, hold=1.2)
    return s


def why(shot):
    s = in_room(shot)
    m = s.actor("mia", (-0.48, 0.03, 0.35), 14, seed=9)
    b = s.actor("bit", (0.66, 0.625, -0.10), -18, 0.90, seed=22)
    play(s, 41, [], (0.38, 0.665, 0.20), size=0.16)
    shot.pop("played")
    s.put("board:hit", move=[(0, (0, -40, 0))])
    m.brow = 0.035
    m.hop(0.15, 0.06)
    for side in "LR":
        m.arm(side, 0.1, 75, 70, hold=1.0, ease=0.2)
    t = shot["lines"][1][3]
    b.nod(t)
    b.nod(t + 0.35)
    b.arm("R", t + 0.8, 110, 10, hold=1.4)
    b.happy.append((t, t + 0.9))
    m.nod(t + 2.0)
    s.cam(0, (-0.05, 1.18, 4.1), (-0.05, 1.02, 0), 40)
    s.cam(s.seconds, (0.10, 1.15, 4.3), (0.05, 1.0, 0), 40)
    return s


def race(shot):
    s, b = table(shot, *plays(shot))
    b.looks += [(0.3, 0), (0.5, 12)]
    b.arm("R", 0.3, 120, 0, hold=1.5)
    return s


def mate(shot):
    first, times, glide = plays(shot)
    s, b = table(shot, first, times, glide, drift=0.1)
    end = times[-1] + glide
    king = LOG["e8"][-1]
    # the beaten king tips over on a red square
    s.tracks = [t for t in s.tracks if t["node"] != "board:hit"]
    i = next(i for i, t in enumerate(s.tracks) if t["node"].startswith("board:"))
    s.tracks[i:i] = [{"node": "board:hit", "move": keys([(0, [0, -40, 0]), (end, [0, -40, 0]), (end + 0.02, base.r3(spot(king)))]), "ease": "linear"},
                     {"node": "board:p_e8", "hinge": base.r3(spot("e8") - [0.09, 0, 0]), "axis": [0, 0, 1], "turn": keys([(0, 0), (end + 0.35, 0), (end + 0.85, 84)])}]
    s.chime("C5 E5 G5 C6:3", end, 0.35)
    s.sfx("hit", end + 0.75, 0.35)
    for k in (0.1, 0.5, 0.9):
        b.hop(end + k, 0.12)
    for side in "LR":
        b.arm(side, end, 140, 0, hold=1.5)
    b.happy.append((end, s.seconds))
    s.camera = []
    s.cam(0, (0.1, 1.95, 6.0), (0, 1.66, 0), 40)
    s.cam(end, (0.1, 1.95, 6.0), (0, 1.66, 0), 40)
    s.cam(s.seconds, (0.06, 2.0, 5.85), (0.02, 1.69, 0), 40)
    return s


def end(shot):
    s = in_room(shot)
    m = s.actor("mia", (-0.48, 0.03, 0.35), 14, seed=21)
    b = s.actor("bit", (0.66, 0.625, -0.10), -18, 0.90, seed=23)
    play(s, 0, [], (0.38, 0.665, 0.20), size=0.16)
    shot.pop("played")
    s.put("board:hit", move=[(0, (0, -40, 0))])
    b.hop(0.3)
    b.arm("R", 0.2, 130, 0, hold=1.2)
    m.nod(1.5)
    t = shot["lines"][1][3]
    m.arm("L", t, 20, 95, hold=1.6)
    last = when(shot, "My turn", 1)
    m.arm("R", last, 130, 10, hold=1.8)
    m.happy.append((last, s.seconds))
    b.happy.append((last, s.seconds))
    b.hop(last + 0.2)
    b.hop(last + 0.55)
    s.chime("C5 E5 G5 C6:2", last + 0.3, 0.3)
    s.cam(0, (0.04, 1.15, 4.75), (0.04, 1.00, 0), 40)
    s.cam(s.seconds, (0.02, 1.25, 5.3), (0.02, 1.12, 0), 40)
    return s


# ---------------------------------------------------------------- move and score, drawn on top
def label(ply):
    return f"{(ply + 1) // 2}{'.' if ply % 2 else '...'} {SAN[ply - 1]}" if ply else "Start"


def bar(ply, W, H):
    x = GAME["score"][ply]
    cp = (10000 if x[0] != "-" else -10000) if isinstance(x, str) else x * 100
    share = 1 / (1 + math.exp(-0.00368208 * max(min(cp, 2000), -2000)))
    said = {"#": "Checkmate"}.get(x, f"Mate in {x.strip('-M')}") if isinstance(x, str) else f"{x:+.1f}"
    im = finish.pill((W, H), (W * 0.08, H * 0.138, W * 0.92, H * 0.203), 22, (14, 12, 36, 205))
    d = ImageDraw.Draw(im)
    d.text((W * 0.12, H * 0.157), label(ply), font=finish.font(round(W * 0.042)), fill=finish.WHITE, anchor="lm")
    d.text((W * 0.88, H * 0.157), said, font=finish.font(round(W * 0.042)), fill=finish.ORANGE, anchor="rm")
    a, b, y0, y1 = W * 0.12, W * 0.88, H * 0.176, H * 0.190
    d.rounded_rectangle((a, y0, b, y1), 10, fill=(58, 66, 130))
    d.rounded_rectangle((a, y0, a + (b - a) * share, y1), 10, fill=(250, 240, 215))
    return im


def extra(shot, W, H):
    out = []
    if shot["name"] in ("match", "sac", "race", "mate"):
        first, times, glide = plays(shot)
        marks = [(0.15, first)] + [(t + glide * 0.6, first + k + 1) for k, t in enumerate(times)]
        for (t, ply), (to, _) in zip(marks, marks[1:] + [(shot["seconds"], 0)]):
            out.append((t, to, bar(ply, W, H)))
        im = Image.new("RGBA", (W, H))
        ImageDraw.Draw(im).text((W / 2, H * 0.213), "score by Stockfish 19, White's side", font=finish.font(round(W * 0.025), "Medium"), fill=(255, 255, 255, 215), anchor="mm")
        out.append((0.15, shot["seconds"], im))
    if shot["name"] == "end":
        t = when(shot, "it beat")
        im = finish.pill((W, H), (W * 0.14, H * 0.050, W * 0.86, H * 0.135), 26, (14, 12, 36, 215))
        d = ImageDraw.Draw(im)
        d.text((W / 2, H * 0.074), "CCC 26 RAPID FINAL", font=finish.font(round(W * 0.030)), fill=finish.ORANGE, anchor="mm")
        d.text((W / 2, H * 0.108), "Torch 257.5 - 242.5 Stockfish", font=finish.font(round(W * 0.044), "Bold"), fill=finish.WHITE, anchor="mm")
        out.append((t, shot["seconds"] - 3.95, im))
    return out


finish.EXTRA = extra
for f in (hook, ahead, prune, score, match, sac, why, race, mate, end):
    setattr(base, f.__name__, f)

if __name__ == "__main__":
    base.main()
