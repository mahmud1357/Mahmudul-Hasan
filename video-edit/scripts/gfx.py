"""Drawing primitives for the motion-graphics renderer: fonts, text sprites, shapes, easing, compositing.

Sprites are rendered at SS× resolution and downsampled when placed, so edges stay clean at 960×540.
"""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, FPS, SS = 960, 540, 25, 2
FONT_DIR = "fonts"

# palette: logo navy/teal (img1), poster greens/yellows (img2/img3), reference cyan/gold glows
NAVY = (13, 43, 110)
TEAL = (16, 165, 138)
MINT = (40, 230, 190)
CYAN = (63, 214, 255)
GOLD = (255, 205, 60)
LIME = (170, 230, 60)
ORANGE = (255, 120, 40)
RED = (235, 45, 70)
PINK = (255, 70, 160)
PURPLE = (150, 80, 255)
WHITE = (255, 255, 255)
CLAUDE = (217, 119, 87)

FONTS = {
    "anek": ("AnekBangla.ttf", [800, 100]),       # heavy headline (img2/img3 poster style)
    "anek_semi": ("AnekBangla.ttf", [600, 100]),
    "anek_wide": ("AnekBangla.ttf", [800, 112]),
    "baloo": ("BalooDa2.ttf", "ExtraBold"),       # rounded, closest to the reference captions
    "baloo_semi": ("BalooDa2.ttf", "SemiBold"),
    "hind": ("HindSiliguri-SemiBold.ttf", None),  # small lead/trailing lines
    "hind_bold": ("HindSiliguri-Bold.ttf", None),
    "galada": ("Galada-Regular.ttf", None),       # calligraphic accent
    "poppins": ("Poppins-ExtraBold.ttf", None),
    "poppins_black": ("Poppins-Black.ttf", None),
    "poppins_semi": ("Poppins-SemiBold.ttf", None),
}


@lru_cache(None)
def font(key, px):
    path, var = FONTS[key]
    f = ImageFont.truetype(f"{FONT_DIR}/{path}", px, layout_engine=ImageFont.Layout.RAQM)
    if isinstance(var, list):
        f.set_variation_by_axes(var)
    elif var:
        f.set_variation_by_name(var)
    return f


# ---------------- easing ----------------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, t0, d):
    return clamp((t - t0) / d) if d > 0 else float(t >= t0)


def out_cubic(p):
    return 1 - (1 - p) ** 3


def in_cubic(p):
    return p ** 3


def in_out(p):
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def out_back(p, s=1.9):
    p -= 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


def lerp(a, b, p):
    return a + (b - a) * p


# ---------------- sprites ----------------
def vgrad(w, h, top, bottom):
    t = np.linspace(0, 1, h)[:, None, None]
    g = np.array(top)[None, None, :] * (1 - t) + np.array(bottom)[None, None, :] * t
    return Image.fromarray(np.repeat(g, w, 1).astype(np.uint8), "RGB")


def colorize(mask, color, gain=1.0):
    layer = Image.new("RGBA", mask.size, color + (0,))
    layer.putalpha(mask.point(lambda v: min(255, int(v * gain))))
    return layer


@lru_cache(None)
def text_sprite(text, fk, size, fill=WHITE, grad=None, stroke=0, stroke_fill=(10, 14, 30),
                glow=None, glow_r=9, glow_gain=1.6, shadow=0.55):
    """RGBA sprite at SS×; all sprites of one (font, size) share a baseline so words align in a line."""
    f = font(fk, size * SS)
    asc, desc = f.getmetrics()
    l, _, r, _ = f.getbbox(text, anchor="ls", stroke_width=stroke * SS)
    pad = int((glow_r * 2.6 + stroke + 6) * SS) if glow else int((stroke + 8) * SS)
    w, h = r - l + 2 * pad, asc + desc + 2 * pad
    org = (pad - l, pad + asc)
    full = Image.new("L", (w, h))
    ImageDraw.Draw(full).text(org, text, font=f, fill=255, anchor="ls", stroke_width=stroke * SS, stroke_fill=255)
    body = Image.new("L", (w, h))
    ImageDraw.Draw(body).text(org, text, font=f, fill=255, anchor="ls")
    out = Image.new("RGBA", (w, h))
    if shadow:
        sh = full.filter(ImageFilter.GaussianBlur(4 * SS))
        out.alpha_composite(colorize(sh, (0, 0, 0), shadow), (0, 3 * SS))
    if glow:
        out.alpha_composite(colorize(full.filter(ImageFilter.GaussianBlur(glow_r * 1.8 * SS)), glow, glow_gain * 0.8))
        out.alpha_composite(colorize(full.filter(ImageFilter.GaussianBlur(glow_r * 0.6 * SS)), glow, glow_gain))
    if stroke:
        out.alpha_composite(colorize(full, stroke_fill))
    if grad:
        g = vgrad(w, h, grad[0], grad[1]).convert("RGBA")
        g.putalpha(body)
        out.alpha_composite(g)
    else:
        out.alpha_composite(colorize(body, fill))
    return out


