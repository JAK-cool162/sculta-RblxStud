//! The ray tracer: places the models for one instant, follows rays through them and shades what they hit.
use crate::bvh::{Aabb, Bvh};
use crate::gltf::{Mesh, Model};
use crate::math::{v3, Affine, V3};
use crate::shot::{CameraKey, Ground, Lamp, Shot};
use crate::sky::{ground_at, Sky};
use rayon::prelude::*;

/// One mesh of one node, where it stands before anything moves.
struct Part<'a> {
    mesh: &'a Mesh,
    model: &'a Model,
    /// From the resting scene back to the mesh, for its normals.
    to_mesh: Affine,
}

/// A triangle laid out for intersection: one corner and two edges, and where it came from.
#[derive(Clone, Copy)]
struct Tri {
    p: V3,
    e1: V3,
    e2: V3,
    id: u32,
    part: u32,
}

/// Parts that always move together share one tree, so a ray does not have to try each of them.
struct Group {
    tris: Vec<Tri>,
    bvh: Bvh,
    tracks: Vec<usize>,
    /// Model and node, when the animation stored in the file moves it.
    animated: Option<(usize, usize)>,
}

/// Everything in a shot that does not change from frame to frame.
pub struct Stage<'a> {
    shot: &'a Shot,
    models: &'a [Model],
    parts: Vec<Part<'a>>,
    groups: Vec<Group>,
    /// Place and pose of each node at time 0, which the groups' triangles are stored in.
    rest: Vec<Vec<Affine>>,
    sky: Sky,
    pub floor: f32,
    /// Rough size of the models, for tolerances and haze.
    pub span: f32,
}

struct Instance<'a> {
    group: &'a Group,
    to_world: Affine,
    to_rest: Affine,
}

struct LampNow<'a> {
    lamp: &'a Lamp,
    at: V3,
    dir: V3,
    /// Shrinks with the part that carries it, so a lamp on a hidden part is off.
    power: f32,
}

/// The scene at one instant.
pub struct Moment<'a> {
    stage: &'a Stage<'a>,
    instances: Vec<Instance<'a>>,
    top: Bvh,
    lamps: Vec<LampNow<'a>>,
}

#[derive(Clone, Copy)]
struct Hit {
    t: f32,
    /// Instance, triangle (its place in the group) and position in it; None means the ground.
    spot: Option<(u32, u32, f32, f32)>,
}

struct Surface {
    p: V3,
    /// True face normal, turned toward the viewer.
    face: V3,
    n: V3,
    base: V3,
    alpha: f32,
    metallic: f32,
    rough: f32,
    emissive: V3,
    coat: f32,
}

/// What one camera ray saw.
#[derive(Clone, Copy, Default)]
pub struct Seen {
    pub light: V3,
    pub albedo: V3,
    pub normal: V3,
    pub depth: f32,
}

/// Evenly spread random numbers: each use gets its own golden-ratio sequence with a per-pixel start.
pub struct Dice {
    seed: u32,
    sample: u32,
    used: u32,
}

impl Dice {
    pub fn new(x: usize, y: usize, frame: u32, sample: u32) -> Dice {
        let mut h = (x as u32).wrapping_mul(0x9E37_79B1) ^ (y as u32).wrapping_mul(0x85EB_CA77);
        h ^= frame.wrapping_mul(0xC2B2_AE3D);
        Dice { seed: (h ^ (h >> 15)).wrapping_mul(0x2C1B_3C6D), sample, used: 0 }
    }
    pub fn roll(&mut self) -> f32 {
        self.used += 1;
        let mut h = self.seed ^ self.used.wrapping_mul(0x27D4_EB2F);
        h = (h ^ (h >> 16)).wrapping_mul(0x7FEB_352D);
        h = (h ^ (h >> 15)).wrapping_mul(0x846C_A68B);
        h ^= h >> 16;
        // fixed-point golden ratio (and a second irrational for the paired roll): wraps instead of losing bits
        let step = if self.used & 1 == 0 { 0xC13F_A9A9u32 } else { 0x91E1_0DA5 };
        (h.wrapping_add(self.sample.wrapping_mul(step)) >> 8) as f32 / 16_777_216.0
    }
    fn disc(&mut self) -> (f32, f32) {
        let (r, a) = (self.roll().sqrt(), self.roll() * std::f32::consts::TAU);
        (r * a.cos(), r * a.sin())
    }
}

