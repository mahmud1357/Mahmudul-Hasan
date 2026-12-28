"""The edit: scenes, kinetic type, overlays and subtitle track, all timed from the voice-over.

Every element registers its sound effects in SFX at construction, so picture and sound share one source of truth.
"""
import functools, glob, math
import numpy as np
from PIL import Image, ImageDraw

from lib import *
from timing import parse_srt, detect_silences, words_from, pages

AUD = f'{SRC}/01_Audio_and_Subtitles'
SRT = glob.glob(f'{AUD}/*.srt')[0]
WAV = glob.glob(f'{AUD}/*.wav')[0]
WORDS = words_from(parse_srt(SRT), detect_silences(WAV))
PAGES = pages(WORDS)
DUR = 68.16
NF = round(DUR * FPS)
PHONE = '01886131541'

SFX = []   # (time, kind, gain_db, pan)

def sfx(t, kind, gain=0.0, pan=0.0):
    SFX.append((round(t, 3), kind, gain, pan))

def wt(word, after=0.0):
    """Start time of the first spoken `word` at/after `after` (punctuation-insensitive)."""
    for w in WORDS:
        if w['w'].strip('।?,') == word and w['s'] >= after - 0.05:
            return w['s']
    raise KeyError(word)

# ---------------------------------------------------------------- styles
STYLES = {
    'lead': dict(kind='semi', size=52, fill=CREAM, shadow=0.7),
    'big': dict(kind='head', size=108, grad=GOLD_GRAD, stroke=4, stroke_fill=BROWN_D, shadow=0.6),
    'bigw': dict(kind='head', size=108, fill=WHITE, stroke=4, stroke_fill=BROWN_D, shadow=0.6),
    'lead_dark': dict(kind='semi', size=50, fill=BROWN, shadow=0),
    'big_dark': dict(kind='head', size=112, fill=INK, shadow=0.18),
    'big_red': dict(kind='head', size=112, fill=RED, shadow=0.18),
    'big_cream': dict(kind='head', size=108, grad=GOLD_GRAD, stroke=5, stroke_fill=BROWN_D, shadow=0.35),
}

def style(name, **kw):
    d = dict(STYLES[name]); d.update(kw)
    return d

def tspr(text, st):
    st = dict(st)
    return text_sprite(text, st.pop('kind'), st.pop('size'), fill=st.pop('fill', WHITE), grad=tuple(map(tuple, st.pop('grad'))) if st.get('grad') else None,
                       stroke=st.pop('stroke', 0), stroke_fill=st.pop('stroke_fill', BROWN_D), shadow=st.pop('shadow', 0.55),
                       glow=st.pop('glow', None))

# ---------------------------------------------------------------- elements
class El:
    t0, t1 = 0.0, 1e9
    def draw(self, cv, t): ...

class Fn(El):
    def __init__(self, f, t0=0, t1=1e9):
        self.f, self.t0, self.t1 = f, t0, t1
    def draw(self, cv, t):
        self.f(cv, t)

class Line(El):
    """A line of kinetic type; each word animates in at its own (spoken) time."""
    def __init__(self, words, cx, cy, times, st='big', anim='pop', t_out=None, max_w=960, snd='pop', gain=0.0, **kw):
        self.st = style(st, **kw) if isinstance(st, str) else st
        self.words = words
        times = times if isinstance(times, (list, tuple)) else [times + 0.07 * i for i in range(len(words))]
        self.times = list(times)
        self.anim, self.t_out = anim, t_out
        self.spr = [tspr(w, self.st) for w in words]
        sp = font(self.st['kind'], self.st['size']).getlength(' ') * 1.6
        total = sum(s.adv for s in self.spr) + sp * (len(words) - 1)
        self.k = min(1.0, max_w / total)
        x = cx - total * self.k / 2
        self.xs = []
        for s in self.spr:
            self.xs.append(x); x += (s.adv + sp) * self.k
        self.size = self.st['size'] * self.k
        self.base = cy + self.size * 0.34
        self.t0, self.t1 = min(self.times), (t_out or 1e9)
        if snd:
            sfx(self.times[0], snd, gain)
            if anim == 'pop':
                for a, b in zip(self.times, self.times[1:]):
                    if b - a > 0.15:
                        sfx(b, 'tick', gain - 4)

    def draw(self, cv, t):
        if t < self.t0 or t > self.t1:
            return
        out = prog(t, self.t1 - 0.22, 0.22) if self.t_out else 0.0
        for s, x, ti in zip(self.spr, self.xs, self.times):
            p = prog(t, ti, 0.38)
            if p <= 0:
                continue
            a = clamp(p * 4) * (1 - out)
            cx = x + s.adv * self.k / 2
            cy = self.base - self.size * 0.33
            anchor = (s.ox + s.adv / 2, s.oy - self.st['size'] * 0.33)
            if self.anim == 'pop':
                sc = self.k * (0.45 + 0.55 * ease_out_back(p)) * (1 - 0.12 * out)
                put(cv, s, cx, cy - 18 * out, scale=sc, alpha=a, anchor=anchor)
            elif self.anim == 'rise':
                q = ease_out_expo(p)
                top, bot = self.base - self.size * 1.15, self.base + self.size * 0.5
                put(cv, s, cx, cy + (1 - q) * self.size * 1.2 - 18 * out, scale=self.k, alpha=a, anchor=anchor, clip=(0, int(top), W, int(bot)))
            elif self.anim == 'slide':
                q = ease_out_cubic(p)
                put(cv, s, cx + (1 - q) * 160, cy - 18 * out, scale=self.k, alpha=a, anchor=anchor, blur_x=(1 - q) * 50)

