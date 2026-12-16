import * as T from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
const pi=Math.PI,V=T.Vector3;
const mat=(color,metalness=.18,roughness=.43)=>new T.MeshStandardMaterial({color,metalness,roughness});
const white=mat(0xd6dbe0), pearl=mat(0x969fab),metal=mat(0x75808b,.55),joint=mat(0x222a35),ink=mat(0x111820),glass=mat(0x0c3248,.6,.13);
const light=new T.MeshBasicMaterial({color:0x47ffd3});
function mesh(g,geo,m,x,y,z){
 const obj=new T.Mesh(geo,m);obj.position.set(x,y,z);g.add(obj);return obj;
}
function box(g,m,x,y,z,a,b,c,r=.005){
 return mesh(g,new RoundedBoxGeometry(a,b,c,2,r),m,x,y,z);
}
function wheel(g,m,x,y,z,r,d){
 let a=mesh(g,new T.CylinderGeometry(r,r,d,24),m,x,y,z);a.rotation.x=pi/2;return a;
}
function rod(g,m,x,y,z,X,Y,Z,r){
 let dir=new V(X-x,Y-y,Z-z);
 let a=mesh(g,new T.CylinderGeometry(r,r,dir.length(),10),m,(x+X)/2,(y+Y)/2,(z+Z)/2);
 a.quaternion.setFromUnitVectors(new V(0,1,0),dir.normalize());return a
}
export function go2(){
 let root=new T.Group(),g=new T.Group();root.add(g);
 box(g,white,.005,.018,0,.466,.143,.168,.044);
 box(g,pearl,.006,-.023,0,.415,.102,.17,.031);
 box(g,white,.0,.019,0,.306,.107,.183,.024);
 box(g,joint,-.1,.093,0,.197,.024,.14);
 box(g,metal,-.1,.109,0,.191,.016,.135);
 for(let i=0;i<7;i++)box(g,ink,-.16+i*.013,.118,0,.005,.002,.112);
 box(g,white,.234,.024,0,.108,.15,.17,.025);
 box(g,joint,.289,.024,0,.018,.095,.149,.019);
 for(const side of [-1,1]){
  let z=side*.095;
  box(g,metal,-.034,.019,z,.059,.063,.008,.008);
  for(let j=0;j<3;j++)box(g,light,-.034,.006+.013*j,z*1.06,.013,.005,.002,.001);
  mesh(g,new T.SphereGeometry(.012,14,12),glass,.295,.04,side*.043);
  for(let x of [-.18,.18]){
   wheel(g,joint,x,0,z*.85,.052,.052);wheel(g,white,x,0,z*1.1,.05,.038);
   wheel(g,pearl,x,0,z*1.31,.041,.01);
  }
 }
 box(g,pearl,.19,.105,0,.217,.035,.094,.008);
 box(g,metal,.187,.124,0,.084,.009,.087);
 for(let side of [-1,1]){
  for(let x of [.153,.219])rod(g,pearl,x,.127,side*.033,x,.225,side*.033,.005);
  rod(g,metal,.153,.128,side*.033,.219,.225,side*.033,.004);
  rod(g,metal,.219,.128,side*.033,.153,.225,side*.033,.004);
 }
 box(g,white,.186,.228,0,.089,.009,.09);
 box(g,white,.186,.252,0,.084,.033,.084,.012).rotation.y=pi/4;
 for(let i=0;i<4;i++){
  let h=i*pi/2+pi/4;
  rod(g,ink,.186+.039*Math.cos(h),.252,.039*Math.sin(h),.186+.046*Math.cos(h),.252,.046*Math.sin(h),.011);
 }
 const lidar=new T.Group();g.add(lidar);lidar.position.set(.276,.145,0);lidar.rotation.z=-.83;
 box(lidar,metal,0,0,0,.068,.044,.068);
 for(let i=0;i<5;i++)box(lidar,joint,0,-.02+i*.008,0,.073,.003,.072);
 mesh(lidar,new T.SphereGeometry(.029,24,18),glass,0,.024,0);
 for(let z of [-.027,.027])rod(lidar,pearl,0,.022,z,0,.054,z,.002);
 rod(lidar,pearl,0,.054,-.027,0,.054,.027,.002);
 let curve=new T.CatmullRomCurve3([new V(.155,.245,.02),new V(.092,.212,.03),new V(.046,.131,.04),new V(-.1,.13,.04),new V(-.157,.123,.006)]);
 mesh(g,new T.TubeGeometry(curve,28,.0045,8,false),ink,0,0,0);
 const legs=[];
 for(let i=0;i<4;i++){
  const k=i<2?1:-1,s=i%2===0?1:-1;
  const hip=new V(.18*k,0,.126*s);
  const a=box(g,white,0,0,0,.061,.212,.037,.016), b=box(g,pearl,0,0,0,.036,.213,.027,.012);
  const knee=wheel(g,metal,0,0,0,.03,.041),cap=wheel(g,white,0,0,0,.025,.008);
  const pad=mesh(g,new T.SphereGeometry(.023,14,12),joint,0,0,0);
  function link(m,A,B,l){let d=B.clone().sub(A);m.position.copy(A).lerp(B,.5);m.scale.y=d.length()/l;m.quaternion.setFromUnitVectors(new V(0,1,0),d.normalize())}
  legs.push(foot=>{
   // Place the rear-facing knee on the two-link solution in the sagittal plane.
   const D=foot.clone().sub(hip),len=Math.hypot(D.x,D.y);
   const h=Math.sqrt(Math.max(0,.213**2-D.z**2/4-len**2/4));
   let K=hip.clone().lerp(foot,.5).addScaledVector(new V(D.y,-D.x,0).normalize(),h);
   link(a,hip,K,.212);link(b,K,foot,.213);knee.position.copy(K);cap.position.copy(K);cap.position.z+=.022*s;pad.position.copy(foot)
  })
 }
 const stand=[.185,-.13,-.315,.185,.13,-.315,-.19,-.13,-.315,-.19,.13,-.315];
 root.pose=(f,roll=0,pitch=0)=>{
  if(!f||f.length!==12||f.some(x=>!Number.isFinite(x)||Math.abs(x)>.65))f=stand;
  g.rotation.set(roll,0,-pitch,'ZXY');let floor=0;
  legs.forEach((leg,i)=>{let p=new V(f[i*3],f[i*3+2],-f[i*3+1]);leg(p);floor=Math.min(floor,p.clone().applyQuaternion(g.quaternion).y)});
  g.position.y=Math.max(.115,-floor+.017);
 };
 root.pose(null);return root
}
