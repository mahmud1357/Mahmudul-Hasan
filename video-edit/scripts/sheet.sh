#!/bin/sh
# Tile the PNG stills in $1 (up to 12) into a labelled 3x4 contact sheet at $2.
ffmpeg -v error -y -pattern_type glob -i "$1/s*.png" \
  -vf "scale=480:-1,drawtext=text='%{metadata\:lavf.image2dec.source_basename}':x=4:y=4:fontsize=18:fontcolor=yellow:box=1:boxcolor=black,tile=3x4" \
  -frames:v 1 "$2"
