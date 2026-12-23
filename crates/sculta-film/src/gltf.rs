//! Reads binary glTF (.glb): meshes, PBR materials, embedded textures, the node tree and node animations.
use crate::math::{v3, Affine, V3};
use crate::texture::Texture;
use serde_json::Value;
use std::path::Path;

#[derive(Clone)]
pub struct Material {
    pub base: V3,
    pub alpha: f32,
    /// Alpha below this is cut out (MASK); 0 when unused.
    pub cutoff: f32,
    pub metallic: f32,
    pub roughness: f32,
    pub emissive: V3,
    pub clearcoat: f32,
    pub normal_scale: f32,
    pub base_tex: Option<usize>,
    pub mr_tex: Option<usize>,
    pub normal_tex: Option<usize>,
    pub emissive_tex: Option<usize>,
}

impl Default for Material {
    fn default() -> Self {
        Material {
            base: V3::splat(0.8),
            alpha: 1.0,
            cutoff: 0.0,
            metallic: 0.0,
            roughness: 0.6,
            emissive: V3::ZERO,
            clearcoat: 0.0,
            normal_scale: 1.0,
            base_tex: None,
            mr_tex: None,
            normal_tex: None,
            emissive_tex: None,
        }
    }
}

pub struct Mesh {
    /// Corners as indices into `pos` (and into `uvs`, `colours` and `normals` unless `per_corner`).
    pub index: Vec<[u32; 3]>,
    pub pos: Vec<V3>,
    pub normals: Vec<V3>,
    /// `normals` holds three entries a triangle instead of one a vertex (they were rebuilt).
    pub per_corner: bool,
    pub uvs: Vec<[f32; 2]>,
    pub colours: Vec<V3>,
    pub material: usize,
}

pub struct Node {
    pub name: String,
    pub parent: Option<usize>,
    pub t: V3,
    pub r: [f32; 4],
    pub s: V3,
    /// Set instead of t, r, s when the file stores a matrix.
    pub matrix: Option<Affine>,
    pub meshes: Vec<usize>,
}

pub enum Path3 {
    Move,
    Turn,
    Scale,
}

pub struct Channel {
    pub node: usize,
    pub path: Path3,
    pub times: Vec<f32>,
    pub values: Vec<[f32; 4]>,
    pub step: bool,
    /// Cubic splines keep three values a key; only the middle one is the key itself.
    pub cubic: bool,
}

#[derive(Default)]
pub struct Model {
    pub nodes: Vec<Node>,
    pub meshes: Vec<Mesh>,
    pub materials: Vec<Material>,
    pub textures: Vec<Texture>,
    pub channels: Vec<Channel>,
    pub triangles: usize,
}

pub struct Glb {
    json: Value,
    bin: Vec<u8>,
}

fn at(v: &Value, key: &str) -> Option<usize> {
    v.get(key)?.as_u64().and_then(|n| usize::try_from(n).ok())
}

fn num(v: &Value, or: f32) -> f32 {
    v.as_f64().map_or(or, |n| n as f32)
}

fn vec3(v: &Value, or: V3) -> V3 {
    match v.as_array() {
        Some(a) if a.len() >= 3 => v3(num(&a[0], or.x), num(&a[1], or.y), num(&a[2], or.z)),
        _ => or,
    }
}

fn u32_at(b: &[u8], i: usize) -> Option<u32> {
    b.get(i..i + 4)?.try_into().ok().map(u32::from_le_bytes)
}

impl Glb {
    fn open(path: &Path) -> Result<Glb, String> {
        let b = std::fs::read(path).map_err(|e| format!("{}: {e}", path.display()))?;
        if !b.starts_with(b"glTF") {
            return Err(format!("{}: not a binary glTF (.glb) file", path.display()));
        }
        let cut = || format!("{}: file is cut short", path.display());
        let n = u32_at(&b, 12).ok_or_else(cut)? as usize;
        let json = serde_json::from_slice(b.get(20..20 + n).ok_or_else(cut)?)
            .map_err(|e| format!("{}: {e}", path.display()))?;
        let bin = match u32_at(&b, 20 + n) {
            Some(m) => b.get(28 + n..28 + n + m as usize).ok_or_else(cut)?.to_vec(),
            None => Vec::new(),
        };
        Ok(Glb { json, bin })
    }

