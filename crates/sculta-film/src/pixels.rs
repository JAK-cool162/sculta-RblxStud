//! 2D pixel art: sprites, tiled scrolling layers and pixel text on a small canvas, enlarged in whole pixels. Also
//! gives ray-traced frames a pixel-art look.
use crate::shot::{colour, number, number_or, only, pair, rows, Keys};
use serde_json::Value;
use std::collections::HashMap;
use std::path::Path;

type Rgba = [u8; 4];

struct Picture {
    w: usize,
    h: usize,
    px: Vec<Rgba>,
}

struct Sprite {
    frames: Vec<Picture>,
    fps: f32,
}

enum Art {
    Sprite(String),
    /// Letters, colour, letters shown a second (0 = all at once).
    Text(String, Rgba, f32),
}

struct Layer {
    art: Art,
    at: [f32; 2],
    shift: [Keys; 2],
    /// Pixels a second.
    drift: [f32; 2],
    tile: [bool; 2],
    flip: bool,
    scale: usize,
    from: f32,
    to: f32,
    frame: Option<usize>,
}

/// A 2D scene.
pub struct Flat {
    canvas: [usize; 2],
    sky: Vec<Rgba>,
    sprites: HashMap<String, Sprite>,
    layers: Vec<Layer>,
}

/// Letters that can be used in drawn sprites without listing them in "palette".
const COLOURS: [(char, u32); 16] = [
    ('k', 0x14121F), ('w', 0xF6F2E6), ('a', 0x9AA0AE), ('d', 0x45485A),
    ('r', 0xD9353F), ('o', 0xF08A32), ('y', 0xFAD24B), ('g', 0x5FBF4E),
    ('e', 0x266B4B), ('b', 0x3F86E0), ('n', 0x242E66), ('c', 0x66D9E8),
    ('p', 0x7C3F9E), ('m', 0xEE7FB4), ('s', 0xF2BE94), ('t', 0x8A553A),
];

/// 3 x 5 letters, five rows of three bits each from the top.
const FONT: [(char, u16); 46] = [
    ('A', 0b010_101_111_101_101), ('B', 0b110_101_110_101_110), ('C', 0b011_100_100_100_011),
    ('D', 0b110_101_101_101_110), ('E', 0b111_100_110_100_111), ('F', 0b111_100_110_100_100),
    ('G', 0b011_100_101_101_011), ('H', 0b101_101_111_101_101), ('I', 0b111_010_010_010_111),
    ('J', 0b001_001_001_101_010), ('K', 0b101_101_110_101_101), ('L', 0b100_100_100_100_111),
    ('M', 0b101_111_111_101_101), ('N', 0b110_101_101_101_101), ('O', 0b010_101_101_101_010),
    ('P', 0b110_101_110_100_100), ('Q', 0b010_101_101_110_011), ('R', 0b110_101_110_101_101),
    ('S', 0b011_100_010_001_110), ('T', 0b111_010_010_010_010), ('U', 0b101_101_101_101_111),
    ('V', 0b101_101_101_101_010), ('W', 0b101_101_111_111_101), ('X', 0b101_101_010_101_101),
    ('Y', 0b101_101_010_010_010), ('Z', 0b111_001_010_100_111), ('0', 0b111_101_101_101_111),
    ('1', 0b010_110_010_010_111), ('2', 0b110_001_010_100_111), ('3', 0b110_001_010_001_110),
    ('4', 0b101_101_111_001_001), ('5', 0b111_100_110_001_110), ('6', 0b011_100_111_101_111),
    ('7', 0b111_001_010_010_010), ('8', 0b111_101_111_101_111), ('9', 0b111_101_111_001_110),
    ('.', 0b000_000_000_000_010), (',', 0b000_000_000_010_100), ('!', 0b010_010_010_000_010),
    ('?', 0b110_001_010_000_010), (':', 0b000_010_000_010_000), ('-', 0b000_000_111_000_000),
    ('+', 0b000_010_111_010_000), ('/', 0b001_001_010_100_100), ('\'', 0b010_010_000_000_000),
    (' ', 0),
];

fn solid(rgb: u32) -> Rgba {
    [(rgb >> 16) as u8, (rgb >> 8) as u8, rgb as u8, 255]
}

