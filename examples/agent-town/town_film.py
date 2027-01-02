#!/usr/bin/env python3
"""Make agent-town.mp4. Same commands as ../what-is-ai/film.py, whose cast and tools it uses.

The wagon stays at the origin facing +z and the town slides past it, with the slop wave rolling behind.
"""
import math
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "what-is-ai"))
os.environ.setdefault("WORK", os.path.join(HERE, "work"))
import film as base  # noqa: E402
import finish  # noqa: E402
from film import Scene, keys, pop, when  # noqa: E402

base.OUT = os.path.join(HERE, "agent-town.mp4")
base.VOICE["nar"] = ("am_fenrir", 1.16)
base.SCRIPT = [
    ("chase", "nar", "You're in AI Agent Town! And that's a giant wave of AI slop!", None),
    ("chase", "nar", "Can you make honest money here before it gets you?", None),
    ("agents", "nar", "Everyone here is an AI agent. Give one a goal, and it does the steps itself.", None),
    ("agents", "nar", "Stanford built a town like this! They gave one agent a party idea, and the others spread the invites.", None),
    ("video", "nar", "First gate: videos! Agents can write, voice and edit them.", None),
    ("video", "nar", "But copy-paste spam? YouTube won't pay for mass-produced videos. It's gaining on you!", None),
    ("games", "nar", "Duck! Game arcade! Agents can help code a real game.", None),
    ("games", "nar", "Steam allows AI, but you must tell players. And nobody has to buy game slop!", None),
    ("shop", "nar", "Snack shop! An AI really ran one. Try one: it lost money.", None),
    ("shop", "nar", "Try two, with better tools and rules: the losing weeks mostly stopped!", None),
    ("ramp", "nar", "The road ends here! And somebody left a ramp!", None),
    ("fly", "nar", "You're airborne! So what beats the slop?", None),
    ("fly", "nar", "Your own idea! Agents do the boring work. You check everything.", None),
    ("bank", "nar", "You made it to the bank! How much will you earn?", None),
    ("bank", "nar", "Maybe a lot. Maybe zero. Anyone who promises you easy money is selling slop!", None),
]
base.LEAD = {"chase": 0.1}
base.TAIL = {"ramp": 0.35, "fly": 0.3, "bank": 2.6}
base.PANEL = {}
PANELS = {"agents": ("AI AGENT", "Goal in, steps done by itself"), "video": ("IDEA 1", "Videos"), "games": ("IDEA 2", "Games"), "shop": ("IDEA 3", "Run a shop")}
finish.CAPTION.update(y=0.70, upper=True, red={"slop", "spam", "gaining", "duck", "ends", "lost", "zero", "gets", "giant", "selling", "nobody"}, green={"money", "pay", "earn", "bank"})
finish.KEY = {"agent", "town", "honest", "goal", "itself", "stanford", "party", "invites", "videos", "edit", "youtube", "mass-produced", "game", "arcade", "code", "steam", "tell", "snack", "shop", "tools", "rules", "stopped", "ramp", "airborne", "own", "idea", "check", "lot", "easy"}
SOURCES = ["Sources", "Stanford and Google: Generative Agents (2023)", "YouTube Help: channel monetization policies", "Steamworks: Content Survey", "Anthropic: Project Vend, phases 1 and 2"]
SPEED, LENGTH = 9.0, 144.0  # metres a second; one copy of the town
AWAY = (0, -60, 0)
GATES = ["town", "video", "games", "shop", "bank", "ramp", "pit", "reel", "cabinet", "fridge"]


def extra(shot, W, H):
    """This film's own source list (the last shot is not called "end")."""
    finish.SOURCES = SOURCES
    if shot["name"] in PANELS:
        return [(0.2 if shot["name"] == "agents" else 1.5, shot["seconds"], finish.panel(*PANELS[shot["name"]], W, H))]
    return [(shot["seconds"] - 3.0, shot["seconds"], finish.sources(W, H))] if shot["name"] == "bank" else []


