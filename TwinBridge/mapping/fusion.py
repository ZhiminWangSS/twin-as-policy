"""Closed-file Shadow matching to the web campus, given the research building and storey only."""
from pathlib import Path
import sys,json,hashlib,argparse,shutil
import numpy as np
from observations import ROOT,APP,apply,pose_to,sparse
from lab import PUBLIC,floor_scan,dump
from register import register,model_surface,xyz_features
from align_lab_v2 import sample
from relocalize import measured_surface
OUT=PUBLIC.parent/'fusion'
INDEX=ROOT/'fusion'
def read(f):return json.loads(f.read_text())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def build_features(wd, layer):
    meta=read(wd/'geometry.json')
    assert sha(wd/'campus.glb')==meta['glb_sha256']
    raw=np.fromfile(wd/'floor.f32','<f4').reshape(-1,3,3)
    raw[:,:,2]-=meta['model_enu_from_v2'][2][3]
    q=[];i=0
    for k,n in meta['layers'].items():
        t=raw[i:i+n];i+=n
        t=t[(t[:,:,2].max(axis=1)>.16)&(t[:,:,2].min(axis=1)<2.38)]
        if not len(t):continue
        p=sample(t)
        p=p[(p[:,2]>.16)&(p[:,2]<2.38)]
        if len(p):q.append(sparse(p,.035))
    assert len(raw)==i and layer in meta['layers']
    return meta,xyz_features(np.vstack(q),.075)

def index(wd):
    meta,features=build_features(wd,'Fusion_Suite')
    INDEX.mkdir(exist_ok=True);OUT.mkdir(exist_ok=True)
    np.savez_compressed(INDEX/'floor.npz',xyz=features)
    meta.update(index_sha256=sha(INDEX/'floor.npz'),features=len(features))
    dump(INDEX/'geometry.json',meta)
    shutil.copyfile(wd/'campus.glb',OUT/'campus.glb')

def delta(p,q):
    return dict(distance_m=float(np.linalg.norm(p[:2]-q[:2])),angle_deg=float(abs(np.degrees(np.angle(np.exp(1j*(p[3]-q[3])))))))
def run(first,second,publish=False,*,multistart=False):
    meta=read(INDEX/'geometry.json')
    assert sha(OUT/'campus.glb')==meta['glb_sha256'] and sha(INDEX/'floor.npz')==meta['index_sha256']
    target=np.load(INDEX/'floor.npz')['xyz']
    T=np.array(meta['model_enu_from_v2'])
    l03=model_surface()
    local=measured_surface('r003')
    v2=read(PUBLIC.parent/'lab-v2/alignment.json')
    assert v2['reference']=='r003' and v2['local_preview']
    B=np.array(v2['v2_from_lab'])
    def evaluate(d,expanded):
        info=read(d/'session.json');summary=info['summary']
        assert summary['shadow'] and summary['frame']=='leveled_O' and summary['paired']>=10 and not summary['truncated']
        p,b,F,ground,epoch=floor_scan(d)
        # Independent 360 degree search for each input. Only compare other paths afterwards.
        direct=register(p,target,multistart=expanded)
        prior=register(p,l03)
        indirect=register(p,local)
        M=np.array(direct['best']['matrix']);M[2,3]=T[2,3]
        via=T@B@np.array(indirect['best']['matrix'])@F
        body=np.array([[row['body_O'][k] for k in ('x','y','z','yaw')] for row in info['path']])
        loc=pose_to(body,M@F)
        v=pose_to(body,np.linalg.inv(T)@M@F)
        diff=delta(loc[-1],pose_to(body,via)[-1])
        checks=dict(geometry=direct['accepted'],local=indirect['accepted'],cross=diff['distance_m']<.15 and diff['angle_deg']<3,
                    floor=ground['p95_m']<.05,sync=summary['max_skew_ms']<=25 and summary['paired']>=.8*summary['scans'])
        out=dict(capture=d.name,summary=summary,ground=ground,old_floor=prior,direct=direct,via_r003=indirect,cross=diff,
            checks=checks,accepted=all(checks.values()),model_from_odom=(M@F).tolist(),pose=loc[-1].tolist(),pose_v2=v[-1].tolist(),
            body_odom=body[-1].tolist(),stamp=info['path'][-1]['stamp'],span_m=np.ptp(body[:,:2],axis=0).tolist())
        print(d.name,checks,'prior',prior['best']['inlier'],'new',direct['best']['inlier'],direct['best']['median_m'],direct['margin'],'v2',v[-1],'cross',diff,flush=True)
        return out,apply(p,M)
    a,_=evaluate(first,multistart);b,cloud=evaluate(second,multistart)
    archive=ROOT/'archive/1797337798396'
    h,_=evaluate(archive,False)
    if a['summary']['epoch']!=b['summary']['epoch'] or a['summary']['last']>=b['summary']['first']:
        raise ValueError('Expected two separate scans within the same odometry epoch')
    # Compare both solutions on the SAME body pose even if the operator moved between windows.
    ref=np.array([b['body_odom']])
    repeat=delta(pose_to(ref,np.array(a['model_from_odom']))[0],np.array(b['pose']))
    ok=a['accepted'] and b['accepted'] and repeat['distance_m']<.15 and repeat['angle_deg']<3
    print('repeat',repeat,'allow shadow',ok,flush=True)
    report=dict(schema='twinbridge.fusion.1',shadow=True,verified=False,control=False,accepted=ok,
        building='科研楼',storey=3,glb_sha256=meta['glb_sha256'],blend_sha256=meta['source'],model_enu_from_v2=T.tolist(),
        reference_features=meta['features'],epoch=b['summary']['epoch'],first=a,latest=b,repeat=repeat,holdout=h)
    if multistart:
        # Retain the original archived benchmark as well as its expanded result.
        # Neither the archived scan nor its pose participates in the live search.
        report['multistart']=True
        report['holdout_multistart'],_=evaluate(archive,True)
    if publish:
        if not ok:raise ValueError('Ambiguous or inconsistent. No pose published.')
        pts=cloud[(cloud[:,2]>T[2,3]+.13)&(cloud[:,2]<T[2,3]+2.38)]
        report['points']='scan-'+b['capture']+'.json'
        dump(OUT/report['points'],dict(capture=b['capture'],xyz=np.rint(pts*1000).astype(int).reshape(-1).tolist()))
        dump(OUT/'match.json',report)
    return report
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--index',type=Path)
    ap.add_argument('--publish',action='store_true')
    ap.add_argument('--multistart',action='store_true',help='Also refine neighboring grid cells on the campus model')
    ap.add_argument('first',type=Path);ap.add_argument('second',type=Path)
    a=ap.parse_args()
    if a.index:index(a.index)
    run(a.first,a.second,a.publish,multistart=a.multistart)
