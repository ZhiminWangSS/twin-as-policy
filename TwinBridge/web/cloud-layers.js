// Display only. Input is a single body_flu scan after the bridge lever-arm correction.
// Keep real XYZ unchanged; use independent planes only for colour and cutaway.
export function validCloud(c) {
  return c?.frame==='body_flu' && c.unit==='mm' && Number.isFinite(c.stamp) && c.stamp>0 &&
    Number.isFinite(c.skew_ms) && Math.abs(c.skew_ms)<=90 &&
    Array.isArray(c.xyz) && c.xyz.length>0 && c.xyz.length<=9000 && c.xyz.length%3===0 &&
    c.xyz.every((v,i)=>Number.isSafeInteger(v) && Math.abs(v)<=(i%3===2?3000:6000));
}

// Fit z = a*forward + b*left + c, in millimetres. Use a wide initial band,
// refine on residuals and require coverage on BOTH axes. Never extrapolate
// a floor from a lone line of returns, nor treat a vertical wall as a roof.
export function plane(xyz,upper) {
  let a=0,b=0,c=upper?2250:-430;
  const min=upper?70:40;
  for(const tolerance of [upper?630:200,105,48,28]){
    let n=0,x=0,y=0,z=0,xx=0,yy=0,xy=0,xz=0,yz=0;
    for(let i=0;i<xyz.length;i+=3){
      const u=xyz[i],v=xyz[i+1],w=xyz[i+2];
      if(Math.abs(w-a*u-b*v-c)>tolerance)continue;
      n++;x+=u;y+=v;z+=w;
      xx+=u*u;xy+=u*v;yy+=v*v;xz+=u*w;yz+=v*w;
    }
    if(n<min)return null;
    x/=n;y/=n;z/=n;
    xx=xx/n-x*x;yy=yy/n-y*y;xy=xy/n-x*y;xz=xz/n-x*z;yz=yz/n-y*z;
    const det=xx*yy-xy*xy;
    if(det <= (upper?350:150)**2*(xx+yy))return null;
    a=(xz*yy-yz*xy)/det;b=(yz*xx-xz*xy)/det;c=z-a*x-b*y;
    if(Math.hypot(a,b)>.1)return null;
  }
  if(upper ? c<1650||c>2960 : c< -630||c> -230)return null;
  let count=0,squares=0;
  for(let i=0;i<xyz.length;i+=3){
    const d=xyz[i+2]-a*xyz[i]-b*xyz[i+1]-c;
    if(Math.abs(d)<=28){count++;squares+=d*d}
  }
  if(count<min||squares>count*14**2)return null;
  return {a,b,c};
}

export const heightAt=(p,x,y)=>p.a*x+p.b*y+p.c;
export const palette={ground:0x36bdab,low:0xffae54,mid:0x79e5ff,high:0x639afc,roof:0xc0a6f4,raw:0x85d9ef};
export function scanLayers(cloud) {
  if(!validCloud(cloud))return null;
  const xyz=cloud.xyz, ground=plane(xyz,false), roof=plane(xyz,true);
  const layers=[];
  for(let i=0;i<xyz.length;i+=3){
    const x=xyz[i],y=xyz[i+1],z=xyz[i+2];
    const h=ground?z-heightAt(ground,x,y):null;
    // Equal height does not imply traversability. Retain low returns.
    const layer=roof&&Math.abs(z-heightAt(roof,x,y))<=50?'roof':
      h===null?'raw':Math.abs(h)<45?'ground':h<0?'raw':h<250?'low':h<1000?'mid':'high';
    layers.push(layer);
  }
  return {cloud,ground,roof,layers};
}

// Three.js Y is up. Looking forward (-Z), the Go2's left is screen left (-X).
export function projectScan(scan,hideRoof,front,write) {
  if(!scan)return 0;
  let count=0;
  const {layers,cloud:{xyz}}=scan;
  for(let j=0;j<layers.length;j++){
    const x=xyz[j*3],y=xyz[j*3+1],z=xyz[j*3+2],layer=layers[j];
    if(hideRoof&&layer==='roof')continue;
    if(front&&(x<0||x>1800||Math.abs(y)>400))continue;
    write(count++,-y/1000,z/1000,-x/1000,layer);
  }
  return count;
}

// Optional visual persistence for static inspections. Never feed this buffer to
// the map or to planning. A gap, jump, missing pose or invalid frame clears it.
export class StillScans {
  items=[];
  push(scan,pose,enabled){
    const stamp=scan?.cloud.stamp;
    if(!enabled||!scan||!pose||![pose.x,pose.y,pose.z,pose.yaw,pose.stamp].every(Number.isFinite)||
        Math.abs(pose.stamp-stamp)>.15){
      this.items=[];
      return scan?[scan]:[];
    }
    const last=this.items.at(-1);
    if(last&&(stamp<last.stamp||stamp-last.stamp>.36||pose.stamp<last.pose.stamp||
      this.items.some(({pose:p})=>Math.hypot(pose.x-p.x,pose.y-p.y,pose.z-p.z)>.015||
        Math.abs(Math.atan2(Math.sin(pose.yaw-p.yaw),Math.cos(pose.yaw-p.yaw)))>.005)))this.items=[];
    if(this.items.at(-1)?.stamp===stamp)this.items.pop();
    this.items=this.items.filter(e=>stamp-e.stamp<.8).slice(-3);
    this.items.push({scan,pose,stamp});
    return this.items.map(e=>e.scan);
  }
}
