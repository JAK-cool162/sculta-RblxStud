# Roblox cars

Three low-poly cars built with Sculta, ready for Roblox Studio as MeshParts, as native Parts, or as loose blocks.

![Supercar, sedan and classic](lineup.png)

## Files for each car

| File | What it is | How to bring it in |
|---|---|---|
| `<car>.glb` | MeshPart model: about 20 named meshes, with no faces shared between parts | Import 3D |
| `<car>.textured.glb` | The same MeshPart model with image textures (tyre tread, woven seats, carpet, brushed rims...) and glossy paint | Import 3D |
| `<car>.secp.rbxmx` + `<car>.secp_meshes.glb` | Native Parts where Roblox has the shape (trim, lights, seats, glass); body, wheels and steering wheel as mesh | Insert from File, then Import 3D with "Insert Using Scene Position" |
| `<car>.allparts.rbxmx` + `<car>.allparts_meshes.glb` | The body, pillars and trim as rotated Parts too; only wheels and steering wheel as mesh | Same as above |
| `<car>.blocks.rbxmx` | Loose-block (voxel) version, 0.25-stud blocks | Insert from File |
| `<car>.t2p.rbxmx` | Everything as rotated Parts and WedgeParts (about 10 MB each, so not committed) | `build.sh --t2p`, then Insert from File |
| `<car>.blocks.drive.rbxmx` | **Drivable** block car: welded, wheels on motors, front steering, seat and drive script | Insert from File, press Play, walk up, press the **Drive** prompt, drive with WASD |
| `<car>.drive.rbxmx` | **Drivable** SecP car | Insert from File, Import 3D `<car>.secp_meshes.glb` with "Insert Using Scene Position", drag the MeshParts into the car Model, press Play |
| `<car>.anim.rbxmx` | SecP car rigged with **Motor6Ds** for the Animation Editor | As above, then select the car and run `tools/roblox/WeldLoose.lua` in the Command Bar |

| Car | MeshParts | SecP | All-parts | Blocks | T2P |
|---|---|---|---|---|---|
| Supercar | 23 | 672 parts + 10 meshes | 2,142 parts + 6 meshes | 678 | 10,662 |
| Sedan | 36 | 548 parts + 10 meshes | 2,007 parts + 7 meshes | 610 | 12,984 |
| Classic | 29 | 616 parts + 8 meshes | 1,646 parts + 5 meshes | 525 | 11,413 |

