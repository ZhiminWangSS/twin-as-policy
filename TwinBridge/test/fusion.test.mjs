import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {validMatch,snapshot,registeredPose,reference} from '../web/fusion.js';
import {floorFrame} from '../web/lab.js';

const load=p=>readFileSync(new URL('../web/'+p,import.meta.url));
import {match} from './fixture.mjs';
const m=match(),digest=m.glb_sha256;
const almost=(x,y,tol=1e-7)=>assert.ok(Math.abs(x-y)<tol,x+' vs '+y);
test('synthetic match, ambiguity and model digest checks',()=>{
  assert.ok(validMatch(m,digest));assert.ok(!validMatch(m,'other'));
  const holdout={...m.latest,direct:{...m.latest.direct,margin:0}};
  for(const changes of [{control:true},{accepted:false},{epoch:'x'},{first:m.latest},{shadow:false},
    {repeat:{distance_m:.151,angle_deg:0}},{latest:{...m.latest,pose:[10,0,0,0]}},{latest:holdout}]){
    assert.ok(!validMatch({...m,...changes},digest));
  }
});
function sample(theta){
  const [x,y,z,yaw]=m.latest.body_odom,c=Math.cos(theta),s=Math.sin(theta);
  const t={x:51.25,y:36.1,z:8.72,yaw:theta};
  return {source:'live',frame:'ENU',anchor_type:'room_prior',shadow:true,offset_m:.295,odom_epoch:m.epoch,
    x:c*x-s*y+t.x,y:s*x+c*y+t.y,z:z+t.z,yaw:yaw+t.yaw,W_T_O:t,stamp:m.latest.stamp,age_onboard_ms:40};
}
test('undo arbitrary base and vision offsets and project the same corrected body exactly once',()=>{
  const snap=snapshot(m);
  for(const a of [-3.14,-2.1,0,.4,1.8,Math.PI]){
    const p=registeredPose(sample(a),m);
    for(const k of ['x','y','yaw','z','bodyZ'])almost(p[k],snap[k]);
    almost(p.z,reference(m).z);almost(p.delta_yaw,0);
    assert.equal(p.anchor_type,'fusion');assert.equal(p.heading_verified,false);
  }
});
test('neither stale nor mismatched live, manual or replay packets get a fusion pose',()=>{
  for(const change of [{source:'replay'},{source:'match'},{shadow:false},{frame:'local'},{offset_m:0},{stamp:0},
    {age_onboard_ms:660},{odom_epoch:'x'},{anchor_type:'manual'},{x:Infinity},{W_T_O:null}]){
      assert.equal(registeredPose({...sample(1),...change},m),null);
  }
});
test('merged Blender room and Leaflet plan share floor and door coordinates',()=>{
  const frame=floorFrame(JSON.parse(load('blender_tsinghua_harbor/campus_manifest.json')).navigation.waypoints_m);
  for(const [x,y] of [[0,0],[5.29,5.671],[10.805,5.671],m.latest.pose_v2]){
    const q=frame.enu(84.12+x,14.329+y);
    for(let i=0;i<2;i++){
      const r=m.model_enu_from_v2[i];almost(q[i],r[0]*x+r[1]*y+r[3],.001);
    }
  }
});
