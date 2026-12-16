// Private local proposal channel. Only the operator page owns start and lease.
import net from 'node:net';
import {isAbsolute,dirname} from 'node:path';
import {chmodSync,statSync} from 'node:fs';
import {endpoint,envelope,relative} from './safety.mjs';

export function propose(ctrl,req,now){
  const p=ctrl.s.p;
  if(ctrl.inspect||ctrl.active||ctrl.terminal||ctrl.plan||!p)throw Error('no free operator');
  if(p.level_calibration!=='current')throw Error('level not current');
  if(req.epoch!=null||req.stamp!=null){
    if(req.epoch!==ctrl.s.m.epoch||!Number.isFinite(req.stamp)||Math.abs(p.stamp-req.stamp)>.85)
      throw Error('observation expired');
  }
  const {dx:x,dy:y,dtheta}=req,d=Math.hypot(x,y),a=Math.atan2(y,x),angle=a*180/Math.PI;
  if(!envelope({x,y,d,angle})||!Number.isFinite(dtheta)||Math.abs(dtheta-a)>1e-5)
    throw Error('unsupported step');
  ctrl.fromPage({op:'pick',goal:endpoint(p,d,angle)},now);
  if(!ctrl.plan)throw Error(ctrl.message||'preflight failed');
  ctrl.plan.source='TAP';
  ctrl.plan.clientSeen=now;
  return ctrl.plan;
}

export function listenForProposals(path,operator,clock=()=>performance.now()){
  if(!isAbsolute(path))throw Error('TAP socket requires an absolute path');
  const parent=statSync(dirname(path));
  if(!parent.isDirectory()||parent.uid!==process.getuid()||(parent.mode&0o077))throw Error('use a private socket directory (0700)');
  let ticket=null;
  const server=net.createServer(socket=>{
    socket.setTimeout(1800);
    socket.setEncoding('utf8');
    let buf='',done=false;
    function reply(id,state,reason,released=false,measured=null){
      if(done)return;
      done=true;
      if(ticket?.socket===socket)ticket=null;
      socket.end(JSON.stringify({id,state,reason,released,measured})+'\n');
    }
    function abort(){
      if(ticket?.socket===socket){
        const {ctrl,plan}=ticket;
        ticket=null;
        if(ctrl.active===plan||ctrl.plan===plan)ctrl.stop('TAP 连接中断');
      }
      socket.destroy();
    }
    socket.on('close',abort);socket.on('timeout',abort);socket.on('error',abort);
    socket.on('data',chunk=>{
      if(done)return;
      buf+=chunk;
      if(buf.length>1024)return abort();
      while(buf.includes('\n')&&!done){
        const i=buf.indexOf('\n');
        let q;
        try{q=JSON.parse(buf.slice(0,i))}catch{return abort()}
        buf=buf.slice(i+1);
        if(typeof q?.id!=='string'||!/^[0-9a-f]{32}$/.test(q.id))return abort();
        if(ticket?.socket===socket){
          if(q.op==='status'&&q.id===ticket.id){
            if(clock()-ticket.plan.clientSeen>600)return abort();
            ticket.plan.clientSeen=clock();continue;
          }
          if(q.op!=='cancel'||q.id!==ticket.id)return abort();
          ticket.ctrl.stop('TAP 已请求取消');
          continue;
        }
        const ctrl=operator();
        if(q.op!=='propose'||ticket||!ctrl)return reply(q.id,'rejected','operator unavailable');
        try{
          const plan=propose(ctrl,q,clock());
          socket.setTimeout(30000);
          ticket={socket,ctrl,plan,id:q.id,reply};
        }catch(e){reply(q.id,'rejected',e.message)}
      }
    });
  });
  server.on('error',err=>console.error('TAP proposal socket unavailable:',err.message));
  server.listen(path,()=>chmodSync(path,0o600));
  function update(ctrl,disconnect=false){
    if(!ticket||ticket.ctrl!==ctrl)return;
    const {id,plan,reply}=ticket;
    if(disconnect||ctrl.terminal){
      const phase=ctrl.terminal?ctrl.phase:'unconfirmed';
      const p=ctrl.s.p,delta=p.yaw-plan.origin.yaw;
      const {x,y}=relative(plan.origin,p);
      const measured=clock()-ctrl.s.recent<300?{dx:x,dy:y,dtheta:Math.atan2(Math.sin(delta),Math.cos(delta)),stamp:p.stamp}:null;
      reply(id,phase,ctrl.message,phase==='done'||phase==='stopped',measured);
    }else if(ctrl.plan!==plan&&ctrl.active!==plan){
      reply(id,'cancelled',ctrl.message||'proposal replaced');
    }else if(clock()-plan.clientSeen>600){
      ctrl.stop('TAP 客户端中断');
    }else if(ctrl.s.p?.level_calibration!=='current'){
      ctrl.stop('整平标定失效');
    }
  }
  return {server,update,close(){
    if(ticket){
      ticket.ctrl.stop('TAP 服务关闭');
      update(ticket.ctrl,true);
    }
    server.close();
  }};
}
