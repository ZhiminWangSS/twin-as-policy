import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {campusRouting} from '../web/campus-routing.js';
import {FloorGrid} from '../web/floor-grid.js';
import {Planner} from '../pilot/route.mjs';
import {NAV, MODEL} from '../web/official.js';

const read = name => readFileSync(new URL('../../'+name, import.meta.url));
const json = name => JSON.parse(read('blender_tsinghua_harbor/'+name+'.json'));
const manifest = json('campus_manifest'), meta = json('traversability_grid');
const spec = json('navigation'), grid = new FloorGrid(spec, MODEL);
const {enuToGcj, gcjToEnu, waypoint, planAnyPointToAnyPoint:plan, campusGrid} =
  campusRouting(manifest, meta, grid, () => false);
const point = (x,y) => ({...grid.world(x,y), z:grid.floor});

test('console, TAP and local Shadow share the same calibrated 3F asset', () => {
  assert.deepEqual(read(NAV), read('TwinBridge/web/'+NAV));
  for (const [x,y] of Object.values(manifest.navigation.waypoints_m)) {
    const [a,b] = gcjToEnu(...enuToGcj(x,y));
    assert.ok(Math.hypot(a-x,b-y)<.00001);
  }
});

test('custom ENU clicks follow the Shadow path around furniture and reject its buffer', () => {
  const a = point(.11,7.3), b = point(4.011,4.014);
  const path = plan(a,b);
  assert.ok(path.length>2);
  assert.deepEqual(path.map(({x,y})=>({x,y})),new Planner(spec,MODEL).find(a,b,false));
  assert.deepEqual(plan(a,point(2.84,5.12)),[]);
  assert.deepEqual(plan(a,point(2.1,4)),[]);
});

test('custom cross-floor paths use both rasters and the reversible lift', () => {
  const a = point(4.011,4.014), b = {x:-1.1,y:45.05,z:0};
  const path = plan(a,b);
  const top = path.findIndex(p=>p.node==='cab 3');
  assert.ok(top>0);
  assert.equal(path[top+1].node,'cab 1');
  assert.deepEqual(path,plan(b,a).reverse());
  const exit = path.findIndex(p=>p.node==='mat');
  assert.ok(exit>top && exit<path.length-1);
  for(let i=0;i<top;i++)assert.ok(grid.visible(path[i],path[i+1]));
  for(let i=exit;i<path.length-1;i++)assert.ok(campusGrid.visible(path[i],path[i+1]));
  const stairs = campusRouting(manifest,meta,grid,()=>true);
  assert.ok(stairs.planAnyPointToAnyPoint(waypoint('stair top'),waypoint('stair foot'))
    .some(p=>p.node==='spiral 28'));
});
