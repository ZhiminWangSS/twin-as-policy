"""Read-only ROS 2 timing audit for the on-board Mid-360S. Emits numbers only."""
import sys,time,os,threading,json,math,glob,struct
from pathlib import Path
import numpy as np
import rclpy
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
from sensor_msgs.msg import Imu, PointCloud2
from nav_msgs.msg import Odometry
def find_pid():
    ids=[]
    for p in Path('/proc').glob('[0-9]*/comm'):
        try:
            if p.read_text().strip()=='fastlio_mapping':
                ids.append(p.parent)
        except OSError:pass
    if len(ids)!=1:raise RuntimeError('expected one live mapping process')
    return ids[0]
def stamp(m):return m.header.stamp.sec+m.header.stamp.nanosec/1e9
def pct(a,mult=1):
    return [round(float(x)*mult,3) for x in np.percentile(a,[0,50,95,100])] if len(a) else []
def run(duration):
    p=find_pid()
    L=np.array(json.load(open('/home/unitree/geonav_go2/fast_lio_calib.json'))['R_level'])
    rclpy.init()
    n=rclpy.create_node('fastlio_passive_audit_'+str(os.getpid()),enable_rosout=False)
    imu=[];lid=[];odom=[];internal=[];mem=[];detail={}
    def poll():
        while not done.wait(.01):
            try:
                s=(p/'stat').read_text().split()
                mem.append((time.time(),int(s[9]),int(s[23])*os.sysconf('SC_PAGE_SIZE')/1048576))
            except OSError:return
    def lidar(m):
        t=time.time(); ts=stamp(m)
        fields={f.name:f.offset for f in m.fields}
        if not detail:
            detail.update(fields=fields,point_step=m.point_step)
        if not m.width or 'timestamp' not in fields:return
        a=np.ndarray((m.width,),dtype='<f8',buffer=m.data,offset=fields['timestamp'],strides=(m.point_step,))
        relative=(a-a[0])*1e-6
        internal.append((np.min(np.diff(relative)),np.max(relative)-relative[-1],
                         int(np.sum((relative<0)|(relative>200)|~np.isfinite(relative)))))
        lid.append((ts,t,m.width,(a[-1]-a[0])*1e-9,a[0]*1e-9-ts,int(np.count_nonzero(np.diff(a)<0))))
    def oz(m):
        t=time.time();ts=stamp(m);v=m.pose.pose.position;q=m.pose.pose.orientation
        w,x,y,z=q.w,q.x,q.y,q.z
        R=L@np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],
                      [2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],
                      [2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])@L.T
        a=math.atan2(R[1,0],R[0,0])
        b=L@np.array([v.x,v.y,v.z])-.295*np.array([math.cos(a),math.sin(a),0])
        odom.append((ts,t,*b,a))
    def ix(m):
        t=time.time();a=m.linear_acceleration
        imu.append((stamp(m),t,math.sqrt(a.x*a.x+a.y*a.y+a.z*a.z)))
    for name,msg,cb,depth in [('/livox/imu',Imu,ix,500),('/livox/lidar',PointCloud2,lidar,25),('/Odometry',Odometry,oz,25)]:
        qos=QoSProfile(depth=depth,reliability=ReliabilityPolicy.BEST_EFFORT,durability=DurabilityPolicy.VOLATILE)
        n.create_subscription(msg,name,cb,qos)
    start=time.monotonic()
    while time.monotonic()-start<2.2:rclpy.spin_once(n,timeout_sec=.1)
    for key in ['/Laser_map','/path','/cloud_registered','/cloud_registered_body','/Odometry','/livox/lidar','/livox/imu']:
        detail[key]=[n.count_publishers(key),n.count_subscribers(key)]
    imu.clear();lid.clear();odom.clear();internal.clear()
    done=threading.Event()
    th=threading.Thread(target=poll,daemon=True);th.start()
    start=time.monotonic()
    try:
        while time.monotonic()-start<duration:rclpy.spin_once(n,timeout_sec=.08)
    finally:
        done.set();th.join();n.destroy_node();rclpy.shutdown()
    print(json.dumps(dict(graph_pub_sub=detail,pid=p.name)))
    if min(len(imu),len(lid),len(odom),len(mem))<5:raise RuntimeError('not enough samples: '+str(list(map(len,[imu,lid,odom,mem]))))
    i,l,o,r=map(np.asarray,[imu,lid,odom,mem])
    for name,a in [('imu',i),('lidar',l),('odom',o)]:
        delta=np.diff(a[:,0])
        print(json.dumps(dict(stream=name,n=len(a),hz=round((len(a)-1)/np.sum(delta),3),
          start=a[0,0],span_ms=pct(delta,1000),age_ms=pct(a[:,1]-a[:,0],1000),
          arrival_gap_ms=pct(np.diff(a[:,1]),1000),backsteps=int(np.sum(delta<=0)))))
    print(json.dumps(dict(acc_norm=pct(i[:,2]),points=pct(l[:,2]),scan_ms=pct(l[:,3],1000),
         first_pt_minus_header_ms=pct(l[:,4],1000),point_time_backsteps=int(l[:,5].sum()),
         imu_gt10ms=int(np.sum(np.diff(i[:,0])>.0101)),lidar_end_age_ms=pct(l[:,1]-l[:,0]-l[:,3],1000))))
    inside=np.array(internal)
    print(json.dumps(dict(min_step_ms=pct(inside[:,0]),end_shortfall_ms=pct(inside[:,1]),bad_offsets=int(inside[:,2].sum()))))
    xy=o[:,2:4];dist=np.linalg.norm(xy-np.median(xy,axis=0),axis=1)
    print(json.dumps(dict(xy_mm=pct(dist,1000),z_span_mm=round(np.ptp(o[:,4])*1000,2),
        yaw_span_deg=round(np.ptp(np.unwrap(o[:,5]))*180/math.pi,4),rss_mib=pct(r[:,2]),
        minor_faults_s=round((r[-1,1]-r[0,1])/(r[-1,0]-r[0,0])))))
    # Large temporary allocations cause bursts of Linux minor page faults.
    times=r[1:,0][np.diff(r[:,1])>500]
    peaks=times[np.r_[True,np.diff(times)>.30]] if len(times) else []
    age=o[:,1]-o[:,0]
    near=np.zeros(len(age),dtype=bool)
    for t in peaks:near|=(o[:,1]>t-.01)&(o[:,1]<t+.17)
    print(json.dumps(dict(alloc_bursts=len(peaks),burst_period_ms=pct(np.diff(peaks),1000),
        age_near_burst_ms=pct(age[near],1000),age_else_ms=pct(age[~near],1000),
        rss_begin_end_mib=[round(r[k,2],2) for k in (0,-1)])))
if __name__=='__main__':
    run(float(sys.argv[1]) if len(sys.argv)>1 else 30)
