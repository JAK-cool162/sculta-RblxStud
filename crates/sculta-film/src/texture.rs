//! PNG and JPEG textures with mip levels, sampled with wrapping and bilinear filtering.
use crate::math::{v3, V3};

pub struct Texture {
    levels: Vec<Level>,
}

struct Level {
    w: usize,
    h: usize,
    px: Vec<[u8; 4]>,
}

fn to_linear(c: f32) -> f32 {
    if c <= 0.040_45 {
        c / 12.92
    } else {
        ((c + 0.055) / 1.055).powf(2.4)
    }
}

/// sRGB byte to linear light.
fn srgb(b: u8) -> f32 {
    static LUT: std::sync::OnceLock<[f32; 256]> = std::sync::OnceLock::new();
    LUT.get_or_init(|| std::array::from_fn(|i| to_linear(i as f32 / 255.0)))[b as usize]
}

fn decode_any(bytes: &[u8]) -> Result<Level, String> {
    if bytes.starts_with(&[0x89, b'P', b'N', b'G']) {
        decode_png(bytes)
    } else if bytes.starts_with(&[0xFF, 0xD8]) {
        decode_jpeg(bytes)
    } else {
        Err("the image is neither PNG nor JPEG".into())
    }
}

/// Width, height and RGBA pixels of a PNG or JPEG.
pub fn pixels(bytes: &[u8]) -> Result<(usize, usize, Vec<[u8; 4]>), String> {
    decode_any(bytes).map(|l| (l.w, l.h, l.px))
}

impl Texture {
    pub fn decode(bytes: &[u8]) -> Result<Texture, String> {
        let mut levels = vec![decode_any(bytes)?];
        while let Some(next) = levels.last().filter(|l| l.w > 1 || l.h > 1).map(halve) {
            levels.push(next);
        }
        Ok(Texture { levels })
    }

    /// Mip level at which one step of `uv_per_px` covers one texel.
    pub fn level_for(&self, uv_per_px: f32) -> f32 {
        let l = &self.levels[0];
        (uv_per_px * l.w.max(l.h) as f32).max(1.0).log2()
    }

    /// Colour and alpha at (u, v); `colour` images are sRGB, data images (normals, roughness) are not.
    pub fn sample(&self, uv: [f32; 2], level: f32, colour: bool) -> (V3, f32) {
        let top = self.levels.len() - 1;
        let level = level.clamp(0.0, top as f32);
        let i = level as usize;
        let (a, aa) = self.levels[i].bilinear(uv, colour);
        let t = level.fract();
        if t < 0.01 {
            return (a, aa);
        }
        let (b, ba) = self.levels[(i + 1).min(top)].bilinear(uv, colour);
        (a.lerp(b, t), aa + (ba - aa) * t)
    }
}

impl Level {
    fn bilinear(&self, uv: [f32; 2], colour: bool) -> (V3, f32) {
        let x = uv[0].rem_euclid(1.0) * self.w as f32 - 0.5;
        let y = uv[1].rem_euclid(1.0) * self.h as f32 - 0.5;
        let (fx, fy) = (x - x.floor(), y - y.floor());
        let wrap = |v: f32, n: usize| (v as i64).rem_euclid(n as i64) as usize;
        let (x0, y0) = (wrap(x.floor(), self.w), wrap(y.floor(), self.h));
        let (x1, y1) = ((x0 + 1) % self.w, (y0 + 1) % self.h);
        let mut out = (V3::ZERO, 0.0);
        for (px, py, k) in [
            (x0, y0, (1.0 - fx) * (1.0 - fy)),
            (x1, y0, fx * (1.0 - fy)),
            (x0, y1, (1.0 - fx) * fy),
            (x1, y1, fx * fy),
        ] {
            let [r, g, b, a] = self.px[py * self.w + px];
            let one = |c: u8| if colour { srgb(c) } else { f32::from(c) / 255.0 };
            out.0 += v3(one(r), one(g), one(b)) * k;
            out.1 += f32::from(a) / 255.0 * k;
        }
        out
    }
}

fn halve(l: &Level) -> Level {
    let (w, h) = ((l.w / 2).max(1), (l.h / 2).max(1));
    let mut px = Vec::with_capacity(w * h);
    for y in 0..h {
        for x in 0..w {
            let mut sum = [0u32; 4];
            for (dx, dy) in [(0, 0), (1, 0), (0, 1), (1, 1)] {
                let p = l.px[(y * 2 + dy).min(l.h - 1) * l.w + (x * 2 + dx).min(l.w - 1)];
                for (s, c) in sum.iter_mut().zip(p) {
                    *s += u32::from(c);
                }
            }
            px.push(sum.map(|s| ((s + 2) / 4) as u8));
        }
    }
    Level { w, h, px }
}

fn level(w: usize, h: usize, px: Vec<[u8; 4]>) -> Result<Level, String> {
    if w == 0 || h == 0 || px.len() != w * h {
        return Err("texture data does not match its size".into());
    }
    Ok(Level { w, h, px })
}

fn decode_png(bytes: &[u8]) -> Result<Level, String> {
    let mut dec = png::Decoder::new(bytes);
    dec.set_transformations(png::Transformations::EXPAND | png::Transformations::STRIP_16);
    let mut reader = dec.read_info().map_err(|e| format!("PNG texture: {e}"))?;
    let mut buf = vec![0; reader.output_buffer_size()];
    let info = reader.next_frame(&mut buf).map_err(|e| format!("PNG texture: {e}"))?;
    let data = &buf[..info.buffer_size()];
    let px = match info.color_type {
        png::ColorType::Rgba => data.chunks_exact(4).map(|c| [c[0], c[1], c[2], c[3]]).collect(),
        png::ColorType::Rgb => data.chunks_exact(3).map(|c| [c[0], c[1], c[2], 255]).collect(),
        png::ColorType::GrayscaleAlpha => data.chunks_exact(2).map(|c| [c[0], c[0], c[0], c[1]]).collect(),
        png::ColorType::Grayscale => data.iter().map(|c| [*c, *c, *c, 255]).collect(),
        png::ColorType::Indexed => return Err("PNG texture: palette was not expanded".into()),
    };
    level(info.width as usize, info.height as usize, px)
}

fn decode_jpeg(bytes: &[u8]) -> Result<Level, String> {
    let mut dec = jpeg_decoder::Decoder::new(bytes);
    let data = dec.decode().map_err(|e| format!("JPEG texture: {e}"))?;
    let info = dec.info().ok_or("JPEG texture: no header")?;
    let px = match info.pixel_format {
        jpeg_decoder::PixelFormat::RGB24 => data.chunks_exact(3).map(|c| [c[0], c[1], c[2], 255]).collect(),
        jpeg_decoder::PixelFormat::L8 => data.iter().map(|c| [*c, *c, *c, 255]).collect(),
        other => return Err(format!("JPEG texture: {other:?} is not supported")),
    };
    level(usize::from(info.width), usize::from(info.height), px)
}
