#!/usr/bin/env python3
"""Make ai-money.mp4, "How can AI make you money?". Same commands as ../what-is-ai/film.py, whose cast and tools it uses.

A calm ride through AI Agent Town. The wagon stays at the origin facing +z; the town glides past and eases to a halt at each stop.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "what-is-ai"))
os.environ.setdefault("WORK", os.path.join(HERE, "work"))
import film as base  # noqa: E402
import finish  # noqa: E402
from film import Scene, keys, pop, when  # noqa: E402

base.OUT = os.path.join(HERE, "ai-money.mp4")
base.VOICE.update(mia=("af_bella", 1.0), bit=("am_puck", 0.97))
base.SCRIPT = [
    ("hook", "mia", "Bit, how can AI make you money?", None),
    ("hook", "bit", "Hop in! This is Agent Town. Give an AI agent a goal, and it works through the steps.", None),
    ("video", "bit", "Stop one: videos! AI can help you write, voice and edit.", None),
    ("video", "bit", "YouTube shares ad money once you have 1,000 subscribers and enough views. But mass-produced copies don't get paid.", "YouTube shares ad money once you have a thousand subscribers and enough views. But mass-produced copies don't get paid."),
    ("games", "bit", "Stop two: games! AI can help you code, draw and test.", None),
    ("games", "bit", "Putting a game on Steam costs 100 dollars. You sell it, but you must tell players where you used AI.", "Putting a game on Steam costs one hundred dollars. You sell it, but you must tell players where you used AI."),
    ("work", "bit", "Stop three: jobs! Use AI to do work for other people.", None),
    ("work", "bit", "Upwork says its freelancers doing AI work earn 34% more per hour.", "Upwork says its freelancers doing AI work earn thirty-four percent more per hour."),
    ("shop", "bit", "Stop four: a shop! Anthropic let an AI run a real one.", None),
    ("shop", "bit", "First, it lost money. With better tools and rules, the losing weeks mostly stopped.", None),
    ("end", "mia", "So I just press a button and get rich?", None),
    ("end", "bit", "Nope! Nobody can promise that. AI does the boring work. You bring the idea, and you check everything.", None),
    ("end", "mia", "Then let's make something people want!", None),
]
base.LEAD = {"hook": 0.5, "video": 0.9, "games": 0.9, "work": 0.9, "shop": 0.9, "end": 0.6}
base.TAIL = {"hook": 0.7, "video": 0.8, "games": 0.8, "work": 1.0, "shop": 1.0, "end": 3.6}
base.PANEL = {}
PANELS = {"video": ("1. VIDEOS", "Earn from ads", "New channels, from Feb 2027: 1,000 subscribers, plus 8,000\nwatch hours in a year or enough Shorts views"),
          "games": ("2. GAMES", "Earn from sales", "Steam fee: $100 per game, paid back after $1,000 in sales"),
          "work": ("3. JOBS", "Earn from clients", "Upwork's own 2026 figures. Simple AI tasks are paying less"),
          "shop": ("4. A SHOP", "Earn from products", "Anthropic's Project Vend, with people helping")}
finish.TITLE = ("WELCOME TO AGENT TOWN", "HOW CAN AI MAKE\nYOU MONEY?", 0.098)
finish.CAPTION.update(y=0.735, upper=True, red={"copies", "don't", "lost", "nope", "nobody"}, green={"money", "paid", "earn", "sell", "34%", "rich"})
finish.KEY = {"ai", "agent", "town", "goal", "steps", "videos", "games", "jobs", "shop", "youtube", "1,000", "subscribers", "steam", "100", "dollars", "tell", "upwork", "more", "real", "tools", "rules", "stopped", "idea", "check", "want", "stop", "one", "two", "three", "four"}
SOURCES = ["Sources", "YouTube Help: Partner Program and its 2027 update", "Steamworks: Steam Direct fee, Content Survey", "Upwork: Future Workforce Index 2026", "Anthropic: Project Vend, phases 1 and 2"]
LENGTH, AWAY = 144.0, (0, -60, 0)
THINGS = ["town", "video", "games", "shop", "work", "bank", "ramp", "pit", "reel", "cabinet", "fridge", "desk"]


# ---------------------------------------------------------------- particles
class Particles:
    """Pools of little parts. Each one is used again as soon as its last life is over."""
    SIZES = dict(dust=70, star=60, coin=50, play=24, pix=44, tick=20, fire=170)

    def __init__(self, scene, seed):
        self.s, self.rnd = scene, random.Random(seed)
        self.lives = {k: [[] for _ in range(n)] for k, n in self.SIZES.items()}

    def add(self, kind, t, life, path, size=1.0, grow=0.15, fade=0.4):
        """`path(u)`: place at u = 0..1 of its life. It swells in over `grow` and shrinks away over `fade` of that."""
        if t >= self.s.seconds:
            return
        for lane in self.lives[kind]:
            if not lane or lane[-1][0] + lane[-1][1] + 0.02 < t:
                return lane.append((t, life, path, size, grow, fade))

    def fountain(self, kind, at, t0, t1, rate, up=2.6, out=0.8, life=1.5, size=1.0, pull=3.6):
        r, t = self.rnd, t0
        while t < t1:
            a, k, v = r.uniform(0, 2 * math.pi), r.uniform(0.3, 1) * out, up * r.uniform(0.8, 1.15)
            self.add(kind, t, life, lambda u, a=a, k=k, v=v: (at[0] + k * u * life * math.cos(a), at[1] + v * u * life - pull / 2 * (u * life) ** 2, at[2] + k * u * life * math.sin(a)), size * r.uniform(0.75, 1.2))
            t += r.uniform(0.6, 1.4) / rate

    def swirl(self, kind, at, t0, t1, rate, radius=0.9, height=2.6, life=2.4, size=1.0, turns=1.3):
        r, t, k = self.rnd, t0, 0
        while t < t1:
            a, w = k * 2.4, radius * r.uniform(0.85, 1.15)
            self.add(kind, t, life, lambda u, a=a, w=w: (at[0] + w * (1 - 0.45 * u) * math.cos(a + 2 * math.pi * turns * u), at[1] + height * u, at[2] + w * (1 - 0.45 * u) * math.sin(a + 2 * math.pi * turns * u)), size * r.uniform(0.7, 1.2), 0.2, 0.35)
            t += 1 / rate
            k += 1

    def burst(self, kind, at, t, n, speed=2.0, life=1.1, size=1.0, pull=1.2, flat=False):
        r = self.rnd
        for i in range(n):
            a, e = 2 * math.pi * (i + r.random() * 0.6) / n, 0.1 if flat else math.asin(r.uniform(-1, 1))
            v = speed * r.uniform(0.75, 1.1) if not flat else speed
            d = (math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e))
            self.add(kind, t + r.random() * 0.04, life * r.uniform(0.8, 1.1), lambda u, d=d, v=v: tuple(at[i] + d[i] * v * (1 - (1 - u) ** 2.4) * 0.6 - (pull * u * u * 0.6 if i == 1 else 0) for i in range(3)), size * r.uniform(0.7, 1.15), 0.03, 0.6)

    def stream(self, kind, a, b, t0, t1, rate, arch=1.2, life=1.3, size=1.0, spread=0.15):
        """From a to b along an arc."""
        r, t = self.rnd, t0
        while t < t1:
            j, h = [r.uniform(-spread, spread) for _ in range(3)], arch * r.uniform(0.8, 1.2)
            self.add(kind, t, life, lambda u, j=j, h=h: tuple(a[i] + (b[i] - a[i]) * u + j[i] * math.sin(math.pi * u) + (h * 4 * u * (1 - u) if i == 1 else 0) for i in range(3)), size, 0.12, 0.12)
            t += 1 / rate

    def air(self, rate=9, kind="dust", size=1.0):
        """Glowing dust that drifts all around."""
        r, t = self.rnd, -3.0
        while t < self.s.seconds:
            x, y, z, w = r.uniform(-2.6, 2.6), r.uniform(0.2, 3.4), r.uniform(-4.5, 3.0), r.uniform(0, 6.28)
            f = lambda u, x=x, y=y, z=z, w=w: (x + 0.35 * math.sin(w + 4 * u), y + 0.6 * u, z + 0.3 * math.cos(w + 3 * u))  # noqa: E731
            if t >= 0:
                self.add(kind, t, 3.2, f, size * r.uniform(0.6, 1.3), 0.3, 0.4)
            elif t + 3.2 > 0.4:  # already under way when the shot opens
                k = -t / 3.2
                self.add(kind, 0, 3.2 * (1 - k), lambda u, f=f, k=k: f(k + (1 - k) * u), size * r.uniform(0.6, 1.3), 0.01, 0.4)
            t += 1 / rate

    def write(self):
        for kind, lanes in self.lives.items():
            for i, lane in enumerate(lanes):
                if not lane:
                    self.s.put(f"fx:{kind}{i}_", size=[[0, 0]])
                    continue
                move, size = [], [(0, 0)]
                for t, life, path, full, grow, fade in lane:
                    steps = max(6, int(life * 7))
                    move += [(t + life * k / steps, path(k / steps)) for k in range(steps + 1)]
                    size += [(t, 0), (t + life * grow, full), (t + life * (1 - fade), full), (t + life, 0)]
                turn = self.rnd.uniform(90, 260) * self.rnd.choice((-1, 1))
                k = dict(axis=[0, 1, 0], turn=[[0, 0], [self.s.seconds, turn * self.s.seconds]]) if kind in ("coin", "pix", "star") else {}
                self.s.put(f"fx:{kind}{i}_", size=keys(size), move=move, ease="linear", **k)


# ---------------------------------------------------------------- the ride
def local(s, name):
    s.models.append({"file": os.path.join(HERE, name + ".glb"), "name": name})


def cruise(shot, seed, light, gate=None, prop=None, agents=(), speed=4.2, halt=4.0, start=0.0, gate_at=-9.0):
    """Wagon, riders and town. The town eases to a stop at `halt`; `gate` ends up behind the wagon and `prop` beside it."""
    s, T = Scene(shot), shot["seconds"]
    s.light, slow = light, 2.4
    s.exposure = {"day": 1.0, "sunset": 1.45, "night": 1.25}[light]
    if halt is None:
        halt, slow = T + 9, 1.0

    def gone(t):
        if t <= halt - slow:
            return speed * t
        u = min(t, halt) - (halt - slow)
        return speed * (halt - slow + u - u * u / (2 * slow))
    grid, total = np.arange(0, T + 0.2, 0.1), gone(T + 1)
    s.gone, s.halt, s.grid = gone, halt, grid
    local(s, "far")
    for k in range(2):
        s.models.append({"file": os.path.join(HERE, "town.glb"), "name": f"town{k}"})
        s.put(f"town{k}:", move=[(t, (0, 0, k * LENGTH - start - gone(t))) for t in grid], ease="linear")
    local(s, "gates")
    spots = {gate: (1.0 if prop else 0, gate_at), prop: (1.72, -1.15)}
    for g in THINGS:
        x, z = spots.get(g, (0, None))
        s.put("gates:" + g, move=[(0, AWAY)] if z is None else [(t, (x, 0, z + total - gone(t))) for t in grid], ease="linear")
    if agents:
        local(s, "folk")
        for i in range(6):
            if i >= len(agents):
                s.put(f"folk:a{i}_", move=[(0, AWAY)])
                continue
            x, z, turn = agents[i]
            s.put(f"folk:a{i}_hand2", hinge=[0.3, 0.7, 0], axis=[0, 0, 1], turn=[[t, 22 * math.sin(5 * t + i)] for t in np.round(grid, 2).tolist()])
            s.put(f"folk:a{i}_", axis=[0, 1, 0], turn=[[0, turn]], size=[[0, 0.95]], move=[(t, (x, 0.05 * abs(math.sin(3.2 * t + i)), z + total - gone(t))) for t in grid], ease="linear")
    local(s, "wagon")
    for n in ("spark", "streak"):
        s.put("wagon:" + n, move=[(0, AWAY)])
    for i in range(4):
        s.put(f"wagon:wheel{i}", hinge=[0, 0.20, 0.55 if i < 2 else -0.55], axis=[1, 0, 0], turn=keys([(t, math.degrees(gone(t) / 0.2)) for t in grid]), ease="linear")
    m, b = s.actor("mia", (0, 0.02, -0.42), 0, 1.08, seed=seed), s.actor("bit", (0, 0.40, 0.44), 0, 0.84, seed=seed + 30)
    for side in "LR":
        m.track("leg" + side, hinge=[0, 0.34, 0], axis=[-1, 0, 0], turn=[[0, 82]])
    local(s, "fx")
    p = Particles(s, seed)
    p.air()
    t = 0.0
    while t < min(halt - 0.4, T):  # a trail of stardust behind the wheels
        for side in (-1, 1):
            x, h = side * p.rnd.uniform(0.40, 0.60), p.rnd.uniform(0.2, 0.7)
            p.add("star", t, 0.9, lambda u, x=x, h=h: (x * (1 + 0.5 * u), 0.08 + h * u, -0.7 - 2.2 * u), 0.75, 0.1, 0.7)
        t += 0.09
    s.lamp([0.9, 2.8, 3.6], [1.0, 0.92, 0.82], 26 if light != "night" else 34)
    return s, m, b, p


def done(s, p):
    """Settle the riders and the wagon together, with a soft rocking while they roll."""
    actors, s.actors = s.actors, []
    for a in actors:
        a.finish()
    going = lambda t: min(1, max(0, (s.halt - t) / 1.5))  # noqa: E731
    sway = [(t, (0, 0.010 * (1 + math.sin(9 * t)) * going(t), 0)) for t in s.grid]
    tip = keys([(t, 1.1 * math.sin(4.3 * t) * going(t) + (2.2 * math.sin(7 * (t - s.halt + 0.9)) * math.exp(-3 * (t - s.halt + 0.9)) if t > s.halt - 0.9 else 0)) for t in s.grid])
    for n in ("mia:", "bit:", "wagon:tub", "wagon:wheel"):
        s.put(n, hinge=[0, 0.2, 0], axis=[1, 0, 0], turn=tip, move=sway)
    p.write()
    return s


def orbit(s, path):
    """One unbroken camera move through [(t, angle, near, height, look, fov)]: 0 degrees is in front of the wagon, 180 behind it."""
    for t, a, r, h, look, fov in path:
        a = math.radians(a)
        s.cam(t, (0.56 * r * math.sin(a), h, r * math.cos(a)), look, fov)


STOP_LOOK = (0.70, 1.32, -0.6)


def arrive(s, far=5.4):
    """From behind, under the sign, round to the front, then a slow push in."""
    T, h = s.seconds, s.halt
    orbit(s, [(0, 182, 5.6, 2.5, (0, 1.9, 2.5), 52), (0.9, 180, 5.5, 2.5, (0, 1.9, 2.5), 52), (1.9, 222, 5.3, 3.3, (0, 1.3, 0.9), 56), (2.9, 296, 5.4, 3.2, (0.15, 1.1, 0), 58),
              (h + 0.1, 349, far + 0.5, 2.25, (0.60, 1.40, -0.6), 51), ((h + T) / 2, 356, far + 0.2, 2.0, STOP_LOOK, 51), (T, 361, far - 0.1, 1.9, STOP_LOOK, 51)])


def stop_scene(shot, seed, light, gate, prop, agents):
    s, m, b, p = cruise(shot, seed, light, gate, prop, agents)
    h = s.halt - 0.5
    p.burst("star", (0, 0.15, 0), h, 20, speed=2.6, life=1.0, size=1.1, pull=0, flat=True)
    s.chime("C5 E5 G5", h, 0.2)
    m.looks += [(h - 0.3, 0), (h + 0.2, 32), (h + 1.9, 32), (h + 2.4, 0)]
    b.looks += [(h - 0.2, 0), (h + 0.3, 26), (h + 1.5, 26), (h + 1.9, 0)]
    arrive(s)
    return s, m, b, p, h


# ---------------------------------------------------------------- the shots
def hook(shot):
    T, t2 = shot["seconds"], shot["lines"][1][3]
    s, m, b, p = cruise(shot, 3, "day", "town", None, speed=2.2, halt=None, gate_at=2.2 * 1 + 1.5)
    goal = when(shot, "goal", 1)
    m.arm("R", 0.5, 20, 95, hold=1.3)
    m.nod(t2 + 0.2)
    b.looks += [(0.5, 0), (0.9, -25), (t2, -25), (t2 + 0.3, 0)]
    b.hop(t2)
    b.arm("R", t2, 130, 0, hold=1.4)
    b.arm("L", goal - 0.2, 120, 0, hold=1.5)
    p.fountain("star", (0, 0.9, 0.3), t2, t2 + 0.5, 30, up=3.0, out=1.1)
    p.swirl("star", (0, 0.5, 0.1), goal - 0.1, T, 11, radius=1.1, height=2.4, size=1.1)
    s.chime("G4 C5 E5 G5", goal, 0.25)
    orbit(s, [(0, 14, 4.3, 1.65, (0, 1.42, -0.5), 48), (t2 * 0.9, 4, 3.9, 1.55, (0, 1.38, -0.5), 48), ((t2 + T) / 2, -14, 4.3, 1.85, (0, 1.40, -0.5), 49), (T, -26, 4.9, 2.2, (0, 1.42, -0.5), 50)])
    return done(s, p)


def video(shot):
    T = shot["seconds"]
    s, m, b, p, h = stop_scene(shot, 7, "day", "video", "reel", [(1.02, -0.50, 15)])
    ad, bad = when(shot, "shares", 1), when(shot, "But mass", 1)
    p.fountain("play", (1.72, 2.1, -1.1), h + 0.2, ad + 0.6, 6, up=2.5, out=0.75, life=1.9)
    p.swirl("star", (1.72, 0.3, -1.1), h, T, 9, radius=0.95, height=2.8)
    p.stream("coin", (1.72, 1.9, -0.9), (0.36, 0.50, 0.12), ad, bad, 9, arch=0.9)
    for k in range(4):
        s.sfx("coin", ad + 0.9 + 0.5 * k, 0.16)
    b.arm("R", ad, 120, 0, hold=1.6)
    m.happy.append((ad + 0.9, ad + 2.3))
    # a lump of copied junk pops up, and crumbles to dust
    local(s, "slop")
    s.put("slop:junk", move=[(0, AWAY)])
    for d, (y, z) in enumerate([(0.9, 0.0), (2.5, -1.0), (4.2, -1.9)]):
        s.put(f"slop:roll{d}_", hinge=[0, y, z], axis=[0, 0, 1], turn=[[t, 6 * math.sin(3 * t + d)] for t in np.arange(0, T, 0.2).round(2).tolist()])
    gone = when(shot, "don't", 1) + 0.25
    s.put("slop:", size=pop(bad, 0.17, gone=gone), move=[(0, (1.55, 0, 0.35))])
    p.burst("pix", (1.55, 0.5, 0.4), gone + 0.05, 40, speed=2.4, life=1.3, size=0.8, pull=2.0)
    s.sfx("hit", gone, 0.25, pitch=0.8)
    m.looks += [(bad, 0), (bad + 0.3, 30), (gone + 0.6, 30), (gone + 1.0, 0)]
    return done(s, p)


def games(shot):
    T = shot["seconds"]
    s, m, b, p, h = stop_scene(shot, 9, "sunset", "games", "cabinet", [(0.98, -0.45, 20)])
    sell, tell = when(shot, "You sell", 1), when(shot, "tell", 1)
    p.swirl("pix", (1.72, 0.2, -1.1), h, sell, 12, radius=1.0, height=3.0, turns=1.6)
    p.fountain("pix", (1.72, 2.3, -1.1), h + 0.3, sell, 7, up=2.4, out=0.8)
    p.stream("coin", (1.72, 1.6, -0.6), (0.36, 0.50, 0.12), sell - 0.2, sell + 1.5, 10, arch=1.0)
    p.fountain("star", (1.72, 2.3, -1.1), tell, T, 10, up=2.2, out=0.9)
    for k in range(3):
        s.sfx("coin", sell + 0.9 + 0.4 * k, 0.16)
    m.arm("L", h + 0.3, 110, 0, hold=1.2)
    b.arm("R", tell - 0.1, 130, 0, hold=1.4)
    b.hop(tell)
    m.nod(tell + 0.4)
    return done(s, p)


def work(shot):
    T = shot["seconds"]
    s, m, b, p, h = stop_scene(shot, 11, "sunset", "work", "desk", [(0.95, -0.45, 20), (1.85, -0.30, 185)])
    more = when(shot, "34", 1)
    p.fountain("tick", (1.72, 1.8, -1.0), h + 0.2, more, 5, up=2.2, out=0.8, life=2.0, size=1.2)
    p.swirl("star", (1.72, 0.3, -1.0), h, T, 8, radius=1.1, height=2.6)
    p.stream("coin", (1.72, 1.4, -0.9), (0.36, 0.50, 0.12), more - 0.3, T - 1.0, 13, arch=1.0)
    p.burst("star", (0, 1.0, 0.1), more + 0.9, 24, speed=2.6)
    for k in range(5):
        s.sfx("coin", more + 0.8 + 0.35 * k, 0.16)
    m.happy.append((more + 0.5, T))
    for side in "LR":
        m.arm(side, more + 0.3, 125, 0, hold=1.4)
    b.hop(more + 0.9, 0.12)
    b.arm("R", more - 0.6, 120, 0, hold=1.2)
    return done(s, p)


def shop(shot):
    T = shot["seconds"]
    s, m, b, p, h = stop_scene(shot, 13, "sunset", "shop", "fridge", [(0.95, -0.45, 20)])
    lost, fix = when(shot, "it lost", 1), when(shot, "With better", 1)
    p.swirl("star", (1.72, 0.3, -1.1), h, T, 8, radius=1.05, height=2.8)
    r = p.rnd
    for k in range(18):  # coins drift out of the wagon like balloons
        x, z = r.uniform(0.30, 0.48), r.uniform(0.0, 0.4)
        p.add("coin", lost + 0.05 * k, 1.8, lambda u, x=x, z=z: (x * (1 + 2 * u), 0.6 + 2.9 * u * u + 0.4 * u, z + 0.3 * math.sin(6 * u)), 1.0, 0.1, 0.35)
    p.swirl("dust", (1.72, 0.2, -1.1), fix, T, 14, radius=1.2, height=2.6, size=1.8, turns=2)
    p.stream("coin", (1.72, 1.5, -0.6), (0.36, 0.50, 0.12), fix + 0.9, T - 1.0, 8, arch=1.0)
    for k in range(4):
        s.sfx("coin", fix + 1.9 + 0.4 * k, 0.16)
    s.chime("E4 C4", lost, 0.2)
    m.nods += [(lost, 0), (lost + 0.3, -14), (lost + 1.2, -14), (lost + 1.6, 0)]
    b.arm("R", fix, 120, 0, hold=1.6)
    m.happy.append((fix + 2.0, T))
    b.nod(fix + 0.6)
    return done(s, p)


def end(shot):
    T, t2, t3 = shot["seconds"], shot["lines"][1][3], shot["lines"][2][3]
    s, m, b, p = cruise(shot, 17, "night", "bank", None, speed=2.0, halt=2.6)
    idea, check, show = when(shot, "You bring", 1), when(shot, "you check", 1), shot["lines"][2][3] + 0.9
    m.arm("R", 0.6, 20, 95, hold=1.4)
    b.looks += [(t2, 0), (t2 + 0.15, 18), (t2 + 0.38, -18), (t2 + 0.6, 0)]
    b.arm("R", when(shot, "AI does", 1), 120, 0, hold=1.3)
    b.arm("L", idea, 120, 0, hold=1.3)
    m.nod(check + 0.2)
    p.swirl("star", (0, 0.6, -0.42), idea - 0.1, t3, 12, radius=0.85, height=2.2, size=1.1)
    s.chime("C5 E5 G5", idea, 0.22)
    s.lamp([0, 1.9, 1.6], [1.0, 0.8, 0.5], 5)
    for k, (x, y, z, n) in enumerate([(-1.7, 5.2, -8, 34), (1.8, 6.0, -9, 34), (0.1, 6.6, -9, 34), (-1.3, 6.3, -8, 34), (1.4, 5.1, -8, 34), (0, 5.8, -7, 34)]):
        t = show + 0.55 * k
        p.add("star", t - 0.55, 0.55, lambda u, x=x, y=y, z=z: (x * 0.7 + x * 0.3 * u, 1.0 + (y - 1.0) * u, z), 1.6, 0.05, 0.1)
        p.burst("fire", (x, y, z), t, n, speed=3.4, life=1.7, size=1.5, pull=1.5)
        s.sfx("boom", t, 0.16, pitch=1.6)
    p.fountain("star", (0, 0.9, 0.1), show, T - 0.6, 14, up=3.2, out=1.1)
    for a in (m, b):
        a.happy.append((show + 0.2, T))
        for side in "LR":
            a.arm(side, show, 135, 0, hold=1.9)
    b.hop(show, 0.12)
    b.hop(show + 0.45, 0.12)
    s.chime("C5 E5 G5 C6:3", show, 0.28)
    orbit(s, [(0, 16, 4.6, 1.75, (0, 1.38, -0.5), 48), (t2, 8, 4.1, 1.6, (0, 1.36, -0.5), 48), (idea, -8, 4.0, 1.6, (0, 1.38, -0.5), 48), (t3 + 0.2, -10, 4.2, 1.6, (0, 1.42, -0.5), 48),
              (show + 1.0, -4, 5.4, 1.5, (0, 2.0, -0.8), 52), (T, 2, 6.2, 1.5, (0, 2.25, -0.8), 53)])
    return done(s, p)


# ---------------------------------------------------------------- panels
def extra(shot, W, H):
    T, n = shot["seconds"], shot["name"]
    finish.SOURCES = SOURCES
    if n in PANELS:
        head, sub, note = PANELS[n]
        lines = note.split("\n")
        im = finish.pill((W, H), (W * 0.08, H * 0.045, W * 0.92, H * (0.136 + 0.018 * len(lines))), 26, (14, 12, 36, 205))
        d = ImageDraw.Draw(im)
        d.text((W / 2, H * 0.070), head, font=finish.font(round(W * 0.034)), fill=finish.ORANGE, anchor="mm")
        d.text((W / 2, H * 0.102), sub, font=finish.font(round(W * 0.050), "Bold"), fill=finish.WHITE, anchor="mm")
        for i, line in enumerate(lines):
            d.text((W / 2, H * (0.134 + 0.018 * i)), line, font=finish.font(round(W * 0.0265), "Medium"), fill=(214, 216, 236), anchor="mm")
        return [(3.6, T, im)]
    return []


finish.EXTRA = extra
for f in (hook, video, games, work, shop, end):
    setattr(base, f.__name__, f)

if __name__ == "__main__":
    base.main()
