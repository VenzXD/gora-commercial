import json, subprocess, numpy as np
D = 'D:/agro-work/commercial/04_AUDIO/vo_source/'
for n in ('GORA_VO_v1', 'GORA_VO_v2'):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', D + n + '.wav', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    hop = 160; fr = len(a) // hop
    e = np.array([np.sqrt(np.mean(a[i*hop:(i+1)*hop+320]**2)) for i in range(fr)])
    db = 20*np.log10(e + 1e-6)
    floor = np.percentile(db, 10); peak = np.percentile(db, 98)
    thr = floor + 0.35*(peak - floor)
    sp = db > thr
    # regions
    regs = []; i = 0
    while i < fr:
        if sp[i]:
            j = i
            while j < fr and (sp[j:j+15].any()): j += 1
            if (j - i) > 6: regs.append((i/100, j/100))
            i = j
        else: i += 1
    words = [w for s in json.load(open(D + n + '.json', encoding='utf-8')) for w in s['w']]
    print('=====', n, f'floor {floor:.1f} dB peak {peak:.1f} dB thr {thr:.1f}')
    for r0, r1 in regs:
        ws = [w[2] for w in words if w[1] > r0 - .05 and w[0] < r1 + .05]
        print(f'{r0:6.2f}-{r1:6.2f} ({r1-r0:4.2f}s) {"".join(ws).strip()[:110] or "<<< NO WORDS >>>"}')
