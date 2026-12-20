#!/usr/bin/env python3
"""Add motion-graphics camera moves to the footage band of a lyric video.

Only rows [Y0, Y1) are animated; the black top bar and the lyric band below
are copied byte-for-byte. Writes raw bgr24 frames to stdout.
usage: animate.py SRC "t1 t2 ..." [SECONDS]   (shot boundaries; optional length)
"""
import subprocess, sys, math, numpy as np, cv2

src, cuts = sys.argv[1], [float(c) for c in sys.argv[2].split()]
limit = sys.argv[3:4] and ["-t", sys.argv[3]]
W, H, FPS, Y0, Y1 = 1920, 1080, 25, 110, 880
RH = Y1 - Y0
FRAME = W * H * 3

# Keyframes at every boundary; values alternate so motion is continuous but
# changes direction on each new shot.
ZOOM = [1.07, 1.17, 1.10, 1.19]
PANX = [-0.7, 0.6, 0.8, -0.6, 0.0, -0.8]
PANY = [0.3, -0.4, 0.0, 0.4, -0.3]
ROT = [-0.45, 0.4, -0.3, 0.5]
knots = [0.0] + cuts + [1e9]
keys = [(ZOOM[i % 4], PANX[i % 6], PANY[i % 5], ROT[i % 4]) for i in range(len(knots))]

def ease(u):
    # Half linear, half sine ease: smooth but never fully stops at a cut.
    return 0.5 * u + 0.5 * (0.5 - 0.5 * math.cos(math.pi * u))

def camera(t):
    i = max(j for j, k in enumerate(knots) if k <= t)
    a, b = knots[i], min(knots[i + 1], knots[i] + 8.0)
    u = ease(min(1.0, (t - a) / max(b - a, 1e-6)))
    z, x, y, r = (p + (q - p) * u for p, q in zip(keys[i], keys[i + 1]))
    # Gentle punch-in centred on each transition.
    near = min((abs(t - c) for c in cuts), default=9)
    z += 0.035 * math.exp(-(near / 0.35) ** 2)
    if t < 1.2:  # opening reveal
        z += 0.18 * (1 - ease(t / 1.2)) ** 2
    return z, x, y, r, near

def leak(t, near, idx):
    """Warm light sweep across the frame around a transition (0..1 strength)."""
    s = math.exp(-(near / 0.45) ** 2)
    if s < 0.02:
        return None
    gw, gh = 192, 77
    xs = np.linspace(0, 1, gw)[None, :]
    ys = np.linspace(0, 1, gh)[:, None]
    side = 1 if idx % 2 else -1
    cx = 0.5 + side * 0.6 * math.tanh((t - cuts[idx]) / 0.5)
    g = np.exp(-(((xs - cx) / 0.28) ** 2 + ((ys - 0.35) / 0.6) ** 2))
    col = np.array([150, 205, 255], np.float32) / 255  # warm amber in BGR
    img = g[..., None] * col * s * 0.42
    return cv2.resize(img.astype(np.float32), (W, RH), interpolation=cv2.INTER_CUBIC)

dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, *limit, "-an", "-f", "rawvideo",
                        "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
out = sys.stdout.buffer
n = 0
while len(buf := dec.stdout.read(FRAME)) == FRAME:
    t = n / FPS
    frame = np.frombuffer(buf, np.uint8).reshape(H, W, 3).copy()
    region = frame[Y0:Y1]
    z, px, py, rot, near = camera(t)
    # Keep pan inside the zoom margin, leaving room for rotation.
    mx = max(0.0, (z - 1) * W / 2 - 20)
    my = max(0.0, (z - 1) * RH / 2 - 26)
    M = cv2.getRotationMatrix2D((W / 2, RH / 2), rot, z)
    M[0, 2] += px * mx
    M[1, 2] += py * my
    moved = cv2.warpAffine(region, M, (W, RH), flags=cv2.INTER_LANCZOS4,
                           borderMode=cv2.BORDER_REFLECT)
    if cuts:
        idx = min(range(len(cuts)), key=lambda j: abs(t - cuts[j]))
        light = leak(t, near, idx)
        if light is not None:  # screen blend
            f = moved.astype(np.float32) / 255
            moved = ((1 - (1 - f) * (1 - light)) * 255).clip(0, 255).astype(np.uint8)
    frame[Y0:Y1] = moved
    out.write(frame.tobytes())
    n += 1
if dec.wait():
    sys.exit(f"decoder failed with status {dec.returncode}")
