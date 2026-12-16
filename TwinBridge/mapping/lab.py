#!/usr/bin/env python3
"""Build, validate and increment the measured lab twin. No robot control channel."""
import argparse,hashlib,time,fcntl,sys,os
from observations import *
from register import register,model_surface,xyz_features
from patches import fuse
from mesh import export

PUBLIC=APP/'web'/'measured'
HISTORY=ROOT/'history'
def dump(path,obj):
    tmp=path.with_suffix('.writing')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2,default=lambda x:x.item()))
    tmp.replace(path)
def current():
    p=PUBLIC/'latest.json'
    return json.loads(p.read_text()) if p.exists() else None

def compatible(base,q):
    a=xyz_features(q,.14);b=xyz_features(base,.09)
    if not len(a) or not len(b):return 0.
    return float((cKDTree(b).query(a)[0]<.2).mean())

def floor_scan(directory):
    obj=json.loads((directory/'session.json').read_text())
    pose=obj['path'][0]['body_O']
    b=np.array([[pose[k] for k in ('x','y','z','yaw')]])
    p=np.loadtxt(directory/'scan.ply',skiprows=8)
    F,quality=horizontal(p,b[0,2])
    return apply(p,F),b,F,quality,obj['summary']['epoch']

def inspect_archive(base):
    # The first capture is held out; the two other windows can be added after validation.
    result=[];extra=[]
    for name,d in [('holdout',ROOT/'archive'/'1797337798396'),('higher',APP/'surveys'/'1797337828295'),('lower',ROOT/'archive'/'1797337956795')]:
        if not d.exists():continue
        p,b,F,quality,e=floor_scan(d)
        r=register(p,base);M=np.array(r['best']['matrix'])
        entry=dict(name=name,capture=d.name,source_epoch=e,registration=r,pose_candidate=pose_to(b,M@F)[0].tolist(),local_from_odom=(M@F).tolist(),floor=quality)
        if name!='holdout' and r['accepted']:
            extra.append((apply(p,M),None))
        result.append(entry)
    return result,extra

def features(p,track):
    w=walls(p);d=desks(p)
    heights,edges=np.histogram(p[:,2],bins=np.arange(2.35,3.9,.02))
    height=float(edges[heights.argmax()]+.01) if heights.max()>100 else None
    # A door needs two observed jambs on a common wall, no occupied aperture
    # and independent evidence of passage. Long parallel planes alone are ambiguous.
    openings=[];corridors=[]
    for a in w:
        i=a['axis'];j=1-i
        for b in w:
            if a is b or i!=b['axis']:continue
            width=b['lo']-a['hi'];gap=b['at']-a['at']
            if abs(gap)<.14 and .72<=width<=2.3:
                mid=(b['lo']+a['hi'])/2
                section=(np.abs(p[:,i]-a['at'])<.13)&(np.abs(p[:,j]-mid)<width*.4)&(p[:,2]>.2)&(p[:,2]<2)
                seen=track[np.abs(track[:,j]-mid)<width/2,i]-a['at']
                crossed=len(seen)>2 and seen.min()<-.32 and seen.max()>.32
                if section.sum()<6:
                    openings.append(dict(axis=i,at=a['at'],center=mid,width=width,crossed=bool(crossed)))
            lo=max(a['lo'],b['lo']);hi=min(a['hi'],b['hi'])
            if 1.1<=gap<=3.5 and hi-lo>=3.0:
                middle=track[(track[:,i]>a['at'])&(track[:,i]<b['at'])&(track[:,j]>lo)&(track[:,j]<hi),j]
                corridors.append(dict(axis=i,from_m=a['at'],to_m=b['at'],lo=lo,hi=hi,crossed=bool(len(middle)>2 and np.ptp(middle)>2.)))
    return w,d,openings,corridors,height

