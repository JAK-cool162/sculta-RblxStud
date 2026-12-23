//! `sculta-film`: ray-traced stills and MP4 animations of textured .glb models, on the CPU.
mod bvh;
mod develop;
mod gltf;
mod math;
mod out;
mod shot;
mod sky;
mod texture;
mod trace;

use bvh::Aabb;
use gltf::Model;
use math::{v3, Affine, V3};
use shot::{CameraKey, Film, Placed, Shot};
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::time::Instant;
use trace::{render, Stage};

const HELP: &str = "\
sculta-film: ray-traced stills and MP4 animations of textured .glb models

USAGE:
  sculta-film MODEL.glb OUT [options]    one model turning once, or playing the animation stored in it
  sculta-film SHOT.json OUT [options]    a film: moving parts, camera, lamps, several shots

OUT is .mp4 / .mov / .mkv (needs ffmpeg), .png for one frame, or a folder name for PNG frames.

OPTIONS:
  --size WxH          frame size, up to 16384 a side (default 1280x720)
  --fps N             frames per second (default 30)
  --samples N         rays per pixel: 4 is a quick draft, 16 the default, 64 very clean
  --seconds N         length (default: the stored animation, else 8)
  --light NAME        day | sunset | night | studio (default day)
  --ground NAME       asphalt | road | studio | none
  --at SECONDS        the moment to show in a .png (default 0)
  --smooth DEGREES    round off edges flatter than this; 0 keeps the file's normals
                      (default: 32 for Sculta's flat-shaded exports, 0 for other files)
  --no-denoise        keep the raw samples
";

struct Options {
    size: Option<[usize; 2]>,
    fps: Option<f32>,
    samples: Option<u32>,
    seconds: Option<f32>,
    light: Option<shot::Light>,
    ground: Option<shot::Ground>,
    at: f32,
    smooth: Option<f32>,
    denoise: bool,
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.is_empty() || args.iter().any(|a| a == "-h" || a == "--help") {
        print!("{HELP}");
        return ExitCode::SUCCESS;
    }
    match run(&args) {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("ERR: {e}");
            ExitCode::FAILURE
        }
    }
}

fn parse<T: std::str::FromStr>(flag: &str, v: &str) -> Result<T, String> {
    v.parse().map_err(|_| format!("{flag}: \"{v}\" is not a number"))
}

fn options(args: &[String]) -> Result<(Vec<PathBuf>, Options), String> {
    let mut o = Options {
        size: None,
        fps: None,
        samples: None,
        seconds: None,
        light: None,
        ground: None,
        at: 0.0,
        smooth: None,
        denoise: true,
    };
    let mut files = Vec::new();
    let mut it = args.iter();
    while let Some(a) = it.next() {
        if a == "--no-denoise" {
            o.denoise = false;
            continue;
        }
        if !a.starts_with("--") {
            files.push(PathBuf::from(a));
            continue;
        }
        let v = it.next().ok_or_else(|| format!("{a} needs a value"))?;
        match a.as_str() {
            "--size" => {
                let (w, h) = v.split_once('x').ok_or("--size must look like 1920x1080")?;
                o.size = Some([parse(a, w)?, parse(a, h)?]);
            }
            "--fps" => o.fps = Some(parse(a, v)?),
            "--samples" => o.samples = Some(parse(a, v)?),
            "--seconds" => o.seconds = Some(parse(a, v)?),
            "--light" => o.light = Some(shot::light(v)?),
            "--ground" => o.ground = Some(shot::ground(v)?),
            "--at" => o.at = parse(a, v)?,
            "--smooth" => o.smooth = Some(parse(a, v)?),
            _ => return Err(format!("unknown option {a} (see --help)")),
        }
    }
    Ok((files, o))
}

