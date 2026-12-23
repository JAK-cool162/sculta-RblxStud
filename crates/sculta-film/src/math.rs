//! Small f32 vector and affine-transform helpers.
use std::ops::{Add, AddAssign, Mul, Neg, Sub};

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct V3 {
    pub x: f32,
    pub y: f32,
    pub z: f32,
}

pub const fn v3(x: f32, y: f32, z: f32) -> V3 {
    V3 { x, y, z }
}

impl V3 {
    pub const ZERO: V3 = v3(0.0, 0.0, 0.0);
    pub const ONE: V3 = v3(1.0, 1.0, 1.0);
    pub const fn splat(s: f32) -> V3 {
        v3(s, s, s)
    }
    pub fn dot(self, o: V3) -> f32 {
        self.x * o.x + self.y * o.y + self.z * o.z
    }
    pub fn cross(self, o: V3) -> V3 {
        v3(self.y * o.z - self.z * o.y, self.z * o.x - self.x * o.z, self.x * o.y - self.y * o.x)
    }
    pub fn len(self) -> f32 {
        self.dot(self).sqrt()
    }
    /// Unit vector, or `self` unchanged when it has no length.
    pub fn unit(self) -> V3 {
        let l = self.len();
        if l > 0.0 {
            self * (1.0 / l)
        } else {
            self
        }
    }
    // Plain comparisons instead of f32::min/max: one instruction each, and a NaN in `self` gives `o`.
    pub fn min(self, o: V3) -> V3 {
        let low = |a: f32, b: f32| if a < b { a } else { b };
        v3(low(self.x, o.x), low(self.y, o.y), low(self.z, o.z))
    }
    pub fn max(self, o: V3) -> V3 {
        let high = |a: f32, b: f32| if a > b { a } else { b };
        v3(high(self.x, o.x), high(self.y, o.y), high(self.z, o.z))
    }
    pub fn lerp(self, o: V3, t: f32) -> V3 {
        self * (1.0 - t) + o * t
    }
    pub fn axis(self, i: usize) -> f32 {
        match i {
            0 => self.x,
            1 => self.y,
            _ => self.z,
        }
    }
    pub fn luma(self) -> f32 {
        self.dot(v3(0.2126, 0.7152, 0.0722))
    }
    pub fn max_part(self) -> f32 {
        self.x.max(self.y).max(self.z)
    }
    pub fn reflect(self, n: V3) -> V3 {
        self - n * (2.0 * self.dot(n))
    }
    /// Two unit vectors that make a right-handed frame with this unit vector.
    pub fn frame(self) -> (V3, V3) {
        let s = if self.z >= 0.0 { 1.0 } else { -1.0 };
        let a = -1.0 / (s + self.z);
        let b = self.x * self.y * a;
        (v3(1.0 + s * self.x * self.x * a, s * b, -s * self.x), v3(b, s + self.y * self.y * a, -self.y))
    }
}

impl Add for V3 {
    type Output = V3;
    fn add(self, o: V3) -> V3 {
        v3(self.x + o.x, self.y + o.y, self.z + o.z)
    }
}
impl AddAssign for V3 {
    fn add_assign(&mut self, o: V3) {
        *self = *self + o;
    }
}
impl Sub for V3 {
    type Output = V3;
    fn sub(self, o: V3) -> V3 {
        v3(self.x - o.x, self.y - o.y, self.z - o.z)
    }
}
impl Neg for V3 {
    type Output = V3;
    fn neg(self) -> V3 {
        v3(-self.x, -self.y, -self.z)
    }
}
impl Mul<f32> for V3 {
    type Output = V3;
    fn mul(self, s: f32) -> V3 {
        v3(self.x * s, self.y * s, self.z * s)
    }
}
impl Mul for V3 {
    type Output = V3;
    fn mul(self, o: V3) -> V3 {
        v3(self.x * o.x, self.y * o.y, self.z * o.z)
    }
}

