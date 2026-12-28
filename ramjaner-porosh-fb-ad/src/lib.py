"""Compositing primitives: fonts, text sprites, easing, footage/photo plates, backgrounds, transitions."""
import functools, glob, json, math, os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1350, 30
ROOT = os.environ.get('PROJ', '/home/murmur/proj')
FONTS = f'{ROOT}/fonts'
WORK = f'{ROOT}/work'
SRC = f'{ROOT}/src/Facebook_Ads_Motion_Graphics_Project'

# Brand palette, sampled from the Ramjaner Porosh badge
BROWN_D = (38, 17, 4)
BROWN = (103, 51, 1)
BROWN_L = (160, 88, 22)
GOLD = (242, 178, 52)
GOLD_L = (255, 226, 150)
GOLD_D = (214, 132, 22)
CREAM = (255, 246, 228)
RED = (196, 32, 38)
INK = (58, 27, 6)
WHITE = (255, 255, 255)
GREEN = (37, 179, 102)

GOLD_GRAD = [(255, 240, 190), (255, 206, 92), (232, 150, 30)]

# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x

def lerp(a, b, p):
    return a + (b - a) * p

def ease_out_cubic(p): return 1 - (1 - p) ** 3
def ease_in_cubic(p): return p ** 3
def ease_in_out(p): return 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2
def ease_out_expo(p): return 1 if p >= 1 else 1 - 2 ** (-10 * p)
def ease_out_back(p, s=1.9): p -= 1; return 1 + (s + 1) * p ** 3 + s * p ** 2
def smooth(a, b, x): x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x)

def prog(t, t0, d):
    return clamp((t - t0) / d) if d > 0 else float(t >= t0)

# ---------------------------------------------------------------- fonts & text
FONT_FILES = {
    'head': ('AnekBangla.ttf', b'ExtraBold'), 'bold': ('AnekBangla.ttf', b'Bold'),
    'semi': ('AnekBangla.ttf', b'SemiBold'), 'num': ('Poppins-ExtraBold.ttf', None),
    'numb': ('Poppins-Bold.ttf', None), 'nums': ('Poppins-SemiBold.ttf', None),
    'script': ('Galada-Regular.ttf', None), 'icon': ('MaterialIcons.ttf', None),
}

@functools.lru_cache(None)
def font(kind, size):
    fn, var = FONT_FILES[kind]
    f = ImageFont.truetype(f'{FONTS}/{fn}', int(size), layout_engine=ImageFont.Layout.RAQM)
    if var:
        f.set_variation_by_name(var)
    return f

def _grad_fill(w, h, colors, y0, y1):
    ys = np.clip((np.arange(h) - y0) / max(1, y1 - y0), 0, 1)
    n = len(colors) - 1
    cols = np.array(colors, np.float32)
    idx = np.minimum((ys * n).astype(int), n - 1)
    f = ys * n - idx
    row = cols[idx] * (1 - f)[:, None] + cols[idx + 1] * f[:, None]
    return np.repeat(row[:, None, :], w, 1)

class Sprite:
    """RGBA image plus anchor: (ox, oy) is the pen origin/baseline inside the image."""
    def __init__(self, im, ox=None, oy=None, adv=None):
        self.im, self.ox, self.oy = im, ox if ox is not None else im.width / 2, oy if oy is not None else im.height / 2
        self.adv = adv if adv is not None else im.width

