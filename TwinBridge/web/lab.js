// Schematic of the merged L03. Room and hall offsets follow the native Blender parent.
// Recover the underlying rotation from the lab and desks waypoints.
export function floorFrame(waypoints){
  const [e,n]=waypoints.lab,[x,y]=waypoints.desks;
  const a=Math.atan2(y-n,x-e),c=Math.cos(a),s=Math.sin(a);
  return {
    enu:(u,v)=>[e+(u-84)*c-(v-21.7)*s,n+(u-84)*s+(v-21.7)*c],
    local:(u,v)=>[84+(u-e)*c+(v-n)*s,21.7-(u-e)*s+(v-n)*c]
  };
}
export function drawFloor(L,waypoints,convert){
  const frame=floorFrame(waypoints);
  const ll=(x,y)=>convert(...frame.enu(x,y)).reverse();
  const layer=L.layerGroup();
  const draw=(shape)=>shape.addTo(layer);
  function rect(x,y,w,h,fillColor,color=fillColor,weight=1){
    const points=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([a,b])=>ll(x+a*w/2,y+b*h/2));
    draw(L.polygon(points,{color,weight,fillColor,fillOpacity:1,interactive:false}));
  }
  function label(x,y,txt,minor=false){
    draw(L.marker(ll(x,y),{interactive:false,zIndexOffset:-800,icon:L.divIcon({
      className:minor?'lab-label minor':'lab-label',html:txt,iconSize:[94,22],iconAnchor:[47,11]})}));
  }
  const wall='#5d7780';
  rect(96.3,19,2.6,34,'#dee7e8',wall,2);
  rect(88.15,23,13.7,18,'#fbfbf6',wall,2);
  for(let i=0;i<6;i++)rect(97.47,4+i*5.4,.22,1.66,'#7cafbb');
  for(let x=82;x<95;x++)draw(L.polyline([ll(x,14),ll(x,32)],{color:'#d5dfe0',weight:.7,interactive:false}));
  for(let y=15;y<32;y++)draw(L.polyline([ll(81.4,y),ll(95,y)],{color:'#d5dfe0',weight:.7,interactive:false}));
  for(const x of [84,87,90])for(const row of [24,27]){
    const y=x===90&&row===24?24.58:row;
    rect(x,y,1.5,.8,'#d4e1e3','#96acb2');
    rect(x,y+.24,.77,.09,'#5b7881');
    rect(x,y-.7,.5,.48,'#93afb7');
  }
  const x0=84.12,y0=14.329;
  const box=(x,y,w,h,fill,border=fill,weight=1)=>rect(x+x0,y+y0,w,h,fill,border,weight);
  const tag=(x,y,txt,minor=true)=>label(x+x0,y+y0,txt,minor);
  const lab='#e3f2ef',hall='#edf4f5',furniture='#afd1ce',rim='#699c9d';
  box(8.0475,6.36,5.515,5.30,hall,wall,3);
  box(2.645,3.29,5.29,6.58,lab,wall,3);
  for(let x=1;x<11;x++){
    const y=x<6?0:3.71,h=x<6?6.58:5.30;
    draw(L.polyline([ll(x+x0,y+y0),ll(x+x0,y+y0+h)],{interactive:false,color:'#b3cdcf',weight:.65}));
  }
  for(let y=1;y<=9;y++){
    draw(L.polyline([ll((y<7?0:5.29)+x0,y+y0),ll((y<4?5.29:10.805)+x0,y+y0)],{interactive:false,color:'#b3cdcf',weight:.65}));
  }
  box(5.29,5.671,.25,1.59,'#f8f6de');box(10.87,5.671,.44,1.67,'#f8f6de');
  box(.46,1.62,.82,3.14,'#dfc8a7','#b29873');
  box(.83,4.97,.87,2.80,furniture,rim);
  for(const y of [4.55,5.44])box(.71,y,.10,.73,wall);
  box(1.81,6.34,1.48,.22,'#fff',rim);
  box(3.38,6.22,1.54,.59,furniture,rim);
  box(2.26,2.15,.84,1.33,'#e4cda6','#b99563');
  box(4.79,2.92,.90,2.69,furniture,rim);
  box(3.68,.57,3.04,.83,'#becbd3','#708391');
  box(3.5,1.46,1.24,.77,'#b1becb','#708391');
  box(3.12,3.20,.52,.54,'#a4b6b8',rim);
  for(const [x,y] of [[1.65,4.53],[2.03,3.54],[3.96,4.45]])draw(L.circle(ll(x+x0,y+y0),{radius:.25,weight:1,color:rim,fillColor:'#f9faf9',fillOpacity:1,interactive:false}));
  tag(2.5,7.43,'机器人实验室',false);tag(8.13,6.32,'门厅',false);tag(12.2,6.35,'走廊',false);
  tag(.81,5.1,'双屏工位');tag(3.45,6.23,'工具台');tag(2.26,2.14,'中岛');
  tag(4.8,2.9,'打印机');tag(3.65,.56,'传送线');tag(.45,1.55,'木柜');
  tag(5.43,5.71,'双开门');tag(10.84,5.71,'楼层门');
  box(8.43,8.47,3.17,.61,'#e7d5b7','#b49c7b');
  for(const x of [7.2,8.0,8.8,9.6])draw(L.circle(ll(x+x0,7.81+y0),{radius:.18,weight:1,color:rim,fillColor:'#fdfdfc',fillOpacity:1,interactive:false}));
  box(8.41,4.18,2.1,.66,'#c7d7d9','#94aeb0');
  box(7.87,1.67,3.2,.52,'#dfc8a7','#b29873');
  tag(1.8,6.3,'白板');
  label(85,29.6,'科研楼 · 3F');label(92.3,25.4,'工位');
  return layer;
}
