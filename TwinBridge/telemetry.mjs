// Opt-in diagnostics. Keep sensor space independent of any campus anchor.
import {readFileSync, statSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {validMatch,registeredPose} from './web/fusion.js';
import {REFERENCE,checkProjection,NAV} from './web/official.js';
import {closest} from './survey-core.mjs';

export function registration(body,epoch,match){
  if(!body||!match||match.epoch!==epoch)return null;
  const p=registeredPose({...body,frame:'ENU',anchor_type:'room_prior',odom_epoch:epoch,
    source:'live',shadow:true,age_onboard_ms:body.latency,offset_m:.295,W_T_O:{x:0,y:0,z:0,yaw:0}},match);
  if(!p)return null;
  const {x,y,z,yaw,capture}=p;
  return {x,y,z,yaw,capture,frame:'ENU',source:'V2',position_verified:false,heading_verified:false,
    inlier:match.latest.direct.best.inlier,median_m:match.latest.direct.best.median_m};
}

// Read an existing fit only. No scan imports, calibration or anchor writes.
function storedMatch(root){
  let value=null,key='',next=0;
  const file=join(root,'web/fusion/match.json'),glb=join(root,'web/fusion/campus.glb');
  return now=>{
    if(now<next)return value;
    next=now+1500;
    try{
      const v=[file,glb].map(p=>statSync(p).mtimeMs).join('/');
      if(v===key)return value;
      const m=JSON.parse(readFileSync(file));
      if(!validMatch(m,REFERENCE)||createHash('sha256').update(readFileSync(glb)).digest('hex')!==REFERENCE)throw Error();
      checkProjection(JSON.parse(readFileSync(join(root,'web',NAV))),m);
      value=m;key=v;
    }catch{key='';value=null}
    return value;
  };
}

export function bodyCloud(row,poses){
  if(!Array.isArray(row))return null;
  const [stamp,xyz]=row;
  const p=closest(poses,stamp,.09);
  if(!p||!Array.isArray(xyz)||!xyz.length||xyz.length%3||xyz.length>9000||!xyz.every(Number.isSafeInteger))return null;
  const c=Math.cos(p.yaw),s=Math.sin(p.yaw),mm=[];
  for(let i=0;i<xyz.length;i+=3){
    const a=xyz[i]-p.x*1000,b=xyz[i+1]-p.y*1000,h=xyz[i+2]-p.z*1000;
    if(a*a+b*b>36000000||Math.abs(h)>3000)continue;
    mm.push(Math.round(a*c+b*s)||0,Math.round(b*c-a*s)||0,Math.round(h)||0);
  }
  return mm.length?{stamp,skew_ms:Math.round((stamp-p.stamp)*1000),frame:'body_flu',unit:'mm',xyz:mm}:null;
}

export class Telemetry {
  constructor(root,subscribe,health,clock=()=>performance.now()){
    this.getMatch=storedMatch(root);this.subscribe=subscribe;this.health=health;this.clock=clock;
    this.peers=new Set();this.generation=0;this.reset();
  }
  reset(){
    this.poses=[];this.epoch=null;this.received=-Infinity;
    this.clearScan();
  }
  clearScan(){this.cloudEpoch=null;this.row=null;this.scanAt=-Infinity}
  input(p,epoch){
    if(!epoch||!p)return;
    if(epoch!==this.epoch){
      this.poses=[];this.epoch=epoch;
      if(this.cloudEpoch!==epoch)this.clearScan();
    }
    this.received=this.clock();this.poses.push(p);
    if(this.poses.length>32)this.poses.shift();
  }
  connect(peer){
    this.peers.add(peer);
    peer.on('close',()=>{
      this.peers.delete(peer);
      if(!this.peers.size)this.stop();
    });
    if(!this.timer){
      this.timer=setInterval(()=>this.emit(),200);
      this.start();
    }
  }
  start(){
    const generation=++this.generation;
    this.clearScan();
    this.opened=this.clock();
    const retry=()=>{
      if(generation!==this.generation)return;
      this.generation++;
      this.stream?.close();this.stream=null;this.clearScan();
      this.retry=setTimeout(()=>this.start(),1800);
    };
    try{
      this.stream=this.subscribe(row=>{
        if(this.generation!==generation)return;
        if(!Array.isArray(row)){this.cloudEpoch=row?.epoch;this.row=null;return}
        if(!this.cloudEpoch||!Number.isFinite(row[0])||this.row&&row[0]<=this.row[0])return retry();
        if(this.epoch&&this.cloudEpoch!==this.epoch)return retry();
        this.row=row;this.scanAt=this.clock();
      },retry);
    }catch{retry()}
  }
  snapshot(){
    const now=this.clock(),h=this.health(),p=this.poses.at(-1);
    const fresh=!!(p&&h.currentEpoch===this.epoch&&now-this.received<450);
    const first=this.poses[0];
    const hz=fresh&&p.stamp>first.stamp?Math.round(10*(this.poses.length-1)/(p.stamp-first.stamp))/10:0;
    const valid=fresh&&this.cloudEpoch===this.epoch&&now-this.scanAt<450&&Math.abs(this.row?.[0]-p.stamp)<.35;
    const scan=valid?bodyCloud(this.row,this.poses):null;
    const match=fresh&&h.calibration==='current'?this.getMatch(now):null;
    const fit=match?registration(p,this.epoch,match):null;
    return {schema:'twinbridge.telemetry.v1',shadow:true,online:fresh,
      odom:fresh?{...p,hz,frame:'leveled_O',age_ms:Math.round(p.latency+now-this.received)}:null,
      calibration:fresh?h.calibration:'unknown',registration:fit,
      camera:h.camera,remote:h.remote_state,front_stamp:h.front_stamp??null,
      ssh_rtt_ms:fresh?h.rtt??null:null,execution:'read_only',
      lidar:scan?'fresh':this.peers.size?'waiting':'idle',cloud:scan};
  }
  emit(){
    if(this.stream&&this.clock()-Math.max(this.opened,this.scanAt)>5000){
      this.generation++;this.stream.close();this.start();
    }
    const line=JSON.stringify(this.snapshot());
    for(const p of this.peers)if(p.readyState===1&&p.bufferedAmount<64000)p.send(line);
  }
  stop(){
    this.generation++;clearInterval(this.timer);this.timer=null;clearTimeout(this.retry);
    this.stream?.close();this.stream=null;this.clearScan();
  }
}
