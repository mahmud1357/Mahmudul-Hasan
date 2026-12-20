"""Animated overlay elements: kinetic word lines, pills, checklists, icons, price card, URL bar, end card."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from gfx import *  # noqa: F401,F403
from gfx import font

SFX = []  # (time, name, gain_db)


def sfx(t, name, db=0.0):
    SFX.append((round(t, 3), name, db))


class El:
    t0 = 0.0
    t1 = 0.0

    def active(self, t):
        return self.t0 - 0.05 <= t <= self.t1 + 0.05


def exit_fx(t, t_out, d=0.22):
    e = prog(t, t_out, d)
    return 1 - e, e  # alpha multiplier, exit progress


# ---------------------------------------------------------------- kinetic words
class Words(El):
    """A line of words, each entering at its spoken time.

    enter: blur | pop | rise | drop | slide | zoom | wipe
    """

    def __init__(self, items, style, cy, cx=W / 2, enter="blur", t_out=None, align="c",
                 dur=0.22, rot=0.0, sound=None, gap=0.3):
        self.items = items
        self.style = style
        self.sprites = [text_sprite(w, **style) for w, _ in items]
        f = font(style["fk"], style["size"] * SS)
        adv = [f.getlength(w) / SS for w, _ in items]
        g = style["size"] * gap
        total = sum(adv) + g * (len(adv) - 1)
        x = cx - total / 2 if align == "c" else (cx if align == "l" else cx - total)
        self.xs = []
        for a in adv:
            self.xs.append(x + a / 2)
            x += a + g
        self.width = total
        self.cy, self.enter, self.dur, self.rot = cy, enter, dur, rot
        self.t0 = items[0][1]
        self.t_out = t_out if t_out is not None else items[-1][1] + 1.5
        self.t1 = self.t_out + 0.25
        if sound:
            for _, tw in items:
                sfx(tw, *sound) if isinstance(sound, tuple) else sfx(tw, sound, -14)

    def draw(self, cv, t):
        ka, ke = exit_fx(t, self.t_out)
        for spr, x, (_, tw) in zip(self.sprites, self.xs, self.items):
            p = prog(t, tw, self.dur)
            if p <= 0:
                continue
            s, a, b, dx, dy = 1.0, 1.0, 0.0, 0.0, 0.0
            e = self.enter
            if e == "blur":
                s, a, b = lerp(1.3, 1, out_cubic(p)), p, (1 - p) * 7
            elif e == "pop":
                s, a = max(0.05, out_back(p, 2.4)), min(1, p * 3)
            elif e == "rise":
                dy, a, b = (1 - out_cubic(p)) * 22, p, (1 - p) * 3
            elif e == "drop":
                dy, a, s = -(1 - out_back(p, 2.0)) * 26, min(1, p * 2.5), 1.0
            elif e == "slide":
                dx, a, b = -(1 - out_cubic(p)) * 40, p, (1 - p) * 4
            elif e == "zoom":
                s, a, b = lerp(2.2, 1, out_cubic(p)), min(1, p * 2), (1 - p) * 5
            if e == "wipe":
                spr_p = wipe(spr, out_cubic(p)) if p < 1 else spr
                place(cv, spr_p, x, self.cy, 1, ka, ke * 6, self.rot)
                continue
            place(cv, spr, x + dx, self.cy + dy - ke * 10, s * (1 - 0.06 * ke), a * ka, b + ke * 6, self.rot)


# ---------------------------------------------------------------- pills / tags
def check_icon(d, fill=TEAL, tick=WHITE):
    im = Image.new("RGBA", (d * SS, d * SS))
    dr = ImageDraw.Draw(im)
    dr.ellipse((0, 0, d * SS - 1, d * SS - 1), fill=fill + (255,))
    k = d * SS
    dr.line([(k * .27, k * .52), (k * .44, k * .68), (k * .74, k * .34)], fill=tick + (255,), width=max(2, int(k * .11)), joint="curve")
    return im


def num_icon(n, d, fill):
    im = Image.new("RGBA", (d * SS, d * SS))
    dr = ImageDraw.Draw(im)
    dr.ellipse((0, 0, d * SS - 1, d * SS - 1), fill=fill + (255,), outline=WHITE + (255,), width=int(2 * SS))
    f = font("anek", int(d * 0.62 * SS))
    dr.text((d * SS / 2, d * SS / 2 + d * 0.04 * SS), n, font=f, fill=WHITE + (255,), anchor="mm")
    return im


class Pill(El):
    """Rounded tag that pops in, text fades in after; optional leading icon. (cx,cy) = pill centre, or
    left edge when align='l'."""

    def __init__(self, text, t, cy, cx=W / 2, bg=(13, 43, 110, 225), style=None, t_out=None, icon=None,
                 align="c", glow=None, outline=None, enter="pop", sound=("sfx_pop", -12), h=None):
        style = style or dict(fk="baloo", size=28, fill=WHITE, shadow=0)
        self.txt = text_sprite(text, **style)
        f = font(style["fk"], style["size"] * SS)
        tw = f.getlength(text) / SS
        self.icon = icon
        iw = icon.size[0] / SS + 10 if icon is not None else 0
        h = h or style["size"] * 1.55
        padx = h * 0.55
        self.w = tw + iw + 2 * padx
        self.h = h
        self.bg = rounded(self.w, h, h / 2, bg, outline=outline, width=2, glow=glow, glow_r=10)
        self.cx = cx + self.w / 2 if align == "l" else cx
        self.cy = cy
        self.tx = self.cx - self.w / 2 + padx + iw + tw / 2
        self.ix = self.cx - self.w / 2 + padx + (iw - 10) / 2
        self.t0, self.enter = t, enter
        self.t_out = t_out if t_out is not None else t + 2.0
        self.t1 = self.t_out + 0.25
        if sound:
            sfx(t, *sound)

    def draw(self, cv, t):
        p = prog(t, self.t0, 0.3)
        if p <= 0:
            return
        ka, ke = exit_fx(t, self.t_out)
        dx = -ke * 30 if self.enter == "slide" else 0
        if self.enter == "slide":
            s = 1.0
            dx += -(1 - out_cubic(p)) * 60
            a = min(1, p * 2.5) * ka
        else:
            s = max(0.05, out_back(p, 2.2)) * (1 - 0.1 * ke)
            a = min(1, p * 3) * ka
        place(cv, self.bg, self.cx + dx, self.cy, s, a)
        pt = prog(t, self.t0 + 0.1, 0.25)
        if self.icon is not None:
            place(cv, self.icon, self.ix + dx, self.cy, max(0.05, out_back(prog(t, self.t0 + 0.12, 0.3), 2.6)), a)
        place(cv, self.txt, self.tx + dx + (1 - out_cubic(pt)) * 12, self.cy, 1, pt * a)


# ---------------------------------------------------------------- bottom gradient
class Grad(El):
    def __init__(self, t0, t1, strength=0.62, height=230):
        self.t0, self.t1 = t0, t1
        a = (np.linspace(0, 1, height) ** 1.6 * 255 * strength).astype(np.uint8)
        arr = np.zeros((height, W, 4), np.uint8)
        arr[..., 3] = a[:, None]
        self.im = Image.fromarray(arr, "RGBA")
        self.h = height

    def draw(self, cv, t):
        a = min(prog(t, self.t0, 0.25), 1 - prog(t, self.t1 - 0.25, 0.25))
        if a > 0:
            im = self.im if a >= 0.999 else transform_alpha(self.im, a)
            paste(cv, im, 0, H - self.h)


def transform_alpha(im, a):
    out = im.copy()
    out.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    return out


# ---------------------------------------------------------------- platform icons
def platform_icon(kind, d=78):
    k = d * SS
    im = Image.new("RGBA", (k, k))
    dr = ImageDraw.Draw(im)
    if kind == "fb":
        dr.ellipse((0, 0, k - 1, k - 1), fill=(24, 119, 242, 255))
        f = font("poppins_black", int(k * 0.78))
        dr.text((k * 0.55, k * 0.58), "f", font=f, fill=WHITE + (255,), anchor="mm")
    elif kind == "yt":
        dr.rounded_rectangle((0, k * 0.16, k - 1, k * 0.84), int(k * 0.2), fill=(255, 0, 0, 255))
        dr.polygon([(k * 0.4, k * 0.33), (k * 0.4, k * 0.67), (k * 0.69, k * 0.5)], fill=WHITE + (255,))
    else:  # reels
        g = Image.new("RGBA", (k, k))
        yy, xx = np.mgrid[0:k, 0:k] / k
        u = np.clip((xx + (1 - yy)) / 2, 0, 1)[..., None]
        c0, c1, c2 = np.array([254, 218, 117]), np.array([214, 41, 118]), np.array([79, 91, 213])
        col = np.where(u < 0.5, c0 * (1 - u * 2) + c1 * u * 2, c1 * (2 - u * 2) + c2 * (u * 2 - 1))
        arr = np.dstack([col.astype(np.uint8), np.full((k, k), 255, np.uint8)])
        g = Image.fromarray(arr, "RGBA")
        m = Image.new("L", (k, k))
        ImageDraw.Draw(m).rounded_rectangle((0, 0, k - 1, k - 1), int(k * 0.26), fill=255)
        g.putalpha(m)
        im.alpha_composite(g)
        dr = ImageDraw.Draw(im)
        lw = int(k * 0.07)
        dr.rounded_rectangle((k * .2, k * .2, k * .8, k * .8), int(k * 0.16), outline=WHITE + (255,), width=lw)
        dr.line([(k * .2, k * .37), (k * .8, k * .37)], fill=WHITE + (255,), width=lw)
        dr.polygon([(k * .44, k * .47), (k * .44, k * .7), (k * .63, k * .585)], fill=WHITE + (255,))
    out = Image.new("RGBA", (k + 40 * SS, k + 40 * SS))
    sh = Image.new("L", out.size)
    sh.paste(im.getchannel("A"), (20 * SS, 26 * SS))
    out.alpha_composite(colorize(sh.filter(ImageFilter.GaussianBlur(7 * SS)), (0, 0, 0), 0.55))
    out.alpha_composite(im, (20 * SS, 20 * SS))
    return out


class Icon(El):
    def __init__(self, spr, t, cx, cy, t_out, sound=("sfx_pop", -10)):
        self.spr, self.t0, self.cx, self.cy, self.t_out = spr, t, cx, cy, t_out
        self.t1 = t_out + 0.25
        if sound:
            sfx(t, *sound)

    def draw(self, cv, t):
        p = prog(t, self.t0, 0.35)
        if p <= 0:
            return
        ka, ke = exit_fx(t, self.t_out, 0.2)
        s = max(0.05, out_back(p, 2.6)) * (1 - 0.4 * ke)
        bob = math.sin((t - self.t0) * 3.2) * 3 * p
        place(cv, self.spr, self.cx, self.cy + bob - (1 - out_cubic(p)) * 20, s, min(1, p * 3) * ka, 0, (1 - out_cubic(p)) * 15)


# ---------------------------------------------------------------- phone mockup
class Phone(El):
    def __init__(self, src, t0, t_out, cx, cy, h=330):
        self.src, self.t0, self.t_out, self.cx, self.cy = src, t0, t_out, cx, cy
        self.t1 = t_out + 0.3
        self.h = h
        self.w = int(h * 9 / 19.5) + 12
        self.sw, self.sh = self.w - 14, h - 14
        frame = rounded(self.w, h, 26, (12, 12, 16, 255), outline=(90, 90, 110, 255), width=2, glow=CYAN, glow_r=14)
        self.frame = frame
        self.pad = (frame.size[0] / SS - self.w) / 2
        m = Image.new("L", (self.sw, self.sh))
        ImageDraw.Draw(m).rounded_rectangle((0, 0, self.sw - 1, self.sh - 1), 20, fill=255)
        self.mask = m
        sfx(t0 - 0.12, "sfx_whoosh", -9)

    def draw(self, cv, t):
        p = prog(t, self.t0, 0.45)
        if p <= 0:
            return
        ka, ke = exit_fx(t, self.t_out, 0.25)
        arr = self.src.frame(t - self.t0)
        ih, iw = arr.shape[:2]
        cw = ih * self.sw / self.sh
        scr = Image.fromarray(arr).resize((self.sw, self.sh), Image.BILINEAR,
                                          box=((iw - cw) / 2, 0, (iw + cw) / 2, ih)).convert("RGBA")
        scr.putalpha(self.mask)
        ph = transform(self.frame, 1.0)
        ph = ph.copy()
        o = int(self.pad + 7)
        ph.alpha_composite(scr, (o, o))
        notch = ImageDraw.Draw(ph)
        nx = ph.size[0] // 2
        notch.rounded_rectangle((nx - 22, o + 6, nx + 22, o + 16), 5, fill=(0, 0, 0, 255))
        e = out_back(p, 1.4)
        x = self.cx + (1 - e) * 360 + ke * 300
        rot = (1 - out_cubic(p)) * -14 + ke * -10
        im = ph.rotate(rot, Image.BICUBIC, expand=True) if abs(rot) > 0.1 else ph
        if ka < 1:
            im = transform_alpha(im, ka)
        paste(cv, im, x - im.size[0] / 2, self.cy - im.size[1] / 2 + math.sin(t * 2.4) * 3)


# ---------------------------------------------------------------- steps
class Steps(El):
    """১ → ২ → ৩ chips popping in sequence."""

    def __init__(self, times, cy, t_out, cx=W / 2):
        cols = [TEAL, (40, 130, 230), PURPLE]
        self.icons = [num_icon(n, 46, c) for n, c in zip(["১", "২", "৩"], cols)]
        self.arrow = self._arrow()
        self.times, self.cy, self.t_out, self.cx = times, cy, t_out, cx
        self.t0, self.t1 = times[0], t_out + 0.25
        for tt in times:
            sfx(tt, "sfx_pop", -11)

    @staticmethod
    def _arrow():
        k = 30 * SS
        im = Image.new("RGBA", (k, k))
        d = ImageDraw.Draw(im)
        d.line([(k * .1, k * .5), (k * .8, k * .5)], fill=WHITE + (230,), width=int(3 * SS))
        d.polygon([(k * .62, k * .28), (k * .95, k * .5), (k * .62, k * .72)], fill=WHITE + (230,))
        return im

    def draw(self, cv, t):
        ka, ke = exit_fx(t, self.t_out)
        xs = [self.cx - 110, self.cx, self.cx + 110]
        for i, (ic, tt, x) in enumerate(zip(self.icons, self.times, xs)):
            p = prog(t, tt, 0.32)
            if p > 0:
                place(cv, ic, x, self.cy - (1 - out_cubic(p)) * 18, max(0.05, out_back(p, 2.4)), min(1, 3 * p) * ka)
            if i < 2:
                pa = prog(t, tt + 0.1, 0.25)
                if pa > 0:
                    place(cv, wipe(self.arrow, out_cubic(pa)), x + 55, self.cy, 1, ka)


# ---------------------------------------------------------------- price card
class Price(El):
    def __init__(self, t_label, t_num, t_taka, t_out, cy=300):
        self.tl, self.tn, self.tt, self.t_out, self.cy = t_label, t_num, t_taka, t_out, cy
        self.t0, self.t1 = t_label - 0.05, t_out + 0.3
        self.tw = font("anek", 64 * SS).getlength("টাকা") / SS
        self.label = Pill("কোর্স ফি", t_label, cy - 128, cx=W / 2 - (self.tw + 24) / 2, bg=TEAL + (255,), glow=MINT,
                          style=dict(fk="anek_semi", size=30, fill=WHITE, shadow=0), t_out=t_out, sound=None)
        self.matro = text_sprite("মাত্র", "galada", 52, fill=WHITE, glow=(255, 160, 40), glow_r=8, glow_gain=1.0)
        self.num = text_sprite("৬৫০", "anek_wide", 168, grad=((255, 248, 200), (255, 176, 20)), stroke=3,
                               stroke_fill=(110, 45, 0), glow=(255, 140, 0), glow_r=14, glow_gain=0.95)
        self.taka = text_sprite("টাকা", "anek", 64, fill=WHITE, glow=(255, 140, 0), glow_r=8, glow_gain=1.1)
        self.ring = self._ring()
        f = font("anek_wide", 168 * SS)
        self.nw = f.getlength("৬৫০") / SS
        self.tw = font("anek", 64 * SS).getlength("টাকা") / SS
        sfx(t_label, "sfx_pop", -10)
        sfx(t_num - 0.32, "sfx_whoosh", -8)
        sfx(t_num, "sfx_impact", -3)
        sfx(t_num + 0.35, "sfx_shimmer", -9)
        sfx(t_taka, "sfx_pop", -9)

    @staticmethod
    def _ring():
        k = 400 * SS
        im = Image.new("RGBA", (k, k))
        ImageDraw.Draw(im).ellipse((10, 10, k - 10, k - 10), outline=(255, 210, 90, 255), width=int(5 * SS))
        return im.filter(ImageFilter.GaussianBlur(2 * SS))

    def draw(self, cv, t):
        ka, ke = exit_fx(t, self.t_out, 0.3)
        self.label.draw(cv, t)
        cx = W / 2 - (self.tw + 24) / 2
        # number: zoom-in slam with motion trail
        p = prog(t, self.tn, 0.28)
        if p > 0:
            s = lerp(2.6, 1, out_cubic(p)) * (1 + 0.12 * ke)
            if p < 1:
                for k in range(3, 0, -1):
                    place(cv, self.num, cx, self.cy, s * (1 + 0.18 * k * (1 - p)), 0.18 * min(1, p * 3) * ka, 4)
            pulse = 1 + 0.035 * math.sin(max(0, t - self.tn - 0.3) * 5) * (t > self.tn + 0.3)
            spr = shine(self.num, prog(t, self.tn + 0.35, 0.55)) if self.tn + 0.35 < t < self.tn + 0.95 else self.num
            place(cv, spr, cx, self.cy, s * pulse, min(1, p * 2.5) * ka, (1 - p) * 6 + ke * 6)
            pr = prog(t, self.tn + 0.02, 0.6)
            if 0 < pr < 1:
                place(cv, self.ring, cx, self.cy, lerp(0.3, 1.25, out_cubic(pr)), (1 - pr) * 0.8)
        # মাত্র (left, above) and টাকা (right)
        pm = prog(t, self.tl, 0.3)
        if pm > 0:
            place(cv, self.matro, cx - self.nw / 2 - 20 + (1 - out_cubic(pm)) * -30, self.cy - 70, 1, pm * ka, (1 - pm) * 4, 8)
        pt = prog(t, self.tt, 0.3)
        if pt > 0:
            place(cv, self.taka, cx + self.nw / 2 + 24 + self.tw / 2 + (1 - out_cubic(pt)) * 40, self.cy + 30, max(0.05, out_back(pt, 2)), min(1, pt * 3) * ka)


class Badge(El):
    """Persistent compact price badge (top-right) after the big reveal."""

    def __init__(self, t0, t_out):
        self.t0, self.t_out, self.t1 = t0, t_out, t_out + 0.3
        self.lab = text_sprite("কোর্স ফি", "anek_semi", 20, fill=NAVY, shadow=0)
        self.val = text_sprite("৬৫০ টাকা", "anek", 34, fill=NAVY, shadow=0)
        self.lw = font("anek_semi", 20 * SS).getlength("কোর্স ফি") / SS
        self.vw = font("anek", 34 * SS).getlength("৬৫০ টাকা") / SS
        self.w = 18 + self.lw + 12 + self.vw + 18
        self.bg = rounded(self.w, 58, 16, (255, 196, 40, 255), grad=((255, 226, 110), (255, 170, 20)), glow=(255, 150, 0), glow_r=8)
        sfx(t0, "sfx_pop", -12)

    def draw(self, cv, t):
        p = prog(t, self.t0, 0.35)
        if p <= 0:
            return
        ka, ke = exit_fx(t, self.t_out)
        cx, cy = W - 28 - self.w / 2, 58
        s = max(0.05, out_back(p, 2)) * (1 - 0.2 * ke)
        place(cv, self.bg, cx, cy, s, ka)
        L = cx - self.w / 2 * s
        place(cv, self.lab, L + (18 + self.lw / 2) * s, cy + 1, s, ka * prog(t, self.t0 + 0.1, 0.2))
        spr = shine(self.val, prog(t, self.t0 + 0.4, 0.6)) if self.t0 + 0.4 < t < self.t0 + 1.0 else self.val
        place(cv, spr, L + (18 + self.lw + 12 + self.vw / 2) * s, cy, s, ka * prog(t, self.t0 + 0.12, 0.2))


# ---------------------------------------------------------------- course title cards
def logo_assets():
    im = Image.open("images/img1.jpg").convert("RGB")
    a = np.asarray(im).astype(np.float32)
    alpha = np.clip((255 - a.min(2)) / 255 * 1.15, 0, 1)
    rgb = np.where(alpha[..., None] > 0.01, (a - (1 - alpha[..., None]) * 255) / np.maximum(alpha[..., None], 0.01), 0)
    rgba = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    full = Image.fromarray(rgba, "RGBA")
    return dict(mark=full.crop((280, 230, 975, 805)), name=full.crop((118, 825, 1135, 932)),
                tag=full.crop((118, 955, 1135, 1008)), full=full.crop((110, 225, 1145, 1015)))


LOGO = None


def logo():
    global LOGO
    if LOGO is None:
        LOGO = logo_assets()
    return LOGO


def scaled(im, w):
    """Resize an RGBA asset to w (1x px) and return it as an SS× sprite."""
    h = im.size[1] * w / im.size[0]
    return im.resize((int(w * SS), int(h * SS)), Image.LANCZOS)


class BrandPill(El):
    """White pill with the CP mark + 'COURSE POINT BD' wordmark (logo colours)."""

    def __init__(self, t, cy, t_out, suffix=None, cx=W / 2):
        self.t0, self.cy, self.t_out, self.cx = t, cy, t_out, cx
        self.t1 = t_out + 0.25
        self.mark = scaled(logo()["mark"], 44)
        self.name = scaled(logo()["name"], 210)
        self.suf = text_sprite(suffix, "anek", 30, fill=NAVY, shadow=0) if suffix else None
        sw = font("anek", 30 * SS).getlength(suffix) / SS + 4 if suffix else 0
        self.w = 44 + 12 + 210 + sw + 36
        self.bg = rounded(self.w, 56, 28, WHITE + (255,), glow=MINT, glow_r=10)
        self.sw = sw
        sfx(t, "sfx_pop", -9)

    def draw(self, cv, t):
        p = prog(t, self.t0, 0.35)
        if p <= 0:
            return
        ka, ke = exit_fx(t, self.t_out)
        s = max(0.05, out_back(p, 2)) * (1 - 0.1 * ke)
        place(cv, self.bg, self.cx, self.cy, s, ka)
        x0 = self.cx - self.w / 2 * s
        pm = prog(t, self.t0 + 0.1, 0.35)
        place(cv, self.mark, x0 + (18 + 22) * s, self.cy, s * max(0.05, out_back(pm, 2.5)), ka * min(1, pm * 3), 0, (1 - out_cubic(pm)) * -90)
        pn = prog(t, self.t0 + 0.18, 0.35)
        if pn > 0:
            place(cv, wipe(self.name, out_cubic(pn)) if pn < 1 else self.name, x0 + (18 + 44 + 12 + 105) * s, self.cy + 1, s, ka)
        if self.suf is not None and pn > 0:
            place(cv, self.suf, x0 + (18 + 44 + 12 + 210 + self.sw / 2 - 8) * s, self.cy + 2, s, ka * pn)


class GlassCard(El):
    """Dark glass panel: logo mark + wordmark + course title, used for the CTA."""

    def __init__(self, t0, t_title, t_kor, t_out, cy=420):
        self.t0, self.tt, self.tk, self.t_out, self.cy = t0, t_title, t_kor, t_out, cy
        self.t1 = t_out + 0.3
        self.w, self.h = 640, 150
        self.panel = rounded(self.w, self.h, 22, (8, 22, 60, 215), outline=(70, 220, 200, 200), width=2, glow=TEAL, glow_r=12)
        self.circle = rounded(108, 108, 54, WHITE + (255,), glow=MINT, glow_r=8)
        self.mark = scaled(logo()["mark"], 78)
        self.name = text_sprite("COURSE POINT BD-র", "anek_semi", 26, fill=MINT, shadow=0)
        self.title = text_sprite("Claude AI Creative Studio", "poppins", 36, fill=WHITE, glow=CYAN, glow_r=7, glow_gain=0.9)
        self.kor = Pill("কোর্সে", t_kor, cy + 40, cx=W / 2 - self.w / 2 + 160, bg=(255, 196, 40, 255), align="l",
                        style=dict(fk="anek", size=24, fill=NAVY, shadow=0), t_out=t_out, sound=("sfx_pop", -11))
        sfx(t0 - 0.1, "sfx_whoosh_soft", -8)
        sfx(t_title, "sfx_impact", -14)

    def draw(self, cv, t):
        p = prog(t, self.t0, 0.4)
        if p <= 0:
            return
        ka, ke = exit_fx(t, self.t_out, 0.25)
        dy = (1 - out_cubic(p)) * 80 + ke * 30
        a = min(1, p * 2) * ka
        L = W / 2 - self.w / 2
        place(cv, self.panel, W / 2, self.cy + dy, 1, a)
        pc = prog(t, self.t0 + 0.12, 0.4)
        if pc > 0:
            s = max(0.05, out_back(pc, 2.2))
            place(cv, self.circle, L + 84, self.cy + dy, s, a)
            place(cv, self.mark, L + 84, self.cy + dy, s, a, 0, (1 - out_cubic(pc)) * 120)
        pn = prog(t, self.t0 + 0.2, 0.35)
        if pn > 0:
            place(cv, self.name, L + 160 + size1x(self.name)[0] / 2 - 12 + (1 - out_cubic(pn)) * 20, self.cy - 44 + dy, 1, pn * a)
        pt = prog(t, self.tt, 0.4)
        if pt > 0:
            spr = wipe(self.title, out_cubic(pt)) if pt < 1 else (shine(self.title, prog(t, self.tt + 0.5, 0.7)) if t < self.tt + 1.2 else self.title)
            place(cv, spr, L + 160 + size1x(self.title)[0] / 2 - 16, self.cy - 4 + dy, 1, a)
        self.kor.draw(cv, t)


# ---------------------------------------------------------------- URL bar
class UrlBar(El):
    URL = "coursepointbd.com"

    def __init__(self, t0, t_type0, t_type1, t_click, t_out, cy=440):
        self.t0, self.ta, self.tb, self.tc, self.t_out, self.cy = t0, t_type0, t_type1, t_click, t_out, cy
        self.t1 = t_out + 0.3
        self.w, self.h = 470, 64
        self.bg = rounded(self.w, self.h, 32, WHITE + (255,), glow=CYAN, glow_r=12)
        self.f = font("poppins_semi", 30 * SS)
        self.btn = rounded(110, 44, 22, (24, 119, 242, 255), grad=((60, 150, 255), (20, 90, 220)))
        self.btxt = text_sprite("Visit", "poppins", 20, fill=WHITE, shadow=0)
        self.globe = self._globe()
        self.ripple = rounded(60, 60, 30, (255, 255, 255, 0), outline=CYAN + (255,), width=3)
        sfx(t0, "sfx_pop", -9)
        n = len(self.URL)
        for i in range(n):
            sfx(lerp(t_type0, t_type1, i / n), "sfx_click", -16)
        sfx(t_click, "sfx_click", -6)
        sfx(t_click + 0.02, "sfx_ding", -12)

    @staticmethod
    def _globe():
        k = 30 * SS
        im = Image.new("RGBA", (k, k))
        d = ImageDraw.Draw(im)
        c = NAVY + (255,)
        lw = int(2.2 * SS)
        d.ellipse((lw, lw, k - lw, k - lw), outline=c, width=lw)
        d.ellipse((k * .3, lw, k * .7, k - lw), outline=c, width=lw)
        d.line([(lw, k / 2), (k - lw, k / 2)], fill=c, width=lw)
        return im

    def draw(self, cv, t):
        p = prog(t, self.t0, 0.35)
        if p <= 0:
            return
        ka, ke = exit_fx(t, self.t_out)
        s = max(0.05, out_back(p, 2)) * (1 - 0.1 * ke)
        click = prog(t, self.tc, 0.25)
        cs = 1 - 0.06 * math.sin(math.pi * click)
        place(cv, self.bg, W / 2, self.cy, s * cs, ka)
        L = W / 2 - self.w / 2 * s
        place(cv, self.globe, L + 34 * s, self.cy, s, ka)
        n = int(round(len(self.URL) * prog(t, self.ta, self.tb - self.ta)))
        txt = self.URL[:n]
        if p > 0.5:
            im = Image.new("RGBA", (int(330 * SS), int(50 * SS)))
            d = ImageDraw.Draw(im)
            d.text((0, 25 * SS), txt, font=self.f, fill=NAVY + (255,), anchor="lm")
            cur = self.f.getlength(txt)
            if (t * 2.2) % 1 < 0.6 or self.ta < t < self.tb:
                d.rectangle((cur + 3 * SS, 10 * SS, cur + 5.5 * SS, 40 * SS), fill=TEAL + (255,))
            im._nocache = True
            place(cv, im, L + (58 + 165) * s, self.cy, s, ka)
        pb = prog(t, self.tb, 0.3)
        if pb > 0:
            bx = W / 2 + self.w / 2 * s - 65 * s
            bs = s * max(0.05, out_back(pb, 2.4)) * cs
            place(cv, self.btn, bx, self.cy, bs, ka)
            place(cv, self.btxt, bx, self.cy, bs, ka)
        if 0 < click < 1:  # click ripple
            r = self.ripple
            place(cv, r, W / 2 + self.w / 2 - 65, self.cy, lerp(0.5, 2.2, out_cubic(click)), 1 - click)


# ---------------------------------------------------------------- end card
class EndCard(El):
    def __init__(self, t0, t_tag1, t_tag2, t_url, t_end):
        self.t0, self.t1 = t0, t_end
        self.ta, self.tb, self.tu = t_tag1, t_tag2, t_url
        self.card = rounded(300, 236, 30, WHITE + (255,), glow=MINT, glow_r=16)
        self.logo = scaled(logo()["full"], 250)
        self.l1 = Words([("AI", t_tag1), ("দিয়ে", t_tag1 + 0.42), ("তৈরি", t_tag1 + 0.7), ("করুন", t_tag1 + 0.94)],
                        dict(fk="anek_semi", size=34, fill=WHITE, shadow=0.6), cy=345, enter="rise", t_out=t_end + 1)
        self.l2 = Words([("আপনার", t_tag2), ("পরবর্তী", t_tag2 + 0.38), ("ক্রিয়েটিভ", t_tag2 + 0.86), ("প্রজেক্ট", t_tag2 + 1.22)],
                        dict(fk="anek", size=50, grad=((255, 245, 190), (255, 190, 40)), glow=(255, 150, 0), glow_r=8, glow_gain=1.0),
                        cy=402, enter="blur", t_out=t_end + 1)
        self.url = Pill("www.coursepointbd.com", t_url, 466, bg=(255, 255, 255, 40), outline=(120, 230, 210, 220),
                        style=dict(fk="poppins_semi", size=20, fill=WHITE, shadow=0), t_out=t_end + 1, sound=("sfx_pop", -12))
        sfx(t0, "sfx_shimmer", -6)
        sfx(t0 + 0.05, "sfx_impact", -12)
        sfx(t_tag2 + 1.22, "sfx_ding", -15)

    def draw(self, cv, t):
        p = prog(t, self.t0 + 0.05, 0.5)
        if p > 0:
            s = max(0.05, out_back(p, 1.7))
            cy = 165 + math.sin((t - self.t0) * 1.6) * 2
            place(cv, self.card, W / 2, cy, s, min(1, p * 3))
            pl = prog(t, self.t0 + 0.2, 0.6)
            if pl > 0:
                spr = shine(self.logo, prog(t, self.t0 + 0.8, 0.8)) if self.t0 + 0.8 < t < self.t0 + 1.6 else self.logo
                place(cv, spr, W / 2, cy, s * lerp(0.85, 1, out_cubic(pl)), min(1, pl * 2), (1 - pl) * 5)
        self.l1.draw(cv, t)
        self.l2.draw(cv, t)
        self.url.draw(cv, t)
