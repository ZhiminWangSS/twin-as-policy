"""Isolated ROS 2 IMU subscriber test. No publications or changes to the live estimator.
Reproduces copy/zero-fill work with synthetic memory. Each chunk <= 32 MiB,
so neither the working set nor the absolute latency equals a giant PCL packet.
"""
import os, ctypes, mmap, time, json, statistics
import rclpy
from sensor_msgs.msg import Imu
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
def simulate(total):
    # Mimic PCL 1.10's output vector resize + memcpy using fixed size blocks.
    start=time.monotonic()
    while total:
        n=min(len(source),total)
        with mmap.mmap(-1,n,flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS) as b:
            address=ctypes.addressof(ctypes.c_char.from_buffer(b))
            ctypes.memset(address,0,n)
            ctypes.memmove(address,src,n)
        total-=n
    return time.monotonic()-start
def spin(n,seconds):
    end=time.monotonic()+seconds
    while time.monotonic()<end:rclpy.spin_once(n,timeout_sec=.02)
if __name__=='__main__':
    avail=int(open('/proc/meminfo').read().split('MemAvailable:')[1].split()[0])
    if avail<1300000:raise SystemExit('not enough free memory')
    os.nice(8)
    source=bytearray(32*1024*1024)
    src=ctypes.addressof(ctypes.c_char.from_buffer(source))
    rclpy.init()
    n=rclpy.create_node('passive_imu_queue_probe_'+str(os.getpid()),enable_rosout=False)
    series={5:[],128:[]}
    def callback(d):
        def receive(msg):
            series[d].append(msg.header.stamp.sec*1000000000+msg.header.stamp.nanosec)
        return receive
    for depth in series:
        n.create_subscription(Imu,'/livox/imu',callback(depth),QoSProfile(
            depth=depth,reliability=ReliabilityPolicy.BEST_EFFORT,durability=DurabilityPolicy.VOLATILE))
    spin(n,1.6)
    if min(map(len,series.values()))<50:raise SystemExit('no live IMU')
    for minute in [0,5,20,45,90,0]:
        size=minute*60*2000*48
        for a in series.values():a.clear()
        spin(n,.22)
        trials=[]
        for rep in range(3):
            trials.append(simulate(size))
            spin(n,.70)
        lo=max(a[0] for a in series.values()); hi=min(a[-1] for a in series.values())
        shared={d:[v for v in a if lo<=v<=hi] for d,a in series.items()}
        def gap(a):return round(max(y-x for x,y in zip(a,a[1:]))/1e6,2)
        print(json.dumps(dict(equivalent_minutes=minute,copy_MB=size/1e6,
             copy_ms=[round(t*1000,2) for t in trials],
             depth5_missed_vs_128=len(set(shared[128])-set(shared[5])),
             depth5_max_gap_ms=gap(shared[5]),depth128_max_gap_ms=gap(shared[128]))),flush=True)
    n.destroy_node();rclpy.shutdown()