/// A node is part of `want` ("name" or "model:name", matched from the start) when it or a parent matches.
fn belongs(shot: &Shot, model: usize, nodes: &Model, node: usize, want: &str) -> bool {
    let want = match want.split_once(':') {
        Some((m, rest)) if shot.models[model].name == m => rest,
        Some(_) => return false,
        None => want,
    };
    let mut at = Some(node);
    while let Some(i) = at {
        if nodes.nodes[i].name.starts_with(want) {
            return true;
        }
        at = nodes.nodes[i].parent;
    }
    false
}

impl<'a> Stage<'a> {
    pub fn new(shot: &'a Shot, models: &'a [Model]) -> Result<Stage<'a>, String> {
        let rest: Vec<Vec<Affine>> = (models.iter().zip(&shot.models))
            .map(|(m, placed)| m.pose(0.0).iter().map(|p| placed.place.after(p)).collect())
            .collect();
        let mut parts = Vec::new();
        let mut used = vec![false; shot.tracks.len()];
        type Key = (Vec<usize>, Option<(usize, usize)>);
        let mut bundles: Vec<(Key, Vec<usize>)> = Vec::new();
        for (m, model) in models.iter().enumerate() {
            for (n, node) in model.nodes.iter().enumerate() {
                let tracks: Vec<usize> =
                    (0..shot.tracks.len()).filter(|t| belongs(shot, m, model, n, &shot.tracks[*t].node)).collect();
                tracks.iter().for_each(|t| used[*t] = true);
                let key = (tracks, model.is_animated(n).then_some((m, n)));
                for k in &node.meshes {
                    // a part scaled to nothing is simply not there
                    let Some(to_mesh) = rest[m][n].inverse() else { continue };
                    match bundles.iter_mut().find(|b| b.0 == key) {
                        Some(b) => b.1.push(parts.len()),
                        None => bundles.push((key.clone(), vec![parts.len()])),
                    }
                    parts.push((Part { mesh: &model.meshes[*k], model, to_mesh }, rest[m][n]));
                }
            }
        }
        if let Some(i) = used.iter().position(|u| !u) {
            return Err(format!("track \"{}\" matches no part of any model", shot.tracks[i].node));
        }
        if parts.is_empty() {
            return Err("the models have nothing to render".into());
        }
        let groups = bundles
            .into_iter()
            .map(|((tracks, animated), members)| {
                let mut tris = Vec::with_capacity(members.iter().map(|i| parts[*i].0.mesh.index.len()).sum());
                for i in members {
                    let (part, stand) = &parts[i];
                    let corner = |k: u32| stand.point(part.mesh.pos[k as usize]);
                    tris.extend(part.mesh.index.iter().zip(0u32..).map(|(t, id)| {
                        let [a, b, c] = t.map(corner);
                        Tri { p: a, e1: b - a, e2: c - a, id, part: i as u32 }
                    }));
                }
                let boxes: Vec<Aabb> = tris
                    .par_iter()
                    .map(|t| {
                        let mut b = Aabb { lo: t.p, hi: t.p };
                        b.grow(t.p + t.e1);
                        b.grow(t.p + t.e2);
                        b
                    })
                    .collect();
                let bvh = Bvh::build(&boxes);
                let tris = bvh.order.iter().map(|i| tris[*i as usize]).collect();
                Group { tris, bvh, tracks, animated }
            })
            .collect();
        let parts = parts.into_iter().map(|p| p.0).collect();
        let sky = Sky::new(shot.light);
        let mut stage = Stage { shot, models, parts, groups, rest, sky, floor: 0.0, span: 1.0 };
        let start = stage.moment(0.0).top.bounds();
        stage.floor = shot.floor.unwrap_or(start.lo.y);
        stage.span = (start.hi - start.lo).len().max(1e-6);
        Ok(stage)
    }

    pub fn exposure(&self) -> f32 {
        self.sky.exposure
    }

    /// Movement the shot's tracks give to `name` at time `t`.
    pub fn carry(&self, name: &str, t: f32) -> Affine {
        let mut m = Affine::ID;
        let owner = self.models.iter().enumerate().find(|(i, model)| {
            (0..model.nodes.len()).any(|n| belongs(self.shot, *i, model, n, name))
        });
        let Some((i, model)) = owner else { return m };
        let Some(node) = (0..model.nodes.len()).find(|n| belongs(self.shot, i, model, *n, name)) else { return m };
        for track in self.shot.tracks.iter().filter(|k| belongs(self.shot, i, model, node, &k.node)) {
            m = track.at(t).after(&m);
        }
        m
    }

    pub fn moment(&self, t: f32) -> Moment<'_> {
        let poses: Vec<Vec<Affine>> =
            self.models.iter().map(|m| if m.channels.is_empty() { Vec::new() } else { m.pose(t) }).collect();
        let moves: Vec<Affine> = self.shot.tracks.iter().map(|k| k.at(t)).collect();
        let mut instances = Vec::with_capacity(self.groups.len());
        let mut boxes = Vec::with_capacity(self.groups.len());
        for group in &self.groups {
            let mut to_world = Affine::ID;
            if let Some((m, n)) = group.animated {
                let Some(back) = self.rest[m][n].inverse() else { continue };
                to_world = self.shot.models[m].place.after(&poses[m][n]).after(&back);
            }
            for i in &group.tracks {
                to_world = moves[*i].after(&to_world);
            }
            let Some(to_rest) = to_world.inverse() else { continue };
            let b = group.bvh.bounds();
            let mut world = Aabb::EMPTY;
            for i in 0..8 {
                let pick = |bit: usize, lo: f32, hi: f32| if i >> bit & 1 == 0 { lo } else { hi };
                world.grow(to_world.point(v3(
                    pick(0, b.lo.x, b.hi.x),
                    pick(1, b.lo.y, b.hi.y),
                    pick(2, b.lo.z, b.hi.z),
                )));
            }
            boxes.push(world);
            instances.push(Instance { group, to_world, to_rest });
        }
        let lamps = self
            .shot
            .lamps
            .iter()
            .map(|lamp| {
                let m = lamp.node.as_ref().map_or(Affine::ID, |n| self.carry(n, t));
                LampNow { lamp, at: m.point(lamp.at), dir: m.dir(lamp.dir).unit(), power: lamp.power * m.x.len() }
            })
            .collect();
        let top = Bvh::build(&boxes);
        Moment { stage: self, instances, top, lamps }
    }
}

