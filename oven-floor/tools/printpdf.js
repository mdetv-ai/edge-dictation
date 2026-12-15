// Print an HTML page to PDF the way every PDF here is printed: made easy for printers first (see printsafe.js).
// usage: node tools/printpdf.js page.html out.pdf   -> a JSON report; exit 1 if anything a printer would trip on is left
// (plan-set.html -> oven-floor-plans.pdf, manual.html -> oven-floor-construction-manual.pdf)
const {chromium} = require('playwright'); const path = require('path'); const fs = require('fs');
const {printSafe, type3Fonts} = require('./printsafe');
(async () => {
  const [src, dst] = process.argv.slice(2);
  if (!src || !dst) { console.error('usage: node printpdf.js page.html out.pdf'); process.exit(2); }
  const b = await chromium.launch(); const p = await b.newPage(); const errs = [];
  p.on('pageerror', e => errs.push(String(e)));
  await p.goto('file://' + path.resolve(src));
  const rep = await printSafe(p);
  const out = path.resolve(dst), tmp = out + '.tmp';
  await p.pdf({path: tmp, preferCSSPageSize: true, printBackground: true}); fs.renameSync(tmp, out);
  rep.type3 = type3Fonts(out); rep.errors = errs; rep.kb = Math.round(fs.statSync(out).size / 1024);
  console.log(JSON.stringify(rep)); await b.close();
  process.exit(rep.left.length || rep.type3 || errs.length ? 1 : 0);
})();
