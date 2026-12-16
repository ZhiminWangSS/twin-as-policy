import test from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {WebSocket} from 'ws';

// Bind only an ephemeral loopback port. This test instance cannot open SSH.
test('HTTP / WebSocket integration, isolated from Go2', {timeout:16000}, async t=>{
  const app=spawn(process.execPath,['server.mjs','--test-offline'],{stdio:['ignore','pipe','inherit']});
  t.after(()=>app.kill('SIGTERM'));
  const [line]=await once(app.stdout,'data');
  const root=String(line).match(/http:\/\/127\.0\.0\.1:\d+/)[0];
  const socketRoot=root.replace(/^http:/,'ws:');
  const get=(path,options={})=>fetch(root+path,options);
  const reject=async(path,code,options={})=>{
    const ws=new WebSocket(socketRoot+path,options);
    await assert.rejects(once(ws,'open'),new RegExp('response: '+code));
  };
  await t.test('telemetry is passive, localhost only and does not fake offline scans',async()=>{
    const origin='http://127.0.0.1:8000';
    const r=await get('/api/telemetry',{headers:{origin}});
    assert.equal(r.headers.get('access-control-allow-origin'),origin);
    const q=await r.json();
    assert.equal(q.shadow,true);assert.equal(q.odom,null);assert.equal(q.cloud,null);
    assert.equal((await get('/api/telemetry',{method:'POST'})).status,405);
    assert.equal((await get('/api/telemetry',{headers:{origin:'https://zhiminwangss.github.io'}})).status,403);
    await reject('/telemetry',503,{origin});
    await reject('/telemetry',403,{origin:'https://example.org'});
  });
  await t.test('only local, read-only HTTP routes are accepted',async()=>{
    const status=await (await get('/api/status')).json();
    assert.ok(status.offline&&status.shadow&&!status.reader);
    assert.equal(status.replay_frames,220);
    const home=await get('/');
    assert.match(await home.text(),/TwinBridge/);
    for(const path of ['/api/odom','/api/pano.jpg','/api/front.jpg'])
      assert.equal((await get(path)).status,503);
    for(const path of ['/api/stop','/api/move_to'])
      assert.equal((await get(path,{method:'POST'})).status,405);
    assert.equal((await get('/api/status',{headers:{Origin:'https://example.org'}})).status,403);
    assert.equal((await get('/server.mjs')).status,404);
    assert.equal((await get('/reader.py')).status,404);
  });
  await t.test('no write path, untrusted origin, bad anchor, or accidental live connection',async()=>{
    await reject('/go2_odom',503);
    await reject('/move_to',404);
    await reject('/replay?rate=100',400);
    await reject('/replay?e=0',400);
    await reject('/replay',403,{origin:'https://zhiminwangss.github.io'});
    const ws=new WebSocket(socketRoot+'/replay',{origin:root});
    ws.once('open',()=>ws.send('test'));
    const [code]=await once(ws,'close');
    assert.equal(code,1008);
  });
  await t.test('two complete replay streams, independent anchors and clean close',async()=>{
    const play=async(params)=>{
      const ws=new WebSocket(socketRoot+'/replay?rate=4'+params,{origin:root});
      const poses=[];
      ws.on('message',raw=>poses.push(JSON.parse(raw)));
      const [code]=await once(ws,'close');
      assert.equal(code,1000);
      assert.equal(poses.length,220);
      poses.forEach((p,i)=>{
        assert.ok(p.shadow&&p.anchor_type==='virtual'&&p.frame==='ENU'&&p.source==='replay');
        assert.equal(p.seq,i+1);
        if(i)assert.ok(p.stamp>poses[i-1].stamp);
      });
      return poses;
    };
    const [a,b]=await Promise.all([play(''),play('&e=0&n=0&u=1&deg=90')]);
    assert.equal(b[0].x,0);assert.equal(b[0].y,0);
    assert.ok(Math.abs(b[0].yaw-Math.PI/2)<1e-12);
    const {replay_anchor:r}=await (await get('/api/status')).json();
    assert.ok(Math.abs(a.at(-1).x-r.x-1.632*Math.cos(r.yaw))<.002);
    assert.ok(Math.abs(b.at(-1).y-1.632)<.01);
    assert.equal((await (await get('/api/status')).json()).reader,false);
  });
});