/// Affine transform: columns x, y, z and translation t.
#[derive(Clone, Copy, Debug)]
pub struct Affine {
    pub x: V3,
    pub y: V3,
    pub z: V3,
    pub t: V3,
}

impl Affine {
    pub const ID: Affine = Affine { x: v3(1.0, 0.0, 0.0), y: v3(0.0, 1.0, 0.0), z: v3(0.0, 0.0, 1.0), t: V3::ZERO };

    pub fn dir(&self, v: V3) -> V3 {
        self.x * v.x + self.y * v.y + self.z * v.z
    }
    pub fn point(&self, p: V3) -> V3 {
        self.dir(p) + self.t
    }
    /// Multiply by the transpose of the linear part. On an inverse this moves normals to world space.
    pub fn transpose_dir(&self, v: V3) -> V3 {
        v3(self.x.dot(v), self.y.dot(v), self.z.dot(v))
    }
    /// `self` applied after `o`.
    pub fn after(&self, o: &Affine) -> Affine {
        Affine { x: self.dir(o.x), y: self.dir(o.y), z: self.dir(o.z), t: self.point(o.t) }
    }
    pub fn shift(t: V3) -> Affine {
        Affine { t, ..Affine::ID }
    }
    /// Turn by `deg` about the line through `p` along `axis` (right-hand rule).
    pub fn turn(p: V3, axis: V3, deg: f32) -> Affine {
        let k = axis.unit();
        let (s, c) = deg.to_radians().sin_cos();
        let col = |v: V3| v * c + k.cross(v) * s + k * (k.dot(v) * (1.0 - c));
        let r = Affine { x: col(Affine::ID.x), y: col(Affine::ID.y), z: col(Affine::ID.z), t: V3::ZERO };
        Affine { t: p - r.dir(p), ..r }
    }
    /// Translation, unit quaternion (x, y, z, w) and scale, as glTF nodes store them.
    pub fn trs(t: V3, q: [f32; 4], s: V3) -> Affine {
        let [x, y, z, w] = q;
        Affine {
            x: v3(1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y + z * w), 2.0 * (x * z - y * w)) * s.x,
            y: v3(2.0 * (x * y - z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z + x * w)) * s.y,
            z: v3(2.0 * (x * z + y * w), 2.0 * (y * z - x * w), 1.0 - 2.0 * (x * x + y * y)) * s.z,
            t,
        }
    }
    /// Inverse, or None when the transform flattens space.
    pub fn inverse(&self) -> Option<Affine> {
        let (r0, r1, r2) = (self.y.cross(self.z), self.z.cross(self.x), self.x.cross(self.y));
        let det = self.x.dot(r0);
        if det.abs() < 1e-20 || !det.is_finite() {
            return None;
        }
        let k = 1.0 / det;
        let inv = Affine {
            x: v3(r0.x, r1.x, r2.x) * k,
            y: v3(r0.y, r1.y, r2.y) * k,
            z: v3(r0.z, r1.z, r2.z) * k,
            t: V3::ZERO,
        };
        Some(Affine { t: -inv.dir(self.t), ..inv })
    }
}

#[cfg(test)]
mod tests {
    use super::{v3, Affine};

    #[test]
    fn turn_and_inverse_agree() {
        let a = Affine::turn(v3(1.0, 2.0, 3.0), v3(0.0, 1.0, 0.0), 90.0);
        // a right-hand quarter turn about +Y carries +X to -Z
        assert!((a.dir(v3(1.0, 0.0, 0.0)) - v3(0.0, 0.0, -1.0)).len() < 1e-6);
        assert!((a.point(v3(1.0, 9.0, 3.0)) - v3(1.0, 9.0, 3.0)).len() < 1e-5, "points on the axis stay put");
        let inv = a.inverse().expect("a turn is invertible");
        let p = v3(4.0, -2.0, 0.5);
        assert!((inv.point(a.point(p)) - p).len() < 1e-5);
    }
}