@functools.lru_cache(4096)
def text_sprite(text, kind, size, fill=WHITE, grad=None, stroke=0, stroke_fill=BROWN_D, shadow=0.55, glow=None):
    """Render shaped text (raqm) with optional vertical gradient, stroke, drop shadow and outer glow."""
    f = font(kind, size)
    l, t, r, b = f.getbbox(text, anchor='ls', stroke_width=stroke)
    pad = int(size * 0.4) + stroke
    w, h = r - l + 2 * pad, b - t + 2 * pad
    ox, oy = pad - l, pad - t
    fillm = Image.new('L', (w, h)); ImageDraw.Draw(fillm).text((ox, oy), text, font=f, fill=255, anchor='ls')
    out = np.zeros((h, w, 4), np.float32)
    if glow:
        gm = Image.new('L', (w, h)); ImageDraw.Draw(gm).text((ox, oy), text, font=f, fill=255, anchor='ls', stroke_width=stroke + 2)
        ga = np.asarray(gm.filter(ImageFilter.GaussianBlur(size * 0.18)), np.float32) / 255 * glow[1]
        out = _over(out, glow[0], ga)
    if stroke:
        sm = Image.new('L', (w, h)); ImageDraw.Draw(sm).text((ox, oy), text, font=f, fill=255, anchor='ls', stroke_width=stroke)
    else:
        sm = fillm
    if shadow:
        sh = sm.filter(ImageFilter.GaussianBlur(max(2, size * 0.07)))
        sa = np.zeros((h, w), np.float32)
        dy = int(size * 0.06)
        sa[dy:] = np.asarray(sh, np.float32)[:h - dy] / 255 * shadow
        out = _over(out, (20, 8, 0), sa)
    if stroke:
        out = _over(out, stroke_fill, np.asarray(sm, np.float32) / 255)
    fa = np.asarray(fillm, np.float32) / 255
    if grad:
        col = _grad_fill(w, h, grad, oy - size * 0.78, oy + size * 0.12)
    else:
        col = np.array(fill, np.float32)
    out = _over(out, col, fa)
    return Sprite(Image.fromarray(out.clip(0, 255).astype(np.uint8), 'RGBA'), ox, oy, f.getlength(text))

def _over(dst, col, a):
    """Straight-alpha 'over' of a colour layer with alpha map a onto float RGBA dst."""
    col = np.broadcast_to(np.asarray(col, np.float32), dst.shape[:2] + (3,))
    da = dst[..., 3:4] / 255
    a = a[..., None]
    oa = a + da * (1 - a)
    rgb = (col * a + dst[..., :3] * da * (1 - a)) / np.maximum(oa, 1e-6)
    return np.concatenate([rgb, oa * 255], -1)

def icon(cp, size, fill=WHITE):
    return text_sprite(chr(cp), 'icon', size, fill=fill, shadow=0)

def rrect(w, h, r, fill, border=None, bw=0, shadow=0.0, ss=3):
    """Anti-aliased rounded rectangle sprite (optionally bordered, with soft drop shadow)."""
    pad = int(max(r, 20) * 1.2) if shadow else 2
    W2, H2 = (w + 2 * pad) * ss, (h + 2 * pad) * ss
    im = Image.new('RGBA', (W2, H2))
    d = ImageDraw.Draw(im)
    box = [pad * ss, pad * ss, (pad + w) * ss - 1, (pad + h) * ss - 1]
    if border:
        d.rounded_rectangle(box, r * ss, fill=border)
        d.rounded_rectangle([box[0] + bw * ss, box[1] + bw * ss, box[2] - bw * ss, box[3] - bw * ss], (r - bw) * ss, fill=fill)
    else:
        d.rounded_rectangle(box, r * ss, fill=fill)
    im = im.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)
    if shadow:
        a = im.getchannel('A').filter(ImageFilter.GaussianBlur(14))
        sh = Image.new('RGBA', im.size, (25, 10, 0, 0))
        sh.putalpha(a.point(lambda v: int(v * shadow)))
        sh = sh.transform(sh.size, Image.AFFINE, (1, 0, 0, 0, 1, -10))
        sh.alpha_composite(im)
        im = sh
    return Sprite(im)

def circle(d, fill, ring=None, rw=0, ss=4):
    im = Image.new('RGBA', (d * ss, d * ss))
    dr = ImageDraw.Draw(im)
    if ring:
        dr.ellipse([0, 0, d * ss - 1, d * ss - 1], fill=ring)
        dr.ellipse([rw * ss, rw * ss, (d - rw) * ss - 1, (d - rw) * ss - 1], fill=fill)
    else:
        dr.ellipse([0, 0, d * ss - 1, d * ss - 1], fill=fill)
    return Sprite(im.resize((d, d), Image.LANCZOS))

