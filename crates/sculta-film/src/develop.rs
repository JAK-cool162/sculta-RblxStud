//! Turns traced light into a finished picture: noise filter, glow around bright spots, tone curve.
use crate::math::{v3, V3};
use crate::trace::Frame;
use rayon::prelude::*;

/// Edge-aware blur (a-trous wavelet). It works on light with the surface colour divided out, so textures stay
/// sharp, and only blurs where the samples disagree more than the picture does, so clean edges, shadows and
/// reflections stay as they are.
fn denoise(f: &Frame) -> Vec<V3> {
    let floor = V3::splat(0.05);
    let safe = |c: V3| v3(1.0 / c.x, 1.0 / c.y, 1.0 / c.z);
    let mut light: Vec<V3> = f.px.iter().map(|p| p.light * safe(p.albedo + floor)).collect();
    // a lone speck much brighter than everything around it is a lucky ray, not a detail (stars, in the open sky
    // at no depth, are)
    let raw = light.clone();
    for (i, c) in light.iter_mut().enumerate().filter(|(i, _)| f.px[*i].depth < 1e5) {
        let (x, y) = (i % f.w, i / f.w);
        let mut around = 0.0f32;
        for ny in y.saturating_sub(1)..(y + 2).min(f.h) {
            for nx in x.saturating_sub(1)..(x + 2).min(f.w) {
                if (nx, ny) != (x, y) {
                    around = around.max(raw[ny * f.w + nx].luma());
                }
            }
        }
        let l = c.luma();
        if l > around * 1.15 {
            *c = *c * (around * 1.15 / l);
        }
    }
    let mut noise = f.noise.clone();
    let kernel = [0.375f32, 0.25, 0.0625];
    for pass in 0..4 {
        let gap = 1i64 << pass;
        let next: Vec<(V3, f32)> = (0..light.len())
            .into_par_iter()
            .with_min_len(256)
            .map(|i| {
                let (x, y) = ((i % f.w) as i64, (i / f.w) as i64);
                let (me, here) = (&f.px[i], light[i]);
                // the noise estimate is itself noisy: use the neighbourhood's
                let (mut near, mut n) = (0.0, 0.0);
                for (dx, dy) in [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)] {
                    let (nx, ny) = (x + dx, y + dy);
                    if nx >= 0 && ny >= 0 && nx < f.w as i64 && ny < f.h as i64 {
                        near += noise[(ny * f.w as i64 + nx) as usize];
                        n += 1.0;
                    }
                }
                let spread = 3.0 * (near / n).sqrt() + 1e-3 + here.luma() * 0.004;
                let (mut sum, mut total, mut var) = (V3::ZERO, 0.0f32, 0.0f32);
                for dy in -2i64..=2 {
                    for dx in -2i64..=2 {
                        let (nx, ny) = (x + dx * gap, y + dy * gap);
                        if nx < 0 || ny < 0 || nx >= f.w as i64 || ny >= f.h as i64 {
                            continue;
                        }
                        let j = (ny * f.w as i64 + nx) as usize;
                        let them = &f.px[j];
                        let turn = (me.normal - them.normal).len();
                        let deep = (me.depth - them.depth).abs() / (me.depth * 0.02 * gap as f32 + 1e-3);
                        let tint = (me.albedo - them.albedo).len();
                        let tone = (here.luma() - light[j].luma()).abs() / spread;
                        let k = kernel[dx.unsigned_abs() as usize]
                            * kernel[dy.unsigned_abs() as usize]
                            * (-turn * 6.0 - deep - tint * 4.0 - tone).exp();
                        sum += light[j] * k;
                        var += noise[j] * k * k;
                        total += k;
                    }
                }
                if total <= 0.0 {
                    return (here, noise[i]);
                }
                (sum * (1.0 / total), var / (total * total))
            })
            .collect();
        (light, noise) = next.into_iter().unzip();
    }
    light.iter().zip(&f.px).map(|(l, p)| *l * (p.albedo + floor)).collect()
}

