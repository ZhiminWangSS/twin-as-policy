from pathlib import Path
import re,hashlib,json,shutil
d=Path('stage')
web=Path('../site/TwinBridge/web')
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
src=json.loads((d/'navigation.json').read_text())
(d/'hashes.js').write_text('export const revision='+json.dumps(src['commit'])+';\nexport const hashes='+json.dumps({f.name:sha(f) for f in sorted(d.iterdir()) if f.suffix in ['.glb','.json','.png']},indent=2)+';\n')
shutil.copyfile('harbor.js',d/'harbor.js')
for f in ('floor-grid.js','raster.js'):shutil.copyfile(web/f,d/f)
s=(web/'campus-routing.js').read_text()
s=s.replace("const options = [['cab 3', 'cab 1', 'mat']];","const options = [['hall3', 'car1', 'landing1']];").replace("['stair top', 'stair foot', 'lobby']","['bridge', 'foot', 'lobby_pause']")
s=s.replace('for (const portal of [bottom, exit])','for (const portal of [exit, "west_door", "ramp_low", "plaza_base", "plaza_axis"])')
s=s.replace('const up = a.z > 4.5, goalUp = b.z > 4.5;',"""// Two supported planning rasters. A mezzanine or stair point is never a 3F target.
    const up=Math.abs(a.z-floorGrid.floor)<.1, goalUp=Math.abs(b.z-floorGrid.floor)<.1;
    if((!up&&a.z>.95)||(!goalUp&&b.z>.95))return [];""")
(d/'campus-routing.js').write_text(s)
s=(web/'floor-map.js').read_text()
s=s[:s.index('const labels=')]+"""const labels=[
 ['机器人实验室',11.6,29.6,0],['三层走廊',15.5,12.7,0],['3F 梯厅',17.8,0,0],
 ['工位区',5.6,18.5,0],['办公室',2.7,25,19],['实验室入口',14.2,22.3,27],
 ['302A',17.9,5,26],['中庭连廊',12.9,-8,0],['螺旋楼梯',7,-14.45,15],
 ['窗边',15.5,32.7,20]
];
"""+s[s.index('function floorImage'):]
s=s.replace('5.28,8.53,18.3,20.3','9.0,23.7,21,22').replace('4,8.5,15.4,19.8','8.6,23.35,18.8,19.8').replace('10,-2.8,40,62','11,11.5,27,63')
s=s.replace('352.96 m','705.92 m').replace('353 m','706 m').replace('formats.suite=formats.all;', 'formats.suite=[-4,47,268,242];')
(d/'floor-map.js').write_text(s)