/// Reflectance and energy left after a rough mirror bounce (Karis' fit of the split-sum integral).
fn mirror_share(f0: V3, rough: f32, facing: f32) -> V3 {
    let r = v3(-rough + 1.0, -0.0275 * rough + 0.0425, 0.022 * rough + 1.04);
    let a = (r.x * r.x).min(2.0f32.powf(-9.28 * facing)) * r.x + r.y;
    f0 * (-1.04 * a + r.z) + V3::splat((1.04 * a - 0.572 * rough + 0.022 * rough).max(0.0))
}

/// GGX highlight times the cosine, for light from `l`.
fn highlight(n: V3, v: V3, l: V3, rough: f32, f0: V3) -> V3 {
    let h = (v + l).unit();
    let (nl, nv, nh, vh) = (n.dot(l).max(0.0), n.dot(v).max(1e-3), n.dot(h).max(0.0), v.dot(h).max(0.0));
    let a2 = rough.max(0.045).powi(4);
    let d = a2 / (std::f32::consts::PI * (nh * nh * (a2 - 1.0) + 1.0).powi(2));
    let k = (rough + 1.0).powi(2) / 8.0;
    let g = 0.25 / ((nl * (1.0 - k) + k) * (nv * (1.0 - k) + k));
    (f0 + (V3::ONE - f0) * (1.0 - vh).powi(5)) * (d * g * nl)
}

