"""Bounded SSH export of the current odometry epoch. No ROS commands."""
import os,sys,time,json,hashlib,gzip,base64
from pathlib import Path
ROOT=Path('/dev/shm/twinbridge-go2')
STATUS=Path('/dev/shm/mid360s_fastlio_status.json')
CAL=Path('/home/unitree/geonav_go2/fast_lio_calib.json')
def identity(pid):
    d=Path('/proc')/str(int(pid))
    if (d/'comm').read_text().strip()!='fastlio_mapping':raise ValueError('FAST-LIO process changed')
    starts=(d/'stat').read_text().split()[21]
    text=CAL.read_text()
    boot=Path('/proc/sys/kernel/random/boot_id').read_text()
    return hashlib.sha256((boot+starts+text).encode()).hexdigest()[:24],json.loads(text)
def read(current):
    st=json.loads(STATUS.read_text())
    if st['state']!='running' or not -.3<time.time()-st['timestamp']<5:
        return dict(state=st['state'] if st['state']!='running' else 'waiting',detail=st['detail'])
    epoch,_=identity(st['mapping_pid'])
    rec=json.loads((ROOT/'progress.json').read_text())
    if rec['epoch']!=epoch:return dict(state='waiting',epoch=epoch)
    if rec['state']=='ready' and epoch!=current:
        data=(ROOT/'result.gz').read_bytes()
        if len(data)>4000000 or hashlib.sha256(data).hexdigest()!=rec['sha']:raise ValueError('invalid result')
        rec['payload']=base64.b64encode(data).decode('ascii')
    if identity(st['mapping_pid'])[0]!=epoch:raise ValueError('odometry changed during read')
    return rec
if __name__=='__main__':
    try:print(json.dumps(read(sys.argv[1] if len(sys.argv)>1 else '')))
    except (OSError,ValueError,IndexError,KeyError):print('{"state":"waiting"}')