def circle_crop(img, cx, cy, r, d, ring=GOLD, rw=6):
    """Circular thumbnail of a region of a PIL image with a coloured ring."""
    face = img.crop((cx - r, cy - r, cx + r, cy + r)).resize((d - 2 * rw, d - 2 * rw), Image.LANCZOS).convert('RGBA')
    m = Image.new('L', ((d - 2 * rw) * 4,) * 2); ImageDraw.Draw(m).ellipse([0, 0, m.width - 1, m.height - 1], fill=255)
    face.putalpha(m.resize(face.size, Image.LANCZOS))
    base = circle(d, ring).im.copy()
    base.alpha_composite(face, (rw, rw))
    return Sprite(base)

# ---------------------------------------------------------------- compositing
def put(canvas, spr, x, y, scale=1.0, alpha=1.0, rot=0.0, blur_x=0, clip=None, anchor=None):
    """Composite sprite so that its anchor (default its own anchor ox/oy) lands at (x, y)."""
    if alpha <= 0.004 or scale <= 0.01:
        return
    im = spr.im if isinstance(spr, Sprite) else spr
    ax, ay = anchor if anchor else ((spr.ox, spr.oy) if isinstance(spr, Sprite) else (im.width / 2, im.height / 2))
    if abs(scale - 1) > 1e-3:
        nw, nh = max(1, round(im.width * scale)), max(1, round(im.height * scale))
        im = im.resize((nw, nh), Image.BICUBIC)
        ax, ay = ax * scale, ay * scale
    if abs(rot) > 0.05:
        cw, ch = im.width, im.height
        im = im.rotate(rot, Image.BICUBIC, expand=True)
        # rotate anchor around centre
        rx, ry = ax - cw / 2, ay - ch / 2
        th = math.radians(rot)
        ax = im.width / 2 + rx * math.cos(th) + ry * math.sin(th)
        ay = im.height / 2 - rx * math.sin(th) + ry * math.cos(th)
    if blur_x >= 2 or alpha < 0.999:
        a = np.asarray(im).astype(np.float32)
        if blur_x >= 2:
            k = int(blur_x) | 1
            a = cv2.blur(a, (k, 1))
        if alpha < 0.999:
            a[..., 3] *= alpha
        im = Image.fromarray(a.clip(0, 255).astype(np.uint8), 'RGBA')
    x0, y0 = int(round(x - ax)), int(round(y - ay))
    cx0, cy0, cx1, cy1 = clip if clip else (0, 0, canvas.width, canvas.height)
    cx0, cy0 = max(cx0, 0), max(cy0, 0)
    cx1, cy1 = min(cx1, canvas.width), min(cy1, canvas.height)
    sx0, sy0 = max(0, cx0 - x0), max(0, cy0 - y0)
    sx1, sy1 = min(im.width, cx1 - x0), min(im.height, cy1 - y0)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    canvas.alpha_composite(im.crop((sx0, sy0, sx1, sy1)), (x0 + sx0, y0 + sy0))

# ---------------------------------------------------------------- plates
_GRADE = None

