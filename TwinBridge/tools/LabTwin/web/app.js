import * as T from './three.js';
import {OrbitControls} from './OrbitControls.js';
import {go2} from './model.js';
const $=id=>document.getElementById(id),text=(id,s)=>$(id).textContent=s,on=(id,fn)=>$(id).onclick=fn;
const icons={
 lock:'M6 10h12v11H6z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',
 center:'M8 4H4v4M16 4h4v4M4 16v4h4M16 20h4v-4M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 plus:'M5 12h14M12 5v14',minus:'M5 12h14',home:'M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10',
 dots:'M4 5h.2M10 3h.2M17 6h.2M7 10h.2M14 11h.2M20 13h.2M4 16h.2M11 17h.2M17 20h.2',
 reset:'M4 5v6h6M5 10a8 8 0 1 1 2 8',cam:'M3 7h5l2-3h4l2 3h5v13H3z M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
 info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5M12 7v.5'
};
document.querySelectorAll('[data-icon]').forEach(i=>i.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="'+(i.dataset.icon==='dots'?3:1.7)+'" stroke-linejoin="round" stroke-linecap="round"><path d="'+icons[i.dataset.icon]+'"/></svg>');
$('marks').innerHTML=Array.from({length:60},(_,k)=>'<path transform="rotate('+6*k+' 80 80)" d="M80 22v'+(k%5?4:8)+'" stroke="'+(k%5?'#344b5c':'#7694a6')+'"/>').join('');
const DEG=180/Math.PI,arm=.295,ref=.200,cos=Math.cos,sin=Math.sin,pi=Math.PI;
const wrap=r=>Math.atan2(sin(r),cos(r)),fmt=(x,d=2)=>(Math.abs(x)<.5*10**-d?0:x).toFixed(d);
const stamp=()=>performance.now()/1000;
let origin=null,current=null,body=null,bodyZero=null,cloudTime=-100,bodyTime=-100,panoTime=-100,panoHz=null,arrived=-100,started=stamp(),session=null;
let floor=-.4303,source=null,replay=false,playing=false,frames=[],cursor=0,elapsed=0,history=[],signal='等待数据',proc=null;
let showCloud=true,showTrail=true,showRef=false,mode='orbit',preview=false,runId=0,calibrated=false;
const points=[],pathA=[],pathB=[];
function relative(o){
 const h=origin[5],dx=o[2]-origin[2],dy=o[3]-origin[3],angle=wrap(o[5]-h);
 const forward=dx*cos(h)+dy*sin(h),left=-dx*sin(h)+dy*cos(h);
 const yaw=current?current.yaw+wrap(angle-current.yaw):angle;
 const loc=d=>[forward+d*(1-cos(angle)),left-d*sin(angle)];
 return {main:loc(arm),old:loc(ref),yaw,o}
}
function resetData(keep=false){
 const base=keep?current?.o:null,sp=keep?body:null;
 current=origin=bodyZero=null;history=[];pathA.length=pathB.length=0;clearCloud();
 if(!keep){arrived=bodyTime=-100;body=null}
 if(gl)robot.position.set(0,0,0);
 if(base){origin=base;bodyZero=sp?.[7]??null;add(base)}
 resetView();refresh();
}
function add(m){
 const time=m[1];
 if(!origin){origin=m;bodyZero=body?.[7]??null}
 if(current){
  if(time===current.o[1])return;
  const dt=time-current.o[1];
  if(dt<0||dt>1.5||Math.hypot(m[2]-current.o[2],m[3]-current.o[3])>Math.max(.5,dt*6)){
   resetData();origin=m
  }
 }
 const row=relative(m);current=row;
 if(bodyZero===null&&body)bodyZero=body[7];
 const imu=bodyZero===null||!body||Math.abs(time-body[1])>.35?null:row.yaw+wrap(body[7]-bodyZero-row.yaw);
 history.push([time,row.yaw,imu]);
 while(history.length&&time-history[0][0]>15)history.shift();
 if(pathA.length===0||Math.hypot(row.main[0]-pathA.at(-1)[0],row.main[1]-pathA.at(-1)[1])>.008||Math.hypot(row.old[0]-pathB.at(-1)[0],row.old[1]-pathB.at(-1)[1])>.008){
  pathA.push(row.main);pathB.push(row.old);if(pathA.length>8000){pathA.shift();pathB.shift()}pathDirty=true;
 }
 arrived=stamp();
}
function input(m){
 const kind=m[0];
 if(kind==='O')add(m);
 if(kind==='S'){body=m;bodyTime=stamp()}
 if(kind==='H'){
  if(proc&&m[3]&&proc!==m[3])resetData();
  proc=m[3];floor=m[2];panoHz=m[5];panoTime=stamp();
  calibrated=!!proc&&m[4]===proc;
  text('calib',calibrated?'整平标定与当前 FAST-LIO 进程匹配。':'整平矩阵来自原标定，进程标识不匹配，未重新标定。')
 }
 if(kind==='C'&&origin&&current&&Math.abs(m[1]-current.o[1])<1){cloudTime=stamp();if(showCloud)pushCloud(m)}
 if(kind==='R'||kind==='D'){
  signal=kind==='R'?'正在订阅':'连接中断';panoHz=null;panoTime=-100;proc=null;started=stamp();resetData()
 }
}
function cloudVec(p){return new T.Vector3(-p[1],.02,-p[0])}
let renderer,cam,controls,robot,heading,spot,pc,grid,scene,lineA,lineB,cloudDirty=true,pathDirty=true,pointCount=0;
const holder=$('scene'),V=T.Vector3,draw=document.createElement('canvas');
holder.append(draw);
let ctx,zoom2=155;
const gl=draw.getContext('webgl2',{antialias:true,alpha:true});
if(gl)setup3();else{ctx=draw.getContext('2d');mode='top';$('orbit').disabled=true;$('follow').disabled=true;$('top').className='on';$('orbit').className='';text('orbit','3D 不可用')}
function setup3(){
 renderer=new T.WebGLRenderer({canvas:draw,context:gl,antialias:true,alpha:true});
 renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setClearColor(0,0);
 scene=new T.Scene();scene.fog=new T.FogExp2(0x101c2a,.122);
 cam=new T.PerspectiveCamera(40,1,.018,90);
 controls=new OrbitControls(cam,draw);controls.enableDamping=true;controls.dampingFactor=.14;controls.minDistance=.78;controls.maxDistance=29;controls.maxPolarAngle=pi*.485;controls.screenSpacePanning=false;
 controls.addEventListener('start',()=>{if(mode==='follow')selectMode('orbit',false)});
 scene.add(new T.HemisphereLight(0xf6faff,0x637792,1.85));
 let key=new T.DirectionalLight(0xfff9ed,2.16);key.position.set(3,6,-2);scene.add(key);
 let edge=new T.DirectionalLight(0x8ad8ff,1.7);edge.position.set(-3,2,4);scene.add(edge);
 grid=new T.GridHelper(60,120,0x416274,0x385268);grid.material.transparent=true;grid.material.opacity=.36;grid.material.depthWrite=false;scene.add(grid);
 const major=new T.GridHelper(60,30,0x486474,0x486474);major.material.transparent=true;major.material.opacity=.28;major.material.depthWrite=false;grid.add(major);
 robot=go2();scene.add(robot);
 const g=document.createElement('canvas');g.width=g.height=128;
 const c=g.getContext('2d'),fill=c.createRadialGradient(64,64,0,64,64,63);fill.addColorStop(0,'rgba(0,0,0,.77)');fill.addColorStop(1,'rgba(0,0,0,0)');c.fillStyle=fill;c.fillRect(0,0,128,128);
 spot=new T.Mesh(new T.PlaneGeometry(.93,.58),new T.MeshBasicMaterial({map:new T.CanvasTexture(g),transparent:true,depthWrite:false}));spot.rotation.x=-pi/2;spot.position.y=.007;robot.add(spot);
 heading=new T.Group();scene.add(heading);
 function flat(geo,col,op){
  let mesh=new T.Mesh(geo,new T.MeshBasicMaterial({color:col,transparent:true,opacity:op,side:T.DoubleSide,depthWrite:false}));mesh.rotation.x=-pi/2;heading.add(mesh);return mesh
 }
 flat(new T.RingGeometry(.452,.459,100),0x64efd1,.85);
 flat(new T.RingGeometry(.473,.476,100),0x85e8e8,.36);
 flat(new T.CircleGeometry(.45,72),0x2edec6,.065);
 flat(new T.RingGeometry(.462,.49,30,1,pi*.5-.28,.56),0x57eed5,1);
 let arrow=new T.Shape();arrow.moveTo(-.078,.53);arrow.lineTo(0,.682);arrow.lineTo(.078,.53);arrow.lineTo(0,.564);arrow.closePath();flat(new T.ShapeGeometry(arrow),0x5effda,1);
 const geo=new T.BufferGeometry();
 geo.setAttribute('position',new T.BufferAttribute(new Float32Array(135000*3),3));
 geo.setAttribute('color',new T.BufferAttribute(new Float32Array(135000*3),3));geo.setDrawRange(0,0);
 pc=new T.Points(geo,new T.PointsMaterial({vertexColors:true,size:.019,transparent:true,opacity:.82,depthWrite:false}));
 pc.material.onBeforeCompile=shader=>{
  shader.vertexShader=shader.vertexShader.replace('#include <logdepthbuf_vertex>','gl_PointSize = clamp(gl_PointSize,1.0,4.2);\n#include <logdepthbuf_vertex>');
  shader.fragmentShader=shader.fragmentShader.replace('#include <clipping_planes_fragment>','if(distance(gl_PointCoord,vec2(0.5))>0.5) discard;\n#include <clipping_planes_fragment>');
 };
 pc.frustumCulled=false;scene.add(pc);
 const mat=new T.MeshBasicMaterial({color:0x47efd0,side:T.DoubleSide});
 lineA=new T.Mesh(new T.BufferGeometry(),mat);lineA.frustumCulled=false;
 lineB=new T.Line(new T.BufferGeometry(),new T.LineDashedMaterial({color:0xffb16d,dashSize:.05,gapSize:.037}));lineB.frustumCulled=false;
 scene.add(lineA,lineB);
}
function clearCloud(){points.length=0;cloudTime=-100;pointCount=0;cloudDirty=pathDirty=true}
function pushCloud(m){
 const bytes=Uint8Array.from(atob(m[2]),x=>x.charCodeAt(0)),a=new Float32Array(bytes.buffer);
 const c=cos(origin[5]),s=sin(origin[5]);
 const cf=current.main;let n=0;
 for(let i=0;i<a.length;i+=3){
  let dx=a[i]-origin[2],dy=a[i+1]-origin[3],up=a[i+2]-floor;
  let x=dx*c+dy*s+arm,y=-dx*s+dy*c;
  const r2=(x-cf[0])**2+(y-cf[1])**2;
  if(up<-.10||up>2.15||r2<.155||r2>110)continue;
  a[n++]=-y;a[n++]=Math.max(.002,up);a[n++]=-x;
 }
 points.push({t:stamp(),a:a.subarray(0,n)});while(points.length>38)points.shift();cloudDirty=true
}
function rebuild(){
 let i=0;
 const P=pc?.geometry.attributes.position,C=pc?.geometry.attributes.color;
 for(const batch of points)for(let j=0;j<batch.a.length;j+=3){
  const a=batch.a,h=a[j+1],t=Math.min(1,h/1.8);
  if(gl){
   P.setXYZ(i,a[j],h,a[j+2]);
   if(h<.085)C.setXYZ(i,.045,.135,.195);
   else C.setXYZ(i,.035+.40*t*t,.72-.46*t,.47+.52*t)
  }
  i++
 }
 pointCount=i;if(gl){pc.geometry.setDrawRange(0,i);P.needsUpdate=C.needsUpdate=true}
 cloudDirty=false
}
function pathGeometry(){
 if(gl){
  const verts=[];
  for(let j=1;j<pathA.length;j++){
   let a=cloudVec(pathA[j-1]),b=cloudVec(pathA[j]);
   let d=new V(a.z-b.z,0,b.x-a.x).normalize().multiplyScalar(.013);
   verts.push(a.clone().add(d),a.clone().sub(d),b.clone().add(d),b.clone().add(d),a.clone().sub(d),b.clone().sub(d))
  }
  lineA.geometry.dispose();lineB.geometry.dispose();
  lineA.geometry=new T.BufferGeometry().setFromPoints(verts);
  lineB.geometry=new T.BufferGeometry().setFromPoints(pathB.map(cloudVec));
  if(pathB.length>1)lineB.computeLineDistances();
 }
 pathDirty=false
}
function size(){
 let w=holder.clientWidth,h=holder.clientHeight;if(!w||!h)return;
 if(gl){renderer.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix()}
 else{draw.width=w*2;draw.height=h*2;ctx.setTransform(2,0,0,2,0,0)}
}
new ResizeObserver(size).observe(holder);size();
function target(){return current?cloudVec(current.main):new V()}
function resetView(){
 if(!gl){zoom2=165;return}
 const t=target();if(mode==='top'&&replay)t.set(0,0,-.70);t.y=mode==='top'?0:.22;
 controls.target.copy(t);
 const k=cam.aspect<.85?1.25:1;
 cam.position.copy(t).add((mode==='top'?new V(0,replay?5.35:5,.001):mode==='follow'?new V(0,1.7,2.45):new V(2.15,1.46,-1.4)).multiplyScalar(k));
 controls.update();
}
function selectMode(s,reset=true){
 mode=s;
 for(const n of ['orbit','top','follow'])$(n).classList.toggle('on',s===n);
 if(gl){controls.enableRotate=s!=='top';controls.enablePan=s!=='follow';controls.enabled=s!=='follow'}
 if(reset)resetView()
}
let followDistance=2.45;
function zoom(f){
 if(!gl){zoom2=Math.min(500,Math.max(30,zoom2*f));return}
 if(mode==='follow'){followDistance=T.MathUtils.clamp(followDistance/f,.8,9);return}
 cam.position.sub(controls.target).divideScalar(f).add(controls.target);controls.update()
}
function plan(){
 const w=holder.clientWidth,h=holder.clientHeight,cc=current?.main??[0,0],f=zoom2;
 ctx.clearRect(0,0,w,h);ctx.save();ctx.translate(w/2+cc[1]*f,h/2+cc[0]*f);
 ctx.strokeStyle='#2b4053';ctx.lineWidth=1;
 for(let i=-35;i<36;i++){
  let x=(i-Math.round(cc[1]*2))*f/2,y=(i-Math.round(cc[0]*2))*f/2;
  ctx.beginPath();ctx.moveTo(x,-cc[0]*f-h);ctx.lineTo(x,-cc[0]*f+h);ctx.moveTo(-cc[1]*f-w,y);ctx.lineTo(-cc[1]*f+w,y);ctx.stroke()
 }
 if(showCloud)for(let {a} of points)for(let i=0;i<a.length;i+=3){ctx.fillStyle=a[i+1]>.85?'#8ca1ef':a[i+1]>.08?'#39b3ac':'#264455';ctx.fillRect(a[i]*f,a[i+2]*f,2,2)}
 if(showTrail)for(const path of showRef?[pathA,pathB]:[pathA]){
  ctx.beginPath();ctx.strokeStyle=path===pathA?'#54efcf':'#ffb774';ctx.lineWidth=3;ctx.setLineDash(path===pathA?[]:[6,4]);path.forEach(([x,y])=>ctx.lineTo(-y*f,-x*f));ctx.stroke()
 }
 if(current){ctx.setLineDash([]);ctx.translate(-cc[1]*f,-cc[0]*f);ctx.rotate(-current.yaw);ctx.scale(f,f);ctx.lineWidth=.009;ctx.strokeStyle='#60ffd0';ctx.beginPath();ctx.arc(0,0,.46,0,pi*2);ctx.stroke();ctx.fillStyle='#60ffd0';ctx.beginPath();ctx.moveTo(0,-.65);ctx.lineTo(.075,-.51);ctx.lineTo(-.075,-.51);ctx.fill();ctx.fillStyle='#a9beca';ctx.fillRect(-.09,-.25,.18,.48);for(let s of [-.18,.18])for(let side of [-.13,.13])ctx.fillRect(side-.035,s-.06,.07,.12);ctx.fillStyle='#f4f8ff';ctx.fillRect(-.06,-.235,.12,.11)}
 ctx.restore()
}
let lastDraw=0,lastBody=0;
function render(ms){
 requestAnimationFrame(render);
 if(document.hidden||ms-lastDraw<(gl?28:90))return;
 lastDraw=ms;
 while(points.length&&stamp()-points[0].t>12){points.shift();cloudDirty=true}
 if(cloudDirty)rebuild();if(pathDirty)pathGeometry();
 if(!gl){plan();return}
 const valid=!!current;
 robot.visible=heading.visible=valid;pc.visible=showCloud&&valid;lineA.visible=showTrail&&valid;lineB.visible=showTrail&&showRef&&valid;
 if(valid){
  let dest=target();dest.y=0;
  robot.position.lerp(dest,.46);robot.rotation.y=pi/2+current.yaw;
  const pose=replay||stamp()-bodyTime<1.2?body:null;
  if(lastBody!==pose){robot.pose(pose?.[12],pose?.[5],pose?.[6]);lastBody=pose}
  heading.position.copy(robot.position);heading.position.y=.012;heading.rotation.y=current.yaw;
  if(mode==='follow'){
   controls.target.copy(dest);controls.target.y=.24;
   cam.position.copy(controls.target).add(new V(sin(current.yaw)*followDistance,followDistance*.68,cos(current.yaw)*followDistance))
  }else if(!manual){
   cam.updateMatrixWorld();
   const clip=dest.clone().setY(.26).project(cam);
   if(clip.z>1||Math.abs(clip.x)>.56||Math.abs(clip.y)>.48){
   const shift=dest.clone().sub(controls.target);shift.y=0;shift.multiplyScalar(.08);cam.position.add(shift);controls.target.add(shift)
   }
  }
 }
 grid.position.set(Math.round(controls.target.x/2)*2,0,Math.round(controls.target.z/2)*2);
 controls.update();renderer.render(scene,cam)
}
let manual=false;
draw.addEventListener('pointerdown',()=>manual=true);
for(const m of ['orbit','top','follow'])on(m,()=>{manual=false;selectMode(m)});
on('plus',()=>zoom(1.32));on('minus',()=>zoom(1/1.32));
on('center',()=>{if(gl){const delta=target().sub(controls.target);delta.y=0;cam.position.add(delta);controls.target.add(delta);manual=false;controls.update()}});
on('home',()=>{manual=false;followDistance=2.45;selectMode(gl?'orbit':'top')});
on('trail',()=>{$('trail').classList.toggle('selected',showTrail=!showTrail);$('old').disabled=!showTrail});
on('old',()=>{$('old').classList.toggle('selected',showRef=!showRef)});
on('cloud',()=>{$('cloud').classList.toggle('selected',showCloud=!showCloud);if(!showCloud)clearCloud()});
on('reset',()=>{manual=false;resetData(true)});
on('info',()=>$('details').showModal());on('close',()=>$('details').close());
function chart(){
 let cv=$('graph'),w=cv.clientWidth,h=cv.clientHeight;if(!w||!h)return;
 cv.width=w*2;cv.height=h*2;let c=cv.getContext('2d');c.scale(2,2);
 const end=history.at(-1)?.[0]??0;
 const ys=history.flatMap(d=>d.slice(1).filter(v=>v!==null).map(v=>v*DEG));
 const lo=Math.min(...ys,0),hi=Math.max(...ys,0);
 const pad=Math.max(1,Math.ceil((hi-lo)*.07)),max=Math.ceil(hi)+pad,min=Math.floor(lo)-pad;
 const right=w-5,left=39,y=v=>8+(h-16)*(max-v)/(max-min);
 c.font='10px monospace';c.textBaseline='middle';c.fillStyle='#8aa0b5';c.strokeStyle='#293947';
 for(let a of [max,(max+min)/2,min]){let p=y(a);c.fillText(Math.round(a)+'°',0,p);c.beginPath();c.moveTo(left,p);c.lineTo(right,p);c.stroke()}
 for(let k of [1,2]){
  c.strokeStyle=k===1?'#5bedd1':'#9eacfa';c.lineWidth=1.8;c.setLineDash(k===1?[]:[4,3]);c.beginPath();let start=true;
  for(const row of history){
   if(row[k]===null){start=true;continue}
   const x=right-(end-row[0])*(right-left)/15;
   if(start)c.moveTo(x,y(row[k]*DEG));else c.lineTo(x,y(row[k]*DEG));start=false;
  }c.stroke()
 }
}
function sensor(id,active){$(id).className=active?'ok':''}
function refresh(){
 const now=stamp(),age=now-arrived,ready=!!current&&(replay||age<1.2);
 const sp=ready&&body&&(replay||now-bodyTime<1.2);
 text('now',new Date().toLocaleTimeString('zh-CN',{hour12:false}));
 const hascam=!replay&&now-panoTime<2.8&&panoHz>0;
 if(!hascam&&preview)camera(false);
 $('camera').disabled=!hascam;$('reset').disabled=!ready||replay;
 $('signal').className='dot '+(replay?'warn':ready?'ok':'warn');
 text('state',replay?'合成回放':ready?'实时连接':current?'位姿中断':now-started>8?'等待 Go2':signal);
 text('sub',replay?'合成示例　/　无点云记录':'Go2 EDU　/　局部坐标');
 const msg=$('notice');msg.hidden=ready;
 if(!ready)msg.textContent=current?'位姿中断 · 显示最后位置':now-started>7||signal==='连接中断'?'真机未连接，可切换至合成回放':'正在等待 Go2 位姿…';
 $('needle').style.transform='rotate('+(-DEG*(current?.yaw||0))+'deg)';
 text('angle',ready?fmt(wrap(current.yaw)*DEG,1)+'°':'—');
 text('x',ready?fmt(current.main[0],3):'—');text('y',ready?fmt(current.main[1],3):'—');
 text('speed',sp?fmt(Math.hypot(body[9],body[10]))+' m/s':'— m/s');
 text('count',showCloud&&!replay?pointCount.toLocaleString('en-US'):'');
 text('delay',ready?(replay?'记录 ':'')+Math.round(current.o[6])+' ms':'— ms');
 let h=history.at(-1),diff=sp&&h&&h[2]!==null?fmt(wrap(h[1]-h[2])*DEG,1)+'°':'—';text('delta','Δ '+diff);
 const n=history.length,k=Math.max(n-31,0);
 text('hz',ready&&n>1?fmt((n-1-k)/(history[n-1][0]-history[k][0]),1)+' Hz':'— Hz');
 const cloudOK=!replay&&now-cloudTime<1.6;
 text('cloudstate',replay?'无记录':cloudOK?'点云在线':showCloud?'等待点云':'图层已关');
 text('camstate',replay?'无记录':hascam?fmt(panoHz,1)+' FPS':now-panoTime<2.8?'离线 · 无新帧':'等待数据');
 sensor('ds',ready&&!replay);sensor('dc',cloudOK);sensor('dp',hascam);
 text('note',replay?'合成示例 · 仅重放里程计，网格间距 0.5 m。':(calibrated?'':'沿用旧整平标定 · ')+'起始朝向为前，左转为正，网格间距 0.5 m。');
 chart()
}
let url=null,loading=false;
function camera(flag){
 preview=flag;$('preview').hidden=!flag;$('pmsg').hidden=false;$('cam').hidden=true;
 $('camera').lastChild.textContent=flag?'关闭本地全景预览':'打开本地全景预览';
 if(!flag){$('cam').removeAttribute('src');if(url)URL.revokeObjectURL(url);url=null}
 else pollCam()
}
async function pollCam(){
 if(!preview||document.hidden||loading)return;
 loading=true;
 try{
  let r=await fetch('/pano.jpg',{headers:{'X-Twin-Preview':'local'},signal:AbortSignal.timeout(2000)});
  if(!preview)return;
  if(r.status===200){
   let blob=await r.blob();if(!preview)return;
   if(url)URL.revokeObjectURL(url);url=URL.createObjectURL(blob);$('cam').src=url;
   $('cam').hidden=false;$('pmsg').hidden=true;
  }else{$('cam').hidden=true;$('pmsg').hidden=false}
 }catch{$('cam').hidden=true;$('pmsg').hidden=false}
 finally{loading=false}
}
on('camera',()=>camera(!preview));on('closecam',()=>camera(false));setInterval(pollCam,700);
function goLive(){
 replay=false;playing=false;runId++;camera(false);
 $('play').hidden=true;$('cloud').disabled=false;$('live').className='on';$('demo').className='';
 source?.close();signal='正在连接';started=stamp();resetData();
 source=new EventSource('/events');
 source.onmessage=e=>{if(!replay)input(JSON.parse(e.data))};
 source.onerror=()=>{if(!replay)input(['D'])};
}
let lastTick=0;
function advance(seconds){
 const end=frames.at(-1)[1]-frames[0][1];
 elapsed=Math.min(seconds,end);
 while(cursor<frames.length&&frames[cursor][1]<=frames[0][1]+elapsed)input(frames[cursor++]);
 $('seek').value=Math.round(elapsed*10);text('time',elapsed.toFixed(1)+' / '+end.toFixed(1)+' s');
 if(elapsed>=end){playing=false;text('pause','重播')}
}
function seek(v){cursor=0;manual=false;resetData();advance(v);lastTick=stamp();refresh()}
async function goDemo(){
 let id=++runId;
 if(!frames.length)frames=await fetch('/replay.json').then(r=>r.json());
 if(id!==runId)return;
 source?.close();replay=true;camera(false);$('play').hidden=false;$('cloud').disabled=true;
 $('live').className='';$('demo').className='on';$('seek').max=Math.ceil((frames.at(-1)[1]-frames[0][1])*10);
 text('calib','合成轨迹不使用真机标定。');
 playing=true;text('pause','暂停');seek(0);
}
on('demo',goDemo);on('live',()=>{if(replay)goLive()});
on('pause',()=>{if(cursor===frames.length){seek(0);playing=true}else playing=!playing;lastTick=stamp();text('pause',playing?'暂停':'继续')});
$('seek').oninput=()=>{playing=false;text('pause','继续');seek(+$('seek').value/10)};
setInterval(()=>{if(playing&&replay){const n=stamp();advance(elapsed+n-lastTick);lastTick=n}},40);
setInterval(refresh,210);
window.addEventListener('pagehide',()=>{source?.close();camera(false)});
window.addEventListener('pageshow',e=>{if(e.persisted&&!replay)goLive()});
resetView();requestAnimationFrame(render);
if(location.hash==='#replay')goDemo();else goLive()
