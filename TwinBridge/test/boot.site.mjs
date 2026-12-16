import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync,writeFileSync,mkdirSync,mkdtempSync,copyFileSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {createHash} from 'node:crypto';
import {gzipSync} from 'node:zlib';
import {importMatch} from '../boot/sync.mjs';

const read=path=>JSON.parse(readFileSync(new URL('../'+path,import.meta.url)));
const m=read('web/fusion/match.json');
test('boot import checks epoch, hashes, cross check and time before committing',t=>{
  const root=mkdtempSync(join(tmpdir(),'twinbridge-sync-'));
  t.after(()=>rmSync(root,{recursive:true,force:true}));
  for(const d of ['surveys','web/fusion','mapping/fusion','web/measured/r003'])mkdirSync(join(root,d),{recursive:true});
  for(const f of ['web/fusion/campus.glb','web/measured/r003/lab.glb','mapping/fusion/geometry.json'])
    copyFileSync(new URL('../'+f,import.meta.url),join(root,f));
  const file=join(root,'web/fusion/match.json');
  const previous=read('mapping/fusion/match-1797344169782.json');
  writeFileSync(file,JSON.stringify(previous));
  const report=read('mapping/fusion/match-1797388217304.json');
  const scans=[report.first,report.latest].map(r=>{
    const base='surveys/'+r.capture+'/';
    const info=read(base+'session.json');
    info.path=info.path.slice(0,r.summary.paired);
    const xyz=readFileSync(new URL('../'+base+'scan.ply',import.meta.url),'utf8').trim().split('\n').slice(8)
      .flatMap(row=>row.split(' ').map(k=>Math.round(1000*Number(k))));
    r.checks.lab=true;
    return {info,xyz};
  });
  report.automatic='go2-boot-v1';
  report.r003_sha256=createHash('sha256').update(readFileSync(join(root,'web/measured/r003/lab.glb'))).digest('hex');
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
