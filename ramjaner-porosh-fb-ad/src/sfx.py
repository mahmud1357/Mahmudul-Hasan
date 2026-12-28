"""Procedural sound design: synthesize each SFX kind and place it at the timeline's event times.

usage: sfx.py events.json out.wav duration
"""
import json, sys, wave
import numpy as np

SR = 48000
rng = np.random.default_rng(5)

def n(d):
    return int(d * SR)

def t_(d):
    return np.arange(n(d)) / SR

def env(d, a=0.005, tau=0.1):
    t = t_(d)
    return np.minimum(1, t / a) * np.exp(-t / tau)

def sweep_noise(d, f0, f1, bw=0.55, shape=None, mid=None):
    """Noise through a moving log-Gaussian band (STFT overlap-add). mid: optional peak freq for up-down sweeps."""
    N, hop = 1024, 256
    x = rng.standard_normal(n(d) + N)
    win = np.hanning(N)
    out = np.zeros_like(x)
    freqs = np.fft.rfftfreq(N, 1 / SR) + 1
    frames = range(0, len(x) - N, hop)
    for k, i in enumerate(frames):
        p = i / max(1, len(x) - N)
        if mid:
            fc = f0 * (mid / f0) ** (p / 0.5) if p < 0.5 else mid * (f1 / mid) ** ((p - 0.5) / 0.5)
        else:
            fc = f0 * (f1 / f0) ** p
        g = np.exp(-0.5 * (np.log2(freqs / fc) / bw) ** 2)
        out[i:i + N] += np.fft.irfft(np.fft.rfft(x[i:i + N] * win) * g) * win
    out = out[:n(d)]
    if shape is not None:
        out *= shape(np.linspace(0, 1, len(out)))
    return out

def sine_sweep(d, f0, f1, tau=None):
    t = t_(d)
    f = f0 * (f1 / f0) ** (t / d)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR)
    return s * (np.exp(-t / tau) if tau else 1)

def bell(d, partials, tau, a=0.002):
    t = t_(d)
    s = sum(amp * np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t / (tau * tt)) for f, amp, tt in partials)
    return s * np.minimum(1, t / a)

def place(buf, x, at):
    i = n(at)
    j = min(len(buf), i + len(x))
    if j > i:
        buf[i:j] += x[:j - i]

def norm(x):
    return x / (np.abs(x).max() + 1e-9)

# ---------------------------------------------------------------- sound kinds
def k_whoosh():
    return sweep_noise(0.6, 300, 500, 0.5, lambda p: np.sin(np.pi * p) ** 2, mid=2600)

def k_whoosh_s():
    return sweep_noise(0.32, 700, 3200, 0.45, lambda p: np.sin(np.pi * p) ** 1.5)

def k_whip():
    return sweep_noise(0.3, 4200, 500, 0.5, lambda p: (1 - p) ** 1.5 * np.minimum(1, p * 12))

def k_swish():
    return sweep_noise(0.26, 1600, 6000, 0.4, lambda p: np.sin(np.pi * p) ** 2)

def k_whoosh_up():
    return sweep_noise(0.65, 200, 2400, 0.5, lambda p: np.sin(np.pi * p ** 0.8) ** 2)

def k_riser():
    d = 1.15
    a = sweep_noise(d, 300, 7000, 0.6, lambda p: p ** 2.2)
    b = sine_sweep(d, 180, 900) * np.linspace(0, 1, n(d)) ** 3 * 0.25
    return a / np.abs(a).max() + b

def k_pop():
    d = 0.14
    s = sine_sweep(d, 620, 170) * env(d, 0.002, 0.035)
    c = rng.standard_normal(n(d)) * env(d, 0.0005, 0.003) * 0.4
    return s + c

def k_tick():
    d = 0.05
    return np.sin(2 * np.pi * 2600 * t_(d)) * env(d, 0.0005, 0.007) + rng.standard_normal(n(d)) * env(d, 0.0003, 0.0015) * 0.5

def k_click():
    d = 0.06
    return np.sin(2 * np.pi * 1700 * t_(d)) * env(d, 0.0005, 0.01) + rng.standard_normal(n(d)) * env(d, 0.0003, 0.002) * 0.6

def k_impact(scale=1.0):
    d = 1.1
    sub = sine_sweep(d, 70, 36) * env(d, 0.003, 0.32 * scale)
    body = sweep_noise(d, 220, 90, 0.9, lambda p: np.exp(-p * 9 / scale))
    hit = rng.standard_normal(n(d)) * env(d, 0.0005, 0.006) * 0.5
    return norm(sub) + 0.5 * norm(body) + hit

def k_impact_s():
    return k_impact(0.5)

