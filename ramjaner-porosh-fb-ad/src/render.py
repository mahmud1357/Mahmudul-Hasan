"""Render the ad: `render.py preview t1 t2 ...` writes PNG stills; `render.py video OUT.mp4` renders all frames."""
import json, os, subprocess, sys
from multiprocessing import Pool

from lib import FPS, W, H, WORK
import timeline as tl

def preview(times):
    scenes = tl.build()
    os.makedirs(f'{WORK}/preview', exist_ok=True)
    for t in times:
        tl.frame(scenes, float(t)).save(f'{WORK}/preview/t{float(t):06.2f}.png')

def chunk(args):
    i, a, b = args
    scenes = tl.build()
    out = f'{WORK}/chunks/c{i:03d}.mp4'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'slow', '-crf', '16',
                          '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                          '-color_range', 'tv', '-x264-params', 'keyint=60', out], stdin=subprocess.PIPE)
    for f in range(a, b):
        p.stdin.write(tl.frame(scenes, f / FPS).tobytes())
    p.stdin.close(); p.wait()
    return out

def video(n_jobs=16):
    os.makedirs(f'{WORK}/chunks', exist_ok=True)
    scenes = tl.build()
    json.dump(tl.SFX, open(f'{WORK}/sfx_events.json', 'w'))
    step = -(-tl.NF // n_jobs)
    jobs = [(i, a, min(a + step, tl.NF)) for i, a in enumerate(range(0, tl.NF, step))]
    with Pool(n_jobs) as pool:
        outs = pool.map(chunk, jobs)
    with open(f'{WORK}/chunks/list.txt', 'w') as f:
        f.writelines(f"file '{o}'\n" for o in outs)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{WORK}/chunks/list.txt', '-c', 'copy',
                    f'{WORK}/video_noaudio.mp4'], check=True)

def srt(path):
    """Captions as displayed: the supplied SRT's words, regrouped into on-screen pages with refined timing."""
    ts = lambda x: f'{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(round(x % 1 * 1000)) % 1000:03d}'
    with open(path, 'w', encoding='utf-8') as f:
        for i, p in enumerate(tl.PAGES, 1):
            f.write(f"{i}\n{ts(max(0, p['s']))} --> {ts(min(p['e'], tl.DUR))}\n{' '.join(w['w'] for w in p['words'])}\n\n")

if __name__ == '__main__':
    if sys.argv[1] == 'preview':
        preview(sys.argv[2:])
    elif sys.argv[1] == 'srt':
        srt(sys.argv[2])
    elif sys.argv[1] == 'events':
        tl.build(); json.dump(tl.SFX, open(f'{WORK}/sfx_events.json', 'w')); print(len(tl.SFX), 'events')
    else:
        video(int(sys.argv[2]) if len(sys.argv) > 2 else 16)
