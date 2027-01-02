#!/usr/bin/env python3
"""Make what-is-ai.mp4: a short vertical explainer, modelled and ray traced with Sculta.

  python3 film.py voices            speak the script into work/ (needs kokoro-onnx, see README)
  python3 film.py render [--draft | --fast] [--only net,token]   ray trace the shots into work/
  python3 film.py still SHOT SECONDS [out.png]    one quick picture, to check a pose
  python3 film.py finish            captions, panels, sound mix -> what-is-ai.mp4
"""
import json
import math
import os
import random
import subprocess
import sys

import numpy as np

import models
from models import node_at, LAYERS

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("WORK", os.path.join(HERE, "work"))
FILM = os.environ.get("SCULTA_FILM", os.path.join(HERE, "..", "..", "target", "release", "sculta-film"))
OUT = os.path.join(HERE, "what-is-ai.mp4")
FPS, SIZE, RATE = 24, (576, 1024), 24000  # the frames are enlarged to 1080x1920, then lettered

# shot, who, text on screen, how it is said (if different)
SCRIPT = [
    ("hook", "mia", "Everyone keeps talking about AI. But what IS it?", "Everyone keeps talking about A I. But what is it?"),
    ("bit", "bit", "It's not magic. And it's not a human brain. Come on, I'll show you!", None),
    ("define", "bit", "AI is a machine-based system. People give it a goal. It makes predictions, recommendations, or decisions.", "A I is a machine-based system. People give it a goal. It makes predictions, recommendations, or decisions."),
    ("year", "bit", "And the name is older than you think. It was coined in 1955, for a workshop at Dartmouth.", "And the name is older than you think. It was coined in nineteen fifty-five, for a workshop at Dartmouth."),
    ("wow", "mia", "1955? That's older than my grandma!", "Nineteen fifty-five? That's older than my grandma!"),
    ("learn", "bit", "Older programs mostly followed rules people wrote. Machine learning finds patterns in examples. At first it makes mistakes. With practice, it gets better.", None),
    ("net", "bit", "Many systems use a neural network: layers of simple units, joined by connections. Training adjusts the strength of each connection, until the errors shrink.", None),
    ("token", "bit", "A chatbot's language model is trained to predict what comes next, one small piece of text at a time.", None),
    ("ask", "mia", "So it's always right?", None),
    ("wrong", "bit", "Nope! It can sound confident and still be wrong. That's called a hallucination.", None),
    ("end", "mia", "So modern AI learns patterns, makes predictions, and I check the important stuff.", "So modern A I learns patterns, makes predictions, and I check the important stuff."),
    ("end", "bit", "Exactly. Now you know what AI is!", "Exactly. Now you know what A I is!"),
]
VOICE = {"mia": ("af_bella", 1.06), "bit": ("am_puck", 1.04)}  # Kokoro voice and speed
LEAD = {"learn": 0.5, "year": 0.25, "define": 0.35, "net": 0.35, "token": 0.35}
TAIL = {"end": 2.8, "define": 0.6, "year": 0.5, "learn": 1.9, "net": 0.7, "token": 1.3, "wrong": 0.8}
PANEL = {"define": ("WHAT IT IS", "A goal in, a prediction out"), "year": ("WHERE THE NAME CAME FROM", "Coined 1955, workshop 1956"), "learn": ("MACHINE LEARNING", "Patterns from examples"),
         "net": ("NEURAL NETWORK", "Layers + adjustable weights"), "token": ("LANGUAGE MODEL", "Predict the next token"), "wrong": ("HALLUCINATION", "Confident, but wrong")}


# ---------------------------------------------------------------- voices and timing
def voices():
    import soundfile as sf
    from kokoro_onnx import Kokoro
    k = Kokoro(os.environ["KOKORO_MODEL"], os.environ["KOKORO_VOICES"])
    os.makedirs(WORK, exist_ok=True)
    for i, (_, who, text, said) in enumerate(SCRIPT):
        a, rate = k.create(said or text, voice=VOICE[who][0], speed=VOICE[who][1])
        loud = np.flatnonzero(np.abs(a) > 0.01)
        a = a[max(loud[0] - 400, 0):loud[-1] + 1600]
        if who == "bit":  # a touch higher, with a faint metallic double
            a = np.interp(np.arange(0, len(a), 1.07), np.arange(len(a)), a)
            d = np.zeros_like(a)
            d[150:] = a[:-150]
            a = a * 0.85 + d * 0.25
        sf.write(os.path.join(WORK, f"line{i:02}.wav"), a / np.abs(a).max() * 0.85, rate)


