//! The sound track: audio files, built-in effects and chip-tune notes, mixed and joined to the video.
use crate::shot::{number, number_or, only};
use serde_json::Value;
use std::f32::consts::TAU;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

const RATE: f32 = 48_000.0;
type Track = Vec<[f32; 2]>;

enum Source {
    File(PathBuf, Track),
    Effect(Effect),
    Notes(Vec<Note>, Wave),
}

#[derive(Clone, Copy, PartialEq)]
enum Effect {
    Engine,
    Door,
    Wind,
    Rain,
    Beep,
    Coin,
    Jump,
    Boom,
    Gun,
    Hit,
    Step,
    Reload,
}

const EFFECTS: [(&str, Effect); 12] = [
    ("engine", Effect::Engine), ("door", Effect::Door), ("wind", Effect::Wind), ("rain", Effect::Rain),
    ("beep", Effect::Beep), ("coin", Effect::Coin), ("jump", Effect::Jump), ("boom", Effect::Boom),
    ("gun", Effect::Gun), ("hit", Effect::Hit), ("step", Effect::Step), ("reload", Effect::Reload),
];

#[derive(Clone, Copy)]
enum Wave {
    Square,
    Triangle,
    Saw,
    Sine,
    Noise,
}

struct Note {
    start: f32,
    length: f32,
    pitches: Vec<f32>,
}

pub struct Sound {
    source: Source,
    at: f32,
    seconds: Option<f32>,
    volume: f32,
    /// -1 left, 1 right.
    pan: f32,
    fade: [f32; 2],
    pitch: f32,
    repeat: bool,
}

/// The same hiss every time, so a film always sounds alike.
struct Hiss(u32);

impl Hiss {
    fn next(&mut self) -> f32 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 17;
        self.0 ^= self.0 << 5;
        self.0 as f32 / u32::MAX as f32 * 2.0 - 1.0
    }
}

/// "C4", "F#3" or "Bb5" as a frequency; A4 is 440 Hz.
fn pitch_of(name: &str) -> Option<f32> {
    let mut c = name.chars().peekable();
    let step = [9, 11, 0, 2, 4, 5, 7][(c.next()?.to_ascii_uppercase() as usize).checked_sub('A' as usize).filter(|i| *i < 7)?];
    let bend = match c.peek() {
        Some('#') => 1,
        Some('b') => -1,
        _ => 0,
    };
    if bend != 0 {
        c.next();
    }
    let octave: i32 = c.collect::<String>().parse().ok().filter(|o| (0..=9).contains(o))?;
    Some(440.0 * 2.0f32.powf((step + bend + (octave - 4) * 12 - 9) as f32 / 12.0))
}

/// Notes separated by spaces, one step each: "C4", "C4+E4" together, "C4:2" two steps long, "-" a rest.
/// "|" may be used to mark bars.
fn read_notes(text: &str, step: f32) -> Result<(Vec<Note>, f32), String> {
    let mut at = 0.0;
    let mut notes = Vec::new();
    for word in text.split_whitespace().filter(|w| *w != "|") {
        let (name, steps) = word.split_once(':').unwrap_or((word, "1"));
        let steps: f32 = steps.parse().ok().filter(|s| *s > 0.0 && *s <= 256.0).ok_or_else(|| format!("note \"{word}\": bad length"))?;
        if name != "-" {
            let pitches = name
                .split('+')
                .map(|n| pitch_of(n).ok_or_else(|| format!("\"{word}\" is not a note (try C4, F#3, C4+E4, C4:2 or -)")))
                .collect::<Result<_, _>>()?;
            notes.push(Note { start: at, length: steps * step, pitches });
        }
        at += steps * step;
    }
    Ok((notes, at))
}

impl Sound {
    pub fn file(path: &Path) -> Sound {
        let source = Source::File(path.to_owned(), Vec::new());
        Sound { source, at: 0.0, seconds: None, volume: 1.0, pan: 0.0, fade: [0.0, 1.0], pitch: 1.0, repeat: true }
    }

