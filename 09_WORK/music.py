# Original music bed for the GORA commercial, synthesized from scratch.
# 100 BPM, I-V-vi-IV in C major. Arranged to the edit in edit.py.
# Writes: 08_MUSIC/gora_music_full.wav  (48k stereo float -> 24-bit)
#         08_MUSIC/sfx_*.wav (whoosh / impact used by the graphics)
import sys, numpy as np, wave
sys.path.insert(0, 'D:/agro-work/commercial/09_WORK')
from edit import SEGS, TOTAL, ROOT
from scipy.signal import butter, sosfilt, fftconvolve

SR = 48000
BPM = 100.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
rng = np.random.default_rng(7)
N = int((TOTAL + 4.0) * SR)

def t_(d): return np.arange(int(d * SR)) / SR
def hz(m): return 440.0 * 2 ** ((m - 69) / 12)
def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], 'band', fs=SR, output='sos'), x)

def add(buf, x, t, g=1.0):
    i = int(t * SR)
    if i >= len(buf): return
    x = x[:len(buf) - i]
    buf[i:i + len(x)] += g * x

# chords (MIDI): bass root, triad voicing
CH = [  # C, G, Am, F
    (36, [60, 64, 67, 72]),
    (43, [59, 62, 67, 71]),
    (45, [60, 64, 69, 72]),
    (41, [60, 65, 69, 72]),
]

# ---- instruments --------------------------------------------------------
def saw(f, d):
    t = t_(d); x = np.zeros_like(t)
    for k in range(1, 18):
        if f * k > 9000: break
        x += np.sin(2 * np.pi * f * k * t) / k
    return x

def pad_chord(notes, d):
    x = np.zeros(int(d * SR))
    for m in notes:
        for det in (-0.07, 0.0, 0.07):
            x += saw(hz(m + det), d)[:len(x)]
    x = lp(x, 1400)
    env = np.minimum(1, t_(d) / 0.6) * np.minimum(1, (d - t_(d)) / 0.5)
    return x * env / 10

def pluck(m, d=0.5):
    t = t_(d); f = hz(m)
    x = (np.sin(2*np.pi*f*t) + 0.5*np.sin(2*np.pi*2*f*t)*np.exp(-t*18) + 0.25*np.sin(2*np.pi*3*f*t)*np.exp(-t*30))
    return x * np.exp(-t * 7) * np.minimum(1, t / 0.003)

def epiano(m, d=1.8):
    t = t_(d); f = hz(m)
    x = np.sin(2*np.pi*f*t + 0.6*np.sin(2*np.pi*f*t)*np.exp(-t*4)) + 0.2*np.sin(2*np.pi*4*f*t)*np.exp(-t*9)
    return x * np.exp(-t * 2.2) * np.minimum(1, t / 0.004)

def kick():
    t = t_(0.45)
    f = 48 + 110 * np.exp(-t * 32)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t * 7.5)
    x += 0.25 * hp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 200)
    return np.tanh(1.6 * x)

def clap():
    t = t_(0.35); n = rng.standard_normal(len(t))
    env = np.zeros_like(t)
    for o in (0, 0.011, 0.022):
        env += (t >= o) * np.exp(-np.maximum(0, t - o) * 60)
    env += 0.5 * np.exp(-t * 14)
    return bp(n, 900, 3500) * env * 0.6

def hat(open_=False):
    t = t_(0.25 if open_ else 0.06)
    return hp(rng.standard_normal(len(t)), 7000) * np.exp(-t * (14 if open_ else 90)) * 0.35

def sub(m, d):
    t = t_(d); f = hz(m)
    return (np.sin(2*np.pi*f*t) + 0.15*np.sin(2*np.pi*2*f*t)) * np.minimum(1, t/0.01) * np.minimum(1, (d-t)/0.03)

