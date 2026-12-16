import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {validMatch,snapshot,registeredPose,reference} from '../web/fusion.js';
import {floorFrame} from '../web/lab.js';

const load=p=>readFileSync(new URL('../web/'+p,import.meta.url));
const m=JSON.parse(load('fusion/match.json'));
const campus=load('fusion/campus.glb');
const digest=createHash('sha256').update(campus).digest('hex');
const doc=JSON.parse(campus.subarray(20,20+campus.readUInt32LE(12)));
const almost=(x,y,tol=1e-7)=>assert.ok(Math.abs(x-y)<tol,x+' vs '+y);
test('the served campus is one merged model with no orphaned old lab node or baked robot',()=>{
  assert.equal(m.blend_sha256,doc.asset.extras.blend_sha256);
  assert.deepEqual(m.model_enu_from_v2,doc.asset.extras.model_enu_from_v2);
  assert.equal(doc.scenes.length,1);
  const names=doc.scenes[0].nodes.map(id=>doc.nodes[id].name);
  assert.equal(names.filter(s=>s.startsWith('Fusion_')).length,25);
  for(const name of ['Fusion_Hall','Fusion_Floor','Fusion_Threshold','Fusion_Suite','Fusion_Conveyor','Fusion_Tools'])assert.ok(names.includes(name));
  assert.ok(!names.some(s=>/L03 • lab suite|ArchivedDog|Go2/i.test(s)));
  assert.equal(digest,m.glb_sha256);
  const cloud=JSON.parse(load('fusion/'+m.points));
  assert.equal(cloud.capture,m.latest.capture);assert.equal(cloud.xyz.length%3,0);assert.ok(cloud.xyz.length>3000);
});
test('both scans accepted, historical ambiguity excluded and model digest checked',()=>{
  assert.ok(validMatch(m,digest));assert.ok(!validMatch(m,'other'));
  // Onboard reports contain just the new windows. The fixed rejected scan stays on the Mac.
  const holdout=m.holdout??JSON.parse(readFileSync(new URL('../mapping/fusion/match-1797344169782.json',import.meta.url))).holdout;
  assert.equal(holdout.accepted,false);assert.equal(holdout.direct.checks.ambiguity,false);
  for(const changes of [{control:true},{accepted:false},{epoch:'x'},{first:m.latest},{shadow:false},
    {repeat:{distance_m:.151,angle_deg:0}},{latest:{...m.latest,pose:[10,0,0,0]}},{latest:holdout}]){
    assert.ok(!validMatch({...m,...changes},digest));
  }
});
