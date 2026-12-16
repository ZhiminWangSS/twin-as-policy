"""Exercise ROS QoS and runtime imports without launching drivers."""
import supervisor as s
import onboard,sys,math,hashlib,json
from pathlib import Path
import numpy as np
base=Path(__file__).resolve().parent
for p in [s.DRIVER[0],s.MAPPER[0],s.MAPPER[-1],s.DRIVER[-1].split(':=')[-1]]:assert Path(p).is_file()
assert hashlib.sha256((base/'targets.npz').read_bytes()).hexdigest()==json.loads((base/'model.json').read_text())['targets']
s.rclpy.init(args=[])
m=s.Monitor()
until=s.time.monotonic()+3
while s.time.monotonic()<until:s.rclpy.spin_once(m,timeout_sec=.2)
for startup in (True,False):
    problem,metrics,broken=m.status(startup)
    print(problem,metrics)
    if problem or broken:raise SystemExit('Sensors unavailable or Go2 moving')
m.destroy_node();s.rclpy.shutdown()
