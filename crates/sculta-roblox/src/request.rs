//! Loose, string-typed parameters shared by the CLI and MCP front ends.

use crate::emit::Format;
use crate::prepare::{Options, PivotMode, Source, UnitMode};
use crate::preview::CameraSpec;
use crate::{BuildRequest, PreviewRequest, Result, RobloxError};
use std::path::{Component, Path, PathBuf};

#[derive(Debug, Clone, Default)]
pub struct Params {
    /// Inline `Sculta-Pipe` script.
    pub code: Option<String>,
    /// Script or mesh path (`.sculta`, `.glb`, `.obj`, `.stl`).
    pub path: Option<String>,
    pub out_dir: Option<String>,
    pub name: Option<String>,
    pub formats: Option<String>,
    pub unit: Option<String>,
    pub scale: Option<f64>,
    pub pivot: Option<String>,
    pub max_tris: Option<usize>,
    pub max_extent: Option<f64>,
    pub fit: bool,
    pub no_ground: bool,
    pub y_up: bool,
    /// `Some(path)` writes the PNG there; with `want_preview` and no path, it goes in `out_dir`.
    pub preview_path: Option<String>,
    pub want_preview: bool,
    pub view: Option<String>,
    pub size: Option<usize>,
    pub no_ref: bool,
    /// Free camera `x,y,z` positions in Roblox space; set `eye` and `look` together.
    pub eye: Option<String>,
    pub look: Option<String>,
    pub fov: Option<f64>,
}

/// Reject paths that escape `roots` (empty roots = unrestricted).
pub fn check_root(roots: &[PathBuf], p: &Path) -> Result<()> {
    if roots.is_empty() {
        return Ok(());
    }
    if p.components().any(|c| matches!(c, Component::ParentDir)) {
        return Err(RobloxError::Usage(format!(
            "'{}' may not contain '..'",
            p.display()
        )));
    }
    let abs = if p.is_absolute() {
        p.to_path_buf()
    } else {
        std::env::current_dir()?.join(p)
    };
    for r in roots {
        let r = r.canonicalize().unwrap_or_else(|_| r.clone());
        if abs.starts_with(&r) {
            return Ok(());
        }
    }
    Err(RobloxError::Usage(format!(
        "'{}' is outside the allowed roots",
        p.display()
    )))
}

impl Params {
    pub fn into_request(self, roots: &[PathBuf]) -> Result<BuildRequest> {
        let (source, default_name) = match (&self.code, &self.path) {
            (Some(code), _) => (
                Source::from_script(code, "inline script")?,
                "model".to_string(),
            ),
            (None, Some(path)) => {
                let pb = PathBuf::from(path);
                check_root(roots, &pb)?;
                let stem = pb
                    .file_stem()
                    .and_then(|s| s.to_str())
                    .unwrap_or("model")
                    .to_string();
                (Source::from_path(&pb)?, stem)
            }
            (None, None) => {
                return Err(RobloxError::Usage(
                    "give a Sculta-Pipe script ('code') or a file ('path')".into(),
                ))
            }
        };
        let mut options = Options::default();
        if let Some(u) = &self.unit {
            options.unit = Some(UnitMode::parse(u)?);
        }
        if let Some(p) = &self.pivot {
            options.pivot = PivotMode::parse(p)?;
        }
        if let Some(s) = self.scale {
            options.scale = s;
        }
        if let Some(t) = self.max_tris {
            options.max_tris = t;
        }
        if let Some(e) = self.max_extent {
            options.max_extent = e;
        }
        options.fit = self.fit;
        options.ground = !self.no_ground;
        options.y_up = self.y_up;

        let model_name: String = self
            .name
            .clone()
            .unwrap_or(default_name)
            .chars()
            .map(|c| {
                if c.is_ascii_alphanumeric() || c == '_' || c == '-' {
                    c
                } else {
                    '_'
                }
            })
            .collect();
        let out_dir = self.out_dir.as_ref().map(PathBuf::from);
        if let Some(d) = &out_dir {
            check_root(roots, d)?;
        }
        let formats = match &self.formats {
            Some(f) => Format::parse_list(f)?,
            None => vec![Format::Obj, Format::Luau],
        };
        let camera = match (&self.eye, &self.look) {
            (Some(e), Some(l)) => Some(CameraSpec {
                eye: CameraSpec::parse_triple(e)?,
                look: CameraSpec::parse_triple(l)?,
                fov_y_degrees: self.fov.unwrap_or(60.0),
            }),
            (None, None) => None,
            _ => {
                return Err(RobloxError::Usage(
                    "--eye and --look must be given together".into(),
                ))
            }
        };
        let preview = if self.want_preview || self.preview_path.is_some() {
            let path = match (&self.preview_path, &out_dir) {
                (Some(p), _) => {
                    let pb = PathBuf::from(p);
                    check_root(roots, &pb)?;
                    Some(pb)
                }
                (None, Some(d)) => Some(d.join("preview.png")),
                (None, None) => None,
            };
            Some(PreviewRequest {
                size: self.size.unwrap_or(768),
                view: self.view.clone().unwrap_or_else(|| "quad".into()),
                with_ref: !self.no_ref,
                camera,
                path,
            })
        } else {
            None
        };
        Ok(BuildRequest {
            source,
            options,
            model_name,
            out_dir,
            formats,
            preview,
        })
    }
}