class Pill(El):
    """Rounded label that unrolls from its centre, then reveals its text."""
    def __init__(self, text, cx, cy, t0, t_out=None, bg=RED, fg=WHITE, size=50, kind='bold', ico=None, border=None, snd='swish', gain=0.0, blink=False):
        self.txt = text_sprite(text, kind, size, fill=fg, shadow=0)
        self.ico = icon(ico, int(size * 1.0), fg) if ico else None
        iw = int(size * 1.15) if ico else 0
        self.w = int(self.txt.adv + iw + size * 1.2)
        self.h = int(size * 1.55)
        self.bg, self.border = bg, border
        self.cx, self.cy, self.t0, self.t1, self.iw, self.size, self.blink = cx, cy, t0, (t_out or 1e9), iw, size, blink
        self.t_out = t_out
        if snd:
            sfx(t0, snd, gain)

    @functools.lru_cache(64)
    def _bg(self, w):
        return rrect(max(w, self.h), self.h, self.h // 2, self.bg, border=self.border, bw=3 if self.border else 0, shadow=0.35)

    def draw(self, cv, t):
        if t < self.t0 or t > self.t1:
            return
        p = prog(t, self.t0, 0.42)
        out = prog(t, self.t1 - 0.2, 0.2) if self.t_out else 0.0
        a = (1 - out)
        w = int(lerp(self.h, self.w, ease_out_expo(p)))
        put(cv, self._bg(w // 8 * 8 + 8), self.cx, self.cy - 14 * out, alpha=a * clamp(p * 5))
        ta = clamp((p - 0.35) / 0.4) * a
        x0 = self.cx - (self.txt.adv + self.iw) / 2
        if self.ico:
            ia = ta * (0.35 + 0.65 * (math.sin(t * 9) > -0.3) if self.blink else 1)
            put(cv, self.ico, x0 + self.size * 0.5, self.cy - 14 * out, alpha=ia, anchor=(self.ico.ox + self.ico.adv / 2, self.ico.oy - self.size * 0.5))
        put(cv, self.txt, x0 + self.iw + self.txt.adv / 2, self.cy - 14 * out + self.size * 0.33, alpha=ta,
            anchor=(self.txt.ox + self.txt.adv / 2, self.txt.oy))

class Spr(El):
    """Generic sprite with pop/rise/drop/fade entrance, gentle float, and fade-out."""
    def __init__(self, spr, x, y, t0, t_out=None, anim='pop', scale=1.0, rot=0.0, float_amp=6, snd=None, gain=0.0, d=0.5):
        self.s = spr if isinstance(spr, Sprite) else Sprite(spr)
        self.x, self.y, self.t0, self.t1, self.anim, self.sc, self.rot, self.fa, self.d = x, y, t0, (t_out or 1e9), anim, scale, rot, float_amp, d
        self.t_out = t_out
        if snd:
            sfx(t0, snd, gain)

    def pose(self, t):
        p = prog(t, self.t0, self.d)
        out = prog(t, self.t1 - 0.22, 0.22) if self.t_out else 0.0
        x, y, sc, a, r = self.x, self.y + self.fa * math.sin((t - self.t0) * 2.2), self.sc, clamp(p * 4) * (1 - out), self.rot
        if self.anim == 'pop':
            sc *= 0.3 + 0.7 * ease_out_back(p)
        elif self.anim == 'rise':
            y += (1 - ease_out_cubic(p)) * 140
        elif self.anim == 'drop':
            y -= (1 - ease_out_back(p, 2.4)) * 160
        elif self.anim == 'spin':
            sc *= 0.3 + 0.7 * ease_out_back(p)
            r += (1 - ease_out_cubic(p)) * -25
        elif self.anim == 'left':
            x -= (1 - ease_out_cubic(p)) * 1100
        elif self.anim == 'right':
            x += (1 - ease_out_cubic(p)) * 1100
        sc *= 1 - 0.1 * out
        return x, y, sc, a, r

    def draw(self, cv, t):
        if t < self.t0 or t > self.t1:
            return
        x, y, sc, a, r = self.pose(t)
        put(cv, self.s, x, y, scale=sc, alpha=a, rot=r)

class Group(El):
    """Children drawn onto an offscreen layer that is then animated as one unit (cards, panels)."""
    def __init__(self, size, children, x, y, t0, t_out=None, anim='rise', snd='swish', gain=0.0, d=0.5, float_amp=0):
        self.size, self.children = size, children
        self.sp = Spr(Image.new('RGBA', size), x, y, t0, t_out, anim, snd=snd, gain=gain, d=d, float_amp=float_amp)
        self.t0, self.t1 = t0, self.sp.t1

    def draw(self, cv, t):
        if t < self.t0 or t > self.t1:
            return
        lay = Image.new('RGBA', self.size)
        for c in self.children:
            c.draw(lay, t)
        x, y, sc, a, r = self.sp.pose(t)
        put(cv, lay, x, y, scale=sc, alpha=a, rot=r)

# ---------------------------------------------------------------- plates
def plate_footage(key, start, cx, z0=1.0, z1=1.1, cy=360, punch=0.0, pre=0.2):
    def f(cv, t):
        lt = t - start + pre
        z = lerp(z0, z1, ease_in_out(clamp((t - start) / 4.0)))
        if punch:
            z *= 1 + punch * (1 - ease_out_expo(clamp((t - start) / 0.7)))
        cv.paste(Image.fromarray(grade(footage_frame(key, lt, cx, cy, z))))
        cv.alpha_composite(shade())
    return Fn(f)

def plate_photo(name, start, end, a, b, shade_on=True):
    """Ken Burns over a still: a,b = (cx, cy, crop_height) in source pixels."""
    img = photo(name)
    def f(cv, t):
        p = ease_in_out(clamp((t - start) / (end - start)))
        cx, cy, ch = (lerp(a[i], b[i], p) for i in range(3))
        cv.paste(Image.fromarray(grade(crop45(img, cx, cy, ch))))
        if shade_on:
            cv.alpha_composite(shade())
    return Fn(f)

# ---------------------------------------------------------------- graphics helpers
@functools.lru_cache(None)
def logo_img():
    return Image.open(f'{WORK}/logo_badge.png')

@functools.lru_cache(None)
def logo(size):
    return logo_img().resize((size, size), Image.LANCZOS)

@functools.lru_cache(None)
def dashed_ring(d, color=GOLD, n=36, wdt=5):
    ss = 3
    im = Image.new('RGBA', (d * ss, d * ss))
    dr = ImageDraw.Draw(im)
    for k in range(n):
        a0 = k * 360 / n
        dr.arc([wdt * ss, wdt * ss, (d - wdt) * ss, (d - wdt) * ss], a0, a0 + 360 / n * 0.55, fill=color + (255,), width=wdt * ss)
    return im.resize((d, d), Image.LANCZOS)

@functools.lru_cache(None)
def medal(n, d=150):
    """Gold medal with ribbon and Bengali ordinal."""
    im = Image.new('RGBA', (d, int(d * 1.45)))
    dr = ImageDraw.Draw(im)
    cx, top = d / 2, int(d * 0.45)
    dr.polygon([(cx - d * 0.34, 0), (cx - d * 0.08, 0), (cx + d * 0.12, top + 10), (cx - d * 0.12, top + 10)], fill=RED)
    dr.polygon([(cx + d * 0.08, 0), (cx + d * 0.34, 0), (cx + d * 0.12, top + 10), (cx - d * 0.12, top + 10)], fill=(150, 20, 26))
    disc = circle(d, GOLD, ring=GOLD_D, rw=int(d * 0.07)).im
    im.alpha_composite(disc, (0, top))
    inner = circle(int(d * 0.72), GOLD_L, ring=GOLD, rw=4).im
    im.alpha_composite(inner, (int(d * 0.14), top + int(d * 0.14)))
    num = text_sprite('১২৩'[n - 1], 'head', int(d * 0.55), fill=BROWN, shadow=0)
    put(im, num, cx, top + d / 2 + d * 0.2, anchor=(num.ox + num.adv / 2, num.oy))
    return Sprite(im)

@functools.lru_cache(None)
def badge(text, d=150, bg=GOLD, fg=BROWN_D):
    im = circle(d, bg, ring=GOLD_D, rw=6).im.copy()
    s = text_sprite(text, 'head', int(d * 0.42), fill=fg, shadow=0)
    put(im, s, d / 2, d / 2 + d * 0.15, anchor=(s.ox + s.adv / 2, s.oy))
    return Sprite(im)

@functools.lru_cache(None)
def icon_disc(cp, d, bg, fg=WHITE, ring=None):
    im = circle(d, bg, ring=ring, rw=5 if ring else 0).im.copy()
    s = icon(cp, int(d * 0.56), fg)
    put(im, s, d / 2, d / 2, anchor=(s.ox + s.adv / 2, s.oy - d * 0.28))
    return Sprite(im)

def title_move(line, t_move, t_out, y1=212, s1=0.52):
    """Kinetic title that lands centre-frame, then glides up and shrinks to make room (logo reveal)."""
    def f(cv, t):
        if t > t_out:
            return
        lay = Image.new('RGBA', (W, H))
        line.draw(lay, t)
        m = ease_in_out(prog(t, t_move - 0.25, 0.55))
        put(cv, lay, 540, lerp(640, y1, m), scale=lerp(1, s1, m), alpha=1 - prog(t, t_out - 0.22, 0.22), anchor=(540, 640))
    return f

def spark_burst(t0, x, y, n=36, color=GOLD_L, seed=3, dist=420, life=1.1):
    rng = np.random.default_rng(seed)
    parts = [(rng.uniform(0, 2 * math.pi), rng.uniform(0.45, 1.0) * dist, rng.uniform(8, 26)) for _ in range(n)]
    def f(cv, t):
        p = (t - t0) / life
        if not 0 < p < 1:
            return
        for ang, dd, s in parts:
            r = ease_out_expo(p) * dd
            put(cv, glow_dot(int(s * 2), color), x + r * math.cos(ang), y + r * math.sin(ang), alpha=(1 - p) ** 1.5)
    return Fn(f, t0, t0 + life)

def confetti(t0, life=2.2, n=70, seed=11):
    rng = np.random.default_rng(seed)
    cols = [GOLD, RED, GREEN, (64, 132, 230), GOLD_L, BROWN_L]
    parts = [(rng.uniform(40, W - 40), rng.uniform(-300, -20), rng.uniform(260, 520), rng.uniform(-60, 60), rng.uniform(0, 360),
              rng.uniform(-400, 400), cols[rng.integers(len(cols))], rng.uniform(12, 22)) for _ in range(n)]
    pieces = {}
    def f(cv, t):
        dt = t - t0
        if not 0 < dt < life:
            return
        a = 1 - smooth(life - 0.5, life, dt)
        for x, y, vy, vx, r0, vr, c, s in parts:
            key = (c, int(s))
            if key not in pieces:
                im = Image.new('RGBA', (int(s), int(s * 0.55)), c + (255,)); pieces[key] = im
            put(cv, pieces[key], x + vx * dt + 18 * math.sin(dt * 5 + r0), y + vy * dt + 60 * dt * dt, rot=r0 + vr * dt, alpha=a)
    return Fn(f, t0, t0 + life)

def phone_screen_footage(key, start, sw, sh, cx=625):
    """Fill a phone screen (sw x sh) with a crop of footage (no distortion)."""
    d = sorted(glob.glob(f'{WORK}/frames/{key}/*.jpg'))
    def get(t):
        i = int(clamp(round((t - start + 0.2) * FPS * 0.8), 0, min(len(d) - 1, 72)))  # 80% speed: ends before A@16.5s dissolve
        img = np.asarray(Image.open(d[i]).convert('RGB'))
        ch = 720; cw = ch * sw / sh
        x0 = clamp(cx - cw / 2, 0, 1280 - cw)
        return Image.fromarray(grade_small(img[:, int(x0):int(x0 + cw)])).resize((sw, sh), Image.BICUBIC)
    return get

def grade_small(rgb):
    luts = np.clip(np.clip(0.5 + (np.arange(256) / 255 - 0.5) * 1.08, 0, 1) ** 0.97 * 255 * np.array([[1.025], [1.0], [0.96]]), 0, 255).astype(np.uint8)
    return np.dstack([luts[i][rgb[..., i]] for i in range(3)])

@functools.lru_cache(None)
def phone_frame(sw, sh):
    bez = 16
    fw, fh = sw + 2 * bez, sh + 2 * bez
    body = rrect(fw, fh, 64, (18, 14, 12), border=(70, 60, 52), bw=3, shadow=0.6)
    mask = Image.new('L', (sw * 3, sh * 3)); ImageDraw.Draw(mask).rounded_rectangle([0, 0, sw * 3 - 1, sh * 3 - 1], 150, fill=255)
    return body, mask.resize((sw, sh), Image.LANCZOS)

class Phone(El):
    """Phone mock-up: camera recording UI, then a chat sending the recorded video to the number."""
    def __init__(self, x, y, t0, t_switch, t_send, t_tick, t_out, sw=420, sh=780):
        self.x, self.y, self.t0, self.t1 = x, y, t0, t_out
        self.sw, self.sh, self.ts, self.tsend, self.ttick = sw, sh, t_switch, t_send, t_tick
        self.cam = phone_screen_footage('A_14.00', t0, sw, sh)
        self.thumb = None
        sfx(t0, 'whoosh_up', -2); sfx(t0 + 0.45, 'beep', -6); sfx(t_switch, 'swish', -3); sfx(t_send, 'send', 0); sfx(t_tick, 'click', -2)

    def cam_ui(self, scr, t):
        lt = t - self.t0
        d = ImageDraw.Draw(scr)
        sw, sh = self.sw, self.sh
        L, c = 34, (255, 255, 255, 230)
        for (x, y, dx, dy) in [(24, 90, 1, 1), (sw - 24, 90, -1, 1), (24, sh - 150, 1, -1), (sw - 24, sh - 150, -1, -1)]:
            d.line([(x, y), (x + dx * L, y)], fill=c, width=4); d.line([(x, y), (x, y + dy * L)], fill=c, width=4)
        put(scr, rrect(170, 46, 23, (0, 0, 0, 120)), sw / 2, 52)
        if (lt * 2) % 2 < 1.3:
            put(scr, circle(16, (235, 40, 40)), sw / 2 - 58, 52)
        secs = max(0, int(lt - 0.45))
        s = text_sprite(f'REC  00:{secs:02d}', 'nums', 22, fill=WHITE, shadow=0)
        put(scr, s, sw / 2 + 12, 52 + 8, anchor=(s.ox + s.adv / 2, s.oy))
        put(scr, circle(92, (255, 255, 255, 60), ring=WHITE, rw=6), sw / 2, sh - 80)
        put(scr, rrect(34, 34, 8, (235, 40, 40)), sw / 2, sh - 80)

    def chat(self, t):
        sw, sh = self.sw, self.sh
        scr = Image.new('RGBA', (sw, sh), (236, 229, 216, 255))
        pat = pattern_layer(BROWN, 0.05)
        scr.alpha_composite(pat.crop((0, 0, sw, sh)))
        hd = Image.new('RGBA', (sw, 118), (16, 112, 92, 255))
        scr.alpha_composite(hd)
        put(scr, Sprite(logo(64)), 52, 72)
        n = text_sprite(PHONE, 'numb', 26, fill=WHITE, shadow=0)
        put(scr, n, 96, 70, anchor=(n.ox, n.oy))
        l = text_sprite('WhatsApp', 'nums', 18, fill=(200, 240, 225), shadow=0)
        put(scr, l, 96, 98, anchor=(l.ox, l.oy))
        if self.thumb is None:
            self.thumb = self.cam(self.ts - 0.3).resize((220, 300), Image.BICUBIC)
        p = prog(t, self.tsend, 0.45)
        if p > 0:
            bw, bh = 244, 336
            b = rrect(bw, bh, 18, (217, 253, 211)).im.copy()
            th = self.thumb.copy().convert('RGBA')
            m = Image.new('L', th.size); ImageDraw.Draw(m).rounded_rectangle([0, 0, th.width - 1, th.height - 1], 12, fill=255)
            th.putalpha(m)
            b.alpha_composite(th, (b.width // 2 - 110, b.height // 2 - 160))
            put(b, icon_disc(0xe037, 70, (0, 0, 0, 140)), b.width / 2, b.height / 2 - 10)
            if t >= self.ttick:
                tk = icon(0xe877, 26, (52, 152, 230))
                put(b, tk, b.width - 34, b.height - 22, anchor=(tk.ox + tk.adv / 2, tk.oy - 13))
            y = lerp(sh + 200, sh - 230, ease_out_back(p, 1.2))
            put(scr, b, sw - bw / 2 - 18, y, alpha=clamp(p * 3))
        return scr

    def draw(self, cv, t):
        if t < self.t0 - 0.2 or t > self.t1:
            return
        sw, sh = self.sw, self.sh
        cam = self.cam(t).convert('RGBA')
        self.cam_ui(cam, t)
        q = ease_in_out(prog(t, self.ts, 0.4))
        if q > 0:
            scr = Image.new('RGBA', (sw, sh))
            scr.alpha_composite(cam.crop((int(sw * q), 0, sw, sh)), (0, 0)) if q < 1 else None
            ch = self.chat(t)
            off = int(sw * (1 - q))
            if off < sw:
                scr.alpha_composite(ch.crop((0, 0, sw - off, sh)), (off, 0))
        else:
            scr = cam
        body, mask = phone_frame(sw, sh)
        ph = body.im.copy()
        scr.putalpha(Image.fromarray(np.minimum(np.asarray(scr.getchannel('A')), np.asarray(mask))))
        bx = (ph.width - sw) // 2; by = (ph.height - sh) // 2
        ph.alpha_composite(scr, (bx, by))
        put(ph, rrect(120, 30, 15, (10, 8, 8)), ph.width / 2, by + 26)
        p = prog(t, self.t0, 0.55)
        out = prog(t, self.t1 - 0.25, 0.25)
        y = self.y + (1 - ease_out_cubic(p)) * 900 + 6 * math.sin(t * 2)
        put(cv, ph, self.x, y, rot=(1 - ease_out_cubic(p)) * 12, alpha=clamp(p * 3) * (1 - out))

class Money(El):
    """Keyed green-screen money animation (original artwork), with soft contact shadow and glow."""
    def __init__(self, x, y, size, t0, t_out):
        self.x, self.y, self.size, self.t0, self.t1 = x, y, size, t0, t_out
        self.files = sorted(glob.glob(f'{WORK}/money/*.png'))
        sfx(t0, 'whoosh', -2); sfx(t0 + 0.12, 'cash', 1); sfx(t0 + 0.4, 'coins', -3)

    def draw(self, cv, t):
        if t < self.t0 or t > self.t1:
            return
        i = int(clamp((t - self.t0) * 30000 / 1001, 0, len(self.files) - 1))
        im = Image.open(self.files[i]).resize((self.size, self.size), Image.LANCZOS)
        p = prog(t, self.t0, 0.5)
        out = prog(t, self.t1 - 0.3, 0.3)
        sc = (0.75 + 0.25 * ease_out_back(p)) * (1 - 0.6 * ease_in_cubic(out))
        a = clamp(p * 5) * (1 - out)
        put(cv, glow_dot(self.size + 200, GOLD), self.x, self.y, scale=sc, alpha=0.55 * a)
        sh = Image.new('RGBA', im.size, (15, 5, 0, 0)); sh.putalpha(im.getchannel('A').point(lambda v: int(v * 0.5)))
        from PIL import ImageFilter
        put(cv, sh.filter(ImageFilter.GaussianBlur(16)), self.x + 10, self.y + 24, scale=sc, alpha=a)
        put(cv, im, self.x, self.y + 4 * math.sin(t * 2.4), scale=sc, alpha=a)

class Counter(El):
    """'সেরা N জন' where N rolls up in Bengali digits."""
    def __init__(self, cx, cy, t0, t_roll, n=30, t_out=None):
        self.cx, self.cy, self.t0, self.troll, self.n, self.t1 = cx, cy, t0, t_roll, n, t_out or 1e9
        sfx(t0, 'pop', 0); sfx(t_roll, 'ticks', -6); sfx(t_roll + 0.55, 'impact_s', -4)

    def draw(self, cv, t):
        if t < self.t0 or t > self.t1:
            return
        k = int(round(self.n * ease_out_cubic(prog(t, self.troll, 0.55))))
        num = ''.join('০১২৩৪৫৬৭৮৯'[int(c)] for c in str(k))
        p = prog(t, self.t0, 0.38)
        out = prog(t, self.t1 - 0.22, 0.22)
        s = tspr(f'সেরা {num} জন', style('big', size=124))
        sc = (0.45 + 0.55 * ease_out_back(p)) * (1 - 0.1 * out)
        put(cv, s, self.cx, self.cy, scale=sc, alpha=clamp(p * 4) * (1 - out), anchor=(s.ox + s.adv / 2, s.oy - 124 * 0.33))

# ---------------------------------------------------------------- scenes
class Scene:
    def __init__(self, t0, t1, trans, layers):
        self.t0, self.t1, self.trans, self.layers = t0, t1, trans, layers

    def render(self, t):
        cv = Image.new('RGBA', (W, H), (0, 0, 0, 255))
        for l in self.layers:
            l.draw(cv, t)
        return cv

LEAD_Y, BIG_Y, PILL_Y = 842, 948, 1062

def build():
    SFX.clear()
    S = []
    # 1 — Hook: girl reciting, title type
    t0, t1 = 0.0, wt('কাতিব') - 0.02
    S.append(Scene(t0, t1, None, [
        plate_footage('B_51.25', t0, 'track', 1.05, 1.14, punch=0.22, pre=0.0),
        Line(['শুরু', 'হচ্ছে', 'পবিত্র'], 540, LEAD_Y, [wt('শুরু'), wt('হচ্ছে'), wt('পবিত্র')], 'lead', 'rise', t_out=t1, snd='whoosh_s'),
        Line(['কুরআন', 'তিলাওয়াতের'], 540, BIG_Y, [wt('কুরআন'), wt('তিলাওয়াতের')], 'big', 'pop', t_out=t1, gain=1),
        Pill('এক অনন্য প্রতিযোগিতা', 540, PILL_Y, wt('এক'), t_out=t1, gain=0),
    ]))
    sfx(0.0, 'impact', -3)
    # 2 — Organiser & format, GRAND FINALE stage
    t0, t1 = t1, 7.86
    S.append(Scene(t0, t1, 'zoom', [
        plate_footage('A_2.50', t0, 800, 1.0, 1.1),
        Line(['কাতিব', 'টিভির', 'আয়োজনে'], 540, LEAD_Y, [wt('কাতিব'), wt('টিভির'), wt('আয়োজনে')], 'lead', 'rise', t_out=t1, snd='whoosh_s'),
        Line(['স্কুল', 'ভিত্তিক'], 540, BIG_Y, [wt('স্কুল'), wt('ভিত্তিক')], 'big', 'pop', t_out=t1),
        Pill('সূরা প্রতিযোগিতা', 540, PILL_Y, wt('সূরা'), t_out=t1, bg=GOLD, fg=BROWN_D, kind='head'),
    ]))
    # 3 — Show logo reveal
    t0, t1 = t1, wt('চলছে') - 0.05
    tl = wt('রমজানের')
    ring = lambda cv, t: put(cv, dashed_ring(700), 540, 640, rot=t * 14, alpha=0.55 * smooth(tl, tl + 0.5, t))
    ring2 = lambda cv, t: put(cv, dashed_ring(780, GOLD_L, 60, 3), 540, 640, rot=-t * 9, alpha=0.35 * smooth(tl, tl + 0.5, t))
    shine = lambda cv, t: put(cv, glow_dot(900, GOLD), 540, 640, alpha=0.5 * smooth(tl - 0.3, tl + 0.4, t) * (0.85 + 0.15 * math.sin(t * 4)))
    def logo_big(cv, t):
        p = prog(t, tl, 0.7)
        if p <= 0:
            return
        im = logo(560)
        sp = prog(t, wt('পরশ', tl), 0.9)
        if 0 < sp < 1:
            im = sheen(im, sp)
        put(cv, im, 540, 640 + 6 * math.sin(t * 2), scale=0.3 + 0.7 * ease_out_back(p, 1.4), rot=(1 - ease_out_cubic(p)) * -30, alpha=clamp(p * 4))
    S.append(Scene(t0, t1, 'iris', [
        Fn(bg_brown), Fn(shine), Fn(ring2), Fn(ring), spark_burst(tl + 0.05, 540, 640),
        Fn(title_move(Line(['জনপ্রিয়', 'রিয়ালিটি', 'শো'], 540, 640, [t0 + 0.08, t0 + 0.3, wt('শো')], 'big', 'pop', size=104), tl, t1)),
        Fn(logo_big),
        Pill('সিজন ৬', 540, 1030, wt('সিজন'), t_out=t1, bg=GOLD, fg=BROWN_D, size=58, kind='head', snd='pop'),
    ]))
    sfx(t0 + 0.1, 'riser', -4); sfx(tl, 'impact', 0); sfx(tl + 0.02, 'shimmer', -2)
    # 4 — Registration open: kids with entry cards (pan)
    t0, t1 = t1, wt('তুমিও') - 0.03
    S.append(Scene(t0, t1, 'zoom', [
        plate_photo('651686744*', t0, t1, (620, 576, 1153), (1250, 576, 1080)),
        Pill('চলছে', 540, 836, wt('চলছে'), t_out=t1, ico=0xe061, blink=True, size=46),
        Line(['প্রতিযোগীদের'], 540, 928, wt('প্রতিযোগীদের'), 'lead', 'rise', t_out=t1, snd='whoosh_s', gain=-3),
        Line(['Registration'], 540, 1030, wt('registration'), 'big', 'pop', t_out=t1, size=116, gain=1),
    ]))
    # 5 — You can be a contestant (close-up still)
    t0, t1 = t1, wt('হতে', t1 + 1) - 0.03
    S.append(Scene(t0, t1, 'push', [
        plate_photo('653815473*', t0, t1, (1130, 1000, 2040), (1150, 960, 1800)),
        Line(['তুমিও', 'হতে', 'পারো', 'এবারের', 'আসরের'], 540, LEAD_Y + 50, [wt('তুমিও'), wt('হতে', t0), wt('পারো', t0), wt('এবারের'), wt('আসরের')], 'lead', 'rise', t_out=t1, snd='whoosh_s'),
        Line(['একজন', 'প্রতিযোগী'], 540, BIG_Y + 60, [wt('একজন', t0), wt('প্রতিযোগী')], 'big', 'pop', t_out=t1),
    ]))
    # 6 — Top three (award still + medals)
    t0, t1 = t1, wt('তাই') - 0.03
    ts = wt('সেরা', t0)
    S.append(Scene(t0, t1, 'push', [
        plate_photo('654824350*', t0, t1, (1000, 560, 1153), (1060, 540, 1000)),
        *[Spr(medal(i + 1), 540 + (i - 1) * 190, 700, ts + 0.16 * i, t_out=t1, anim='drop', snd='pop', gain=-2 + i, float_amp=4) for i in range(3)],
        Line(['হতে', 'পারো'], 540, LEAD_Y + 30, [wt('হতে', t0), wt('পারো', t0)], 'lead', 'rise', t_out=t1, snd=None),
        Line(['সেরা', 'তিনজনের', 'একজন'], 540, BIG_Y + 40, [ts, wt('তিনজনের'), wt('একজন', ts)], 'big', 'pop', t_out=t1),
    ]))
    # 7 — Don't delay: register today (footage)
    t0, t1 = t1, wt('কারা') - 0.25
    S.append(Scene(t0, t1, 'zoom', [
        plate_photo('652098934*_n (1).jpg', t0, t1, (1030, 560, 1153), (1050, 520, 940)),
        Line(['তাই', 'আর', 'দেরি', 'না', 'করে', 'আজই'], 540, LEAD_Y, [wt('তাই'), wt('আর', t0), wt('দেরি'), wt('না', t0), wt('করে', t0), wt('আজই')], 'lead', 'rise', t_out=t1, snd='whoosh_s'),
        Line(['নিশ্চিত', 'করো'], 540, BIG_Y, [wt('নিশ্চিত'), wt('করো', t0 + 1)], 'big', 'pop', t_out=t1),
        Pill('তোমার Registration', 540, PILL_Y, wt('তোমার', t0), t_out=t1),
    ]))
    # 8 — Question card: who can take part?
    t0, t1 = t1, wt('এই') - 0.04
    q = icon_disc(0xe8fd, 230, GOLD, BROWN_D)
    S.append(Scene(t0, t1, 'band', [
        Fn(bg_cream),
        Spr(q, 540, 420, t0 + 0.1, t_out=t1, anim='spin', snd='pop', float_amp=8),
        Line(['কারা', 'অংশ'], 540, 680, [wt('কারা'), wt('অংশ', t0)], 'big_dark', 'pop', t_out=t1, snd='pop'),
        Line(['নিতে', 'পারবে?'], 540, 810, [wt('নিতে', t0), wt('পারবে', t0)], 'big_red', 'pop', t_out=t1, snd=None),
    ]))
    # 9 — Only for school students (line-up pan)
    t0, t1 = t1, wt('ছেলেদের') - 0.04
    S.append(Scene(t0, t1, 'band', [
        plate_photo('652494177*(1).jpg', t0, t1, (360, 360, 720), (930, 360, 700)),
        Spr(icon_disc(0xe80c, 120, GOLD, BROWN_D), 540, 730, wt('স্কুল', t0), t_out=t1, anim='pop', snd='pop', gain=-3, float_amp=4),
        Line(['এই', 'আয়োজন', 'শুধুমাত্র'], 540, LEAD_Y + 10, [wt('এই'), wt('আয়োজন'), wt('শুধুমাত্র')], 'lead', 'rise', t_out=t1, snd='whoosh_s'),
        Line(['স্কুল', 'শিক্ষার্থীদের', 'জন্য'], 540, BIG_Y + 20, [wt('স্কুল', t0), wt('শিক্ষার্থীদের'), wt('জন্য', t0)], 'big', 'pop', t_out=t1),
    ]))
    # 10 — Eligibility cards
    t0, t1 = t1, wt('কীভাবে') - 0.04
    boy = circle_crop(photo_pil('652098934*_n (1).jpg'), 935, 560, 165, 190)
    girl = circle_crop(photo_pil('653815473*'), 1030, 900, 400, 190)
    def card(who, face, grade_txt, ord_txt, y, tin, ttxt, tbadge, side):
        cw, ch = 960, 270
        kids = [Spr(rrect(cw, ch, 40, WHITE, shadow=0.35), cw / 2 + 40, ch / 2 + 40, tin, anim='fade', float_amp=0),
                Spr(face, 40 + 30 + 95, 40 + ch / 2, tin + 0.1, anim='pop', float_amp=0),
                Line([who], 40 + 500, 40 + 82, tin + 0.15, 'lead_dark', 'rise', max_w=440, snd=None),
                Line(grade_txt.split(), 40 + 500, 40 + 178, ttxt, 'big_dark', 'pop', max_w=440, size=84, snd='pop', gain=-2),
                Spr(badge(ord_txt, 150), 40 + cw - 30 - 75, 40 + ch / 2, tbadge, anim='spin', snd='pop', gain=-1, float_amp=0)]
        return Group((cw + 80, ch + 80), kids, 540, y, tin, t_out=t1, anim=side, float_amp=4)
    S.append(Scene(t0, t1, 'push', [
        Fn(bg_cream),
        Pill('শুধুমাত্র স্কুল শিক্ষার্থীদের জন্য', 540, 200, t0 + 0.05, t_out=t1, bg=BROWN, border=GOLD, ico=0xe80c, size=44),
        card('ছেলেদের ক্ষেত্রে', boy, 'অনূর্ধ্ব অষ্টম শ্রেণী', '৮ম', 460, t0 + 0.08, [wt('অনূর্ধ্ব'), wt('অষ্টম'), wt('শ্রেণী')], wt('অষ্টম') + 0.1, 'left'),
        card('মেয়েদের ক্ষেত্রে', girl, 'অনূর্ধ্ব সপ্তম শ্রেণী', '৭ম', 780, wt('এবং'), [wt('অনূর্ধ্ব', 30), wt('সপ্তম'), wt('শ্রেণীর')], wt('সপ্তম') + 0.1, 'right'),
        Pill('অংশ নিতে পারবে', 540, 1040, wt('অংশ', 32), t_out=t1, bg=GREEN, ico=0xe86c, size=50, snd='ding'),
    ]))
    # 11 — Question card: how to take part?
    t0, t1 = t1, wt('আমপারা') - 0.03
    S.append(Scene(t0, t1, 'band', [
        Fn(bg_cream),
        Spr(q, 540, 420, t0 + 0.08, t_out=t1, anim='spin', snd='pop', float_amp=8),
        Line(['কীভাবে'], 540, 680, wt('কীভাবে'), 'big_dark', 'pop', t_out=t1, snd='pop'),
        Line(['অংশ', 'নেবে?'], 540, 810, [wt('অংশ', t0), wt('নেবে')], 'big_red', 'pop', t_out=t1, snd=None),
    ]))
    # 12 — Recite any part of Amapara
    t0, t1 = t1, wt('সর্বোচ্চ') - 0.1
    cover = Image.open(glob.glob(f'{SRC}/03_Main_Footage_and_Images/download.jpg')[0]).convert('RGBA')
    cover = cover.resize((340, round(340 * cover.height / cover.width)), Image.LANCZOS)
    cov = rrect(cover.width + 16, cover.height + 16, 14, GOLD_L, shadow=0.6).im.copy()
    pad = (cov.width - cover.width) // 2
    cov.alpha_composite(cover, (pad, pad))
    S.append(Scene(t0, t1, 'iris', [
        Fn(bg_brown), Fn(lambda cv, t: put(cv, glow_dot(820, GOLD), 540, 470, alpha=0.45)),
        Spr(cov, 540, 470, t0 + 0.05, t_out=t1, anim='spin', rot=-4, snd='whoosh_s', float_amp=8),
        Line(['আমপারা', 'থেকে'], 540, 880, [wt('আমপারা'), wt('থেকে')], 'big', 'pop', t_out=t1),
        Line(['যেকোনো', 'অংশ', 'তিলাওয়াত', 'করে'], 540, 990, [wt('যেকোনো'), wt('অংশ', 36), wt('তিলাওয়াত', 36), wt('করে', 37)], 'lead', 'rise', t_out=t1, snd=None),
    ]))
    # 13/14 — Record (max 2 min) then send to the WhatsApp number
    t0, t1 = t1, wt('মাত্র') - 0.06
    tsw = wt('ভিডিওটি') + 0.02
    S.append(Scene(t0, t1, 'zoom', [
        Fn(bg_brown),
        Phone(540, 468, t0, tsw, wt('পাঠিয়ে'), wt('WhatsApp'), t1, sw=400, sh=744),
        Line(['সর্বোচ্চ', 'দুই', 'মিনিটের'], 540, 940, [wt('সর্বোচ্চ'), wt('দুই'), wt('মিনিটের')], 'big', 'pop', t_out=tsw, size=96),
        Pill('Video Record করো', 540, 1062, wt('video'), t_out=tsw, ico=0xe04b),
        Line(['ভিডিওটি', 'পাঠিয়ে', 'দাও'], 540, 935, [tsw, wt('পাঠিয়ে'), wt('দাও')], 'big', 'pop', t_out=t1, size=92),
        Fn(lambda cv, t, t1=t1: number_panel(cv, t, 540, 1062, wt('নির্ধারিত'), t1, label='WhatsApp নম্বর')),
    ]))
    sfx(wt('নির্ধারিত'), 'ding', -1)
    # 15 — 100 Taka registration fee: keyed money animation
    t0, t1 = t1, wt('প্রাথমিক') - 0.04
    S.append(Scene(t0, t1, 'iris', [
        Fn(bg_brown), Fn(lambda cv, t, t0=t0: rays(cv, t, 540, 440, 1500, 0.22 * smooth(t0, t0 + 0.4, t), speed=14)),
        Money(540, 430, 640, t0, t1),
        Line(['মাত্র'], 540, 808, wt('মাত্র'), 'lead', 'rise', t_out=t1, snd=None, size=60),
        Line(['১০০', 'টাকা'], 540, 915, [wt('১০০'), wt('টাকা')], 'big', 'pop', t_out=t1, size=150, glow=(GOLD, 0.45), gain=2),
        Pill('Registration ফি', 540, PILL_Y + 6, wt('registration', 43), t_out=wt('মাধ্যমে'), size=52),
        Pill('নিশ্চিত করো তোমার অংশগ্রহণ', 540, PILL_Y + 6, wt('মাধ্যমে') + 0.12, t_out=t1, bg=GREEN, ico=0xe86c, size=48, snd='ding', gain=-3),
    ]))
    # 16 — Top 30 selected (wide stage with judges)
    t0, t1 = t1, wt('অনুষ্ঠিত') - 0.03
    S.append(Scene(t0, t1, 'zoom', [
        plate_footage('B_45.25', t0, 640, 1.0, 1.12),
        Line(['প্রাথমিক', 'বাছাইয়ে', 'নির্বাচিত'], 540, LEAD_Y, [wt('প্রাথমিক'), wt('বাছাইয়ে'), wt('নির্বাচিত')], 'lead', 'rise', t_out=t1, snd='whoosh_s'),
        Counter(540, BIG_Y + 10, wt('সেরা', 48), wt('সেরা', 48) + 0.05, 30, t_out=t1),
    ]))
    # 17 — Grand finale
    t0, t1 = t1, wt('আর', 51.5) - 0.02
    def finale(cv, t, t0=t0, t1=t1):
        s = tspr('চূড়ান্ত পর্ব', style('big', size=140, glow=(GOLD, 0.5)))
        p = prog(t, wt('চূড়ান্ত'), 0.45)
        if p <= 0:
            return
        im = s.im
        sp = prog(t, wt('চূড়ান্ত') + 0.35, 0.7)
        if 0 < sp < 1:
            im = sheen(im, sp, strength=0.8)
        out = prog(t, t1 - 0.2, 0.2)
        put(cv, Sprite(im, s.ox, s.oy), 540, BIG_Y + 20, scale=(0.5 + 0.5 * ease_out_back(p)) * (1 + 0.04 * (t - t0)), alpha=clamp(p * 4) * (1 - out),
            anchor=(s.ox + s.adv / 2, s.oy - 140 * 0.33))
    S.append(Scene(t0, t1, 'push', [
        plate_footage('A_36.30', t0, 650, 1.0, 1.18),
        Line(['অনুষ্ঠিত', 'হবে'], 540, LEAD_Y - 10, [t0 + 0.04, t0 + 0.12], 'lead', 'rise', t_out=t1, snd=None),
        Fn(finale),
    ]))
    sfx(wt('চূড়ান্ত'), 'impact', -1); sfx(wt('চূড়ান্ত') + 0.35, 'shimmer', -6)
    # 18 — Prizes: fridge, bicycle, oven
    t0, t1 = t1, wt('তাহলে') - 0.06
    def prize(file, label, x, tin):
        cw, ch = 300, 400
        im = Image.open(glob.glob(f'{SRC}/03_Main_Footage_and_Images/{file}')[0]).convert('RGBA')
        k = min(250 / im.width, 250 / im.height)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        card = rrect(cw, ch, 34, WHITE, shadow=0.35).im.copy()
        put(card, im, card.width / 2, card.height / 2 - 40)
        lb = text_sprite(label, 'head', 52, fill=BROWN, shadow=0)
        put(card, lb, card.width / 2, card.height / 2 + 150, anchor=(lb.ox + lb.adv / 2, lb.oy))
        return Spr(card, x, 590, tin, t_out=t1, anim='pop', snd='pop', float_amp=7)
    S.append(Scene(t0, t1, 'band', [
        Fn(bg_cream),
        Line(['বিজয়ীদের', 'জন্য', 'থাকছে'], 540, 262, [t0 + 0.12, wt('জন্য', 52), wt('থাকছে')], 'big_dark', 'pop', t_out=t1, size=92),
        prize('images.jpg', 'ফ্রিজ', 200, wt('ফ্রিজ')),
        prize('images (1).jpg', 'বাইসাইকেল', 540, wt('bicycle')),
        prize('images (2).jpg', 'ওভেন', 880, wt('oven')),
        Line(['আকর্ষণীয়', 'সব', 'পুরস্কার'], 540, 925, [wt('আকর্ষণীয়'), wt('সব', 56), wt('পুরস্কার')], 'big_cream', 'pop', t_out=t1, size=112, gain=1),
        Spr(icon_disc(0xe8f6, 96, RED), 540, 1052, wt('পুরস্কার') + 0.1, t_out=t1, anim='spin', snd=None, float_amp=5),
        confetti(wt('আকর্ষণীয়')),
    ]))
    sfx(wt('আকর্ষণীয়'), 'sparkle', -2)
    # 19 — So why wait?
    t0, t1 = t1, wt('কুরআনের', 59) - 0.08
    def hourglass(cv, t):
        p = prog(t, wt('তাহলে'), 0.45)
        rot = 180 * ease_in_out(prog(t, wt('অপেক্ষা'), 0.5))
        put(cv, icon_disc(0xe88b, 170, GOLD, BROWN_D), 540, 470, scale=0.3 + 0.7 * ease_out_back(p), rot=rot, alpha=clamp(p * 4))
    S.append(Scene(t0, t1, 'zoom', [
        Fn(bg_brown), Fn(hourglass),
        Line(['তাহলে', 'আর'], 540, 650, [wt('তাহলে'), wt('আর', 58)], 'lead', 'rise', t_out=t1, snd=None, size=60),
        Line(['অপেক্ষা', 'কেন?'], 540, 790, [wt('অপেক্ষা'), wt('কেন')], 'big', 'pop', t_out=t1, size=150, gain=1),
    ]))
    sfx(wt('অপেক্ষা'), 'tick', -2)
    # 20 — Let your voice shine with the Quran (emotional close-up)
    t0, t1 = t1, wt('Registration', 62) - 0.08
    def leak(cv, t):
        a = 0.35 + 0.15 * math.sin(t * 1.5)
        put(cv, glow_dot(1300, (255, 200, 120)), 140 + 120 * math.sin(t * 0.7), 300, alpha=a * 0.6)
        put(cv, glow_dot(900, (255, 225, 170)), 950, 200 + 60 * math.cos(t * 0.9), alpha=a * 0.45)
    S.append(Scene(t0, t1, 'flash', [
        plate_footage('B_123.00', t0, 'track', 1.12, 1.03), Fn(leak),
        Line(['কুরআনের', 'সুরে'], 540, LEAD_Y, [wt('কুরআনের', 59), wt('সুরে')], 'lead', 'rise', t_out=t1, snd='shimmer', gain=-6),
        Line(['আলোকিত', 'হোক', 'তোমার', 'কণ্ঠ'], 540, BIG_Y, [wt('আলোকিত'), wt('হোক', 60), wt('তোমার', 61), wt('কণ্ঠ')], 'big', 'pop', t_out=t1, size=100),
    ]))
    # 21 — End card: logo, CTA, contact number, tagline
    t0, t1 = t1, DUR + 1
    tr = wt('রমজানের', 63.5)
    def logo_end(cv, t, t0=t0):
        p = prog(t, t0 + 0.05, 0.7)
        im = logo(400)
        sp = prog(t, tr, 1.0)
        if 0 < sp < 1:
            im = sheen(im, sp)
        pulse = 1 + 0.035 * math.sin(math.pi * clamp((t - tr) / 0.5)) if t > tr else 1
        put(cv, glow_dot(700, GOLD), 540, 300, alpha=0.45 * clamp(p * 2))
        put(cv, dashed_ring(470), 540, 300, rot=t * 12, alpha=0.5 * clamp(p * 2))
        put(cv, im, 540, 300 + 5 * math.sin(t * 2), scale=(0.3 + 0.7 * ease_out_back(p, 1.4)) * pulse, alpha=clamp(p * 4))
    S.append(Scene(t0, t1, 'band', [
        Fn(bg_brown), Fn(logo_end),
        Line(['Registration', 'করো', 'আজই'], 540, 620, [wt('Registration', 62), wt('করো', 62.5), wt('আজই', 63)], 'big', 'pop', size=100, gain=1),
        Fn(lambda cv, t, t0=t0: number_panel(cv, t, 540, 770, t0 + 0.6, 1e9, big=True, label='যোগাযোগ')),
        Line(['রমজানের', 'পরশ', '•', 'সিজন', '৬'], 540, 925, [tr, wt('পরশ', 64), wt('পরশ', 64) + 0.05, wt('সিজন', 65), wt('সিক্স', 65)], 'lead', 'rise', snd='whoosh_s', gain=-4, size=56),
        Line(['জীবন', 'হোক', 'মহিমান্বিত'], 540, 1035, [wt('জীবন'), wt('হোক', 66.8), wt('মহিমান্বিত')], dict(kind='script', size=84, grad=GOLD_GRAD, shadow=0.6), 'pop', snd='shimmer', gain=-3),
    ]))
    sfx(t0 + 0.05, 'impact', -2); sfx(t0 + 0.6, 'swish', -2); sfx(tr, 'shimmer', -5)
    # transition whooshes
    for sc in S[1:]:
        sfx(sc.t0 - 0.18, {'zoom': 'whip', 'push': 'whip', 'band': 'whoosh', 'iris': 'whoosh', 'flash': 'shimmer'}[sc.trans], -3)
    return S

def number_panel(cv, t, x, y, tin, tout, big=False, label=None):
    """Contact panel: call icon disc + the exact number."""
    p = prog(t, tin, 0.5)
    if p <= 0 or t > tout:
        return
    out = prog(t, tout - 0.2, 0.2)
    pw, ph = (820, 150) if big else (700, 112)
    k = panel_sprite(pw, ph, big, label)
    a = clamp(p * 4) * (1 - out)
    yy = y + (1 - ease_out_cubic(p)) * 120
    put(cv, k, x, yy, scale=0.9 + 0.1 * ease_out_back(p), alpha=a)
    # breathing ring around the call icon
    rp = ((t - tin) % 1.4) / 1.4
    ix = x - pw / 2 + ph / 2 + 4
    put(cv, circle(int(ph * 0.78), (0, 0, 0, 0), ring=GREEN + (255,), rw=4), ix, yy, scale=1 + 0.55 * rp, alpha=a * (1 - rp) * 0.8)

@functools.lru_cache(None)
def panel_sprite(pw, ph, big, label):
    card = rrect(pw, ph, ph // 2, (34, 15, 3, 235), border=GOLD, bw=4, shadow=0.5).im.copy()
    cx0 = (card.width - pw) / 2; cy0 = card.height / 2
    put(card, icon_disc(0xe0b0, int(ph * 0.74), GREEN), cx0 + ph / 2 + 4, cy0)
    ns = 74 if big else 58
    num = text_sprite(PHONE, 'num', ns, fill=WHITE, shadow=0.4)
    tx = cx0 + ph + 8 + (pw - ph - 40) / 2
    if label:
        lb = text_sprite(label, 'semi', 30 if big else 26, fill=GOLD_L, shadow=0)
        put(card, lb, tx, cy0 - ph * 0.16, anchor=(lb.ox + lb.adv / 2, lb.oy))
        put(card, num, tx, cy0 + ph * 0.36, anchor=(num.ox + num.adv / 2, num.oy))
    else:
        put(card, num, tx, cy0 + ns * 0.36, anchor=(num.ox + num.adv / 2, num.oy))
    return Sprite(card)

# ---------------------------------------------------------------- persistent overlays & subtitles
LOGO_VIS = [(0.35, 7.86), (11.70, 62.30)]
CHIP_VIS = [(4.6, 7.86), (11.85, 37.10), (43.40, 62.30)]

def vis(t, spans, d=0.25):
    return max((smooth(a, a + d, t) * (1 - smooth(b - d, b, t)) for a, b in spans), default=0)

@functools.lru_cache(None)
def chip():
    h = 66
    n = text_sprite(PHONE, 'numb', 30, fill=WHITE, shadow=0)
    w = int(n.adv + h + 34)
    c = rrect(w, h, h // 2, (30, 12, 2, 215), border=GOLD, bw=2).im.copy()
    ox = (c.width - w) / 2
    put(c, icon_disc(0xe0b0, h - 14, GREEN), ox + h / 2, c.height / 2)
    put(c, n, ox + h + 4 + n.adv / 2, c.height / 2 + 11, anchor=(n.ox + n.adv / 2, n.oy))
    return Sprite(c), w

def overlays(cv, t):
    a = vis(t, LOGO_VIS)
    if a:
        put(cv, glow_dot(220, (0, 0, 0)), 112, 114, alpha=0.35 * a)
        put(cv, logo(150), 110, 110, alpha=a, scale=0.9 + 0.1 * a)
    a = vis(t, CHIP_VIS)
    if a:
        s, w = chip()
        put(cv, s, W - 50 - w / 2 + (1 - a) * 40, 110, alpha=a)

SUB_Y = 1192

@functools.lru_cache(None)
def sub_word(text, col):
    return text_sprite(text, 'bold', 50, fill=col, shadow=0)

def subtitles(cv, t):
    page = next((p for p in PAGES if p['s'] <= t < p['e']), None)
    if not page:
        return
    words = page['words']
    disp = [w['w'][0].upper() + w['w'][1:] if w['w'][0].isascii() else w['w'] for w in words]
    sp = font('bold', 50).getlength(' ') * 1.7
    sprs = [sub_word(d, WHITE) for d in disp]
    total = sum(s.adv for s in sprs) + sp * (len(sprs) - 1)
    k = min(1.0, 900 / total)
    p = prog(t, page['s'], 0.14)
    out = prog(t, page['e'] - 0.1, 0.1)
    a = clamp(p) * (1 - out)
    bw, bh = int(total * k + 64), 82
    put(cv, rrect(bw // 4 * 4 + 4, bh, 26, (24, 10, 2, 200)), 540, SUB_Y + (1 - p) * 10, alpha=a)
    x = 540 - total * k / 2
    active = max((i for i, w in enumerate(words) if w['s'] <= t), default=-1)
    for i, (d, s) in enumerate(zip(disp, sprs)):
        if i == active:
            s2, al = sub_word(d, GOLD), a
            bump = 1 + 0.08 * (1 - prog(t, words[i]['s'], 0.18))
        elif i < active:
            s2, al, bump = s, a, 1.0
        else:
            s2, al, bump = s, a * 0.45, 1.0
        put(cv, s2, x + s.adv * k / 2, SUB_Y + 17 + (1 - p) * 10, scale=k * bump, alpha=al, anchor=(s.ox + s.adv / 2, s.oy))
        x += (s.adv + sp) * k

# ---------------------------------------------------------------- frame assembly
TR_D = 0.4

def frame(scenes, t):
    i = next(k for k, s in enumerate(scenes) if t < s.t1 or k == len(scenes) - 1)
    sc = scenes[i]
    cut_next = scenes[i + 1] if i + 1 < len(scenes) else None
    if cut_next and cut_next.trans and t > sc.t1 - TR_D / 2:
        a, b, p, tr = sc, cut_next, (t - (sc.t1 - TR_D / 2)) / TR_D, cut_next.trans
    elif sc.trans and i > 0 and t < sc.t0 + TR_D / 2:
        a, b, p, tr = scenes[i - 1], sc, (t - (sc.t0 - TR_D / 2)) / TR_D, sc.trans
    else:
        a = None
    if a is not None:
        A = np.asarray(a.render(t).convert('RGB'))
        B = np.asarray(b.render(t).convert('RGB'))
        img = Image.fromarray(TRANSITIONS[tr](A, B, clamp(p))).convert('RGBA')
    else:
        img = sc.render(t)
    overlays(img, t)
    subtitles(img, t)
    return img.convert('RGB')
