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

### Heavy rocks and voices

Two heavy rocks hide food. They are noticed only from close by and take two people. (Standing close is enough, the hands do not really grip.)

| rocks lifted a minute, simple legs | |
|---|---|
| before any practice with rocks | 0.22 |
| after practice, others sensed from anywhere | 1.09, muted 1.02 |
| after practice, others seen within 8 m, heard within 16 m | 1.67, muted 1.44 (2,800 worlds) |
| the same, words swapped at random | 1.63 against 1.65 |
| the same, heard from a wrong side | 1.62 against 1.65 |

So hearing somebody helps a little, but neither the word nor the direction is used: not a language. `node mute_test.js 1000 40000000 words` repeats the check.

### The dog

Its rules are written by hand: go for somebody alone, bite (costs 0.3 of a full belly), keep away from two together, run from a stone. Its running is learned, on top of a trot that is given.

| simple legs, all five together | before practice | after |
|---|---|---|
| bites a minute | 3.32 | 1.51 |
| stones thrown a minute | 0.49 | 1.22 |
| seconds until the world resets | 61 | 70 (58 on the real legs) |

Voices, 3,000 worlds each: words swapped at random, no clear change (69.9 s against 68.5, give or take 2.0). Heard from a wrong side: 1.87 bites a minute against 1.51, and 3.1 s less (give or take 2.0). They use where a shout comes from, not what is said.

### Crafting

A stick and a stone in hand, and standing still for 1.2 s, make a spear. It catches five fish in the shallow water, and the dog keeps away from it. A hand-written player lives 73 s without and 171 s with crafting.

| simple legs, all five together | before | first practice | second practice |
|---|---|---|---|
| spears a minute | 0.15 | 0.44 | 1.17 |
| fish a minute | 0.01 | 0.01 | 0.06 |
| seconds until the world resets | 70 | 69 | 72 (60 on the real legs) |

In the second practice some lives began with a spear, or with its parts, in hand, and every mind grew from 16 to 24 neurons (new ones start without a say, so it begins exactly as good). Tests always start with empty hands.
