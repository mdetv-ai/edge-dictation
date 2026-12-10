const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});
const p=await b.newPage({viewport:{width:1500,height:950}});
await p.route('**/three.min.js',r=>r.fulfill({path:__dirname+'/cdn/three.min.js',contentType:'application/javascript'}));
await p.route('**/OrbitControls.js',r=>r.fulfill({path:__dirname+'/cdn/OrbitControls.js',contentType:'application/javascript'}));
await p.goto('file://'+__dirname+'/test3d.html');await p.waitForTimeout(2500);
await p.evaluate(()=>window.__v3dGo(9));await p.waitForTimeout(400);
const r=await p.evaluate(()=>{const c=document.getElementById('v3d-canvas').getBoundingClientRect();
  const out=[];for(const [dx,dy] of [[60,40],[200,60],[400,80]]){const e=document.elementFromPoint(c.left+dx,c.top+dy);out.push([dx,dy,e&&e.tagName,e&&e.id,e&&e.className]);}
  return {c:[c.left,c.top,c.width,c.height],out};});
console.log(JSON.stringify(r));
await p.screenshot({path:'probe.png'});await b.close();})();
