#!/bin/bash
# usage: render.sh SRC OUT [SECONDS]   (SECONDS renders a short preview)
set -euo pipefail
SRC=$1 OUT=$2
D=$(cd "$(dirname "$0")" && pwd)
CUTS=$(cat "$D/cuts.txt")
# Grade only the footage band, then lay it back over the untouched frame.
GRADE="crop=1920:770:0:110,
  eq=contrast=1.08:saturation=1.22:gamma=0.97,
  curves=all='0/0 0.12/0.09 0.5/0.52 0.88/0.92 1/1',
  colorbalance=rs=-0.03:bs=0.05:rh=0.05:bh=-0.04,
  split[b][g];[g]gblur=sigma=18,curves=all='0/0 0.6/0.1 1/0.6'[glow];
  [b][glow]blend=all_mode=screen:all_opacity=0.35,
  unsharp=5:5:0.7:5:5:0,
  vignette=angle=PI/5,
  noise=alls=2:allf=t"
"${PYTHON:-python3}" -I "$D/animate.py" "$SRC" "$CUTS" ${3:+"$3"} | \
ffmpeg -y -v error -stats -f rawvideo -pix_fmt bgr24 -s 1920x1080 -r 25 -i - -i "$SRC" \
  -filter_complex "[0:v]split[base][src];[src]$GRADE[fg];[base][fg]overlay=0:110:shortest=1,format=yuv420p[v]" \
  -map "[v]" -map 1:a -c:a copy -c:v libx264 -preset slow -crf 17 -profile:v high -tune film \
  -movflags +faststart -shortest "$OUT"
