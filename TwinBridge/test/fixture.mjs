// Synthetic inputs are only imported by tests. Never place this data in web/fusion.
import {readFileSync} from 'node:fs';
import {NAV,REFERENCE} from '../web/official.js';
import {FloorGrid} from '../web/floor-grid.js';
export const spec=JSON.parse(readFileSync(new URL('../web/'+NAV,import.meta.url)));
export const floor=new FloorGrid(spec,spec.glb);
export function match(digest=REFERENCE){
  const epoch='1'.repeat(24),T=spec.matrix;
  const x=4.2,y=5.1,z=.43;
  const pose=[T[0][0]*x+T[0][1]*y+T[0][3],T[1][0]*x+T[1][1]*y+T[1][3],floor.floor+z,floor.rotation];
  function sample(first){
    const last=first+20;
    const summary={epoch,first,last,shadow:true,frame:'leveled_O',paired:200,scans:200,max_skew_ms:5,points:1200};
    const fit={accepted:true,margin:.2,best:{inlier:.85,median_m:.06,wall_support:.8,spread_m:1}};
    return {summary,capture:String(first*1000),stamp:last,body_odom:[x,y,z,0],pose,pose_v2:[x,y,z,0],model_from_odom:T,
      checks:{lab:true,geometry:true,local:true,cross:true,floor:true,sync:true},accepted:true,
      direct:fit,via_r003:fit,cross:{distance_m:.01,angle_deg:1},ground:{p95_m:.01}};
  }
  const first=sample(1000000),latest=sample(1000030);
  return {epoch,first,latest,schema:'twinbridge.fusion.1',shadow:true,verified:false,control:false,storey:3,accepted:true,
    glb_sha256:digest,model_enu_from_v2:T,points:'scan-'+latest.capture+'.json',repeat:{distance_m:.01,angle_deg:1}};
}
