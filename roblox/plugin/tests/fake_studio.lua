-- A small fake of the Roblox Studio APIs used by host.luau, enough to run the plugin on plain Lua.
-- It is not Roblox: it only has the behaviour the plugin needs, so passing tests here shows the
-- plugin's logic works, not that the real API calls are right.

local function named(name) return setmetatable({ Name = name }, { __tostring = function() return name end }) end
local enumCache = {}
local function enumGroup(group)
  return setmetatable({}, { __index = function(t, k)
    local key = group .. "." .. k
    enumCache[key] = enumCache[key] or named(k)
    return enumCache[key]
  end })
end
Enum = setmetatable({}, { __index = function(t, g) local e = enumGroup(g); rawset(t, g, e); return e end })

Vector3 = { new = function(x, y, z) return { X = x, Y = y, Z = z } end }
Color3 = {
  new = function(r, g, b) return { R = r, G = g, B = b } end,
  fromRGB = function(r, g, b) return { R = r / 255, G = g / 255, B = b / 255 } end,
}
UDim2 = { new = function(a, b, c, d) return { a, b, c, d } end, fromScale = function(a, b) return { a, 0, b, 0 } end }
UDim = { new = function(a, b) return { a, b } end }
DockWidgetPluginGuiInfo = { new = function(...) return { ... } end }
OverlapParams = { new = function() return {} end }

local CF = {}
CF.__index = CF
function CF.new(x, y, z, ...)
  local r = { ... }
  if #r == 0 then r = { 1, 0, 0, 0, 1, 0, 0, 0, 1 } end
  return setmetatable({ c = { x, y, z, table.unpack(r) } }, CF)
end
function CF:GetComponents() return table.unpack(self.c) end
function CF.lookAt(pos, target)
  local f = { target.X - pos.X, target.Y - pos.Y, target.Z - pos.Z }
  local l = math.sqrt(f[1] ^ 2 + f[2] ^ 2 + f[3] ^ 2)
  for i = 1, 3 do f[i] = f[i] / l end
  local back = { -f[1], -f[2], -f[3] }
  -- right = up x back with up = (0,1,0)
  local r = { back[3], 0, -back[1] }
  local rl = math.sqrt(r[1] ^ 2 + r[3] ^ 2)
  if rl < 1e-9 then r = { 1, 0, 0 } else r = { r[1] / rl, 0, r[3] / rl } end
  local up = { back[2] * r[3] - back[3] * r[2], back[3] * r[1] - back[1] * r[3], back[1] * r[2] - back[2] * r[1] }
  return CF.new(pos.X, pos.Y, pos.Z, r[1], up[1], back[1], r[2], up[2], back[2], r[3], up[3], back[3])
end
CFrame = CF

-- signals
local function signal()
  local s = { fns = {} }
  function s:Connect(fn)
    local conn = { fn = fn, on = true }
    table.insert(self.fns, conn)
    function conn:Disconnect() self.on = false end
    return conn
  end
  function s:Fire(...) for _, c in ipairs(self.fns) do if c.on then c.fn(...) end end end
  return s
end

local parentsOf = { BasePart = true }
local isa = {
  Part = { Part = true, BasePart = true, PVInstance = true },
  MeshPart = { MeshPart = true, BasePart = true },
  UnionOperation = { UnionOperation = true, PartOperation = true, BasePart = true },
  WedgePart = { WedgePart = true, BasePart = true },
  Model = { Model = true },
}

local all = {}   -- every live instance, in creation order
local Inst = {}
Inst.__index = function(t, k)
  if Inst[k] then return Inst[k] end
  return rawget(t, "_p")[k]
end
Inst.__newindex = function(t, k, v)
  local p = rawget(t, "_p")
  if k == "Parent" then
    if p.Parent then for i, c in ipairs(p.Parent._kids) do if c == t then table.remove(p.Parent._kids, i) break end end end
    p.Parent = v
    if v then table.insert(v._kids, t) end
  else
    p[k] = v
  end
end
function Inst:IsA(c) local m = isa[rawget(self, "_cls")]; return (m and m[c]) or rawget(self, "_cls") == c end
function Inst:GetDescendants()
  local out = {}
  local function walk(n) for _, c in ipairs(n._kids) do table.insert(out, c); walk(c) end end
  walk(self)
  return out
