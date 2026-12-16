// Splice the 25 edited floor/room batches into the campus, keeping the original exterior textures.
// Every exported mesh is baked in model ENU before glTF's Y-up conversion. No nested transforms.
import fs from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {Module} from 'node:module';
const base=fileURLToPath(new URL('../web/',import.meta.url));
const dir=resolve(process.argv[2]);
const path=p=>resolve(dir,p);
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
function split(buf){
  const end=20+buf.readUInt32LE(12),doc=JSON.parse(buf.subarray(20,end));
  assert.equal(buf.readUInt32LE(8),buf.length);
  assert.equal(doc.buffers.length,1);
  return [doc,buf.subarray(end+8)];
}
const [doc,bin]=split(fs.readFileSync(base+'blender_tsinghua_harbor/tsinghua_info_harbor_web.glb'));
const [extra,data]=split(fs.readFileSync(path('interior.glb')));
const source=JSON.parse(fs.readFileSync(path('source.json')));
assert.equal(extra.nodes.length,25);assert(!extra.images&&!extra.textures);
const old=doc.nodes.find(n=>n.name==='L03 • lab suite and corridor');
assert(old);
const index=old.mesh;
doc.nodes=doc.nodes.filter(n=>n!==old);
doc.meshes.splice(index,1);
for(const n of doc.nodes)if(n.mesh>index)n.mesh--;
const start=doc.meshes.length;
for(const node of extra.nodes)doc.nodes.push({...node,mesh:node.mesh+start});
for(const mesh of extra.meshes){
  for(const p of mesh.primitives){
    p.indices+=doc.accessors.length;p.material+=doc.materials.length;
    for(const key of Object.keys(p.attributes))p.attributes[key]+=doc.accessors.length;
    p.extensions.KHR_draco_mesh_compression.bufferView+=doc.bufferViews.length;
  }
  doc.meshes.push(mesh);
}
for(const a of extra.accessors){
  if(a.bufferView!=null)a.bufferView+=doc.bufferViews.length;
  doc.accessors.push(a);
}
for(const v of extra.bufferViews)doc.bufferViews.push({...v,byteOffset:(v.byteOffset||0)+bin.length});
doc.materials.push(...extra.materials);
for(const key of ['extensionsUsed','extensionsRequired'])doc[key]=[...new Set([...(doc[key]||[]),...(extra[key]||[])])];
doc.scenes=[{nodes:doc.nodes.map((_,i)=>i),name:'Tsinghua Harbor · 3F Robotics Lab V2'}];doc.scene=0;
doc.buffers[0].byteLength=bin.length+data.length;
doc.asset.generator='TwinBridge · merged campus and 3F Robotics Lab V2';
doc.asset.extras={blend_sha256:source.sha256,model_enu_from_v2:source.placement.model_enu_from_v2,survey_verified:false};
const js=Buffer.from(JSON.stringify(doc)),aligned=Buffer.concat([js,Buffer.alloc((4-js.length%4)%4,32)]);
const words=(...v)=>Buffer.from(new Uint32Array(v).buffer);
const glb=Buffer.concat([words(0x46546c67,2,28+aligned.length+doc.buffers[0].byteLength,aligned.length,0x4e4f534a),aligned,words(doc.buffers[0].byteLength,0x004e4942),bin,data]);
fs.writeFileSync(path('campus.glb'),glb);

// Decode the exact bytes served to the viewer, including L03 surroundings. Exclude other sites.
const [model,payload]=split(fs.readFileSync(path('campus.glb')));
const file=base+'vendor/jsm/libs/draco/gltf/draco_decoder.js';
const mod=new Module(file);mod.filename=file;mod._compile(fs.readFileSync(file,'utf8'),file);
const d=await mod.exports({});
const fd=fs.openSync(path('floor.f32'),'w');
const layers={};
for(const n of model.nodes){
  if(n.name.startsWith('Sign • '))continue;
  assert(!n.children&&!n.matrix&&!n.translation&&!n.rotation&&!n.scale&&n.mesh>=0,n.name);
  if(!/^(Fusion_|L01 |科研楼 |Atrium |Granite portal|Steel canopy)/.test(n.name))continue;
  let count=0;
  for(const p of model.meshes[n.mesh].primitives){
    const ext=p.extensions.KHR_draco_mesh_compression,v=model.bufferViews[ext.bufferView];
    const data=payload.subarray(v.byteOffset||0,(v.byteOffset||0)+v.byteLength);
    const decoder=new d.Decoder(),buffer=new d.DecoderBuffer(),mesh=new d.Mesh();
    buffer.Init(new Int8Array(data.buffer,data.byteOffset,data.length),data.length);
    assert(decoder.DecodeBufferToMesh(buffer,mesh).ok());
    const attr=decoder.GetAttributeByUniqueId(mesh,ext.attributes.POSITION);
    const coords=new d.DracoFloat32Array(),tri=new d.DracoInt32Array();
    decoder.GetAttributeFloatForAllPoints(mesh,attr,coords);
    const out=new Float32Array(mesh.num_faces()*9);
    let k=0;
    for(let i=0;i<mesh.num_faces();i++){
      decoder.GetFaceFromMesh(mesh,i,tri);
      for(let j=0;j<3;j++){
        const a=tri.GetValue(j)*3;
        out[k++]=coords.GetValue(a);out[k++]=-coords.GetValue(a+2);out[k++]=coords.GetValue(a+1);
      }
    }
    count+=mesh.num_faces();fs.writeFileSync(fd,Buffer.from(out.buffer));
    for(const o of [coords,tri,mesh,buffer,decoder])d.destroy(o);
  }
  layers[n.name]=count;
}
fs.closeSync(fd);
const meta={glb_sha256:hash(glb),source:source.sha256,model_enu_from_v2:source.placement.model_enu_from_v2,layers};
fs.writeFileSync(path('geometry.json'),JSON.stringify(meta,null,2));
console.log(glb.length,'bytes',model.nodes.length,'nodes',Object.keys(layers).length,'research building batches',meta.glb_sha256);
