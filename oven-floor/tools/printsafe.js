// Make a page easy for home and Wi-Fi printers just before Chromium prints it. Every PDF here goes through this.
//  - Text with a white edge (labels on the pictures, words on the drawings) becomes plain text over copies of itself
//    in the edge colour, nudged round a circle. Chromium stores stroked text as Type 3 fonts (every letter its own
//    drawing, again for every size), and many printers are slow with them or stop.
//  - See-through fills and lines are made solid. What showed through a fill is drawn again inside it, clipped to it,
//    in the colour it showed: the page looks the same, with no transparency for the printer or its driver to flatten.
//  - prune: drawings cut from a bigger sheet (clipped to their viewBox) keep only what lies in their window.
// usage: const {printSafe, type3Fonts} = require('./printsafe');
//        const rep = await printSafe(page, {prune: 'svg.pl.dg'});  // before page.pdf(); rep.left lists what is left
//        type3Fonts('out.pdf')                                      // after: Type 3 fonts in the file (want 0)
const fs = require('fs');

function inPage({prune, copies}) {
  const NS = 'http://www.w3.org/2000/svg';
  const out = {pruned: 0, halo: 0, copies: 0, solid: 0, under: 0, left: []};
  const rgb = c => { const m = /rgba?\(([^)]+)\)/.exec(c || ''); if (!m) return null; const v = m[1].split(',').map(Number); return {r: v[0], g: v[1], b: v[2], a: v.length > 3 ? v[3] : 1}; };
  const onWhite = (c, a) => { const k = rgb(c); if (!k) return null; const A = a * k.a; const f = x => Math.round(x * A + 255 * (1 - A)); return `rgb(${f(k.r)}, ${f(k.g)}, ${f(k.b)})`; };
  const mix = (c1, c2, a) => { const p = rgb(c1), q = rgb(c2); if (!p || !q) return c1; const f = (x, y) => Math.round(a * x + (1 - a) * y); return `rgb(${f(p.r, q.r)}, ${f(p.g, q.g)}, ${f(p.b, q.b)})`; };
  const mat = m => `matrix(${m.a} ${m.b} ${m.c} ${m.d} ${m.e} ${m.f})`;
  const SHAPES = 'path,line,rect,circle,ellipse,polyline,polygon,text,use,image';
  const hidden = el => el.closest('clipPath,defs,mask,pattern,marker,symbol');
  const corners = (el, m) => { const bb = el.getBBox(); const xs = [], ys = [];
    for (const [x, y] of [[bb.x, bb.y], [bb.x + bb.width, bb.y], [bb.x, bb.y + bb.height], [bb.x + bb.width, bb.y + bb.height]]) { xs.push(m.a * x + m.c * y + m.e); ys.push(m.b * x + m.d * y + m.f); }
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; };
  const sbox = el => corners(el, el.getScreenCTM());

  // 1. drawings cut from a sheet: drop what lies wholly outside the window
  if (prune) document.querySelectorAll(prune).forEach(svg => {
    const vb = svg.viewBox.baseVal; if (!vb || !vb.width) return;
    const inv = svg.getScreenCTM().inverse(); const pad = Math.max(vb.width, vb.height) * .01;
    svg.querySelectorAll(SHAPES).forEach(el => {
      if (hidden(el)) return; let b; const m = inv.multiply(el.getScreenCTM());
      try { b = corners(el, m); } catch (e) { return; }
      const e = pad + (parseFloat(getComputedStyle(el).strokeWidth) || 0) * Math.hypot(m.a, m.b);
      if (b[2] + e < vb.x || b[0] - e > vb.x + vb.width || b[3] + e < vb.y || b[1] - e > vb.y + vb.height) { el.remove(); out.pruned++; }
    });
    let gone = true; while (gone) { gone = false; svg.querySelectorAll('g').forEach(g => { if (!g.children.length && !hidden(g)) { g.remove(); gone = true; } }); }
  });

  // 2. see-through fills: solid, and what showed through drawn again inside them, clipped, in the colour it showed
  const KEEP = ['fill', 'stroke', 'strokeWidth', 'strokeDasharray', 'strokeDashoffset', 'strokeLinecap', 'strokeLinejoin', 'fontFamily', 'fontSize',
    'fontWeight', 'fontStyle', 'textAnchor', 'dominantBaseline', 'paintOrder', 'vectorEffect', 'fillRule', 'letterSpacing'];
  let nclip = 0;
  document.querySelectorAll('svg').forEach(svg => {
    if (svg.parentElement && svg.parentElement.closest('svg')) return;
    const boxes = new Map(); const bx = el => { if (!boxes.has(el)) boxes.set(el, sbox(el)); return boxes.get(el); };
    // what is painted, in order: shapes, and each group of things seen through an earlier see-through fill as one
    const painted = () => { const items = []; const walk = n => { for (const c of n.children) {
      if (c.matches('clipPath,defs,mask,pattern,marker,symbol')) continue;
      if (c.hasAttribute('data-ps') || c.matches(SHAPES)) items.push(c); else walk(c); } }; walk(svg); return items; };
    const todo = [...svg.querySelectorAll(SHAPES)].filter(el => { if (hidden(el)) return false; const c = getComputedStyle(el);
      return parseFloat(c.fillOpacity) < 1 && c.fill !== 'none' && c.display !== 'none'; });
    todo.forEach(S => {
      const cs = getComputedStyle(S); const a = parseFloat(cs.fillOpacity);
      const f = cs.fill, sb = bx(S), par = S.parentNode, pm = par.getScreenCTM().inverse();
      const hit = b => b[0] < sb[2] && b[2] > sb[0] && b[1] < sb[3] && b[3] > sb[1];
      let under = [];
      if (a < .9) { const items = painted(); under = items.slice(0, items.indexOf(S)).filter(E => {
        if (E.hasAttribute('data-ps')) return hit(bx(E));
        const c = getComputedStyle(E);
        if (c.display === 'none' || c.visibility === 'hidden' || (c.fill === 'none' && c.stroke === 'none')) return false;
        return hit(bx(E)); }); }
      const outline = cs.stroke !== 'none' && parseFloat(cs.strokeWidth) > 0 ? S.cloneNode(false) : null;
      S.style.fill = onWhite(f, a); S.style.fillOpacity = '1'; S.style.stroke = 'none';
      let at = S;
      if (under.length) {
        const id = 'psclip' + (++nclip); const cp = document.createElementNS(NS, 'clipPath'); cp.id = id;
        const g0 = S.cloneNode(false); ['id', 'class', 'style'].forEach(k => g0.removeAttribute(k)); cp.appendChild(g0);
        const w = document.createElementNS(NS, 'g'); w.setAttribute('clip-path', `url(#${id})`);
        under.forEach(E => {
          let k;
          if (E.hasAttribute('data-ps')) {             // seen through an earlier see-through fill: now through this one too
            k = E.cloneNode(true); k.removeAttribute('data-ps'); out.stacked = (out.stacked || 0) + 1;
            k.querySelectorAll('*').forEach(d => { if (d.closest('clipPath')) return;
              if (d.style.fill && d.style.fill !== 'none') d.style.fill = mix(f, d.style.fill, a);
              if (d.style.stroke && d.style.stroke !== 'none') d.style.stroke = mix(f, d.style.stroke, a); });
            k.setAttribute('transform', mat(pm.multiply(E.parentNode.getScreenCTM())));
          } else {
            const c = getComputedStyle(E); k = E.cloneNode(true); k.removeAttribute('id');
            KEEP.forEach(p => { k.style[p] = c[p]; }); k.style.fillOpacity = '1'; k.style.strokeOpacity = '1'; k.style.opacity = '1';
            if (c.fill !== 'none') k.style.fill = mix(f, onWhite(c.fill, parseFloat(c.fillOpacity)) || c.fill, a);
            if (c.stroke !== 'none') k.style.stroke = mix(f, onWhite(c.stroke, parseFloat(c.strokeOpacity) * parseFloat(c.opacity)) || c.stroke, a);
            k.setAttribute('transform', mat(pm.multiply(E.getScreenCTM())));
          }
          w.appendChild(k); });
        w.setAttribute('data-ps', '1'); boxes.set(w, sb);   // it only shows inside S
        par.insertBefore(cp, S.nextSibling); par.insertBefore(w, cp.nextSibling); at = w; out.under += under.length;
      }
      if (outline) { outline.removeAttribute('id'); outline.style.fill = 'none'; outline.style.fillOpacity = '1'; par.insertBefore(outline, at.nextSibling); }
      out.solid++;
    });
  });

  // 3. see-through lines: solid, in the colour they show on white paper
  document.querySelectorAll('svg *').forEach(el => {
    if (hidden(el) || !el.matches(SHAPES + ',g')) return;
    const op = parseFloat(getComputedStyle(el).opacity); if (!(op < 1)) return;
    const kids = el.tagName === 'g' ? [...el.querySelectorAll(SHAPES)] : [el];
    if (!kids.every(k => { const c = getComputedStyle(k); return c.fill === 'none' || parseFloat(c.fillOpacity) === 0; })) {
      out.left.push('opacity on a filled ' + el.tagName + ' ' + (el.getAttribute('class') || '')); return; }
    kids.forEach(k => { const c = getComputedStyle(k); if (c.stroke !== 'none') k.style.stroke = onWhite(c.stroke, op * parseFloat(c.strokeOpacity)); k.style.strokeOpacity = '1'; });
    el.style.opacity = '1'; out.solid++;
  });
  document.querySelectorAll('svg *').forEach(el => {
    if (hidden(el) || !el.matches(SHAPES)) return;
    const c = getComputedStyle(el); const so = parseFloat(c.strokeOpacity);
    if (so < 1 && c.stroke !== 'none') { el.style.stroke = onWhite(c.stroke, so); el.style.strokeOpacity = '1'; out.solid++; }
  });

  // 4. text with a white edge: plain text over copies of itself in the edge colour, round two circles
  const ring = [];
  for (let k = 0; k < copies; k++) { const a = 2 * Math.PI * k / copies; ring.push([Math.cos(a), Math.sin(a)]); }
  for (let k = 0; k < copies / 2; k++) { const a = 2 * Math.PI * (k + .5) / (copies / 2); ring.push([.55 * Math.cos(a), .55 * Math.sin(a)]); }
  document.querySelectorAll('svg text').forEach(t => {
    if (hidden(t)) return; const cs = getComputedStyle(t); const sw = parseFloat(cs.strokeWidth) || 0;
    if (cs.stroke === 'none' || sw <= 0) return;
    if (!/^stroke/.test(cs.paintOrder)) { out.left.push('stroked text drawn over its fill: ' + t.textContent.slice(0, 30)); return; }
    const r = sw / 2, col = cs.stroke, tr = t.getAttribute('transform') || '';
    const g = document.createElementNS(NS, 'g');
    for (const [cx, cy] of ring) {
      const c = t.cloneNode(true); c.removeAttribute('id');
      c.setAttribute('transform', (tr + ` translate(${(cx * r).toFixed(3)} ${(cy * r).toFixed(3)})`).trim());
      for (const e of [c, ...c.querySelectorAll('*')]) { e.style.stroke = 'none'; e.style.fill = col; }
      g.appendChild(c); out.copies++;
    }
    t.parentNode.insertBefore(g, t);
    for (const e of [t, ...t.querySelectorAll('*')]) e.style.stroke = 'none';
    out.halo++;
  });

  // 5. anything left that a printer would trip on
  const cls = el => (el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className) || '';
  document.querySelectorAll('body *').forEach(el => {
    if (hidden(el)) return; const c = getComputedStyle(el);
    if (el.tagName === 'text' && c.stroke !== 'none' && parseFloat(c.strokeWidth) > 0) out.left.push('stroked text: ' + el.textContent.slice(0, 30));
    if (parseFloat(c.opacity) < 1) out.left.push('see-through ' + el.tagName + ' ' + cls(el));
    if (el instanceof SVGElement && c.fill !== 'none' && parseFloat(c.fillOpacity) < 1) out.left.push('see-through fill ' + el.tagName + ' ' + cls(el));
    for (const k of ['color', 'backgroundColor', 'borderTopColor', 'fill', 'stroke']) {
      const m = /rgba\([^)]*,\s*([\d.]+)\)/.exec(c[k] || ''); if (m && +m[1] > 0 && +m[1] < 1) { out.left.push('see-through colour (' + k + ') on ' + el.tagName + ' ' + cls(el)); break; } }
    if (c.boxShadow !== 'none' || c.textShadow !== 'none' || c.filter !== 'none' || c.mixBlendMode !== 'normal') out.left.push('shadow, filter or blend on ' + el.tagName + ' ' + cls(el));
    if (parseFloat(c.webkitTextStrokeWidth) > 0) out.left.push('stroked text ' + el.tagName + ' ' + cls(el));
  });
  out.left = [...new Set(out.left)].slice(0, 40);
  return out;
}

async function printSafe(page, {prune = null, copies = 16} = {}) {
  await page.evaluate(() => document.fonts.ready);
  return page.evaluate(inPage, {prune, copies});
}

// Type 3 fonts in a PDF Chromium wrote (its font dictionaries are plain text in the file)
function type3Fonts(file) {
  const s = fs.readFileSync(file).toString('latin1');
  return (s.match(/\/Subtype\s*\/Type3\b/g) || []).length;
}

module.exports = {printSafe, type3Fonts};
