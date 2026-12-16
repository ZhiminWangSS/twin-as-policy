from pathlib import Path
import re
web=Path('../TwinBridge/web')
def sub(a,b):
    global s
    assert a in s,a
    s=s.replace(a,b)
def block(a,b,n):
    global s
    i=s.index(a);j=s.index(b,i)
    s=s[:i]+n+s[j:]
s=(web/'section.js').read_text()
sub("from './vendor/three.js'","from 'three'")
sub("let cutawayActive = false,labHeight = 11.945;", "let cutawayActive = false,labHeight = 11.15;")
sub("b.name.startsWith('科研楼 • ')","b.name.startsWith('科研楼')")
block("  const lobbyNode =", "  const sectionPlane =", '')
sub('labHeight=10.78','labHeight=11.15')
sub("!sectionNodes.has(name)", "!sectionNode(name)")
block('        const galleryFloor =', '        const planes =',"""        const galleryFloor=name.endsWith(' • slab');
        const stair=name.startsWith('Atrium • Spiral')||name.startsWith('Atrium • Helical');
        const ceiling=name.endsWith('Suite ceiling and carpet');
        const liftLid=false,foreground=false;
""")
sub("if (name === labNode && ['mortar', 'portal', 'timber'].includes(part)) return;","if (galleryFloor||ceiling) return;")
sub("tread: stair && ['stone', 'black', 'trim'].includes(part)","tread: stair")
sub("!name.startsWith('Foliage • ')","!/^Park • (Shade trees|Royal palms|Planting)/.test(name)")
sub('labHeight : z + 3.1','labHeight : z + 1.9')
Path('stage/section.js').write_text("import {sectionNode} from './harbor.js';\n"+s)
s=(web/'campus.js').read_text()
block('import {CAMPUS,','import {drawOfficialFloor}',"""import {loadHarbor,prior,roomOnly,REVISION} from './harbor_360_v1/harbor.js';
""")
for f in ['section','floor-map','campus-routing','floor-grid']:sub("from './"+f+".js'", "from './harbor_360_v1/"+f+".js'")
block('    const operator=', '    function planCloud',"""    const operator=false,asset='harbor_360_v1/scene_web.glb';
    let floorSpec, floorGrid;
""")
block("      const [mResp, tResp] =", "      if (!operator) floorGrid", """      const data=await loadHarbor();
      manifest=data.manifest;travMeta=data.travMeta;campusBytes=data.model;floorSpec=data.grid;
      waypoints=manifest.navigation.waypoints_m;
""")
sub("blender_tsinghua_harbor/","harbor_360_v1/")
sub("host.dataset.loaded='true';","host.dataset.loaded='true';document.documentElement.dataset.scene='harbor_360_v1';")
sub("Math.abs(pt.y - 8.82)","Math.abs(pt.y-floorGrid.floor)")
block("        setActivePointPath(['lab'", "      } else if (key === 'indoor_outdoor')", """        setActivePointPath(planAnyPointToAnyPoint(waypoint('lab'),waypoint('hall3')),'3F · 5 cm A*');
      } else if(key==='planned'){
        setActivePointPath(planAnyPointToAnyPoint(waypoint('walkway'),waypoint('north2')),'园区 · 1 m A*');
""")
sub("'gate view'", "'north2'")
sub("'glass doors','oval hall view'", "'west_door','exhibit'")
sub("'3F → 1F'","'跨层预览 · 需人工交接'")
sub("'含台阶'","'路网预览'")
sub("const prev=allowStairs; allowStairs=true;", "const prev=allowStairs;")
sub("const [x,y]=floorFrame(waypoints).enu(...(operator?[89.05,18.85]:[88.65,22.15]));","const {x,y}=roomCenter();")
sub("const [x,y]=floorFrame(waypoints).enu(...(operator?[89.55,19.05]:[89,22.65]));","const {x,y}=floorGrid.world(8.8,23.4);")
sub("controls.target.set(x,9.50,-y);","controls.target.set(x,floorGrid.floor,-y);")
block("      const [u,v]=floorFrame(waypoints).local","      locatePin=L.circleMarker","""      if(!floorGrid.open(floorGrid.index({x,y})))return hint('请选择新版三楼的浅绿色区域。');
      locateStage={x,y,z:floorGrid.floor};
""")
sub("frame:'campus_ENU_m',shadow:true","frame:'campus_ENU_m',scene:manifest.schema,model:floorSpec.glb,simulationOnly:true,shadow:true")
sub("settings=await (await fetch('/api/status')).json();","""settings=await (await fetch('/api/status')).json();
  settings.anchor=prior(manifest);settings.replay_anchor=settings.anchor;
  // Registration records and automatic boot fixes on the operator backend belong to V2.
  settings.hasRegistration=false;
  if(!initialView)initialView='labv2';
  $('match').hidden=true;""")
