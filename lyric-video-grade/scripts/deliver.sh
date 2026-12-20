#!/bin/bash
# Two-pass re-encode of the CRF master to ~89 MB (same bitrate as the source
# video) so it fits upload limits. Only the footage band is denoised; the
# lyric band and audio pass through untouched.
# usage: deliver.sh MASTER OUT
set -euo pipefail
LOG=$(mktemp -d)
trap 'rm -rf "$LOG"' EXIT
V=(-filter_complex "[0:v]split[base][src];[src]crop=1920:770:0:110,hqdn3d=1.5:1.5:4:4[fg];[base][fg]overlay=0:110[v]"
   -map "[v]" -c:v libx264 -preset slow -tune film -b:v 2000k -maxrate 4000k -bufsize 8000k -passlogfile "$LOG/x264")
ffmpeg -y -v error -i "$1" "${V[@]}" -pass 1 -an -f null /dev/null
ffmpeg -y -v error -i "$1" "${V[@]}" -map 0:a -pass 2 -c:a copy -movflags +faststart "$2"