def grade(rgb):
    """Gentle commercial grade: soft S-curve, slight warmth, mild saturation lift, vignette."""
    global _GRADE
    if _GRADE is None:
        x = np.arange(256) / 255
        curve = np.clip(0.5 + (x - 0.5) * 1.08, 0, 1) ** 0.97
        lut_r = np.clip(curve * 1.025 * 255, 0, 255).astype(np.uint8)
        lut_g = np.clip(curve * 1.0 * 255, 0, 255).astype(np.uint8)
        lut_b = np.clip(curve * 0.96 * 255, 0, 255).astype(np.uint8)
        yy, xx = np.mgrid[:H, :W]
        v = 1 - 0.32 * (((xx - W / 2) / (W * 0.72)) ** 2 + ((yy - H / 2) / (H * 0.72)) ** 2)
        _GRADE = (np.dstack([lut_r, lut_g, lut_b]), np.clip(v, 0.55, 1).astype(np.float32)[..., None])
    luts, vig = _GRADE
    out = np.dstack([cv2.LUT(rgb[..., i], luts[..., i]) for i in range(3)])
    hsv = cv2.cvtColor(out, cv2.COLOR_RGB2HSV)
    hsv[..., 1] = np.clip(hsv[..., 1].astype(np.int16) * 108 // 100, 0, 255).astype(np.uint8)
    out = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
    return (out.astype(np.float32) * vig).astype(np.uint8)

_frame_dirs = {}

_tracks = {}

def face_track(key):
    if key not in _tracks:
        p = f'{WORK}/frames/{key}/track.json'
        _tracks[key] = json.load(open(p)) if os.path.exists(p) else None
    return _tracks[key]

def footage_frame(key, t_local, cx, cy=360.0, zoom=1.0, face_y=0.34):
    """4:5 window over a 1280x720 footage range (crop window, never stretched), upscaled to 1080x1350.
    cx='track' follows the smoothed face track, placing the face at `face_y` of the frame height."""
    d = _frame_dirs.get(key) or _frame_dirs.setdefault(key, sorted(glob.glob(f'{WORK}/frames/{key}/*.jpg')))
    i = int(clamp(round(t_local * FPS), 0, len(d) - 1))
    img = cv2.cvtColor(cv2.imread(d[i]), cv2.COLOR_BGR2RGB)
    ch = 720 / zoom
    if cx == 'track':
        f = face_track(key)[i]
        cx, cy = f['x'], f['y'] + (0.5 - face_y) * ch
    return crop45(img, cx, cy, ch)

def crop45(img, cx, cy, ch):
    ih, iw = img.shape[:2]
    ch = min(ch, ih, iw * 1.25)
    cw = ch * 0.8
    x0 = clamp(cx - cw / 2, 0, iw - cw); y0 = clamp(cy - ch / 2, 0, ih - ch)
    M = np.array([[W / cw, 0, -x0 * W / cw], [0, H / ch, -y0 * H / ch]], np.float32)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

@functools.lru_cache(None)
def photo(name):
    p = glob.glob(f'{SRC}/03_Main_Footage_and_Images/{name}')[0]
    return np.asarray(Image.open(p).convert('RGB'))

@functools.lru_cache(None)
def photo_pil(name):
    return Image.fromarray(photo(name))

# ---------------------------------------------------------------- backgrounds
@functools.lru_cache(None)
def star_tile(size=200, color=(255, 210, 120), width=3):
    """Islamic 8-point star lattice tile (two rotated squares + connecting lines)."""
    ss = 3
    S = size * ss
    im = Image.new('L', (S, S))
    d = ImageDraw.Draw(im)
    c = S / 2; r = S * 0.30
    for rot in (0, 45):
        pts = [(c + r * math.cos(math.radians(rot + 45 + 90 * k)), c + r * math.sin(math.radians(rot + 45 + 90 * k))) for k in range(4)]
        d.polygon(pts, outline=255, width=width * ss)
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        d.line([(c + r * 0.93 * math.cos(a), c + r * 0.93 * math.sin(a)), (c + S * 0.71 * math.cos(a), c + S * 0.71 * math.sin(a))], fill=255, width=width * ss)
    d.ellipse([c - r * 0.35, c - r * 0.35, c + r * 0.35, c + r * 0.35], outline=255, width=width * ss)
    return im.resize((size, size), Image.LANCZOS)

@functools.lru_cache(None)
def pattern_layer(color, alpha):
    tile = star_tile()
    big = Image.new('L', (W + 400, H + 400))
    for y in range(0, big.height, tile.height):
        for x in range(0, big.width, tile.width):
            big.paste(tile, (x, y))
    lay = Image.new('RGBA', big.size, color + (0,))
    lay.putalpha(big.point(lambda v: int(v * alpha)))
    return lay

@functools.lru_cache(None)
def radial(c_in, c_out, cy=0.45, r=0.95):
    yy, xx = np.mgrid[:H, :W]
    d = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * cy) / W) ** 2) / r
    d = np.clip(d, 0, 1)[..., None] ** 1.3
    rgb = np.array(c_in, np.float32) * (1 - d) + np.array(c_out, np.float32) * d
    return Image.fromarray(np.dstack([rgb, np.full((H, W, 1), 255)]).astype(np.uint8), 'RGBA')

