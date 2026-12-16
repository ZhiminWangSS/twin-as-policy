"""Bounded, read-only FAST-LIO world scans. Executed from stdin on the Go2."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2

seconds = int(sys.argv[1])
if not 3 <= seconds <= 180:
    raise ValueError('3 to 180 seconds required')
cal_path = Path('/home/unitree/geonav_go2/fast_lio_calib.json')
boot = Path('/proc/sys/kernel/random/boot_id').read_text()

def identity():
    starts = []
    for path in Path('/proc').glob('[0-9]*'):
        try:
            if (path/'comm').read_text().strip() == 'fastlio_mapping':
                starts.append((path/'stat').read_text().split()[21])
        except (OSError, IndexError):
            continue
    if len(starts) != 1:
        raise RuntimeError('Expected a single FAST-LIO process')
    text = cal_path.read_text()
    return hashlib.sha256((boot+starts[0]+text).encode()).hexdigest()[:24], json.loads(text)

epoch, calibration = identity()
level = np.asarray(calibration['R_level'], dtype=float)
if level.shape != (3, 3) or not np.allclose(level@level.T, np.eye(3), atol=1e-4) or np.linalg.det(level) < .999:
    raise ValueError('Invalid leveling')
last = 0

def receive(msg):
    global last
    t = msg.header.stamp
    stamp = t.sec + t.nanosec * 1e-9
    if msg.header.frame_id.lstrip('/') != 'camera_init' or not -.10 < time.time()-stamp < .65:
        return
    if stamp <= last:
        raise RuntimeError('Scan time regressed')
    last = stamp
    fields = {f.name: f.offset for f in msg.fields if f.datatype == 7 and f.count == 1}
    if not all(k in fields and fields[k]+4 <= msg.point_step for k in 'xyz'):
        raise ValueError('Expected XYZ float32 fields')
    def column(key):
        return np.ndarray((msg.height, msg.width), dtype='>f4' if msg.is_bigendian else '<f4',
                          buffer=msg.data, offset=fields[key], strides=(msg.row_step, msg.point_step)).ravel()
    xyz = np.column_stack([column(k) for k in 'xyz'])
    xyz = xyz[np.isfinite(xyz).all(axis=1)]
    xyz = xyz[::max(1, (len(xyz)+2999)//3000)] @ level.T
    if len(xyz):
        print(json.dumps([stamp, np.rint(1000*xyz).astype(int).ravel().tolist()], separators=(',', ':')), flush=True)

# Sensor-data QoS, no publishers, no history map and no files on the robot.
rclpy.init(args=[])
node = rclpy.create_node('twin_shadow_scan_%d' % os.getpid(), start_parameter_services=False, enable_rosout=False)
try:
    sub = node.create_subscription(PointCloud2, '/cloud_registered', receive, qos_profile_sensor_data)
    print(json.dumps(dict(epoch=epoch, floor=calibration.get('z_floor'))), flush=True)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=.2)
    if identity()[0] != epoch:
        raise RuntimeError('FAST-LIO changed during capture')
finally:
    node.destroy_node()
    rclpy.shutdown()
