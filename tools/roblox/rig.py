#!/usr/bin/env python3
"""Rig a car .rbxmx so it works in a game: welds, wheel joints and either a drivable setup or an
Animation Editor rig.

Usage: python3 rig.py car.rbxmx out.rbxmx [--mode drive|animate] [--meshes car_meshes.glb ...] [--stud-m 0.28]
       python3 rig.py car.glb out.rbxmx [--mode drive|animate]

Works on any .rbxmx from t2p.py, blockify.py or secp.py. Given a MeshPart .glb instead, it writes just the rig;
import the .glb with Import 3D ("Insert Using Scene Position") and drop the MeshParts into the rig's Model. Wheels are found by name: the parts (or Models) called
wheel_FL, wheel_FR, wheel_RL and wheel_RR. If the wheels are MeshParts in a separate .glb (SecP), pass it with
--meshes so their size and position are known; drop the imported MeshParts into the car Model in Studio.

Both modes add, inside the car Model:
  Hull          invisible root part, the Model's PrimaryPart (the body's collision box in drive mode)
  Rig/BodyRoot  invisible part every body part is welded to
  Rig/Wheel_*   invisible round collider per wheel, at the hub; the wheel's own parts are welded to it
  Rig/Knuckle_* steering knuckle for each front wheel

--mode drive (default): everything is unanchored and joined with WeldConstraints; each wheel turns on a
  HingeConstraint motor (Rig/Axle_*), the front wheels steer on servo hinges (Rig/Steer_*), and a VehicleSeat
  (DriverSeat), a Config folder and the CarDrive script make it drivable. Press Play, sit in the driver's seat
  and use WASD.
--mode animate: Motor6D joints instead (Body, Steer_FL/FR, Spin_FL/FR/RL/RR) plus an AnimationController with
  an Animator, and the Hull is anchored, so the car opens in the Animation Editor: animate the body bouncing,
  the wheels spinning and steering.
"""
import argparse
import os

import numpy as np
import rbxcommon as rc

CORNERS = ("FL", "FR", "RL", "RR")
HERE = os.path.dirname(os.path.abspath(__file__))
INVISIBLE = rc.Mat("rig", (0.64, 0.64, 0.64))


def relative(part_pos, part_R, world_pos, world_R):
    """CFrame of a world frame relative to a part (what Attachment.CFrame, Motor6D.C0/C1 expect)."""
    return part_R.T @ (np.asarray(world_pos) - part_pos), part_R.T @ world_R


def rig_part(name, pos, R, size, shape="Block", anchored=False, collide=False, massless=True, physics=None):
    p = rc.part(name, pos, R, size, INVISIBLE, shape=shape, anchored=anchored)
    p.set("float", "Transparency", 1.0)
    p.set("bool", "CastShadow", False)
    p.set("bool", "CanCollide", collide)
    p.set("bool", "CanTouch", False)
    p.set("bool", "Massless", massless)
    if physics:
        p.set("physics", "CustomPhysicalProperties", physics)
    return p


def attachment(part, name, world_pos, world_R):
    pos, R = relative(*part.get("CFrame"), world_pos, world_R)
    return part.add(rc.Inst("Attachment", name, props=[("cframe", "CFrame", (pos, R))]))


def weld(part0, part1):
    return part1.add(rc.Inst("WeldConstraint", "Weld", props=[("ref", "Part0", part0), ("ref", "Part1", part1)]))


def motor6d(name, part0, part1, world_pos, world_R):
    c0 = relative(*part0.get("CFrame"), world_pos, world_R)
    c1 = relative(*part1.get("CFrame"), world_pos, world_R)
    return part0.add(rc.Inst("Motor6D", name, props=[("ref", "Part0", part0), ("ref", "Part1", part1),
                                                     ("cframe", "C0", c0), ("cframe", "C1", c1)]))


def hinge(name, a0, a1, actuator, **props):
    h = rc.Inst("HingeConstraint", name, props=[("ref", "Attachment0", a0), ("ref", "Attachment1", a1),
                                                 ("token", "ActuatorType", {"None": 0, "Motor": 1, "Servo": 2}[actuator])])
    for key, value in props.items():
        h.set("bool" if isinstance(value, bool) else "float", key, value)
    return h


