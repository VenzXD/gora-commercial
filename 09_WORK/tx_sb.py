import os, json, subprocess, wave, numpy as np
import nvidia.cublas, nvidia.cudnn
for m in (nvidia.cublas, nvidia.cudnn):
    for p in m.__path__: os.add_dll_directory(os.path.join(p,'bin')); os.environ['PATH']=os.path.join(p,'bin')+';'+os.environ['PATH']
from faster_whisper import WhisperModel
D='D:/agro-work/commercial/09_WORK/'
SB=[(23.95,72.20),(293.30,363.95),(401.45,433.75)]
prompt=('Grigore Munteanu, Gora Technology Group. Sere, livezi, vii, pomușoare, culturi legumicole, '
        'sistem de protecție brevetat, retractabil, înghețuri de primăvară, grindină, ploi, arșiță, '
        'șgheab, irigare, bazin de acumulare, aerotermene, plasă anti-grindină, plasă de umbrire, '
        'peliculă anti-ploaie, euro pe metru pătrat, Strășeni, Moldova.')
model=WhisperModel('large-v3',device='cuda',compute_type='int8_float16')
w=wave.open(D+'C3703.wav'); a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
out=[]
for i,(s,e) in enumerate(SB):
    seg=a[int((s-0.3)*16000):int((e+0.3)*16000)]
    segs,_=model.transcribe(seg,language='ro',word_timestamps=True,initial_prompt=prompt,beam_size=5,condition_on_previous_text=False)
    words=[]
    for sg in segs:
        for x in sg.words: words.append([round(x.start+s-0.3,2),round(x.end+s-0.3,2),x.word.strip()])
    out.append(words)
    print(f'=== SB{i+1}'); print(' '.join(x[2] for x in words))
json.dump(out,open(D+'sb_words.json','w',encoding='utf-8'),ensure_ascii=False)
