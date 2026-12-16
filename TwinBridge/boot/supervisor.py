#!/usr/bin/env python3
"""Go2 Mid-360S + FAST-LIO supervisor. Launched by go2-mid360s-fastlio.service."""
import os,sys,signal,threading,time,json,subprocess,traceback
from pathlib import Path
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from nav_msgs.msg import Odometry
from sensor_msgs.msg import PointCloud2, Imu
BASE=Path('/home/unitree/twinbridge_boot/v1')
sys.path.insert(0,str(BASE))
from guard import Health,Clock
HOST_IP=os.environ['GO2_HOST_IP']
LIDAR_IP=os.environ['GO2_LIDAR_IP']
LIVOX='/home/unitree/ws_livox_mid360s/ros2_ws/install/livox_ros_driver2'
LIO='/home/unitree/fast_lio_ws/install/fast_lio'
DRIVER=[LIVOX+'/lib/livox_ros_driver2/livox_ros_driver2_node','--ros-args',
    '-p','xfer_format:=0','-p','multi_topic:=0','-p','data_src:=0','-p','publish_freq:=10.0',
    '-p','output_data_type:=0','-p','frame_id:=livox_frame','-p','user_config_path:='+LIVOX+'/share/livox_ros_driver2/config/MID360s_config.json']
MAPPER=[LIO+'/lib/fast_lio/fastlio_mapping','--ros-args','--params-file',LIO+'/share/fast_lio/config/mid360s_go2.yaml']
STATUS=Path('/dev/shm/mid360s_fastlio_status.json')
LOGS=Path('/home/unitree/logs')
SYNC=Path('/run/systemd/timesync/synchronized')
stop=threading.Event()
def log(msg):print('[mid360s-supervisor]',msg,flush=True)
def hardware():
    try:
        ip=subprocess.check_output(['ip','-4','-o','addr','show','dev','eth0'],timeout=2)
        return HOST_IP.encode() in ip and subprocess.call(['ping','-c','1','-W','1',LIDAR_IP],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)==0
    except (OSError,subprocess.SubprocessError):return False
def start(cmd,name,worker=False):
    path=LOGS/name
    if path.exists():path.replace(LOGS/(name+'.previous'))
    opts={}
    if worker:
        opts['env']=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    with path.open('wb') as f:
        return subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,**opts)
def close(p):
    if p is None or p.poll() is not None:return
    try:
        p.terminate()
        try:p.wait(timeout=1.7)
        except subprocess.TimeoutExpired:p.kill();p.wait(timeout=.5)
    except (OSError,subprocess.TimeoutExpired):pass

class Monitor(Node):
    def __init__(self):
        super().__init__('mid360s_fastlio_health_monitor')
        self.lock=threading.Lock()
        self.h=Health()
        for kind,topic,typ in [('lidar','/livox/lidar',PointCloud2),('imu','/livox/imu',Imu),('odom','/Odometry',Odometry)]:
            self.create_subscription(typ,topic,lambda m,k=kind:self.record(k,m),qos_profile_sensor_data)
    def record(self,k,m):
        with self.lock:self.h.add(k,time.monotonic(),time.time(),m)
    def reset(self):
        with self.lock:self.h=Health()
    def status(self,startup):
        with self.lock:
            now=time.monotonic()
            def rate(q):
                return round((len(q)-1)/(q[-1][0]-q[0][0]),2) if len(q)>1 and now-q[-1][0]<1 and q[-1][0]>q[0][0] else 0
            problem=self.h.problem(now,startup)
            metrics={k+'_hz':rate(getattr(self.h,k)) for k in ('lidar','imu','odom')}
            if self.h.odom:metrics['odom_age_ms']=round((time.time()-self.h.odom[-1][1])*1000,1)
            return problem,metrics,(not startup and self.h.recover(now,problem))