The converters and the rigger live in [`tools/roblox`](../../tools/roblox/README.md), and you can use them on any `.glb`. [Rig: welds, wheels, driving and animation](../../tools/roblox/README.md#rig-welds-wheels-driving-and-animation) explains the rigs and their `Config` values.

![The sedan through each converter](converters.png)

## The film

[![Four shots from the film](film.png)](film.mp4)

[film.mp4](film.mp4) shows the textured cars with real lighting: the sedan driving by day, the classic opening its doors at sunset, the supercar's scissor doors in a studio, and the classic's headlights at night. It is ray traced by [`sculta-film`](../../crates/sculta-film/README.md). The wheels turn exactly as far as the road they cover, and the doors swing on the hinges the Roblox rigs use.

`python3 make_film.py` rebuilds it (`--draft` for a quick look). Its engine, door and wind sounds are generated; `--sound-only` redoes them without rendering again. It writes the shots to `film.json`, which you can edit and render yourself:

```bash
cargo build --release -p sculta-film
target/release/sculta-film examples/roblox-cars/film.json my-film.mp4
```

## Doors that open

Every door is its own set of parts, cut from the body with a real 12 mm panel gap: `door_FL`, `door_FR`, and on the sedan and the classic `door_RL` and `door_RR`. Each door has its panel and window glass, plus the handle and trim strip where the car has them (`door_FL_glass`, `door_FL_handle`, `door_FL_trim`). The sedan and the classic have four doors that swing out from their front edge. The supercar has two scissor doors that swing up.

![Doors open, as the rig hinges them](doors.png)

**Video:** [doors.mp4](doors.mp4) shows each car's doors opening and closing on the same hinges, with the same easing as the animations. `make_doors_video.py` rebuilds it (it needs ffmpeg).

- **Drive rigs** (`*.drive.rbxmx`): walk up to a door and press **F** to open or close it. Each door turns on a servo hinge, so it moves with the car's physics; set how far it opens with `Config/DoorOpenAngle`.
- **Animation rigs** (`*.anim.rbxmx`): each door has a Motor6D (`Door_FL`, ...), and `Animations` holds the `DoorsOpen` and `DoorsClose` animations. Press **E** on the car in a Studio play test to try them. For a live game, right-click each animation, choose **Save to Roblox**, and paste the ids into `DoorsOpenAnimation` and `DoorsCloseAnimation`. You can also edit them in the Animation Editor.

## The MeshPart models

| Car | File | Size (L × W × H) | Parts | Triangles |
|---|---|---|---|---|
| Wedge supercar (yellow, rear wing, scissor doors) | `supercar.glb` | 4.96 × 2.20 × 1.46 m | 23 | 7,152 |
| Retro sedan (light blue, chrome trim, 4 doors) | `sedan.glb` | 4.93 × 2.02 × 1.38 m | 36 | 9,824 |
| Boxy classic (red, twin square lamps, 4 doors) | `classic.glb` | 4.80 × 1.96 × 1.32 m | 29 | 8,590 |

All three are original, unbranded designs.

## What's in each model

- **Separate parts, named by job.** Examples: `body`, `glass`, `headlights`, `taillights`, `bumpers`, `seats`, `steering`, `door_FL` … `door_RR`, `wheel_FL` … `wheel_RR`. In Roblox each one becomes its own MeshPart, so you can recolour the paint, add lights or animate parts without editing the mesh.
- **Wheels pivot on their hubs.** Each wheel's origin is the centre of its axle, so you can spin it or attach a `HingeConstraint` or `CylindricalConstraint` directly.
- **Forward is −Z.** The nose points along a Roblox part's `LookVector`, the car's right is +X, and the tyres touch Y = 0.
- **Real interiors.** The cabins are hollow, with seats, a dash and a steering wheel behind see-through glass (alpha 0.35; the supercar's glass is darker at 0.6). As in a real car, the floor sits just above the underbody (about 0.36 m), so the seats sit low: front seats on pedestals with the cushion at about 0.58 m, and a rear bench between rounded wheel tubs. The sedan and the classic have dark carpet.
- **No z-fighting, not even hidden.** No two parts share a face plane anywhere. After export, [`tools/roblox/dezfight.py`](../../tools/roblox/dezfight.py) pulls every part except `body` inward by 1.5 mm along its surface normals. That separates every face that used to touch another part, such as a lamp in its recess, glass in its frame or a seat against the cabin wall. No part moves more than about 3.5 mm (0.01 stud), and every part stays watertight. `check_zfight.py` scans the finished files and fails if it finds any shared face plane between parts, visible or buried:

  ```bash
  python3 ../../tools/roblox/check_zfight.py --strict supercar.glb sedan.glb classic.glb
  # supercar.glb: visible z-fight overlaps=0  touching faces=0  (19 parts)   (same for the others)
  ```

  The `.rbxmx` files have zero visible overlaps as well. Their parts do touch face to face, as any brick build does, but those faces are never drawn over each other.

- **Clean geometry.** Every part is watertight and passes `sculta eval --strict --critique` with no part-intersection, thin-wall or empty-result warnings. Lights, the grille and trim are cut into the body so their faces meet flush instead of overlapping.

The lint still reports `FLOATING_SHELL` for parts that hold matching pieces on both sides of the car, such as the two headlights or the four seats. This is intended: one MeshPart per material means fewer draw calls in Roblox.

## Import into Roblox Studio

For the `.rbxmx` files, see [Importing into Roblox Studio](../../tools/roblox/README.md#importing-into-roblox-studio). For a MeshPart `.glb`:

1. Open **Avatar ▸ Import 3D** (or File ▸ Import 3D) and pick a `.glb`.
2. Leave the file's unit as metres. Studio converts it to studs, so a car comes out about 17–18 studs long.
3. If the car doesn't face the way you expect, set the importer's **World Forward** to **Front** and **World Up** to **Top**. The nose is on −Z.
4. Click **Import**. You get a Model holding the named MeshParts.
5. To drive it, rig it: `python3 ../../tools/roblox/rig.py sedan.glb sedan.meshrig.rbxmx` writes the rig on its own. Use Insert from File on that, import the `.glb` with **Insert Using Scene Position** ticked, and drag the MeshParts into the rig's Model. The drive script welds them in when you press Play. Add `--mode animate` for an Animation Editor rig instead.

## Edit and rebuild

The `.sculta` scripts are the source files. The proportions are set by a few scalars at the top of each one (`wb` is the wheelbase, `wr` the wheel radius, `wy` the track), followed by the side, front and plan silhouettes. Change a number or a `mat(...)` colour, then rebuild all three cars:

```bash
cargo build --release -p sculta-cli
examples/roblox-cars/build.sh
```

For each car, `build.sh` builds the GLB in Sculta's strict mode (watertight parts, lint clean). From that exact export it makes the SecP, all-parts and (with `--t2p`) T2P models. It then runs DeZfight to make `<car>.glb`, Blockifies that, and finally checks every output for z-fighting. It stops on the first failure.

### Notes on the modelling

- Each body is the intersection of three extruded silhouettes: side, front and plan, the way a blueprint is drawn. The front silhouette gives the cabin its inward-leaning sides.
- Sculta's `mirror(y)` works like Blender's Mirror modifier: it joins the part to its reflection. To get a true reflection, the scripts use `scale(1, -1, 1)` for parts and `rot(-90, 0, 0)` for the left wheels.
- `rot()` turns around the world origin. To tilt a seat back around its own centre, use the `tilt(m, angle, x, z)` helper.