    pub fn read(v: &Value, dir: &Path) -> Result<Sound, String> {
        only(v, "sound", &[
            "file", "play", "notes", "wave", "tempo", "at", "seconds", "volume", "pan", "fade", "pitch", "loop",
        ])?;
        let mut length = None;
        let source = match (v["file"].as_str(), v["play"].as_str(), v["notes"].as_str()) {
            (Some(f), None, None) => Source::File(dir.join(f), Vec::new()),
            (None, Some(p), None) => {
                let known = || EFFECTS.map(|e| e.0).join(", ");
                let hit = EFFECTS.iter().find(|e| e.0 == p);
                Source::Effect(hit.ok_or_else(|| format!("unknown effect \"{p}\" ({})", known()))?.1)
            }
            (None, None, Some(n)) => {
                // eighth notes: two steps a beat
                let step = 30.0 / number_or(&v["tempo"], "tempo", 120.0)?.clamp(10.0, 1000.0);
                let (notes, total) = read_notes(n, step)?;
                length = Some(total);
                let wave = match v["wave"].as_str() {
                    None | Some("square") => Wave::Square,
                    Some("triangle") => Wave::Triangle,
                    Some("saw") => Wave::Saw,
                    Some("sine") => Wave::Sine,
                    Some("noise") => Wave::Noise,
                    Some(w) => return Err(format!("unknown wave \"{w}\" (square, triangle, saw, sine, noise)")),
                };
                Source::Notes(notes, wave)
            }
            _ => return Err("a sound needs exactly one of \"file\", \"play\" or \"notes\"".into()),
        };
        let repeat = v["loop"].as_bool().unwrap_or(false);
        let fade = match &v["fade"] {
            Value::Null => [0.0; 2],
            f => [number(&f[0], "fade in")?.max(0.0), number(&f[1], "fade out")?.max(0.0)],
        };
        let seconds = if v["seconds"].is_null() { None } else { Some(number(&v["seconds"], "sound seconds")?) };
        Ok(Sound {
            source,
            at: number_or(&v["at"], "sound at", 0.0)?.max(0.0),
            seconds: seconds.or(length.filter(|_| !repeat)),
            volume: number_or(&v["volume"], "volume", 1.0)?.clamp(0.0, 10.0),
            pan: number_or(&v["pan"], "pan", 0.0)?.clamp(-1.0, 1.0),
            fade,
            pitch: number_or(&v["pitch"], "pitch", 1.0)?.clamp(0.1, 10.0),
            repeat,
        })
    }

    /// Read audio files now, so a missing one is reported before hours of rendering.
    pub fn load(&mut self) -> Result<(), String> {
        let Source::File(path, data) = &mut self.source else { return Ok(()) };
        std::fs::metadata(&*path).map_err(|e| format!("{}: {e}", path.display()))?;
        let mut url = std::ffi::OsString::from("file:");
        url.push(&*path);
        let out = Command::new("ffmpeg")
            .args(["-v", "error", "-i"])
            .arg(url)
            .args(["-vn", "-ac", "2", "-ar", "48000", "-f", "f32le", "-"])
            .stdin(Stdio::null())
            .output()
            .map_err(|e| format!("cannot start ffmpeg ({e}), which sound needs"))?;
        if !out.status.success() || out.stdout.is_empty() {
            let why = String::from_utf8_lossy(&out.stderr);
            return Err(format!("{}: no sound in it ({})", path.display(), why.lines().next().unwrap_or("it is silent")));
        }
        let f = |b: &[u8]| f32::from_le_bytes([b[0], b[1], b[2], b[3]]);
        *data = out.stdout.chunks_exact(8).map(|c| [f(&c[..4]), f(&c[4..])]).collect();
        Ok(())
    }

