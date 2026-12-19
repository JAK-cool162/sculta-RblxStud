//! Roblox export for Sculta scenes.
//!
//! Converts every named part (and instance) of a [`Scene`] into triangle meshes in Roblox's
//! conventions and writes them as
//!
//! * a **Luau data module** (`return { parts = { { name, color, v, n, t, .. } } }`) that a loader
//!   such as `roblox/loader.lx` turns into `EditableMesh`es, and
//! * a Wavefront **.obj** (with normals) for Studio's 3D Importer.
//!
//! Conventions: Sculta is Z-up, right-handed, metres by default. Roblox is Y-up, right-handed,
//! and 1 stud = 0.28 m. The mapping is `(x, y, z) -> (x, z, -y)`, which preserves handedness
//! and therefore triangle winding.

use sculta_core::{PolyMesh, Scene};
use std::fmt::Write as _;

/// Metres in one Roblox stud.
pub const METRES_PER_STUD: f64 = 0.28;

#[derive(Debug, Clone)]
pub struct Options {
    /// Studs per metre of Sculta geometry (after the scene's unit is converted to metres).
    pub studs_per_metre: f64,
    /// Faces whose normals differ by less than this many degrees share smooth vertex normals.
    pub smooth_deg: f64,
    /// Translate so the lowest point of the whole model sits at Y = 0.
    pub ground: bool,
    /// Triangle budget per output mesh. Exceeding it produces a warning, not an error.
    pub max_tris: usize,
}

impl Default for Options {
    fn default() -> Self {
        Self {
            studs_per_metre: 1.0 / METRES_PER_STUD,
            smooth_deg: 30.0,
            ground: false,
            max_tris: 20_000,
        }
    }
}

/// One renderable mesh: a single material of a single Sculta part.
#[derive(Debug, Clone)]
pub struct RobloxMesh {
    pub name: String,
    pub material: String,
    /// sRGB 0..=1.
    pub color: [f32; 3],
    pub alpha: f32,
    pub metallic: f32,
    pub roughness: f32,
    /// Flat `x, y, z` triples in studs, Y-up.
    pub positions: Vec<f64>,
    /// Flat unit normals, same length as `positions`.
    pub normals: Vec<f64>,
    /// Flat 0-based triangle corner indices into the vertices.
    pub triangles: Vec<u32>,
}

impl RobloxMesh {
    pub fn vertex_count(&self) -> usize {
        self.positions.len() / 3
    }
    pub fn triangle_count(&self) -> usize {
        self.triangles.len() / 3
    }
}

#[derive(Debug, Clone, Default)]
pub struct Export {
    pub meshes: Vec<RobloxMesh>,
    pub warnings: Vec<String>,
    /// Axis-aligned bounds in studs, `[min, max]`, Y-up.
    pub bounds: [[f64; 3]; 2],
}

type V3 = [f64; 3];

