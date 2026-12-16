// A single, supervised, level-floor segment. Never infer free space from missing points.
import {registeredPose} from '../web/fusion.js';
export const rules=Object.freeze({min:.10,max:2.5,heading:20,model:.56,lidar:.47});
const eps=1e-9; // inclusive limits after ENU translation and rotation
const staticRadius=rules.max+rules.model+.12+.04;
const deg=180/Math.PI;
const dist=(p,q)=>Math.hypot(q.x-p.x,q.y-p.y);
function heading(p,q){return Math.abs(Math.atan2(Math.sin(p.yaw-q.yaw),Math.cos(p.yaw-q.yaw)))*deg}
export function endpoint(p,d,a){
  const r=p.yaw+a/deg;
  return {x:p.x+d*Math.cos(r),y:p.y+d*Math.sin(r)};
}
export function relative(p,g){
  const a=g.x-p.x,b=g.y-p.y,c=Math.cos(p.yaw),s=Math.sin(p.yaw);
  const x=a*c+b*s,y=b*c-a*s;
  return {x,y,d:Math.hypot(x,y),angle:deg*Math.atan2(y,x)};
}
export function envelope(t){
  return [t.x,t.y,t.angle,t.d].every(Number.isFinite)&&t.d>=rules.min-eps&&t.d<=rules.max+eps&&Math.abs(t.angle)<=rules.heading+eps;
}
export function clearance(p,g,points,r){
  const u=g.x-p.x,v=g.y-p.y,n=u*u+v*v;
  for(const [x,y] of points){
    const a=x-p.x,b=y-p.y,t=n>1e-10?Math.max(0,Math.min(1,(a*u+b*v)/n)):0;
    if((a-u*t)**2+(b-v*t)**2<r*r)return false;
  }
  return true;
}
export class Safety {
  constructor(m,grid){
    this.m=m;this.mesh=grid.mm.map(([x,y])=>[x/1000,y/1000]);
    this.frames=[];this.poses=[];this.static=[];this.live=[];
    this.recent=0;this.scanAt=0;this.cloudEpoch=null;
  }
  input(raw,now){
    const p=registeredPose(raw,this.m);
    if(!p||raw.age_onboard_ms>250||raw.age_onboard_ms< -50||!Number.isFinite(p.bodyZ))throw Error('里程计过期或周期不符，需重新匹配三楼');
    if(this.p){
      const dt=p.stamp-this.p.stamp;
      if(dt<=0||dt>.45||dist(this.p,p)>.065||heading(this.p,p)>6)throw Error('定位跳变或数据中断');
    }
    this.p=p;this.recent=now;
    this.poses.push(p);this.poses=this.poses.filter(q=>p.stamp-q.stamp<=1.2);
    if(!this.center||dist(this.center,p)>.12){
      // Cover the full path and endpoint footprint even between cache refreshes.
      this.static=this.mesh.filter(([x,y])=>Math.abs(x-p.x)<staticRadius&&Math.abs(y-p.y)<staticRadius);
      this.center=p;
    }
  }
  cloud(msg,now){
    if(!Array.isArray(msg)){
      if(msg.epoch!==this.m.epoch)throw Error('雷达坐标系已变化，请重新匹配');
      this.cloudEpoch=msg.epoch;return;
    }
    if(!this.p)return;
    const [stamp,xyz]=msg;
    if(this.cloudEpoch!==this.m.epoch||!Number.isFinite(stamp)||stamp<=(this.scanStamp||0)||!Array.isArray(xyz)||xyz.length%3||xyz.length>9000||xyz.length<1200||!xyz.every(Number.isSafeInteger))throw Error('雷达数据异常');
    const M=this.m.latest.model_from_odom,p=this.p;
    const floor=this.m.model_enu_from_v2[2][3],c=Math.cos(p.yaw),s=Math.sin(p.yaw);
    const obs=[],patch=[],terrain=[];let ground=0,below=0;
    for(let i=0;i<xyz.length;i+=3){
      const a=xyz[i]*.001,b=xyz[i+1]*.001,d=xyz[i+2]*.001;
      const f=r=>M[r][0]*a+M[r][1]*b+M[r][2]*d+M[r][3];
      const x=f(0),y=f(1),h=f(2)-floor;
      const dx=x-p.x,dy=y-p.y;
      if(dx*dx+dy*dy<=36&&h>=.045&&h<=.97)patch.push([x,y]);
      if(dx*dx+dy*dy<=staticRadius*staticRadius&&(Math.abs(h)<.04||h<-.08))terrain.push([x,y,h]);
      if(dx*dx+dy*dy>2.25)continue;
      const along=dx*c+dy*s,side=dy*c-dx*s;
      if(along>.35&&along<1.2&&Math.abs(side)<.36){
        if(Math.abs(h)<.04)ground++;
        if(h<-.08)below++;
      }
      if(h>=.045&&h<=.97)obs.push([x,y]);
    }
    this.frames.push({stamp,obs,patch,ground,below,terrain});
    this.frames=this.frames.filter(f=>stamp-f.stamp<1.6);
    this.scanStamp=stamp;this.scanAt=now;
    this.live=this.frames.flatMap(f=>f.obs);
  }
  inRoom(p){
    const T=this.m.model_enu_from_v2,a=p.x-T[0][3],b=p.y-T[1][3];
    const x=a*T[0][0]+b*T[1][0],y=a*T[0][1]+b*T[1][1];
    return x>.57&&x<4.72&&y>.57&&y<6.01;
  }
  // Scene validity is also useful on a machine with no controller attached.
  // Never use this alone to authorize motion. check() below owns that gate.
  checkScene(now,requireStill=true){
    const p=this.p;
    if(!p||now-this.recent>300)return '等待新鲜里程计';
    if(!this.inRoom(p)||p.bodyZ-this.m.model_enu_from_v2[2][3]<.30||p.bodyZ-this.m.model_enu_from_v2[2][3]>.56)return '超出三楼实验室验证范围';
    if(p.camera!=='fresh')return '等待机载前视画面';
    if(requireStill&&(this.poses.length<8||this.poses.some(q=>dist(p,q)>.023||heading(p,q)>2)))return '等待机身静止';
    if(!this.scanAt||now-this.scanAt>340||this.frames.length<8||Math.abs(p.stamp-this.scanStamp)>.28)return '雷达和机身时间未对齐';
    if(this.frames.slice(-6).filter(f=>f.ground>=5).length<5||this.frames.some(f=>f.below>=3))return '前方地面观测不足或存在落差';
    if(!this.live.length||!this.static.length)return '缺少障碍数据';
    return '';
  }
  check(now,agent,running=false){
    const scene=this.checkScene(now,!running);
    if(scene)return scene;
    if(!agent||now-agent.received>320)return '等待机载执行器';
    if(!agent.standing)return '机身未站稳';
    if(agent.remote!=='AUTO'||this.p.remote_state!=='AUTO')return '遥控器未就绪 · '+agent.remote;
    if(!(agent.odom>=0&&agent.odom!==null&&agent.odom<.25&&agent.image!==null&&agent.image>=0&&agent.image<.8))return '等待机载相机或运动状态';
    if(!running&&!agent.ready)return '等待机身静止';
    if(!Number.isFinite(agent.ts)||Math.abs(agent.ts-this.p.stamp)>.45)return '雷达和机身时间未对齐';
    return '';
  }
  ranges(){
    const arcs=[];
    for(let a=-20;a<=20;a+=2){
      // Each longer prefix must clear the entire shorter one. Search in cm.
      let lo=Math.round(rules.min*100)-1,hi=Math.round(rules.max*100);
      while(lo<hi){
        const mid=Math.ceil((lo+hi)/2);
        if(this.segment(endpoint(this.p,mid/100,a)))hi=mid-1;
        else lo=mid;
      }
      arcs.push(lo>=rules.min*100?lo:0);
    }
    return arcs;
  }
  // The near-floor check ends at 1.2 m. Check additional 40 cm strips
  // along the requested bearing using the same recent-scan quorum.
  floorAhead(g){
    const p=this.p,d=dist(p,g);
    if(d<=1.2+eps)return true;
    const u=(g.x-p.x)/d,v=(g.y-p.y)/d,n=Math.ceil((d-1.2-eps)/.4);
    let observed=0;
    for(const frame of this.frames.slice(-6)){
      const hits=new Uint16Array(n);
      let drops=0;
      for(const [x,y,h] of frame.terrain||[]){
        const a=x-p.x,b=y-p.y,along=u*a+v*b;
        if(along<1.2||along>=1.2+.4*n||Math.abs(v*a-u*b)>=.36)continue;
        if(h<-.08){if(++drops>=3)return false}
        else hits[Math.floor((along-1.2)/.4)]++;
      }
      if(hits.every(count=>count>=5))observed++;
    }
    return observed>=5;
  }
  segment(g){
    if(!this.inRoom(g))return '终点超出室内范围';
    if(!clearance(this.p,g,this.static,rules.model))return '合并模型内净空不足';
    if(!clearance(this.p,g,this.live,rules.lidar))return '雷达检测到近处障碍';
    // live is cropped at 1.5 m. The existing 6 m patch retains distant returns.
    if(this.frames.some(f=>f.patch&&!clearance(this.p,g,f.patch,rules.lidar)))return '雷达检测到路径障碍';
    if(!this.floorAhead(g))return '远端地面观测不足或存在落差';
    return '';
  }
  preview(g,id,now,generation){
    const p=this.p;
    if(!g||![g.x,g.y].every(Number.isFinite))throw Error('请点选终点');
    const t=relative(p,g);
    if(!envelope(t))throw Error('请选择前方 ±20°、10 cm 至 2.5 m 内的终点');
    const problem=this.segment(g);if(problem)throw Error(problem);
    return {id,origin:{x:p.x,y:p.y,yaw:p.yaw},goal:{x:g.x,y:g.y},...t,until:now+20000,generation};
  }
  confirm(plan,now,generation){
    const t=relative(this.p,plan.goal);
    if(plan.generation!==generation||now>plan.until||dist(this.p,plan.origin)>.015||heading(this.p,plan.origin)>1.5||Math.abs(t.angle-plan.angle)>3||!envelope(t))return '起点变化或预览超时，请重新选点';
    return this.segment(plan.goal);
  }
  monitor(plan){
    const p=this.p;
    if(dist(p,plan.origin)>plan.d+.04||heading(p,plan.origin)>rules.heading+6||dist(p,plan.goal)>plan.d+.035)return '机身偏离预览范围';
    return this.segment(plan.goal);
  }
}