@functools.lru_cache(None)
def rays_small():
    S = 600
    im = Image.new('L', (S, S))
    d = ImageDraw.Draw(im)
    for k in range(18):
        a0 = k * 20; d.pieslice([-S, -S, 2 * S, 2 * S], a0, a0 + 8, fill=255)
    yy, xx = np.mgrid[:S, :S]
    fall = np.clip(1 - np.hypot(xx - S / 2, yy - S / 2) / (S * 0.5), 0, 1) ** 1.2
    a = (np.asarray(im.filter(ImageFilter.GaussianBlur(6)), np.float32) * fall).astype(np.uint8)
    return Image.fromarray(a)

def rays(canvas, t, cx, cy, size, alpha, color=GOLD_L, speed=6):
    r = rays_small().rotate(t * speed, Image.BILINEAR)
    lay = Image.new('RGBA', r.size, color + (0,))
    lay.putalpha(r.point(lambda v: int(v * alpha)))
    put(canvas, lay.resize((size, size), Image.BILINEAR), cx, cy)

@functools.lru_cache(None)
def glow_dot(d, color):
    im = Image.new('RGBA', (d, d), color + (0,))
    yy, xx = np.mgrid[:d, :d]
    a = np.clip(1 - np.hypot(xx - d / 2, yy - d / 2) / (d / 2), 0, 1) ** 2.2
    im.putalpha(Image.fromarray((a * 255).astype(np.uint8)))
    return im

_rng = np.random.default_rng(7)
PARTICLES = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(10, 34), _rng.uniform(14, 40), _rng.uniform(0, 6.28)) for _ in range(28)]

def particles(canvas, t, color=GOLD_L, strength=1.0):
    for x, y, d, sp, ph in PARTICLES:
        yy = (y - t * sp) % (H + 60) - 30
        a = (0.35 + 0.35 * math.sin(t * 1.7 + ph)) * strength
        put(canvas, glow_dot(int(d), color), x + 14 * math.sin(t * 0.6 + ph), yy, alpha=a)

def bg_brown(canvas, t):
    canvas.alpha_composite(radial((122, 62, 10), (30, 12, 2)))
    pat = pattern_layer(GOLD, 0.09)
    ox, oy = 200 + 60 * math.sin(t * 0.15), 200 + (t * 14) % 200
    canvas.alpha_composite(pat.crop((int(ox), int(oy), int(ox) + W, int(oy) + H)))
    rays(canvas, t, W / 2, H * 0.45, 1900, 0.10)
    particles(canvas, t)

def bg_cream(canvas, t):
    canvas.alpha_composite(radial((255, 250, 238), (236, 212, 172)))
    pat = pattern_layer(BROWN, 0.06)
    ox, oy = 200 + 60 * math.sin(t * 0.15), 200 + (t * 14) % 200
    canvas.alpha_composite(pat.crop((int(ox), int(oy), int(ox) + W, int(oy) + H)))
    particles(canvas, t, color=(230, 160, 60), strength=0.6)

@functools.lru_cache(None)
def shade(top=0.45, bottom=0.92, start=0.46):
    """Legibility gradients: top band for logo/contact chip, bottom for kinetic type + subtitles."""
    yy = np.arange(H, dtype=np.float32) / H
    a = np.maximum(top * np.clip(1 - yy / 0.17, 0, 1) ** 1.5, bottom * np.clip((yy - start) / (1 - start), 0, 1) ** 1.25)
    lay = np.zeros((H, W, 4), np.uint8)
    lay[..., 0], lay[..., 1], lay[..., 2] = 22, 9, 2
    lay[..., 3] = (a[:, None] * 255).astype(np.uint8)
    return Image.fromarray(lay, 'RGBA')

