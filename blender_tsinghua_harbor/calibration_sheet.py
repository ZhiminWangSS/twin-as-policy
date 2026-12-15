"""Compose the registered map and photograph pairs without retouching the inputs.
Run with python3 calibration_sheet.py after Blender (requires Pillow).
"""
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont
root=Path(__file__).resolve().parent
meta=json.loads((root/'campus_manifest.json').read_text())
ortho=meta['frame']['ortho']
w=960
width=2*w+120
paper='#F3F4F1'
ink='#112C37'
muted='#526975'
accent='#067564'
left,right=48,1032
canvas=Image.new('RGB',(width,2588),paper)
draw=ImageDraw.Draw(canvas)
def text(x,y,s,size=24,color=ink,bold=False,zh=False):
    font='/System/Library/Fonts/'+('STHeiti Medium.ttc' if zh else 'Supplemental/Arial'+(' Bold' if bold else '')+'.ttf')
    draw.text((x,y),s,font=ImageFont.truetype(font,size),fill=color,anchor='lt')
def photo(x,y,im,h=544):
    if not isinstance(im,Image.Image):im=Image.open(root/im)
    im=im.convert('RGB')
    im.thumbnail((w,h),Image.Resampling.LANCZOS)
    if im.width<w and im.height<h:
        im=im.resize((w,h),Image.Resampling.LANCZOS)
    canvas.paste(im,(x+(w-im.width)//2,y+(h-im.height)//2))
def header(y,num,label,caption):
    draw.line((left,y,width-left,y),fill='#A7BABC',width=2)
    text(left,y+18,num,23,accent,True)
    text(left+52,y+17,label,25,ink,True)
    text(right,y+17,caption,25,ink,True)
text(left,34,'TWIN AS POLICY     /     SHENZHEN     /     FIELD COMPARISON',22,accent,True)
text(left,82,'深圳清华信息港   科研楼与主题园区',46,ink,zh=True)
text(right,48,'GCJ-02     113.947100° E     22.553000° N',25,ink,True)
text(right,94,'North up    /    East right    /    352.96 m × 352.96 m',24,muted)
header(159,'01','Amap satellite   /   z18 crop','Blender   /   orthographic projection')
y=222
a=Image.open(root/'amap_ref/amap_satellite_z18.png').crop(ortho['source_crop_px'])
photo(left,y,a,w)
photo(right,y,'render_ortho_amap.png',w)
for x in (left,right):
    n=round(50*w/ortho['width_m'])
    draw.rectangle((x+19,y+w-65,x+n+125,y+w-18),fill=ink)
    for j in range(5):
        t=x+36+round(n*j/5)
        draw.rectangle((t,y+w-46,t+round(n/5),y+w-37),fill='white' if j%2==0 else '#71C9B3')
    text(x+n+50,y+w-51,'50 m',20,'white',True)
    draw.rectangle((x+w-72,y+18,x+w-18,y+110),fill=ink)
    text(x+w-53,y+28,'N',22,'white',True)
    draw.polygon([(x+w-45,y+57),(x+w-59,y+95),(x+w-45,y+87),(x+w-31,y+95)],fill='white')
z19=Image.open(root/'amap_ref/amap_satellite_labeled_z19.png')
canvas.paste(z19.crop((64,95,192,159)),(left,1199))
text(left+148,1203,'Both z19 mosaics contain missing-imagery tiles. The matched z18 crop uses pixels (360, 125) to (1000, 765).',23,muted)
text(left+148,1237,'The map fixes the plan. The video guides the entrances, planting and interior layout. Local dimensions remain estimates.',23,muted)
header(1290,'02','Walkthrough   /   06:09    ·    Frame 52','Research building   /   West entrance')
photo(left,1358,next((root/'real_video_frames').glob('frame_52*')))
photo(right,1358,'render_research_bldg.png')
header(1934,'03','Walkthrough   /   02:41    ·    Frame 23','Garden threshold   /   Go2 and planned route')
photo(left,2002,next((root/'real_video_frames').glob('frame_23*')))
photo(right,2002,'render_go2_pov.png')
canvas.save(root/'calibration_comparison.png')
