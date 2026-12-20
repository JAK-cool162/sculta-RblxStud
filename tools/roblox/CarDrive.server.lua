-- CarDrive: drives a car rigged by tools/roblox/rig.py (drive mode).
--
-- Expects, inside the car Model:
--   Hull         invisible root part (the Model's PrimaryPart) that everything else is joined to
--   DriverSeat   VehicleSeat; WASD / arrow keys / gamepad come in as ThrottleFloat and SteerFloat
--   Rig          Folder with Wheel_FL/FR/RL/RR (round colliders), Axle_* hinges (motors) and
--                Steer_FL/FR hinges (servos)
--   Config       NumberValue / StringValue children you can tune in the Explorer, even while playing
--   Rig/Door_*   optional door hinges (servos) with a DoorRoot_* each; every door gets an Open/Close prompt (F)
--
-- Any part that is not welded yet when the game starts is welded on now: a part whose name (or a parent's
-- name) contains wheel_FL / wheel_FR / wheel_RL / wheel_RR goes on that wheel, one containing door_FL /
-- door_FR / door_RL / door_RR on that door, everything else on the body.
-- So MeshParts brought in later with Import 3D just need to be dropped into the car Model.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local car = script.Parent
local hull = car:WaitForChild("Hull") :: BasePart
local seat = car:WaitForChild("DriverSeat") :: VehicleSeat
local rig = car:WaitForChild("Rig")
local config = car:WaitForChild("Config")
local bodyRoot = rig:WaitForChild("BodyRoot") :: BasePart

local function setting(name: string, default: any): any
	local value = config:FindFirstChild(name)
	if value and value:IsA("ValueBase") then
		return (value :: any).Value
	end
	return default
end

local CORNERS = { "FL", "FR", "RL", "RR" }

type Wheel = {
	collider: BasePart,
	axle: HingeConstraint,
	steer: HingeConstraint?,
	radius: number,
	front: boolean,
}

local wheels: { [string]: Wheel } = {}
for _, corner in CORNERS do
	local collider = rig:WaitForChild("Wheel_" .. corner) :: BasePart
	wheels[corner] = {
		collider = collider,
		axle = rig:WaitForChild("Axle_" .. corner) :: HingeConstraint,
		steer = rig:FindFirstChild("Steer_" .. corner) :: HingeConstraint?,
		radius = collider.Size.Y / 2,
		front = string.sub(corner, 1, 1) == "F",
	}
end

-- 1. weld every part that is not joined to anything yet ------------------------------------------------

local joined: { [BasePart]: boolean } = { [hull] = true, [seat] = true }
for _, item in car:GetDescendants() do
	if item:IsA("BasePart") and item:IsDescendantOf(rig) then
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

local function ownerFor(part: Instance): BasePart?
	local node: Instance? = part
	while node and node ~= car do
		local lower = string.lower(node.Name)
		for _, corner in CORNERS do
			if string.find(lower, "wheel_" .. string.lower(corner), 1, true) then
				return wheels[corner].collider
			end
			local doorRoot = rig:FindFirstChild("DoorRoot_" .. corner)
			if doorRoot and string.find(lower, "door_" .. string.lower(corner), 1, true) then
				return doorRoot :: BasePart
			end
		end
		node = node.Parent
	end
	return nil
end

for _, item in car:GetDescendants() do
	if item:IsA("BasePart") and not joined[item] then
		local weld = Instance.new("WeldConstraint")
		weld.Part0 = ownerFor(item) or bodyRoot
		weld.Part1 = item
		weld.Parent = item
		item.Massless = true
		item.CanCollide = false
		item.CanTouch = false
		joined[item] = true
	end
end

for _, item in car:GetDescendants() do
	if item:IsA("BasePart") then
		item.Anchored = false
	end
end

-- 2. drive -----------------------------------------------------------------------------------------------

local function update()
	local throttle = seat.ThrottleFloat
	local steerInput = seat.SteerFloat
	local maxSpeed = setting("MaxSpeed", 60) -- studs per second at full throttle
	local torque = setting("Torque", 20000)
	local brakeTorque = setting("BrakeTorque", 8000)
	local steerAngle = setting("SteerAngle", 30) -- degrees at full lock
	local direction = setting("Direction", 1) -- set to -1 if the car drives backwards
	local steerDirection = setting("SteerDirection", 1) -- set to -1 if the car steers the wrong way
	local driveWheels = string.lower(setting("DriveWheels", "Rear")) -- Rear, Front or All
	local occupied = seat.Occupant ~= nil

	for _, wheel in wheels do
		local driven = driveWheels == "all" or (driveWheels == "front") == wheel.front
		if throttle ~= 0 then
			-- driven wheels spin up to the target speed; the others roll freely
			wheel.axle.MotorMaxTorque = if driven then torque else 0
			-- a wheel turning about the car's right axis rolls the car forward at negative angular velocity
			wheel.axle.AngularVelocity = -direction * throttle * maxSpeed / wheel.radius
		else
			-- no throttle: light engine braking while driving, full brake when parked
			wheel.axle.MotorMaxTorque = if occupied then brakeTorque * 0.15 else brakeTorque
			wheel.axle.AngularVelocity = 0
		end
		local steer = wheel.steer
		if steer then
			-- positive servo angles turn left (counter-clockwise seen from above); SteerFloat +1 means right
			steer.TargetAngle = -steerDirection * steerInput * steerAngle
		end
	end
end

RunService.Heartbeat:Connect(update)

-- 3. a "Drive" prompt on the seat, so players can get in from outside the car ----------------------------

local prompt = Instance.new("ProximityPrompt")
prompt.ActionText = "Drive"
prompt.ObjectText = car.Name
prompt.MaxActivationDistance = 12
prompt.RequiresLineOfSight = false
prompt.Parent = seat
prompt.Triggered:Connect(function(player)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if humanoid and humanoid.Health > 0 and not seat.Occupant then
		seat:Sit(humanoid)
	end
end)
seat:GetPropertyChangedSignal("Occupant"):Connect(function()
	prompt.Enabled = seat.Occupant == nil
end)

-- 4. doors: each one opens and closes from its own prompt -----------------------------------------------

for _, item in rig:GetChildren() do
	if item:IsA("HingeConstraint") and string.sub(item.Name, 1, 5) == "Door_" then
		local doorHinge = item :: HingeConstraint
		local doorRoot = rig:FindFirstChild("DoorRoot_" .. string.sub(item.Name, 6))
		local spot = doorRoot and doorRoot:FindFirstChild("DoorPrompt")
		if spot then
			local doorPrompt = Instance.new("ProximityPrompt")
			doorPrompt.ActionText = "Open door"
			doorPrompt.ObjectText = car.Name
			doorPrompt.KeyboardKeyCode = Enum.KeyCode.F
			doorPrompt.MaxActivationDistance = 8
			doorPrompt.RequiresLineOfSight = false
			doorPrompt.Parent = spot
			local isOpen = false
			doorPrompt.Triggered:Connect(function()
				isOpen = not isOpen
				local angle = setting("DoorOpenAngle", 65) -- degrees
				doorHinge.UpperAngle = math.max(doorHinge.UpperAngle, angle + 5)
				doorHinge.TargetAngle = if isOpen then angle else 0
				doorPrompt.ActionText = if isOpen then "Close door" else "Open door"
			end)
		end
	end
end

-- 5. the driver's computer simulates the car, so it responds without network lag -------------------------

seat:GetPropertyChangedSignal("Occupant"):Connect(function()
	local humanoid = seat.Occupant
	local player = humanoid and Players:GetPlayerFromCharacter(humanoid.Parent)
	if hull:CanSetNetworkOwnership() then
		if player then
			hull:SetNetworkOwner(player)
		else
			hull:SetNetworkOwnershipAuto()
		end
	end
end)
