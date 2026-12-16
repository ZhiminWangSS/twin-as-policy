from landmarks import *
from search import target
import base64
key='check';q,w,t,wall,_,z=solve(key)
u=z[(z[:,0]>4)&(z[:,0]<8.8)&(z[:,1]<-.2)&(z[:,1]>-5)&(z[:,2]>.25)&(z[:,2]<1.2),:2]
p=least_squares(lambda p:np.linalg.norm(u-p,axis=1)-2.93,[7.4,-4],loss='soft_l1',f_scale=.05).x
arc=np.array([7-p[1],-12.45+p[0]])
pts,ids,names=target()
def select(a):
 a=a[(a[:,2]>.16)&(a[:,2]<1.55)]
 return a[:,:2]
s=select(pts);s=s[(s[:,0]>-1)&(s[:,0]<17)&(s[:,1]>-18)&(s[:,1]<.1)]
r=select(z)
def xy(a):
 a=norm(a,.04)
 return np.round(a*100).astype(int).tolist()
data=dict(wall=wall.tolist(),arc=arc.tolist(),mesh=xy(s),scan=xy(np.c_[r[:,1],-r[:,0]]))
def img(name):return 'data:image/jpeg;base64,'+base64.b64encode(Path(name+'.jpg').read_bytes()).decode()
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>信息港一楼 · Go2 定位核对</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#f3f6f5;color:#17343b;font:15px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;padding:24px;max-width:1250px}header{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}h1{font-size:25px;margin:0}header span{color:#974318;background:#ffe8d5;padding:6px 14px;border-radius:20px;font-weight:600}p{color:#506b73;margin:7px 0 14px}main{display:grid;grid-template-columns:1.1fr 1fr;gap:16px}section{border:1px solid #d6e3e3;border-radius:14px;background:white;padding:16px}h2{font-size:16px;margin:0 0 7px}img{display:block;width:100%;border-radius:8px;max-height:29vh;object-fit:contain;background:#ecf2f2}canvas{display:block;margin:10px auto;width:100%;max-height:59vh;aspect-ratio:1;object-fit:contain}button{border:1px solid #cbdcdb;border-radius:7px;padding:9px 12px;background:white;color:#31545c;font-size:14px;cursor:pointer}button[aria-pressed=true]{background:#136c73;color:white}small{font-size:13px;color:#557079}#status{color:#9d4816;font-weight:600}footer{margin:15px auto}aside{display:flex;align-items:center;gap:12px;flex-wrap:wrap}b{color:#007d89}em{color:#cf591b;font-style:normal}#reason{margin-bottom:2px}@media(max-width:730px){main{grid-template-columns:1fr}body{padding:12px}img{max-height:none}h1{font-size:21px}}</style>
<header><h1>清华信息港 · 一楼大厅定位核对</h1><span>未通过全局定位核验</span></header>
<p>2026-12-16 · 本地只读快照　/　harbor_360_v1　/　两段点云共 102 帧　/　未写入锚点</p>
<main><section><h2>同一组点云，两种地标假设</h2><p>按墙面和楼梯分别对齐，两个候选机身中心相距 <strong>2.22 米</strong>。切换查看另一侧的错位。</p>
<aside><button onclick="draw(0)">A　对齐左墙</button><button onclick="draw(1)">B　对齐楼梯圆弧</button><label><input id="dots" type="checkbox" onchange="draw(active)" checked>显示雷达</label></aside>
<canvas width="1100" height="1100" aria-label="GLB 一楼模型与两组拟合位置"></canvas>
<aside><b>● 模型表面投影</b><em>● 雷达回波</em><small>箭头为候选位置与朝向</small></aside>
<p id="status"></p><small>高度截取离地 0.16–1.55 米。两组候选共用墙面推算的朝向。数字仅用于模型误差分析。</small></section>
<section><h2>机身前视　<small>16:36:54 · 一楼旋转楼梯附近</small></h2><img alt="现场前视画面" src="{{PHOTO}}"><p>左侧有白墙，右侧是旋转楼梯。正前方可见远端玻璃与座椅。</p>
<h2 id="title"></h2><img id="preview" alt="候选点仿真第一视角"><p id="reason"></p></section></main>
<footer><small>采集时间为 16:33:43–16:33:48 及 16:35:10–16:35:15。可视化使用第二段。仅对采样做局部地面整平，实拍与仿真镜头参数未联合标定。前视对照用于检查相对布局。室外定位尚未验证。</small></footer>
<script>
const data={{DATA}},views=['{{WALL}}','{{ARC}}'],c=document.querySelector('canvas'),ctx=c.getContext('2d');
let active=0;
function pt(x,y){return [50+x*60,44-y*60]}
function label(s,x,y,col='#365962'){ctx.font='bold 26px sans-serif';ctx.lineWidth=7;ctx.strokeStyle='#f5fafa';ctx.strokeText(s,x,y);ctx.fillStyle=col;ctx.fillText(s,x,y)}
function draw(i){
 active=i;document.querySelectorAll('button').forEach((el,k)=>el.setAttribute('aria-pressed',k===i));
 const p=i?data.arc:data.wall;
 ctx.fillStyle='#f5fafa';ctx.fillRect(0,0,1100,1100);
 ctx.fillStyle='#dfeaea';for(let j=0;j<=17;j++){ctx.fillRect(0,44+j*60,1100,1.5);ctx.fillRect(50+j*60,0,1.5,1100)}
 for(const [points,dx,dy,color,size] of [[data.mesh,0,0,'#127381a0',3.7],[document.querySelector('#dots').checked?data.scan:[],p[0],p[1],'#e55c1ccf',4.3]]){
 ctx.fillStyle=color;for(const [x,y] of points){const [u,v]=pt(x/100+dx,y/100+dy);ctx.fillRect(u,v,size,size)}
 }
 ctx.strokeStyle='#337a8690';ctx.lineWidth=3.5;ctx.setLineDash([8,6]);ctx.beginPath();ctx.arc(...pt(7,-12.45),2.93*60,0,Math.PI*2);ctx.stroke();ctx.setLineDash([]);
 for(const [s,x,y] of [['西门',.7,-6],['前台',7.35,-8.85],['旋转楼梯',6.1,-12.45],['左墙',12.2,-7.7],['玻璃幕墙',6,-15.38]])label(s,...pt(x,y))
 for(const [k,v]of [data.wall,data.arc].entries()){
 const [a,b]=pt(...v);ctx.strokeStyle='white';ctx.lineWidth=5;ctx.fillStyle=k===i?'#193e76':'#8d9fa7';ctx.beginPath();ctx.moveTo(a+2,b+35);ctx.lineTo(a-20,b-18);ctx.lineTo(a,b-10);ctx.lineTo(a+20,b-18);ctx.closePath();ctx.stroke();ctx.fill();label(k?'B':'A',a-9,b-25)}
 ctx.fillStyle='#365962';ctx.fillRect(72,1017,120,5);label('2 m',107,1005);
 document.getElementById('preview').src=views[i];document.getElementById('title').textContent='仿真第一视角 · '+(i?'B　楼梯假设':'A　墙面假设');
 document.getElementById('status').textContent=i?'B 点靠近模型墙面，与实测左侧约 2.52 米间距冲突。':'A 点符合左墙距离，但模拟前台挡住了前方通道。';
 document.getElementById('reason').textContent=i?'楼梯和通道大致同侧，但左墙过近，盆栽也明显遮挡视线。':'正前方出现前台，无法复现实拍中通向幕墙的空隙。';
}
draw(0)
</script></html>"""
f=Path('./信息港一楼-Go2定位核对.html')
f.write_text(page.replace('{{PHOTO}}',img('current')).replace('{{WALL}}',img('wall-view')).replace('{{ARC}}',img('stair-view')).replace('{{DATA}}',json.dumps(data,separators=(',',':'))))
f.chmod(0o600)
print(f,f.stat().st_size)
