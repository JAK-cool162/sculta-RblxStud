# Sculta → Roblox

Model in Sculta-Pipe (watertight, checked), export for Roblox, and load it with a typed
[LuaX](https://github.com/jak-cool162/rattle-luax) loader instead of hand-written Luau.

```
script.sculta ──sculta-roblox──▶ Model.luau   (data: vertices, normals, triangles, colours)
                              └▶ model.obj    (for Studio's 3D Importer)
Model.luau + loader.lx (compiled by luax) ──▶ MeshParts in a Model
```

## Use

```sh
cargo build --release -p sculta-roblox
target/release/sculta-roblox script.sculta --luau Model.luau --obj model.obj --ground
```

| Option | Meaning |
|---|---|
| `--luau FILE` | Luau data module (1-based indices, studs, Y-up) |
| `--obj FILE` | OBJ with normals, one object per part/material |
| `--ground` | Shift the model so its lowest point is Y = 0 |
| `--studs-per-metre N` | Default `1/0.28` (1 stud = 0.28 m). Use `1` to make 1 Sculta unit = 1 stud |
| `--smooth DEG` | Faces within this angle share smooth normals (default 30); sharper edges stay hard |
| `--max-tris N` | Warn when one mesh exceeds N triangles (default 20000) |

Conversion: Sculta is Z-up, Roblox is Y-up. `(x, y, z) → (x, z, −y)` keeps both right-handed, so
triangle winding is preserved (a test checks the signed volume). A part with several materials
becomes one mesh per material, named `part.material`.

## Native Parts for simple shapes

By default `sculta-roblox` recognises parts that are **exactly** a box or a cylinder (12 or more sides, regular), in
any orientation, and exports them as real Roblox `Part`s (`Block`, `Cylinder`) with `Size`, `CFrame`,
colour, transparency and a Roblox `Material`. Everything else (spheres, bevelled, cut, scaled, torus, cone, lofts) stays a mesh. Pass `--balls` if you do want exact spheres as `Ball` Parts.
Native Parts are easier to edit in Studio, cost nothing to upload, and collide cheaply. Axis-aligned boxes get an
identity rotation. Roblox cylinders run along local X, so an upright cylinder has a 90 degree `CFrame`.

Materials are picked from the Sculta material: emissive becomes `Neon`; glass or transparent becomes `Glass`; name
hints give `WoodPlanks`, `Concrete`, `Brick`, `Fabric`, `Slate` (roof), `Marble` (tile, porcelain); otherwise `metallic`
becomes `Metal` and the rest `SmoothPlastic`.

Outputs when primitives are on (the default): `--rbxmx` holds only the Parts, `--obj` holds only the meshes, and
`--luau` holds both (`parts` for meshes, `primitives` for Parts). Pass `--no-primitives` to get everything as meshes.

## Ways into Roblox

0. **Parts file (no scripts):** drag the `.rbxmx` from `--rbxmx` into Studio, and import the `.obj` for the meshes.
   Both use the same origin (and `--ground`), so they line up. Untested in Studio; the XML was written from memory.

1. **Upload path (most reliable for the meshes):** import `model.obj` with Studio's 3D Importer. Nothing here depends on
   Roblox's runtime mesh API. Keep each mesh under Roblox's current triangle limit; decimate in Sculta
   (`| decimate(0.5)`) if `sculta-roblox` warns.
2. **Script path:** compile the loader and build the model from `Model.luau` at run time with `EditableMesh`:
   ```sh
   luax build lib/roblox.lx roblox/loader.lx --lib -o SculptLoader.luau   # from the rattle-LuaX repo
   ```
   ```lua
   local Loader = require(script.SculptLoader)
   Loader.build_model(require(script.Model), workspace)
   ```

## What is tested, and what is not

Tested (`cargo test -p sculta-roblox`, `roblox/tests/run.sh`):
- axis mapping, stud scale, outward winding, hard vs smooth normals, material splitting, grounding, empty scenes;
- primitive detection (box, rotated box, cylinder along each axis; bevelled/cut/cone/torus stay meshes), material
  mapping, the `.rbxmx` being well-formed XML, and each Part's volume matching Sculta's (checked on the examples);
- the loader compiled by LuaX runs on Lua 5.4 against a **fake** Roblox host and creates exactly the vertices and
  triangles in the data, with the right colour and material per mesh, and the Luau and OBJ outputs agree.

**Not tested:** anything in real Roblox. `loader.lx` uses `AssetService:CreateEditableMesh`, `AddVertex`, `AddTriangle`
and `CreateMeshPartAsync(Content.fromObject(..))`, written from memory. EditableMesh may need to be enabled for
the place, and may be restricted outside Studio or in published experiences. Check the current Roblox docs.
Normals from the data are not applied to EditableMeshes yet (the OBJ route carries them).
Colours map `metallic > 0.5` to `Metal`, anything else to `SmoothPlastic`; roughness is ignored.

## Example: small buggy

`roblox/examples/buggy.sculta` is a 3.4 m two-seat buggy: bevelled body with wheel arches, glass cabin, roof, seats,
dash, steering wheel, bumpers, emissive lights, and four wheels (instanced tyre + hub). 14 native Parts + 17 meshes (4,556 triangles)
in total (largest mesh well under the budget), 12.9 × 5.4 × 6.4 studs, wheels on the ground with `--ground`.

```sh
target/release/sculta-roblox roblox/examples/buggy.sculta --luau Buggy.luau --obj buggy.obj --ground
```

Ready-made outputs are in `roblox/examples/out/` (`buggy.obj`, `buggy_parts.rbxmx`, `Buggy.luau`, preview PNGs). The Sculta checks pass
(watertight, no non-manifold edges); the lint's `PART_INTERSECTION` warnings are deliberate overlaps between the
body, glass, pillars and wheels. `roblox/tests/run.sh` loads it through the LuaX loader against the fake host.
Its look in Roblox (lighting, `Metal` material, translucent glass) has not been checked.

## Example: furnished cottage

`roblox/examples/house.sculta`: an 8 × 6 m single-storey cottage (about 32 × 17 × 26 studs with the roof) with a hollow
shell, wall openings cut for the door and six windows, an open front door, gable roof and chimney, and three furnished rooms:

- living room and kitchen: sofa, rug, coffee table, bookshelf, counter with sink, fridge, dining table and four chairs;
- bedroom: bed with pillows and blanket, wardrobe, nightstand and lamp;
- bathroom: tub, toilet, vanity with basin and mirror, tiled floor.

56 native Parts (floor, slab, step, tables, chairs, counters, bulbs, ...) plus 19 meshes (walls, partitions, roof, sofa,
bed, tub, ...), 1,368 triangles in total. The roof and chimney are separate, so in Studio you can delete the `roof`
mesh for a cutaway view. `house_cutaway.sculta` is the same script with them removed. Outputs and previews are in
`roblox/examples/out/` (`house.obj`, `house_parts.rbxmx`, `House.luau`, `house_exterior.png`, `house_cutaway.png`, `house_plan.png`).
All parts are watertight in Sculta; the loader test runs it against the fake host. Not checked in real Roblox.
Interior walls share the exterior colour, and there is no ceiling other than the roof underside.

## Studio plugin

`roblox/plugin/` holds **Sculpt Tools**, a Studio plugin (Decylinder, Cut, DeZfight, NotClip, Cam Showcase, Tree). See
[`roblox/plugin/README.md`](plugin/README.md). Parts named `cam_1`, `cam_2`, ... in a Sculta script become camera
waypoints for its Cam Showcase tool instead of geometry.

## Cars

`roblox/cars/` has three cars, written by `gen.py` (helpers for beams, tilted slabs and wheels, so the numbers live in one place):

| File | Style | Exports as |
|---|---|---|
| `sedan.sculta` | red, boxy Roblox sedan | 63 pieces: 62 native Parts (body panels, rotated pillars and glass, bumpers, lights, cylinder wheels with spokes) and one MeshPart for the body shell with its square wheel arches cut out |
| `classic.sculta` | light-blue saloon with chrome trim, mirrors, plate | 54 Parts and 7 meshes (bevelled panels stay meshes) |
| `supercar.sculta` | yellow supercar (rounded cross-sections, raked dark glass, black bumper) | a smooth lofted body mesh, a glass canopy mesh and a bumper mesh, plus 71 Parts: wing on posts, splitter, diffuser, rockers, lights, 10-spoke wheels |

Each has a preview PNG (`cars/*.png`) and exports in `cars/out/` (`.luau` data, `.obj` meshes, `_parts.rbxmx` Parts). The loader test
(`tests/run.sh`) runs all of them, and `cars/check.py` flags floating parts and anything below the ground; look at every car from front, side, top and iso (`--view quad`) after changing `gen.py`. Cars face +x, wheels sit on z = 0, and 1 stud = 0.28 m, so the sedan is about 15 studs long.
Not driven or tested in Studio: there are no constraints or seats, only the look.
