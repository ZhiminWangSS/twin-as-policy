"""Localize two independent synchronized LiDAR windows on the Go2, without a control interface."""
import os,sys,time,json,math,hashlib,gzip,traceback,fcntl
from pathlib import Path
import numpy as np
from observations import horizontal,apply,pose_to,grid
from register import register
from read_result import identity,ROOT
HERE=Path(__file__).resolve().parent
def encode(obj):
    return json.dumps(obj,allow_nan=False,separators=(',',':'),default=lambda x:x.item()).encode()
def put(name,data):
    tmp=name.with_suffix('.part')
    tmp.write_bytes(data);tmp.replace(name)
def pose(m,L):
    p=m.pose.pose.position;r=m.pose.pose.orientation
    q=np.array([r.w,r.x,r.y,r.z])
    if not .95<np.linalg.norm(q)<1.05:raise ValueError('quaternion')
    w,x,y,z=q/np.linalg.norm(q)
    R=np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],
                [2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],
                [2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])
    Q=L@R@L.T
    a=math.atan2(Q[1,0],Q[0,0])
    b=L@np.array([p.x,p.y,p.z])
    if not np.linalg.norm(b)<1000:raise ValueError('nonfinite pose')
    return [b[0]-.295*math.cos(a),b[1]-.295*math.sin(a),b[2],a]
