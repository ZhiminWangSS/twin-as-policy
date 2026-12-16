const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
const b=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true,args:['--disable-background-networking','--disable-sync','--disable-extensions','--no-first-run','--enable-unsafe-swiftshader']});
try {
const context=await b.newContext({viewport:{width:1500,height:960},deviceScaleFactor:1});
await context.route('**/*',r=>/^(http:\/\/127\.0\.0\.1:(8000|8765|8766)\/|blob:|data:)/.test(r.request().url())&&r.request().method()==='GET'?r.continue():r.abort());
const p=await context.newPage(),errors=[];
p.on('pageerror',e=>{console.log('pageerror',e.stack?.slice(0,430));errors.push(e.message)});
p.on('console',m=>{if(['warning','error'].includes(m.type())&&!/GPU stall|DEPRECATED/.test(m.text()))console.log(m.type(),m.text().slice(0,185))});
p.on('response',r=>{if(!r.ok()&&!r.url().includes('front.jpg'))console.log('http',r.status(),r.url().slice(0,136));if(r.url().endsWith('scene_web.glb'))console.log('GLB',r.status(),r.url())});
const addr=process.argv[2]||'8000/harbor-check.html', prefix=process.argv[3]||'campus';
await p.goto('http://127.0.0.1:'+addr,{waitUntil:'domcontentloaded'});
const status=async()=>console.log(prefix,await p.evaluate(()=>Object.fromEntries(['#glbLoaderBadge','#mapHint','#routeDistTag','#teleEnu','#sourceTag','#originLabel','#location','#accuracy','#pPhase','#wsStatus'].map(k=>[k,document.querySelector(k)?.textContent?.trim().slice(0,86)]))));
await p.waitForFunction(()=>document.documentElement.dataset.scene==='harbor_360_v1',null,{timeout:35000}).catch(async()=>{await status();throw Error('scene load failed')});
await p.waitForTimeout(1600);
await status();
async function snap(key){
 await p.screenshot({path:key+'.jpg',type:'jpeg',quality:87,timeout:30000});
}
await snap(prefix);
if(prefix==='campus'){
 for(const key of ['planned','research_hall','indoor_outdoor','walkthrough','indoor']){
   await p.selectOption('#presetSelect',key);await p.waitForTimeout(300);await status();
 }
 await p.waitForTimeout(1100);await snap('floor');
 await p.evaluate(()=>window.setCameraMode('suite'));await p.waitForTimeout(950);await snap('suite');
 await p.selectOption('#roomView','indoor_lab');await p.waitForTimeout(1100);await snap('lab');
}
if(prefix==='shadow'){
 for(const key of ['planned','indoor_outdoor','lab']){
  await p.selectOption('#preset',key);await p.waitForTimeout(450);await status();
 }
 await snap('shadow-plan');
}
assert.equal(errors.length,0);
}finally{await b.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