    /// This sound on its own, at most `room` seconds long.
    fn samples(&self, room: f32) -> Track {
        let want = (self.seconds.unwrap_or(room).min(room).max(0.0) * RATE) as usize;
        let mut one = match &self.source {
            Source::File(_, data) => {
                let step = f64::from(self.pitch);
                let at = |i: usize| -> Option<[f32; 2]> {
                    let p = i as f64 * step;
                    let (a, t) = (data.get(p as usize)?, p.fract() as f32);
                    let b = data.get(p as usize + 1).unwrap_or(a);
                    Some([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t])
                };
                (0..want).map_while(at).collect()
            }
            Source::Effect(e) => e.samples(want, self.pitch),
            Source::Notes(notes, wave) => {
                let end = notes.iter().map(|n| n.start + n.length).fold(0.0, f32::max);
                let mut out = vec![[0.0; 2]; ((end * RATE) as usize).min(want)];
                for n in notes {
                    n.play(*wave, self.pitch, &mut out);
                }
                out
            }
        };
        if self.repeat && !one.is_empty() {
            let n = one.len();
            one = (0..want).map(|i| one[i % n]).collect();
        }
        // even a hard cut gets a few milliseconds of fade, or it clicks
        let n = one.len();
        let (fade_in, fade_out) = (self.fade[0].max(0.003) * RATE, self.fade[1].max(0.012) * RATE);
        let (left, right) = ((1.0 - self.pan).min(1.0), (1.0 + self.pan).min(1.0));
        for (i, s) in one.iter_mut().enumerate() {
            let k = (i as f32 / fade_in).min((n - i) as f32 / fade_out).min(1.0) * self.volume;
            *s = [s[0] * k * left, s[1] * k * right];
        }
        one
    }
}

impl Note {
    fn play(&self, wave: Wave, pitch: f32, out: &mut Track) {
        let first = (self.start * RATE) as usize;
        let n = (self.length * RATE * 0.94) as usize;
        for hz in self.pitches.iter().map(|p| p * pitch) {
            let mut hiss = Hiss(hz.to_bits() | 1);
            let (mut phase, mut held) = (0.0f32, hiss.next());
            for i in 0..n {
                let Some(slot) = out.get_mut(first + i) else { break };
                phase += hz / RATE;
                if phase >= 1.0 {
                    phase -= 1.0;
                    held = hiss.next();
                }
                let t = i as f32 / RATE;
                // quick attack, slow fall, short release
                let shape = (t / 0.004).min(1.0) * (0.35 + 0.65 * (-t * 5.0).exp()) * ((n - i) as f32 / 400.0).min(1.0);
                let s = match wave {
                    Wave::Square => (if phase < 0.5 { 1.0 } else { -1.0 }) * 0.5,
                    Wave::Triangle => 4.0 * (phase - 0.5).abs() - 1.0,
                    Wave::Saw => (phase * 2.0 - 1.0) * 0.6,
                    Wave::Sine => (phase * TAU).sin(),
                    Wave::Noise => held * 0.6 * (-t * 18.0).exp(),
                } * shape
                    * 0.32;
                slot[0] += s;
                slot[1] += s;
            }
        }
    }
}

