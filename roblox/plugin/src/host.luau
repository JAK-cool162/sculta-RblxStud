--!nonstrict
-- SculptHost: every call the Sculpt tools make into Roblox Studio lives here, so the LuaX code stays
-- pure. LuaX arrays are { n = length, [1] = first, ... } and are passed straight through.
-- UNTESTED in real Studio: written from memory of the Studio API and run only against a fake in
-- roblox/plugin/tests/. Where an API has changed between Studio versions there is a pcall fallback.

local SculptHost = {}

local Selection = game:GetService("Selection")
local ChangeHistory = game:GetService("ChangeHistoryService")
local RunService = game:GetService("RunService")

local function arr(t) t.n = #t; return t end

-- ---------------------------------------------------------------- reading parts

function SculptHost.selection()
	local out = {}
	for _, inst in ipairs(Selection:Get()) do
		if inst:IsA("BasePart") then table.insert(out, inst) end
	end
	return arr(out)
end

-- Every part under the selected Models/Folders, plus selected parts themselves.
function SculptHost.selectionDeep()
	local out, seen = {}, {}
	local function add(p) if not seen[p] and p:IsA("BasePart") then seen[p] = true; table.insert(out, p) end end
	for _, inst in ipairs(Selection:Get()) do
		add(inst)
		for _, d in ipairs(inst:GetDescendants()) do add(d) end
	end
	return arr(out)
end

function SculptHost.allParts(limit)
	local out = {}
	for _, d in ipairs(workspace:GetDescendants()) do
		if d:IsA("BasePart") and not d:IsA("Terrain") then
			table.insert(out, d)
			if #out >= limit then break end
		end
	end
	return arr(out)
end

function SculptHost.cframeOf(p) return arr({ p.CFrame:GetComponents() }) end
function SculptHost.sizeOf(p) return arr({ p.Size.X, p.Size.Y, p.Size.Z }) end
function SculptHost.colorOf(p) return arr({ p.Color.R, p.Color.G, p.Color.B }) end
function SculptHost.materialOf(p) return p.Material.Name end
function SculptHost.nameOf(p) return p.Name end
function SculptHost.anchoredOf(p) return p.Anchored end
function SculptHost.parentOf(p) return p.Parent end
function SculptHost.transparencyOf(p) return p.Transparency end

-- "Block", "Cylinder", "Ball", "Wedge", "Mesh", "Union" or "Other"
function SculptHost.kindOf(p)
	if p:IsA("MeshPart") then return "Mesh" end
	if p:IsA("PartOperation") then return "Union" end
	if p:IsA("WedgePart") then return "Wedge" end
	if p:IsA("Part") then return p.Shape.Name end
	return "Other"
end

-- Parts of the same Model get the same group number (0 = not in a model).
local groupIds, nextGroup = setmetatable({}, { __mode = "k" }), 0
function SculptHost.groupOf(p)
	local m = p:FindFirstAncestorOfClass("Model")
	if not m then return 0 end
	if not groupIds[m] then nextGroup = nextGroup + 1; groupIds[m] = nextGroup end
	return groupIds[m]
end

-- ---------------------------------------------------------------- writing parts

local function tokenMaterial(name)
	local ok, m = pcall(function() return Enum.Material[name] end)
	return ok and m or Enum.Material.SmoothPlastic
end

-- cf: 12 numbers, size: 3, color: 3. shape: "Block" | "Cylinder" | "Ball".
function SculptHost.makePart(name, cf, size, color, material, shape, transparency, parent)
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.Shape = Enum.PartType[shape]
	p.Size = Vector3.new(size[1], size[2], size[3])
	p.CFrame = CFrame.new(cf[1], cf[2], cf[3], cf[4], cf[5], cf[6], cf[7], cf[8], cf[9], cf[10], cf[11], cf[12])
	p.Color = Color3.new(color[1], color[2], color[3])
	p.Material = tokenMaterial(material)
	p.Transparency = transparency
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Parent = parent
	return p
end

local lastMeshOk = true
function SculptHost.meshOk() return lastMeshOk end

