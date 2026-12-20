#!/bin/sh
# Tile the PNG stills in $1 (up to 12) into a 3x4 contact sheet at $2, each labelled with its file name.
# Labels are burned per file (image2 path metadata is not reliably exported across ffmpeg builds).
set -e
tmp=$(mktemp -d "${TMPDIR:-/tmp}/sheet.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
for f in "$1"/s*.png; do
  ffmpeg -v error -y -i "$f" \
    -vf "scale=480:-1,drawtext=text='$(basename "$f" .png)':x=4:y=4:fontsize=18:fontcolor=yellow:box=1:boxcolor=black" \
    "$tmp/$(basename "$f")"
done
ffmpeg -v error -y -pattern_type glob -i "$tmp/s*.png" -vf "tile=3x4" -frames:v 1 "$2"
