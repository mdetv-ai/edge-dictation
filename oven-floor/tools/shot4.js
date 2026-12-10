// usage: node shot4.js views.json outdir [width height]
const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
(async()=>{const W=+(process.argv[4]||1400),H=+(process.argv[5]||900);
const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});
const p=await b.newPage({viewport:{width:W+340,height:H+300}});
const errs=[];p.on('pageerror',e=>errs.push(String(e)));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
await p.route('**/three.min.js',r=>r.fulfill({path:__dirname+'/cdn/three.min.js',contentType:'application/javascript'}));
await p.route('**/OrbitControls.js',r=>r.fulfill({path:__dirname+'/cdn/OrbitControls.js',contentType:'application/javascript'}));
await p.goto('file://'+__dirname+'/test3d.html');
await p.addStyleTag({content:`.v3d-stage{height:${H}px!important;width:${W}px!important;min-height:0!important}.v3d-main{grid-template-columns:${W}px 300px!important}`});
await p.waitForTimeout(2200);
const views=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));const out=process.argv[3]||'shots';fs.mkdirSync(out,{recursive:true});
for(const v of views){await p.evaluate(v=>window.__v3dShot(v),v);await p.waitForTimeout(150);
  const d=await p.evaluate(v=>window.__v3dShot(v),v);fs.writeFileSync(path.join(out,(v.id||v.name.replace(/\W+/g,'_'))+'.png'),Buffer.from(d.split(',')[1],'base64'));}
console.log('rendered',views.length,'errors',errs.slice(0,5));await b.close();})();