def rounded(w, h, r, fill, outline=None, width=0, glow=None, glow_r=10, grad=None):
    """Rounded rectangle sprite (at SS×) with optional glow and vertical gradient fill."""
    pad = int(glow_r * 2.6 * SS) if glow else 2 * SS
    W2, H2 = int(w * SS) + 2 * pad, int(h * SS) + 2 * pad
    m = Image.new("L", (W2, H2))
    box = (pad, pad, pad + int(w * SS) - 1, pad + int(h * SS) - 1)
    ImageDraw.Draw(m).rounded_rectangle(box, int(r * SS), fill=255)
    out = Image.new("RGBA", (W2, H2))
    if glow:
        out.alpha_composite(colorize(m.filter(ImageFilter.GaussianBlur(glow_r * SS)), glow, 1.3))
    if grad:
        g = vgrad(W2, H2, grad[0], grad[1]).convert("RGBA")
        a = m if len(fill) == 3 else m.point(lambda v: v * fill[3] // 255)
        g.putalpha(a)
        out.alpha_composite(g)
    else:
        out.alpha_composite(colorize(m, fill[:3], (fill[3] / 255) if len(fill) == 4 else 1))
    if outline:
        o = Image.new("L", (W2, H2))
        ImageDraw.Draw(o).rounded_rectangle(box, int(r * SS), outline=255, width=int(width * SS))
        out.alpha_composite(colorize(o, outline[:3], (outline[3] / 255) if len(outline) == 4 else 1))
    return out


def size1x(spr):
    return spr.size[0] / SS, spr.size[1] / SS


# ---------------- compositing ----------------
_resize_cache = {}


def transform(spr, scale=1.0, alpha=1.0, blur=0.0, rot=0.0):
    key = (id(spr), round(scale, 3))
    hit = None if getattr(spr, "_nocache", False) else _resize_cache.get(key)
    if hit is not None and hit[0] is spr:
        im = hit[1]
    else:
        tw, th = max(1, round(spr.size[0] * scale / SS)), max(1, round(spr.size[1] * scale / SS))
        im = spr.resize((tw, th), Image.LANCZOS)
        if not getattr(spr, "_nocache", False):
            if len(_resize_cache) > 3000:
                _resize_cache.clear()
            _resize_cache[key] = (spr, im)
    if rot:
        im = im.rotate(rot, Image.BICUBIC, expand=True)
    if blur > 0.3:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    if alpha < 0.999:
        a = im.getchannel("A").point(lambda v: int(v * alpha))
        im = im.copy(); im.putalpha(a)
    return im


def paste(canvas, im, x, y):
    """alpha_composite with clipping; (x, y) is the top-left, may be negative/off-canvas."""
    x, y = int(round(x)), int(round(y))
    sx, sy = max(0, -x), max(0, -y)
    ex, ey = min(im.size[0], canvas.size[0] - x), min(im.size[1], canvas.size[1] - y)
    if ex <= sx or ey <= sy:
        return
    canvas.alpha_composite(im, (x + sx, y + sy), (sx, sy, ex, ey))


def place(canvas, spr, cx, cy, scale=1.0, alpha=1.0, blur=0.0, rot=0.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    im = transform(spr, scale, alpha, blur, rot)
    paste(canvas, im, cx - im.size[0] / 2, cy - im.size[1] / 2)


def wipe(spr, p, soft=0.08):
    """Left-to-right reveal of a sprite with a soft edge (0..1)."""
    w, h = spr.size
    x = np.arange(w) / w
    ramp = np.clip((p * (1 + soft) - x) / soft, 0, 1)
    m = Image.fromarray((np.tile(ramp, (h, 1)) * 255).astype(np.uint8), "L")
    out = spr.copy()
    out.putalpha(ImageChops.multiply(spr.getchannel("A"), m))
    out._nocache = True
    return out


def shine(spr, p, width=0.18, strength=0.9):
    """Diagonal light sweep clipped to the sprite's alpha (p from 0 to 1)."""
    w, h = spr.size
    yy, xx = np.mgrid[0:h, 0:w]
    u = (xx + 0.5 * yy) / (w + 0.5 * h)
    band = np.clip(1 - np.abs(u - lerp(-width, 1 + width, p)) / width, 0, 1) ** 2
    a = np.asarray(spr.getchannel("A"), dtype=np.float32) / 255
    layer = np.zeros((h, w, 4), np.uint8)
    layer[..., :3] = 255
    layer[..., 3] = (band * a * 255 * strength).astype(np.uint8)
    out = spr.copy()
    out.alpha_composite(Image.fromarray(layer, "RGBA"))
    out._nocache = True
    return out


def hblur(arr, k):
    """Horizontal box blur (motion blur) on an HxWx3 uint8 array."""
    k = int(k)
    if k < 2:
        return arr
    a = arr.astype(np.float32)
    c = np.cumsum(np.pad(a, ((0, 0), (k // 2 + 1, k - k // 2 - 1), (0, 0)), mode="edge"), axis=1)
    return ((c[:, k:] - c[:, :-k]) / k).astype(np.uint8)


def zoom_arr(arr, z, cx=W / 2, cy=H / 2):
    """Crop a W/z × H/z window centred near (cx, cy) and scale back to W×H."""
    h, w = arr.shape[:2]
    cw, ch = w / z, h / z
    x0 = clamp(cx - cw / 2, 0, w - cw); y0 = clamp(cy - ch / 2, 0, h - ch)
    im = Image.fromarray(arr)
    return np.asarray(im.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch)))


def radial_blur(arr, z, cx, cy, amount):
    """Cheap zoom blur: average of progressively zoomed copies."""
    if amount < 0.01:
        return zoom_arr(arr, z, cx, cy)
    acc = np.zeros((H, W, 3), np.float32)
    n = 4
    for i in range(n):
        acc += zoom_arr(arr, z * (1 + amount * i / n), cx, cy)
    return (acc / n).astype(np.uint8)


def gblur_arr(arr, r):
    if r < 0.4:
        return arr
    return np.asarray(Image.fromarray(arr).filter(ImageFilter.GaussianBlur(r)))