def points(m,L):
    fields={f.name:f.offset for f in m.fields if f.datatype==7 and f.count==1}
    if not all(k in fields and fields[k]+4<=m.point_step for k in 'xyz'):raise ValueError('xyz fields')
    xyz=np.column_stack([np.ndarray((m.height,m.width),dtype='>f4' if m.is_bigendian else '<f4',
        buffer=m.data,offset=fields[k],strides=(m.row_step,m.point_step)).ravel() for k in 'xyz'])
    xyz=xyz[np.isfinite(xyz).all(axis=1)]
    return np.rint(1000*(xyz[::max(1,(len(xyz)+2999)//3000)]@L.T)).astype(np.int32)
def capture(pid,epoch,cal,seconds=20):
    import rclpy
    from nav_msgs.msg import Odometry
    from sensor_msgs.msg import PointCloud2
    from rclpy.qos import qos_profile_sensor_data
    L=np.array(cal['R_level'])
    if L.shape!=(3,3) or not np.allclose(L@L.T,np.eye(3),atol=1e-4) or np.linalg.det(L)<.999:raise ValueError('level')
    scans=[];poses=[]
    def collect(arr,m,convert):
        if m.header.frame_id.lstrip('/')!='camera_init':return
        t=m.header.stamp.sec+m.header.stamp.nanosec*1e-9
        if not -.10<time.time()-t<.65:return
        if arr and (t<=arr[-1][0] or t-arr[-1][0]>1.2):raise ValueError('sample gap')
        if len(arr)>seconds*14:raise ValueError('rate')
        arr.append((t,convert(m,L)))
    node=rclpy.create_node('twin_boot_observer_'+str(os.getpid()),start_parameter_services=False,enable_rosout=False)
    try:
        node.create_subscription(Odometry,'/Odometry',lambda m:collect(poses,m,pose),qos_profile_sensor_data)
        node.create_subscription(PointCloud2,'/cloud_registered',lambda m:collect(scans,m,points),qos_profile_sensor_data)
        start=time.monotonic()
        while time.monotonic()-start<seconds+5:
            rclpy.spin_once(node,timeout_sec=.25)
            if scans and poses and min(scans[-1][0],poses[-1][0])-scans[0][0]>=seconds-.01:break
    finally:node.destroy_node()
    if identity(pid)[0]!=epoch:raise ValueError('epoch changed')
    if len(scans)<seconds*8 or len(poses)<seconds*8:raise ValueError('too few frames')
    pairs=[];xyz=[];path=[]
    for t,q in scans:
        stamp,b=min(poses,key=lambda row:abs(row[0]-t))
        if abs(stamp-t)>.025:continue
        path.append(dict(stamp=stamp,body_O=dict(zip(['x','y','z','yaw'],b))))
        pairs.append([t,abs(stamp-t)*1000])
        d=np.hypot(q[:,0]-b[0]*1000,q[:,1]-b[1]*1000)
        xyz.append(q[(d>=500)&(d<=12000)&(np.abs(q[:,2]-b[2]*1000)<=4000)])
    if len(pairs)<.8*len(scans) or pairs[-1][0]-pairs[0][0]<seconds-1:raise ValueError('sync')
    q=np.vstack(xyz)
    idx=np.unique(grid(q,.05*1000),return_index=True)[1]
    q=q[np.sort(idx)]
    if len(q)>150000:raise ValueError('voxel budget')
    summary=dict(schema='twinbridge.scan.v1',shadow=True,epoch=epoch,frame='leveled_O',units='mm',
        first=pairs[0][0],last=pairs[-1][0],voxel_mm=50,position_verified=False,heading_verified=False,
        level_calibration='current' if cal.get('fast_lio_pid')==pid else 'previous',scans=len(scans),
        paired=len(pairs),max_skew_ms=max(r[1] for r in pairs),points=len(q),truncated=False)
    return dict(summary=summary,path=path),q
def delta(a,b):
    return dict(distance_m=float(np.linalg.norm(a[:2]-b[:2])),
                angle_deg=abs(math.degrees(math.atan2(math.sin(a[3]-b[3]),math.cos(a[3]-b[3])))))
def close(d):return d['distance_m']<.15 and d['angle_deg']<3
def evaluate(info,xyz,meta,room,floor):
    s=info['summary']
    body=np.array([[r['body_O'][k] for k in ('x','y','z','yaw')] for r in info['path']])
    raw=xyz.astype(float)/1000
    F,ground=horizontal(raw,body[0,2]);p=apply(raw,F)
    if ground['p95_m']>=.05:raise ValueError('floor')
    indirect=register(p,room,indexed=True)
    if not indirect['accepted']:raise ValueError('R003 mismatch')
    direct=register(p,floor,indexed=True,multistart=True)
    T=np.array(meta['T']);B=np.array(meta['B'])
    M=np.array(direct['best']['matrix']);M[2,3]=T[2,3]
    loc=pose_to(body,M@F)[-1]
    v=pose_to(body,np.linalg.inv(T)@M@F)[-1]
    alt=pose_to(body,T@B@np.array(indirect['best']['matrix'])@F)[-1]
    diff=delta(loc,alt)
    checks=dict(geometry=direct['accepted'],local=indirect['accepted'],cross=close(diff),
        floor=ground['p95_m']<.05,sync=s['max_skew_ms']<=25 and s['paired']>=.8*s['scans'],
        lab=0<v[0]<5.4 and 0<v[1]<6.7 and .12<v[2]<.85)
    print('fit',checks,'cross',diff,'V2',v,'margin',direct['margin'],flush=True)
    if not all(checks.values()):raise ValueError('geometry or cross-check failed')
    return dict(capture=str(round(s['first']*1000)),summary=s,ground=ground,direct=direct,via_r003=indirect,
        cross=diff,checks=checks,accepted=True,model_from_odom=(M@F).tolist(),pose=loc.tolist(),pose_v2=v.tolist(),
        body_odom=body[-1].tolist(),stamp=info['path'][-1]['stamp'],span_m=np.ptp(body[:,:2],axis=0).tolist())
def combine(a,b,meta,count):
    if a['summary']['epoch']!=b['summary']['epoch'] or a['summary']['last']>=b['summary']['first']:raise ValueError('different or overlapping windows')
    repeat=delta(pose_to(np.array([b['body_odom']]),np.array(a['model_from_odom']))[0],np.array(b['pose']))
    if not close(repeat):raise ValueError('repeat check failed')
    return dict(schema='twinbridge.fusion.1',shadow=True,control=False,accepted=True,verified=False,
        building='科研楼',storey=3,epoch=b['summary']['epoch'],glb_sha256=meta['model'],blend_sha256=meta['blend'],
        model_enu_from_v2=meta['T'],first=a,latest=b,repeat=repeat,reference_features=count,
        points='scan-'+b['capture']+'.json',multistart=True,automatic='go2-boot-v1',r003_sha256=meta['r003'])
def main(pid,root):
    import rclpy
    epoch,cal=identity(pid)
    root.mkdir(exist_ok=True,mode=0o700)
    lock=(root/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def progress(state,**kw):
        if identity(pid)[0]!=epoch:raise RuntimeError('mapping restarted')
        record=dict(epoch=epoch,state=state,at=time.time(),**kw)
        put(root/'progress.json',encode(record))
        print(record,flush=True)
    progress('loading')
    meta=json.loads((HERE/'model.json').read_text())
    if hashlib.sha256((HERE/'targets.npz').read_bytes()).hexdigest()!=meta['targets']:raise ValueError('index checksum')
    with np.load(HERE/'targets.npz') as src:room=src['room'];floor=src['floor']
    rclpy.init(args=[])
    try:
        last=None
        for attempt in range(1,6):
            step=2 if last else 1
            progress('collecting',step=step,attempt=attempt)
            try:
                info,xyz=capture(pid,epoch,cal)
                progress('matching',step=step,attempt=attempt)
                b=evaluate(info,xyz,meta,room,floor)
                prior=last;last=(b,info,xyz)
                if not prior:continue
                report=combine(prior[0],b,meta,len(floor))
                bundle=dict(report=report,scans=[dict(info=i,xyz=q.ravel().tolist()) for _,i,q in (prior,last)])
                data=gzip.compress(encode(bundle),compresslevel=2)
                if identity(pid)[0]!=epoch:raise RuntimeError('changed before publication')
                put(root/'result.gz',data)
                progress('ready',sha=hashlib.sha256(data).hexdigest(),capture=b['capture'],repeat=report['repeat'])
                return
            except (ValueError,ArithmeticError,np.linalg.LinAlgError) as e:
                progress('retry',detail=str(e)[:100],attempt=attempt)
                time.sleep(3)
        progress('unmatched')
        raise SystemExit(2)
    finally:rclpy.shutdown()
if __name__=='__main__':
    os.umask(0o077)
    main(int(sys.argv[1]),HERE/'trial' if sys.argv[2:]==['--trial'] else ROOT)
