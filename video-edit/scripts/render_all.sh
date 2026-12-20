#!/bin/sh
# Render all frames in parallel chunks, then concatenate into work/video_noaudio.mp4.
set -e
N=1920; J=${J:-12}; STEP=$(( (N + J - 1) / J ))
mkdir -p work/chunks && rm -f work/chunks/*
i=0; while [ $((i * STEP)) -lt $N ]; do
  a=$((i * STEP)); b=$((a + STEP)); [ $b -gt $N ] && b=$N
  echo "$a $b work/chunks/c$(printf %02d $i).mp4"; i=$((i + 1))
done | xargs -P "$J" -L 1 sh -c '.venv/bin/python -I scripts/render.py frames "$0" "$1" "$2"'
ls work/chunks/c*.mp4 | sed "s|^work/chunks/|file '|; s|$|'|" > work/chunks/list.txt
ffmpeg -v error -y -f concat -safe 0 -i work/chunks/list.txt -c copy work/video_noaudio.mp4
