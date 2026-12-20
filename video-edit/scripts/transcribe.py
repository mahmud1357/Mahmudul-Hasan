"""Transcribe the presenter audio (Bangla) with faster-whisper in pause-aligned chunks; writes word timestamps JSON.

Usage: python transcribe.py VOICE16K.wav OUT.json
"""
import json, sys
from faster_whisper import WhisperModel
m = WhisperModel("large-v3", device="cpu", compute_type="int8", cpu_threads=16)
cuts = [0.4, 4.7, 13.7, 24.8, 41.5, 45.3, 50.7, 54.9, 67.1, 70.8, 75.3]
import subprocess
out = []
for a, b in zip(cuts, cuts[1:]):
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(a),"-to",str(b),"-i",sys.argv[1],"work/chunk.wav"],check=True)
    segs, _ = m.transcribe("work/chunk.wav", language="bn", word_timestamps=True, beam_size=5,
                           condition_on_previous_text=False, temperature=0)
    for s in segs:
        ws = [{"w": w.word, "s": round(w.start+a,2), "e": round(w.end+a,2)} for w in s.words]
        out.append({"start": round(s.start+a,2), "end": round(s.end+a,2), "text": s.text, "words": ws})
        print(f"[{s.start+a:6.2f}-{s.end+a:6.2f}] {s.text}", flush=True)
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
