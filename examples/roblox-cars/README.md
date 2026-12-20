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
- **No z-fighting.** No two parts have overlapping faces in the same plane that can both be seen, so nothing flickers. `check_zfight.py` verifies this on the exported files:

  ```bash
  python3 check_zfight.py sedan.glb supercar.glb classic.glb
  ```

  The glass is a closed solid, so it isn't double-sided. A double-sided pane would flicker against its window frame.
- **Clean geometry.** Every part is watertight and passes `sculta eval --strict --critique` with no part-intersection, thin-wall or empty-result warnings. Lights, the grille and trim are cut into the body so their faces meet flush instead of overlapping.

The lint still reports `FLOATING_SHELL` for parts that hold matching pieces on both sides of the car, such as the two headlights or the four seats. This is intended: one MeshPart per material means fewer draw calls in Roblox.

## Import into Roblox Studio

1. Open **Avatar ▸ Import 3D** (or File ▸ Import 3D) and pick a `.glb`.
2. Leave the file's unit as metres. Studio converts it to studs, so a car comes out about 17–18 studs long.
3. If the car doesn't face the way you expect, set the importer's **World Forward** to **Front** and **World Up** to **Top**. The nose is on −Z.
4. Click **Import**. You get a Model holding the named MeshParts.
5. To drive it, add a `VehicleSeat` facing forward and connect each `wheel_*` part to `body` with a `HingeConstraint` (Motor actuator). Then anchor nothing and weld the remaining parts to `body`.

## Edit and rebuild

The `.sculta` scripts are the source files. The proportions are set by a few scalars at the top of each one (`wb` is the wheelbase, `wr` the wheel radius, `wy` the track), followed by the side, front and plan silhouettes. Change a number or a `mat(...)` colour, then rebuild:

```bash
cargo build --release -p sculta-cli
cd examples/roblox-cars
../../target/release/sculta eval --strict --critique --scene --out sedan.glb sedan.sculta
```

`--scene` is required, otherwise only the last part is exported.

### Notes on the modelling

- Each body is the intersection of three extruded silhouettes: side, front and plan, the way a blueprint is drawn. The front silhouette gives the cabin its inward-leaning sides.
- Sculta's `mirror(y)` works like Blender's Mirror modifier: it joins the part to its reflection. To get a true reflection, the scripts use `scale(1, -1, 1)` for parts and `rot(-90, 0, 0)` for the left wheels.
- `rot()` turns around the world origin. To tilt a seat back around its own centre, use the `tilt(m, angle, x, z)` helper.
