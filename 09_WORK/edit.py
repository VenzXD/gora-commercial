# GORA commercial: shared timeline for the H (16:9) and V (9:16) versions
# All times in seconds on the output timeline; FPS = 25.
FPS = 25
ROOT = 'D:/agro-work/commercial/'
F = ROOT + '02_FOOTAGE/'
NF = F + 'New folder/'
import glob, os

def src(name):
    if name.startswith('C37'):
        return F + name + '.MP4'
    hits = glob.glob(NF + '*/' + name + '*.mp4')
    assert hits, name
    return hits[0]

INT = 'C3703'
# soundbites: (src_in, src_out) in C3703
SB = [(23.95, 72.20), (293.30, 363.95), (401.45, 433.75)]

# VO slot texts (voice to be recorded later; slots are sized at ~2.6 words/s)
VO_TEXT = [
 "Schimbările climatice și fenomenele meteorologice extreme îi determină pe agricultori să caute soluții tot mai eficiente pentru protejarea culturilor. GORA Technology Group este o companie autohtonă, cu fabrică de producere în Strășeni, care dezvoltă sere și sisteme de protecție pentru vii și livezi.",
 "Pe lângă sistemele de protecție, compania produce și sere retractabile, al căror acoperiș se deschide complet. Acestea permit cultivarea pomilor și arbuștilor fructiferi în extrasezon.",
 "Sistemele pot integra și alte echipamente, precum ecrane termice, senzori, stații meteo și instalații pentru automatizare. Reprezentanții companiei spun că soluțiile sunt concepute în funcție de riscurile și necesitățile fiecărui fermier. Producătorul oferă, de asemenea, garanție, piese de schimb și servicii de mentenanță.",
 "Compania activează pe piață de trei ani și continuă să dezvolte tehnologii adaptate condițiilor agricole din Republica Moldova.",
]

OPEN = 4.0
VO_BASE = [17.0, 11.0, 17.0, 8.0]        # slot lengths the shot / chip offsets were designed for
# recorded voice-over (makevo.py -> 04_AUDIO/vo1..4.wav + 09_WORK/vo_words.json): slots grow to fit the voice
import json, wave, math
VO_WORDS = json.load(open(ROOT + '09_WORK/vo_words.json', encoding='utf-8')) if os.path.exists(ROOT + '09_WORK/vo_words.json') else None
def _vo_len(k):
    p = ROOT + f'04_AUDIO/vo{k + 1}.wav'
    if not os.path.exists(p): return VO_BASE[k]
    with wave.open(p) as w: d = w.getnframes() / w.getframerate()
    return max(VO_BASE[k], math.ceil((d + 0.3 + 0.9) * 4) / 4)    # 0.3 s lead-in + ~0.9 s air before the next part
VO_LEN = [_vo_len(k) for k in range(4)]
VO_IN = 0.3                                 # voice starts this far into its slot (render.py)
END = 6.0

def build_segments():
    segs = []; t = 0.0
    def add(kind, dur, **kw):
        nonlocal t
        segs.append(dict(kind=kind, t0=round(t, 3), t1=round(t + dur, 3), **kw)); t += dur
    add('open', OPEN)
    add('vo', VO_LEN[0], i=0)
    add('sb', SB[0][1] - SB[0][0], i=0)
    add('vo', VO_LEN[1], i=1)
    add('sb', SB[1][1] - SB[1][0], i=1)
    add('vo', VO_LEN[2], i=2)
    add('sb', SB[2][1] - SB[2][0], i=2)
    add('vo', VO_LEN[3], i=3)
    add('end', END)
    return segs

SEGS = build_segments()
TOTAL = SEGS[-1]['t1']
SEG = {(s['kind'], s.get('i')): s for s in SEGS}

def sbt(i):  # output start of soundbite i
    return SEG[('sb', i)]['t0']

def V(k, x):      # offset x (designed for VO_BASE) inside VO slot k, stretched to the actual slot length
    return SEG[('vo', k)]['t0'] + x * VO_LEN[k] / VO_BASE[k]

def W(k, word, default):   # output time of the first word starting with `word` in VO slot k
    if VO_WORDS:
        for a, b, t in VO_WORDS[k]:
            if t.lower().startswith(word.lower()): return SEG[('vo', k)]['t0'] + VO_IN + a
    return V(k, default)

def vend(k): return SEG[('vo', k)]['t1']

