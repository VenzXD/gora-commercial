# Render the GORA commercial.  usage: render.py H|V [shots|mix|final|all]
import sys, os, subprocess, json, wave
import numpy as np
sys.path.insert(0, 'D:/agro-work/commercial/09_WORK')
from edit import SHOTS, SEGS, CUES, TOTAL, FPS, ROOT, SB, src, sbt
from scipy.signal import butter, sosfilt

VER = sys.argv[1]
STEP = sys.argv[2] if len(sys.argv) > 2 else 'all'
W, H = (1920, 1080) if VER == 'H' else (1080, 1920)
WORK = ROOT + f'09_WORK/render_{VER}/'
os.makedirs(WORK, exist_ok=True)
GRADE = 'eq=contrast=1.05:saturation=1.07:gamma=0.98'      # common look, on top of the per-shot balance
GJ = ROOT + f'09_WORK/grade_{VER}.json'
GRADES = json.load(open(GJ)) if os.path.exists(GJ) else {}
STAB = json.load(open(ROOT + '09_WORK/stab.json')) if os.path.exists(ROOT + '09_WORK/stab.json') else {}

def balance(k):
    # per-shot colour balance from grade.py: per-channel black/white points, mid-tone gamma, saturation
    p = GRADES.get(str(k))
    if not p: return GRADE
    b, w = p['black'], p['white']
    # format=gbrp first: colorlevels returns black frames on 10-bit 4:2:2 input (C37 camera files)
    cl = (f"format=gbrp,colorlevels=rimin={b[0]:.4f}:gimin={b[1]:.4f}:bimin={b[2]:.4f}:"
          f"rimax={min(w[0], 1):.4f}:gimax={min(w[1], 1):.4f}:bimax={min(w[2], 1):.4f}")
    # white points above 1.0 (a channel that must be pulled down) are done with a gain below 1
    gains = [min(1.0, 1.0 / wc) if wc > 1 else 1.0 for wc in w]
    mix = ''
    if any(g < 1 for g in gains):
        mix = f",colorchannelmixer=rr={gains[0]:.4f}:gg={gains[1]:.4f}:bb={gains[2]:.4f}"
    return f"{cl}{mix},eq=gamma={p['gamma']:.4f}:saturation={p['sat']:.4f},{GRADE}"
ENC = ['-c:v', 'h264_nvenc', '-preset', 'p6', '-tune', 'hq', '-rc', 'vbr', '-cq', '15', '-b:v', '0', '-pix_fmt', 'yuv420p']

def run(cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=cwd)
    if r.returncode != 0:
        print('FAILED:', ' '.join(cmd)); print(r.stderr[-3000:]); sys.exit(1)
    return r

def fr(t): return int(round(t * FPS))

def probe_wh(path):
    r = run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:stream_side_data=rotation', '-of', 'json', path])
    j = json.loads(r.stdout)['streams'][0]
    w, h = j['width'], j['height']
    rot = 0
    for sd in j.get('side_data_list', []):
        if 'rotation' in sd: rot = abs(int(sd['rotation']))
    if rot in (90, 270): w, h = h, w
    return w, h

def shot_filter(sh, n, srcw, srch, k):
    dur = n / FPS
    sp = sh.get('sp', 1.0 if sh['s'].startswith('C37') else 0.6)
    # frame-blended rate conversion: even cadence (dropping frames 36/60 -> 25 fps stutters on camera moves)
    f = [f'setpts=PTS/{sp}', f'framerate=fps={FPS}']
    cy, cy2 = sh.get('cy', .5), sh.get('cy2', sh.get('cy', .5))
    mv = f"({cy}+({cy2}-{cy})*min(t/{dur:.3f},1))"
    portrait = srch > srcw
    if VER == 'H':
        if portrait:   # 16:9 window travelling inside the vertical frame
            ch = int(srcw * 9 / 16) // 2 * 2
            f += [f"crop={srcw}:{ch}:0:'(ih-{ch})*{mv}'", f'scale={W}:{H}:flags=lanczos']
        else:
            f += [f'scale={W}:{H}:flags=lanczos']
    else:
        if portrait:   # slight over-scale + slow vertical drift
            sw, shh = int(W * 1.06) // 2 * 2, int(H * 1.06) // 2 * 2
            f += [f'scale={sw}:{shh}:flags=lanczos', f"crop={W}:{H}:(iw-{W})/2:'(ih-{H})*{mv}'"]
        else:
            cx = sh.get('cx', .5)
            cw = int(srch * 9 / 16) // 2 * 2
            f += [f"crop={cw}:{srch}:'min(max((iw*{cx})-{cw}/2,0),iw-{cw})':0", f'scale={W}:{H}:flags=lanczos', 'unsharp=5:5:0.6']
    if sh.get('blur'): f += ['gblur=sigma=22', 'eq=brightness=-0.04']
    f += [balance(k), 'format=yuv420p']
    return ','.join(f)