sub("  trackBoot(pilot);","  // The legacy registration supervisor targets the operator model only.")
sub("  if(!replay&&!custom&&!useFit){","  if(!replay&&!custom&&!useFit&&!settings.anchor){")
sub("  if(custom){\n    url.search", "  if(custom||replay){\n    url.search")
sub("    lastFrame=performance.now();\n    if(!first){", """    if(p.anchor_type==='room_prior'){
      try{p=roomOnly(p,manifest)}catch{return endSession('无法核验里程计参考点',true)}
    }
    lastFrame=performance.now();
    if(!first){""")
sub("tb.manual","tb.harbor_360_v1.manual")
sub("按房间定位，工位和绝对朝向待标定", "信息港 360° · 仅相对里程计，位置和航向未标定")
sub("!fusion&&source==='live'&&!liveOverride?location.reload():ws?", "ws?")
sub("requested==='match'||(settings.offline&&fusion&&requested!=='replay')?'match':settings.offline", "settings.offline")
sub("if(!pilot&&!settings.hasRegistration)$('pilotLink').hidden=true;", "$('pilotLink').textContent='旧版预检 ↗';")
sub("  $('useFusion').hidden=!fusion||replay||!custom;", "  $('useFusion').hidden=replay||!custom;")
sub("if (cameraMode==='labv2'&&pt.y>8.7&&pt.y<12)","if (cameraMode==='labv2'&&Math.abs(pt.y-floorGrid.floor)<.1)")
Path('shadow.js').write_text(s)
s=Path('previous/web-interactive.html').read_text()
# Same HTML is proxied by the separate operator application. Dispatch only at the Shadow origin.
sub('<script type="module" src="./campus.js"></script>',"""<script type="module">
if (location.port==='8765'){
  document.title='TwinBridge · 清华信息港 360° · Shadow';
  const txt=(id,label)=>{document.getElementById(id).textContent=label;};
  document.querySelector('.title').textContent='清华信息港 360°';
  txt('live','实时里程计');txt('useFusion','恢复房间预设');
  document.querySelector('[data-site="suite door"]').dataset.site='suite_door';
  const names={planned:'园区步道 → 北 2 门',lab:'3F 实验室 → 梯厅',indoor_outdoor:'3F 实验室 → 北 2 门 · 电梯交接预览',walkthrough:'全景观测路线 · 仅预览'};
  for(const o of document.querySelectorAll('#preset option'))if(names[o.value])o.textContent=names[o.value];
  for(const p of document.querySelectorAll('dialog p')){
    if(p.textContent.includes('fe525df'))p.textContent='GitHub 8862940 · harbor_360_v1。园区与三楼仿真图已更新。实测点云尚未与本版几何配准，旧版预检单独保留。';
    if(p.textContent.includes('29.5 cm'))p.textContent='沿用 29.5 cm 雷达偏移。新图用实验室预设锚点显示相对里程计，也可手动标定。';
    if(p.textContent.includes('查看完整配准记录'))p.textContent='正东为 0°，向北逆时针为正。三楼地面 U 为 9.42 米。';
  }
  await import('./harbor-shadow.js');
}else{
  await import('./campus.js');
}
</script>""")
Path('shadow.html').write_text(s)
p=Path('shadow.js')
s=p.read_text().replace('原航点仅供对照，未按新家具复核。','三楼 5 cm 栅格 · 路线仅用于仿真。')
s=s.replace("if($('preset').value==='lab'){\n      showRoom();", "if($('preset').value==='lab'){\n      setView('labv2');showRoom();")
s=s.replace("const prev=allowStairs;\n        const nodes=computeGraphShortestPath('west_door','exhibit');\n        allowStairs=prev;","const nodes=computeGraphShortestPath('west_door','exhibit');")
s=s.replace("  if(!realPose&&source==='live'&&!liveOverride&&fusion)","  if(!realPose&&source==='live'&&!liveOverride&&fusion)")
p.write_text(s)
p=Path('shadow.html')
s=p.read_text().replace("  txt('live','实时里程计');","""  for(const el of document.querySelectorAll('small'))if(el.textContent.includes('原航点'))el.textContent='仿真路径仅供对照，不下发真机。';
  txt('live','实时里程计');""")
p.write_text(s)
