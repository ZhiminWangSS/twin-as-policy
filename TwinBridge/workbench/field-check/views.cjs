const {chromium}=require('playwright');
(async()=>{
const b=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true,args:['--disable-background-networking','--disable-sync','--disable-extensions','--no-first-run','--enable-unsafe-swiftshader']});
try{
const ctx=await b.newContext({viewport:{width:1280,height:810}});
await ctx.route('**/*',r=>/^(http:\/\/127\.0\.0\.1:8000\/|blob:|data:)/.test(r.request().url())&&r.request().method()==='GET'?r.continue():r.abort());
const p=await ctx.newPage();p.on('pageerror',e=>console.error(e));
p.on('websocket',()=>{throw Error('Unexpected connection')});
await p.goto('http://127.0.0.1:8000/interactive.html?scene=harbor_360_v1');
await p.waitForFunction(()=>document.documentElement.dataset.scene==='harbor_360_v1');
await p.addStyleTag({content:'#threeHost {position:fixed!important;top:0!important;left:0!important;width:640px!important;height:360px!important;z-index:999999!important} #driveOverlay,.pane-bar,.pane-footer-overlay{display:none!important}'});
await p.evaluate(()=>dispatchEvent(new Event('resize')));
for(let [name,x,y,h] of [['wall',46.32,37.78,-89.25],['stair',48.47,38.32,-89.25],['mid',47.39,38.05,-89.25],['geom',43.40,32.56,-114.18]]){
 await p.evaluate(([x,y,h])=>{window.TwinTeleop.teleport(x,y,.42,h*Math.PI/180);window.setCameraMode('fpv')},[x,y,h]);
 await p.waitForTimeout(700);
 await p.locator('#threeHost canvas').first().screenshot({path:name+'-view.jpg',quality:88,timeout:6000});
}
}finally{await b.close();}
})().catch(e=>{console.error(e.message);process.exitCode=1});
