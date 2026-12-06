# Shot report: shake of the source window each shot uses, and the steadiest window of the same length in that clip.
# usage: shotplan.py H|V
import sys, json
import numpy as np
sys.path.insert(0, 'D:/agro-work/commercial/09_WORK')
from edit import SHOTS, ROOT

VER = sys.argv[1]
AN = json.load(open(ROOT + '09_WORK/analysis.json', encoding='utf-8'))

def jitter_series(a):
    from scipy.ndimage import gaussian_filter1d
    m = np.array(a['motion']); f = a['afps']
    short = min(a['w'], a['h']) * (480 / max(a['w'], a['h']))
    traj = np.cumsum(m, 0)
    jit = traj - gaussian_filter1d(traj, max(1.0, f * 0.12), axis=0, mode='nearest')
    return np.hypot(jit[:, 0], jit[:, 1]) / short * 100, f

def win(j, f, t0, d):
    a, b = int(t0 * f), int((t0 + d) * f)
    seg = j[a:max(b, a + 1)]
    return float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 9.9

for k, sh0 in enumerate(SHOTS):
    sh = dict(sh0)
    if VER == 'V' and 'V' in sh: sh.update(sh['V'])
    if sh['s'] == 'INT': continue
    a = AN.get(sh['s'])
    d_out = sh['t1'] - sh['t0']
    sp = sh.get('sp', 1.0 if sh['s'].startswith('C37') else 0.6)
    d = d_out * sp
    if not a: print(f'{k:2d} {sh["s"]:26s} no analysis'); continue
    j, f = jitter_series(a)
    cur = win(j, f, sh.get('i', 0), d)
    best = min(((win(j, f, t, d), t) for t in np.arange(0, max(0.01, a['dur'] - d - 0.1), 0.25)), default=(cur, 0))
    flag = '  <-- SHAKY' if cur > 0.25 else ''
    print(f'{k:2d} {sh["t0"]:6.1f} {sh["s"]:26s} in {sh.get("i", 0):6.2f} len {d:4.1f}s  shake {cur:5.2f}   best {best[0]:5.2f} @ {best[1]:6.2f}  (clip {a["dur"]:.1f}s){flag}')
