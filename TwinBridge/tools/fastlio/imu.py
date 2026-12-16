import rclpy, time, statistics, math
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu,PointCloud2
rclpy.init(args=[])
n=rclpy.create_node('twin_boot_readcheck',start_parameter_services=False,enable_rosout=False)
def stamp(m):return m.header.stamp.sec+m.header.stamp.nanosec*1e-9
def norm(v):return math.sqrt(v.x**2+v.y**2+v.z**2)
imu=[];lid=[]
a=n.create_subscription(Imu,'/livox/imu',lambda m:imu.append([time.time()-stamp(m),norm(m.angular_velocity),norm(m.linear_acceleration),stamp(m)]),qos_profile_sensor_data)
b=n.create_subscription(PointCloud2,'/livox/lidar',lambda m:lid.append([time.time()-stamp(m),m.width,stamp(m)]),qos_profile_sensor_data)
t=time.monotonic()+3
while time.monotonic()<t:rclpy.spin_once(n,timeout_sec=.2)
for data in (imu,lid):
 print(len(data),[(min(v),statistics.median(v),max(v)) for v in zip(*data)])
n.destroy_node();rclpy.shutdown()
