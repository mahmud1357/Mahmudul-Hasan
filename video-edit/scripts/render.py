"""Render the edited ad: presenter + B-roll shots with transitions, kinetic typography and price animation.

Usage (from video-project/):
  python scripts/render.py prep             # cut B-roll segments to raw 960x540@25 files
  python scripts/render.py frames A B OUT   # render frames [A, B) to OUT (x264 chunk)
  python scripts/render.py sfx OUT.json     # dump the sound-effect cue list
  python scripts/render.py still DIR T...   # render single frames (for checks)
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(__file__))
from gfx import *  # noqa: E402,F401,F403
from elements import *  # noqa: E402,F401,F403
import elements  # noqa: E402

DUR = 76.8
NFRAMES = int(DUR * FPS)
MAIN = "main/main.mp4"
MAIN_FRAMES = 1882
RAW = "work/broll"
TR = 0.28  # transition length (s)
LEAD = 0.2  # B-roll pre-roll so transitions have frames to blend


# ---------------------------------------------------------------- sources
class Src:
    def __init__(self, name, clip, t_in, dur, vf="scale=960:540:flags=lanczos"):
        self.name, self.clip, self.t_in, self.dur, self.vf = name, clip, t_in, dur, vf
        self.path = f"{RAW}/{name}.rgb"
        self._mm = None

    def prep(self):
        if os.path.exists(self.path):
            return
        ss = max(0.0, self.t_in - LEAD)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{ss:.3f}", "-i", f"footage/{self.clip}.mp4",
                        "-t", f"{self.dur + 2 * LEAD + 0.3:.3f}", "-an", "-vf", f"fps={FPS},{self.vf},setsar=1",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", self.path], check=True)

    def frame(self, local):
        """local = seconds since the source's in-point (may be slightly negative during transitions)."""
        if self._mm is None:
            n = os.path.getsize(self.path) // (W * H * 3)
            self._mm = np.memmap(self.path, np.uint8, "r", shape=(n, H, W, 3))
        lead = min(LEAD, self.t_in)
        i = int(round((local + lead) * FPS))
        return np.asarray(self._mm[max(0, min(len(self._mm) - 1, i))])


C15 = "crop=960:540:60:100"
C9 = "crop=1024:576:128:72,scale=960:540:flags=lanczos"

SHOTS = [  # (start, kind, source or None, transition into this shot, ken-burns dir)
    (0.00, "P", None, None, 0),
    (2.05, "B", Src("c3", "clip3", 1.0, 1.0), "zoom", 1),
    (3.05, "B", Src("c14", "clip14", 1.5, 1.55), "whipL", -1),
    (4.60, "B", Src("c15a", "clip15", 8.2, 1.4, C15), "zoom", 1),
    (6.00, "B", Src("c12", "clip12", 3.0, 2.05), "whipR", -1),
    (8.05, "P", None, "zoom", 0),
    (15.20, "B", Src("c15b", "clip15", 28.3, 1.65, C15), "blurmix", 1),
    (16.85, "B", Src("c1", "clip1", 1.8, 2.0), "whipL", -1),
    (18.85, "B", Src("c15c", "clip15", 20.9, 2.05, C15), "zoom", 1),
    (20.90, "B", Src("c15d", "clip15", 23.4, 1.1, C15), "whipR", 1),
    (21.98, "B", Src("c10", "clip10", 0.8, 1.2), "zoom", -1),
    (23.15, "B", Src("c11", "clip11", 1.0, 1.6), "whipL", 1),
    (24.72, "P", None, "zoom", 0),
    (25.80, "LOGO", None, "blurmix", 0),
    (26.70, "B", Src("c5a", "clip5", 1.0, 1.2), "whipR", 1),
    (27.88, "B", Src("c8", "clip8", 2.0, 0.92), "zoom", -1),
    (28.78, "B", Src("c13", "clip13", 1.5, 1.75), "whipL", 1),
    (30.50, "P", None, "zoom", 0),
    (36.42, "B", Src("c15e", "clip15", 29.9, 4.6, C15), "blurmix", 1),
    (41.00, "P", None, "zoom", 0),
    (45.22, "B", Src("c5b", "clip5", 6.0, 2.3), "whipL", -1),
    (47.50, "P", None, "zoom", 0),
    (50.62, "B", Src("c7", "clip7", 3.0, 1.0), "whipR", 1),
    (51.62, "B", Src("c9", "clip9", 1.0, 1.7, C9), "whipL", -1),
    (53.30, "P", None, "zoom", 0),
    (70.70, "END", None, "zoom", 0),
]
PHONE_SRC = Src("c12p", "clip12", 6.0, 2.4)
ALL_SRC = [s[2] for s in SHOTS if s[2]] + [PHONE_SRC]

