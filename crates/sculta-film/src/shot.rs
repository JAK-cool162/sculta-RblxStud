//! What a film shows: models, moving parts, camera, light and length. Read from a JSON shot file, or made up
//! from defaults (one model, slow orbit) when there is none.
use crate::audio::Sound;
use crate::math::{v3, Affine, V3};
use crate::pixels::Flat;
use serde_json::Value;
use std::path::{Path, PathBuf};

pub struct Film {
    pub size: [usize; 2],
    pub fps: f32,
    pub samples: u32,
    pub shots: Vec<Shot>,
    /// Sounds over the whole film.
    pub sounds: Vec<Sound>,
}

pub struct Shot {
    /// Set for a 2D pixel-art shot, which has no models.
    pub flat: Option<Flat>,
    pub models: Vec<Placed>,
    /// Sounds that start with this shot and end with it at the latest.
    pub sounds: Vec<Sound>,
    /// Pixel-art look: size of one big pixel, and shades in each colour channel.
    pub pixel: Option<usize>,
    pub shades: u32,
    pub seconds: Option<f32>,
    pub light: Light,
    pub ground: Ground,
    pub tracks: Vec<Track>,
    pub camera: Vec<CameraKey>,
    pub lamps: Vec<Lamp>,
    /// Camera keys are relative to this node's movement.
    pub follow: Option<String>,
    /// Part of each frame the shutter is open (0 = no motion blur).
    pub shutter: f32,
    pub exposure: f32,
    /// Estimate bounced light instead of tracing it: much faster, flatter.
    pub simple: bool,
    /// Height of the ground; by default it touches the lowest part at the start.
    pub floor: Option<f32>,
}

