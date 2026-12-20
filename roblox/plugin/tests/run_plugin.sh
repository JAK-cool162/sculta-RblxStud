#!/usr/bin/env bash
# Builds the whole plugin (LuaX + host.luau) for Lua 5.4 and runs tests/plugin_test.lua against the fake Studio.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); src="$here/../src"
LUAX_DIR=${LUAX_DIR:-$here/../../../../rattle-LuaX}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
(cd "$LUAX_DIR/luax" && cargo build -q --release 2>/dev/null)
gcc -O1 -o "$tmp/host" "$LUAX_DIR/luau/tests/host.c" /usr/lib/x86_64-linux-gnu/liblua5.4.so.0
"$LUAX_DIR/luax/target/release/luax" build "$src"/{geom,decylinder,notclip,dezfight,camshow,lump,tree,studio,plugin}.lx --target lua54 -o "$tmp/body.lua"
{
  cat "$here/fake_studio.lua"
  echo "SculptHost = (function()"; sed 's/^--!nonstrict//' "$src/host.luau"; echo "end)()"
  echo "do"; cat "$tmp/body.lua"; echo "end"
  cat "$here/plugin_test.lua"
} > "$tmp/all.lua"
"$tmp/host" "$tmp/all.lua"
