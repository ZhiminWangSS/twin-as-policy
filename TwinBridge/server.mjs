import {go2Target} from './target.mjs';
import {Telemetry} from './telemetry.mjs';
import {cloud} from './pilot/transport.mjs';
// TwinBridge V1. Single local HTTP/WS listener, no robot command publisher.
import {Vision} from './vision.mjs';
import {bootSync} from './boot/sync.mjs';
import http from 'node:http';
import {readFileSync,createReadStream,statSync} from 'node:fs';
import {existsSync} from 'node:fs';
import {join,extname,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawn,execFile} from 'node:child_process';
import {createInterface} from 'node:readline';
import {WebSocketServer,WebSocket} from 'ws';
import {Projection,labAnchor,LiveReferences,readAnchor,corrected,OFFSET} from './transform.mjs';
const root=dirname(fileURLToPath(import.meta.url)),web=join(root,'web');
const readJSON=f=>JSON.parse(readFileSync(join(root,f),'utf8'));
const nav=readJSON('web/blender_tsinghua_harbor/campus_manifest.json').navigation;
const bounds=readJSON('web/blender_tsinghua_harbor/traversability_grid.json');
const anchor=labAnchor(nav),replayAnchor=anchor,record=readJSON('data/demo.json');
const references=new LiveReferences(anchor,existsSync(join(root,'data/lab-reference.json'))?readJSON('data/lab-reference.json'):null);
let epoch=null;
const payload=readFileSync(join(root,'reader.py')).toString('base64');
const host='127.0.0.1',port=process.argv.includes('--test-offline')?0:8765,url='http://'+host+':'+port;
const pages=process.argv.includes('--pages'),offline=!go2Target||port===0||process.argv.includes('--offline');
const origins=new Set([url,'http://localhost:'+port]);
const pagesOrigin='https://zhiminwangss.github.io';
// Only the root console may subscribe across ports. No operator API is exposed.
const consoleOrigin=origin=>origin==='http://127.0.0.1:8000'||origin==='http://localhost:8000'||
  (pages&&origin===pagesOrigin);
const wss=new WebSocketServer({noServer:true,maxPayload:1024,perMessageDeflate:false});
let child=null,generation=0,latest=null,proc=null,levelOK=false,lastReceive=0,idleUntil=0;
const live=new Set(),waiters=new Set();
const sshArgs=['-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
  '-o','ConnectTimeout=5','-o','ServerAliveInterval=4','-o','ServerAliveCountMax=2',go2Target];
const hasRegistration=()=>existsSync(join(web,'fusion/match.json'));
const auto=offline?null:bootSync(root,sshArgs);
const cameraPayload=readFileSync(join(root,'camera.py')).toString('base64');
const vision=new Vision();
let remoteState='UNKNOWN',lastHealth=-Infinity;
let roundtrip=null;
let video=null,frame=null,nextGrab=0,waitingAt=null,keep=false,videoError=null;
const wantsVideo=()=>[...live].some(p=>(p.local||p.console)&&p.readyState===WebSocket.OPEN);
const freshHealth=()=>!!child&&now()-lastHealth<1300;
function cameraState(){
  if(offline||!wantsVideo())return 'idle';
  if(videoError)return videoError;
  if(!frame)return 'starting';
  return now()-frame.received<2400&&latest&&Math.abs(latest[1]-frame.stamp)<2.4?'fresh':'stale';
}
const health=()=>({remote_state:freshHealth()?remoteState:'UNKNOWN',
  remote_source:'independent_monitor',camera_source:'go2_front',camera:cameraState()});
const diagnosticOrigin=o=>o==='http://127.0.0.1:8000'||o==='http://localhost:8000';
const telemetry=new Telemetry(root,cloud,()=>({...health(),currentEpoch:freshHealth()?epoch:null,rtt:roundtrip,
  calibration:levelOK?'current':'previous',front_stamp:frame?.stamp}));
