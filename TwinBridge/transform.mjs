// FAST-LIO, after Lab Twin leveling: X forward, Y left in the initial odometry frame.
// The input origin is on the lidar. Only subtract its lever arm ONCE, before alignment.
export const OFFSET = 0.295;
export const wrap = a => Math.atan2(Math.sin(a),Math.cos(a));
export function initialAnchor(nav) {
  const [p,q]=nav.planned_path.map(k=>nav.waypoints_m[k]);
  return {x:p[0],y:p[1],z:p[2],yaw:Math.atan2(q[1]-p[1],q[0]-p[0])};
}
export function readAnchor(params,defaults,bounds) {
  const fields=['e','n','u','deg'];
  if(!fields.some(k=>params.has(k)))return {...defaults};
  if(!fields.every(k=>params.getAll(k).length===1&&params.get(k).trim()!==''))throw Error('incomplete anchor');
  const [x,y,z,d]=fields.map(k=>Number(params.get(k)));
  if(![x,y,z,d].every(Number.isFinite)||x<bounds.min_e||x>=bounds.max_e||y<bounds.min_n||y>=bounds.max_n||z< -5||z>50||Math.abs(d)>360)throw Error('invalid anchor');
  return {x,y,z,yaw:wrap(d*Math.PI/180)};
}
export function corrected([kind,stamp,x,y,z,yaw,latency]) {
  if(kind!=='O'||![stamp,x,y,z,yaw,latency].every(Number.isFinite)||stamp<=0||
    Math.hypot(x,y,z)>1000||latency< -100||latency>650)throw Error('invalid odometry');
  return {x:x-OFFSET*Math.cos(yaw),y:y-OFFSET*Math.sin(yaw),z,yaw:wrap(yaw),stamp,latency};
}
export class Projection {
  constructor(anchor,transform=null) {this.anchor=anchor;this.transform=transform;this.seq=0;}
  project(row) {
    const p=corrected(row);
    if(this.prev) {
      const dt=p.stamp-this.prev.stamp;
      if(dt<=0||dt>1.2)throw Error('time discontinuity');
      if(Math.hypot(p.x-this.prev.x,p.y-this.prev.y,p.z-this.prev.z)>Math.max(.45,dt*5)||
        Math.abs(wrap(p.yaw-this.prev.yaw))>Math.max(.7,dt*6))throw Error('pose discontinuity');
    }
    this.prev=p;
    const a=this.anchor,b=this.base??=p;
    const theta=a.yaw-b.yaw;
    // Map the leveled body track into the campus. The initial transform stays fixed for a session.
    const fresh=!this.transform;
    const W_T_O=this.transform??={
      x:a.x-Math.cos(theta)*b.x+Math.sin(theta)*b.y,
      y:a.y-Math.sin(theta)*b.x-Math.cos(theta)*b.y,
      z:a.z-b.z,yaw:wrap(theta)
    };
    const {yaw:r}=W_T_O;
    const x=fresh?a.x:W_T_O.x+Math.cos(r)*p.x-Math.sin(r)*p.y;
    const y=fresh?a.y:W_T_O.y+Math.sin(r)*p.x+Math.cos(r)*p.y;
    return {x,y,z:fresh?a.z:W_T_O.z+p.z,yaw:fresh?wrap(a.yaw):wrap(r+p.yaw),
      W_T_O,stamp:p.stamp,seq:++this.seq,offset_m:OFFSET,frame:'ENU',anchor_type:'virtual',
      delta_yaw:wrap(p.yaw-b.yaw),age_onboard_ms:p.latency};
  }
}

// Room-level prior only. No measured survey point or geographic heading is implied.
export function labAnchor(nav){
  const [x,y,z]=nav.waypoints_m.lab;
  const [e,n]=nav.waypoints_m.desks;
  return {x,y,z,yaw:Math.atan2(n-y,e-x)};
}
export function moveReference(previous,destination){
  const t=previous.old_transform,a=previous.old_anchor;
  return {x:t.x+destination.x-a.x,y:t.y+destination.y-a.y,z:t.z+destination.z-a.z,yaw:t.yaw};
}

// A page reload must not move the body back to the initial waypoint. Bind the
// reference to the robot boot, FAST-LIO process start, and calibration identity.
export class LiveReferences {
  constructor(anchor,previous){
    this.anchor=anchor;this.previous=previous;
    this.refs=new Map();
  }
  begin(epoch,key,override){
    if(!epoch)throw Error('missing odometry epoch');
    if(this.epoch!==epoch){
      this.refs.clear();this.epoch=epoch;
      const carry=this.previous?.epoch===epoch;
      this.refs.set('lab',{anchor:carry?{...this.anchor,yaw:this.previous.old_anchor.yaw}:this.anchor,
        transform:carry?moveReference(this.previous,this.anchor):null});
    }
    const name=override?(key?'user/'+key:null):'lab';
    let ref=this.refs.get(name);
    if(!ref){
      ref={anchor:override,transform:null};
      if(name){
        if(this.refs.size>64)this.refs.delete([...this.refs.keys()][1]);
        this.refs.set(name,ref);
      }
    }
    if(override&&['x','y','z','yaw'].some(k=>Math.abs(override[k]-ref.anchor[k])>1e-7))
      throw Error('reference mismatch');
    return ref;
  }
}