-- A single MeshPart from raw triangles, through EditableMesh. API names are from the Roblox docs as I remember
-- them and have not been run in real Studio: on any error a plain Block of the same size stands in.
function SculptHost.makeMeshPart(name, verts, tris, cf, size, color, material, parent)
	local part
	local ok, err = pcall(function()
		local assets = game:GetService("AssetService")
		local em = assets:CreateEditableMesh()
		local ids = {}
		for i = 1, #verts // 3 do
			ids[i] = em:AddVertex(Vector3.new(verts[i * 3 - 2], verts[i * 3 - 1], verts[i * 3]))
		end
		for i = 1, #tris // 3 do
			em:AddTriangle(ids[tris[i * 3 - 2] + 1], ids[tris[i * 3 - 1] + 1], ids[tris[i * 3] + 1])
		end
		part = assets:CreateMeshPartAsync(Content.fromObject(em))
	end)
	lastMeshOk = ok and part ~= nil
	if not lastMeshOk then
		warn("[Sculpt] could not build a MeshPart (" .. tostring(err) .. "); using a Block instead")
		part = Instance.new("Part")
		part.Size = Vector3.new(size[1], size[2], size[3])
	end
	part.Name = name
	part.Anchored = true
	part.CFrame = CFrame.new(cf[1], cf[2], cf[3], cf[4], cf[5], cf[6], cf[7], cf[8], cf[9], cf[10], cf[11], cf[12])
	part.Color = Color3.new(color[1], color[2], color[3])
	part.Material = tokenMaterial(material)
	part.Parent = parent
	return part
end

function SculptHost.setCFrame(p, cf)
	p.CFrame = CFrame.new(cf[1], cf[2], cf[3], cf[4], cf[5], cf[6], cf[7], cf[8], cf[9], cf[10], cf[11], cf[12])
end

function SculptHost.setCFrameSize(p, cf, size)
	p.Size = Vector3.new(size[1], size[2], size[3])
	SculptHost.setCFrame(p, cf)
end

function SculptHost.destroy(p) p:Destroy() end

function SculptHost.newModel(name, parent)
	local m = Instance.new("Model")
	m.Name = name
	m.Parent = parent
	return m
end

function SculptHost.workspace() return workspace end
function SculptHost.setParent(p, parent) p.Parent = parent end

function SculptHost.select(list)
	local t = {}
	for i = 1, list.n do t[i] = list[i] end
	Selection:Set(t)
end

function SculptHost.waypoint(name) pcall(function() ChangeHistory:SetWaypoint(name) end) end

-- ---------------------------------------------------------------- cutting

function SculptHost.markCutter(p)
	p:SetAttribute("SculptCutter", true)
	p.Transparency = 0.6
	p.Color = Color3.new(1, 0.2, 0.2)
	p.CanCollide = false
end
function SculptHost.unmarkCutter(p)
	p:SetAttribute("SculptCutter", nil)
	p.Transparency = 0
end
function SculptHost.isCutter(p) return p:GetAttribute("SculptCutter") == true end

function SculptHost.cutters()
	local out = {}
	for _, d in ipairs(workspace:GetDescendants()) do
		if d:IsA("BasePart") and d:GetAttribute("SculptCutter") == true then table.insert(out, d) end
	end
	return arr(out)
end

-- Non-cutter parts that touch a cutter.
function SculptHost.touching(cutter)
	local params = OverlapParams.new()
	local out = {}
	for _, p in ipairs(workspace:GetPartsInPart(cutter, params)) do
		if p ~= cutter and p:GetAttribute("SculptCutter") ~= true and not p:IsA("Terrain") then table.insert(out, p) end
	end
	return arr(out)
end

-- Subtract the cutters from target. Returns the new part (a UnionOperation) or nil. Tries the newer
-- GeometryService first, then the older BasePart:SubtractAsync.
function SculptHost.subtract(target, cutters)
	local list = {}
	for i = 1, cutters.n do list[i] = cutters[i] end
	local ok, res = pcall(function()
		local gs = game:GetService("GeometryService")
		return gs:SubtractAsync(target, list, { SplitApart = false })
	end)
	if ok and type(res) == "table" and res[1] then return res[1] end
	local ok2, res2 = pcall(function() return target:SubtractAsync(list) end)
	if ok2 and res2 then return res2 end
	return nil