# presenter framing: (start, z0, z1, cx, cy) — punch-ins keep the face in frame
FACE_Y = 150
ZOOM = [
    (0.00, 1.00, 1.06, 480, 230),
    (8.05, 1.18, 1.22, 480, FACE_Y),
    (13.65, 1.04, 1.08, 480, 220),
    (24.72, 1.25, 1.28, 480, FACE_Y),
    (30.50, 1.10, 1.13, 600, 230),
    (41.00, 1.22, 1.24, 480, FACE_Y),
    (43.78, 1.05, 1.07, 480, 230),
    (47.50, 1.15, 1.18, 480, FACE_Y + 20),
    (53.30, 1.02, 1.04, 480, 230),
    (54.88, 1.08, 1.16, 480, FACE_Y + 20),
    (61.02, 1.20, 1.22, 480, FACE_Y),
    (63.50, 1.04, 1.06, 480, 230),
    (67.08, 1.12, 1.15, 480, FACE_Y + 20),
]
PUNCH = 0.2


def zoom_at(t):
    k = max(i for i, z in enumerate(ZOOM) if z[0] <= t)
    t0, z0, z1, cx, cy = ZOOM[k]
    t_next = ZOOM[k + 1][0] if k + 1 < len(ZOOM) else DUR
    cur = (lerp(z0, z1, prog(t, t0, t_next - t0)), cx, cy)
    if k > 0 and t - t0 < PUNCH:
        pz, pcx, pcy = zoom_at(t0 - 1e-4)
        e = out_cubic((t - t0) / PUNCH)
        cur = (lerp(pz, cur[0], e), lerp(pcx, cx, e), lerp(pcy, cy, e))
    return cur


PRICE_FX = (59.30, 61.40)  # background blur/dim while the price card is up


def presenter(t, main_frame):
    z, cx, cy = zoom_at(t)
    arr = zoom_arr(main_frame, z, cx, cy)
    a0, a1 = PRICE_FX
    k = min(prog(t, a0, 0.3), 1 - prog(t, a1, 0.35))
    if k > 0:
        arr = gblur_arr(arr, 9 * k)
        arr = (arr.astype(np.float32) * (1 - 0.5 * k) + np.array([4, 10, 30]) * 0.5 * k).astype(np.uint8)
    return arr


# ---------------------------------------------------------------- synthetic shots
def radial_bg(c_in, c_out):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.clip(np.hypot((xx - W / 2) / (W * 0.62), (yy - H * 0.42) / (H * 0.75)), 0, 1)[..., None]
    return (np.array(c_in) * (1 - d) + np.array(c_out) * d).astype(np.uint8)


END_BG = radial_bg((22, 78, 190), (6, 18, 58))
LOGO_BG = radial_bg((255, 255, 255), (214, 232, 240))
rng = np.random.default_rng(3)
BOKEH = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(8, 38), rng.uniform(-14, 14), rng.uniform(-10, -3),
          rng.choice([0, 1]), rng.uniform(0.05, 0.16)) for _ in range(26)]


