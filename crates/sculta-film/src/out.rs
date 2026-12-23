//! Where finished frames go: one PNG, a folder of PNGs, or an MP4 through ffmpeg.
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};

pub enum Sink {
    Still(PathBuf),
    Folder(PathBuf, u32),
    Video(PathBuf, Child),
}

pub fn write_png(path: &Path, rgb: &[u8], size: [usize; 2]) -> Result<(), String> {
    let fail = |e: String| format!("{}: {e}", path.display());
    let file = std::fs::File::create(path).map_err(|e| fail(e.to_string()))?;
    let mut enc = png::Encoder::new(BufWriter::new(file), size[0] as u32, size[1] as u32);
    enc.set_color(png::ColorType::Rgb);
    enc.set_depth(png::BitDepth::Eight);
    let mut w = enc.write_header().map_err(|e| fail(e.to_string()))?;
    w.write_image_data(rgb).map_err(|e| fail(e.to_string()))
}

impl Sink {
    /// `.png` is a still, `.mp4`/`.mov`/`.mkv` a video, anything else without an extension a folder of frames.
    pub fn open(path: &Path, size: [usize; 2], fps: f32) -> Result<Sink, String> {
        let ext = path.extension().map(|e| e.to_string_lossy().to_lowercase());
        match ext.as_deref() {
            Some("png") => Ok(Sink::Still(path.to_owned())),
            Some("mp4" | "mov" | "mkv") => {
                let child = Command::new("ffmpeg")
                    .args(["-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s"])
                    .arg(format!("{}x{}", size[0], size[1]))
                    .args(["-r", &fps.to_string(), "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow"])
                    .args(["-crf", "18", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p"])
                    .args(["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"])
                    .args(["-movflags", "+faststart"])
                    .arg(path)
                    .stdin(Stdio::piped())
                    .spawn()
                    .map_err(|e| {
                        format!("cannot start ffmpeg ({e}); install it, or give a folder name to get PNG frames")
                    })?;
                Ok(Sink::Video(path.to_owned(), child))
            }
            None => {
                std::fs::create_dir_all(path).map_err(|e| format!("{}: {e}", path.display()))?;
                Ok(Sink::Folder(path.to_owned(), 0))
            }
            Some(other) => Err(format!("cannot write .{other} (use .mp4, .mov, .mkv, .png or a folder)")),
        }
    }

    pub fn push(&mut self, rgb: &[u8], size: [usize; 2]) -> Result<(), String> {
        match self {
            Sink::Still(path) => write_png(path, rgb, size),
            Sink::Folder(dir, n) => {
                *n += 1;
                write_png(&dir.join(format!("frame_{:05}.png", *n - 1)), rgb, size)
            }
            Sink::Video(_, child) => {
                let pipe = child.stdin.as_mut().ok_or("ffmpeg closed its input")?;
                pipe.write_all(rgb).map_err(|e| format!("ffmpeg stopped early: {e}"))
            }
        }
    }

    pub fn close(self) -> Result<(), String> {
        if let Sink::Video(path, mut child) = self {
            drop(child.stdin.take());
            let status = child.wait().map_err(|e| e.to_string())?;
            if !status.success() {
                return Err(format!("ffmpeg failed to write {}", path.display()));
            }
        }
        Ok(())
    }
}