fn run(args: &[String]) -> Result<(), String> {
    let (files, o) = options(args)?;
    let [input, output] = files.as_slice() else {
        return Err("give one input (.glb or .json) and one output (see --help)".into());
    };
    let is_shot = input.extension().is_some_and(|e| e.eq_ignore_ascii_case("json"));
    let mut film = if is_shot {
        Film::open(input)?
    } else {
        let one = Placed { name: "model".into(), file: input.clone(), place: Affine::ID };
        let shot = Shot::of(vec![one], o.light.unwrap_or(shot::Light::Day));
        Film { size: [1280, 720], fps: 30.0, samples: 16, shots: vec![shot] }
    };
    film.size = o.size.unwrap_or(film.size);
    film.fps = o.fps.unwrap_or(film.fps);
    film.samples = o.samples.unwrap_or(film.samples).clamp(1, 4096);
    for s in &mut film.shots {
        s.light = o.light.unwrap_or(s.light);
        s.ground = o.ground.unwrap_or(s.ground);
        s.seconds = o.seconds.or(s.seconds);
    }
    let still = output.extension().is_some_and(|e| e.eq_ignore_ascii_case("png"));
    let video = !still && output.extension().is_some();
    if film.size.iter().any(|s| !(16..=16384).contains(s)) {
        return Err("each side of --size must be between 16 and 16384".into());
    }
    if video && film.size.iter().any(|s| s % 2 == 1) {
        return Err("video needs an even width and height".into());
    }
    if !(film.fps > 0.0 && film.fps <= 240.0) {
        return Err("--fps must be between 0 and 240".into());
    }

    // opened at the first finished frame, so a bad input never overwrites an earlier video
    let mut sink = None;
    let mut offset = 0.0;
    let mut frames = 0u32;
    let mut cache: Vec<(Vec<PathBuf>, Vec<Model>)> = Vec::new();
    let begun = Instant::now();
    for (n, shot) in film.shots.iter().enumerate() {
        let files: Vec<PathBuf> = shot.models.iter().map(|m| m.file.clone()).collect();
        // shots often share models: keep only the last set, so long films do not pile up memory
        if !cache.last().is_some_and(|c| c.0 == files) {
            cache.clear();
            let models = files.iter().map(|f| load(f, o.smooth)).collect::<Result<_, _>>()?;
            cache.push((files, models));
        }
        let models = &cache[0].1;
        let stage = Stage::new(shot, models)?;
        let stored = models.iter().map(Model::animation_seconds).fold(0.0, f32::max);
        let last_key = shot.last_key();
        let seconds = shot.seconds.unwrap_or_else(|| Some(stored.max(last_key)).filter(|s| *s > 0.0).unwrap_or(8.0));
        if !(seconds > 0.0 && seconds <= 36_000.0) {
            return Err("a shot must last longer than 0 seconds".into());
        }
        let moving = stored > 0.0 || !shot.tracks.is_empty();
        let camera = if shot.camera.is_empty() { None } else { Some(shot.camera.as_slice()) };
        let auto = camera.is_none().then(|| turntable(&stage, seconds, moving, stored > 0.0, film.size));
        let count = (seconds * film.fps).round().max(1.0) as u32;
        for f in 0..count {
            let t = if still { o.at - offset } else { f as f32 / film.fps };
            if still && !(0.0..seconds).contains(&t) && n + 1 < film.shots.len() {
                break;
            }
            // motion blur: spread the samples over the time the shutter is open
            let slices = if moving && shot.shutter > 0.0 { film.samples.min(8) } else { 1 };
            let times: Vec<f32> =
                (0..slices).map(|i| t + shot.shutter * (i as f32 + 0.5) / slices as f32 / film.fps).collect();
            let moments: Vec<_> = times.iter().map(|t| stage.moment(*t)).collect();
            let cams: Vec<CameraKey> = times
                .iter()
                .map(|t| {
                    let mut c = match (camera, &auto) {
                        (Some(keys), _) => shot::camera_at(keys, *t),
                        (None, Some(a)) => a.at(*t),
                        (None, None) => CameraKey { t: 0.0, pos: V3::ONE, look: V3::ZERO, fov: 35.0 },
                    };
                    if let Some(name) = &shot.follow {
                        let shift = stage.carry(name, *t).t;
                        (c.pos, c.look) = (c.pos + shift, c.look + shift);
                    }
                    c
                })
                .collect();
            let frame = render(&moments, &cams, film.size, film.samples, frames);
            let rgb = develop::develop(&frame, shot.exposure * stage.exposure(), o.denoise);
            let to = match &mut sink {
                Some(open) => open,
                none => none.insert(out::Sink::open(output, film.size, film.fps)?),
            };
            to.push(&rgb, film.size)?;
            frames += 1;
            if frames % 30 == 0 {
                let per = begun.elapsed().as_secs_f32() / frames as f32;
                eprintln!("shot {}: frame {}/{count} ({per:.2} s a frame)", n + 1, f + 1);
            }
            if still {
                break;
            }
        }
        if still && frames > 0 {
            break;
        }
        offset += seconds;
    }
    sink.ok_or("there was nothing to render")?.close()?;
    println!("{}: {frames} frame(s) in {:.1} s", output.display(), begun.elapsed().as_secs_f32());
    Ok(())
}