impl Moment<'_> {
    pub fn bounds(&self) -> Aabb {
        self.top.bounds()
    }

    fn eps(&self) -> f32 {
        self.stage.span * 2e-5
    }

    fn nearest(&self, o: V3, d: V3, near: f32) -> Option<Hit> {
        let mut best = Hit { t: f32::MAX, spot: None };
        self.top.walk(o, d, f32::MAX, |first, count, mut far| {
            for i in &self.top.order[first..first + count] {
                let inst = &self.instances[*i as usize];
                let (lo, ld) = (inst.to_rest.point(o), inst.to_rest.dir(d));
                inst.group.bvh.walk(lo, ld, far, |first, count, mut far_in| {
                    for (k, tri) in inst.group.tris[first..first + count].iter().enumerate() {
                        if let Some((t, u, v)) = tri.meet(lo, ld) {
                            if t > near && t < far_in {
                                far_in = t;
                                best = Hit { t, spot: Some((*i, (first + k) as u32, u, v)) };
                            }
                        }
                    }
                    far = far.min(far_in);
                    far_in
                });
            }
            far
        });
        if self.stage.shot.ground != Ground::None && d.y < 0.0 {
            let t = (self.stage.floor - o.y) / d.y;
            if t > near && t < best.t {
                best = Hit { t, spot: None };
            }
        }
        (best.t < f32::MAX).then_some(best)
    }

    /// Share of light that gets from `o` along `d` for a distance `far` (glass lets some through).
    fn open(&self, o: V3, d: V3, far: f32) -> f32 {
        let mut left = 1.0f32;
        let near = self.eps();
        self.top.walk(o, d, far, |first, count, far| {
            for i in &self.top.order[first..first + count] {
                let inst = &self.instances[*i as usize];
                let (lo, ld) = (inst.to_rest.point(o), inst.to_rest.dir(d));
                inst.group.bvh.walk(lo, ld, far, |first, count, far| {
                    for tri in &inst.group.tris[first..first + count] {
                        let Some((_, u, v)) = tri.meet(lo, ld).filter(|h| h.0 > near && h.0 < far) else { continue };
                        let part = &self.stage.parts[tri.part as usize];
                        let mat = &part.model.materials[part.mesh.material];
                        let mut solid = mat.alpha;
                        if let Some(tex) = mat.base_tex.filter(|_| mat.alpha < 1.0 || mat.cutoff > 0.0) {
                            let a = part.model.textures[tex].sample(part.mesh.uv(tri.id, u, v), 0.0, true).1;
                            solid = if mat.cutoff > 0.0 { f32::from(u8::from(a >= mat.cutoff)) } else { solid * a };
                        }
                        left *= 1.0 - solid;
                        if left < 0.01 {
                            return -1.0;
                        }
                    }
                    far
                });
                if left < 0.01 {
                    left = 0.0;
                    return -1.0;
                }
            }
            far
        });
        left
    }

    /// `blur` is how wide one pixel is at distance 1, for picking texture detail.
    fn surface(&self, o: V3, d: V3, hit: Hit, blur: f32, dist: f32) -> Surface {
        let p = o + d * hit.t;
        let Some((inst, tri, u, v)) = hit.spot else {
            let (base, rough, n) = ground_at(self.stage.shot.ground, p.x, p.z, blur * dist);
            let face = v3(0.0, 1.0, 0.0);
            return Surface { p, face, n, base, alpha: 1.0, metallic: 0.0, rough, emissive: V3::ZERO, coat: 0.0 };
        };
        let inst = &self.instances[inst as usize];
        let hit_tri = &inst.group.tris[tri as usize];
        let (tri, e1, e2) = (hit_tri.id, hit_tri.e1, hit_tri.e2);
        let part = &self.stage.parts[hit_tri.part as usize];
        let (mesh, mat) = (part.mesh, &part.model.materials[part.mesh.material]);
        let corner = mesh.index[tri as usize];
        let w = 1.0 - u - v;
        let up = |n: V3| inst.to_rest.transpose_dir(n).unit();
        let mut face = up(e1.cross(e2));
        let mut n = if mesh.normals.is_empty() {
            face
        } else {
            let own = if mesh.per_corner { [tri * 3, tri * 3 + 1, tri * 3 + 2] } else { corner };
            let [a, b, c] = own.map(|i| mesh.normals[i as usize]);
            up(part.to_mesh.transpose_dir(a * w + b * u + c * v))
        };
        if face.dot(d) > 0.0 {
            face = -face;
        }
        if n.dot(face) < 0.0 {
            n = -n;
        }
        let mut s = Surface {
            p,
            face,
            n,
            base: mat.base,
            alpha: mat.alpha,
            metallic: mat.metallic,
            rough: mat.roughness,
            emissive: mat.emissive,
            coat: mat.clearcoat,
        };
        if !mesh.colours.is_empty() {
            let [a, b, c] = corner.map(|i| mesh.colours[i as usize]);
            s.base = s.base * (a * w + b * u + c * v);
        }
        if !mesh.uvs.is_empty() {
            let uv = mesh.uv(tri, u, v);
            let [a, b, c] = corner.map(|i| mesh.uvs[i as usize]);
            let (du1, dv1, du2, dv2) = (b[0] - a[0], b[1] - a[1], c[0] - a[0], c[1] - a[1]);
            let det = du1 * dv2 - du2 * dv1;
            let (w1, w2) = (inst.to_world.dir(e1), inst.to_world.dir(e2));
            let per_metre = (det.abs() / w1.cross(w2).len().max(1e-12)).sqrt();
            let step = per_metre * blur * dist / face.dot(d).abs().max(0.15).sqrt();
            let get = |tex: usize, colour: bool| {
                let t = &part.model.textures[tex];
                t.sample(uv, t.level_for(step), colour)
            };
            if let Some(tex) = mat.base_tex {
                let (c, a) = get(tex, true);
                s.base = s.base * c;
                s.alpha *= a;
            }
            if let Some(tex) = mat.mr_tex {
                let m = get(tex, false).0;
                s.rough *= m.y;
                s.metallic *= m.z;
            }
            if let Some(tex) = mat.emissive_tex {
                s.emissive = s.emissive * get(tex, true).0;
            }
            if let Some(tex) = mat.normal_tex.filter(|_| det.abs() > 1e-20) {
                let m = get(tex, false).0 * 2.0 - V3::ONE;
                let tan = (w1 * dv2 - w2 * dv1) * (1.0 / det);
                let bit = (w2 * du1 - w1 * du2) * (1.0 / det);
                // glTF: green points up the image, and v runs down it
                let tan = (tan - n * n.dot(tan)).unit();
                let bit = (bit - n * n.dot(bit)).unit();
                let bent = (tan * (m.x * mat.normal_scale) - bit * (m.y * mat.normal_scale) + n * m.z.max(0.05)).unit();
                if bent.dot(face) > 0.0 {
                    s.n = bent;
                }
            }
        }
        if mat.cutoff > 0.0 {
            s.alpha = f32::from(u8::from(s.alpha >= mat.cutoff));
        }
        s.rough = s.rough.clamp(0.03, 1.0);
        s
    }

    /// Light straight from the sun and the lamps.
    fn direct(&self, s: &Surface, v: V3, dice: &mut Dice) -> V3 {
        let sky = &self.stage.sky;
        let f0 = V3::splat(0.04).lerp(s.base, s.metallic);
        let diffuse = s.base * ((1.0 - s.metallic) * s.alpha / std::f32::consts::PI);
        let reach = |l: V3| {
            let mut out = diffuse * s.n.dot(l).max(0.0) + highlight(s.n, v, l, s.rough, f0).min(V3::splat(0.30));
            if s.coat > 0.0 {
                // the sun in a perfect mirror would be a blinding white patch: cap it at a bright glint
                out += (highlight(s.n, v, l, 0.12, V3::splat(0.04)) * s.coat).min(V3::splat(0.10));
            }
            out
        };
        let start = s.p + s.face * self.eps();
        let mut sum = V3::ZERO;
        let (a, b) = sky.sun_dir.frame();
        let (x, y) = dice.disc();
        let l = (sky.sun_dir + (a * x + b * y) * sky.sun_size).unit();
        if s.face.dot(l) > 0.0 {
            sum += reach(l) * sky.sun * (std::f32::consts::PI * self.open(start, l, f32::MAX));
        }
        for lamp in self.lamps.iter().filter(|l| l.power > 0.0) {
            let to = lamp.at - s.p;
            let dist = to.len().max(1e-4);
            let l = to * (1.0 / dist);
            if s.face.dot(l) <= 0.0 {
                continue;
            }
            let mut k = lamp.power / (dist * dist);
            if let Some(cone) = lamp.lamp.cone {
                let (inner, outer) = ((cone * 0.6).to_radians().cos(), cone.to_radians().cos());
                k *= ((-l.dot(lamp.dir) - outer) / (inner - outer).max(1e-4)).clamp(0.0, 1.0).powi(2);
            }
            if k > 1e-4 {
                sum += reach(l) * lamp.lamp.colour * (k * self.open(start, l, dist));
            }
        }
        sum
    }

    /// A stand-in for light bounced around the scene, without tracing it: the sky's average, and a share of each
    /// lamp that also reaches into its shadows.
    fn fill(&self, s: &Surface) -> V3 {
        let mut sum = self.stage.sky.ambient * (0.6 + 0.4 * s.n.y);
        for lamp in &self.lamps {
            let to = lamp.at - s.p;
            let dist = to.len().max(0.5);
            let side = 0.6 + 0.4 * s.n.dot(to * (1.0 / dist));
            sum += lamp.lamp.colour * (lamp.power.max(0.0) / (dist * dist) * side * 0.05);
        }
        sum
    }

    /// Light arriving at a surface along a bounce ray: the sky, or a simpler shading of what is in the way.
    fn bounce(&self, o: V3, d: V3, blur: f32, dice: &mut Dice) -> V3 {
        let sky = &self.stage.sky;
        let mut through = V3::ONE;
        let mut sum = V3::ZERO;
        let mut o = o;
        for _ in 0..3 {
            let Some(hit) = self.nearest(o, d, self.eps()) else {
                return sum + through * sky.light(d, false);
            };
            let s = self.surface(o, d, hit, blur, hit.t);
            let up = 0.6 + 0.4 * s.n.y;
            let mirror = mirror_share(V3::splat(0.04).lerp(s.base, s.metallic), s.rough, s.n.dot(-d).max(0.0));
            let ambient = sky.ambient * (s.base * ((1.0 - s.metallic) * up * s.alpha)) + mirror * sky.ambient * 0.5;
            let mut here = s.emissive + self.direct(&s, -d, dice) + ambient;
            if hit.spot.is_none() {
                let (k, c) = sky.haze(d, hit.t, self.stage.span);
                here = here.lerp(c, k);
            }
            sum += through * here;
            if s.alpha > 0.99 {
                return sum;
            }
            through = through * (s.base * 0.5 + V3::splat(0.5)) * (1.0 - s.alpha);
            o = s.p;
        }
        sum
    }

    /// Follow one camera ray.
    pub fn look(&self, o: V3, d: V3, blur: f32, dice: &mut Dice) -> Seen {
        let sky = &self.stage.sky;
        let mut seen = Seen { depth: f32::MAX, ..Seen::default() };
        let mut through = V3::ONE;
        let (mut o, mut dist) = (o, 0.0);
        for layer in 0..12 {
            let Some(hit) = self.nearest(o, d, self.eps()) else {
                seen.light += through * sky.light(d, true);
                if layer == 0 {
                    seen.albedo = V3::ONE;
                }
                break;
            };
            dist += hit.t;
            let s = self.surface(o, d, hit, blur, dist);
            let v = -d;
            let facing = s.n.dot(v).max(1e-3);
            let start = s.p + s.face * self.eps();
            let mut here = s.emissive + self.direct(&s, v, dice);

            // soft light from all around
            let matte = s.base * ((1.0 - s.metallic) * s.alpha);
            let (r, h) = (dice.disc(), s.n.frame());
            // reflections, blurred by roughness; on dull surfaces they are close enough to the soft light to share
            // its ray
            let f0 = V3::splat(0.04).lerp(s.base, s.metallic);
            let share = mirror_share(f0, s.rough, facing);
            let dull = s.rough > 0.55;
            if matte.max_part() > 0.002 || dull {
                let up = (1.0 - r.0 * r.0 - r.1 * r.1).max(0.0).sqrt();
                let dir = h.0 * r.0 + h.1 * r.1 + s.n * up;
                if self.stage.shot.simple {
                    here += (matte + share) * self.fill(&s);
                } else if dir.dot(s.face) > 0.0 {
                    let soft = if dull { matte + share } else { matte };
                    here += soft * self.bounce(start, dir, 1.0, dice).min(V3::splat(6.0));
                }
            }
            let mirror = |rough: f32, dice: &mut Dice| {
                let a = rough * rough;
                let (u, w) = (dice.roll(), dice.roll() * std::f32::consts::TAU);
                let cos = ((1.0 - u) / (1.0 + (a * a - 1.0) * u)).sqrt();
                let sin = (1.0 - cos * cos).max(0.0).sqrt();
                let (x, y) = s.n.frame();
                let half = x * (sin * w.cos()) + y * (sin * w.sin()) + s.n * cos;
                let mut dir = d.reflect(half);
                let below = dir.dot(s.face);
                if below <= 0.0 {
                    dir = (dir - s.face * (below * 1.02 - 0.001)).unit();
                }
                self.bounce(start, dir, blur + a * 0.5, dice).min(V3::splat(12.0))
            };
            // simple light keeps real reflections only where they make the look: on metal
            let mirrors = !self.stage.shot.simple || s.metallic > 0.3;
            if mirrors && !dull && share.max_part() > 0.01 && !(s.coat > 0.0 && s.metallic < 0.3) {
                here += share * mirror(s.rough, dice);
            }
            let mut glance = 0.04 + 0.96 * (1.0 - facing).powi(5);
            if s.coat > 0.0 {
                let k = glance * s.coat;
                here = here * (1.0 - k) + mirror(0.03, dice) * k;
            }
            if hit.spot.is_none() {
                let (k, c) = sky.haze(d, dist, self.stage.span);
                here = here.lerp(c, k);
            }
            if layer == 0 || (seen.depth == f32::MAX && s.alpha > 0.5) {
                seen.albedo = s.base * s.alpha + V3::splat(1.0 - s.alpha);
                seen.normal = s.n;
                seen.depth = dist;
            }
            seen.light += through * here;
            if s.alpha > 0.99 {
                break;
            }
            glance = if s.rough < 0.5 { glance } else { 0.0 };
            through = through * V3::ONE.lerp(s.base * 0.7 + V3::splat(0.3), s.alpha) * ((1.0 - s.alpha) * (1.0 - glance));
            if through.max_part() < 0.01 {
                break;
            }
            o = s.p;
        }
        if !(seen.light.x + seen.light.y + seen.light.z).is_finite() {
            seen.light = V3::ZERO;
        }
        seen
    }
}

