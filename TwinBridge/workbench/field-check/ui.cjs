const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true,args:['--disable-background-networking','--disable-sync','--disable-extensions','--no-first-run']});
 try{
 const p=await b.newPage({viewport:{width:1180,height:861}});
 p.on('pageerror',e=>console.log(e.message));await p.goto(pathToFileURL('./信息港一楼-Go2定位核对.html').href);
 await p.locator('button').last().click();await p.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));await p.locator('#dots').click();await p.locator('#dots').click();await p.locator('button').first().click();
 await p.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));console.log(await p.evaluate(()=>[document.querySelector('#title').textContent,...Array.from(document.images,i=>i.naturalWidth)]));
 await p.screenshot({path:'verify.jpg',quality:80,fullPage:true});
 }finally{await b.close()}
})()
