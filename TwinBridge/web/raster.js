// Common eight-neighbour raster search in local metres. Public poses are ENU.
export const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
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

export class Raster {
  local(p){return p}
  world(x,y){return {x,y}}
  index(p){
    const q=this.local(p),x=Math.floor((q.x-this.origin[0])/this.cell),y=Math.floor((q.y-this.origin[1])/this.cell);
    return x>=0&&x<this.w&&y>=0&&y<this.h?x+y*this.w:-1;
  }
  point(i){
    return this.world(this.origin[0]+(i%this.w+.5)*this.cell,this.origin[1]+(Math.floor(i/this.w)+.5)*this.cell);
  }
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
    // Allocate lazily. Read-only floor renderers do not need search buffers.
    const n=this.base.length;
    this.parent??=new Int32Array(n);
    this.cost??=new Float64Array(n);
    this.done??=new Uint8Array(n);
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
        const next=g+(dx&&dy?Math.SQRT2:1)*this.weight(j);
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
}
