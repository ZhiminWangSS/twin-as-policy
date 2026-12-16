import {test} from 'node:test';
import assert from 'node:assert/strict';
import {floor,match,spec} from './fixture.mjs';
import {Safety,relative,endpoint,clearance,envelope} from '../pilot/safety.mjs';
import {Control} from '../pilot/controller.mjs';
const m=match(spec.glb);
const [east,north]=m.latest.pose;
const grid={mm:[[Math.round((east-1)*1000),Math.round(north*1000)]]};
function fixture(inspect=false){
  const safe=new Safety(m,grid);
  const [x,y,z,yaw]=m.latest.body_odom;
  const packet={x,y,z,yaw,source:'live',shadow:true,offset_m:.295,age_onboard_ms:42,frame:'ENU',anchor_type:'room_prior',
    remote_state:'AUTO',camera:'fresh',odom_epoch:m.epoch,W_T_O:{x:0,y:0,z:0,yaw:0}};
  const N=10000;
  for(let i=0;i<12;i++)safe.input({...packet,stamp:m.latest.stamp+i*.1},N-(11-i)*100);
  const p=safe.p;
  safe.live=[[p.x+1.1,p.y]];safe.frames=Array.from({length:12},()=>({ground:30,below:0}));
  safe.scanAt=N;safe.scanStamp=p.stamp;
  const events=[],writes=[];
  const ctrl=new Control(safe,inspect,e=>events.push(e),q=>writes.push(q));
  const agent={op:'tick',ts:p.stamp,ready:true,remote:'AUTO',generation:2,standing:true,image:.08,odom:.03,inspect,key:'k1'};
  ctrl.fromRobot(agent,N);ctrl.update(N);
  const ack={op:'ack',visible:true,front:true,capture:m.latest.capture,epoch:m.epoch,stamp:p.stamp,pulse:events.at(-1).pulse};
  ctrl.fromPage(ack,N+5);ctrl.update(N+6);
  assert.equal(events.at(-1).phase,'ready');
  const pick={op:'pick',goal:endpoint(p,.12,0)};
  ctrl.fromPage(pick,N+7);
  assert.ok(ctrl.plan);
  const start={op:'start',id:ctrl.plan.id,supervised:true};
  return {ctrl,N,writes,safe,p,events,agent,start,ack,packet};
}
test('pilot: relative goals rotate with real heading, positive left, no lateral/ad-hoc commands',()=>{
  for(const yaw of [-3.14,-2,-1,0,1,2,3.14])for(const a of [-16,0,16]){
    const p={x:50,y:30,yaw},q=relative(p,endpoint(p,.14,a));
    assert.ok(Math.abs(q.d-.14)<1e-8&&Math.abs(q.angle-a)<1e-8&&envelope(q));
  }
  assert.equal(clearance({x:0,y:0},{x:.2,y:0},[[.1,.45]],.47),false);
});
test('pilot: passive page, click preview and inspect mode never send starts',()=>{
  for(const inspect of [true,false]){
    const {ctrl,writes,start,N}=fixture(inspect);
    assert.deepEqual(writes,[]);
    ctrl.fromPage({...start,supervised:inspect},N+15);
    assert.deepEqual(writes,[]);
  }
});
test('pilot: one preview yields one start only, heartbeat and stop scoped to its command',()=>{
  const {ctrl,writes,start,agent,N}=fixture();
  ctrl.fromPage({...start,x:20,goal:{x:200,y:-43}},N+9);ctrl.fromPage(start,N+11);
  assert.equal(writes.length,1);assert.equal(writes[0].op,'start');
  assert.ok(Math.abs(writes[0].x-.12)<.00001&&Math.abs(writes[0].y)<.00001);
  ctrl.fromRobot({...agent,key:'k2',run:start.id,ready:false},N+105);
  assert.equal(writes.at(-1).op,'lease');
  ctrl.fromPage({op:'stop'},N+109);
  ctrl.fromRobot({...agent,key:'k3',run:start.id},N+140);
  assert.deepEqual(writes.map(w=>w.op),['start','lease','stop']);
  ctrl.fromRobot({op:'result',id:start.id,state:'cancelled',released:true},N+180);
  assert.equal(ctrl.phase,'stopped');ctrl.fromPage(start,N+200);
  assert.equal(writes.length,3);
});
test('pilot: reject stale previews, unsafe goals, old anchors, moved origins, missing camera or stance',()=>{
  for(const mutate of [
    f=>f.start.id='invalid',f=>f.safe.scanAt=0,f=>f.ctrl.agent.standing=false,
    f=>f.ctrl.agent.remote='MANUAL',f=>f.ctrl.agent.generation++,f=>f.safe.p.camera='stale',
    f=>f.ctrl.screen=false,f=>f.safe.p.x+=.05,f=>f.ctrl.plan.until=1,
    f=>f.safe.live=[[f.p.x+.5,f.p.y]],f=>f.safe.frames[0].below=6,
    f=>f.ctrl.fromPage({...f.ack,epoch:'wrong'},f.N+8)
  ]){
    const f=fixture();mutate(f);f.ctrl.fromPage(f.start,f.N+10);assert.equal(f.writes.length,0);
  }
  const {safe,p,packet,N}=fixture();
  for(const [d,a] of [[.09,0],[2.50001,0],[.17,23],[.15,180],[NaN,0]])assert.throws(()=>safe.preview(endpoint(p,d,a),'x',N,2));
  assert.throws(()=>safe.input({...packet,stamp:p.stamp+.1,odom_epoch:'old'},N+100));
  assert.throws(()=>safe.cloud({epoch:'wrong'},N));
});
test('pilot: in-flight changes stop rather than resume. No success on unconfirmed release',()=>{
  for(const fault of [f=>f.ctrl.agent.remote='MANUAL',f=>f.ctrl.agent.generation++,f=>f.ctrl.lastAck=0,
    f=>f.safe.p.camera='stale',f=>f.safe.live=[[f.p.x+.5,f.p.y]],f=>f.safe.recent=0,f=>f.safe.scanAt=0]){
    const f=fixture();f.ctrl.fromPage(f.start,f.N+11);fault(f);f.ctrl.watch(f.N+40);
    assert.equal(f.writes.at(-1).op,'stop');
    f.ctrl.fromRobot({...f.agent,key:'k2'},f.N+110);
    assert.equal(f.writes.at(-1).op,'stop');
    f.ctrl.fromRobot({op:'result',id:f.start.id,state:'succeeded',released:false,remaining:0},f.N+150);
    assert.equal(f.ctrl.phase,'failed');
  }
});

