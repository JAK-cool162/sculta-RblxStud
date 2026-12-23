#!/usr/bin/env bash
# Rebuild every car and every Roblox output from the Sculta scripts.
#   <car>.glb                 MeshPart model (Import 3D), DeZfight applied, no parts share a face
#   <car>.textured.glb        the same model with image textures, smooth shading and glossy paint
#   <car>.blocks.rbxmx        Blockify: loose-block / voxel version
#   <car>.secp.rbxmx          SecP: native parts where Roblox has the shape, + <car>.secp_meshes.glb
#   <car>.allparts.rbxmx      SecP with the body as rotated panels too, + <car>.allparts_meshes.glb
#   <car>.t2p.rbxmx           T2P: whole car as rotated Parts + WedgeParts (about 10 MB, so not committed;
#                             built only with --t2p)
#   <car>.blocks.drive.rbxmx  Blockify car rigged to drive: Insert from File, press Play, get in, drive
#   <car>.drive.rbxmx         SecP car rigged to drive; drop the MeshParts from <car>.secp_meshes.glb into it
#   <car>.anim.rbxmx          SecP car rigged with Motor6Ds for the Animation Editor
# Every output is checked for z-fighting at the end.
set -euo pipefail
cd "$(dirname "$0")"
SCULTA=${SCULTA:-../../target/release/sculta}
TOOLS=../../tools/roblox
T2P=0
[[ "${1:-}" == "--t2p" ]] && T2P=1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

checks=()
for car in supercar sedan classic; do
  "$SCULTA" eval --strict --critique --scene --out "$tmp/$car.glb" "$car.sculta" | grep -E '^(OK|ERR)|lint' | grep -v FLOATING_SHELL
  # native-part converters read the exact export; DeZfight is for the MeshPart model
  python3 "$TOOLS/secp.py" "$tmp/$car.glb" "$car.secp.rbxmx" --meshes "$car.secp_meshes.glb"
  python3 "$TOOLS/secp.py" "$tmp/$car.glb" "$car.allparts.rbxmx" --meshes "$car.allparts_meshes.glb" --max-panels 5000
  [[ $T2P == 1 ]] && python3 "$TOOLS/t2p.py" "$tmp/$car.glb" "$car.t2p.rbxmx"
  python3 "$TOOLS/dezfight.py" "$tmp/$car.glb" "$car.glb"
  python3 "$TOOLS/texture.py" "$car.glb" "$car.textured.glb"
  python3 "$TOOLS/blockify.py" "$car.glb" "$car.blocks.rbxmx"
  # rigs (rig.py checks every joint it writes); the supercar has scissor doors
  doors=swing
  [[ $car == supercar ]] && doors=scissor
  python3 "$TOOLS/rig.py" "$car.blocks.rbxmx" "$car.blocks.drive.rbxmx" --doors $doors
  python3 "$TOOLS/rig.py" "$car.secp.rbxmx" "$car.drive.rbxmx" --meshes "$car.secp_meshes.glb" --doors $doors
  python3 "$TOOLS/rig.py" "$car.secp.rbxmx" "$car.anim.rbxmx" --mode animate --meshes "$car.secp_meshes.glb" --doors $doors
done

python3 "$TOOLS/check_zfight.py" --strict supercar.glb sedan.glb classic.glb \
  supercar.textured.glb sedan.textured.glb classic.textured.glb
for car in supercar sedan classic; do
  python3 "$TOOLS/check_zfight.py" "$car.blocks.rbxmx"
  for kind in secp allparts; do
    meshes=()
    [[ -f "$car.${kind}_meshes.glb" ]] && meshes=(--meshes "$car.${kind}_meshes.glb")
    python3 "$TOOLS/check_zfight.py" "$car.$kind.rbxmx" "${meshes[@]}"
  done
  [[ $T2P == 1 ]] && python3 "$TOOLS/check_zfight.py" "$car.t2p.rbxmx"
done
echo "all outputs built and z-fight free"