AN = json.load(open(ROOT + '09_WORK/analysis.json', encoding='utf-8')) if os.path.exists(ROOT + '09_WORK/analysis.json') else {}
NAME_OF = {}
STAB_MIN = 0.10     # high-pass jitter (% of frame, analyze.py) above which a shot is stabilised

def stab_strength(name, t0, d):
    """vidstab smoothing radius (frames) for a source window, or 0 = leave as shot."""
    a = AN.get(name)
    if not a: return 0
    per = a['per_s'][int(t0):int(np.ceil(t0 + d)) + 1] or a['per_s'][-1:]
    shake = max(p['shake'] for p in per)
    move = float(np.median([p['move'] for p in per]))
    if shake < STAB_MIN: return 0
    # static framing -> near locked-off; deliberate camera move -> keep the move, remove only the jitter
    sec = 1.2 if move < 4 else 0.6
    return max(8, int(round(a['fps'] * sec)))

def stabilize(k, path, t0, d, smooth):
    # returns (stabilised file, in-point inside it); 0.5 s pre-roll so the smoothing has context at the cut
    out = WORK + f'stab_{k:03d}.mp4'; trf = f'stab_{k:03d}.trf'
    pre = min(0.5, t0)
    common = ['ffmpeg', '-v', 'error', '-y', '-ss', f'{t0 - pre:.3f}', '-t', f'{d + pre + 0.5:.3f}', '-i', path]
    run(common + ['-vf', f'format=yuv420p,vidstabdetect=shakiness=8:accuracy=15:stepsize=6:mincontrast=0.2:result={trf}', '-f', 'null', '-'], cwd=WORK)
    run(common + ['-vf', f'format=yuv420p,vidstabtransform=input={trf}:smoothing={smooth}:optzoom=1:interpol=bicubic,unsharp=5:5:0.25',
                  '-an', '-c:v', 'h264_nvenc', '-preset', 'p5', '-rc', 'vbr', '-cq', '12', '-b:v', '0', '-pix_fmt', 'yuv420p', out], cwd=WORK)
    # safeguard: vidstab can make things worse when moving people / wind-blown film dominate the frame.
    # Measure both and keep the stabilised version only if it is clearly steadier.
    from analyze import one
    before = window_jitter(AN[NAME_OF[k]], t0, d)
    r = one(out)
    after = window_jitter(r, pre, d)
    keep = after < before * 0.85
    print(f'  shot {k}: jitter {before:.3f} -> {after:.3f} (smoothing {smooth}) {"STABILISED" if keep else "kept original"}', flush=True)
    return (out, pre) if keep else (path, t0)

def window_jitter(a, t0, d):
    from scipy.ndimage import gaussian_filter1d
    m = np.array(a['motion']); f = a['afps']
    short = min(a['w'], a['h']) * (480 / max(a['w'], a['h']))
    traj = np.cumsum(m, 0)
    j = np.hypot(*(traj - gaussian_filter1d(traj, max(1.0, f * 0.12), axis=0, mode='nearest')).T) / short * 100
    seg = j[int(t0 * f):int((t0 + d) * f)]
    return float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0