import {Shadow} from '../pilot/shadow.mjs';
import {Planner,distance,timeline} from '../pilot/route.mjs';

test('remote-off shadow session can plan and simulate but cannot start the real controller',()=>{
  const {ctrl,N,writes,safe,p,start}=fixture();
  safe.p.remote_state='FAULT';
  ctrl.agent.remote='FAULT';
  ctrl.agent.ready=false;
  ctrl.fromPage(start,N+15);
  assert.ok(!ctrl.active);
  const shadow=new Shadow(safe,spec);
  assert.equal(shadow.frame(N).phase,'ready');
  shadow.fromPage({op:'pick',goal:endpoint(p,.12,-8)},N);
  const preview=shadow.frame(N);
  assert.ok(preview.inspect&&preview.shadow&&preview.plan.id.startsWith('floor-'));
  assert.equal(preview.phase,'preview');
  shadow.fromPage({op:'rehearse',id:preview.plan.id},N);
  assert.equal(shadow.frame(N+90).sim.stage,'turn');
  safe.p.remote_state='AUTO';
  for(let t=100;t<2300;t+=100){
    safe.scanAt=safe.recent=N+t;
    assert.equal(shadow.frame(N+t).shadow,true);
  }
  const end=shadow.frame(N+2200);
  assert.equal(end.phase,'simulated');
  assert.equal(end.sim.remaining,0);
  assert.equal(safe.p.x,preview.pose.x);
  shadow.fromPage({op:'start',id:preview.plan.id,supervised:true},N+2201);
  assert.equal(shadow.frame(N+2202).plan,null);
  ctrl.agent.remote='AUTO';ctrl.agent.ready=true;
  ctrl.fromPage({...start,id:preview.plan.id},N+2202);
  assert.deepEqual(writes,[]);
});
test('no operator start when either independent remote monitor fails',()=>{
  for(const fault of [f=>f.safe.p.remote_state='FAULT',f=>f.ctrl.agent.remote='FAULT']){
    const f=fixture();fault(f);f.ctrl.fromPage(f.start,f.N+11);
    assert.equal(f.writes.length,0);assert.equal(f.ctrl.active,null);
  }
});
test('full 3F multi-leg path, exact endpoints, no fan, grid registration and all traversed arcs checked',()=>{
  const floor=new Planner(spec,m.glb_sha256);
  const p={...floor.world(4.2,5.1),yaw:floor.rotation};
  const back=floor.plan(p,floor.world(3.55,5.10));
  assert.ok(back.length>.4&&relative(p,back.goal).x<0);
  assert.ok(floor.plan(p,endpoint(p,.03,110)).length<.10);
  assert.throws(()=>new Planner(spec,'wrong'));
  assert.throws(()=>floor.plan(p,floor.world(1.6,3)));
  assert.throws(()=>floor.plan(p,floor.world(-110,0)));
  assert.throws(()=>floor.plan(p,{x:NaN,y:0}));
  for(const [x,y] of [[12,-6],[12,16],[12,-14],[8,-14],[12,11]]){
    const goal=floor.world(x,y),path=floor.plan(p,goal);
    assert.ok(path.length>9&&path.points.length>18);
    assert.ok(distance(path.points[0],p)<1e-6&&distance(path.points.at(-1),goal)<1e-6);
    for(let i=1;i<path.points.length;i++){
      const a=path.points[i-1],b=path.points[i];
      assert.ok(distance(a,b)<=.500001&&floor.visible(a,b,true));
      for(let j=0;j<=50;j++)assert.ok(floor.open(floor.index({x:a.x+(b.x-a.x)*j/50,y:a.y+(b.y-a.y)*j/50}),true));
    }
    const at=timeline(path);
    assert.ok(at(0).duration>20);
    assert.ok(distance(at(at(0).duration+.01),goal)<1e-6);
  }
});
test('shadow pauses when observations age out, rejects stale IDs and stop never resumes',()=>{
  const {safe,N,p}=fixture();
  const f=new Shadow(safe,spec);
  f.fromPage({op:'pick',goal:endpoint(p,.15,6)},N);
  f.fromPage({op:'rehearse',id:'stale'},N+1);
  assert.equal(f.frame(N+2).phase,'preview');
  f.fromPage({op:'rehearse',id:f.plan.id},N+5);
  assert.equal(f.frame(N+15).phase,'simulating');
  assert.equal(f.frame(N+500).phase,'waiting');
  safe.recent=safe.scanAt=N+550;
  assert.equal(f.frame(N+550).phase,'paused');
  f.fromPage({op:'stop'},N+555);
  assert.equal(f.frame(N+560).plan,null);
});
test('unknown motion requests rejected, dynamic obstruction changes plan, explicit model-only simulation',()=>{
  const {safe,N}=fixture();safe.live=[];
  Object.assign(safe.p,floor.world(4.2,5.1));
  const f=new Shadow(safe,spec);
  const goal=f.map.world(12,5.65);
  f.fromPage({op:'pick',goal},N);
  const id=f.plan.id;assert.equal(f.plan.modelOnly,false);
  safe.recent=safe.scanAt=N+600;
  safe.live=Array.from({length:15},(_,i)=>Object.values(f.map.world(10.85,4.45+.16*i)));
  const route=f.frame(N+600).plan;
  assert.ok(route.modelOnly&&route.blocked.length&&route.id!==id);
  f.fromPage({op:'rehearse',id:route.id},N+605);
  assert.ok(!f.playing);
  f.fromPage({op:'rehearse',id:route.id,modelOnly:true},N+609);
  assert.ok(f.playing);
  f.fromPage({op:'start',id:route.id},N+615);
  assert.equal(f.plan,null);
});
test('live origin advances trigger re-planning, intermediate obstacles force a detour when possible',()=>{
  const {safe,N}=fixture();safe.live=[];
  const f=new Shadow(safe,spec);
  const a=f.map.world(19,8),b=f.map.world(24,8);
  Object.assign(safe.p,a);
  f.fromPage({op:'pick',goal:b},N);
  assert.equal(f.plan.path.length,2);
  safe.scanAt=safe.recent=N+600;
  safe.live=[Object.values(f.map.world(21,8))];
  let plan=f.frame(N+600).plan;
  assert.ok(!plan.modelOnly&&plan.revision===2&&plan.length>5);
  safe.p.y+=.18;
  plan=f.frame(N+650).plan;
  assert.equal(plan.revision,3);assert.equal(plan.origin.y,safe.p.y);
});