def riser(d):
    t = t_(d); n = rng.standard_normal(len(t))
    out = np.zeros_like(n); step = int(0.02 * SR)
    for i in range(0, len(n), step):
        fc = 300 + 7000 * (i / len(n)) ** 2
        seg = n[max(0, i - 2048):i + step]
        out[i:i + step] = bp(seg, fc * 0.7, min(fc * 1.3, 20000))[-step:][:len(out[i:i+step])]
    return out * (t / d) ** 2 * 0.5

def impact():
    t = t_(2.5)
    f = 35 + 60 * np.exp(-t * 9)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.8)
    x += 0.4 * lp(rng.standard_normal(len(t)), 900) * np.exp(-t * 6)
    return np.tanh(1.3 * x)

def whoosh(d=0.7):
    t = t_(d); n = rng.standard_normal(len(t))
    out = np.zeros_like(n); step = int(0.01 * SR)
    for i in range(0, len(n), step):
        p = i / len(n); fc = 500 + 5000 * np.sin(np.pi * p)
        seg = n[max(0, i - 1024):i + step]
        out[i:i + step] = bp(seg, fc * 0.6, fc * 1.4)[-step:][:len(out[i:i+step])]
    return out * np.sin(np.pi * t / d) ** 2 * 0.6

def reverb_ir(d=2.6):
    t = t_(d)
    L = rng.standard_normal(len(t)) * np.exp(-t * 3.0)
    R = rng.standard_normal(len(t)) * np.exp(-t * 3.0)
    L = lp(L, 6000); R = lp(R, 6000)
    return L / np.sqrt(np.sum(L**2)), R / np.sqrt(np.sum(R**2))

# ---- arrangement --------------------------------------------------------
# intensity per section: which layers are on
def layers_at(t):
    for s in SEGS:
        if s['t0'] <= t < s['t1']:
            k = s['kind']
            if k == 'open': return dict(pad=1, arp=1, ep=0, kick=0, clap=0, hat=0, sub=0)
            if k == 'vo':   return dict(pad=1, arp=1, ep=1, kick=1, clap=1, hat=1, sub=1)
            if k == 'sb':   return dict(pad=1, arp=1, ep=0, kick=0.6, clap=0, hat=0.6, sub=1)
            if k == 'end':  return dict(pad=1, arp=0, ep=1, kick=0, clap=0, hat=0, sub=0)
    return dict(pad=0, arp=0, ep=0, kick=0, clap=0, hat=0, sub=0)

E0 = [s for s in SEGS if s['kind'] == 'end'][0]['t0']
dry = {k: np.zeros(N) for k in ('pad', 'arp', 'ep', 'drums', 'sub')}
sidechain = np.ones(N)

nbars = int(E0 / BAR) + 1
for b in range(nbars):
    tb = b * BAR
    if tb >= E0: break
    root, tri = CH[b % 4]
    Ls = layers_at(tb + 0.01)
    bar_len = min(BAR, E0 - tb)
    if Ls['pad']: add(dry['pad'], pad_chord(tri, bar_len + 0.4), tb, 0.55)
    for q in range(16):
        tq = tb + q * BEAT / 4
        if tq >= E0: break
        L = layers_at(tq + 0.001)
        if L['arp']:
            pat = [0, 2, 1, 3, 2, 1, 3, 2]
            m = tri[pat[q % 8]] + (12 if q % 8 in (3, 6) else 0)
            add(dry['arp'], pluck(m), tq, 0.22 * (1.0 if q % 4 == 0 else 0.75))
        if q % 4 == 0:
            beat = q // 4
            if L['kick']:
                add(dry['drums'], kick(), tq, 0.9 * L['kick'])
                k = np.ones(int(0.35 * SR)); tt = t_(0.35); k = 1 - 0.65 * np.exp(-tt * 9)
                i = int(tq * SR); j = min(N, i + len(k)); sidechain[i:j] = np.minimum(sidechain[i:j], k[:j - i])
            if L['clap'] and beat in (1, 3): add(dry['drums'], clap(), tq, 0.5)
            if L['ep'] and beat == 0:
                for m in tri[:3]: add(dry['ep'], epiano(m + 12, 2.2), tq, 0.16)
        if q % 2 == 1 and L['hat']: add(dry['drums'], hat(q % 8 == 7), tq, 0.5 * L['hat'])
        if L['sub'] and q % 2 == 0:
            add(dry['sub'], sub(root - 12 + 12 * (q % 4 == 2), BEAT / 2 * 0.9), tq, 0.45)

