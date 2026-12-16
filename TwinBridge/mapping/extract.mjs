// Extract exact world triangles from the supplied, Draco-compressed Blender export.
import fs from 'node:fs';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {Module} from 'node:module';
const path=f=>fileURLToPath(new URL(f,import.meta.url));
const glb=fs.readFileSync(path('../web/blender_tsinghua_harbor/tsinghua_info_harbor_web.glb'));
const end=20+glb.readUInt32LE(12),doc=JSON.parse(glb.subarray(20,end)),bin=glb.subarray(end+8);
const file=path('../web/vendor/jsm/libs/draco/gltf/draco_decoder.js');
const mod=new Module(file);mod.filename=file;mod._compile(fs.readFileSync(file,'utf8'),file);
const draco=await mod.exports({});
const node=doc.nodes.find(n=>n.name==='L03 • lab suite and corridor');
if(!node||node.matrix||node.translation||node.rotation||node.scale||!doc.scenes[doc.scene].nodes.includes(doc.nodes.indexOf(node)))throw Error('Expected flat L03 ENU mesh');
const parts=[];
for(const p of doc.meshes[node.mesh].primitives){
  const ext=p.extensions.KHR_draco_mesh_compression,v=doc.bufferViews[ext.bufferView];
  const bytes=bin.subarray(v.byteOffset||0,(v.byteOffset||0)+v.byteLength);
  const decoder=new draco.Decoder(),buffer=new draco.DecoderBuffer(),mesh=new draco.Mesh();
  buffer.Init(new Int8Array(bytes.buffer,bytes.byteOffset,bytes.length),bytes.length);
  if(!decoder.DecodeBufferToMesh(buffer,mesh).ok())throw Error('invalid draco');
  const attr=decoder.GetAttributeByUniqueId(mesh,ext.attributes.POSITION);
  const data=new draco.DracoFloat32Array(),tri=new draco.DracoInt32Array(),vertices=[],faces=[];
  decoder.GetAttributeFloatForAllPoints(mesh,attr,data);
  for(let i=0;i<mesh.num_points()*3;i+=3)vertices.push([data.GetValue(i),-data.GetValue(i+2),data.GetValue(i+1)].map(x=>+x.toFixed(5)));
  for(let i=0;i<mesh.num_faces();i++){
    decoder.GetFaceFromMesh(mesh,i,tri);faces.push([0,1,2].map(j=>tri.GetValue(j)));
  }
  parts.push({material:doc.materials[p.material].name,vertices,faces});
  for(const obj of [tri,data,mesh,buffer,decoder])draco.destroy(obj);
}
const out={node:node.name,sha256:createHash('sha256').update(glb).digest('hex'),parts};
fs.writeFileSync(path('l03.json'),JSON.stringify(out));
console.log(out.node,parts.length,parts.reduce((n,p)=>n+p.faces.length,0),'triangles');
