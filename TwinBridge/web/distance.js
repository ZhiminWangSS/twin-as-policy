// Signed cross track is ambiguous at corners. Show the minimum horizontal distance
// to any route segment on the same level, with no fictitious target progression.
export function nearestRoute(p,route){
 let best=null;
 for(let i=1;i<route.length;i++){
  const a=route[i-1],b=route[i],x=b.x-a.x,y=b.y-a.y;
  const f=Math.min(1,Math.max(0,((p.x-a.x)*x+(p.y-a.y)*y)/(x*x+y*y||1)));
  const hit={x:a.x+f*x,y:a.y+f*y,z:a.z+f*(b.z-a.z)};
  if(Math.abs(p.z-hit.z)>1.5)continue;
  const dist=Math.hypot(hit.x-p.x,hit.y-p.y);
  if(!best||dist<best.dist)best={dist,hit,index:i-1};
 }
 return best;
}
