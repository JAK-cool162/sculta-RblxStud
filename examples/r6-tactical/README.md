# R6 tactical scene

[r6-tactical.mp4](r6-tactical.mp4): two operators clear a yard at night. Classic six-part R6 bodies, game-style action (knockdowns, no blood), with generated sound and music.

| File | What it is |
|---|---|
| `operator.sculta`, `raider.sculta` | The two fighters. Each limb is its own part, and gear is named after the limb it moves with |
| `yard.sculta` | The set |
| `effects.sculta` | Tracers, casings, sparks, grenade, fire and smoke |
| `make_scene.py` | The choreography: poses, shots fired, cameras, sound. Writes `scene.json` and films it |

```bash
cargo build --release -p sculta-cli -p sculta-film
python3 examples/r6-tactical/make_scene.py out.mp4 --draft
```

Leave out `--draft` for full quality, which takes a good while. After changing only sounds, `--sound-only` updates a finished video in seconds.

A fighter is posed in a few words:

```python
alpha.run(0, 1.7, [1.9, 0, 3.05], shot)       # run there, with footsteps
alpha.aim(1.8, 2.1, facing=10)                # raise the carbine
shot.fire(alpha, [2.3, 2.4, 2.5], target)     # flash, recoil, tracer, casing and bang
raider.knocked_down(2.45, back=1.0)
```