def sheen(spr_im, p, width=0.22, strength=0.55):
    """Diagonal specular sweep across a sprite (p: 0..1), clipped to the sprite alpha."""
    w, h = spr_im.size
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    pos = (xx / w + yy / h * 0.5) / 1.5
    c = lerp(-width, 1 + width, p)
    band = np.clip(1 - np.abs(pos - c) / width, 0, 1) ** 2 * strength
    a = np.asarray(spr_im.getchannel('A'), np.float32) / 255 * band
    lay = Image.new('RGBA', (w, h), (255, 250, 230, 0))
    lay.putalpha(Image.fromarray((a * 255).astype(np.uint8)))
    out = spr_im.copy(); out.alpha_composite(lay)
    return out

# ---------------------------------------------------------------- transitions (operate on RGB uint8 arrays)
def _zoom(img, s, cx=W / 2, cy=H / 2):
    M = np.array([[s, 0, cx - s * cx], [0, s, cy - s * cy]], np.float32)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def zoom_blur(img, s, amount):
    if amount < 0.004:
        return _zoom(img, s)
    acc = np.zeros(img.shape, np.float32)
    n = 5
    for k in range(n):
        acc += _zoom(img, s * (1 + amount * k / (n - 1)))
    return (acc / n).astype(np.uint8)

def tr_zoom(a, b, p):
    """Zoom-punch: outgoing pushes in with radial blur, incoming settles from 1.2x."""
    if p < 0.5:
        q = ease_in_cubic(p / 0.5)
        return zoom_blur(a, 1 + 0.35 * q, 0.10 * q)
    q = ease_out_cubic((p - 0.5) / 0.5)
    return zoom_blur(b, 1.22 - 0.22 * q, 0.10 * (1 - q))

def tr_push(a, b, p, direction=1):
    q = ease_in_out(p)
    off = int(W * q)
    out = np.empty_like(a)
    if direction > 0:
        out[:, :W - off] = a[:, off:]; out[:, W - off:] = b[:, :off]
    else:
        out[:, off:] = a[:, :W - off]; out[:, :off] = b[:, W - off:]
    v = math.sin(math.pi * p)
    k = int(70 * v) | 1
    return cv2.blur(out, (k, 1)) if k > 2 else out

def tr_band(a, b, p):
    """Diagonal brand-colour band wipe revealing the incoming shot."""
    q = ease_in_out(p)
    span = W + H * 0.5 + 520
    edge = -260 + q * span
    yy, xx = np.mgrid[:H, :W]
    pos = xx + yy * 0.5
    out = np.where((pos < edge - 260)[..., None], b, a).copy()
    band1 = (pos >= edge - 260) & (pos < edge - 130)
    band2 = (pos >= edge - 130) & (pos < edge)
    out[band1] = GOLD
    out[band2] = BROWN
    return out

def tr_iris(a, b, p):
    q = ease_in_out(p)
    r = q * 1000
    yy, xx = np.mgrid[:H, :W]
    d = np.hypot(xx - W / 2, yy - H * 0.47)
    m = np.clip((r - d) / 2 + 0.5, 0, 1)[..., None]
    out = (b * m + a * (1 - m)).astype(np.uint8)
    ring = (np.abs(d - r) < 9) & (r > 4) & (q < 0.999)
    out[ring] = GOLD
    return out

def tr_flash(a, b, p):
    """Soft white light flash (used into the emotional closing shot)."""
    base = a if p < 0.5 else b
    f = 1 - abs(p - 0.5) * 2
    return (base.astype(np.float32) * (1 - 0.85 * f) + 255 * 0.85 * f).astype(np.uint8)

TRANSITIONS = {'zoom': tr_zoom, 'push': tr_push, 'pushl': lambda a, b, p: tr_push(a, b, p, -1),
               'band': tr_band, 'iris': tr_iris, 'flash': tr_flash}
