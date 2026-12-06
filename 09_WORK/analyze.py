# Per-clip analysis for clip selection: camera shake, exposure, colour cast, sharpness.
# usage: analyze.py            -> writes 09_WORK/analysis.json (all b-roll clips)
import sys, os, json, glob, subprocess
import numpy as np, cv2
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, 'D:/agro-work/commercial/09_WORK')
ROOT = 'D:/agro-work/commercial/'
OUT = ROOT + '09_WORK/analysis.json'

def clips():
    c = sorted(glob.glob(ROOT + '02_FOOTAGE/C37*.MP4')) + sorted(glob.glob(ROOT + '02_FOOTAGE/New folder/*/*.mp4'))
    c = [p.replace(chr(92), '/') for p in c if 'C3703' not in p]
    # long A75 takes are the piece-to-camera recordings (not b-roll): skip
    return [p for p in c if not ('A75_' in p and probe(p)[3] > 60)]

def name(p):
    b = os.path.basename(p).rsplit('.', 1)[0]
    return b[:-2] if b.endswith('_D') else b

def probe(p):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height,r_frame_rate:stream_side_data=rotation:format=duration', '-of', 'json', p],
                       capture_output=True, text=True)
    j = json.loads(r.stdout); s = j['streams'][0]
    w, h = s['width'], s['height']
    for sd in s.get('side_data_list', []):
        if abs(int(sd.get('rotation', 0))) in (90, 270): w, h = h, w
    a, b = s['r_frame_rate'].split('/')
    return w, h, float(a) / float(b), float(j['format']['duration'])

def one(p):
    w, h, fps, dur = probe(p)
    sw, sh = (480, int(480 * h / w) // 2 * 2) if w >= h else (int(480 * w / h) // 2 * 2, 480)
    afps = fps / 2 if fps > 40 else fps          # analyse at ~30 fps (enough for 1-12 Hz shake)
    cmd = ['ffmpeg', '-v', 'error', '-hwaccel', 'cuda', '-i', p, '-vf', f'fps={afps:.4f},scale={sw}:{sh}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-']
    pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=10 ** 7)
    fsz = sw * sh * 3
    prev = None; motion = []; colour = []; k = 0
    fps_src = fps; fps = afps
    cstep = max(1, int(round(fps / 2)))       # colour sample every 0.5 s
    while True:
        buf = pr.stdout.read(fsz)
        if len(buf) < fsz: break
        img = np.frombuffer(buf, np.uint8).reshape(sh, sw, 3)
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        if prev is not None:
            pts = cv2.goodFeaturesToTrack(prev, 200, 0.01, 12)
            dx = dy = da = 0.0; ok = 0
            if pts is not None and len(pts) >= 12:
                nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, winSize=(21, 21), maxLevel=3)
                good = st.ravel() == 1
                if good.sum() >= 10:
                    m, _ = cv2.estimateAffinePartial2D(pts[good], nxt[good], method=cv2.RANSAC)
                    if m is not None:
                        dx, dy, da = m[0, 2], m[1, 2], np.arctan2(m[1, 0], m[0, 0]); ok = 1
            motion.append((dx, dy, da, ok))
        if k % cstep == 0:
            f = img.astype(np.float32) / 255
            Y = 0.0722 * f[..., 0] + 0.7152 * f[..., 1] + 0.2126 * f[..., 2]
            mid = (Y > 0.15) & (Y < 0.85)
            mb = f[mid].mean(0) if mid.sum() > 100 else f.reshape(-1, 3).mean(0)
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            colour.append(dict(t=k / fps, p1=float(np.percentile(Y, 1)), p50=float(np.percentile(Y, 50)),
                               p99=float(np.percentile(Y, 99)), mean=float(Y.mean()),
                               b=float(mb[0]), g=float(mb[1]), r=float(mb[2]),
                               sat=float(hsv[..., 1].mean() / 255), sharp=float(cv2.Laplacian(g, cv2.CV_64F).var())))
        prev = g; k += 1
    pr.wait()
    m = np.array(motion) if motion else np.zeros((1, 4))
    short = min(sw, sh)
    # trajectory -> high-frequency jitter (shake) vs. low-frequency movement (intentional pan)
    traj = np.cumsum(m[:, :3], 0)
    sig = max(1.0, fps * 0.12)       # high-pass ~1.5 Hz: jitter, not deliberate moves
    from scipy.ndimage import gaussian_filter1d
    smooth = gaussian_filter1d(traj, sig, axis=0, mode='nearest')
    jit = traj - smooth
    jpx = np.hypot(jit[:, 0], jit[:, 1]) / short * 100          # % of short side
    vel = np.hypot(m[:, 0], m[:, 1]) / short * 100 * fps          # % of short side per second
    per_s = []
    n = int(np.ceil(len(m) / fps))
    for s in range(n):
        a, b = int(s * fps), int(min(len(m), (s + 1) * fps))
        if b <= a: break
        per_s.append(dict(shake=float(np.sqrt(np.mean(jpx[a:b] ** 2))), move=float(np.median(vel[a:b])),
                          track=float(m[a:b, 3].mean())))
    return dict(name=name(p), path=p, w=w, h=h, fps=fps_src, afps=fps, dur=dur, per_s=per_s, colour=colour,
                motion=np.round(m[:, :2], 2).tolist(),
                shake=float(np.sqrt(np.mean(jpx ** 2))), shake_p90=float(np.percentile(jpx, 90)))

if __name__ == '__main__':
    todo = clips()
    if len(sys.argv) > 1: todo = [p for p in todo if any(a in p for a in sys.argv[1:])]
    res = {}
    if os.path.exists(OUT) and len(sys.argv) > 1: res = json.load(open(OUT, encoding='utf-8'))
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(one, todo):
            res[r['name']] = r
            c = r['colour']
            print(f"{r['name']:26s} {r['w']}x{r['h']} {r['fps']:5.2f} {r['dur']:6.1f}s shake {r['shake']:.2f} p90 {r['shake_p90']:.2f}"
                  f"  Y50 {np.mean([x['p50'] for x in c]):.2f}", flush=True)
    json.dump(res, open(OUT, 'w', encoding='utf-8'))
    print('saved', len(res))
