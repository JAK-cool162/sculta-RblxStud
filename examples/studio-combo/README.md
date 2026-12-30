# studio-combo

A lettered block rig throws a punch-and-kick combo in an editor window, with a camera that whips around it.
Every block floats free: arms and legs are not tied to their joints.

Everything is made from nothing: `models/cast.sculta` (blocks, head, fist lamps), `paint.js` (letters, face, floor lines), `draw.js` (sky, floor, light), `screen.js` (editor panels), `sound.py` (beat, whooshes, thumps).

```
node bake.cjs                          # sculta -> models.json
node render.cjs frames 1920 4 4        # needs poses.json
python sound.py poses.json sound.wav
```

`poses.json` holds the movement and is not in the repository. Its shape: `{F: lens in pixels of a 1024x576 picture, f: [{y: turn, p: tilt, e: [camera], C: [6 block middles], R: [6 turns, 3x3 row by row]}]}`, blocks in the order torso, head, right arm, left arm, right leg, left leg.
