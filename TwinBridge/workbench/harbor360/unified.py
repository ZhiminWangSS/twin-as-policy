from pathlib import Path
import re,sys
import subprocess
s=subprocess.check_output(['git','-C',sys.argv[1],'show','8862940577ffdcf3721affafaaa0d3f04574693a:interactive.html'],text=True)
def block(a,b,new):
    global s
    start=s.index(a);end=s.index(b,start)
    s=s[:start]+new+s[end:]
def change(a,b):
    global s
    assert a in s,a
    s=s.replace(a,b)
change("import { MODEL, NAV, verifyMap } from './TwinBridge/web/official.js';","import { loadHarbor, MODEL, REVISION, sectionNode, roomOnly, prior } from './harbor_360_v1/harbor.js';\n    let harborModel;")
for name in ['floor-map.js','floor-grid.js','campus-routing.js']:change('TwinBridge/web/'+name,'harbor_360_v1/'+name)
block("      const [mResp, tResp, fResp]",'      researchFootprints =',"""      const data=await loadHarbor();
      manifest=data.manifest;
      travMeta=data.travMeta;
      harborModel=data.model;
      const spec=data.grid;
""")
block('      const raw = await fResp','      floorGrid =','')
change("b.name.startsWith('科研楼 • ')","b.name.startsWith('科研楼')")
change("(b.name.endsWith('主体') || b.name.endsWith('玻璃中庭'))","b.name.startsWith('科研楼')")
change("blender_tsinghua_harbor/","harbor_360_v1/")
block('      gltfLoader.load(', '      // Subtle 124 Waypoint',"""      gltfLoader.parseAsync(harborModel,'').then(gltf=>{
        campusGlbGroup=gltf.scene;
        registerCampusMeshes(campusGlbGroup);
        scene.add(campusGlbGroup);
        harborModel=null;
        byId('glbLoaderBadge').classList.add('hidden');
        document.documentElement.dataset.scene='harbor_360_v1';
      }).catch(err=>{
        console.error('GLB load failed',err);
        byId('glbLoaderText').textContent='场景加载失败，请刷新重试';
      }).finally(()=>draco.dispose());

""")
block("    const lobbyNode =", "    const sectionPlane =", '')
change("if (!sectionNodes.has(name)) return;", "if (!sectionNode(name)) return;")
change("if (!sign && !name.startsWith('Foliage • '))","if (!sign && !/^Park • (Shade trees|Royal palms|Planting)/.test(name))")
block('          const galleryFloor =','          const planes =',"""          const galleryFloor = name.endsWith(' • slab');
          const stair = name.startsWith('Atrium • Spiral')||name.startsWith('Atrium • Helical');
          const ceiling = name.endsWith('Suite ceiling and carpet');
          const liftLid = false;
""")
change("if (name === labNode && ['mortar', 'portal', 'timber'].includes(part)) return;","if (galleryFloor || ceiling) return;")
change("tread: stair && ['stone', 'black', 'trim'].includes(part)","tread: stair")
change("const cutY = z + 3.1;","const cutY = z + (room ? 2.7 : 1.9);")
change("new THREE.PlaneGeometry(520, 520)","new THREE.PlaneGeometry(travMeta.width, travMeta.height)")
change("threeFallbackPlane.position.set(-12, 0, -53)","threeFallbackPlane.position.set((travMeta.min_e+travMeta.max_e)/2, 0, -(travMeta.min_n+travMeta.max_n)/2)")
change("new THREE.SphereGeometry(0.42, 10, 10)","new THREE.SphereGeometry(0.22, 8, 8)")
change("sp.position.set(e, u + 0.55, -n);", """if (u > .95 && Math.abs(u-floorGrid.floor)>.1) continue;
        if (u>8 && !floorGrid.open(floorGrid.index({x:e,y:n}))) continue;
        sp.position.set(e, u + 0.27, -n);""")