end
function Inst:FindFirstAncestorOfClass(cls)
  local p = rawget(self, "_p").Parent
  while p do if rawget(p, "_cls") == cls then return p end; p = rawget(p, "_p").Parent end
  return nil
end
function Inst:Destroy() self.Parent = nil; rawget(self, "_p").destroyed = true end
function Inst:SetAttribute(k, v) rawget(self, "_attrs")[k] = v end
function Inst:GetAttribute(k) return rawget(self, "_attrs")[k] end

local function newInstance(cls)
  local o = { _cls = cls, _kids = {}, _attrs = {}, _p = { Name = cls, destroyed = false } }
  local inst = setmetatable(o, Inst)
  local p = o._p
  if cls == "Part" or cls == "MeshPart" or cls == "UnionOperation" or cls == "WedgePart" then
    p.Size = Vector3.new(4, 1, 2); p.CFrame = CF.new(0, 0, 0); p.Anchored = false; p.Transparency = 0
    p.Color = Color3.new(0.6, 0.6, 0.6); p.Material = Enum.Material.Plastic; p.CanCollide = true
    p.Shape = Enum.PartType.Block
  end
  for _, sig in ipairs({ "Activated", "Click" }) do p[sig] = signal() end
  table.insert(all, inst)
  return inst
end
Instance = { new = newInstance }

workspace = newInstance("Workspace")
workspace._p.Name = "Workspace"
workspace._p.CurrentCamera = { CFrame = CF.new(0, 10, 30), FieldOfView = 70 }
local function ws() return workspace end

-- OBB overlap test for GetPartsInPart
local function axes(p)
  local c = p.CFrame.c
  return { c[1], c[2], c[3] }, { { c[4], c[7], c[10] }, { c[5], c[8], c[11] }, { c[6], c[9], c[12] } },
    { p.Size.X / 2, p.Size.Y / 2, p.Size.Z / 2 }
