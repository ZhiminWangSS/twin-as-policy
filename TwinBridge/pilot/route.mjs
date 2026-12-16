// Shadow only. Never contains a robot transport or a motion client.
import {FloorGrid} from '../web/floor-grid.js';
export const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
export const wrap=a=>Math.atan2(Math.sin(a),Math.cos(a));
const lerp=(a,b,t)=>({x:a.x+(b.x-a.x)*t,y:a.y+(b.y-a.y)*t});
class Heap {
  q=[];
  push(i,f,g){
    const t={i,f,g},q=this.q;
    let k=q.length;
    while(k>0){
      const j=(k-1)>>1;
      if(q[j].f<=f)break;
      q[k]=q[j];k=j;
    }
    q[k]=t;
  }
  pop(){
    const q=this.q,top=q[0],last=q.pop();
    if(q.length){
      let i=0;
      while(2*i+1<q.length){
        let k=2*i+1;
        if(k+1<q.length&&q[k+1].f<q[k].f)k++;
        if(q[k].f>=last.f)break;
        q[i]=q[k];i=k;
      }
      q[i]=last;
    }
    return top;
  }
}
export class Planner extends FloorGrid {
  constructor(spec,hash){
    super(spec,hash);
    const n=this.base.length;
    this.dynamic=new Uint8Array(n);this.parent=new Int32Array(n);
    this.cost=new Float64Array(n);this.done=new Uint8Array(n);
    this.disk=[];
    const r=Math.ceil(this.radius/this.cell);
    for(let v=-r;v<=r;v++)for(let u=-r;u<=r;u++)
      if(Math.hypot(u,v)*this.cell<=this.radius)this.disk.push(v*this.w+u);
  }
  patch(indices){
    this.dynamic.fill(0);
    for(const i of indices){
      if(i<0||i>=this.base.length)continue;
      for(const d of this.disk)this.dynamic[i+d]=1;
    }
  }
  open(i,live){return this.base[i]>=4&&(!live||!this.dynamic[i])}
  // Exact grid traversal. A segment touching a corner requires both side cells.
  visible(a,b,live){
    const u=this.local(a),v=this.local(b),r=this.cell;
    let x=(u.x-this.origin[0])/r,y=(u.y-this.origin[1])/r;
    const dx=(v.x-u.x)/r,dy=(v.y-u.y)/r;
    let i=this.index(a),end=this.index(b);
    if(!this.open(i,live)||!this.open(end,live))return false;
    const sx=Math.sign(dx),sy=Math.sign(dy)*this.w;
    let tx=dx?(Math.floor(x)+(dx>0?1:0)-x)/dx:Infinity;
    let ty=dy?(Math.floor(y)+(dy>0?1:0)-y)/dy:Infinity;
    const ax=Math.abs(1/dx),ay=Math.abs(1/dy);
    for(let k=0;i!==end&&k<=this.w+this.h;k++){
      if(Math.abs(tx-ty)<1e-9&&Math.floor(i/this.w)!==Math.floor(end/this.w)&&i%this.w!==end%this.w){
        if(!this.open(i+sx,live)||!this.open(i+sy,live))return false;
        i+=sx+sy;tx+=ax;ty+=ay;
      }else if(i%this.w!==end%this.w&&(tx<ty||Math.floor(i/this.w)===Math.floor(end/this.w))){
        i+=sx;tx+=ax;
      }else{i+=sy;ty+=ay}
      if(!this.open(i,live))return false;
    }
    return i===end;
  }
  find(start,goal,live=true){
    const a=this.index(start),b=this.index(goal);
    if(!this.open(a,live)||!this.open(b,live))return null;
    const from={x:start.x,y:start.y},to={x:goal.x,y:goal.y};
    if(this.visible(from,to,live))return [from,to];
    const {w,h,cost,parent,done}=this,heap=new Heap();
    const gx=b%w,gy=Math.floor(b/w);
    const estimate=i=>{
      const x=Math.abs(i%w-gx),y=Math.abs(Math.floor(i/w)-gy);
      return Math.max(x,y)+(Math.SQRT2-1)*Math.min(x,y);
    };
    cost.fill(Infinity);done.fill(0);cost[a]=0;heap.push(a,estimate(a),0);
    while(heap.q.length){
      const {i,g}=heap.pop();
      if(done[i]||g!==cost[i])continue;
      if(i===b)break;
      done[i]=1;
      const x=i%w,y=Math.floor(i/w);
      for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
        if((!dx&&!dy)||x+dx<0||x+dx>=w||y+dy<0||y+dy>=h)continue;
        const j=i+dy*w+dx;
        if(done[j]||!this.open(j,live))continue;
        if(dx&&dy&&(!this.open(i+dx,live)||!this.open(i+dy*w,live)))continue;
        const next=g+(dx&&dy?Math.SQRT2:1)*(1+.016*(16-this.base[j]));
        if(next>=cost[j])continue;
        parent[j]=i;cost[j]=next;heap.push(j,next+estimate(j),next);
      }
    }
    if(!Number.isFinite(cost[b]))return null;
    const raw=[to];
    for(let j=b;;j=parent[j]){raw.push(this.point(j));if(j===a)break}
    raw.push(from);raw.reverse();
    const path=[from];
    for(let i=0;i<raw.length-1;){
      let j=raw.length-1;
      while(j>i&&!this.visible(raw[i],raw[j],live))j--;
      if(j<=i)return null;
      if(distance(path.at(-1),raw[j])>1e-8)path.push(raw[j]);
      i=j;
    }
    return path;
  }
  plan(p,g){
    if(!g||![g.x,g.y,p.x,p.y,p.yaw].every(Number.isFinite))throw Error('终点坐标无效');
    const end=this.index(g);
    if(!this.open(this.index(p),false))throw Error('当前定位与三层可行区域不一致，请核对配准');
    if(end<0||!this.base[end])throw Error('此处没有三层地面，请选择图内有地板的位置');
    if(!this.open(end,false))throw Error('该点位于墙体、设施或机身净空范围内，请选择浅绿色地面');
    if(distance(p,g)<1e-5)throw Error('已在目标点');
    const live=this.find(p,g,true),path=live||this.find(p,g,false);
    if(!path)throw Error('三楼模型中没有连通的路径，请检查墙体和门洞');
    const points=[path[0]],blocked=[];
    let length=0;
    for(let k=1;k<path.length;k++){
      const a=path[k-1],b=path[k],d=distance(a,b);
      length+=d;
      const n=Math.max(1,Math.ceil(d/.5));
      for(let j=1;j<=n;j++){
        const point=lerp(a,b,j/n);
        if(!live&&!this.visible(points.at(-1),point,true))blocked.push(points.length-1);
        points.push(point);
      }
    }
    return {origin:{x:p.x,y:p.y,yaw:p.yaw},goal:path.at(-1),path,points,length,blocked,modelOnly:!live};
  }
}
export function timeline(plan){
  const slices=[];
  let heading=plan.origin.yaw,elapsed=0,m=0;
  for(let i=1;i<plan.points.length;i++){
    const a=plan.points[i-1],b=plan.points[i],d=distance(a,b);
    const yaw=Math.atan2(b.y-a.y,b.x-a.x),turn=wrap(yaw-heading);
    const start=elapsed,move=start+Math.abs(turn)/1.05;
    elapsed=move+d/.45;
    slices.push({a,b,d,m,heading,yaw,turn,start,move,end:elapsed,i});
    m+=d;heading=yaw;
  }
  return t=>{
    const q=slices.find(s=>t<s.end)||slices.at(-1);
    const rotate=t<q.move,progress=Math.min(1,Math.max(0,(t-q.move)/(q.end-q.move)));
    return {...lerp(q.a,q.b,progress),yaw:rotate?wrap(q.heading+q.turn*(t-q.start)/(q.move-q.start)):q.yaw,
      leg:q.i,stage:t>=elapsed?'complete':rotate?'turn':'forward',duration:elapsed,
      remaining:Math.max(0,m-q.m-progress*q.d),travelled:q.m+progress*q.d};
  };
}