finish.EXTRA = extra


# ---------------------------------------------------------------- the ride
def local(s, name):
    s.models.append({"file": os.path.join(HERE, name + ".glb"), "name": name})


def ride(shot, seed, gates=(), wave=(9.0, 9.0), start=0.0, speed=SPEED, fly=None, stop=None):
    """Wagon, riders, town and wave. `gates`: (part, time the wagon passes it, sideways). `wave`: its distance behind, first and last.
    `fly(t)`: height of the wagon. `stop`: when it has braked to a halt."""
    s, T, rnd = Scene(shot), shot["seconds"], random.Random(seed)
    s.light = "day"
    fly = fly or (lambda t: 0)
    local(s, "far")

    def gone(t):  # metres travelled
        if stop is None or t < stop - 1:
            return speed * t
        u = min(t, stop) - (stop - 1)
        return speed * (stop - 1 + u - u * u / 2)
    grid = np.arange(0, T + 0.2, 0.1)
    for k in range(2):
        s.models.append({"file": os.path.join(HERE, "town.glb"), "name": f"town{k}"})
        s.put(f"town{k}:", move=[(t, (0, 0, k * LENGTH - start - gone(t))) for t in grid], ease="linear")
    local(s, "gates")
    used = {g[0] for g in gates}
    for g in GATES:
        if g not in used:
            s.put("gates:" + g, move=[(0, AWAY)])
    for g, t0, x in gates:
        s.put("gates:" + g, move=[(t, (x, 0, gone(t0) - gone(t))) for t in grid], ease="linear")
    # the wagon and its riders
    local(s, "wagon")
    for i in range(4):
        z = 0.55 if i < 2 else -0.55
        s.put(f"wagon:wheel{i}", hinge=[0, 0.20, z], axis=[1, 0, 0], turn=keys([(t, 62 * gone(t)) for t in grid]), ease="linear")
    for i in range(16):  # sparks fly out behind the back wheels
        side, off, move, size = (-1) ** i, rnd.random() * 0.25, [], []
        t = off
        while t < T:
            x, up = side * (0.5 + rnd.random() * 0.35), rnd.uniform(0.05, 0.45)
            on = fly(t) < 0.05 and (stop is None or t < stop - 0.1)
            a, b = (side * 0.5, 0.05, -0.6), (x, up, -0.6 - rnd.uniform(0.9, 1.8))
            move += [(t, a if on else AWAY), (t + 0.20, b if on else AWAY), (t + 0.21, AWAY), (t + 0.245, AWAY)]
            t += 0.25
        s.put(f"wagon:spark{i}", move=move, ease="linear")
    for i in range(14):  # wind
        t, move = rnd.random() * 0.6, [(0, AWAY)]
        while t < T:
            x, y = rnd.choice((-1, 1)) * rnd.uniform(1.3, 2.7), rnd.uniform(0.5, 3.0)
            if stop is None or t < stop - 1:
                move += [(t, AWAY), (t + 0.001, (x, y, 14)), (t + 0.45, (x, y, -12)), (t + 0.451, AWAY)]
            t += rnd.uniform(0.55, 1.1)
        s.put(f"wagon:streak{i}", move=move, ease="linear")
    m = s.actor("mia", (0, 0.0, 0), 0, seed=seed)
    b = s.actor("bit", (0, 0.0, 0), 0, seed=seed + 30)
    for side in "LR":  # legs forward: Mia sits
        m.track("leg" + side, hinge=[0, 0.34, 0], axis=[-1, 0, 0], turn=[[0, 82]])
    m.at, m.size = (0, 0.02, -0.42), 1.08
    b.at, b.size = (0, 0.40, 0.44), 0.84
    s.fly, s.grid, s.gone, s.stop = fly, grid, gone, stop
    for t_y in [max(fly(t) for t in grid[:-2]) if fly(T / 2) > 3 else 0]:  # a soft light on the faces
        s.lamp([0.9, 2.6 + t_y, 3.4], [1.0, 0.93, 0.84], 26)
    # the wave
    local(s, "slop")
    for d, (y, z) in enumerate([(0.9, 0.0), (2.5, -1.0), (4.2, -1.9)]):
        s.put(f"slop:roll{d}_", hinge=[0, y, z], axis=[1, 0, 0], turn=[[0, 40 * d], [T, 40 * d + (250 - 40 * d) * T]], ease="linear")
    s.put("slop:face", move=[(t, (0, 0.25 * math.sin(7 * t), 0.1 * math.sin(5 * t))) for t in grid])
    s.put("slop:face", hinge=[0, 3, 1.2], axis=[0, 0, 1], turn=keys([(t, 7 * math.sin(4 * t)) for t in grid]))
    for i in range(18):  # junk tumbles over the top and down the front
        t, move = -rnd.random() * 1.3, []
        while t < T:
            x = rnd.uniform(-3.6, 3.6)
            for k in range(7):
                u = k / 6
                move.append((t + 1.25 * u, (x * (1 + 0.3 * u), 4.2 + 5.5 * u - 9.5 * u * u, -1.5 + 4.6 * u)))
            move += [(t + 1.26, (0, -9, 0)), (t + 1.29, (0, -9, 0))]
            t += 1.3
        s.put(f"slop:junk{i}", axis=[1, 0.4, 0.2], turn=[[0, 0], [T, rnd.uniform(200, 420) * T]], ease="linear")
        early = [p for p in move if p[0] <= 0]
        s.put(f"slop:junk{i}", move=([(0, early[-1][1])] if early else []) + [p for p in move if p[0] > 0], ease="linear")
    far = wave if callable(wave) else lambda t: wave[0] + (wave[1] - wave[0]) * t / T
    s.put("slop:", move=[(t, (0, 0, -far(t) + 0.25 * math.sin(3 * t))) for t in grid])
    s.sfx("boom", 0.0, 0.16, pitch=0.5)
    for t in np.arange(0.9, T - 0.3, 1.4):
        s.sfx("boom", t, 0.12, pitch=0.45)
    return s, m, b