impl Picture {
    /// Rows of letters; '.' and ' ' are see-through.
    fn drawn(lines: &[Value], palette: &HashMap<char, Rgba>, name: &str) -> Result<Picture, String> {
        let lines: Vec<Vec<char>> = lines
            .iter()
            .map(|l| l.as_str().map(|s| s.chars().collect()))
            .collect::<Option<_>>()
            .ok_or_else(|| format!("sprite {name}: each row must be text"))?;
        let (h, w) = (lines.len(), lines.iter().map(Vec::len).max().unwrap_or(0));
        if w == 0 {
            return Err(format!("sprite {name} is empty"));
        }
        let mut px = vec![[0; 4]; w * h];
        for (y, line) in lines.iter().enumerate() {
            for (x, c) in line.iter().enumerate().filter(|(_, c)| !matches!(c, '.' | ' ')) {
                px[y * w + x] = *palette
                    .get(c)
                    .ok_or_else(|| format!("sprite {name}: letter '{c}' is not in the palette"))?;
            }
        }
        Ok(Picture { w, h, px })
    }

    fn text(text: &str, ink: Rgba) -> Picture {
        let lines: Vec<&str> = text.split('\n').collect();
        let w = lines.iter().map(|l| l.chars().count() * 4).max().unwrap_or(0).max(1);
        let h = lines.len() * 7;
        let mut px = vec![[0; 4]; w * h];
        for (row, line) in lines.iter().enumerate() {
            for (col, c) in line.chars().enumerate() {
                let bits = FONT.iter().find(|f| f.0 == c.to_ascii_uppercase()).map_or(0, |f| f.1);
                for i in (0..15).filter(|i| bits >> (14 - i) & 1 == 1) {
                    px[(row * 7 + i / 3) * w + col * 4 + i % 3] = ink;
                }
            }
        }
        Picture { w, h, px }
    }
}

impl Sprite {
    fn read(v: &Value, name: &str, palette: &HashMap<char, Rgba>, dir: &Path) -> Result<Sprite, String> {
        only(v, "sprite", &["frames", "file", "size", "fps"])?;
        let fps = number_or(&v["fps"], "sprite fps", 8.0)?;
        let mut frames = Vec::new();
        if let Some(file) = v["file"].as_str() {
            let path = dir.join(file);
            let bytes = std::fs::read(&path).map_err(|e| format!("{}: {e}", path.display()))?;
            let (w, h, px) = crate::texture::pixels(&bytes).map_err(|e| format!("{}: {e}", path.display()))?;
            // a sheet holds equal frames, left to right and then down
            let [fw, fh] = if v["size"].is_null() { [w, h] } else { pair(&v["size"], "sprite size")?.map(|s| s as usize) };
            if fw == 0 || fh == 0 || w % fw != 0 || h % fh != 0 {
                return Err(format!("sprite {name}: a {w}x{h} image does not split into {fw}x{fh} frames"));
            }
            for i in 0..(w / fw) * (h / fh) {
                let (x0, y0) = (i % (w / fw) * fw, i / (w / fw) * fh);
                let px = (0..fw * fh).map(|p| px[(y0 + p / fw) * w + x0 + p % fw]).collect();
                frames.push(Picture { w: fw, h: fh, px });
            }
        } else {
            let list = rows(&v["frames"], "sprite frames")?;
            // one frame may be written directly as its rows
            if list.first().is_some_and(Value::is_string) {
                frames.push(Picture::drawn(list, palette, name)?);
            } else {
                for f in list {
                    frames.push(Picture::drawn(rows(f, "a sprite frame")?, palette, name)?);
                }
            }
        }
        if frames.is_empty() {
            return Err(format!("sprite {name} needs \"frames\" or a \"file\""));
        }
        Ok(Sprite { frames, fps })
    }
}

