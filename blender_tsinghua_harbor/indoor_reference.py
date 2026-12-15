from pathlib import Path
from PIL import Image,ImageDraw
import subprocess
frames=Path('work/indoor_frames')
frames.mkdir(parents=True,exist_ok=True)
video=Path.home()/'Downloads/d7fadc463ca1ef2100982d0705ed649c.mp4'
times=list(range(0,141,2))+list(range(380,459,2))
def stamp(t):return f'{t//60:02d}:{t%60:02d}'
def extract():
    for start,end in [(0,140),(380,458)]:
        subprocess.run(['ffmpeg','-loglevel','error','-y','-ss',str(start),'-i',str(video),'-t',str(end-start+.5),'-vf','select=not(mod(n\\,60))','-fps_mode','vfr','-q:v','2','-start_number',str(start//2),str(frames/'half_%03d.jpg')],check=True)
        for t in range(start,end+1,2):
            (frames/f'half_{t//2:03d}.jpg').replace(frames/f'{t:03d}.jpg')
    for k in range(0,len(times),16):
        sheet=Image.new('RGB',(1280,800))
        d=ImageDraw.Draw(sheet)
        for j,t in enumerate(times[k:k+16]):
            x,y=j%4*320,j//4*200
            sheet.paste(Image.open(frames/f'{t:03d}.jpg').resize((320,181)),(x,y))
            d.text((x+3,y+181),stamp(t))
        sheet.save(f'work/indoor_{k//16}.jpg',quality=90)
if __name__=='__main__':extract()
