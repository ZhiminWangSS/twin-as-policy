import test from 'node:test';
import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
import {Telemetry,bodyCloud,registration} from '../telemetry.mjs';
import {match} from './fixture.mjs';

const pose={x:1,y:2,z:3,yaw:Math.PI/2,stamp:10,latency:28};
test('point cloud uses forward, left, up and a single paired sensor origin',()=>{
  const q=bodyCloud([10.023,[1000,3500,2800,500,2000,3500,21000,0,0]],[pose]);
  assert.deepEqual(q.xyz,[1500,0,-200,0,500,500]);
  assert.equal(q.skew_ms,23);
  for(const row of [[10.2,[1,2,3]],[10,[1,2,NaN]],[10,[1,2]]])assert.equal(bodyCloud(row,[pose]),null);
});
test('telemetry reuses a same-epoch registration but never claims absolute verification',()=>{
  const m=match(),[x,y,z,yaw]=m.latest.body_odom;
  const p={x,y,z,yaw,latency:20,stamp:m.latest.stamp};
  assert.equal(registration(p,'old',m),null);
  const out=registration(p,m.epoch,m);
  assert.ok(Math.abs(out.x-m.latest.pose[0])<1e-6);
  assert.equal(out.position_verified,false);
  assert.equal(out.heading_verified,false);
});
test('subscribers share one worker, stale frames vanish and old epochs cannot leak',t=>{
  let time=100,calls=0,emit,closed=0;
  const health={currentEpoch:'a',calibration:'previous',remote_state:'FAULT'};
  const d=new Telemetry('.',cb=>{calls++;emit=cb;return {close:()=>closed++}},()=>health,()=>time);
  t.after(()=>d.stop());
  const a=new EventEmitter(),b=new EventEmitter();
  d.input(pose,'a');assert.equal(calls,0);
  d.connect(a);d.connect(b);assert.equal(calls,1);
  emit({epoch:'a'});emit([10,[1000,3000,3000]]);
  assert.deepEqual(d.snapshot().cloud.xyz,[1000,0,0]);
  assert.equal(d.snapshot().registration,null);
  assert.equal(d.snapshot().remote,'FAULT');
  time+=500;assert.equal(d.snapshot().cloud,null);assert.equal(d.snapshot().online,false);
  health.currentEpoch='b';d.input(pose,'b');assert.equal(d.snapshot().cloud,null);
  a.emit('close');assert.equal(closed,0);b.emit('close');assert.equal(closed,1);
});