def end_shot(t):
    im = Image.fromarray(END_BG).convert("RGBA")
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    lt = t - 70.0
    for x, y, r, vx, vy, c, a in BOKEH:
        px, py = (x + vx * lt) % W, (y + vy * lt) % H
        col = (80, 240, 210) if c else (255, 255, 255)
        d.ellipse((px - r, py - r, px + r, py + r), fill=col + (int(255 * a),))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(4)))
    # light streak sweeping behind the card
    return np.asarray(im.convert("RGB"))


LOGO_SPR = None


def logo_shot(t):
    global LOGO_SPR
    if LOGO_SPR is None:
        L = elements.logo()
        LOGO_SPR = (elements.scaled(L["mark"], 250), elements.scaled(L["name"], 470), elements.scaled(L["tag"], 420))
    mark, name, tag = LOGO_SPR
    lt = t - 25.80 + 0.12
    cv = Image.fromarray(LOGO_BG).convert("RGBA")
    p = prog(lt, 0.0, 0.45)
    place(cv, mark, W / 2, 200, max(0.05, out_back(p, 1.8)) * lerp(1.0, 1.04, prog(lt, 0, 1.2)), min(1, p * 3), 0, (1 - out_cubic(p)) * -40)
    pn = prog(lt, 0.25, 0.4)
    if pn > 0:
        place(cv, wipe(name, out_cubic(pn)) if pn < 1 else name, W / 2, 365, 1, 1)
    pt = prog(lt, 0.5, 0.35)
    if pt > 0:
        place(cv, tag, W / 2, 418, 1, pt)
    if 0.3 < lt < 1.1:
        place(cv, shine(mark, prog(lt, 0.3, 0.7)), W / 2, 200, lerp(1.0, 1.04, prog(lt, 0, 1.2)), 0.8)
    return np.asarray(cv.convert("RGB"))


# ---------------------------------------------------------------- base video
def shot_frame(k, t, main_frame):
    t0, kind, src, _, kb = SHOTS[k]
    if kind == "P":
        return presenter(t, main_frame)
    if kind == "END":
        return end_shot(t)
    if kind == "LOGO":
        return logo_shot(t)
    t1 = SHOTS[k + 1][0] if k + 1 < len(SHOTS) else DUR
    arr = src.frame(t - t0)
    p = prog(t, t0 - TR / 2, t1 - t0 + TR)
    z = lerp(1.02, 1.09, p) if kb > 0 else lerp(1.09, 1.02, p)
    return zoom_arr(arr, z, W / 2 + kb * 12 * (p - 0.5), H / 2)


def base_frame(t, main_frame):
    k = max(i for i, s in enumerate(SHOTS) if s[0] <= t)
    # find a boundary within TR/2
    for b in (k, k + 1):
        if 0 < b < len(SHOTS):
            tb, typ = SHOTS[b][0], SHOTS[b][3]
            if abs(t - tb) < TR / 2 and typ:
                p = (t - (tb - TR / 2)) / TR
                A, B = shot_frame(b - 1, t, main_frame), shot_frame(b, t, main_frame)
                return transition(typ, A, B, p)
    return shot_frame(k, t, main_frame)