def render_shots():
    files = []
    for k, sh0 in enumerate(SHOTS):
        sh = dict(sh0)
        if VER == 'V' and 'V' in sh: sh.update(sh['V'])
        n = fr(sh['t1']) - fr(sh['t0'])
        out = WORK + f'shot_{k:03d}.mp4'; files.append(out)
        if sh['s'] == 'INT':
            seg = [s for s in SEGS if s['kind'] == 'sb' and s['t0'] - 0.01 <= sh['t0'] < s['t1']][0]
            si = SB[seg['i']][0] + (sh['t0'] - seg['t0'])
            path = src('C3703')
            if VER == 'H':
                vf = f'fps={FPS},{balance(k)},format=yuv420p'
                cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', f'{si:.3f}', '-i', path, '-frames:v', str(n), '-vf', vf, '-an'] + ENC + [out]
            else:
                fc = (f'[0:v]fps={FPS},{balance(k)},split[a][b];'
                      f'[a]scale=-2:{H},crop={W}:{H},boxblur=30:3,eq=brightness=-0.10:saturation=0.75[bg];'
                      f'[b]crop=864:1080:568:0,scale=1080:1350:flags=lanczos,unsharp=5:5:0.4[fg];'
                      f'[bg][fg]overlay=0:250,drawbox=x=0:y=1597:w={W}:h=6:color=0x7DB85E@1:t=fill,format=yuv420p[v]')
                cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', f'{si:.3f}', '-i', path, '-frames:v', str(n), '-filter_complex', fc, '-map', '[v]', '-an'] + ENC + [out]
        else:
            path = src(sh['s']); t_in = sh.get('i', 0)
            sp = sh.get('sp', 1.0 if sh['s'].startswith('C37') else 0.6)
            NAME_OF[k] = sh['s']
            sm = stab_strength(sh['s'], t_in, n / FPS * sp)
            if sm:   # shaky source window -> stabilised intermediate (vidstab, 2 pass)
                path, t_in = stabilize(k, path, t_in, n / FPS * sp, sm)
            sw, shh = probe_wh(path)
            vf = shot_filter(sh, n, sw, shh, k)
            cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', f"{t_in:.3f}", '-i', path, '-frames:v', str(n), '-vf', vf, '-an'] + ENC + [out]
        run(cmd)
        print(f'shot {k:02d} {sh["s"]:28s} {n:4d}f', flush=True)
    with open(WORK + 'concat.txt', 'w') as fh:
        for f in files: fh.write(f"file '{f}'\n")
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', WORK + 'concat.txt', '-c', 'copy', WORK + 'base.mp4'])
    print('base ok')

# ---------------- audio ----------------
SR = 48000
def rd(path):
    with wave.open(path) as w:
        ch, sw, n = w.getnchannels(), w.getsampwidth(), w.getnframes(); raw = w.readframes(n)
    if sw == 2: x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    elif sw == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        x = ((b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)) << 8 >> 8).astype(np.float32) / 8388608
    else: x = np.frombuffer(raw, np.int32).astype(np.float32) / 2147483648
    return x.reshape(-1, ch).T

def wr(path, x):
    y = (np.clip(x, -1, 1).T * 32767).astype(np.int16)
    with wave.open(path, 'wb') as w:
        w.setnchannels(x.shape[0]); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())

def db(x): return 10 ** (x / 20)
def active_rms(x):
    m = x.mean(0) if x.ndim > 1 else x
    fl = int(0.4 * SR); n = len(m) // fl
    r = np.sqrt((m[:n * fl].reshape(n, fl) ** 2).mean(1) + 1e-12)
    thr = np.percentile(r, 60)
    return np.sqrt(np.mean(r[r >= thr * 0.5] ** 2))