pub struct Placed {
    pub name: String,
    pub file: PathBuf,
    pub place: Affine,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Light {
    Day,
    Sunset,
    Night,
    Studio,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Ground {
    Asphalt,
    Road,
    Studio,
    None,
}

/// Movement of every node whose name (or a parent's) starts with `node`.
pub struct Track {
    pub node: String,
    pub hinge: V3,
    pub axis: V3,
    pub turn: Keys,
    pub shift: [Keys; 3],
    /// Scale about the hinge; at 0 the part is gone. No keys means full size.
    pub size: Keys,
}

#[derive(Clone, Copy)]
pub struct CameraKey {
    pub t: f32,
    pub pos: V3,
    pub look: V3,
    pub fov: f32,
}

/// A lamp, optionally carried by a node. With `cone`, a spotlight of that half angle in degrees.
pub struct Lamp {
    pub at: V3,
    pub dir: V3,
    pub cone: Option<f32>,
    pub colour: V3,
    pub power: f32,
    pub node: Option<String>,
}

#[derive(Default)]
pub struct Keys {
    pub keys: Vec<(f32, f32)>,
    pub linear: bool,
}

/// Slow start, slow stop.
fn ease(x: f32) -> f32 {
    if x < 0.5 {
        4.0 * x * x * x
    } else {
        1.0 - (2.0 - 2.0 * x).powi(3) / 2.0
    }
}

impl Keys {
    pub fn at(&self, t: f32) -> f32 {
        let next = self.keys.partition_point(|k| k.0 <= t);
        match (next.checked_sub(1).and_then(|i| self.keys.get(i)), self.keys.get(next)) {
            (Some(a), Some(b)) => {
                let x = (t - a.0) / (b.0 - a.0).max(1e-9);
                a.1 + (b.1 - a.1) * if self.linear { x } else { ease(x) }
            }
            (Some(k), None) | (None, Some(k)) => k.1,
            (None, None) => 0.0,
        }
    }
}

impl Track {
    pub fn at(&self, t: f32) -> Affine {
        let shift = v3(self.shift[0].at(t), self.shift[1].at(t), self.shift[2].at(t));
        let turned = Affine::shift(shift).after(&Affine::turn(self.hinge, self.axis, self.turn.at(t)));
        if self.size.keys.is_empty() {
            return turned;
        }
        let k = self.size.at(t).max(0.0);
        let one = Affine::ID;
        turned.after(&Affine { x: one.x * k, y: one.y * k, z: one.z * k, t: self.hinge * (1.0 - k) })
    }
}

/// Camera between its keys: a smooth curve through them (Catmull-Rom), so pans do not jerk at each key.
pub fn camera_at(keys: &[CameraKey], t: f32) -> CameraKey {
    let next = keys.partition_point(|k| k.t <= t);
    if next == 0 {
        return keys[0];
    }
    let Some(b) = keys.get(next) else { return keys[keys.len() - 1] };
    let a = &keys[next - 1];
    let before = &keys[next.saturating_sub(2)];
    let after = keys.get(next + 1).unwrap_or(b);
    let x = (t - a.t) / (b.t - a.t).max(1e-9);
    let curve = |f: fn(&CameraKey) -> V3| {
        let (p0, p1, p2, p3) = (f(before), f(a), f(b), f(after));
        let (x2, x3) = (x * x, x * x * x);
        (p1 * 2.0
            + (p2 - p0) * x
            + (p0 * 2.0 - p1 * 5.0 + p2 * 4.0 - p3) * x2
            + (p1 * 3.0 - p0 - p2 * 3.0 + p3) * x3)
            * 0.5
    };
    CameraKey { t, pos: curve(|k| k.pos), look: curve(|k| k.look), fov: curve(|k| V3::splat(k.fov)).x }
}

pub fn number(v: &Value, what: &str) -> Result<f32, String> {
    v.as_f64().map(|n| n as f32).filter(|n| n.is_finite()).ok_or_else(|| format!("{what} must be a number"))
}

fn vector(v: &Value, what: &str) -> Result<V3, String> {
    match v.as_array().map(Vec::as_slice) {
        Some([x, y, z]) => Ok(v3(number(x, what)?, number(y, what)?, number(z, what)?)),
        _ => Err(format!("{what} must be [x, y, z]")),
    }
}

pub fn pair(v: &Value, what: &str) -> Result<[f32; 2], String> {
    match v.as_array().map(Vec::as_slice) {
        Some([x, y]) => Ok([number(x, what)?, number(y, what)?]),
        _ => Err(format!("{what} must be [x, y]")),
    }
}

/// "#rrggbb" or "#rrggbbaa".
pub fn colour(v: &Value) -> Result<[u8; 4], String> {
    let hex = v.as_str().and_then(|s| s.strip_prefix('#')).filter(|h| h.len() == 6 || h.len() == 8);
    let n = hex.and_then(|h| u32::from_str_radix(h, 16).ok().map(|n| if h.len() == 6 { n << 8 | 0xFF } else { n }));
    n.map(u32::to_be_bytes).ok_or_else(|| format!("{v} is not a colour like \"#ff8800\""))
}

fn vector_or(v: &Value, what: &str, or: V3) -> Result<V3, String> {
    if v.is_null() {
        Ok(or)
    } else {
        vector(v, what)
    }
}

pub fn number_or(v: &Value, what: &str, or: f32) -> Result<f32, String> {
    if v.is_null() {
        Ok(or)
    } else {
        number(v, what)
    }
}

pub fn rows<'a>(v: &'a Value, what: &str) -> Result<&'a [Value], String> {
    match v {
        Value::Null => Ok(&[]),
        Value::Array(a) => Ok(a),
        _ => Err(format!("{what} must be a list")),
    }
}

/// Misspelt settings would otherwise be ignored without a word.
pub fn only(v: &Value, what: &str, known: &[&str]) -> Result<(), String> {
    let map = v.as_object().ok_or_else(|| format!("{what} must be an object"))?;
    match map.keys().find(|k| !known.contains(&k.as_str())) {
        Some(k) => Err(format!("{what}: unknown setting \"{k}\" (known: {})", known.join(", "))),
        None => Ok(()),
    }
}

