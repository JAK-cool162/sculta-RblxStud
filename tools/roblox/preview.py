#!/usr/bin/env python3
"""Rebuild the Parts in an .rbxmx (plus optional MeshPart .glb files) as one .glb you can view or render.

Usage: python3 preview.py model.rbxmx out.glb [--meshes leftovers.glb ...] [--stud-m 0.28]
Reads Part (Block, Ball, Cylinder) and WedgePart geometry, colour and transparency back from the XML,
so it checks exactly what Studio will build. Used for the README previews and the tests.
"""
import argparse
import xml.etree.ElementTree as ET
import numpy as np
import rbxcommon as rc


def read_rbxmx(path):
    """Return a list of (cls, name, pos, R, size, shape, color(sRGB), transparency, material token)."""
    out = []
    for item in ET.parse(path).getroot().iter("Item"):
        cls = item.get("class")
        if cls not in ("Part", "WedgePart"):
            continue
        pr = item.find("Properties")
        cf = pr.find("CoordinateFrame[@name='CFrame']")
        v = [float(cf.find(k).text) for k in ("X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22")]
        sz = pr.find("Vector3[@name='size']")
        size = np.array([float(sz.find(k).text) for k in "XYZ"])
        c = int(pr.find("Color3uint8").text)
        shape = pr.find("token[@name='shape']")
        tr = pr.find("float[@name='Transparency']")
        out.append((cls, pr.find("string[@name='Name']").text, np.array(v[:3]), np.array(v[3:]).reshape(3, 3), size,
                    int(shape.text) if shape is not None else 1,
                    (((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255),
                    float(tr.text) if tr is not None else 0.0,
                    int(pr.find("token[@name='Material']").text)))
    return out


def parts_to_groups(parts):
    """Group rebuilt triangles by colour so the preview .glb stays small."""
    mats, key_to_mat, tris, mids = [], {}, [], []
    for cls, name, pos, R, size, shape, color, tr, mtok in parts:
        inst = rc.Inst(cls, name, props=[("cframe", "CFrame", (pos, R)), ("Vector3", "size", size),
                                         ("token", "shape", shape)])
        t = rc.part_triangles(inst)
        key = (color, tr, mtok)
        if key not in key_to_mat:
            key_to_mat[key] = len(mats)
            mats.append(rc.Mat(name=f"c{len(mats)}", color=color, alpha=1 - tr,
                               metallic=0.8 if mtok == 1088 else 0.0, roughness=0.4, emissive=mtok == 288))
        tris.append(t)
        mids.append(np.full(len(t), key_to_mat[key]))
    return [("parts", np.zeros(3), np.concatenate(tris), np.concatenate(mids))], mats


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--meshes", nargs="*", default=[])
    ap.add_argument("--stud-m", type=float, default=rc.STUD_M)
    a = ap.parse_args()
    groups, mats = parts_to_groups(read_rbxmx(a.src))
    for g in a.meshes:
        mp, mm = rc.load_glb(g, a.stud_m)
        base = len(mats)
        mats += mm
        groups += [(p.name, np.zeros(3), p.tris, p.mat_ids + base) for p in mp]
    rc.write_glb(a.dst, groups, mats, a.stud_m)


if __name__ == "__main__":
    main()
