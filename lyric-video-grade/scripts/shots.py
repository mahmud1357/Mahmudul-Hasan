#!/usr/bin/env python3
"""Find shot boundaries (hard cuts and dissolves) in the footage region."""
import subprocess, sys, numpy as np
src = sys.argv[1]
W, H = 96, 40
p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-an", "-vf",
    f"crop=1920:770:0:110,scale={W}:{H},format=gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
frames = []
while (b := p.stdout.read(W * H)) and len(b) == W * H:
    frames.append(np.frombuffer(b, np.uint8).astype(np.float32))
f = np.array(frames)
# Long-baseline difference catches dissolves that per-frame diffs miss.
k = 12
d = np.r_[np.zeros(k), np.abs(f[k:] - f[:-k]).mean(1)]
fps = 25
peaks = []
for i in range(k, len(d) - k):
    if d[i] == d[i - k:i + k + 1].max() and d[i] > 18:
        t = (i - k / 2) / fps
        if not peaks or t - peaks[-1] > 1.5:
            peaks.append(round(t, 2))
print(" ".join(map(str, peaks)))
