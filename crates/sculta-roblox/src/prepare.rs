//! Geometry preparation: units → studs, Z-up → Y-up, one MeshPart per material, budget audit.

use crate::{Result, RobloxError, DEFAULT_MAX_EXTENT, DEFAULT_MAX_TRIS, STUD_METERS};
use sculta_core::import::import_mesh_bytes_with_opts;
use sculta_core::math::Vec3;
use sculta_core::ops::decimate_mesh;
use sculta_core::{Material, PolyMesh, Scene, Unit};
use sculta_lang::{eval_script, Dialect};
use serde::Serialize;
use std::collections::{BTreeMap, HashMap, HashSet};
use std::path::Path;

/// How source coordinates map to studs.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum UnitMode {
    /// One model unit is one stud (default for scripts: write sizes in studs).
    Stud,
    /// Use the unit the scene declares via `units(...)` (default metres).
    Scene,
    /// Treat coordinates as this physical unit.
    Fixed(Unit),
}

impl UnitMode {
    pub fn parse(s: &str) -> Result<Self> {
        match s.trim().to_ascii_lowercase().as_str() {
            "stud" | "studs" => Ok(Self::Stud),
            "scene" | "auto" => Ok(Self::Scene),
            other => Unit::parse(other)
                .map(Self::Fixed)
                .map_err(|e| RobloxError::Usage(format!("{e}, or 'stud' / 'scene'"))),
        }
    }
}

/// Where the Roblox pivot of each MeshPart sits (the mesh file itself is always bbox-centred).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PivotMode {
    Center,
    Bottom,
    /// The script's own origin.
    Origin,
}

impl PivotMode {
    pub fn parse(s: &str) -> Result<Self> {
        match s.trim().to_ascii_lowercase().as_str() {
            "center" | "centre" => Ok(Self::Center),
            "bottom" | "base" => Ok(Self::Bottom),
            "origin" => Ok(Self::Origin),
            other => Err(RobloxError::Usage(format!(
                "unknown pivot '{other}' (center|bottom|origin)"
            ))),
        }
    }
}

#[derive(Debug, Clone)]
pub struct Options {
    /// `None` uses the source's default (studs for scripts, metres for `.glb`).
    pub unit: Option<UnitMode>,
    pub pivot: PivotMode,
    pub max_tris: usize,
    pub max_extent: f64,
    /// Decimate parts that exceed `max_tris` instead of only reporting them.
    pub fit: bool,
    /// Shift the whole assembly so its lowest point rests on y = 0.
    pub ground: bool,
    /// Extra multiplier on top of the unit conversion.
    pub scale: f64,
    /// Input is already Y-up (default: Sculta's Z-up).
    pub y_up: bool,
}

impl Default for Options {
    fn default() -> Self {
        Self {
            unit: None,
            pivot: PivotMode::Center,
            max_tris: DEFAULT_MAX_TRIS,
            max_extent: DEFAULT_MAX_EXTENT,
            fit: false,
            ground: true,
            scale: 1.0,
            y_up: false,
        }
    }
}

/// World-space source meshes plus the defaults implied by where they came from.
pub struct Source {
    pub label: String,
    pub parts: Vec<(String, PolyMesh)>,
    pub scene_unit: Unit,
    pub default_unit: UnitMode,
    pub y_up: bool,
}

impl Source {
    /// Evaluate a `Sculta-Pipe` script. All named parts and instances become scene parts.
    pub fn from_script(src: &str, label: &str) -> Result<Self> {
        let mut scene = Scene::new();
        scene.strict_manifold = false;
        eval_script(&mut scene, Dialect::Pipe, src).map_err(RobloxError::Lang)?;
        let parts: Vec<(String, PolyMesh)> = scene
            .placed_nodes()
            .map(|n| (n.name.to_string(), n.world_mesh().into_owned()))
            .filter(|(_, m)| !m.faces.is_empty())
            .collect();
        if parts.is_empty() {
            return Err(RobloxError::Input("script produced no parts".into()));
        }
        Ok(Self {
            label: label.into(),
            parts,
            scene_unit: scene.unit,
            default_unit: UnitMode::Stud,
            y_up: false,
        })
    }

