use sculta_core::Scene;
use sculta_lang::{eval_script, Dialect};
use sculta_roblox::{export_scene, to_luau, to_obj, Options, METRES_PER_STUD};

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
    let ex = export_scene(&scene("b = box(2, 4, 6)"), &Options::default()).expect("export");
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
    let ex = export_scene(&scene("b = box(1, 1, 1)"), &Options::default()).expect("export");
    // A cube corner touches three perpendicular faces: 8 corners x 3 normals = 24 vertices.
    assert_eq!(ex.meshes[0].vertex_count(), 24);
    let ex = export_scene(&scene("c = cyl(0.5, 1)"), &Options::default()).expect("export");
    let m = &ex.meshes[0];
    // Smoothed side normals are shared, so far fewer vertices than 3 per triangle.
    assert!(m.vertex_count() < m.triangle_count() * 3 / 2);
}

#[test]
fn materials_split_into_meshes_and_ground_works() {
    let s = scene("a = box(1,1,1) | mat(\"red\", color=(1,0,0))\nb = box(1,1,1, at=(0,0,5)) | mat(\"blue\", color=(0,0,1))");
    let ex = export_scene(&s, &Options { ground: true, ..Options::default() }).expect("export");
    assert_eq!(ex.meshes.len(), 2);
    assert!(ex.bounds[0][1].abs() < 1e-12);
    assert_eq!(ex.meshes[0].color, [1.0, 0.0, 0.0]);
}

#[test]
fn budget_warns_and_outputs_are_well_formed() {
    let ex = export_scene(&scene("c = cyl(0.5, 1)"), &Options { max_tris: 10, ..Options::default() }).expect("export");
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
