// The incoming XYZ values are registered in leveled odometry, independent of
// the virtual lab anchor. Moving that anchor later must also move the scan.
export function closest(poses,stamp,maxSkew=.09){
  if(!Number.isFinite(stamp))return;
  let best,delta=maxSkew;
  for(const p of poses){
    const d=Math.abs(p.stamp-stamp);
    if(d<=delta){best=p;delta=d}
  }
  return best;
}
export function localBody(p){
  const t=p.W_T_O,c=Math.cos(t.yaw),s=Math.sin(t.yaw),x=p.x-t.x,y=p.y-t.y;
  return {x:c*x+s*y,y:-s*x+c*y,z:p.z-t.z,yaw:Math.atan2(Math.sin(p.yaw-t.yaw),Math.cos(p.yaw-t.yaw))};
}
export function buildSurvey(meta,scans,poses){
  if(!meta||!poses.length||!meta.epoch||poses.some(p=>p.odom_epoch!==meta.epoch||!p.shadow||p.source!=='live'))
    throw Error('里程计周期不一致，已丢弃本次采样');
  const grid=new Map(),pairs=[],hist=new Map(),cell=50;
  let count=0,previous=0;
  for(const [stamp,xyz] of scans){
    if(!Number.isFinite(stamp)||stamp<=previous||xyz.length%3||xyz.length>9000||!xyz.every(Number.isSafeInteger))
      throw Error('点云格式或时序异常');
    previous=stamp;
    const p=closest(poses,stamp,.025);
    if(!p)continue;
    const body=localBody(p);
    pairs.push({stamp,seq:p.seq,skew_ms:Math.round(1000*(p.stamp-stamp))});
    for(let i=0;i<xyz.length;i+=3){
      const x=xyz[i],y=xyz[i+1],z=xyz[i+2];
      const d=Math.hypot(x-body.x*1000,y-body.y*1000);
      if(d<500||d>12000||Math.abs(z-body.z*1000)>4000)continue;
      const k=[x,y,z].map(v=>Math.floor(v/cell)).join(',');
      const h=Math.round(z/20);
      if(d<5500)hist.set(h,(hist.get(h)||0)+1);
      if(!grid.has(k)&&grid.size<150000)grid.set(k,[x,y,z]);
      count++;
    }
  }
  if(pairs.length<10||pairs.length<.8*scans.length||grid.size<100)throw Error('有效点云或同步帧不足');
  // A local floor estimate aids display only. Never feed back into W_T_O or planning.
  const prior=Math.round((Number.isFinite(meta.floor)?meta.floor:-.43)*50);
  let peak=prior,n=0;
  for(const [h,v] of hist)if(Math.abs(h-prior)<=9&&v>n){peak=h;n=v}
  const floor=n>=30?peak*20:prior*20;
  const path=poses.filter(p=>p.stamp>=pairs[0].stamp-.1&&p.stamp<=pairs.at(-1).stamp+.1).map(p=>({
    stamp:p.stamp,seq:p.seq,body_O:localBody(p),W_T_O:p.W_T_O,level_calibration:p.level_calibration,
    vision_stamp:p.vision?.stamp,vision_state:p.vision?.state
  }));
  const summary={schema:'twinbridge.scan.v1',shadow:true,epoch:meta.epoch,
    frame:'leveled_O',units:'mm',first:pairs[0].stamp,last:pairs.at(-1).stamp,
    voxel_mm:cell,floor_mm:floor,floor_source:n>=30?'local_peak':'calibration_prior',
    position_verified:false,heading_verified:false,level_calibration:path[0].level_calibration,
    scans:scans.length,paired:pairs.length,max_skew_ms:Math.max(...pairs.map(k=>Math.abs(k.skew_ms))),
    samples:count,points:grid.size,truncated:grid.size>=150000};
  return {summary,xyz:Array.from(grid.values()).flat(),pairs,path};
}
export function ply(xyz){
  const lines=['ply','format ascii 1.0','comment leveled_O metres','element vertex '+xyz.length/3,
    'property float x','property float y','property float z','end_header'];
  for(let i=0;i<xyz.length;i+=3)lines.push([xyz[i]/1000,xyz[i+1]/1000,xyz[i+2]/1000].join(' '));
  return lines.join('\n')+'\n';
}
