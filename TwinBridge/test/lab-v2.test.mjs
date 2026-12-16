import test from 'node:test';
import assert from 'node:assert/strict';
import {localPose,v2Pose} from '../web/scene-math.js';
import {spec} from './fixture.mjs';
const ref={epoch:'test',frame:'lab_metric',shadow:true,local_from_odom:spec.matrix,last_body:[.1,.7,.4,.8]};
const report={v2_from_lab:[[0,-1,0,3],[1,0,0,4],[0,0,1,0],[0,0,0,1]],
              lab_from_v2:[[0,1,0,-4],[-1,0,0,3],[0,0,1,0],[0,0,0,1]],last_body_v2:[2.3,4.1,.4,.8+Math.PI/2]};
function approx(a,b){assert.ok(Math.abs(a-b)<1e-7,a+' vs '+b)}
test('V2 pose agrees with a known transform and is invertible',()=>{
  const q=v2Pose(ref.last_body,report);
  q.forEach((n,i)=>approx(n,report.last_body_v2[i]));
  v2Pose(q,{v2_from_lab:report.lab_from_v2}).forEach((n,i)=>approx(n,ref.last_body[i]));
});
test('campus translation and yaw cancel exactly, including near the angle wrap',()=>{
  const sample={shadow:true,source:'live',odom_epoch:ref.epoch,age_onboard_ms:50};
  for(const yaw of [0,-3.12,3.14,1.56]){
    const t={x:54,y:40,z:9,yaw};
    const q=localPose({...sample,W_T_O:t,x:54+.6*Math.cos(yaw),y:40+.6*Math.sin(yaw),z:9,yaw},ref);
    const f=ref.local_from_odom;
    q.slice(0,3).forEach((n,i)=>approx(n,.6*f[i][0]+f[i][3]));
    approx(q[3],Math.atan2(f[1][0],f[0][0]));
  }
});
test('no replay, stale, missing or mismatched epochs can put a live robot in V2',()=>{
  const p={shadow:true,source:'live',odom_epoch:ref.epoch,age_onboard_ms:1,x:0,y:0,z:0,yaw:0,W_T_O:{x:0,y:0,z:0,yaw:0}};
  for(const err of [{shadow:false},{odom_epoch:'other'},{odom_epoch:null},{source:'replay'},{age_onboard_ms:651},{yaw:NaN},{W_T_O:null}]){
    assert.equal(localPose({...p,...err},ref),null);
  }
  assert.equal(localPose(p,{...ref,frame:'ENU'}),null);
});
