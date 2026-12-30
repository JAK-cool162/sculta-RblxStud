# one-punch

A block boxer throws one right straight, on a loop. Keyed by hand in `move.cjs`: a slow wind-up, a four-frame snap, a completely still hold, and an easy return.

```
node bake.cjs                       # sculta -> models.json
node move.cjs                       # keys -> poses.json, and checks that holds are still and the front foot does not slide
node render.cjs frames 1920 4 4     # 60 frames a second
python sound.py poses.json sound.wav
```
