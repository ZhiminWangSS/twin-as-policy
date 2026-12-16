"""Monotonic watchdog for Mid-360S. Pure checks also used for recorded fault tests."""
import math
from collections import deque

class Clock:
    def __init__(self,mono,wall):
        self.start=self.stable=mono
        self.offset=wall-mono
        self.synced=False
        self.since=None
    def sample(self,mono,wall,synced):
        jump=abs(wall-mono-self.offset)>.25
        self.offset=wall-mono
        if jump:self.stable=mono
        if not synced:self.since=None
        elif self.since is None or jump:self.since=mono
        self.synced=synced
        return jump
    def ready(self,mono):
        # timesyncd creates its marker only after the first successful sync this boot.
        # A disconnected lab may start on local time. Any later step recycles both nodes.
        if self.synced:return self.since is not None and mono-self.since>=4
        return mono-self.start>=100 and mono-self.stable>=15

def length(v):
    return math.sqrt(v.x*v.x+v.y*v.y+v.z*v.z)

class Health:
    def __init__(self):
        self.lidar=deque(maxlen=22)
        self.imu=deque(maxlen=240)
        self.odom=deque(maxlen=22)
        self.bad_since=None
        self.fault=None
        self.last_pose=None
    def add(self,key,mono,wall,m):
        stamp=m.header.stamp.sec+m.header.stamp.nanosec*1e-9
        q=getattr(self,key)
        ok=-.10<wall-stamp<.65 and (not q or stamp>q[-1][1])
        still=True
        if key=='imu':
            a=length(m.linear_acceleration);w=length(m.angular_velocity)
            ok=ok and math.isfinite(a+w)
            still=.88<a<1.12 and w<.12
        if key=='lidar':ok=ok and m.width*m.height>500
        if key=='odom':
            pose=m.pose.pose;p=pose.position;r=pose.orientation
            xyz=(p.x,p.y,p.z)
            if not (length(p)<1000 and .95<r.x*r.x+r.y*r.y+r.z*r.z+r.w*r.w<1.05):
                self.fault='nonfinite or implausible pose'
            if self.last_pose:
                t,prev=self.last_pose;dt=stamp-t
                if 0<dt<1.2 and math.dist(xyz,prev)>max(.6,dt*6):
                    self.fault='discontinuous odometry'
            self.last_pose=(stamp,xyz)
        q.append((mono,stamp,ok,still))
    def problem(self,now,starting=False):
        if self.fault:return self.fault
        for key in (('imu','lidar') if starting else ('imu','lidar','odom')):
            q=getattr(self,key)
            if len(q)<(100 if key=='imu' else 10) or now-q[-1][0]>.55:return key+' missing or delayed'
            span=q[-1][0]-q[0][0]
            if span<=0:return key+' receive time'
            hz=(len(q)-1)/span
            if not ((80<hz<400) if key=='imu' else (6<hz<16)):return key+' receive rate'
            if sum(r[2] for r in q)<.90*len(q) or abs(q[-1][1]-q[0][1]-span)>.27:return key+' timestamp'
            if starting and key=='imu' and sum(r[3] for r in q)<.95*len(q):return 'waiting for stationary IMU'
        return ''
    def recover(self,now,problem):
        if not problem:self.bad_since=None;return False
        if self.bad_since is None:self.bad_since=now
        return bool(self.fault) or now-self.bad_since>=4