    fn view(&self, i: usize) -> Result<(&[u8], usize), String> {
        let v = &self.json["bufferViews"][i];
        let off = at(v, "byteOffset").unwrap_or(0);
        let len = at(v, "byteLength").ok_or("bufferView without a length")?;
        let end = off.checked_add(len).ok_or("bufferView is too long")?;
        Ok((self.bin.get(off..end).ok_or("bufferView runs past the file")?, at(v, "byteStride").unwrap_or(0)))
    }

    /// An accessor as rows of up to four numbers (integers stay whole unless `normalized`).
    fn floats(&self, i: usize) -> Result<Vec<[f32; 4]>, String> {
        let a = &self.json["accessors"][i];
        if a.get("sparse").is_some() {
            return Err("sparse accessors are not supported".into());
        }
        let count = at(a, "count").ok_or("accessor without a count")?;
        let width = match a["type"].as_str() {
            Some("SCALAR") => 1,
            Some("VEC2") => 2,
            Some("VEC3") => 3,
            Some("VEC4") => 4,
            _ => return Err("unsupported accessor type".into()),
        };
        let kind = at(a, "componentType").unwrap_or(0);
        let bytes = match kind {
            5120 | 5121 => 1,
            5122 | 5123 => 2,
            5125 | 5126 => 4,
            _ => return Err(format!("unsupported component type {kind}")),
        };
        let unit = a["normalized"].as_bool() == Some(true);
        let (data, stride) = self.view(at(a, "bufferView").ok_or("accessor without data")?)?;
        let stride = if stride == 0 { width * bytes } else { stride };
        let start = at(a, "byteOffset").unwrap_or(0);
        let need = count.saturating_sub(1).checked_mul(stride).and_then(|n| n.checked_add(start + width * bytes));
        if count > 0 && !need.is_some_and(|n| n <= data.len()) {
            return Err("accessor runs past its bufferView".into());
        }
        let read = |o: usize| -> f32 {
            let two = [data[o], *data.get(o + 1).unwrap_or(&0)];
            match kind {
                5120 => f32::from(data[o] as i8) / if unit { 127.0 } else { 1.0 },
                5121 => f32::from(data[o]) / if unit { 255.0 } else { 1.0 },
                5122 => f32::from(i16::from_le_bytes(two)) / if unit { 32767.0 } else { 1.0 },
                5123 => f32::from(u16::from_le_bytes(two)) / if unit { 65535.0 } else { 1.0 },
                _ => f32::from_bits(u32_at(data, o).unwrap_or(0)),
            }
        };
        Ok((0..count)
            .map(|k| {
                let mut row = [0.0; 4];
                for (c, slot) in row.iter_mut().take(width).enumerate() {
                    *slot = read(start + k * stride + c * bytes);
                }
                row
            })
            .collect())
    }

    /// Index accessor, read exactly (f32 cannot hold every u32).
    fn indices(&self, i: usize) -> Result<Vec<u32>, String> {
        let a = &self.json["accessors"][i];
        if at(a, "componentType") != Some(5125) {
            return Ok(self.floats(i)?.iter().map(|r| r[0] as u32).collect());
        }
        let (data, _) = self.view(at(a, "bufferView").ok_or("indices without data")?)?;
        let start = at(a, "byteOffset").unwrap_or(0);
        (0..at(a, "count").unwrap_or(0))
            .map(|k| u32_at(data, start + k * 4).ok_or_else(|| "indices run past their bufferView".to_owned()))
            .collect()
    }
}

/// Extensions that change what the file means; anything else can be ignored safely.
const KNOWN: [&str; 6] = [
    "KHR_materials_emissive_strength",
    "KHR_materials_clearcoat",
    "KHR_materials_transmission",
    "KHR_materials_ior",
    "KHR_materials_unlit",
    "KHR_mesh_quantization",
];