def value(cls, name, v):
    return rc.Inst(cls, name, props=[("double" if cls == "NumberValue" else "string", "Value", v)])


def collect(root):
    """Yield (top_level_group_name, part) for every Part/WedgePart in the car."""
    for child in root.children:
        if child.cls in ("Part", "WedgePart"):
            yield child.name, child
        for p in rc.iter_parts(child):
            yield child.name, p


def wheel_corner(name):
    low = name.lower()
    for c in CORNERS:
        if f"wheel_{c.lower()}" in low:
            return c
    return None


def door_corner(name):
    low = name.lower()
    for c in CORNERS:
        if f"door_{c.lower()}" in low:
            return c
    return None


def rotate_about(P, point, axis, angle):
    """Rodrigues rotation of points P about the line through `point` along unit `axis`."""
    v = P - point
    k = axis / np.linalg.norm(axis)
    c, s = np.cos(angle), np.sin(angle)
    return point + v * c + np.cross(k, v) * s + np.outer(v @ k, k) * (1 - c)


def axis_frame(x):
    """Right-handed rotation whose X axis is the unit vector x."""
    x = x / np.linalg.norm(x)
    helper = np.array([0.0, 1.0, 0.0]) if abs(x[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    y = np.cross(helper, x)
    y /= np.linalg.norm(y)
    return np.column_stack([x, y, np.cross(x, y)])


def door_hinges(door_tris, local, world, Rc, style, open_deg):
    """Hinge point, opening axis (world, signed so a positive angle opens) and prompt point per door."""
    out = {}
    for c, tris in door_tris.items():
        if not tris:
            continue
        L = local(np.concatenate(tris).reshape(-1, 3))
        lo, hi = L.min(0), L.max(0)
        side = 1.0 if L[:, 0].mean() > 0 else -1.0
        x_out = hi[0] if side > 0 else lo[0]
        if style == "scissor":
            # low at the front edge, turning about the car's sideways axis: the door swings up
            hinge_l = np.array([(lo[0] + hi[0]) / 2, lo[1] + 0.35 * (hi[1] - lo[1]), lo[2]])
            axis_l = np.array([1.0, 0.0, 0.0])
            opens = lambda before, after: after[:, 1].mean() > before[:, 1].mean()
        else:
            # front edge, outer side, turning about the vertical: the back of the door swings out
            hinge_l = np.array([x_out, (lo[1] + hi[1]) / 2, lo[2]])
            axis_l = np.array([0.0, 1.0, 0.0])
            opens = lambda before, after: np.abs(after[:, 0]).mean() > np.abs(before[:, 0]).mean()
        if not opens(L, rotate_about(L, hinge_l, axis_l, np.radians(open_deg))):
            axis_l = -axis_l
        prompt_l = np.array([x_out, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2])
        out[c] = {"hinge": world(hinge_l), "axis": Rc @ axis_l, "prompt": world(prompt_l), "side": side}
    return out


def build(root, mode="drive", meshes=(), stud_m=rc.STUD_M, door_style="swing"):
    # ---- geometry of body, wheels and doors, from the parts and any mesh files -------------------------
    body_tris, wheel_tris = [], {c: [] for c in CORNERS}
    door_tris = {c: [] for c in CORNERS}
    visual = list(collect(root))
    for grp, p in visual:
        t = rc.part_triangles(p)
        c = wheel_corner(grp) or wheel_corner(p.name)
        (wheel_tris[c] if c else body_tris).append(t)
        d = door_corner(grp) or door_corner(p.name)
        if d:
            door_tris[d].append(t)
    mesh_groups = []  # (name, triangles) of MeshParts that will be dropped in later
    for path in meshes:
        parts, _ = rc.load_glb(path, stud_m)
        for mp in parts:
            c = wheel_corner(mp.name)
            (wheel_tris[c] if c else body_tris).append(mp.tris)
            mesh_groups.append((mp.name, mp.tris))
            d = door_corner(mp.name)
            if d:
                door_tris[d].append(mp.tris)
    missing = [c for c in CORNERS if not wheel_tris[c]]
    if missing:
        raise SystemExit(f"no wheel_{', wheel_'.join(missing)} found: name the wheels wheel_FL/FR/RL/RR "
                         "(pass their .glb with --meshes if they are MeshParts)")
    if not body_tris:
        raise SystemExit("no body parts found")
    wt = {c: np.concatenate(wheel_tris[c]).reshape(-1, 3) for c in CORNERS}
    centre = {c: (wt[c].min(0) + wt[c].max(0)) / 2 for c in CORNERS}
    # wheel Models from our tools carry their hub as the pivot
    for grp in root.children:
        c = wheel_corner(grp.name)
        if c and grp.get("WorldPivotData") is not None:
            centre[c] = grp.get("WorldPivotData")[0]

    forward = (centre["FL"] + centre["FR"]) / 2 - (centre["RL"] + centre["RR"]) / 2
    forward /= np.linalg.norm(forward)
    right = (centre["FR"] + centre["RR"]) / 2 - (centre["FL"] + centre["RL"]) / 2
    right -= forward * (right @ forward)
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    Rc = np.column_stack([right, up, -forward])  # Roblox frame: X right, Y up, -Z forward (LookVector)
    origin = np.mean([centre[c] for c in CORNERS], axis=0)

    def local(P):
        return (P - origin) @ Rc

    def world(p):
        return origin + Rc @ p

    body = local(np.concatenate(body_tris).reshape(-1, 3))
    blo, bhi = body.min(0), body.max(0)
    # the collision hull leaves out thin things sticking out sideways (mirrors) so the car fits gaps it looks
    # like it fits
    groups = [(grp, rc.part_triangles(p)) for grp, p in visual] + mesh_groups
    hull_tris = [t for grp, t in groups if not wheel_corner(grp) and "mirror" not in grp.lower()] or body_tris
    hb = local(np.concatenate(hull_tris).reshape(-1, 3))
    hblo, hbhi = hb.min(0), hb.max(0)

    # ---- driver's seat: front left of the seats if there are any, else front left of the body -----------
    seat_tris = [t for grp, t in groups if grp.lower().startswith("seat")]
    if seat_tris:
        sl = local(np.concatenate(seat_tris).reshape(-1, 3))
        slo, shi = sl.min(0), sl.max(0)
        spot = np.array([slo[0] + 0.27 * (shi[0] - slo[0]), slo[1] + 0.3 * (shi[1] - slo[1]),
                         slo[2] + 0.2 * (shi[2] - slo[2])])
    else:
        spot = np.array([blo[0] + 0.3 * (bhi[0] - blo[0]), max(blo[1], 0.0) + 0.6 * (bhi[1] - max(blo[1], 0.0)),
                         blo[2] + 0.4 * (bhi[2] - blo[2])])

    # ---- rig parts ---------------------------------------------------------------------------------
    drive = mode == "drive"
    rigf = rc.Inst("Folder", "Rig")
    # the hull (collision box) runs from axle height, so it never touches the ground before the wheels, up to
    # the seat cushion, so players can reach the seat and get out through the open cabin above it
    hlo = np.array([hblo[0], max(hblo[1], 0.0), hblo[2]])
    hhi = np.array([hbhi[0], max(min(hbhi[1], spot[1] - 0.3), hlo[1] + 0.5), hbhi[2]])
    hull = rig_part("Hull", world((hlo + hhi) / 2), Rc, hhi - hlo, anchored=not drive, collide=drive,
                    massless=False, physics=(0.7, 0.3, 0.0, 1.0, 1.0))
    body_root = rigf.add(rig_part("BodyRoot", world((blo + bhi) / 2), Rc, np.full(3, 0.4)))

    colliders, knuckles = {}, {}
    for c in CORNERS:
        w = local(wt[c]) - local(centre[c][None])[0]
        radius = max(np.ptp(w[:, 1]), np.ptp(w[:, 2])) / 2
        width = max(np.ptp(w[:, 0]), 0.2)
        colliders[c] = rigf.add(rig_part(f"Wheel_{c}", centre[c], Rc, [width, 2 * radius, 2 * radius],
                                         shape="Cylinder", collide=drive, massless=False,
                                         physics=(0.7, 1.6, 0.1, 100.0, 1.0)))
        if c.startswith("F"):
            knuckles[c] = rigf.add(rig_part(f"Knuckle_{c}", centre[c], Rc, np.full(3, 0.3), massless=False))

    # ---- doors: an invisible DoorRoot on each hinge that the door's parts are welded to --------------------
    open_deg = 75.0 if door_style == "scissor" else 65.0
    doors = door_hinges(door_tris, local, world, Rc, door_style, open_deg)
    door_roots = {c: rigf.add(rig_part(f"DoorRoot_{c}", d["hinge"], axis_frame(d["axis"]), np.full(3, 1.0),
                                       massless=False)) for c, d in doors.items()}

    # ---- visual parts: unanchored, no collision, joined to the body, their wheel or their door ------------
    for grp, p in visual:
        c = wheel_corner(grp) or wheel_corner(p.name)
        d = door_corner(grp) or door_corner(p.name)
        weld(colliders[c] if c else door_roots[d] if d in door_roots else body_root, p)
        p.set("bool", "Anchored", False)
        p.set("bool", "Massless", True)
        p.set("bool", "CanCollide", False)
        p.set("bool", "CanTouch", False)

    up_frame = np.column_stack([up, right, forward])  # X axis = up: the steering axis
    added = [hull]
    if drive:
        weld(hull, body_root)
        for c in CORNERS:
            hub, wheel = centre[c], colliders[c]
            if c in knuckles:
                k = knuckles[c]
                rigf.add(hinge(f"Steer_{c}", attachment(hull, f"Steer_{c}", hub, up_frame),
                               attachment(k, "Steer", hub, up_frame), "Servo",
                               ServoMaxTorque=60000.0, AngularSpeed=4.0, TargetAngle=0.0,
                               LimitsEnabled=True, LowerAngle=-45.0, UpperAngle=45.0))
                carrier = k
            else:
                carrier = hull
            rigf.add(hinge(f"Axle_{c}", attachment(carrier, f"Axle_{c}", hub, Rc),
                           attachment(wheel, "Axle", hub, Rc), "Motor",
                           MotorMaxTorque=0.0, AngularVelocity=0.0))
        for c, d in doors.items():
            frame = axis_frame(d["axis"])  # X axis = opening axis: a positive TargetAngle opens the door
            rigf.add(hinge(f"Door_{c}", attachment(hull, f"Door_{c}", d["hinge"], frame),
                           attachment(door_roots[c], "Hinge", d["hinge"], frame), "Servo",
                           ServoMaxTorque=20000.0, AngularSpeed=2.5, TargetAngle=0.0,
                           LimitsEnabled=True, LowerAngle=-1.0, UpperAngle=open_deg + 15.0))
            attachment(door_roots[c], "DoorPrompt", d["prompt"], frame)
        # constraints do not stop the parts they join from colliding: keep wheels and hull apart
        for c in CORNERS:
            rigf.add(rc.Inst("NoCollisionConstraint", f"NoCollide_{c}",
                             props=[("ref", "Part0", hull), ("ref", "Part1", colliders[c])]))
        seat = rc.part("DriverSeat", world(spot), Rc, [2.0, 0.6, 2.0], INVISIBLE, cls="VehicleSeat", anchored=False)
        seat.set("float", "Transparency", 1.0).set("bool", "CanCollide", False).set("bool", "CastShadow", False)
        seat.set("bool", "HeadsUpDisplay", False)
        weld(hull, seat)
        config = rc.Inst("Configuration", "Config")
        config.add(value("NumberValue", "MaxSpeed", 60), value("NumberValue", "Torque", 20000),
                   value("NumberValue", "BrakeTorque", 8000), value("NumberValue", "SteerAngle", 30),
                   value("StringValue", "DriveWheels", "Rear"), value("NumberValue", "Direction", 1),
                   value("NumberValue", "SteerDirection", 1), value("NumberValue", "DoorOpenAngle", open_deg))
        source = open(os.path.join(HERE, "CarDrive.server.lua"), encoding="utf-8").read()
        script = rc.Inst("Script", "CarDrive", props=[("source", "Source", source)])
        added += [seat, config, script]
    else:
        motor6d("Body", hull, body_root, world((blo + bhi) / 2), Rc)
        for c in CORNERS:
            hub = centre[c]
            if c in knuckles:
                motor6d(f"Steer_{c}", hull, knuckles[c], hub, Rc)
                motor6d(f"Spin_{c}", knuckles[c], colliders[c], hub, Rc)
            else:
                motor6d(f"Spin_{c}", hull, colliders[c], hub, Rc)
        for c, d in doors.items():
            motor6d(f"Door_{c}", hull, door_roots[c], d["hinge"], axis_frame(d["axis"]))
        controller = rc.Inst("AnimationController", "AnimationController")
        controller.add(rc.Inst("Animator", "Animator"))
        added.append(controller)
        if doors:
            anims = rc.Inst("Folder", "Animations")
            anims.add(door_keyframes("DoorsOpen", list(doors), 0.0, open_deg),
                      door_keyframes("DoorsClose", list(doors), open_deg, 0.0),
                      rc.Inst("Animation", "DoorsOpenAnimation", props=[("raw", "AnimationId",
                              '<Content name="AnimationId"><null></null></Content>')]),
                      rc.Inst("Animation", "DoorsCloseAnimation", props=[("raw", "AnimationId",
                              '<Content name="AnimationId"><null></null></Content>')]))
            source = open(os.path.join(HERE, "CarDoors.server.lua"), encoding="utf-8").read()
            added += [anims, rc.Inst("Script", "CarDoors", props=[("source", "Source", source)])]

    root.children = added + [rigf] + root.children
    root.set("ref", "PrimaryPart", hull)
    return root, {"forward": forward, "right": right, "radius": {c: colliders[c].get("size")[1] / 2 for c in CORNERS},
                  "doors": doors, "open_deg": open_deg}


def door_keyframes(name, corners, start_deg, end_deg, length=0.8):
    """KeyframeSequence turning every door joint from start_deg to end_deg about its hinge (the joint's X)."""
    def rx(deg):
        a = np.radians(deg)
        return np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])

    seq = rc.Inst("KeyframeSequence", name, props=[("bool", "Loop", False), ("token", "Priority", 2)])
    for t, deg, label in ((0.0, start_deg, "Start"), (length, end_deg, "End")):
        kf = seq.add(rc.Inst("Keyframe", label, props=[("float", "Time", t)]))
        rootpose = kf.add(rc.Inst("Pose", "Hull", props=[("cframe", "CFrame", (np.zeros(3), np.eye(3))),
                                                        ("float", "Weight", 0.0)]))
        for c in corners:
            # CubicV2 easing, in and out
            rootpose.add(rc.Inst("Pose", f"DoorRoot_{c}", props=[("cframe", "CFrame", (np.zeros(3), rx(deg))),
                                                                 ("float", "Weight", 1.0),
                                                                 ("token", "EasingStyle", 5),
                                                                 ("token", "EasingDirection", 2)]))
    return seq


