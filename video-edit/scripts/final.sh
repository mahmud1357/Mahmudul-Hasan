#!/bin/sh
# Mux rendered picture with voice (main video), ducked music bed and SFX; grade + encode final MP4.
set -e
OUT=${1:-output/CoursePointBD_Claude_AI_Creative_Studio_edit.mp4}
mkdir -p "$(dirname "$OUT")"
ffmpeg -v error -y \
  -i work/video_noaudio.mp4 -i main/main.mp4 -i work/audio/music.wav -i work/audio/sfx_track.wav \
  -filter_complex "
    [1:a]aresample=44100,highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=5:release=120:makeup=2,apad=whole_dur=76.8,asplit=2[voice][key];
    [2:a]volume=-10dB[mus];
    [mus][key]sidechaincompress=threshold=0.03:ratio=4:attack=30:release=450[musd];
    [voice][musd][3:a]amix=inputs=3:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a];
    [0:v]eq=contrast=1.035:saturation=1.07,unsharp=5:5:0.35,format=yuv420p[v]" \
  -map "[v]" -map "[a]" -c:v libx264 -preset slow -crf 16 -profile:v high -r 25 \
  -c:a aac -b:a 192k -movflags +faststart -t 76.8 "$OUT"
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate -of compact "$OUT"
