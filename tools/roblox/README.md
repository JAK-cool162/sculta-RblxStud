# Roblox tools

Python scripts that turn any `.glb` into something Roblox Studio can use: native Parts, a block (voxel) build, or MeshParts with no z-fighting. Each script reads a `.glb` and writes an `.rbxmx` model file. They need Python 3 and `numpy`.

![The same sedan through each converter](../../examples/roblox-cars/converters.png)

| Script | What it makes | Use it for |
|---|---|---|
| `t2p.py` | The whole model rebuilt from rotated **Parts and WedgeParts** | Everything as editable native parts, no meshes |
| `blockify.py` | The model rebuilt from **loose blocks**: cylinders become stepped stacks | A voxel or brick look |
| `secp.py` | **Native Parts where Roblox has the shape** (Block, Ball, Cylinder, Wedge); the rest as a MeshPart `.glb` | The fewest parts that still look right |
| `rig.py` | The same `.rbxmx` with welds, wheel and door joints, either **drivable** (hinges, VehicleSeat, drive script, door prompts) or **animatable** (Motor6Ds, AnimationController, door animations) | Making a car work in a game |
| `texture.py` | The same `.glb` with image textures chosen from its material names, plus normal maps, smooth shading and glossy paint | Better-looking MeshParts, and films with [`sculta-film`](../../crates/sculta-film/README.md) |
| `dezfight.py` | The same `.glb`, with every part except `body` pulled inward 1.5 mm | MeshPart imports with no faces shared between parts |
| `check_zfight.py` | A report of coplanar overlapping faces between parts, for a `.glb` or `.rbxmx` | Checking any of the above |
| `preview.py` | A `.glb` rebuilt from an `.rbxmx` (plus its meshes) | Viewing or rendering what Studio will build |

## T2P: triangles to parts

```bash
python3 t2p.py car.glb car.t2p.rbxmx            # smart: fewest parts
python3 t2p.py car.glb car.t2p.rbxmx --raw      # classic: every triangle as wedges
```

- **Flat faces are merged first.** All triangles on the same flat face become one outline.
- **Fewest parts per face.** A rectangular face, such as a window pillar or a door panel, is one rotated Part. Any other outline is sliced into strips along whichever of its own edge directions needs the fewest parts. Each strip is a rotated rectangle plus at most two right-angle wedges; a triangle with a right angle needs one wedge, any other triangle needs two.
- **Thin plates.** Each piece is `--thickness` studs thick (default 0.02), with its outer face on the original surface.

On the example sedan, the smart mode needs 12,086 parts and `--raw` needs 14,709.

## Blockify: loose blocks

```bash
python3 blockify.py car.glb car.blocks.rbxmx --voxel 0.25
```

- **Voxel grid.** Every mesh part is filled on one shared grid of `--voxel` stud cubes. A cell counts if its centre is inside the part, or if the part's surface passes through it, so thin glass and trim still show.
- **One owner per cell.** Each cell belongs to exactly one part. Where two parts meet, the smaller one wins, so lamps show over the body.
- **Merged blocks.** Same-coloured cells are merged into as few boxes as possible. Use `--no-merge` to keep one Part per cell.

## SecP: real shapes to Parts, the rest to mesh

```bash
python3 secp.py car.glb car.secp.rbxmx                       # writes car.secp_meshes.glb too
python3 secp.py car.glb car.allparts.rbxmx --max-panels 5000  # panel the body as well
```

Every mesh part is split into its separate closed pieces. SecP tests each piece in this order:

| The piece is | It becomes |
|---|---|
| a box, at any rotation | Part, Block |
| a sphere | Part, Ball |
| a cylinder, along any axis (also with fanned caps) | Part, Cylinder |
| a straight prism: a flat shape pushed straight, such as a wedge or any polygon slab | its cap sliced like a T2P face; every piece runs the full height, so it stays solid |
| flat-faced, with at most `--max-panels` panels (default 100) | thin rotated panels, as in T2P |
| a faceted curve (faces pointing in many directions, such as a tyre, a torus or round holes), or over the limit | kept as mesh in `<out>_meshes.glb` |

With `--max-panels 5000`, the car bodies become panels too, with pillars as single rotated Parts. Only the wheels and steering wheels stay mesh.

## Texture: images for every material

```bash
python3 texture.py car.glb car.textured.glb     # --size 512 for finer images
python3 texture.py car.glb --list               # what each material would get
```