pub fn light(name: &str) -> Result<Light, String> {
    match name {
        "day" => Ok(Light::Day),
        "sunset" => Ok(Light::Sunset),
        "night" => Ok(Light::Night),
        "studio" => Ok(Light::Studio),
        _ => Err(format!("unknown light \"{name}\" (day, sunset, night, studio)")),
    }
}

pub fn ground(name: &str) -> Result<Ground, String> {
    match name {
        "asphalt" => Ok(Ground::Asphalt),
        "road" => Ok(Ground::Road),
        "studio" => Ok(Ground::Studio),
        "none" => Ok(Ground::None),
        _ => Err(format!("unknown ground \"{name}\" (asphalt, road, studio, none)")),
    }
}

impl Shot {
    pub fn of(models: Vec<Placed>, light: Light) -> Shot {
        Shot {
            flat: None,
            models,
            sounds: Vec::new(),
            pixel: None,
            shades: 8,
            seconds: None,
            light,
            ground: if light == Light::Studio { Ground::Studio } else { Ground::Asphalt },
            tracks: Vec::new(),
            camera: Vec::new(),
            lamps: Vec::new(),
            follow: None,
            shutter: 0.5,
            exposure: 1.0,
            simple: false,
            floor: None,
        }
    }

    /// Time of the last key of any track or of the camera.
    pub fn last_key(&self) -> f32 {
        let tracks = self.tracks.iter().flat_map(|t| [&t.turn, &t.size].into_iter().chain(&t.shift));
        let moves = tracks.filter_map(|k| k.keys.last()).map(|k| k.0);
        let flat = self.flat.as_ref().map(Flat::last_key);
        moves.chain(self.camera.last().map(|c| c.t)).chain(flat).fold(0.0, f32::max)
    }

