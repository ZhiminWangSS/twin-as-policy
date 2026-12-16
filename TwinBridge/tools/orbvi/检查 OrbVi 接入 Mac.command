#!/bin/zsh
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
python3 -B -u - <<'PY'
"""USB identification only. No video capture, settings changes or device resets."""
import time,datetime,plistlib,subprocess
def read():
    data=plistlib.loads(subprocess.check_output(['/usr/sbin/ioreg','-p','IOUSB','-a','-l']))
    def walk(x):
        if isinstance(x,list):
            for y in x:yield from walk(y)
        elif isinstance(x,dict):
            if 'idVendor' in x: yield x
            yield from walk(x.get('IORegistryEntryChildren',[]))
    ports={}
    for d in walk(data):
        vid,pid=d.get('idVendor',0),d.get('idProduct',0)
        name=d.get('USB Product Name','').lower()
        what='其他 USB 设备'
        if vid==0x3652 and pid in (0x1055,0x1056):what=f'OrbVi 4V Lite（{vid:04x}:{pid:04x}）'
        elif vid==0x3652 or 'orbvi' in name:what=f'疑似 OrbVi（{vid:04x}:{pid:04x}），请核对型号'
        ports[d.get('locationID',0)]=(d.get('IORegistryEntryID'),what)
    return ports
def camera(ports):
    return {k:v for k,v in ports.items() if v[1].startswith('OrbVi')}
def msg(*args):print(datetime.datetime.now().strftime('%H:%M:%S'),*args)
msg('只读检查 USB 三分钟。不会打开摄像头。按 Ctrl+C 可随时结束。')
msg('如要对照，请先接入相机，再在同一数据口用同一根线接入另一台已知能传数据的设备。')
prev=read()
start=time.monotonic();last=start
seen=bool(camera(prev))
msg('开始时',len(prev),'个 USB 设备，', '已识别 OrbVi 4V Lite' if seen else '未识别 OrbVi 4V Lite')
try:
    while time.monotonic()-start<180:
        time.sleep(.5);dev=read()
        for k,v in prev.items():
            if dev.get(k)!=v:msg(f'端口 {k:08x} 断开',v[1])
        for k,v in dev.items():
            if prev.get(k)!=v:msg(f'端口 {k:08x} 接入',v[1])
        seen=seen or bool(camera(dev))
        if time.monotonic()-last>15:
            msg('当前已识别 OrbVi' if camera(dev) else '当前未识别 OrbVi')
            last=time.monotonic()
        prev=dev
except KeyboardInterrupt:pass
msg('已识别 OrbVi，出图需另行确认。' if camera(prev) else '曾识别 OrbVi，现已断开。' if seen else '未识别 OrbVi。仅凭这项结果无法断定相机损坏。')
PY