def transition(typ, A, B, p):
    if typ == "zoom":
        if p < 0.5:
            q = in_cubic(p * 2)
            out = radial_blur(A, 1 + 0.35 * q, W / 2, H / 2, 0.12 * q)
        else:
            q = 1 - out_cubic((p - 0.5) * 2)
            out = radial_blur(B, 1 + 0.35 * q, W / 2, H / 2, 0.12 * q)
        m = clamp((p - 0.4) / 0.2)
        if 0 < m < 1:
            other = radial_blur(A, 1.35, W / 2, H / 2, 0.12) if p >= 0.5 else radial_blur(B, 1.35, W / 2, H / 2, 0.12)
            out = (out * (m if p >= 0.5 else 1 - m) + other * (1 - m if p >= 0.5 else m)).astype(np.uint8)
        return out
    if typ in ("whipL", "whipR"):
        e = in_out(p)
        strip = np.concatenate([A, B], 1) if typ == "whipL" else np.concatenate([B, A], 1)
        off = int(e * W) if typ == "whipL" else int((1 - e) * W)
        speed = math.sin(math.pi * p)
        strip = hblur(strip, 2 + 90 * speed)
        return np.ascontiguousarray(strip[:, off:off + W])
    if typ == "blurmix":
        r = 14 * math.sin(math.pi * p)
        e = in_out(p)
        return (gblur_arr(A, r) * (1 - e) + gblur_arr(B, r) * e).astype(np.uint8)
    return B if p >= 0.5 else A


# ---------------------------------------------------------------- overlay timeline
LEAD_S = dict(fk="hind_bold", size=30, fill=WHITE, shadow=0.9)
TRAIL_S = dict(fk="hind_bold", size=28, fill=(235, 240, 255), shadow=0.9)


def big(glow, size=58, fk="anek", grad=None, fill=WHITE, **kw):
    return dict(fk=fk, size=size, fill=fill, grad=grad, glow=glow, glow_r=kw.pop("glow_r", 8), glow_gain=kw.pop("glow_gain", 1.0), **kw)


G_GOLD = ((255, 248, 205), (255, 190, 45))
G_CYAN = ((240, 255, 255), (130, 225, 255))
G_MINT = ((235, 255, 245), (90, 235, 190))
G_ORNG = ((255, 236, 200), (255, 120, 40))

L1, L2, L3 = 402, 458, 506  # lead / headline / trailing baselines (lower third)


