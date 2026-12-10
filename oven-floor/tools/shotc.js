// node shotc.js outdir W H : renders every connection view via __v3dConn
const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
(async()=>{const W=+(process.argv[3]||1154),H=+(process.argv[4]||720);
const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});
const p=await b.newPage({viewport:{width:W+340,height:H+300}});
const errs=[];p.on('pageerror',e=>errs.push(String(e)));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
await p.route('**/three.min.js',r=>r.fulfill({path:__dirname+'/cdn/three.min.js',contentType:'application/javascript'}));
await p.route('**/OrbitControls.js',r=>r.fulfill({path:__dirname+'/cdn/OrbitControls.js',contentType:'application/javascript'}));
await p.goto('file://'+__dirname+'/test3d.html');
await p.addStyleTag({content:`.v3d-stage{height:${H}px!important;width:${W}px!important;min-height:0!important}.v3d-main{grid-template-columns:${W}px 300px!important}`});
await p.waitForTimeout(2200);
const n=await p.evaluate(()=>window.OVEN_PARTS.conns.length);const out=process.argv[2]||'conn';fs.mkdirSync(out,{recursive:true});
for(let i=0;i<n;i++){await p.evaluate(i=>window.__v3dConn(i),i);await p.waitForTimeout(120);const d=await p.evaluate(i=>window.__v3dConn(i),i);
  const id=await p.evaluate(i=>window.OVEN_PARTS.conns[i].id,i);fs.writeFileSync(path.join(out,String(i).padStart(2,'0')+'-'+id+'.png'),Buffer.from(d.split(',')[1],'base64'));}
console.log('rendered',n,'errors',errs.slice(0,5));await b.close();})();
