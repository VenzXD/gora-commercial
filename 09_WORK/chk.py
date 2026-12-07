import os, sys, subprocess, numpy as np
import nvidia.cublas, nvidia.cudnn
for m in (nvidia.cublas, nvidia.cudnn):
    for p in m.__path__: os.add_dll_directory(os.path.join(p, 'bin')); os.environ['PATH'] = os.path.join(p, 'bin') + ';' + os.environ['PATH']
sys.path.insert(0, 'D:/agro-work/commercial/09_WORK')
from edit import SEGS
from faster_whisper import WhisperModel
E = 'D:/agro-work/commercial/10_EXPORT/'
for f in ('GORA_comercial_ORIZONTAL_16x9.mp4', 'GORA_comercial_VERTICAL_9x16.mp4'):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', E + f], capture_output=True, text=True)
    l = subprocess.run(['ffmpeg', '-hide_banner', '-i', E + f, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
    I = [x for x in l.splitlines() if x.strip().startswith('I:')][-1].strip()
    print(f, 'duration', r.stdout.strip(), 'loudness', I)
model = WhisperModel('large-v3', device='cuda', compute_type='float16')
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', E + 'GORA_comercial_ORIZONTAL_16x9.mp4', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout
a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
for s in SEGS:
    if s['kind'] != 'vo': continue
    seg = a[int(s['t0'] * 16000):int(s['t1'] * 16000)]
    out, _ = model.transcribe(seg, language='ro', vad_filter=False)
    out = list(out)
    print(f"VO{s['i'] + 1} slot {s['t0']:.2f}-{s['t1']:.2f}: speech {s['t0'] + out[0].start:.2f}-{s['t0'] + out[-1].end:.2f} | {' '.join(x.text.strip() for x in out)}")
