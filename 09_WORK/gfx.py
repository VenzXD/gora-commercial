# Graphics layer for the GORA commercial -> full-frame RGBA PNG sequence per version.
# usage: gfx.py H|V
import sys, os, json, math, shutil
sys.path.insert(0, 'D:/agro-work/commercial/09_WORK')
from edit import CUES, SEGS, SEG, TOTAL, FPS, ROOT, SB, FIX, sbt, VO_WORDS, VO_IN
from PIL import Image, ImageDraw, ImageFont, ImageFilter

VER = sys.argv[1]
W, H = (1920, 1080) if VER == 'H' else (1080, 1920)
OUT = ROOT + f'07_GRAPHICS/gfx_{VER}/'
B = ROOT + '03_BRAND/'
FD = 'C:/Windows/Fonts/'
def font(w, s): return ImageFont.truetype(FD + f'Poppins-{w}.ttf', s)

GREEN = (125, 184, 94); GREEN_D = (78, 138, 53); RED = (210, 78, 84)
GREY = (89, 86, 82); INK = (30, 36, 33); DARK = (14, 26, 20)

# ---------- helpers ----------
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def p(t, a, b): return clamp((t - a) / (b - a)) if b > a else float(t >= a)
def eo3(x): return 1 - (1 - x) ** 3
def ei3(x): return x ** 3
def eback(x, s=1.70158): x -= 1; return x * x * ((s + 1) * x + s) + 1

def with_alpha(im, a):
    if a >= 0.999: return im
    im = im.copy(); al = im.getchannel('A').point(lambda v: int(v * a)); im.putalpha(al); return im

def text_w(f, s, sp=0):
    return f.getlength(s) + sp * max(0, len(s) - 1)

def draw_text(d, xy, s, f, fill, sp=0):
    if sp == 0:
        d.text(xy, s, font=f, fill=fill); return
    x, y = xy
    for ch in s:
        d.text((x, y), ch, font=f, fill=fill); x += f.getlength(ch) + sp

def draw_rich(d, xy, s, f, fill, accent):
    """draw text where ' · ' separators are coloured with accent"""
    x, y = xy
    parts = s.split(' · ')
    for k, part in enumerate(parts):
        d.text((x, y), part, font=f, fill=fill); x += f.getlength(part)
        if k < len(parts) - 1:
            d.text((x, y), ' · ', font=f, fill=accent); x += f.getlength(' · ')

def wrap_rich(s, f, maxw):
    """wrap on ' · ' separators first, then on words"""
    toks = s.split(' ')
    lines, cur = [], ''
    for t in toks:
        nxt = (cur + ' ' + t).strip()
        if f.getlength(nxt) <= maxw: cur = nxt
        else:
            if cur.endswith(' ·'): cur = cur[:-2]
            lines.append(cur); cur = t if t != '·' else ''
    if cur: lines.append(cur)
    return [l.strip(' ·') for l in lines]

# ---------- assets ----------
LOGO_W = Image.open(B + 'gora-logo-white.png').convert('RGBA')
LOGO_C = Image.open(B + 'gora-logo-color.png').convert('RGBA')
MARK_C = Image.open(B + 'gora-mark-color.png').convert('RGBA')

def split_logo(lg):
    a = lg.getchannel('A'); w, h = lg.size
    import numpy as np
    cols = list(np.asarray(a).sum(axis=0))
    # first empty run after the mark
    x = int(w * 0.12)
    while x < w and cols[x] > 0: x += 1
    gap0 = x
    while x < w and cols[x] == 0: x += 1
    return lg.crop((0, 0, gap0, h)), lg.crop((x, 0, w, h)), x

MARK_PART, WORD_PART, WORD_X = split_logo(LOGO_W)

def scaled(im, w):
    return im.resize((int(w), int(round(im.height * w / im.width))), Image.LANCZOS)

_cache = {}
def cached(key, fn):
    if key not in _cache: _cache[key] = fn()
    return _cache[key]