def done(s, lean=None):
    """Carry the riders and the wagon together over bumps and jumps, after their own acting."""
    rnd, actors, s.actors = random.Random(5), s.actors, []
    for a in actors:
        a.finish()
    bump = [(t, (0, s.fly(t) + (0.022 * rnd.random() if s.fly(t) < 0.05 and (s.stop is None or t < s.stop) else 0), 0)) for t in s.grid]
    for n in ("mia:", "bit:", "wagon:tub", "wagon:wheel"):
        s.put(n, hinge=[0, 0.2, 0], axis=[1, 0, 0], turn=keys(lean or [(0, 0)]), move=bump)
    return s


def shaky(s, path, amount=0.02, seed=1):
    """Camera along [(t, pos, look, fov, cut?)], with a handheld shake. A cut jumps to its key between two frames."""
    rnd, part, parts = random.Random(seed), [], []
    for p in path:
        if len(p) > 4:
            parts.append(part)
            part = []
        part.append(p)
    parts.append(part)
    for n, part in enumerate(parts):
        end = parts[n + 1][0][0] - 0.02 if n + 1 < len(parts) else s.seconds
        ts = [p[0] for p in part]
        at = list(np.arange(ts[0], end - 0.03, 0.12)) + [end]
        for t in at:
            val = lambda k, i: float(np.interp(t, ts, [p[k][i] for p in part]))  # noqa: E731
            j = [rnd.uniform(-amount, amount) for _ in range(3)]
            s.cam(t, [val(1, i) + j[i] for i in range(3)], [val(2, i) + j[i] * 0.5 for i in range(3)], float(np.interp(t, ts, [p[3] for p in part])))


def scared(m, a, b):
    m.brow = 0.035
    m.gape.append((a, b))


