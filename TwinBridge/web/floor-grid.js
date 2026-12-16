import {Raster} from './raster.js';
// The raster is in V2 floor metres. All poses and goals crossing the socket are model ENU metres.
export class FloorGrid extends Raster {
  constructor(spec,hash){
    super();
    const {width:w,height:h,origin,cell,matrix:T,runs}=spec;
    if(!hash||hash!==spec.glb||spec.schema!=='twinbridge.3f.1'||spec.simulationOnly!==true||
       !Number.isInteger(w)||!Number.isInteger(h)||w<3||h<3||w*h>3000000||cell!==.05||
       !(spec.radius>=.45)||!T.flat().every(Number.isFinite))throw Error('三楼规划图与合并模型不匹配');
    this.w=w;this.h=h;this.cell=cell;this.origin=origin;this.T=T;this.radius=spec.radius;
    this.base=new Uint8Array(w*h);
    let index=0;
    for(const k of runs){
      const count=Math.floor(k/32),type=k%32;
      if(!Number.isSafeInteger(k)||count<1||type>16||index+count>w*h)throw Error('通行栅格无效');
      this.base.fill(type,index,index+count);index+=count;
    }
    if(index!==w*h)throw Error('通行栅格不完整');
    this.rotation=Math.atan2(T[1][0],T[0][0]);
    this.c=Math.cos(this.rotation);this.s=Math.sin(this.rotation);this.floor=T[2][3];
  }
  local(p){
    const x=p.x-this.T[0][3],y=p.y-this.T[1][3];
    return {x:this.c*x+this.s*y,y:-this.s*x+this.c*y};
  }
  world(x,y){
    return {x:this.T[0][3]+this.c*x-this.s*y,y:this.T[1][3]+this.s*x+this.c*y};
  }
  open(i){return this.base[i]>=4}
  weight(i){return 1+.016*(16-this.base[i])}
}
