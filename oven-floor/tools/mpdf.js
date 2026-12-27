const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage();
await p.goto('file:///home/user/edge-dictation/oven-floor/manual.html');
await p.pdf({path:'/home/user/edge-dictation/oven-floor/oven-floor-construction-manual.pdf',preferCSSPageSize:true,printBackground:true});
await b.close();})();
