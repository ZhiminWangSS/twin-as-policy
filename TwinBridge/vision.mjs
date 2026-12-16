// Viewpoint recognition in the leveled odometry frame, shared across local
// clients. Never overwrite raw FAST-LIO, a survey point, elevation or yaw.
import {wrap} from './transform.mjs';
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
const angle=(a,b)=>Math.abs(wrap(a.yaw-b.yaw));
const name=k=>'K'+String(k).padStart(2,'0');
export class Vision {
  constructor(){this.reset(null)}
  reset(epoch){
    if(this.epoch!==epoch){
      this.epoch=epoch;
      this.shift={x:0,y:0};this.updates=0;
    }
    this.frames=new Map();this.poses=[];this.pending=null;
    this.info=null;this.lastStamp=-Infinity;this.breakRun();
  }
  breakRun(){this.hits=0;this.target=null}
  input(p){
    this.poses.push(p);
    if(this.poses.length>35)this.poses.shift();
  }
  observe(f){
    const latest=this.poses.at(-1);
    const info=this.info={stamp:f.stamp,features:f.features,fetch_ms:f.fetch_ms,
      state:'unsynced',keyframes:this.frames.size};
    if(!latest||!(f.stamp>this.lastStamp)||!(f.fetch_ms>=0&&f.fetch_ms<=160)||
       Math.abs(latest.stamp-f.stamp)>.8){
      this.breakRun();return false;
    }
    if(f.stamp-this.lastStamp>2.2)this.breakRun();
    this.lastStamp=f.stamp;
    const p=this.poses.reduce((a,b)=>Math.abs(a.stamp-f.stamp)<Math.abs(b.stamp-f.stamp)?a:b);
    info.sync_ms=Math.round((p.stamp-f.stamp)*1000);
    const window=this.poses.filter(q=>q.stamp>=p.stamp-.6&&q.stamp<=p.stamp+.15);
    if(Math.abs(info.sync_ms)>90||window.length<4||p.stamp-window[0].stamp<.32){
      this.breakRun();return false;
    }
    if(!f.useful){this.breakRun();info.state='low_texture';return false}
    const estimated={x:p.x+this.shift.x,y:p.y+this.shift.y,z:p.z,yaw:p.yaw};
    const list=[...this.frames.values()];
    // A visual miss far from a keyframe arms at most one correction on return.
    for(const k of list)if(!f.matches.some(m=>m.key===k.seq)&&
        (distance(k,estimated)>.75||angle(k,p)>.65))k.away=true;
    if(window.some(q=>distance(p,q)>.022||angle(p,q)>.018||Math.abs(p.z-q.z)>.03)){
      this.breakRun();info.state='moving';return false;
    }
    if(f.matches.length===0){
      this.breakRun();info.state='searching';
      if(list.length<24&&list.every(k=>distance(k,estimated)>.68||angle(k,p)>.52)){
        const id=name(list.length+1);
        this.frames.set(f.seq,{...estimated,seq:f.seq,id,away:false});
        Object.assign(info,{state:'created',key:id,keyframes:list.length+1});
        return true;
      }
      return false;
    }
    const [m]=f.matches,k=this.frames.get(m.key);
    if(!k||f.matches.length!==1){
      this.breakRun();info.state='ambiguous';return false;
    }
    const gap=distance(k,estimated);
    Object.assign(info,{key:k.id,inliers:m.inliers,median_px:m.median_px,
      p90_px:m.p90_px,ratio:m.ratio,residual_m:gap});
    if(!(m.inliers>=40&&m.ratio>=.72&&m.median_px<=3&&m.p90_px<=6)||
        gap>.4||angle(k,p)>.105||Math.abs(k.z-p.z)>.15){
      this.breakRun();info.state='rejected';return false;
    }
    info.state='matched';
    if(!k.away||m.inliers<65||m.median_px>1.5||m.p90_px>3){
      this.breakRun();return false;
    }
    if(this.target!==k||distance(this.first,p)>.025||angle(this.first,p)>.018){
      this.first=p;this.target=k;this.hits=0;
    }
    info.hits=++this.hits;info.state='confirming';
    if(this.hits<3)return false;
    k.away=false;this.breakRun();info.state='revisited';
    if(gap>.03){
      const gain=Math.min(.5,.1/gap);
      this.shift={x:this.shift.x+gain*(k.x-estimated.x),y:this.shift.y+gain*(k.y-estimated.y)};
      info.applied_m=gain*gap;info.state='adjusted';this.updates++;
    }
    return false;
  }
  // Compose translation into W_T_O once. A newly picked manual reference
  // starts at the exact requested point even after an earlier correction.
  apply(m,ref,report){
    ref.baseline??=this.shift;
    const dx=this.shift.x-ref.baseline.x,dy=this.shift.y-ref.baseline.y;
    const t=m.W_T_O,c=Math.cos(t.yaw),s=Math.sin(t.yaw);
    const east=c*dx-s*dy,north=s*dx+c*dy;
    m.x+=east;m.y+=north;
    m.W_T_O={...t,x:t.x+east,y:t.y+north};
    m.vision={source:'go2_front',...report,updates:this.updates,
      east_shift_m:east,north_shift_m:north};
  }
}
