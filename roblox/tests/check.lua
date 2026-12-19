local model = Loader.build_model(data, workspace)
assert(model.ClassName == "Model" and model.Parent == workspace)
assert(#model.children == #data.parts and #data.parts == 2)
local v, t = 0, 0
for i, mp in ipairs(model.children) do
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
assert(model.children[1].Material == "Metal", "steel should be Metal")
assert(model.children[2].Material == "SmoothPlastic", "red should be SmoothPlastic")
assert(math.abs(model.children[2].Color.R - 0.9) < 1e-6)
assert(model.children[2].Transparency == 0)
assert(v == expect.objv, "obj and luau disagree on vertices: " .. v .. " vs " .. expect.objv)
assert(t == expect.objf, "obj and luau disagree on triangles")
-- ground: lowest Y is 0
local miny = math.huge
for _, d in ipairs(data.parts) do for i = 2, #d.vertices, 3 do miny = math.min(miny, d.vertices[i]) end end
assert(miny == 0, "model not grounded")
print(("PASS: %d meshes, %d vertices, %d triangles"):format(#data.parts, v, t))
