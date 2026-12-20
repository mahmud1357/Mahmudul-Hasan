"""Place sound-effect cues on a timeline and write work/audio/sfx_track.wav.

Usage: python mix.py CUES.json DURATION
"""
import json
import sys
import wave

import numpy as np

SR = 44100


def load(path):
    with wave.open(path) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32767
    return x.reshape(-1, 2)


cues, dur = json.load(open(sys.argv[1])), float(sys.argv[2])
out = np.zeros((int(dur * SR) + SR, 2), np.float32)
bank = {}
for t, name, db in cues:
    if name not in bank:
        bank[name] = load(f"work/audio/{name}.wav")
    x = bank[name] * 10 ** (db / 20)
    i = max(0, int(t * SR))
    j = min(len(out), i + len(x))
    out[i:j] += x[: j - i]
out = out[: int(dur * SR)]
peak = np.abs(out).max()
if peak > 0.98:
    out *= 0.98 / peak
with wave.open("work/audio/sfx_track.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((out * 32767).astype("<i2").tobytes())
print(f"{len(cues)} cues, peak {peak:.2f}")