impl Model {
    /// Load a .glb. With `smooth`, vertex normals are rebuilt: faces meeting at less than that many degrees
    /// shade as one curved surface (0 keeps the file's normals). Unset, that is done at 32 degrees for files
    /// written by Sculta, whose exports are flat-shaded, and other files keep their own normals.
    pub fn load(path: &Path, smooth: Option<f32>) -> Result<Model, String> {
        let glb = Glb::open(path)?;
        let ours = glb.json["asset"]["generator"].as_str().is_some_and(|g| g.to_lowercase().contains("sculta"));
        let smooth = smooth.or_else(|| ours.then_some(32.0)).filter(|d| *d > 0.0);
        Model::read(&glb, smooth).map_err(|e| format!("{}: {e}", path.display()))
    }

    pub fn read(glb: &Glb, smooth: Option<f32>) -> Result<Model, String> {
        let j = &glb.json;
        let list = |key: &str| j[key].as_array().map_or(&[] as &[Value], Vec::as_slice);
        if let Some(ext) = list("extensionsRequired").iter().filter_map(Value::as_str).find(|e| !KNOWN.contains(e)) {
            return Err(format!("needs the glTF extension {ext}, which is not supported"));
        }
        let mut model = Model::default();
        for img in list("images") {
            let view = at(img, "bufferView").ok_or("textures must be embedded in the .glb")?;
            model.textures.push(Texture::decode(glb.view(view)?.0)?);
        }
        let tex = |info: &Value| -> Option<usize> {
            let image = at(&j["textures"][at(info, "index")?], "source")?;
            (image < model.textures.len()).then_some(image)
        };
        for m in list("materials") {
            let pbr = &m["pbrMetallicRoughness"];
            let ext = &m["extensions"];
            let strength = num(&ext["KHR_materials_emissive_strength"]["emissiveStrength"], 1.0);
            let glass = num(&ext["KHR_materials_transmission"]["transmissionFactor"], 0.0);
            let alpha = match m["alphaMode"].as_str() {
                Some("BLEND") => num(&pbr["baseColorFactor"][3], 1.0),
                _ => 1.0,
            };
            model.materials.push(Material {
                base: vec3(&pbr["baseColorFactor"], V3::ONE),
                alpha: alpha * (1.0 - 0.85 * glass),
                cutoff: if m["alphaMode"] == "MASK" { num(&m["alphaCutoff"], 0.5) } else { 0.0 },
                metallic: num(&pbr["metallicFactor"], 1.0),
                roughness: num(&pbr["roughnessFactor"], 1.0),
                emissive: vec3(&m["emissiveFactor"], V3::ZERO) * strength,
                clearcoat: num(&ext["KHR_materials_clearcoat"]["clearcoatFactor"], 0.0),
                normal_scale: num(&m["normalTexture"]["scale"], 1.0),
                base_tex: tex(&pbr["baseColorTexture"]),
                mr_tex: tex(&pbr["metallicRoughnessTexture"]),
                normal_tex: tex(&m["normalTexture"]),
                emissive_tex: tex(&m["emissiveTexture"]),
            });
        }
        let plain = model.materials.len();
        model.materials.push(Material::default());

        // each glTF mesh becomes one Mesh per primitive
        let mut parts: Vec<Vec<usize>> = Vec::new();
        for m in list("meshes") {
            let mut ids = Vec::new();
            for prim in m["primitives"].as_array().into_iter().flatten() {
                if at(prim, "mode").unwrap_or(4) != 4 {
                    continue; // points and lines have no surface to render
                }
                let material = at(prim, "material").filter(|i| *i < plain).unwrap_or(plain);
                if let Some(mesh) = read_primitive(glb, prim, material, smooth)? {
                    model.triangles += mesh.index.len();
                    ids.push(model.meshes.len());
                    model.meshes.push(mesh);
                }
            }
            parts.push(ids);
        }

        for (i, n) in list("nodes").iter().enumerate() {
            let q = &n["rotation"];
            model.nodes.push(Node {
                name: n["name"].as_str().map_or_else(|| format!("node{i}"), str::to_owned),
                parent: None,
                t: vec3(&n["translation"], V3::ZERO),
                r: [num(&q[0], 0.0), num(&q[1], 0.0), num(&q[2], 0.0), num(&q[3], 1.0)],
                s: vec3(&n["scale"], V3::ONE),
                matrix: n["matrix"].as_array().filter(|a| a.len() == 16).map(|a| {
                    let c = |k: usize| v3(num(&a[k], 0.0), num(&a[k + 1], 0.0), num(&a[k + 2], 0.0));
                    Affine { x: c(0), y: c(4), z: c(8), t: c(12) }
                }),
                meshes: at(n, "mesh").and_then(|m| parts.get(m).cloned()).unwrap_or_default(),
            });
        }
        for (i, n) in list("nodes").iter().enumerate() {
            for c in n["children"].as_array().into_iter().flatten().filter_map(Value::as_u64) {
                let child = model.nodes.get_mut(c as usize).ok_or("node child does not exist")?;
                child.parent = Some(i);
            }
        }
        // a chain longer than the node list can only be a loop
        for i in 0..model.nodes.len() {
            let (mut up, mut steps) = (model.nodes[i].parent, 0);
            while let Some(p) = up {
                (up, steps) = (model.nodes[p].parent, steps + 1);
                if steps > model.nodes.len() {
                    return Err("the node tree loops back on itself".into());
                }
            }
        }

        // the first animation plays; files with several usually hold alternatives
        if let Some(anim) = list("animations").first() {
            for ch in anim["channels"].as_array().into_iter().flatten() {
                let path = match ch["target"]["path"].as_str() {
                    Some("translation") => Path3::Move,
                    Some("rotation") => Path3::Turn,
                    Some("scale") => Path3::Scale,
                    _ => continue,
                };
                let sampler = &anim["samplers"][at(ch, "sampler").ok_or("animation channel without a sampler")?];
                let Some(node) = at(&ch["target"], "node").filter(|n| *n < model.nodes.len()) else { continue };
                let times: Vec<f32> = glb
                    .floats(at(sampler, "input").ok_or("animation without times")?)?
                    .iter()
                    .map(|r| r[0])
                    .collect();
                let values = glb.floats(at(sampler, "output").ok_or("animation without values")?)?;
                let cubic = sampler["interpolation"] == "CUBICSPLINE";
                if times.is_empty() || values.len() < times.len() * if cubic { 3 } else { 1 } {
                    return Err("animation has fewer values than times".into());
                }
                model.channels.push(Channel {
                    node,
                    path,
                    times,
                    values,
                    step: sampler["interpolation"] == "STEP",
                    cubic,
                });
            }
        }
        Ok(model)
    }