/// Soft glow: what is brighter than white, blurred at a quarter of the size.
fn glow(px: &[V3], w: usize, h: usize) -> (Vec<V3>, usize, usize) {
    let (sw, sh) = (w.div_ceil(4), h.div_ceil(4));
    let mut small = vec![V3::ZERO; sw * sh];
    for (i, c) in px.iter().enumerate() {
        let over = c.max_part() - 1.2;
        if over > 0.0 {
            small[(i / w / 4) * sw + i % w / 4] += *c * (over.min(8.0) / c.max_part() / 16.0);
        }
    }
    let radius = (h as f32 / 220.0).max(1.5);
    let reach = (radius * 3.0) as i64;
    let weights: Vec<f32> = (-reach..=reach).map(|k| (-(k as f32 / radius).powi(2) * 0.5).exp()).collect();
    let total: f32 = weights.iter().sum();
    for (dx, dy) in [(1i64, 0i64), (0, 1)] {
        small = (0..small.len())
            .into_par_iter()
            .map(|i| {
                let (x, y) = ((i % sw) as i64, (i / sw) as i64);
                let mut sum = V3::ZERO;
                for (k, weight) in (-reach..=reach).zip(&weights) {
                    let nx = (x + dx * k).clamp(0, sw as i64 - 1);
                    let ny = (y + dy * k).clamp(0, sh as i64 - 1);
                    sum += small[(ny * sw as i64 + nx) as usize] * *weight;
                }
                sum * (1.0 / total)
            })
            .collect();
    }
    (small, sw, sh)
}

/// Film-like curve (Narkowicz's ACES fit), then sRGB.
fn tone(c: V3) -> [u8; 3] {
    [c.x, c.y, c.z].map(|x| {
        let x = x.max(0.0) * 0.72;
        let y = ((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)).clamp(0.0, 1.0);
        let s = if y <= 0.003_130_8 { y * 12.92 } else { 1.055 * y.powf(1.0 / 2.4) - 0.055 };
        (s * 255.0 + 0.5) as u8
    })
}

/// RGB bytes, row by row from the top.
pub fn develop(f: &Frame, exposure: f32, filter: bool) -> Vec<u8> {
    let mut px = if filter { denoise(f) } else { f.px.iter().map(|p| p.light).collect() };
    px.iter_mut().for_each(|c| *c = *c * exposure);
    let (soft, sw, sh) = glow(&px, f.w, f.h);
    px.par_iter()
        .enumerate()
        .flat_map_iter(|(i, c)| {
            let x = ((i % f.w) as f32 / 4.0 - 0.375).max(0.0);
            let y = ((i / f.w) as f32 / 4.0 - 0.375).max(0.0);
            let (x0, y0) = (x as usize, y as usize);
            let (x1, y1) = ((x0 + 1).min(sw - 1), (y0 + 1).min(sh - 1));
            let row = |y: usize| soft[y * sw + x0].lerp(soft[y * sw + x1], x.fract());
            tone(*c + row(y0).lerp(row(y1), y.fract()) * 0.9)
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::develop;
    use crate::math::V3;
    use crate::trace::{Frame, Seen};

    #[test]
    fn filter_calms_noise_but_keeps_a_colour_edge() {
        let (w, h) = (64, 64);
        let mut px = Vec::new();
        for i in 0..w * h {
            let albedo = if i % w < 32 { 0.1 } else { 0.7 };
            let wobble = if (i * 7919) % 13 < 6 { 0.8 } else { 1.2 };
            let up = crate::math::v3(0.0, 1.0, 0.0);
            px.push(Seen { light: V3::splat(albedo * wobble), albedo: V3::splat(albedo), normal: up, depth: 1.0 });
        }
        let f = Frame { w, h, px, noise: vec![0.04; w * h] };
        let row = |img: &[u8], x0: usize, x1: usize| -> (f32, f32) {
            let v: Vec<f32> = (x0..x1).map(|x| f32::from(img[(32 * w + x) * 3])).collect();
            let m = v.iter().sum::<f32>() / v.len() as f32;
            (m, v.iter().map(|a| (a - m).abs()).sum::<f32>() / v.len() as f32)
        };
        let (raw, clean) = (develop(&f, 1.0, false), develop(&f, 1.0, true));
        assert!(row(&clean, 36, 60).1 < row(&raw, 36, 60).1 * 0.35, "noise drops");
        assert!(row(&clean, 34, 36).0 - row(&clean, 28, 30).0 > 80.0, "the edge stays sharp");
    }
}
