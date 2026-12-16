// Floor plan is rasterised from the exact geometry displayed in the 3D pane.
const tau=Math.PI*2;
const labels=[
 ['机器人实验室',1.18,7.37,0],['门厅',8.48,6.64,0],['三层走廊',12.14,9.2,0],
 ['工位区',1.61,12.2,14],['三层外廊',20,12,0],['中庭',4,-22,0],
 ['会议室',6.2,15.36,23],['办公室',9.26,14.15,28],
 ['工位区',1.6,3.87,34],['工作台',-1.37,3.06,38],['设备车',5.42,9.67,40],
 ['双臂平台',7.33,4.15,30],['茶水区',8.7,.65,28],['入口',10.9,5.67,44],
 ['前台',8.1,9.03,37]
];
function floorImage(grid){
  const base=document.createElement('canvas');
  base.width=grid.w;base.height=grid.h;
  const b=base.getContext('2d'),pixels=b.createImageData(grid.w,grid.h);
  const palette=[[235,241,243],[64,91,102],[128,159,164],[250,247,237],[201,235,222]];
  for(let i=0;i<grid.base.length;i++){
    const idx=((grid.h-1-Math.floor(i/grid.w))*grid.w+i%grid.w)*4;
    pixels.data.set(palette[Math.min(4,grid.base[i])],idx);pixels.data[idx+3]=255;
  }
  b.putImageData(pixels,0,0);
  return base;
}
// Project the same raster into the read-only Leaflet pane. Pixel rows point south.
export function drawOfficialFloor(L,grid,convert){
  const {cell,c,s,w,h,origin:[u,v]}=grid;
  const points=[0,w].flatMap(i=>[0,h].map(j=>grid.world(u+i*cell,v+j*cell)));
  const east=points.map(p=>p.x),north=points.map(p=>p.y);
  const left=Math.min(...east),top=Math.max(...north);
  const scale=2/cell,base=floorImage(grid),canvas=document.createElement('canvas');
  canvas.width=Math.ceil(scale*(Math.max(...east)-left));
  canvas.height=Math.ceil(scale*(top-Math.min(...north)));
  const ctx=canvas.getContext('2d'),p=grid.world(u,v+h*cell);
  ctx.imageSmoothingEnabled=false;
  ctx.setTransform(2*c,-2*s,2*s,2*c,scale*(p.x-left),scale*(top-p.y));
  ctx.drawImage(base,0,0);
  const ll=(x,y)=>convert(x,y).reverse(),layer=L.layerGroup();
  L.imageOverlay(canvas.toDataURL(),[ll(left,top-canvas.height/scale),ll(left+canvas.width/scale,top)],{interactive:false}).addTo(layer);
  for(const [txt,x,y,min] of labels){
    if(min>25)continue;
    const p=grid.world(x,y);
    L.marker(ll(p.x,p.y),{interactive:false,zIndexOffset:-800,icon:L.divIcon({
      className:'lab-label',html:txt,iconSize:[94,22],iconAnchor:[47,11]})}).addTo(layer);
  }
  return layer;
}
export function floorMap(canvas,grid,pick,ortho=null){
  const ctx=canvas.getContext('2d'),base=ortho?.image||floorImage(grid);
  let cx=5,cy=8.4,scale=50,W,H,state={},fit='suite',press=null,cursor=null;
  const screen=(x,y)=>[W*.5+(x-cx)*scale,H*.5-(y-cy)*scale];
  const local=(x,y)=>({x:cx+(x-W*.5)/scale,y:cy-(y-H*.5)/scale});
  const convert=p=>{const q=grid.local(p);return screen(q.x,q.y)};
  const mouse=e=>{const r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]};
  function layout(){
    W=canvas.clientWidth;H=canvas.clientHeight;
    const r=Math.min(2,devicePixelRatio||1.0);
    if(canvas.width!==Math.round(W*r)||canvas.height!==Math.round(H*r)){
      canvas.width=Math.round(W*r);canvas.height=Math.round(H*r);
    }
    ctx.setTransform(r,0,0,r,0,0);
    if(fit){
      const p=state.pose?grid.local(state.pose):{x:2.7,y:3.9};
      const formats={suite:[5.28,8.53,18.3,20.3],lab:[4,8.5,15.4,19.8],all:[10,-2.8,40,62],center:[p.x,p.y,7,6]};
      if(ortho){
        const [x,y]=ortho.center_m;
        formats.all=[x,y,ortho.width_m,ortho.width_m];
        formats.suite=formats.all;
        formats.center=[p.x,p.y,60,60];
      }
      if(state.plan){
        const path=state.plan.path.map(a=>grid.local(a));
        const x=path.map(a=>a.x),y=path.map(a=>a.y),l=Math.min(...x),r=Math.max(...x),t=Math.max(...y),b=Math.min(...y);
        formats.route=[(l+r)/2,(t+b)/2,Math.max(5,(r-l)*1.2+2.8),Math.max(5,(t-b)*1.35+2.8)];
      }
      const [x,y,w,h]=formats[fit]||formats.suite;cx=x;cy=y;scale=Math.min(W/w,H/h);
    }
  }
  function marker(p,color,label){
    const [x,y]=convert(p);
    ctx.save();ctx.translate(x,y);ctx.rotate(grid.rotation-p.yaw);
    ctx.beginPath();ctx.moveTo(14,0);ctx.lineTo(-9,9);ctx.lineTo(-5,0);ctx.lineTo(-9,-9);
    ctx.closePath();ctx.fillStyle=color;ctx.strokeStyle='white';ctx.lineWidth=2.6;ctx.stroke();ctx.fill();ctx.restore();
    if(label&&scale>28)text(label,x,y+20,color,11);
  }
  function text(label,x,y,color='#385962',size=12){
    ctx.font='600 '+size+'px -apple-system, sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';
    ctx.lineWidth=3;ctx.strokeStyle='#ffffffdf';ctx.strokeText(label,x,y);ctx.fillStyle=color;ctx.fillText(label,x,y);
  }
  function path(points,color,width,dash=[]){
    ctx.beginPath();points.forEach((p,i)=>{const [x,y]=convert(p);if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y)});
    ctx.setLineDash(dash);ctx.lineWidth=width;ctx.lineCap='round';ctx.lineJoin='round';ctx.strokeStyle=color;ctx.stroke();ctx.setLineDash([]);
  }
  function paint(next){
    if(next)state=next;
    layout();if(!W||!H)return;
    ctx.fillStyle='#ebf1f3';ctx.fillRect(0,0,W,H);
    const [x,y]=screen(grid.origin[0],grid.origin[1]+grid.h*grid.cell);
    if(ortho){
      // The calibrated ortho crop is 352.96 m wide, the BVH raster is 353 m.
      const [e,n]=ortho.center_m,d=ortho.width_m;
      const [left,top]=screen(e-d/2,n+d/2);
      ctx.imageSmoothingEnabled=true;
      if(base.naturalWidth)ctx.drawImage(base,left,top,d*scale,d*scale);
      if(state.overlay&&ortho.overlay.naturalWidth){
        ctx.globalAlpha=.48;ctx.imageSmoothingEnabled=false;
        ctx.drawImage(ortho.overlay,x,y,grid.w*grid.cell*scale,grid.h*grid.cell*scale);
        ctx.globalAlpha=1;
      }
    }else{
      ctx.imageSmoothingEnabled=scale<18;
      ctx.drawImage(base,x,y,grid.w*grid.cell*scale,grid.h*grid.cell*scale);
      const spacing=scale<12?5:scale<24?2:1;
      ctx.strokeStyle='#477a830f';ctx.lineWidth=1;ctx.beginPath();
      const gap=spacing*scale;
      for(let i=x%gap;i<W;i+=gap){ctx.moveTo(i,0);ctx.lineTo(i,H)}
      for(let j=y%gap;j<H;j+=gap){ctx.moveTo(0,j);ctx.lineTo(W,j)}
      ctx.stroke();
      const reserved=[state.pose,state.sim,state.plan?.goal,state.plan?.origin].filter(Boolean).map(convert);
      for(const [label,x,y,min] of labels){
        if(scale<min||(scale<19&&['门厅','三层走廊'].includes(label)))continue;
        const [sx,sy]=screen(x,y);if(sx<15||sx>W-15||sy<9||sy>H-10)continue;
        if(reserved.some(([a,b])=>Math.abs(a-sx)<26+label.length*6&&Math.abs(b-sy)<34))continue;
        text(label,sx,sy,'#355561',min?11:12);
      }
    }
    const d=Math.max(2,scale*grid.cell);
    ctx.fillStyle='#d34437e6';
    for(const i of state.cells||[]){
      const [a,b]=screen(grid.origin[0]+(i%grid.w)*grid.cell,grid.origin[1]+(Math.floor(i/grid.w)+1)*grid.cell);
      ctx.fillRect(a,b,d,d);
    }
    const {plan,sim,pose}=state;
    if(plan){
      const ink=plan.modelOnly?'#a25b08':'#006897';
      path(plan.path,'#ffffffdd',7);path(plan.path,ink,3.6,plan.modelOnly?[8,5]:[]);
      for(const i of plan.blocked)path(plan.points.slice(i,i+2),'#c3342e',4.5);
      if(scale>25)for(const p of plan.points){
        ctx.beginPath();ctx.arc(...convert(p),2.65,0,tau);ctx.fillStyle=ink;ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=1;ctx.stroke();
      }
      if(plan.projectedFrom){
        const [a,b]=convert(plan.origin);
        ctx.strokeStyle='#7946bd';ctx.lineWidth=2;ctx.beginPath();ctx.arc(a,b,7,0,tau);ctx.stroke();
        if(!sim)text('模拟起点',a,b-21,'#653aa9',11);
      }
      if(sim)path([...plan.points.slice(0,sim.leg),sim],'#7044d1',4);
      if(plan.showOrigin){
        const [a,b]=convert(plan.origin);
        ctx.beginPath();ctx.arc(a,b,6,0,tau);ctx.fillStyle='#15803d';ctx.fill();
        ctx.lineWidth=2;ctx.strokeStyle='white';ctx.stroke();
        text(plan.startLabel||'起点',a,b+19,'#166534');
      }
      const [a,b]=convert(plan.goal);
      ctx.beginPath();ctx.arc(a,b,7,0,tau);ctx.fillStyle='#fff';ctx.fill();ctx.lineWidth=3;ctx.strokeStyle=ink;ctx.stroke();
      text(plan.goalLabel||'终点',a,b-17,ink);
    }
    if(state.trail?.length)path(state.trail,'#c2410c',2.5);
    if(pose)marker(pose,'#e45a19',sim?'':'Go2');
    if(sim)marker(sim,'#673fc4','模拟');
    if(cursor&&!press){
      ctx.strokeStyle='#1e425fa9';ctx.lineWidth=1;ctx.beginPath();
      ctx.arc(cursor[0],cursor[1],Math.max(5,grid.radius*scale),0,tau);ctx.stroke();
    }
    const meters=[.1,.2,.5,1,2,5,10,20,50,100,200].filter(i=>i*scale<=W*.18).at(-1)||.1;
    const span=meters*scale;
    ctx.fillStyle='#ffffffde';ctx.fillRect(9,H-32,span+52,24);
    ctx.strokeStyle='#365865';ctx.lineWidth=2;
    ctx.beginPath();ctx.moveTo(17,H-24);ctx.lineTo(17,H-18);ctx.lineTo(17+span,H-18);ctx.lineTo(17+span,H-24);ctx.stroke();
    text(meters+' m',span+38,H-20,'#375565',11);
    ctx.save();ctx.translate(W-24,state.showToolbar?85:27);ctx.rotate(grid.rotation);
    text('N',0,-12);ctx.fillStyle='#203c46';ctx.beginPath();ctx.moveTo(0,-3);ctx.lineTo(7,15);ctx.lineTo(0,10);ctx.lineTo(-7,15);ctx.fill();ctx.restore();
  }
  function zoom(f,x=W/2,y=H/2){
    const p=local(x,y);fit=null;scale=Math.min(260,Math.max(ortho?Math.min(W,H)/400:Math.min(W/45,H/68),scale*f));
    cx=p.x-(x-W/2)/scale;cy=p.y+(y-H/2)/scale;paint();
  }
  canvas.onwheel=e=>{e.preventDefault();zoom(Math.exp(-Math.max(-110,Math.min(110,e.deltaY))*.003),...mouse(e))};
  canvas.onpointerdown=e=>{
    if(!e.isPrimary||e.button!==0)return;
    const [x,y]=mouse(e);press={x,y,cx,cy,id:e.pointerId};canvas.setPointerCapture(e.pointerId);
  };
  canvas.onpointermove=e=>{
    cursor=mouse(e);
    if(press&&press.id===e.pointerId){
      const dx=cursor[0]-press.x,dy=cursor[1]-press.y;
      if(Math.hypot(dx,dy)>4)press.dragged=true;
      if(press.dragged){fit=null;cx=press.cx-dx/scale;cy=press.cy+dy/scale;canvas.style.cursor='grabbing'}
    }
    paint();
  };
  canvas.onpointerleave=()=>{cursor=null;paint()};
  canvas.onpointercancel=()=>{press=null;canvas.style.cursor=''};
  canvas.onpointerup=e=>{
    if(!press||press.id!==e.pointerId)return;
    const click=!press.dragged,[x,y]=mouse(e);press=null;canvas.style.cursor='';
    if(click&&e.isTrusted){const q=local(x,y);pick(grid.world(q.x,q.y))}
  };
  if(ortho)for(const img of [base,ortho.overlay])img.addEventListener('load',()=>paint());
  new ResizeObserver(()=>paint()).observe(canvas);
  return {paint,zoom,focus:key=>{fit=key;paint()}};
}
