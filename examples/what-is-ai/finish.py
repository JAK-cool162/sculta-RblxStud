"""Captions, title panels and the sound mix over the ray-traced frames."""
import glob
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = os.environ.get("FONTS", "/usr/share/fonts/opentype/inter")
ORANGE, WHITE = (255, 190, 60), (255, 255, 255)
KEY = {"ai", "magic", "brain", "goal", "predictions", "recommendations", "decisions", "1955", "dartmouth", "patterns", "examples", "mistakes", "better",
       "neural", "network", "layers", "connections", "training", "errors", "predict", "next", "text", "right", "confident", "wrong", "hallucination", "check"}
TITLE = ("A ONE-MINUTE GUIDE", "WHAT IS AI?", 0.125)  # small line, big line, size of the big line
CAPTION = dict(y=0.655, upper=False, red=set(), green=set())  # height on screen, capitals, words in other colours
CRF = 18  # picture quality: higher is a smaller file
EXTRA = None  # another film's own overlays: (shot, W, H) -> [(from, to, picture)]
SOURCES = ["Sources", "NIST glossary: artificial intelligence", "Dartmouth / Stanford: 1955 proposal, 1956 workshop", "MIT News: Explained: Neural networks", "OpenAI: Why language models hallucinate"]


def font(size, weight="ExtraBold"):
    return ImageFont.truetype(os.path.join(FONTS, f"InterDisplay-{weight}.otf"), size)


def chunks(text):
    """Groups of up to 3 short words, broken at punctuation."""
    out, now = [], []
    for w in text.split():
        now.append(w)
        if w[-1] in ".,?!:" or len(now) == 3 or len(" ".join(now)) > 15:
            out.append(now)
            now = []
    return out + ([now] if now else [])


def pill(size, box, radius, colour):
    im = Image.new("RGBA", size)
    ImageDraw.Draw(im).rounded_rectangle(box, radius, fill=colour)
    return im


def caption(words, W, H):
    if CAPTION["upper"]:
        words = [w.upper() for w in words]
    f = font(round(W * 0.078), "Black" if CAPTION["upper"] else "ExtraBold")
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    gap, widths = d.textlength(" ", f), [d.textlength(w, f) for w in words]
    total = sum(widths) + gap * (len(words) - 1)
    if total > W * 0.92:
        f = font(round(W * 0.078 * W * 0.92 / total), "Black" if CAPTION["upper"] else "ExtraBold")
        gap, widths = d.textlength(" ", f), [d.textlength(w, f) for w in words]
        total = sum(widths) + gap * (len(words) - 1)
    shade, im = Image.new("RGBA", (W, H)), Image.new("RGBA", (W, H))
    x, y = (W - total) / 2, H * CAPTION["y"]
    for w, n in zip(words, widths):
        bare = w.strip(".,?!:'").lower()
        ink = (255, 84, 74) if bare in CAPTION["red"] else (92, 240, 140) if bare in CAPTION["green"] else ORANGE if bare in KEY else WHITE
        ImageDraw.Draw(shade).text((x, y + 4), w, font=f, fill=(0, 0, 0, 230), stroke_width=10, stroke_fill=(0, 0, 0, 230))
        ImageDraw.Draw(im).text((x, y), w, font=f, fill=ink, stroke_width=7 if CAPTION["upper"] else 4, stroke_fill=(18, 14, 40))
        x += n + gap
    shade = shade.filter(ImageFilter.GaussianBlur(9))
    shade.alpha_composite(im)
    return shade


def panel(head, sub, W, H):
    im = pill((W, H), (W * 0.08, H * 0.045, W * 0.92, H * 0.128), 26, (14, 12, 36, 205))
    d = ImageDraw.Draw(im)
    d.text((W / 2, H * 0.071), head, font=font(round(W * 0.030)), fill=ORANGE, anchor="mm")
    d.text((W / 2, H * 0.103), sub, font=font(round(W * 0.046), "Bold"), fill=WHITE, anchor="mm")
    return im


def hook_title(W, H):
    half = max(W * 0.18, font(round(W * 0.027)).getlength(TITLE[0]) / 2 + W * 0.04)
    im = pill((W, H), (W / 2 - half, H * 0.052, W / 2 + half, H * 0.087), 24, (14, 12, 36, 205))
    d = ImageDraw.Draw(im)
    d.text((W / 2, H * 0.0695), TITLE[0], font=font(round(W * 0.027)), fill=ORANGE, anchor="mm")
    for i, line in enumerate(TITLE[1].split("\n")):
        d.text((W / 2, H * (0.138 + 0.056 * i)), line, font=font(round(W * TITLE[2]), "Black"), fill=WHITE, anchor="mm", stroke_width=6, stroke_fill=(18, 14, 40))
    return im