impl Effect {
    /// Lasting sounds fill `want` samples; short ones play once.
    fn samples(self, want: usize, pitch: f32) -> Track {
        let natural = match self {
            Effect::Engine | Effect::Wind | Effect::Rain => f32::INFINITY,
            Effect::Door => 0.45,
            Effect::Beep => 0.18,
            Effect::Coin => 0.5,
            Effect::Jump => 0.28,
            Effect::Boom => 1.6,
            Effect::Gun => 0.7,
            Effect::Hit => 0.3,
            Effect::Step => 0.12,
            Effect::Reload => 0.42,
        };
        let n = want.min((natural * RATE) as usize);
        let mut hiss = [Hiss(0x1234_5679), Hiss(0x9ABC_DEF1)];
        let mut low = [[0.0f32; 2]; 2];
        let mut phase = 0.0f32;
        (0..n)
            .map(|i| {
                let t = i as f32 / RATE;
                let raw = [hiss[0].next(), hiss[1].next()];
                // hiss through a two-step low-pass; `cut` near 0 is a rumble, 1 is bright
                let mut soft = |cut: f32| -> [f32; 2] {
                    std::array::from_fn(|c| {
                        low[c][0] += (raw[c] - low[c][0]) * cut;
                        low[c][1] += (low[c][0] - low[c][1]) * cut;
                        low[c][1]
                    })
                };
                let both = |s: f32| [s, s];
                match self {
                    Effect::Engine => {
                        // four firings a turn with a slight stumble, plus road and exhaust noise
                        let hz = 46.0 * pitch * (1.0 + 0.012 * (t * 5.3).sin() + 0.008 * (t * 13.7).sin());
                        phase = (phase + hz / RATE).fract();
                        let tone = |k: f32, a: f32| (phase * k * TAU).sin() * a;
                        let body = tone(1.0, 0.45) + tone(2.0, 0.55) + tone(3.0, 0.16) + tone(4.0, 0.26) + tone(6.0, 0.10);
                        let n = soft(0.06);
                        let puff = 0.6 + 0.4 * (phase * 2.0 * TAU).sin();
                        [body * 0.22 + n[0] * puff * 0.9, body * 0.22 + n[1] * puff * 0.9]
                    }
                    Effect::Wind => {
                        let gust = 0.55 + 0.3 * (t * 0.9).sin() + 0.15 * (t * 2.3 + 1.0).sin();
                        soft((0.03 * pitch).min(1.0)).map(|s| s * gust * 2.2)
                    }
                    Effect::Rain => soft((0.45 * pitch).min(1.0)).map(|s| s * 0.22),
                    Effect::Door => {
                        // latch click, then the thud of the panel
                        let n = soft(0.10);
                        let click = raw[0] * (-t * 420.0).exp() * 0.35;
                        let after = (t - 0.035).max(0.0);
                        let on = if t > 0.035 { 1.0 } else { 0.0 };
                        phase += 82.0 * pitch * (1.0 - 0.35 * (after * 6.0).min(1.0)) / RATE;
                        let thud = ((phase * TAU).sin() * 0.75 + n[0] * 2.4) * (-after * 17.0).exp() * on;
                        both(click + thud)
                    }
                    Effect::Beep => {
                        phase = (phase + 880.0 * pitch / RATE).fract();
                        both(if phase < 0.5 { 0.2 } else { -0.2 })
                    }
                    Effect::Coin => {
                        let hz = if t < 0.075 { 987.8 } else { 1318.5 };
                        phase = (phase + hz * pitch / RATE).fract();
                        both((if phase < 0.5 { 0.2 } else { -0.2 }) * (-(t - 0.075).max(0.0) * 8.0).exp())
                    }
                    Effect::Jump => {
                        phase = (phase + (260.0 + 1900.0 * t) * pitch / RATE).fract();
                        both((if phase < 0.25 { 0.2 } else { -0.2 }) * (1.0 - t / 0.28))
                    }
                    Effect::Gun => {
                        // crack, punch, and a tail that rolls off the walls
                        let n = soft((0.55 * (-t * 30.0).exp() + 0.05).min(1.0));
                        phase += 150.0 * pitch * (-t * 22.0).exp() / RATE;
                        let punch = (phase * TAU).sin() * 0.5 * (-t * 24.0).exp();
                        let tail = 0.9 * (-t * 38.0).exp() + 0.5 * (-t * 7.0).exp();
                        n.map(|s| (s * 1.8 * tail + punch).tanh() * 0.8)
                    }
                    Effect::Hit => {
                        // a dull smack with a little snap on top
                        let n = soft(0.16);
                        phase += 115.0 * pitch * (1.0 - t * 1.6) / RATE;
                        let k = (-t * 26.0).exp();
                        n.map(|s| ((phase * TAU).sin() * 0.7 + s * 1.6) * k)
                    }
                    Effect::Step => soft((0.09 * pitch).min(1.0)).map(|s| s * 2.0 * (-t * 45.0).exp()),
                    Effect::Reload => {
                        // magazine out, magazine in
                        let click = |at: f32, hz: f32| {
                            let t = t - at;
                            if t < 0.0 { 0.0 } else { ((t * hz * TAU).sin() * 0.3 + raw[0] * 0.4) * (-t * 90.0).exp() }
                        };
                        both(click(0.0, 1400.0 * pitch) + click(0.3, 900.0 * pitch) * 1.3)
                    }
                    Effect::Boom => {
                        let n = soft(0.05 * (-t * 2.0).exp() + 0.006);
                        phase += 58.0 * pitch * (-t * 1.6).exp() / RATE;
                        let k = (-t * 3.2).exp();
                        let hum = (phase * TAU).sin() * 0.55;
                        [(hum + n[0] * 4.0) * k, (hum + n[1] * 4.0) * k]
                    }
                }
            })
            .collect()
    }
}

