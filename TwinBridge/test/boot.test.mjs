import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync,writeFileSync,mkdirSync,mkdtempSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {createHash} from 'node:crypto';
import {gzipSync} from 'node:zlib';
import {importMatch} from '../boot/sync.mjs';

import {match} from './fixture.mjs';
const digest=data=>createHash('sha256').update(data).digest('hex');
test('boot import checks epoch, hashes, cross check and time before committing',t=>{
  const root=mkdtempSync(join(tmpdir(),'twinbridge-sync-'));
  t.after(()=>rmSync(root,{recursive:true,force:true}));
  for(const d of ['surveys','web/fusion','mapping/fusion','web/measured/r003'])mkdirSync(join(root,d),{recursive:true});
  const report=match(digest('mock geometry'));
  const previous={epoch:'2'.repeat(24),latest:{capture:'1000000'}};
  const file=join(root,'web/fusion/match.json');
  writeFileSync(file,JSON.stringify(previous));
  writeFileSync(join(root,'web/fusion/campus.glb'),'mock geometry');
  writeFileSync(join(root,'web/measured/r003/lab.glb'),'mock lab');
  report.blend_sha256=digest('mock source');
  writeFileSync(join(root,'mapping/fusion/geometry.json'),JSON.stringify({source:report.blend_sha256,
     glb_sha256:report.glb_sha256,model_enu_from_v2:report.model_enu_from_v2}));
  const scans=[report.first,report.latest].map(({summary})=>{
    const path=Array.from({length:summary.paired},(_,i)=>({stamp:summary.first+i/10,body_O:{x:0,y:0,z:.43,yaw:0}}));
    const xyz=Array.from({length:summary.points},(_,i)=>[i,0,500]).flat();
    return {info:{summary,path},xyz};
  });
  report.automatic='go2-boot-v1';
  report.r003_sha256=digest('mock lab');
  function packet(){
    const data=gzipSync(JSON.stringify({report,scans}),{level:1});
    return {state:'ready',epoch:report.epoch,capture:report.latest.capture,payload:data.toString('base64'),sha:createHash('sha256').update(data).digest('hex')};
  }
  const rec=packet();
  for(const bad of [{...rec,epoch:previous.epoch},{...rec,sha:'bad'},{...rec,state:'retry'}])assert.throws(()=>importMatch(root,bad));
  report.latest.cross.distance_m=.3;assert.throws(()=>importMatch(root,packet()));
  assert.equal(JSON.parse(readFileSync(file)).epoch,previous.epoch);
  assert.equal(importMatch(root,rec).epoch,rec.epoch);
  assert.ok(existsSync(join(root,'web/fusion',report.points)));
  assert.equal(importMatch(root,rec).latest.capture,rec.capture);
});
