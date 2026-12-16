"""Sample original equirectangular frames and the rectilinear comparison plates."""
from pathlib import Path
import json, subprocess, concurrent.futures, sys
root=Path(__file__).resolve().parent
video=json.loads((root/'campus_manifest.json').read_text())['video']['path']
def extract(job):
    t,out,vf=job
    dest=root/'work'/out
    dest.parent.mkdir(exist_ok=True,parents=True)
    if dest.exists():return
    subprocess.run(['ffmpeg','-loglevel','error','-threads','3','-ss',str(t),'-i',video,*(['-vf',vf] if vf else []),'-q:v','2','-frames:v','1','-y',str(dest)],check=True)
if __name__=='__main__':
    jobs=[(t,'indoor_frames/%03d.jpg'%t,None) for t in [*range(0,163,2),*range(408,529,2),529]]
    if 'views' in sys.argv:
        from scene_views import views
        jobs=[(t,'rect/'+name+'.jpg',f'v360=e:flat:yaw={yaw}:pitch={pitch}:h_fov={fov}:v_fov={vfov}:w=960:h=600') for name,(t,yaw,pitch,fov,vfov,*_) in views.items()]
    with concurrent.futures.ThreadPoolExecutor(3) as e:list(e.map(extract,jobs))