fn sub(a: V3, b: V3) -> V3 {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
fn cross(a: V3, b: V3) -> V3 {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
fn dot(a: V3, b: V3) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
fn norm(a: V3) -> V3 {
    let l = dot(a, a).sqrt();
    if l < 1e-300 {
        [0.0, 1.0, 0.0]
    } else {
        [a[0] / l, a[1] / l, a[2] / l]
    }
}

/// Sculta (Z-up) to Roblox (Y-up), both right-handed.
fn to_roblox(p: V3) -> V3 {
    [p[0], p[2], -p[1]]
}

/// Convert a scene. Fails if the scene has no parts.
pub fn export_scene(scene: &Scene, opts: &Options) -> Result<Export, String> {
    let parts = scene.collect_scene_meshes().map_err(|e| e.to_string())?;
    let k = scene.unit.meters_per_unit() * opts.studs_per_metre;
    let cos_limit = opts.smooth_deg.to_radians().cos();
    let mut out = Export::default();
    for (name, mesh) in &parts {
        convert_part(name, mesh, k, cos_limit, &mut out);
    }
    if out.meshes.is_empty() {
        return Err("scene has no triangles to export".into());
    }
    let mut lo = [f64::INFINITY; 3];
    let mut hi = [f64::NEG_INFINITY; 3];
    for m in &out.meshes {
        for p in m.positions.chunks_exact(3) {
            for i in 0..3 {
                lo[i] = lo[i].min(p[i]);
                hi[i] = hi[i].max(p[i]);
            }
        }
    }
    if opts.ground {
        let dy = -lo[1];
        for m in &mut out.meshes {
            for p in m.positions.chunks_exact_mut(3) {
                p[1] += dy;
            }
        }
        lo[1] += dy;
        hi[1] += dy;
    }
    out.bounds = [lo, hi];
    for m in &out.meshes {
        if m.triangle_count() > opts.max_tris {
            out.warnings.push(format!(
                "{}: {} triangles exceeds the {} budget; decimate it with `| decimate(0.5)` before export",
                m.name,
                m.triangle_count(),
                opts.max_tris
            ));
        }
    }
    Ok(out)
}

fn convert_part(
    name: &str,
    mesh: &PolyMesh,
    k: f64,
    cos_limit: f64,
    out: &mut Export,
) {
    // Triangles in Roblox space, grouped by material id, with one geometric normal each.
    let pos: Vec<V3> = mesh
        .verts
        .iter()
        .map(|v| {
            let p = to_roblox([v.x * k, v.y * k, v.z * k]);
            p
        })
        .collect();
    struct Tri {
        c: [usize; 3],
        n: V3,
        mat: u16,
    }
    let mut tris: Vec<Tri> = Vec::new();
    for (fi, face) in mesh.faces.iter().enumerate() {
        for t in mesh.triangulate_face(fi) {
            let (a, b, c) = (pos[t[0]], pos[t[1]], pos[t[2]]);
            let n = cross(sub(b, a), sub(c, a));
            if dot(n, n) < 1e-24 {
                continue; // degenerate sliver
            }
            tris.push(Tri {
                c: t,
                n: norm(n),
                mat: face.mat_id,
            });
        }
    }
    // Incident triangle normals per source vertex, for angle-limited smoothing.
    let mut incident: Vec<Vec<usize>> = vec![Vec::new(); pos.len()];
    for (ti, t) in tris.iter().enumerate() {
        for &v in &t.c {
            incident[v].push(ti);
        }
    }
    let mut mats: Vec<u16> = tris.iter().map(|t| t.mat).collect();
    mats.sort_unstable();
    mats.dedup();
    for mat_id in &mats {
        let m = mesh.materials.get(*mat_id as usize);
        let (material, color, alpha, metallic, roughness) = match m {
            Some(m) => (
                m.name.clone(),
                [m.color[0], m.color[1], m.color[2]],
                m.color[3],
                m.metallic,
                m.roughness,
            ),
            None => ("default".to_string(), [0.8, 0.8, 0.8], 1.0, 0.0, 0.6),
        };
        let mesh_name = if mats.len() > 1 {
            format!("{name}.{material}")
        } else {
            name.to_string()
        };
        let mut rm = RobloxMesh {
            name: mesh_name,
            material,
            color,
            alpha,
            metallic,
            roughness,
            positions: Vec::new(),
            normals: Vec::new(),
            triangles: Vec::new(),
        };
        // (source vertex, quantised smoothed normal) -> output vertex
        let mut seen: std::collections::HashMap<(usize, [i32; 3]), u32> =
            std::collections::HashMap::new();
        for t in tris.iter().filter(|t| t.mat == *mat_id) {
            for &v in &t.c {
                let mut acc = [0.0; 3];
                for &ot in &incident[v] {
                    let o = &tris[ot];
                    if dot(o.n, t.n) >= cos_limit {
                        acc = [acc[0] + o.n[0], acc[1] + o.n[1], acc[2] + o.n[2]];
                    }
                }
                let n = norm(acc);
                let key = (
                    v,
                    [
                        (n[0] * 1e4).round() as i32,
                        (n[1] * 1e4).round() as i32,
                        (n[2] * 1e4).round() as i32,
                    ],
                );
                let idx = *seen.entry(key).or_insert_with(|| {
                    let i = (rm.positions.len() / 3) as u32;
                    rm.positions.extend_from_slice(&pos[v]);
                    rm.normals.extend_from_slice(&n);
                    i
                });
                rm.triangles.push(idx);
            }
        }
        out.meshes.push(rm);
    }
}

fn num(x: f64) -> String {
    // 4 decimals is 0.0001 stud, far below anything Roblox can show; trims trailing zeros.
    let s = format!("{x:.4}");
    let s = s.trim_end_matches('0').trim_end_matches('.');
    if s.is_empty() || s == "-0" {
        "0".into()
    } else {
        s.into()
    }
}

fn luau_str(s: &str) -> String {
    let mut o = String::from("\"");
    for ch in s.chars() {
        match ch {
            '"' => o.push_str("\\\""),
            '\\' => o.push_str("\\\\"),
            '\n' => o.push_str("\\n"),
            c if (c as u32) < 0x20 => {
                let _ = write!(o, "\\{}", c as u32);
            }
            c => o.push(c),
        }
    }
    o.push('"');
    o
}

fn flat_nums(out: &mut String, xs: &[f64], per_line: usize) {
    for (i, x) in xs.iter().enumerate() {
        if i % per_line == 0 {
            out.push_str("\n\t\t\t");
        }
        out.push_str(&num(*x));
        out.push(',');
        if i % per_line != per_line - 1 {
            out.push(' ');
        }
    }
}

/// Write the Luau data module. Indices are **1-based** (Luau convention); positions are studs.
pub fn to_luau(ex: &Export) -> String {
    let mut o = String::new();
    o.push_str("--!strict\n-- Generated by sculta-roblox. Do not edit.\n-- Y-up, studs, triangle indices are 1-based.\n");
    o.push_str("return {\n");
    let _ = writeln!(
        o,
        "\tbounds = {{ min = {{ {}, {}, {} }}, max = {{ {}, {}, {} }} }},",
        num(ex.bounds[0][0]),
        num(ex.bounds[0][1]),
        num(ex.bounds[0][2]),
        num(ex.bounds[1][0]),
        num(ex.bounds[1][1]),
        num(ex.bounds[1][2])
    );
    o.push_str("\tparts = {\n");
    for m in &ex.meshes {
        o.push_str("\t\t{\n");
        let _ = writeln!(o, "\t\t\tname = {},", luau_str(&m.name));
        let _ = writeln!(o, "\t\t\tmaterial = {},", luau_str(&m.material));
        let _ = writeln!(
            o,
            "\t\t\tcolor = {{ {}, {}, {} }},",
            num(m.color[0] as f64),
            num(m.color[1] as f64),
            num(m.color[2] as f64)
        );
        let _ = writeln!(o, "\t\t\talpha = {},", num(m.alpha as f64));
        let _ = writeln!(o, "\t\t\tmetallic = {},", num(m.metallic as f64));
        let _ = writeln!(o, "\t\t\troughness = {},", num(m.roughness as f64));
        o.push_str("\t\t\tvertices = {");
        flat_nums(&mut o, &m.positions, 9);
        o.push_str("\n\t\t\t},\n\t\t\tnormals = {");
        let nn: Vec<f64> = m.normals.clone();
        flat_nums(&mut o, &nn, 9);
        o.push_str("\n\t\t\t},\n\t\t\ttriangles = {");
        let tri: Vec<f64> = m.triangles.iter().map(|&i| (i + 1) as f64).collect();
        flat_nums(&mut o, &tri, 15);
        o.push_str("\n\t\t\t},\n\t\t},\n");
    }
    o.push_str("\t},\n}\n");
    o
}

/// Write a Wavefront OBJ with normals, one object per mesh. Indices are global and 1-based.
pub fn to_obj(ex: &Export) -> String {
    let mut o = String::from("# Generated by sculta-roblox (Y-up, studs)\n");
    let mut base = 1usize;
    for m in &ex.meshes {
        let _ = writeln!(o, "o {}", m.name.replace(char::is_whitespace, "_"));
        for p in m.positions.chunks_exact(3) {
            let _ = writeln!(o, "v {} {} {}", num(p[0]), num(p[1]), num(p[2]));
        }
        for n in m.normals.chunks_exact(3) {
            let _ = writeln!(o, "vn {:.5} {:.5} {:.5}", n[0], n[1], n[2]);
        }
        for t in m.triangles.chunks_exact(3) {
            let (a, b, c) = (
                base + t[0] as usize,
                base + t[1] as usize,
                base + t[2] as usize,
            );
            let _ = writeln!(o, "f {a}//{a} {b}//{b} {c}//{c}");
        }
        base += m.vertex_count();
    }
    o
}
