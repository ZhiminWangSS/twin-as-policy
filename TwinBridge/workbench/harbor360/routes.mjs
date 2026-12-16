import {readFileSync} from 'node:fs';
import {FloorGrid} from './stage/floor-grid.js';
import {campusRouting} from './stage/campus-routing.js';
import {adapt,MODEL} from './stage/harbor.js';
const read=f=>JSON.parse(readFileSync('stage/'+f+'.json'));
const g=read('navigation'),m=adapt(read('campus_manifest'),g),grid=new FloorGrid(g,MODEL);
let stairs=false;
const r=campusRouting(m,read('traversability_grid'),grid,()=>stairs);
for(const [a,b] of [['lab','landing3'],['lab','hall3'],['lab','suite_door'],['lab','north2'],['walkway','north2'],['plaza_axis','north2'],['west_door','oval_view'],['west_door','exhibit'],['landing1','north2'],['north2','lab']]){
  const ps=r.planAnyPointToAnyPoint(r.waypoint(a),r.waypoint(b));
  const edges=r.computeGraphShortestPath(a,b);
  console.log(a,b,'nodes',ps.length,'m',ps.slice(1).reduce((d,p,i)=>d+Math.hypot(p.x-ps[i].x,p.y-ps[i].y,p.z-ps[i].z),0).toFixed(2),'graph',edges.length,ps.map(p=>p.node).filter(Boolean).join(' '));
}