def crowd(s, times):
    """Robot townsfolk along the road, sliding past with the town."""
    local(s, "folk")
    for i in range(6):
        side, loop, move, last = (-1) ** i, 30.0, [], None
        for t in s.grid:
            z = (times[0] + 5.0 * i - s.gone(t) + 23) % loop - 23
            if last is not None and z > last + 1:  # back to the front of the queue, out of view
                move += [(t - 0.05, AWAY), (t - 0.04, (side * 2.05, 0, z))]
            last = z
            move.append((t, (side * 2.05, 0.10 * abs(math.sin(6 * t + i)), z)))
        s.put(f"folk:a{i}_", axis=[0, 1, 0], turn=[[0, -side * 25]], size=[[0, 1.1]], move=move, ease="linear")


# ---------------------------------------------------------------- the shots
FRONT, FACE = ((0.35, 1.55, 4.3), (0, 1.35, -1.0), 48), ((0.15, 1.35, 2.35), (0, 1.00, -0.4), 48)
REAR = ((0.3, 2.3, -5.0), (0, 1.7, 2.5), 54)


def chase(shot):
    T, t2 = shot["seconds"], shot["lines"][1][3]
    turn = when(shot, "And that's")
    s, m, b = ride(shot, 3, [("town", turn - 0.25, 0)], (10, 7.0))
    for side in "LR":
        m.arm(side, 0.1, 150, 0, hold=turn - 0.3, ease=0.2)
        m.arm(side, turn + 0.5, 70, 50, hold=1.6, ease=0.2)
    m.gape += [(0.1, turn - 0.2)]
    scared(m, turn + 0.2, turn + 2.0)
    b.looks += [(turn, 0), (turn + 0.3, 150), (t2, 150), (t2 + 0.3, 0)]
    b.arm("R", t2, 130, 0, hold=1.3)
    shaky(s, [(0, *REAR), (turn, (0.1, 2.2, -4.6), (0, 1.7, 2.5), 54), (turn + 0.05, *FRONT, 1), (t2, (0.2, 1.5, 3.9), (0, 1.45, -1), 50),
              (t2 + 0.04, *FACE, 1), (T, (-0.15, 1.35, 2.15), (0, 1.0, -0.4), 48)])
    return done(s)


def agents(shot):
    T, t2 = shot["seconds"], shot["lines"][1][3]
    s, m, b = ride(shot, 5, [], (17, 14), speed=6.5)
    crowd(s, [-4.0])
    local(s, "money")
    m.looks += [(0.3, 0), (0.7, 40), (1.6, 40), (2.0, -40), (3.2, -40), (3.6, 0)]
    b.looks += [(0.3, 0), (0.6, -35), (2.0, 35), (3.4, 0)]
    b.arm("R", 0.4, 120, 0, hold=1.4)
    b.arm("L", 2.2, 120, 0, hold=1.2)
    party = when(shot, "party", 1)
    for i in range(30):
        s.put(f"money:coin{i}", move=[(0, AWAY)])
    confetti(s, party, 21)
    m.happy.append((party, party + 1.3))
    b.hop(party, 0.15)
    for side in "LR":
        m.arm(side, party, 140, 0, hold=1.2)
    s.chime("C5 E5 G5 C6", party, 0.3)
    shaky(s, [(0, (0.9, 2.5, 5.0), (0, 1.2, -1.5), 52), (t2 - 0.1, (-0.9, 2.4, 4.7), (0, 1.2, -1.5), 52), (t2, (0.5, 2.3, 4.4), (0, 1.25, -1.2), 52, 1), (T, (-0.2, 2.1, 3.9), (0, 1.2, -1.0), 52)], 0.015)
    return done(s)