/// Mix sounds into one track of exactly `total` seconds. Each comes with the time its shot starts and when it
/// must have ended by.
pub fn mix(list: &[(&Sound, f32, f32)], total: f32) -> Track {
    let mut out = vec![[0.0f32; 2]; (total * RATE).round() as usize];
    for (sound, start, end) in list {
        let at = start + sound.at;
        let first = (at * RATE) as usize;
        for (slot, s) in out.iter_mut().skip(first).zip(sound.samples(end - at)) {
            slot[0] += s[0];
            slot[1] += s[1];
        }
    }
    // turn everything down together rather than letting loud moments distort
    let peak = out.iter().flatten().fold(0.0f32, |a, s| a.max(s.abs()));
    if peak > 0.9 {
        out.iter_mut().flatten().for_each(|s| *s *= 0.9 / peak);
    }
    out
}

pub fn write_wav(path: &Path, track: &Track) -> Result<(), String> {
    let bytes = track.len() as u64 * 4;
    let size = u32::try_from(bytes).ok().filter(|b| *b < u32::MAX - 64).ok_or("the sound track is too long")?;
    let mut b = Vec::with_capacity(44 + track.len() * 4);
    b.extend(b"RIFF");
    b.extend((36 + size).to_le_bytes());
    b.extend(b"WAVEfmt ");
    b.extend(16u32.to_le_bytes());
    b.extend([1u16, 2].iter().flat_map(|n| n.to_le_bytes()));
    b.extend([RATE as u32, RATE as u32 * 4].iter().flat_map(|n| n.to_le_bytes()));
    b.extend([4u16, 16].iter().flat_map(|n| n.to_le_bytes()));
    b.extend(b"data");
    b.extend(size.to_le_bytes());
    b.extend(track.iter().flatten().flat_map(|s| ((s * 32767.0).round() as i16).to_le_bytes()));
    std::fs::write(path, b).map_err(|e| format!("{}: {e}", path.display()))
}

/// Give a finished video this sound track, replacing any it had. The picture is copied, not encoded again.
pub fn join(video: &Path, track: &Track) -> Result<(), String> {
    let beside = |tail: &str| {
        let mut name = video.file_stem().unwrap_or_default().to_owned();
        name.push(tail);
        video.with_file_name(name)
    };
    let ext = video.extension().unwrap_or_default().to_string_lossy();
    let (wav, done) = (beside(".sound-part.wav"), beside(&format!(".sound-part.{ext}")));
    let tidy = |r: Result<(), String>| {
        // whatever happened, leave only the video behind
        let _ = std::fs::remove_file(&wav);
        if r.is_err() {
            let _ = std::fs::remove_file(&done);
        }
        r
    };
    if let Err(e) = write_wav(&wav, track) {
        return tidy(Err(e));
    }
    let status = Command::new("ffmpeg")
        .args(["-y", "-loglevel", "error", "-i"])
        .arg(video)
        .arg("-i")
        .arg(&wav)
        .args(["-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k"])
        .args(["-movflags", "+faststart"])
        .arg(&done)
        .stdin(Stdio::null())
        .status();
    tidy(match status {
        Ok(s) if s.success() => std::fs::rename(&done, video).map_err(|e| format!("{}: {e}", video.display())),
        Ok(_) => Err(format!("ffmpeg could not add the sound to {}", video.display())),
        Err(e) => Err(format!("cannot start ffmpeg ({e})")),
    })
}