def sources(W, H):
    im = pill((W, H), (W * 0.07, H * 0.045, W * 0.93, H * 0.190), 26, (14, 12, 36, 215))
    d = ImageDraw.Draw(im)
    for i, s in enumerate(SOURCES):
        d.text((W / 2, H * (0.066 + 0.0265 * i)), s, font=font(round(W * (0.034 if i else 0.036)), "Medium" if i else "ExtraBold"), fill=WHITE if i else ORANGE, anchor="mm")
    return im


def faded(im, k):
    if k >= 1:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda a: int(a * max(k, 0))))
    return im


def overlays(shot, panels, W, H):
    """(from, to, picture), times inside the shot."""
    out, T = [], shot["seconds"]
    if shot["name"] == "hook":
        out.append((0.0, T, hook_title(W, H)))
    if shot["name"] in panels:
        out.append((0.15, T, panel(*panels[shot["name"]], W, H)))
    if shot["name"] == "token":
        im = Image.new("RGBA", (W, H))
        ImageDraw.Draw(im).text((W * 0.72, H * 0.612), "made-up example scores", font=font(round(W * 0.030), "Medium"), fill=(255, 255, 255, 235), anchor="mm")
        out.append((2.2, T, im))
    if EXTRA:
        out += EXTRA(shot, W, H)
    if shot["name"] == "end":
        out.append((T - 3.9, T, sources(W, H)))
    for _, _, text, at, length, _ in shot["lines"]:
        # speaking time shared by letters, with a little extra where the voice pauses
        weigh = [sum(len(w) for w in c) + 1 + (4 if c[-1][-1] in ".?!:" else 2 if c[-1][-1] == "," else 0) for c in chunks(text)]
        t = at
        for c, w in zip(chunks(text), weigh):
            n = length * w / sum(weigh)
            out.append((t, t + n, caption(c, W, H)))
            t += n
    return out


def read(path):
    with wave.open(path) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        return a.reshape(-1, w.getnchannels()), w.getframerate()


def music(n, rate):
    """Soft plucked chords at 100 beats a minute, made here so it is free to use."""
    out, beat = np.zeros(n + rate * 2, np.float32), 60 / 100
    chords = [(57, 60, 64, 67), (53, 57, 60, 64), (48, 55, 60, 64), (55, 59, 62, 67)]
    for k in range(int(n / rate / (beat / 2)) + 1):
        c = chords[(k // 8) % 4]
        for note, vol, length in [(c[[0, 2, 1, 3, 2, 1, 3, 2][k % 8]] + 12, 0.10, 0.9)] + ([(c[0] - 12, 0.20, 1.3)] if k % 4 == 0 else []):
            t = np.arange(int(length * rate)) / rate
            f = 440 * 2 ** ((note - 69) / 12)
            s = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) * np.exp(-6 * t)) * np.exp(-4 * t) * np.minimum(t * 200, 1)
            i = int(k * beat / 2 * rate)
            m = min(len(s), len(out) - i)
            out[i:i + m] += vol * s[:m]
    return out[:n]


def finish(shots, work, size, fps, panels, out):
    W, H = size
    mix = []
    for s in shots:
        a, rate = read(os.path.join(work, "shot_" + s["name"], "sound.wav"))
        n = round(s["seconds"] * rate)
        mix.append(np.pad(a, ((0, max(0, n - len(a))), (0, 0)))[:n])
    a = np.concatenate(mix)
    fade = np.minimum(1, np.arange(len(a))[::-1] / (1.5 * rate))
    a = a + (music(len(a), rate) * 0.55 * fade)[:, None]
    a = (np.clip(a / np.abs(a).max() * 0.95, -1, 1) * 32767).astype(np.int16)
    sound = os.path.join(work, "mix.wav")
    with wave.open(sound, "wb") as w:
        w.setnchannels(a.shape[1]), w.setsampwidth(2), w.setframerate(rate)
        w.writeframes(a.tobytes())
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", sound,
                            "-c:v", "libx264", "-preset", "medium", "-crf", str(CRF), "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-15:TP=-1.5", "-ar", "48000",
                            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", out], stdin=subprocess.PIPE)
    for s in shots:
        frames = sorted(glob.glob(os.path.join(work, "shot_" + s["name"], "*.png")))
        layers, total = overlays(s, panels, W, H), round(s["seconds"] * fps)
        for f in range(total):
            t = f / fps
            im = Image.open(frames[min(len(frames) - 1, f * len(frames) // total)]).convert("RGB")
            im = (im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS)).convert("RGBA")
            for a0, a1, o in layers:
                if a0 <= t < a1:
                    im.alpha_composite(faded(o, (t - a0) / 0.10 + 0.4))
            enc.stdin.write(im.convert("RGB").tobytes())
    enc.stdin.close()
    if enc.wait():
        raise SystemExit("ffmpeg failed")