import {propose,listenForProposals} from '../pilot/tap-link.mjs';
import {mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {once} from 'node:events';
import {spawn} from 'node:child_process';
import {setTimeout as wait} from 'node:timers/promises';

function tapFixture(){
  const f=fixture();
  f.ctrl.fromPage({op:'clear'},f.N+10);
  f.p.level_calibration='current';
  f.req={dx:.15,dy:0,dtheta:0,stamp:f.p.stamp,epoch:f.safe.m.epoch};
  return f;
}
test('TAP uses real preview gates, allows no start and cannot override a manual plan',()=>{
  const f=tapFixture(),p=propose(f.ctrl,f.req,f.N+12);
  assert.equal(p.source,'TAP');assert.deepEqual(f.writes,[]);
  assert.throws(()=>propose(f.ctrl,f.req,f.N+13));
  f.p.level_calibration='previous';
  f.ctrl.fromPage({...f.start,id:p.id},f.N+14);
  assert.deepEqual(f.writes,[]);
  for(const mutate of [x=>x.req.dx=2.51,x=>x.req.dtheta=.15,x=>x.req.stamp-=2,x=>x.req.epoch='old',
      x=>x.safe.scanAt=0,x=>x.ctrl.inspect=true,x=>x.p.remote_state='FAULT',
      x=>x.safe.live=[[x.p.x+.2,x.p.y]],x=>x.ctrl.screen=false]){
    const x=tapFixture();mutate(x);
    assert.throws(()=>propose(x.ctrl,x.req,x.N+12));
    assert.deepEqual(x.writes,[]);
  }
});

test('60 cm becomes a single supervised start, with the same stop checks in flight',()=>{
  const {ctrl,p,safe,req,N,start,writes,events}=tapFixture();
  Object.assign(p,floor.world(4,5.1));
  safe.poses=[...Array(12)].map(()=>({...p}));
  safe.live=[[p.x,p.y+1]];
  ctrl.update(N+11);
  assert.equal(events.at(-1).maxStepM,2.5);
  assert.ok(events.at(-1).arcs[10]>=60);
  const plan=propose(ctrl,{...req,dx:.6},N+12);
  assert.ok(Math.abs(plan.d-.60)<1e-9);
  assert.deepEqual(writes,[]);
  ctrl.fromPage({...start,id:plan.id},N+15);
  assert.equal(writes.length,1);
  assert.equal(writes[0].op,'start');
  assert.ok(Math.abs(writes[0].x-.60)<1e-9);
  safe.live=[[plan.goal.x,plan.goal.y]];
  ctrl.watch(N+25);
  assert.deepEqual(writes.map(w=>w.op),['start','stop']);
});

test('TAP covers full corridor including distant returns, drops, ground gaps and room boundaries',()=>{
  const {safe,p,N}=tapFixture();
  Object.assign(p,floor.world(4.55,3.3),{yaw:floor.rotation+Math.PI/2});
  const point=(d,a=0)=>{const {x,y}=endpoint(p,d,a);return [x,y]};
  safe.static=[point(-1)];safe.live=[point(-1)];
  const target=endpoint(p,2.5,0);
  assert.match(safe.segment(target),/地面/);
  const ground=Array.from({length:40},(_,i)=>[...point(1.23+i*.04),0]);
  safe.frames=safe.frames.map(f=>({...f,terrain:ground,patch:[]}));
  assert.equal(safe.ranges()[10],250);
  const plan=safe.preview(target,'p',N,2);
  assert.equal(safe.confirm(plan,N+10,2),'');
  safe.frames[1].patch=[point(2.15)];
  assert.match(safe.confirm(plan,N+15,2),/雷达/);
  assert.match(safe.monitor(plan),/雷达/);
  assert.ok(safe.ranges()[10]<170);
  safe.frames[1].patch=[];
  safe.static=[point(2.3)];
  assert.match(safe.segment(target),/模型/);
  safe.static=[point(-1)];
  safe.frames.at(-1).terrain=ground.concat(Array(3).fill([...point(1.8),-.2]));
  assert.match(safe.segment(target),/落差/);
  assert.match(safe.segment(endpoint(p,2.5,-20)),/室内/);
  for(const d of [.10,.20,.21,.60,2.5]){
    for(const a of [-20,0,20])assert.ok(envelope(relative(p,endpoint(p,d,a))));
  }
  for(const [d,a] of [[2.50001,0],[.6,20.001],[.099,0]])assert.ok(!envelope(relative(p,endpoint(p,d,a))));
});

test('Python executor → private socket → Pilot → simulated receipts and stop',async t=>{
  const dir=mkdtempSync(join(tmpdir(),'tap-')),path=join(dir,'p');
  let f=tapFixture();
  const link=listenForProposals(path,()=>f.ctrl,()=>f.N+20);
  t.after(()=>{link.close();rmSync(dir,{recursive:true,force:true})});
  await once(link.server,'listening');
  for(const mode of ['done','unreleased','cancel','lost','deadline']){
    f=tapFixture();
    const {ctrl,N,writes}=f;
    const code=[
      'import json,threading,sys',
      'from tap_go2.executor import move_to,stop',
      "if sys.argv[1]=='cancel': threading.Timer(.25,stop).start()",
      'print(json.dumps(move_to(.15,0,0)))'
    ].join('\n');
    const proc=spawn('python3',['-B','-c',code,mode],{cwd:new URL('../',import.meta.url),
      env:{...process.env,TWINBRIDGE_TAP_SOCKET:path},stdio:['ignore','pipe','inherit']});
    const result=once(proc,'exit');
    let out='';proc.stdout.on('data',data=>out+=data);
    for(let i=0;i<180&&!ctrl.plan;i++)await wait(10);
    assert.equal(ctrl.plan?.source,'TAP');assert.equal(writes.length,0);
    const id=ctrl.plan.id;
    // Only the test's fake operator issues a Start. The agent is an in-memory event list.
    ctrl.fromPage({...f.start,id},N+30);assert.equal(writes[0].op,'start');
    if(mode==='lost')proc.kill();
    if(mode==='deadline'){f.N+=900;link.update(ctrl)}
    if(['lost','cancel','deadline'].includes(mode)){
      for(let i=0;i<160&&writes.length<2;i++)await wait(10);
      assert.equal(writes.at(-1).op,'stop');
    }
    ctrl.fromRobot({op:'result',id,state:'succeeded',remaining:.01,released:mode!=='unreleased'},N+80);
    link.update(ctrl);
    await result;
    if(mode!=='lost')assert.equal(JSON.parse(out),mode==='done');
  }
});