def confetti(s, t, seed, n=40, y=0.0):
    rnd = random.Random(seed)
    for i in range(n):
        x, h, z, late = rnd.uniform(-1.5, 1.5), rnd.uniform(1.2, 2.4), rnd.uniform(-1.3, 1.4), rnd.random() * 0.15
        s.put(f"money:bit{i}", axis=[0.5, 1, 0.3], turn=[[0, 0], [s.seconds, rnd.uniform(400, 900) * s.seconds]], ease="linear")
        s.put(f"money:bit{i}", move=[(0, AWAY), (t + late, AWAY), (t + late + 0.001, (0, y + 0.9, 0)), (t + late + 0.30, (x * 0.8, y + 0.9 + h, z * 0.8)), (t + late + 0.9, (x, y + 0.8 + h * 0.75, z)), (t + late + 2.4, (x * 1.2, y - 0.2, z)), (t + late + 2.41, AWAY)], ease="linear")


def video(shot):
    T, t2 = shot["seconds"], shot["lines"][1][3]
    s, m, b = ride(shot, 7, [("video", 1.5, 0), ("reel", 1.25, -2.0)], (12, 3.9))
    b.arm("R", 0.2, 130, 0, hold=1.2)
    gain = when(shot, "gaining", 1)
    m.looks += [(t2, 0), (t2 + 0.3, 50), (t2 + 1.2, 50), (t2 + 1.5, 0)]
    m.nod(0.4)
    scared(m, gain - 0.5, T)
    for side in "LR":
        m.arm(side, gain - 0.5, 80, 60, hold=2, ease=0.2)
    s.sfx("hit", gain, 0.35, pitch=0.6)
    shaky(s, [(0, *REAR), (1.25, (0.1, 2.2, -4.6), (0, 1.8, 2.5), 54), (1.30, (0.2, 1.7, 4.6), (0, 1.7, -1.5), 52, 1), (t2 + 1.6, (0.35, 1.5, 4.0), (0, 1.5, -1.2), 52),
              (gain - 0.5, (-0.25, 1.25, 2.7), (0, 1.35, -0.8), 54, 1), (T, (-0.1, 1.2, 2.3), (0, 1.35, -0.8), 54)], 0.025)
    return done(s)


def games(shot):
    T, t2 = shot["seconds"], shot["lines"][1][3]
    s, m, b = ride(shot, 9, [("games", 1.1, 0), ("cabinet", 1.85, -2.0)], (7, 7.5))
    m.nods += [(0.1, 0), (0.3, 32), (1.0, 32), (1.3, 0)]
    b.nods += [(0.1, 0), (0.3, 25), (1.0, 25), (1.3, 0)]
    tell, slop = when(shot, "tell", 1), when(shot, "nobody", 1)
    b.arm("R", tell - 0.2, 130, 0, hold=1.0)
    b.hop(tell)
    b.looks += [(slop, 0), (slop + 0.15, 20), (slop + 0.35, -20), (slop + 0.55, 20), (slop + 0.75, 0)]
    m.looks += [(slop, 0), (slop + 0.2, 16), (slop + 0.45, -16), (slop + 0.7, 0)]
    shaky(s, [(0, *REAR), (1.0, (0.0, 2.0, -4.4), (0, 1.8, 2.5), 54), (1.05, (1.6, 1.6, 3.4), (-0.3, 1.25, -1.2), 52, 1), (t2, (1.2, 1.5, 3.3), (-0.1, 1.2, -1.2), 52),
              (t2 + 0.04, *FACE, 1), (T, (-0.2, 1.4, 2.5), (0, 1.1, -0.5), 50)], 0.02)
    return done(s)