def load_wav(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def timeline():
    """[{name, start, seconds, lines: [(index, who, text, at, length, audio)]}], times inside a shot from its start."""
    shots, at = [], 0.0
    for i, (name, who, text, _) in enumerate(SCRIPT):
        a = load_wav(os.path.join(WORK, f"line{i:02}.wav"))
        if not shots or shots[-1]["name"] != name:
            shots.append({"name": name, "lines": [], "seconds": LEAD.get(name, 0.2)})
        s = shots[-1]
        s["lines"].append((i, who, text, s["seconds"], len(a) / RATE, a))
        s["seconds"] += len(a) / RATE + 0.22
    for s in shots:
        s["seconds"] = math.ceil((s["seconds"] + TAIL.get(s["name"], 0.15)) * FPS) / FPS
        s["start"] = at
        at += s["seconds"]
    return shots


def when(shot, word, line=0):
    """Roughly when `word` is said: speech time shared out by letters."""
    _, _, text, at, length, _ = shot["lines"][line]
    return at + length * text.lower().index(word.lower()) / len(text)


# ---------------------------------------------------------------- movement
def r3(p):
    return [round(float(x), 4) for x in p]


def keys(pairs):
    """Sorted keys with strictly increasing times."""
    out = []
    for t, x in sorted(pairs, key=lambda p: p[0]):
        t = round(max(t, 0), 4)
        if out and t <= out[-1][0]:
            t = round(out[-1][0] + 0.001, 4)
        out.append([t, x])
    return out


def step(pairs, width=0.03):
    """On/off keys: hold each value, switch quickly."""
    out = [(0, pairs[0][1])]
    for (_, a), (t, b) in zip(pairs, pairs[1:]):
        out += [(t, a), (t + width, b)]
    return keys(out)


def pop(t, full=1.0, gone=None):
    k = [(0, 0), (t, 0), (t + 0.18, full * 1.18), (t + 0.30, full * 0.95), (t + 0.40, full)]
    return keys(k + ([(gone, full), (gone + 0.15, 0)] if gone else []))


class Actor:
    """A character: local poses first, then its place in the set. y is up and z is towards the camera here."""
    INFO = {"mia": dict(neck=(0, 0.72, 0), sh=(0.15, 0.64, 0), eye=(0.15, 1.04, 0.34), mouth=(0, 0.91, 0.34)),
            "bit": dict(neck=(0, 0.27, 0), sh=(0.25, 0.27, 0), eye=(0.095, 0.472, 0.196), mouth=(0, 0.385, 0.196))}

    def __init__(self, scene, name, at, turn=0, size=1.0, seed=1):
        self.s, self.n, self.at, self.turn, self.size, self.i = scene, name, at, turn, size, self.INFO[name]
        self.rnd = random.Random(seed)
        self.nods, self.tilts, self.looks = [(0, 0)], [(0, 0)], [(0, 0)]
        self.arms = {"L": [(0, 0)], "R": [(0, 0)]}
        self.lift = {"L": [(0, 0)], "R": [(0, 0)]}
        self.hops, self.happy, self.brow = [], [], 0
        self.gape = []  # times with the mouth wide open, without speaking
        scene.models.append({"file": f"{name}.glb", "name": name})

    def arm(self, side, t, out=0, fwd=0, hold=1.0, ease=0.28):
        """Swing an arm sideways (`out`) and forwards (`fwd`), hold, and let it drop."""
        for k, x in ((self.arms, out), (self.lift, fwd)):
            k[side] = [p for p in k[side] if p[0] < t] or [(0, 0)]  # a new gesture takes over from an unfinished one
            last = k[side][-1][1]
            k[side] += [(t, last), (t + ease, x), (t + ease + hold, x), (t + 2 * ease + hold, 0)]

    def nod(self, t, deg=9):
        self.nods += [(t, 0), (t + 0.14, deg), (t + 0.32, 0)]

    def hop(self, t, h=0.09):
        self.hops.append((t, h))

    def track(self, part, **k):
        self.s.tracks.append({"node": f"{self.n}:{part}", **k})

    def finish(self):
        s, i, T = self.s, self.i, self.s.seconds
        # mouth: follows the loudness of this actor's lines
        open_, shut = [], []
        for f in range(int(T * FPS) + 2):
            t, loud = f / FPS, 0
            for _, who, _, at, _, a in s.shot["lines"]:
                if who == self.n and 0 <= t - at < len(a) / RATE:
                    w = a[int((t - at) * RATE):int((t - at + 0.05) * RATE)]
                    loud = float(np.sqrt((w ** 2).mean())) if len(w) else 0
            x = min(1.25, 0.35 + loud * 5) if loud > 0.022 else 0
            if any(a <= t < b for a, b in self.gape):
                x = 1.45
            open_.append((t, round(x, 3)))
            shut.append((t, 0 if x else 1))
        self.track("head_talk", hinge=i["mouth"], size=keys(open_), ease="linear")
        self.track("head_smile", hinge=i["mouth"], size=keys(shut), ease="linear")
        # blinks, and happy closed eyes
        shuts = list(self.happy)
        t = self.rnd.uniform(0.6, 1.8)
        while t < T - 0.2:
            if not any(a - 0.3 < t < b + 0.3 for a, b in self.happy):
                shuts.append((t, t + 0.10))
            t += self.rnd.uniform(1.6, 3.2)
        shuts.sort()
        for side, sx in (("L", -1), ("R", 1)):
            hinge = [sx * i["eye"][0], i["eye"][1], i["eye"][2]]
            e, l = [(0, 1)], [(0, 0)]
            for a, b in shuts:
                e += [(a, 1), (a + 0.02, 0), (b, 0), (b + 0.02, 1)]
                l += [(a, 0), (a + 0.02, 1), (b, 1), (b + 0.02, 0)]
            self.track("head_eye" + side, hinge=hinge, size=keys(e), ease="linear")
            self.track("head_lid" + side, hinge=hinge, size=keys(l), ease="linear")
            sh = [sx * i["sh"][0], *i["sh"][1:]]
            self.track("arm" + side, hinge=sh, axis=[-1, 0, 0], turn=keys(self.lift[side]))
            self.track("arm" + side, hinge=sh, axis=[0, 0, sx], turn=keys(self.arms[side]))
        if self.n == "mia" and self.brow:
            self.track("head_brow", move=[[0, [0, self.brow, 0]]])
        sway = [(t, 2.2 * math.sin(1.7 * t + self.rnd.random())) for t in np.arange(0, T + 0.5, 0.5)]
        self.track("head", hinge=i["neck"], axis=[1, 0, 0], turn=keys(self.nods))
        self.track("head", hinge=i["neck"], axis=[0, 0, 1], turn=keys(sway if len(self.tilts) == 1 else self.tilts))
        self.track("head", hinge=i["neck"], axis=[0, 1, 0], turn=keys(self.looks))
        # breathing and hops, then the place in the set
        bob = [(t, [0, 0.008 * (1 + math.sin(3.3 * t)) , 0]) for t in np.arange(0, T + 0.3, 0.3)]
        self.track("", move=keys(bob))
        for t, h in self.hops:
            self.track("", move=keys([(t, [0, 0, 0]), (t + 0.14, [0, h, 0]), (t + 0.28, [0, 0, 0])]))
        self.track("", size=[[0, self.size]], turn=[[0, self.turn]], axis=[0, 1, 0], move=[[0, r3(self.at)]])


class Scene:
    def __init__(self, shot):
        self.shot, self.seconds = shot, shot["seconds"]
        self.models, self.tracks, self.actors, self.camera, self.lamps, self.sounds = [], [], [], [], [], []
        self.exposure, self.light = 1.0, "night"

    def actor(self, *a, **k):
        self.actors.append(Actor(self, *a, **k))
        return self.actors[-1]

    def model(self, name):
        self.models.append({"file": name + ".glb", "name": name})

    def put(self, node, move=None, **k):
        if move is not None:
            k["move"] = keys([(t, r3(p)) for t, p in move])
        self.tracks.append({"node": node, **k})

    def sfx(self, play, at, volume=0.5, **k):
        self.sounds.append({"play": play, "at": round(max(at, 0), 3), "volume": volume, **k})

    def chime(self, notes, at, volume=0.25, tempo=300):
        self.sounds.append({"notes": notes, "wave": "triangle", "tempo": tempo, "at": round(max(at, 0), 3), "volume": volume})

    def cam(self, t, pos, look, fov=36):
        self.camera.append({"t": round(t, 3), "pos": r3(pos), "look": r3(look), "fov": fov})

    def lamp(self, at, colour, power, **k):
        self.lamps.append({"at": at, "colour": colour, "power": power, **k})

    def json(self):
        for a in self.actors:
            a.finish()
        for i, *_, at, _, _ in self.shot["lines"]:
            self.sounds.append({"file": os.path.join(WORK, f"line{i:02}.wav"), "at": round(at, 3), "volume": 1.0})
        return {"models": [{**m, "file": os.path.join(HERE, m["file"])} for m in self.models], "seconds": self.seconds, "light": self.light, "ground": "none",
                "tracks": self.tracks, "camera": self.camera, "lamps": self.lamps, "sounds": self.sounds, "exposure": self.exposure, "shutter": 0.35}


def in_room(shot):
    s = Scene(shot)
    s.model("room")
    s.lamp([-1.3, 2.7, 2.6], [1.0, 0.86, 0.70], 17)      # warm key
    s.lamp([1.7, 2.3, 2.2], [0.62, 0.66, 1.0], 9)        # cool fill
    s.lamp([0.0, 2.5, -0.7], [0.75, 0.55, 1.0], 5)       # violet from behind
    return s


def on_stage(shot):
    """The idea space, with Bit in front at the lower left."""
    s = Scene(shot)
    s.model("stage")
    for i in range(3):
        s.put(f"stage:mote{i}", move=[(0, (0, 0, 0)), (s.seconds, (0.1 * (i - 1), 0.35 + 0.1 * i, 0))], ease="linear")
    s.lamp([-2.4, 4.2, 4.2], [1.0, 0.90, 0.78], 42)
    s.lamp([2.8, 2.6, 3.4], [0.55, 0.62, 1.0], 20)
    s.lamp([0.0, 3.4, -2.4], [0.70, 0.45, 1.0], 22)
    return s, s.actor("bit", (-0.42, 0.06, 1.25), 18, 1.25)


# ---------------------------------------------------------------- the shots
def hook(shot):
    s = in_room(shot)
    m = s.actor("mia", (-0.48, 0.03, 0.35), 8, seed=3)
    b = s.actor("bit", (0.60, 0.625, 0.05), -18, 0.95, seed=5)
    T = s.seconds
    m.arm("L", 0.25, 30, 55, hold=0.9)
    m.arm("R", 0.35, 30, 55, hold=0.8)
    t = when(shot, "But what")
    m.arm("R", t, 20, 95, hold=0.9)
    m.looks += [(t - 0.2, 0), (t + 0.15, 26)]
    b.looks += [(0.4, 0), (0.8, -22)]
    b.hop(t + 0.5)
    s.cam(0, (0.02, 1.20, 5.3), (0.02, 1.05, 0), 40)
    s.cam(T, (0.02, 1.15, 4.75), (0.02, 1.00, 0), 40)
    return s


def bit(shot):
    s = in_room(shot)
    m = s.actor("mia", (-0.62, 0.03, -0.10), 40, seed=3)
    b = s.actor("bit", (0.55, 0.625, 0.10), -6, 1.0, seed=6)
    b.arm("L", 0.15, 70, 10, hold=0.5)
    b.arm("R", 0.15, 70, 10, hold=0.5)
    t = when(shot, "human")
    b.looks += [(t - 0.3, 0), (t - 0.1, 16), (t + 0.15, -16), (t + 0.4, 12), (t + 0.6, 0)]
    c = when(shot, "Come on")
    b.hop(c)
    b.hop(c + 0.32)
    b.arm("R", c, 120, 10, hold=0.8)
    b.happy.append((c, s.seconds))
    m.nod(c + 0.5)
    s.cam(0, (0.50, 1.18, 2.75), (0.52, 1.00, 0), 38)
    s.cam(s.seconds, (0.53, 1.15, 2.35), (0.54, 0.99, 0), 38)
    return s


def define(shot):
    s, b = on_stage(shot)
    s.model("machine")
    s.model("ideas")
    hide(s, "goal", "outA", "outB", "outC")
    t0, tg = when(shot, "machine"), when(shot, "goal")
    outs = [("outA", when(shot, "predictions")), ("outB", when(shot, "recomm")), ("outC", when(shot, "decisions"))]
    at = (0, 2.36, -0.1)
    s.put("machine:", size=pop(0.12), move=[(0, at)])
    s.sfx("jump", 0.12, 0.25)
    s.put("ideas:goal", size=pop(tg - 0.35, gone=tg + 0.95), move=[(0, (0, 3.06, -0.05)), (tg + 0.4, (0, 3.06, -0.05)), (tg + 1.0, (0, 2.62, -0.1))])
    s.sfx("coin", tg, 0.35)
    for i, (n, t) in enumerate(outs):
        y = 1.74 - 0.35 * i
        s.put(f"ideas:{n}", size=pop(t - 0.1), move=[(0, (0, 2.3, 0)), (t - 0.1, (0, 2.3, 0)), (t + 0.3, (0.12, y, 0.25))])
        s.chime(["C5", "E5", "G5"][i], t, 0.3)
    s.put("machine:", move=[(t, (0.012 * (-1) ** k, 0, 0)) for k, t in enumerate(np.arange(tg + 0.9, outs[0][1], 0.06))] or [(0, (0, 0, 0))])
    b.arm("R", t0 - 0.2, 130, 0, hold=1.2)
    b.arm("R", outs[0][1], 110, 20, hold=2.0)
    b.looks += [(0.2, 0), (0.5, 14), (tg, 14), (tg + 0.3, -8), (outs[0][1], 10)]
    b.nod(tg)
    s.cam(0, (0.35, 1.9, 6.6), (0, 1.75, 0), 40)
    s.cam(s.seconds, (-0.2, 1.85, 5.9), (0, 1.72, 0), 40)
    return s


def hide(s, *keep):
    """Ideas and small things not used in this shot wait far below the floor."""
    for n in ["goal", "outA", "outB", "outC", "year", "name", "ruleA", "ruleB", "place", "slot", "optA", "optB", "optC", "claim", "wrong", *[f"word{i}" for i in range(5)]]:
        if n not in keep:
            s.put("ideas:" + n, move=[(0, (0, -30, 0))])


def year(shot):
    s, b = on_stage(shot)
    s.model("ideas")
    hide(s, "year", "place", "name")
    t, p = when(shot, "1955"), when(shot, "Dartmouth") - 0.5
    s.put("ideas:year", axis=[0, 1, 0], turn=[[0, -28], [t + 0.2, -28], [s.seconds, 16]],
          move=[(0, (0, 7, 0)), (t - 0.15, (0, 7, 0)), (t + 0.18, (0, 2.10, 0)), (t + 0.32, (0, 2.32, 0)), (t + 0.46, (0, 2.10, 0))])
    s.put("ideas:name", size=pop(0.35, gone=t - 0.02), move=[(0, (0.1, 2.15, 0))])
    s.chime("C5 G5", 0.35, 0.25)
    s.sfx("boom", t + 0.1, 0.5, pitch=1.3)
    s.put("ideas:place", size=pop(p), move=[(0, (0.1, 1.42, 0.25))])
    s.chime("G4 C5 E5", p, 0.25)
    b.arm("R", 0.5, 60, 50, hold=0.9)
    b.hop(t + 0.15, 0.16)
    b.looks += [(t, 0), (t + 0.25, 16)]
    b.arm("R", t + 0.3, 130, 0, hold=1.6)
    s.cam(0, (-0.2, 1.7, 5.4), (-0.05, 1.55, 0), 40)
    s.cam(t - 0.1, (-0.15, 1.72, 5.5), (-0.03, 1.58, 0), 40)
    s.cam(s.seconds, (0.3, 1.8, 5.7), (0, 1.66, 0), 40)
    return s


def wow(shot):
    s = in_room(shot)
    m = s.actor("mia", (-0.10, 0.03, 0.55), 6, seed=9)
    m.brow = 0.035
    m.hop(0.25, 0.06)
    for side in "LR":
        m.arm(side, 0.15, 75, 70, hold=1.2, ease=0.2)
    m.nod(1.5)
    s.cam(0, (0.05, 1.24, 3.9), (-0.05, 1.02, 0), 36)
    s.cam(0.5, (0.02, 1.20, 3.1), (-0.07, 1.03, 0), 36)
    s.cam(s.seconds, (0.0, 1.19, 2.95), (-0.08, 1.03, 0), 36)
    s.sfx("jump", 0.2, 0.25)
    return s


def learn(shot):
    """Balls should go left and cubes right. The first ones go wrong; later ones do not."""
    s, b = on_stage(shot)
    s.model("machine")
    s.model("bits")
    s.model("ideas")
    hide(s, "ruleA", "ruleB")
    s.put("bits:bar", move=[(0, (0, -30, 0))])
    my = 2.50
    s.put("machine:", size=pop(0.1), move=[(0, (0, my, -0.1))])
    first, bad, good = when(shot, "Machine learning"), when(shot, "At first"), when(shot, "With practice")
    for k, n in enumerate(("ruleA", "ruleB")):
        t = when(shot, "rules") - 0.3 + 0.3 * k
        s.put(f"ideas:{n}", size=pop(t, gone=first - 0.25), move=[(0, (0, 1.80 - 0.38 * k, 0.1))])
        s.chime(["C5", "E5"][k], t, 0.2)
    for side, x in (("L", -0.62), ("R", 0.62)):
        s.put(f"bits:tray{side}", size=pop(first - 0.1), move=[(0, (x, 1.20, 0.1))])
    times = [first + 0.1, first + 1.0, bad - 0.1, bad + 0.45, good - 0.25] + [good + 0.25 + 0.38 * k for k in range(5)]
    count = {-1: 0, 1: 0}
    for i, t in enumerate(times):
        want = 1 if i % 2 else -1
        wrong = i in (1, 2, 3)
        side = -want if wrong else want
        n = 3 if wrong else count[side]
        count[side] += not wrong
        end = (side * 0.62 + 0.27 * (n % 3 - 1), 1.355 + 0.245 * (n // 3), 0.1)
        s.put(f"bits:item{i}", size=keys([(0, 1), (t + 1.45, 1), (t + 1.6, 0)]) if wrong else [[0, 1]],
              move=[(0, (0, 8, -0.1)), (t, (0, 4.6, -0.1)), (t + 0.38, (0, my + 0.1, -0.1)), (t + 0.66, (0, my - 0.14, -0.1)), (t + 0.80, (side * 0.72, my - 0.14, -0.1)),
                    (t + 1.08, (end[0], end[1], end[2]))], ease="linear")
        s.sfx("step", t + 0.38, 0.35, pitch=1.5)
        if wrong:
            s.sfx("hit", t + 1.05, 0.25, pitch=0.7)
        else:
            s.chime("E5" if side < 0 else "G5", t + 1.05, 0.2)
    b.arm("R", 0.5, 120, 0, hold=1.5)
    b.looks += [(0.3, 0), (0.6, 14)]
    b.arm("L", bad, 60, 70, hold=0.8)
    b.nod(bad + 0.2, 14)
    b.hop(good + 1.0)
    b.hop(good + 1.4)
    b.happy.append((good + 0.9, s.seconds))
    s.cam(0, (-0.3, 1.9, 6.4), (0, 1.62, 0), 40)
    s.cam(s.seconds, (0.35, 1.75, 5.9), (0, 1.55, 0), 40)
    return s


def net(shot):
    s, b = on_stage(shot)
    s.model("net")
    T, train = s.seconds, when(shot, "Training")
    y = 1.98
    place = dict(size=[[0, 0.90]], axis=[0, 1, 0], turn=[[0, -24], [round(T, 3), 22]], move=[(0, (0, y, -0.1))], ease="linear")
    rnd = random.Random(3)
    # layers pop in, top to bottom
    for a, (n, *_ ) in enumerate(LAYERS):
        t = 0.3 + 0.35 * a
        for i in range(n):
            x, _, z = node_at(a, i)
            s.put(f"net:node{a}_{i}", hinge=[x, z, 0], size=pop(t + 0.04 * i))
        s.chime(["C5", "E5", "G5", "C6"][a], t, 0.22)
    # waves of signal: nodes light up and pulses run down the connections
    waves = list(np.arange(1.9, T - 1.0, 1.15))
    hot = {(a, i): [(0, 0)] for a, (n, *_) in enumerate(LAYERS) for i in range(n)}
    paths = [[] for _ in range(18)]
    for w, t in enumerate(waves):
        lit = rnd.sample(range(3), 2)
        for a in range(4):
            ta = t + 0.27 * a
            for i in lit:
                hot[a, i] += [(ta, 1), (ta + 0.30, 0)]
            if a == 3:
                break
            n = LAYERS[a + 1][0]
            nxt = rnd.sample(range(n), 3) if a < 2 else [w % 2 if t < train + 1.5 else 1]
            hops = [(i, j) for i in lit for j in nxt][:6]
            for k, (i, j) in enumerate(hops):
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
    # the weights: each connection swaps between two strengths while it trains, then settles
    for a in range(3):
        for i in range(LAYERS[a][0]):
            for j in range(LAYERS[a + 1][0]):
                show = 0.55 + 0.35 * a + rnd.random() * 0.3
                k, now = [(0, 2), (show, 0)], 0
                for t in sorted(rnd.uniform(train + 0.2, T - 1.4) for _ in range(3)):
                    now = 1 - now
                    k.append((t, now))
                hinge = r3(((node_at(a, i)[0] + node_at(a + 1, j)[0]) / 2, (node_at(a, i)[2] + node_at(a + 1, j)[2]) / 2, 0))
                for w in range(2):
                    s.put(f"net:edge{w}_{a}_{i}_{j}", hinge=hinge, size=step([(t, 1 if x == w else 0) for t, x in k], 0.05), ease="linear")
    s.put("net:", **place)
    for t in np.arange(train + 0.3, T - 1.4, 0.45):
        s.sfx("beep", t, 0.10, pitch=1.5)
    s.chime("C5 E5 G5 C6", T - 1.1, 0.25)
    b.arm("R", 0.4, 120, 0, hold=1.6)
    b.looks += [(0.3, 0), (0.6, 14)]
    b.arm("R", train, 90, 40, hold=2.0)
    b.hop(T - 1.0)
    b.happy.append((T - 1.1, T))
    s.cam(0, (0.3, 2.0, 6.0), (0, 1.72, 0), 40)
    s.cam(T, (-0.15, 1.85, 5.5), (0, 1.66, 0), 40)
    return s


def token(shot):
    s, b = on_stage(shot)
    s.model("ideas")
    s.model("bits")
    hide(s, "slot", "optA", "optB", "optC", *[f"word{i}" for i in range(5)])
    s.put("bits:item", move=[(0, (0, -30, 0))])
    spots = [(-0.70, 3.05), (0.0, 3.05), (0.70, 3.05), (-0.70, 2.64), (-0.05, 2.64)]
    for i, (x, y) in enumerate(spots):
        t = 0.25 + 0.24 * i
        s.put(f"ideas:word{i}", size=pop(t), move=[(0, (x, y, 0))])
        s.sfx("step", t, 0.3, pitch=1.7)
    slot = (0.66, 2.64, 0)
    s.put("ideas:slot", size=pop(1.6), move=[(0, slot)])
    opt, pick = when(shot, "predict") + 0.1, s.seconds - 1.75
    for r, (n, c) in enumerate((("A", 7), ("B", 2), ("C", 1))):
        y = 2.06 - 0.38 * r
        move = [(0, (-0.55, y, 0.1))]
        if n == "A":
            move += [(pick, (-0.55, y, 0.1)), (pick + 0.25, (0.2, 2.35, 0.7)), (pick + 0.5, (0.66, 2.64, 0.06))]
        s.put(f"ideas:opt{n}", size=pop(opt + 0.18 * r), move=move)
        for i in range(c):
            t = opt + 0.5 + 0.18 * r + 0.07 * i
            s.put(f"bits:bar{n}{i}", size=pop(t), move=[(0, (-0.06 + 0.135 * i, y, 0.1))])
    s.sfx("coin", pick + 0.45, 0.4)
    b.arm("R", opt, 115, 0, hold=2.2)
    b.looks += [(0.3, 0), (0.6, 14)]
    b.hop(pick + 0.5)
    b.happy.append((pick + 0.45, s.seconds))
    s.cam(0, (0.3, 2.0, 6.1), (0, 1.85, 0), 40)
    s.cam(s.seconds, (-0.1, 1.9, 5.7), (0, 1.76, 0), 40)
    return s


def ask(shot):
    s = in_room(shot)
    m = s.actor("mia", (-0.10, 0.03, 0.55), 14, seed=12)
    m.brow = 0.02
    m.tilts += [(0.1, 0), (0.5, -11)]
    m.arm("R", 0.15, 25, 110, hold=1.2)
    s.cam(0, (0.1, 1.18, 3.2), (-0.05, 1.02, 0), 36)
    s.cam(s.seconds, (0.08, 1.18, 3.0), (-0.05, 1.03, 0), 36)
    return s


def wrong(shot):
    s, b = on_stage(shot)
    s.model("ideas")
    hide(s, "claim", "wrong")
    t, x = when(shot, "It can"), when(shot, "wrong") - 0.05
    s.put("ideas:claim", size=pop(t, 0.95), move=[(0, (0, 2.25, 0))])
    s.chime("C5 E5 G5", t, 0.3)
    s.put("ideas:wrong", size=keys([(0, 0), (x, 0), (x + 0.02, 1.8), (x + 0.16, 0.62)]), move=[(0, (0.60, 1.93, 0.14))])
    s.put("ideas:claim", hinge=[0, 2.25, 0], axis=[0, 0, 1], turn=[[0, 0], [round(x + 0.12, 3), 0], [round(x + 0.24, 3), -7], [round(x + 0.45, 3), -4]])
    s.sfx("boom", x + 0.1, 0.45, pitch=1.6)
    b.looks += [(0.05, 0), (0.18, 18), (0.36, -18), (0.54, 14), (0.72, 0)]
    b.arm("L", x, 60, 80, hold=1.2)
    b.arm("R", t, 120, 0, hold=1.4)
    b.nod(x + 0.5, 12)
    s.cam(0, (-0.3, 1.5, 4.9), (-0.2, 1.35, 0), 40)
    s.cam(t, (-0.1, 1.7, 5.5), (-0.03, 1.55, 0), 40)
    s.cam(s.seconds, (0.15, 1.75, 5.5), (0, 1.58, 0), 40)
    return s


def end(shot):
    s = in_room(shot)
    m = s.actor("mia", (-0.48, 0.03, 0.35), 16, seed=21)
    b = s.actor("bit", (0.60, 0.625, 0.05), -20, 0.95, seed=22)
    t = shot["lines"][1][3]
    m.arm("R", 0.3, 20, 90, hold=1.6)
    m.arm("L", when(shot, "and I"), 15, 100, hold=1.1)
    m.nod(when(shot, "check"))
    b.nod(1.2)
    b.nod(2.6)
    for k in (0, 0.35, 1.9, 2.25):
        b.hop(t + k)
    b.arm("L", t, 140, 0, hold=1.8)
    b.arm("R", t, 140, 0, hold=1.8)
    b.happy.append((t, s.seconds))
    m.happy.append((t + 0.4, s.seconds))
    m.arm("R", t + 1.2, 135, 10, hold=2.0)
    s.cam(0, (0.02, 1.15, 4.75), (0.02, 1.00, 0), 40)
    s.cam(s.seconds, (0.02, 1.25, 5.3), (0.02, 1.12, 0), 40)
    s.chime("C5 E5 G5 C6:2", t + 0.2, 0.3)
    return s


def write(shot, **extra):
    path = os.path.join(WORK, shot["name"] + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"size": list(SIZE), "fps": FPS, "samples": 4, **extra, "shots": [globals()[shot["name"]](shot).json()]}, f)
    return path


def main():
    what, rest = sys.argv[1], sys.argv[2:]
    if what == "voices":
        return voices()
    shots = timeline()
    if what == "still":
        shot = next(s for s in shots if s["name"] == rest[0])
        return subprocess.run([FILM, write(shot), rest[2], "--at", rest[1], "--size", "360x640"], check=True)
    if what == "render":
        draft = ["--size", "270x480", "--samples", "4", "--fps", "6"] if "--draft" in rest else ["--size", "504x896", "--samples", "3", "--simple"] if "--fast" in rest else []
        only = rest[rest.index("--only") + 1].split(",") if "--only" in rest else [s["name"] for s in shots]
        for s in shots:
            if s["name"] in only:
                subprocess.run([FILM, write(s), os.path.join(WORK, "shot_" + s["name"]), *draft], check=True)
    if what == "finish":
        import finish
        finish.finish(shots, WORK, (1080, 1920), FPS, PANEL, OUT)


if __name__ == "__main__":
    main()