def verify(path, tol=1e-4):
    """Check a rigged .rbxmx: every Ref points at an instance in the file, every hinge's two attachments
    sit at the same point with the same axis, and every Motor6D's C0 and C1 meet. Returns a list of problems."""
    import xml.etree.ElementTree as ET
    tree = ET.parse(path).getroot()
    refs = {i.get("referent"): i for i in tree.iter("Item")}
    problems = [f"{r.get('name')} -> {r.text}" for r in tree.iter("Ref") if r.text not in ("null", None) and r.text not in refs]
    parent = {c: p for p in tree.iter("Item") for c in p.findall("Item")}

    def cframe(el):
        v = [float(el.find(k).text) for k in ("X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22")]
        return np.array(v[:3]), np.array(v[3:]).reshape(3, 3)

    def prop(item, tag, name):
        return item.find("Properties").find(f"{tag}[@name='{name}']")

    def world_of_attachment(att):
        pp, pr = cframe(prop(parent[att], "CoordinateFrame", "CFrame"))
        ap, ar = cframe(prop(att, "CoordinateFrame", "CFrame"))
        return pp + pr @ ap, pr @ ar

    for item in tree.iter("Item"):
        name = prop(item, "string", "Name").text
        if item.get("class") == "HingeConstraint":
            a0 = refs[prop(item, "Ref", "Attachment0").text]
            a1 = refs[prop(item, "Ref", "Attachment1").text]
            (p0, r0), (p1, r1) = world_of_attachment(a0), world_of_attachment(a1)
            if np.linalg.norm(p0 - p1) > tol or r0[:, 0] @ r1[:, 0] < 1 - tol:
                problems.append(f"hinge {name}: attachments do not line up")
        if item.get("class") == "Motor6D":
            part0, part1 = (refs[prop(item, "Ref", k).text] for k in ("Part0", "Part1"))
            p0, r0 = cframe(prop(part0, "CoordinateFrame", "CFrame"))
            p1, r1 = cframe(prop(part1, "CoordinateFrame", "CFrame"))
            c0p, c0r = cframe(prop(item, "CoordinateFrame", "C0"))
            c1p, c1r = cframe(prop(item, "CoordinateFrame", "C1"))
            if np.linalg.norm((p0 + r0 @ c0p) - (p1 + r1 @ c1p)) > tol or np.abs(r0 @ c0r - r1 @ c1r).max() > tol:
                problems.append(f"Motor6D {name}: C0 and C1 do not meet")
    # animations: every Pose must name a part that a Motor6D joins to its parent Pose's part
    names = {i: prop(i, "string", "Name").text for i in tree.iter("Item")}
    joints = set()
    for item in tree.iter("Item"):
        if item.get("class") == "Motor6D":
            p0, p1 = (refs[prop(item, "Ref", k).text] for k in ("Part0", "Part1"))
            joints.add((names[p0], names[p1]))
    part_names = {names[i] for i in tree.iter("Item") if i.get("class") in ("Part", "WedgePart", "MeshPart")}
    for seq in (i for i in tree.iter("Item") if i.get("class") == "KeyframeSequence"):
        for kf in seq.findall("Item"):
            for rootpose in kf.findall("Item"):
                if names[rootpose] not in part_names:
                    problems.append(f"{names[seq]}: root pose {names[rootpose]} is not a part")
                stack = [rootpose]
                while stack:
                    pose = stack.pop()
                    for child in pose.findall("Item"):
                        if (names[pose], names[child]) not in joints:
                            problems.append(f"{names[seq]}: no Motor6D from {names[pose]} to {names[child]}")
                        stack.append(child)
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--mode", choices=["drive", "animate"], default="drive")
    ap.add_argument("--doors", choices=["swing", "scissor"], default="swing",
                    help="how doors named door_FL/FR/RL/RR open: swing out (default) or scissor up")
    ap.add_argument("--meshes", nargs="*", default=[], help="MeshPart .glb files that belong to this car")
    ap.add_argument("--stud-m", type=float, default=rc.STUD_M)
    a = ap.parse_args()
    if a.src.lower().endswith(".glb"):
        # a MeshPart car: write the rig on its own; drop the meshes from Import 3D into it in Studio
        roots = [rc.model(os.path.splitext(os.path.basename(a.src))[0])]
        a.meshes = [a.src] + a.meshes
    else:
        roots = rc.read_rbxmx_tree(a.src)
    if len(roots) != 1 or roots[0].cls != "Model":
        raise SystemExit(f"{a.src}: expected one top-level Model")
    root, info = build(roots[0], a.mode, a.meshes, a.stud_m, a.doors)
    rc.write_rbxmx(root, a.dst)
    problems = verify(a.dst)
    if problems:
        raise SystemExit(f"{a.dst}: rig check failed: " + "; ".join(problems[:10]))
    print(f"{a.dst}: {a.mode} rig, forward {np.round(info['forward'], 3).tolist()}, wheel radius "
          f"{min(info['radius'].values()):.2f}-{max(info['radius'].values()):.2f} studs, "
          f"{len(info['doors'])} {a.doors} door(s), "
          f"{rc.count_parts(root)} parts" + (f"; drop the MeshParts from {', '.join(a.meshes)} into the Model"
                                             if a.meshes else ""))


if __name__ == "__main__":
    main()