fn load(path: &Path, smooth: Option<f32>) -> Result<Model, String> {
    let start = Instant::now();
    let m = Model::load(path, smooth)?;
    eprintln!(
        "{}: {} triangles, {} materials, {} textures ({:.1} s)",
        path.display(),
        m.triangles,
        m.materials.len() - 1,
        m.textures.len(),
        start.elapsed().as_secs_f32()
    );
    Ok(m)
}

/// One full circle around the model, close enough to fill the frame but never cropping it.
struct Turntable {
    look: V3,
    dist: f32,
    seconds: f32,
    /// False holds the first view: a model with its own animation should not also be circled.
    turning: bool,
}

const TABLE_FOV: f32 = 28.0;
const TABLE_TILT: f32 = 0.22;

impl Turntable {
    fn view(&self, angle: f32) -> CameraKey {
        let (s, c) = angle.sin_cos();
        let dir = v3(s * TABLE_TILT.cos(), TABLE_TILT.sin(), c * TABLE_TILT.cos());
        CameraKey { t: 0.0, pos: self.look + dir * self.dist, look: self.look, fov: TABLE_FOV }
    }
    fn at(&self, t: f32) -> CameraKey {
        // starts at a front three-quarter view; models face -Z
        let turned = if self.turning { t / self.seconds } else { 0.0 };
        self.view(std::f32::consts::PI * 0.82 + turned * std::f32::consts::TAU)
    }
}

fn turntable(stage: &Stage, seconds: f32, moving: bool, animated: bool, size: [usize; 2]) -> Turntable {
    // frame everything the model reaches at any time, so the picture never zooms while parts move
    let mut all = Aabb::EMPTY;
    for i in 0..=if moving { 24 } else { 0 } {
        all.join(&stage.moment(seconds * i as f32 / 24.0).bounds());
    }
    let look = all.centre();
    let half = (all.hi - all.lo) * 0.5;
    let up = (TABLE_FOV.to_radians() * 0.5).tan() * 0.90;
    let wide = up * size[0] as f32 / size[1] as f32;
    let mut dist = 0.0f32;
    for step in 0..72 {
        let cam = Turntable { look: V3::ZERO, dist: 1.0, seconds: 1.0, turning: true }.view(step as f32 * 5.0f32.to_radians());
        let f = -cam.pos;
        let side = f.cross(v3(0.0, 1.0, 0.0)).unit();
        let top = side.cross(f);
        for c in 0..8 {
            let sign = |bit: usize| if c >> bit & 1 == 0 { -1.0 } else { 1.0 };
            let p = v3(half.x * sign(0), half.y * sign(1), half.z * sign(2));
            dist = dist.max(p.dot(side).abs() / wide - p.dot(f)).max(p.dot(top).abs() / up - p.dot(f));
        }
    }
    Turntable { look, dist: dist.max(1e-3), seconds, turning: !animated }
}
