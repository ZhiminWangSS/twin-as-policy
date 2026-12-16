// Local sensor viewer. This scene has no navigation targets or writes to the Twin.
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {scanLayers,projectScan,palette,StillScans} from './cloud-layers.js';

const views={
  orbit:{at:[1.18,.88,-.43],eye:[.78,.87,1.52],width:9.6,height:5.4,grid:1},
  top:{at:[0,.1,0],eye:[0,1,.00001],width:11.2,height:7,grid:1},
  side:{at:[0,.89,-.55],eye:[1,0,0],width:8.2,height:3.8,grid:1},
  front:{at:[0,-.19,-.87],eye:[1,.12,.01],width:1.94,height:.88,grid:.1}
};
const colors=Object.fromEntries(Object.entries(palette).map(([key,value])=>[key,new THREE.Color(value)]));
const vector=(...args)=>new THREE.Vector3(...args);
const roundDot=()=>{
  const c=document.createElement('canvas');c.width=c.height=32;
  const ctx=c.getContext('2d');ctx.fillStyle='white';
  ctx.beginPath();ctx.arc(16,16,15,0,2*Math.PI);ctx.fill();
  return new THREE.CanvasTexture(c);
};

export function cloudView(parent){
  const panel=document.createElement('section');
  panel.className='tb-cloud';
  panel.innerHTML=`
    <div class="tb-cloud-head">
      <strong>3D 点云</strong>
      <span data-info="signal">等待同步</span>
      <button type="button" data-expand aria-haspopup="dialog">放大 ↗</button>
    </div>
    <div class="tb-tabs" role="group" aria-label="点云视角">
      <button type="button" data-view="orbit">3D</button>
      <button type="button" data-view="top">俯视</button>
      <button type="button" data-view="side">侧视</button>
      <button type="button" data-view="front" title="机身中心前方 0–1.8 m，左右各 40 cm">前方近看</button>
    </div>
    <div class="tb-stage">
      <canvas aria-label="Go2 机身坐标系实时三维点云"></canvas>
      <div class="tb-scale" data-info="grid"></div>
      <div class="tb-zoom">
        <button type="button" data-zoom="1.35" aria-label="放大点云">＋</button>
        <button type="button" data-zoom="0.74" aria-label="缩小点云">−</button>
        <button type="button" data-reset aria-label="复位点云视角" title="复位视角">↺</button>
      </div>
      <div class="tb-readout" hidden></div>
      <div class="tb-empty">等待雷达同步</div>
    </div>
    <div class="tb-cloud-foot">
      <label><input data-roof type="checkbox" checked> 隐藏顶面</label>
      <label title="机身近乎静止时最多叠加最近 0.8 秒的四帧，移动物体可能有残影"><input data-stack type="checkbox"> 静止叠帧</label>
      <span data-info="count"></span>
    </div>
    <div class="tb-legend">
      <span data-swatch="ground" title="与拟合地面的垂直距离小于 4.5 cm">近地</span><span data-swatch="low" title="估计离地 4.5 至 25 cm">低回波</span>
      <span data-swatch="mid" title="估计离地 25 cm 至 1 m">中层</span><span data-swatch="high" title="估计离地 1 m 及以上">高层</span>
      <span data-swatch="roof">顶面</span><span data-swatch="raw">未分层</span>
    </div>
    <div class="tb-note" data-info="scope"></div>
    <div class="tb-expanded-only">3D 拖动旋转 · 滚轮缩放 · 右键平移 · 悬停读数 · Esc 收起</div>`;
  parent.append(panel);
  const dialog=document.createElement('dialog');
  dialog.className='tb-cloud-dialog';
  dialog.setAttribute('aria-label','Go2 实时三维点云');
  document.body.append(dialog);
  const $=s=>panel.querySelector(s);
  const canvas=$('canvas'),stage=$('.tb-stage'),empty=$('.tb-empty'),readout=$('.tb-readout');
  const hide=$('[data-roof]'),stack=$('[data-stack]'),expand=$('[data-expand]'),count=$('[data-info=count]');
  const legend={},history=new StillScans();
  let pose=null,frames=[];
  for(const el of panel.querySelectorAll('[data-swatch]')){
    const key=el.dataset.swatch;
    legend[key]=el;
    el.style.setProperty('--ink-point','#'+palette[key].toString(16).padStart(6,'0'));
  }

  const scene=new THREE.Scene(),camera=new THREE.OrthographicCamera(-5,5,4,-4,.01,100);
  const controls=new OrbitControls(camera,canvas);
  controls.minZoom=.45;controls.maxZoom=14;
  controls.maxPolarAngle=Math.PI*.55;
  controls.zoomToCursor=true;
  const gl=canvas.getContext('webgl2',{alpha:true,antialias:true});
  const renderer=gl?new THREE.WebGLRenderer({canvas,context:gl,alpha:true,antialias:true}):null;
  renderer?.setClearColor(0x081b29,0);
  const ctx=renderer?null:canvas.getContext('2d');
  const geo=new THREE.BufferGeometry();
  const attribute=()=>new THREE.BufferAttribute(new Float32Array(4*3000*3),3).setUsage(THREE.DynamicDrawUsage);
  const pos=attribute(),rgb=attribute();
  geo.setAttribute('position',pos);geo.setAttribute('color',rgb);geo.setDrawRange(0,0);
  const material=new THREE.PointsMaterial({vertexColors:true,map:roundDot(),alphaTest:.4,sizeAttenuation:false,toneMapped:false});
  const points=new THREE.Points(geo,material);
  points.frustumCulled=false;
  scene.add(points);

  // The grid sits under the depth-tested returns, the probe above them.
  const guide=document.createElement('canvas');
  guide.className='tb-overlay';guide.ariaHidden='true';canvas.before(guide);
  const background=guide.getContext('2d');
  const overlay=document.createElement('canvas');
  overlay.className='tb-overlay';overlay.ariaHidden='true';
  canvas.after(overlay);
  const grid=overlay.getContext('2d');
  let width=0,height=0,dpr=1,mode='orbit',scan=null,n=0,closed=false,raf=0,cursor=null;
  const temp=vector(),matrix=new THREE.Matrix4();
  function project(x,y,z){
    temp.set(x,y,z).applyMatrix4(matrix);
    return [(1+temp.x)*width/2,(1-temp.y)*height/2,temp.z];
  }
  function line(from,to,color,weight=1){
    background.strokeStyle=color;background.lineWidth=weight;background.beginPath();
    background.moveTo(from[0],from[1]);background.lineTo(to[0],to[1]);background.stroke();
  }
  function drawGrid(){
    const step=views[mode].grid,front=mode==='front',side=mode==='side';
    const coord=(i,j)=>{
      const u=i*step,v=j*step;
      if(front||side)return project(0,v,-u);
      const p=scan?.ground;
      return project(u,p?(p.c/1000-p.a*v-p.b*u):0,v);
    };
    for(let i=-25;i<=25;i++){
      const tone=i===0?'#40677b':'#1a384b';
      line(coord(i,-25),coord(i,25),tone);
      line(coord(-25,i),coord(25,i),tone);
    }
  }
  function drawOrigin(){
    const [x,y]=project(0,0,0),[a,b]=project(0,0,-1);
    grid.save();grid.translate(x,y);
    grid.beginPath();grid.arc(0,0,11,0,Math.PI*2);grid.fillStyle='#0d2636';grid.fill();
    grid.strokeStyle='#ccebf5';grid.lineWidth=1.25;grid.stroke();
    if(Math.hypot(a-x,b-y)>2){
      grid.rotate(Math.atan2(b-y,a-x));
      grid.beginPath();grid.moveTo(8,0);grid.lineTo(-5,-5.5);grid.lineTo(-2,0);grid.lineTo(-5,5.5);
    }else{grid.beginPath();grid.arc(0,0,4,0,Math.PI*2)}
    grid.fillStyle='#f5fbff';grid.fill();grid.restore();
  }
  function drawAxes(){
    const [ox,oy]=project(0,0,0);
    const scale=28*(camera.top-camera.bottom)/(height*camera.zoom);
    // Project unit vectors through the same camera as the real cloud.
    grid.save();grid.translate(53,height-73);
    grid.fillStyle='#0a1b29be';grid.beginPath();grid.arc(0,0,43,0,Math.PI*2);grid.fill();
    grid.font='12px system-ui';grid.textAlign='center';grid.textBaseline='middle';
    for(const [x,y,z,name,color] of [[0,0,-1,'前','#91ebfb'],[-1,0,0,'左','#77ebcc'],[0,1,0,'上','#ffc389']]){
      const [u,v]=project(x,y,z);
      const dx=(u-ox)*scale,dy=(v-oy)*scale;
      if(Math.hypot(dx,dy)<7)continue;
      grid.strokeStyle=grid.fillStyle=color;grid.lineWidth=1.8;
      grid.beginPath();grid.moveTo(0,0);grid.lineTo(dx,dy);grid.stroke();
      grid.fillText(name,dx*1.36,dy*1.36);
    }
    grid.restore();
  }
  const pixelColors=[];
  function paint(){
    raf=0;
    if(closed||!width||!height||!panel.getClientRects().length)return;
    camera.updateMatrixWorld();
    matrix.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
    grid.clearRect(0,0,width,height);background.clearRect(0,0,width,height);
    if(!scan||!n){
      if(renderer)renderer.clear();
      else ctx.clearRect(0,0,width,height);
      readout.hidden=true;return;
    }
    // Grid is behind the returns. An independent overlay keeps the centre arrow legible.
    drawGrid();
    const size=Math.min(8,(width>440?4.55:2.75)*Math.sqrt(camera.zoom)/(frames.length>1?1.24:1));
    material.size=size;
    if(renderer)renderer.render(scene,camera);
    else ctx.clearRect(0,0,width,height);
    let best=81,nearest=null;
    if(!renderer||cursor){
      for(let i=0;i<n;i++){
        const x=pos.getX(i),y=pos.getY(i),z=pos.getZ(i);
        const [u,v]=project(x,y,z);
        if(ctx){ctx.fillStyle=pixelColors[i];ctx.fillRect(u-size/2,v-size/2,size,size)}
        if(cursor){
          const d=(u-cursor.x)**2+(v-cursor.y)**2;
          if(d<best){best=d;nearest={u,v,f:-z,l:-x,h:y}}
        }
      }
    }
    drawOrigin();
    if(dialog.open&&mode==='orbit')drawAxes();
    readout.hidden=!nearest;
    if(nearest){
      const {u,v,f,l,h}=nearest,p=scan.ground;
      const z=p?h-p.a*f-p.b*l-p.c/1000:h;
      grid.strokeStyle='#fff';grid.lineWidth=1.4;grid.beginPath();grid.arc(u,v,6,0,2*Math.PI);grid.stroke();
      readout.textContent=(f>=0?'前 ':'后 ')+Math.abs(f).toFixed(2)+(l>=0?' · 左 ':' · 右 ')+Math.abs(l).toFixed(2)+(p?' · 估计离地 ':' · 相对 Z ')+z.toFixed(2)+' m';
    }
  }
  function draw(){if(!raf&&!closed)raf=requestAnimationFrame(paint)}
  function layout(){
    width=stage.clientWidth;height=stage.clientHeight;
    if(!width||!height)return;
    dpr=Math.min(2,window.devicePixelRatio||1);
    if(renderer){renderer.setPixelRatio(dpr);renderer.setSize(width,height,false)}
    else{canvas.width=width*dpr;canvas.height=height*dpr;ctx.setTransform(dpr,0,0,dpr,0,0)}
    guide.width=width*dpr;guide.height=height*dpr;background.setTransform(dpr,0,0,dpr,0,0);
    overlay.width=width*dpr;overlay.height=height*dpr;grid.setTransform(dpr,0,0,dpr,0,0);
    const view=views[mode],scale=Math.max(view.width/width,view.height/height)/2;
    Object.assign(camera,{left:-width*scale,right:width*scale,top:height*scale,bottom:-height*scale});
    camera.updateProjectionMatrix();draw();
  }
  function vertex(i,x,y,z,key){
    const c=colors[key];
    pos.setXYZ(i,x,y,z);rgb.setXYZ(i,c.r,c.g,c.b);
    if(ctx)pixelColors[i]='#'+c.getHexString();
  }
  function refresh(){
    n=0;
    let total=0;
    for(const frame of frames){
      total+=frame.layers.length;
      const start=n;
      n+=projectScan(frame,hide.checked,mode==='front',(i,x,y,z,key)=>vertex(start+i,x,y,z,key));
    }
    geo.setDrawRange(0,n);pos.needsUpdate=rgb.needsUpdate=true;
    empty.hidden=!!n;
    empty.textContent=scan?'当前范围没有回波':'等待雷达同步';
    count.textContent=scan?(n===total?n:n+' / '+total)+' 点':'—';
    const signal=scan?'同步差 '+Math.abs(scan.cloud.skew_ms)+' ms':'等待同步';
    $('[data-info=signal]').textContent=stack.checked&&scan?frames.length+' 帧 · '+signal:signal;
    $('strong').textContent=mode==='front'?'前方 1.8 m':'3D 机身点云';
    $('[data-info=grid]').textContent=(mode==='front'?'10 cm':'1 m')+' / 格';
    for(const key of ['ground','low','mid','high'])legend[key].hidden=!scan?.ground;
    legend.raw.hidden=!!scan?.ground;
    legend.roof.hidden=hide.checked||!scan?.roof;
    const scope=(mode==='front'?'前 1.8 m · 左右各 40 cm':'机身坐标')+
      (frames.length>1?' · 叠加 '+frames.length+' 帧，可能有残影':' · 单帧');
    $('[data-info=scope]').textContent=scope+(scan&&!scan.ground?' · 地面未检出':scan&&!scan.roof&&hide.checked?' · 未检出顶面':' · 仅供观察');
    draw();
  }
  function preset(key){
    mode=key;
    const view=views[key];
    controls.target.set(...view.at);
    camera.position.copy(controls.target).addScaledVector(vector(...view.eye).normalize(),18);
    camera.zoom=1;controls.enableRotate=mode==='orbit'||mode==='front';
    controls.update();cursor=null;
    for(const b of panel.querySelectorAll('[data-view]'))b.setAttribute('aria-pressed',String(b.dataset.view===mode));
    layout();refresh();
  }
  function shrink(){
    if(closed)return;
    parent.append(panel);expand.textContent='放大 ↗';expand.focus({preventScroll:true});
    cursor=null;layout();
  }
  expand.onclick=()=>{
    if(dialog.open){dialog.close();return}
    dialog.append(panel);expand.textContent='收起 ✕';dialog.showModal();layout();
  };
  dialog.onclose=shrink;
  for(const b of panel.querySelectorAll('[data-view]'))b.onclick=()=>preset(b.dataset.view);
  for(const b of panel.querySelectorAll('[data-zoom]'))b.onclick=()=>{
    camera.zoom=THREE.MathUtils.clamp(camera.zoom*Number(b.dataset.zoom),controls.minZoom,controls.maxZoom);
    camera.updateProjectionMatrix();draw();
  };
  $('[data-reset]').onclick=()=>preset(mode);
  hide.onchange=refresh;
  stack.onchange=()=>{frames=history.push(scan,pose,stack.checked);refresh()};
  canvas.addEventListener('pointermove',e=>{
    if(!dialog.open||e.buttons||e.pointerType!=='mouse')cursor=null;
    else cursor={x:e.offsetX,y:e.offsetY};
    if(dialog.open)draw();
  });
  canvas.onpointerleave=()=>{cursor=null;draw()};
  controls.addEventListener('change',draw);
  const observer=new ResizeObserver(layout);
  observer.observe(stage);
  preset('orbit');
  return {
    update(cloud,p){
      scan=scanLayers(cloud);pose=p;
      frames=history.push(scan,pose,stack.checked);
      refresh();
    },
    dispose(){
      closed=true;observer.disconnect();cancelAnimationFrame(raf);
      controls.removeEventListener('change',draw);controls.dispose();
      geo.dispose();material.map.dispose();material.dispose();renderer?.dispose();renderer?.forceContextLoss();
      if(dialog.open)dialog.close();
      dialog.remove();panel.remove();
    }
  };
}
