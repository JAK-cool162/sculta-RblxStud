-- WeldLoose: weld parts you added to a rigged car, in Studio (edit mode).
--
-- Select the car Model, then paste this into the Command Bar (View > Command Bar) and press Enter.
-- Every part that is not joined to anything yet is welded to its wheel (if its name, or a parent's name,
-- contains wheel_FL / wheel_FR / wheel_RL / wheel_RR), to its door (door_FL / door_FR / door_RL / door_RR)
-- or else to the body. Use it after dragging the
-- MeshParts from Import 3D into a car rigged by rig.py. The drive rig also does this by itself when the game
-- starts; the animation rig needs it before you open the Animation Editor.

local car = game:GetService("Selection"):Get()[1]
assert(car and car:IsA("Model"), "select the car Model first")
local rig = car:FindFirstChild("Rig")
assert(rig and rig:FindFirstChild("BodyRoot"), "this Model has no Rig folder: rig it with rig.py first")

local CORNERS = { "FL", "FR", "RL", "RR" }
local joined = {}
for _, item in car:GetDescendants() do
	if
		item:IsA("BasePart")
		and (item:IsDescendantOf(rig) or item.Name == "Hull" or item:IsA("Seat") or item:IsA("VehicleSeat"))
	then
		joined[item] = true
	elseif item:IsA("WeldConstraint") or item:IsA("JointInstance") then
		local joint = item :: any
		if joint.Part0 then
			joined[joint.Part0] = true
		end
		if joint.Part1 then
			joined[joint.Part1] = true
		end
	end
end

local function targetFor(part: Instance): BasePart
	local node: Instance? = part
	while node and node ~= car do
		local lower = string.lower(node.Name)
		for _, corner in CORNERS do
			if string.find(lower, "wheel_" .. string.lower(corner), 1, true) then
				return rig:FindFirstChild("Wheel_" .. corner) :: BasePart
			end
			local doorRoot = rig:FindFirstChild("DoorRoot_" .. corner)
			if doorRoot and string.find(lower, "door_" .. string.lower(corner), 1, true) then
				return doorRoot :: BasePart
			end
		end
		node = node.Parent
	end
	return rig.BodyRoot :: BasePart
end

local count = 0
for _, item in car:GetDescendants() do
	if item:IsA("BasePart") and not joined[item] then
		local weld = Instance.new("WeldConstraint")
		weld.Part0 = targetFor(item)
		weld.Part1 = item
		weld.Parent = item
		item.Anchored = false
		item.Massless = true
		item.CanCollide = false
		item.CanTouch = false
		count += 1
	end
end
print(("WeldLoose: welded %d part(s) in %s"):format(count, car.Name))
