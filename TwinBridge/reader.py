"""TwinBridge V1: ephemeral DDS subscriber. Read-only odometry, and local remote monitor."""
import hashlib, sys, time, os, select, json, math, threading
from pathlib import Path
import numpy as np
from unitree_sdk2py.core.channel import ChannelFactoryInitialize, ChannelSubscriber
from unitree_sdk2py.idl.nav_msgs.msg.dds_ import Odometry_

cal_text = Path('/home/unitree/geonav_go2/fast_lio_calib.json').read_text()
cal = json.loads(cal_text)
boot = Path('/proc/sys/kernel/random/boot_id').read_text()
L = np.asarray(cal['R_level'], dtype=float)
if L.shape != (3,3) or not np.allclose(L@L.T,np.eye(3),atol=1e-4) or np.linalg.det(L)<.999:
    raise ValueError("Invalid leveling matrix")
# Use a separate monitor instance. Its state never changes any running control service.
gate = remote_sub = None
try:
    sys.path.insert(0,'/home/unitree/lightnav_ws')
    from remote_takeover import RemoteGate
    from unitree_sdk2py.idl.unitree_go.msg.dds_ import LowState_
    gate = RemoteGate()
except ImportError:
    pass
lock = threading.Lock()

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
    send('O',s,*xyz,math.atan2(Q[1,0],Q[0,0]),age*1000,
         dict(x=p.x,y=p.y,z=p.z,yaw=math.atan2(R[1,0],R[0,0]),
              frame=m.header.frame_id,child_frame=m.child_frame_id))
def procname(d):
    try:return (d/'comm').read_text().strip()
    except OSError:return ''

def status(echo=None):
    pid=next((int(d.name) for d in Path('/proc').glob('[0-9]*') if procname(d)=='fastlio_mapping'),None)
    epoch=None
    if pid:
        try:
            start=Path('/proc/%d/stat'%pid).read_text().split()[21]
            epoch=hashlib.sha256((boot+start+cal_text).encode()).hexdigest()[:24]
        except (OSError,IndexError):
            pid=None
    send('H',time.time(),pid,pid is not None and pid==cal.get('fast_lio_pid'),gate.snapshot()[0] if remote_sub else 'UNKNOWN',epoch,echo)
ChannelFactoryInitialize(0,'eth0')
if gate:
    try:
        remote_sub=ChannelSubscriber("rt/lf/lowstate",LowState_)
        remote_sub.Init(lambda msg: gate.update(msg.wireless_remote),1)
    except Exception:
        remote_sub=None
status()
sub=ChannelSubscriber("rt/Odometry",Odometry_)
sub.Init(odom,5)
last=time.monotonic()
try:
    while time.monotonic()-last<10:
        if select.select([sys.stdin],[],[],1)[0]:
            cmd=sys.stdin.readline().strip().split()
            if not cmd or cmd[0]!='poll' or len(cmd)>2:break
            last=time.monotonic()
            status(cmd[1] if len(cmd)==2 else None)
finally:
    sub.Close()
    if remote_sub:remote_sub.Close()
