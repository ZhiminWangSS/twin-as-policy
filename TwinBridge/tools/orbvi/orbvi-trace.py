"""Read-only OrbVi hotplug/stream diagnosis. Run on the Mac with python3 orbvi-trace.py.
Stops automatically after 180 seconds by default. Optional --seconds 1200 for intermittent faults.
Reads no image pixels. No restarts, writes on the Go2, USB resets, or motion commands.
"""
import argparse
import os
import subprocess
import sys

REMOTE = r'''
import datetime, time, json, sys, re
from pathlib import Path

root=Path('/dev/shm/orbvi_live')
log=Path('/home/unitree/logs/orbvi_sdk_hub.log')
t0=time.monotonic()
def stamp():
    return datetime.datetime.now().strftime('%H:%M:%S.%f')[:-3]
def say(*s): print(stamp(),*s,flush=True)
def read(p):
    try:return p.read_text().strip()
    except OSError:return ''
def age(p):
    try:return round(time.time()-p.stat().st_mtime,2)
    except OSError:return None
def find():
    found=[]
    for d in Path('/sys/bus/usb/devices').iterdir():
        if read(d/'idVendor')!='3652':continue
        found.append((d.name,read(d/'idProduct'),read(d/'devnum'),read(d/'speed'),read(d/'power/runtime_status')))
    return found
def uvc():
    return sorted(v.name for v in Path('/sys/class/video4linux').glob('video*')
                  if 'ORBVI' in read(v/'name').upper())
def logtail():
    try:
        with log.open('rb') as f:
            f.seek(max(0,log.stat().st_size-4096))
            lines=f.read(4096).decode('utf-8','replace').splitlines()
        return [s[:235] for s in lines if re.search('stalled|timeout|error|failed|errno=|unplug|warning|disconnect',s,re.I)][-5:]
    except OSError:return []
last=None
old_lines=[]
heartbeat=-100
detected=False
ok_since=None
was_ok=False
last_seq=None
advancing_at=0
best=0
say('只读监测开始，USB 状态与旧缓存分开记录。')
while time.monotonic()-t0 < int(sys.argv[1]):
    now=time.monotonic()
    usb=find()
    nodes=uvc()
    try:s=json.loads(read(root/'status.json'))
    except ValueError:s={}
    st=s.get('state','unknown')
    mtime=age(root/'status.json')
    frames=[s.get(k+'_seq',0) for k in ['raw','rect','pano','depth']]
    ages=[age(root/(k+'.jpg')) for k in ['raw','rectified','pano','depth']]
    if frames!=last_seq:
        if last_seq and all(v>p for v,p in zip(frames,last_seq)):
            advancing_at=now
            last_seq=frames
        elif not last_seq or any(v<p for v,p in zip(frames,last_seq)):
            advancing_at=0
            last_seq=frames
    if not usb:mode='USB_ABSENT'
    elif not nodes:mode='NO_UVC'
    elif mtime is None or not 0<=mtime<2:mode='STALE_STATUS'
    elif st!='running':mode='SDK_'+st.upper()
    elif not all(x is not None and 0<=x<2 for x in ages) or now-advancing_at>2:mode='WAIT_OR_STALL'
    else:mode='FOUR_STREAMS_OK'
    if mode=='FOUR_STREAMS_OK':
        if ok_since is None:ok_since=now
        was_ok=True
        best=max(best,now-ok_since)
    else:ok_since=None
    current=usb,nodes,mode
    if current!=last or now-heartbeat >= (10 if usb else 30):
        say(mode,usb,nodes,'帧号[原图,矫正,全景,深度]',frames,'帧龄秒',ages,'状态文件龄秒',mtime)
        last=current;heartbeat=now
    if usb:detected=True
    lines=logtail()
    for line in lines:
        if line not in old_lines:
            say('SDK 日志，文件龄秒',age(log),line)
    old_lines=lines
    time.sleep(.25 if usb else .5)
say('结束。检测到相机',detected,'四路最长连续更新秒数',round(best,1),'最终状态',last[2])
'''
if __name__=='__main__':
    ap=argparse.ArgumentParser(description='只读监测 Go2 上 OrbVi 的 USB 连接、四路帧号和 SDK 故障。')
    ap.add_argument('--seconds',type=int,default=180)
    args=ap.parse_args()
    if not 5<=args.seconds<=3600:ap.error('时长范围为 5–3600 秒')
    cmd=['ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=6',
         '-o','ServerAliveInterval=5','-o','ServerAliveCountMax=2','--',os.environ['GO2_SSH'],
         'python3 -B - '+str(args.seconds)]
    try: sys.exit(subprocess.run(cmd,input=REMOTE,text=True,timeout=args.seconds+18).returncode)
    except KeyboardInterrupt:sys.exit(130)
