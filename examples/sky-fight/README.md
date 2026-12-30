# sky-fight

Two lettered block rigs fight on an endless checkerboard: portals in the floor, a ride through rings in the sky, a crash, one slow-motion punch and a white ball that grows until it swallows the floor.
Every block floats free: arms and legs are not tied to their joints.

Everything is made from nothing: `models/cast.sculta` (blocks, head, ball, ring, portal), `paint.js` (letters, face), `draw.js` (floor with coloured crosses, light, flat-faced ball), `sound.py` (beat, whooshes, pops, pings, booms).

```
node bake.cjs                          # sculta -> models.json
node render.cjs frames 1920 4 4        # needs poses.json
python sound.py poses.json sound.wav
```

`poses.json` holds the movement and is not in the repository. Its shape, in studs:

```
{F: lens in pixels of a 902x508 picture, tile: size of one floor tile, f: [{
  R: camera turn (3x3, row by row), e: [camera],
  nf: 1 = no floor, bk: 1 = floor always behind the bodies, fg: floor brightness,
  B: [{r: "A" or "B", C: [6 block middles], R: [6 turns]}],      torso, head, right arm, left arm, right leg, left leg
  S: [[x, y, z, radius]]                                          balls
  G: [[x, y, z, nx, ny, nz, radius]]                              rings
  D: [[x, y, z, nx, ny, nz, radius, grey]]                        portals
}]}
```