class Supervisor:
    def __init__(self,monitor):
        self.monitor=monitor
        self.clock=Clock(time.monotonic(),time.time())
        self.driver=self.mapper=self.worker=None
        self.restarts=0
        self.last=None
        self.metrics={}
        self.last_write=0
    def status(self,state,detail):
        now=time.monotonic()
        if (state,detail)==self.last:
            if now-self.last_write<1:return
        else:
            self.last=(state,detail)
            log(state+' '+detail)
        self.last_write=now
        msg=dict(timestamp=time.time(),state=state,detail=detail,lidar_ip=LIDAR_IP,lidar_hz=0,odom_hz=0,
            restarts=self.restarts,clock_synced=self.clock.synced,guard='boot-v1',
            mapping_pid=self.mapper.pid if self.mapper and self.mapper.poll() is None else None)
        msg.update(self.metrics)
        tmp=STATUS.with_suffix('.tmp')
        tmp.write_text(json.dumps(msg));tmp.replace(STATUS)
    def step(self):
        return self.clock.sample(time.monotonic(),time.time(),SYNC.is_file())
    def run(self):
        while not stop.is_set():
            self.step()
            if not self.clock.ready(time.monotonic()):
                self.status('waiting_clock','Waiting for time sync and a stable clock')
                stop.wait(.5);continue
            if not hardware():
                self.status('waiting_hardware','Waiting for eth0 and Mid-360S')
                stop.wait(2);continue
            if self.step() or not self.clock.ready(time.monotonic()):continue
            if not self.clock.synced:log('Offline clock fallback, monitoring for delayed sync')
            started=time.monotonic()
            try:
                reason=self.cycle()
                if not stop.is_set():self.status('recovering',reason)
            finally:
                close(self.worker);close(self.mapper);close(self.driver)
                self.worker=self.mapper=self.driver=None
                self.metrics={}
            if not stop.is_set():
                self.restarts+=1
                self.failures=0 if time.monotonic()-started>120 else min(5,getattr(self,'failures',0)+1)
                stop.wait(min(30,1.5*2**max(0,self.failures-1)))
    def cycle(self):
        self.monitor.reset()
        self.status('starting_driver','Checking LiDAR and IMU timestamps')
        self.driver=start(DRIVER,'livox_driver.log')
        start_at=time.monotonic()
        while not stop.wait(.2):
            if self.step():return 'wall clock stepped during driver startup'
            if self.driver.poll() is not None:return 'Livox driver exited'
            reason,self.metrics,_=self.monitor.status(True)
            if not reason:break
            self.status('waiting_sensors',reason)
            if reason=='waiting for stationary IMU':start_at=time.monotonic()
            if time.monotonic()-start_at>18:return 'input timeout: '+reason
        if stop.is_set():return 'stopped'
        self.mapper=start(MAPPER,'fast_lio.log')
        self.status('initializing','Checking fresh poses before declaring ready')
        mapper_at=time.monotonic();good=None;next_try=0;tries=0;done=False
        while not stop.wait(.25):
            if self.step():return 'wall clock stepped; clearing both timestamp queues'
            if self.driver.poll() is not None or self.mapper.poll() is not None:return 'driver or FAST-LIO exited'
            problem,self.metrics,broken=self.monitor.status(False)
            now=time.monotonic()
            if problem:
                good=None
                self.status('initializing' if now-mapper_at<10 else 'degraded',problem)
                if broken and now-mapper_at>=10:return 'unhealthy data: '+problem
                continue
            if good is None:good=now
            if now-good<2:continue
            self.status('running','Mid-360S + FAST-LIO healthy')
            # This is a separate, low-priority subscriber. Failure must never reset good odometry.
            if done:continue
            if self.worker is not None:
                result=self.worker.poll()
                if result is None:
                    if now-self.worker_at>650:close(self.worker)
                    continue
                self.worker=None
                if result==0:
                    done=True;log('Shadow localization ready');continue
                log('Localization worker exit '+str(result))
                next_try=now+min(600,30*2**min(5,tries-1))
            if self.worker is None and now>=next_try and now-good>5:
                tries+=1;self.worker_at=now
                try:
                    self.worker=start(['/usr/bin/nice','-n','12','/usr/bin/python3','-Bu',str(BASE/'onboard.py'),str(self.mapper.pid)],'twinbridge_boot.log',True)
                    log('Shadow localization started for pid '+str(self.mapper.pid))
                except OSError as e:
                    log(str(e));next_try=now+60
        return 'stopped'

def main():
    LOGS.mkdir(exist_ok=True)
    rclpy.init(args=[])
    for sig in (signal.SIGTERM,signal.SIGINT):signal.signal(sig,lambda *_:stop.set())
    monitor=Monitor()
    def spin():
        try:rclpy.spin(monitor)
        finally:stop.set()
    thread=threading.Thread(target=spin,daemon=True);thread.start()
    supervisor=Supervisor(monitor)
    try:supervisor.run()
    finally:
        supervisor.status('stopped','Supervisor stopped')
        rclpy.shutdown();thread.join(1)
        monitor.destroy_node()
if __name__=='__main__':main()
