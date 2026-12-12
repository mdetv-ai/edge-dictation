// Render guide pictures. usage: node gshot.js PAGE.html views.json outdir
// Each view -> outdir/<id>.png and outdir/<id>.json (label anchor candidates, camera). three.js comes from the CDN the page names, or from a local copy if THREE_JS names one (no network).
const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
const THREE_JS=process.env.THREE_JS||'';
(async()=>{
const [page,vf,out]=process.argv.slice(2);
const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});
const p=await b.newPage({viewport:{width:2600,height:1800}});
const errs=[];p.on('pageerror',e=>errs.push(String(e)));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
if(THREE_JS)await p.route('**/three.min.js',r=>r.fulfill({path:THREE_JS,contentType:'application/javascript'}));
await p.goto('file://'+path.resolve(page));
await p.waitForFunction(()=>window.__gReady===true,{timeout:120000});
const views=JSON.parse(fs.readFileSync(vf,'utf8'));fs.mkdirSync(out,{recursive:true});
let n=0;const bad=[];
for(const v of views){
  let r;try{r=await p.evaluate(v=>window.__g(v),v);}catch(e){bad.push(v.id+': '+String(e).slice(0,300));continue;}
  fs.writeFileSync(path.join(out,v.id+'.png'),Buffer.from(r.png.split(',')[1],'base64'));
  delete r.png;fs.writeFileSync(path.join(out,v.id+'.json'),JSON.stringify(r));n++;}
console.log(JSON.stringify({rendered:n,of:views.length,failed:bad,errors:errs.slice(0,5)}));await b.close();
process.exit(bad.length||errs.length?1:0);})();
