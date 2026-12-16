import * as THREE from 'three';
import {go2} from './model.js';
import {FloorGrid} from './floor-grid.js';
import {floorMap} from './floor-map.js';
const $=id=>document.getElementById(id);
const write=(id,s)=>{$(id).textContent=s};
const labels={waiting:'同步中',ready:'选择终点',preview:'路线已生成',simulating:'演练中',paused:'演练暂停',simulated:'模拟到达',failed:'连接断开'};
const colors={live:0x00799a,blocked:0xb47016};
function attachScene(scene,grid){
  const z=grid.floor;
  const line=new THREE.Group(),robot=go2();
  const footprints=new THREE.InstancedMesh(new THREE.BoxGeometry(.05,.016,.05),
    new THREE.MeshBasicMaterial({color:0xd63227,transparent:true,opacity:.8,toneMapped:false}),8192);
  footprints.frustumCulled=false;footprints.count=0;scene.add(footprints);
  robot.visible=false;scene.add(robot,line);
  robot.traverse(m=>{
    if(!m.isMesh)return;
    m.material=m.material.clone();
    if(m.material.color)m.material.color.lerp(new THREE.Color(0x7643fd),.75);
    if(m.material.emissive)m.material.emissive.setHex(0x28104c);
  });
  const ring=new THREE.Mesh(new THREE.RingGeometry(.32,.38,48),new THREE.MeshBasicMaterial({color:0x7842e4,side:THREE.DoubleSide,depthTest:false,transparent:true,toneMapped:false}));
  ring.rotation.x=-Math.PI/2;ring.position.y=.04;ring.renderOrder=91;robot.add(ring);
  let key=null;
  const xyz=p=>new THREE.Vector3(p.x,z+.065,-p.y);
  let stamp='';
  return ({plan,sim,cells=[]})=>{
    const id=plan?plan.id+'|'+plan.blocked.join(','):null;
    const nextStamp=cells.join(',');
    if(stamp!==nextStamp){
      stamp=nextStamp;footprints.count=Math.min(cells.length,8192);
      const t=new THREE.Matrix4();
      for(let i=0;i<footprints.count;i++){
        const p=grid.point(cells[i]);
        footprints.setMatrixAt(i,t.makeTranslation(p.x,z+.023,-p.y));
      }
      footprints.instanceMatrix.needsUpdate=true;
    }
    if(id!==key){
      key=id;
      for(const o of [...line.children]){o.geometry.dispose();o.material.dispose();line.remove(o)}
      if(plan){
        const color=plan.modelOnly?colors.blocked:colors.live;
        const material=()=>new THREE.MeshBasicMaterial({color,transparent:true,opacity:.91,toneMapped:false,depthTest:true,depthWrite:false});
        const route=new THREE.CurvePath();
        for(let i=1;i<plan.path.length;i++)route.add(new THREE.LineCurve3(xyz(plan.path[i-1]),xyz(plan.path[i])));
        const tube=new THREE.Mesh(new THREE.TubeGeometry(route,Math.max(2,Math.ceil(plan.length*25)),.029,7,false),material());
        tube.renderOrder=80;line.add(tube);
        for(const j of plan.blocked){
          if(!plan.points[j+1])continue;
          const section=new THREE.LineCurve3(xyz(plan.points[j]),xyz(plan.points[j+1]));
          const part=new THREE.Mesh(new THREE.TubeGeometry(section,2,.037,7,false),material());
          part.material.color.setHex(0xd43930);part.renderOrder=82;line.add(part);
        }
        const markers=new THREE.InstancedMesh(new THREE.SphereGeometry(.047,10,8),material(),plan.points.length);
        plan.points.forEach((p,i)=>markers.setMatrixAt(i,new THREE.Matrix4().makeTranslation(...xyz(p).toArray())));
        markers.renderOrder=81;line.add(markers);
        const end=new THREE.Mesh(new THREE.TorusGeometry(.17,.037,10,40),material());
        end.position.copy(xyz(plan.goal));end.rotation.x=-Math.PI/2;end.renderOrder=83;line.add(end);
      }
    }
    robot.visible=!!sim;
    if(!sim)return;
    robot.position.set(sim.x,z,-sim.y);robot.rotation.y=sim.yaw;
    const f=sim.travelled*.5/.17*Math.PI*2;
    const feet=[];
    for(let k=0;k<4;k++){
      const t=f+([0,3].includes(k)?0:Math.PI),walk=sim.stage==='forward';
      feet.push((k<2?.185:-.19)+(walk?.055*Math.cos(t):0),k%2?.13:-.13,-.315+(walk?.04*Math.max(Math.sin(t),0):0));
    }
    robot.pose(feet);
  };
}
export async function initFloor({scene,match,spec,getPose,setView,download}){
  document.body.classList.add('floorPilot','shadowPilot');
  document.title='TwinBridge · 科研楼三层导航';
  const panel=document.createElement('div');panel.id='pilot';
  panel.innerHTML='<div class="g-bar"><b>科研楼 3F</b><div class="seg-group" id="gViews">'+
    '<button class="seg-btn active" data-map="suite">实验室与门厅</button><button class="seg-btn" data-map="all">整层</button><button class="seg-btn" data-map="center">定位</button></div>'+
    '<button class="btn" id="gFit" disabled>看路线</button></div>'+
    '<div class="g-sheet"><canvas id="pMap" aria-label="科研楼三楼平面图，拖动平移，滚轮缩放，点击地面选终点"></canvas>'+
    '<div class="g-zoom"><button id="gIn" aria-label="放大">+</button><button id="gOut" aria-label="缩小">−</button></div></div>'+
    '<div class="g-key"><span>模型可通行</span><span>雷达障碍</span><span>真机投影</span><span>模拟</span><small>5 cm 栅格</small></div>'+
    '<div class="p-message"><b id="pPhase">载入三层地图</b><span id="pWhy">校验模型和坐标系</span></div>';
  document.querySelector('.workspace .pane').append(panel);
  const dock=document.createElement('section');dock.className='dock-col';dock.id='pActions';
  dock.innerHTML='<div class="dock-label"><b>孪生导航</b><strong id="pTarget">起点跟随 Go2</strong></div>'+
    '<div class="g-info" id="gInfo">从当前机身中心规划 · 等待终点</div>'+
    '<div class="p-row"><button id="pRun" disabled>开始演练</button><button id="pStop" disabled>清除路线</button>'+
    '<select id="gSpeed" aria-label="演练倍速"><option value="1">1×</option><option value="2">2×</option><option value="4">4×</option></select></div>'+
    '<small id="pHealth">演练不会向机器狗发送指令</small>';
  document.querySelector('.dock').prepend(dock);
  write('pilotLink','返回只读');$('pilotLink').target='_self';$('pilotLink').href='http://127.0.0.1:8765/';
  const save=document.createElement('button');save.className='btn';save.id='gSave';save.disabled=true;
  save.textContent='导出航点';$('pilotLink').before(save);
  write('monitorWarning','遥控未就绪 · 仅演练');
  document.querySelector('.mode-pill').textContent='GitHub 三楼 · 仅演练';
  $('front').open=false;
  const grid=new FloorGrid(spec,spec.glb);
  const sceneDraw=attachScene(scene,grid);
  let state={},pending=false,closed=false,last=performance.now(),sock,manual='',manualTo=0;
  const send=q=>{if(sock?.readyState===1)sock.send(JSON.stringify(q))};
  function inform(s){manual=s;manualTo=performance.now()+2400;write('pWhy',s)}
  const pick=goal=>{
    if(closed||!state.sensor||pending||!getPose())return inform('正在等待实时定位与雷达');
    if(state.phase==='simulating')return inform('请先暂停演练，再重选终点');
    manualTo=0;pending=true;$('pRun').disabled=true;send({op:'pick',goal});
  };
  const map=floorMap($('pMap'),grid,pick);
  const views=Array.from($('gViews').querySelectorAll('button'));
  function focus(key){map.focus(key);for(const v of views)v.classList.toggle('active',v.dataset.map===key)}
  for(const v of views)v.onclick=()=>focus(v.dataset.map);
  $('gFit').onclick=()=>focus('route');
  $('gIn').onclick=()=>map.zoom(1.4);$('gOut').onclick=()=>map.zoom(1/1.4);
  $('gSpeed').onchange=()=>send({op:'rate',rate:Number($('gSpeed').value)});
  $('pStop').onclick=()=>{
    if(closed){location.reload();return}
    manualTo=0;send({op:'clear'});$('pRun').disabled=true;
  };
  $('pRun').onclick=()=>{
    if(closed||!state.plan||pending)return;
    manualTo=0;
    if(state.phase==='simulating')return send({op:'pause'});
    if(state.phase==='simulated')return pick(state.plan.goal);
    pending=true;$('pRun').disabled=true;
    send({op:'rehearse',id:state.plan.id,modelOnly:state.plan.modelOnly});
    if(state.phase==='preview')setView('follow');
  };
  window.addEventListener('keydown',e=>{
    if(e.key==='Escape')send({op:state.phase==='simulating'?'pause':'clear'});
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden)send({op:'pause'})});
  save.onclick=()=>{
    const plan=state.plan;if(!plan||closed)return;
    let yaw=plan.origin.yaw;
    const points=plan.points.map((b,i)=>{
      const a=plan.points[i-1]||b,dx=b.x-a.x,dy=b.y-a.y;
      const heading=i?Math.atan2(dy,dx):yaw;
      const step={x:Math.cos(yaw)*dx+Math.sin(yaw)*dy,y:-Math.sin(yaw)*dx+Math.cos(yaw)*dy,
        yaw:Math.atan2(Math.sin(heading-yaw),Math.cos(heading-yaw))};
      yaw=heading;return {...b,z:grid.floor,yaw,relativeToPrevious:step};
    });
    download('TwinBridge-3F-'+Date.now()+'.json',JSON.stringify({
      schema:'twinbridge.shadow.route.1',simulationOnly:true,frame:'model_ENU',units:'m,rad',model:spec.glb,commit:spec.commit,localizationReference:match.glb_sha256,projected:true,
      odomEpoch:match.epoch,stamp:plan.stamp,origin:plan.originKind,revision:plan.revision,modelOnly:plan.modelOnly,
      projectedFrom:plan.projectedFrom,originGap_m:plan.gap,blockedSegments:plan.blocked,length:plan.length,points
    },null,2),'application/json');
  };
  function render(s){
    state=s;const {plan,sim,phase}=s,model=!!plan?.modelOnly;
    const playing=phase==='simulating';
    panel.classList.toggle('g-blocked',model||!!s.reason||!!s.startConflict);
    $('pRun').disabled=!plan||!s.sensor||pending;
    $('pRun').textContent=playing?'暂停演练':phase==='simulated'?'重新规划':model?'仅演练模型':phase==='paused'?'继续演练':'开始演练';
    $('pStop').disabled=!plan&&!s.reason;save.disabled=!plan;$('gFit').disabled=!plan;
    write('pPhase',labels[phase]||'同步中');
    let reason=s.reason||(s.sensor?'点选左图或三维地面。拖动平移，滚轮缩放。':'等待数据');
    if(!plan&&s.sensor&&s.startConflict&&!s.reason)reason='真机投影与模型净空冲突，选点后仅可预览模型路线。';
    if(plan&&s.sensor){
      reason=model?'实测近场受阻，虚线仅为模型路径，红段有冲突。':'近场雷达已纳入规划，远处依赖模型。';
      if(plan.projectedFrom)reason='起点净空不足，模拟起点距投影 '+Math.round(plan.gap*100)+' cm。红段为雷达冲突。';
      if(phase==='paused')reason=s.reason||'可以继续演练或点选新终点。';
      if(phase==='simulated')reason=model?'模型演练完成，现场与模型的偏差待核对。':'演练完成，真机位置以橙色标记为准。';
    }
    write('pWhy',performance.now()<manualTo?manual:reason);
    write('pTarget',plan?plan.length.toFixed(2)+' m · '+(plan.points.length-1)+' 段':s.startConflict?'投影净空不足':'起点跟随 Go2');
    write('gInfo',sim?(sim.stage==='complete'?'已到模拟终点':(sim.stage==='turn'?'模拟转向':'模拟前进')+' · 航点 '+sim.leg+'/'+(plan.points.length-1)+' · 余 '+sim.remaining.toFixed(2)+' m'):
      plan?(model?'仅模型':'雷达融合')+' · 预计 '+(s.duration/s.rate).toFixed(1)+' 秒 · 第 '+plan.revision+' 次规划':'点击可通行地面，自动计算绕障路线');
    write('pHealth',(s.sensor?'实时定位投影 + 雷达':'等待同步')+' · 孪生演练不控制真机');
    map.paint(s);sceneDraw(s);
  }
  function fail(why){
    if(closed)return;closed=true;pending=false;
    render({phase:'failed',reason:why});$('pStop').disabled=false;$('pStop').textContent='重新连接';
    sock?.close();
  }
  sock=new WebSocket('ws://127.0.0.1:8766/shadow');
  sock.onmessage=e=>{
    if(closed)return;
    const data=JSON.parse(e.data),p=getPose();
    if(!data.floorPlan||data.shadow!==true||data.inspect!==true)return fail('导航服务版本不符，请重新连接。');
    if(data.phase==='failed')return fail(data.reason);
    if(data.scene!==spec.glb)return fail('导航服务与显示的三楼版本不一致，请刷新。');
    last=performance.now();pending=false;
    send({op:'ack',visible:!document.hidden,epoch:p?.odom_epoch,stamp:p?.stamp,capture:p?.capture});
    render(data);
  };
  sock.onclose=()=>fail('连接已断开或其他标签页正在使用导航，请重新连接。');
  window.addEventListener('pagehide',()=>sock.close());
  setInterval(()=>{if(!closed&&performance.now()-last>4000)fail('导航数据已断流，请重新连接。')},500);
  return {
    pose:()=>state.sim?{...state.sim,z:grid.floor}:null,
    route:()=>state.plan?.path.map(p=>({...p,z:grid.floor}))||[],
    routeId:()=>state.plan?.id||'',
    click:hit=>{
      if(!hit||Math.abs(hit.point.y-grid.floor)>.07||Math.abs(hit.face.normal.y)<.93)return inform('请点击三楼地板，或直接在左侧平面图选点');
      pick({x:hit.point.x,y:-hit.point.z});
    }
  };
}
