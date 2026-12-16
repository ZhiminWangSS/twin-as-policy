import test from 'node:test';
import assert from 'node:assert/strict';
import {Vision} from '../vision.mjs';
import {Projection,corrected} from '../transform.mjs';

const hit={key:1,inliers:180,ratio:.96,median_px:.8,p90_px:1.6};
function scene(){
  const v=new Vision();
  v.reset('run1');
  let seq=0;
  const feed=(x,matches=[],options={},yaw=0)=>{
    const stamp=100+(++seq);
    for(let j=8;j>=0;j--)v.input({x,y:0,z:0,yaw,stamp:stamp-j/10});
    return v.observe({seq,stamp,matches,useful:true,features:400,fetch_ms:15,...options});
  };
  assert.equal(feed(0),true);
  return {v,feed};
}
test('stationary matches and small motion never silently move the anchor',()=>{
  const {v,feed}=scene();
  for(let i=0;i<7;i++)feed(.09,[hit]);
  assert.equal(v.info.state,'matched');
  assert.equal(v.updates,0);
  assert.equal(v.frames.size,1);
});
test('three confirmed views on return adjust ENU only once, preserving body offset and yaw',()=>{
  const {v,feed}=scene();
  const p=new Projection({x:0,y:0,z:0,yaw:Math.PI/2});
  const ref={};
  v.apply(p.project(['O',1,.295,0,0,0,12]),ref,v.info);
  assert.equal(feed(1.3),true);
  feed(.14,[hit]);feed(.14,[hit]);
  assert.equal(v.updates,0);
  feed(.14,[hit]);
  assert.equal(v.info.state,'adjusted');
  assert.equal(v.info.applied_m,.07);
  for(let i=0;i<5;i++)feed(.14,[hit]);
  assert.equal(v.updates,1);
  const row=['O',2,.435,0,0,0,14],m=p.project(row);
  v.apply(m,ref,v.info);
  assert.ok(Math.abs(m.y-.07)<1e-8);
  assert.ok(Math.abs(m.W_T_O.y+.07)<1e-8);
  assert.equal(m.yaw,Math.PI/2);
  assert.ok(Math.abs(corrected(row).x-.14)<1e-8);
  assert.equal(p.transform.y,0);
  const manual=new Projection({x:23,y:4,z:0,yaw:0}).project(row);
  v.apply(manual,{},v.info);
  assert.equal(manual.x,23);
  v.reset('run1');
  assert.equal(v.frames.size,0);
  assert.equal(v.shift.x,-.07);
  v.reset('run2');
  assert.equal(v.shift.x,0);
  assert.equal(v.updates,0);
});
test('reject far, ambiguous, uncertain, delayed, repeated and low-texture observations',()=>{
  const {v,feed}=scene();
  feed(1);
  for(const [x,matches,opts,expected] of [
    [.6,[hit],{},'rejected'],[.1,[hit,{...hit,key:2}],{},'ambiguous'],
    [.1,[{...hit,inliers:5}],{},'rejected'],[.1,[hit],{fetch_ms:900},'unsynced'],
    [.1,[hit],{stamp:101},'unsynced'],[.1,[],{useful:false},'low_texture']
  ]){
    feed(x,matches,opts);assert.equal(v.info.state,expected);
  }
  feed(.11,[hit],{},.3);assert.equal(v.info.state,'rejected');
  feed(.11,[hit]);feed(.11,[hit]);feed(.11,[]);feed(.11,[hit]);
  assert.equal(v.updates,0);
});
test('no keyframe when moving, missing time history or beyond the time tolerance',()=>{
  const v=new Vision();
  const f={seq:1,stamp:1,fetch_ms:10,features:500,matches:[],useful:true};
  assert.equal(v.observe(f),false);
  for(let i=0;i<=10;i++)v.input({x:i*.08,y:0,z:0,yaw:0,stamp:i*.1});
  assert.equal(v.observe(f),false);
  assert.equal(v.info.state,'moving');
  assert.equal(v.observe({...f,stamp:1.18}),false);
  assert.equal(v.info.state,'unsynced');
  assert.equal(v.frames.size,0);
});
