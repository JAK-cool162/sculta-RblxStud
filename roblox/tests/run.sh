#!/usr/bin/env bash
# Exports a model with sculta-roblox, compiles roblox/loader.lx with LuaX, and runs the loader against
# a fake Roblox host. Needs: cargo, gcc, liblua5.4, and a LuaX checkout (LUAX_DIR, default ../rattle-LuaX).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../.." && pwd)
LUAX_DIR=${LUAX_DIR:-$root/../rattle-LuaX}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
(cd "$root" && cargo build -q --release -p sculta-roblox)
(cd "$LUAX_DIR/luax" && cargo build -q --release)
gcc -O1 -o "$tmp/host" "$LUAX_DIR/luax/../luau/tests/host.c" /usr/lib/x86_64-linux-gnu/liblua5.4.so.0
for model in "$here/model.sculta" "$root/roblox/examples/buggy.sculta" "$root/roblox/examples/house.sculta" "$root/roblox/cars/sedan.sculta" "$root/roblox/cars/classic.sculta" "$root/roblox/cars/supercar.sculta"; do
  "$root/target/release/sculta-roblox" "$model" --luau "$tmp/Model.luau" --obj "$tmp/model.obj" --rbxmx "$tmp/Parts.rbxmx" --ground
  "$LUAX_DIR/luax/target/release/luax" build "$LUAX_DIR/luax/lib/roblox.lx" "$root/roblox/loader.lx" --lib --target lua54 -o "$tmp/loader.lua"
  {
    cat "$here/fake_roblox.lua"
    echo "local data = (function()"; sed 's/^--!strict//' "$tmp/Model.luau"; echo "end)()"
    echo "local Loader = (function()"; cat "$tmp/loader.lua"; echo "end)()"
    echo "local expect = { objv = $(grep -c '^v ' "$tmp/model.obj"), objf = $(grep -c '^f ' "$tmp/model.obj") }"
    cat "$here/check.lua"
  } > "$tmp/all.lua"
  "$tmp/host" "$tmp/all.lua"

done
