"""Fit an unscaled lab-v2 export to a fixed metric lab frame. No ENU or robot writes."""
import argparse, hashlib, json, shutil, struct
from pathlib import Path
import numpy as np
from observations import ROOT, apply, pose_to
from register import register
from lab import PUBLIC, floor_scan

REFERENCE='r003'
HOLDOUT='1797337798396'
DEST=PUBLIC.parent/'lab-v2'

def sample(tri):
    a,b,c=np.moveaxis(tri,1,0)
    area=np.linalg.norm(np.cross(b-a,c-a),axis=1)/2
    n=int(area.sum()*1100)
    rng=np.random.default_rng(8123)
    idx=rng.choice(len(area),size=n,p=area.astype(float)/area.astype(float).sum())
    u,w=rng.random((2,n,1))
    u=np.sqrt(u)
    return (1-u)*a[idx]+u*((1-w)*b[idx]+w*c[idx])

def read(path):
    return json.loads(path.read_text())

def estimate(path):
    source=read(path/'source.json')
    buf=(path/'lab.glb').read_bytes()
    doc=json.loads(buf[20:20+struct.unpack_from('<I',buf,12)[0]])
    assert not doc.get('images') and all('uri' not in b for b in doc['buffers'])
    assert set('LabV2_'+k for k in source['layers'])==set(v['name'] for v in doc['nodes'])
    assert 'ArchivedDog' not in source['layers']
    # Do not match the extrapolated space beyond the doorway, or use a camera/dog as a prior.
    with np.load(path/'triangles.npz') as tri:
        assert {k:len(tri[k]) for k in tri.files}==source['layers']
        xyz=np.vstack([sample(tri[k]) for k in tri.files if not k.startswith('Hall')])
    report=read(PUBLIC/REFERENCE/'report.json')
    with np.load(ROOT/'history'/REFERENCE/'state.npz') as state:
        fit=register(state['cloud'],xyz)
    old=read(PUBLIC/'validation.json')
    assert old['source']==HOLDOUT and old['reference']=='r002' and old['measured']['accepted']
    p,b,F,_,epoch=floor_scan(ROOT/'archive'/HOLDOUT)
    assert epoch==old['epoch']
    check=register(p,xyz)
    T=np.array(fit['best']['matrix'])
    H=np.array(check['best']['matrix'])
    assert np.allclose(np.array(old['lab_from_O']),np.array(old['measured']['best']['matrix'])@F)
    via_lab=pose_to(b,T@old['lab_from_O'])[0]
    direct=pose_to(b,H@F)[0]
    xy=float(np.linalg.norm(direct[:2]-via_lab[:2]))
    angle=float(np.abs(np.degrees(np.angle(np.exp(1j*(direct[3]-via_lab[3]))))))
    ok=fit['accepted'] and check['accepted'] and xy<.15 and angle<3
    return dict(schema='twinbridge.lab-v2.v1',source=source,glb_sha256=hashlib.sha256(buf).hexdigest(),
        reference=REFERENCE,reference_sha256=report['glb_sha256'],frame=report['frame'],shadow=True,
        local_preview=ok,enu_verified=False,control=False,excluded=['Hall','HallRoof','ArchivedDog'],
        v2_from_lab=T.tolist(),lab_from_v2=np.linalg.inv(T).tolist(),registration=fit,
        last_body_v2=pose_to(np.array([report['last_body']]),T)[0].tolist(),
        holdout=dict(id=HOLDOUT,registration=check,via_r002=via_lab.tolist(),direct=direct.tolist(),
            delta_xy_m=xy,delta_yaw_deg=angle),unit='m',scale=1)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('export',type=Path)
    ap.add_argument('--publish',action='store_true')
    args=ap.parse_args()
    result=estimate(args.export)
    for k in ('registration','holdout','last_body_v2','local_preview'):
        print(k,result[k] if k!='holdout' else {j:v for j,v in result[k].items() if j!='registration'})
    if args.publish:
        if not result['local_preview']:raise ValueError('refusing a weak or inconsistent lab transform')
        DEST.mkdir(exist_ok=True)
        shutil.copyfile(args.export/'lab.glb',DEST/'lab.glb')
        (DEST/'alignment.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