def build():
    elements.SFX.clear()
    E = []
    add = E.append
    for t0, t1 in [(0.3, 8.1), (8.0, 13.6), (13.6, 15.3), (15.1, 16.95), (19.5, 25.9), (28.7, 31.9), (34.2, 41.05),
                   (41.3, 54.95), (54.8, 59.4), (60.9, 70.75)]:
        add(Grad(t0, t1))

    # 0–8s  hook: AI → cinematic / cartoon / motion / ads
    add(Words([("আপনি", 0.40), ("কি", 0.72)], LEAD_S, L1, enter="rise", t_out=1.85))
    add(Words([("AI", 1.38), ("দিয়ে", 1.64)], big(CYAN, 66, grad=G_CYAN), L2, enter="zoom", t_out=1.88, sound=("sfx_pop", -13)))
    add(Words([("সিনেমাটিক", 2.08), ("ভিডিও", 2.58)], big((255, 160, 30), 64, grad=G_GOLD), L2 - 4, enter="blur", t_out=2.92))
    add(Words([("কার্টুন", 3.12), ("অ্যানিমেশন", 3.76)],
              dict(fk="baloo", size=62, fill=(255, 226, 60), stroke=4, stroke_fill=(90, 20, 120), shadow=0.8),
              L2 - 4, enter="pop", t_out=4.45, rot=3, sound=("sfx_pop", -10)))
    add(Words([("মোশন", 4.70), ("গ্রাফিক্স", 5.20)], big((40, 170, 255), 62, grad=G_CYAN), L2 - 4, enter="slide", t_out=5.85))
    add(Words([("কিংবা", 5.70)], LEAD_S, L1 - 8, enter="rise", t_out=7.95))
    add(Words([("প্রফেশনাল", 6.12), ("বিজ্ঞাপন", 6.76)], big(PINK, 60), L2 - 6, enter="blur", t_out=7.95))
    add(Words([("তৈরি", 7.20), ("করতে", 7.40), ("চান?", 7.70)], dict(TRAIL_S, fill=(255, 226, 60)), L3 + 4, enter="rise", t_out=7.95))
    sfx(6.76, "sfx_ding", -16)

    # 8–13.4  course intro
    add(Words([("তাহলে", 8.12), ("আপনার", 8.54), ("জন্য", 9.12), ("রয়েছে", 9.32)], LEAD_S, 338, enter="rise", t_out=13.35))
    add(BrandPill(9.76, 390, 13.35, suffix="-র"))
    add(Words([("Claude", 10.80), ("AI", 11.38), ("Creative", 11.74), ("Studio", 12.26)],
              dict(fk="poppins", size=40, fill=WHITE, glow=TEAL, glow_r=8, glow_gain=1.2), 450, enter="zoom", t_out=13.35, gap=0.25))
    sfx(10.80, "sfx_impact", -15)
    add(Pill("কোর্স", 12.60, 500, bg=(255, 196, 40, 255), style=dict(fk="anek", size=24, fill=NAVY, shadow=0), t_out=13.35))

    # 13.7–15.2  এই কোর্সে আপনি শিখবেন
    add(Words([("এই", 13.70), ("কোর্সে", 14.10), ("আপনি", 14.48)], LEAD_S, L1, enter="rise", t_out=15.08))
    add(Words([("শিখবেন", 14.80)], big((255, 150, 20), 70, grad=G_GOLD), L2 + 2, enter="zoom", t_out=15.08))
    sfx(14.80, "sfx_ding", -14)

    # 15.2–20.9  Claude AI → idea / script / prompt
    add(Words([("Claude", 15.26), ("AI", 15.70)], dict(fk="poppins", size=52, fill=WHITE, glow=CLAUDE, glow_r=10, glow_gain=1.5),
              L2 - 14, enter="blur", t_out=16.75))
    add(Words([("ব্যবহার", 16.02), ("করে", 16.56)], TRAIL_S, L3, enter="rise", t_out=16.75))
    add(Pill("ভিডিওর আইডিয়া", 16.86, 62, cx=36, align="l", bg=(110, 60, 230, 235), glow=PURPLE, t_out=20.75, enter="slide",
             icon=check_icon(30, (255, 196, 40))))
    add(Pill("স্ক্রিপ্ট", 17.94, 122, cx=36, align="l", bg=(16, 150, 125, 235), glow=MINT, t_out=20.8, enter="slide",
             icon=check_icon(30, (255, 196, 40))))
    add(Pill("প্রম্পট", 19.04, 182, cx=36, align="l", bg=(235, 100, 30, 235), glow=ORANGE, t_out=20.85, enter="slide",
             icon=check_icon(30, (255, 196, 40))))
    add(Words([("তৈরি", 19.68), ("করার", 20.12), ("পদ্ধতি", 20.36)], big(TEAL, 46, grad=G_MINT), L2 + 4, enter="rise", t_out=20.85))

    # 20.9–24.7  Google Flow → cinematic + cartoon
    add(Words([("Google", 21.22), ("Flow", 21.52)], dict(fk="poppins", size=50, fill=WHITE, glow=(66, 133, 244), glow_r=10, glow_gain=1.5),
              L2 - 14, enter="pop", t_out=21.92, sound=("sfx_pop", -13)))
    add(Words([("দিয়ে", 21.72)], TRAIL_S, L3, enter="rise", t_out=21.92))
    add(Words([("সিনেমাটিক", 22.06), ("ভিডিও", 22.64)], dict(fk="anek_wide", size=54, fill=WHITE, glow=(255, 170, 60), glow_r=12, glow_gain=1.0),
              L2 - 4, enter="wipe", t_out=23.08))
    add(Words([("ও", 22.96)], LEAD_S, L1 - 6, enter="rise", t_out=23.08))
    add(Words([("কার্টুন", 23.24), ("অ্যানিমেশন", 23.68)],
              dict(fk="baloo", size=58, fill=WHITE, stroke=4, stroke_fill=(16, 120, 100), shadow=0.8), L2 - 4, enter="drop", t_out=24.62,
              rot=-2, sound=("sfx_pop", -11)))
    add(Words([("তৈরি", 24.18)], dict(TRAIL_S, fill=(255, 226, 60)), L3 + 2, enter="rise", t_out=24.62))

    # 24.7–30.5  skills checklist accumulates across shots
    items = [("মোশন গ্রাফিক্স", 24.80), ("লোগো ইন্ট্রো", 25.86), ("প্রোমো ভিডিও", 26.74), ("প্রোডাক্টের ডিজাইন", 27.92),
             ("ব্র্যান্ডিং করার কৌশল", 29.30)]
    for i, (txt, tt) in enumerate(items):
        add(Pill(txt, tt, 48 + i * 54, cx=30, align="l", bg=(8, 26, 70, 225), outline=(80, 230, 200, 200), glow=TEAL,
                 style=dict(fk="anek_semi", size=26, fill=WHITE, shadow=0), icon=check_icon(28, TEAL), enter="slide",
                 t_out=30.30 + i * 0.04))
    add(Words([("মোশন", 24.80), ("গ্রাফিক্স", 25.26)], big(CYAN, 62, grad=G_CYAN), L2, enter="zoom", t_out=25.7))
    add(Words([("এবং", 28.82)], LEAD_S, L1, enter="rise", t_out=30.32))
    add(Words([("ব্র্যান্ডিং", 29.30)], big((255, 140, 30), 64, grad=G_ORNG), L2, enter="blur", t_out=30.32))
    add(Words([("করার", 29.82), ("কৌশল", 30.08)], TRAIL_S, L3 + 2, enter="rise", t_out=30.4))

    # 30.5–36.4  Facebook / YouTube / Reels → ads (phone mockup)
    px = 600 - (600 - 480) * 1.10  # presenter centre after re-framing ≈ 348
    add(Words([("এছাড়াও", 30.56), ("শিখবেন", 31.54)], big(TEAL, 46, grad=G_MINT), L2 + 6, cx=px, enter="rise", t_out=31.86))
    for (kind, label, tt), dx in zip([("fb", "ফেসবুক", 31.94), ("yt", "ইউটিউব", 32.84), ("rl", "রিলস", 33.54)], (-130, 0, 130)):
        add(Icon(platform_icon(kind, 70), tt, px + dx, 405, 34.2))
        add(Words([(label, tt + 0.08)], dict(fk="anek_semi", size=24, fill=WHITE, shadow=0.9), 470, cx=px + dx, enter="rise", t_out=34.2))
    add(Phone(PHONE_SRC, 34.36, 36.3, 770, 275))
    add(Words([("আকর্ষণীয়", 34.36)], big(PINK, 50, grad=((255, 235, 245), (255, 120, 190))), L2 - 12, cx=px, enter="blur", t_out=36.3))
    add(Words([("ভিডিও", 35.26), ("বিজ্ঞাপন", 35.60), ("তৈরি", 36.04)], dict(LEAD_S, size=32), L3, cx=px, enter="rise", t_out=36.3))

    # 36.4–41  CapCut editing → final video ready
    add(Words([("CapCut", 36.48)], dict(fk="poppins", size=48, fill=WHITE, stroke=3, stroke_fill=(0, 0, 0), glow=(255, 255, 255), glow_r=8, glow_gain=0.6),
              L2 - 72, enter="pop", t_out=38.5, sound=("sfx_pop", -12)))
    add(Words([("দিয়ে", 37.28), ("ভিডিও", 37.64), ("এডিট", 37.98)], big(CYAN, 54), L2, enter="blur", t_out=38.5))
    add(Pill("ফাইনাল ভিডিও প্রস্তুত", 38.64, L2 - 20, bg=(20, 150, 80, 240), glow=(80, 255, 140), icon=check_icon(36, WHITE, (20, 150, 80)),
             style=dict(fk="anek", size=36, fill=WHITE, shadow=0), t_out=40.85, sound=("sfx_whoosh_soft", -10)))
    sfx(39.74, "sfx_ding", -13)
    add(Words([("করার", 40.24), ("পদ্ধতি", 40.52)], TRAIL_S, L3 + 6, enter="rise", t_out=40.85))

    # 41–45.2  beginners welcome, step by step
    add(Words([("আপনি", 41.50), ("নতুন", 42.22), ("হলেও", 42.64)], LEAD_S, L1, enter="rise", t_out=43.68))
    add(Words([("সমস্যা", 42.98), ("নেই!", 43.60)], big((60, 230, 120), 64, grad=((235, 255, 235), (120, 240, 120))), L2, enter="pop", t_out=43.7))
    sfx(43.0, "sfx_ding", -15)
    add(Words([("ধাপে", 43.80), ("ধাপে", 44.50), ("শিখে", 44.66)], big(TEAL, 54, grad=G_MINT), L1 + 8, enter="drop", t_out=45.1))
    add(Steps([43.80, 44.15, 44.50], 478, 45.1))

    # 45.2–50.6  start your creative work / skills
    add(Words([("নিজের", 45.30)], LEAD_S, L1, enter="rise", t_out=47.4))
    add(Words([("সৃজনশীল", 45.76), ("কাজ", 46.28)], big((255, 150, 20), 62, grad=G_GOLD), L2, enter="blur", t_out=47.4))
    add(Words([("শুরু", 46.58), ("করতে", 46.88), ("পারবেন", 47.18)], TRAIL_S, L3 + 4, enter="rise", t_out=47.4))
    add(Words([("আর", 47.58), ("এসব", 48.32)], LEAD_S, L1, enter="rise", t_out=50.5))
    add(Words([("দক্ষতা", 48.78)], big(CYAN, 70, grad=G_CYAN), L2, enter="zoom", t_out=50.5))
    add(Words([("কাজে", 49.32), ("লাগাতে", 49.70), ("পারবেন", 50.00)], TRAIL_S, L3 + 6, enter="rise", t_out=50.5))

    # 50.6–54.8  three uses, numbered
    for n, col, words, t_out, glow in [("১", TEAL, [("কনটেন্ট", 50.70), ("তৈরি", 51.32)], 51.55, MINT),
                                       ("২", ORANGE, [("নিজের", 51.68), ("ব্যবসার", 52.10), ("প্রচার", 53.06)], 53.25, ORANGE),
                                       ("৩", PURPLE, [("ফ্রিল্যান্সিংয়ের", 53.74), ("কাজে", 54.32)], 54.8, PURPLE)]:
        w = Words(words, big(glow, 50), L2, cx=W / 2 + 30, enter="slide", t_out=t_out)
        add(w)
        add(Icon(num_icon(n, 52, col), words[0][1] - 0.04, W / 2 + 30 - w.width / 2 - 46, L2 - 4, t_out))
    add(Words([("কিংবা", 53.36)], LEAD_S, L1 - 4, enter="rise", t_out=54.8))

    # 54.9–61.5  best part → price
    add(Words([("সবচেয়ে", 54.90), ("ভালো", 55.62), ("বিষয়", 55.90), ("হলো", 56.24)],
              dict(fk="galada", size=56, fill=(255, 220, 90), glow=(255, 120, 0), glow_r=8, glow_gain=1.0), L2 - 10, enter="wipe", t_out=56.42))
    add(Words([("এই", 56.46), ("সম্পূর্ণ", 57.00), ("কোর্সটি", 57.46), ("করতে", 57.90)], LEAD_S, L1 + 4, enter="rise", t_out=59.25))
    add(Words([("আপনার", 58.26), ("প্রয়োজন", 58.72), ("হবে", 59.08)], big(TEAL, 46, grad=G_MINT), L2 + 4, enter="blur", t_out=59.25))
    sfx(57.92, "sfx_riser", -12)
    add(Price(59.38, 59.82, 60.22, 61.45))
    add(Badge(61.55, 66.95))

    # 61–67  CTA + course card
    add(Words([("তাই", 61.04), ("আর", 61.40), ("দেরি", 61.74), ("না", 62.00), ("করে", 62.18)], LEAD_S, L1, enter="rise", t_out=63.45))
    add(Words([("আজই", 62.40), ("ভর্তি", 62.80), ("হয়ে", 63.20), ("যান", 63.42)], big(RED, 62, grad=G_ORNG), L2, enter="pop", t_out=63.5,
              sound=("sfx_pop", -14)))
    add(GlassCard(63.54, 64.90, 66.42, 66.95))

    # 67–70.7  visit the website
    add(Words([("ভর্তি", 67.10), ("হতে", 67.52), ("এখনই", 67.82), ("ভিজিট", 68.36), ("করুন", 68.72)],
              dict(fk="anek", size=40, fill=WHITE, shadow=0.9, glow=(30, 120, 255), glow_r=8, glow_gain=0.9), 370, enter="rise", t_out=70.55))
    add(UrlBar(68.40, 69.00, 69.96, 70.12, 70.55, cy=440))

    # 70.7–76.8  end card
    add(EndCard(70.80, 71.94, 73.22, 74.70, DUR))

    # transition whooshes
    for t0, kind, _, typ, _ in SHOTS[1:]:
        name = "sfx_whoosh_soft" if typ == "blurmix" else "sfx_whoosh"
        sfx(t0 - 0.2, name, -11 if typ == "blurmix" else -9)
    # presenter punch-ins
    for z in ZOOM[1:]:
        if not any(abs(z[0] - s[0]) < 0.05 for s in SHOTS):
            sfx(z[0] - 0.08, "sfx_whoosh_soft", -16)
    return E


