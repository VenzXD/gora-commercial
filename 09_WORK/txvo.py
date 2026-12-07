import os, sys, json, subprocess
import nvidia.cublas, nvidia.cudnn
for m in (nvidia.cublas, nvidia.cudnn):
    for p in m.__path__: os.add_dll_directory(os.path.join(p, 'bin')); os.environ['PATH'] = os.path.join(p, 'bin') + ';' + os.environ['PATH']
import numpy as np
from faster_whisper import WhisperModel
D = 'D:/agro-work/commercial/04_AUDIO/vo_source/'
model = WhisperModel('large-v3', device='cuda', compute_type='float16')
for n in ('GORA_VO_v1', 'GORA_VO_v2'):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', D + n + '.wav', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    segs, _ = model.transcribe(a, language='ro', word_timestamps=True, vad_filter=True)
    out = []
    print('=====', n)
    for s in segs:
        out.append({'s': round(s.start, 2), 'e': round(s.end, 2), 't': s.text.strip(), 'w': [[round(w.start, 2), round(w.end, 2), w.word] for w in s.words]})
        print(f'{s.start:6.2f}-{s.end:6.2f} {s.text.strip()}', flush=True)
    json.dump(out, open(D + n + '.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
