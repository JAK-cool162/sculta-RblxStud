use sculta_core::Scene;
use sculta_lang::{eval_script, Dialect};
use sculta_roblox::{export_scene, to_luau, to_obj, to_rbxmx, Options, Shape, METRES_PER_STUD};

/// Options that keep every shape as a mesh.
fn meshes_only() -> Options {
    Options { primitives: false, ..Options::default() }
}

fn scene(src: &str) -> Scene {
    let mut s = Scene::new();
    eval_script(&mut s, Dialect::Pipe, src).expect("script evaluates");
    s
}

/// Signed volume from the triangle soup; positive only if the winding is outward.
fn signed_volume(positions: &[f64], tris: &[u32]) -> f64 {
    let p = |i: u32| {
        let i = i as usize * 3;
        [positions[i], positions[i + 1], positions[i + 2]]
    };
    tris.chunks_exact(3)
        .map(|t| {
            let (a, b, c) = (p(t[0]), p(t[1]), p(t[2]));
            (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0]))
                / 6.0
        })
        .sum()
}

#[test]
fn box_is_y_up_stud_scaled_and_outward_wound() {
    let ex = export_scene(&scene("b = box(2, 4, 6)"), &meshes_only()).expect("export");
    let [lo, hi] = ex.bounds;
    let k = 1.0 / METRES_PER_STUD;
    // Sculta (x=2, y=4, z=6) becomes Roblox (x=2, y=6 up, z=4)
    assert!((hi[0] - lo[0] - 2.0 * k).abs() < 1e-9);
    assert!((hi[1] - lo[1] - 6.0 * k).abs() < 1e-9);
    assert!((hi[2] - lo[2] - 4.0 * k).abs() < 1e-9);
    let m = &ex.meshes[0];
    let vol = signed_volume(&m.positions, &m.triangles);
    assert!((vol - 48.0 * k * k * k).abs() < 1e-6, "volume {vol}");
}

#[test]
fn flat_faces_keep_hard_edges_and_curves_stay_smooth() {
    let ex = export_scene(&scene("b = box(1, 1, 1)"), &meshes_only()).expect("export");
    // A cube corner touches three perpendicular faces: 8 corners x 3 normals = 24 vertices.
    assert_eq!(ex.meshes[0].vertex_count(), 24);
    let ex = export_scene(&scene("c = cyl(0.5, 1)"), &meshes_only()).expect("export");
    let m = &ex.meshes[0];
    // Smoothed side normals are shared, so far fewer vertices than 3 per triangle.
    assert!(m.vertex_count() < m.triangle_count() * 3 / 2);
}

#[test]
fn materials_split_into_meshes_and_ground_works() {
    let s = scene("a = box(1,1,1) | mat(\"red\", color=(1,0,0))\nb = box(1,1,1, at=(0,0,5)) | mat(\"blue\", color=(0,0,1))");
    let ex = export_scene(&s, &Options { ground: true, primitives: false, ..Options::default() }).expect("export");
    assert_eq!(ex.meshes.len(), 2);
    assert!(ex.bounds[0][1].abs() < 1e-12);
    assert_eq!(ex.meshes[0].color, [1.0, 0.0, 0.0]);
}

#[test]
fn budget_warns_and_outputs_are_well_formed() {
    let ex = export_scene(&scene("c = cyl(0.5, 1)"), &Options { max_tris: 10, primitives: false, ..Options::default() }).expect("export");
    assert_eq!(ex.warnings.len(), 1);
    let luau = to_luau(&ex);
    assert!(luau.starts_with("--!strict") && luau.contains("triangles = {"));
    let max_index = ex.meshes[0].vertex_count();
    assert!(to_obj(&ex).contains(&format!("f 1//1 ")) && max_index > 0);
}

#[test]
fn empty_scene_is_an_error() {
    assert!(export_scene(&Scene::new(), &Options::default()).is_err());
}

fn prim_of(src: &str) -> sculta_roblox::Primitive {
    let ex = export_scene(&scene(src), &Options::default()).expect("export");
    assert!(ex.meshes.is_empty(), "expected only primitives, got {} meshes", ex.meshes.len());
    assert_eq!(ex.primitives.len(), 1);
    ex.primitives[0].clone()
}

