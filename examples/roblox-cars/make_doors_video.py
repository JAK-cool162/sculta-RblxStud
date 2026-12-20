#!/usr/bin/env python3
"""Render doors.mp4: each car's doors opening and closing on the hinges rig.py computes.

Usage: python3 make_doors_video.py [out.mp4]   (needs numpy, Pillow, ffmpeg and a built sculta CLI)
The doors turn about exactly the hinge points and axes that rig.py writes into the rigs, with the same
cubic in-out easing as the DoorsOpen / DoorsClose animations, while the camera slowly orbits.
"""
import os, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools', 'roblox'))
import rbxcommon as rc, rig, preview  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
E = HERE + '/'
OUT = tempfile.mkdtemp()
S = os.environ.get('SCULTA', os.path.join(HERE, '..', '..', 'target', 'release', 'sculta'))
DST = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'doors.mp4')
FPS = 24


def load_font(size, bold=False):
    name = 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'
    try:
        return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/' + name, size)
    except OSError:
        return ImageFont.load_default()


font = load_font(30, True)
small = load_font(20)

def ease(x):  # cubic in-out, like the rig's CubicV2 InOut keyframes
    x = min(max(x, 0.0), 1.0)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2

def door_angle(t, open_deg):  # seconds -> degrees: hold, open, hold, close, hold
    if t < 0.6: return 0.0
    if t < 2.2: return open_deg * ease((t - 0.6) / 1.6)
    if t < 3.6: return open_deg
    if t < 5.2: return open_deg * (1 - ease((t - 3.6) / 1.6))
    return 0.0

frame = 0
for car, style, title in [('sedan', 'swing', 'Sedan: four swing doors'),
                          ('classic', 'swing', 'Classic: four swing doors'),
                          ('supercar', 'scissor', 'Supercar: scissor doors')]:
    (root,) = rc.read_rbxmx_tree(E + car + '.secp.rbxmx')
    meshes = [E + car + '.secp_meshes.glb']
    _, info = rig.build(root, 'drive', meshes, door_style=style)
    doors, open_deg = info['doors'], info['open_deg']
    mlist, pieces = [], []  # (door corner or None, tris, mat index)
    def addmat(color, alpha):
        for i, m in enumerate(mlist):
            if m.color == color and abs(m.alpha - alpha) < 1e-6: return i
        mlist.append(rc.Mat(f'm{len(mlist)}', color, alpha)); return len(mlist) - 1
    for cls, name, pos, R, size, shape, color, tr, mt in preview.read_rbxmx(E + car + '.secp.rbxmx'):
        inst = rc.Inst(cls, name, props=[("cframe", "CFrame", (pos, R)), ("Vector3", "size", size), ("token", "shape", shape)])
        pieces.append((rig.door_corner(name), rc.part_triangles(inst), addmat(color, 1 - tr)))
    mp, mm = rc.load_glb(meshes[0])
    for p in mp:
        for m in np.unique(p.mat_ids):
            sel = p.mat_ids == m
            pieces.append((rig.door_corner(p.name), p.tris[sel], addmat(mm[m].color, mm[m].alpha)))
    n = int(5.8 * FPS)
    for k in range(n):
        t = k / FPS
        ang = door_angle(t, open_deg)
        T, M = [], []
        for d, tris, mi in pieces:
            if d in doors and ang > 0:
                dd = doors[d]
                tris = rig.rotate_about(tris.reshape(-1, 3), dd['hinge'], dd['axis'], np.radians(ang)).reshape(-1, 3, 3)
            T.append(tris); M.append(np.full(len(tris), mi))
        # slow orbit about the vertical (Y in glTF), done here so the fixed frame below does not turn with it
        spin = np.radians(150 + 40 * (k / n))
        c, sn = np.cos(spin), np.sin(spin)
        Ry = np.array([[c, 0, sn], [0, 1, 0], [-sn, 0, c]])
        allT = np.concatenate(T) * rc.STUD_M  # studs -> metres for the .glb
        centre = np.array([0.0, 0.7, 0.0])
        allT = (allT - centre) @ Ry.T + centre
        # eight tiny specks at fixed corners: the renderer fits its camera to the whole scene, so this keeps the
        # framing identical in every frame instead of zooming as the doors swing out
        speck = rc._SHAPES["Block"] * 0.002
        corners = [speck + [x, y, z] for x in (-2.75, 2.75) for y in (0.0, 2.25) for z in (-2.75, 2.75)]
        bg = addmat((0.5, 0.5, 0.5), 0.0)  # fully transparent: invisible, but still framed
        tris = np.concatenate([allT] + corners)
        mats = np.concatenate([np.concatenate(M), np.full(12 * 8, bg)])
        glb = f'{OUT}/f.glb'
        rc.write_glb(glb, [('car', np.zeros(3), tris / rc.STUD_M, mats)], mlist)
        png = f'{OUT}/raw.png'
        subprocess.run([S, 'eval', '--no-strict', '--allow-import-dir', OUT, '--render', png, '--view', 'iso', '--size', '1100', '-'],
                       input='car = load("f.glb")\n', text=True, capture_output=True, check=True, cwd=OUT)
        im = Image.open(png).convert('RGB').crop((60, 250, 1040, 801)).resize((960, 540), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 960, 34), fill=(255, 255, 255))  # hide the renderer's ISO label
        d.text((24, 14), title, fill=(30, 30, 30), font=font)
        d.text((24, 52), f'door angle {ang:4.0f}\u00b0', fill=(90, 90, 90), font=small)
        im.save(f'{OUT}/frame_{frame:05d}.png')
        frame += 1
    print(car, 'frames', n, 'open', open_deg, flush=True)

subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', f'{OUT}/frame_%05d.png',
                '-c:v', 'libx264', '-preset', 'slow', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', DST],
               check=True)
print('wrote', DST)
