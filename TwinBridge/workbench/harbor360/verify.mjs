import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {createHash} from 'node:crypto';
import {hashes} from './stage/hashes.js';
import {FloorGrid} from './stage/floor-grid.js';
import {campusRouting} from './stage/campus-routing.js';
import {adapt,prior,roomOnly,MODEL} from './stage/harbor.js';
const file=f=>JSON.parse(read('stage/'+f+'.json'));
const g=file('navigation'),m=adapt(file('campus_manifest'),g),grid=new FloorGrid(g,MODEL),meta=file('traversability_grid');
const h=bytes=>createHash('sha256').update(bytes).digest('hex');
for (const [name,hash] of Object.entries(hashes)) for(const dir of ['stage','../site/scenes/harbor_360_v1','../TwinBridge/web/harbor_360_v1'])assert.equal(h(read(dir+'/'+name)),hash);
const r=campusRouting(m,meta,grid,()=>false);
const names=Object.keys(m.waypoints_m);
assert.equal(names.length,253);assert.equal(m.edges.length,263);
let maxErr=0;
for (const k of names) {
 const [x,y]=m.waypoints_m[k],w=r.gcjToEnu(...r.enuToGcj(x,y));
 maxErr=Math.max(maxErr,Math.hypot(w[0]-x,w[1]-y));
 assert(r.enuToGrid(x,y).every(i=>i>=0&&i<706));
}
assert(maxErr<.001);
assert.deepEqual(r.enuToGcj(0,0).map(x=>x.toFixed(5)),['113.94710','22.55300']);
const full=r.waypoint('lab');
const paths={};
for (const [a,b] of [['lab','hall3'],['lab','landing3'],['lab','windows'],['lab','side_room'],['lab','desks'],['lab','office'],['lab','gallery'],['lab','bridge'],['walkway','north2'],['plaza_axis','north2'],['lab','north2'],['north2','lab']]) {
 const route=r.planAnyPointToAnyPoint(r.waypoint(a),r.waypoint(b));
 assert(route.length>=2,a+' '+b);
 const lens=route.slice(1).map((q,i)=>{
   const p=route[i];
   if(!route.some(p=>p.node==='car3'))assert((p.z>9?grid:r.campusGrid).visible(p,q),a+' '+b+' '+i);
   else if(q.node&&p.node)assert(m.edges.some(e=>e.mode!=='stair'&&[e.target,e.source].includes(q.node)&&[e.target,e.source].includes(p.node)));
   return Math.hypot(p.x-q.x,p.y-q.y,p.z-q.z);
 });
 paths[a+' -> '+b]=+lens.reduce((a,b)=>a+b).toFixed(2);
}
for(const goal of ['car3','sill3','stair_head','landing2']) assert.equal(r.planAnyPointToAnyPoint(full,r.waypoint(goal)).length,0);
const t=prior(m),origin={x:39,y:71,z:8.845,yaw:.04};
const row={...origin,anchor_type:'room_prior',anchor:origin,W_T_O:origin};
const q=roomOnly(row,m);assert(Math.hypot(q.x-t.x,q.y-t.y,q.z-t.z,q.yaw-t.yaw)<1e-6);
const q2=roomOnly({...row,x:row.x+1},m);assert(Math.abs(Math.hypot(q.x-q2.x,q.y-q2.y)-1)<1e-6);
const manual={...row,anchor_type:'manual'};assert.equal(roomOnly(manual,m),manual);assert(!q.position_verified&&!q.heading_verified);
console.log({maxErr,paths});
