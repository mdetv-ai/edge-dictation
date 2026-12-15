// Print the guide HTML to PDF, made easy for printers first (../printsafe.js), and check every page: nothing spills
// past its page box. With --parts DIR it also prints the guide in parts, whole phases of about 15 pages each, for
// printers that choke on one long job.
// usage: node gpdf.js guide.html out.pdf [--parts DIR]  -> prints a JSON report; exit 1 on overflow or anything left
const {chromium} = require('playwright'); const path = require('path'); const fs = require('fs');
const {printSafe, type3Fonts} = require('../printsafe');
const args = process.argv.slice(2); const k = args.indexOf('--parts');
const partsDir = k < 0 ? null : args.splice(k, 2)[1];
const [src, dst] = args;

// the parts: whole sections, never split (page ids from make_guide.py)
const PARTS = [
  ['1-start-and-phase-0', /^(cover|overview|names|layers|section|before|open-stage0|step-0\.)/],
  ['2-make-the-parts', /^(open-make|step-M)/],
  ['3-phases-1-to-3', /^(open-stage[123]|step-[123]\.)/],
  ['4-phases-4-and-5', /^(open-stage[45]|step-[45]\.)/],
  ['5-phases-6-and-7', /^(open-stage[67]|step-[67]\.)/],
  ['6-phases-8-9-and-sign-off', /^(open-stage[89]|step-[89]\.|signoff)/],
];

(async () => {
  const b = await chromium.launch(); const p = await b.newPage({viewport: {width: 1200, height: 900}});
  const errs = []; p.on('pageerror', e => errs.push(String(e)));
  await p.goto('file://' + path.resolve(src)); await p.waitForTimeout(400);
  const rep = await printSafe(p, {prune: 'svg.pl.dg'});
  const chk = await p.evaluate(() => {
    const over = []; document.querySelectorAll('.pg').forEach((pg, i) => {
      const box = pg.getBoundingClientRect(); const bad = [];
      pg.querySelectorAll('.fit').forEach(el => { if (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1) bad.push((el.dataset.n || el.className) + ' ' + el.scrollHeight + '>' + el.clientHeight); });
      pg.querySelectorAll('*').forEach(el => { if (el.closest('.frame')) return; const r = el.getBoundingClientRect();
        if (r.width && (r.bottom > box.bottom + 0.5 || r.right > box.right + 0.5)) bad.push('spill:' + ((el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className) || el.tagName) + ' ' + Math.round(r.bottom - box.bottom)); });
      if (bad.length) over.push({page: i + 1, id: pg.id, bad: bad.slice(0, 6)}); });
    return {over, ids: [...document.querySelectorAll('.pg')].map(pg => pg.id)}; });
  const ids = chk.ids; rep.pages = ids.length; rep.over = chk.over;
  const pdf = async (file, ranges) => { const tmp = file + '.tmp';
    await p.pdf({path: tmp, preferCSSPageSize: true, printBackground: true, ...(ranges ? {pageRanges: ranges} : {})}); fs.renameSync(tmp, file);
    const t3 = type3Fonts(file); if (t3) rep.left.push(`${t3} Type 3 font(s) in ${path.basename(file)}`); };
  await pdf(path.resolve(dst));
  if (partsDir) {
    fs.mkdirSync(partsDir, {recursive: true}); rep.parts = [];
    for (const f of fs.readdirSync(partsDir)) if (/^oven-floor-build-guide-part-.*\.pdf$/.test(f)) fs.unlinkSync(path.join(partsDir, f));
    const used = new Set();
    for (const [name, re] of PARTS) {
      const nums = ids.map((id, i) => re.test(id) ? i + 1 : 0).filter(Boolean);
      if (!nums.length) { rep.left.push('part ' + name + ' has no pages'); continue; }
      const a = nums[0], z = nums[nums.length - 1];
      if (z - a + 1 !== nums.length) rep.left.push('part ' + name + ' is not one run of pages');
      nums.forEach(n => used.add(n));
      const f = path.join(path.resolve(partsDir), `oven-floor-build-guide-part-${name}-pages-${a}-to-${z}.pdf`);
      await pdf(f, `${a}-${z}`); rep.parts.push({file: path.basename(f), pages: `${a}-${z}`, kb: Math.round(fs.statSync(f).size / 1024)});
    }
    if (used.size !== ids.length) rep.left.push(`the parts hold ${used.size} of ${ids.length} pages`);
  }
  rep.errors = errs; rep.kb = Math.round(fs.statSync(dst).size / 1024);
  console.log(JSON.stringify(rep)); await b.close();
  process.exit(rep.over.length || errs.length || rep.left.length ? 1 : 0);
})();
