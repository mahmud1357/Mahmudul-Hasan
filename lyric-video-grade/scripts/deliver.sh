#!/bin/bash
# Two-pass re-encode of the CRF master to ~89 MB (same bitrate as the source
# video) so it fits upload limits. Audio is stream-copied.
# usage: deliver.sh MASTER OUT
set -euo pipefail
V="-vf hqdn3d=1.5:1.5:4:4 -c:v libx264 -preset slow -tune film -b:v 2000k -maxrate 4000k -bufsize 8000k -passlogfile x264"
ffmpeg -y -v error -i "$1" $V -pass 1 -an -f null /dev/null
ffmpeg -y -v error -i "$1" -map 0:v -map 0:a $V -pass 2 -c:a copy -movflags +faststart "$2"
rm -f x264-0.log x264-0.log.mbtree