def k_shimmer():
    d = 1.6
    out = np.zeros(n(d))
    for k, f in enumerate([1568, 2093, 2637, 3136, 4186]):
        place(out, bell(d - 0.05 * k, [(f, 1, 1), (f * 2.01, 0.25, 0.5)], 0.6), 0.045 * k)
    air = sweep_noise(d, 6000, 9000, 0.4, lambda p: np.sin(np.pi * np.minimum(1, p * 2)) ** 2 * np.exp(-p * 3))
    return norm(out) + 0.25 * norm(air)

def k_sparkle():
    d = 1.0
    out = np.zeros(n(d))
    for k in range(22):
        at = rng.uniform(0, 0.75)
        f = rng.uniform(3000, 7500)
        place(out, bell(0.2, [(f, 1, 1), (f * 1.5, 0.3, 0.6)], 0.05) * (1 - at), at)
    return out

def k_cash():
    d = 1.2
    out = np.zeros(n(d))
    place(out, sweep_noise(0.05, 1800, 2400, 0.6) * 0.8, 0)                      # drawer clack
    ring = [(2489, 1, 1), (3322, 0.7, 0.8), (4186, 0.6, 0.7), (5274, 0.35, 0.5), (2489 * 2.76, 0.2, 0.3)]
    place(out, bell(1.0, ring, 0.45), 0.06)
    place(out, bell(0.9, [(f * 1.12, a, tt) for f, a, tt in ring], 0.4) * 0.7, 0.13)
    return out

def k_coins():
    d = 1.0
    out = np.zeros(n(d))
    for k in range(14):
        at = rng.uniform(0, 0.65)
        f = rng.uniform(2800, 6200)
        place(out, bell(0.25, [(f, 1, 1), (f * 2.4, 0.4, 0.5), (f * 3.9, 0.2, 0.3)], rng.uniform(0.04, 0.12)), at)
    return out

def k_ding():
    return bell(1.1, [(1318, 1, 1), (2637, 0.45, 0.6), (3951, 0.2, 0.4)], 0.45)

def k_ticks():
    d = 0.6
    out = np.zeros(n(d))
    for k, at in enumerate(np.arange(0, 0.55, 0.045)):
        tk = np.sin(2 * np.pi * (1800 + 90 * k) * t_(0.04)) * env(0.04, 0.0005, 0.006)
        place(out, tk, at)
    return out

def k_beep():
    out = np.zeros(n(0.3))
    b = np.sin(2 * np.pi * 1046 * t_(0.07)) * np.minimum(1, t_(0.07) / 0.004) * np.minimum(1, (0.07 - t_(0.07)) / 0.01)
    place(out, b, 0); place(out, b, 0.12)
    return out

def k_send():
    out = norm(k_swish()) * 0.6
    place(out, norm(sine_sweep(0.18, 420, 1500) * env(0.18, 0.004, 0.07)) * 0.6, 0)
    return out

KINDS = {k[2:]: v for k, v in globals().items() if k.startswith('k_')}
# peak level (dBFS) of each kind before per-event gain: voice stays clearly on top
LEVEL = {'whoosh': -20, 'whoosh_s': -26, 'whip': -21, 'swish': -26, 'whoosh_up': -22, 'riser': -23, 'pop': -20,
         'tick': -29, 'click': -26, 'impact': -15, 'impact_s': -20, 'shimmer': -25, 'sparkle': -27, 'cash': -18,
         'coins': -25, 'ding': -23, 'ticks': -28, 'beep': -30, 'send': -23}
MASTER = 5.0  # dB, whole SFX bus
PAN = {'whoosh': 0.35, 'whip': -0.3, 'swish': 0.25, 'whoosh_s': -0.2, 'coins': 0.3, 'sparkle': -0.25}

def render(events, dur):
    L = np.zeros(n(dur) + SR); R = np.zeros_like(L)
    cache, last = {}, {}
    for at, kind, gain, pan in sorted(events):
        if at - last.get(kind, -9) < 0.1:   # identical hits stacked by overlapping elements
            continue
        last[kind] = at
        if kind not in cache:
            cache[kind] = norm(KINDS[kind]())
        x = cache[kind] * 10 ** ((LEVEL[kind] + gain + MASTER) / 20)
        pan = pan or PAN.get(kind, 0) * (1 if int(at * 10) % 2 else -1)
        place(L, x * np.sqrt((1 - pan) / 2) * 1.414, max(0, at))
        place(R, x * np.sqrt((1 + pan) / 2) * 1.414, max(0, at))
    return np.stack([L, R], 1)[:n(dur)]

if __name__ == '__main__':
    events, out, dur = json.load(open(sys.argv[1])), sys.argv[2], float(sys.argv[3])
    st = np.clip(render(events, dur), -1, 1)
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype('<i2').tobytes())
    print(f'{len(events)} events, peak {20 * np.log10(np.abs(st).max() + 1e-9):.1f} dBFS')