const runPython=(code,video=false)=>(video?
  'ulimit -c 0; export LD_LIBRARY_PATH=/home/unitree/cyclonedds_ws/install/cyclonedds/lib:$LD_LIBRARY_PATH; ':'')+
  'OPENBLAS_NUM_THREADS=1 python3 -B -u -c "import base64;exec(base64.b64decode(\''+code+'\'))"';
function snapshot(name,res,reply){
  if(offline)return reply(503,{error:'offline'});
  if(name==='pano')return reply(503,{error:'Go2 front camera has no panorama'});
  if(cameraState()!=='fresh')return reply(503,{error:'no fresh live frame',...health()});
  res.writeHead(200,{'Content-Type':'image/jpeg','Content-Length':frame.jpeg.length,
    'X-Frame-Time':String(frame.stamp),'X-View':'go2-front'});
  res.end(frame.jpeg);
}
function stopVideo(error=null){
  const old=video;
  video=null;waitingAt=null;frame=null;keep=false;videoError=error;
  nextGrab=error?now()+3200:0;
  vision.reset(epoch);
  if(!old)return;
  old.stdin.end();
  setTimeout(()=>{if(old.exitCode===null&&old.signalCode===null)old.kill('SIGTERM')},2200).unref();
}
function syncFrame(){
  if(!frame?.pending||!latest||latest[1]<frame.stamp)return;
  keep=vision.observe(frame.pending);
  frame.pending=null;
}
function onVideoLine(line){
  if(waitingAt===null||!line.startsWith('{'))return;
  let f;
  try{f=JSON.parse(line)}catch{return}
  waitingAt=null;
  if(f.error||!Number.isFinite(f.stamp)||!Number.isInteger(f.seq)||!Array.isArray(f.matches)||
     typeof f.jpeg!=='string'||f.jpeg.length>600000||!latest||Math.abs(f.stamp-latest[1])>1){
    frame=null;vision.breakRun();videoError=f.error==='duplicate'?'duplicate':'unavailable';return;
  }
  const jpeg=Buffer.from(f.jpeg,'base64');delete f.jpeg;
  if(jpeg.length<4||jpeg.readUInt16BE(0)!==0xffd8||jpeg.readUInt16BE(jpeg.length-2)!==0xffd9){
    frame=null;vision.breakRun();videoError='unavailable';return;
  }
  videoError=null;
  frame={stamp:f.stamp,received:now(),pending:f,jpeg};syncFrame();
}
function cameraTick(){
  if(!wantsVideo()){
    if(video&&now()>=idleUntil)stopVideo();
    return;
  }
  if(!latest||!epoch||now()-lastReceive>450)return;
  if(waitingAt!==null){
    if(now()-waitingAt>8500)stopVideo('unavailable');
    return;
  }
  if(now()<nextGrab||frame?.pending)return;
  if(!video){
    vision.reset(epoch);
    const job=video=spawn('ssh',[...sshArgs,runPython(cameraPayload,true)],{stdio:['pipe','pipe','pipe']});
    job.stdin.on('error',()=>{});
    job.stderr.on('data',d=>console.error('Go2 front:',String(d).slice(0,150).trim()));
    createInterface({input:job.stdout}).on('line',line=>{if(job===video)onVideoLine(line)});
    const ended=()=>{if(job===video)stopVideo('unavailable')};
    job.on('error',ended);job.on('close',ended);
  }
  if(!video.stdin.writable)return;
  waitingAt=now();nextGrab=waitingAt+1000;
  video.stdin.write(keep?'keep\n':'next\n');keep=false;
}
function odom(res,reply){
  if(offline)return reply(503,{error:'offline'});
  if(waiters.size>=32)return reply(429,{error:'busy'});
  // REST also works without a browser. One shared SSH subscription serves all clients.
  let timer;
  function finish(){
    clearTimeout(timer);
    waiters.delete(finish);
    idleUntil=now()+3000;
    if(res.destroyed)return;
    if(!latest||now()-lastReceive>450||!latest[7])return reply(503,{error:'no fresh odometry',shadow:true});
    reply(200,{...latest[7],stamp:latest[1],...health(),shadow:true,
      leveled_body:corrected(latest),level_current:levelOK,offset_m:OFFSET,age_onboard_ms:latest[6]});
  }
  if(latest&&now()-lastReceive<=250)return finish();
  waiters.add(finish);
  timer=setTimeout(finish,8600);
  res.on('close',()=>{clearTimeout(timer);if(waiters.delete(finish))idleUntil=now()+3000});
  startReader();
}
const now=()=>performance.now();
function closeAll(reason){
  telemetry.reset();
  stopVideo();
  latest=null;
  for(const peer of live)peer.close(4001,reason);
  for(const done of waiters)done();
}
function push(peer,row){
  if(peer.readyState!==WebSocket.OPEN)return;
  if(peer.diagnostics){peer.last=now();return}
  if(peer.bufferedAmount>32768){peer.close(4002,'slow receiver');return;}
  try{
    if(!peer.projection){
      peer.ref=references.begin(epoch,peer.referenceKey,peer.override);
      peer.projection=new Projection(peer.ref.anchor,peer.ref.transform);
    }
    const m=peer.projection.project(row);
    if(peer.ref){
      peer.ref.transform??=m.W_T_O;
      m.anchor_type=peer.override?'manual':'room_prior';
      m.anchor=peer.ref.anchor;
      m.position_verified=false;m.heading_verified=false;
      if(peer.local)m.odom_epoch=epoch;
    }
    m.source=peer.source;m.shadow=true;
    m.level_calibration=peer.source==='replay'?'recorded':levelOK?'current':'previous';
    if(!peer.local)delete m.W_T_O;
    if(peer.source==='live'&&peer.local){
      Object.assign(m,health());
      const report=m.camera==='fresh'&&!frame.pending?vision.info:
        {state:m.camera==='fresh'?'syncing':m.camera,stamp:frame?.stamp};
      vision.apply(m,peer.ref,report);
    }
    peer.send(JSON.stringify(m));peer.last=now();
  }catch{peer.close(4001,'invalid sample or reset');}
}
function ingest(line){
  let row;
  try{row=JSON.parse(line)}catch{return}
  if(!Array.isArray(row))return;
  if(row[0]==='H'){
    if(proc!==null&&(proc!==row[2]||epoch!==row[5]))closeAll('FAST-LIO restarted');
    if(epoch!==row[5])vision.reset(row[5]);
    epoch=row[5];
    roundtrip=typeof row[6]==='string'&&Number.isFinite(+row[6])?Math.round(now()-Number(row[6])):null;
    proc=row[2];levelOK=row[3]===true;remoteState=row[4];lastHealth=now();return;
  }
  if(row[0]!=='O'||proc===null)return;
  let body;
  try{body=corrected(row)}catch{closeAll('invalid sample');return}
  if(latest){
    const dt=row[1]-latest[1];
    if(dt===0)return;
    if(dt<0||dt>1.2){closeAll('odometry gap');return}
  }
  latest=row;lastReceive=now();
  telemetry.input(body,epoch);
  vision.input(body);syncFrame();
  for(const peer of live)push(peer,row);
  for(const done of waiters)done();
}
function stopReader(){
  telemetry.reset();
  stopVideo();
  if(!child)return;
  const old=child;child=null;generation++;latest=null;proc=null;levelOK=false;
  lastHealth=-Infinity;old.stdin.end();
  const end=setTimeout(()=>{if(old.exitCode===null&&old.signalCode===null)old.kill('SIGTERM')},2500);
  end.unref();
}
function startReader(){
  if(child||offline)return;
  const gen=++generation;
  child=spawn('ssh',[...sshArgs,runPython(payload)],{stdio:['pipe','pipe','pipe']});
  child.stdin.on('error',()=>{});
  child.stderr.on('data',d=>console.error('SSH:',String(d).slice(0,180).trim()));
  createInterface({input:child.stdout}).on('line',line=>{if(gen===generation)ingest(line)});
  function ended(){if(gen!==generation)return;generation++;child=null;proc=null;lastHealth=-Infinity;closeAll('reader disconnected')}
  child.on('error',ended);child.on('close',ended);
}
const videoBeat=setInterval(cameraTick,125);
const beat=setInterval(()=>{
  if(child&&live.size===0&&waiters.size===0&&now()>=idleUntil)stopReader();
  if(child&&child.stdin.writable)child.stdin.write('poll '+now()+'\n');
  if(latest&&now()-lastReceive>1200)closeAll('stale odometry');
  for(const p of live)if(now()-p.last>9000)p.close(4003,'no odometry');
},500);
function subscribe(ws,source,a,rate,key){
  ws.source=source;ws.referenceKey=key;ws.override=a;ws.projection=source==='replay'?new Projection(a):null;ws.last=now();
  ws.on('error',()=>ws.terminate());
  ws.on('message',()=>ws.close(1008,'read only'));
  let timer;
  ws.on('close',()=>{
    clearTimeout(timer);
    if(live.delete(ws)&&live.size===0)idleUntil=now()+3000;
  });
  if(source==='live'){
    live.add(ws);startReader();
  }else{
    let i=0;
    const t=now();
    function tick(){
      if(ws.readyState!==WebSocket.OPEN)return;
      if(i===record.length){ws.close(1000,'end of replay');return}
      push(ws,record[i++]);
      const delay=i<record.length?(record[i][1]-record[0][1])*1000/rate-(now()-t):100;
      timer=setTimeout(tick,Math.max(0,delay));
    }
    tick()
  }
}
function allowedHost(req){return origins.has('http://'+req.headers.host)}
const types={'.html':'text/html; charset=utf-8','.js':'text/javascript','.css':'text/css','.json':'application/json','.png':'image/png','.glb':'model/gltf-binary','.wasm':'application/wasm','.txt':'text/plain'};
const server=http.createServer((req,res)=>{
  const reply=(code,v)=>{res.writeHead(code,{'Content-Type':'application/json'});res.end(JSON.stringify(v))};
  res.setHeader('Cache-Control','no-store');
  res.setHeader('X-Content-Type-Options','nosniff');
  res.setHeader('Referrer-Policy','no-referrer');
  res.setHeader('Cross-Origin-Resource-Policy','same-origin');
  if(!allowedHost(req))return reply(403,{error:'local only'});
  let path;
  try{path=new URL(req.url,url).pathname}catch{return reply(400,{error:'bad url'})}
  const camera=path==='/api/front.jpg'&&consoleOrigin(req.headers.origin);
  if(path==='/api/telemetry'){
    const o=req.headers.origin;
    if(req.method!=='GET')return reply(405,{error:'read only'});
    if(o&&!origins.has(o)&&!diagnosticOrigin(o)||!o&&req.headers['sec-fetch-site']==='cross-site')return reply(403,{error:'local only'});
    if(diagnosticOrigin(o)){res.setHeader('Access-Control-Allow-Origin',o);res.setHeader('Vary','Origin')}
    return reply(200,telemetry.snapshot());
  }
  if(camera){
    res.setHeader('Access-Control-Allow-Origin',req.headers.origin);
    res.setHeader('Vary','Origin');
    if(req.method==='OPTIONS'){
      res.setHeader('Access-Control-Allow-Methods','GET');
      res.setHeader('Access-Control-Allow-Private-Network','true');
      return reply(200,{ok:true});
    }
  }else if(req.headers.origin&&!origins.has(req.headers.origin))return reply(403,{error:'local only'});
  if(req.method!=='GET')return reply(405,{error:'read only'});
  if(!camera&&path.startsWith('/api/')&&req.headers['sec-fetch-site']==='cross-site')return reply(403,{error:'local only'});
  if(path==='/api/status')return reply(200,{service:'TwinBridge V1',shadow:true,hasRegistration:hasRegistration(),measured:existsSync(join(web,'measured/latest.json')),anchor:references.refs.get('lab')?.anchor??anchor,anchor_type:'room_prior',replay_anchor:replayAnchor,offset_m:OFFSET,
    localization:hasRegistration()?auto?.poll(latest&&freshHealth()&&now()-lastReceive<900?epoch:null):undefined,
    vision:cameraState()==='fresh'&&!frame.pending?vision.info:null,live_clients:live.size,online:!!latest&&now()-lastReceive<1200,reader:!!child,...health(),pages,offline,replay_frames:record.length});
  if(path==='/api/odom')return odom(res,reply);
  if(path==='/api/pano.jpg'||path==='/api/front.jpg')return snapshot(path==='/api/pano.jpg'?'pano':'front',res,reply);
  if(path==='/'||path==='/index.html')path='/interactive.html';
  if(!/^\/[a-zA-Z0-9_./-]+$/.test(path)||path.includes('..')||!types[extname(path)])return reply(404,{error:'not found'});
  let stat;
  try{stat=statSync(join(web,path))}catch{return reply(404,{error:'not found'})}
  if(!stat.isFile())return reply(404,{error:'not found'});
  res.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://*.is.autonavi.com; connect-src 'self' ws://127.0.0.1:8765 ws://localhost:8765 blob: data:; worker-src blob: 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
  res.writeHead(200,{'Content-Type':types[extname(path)],'Content-Length':stat.size});
  createReadStream(join(web,path)).on('error',()=>res.destroy()).pipe(res);
});
server.on('upgrade',(req,socket,head)=>{
  const refuse=(code)=>socket.end('HTTP/1.1 '+code+' Rejected\r\nConnection: close\r\n\r\n');
  if(!allowedHost(req))return refuse(403);
  const origin=req.headers.origin;
  const consolePeer=consoleOrigin(origin);
  if(origin&&!origins.has(origin)&&!consolePeer)return refuse(403);
  if(req.url==='/telemetry'){
    if(origin&&!origins.has(origin)&&!diagnosticOrigin(origin))return refuse(403);
    if(offline)return refuse(503);
    return wss.handleUpgrade(req,socket,head,peer=>{
      peer.diagnostics=true;peer.console=true;
      subscribe(peer,'live');telemetry.connect(peer);
    });
  }
  let a,src,rate,key;
  try{
    const u=new URL(req.url,url);
    if(u.pathname!=='/go2_odom'&&u.pathname!=='/replay')return refuse(404);
    src=u.pathname==='/replay'?'replay':'live';
    if(src==='live'&&offline)return refuse(503);
    const custom=['e','n','u','deg'].some(k=>u.searchParams.has(k));
    if(consolePeer&&custom)return refuse(403);
    a=src==='live'&&!custom?null:readAnchor(u.searchParams,replayAnchor,bounds);
    key=u.searchParams.get('ref');
    if(key!==null&&(!/^[a-z0-9-]{12,50}$/.test(key)||!custom||src!=='live'||origin===pagesOrigin))return refuse(400);
    rate=Number(u.searchParams.get('rate')??1);
    if(![1,2,4].includes(rate))return refuse(400);
  }catch{return refuse(400)}
  wss.handleUpgrade(req,socket,head,ws=>{ws.console=consolePeer;ws.local=!consolePeer;subscribe(ws,src,a,rate,key)});
});
server.on('error',e=>{console.error(e.message);process.exitCode=1;clearInterval(beat);clearInterval(videoBeat)});
server.listen(port,host,()=>{
  const local='http://'+host+':'+server.address().port;
  if(port===0)origins.add(local);
  console.log('TwinBridge V1 · SHADOW  '+local+'/  |  Ctrl+C 退出');
  if(process.argv.includes('--open')&&process.platform==='darwin')execFile('open',[local+'/']);
});
function shutdown(){
  telemetry.stop();
  auto?.stop();
  clearInterval(beat);clearInterval(videoBeat);
  for(const c of wss.clients)c.terminate();
  stopReader();server.close();wss.close()
}
process.once('SIGINT',shutdown);process.once('SIGTERM',shutdown);
