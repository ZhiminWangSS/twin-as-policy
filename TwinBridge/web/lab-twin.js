import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {loadV2,v2Pose,localPose,lightV2} from './lab-v2.js';
import {go2} from './model.js';

const $=id=>document.getElementById(id), put=(id,t)=>{$(id).textContent=t};
const notify=t=>{put('info',t);$('info').hidden=!t};
const fmt=n=>n.toLocaleString('en-US'),pct=x=>(100*x).toFixed(1)+'%';
const timeLabel=t=>new Date(t*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false});
const get=async url=>{const res=await fetch(url,{cache:'no-store'});if(!res.ok)throw Error('加载失败 '+url);return res};
let twin,loading,rig,sceneMode='measured',lastBody,choice=0;
const params=new URLSearchParams(location.search);
const inV2=()=>sceneMode!=='measured'&&!comparing;
let proof,proofPoints,returnVersion,comparing=false;
let data,latest,room,solid,cloud,changes,ws,request=0,view='iso',lastSample=0;
const scene=new T.Scene(),camera=new T.PerspectiveCamera(43,1,.03,250),host=$('canvas');
const renderer=new T.WebGLRenderer({alpha:true,antialias:true});
renderer.setPixelRatio(Math.min(devicePixelRatio,1.7));host.appendChild(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement);
controls.maxPolarAngle=1.54;controls.minDistance=.7;controls.maxDistance=120;controls.enableDamping=true;
const grid=new T.GridHelper(56,56,0x617f8b,0x486577);grid.position.y=-.075;
grid.material.transparent=true;grid.material.opacity=.34;
const light=new T.DirectionalLight(0xfff6df,1.65);light.position.set(5,10,7);
const body=go2(),beacon=new T.Group();
const accent=new T.MeshBasicMaterial({color:0xff7144,side:T.DoubleSide,depthTest:false,transparent:true});
const ring=new T.Mesh(new T.RingGeometry(.44,.475,64),accent);ring.rotation.x=-Math.PI/2;ring.position.y=.045;ring.renderOrder=11;
const arrow=new T.Mesh(new T.ConeGeometry(.114,.29,10),accent);arrow.position.set(.61,.075,0);arrow.rotation.z=-Math.PI/2;arrow.renderOrder=10;
beacon.add(body,ring,arrow);beacon.visible=false;
const hemi=new T.HemisphereLight(0xf4ffff,0xb1bdd2,2.05);
scene.add(grid,beacon,light,hemi);
const measuredKey=$('key').innerHTML,measuredFrame=$('frame').textContent;
const innerView=v=>/^0[2-9]$/.test(v);
async function design(){
  if(twin)return twin;
  if(!loading)loading=loadV2().then(t=>{
    const r=t.report;
    for(const c of r.source.cameras.slice(1))$('shots').add(new Option(c.name,c.name.slice(0,2)));
    put('fitRatio',pct(r.registration.best.inlier));
    put('fitMedian',(r.registration.best.median_m*100).toFixed(2)+' cm');
    put('fitHoldout',pct(r.holdout.registration.best.inlier));
    put('fitDelta',(r.holdout.delta_xy_m*100).toFixed(1)+' cm / '+r.holdout.delta_yaw_deg.toFixed(2)+'°');
    t.root.visible=false;rig=lightV2(renderer);rig.visible=false;
    scene.add(t.root,rig);twin=t;
    return t;
  }).catch(err=>{loading=null;throw err});
  return loading;
}
function modeUI(){
  const visible=inV2();
  if(twin){
    twin.root.visible=rig.visible=visible;
    renderer.shadowMap.enabled=visible;renderer.shadowMap.needsUpdate=true;
  }
  light.visible=hemi.visible=!visible;
  $('design').hidden=$('fit').hidden=!visible;
  $('survey').hidden=visible;
  $('key').innerHTML=visible?'<i class="go"></i>Go2 机身与朝向'+(sceneMode==='overlay'?'　<i class="laser"></i>雷达点云':''):measuredKey;
  put('kind',visible?'视频复原':'实测模型');
  put('frame',visible?'V2 局部坐标，地面为零，朝向从 +X 逆时针计。尚未标定到园区 ENU。':measuredFrame);
  for(const b of document.querySelectorAll('[data-scene]')){
    b.classList.toggle('active',b.dataset.scene===(visible?sceneMode:'measured'));
    b.disabled=comparing;
  }
  if(!visible){
    camera.fov=43;camera.updateProjectionMatrix();controls.minDistance=.7;controls.maxPolarAngle=1.54;
  }
}
async function switchScene(next){
  if(!data||comparing)return;
  if(next!=='measured'&&(data.frame!=='lab_metric'||!data.shadow))return notify('当前版本缺少已知的实验室坐标系。');
  const token=++choice,was=inV2();
  if(next!=='measured'&&!twin){
    put('kind','加载 V2…');
    try{await design()}catch(e){if(token===choice){modeUI();notify(e.message)}return}
  }
  if(token!==choice||comparing)return;
  sceneMode=next;
  modeUI();display(data);pose(lastBody||data.last_body);layers();
  if(!was||!inV2())viewpoint('iso');
  const url=new URL(location.href);
  url.searchParams.delete('validate');url.searchParams.set('scene',next);
  history.replaceState(null,'',url);
}
for(const b of document.querySelectorAll('[data-scene]'))b.onclick=()=>switchScene(b.dataset.scene);
$('shots').onchange=()=>viewpoint($('shots').value||'iso');
for(const k of ['devices','enclose','roof','hall'])$(k).onclick=()=>{
  $(k).classList.toggle('active');layers();
};

