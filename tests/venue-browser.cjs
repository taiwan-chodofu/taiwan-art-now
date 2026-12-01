const engineName=process.env.TEST_BROWSER_ENGINE||'chromium';
const {[engineName]:engine}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
(async()=>{
 const browser=await engine.launch({headless:true});
 try {
 for(const width of [320,390,768,1440]) for(const colorScheme of ['light','dark']) for(const lang of ['zh','ja','en']){
 const page=await browser.newPage({viewport:{width,height:800},colorScheme});
 await page.route('https://fonts.googleapis.com/**',r=>r.abort());
 await page.setContent(fs.readFileSync('/tmp/venue-'+lang+'.html','utf8'));
 const metrics=await page.evaluate(()=>({overflow:document.documentElement.scrollWidth>innerWidth,links:[...document.querySelectorAll('a')].map(a=>({height:a.getBoundingClientRect().height,width:a.getBoundingClientRect().width})),current:document.querySelectorAll('[aria-current="page"]').length}));
 assert.equal(metrics.overflow,false,JSON.stringify({width,colorScheme,lang,metrics}));
 assert.equal(metrics.current,1);
 assert.ok(metrics.links.every(a=>a.height>=44),JSON.stringify(metrics));
 await page.close();
 }
 console.log('24 responsive cases passed');
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
