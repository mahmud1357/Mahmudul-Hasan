"""Prepare intermediates: footage frame ranges, keyed money animation, logo badge cutout."""
import glob, json, os, subprocess, sys
import cv2, numpy as np
from PIL import Image

SRC, WORK, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
FOOT = os.path.join(SRC, '03_Main_Footage_and_Images')
CLIPS = {'A': glob.glob(f'{FOOT}/AQMS*.mp4')[0], 'B': sorted(glob.glob(f'{FOOT}/AQNGv*.mp4'))[0]}
# (clip, start s, duration s) — every footage range the edit uses
RANGES = [('B', 51.25, 4.7), ('A', 2.5, 4.0), ('B', 45.25, 3.9),
          ('A', 36.3, 2.3), ('A', 14.0, 6.6), ('B', 123.0, 2.97)]
TRACK = {'B_51.25', 'B_123.00'}   # close-ups that get face-tracked reframing
HAAR = os.path.join(os.environ.get('PROJ', '/home/murmur/proj'), 'models', 'haar_face.xml')

def extract():
    for c, s, d in RANGES:
        dst = f'{WORK}/frames/{c}_{s:.2f}'
        if os.path.isdir(dst):
            continue
        os.makedirs(dst)
        subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(s), '-i', CLIPS[c], '-t', str(d), '-vf', 'fps=30',
                        '-q:v', '2', f'{dst}/%04d.jpg'], check=True)
        if os.path.basename(dst) in TRACK:
            track(dst)

def track(dst):
    """Largest face per frame (ignoring footage A's picture-in-picture inset), gap-filled and smoothed."""
    det = cv2.CascadeClassifier(os.environ.get('HAAR', HAAR))
    pts = []
    for f in sorted(glob.glob(f'{dst}/*.jpg')):
        g = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2GRAY)
        faces = [r for r in det.detectMultiScale(g, 1.1, 6, minSize=(60, 60)) if r[0] > 430]
        pts.append(max(faces, key=lambda r: r[2])[:3].tolist() if faces else None)
    idx = [i for i, p in enumerate(pts) if p]
    arr = np.array([[np.interp(i, idx, [pts[j][k] for j in idx]) for k in range(3)] for i in range(len(pts))])
    k = 21
    pad = np.pad(arr, ((k // 2, k // 2), (0, 0)), mode='edge')
    sm = np.stack([np.convolve(pad[:, c], np.ones(k) / k, 'valid') for c in range(3)], 1)
    track = [{'x': float(x + w / 2), 'y': float(y + w / 2), 'w': float(w)} for x, y, w in sm]
    json.dump(track, open(f'{dst}/track.json', 'w'))

def key_money():
    """Green-dominance key with soft edges and spill suppression -> RGBA PNGs in WORK/money (cached once complete)."""
    dst = f'{WORK}/money'
    if os.path.isdir(dst):
        return
    src = glob.glob(f'{SRC}/04_Green_Screen_Money/*.mp4')[0]
    tmp = dst + '.partial'
    os.makedirs(tmp, exist_ok=True)
    cap = cv2.VideoCapture(src)
    i = 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        f = fr.astype(np.float32)
        b, g, r = f[..., 0], f[..., 1], f[..., 2]
        d = g - np.maximum(r, b)                       # bg ~110, notes <= ~0
        a = 1 - np.clip((d - 18) / (70 - 18), 0, 1)
        a = cv2.GaussianBlur(a, (3, 3), 0)
        a = np.clip((a - 0.04) / 0.92, 0, 1)            # choke stray fringe
        g2 = np.minimum(g, np.maximum(r, b) * 1.0 + 4)  # despill
        out = np.dstack([r, g2, b, a * 255]).clip(0, 255).astype(np.uint8)
        Image.fromarray(out, 'RGBA').save(f'{tmp}/{i:04d}.png')
        i += 1
    os.rename(tmp, dst)

def export_money():
    """ProRes 4444 (alpha) deliverable of the keyed money animation; skipped only if it already exists."""
    mov = f'{OUT}/Money_Animation_Keyed_Alpha_ProRes4444.mov'
    if os.path.exists(mov):
        return
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '30000/1001', '-i', f'{WORK}/money/%04d.png', '-c:v', 'prores_ks',
                    '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-vendor', 'apl0', mov + '.tmp.mov'], check=True)
    os.rename(mov + '.tmp.mov', mov)

def logo():
    """Circular cut of the round badge (design untouched; only the square brown backing removed)."""
    p = glob.glob(f'{SRC}/05_Brand_Assets/939068022*.jpg')[0]
    im = Image.open(p).convert('RGB')
    S = 4
    big = im.resize((im.width * S, im.height * S), Image.LANCZOS)
    yy, xx = np.mgrid[:big.height, :big.width]
    r = np.hypot(yy - 262 * S, xx - 262 * S)
    a = np.clip((216 * S - r) / (2 * S), 0, 1) * 255
    rgba = np.dstack([np.array(big), a.astype(np.uint8)])
    c = 262 * S; R = 218 * S
    Image.fromarray(rgba, 'RGBA').crop((c - R, c - R, c + R, c + R)).resize((872, 872), Image.LANCZOS).save(f'{WORK}/logo_badge.png')

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    extract()
    key_money()
    export_money()
    logo()