def publish(base,meta,track,added,removed,reason):
    HISTORY.mkdir(parents=True,exist_ok=True);PUBLIC.mkdir(parents=True,exist_ok=True)
    version='r%03d'%(max([int(f.name[1:]) for f in HISTORY.glob('r[0-9]*') if f.is_dir()]+[0])+1)
    prior=current();temp=HISTORY/('tmp-'+str(time.time_ns()));temp.mkdir()
    prior_version=prior['version'] if prior else None
    w,d,doors,halls,h=features(base,track)
    scores=register(base,model_surface())
    meta=dict(meta,version=version,parent=prior_version,reason=reason,frame='lab_metric',units='m',shadow=True,
              time=time.time(),points=len(base),walls=w,desks=d,door_candidates=doors,corridor_candidates=halls,
              ceiling=h,campus=scores,campus_from_lab=None,verified=False)
    if scores['accepted']:
        mat=np.array(scores['best']['matrix']);mat[2,3]=8.82
        meta['campus_from_lab']=mat.tolist()
    meta['shape']=export(temp/'lab.glb',base,w,d,h or 2.7)
    meta['glb_sha256']=hashlib.sha256((temp/'lab.glb').read_bytes()).hexdigest()
    meta['last_body']=track[-1].tolist()
    meta['trajectory']=track[::max(1,len(track)//900),:].round(4).tolist()
    np.savez_compressed(temp/'state.npz',cloud=base,track=track)
    for name,pts in [('cloud',base),('positive',added),('retired',removed)]:
        (temp/(name+'.json')).write_text(json.dumps(np.rint(pts*1000).astype(int).reshape(-1).tolist(),separators=(',',':')))
    dump(temp/'report.json',meta)
    temp.rename(HISTORY/version)
    web=PUBLIC/version;web.mkdir()
    for name in ['lab.glb','report.json','cloud.json','positive.json','retired.json']:
        os.link(HISTORY/version/name,web/name)
    activate(version)
    print(version,reason,'points',len(base),'walls',len(w),'worktops',len(d),'floor',meta['shape']['floor_m2'],'campus',scores['accepted'],scores['best']['inlier'],scores['margin'],flush=True)
    return meta

def activate(version):
    if not version or not version.startswith('r') or not version[1:].isdigit():raise ValueError('invalid version')
    obj=json.loads((PUBLIC/version/'report.json').read_text())
    if hashlib.sha256((PUBLIC/version/'lab.glb').read_bytes()).hexdigest()!=obj['glb_sha256']:raise ValueError('mesh checksum mismatch')
    if not (HISTORY/version/'state.npz').is_file():raise ValueError('missing state')
    dump(PUBLIC/'latest.json',dict(version=version,epoch=obj['epoch'],updated=time.time(),history=sorted([x.name for x in PUBLIC.glob('r[0-9]*') if x.is_dir()],reverse=True)))

def get_state():
    v=current()['version'];m=json.loads((HISTORY/v/'report.json').read_text())
    with np.load(HISTORY/v/'state.npz') as s:return m,s['cloud'],s['track']

def record_stats(t,b,ids):
    return dict(first=float(t[0]),last=float(t[-1]),frames=len(b),blocks=ids,
                horizontal_span_m=np.ptp(b[:,:2],axis=0).tolist(),yaw_span_deg=float(np.degrees(np.ptp(np.unwrap(b[:,3])))))
def bootstrap(paths):
    ep,t,b,clouds,origins,ids=load_runs(paths)
    raw=sparse(np.vstack(clouds),.045,2)
    F,info=horizontal(raw,b[0,2])
    theta,strength=axes(apply(raw,F))
    T=planar(-theta,0,0)@F
    data=[(apply(p,T),apply(o,T)) for p,o in zip(clouds,origins)]
    base,patch,plus,minus=fuse(np.empty((0,3)),data)
    if len(base)<1000 or strength<.35:raise ValueError('not enough support to establish local frame')
    meta=dict(epoch=ep,local_from_odom=T.tolist(),floor=info,axis_strength=float(strength),
              inputs=[record_stats(t,b,ids)],patch=patch,last_stamp=float(t[-1]),registrations=[])
    return publish(base,meta,pose_to(b,T),plus,minus,'initial')

def integrate(paths):
    meta,base,track=get_state()
    ep,t,b,clouds,origins,ids=load_runs(paths)
    if t[0]<=meta['last_stamp']:raise ValueError('stale or overlapping observation')
    if ep==meta['epoch']:
        T=np.array(meta['local_from_odom'])
    else:
        q=sparse(np.vstack(clouds[:4]),.055,2)
        F,_=horizontal(q,b[0,2]);reg=register(apply(q,F),base)
        if not reg['accepted']:raise ValueError('epoch changed and independent alignment was ambiguous')
        T=np.array(reg['best']['matrix'])@F
        meta['registrations'].append(dict(stamp=t[0],registration=reg,epoch=ep))
    data=[(apply(p,T),apply(o,T)) for p,o in zip(clouds,origins)]
    # Compare overlapping reference geometry before writing. A new place without
    # overlap is not automatically welded onto an existing room.
    overlap=compatible(base,data[0][0])
    if overlap<.46:raise ValueError('insufficient map overlap, retained previous version')
    result,patch,plus,minus=fuse(base,data,protect=False)
    patch['initial_overlap']=overlap
    meta.update(epoch=ep,local_from_odom=T.tolist(),last_stamp=float(t[-1]),patch=patch)
    meta['inputs'].append(record_stats(t,b,ids))
    return publish(result,meta,np.vstack([track,pose_to(b,T)]),plus,minus,'observations')

def add_history():
    meta,base,track=get_state()
    if meta.get('archives'):raise ValueError('archive already evaluated')
    checks,extra=inspect_archive(base)
    if len(extra)<2:raise ValueError('cross-epoch verification failed')
    transforms=[np.asarray(x['local_from_odom']) for x in checks if x['name']!='holdout']
    if np.linalg.norm(transforms[0][:3,3]-transforms[1][:3,3])>.12 or np.linalg.norm(transforms[0][:3,:3]-transforms[1][:3,:3])>.05:
        raise ValueError('contradictory views')
    result,patch,plus,minus=fuse(base,extra,protect=True)
    meta.update(archives=checks,patch=patch)
    for x in checks:print(x['name'],x['registration']['accepted'],x['registration']['best']['inlier'],x['registration']['margin'],flush=True)
    return publish(result,meta,track,plus,minus,'historical')

def update():
    prior=current()
    used=set()
    if prior:
        m,_,_=get_state()
        used={f for r in m['inputs'] for f in r['blocks']}
    changes=0
    for run in sorted((ROOT/'runs').glob('[0-9]*')):
        if not (run/'summary.json').exists():continue
        files=sorted(f for f in run.glob('*.json.gz') if run.name+'/'+f.name not in used)
        if len(files)<2:continue
        if current():integrate(files)
        else:bootstrap(files)
        changes+=1
    if not changes:print('No new closed capture windows.')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['update','archive','restore','undo','watch','status'])
    parser.add_argument('revision',nargs='?')
    args=parser.parse_args()
    def once(action):
        with (ROOT/'.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            if action=='update':update()
            elif action=='restore':activate(args.revision)
            elif action=='undo':activate(get_state()[0]['parent'])
            elif action=='archive':add_history()
            else:print(current())
    if args.action=='watch':
        while True:
            try:once('update')
            except ValueError as ex:print(ex,file=sys.stderr)
            time.sleep(10)
    else:once(args.action)
