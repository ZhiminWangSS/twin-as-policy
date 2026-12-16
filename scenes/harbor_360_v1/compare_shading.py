"""Render the Round 3 review sheets with ungraded, full-frame image pairs."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from scene_views import views
from surface_views import surfaces

ROOT = Path(__file__).resolve().parent
ROUTE = {
    'entrance':'Research building  /  West entrance',
    'eco':'Exhibition portal and curtain wall',
    'approach':'Plaza and garden steps',
    'go2_pov':'Garden axis  /  Robot camera at 0.46 m',
    'rotary':'R&D building  /  Rotary',
    'parking':'North car park',
    'motto':'Motto stone',
    'garden':'Stepping stones and shade trees',
    'stair':'Reception and helical stair',
    'lobby':'First-floor lobby',
    'lift':'Elevator bank',
    'gallery':'Third-floor gallery',
    'corridor':'Office corridor',
    'lab':'Velabot.AI  /  Vestibule',
    'office':'Window-side workstations',
    'workbench':'Inner lab',
}
STUDY = {
    'detail_approach':'Plaza granite and dark inlays',
    'detail_go2_pov':'Garden walk  /  Stone slabs',
    'detail_eco':'Granite steps and tan terrace',
    'detail_rotary':'Asphalt and curb paint',
    'detail_motto':'Fired clay  /  Running bond',
    'detail_garden':'Scored stepping stones and lawn',
    'detail_lobby':'Polished stone and carpet',
    'detail_corridor':'Porcelain and dark stone borders',
}


def font(n,bold=False):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial'+(' Bold' if bold else '')+'.ttf',n)


def sheet(labels,poses,title,path):
    width=760 if poses is surfaces else 688
    height=width*5//8
    stride=height+63
    result=Image.new('RGB',(2*width+72,stride*len(labels)+134),'#101921')
    draw=ImageDraw.Draw(result)
    left,right=28,width+44
    def label(x,y,s,n,c='#f2f5f7',bold=False):
        draw.text((x,y),s,font=font(n,bold),fill=c)
    label(left,16,'SHENZHEN    /    TSINGHUA INFORMATION PORT',23,bold=True)
    label(right,16,title,23,bold=True)
    label(left,62,'360° VIDEO     /     RECTILINEAR',18,'#79d4bd',True)
    label(right,62,'CYCLES     /     ESTIMATED CAMERA POSE',18,'#edbb86',True)
    for i,(name,caption) in enumerate(labels.items()):
        t,yaw,pitch,fov,*_=poses[name]
        y=98+i*stride
        draw.line((left,y,right+width,y),fill='#41505d')
        label(left,y+11,f'{t//60:02d}:{t%60:02d}      {caption}',20,bold=True)
        label(right,y+11,f'Video yaw  {yaw:+d}°       Pitch  {pitch:+d}°       Horizontal FOV  {fov}°',18,'#c8d4dd')
        for x,p in [(left,ROOT/'work/r3/video'/(name+'.jpg')),(right,ROOT/('render_'+name+'.png'))]:
            with Image.open(p) as im:
                assert im.size==(960,600),p
                result.paste(im.convert('RGB').resize((width,height),Image.Resampling.LANCZOS),(x,y+42))
    label(left,result.height-32,'Round 3    /    Original frames and renders resized to the same width. Camera positions are approximate.',16,'#acbdcd')
    result.save(ROOT/path,compress_level=4)


if __name__=='__main__':
    assert set(ROUTE)==set(views) and set(STUDY)==set(surfaces)
    sheet(ROUTE,views,'Daylight and interiors','calibration_comparison.png')
    sheet(STUDY,surfaces,'Surface study','review_surfaces.png')