impl Flat {
    pub const SETTINGS: [&'static str; 5] = ["canvas", "background", "palette", "sprites", "layers"];

    pub fn read(v: &Value, dir: &Path) -> Result<Flat, String> {
        let canvas = pair(&v["canvas"], "canvas")?.map(|s| s as usize);
        if canvas.iter().any(|s| !(1..=4096).contains(s)) {
            return Err("canvas sides must be between 1 and 4096".into());
        }
        let sky = match &v["background"] {
            Value::Null => vec![solid(COLOURS[0].1)],
            Value::Array(bands) => bands.iter().map(colour).collect::<Result<_, _>>()?,
            one => vec![colour(one)?],
        };
        if sky.is_empty() {
            return Err("background needs at least one colour".into());
        }
        let mut palette: HashMap<char, Rgba> = COLOURS.iter().map(|(c, rgb)| (*c, solid(*rgb))).collect();
        for (key, c) in v["palette"].as_object().into_iter().flatten() {
            let mut letters = key.chars();
            let (Some(letter), None) = (letters.next(), letters.next()) else {
                return Err(format!("palette: \"{key}\" must be a single letter"));
            };
            palette.insert(letter, colour(c)?);
        }
        let mut sprites = HashMap::new();
        for (name, s) in v["sprites"].as_object().into_iter().flatten() {
            sprites.insert(name.clone(), Sprite::read(s, name, &palette, dir)?);
        }
        let layers = rows(&v["layers"], "layers")?.iter().map(Layer::read).collect::<Result<Vec<_>, _>>()?;
        for l in &layers {
            if let Art::Sprite(name) = &l.art {
                let sprite = sprites.get(name).ok_or_else(|| format!("layer: there is no sprite \"{name}\""))?;
                if l.frame.is_some_and(|f| f >= sprite.frames.len()) {
                    return Err(format!("layer: sprite {name} has only {} frame(s)", sprite.frames.len()));
                }
            }
        }
        Ok(Flat { canvas, sky, sprites, layers })
    }

    pub fn last_key(&self) -> f32 {
        let keys = self.layers.iter().flat_map(|l| &l.shift).filter_map(|k| k.keys.last());
        keys.map(|k| k.0).fold(0.0, f32::max)
    }

    /// RGB bytes of the scene at time `t`.
    pub fn draw(&self, t: f32, size: [usize; 2]) -> Vec<u8> {
        let [w, h] = self.canvas;
        let mut px: Vec<Rgba> = (0..w * h).map(|i| self.sky[i / w * self.sky.len() / h]).collect();
        for l in self.layers.iter().filter(|l| (l.from..l.to).contains(&t)) {
            let since = t - l.from;
            let written;
            let art = match &l.art {
                Art::Sprite(name) => {
                    let Some(s) = self.sprites.get(name) else { continue };
                    let n = l.frame.unwrap_or((since * s.fps) as usize % s.frames.len());
                    &s.frames[n]
                }
                Art::Text(text, ink, speed) => {
                    let shown = if *speed > 0.0 { (since * speed) as usize } else { usize::MAX };
                    written = Picture::text(&text.chars().take(shown).collect::<String>(), *ink);
                    &written
                }
            };
            let place = |i: usize| (l.at[i] + l.shift[i].at(t) + l.drift[i] * since + 1e-3).floor() as i64;
            let (aw, ah) = ((art.w * l.scale) as i64, (art.h * l.scale) as i64);
            // a tiled layer starts at the first copy that reaches the canvas
            let start = |p: i64, step: i64, tile: bool| if tile { p.rem_euclid(step) - step } else { p };
            let (x0, y0) = (start(place(0), aw, l.tile[0]), start(place(1), ah, l.tile[1]));
            let mut stamp = |sx: i64, sy: i64| {
                for y in sy.max(0)..(sy + ah).min(h as i64) {
                    for x in sx.max(0)..(sx + aw).min(w as i64) {
                        let (u, v) = ((x - sx) as usize / l.scale, (y - sy) as usize / l.scale);
                        let u = if l.flip { art.w - 1 - u } else { u };
                        let [r, g, b, a] = art.px[v * art.w + u];
                        let under = &mut px[y as usize * w + x as usize];
                        let mix = |top: u8, low: u8| {
                            ((u32::from(top) * u32::from(a) + u32::from(low) * (255 - u32::from(a)) + 127) / 255) as u8
                        };
                        *under = [mix(r, under[0]), mix(g, under[1]), mix(b, under[2]), 255];
                    }
                }
            };
            let across = if l.tile[0] { (w as i64 - x0 + aw - 1) / aw } else { 1 };
            let down = if l.tile[1] { (h as i64 - y0 + ah - 1) / ah } else { 1 };
            for j in 0..down {
                for i in 0..across {
                    stamp(x0 + i * aw, y0 + j * ah);
                }
            }
        }
        enlarge(&px, self.canvas, size)
    }
}

/// Fill the frame with whole, equally large pixels, centred; what is left over at the edges stays black.
fn enlarge(px: &[Rgba], [w, h]: [usize; 2], size: [usize; 2]) -> Vec<u8> {
    let k = (size[0] / w).min(size[1] / h).max(1);
    let (left, top) = (size[0].saturating_sub(w * k) / 2, size[1].saturating_sub(h * k) / 2);
    let mut out = vec![0; size[0] * size[1] * 3];
    for y in top..(top + h * k).min(size[1]) {
        for x in left..(left + w * k).min(size[0]) {
            let c = px[(y - top) / k * w + (x - left) / k];
            out[(y * size[0] + x) * 3..][..3].copy_from_slice(&c[..3]);
        }
    }
    out
}

impl Layer {
    fn read(v: &Value) -> Result<Layer, String> {
        only(v, "layer", &[
            "sprite", "text", "colour", "typing", "at", "move", "ease", "drift", "tile", "flip", "scale", "from", "to",
            "frame",
        ])?;
        let art = match (v["sprite"].as_str(), v["text"].as_str()) {
            (Some(s), None) => Art::Sprite(s.to_owned()),
            (None, Some(t)) => {
                if let Some(c) = t.chars().find(|c| *c != '\n' && !FONT.iter().any(|f| f.0 == c.to_ascii_uppercase())) {
                    return Err(format!("text \"{t}\": the pixel font has no '{c}'"));
                }
                let ink = if v["colour"].is_null() { solid(COLOURS[1].1) } else { colour(&v["colour"])? };
                Art::Text(t.to_owned(), ink, number_or(&v["typing"], "typing", 0.0)?)
            }
            _ => return Err("a layer needs either a \"sprite\" or a \"text\"".into()),
        };
        let linear = match v["ease"].as_str() {
            None | Some("linear") => true, // pixel art usually moves at a steady pace
            Some("smooth") => false,
            Some(e) => return Err(format!("unknown ease \"{e}\" (smooth, linear)")),
        };
        let mut shift = [Keys { keys: Vec::new(), linear }, Keys { keys: Vec::new(), linear }];
        for k in rows(&v["move"], "move")? {
            let (t, to) = (number(&k[0], "move time")?, pair(&k[1], "move")?);
            for (s, p) in shift.iter_mut().zip(to) {
                s.keys.push((t, p));
            }
        }
        if !shift[0].keys.windows(2).all(|w| w[0].0 < w[1].0) {
            return Err("layer: key times must increase".into());
        }
        let pair_or = |key: &str| if v[key].is_null() { Ok([0.0; 2]) } else { pair(&v[key], key) };
        let tile = match v["tile"].as_str() {
            None => [false; 2],
            Some("x") => [true, false],
            Some("y") => [false, true],
            Some("both") => [true; 2],
            Some(t) => return Err(format!("unknown tile \"{t}\" (x, y, both)")),
        };
        Ok(Layer {
            art,
            at: pair_or("at")?,
            shift,
            drift: pair_or("drift")?,
            tile,
            flip: v["flip"].as_bool().unwrap_or(false),
            scale: number_or(&v["scale"], "scale", 1.0)?.clamp(1.0, 64.0) as usize,
            from: number_or(&v["from"], "from", 0.0)?,
            to: number_or(&v["to"], "to", f32::INFINITY)?,
            frame: v["frame"].as_u64().map(|f| f as usize),
        })
    }
}

/// Pixel-art look for a ray-traced frame: fewer shades a channel with a light checker between them, then enlarged.
/// `small` holds one colour per block of `block` screen pixels.
pub fn blocky(small: &[u8], [w, _]: [usize; 2], size: [usize; 2], block: usize, shades: u32) -> Vec<u8> {
    const CHECKER: [[f32; 4]; 4] =
        [[0.0, 8.0, 2.0, 10.0], [12.0, 4.0, 14.0, 6.0], [3.0, 11.0, 1.0, 9.0], [15.0, 7.0, 13.0, 5.0]];
    let steps = shades.max(2) as f32 - 1.0;
    let toned: Vec<u8> = small
        .iter()
        .enumerate()
        .map(|(i, c)| {
            let (x, y) = (i / 3 % w, i / 3 / w);
            // a light checker: softens the step between shades without speckling flat areas
            let nudge = ((CHECKER[y % 4][x % 4] + 0.5) / 16.0 - 0.5) * 0.16;
            ((f32::from(*c) / 255.0 * steps + nudge).round().clamp(0.0, steps) / steps * 255.0).round() as u8
        })
        .collect();
    let mut out = Vec::with_capacity(size[0] * size[1] * 3);
    for y in 0..size[1] {
        for x in 0..size[0] {
            out.extend_from_slice(&toned[(y / block * w + x / block) * 3..][..3]);
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::{blocky, Flat};
    use serde_json::{json, Value};
    use std::path::Path;

    fn scene(layers: Value) -> Result<Flat, String> {
        let v = json!({"canvas": [8, 4], "background": "#000000", "palette": {"x": "#ff0000", "q": "#00ff0080"},
            "sprites": {"dot": {"frames": ["x."]}, "blink": {"frames": [["x"], ["q"]], "fps": 2}}, "layers": layers});
        Flat::read(&v, Path::new("."))
    }

    /// Red channel of each canvas pixel of one row, drawn at double size.
    fn row(f: &Flat, t: f32, y: usize) -> Vec<u8> {
        let img = f.draw(t, [16, 8]);
        (0..8).map(|x| img[(y * 2 * 16 + x * 2) * 3]).collect()
    }

    #[test]
    fn sprites_move_tile_flip_and_animate_in_whole_pixels() {
        let f = scene(json!([{"sprite": "dot", "at": [1, 0], "drift": [2, 0]}, {"sprite": "dot", "at": [0, 1], "tile": "x",
            "drift": [-1, 0]}, {"sprite": "dot", "at": [0, 2], "flip": true}, {"sprite": "blink", "at": [0, 3]}]))
        .expect("valid scene");
        let on = |v: &[u8]| -> Vec<usize> { (0..8).filter(|x| v[*x] == 255).collect() };
        assert_eq!(on(&row(&f, 0.0, 0)), [1]);
        assert_eq!(on(&row(&f, 1.4, 0)), [3], "1 + 2.8 rounds down to a whole pixel");
        assert_eq!(on(&row(&f, 0.0, 1)), [0, 2, 4, 6]);
        assert_eq!(on(&row(&f, 1.0, 1)), [1, 3, 5, 7], "a tiled layer has no gap at either edge");
        assert_eq!(on(&row(&f, 0.0, 2)), [1]);
        let green = f.draw(0.6, [16, 8])[6 * 16 * 3 + 1];
        assert!((127..=129).contains(&green), "second frame, half see-through: {green}");
    }

    #[test]
    fn pixels_stay_square_and_centred_in_any_frame_size() {
        let f = scene(json!([{"sprite": "dot"}])).expect("valid scene");
        let img = f.draw(0.0, [30, 20]); // 3x fits: 24x12, so borders of 3 and 4
        let red: Vec<(usize, usize)> =
            (0..600).filter(|i| img[i * 3] == 255).map(|i| (i % 30, i / 30)).collect();
        assert_eq!((red.len(), red[0], red[8]), (9, (3, 4), (5, 6)));
    }

    #[test]
    fn mistakes_are_named() {
        let err = |v: Value| scene(v).err().unwrap_or_default();
        assert!(err(json!([{"sprite": "dog"}])).contains("dog"));
        assert!(err(json!([{"text": "a~b"}])).contains('~'));
        assert!(err(json!([{"sprite": "dot", "text": "x"}])).contains("either"));
        let bad = json!({"canvas": [8, 8], "sprites": {"a": {"frames": ["Z"]}}});
        assert!(Flat::read(&bad, Path::new(".")).err().unwrap_or_default().contains("'Z'"));
    }

    #[test]
    fn blocky_makes_even_blocks_of_few_shades() {
        let small: Vec<u8> = (0..16 * 3).map(|i| (i * 5) as u8).collect();
        let img = blocky(&small, [4, 4], [12, 12], 3, 3);
        assert_eq!(img.len(), 12 * 12 * 3);
        assert!(img.iter().all(|c| [0, 128, 255].contains(c)));
        assert!((0..12 * 12).all(|i| img[i * 3] == img[(i / 12 / 3 * 3 * 12 + i % 12 / 3 * 3) * 3]));
    }
}