end

-- Replace `old` with `new`: same name and parent, old is destroyed.
function SculptHost.replace(old, new)
	new.Name = old.Name
	new.Anchored = old.Anchored
	new.Parent = old.Parent
	old:Destroy()
end

-- ---------------------------------------------------------------- camera

function SculptHost.camCFrame() return arr({ workspace.CurrentCamera.CFrame:GetComponents() }) end
function SculptHost.camLookAt(px, py, pz, tx, ty, tz)
	workspace.CurrentCamera.CFrame = CFrame.lookAt(Vector3.new(px, py, pz), Vector3.new(tx, ty, tz))
end
function SculptHost.camRestore(cf)
	workspace.CurrentCamera.CFrame = CFrame.new(cf[1], cf[2], cf[3], cf[4], cf[5], cf[6], cf[7], cf[8], cf[9], cf[10], cf[11], cf[12])
end
function SculptHost.camFov() return workspace.CurrentCamera.FieldOfView end

-- Run `callback(dt)` every frame until stopped. Returns a handle for stop().
function SculptHost.frames(callback)
	return RunService.Heartbeat:Connect(function(dt) callback(dt) end)
end
function SculptHost.stop(handle) if handle then handle:Disconnect() end end

-- ---------------------------------------------------------------- user interface

local ui = { inputs = {}, choices = {}, toggles = {}, order = 0, status = nil, scroll = nil }
SculptHost.ui = ui

local function nextOrder() ui.order = ui.order + 1; return ui.order end

local function styled(inst, props)
	for k, v in pairs(props) do inst[k] = v end
	return inst
end

function SculptHost.uiOpen()
	local info = DockWidgetPluginGuiInfo.new(Enum.InitialDockState.Right, true, false, 320, 640, 260, 300)
	local widget = plugin:CreateDockWidgetPluginGui("SculptTools", info)
	widget.Title = "Sculpt Tools"
	local scroll = Instance.new("ScrollingFrame")
	scroll.Size = UDim2.fromScale(1, 1)
	scroll.BackgroundColor3 = Color3.fromRGB(46, 46, 46)
	scroll.BorderSizePixel = 0
	scroll.AutomaticCanvasSize = Enum.AutomaticSize.Y
	scroll.CanvasSize = UDim2.new(0, 0, 0, 0)
	scroll.ScrollBarThickness = 6
	scroll.Parent = widget
	local layout = Instance.new("UIListLayout")
	layout.Padding = UDim.new(0, 5)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = scroll
	local pad = Instance.new("UIPadding")
	pad.PaddingLeft = UDim.new(0, 6); pad.PaddingRight = UDim.new(0, 6); pad.PaddingTop = UDim.new(0, 6)
	pad.Parent = scroll
	ui.scroll = scroll
	ui.widget = widget
	local toolbar = plugin:CreateToolbar("Sculpt")
	local button = toolbar:CreateButton("SculptTools", "Open the Sculpt tools", "", "Sculpt")
	button.Click:Connect(function() widget.Enabled = not widget.Enabled end)
end

local function label(text, props)
	local l = Instance.new("TextLabel")
	styled(l, {
		Text = text, Size = UDim2.new(1, -4, 0, 20), BackgroundTransparency = 1,
		TextColor3 = Color3.fromRGB(220, 220, 220), TextXAlignment = Enum.TextXAlignment.Left,
		Font = Enum.Font.SourceSans, TextSize = 14, LayoutOrder = nextOrder(), TextWrapped = true,
	})
	if props then styled(l, props) end
	l.Parent = ui.scroll
	return l
end

function SculptHost.uiSection(title)
	label(title, { Font = Enum.Font.SourceSansBold, TextSize = 17, TextColor3 = Color3.fromRGB(255, 200, 90),
		Size = UDim2.new(1, -4, 0, 26) })
end

