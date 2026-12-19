//! Zero-GPU preview of exactly what will land in Studio, with a reference avatar for scale.

use crate::prepare::Prepared;
use crate::{Result, RobloxError};
use sculta_core::math::Vec3;
use sculta_core::primitives::make_box;
use sculta_core::render::{render_view_png_with_options, PreviewOptions};
use sculta_core::{Material, PolyMesh};

/// Roblox (Y-up) → the renderer's Z-up frame, a proper rotation: `(x, y, z) → (x, -z, y)`.
#[inline]
fn to_render(p: [f64; 3]) -> Vec3 {
    Vec3::new(p[0], -p[2], p[1])
}

fn colored(color: [f32; 4]) -> Material {
    Material {
        name: "ref".into(),
        color,
        ..Material::default()
    }
}

/// A box-built R15-ish avatar (≈5.2 studs tall) standing at `base` (Z-up, feet on the ground).
fn reference_avatar(base: Vec3) -> PolyMesh {
    let skin = colored([0.96, 0.80, 0.19, 1.0]);
    let shirt = colored([0.25, 0.45, 0.85, 1.0]);
    let pants = colored([0.30, 0.30, 0.34, 1.0]);
    let pieces = [
        ((0.95, 1.0, 2.0), (-0.5, 0.0, 1.0), pants.clone()),
        ((0.95, 1.0, 2.0), (0.5, 0.0, 1.0), pants),
        ((2.0, 1.0, 2.0), (0.0, 0.0, 3.0), shirt.clone()),
        ((1.0, 1.0, 2.0), (-1.5, 0.0, 3.0), shirt.clone()),
        ((1.0, 1.0, 2.0), (1.5, 0.0, 3.0), shirt),
        ((1.2, 1.2, 1.2), (0.0, 0.0, 4.6), skin),
    ];
    let mut out = PolyMesh::new();
    for ((sx, sy, sz), (cx, cy, cz), mat) in pieces {
        let mut b = make_box(sx, sy, sz, 0);
        b.assign_material(mat, None);
        b.translate(base + Vec3::new(cx, cy, cz));
        out.append_mesh(&b);
    }
    out
}

/// Render `prepared` (after unit conversion, budget fitting and material splitting).
///
/// `view` is one of `quad|front|back|right|left|top|iso`. With `with_ref`, an avatar stands
/// to the left of the model so scale reads at a glance.
pub fn render_preview(
    prepared: &Prepared,
    size: usize,
    view: &str,
    with_ref: bool,
) -> Result<Vec<u8>> {
    let mut scene = PolyMesh::new();
    for part in &prepared.parts {
        let mut m = PolyMesh::new();
        let c = part.material.color;
        let alpha = (1.0 - part.material.transparency).clamp(0.05, 1.0);
        let mat_slot = m.add_material(colored([c[0], c[1], c[2], alpha]));
        let base: Vec<usize> = part
            .mesh
            .positions
            .iter()
            .map(|p| {
                m.add_vert(to_render([
                    p[0] + part.position[0],
                    p[1] + part.position[1],
                    p[2] + part.position[2],
                ]))
            })
            .collect();
        for t in part.mesh.indices.chunks_exact(3) {
            let fi = m.add_face(
                vec![
                    base[t[0] as usize],
                    base[t[1] as usize],
                    base[t[2] as usize],
                ],
                0,
                None,
            );
            m.faces[fi].mat_id = mat_slot;
        }
        scene.append_mesh(&m);
    }
    if with_ref {
        let min = to_render(prepared.bbox_min);
        let max = to_render(prepared.bbox_max);
        // `to_render` flips Y/Z extremes, so take true min/max per axis.
        let lo = Vec3::new(min.x.min(max.x), min.y.min(max.y), min.z.min(max.z));
        let hi = Vec3::new(min.x.max(max.x), min.y.max(max.y), min.z.max(max.z));
        let base = Vec3::new(lo.x - 3.0, (lo.y + hi.y) / 2.0, lo.z);
        scene.append_mesh(&reference_avatar(base));
    }
    render_view_png_with_options(&scene, size, view, PreviewOptions::default())
        .map_err(RobloxError::Render)
}
