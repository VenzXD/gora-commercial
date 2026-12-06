import sys, subprocess, os
from PIL import Image, ImageDraw, ImageFont
f, out, tw = sys.argv[1], sys.argv[2], int(sys.argv[3])
T = [1.8, 6, 9, 15, 19, 24, 30, 35, 43, 50, 63, 71, 78, 83, 88, 104, 117, 133, 142, 153, 156, 159, 163, 172, 177, 190, 203, 207, 212]
ims = []
fnt = ImageFont.truetype('arial.ttf', 18)
for t in T:
    p = out + '_tmp.jpg'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', f, '-frames:v', '1', '-vf', f'scale={tw}:-2', '-update', '1', p])
    im = Image.open(p).convert('RGB'); ImageDraw.Draw(im).text((6, 4), f'{t}s', fill='yellow', font=fnt); ims.append(im)
w, h = ims[0].size; cols = 6 if w > h else 10
rows = (len(ims) + cols - 1) // cols
s = Image.new('RGB', (w * cols, h * rows))
for i, im in enumerate(ims): s.paste(im, ((i % cols) * w, (i // cols) * h))
s.save(out + '.jpg', quality=82); os.remove(out + '_tmp.jpg')
