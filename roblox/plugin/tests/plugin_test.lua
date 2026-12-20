-- Drives the real plugin (compiled LuaX + host.luau) against the fake Studio: click buttons, check the result.
local F = FakeStudio
local function approx(a, b, e) return math.abs(a - b) <= (e or 1e-4) end
local function count(t) return #t end
local function clear()
  for _, d in ipairs(workspace:GetDescendants()) do d._p.destroyed = true end
  workspace._kids = {}
  F.setSelection({})
end

-- the toolbar button toggles the widget
assert(#F.toolbars == 1 and #F.toolbars[1].buttons == 1)
F.toolbars[1].buttons[1].Click:Fire()
assert(F.widgets[1].Enabled == false)
F.toolbars[1].buttons[1].Click:Fire()
assert(F.widgets[1].Enabled == true)

-- ===== Decylinder: convert a selected Cylinder part
local cyl = F.newPart("Silo", 10, 5, 0, 8, 6, 6, "Cylinder")
cyl.Color = Color3.new(0.2, 0.4, 0.6); cyl.Material = Enum.Material.Metal
F.setSelection({ cyl })
F.setNumber("Sides (4 or more)", 8)
F.click("Decylinder selected")
assert(cyl._p.destroyed, "original cylinder should be gone")
local blocks = F.partsNamed("Silo_faceted_")
assert(#blocks == 8, "expected 8 blocks, got " .. #blocks)
for _, b in ipairs(blocks) do
  assert(b.Shape.Name == "Block" and b.Material.Name == "Metal" and approx(b.Color.B, 0.6))
  assert(approx(b.Size.Y, 8), "block length must equal the cylinder length")
end
assert(F.status():find("Replaced 1 cylinder with 8 blocks"), F.status())
-- selecting a non-cylinder does nothing
clear()
local box = F.newPart("Box", 0, 0, 0, 2, 2, 2)
F.setSelection({ box })
F.click("Decylinder selected")
assert(not box._p.destroyed and F.status():find("Select one or more Cylinder"))
-- a new faceted cylinder standing on the selected part
F.setNumber("Sides (4 or more)", 12)
F.setNumber("New: radius", 5)
F.setNumber("New: height", 10)
F.click("Make faceted cylinder")
local fc = F.partsNamed("FacetedCylinder_")
assert(#fc == 12, "got " .. #fc)
local top = 1 + 5   -- box top at y=1, cylinder centre 5 above it
for _, b in ipairs(fc) do assert(math.abs(b.CFrame.c[2] - (1 + 5)) < 1e-6 and approx(b.Size.Y, 10)) end

-- ===== Cut
clear()
local slab = F.newPart("Wall", 0, 0, 0, 10, 2, 10)
local hole = F.newPart("Hole", 0, 0, 0, 2, 4, 2)
local far = F.newPart("Far", 50, 0, 0, 2, 2, 2)
F.setSelection({ hole })
F.click("Mark selected as cutter")
assert(hole:GetAttribute("SculptCutter") == true and hole.Transparency == 0.6)
F.click("Cut")
assert(slab._p.destroyed, "target is replaced by the cut result")
local cutResult
for _, d in ipairs(workspace:GetDescendants()) do if d.IsUnion then cutResult = d end end
assert(cutResult and cutResult.Name == "Wall" and cutResult.CutCount == 1)
assert(hole._p.destroyed, "cutters are removed unless Keep is on")
assert(not far._p.destroyed)
assert(#F.geometry.subtractCalls == 1)
assert(F.status():find("Cut 1 part"), F.status())
-- keep cutters
local wall2 = F.newPart("Wall2", 0, 20, 0, 10, 2, 10)
local hole2 = F.newPart("Hole2", 0, 20, 0, 2, 4, 2)
F.setSelection({ hole2 }); F.click("Mark selected as cutter")
F.click("Keep cutters after cutting")
F.click("Cut")
assert(not hole2._p.destroyed, "keep toggle must keep cutters")
F.click("Keep cutters after cutting")
-- a cutter that touches nothing
clear()
local lone = F.newPart("Lone", 100, 0, 0, 2, 2, 2)
F.setSelection({ lone }); F.click("Mark selected as cutter"); F.click("Cut")
assert(F.status():find("do not touch"), F.status())

-- ===== DeZfight
clear()
local floor = F.newPart("Floor", 0, 1, 0, 10, 2, 10)
local plate = F.newPart("Plate", 0, 1.5, 0, 4, 1, 4)
F.setSelection({})
F.click("Scan Z-fighting")
assert(F.status():find("1 pair is fighting"), F.status())
assert(#F.selection() == 2)
F.setSelection({})
F.click("Fix Z-fighting")
assert(approx(plate.Size.Y, 1.02) and approx(plate.CFrame.c[2] - plate.Size.Y / 2, 1.0), "plate rose, bottom stays")
assert(approx(floor.Size.Y, 2))
F.click("Scan Z-fighting")
assert(F.status():find("0 pairs are fighting"), F.status())

-- ===== NotClip
clear()
local a = F.newPart("A", 0, 0, 0, 4, 4, 4)
local b = F.newPart("B", 2.5, 0, 0, 2, 2, 2)
F.click("Scan clipping")
assert(F.status():find("1 pair clip"), F.status())
assert(#F.selection() == 2)
F.setSelection({})
F.click("Fix clipping")
local function clips(p, q)
  local out = workspace:GetPartsInPart(p)
  for _, x in ipairs(out) do if x == q then return true end end
  return false
end
assert(not clips(a, b), "B must be pushed out of A")
assert(a.CFrame.c[1] == 0 and b.CFrame.c[1] > 2.5, "the smaller part moves")
-- guard: a moved part that would clip is put back
F.setSelection({ b })
local before = b.CFrame.c[1]
F.click("Guard selected parts")
assert(F.status():find("Guarding 1 part"), F.status())
b.CFrame = CFrame.new(0.5, 0, 0)               -- drag it into A
F.step(0.016)
assert(approx(b.CFrame.c[1], before), "guard puts the part back")
b.CFrame = CFrame.new(20, 0, 0)                -- a free move is accepted
F.step(0.016)
assert(approx(b.CFrame.c[1], 20))
F.click("Guard selected parts")
assert(F.status():find("guard off"), F.status())
b.CFrame = CFrame.new(0.5, 0, 0); F.step(0.016)
assert(approx(b.CFrame.c[1], 0.5), "guard is off")
-- delete policy
clear()
local big = F.newPart("Big", 0, 0, 0, 4, 4, 4)
local small = F.newPart("Small", 1, 0, 0, 1, 1, 1)
local fieldClicks = F.find("TextButton", function(d) return d.Text:find("When parts clip", 1, true) end)
fieldClicks.Activated:Fire()                    -- push -> delete
assert(fieldClicks.Text:find("delete"))
F.click("Fix clipping")
assert(small._p.destroyed and not big._p.destroyed)

-- ===== Cam Showcase
clear()
local cam = workspace.CurrentCamera
local startCF = cam.CFrame
local pts = { { 0, 5, 0 }, { 30, 5, 0 }, { 30, 5, 30 } }
for _, p in ipairs(pts) do cam.CFrame = CFrame.new(p[1], p[2], p[3]); F.click("Add waypoint") end
assert(F.status():find("Waypoint 3 added"), F.status())
F.setNumber("Speed (studs/s)", 10)
F.click("Walk through")
local lastX, finished = -1, false
for i = 1, 400 do
  F.step(0.05)
  local c = cam.CFrame.c
  assert(approx(c[2], 5, 1e-6), "stays at eye height")
  if F.status():find("finished") then finished = true; break end
end
assert(finished, "walk ends on its own")
assert(approx(cam.CFrame.c[1], 30, 0.5) and approx(cam.CFrame.c[3], 30, 0.5), "ends at the last waypoint")
-- a second walk, stopped halfway, restores the camera
cam.CFrame = startCF
F.click("Walk through")
for i = 1, 20 do F.step(0.05) end
assert(not approx(cam.CFrame.c[1], startCF.c[1], 0.1))
F.click("Stop and restore")
assert(approx(cam.CFrame.c[1], startCF.c[1]) and approx(cam.CFrame.c[3], startCF.c[3]), "camera restored")
F.step(0.05)
assert(approx(cam.CFrame.c[1], startCF.c[1]), "no frame callback after Stop")
-- save then load waypoints round-trips through parts
F.click("Save waypoints as parts")
F.click("Clear waypoints")
F.click("Load waypoints from parts")
assert(F.status():find("Loaded 3 waypoints"), F.status())
-- orbit keeps its distance
clear()
local house = F.newPart("House", 0, 5, 0, 30, 10, 26)
F.setSelection({ house })
F.click("Orbit selection")
local radius
for i = 1, 60 do
  F.step(0.1)
  local c = cam.CFrame.c
  local r = math.sqrt(c[1] ^ 2 + c[3] ^ 2)
  radius = radius or r
  assert(approx(r, radius, 1e-6), "orbit radius is constant")
end
F.click("Stop and restore")
-- fly around stays outside the model
F.click("Fly around selection")
for i = 1, 60 do
  F.step(0.1)
  local c = cam.CFrame.c
  assert(math.abs(c[1]) > 15 or math.abs(c[3]) > 13, "outside the house footprint")
end
F.click("Stop and restore")

-- ===== Tree
clear()
local ground = F.newPart("Ground", 0, -1, 0, 200, 2, 200)
F.setSelection({ ground })
F.setNumber("Height (studs)", 30)
F.setNumber("Seed (0 = random)", 5)
F.click("Plant tree")
local branches, canopy = F.partsNamed("branch_"), F.partsNamed("canopy")
print(("tree: %d branch parts, %d canopy mesh(es)"):format(#branches, #canopy))
assert(#branches > 40, "trunk and branches are native Parts")
assert(#canopy == 1 and canopy[1]:IsA("MeshPart"), "the canopy is a single MeshPart")
assert(canopy[1].meshVerts > 100 and canopy[1].meshTris > 200, "canopy mesh has real geometry")
assert(canopy[1].Size.X > 10 and canopy[1].Size.Y > 5, "canopy is crown sized")
assert(canopy[1].CFrame.c[2] > 10 and canopy[1].CFrame.c[2] < 40, "canopy sits up in the air")
assert(F.status():find("Planted a oak"), F.status())
local maxY = -1e9
for _, p in ipairs(branches) do
  assert(p.Shape.Name == "Cylinder" and p.Material.Name == "Wood" and p.Size.X > 0)
  local c = p.CFrame.c   -- Roblox cylinders run along local X: that axis is the branch direction, a unit vector
  assert(approx(c[4] ^ 2 + c[7] ^ 2 + c[10] ^ 2, 1))
  maxY = math.max(maxY, c[2])
end
for _, d in ipairs(workspace:GetDescendants()) do if d:IsA("BasePart") and d.Shape then assert(d.Shape.Name ~= "Ball", "no sphere parts") end end
assert(branches[1].CFrame.c[2] > 0 and branches[1].CFrame.c[2] < 6, "trunk stands on the selected ground (top at y=0)")
assert(maxY > 12, "tree is tall")
-- the same seed grows the same tree
local nBranches, nTris = #branches, canopy[1].meshTris
clear(); F.setSelection({ F.newPart("Ground", 0, -1, 0, 200, 2, 200) })
F.click("Plant tree")
assert(#F.partsNamed("branch_") == nBranches and F.partsNamed("canopy")[1].meshTris == nTris, "same seed, same tree")
-- when Studio refuses EditableMesh the tool says so and still plants something
clear(); F.setSelection({ F.newPart("Ground", 0, -1, 0, 200, 2, 200) })
FakeStudio.meshFails = true
F.click("Plant tree")
FakeStudio.meshFails = false
local stand = F.partsNamed("canopy")
assert(#stand == 1 and not stand[1]:IsA("MeshPart") and stand[1].Size.X > 10, "a Block stands in")
assert(F.status():find("mesh creation failed"), F.status())
assert(FakeStudio.lastWarning and FakeStudio.lastWarning:find("EditableMesh"))
-- blocks mode: stacked slabs, all Blocks
local cn = F.find("TextButton", function(d) return d.Text:find("Canopy", 1, true) end)
cn.Activated:Fire(); assert(cn.Text:find("blocks"))
clear(); F.setSelection({ F.newPart("Ground", 0, -1, 0, 200, 2, 200) })
F.click("Plant tree")
local slabs = F.partsNamed("leaves_")
assert(#slabs > 20 and #F.partsNamed("canopy") == 0)
for _, p in ipairs(slabs) do assert(p.Shape.Name == "Block") end
-- other species
local sp = F.find("TextButton", function(d) return d.Text:find("Species", 1, true) end)
sp.Activated:Fire(); assert(sp.Text:find("pine"))
cn.Activated:Fire(); assert(cn.Text:find("mesh"))
clear(); F.setSelection({ F.newPart("Ground", 0, -1, 0, 200, 2, 200) })
F.click("Plant tree")
assert(F.status():find("Planted a pine"), F.status())
assert(#F.partsNamed("canopy") == 1)

print("plugin ok: decylinder, cut, dezfight, notclip, cam, tree")
