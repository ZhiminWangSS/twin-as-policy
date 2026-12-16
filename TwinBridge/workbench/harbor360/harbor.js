// Adapter for harbor_360_v1. Preserve the original ENU coordinates and node IDs.
import {hashes,revision} from './hashes.js';
export const MODEL=hashes['scene_web.glb'];
export const REVISION=revision.slice(0,7);
export const asset=name=>new URL(name,import.meta.url).href;
export async function loadHarbor(){
  const files=Object.fromEntries(await Promise.all(Object.entries(hashes).map(async ([name,hash])=>{
    const res=await fetch(asset(name),{cache:'no-store'});
    if(!res.ok)throw Error('场景文件缺失 '+name);
    const b=await res.arrayBuffer();
    const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('');
    if(digest!==hash)throw Error('场景文件版本不一致 '+name);
    return [name,name.endsWith('.json')?JSON.parse(new TextDecoder().decode(b)):b];
  })));
  const grid=files['navigation.json'];
  if(grid.glb!==MODEL||grid.commit!==revision||grid.frame!=='harbor_360_v1'||grid.manifest!==hashes['campus_manifest.json']||
    grid.campus!==hashes['traversability_grid.json']||grid.simulationOnly!==true||grid.floor!=='3F')throw Error('三楼规划图与模型版本不一致');
  const manifest=adapt(files['campus_manifest.json'],grid);
  const travMeta=files['traversability_grid.json'];
  if(travMeta.width!==706||travMeta.height!==706||travMeta.resolution_m!==1)throw Error('园区网格无效');
  return {manifest,travMeta,grid,model:files['scene_web.glb']};
}
export function adapt(m,grid){
  const c=m.calibration, w=m.waypoints_m, T=grid.matrix;
  if(m.schema!=='harbor_360_v1.round1'||m.axes.join()!=='east,north,up'||m.units!=='metre'||
    m.directed||w.lab[2]!==T[2][3]||!m.edges.every(e=>w[e.source]&&w[e.target]&&e.length_m>0))throw Error('场景坐标或路网无效');
  const pos=(x,y,z)=>[T[0][0]*x+T[0][1]*y+T[0][3],T[1][0]*x+T[1][1]*y+T[1][3],z];
  // Horizontal FOV, pitch and architectural positions in the published scene_views.py.
  const camera=(x,y,z,az,hf,pitch=0)=>{
    const r=Math.PI/180;
    return {eye:pos(x,y,z),target:pos(x+Math.cos(az*r),y+Math.sin(az*r),z+Math.tan(pitch*r)),lens_mm:18/Math.tan(hf*r/2)};
  };
  return {...m,frame:{calibration:c,origin_pixel_z18:c.origin_px,ortho:{center_m:c.ortho_center_m,width_m:m.cameras.ortho_amap.width_m}},
    navigation:{waypoints_m:w,edges:m.edges.map(e=>({...e,start:e.source,end:e.target})),
      walkthrough:m.walkthrough.map(e=>({node:e.node,video_s:e.t_s})),planned_path:m.planned_path},
    cameras:{...m.cameras,indoor_lab:camera(9.24,18.64,11,180,95),lab_entry:camera(11.99,23.83,11,174,89),
      indoor_corridor:camera(15.51,22.7,11,-98,94),lift_hall:camera(16.55,0,1.97,0,94),
      indoor_lobby:camera(5.18,-7.96,2,46,106,7)}};
}
export function sectionNode(name){
  return /^(L0[123] |Atrium |West |LiftCar$|0[67] |02 • (科研楼|Atrium|South court|Entry canopy|Roof connector)|Skin • (科研楼|West return|Research lettering|Roof details))/.test(name);
}
// Keep the live *relative* odometry, explicitly labelling the new launch point a room prior.
// Never project an old measured registration or a user-entered world coordinate onto another scene.
export function prior(m) {
  const [x,y,z]=m.navigation.waypoints_m.lab,[a,b]=m.navigation.waypoints_m.lab_inside;
  return {x,y,z,yaw:Math.atan2(b-y,a-x)};
}
export function roomOnly(row,m) {
  if(row.anchor_type!=='room_prior')return row;
  const a=row.anchor,t=prior(m);
  if(!a||![a.x,a.y,a.z,a.yaw].every(Number.isFinite))throw Error('房间参考点缺失');
  const d=t.yaw-a.yaw,c=Math.cos(d),s=Math.sin(d);
  const transform=p=>({...p,x:t.x+c*(p.x-a.x)-s*(p.y-a.y),y:t.y+s*(p.x-a.x)+c*(p.y-a.y),
    z:t.z+p.z-a.z,yaw:Math.atan2(Math.sin(p.yaw+d),Math.cos(p.yaw+d))});
  const q=transform(row);
  if(row.W_T_O)q.W_T_O=transform(row.W_T_O);
  return {...q,anchor:t,heading_verified:false,position_verified:false};
}
