// Extract ENU triangles from the actual Draco model displayed by Three.js.
import {readFileSync as read, writeFileSync as write} from 'node:fs';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
const glb=read(resolve(process.argv[2],'scene_web.glb'));
const end=20+glb.readUInt32LE(12),doc=JSON.parse(glb.subarray(20,end)),payload=glb.subarray(end+8);
assert.equal(glb.readUInt32LE(8),glb.length);
assert.equal(doc.buffers.length,1);
const decoder=await createRequire(import.meta.url)('../site/TwinBridge/web/vendor/jsm/libs/draco/gltf/draco_decoder.js')({});
const layers={},chunks=[];
for(const n of doc.nodes){
  assert(!n.children&&!n.matrix&&!n.translation&&!n.rotation&&!n.scale&&n.mesh>=0,n.name);
  const prim=doc.meshes[n.mesh].primitives;
  for(const p of prim){
    const a=doc.accessors[p.attributes.POSITION];
    if(a.min[0]>75||a.max[0]<25||a.min[2]>-12||a.max[2]<-87||a.min[1]>10.55||a.max[1]<9.30)continue;
    const ext=p.extensions.KHR_draco_mesh_compression,v=doc.bufferViews[ext.bufferView];
    const data=payload.subarray(v.byteOffset||0,(v.byteOffset||0)+v.byteLength);
    const d=new decoder.Decoder(),b=new decoder.DecoderBuffer(),m=new decoder.Mesh();
    b.Init(new Int8Array(data.buffer,data.byteOffset,data.length),data.length);
    assert(d.DecodeBufferToMesh(b,m).ok());
    const attr=d.GetAttributeByUniqueId(m,ext.attributes.POSITION);
    const c=new decoder.DracoFloat32Array(),tri=new decoder.DracoInt32Array();
    d.GetAttributeFloatForAllPoints(m,attr,c);
    const out=new Float32Array(m.num_faces()*9);
    let k=0;
    for(let i=0;i<m.num_faces();i++){
      d.GetFaceFromMesh(m,i,tri);
      for(let j=0;j<3;j++){
        const a=tri.GetValue(j)*3;
        out[k++]=c.GetValue(a);out[k++]=-c.GetValue(a+2);out[k++]=c.GetValue(a+1);
      }
    }
    layers[n.name]=(layers[n.name]||0)+m.num_faces();chunks.push(Buffer.from(out.buffer));
    for(const o of [c,tri,m,b,d])decoder.destroy(o);
  }
}
assert(layers['L03 • slab']>0);
write('floor.f32',Buffer.concat(chunks));write('layers.json',JSON.stringify(layers));console.log(layers);
