const engineName=process.env.NAV_TEST_ENGINE||'chromium';
const {[engineName]:engine}=require('playwright');
const outFile=engineName==='chromium'?'navigation-measurements.json':`navigation-measurements-${engineName}.json`;
const fs=require('node:fs');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await engine.launch({headless:true});
 const rows=[];
 try{
 for(const width of [320,375,390,430]) for(const colorScheme of ['light','dark']){
 const page=await browser.newPage({viewport:{width,height:844},colorScheme});
 await page.goto(pathToFileURL(require('node:path').resolve(__dirname,'navigation.html')).href);
 for(const lang of ['zh','ja','en']) for(const mode of [0,1,2,3]){
 await page.locator('#language').selectOption(lang);
 await page.locator('#choices button').nth(mode).click();
 const row=await page.evaluate(()=>{
 const nav=[...document.querySelectorAll('#old,#top,#bottom')].find(n=>!n.hidden);
 const b=nav.getBoundingClientRect();
 const targets=[...nav.querySelectorAll('button')].map(x=>x.getBoundingClientRect());
 return {navWidth:b.width,navHeight:b.height,minWidth:Math.min(...targets.map(x=>x.width)),minHeight:Math.min(...targets.map(x=>x.height)),overflow:Math.max(0,document.documentElement.scrollWidth-innerWidth),clipped:targets.some(x=>x.left<0||x.right>innerWidth),labels:[...nav.querySelectorAll('button')].map(x=>x.innerText)};
 });
 rows.push({width,colorScheme,lang,mode,...row});
 await page.locator('#'+(mode===0?'old':mode===1?'top':'bottom')+' button').nth(1).click();
 if(!(await page.locator('#content').innerText()).includes('還沒想好'))throw Error('Discover navigation failed');
 await page.locator('#'+(mode===0?'old':mode===1?'top':'bottom')+' button').nth(0).click();
 }
 // Task flow for fixed bottom candidates; synthetic list state only.
 for(const mode of [2,3]){
 await page.locator('#choices button').nth(mode).click();
 await page.locator('#regionBar button').nth(3).click();
 await page.evaluate(()=>window.scrollTo(0,300));
 const before=await page.evaluate(()=>window.scrollY);
 await page.locator('#bottom button').nth(1).click();
 if(await page.locator('#regionBar').isVisible())throw Error('List filters visible in Discover');
 await page.locator('#bottom button').nth(2).click();
 if(!(await page.locator('#content').innerText()).includes('我的看展'))throw Error('My Page navigation failed');
 await page.locator('#bottom button').nth(0).click();
 if((await page.locator('#region').innerText())!=='台南')throw Error('Region not preserved');
 const after=await page.evaluate(()=>window.scrollY);
 if(Math.abs(after-before)>2)throw Error('Scroll position not restored: '+before+' -> '+after);
 }
 await page.close();
 }
 }finally{fs.writeFileSync(outFile,JSON.stringify(rows,null,2));await browser.close()}
 console.log(JSON.stringify({cases:rows.length,byMode:[0,1,2,3].map(mode=>{const a=rows.filter(r=>r.mode===mode);return {mode,cases:a.length,minWidth:Math.min(...a.map(r=>r.minWidth)),minHeight:Math.min(...a.map(r=>r.minHeight)),maxHeight:Math.max(...a.map(r=>r.navHeight)),overflow:a.filter(r=>r.overflow||r.clipped).length,below44:a.filter(r=>r.minWidth<44||r.minHeight<44).length}})},null,2));
 if(rows.length!==96)throw Error('Incomplete matrix');
 if(rows.some(r=>r.mode!==0&&(r.overflow||r.clipped||r.minWidth<44||r.minHeight<44)))throw Error('Candidate geometry target failed');
})().catch(e=>{console.error(e);process.exitCode=1});
