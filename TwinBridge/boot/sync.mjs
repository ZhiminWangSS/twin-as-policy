// Pull a bounded, passive Go2 result. Never accept a transform from a different boot/model.
import {execFile} from 'node:child_process';
import {createHash,randomUUID} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import {readFileSync,writeFileSync,renameSync,mkdirSync,existsSync} from 'node:fs';
import {join} from 'node:path';
import {validMatch} from '../web/fusion.js';
import {ply} from '../survey-core.mjs';
const hash=b=>createHash('sha256').update(b).digest('hex');
const read=p=>JSON.parse(readFileSync(p,'utf8'));
const check=x=>{if(!x)throw Error('自动定位记录校验失败')};
const num=x=>Number.isFinite(x);
const validEpoch=k=>/^[a-f0-9]{24}$/.test(k);
function atomic(file,contents){
  const tmp=file+'.'+randomUUID()+'.part';
  writeFileSync(tmp,contents,{flag:'wx',mode:0o600});renameSync(tmp,file);
}
function project(row,xyz,z0){
  const out=[],M=row.model_from_odom;
  for(let i=0;i<xyz.length;i+=3){
    const v=M.slice(0,3).map(r=>Math.round(r[0]*xyz[i]+r[1]*xyz[i+1]+r[2]*xyz[i+2]+r[3]*1000));
    if(v[2]>1000*(z0+.13)&&v[2]<1000*(z0+2.38))out.push(...v);
  }
  check(out.length>3000);
  return out;
}
export function importMatch(root,rec){
  check(rec.state==='ready'&&validEpoch(rec.epoch));
  const bin=Buffer.from(rec.payload,'base64');
  check(bin.length<=4000000&&hash(bin)===rec.sha);
  const {report:m,scans}=JSON.parse(gunzipSync(bin,{maxOutputLength:14000000}));
  const folder=join(root,'web/fusion'),index=join(root,'mapping/fusion');
  const geom=read(join(index,'geometry.json'));
  check(m.automatic==='go2-boot-v1'&&m.epoch===rec.epoch&&m.latest.capture===rec.capture&&
        validMatch(m,hash(readFileSync(join(folder,'campus.glb'))))&&geom.glb_sha256===m.glb_sha256&&
        geom.source===m.blend_sha256&&JSON.stringify(geom.model_enu_from_v2)===JSON.stringify(m.model_enu_from_v2)&&
        m.r003_sha256===hash(readFileSync(join(root,'web/measured/r003/lab.glb')))&&scans.length===2);
  for(const [i,r] of [m.first,m.latest].entries()){
    const {info,xyz}=scans[i],s=info.summary;
    check(/^[0-9]{10,16}$/.test(r.capture)&&r.capture===String(Math.round(s.first*1000))&&
      s.epoch===m.epoch&&s.frame==='leveled_O'&&s.shadow&&s.paired>=160&&s.paired>=.8*s.scans&&s.max_skew_ms<=25&&
      !s.truncated&&s.last-s.first>=19&&JSON.stringify(s)===JSON.stringify(r.summary)&&s.paired===info.path.length&&
      r.cross.distance_m<.15&&r.cross.angle_deg<3&&r.ground.p95_m<.05&&r.checks.lab&&
      [r.direct,r.via_r003].every(f=>f.margin>=.1&&f.best.inlier>=.68&&f.best.median_m<=.115&&
        f.best.wall_support>=.6&&f.best.spread_m>=.45)&&
      xyz.length===s.points*3&&s.points>=500&&s.points<=150000&&xyz.every(x=>Number.isSafeInteger(x)&&Math.abs(x)<1100000)&&
      info.path.every(p=>[p.stamp,p.body_O.x,p.body_O.y,p.body_O.z,p.body_O.yaw].every(num)));
  }
  const file=join(folder,'match.json'),previous=read(file);
  if(previous.epoch===m.epoch)return previous;
  check(/^[0-9]+$/.test(previous.latest.capture));
  const cloud=project(m.latest,scans[1].xyz,m.model_enu_from_v2[2][3]);
  const saved=join(index,'match-'+previous.latest.capture+'.json');
  if(!existsSync(saved))atomic(saved,JSON.stringify(previous,null,2));
  for(const [i,r] of [m.first,m.latest].entries()){
    const dir=join(root,'surveys',r.capture),{info,xyz}=scans[i];
    if(existsSync(dir)){
      check(read(join(dir,'session.json')).summary.epoch===m.epoch&&readFileSync(join(dir,'scan.ply'),'utf8')===ply(xyz));continue;
    }
    const tmp=dir+'.'+randomUUID()+'.part';
    mkdirSync(tmp,{mode:0o700});
    atomic(join(tmp,'scan.ply'),ply(xyz));atomic(join(tmp,'session.json'),JSON.stringify(info));renameSync(tmp,dir);
  }
  atomic(join(folder,m.points),JSON.stringify({capture:m.latest.capture,xyz:cloud}));
  atomic(file,JSON.stringify(m,null,2));
  return m;
}

export function bootSync(root,sshArgs){
  let job=null,next=0,info={state:'waiting'},stopped=false;
  const file=join(root,'web/fusion/match.json');
  function poll(liveEpoch){
    if(stopped||job||performance.now()<next)return info;
    const current=read(file);
    if(liveEpoch===current.epoch){
      info={state:'ready',epoch:liveEpoch,capture:current.latest.capture};
      return info;
    }
    next=performance.now()+4800;
    const known=validEpoch(current.epoch)?current.epoch:'unknown';
    job=execFile('ssh',[...sshArgs,'/usr/bin/python3 -B /home/unitree/twinbridge_boot/v1/read_result.py '+known],
      {timeout:12500,maxBuffer:6500000,encoding:'utf8'},(err,out)=>{
        job=null;if(stopped)return;
        if(err){info={state:'unreachable'};return}
        try{
          const rec=JSON.parse(out);
          if(rec.payload){
            const matched=importMatch(root,rec);
            console.log('Shadow 3F',matched.epoch,matched.latest.capture);
            rec.capture=matched.latest.capture;
          }
          info={state:rec.state,epoch:rec.epoch,capture:rec.capture,step:rec.step,attempt:rec.attempt};
          if(info.state==='ready'&&read(file).epoch!==info.epoch)info={state:'waiting'};
        }catch(e){info={state:'invalid'};console.error('Go2 registration:',e.message)}
      });
    job.stdin.end();
    return info;
  }
  return {poll,stop:()=>{stopped=true;job?.kill('SIGTERM')}};
}
