#!/usr/bin/env bash
# Compiles each tests/*_test.lx together with the plugin sources it needs and runs it on Lua 5.4.
# Needs: a LuaX checkout (LUAX_DIR, default ../rattle-LuaX), gcc and liblua5.4.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); src="$here/../src"
LUAX_DIR=${LUAX_DIR:-$here/../../../../rattle-LuaX}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
(cd "$LUAX_DIR/luax" && cargo build -q --release 2>/dev/null) || exit 2
gcc -O1 -o "$tmp/host" "$LUAX_DIR/luau/tests/host.c" /usr/lib/x86_64-linux-gnu/liblua5.4.so.0 || exit 2
lx="$LUAX_DIR/luax/target/release/luax"
pass=0; fail=0
for t in "$here"/*_test.lx; do
  n=$(basename "$t" _test.lx)
  # a test uses geom.lx plus <name>.lx when that file exists
  files=("$src/geom.lx"); [ "$n" != geom ] && [ -f "$src/$n.lx" ] && files+=("$src/$n.lx")
  extra=$(sed -n 's#^// uses: ##p' "$t" | head -1)
  for e in $extra; do files+=("$src/$e.lx"); done
  if ! "$lx" build "${files[@]}" "$t" --target lua54 -o "$tmp/$n.lua" 2>"$tmp/$n.err"; then
    echo "FAIL $n (compile): $(head -5 "$tmp/$n.err")"; fail=$((fail+1)); continue; fi
  if out=$("$tmp/host" "$tmp/$n.lua" 2>&1); then echo "ok   $n: $(echo "$out" | tail -1)"; pass=$((pass+1))
  else echo "FAIL $n (run): $out" | head -6; fail=$((fail+1)); fi
done
echo "$pass passed, $fail failed"; [ $fail -eq 0 ]
