// A registration is a display-only observation, scoped to one odometry epoch
// and one exact model. Do not apply the lidar-to-body lever arm again.
import {localPose} from './scene-math.js';

const wrap=a=>Math.atan2(Math.sin(a),Math.cos(a));
const vector=(a,n)=>Array.isArray(a)&&a.length===n&&a.every(Number.isFinite);
export function validMatch(m,digest){
  const a=m?.first,b=m?.latest;
  if(m?.schema!=='twinbridge.fusion.1'||m.shadow!==true||m.control!==false||m.verified!==false||
    m.storey!==3||m.accepted!==true||!m.epoch||!digest||digest!==m.glb_sha256||
    !(m.repeat?.distance_m<.15&&m.repeat?.angle_deg<3&&a?.summary?.last<b?.summary?.first)||
    !/^[0-9]+$/.test(b.capture)||m.points!=='scan-'+b.capture+'.json'||
    !Number.isFinite(m.model_enu_from_v2?.[2]?.[3]))return false;
  for(const r of [a,b]){
    if(r.summary.epoch!==m.epoch||!r.summary.shadow||r.summary.frame!=='leveled_O'||!r.accepted||
      !r.direct?.accepted||!r.via_r003?.accepted||!['geometry','local','cross','floor','sync'].every(k=>r.checks?.[k]===true)||
      !(r.direct.best?.inlier>=.68&&r.direct.best.median_m<=.115&&r.direct.margin>=.10)||
      !vector(r.pose,4)||!vector(r.body_odom,4)||!Number.isFinite(r.stamp)||
      r.model_from_odom?.length!==4||!r.model_from_odom.every(row=>vector(row,4)))return false;
    const q=localPose({source:'live',shadow:true,age_onboard_ms:0,odom_epoch:m.epoch,
      x:r.body_odom[0],y:r.body_odom[1],z:r.body_odom[2],yaw:r.body_odom[3],W_T_O:{x:0,y:0,z:0,yaw:0}},
      {epoch:m.epoch,shadow:true,frame:'lab_metric',local_from_odom:r.model_from_odom});
    if(!q||q.some((x,i)=>Math.abs(x-r.pose[i])>1e-5))return false;
  }
  return true;
}

export function reference(m){
  const [x,y,,yaw]=m.latest.pose;
  return {x,y,z:m.model_enu_from_v2[2][3],yaw};
}

function projected(p,m,[x,y,bodyZ,yaw]){
  const F=m.latest.model_from_odom,anchor=reference(m);
  // The UI's z denotes the contact plane. Keep the full mapped reference height separately.
  const z=anchor.z+(bodyZ-m.latest.pose[2]);
  const W_T_O={x:F[0][3],y:F[1][3],z:F[2][3],yaw:Math.atan2(F[1][0],F[0][0])};
  return {...p,anchor,anchor_type:'fusion',x,y,z,bodyZ,yaw,W_T_O,model_from_odom:F,
    delta_yaw:wrap(yaw-anchor.yaw),capture:m.latest.capture,position_verified:false,heading_verified:false};
}

export function registeredPose(p,m){
  if(!m?.accepted||m.control!==false||!m.shadow||p?.anchor_type!=='room_prior'||p?.frame!=='ENU'||
     p.offset_m!==.295||!Number.isFinite(p.stamp)||p.stamp<m.latest.summary.first)return null;
  const q=localPose(p,{frame:'lab_metric',shadow:true,epoch:m.epoch,local_from_odom:m.latest.model_from_odom});
  return q?projected(p,m,q):null;
}

export function snapshot(m){
  const r=m.latest;
  return projected({frame:'ENU',source:'match',seq:1,stamp:r.stamp,shadow:true,offset_m:.295,
    odom_epoch:m.epoch,level_calibration:r.summary.level_calibration},m,r.pose);
}