# transition FX: riser into each VO section (from soundbites) and into the end card
fx = np.zeros(N)
for s in SEGS:
    if s['kind'] in ('vo', 'end') and s['t0'] > 1:
        r = riser(1.6); add(fx, r, s['t0'] - 1.6, 0.35)
add(fx, impact(), 0.45, 0.55)           # logo reveal hit
add(fx, impact(), E0, 0.7)              # end card hit

# final resolving chord on the end card (C major add9), long ring
fin = np.zeros(N)
for m in (36, 48, 55, 60, 64, 67, 74):
    add(fin, epiano(m + (12 if m > 50 else 0), 6.0), E0, 0.14)
add(fin, pad_chord([48, 55, 60, 64, 67], 6.2), E0, 0.6)

# ---- mix ----------------------------------------------------------------
irL, irR = reverb_ir()
def st(x, w=0.0): return np.stack([x * (1 - w), x * (1 + w)])
wet_in = dry['pad'] * 0.6 + dry['arp'] * 0.8 + dry['ep'] * 0.7 + fin * 0.5
wetL = fftconvolve(wet_in, irL)[:N] * 0.35
wetR = fftconvolve(wet_in, irR)[:N] * 0.35
# ping-pong delay on the arp (dotted eighth)
dl = int(BEAT * 0.75 * SR)
arpL = dry['arp'].copy(); arpR = dry['arp'].copy()
arpR[dl:] += 0.35 * dry['arp'][:-dl]; arpL[2*dl:] += 0.2 * dry['arp'][:-2*dl]

L = (dry['pad'] * sidechain + arpL * 0.9 + dry['ep'] + dry['drums'] + dry['sub'] * sidechain + fx + fin + wetL)
R = (dry['pad'] * sidechain + arpR * 0.9 + dry['ep'] + dry['drums'] + dry['sub'] * sidechain + fx + fin + wetR)
mix = np.stack([L, R])
mix = hp(mix, 30)
# gentle bus glue + limiter
pk = np.percentile(np.abs(mix), 99.9)
mix = mix / pk * 0.7
mix = np.where(np.abs(mix) > 0.7, np.sign(mix) * (0.7 + 0.3 * np.tanh((np.abs(mix) - 0.7) / 0.3)), mix)
fade_in = np.minimum(1, np.arange(N) / (0.3 * SR))
end_i = int(TOTAL * SR)
fade_out = np.ones(N); fade_out[end_i - int(1.2 * SR):end_i] = np.linspace(1, 0, int(1.2 * SR)); fade_out[end_i:] = 0
mix = mix * fade_in * fade_out
mix = mix[:, :end_i]
mix = mix / np.max(np.abs(mix)) * 0.89

def write(path, x):
    x = np.clip(x, -1, 1)
    y = (x.T * 8388607).astype(np.int32)
    b = np.zeros((y.shape[0], y.shape[1], 3), np.uint8)
    for k in range(3): b[..., k] = (y >> (8 * k)) & 0xFF
    with wave.open(path, 'wb') as w:
        w.setnchannels(x.shape[0]); w.setsampwidth(3); w.setframerate(SR); w.writeframes(b.tobytes())

M = ROOT + '08_MUSIC/'
write(M + 'gora_music_full.wav', mix)
w = whoosh(0.7); write(M + 'sfx_whoosh.wav', np.stack([w, w]) / np.max(np.abs(w)) * 0.7)
print('music ok', mix.shape[1] / SR, 's')
