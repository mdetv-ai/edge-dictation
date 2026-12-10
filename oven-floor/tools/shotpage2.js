const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});
for (const [w,scheme,name] of [[1300,'light','pl'],[400,'dark','pd']]){
const p=await b.newPage({viewport:{width:w,height:950},colorScheme:scheme});
const errs=[];p.on('pageerror',e=>errs.push(String(e)));p.on('console',m=>{if(m.type()==='error'&&!/Failed to load|ERR_/.test(m.text()))errs.push(m.text())});
await p.route('**/three.min.js',r=>r.fulfill({path:__dirname+'/cdn/three.min.js',contentType:'application/javascript'}));
await p.route('**/OrbitControls.js',r=>r.fulfill({path:__dirname+'/cdn/OrbitControls.js',contentType:'application/javascript'}));
await p.route('**/fonts.g*/**',r=>r.abort());
const html=fs.readFileSync('/home/user/edge-dictation/oven-floor/oven-floor-platform.html','utf8');
await p.setContent('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>[hidden]{display:none!important}</style></head><body>'+html+'</body></html>');
await p.waitForTimeout(4000);
console.log(name,'sw',await p.evaluate(()=>document.documentElement.scrollWidth),errs.slice(0,4));
await (await p.$('#v3d')).screenshot({path:name+'-3d.png'});
await p.close();}
await b.close();})();