- **Chosen by name.** `rubber` gets tyre tread, `upholstery` woven fabric with stitched channels, `carpet` pile, `dash` and `steering` grained plastic, `carbon` a twill weave, `rim` and `chrome` brushed metal, `paint` a fine flake under a clear coat. There are also `wood`, `brick`, `concrete`, `stone` and `grass` for other models.
- **Real size.** Images repeat every few centimetres of real surface, whichever way it faces. On parts named `wheel...` the tread runs around the tyre a whole number of times, so there is no seam.
- **Tinted.** Each image already contains the material's colour, so programs that ignore a separate colour still show it right.
- **Nothing else changes.** Names, pivots and shapes stay the same, and so does the zero z-fighting. Glass, lamps and materials that already have a texture are left alone.

The images are inside the `.glb`. The files pass Khronos' glTF validator with no errors. Only MeshParts can carry them: the native Parts from T2P, SecP and Blockify use Roblox's own materials instead. Clear coat is a glTF extension that Roblox does not read, so paint is glossier in films than in the game.

## Rig: welds, wheels, driving and animation

```bash
python3 rig.py car.blocks.rbxmx car.drive.rbxmx                                   # drivable
python3 rig.py car.secp.rbxmx car.drive.rbxmx --meshes car.secp_meshes.glb        # drivable, wheels are meshes
python3 rig.py car.secp.rbxmx car.anim.rbxmx --mode animate --meshes car.secp_meshes.glb
```

`rig.py` works on any `.rbxmx` from these tools. It finds the wheels by name (`wheel_FL`, `wheel_FR`, `wheel_RL`, `wheel_RR`) and works out which way is forward from where they sit, so a rotated car is fine. If the wheels are MeshParts in a separate `.glb`, pass it with `--meshes` so their size and position are known.

Both modes add these to the car Model:

| Part | What it is |
|---|---|
| `Hull` | Invisible root and PrimaryPart. In drive mode it is the collision box, running from axle height up to the seat cushion, so players can get in and out through the cabin above it. |
| `Rig/BodyRoot` | Every body part is welded to it. |
| `Rig/Wheel_*` | An invisible round collider per wheel, with high friction. The wheel's own parts are welded to it. |
| `Rig/Knuckle_FL/FR` | Front steering knuckles. |

**Drive mode** (default):

- **Joints:** every part is unanchored and joined with WeldConstraints. Each wheel turns on a HingeConstraint motor (`Rig/Axle_*`), the front knuckles steer on servo hinges (`Rig/Steer_*`), and NoCollisionConstraints keep the wheels from fighting the hull.
- **Seat and script:** a `DriverSeat` (VehicleSeat, front left of the seats) and the `CarDrive` script ([`CarDrive.server.lua`](CarDrive.server.lua)) make it drivable. The script reads WASD, the arrow keys or a gamepad from the seat.
- **Getting in:** the seat has a **Drive** prompt, so players can get in from outside the car.
- **Smooth driving:** the driver's computer simulates the car, so it responds without lag.
- **Meshes added later:** parts that aren't welded when the game starts are welded by the script, so MeshParts from Import 3D only need to be dropped into the Model.
- **Tuning:** the `Config` folder holds values you can change in the Explorer, even while playing.

| Config value | Default | Meaning |
|---|---|---|
| `MaxSpeed` | 60 | Studs per second at full throttle (about 60 km/h) |
| `Torque` | 20000 | Motor torque on driven wheels |
| `BrakeTorque` | 8000 | Parked brake; 15% of it brakes the engine when you let go of the throttle |
| `SteerAngle` | 30 | Degrees at full lock |
| `DriveWheels` | `Rear` | `Rear`, `Front` or `All` |
| `Direction`, `SteerDirection` | 1 | Set to −1 if the car drives or steers the wrong way |

**Animate mode** (`--mode animate`):

- **Joints:** Motor6D joints instead of hinges: `Body` (Hull → BodyRoot), `Steer_FL/FR` (Hull → knuckle) and `Spin_FL/FR/RL/RR` (to each wheel).
- **Animation Editor:** an AnimationController with an Animator, and an anchored Hull, so the car opens in the Animation Editor. You can animate the body bouncing or rolling, the wheels spinning and the steering, then play it with `AnimationController.Animator:LoadAnimation(...)`.
- **Mesh wheels:** if the wheels are MeshParts, drop them into the Model, select the Model, and run [`WeldLoose.lua`](WeldLoose.lua) in the Command Bar. That welds them in edit mode so they follow the joints.

**Doors.** Parts named `door_FL`, `door_FR`, `door_RL` or `door_RR` (or starting with those, such as `door_FL_glass`) each make one door.