def shop(shot):
    T, t2 = shot["seconds"], shot["lines"][1][3]
    s, m, b = ride(shot, 11, [("shop", 1.0, 0), ("fridge", 1.35, 2.0)], (9, 9))
    local(s, "money")
    for i in range(40):
        s.put(f"money:bit{i}", move=[(0, AWAY)])
    lost, win = when(shot, "it lost"), when(shot, "losing", 1)
    rnd = random.Random(8)
    for i in range(30):  # money blows away, then lands in the wagon
        x, h = rnd.uniform(-1.2, 1.2), rnd.uniform(0.9, 2.0)
        t = lost + 0.03 * i if i < 15 else win + 0.05 * (i - 15)
        out = [(t, (x * 0.2, 0.9, 0.2)), (t + 0.35, (x, 0.9 + h, -0.6)), (t + 1.0, (x * 2, 1.2 + h, -7))]
        inn = [(t, (x, 4.0, 1.5)), (t + 0.55, (x * 0.28, 0.42, 0.05)), (T + 1, (x * 0.28, 0.42, 0.05))]
        path = out if i < 15 else inn
        s.put(f"money:coin{i}", axis=[1, 0, 0], turn=[[0, 0], [T, 500 * T]], ease="linear")
        s.put(f"money:coin{i}", move=[(0, AWAY), (t - 0.01, AWAY), *path, *([(t + 1.01, AWAY)] if i < 15 else [])], ease="linear")
    for k in range(4):
        s.sfx("coin", win + 0.35 + 0.17 * k, 0.28)
    s.sfx("hit", lost, 0.3, pitch=0.7)
    scared(m, lost, lost + 0.7)
    for side in "LR":
        m.arm(side, lost, 60, 110, hold=0.7)
        m.arm(side, win, 130, 0, hold=1.2)
    m.happy.append((win + 0.3, T))
    b.happy.append((win + 0.3, T))
    b.hop(win + 0.3, 0.14)
    shaky(s, [(0, *REAR), (0.9, (0.1, 2.2, -4.6), (0, 1.8, 2.5), 54), (0.95, (-1.3, 1.6, 3.9), (0.3, 1.3, -1.2), 50, 1), (t2, (-0.6, 1.5, 3.3), (0, 1.15, -0.8), 50), (T, (0.4, 1.6, 2.9), (0, 1.0, -0.4), 50)], 0.018)
    return done(s)


def ramp(shot):
    T, t = shot["seconds"], when(shot, "ramp")
    up, t_cut = T - 0.42, t - 0.45
    s, m, b = ride(shot, 13, [("ramp", up, 0), ("pit", up, 0)], lambda t: 6 - 0.9 * t if t < t_cut else 14, fly=lambda t: 0 if t < up - 0.06 else min(1.0, (t - up + 0.06) / 0.33) * 1.05)
    m.looks += [(0.2, 0), (0.4, 50), (0.9, 50), (1.1, 0)]
    scared(m, 0.3, T)
    for side in "LR":
        m.arm(side, t - 0.2, 80, 60, hold=2, ease=0.2)
    b.arm("R", t - 0.3, 20, 90, hold=2)
    shaky(s, [(0, (0.3, 1.4, 3.1), (0, 1.35, -1.0), 54), (t - 0.45, (0.1, 1.3, 2.6), (0, 1.35, -1.0), 54), (t - 0.4, (0.5, 2.3, -3.9), (0, 0.9, 3.5), 52, 1), (T, (0.3, 2.3, -3.3), (0, 1.3, 3.0), 54)], 0.03)
    return done(s, lean=[(0, 0), (up - 0.1, 0), (up + 0.1, -19), (T, -19)])


def fly(shot):
    T, t2 = shot["seconds"], shot["lines"][1][3]
    s, m, b = ride(shot, 15, [], (9, 20), fly=lambda t: 7.0 + 1.6 * math.sin(math.pi * min(t / T, 1)), speed=6.0)
    local(s, "money")
    for i in range(30):
        s.put(f"money:coin{i}", move=[(0, AWAY)])
    confetti(s, t2, 31, y=8.0)
    s.chime("C5 E5 G5 C6:2", t2, 0.35)
    m.gape.append((0, t2 - 0.9))
    for side in "LR":
        m.arm(side, 0.05, 150, 0, hold=t2 - 0.3)
    b.arm("R", t2, 140, 0, hold=1.4)
    b.happy.append((t2, t2 + 1.2))
    c = when(shot, "You check", 1)
    m.nod(c + 0.1)
    m.nod(c + 0.5)
    m.arm("R", c, 20, 95, hold=1.2)
    y = lambda t: s.fly(t)  # noqa: E731
    shaky(s, [(0, (2.6, y(0) + 3.0, 4.2), (0, y(0) + 0.3, -1.0), 54), (t2 - 0.05, (1.4, y(t2) + 2.2, 3.7), (0, y(t2) + 0.6, -0.8), 52),
              (t2, (0.3, y(t2) + 1.0, 2.9), (0, y(t2) + 0.95, -0.4), 48, 1), ((t2 + T) / 2, (0, y((t2 + T) / 2) + 1.2, 2.7), (0, y((t2 + T) / 2) + 0.97, -0.4), 48), (T, (-0.3, y(T) + 1.4, 2.6), (0, y(T) + 0.98, -0.4), 48)], 0.02)
    return done(s, lean=[(0, -14), (T * 0.5, 0), (T, 9)])


