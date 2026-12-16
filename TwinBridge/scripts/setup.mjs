// Materialize web-only copies from npm's lockfile and the sibling campus folder.
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {existsSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {GRID, MODEL, SOURCE, NAV} from '../web/official.js';
import {OFFSET} from '../transform.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const read = file => readFileSync(resolve(root,file));
const sha = data => createHash('sha256').update(data).digest('hex');
function save(file,data) {
  const path = resolve(root,file);
  mkdirSync(dirname(path), {recursive:true});
  writeFileSync(path, data);
}
const folder = 'blender_tsinghua_harbor';
const files = {
  'tsinghua_info_harbor_web.glb':MODEL,
  'campus_manifest.json':'e71a0297130f82c9044c3f00b1dcb494570046f948f58d18fbf003ee771262d9',
  'render_ortho_amap.png':'fd2cfd58ce98792b3e0daf1436169259fc754ae2c6a38fe625f11753e2aca0da',
  'traversability_grid.json':'8f6c0e451931e2ea48a9973eb0a1c79a3273558a6b4602f518fce256252f0f5e',
  'traversability_overlay.png':'e34ab55afe2077412681b7fe325893b05820fa221807bd7a8a696b54b89ae9aa'
};
if(sha(read('../'+NAV))!==GRID || sha(read('web/'+NAV))!==GRID)throw Error('Unexpected 3F grid. Restore the matching navigation.json before setup.');
const campus = Object.entries(files).map(([name,digest])=>{
  const file = folder+'/'+name, source = resolve(root,'..',file);
  let data = existsSync(source) ? read(source) : null;
  if(!data || sha(data)!==digest){
    // A later version of the upstream campus must not silently reuse the old grid.
    try{
      data=execFileSync('git',['show',SOURCE+':'+file],{cwd:root,maxBuffer:32*1024*1024,env:{...process.env,GIT_NO_LAZY_FETCH:'1'}});
    }catch{
      throw Error('Missing pinned '+file+'. Restore the sibling assets or fetch commit '+SOURCE);
    }
  }
  if(sha(data)!==digest)throw Error('Campus checksum mismatch: '+file);
  return [file,data];
});
for(const [file,data] of campus)save('web/'+file,data);

// Synthetic, relative turn and translation. No real stamps, transforms or scan data.
const demo=Array.from({length:220},(_,i)=>{
  const ramp=(start,n)=>Math.min(1,Math.max(0,(i-start)/n));
  const yaw=(-94*ramp(32,36)+80*ramp(83,35)+14*ramp(126,12))*Math.PI/180;
  const x=1.632*ramp(140,57);
  return ['O',1000+i/10,x+OFFSET*Math.cos(yaw),OFFSET*Math.sin(yaw),0,yaw,0];
});
save('data/demo.json',JSON.stringify(demo));

// Allow checks of the pinned pack and synthetic replay without installing npm dependencies.
if (process.argv.includes('--maps-only')) {
  console.log('Verified six campus assets and prepared replay.');
  process.exit(0);
}

const three='node_modules/three/', leaflet='node_modules/leaflet/';
const vendor=(file,data)=>save('web/vendor/'+file,data);
vendor('THREE-LICENSE.txt',read(three+'LICENSE'));
vendor('three.js',read(three+'build/three.module.min.js'));
for(const file of [
  'controls/OrbitControls.js','geometries/RoundedBoxGeometry.js','environments/RoomEnvironment.js',
  'loaders/GLTFLoader.js','loaders/DRACOLoader.js','utils/BufferGeometryUtils.js',
  ...['draco_decoder.wasm','draco_decoder.js','draco_wasm_wrapper.js'].map(f=>'libs/draco/gltf/'+f)
])vendor('jsm/'+file,read(three+'examples/jsm/'+file));
vendor('LEAFLET-LICENSE.txt',read(leaflet+'LICENSE'));
for(const file of ['leaflet.js','leaflet.css','images/layers.png','images/layers-2x.png',
    'images/marker-icon.png','images/marker-icon-2x.png','images/marker-shadow.png'])
  vendor(file,read(leaflet+'dist/'+file));
const lab='tools/LabTwin/web/';
for(const file of ['three.js','THREE-LICENSE.txt'])save(lab+file,read('web/vendor/'+file));
for(const file of ['controls/OrbitControls.js','geometries/RoundedBoxGeometry.js'])
  save(lab+file.split('/')[1],read('web/vendor/jsm/'+file).toString().replace("from 'three'","from './three.js'"));

save(lab+'replay.json',JSON.stringify(demo));
console.log('Verified campus '+SOURCE.slice(0,7)+' and 3F grid. Ready for npm run offline.');