    /// Length of the stored animation in seconds (0 when there is none).
    pub fn animation_seconds(&self) -> f32 {
        self.channels.iter().filter_map(|c| c.times.last()).fold(0.0, |a, b| a.max(*b))
    }

    /// Whether the stored animation moves this node or one of its parents.
    pub fn is_animated(&self, node: usize) -> bool {
        let mut at = Some(node);
        while let Some(i) = at {
            if self.channels.iter().any(|c| c.node == i) {
                return true;
            }
            at = self.nodes[i].parent;
        }
        false
    }

    /// World transform of every node at time `t`, before any shot tracks.
    pub fn pose(&self, t: f32) -> Vec<Affine> {
        let mut trs: Vec<(V3, [f32; 4], V3)> = self.nodes.iter().map(|n| (n.t, n.r, n.s)).collect();
        for c in &self.channels {
            let v = c.at(t);
            let slot = &mut trs[c.node];
            match c.path {
                Path3::Move => slot.0 = v3(v[0], v[1], v[2]),
                Path3::Turn => slot.1 = v,
                Path3::Scale => slot.2 = v3(v[0], v[1], v[2]),
            }
        }
        let local: Vec<Affine> =
            self.nodes.iter().zip(trs).map(|(n, (t, r, s))| n.matrix.unwrap_or_else(|| Affine::trs(t, r, s))).collect();
        (0..self.nodes.len())
            .map(|i| {
                let (mut m, mut up) = (local[i], self.nodes[i].parent);
                while let Some(p) = up {
                    m = local[p].after(&m);
                    up = self.nodes[p].parent;
                }
                m
            })
            .collect()
    }
}

