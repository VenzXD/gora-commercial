# usage: sheet3.py outprefix files...  -> 3 frames per clip, one row per clip, 4 clips per row-group
import sys, subprocess, os
from PIL import Image, ImageDraw, ImageFont
out=sys.argv[1]; files=sys.argv[2:]; font=ImageFont.truetype('arial.ttf',16)
TW,TH=300,300
rows=[]
for f in files:
    d=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f],capture_output=True,text=True).stdout.strip() or 0)
    row=Image.new('RGB',(TW*3,TH+22),'black'); dr=ImageDraw.Draw(row)
    for k,fr in enumerate((0.12,0.5,0.88)):
        p=out+'_tmp.jpg'
        subprocess.run(['ffmpeg','-y','-v','error','-ss',f'{d*fr:.2f}','-i',f,'-frames:v','1','-vf',f'scale={TW}:{TH}:force_original_aspect_ratio=decrease,pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2','-update','1',p])
        if os.path.exists(p): row.paste(Image.open(p),(k*TW,0))
    dr.text((4,TH+2),f'{os.path.basename(f)}  {d:.1f}s',fill='yellow',font=font)
    rows.append(row)
per=8
for s in range(0,len(rows),per):
    ch=rows[s:s+per]; cols=2; R=(len(ch)+1)//2
    sh=Image.new('RGB',(TW*3*cols+10,(TH+22)*R),'#222')
    for j,r in enumerate(ch): sh.paste(r,((j%cols)*(TW*3+10),(j//cols)*(TH+22)))
    sh.save(f'{out}_{s//per:02d}.jpg',quality=78)
print('sheets',(len(rows)+per-1)//per)