# ---------- elements (each draws onto canvas `cv` for local time `lt` of a cue) ----------
def el_open(cv, lt, dur, cue):
    # soft vignette for legibility
    a_bg = eo3(p(lt, 0.0, 0.5)) * (1 - p(lt, dur - 0.6, dur))
    vig = cached('vig', lambda: make_vignette(0.55))
    cv.alpha_composite(with_alpha(vig, a_bg))
    lw = 900 if VER == 'H' else 820
    sc = lw / LOGO_W.width
    out = p(lt, dur - 0.7, dur)
    grow = 1 + 0.05 * eo3(out)
    fade = 1 - eo3(out)
    cx, cy = W // 2, (H // 2 - 20 if VER == 'H' else int(H * 0.45))
    lh = LOGO_W.height * sc
    x0 = cx - lw * grow / 2; y0 = cy - lh * grow / 2
    # mark: pop in
    pm = p(lt, 0.40, 1.00)
    if pm > 0:
        s = eback(pm) * grow
        mk = scaled(MARK_PART, MARK_PART.width * sc * s)
        mx = x0 + MARK_PART.width * sc * grow / 2 - mk.width / 2
        my = y0 + lh * grow / 2 - mk.height / 2
        cv.alpha_composite(with_alpha(mk, min(1, pm * 2) * fade), (int(mx), int(my)))
    # wordmark: wipe in left->right
    pw = eo3(p(lt, 0.80, 1.55))
    if pw > 0:
        wd = scaled(WORD_PART, WORD_PART.width * sc * grow)
        wx = x0 + WORD_X * sc * grow
        cut = int(wd.width * pw)
        if cut > 0:
            part = wd.crop((0, 0, cut, wd.height))
            off = int((1 - pw) * 30)
            cv.alpha_composite(with_alpha(part, fade), (int(wx) - off, int(y0)))
    # green underline
    pl = eo3(p(lt, 1.25, 1.95))
    if pl > 0:
        d = ImageDraw.Draw(cv)
        L = lw * 0.36 * pl * grow
        yy = int(y0 + lh * grow + 34)
        col = GREEN + (int(255 * fade),)
        d.rounded_rectangle((cx - L, yy, cx + L, yy + 6), radius=3, fill=col)

