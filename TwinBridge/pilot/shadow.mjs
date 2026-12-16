// Read-only twin simulation. This module never acquires the SDK or writes to the robot.
import {randomUUID} from 'node:crypto';
import {Planner,distance,timeline,wrap} from './route.mjs';

export class Shadow {
  constructor(safety,spec,sceneHash=safety.m.glb_sha256){
    this.s=safety;
    this.sceneHash=sceneHash;this.map=new Planner(spec,sceneHash);
    this.cells=[];this.patchAt=-Infinity;this.rate=1;this.reset();
  }
  reset(message=''){
    this.plan=null;this.sim=null;this.at=null;this.elapsed=0;this.playing=false;
    this.message=message;this.revisions=0;
  }
  pause(message){
    if(this.playing){this.playing=false;this.message=message}
  }
  problem(now){
    const s=this.s,p=s.p;
    if(!p||now-s.recent>400)return '等待实时机身位置';
    if(!(Math.abs(p.bodyZ-this.map.floor-.43)<.24))return '定位高度与科研楼三层不符';
    if(!s.scanAt||now-s.scanAt>450||s.frames.length<5||Math.abs(p.stamp-s.scanStamp)>.35)return '等待雷达与定位同步';
    return '';
  }
  observations(now){
    if(now-this.patchAt<500)return false;
    this.patchAt=now;
    const counts=new Map();
    for(const f of this.s.frames){
      const ids=new Set();
      for(const [x,y] of f.patch||f.obs||[]){
        const cell=this.map.index({x,y});
        if(cell>=0&&this.map.base[cell]>=3)ids.add(cell);
      }
      for(const cell of ids)counts.set(cell,(counts.get(cell)||0)+1);
    }
    // Use repeated returns to patch the model. Preserve even a single close return.
    const ids=new Set(Array.from(counts).filter(([,n])=>n>=2).map(([i])=>i));
    for(const [x,y] of this.s.live){
      const cell=this.map.index({x,y});
      if(cell>=0&&this.map.base[cell]>=3)ids.add(cell);
    }
    this.cells=[...ids];this.map.patch(this.cells);
    return true;
  }
  // A reference pose may overlap the new furniture's clearance band. Only
  // offer a distinct simulator origin. No connecting motion is implied or exported.
  modelOrigin(p){
    const g=this.map,i=g.index(p);
    if(this.sceneHash===this.s.m.glb_sha256||g.base[i]!==3)return null;
    // The search radius is smaller than the guaranteed empty disk around
    // any candidate. The map, clearance and measured pose never change.
    const r=Math.ceil(.2/g.cell);
    let best=null,limit=.2;
    for(let v=-r;v<=r;v++)for(let u=-r;u<=r;u++){
      const k=i+v*g.w+u;
      if(!g.open(k,false))continue;
      const alt=g.point(k),delta=distance(p,alt);
      if(delta<limit){limit=delta;best={...alt,yaw:p.yaw}}
    }
    return best;
  }
  preview(origin,goal){
    const alt=origin===this.s.p&&this.modelOrigin(origin);
    if(!alt)return this.map.plan(origin,goal);
    const plan=this.map.plan(alt,goal);
    const {x,y,yaw}=origin;
    return {...plan,projectedFrom:{x,y,yaw},gap:distance(origin,alt),modelOnly:true};
  }
  calculate(origin,goal,now,plan=this.preview(origin,goal)){
    plan.id='floor-'+randomUUID();plan.revision=++this.revisions;
    plan.originKind=plan.projectedFrom?'model':origin===this.s.p?'measured':'simulated';
    plan.stamp=this.s.p.stamp;
    this.plan=plan;this.at=timeline(plan);this.elapsed=0;this.sim=null;this.playing=false;
    this.lastPlan=now;this.message='';
  }
  update(now){
    const issue=this.problem(now);
    if(issue){this.pause(issue);return issue}
    const changed=this.observations(now);
    const {plan,sim}=this,p=this.s.p;
    if(!plan||sim?.stage==='complete')return '';
    const moved=!sim&&(distance(plan.projectedFrom||plan.origin,p)>.08||Math.abs(wrap(plan.origin.yaw-p.yaw))>.1);
    if(!changed&&!moved)return '';
    if(!moved&&plan.modelOnly&&(sim||now-this.lastPlan<1600))return '';
    if(!moved&&!plan.modelOnly){
      const from=sim?sim.leg:1;
      if(plan.points.slice(from).every((b,k)=>this.map.visible(k===0&&sim?sim:plan.points[from+k-1],b,true)))return '';
    }
    try{
      const fresh=this.preview(sim||p,plan.goal);
      if(plan.modelOnly&&fresh.modelOnly&&!moved&&!!plan.projectedFrom===!!fresh.projectedFrom){
        this.lastPlan=now;
        plan.blocked=plan.points.slice(1).flatMap((b,i)=>this.map.visible(plan.points[i],b,true)?[]:[i]);
        return '';
      }
      const resume=this.playing&&!fresh.modelOnly;
      this.calculate(sim||p,plan.goal,now,fresh);
      if(sim){
        this.sim=this.at(0);this.playing=resume;this.lastTick=now;
      }
      this.message=this.plan.modelOnly?'近场出现阻挡，已暂停。可单独演练模型路线。':'路线已按最新位置和障碍更新';
    }catch(e){this.reset(e.message)}
    return '';
  }
  fromPage(q,now){
    if(!q||q.op==='ack')return;
    if(q.op==='stop'||q.op==='clear')return this.reset();
    if(q.op==='rate'){if([1,2,4].includes(q.rate))this.rate=q.rate;return}
    if(q.op==='pause')return this.pause('已暂停演练');
    if(q.op!=='pick'&&q.op!=='rehearse')return this.reset('本页只允许规划和孪生演练');
    if(this.update(now))return;
    if(q.op==='pick'){
      this.reset();
      try{this.calculate(this.s.p,q.goal,now)}catch(e){this.reset(e.message)}
      return;
    }
    if(!this.plan||q.id!==this.plan.id||this.playing)return;
    if(this.sim?.stage==='complete'){
      try{this.calculate(this.s.p,this.plan.goal,now)}catch(e){this.reset(e.message)}
      return;
    }
    if(this.plan.modelOnly&&q.modelOnly!==true){this.message='请确认仅演练模型路线';return}
    this.playing=true;this.lastTick=now;this.message='';this.sim=this.at(this.elapsed);
  }
  frame(now){
    const reason=this.update(now),p=this.s.p;
    if(this.playing){
      this.elapsed+=Math.max(0,Math.min(250,now-this.lastTick))*.001*this.rate;
      this.lastTick=now;this.sim=this.at(this.elapsed);
      if(this.sim.stage==='complete')this.playing=false;
    }
    const phase=reason?'waiting':this.playing?'simulating':this.sim?.stage==='complete'?'simulated':
      this.sim?'paused':this.plan?'preview':'ready';
    return {shadow:true,inspect:true,floorPlan:true,scene:this.sceneHash,phase,reason:reason||this.message,
      startConflict:p&&!this.map.open(this.map.index(p),false),
      pose:p&&{x:p.x,y:p.y,yaw:p.yaw,stamp:p.stamp},plan:this.plan,sim:this.sim,rate:this.rate,
      duration:this.at?.(0).duration,cells:this.cells,sensor:!reason,remote:p?.remote_state};
  }
}
