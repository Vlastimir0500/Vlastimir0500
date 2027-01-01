#!/usr/bin/env bash
# cloud_render.sh SCENE FRAME...   Renders the listed frames headless on the CPU, one retry loop per job. Frames land in out/SCENE.
set -u
scene=$1; shift; out=out/$scene; in=render/cache/input; mkdir -p "$out"
[ "$scene" = land ] && [ ! -f terrain.npy ] && python3 render/unpack_terrain.py "$in/terrain.xz" terrain.npy
good() { python3 - "$1" "$2" <<'P'
import sys
from PIL import Image
try:
    with Image.open(sys.argv[1]) as i: i.load(); ok = i.size == ((1280, 460) if sys.argv[2] == "land" else (600, 300))
except Exception: ok = False
sys.exit(not ok)
P
}
for attempt in 1 2 3; do
  left=0
  for f in "$@"; do
    p=$(printf '%s/%04d.png' "$out" "$f"); good "$p" "$scene" 2>/dev/null && continue
    rm -f "$p"; t=$SECONDS
    if [ "$scene" = land ]; then a=(-P render/landscape.py -- terrain.npy "$in/black_hole.png" "$out" "$f" $((f + 1)) 1 --samples 32)
    else a=(-P render/models.py -- "$scene" "$out" "$f" $((f + 1)) 1 --samples 28 --brain "$in/brain.npz"); fi
    timeout 1500 "$BLENDER" -b --factory-startup "${a[@]}" > blender.log 2>&1
    if good "$p" "$scene"; then echo "$scene $f ok $((SECONDS - t)) s"; else echo "::warning::$scene $f failed on attempt $attempt"; tail -15 blender.log; left=1; fi
  done
  [ $left = 0 ] && exit 0
done
exit 1
