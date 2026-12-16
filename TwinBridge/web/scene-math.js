// Rendering hints for the lab floor. Keep all telemetry and CSV values intact.
export function labStance(p,anchor) {
  const dh=p.z-anchor.z;
  if(!['live','match'].includes(p.source)||!['fusion','room_prior'].includes(p.anchor_type)||anchor.z<7||
     dh<-.24||dh>.06)return {floor:p.z,feet:null,estimated:false};
  const leg=Math.max(.098,.315+dh);
  const feet=[.185,-.13,-leg,.185,.13,-leg,-.19,-.13,-leg,-.19,.13,-leg];
  return {floor:anchor.z,feet,estimated:Math.abs(dh)>.04};
}

export function validateScan(scan,pose){
  if(!pose?.shadow||pose.source!=='live'||!pose.odom_epoch||scan?.epoch!==pose.odom_epoch)
    throw Error('这份点云属于另一轮里程计。请重新采样。');
  if(scan.schema!=='twinbridge.scan.v1'||scan.frame!=='leveled_O'||scan.units!=='mm'||
     !Number.isFinite(scan.last)||!Number.isFinite(scan.floor_mm)||!Number.isInteger(scan.points)||
     scan.points<1||scan.points>150000||!Array.isArray(scan.xyz)||scan.xyz.length!==3*scan.points||
     !scan.xyz.every(v=>Number.isSafeInteger(v)&&Math.abs(v)<2000000))
    throw Error('点云格式无效，请重新采样。');
}

// Rigid, ground-level transform. Inputs already refer to the body centre.
export function v2Pose([x,y,z,a],report){
  const m=report.v2_from_lab,theta=Math.atan2(m[1][0],m[0][0]);
  return [m[0][0]*x+m[0][1]*y+m[0][3],m[1][0]*x+m[1][1]*y+m[1][3],z,
    Math.atan2(Math.sin(a+theta),Math.cos(a+theta))];
}

export function localPose(p,data){
  const t=p.W_T_O;
  if(!data.epoch||data.frame!=='lab_metric'||!data.shadow||!p.shadow||p.source!=='live'||p.odom_epoch!==data.epoch)return null;
  if(![p.x,p.y,p.z,p.yaw,p.age_onboard_ms,t?.x,t?.y,t?.z,t?.yaw].every(Number.isFinite)
      ||p.age_onboard_ms>650||p.age_onboard_ms< -100)return null;
  const x=p.x-t.x,y=p.y-t.y,C=Math.cos(t.yaw),S=Math.sin(t.yaw);
  const mv=v=>data.local_from_odom.map(row=>row.reduce((sum,k,j)=>sum+k*v[j],0));
  const q=mv([C*x+S*y,-S*x+C*y,p.z-t.z,1]);
  const u=mv([Math.cos(p.yaw-t.yaw),Math.sin(p.yaw-t.yaw),0,0]);
  if(!q.every(Number.isFinite)||!u.every(Number.isFinite))return null;
  return [q[0],q[1],q[2],Math.atan2(u[1],u[0])];
}
