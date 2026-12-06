import sys, json
from faster_whisper import WhisperModel
m = WhisperModel("large-v3", device="cuda", compute_type="float16")
import wave, numpy as np
wf=wave.open(sys.argv[1]); a=np.frombuffer(wf.readframes(wf.getnframes()),np.int16).astype(np.float32)/32768
segs, _ = m.transcribe(a, language="ro", word_timestamps=True, vad_filter=True)
out=[]
for s in segs:
    out.append({"s":round(s.start,2),"e":round(s.end,2),"t":s.text.strip(),"w":[[round(w.start,2),round(w.end,2),w.word] for w in s.words]})
    print(f"{s.start:7.2f}-{s.end:7.2f} {s.text.strip()}", flush=True)
json.dump(out, open(sys.argv[2],"w",encoding="utf-8"), ensure_ascii=False)