impl Tri {
    /// Distance and position where a ray meets the triangle (Moller-Trumbore, both sides).
    fn meet(&self, o: V3, d: V3) -> Option<(f32, f32, f32)> {
        let p = d.cross(self.e2);
        let det = self.e1.dot(p);
        if det == 0.0 {
            return None;
        }
        let k = 1.0 / det;
        let s = o - self.p;
        let u = s.dot(p) * k;
        if !(0.0..=1.0).contains(&u) {
            return None;
        }
        let q = s.cross(self.e1);
        let v = d.dot(q) * k;
        if v < 0.0 || u + v > 1.0 {
            return None;
        }
        Some((self.e2.dot(q) * k, u, v))
    }
}

impl Mesh {
    fn uv(&self, tri: u32, u: f32, v: f32) -> [f32; 2] {
        if self.uvs.is_empty() {
            return [0.0; 2];
        }
        let [a, b, c] = self.index[tri as usize].map(|i| self.uvs[i as usize]);
        let w = 1.0 - u - v;
        [a[0] * w + b[0] * u + c[0] * v, a[1] * w + b[1] * u + c[1] * v]
    }
}

/// Pixels of one frame, before tone mapping.
pub struct Frame {
    pub w: usize,
    pub h: usize,
    pub px: Vec<Seen>,
    /// Variance of each pixel's brightness: how much noise is left in it.
    pub noise: Vec<f32>,
}

