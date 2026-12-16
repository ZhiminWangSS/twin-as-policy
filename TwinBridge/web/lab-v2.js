import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {DRACOLoader} from 'three/addons/loaders/DRACOLoader.js';

// V2 and lab_metric are Z-up in metres. Three.js uses X, Z, -Y.
const xyz=([x,y,z])=>new T.Vector3(x,z,-y);
const yaw=m=>Math.atan2(m[1][0],m[0][0]);
import {localPose,v2Pose} from './scene-math.js';
export {localPose,v2Pose};

async function read(url,type='json'){
  const r=await fetch(url,{cache:'no-store'});
  if(!r.ok)throw Error('无法读取 '+url);
  return r[type]();
}
export async function loadV2(){
  const [report,bytes]=await Promise.all([read('lab-v2/alignment.json'),read('lab-v2/lab.glb','arrayBuffer')]);
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
  const ref=await read('measured/'+report.reference+'/report.json');
  if(hash!==report.glb_sha256||report.reference_sha256!==ref.glb_sha256||!report.local_preview||
      report.frame!=='lab_metric'||!report.shadow||report.enu_verified||report.scale!==1||
      !report.registration.accepted||!report.holdout.registration.accepted)
    throw Error('V2 模型和配准记录不一致，已停用叠加。');
  const draco=new DRACOLoader().setDecoderPath('./vendor/jsm/libs/draco/gltf/').setWorkerLimit(3);
  let model;
  try{model=(await new GLTFLoader().setDRACOLoader(draco).parseAsync(bytes,'')).scene}
  finally{draco.dispose()}
  const m=report.lab_from_v2;
  const root=new T.Group();
  root.position.copy(xyz(m.map(row=>row[3])));root.rotation.y=yaw(m);
  root.add(model);root.updateMatrixWorld();
  const parts={};
  for(const key of Object.keys(report.source.layers)){
    const o=model.getObjectByName('LabV2_'+key);
    if(!o)throw Error('V2 图层缺失 '+key);
    parts[key]=o;
    o.traverse(node=>{
      if(!node.isMesh)return;
      node.receiveShadow=true;
      node.castShadow=!['Roof','HallRoof','Floor','Blinds','Cut','Hall','Shell','Entrance'].includes(key);
    });
  }
  const workspace=['Storage','DualScreen','Island','Printer','Seats','Board','Tools','Conveyor','Arm','Platform','Mobile','Cabling'];
  function show({enclosed=false,roof=false,hall=false,devices=true}={}){
    parts.Blinds.visible=parts.Cut.visible=enclosed;
    parts.Roof.visible=roof;
    parts.Hall.visible=hall;parts.HallRoof.visible=hall&&roof;
    for(const k of workspace)parts[k].visible=devices;
  }
  function frame(camera,controls,view='iso'){
    const point=p=>xyz(p).applyMatrix4(root.matrix);
    const full=view==='all';
    const ctr=point(full?[5.4,4.44,.8]:[2.645,3.29,1.18]);
    let d=new T.Vector3(5.3,8.2,8.5);
    camera.fov=43;
    controls.minDistance=.32;controls.maxPolarAngle=1.555;
    if(view==='top')d.set(0,12.35,.001);
    if(full)d.set(0,Math.max(16,17/camera.aspect),1.3);
    if(!full)d.multiplyScalar(Math.max(1,1.16/camera.aspect));
    const cam=report.source.cameras.find(c=>c.name.slice(0,2)===view);
    if(cam){
      const eye=point(cam.eye);
      const dir=xyz(cam.forward).transformDirection(root.matrix);
      ctr.copy(eye).addScaledVector(dir,1.8);
      d.copy(eye).sub(ctr);
      camera.fov=T.MathUtils.clamp(T.MathUtils.radToDeg(cam.fov)*Math.max(1,1.18/camera.aspect),48,86);
      controls.maxPolarAngle=2.7;
    }
    camera.updateProjectionMatrix();
    // Clear any pending orbit damping before applying an exact saved viewpoint.
    const damping=controls.enableDamping;controls.enableDamping=false;controls.update();
    controls.target.copy(ctr);camera.position.copy(ctr).add(d);controls.update();controls.enableDamping=damping;
  }
  show();
  return {root,report,show,frame,ref};
}

