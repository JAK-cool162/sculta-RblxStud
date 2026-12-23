//! Light that comes from far away: the sky (or studio) in every direction, the sun or key light, and the
//! patterned ground.
use crate::math::{v3, V3};
use crate::shot::{Ground, Light};

pub struct Sky {
    kind: Light,
    pub sun_dir: V3,
    pub sun: V3,
    /// Tangent of the sun's half angle: larger makes softer shadows.
    pub sun_size: f32,
    /// Average light from above, standing in for light that has bounced more than once.
    pub ambient: V3,
    pub exposure: f32,
    /// `far_light` worked out once for every direction, for the many bounce rays that end in the sky.
    table: Vec<V3>,
}

const TABLE_W: usize = 1024;
const TABLE_H: usize = 512;

fn hash(x: i32, y: i32) -> f32 {
    let mut h = (x as u32).wrapping_mul(0x8DA6_B343) ^ (y as u32).wrapping_mul(0xD816_3841);
    h = (h ^ (h >> 13)).wrapping_mul(0x5BD1_E995);
    (h ^ (h >> 15)) as f32 / u32::MAX as f32
}

/// Smooth value noise in 0..1.
pub fn noise(x: f32, y: f32) -> f32 {
    let (ix, iy) = (x.floor(), y.floor());
    let s = |t: f32| t * t * (3.0 - 2.0 * t);
    let (fx, fy) = (s(x - ix), s(y - iy));
    let (i, j) = (ix as i32, iy as i32);
    let row = |j: i32| hash(i, j) + (hash(i.wrapping_add(1), j) - hash(i, j)) * fx;
    row(j) + (row(j.wrapping_add(1)) - row(j)) * fy
}

fn fbm(x: f32, y: f32) -> f32 {
    noise(x, y) * 0.5 + noise(x * 2.1 + 7.3, y * 2.1) * 0.28 + noise(x * 4.3, y * 4.3 + 3.1) * 0.15
        + noise(x * 8.9 + 1.7, y * 8.9) * 0.07
}

