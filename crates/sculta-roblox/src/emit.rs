//! Writers: `.obj`, `.glb`, JSON manifest and the Luau assembly script.

use crate::prepare::{Part, Prepared};
use crate::{Result, RobloxError, STUD_METERS};
use serde::Serialize;
use serde_json::{json, Value};
use std::fmt::Write as _;
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Format {
    Obj,
    Glb,
    Luau,
}

impl Format {
    pub fn parse_list(s: &str) -> Result<Vec<Self>> {
        let mut out = Vec::new();
        for item in s.split(',') {
            match item.trim().to_ascii_lowercase().as_str() {
                "" => {}
                "obj" => out.push(Self::Obj),
                "glb" => out.push(Self::Glb),
                "luau" | "lua" => out.push(Self::Luau),
                "all" => {
                    out.extend([Self::Obj, Self::Glb, Self::Luau]);
                }
                other => {
                    return Err(RobloxError::Usage(format!(
                        "unknown format '{other}' (obj,glb,luau,all)"
                    )))
                }
            }
        }
        out.dedup();
        if out.is_empty() {
            return Err(RobloxError::Usage("no export format given".into()));
        }
        Ok(out)
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct WrittenFile {
    pub path: String,
    pub bytes: usize,
}

fn num(x: f64) -> String {
    let s = format!("{x:.3}");
    let s = s.trim_end_matches('0').trim_end_matches('.');
    if s.is_empty() || s == "-0" {
        "0".into()
    } else {
        s.into()
    }
}

/// Wavefront OBJ in Roblox space (Y-up studs), centred on the part's bounding box.
pub fn obj_bytes(part: &Part) -> Vec<u8> {
    let m = &part.mesh;
    let mut s = String::with_capacity(m.positions.len() * 48 + m.indices.len() * 12);
    let _ = writeln!(s, "# sculta-roblox: {} (Y-up, 1 unit = 1 stud)", part.name);
    let _ = writeln!(s, "o {}", part.name);
    for p in &m.positions {
        let _ = writeln!(s, "v {:.5} {:.5} {:.5}", p[0], p[1], p[2]);
    }
    let uv = !m.uvs.is_empty();
    if uv {
        for t in &m.uvs {
            let _ = writeln!(s, "vt {:.5} {:.5}", t[0], t[1]);
        }
    }
    for n in &m.normals {
        let _ = writeln!(s, "vn {:.4} {:.4} {:.4}", n[0], n[1], n[2]);
    }
    for t in m.indices.chunks_exact(3) {
        let c = |i: u32| {
            let i = i + 1;
            if uv {
                format!("{i}/{i}/{i}")
            } else {
                format!("{i}//{i}")
            }
        };
        let _ = writeln!(s, "f {} {} {}", c(t[0]), c(t[1]), c(t[2]));
    }
    s.into_bytes()
}

fn srgb_to_linear(c: f32) -> f32 {
    if c <= 0.04045 {
        c / 12.92
    } else {
        ((c + 0.055) / 1.055).powf(2.4)
    }
}

/// Binary glTF 2.0. Coordinates are metres (`studs × 0.28`) as the spec requires.
pub fn glb_bytes(part: &Part) -> Vec<u8> {
    let m = &part.mesh;
    let n = m.positions.len();
    let mut bin: Vec<u8> = Vec::new();
    let mut views = Vec::new();
    let mut accessors = Vec::new();
    let mut attrs = serde_json::Map::new();

    let mut pos_min = [f32::INFINITY; 3];
    let mut pos_max = [f32::NEG_INFINITY; 3];
    let start = bin.len();
    for p in &m.positions {
        for a in 0..3 {
            let v = (p[a] * STUD_METERS) as f32;
            pos_min[a] = pos_min[a].min(v);
            pos_max[a] = pos_max[a].max(v);
            bin.extend_from_slice(&v.to_le_bytes());
        }
    }
    views.push(json!({"buffer":0,"byteOffset":start,"byteLength":bin.len()-start,"target":34962}));
    accessors.push(json!({"bufferView":0,"componentType":5126,"count":n,"type":"VEC3","min":pos_min,"max":pos_max}));
    attrs.insert("POSITION".into(), json!(0));

    let start = bin.len();
    for v in &m.normals {
        for c in v {
            bin.extend_from_slice(&c.to_le_bytes());
        }
    }
    views.push(json!({"buffer":0,"byteOffset":start,"byteLength":bin.len()-start,"target":34962}));
    accessors
        .push(json!({"bufferView":views.len()-1,"componentType":5126,"count":n,"type":"VEC3"}));
    attrs.insert("NORMAL".into(), json!(accessors.len() - 1));

    if !m.uvs.is_empty() {
        let start = bin.len();
        for t in &m.uvs {
            // glTF's UV origin is top-left; OBJ/Sculta use bottom-left.
            bin.extend_from_slice(&t[0].to_le_bytes());
            bin.extend_from_slice(&(1.0 - t[1]).to_le_bytes());
        }
        views.push(
            json!({"buffer":0,"byteOffset":start,"byteLength":bin.len()-start,"target":34962}),
        );
        accessors
            .push(json!({"bufferView":views.len()-1,"componentType":5126,"count":n,"type":"VEC2"}));
        attrs.insert("TEXCOORD_0".into(), json!(accessors.len() - 1));
    }

    let start = bin.len();
    for i in &m.indices {
        bin.extend_from_slice(&i.to_le_bytes());
    }
    views.push(json!({"buffer":0,"byteOffset":start,"byteLength":bin.len()-start,"target":34963}));
    accessors.push(json!({"bufferView":views.len()-1,"componentType":5125,"count":m.indices.len(),"type":"SCALAR"}));
    let idx_acc = accessors.len() - 1;

    let c = part.material.color;
    let alpha = 1.0 - part.material.transparency;
    let mut material = json!({
        "name": part.material.name,
        "pbrMetallicRoughness": {
            "baseColorFactor": [srgb_to_linear(c[0]), srgb_to_linear(c[1]), srgb_to_linear(c[2]), alpha],
            "metallicFactor": if part.material.roblox_material == "Metal" { 1.0 } else { 0.0 },
            "roughnessFactor": 0.6
        }
    });
    if alpha < 0.99 {
        material["alphaMode"] = json!("BLEND");
    }
    let mut json_doc = json!({
        "asset": {"version": "2.0", "generator": "sculta-roblox"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": part.name, "mesh": 0}],
        "meshes": [{"name": part.name, "primitives": [{"attributes": Value::Object(attrs), "indices": idx_acc, "material": 0}]}],
        "materials": [material],
        "buffers": [{"byteLength": bin.len()}],
        "bufferViews": views,
        "accessors": accessors,
        "extras": {"unit": "metre", "studs_per_metre": 1.0 / STUD_METERS}
    });
    json_doc["asset"]["extras"] = json!({"y_up": true});
    let mut json_bytes = json_doc.to_string().into_bytes();
    while json_bytes.len() % 4 != 0 {
        json_bytes.push(b' ');
    }
    while bin.len() % 4 != 0 {
        bin.push(0);
    }
    let total = 12 + 8 + json_bytes.len() + 8 + bin.len();
    let mut out = Vec::with_capacity(total);
    out.extend_from_slice(&0x4654_6C67u32.to_le_bytes());
    out.extend_from_slice(&2u32.to_le_bytes());
    out.extend_from_slice(&(total as u32).to_le_bytes());
    out.extend_from_slice(&(json_bytes.len() as u32).to_le_bytes());
    out.extend_from_slice(&0x4E4F_534Au32.to_le_bytes());
    out.extend_from_slice(&json_bytes);
    out.extend_from_slice(&(bin.len() as u32).to_le_bytes());
    out.extend_from_slice(&0x004E_4942u32.to_le_bytes());
    out.extend_from_slice(&bin);
    out
}

pub fn manifest(prepared: &Prepared, label: &str, files: &[WrittenFile]) -> Value {
    json!({
        "tool": "sculta-roblox",
        "version": env!("CARGO_PKG_VERSION"),
        "source": label,
        "conventions": {
            "units": "studs (1 stud = 0.28 m)",
            "axes": "Y-up, right-handed; Sculta (x, y, z) → Roblox (x, z, -y)",
            "mesh_files": "each file is centred on its own bounding box; place it at `position`",
        },
        "studs_per_source_unit": prepared.studs_per_unit,
        "assembly": {
            "bbox_min": prepared.bbox_min,
            "bbox_max": prepared.bbox_max,
            "size": prepared.size(),
            "offset_applied": prepared.assembly_offset,
        },
        "budget": {"max_tris_per_meshpart": prepared.max_tris, "max_extent_studs": prepared.max_extent},
        "totals": {"parts": prepared.parts.len(), "tris": prepared.total_tris},
        "parts": prepared.parts,
        "issues": prepared.issues,
        "files": files,
    })
}

const LUAU_CHAR_BUDGET: usize = 100_000;

/// A Luau script that rebuilds the whole assembly in Studio (paste into the command bar or run
/// as a plugin). Exact boxes become plain `Part`s. Other parts are cloned from a MeshPart you
/// imported with the 3D Importer (matched by name), or built with `EditableMesh` from embedded
/// data when it is small enough.
pub fn luau_script(prepared: &Prepared, model_name: &str) -> String {
    let mut s = String::new();
    let _ = writeln!(s, "-- Generated by sculta-roblox. Units are studs, Y-up.");
    let _ = writeln!(
        s,
        "-- Mesh parts: import the .obj/.glb files with the 3D Importer into a Folder named"
    );
    let _ = writeln!(s, "-- \"SCULTA_IMPORTS\" (Workspace or ServerStorage), or rely on the embedded EditableMesh data.");
    let _ = writeln!(s, "local AssetService = game:GetService(\"AssetService\")");
    let _ = writeln!(
        s,
        "local imports = workspace:FindFirstChild(\"SCULTA_IMPORTS\")"
    );
    let _ = writeln!(
        s,
        "\tor game:GetService(\"ServerStorage\"):FindFirstChild(\"SCULTA_IMPORTS\")\n"
    );

    // Embedded vertex/triangle tables, welded by position, until the char budget is spent.
    let mut embedded: Vec<(String, String)> = Vec::new();
    let mut used = 0usize;
    for p in prepared.parts.iter().filter(|p| p.primitive.is_none()) {
        let (v, t) = welded(p);
        let mut body = String::from("{ v = {");
        body.push_str(&v.iter().map(|x| num(*x)).collect::<Vec<_>>().join(","));
        body.push_str("}, t = {");
        body.push_str(
            &t.iter()
                .map(|x| (x + 1).to_string())
                .collect::<Vec<_>>()
                .join(","),
        );
        body.push_str("} }");
        if used + body.len() > LUAU_CHAR_BUDGET {
            continue;
        }
        used += body.len();
        embedded.push((p.name.clone(), body));
    }
    let _ = writeln!(s, "local MESHES = {{");
    for (name, body) in &embedded {
        let _ = writeln!(s, "\t[\"{name}\"] = {body},");
    }
    let _ = writeln!(s, "}}\n");

    let _ = writeln!(s, "local PARTS = {{");
    for p in &prepared.parts {
        let c = p.material.color;
        let rgb = |x: f32| (x.clamp(0.0, 1.0) * 255.0).round() as u32;
        let _ = writeln!(
            s,
            "\t{{ name = \"{}\", kind = \"{}\", size = {{{},{},{}}}, pos = {{{},{},{}}}, pivot = {{{},{},{}}}, color = {{{},{},{}}}, material = \"{}\", transparency = {}, collision = \"{}\", decor = {} }},",
            p.name,
            p.primitive.unwrap_or("Mesh"),
            num(p.size[0]), num(p.size[1]), num(p.size[2]),
            num(p.position[0]), num(p.position[1]), num(p.position[2]),
            num(p.pivot_offset[0]), num(p.pivot_offset[1]), num(p.pivot_offset[2]),
            rgb(c[0]), rgb(c[1]), rgb(c[2]),
            p.material.roblox_material,
            num(p.material.transparency as f64),
            p.collision,
            p.decor,
        );
    }
    let _ = writeln!(s, "}}\n");

    s.push_str(
        r#"local function buildEditable(d)
	local em = AssetService:CreateEditableMesh()
	local ids = table.create(#d.v // 3)
	for i = 1, #d.v, 3 do
		ids[#ids + 1] = em:AddVertex(Vector3.new(d.v[i], d.v[i + 1], d.v[i + 2]))
	end
	for i = 1, #d.t, 3 do
		em:AddTriangle(ids[d.t[i]], ids[d.t[i + 1]], ids[d.t[i + 2]])
	end
	return AssetService:CreateMeshPartAsync(Content.fromObject(em))
end

local model = Instance.new("Model")
"#,
    );
    let _ = writeln!(s, "model.Name = \"{model_name}\"");
    s.push_str(
        r#"
for _, d in ipairs(PARTS) do
	local part
	if d.kind == "Block" then
		part = Instance.new("Part")
	else
		local src = imports and imports:FindFirstChild(d.name)
		if src and src:IsA("MeshPart") then
			part = src:Clone()
		elseif MESHES[d.name] then
			local ok, res = pcall(buildEditable, MESHES[d.name])
			if ok then part = res else warn(d.name .. ": EditableMesh unavailable (" .. tostring(res) .. ")") end
		end
		if not part then
			warn(d.name .. ": import the mesh file into SCULTA_IMPORTS first")
			continue
		end
		pcall(function() part.CollisionFidelity = Enum.CollisionFidelity[d.collision] end)
	end
	part.Name = d.name
	part.Anchored = true
	part.Size = Vector3.new(d.size[1], d.size[2], d.size[3]) -- fixes the scale whatever the importer assumed
	part.Position = Vector3.new(d.pos[1], d.pos[2], d.pos[3])
	part.Color = Color3.fromRGB(d.color[1], d.color[2], d.color[3])
	part.Material = Enum.Material[d.material]
	part.Transparency = d.transparency
	part.PivotOffset = CFrame.new(d.pivot[1], d.pivot[2], d.pivot[3])
	if d.decor then
		part.CanCollide = false -- scenery: no physics cost
		part.CanQuery = false
		part.CanTouch = false
	end
	part.Parent = model
end

model.Parent = workspace
return model
"#,
    );
    s
}

/// Flat xyz table and triangle index list with vertices welded by position.
fn welded(p: &Part) -> (Vec<f64>, Vec<u32>) {
    let mut map = std::collections::HashMap::new();
    let mut verts = Vec::new();
    let mut remap = Vec::with_capacity(p.mesh.positions.len());
    for v in &p.mesh.positions {
        let key = [
            (v[0] * 1e3).round() as i64,
            (v[1] * 1e3).round() as i64,
            (v[2] * 1e3).round() as i64,
        ];
        let idx = *map.entry(key).or_insert_with(|| {
            verts.extend_from_slice(v);
            (verts.len() / 3 - 1) as u32
        });
        remap.push(idx);
    }
    let tris = p.mesh.indices.iter().map(|&i| remap[i as usize]).collect();
    (verts, tris)
}

fn write_file(dir: &Path, name: &str, bytes: Vec<u8>, out: &mut Vec<WrittenFile>) -> Result<()> {
    let path: PathBuf = dir.join(name);
    std::fs::write(&path, &bytes)?;
    out.push(WrittenFile {
        path: path.display().to_string(),
        bytes: bytes.len(),
    });
    Ok(())
}

/// Write the requested formats plus `manifest.json` into `dir`.
pub fn write_outputs(
    prepared: &Prepared,
    label: &str,
    model_name: &str,
    dir: &Path,
    formats: &[Format],
) -> Result<Vec<WrittenFile>> {
    std::fs::create_dir_all(dir)?;
    let mut files = Vec::new();
    for fmt in formats {
        match fmt {
            Format::Obj => {
                for p in prepared.parts.iter().filter(|p| p.primitive.is_none()) {
                    write_file(dir, &format!("{}.obj", p.name), obj_bytes(p), &mut files)?;
                }
            }
            Format::Glb => {
                for p in prepared.parts.iter().filter(|p| p.primitive.is_none()) {
                    write_file(dir, &format!("{}.glb", p.name), glb_bytes(p), &mut files)?;
                }
            }
            Format::Luau => {
                write_file(
                    dir,
                    &format!("{model_name}.luau"),
                    luau_script(prepared, model_name).into_bytes(),
                    &mut files,
                )?;
            }
        }
    }
    let m = manifest(prepared, label, &files);
    let text = serde_json::to_string_pretty(&m).map_err(|e| RobloxError::Export(e.to_string()))?;
    write_file(dir, "manifest.json", text.into_bytes(), &mut files)?;
    Ok(files)
}
