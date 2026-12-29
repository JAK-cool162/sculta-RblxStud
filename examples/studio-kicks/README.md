# studio kicks

A shot-for-shot study of a short studio recording: a block dummy doing one kick and sweep combo six times while the camera walks around it.

Nothing is loaded from anywhere. The shapes are sculta (`models/cast.sculta`), the prints, letters, window and sky are drawn by code, and the sound is sine waves and noise.

    node bake.cjs                         # sculta -> models.json
    node render.cjs OUT 1920 4 4          # frames (width, samples per pixel side, workers)
    python sound.py poses.json sound.wav

`poses.json` (camera and three blocks for every frame) is not in the repository: the movement was measured from someone else's animation. Its shape is
`{F, f:[{c:[yaw,x,y,z], p:pitch, C:[3 centres], R:[3 turns, 9 numbers each], h:head turn}]}`, so any other movement can be put in.

| file | what it does |
|---|---|
| `models/cast.sculta` | blocks, head, hair, feathers, wings, arrows, floor |
| `letters.js`, `paint.js` | own alphabet, painted prints |
| `draw.js` | WebGL2 renderer: light, soft shadow, sky, floor |
| `stage.js` | puts everybody in place for a frame |
| `pets.js`, `screen.js` | small figures and the window around the view |
| `sound.py` | beat, whooshes and thumps, timed from how fast the feet move |
