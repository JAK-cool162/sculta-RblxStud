//! Bounding volume hierarchy: binned SAH, built in parallel. Used for triangles inside each mesh and again
//! for the meshes in the scene, so moving parts only rebuild the small top level.
use crate::math::V3;

#[derive(Clone, Copy, Debug)]
pub struct Aabb {
    pub lo: V3,
    pub hi: V3,
}

impl Aabb {
    pub const EMPTY: Aabb = Aabb { lo: V3::splat(f32::INFINITY), hi: V3::splat(f32::NEG_INFINITY) };
    pub fn grow(&mut self, p: V3) {
        self.lo = self.lo.min(p);
        self.hi = self.hi.max(p);
    }
    pub fn join(&mut self, o: &Aabb) {
        self.lo = self.lo.min(o.lo);
        self.hi = self.hi.max(o.hi);
    }
    pub fn centre(&self) -> V3 {
        (self.lo + self.hi) * 0.5
    }
    fn half_area(&self) -> f32 {
        let d = self.hi - self.lo;
        if d.x < 0.0 {
            0.0
        } else {
            d.x * d.y + d.y * d.z + d.z * d.x
        }
    }
    /// Entry distance of a ray, or infinity when it misses or enters beyond `far`.
    fn enter(&self, o: V3, inv: V3, far: f32) -> f32 {
        let a = (self.lo - o) * inv;
        let b = (self.hi - o) * inv;
        let (lo, hi) = (a.min(b), a.max(b));
        let near = lo.max_part().max(0.0);
        // widen a little so rays along a face are not lost to rounding
        let exit = hi.x.min(hi.y).min(hi.z).min(far) * 1.000_001;
        if near <= exit {
            near
        } else {
            f32::INFINITY
        }
    }
}

/// Leaf when `count > 0` (primitives `next..next + count`); otherwise the left child follows this node and
/// the right child is at `next`.
#[derive(Clone, Copy)]
struct Node {
    bounds: Aabb,
    next: u32,
    count: u32,
}

pub struct Bvh {
    nodes: Vec<Node>,
    /// Primitive numbers in leaf order.
    pub order: Vec<u32>,
}

const BINS: usize = 16;
const LEAF: usize = 4;
const PARALLEL: usize = 8192;

impl Bvh {
    pub fn build(boxes: &[Aabb]) -> Bvh {
        let mut items: Vec<(Aabb, u32)> = boxes.iter().zip(0u32..).map(|(b, i)| (*b, i)).collect();
        let nodes = if items.is_empty() { Vec::new() } else { split(&mut items, 0, 0) };
        Bvh { nodes, order: items.iter().map(|i| i.1).collect() }
    }

    pub fn bounds(&self) -> Aabb {
        self.nodes.first().map_or(Aabb::EMPTY, |n| n.bounds)
    }

    /// Visit the leaves a ray passes through, nearest first. `leaf(first, count, far)` returns the new far
    /// limit; return a negative number to stop.
    pub fn walk(&self, o: V3, d: V3, mut far: f32, mut leaf: impl FnMut(usize, usize, f32) -> f32) {
        let inv = V3 { x: 1.0 / d.x, y: 1.0 / d.y, z: 1.0 / d.z };
        let Some(root) = self.nodes.first() else { return };
        let mut stack = [(0u32, 0.0f32); 64];
        let mut top = 0;
        let mut at = 0usize;
        if root.bounds.enter(o, inv, far) == f32::INFINITY {
            return;
        }
        loop {
            let node = &self.nodes[at];
            if node.count > 0 {
                far = leaf(node.next as usize, node.count as usize, far);
                if far < 0.0 {
                    return;
                }
            } else {
                let (l, r) = (at + 1, node.next as usize);
                let tl = self.nodes[l].bounds.enter(o, inv, far);
                let tr = self.nodes[r].bounds.enter(o, inv, far);
                let (near, far_child, t_near, t_far) = if tl <= tr { (l, r, tl, tr) } else { (r, l, tr, tl) };
                if t_far < f32::INFINITY {
                    // depth is capped below the stack size while building
                    stack[top] = (far_child as u32, t_far);
                    top += 1;
                }
                if t_near < f32::INFINITY {
                    at = near;
                    continue;
                }
            }
            loop {
                if top == 0 {
                    return;
                }
                top -= 1;
                if stack[top].1 <= far {
                    at = stack[top].0 as usize;
                    break;
                }
            }
        }
    }
}

