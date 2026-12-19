local model = Loader.build_model(data, workspace)
assert(model.ClassName == "Model" and model.Parent == workspace)
assert(#model.children == #data.parts + #data.primitives and #data.parts + #data.primitives >= 1)
local v, t = 0, 0
for i = 1, #data.parts do local mp = model.children[i]
  local d = data.parts[i]
  assert(mp.Name == d.name, "name")
  assert(#mp.mesh.verts == #d.vertices // 3, "vertex count")
  assert(#mp.mesh.tris == #d.triangles // 3, "triangle count")
  assert(mp.Anchored == true)
  -- every triangle must reference the vertices the data named, in order
  for ti, tri in ipairs(mp.mesh.tris) do
    for c = 1, 3 do
      local src = d.triangles[(ti - 1) * 3 + c]
      local got = mp.mesh.byid[tri[c]]
      assert(got.X == d.vertices[(src - 1) * 3 + 1] and got.Y == d.vertices[(src - 1) * 3 + 2]
        and got.Z == d.vertices[(src - 1) * 3 + 3], "triangle corner points at the wrong vertex")
    end
  end
  v = v + #mp.mesh.verts; t = t + #mp.mesh.tris
end
for i = 1, #data.parts do
  local mp, d = model.children[i], data.parts[i]
  assert(mp.Material == d.robloxMaterial, "material " .. d.name)
  assert(math.abs(mp.Color.R - d.color[1]) < 1e-6 and math.abs(mp.Color.B - d.color[3]) < 1e-6, "colour " .. d.name)
  assert(math.abs(mp.Transparency - (1 - d.alpha)) < 1e-9, "transparency " .. d.name)
end
-- native Parts: the loader must reproduce shape, size, placement, colour and material from the data
for i, d in ipairs(data.primitives) do
  local p = model.children[#data.parts + i]
  assert(p.ClassName == "Part" and p.Name == d.name and p.Anchored == true, "prim " .. d.name)
  assert(p.Shape == d.shape and p.Material == d.material, "shape/material " .. d.name)
  assert(p.Size.X == d.size[1] and p.Size.Y == d.size[2] and p.Size.Z == d.size[3], "size " .. d.name)
  for k = 1, 12 do assert(p.CFrame[k] == d.cframe[k], "cframe " .. d.name) end
  assert(math.abs(p.Color.G - d.color[2]) < 1e-6 and math.abs(p.Transparency - (1 - d.alpha)) < 1e-9)
  assert(d.shape == "Block" or d.shape == "Cylinder" or d.shape == "Ball")
end
assert(v == expect.objv, "obj and luau disagree on vertices: " .. v .. " vs " .. expect.objv)
assert(t == expect.objf, "obj and luau disagree on triangles")
-- ground: lowest Y is 0
local miny = math.huge
for _, d in ipairs(data.parts) do for i = 2, #d.vertices, 3 do miny = math.min(miny, d.vertices[i]) end end
for _, d in ipairs(data.primitives) do
  -- lowest point of a Part is its centre minus its half-extent along world Y
  local c = d.cframe
  local ext
  if d.shape == "Ball" then ext = d.size[1] / 2
  elseif d.shape == "Cylinder" then
    -- axis = first column (c[4], c[7], c[10]); half-extent along Y = |axis.y|*h/2 + sqrt(1-axis.y^2)*r
    local ay = math.abs(c[7]); ext = ay * d.size[1] / 2 + math.sqrt(math.max(0, 1 - ay * ay)) * d.size[2] / 2
  else ext = 0; for k = 1, 3 do ext = ext + math.abs(c[3 + (2 - 1) * 3 + k]) * d.size[k] / 2 end end
  miny = math.min(miny, c[2] - ext)
end
assert(math.abs(miny) < 1e-3, "model not grounded: " .. miny)
print(("PASS: %d parts, %d meshes, %d vertices, %d triangles"):format(#data.primitives, #data.parts, v, t))