impl Channel {
    fn at(&self, t: f32) -> [f32; 4] {
        let key = |i: usize| self.values[if self.cubic { i * 3 + 1 } else { i }];
        let next = self.times.partition_point(|k| *k <= t);
        if next == 0 {
            return key(0);
        }
        if next == self.times.len() || self.step {
            return key(next - 1);
        }
        let (a, b) = (key(next - 1), key(next));
        let f = (t - self.times[next - 1]) / (self.times[next] - self.times[next - 1]).max(1e-9);
        let turn = matches!(self.path, Path3::Turn);
        // quaternions: go the short way round, then renormalise
        let flip = if turn && a.iter().zip(b).map(|(x, y)| x * y).sum::<f32>() < 0.0 { -1.0 } else { 1.0 };
        let mut out: [f32; 4] = std::array::from_fn(|i| a[i] * (1.0 - f) + b[i] * flip * f);
        if turn {
            let l = out.iter().map(|x| x * x).sum::<f32>().sqrt().max(1e-12);
            out = out.map(|x| x / l);
        }
        out
    }
}

fn read_primitive(glb: &Glb, prim: &Value, material: usize, smooth: Option<f32>) -> Result<Option<Mesh>, String> {
    let attr = &prim["attributes"];
    let Some(pos_at) = at(attr, "POSITION") else { return Ok(None) };
    let row3 = |r: &[f32; 4]| v3(r[0], r[1], r[2]);
    let pos: Vec<V3> = glb.floats(pos_at)?.iter().map(row3).collect();
    let flat: Vec<u32> = match at(prim, "indices") {
        Some(i) => glb.indices(i)?,
        None => (0..pos.len() as u32).collect(),
    };
    let index: Vec<[u32; 3]> = flat.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect();
    if index.is_empty() {
        return Ok(None);
    }
    if index.iter().flatten().any(|i| *i as usize >= pos.len()) {
        return Err("a triangle uses a vertex that does not exist".into());
    }
    let read = |name: &str| -> Result<Vec<[f32; 4]>, String> {
        let rows = at(attr, name).map_or_else(|| Ok(Vec::new()), |i| glb.floats(i))?;
        if !rows.is_empty() && rows.len() < pos.len() {
            return Err(format!("{name} has fewer entries than POSITION"));
        }
        Ok(rows)
    };
    let mut normals: Vec<V3> = read("NORMAL")?.iter().map(row3).collect();
    let uvs = read("TEXCOORD_0")?.iter().map(|r| [r[0], r[1]]).collect();
    let colours = read("COLOR_0")?.iter().map(row3).collect();
    if let Some(deg) = smooth {
        normals = creased_normals(&pos, &index, deg);
    }
    Ok(Some(Mesh { index, pos, normals, per_corner: smooth.is_some(), uvs, colours, material }))
}

/// One normal per triangle corner: the area-weighted mean of the faces around that point which turn less than
/// `deg` away from this one.
fn creased_normals(pos: &[V3], index: &[[u32; 3]], deg: f32) -> Vec<V3> {
    use std::collections::HashMap;
    let limit = deg.to_radians().cos();
    let face: Vec<V3> = index
        .iter()
        .map(|t| {
            let [a, b, c] = t.map(|i| pos[i as usize]);
            (b - a).cross(c - a)
        })
        .collect();
    // corners at the same spot belong together even when the file splits them
    let key = |p: V3| [p.x, p.y, p.z].map(|c| (c * 65536.0).round() as i64);
    let mut around: HashMap<[i64; 3], Vec<u32>> = HashMap::with_capacity(pos.len() / 2);
    for (t, tri) in index.iter().enumerate() {
        for i in tri {
            around.entry(key(pos[*i as usize])).or_default().push(t as u32);
        }
    }
    let mut out = Vec::with_capacity(index.len() * 3);
    for (t, tri) in index.iter().enumerate() {
        let own = face[t].unit();
        for i in tri {
            let mut sum = V3::ZERO;
            for f in &around[&key(pos[*i as usize])] {
                let n = face[*f as usize];
                if n.unit().dot(own) >= limit {
                    sum += n;
                }
            }
            out.push(if sum.len() > 0.0 { sum.unit() } else { own });
        }
    }
    out
}

#[cfg(test)]
pub mod tests {
    use super::{Glb, Model};
    use crate::math::{v3, V3};
    use serde_json::json;

