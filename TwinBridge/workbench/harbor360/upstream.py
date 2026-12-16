"""Bring in the official scene switcher, 8 cameras, lift, and graph routes.
Preserve the 5cm raster for the 360 scene and keep V2 controls on their own origin.
"""
from pathlib import Path
import os,sys,subprocess
repo=Path(sys.argv[1])
commit='13d8c9db4598119587e2e276dae7b7f7e51ad3e1'
head=subprocess.check_output(['git','-C',repo,'show',commit+':interactive.html'],text=True)
def take(a,b):
    i=head.index(a)
    return head[i:head.index(b,i)]
p=Path('unified.html');s=p.read_text()
selector=take('        <select class="ctrl-select" id="sceneSelect"', '        <span class="mode-pill" id="amapModeBadge"')
selector=selector.replace('🌐 360° 全景高精版 (540K)','信息港 360° · 新版').replace('📐 5cm 联调版 (TwinBridge)','原版 · 5 cm 联调')
switch=take('    window.switchScene =','    let manifest =').replace("u.searchParams.set('scene', val);","""u.searchParams.set('scene', val);
      u.pathname=val==='legacy'?'/legacy.html':'/interactive.html';""")
legacy=head.replace(take('    window.switchScene =','    let manifest ='),switch)
legacy=legacy.replace(take('        <select class="ctrl-select" id="sceneSelect"', '        <span class="mode-pill" id="amapModeBadge"'),selector)
legacy=legacy.replace("const sceneKey = bootParams.get('scene') || (bootParams.get('bridge') === 'twinbridge' ? 'legacy' : 'harbor_360_v1');","const sceneKey='legacy';")
Path('legacy.html').write_text(legacy)
s=s.replace('        <span class="mode-pill" id="amapModeBadge"',selector+'        <span class="mode-pill" id="amapModeBadge"')
s=s.replace('    let manifest =',switch+take('    const ROOM_CAMERAS_360 =','    window.switchScene =')+"""    let liftCarNode=null,liftRestY=0;
    let manifest =""")
s=s.replace('      manifest=data.manifest;',"""      manifest=data.manifest;
      Object.assign(manifest.cameras, ROOM_CAMERAS_360);
      byId('sceneSelect').value='harbor_360_v1';""")
s=s.replace("    boot().catch(error => {","""    if(new URLSearchParams(location.search).get('scene')==='legacy'){
      location.replace('/legacy.html'+location.search);
    }else boot().catch(error => {""")
s=s.replace("const name = node.userData.name;", """const name = node.userData.name || node.name || '';
        if(name==='LiftCar'){liftCarNode=node;liftRestY=node.position.y;}""")
s=s.replace("      const room = roomCamera();\n      const { x, y, yaw } = realPose;", """      const room = roomCamera();
      const { x, y, yaw } = realPose;
      // Animated cabin only. There is no lift command on the live bridge.
      if (liftCarNode && waypoints.car1) {
        const [lx,ly,rest]=waypoints.car1;
        const nearLift=Math.hypot(x-lx,y-ly)<2.2;
        liftCarNode.position.y=liftRestY+(!wsConnected&&nearLift?Math.min(9,Math.max(0,realPose.z-rest)):0);
      }""")
assert 'liftCarNode.position.y=liftRestY' in s
start=s.index('                <option value="">室内机位')
end=s.index('              </select>',start)
cams=take('        <option value="">室内/地标机位', '      `;')
s=s[:start]+cams.replace('室内/地标机位</option>', '室内/地标</option><option value="suite">3F 剖视</option>')+s[end:]
s=s.replace("['lab_entry','indoor_lab','indoor_corridor','lift_hall','indoor_lobby'].includes(cameraMode)",'Object.hasOwn(ROOM_CAMERAS_360,cameraMode)')
s=s.replace("    function roomFov(room) {","    function roomFov(room) {\n      if(room.vfov)return room.vfov;")
s=s.replace("const roomStart=['3f','lab','corridor'].includes(params.get('view'))", "const sceneView=params.get('view');\n      const roomStart=sceneView==='3f'||ROOM_CAMERAS_360[sceneView]?.zFloor===9.42")
s=s.replace("if(roomStart) setCameraMode(params.get('view')==='lab'?'indoor_lab':params.get('view')==='corridor'?'indoor_corridor':'suite');","if(Object.hasOwn(ROOM_CAMERAS_360,sceneView)) setCameraMode(sceneView);else if(roomStart)setCameraMode('suite');")
s=s.replace("const z = cameraMode==='suite'?floorGrid.floor:room ? (room.eye[2] > 5 ? floorGrid.floor : waypoints.lobby_pause[2]) : realPose.z;","const z = cameraMode==='suite'?floorGrid.floor:room?room.zFloor:realPose.z;")
s=s.replace("const active = !fpv && !room && (cameraMode==='suite'|| manualCutaway || (indoors && !['orbit','research'].includes(cameraMode)));","const active = !fpv && (manualCutaway || (!room && (cameraMode==='suite' || (indoors && !['orbit','research'].includes(cameraMode)))));")
s=s.replace('camera.position.set(4, 10, -24); controls.target.set(36, 6, -46);','camera.position.set(4, 14, -26); controls.target.set(42, 8, -42);')
s=s.replace('camera.position.set(-12, 330, -52); controls.target.set(-12, 0, -53);','const [ox,oy]=manifest.frame.ortho.center_m;camera.position.set(ox,480,-oy);controls.target.set(ox,0,-oy);')
s=s.replace('      const savedKey =',"""      const wsUrl=params.get('ws')?.trim();
      if(wsUrl)byId('wsUrlInput').value=wsUrl;
      const savedKey =""")
s=s.replace('            <option value="walkthrough">全景重建路线 · 216 个观测事件</option>',"""            <option value="loop">360° 重建闭环 · 旋转楼梯和电梯预览</option>
            <option value="rd">实验室 → 研发楼广场 · 跨层预览</option>
            <option value="garden">科研楼西门 → 自强不息步道</option>
            <option value="lobby">实验室 → 302A 走廊 → 共享大厅 · 跨层预览</option>
            <option value="walkthrough">全景观测路线 · 216 个事件</option>""")
s=s.replace('        walkthrough:()=>[manifest',"""        loop:()=>[manifest.navigation.planned_path.map(waypoint),'360° 重建闭环 · 含楼梯和电梯'],
        rd:()=>[graph('lab','rd_plaza'),'研发楼广场 · 需人工交接'],
        garden:()=>[graph('west_door','stone_9'),'自强不息步道 · 路网预览'],
        lobby:()=>[graph('lab','reception'),'室内全览 · 需人工交接'],
        walkthrough:()=>[manifest""")
s=s.replace("setAmapLayer(key==='indoor'?'floor':'ortho');","setAmapLayer(key==='indoor'?'floor':'ortho');")
s=s.replace("setCameraMode(key==='indoor'?'suite':", "setCameraMode(key==='lobby'?'follow':key==='indoor'?'suite':")
s=s.replace("site: manifest.site, scene: manifest.schema, commit: REVISION,", "site: manifest.site, scene: manifest.schema, commit: REVISION, console_commit:'13d8c9d',")
s=s.replace('harbor_360_v1/','scenes/harbor_360_v1/')
s=s.replace('  </style>',"""    @media(max-width:1150px){#amapModeBadge{display:none}.brand-group{gap:6px}}
    @media(max-width:840px){#sceneSelect{max-width:130px!important}}
  </style>""")
p.write_text(s)
