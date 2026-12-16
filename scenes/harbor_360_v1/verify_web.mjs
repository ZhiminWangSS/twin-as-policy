// Offline Three.js load test. Node 24+ with the repo's vendored modules.
// Pillow supplies the browser's missing image decoding step. No GPU required.
import { readFileSync, writeFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';

const threeRoot = new URL('../../assets/three-0.170.0/', import.meta.url);
registerHooks({
  resolve(name, context, next) {
    if (name === 'three') {
      return {url: new URL('three.js', threeRoot).href, shortCircuit: true};
    }
    return next(name, context);
  }
});
globalThis.self = globalThis;
const decoded = new Set();
globalThis.createImageBitmap = async blob => {
  const png = Buffer.from(await blob.arrayBuffer());
  const width = png.readUInt32BE(16);
  const height = png.readUInt32BE(20);
  const data = execFileSync('python3', ['-c', [
    'import sys, io',
    'from PIL import Image',
    'im = Image.open(io.BytesIO(sys.stdin.buffer.read()))',
    'assert im.format == "PNG"',
    'sys.stdout.buffer.write(im.convert("RGBA").tobytes())'
  ].join('\n')], {input:png, maxBuffer:8*1024*1024});
  assert.equal(data.length, width * height * 4);
  decoded.add(createHash('sha256').update(data).digest('hex'));
  return {width, height, data};
};

const THREE = await import('three');
const {GLTFLoader} = await import(new URL('loaders/GLTFLoader.js',threeRoot));
const bytes = readFileSync(new URL('scene.glb',import.meta.url));
const gltf = await new GLTFLoader().parseAsync(
  bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.length),'');
const stats = {
  sha256:createHash('sha256').update(bytes).digest('hex'),
  revision:THREE.REVISION, imageDecoder:'Pillow', uniqueImages:decoded.size,
  cameras:gltf.cameras.length, triangles:0, texturedPrimitives:0
};
const names = new Set();
gltf.scene.traverse(obj=>{
  if (!obj.isMesh) return;
  const g = obj.geometry;
  const m = obj.material;
  stats.triangles += g.index.count/3;
  if (!m.map && !m.normalMap) return;
  assert.equal(g.attributes.uv.count,g.attributes.position.count);
  assert.ok(g.attributes.uv.array.every(Number.isFinite));
  for (const t of [m.map, m.normalMap]) {
    assert.ok(t.image.width >= 512 && t.image.height >= 512);
    assert.equal(t.wrapS, THREE.RepeatWrapping);
    assert.equal(t.wrapT, THREE.RepeatWrapping);
    assert.equal(t.minFilter, THREE.LinearMipmapLinearFilter);
  }
  assert.equal(m.map.colorSpace, THREE.SRGBColorSpace);
  assert.equal(m.normalMap.colorSpace, THREE.NoColorSpace);
  if (m.name.startsWith('crown /')) assert.ok(m.alphaTest>0);
  names.add(m.name);
  stats.texturedPrimitives++;
});
stats.materials=[...names].sort();
assert.equal(stats.triangles,540625);
assert.equal(stats.cameras,26);
assert.equal(stats.materials.length,31);
assert.equal(stats.uniqueImages,36);
const report = JSON.stringify(stats,null,2)+'\n';
writeFileSync(new URL('work/r3/three.json',import.meta.url),report);
console.log(report);
