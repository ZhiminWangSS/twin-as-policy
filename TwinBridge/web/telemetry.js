import {cloudView} from './cloud-view.js';

// No control path. This view never writes the twin pose or a navigation goal.
export function sensors(host,source) {
  const box=document.createElement('details');
  box.className='tb-sensors'; box.open=true;
  box.innerHTML=`<summary>Go2 · 只读监测 <b data-k="state">连接中</b></summary>
    <div class="tb-body">
      <div class="tb-slot"></div>
      <div class="tb-row"><span>FAST-LIO</span><b data-k="rate"></b></div>
      <div class="tb-row"><span>SSH 往返</span><b data-k="rtt"></b></div>
      <div class="tb-row"><span>前视 / 遥控</span><b data-k="health"></b></div>
      <div class="tb-row"><span>整平标定</span><b data-k="level"></b></div>
      <div class="tb-warn" data-k="reg"></div>
    </div>`;
  host.append(box);
  const field=k=>box.querySelector('[data-k="'+k+'"]');
  const viewer=cloudView(box.querySelector('.tb-slot'));
  let packet,seen=0,socket,retry,closed=false;
  function render(q) {
    packet=q;
    const p=q?.odom,r=q?.registration;
    field('state').textContent=p?'在线':'等待数据';
    field('state').style.color=p?'#74f1cf':'#ffd18b';
    field('rate').textContent=p?p.hz.toFixed(1)+' Hz · '+p.age_ms+' ms':'—';
    field('rtt').textContent=Number.isFinite(q?.ssh_rtt_ms)?q.ssh_rtt_ms+' ms':'—';
    const camera={fresh:'正常',stale:'过期',duplicate:'重复帧',starting:'启动中',idle:'空闲'};
    field('health').textContent=q?(camera[q.camera]||'无画面')+' / '+q.remote:'—';
    field('level').textContent=p?(q.calibration==='current'?'本轮有效':'上一轮 · 未确认'):'—';
    field('reg').textContent=r?'V2 参考 · 拟合 '+Math.round(r.inlier*100)+'% · 绝对位置未核验':'房间预设 · 位置和航向未核验';
    field('health').style.color=q?.remote==='FAULT'?'#ffc28a':'';
    viewer.update(p&&q.lidar==='fresh'?q.cloud:null,p);
  }
  const url=new URL('/telemetry',source);
  function connect(){
    const ws=socket=new WebSocket(url);
    ws.onmessage=e=>{
      if(closed||ws!==socket)return;
      try{
        const q=JSON.parse(e.data);
        if(q.schema!=='twinbridge.telemetry.v1'||q.shadow!==true)return render(null);
        seen=performance.now();render(q);
      }catch{render(null)}
    };
    ws.onclose=()=>{if(!closed&&ws===socket){render(null);retry=setTimeout(connect,3000)}};
  }
  const timer=setInterval(()=>{if(packet&&performance.now()-seen>850)render(null)},250);
  render(null);connect();
  return ()=>{closed=true;clearInterval(timer);clearTimeout(retry);socket.close();viewer.dispose();box.remove()};
}