fn rotation_is_proper(c: &[f64; 12]) -> bool {
    let col = |j: usize| [c[3 + j], c[6 + j], c[9 + j]];
    let dot = |a: [f64; 3], b: [f64; 3]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    let (x, y, z) = (col(0), col(1), col(2));
    let cr = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]];
    (dot(x, x) - 1.0).abs() < 1e-9
        && (dot(y, y) - 1.0).abs() < 1e-9
        && (dot(z, z) - 1.0).abs() < 1e-9
        && dot(x, y).abs() < 1e-9
        && (dot(cr, z) - 1.0).abs() < 1e-9
}

#[test]
fn box_becomes_a_block_part() {
    let p = prim_of("b = box(2, 4, 6, at=(1, 2, 3)) | mat(\"wood_oak\", color=(0.5, 0.3, 0.1))");
    let k = 1.0 / METRES_PER_STUD;
    assert_eq!(p.shape, Shape::Block);
    let mut got = p.size;
    got.sort_by(|a, b| a.partial_cmp(b).expect("finite"));
    for (g, e) in got.iter().zip([2.0 * k, 4.0 * k, 6.0 * k]) {
        assert!((g - e).abs() < 1e-9, "{got:?}");
    }
    // Sculta (1, 2, 3) -> Roblox (1, 3, -2), in studs
    assert!((p.cframe[0] - k).abs() < 1e-9 && (p.cframe[1] - 3.0 * k).abs() < 1e-9 && (p.cframe[2] + 2.0 * k).abs() < 1e-9);
    assert!(rotation_is_proper(&p.cframe));
    assert_eq!(p.rb_material, "WoodPlanks");
}

#[test]
fn rotated_box_keeps_its_orientation() {
    let p = prim_of("b = box(1, 2, 3) | rot(0, 0, 90)");
    assert_eq!(p.shape, Shape::Block);
    assert!(rotation_is_proper(&p.cframe));
    let k = 1.0 / METRES_PER_STUD;
    // A 90 degree turn about Z swaps the X and Y extents.
    let mut s = p.size;
    s.sort_by(|a, b| a.partial_cmp(b).expect("finite"));
    assert!((s[0] - k).abs() < 1e-9 && (s[1] - 2.0 * k).abs() < 1e-9 && (s[2] - 3.0 * k).abs() < 1e-9);
}

#[test]
fn cylinder_becomes_a_cylinder_part_along_its_axis() {
    let p = prim_of("c = cyl(0.5, 2)");
    let k = 1.0 / METRES_PER_STUD;
    assert_eq!(p.shape, Shape::Cylinder);
    assert!((p.size[0] - 2.0 * k).abs() < 1e-9, "length {:?}", p.size);
    assert!((p.size[1] - 1.0 * k).abs() < 1e-6 && (p.size[2] - 1.0 * k).abs() < 1e-6);
    // Sculta's Z axis is Roblox's Y axis, and a Roblox cylinder runs along its local X (the first column).
    let right = [p.cframe[3], p.cframe[6], p.cframe[9]];
    assert!(right[1].abs() > 0.999999, "axis {right:?}");
    assert!(rotation_is_proper(&p.cframe));
    let x = prim_of("c = cyl(0.5, 2, axis=x)");
    assert!(x.cframe[3].abs() > 0.999999);
}

#[test]
fn sphere_becomes_a_ball_part_only_when_asked() {
    // by default a sphere stays a smooth mesh
    let ex = export_scene(&scene("s = sphere(0.5)"), &Options::default()).expect("export");
    assert!(ex.primitives.is_empty() && ex.meshes.len() == 1);
    let ex = export_scene(&scene("s = sphere(0.5)"), &Options { balls: true, ..Options::default() }).expect("export");
    assert!(ex.meshes.is_empty() && ex.primitives.len() == 1);
    let p = ex.primitives[0].clone();
    let k = 1.0 / METRES_PER_STUD;
    assert_eq!(p.shape, Shape::Ball);
    assert!((p.size[0] - 1.0 * k).abs() < 0.03 * k, "{:?}", p.size);
}