    /// Load a script file (`.sculta`, `.pipe`, `.txt`) or a mesh (`.glb`, `.obj`, `.stl`).
    pub fn from_path(path: &Path) -> Result<Self> {
        let ext = path
            .extension()
            .and_then(|e| e.to_str())
            .unwrap_or("")
            .to_ascii_lowercase();
        let stem = path
            .file_stem()
            .and_then(|s| s.to_str())
            .unwrap_or("model")
            .to_string();
        match ext.as_str() {
            "glb" | "obj" | "stl" => {
                let bytes = std::fs::read(path)?;
                let parts = if ext == "glb" {
                    sculta_core::import::read_glb_parts(&bytes, None).map_err(RobloxError::Input)?
                } else {
                    vec![(
                        stem,
                        import_mesh_bytes_with_opts(&bytes, &ext, None)
                            .map_err(RobloxError::Input)?,
                    )]
                };
                let parts: Vec<_> = parts
                    .into_iter()
                    .filter(|(_, m)| !m.faces.is_empty())
                    .collect();
                if parts.is_empty() {
                    return Err(RobloxError::Input(format!(
                        "{} has no faces",
                        path.display()
                    )));
                }
                // glTF is metres by specification; OBJ/STL carry no unit, so they default to studs.
                // The core importer already converts glTF Y-up into Sculta's Z-up frame.
                Ok(Self {
                    label: path.display().to_string(),
                    parts,
                    scene_unit: Unit::Meter,
                    default_unit: if ext == "glb" {
                        UnitMode::Fixed(Unit::Meter)
                    } else {
                        UnitMode::Stud
                    },
                    y_up: false,
                })
            }
            _ => {
                let src = std::fs::read_to_string(path)?;
                Self::from_script(&src, &path.display().to_string())
            }
        }
    }
}

#[derive(Debug, Clone, Copy, Serialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(rename_all = "lowercase")]
pub enum Severity {
    Info,
    Warn,
    Error,
}

#[derive(Debug, Clone, Serialize)]
pub struct Issue {
    pub severity: Severity,
    pub code: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub part: Option<String>,
    pub message: String,
}

/// Indexed triangle mesh in Roblox space (Y-up studs), centred on its own bounding box.
#[derive(Debug, Clone, Default)]
pub struct MeshData {
    pub positions: Vec<[f64; 3]>,
    pub normals: Vec<[f32; 3]>,
    /// Empty when the source had no UVs.
    pub uvs: Vec<[f32; 2]>,
    pub indices: Vec<u32>,
}