    fn read(v: &Value, dir: &Path) -> Result<Shot, String> {
        let sounds = |v: &Value| rows(v, "sounds")?.iter().map(|s| Sound::read(s, dir)).collect::<Result<Vec<_>, _>>();
        if !v["canvas"].is_null() {
            let mut known = vec!["seconds", "sounds"];
            known.extend(Flat::SETTINGS);
            only(v, "2D shot", &known)?;
            let mut shot = Shot::of(Vec::new(), Light::Day);
            shot.flat = Some(Flat::read(v, dir)?);
            shot.sounds = sounds(&v["sounds"])?;
            if !v["seconds"].is_null() {
                shot.seconds = Some(number(&v["seconds"], "seconds")?);
            }
            return Ok(shot);
        }
        only(v, "shot", &[
            "models", "seconds", "light", "ground", "tracks", "camera", "lamps", "follow", "shutter", "exposure",
            "sounds", "pixel", "shades", "floor",
        ])?;
        let mut models = Vec::new();
        for m in rows(&v["models"], "models")? {
            only(m, "model", &["file", "name", "at", "turn"])?;
            let file = PathBuf::from(m["file"].as_str().ok_or("a model needs a \"file\"")?);
            let stem = file.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default();
            let turn = Affine::turn(V3::ZERO, v3(0.0, 1.0, 0.0), number_or(&m["turn"], "turn", 0.0)?);
            models.push(Placed {
                name: m["name"].as_str().map_or(stem, str::to_owned),
                file: dir.join(file),
                place: Affine::shift(vector_or(&m["at"], "at", V3::ZERO)?).after(&turn),
            });
        }
        if models.is_empty() {
            return Err("a shot needs at least one model (or a \"canvas\", for 2D pixel art)".into());
        }
        let mut shot = Shot::of(models, v["light"].as_str().map_or(Ok(Light::Day), light)?);
        if let Some(g) = v["ground"].as_str() {
            shot.ground = ground(g)?;
        }
        if !v["seconds"].is_null() {
            shot.seconds = Some(number(&v["seconds"], "seconds")?);
        }
        shot.shutter = number_or(&v["shutter"], "shutter", shot.shutter)?.clamp(0.0, 1.0);
        shot.exposure = number_or(&v["exposure"], "exposure", 1.0)?;
        if !v["floor"].is_null() {
            shot.floor = Some(number(&v["floor"], "floor")?);
        }
        shot.sounds = sounds(&v["sounds"])?;
        if !v["pixel"].is_null() {
            shot.pixel = Some(number(&v["pixel"], "pixel")?.clamp(1.0, 256.0) as usize);
        }
        shot.shades = number_or(&v["shades"], "shades", 8.0)?.clamp(2.0, 256.0) as u32;
        shot.follow = v["follow"].as_str().map(str::to_owned);
        for t in rows(&v["tracks"], "tracks")? {
            only(t, "track", &["node", "hinge", "axis", "turn", "move", "size", "ease"])?;
            let linear = match t["ease"].as_str() {
                None | Some("smooth") => false,
                Some("linear") => true,
                Some(e) => return Err(format!("unknown ease \"{e}\" (smooth, linear)")),
            };
            let keys = || Keys { keys: Vec::new(), linear };
            let mut track = Track {
                node: t["node"].as_str().ok_or("a track needs a \"node\" (the start of a part's name)")?.to_owned(),
                hinge: vector_or(&t["hinge"], "hinge", V3::ZERO)?,
                axis: vector_or(&t["axis"], "axis", v3(0.0, 1.0, 0.0))?,
                turn: keys(),
                shift: [keys(), keys(), keys()],
                size: keys(),
            };
            for k in rows(&t["size"], "size")? {
                track.size.keys.push((number(&k[0], "size time")?, number(&k[1], "size")?));
            }
            if track.axis.len() < 1e-6 {
                return Err("a track's axis must not be zero".into());
            }
            for k in rows(&t["turn"], "turn")? {
                track.turn.keys.push((number(&k[0], "turn time")?, number(&k[1], "turn degrees")?));
            }
            for k in rows(&t["move"], "move")? {
                let (at, to) = (number(&k[0], "move time")?, vector(&k[1], "move")?);
                for (i, s) in track.shift.iter_mut().enumerate() {
                    s.keys.push((at, to.axis(i)));
                }
            }
            for list in [&track.turn, &track.size].into_iter().chain(&track.shift) {
                if !list.keys.windows(2).all(|w| w[0].0 < w[1].0) {
                    return Err(format!("track {}: key times must increase", track.node));
                }
            }
            shot.tracks.push(track);
        }
        for c in rows(&v["camera"], "camera")? {
            only(c, "camera key", &["t", "pos", "look", "fov"])?;
            shot.camera.push(CameraKey {
                t: number_or(&c["t"], "t", 0.0)?,
                pos: vector(&c["pos"], "camera pos")?,
                look: vector(&c["look"], "camera look")?,
                fov: number_or(&c["fov"], "fov", 35.0)?.clamp(2.0, 150.0),
            });
        }
        if !shot.camera.windows(2).all(|w| w[0].t < w[1].t) {
            return Err("camera key times must increase".into());
        }
        for l in rows(&v["lamps"], "lamps")? {
            only(l, "lamp", &["at", "dir", "cone", "colour", "power", "node"])?;
            shot.lamps.push(Lamp {
                at: vector(&l["at"], "lamp at")?,
                dir: vector_or(&l["dir"], "lamp dir", v3(0.0, -1.0, 0.0))?.unit(),
                cone: if l["cone"].is_null() { None } else { Some(number(&l["cone"], "cone")?.clamp(1.0, 89.0)) },
                colour: vector_or(&l["colour"], "lamp colour", V3::ONE)?,
                power: number_or(&l["power"], "lamp power", 10.0)?,
                node: l["node"].as_str().map(str::to_owned),
            });
        }
        Ok(shot)
    }
}

impl Film {
    pub fn open(path: &Path) -> Result<Film, String> {
        let text = std::fs::read_to_string(path).map_err(|e| format!("{}: {e}", path.display()))?;
        let dir = path.parent().unwrap_or(Path::new("."));
        Film::parse(&text, dir).map_err(|e| format!("{}: {e}", path.display()))
    }

