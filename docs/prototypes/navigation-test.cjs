const {chromium}=require('playwright');
const fs=require('node:fs');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({headless:true});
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
 await page.close();
 }
 }finally{fs.writeFileSync('navigation-measurements.json',JSON.stringify(rows,null,2));await browser.close()}
 console.log(JSON.stringify({cases:rows.length,byMode:[0,1,2,3].map(mode=>{const a=rows.filter(r=>r.mode===mode);return {mode,cases:a.length,minWidth:Math.min(...a.map(r=>r.minWidth)),minHeight:Math.min(...a.map(r=>r.minHeight)),maxHeight:Math.max(...a.map(r=>r.navHeight)),overflow:a.filter(r=>r.overflow||r.clipped).length,below44:a.filter(r=>r.minWidth<44||r.minHeight<44).length}})},null,2));
 if(rows.length!==96)throw Error('Incomplete matrix');
 if(rows.some(r=>r.mode!==0&&(r.overflow||r.clipped||r.minWidth<44||r.minHeight<44)))throw Error('Candidate geometry target failed');
})().catch(e=>{console.error(e);process.exitCode=1});
