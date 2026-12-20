# Roblox cars

Three low-poly cars built with Sculta, ready for Roblox Studio as MeshParts, as native Parts, or as loose blocks.

![Supercar, sedan and classic](lineup.png)

## Files for each car

| File | What it is | How to bring it in |
|---|---|---|
| `<car>.glb` | MeshPart model: about 20 named meshes, with no faces shared between parts | Import 3D |
| `<car>.secp.rbxmx` + `<car>.secp_meshes.glb` | Native Parts where Roblox has the shape (trim, lights, seats, glass); body, wheels and steering wheel as mesh | Insert from File, then Import 3D with "Insert Using Scene Position" |
| `<car>.allparts.rbxmx` + `<car>.allparts_meshes.glb` | The body, pillars and trim as rotated Parts too; only wheels and steering wheel as mesh | Same as above |
| `<car>.blocks.rbxmx` | Loose-block (voxel) version, 0.25-stud blocks | Insert from File |
| `<car>.t2p.rbxmx` | Everything as rotated Parts and WedgeParts (about 10 MB each, so not committed) | `build.sh --t2p`, then Insert from File |
| `<car>.blocks.drive.rbxmx` | **Drivable** block car: welded, wheels on motors, front steering, seat and drive script | Insert from File, press Play, walk up, press the **Drive** prompt, drive with WASD |
| `<car>.drive.rbxmx` | **Drivable** SecP car | Insert from File, Import 3D `<car>.secp_meshes.glb` with "Insert Using Scene Position", drag the MeshParts into the car Model, press Play |
| `<car>.anim.rbxmx` | SecP car rigged with **Motor6Ds** for the Animation Editor | As above, then select the car and run `tools/roblox/WeldLoose.lua` in the Command Bar |

| Car | MeshParts | SecP | All-parts | Blocks | T2P |
|---|---|---|---|---|---|
| Supercar | 19 | 615 parts + 8 meshes | 1,894 parts + 6 meshes | 640 | 10,414 |
| Sedan | 20 | 431 parts + 6 meshes | 1,537 parts + 5 meshes | 480 | 12,086 |
| Classic | 17 | 275 parts + 6 meshes | 983 parts + 5 meshes | 408 | 10,753 |

The converters and the rigger live in [`tools/roblox`](../../tools/roblox/README.md), and you can use them on any `.glb`. [Rig: welds, wheels, driving and animation](../../tools/roblox/README.md#rig-welds-wheels-driving-and-animation) explains the rigs and their `Config` values.

![The sedan through each converter](converters.png)

## The MeshPart models

| Car | File | Size (L × W × H) | Parts | Triangles |
|---|---|---|---|---|
| Wedge supercar (yellow, rear wing) | `supercar.glb` | 4.96 × 2.20 × 1.46 m | 19 | 6,908 |
| Retro sedan (light blue, chrome trim) | `sedan.glb` | 4.93 × 2.02 × 1.38 m | 20 | 8,980 |
| Boxy classic (red, twin square lamps) | `classic.glb` | 4.80 × 1.96 × 1.32 m | 17 | 7,906 |

All three are original, unbranded designs.

## What's in each model

- **Separate parts, named by job.** Examples: `body`, `glass`, `headlights`, `taillights`, `bumpers`, `seats`, `steering`, `wheel_FL`, `wheel_FR`, `wheel_RL`, `wheel_RR`. In Roblox each one becomes its own MeshPart, so you can recolour the paint, add lights or animate parts without editing the mesh.
- **Wheels pivot on their hubs.** Each wheel's origin is the centre of its axle, so you can spin it or attach a `HingeConstraint` or `CylindricalConstraint` directly.
- **Forward is −Z.** The nose points along a Roblox part's `LookVector`, the car's right is +X, and the tyres touch Y = 0.
- **Real interiors.** The cabins are hollow, with seats, a dash and a steering wheel behind see-through glass (alpha 0.35; the supercar's glass is darker at 0.6).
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