change("waypoints.lobby","waypoints.lobby_pause")
change("'lab' : 'lobby'","'lab' : 'lobby_pause'")
change("'desks' : 'glass doors'","'lab_inside' : 'west_door'")
change('8.75','(floorGrid.floor-.10)')
change('z < 8.8)','z < floorGrid.floor-.10)')
change('z >= 8.8 ?', 'z >= floorGrid.floor-.10 ?')
change("p.z > 4.5 && !p.node?.startsWith('spiral ')", "Math.abs(p.z-floorGrid.floor)<.1 && floorGrid.open(floorGrid.index(p))")
change("if (z > 4.5) {", "if (Math.abs(z-floorGrid.floor)<.1) {")
change("if (realPose.z > (floorGrid.floor-.10) && floorGrid.open(floorGrid.index(realPose)))","if (realPose.z > (floorGrid.floor-.10))")
change('Math.min(a.z,b.z) > 4.5 && floorGrid.visible(a,b)', 'Math.abs(a.z-floorGrid.floor)<.1 && Math.abs(b.z-floorGrid.floor)<.1 && floorGrid.visible(a,b)')
change('const cross = (a.z > 4.5) !== (b.z > 4.5);','const cross = (a.z > 9) !== (b.z > 9);')
change("      applyPreset('planned');","""      const roomStart=['3f','lab','corridor'].includes(params.get('view')) || params.get('bridge')==='twinbridge';
      const spawn=roomStart?prior(manifest):{...waypoint('walkway'),yaw:Math.PI};
      startPoint={...spawn,label:roomStart?'实验室预设':'园区预设'};
      realPose={...spawn};twinPose={...spawn};
      updateRobotVisuals();
      if(renderer){threeStartPin.visible=false;threeGoalPin.visible=false;}""")
change("      setAmapLayer('ortho');\n      requestAnimationFrame", """      setAmapLayer(roomStart?'floor':'ortho');
      if(roomStart) setCameraMode(params.get('view')==='lab'?'indoor_lab':params.get('view')==='corridor'?'indoor_corridor':'suite');
      hint(roomStart?'三楼仿真 · 实验室参考起点，未做实地配准':'园区仿真 · 点选终点或选择预设路线');
      requestAnimationFrame""")
change('threeStartPin.visible = showMarker','threeStartPin.visible = !!activePathPoints.length && showMarker')
change('threeGoalPin.visible = showMarker','threeGoalPin.visible = !!activePathPoints.length && showMarker')
change("if (mode === 'top') { camera.position.set(-12, 310, -53); controls.target.set(-12, 0, -53); }","""if(mode==='suite'){
        const p=floorGrid.world(8.8,23);
        controls.target.set(p.x,floorGrid.floor,-p.y);
        camera.position.set(p.x+1.2, floorGrid.floor+23*Math.max(1,1.12/camera.aspect),-p.y+10);
      }
      else if (mode === 'top') { camera.position.set(-12, 330, -52); controls.target.set(-12, 0, -53); }""")
change("const z = room ? (room.eye[2] > 5 ? floorGrid.floor : waypoints.lobby_pause[2]) : realPose.z;","const z = cameraMode==='suite'?floorGrid.floor:room ? (room.eye[2] > 5 ? floorGrid.floor : waypoints.lobby_pause[2]) : realPose.z;")
change('const active = !fpv && (indoors || manualCutaway);',"const active = !fpv && (cameraMode==='suite'|| manualCutaway || (indoors && !['orbit','research'].includes(cameraMode)));")
change("['indoor_lab','indoor_corridor','lift_hall','indoor_lobby'].includes(cameraMode)", "['indoor_lab','indoor_corridor','lift_hall','indoor_lobby'].includes(cameraMode)")
change("byId('roomView').value = room ? mode : '';", "byId('roomView').value = room||mode==='suite' ? mode : '';")
change("byId('roomView').classList.toggle('active', !!room);","byId('roomView').classList.toggle('active', !!room||mode==='suite');")
change('<option value="">室内机位</option>', '<option value="">室内机位</option><option value="suite">3F 剖视</option>')
change('data-layer="floor" onclick="setAmapLayer(\'floor\')"','data-layer="floor" onclick="setAmapLayer(\'floor\'); setCameraMode(\'suite\')"')
change("const pts = planAnyPointToAnyPoint(a, b);","""if(!b) {
        startPoint=a;setPickMode('goal');
        return hint('已设置仿真起点，请点选终点');
      }
      const pts = planAnyPointToAnyPoint(a, b);""")