# ---- shot list ----------------------------------------------------------
# Each shot: (t_end, spec). Shots run back to back from 0.
# spec keys:
#   s: source clip name (or 'INT' = interview, synced to soundbite audio)
#   i: source in-point (s)          sp: speed (0.6 = slow motion), default 1 (C37) / 0.6 (A75, DJI)
#   cy: H version, vertical crop centre (0..1) for 2160x3840 clips; cy2 = end value for a slow pan
#   cx: V version, horizontal crop centre (0..1) for 1920x1080 clips
#   V: override spec for the vertical version
#   blur: blurred background (end card)
def shots():
    s0, s1, s2 = sbt(0), sbt(1), sbt(2)
    v0, v1, v2, v3 = (SEG[('vo', k)]['t0'] for k in range(4))
    e0 = SEG[('end', None)]['t0']
    L = [
     # OPEN (logo reveal over aerial)
     (OPEN,      dict(s='DJI_20261001140516_0003', i=140, cy=.5, cy2=.42)),
     # VO1
     (V(0, 3.5),    dict(s='DJI_20261001131420_0001', i=90, cy=.55, cy2=.47)),
     (V(0, 6.5),    dict(s='A75_C2242', i=1, cy=.30, cy2=.38)),
     (V(0, 9.5),    dict(s='A75_C2243', i=4.5, cy=.45, cy2=.52)),
     (V(0, 13.0),   dict(s='A75_C2270', i=1.5, cy=.45, cy2=.38)),          # installation rig (producer)
     (s0,        dict(s='A75_C2238', i=.5, cy=.42, cy2=.36)),
     # SB1
     (s0+7.0,    dict(s='INT')),
     (s0+12.2,   dict(s='C3716', i=9.5, cx=.42, V=dict(s='C3732', i=.3, sp=.8))),
     (s0+15.6,   dict(s='A75_C2263', i=.5, cy=.35, cy2=.45)),
     (s0+18.8,   dict(s='A75_C2246', i=4.5, cy=.40, cy2=.30)),
     (s0+24.2,   dict(s='INT')),
     (s0+27.5,   dict(s='C3711', i=4, cx=.42, V=dict(s='C3736', i=.3, sp=.8))),
     (s0+31.3,   dict(s='C3719', i=2, cx=.45, V=dict(s='C3734', i=.3, sp=.8))),   # wide demo of the retractable roof
     (s0+40.5,   dict(s='INT')),
     (s0+44.3,   dict(s='A75_C2256', i=1, cy=.40, cy2=.48)),
     (v1,        dict(s='A75_C2261', i=1.5, cy=.55, cy2=.48)),
     # VO2: retractable greenhouses
     (V(1, 3.75),   dict(s='A75_C2241', i=3.75, cy=.35, cy2=.45)),
     (V(1, 7.35),   dict(s='A75_C2240', i=5.25, cy=.40, cy2=.32)),
     (s1,        dict(s='A75_C2260', i=1.5, cy=.55, cy2=.62)),
     # SB2
     (s1+6.25,   dict(s='INT')),
     (s1+9.75,   dict(s='C3718', i=2, cx=.45, V=dict(s='C3735', i=.3, sp=.8))),
     (s1+13.35,  dict(s='C3717', i=1, cx=.40, V=dict(s='C3738', i=.3, sp=.8))),
     (s1+16.75,  dict(s='A75_C2244', i=1, cy=.40, cy2=.50)),
     (s1+21.25,  dict(s='A75_C2245', i=.5, cy=.38, cy2=.30)),
     (s1+28.25,  dict(s='INT')),
     (s1+31.75,  dict(s='A75_C2262', i=.5, cy=.45, cy2=.38)),
     (s1+35.25,  dict(s='A75_C2255', i=1, cy=.50, cy2=.42)),            # wide rows (variety)
     (s1+38.75,  dict(s='DJI_20261001140516_0003', i=250, cy=.5, cy2=.42)),
     (s1+46.25,  dict(s='INT')),
     (s1+49.75,  dict(s='A75_C2252', i=1, cy=.45, cy2=.38)),
     (s1+56.25,  dict(s='INT')),
     (s1+60.25,  dict(s='DJI_20261001131420_0001', i=20, cy=.5, cy2=.58)),
     (s1+63.75,  dict(s='DJI_20261001131744_0002', i=22.5, cy=.5, cy2=.42)),
     (s1+67.25,  dict(s='DJI_20261001131744_0002', i=85, cy=.45, cy2=.38)),
     (v2,        dict(s='INT')),
     # VO3: integrated equipment + warranty/service
     (V(2, 3.5),    dict(s='A75_C2264', i=3.75, cy=.35, cy2=.45)),
     (V(2, 7.0),    dict(s='A75_C2236', i=1, cy=.62, cy2=.55)),
     (V(2, 10.5),   dict(s='A75_C2268', i=8, cy=.45, cy2=.40, V=dict(s='A75_C2277', i=3.75))),   # with the installation rig
     (V(2, 13.7),   dict(s='A75_C2273', i=1, cy=.55, cy2=.48)),
     (s2,        dict(s='A75_C2271', i=1, cy=.45, cy2=.52)),
     # SB3: price
     (s2+7.6,    dict(s='INT')),
     (s2+11.6,   dict(s='A75_C2279', i=8.2, cy=.50, cy2=.50)),           # orchard under the system (slider move)
     (s2+19.1,   dict(s='INT')),
     (s2+22.7,   dict(s='A75_C2237', i=1, cy=.35, cy2=.42)),
     (s2+26.3,   dict(s='A75_C2239', i=1, cy=.45, cy2=.38)),
     (v3,        dict(s='INT')),
     # OUTRO
     (V(3, 4.0),    dict(s='DJI_20261001141119_0005', i=25, cy=.5, cy2=.58)),
     (e0,        dict(s='DJI_20261001155551_0006', i=33, cy=.5, cy2=.42)),
     # END CARD
     (TOTAL,     dict(s='DJI_20261001140516_0003', i=160, cy=.5, cy2=.46, blur=True)),
    ]
    out = []; t = 0.0
    for t1, spec in L:
        out.append(dict(t0=round(t, 3), t1=round(t1, 3), **spec)); t = t1
    return out

