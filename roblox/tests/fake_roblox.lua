-- Minimal fake of the Roblox APIs the loader uses. Records calls so the test can check them.
Vector3 = { new = function(x, y, z) return { X = x, Y = y, Z = z } end }
Color3 = { new = function(r, g, b) return { R = r, G = g, B = b } end }
-- Enum.Material.X and Enum.PartType.X both just evaluate to the name "X".
local names = setmetatable({}, { __index = function(_, k) return k end })
Enum = { Material = names, PartType = names }
CFrame = { new = function(...) return { ... } end }
Content = { fromObject = function(o) return { object = o } end }
local Inst = {}
Inst.__index = Inst
Instance = { new = function(cls)
  return setmetatable({ ClassName = cls, Name = cls, children = {} }, {
    __index = Inst,
    __newindex = function(t, k, v)
      rawset(t, k, v)
      if k == "Parent" and v then table.insert(v.children, t) end
    end })
end }
workspace = Instance.new("Workspace")
local EM = {}
EM.__index = EM
function EM:AddVertex(v) local id = 100 + #self.verts * 2; table.insert(self.verts, v); self.byid[id] = v; return id end
function EM:AddTriangle(a, b, c)
  assert(self.byid[a] and self.byid[b] and self.byid[c], "triangle uses an unknown vertex id")
  table.insert(self.tris, { a, b, c }); return #self.tris
end
local Asset = {}
function Asset:CreateEditableMesh() return setmetatable({ verts = {}, byid = {}, tris = {} }, EM) end
function Asset:CreateMeshPartAsync(content)
  local mp = Instance.new("MeshPart"); mp.mesh = content.object; return mp
end
game = { GetService = function(_, n) assert(n == "AssetService", n); return Asset end }
