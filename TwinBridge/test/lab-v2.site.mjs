import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {localPose,v2Pose} from '../web/scene-math.js';

const read=p=>readFileSync(new URL('../web/'+p,import.meta.url));
const report=JSON.parse(read('lab-v2/alignment.json'));
const ref=JSON.parse(read('measured/r003/report.json'));
function approx(a,b){assert.ok(Math.abs(a-b)<1e-7,a+' vs '+b)}
test('V2 asset has no external video frames or archived robot and is bound to R003',()=>{
  const glb=read('lab-v2/lab.glb');
  assert.equal(createHash('sha256').update(glb).digest('hex'),report.glb_sha256);
  assert.equal(report.reference_sha256,ref.glb_sha256);
  const doc=JSON.parse(glb.subarray(20,20+glb.readUInt32LE(12)));
  assert.equal(doc.images,undefined);
  assert.equal(doc.nodes.length,20);
  assert.ok(doc.nodes.every(x=>!x.name.includes('Dog')));
  assert.ok(report.local_preview&&report.registration.accepted&&report.holdout.registration.accepted);
  assert.ok(!report.enu_verified&&!report.control&&report.shadow);
  assert.ok(report.holdout.delta_xy_m<.15&&report.holdout.delta_yaw_deg<3);
});
test('V2 pose agrees with the Blender snapshot and is invertible',()=>{
  const q=v2Pose(ref.last_body,report);
  q.forEach((n,i)=>approx(n,report.last_body_v2[i]));
  v2Pose(q,{v2_from_lab:report.lab_from_v2}).forEach((n,i)=>approx(n,ref.last_body[i]));
});
