// Print the guide HTML to PDF and check every page: nothing spills past its page box.
// usage: node gpdf.js guide.html out.pdf  -> prints a JSON report; exit 1 on overflow
const {chromium}=require('playwright');const path=require('path');
(async()=>{const [src,dst]=process.argv.slice(2);
const b=await chromium.launch();const p=await b.newPage({viewport:{width:1200,height:900}});
const errs=[];p.on('pageerror',e=>errs.push(String(e)));
await p.goto('file://'+path.resolve(src));await p.waitForTimeout(400);
await p.evaluate(()=>document.fonts.ready);
const rep=await p.evaluate(()=>{const out=[];document.querySelectorAll('.pg').forEach((pg,i)=>{
  const box=pg.getBoundingClientRect();const bad=[];
  pg.querySelectorAll('.fit').forEach(el=>{if(el.scrollHeight>el.clientHeight+1||el.scrollWidth>el.clientWidth+1)bad.push((el.dataset.n||el.className)+' '+el.scrollHeight+'>'+el.clientHeight);});
  pg.querySelectorAll('*').forEach(el=>{if(el.closest('.frame'))return;const r=el.getBoundingClientRect();if(r.width&&(r.bottom>box.bottom+0.5||r.right>box.right+0.5))bad.push('spill:'+(el.className||el.tagName)+' '+Math.round(r.bottom-box.bottom));});
  if(bad.length)out.push({page:i+1,id:pg.id,bad:bad.slice(0,6)});});return {pages:document.querySelectorAll('.pg').length,over:out};});
await p.pdf({path:dst,preferCSSPageSize:true,printBackground:true});
console.log(JSON.stringify({...rep,errors:errs}));await b.close();process.exit(rep.over.length||errs.length?1:0);})();
