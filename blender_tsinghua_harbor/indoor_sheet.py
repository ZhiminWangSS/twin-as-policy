"""Arrange the extracted video frames beside the corresponding Cycles images."""
from pathlib import Path
from PIL import Image, ImageFont, ImageDraw
from indoor_reference import frames,stamp
import sys
root=Path(__file__).resolve().parent
rows=[(456,'indoor_lab','Robotics suite','03'),(54,'indoor_corridor','Office corridor','03'),
      (102,'atrium','Spiral stair','03 – 02'),(390,'indoor_lobby','Reception hall','01')]
def compose(folder):
    canvas=Image.new('RGB',(2000,2560),'#111a21')
    pen=ImageDraw.Draw(canvas)
    def type_at(x,y,label,pt=24,tint='#ecf2f4',bold=False):
        file='/System/Library/Fonts/Supplemental/Arial'+(' Bold' if bold else '')+'.ttf'
        pen.text((x,y),label,font=ImageFont.truetype(file,pt),fill=tint,anchor='lt')
    mint='#80d4c5'
    type_at(30,26,'SHENZHEN    /    TSINGHUA INFORMATION HARBOR',22,mint,True)
    type_at(30,65,'Indoor walkthrough',42,bold=True)
    type_at(1010,69,'Estimated reconstruction    /    Cycles',36,bold=True)
    for i,(sec,key,caption,level) in enumerate(rows):
        y=132+i*600
        type_at(30,y+9,stamp(sec),26,mint,True)
        type_at(136,y+9,caption,26,bold=True)
        type_at(1010,y+10,'LEVEL   '+level,21,mint,True)
        for x,path in [(30,root/frames/f'{sec:03d}.jpg'),(1010,folder/f'render_{key}.png')]:
            with Image.open(path) as im:
                im=im.convert('RGB')
                im.thumbnail((960,544),Image.Resampling.LANCZOS)
                canvas.paste(im,(x+(960-im.width)//2,y+47+(544-im.height)//2))
    type_at(30,2532,'Source frames at left. Viewpoints and indoor dimensions are estimated from the two walkthroughs.',18,'#bdcbd0')
    canvas.save(root/'indoor_comparison.png')
if __name__=='__main__':compose(Path(sys.argv[1]) if len(sys.argv)>1 else root)
