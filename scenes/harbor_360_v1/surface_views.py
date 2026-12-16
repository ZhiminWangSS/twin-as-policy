"""Downward study views. Keep the original calibration cameras untouched."""
from scene_views import views, view

surfaces = {}
for key in ('approach','go2_pov','eco','rotary','motto','garden','lobby','corridor'):
    t,yaw,_,_,_,pos,az = views[key]
    if key=='go2_pov':
        pos=(*pos[:2],1.6)
    if key=='motto':
        t,yaw,pos,az=319,0,(-68,51.45,1.6),8
    if key=='rotary':
        yaw,az=-40,-113
    surfaces['detail_'+key]=view(t,yaw,-42,78,pos,az)

if __name__=='__main__':
    from extract_round2 import extract
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(extract,[(t,'r3/video/'+name+'.jpg',
            f'v360=e:flat:yaw={yaw}:pitch={pitch}:h_fov={hf}:v_fov={vf}:w=960:h=600')
            for name,(t,yaw,pitch,hf,vf,*_) in {**views,**surfaces}.items()]))
