import * as THREE from 'three';
const $=id=>document.getElementById(id);
const rad=Math.PI/180;
const messages={waiting:'正在预检',ready:'等待选点',preview:'待你启动',running:'正在执行',stopping:'正在停车',done:'机载到位',stopped:'已停止',failed:'无法继续',simulating:'演练中',simulated:'演练完成'};
const moving=s=>s==='running'||s==='stopping';
function draw(canvas,data){
  const ctx=canvas.getContext('2d'),W=canvas.clientWidth,H=canvas.clientHeight,R=Math.min(W*.94,H-84);
  if(R<=0)return;
  const dpr=Math.min(window.devicePixelRatio||1,2);
  if(canvas.width!==Math.round(W*dpr)||canvas.height!==Math.round(H*dpr)){
    canvas.width=Math.round(W*dpr);canvas.height=Math.round(H*dpr);
  }
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,W,H);
  // Keep the scale fixed as fresh scans change the green region under the pointer.
  const radius=data.maxStepM||2.5;
  const x=W/2,y=H-44,scale=R/radius;
  ctx.translate(x,y);
  ctx.font='12px -apple-system, sans-serif';
  function label(s,x,y,color='#41616a',align='center'){
    ctx.fillStyle=color;ctx.textAlign=align;ctx.fillText(s,x,y);
  }
  const point=(a,d)=>[-Math.sin(a*rad)*scale*d,-Math.cos(a*rad)*scale*d];
  const arc=(r,a=-20,b=20)=>ctx.arc(0,0,r*scale,-Math.PI/2+a*rad,-Math.PI/2+b*rad);
  ctx.beginPath();arc(radius);ctx.lineTo(0,0);ctx.closePath();ctx.fillStyle='#e7eff0';ctx.fill();
  ctx.beginPath();arc(radius);ctx.arc(0,0,.10*scale,-Math.PI/2+20*rad,-Math.PI/2-20*rad,true);ctx.closePath();
  ctx.fillStyle='#e2dad1';ctx.fill();
  const arcs=data.arcs||[];
  for(let i=0;i<arcs.length-1;i++){
    const d=Math.min(arcs[i],arcs[i+1])/100;
    if(d<=.1)continue;
    const a=18-i*2;
    ctx.beginPath();arc(d,a,a+2.08);ctx.arc(0,0,.10*scale,-Math.PI/2+(a+2.08)*rad,-Math.PI/2+a*rad,true);
    ctx.closePath();ctx.fillStyle='#45ceb0';ctx.fill();
  }
  ctx.lineWidth=1;ctx.strokeStyle='#72949696';
  for(let i=1;i<=5;i++){
    const d=i*radius/5;
    ctx.beginPath();arc(d,-26,26);ctx.stroke();
    const [lx,ly]=point(-26,d);
    label(d.toFixed(1)+' m',lx+8,ly+4,'#405f6a','left');
  }
  for(const a of [-20,0,20]){
    ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(...point(a,radius));ctx.stroke();
    const [lx,ly]=point(a,radius);
    label(a>0?'左 20°':a<0?'右 20°':'正前方',lx,ly-12);
  }
  const plan=data.plan;
  if(plan){
    const [px,py]=point(plan.angle,plan.d);
    ctx.strokeStyle='#006887';ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(px,py);ctx.stroke();
    ctx.beginPath();ctx.arc(px,py,8,0,Math.PI*2);ctx.fillStyle='#006887';ctx.fill();ctx.strokeStyle='#fff';ctx.stroke();
    label((plan.d*100).toFixed(1)+' cm',px-16,py+4,'#034d66','right');
  }
  ctx.beginPath();ctx.moveTo(0,-15);ctx.lineTo(12,11);ctx.lineTo(0,7);ctx.lineTo(-12,11);ctx.closePath();
  ctx.fillStyle='#ed612e';ctx.fill();
  if(plan&&data.sim){
    const sim=data.sim;
    ctx.save();
    ctx.translate(...point(plan.angle,plan.d*sim.fraction));ctx.rotate(-sim.angle*rad);
    ctx.beginPath();ctx.moveTo(0,-14);ctx.lineTo(11,10);ctx.lineTo(0,6);ctx.lineTo(-11,10);ctx.closePath();
    ctx.fillStyle='#6237c7';ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=2;ctx.stroke();ctx.restore();
  }
  label(moving(data.phase)?'出发位置':'当前机身中心',0,31,'#254550');
  return {x,y,scale};
}
export function initPilot({getPose,scene,live,shadow=false}){
  const panel=document.createElement('div');
  panel.id='pilot';
  panel.innerHTML='<div class="p-top"><div><b>选择终点</b><span>图上方为狗头朝向 · 10 cm 起</span></div><button class="btn" id="pReset">清除</button></div>'+
   '<canvas id="pMap" aria-label="局部终点图，点击绿色区域选择前方目标，距离单位为米"></canvas>'+
   '<div class="p-guide"><span>可选范围</span><span>受限或未核验</span><b id="pRange">等待预检</b></div>'+
   '<div class="p-message" role="status"><b id="pPhase">等待预检</b><span id="pWhy">检查定位、前视和机载遥控</span></div>';
  document.querySelector('.workspace .pane').append(panel);
  const controls=document.createElement('section');
  controls.className='dock-col';controls.id='pActions';
  controls.innerHTML='<div class="dock-label"><b>单次真机导航</b><strong id="pTarget">等待终点</strong></div>'+
    '<label id="pSafety"><input id="pConfirm" type="checkbox" autocomplete="off" disabled>现场已确认路径清空，手持遥控器可接管</label>'+
    '<div class="p-row"><button id="pStart" type="button" disabled>开始导航</button><button id="pStop" type="button">停止 · Esc</button></div>'+
    '<small id="pHealth">请保持本页在前台，软件停车有延迟。</small>';
  document.querySelector('.dock').prepend(controls);
  const canvas=$('pMap'),check=$('pConfirm'),go=$('pStart'),stopBtn=$('pStop');
  document.querySelector('.mode-pill').textContent='真机导航 · 预检';
  $('pilotLink').href='http://127.0.0.1:8765/';$('pilotLink').textContent='返回只读';
  $('pilotLink').target='_self';$('front').open=true;
  document.title='TwinBridge · Go2 真机短程导航';
  const switcher=document.createElement('a');
  switcher.className='btn';switcher.id='pSwitch';
  switcher.href=shadow?'/?mode=operator':'/?mode=shadow';
  switcher.textContent=shadow?'真机预检':'仅演练';
  $('pilotLink').before(switcher);
  let run;
  if(shadow){
    document.body.classList.add('shadowPilot');
    document.title='TwinBridge · 实时导航演练';
    document.querySelector('.mode-pill').textContent='导航演练 · 无运动控制';
    controls.querySelector('.dock-label b').textContent='实时导航演练';
    $('pSafety').hidden=true;go.hidden=true;go.disabled=true;
    run=document.createElement('button');run.type='button';run.id='pRun';
    run.textContent='开始演练';run.disabled=true;
    stopBtn.before(run);stopBtn.textContent='清除 · Esc';
    const note=document.createElement('div');note.id='pShadowNote';
    note.textContent='紫色为模拟位置，橙色为真机。演练不下发指令。';
    $('pSafety').after(note);
    $('monitorWarning').textContent='遥控未就绪 · 可演练';
    $('pHealth').textContent='正在连接实时定位和雷达…';
    $('pWhy').textContent='等待三楼定位和点云';
  }
  let sock,data={},pending=false,closed=false,layout,shown='',selected=null,seen=0,waiting=false,allow=false;
  let line,ghost;
  if(scene){
    line=new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(),new THREE.Vector3()]),
      new THREE.LineBasicMaterial({color:0x008cc7,depthTest:false,transparent:true,toneMapped:false}));
    const dot=new THREE.Mesh(new THREE.SphereGeometry(.028,16,10),new THREE.MeshBasicMaterial({color:0x00c7db,depthTest:false,transparent:true,toneMapped:false}));
    line.add(dot);line.renderOrder=110;dot.renderOrder=111;line.visible=false;scene.add(line);
    if(shadow){
      ghost=new THREE.Mesh(new THREE.SphereGeometry(.023,16,10),new THREE.MeshBasicMaterial({color:0x6237c7,depthTest:false,transparent:true,toneMapped:false}));
      ghost.renderOrder=112;line.add(ghost);ghost.visible=false;
    }
  }
  function send(payload){if(sock?.readyState===1)sock.send(JSON.stringify(payload))}
  let frontTime=-Infinity;
  $('frontImage').addEventListener('load',()=>{frontTime=performance.now()});
  function healthy(){
    const p=getPose(),img=$('frontImage');
    return !!(live()&&p?.source==='live'&&p.anchor_type==='fusion'&&p.camera==='fresh'&&!img.hidden&&performance.now()-frontTime<2100&&
      document.visibilityState==='visible'&&window.top===window.self);
  }
  function render(){
    const {phase,plan,inspect}=data;
    const id=phase==='preview'&&plan?plan.id:null;
    if(id!==shown){check.checked=false;shown=id}
    const fresh=performance.now()-seen<500&&healthy()&&sock?.readyState===1;
    allow=!!(!shadow&&id&&fresh&&inspect===false&&!pending&&!waiting&&data.ttl>0);
    check.disabled=!allow;go.disabled=!allow||!check.checked;
    $('pReset').disabled=!!(moving(phase)||pending||!plan);
    $('pStop').classList.toggle('active',moving(phase)||pending);
    const available=data.arcs?.length?Math.max(...data.arcs):0;
    $('pRange').textContent=available>10?'最远约 '+available+' cm':plan?'已选 '+(plan.d*100).toFixed(1)+' cm':'暂无可选范围';
    $('pPhase').textContent=shadow&&phase==='preview'?'路线预览':messages[phase]||'连接中';
    const normal=inspect&&phase==='preview'?'仅作预检，已禁用运动。':phase==='preview'?'核对路径，确认后按开始 · '+data.ttl+' 秒内有效':phase==='ready'?(available>10?'点击绿色区域，起点自动取当前机身中心。':'当前没有可选终点，请检查前方净空。'):phase==='running'?'保持观察，随时可以停车。':'检查定位、前视和机载遥控';
    let explanation=(data.reason||normal).replace('client heartbeat lost','机载控制器未及时收到有效心跳，任务已中止');
    if(shadow){
      run.disabled=!(fresh&&id&&data.shadow&&data.inspect&&data.ttl>4&&!waiting);
      switcher.hidden=phase==='simulating';
      if(!data.reason){
        if(phase==='waiting')explanation='等待实时定位和雷达';
        if(phase==='preview')explanation='仅在孪生场景内模拟 · 路线剩余 '+data.ttl+' 秒';
        if(phase==='simulating')explanation=(data.sim.stage==='turn'?'模拟转向':'模拟前进')+' · 还剩 '+(100*data.sim.remaining).toFixed(1)+' cm';
        if(phase==='simulated')explanation='模拟到达选定终点。真机未接收指令，可重新选点。';
      }
    }else if(phase==='waiting'&&data.remote==='FAULT'){
      explanation='遥控保护已锁定。请检查遥控器和连接，勿启动。';
    }else if(phase==='waiting'&&getPose()?.remote_state==='FAULT'){
      explanation='工作台的独立遥控监测仍处于故障锁定，需复核遥控链路。';
    }
    $('pWhy').textContent=(plan?.source==='TAP'?'TAP 建议 · 需现场确认 · ':'')+explanation;
    $('pTarget').textContent=plan?(plan.d*100).toFixed(1)+' cm · '+(plan.angle<-.1?'右':plan.angle>.1?'左':'')+Math.abs(plan.angle).toFixed(1)+'°':'等待终点';
    if(moving(phase)&&Number.isFinite(data.remaining))$('pTarget').textContent='余 '+(100*data.remaining).toFixed(1)+' cm';
    $('pHealth').textContent='遥控 '+(data.remote||'—')+' · '+(data.standing?'站立':'待确认')+' · 雷达'+(data.sensor?'在线':'等待')+' · 上限 0.10 m/s';
    document.querySelector('.mode-pill').textContent=shadow?'导航演练 · 无运动控制':inspect?'禁用运动 · 预检':'真机导航 · '+(messages[phase]||'连接中');
    if(shadow)$('pHealth').textContent='真实定位 · 雷达'+(data.sensor?'在线':'等待')+' · 模拟速度 0.10 m/s';
    else switcher.hidden=!!(pending||moving(phase));
    if(line){
      line.visible=!!plan;
      if(plan){
        const pos=line.geometry.attributes.position;
        [plan.origin,plan.goal].forEach((p,i)=>pos.setXYZ(i,p.x,9.48,-p.y));
        pos.needsUpdate=true;line.geometry.computeBoundingSphere();
        line.children[0].position.set(plan.goal.x,9.48,-plan.goal.y);
        if(ghost){
          ghost.visible=!!data.sim;
          if(ghost.visible){
            const a=plan.origin,b=plan.goal,f=data.sim.fraction;
            ghost.position.set(a.x+(b.x-a.x)*f,9.48,-a.y-(b.y-a.y)*f);
          }
        }
      }
    }
    layout=draw(canvas,data);
  }
  function stop(){
    if(!sock)return;
    send({op:'stop'});pending=false;check.checked=false;go.disabled=true;allow=false;
    if(!moving(data.phase))data.plan=null;
    $('pWhy').textContent=shadow?'已清除模拟路线':'已请求停止，等待回执';
  }
  function lose(text){
    if(closed)return;
    const inMotion=moving(data.phase)||pending;
    closed=true;pending=false;check.checked=false;
    data={phase:'failed',reason:inMotion?'控制连接断开，请立即现场接管并核实停车':text};
    render();sock?.close();$('pReset').disabled=false;$('pReset').textContent='重新预检';
  }
  $('pReset').onclick=()=>{
    if(closed){location.reload();return}
    selected=null;check.checked=false;send({op:'clear'});go.disabled=true;
  };
  canvas.addEventListener('click',ev=>{
    if(!ev.isTrusted||!layout||!['ready','preview','simulated'].includes(data.phase)||!healthy()||waiting||pending||!data.pose)return;
    const r=canvas.getBoundingClientRect(),x=(layout.y-(ev.clientY-r.top))/layout.scale,y=(layout.x-(ev.clientX-r.left))/layout.scale;
    const angle=Math.atan2(y,x)/rad;
    const k=Math.max(0,Math.min(19,Math.floor((angle+20)/2)));
    const limit=Math.min(data.arcs[k],data.arcs[k+1])*.01;
    if(!Number.isFinite(limit)||Math.abs(angle)>20||Math.hypot(x,y)<.10||Math.hypot(x,y)>limit){
      check.checked=false;go.disabled=true;selected=null;send({op:'clear'});return;
    }
    const p=data.pose,c=Math.cos(p.yaw),s=Math.sin(p.yaw);
    selected={x:p.x+x*c-y*s,y:p.y+x*s+y*c};
    waiting=true;check.checked=false;go.disabled=true;send({op:'pick',goal:selected});
  });
  check.onchange=render;
  if(run)run.onclick=ev=>{
    if(!ev.isTrusted||!shadow||run.disabled||data.phase!=='preview'||!shown||!healthy()||performance.now()-seen>=450)return;
    run.disabled=true;send({op:'rehearse',id:shown});
  };
  go.onclick=e=>{
    if(shadow||!e.isTrusted||!allow||!check.checked||!healthy()||!shown||data.phase!=='preview'||pending||performance.now()-seen>=450||!document.hasFocus())return;
    pending=true;go.disabled=true;check.checked=false;
    send({op:'start',id:shown,supervised:true});
  };
  stopBtn.onclick=stop;
  window.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();stop()}},true);
  window.addEventListener('pagehide',()=>{stop();sock?.close()});
  const hide=()=>{if(document.hidden||moving(data.phase)||pending){stop();send({op:'clear'})}check.checked=false;go.disabled=true};
  document.addEventListener('visibilitychange',hide);window.addEventListener('blur',hide);
  $('pilotLink').onclick=()=>stop();
  new ResizeObserver(()=>{layout=draw(canvas,data)}).observe(canvas);
  if(window.top!==window.self||!window.isSecureContext)return lose('请在本机独立窗口打开');
  sock=new WebSocket(shadow?'ws://127.0.0.1:8766/shadow':'ws://127.0.0.1:8766/pilot');
  sock.onmessage=e=>{
    if(closed)return;
    const next=JSON.parse(e.data),p=getPose();
    if(shadow!==(next.shadow===true)||(shadow&&next.inspect!==true))return lose('导航模式不匹配，连接已关闭');
    if(next.phase!=='preview')pending=false;
    if(!next.plan||!selected||next.plan.goal.x===selected.x&&next.plan.goal.y===selected.y)waiting=false;
    data=next;seen=performance.now();
    send({op:'ack',pulse:data.pulse,visible:!document.hidden,front:healthy(),stamp:p?.stamp,epoch:p?.odom_epoch,capture:p?.capture});
    render();
  };
  sock.onclose=()=>{
    if(['done','stopped','failed'].includes(data.phase)){
      closed=true;go.disabled=true;check.disabled=true;$('pReset').disabled=false;$('pReset').textContent='重新预检';return;
    }
    lose('导航服务未启动或被其他页面占用，请关闭重复标签并启动「真机导航」。');
  };
  setInterval(()=>{
    if(closed||!seen)return;
    if(performance.now()-seen>550||!healthy()){
      go.disabled=true;check.checked=false;allow=false;
      if(pending||moving(data.phase))stop();
    }
    if(performance.now()-seen>1800)lose('预检超时，请重新连接。');
  },100);
}
