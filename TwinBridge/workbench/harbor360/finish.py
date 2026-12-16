from pathlib import Path
p=Path('unified.html')
s=p.read_text().replace('125, 118, -142','-113, 174, -206').replace('-6, 4, -52','-2, 6, -45')
s=s.replace('const active = !fpv && (cameraMode', 'const active = !fpv && !room && (cameraMode')
s=s.replace("let harborModel;", "let harborModel;\n    import {go2} from './TwinBridge/web/model.js';")
s=s.replace('"three/addons/":', '"three/addons/geometries/": "./TwinBridge/web/vendor/jsm/geometries/",\n        "three/addons/":')
s=s.replace("threeGo2Real = buildGo2Mesh(0xC2410C, 0x1E293B, false);","""threeGo2Real=go2();
      const halo=new THREE.Mesh(new THREE.RingGeometry(.43,.465,48),new THREE.MeshBasicMaterial({color:0xf0642e,side:THREE.DoubleSide}));
      halo.rotation.x=-Math.PI/2;halo.position.y=.046;threeGo2Real.add(halo);""")
s=s.replace('threeGo2Twin.position.set(twinPose.x, twinPose.z, -twinPose.y);',"""threeGo2Twin.visible=Math.hypot(twinPose.x-realPose.x,twinPose.y-realPose.y)>.10;
        threeGo2Twin.scale.setScalar(.41);
        threeGo2Twin.position.set(twinPose.x, twinPose.z, -twinPose.y);""")
s=s.replace('for (const marker of threeNodeMeshes) marker.visible = showMarker(marker, 1.2);',"for(const marker of threeNodeMeshes) marker.visible = !room && !['suite','follow'].includes(cameraMode) && showMarker(marker,1.2);")
s=s.replace('raycaster.intersectObjects(threeNodeMeshes).find(visibleHit)','raycaster.intersectObjects(threeNodeMeshes).find(h=>h.object.visible&&visibleHit(h))')
s=s.replace('Go2 真机','Go2 位姿').replace('Blender 5.3.1 高精 PBR 实景孪生 · 左键旋转 / 右键平移 / 滚轮缩放 · <strong>单击任意路面直接选点规划</strong>', '信息港 360° · 左键旋转 / 右键平移 / 滚轮缩放 · <strong>点击地面选点</strong>')
s=s.replace('>工位</option>','>工位</option><option value="lab_entry">实验室入口</option>').replace("['indoor_lab','indoor_corridor'", "['lab_entry','indoor_lab','indoor_corridor'")
s=s.replace('new THREE.Mesh(new THREE.RingGeometry(.43', 'new THREE.Mesh(new THREE.RingGeometry(.43')
s=s.replace("setAmapLayer('floor'); setCameraMode('suite')","setAmapLayer('floor'); setCameraMode('suite'); if(!activePathPoints.length&&!wsConnected) TwinTeleop.setFloor(3)")
s=s.replace('      const a = pickMode === \'start\' ? point : startPoint;',"""      if(!goalPoint && pickMode==='goal' && (!startPoint||!wsConnected)){
        startPoint={...realPose,label:'仿真当前位置'};
      }
      const a = pickMode === 'start' ? point : startPoint;""")
s=s.replace("if(!goalPoint && pickMode==='goal' && (!startPoint||!wsConnected))","if(!goalPoint && pickMode==='goal' && !wsConnected && !startPoint?.picked)")
s=s.replace('startPoint=a;setPickMode', 'startPoint={...a,picked:true};setPickMode')
s=s.replace("if(roomStart) setCameraMode", "if(roomStart) setCameraMode")
s=s.replace("if (room) {\n        const [x,y,z] = room.eye", "if (room) {\n        const [x,y,z] = room.eye")
s=s.replace("if (mode === 'top')", "if (mode === 'top')")
s=s.replace('hint(roomStart?', 'hint(roomStart?')
p.write_text(s)
# Let both panels switch floors together when no user-selected points exist.
s=s.replace("setAmapLayer('floor'); setCameraMode('suite'); if(!activePathPoints.length&&!wsConnected) TwinTeleop.setFloor(3)", "harborLayer('floor')")
s=s.replace('onclick="setAmapLayer(\'ortho\')"','onclick="harborLayer(\'ortho\')"')
s=s.replace("    window.setAmapLayer = async layer => {","""    window.harborLayer = layer => {
      const indoor=layer==='floor';
      if(!activePathPoints.length&&!wsConnected&&!drive.manual&&!startPoint?.picked) {
        const spawn=indoor?prior(manifest):{...waypoint('walkway'),yaw:Math.PI};
        startPoint={...spawn,label:indoor?'实验室预设':'园区预设'};
        realPose={...spawn};twinPose={...spawn};
        clearTrail();updateRobotVisuals();
      }
      setAmapLayer(layer);
      mapView('suite');
      setCameraMode(indoor?'suite':'orbit');
    };
    window.setAmapLayer = async layer => {""")
s=s.replace("      const a = pickMode === 'start' ? point : startPoint;","""      if(wsConnected && pickMode==='goal')startPoint={...realPose,label:'当前位姿 · 未核验'};
      const a = pickMode === 'start' ? point : startPoint;""")
s=s.replace("      if(!goalPoint && pickMode==='goal' && !wsConnected && !startPoint?.picked)","      if(!goalPoint && pickMode==='goal' && !wsConnected && !startPoint?.picked)")
s=s.replace("        msg=roomOnly(msg,manifest);", """        msg=roomOnly(msg,manifest);
        // Relative odometry includes resting/standing body-height changes. Display feet on the floor.
        if(Math.abs(msg.z-floorGrid.floor)<.25)msg.z=floorGrid.floor;""")
s=s.replace("setCameraMode(key==='indoor'?'follow'", "setCameraMode(key==='indoor'?'suite'")
s=s.replace("if (mode === 'top') { camera.position.set(-12, 330, -52); controls.target.set(-12, 0, -53); }","if (mode === 'top') { camera.position.set(-12, 330, -52); controls.target.set(-12, 0, -53); }")
s=s.replace('const is3F = u > 5;', 'if(u>.95 && Math.abs(u-floorGrid.floor)>.1) continue;\n        const is3F = u>9;')
s=s.replace('>◎ GPT 校准</button>', '>◎ 模拟校准</button>')
s=s.replace('闭环开启','仿真闭环').replace('>▶ 开始运行<','>▶ 开始模拟<').replace('▶ 开始运行','▶ 开始模拟').replace('▶ 继续运行','▶ 继续模拟')
p.write_text(s)
