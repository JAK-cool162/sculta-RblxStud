"""Tests for the Roblox converters. Run: python3 -m unittest discover tools/roblox  (needs numpy)."""
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import rbxcommon as rc  # noqa: E402
import panels  # noqa: E402
import check_zfight as cz  # noqa: E402
import blockify  # noqa: E402
import secp  # noqa: E402
import t2p  # noqa: E402
import preview  # noqa: E402
import rig  # noqa: E402
import texture  # noqa: E402

RED = rc.Mat("red", (0.8, 0.1, 0.1))


def rot(q):
    q = np.asarray(q, float)
    return rc._quat_to_matrix(q / np.linalg.norm(q))


def box(sx, sy, sz, at=(0, 0, 0)):
    return rc._SHAPES["Block"] * np.array([sx, sy, sz]) + np.array(at)


def cylinder(r, h, seg=24, at=(0, 0, 0)):
    """Closed cylinder along Y with `seg` sides."""
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ring = np.column_stack([np.cos(a), np.sin(a)]) * r
    t = []
    for i in range(seg):
        p, q = ring[i], ring[(i + 1) % seg]
        b0, b1, t0, t1 = [p[0], 0, p[1]], [q[0], 0, q[1]], [p[0], h, p[1]], [q[0], h, q[1]]
        t += [[b0, t1, t0], [b0, b1, t1], [[0, 0, 0], b0, b1][::1], [[0, h, 0], t1, t0]]
    t = np.array(t, float)
    return rc._outward(t - [0, h / 2, 0]) + np.array(at)


def cone(r, h, seg=24):
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ring = np.column_stack([np.cos(a), np.sin(a)]) * r
    t = []
    for i in range(seg):
        p, q = ring[i], ring[(i + 1) % seg]
        t += [[[p[0], 0, p[1]], [q[0], 0, q[1]], [0, h, 0]], [[0, 0, 0], [q[0], 0, q[1]], [p[0], 0, p[1]]]]
    t = np.array(t, float)
    return rc._outward(t - [0, h / 3, 0])


def prism(poly2d, h):
    """Right prism: polygon in XZ extruded along Y (fan-triangulated convex caps)."""
    P = np.array(poly2d, float)
    t = []
    for i in range(1, len(P) - 1):
        a, b, c = P[0], P[i], P[i + 1]
        t.append([[a[0], 0, a[1]], [c[0], 0, c[1]], [b[0], 0, b[1]]])
        t.append([[a[0], h, a[1]], [b[0], h, b[1]], [c[0], h, c[1]]])
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        t.append([[a[0], 0, a[1]], [b[0], 0, b[1]], [b[0], h, b[1]]])
        t.append([[a[0], 0, a[1]], [b[0], h, b[1]], [a[0], h, a[1]]])
    t = np.array(t)
    if rc.signed_volume(t) < 0:
        t = t[:, ::-1]
    return t


def fights(instances):
    T, pid = [], []
    for k, p in enumerate(instances):
        t = rc.part_triangles(p)
        T.append(t)
        pid.append(np.full(len(t), k))
    T, pid = np.concatenate(T), np.concatenate(pid)
    return cz.check(T, pid, np.zeros(len(T), bool))


def as_parts(pieces, mat=RED):
    return [rc.part("p", pos, R, size, mat, cls=cls) for cls, pos, R, size, *_ in pieces]


def mesh_part(name, tris, mat=0):
    return rc.MeshPart(name, np.zeros(3), tris, np.full(len(tris), mat))


class WedgeGeometry(unittest.TestCase):
    def test_wedges_rebuild_any_triangle(self):
        rng = np.random.default_rng(1)
        for _ in range(200):
            tri = rng.normal(size=(3, 3)) * 3
            wedges = rc.triangle_to_wedges(*tri, 0.05, flush=False)
            self.assertIn(len(wedges), (1, 2))
            n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            area = np.linalg.norm(n) / 2
            n /= np.linalg.norm(n)
            got = 0.0
            for pos, R, size in wedges:
                self.assertAlmostEqual(np.linalg.det(R), 1.0, places=9)
                corners = rc.wedge_triangle(pos, R, size)
                got += size[1] * size[2] / 2
                for c in corners:  # every wedge corner lies on the triangle (inside, in its plane)
                    self.assertAlmostEqual((c - tri[0]) @ n, 0, places=9)
                    bary = np.linalg.lstsq(np.column_stack([tri[1] - tri[0], tri[2] - tri[0]]), c - tri[0],
                                           rcond=None)[0]
                    self.assertTrue(bary.min() > -1e-9 and bary.sum() < 1 + 1e-9)
            self.assertAlmostEqual(got, area, places=9)

    def test_right_triangle_needs_one_wedge(self):
        w = rc.triangle_to_wedges([0, 0, 0], [2, 0, 0], [0, 0, 1], 0.1)
        self.assertEqual(len(w), 1)

    def test_preview_shapes_are_closed_and_outward(self):
        self.assertAlmostEqual(rc.signed_volume(rc._SHAPES["Block"]), 1.0)
        self.assertAlmostEqual(rc.signed_volume(rc._SHAPES["Wedge"]), 0.5)


