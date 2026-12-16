// Local-only companion. The original 8765 listener stays read-only. No HTTP motion endpoint.
import http from 'node:http';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {WebSocket,WebSocketServer} from 'ws';
import {validMatch} from './web/fusion.js';
import {agent,cloud} from './pilot/transport.mjs';
import {Safety} from './pilot/safety.mjs';
import {Control} from './pilot/controller.mjs';
import {listenForProposals} from './pilot/tap-link.mjs';
import {CAMPUS,NAV,verifyMap,checkProjection} from './web/official.js';
import {Shadow} from './pilot/shadow.mjs';
const raw=f=>readFileSync(new URL(f,import.meta.url)),json=f=>JSON.parse(raw(f));
const hash=f=>createHash('sha256').update(raw(f)).digest('hex');
const inspect=!(process.argv.length===3&&process.argv[2]==='--operator');
const origin='http://127.0.0.1:8766';
const clock=()=>performance.now();
let session=null,previewSession=null;
let siteOperator=null;
const socketPath=process.env.TWINBRIDGE_TAP_SOCKET;
const proposals=!inspect&&socketPath?listenForProposals(socketPath,()=>siteOperator):null;
const server=http.createServer((req,res)=>{
  const reject=()=>{res.writeHead(403);res.end()};
  if(req.headers.host!=='127.0.0.1:8766'||req.method!=='GET'||(req.headers.origin&&req.headers.origin!==origin))return reject();
  if(req.url!=='/health'){
    // Separate operator origin. Only fetch known read-only UI resources, never forward credentials.
    const resource=req.url.split('?')[0];
    if(!/^\/[a-zA-Z0-9_.\/-]*$/.test(resource)||resource.includes('..')||resource.includes('//'))return reject();
    if(resource.startsWith('/api/')&&(!['/api/front.jpg','/api/status'].includes(resource)||req.headers['sec-fetch-site']==='cross-site'))return reject();
    if(resource!=='/'&&!resource.startsWith('/api/')&&!/\.(js|glb|json|wasm|png|css)$/.test(resource))return reject();
    const upstream=http.get({hostname:'127.0.0.1',port:8765,path:resource,timeout:4500},r=>{
      res.writeHead(r.statusCode,{
        'Content-Type':r.headers['content-type']||'application/octet-stream',
        'Cache-Control':'no-store','Referrer-Policy':'no-referrer','Cross-Origin-Resource-Policy':'same-origin',
        'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY',
        'Content-Security-Policy':"default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' ws://127.0.0.1:8766 blob: data:; worker-src blob: 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
      });
      r.on('error',()=>res.destroy());r.pipe(res);
    });
    upstream.on('timeout',()=>upstream.destroy());
    upstream.on('error',()=>{if(!res.headersSent)res.writeHead(503,{'Content-Type':'text/plain; charset=utf-8'});res.end('请先启动 TwinBridge 只读工作台。')});
    return;
  }
  res.writeHead(200,{'Content-Type':'application/json','Cache-Control':'no-store','Cross-Origin-Resource-Policy':'same-origin'});
  res.end(JSON.stringify({service:'TwinBridge Pilot',inspect,busy:!!session,preview:!!previewSession,version:3}));
});
const wss=new WebSocketServer({noServer:true,maxPayload:1024,perMessageDeflate:false});
server.on('upgrade',(req,socket,head)=>{
  if(req.headers.origin===origin&&req.headers.host==='127.0.0.1:8766'&&req.url==='/go2_odom'){
    return wss.handleUpgrade(req,socket,head,peer=>{
      const ws=new WebSocket('ws://127.0.0.1:8765/go2_odom',{handshakeTimeout:3500,origin:'http://127.0.0.1:8765'});
      ws.on('message',b=>{if(peer.readyState===1&&peer.bufferedAmount<16384)peer.send(b.toString());else ws.close()});
      ws.on('close',()=>peer.close(4001,'source closed'));ws.on('error',()=>peer.close());
      peer.on('close',()=>ws.close());peer.on('error',()=>ws.close());peer.on('message',()=>peer.close(1008));
    });
  }
  const preview=req.url==='/shadow';
  if(req.headers.origin!==origin||req.headers.host!=='127.0.0.1:8766'||(!preview&&req.url!=='/pilot')||session||previewSession){
    socket.end('HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n');return;
  }
  wss.handleUpgrade(req,socket,head,peer=>{
    try{if(preview)openShadow(peer);else open(peer)}catch(err){console.error(err.message);peer.close(4003,'preflight failed')}
  });
});
function verifiedScene(){
  const m=json('web/fusion/match.json'),grid=json('pilot/lab.json'),digest=hash('web/fusion/campus.glb');
  if(!validMatch(m,digest)||grid.glb!==digest||grid.cell!==.025||grid.mm.length<1000)throw Error('model mismatch');
  return new Safety(m,grid);
}
function openShadow(peer){
  const safety=verifiedScene(),bytes=raw('web/'+NAV),spec=JSON.parse(bytes);
  verifyMap(spec,hash('web/'+CAMPUS),createHash('sha256').update(bytes).digest('hex'));
  checkProjection(spec,safety.m);
  const view=new Shadow(safety,spec,spec.glb);
  const odom=new WebSocket('ws://127.0.0.1:8765/go2_odom',{handshakeTimeout:3500,origin:'http://127.0.0.1:8765'});
  let stopped=false,lidar,timer,lastPage=clock(),scanStart=clock(),serial=0;
  function send(frame){
    if(peer.readyState===WebSocket.OPEN&&peer.bufferedAmount<32000)peer.send(JSON.stringify(frame));
  }
  function close(reason){
    if(stopped)return;
    stopped=true;clearInterval(timer);
    if(reason)send({shadow:true,inspect:true,floorPlan:true,phase:'failed',reason});
    lidar?.close();odom.close();
    if(previewSession===close)previewSession=null;
    if(peer.readyState===WebSocket.OPEN)peer.close(1000);
  }
  function scans(){
    const index=++serial;
    lidar?.close();
    if(lidar){
      view.pause('雷达订阅更新，演练已暂停');safety.frames=[];safety.scanAt=0;safety.cloudEpoch=null;
    }
    scanStart=clock();
    lidar=cloud(frame=>{
      if(stopped||index!==serial)return;
      try{safety.cloud(frame,clock())}catch(e){close(e.message)}
    },()=>{if(index===serial)close('点云中断，请重新连接')});
  }
  odom.on('message',b=>{try{safety.input(JSON.parse(b),clock())}catch(e){close(e.message)}});
  odom.on('close',()=>close('里程计已断开，请重新连接'));
  odom.on('error',()=>close('定位连接失败'));
  peer.on('error',()=>close());peer.on('close',()=>close());
  peer.on('message',b=>{
    try{
      const q=JSON.parse(b);
      if(q.op==='ack'){
        if(!q.visible||q.epoch!==safety.m.epoch||q.capture!==safety.m.latest.capture||
           !Number.isFinite(q.stamp)||!safety.p||Math.abs(safety.p.stamp-q.stamp)>.32)view.pause('请确认页面已在前台并与定位同步');
        lastPage=clock();
      }else view.fromPage(q,clock());
    }catch{close('演练通信数据异常')}
  });
  previewSession=close;
  scans();
  timer=setInterval(()=>{
    const now=clock();
    if(now-lastPage>3000)return close('演练页面已离线，请重新连接');
    if(now-scanStart>165000&&(!view.playing||now-scanStart>175000))scans();
    send(view.frame(now));
  },100);
}
function open(peer){
  const safety=verifiedScene();
  const send=q=>{if(peer.readyState===WebSocket.OPEN&&peer.bufferedAmount<32000)peer.send(JSON.stringify(q))};
  let disposed=false,agentClosed=false,started=clock(),noClient=started;
  const operator=new Control(safety,inspect,send,msg=>rx.send(msg));
  const rx=agent(inspect,q=>operator.fromRobot(q,clock()),()=>{
    agentClosed=true;
    if(!disposed&&!operator.terminal)fail(operator.active?'机载连接中断，请立即遥控接管':'机载执行器不可用或被占用');
    if(disposed&&session===dispose)session=null;
  });
  const odom=new WebSocket('ws://127.0.0.1:8765/go2_odom',{handshakeTimeout:3500,origin:'http://127.0.0.1:8765'});
  odom.on('error',()=>fail('只读定位服务连接失败'));
  odom.on('close',()=>fail('定位连接已断开'));
  odom.on('message',bytes=>{
    try{safety.input(JSON.parse(bytes),clock())}catch(e){fail(e.message)}
  });
  const lidar=cloud(frame=>{
    try{safety.cloud(frame,clock())}catch(e){fail(e.message)}
  },()=>fail('雷达连接结束，请重新预检'));
  function fail(reason){
    if(disposed||operator.terminal)return;
    operator.finish(reason+(operator.active?'，请现场接管':''));
  }
  function dispose(){
    if(disposed)return;
    disposed=true;clearInterval(timer);
    proposals?.update(operator,true);
    if(siteOperator===operator)siteOperator=null;
    operator.stop('页面已关闭');rx.close();lidar.close();odom.close();
    if(agentClosed&&session===dispose)session=null;
    if(peer.readyState===WebSocket.OPEN)peer.close(1000);
  }
  session=dispose;
  siteOperator=operator;
  let lastSend=0,expired=0;
  const timer=setInterval(()=>{
    const now=clock();
    if(now-noClient>2500||now-started>170000&&!operator.active)fail('预检已过期，请重新连接');
    if(now-started>18000&&!operator.agent)fail('机载预检超时');
    if(now-lastSend>=90){operator.update(now);lastSend=now}
    else operator.watch(now);
    proposals?.update(operator);
    if(operator.terminal){
      expired||=now;
      if(now-expired>500)dispose();
    }
  },40);
  peer.on('message',b=>{
    try{
      const q=JSON.parse(b);
      if(q.op==='ack')noClient=clock();
      operator.fromPage(q,clock());
      proposals?.update(operator);
    }catch{fail('通信数据异常')}
  });
  peer.on('error',dispose);peer.on('close',dispose);
}
server.listen(8766,'127.0.0.1',()=>console.log('TwinBridge Pilot · '+(inspect?'只读预检':'操作员点选后手动启动')+' · http://127.0.0.1:8766/'));
function shutdown(){session?.();previewSession?.();proposals?.close();for(const peer of wss.clients)peer.terminate();server.close();wss.close()}
process.once('SIGINT',shutdown);process.once('SIGTERM',shutdown);
