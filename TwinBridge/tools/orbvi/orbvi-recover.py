"""Run locally with python3 orbvi-recover.py. Only reset a persistently failing OrbVi on the selected Go2."""
import os
import subprocess
import sys

remote = r"""
import fcntl, json, os, time
from pathlib import Path
root = Path('/dev/shm/orbvi_live')
def fault():
    try:
        s = json.loads((root/'status.json').read_text())
        return (s['state']=='error' and s['error'] in ('USB connect: Bulk transport open failed: OPEN_FAILED','USB connect: bulk reassemble failed')
                and time.time()-(root/'status.json').stat().st_mtime < 6
                and not (root/'pano.jpg').exists())
    except (OSError,ValueError,KeyError):
        return False
def recover():
    def matches(d):
        try:
            return (d/'idVendor').read_text().strip()=='3652' and (d/'idProduct').read_text().strip()=='1055'
        except OSError:
            return False
    devices=[d for d in Path('/sys/bus/usb/devices').iterdir() if matches(d)]
    if len(devices)!=1:
        raise SystemExit('未找到唯一的 OrbVi 4V Lite 相机，未执行复位。请检查 USB 连接。')
    d=devices[0]
    def read(key):
        return (d/key).read_text().strip()
    def target():
        if (read('idVendor'),read('idProduct'),read('product')) != ('3652','1055','ORBVI 4V Lite Camera'):
            raise SystemExit('设备不匹配，已停止')
        return '/dev/bus/usb/%03d/%03d'%(int(read('busnum')),int(read('devnum')))
    path=target()
    for i in range(4):
        if not fault():
            print('未确认持续 Bulk 故障，跳过复位')
            return
        time.sleep(2)
    fd=os.open(path,os.O_RDWR)
    try:
        if target()!=path or not fault():
            print('设备或状态改变，跳过复位')
            return
        fcntl.ioctl(fd,0x5514,0)
        print('已单独复位 OrbVi，等待出图')
    finally:
        os.close(fd)
    time.sleep(6)
recover()
last=-1
good=0
for i in range(105):
    time.sleep(1)
    try:
        s=json.loads((root/'status.json').read_text())
        p=root/'pano.jpg'
        seq=s['pano_seq']
        if i%10==0:print(i,s['state'],seq,s['depth_seq'],flush=True)
        ok=(s['state']=='running' and seq>max(last,0) and 0<=time.time()-p.stat().st_mtime<1
            and p.read_bytes().endswith(b'\xff\xd9'))
        last=seq
        good=good+1 if ok else 0
        if good>=65:
            print('全景图连续刷新 65 秒，帧号',seq)
            break
    except (OSError,ValueError,KeyError):
        good=0
else:
    raise SystemExit('未确认持续出图，未执行进一步复位')
"""
if __name__ == '__main__':
    sys.exit(subprocess.run(['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
                             '-o','ConnectTimeout=6','--',os.environ['GO2_SSH'],'python3 -B -'],
                            input=remote,text=True,timeout=150).returncode)