class Panels(unittest.TestCase):
    def test_box_is_six_rotated_parts_without_overlap(self):
        R = rot([0.2, 0.3, 0.1, 0.927])
        tris = box(4, 2, 3) @ R.T
        pieces = panels.build(tris, 0.1)
        self.assertEqual(len(pieces), 6)
        self.assertTrue(all(p[0] == "Part" for p in pieces))
        vis, _ = fights(as_parts(pieces))
        self.assertEqual(vis, [])

    def test_slanted_and_sharp_edges_do_not_overlap(self):
        # a thin wing-like wedge with a sharp trailing edge, plus a trapezoid slab
        for tris in (prism([(0, 0), (3, 0.05), (3, 0.25), (0, 0.3)], 2), prism([(0, 0), (2, 0), (1.5, 1), (0.3, 1)], 1)):
            vis, _ = fights(as_parts(panels.build(tris, 0.05)))
            self.assertEqual(vis, [])

    def test_every_face_is_covered(self):
        # outer faces of the panels must cover the mesh surface (minus the hairline notches at edges)
        for tris in (box(3, 1, 2), prism([(0, 0), (4, 0), (4, 1), (3, 1), (3, 0.5), (1, 0.5), (1, 1), (0, 1)], 2),
                     prism([(0, 0), (3, 0.05), (3, 0.25), (0, 0.3)], 2)):
            pieces = panels.build(tris, 0.02)
            mesh_area = rc.tri_normals(tris)[1].sum()
            covered = 0.0
            for cls, pos, R, size, *_ in pieces:
                covered += size[0] * size[2] if cls == "Part" else size[1] * size[2] / 2
            # what is not covered is the hairline notch along sharp edges: about 2 plate depths per edge
            V, F = rc.weld(tris)
            n = rc.tri_normals(tris)[0]
            owners = {}
            for t, f in enumerate(F):
                for k in range(3):
                    owners.setdefault(tuple(sorted((f[k], f[(k + 1) % 3]))), []).append(t)
            sharp = sum(np.linalg.norm(V[a] - V[b]) for (a, b), o in owners.items() if n[o[0]] @ n[o[1]] < 1 - 1e-6)
            self.assertLessEqual(covered, mesh_area + 1e-9)
            self.assertLess(mesh_area - covered, 3 * 0.02 * sharp)

    def test_merging_flat_faces_saves_parts(self):
        tris = prism([(0, 0), (3, 0), (3, 1), (2, 2), (1, 2), (0, 1)], 1)
        merged, raw = panels.build(tris, 0.05, True), panels.build(tris, 0.05, False)
        self.assertLess(len(merged), len(raw))


class Blockify(unittest.TestCase):
    def test_cylinder_becomes_disjoint_blocks(self):
        parts = [mesh_part("cyl", cylinder(2, 3, seg=32))]
        root, cells = blockify.convert(parts, [RED], voxel=0.25)
        blocks = list(rc.iter_parts(root))
        self.assertGreater(len(blocks), 4)
        vol = sum(np.prod(dict((n, v) for _, n, v in b.props)["size"]) for b in blocks)
        self.assertAlmostEqual(vol, cells * 0.25 ** 3, places=6)
        self.assertLess(abs(vol - np.pi * 4 * 3) / (np.pi * 4 * 3), 0.25)
        vis, _ = fights(blocks)
        self.assertEqual(vis, [])
        boxes = blockify.greedy_boxes(np.ones((3, 4, 5), bool))
        self.assertEqual(boxes, [(0, 0, 0, 3, 4, 5)])