    pub fn parse(text: &str, dir: &Path) -> Result<Film, String> {
        let v: Value = serde_json::from_str(text).map_err(|e| e.to_string())?;
        only(&v, "film", &["size", "fps", "samples", "shots", "sounds"])?;
        let shots: Vec<Shot> =
            rows(&v["shots"], "shots")?.iter().map(|s| Shot::read(s, dir)).collect::<Result<_, _>>()?;
        if shots.is_empty() {
            return Err("a film needs at least one shot".into());
        }
        let size = match rows(&v["size"], "size")? {
            [] => [1280, 720],
            [w, h] => [number(w, "width")? as usize, number(h, "height")? as usize],
            _ => return Err("size must be [width, height]".into()),
        };
        Ok(Film {
            size,
            fps: number_or(&v["fps"], "fps", 30.0)?,
            samples: number_or(&v["samples"], "samples", 16.0)? as u32,
            shots,
            sounds: rows(&v["sounds"], "sounds")?.iter().map(|s| Sound::read(s, dir)).collect::<Result<_, _>>()?,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::{camera_at, Film};
    use crate::math::v3;
    use std::path::Path;

    fn film(track: &str) -> Result<Film, String> {
        let text = format!(
            r#"{{"shots":[{{"models":[{{"file":"a.glb"}}],"tracks":[{track}],
                "camera":[{{"t":0,"pos":[0,1,5],"look":[0,0,0]}},{{"t":2,"pos":[5,1,0],"look":[0,0,0]}}]}}]}}"#
        );
        Film::parse(&text, Path::new("/shots"))
    }

    #[test]
    fn tracks_hold_ease_and_turn_about_their_hinge() {
        let f = film(r#"{"node":"door","hinge":[1,0,0],"axis":[0,1,0],"turn":[[1,0],[2,90]]}"#).expect("valid shot");
        let door = &f.shots[0].tracks[0];
        assert_eq!(f.shots[0].models[0].file, Path::new("/shots/a.glb"));
        let edge = v3(2.0, 0.0, 0.0);
        assert!((door.at(0.5).point(edge) - edge).len() < 1e-6, "holds the first key before it starts");
        assert!((door.at(9.0).point(edge) - v3(1.0, 0.0, -1.0)).len() < 1e-5, "holds the last key");
        assert!((door.turn.at(1.5) - 45.0).abs() < 1e-3 && door.turn.at(1.1) < 5.0, "eases");
    }

    #[test]
    fn size_shrinks_a_part_about_its_hinge() {
        let f = film(r#"{"node":"flash","hinge":[1,0,0],"size":[[1,1],[2,0]],"ease":"linear"}"#).expect("valid shot");
        let flash = &f.shots[0].tracks[0];
        assert!((flash.at(1.5).point(v3(3.0, 0.0, 0.0)) - v3(2.0, 0.0, 0.0)).len() < 1e-6);
        assert!(flash.at(0.0).inverse().is_some() && flash.at(2.0).inverse().is_none(), "gone at size 0");
    }

    #[test]
    fn camera_passes_through_its_keys() {
        let f = film("").expect("valid shot");
        let cam = &f.shots[0].camera;
        assert!((camera_at(cam, 0.0).pos - v3(0.0, 1.0, 5.0)).len() < 1e-5);
        assert!((camera_at(cam, 2.0).pos - v3(5.0, 1.0, 0.0)).len() < 1e-5);
    }

    #[test]
    fn mistakes_are_named() {
        let err = |t: &str| film(t).err().unwrap_or_default();
        assert!(err(r#"{"node":"door","trun":[[0,1]]}"#).contains("trun"));
        assert!(err(r#"{"node":"door","turn":[[2,0],[1,5]]}"#).contains("must increase"));
        assert!(err(r#"{"turn":[[0,1]]}"#).contains("needs a \"node\""));
    }
}
