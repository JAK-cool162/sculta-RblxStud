-- CarDoors: opens and closes the doors of a car rigged by tools/roblox/rig.py (animate mode).
--
-- The Animations folder holds two KeyframeSequences, DoorsOpen and DoorsClose, made for this car's Motor6D
-- joints (Door_FL, Door_FR, ...). To use them in a live game, publish each one (right-click it, Save to
-- Roblox) and paste the asset ids into the AnimationId of DoorsOpenAnimation and DoorsCloseAnimation.
-- Until then, a play test in Studio plays the KeyframeSequences directly.
--
-- A prompt on the car (press E) opens all doors; press it again to close them.

local KeyframeSequenceProvider = game:GetService("KeyframeSequenceProvider")
local RunService = game:GetService("RunService")

local car = script.Parent
local hull = car:WaitForChild("Hull") :: BasePart
local animator = car:WaitForChild("AnimationController"):WaitForChild("Animator") :: Animator
local animations = car:WaitForChild("Animations")

local function loadTrack(animationName: string, sequenceName: string): AnimationTrack?
	local animation = animations:FindFirstChild(animationName)
	if animation and animation:IsA("Animation") and animation.AnimationId ~= "" then
		return animator:LoadAnimation(animation)
	end
	-- not published yet: Studio can register the KeyframeSequence for this play test (Studio only)
	local sequence = animations:FindFirstChild(sequenceName)
	if sequence and sequence:IsA("KeyframeSequence") and RunService:IsStudio() then
		local ok, id = pcall(function()
			return KeyframeSequenceProvider:RegisterKeyframeSequence(sequence)
		end)
		if ok then
			local temporary = Instance.new("Animation")
			temporary.AnimationId = id
			return animator:LoadAnimation(temporary)
		end
	end
	warn(("CarDoors: publish %s and set %s.AnimationId to use it in a live game"):format(sequenceName, animationName))
	return nil
end

local openTrack = loadTrack("DoorsOpenAnimation", "DoorsOpen")
local closeTrack = loadTrack("DoorsCloseAnimation", "DoorsClose")
if not openTrack then
	return
end

-- hold the doors open at the last keyframe ("End") instead of springing back
openTrack.Looped = false
openTrack.KeyframeReached:Connect(function(keyframe)
	if keyframe == "End" then
		openTrack:AdjustSpeed(0)
	end
end)

local prompt = Instance.new("ProximityPrompt")
prompt.ActionText = "Open doors"
prompt.ObjectText = car.Name
prompt.MaxActivationDistance = 12
prompt.RequiresLineOfSight = false
prompt.Parent = hull

local isOpen = false
prompt.Triggered:Connect(function()
	isOpen = not isOpen
	if isOpen then
		if closeTrack then
			closeTrack:Stop(0)
		end
		openTrack:Play(0.1)
	else
		openTrack:Stop(0)
		if closeTrack then
			closeTrack.Looped = false
			closeTrack:Play(0)
		end
	end
	prompt.ActionText = if isOpen then "Close doors" else "Open doors"
end)