SHOTS = shots()

# ---- graphics cues -------------------------------------------------------
def cues():
    s0, s1, s2 = sbt(0), sbt(1), sbt(2)
    v0, v1, v2, v3 = (SEG[('vo', k)]['t0'] for k in range(4))
    e0 = SEG[('end', None)]['t0']
    return [
     dict(kind='open', t0=0.0, t1=OPEN),
     dict(kind='chip', t0=V(0, 0.6),  t1=W(0, 'Gora', 9.0) - 0.5,  label='SOLUȚII PENTRU FERMIERI', text='Protecție împotriva fenomenelor extreme'),
     dict(kind='chip', t0=W(0, 'Gora', 9.6),  t1=vend(0) - 0.6, label='PRODUCĂTOR AUTOHTON', text='Fabrică de producere în Strășeni'),
     dict(kind='lower', t0=s0+0.6, t1=s0+6.4, name='Grigore Munteanu', title='Reprezentant Gora Technology Group'),
     dict(kind='chip', t0=V(1, 0.6),  t1=vend(1) - 0.6, label='SERE RETRACTABILE', text='Acoperiș care se deschide complet'),
     dict(kind='lower', t0=s1+0.5, t1=s1+5.6, name='Grigore Munteanu', title='Reprezentant Gora Technology Group'),
     dict(kind='chip', t0=V(2, 0.6),  t1=W(2, 'Reprezentan', 8.2) + 0.6,  label='SISTEME INTEGRATE', text='Ecrane termice · Senzori · Stații meteo · Automatizare'),
     dict(kind='chip', t0=W(2, 'Produc', 9.2) - 0.1,  t1=vend(2) - 0.6, label='SUPORT COMPLET', text='Garanție · Piese de schimb · Mentenanță'),
     dict(kind='price', t0=s2+2.6, t1=s2+8.6),
     dict(kind='chip', t0=V(3, 0.5),  t1=vend(3) - 0.4,  label='DE 3 ANI PE PIAȚĂ', text='Tehnologii adaptate agriculturii din Moldova'),
     dict(kind='end', t0=e0, t1=TOTAL),
    ]

CUES = cues()

# caption corrections (display text only; timings come from whisper words)
FIX = [
 (('firmierilor',), ('fermierilor',)),
 (('brevietul',), ('brevetul',)),
 (('climatirice',), ('climatice',)),
 (('asigură',), ('asigure',)),
 (('înfermierii',), ('fermierii',)),
 (('că', 'îți', 'poți'), ('poți',)),
 (('îți', 'poți'), ('poți',)),
 (('prinsuri.',), ('riscuri.',)),
 (('coapti,',), ('coapte,',)),
 (('într', '-un'), ('într-un',)),
 (('erigare', 'după', 'ulterior.'), ('irigare', 'ulterior.')),
 (('livezele,',), ('livezile,',)),
 (('dar', 'paviem', 'nu'), ('dar', 'nu')),
 (('antigrindină,',), ('anti-grindină,',)),
 (('antiploaie.',), ('anti-ploaie.',)),
 (('Și', 'totodată'), ('Și', 'totodată')),
 (('strășeni,',), ('Strășeni,',)),
 (('Gora',), ('GORA',)),
 (('adapte',), ('adaptate',)),
]

if __name__ == '__main__':
    for s in SEGS: print(s)
    print('TOTAL', TOTAL)
    for sh in SHOTS:
        d = sh['t1'] - sh['t0']
        flag = '  <-- SHORT' if d < 1.5 else ''
        print(f"{sh['t0']:7.2f}-{sh['t1']:7.2f} ({d:5.2f}) {sh['s']}{flag}")
