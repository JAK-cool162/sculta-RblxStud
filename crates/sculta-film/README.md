# sculta-film

Ray-traced pictures and MP4 animations of textured `.glb` models. It runs on the CPU: no GPU, no Blender. MP4 needs `ffmpeg`.

```bash
cargo build --release -p sculta-film
sculta-film model.glb turntable.mp4                              # turns once, or plays its own animation
sculta-film model.glb picture.png --light sunset --size 3840x2160 --samples 32
sculta-film film.json film.mp4                                   # your own shots
```

A Sculta script becomes a film in two steps: `sculta eval --scene --out model.glb script.sculta`, then the above.

## What it draws

- **Textures** stored in the `.glb` (PNG or JPEG): colour, normal, roughness, metal and glow. [`tools/roblox/texture.py`](../../tools/roblox/README.md#texture-images-for-every-material) adds them to a model that has none.
- **Light:** `day`, `sunset`, `night` and `studio`, each with its own sky, sun and soft shadows, plus lamps and headlights you place. Light bounces once between surfaces.
- **Materials:** paint with a clear coat, metal, tinted glass, glowing lamps with a soft glow around them.
- **Ground:** `asphalt`, `road` (with lane markings and grass), `studio` or `none`.
- **Motion blur** on moving parts and cameras.
- **Animation stored in the file** (moving, turning and scaling nodes; the first animation plays).

## Size and speed

Frames go up to 16384 pixels a side. Models can have millions of triangles: a 3-million-triangle landscape rendered at 3840x2160 with 4 samples in 30 seconds on 4 cores that were also busy with another render, using 1.3 GB of memory.

The car film (1280x720, 10 samples) takes 2 to 5 seconds a frame on 4 cores. `--samples 4 --size 480x270 --fps 8` is a good draft. Building with `RUSTFLAGS="-C target-cpu=native"` can help a little.

## Options

| Option | Meaning | Default |
|---|---|---|
| `--size WxH` | Frame size | 1280x720 |
| `--fps N` | Frames per second | 30 |
| `--samples N` | Most rays per pixel; pixels that settle early use fewer | 16 |
| `--seconds N` | Length | the stored animation, else 8 |
| `--light`, `--ground` | See above | `day`, `asphalt` |
| `--at SECONDS` | The moment a `.png` shows | 0 |
| `--smooth DEGREES` | Round off edges flatter than this; 0 keeps the file's normals | 32 for Sculta's own exports, else 0 |
| `--no-denoise` | Keep the raw samples | |

If the output has no extension, it is a folder and gets numbered PNG frames.

## Shot files

```json
{
  "size": [1280, 720], "fps": 24, "samples": 16,
  "shots": [{
    "models": [{"file": "sedan.textured.glb", "name": "sedan", "at": [0, 0, 0], "turn": 0}],
    "seconds": 4, "light": "sunset", "ground": "road",
    "tracks": [
      {"node": "door_FL", "hinge": [-0.88, 0.86, -0.62], "axis": [0, -1, 0], "turn": [[0.5, 0], [2, 65]]},
      {"node": "sedan:", "move": [[0, [0, 0, 0]], [4, [0, 0, -30]]], "ease": "linear"}
    ],
    "camera": [
      {"t": 0, "pos": [-4, 1.2, -5], "look": [0, 0.6, 0], "fov": 36},
      {"t": 4, "pos": [-5, 1.4, 1], "look": [0, 0.6, 0]}
    ],
    "follow": "sedan:",
    "lamps": [{"node": "sedan:", "at": [0.6, 0.65, -2.5], "dir": [0, -0.07, -1], "cone": 30, "power": 90}]
  }]
}
```

- **Units:** metres and seconds, Y up. `file` is relative to the shot file.
- **`tracks`** move every part whose name (or a parent's name) starts with `node`. `sedan:` means the whole model called `sedan`, and `sedan:door_` only its doors. `turn` keys are `[time, degrees]` about the line through `hinge` along `axis`; `move` keys are `[time, [x, y, z]]`. Several tracks on one part apply in order, so list a wheel's spin before the car's movement. Motion starts and stops gently unless `"ease": "linear"`.
- **`camera`** follows a smooth curve through its keys. Without one, the camera circles the model (or holds still if the model has its own animation) at a distance where nothing leaves the frame. `follow` makes the camera ride along with a part.
- **`lamps`** shine everywhere, or as a spotlight with `cone` (half angle in degrees). With `node` they move with that part.
- **`shutter`** (0 to 1, default 0.5) sets motion blur, and `exposure` brightens or darkens a shot.
- Misspelt settings and tracks that match no part are errors, so nothing is skipped silently.

## Not supported

Skinned (bone) characters and morph targets do not move, compressed meshes (Draco, meshopt) are refused, and there is no sound.