pub fn render(moments: &[Moment], cams: &[CameraKey], size: [usize; 2], samples: u32, frame: u32) -> Frame {
    let [w, h] = size;
    let lens: Vec<(V3, V3, V3, V3, f32)> = cams
        .iter()
        .map(|c| {
            let f = (c.look - c.pos).unit();
            let side = f.cross(v3(0.0, 1.0, 0.0));
            // looking straight up or down leaves no level horizon: any sideways direction will do
            let side = if side.len() < 1e-4 { v3(1.0, 0.0, 0.0) } else { side.unit() };
            (c.pos, f, side, side.cross(f), (c.fov.to_radians() * 0.5).tan())
        })
        .collect();
    let rows: Vec<(Seen, f32)> = (0..w * h)
        .into_par_iter()
        .with_min_len(64)
        .map(|i| {
            let (x, y) = (i % w, i / w);
            let mut sum = Seen::default();
            let (mut mean, mut sq, mut done) = (0.0f32, 0.0f32, 0);
            for s in 0..samples {
                let mut dice = Dice::new(x, y, frame, s);
                // walk through the shutter time in bit-reversed order, so any few samples already span it
                let k = ((u64::from(s.reverse_bits()) * moments.len() as u64) >> 32) as usize;
                let (pos, f, side, up, half) = lens[k];
                let px = 2.0 * half / h as f32;
                let sx = (x as f32 + dice.roll() - w as f32 * 0.5) * px;
                let sy = (h as f32 * 0.5 - y as f32 - dice.roll()) * px;
                let one = moments[k].look(pos, (f + side * sx + up * sy).unit(), px, &mut dice);
                let l = (one.light.luma() / (one.albedo.luma() + 0.05)).min(20.0);
                mean += l;
                sq += l * l;
                // averaging compressed values keeps single very bright samples from sparkling
                let c = 1.0 / (1.0 + one.light.max_part() * 0.15);
                sum.light += one.light * c;
                sum.albedo += one.albedo;
                sum.normal += one.normal;
                sum.depth += one.depth.min(1e6);
                done = s + 1;
                // pixels that have settled (most ground and sky) need no more rays
                if done >= 4 && done % 4 == 0 {
                    let m = mean / done as f32;
                    let error = (sq / done as f32 - m * m).max(0.0) / done as f32;
                    if error < (0.012 * m + 0.002).powi(2) {
                        break;
                    }
                }
            }
            let n = 1.0 / done as f32;
            let light = sum.light * n;
            let light = light * (1.0 / (1.0 - light.max_part() * 0.15).max(0.01));
            let var = (sq * n - (mean * n).powi(2)).max(0.0) * n;
            (Seen { light, albedo: sum.albedo * n, normal: sum.normal * n, depth: sum.depth * n }, var)
        })
        .collect();
    let (px, noise) = rows.into_iter().unzip();
    Frame { w, h, px, noise }
}

