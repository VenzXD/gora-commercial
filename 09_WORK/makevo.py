# Cut the recorded voice-over into the 4 VO slots: shorten pauses, drop repeated takes.
# usage: makevo.py  -> 04_AUDIO/vo1..vo4.wav + 09_WORK/vo_words.json (word timings relative to each vo file)
import json, subprocess, re, numpy as np, wave
ROOT = 'D:/agro-work/commercial/'
SRC = ROOT + '04_AUDIO/vo_source/GORA_VO_v1.wav'
WORDS = ROOT + '04_AUDIO/vo_source/GORA_VO_v1.json'
SLOTS = [[0, 1], [2, 3], [4, 5, 6], [7]]       # sentence index -> VO slot
SR = 48000
PAUSE_SENT = 0.40      # silence kept between sentences
PAUSE_IN = 0.20        # longest silence kept inside a sentence (comma / breath)
MIN_SIL = 0.12         # silences shorter than this are untouched
XF = int(0.010 * SR)

raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', SRC, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
x = np.frombuffer(raw, np.float32).astype(np.float64)
hop = SR // 100; nfr = len(x) // hop
e = np.array([np.sqrt(np.mean(x[i * hop:(i + 2) * hop] ** 2)) for i in range(nfr)])
db = 20 * np.log10(e + 1e-7)
floor, peak = np.percentile(db, 10), np.percentile(db, 98)
thr = floor + 0.30 * (peak - floor)
sp = db > thr

def norm(t): return re.sub(r'[^\wăâîșțşţ ]', '', t.lower()).split()

# ---- repeated takes -------------------------------------------------------
segs = json.load(open(WORDS, encoding='utf-8'))
keep, dropped = [], []
for i, s in enumerate(segs):
    a = norm(s['t']); nxt = norm(segs[i + 1]['t']) if i + 1 < len(segs) else []
    if nxt and len(a) >= 3 and (nxt[:len(a)] == a or a[:4] == nxt[:4]):
        dropped.append((s['w'][0][0], s['w'][-1][1])); print('REPEATED SENTENCE removed:', s['t']); continue
    keep.append(s)
for s in keep:          # repeated word runs inside a sentence -> drop the first run
    ws = s['w']; t = [(norm(w[2]) or [''])[0] for w in ws]
    for n in (5, 4, 3, 2):
        k = 0
        while k + 2 * n <= len(ws):
            if t[k:k + n] == t[k + n:k + 2 * n] and all(t[k:k + n]):
                dropped.append((ws[k][0], ws[k + n][0] - 0.02)); print('REPEATED WORDS removed:', ' '.join(t[k:k + n]))
                del ws[k:k + n]; del t[k:k + n]
            else: k += 1
assert len(keep) == 8, len(keep)

def first_speech(t):    # start of the first real speech island near t (skip clicks / breaths < 80 ms)
    i = max(0, int(t * 100) - 30)
    while i < nfr:
        if sp[i]:
            j = i
            while j < nfr and sp[j]: j += 1
            if j - i >= 8: return max(0, i - 3) / 100
            i = j
        else: i += 1
def last_speech(t):
    i = min(nfr - 1, int(t * 100) + 40)
    while i > 0:
        if sp[i]:
            j = i
            while j > 0 and sp[j]: j -= 1
            if i - j >= 8: return min(nfr, i + 14) / 100     # 140 ms decay tail
            i = j
        else: i -= 1

out_words = []
for k, idx in enumerate(SLOTS):
    S = [keep[i] for i in idx]
    A, B = first_speech(S[0]['w'][0][0]), last_speech(S[-1]['w'][-1][1])
    bounds = [(S[q]['w'][-1][1] + S[q + 1]['w'][0][0]) / 2 for q in range(len(S) - 1)]   # sentence boundaries
    # removal list: (t0, t1) in source time
    rem = [r for r in dropped if A <= r[0] < B]
    fa, fb = int(A * 100), int(B * 100); j = fa
    while j < fb:
        if not sp[j]:
            r = j
            while r < fb and not sp[r]: r += 1
            g0, g1 = j / 100, r / 100; g = g1 - g0
            if g >= MIN_SIL:
                sent = any(g0 - 0.25 <= bb <= g1 + 0.25 for bb in bounds)
                want = PAUSE_SENT if sent else min(g, PAUSE_IN)
                if g > want + 0.01:
                    c = g0 + want / 2; rem.append((c, c + g - want))
            j = r
        else: j += 1
    rem.sort()
    # assemble
    keepspans = []; t = A
    for r0, r1 in rem:
        if r0 > t: keepspans.append((t, r0))
        t = max(t, r1)
    keepspans.append((t, B))
    y = np.zeros(0); mapping = []    # (src_t0, src_t1, out_t0)
    for a, b in keepspans:
        seg = x[int(a * SR):int(b * SR)].copy()
        if len(y) and len(seg) > XF:
            ramp = np.linspace(0, 1, XF)
            y[-XF:] = y[-XF:] * (1 - ramp) + seg[:XF] * ramp
            mapping.append((a, b, len(y) / SR - XF / SR)); y = np.concatenate([y, seg[XF:]])
        else:
            mapping.append((a, b, len(y) / SR)); y = np.concatenate([y, seg])
    def tmap(ts):
        for a, b, o in mapping:
            if ts < b: return round(o + max(0, ts - a), 3)
        a, b, o = mapping[-1]; return round(o + b - a, 3)
    words = [[tmap(w[0]), tmap(w[1]), w[2].strip()] for s in S for w in s['w']]
    f = int(0.006 * SR); y[:f] *= np.linspace(0, 1, f); y[-int(0.06 * SR):] *= np.linspace(1, 0, int(0.06 * SR))
    with wave.open(ROOT + f'04_AUDIO/vo{k + 1}.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    cut = sum(r1 - r0 for r0, r1 in rem)
    print(f'vo{k + 1}: {len(y) / SR:5.2f}s  (source {A:.2f}-{B:.2f} = {B - A:.2f}s, {len(rem)} cuts, {cut:.2f}s removed)')
    print('      ' + ' '.join(w[2] for w in words))
    out_words.append(words)
json.dump(out_words, open(ROOT + '09_WORK/vo_words.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
