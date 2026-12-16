"""Contact sheet from unmodified Cycles results and matching v360 frames."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import sys
from scene_views import views
root=Path(__file__).resolve().parent
src=root/(sys.argv[1] if len(sys.argv)>1 else '')
order=['entrance','eco','go2_pov','garden','rotary','lobby','stair','gallery','lift','corridor','lab','office']
titles=['Research building   /   West entrance','IoT exhibition portal','Garden axis   /   Go2 at 0.46 m','Stepping stones','R&D building   /   Rotary','L01   /   Lobby','Reception and helical stair','L03   /   Gallery','L01   /   Elevator bank','L03   /   Office corridor','Velabot.AI   /   Vestibule','L03   /   Workstations']
order+=['approach','parking','motto','workbench']
titles+=['Plaza and garden steps','North car park','Motto stone','L03   /   Inner lab']
w,h=688,430
pitch=h+54
sheet=Image.new('RGB',(2*w+58,pitch*len(order)+112),'#101a23')
draw=ImageDraw.Draw(sheet)
def font(n,bold=False):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial'+(' Bold' if bold else '')+'.ttf',n)
draw.text((24,12),'SHENZHEN    /    TSINGHUA INFORMATION PORT',font=font(26,True),fill='white')
draw.text((24,54),'01     WALKTHROUGH    /    360° RECTILINEAR',font=font(18,True),fill='#87d6c0')
draw.text((w+34,54),'02     BLENDER    /    ESTIMATED CAMERA POSE',font=font(18,True),fill='#f0bc78')
for i,(name,title) in enumerate(zip(order,titles)):
    t,yaw,p,hf,vf,pos,az=views[name]
    y=86+i*pitch
    draw.line((24,y,2*w+34,y),fill='#41505d')
    draw.text((24,y+10),f'{t//60:02d}:{t%60:02d}     {title}',font=font(21,True),fill='white')
    draw.text((w+34,y+11),f'Yaw  {yaw:+d}°      Pitch  {p:+d}°      Horizontal FOV  {hf}°',font=font(18),fill='#c8d4dd')
    for x,path in [(24,root/'work/rect'/(name+'.jpg')),(w+34,src/('render_'+name+'.png'))]:
        with Image.open(path) as im:sheet.paste(im.convert('RGB').resize((w,h),Image.Resampling.LANCZOS),(x,y+41))
sheet.save(root/'geometry_comparison.png')
