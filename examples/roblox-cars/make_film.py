#!/usr/bin/env python3
"""Make the textured, ray-traced car film (film.mp4).

Usage: python3 make_film.py [out.mp4] [--draft] [--sound-only] [--shots-only]

Writes film.json (what moves, the cameras, the lamps) from the cars themselves: wheels turn as far as the road
they cover, and doors swing on the hinges rig.py finds, the same ones the Roblox rigs use. Then sculta-film renders
it. Needs numpy, ffmpeg, the <car>.textured.glb files (build.sh) and: cargo build --release -p sculta-film
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "roblox"))
import rbxcommon as rc  # noqa: E402
import rig  # noqa: E402

FILM = os.environ.get("SCULTA_FILM", os.path.join(ROOT, "target", "release", "sculta-film"))


def r(v):
    return [round(float(x), 4) for x in v]


def car(name):
    return {"file": f"{name}.textured.glb", "name": name}


def drive(name, speed, seconds, start=0.0):
    """Tracks that roll a car forward (-Z) at `speed` metres a second, wheels turning to match."""
    parts, _ = rc.load_glb(os.path.join(HERE, f"{name}.textured.glb"), 1.0)
    tracks = []
    for p in parts:
        if p.name.startswith("wheel_"):
            lo, hi = p.tris.reshape(-1, 3).min(0), p.tris.reshape(-1, 3).max(0)
            turn = -np.degrees(speed * seconds / ((hi[1] - lo[1]) / 2))
            tracks.append({"node": f"{name}:{p.name}", "hinge": r((lo + hi) / 2), "axis": [1, 0, 0],
                           "turn": [[0, 0], [seconds, round(float(turn), 2)]], "ease": "linear"})
    tracks.append({"node": f"{name}:", "ease": "linear",
                   "move": [[0, [0, 0, start]], [seconds, [0, 0, round(start - speed * seconds, 3)]]]})
    return tracks


def doors(name, style, times):
    """Tracks that open the doors from times[0] to times[1] (and close them from times[2] to times[3])."""
    glb = os.path.join(HERE, f"{name}.textured.glb")
    _, info = rig.build(rc.model(name), "drive", [glb], door_style=style)
    angle = info["open_deg"]
    keys = [[t, a] for t, a in zip(times, (0, angle, angle, 0))]
    return [{"node": f"{name}:door_{c}", "hinge": r(d["hinge"] * rc.STUD_M), "axis": r(d["axis"]), "turn": keys}
            for c, d in info["doors"].items()]


def headlights(name):
    parts, _ = rc.load_glb(os.path.join(HERE, f"{name}.textured.glb"), 1.0)
    lamp = next(p for p in parts if p.name == "headlights").tris.reshape(-1, 3)
    y, front = lamp[:, 1].mean(), lamp[:, 2].min()
    x = np.abs(lamp[:, 0]).mean()
    return [{"node": f"{name}:", "at": r([s * x, y, front - 0.06]), "dir": [0, -0.07, -1], "cone": 30, "power": 90,
             "colour": [1.0, 0.93, 0.80]} for s in (-1, 1)]


def film():
    return {"size": [1280, 720], "fps": 24, "samples": 10, "shots": [
        # day: the sedan on the road, camera drifting from its front to its side
        {"models": [car("sedan")], "seconds": 4, "light": "day", "ground": "road", "follow": "sedan:",
         "tracks": drive("sedan", 13, 4.2),
         "camera": [{"t": 0, "pos": [-3.4, 1.0, -5.4], "look": [0, 0.6, -0.4], "fov": 36},
                    {"t": 4, "pos": [-5.6, 1.25, 0.6], "look": [0, 0.65, 0.1], "fov": 38}],
         "sounds": [{"play": "engine", "volume": 0.8, "pitch": 1.5, "fade": [0.3, 0.3]},
                    {"play": "wind", "volume": 0.5, "pitch": 1.6}]},
        # sunset: the classic, parked, opens its doors and we look inside
        {"models": [car("classic")], "seconds": 4.5, "light": "sunset", "ground": "road",
         "tracks": doors("classic", "swing", [0.4, 1.9]),
         "camera": [{"t": 0, "pos": [5.4, 1.5, -4.6], "look": [0, 0.6, 0], "fov": 38},
                    {"t": 4.5, "pos": [4.7, 1.45, 2.3], "look": [0.1, 0.62, 0.0], "fov": 38}],
         "sounds": [{"play": "door", "at": 0.4, "volume": 0.8}, {"play": "wind", "volume": 0.35, "pitch": 0.8}]},
        # studio: the supercar's scissor doors
        {"models": [car("supercar")], "seconds": 4.5, "light": "studio", "ground": "studio",
         "tracks": doors("supercar", "scissor", [0.5, 2.0, 3.0, 4.3]),
         "camera": [{"t": 0, "pos": [-3.4, 1.15, -5.6], "look": [0, 0.75, 0], "fov": 42},
                    {"t": 4.5, "pos": [-5.9, 1.5, -2.2], "look": [0, 0.8, 0], "fov": 42}],
         "sounds": [{"play": "door", "at": 0.5, "volume": 0.6, "pitch": 1.2},
                    {"play": "door", "at": 4.15, "volume": 1.0, "pitch": 0.9}]},
        # night: headlights sweep the road as the classic drives past
        {"models": [car("classic")], "seconds": 4, "light": "night", "ground": "road",
         "tracks": drive("classic", 5.5, 4.2, start=8), "lamps": headlights("classic"),
         "camera": [{"t": 0, "pos": [3.2, 0.9, -8.0], "look": [0.2, 0.6, 6], "fov": 36},
                    {"t": 4, "pos": [3.9, 1.1, -18.6], "look": [0, 0.6, -14.2], "fov": 46}],
         "sounds": [{"play": "engine", "volume": 0.9, "fade": [2.5, 0.8]}, {"play": "wind", "volume": 0.2}]},
    ]}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", nargs="?", default=os.path.join(HERE, "film.mp4"))
    ap.add_argument("--draft", action="store_true", help="small and grainy, for checking movement")
    ap.add_argument("--sound-only", action="store_true", help="keep the picture of a finished film, redo its sound")
    ap.add_argument("--shots-only", action="store_true", help="write film.json and stop")
    a = ap.parse_args()
    shots = os.path.join(HERE, "film.json")
    with open(shots, "w", encoding="utf-8") as f:
        json.dump(film(), f, indent=1)
        f.write("\n")
    if a.shots_only:
        return
    draft = ["--size", "480x270", "--samples", "4", "--fps", "8"] if a.draft else []
    sound = ["--sound-only"] if a.sound_only else []
    subprocess.run([FILM, shots, os.path.abspath(a.out), *draft, *sound], check=True)


if __name__ == "__main__":
    main()
