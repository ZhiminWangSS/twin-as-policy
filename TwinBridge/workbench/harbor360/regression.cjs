const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
(async()=>{
const b=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true,args:['--disable-background-networking','--disable-sync','--disable-extensions','--no-first-run','--enable-unsafe-swiftshader']});
try {
const context=await b.newContext({viewport:{width:1500,height:960},deviceScaleFactor:1});
await context.route('**/*',r=>/^(http:\/\/127\.0\.0\.1:(8000|8765|8766)\/|blob:|data:)/.test(r.request().url())&&r.request().method()==='GET'?r.continue():r.abort());
const errors=[];
async function screen(route,mode){
 const p=await context.newPage();
 p.on('pageerror',e=>{console.error('pageerror',e.stack?.slice(0,330));errors.push(e.message)});
 p.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,158))});
 const assets=[];
 p.on('response',r=>{if(/(glb|navigation.json|manifest.json|grid.json)$/.test(r.url()))assets.push([r.status(),r.url().split('/').slice(-2).join('/')])});
 await p.goto('http://127.0.0.1:'+route,{waitUntil:'domcontentloaded',timeout:13000});
 if(mode==='legacy'){
   await p.waitForSelector('#threeHost[data-loaded="true"]',{timeout:20000});
   assert(!assets.some(a=>a[1].includes('harbor_360_v1')));
 }else{
   await p.waitForFunction(()=>document.documentElement.dataset.scene==='harbor_360_v1',null,{timeout:22000});
   assert.equal(assets.filter(a=>a[0]===200&&a[1].includes('harbor_360_v1')).length,4);
 }
 await p.waitForTimeout(700);
 console.log(route,assets);
 const text=q=>p.locator(q).textContent();
 if(mode==='unified'){
   assert.equal(await text('#routeDistTag'),'未规划');
   await p.locator('[data-layer="floor"]').click();
   await p.waitForTimeout(1000);
   assert(Math.abs((await p.evaluate(()=>TwinTeleop.getPose())).enu.z-9.42)<.001);
   const box=await p.locator('#floorCanvas').boundingBox(),z=Math.min(box.width/21,box.height/22);
   const click=(x,y)=>p.mouse.click(box.x+box.width*.5+(x-9)*z,box.y+box.height*.5-(y-23.7)*z);
   await click(9.24,18.64);
   await p.waitForTimeout(380);
   console.log('picked',await text('#mapHint'),await text('#routeDistTag'));
   assert((await text('#routeDistTag')).includes('5 cm'));
   await p.screenshot({path:'interactive-3f.jpg',quality:90});
   const [download]=await Promise.all([p.waitForEvent('download',{timeout:5000}),p.evaluate(()=>window.exportRouteGeoJSON())]);
   const out=JSON.parse(fs.readFileSync(await download.path(),'utf8'));
   assert(out.simulationOnly&&out.traversability_verified&&out.waypoints.every(w=>w.enu_m[2]===9.42));
   assert.equal(out.scene,'harbor_360_v1.round1');
   console.log('export',out.commit,out.total_length_m,out.model_sha256.slice(0,12));
   await p.locator('#playBtn').click();
   await p.waitForTimeout(1300);
   await p.locator('#playBtn').click();
   const body=await p.evaluate(()=>TwinTeleop.getPose().enu);
   assert(Math.hypot(body.x-50.678,body.y-69.824)>.02);
   console.log('local simulation only',body);
   for(const [name,dist] of Object.entries({planned:'101.9',research_hall:'71.7',indoor_outdoor:'188.5',walkthrough:'505.4',indoor:'29.3'})){
     await p.selectOption('#presetSelect',name);
     assert((await text('#routeDistTag')).startsWith(dist),name);
   }
   await p.selectOption('#roomView','office');
   await p.waitForTimeout(1050);
   await p.screenshot({path:'office.jpg',quality:90});
   await p.selectOption('#roomView','corridor');
   await p.waitForTimeout(600);
   await p.selectOption('#roomView','lift');
   await p.selectOption('#roomView','lobby');
   await p.locator('[data-layer="ortho"]').click();
   for(const key of ['stair','entrance','eco','lab'])await p.selectOption('#roomView',key);
   for(const key of ['rd','garden','loop','lobby']){
     await p.selectOption('#presetSelect',key);
     assert((await text('#mapHint')).includes('仅用于仿真'),await text('#mapHint'));
     console.log(key,await text('#routeDistTag'));
   }
   console.log('9 presets & 8 indoor/landmark cameras OK');
   await p.selectOption('#sceneSelect','legacy');
   await p.waitForURL('**/legacy.html?scene=legacy');
   await p.waitForSelector('#glbLoaderBadge.hidden',{state:'attached',timeout:16000});
   assert.equal(await p.locator('#sceneSelect').inputValue(),'legacy');
   await p.selectOption('#sceneSelect','harbor_360_v1');
   await p.waitForURL('**/interactive.html?scene=harbor_360_v1');
   await p.waitForFunction(()=>document.documentElement.dataset.scene==='harbor_360_v1',null,{timeout:23000});
   console.log('legacy round trip OK');
 }else if(mode==='bridge'){
   await p.waitForSelector('.tb-sensors',{timeout:11000});
   console.log('WS',await text('#wsStatus'),await text('[data-k=rate]'),await text('[data-k=health]'),await text('#teleEnu'));
 }else if(mode==='shadow'){
   console.log('SHADOW',await text('#location'),await text('#sourceTag'),await text('#hz'));
   await p.selectOption('#preset','lab');
   assert((await text('#routeDistTag')).startsWith('29.3'));
 }else if(mode==='legacy'){
   console.log('separate operator preview',await text('#pPhase'),await text('#pWhy'));
 }
 await p.close();
}
const stage=process.argv.includes('--stage');
const tasks=stage?[['8000/harbor-check.html','unified'],['8000/harbor-check.html?bridge=twinbridge','bridge']]:
 [['8000/','unified'],['8000/interactive.html?bridge=twinbridge','bridge'],['8765/?source=live&view=labv2','shadow'],['8766/?mode=shadow','legacy']];
for(const args of tasks)await screen(...args);
assert.deepStrictEqual(errors,[]);console.log('all passed');
}finally{await b.close()}
})().catch(e=>{console.error(e.stack);process.exitCode=1})
