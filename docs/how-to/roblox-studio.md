# Build Roblox Studio assets headlessly (`sculta-roblox`)

`sculta-roblox` is an opt-in crate (excluded from `default-members`, so core `sculta`, `sculta-mcp` and
`sculta.wasm` are unchanged). It turns a `Sculta-Pipe` script, or an existing `.glb`/`.obj`/`.stl`, into
files Roblox Studio can use, and tells the agent what will break before it ever opens Studio.

```bash
cargo build --release -p sculta-roblox
sculta-roblox build tower.sculta --out-dir out --format all
```

## What it does

| Step | Detail |
|---|---|
| Units | Script coordinates are **studs** (1 stud = 0.28 m). `--unit m\|cm\|mm\|in\|ft\|scene` converts physical units. `.glb` input defaults to metres. |
| Axes | Sculta is Z-up, Roblox is Y-up: `(x, y, z) → (x, z, -y)`. Roblox's front (−Z) is Sculta `+Y`. |
| Grounding | The assembly is shifted so its lowest point sits on `y = 0` (`--no-ground` to keep heights). |
| One MeshPart per material | A part with several `mat(...)` colours is split, named `<part>_<material>`. |
| Exact boxes → `Part` | 8-vertex boxes become `Block` parts: cheaper, perfect collision, no mesh file. |
| Budget audit | Triangles per MeshPart (default 20 000), extent per side (2048 studs), tiny/thin parts, UV range, zero-area triangles. `--fit` decimates over-budget parts. |
| Collision hint | `Box`, `Hull`, `PreciseConvexDecomposition` or `Default`, from fill ratio and convexity. |
| Materials | `Plastic`, `SmoothPlastic`, `Metal`, `Glass` (+ `Transparency`), `Neon` from the Sculta material. |
| Pivot | Mesh files are always centred on their bounding box; `--pivot bottom\|origin` is emitted as `PivotOffset`. |

## Outputs (`--out-dir`)

- `<part>.obj` / `<part>.glb`: one per MeshPart, Y-up, centred (`.obj` in studs, `.glb` in metres as glTF requires).
- `manifest.json`: sizes, positions, pivots, materials, collision, issues.
- `<name>.luau`: assembly script. Sets `Size`, `Position`, `Color`, `Material`, `PivotOffset` and `CollisionFidelity` on every part. Setting `Size` explicitly means the importer's unit assumption cannot mis-scale a mesh.
- `preview.png`: quad view of the *prepared* geometry with an ≈5.2-stud avatar for scale (`--view`, `--size`, `--no-ref`). For close-ups use a free camera: `--eye X,Y,Z --look X,Y,Z --fov 60` (Roblox studs, Y-up).

## Scenery meshes (`decor_*`)

A part whose name starts with `decor` is scenery: its collision hint is `Box` and the Luau script sets
`CanCollide`, `CanQuery` and `CanTouch` to false. Merge repetitive small detail (windows, lamps, trees,
road markings) per material into one `decor_*` mesh instead of hundreds of parts. A script list is limited
to 512 items, so chunk big groups. See `examples/roblox/gen_city.py` for a worked example.

## Getting meshes into Studio

1. Import the `.obj`/`.glb` files with Studio's 3D Importer into a Folder named `SCULTA_IMPORTS`
   (Workspace or ServerStorage), then run the `.luau` script. It clones each imported MeshPart by name and
   fixes its size, position, colour, material and collision.
2. Small meshes are also embedded in the script and built with `EditableMesh` when no import is found.

> **Verification boundary.** Everything above the importer is tested (unit/axis maths, budgets, GLB/OBJ
> round-trips through Sculta's own importers, CLI, MCP). The Luau script and the importer's behaviour
> (exact triangle/size limits, `EditableMesh` / `CreateMeshPartAsync` availability) were not run against a live Studio
> in this headless environment. Roblox changes these limits, so they are options (`--max-tris`, `--max-extent`)
> rather than constants.

## MCP

```json
{ "mcpServers": { "sculta-roblox": { "command": "sculta-roblox", "args": ["--mcp", "--root", "/work"] } } }
```

Tools: `roblox_build` (build + files + preview image in one call), `roblox_check` (audit only),
`roblox_limits` (conventions). `--root` (or `SCULTA_MCP_ROOT`) confines every path the server reads or writes.

## Agent loop

1. `roblox_limits` once. 2. `roblox_build` with `code`, `out_dir`, `view: "quad"`. 3. Read the report
(`ERROR` lines fail the build with exit code 3 on the CLI) and the preview, fix the script, repeat.