#[test]
fn modified_shapes_stay_meshes() {
    for src in [
        "b = box(2, 2, 2) | bevel(vertical, 0.1)",
        "c = cyl(1, 1) | cut(cyl(0.3, 2))",
        "b = box(2, 2, 2) | cut(box(1, 1, 3))",
        "c = cone(1, 0.2, 2)",
        "t = torus(1, 0.2)",
    ] {
        let ex = export_scene(&scene(src), &Options::default()).expect("export");
        assert!(ex.primitives.is_empty(), "{src} was wrongly turned into a Part");
        assert_eq!(ex.meshes.len(), 1, "{src}");
    }
}

#[test]
fn ground_moves_primitives_and_outputs_are_well_formed() {
    let s = scene("a = box(1, 1, 1, at=(0, 0, 4)) | mat(\"l\", color=(1, 0, 0), emissive=(1, 0, 0))\nb = cyl(0.2, 1) | mat(\"m\", color=(0, 1, 0), metallic=1)");
    let ex = export_scene(&s, &Options { ground: true, ..Options::default() }).expect("export");
    assert_eq!(ex.primitives.len(), 2);
    assert!(ex.bounds[0][1].abs() < 1e-9);
    // the lowest primitive sits on Y = 0: centre Y minus half its vertical extent
    let b = ex.primitives.iter().find(|p| p.name == "b").expect("b");
    assert!((b.cframe[1] - 0.5 / METRES_PER_STUD).abs() < 1e-9);
    assert_eq!(ex.primitives.iter().find(|p| p.name == "a").expect("a").rb_material, "Neon");
    assert_eq!(b.rb_material, "Metal");
    let luau = to_luau(&ex);
    assert!(luau.contains("primitives = {") && luau.contains("shape = \"Cylinder\""));
    let xml = to_rbxmx(&ex, "T");
    assert_eq!(xml.matches("<Item ").count(), xml.matches("</Item>").count());
    assert!(xml.contains("<token name=\"shape\">2</token>") && xml.contains("<token name=\"Material\">288</token>"));
    assert!(xml.starts_with("<roblox version=\"4\">") && xml.trim_end().ends_with("</roblox>"));
}

#[test]
fn cam_markers_become_waypoints_not_geometry() {
    let s = scene(
        "floor = box(10, 10, 0.2)\ncam_2 = box(0.05, 0.05, 0.05, at=(2, 0, 1.6))\ncam_1 = box(0.05, 0.05, 0.05, at=(0, -3, 1.6))\ncam_10 = box(0.05, 0.05, 0.05, at=(5, 5, 1.6))",
    );
    let ex = export_scene(&s, &Options { ground: true, ..Options::default() }).expect("export");
    let k = 1.0 / METRES_PER_STUD;
    assert_eq!(ex.primitives.len() + ex.meshes.len(), 1, "markers are not geometry");
    assert_eq!(ex.cam_points.len(), 3);
    // numeric order (1, 2, 10), and Sculta (x, y, z) becomes Roblox (x, z, -y), grounded on the floor's bottom (-0.1 m)
    assert!((ex.cam_points[0][0]).abs() < 1e-9 && (ex.cam_points[0][2] - 3.0 * k).abs() < 1e-9);
    assert!((ex.cam_points[0][1] - (1.6 + 0.1) * k).abs() < 1e-6, "{:?}", ex.cam_points[0]);
    assert!((ex.cam_points[1][0] - 2.0 * k).abs() < 1e-9);
    assert!((ex.cam_points[2][0] - 5.0 * k).abs() < 1e-9);
    let luau = to_luau(&ex);
    assert!(luau.contains("camera = {"));
    let xml = to_rbxmx(&ex, "T");
    assert!(xml.contains("<string name=\"Name\">cam_3</string>"));
    assert_eq!(xml.matches("<Item ").count(), xml.matches("</Item>").count());
}