impl MeshData {
    pub fn tris(&self) -> usize {
        self.indices.len() / 3
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct PartMaterial {
    pub name: String,
    /// Display sRGB, 0..=1.
    pub color: [f32; 3],
    pub roblox_material: &'static str,
    pub transparency: f32,
}

#[derive(Debug, Clone, Serialize)]
pub struct Part {
    pub name: String,
    pub source_part: String,
    pub material: PartMaterial,
    #[serde(skip)]
    pub mesh: MeshData,
    pub tris: usize,
    pub verts: usize,
    pub has_uvs: bool,
    /// Bounding-box size in studs (Roblox `Size`).
    pub size: [f64; 3],
    /// Bounding-box centre in assembly space (Roblox `Position`).
    pub position: [f64; 3],
    /// Roblox `PivotOffset`, relative to the bounding-box centre.
    pub pivot_offset: [f64; 3],
    /// `"Block"` when this part is an exact box and can be a plain `Part` instead of a MeshPart.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub primitive: Option<&'static str>,
    /// Suggested `CollisionFidelity` enum item.
    pub collision: &'static str,
    /// Mesh volume divided by bounding-box volume (0 when open or degenerate).
    pub fill_ratio: f64,
    /// Names starting with `decor` are scenery: the Luau script turns off collision and queries.
    pub decor: bool,
}

#[derive(Debug, Clone, Serialize)]
pub struct Prepared {
    pub parts: Vec<Part>,
    pub issues: Vec<Issue>,
    /// Studs per source unit (after `--scale`).
    pub studs_per_unit: f64,
    pub assembly_offset: [f64; 3],
    pub bbox_min: [f64; 3],
    pub bbox_max: [f64; 3],
    pub total_tris: usize,
    pub max_tris: usize,
    pub max_extent: f64,
}

impl Prepared {
    pub fn error_count(&self) -> usize {
        self.issues
            .iter()
            .filter(|i| i.severity == Severity::Error)
            .count()
    }

    pub fn size(&self) -> [f64; 3] {
        [
            self.bbox_max[0] - self.bbox_min[0],
            self.bbox_max[1] - self.bbox_min[1],
            self.bbox_max[2] - self.bbox_min[2],
        ]
    }
}

fn studs_per_unit(mode: UnitMode, scene_unit: Unit) -> f64 {
    match mode {
        UnitMode::Stud => 1.0,
        UnitMode::Scene => scene_unit.meters_per_unit() / STUD_METERS,
        UnitMode::Fixed(u) => u.meters_per_unit() / STUD_METERS,
    }
}

/// Sculta (Z-up) → Roblox (Y-up): `(x, y, z) → (x, z, -y)`. A proper rotation, so winding is kept.
#[inline]
fn axis_map(p: [f64; 3], y_up: bool) -> [f64; 3] {
    if y_up {
        p
    } else {
        [p[0], p[2], -p[1]]
    }
}

fn tri_count(mesh: &PolyMesh) -> (usize, BTreeMap<u16, usize>) {
    let mut per_mat: BTreeMap<u16, usize> = BTreeMap::new();
    let mut total = 0;
    for f in &mesh.faces {
        let t = f.verts.len().saturating_sub(2);
        total += t;
        *per_mat.entry(f.mat_id).or_default() += t;
    }
    (total, per_mat)
}

fn sanitize(name: &str) -> String {
    let s: String = name
        .chars()
        .map(|c| {
            if c.is_ascii_alphanumeric() || c == '_' || c == '-' {
                c
            } else {
                '_'
            }
        })
        .collect();
    if s.is_empty() {
        "part".into()
    } else {
        s
    }
}

fn map_material(m: Option<&Material>) -> PartMaterial {
    let default = Material::default();
    let m = m.unwrap_or(&default);
    let emissive = m.has_emissive();
    let see_through = m.color[3] < 0.99 || m.transmission > 0.3;
    let (roblox_material, transparency) = if emissive {
        ("Neon", 0.0)
    } else if see_through {
        let t = (1.0 - m.color[3])
            .max(m.transmission * 0.7)
            .clamp(0.0, 0.95);
        ("Glass", t)
    } else if m.metallic > 0.6 {
        ("Metal", 0.0)
    } else if m.roughness < 0.35 {
        ("SmoothPlastic", 0.0)
    } else {
        ("Plastic", 0.0)
    };
    PartMaterial {
        name: m.name.clone(),
        color: [m.color[0], m.color[1], m.color[2]],
        roblox_material,
        transparency,
    }
}

/// Vertex identity: exact position bits, quantised normal, UV bits.
type VertKey = ([u64; 3], [i32; 3], [u32; 2]);

#[derive(Default)]
struct GroupBuilder {
    map: HashMap<VertKey, u32>,
    mesh: MeshData,
    degenerate: usize,
}

/// Convert source meshes into Roblox-ready parts and audit them.
pub fn prepare(source: &Source, opts: &Options) -> Result<Prepared> {
    if !opts.scale.is_finite() || opts.scale <= 0.0 {
        return Err(RobloxError::Usage("scale must be finite and > 0".into()));
    }
    let mode = opts.unit.unwrap_or(source.default_unit);
    let k = studs_per_unit(mode, source.scene_unit) * opts.scale;
    let y_up = opts.y_up || source.y_up;
    let mut issues = Vec::new();
    let mut parts: Vec<Part> = Vec::new();
    let mut used_names: HashMap<String, usize> = HashMap::new();

    for (src_name, original) in &source.parts {
        let mut mesh = original.clone();

        if opts.fit {
            for _ in 0..3 {
                let (total, per_mat) = tri_count(&mesh);
                let worst = per_mat.values().copied().max().unwrap_or(0);
                if worst <= opts.max_tris {
                    break;
                }
                let target =
                    ((total as f64) * (opts.max_tris as f64 * 0.97) / worst as f64) as usize;
                match decimate_mesh(&mesh.triangulated(), 1.0, Some(target.max(4)), 0) {
                    Ok(d) => {
                        issues.push(Issue {
                            severity: Severity::Info,
                            code: "FIT_DECIMATED",
                            part: Some(src_name.clone()),
                            message: format!(
                                "decimated {total} → {} triangles to fit the {} budget",
                                tri_count(&d).0,
                                opts.max_tris
                            ),
                        });
                        mesh = d;
                    }
                    Err(e) => {
                        issues.push(Issue {
                            severity: Severity::Warn,
                            code: "FIT_FAILED",
                            part: Some(src_name.clone()),
                            message: format!("could not decimate: {e}"),
                        });
                        break;
                    }
                }
            }
        }

        let corner_normals = mesh.compute_corner_normals();
        let mut groups: BTreeMap<u16, GroupBuilder> = BTreeMap::new();
        for (fi, face) in mesh.faces.iter().enumerate() {
            let has_uv = face.uvs.len() == face.verts.len();
            let has_n = corner_normals
                .get(fi)
                .is_some_and(|c| c.len() == face.verts.len());
            let fallback_n = mesh.face_normal(fi);
            let g = groups.entry(face.mat_id).or_default();
            for [a, b, c] in mesh.triangulate_face_corners(fi) {
                let tri = [a, b, c];
                let p: Vec<[f64; 3]> = tri
                    .iter()
                    .map(|&ci| {
                        let v = mesh.verts[face.verts[ci]];
                        axis_map([v.x * k, v.y * k, v.z * k], y_up)
                    })
                    .collect();
                let e1 = Vec3::new(p[1][0] - p[0][0], p[1][1] - p[0][1], p[1][2] - p[0][2]);
                let e2 = Vec3::new(p[2][0] - p[0][0], p[2][1] - p[0][1], p[2][2] - p[0][2]);
                if e1.cross(e2).len() < 1e-9 {
                    g.degenerate += 1;
                    continue;
                }
                for (slot, &ci) in tri.iter().enumerate() {
                    let n = if has_n {
                        corner_normals[fi][ci]
                    } else {
                        fallback_n
                    };
                    let n = axis_map([n.x, n.y, n.z], y_up);
                    let nq = [
                        (n[0] * 1e4).round() as i32,
                        (n[1] * 1e4).round() as i32,
                        (n[2] * 1e4).round() as i32,
                    ];
                    let uv = if has_uv { face.uvs[ci] } else { [0.0, 0.0] };
                    let key = (
                        [
                            p[slot][0].to_bits(),
                            p[slot][1].to_bits(),
                            p[slot][2].to_bits(),
                        ],
                        nq,
                        [uv[0].to_bits(), uv[1].to_bits()],
                    );
                    let idx = *g.map.entry(key).or_insert_with(|| {
                        g.mesh.positions.push(p[slot]);
                        g.mesh.normals.push([n[0] as f32, n[1] as f32, n[2] as f32]);
                        if has_uv {
                            g.mesh.uvs.push(uv);
                        }
                        (g.mesh.positions.len() - 1) as u32
                    });
                    g.mesh.indices.push(idx);
                }
            }
        }

        let multi = groups.len() > 1;
        for (mat_id, g) in groups {
            if g.mesh.indices.is_empty() {
                continue;
            }
            let material = map_material(mesh.materials.get(mat_id as usize));
            let mut name = sanitize(src_name);
            if multi {
                name = format!("{name}_{}", sanitize(&material.name));
            }
            let n = used_names.entry(name.clone()).or_default();
            *n += 1;
            if *n > 1 {
                name = format!("{name}_{}", *n);
            }
            if g.degenerate > 0 {
                issues.push(Issue {
                    severity: Severity::Warn,
                    code: "DEGENERATE_TRIS",
                    part: Some(name.clone()),
                    message: format!("dropped {} zero-area triangles", g.degenerate),
                });
            }
            // Mixed UV coverage can't be represented; keep UVs only when every vertex has one.
            let mut data = g.mesh;
            if !data.uvs.is_empty() && data.uvs.len() != data.positions.len() {
                data.uvs.clear();
            }
            parts.push(finish_part(name, src_name.clone(), material, data));
        }
    }

    if parts.is_empty() {
        return Err(RobloxError::Input(
            "no renderable triangles after cleanup".into(),
        ));
    }

    // Per-part pivot, then assembly ground shift.
    let mut min = [f64::INFINITY; 3];
    let mut max = [f64::NEG_INFINITY; 3];
    for p in &parts {
        for a in 0..3 {
            min[a] = min[a].min(p.position[a] - p.size[a] / 2.0);
            max[a] = max[a].max(p.position[a] + p.size[a] / 2.0);
        }
    }
    let mut offset = [0.0; 3];
    if opts.ground {
        offset[1] = -min[1];
        min[1] += offset[1];
        max[1] += offset[1];
    }
    for p in &mut parts {
        p.pivot_offset = match opts.pivot {
            PivotMode::Center => [0.0; 3],
            PivotMode::Bottom => [0.0, -p.size[1] / 2.0, 0.0],
            PivotMode::Origin => [-p.position[0], -p.position[1], -p.position[2]],
        };
        for (pos, off) in p.position.iter_mut().zip(offset) {
            *pos += off;
        }
        audit_part(p, opts, &mut issues);
    }

    let total_tris = parts.iter().map(|p| p.tris).sum();
    if parts.len() > 500 {
        issues.push(Issue {
            severity: Severity::Warn,
            code: "MANY_PARTS",
            part: None,
            message: format!(
                "{} parts; merge small ones to keep the model cheap to stream",
                parts.len()
            ),
        });
    }
    issues.sort_by_key(|i| std::cmp::Reverse(i.severity));
    Ok(Prepared {
        parts,
        issues,
        studs_per_unit: k,
        assembly_offset: offset,
        bbox_min: min,
        bbox_max: max,
        total_tris,
        max_tris: opts.max_tris,
        max_extent: opts.max_extent,
    })
}

fn finish_part(
    name: String,
    source_part: String,
    material: PartMaterial,
    mut data: MeshData,
) -> Part {
    let mut min = [f64::INFINITY; 3];
    let mut max = [f64::NEG_INFINITY; 3];
    for p in &data.positions {
        for a in 0..3 {
            min[a] = min[a].min(p[a]);
            max[a] = max[a].max(p[a]);
        }
    }
    let center = [
        (min[0] + max[0]) / 2.0,
        (min[1] + max[1]) / 2.0,
        (min[2] + max[2]) / 2.0,
    ];
    let size = [max[0] - min[0], max[1] - min[1], max[2] - min[2]];
    for p in &mut data.positions {
        for a in 0..3 {
            p[a] -= center[a];
        }
    }
    let volume = signed_volume(&data);
    let bbox_vol = size[0] * size[1] * size[2];
    let fill_ratio = if bbox_vol > 1e-12 {
        (volume / bbox_vol).clamp(0.0, 1.0)
    } else {
        0.0
    };
    let primitive = detect_block(&data, size);
    let name_is_decor = name.starts_with("decor");
    let collision = if name_is_decor || primitive.is_some() || fill_ratio >= 0.85 {
        "Box"
    } else if data.tris() <= 1500 && is_convex(&data) {
        "Hull"
    } else if data.tris() <= 2000 {
        "PreciseConvexDecomposition"
    } else {
        "Default"
    };
    Part {
        name,
        source_part,
        material,
        tris: data.tris(),
        verts: data.positions.len(),
        has_uvs: !data.uvs.is_empty(),
        size,
        position: center,
        pivot_offset: [0.0; 3],
        primitive,
        collision,
        fill_ratio,
        decor: name_is_decor,
        mesh: data,
    }
}

fn signed_volume(m: &MeshData) -> f64 {
    let mut v = 0.0;
    for t in m.indices.chunks_exact(3) {
        let a = m.positions[t[0] as usize];
        let b = m.positions[t[1] as usize];
        let c = m.positions[t[2] as usize];
        v += a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
            + a[2] * (b[0] * c[1] - b[1] * c[0]);
    }
    (v / 6.0).abs()
}

fn detect_block(m: &MeshData, size: [f64; 3]) -> Option<&'static str> {
    if m.tris() != 12 {
        return None;
    }
    let mut uniq: HashSet<[i64; 3]> = HashSet::new();
    for p in &m.positions {
        uniq.insert([
            (p[0] * 1e4).round() as i64,
            (p[1] * 1e4).round() as i64,
            (p[2] * 1e4).round() as i64,
        ]);
    }
    if uniq.len() != 8 {
        return None;
    }
    let tol = 1e-3;
    let on_corner = m
        .positions
        .iter()
        .all(|p| (0..3).all(|a| (p[a].abs() - size[a] / 2.0).abs() < tol));
    on_corner.then_some("Block")
}

fn is_convex(m: &MeshData) -> bool {
    for t in m.indices.chunks_exact(3) {
        let a = Vec3::from_array(m.positions[t[0] as usize]);
        let b = Vec3::from_array(m.positions[t[1] as usize]);
        let c = Vec3::from_array(m.positions[t[2] as usize]);
        let n = (b - a).cross(c - a);
        let len = n.len();
        if len < 1e-12 {
            continue;
        }
        let n = n / len;
        for p in &m.positions {
            if n.dot(Vec3::from_array(*p) - a) > 1e-6 {
                return false;
            }
        }
    }
    true
}

fn audit_part(p: &Part, opts: &Options, issues: &mut Vec<Issue>) {
    let name = Some(p.name.clone());
    if p.primitive.is_none() && p.tris > opts.max_tris {
        issues.push(Issue {
            severity: Severity::Error,
            code: "TRI_BUDGET",
            part: name.clone(),
            message: format!(
                "{} triangles exceeds the MeshPart budget of {}; simplify the script, split it into parts, or pass --fit",
                p.tris, opts.max_tris
            ),
        });
    } else if p.primitive.is_none() && p.tris * 10 > opts.max_tris * 8 {
        issues.push(Issue {
            severity: Severity::Warn,
            code: "TRI_NEAR_BUDGET",
            part: name.clone(),
            message: format!("{} of {} triangles used", p.tris, opts.max_tris),
        });
    }
    let longest = p.size.iter().cloned().fold(0.0, f64::max);
    if longest > opts.max_extent {
        issues.push(Issue {
            severity: Severity::Error,
            code: "EXTENT",
            part: name.clone(),
            message: format!(
                "longest side {longest:.1} studs exceeds {} studs; scale down or split the part",
                opts.max_extent
            ),
        });
    }
    if longest < 0.05 {
        issues.push(Issue {
            severity: Severity::Warn,
            code: "TINY",
            part: name.clone(),
            message: format!(
                "longest side {longest:.4} studs is tiny; check the unit (use --unit m|mm|cm if the script is not in studs)"
            ),
        });
    }
    let shortest = p.size.iter().cloned().fold(f64::INFINITY, f64::min);
    if shortest < 0.05 && longest >= 0.05 {
        issues.push(Issue {
            severity: Severity::Warn,
            code: "THIN",
            part: name.clone(),
            message: format!(
                "thinnest side {shortest:.4} studs; collision and rendering may flicker"
            ),
        });
    }
    if p.has_uvs {
        let out_of_range = p
            .mesh
            .uvs
            .iter()
            .any(|uv| uv[0] < -1e-4 || uv[0] > 1.0001 || uv[1] < -1e-4 || uv[1] > 1.0001);
        if out_of_range {
            issues.push(Issue {
                severity: Severity::Warn,
                code: "UV_RANGE",
                part: name,
                message: "UVs leave the 0..1 square; textures will not map as intended".into(),
            });
        }
    }
}