def make_vignette(strength):
    im = Image.new('L', (W // 8, H // 8), 0)
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            dx = (x - im.width / 2) / (im.width / 2); dy = (y - im.height / 2) / (im.height / 2)
            px[x, y] = int(255 * clamp(0.55 + 0.45 * (dx * dx + dy * dy) ** 0.8) * strength)
    im = im.resize((W, H), Image.BILINEAR)
    v = Image.new('RGBA', (W, H), DARK + (0,)); v.putalpha(im); return v

def el_lower(cv, lt, dur, cue):
    S = 1.0 if VER == 'H' else 0.92
    x0, y0 = (110, 835) if VER == 'H' else (56, 1418)
    fN, fT = font('SemiBold', int(46 * S)), font('Medium', int(28 * S))
    name, title = cue['name'], cue['title']
    ph = int(122 * S); bar = int(9 * S)
    mk = cached(('mk', S), lambda: scaled(MARK_C, 64 * S))
    tw = max(text_w(fN, name), text_w(fT, title))
    pw = int(tw + 44 * S + 40 * S + mk.width + 36 * S)
    out = dur - 0.5
    a_bar = eo3(p(lt, 0, 0.3)) * (1 - ei3(p(lt, out + 0.25, dur)))
    a_pan = eo3(p(lt, 0.12, 0.6)) * (1 - ei3(p(lt, out + 0.08, out + 0.42)))
    a_txt = eo3(p(lt, 0.35, 0.8)) * (1 - p(lt, out, out + 0.2))
    a_mk = eback(p(lt, 0.5, 0.85)) if lt < out else (1 - p(lt, out, out + 0.2))
    d = ImageDraw.Draw(cv)
    # shadow
    if a_pan > 0:
        sh = cached(('lsh', pw, ph), lambda: shadow_box(pw, ph, 14))
        cv.alpha_composite(with_alpha(sh, 0.45 * a_pan), (x0 + bar - 20, y0 - 12))
        d.rectangle((x0 + bar, y0, x0 + bar + int(pw * a_pan), y0 + ph), fill=(255, 255, 255, 242))
    if a_bar > 0:
        hh = ph * a_bar; cy = y0 + ph / 2
        d.rectangle((x0, cy - hh / 2, x0 + bar, cy + hh / 2), fill=GREEN + (255,))
    if a_txt > 0 and a_pan > 0:
        layer = Image.new('RGBA', cv.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(layer)
        dy = int((1 - a_txt) * 14 * S)
        tx = x0 + bar + int(36 * S)
        dl.text((tx, y0 + int(14 * S) + dy), name, font=fN, fill=INK + (255,))
        dl.text((tx, y0 + int(74 * S) + dy), title, font=fT, fill=GREEN_D + (255,))
        # clip to panel width
        clip = Image.new('L', cv.size, 0); ImageDraw.Draw(clip).rectangle((x0 + bar, y0, x0 + bar + int(pw * a_pan), y0 + ph), fill=int(255 * a_txt))
        layer.putalpha(min_alpha(layer.getchannel('A'), clip))
        cv.alpha_composite(layer)
        # divider + mark
        dx = x0 + bar + pw - mk.width - int(28 * S)
        if x0 + bar + pw * a_pan > dx:
            d.line((dx - int(18 * S), y0 + int(26 * S), dx - int(18 * S), y0 + ph - int(26 * S)), fill=(200, 200, 200, int(255 * a_txt)), width=2)
    if a_mk > 0 and a_pan > 0.95:
        m2 = scaled(mk, max(1, mk.width * max(0.01, a_mk)))
        dx = x0 + bar + pw - mk.width - int(28 * S)
        cv.alpha_composite(with_alpha(m2, clamp(a_mk)), (int(dx + mk.width / 2 - m2.width / 2), int(y0 + ph / 2 - m2.height / 2)))

def min_alpha(a, b):
    from PIL import ImageChops
    return ImageChops.darker(a, b)

def shadow_box(w, h, r):
    im = Image.new('RGBA', (w + 40, h + 40), (0, 0, 0, 0))
    ImageDraw.Draw(im).rectangle((20, 20, 20 + w, 20 + h), fill=(0, 0, 0, 160))
    return im.filter(ImageFilter.GaussianBlur(r))

def el_chip(cv, lt, dur, cue):
    S = 1.0 if VER == 'H' else 1.08
    fL, fT = font('SemiBold', int(23 * S)), font('Medium', int(42 * S))
    lab, txt = cue['label'], cue['text']
    sp = int(4 * S)
    padx, pady = int(34 * S), int(22 * S)
    maxw = (W - 2 * 110 - 2 * padx) if VER == 'H' else (W - 2 * 60 - 2 * padx)
    lines = [txt] if text_w(fT, txt) <= maxw else wrap_rich(txt, fT, maxw)
    lh = int(58 * S)
    tw = max([text_w(fL, lab, sp)] + [text_w(fT, l) for l in lines])
    bw = int(tw + 2 * padx + 8 * S); bh = int(pady + 34 * S + 10 * S + lh * len(lines) + pady - 4 * S)
    if VER == 'H': x0, y0 = 110, 1080 - 110 - bh
    else: x0, y0 = (W - bw) // 2, 1450
    out = dur - 0.45
    a = eo3(p(lt, 0, 0.45)) * (1 - ei3(p(lt, out, dur)))
    if a <= 0: return
    slide = int((1 - eo3(p(lt, 0, 0.45))) * -40 + ei3(p(lt, out, dur)) * -30) if VER == 'H' else 0
    rise = int((1 - eo3(p(lt, 0, 0.45))) * 30) if VER == 'V' else 0
    X, Y = x0 + slide, y0 + rise
    layer = Image.new('RGBA', (bw + 60, bh + 60), (0, 0, 0, 0))
    sh = cached(('csh', bw, bh), lambda: shadow_box(bw, bh, 16))
    layer.alpha_composite(with_alpha(sh, 0.55), (10, 10))
    d = ImageDraw.Draw(layer)
    ox, oy = 30, 30
    d.rounded_rectangle((ox, oy, ox + bw, oy + bh), radius=int(10 * S), fill=DARK + (196,))
    gb = eo3(p(lt, 0.1, 0.5))
    d.rounded_rectangle((ox, oy + bh * (1 - gb) / 2, ox + int(7 * S), oy + bh - bh * (1 - gb) / 2), radius=3, fill=GREEN + (255,))
    al = p(lt, 0.18, 0.5)
    draw_text(d, (ox + padx + int(6 * S), oy + pady), lab, fL, GREEN + (int(255 * al),), sp)
    # main text wipe
    tl = Image.new('RGBA', layer.size, (0, 0, 0, 0)); dt = ImageDraw.Draw(tl)
    for k, l in enumerate(lines):
        draw_rich(dt, (ox + padx + int(6 * S), oy + pady + int(40 * S) + k * lh), l, fT, (255, 255, 255, 255), GREEN + (255,))
    pw = eo3(p(lt, 0.28, 0.85))
    m = Image.new('L', layer.size, 0); ImageDraw.Draw(m).rectangle((0, 0, ox + padx + (tw + 10) * pw, layer.height), fill=255)
    tl.putalpha(min_alpha(tl.getchannel('A'), m))
    layer.alpha_composite(tl)
    cv.alpha_composite(with_alpha(layer, a), (X - 30, Y - 30))

def el_price(cv, lt, dur, cue):
    S = 1.0 if VER == 'H' else 1.1
    w, h = int(440 * S), int(300 * S)
    x0, y0 = (W - 120 - w, 120) if VER == 'H' else ((W - w) // 2, 1270)
    out = dur - 0.4
    pin = p(lt, 0, 0.45)
    s = eback(pin) * 0.15 + 0.85 if lt < out else 1.0
    a = clamp(pin * 2) * (1 - ei3(p(lt, out, dur)))
    if a <= 0: return
    card = Image.new('RGBA', (w + 60, h + 60), (0, 0, 0, 0))
    card.alpha_composite(cached(('psh', w, h), lambda: shadow_box(w, h, 18)), (10, 14))
    d = ImageDraw.Draw(card); ox = oy = 30
    d.rounded_rectangle((ox, oy, ox + w, oy + h), radius=int(14 * S), fill=(255, 255, 255, 246))
    d.rounded_rectangle((ox, oy, ox + w, oy + int(12 * S)), radius=int(6 * S), fill=GREEN + (255,))
    d.rectangle((ox, oy + int(6 * S), ox + w, oy + int(12 * S)), fill=GREEN + (255,))
    draw_text(d, (ox + int(34 * S), oy + int(38 * S)), 'PREȚ DE PORNIRE', font('SemiBold', int(21 * S)), GREY + (255,), int(3 * S))
    d.text((ox + int(34 * S), oy + int(86 * S)), 'de la', font=font('Light', int(40 * S)), fill=GREY + (255,))
    n = int(round(10 * eo3(p(lt, 0.25, 1.1))))
    fB = font('Bold', int(124 * S))
    num = f'{n} €'
    d.text((ox + int(30 * S), oy + int(118 * S)), num, font=fB, fill=GREEN_D + (255,))
    nx = ox + int(30 * S) + fB.getlength('10 €') + int(14 * S)
    d.text((nx, oy + int(196 * S)), '/ m²', font=font('Medium', int(44 * S)), fill=GREY + (255,))
    if s != 1.0:
        card = card.resize((int(card.width * s), int(card.height * s)), Image.LANCZOS)
    cx, cy = x0 + w / 2, y0 + h / 2
    cv.alpha_composite(with_alpha(card, a), (int(cx - card.width / 2), int(cy - card.height / 2)))

def globe_icon(sz, col):
    im = Image.new('RGBA', (sz * 4, sz * 4), (0, 0, 0, 0)); d = ImageDraw.Draw(im); s = sz * 4; lw = int(s * 0.07)
    d.ellipse((lw, lw, s - lw, s - lw), outline=col, width=lw)
    d.ellipse((s * 0.3, lw, s * 0.7, s - lw), outline=col, width=lw)
    d.line((lw, s / 2, s - lw, s / 2), fill=col, width=lw)
    d.line((s * 0.12, s * 0.28, s * 0.88, s * 0.28), fill=col, width=int(lw * 0.8))
    d.line((s * 0.12, s * 0.72, s * 0.88, s * 0.72), fill=col, width=int(lw * 0.8))
    return im.resize((sz, sz), Image.LANCZOS)

def phone_icon(sz, col):
    im = Image.new('RGBA', (sz * 4, sz * 4), (0, 0, 0, 0)); d = ImageDraw.Draw(im); s = sz * 4; lw = int(s * 0.07)
    d.rounded_rectangle((s * 0.24, lw, s * 0.76, s - lw), radius=int(s * 0.1), outline=col, width=lw)
    d.line((s * 0.42, s * 0.84, s * 0.58, s * 0.84), fill=col, width=lw)
    return im.resize((sz, sz), Image.LANCZOS)

def el_end(cv, lt, dur, cue):
    a_bg = eo3(p(lt, 0, 0.5))
    bg = cached('endbg', make_endbg)
    cv.alpha_composite(with_alpha(bg, a_bg))
    # drifting brand outlines
    deco = cached('deco', make_deco)
    for k, (dx, dy, sc0, rot0, col) in enumerate(DECO):
        s = sc0 * (1 + 0.04 * lt / dur); r = rot0 + 6 * lt / dur * (1 if k % 2 else -1)
        im = deco[k].rotate(r, resample=Image.BICUBIC, expand=True)
        im = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
        cv.alpha_composite(with_alpha(im, a_bg), (int(dx - im.width / 2), int(dy - im.height / 2)))
    lw = 760 if VER == 'H' else 820
    pl = eo3(p(lt, 0.2, 0.9))
    if pl > 0:
        lg = cached(('endlogo', lw), lambda: scaled(LOGO_W, lw))
        s = 0.92 + 0.08 * pl
        l2 = lg.resize((int(lg.width * s), int(lg.height * s)), Image.LANCZOS)
        cy = 400 if VER == 'H' else 720
        cv.alpha_composite(with_alpha(l2, pl), (W // 2 - l2.width // 2, cy - l2.height // 2))
    d = ImageDraw.Draw(cv)
    pd = eo3(p(lt, 0.75, 1.25))
    ly = 600 if VER == 'H' else 1000
    if pd > 0:
        L = 200 * pd
        d.rounded_rectangle((W / 2 - L, ly, W / 2 + L, ly + 5), radius=2, fill=GREEN + (255,))
    fC = font('Medium', 50 if VER == 'H' else 56)
    items = [('globe', 'gora.md'), ('phone', '+373 799 66 599')]
    isz = 52 if VER == 'H' else 58
    icons = {'globe': cached(('gi', isz), lambda: globe_icon(isz, GREEN + (255,))), 'phone': cached(('pi', isz), lambda: phone_icon(isz, GREEN + (255,)))}
    gap = 22
    widths = [isz + gap + fC.getlength(t) for _, t in items]
    for k, (ic, t) in enumerate(items):
        pa = eo3(p(lt, 0.95 + k * 0.18, 1.5 + k * 0.18))
        if pa <= 0: continue
        if VER == 'H':
            total = sum(widths) + 110
            x = W / 2 - total / 2 + (0 if k == 0 else widths[0] + 110); y = 660
        else:
            x = W / 2 - widths[k] / 2; y = 1080 + k * 110
        yy = int(y + (1 - pa) * 20)
        lay = Image.new('RGBA', cv.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
        lay.alpha_composite(icons[ic], (int(x), yy + 8))
        dl.text((x + isz + gap, yy), t, font=fC, fill=(255, 255, 255, 255))
        cv.alpha_composite(with_alpha(lay, pa))

def make_endbg():
    im = Image.new('RGBA', (W, H)); px = []
    top, bot = (12, 24, 18, 215), (8, 16, 12, 240)
    g = Image.linear_gradient('L').resize((W, H))
    a = Image.new('RGBA', (W, H), top); b = Image.new('RGBA', (W, H), bot)
    return Image.composite(b, a, g)

DECO = []
def make_deco():
    global DECO
    shapes = []
    if VER == 'H':
        DECO = [(1700, 160, 1.0, 45, GREEN), (210, 930, 1.3, 45, RED), (1800, 980, 0.6, 45, (200, 200, 200))]
    else:
        DECO = [(930, 260, 1.0, 45, GREEN), (140, 1700, 1.3, 45, RED), (1000, 1800, 0.6, 45, (200, 200, 200))]
    for _, _, _, _, col in DECO:
        s = 420; im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle((20, 20, s - 20, s - 20), radius=90, outline=col + (40,), width=18)
        shapes.append(im)
    return shapes

# ---------- V only: logo bug + captions ----------
def bug_img():
    lg = scaled(LOGO_W, 300)
    sh = Image.new('RGBA', (lg.width + 40, lg.height + 40), (0, 0, 0, 0))
    blk = Image.new('RGBA', lg.size, (0, 0, 0, 255)); blk.putalpha(lg.getchannel('A').point(lambda v: int(v * 0.55)))
    sh.alpha_composite(blk, (20, 22)); sh = sh.filter(ImageFilter.GaussianBlur(8))
    sh.alpha_composite(lg, (20, 20)); return sh

WEAK = {'ca','să','de','la','și','a','o','un','în','cu','pe','că','care','din','pentru','mai','nu','ne','se','le','el','îl','au','are','fi','poate','poți','această','acest','aceste','toate','foarte'}
HL = {'10', 'euro', 'brevetat,', 'retractabil,', 'retractabil', 'inovativ', 'șgheab.', 'seră,', 'automatizat,', 'digitalizat.', 'grindină,', 'arșiță.', 'înghețurile'}

def build_captions():
    words = json.load(open(ROOT + '09_WORK/sb_words.json', encoding='utf-8'))
    caps = []
    # groups: (words in source time, output time of source t=s0, s0, s1)
    groups = [(ws, sbt(i), SB[i][0], SB[i][1]) for i, ws in enumerate(words)]
    for k, ws in enumerate(VO_WORDS or []):          # recorded voice-over: word times are relative to vo{k}.wav
        groups.append((ws, SEG[('vo', k)]['t0'] + VO_IN, 0.0, ws[-1][1] + 0.3))
    for ws, T0, s0, s1 in groups:
        toks = [[a, b, t] for a, b, t in ws if t]
        # apply fixes
        k = 0; fixed = []
        while k < len(toks):
            done = False
            for old, new in FIX:
                n = len(old)
                if tuple(x[2] for x in toks[k:k + n]) == old:
                    a, b = toks[k][0], toks[k + n - 1][1]
                    step = (b - a) / len(new)
                    for j, nw in enumerate(new): fixed.append([a + j * step, a + (j + 1) * step, nw])
                    k += n; done = True; break
            if not done: fixed.append(toks[k]); k += 1
        fixed = [w for w in fixed if s0 - 0.6 <= w[0] < s1]
        # chunk
        chunk = []
        def flush():
            if chunk: caps.append([T0 + chunk[0][0] - s0, T0 + chunk[-1][1] - s0, [w[2] for w in chunk]])
        for w in fixed:
            txt = ' '.join(x[2] for x in chunk + [w])
            weak = chunk and chunk[-1][2].lower() in WEAK
            if chunk and ((len(txt) > 40 or len(chunk) >= 7) and not weak or len(txt) > 50):
                flush(); chunk = []
            chunk.append(w)
            if w[2][-1] in '.,?!' and len(' '.join(x[2] for x in chunk)) > 16:
                flush(); chunk = []
        flush()
    # timing: show until next caption (max +0.6s gap), clipped to soundbite end
    caps.sort(key=lambda c: c[0])
    sb_ends = sorted(T0 + s1 - s0 for ws, T0, s0, s1 in groups)
    for k, c in enumerate(caps):
        end_lim = min([e for e in sb_ends if e >= c[0] - 0.01] or [c[1]])
        nxt = caps[k + 1][0] if k + 1 < len(caps) else 1e9
        c[1] = min(max(c[1] + 0.25, c[1]), nxt - 0.02, end_lim)
        if nxt - c[1] < 0.6: c[1] = min(nxt - 0.02, end_lim)
        c[0] = max(c[0] - 0.08, caps[k - 1][1] + 0.02 if k else 0)
    return caps

def cap_img(words):
    f = font('SemiBold', 54); maxw = 940
    lines, cur = [], []
    for w in words:
        if cur and f.getlength(' '.join(cur + [w])) > maxw: lines.append(cur); cur = []
        cur.append(w)
    lines.append(cur)
    lh = 72; hgt = lh * len(lines) + 30
    im = Image.new('RGBA', (W, hgt + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for li, ln in enumerate(lines):
        tw = f.getlength(' '.join(ln)); x = (W - tw) / 2; y = 20 + li * lh
        for w in ln:
            col = GREEN + (255,) if w.lower().strip('.,') in {h.strip('.,') for h in HL} else (255, 255, 255, 255)
            d.text((x, y), w, font=f, fill=col, stroke_width=4, stroke_fill=(0, 0, 0, 200))
            x += f.getlength(w + ' ')
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); blk = Image.new('RGBA', im.size, (0, 0, 0, 255))
    blk.putalpha(im.getchannel('A').point(lambda v: int(v * 0.5))); sh.alpha_composite(blk, (0, 4))
    sh = sh.filter(ImageFilter.GaussianBlur(6)); sh.alpha_composite(im); return sh

# ---------- frame loop ----------
DRAW = dict(open=el_open, lower=el_lower, chip=el_chip, price=el_price, end=el_end)
ANIM_IN = dict(open=99, lower=0.9, chip=0.9, price=1.15, end=99)
ANIM_OUT = dict(open=0, lower=0.5, chip=0.45, price=0.4, end=0)

def main():
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    nfr = int(round(TOTAL * FPS))
    caps = build_captions() if VER == 'V' else []
    if VER == 'V':
        json.dump(caps, open(ROOT + '09_WORK/captions_V.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    bug = bug_img() if VER == 'V' else None
    o_end = [s for s in SEGS if s['kind'] == 'open'][0]['t1']
    e_beg = [s for s in SEGS if s['kind'] == 'end'][0]['t0']
    cap_cache = {}
    seen = {}
    n_render = 0
    for f in range(nfr):
        t = f / FPS
        key = []
        active = []
        for ci, c in enumerate(CUES):
            if c['t0'] <= t < c['t1']:
                lt = t - c['t0']; dur = c['t1'] - c['t0']
                k = c['kind']
                hold = ANIM_IN[k] <= lt < dur - ANIM_OUT[k]
                key.append((ci, 'H' if hold else f))
                active.append((c, lt, dur))
        bug_a = 0
        if VER == 'V':
            bug_a = p(t, o_end - 0.3, o_end + 0.2) * (1 - p(t, e_beg - 0.1, e_beg + 0.3))
            if bug_a > 0: key.append(('bug', round(bug_a, 2)))
            for ci, c in enumerate(caps):
                if c[0] <= t < c[1]: key.append(('cap', ci)); break
        key = tuple(key)
        path = OUT + f'{f:05d}.png'
        if key in seen:
            try: os.link(seen[key], path)
            except OSError:
                shutil.copyfile(seen[key], path); seen[key] = path
            continue
        cv = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        if VER == 'V':
            if bug_a > 0: cv.alpha_composite(with_alpha(bug, bug_a), ((W - bug.width) // 2, 70))
            for ci, c in enumerate(caps):
                if c[0] <= t < c[1]:
                    if ci not in cap_cache: cap_cache[ci] = cap_img(c[2])
                    cv.alpha_composite(cap_cache[ci], (0, 1630)); break
        for c, lt, dur in active:
            DRAW[c['kind']](cv, lt, dur, c)
        cv.save(path, compress_level=1)
        seen[key] = path; n_render += 1
    print(VER, 'frames', nfr, 'rendered', n_render, 'captions', len(caps))

if __name__ == '__main__':
    if len(sys.argv) > 2:   # preview stills: gfx.py H t1 t2 ...
        os.makedirs(ROOT + '09_WORK/sheets', exist_ok=True)
        caps = build_captions() if VER == 'V' else []
        for ts in sys.argv[2:]:
            t = float(ts); cv = Image.new('RGBA', (W, H), (40, 60, 50, 255))
            if VER == 'V':
                cv.alpha_composite(bug_img(), ((W - bug_img().width) // 2, 70))
                for c in caps:
                    if c[0] <= t < c[1]: cv.alpha_composite(cap_img(c[2]), (0, 1630))
            for c in CUES:
                if c['t0'] <= t < c['t1']: DRAW[c['kind']](cv, t - c['t0'], c['t1'] - c['t0'], c)
            cv.convert('RGB').save(ROOT + f'09_WORK/sheets/g{VER}_{ts}.jpg', quality=85)
        print('stills ok')
    else:
        main()
