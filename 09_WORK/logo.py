import resvg_py, re, io
from PIL import Image
B='D:/agro-work/commercial/03_BRAND'
svg=open(B+'/gora-logo.svg',encoding='utf-8').read()
def render(s,w,name):
    r=resvg_py.svg_to_bytes(svg_string=s,width=w)
    im=Image.open(io.BytesIO(bytes(r))).convert('RGBA')
    bb=im.getbbox(); im=im.crop(bb); im.save(B+'/'+name); print(name,im.size)
render(svg,2400,'gora-logo-color.png')
white=svg.replace('fill:#807E7D','fill:#D9D9D9').replace('fill:#595652','fill:#FFFFFF')
render(white,2400,'gora-logo-white.png')
# mark only (first <g>)
mark=re.sub(r'</g>.*</svg>','</g></svg>',svg,flags=re.S)
render(mark,1200,'gora-mark-color.png')
render(mark.replace('fill:#807E7D','fill:#FFFFFF'),1200,'gora-mark-white.png')