#[cfg(test)]
mod tests {
    use super::{mix, pitch_of, Sound, EFFECTS, RATE};
    use serde_json::{json, Value};
    use std::path::Path;

    fn sound(v: Value) -> Sound {
        Sound::read(&v, Path::new(".")).expect("valid sound")
    }

    fn loud(track: &[[f32; 2]], from: f32, to: f32) -> f32 {
        let part = &track[(from * RATE) as usize..(to * RATE) as usize];
        (part.iter().flatten().map(|s| s * s).sum::<f32>() / part.len() as f32 / 2.0).sqrt()
    }

    #[test]
    fn notes_have_the_right_pitch() {
        for (name, hz) in [("A4", 440.0), ("C4", 261.63), ("F#3", 185.0), ("Bb5", 932.33), ("c0", 16.35)] {
            assert!((pitch_of(name).unwrap_or(0.0) / hz - 1.0).abs() < 1e-3, "{name}");
        }
        for bad in ["H4", "C", "", "4", "C#"] {
            assert!(pitch_of(bad).is_none(), "{bad}");
        }
        // and are heard at it: count upward zero crossings of a half-second A4
        let s = sound(json!({"notes": "A4", "tempo": 60, "wave": "sine"}));
        let track = mix(&[(&s, 0.0, 9.0)], 0.5);
        let up = track.windows(2).filter(|w| w[0][0] < 0.0 && w[1][0] >= 0.0).count();
        assert!((203..=208).contains(&up), "0.47 s of 440 Hz is about 207 waves, got {up}");
    }

    #[test]
    fn sounds_start_and_stop_where_they_should() {
        let beep = sound(json!({"play": "beep", "at": 0.5}));
        let engine = sound(json!({"play": "engine", "pan": -1}));
        let track = mix(&[(&beep, 1.0, 9.0), (&engine, 2.0, 2.5)], 3.0);
        assert_eq!(track.len(), 144_000);
        assert!(loud(&track, 0.0, 1.49) == 0.0 && loud(&track, 1.5, 1.65) > 0.05 && loud(&track, 1.7, 1.99) == 0.0);
        assert!(loud(&track, 2.05, 2.45) > 0.05 && loud(&track, 2.51, 3.0) == 0.0, "ends with its shot");
        assert!(track[2 * 48_000..].iter().all(|s| s[1] == 0.0), "panned hard left");
    }

    #[test]
    fn every_effect_is_heard_and_nothing_distorts() {
        let all: Vec<Sound> = EFFECTS.iter().map(|e| sound(json!({"play": e.0}))).collect();
        for (s, e) in all.iter().zip(EFFECTS) {
            let track = mix(&[(s, 0.0, 1.0)], 1.0);
            assert!(loud(&track, 0.0, 0.15) > 0.01, "{}", e.0);
            assert!(track.iter().flatten().all(|v| v.is_finite() && v.abs() <= 0.901), "{}", e.0);
        }
        let list: Vec<(&Sound, f32, f32)> = all.iter().chain(&all).map(|s| (s, 0.0, 1.0)).collect();
        assert!(mix(&list, 1.0).iter().flatten().all(|v| v.abs() <= 0.901));
    }

    #[test]
    fn mistakes_are_named() {
        let err = |v: Value| Sound::read(&v, Path::new(".")).err().unwrap_or_default();
        assert!(err(json!({"play": "meow"})).contains("engine"));
        assert!(err(json!({"notes": "C4 X9"})).contains("X9"));
        assert!(err(json!({"play": "door", "notes": "C4"})).contains("exactly one"));
        let mut lost = sound(json!({"file": "no-such.mp3"}));
        assert!(lost.load().err().unwrap_or_default().contains("no-such.mp3"));
    }
}