fn split(items: &mut [(Aabb, u32)], first: usize, depth: usize) -> Vec<Node> {
    let mut bounds = Aabb::EMPTY;
    let mut mids = Aabb::EMPTY;
    for (b, _) in items.iter() {
        bounds.join(b);
        mids.grow(b.centre());
    }
    let n = items.len();
    let leaf = || vec![Node { bounds, next: first as u32, count: n as u32 }];
    if n <= LEAF {
        return leaf();
    }
    let cut = best_cut(items, &mids).filter(|_| depth < 40);
    let mid = match cut {
        Some((axis, limit)) => {
            let mut i = 0;
            for j in 0..n {
                if items[j].0.centre().axis(axis) < limit {
                    items.swap(i, j);
                    i += 1;
                }
            }
            i
        }
        None => 0,
    };
    // all centres in one spot (or a very lopsided tree): halve the list, which bounds the depth
    let mid = if mid == 0 || mid == n { n / 2 } else { mid };
    let (a, b) = items.split_at_mut(mid);
    let (left, right) = if n > PARALLEL {
        rayon::join(|| split(a, first, depth + 1), || split(b, first + mid, depth + 1))
    } else {
        (split(a, first, depth + 1), split(b, first + mid, depth + 1))
    };
    let mut out = Vec::with_capacity(1 + left.len() + right.len());
    let right_at = 1 + left.len() as u32;
    out.push(Node { bounds, next: right_at, count: 0 });
    for (part, base) in [(left, 1), (right, right_at)] {
        out.extend(part.into_iter().map(|mut m| {
            if m.count == 0 {
                m.next += base;
            }
            m
        }));
    }
    out
}

/// Cheapest binned split plane: (axis, position).
fn best_cut(items: &[(Aabb, u32)], mids: &Aabb) -> Option<(usize, f32)> {
    let mut best = (f32::INFINITY, 0, 0.0);
    for axis in 0..3 {
        let (lo, hi) = (mids.lo.axis(axis), mids.hi.axis(axis));
        let width = hi - lo;
        if width <= 0.0 || !width.is_finite() {
            continue;
        }
        let k = BINS as f32 / width;
        let mut bins = [(Aabb::EMPTY, 0usize); BINS];
        for (b, _) in items {
            let i = (((b.centre().axis(axis) - lo) * k) as usize).min(BINS - 1);
            bins[i].0.join(b);
            bins[i].1 += 1;
        }
        let mut right = [0.0f32; BINS];
        let (mut acc, mut count) = (Aabb::EMPTY, 0);
        for i in (1..BINS).rev() {
            acc.join(&bins[i].0);
            count += bins[i].1;
            right[i] = acc.half_area() * count as f32;
        }
        (acc, count) = (Aabb::EMPTY, 0);
        for i in 1..BINS {
            acc.join(&bins[i - 1].0);
            count += bins[i - 1].1;
            let cost = acc.half_area() * count as f32 + right[i];
            if count > 0 && count < items.len() && cost < best.0 {
                best = (cost, axis, lo + width * i as f32 / BINS as f32);
            }
        }
    }
    (best.0 < f32::INFINITY).then_some((best.1, best.2))
}

#[cfg(test)]
mod tests {
    use super::{Aabb, Bvh};
    use crate::math::{v3, V3};

    #[test]
    fn walk_finds_every_box_a_ray_meets() {
        // 20 000 boxes on a jittered grid (large enough for the parallel build), checked by brute force
        let boxes: Vec<Aabb> = (0..20_000u32)
            .map(|i| {
                let h = i.wrapping_mul(2_654_435_761) >> 8;
                let c = v3((i % 200) as f32, (h % 97) as f32 * 0.1, (i / 200) as f32);
                Aabb { lo: c - V3::splat(0.2), hi: c + V3::splat(0.2) }
            })
            .collect();
        let bvh = Bvh::build(&boxes);
        for k in 0..50 {
            let o = v3(-5.0, 5.0, k as f32 * 2.0);
            let d = v3(1.0, -0.013 * k as f32, 0.11).unit();
            let inv = v3(1.0 / d.x, 1.0 / d.y, 1.0 / d.z);
            let want = boxes.iter().filter(|b| b.enter(o, inv, f32::MAX) < f32::INFINITY).count();
            let mut got = 0;
            bvh.walk(o, d, f32::MAX, |first, count, far| {
                got += bvh.order[first..first + count]
                    .iter()
                    .filter(|i| boxes[**i as usize].enter(o, inv, f32::MAX) < f32::INFINITY)
                    .count();
                far
            });
            assert_eq!(got, want, "ray {k}");
        }
    }

    #[test]
    fn identical_boxes_do_not_overflow_the_stack() {
        let same = vec![Aabb { lo: V3::ZERO, hi: V3::ONE }; 5000];
        let bvh = Bvh::build(&same);
        let mut seen = 0;
        bvh.walk(v3(-1.0, 0.5, 0.5), v3(1.0, 0.0, 0.0), f32::MAX, |_, n, far| {
            seen += n;
            far
        });
        assert_eq!(seen, 5000);
    }
}
