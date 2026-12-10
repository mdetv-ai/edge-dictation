const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage();
await p.goto('file:///home/user/edge-dictation/oven-floor/plan-set.html');
await p.pdf({path:'/home/user/edge-dictation/oven-floor/oven-floor-plans.pdf',preferCSSPageSize:true,printBackground:true});
await b.close();})();