end
local function dot(a, b) return a[1] * b[1] + a[2] * b[2] + a[3] * b[3] end
local function cross(a, b) return { a[2] * b[3] - a[3] * b[2], a[3] * b[1] - a[1] * b[3], a[1] * b[2] - a[2] * b[1] } end
local function overlaps(a, b)
  local ca, aa, ha = axes(a); local cb, ab, hb = axes(b)
  local d = { cb[1] - ca[1], cb[2] - ca[2], cb[3] - ca[3] }
  local L = {}
  for i = 1, 3 do L[#L + 1] = aa[i]; L[#L + 1] = ab[i] end
  for i = 1, 3 do for j = 1, 3 do
    local c = cross(aa[i], ab[j]); local l = math.sqrt(dot(c, c))
    if l > 1e-6 then L[#L + 1] = { c[1] / l, c[2] / l, c[3] / l } end
  end end
  for _, ax in ipairs(L) do
    local ra, rb = 0, 0
    for i = 1, 3 do ra = ra + ha[i] * math.abs(dot(aa[i], ax)); rb = rb + hb[i] * math.abs(dot(ab[i], ax)) end
    if math.abs(dot(d, ax)) >= ra + rb then return false end
  end
  return true
end
function workspace:GetPartsInPart(part)
  local out = {}
  for _, d in ipairs(self:GetDescendants()) do
    if d:IsA("BasePart") and d ~= part and overlaps(part, d) then table.insert(out, d) end
  end
  return out
end
function workspace:GetDescendantsOf() end

-- services
local selection = {}
local Selection = { Get = function() return { table.unpack(selection) } end,
  Set = function(_, t) selection = { table.unpack(t) } end }
local History = { log = {}, SetWaypoint = function(self, n) table.insert(self.log, n) end }
local Heartbeat = signal()
local RunService = { Heartbeat = Heartbeat }
local Geometry = {}
Geometry.subtractCalls = {}
function Geometry:SubtractAsync(target, cutters, opts)
  table.insert(self.subtractCalls, { target = target, n = #cutters })
  local u = newInstance("UnionOperation")
  u.Size = target.Size; u.CFrame = target.CFrame; u.Color = target.Color
  u.IsUnion = true; u.CutCount = #cutters
  return { u }
end
-- AssetService: EditableMesh -> MeshPart, recording what it was given
Content = { fromObject = function(o) return o end }
local Assets = {}
function Assets:CreateEditableMesh()
  local em = { verts = {}, tris = {} }
  function em:AddVertex(v) table.insert(self.verts, v); return #self.verts end
  function em:AddTriangle(a, b, c)
    assert(self.verts[a] and self.verts[b] and self.verts[c], "triangle uses a vertex that was never added")
    table.insert(self.tris, { a, b, c }); return #self.tris
  end
  return em
end
function Assets:CreateMeshPartAsync(em)
  if FakeStudio.meshFails then error("EditableMesh is not enabled") end
  local p = newInstance("MeshPart")
  local lo, hi = { 1e9, 1e9, 1e9 }, { -1e9, -1e9, -1e9 }
  for _, v in ipairs(em.verts) do
    for i, k in ipairs({ "X", "Y", "Z" }) do lo[i] = math.min(lo[i], v[k]); hi[i] = math.max(hi[i], v[k]) end
  end
  p.Size = Vector3.new(hi[1] - lo[1], hi[2] - lo[2], hi[3] - lo[3])
  p.meshVerts = #em.verts; p.meshTris = #em.tris
  return p
end
function warn(...) FakeStudio.lastWarning = table.concat({ ... }, " ") end
local services = { AssetService = Assets, Selection = Selection, ChangeHistoryService = History, RunService = RunService, GeometryService = Geometry }
game = { GetService = function(_, n) return assert(services[n], "unknown service " .. n) end }

-- the plugin object
FakeStudio = { selection = function() return selection end, setSelection = function(t) selection = t end,
  history = History, heartbeat = Heartbeat, geometry = Geometry, widgets = {}, toolbars = {}, meshFails = false }
plugin = {
  CreateToolbar = function(_, name)
    local tb = { name = name, buttons = {} }
    function tb:CreateButton(id, tip, icon, text) local b = { Click = signal(), text = text }; table.insert(self.buttons, b); return b end
    table.insert(FakeStudio.toolbars, tb)
    return tb
  end,
  CreateDockWidgetPluginGui = function(_, id, info)
    local w = newInstance("DockWidgetPluginGui"); w.Enabled = true
    table.insert(FakeStudio.widgets, w)
    return w
  end,
}

function FakeStudio.newPart(name, x, y, z, sx, sy, sz, shape)
  local p = newInstance("Part")
  p.Name = name; p.CFrame = CF.new(x, y, z); p.Size = Vector3.new(sx, sy, sz)
  p.Shape = Enum.PartType[shape or "Block"]
  p.Parent = workspace
  return p
end
function FakeStudio.step(dt) Heartbeat:Fire(dt) end

-- find controls built by the plugin by walking the widget tree
function FakeStudio.find(class, predicate)
  for _, w in ipairs(FakeStudio.widgets) do
    for _, d in ipairs(w:GetDescendants()) do
      if d:IsA(class) and predicate(d) then return d end
    end
  end
end
function FakeStudio.click(text)
  local b = FakeStudio.find("TextButton", function(d) return d.Text and d.Text:find(text, 1, true) == 1 end)
  assert(b, "no button starting with: " .. text)
  b.Activated:Fire()
end
function FakeStudio.setNumber(label, value)
  -- the label sits next to its TextBox inside one Frame
  for _, w in ipairs(FakeStudio.widgets) do
    for _, d in ipairs(w:GetDescendants()) do
      if d:IsA("Frame") then
        local lbl, box
        for _, k in ipairs(d._kids) do
          if k:IsA("TextLabel") and k.Text == label then lbl = k end
          if k:IsA("TextBox") then box = k end
        end
        if lbl and box then box.Text = tostring(value); return end
      end
    end
  end
  error("no number field: " .. label)
end
function FakeStudio.status()
  local s = FakeStudio.find("TextLabel", function(d) return d.TextColor3 and d.TextColor3.G > 0.85 and d.TextColor3.R < 0.6 end)
  return s and s.Text
end
function FakeStudio.partsNamed(prefix)
  local out = {}
  for _, d in ipairs(workspace:GetDescendants()) do
    if d:IsA("BasePart") and d.Name:sub(1, #prefix) == prefix then table.insert(out, d) end
  end
  return out
end
-- control classes: TextLabel/TextButton/TextBox/Frame/ScrollingFrame/UIListLayout/UIPadding
isa.TextButton = { TextButton = true, GuiObject = true }
isa.TextLabel = { TextLabel = true, GuiObject = true }
isa.TextBox = { TextBox = true, GuiObject = true }
isa.Frame = { Frame = true, GuiObject = true }
