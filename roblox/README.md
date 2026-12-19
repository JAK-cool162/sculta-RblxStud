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

## Two ways into Roblox

1. **Upload path (most reliable):** import `model.obj` with Studio's 3D Importer. Nothing here depends on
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
- the loader compiled by LuaX runs on Lua 5.4 against a **fake** Roblox host and creates exactly the vertices and
  triangles in the data, with the right colour and material per mesh, and the Luau and OBJ outputs agree.

**Not tested:** anything in real Roblox. `loader.lx` uses `AssetService:CreateEditableMesh`, `AddVertex`, `AddTriangle`
and `CreateMeshPartAsync(Content.fromObject(..))`, written from memory. EditableMesh may need to be enabled for
the place, and may be restricted outside Studio or in published experiences. Check the current Roblox docs.
Normals from the data are not applied to EditableMeshes yet (the OBJ route carries them).
Colours map `metallic > 0.5` to `Metal`, anything else to `SmoothPlastic`; roughness is ignored.

## Example: small buggy

`roblox/examples/buggy.sculta` is a 3.4 m two-seat buggy: bevelled body with wheel arches, glass cabin, roof, seats,
dash, steering wheel, bumpers, emissive lights, and four wheels (instanced tyre + hub). 31 meshes, 5,716 triangles
in total (largest mesh well under the budget), 12.9 × 5.4 × 6.4 studs, wheels on the ground with `--ground`.

```sh
target/release/sculta-roblox roblox/examples/buggy.sculta --luau Buggy.luau --obj buggy.obj --ground
```

Ready-made outputs are in `roblox/examples/out/` (`buggy.obj`, `Buggy.luau`, preview PNGs). The Sculta checks pass
(watertight, no non-manifold edges); the lint's `PART_INTERSECTION` warnings are deliberate overlaps between the
body, glass, pillars and wheels. `roblox/tests/run.sh` loads it through the LuaX loader against the fake host.
Its look in Roblox (lighting, `Metal` material, translucent glass) has not been checked.
