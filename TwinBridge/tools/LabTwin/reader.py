"""Temporary, read-only DDS reader. Sent through SSH stdin, never installed."""
import sys, time, os, select, json, base64, math, threading
from pathlib import Path
import numpy as np
from unitree_sdk2py.core.channel import ChannelFactoryInitialize, ChannelSubscriber
from unitree_sdk2py.idl.unitree_go.msg.dds_ import SportModeState_
from unitree_sdk2py.idl.nav_msgs.msg.dds_ import Odometry_
from unitree_sdk2py.idl.sensor_msgs.msg.dds_ import PointCloud2_

cal = json.loads(Path('/home/unitree/geonav_go2/fast_lio_calib.json').read_text())
L = np.asarray(cal['R_level'], dtype=float)
if L.shape != (3,3) or not np.allclose(L@L.T,np.eye(3),atol=1e-4) or np.linalg.det(L)<.999:
    raise ValueError("Invalid leveling matrix")
floor = float(cal['z_floor'])
lock = threading.Lock()
lastcloud=0
def send(*values):
    line = json.dumps(values,allow_nan=False,separators=(',',':'))+'\n'
    with lock:
        try:
            sys.stdout.write(line)
            sys.stdout.flush()
        except BrokenPipeError:
            os._exit(0)

def stamp(m):
    t=m.header.stamp
    return t.sec+t.nanosec*1.e-9
def odom(m):
    if m.header.frame_id.lstrip('/') not in ('camera_init','odom') or m.child_frame_id.lstrip('/') not in ('body','base_link','aft_mapped'):
        return
    s=stamp(m)
    age=time.time()-s
    if not -.1 < age < .65: return
    p=m.pose.pose.position; q=m.pose.pose.orientation
    xyz=L@np.array([p.x,p.y,p.z])
    qq=np.array([q.w,q.x,q.y,q.z])
    n=np.linalg.norm(qq)
    if not .95<n<1.05 or not np.isfinite(xyz).all() or np.linalg.norm(xyz)>1000:return
    w,x,y,z=qq/n
    R=np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],
                [2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],
                [2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])
    Q=L@R@L.T
    send('O',s,*xyz,math.atan2(Q[1,0],Q[0,0]),age*1000)
def sport(m):
    if np.isfinite([*m.position,*m.imu_state.rpy,*m.foot_position_body,*m.velocity]).all():
        send('S',time.time(),*m.position,*m.imu_state.rpy,m.mode,*m.velocity,list(m.foot_position_body))
def cloud(m):
    global lastcloud
    now=time.monotonic()
    if now-lastcloud<.245: return
    lastcloud=now
    s=stamp(m)
    if not -.1<time.time()-s<.75 or m.header.frame_id.lstrip('/') not in ('camera_init','odom'):return
    if not (0<m.width*m.height<=250000 and 12<=m.point_step<=256 and m.row_step>=m.point_step*m.width): return
    fields={f.name:f for f in m.fields}
    if any(k not in fields or fields[k].offset!=4*i or fields[k].datatype!=7 for i,k in enumerate('xyz')):return
    raw=bytes(m.data)
    if len(raw)!=m.row_step*m.height:return
    p=np.ndarray((m.height,m.width,3),dtype='>f4' if m.is_bigendian else '<f4',buffer=raw,
                 strides=(m.row_step,m.point_step,4)).reshape(-1,3)
    p=p[::max(1,(len(p)+3499)//3500)]
    a=p[np.isfinite(p).all(axis=1)]@L.T
    a=a[(a[:,2]>floor-.16)&(a[:,2]<floor+2.35)]
    if a.size:
        send('C',s,base64.b64encode(a.astype('<f4').tobytes()).decode())
def status():
    pano=None
    try:
        path=Path('/dev/shm/orbvi_live')
        obj=json.loads((path/'status.json').read_text())
        if obj['state']=='running' and 0<=time.time()-(path/'pano.jpg').stat().st_mtime<2:
            pano=float(obj['pano_fps'])
    except (OSError,KeyError,ValueError): pass
    pid=next((int(d.name) for d in Path('/proc').glob('[0-9]*') if procname(d)=='fastlio_mapping'),None)
    send('H',time.time(),floor,pid,cal.get('fast_lio_pid'),pano)
def procname(d):
    try:return (d/'comm').read_text().strip()
    except OSError:return ''
def image():
    p=Path('/dev/shm/orbvi_live/pano.jpg')
    try:
        if 0<=time.time()-p.stat().st_mtime<1.5:
            data=p.read_bytes()
            if len(data)<1500000 and data.startswith(b'\xff\xd8') and data.endswith(b'\xff\xd9'):
                send('J',base64.b64encode(data).decode())
    except OSError: pass

ChannelFactoryInitialize(0,'eth0')
status()
subs=[]
for t,kind,fn in [('rt/Odometry',Odometry_,odom),('rt/lf/sportmodestate',SportModeState_,sport),('rt/cloud_registered',PointCloud2_,cloud)]:
    sub=ChannelSubscriber(t,kind)
    subs.append(sub)
    sub.Init(fn,5)
# A local heartbeat is required. Network loss also ends the temporary reader.
last=time.monotonic(); last_status=last
try:
    while time.monotonic()-last<12:
        if select.select([sys.stdin],[],[],1)[0]:
            line=sys.stdin.readline()
            if not line:break
            if line.strip() in ('poll','pano'):
                last=time.monotonic()
                if line.strip()=='pano':image()
        if time.monotonic()-last_status>1:
            status()
            last_status=time.monotonic()
finally:
    for sub in subs:sub.Close()
