#!/usr/bin/env python3
"""Spot checks for the car scenes: reports parts that touch nothing (floating) and parts that stick out of the car's footprint."""
import re, subprocess, sys, os
here = os.path.dirname(os.path.abspath(__file__)); sculta = f"{here}/../../target/release/sculta"
def parts(path):
    out = subprocess.run([sculta, "eval", "--scene", "--no-strict", path], capture_output=True, text=True).stdout
    res = {}
    for m in re.finditer(r"^- (\S+): .*?bbox=\[([-\d.e,]+)\]\.\.\[([-\d.e,]+)\]", out, re.M):
        lo = [float(x) for x in m.group(2).split(",")]; hi = [float(x) for x in m.group(3).split(",")]
        res[m.group(1)] = (lo, hi)
    return res
def touch(a, b, eps=0.02):
    return all(a[0][i] <= b[1][i] + eps and b[0][i] <= a[1][i] + eps for i in range(3))
bad = 0
for car in sys.argv[1:] or ["sedan", "classic", "supercar"]:
    p = parts(f"{here}/{car}.sculta"); names = list(p)
    print(f"== {car}: {len(p)} parts")
    for n in names:
        others = [m for m in names if m != n]
        if not any(touch(p[n], p[m]) for m in others):
            print(f"   FLOATING: {n} bbox={p[n]}"); bad += 1
    lo = [min(v[0][i] for v in p.values()) for i in range(3)]; hi = [max(v[1][i] for v in p.values()) for i in range(3)]
    if lo[2] < -0.001: print(f"   BELOW GROUND: lowest z {lo[2]:.3f}"); bad += 1
    print("   overall size:", [round(hi[i] - lo[i], 2) for i in range(3)], "lowest z:", round(lo[2], 3))
print("FLOATING PARTS:", bad); sys.exit(1 if bad else 0)
