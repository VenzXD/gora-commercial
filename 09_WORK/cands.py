# contact grid of candidate (clip, time) frames
import sys, subprocess, os
sys.path.insert(0, 'D:/agro-work/commercial/09_WORK')
from edit import src
from PIL import Image, ImageDraw
items = [a.split('@') for a in sys.argv[2:]]
th = 300; tiles = []
for n, t in items:
    tmp = 'D:/agro-work/commercial/09_WORK/_c.png'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', t, '-i', src(n), '-frames:v', '1', '-vf', f'scale=-2:{th}', tmp], check=True)
    im = Image.open(tmp).convert('RGB'); d = ImageDraw.Draw(im); d.text((4, 4), f'{n[-9:]}@{t}', fill=(255, 255, 0)); tiles.append(im)
W = 1800; x = y = 0; rows = []; row_h = th + 4
pos = []
for im in tiles:
    if x + im.width > W: x = 0; y += row_h
    pos.append((x, y)); x += im.width + 4
sheet = Image.new('RGB', (W, y + row_h), (20, 20, 20))
for im, p in zip(tiles, pos): sheet.paste(im, p)
sheet.save(sys.argv[1], quality=85)