function SculptHost.uiNote(text)
	label(text, { TextColor3 = Color3.fromRGB(170, 170, 170), TextSize = 12, Size = UDim2.new(1, -4, 0, 30) })
end

function SculptHost.uiButton(text, callback)
	local b = Instance.new("TextButton")
	styled(b, {
		Text = text, Size = UDim2.new(1, -4, 0, 28), BackgroundColor3 = Color3.fromRGB(70, 110, 170),
		TextColor3 = Color3.fromRGB(255, 255, 255), Font = Enum.Font.SourceSansSemibold, TextSize = 15,
		LayoutOrder = nextOrder(), BorderSizePixel = 0,
	})
	b.Activated:Connect(function() callback() end)
	b.Parent = ui.scroll
end

function SculptHost.uiNumber(id, text, default)
	local row = Instance.new("Frame")
	styled(row, { Size = UDim2.new(1, -4, 0, 24), BackgroundTransparency = 1, LayoutOrder = nextOrder() })
	local l = Instance.new("TextLabel")
	styled(l, { Text = text, Size = UDim2.new(0.6, 0, 1, 0), BackgroundTransparency = 1,
		TextColor3 = Color3.fromRGB(220, 220, 220), TextXAlignment = Enum.TextXAlignment.Left, TextSize = 14 })
	l.Parent = row
	local box = Instance.new("TextBox")
	styled(box, { Text = tostring(default), Size = UDim2.new(0.4, 0, 1, 0), Position = UDim2.fromScale(0.6, 0),
		BackgroundColor3 = Color3.fromRGB(30, 30, 30), TextColor3 = Color3.fromRGB(255, 255, 255), TextSize = 14,
		ClearTextOnFocus = false, BorderSizePixel = 0 })
	box.Parent = row
	row.Parent = ui.scroll
	ui.inputs[id] = box
end

-- options: comma separated, e.g. "oak,pine,birch"
function SculptHost.uiChoice(id, text, options, defaultIndex)
	local list = {}
	for o in string.gmatch(options, "[^,]+") do table.insert(list, o) end
	local state = { list = list, i = defaultIndex + 1 }
	local b = Instance.new("TextButton")
	styled(b, { Size = UDim2.new(1, -4, 0, 26), BackgroundColor3 = Color3.fromRGB(60, 60, 60),
		TextColor3 = Color3.fromRGB(255, 255, 255), TextSize = 14, LayoutOrder = nextOrder(), BorderSizePixel = 0 })
	local function refresh() b.Text = text .. ": " .. state.list[state.i] end
	b.Activated:Connect(function() state.i = state.i % #state.list + 1; refresh() end)
	refresh()
	b.Parent = ui.scroll
	ui.choices[id] = state
end

function SculptHost.uiToggle(id, text, default)
	local state = { on = default }
	local b = Instance.new("TextButton")
	styled(b, { Size = UDim2.new(1, -4, 0, 26), BackgroundColor3 = Color3.fromRGB(60, 60, 60),
		TextColor3 = Color3.fromRGB(255, 255, 255), TextSize = 14, LayoutOrder = nextOrder(), BorderSizePixel = 0 })
	local function refresh() b.Text = text .. ": " .. (state.on and "ON" or "off") end
	b.Activated:Connect(function() state.on = not state.on; refresh() end)
	refresh()
	b.Parent = ui.scroll
	ui.toggles[id] = state
end

function SculptHost.uiStatus()
	ui.status = label("Ready.", { Size = UDim2.new(1, -4, 0, 48), TextColor3 = Color3.fromRGB(140, 220, 140) })
end
function SculptHost.say(text)
	if ui.status then ui.status.Text = text end
	print("[Sculpt] " .. text)
end

function SculptHost.getNumber(id, fallback)
	local box = ui.inputs[id]
	local n = box and tonumber(box.Text)
	return n or fallback
end
function SculptHost.getChoice(id) local s = ui.choices[id]; return s and s.list[s.i] or "" end
function SculptHost.getToggle(id) local s = ui.toggles[id]; return s and s.on or false end

function SculptHost.clock() return os.clock() end

return SculptHost
