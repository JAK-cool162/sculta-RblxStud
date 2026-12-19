use sculta_core::import::{read_glb_bytes_with_opts, read_obj_bytes};
use sculta_core::math::Vec3;
use sculta_core::primitives::{make_box, make_cylinder};
use sculta_core::{Material, Unit};
use sculta_roblox::prepare::{prepare, Options, Severity, Source, UnitMode};
use sculta_roblox::request::Params;
use sculta_roblox::{build, emit, mcp};
use serde_json::{json, Value};
use std::io::Write;
use std::process::{Command, Stdio};

fn script(src: &str) -> Source {
    Source::from_script(src, "test").expect("script evaluates")
}

#[test]
fn studs_y_up_and_grounding() {
    // Sculta (x=4, y=2, z=6) → Roblox size (4, 6, 2) with the part resting on y=0.
    let p = prepare(&script("a = box(4, 2, 6)"), &Options::default()).unwrap();
    assert_eq!(p.parts.len(), 1);
    let part = &p.parts[0];
    for (got, want) in part.size.iter().zip([4.0, 6.0, 2.0]) {
        assert!((got - want).abs() < 1e-6, "size {:?}", part.size);
    }
    assert!((part.position[1] - 3.0).abs() < 1e-6, "grounded centre y");
    assert_eq!(part.primitive, Some("Block"));
    assert_eq!(part.collision, "Box");
}

#[test]
fn physical_units_convert_to_studs() {
    let opts = Options {
        unit: Some(UnitMode::parse("m").unwrap()),
        ..Options::default()
    };
    let p = prepare(&script("a = box(0.28, 0.56, 0.28)"), &opts).unwrap();
    for (got, want) in p.parts[0].size.iter().zip([1.0, 1.0, 2.0]) {
        assert!((got - want).abs() < 1e-6, "size {:?}", p.parts[0].size);
    }
}

#[test]
fn materials_split_into_separate_parts() {
    let mut m = make_box(2.0, 2.0, 2.0, 0);
    m.assign_material(
        Material {
            name: "red".into(),
            color: [1.0, 0.0, 0.0, 1.0],
            ..Material::default()
        },
        None,
    );
    m.assign_material(
        Material {
            name: "blue".into(),
            color: [0.0, 0.0, 1.0, 1.0],
            ..Material::default()
        },
        Some("top"),
    );
    let src = Source {
        label: "t".into(),
        parts: vec![("crate".into(), m)],
        scene_unit: Unit::Meter,
        default_unit: UnitMode::Stud,
        y_up: false,
    };
    let p = prepare(&src, &Options::default()).unwrap();
    assert_eq!(
        p.parts.len(),
        2,
        "one MeshPart per material: {:?}",
        p.parts.iter().map(|x| &x.name).collect::<Vec<_>>()
    );
    assert!(p.parts.iter().any(|x| x.name.contains("blue")));
    assert_eq!(p.total_tris, 12);
}

#[test]
fn budget_error_and_fit() {
    let src = Source {
        label: "t".into(),
        parts: vec![("pipe".into(), make_cylinder(2.0, 6.0, 64, 0))],
        scene_unit: Unit::Meter,
        default_unit: UnitMode::Stud,
        y_up: false,
    };
    let strict = Options {
        max_tris: 100,
        ..Options::default()
    };
    let p = prepare(&src, &strict).unwrap();
    assert!(p
        .issues
        .iter()
        .any(|i| i.code == "TRI_BUDGET" && i.severity == Severity::Error));

    let fit = Options {
        max_tris: 100,
        fit: true,
        ..Options::default()
    };
    let p = prepare(&src, &fit).unwrap();
    assert_eq!(p.error_count(), 0, "{:?}", p.issues);
    assert!(p.total_tris <= 100);
}

#[test]
fn extent_error() {
    let p = prepare(&script("a = box(3000, 4, 4)"), &Options::default()).unwrap();
    assert!(p.issues.iter().any(|i| i.code == "EXTENT"));
}

#[test]
fn glb_and_obj_roundtrip_through_core_importers() {
    let src = Source {
        label: "t".into(),
        parts: vec![("pipe".into(), make_cylinder(2.0, 6.0, 16, 0))],
        scene_unit: Unit::Meter,
        default_unit: UnitMode::Stud,
        y_up: false,
    };
    let p = prepare(&src, &Options::default()).unwrap();
    let part = &p.parts[0];

    let glb = emit::glb_bytes(part);
    let m = read_glb_bytes_with_opts(&glb, None).expect("glb imports");
    assert_eq!(
        m.faces.iter().map(|f| f.verts.len() - 2).sum::<usize>(),
        part.tris
    );
    let bb = m.aabb();
    let size = bb.max - bb.min;
    let longest = size.x.max(size.y).max(size.z);
    assert!(
        (longest - 6.0 * 0.28).abs() < 1e-3,
        "glb is in metres, got {longest}"
    );

    let obj = emit::obj_bytes(part);
    let o = read_obj_bytes(&obj).expect("obj imports");
    assert_eq!(o.faces.len(), part.tris);
    let ob = o.aabb();
    assert!(
        (ob.max.y - ob.min.y - 6.0).abs() < 1e-3,
        "obj is Y-up studs"
    );
    let _ = Vec3::ZERO;
}

