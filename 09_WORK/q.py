import json,sys
AN=json.load(open('D:/agro-work/commercial/09_WORK/analysis.json',encoding='utf-8'))
for n in sys.argv[1:]:
    a=AN[n]; print(n, round(a['dur'],1), [round(p['shake'],2) for p in a['per_s']][:40])
