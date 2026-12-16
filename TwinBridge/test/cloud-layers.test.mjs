import test from 'node:test';
import assert from 'node:assert/strict';
import {validCloud,scanLayers,projectScan,StillScans} from '../web/cloud-layers.js';

const cloud=(xyz,stamp=10)=>({xyz,stamp,skew_ms:0,frame:'body_flu',unit:'mm'});
const plane=(z,slope=.02)=>{
  const a=[];
  for(let x=-1600;x<=1600;x+=250)for(let y=-1000;y<=1600;y+=250)
    a.push(x,y,Math.round(z+slope*x-.024*y));
  return a;
};
const xyz=(s,hide=false,front=false)=>{
  const pts=[];
  const count=projectScan(s,hide,front,(i,x,y,z,k)=>pts.push([x,y,z,k]));
  assert.equal(count,pts.length);
  return pts;
};

test('3D coordinates preserve the sensor frame and the corrected centre',()=>{
  const s=scanLayers(cloud([1000,500,-200,-250,-330,600]));
  assert.deepEqual(xyz(s),[[-.5,-.2,-1,'raw'],[.33,.6,.25,'raw']]);
  assert.equal(s.ground,null);
  assert.equal(s.roof,null);
  assert.deepEqual(xyz(null),[]);
});
test('only a supported upper plane is hidden, with original low returns unchanged',()=>{
  const g=plane(-420),r=plane(2230);
  const input=Object.freeze([...g,...r,660,-120,-332,1100,300,920,500,200,51]);
  const s=scanLayers(cloud(input));
  assert.ok(Math.abs(s.ground.c+420)<2&&Math.abs(s.roof.c-2230)<2);
  assert.deepEqual(s.layers.slice(-3),['low','high','mid']);
  assert.equal(xyz(s,true).length,g.length/3+3);
  assert.deepEqual(xyz(s,true).at(-3),[.12,-.332,-.66,'low']);
  assert.equal(xyz(s).length,input.length/3);
  assert.equal(xyz(s,true,true).filter(p=>p[3]==='low').length,1);
});
test('reject insufficient support, vertical and steep surfaces, preserve points',()=>{
  for(const a of [plane(2200,.18),Array.from({length:150},(_,i)=>[i*10,250,2120+i]).flat()]){
    const s=scanLayers(cloud(a));
    assert.equal(s.roof,null);
    assert.equal(xyz(s,true).length,a.length/3);
  }
});
test('front cut isolates 1.8 m by 0.8 m, rejects malformed or stale packets',()=>{
  const p=cloud([1500,399,-125,1300,401,33,-100,22,33,1801,130,44]);
  assert.deepEqual(xyz(scanLayers(p),false,true),[[-.399,-.125,-1.5,'raw']]);
  for(const d of [{xyz:[12,2]},{frame:'ENU'},{unit:'m'},{skew_ms:91},{xyz:[0,3,NaN]},
    {xyz:Array(9003).fill(0)},{stamp:0},{xyz:[0,0,3100]}]){
    assert.ok(!validCloud({...p,...d}));
    assert.equal(scanLayers({...p,...d}),null);
  }
});
test('static overlay is opt-in, bounded, deduplicated, lost on movement or stale data',()=>{
  const h=new StillScans();
  function push(t,x=0,yaw=0,enable=true){
    return h.push(scanLayers(cloud([200,300,500],t)),{stamp:t,x,y:0,z:0,yaw},enable).length;
  }
  assert.deepEqual([10,10.2,10.4,10.6,10.8,10.8].map(t=>push(t)),[1,2,3,4,4,4]);
  assert.equal(push(11,.02),1);
  assert.equal(push(11.2,.02,.012),1);
  assert.equal(push(12,.02,.012),1);
  assert.equal(push(12.2,.02,.012),2);
  assert.equal(push(12.4,.02,.012,false),1);
  assert.equal(push(12.6,.02,.012),1);
  assert.equal(push(11,.02,.012),1);
  assert.deepEqual(h.push(null,null,true),[]);
  assert.equal(push(11.2,.02,.012),1);
  assert.deepEqual([11.5,11.8,12.1].map(t=>push(t,.02,.012)),[2,3,3]);
});
