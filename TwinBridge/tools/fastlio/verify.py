"""Validate the shipped A/B configuration and the compact diagnostic files offline."""
from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parent
orig=(root/'mid360s_go2.original.yaml').read_bytes()
live=(root/'mid360s_go2.yaml').read_bytes()
assert hashlib.sha256(orig).hexdigest()=='69993ca8a83468ef0489d9f73c8d2cec084acd5891d801b43e734c5aaeed604b'
assert hashlib.sha256(live).hexdigest()=='9e776d660333360f9be241010695f8d72433698c2c270956371acff11a16b79f'
assert live==orig.replace(b'\n            path_en: true\n', b'\n            path_en: false\n').replace(b'\n            map_en: true\n', b'\n            map_en: false\n')
def read(name):
    return [json.loads(line) for line in (root/'evidence'/name).read_text().splitlines() if line.strip()]
if not (root/'evidence').is_dir():
    print('Config hashes and two-flag diff verified. No local capture evidence supplied.')
    raise SystemExit(0)
queue=read('queue-test.jsonl')
assert queue[0]['depth5_missed_vs_128']==0==queue[-1]['depth5_missed_vs_128']
assert queue[-2]['depth5_missed_vs_128']>0
print('Configuration checksums, two-flag diff and queue experiment OK.')
print('window    pid      Hz    lat_p95(ms)  lat_max(ms)  xy_max(mm)  rss_p50(MiB)  rss_max(MiB)   alloc_bursts')
windows={}
for name in ['before-04m','after-04m','before-06m','after-06m','after-initial']:
    rec=read(name+'.jsonl')
    od=next(x for x in rec if x.get('stream')=='odom')
    kin=next(x for x in rec if 'xy_mm' in x)
    mem=next(x for x in rec if 'alloc_bursts' in x)
    assert 9.7<od['hz']<10.3 and od['backsteps']==0
    print(name,rec[0]['pid'],od['hz'],*od['age_ms'][2:],kin['xy_mm'][-1],kin['rss_mib'][1],kin['rss_mib'][-1],mem['alloc_bursts'],sep='   ')
    windows[name]=(od['start'],kin['rss_mib'][1])
for phase in ('before','after'):
    t0,r0=windows[phase+'-04m']
    t1,r1=windows[phase+'-06m']
    print(phase,'median RSS difference (MiB)',round(r1-r0,2),'over',round(t1-t0,1),'s')
twin=read('twinbridge.json')[0]
assert twin['shadow'] and twin['matched']>0 and twin['images']>0
print('TwinBridge read-only, live picture and keyframe match OK.')
