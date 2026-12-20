#!/usr/bin/env bash
# Grows four trees with the plugin's own code and writes them as a Sculta scene (roblox/examples/trees.sculta plus one
# .obj canopy per tree), then exports the scene for Roblox: block Parts for trunks, MeshParts for canopies.
# Needs a LuaX checkout (LUAX_DIR) and a release build of sculta and sculta-roblox.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../../.." && pwd)
LUAX_DIR=${LUAX_DIR:-$root/../rattle-LuaX}
out="$root/roblox/examples"; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
(cd "$LUAX_DIR/luax" && cargo build -q --release 2>/dev/null)
gcc -O1 -o "$tmp/host" "$LUAX_DIR/luau/tests/host.c" /usr/lib/x86_64-linux-gnu/liblua5.4.so.0
"$LUAX_DIR/luax/target/release/luax" build "$here/../src"/{geom,lump,tree}.lx "$here/trees_sculta.lx" --target lua54 -o "$tmp/t.lua"
"$tmp/host" "$tmp/t.lua" > "$tmp/raw.txt"
python3 - "$tmp/raw.txt" "$out" <<'PY'
import sys
raw, out = sys.argv[1], sys.argv[2]
cur = None; objs = {}; lines = []
for ln in open(raw):
    if ln.startswith("#M "): cur = ln.split()[1]; objs[cur] = []
    elif ln.startswith("#v "): objs[cur].append("v " + ln[3:].strip())
    elif ln.startswith("#f "): objs[cur].append("f " + ln[3:].strip())
    else: lines.append(ln.rstrip("\n"))
cols = {"oak": "(0.2,0.5,0.15)", "pine": "(0.12,0.38,0.2)", "birch": "(0.55,0.75,0.22)", "acacia": "(0.45,0.62,0.2)"}
lines.append("flat()")
for name, body in objs.items():
    open(f"{out}/trees_{name}.obj", "w").write("\n".join(body) + "\n")
    sp = name.split("_")[0]
    lines.append(f'canopy_{name} = load("trees_{name}.obj") | mat("leaf", color={cols[sp]}, roughness=0.8)')
open(f"{out}/trees.sculta", "w").write("\n".join(lines) + "\n")
PY
cd "$out"
"$root/target/release/sculta" eval --scene --no-strict --render out/trees_preview.png --view iso --size 1100 trees.sculta | head -2
"$root/target/release/sculta-roblox" trees.sculta --luau out/Trees.luau --obj out/trees.obj --rbxmx out/trees_parts.rbxmx --ground
