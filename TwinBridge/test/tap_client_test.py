"""No robot dependencies, motion API, or GPT calls."""
import io
import json
import math
import sys
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root.parent)]
from tap_go2 import client, executor
from tap_go2.sensors import Onboard, pair


def observation():
    t = time.time()
    return dict(seq=3,frame_stamp=t,skew_ms=-5,fetch_ms=7,epoch='123',level_current=True,
                pair='interpolated',odom=dict(x=1,y=1,z=0,yaw=0,stamp=t),
                jpeg=b'\xff\xd8data\xff\xd9',remote='AUTO')


class Samples(unittest.TestCase):
    def test_body_once_and_wrap(self):
        rows=[['O',1,2,3,4,math.radians(179),10],['O',1.1,4,5,4,math.radians(-179),20]]
        p,k,s=pair(rows,1.05)
        self.assertAlmostEqual(abs(p['yaw']),math.pi)
        self.assertAlmostEqual(p['x'],3.295)
        self.assertAlmostEqual(p['y'],4)
        self.assertEqual(k,'interpolated')
        self.assertAlmostEqual(abs(s),50)
        self.assertEqual(pair(rows,1.15)[1],'nearest')

    def test_bad_data(self):
        a=['O',10,0,0,0,0,0]
        for rows,t in [([],10),([a],10.1),([a,a],10),([a,['O',11,0,0,0,0,0]],10.01),
                       ([['O',10,0,0,0,float('nan'),0]],10)]:
            self.assertRaises(ValueError,pair,rows,t)

    def test_restart(self):
        source=Onboard()
        source.ingest(['H',1,1,True,'AUTO','first'])
        source.ingest(['O',1,0,0,0,0,0])
        self.assertRaises(RuntimeError,source.ingest,['H',2,2,False,'WAITING','new'])
        self.assertFalse(source.poses)

    def test_old_calibration_blocks_before_upload(self):
        s=observation()
        s['level_current']=False
        policy=client.Policy('http://127.0.0.1:8780')
        policy.request=Mock()
        self.assertRaises(RuntimeError,policy.step,s)
        src=Mock()
        src.sample.return_value=s
        self.assertRaises(RuntimeError,client.cycle,src,policy,False,threading.Event())
        policy.request.assert_not_called()

    def test_command_boundary(self):
        for values in [(.0999,0,0),(2.5001,0,0),(.15,0,.1),(-.15,0,math.pi),(.18,.08,.4),
                       (0,0,.2),(float('nan'),0,0),(.15,0,False)]:
            self.assertRaises(ValueError,executor.validate,*values)
        executor.validate(.15,.025,math.atan2(.025,.15))
        for length in (.09999999999999645, .20000000000000323, .21, .6, 1., 2.5):
            for angle in (0, 20, -20.000000000000675):
                yaw=math.radians(angle)
                xyz=(length*math.cos(yaw),length*math.sin(yaw),yaw)
                executor.validate(*xyz)
                cmd=dict(action='move_to',mode='dual_rate',dx=xyz[0],dy=xyz[1],dtheta=yaw)
                self.assertEqual(client.check_command(cmd),xyz)
        self.assertRaises(ValueError,client.Policy,'http://untrusted.invalid')
        self.assertRaises(ValueError,client.check_command,dict(action='move_to',mode='pure_image'))

    def test_stop_or_changed_goal_rejects_before_proposal(self):
        policy,src=Mock(),Mock()
        src.sample.return_value=observation()
        src.remote='AUTO'
        a=dict(ok=True,stopped=False,goal=[1,2,0],reloc='gpt')
        policy.health.side_effect=[a,{**a,'goal':[9,2,0]}]
        policy.step.return_value=dict(action='move_to',mode='dual_rate',dx=.15,dy=0,dtheta=0)
        with patch.object(executor,'Executor') as adapter,redirect_stdout(io.StringIO()):
            self.assertRaises(RuntimeError,client.cycle,src,policy,True,threading.Event())
            adapter.assert_not_called()

    def test_mock_can_only_dry_run(self):
        from tap_policy.mock_go2_loop import local_service,demo_jpeg
        from tap_policy.policy import Policy
        sim=Policy(start='lab')
        sim.goal=sim.world.nodes['cab 3']
        jpg=demo_jpeg()
        with local_service(sim) as (url,conn):
            proxy=client.Policy(url)
            proxy.conn=lambda *a,**kw: conn(url)
            s=observation()
            s['jpeg']=jpg
            source=Mock()
            source.sample.return_value=s
            log=io.StringIO()
            with patch.object(executor,'Executor') as adapter,redirect_stdout(log):
                self.assertTrue(client.cycle(source,proxy,False,threading.Event()))
                self.assertRaises(RuntimeError,client.cycle,source,proxy,True,threading.Event())
                adapter.assert_not_called()
            self.assertEqual(json.loads(log.getvalue())['action'],'move_to')
            self.assertEqual(sim.world.latest_jpeg,jpg)
            self.assertEqual(sim.prev.stamp,s['odom']['stamp'])


if __name__=='__main__':
    unittest.main()
