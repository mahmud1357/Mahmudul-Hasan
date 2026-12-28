#!/bin/sh
# usage: mix.sh VOICE.wav SFX.wav VIDEO_NOAUDIO.mp4 OUT.mp4
set -e
V="$1"; S="$2"; IN="$3"; OUT="$4"
J=$(ffmpeg -hide_banner -i "$V" -af loudnorm=I=-17:TP=-2.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$J" | sed -n "s/.*\"$1\" : \"\(.*\)\".*/\1/p"; }
LN="loudnorm=I=-17:TP=-2.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true"
ffmpeg -v error -y -i "$IN" -i "$V" -i "$S" -filter_complex \
  "[1:a]aresample=48000,$LN,aresample=48000,pan=stereo|c0=c0|c1=c0[v];[2:a]aresample=48000[s];[v][s]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.891:level=false,aresample=48000[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart "$OUT"