# ---------------------------------------------------------------- main
def main_reader(start):
    p = subprocess.Popen(["ffmpeg", "-v", "quiet", "-ss", f"{start / FPS:.3f}", "-i", MAIN, "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    last = None
    while True:
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            break
        last = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        yield last
    while True:
        yield last


def render_frame(n, E, main_frame):
    t = n / FPS
    base = base_frame(t, main_frame)
    cv = Image.fromarray(base).convert("RGBA")
    for e in E:
        if e.active(t):
            e.draw(cv, t)
    out = np.asarray(cv.convert("RGB"))
    fo = prog(t, DUR - 0.6, 0.6)
    if fo > 0:
        out = (out * (1 - fo)).astype(np.uint8)
    return out


def cmd_frames(a, b, out):
    E = build()
    reader = main_reader(min(a, MAIN_FRAMES - 1))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "10", "-pix_fmt", "yuv444p", out],
                           stdin=subprocess.PIPE)
    for n in range(a, b):
        mf = next(reader)
        enc.stdin.write(render_frame(n, E, mf).tobytes())
    enc.stdin.close()
    if enc.wait():
        raise subprocess.CalledProcessError(enc.returncode, enc.args)


def cmd_still(times, out_dir):
    """Render single frames at the given times into out_dir/sTT.TT.png."""
    E = build()
    for t in times:
        n = int(round(t * FPS))
        mf = next(main_reader(min(n, MAIN_FRAMES - 1)))
        Image.fromarray(render_frame(n, E, mf)).save(f"{out_dir}/s{t:05.2f}.png")


if __name__ == "__main__":
    os.makedirs(RAW, exist_ok=True)
    cmd = sys.argv[1]
    if cmd == "prep":
        for s in ALL_SRC:
            s.prep()
    elif cmd == "frames":
        cmd_frames(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    elif cmd == "still":
        cmd_still([float(x) for x in sys.argv[3:]], sys.argv[2])
    elif cmd == "sfx":
        build()
        json.dump(elements.SFX, open(sys.argv[2], "w"))