fn step(a: f32, b: f32, x: f32) -> f32 {
    let t = ((x - a) / (b - a)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

impl Sky {
    pub fn new(kind: Light) -> Sky {
        let (dir, sun, sun_size, ambient, exposure) = match kind {
            Light::Day => (v3(0.55, 0.72, 0.42), v3(3.6, 3.3, 2.85), 0.012, v3(0.55, 0.68, 0.88), 0.56),
            Light::Sunset => (v3(0.80, 0.20, 0.45), v3(4.2, 2.1, 0.95), 0.02, v3(0.36, 0.30, 0.38), 0.62),
            Light::Night => (v3(-0.4, 0.75, 0.3), v3(0.20, 0.26, 0.40), 0.03, v3(0.035, 0.048, 0.085), 1.5),
            Light::Studio => (v3(0.45, 0.85, 0.55), v3(1.5, 1.46, 1.4), 0.12, v3(0.30, 0.31, 0.33), 0.58),
        };
        let mut sky = Sky { kind, sun_dir: dir.unit(), sun, sun_size, ambient, exposure, table: Vec::new() };
        sky.table = (0..TABLE_W * TABLE_H)
            .map(|i| {
                let turn = ((i % TABLE_W) as f32 + 0.5) / TABLE_W as f32 * std::f32::consts::TAU;
                let up = 1.0 - ((i / TABLE_W) as f32 + 0.5) / TABLE_H as f32 * 2.0;
                let flat = (1.0 - up * up).sqrt();
                sky.exact(v3(flat * turn.cos(), up, flat * turn.sin()), false)
            })
            .collect();
        sky
    }

    /// Light arriving from direction `d` (a unit vector). `seen` is true when the camera looks straight at it.
    pub fn light(&self, d: V3, seen: bool) -> V3 {
        if seen {
            return self.exact(d, true);
        }
        let x = (d.z.atan2(d.x) / std::f32::consts::TAU).rem_euclid(1.0) * TABLE_W as f32 - 0.5;
        let y = ((1.0 - d.y) * 0.5 * TABLE_H as f32 - 0.5).clamp(0.0, (TABLE_H - 1) as f32);
        let (x0, y0) = (x.floor().rem_euclid(TABLE_W as f32) as usize % TABLE_W, y as usize);
        let (x1, y1) = ((x0 + 1) % TABLE_W, (y0 + 1).min(TABLE_H - 1));
        let fx = x - x.floor();
        let row = |y: usize| self.table[y * TABLE_W + x0].lerp(self.table[y * TABLE_W + x1], fx);
        row(y0).lerp(row(y1), y.fract())
    }

    fn exact(&self, d: V3, seen: bool) -> V3 {
        let up = d.y;
        match self.kind {
            Light::Studio => {
                let wall = V3::splat(0.05).lerp(V3::splat(0.17), step(-0.3, 0.6, up));
                if seen {
                    return wall;
                }
                // softboxes: a long one overhead and one down each side; they show up as clean reflections
                let mut l = wall;
                if up > 0.0 {
                    let (x, z) = (d.x / up, d.z / up);
                    l += V3::splat(3.4 * step(0.62, 0.5, x.abs()) * step(2.1, 1.9, z.abs()));
                }
                for (side, tint) in [(1.0, v3(1.0, 0.96, 0.9)), (-1.0, v3(0.86, 0.93, 1.0))] {
                    let x = d.x * side;
                    if x > 0.0 {
                        let (h, z) = (up / x, d.z / x);
                        l += tint * (1.7 * step(0.12, 0.17, h) * step(0.62, 0.55, h) * step(1.5, 1.35, z.abs()));
                    }
                }
                l
            }
            Light::Day | Light::Sunset | Light::Night => {
                let (zenith, horizon, cloud) = match self.kind {
                    Light::Day => (v3(0.18, 0.42, 1.0), v3(0.90, 1.10, 1.32), v3(1.7, 1.7, 1.72)),
                    Light::Sunset => (v3(0.10, 0.14, 0.36), v3(0.95, 0.48, 0.24), v3(1.0, 0.48, 0.38)),
                    _ => (v3(0.006, 0.011, 0.032), v3(0.045, 0.062, 0.115), v3(0.034, 0.040, 0.066)),
                };
                let h = up.max(0.0);
                let mut c = horizon.lerp(zenith, 1.0 - (1.0 - h).powi(4));
                let near = d.dot(self.sun_dir).max(0.0);
                if self.kind == Light::Sunset {
                    c = c.lerp(v3(1.7, 0.75, 0.25), near.powi(6) * (1.0 - h) * 0.8);
                }
                if h > 0.02 {
                    let (x, z) = (d.x / (h + 0.12) * 1.3, d.z / (h + 0.12) * 1.3);
                    c = c.lerp(cloud, step(0.50, 0.78, fbm(x + 11.0, z)) * 0.75 * step(0.02, 0.2, h));
                }
                if self.kind == Light::Night {
                    let (x, y) = (d.x.atan2(d.z) * 260.0, h * 260.0);
                    let star = hash(x.floor() as i32, y.floor() as i32);
                    // a small round dot inside its cell
                    let off = (x - x.floor() - 0.5).powi(2) + (y - y.floor() - 0.5).powi(2);
                    if seen && h > 0.05 && star > 0.996 && off < 0.07 {
                        c += V3::splat((star - 0.9958) * 260.0);
                    }
                } else {
                    c += self.sun * (near.powi(400) * 0.6 + near.powi(24) * 0.05);
                    if seen && near > 0.999_8 {
                        c += self.sun * 6.0;
                    }
                }
                if up < 0.0 {
                    c = c.lerp(self.ambient * 0.35, step(0.0, -0.15, up));
                }
                c
            }
        }
    }

    /// Fade distant ground into the horizon.
    pub fn haze(&self, d: V3, dist: f32, size: f32) -> (f32, V3) {
        let far = if self.kind == Light::Studio { 7.0 } else { 45.0 } * size;
        let k = 1.0 - (-(dist / far).powi(2)).exp();
        (k, self.light(v3(d.x, d.y.abs() * 0.3, d.z).unit(), self.kind == Light::Studio))
    }
}

/// Colour, roughness and small tilt of the ground at a point (metres; model sizes are used as they are).
pub fn ground_at(kind: Ground, x: f32, z: f32, blur: f32) -> (V3, f32, V3) {
    let up = v3(0.0, 1.0, 0.0);
    if kind == Ground::Studio {
        return (V3::splat(0.14), 0.5, up);
    }
    if blur > 0.2 {
        // seen only as bounced light: the average colour will do
        let verge = kind == Ground::Road && (x - 1.8).abs() > 6.4;
        return (if verge { v3(0.055, 0.10, 0.028) } else { V3::splat(0.078) }, 0.9, up);
    }
    // fine grain fades out before it gets smaller than a pixel, or it would shimmer
    let fine = (1.0 - blur * 60.0).clamp(0.0, 1.0);
    let grain = (noise(x * 90.0, z * 90.0) - 0.5) * fine;
    let patch = noise(x * 0.7, z * 0.7) - 0.5 + (noise(x * 4.0, z * 4.0) - 0.5) * 0.4;
    let mut c = V3::splat(0.075 + 0.05 * grain + 0.010 * patch);
    let mut rough = 0.88;
    if kind == Ground::Road {
        let edge = 0.008 + blur;
        let line = |centre: f32, half: f32| step(half + edge, half, (x - centre).abs());
        let dash = step(0.75 + edge, 0.75, (z.rem_euclid(4.5) - 1.5).abs());
        let paint = (line(1.8, 0.06) * dash).max(line(-1.8, 0.06)).max(line(5.4, 0.06));
        let worn = 0.72 + 0.28 * noise(x * 25.0, z * 25.0);
        c = c.lerp(V3::splat(0.62), paint * worn);
        rough = 0.88 - 0.25 * paint;
        // grass verge beyond the road's edges
        let off = step(6.2, 6.6, (x - 1.8).abs() + 0.25 * noise(x * 2.0, z * 2.0));
        let grass = v3(0.055, 0.10, 0.028) * (0.6 + 0.8 * fbm(x * 3.0, z * 3.0) + grain);
        c = c.lerp(grass, off);
    }
    let bump = 0.35 * fine;
    let tilt = |dx: f32, dz: f32| noise((x + dx) * 90.0, (z + dz) * 90.0) - 0.5;
    (c, rough, v3(tilt(0.004, 0.0) * bump, 1.0, tilt(0.0, 0.004) * bump).unit())
}
