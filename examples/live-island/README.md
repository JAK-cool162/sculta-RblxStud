# Live island

Five small minds (Kip, Lumi, Tavo, Mox, Bea) on an island made with sculta, in a 3D page written from scratch.
If one of them dies, the world starts again for all five. What they learned stays.

| File | What it is |
|---|---|
| `models/*.sculta` | volcano, palms, plants, rocks, food, a person of 1.75 m in separate limbs |
| `bake.js` | runs sculta, adds bumps, moss and colours, writes `models.json` |
| `body.js` | bones, joints and muscles with weight and limited strength |
| `train_legs.js` | learning to walk by trying (`legs_human.json`) |
| `world.js` | the island's rules: food, hunger, what they sense, the mind |
| `train_minds.js` | learning to live by trying (`minds.json`) |
| `live.js`, `test_live.js` | the minds on the real legs, and a test of it |
| `talk_stats.js` | what they say and when, and whether it helps (voices on against muted) |
| `gl.js`, `page.html`, `build.js` | the drawing and the page (`live-island.html`, one file) |

    node bake.js && node train_legs.js human 14 && node train_minds.js 8 && node test_live.js && node build.js

What is given: which senses and muscles there are, a walking rhythm, balance to the side (the body only falls forwards or backwards), turning, and that the nearest thing of each kind is felt. Getting up after a fall is not learned, they are put back on their feet.
What is learned: every step, and what is food. Nothing says that bananas are good or that the purple berries make you ill.

## Results so far

Time until one of the five starves and the world starts again:

| | |
|---|---|
| no practice (20 worlds) | 35 s |
| after practice (150 worlds) | 121 s, give or take 11 |
| the same, muted (150 worlds) | 124 s, give or take 11 |
| hand-written player that eats below 70 % (60 worlds) | 209 s |
| after practice, on the real legs (20 worlds) | 63 s, 3.8 falls a minute each |
| the same minds, legs that also practised on the island itself (40 worlds) | 103 s, 0.35 falls a minute each |

All but the last two use simple legs that never fall. The voices make no difference yet: some sounds go with some things (`lo` with coconuts, 2.6 times more than usual), but nobody gains from hearing them.

![report](island_report.png)