class SecP(unittest.TestCase):
    def convert(self, tris, **kw):
        return secp.convert([mesh_part("piece", tris)], [RED], **kw)

    def test_primitives_become_native_parts(self):
        R = rot([0.1, 0.4, 0.2, 0.889])
        for tris, kind, shape in ((box(2, 1, 3) @ R.T, "Block", 1), (cylinder(1, 4, 32) @ R.T, "Cylinder", 2)):
            root, left, st = self.convert(tris)
            self.assertEqual(st[kind], 1)
            self.assertEqual(left, [])
            (p,) = list(rc.iter_parts(root))
            props = dict((n, v) for _, n, v in p.props)
            self.assertEqual(props["shape"], shape)
        root, left, st = self.convert(rc._SHAPES["Ball"] * 3)
        self.assertEqual(st["Ball"], 1)

    def test_cylinder_size_and_axis(self):
        root, _, _ = self.convert(cylinder(1.5, 4, 48, at=(1, 2, 3)))
        (p,) = list(rc.iter_parts(root))
        props = dict((n, v) for _, n, v in p.props)
        pos, R = props["CFrame"]
        np.testing.assert_allclose(pos, [1, 2, 3], atol=1e-6)
        self.assertAlmostEqual(props["size"][0], 4, places=6)
        self.assertAlmostEqual(abs(R[:, 0] @ [0, 1, 0]), 1, places=6)  # Roblox cylinders run along X

    def test_prism_is_solid_wedges(self):
        root, left, st = self.convert(prism([(0, 0), (2, 0), (0.5, 1.5)], 3))
        self.assertEqual(st["Prism"], 1)
        parts = list(rc.iter_parts(root))
        vol = sum(np.prod(dict((n, v) for _, n, v in p.props)["size"]) / (2 if p.cls == "WedgePart" else 1) for p in parts)
        self.assertAlmostEqual(vol, 0.5 * 2 * 1.5 * 3, places=6)

    def test_cone_stays_mesh(self):
        root, left, st = self.convert(cone(1, 2, 32))
        self.assertEqual(st["mesh"], 1)
        self.assertEqual(len(left), 1)
        self.assertEqual(rc.count_parts(root), 0)

    def test_hollow_tube_is_not_a_cylinder(self):
        outer, inner = cylinder(1, 2, 24), cylinder(0.6, 2, 24)
        self.assertIsNone(secp.as_cylinder(np.concatenate([outer, inner[:, ::-1]]), *self._stats(np.concatenate([outer, inner[:, ::-1]]))))

    def _stats(self, tris):
        V, _ = rc.weld(tris)
        n, a = rc.tri_normals(tris)
        return V, n, a, rc.signed_volume(tris)


