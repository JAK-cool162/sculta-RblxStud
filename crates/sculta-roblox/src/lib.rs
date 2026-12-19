//! sculta-roblox: opt-in, headless Roblox Studio asset pipeline for Sculta.
//!
//! Takes a `Sculta-Pipe` script (or an imported `.glb`/`.obj`/`.stl`) and produces what Studio
//! needs: stud-scaled Y-up meshes split into one MeshPart per material, an audit against
//! MeshPart budgets, `.obj`/`.glb` files, a JSON manifest, a Luau assembly script, and a
//! preview PNG that includes a reference avatar for scale.

pub mod emit;
pub mod mcp;
pub mod prepare;
pub mod preview;
pub mod request;

pub use emit::{write_outputs, Format, WrittenFile};
pub use prepare::{
    prepare, Issue, MeshData, Options, Part, PartMaterial, PivotMode, Prepared, Severity, Source,
    UnitMode,
};
pub use preview::{render_preview, CameraSpec};

/// Official Roblox scale: one stud is 0.28 metres.
pub const STUD_METERS: f64 = 0.28;
/// Default MeshPart triangle budget (override with `--max-tris`; Roblox has changed this before).
pub const DEFAULT_MAX_TRIS: usize = 20_000;
/// Default maximum extent of one mesh along any axis, in studs.
pub const DEFAULT_MAX_EXTENT: f64 = 2048.0;
/// Approximate height of the R15 reference avatar drawn in previews, in studs.
pub const REF_AVATAR_HEIGHT: f64 = 5.2;

#[derive(Debug, thiserror::Error)]
pub enum RobloxError {
    #[error("{0}")]
    Usage(String),
    #[error("input error: {0}")]
    Input(String),
    #[error("sculta-lang evaluation error: {0}")]
    Lang(String),
    #[error("export error: {0}")]
    Export(String),
    #[error("render error: {0}")]
    Render(String),
    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),
}

pub type Result<T> = std::result::Result<T, RobloxError>;

use std::fmt::Write as _;
use std::path::PathBuf;

/// One end-to-end run: prepare, audit, optionally write files and render a preview.
pub struct BuildRequest {
    pub source: Source,
    pub options: Options,
    pub model_name: String,
    pub out_dir: Option<PathBuf>,
    pub formats: Vec<Format>,
    pub preview: Option<PreviewRequest>,
}

pub struct PreviewRequest {
    pub size: usize,
    pub view: String,
    pub with_ref: bool,
    pub camera: Option<CameraSpec>,
    /// Also written to disk when set.
    pub path: Option<PathBuf>,
}

pub struct BuildReport {
    pub prepared: Prepared,
    pub files: Vec<WrittenFile>,
    pub preview_png: Option<Vec<u8>>,
    pub label: String,
}

pub fn build(req: BuildRequest) -> Result<BuildReport> {
    let prepared = prepare(&req.source, &req.options)?;
    let mut files = Vec::new();
    if let Some(dir) = &req.out_dir {
        files = write_outputs(
            &prepared,
            &req.source.label,
            &req.model_name,
            dir,
            &req.formats,
        )?;
    }
    let mut preview_png = None;
    if let Some(p) = &req.preview {
        let png = render_preview(&prepared, p.size, &p.view, p.with_ref, p.camera)?;
        if let Some(path) = &p.path {
            if let Some(parent) = path.parent() {
                std::fs::create_dir_all(parent)?;
            }
            std::fs::write(path, &png)?;
            files.push(WrittenFile {
                path: path.display().to_string(),
                bytes: png.len(),
            });
        }
        preview_png = Some(png);
    }
    Ok(BuildReport {
        prepared,
        files,
        preview_png,
        label: req.source.label,
    })
}

fn n1(x: f64) -> String {
    let s = format!("{x:.2}");
    s.trim_end_matches('0').trim_end_matches('.').to_string()
}

fn v3(a: [f64; 3]) -> String {
    format!("{}x{}x{}", n1(a[0]), n1(a[1]), n1(a[2]))
}

/// Compact, token-lean text report for agents.
pub fn summary_text(r: &BuildReport) -> String {
    let p = &r.prepared;
    let status = if p.error_count() == 0 { "OK" } else { "FAIL" };
    let mut s = String::new();
    let _ = writeln!(
        s,
        "{status} parts={} tris={} size={} studs (Y-up, 1 stud=0.28m, x{} per source unit)",
        p.parts.len(),
        p.total_tris,
        v3(p.size()),
        n1(p.studs_per_unit),
    );
    for part in &p.parts {
        let _ = writeln!(
            s,
            "- {}: {} tris={} size={} pos={} {} {} collision={}{}",
            part.name,
            part.primitive.map_or("MeshPart", |_| "Part(Block)"),
            part.tris,
            v3(part.size),
            v3(part.position),
            part.material.roblox_material,
            if part.has_uvs { "uv" } else { "no-uv" },
            part.collision,
            if part.material.transparency > 0.0 {
                format!(" transparency={}", n1(part.material.transparency as f64))
            } else {
                String::new()
            },
        );
    }
    for i in &p.issues {
        let sev = match i.severity {
            prepare::Severity::Error => "ERROR",
            prepare::Severity::Warn => "warn",
            prepare::Severity::Info => "info",
        };
        match &i.part {
            Some(n) => {
                let _ = writeln!(s, "{sev} {} [{n}]: {}", i.code, i.message);
            }
            None => {
                let _ = writeln!(s, "{sev} {}: {}", i.code, i.message);
            }
        }
    }
    if !r.files.is_empty() {
        let _ = writeln!(
            s,
            "files: {}",
            r.files
                .iter()
                .map(|f| f.path.as_str())
                .collect::<Vec<_>>()
                .join(", ")
        );
    }
    s
}

/// Static cheat-sheet: the Roblox constraints this tool enforces and how to write scripts for it.
pub fn limits_text() -> String {
    format!(
        "sculta-roblox conventions\n\
         - Write Sculta-Pipe sizes in STUDS (1 unit = 1 stud = 0.28 m). Use --unit m|cm|mm for other units.\n\
         - Sculta is Z-up; output is Roblox Y-up: (x,y,z) -> (x,z,-y). Roblox front is -Z (= Sculta +Y).\n\
         - Budget per MeshPart: {} triangles, {} studs per side (override with max_tris / --max-tris).\n\
         - One material per MeshPart: parts with several mat() colours are split automatically.\n\
         - Exact boxes become plain Parts (cheaper, perfect collision); others get a CollisionFidelity hint.\n\
         - Avatar reference in previews: R15-ish, {} studs tall, 2 studs wide. A door is ~7 studs tall, a step ~1.\n\
         - The Luau script sets Size explicitly, so the importer's unit assumption cannot mis-scale a mesh.\n\
         - Tips: cyl(r,h,segs=16) and sphere detail drive triangle count; decimate(faces=N) lowers it; --fit auto-decimates.",
        DEFAULT_MAX_TRIS, DEFAULT_MAX_EXTENT, REF_AVATAR_HEIGHT
    )
}
