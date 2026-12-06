import json
d=json.load(open(r'D:\agro-work\commercial\09_WORK\C3703.json',encoding='utf-8'))
W=[w for s in d for w in s['w']]
for a,b in [(19,28),(68,74),(290,297),(358,368),(398,404),(430,440)]:
    print(f'--- {a}-{b}: '+' '.join(f'{w[2].strip()}[{w[0]:.2f}-{w[1]:.2f}]' for w in W if a<=w[0]<=b))