class Files(unittest.TestCase):
    def test_rbxmx_round_trip_and_glb(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.glb")
            rc.write_glb(src, [("body", np.zeros(3), box(4, 2, 3, at=(0, 1, 0)) * rc.STUD_M,
                                np.zeros(12, int)),
                               ("wheel_FL", np.array([1, 0.5, 1]), cylinder(0.5, 0.3, at=(1, 0.5, 1)) * rc.STUD_M,
                                np.zeros(96, int))], [RED], stud_m=1.0)
            parts, mats = rc.load_glb(src)
            self.assertEqual([p.name for p in parts], ["body", "wheel_FL"])
            np.testing.assert_allclose(parts[1].pivot, [1 / rc.STUD_M, 0.5 / rc.STUD_M, 1 / rc.STUD_M], atol=1e-6)
            out = os.path.join(d, "out.rbxmx")
            root, _, _ = secp.convert(parts, mats)
            rc.write_rbxmx(root, out)
            ET.parse(out)  # well-formed XML
            back = preview.read_rbxmx(out)
            self.assertEqual(len(back), 2)
            cls, name, pos, R, size, shape, color, tr, mtok = back[0]
            np.testing.assert_allclose(np.sort(size), [2, 3, 4], atol=1e-6)  # axes may come in any order
            self.assertEqual(mtok, 272)
            self.assertAlmostEqual(color[0], 0.8, places=2)

    def test_dezfight_separates_touching_parts(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = os.path.join(d, "a.glb"), os.path.join(d, "b.glb")
            rc.write_glb(src, [("body", np.zeros(3), box(2, 2, 2), np.zeros(12, int)),
                               ("lamp", np.zeros(3), box(1, 1, 1, at=(1.5, 0, 0)), np.zeros(12, int))],
                         [RED], stud_m=1.0)
            base = [sys.executable, os.path.join(HERE, "check_zfight.py"), "--strict"]
            self.assertEqual(subprocess.run(base + [src], capture_output=True).returncode, 1)
            subprocess.run([sys.executable, os.path.join(HERE, "dezfight.py"), src, dst], check=True)
            self.assertEqual(subprocess.run(base + [dst], capture_output=True).returncode, 0)


def toy_car(R=np.eye(3), at=(0, 0, 0), doors=False):
    """A body box and four wheels named like the converters name them; forward is R @ (0, 0, -1)."""
    root = rc.model("Toy")
    if doors:
        for c, (x, z) in {"FL": (-3.1, -1.5), "FR": (3.1, -1.5)}.items():
            d = rc.model(f"door_{c}")
            d.children.append(rc.part(f"door_{c}", np.array([x, 2.6, z]), np.eye(3), [0.2, 1.8, 3.0], RED))
            root.children.append(d)
    body = rc.model("body")
    body.children.append(rc.part("body", np.array([0, 2.5, 0]), np.eye(3), [6, 2, 14], RED))
    seats = rc.model("seats")
    seats.children.append(rc.part("seat", np.array([0, 2.0, -1]), np.eye(3), [4, 1, 4], RED))
    root.children += [body, seats]
    for c, (x, z) in {"FL": (-3.2, -4), "FR": (3.2, -4), "RL": (-3.2, 4), "RR": (3.2, 4)}.items():
        w = rc.model(f"wheel_{c}", pivot=np.array([x, 1.2, z]))
        w.children.append(rc.part(f"wheel_{c}", np.array([x, 1.2, z]), np.eye(3), [0.8, 2.4, 2.4], RED, shape="Cylinder"))
        root.children.append(w)
    for p in rc.iter_parts(root):
        pos, Rp = p.get("CFrame")
        p.set("cframe", "CFrame", (R @ pos + np.asarray(at), R @ Rp))
    for m in root.children:
        if m.get("WorldPivotData") is not None:
            pv, Rv = m.get("WorldPivotData")
            m.set("pivot", "WorldPivotData", (R @ pv + np.asarray(at), R @ Rv))
    return root


class Rig(unittest.TestCase):
    def rig_file(self, mode, R=np.eye(3), at=(0, 0, 0), doors=False, style="swing"):
        d = tempfile.mkdtemp()
        src, dst = os.path.join(d, "toy.rbxmx"), os.path.join(d, f"toy.{mode}.rbxmx")
        rc.write_rbxmx(toy_car(R, at, doors), src)
        (root,) = rc.read_rbxmx_tree(src)
        root, info = rig.build(root, mode, door_style=style)
        rc.write_rbxmx(root, dst)
        return dst, info

    def classes(self, path):
        return [i.get("class") for i in ET.parse(path).getroot().iter("Item")]

    def test_drive_rig_is_consistent(self):
        path, info = self.rig_file("drive")
        self.assertEqual(rig.verify(path), [])
        np.testing.assert_allclose(info["forward"], [0, 0, -1], atol=1e-9)
        self.assertAlmostEqual(info["radius"]["FL"], 1.2, places=6)
        cls = self.classes(path)
        self.assertEqual(cls.count("HingeConstraint"), 6)  # 4 axles + 2 steering servos
        self.assertEqual(cls.count("NoCollisionConstraint"), 4)
        self.assertIn("VehicleSeat", cls)
        self.assertIn("Script", cls)
        self.assertEqual(cls.count("WeldConstraint"), 6 + 2)  # 6 visual parts + body root + seat
        tree = ET.parse(path).getroot()
        src = [e.text for e in tree.iter("ProtectedString")][0]
        self.assertIn("ThrottleFloat", src)
        # hull starts at the higher of axle height (1.2) and the underside of the body (1.5)
        parts = {n: (pos, R, size) for _, n, pos, R, size, *_ in preview.read_rbxmx(path)}
        hull_pos, hull_R, hull_size = parts["Hull"]
        self.assertAlmostEqual(hull_pos[1] - hull_size[1] / 2, 1.5, places=6)
        self.assertLessEqual(hull_pos[1] + hull_size[1] / 2, parts["DriverSeat"][0][1] if "DriverSeat" in parts else 9)

    def test_animate_rig_has_motor6d_chain(self):
        path, _ = self.rig_file("animate")
        self.assertEqual(rig.verify(path), [])
        cls = self.classes(path)
        self.assertEqual(cls.count("Motor6D"), 1 + 2 + 4)  # body, 2 steering knuckles, 4 wheel spins
        self.assertIn("AnimationController", cls)
        self.assertIn("Animator", cls)
        self.assertNotIn("HingeConstraint", cls)

    def test_rotated_car_finds_its_forward(self):
        R = rot([0, 0.38, 0, 0.925])  # about 45 degrees around Y
        path, info = self.rig_file("drive", R, at=(10, 0, -5))
        self.assertEqual(rig.verify(path), [])
        np.testing.assert_allclose(info["forward"], R @ [0, 0, -1], atol=1e-6)

    def test_verify_catches_a_broken_joint(self):
        path, _ = self.rig_file("drive")
        text = open(path).read()
        i = text.index('<Item class="Attachment"')
        j = text.index("<X>", i)
        k = text.index("</X>", j)
        open(path, "w").write(text[:j] + "<X>0.5" + text[k:])
        self.assertTrue(any("hinge" in p for p in rig.verify(path)))

    def door_points(self, info, corner):
        return np.array([[x, y, z] for x in ((-3.2, -3.0) if corner == "FL" else (3.0, 3.2))
                         for y in (1.7, 3.5) for z in (-3.0, 0.0)])

    def test_swing_doors_open_outward(self):
        path, info = self.rig_file("drive", doors=True)
        self.assertEqual(rig.verify(path), [])
        self.assertEqual(sorted(info["doors"]), ["FL", "FR"])
        for c, d in info["doors"].items():
            np.testing.assert_allclose(abs(d["axis"] @ [0, 1, 0]), 1, atol=1e-9)  # vertical hinge
            self.assertAlmostEqual(d["hinge"][2], -3.0, places=6)  # at the door's front edge
            P = self.door_points(info, c)
            opened = rig.rotate_about(P, d["hinge"], d["axis"], np.radians(60))
            self.assertGreater(np.abs(opened[:, 0]).mean(), np.abs(P[:, 0]).mean())
        cls = self.classes(path)
        self.assertEqual(cls.count("HingeConstraint"), 6 + 2)
        tree = ET.parse(path).getroot()
        src = [e.text for e in tree.iter("ProtectedString")][0]
        self.assertIn("Open door", src)

    def test_scissor_doors_open_upward(self):
        path, info = self.rig_file("drive", doors=True, style="scissor")
        self.assertEqual(rig.verify(path), [])
        for c, d in info["doors"].items():
            np.testing.assert_allclose(abs(d["axis"] @ [1, 0, 0]), 1, atol=1e-9)  # sideways hinge
            P = self.door_points(info, c)
            opened = rig.rotate_about(P, d["hinge"], d["axis"], np.radians(70))
            self.assertGreater(opened[:, 1].mean(), P[:, 1].mean() + 0.5)

    def test_door_animations(self):
        path, info = self.rig_file("animate", doors=True)
        self.assertEqual(rig.verify(path), [])
        tree = ET.parse(path).getroot()
        seqs = {i.find("Properties/string[@name='Name']").text: i for i in tree.iter("Item")
                if i.get("class") == "KeyframeSequence"}
        self.assertEqual(sorted(seqs), ["DoorsClose", "DoorsOpen"])
        poses = [p.find("Properties/string[@name='Name']").text for p in seqs["DoorsOpen"].iter("Item")
                 if p.get("class") == "Pose"]
        self.assertEqual(sorted(set(poses)), ["DoorRoot_FL", "DoorRoot_FR", "Hull"])
        self.assertEqual(self.classes(path).count("Motor6D"), 7 + 2)
        # a pose that names a part with no joint is caught
        text = open(path).read().replace('<string name="Name">DoorRoot_FL</string><CoordinateFrame name="CFrame">',
                                         '<string name="Name">Nowhere</string><CoordinateFrame name="CFrame">', 1)
        open(path, "w").write(text)
        self.assertTrue(any("Nowhere" in p for p in rig.verify(path)))

    def test_missing_wheels_is_an_error(self):
        root = toy_car()
        root.children = [c for c in root.children if c.name != "wheel_RR"]
        with self.assertRaises(SystemExit):
            rig.build(root)


class Texture(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.src, self.dst = (os.path.join(self.dir.name, n) for n in ("a.glb", "b.glb"))
        mats = [rc.Mat("paint_red", (0.8, 0.1, 0.1)), rc.Mat("glass", (0.6, 0.8, 0.9), 0.35),
                rc.Mat("headlight", (1, 1, 0.9), emissive=True), rc.Mat("rubber", (0.1, 0.1, 0.1))]
        # cylinder() stands along Y; a wheel's axle runs along X
        wheel = cylinder(0.3, 0.2, 32)[..., [1, 0, 2]][:, ::-1] + [1, 0.3, 0]
        rc.write_glb(self.src, [("body", np.zeros(3), box(2, 1, 4, at=(0, 1, 0)), np.zeros(12, int)),
                                ("glass", np.zeros(3), box(1, 1, 1, at=(0, 3, 0)), np.ones(12, int)),
                                ("lamp", np.zeros(3), box(1, 1, 1, at=(0, 5, 0)), np.full(12, 2)),
                                ("wheel_FL", np.array([1, 0.3, 0]), wheel, np.full(len(wheel), 3))], mats, stud_m=1.0)

    def test_only_the_looks_change(self):
        done = texture.convert(self.src, self.dst, 32)
        self.assertEqual(done, {"paint_red": "flake", "rubber": "tread"})
        (a, _), (b, _) = rc.load_glb(self.src), rc.load_glb(self.dst)
        self.assertEqual([p.name for p in a], [p.name for p in b])
        for p, q in zip(a, b):
            np.testing.assert_allclose(p.tris, q.tris, atol=1e-6)
            np.testing.assert_allclose(p.pivot, q.pivot, atol=1e-9)
        j, _ = rc._glb_chunks(self.dst)
        by_name = {m["name"]: m for m in j["materials"]}
        self.assertNotIn("baseColorTexture", by_name["glass"]["pbrMetallicRoughness"])
        self.assertNotIn("baseColorTexture", by_name["headlight"]["pbrMetallicRoughness"])
        self.assertIn("normalTexture", by_name["rubber"])
        self.assertEqual(texture.convert(self.dst, self.src, 32), {}, "a second pass has nothing left to do")

    def test_texture_size_is_real_and_wraps_the_tyre(self):
        texture.convert(self.src, self.dst, 32)
        j, binbuf = rc._glb_chunks(self.dst)
        read = {}
        for n in j["nodes"]:
            attrs = j["meshes"][n["mesh"]]["primitives"][0]["attributes"]
            if "TEXCOORD_0" in attrs:
                read[n["name"]] = [rc._accessor(j, binbuf, attrs[k]).reshape(-1, 3, w)
                                   for k, w in (("POSITION", 3), ("TEXCOORD_0", 2))]
        self.assertEqual(sorted(read), ["body", "wheel_FL"])
        pos, uv = read["body"]
        for a, b in ((0, 1), (1, 2)):  # paint repeats every 0.25 m on every face, whichever way it points
            np.testing.assert_allclose(np.linalg.norm(uv[:, a] - uv[:, b], axis=1) * 0.25,
                                       np.linalg.norm(pos[:, a] - pos[:, b], axis=1), rtol=1e-4)
        pos, uv = read["wheel_FL"]
        tread = np.ptp(pos[..., 0], axis=1) > 0.1
        around = np.abs(np.diff(uv[tread][..., 1], axis=1)).max(axis=1)
        turns = around.sum() / 2  # two triangles a side
        self.assertAlmostEqual(turns, round(2 * np.pi * 0.3 / 0.22), places=3)  # whole repeats: no seam

    def test_images_keep_the_colour_and_normals_point_out(self):
        for _, pattern, _, depth, _ in texture.KINDS:
            shade, height = pattern(64, 7)
            img = texture.colour_image((0.35, 0.3, 0.25), shade)
            lin = np.vectorize(rc.srgb_to_linear)(img.reshape(-1, 3) / 255).mean(0)
            np.testing.assert_allclose(lin, [rc.srgb_to_linear(c) for c in (0.35, 0.3, 0.25)], rtol=0.06)
            if height is not None and depth:
                n = texture.normal_image(height, depth) / 255 * 2 - 1
                self.assertGreater(n[..., 2].min(), 0)
                np.testing.assert_allclose(np.linalg.norm(n, axis=-1), 1, atol=0.02)
            if height is not None:  # tiles: the step over the edge is like any other step
                step = np.abs(np.diff(height, axis=1)).max()
                self.assertLessEqual(np.abs(height[:, 0] - height[:, -1]).max(), step + 1e-9, pattern.__name__)


if __name__ == "__main__":
    unittest.main()