    /// A unit square standing on z = 0 (two triangles), as positions then indices.
    fn square() -> Vec<u8> {
        let pos: [f32; 12] = [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 0.0];
        let mut bin: Vec<u8> = pos.iter().flat_map(|f| f.to_le_bytes()).collect();
        bin.extend([0u16, 1, 2, 0, 2, 3].iter().flat_map(|i| i.to_le_bytes()));
        // animation: times 0 and 2, then rotations 0 and 90 degrees about Y
        let half = std::f32::consts::FRAC_1_SQRT_2;
        for f in [0.0, 2.0, 0.0, 0.0, 0.0, 1.0, 0.0, half, 0.0, half] {
            bin.extend(f32::to_le_bytes(f));
        }
        bin
    }

    /// The square on a node "door" under a node "car" that stands at x = 10.
    pub fn door() -> Glb {
        let json = json!({
            "nodes": [{"name": "car", "translation": [10, 0, 0], "children": [1]}, {"name": "door", "mesh": 0}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
            "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [0.5, 0.5, 0.5, 1], "metallicFactor": 0}}],
            "accessors": [
                {"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3"},
                {"bufferView": 1, "componentType": 5123, "count": 6, "type": "SCALAR"},
                {"bufferView": 2, "componentType": 5126, "count": 2, "type": "SCALAR"},
                {"bufferView": 2, "byteOffset": 8, "componentType": 5126, "count": 2, "type": "VEC4"}],
            "bufferViews": [
                {"byteOffset": 0, "byteLength": 48}, {"byteOffset": 48, "byteLength": 12},
                {"byteOffset": 60, "byteLength": 40}],
            "animations": [{"samplers": [{"input": 2, "output": 3}],
                "channels": [{"sampler": 0, "target": {"node": 1, "path": "rotation"}}]}]
        });
        Glb { json, bin: square() }
    }

    #[test]
    fn plays_the_animation_stored_in_the_file() {
        let m = Model::read(&door(), None).expect("valid model");
        assert_eq!((m.triangles, m.animation_seconds()), (2, 2.0));
        assert!(m.is_animated(1) && !m.is_animated(0));
        let corner = |t: f32| m.pose(t)[1].point(v3(1.0, 0.0, 0.0));
        assert!((corner(0.0) - v3(11.0, 0.0, 0.0)).len() < 1e-5);
        assert!((corner(5.0) - v3(10.0, 0.0, -1.0)).len() < 1e-5, "holds the last key");
        assert!((corner(1.0) - v3(10.0, 0.0, 0.0)).len() - 1.0 < 1e-5);
        assert!((corner(1.0).z + std::f32::consts::FRAC_1_SQRT_2).abs() < 1e-5, "half way is 45 degrees");
    }

    #[test]
    fn damaged_files_are_refused_not_drawn() {
        let broken = |change: fn(&mut Glb)| {
            let mut g = door();
            change(&mut g);
            Model::read(&g, None).err().unwrap_or_default()
        };
        assert!(broken(|g| g.bin.truncate(50)).contains("past the file"));
        assert!(broken(|g| g.json["accessors"][0]["count"] = json!(99)).contains("past its bufferView"));
        assert!(broken(|g| g.bin[48] = 9).contains("vertex that does not exist"));
        assert!(broken(|g| g.json["nodes"][1]["children"] = json!([0])).contains("loops"));
        assert!(broken(|g| g.json["extensionsRequired"] = json!(["KHR_draco_mesh_compression"])).contains("draco"));
    }

    #[test]
    fn rebuilt_normals_follow_curves_and_keep_corners() {
        // two faces meeting at 20 degrees blend; at 90 they do not
        for (deg, blends) in [(20.0f32, true), (90.0, false)] {
            let (s, c) = deg.to_radians().sin_cos();
            let pos = [V3::ZERO, v3(0.0, 0.0, 1.0), v3(-1.0, 0.0, 0.0), v3(c, -s, 0.0)];
            let n = super::creased_normals(&pos, &[[0, 2, 1], [0, 1, 3]], 32.0);
            assert_eq!((n[0] - n[3]).len() < 1e-5, blends, "{deg} degrees");
        }
    }
}