def bank(shot):
    T, t2 = shot["seconds"], shot["lines"][1][3]
    land = 0.55
    s, m, b = ride(shot, 17, [("bank", 2.05, 0)], (40, 40), fly=lambda t: max(0, 2.6 * (1 - (t / land) ** 2)) if t < land else 0.28 * max(0, math.sin(math.pi * (t - land) / 0.35)) if t < land + 0.35 else 0, stop=2.3)
    s.put("slop:", move=[(0, AWAY)])
    local(s, "money")
    rnd = random.Random(4)
    confetti(s, 1.9, 41)
    zero, sell = when(shot, "Maybe zero", 1), when(shot, "Anyone", 1)
    for i in range(30):
        x, z, t = rnd.uniform(-1.3, 1.3), rnd.uniform(-1.0, 1.4), t2 + 0.03 * i
        s.put(f"money:coin{i}", axis=[1, 0.2, 0], turn=[[0, 0], [T, 420 * T]], ease="linear")
        s.put(f"money:coin{i}", move=[(0, AWAY), (t - 0.01, AWAY), (t, (x, 4.5, z)), (zero + 0.1, (x, 1.3 + 0.05 * i, z)), (zero + 0.6, (x * 2, 4.5, z - 7)), (zero + 0.61, AWAY)], ease="linear")
    s.sfx("boom", land, 0.4, pitch=1.2)
    for k in range(3):
        s.sfx("coin", t2 + 0.1 + 0.15 * k, 0.28)
    s.sfx("hit", zero + 0.1, 0.3, pitch=0.7)
    for side in "LR":
        m.arm(side, 0.05, 150, 0, hold=1.6)
        m.arm(side, zero, 60, 110, hold=0.8)
    m.gape += [(0, 0.5), (zero, zero + 0.5)]
    m.looks += [(sell, 0), (sell + 0.2, 16), (sell + 0.5, -16), (sell + 0.8, 14), (sell + 1.1, 0)]
    b.hop(land + 0.5, 0.14)
    b.looks += [(sell, 0), (sell + 0.2, -18), (sell + 0.5, 18), (sell + 0.8, 0)]
    b.arm("R", sell + 0.2, 110, 20, hold=1.6)
    fin = T - 2.3
    m.happy.append((fin, T))
    b.happy.append((fin, T))
    m.arm("R", fin, 130, 10, hold=1.8)
    b.hop(fin)
    b.hop(fin + 0.35)
    s.chime("C5 E5 G5 C6:3", fin, 0.35)
    shaky(s, [(0, (0.4, 2.6, -5.0), (0, 2.0, 2.5), 52), (1.75, (0.2, 2.1, -4.4), (0, 1.9, 2.5), 52), (1.8, (0.8, 1.6, 4.4), (0, 1.5, -1.0), 50, 1), (t2, (0.4, 1.4, 3.4), (0, 1.1, -0.5), 48), (fin, (0.1, 1.35, 2.9), (0, 1.02, -0.4), 48), (T, (0, 1.4, 3.3), (0, 1.15, -0.4), 48)], 0.008)
    return done(s)


for f in (chase, agents, video, games, shop, ramp, fly, bank):
    setattr(base, f.__name__, f)

if __name__ == "__main__":
    base.main()