function viewpoint(v){
  view=v;
  for(const btn of document.querySelectorAll('[data-view]'))btn.classList.toggle('active',v===btn.dataset.view);
  if(inV2()){
    const inside=innerView(v);
    $('shots').value=inside?v:'';
    for(const [k,state] of Object.entries({enclose:inside||v==='top'||v==='all',roof:inside,hall:v==='all'||v==='02'}))
      $(k).classList.toggle('active',state);
    twin.frame(camera,controls,v);layers();
    return;
  }
  const ctr=new T.Vector3(.25,.64,1.64);
  let offset=new T.Vector3(-6.4,9.8,6.4);
  if(v==='top')offset.set(0,13.7,.001);
  if(v==='all'&&solid){
    const box=new T.Box3().setFromObject(solid);
    box.getCenter(ctr);const size=box.getSize(new T.Vector3());
    offset.set(0,1,.17).multiplyScalar(1.5*Math.max(size.x/camera.aspect,size.z));
  }
  offset.multiplyScalar(Math.max(1,.94/camera.aspect));
  controls.target.copy(ctr);camera.position.copy(ctr).add(offset);controls.update();
}
new ResizeObserver(()=>{
  camera.aspect=host.clientWidth/host.clientHeight;camera.updateProjectionMatrix();
  renderer.setSize(host.clientWidth,host.clientHeight);viewpoint(view);
}).observe(host);
for(const btn of document.querySelectorAll('[data-view]'))btn.onclick=()=>viewpoint(btn.dataset.view);
function pose([x,y,z,a]){
  lastBody=[x,y,z,a];
  const [u,v,,theta]=inV2()?v2Pose(lastBody,twin.report):lastBody;
  put('x',u.toFixed(2));put('y',v.toFixed(2));put('angle',(theta*180/Math.PI).toFixed(1));
  beacon.position.set(x,.03,-y);beacon.rotation.y=a;beacon.visible=true;
  const h=Math.min(.365,Math.max(.098,z-.115));
  body.pose([.185,-.13,-h,.185,.13,-h,-.19,-.13,-h,-.19,.13,-h]);
}
function display(m){
  put('title',inV2()?'V2　'+(sceneMode==='overlay'?'实测点云叠加':'实验室精细复原'):m.version.toUpperCase()+'　实验室局部坐标');
  put('time',m.version.toUpperCase()+' · 采集截至 '+timeLabel(m.last_stamp));
  put('area',m.shape.floor_m2.toFixed(2)+' m²');put('count',fmt(m.points));
  put('objects',m.walls.length+' / '+m.desks.length);
  put('coverage',[m.door_candidates,m.corridor_candidates].map(a=>a.some(x=>x.crossed)?'已观测':a.length?'候选':'未确认').join(' / '));
  if(!proof){
    put('prior',pct(m.campus.best.inlier));put('matched','—');put('residual','—');
    put('quality','暂无独立配准检验。');
  }
  put('update',m.version===latest.version?'当前版本':'历史版本');
  put('delta','+'+fmt(m.patch.added)+' / −'+fmt(m.patch.removed));
  const reason={initial:'初始建图',observations:'后续观测',historical:'跨次配准'}[m.reason];
  put('evidence',reason+' · '+m.patch.windows+' 个观测窗口，至少 '+m.patch.required+' 次命中。新增区域包含视角补全，不代表现场物体移动。');
}
const on=k=>$(k).classList.contains('active');
function layers(){
  if(!solid)return;
  if(comparing)return;
  cloud.material.depthTest=!inV2();
  cloud.material.depthWrite=false;
  cloud.material.size=inV2() ? .039 : .038;
  if(inV2()){
    solid.visible=changes.visible=false;
    cloud.visible=sceneMode==='overlay';cloud.material.opacity=.74;
    twin.show({enclosed:on('enclose'),roof:on('roof'),hall:on('hall'),devices:on('devices')});
    renderer.shadowMap.needsUpdate=true;
    put('legend',cloud.visible?'青色点穿透显示，含墙后回波　·　旋转查看偏差':on('hall')?'门外区域为视频推测补全　·　未核实通行条件':'拖动旋转　·　滚轮缩放　·　右键平移');
    return;
  }
  solid.visible=on('solid');cloud.visible=on('cloud');changes.visible=on('diff');
  solid.traverse(o=>{if(o.name==='Ceiling')o.visible=on('lid')});
  put('legend',on('diff')?'亮绿为新增几何证据，红色为移除点。':'网格 1 m　·　空白区域未确认　·　拖动旋转，滚轮缩放');
  if(on('cloud'))cloud.material.opacity=solid.visible ? .46 : .97;
}
for(const k of ['solid','cloud','diff','lid'])$(k).onclick=()=>{
  $(k).classList.toggle('active');
  if(!on('solid')&&!on('cloud'))$(k==='solid'?'cloud':'solid').classList.add('active');
  layers();
};
async function dots(root,name,color,size){
  const raw=await (await get(root+name+'.json')).json();
  const p=new Float32Array(raw.length);let used=0;
  for(let i=0;i<raw.length;i+=3){
    if(raw[i+2]>2540)continue;
    p[used++]=raw[i]/1000;p[used++]=raw[i+2]/1000;p[used++]=-raw[i+1]/1000;
  }
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.BufferAttribute(p.subarray(0,used),3));
  const m=new T.PointsMaterial({size,color,transparent:true,depthWrite:false,depthTest:name==='cloud'});
  const o=new T.Points(g,m);o.renderOrder=name==='cloud'?2:3;
  return o;
}
function dispose(group){
  if(!group)return;
  group.removeFromParent();group.traverse(o=>{o.geometry?.dispose();o.material?.dispose()});
}
function stop(message=''){
  const old=ws;ws=null;old?.close();
  $('live').classList.remove('active');put('live','接入实时位姿');
  if(data)pose(data.last_body);
  put('mode','采集末帧');notify(message);
}
async function load(v){
  comparisonMode(false);
  stop();const seq=++request;
  const path='measured/'+v+'/';
  const [m,glb,pts,plus,minus]=await Promise.all([
    get(path+'report.json').then(r=>r.json()),new GLTFLoader().loadAsync(path+'lab.glb'),
    dots(path,'cloud',0x87e8fa,.038),dots(path,'positive',0x47ffaf,.065),dots(path,'retired',0xff7468,.08)]);
  const group=new T.Group();group.add(glb.scene,pts,plus,minus);
  if(seq!==request){dispose(group);return}
  dispose(room);data=m;room=group;solid=glb.scene;cloud=pts;changes=new T.Group();changes.add(plus,minus);room.add(changes);
  scene.add(room);
  if(m.frame!=='lab_metric'||!m.shadow)sceneMode='measured';
  modeUI();display(m);pose(m.last_body);$('version').value=v;
  $('glb').href=path+'lab.glb';$('report').href=path+'report.json';
  $('diff').disabled=!m.parent;if(!m.parent)$('diff').classList.remove('active');
  $('live').disabled=v!==latest.version;
  layers();viewpoint(!inV2()&&innerView(view)?'iso':view);
}
async function poll(){
  const next=await (await get('measured/latest.json')).json();
  if(latest?.version===next.version)return;
  const follow=!data||data.version===latest?.version;
  const previous=latest;
  latest=next;
  $('version').replaceChildren(...latest.history.map(v=>new Option(v.toUpperCase(),v)));
  if(follow&&!comparing){
    const subscribed=!!ws,epoch=data?.epoch;
    try{
      await load(next.version);
      if(subscribed&&epoch===data.epoch&&data.version===next.version)$('live').click();
      else if(subscribed)notify('定位周期已切换，请核对新版本。');
    }catch(err){latest=previous;throw err}
  }else $('version').value=data.version;
}
$('version').onchange=()=>load($('version').value).catch(e=>notify(e.message));
$('live').onclick=()=>{
  if(!data||comparing||data.version!==latest.version)return;
  if(ws)return stop();
  notify('等待同一轮 FAST-LIO 位姿…');lastSample=Date.now();
  const c=ws=new WebSocket('ws://'+location.host+'/go2_odom');
  put('live','断开实时位姿');$('live').classList.add('active');
  c.onmessage=ev=>{
    if(ws!==c)return;
    let p;try{p=JSON.parse(ev.data)}catch{return stop('格式错误，显示采集末帧。')}
    if(!p.shadow||p.source!=='live'||p.odom_epoch!==data.epoch)return stop('里程计周期已变化，请先补采并重新配准。');
    const q=localPose(p,data);
    if(!q)return stop('位姿无效，显示采集末帧。');
    pose(q);put('mode','实时 · 里程计');lastSample=Date.now();
    notify(p.remote_state==='FAULT'?'独立遥控监视器 FAULT · 只读':'');
  };
  c.onclose=()=>{if(ws===c)stop('实时连接中断，显示采集末帧。')};
};
window.addEventListener('pagehide',()=>stop());
setInterval(()=>{if(ws&&Date.now()-lastSample>2800)stop('里程计超时，显示采集末帧。')},500);
function comparisonMode(yes){
  comparing=yes;
  if(yes)++choice;
  modeUI();
  if(proofPoints)proofPoints.visible=yes;
  $('compare').classList.toggle('active',yes);
  put('compare',yes?'返回原版本':'叠加验证点云');
  for(const k of ['solid','cloud','lid','diff'])$(k).disabled=yes||(k==='diff'&&!data?.parent);
  if(!yes)return;
  viewpoint('iso');
  solid.visible=true;solid.traverse(o=>{if(o.name==='Ceiling')o.visible=false});
  cloud.visible=changes.visible=false;
  pose(proof.measured_pose);put('mode','历史重定位');
  put('title','R002　独立历史点云验证');
  put('time',timeLabel(Number(proof.source)/1000)+'  ·  未参与 R002 建图');
  put('legend','亮绿点为验证帧，橙色箭头为求解的历史机身朝向。');
  $('live').disabled=true;
}
async function compare(){
  if(!proof)return;
  if(comparing){await load(returnVersion);return}
  returnVersion=data.version;
  await load(proof.reference);
  if(data.version===proof.reference)comparisonMode(true);
}
$('compare').onclick=()=>compare().catch(e=>notify(e.message));
async function init(){
  await poll();
  if(!params.has('validate')&&['v2','overlay'].includes(params.get('scene')))await switchScene(params.get('scene'));
  const result=await (await get('measured/validation.json')).json();
  if(result.measured.accepted&&latest.history.includes(result.reference)){
    proofPoints=await dots('measured/','validation-points',0x54ffba,.027);
    proofPoints.visible=false;proofPoints.material.opacity=.87;scene.add(proofPoints);
    proof=result;
    put('prior',pct(proof.campus.best.inlier));put('matched',pct(proof.measured.best.inlier));
    put('residual',(proof.measured.best.median_m*100).toFixed(2)+' cm');
    put('quality','使用同一组独立历史点云分别匹配两份 GLB。距离为点云匹配残差，绝对位姿尚未验证。');
    $('compare').disabled=false;
    if(new URLSearchParams(location.search).has('validate'))await compare();
  }
}
const refresh=()=>poll().catch(e=>notify('无法读取此版本。'+e.message));
init().catch(e=>notify(e.message));setInterval(()=>{if(!document.hidden)refresh()},8000);
renderer.setAnimationLoop(()=>{if(document.hidden)return;controls.update();renderer.render(scene,camera)});
