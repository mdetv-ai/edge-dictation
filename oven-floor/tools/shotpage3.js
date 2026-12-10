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
await p.waitForTimeout(5000);
const info=await p.evaluate(()=>({sw:document.documentElement.scrollWidth, cw:document.documentElement.clientWidth,
  conns:document.querySelectorAll('#v3d-conns > li').length, list:document.querySelectorAll('#v3d-list button').length,
  bad:[...document.querySelectorAll('.v3d-ct.bad')].map(x=>x.closest('button').textContent.trim()).slice(0,10),
  views:document.querySelectorAll('#v3d-views button').length, figs:document.querySelectorAll('#h-set ~ figure, section[aria-labelledby=h-set] figure').length,
  wide:[...document.querySelectorAll('body *')].filter(el=>{const r=el.getBoundingClientRect();return r.right>document.documentElement.clientWidth+1 && !el.closest('.fig,.tablewrap,.v3d-stage')}).slice(0,5).map(el=>el.tagName+'.'+el.className+' '+Math.round(el.getBoundingClientRect().right))}));
console.log(name,JSON.stringify(info),errs.slice(0,4));
await (await p.$('#v3d')).screenshot({path:name+'-3d.png'});
await (await p.$('section[aria-labelledby=h-review]')).screenshot({path:name+'-review.png'});
await (await p.$('header.sheet-head')).screenshot({path:name+'-head.png'});
const c=await p.$('.v3d-cwrap'); await c.screenshot({path:name+'-conns.png'});
await p.close();}
await b.close();})();
