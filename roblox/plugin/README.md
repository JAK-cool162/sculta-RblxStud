# Sculpt Tools: a Roblox Studio plugin

Six tools in one dock widget. The logic is written in [LuaX](https://github.com/jak-cool162/rattle-luax) and tested on
plain Lua; every Roblox call lives in one small file, `src/host.luau`.

| Tool | What it does |
|---|---|
| **Decylinder** | Replaces a Cylinder Part with flat, sharp-edged Block parts (low-poly look), or makes a new faceted cylinder. Sides 4 or more, wall thickness or solid. Blocks meet in exact mitres. |
| **Cut** | Mark parts as cutters (red, see-through), drag them over other parts, press Cut. Everything a cutter touches gets the hole. |
| **DeZfight** | Finds faces in the same plane, facing the same way, that overlap (the flicker), and moves one by 0.02 studs. You choose who moves: the smaller part up, the larger part down, or the later part up. |
| **NotClip** | Finds parts that go through each other. Fix pushes the smaller part out the shortest way (or deletes it). **Guard** puts a dragged part back if it would clip. |
| **Cam Showcase** | Walk-through along waypoints at constant speed with a smooth, look-ahead camera; orbit a model; fly around its outside. Waypoints come from the camera (Add waypoint), or from parts named `cam_1`, `cam_2`, ... (Sculta scripts can make these, see below). Stop restores your camera. |
| **Tree** | Grows an oak, pine, birch or acacia from a seed: Cylinder branches under stepped, stacked Block canopies (domes, pine tiers, flat acacia umbrellas; no spheres). Same seed, same tree. |

![oak, pine, birch and acacia from one seed each](tree_preview.png)

*Oak, pine, birch and acacia, as the Tree tool grows them (rendered with Sculta; in Studio they are Parts).*

## Install

Save `SculptTools.luau` into Studio's Plugins folder (Plugins tab, Plugins Folder), restart Studio, and click the
**Sculpt** button in the Plugins tab. Every action sets an undo waypoint, so Ctrl+Z reverts it.

To rebuild it from the sources: `LUAX_DIR=/path/to/rattle-LuaX roblox/plugin/build.sh`.

## How each tool works

- **Decylinder.** A ring of `n` blocks, each as long as the polygon's outer side, so neighbours meet in an exact mitre
  (the overlap hides inside the wall). The corners touch the circle a real Cylinder of that radius covers. With the
  wall as thick as the apothem it is a solid prism. 4 sides is the minimum: a triangle would need mitred ends.
  Tested by sampling thousands of points: the union of blocks equals the polygon prism for 4 to 24 sides, hollow and solid.
- **Cut.** Uses `GeometryService:SubtractAsync` (falls back to `BasePart:SubtractAsync`). The result is a solid union
  (`UnionOperation`), not a MeshPart: Studio gives no script a way to turn it into a mesh.
- **DeZfight.** Compares every face pair of nearby boxes (works at any rotation): same normal, planes within the
  tolerance, overlapping area above zero (convex polygon clipping). Back-to-back faces and edge-to-edge parts are fine.
  Raising moves one face by resizing the part, so its other faces stay put. Three parts in one plane are
  fixed over two passes into three different heights.
- **NotClip.** Separating-axis test on oriented boxes (cylinders, meshes and unions use their bounding box). Touching is
  allowed up to the "overlap allowed" setting. Fix moves the smaller part along the shortest way out, repeating until
  nothing clips, then optionally deletes what is left. "Anchored parts never move" and "ignore overlaps inside one
  Model" are toggles.
- **Cam Showcase.** A Catmull-Rom spline through the waypoints, walked at constant speed with eased start and end;
  the camera looks at the point a few studs ahead, so it turns into corners early. Orbit and fly-around frame the
  selection (or the whole place).
- **Tree.** Branches are chains of short segments that wobble, reach for the light and sag under gravity (thin outer
  branches more). Children sprout from the crown zone: oaks and birches turn each new branch 137.5 degrees from the last
  so the crown fills evenly. Leaf anchors at the branch tips are merged into clumps, and each clump becomes a stepped
  dome of three upright slabs (acacia: two wide slabs; pine: a stack of 10 tiers, each turned a little from the last). Length follows a crown profile (round, cone, column),
  thickness follows the pipe model (a child is about 60% as thick as its parent, every branch tapers). It is
  stylised, not photoreal.

## Camera paths from Sculta

In a Sculta-Pipe script, parts named `cam_1`, `cam_2`, ... are camera waypoints, not geometry. `sculta-roblox` writes
them to the Luau data (`camera`) and into the `.rbxmx` as small see-through parts; press **Load waypoints from parts named cam_N**
in Studio, then **Walk through**. `roblox/examples/house.sculta` has a route through the front door, past the dining table
and into the bedroom.

## Tests

```sh
LUAX_DIR=/path/to/rattle-LuaX roblox/plugin/tests/run.sh          # the pure logic: geometry, each tool, 6 programs
LUAX_DIR=/path/to/rattle-LuaX roblox/plugin/tests/run_plugin.sh   # the whole plugin against a fake Studio
```

The second one clicks every button in the real compiled plugin against a fake of the Studio API and checks the
result: cylinders converted, cut results swapped in, coplanar faces separated, clipping parts pushed out, the guard
reverting a drag, the camera walk ending at the last waypoint and Stop restoring the camera, trees planted on the
selected part.

## Not tested

**Nothing here has run in real Roblox Studio.** `src/host.luau` is written from memory of the Studio API and only
exercised against the fake. The calls most likely to need a fix: `GeometryService:SubtractAsync` (its options and return
shape), `CreateDockWidgetPluginGui` and the UI properties, `ChangeHistoryService:SetWaypoint`, `OverlapParams`, setting
`workspace.CurrentCamera.CFrame` in edit mode, and the Studio Plugins-folder loading of a single `.luau` file.
If something fails, the Output window shows the error; fix it in `host.luau` (all Roblox calls are in that file).

Other limits: NotClip and DeZfight check up to 1,500 parts at a time when nothing is selected; DeZfight only handles
Block parts; a tree of 30 studs is about 160 branch parts and 200 leaf parts; Decylinder needs 4 or more sides.
