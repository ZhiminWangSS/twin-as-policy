"""Offline clock, sensor and registration failure injection."""
from pathlib import Path
import sys,unittest
from types import SimpleNamespace as NS
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/d) for d in ('boot','mapping')]
from guard import Clock,Health
from onboard import combine,close,pose
from observations import horizontal,apply
import numpy as np
def msg(t,x=0):
    v=lambda x:NS(x=x,y=.0,z=.0)
    return NS(header=NS(stamp=NS(sec=int(t),nanosec=round((t-int(t))*1e9))),
        width=20000,height=1,angular_velocity=v(.01),linear_acceleration=v(1.),
        pose=NS(pose=NS(position=v(x),orientation=NS(x=0,y=0,z=0,w=1))))
def feed(h,delay=0,x=0,still=True):
    for i in range(401):
        t=i/200; m=msg(100+t)
        if not still:m.angular_velocity.x=.2
        h.add('imu',t,100+t,m)
        if i%20==0:
            h.add('lidar',t,100+t,msg(100+t-.105))
            h.add('odom',t,100+t,msg(100+t-delay,x))
    return h
class Boot(unittest.TestCase):
    def test_real_boot_timeline(self):
        c=Clock(16,100)
        c.sample(24,108,False);self.assertFalse(c.ready(24))
        self.assertTrue(c.sample(43,40540,True));self.assertFalse(c.ready(46))
        self.assertFalse(c.sample(48,40545,True));self.assertTrue(c.ready(48))
        self.assertTrue(c.sample(49,40544,True));self.assertFalse(c.ready(49))
    def test_offline_then_delayed_sync(self):
        c=Clock(0,30);c.sample(90,120,False)
        self.assertFalse(c.ready(90));self.assertTrue(c.ready(101))
        self.assertTrue(c.sample(110,900,True));self.assertFalse(c.ready(112))
    def test_old_data_even_if_streaming(self):
        h=feed(Health(),delay=166)
        self.assertEqual(h.problem(2),'odom timestamp')
        self.assertFalse(h.recover(2,h.problem(2)));self.assertTrue(h.recover(6,h.problem(2)))
    def test_sensor_and_quiet_start(self):
        self.assertFalse(feed(Health()).problem(2))
        self.assertIn('stationary',feed(Health(),still=False).problem(2,True))
        h=feed(Health());h.add('odom',2.1,102.1,msg(102.1,4));self.assertTrue(h.fault)
        self.assertTrue(feed(Health(),x=19000).fault)
        self.assertTrue(feed(Health(),x=float('nan')).fault)
        self.assertTrue(feed(Health()).problem(4))
    def test_project_once(self):
        self.assertAlmostEqual(pose(msg(3),np.eye(3))[0],-.295)
        u=np.random.default_rng(0).uniform(-2,2,(5000,2))
        p=np.column_stack([u,.02*u[:,0]-.03*u[:,1]-.43])
        F,quality=horizontal(p,0.)
        self.assertLess(abs(quality['floor_at_origin_m']+.43),.001)
        self.assertLess(np.max(abs(apply(p,F)[:,2])),1e-6)
    def test_reject_epochs_overlap_and_disagreement(self):
        a=dict(summary=dict(first=0,last=20,epoch='a'))
        for f,e in [(21,'b'),(19,'a')]:
            with self.assertRaises(ValueError):combine(a,dict(summary=dict(first=f,epoch=e)),{},1)
        self.assertFalse(close(dict(distance_m=.32,angle_deg=1)))
        self.assertFalse(close(dict(distance_m=.05,angle_deg=3.5)))
if __name__=='__main__':unittest.main()
