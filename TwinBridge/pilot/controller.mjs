import {randomBytes} from 'node:crypto';
import {relative,rules} from './safety.mjs';
const id=()=>randomBytes(16).toString('hex');
// Only the socket that requested and received the one-use preview can start.
// Each process serves at most one physical attempt, including a failed one.
export class Control {
  constructor(safety,inspect,send,write){
    this.s=safety;this.inspect=inspect;this.send=send;this.write=write;
    this.lastAck=-Infinity;this.pulses=new Map();this.screen=false;this.message='';
    this.phase='waiting';this.issued=new Set();this.active=null;this.plan=null;
  }
  reason(now,plan=this.active||this.plan){
    if(this.terminal)return this.message;
    if(plan?.source==='TAP'&&this.s.p?.level_calibration!=='current')return '整平标定失效';
    if(plan?.source==='TAP'&&!(now-plan.clientSeen<=600))return 'TAP 客户端中断';
    if(!this.screen||now-this.lastAck>450)return '等待前台页面和实时前视图';
    if(this.agent&&this.agent.inspect!==this.inspect)return '执行模式不一致';
    return this.s.check(now,this.agent,!!this.active);
  }
  stop(reason){
    this.plan=null;
    if(this.terminal)return;
    this.message=reason;
    if(this.active&&this.phase!=='stopping'){
      this.phase='stopping';this.write({op:'stop'});
    }
  }
  finish(reason,phase='failed'){
    if(this.terminal)return;
    this.stop(reason);this.terminal=true;this.phase=phase;this.active=null;this.plan=null;
  }
  fromRobot(r,now){
    if(this.terminal)return;
    if(r.op==='reject')return this.finish('机载拒绝启动，未重试 · '+r.reason);
    if(r.op==='result'){
      if(!this.active||r.id!==this.active.id||!r.released)return this.finish('停车交接未确认，请立即遥控接管');
      const ok=r.state==='succeeded'&&Number.isFinite(r.remaining)&&r.remaining<=.04&&this.phase!=='stopping';
      const info=ok?'机载报告到位，指令已释放，请核实实际位置':(this.message||r.reason||'已取消')+' · 已释放控制';
      this.active=null;
      return this.finish(info,ok?'done':'stopped');
    }
    if(r.op!=='tick'||!Number.isFinite(r.ts)||!r.key)return this.finish('机载状态异常');
    this.agent={...r,received:now};
    if(this.active&&r.run&&this.active.id!==r.run)return this.stop('任务编号不一致');
    this.watch(now);
    if(this.phase==='stopping'||this.terminal)return;
    if(this.active){
      this.write({op:'lease',key:r.key,id:this.active.id});
    }else{
      // Retain the newest challenge for a possible start, answer the previous one.
      if(this.available)this.write({op:'ping',key:this.available});
      this.available=r.key;
    }
  }
  fromPage(q,now){
    if(!q||this.terminal)return;
    if(q.op==='stop'){this.stop(this.active?'已请求停车':'未执行运动 · 预览已清除');return}
    if(q.op==='ack'){
      const then=this.pulses.get(q.pulse);this.pulses.delete(q.pulse);
      this.screen=q.visible===true&&q.front===true&&q.epoch===this.s.m.epoch&&
        q.capture===this.s.m.latest.capture&&Number.isFinite(q.stamp)&&Number.isFinite(this.s.p?.stamp)&&Math.abs(this.s.p.stamp-q.stamp)<.32;
      if(Number.isFinite(then)&&now-then<400)this.lastAck=then;
      else this.screen=false;
      this.watch(now);return;
    }
    if(this.active)return;
    if(q.op==='clear'){this.plan=null;this.message='';return}
    if(q.op==='pick'){
      this.plan=null;this.message='';
      const err=this.reason(now);if(err){this.message=err;return}
      try{this.plan=this.s.preview(q.goal,id(),now,this.agent.generation)}
      catch(e){this.message=e.message}
      return;
    }
    if(q.op!=='start')return;
    const plan=this.plan;this.plan=null;
    if(!plan||q.id!==plan.id||this.inspect||!this.available||this.issued.has(q.id)||q.supervised!==true){
      this.message='启动无效，请重新选点';return;
    }
    const problem=this.reason(now,plan)||this.s.confirm(plan,now,this.agent.generation);
    if(problem){this.message=problem;return}
    this.issued.add(plan.id);
    this.active=plan;this.phase='running';this.message='';
    const {x,y}=relative(this.s.p,plan.goal);
    this.write({op:'start',id:plan.id,key:this.available,generation:plan.generation,x,y});
    this.available=null;
  }
  watch(now){
    if(this.terminal||this.phase==='stopping')return;
    const problem=this.reason(now);
    if(this.active){
      const bad=problem||(this.active.generation!==this.agent.generation?'遥控接管':this.s.monitor(this.active));
      if(bad)this.stop(bad);
    }else if(this.plan){
      const bad=problem||this.s.confirm(this.plan,now,this.agent.generation);
      if(bad)this.stop(bad);
    }
  }
  update(now){
    this.watch(now);
    const reason=this.reason(now);
    if(!this.active&&!this.terminal)this.phase=reason?'waiting':this.plan?'preview':'ready';
    const pulse=id();
    for(const [k,t] of this.pulses)if(now-t>500)this.pulses.delete(k);
    this.pulses.set(pulse,now);
    const p=this.s.p,agent=this.agent;
    const arcs=p&&!reason&&!this.terminal&&!this.active?this.s.ranges():[];
    this.send({pulse,inspect:this.inspect,phase:this.phase,reason:reason||this.message,maxStepM:rules.max,
      plan:this.plan||this.active,ttl:this.plan?Math.max(0,Math.ceil((this.plan.until-now)/1000)):0,
      pose:p&&{x:p.x,y:p.y,yaw:p.yaw,stamp:p.stamp},arcs,remote:agent?.remote,standing:agent?.standing,
      sensor:!!(this.s.scanAt&&now-this.s.scanAt<340),remaining:agent?.remaining,stage:agent?.phase});
  }
}