#[cfg(test)]
mod tests {
    use super::{render, Stage};
    use crate::gltf::{tests::door, Model};
    use crate::math::{v3, V3};
    use crate::shot::{CameraKey, Film, Shot};
    use std::path::Path;

    fn shot(extra: &str) -> Shot {
        let text = format!(r#"{{"shots":[{{"models":[{{"file":"a.glb","name":"a"}}]{extra}}}]}}"#);
        Film::parse(&text, Path::new(".")).expect("valid shot").shots.remove(0)
    }

    /// Mean brightness of a small patch of the scene.
    fn patch(stage: &Stage, t: f32, pos: V3, look: V3) -> f32 {
        let cam = CameraKey { t: 0.0, pos, look, fov: 1.0 };
        let f = render(&[stage.moment(t)], &[cam], [8, 8], 32, 0);
        f.px.iter().map(|p| p.light.luma()).sum::<f32>() / 64.0
    }

    #[test]
    fn walls_cast_shadows_that_move_with_them() {
        let models = [Model::read(&door(), None).expect("valid model")];
        // the sun stands toward (0.55, 0.72, 0.42), so the wall's shadow falls toward -x, -z
        let shot = shot(r#","tracks":[{"node":"a:","move":[[0,[0,0,0]],[1,[50,0,0]]]}]"#);
        let mut still = Model::read(&door(), None).expect("valid model");
        still.channels.clear();
        let still = [still];
        let stage = Stage::new(&shot, &still).expect("a stage");
        let spot = v3(10.5 - 0.55 * 0.4 / 0.72, 0.0, -0.42 * 0.4 / 0.72);
        let from = spot + v3(-0.5, 4.0, -3.0);
        let (shade, sun) = (patch(&stage, 0.0, from, spot), patch(&stage, 1.0, from, spot));
        assert!(shade < sun * 0.45, "shadow {shade} against sunlit {sun}");
        assert!(Stage::new(&shot, &models).is_ok(), "also with a stored animation");
    }

    #[test]
    fn a_track_that_matches_nothing_is_an_error() {
        let models = [Model::read(&door(), None).expect("valid model")];
        let shot = shot(r#","tracks":[{"node":"dor","turn":[[0,0],[1,9]]}]"#);
        assert!(Stage::new(&shot, &models).err().unwrap_or_default().contains("\"dor\""));
    }
}
