import {WebSocket} from 'ws';
const s=new WebSocket('ws://127.0.0.1:8765/go2_odom'), observations=[],views=new Map(), rest=[];
s.onmessage=e=>{const p=JSON.parse(e.data);observations.push(p);if(p.vision?.features)views.set(p.vision.stamp,p.vision)};
s.onclose=e=>console.log('ws closed',e.code,e.reason);
s.onerror=e=>console.log('ws error',e.message);
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const t=Date.now();
while(Date.now()-t<40000){
 try{let r=await fetch('http://127.0.0.1:8765/api/odom',{signal:AbortSignal.timeout(1800)});let j=await r.json();if(j.leveled_body)rest.push(j.leveled_body)}catch{}
 await delay(1000)
}
s.close();
const quant=(a,q)=>a.toSorted((a,b)=>a-b)[Math.floor((a.length-1)*q)];
const range=(a)=>[0,.5,.95,1].map(q=>quant(a,q));
const count=a=>Object.fromEntries([...new Set(a)].map(k=>[k,a.filter(x=>x===k).length]));
const diff=(p,q)=>({secs:q.stamp-p.stamp,mm:Math.hypot(q.x-p.x,q.y-p.y)*1000,zmm:(q.z-p.z)*1000,deg:(q.yaw-p.yaw)*180/Math.PI});
const median=a=>Object.fromEntries(['x','y','z','yaw','stamp'].map(k=>[k,quant(a.map(p=>p[k]),.5)]));
const v=Array.from(views.values()),matches=v.filter(f=>f.state==='matched'),o=observations;
if(o.length)console.log(JSON.stringify({n:o.length,hz:(o.length-1)/(o.at(-1).stamp-o[0].stamp),duration:o.at(-1).stamp-o[0].stamp,epoch:count(o.map(p=>p.odom_epoch)),camera:count(o.map(p=>p.camera)),remote:count(o.map(p=>p.remote_state)),age_ms:range(o.map(p=>p.age_onboard_ms)),diff:diff(o[0],o.at(-1)),diffMed:diff(median(o.slice(0,50)),median(o.slice(-50))),xy_mm:range(o.map(p=>diff(median(o),p).mm)),views:v.length,states:count(v.map(f=>f.state)),keys:count(v.map(f=>f.key)),inliers:range(matches.map(f=>f.inliers)),residual_mm:range(matches.map(f=>f.residual_m*1000)),last:v.at(-1),updates:count(o.map(p=>p.vision?.updates))}));
if(rest.length)console.log(JSON.stringify({samples:rest.length,comparedToFirst:diff(rest[0],median(rest)),sampleRange:range(rest.map(p=>diff(rest[0],p).mm)),med:median(rest)}));
