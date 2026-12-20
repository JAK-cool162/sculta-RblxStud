#!/usr/bin/env bash
# Rebuild every car: Sculta script -> GLB -> DeZfight -> z-fight check.
set -euo pipefail
cd "$(dirname "$0")"
SCULTA=${SCULTA:-../../target/release/sculta}
for car in supercar sedan classic; do
  "$SCULTA" eval --strict --critique --scene --out "$car.glb" "$car.sculta" | grep -E '^(OK|ERR)|lint' | grep -v FLOATING_SHELL
  python3 dezfight.py "$car.glb" "$car.glb"
done
python3 check_zfight.py supercar.glb sedan.glb classic.glb
