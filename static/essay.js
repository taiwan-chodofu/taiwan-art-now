(()=>{const input=document.getElementById('share-url');if(!input)return;const status=document.getElementById('share-status');const native=document.getElementById('native-share');if(navigator.share){native.hidden=false;native.addEventListener('click',async()=>{try{await navigator.share({title:document.title,url:input.value});}catch(e){if(e.name!=='AbortError')status.textContent='無法開啟分享功能，請複製連結。';}});}document.getElementById('copy-link').addEventListener('click',async()=>{try{await navigator.clipboard.writeText(input.value);status.textContent='已複製連結';}catch(e){input.focus();input.select();status.textContent='請長按連結並選擇複製。';}});const body=document.getElementById('essay-body'),bar=document.getElementById('reading-progress');bar.hidden=false;function update(){const r=body.getBoundingClientRect();bar.value=Math.max(0,Math.min(100,(innerHeight-r.top)/Math.max(1,r.height)*100));}addEventListener('scroll',update,{passive:true});addEventListener('resize',update);update();})();
(()=>{try{if(new URLSearchParams(location.search).has('_exclude_ga'))localStorage.setItem('taiwan_art_ga_exclude','1');if(localStorage.getItem('taiwan_art_ga_exclude'))return;}catch(e){return;}window['ga-disable-G-ZHBVKMZCWG']=!/^(www\.)?taiwan-art-now\.onrender\.com$/.test(location.hostname);window.dataLayer=window.dataLayer||[];function gtag(){window.dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-ZHBVKMZCWG');const script=document.createElement('script');script.async=true;script.src='https://www.googletagmanager.com/gtag/js?id=G-ZHBVKMZCWG';document.head.appendChild(script);const body=document.getElementById('essay-body');if(!body)return;const canonical=document.querySelector('link[rel="canonical"]');
const path=new URL(canonical?canonical.href:location.href).pathname;
const match=path.match(/^\/essays\/([^/]+)(?:\/([^/]+))?\/?$/);
const event=(name,params={})=>gtag('event',name,{essay_id:match?match[1]:'unknown',essay_edition:match&&match[2]?match[2]:'first',...params});
event('essay_view');
// Exposure is not proof of reading. Sample visible content, never infer skipped chapters.
const chapters=Array.from(body.querySelectorAll('section[aria-labelledby]')).map(el=>({el,id:el.getAttribute('aria-labelledby'),ms:0,sent:0,seen:false}));
const milestones=[10,25,50,75,90,100], reached=new Set();
let previous=performance.now(),completed=false;
function sample(){
  const now=performance.now(),elapsed=Math.min(1000,Math.max(0,now-previous));previous=now;
  if(document.visibilityState!=='visible')return;
  const r=body.getBoundingClientRect();
  if(r.bottom>0&&r.top<innerHeight&&r.height>0){
    for(const percent of milestones){
      const y=r.top+r.height*percent/100;
      if(!reached.has(percent)&&y>=0&&y<=innerHeight){
        reached.add(percent);event('essay_progress',{percent_scrolled:percent});
      }
    }
    if(!completed&&r.bottom>=0&&r.bottom<=innerHeight){completed=true;event('essay_read_complete');}
  }
  let best=null,largest=0;
  for(const chapter of chapters){
    const b=chapter.el.getBoundingClientRect(),visible=Math.max(0,Math.min(b.bottom,innerHeight)-Math.max(b.top,0));
    if(visible>=Math.min(100,b.height/2)&&visible>largest){best=chapter;largest=visible;}
  }
  if(best){
    if(!best.seen){best.seen=true;event('essay_chapter_view',{chapter_id:best.id});}
    best.ms+=elapsed;
    if(best.ms-best.sent>=15000)flushChapter(best);
  }
}
function flushChapter(chapter){
  const seconds=Math.floor((chapter.ms-chapter.sent)/1000);
  if(seconds>0){chapter.sent+=seconds*1000;event('essay_chapter_time',{chapter_id:chapter.id,visible_seconds:seconds});}
}
function flush(){chapters.forEach(flushChapter);}
setInterval(sample,1000);
document.addEventListener('visibilitychange',()=>{previous=performance.now();if(document.visibilityState==='hidden')flush();});
addEventListener('pagehide',flush);
document.querySelectorAll('nav[aria-label="目錄"] a').forEach(a=>a.addEventListener('click',()=>event('essay_toc_click',{chapter_id:a.hash.slice(1)})));
sample();
document.querySelectorAll('#share .actions a').forEach(a=>a.addEventListener('click',()=>event('essay_share_click',{method:a.textContent.trim().startsWith('LINE')?'line':'facebook'})));document.querySelectorAll('#share button').forEach(b=>b.addEventListener('click',()=>event('essay_share_click',{method:b.id==='copy-link'?'copy':'native'})));document.querySelectorAll('details a').forEach(a=>a.addEventListener('click',()=>event('essay_reference_click')));document.querySelectorAll('.explore a').forEach(a=>a.addEventListener('click',()=>event('essay_explore_click',{destination:new URL(a.href).pathname})));})();

// Desktop: mark the chapter currently being read in the side table of contents (no analytics, purely visual).
(()=>{const links=Array.from(document.querySelectorAll('nav[aria-label="目錄"] a[href^="#"]'));if(!links.length||!('IntersectionObserver'in window))return;
const map=new Map();links.forEach(a=>{const h=document.getElementById(a.getAttribute('href').slice(1));if(h)map.set(h,a);});
const io=new IntersectionObserver(entries=>{entries.forEach(e=>{if(e.isIntersecting){links.forEach(a=>a.classList.remove('is-current'));map.get(e.target).classList.add('is-current');}});},{rootMargin:'0px 0px -70% 0px'});
map.forEach((a,h)=>io.observe(h));})();
