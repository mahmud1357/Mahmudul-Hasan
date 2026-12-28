"""Word-level timing derived from the supplied SRT, refined with voice-over silences."""
import re, subprocess, unicodedata

SILENCES = None

def parse_srt(path):
    cues = []
    for block in open(path, encoding='utf-8-sig').read().strip().split('\n\n'):
        lines = block.strip().split('\n')
        a, b = re.findall(r'(\d+):(\d+):(\d+),(\d+)', lines[1])
        ts = [int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000 for h, m, s, ms in (a, b)]
        cues.append((ts[0], ts[1], ' '.join(lines[2:])))
    return cues

def detect_silences(wav, noise='-40dB', d=0.2):
    out = subprocess.run(['ffmpeg', '-hide_banner', '-i', wav, '-af', f'silencedetect=n={noise}:d={d}', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', out)]
    en = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', out)]
    return list(zip(st, en))

def words_from(cues, silences):
    """Spread each cue's words over its speech segments; pauses inside a cue snap to word boundaries."""
    words = []
    for a, b, text in cues:
        segs, cur = [], a
        for s, e in silences:
            if e <= cur or s >= b:
                continue
            if s > cur:
                segs.append((cur, s))
            cur = max(cur, e)
        if cur < b:
            segs.append((cur, b))
        segs = [g for g in segs if g[1] - g[0] > 0.05] or [(a, b)]
        toks = text.split()
        wts = [sum(unicodedata.category(c)[0] in 'LN' for c in t) + 1.0 for t in toks]
        total = sum(e - s for s, e in segs)
        # split points: for each internal pause, pick the word boundary closest in proportion
        cum = [sum(wts[:k]) / sum(wts) for k in range(len(toks) + 1)]
        splits, acc = [0], 0
        for s, e in segs[:-1]:
            acc += (e - s) / total
            k = min(range(1, len(toks)), key=lambda k: abs(cum[k] - acc) - 0.2 * (toks[k - 1][-1] in '।?,')) if len(toks) > 1 else 1
            splits.append(max(k, splits[-1]))
        splits.append(len(toks))
        for (s, e), i0, i1 in zip(segs, splits, splits[1:]):
            if i1 <= i0:
                continue
            W = sum(wts[i0:i1]); t = s
            for k in range(i0, i1):
                d = (e - s) * wts[k] / W
                words.append({'w': toks[k], 's': round(t, 3), 'e': round(t + d, 3)})
                t += d
    return words

def pages(words, max_words=4, max_chars=24, gap=0.35):
    """Group words into on-screen subtitle pages, breaking at sentence ends and pauses."""
    out, cur = [], []
    for i, w in enumerate(words):
        chars = sum(len(x['w']) + 1 for x in cur) + len(w['w'])
        closes = w['w'][-1] in '।?' and chars <= max_chars + 6
        if cur and (w['s'] - cur[-1]['e'] > gap or (not closes and (len(cur) >= max_words or chars > max_chars))):
            out.append(cur); cur = []
        cur.append(w)
        if w['w'][-1] in '।?':
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    res = []
    for i, p in enumerate(out):
        start = p[0]['s'] - 0.08
        end = min(out[i + 1][0]['s'] - 0.08, p[-1]['e'] + 0.6) if i + 1 < len(out) else p[-1]['e'] + 1.0
        res.append({'words': p, 's': start, 'e': end})
    return res

if __name__ == '__main__':
    import sys
    cues = parse_srt(sys.argv[1]); sil = detect_silences(sys.argv[2])
    ws = words_from(cues, sil)
    for p in pages(ws):
        print(f"{p['s']:6.2f}-{p['e']:6.2f}  " + ' '.join(f"{w['w']}@{w['s']:.2f}" for w in p['words']))
