#!/usr/bin/env python3
"""Choreograph the R6 tactical scene and film it.

Usage: python3 make_scene.py [out.mp4] [--draft] [--sound-only] [--shots-only]

A fighter is posed through named joints (see JOINTS), each with keys of [seconds, degrees]. Muzzle flashes, tracers,
sparks and gun sounds all come from one list of shots fired, so they always line up.
"""
import argparse, json, math, os, random, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "../../target/release")
FPS, S = 24, 0.28  # one stud is 0.28 m
UPPER = ["torso", "head", "right_arm", "left_arm"]
X, Y, Z = [1, 0, 0], [0, 1, 0], [0, 0, 1]
SH, HIP, NECK = 3.5 * S, 2 * S, 4 * S
# joint: (parts it moves, hinge, axis). Later joints carry the earlier ones.
JOINTS = {
    "ra": (["right_arm"], [1.5 * S, SH, 0], X),      # right arm: 0 hangs, 90 points forward
    "ray": (["right_arm"], [1.1 * S, SH, 0], Y),     # ... and swings to the left
    "la": (["left_arm"], [-1.5 * S, SH, 0], X),
    "lay": (["left_arm"], [-1.1 * S, SH, 0], Y),
    "hp": (["head"], [0, NECK, 0], X),               # head: up
    "hy": (["head"], [0, NECK, 0], Y),               # ... and left
    "rl": (["right_leg"], [0, HIP, 0], X),           # legs: forward
    "ll": (["left_leg"], [0, HIP, 0], X),
    "twist": (UPPER, [0, HIP, 0], Y),
    "lean": (UPPER, [0, HIP, 0], X),                 # upper body: back
    "roll": (UPPER, [0, HIP, 0], Z),
    "fall": ([""], [0, HIP, 0], X),                  # whole body: onto its back
    "yaw": ([""], [0, 0, 0], Y),                     # 0 faces -Z, 90 faces -X
}
MUZZLE = [1.5 * S, -0.62 * S, -0.8 * S]
GUN = ["right_arm_gun", "right_arm_barrel"]


def snap(t):
    return round(t * FPS) / FPS


