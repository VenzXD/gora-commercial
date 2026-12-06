# Shot-by-shot colour balancing.  usage: grade.py H|V  -> 09_WORK/grade_{VER}.json (+ grade_{VER}.jpg before/after)
# For every shot the exact source window used is sampled and a correction is computed so that all shots
# land on the same base: neutral white balance (estimated from bright low-chroma pixels: the white greenhouse
# film / fabric that is in almost every shot), normalised black & white points, matched mid-tone exposure and
# matched saturation. The common "look" (render.GRADE) is applied on top of this, identically for every shot.
import sys, os, json, subprocess
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, 'D:/agro-work/commercial/09_WORK')
from edit import SHOTS, SEGS, SB, FPS, ROOT, src

VER = sys.argv[1]
WB_STRENGTH = 0.80        # how far towards neutral (keep a hint of the original light)
EXPO_STRENGTH = 0.55
TARGET_MID = 0.40         # target geometric-mean luma (log average)
SAT_STRENGTH = 0.5

def grab(path, t0, dur, n=5):
    imgs = []
    for k in range(n):
        t = t0 + dur * (k + 0.5) / n
        tmp = ROOT + f'09_WORK/_g{os.getpid()}.png'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', path, '-frames:v', '1',
                        '-vf', 'scale=360:360:force_original_aspect_ratio=decrease', tmp], check=True)
        imgs.append(np.asarray(Image.open(tmp).convert('RGB')).astype(np.float32) / 255)
    return imgs

def luma(x): return 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]

def apply(x, p):
    b = np.array(p['black']); w = np.array(p['white'])
    y = np.clip((x - b) / (w - b), 0, 1)
    y = y ** (1 / p['gamma'])
    L = luma(y)[..., None]
    return np.clip(L + (y - L) * p['sat'], 0, 1)

def measure(imgs):
    px = np.concatenate([i.reshape(-1, 3) for i in imgs])
    L = luma(px)
    mx, mn = px.max(1), px.min(1)
    chroma = (mx - mn) / (mx + 1e-4)
    # illuminant: bright (but not clipped) low-chroma pixels
    sel = (L > np.percentile(L, 55)) & (mx < 0.985)
    if sel.sum() < 200: sel = L > np.percentile(L, 50)
    cthr = np.percentile(chroma[sel], 30)
    ill = px[sel & (chroma <= cthr)].mean(0)
    return dict(px=px, L=L, ill=ill,
                black=np.percentile(px, 0.5, axis=0), white=float(np.percentile(L, 99.6)))

def solve(m, sat_ref=None):
    ill = m['ill']; g = ill.mean() / ill                  # gains to neutralise the illuminant
    g = 1 + (g - 1) * WB_STRENGTH
    g = g / g[1]                                          # keep green fixed, move red / blue
    g = np.clip(g, 0.82, 1.22)
    white = float(np.clip(m['white'], 0.80, 1.0))
    black = np.clip(m['black'] * 0.7, 0, 0.045)
    wch = np.clip(white / g, 0.55, 1.4)
    p = dict(black=black.tolist(), white=wch.tolist(), gamma=1.0, sat=1.0)
    # exposure: median luma towards target
    y = apply(m['px'][None], p)[0]
    med = float(np.exp(np.mean(np.log(luma(y) + 0.01))) - 0.01)
    want = med + (TARGET_MID - med) * EXPO_STRENGTH
    p['gamma'] = float(np.clip(np.log(max(med, 1e-3)) / np.log(max(want, 1e-3)), 0.84, 1.25))
    y = apply(m['px'][None], p)[0]
    L = luma(y)[:, None]
    p['_sat_now'] = float(np.mean(np.abs(y - L)))
    return p

def sat_fix(p, ref):
    s = p['_sat_now']
    k = (ref / max(s, 1e-4)) ** SAT_STRENGTH
    p['sat'] = float(np.clip(k, 0.88, 1.15))

if __name__ == '__main__':
    items = []
    for k, sh0 in enumerate(SHOTS):
        sh = dict(sh0)
        if VER == 'V' and 'V' in sh: sh.update(sh['V'])
        dur = sh['t1'] - sh['t0']
        if sh['s'] == 'INT':
            items.append((k, 'INT', None, None)); continue
        sp = sh.get('sp', 1.0 if sh['s'].startswith('C37') else 0.6)
        items.append((k, sh['s'], sh.get('i', 0), dur * sp))
    res = {}; meas = {}
    # interview: one correction for the whole interview (sampled over all three soundbites)
    imgs = []
    for a, b in SB: imgs += grab(src('C3703'), a, b - a, 3)
    meas['INT'] = (measure(imgs), imgs)
    for k, s, i, d in items:
        if s == 'INT': continue
        imgs = grab(src(s), i, d, 4)
        meas[k] = (measure(imgs), imgs)
        print('measured', k, s, flush=True)
    sol = {key: solve(m) for key, (m, _) in meas.items()}
    ref = float(np.median([p['_sat_now'] for p in sol.values()]))
    for key, p in sol.items():
        sat_fix(p, ref)
    out = {}
    for k, s, i, d in items:
        p = sol['INT'] if s == 'INT' else sol[k]
        out[str(k)] = {kk: v for kk, v in p.items() if not kk.startswith('_')}
    json.dump(out, open(ROOT + f'09_WORK/grade_{VER}.json', 'w'), indent=1)
    # before / after sheet
    keys = ['INT'] + [k for k, s, i, d in items if s != 'INT']
    tw = 230; rows = []
    for key in keys:
        m, imgs = meas[key]; im = imgs[len(imgs) // 2]
        a = Image.fromarray((im * 255).astype(np.uint8)); b = Image.fromarray((apply(im, sol[key]) * 255).astype(np.uint8))
        a.thumbnail((tw, tw)); b.thumbnail((tw, tw))
        rows.append((key, a, b))
    cols = 4; cw = tw * 2 + 14; ch = tw + 18
    sheet = Image.new('RGB', (cols * cw, ((len(rows) + cols - 1) // cols) * ch), (30, 30, 30))
    d = ImageDraw.Draw(sheet)
    for n, (key, a, b) in enumerate(rows):
        x, y = (n % cols) * cw, (n // cols) * ch
        sheet.paste(a, (x, y)); sheet.paste(b, (x + tw + 4, y))
        d.text((x + 2, y + tw + 2), f'{key}', fill=(255, 255, 0))
    sheet.save(ROOT + f'09_WORK/grade_{VER}.jpg', quality=88)
    for key in keys:
        p = sol[key]
        print(key, 'wb', [round(p['white'][c], 3) for c in range(3)], 'blk', [round(v, 3) for v in p['black']],
              'gam', round(p['gamma'], 3), 'sat', round(p['sat'], 3))
    try: os.remove(ROOT + f'09_WORK/_g{os.getpid()}.png')
    except OSError: pass
