import os,json,time,sys
from pathlib import Path
import rclpy,numpy as np
from sensor_msgs.msg import PointCloud2
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data as qos
def ts(m):return m.header.stamp.sec+1e-9*m.header.stamp.nanosec
level=json.loads(Path('/home/unitree/geonav_go2/fast_lio_calib.json').read_text())['R_level']
rclpy.init(args=[])
n=rclpy.create_node('tb_front_diag_'+str(os.getpid()),start_parameter_services=False,enable_rosout=False)
out={'raw':[],'map':[],'odom':[],'spec':{},'level':level}
def odom(m):
 p=m.pose.pose.position;q=m.pose.pose.orientation
 out['odom'].append([ts(m),p.x,p.y,p.z,q.w,q.x,q.y,q.z])
def cloud(m,key):
 types={1:'i1',2:'u1',3:'i2',4:'u2',5:'i4',6:'u4',7:'f4',8:'f8'}
 if key not in out['spec']:
  out['spec'][key]=[m.header.frame_id,m.point_step,[(f.name,f.offset,f.datatype) for f in m.fields]]
 fields={f.name:np.ndarray((m.height,m.width),dtype=('>' if m.is_bigendian else '<')+types[f.datatype],buffer=m.data,offset=f.offset,strides=(m.row_step,m.point_step)).ravel() for f in m.fields}
 xyz=np.column_stack([fields[c] for c in 'xyz'])
 ok=(np.sum(xyz**2,axis=1)<1.45**2)&(np.sum(xyz**2,axis=1)>.04**2)
 keep=xyz[ok]
 if len(keep)>14000:raise ValueError('size')
 data=np.column_stack([np.rint(1000*keep)]+[np.rint(fields[c][ok]*f) if c in fields else np.zeros(len(keep)) for c,f in [('intensity',10),('tag',1),('line',1)]]+[np.nonzero(ok)[0]]).astype(int)
 out[key].append([ts(m),data.ravel().tolist()])
n.create_subscription(PointCloud2,'/livox/lidar',lambda m:cloud(m,'raw'),qos)
n.create_subscription(PointCloud2,'/cloud_registered',lambda m:cloud(m,'map'),qos)
n.create_subscription(Odometry,'/Odometry',odom,qos)
end=time.monotonic()+6
while time.monotonic()<end:rclpy.spin_once(n,timeout_sec=.2)
n.destroy_node();rclpy.shutdown()
print(json.dumps(out,separators=(',',':')))