def at(keys, t):
    """The film tool's own easing: slow start, slow stop."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t < t1:
            x = (t - t0) / (t1 - t0)
            x = x * x * (3 - 2 * x)
            return a + (b - a) * x
    return keys[-1][1]


def turn(p, hinge, axis, deg):
    x, y, z = (a - b for a, b in zip(p, hinge))
    s, c = math.sin(math.radians(deg)), math.cos(math.radians(deg))
    if axis is X:
        q = (x, y * c - z * s, y * s + z * c)
    elif axis is Y:
        q = (x * c + z * s, y, z * c - x * s)
    else:
        q = (x * c - y * s, x * s + y * c, z)
    return [a + b for a, b in zip(q, hinge)]


class Fighter:
    def __init__(self, name, file, pos, yaw=0, armed=True):
        self.name, self.file, self.armed = name, file, armed
        self.keys = {j: [] for j in JOINTS}
        self.pos = [[0, list(pos)]]
        self.key(0, yaw=yaw)
        self.fired, self.drops = [], None

    def key(self, t, **joints):
        t = round(t, 4)
        for j, v in joints.items():
            k = self.keys[j]
            while k and k[-1][0] >= t:
                k.pop()
            k.append([t, v])
        return self

    def hold(self, t, *joints):
        """Keep these joints where they are until `t`, so the next key starts from there."""
        return self.key(t, **{j: at(self.keys[j], t) if self.keys[j] else 0 for j in joints})

    def to(self, t0, t1, **joints):
        return self.hold(t0, *joints).key(t1, **joints)

    # ---- poses. The body stands bladed: turned right, with gun arm and head turned back to the front.
    def aim(self, t0, t1, facing, up=0):
        return self.to(t0, t1, ra=90 + up, ray=24, la=86 + up, lay=-40, hy=24, hp=0, yaw=facing - 24, lean=-5)

    def ready(self, t0, t1, facing):
        return self.to(t0, t1, ra=52, ray=12, la=62, lay=-42, hy=12, hp=0, yaw=facing - 12, lean=-8)

    def kneel(self, t0, t1, drop=0.72):
        x, _, z = self.where(t0)
        return self.to(t0, t1, ll=58, rl=-52).go(t0, t1, [x, -drop * S, z])

    def stand(self, t0, t1):
        x, _, z = self.where(t0)
        return self.to(t0, t1, ll=0, rl=0).go(t0, t1, [x, 0, z])

    def where(self, t):
        return [at([[k, p[i]] for k, p in self.pos], t) for i in range(3)]

    def go(self, t0, t1, to):
        t0, t1, here = round(t0, 4), round(t1, 4), self.where(t0)
        self.pos = [k for k in self.pos if k[0] < t0] + [[t0, here], [t1, list(to)]]
        return self

    def run(self, t0, t1, to, shot=None, stride=40, pace=0.17):
        """Move with swinging legs, and footsteps in `shot`."""
        self.go(t0, t1, to).hold(t0, "ll", "rl")
        n = max(2, round((t1 - t0) / pace))
        for i in range(1, n):
            t, a = t0 + (t1 - t0) * i / n, stride * (1 if i % 2 else -1)
            self.key(t, ll=a, rl=-a)
            if shot:
                shot.sound("step", t + 0.07, 0.5, pitch=1.0 + 0.1 * (i % 3))
        return self.key(t1, ll=0, rl=0)

    def knocked_down(self, t, back, spin=0):
        """Thrown onto the back, `back` metres away from where they face."""
        x, _, z = self.where(t)
        a = math.radians(at(self.keys["yaw"], t))
        land = [x + math.sin(a) * back, 0.0, z + math.cos(a) * back]
        self.go(t, t + 0.28, [(x + land[0]) / 2, 0.16, (z + land[2]) / 2]).go(t + 0.28, t + 0.55, [land[0], -0.26, land[2]])
        self.to(t, t + 0.55, fall=88, ll=-17, rl=-10, lean=0, twist=0, roll=0, hp=8, hy=spin)
        return self.to(t, t + 0.3, ra=125, la=140, ray=-25, lay=25).to(t + 0.3, t + 0.62, ra=20, la=35, ray=-40, lay=45)

    def point(self, p, part, t):
        for j, (parts, hinge, axis) in JOINTS.items():
            if self.keys[j] and any(part.startswith(q) for q in parts):
                p = turn(p, hinge, axis, at(self.keys[j], t))
        return [a + b for a, b in zip(p, self.where(t))]

    def tracks(self):
        out = []
        flash = {"node": f"{self.name}:right_arm_flash", "hinge": MUZZLE, "ease": "linear", "size": [[-1, 0]]}
        for i, t in enumerate(self.fired):
            k = [0.95, 0.7, 1.1, 0.8][i % 4]
            flash["size"] += [[round(t - 0.002, 4), 0], [t, k], [round(t + 0.036, 4), k], [round(t + 0.038, 4), 0]]
        out.append(flash)
        if not self.armed:
            out += [{"node": f"{self.name}:{g}", "size": [[0, 0]]} for g in GUN]
        elif self.drops:
            out += [{"node": f"{self.name}:{g}", "ease": "linear", "size": [[self.drops, 1], [self.drops + 0.002, 0]]}
                    for g in GUN]
        for j, (parts, hinge, axis) in JOINTS.items():
            if any(v for _, v in self.keys[j]):
                out += [{"node": f"{self.name}:{p}", "hinge": hinge, "axis": axis, "turn": self.keys[j]} for p in parts]
        out.append({"node": f"{self.name}:", "move": self.pos})
        return out


class Shot:
    PIECES = {"tracer": 1, "grenade": 1, "casing": 1, "fireball": 1, "fireball_core": 1, "smoke": 1, "carbine": 1,
              **{f"spark_{i}": 1 for i in range(8)}, **{f"chunk_{i}": 1 for i in range(8)}}

    def __init__(self, seconds, camera, *cast, exposure=1.25, power=1.0):
        self.seconds, self.cast, self.exposure = seconds, cast, exposure
        self.camera = [{"t": t, "pos": p, "look": l, "fov": f} for t, p, l, f in camera]
        self.sounds, self.fx, self.lamps = [], [], []
        self.lamp([-2.6, 3.05, -5.4], 42 * power, [1.0, 0.80, 0.55], dir=[0.25, -1, 0.35], cone=72)
        self.lamp([3.8, 3.05, -2.2], 46 * power, [1.0, 0.80, 0.55], dir=[-0.35, -1, 0.1], cone=74)
        self.lamp([-3.2, 4.2, 5.5], 60 * power, [0.55, 0.70, 1.0])  # moonlight side
        self.lamp([1.6, 3.4, -0.4], 20 * power, [0.75, 0.82, 1.0])  # soft fill over the lane
        self.rng = random.Random(seconds * 100)

    def lamp(self, pos, power, colour, node=None, **more):
        self.lamps.append({"at": pos, "power": power, "colour": colour, **({"node": node} if node else {}), **more})

    def sound(self, play, t, volume=1.0, **more):
        self.sounds.append({"play": play, "at": round(max(t, 0), 3), "volume": volume, **more})

    def piece(self, kind, copy=0):
        """An effect piece for this moment. A piece can be used again once its last use is over."""
        for p in self.fx:
            if p["kind"] == kind and p["copy"] == copy:
                return p
        self.fx.append({"kind": kind, "copy": copy, "size": [[-1, 0]], "move": [], "turn": []})
        return self.fx[-1]

    def show(self, kind, path, sizes, spin=(), axis=X, copy=0):
        p = self.piece(kind, copy)
        t = path[0][0]
        if p["move"]:
            p["move"].append([round(t - 0.002, 4), p["move"][-1][1]])
        p["move"] += [[round(a, 4), [round(c, 4) for c in b]] for a, b in path]
        p["size"] += [[round(t - 0.001, 4), 0]] + [[round(a, 4), b] for a, b in sizes]
        p["turn"] += [[round(a, 4), b] for a, b in spin]
        p["axis"] = axis

    def fly(self, kind, start, speed, life, t, floor=0.03, **more):
        """Throw something: it falls, bounces once and stops."""
        path, p, v, n = [], list(start), list(speed), max(2, int(life * FPS))
        for i in range(n + 1):
            path.append([t + i / FPS, list(p)])
            v[1] -= 9.8 / FPS
            p = [a + b / FPS for a, b in zip(p, v)]
            if p[1] < floor:
                p[1], v = floor, [v[0] * 0.45, -v[1] * 0.3 if abs(v[1]) > 0.8 else 0, v[2] * 0.45]
        r = self.rng
        spin = [[t, 0], [t + life, r.choice([-1, 1]) * r.uniform(300, 900)]]
        self.show(kind, path, more.pop("sizes", [[t, 1], [t + life, 1]]), spin, r.choice([X, Y, Z]), **more)
        return path

    def fire(self, who, times, target, spread=0.10, hits=None, volume=0.75, casings=True):
        """Bursts of fire: flash, recoil, tracer, casing, bang, and sparks where a round lands."""
        for i, t in enumerate(times):
            t = snap(t)
            who.fired.append(t)
            for arm, kick in (("ra", 5), ("la", 4)):
                rest = at(who.keys[arm], t)
                later = [k for k in who.keys[arm] if k[0] > t + 0.09]
                who.hold(t, arm).key(t + 0.03, **{arm: rest + kick}).key(t + 0.085, **{arm: rest})
                who.keys[arm] += later
            a = who.point(MUZZLE, "right_arm", t)
            b = [c + self.rng.uniform(-spread, spread) for c in target]
            d = [q - p for p, q in zip(a, b)]
            far = math.sqrt(sum(c * c for c in d))
            u = [c / far for c in d]
            yaw = math.degrees(math.atan2(-u[0], -u[2]))
            begin, end = [p + c * 0.6 for p, c in zip(a, u)], [p - c * 0.55 for p, c in zip(b, u)]
            fly = max(1.0, round(far / 55 * FPS)) / FPS
            self.show("tracer", [[t, begin], [t + fly, end]], [[t, 1], [t + fly, 1], [t + fly + 0.001, 0]],
                      [[t - 0.001, yaw], [t + fly, yaw]], Y, copy=i % 3 + 3 * self.cast.index(who))
            self.sound("gun", t, volume, pitch=round(self.rng.uniform(0.92, 1.08), 3),
                       pan=max(-0.6, min(0.6, a[0] * 0.15)))
            if casings and i < 4:
                eject = [who.point([1.75 * S, 1.9 * S, -0.9 * S], "right_arm", t), [0.9, 1.5, 0.4]]
                self.fly("casing", *eject, 0.9, t, copy=i + 4 * self.cast.index(who))
            if hits:
                self.sparks(b, t + fly, hits, i % 2 + 2 * self.cast.index(who))

    def sparks(self, p, t, n, copy=0):
        for i in range(n):
            v = [self.rng.uniform(-2, 2), self.rng.uniform(0.6, 2.8), self.rng.uniform(-1.6, 1.6)]
            self.fly(f"spark_{i}", p, v, 0.18, t, copy=copy, sizes=[[t, 1], [t + 0.17, 0]])

    def build(self):
        copies = sorted({p["copy"] for p in self.fx})
        models = [{"file": "yard.glb", "name": "yard"}] + [{"file": f.file, "name": f.name} for f in self.cast]
        models += [{"file": "effects.glb", "name": f"fx{c}"} for c in copies]
        tracks = [t for f in self.cast for t in f.tracks()]
        for c in copies:
            used = {p["kind"]: p for p in self.fx if p["copy"] == c}
            for kind in sorted(self.PIECES):
                p = used.get(kind)
                node = f"fx{c}:{kind}"
                if not p:
                    if not any(k != kind and kind.startswith(k) for k in self.PIECES):
                        tracks.append({"node": node, "size": [[0, 0]]})
                    continue
                tracks.append({"node": node, "size": p["size"], "ease": "linear"})
                if p["turn"]:
                    tracks.append({"node": node, "axis": p["axis"], "turn": p["turn"], "ease": "linear"})
                tracks.append({"node": node, "move": p["move"], "ease": "linear"})
        lamps = list(self.lamps)
        for f in self.cast:
            if f.fired:
                lamps.append({"node": f"{f.name}:right_arm_flash", "at": [MUZZLE[0], MUZZLE[1] - 0.05, MUZZLE[2] - 0.22],
                              "power": 26, "colour": [1.0, 0.72, 0.36]})
        return {"models": models, "seconds": self.seconds, "light": "night", "ground": "asphalt", "tracks": tracks,
                "camera": self.camera, "lamps": lamps, "sounds": self.sounds, "exposure": self.exposure, "floor": 0}


OP, RAIDER = "operator.glb", "raider.glb"


def stack_up():
    a, b = Fighter("alpha", OP, [6.2, 0, 3.15], 90), Fighter("bravo", OP, [7.4, 0, 3.25], 90)
    s = Shot(4.4, [(0, [-0.6, 0.75, 4.7], [3.6, 0.75, 3.1], 40), (4.4, [-0.1, 0.95, 4.9], [1.9, 0.85, 3.0], 38)], a, b)
    a.ready(0, 0.01, 90).run(0, 1.7, [1.9, 0, 3.05], s)
    b.ready(0, 0.01, 90).run(0.1, 2.0, [3.15, 0, 3.15], s)
    a.kneel(1.7, 2.05)
    a.to(2.3, 2.6, la=172, lay=0).to(3.2, 3.38, la=95, lay=-8).to(3.75, 4.0, la=62, lay=-42)  # hold, then go
    b.to(2.1, 2.5, hy=70).to(2.7, 3.0, hy=12).to(3.3, 3.45, hp=-16).to(3.45, 3.65, hp=0)         # checks behind, nods
    s.sound("reload", 2.75, 0.45)
    return s


def contact():
    a = Fighter("alpha", OP, [0.72, 0, 3.0], 0)
    r1, r2 = Fighter("red1", RAIDER, [-2.3, 0, -1.9], -90), Fighter("red2", RAIDER, [1.7, 0, -4.4], 180)
    s = Shot(3.4, [(0, [-0.15, 1.5, 4.9], [-0.55, 0.8, -1.6], 40), (3.4, [-0.1, 1.42, 4.4], [0.15, 0.85, -1.6], 36)], a, r1, r2)
    a.ready(0, 0.01, 6).to(0.3, 0.9, lean=-3).aim(2.7, 3.0, 8)
    r1.ready(0, 0.01, -90).run(0, 2.0, [0.1, 0, -1.9], s, stride=24, pace=0.4)
    r1.to(2.15, 2.4, hy=-80).aim(2.5, 2.9, 190)
    r2.ready(0, 0.01, 200).to(1.0, 1.5, hy=50).to(2.0, 2.4, hy=0)
    return s


def breakout():
    a, b = Fighter("alpha", OP, [0.72, 0, 3.0], 0), Fighter("bravo", OP, [2.6, 0, 3.9], 90)
    s = Shot(3.4, [(0, [1.45, 0.62, 0.55], [0.3, 0.88, 2.8], 46), (3.4, [1.25, 0.72, 0.25], [0.0, 0.88, 2.8], 46)], a, b)
    a.aim(0, 0.01, 10).go(0, 0.4, [0.45, 0, 2.75]).to(0, 0.4, ll=16, rl=-14)
    b.ready(0, 0.01, 90).run(0.9, 2.6, [-0.75, 0, 3.5], s)
    s.fire(a, [0.42, 0.54, 0.67, 1.25, 1.38, 1.5, 1.63, 2.3, 2.42, 2.54], [0.1, 0.9, -1.9])
    return s


def return_fire():
    r1 = Fighter("red1", RAIDER, [0.1, 0, -1.9], 180)
    r2, r3 = Fighter("red2", RAIDER, [1.75, 0, -4.1], 180), Fighter("red3", RAIDER, [-2.9, 0, -4.2], -90)
    a = Fighter("alpha", OP, [0.45, 0, 2.75], 0)
    s = Shot(3.4, [(0, [1.3, 0.72, 0.75], [-0.2, 0.75, -2.6], 48), (3.4, [1.0, 0.85, 0.55], [-0.3, 0.7, -3.4], 48)], r1, r2, r3, a)
    a.aim(0, 0.01, 6)
    r1.aim(0, 0.01, 186)
    s.fire(a, [0.12, 0.25, 0.38], [0.1, 0.95, -1.75], hits=5, volume=0.6, casings=False)
    r1.knocked_down(0.27, 0.7, 20)
    s.sound("hit", 0.27, 0.8), s.sound("hit", 0.8, 0.6, pitch=0.7)
    r2.ready(0, 0.01, 180).aim(0.5, 0.8, 176)
    r3.ready(0, 0.01, -90).run(0.2, 1.5, [-1.35, 0, -4.55], s).aim(1.5, 1.8, 186)
    s.fire(r2, [0.9, 1.05, 1.2, 1.75, 1.9, 2.05, 2.7, 2.85], [0.6, 0.9, 2.6], casings=False)
    s.fire(r3, [2.0, 2.15, 2.3, 2.95, 3.1], [-0.6, 0.9, 2.2], casings=False)
    return s


def grenade():
    b = Fighter("bravo", OP, [-0.6, 0, 2.55], 0)
    r2 = Fighter("red2", RAIDER, [1.75, 0, -4.1], 180)
    s = Shot(4.4, [(0, [1.55, 0.62, 3.9], [-0.5, 0.52, 1.8], 44), (4.4, [1.35, 0.85, 4.15], [-0.5, 0.75, 1.5], 46)], b, r2)
    b.ready(0, 0.01, 0).kneel(0, 0.01).to(0, 0.01, lean=-22, hp=8)
    r2.aim(0, 0.01, 160)
    s.fire(r2, [0.2, 0.33, 0.46, 1.1, 1.23, 1.36, 2.0, 2.12], [-0.45, 0.68, 1.45], spread=0.22, hits=6, volume=0.6, casings=False)
    b.to(0.2, 0.32, lean=-34, hp=-10).to(0.7, 1.0, lean=-22, hp=5).to(1.1, 1.22, lean=-34, hp=-10).to(1.55, 1.8, lean=-14, hp=0)
    b.to(1.6, 2.0, la=18, lay=0).to(2.05, 2.4, la=60, lay=-20)                      # takes it from the belt
    s.sound("reload", 2.2, 0.5, pitch=1.6)
    b.stand(2.45, 2.75).to(2.45, 2.85, la=215, lay=0, lean=12, twist=22, hp=0)      # winds up over the shoulder
    b.to(2.95, 3.12, la=70, lean=-20, twist=-22)                                     # throws
    b.to(3.5, 3.85, la=62, lay=-42, twist=0, lean=-24).kneel(3.3, 3.65)
    grip = [-1.5 * S, 1.85 * S, -0.35 * S]
    held = [[2.05 + i / 24, b.point(grip, "left_arm", 2.05 + i / 24)] for i in range(24)]
    s.show("grenade", held, [[2.05, 1], [3.01, 1]])
    s.fly("grenade", b.point(grip, "left_arm", 3.02), [0.1, 3.1, -7.2], 1.0, 3.02)
    s.sound("jump", 3.0, 0.12, pitch=0.5)
    return s


def blast():
    r2, r3 = Fighter("red2", RAIDER, [1.15, 0, -3.3], 180), Fighter("red3", RAIDER, [-1.35, 0, -4.75], 180)
    s = Shot(3.4, [(0, [2.7, 0.95, 0.9], [-0.1, 0.6, -3.2], 48), (0.95, [2.65, 0.95, 0.85], [0.0, 0.6, -3.2], 46),
                   (1.05, [2.75, 1.05, 1.0], [0.05, 0.78, -3.2], 48), (1.2, [2.66, 0.93, 0.9], [0, 0.66, -3.2], 48),
                   (3.4, [2.45, 0.9, 0.7], [0.1, 0.62, -3.1], 46)], r2, r3)
    r2.aim(0, 0.01, 174), r3.aim(0, 0.01, 180)
    s.fire(r2, [0.05, 0.18], [0, 0.9, 2.5], casings=False, volume=0.6)
    s.fly("grenade", [0.05, 1.7, -0.6], [0.05, -0.2, -5.2], 0.95, 0, sizes=[[0, 1], [0.95, 1], [0.955, 0]])
    s.sound("beep", 0.42, 0.10, pitch=1.9)
    r2.to(0.5, 0.65, hp=-28, hy=40, ra=50, la=50).to(0.68, 0.9, lean=14, la=130, ra=110)       # sees it, recoils
    t, c = snap(0.96), [0.1, 0.35, -2.75]
    s.show("fireball", [[t, c], [t + 0.5, [c[0], 0.95, c[2]]]], [[t, 0.4], [t + 0.09, 2.3], [t + 0.2, 2.5], [t + 0.42, 0]])
    s.show("fireball_core", [[t, c], [t + 0.5, [c[0], 0.8, c[2]]]], [[t, 1], [t + 0.08, 3.2], [t + 0.24, 0]])
    s.lamp([0, 0.7, 0], 95, [1.0, 0.60, 0.28], node="fx0:fireball_core")
    for i, (dx, dz) in enumerate([(-0.5, 0.1), (0.45, -0.3), (0.0, 0.35), (-0.15, -0.5)]):
        up = [c[0] + dx * 1.8, 1.5 + 0.35 * i, c[2] + dz * 1.8]
        s.show("smoke", [[t + 0.1, c], [t + 0.7, [c[0] + dx, 0.7 + 0.2 * i, c[2] + dz]], [3.6, up]],
               [[t + 0.1, 0.2], [t + 0.5, 1.1], [t + 1.0, 1.0], [3.35, 0]], copy=i)
    for i in range(16):
        v = [s.rng.uniform(-3.4, 3.4), s.rng.uniform(2.5, 5.6), s.rng.uniform(-1.2, 3.6)]
        s.fly(f"chunk_{i % 8}", c, v, 2.3, t, copy=i // 8, floor=0.05)
    s.sparks(c, t, 8, 0), s.sparks(c, t + 0.05, 8, 1)
    r2.knocked_down(t + 0.02, 1.5, -20)
    r3.knocked_down(t + 0.05, 0.7, 10)
    s.sound("boom", t, 1.0), s.sound("hit", t + 0.6, 0.7, pitch=0.6), s.sound("rain", t + 0.35, 0.16, seconds=1.5, fade=[0.1, 1.2])
    return s


def close_quarters():
    """Alpha (right, facing left) against the last raider."""
    a, r = Fighter("alpha", OP, [1.9, 0, -1.6], 90), Fighter("red4", RAIDER, [-3.3, 0, -1.6], -90, armed=False)
    s = Shot(5.9, [(0, [0.2, 0.85, 1.25], [0.0, 0.75, -1.6], 60), (1.5, [-0.05, 0.75, 1.15], [0.0, 0.75, -1.6], 54),
                   (3.4, [-0.3, 0.7, 0.75], [-0.25, 0.78, -1.6], 54), (4.6, [-0.8, 0.65, 0.95], [-0.7, 0.7, -1.6], 56),
                   (5.9, [-0.9, 0.8, 1.2], [-1.0, 0.6, -1.6], 56)], a, r)
    guard = dict(la=105, lay=-30, ra=105, ray=30, lean=-8, twist=0, roll=0, hy=0, hp=0)
    a.ready(0, 0.01, 90).run(0, 1.0, [0.62, 0, -1.6], s, stride=26, pace=0.25)
    r.to(0, 0.01, la=70, ra=70, lay=-20, ray=20, lean=-14).run(0, 1.05, [-0.42, 0, -1.6], s, stride=46, pace=0.15)
    a.aim(0.85, 1.08, 90)
    # a kick sends the carbine flying
    r.to(1.08, 1.24, rl=98, lean=22).to(1.3, 1.55, rl=0, **guard)
    hit = snap(1.22)
    a.drops = hit
    s.fly("carbine", a.point([1.5 * S, 1.7 * S, -0.9 * S], "right_arm", hit), [1.6, 3.6, -1.6], 1.7, hit, floor=0.06,
          sizes=[[hit, 1], [5.9, 1]])
    s.sound("hit", hit, 0.9, pitch=1.5), s.sound("reload", hit + 0.75, 0.3, pitch=0.6)
    a.to(hit, hit + 0.12, ra=150, la=110, lean=12).to(hit + 0.3, 1.85, yaw=90, **guard)
    # raider: a wide right hook, ducked under
    r.to(1.95, 2.15, ra=80, ray=-55, twist=-38).to(2.18, 2.34, ra=92, ray=48, twist=42).to(2.5, 2.75, **guard)
    a.kneel(2.05, 2.22, 0.62).to(2.05, 2.22, lean=-26, roll=-10).stand(2.42, 2.6)
    s.sound("wind", 2.12, 1.6, seconds=0.3, pitch=6, fade=[0.12, 0.15])
    # alpha: body blow, jab, cross
    for t, arm, side, reel, sway in [(2.62, "l", -1, -16, 0), (3.02, "r", 1, 14, 8), (3.42, "l", -1, 20, -10)]:
        yaw = arm + "ay"
        a.to(t - 0.14, t - 0.02, **{arm + "a": 62, yaw: 0, "twist": 26 * side * -1})
        a.to(t, t + 0.09, **{arm + "a": 94 if t > 2.7 else 74, yaw: -10 * -side, "twist": 30 * side, "lean": -16})
        a.to(t + 0.15, t + 0.3, **{arm + "a": 105, yaw: 30 * side, "twist": 0, "lean": -8})
        r.to(t + 0.07, t + 0.16, lean=reel, roll=sway, hp=18 if reel > 0 else -12, twist=-20 * side)
        r.to(t + 0.2, t + 0.36, lean=0, roll=0, hp=0, twist=0)
        s.sound("hit", t + 0.07, 0.9, pitch=1.25 - 0.1 * side)
        s.sparks([-0.02, 1.0 if t > 2.7 else 0.75, -1.45], snap(t + 0.08), 3, 1)
    r.go(3.45, 3.75, [-0.62, 0, -1.6]).go(3.05, 3.4, [-0.52, 0, -1.6])
    a.go(2.6, 3.4, [0.5, 0, -1.6])
    # and a turning kick to finish
    a.go(4.05, 4.45, [0.30, 0.14, -1.6]).to(4.0, 4.5, yaw=450).to(4.25, 4.45, rl=100, lean=26, la=60, ra=40)
    r.to(3.95, 4.3, **{**guard, "ra": 80, "la": 70})
    s.sound("wind", 4.1, 1.8, seconds=0.4, pitch=5, fade=[0.15, 0.15])
    r.knocked_down(4.46, 1.6, -15)
    s.sound("hit", 4.46, 1.3, pitch=0.8), s.sound("hit", 4.98, 1.0, pitch=0.55)
    s.sparks([-0.35, 0.95, -1.5], snap(4.46), 8, 2)
    a.go(4.62, 4.85, [0.2, 0, -1.6]).to(4.6, 4.9, rl=0, ll=0, **guard)
    a.to(5.15, 5.7, la=6, ra=6, lay=-4, ray=4, lean=0, hp=-6)
    return s


def clear():
    a, b = Fighter("alpha", OP, [-0.35, 0, -1.2], 180), Fighter("bravo", OP, [2.6, 0, -1.9], 90)
    r = Fighter("red4", RAIDER, [-2.2, -0.26, -2.6], -60, armed=False)
    s = Shot(4.4, [(0, [-0.3, 0.42, 1.0], [0.0, 0.82, -1.4], 48), (4.4, [0.35, 0.55, 1.35], [0.15, 0.82, -1.4], 48)], a, b, r)
    r.to(0, 0.01, fall=88, ll=-17, rl=-10, la=40, ra=30, lay=40, ray=-40)
    a.ready(0, 0.01, 186).to(0.3, 0.8, hy=50).to(1.2, 1.8, hy=-35).to(2.0, 2.3, hy=-55)
    b.ready(0, 0.01, 90).run(0, 1.5, [0.72, 0, -1.35], s).ready(1.5, 1.9, 172).to(2.0, 2.3, hy=60)
    # fist bump, then both look out over the yard
    a.to(2.3, 2.6, la=88, lay=38), b.to(2.35, 2.6, hy=60)
    b.to(2.3, 2.6, yaw=130, la=96, lay=-8), s.sound("hit", 2.62, 0.35, pitch=1.8)
    a.to(2.85, 3.2, la=62, lay=-42, hy=12), b.to(2.85, 3.2, la=62, lay=-42, yaw=172, hy=0)
    a.to(3.3, 3.5, hp=10)
    return s


SHOTS = [stack_up, contact, breakout, return_fire, grenade, blast, close_quarters, clear]


def film():
    shots = [f().build() for f in SHOTS]
    total = sum(s["seconds"] for s in shots)
    bass = "A2 A2 - A2 A2 - A2 C3 | A2 A2 - A2 G2 - E2 G2 | F2 F2 - F2 F2 - F2 A2 | E2 E2 - E2 G2 - G#2 B2"
    lead = "A4:3 C5 B4:4 | E4:3 G4 A4:4 | F4:3 A4 C5:4 | B4:3 G#4 E4:4"
    # quiet until the first burst at the third shot
    hot = shots[0]["seconds"] + shots[1]["seconds"]
    beat = {"tempo": 132, "loop": True, "fade": [0.2, 2.5]}
    return {"size": [960, 540], "fps": FPS, "samples": 8, "shots": shots, "sounds": [
        {"play": "wind", "volume": 0.12, "fade": [1, 2]},
        {"notes": bass, "wave": "triangle", "volume": 0.42, **beat, "fade": [2, 2.5]},
        {"notes": "C3 - C8 - C5 - C8 C8", "wave": "noise", "volume": 0.5, **beat, "at": hot},
        {"notes": lead, "wave": "square", "volume": 0.13, **beat, "at": hot, "seconds": total - hot}]}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", nargs="?", default=os.path.join(HERE, "r6-tactical.mp4"))
    ap.add_argument("--draft", action="store_true", help="small and grainy, in a few minutes")
    ap.add_argument("--sound-only", action="store_true", help="keep a finished film's picture, redo its sound")
    ap.add_argument("--shots-only", action="store_true", help="only write scene.json and the models")
    a = ap.parse_args()
    for m in ["operator", "raider", "yard", "effects"]:
        subprocess.run([f"{BIN}/sculta", "eval", "--strict", "--scene", "--out", f"{HERE}/{m}.glb", f"{HERE}/{m}.sculta"],
                       check=True, stdout=subprocess.DEVNULL)
    shots = os.path.join(HERE, "scene.json")
    with open(shots, "w") as f:
        json.dump(film(), f)
        f.write("\n")
    if not a.shots_only:
        more = ["--size", "480x270", "--samples", "3"] * a.draft + ["--sound-only"] * a.sound_only
        subprocess.run([f"{BIN}/sculta-film", shots, os.path.abspath(a.out), *more], check=True)


if __name__ == "__main__":
    main()
