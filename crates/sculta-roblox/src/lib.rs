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
    /// Export boxes and cylinders as native Roblox Parts instead of meshes.
    pub primitives: bool,
    /// Also export exact spheres as `Ball` Parts. Off by default: spheres stay smooth meshes.
    pub balls: bool,
}

impl Default for Options {
    fn default() -> Self {
        Self {
            studs_per_metre: 1.0 / METRES_PER_STUD,
            smooth_deg: 30.0,
            ground: false,
            max_tris: 20_000,
            primitives: true,
            balls: false,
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
    /// Roblox `Enum.Material` name chosen from the Sculta material.
    pub rb_material: &'static str,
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

/// Roblox `Part.Shape` values this exporter can produce.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Shape {
    Block,
    /// Roblox cylinders run along the part's local X axis.
    Cylinder,
    Ball,
}

impl Shape {
    pub fn name(self) -> &'static str {
        match self {
            Shape::Block => "Block",
            Shape::Cylinder => "Cylinder",
            Shape::Ball => "Ball",
        }
    }
    /// `Enum.PartType` value as stored in `.rbxmx`.
    pub fn token(self) -> u8 {
        match self {
            Shape::Ball => 0,
            Shape::Block => 1,
            Shape::Cylinder => 2,
        }
    }
}

/// A native Roblox `Part` recovered from a primitive-shaped Sculta part.
#[derive(Debug, Clone)]
pub struct Primitive {
    pub name: String,
    pub material: String,
    pub shape: Shape,
    /// `Part.Size` in studs (Cylinder: length along X, then diameter twice).
    pub size: [f64; 3],
    /// `CFrame.new` arguments: position `x, y, z` then rotation `R00, R01, R02, R10, ..., R22`
    /// (row-major; the columns are the part's right, up and back axes).
    pub cframe: [f64; 12],
    pub color: [f32; 3],
    pub alpha: f32,
    pub rb_material: &'static str,
}

#[derive(Debug, Clone, Default)]
pub struct Export {
    pub meshes: Vec<RobloxMesh>,
    pub primitives: Vec<Primitive>,
    /// Camera waypoints from parts named `cam_1`, `cam_2`, ... (studs, Y-up). Those parts are not exported
    /// as geometry; the Cam Showcase plugin tool walks them in order.
    pub cam_points: Vec<[f64; 3]>,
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
    let mut out = Export {
        bounds: [[f64::INFINITY; 3], [f64::NEG_INFINITY; 3]],
        ..Export::default()
    };
    let mut cams: Vec<(u64, [f64; 3])> = Vec::new();
    for (name, mesh) in &parts {
        if let Some(n) = name.strip_prefix("cam_").and_then(|d| d.parse::<u64>().ok()) {
            if mesh.verts.is_empty() {
                continue;
            }
            let (mut lo, mut hi) = ([f64::INFINITY; 3], [f64::NEG_INFINITY; 3]);
            for v in &mesh.verts {
                let p = [v.x, v.y, v.z];
                for i in 0..3 {
                    lo[i] = lo[i].min(p[i]);
                    hi[i] = hi[i].max(p[i]);
                }
            }
            let c = to_roblox([
                (lo[0] + hi[0]) / 2.0 * k,
                (lo[1] + hi[1]) / 2.0 * k,
                (lo[2] + hi[2]) / 2.0 * k,
            ]);
            cams.push((n, c));
            continue;
        }
        convert_part(name, mesh, k, cos_limit, opts.primitives, opts.balls, &mut out);
    }
    cams.sort_by_key(|c| c.0);
    out.cam_points = cams.into_iter().map(|c| c.1).collect();
    if out.meshes.is_empty() && out.primitives.is_empty() {
        return Err("scene has no triangles to export".into());
    }
    let mut lo = out.bounds[0];
    let mut hi = out.bounds[1];
    if opts.ground {
        let dy = -lo[1];
        for m in &mut out.meshes {
            for p in m.positions.chunks_exact_mut(3) {
                p[1] += dy;
            }
        }
        for p in &mut out.primitives {
            p.cframe[1] += dy;
        }
        for c in &mut out.cam_points {
            c[1] += dy;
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
    primitives: bool,
    balls: bool,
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
    for p in &pos {
        for i in 0..3 {
            out.bounds[0][i] = out.bounds[0][i].min(p[i]);
            out.bounds[1][i] = out.bounds[1][i].max(p[i]);
        }
    }
    if primitives {
        if let Some(prim) = detect_primitive(name, mesh, &pos, balls) {
            out.primitives.push(prim);
            return;
        }
    }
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
        let (material, color, alpha, metallic, roughness, rb_material) = match m {
            Some(m) => (
                m.name.clone(),
                [m.color[0], m.color[1], m.color[2]],
                m.color[3],
                m.metallic,
                m.roughness,
                roblox_material(&m.name, m.metallic, m.emissive, m.color[3]),
            ),
            None => ("default".to_string(), [0.8, 0.8, 0.8], 1.0, 0.0, 0.6, "SmoothPlastic"),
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
            rb_material,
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

/// Pick a Roblox `Enum.Material` from a Sculta material: emissive -> Neon, transparent glass -> Glass,
/// then name hints (wood, concrete, brick, fabric, ...), then metallic -> Metal, else SmoothPlastic.
pub fn roblox_material(name: &str, metallic: f32, emissive: [f32; 3], alpha: f32) -> &'static str {
    let n = name.to_ascii_lowercase();
    let has = |words: &[&str]| words.iter().any(|w| n.contains(w));
    if emissive.iter().any(|&e| e > 0.05) {
        "Neon"
    } else if has(&["glass"]) || (alpha < 0.9 && metallic < 0.5) {
        "Glass"
    } else if has(&["wood", "oak", "pine", "walnut", "timber", "plank", "door"]) {
        "WoodPlanks"
    } else if has(&["concrete", "cement"]) {
        "Concrete"
    } else if has(&["brick"]) {
        "Brick"
    } else if has(&["fabric", "rug", "sheet", "blanket", "cloth", "carpet"]) {
        "Fabric"
    } else if has(&["rubber", "tyre", "tire"]) {
        "SmoothPlastic"
    } else if has(&["slate", "roof"]) {
        "Slate"
    } else if has(&["tile", "porcelain", "marble"]) {
        "Marble"
    } else if metallic > 0.5 {
        "Metal"
    } else {
        "SmoothPlastic"
    }
}

/// `Enum.Material` value as stored in `.rbxmx`.
pub fn material_token(name: &str) -> u32 {
    match name {
        "Plastic" => 256,
        "SmoothPlastic" => 272,
        "Neon" => 288,
        "Wood" => 512,
        "WoodPlanks" => 528,
        "Marble" => 784,
        "Slate" => 800,
        "Concrete" => 816,
        "Granite" => 832,
        "Brick" => 848,
        "Metal" => 1088,
        "Fabric" => 1312,
        "Glass" => 1568,
        _ => 256,
    }
}

fn len(a: V3) -> f64 {
    dot(a, a).sqrt()
}
fn add(a: V3, b: V3) -> V3 {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}
fn scale(a: V3, k: f64) -> V3 {
    [a[0] * k, a[1] * k, a[2] * k]
}

/// Row-major 3x3 from three column vectors, flattened as `R00 R01 R02 R10 ..`.
fn rows(right: V3, up: V3, back: V3) -> [f64; 9] {
    [
        right[0], up[0], back[0], right[1], up[1], back[1], right[2], up[2], back[2],
    ]
}

fn cframe(pos: V3, r: [f64; 9]) -> [f64; 12] {
    let mut c = [0.0; 12];
    c[..3].copy_from_slice(&pos);
    c[3..].copy_from_slice(&r);
    c
}

/// Recognise a part that is exactly a box, a cylinder, or a sphere (any orientation) and describe it as
/// a native Roblox Part. Anything bevelled, cut, scaled non-uniformly, or multi-material stays a mesh.
fn detect_primitive(name: &str, mesh: &PolyMesh, pos: &[V3], balls: bool) -> Option<Primitive> {
    let mat0 = mesh.faces.first()?.mat_id;
    if mesh.faces.iter().any(|f| f.mat_id != mat0) {
        return None;
    }
    let (shape, size, cf) = detect_box(mesh, pos)
        .or_else(|| detect_cylinder(mesh, pos))
        .or_else(|| if balls { detect_sphere(mesh, pos) } else { None })?;
    let (material, color, alpha, rb_material) = match mesh.materials.get(mat0 as usize) {
        Some(m) => (
            m.name.clone(),
            [m.color[0], m.color[1], m.color[2]],
            m.color[3],
            roblox_material(&m.name, m.metallic, m.emissive, m.color[3]),
        ),
        None => ("default".to_string(), [0.8, 0.8, 0.8], 1.0, "SmoothPlastic"),
    };
    Some(Primitive {
        name: name.to_string(),
        material,
        shape,
        size,
        cframe: cf,
        color,
        alpha,
        rb_material,
    })
}

type Detected = (Shape, [f64; 3], [f64; 12]);

fn detect_box(mesh: &PolyMesh, pos: &[V3]) -> Option<Detected> {
    if pos.len() != 8 || mesh.faces.len() != 6 || mesh.faces.iter().any(|f| f.verts.len() != 4) {
        return None;
    }
    let p = pos[0];
    // Neighbours of vertex 0 along face edges.
    let mut nb: Vec<usize> = Vec::new();
    for f in &mesh.faces {
        let n = f.verts.len();
        if let Some(i) = f.verts.iter().position(|&v| v == 0) {
            for j in [f.verts[(i + 1) % n], f.verts[(i + n - 1) % n]] {
                if !nb.contains(&j) {
                    nb.push(j);
                }
            }
        }
    }
    if nb.len() != 3 {
        return None;
    }
    let e: Vec<V3> = nb.iter().map(|&j| sub(pos[j], p)).collect();
    let l: Vec<f64> = e.iter().map(|v| len(*v)).collect();
    let scale_ref = l.iter().cloned().fold(0.0, f64::max);
    if l.iter().any(|&x| x < 1e-9 * scale_ref.max(1.0)) {
        return None;
    }
    let tol = 1e-5;
    for (i, j) in [(0, 1), (0, 2), (1, 2)] {
        if dot(e[i], e[j]).abs() > tol * l[i] * l[j] {
            return None;
        }
    }
    // Every vertex must be p + {0,1}e0 + {0,1}e1 + {0,1}e2, each corner once.
    let mut seen = [false; 8];
    for v in pos {
        let w = sub(*v, p);
        let mut code = 0usize;
        for i in 0..3 {
            let c = dot(w, e[i]) / (l[i] * l[i]);
            if c.abs() < 1e-5 {
            } else if (c - 1.0).abs() < 1e-5 {
                code |= 1 << i;
            } else {
                return None;
            }
        }
        if seen[code] {
            return None;
        }
        seen[code] = true;
    }
    let u: Vec<V3> = e.iter().zip(&l).map(|(v, l)| scale(*v, 1.0 / l)).collect();
    let mut back = u[2];
    if dot(cross(u[0], u[1]), back) < 0.0 {
        back = scale(back, -1.0);
    }
    let centre = add(p, scale(add(add(e[0], e[1]), e[2]), 0.5));
    // Axis-aligned boxes get an identity rotation and a permuted Size, which is what a hand-placed Part
    // looks like in Studio (no rotation to fight when editing).
    let axis_of = |v: V3| (0..3).find(|&i| v[i].abs() > 1.0 - 1e-6);
    if let (Some(a0), Some(a1), Some(a2)) = (axis_of(u[0]), axis_of(u[1]), axis_of(u[2])) {
        if a0 != a1 && a1 != a2 && a0 != a2 {
            let mut size = [0.0; 3];
            size[a0] = l[0];
            size[a1] = l[1];
            size[a2] = l[2];
            return Some((
                Shape::Block,
                size,
                cframe(centre, [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]),
            ));
        }
    }
    Some((Shape::Block, [l[0], l[1], l[2]], cframe(centre, rows(u[0], u[1], back))))
}

fn detect_cylinder(mesh: &PolyMesh, pos: &[V3]) -> Option<Detected> {
    let n = pos.len();
    // Fewer than 24 vertices (12 sides) means the author asked for a visibly faceted prism, which a
    // smooth Roblox cylinder would not reproduce (a chamfered box is also an 8-gon prism).
    if n < 24 || n % 2 != 0 {
        return None;
    }
    let k = n / 2;
    if mesh.faces.len() != k + 2 {
        return None;
    }
    let caps: Vec<&sculta_core::mesh::Face> = mesh.faces.iter().filter(|f| f.verts.len() == k).collect();
    if caps.len() != 2 || mesh.faces.iter().any(|f| f.verts.len() != k && f.verts.len() != 4) {
        return None;
    }
    let centroid = |f: &sculta_core::mesh::Face| {
        let mut c = [0.0; 3];
        for &v in &f.verts {
            c = add(c, pos[v]);
        }
        scale(c, 1.0 / k as f64)
    };
    let (c0, c1) = (centroid(caps[0]), centroid(caps[1]));
    let axis_v = sub(c1, c0);
    let h = len(axis_v);
    if h < 1e-9 {
        return None;
    }
    let a = scale(axis_v, 1.0 / h);
    let mut radii = Vec::with_capacity(n);
    for (side, cap) in caps.iter().enumerate() {
        for &v in &cap.verts {
            let w = sub(pos[v], c0);
            let t = dot(w, a);
            if (t - if side == 0 { 0.0 } else { h }).abs() > 1e-5 * h.max(1.0) {
                return None;
            }
            radii.push(len(sub(w, scale(a, t))));
        }
    }
    let r = radii.iter().sum::<f64>() / radii.len() as f64;
    if r < 1e-9 || radii.iter().any(|x| (x - r).abs() > 1e-5 * r.max(1.0)) {
        return None;
    }
    // The cap must be a regular polygon: equal angular steps around the axis.
    let helper0 = if a[1].abs() < 0.9 { [0.0, 1.0, 0.0] } else { [1.0, 0.0, 0.0] };
    let bu = norm(cross(a, helper0));
    let bv = cross(a, bu);
    let ang: Vec<f64> = caps[0]
        .verts
        .iter()
        .map(|&v| {
            let w = sub(pos[v], c0);
            dot(w, bv).atan2(dot(w, bu))
        })
        .collect();
    let tau = std::f64::consts::TAU;
    let steps: Vec<f64> = (0..k)
        .map(|i| (ang[(i + 1) % k] - ang[i]).rem_euclid(tau))
        .collect();
    let dir_ok = steps.iter().all(|&d| (d - steps[0]).abs() < 1e-3 || (d - steps[0]).abs() > tau - 1e-3);
    if !dir_ok || !(steps[0] - tau / k as f64).abs().min((steps[0] - (tau - tau / k as f64)).abs()).lt(&1e-3) {
        return None;
    }
    let helper = if a[1].abs() < 0.9 { [0.0, 1.0, 0.0] } else { [1.0, 0.0, 0.0] };
    let back = norm(cross(a, helper));
    let up = cross(back, a);
    let centre = scale(add(c0, c1), 0.5);
    Some((Shape::Cylinder, [h, 2.0 * r, 2.0 * r], cframe(centre, rows(a, up, back))))
}

fn detect_sphere(mesh: &PolyMesh, pos: &[V3]) -> Option<Detected> {
    if pos.len() < 12 || mesh.faces.len() < 20 {
        return None;
    }
    let mut lo = [f64::INFINITY; 3];
    let mut hi = [f64::NEG_INFINITY; 3];
    for p in pos {
        for i in 0..3 {
            lo[i] = lo[i].min(p[i]);
            hi[i] = hi[i].max(p[i]);
        }
    }
    let c = scale(add(lo, hi), 0.5);
    let d: Vec<f64> = pos.iter().map(|p| len(sub(*p, c))).collect();
    let r = d.iter().sum::<f64>() / d.len() as f64;
    if r < 1e-9 || d.iter().any(|x| (x - r).abs() > 0.01 * r) {
        return None;
    }
    // A cylinder or box also has all vertices on a sphere; real spheres have face centres near the surface.
    for f in &mesh.faces {
        let mut fc = [0.0; 3];
        for &v in &f.verts {
            fc = add(fc, pos[v]);
        }
        fc = scale(fc, 1.0 / f.verts.len() as f64);
        if len(sub(fc, c)) < 0.9 * r {
            return None;
        }
    }
    for i in 0..3 {
        if ((hi[i] - lo[i]) - 2.0 * r).abs() > 0.05 * r {
            return None;
        }
    }
    Some((Shape::Ball, [2.0 * r; 3], cframe(c, [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0])))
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
        let _ = writeln!(o, "\t\t\trobloxMaterial = {},", luau_str(m.rb_material));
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
    o.push_str("\t},\n\tprimitives = {\n");
    for p in &ex.primitives {
        let nums = |xs: &[f64]| xs.iter().map(|x| num(*x)).collect::<Vec<_>>().join(", ");
        let _ = writeln!(
            o,
            "\t\t{{ name = {}, shape = {}, material = {}, size = {{ {} }}, color = {{ {} }}, alpha = {}, cframe = {{ {} }} }},",
            luau_str(&p.name),
            luau_str(p.shape.name()),
            luau_str(p.rb_material),
            nums(&p.size),
            nums(&[p.color[0] as f64, p.color[1] as f64, p.color[2] as f64]),
            num(p.alpha as f64),
            nums(&p.cframe)
        );
    }
    o.push_str("\t},\n\tcamera = {\n");
    for c in &ex.cam_points {
        let _ = writeln!(o, "\t\t{{ {}, {}, {} }},", num(c[0]), num(c[1]), num(c[2]));
    }
    o.push_str("\t},\n}\n");
    o
}

fn xml_escape(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;").replace('"', "&quot;")
}

/// Roblox XML model (`.rbxmx`) holding the native Parts. Drag it into Studio. Meshes cannot be
/// embedded in this format, so they travel separately in the `.obj`.
pub fn to_rbxmx(ex: &Export, model_name: &str) -> String {
    let mut o = String::from("<roblox version=\"4\">\n");
    let _ = writeln!(
        o,
        "<Item class=\"Model\" referent=\"RBX0\"><Properties><string name=\"Name\">{}</string></Properties>",
        xml_escape(model_name)
    );
    for (i, p) in ex.primitives.iter().enumerate() {
        let c = &p.cframe;
        let rgb = |x: f32| (x.clamp(0.0, 1.0) * 255.0).round() as u32;
        let argb = 0xFF00_0000 | (rgb(p.color[0]) << 16) | (rgb(p.color[1]) << 8) | rgb(p.color[2]);
        let _ = writeln!(o, "<Item class=\"Part\" referent=\"RBX{}\"><Properties>", i + 1);
        let _ = writeln!(o, "<string name=\"Name\">{}</string>", xml_escape(&p.name));
        let _ = writeln!(o, "<bool name=\"Anchored\">true</bool>");
        let _ = writeln!(
            o,
            "<CoordinateFrame name=\"CFrame\"><X>{}</X><Y>{}</Y><Z>{}</Z><R00>{}</R00><R01>{}</R01><R02>{}</R02><R10>{}</R10><R11>{}</R11><R12>{}</R12><R20>{}</R20><R21>{}</R21><R22>{}</R22></CoordinateFrame>",
            num(c[0]), num(c[1]), num(c[2]), num(c[3]), num(c[4]), num(c[5]), num(c[6]), num(c[7]), num(c[8]), num(c[9]), num(c[10]), num(c[11])
        );
        let _ = writeln!(o, "<Color3uint8 name=\"Color3uint8\">{argb}</Color3uint8>");
        let _ = writeln!(o, "<token name=\"Material\">{}</token>", material_token(p.rb_material));
        let _ = writeln!(o, "<float name=\"Transparency\">{}</float>", num(1.0 - p.alpha as f64));
        let _ = writeln!(o, "<token name=\"shape\">{}</token>", p.shape.token());
        let _ = writeln!(
            o,
            "<Vector3 name=\"size\"><X>{}</X><Y>{}</Y><Z>{}</Z></Vector3>",
            num(p.size[0]), num(p.size[1]), num(p.size[2])
        );
        o.push_str("</Properties></Item>\n");
    }
    for (i, c) in ex.cam_points.iter().enumerate() {
        let _ = writeln!(o, "<Item class=\"Part\" referent=\"RBXC{}\"><Properties>", i + 1);
        let _ = writeln!(o, "<string name=\"Name\">cam_{}</string>", i + 1);
        let _ = writeln!(o, "<bool name=\"Anchored\">true</bool>");
        let _ = writeln!(o, "<bool name=\"CanCollide\">false</bool>");
        let _ = writeln!(
            o,
            "<CoordinateFrame name=\"CFrame\"><X>{}</X><Y>{}</Y><Z>{}</Z><R00>1</R00><R01>0</R01><R02>0</R02><R10>0</R10><R11>1</R11><R12>0</R12><R20>0</R20><R21>0</R21><R22>1</R22></CoordinateFrame>",
            num(c[0]), num(c[1]), num(c[2])
        );
        let _ = writeln!(o, "<Color3uint8 name=\"Color3uint8\">{}</Color3uint8>", 0xFFFF_C833u32);
        let _ = writeln!(o, "<token name=\"Material\">{}</token>", material_token("Neon"));
        let _ = writeln!(o, "<float name=\"Transparency\">0.5</float>");
        let _ = writeln!(o, "<token name=\"shape\">1</token>");
        let _ = writeln!(o, "<Vector3 name=\"size\"><X>0.5</X><Y>0.5</Y><Z>0.5</Z></Vector3>");
        o.push_str("</Properties></Item>\n");
    }
    o.push_str("</Item>\n</roblox>\n");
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
