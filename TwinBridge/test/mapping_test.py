"""Offline checks; no DDS, no new scans, no activation of production versions."""
import json,sys,unittest,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'mapping'))
import lab
from observations import *
from patches import fuse,ray_clear
from register import register
from relocalize import localize,measured_surface

class Mapping(unittest.TestCase):
    def test_known_transform(self):
        rng=np.random.default_rng(73)
        sample=np.vstack([rng.uniform(a,b,size=(620,3)) for a,b in [
           ((-2,-1,0),(-1.95,4,2.5)),((1,-2,0),(3,-1.98,2.4)),
           ((3.3,-.2,.3),(3.4,1.6,1.95)),((.1,2.4,.69),(1.8,3,.74))]])
        T=planar(np.deg2rad(123),42.2,66.4)
        r=register(sample,apply(sample,T))
        self.assertTrue(r['accepted'],r)
        A=np.asarray(r['best']['matrix'])
        self.assertLess(np.linalg.norm(A[:2,3]-T[:2,3]),.10)
        self.assertLess(abs(np.arctan2(*(A[:2,:2]@T[:2,:2].T)[:,0][::-1])),np.deg2rad(2))
    def test_one_window_does_not_add(self):
        rng=np.random.default_rng(4)
        base=rng.random((200,3));change=rng.random((200,3))+[2,0,0]
        extra=np.vstack([base,change])
        out,stats,_,_=fuse(base,[(base,None),(extra,None),(base,None)])
        self.assertLess(out[:,0].max(),1.1)
        out,stats,_,_=fuse(base,[(extra,None)]*3)
        self.assertGreater(out[:,0].max(),2.5)
    def test_no_deletion_from_missing_hits_or_one_view(self):
        pts=np.array([[1.,0,0],[3.,1,0]])
        def ray(x):
            o=np.array([[0.,x,0]]*31)
            q=np.array([[2.,-x+h,0.] for h in np.linspace(-.15,.15,31)])
            return q,o
        self.assertFalse(ray_clear(pts,[ray(0)]*4).any())
        self.assertFalse(ray_clear(pts,[ray(0),ray(.5)]).any())
        self.assertEqual(ray_clear(pts,[ray(0),ray(.1),ray(.55)]).tolist(),[True,False])
    @unittest.skipUnless((ROOT/'archive/1797337798396/scan.ply').is_file(),'requires private lidar archive')
    def test_actual_blender_exports_and_holdout(self):
        r,pts=localize(ROOT/'archive'/'1797337798396','r002')
        self.assertTrue(r['measured']['accepted'])
        self.assertFalse(r['campus']['accepted'])
        self.assertIsNone(r['campus_pose']);self.assertIsNone(r['campus_from_O'])
        self.assertLess(r['measured']['best']['median_m'],.07)
        self.assertGreater(len(pts),5000)
        self.assertGreater(len(measured_surface('r003')),10000)
        self.assertLess(np.linalg.norm(np.subtract(r['measured_pose'][:2],[-.49,-.02])),.04)
    @unittest.skipUnless((ROOT/'runs/1797341605017').is_dir(),'requires private version history')
    def test_isolated_rollback_repeat_and_freshness(self):
        old=lab.PUBLIC
        try:
            with tempfile.TemporaryDirectory() as d:
                lab.PUBLIC=Path(d)
                for v in ['r001','r002','r003']:
                    (lab.PUBLIC/v).mkdir()
                    for f in ['report.json','lab.glb']:shutil.copy(old/v/f,lab.PUBLIC/v/f)
                lab.activate('r003');lab.activate(lab.get_state()[0]['parent'])
                self.assertEqual(lab.current()['version'],'r002')
                lab.activate('r003')
                oldindex=(lab.PUBLIC/'latest.json').read_bytes()
                files=sorted((ROOT/'runs'/'1797341605017').glob('*.json.gz'))
                with self.assertRaisesRegex(ValueError,'stale'):lab.integrate(files)
                with self.assertRaises(ValueError):lab.activate('../measured')
                self.assertEqual((lab.PUBLIC/'latest.json').read_bytes(),oldindex)
        finally:lab.PUBLIC=old
if __name__=='__main__':unittest.main(verbosity=2)