export function lightV2(renderer){
  const key=new T.DirectionalLight(0xfff2d9,1.66);
  key.position.set(3,10,4);
  key.castShadow=true;key.shadow.mapSize.set(2048,2048);
  Object.assign(key.shadow.camera,{left:-6,right:6,bottom:-6,top:6,near:.25,far:24});
  key.shadow.camera.updateProjectionMatrix();key.shadow.normalBias=.006;key.shadow.bias=-.00018;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true;
  const fill=new T.DirectionalLight(0xddeeff,.75);fill.position.set(-5,4,-3);
  const rig=new T.Group();rig.add(key,fill,new T.HemisphereLight(0xfffdf9,0xd1dbe6,1.84));
  return rig;
}

// Draw the measured-to-V2 projection from the same model, without creating
// a second WebGL context, inventing an ENU origin, or modifying Leaflet.
export function drawV2Plan(renderer,lab,twin){
  const plan=document.getElementById('v2Sheet'),canvas=document.getElementById('v2Map');
  const [cx,cy,w,h]=[2.645,3.29,6.1,7.4];
  const uv=([x,y])=>[50+100*(x-cx)/w,50-100*(y-cy)/h];
  const place=(el,p)=>{
    const [u,v]=uv(p);
    el.style.left=u+'%';el.style.top=v+'%';
  };
  const orth=new T.OrthographicCamera(-w/2,w/2,h/2,-h/2,.1,18);
  const ctr=twin.root.localToWorld(xyz([cx,cy,0]));
  orth.up.copy(xyz([0,1,0])).transformDirection(twin.root.matrixWorld);
  orth.position.copy(ctr);orth.position.y=10;orth.lookAt(ctr);
  const size=renderer.getSize(new T.Vector2()),ratio=renderer.getPixelRatio();
  const bg=lab.background,enabled=renderer.shadowMap.enabled;
  const grid=lab.children.find(o=>o.isGridHelper||o.type==='GridHelper');
  try{
    twin.show({enclosed:true});
    if(grid)grid.visible=false;
    lab.background=new T.Color(0xe4eeef);
    renderer.setDrawingBufferSize(canvas.width,canvas.height,1);
    renderer.shadowMap.enabled=true;
    renderer.shadowMap.needsUpdate=true;
    renderer.render(lab,orth);
    canvas.getContext('2d').drawImage(renderer.domElement,0,0);
  }finally{
    renderer.setDrawingBufferSize(size.x,size.y,ratio);
    renderer.shadowMap.enabled=enabled;
    renderer.shadowMap.needsUpdate=true;
    lab.background=bg;if(grid)grid.visible=true;
    twin.show();
  }
  const labels=[['双屏工位',.8,5.09],['白板',1.81,6.28],['工具台',3.45,6.23],['双开门',5.13,5.7],
    ['打印机',4.78,2.89],['中岛',2.25,2.14],['木柜',.44,1.48],['传送线',4,.67]];
  for(const [name,x,y] of labels){
    const label=document.createElement('span');label.textContent=name;
    label.className='v2Label';place(label,[x,y]);plan.appendChild(label);
  }
  const mark=document.getElementById('v2Dot'),readout=document.getElementById('v2Readout');
  return q=>{
    mark.hidden=true;
    if(!q){readout.textContent='暂无同周期位姿';return}
    const [x,y,,a]=v2Pose(q,twin.report);
    const [u,v]=uv([x,y]);
    const inside=u>0&&u<100&&v>0&&v<100;
    mark.hidden=!inside;
    if(inside){
      place(mark,[x,y]);
      mark.style.transform='translate(-50%,-50%) rotate('+(-a)+'rad)';
    }
    readout.textContent=(inside?'':'图外 · ')+'X '+x.toFixed(2)+'　Y '+y.toFixed(2)+' m　'+T.MathUtils.radToDeg(a).toFixed(1)+'°';
  };
}