change("if (wsConnected) return hint('请先断开实时桥接，再播放模拟路线。');","if (wsConnected) return hint('请先断开实时桥接，再播放模拟路线。');\n      if(!activePathPoints.length)return hint('请先点选终点或选择预设路线。');")
change("if (wsConnected) return hint('实时连接期间保留定位与轨迹。');","if (wsConnected) return hint('实时连接期间保留定位与轨迹。');\n      if(!activePathPoints.length)return;")
change("window.exportRouteGeoJSON = () => {","window.exportRouteGeoJSON = () => {\n      if(!activePathPoints.length)return hint('尚未规划路线。');")
change('site: manifest.site,','site: manifest.site, scene: manifest.schema, commit: REVISION, model_sha256: MODEL,')
change("projection = new Projection(labAnchor(manifest.navigation));","projection = new Projection(prior(manifest));")
change("let { x, y, z, yaw = realPose.yaw } = msg;", """if(bridge?.name==='TwinBridge'&&msg.anchor_type==='room_prior'){
        msg=roomOnly(msg,manifest);
        if(!activePathPoints.length)startPoint={...msg,label:'里程计 · 房间预设'};
      }
      let { x, y, z, yaw = realPose.yaw } = msg;""")
change("byId('wsStatus').textContent = '已连接 ' + endpoint.host;", "byId('wsStatus').textContent = bridge?.name==='TwinBridge'?'只读 · 新图未配准':'已连接 ' + endpoint.host;")
change("if (params.get('bridge') === 'twinbridge' &&","if (params.get('bridge') === 'twinbridge' &&")
change('>3D TWIN</span>',' title="harbor_360_v1 · 8862940">港区 360°</span>')
change('>港区 360°</span>', '>信息港 360°</span>')
change('<title>', '<title>清华信息港 360° · ')
change('6.3 MB','9.4 MiB')
change('117.3 m','未规划')
change('40,169','74,046')
change('1,006','361')
change('83,434','424,029')
block('            <option value="custom" disabled>', '          </select>',"""            <option value="none" disabled selected>未规划 · 在地图点选终点或选择模拟路线</option>
            <option value="custom" disabled>自选起终点</option>
            <option value="planned">园区步道 → 北 2 门 · 1 m 规划</option>
            <option value="indoor">三楼实验室 → 梯厅 · 5 cm 规划</option>
            <option value="research_hall">科研楼西门 → 展厅 · 路网预览</option>
            <option value="indoor_outdoor">三楼实验室 → 北 2 门 · 电梯交接预览</option>
            <option value="walkthrough">全景重建路线 · 216 个观测事件</option>
""")
block("      if (key === 'planned') {","    window.togglePlay", """      const graph=(a,b)=>computeGraphShortestPath(a,b).map(waypoint);
      const route=(a,b)=>planAnyPointToAnyPoint(waypoint(a),waypoint(b));
      const presets={
        planned:()=>[route('walkway','north2'),'园区 · 1 m A*'],
        indoor:()=>[route('lab','hall3'),'3F · 5 cm A*'],
        indoor_outdoor:()=>[route('lab','north2'),'跨层预览 · 需人工交接'],
        research_hall:()=>[graph('west_door','exhibit'),'科研楼 → 展厅'],
        walkthrough:()=>[manifest.navigation.walkthrough.filter((w,i,all)=>!i||w.node!==all[i-1].node).map(w=>({...waypoint(w.node),video_s:w.video_s})),'全景观测路线 · 仅预览']
      };
      if(!presets[key])return;
      const [path,title]=presets[key]();
      if(path.length<2)return hint('当前台阶模式下无法连通，已保留原路线。');
      setActivePointPath(path,title);
      setAmapLayer(key==='indoor'?'floor':'ortho');
      mapView('route');
      setCameraMode(key==='indoor'?'follow':key==='research_hall'?'research':'orbit');
      hint(title+' · 仅用于仿真');
    };

""")
change("console.error(error);\n      hint(", "console.error(error);\n      byId('glbLoaderText').textContent=error.message;\n      hint(")
change("let startNode = 'Go2';","let startNode = 'walkway';")
change("let goalNode = 'boom bypass';","let goalNode = '';")
change('Subtle 124','Subtle 253')
Path('unified.html').write_text(s)
