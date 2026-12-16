// A local scan is a time-stamped observation, never a navigation or collision map.
import * as THREE from 'three';

import {validateScan} from './scene-math.js';

export function createScan(scan,pose,map,latLng,scene){
  validateScan(scan,pose);
  const {xyz,floor_mm}=scan;
  const F=pose.model_from_odom;
  const fixed=F&&{x:F[0][3],y:F[1][3],z:pose.anchor.z,yaw:0};
  const positions=[],colors=[];
  const color=new THREE.Color();
  for(let i=0;i<xyz.length;i+=3){
    const u=xyz[i]/1000,v=xyz[i+1]/1000,w=xyz[i+2]/1000;
    const rotate=r=>F[r][0]*u+F[r][1]*v+F[r][2]*w;
    const z=F?rotate(2)+F[2][3]-fixed.z:w-floor_mm/1000;
    if(z<-.12||z>2.3)continue;
    positions.push(F?rotate(0):u,z,F?-rotate(1):-v);
    color.set(z<.12?0x36556a:z<.75?0x3bd1bc:z<1.5?0x84e2fa:0xffce86);
    colors.push(color.r,color.g,color.b);
  }
  if(!positions.length)throw Error('未找到当前高度范围内的点。');
  const group=new THREE.Group();
  const g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));
  g.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));
  const points=new THREE.Points(g,new THREE.PointsMaterial({size:.045,vertexColors:true,toneMapped:false}));
  const grid=new THREE.GridHelper(24,24,0x32546a,0x243e50);
  grid.position.y=-.02;
  group.add(points,grid);
  group.visible=false;
  scene?.add(group);
  const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
  const date=new Date(scan.last*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false});
  let layer,bounds,transform;
  function project(t){
    group.position.set(t.x,t.z,-t.y);
    group.rotation.y=t.yaw;
    const c=Math.cos(t.yaw),s=Math.sin(t.yaw);
    const xy=[];
    let left=Infinity,right=-Infinity,top=-Infinity,bottom=Infinity;
    for(let i=0;i<positions.length;i+=3){
      const h=positions[i+1];
      if(h<.12)continue;
      const x=positions[i],y=-positions[i+2],e=c*x-s*y,n=s*x+c*y;
      xy.push(e,n,h);
      left=Math.min(left,e);right=Math.max(right,e);bottom=Math.min(bottom,n);top=Math.max(top,n);
    }
    if(!xy.length||Math.max(right-left,top-bottom)>120)throw Error('点云范围异常，无法预览。');
    left=Math.floor(left)-1;right=Math.ceil(right)+1;top=Math.ceil(top)+1;bottom=Math.floor(bottom)-1;
    const scale=Math.min(100,Math.floor(2048/Math.max(right-left,top-bottom)));
    canvas.width=(right-left)*scale;canvas.height=(top-bottom)*scale;
    ctx.fillStyle='#203c4c';
    for(let i=0;i<canvas.width;i+=scale)ctx.fillRect(i,0,1,canvas.height);
    for(let i=0;i<canvas.height;i+=scale)ctx.fillRect(0,i,canvas.width,1);
    const r=Math.max(2,.033*scale);
    for(let i=0;i<xy.length;i+=3){
      const h=xy[i+2];
      ctx.fillStyle=h<.75?'#3bd1bcbb':h<1.5?'#84e2fabb':'#ffce86bb';
      ctx.fillRect((xy[i]-left)*scale-r,(top-xy[i+1])*scale-r,2*r,2*r);
    }
    bounds=[[left,bottom],[right,top]].map(([x,y])=>({x,y}));
    transform=t;
    layer?.remove();
    layer=L.imageOverlay(canvas.toDataURL(),geoBounds(t),{interactive:false,pane:'tilePane'}).addTo(map);
  }
  function geoBounds(t){
    return bounds.map(({x,y})=>latLng({x:x+t.x,y:y+t.y}));
  }
  function update(p){
    const t=fixed||p.W_T_O;
    // A re-alignment changes the view transform only. The 29.5 cm lever arm
    // belongs to the body track, not to registered world points.
    if(!transform||t.yaw!==transform.yaw)project(t);
    else if(t.x!==transform.x||t.y!==transform.y||t.z!==transform.z){
      transform=t;group.position.set(t.x,t.z,-t.y);layer.setBounds(geoBounds(t));
    }
  }
  function dispose(){
    layer?.remove();
    group.removeFromParent();
    for(const obj of [points,grid]){obj.geometry.dispose();obj.material.dispose()}
  }
  function fit(){
    map.fitBounds(layer.getBounds(),{padding:[16,55],maxZoom:23,animate:false});
  }
  try{
    update(pose);
    fit();
  }catch(err){dispose();throw err}
  return {group,update,dispose,fit,date,count:scan.points};
}
