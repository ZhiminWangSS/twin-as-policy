// Decode the official campus export for the independent 3F simulation grid.
// Every exported mesh is baked in model ENU before glTF's Y-up conversion. No nested transforms.
import fs from 'node:fs';
import {REFERENCE} from '../web/official.js';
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
const sourceDir=resolve(process.argv[3]);
const name='tsinghua_info_harbor';
const git=process.argv[4];
assert(/^[a-f0-9]{40}$/.test(git));
const glb=fs.readFileSync(resolve(sourceDir,name+'_web.glb'));
const source={sha256:hash(fs.readFileSync(resolve(sourceDir,name+'.blend')))};
const manifest=JSON.parse(fs.readFileSync(resolve(sourceDir,'campus_manifest.json')));
const ref=JSON.parse(fs.readFileSync(base+'../scene/geometry.json'));
const old=JSON.parse(fs.readFileSync(base+'blender_tsinghua_harbor/campus_manifest.json'));
assert.deepEqual(manifest.frame,old.frame);
assert.deepEqual(manifest.navigation.waypoints_m,old.navigation.waypoints_m);
source.placement={model_enu_from_v2:ref.model_enu_from_v2};
const index=source.placement.model_enu_from_v2;
const [e,n]=manifest.navigation.waypoints_m.lab;
assert(Math.hypot(index[0][3]-.12*index[0][0]+7.371*index[0][1]-e,index[1][3]-.12*index[1][0]+7.371*index[1][1]-n)<.001);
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
  if(!/^(L03 |L01 |科研楼 |Atrium |Granite portal|Steel canopy)/.test(n.name))continue;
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
assert(layers["L03 • lab suite and corridor"]>100000);
const meta={git,reference:REFERENCE,glb_sha256:hash(glb),source:source.sha256,model_enu_from_v2:source.placement.model_enu_from_v2,layers};
fs.writeFileSync(path('geometry.json'),JSON.stringify(meta,null,2));
console.log(glb.length,'bytes',model.nodes.length,'nodes',Object.keys(layers).length,'research building batches',meta.glb_sha256);
