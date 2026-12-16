import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {CAMPUS,NAV,MODEL,BLEND,REFERENCE,GRID,verifyMap,checkProjection} from '../web/official.js';
import {validMatch} from '../web/fusion.js';
import {Shadow} from '../pilot/shadow.mjs';
const bytes=p=>readFileSync(new URL('../'+p,import.meta.url));
const json=p=>JSON.parse(bytes(p)), hash=p=>createHash('sha256').update(bytes(p)).digest('hex');
import {match,spec,floor} from './fixture.mjs';
const m=match();
const waypoints=json('web/blender_tsinghua_harbor/campus_manifest.json').navigation.waypoints_m;
const wp=k=>{const [x,y]=waypoints[k];return {x,y,yaw:0}};
test('upstream L03 mesh, source and 3F raster are an exact set',()=>{
  assert.equal(hash('../blender_tsinghua_harbor/tsinghua_info_harbor.blend'),BLEND);
  verifyMap(spec,hash('web/'+CAMPUS),hash('web/'+NAV));
  const b=bytes('web/'+CAMPUS),doc=JSON.parse(b.subarray(20,20+b.readUInt32LE(12)));
  const lab=doc.nodes.find(n=>n.name==='L03 • lab suite and corridor');
  assert.equal(doc.meshes[lab.mesh].primitives.reduce((n,p)=>n+doc.accessors[p.indices].count/3,0),117760);
  assert.equal(doc.nodes.length,38);
  assert.ok(!doc.nodes.some(n=>/Fusion_|Go2|route/i.test(n.name)));
  assert.throws(()=>verifyMap(spec,REFERENCE,GRID));
  assert.throws(()=>verifyMap(spec,MODEL,''));
  assert.throws(()=>verifyMap({...spec,simulationOnly:false},MODEL,GRID));
});
test('registration belongs to a different model, restricted to its common ENU frame',()=>{
  assert.equal(json('scene/geometry.json').glb_sha256,MODEL);
  assert.equal(spec.reference,REFERENCE);
  assert.equal(validMatch(m,MODEL),false);
  assert.equal(validMatch(m,REFERENCE),true);
  checkProjection(spec,m);
  assert.throws(()=>checkProjection(spec,{...m,glb_sha256:MODEL}));
  assert.throws(()=>checkProjection({...spec,matrix:[]},m));
});
test('campus landmarks are connected through the updated corridor',()=>{
  const s=new Shadow({m},spec,MODEL);
  for(const goal of ['desks','vestibule','suite door','corridor','lift landing','gallery']){
    const a=s.map.plan(wp('lab'),wp(goal));
    assert.ok(a.length>0&&!a.modelOnly);
    assert.ok(a.path.slice(1).every((p,i)=>s.map.visible(a.path[i],p,true)));
  }
});
test('a conflicting projection stays put, only a separate simulator pose is offered',()=>{
  const {x,y}=floor.world(2.84,5.12),yaw=0;
  const p=Object.freeze({x,y,yaw}),s=new Shadow({p,m},spec,MODEL);
  const goal=wp('vestibule');
  assert.equal(s.map.base[s.map.index(p)],3);
  assert.throws(()=>s.map.plan(p,goal));
  s.calculate(p,goal,0);
  assert.deepEqual(s.plan.projectedFrom,p);
  assert.ok(s.plan.modelOnly && s.plan.gap>.12 && s.plan.gap<.14);
  assert.equal(s.plan.originKind,'model');
  assert.ok(s.plan.points.every(q=>s.map.open(s.map.index(q),false)));
  assert.equal(s.modelOrigin(wp('lab')),null);
  assert.equal(s.modelOrigin(s.map.point(s.map.base.indexOf(1))),null);
  assert.equal(s.modelOrigin({x:-1e5,y:-1e5}),null);
});
