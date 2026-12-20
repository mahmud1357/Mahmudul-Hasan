"""Synthesize the background music bed and sound effects (no third-party audio).

Usage: python audio_assets.py OUT_DIR DURATION DROP_START DROP_END
Writes music.wav plus sfx_*.wav at 44.1 kHz stereo.
"""
import os, sys, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def save(path, x):
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    x = np.clip(x, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def t_axis(d):
    return np.arange(int(d * SR)) / SR


def lowpass(x, cutoff):
    """One-pole low-pass; cutoff may be scalar or per-sample array."""
    c = np.broadcast_to(np.asarray(cutoff, dtype=np.float64), x.shape)
    a = 1 - np.exp(-2 * np.pi * c / SR)
    y = np.empty_like(x); acc = 0.0
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc); y[i] = acc
    return y


def norm(x, peak=0.9):
    return x / (np.max(np.abs(x)) + 1e-9) * peak


def midi(n):
    return 440 * 2 ** ((n - 69) / 12)


# ---------------- sound effects ----------------
def whoosh(d=0.55, f0=300, f1=4000, peak=0.8):
    t = t_axis(d); n = rng.standard_normal(len(t))
    env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    cut = f0 * (f1 / f0) ** (np.sin(np.pi * t / d))
    y = lowpass(n, cut) - lowpass(lowpass(n, cut), cut * 0.25)
    y = norm(y * env, peak)
    pan = np.linspace(-0.6, 0.6, len(t))
    return np.stack([y * (1 - pan) / 1.3, y * (1 + pan) / 1.3], 1)


def pop(d=0.12, f=900):
    t = t_axis(d)
    y = np.sin(2 * np.pi * (f * t + 2200 * t ** 2 * -1)) * np.exp(-t * 45)
    y += 0.3 * rng.standard_normal(len(t)) * np.exp(-t * 120)
    return norm(lowpass(y, 6000), 0.7)


def ding(d=1.4, base=1568):
    t = t_axis(d)
    y = sum(a * np.sin(2 * np.pi * base * r * t) * np.exp(-t * k)
            for a, r, k in [(1, 1, 3.2), (0.5, 2.01, 5), (0.25, 3.0, 7), (0.15, 4.2, 9)])
    y *= np.minimum(1, t / 0.004)
    return norm(y, 0.6)


def impact(d=1.6):
    t = t_axis(d)
    boom = np.sin(2 * np.pi * (55 * t + 90 * (1 - np.exp(-t * 18)) / 18)) * np.exp(-t * 3.2)
    crack = lowpass(rng.standard_normal(len(t)), 3500) * np.exp(-t * 25)
    tail = lowpass(rng.standard_normal(len(t)), 900) * np.exp(-t * 2.5) * 0.25
    return norm(boom + 0.6 * crack + tail, 0.95)


def riser(d=1.9):
    t = t_axis(d); n = rng.standard_normal(len(t))
    cut = 200 * (9000 / 200) ** (t / d)
    y = lowpass(n, cut) * (t / d) ** 2
    tone = np.sin(2 * np.pi * (220 * t + 440 * t ** 2 / d)) * (t / d) ** 3 * 0.3
    return norm(y + tone, 0.6)


def click(d=0.05):
    t = t_axis(d)
    return norm(lowpass(rng.standard_normal(len(t)), 7000) * np.exp(-t * 300), 0.5)


def shimmer(d=1.2):
    t = t_axis(d); y = np.zeros_like(t)
    for i, n in enumerate([84, 88, 91, 96, 100]):
        s = (t - i * 0.06).clip(0)
        y += np.sin(2 * np.pi * midi(n) * s) * np.exp(-s * 5) * (s > 0)
    return norm(y, 0.45)


# ---------------- music bed ----------------
def music(dur, drop0, drop1, bpm=100):
    t = t_axis(dur); out = np.zeros((len(t), 2))
    beat = 60 / bpm; bar = 4 * beat
    chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]  # Am F C G

    def add(sig, start, ch=(1, 1)):
        i = int(start * SR); j = min(len(t), i + len(sig))
        if i >= len(t) or j <= i:
            return
        out[i:j, 0] += sig[: j - i] * ch[0]; out[i:j, 1] += sig[: j - i] * ch[1]

    nbars = int(dur / bar) + 1
    for b in range(nbars):
        ch = chords[b % 4]; s0 = b * bar
        # pad
        tt = t_axis(bar + 0.6)
        pad = sum(np.sin(2 * np.pi * midi(n + 12) * tt * (1 + dt)) for n in ch for dt in (-0.002, 0.002))
        pad *= np.minimum(1, tt / 0.6) * np.minimum(1, (bar + 0.6 - tt) / 0.6)
        add(pad * 0.035, s0, (1, 0.9))
        # bass pulse 8ths
        for k in range(8):
            tb = t_axis(beat / 2)
            bs = np.sin(2 * np.pi * midi(ch[0] - 12) * tb) * np.exp(-tb * 6)
            add(bs * 0.16, s0 + k * beat / 2)
        # pluck arpeggio 8ths
        arp = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[1] + 24]
        for k in range(8):
            tp = t_axis(0.5)
            n = arp[k % 4]
            pl = (np.sin(2 * np.pi * midi(n) * tp) + 0.3 * np.sin(4 * np.pi * midi(n) * tp)) * np.exp(-tp * 9)
            add(pl * 0.05, s0 + k * beat / 2, (0.7, 1.0) if k % 2 else (1.0, 0.7))
        # drums from bar 1
        if b >= 1:
            for k in range(4):
                st = s0 + k * beat
                if drop0 - 0.1 < st < drop1 - 0.05:
                    continue
                if k in (0, 2):
                    tk = t_axis(0.35)
                    kick = np.sin(2 * np.pi * (50 * tk + 100 * (1 - np.exp(-tk * 30)) / 30)) * np.exp(-tk * 9)
                    add(kick * 0.32, st)
                else:
                    tc = t_axis(0.2)
                    clap = lowpass(rng.standard_normal(len(tc)), 2500) * np.exp(-tc * 25)
                    add(clap * 0.08, st)
                th = t_axis(0.06)
                hat = (rng.standard_normal(len(th)) - lowpass(rng.standard_normal(len(th)), 6000)) * np.exp(-th * 70)
                add(hat * 0.04, st + beat / 2)
    # filter sweep down into the drop, open on the hit
    fade_in = np.minimum(1, t / 1.5)
    fade_out = np.clip((dur - t) / 2.5, 0, 1)
    drop = np.where((t > drop0) & (t < drop1), 0.55, 1.0)
    env = fade_in * fade_out * drop
    out *= env[:, None]
    return norm(out, 0.8)


if __name__ == "__main__":
    od, dur, d0, d1 = sys.argv[1], *map(float, sys.argv[2:5])
    os.makedirs(od, exist_ok=True)
    save(f"{od}/music.wav", music(dur, d0, d1))
    save(f"{od}/sfx_whoosh.wav", whoosh())
    save(f"{od}/sfx_whoosh_soft.wav", whoosh(0.45, 400, 2500, 0.5))
    save(f"{od}/sfx_pop.wav", pop())
    save(f"{od}/sfx_ding.wav", ding())
    save(f"{od}/sfx_impact.wav", impact())
    save(f"{od}/sfx_riser.wav", riser())
    save(f"{od}/sfx_click.wav", click())
    save(f"{od}/sfx_shimmer.wav", shimmer())
