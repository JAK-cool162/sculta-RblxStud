# aight bet

A small cartoon series. Every model is written in sculta; the bones, renderer, effects, handwriting, music and voices are plain code in this folder. No downloaded assets.

| Episode | Film | Sound | Length |
|---|---|---|---|
| 1. A fight, a taxi, a worm and a dragon | `film.js` | `sound.py` | 16.8 s |
| 2. He tells his flatmate about it | `film2.js` + `talk.js` | `sound2.py` | 32 s |

## Make it

```sh
node bake.cjs                              # sculta models -> models.json
node look.cjs sheet.jpg 480 1.0 2.5 7      # look at a few moments first (FILM=film2 for episode 2)
node render.cjs frames 1920 8 4            # folder, width, moments per frame (motion blur), workers; can be stopped and resumed
python3 sound.py ep1.wav
ffmpeg -framerate 30 -i frames/%04d.jpg -i ep1.wav -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a aac -shortest ep1.mp4
```

Episode 2: put `FILM=film2 END=32` in front of `render.cjs` and use `sound2.py`.

## How the acting works (episode 2)

- **Torso**: `dice` in `bake.cjs` cuts the torso into slices, and `bendp` in `gl.js` bends it along an arc: forward, sideways, twist. Head and shoulders ride on the end of that arc.
- **Arms**: `[forward, outward, twist, length, reach, shrug]`. A pose is hit in about 0.13 s, goes slightly too far, settles, then nearly holds still.
- **Talking**: `talk.js` splits each line into syllables. The same list drives the mouth, a nod of the chest and shoulders, the subtitles and the babble voice, so they always agree.
