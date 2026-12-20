# Roblox cars

Three low-poly cars built with Sculta and exported as `.glb` files you can import into Roblox Studio.

![Supercar, sedan and classic](lineup.png)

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
- **No z-fighting, not even hidden.** No two parts share a face plane anywhere. After export, `dezfight.py` pulls every part except `body` inward by 1.5 mm along its surface normals. That separates every face that used to touch another part, such as a lamp in its recess, glass in its frame or a seat against the cabin wall. No part moves more than about 3.5 mm (0.01 stud), and every part stays watertight. `check_zfight.py` scans the finished files and fails if it finds any shared face plane between parts, visible or buried:

  ```bash
  python3 check_zfight.py supercar.glb sedan.glb classic.glb
  # supercar.glb: visible z-fight overlaps=0  hidden back-to-back contacts=0  (same for the others)
  ```

- **Clean geometry.** Every part is watertight and passes `sculta eval --strict --critique` with no part-intersection, thin-wall or empty-result warnings. Lights, the grille and trim are cut into the body so their faces meet flush instead of overlapping.

The lint still reports `FLOATING_SHELL` for parts that hold matching pieces on both sides of the car, such as the two headlights or the four seats. This is intended: one MeshPart per material means fewer draw calls in Roblox.

## Import into Roblox Studio

1. Open **Avatar ▸ Import 3D** (or File ▸ Import 3D) and pick a `.glb`.
2. Leave the file's unit as metres. Studio converts it to studs, so a car comes out about 17–18 studs long.
3. If the car doesn't face the way you expect, set the importer's **World Forward** to **Front** and **World Up** to **Top**. The nose is on −Z.
4. Click **Import**. You get a Model holding the named MeshParts.
5. To drive it, add a `VehicleSeat` facing forward and connect each `wheel_*` part to `body` with a `HingeConstraint` (Motor actuator). Then anchor nothing and weld the remaining parts to `body`.

## Edit and rebuild

The `.sculta` scripts are the source files. The proportions are set by a few scalars at the top of each one (`wb` is the wheelbase, `wr` the wheel radius, `wy` the track), followed by the side, front and plan silhouettes. Change a number or a `mat(...)` colour, then rebuild all three cars:

```bash
cargo build --release -p sculta-cli
examples/roblox-cars/build.sh
```

For each car, `build.sh` builds the GLB in Sculta's strict mode (watertight parts, lint clean), runs `dezfight.py`, then runs `check_zfight.py` on the results. Run the scripts yourself only through `build.sh`, or with `--scene` and the DeZfight pass. Without `--scene` only the last part is exported, and skipping DeZfight leaves parts touching.

### Notes on the modelling

- Each body is the intersection of three extruded silhouettes: side, front and plan, the way a blueprint is drawn. The front silhouette gives the cabin its inward-leaning sides.
- Sculta's `mirror(y)` works like Blender's Mirror modifier: it joins the part to its reflection. To get a true reflection, the scripts use `scale(1, -1, 1)` for parts and `rot(-90, 0, 0)` for the left wheels.
- `rot()` turns around the world origin. To tilt a seat back around its own centre, use the `tilt(m, angle, x, z)` helper.
