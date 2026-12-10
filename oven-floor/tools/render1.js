// Render one view of the oven-floor 3D model to a PNG.
// usage: node render1.js '<view json>' out.png
// view json (plan mm): {"tgt":[x,y,z],"az":deg,"el":deg,"d":mm,"stage":1-9,"cx":x,"cy":y,"cz":z,"cxf":false,"cyf":false,"hideT":["wool1",...],"hi":"pb"}
//   tgt = point looked at; az = compass angle of the camera from the target, measured from +x toward +y; el = elevation; d = distance.
//   stage = show phases 1..stage. cx keeps x >= cx (camera should be on the -x side), cxf:true flips it to keep x <= cx.
//   cy keeps y <= cy (camera on the +y side), cyf flips. cz keeps z <= cz (look from above). hideT hides part types by key or mark. hi highlights a type.
const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const v=JSON.parse(process.argv[2]);const out=process.argv[3]||'view.png';
if(v.tgt){const [x,y,z]=v.tgt,a=(v.az||0)*Math.PI/180,e=(v.el||20)*Math.PI/180,d=v.d||500;
  const W=(x,y,z)=>[x/1000,z/1000,-y/1000];v.t=W(x,y,z);v.p=W(x+d*Math.cos(e)*Math.cos(a),y+d*Math.cos(e)*Math.sin(a),z+d*Math.sin(e));}
v.name=v.name||'view';
const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']});
const p=await b.newPage({viewport:{width:1500,height:1100}});
await p.route('**/three.min.js',r=>r.fulfill({path:__dirname+'/cdn/three.min.js',contentType:'application/javascript'}));
await p.route('**/OrbitControls.js',r=>r.fulfill({path:__dirname+'/cdn/OrbitControls.js',contentType:'application/javascript'}));
await p.goto('file://'+__dirname+'/test3d.html');
await p.addStyleTag({content:'.v3d-stage{height:760px!important;width:1150px!important;min-height:0!important}.v3d-main{grid-template-columns:1150px 300px!important}'});
await p.waitForTimeout(1800);
await p.evaluate(v=>window.__v3dShot(v),v);await p.waitForTimeout(100);
const d=await p.evaluate(v=>window.__v3dShot(v),v);fs.writeFileSync(out,Buffer.from(d.split(',')[1],'base64'));
console.log('wrote',out);await b.close();})();
