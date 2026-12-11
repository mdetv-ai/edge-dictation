// Manual page-overflow check: lists pages where any content runs past the footer or off the right edge.
const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1400,height:1000}});
await p.goto('file:///home/user/edge-dictation/oven-floor/manual.html');
await p.emulateMedia({media:'print'});
const r=await p.evaluate(()=>[...document.querySelectorAll('.pg')].map((pg,i)=>{
  const bd=pg.querySelector('.bd'), ft=pg.querySelector('.ft'), P=pg.getBoundingClientRect(), F=ft?ft.getBoundingClientRect():P;
  const t=(pg.querySelector('h1,h2')||{}).textContent||'';
  const bad=[...bd.querySelectorAll('*')].filter(e=>{const a=e.getBoundingClientRect();return a.height>0&&(a.bottom>F.top+0.5||a.right>P.right+0.5)});
  return {page:i+1,title:t.trim().slice(0,60),overflowing:bad.length,worst:bad.length?Math.round(Math.max(...bad.map(e=>e.getBoundingClientRect().bottom))-F.top):0}}));
console.log(r.length+' pages'); for(const x of r) if(x.overflowing) console.log('OVERFLOW',JSON.stringify(x));
await b.close();})();