#[test]
fn write_all_outputs_and_luau_shape() {
    let dir = std::path::PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("roblox_outputs");
    let _ = std::fs::remove_dir_all(&dir);
    let req = Params {
        code: Some("w = box(4,4,1)\npost = cyl(0.5, 5, z0=1)".into()),
        out_dir: Some(dir.display().to_string()),
        formats: Some("all".into()),
        want_preview: true,
        size: Some(256),
        ..Params::default()
    }
    .into_request(&[])
    .unwrap();
    let report = build(req).unwrap();
    for f in [
        "manifest.json",
        "preview.png",
        "model.luau",
        "post.obj",
        "post.glb",
    ] {
        assert!(dir.join(f).exists(), "missing {f}: {:?}", report.files);
    }
    assert!(
        !dir.join("w.obj").exists(),
        "exact boxes are plain Parts, not meshes"
    );
    let luau = std::fs::read_to_string(dir.join("model.luau")).unwrap();
    assert!(luau.contains("kind = \"Block\"") && luau.contains("PivotOffset"));
    let m: Value =
        serde_json::from_str(&std::fs::read_to_string(dir.join("manifest.json")).unwrap()).unwrap();
    assert_eq!(m["totals"]["parts"], 2);
    let png = std::fs::read(dir.join("preview.png")).unwrap();
    assert_eq!(&png[..4], b"\x89PNG");
}

#[test]
fn path_roots_are_enforced() {
    let root = std::path::PathBuf::from(env!("CARGO_TARGET_TMPDIR"));
    let bad = Params {
        code: Some("a = box(1,1,1)".into()),
        out_dir: Some("/etc/x".into()),
        ..Params::default()
    };
    assert!(bad.into_request(std::slice::from_ref(&root)).is_err());
    let dotdot = Params {
        code: Some("a = box(1,1,1)".into()),
        out_dir: Some(format!("{}/../x", root.display())),
        ..Params::default()
    };
    assert!(dotdot.into_request(&[root]).is_err());
}

#[test]
fn mcp_roundtrip() {
    let init = mcp::handle_jsonrpc_request_with_roots(
        r#"{"jsonrpc":"2.0","id":1,"method":"initialize"}"#,
        &[],
    )
    .unwrap();
    assert!(init.contains("sculta-roblox"));
    let list: Value = serde_json::from_str(
        &mcp::handle_jsonrpc_request_with_roots(
            r#"{"jsonrpc":"2.0","id":2,"method":"tools/list"}"#,
            &[],
        )
        .unwrap(),
    )
    .unwrap();
    assert_eq!(list["result"]["tools"].as_array().unwrap().len(), 3);
    let call = json!({"jsonrpc":"2.0","id":3,"method":"tools/call","params":{
        "name":"roblox_build","arguments":{"code":"a = cyl(1, 3)","size":128}}});
    let resp: Value = serde_json::from_str(
        &mcp::handle_jsonrpc_request_with_roots(&call.to_string(), &[]).unwrap(),
    )
    .unwrap();
    assert_eq!(resp["result"]["isError"], false, "{resp}");
    let content = resp["result"]["content"].as_array().unwrap();
    assert!(content[0]["text"].as_str().unwrap().starts_with("OK"));
    assert_eq!(content[1]["type"], "image");
    let err = mcp::handle_jsonrpc_request_with_roots(
        r#"{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"roblox_check","arguments":{}}}"#,
        &[],
    )
    .unwrap();
    assert!(err.contains("\"isError\":true"));
}

#[test]
fn cli_exit_codes() {
    let bin = env!("CARGO_BIN_EXE_sculta-roblox");
    let run = |args: &[&str], stdin: &str| {
        let mut c = Command::new(bin)
            .args(args)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .unwrap();
        c.stdin.take().unwrap().write_all(stdin.as_bytes()).unwrap();
        c.wait_with_output().unwrap()
    };
    let ok = run(&["check", "-"], "a = box(2,2,2)");
    assert_eq!(ok.status.code(), Some(0));
    let over = run(
        &["check", "-", "--max-tris", "20"],
        "a = cyl(1, 3, segs=32)",
    );
    assert_eq!(
        over.status.code(),
        Some(3),
        "{}",
        String::from_utf8_lossy(&over.stdout)
    );
    let usage = run(&["check", "-", "--unit", "parsec"], "a = box(1,1,1)");
    assert_eq!(usage.status.code(), Some(2));
    let no_out = run(&["build", "-"], "a = box(1,1,1)");
    assert_eq!(no_out.status.code(), Some(2));
}
