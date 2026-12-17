// Extract world-space ENU triangles from the active glTF scene, retaining node IDs.
import {readFileSync,writeFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import assert from 'node:assert/strict';
import {Matrix4,Vector3,Quaternion} from '../../assets/three-0.170.0/three.js';
const [file,out]=process.argv.slice(2), raw=readFileSync(file), end=20+raw.readUInt32LE(12);
assert(raw.toString('ascii',0,4)==='glTF' && raw.readUInt32LE(8)===raw.length);
const doc=JSON.parse(raw.subarray(20,end)), bin=raw.subarray(end+8);
assert(doc.buffers.length===1&&!doc.buffers[0].uri,'single binary GLB required');
const dr=await createRequire(import.meta.url)('../../assets/three-0.170.0/draco/draco_decoder.js')({});
const chunks=[],groups=[];
function view(id) {
 const v=doc.bufferViews[id], start=v.byteOffset||0;
 assert(!v.extensions?.EXT_meshopt_compression && start+v.byteLength<=bin.length);
 return bin.subarray(start,start+v.byteLength)
}
function accessor(id,n){
 const a=doc.accessors[id], v=doc.bufferViews[a.bufferView], buf=view(a.bufferView);
 const [bytes,fn]=({5121:[1,'readUInt8'],5123:[2,'readUInt16LE'],5125:[4,'readUInt32LE'],5126:[4,'readFloatLE']})[a.componentType];
 assert(!a.sparse&&!a.normalized&&a.type===(n===3?'VEC3':'SCALAR'));
 const data=new Float64Array(a.count*n);
 for(let i=0;i<a.count;i++)for(let j=0;j<n;j++)data[n*i+j]=buf[fn]((a.byteOffset||0)+i*(v.byteStride||n*bytes)+j*bytes);
 return data
}
function triangles(p){
 const ext=p.extensions?.KHR_draco_mesh_compression;
 if(!ext){
  const xyz=accessor(p.attributes.POSITION,3);
  return [xyz,p.indices===undefined?Uint32Array.from({length:xyz.length/3},(_,i)=>i):accessor(p.indices,1)]
 }
 const d=new dr.Decoder(),b=new dr.DecoderBuffer(),m=new dr.Mesh(),c=new dr.DracoFloat32Array(),f=new dr.DracoInt32Array();
 try{
  const data=view(ext.bufferView);
  b.Init(new Int8Array(data.buffer,data.byteOffset,data.length),data.length);
  assert(d.DecodeBufferToMesh(b,m).ok());
  const a=d.GetAttributeByUniqueId(m,ext.attributes.POSITION);
  assert(a.num_components()===3);
  d.GetAttributeFloatForAllPoints(m,a,c);
  const xyz=Float64Array.from({length:c.size()},(_,j)=>c.GetValue(j)), ix=new Uint32Array(3*m.num_faces());
  for(let i=0;i<m.num_faces();i++){d.GetFaceFromMesh(m,i,f);for(let j=0;j<3;j++)ix[3*i+j]=f.GetValue(j)}
  return [xyz,ix]
 }finally{for(const o of [f,c,m,b,d])dr.destroy(o)}
}
const visited=new Set();
function walk(id,parent){
 assert(!visited.has(id)); visited.add(id);
 const n=doc.nodes[id],v=new Vector3();
 assert(n.skin===undefined&&!n.extensions?.EXT_mesh_gpu_instancing,'bake skin/instances first');
 const local=n.matrix?new Matrix4().fromArray(n.matrix):new Matrix4().compose(new Vector3(...(n.translation||[0,0,0])),new Quaternion(...(n.rotation||[0,0,0,1])),new Vector3(...(n.scale||[1,1,1])));
 const w=parent.clone().multiply(local);
 if(n.mesh!==undefined) for(const p of doc.meshes[n.mesh].primitives){
  if((p.mode??4)!==4)continue;
  assert(!p.targets,'bake morphs first');
  const [xyz,ix]=triangles(p),tri=new Float32Array(ix.length*3);
  for(let i=0;i<ix.length;i++){
   v.fromArray(xyz,ix[i]*3).applyMatrix4(w);
   tri.set([v.x,-v.z,v.y],3*i)
  }
  const mat=doc.materials?.[p.material]||{};
  const bounds=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity];
  for(let i=0;i<tri.length;i++){const k=i%3;bounds[k]=Math.min(bounds[k],tri[i]);bounds[k+3]=Math.max(bounds[k+3],tri[i])}
  groups.push({id,bounds,name:n.name||('Node '+id),count:ix.length/3,material:mat.name||'',alpha:mat.alphaMode==='BLEND',parent:parent.elements});
  chunks.push(Buffer.from(tri.buffer));
 }
 for(const child of n.children||[])walk(child,w)
}
for(const id of doc.scenes[doc.scene||0].nodes)walk(id,new Matrix4());
writeFileSync(out+'.bin',Buffer.concat(chunks));writeFileSync(out+'.json',JSON.stringify(groups));
