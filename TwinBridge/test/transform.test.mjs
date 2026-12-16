import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {Projection,initialAnchor,readAnchor,OFFSET,wrap} from '../transform.mjs';
import {nearestRoute} from '../web/distance.js';
const origin={x:0,y:0,z:0,yaw:0},R=Math.PI/180;
function expect(a,b,eps=1e-7){assert.ok(Math.abs(a-b)<eps,a+' vs '+b)}
function row(t,yaw=0,x=0,y=0,z=0){
  return ['O',t,x+OFFSET*Math.cos(yaw),y+OFFSET*Math.sin(yaw),z,yaw,35]
}
test('virtual ENU start, 29.5 cm correction, delta height',()=>{
 const f=new Projection({x:14,y:45,z:.01,yaw:Math.PI/2});
 f.project(row(1,0,5,4,2));const p=f.project(row(1.4,0,6,4,2.2));
 expect(p.x,14);expect(p.y,46);expect(p.z,.21);expect(p.yaw,Math.PI/2);
});
test('rotation in place and crossing the ±180° seam',()=>{
 const f=new Projection(origin);
 f.project(row(1,177*R));let p=f.project(row(1.2,-171*R));
 expect(p.x,0);expect(p.y,0);expect(p.yaw,12*R);
 p=f.project(row(1.6,-81*R));expect(p.x,0);expect(p.y,0);expect(p.yaw,102*R)
});
test('left and right signs at arbitrary initial yaw',()=>{
 const f=new Projection(origin);
 f.project(row(1,0.65));const p=f.project(row(1.5,0.65-Math.PI/2,-Math.sin(.65),Math.cos(.65)));
 expect(p.x,0);expect(p.y,1);expect(p.yaw,-Math.PI/2);
});
test('malformed, stale, reversed, jump and gap are rejected',()=>{
 for(const bad of [row(1),row(.8),row(4),row(1.1,0,2),row(1.1,Math.PI),row(1.1,NaN),[...row(1.1).slice(0,6),701]]){
  const f=new Projection(origin);f.project(row(1));assert.throws(()=>f.project(bad))
 }
});
test('accept full anchors only within campus bounds',()=>{
 const b={min_e:-10,max_e:10,min_n:-10,max_n:10};
 for(const v of ['e=3','e=NaN&n=0&u=0&deg=0','e=30&n=0&u=0&deg=0','e=0&n=&u=0&deg=0'])assert.throws(()=>readAnchor(new URLSearchParams(v),origin,b));
 expect(readAnchor(new URLSearchParams('e=2&n=3&u=0&deg=90'),origin,b).yaw,Math.PI/2);
});
test('synthetic replay: initial arc heading, right turn, return, final displacement',()=>{
 const nav=JSON.parse(readFileSync('web/blender_tsinghua_harbor/campus_manifest.json')).navigation;
 const a=initialAnchor(nav),f=new Projection(a);
 const points=JSON.parse(readFileSync('data/demo.json')).map(r=>f.project(r));
 expect(points[0].x,a.x);expect(points[0].y,a.y);expect(points[0].yaw,a.yaw);
 const at=t=>points.find(p=>p.stamp-points[0].stamp>=t);
 expect(wrap(at(7.3).yaw-a.yaw)/R,-94,1);expect(at(12.5).delta_yaw/R,-14,1);
 expect(Math.hypot(points.at(-1).x-a.x,points.at(-1).y-a.y),1.633,.012);
});
test('horizontal route difference, end clamp and wrong level',()=>{
 const path=[origin,{x:4,y:0,z:0}];
 expect(nearestRoute({x:2,y:-2,z:0},path).dist,2);expect(nearestRoute({x:7,y:4,z:0},path).dist,5);
 assert.equal(nearestRoute({x:1,y:0,z:8},path),null)
});
test('W_T_O composes with leveled body coordinates and stays fixed',()=>{
  const f=new Projection({x:5,y:42,z:1,yaw:1.97});
  const a=f.project(row(100,-2.4,3,9,1));
  const b=f.project(row(100.5,-1.9,4,8,1.2));
  const t=b.W_T_O;
  assert.deepEqual(a.W_T_O,t);
  expect(t.x+4*Math.cos(t.yaw)-8*Math.sin(t.yaw),b.x);
  expect(t.y+4*Math.sin(t.yaw)+8*Math.cos(t.yaw),b.y);
  expect(t.z+1.2,b.z);expect(wrap(t.yaw-1.9),b.yaw);
});

import {labAnchor,LiveReferences} from '../transform.mjs';
import {floorFrame} from '../web/lab.js';
const nav=JSON.parse(readFileSync('web/blender_tsinghua_harbor/campus_manifest.json')).navigation;
const prior={epoch:'first',old_anchor:initialAnchor(nav),old_transform:{x:10,y:38,z:.2,yaw:1.37}};
test('indoor drawing matches original floor, desk aisle and doorway ENU',()=>{
 const frame=floorFrame(nav.waypoints_m);
 for(const [key,x,y] of [['lab',84,21.7],['desks',89,21.7],['suite door',96.3,20]]){
   const [e,n]=frame.enu(x,y);
   const [u,v]=frame.local(e,n);
   expect(e,nav.waypoints_m[key][0]);expect(n,nav.waypoints_m[key][1]);
   expect(u,x);expect(v,y);
 }
 expect(labAnchor(nav).z,8.845);
});
test('migrating the old reference translates to 3F without rotating the relative track',()=>{
 const lab=labAnchor(nav),refs=new LiveReferences(lab,prior);
 const ref=refs.begin(prior.epoch,null,null);
 const old=new Projection(prior.old_anchor,prior.old_transform),next=new Projection(ref.anchor,ref.transform);
 for(const sample of [row(1,2.94,-.65,-.3,.03),row(1.1,3.11,-.66,-.28,.04)]){
   const p=old.project(sample),q=next.project(sample);
   for (const k of ['x','y','z'])expect(q[k]-p[k],lab[k]-prior.old_anchor[k]);
   expect(q.yaw,p.yaw);expect(q.delta_yaw,p.delta_yaw);
 }
});
test('reload retains world pose while a different FAST-LIO epoch drops the previous transform',()=>{
 const lab=labAnchor(nav),refs=new LiveReferences(lab,prior);
 const ref=refs.begin('second',null,null);
 assert.equal(ref.transform,null);
 const a=new Projection(ref.anchor);ref.transform=a.project(row(1,.03)).W_T_O;
 const p=a.project(row(1.5,.4,1));
 const same=refs.begin('second',null,null);
 const q=new Projection(same.anchor,same.transform).project(row(1.5,.4,1));
 for (const k of ['x','y','z','yaw'])expect(q[k],p[k]);
 assert.ok(Math.abs(p.x-lab.x)>.9);
 const custom=refs.begin('second','abc',origin);custom.transform={x:1,y:2,z:3,yaw:0};
 assert.equal(refs.begin('second','abc',origin).transform.x,1);
 assert.equal(refs.begin('third','abc',origin).transform,null);
 assert.equal(refs.begin('third',null,null).transform,null);
});
