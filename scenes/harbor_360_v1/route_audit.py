"""Produce a read-only, north-up comparison sheet from the frozen manifest."""
from pathlib import Path
import json,base64
root=Path(__file__).resolve().parent
m=json.loads((root/'campus_manifest.json').read_text())
u,v=m['calibration']['origin_px'];s=m['calibration']['meters_per_pixel']
p={n:(u+x/s,v-y/s,z) for n,(x,y,z) in m['waypoints_m'].items()}
def pt(n):return '%.3f,%.3f'%p[n][:2]
def line(nn,col,w):
    return f'<polyline points="{" ".join(map(pt,nn))}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
pieces=['''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1650" height="1130" viewBox="0 0 1650 1130">
<rect width="1650" height="1130" fill="#fafaf7"/>
<style>text {font-family:Arial,sans-serif;fill:#193d43;font-size:18px} .title{font-weight:bold;font-size:32px} .head{font-weight:bold;font-size:21px} .sub{font-size:16px;fill:#53636b}</style>
<text x="42" y="52" class="title">Tsinghua Information Harbor    /    Route registration</text>
<text x="42" y="85">North up    ·    Amap GCJ-02    ·    z18 pixels 410–970 east, 270–630 south    ·    0.5515 m/px</text>
<text x="42" y="128" class="head">01   Amap satellite</text><text x="840" y="128" class="head">02   Orthographic render</text>
''']
for left,name in [(42,'amap_ref/amap_satellite_z18.png'),(840,'render_ortho_amap.png')]:
    b=base64.b64encode((root/name).read_bytes()).decode()
    pieces.append(f'<svg x="{left}" y="145" width="768" height="494" viewBox="410 270 560 360" overflow="hidden"><image xlink:href="data:image/png;base64,{b}" width="1280" height="1280"/>')
    for q in m['buildings']:
        xy=' '.join('%.2f,%.2f'%tuple(r) for r in q['footprint_px'])
        pieces.append(f'<polygon points="{xy}" stroke="#116579" stroke-width="1" fill="none"/>')
    for e in m['edges']:
        a,b=e['source'],e['target']
        if max(p[a][2],p[b][2])<1:pieces.append(line([a,b],'#9ee6fa',1.8))
    nn=[q['node'] for q in m['walkthrough'] if 160<=q['t_s']<=410]
    pieces.extend([line(nn,'white',4.4),line(nn,'#bd3a1d',2.6)])
    pieces.append('<path stroke="#111" stroke-width="2.4" d="M440 608h90.66"/><text x="440" y="602" style="font-size:12px;stroke:white;stroke-width:2;paint-order:stroke">50 m</text></svg>')
pieces.append('''<text x="42" y="676" class="sub">Rust line    Recorded exterior loop, 02:40–06:50       /       Light blue    Graph including inferred links       /       Teal    Footprints at map scale</text>
<text x="42" y="731" class="head">03   Inside the research building</text>
<text x="42" y="764" class="sub">Zones and estimated path, projected to the same north-up axes. Stair turns overlap in plan.</text>''')
for panel,(a,b,title,view) in enumerate([(0,108,'3F    Lab to stair','769 384 48 112'),(108,160,'3F to 1F    Stair to plaza','769 451 45 46'),(410,471,'1F    Return to lift','769 451 45 46'),(503,530,'3F    Lift to lab','769 384 48 112')]):
    x=42+panel*398
    pieces.append(f'<rect x="{x}" y="785" width="370" height="268" fill="#e4ebe8"/><svg x="{x}" y="790" width="370" height="258" viewBox="{view}" overflow="hidden">')
    for n,z in m['zones_m'].items():
        if abs(z[0][2]-(9.42 if panel in [0,3] else .42))>.01:continue
        xy=' '.join('%.2f,%.2f'%(u+X/s,v-Y/s) for X,Y,_ in z)
        pieces.append(f'<polygon points="{xy}" stroke="#42696d" stroke-width=".25" fill="#fcfcf9"/>')
    nn=[q['node'] for q in m['walkthrough'] if a<=q['t_s']<=b]
    pieces.append(line(nn,'#bd3a1d',.83 if panel in [0,3] else .5))
    for n,c in [(nn[0],'#127758'),(nn[-1],'#a01b00')]:
        X,Y,_=p[n];pieces.append(f'<circle cx="{X}" cy="{Y}" r="1.1" stroke="white" stroke-width=".32" fill="{c}"/>')
    pieces.append(f'</svg><text x="{x}" y="1084">{title}</text><text x="{x}" y="1111" class="sub">{a}s – {min(b,529.35)}s</text>')
(root/'route_audit.svg').write_text(''.join(pieces)+'</svg>')