- **Hinge:** `rig.py` puts the hinge on the door's front edge. With `--doors swing` (the default) it is on the outer side, on a vertical axis, so the back of the door swings out. With `--doors scissor` it sits low at the front on a sideways axis, so the door swings up. The turning direction is worked out so a positive angle always opens.
- **Parts:** each door's parts are welded to an invisible `Rig/DoorRoot_*`.
- **Drive mode:** a servo hinge (`Rig/Door_*`) and an **Open door / Close door** prompt on key F. `Config/DoorOpenAngle` sets the angle: 65° for swing doors, 75° for scissor doors.
- **Animate mode:**
  - a Motor6D (`Door_*`)
  - an `Animations` folder with the `DoorsOpen` and `DoorsClose` KeyframeSequences, plus `DoorsOpenAnimation` and `DoorsCloseAnimation` (Animation objects for the published ids)
  - the [`CarDoors`](CarDoors.server.lua) script: a prompt (E) that opens and closes every door. It plays the published animations, and in a Studio play test it plays the KeyframeSequences directly.

`rig.py` checks every rig it writes:

- every reference points at an instance in the file
- each hinge's two attachments sit at the same point with the same axis
- each Motor6D's `C0` and `C1` meet
- every Pose in an animation names a part that a Motor6D joins to the part of the Pose above it

## Importing into Roblox Studio

1. **Parts:** right-click a folder in the Explorer, choose **Insert from File…**, and pick the `.rbxmx`. The parts arrive anchored, grouped into one Model per original part. Wheel Models have their pivot on the hub.
2. **Meshes** (SecP only): open **Import 3D**, pick the matching `_meshes.glb`, and tick **Insert Using Scene Position**. Those pieces then land exactly on the native parts, because both use the same coordinates (1 stud = 0.28 m; change it with `--stud-m`).
3. **Anchoring:** converted parts are anchored by default. Pass `--unanchored` if you will weld them into a drivable vehicle.

## No z-fighting

Every `.rbxmx` the scripts write has zero coplanar overlapping faces facing the same way. Each script checks its own output before writing it, and `check_zfight.py` checks any file you give it:

```bash
python3 check_zfight.py car.t2p.rbxmx
python3 check_zfight.py car.secp.rbxmx --meshes car.secp_meshes.glb
python3 check_zfight.py --strict car.glb        # MeshPart models: no shared faces at all
```

It reports two numbers:

- **Visible overlaps.** Two faces in the same plane that face the same way and overlap: they flicker. This must be 0, and is for every output.
- **Touching faces.** Faces pressed back to back, such as two bricks side by side or a lamp in its recess. Neither is ever drawn over the other, so they can't flicker. Building from Parts always has these. `--strict` fails on them too; the DeZfight'd `.glb` files pass it.

How the panel builders avoid overlaps:

- **Bisector trim.** At every convex edge, both plates stop where their inner corners meet on the bisector of the two faces. This works at any angle, and leaves a hairline notch about one plate thickness wide.
- **Narrow bevels.** Next to a bevel narrower than a few plate thicknesses, a plate also clears the faces beyond the bevel.
- **Thin walls.** Plates are under half as deep as the wall behind them. A wall too thin for two plates gets one, since a Part renders from both sides.
- **No dropped faces.** If a face can't be trimmed even at Roblox's 0.001-stud minimum, it is built untrimmed rather than left as a hole.
- **Slivers.** Boolean slivers under 0.002 stud wide are skipped.
- **Final guard.** A last pass removes microscopic overlapping pieces (under 0.02 stud wide, or 0.1 for pieces already at minimum thickness) and exact duplicates. Anything larger stops the script with an error instead of being hidden.

## Checked

- **Tests:** `python3 -m unittest discover -s tools/roblox` covers:
  - wedge geometry on 200 random triangles
  - panel overlap at right, slanted and sharp edges
  - face coverage
  - Blockify volume and overlaps
  - primitive detection (rotated boxes, cylinders, balls, prisms; cones and hollow tubes rejected)
  - `.glb` and `.rbxmx` round trips
  - DeZfight
  - textures: same geometry, true scale, seamless tyres and tiles, unchanged average colour
- **File format:** every `.rbxmx` has been parsed with Rojo's `rbx_xml` library with unknown properties set to fail. Each property maps to the real Roblox one: `Size`, `CFrame`, `Color`, `Material`, `Shape`, `Transparency`, `Anchored`, `WorldPivotData`.
- **WedgePart orientation** matches the standard Roblox triangle-drawing method.
- **Rigs:** checked by `rig.py` on every write. Tests cover drive and animate rigs, a rotated car, swing and scissor doors opening the right way, door animations, a tampered joint, a tampered animation, and missing wheels. All three Luau scripts parse under StyLua's Luau grammar.
- **Not yet checked:** the files haven't been opened in Roblox Studio yet, and the driving hasn't been tried in Roblox physics. The motor and steering signs follow Roblox's right-hand rule for hinges. If a car drives or steers the wrong way, set `Direction` or `SteerDirection` to −1. Speeds and torques are reasonable starting points; tune them in `Config`.