def mix():
    N = int(TOTAL * SR) + SR
    speech = np.zeros((2, N)); vo = np.zeros((2, N))
    path = src('C3703')
    for i, (s0, s1) in enumerate(SB):
        tmp = WORK + f'sb{i}.wav'
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{s0:.3f}', '-t', f'{s1 - s0:.3f}', '-i', path, '-vn', '-ar', str(SR),
             '-af', 'highpass=f=85,lowpass=f=14000,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=120:makeup=2', '-ac', '2', tmp])
        x = rd(tmp)
        L, R = x[0], x[1]
        rl, rr = np.sqrt(np.mean(L ** 2)), np.sqrt(np.mean(R ** 2))
        corr = np.corrcoef(L, R)[0, 1]
        m = (L + R) / 2 if corr > 0.8 else (L if rl >= rr else R)
        m = m / active_rms(m) * db(-20)
        fade = int(0.012 * SR); m[:fade] *= np.linspace(0, 1, fade); m[-fade:] *= np.linspace(1, 0, fade)
        a = int(sbt(i) * SR); speech[:, a:a + len(m)] += m
        print(f'SB{i+1}: L {20*np.log10(rl+1e-9):.1f} dB  R {20*np.log10(rr+1e-9):.1f} dB  corr {corr:.2f}')
    # optional voice-over files (to be recorded later): 04_AUDIO/vo1.wav .. vo4.wav
    vo_slots = [s for s in SEGS if s['kind'] == 'vo']
    have_vo = [False] * 4
    for k, s in enumerate(vo_slots):
        p = ROOT + f'04_AUDIO/vo{k + 1}.wav'
        if os.path.exists(p):
            tmp = WORK + f'vo{k + 1}.wav'
            run(['ffmpeg', '-v', 'error', '-y', '-i', p, '-ar', str(SR), '-ac', '1', '-af', 'highpass=f=80', tmp])
            v = rd(tmp)[0]; v = v / active_rms(v) * db(-20)
            a = int((s['t0'] + 0.3) * SR); v = v[:N - a]; vo[:, a:a + len(v)] += v; have_vo[k] = True
            if len(v) / SR > s['t1'] - s['t0'] - 0.3: print(f'WARNING vo{k+1} is longer than its slot')
    music = rd(ROOT + '08_MUSIC/gora_music_full.wav')
    music = np.pad(music, ((0, 0), (0, max(0, N - music.shape[1]))))[:, :N]
    # reference level: music in VO sections
    ref = np.concatenate([music[:, int(s['t0'] * SR):int(s['t1'] * SR)] for s in vo_slots], 1)
    music = music / active_rms(ref) * db(-21)
    # music gain automation
    g = np.ones(N) * 1.0
    t = np.arange(N) / SR
    for s in SEGS:
        if s['kind'] == 'sb':
            lvl = db(-15)
            a, b = s['t0'], s['t1']
            down = np.clip((t - (a - 0.35)) / 0.35, 0, 1); up = np.clip(1 - (t - b) / 0.5, 0, 1)
            env = np.minimum(down, up)
            g = g * (1 - env * (1 - lvl))
        if s['kind'] == 'vo' and have_vo[s['i']]:
            a, b = s['t0'], s['t1']
            env = np.minimum(np.clip((t - a) / 0.3, 0, 1), np.clip(1 - (t - b) / 0.3, 0, 1))
            g = g * (1 - env * (1 - db(-11)))
    music = music * g
    # sfx: whoosh on graphic entrances
    wh = rd(ROOT + '08_MUSIC/sfx_whoosh.wav')
    sfx = np.zeros((2, N))
    for c in CUES:
        if c['kind'] in ('chip', 'lower', 'price'):
            a = int(max(0, c['t0'] - 0.15) * SR); sfx[:, a:a + wh.shape[1]] += wh[:, :N - a] * db(-17)
    out = speech + vo + music + sfx
    out = out[:, :int(TOTAL * SR)]
    wr(WORK + 'mix_raw.wav', out)
    # loudness normalisation (2-pass)
    I, TP = (-23, -2) if VER == 'H' else (-14, -1)
    r = run(['ffmpeg', '-hide_banner', '-i', WORK + 'mix_raw.wav', '-af', f'loudnorm=I={I}:TP={TP}:LRA=11:print_format=json', '-f', 'null', '-'])
    js = json.loads(r.stderr[r.stderr.rfind('{'):r.stderr.rfind('}') + 1])
    af = (f"loudnorm=I={I}:TP={TP}:LRA=11:measured_I={js['input_i']}:measured_TP={js['input_tp']}:"
          f"measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true")
    run(['ffmpeg', '-v', 'error', '-y', '-i', WORK + 'mix_raw.wav', '-af', af + ',aresample=48000', '-c:a', 'pcm_s24le', WORK + 'mix.wav'])
    print('mix ok  input I', js['input_i'], '-> target', I)

def final():
    gfx = ROOT + f'07_GRAPHICS/gfx_{VER}/%05d.png'
    nfr = fr(TOTAL)
    name = 'GORA_comercial_ORIZONTAL_16x9.mp4' if VER == 'H' else 'GORA_comercial_VERTICAL_9x16.mp4'
    out = ROOT + '10_EXPORT/' + name
    fc = (f'[0:v]fade=in:0:8[b];[1:v]format=rgba[g];[b][g]overlay=0:0:format=auto,'
          f'fade=out:{nfr - 12}:12,format=yuv420p[v]')
    br = ['-b:v', '20M', '-maxrate', '25M', '-bufsize', '40M'] if VER == 'H' else ['-b:v', '14M', '-maxrate', '18M', '-bufsize', '30M']
    run(['ffmpeg', '-v', 'error', '-y', '-i', WORK + 'base.mp4', '-framerate', str(FPS), '-i', gfx, '-i', WORK + 'mix.wav',
         '-filter_complex', fc, '-map', '[v]', '-map', '2:a', '-frames:v', str(nfr),
         '-c:v', 'h264_nvenc', '-preset', 'p7', '-tune', 'hq', '-profile:v', 'high', '-rc', 'vbr'] + br +
        ['-g', '50', '-bf', '2', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
         '-c:a', 'aac', '-b:a', '320k', '-ar', '48000', '-movflags', '+faststart', out])
    print('EXPORT', out)

if STEP in ('shots', 'all'): render_shots()
if STEP in ('mix', 'all'): mix()
if STEP in ('final', 'all'): final()
