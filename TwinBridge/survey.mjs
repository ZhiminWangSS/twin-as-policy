import {requireGo2} from './target.mjs';
// Local Shadow capture. No movement, map, calibration, or robot file writes.
import {gzipSync} from 'node:zlib';
import {WebSocket} from 'ws';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createInterface} from 'node:readline';
import {mkdir,readFile,writeFile,rename} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {join,dirname} from 'node:path';
import {buildSurvey,closest,ply,localBody} from './survey-core.mjs';
const root=dirname(fileURLToPath(import.meta.url));
const rgb=process.argv.includes('--rgb');
const mapping=process.argv.includes('--mapping');
const args=process.argv.slice(2).filter(a=>!['--rgb','--mapping'].includes(a));
const duration=Number(args[0]??12);
if(args.length>1||!Number.isInteger(duration)||duration<3||duration>(mapping?180:90))throw Error('用法 node survey.mjs [3–90 秒] [--rgb] [--mapping 允许至180秒]');
const url='http://127.0.0.1:8765';
const status=await (await fetch(url+'/api/status',{signal:AbortSignal.timeout(3000)})).json();
if(!status.shadow||status.offline||status.offset_m!==.295)throw Error('请先启动 TwinBridge 真机只读服务');
const poses=[],scans=[],images=[],requests=[];
const archive=mapping?join(root,'mapping','runs',String(Date.now())):null;
if(mapping)await mkdir(archive,{recursive:true,mode:0o700});
let consumed=0,blocks=0;
async function flush(final=false){
  if(!mapping||!meta)return;
  const end=final?scans.length:scans.length-3;
  if(end<=consumed||(!final&&end-consumed<40))return;
  const batch=scans.slice(consumed,end);
  consumed=end;
  const records=[];
  for(const [stamp,xyz] of batch){
    const p=closest(poses,stamp,.025);
    if(!p)continue;
    if(!p.shadow||p.source!=='live'||p.odom_epoch!==meta.epoch)throw Error('里程计周期变化');
    const b=localBody(p);
    records.push([stamp,[b.x,b.y,b.z,b.yaw],xyz]);
  }
  if(!records.length||records.length<batch.length*.8)throw Error('帧时间未对齐');
  const b=records.at(-1)[1];
  const id=String(++blocks).padStart(4,'0');
  const data={schema:'go2.scan.block.v1',epoch:meta.epoch,records};
  const to=join(archive,id+'.json.gz');
  await writeFile(to+'.tmp',gzipSync(JSON.stringify(data),{level:1}),{mode:0o600,flag:'wx'});
  await rename(to+'.tmp',to);
  console.log('block',id,'frames',records.length,'xyz,yaw',b.map(x=>x.toFixed(2)).join(' '),'monitor',poses.at(-1).remote_state);
}
const ws=new WebSocket('ws://127.0.0.1:8765/go2_odom',{handshakeTimeout:3000});
let meta,ended=false,error,job,lastFrame,pending=false;
ws.on('error',e=>{error=e});
ws.on('close',()=>{ended=true});
async function camera(stamp){
  try{
    const r=await fetch(url+'/api/front.jpg',{signal:AbortSignal.timeout(1500)});
    if(!r.ok||r.headers.get('X-View')!=='go2-front'||Number(r.headers.get('X-Frame-Time'))!==stamp)return;
    const data=Buffer.from(await r.arrayBuffer());
    if(data.length<4||data.length>500000||data.readUInt16BE(0)!==0xffd8||data.readUInt16BE(data.length-2)!==0xffd9)return;
    images.push({stamp,data});
  }catch{}finally{pending=false}
}
ws.on('message',raw=>{
  const p=JSON.parse(raw);
  poses.push(p);
  if(poses.length===10)console.log('epoch',p.odom_epoch,'monitor',p.remote_state,'latency',p.age_onboard_ms);
  const stamp=p.vision?.stamp;
  if(rgb&&meta&&!pending&&Number.isFinite(stamp)&&stamp!==lastFrame&&p.camera==='fresh'){
    lastFrame=stamp;pending=true;requests.push(camera(stamp));
  }
});
try{
  await once(ws,'open');
  for(let i=0;!ended&&poses.length<3&&i<90;i++)await new Promise(r=>setTimeout(r,100));
  if(ended||poses.length<3)throw error||Error('没有新鲜真机位姿');
  const code=await readFile(join(root,'cloud_reader.py'));
  console.log('只读采集 /cloud_registered 和 /Odometry，时长 '+duration+' 秒。'+(rgb?'同时保留本机同步前视帧。':'不保存相机图像。'));
  job=spawn('ssh',['-T','-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=5',
    requireGo2(),'. /opt/ros/foxy/setup.sh && . /home/unitree/cyclonedds_ws/install/setup.sh && '+
    'RMW_IMPLEMENTATION=rmw_cyclonedds_cpp CYCLONEDDS_URI=/home/unitree/cyclonedds_ws/cyclonedds.xml '+
    'LD_LIBRARY_PATH=/usr/local/lib:$LD_LIBRARY_PATH OPENBLAS_NUM_THREADS=1 /usr/bin/python3 -B -u - '+duration],
    {timeout:(duration+14)*1000,stdio:['pipe','pipe','inherit']});
  const finish=once(job,'close');
  job.stdin.on('error',()=>{});job.stdin.end(code);
  for await(const line of createInterface({input:job.stdout})){
    if(ended)throw error||Error('位姿订阅中断，取消采集');
    if(line.startsWith('{'))meta=JSON.parse(line);
    if(line.startsWith('[')&&/^\[\d/.test(line))scans.push(JSON.parse(line));
    await flush();
    if(scans.length>duration*12+10)throw Error('点云输入超出预算');
  }
  if((await finish)[0]!==0||ended)throw error||Error('采集未完整结束，保留上次结果');
  await new Promise(r=>setTimeout(r,200));
  await flush(true);
  ws.close();
  await Promise.all(requests);
  const {summary,xyz,pairs,path}=buildSurvey(meta,scans,poses);
  const directory=join(root,'surveys',String(Math.round(summary.first*1000)));
  await mkdir(directory,{recursive:true,mode:0o700});
  const write=(file,data)=>writeFile(join(directory,file),data,{mode:0o600,flag:'wx'});
  const frames=[];
  for(const {stamp,data} of images){
    const p=closest(path,stamp);
    if(!p)continue;
    const file='front-'+Math.round(stamp*1000)+'.jpg';
    await write(file,data);
    frames.push({file,stamp,seq:p.seq,skew_ms:Math.round((p.stamp-stamp)*1000)});
  }
  if(mapping)await writeFile(join(archive,'summary.json'),JSON.stringify(summary),{mode:0o600});
  await write('scan.ply',ply(xyz));
  await write('session.json',JSON.stringify({summary,pairs,path,frames},null,2));
  const preview=join(root,'web','survey-latest.json'),temp=preview+'.'+process.pid+'.tmp';
  await writeFile(temp,JSON.stringify({...summary,xyz}),{mode:0o600,flag:'wx'});
  await rename(temp,preview);
  console.log(JSON.stringify({...summary,images:frames.length,directory},null,2));
}finally{
  if(job?.exitCode===null)job.kill('SIGTERM');
  if(ws.readyState<=1)ws.terminate();
}
