import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../web/vendor/three.js';
import {campusSection} from '../web/section.js';
import {labStance,validateScan} from '../web/scene-math.js';
import {buildSurvey,closest,localBody,ply} from '../survey-core.mjs';

function sectionFixture(){
  const camera=new T.PerspectiveCamera();
  camera.position.set(0,10,3);
  const root=new T.Group(),building=new T.Group(),pick=[];
  building.userData.name='科研楼 • north bar and east return';
  const material=new T.MeshBasicMaterial();
  const wall=new T.Mesh(new T.BoxGeometry(2,4,.12),material);
  wall.position.set(0,9,1);
  building.add(wall);
  root.add(building);
  const section=campusSection({buildings:[{name:'科研楼 • 主体',footprint_m:[[-1,-1],[-1,1],[1,1],[1,-1]]}]},camera,pick);
  section.register(root);
  const view=(mode='close',manual='auto',pose={x:0,y:0,z:8.845})=>section.update(pose,mode,manual,null,null,.1);
  return {section,camera,material,wall,view};
}
test('indoor clipping, full building, FPV and explicit overrides',()=>{
  const {view,wall,material}=sectionFixture();
  assert.ok(view());assert.equal(wall.material.clippingPlanes[0].constant,11.945);
  assert.notEqual(wall.material,material);assert.equal(material.clippingPlanes,null);
  for(const mode of ['building','orbit','fpv']){
    assert.equal(view(mode),false);
    assert.equal(wall.material.clippingPlanes,null);
  }
  assert.ok(view('orbit','on'));assert.equal(view('fpv','on'),false);
  assert.equal(view('top','off'),false);
  assert.equal(view('close','auto',{x:4,y:4,z:0}),false);
  assert.ok(view('close','auto',{x:.1,y:.1,z:0}));
});
test('line of sight fades occluders, ignores them for picking and restores opacity',()=>{
  const {section,camera,wall,view}=sectionFixture();
  const hit={object:wall,point:new T.Vector3(0,9,1)};
  view();assert.ok(wall.material.opacity<.5);assert.equal(section.pickable(hit),false);
  assert.equal(section.visibleHit({...hit,point:new T.Vector3(0,14,1)}),false);
  camera.position.set(0,10,-3);
  for(let i=0;i<10;i++)view();
  assert.equal(wall.material.opacity,1);assert.equal(wall.material.depthWrite,true);
  assert.equal(section.pickable(hit),true);
  camera.position.set(0,10,3);view();view('fpv');assert.equal(wall.material.opacity,1);
});
test('low posture visualization never changes telemetry or the manual frame',()=>{
  const p=Object.freeze({source:'live',anchor_type:'room_prior',z:8.635});
  const anchor={z:8.845},s=labStance(p,anchor);
  assert.equal(s.floor,anchor.z);assert.ok(s.estimated&&Math.abs(s.feet[2]+.105)<1e-6);
  assert.equal(p.z,8.635);
  for(const q of [{...p,source:'replay'},{...p,anchor_type:'manual'},{...p,z:7.8}]){
    const v=labStance(q,anchor);assert.equal(v.floor,q.z);assert.equal(v.feet,null);
  }
});
const meta={epoch:'one',floor:-.43};
const poses=Array.from({length:12},(_,idx)=>({stamp:100+idx/10,odom_epoch:'one',shadow:true,source:'live',
  seq:idx+1,W_T_O:{x:5,y:7,z:8,yaw:Math.PI/2},x:5,y:8,z:8,yaw:Math.PI/2}));
const sample=Array.from({length:120},(_,i)=>[1800+60*(i%12),60*Math.floor(i/12),-420]).flat();
const scans=poses.map(p=>[p.stamp,[...sample,...sample]]);
test('body inversion, bounded pairing, voxelization and PLY units',()=>{
  const p=localBody(poses[0]);assert.ok(Math.abs(p.x-1)<1e-8&&Math.abs(p.y)<1e-8);
  assert.equal(closest(poses,99.9),undefined);assert.equal(closest(poses,99.92),poses[0]);
  const {summary,xyz}=buildSurvey(meta,scans,poses);
  assert.equal(summary.points,120);assert.equal(summary.paired,12);
  assert.equal(summary.floor_mm,-420);assert.equal(summary.max_skew_ms,0);
  assert.match(ply(xyz),/element vertex 120[\s\S]*end_header\n1.8 0 -0.42/);
  validateScan({...summary,xyz},poses[0]);
  assert.throws(()=>validateScan({...summary,xyz}, {...poses[0],source:'replay'}));
  assert.throws(()=>validateScan({...summary,xyz,epoch:'old'},poses[0]));
  assert.throws(()=>validateScan({...summary,xyz:[0,1]},poses[0]));
});
test('reject mixed epochs, repeated scans, unsynchronized scans and stale streams',()=>{
  assert.throws(()=>buildSurvey({...meta,epoch:'old'},scans,poses));
  assert.throws(()=>buildSurvey(meta,[scans[0],...scans],poses));
  assert.throws(()=>buildSurvey(meta,scans.map(([t,x])=>[t+.04,x]),poses));
  assert.throws(()=>buildSurvey(meta,scans,[]));
});
