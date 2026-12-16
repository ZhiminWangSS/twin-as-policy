// Shadow only. Never contains a robot transport or a motion client.
import {FloorGrid} from '../web/floor-grid.js';
import {distance} from '../web/raster.js';
export {distance};
export const wrap=a=>Math.atan2(Math.sin(a),Math.cos(a));
const lerp=(a,b,t)=>({x:a.x+(b.x-a.x)*t,y:a.y+(b.y-a.y)*t});
export class Planner extends FloorGrid {
  constructor(spec,hash){
    super(spec,hash);
    const n=this.base.length;
    this.dynamic=new Uint8Array(n);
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
  open(i,live){return super.open(i)&&(!live||!this.dynamic[i])}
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
