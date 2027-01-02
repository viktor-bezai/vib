// Layout audit: run it in the page (verify.md "Measure"). It measures what eyes miss on a screenshot
// and returns a report. Run it at every width you check.
// Shared word for word by EnvolPrep, VIB and Egypt (EnvolPrep's scripts/sync-shared.sh). A project's own
// limits are in audit.project.js, which scripts/dev/design-tools.sh puts in front of this file.
(() => {
  // Pixels. null switches a check off.
  const limits = { smallText: 13, fieldHeight: 44, betweenSections: 96, innerGap: 32, sectionPadding: null, sectionRowGap: null, ...window.designAuditLimits };
  const root = document.querySelector('main') || document.body;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const report = { width: vw, misaligned: [], ragged: [], emptyInside: [], headings: [], smallText: [], smallTargets: [], lowContrast: [], textOnPicture: 0, overflow: [], sections: [], loose: [], offCentre: [], holes: [], screens: [] };
  const rect = (el) => el.getBoundingClientRect();
  const seen = (el) => { if (!(el instanceof HTMLElement)) return false; const r = rect(el); const s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.opacity !== '0'; };
  // SVG elements have no innerText.
  const text = (el) => el.innerText ?? el.textContent ?? '';
  const label = (el) => (el.getAttribute('aria-label') || text(el) || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 50);
  // A CSS modules class is File-module__hash__name: only the name says what the element is.
  const isCard = (el) => [...el.classList].some((c) => /card$/i.test(c.split('__').pop()));
  const boxes = [...root.querySelectorAll('*')].filter((el) => el.matches('section, article, .MuiPaper-root') || isCard(el));
  const FIELD = 'input:not([type="checkbox"]):not([type="radio"]):not([type="hidden"]), select';
  // MUI draws the field's frame on a parent, so measure that parent.
  // An input in the nav (VIB's terminal prompt) looks like text, not a form field.
  const fields = [...root.querySelectorAll(FIELD)].filter((f) => !f.closest('nav')).map((f) => f.closest('.MuiInputBase-root') || f);
  const spread = (nums) => Math.round(Math.max(...nums) - Math.min(...nums));

  // 1. Repeated rows: 3+ siblings of the same kind should place their actions and numbers on one x.
  const ACTION = 'button, [role="button"], .MuiButton-root, a[class*="module__"][class*="button" i], a[class*="module__"][class*="cta" i]';
  const NUMBER = /^[$€£]?\s?\d[\d,.]*\s?(%|\+)?$/;
  for (const parent of root.querySelectorAll('*')) {
    const kids = [...parent.children].filter(seen);
    if (kids.length < 2) continue;
    const kinds = new Map();
    for (const kid of kids) {
      const key = `${kid.tagName}.${kid.className}`;
      kinds.set(key, [...(kinds.get(key) || []), kid]);
    }
    for (const rows of kinds.values()) {
      if (rows.length < 2 || rows[0].children.length < 2) continue;
      const stacked = rows.every((r, i) => i === 0 || rect(r).top >= rect(rows[i - 1]).bottom - 1);
      if (!stacked) continue;
      const actions = rows.map((r) => [...r.querySelectorAll(ACTION)].find(seen)).filter(Boolean);
      if (actions.length === rows.length) {
        const left = spread(actions.map((a) => rect(a).left));
        const right = spread(actions.map((a) => rect(a).right));
        if (left > 2 || right > 2) report.misaligned.push({ what: 'actions', rows: rows.length, example: label(actions[0]), leftSpread: left, rightSpread: right });
      }
      // A number is an element whose own text (its text nodes joined) is a number, e.g. a price with
      // a smaller unit beside it, never a number inside a sentence.
      const ownText = (el) => [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join('').trim();
      const isNumber = (el) => seen(el) && NUMBER.test(ownText(el));
      const numbers = rows.map((r) => [...r.querySelectorAll('*')].find(isNumber)).filter(Boolean);
      if (numbers.length === rows.length) {
        const right = spread(numbers.map((n) => rect(n).right));
        const left = spread(numbers.map((n) => rect(n).left));
        if (Math.min(left, right) > 2) report.misaligned.push({ what: 'numbers', rows: rows.length, example: text(numbers[0]).trim(), leftSpread: left, rightSpread: right });
      }
    }
  }

  // 2. Side-by-side columns should end on one line. A column is every sibling sharing a left edge;
  // a wrapper with one child is measured by that child.
  const content = (el) => (el.children.length === 1 && seen(el.children[0]) ? content(el.children[0]) : el);
  for (const parent of root.querySelectorAll('*')) {
    // A wrapping row (tags, a list of checks) is not a set of columns.
    const ps = getComputedStyle(parent);
    if (ps.display.includes('flex') && ps.flexWrap === 'wrap') continue;
    const kids = [...parent.children].filter(seen).map(content);
    if (kids.length < 2) continue;
    const top = rect(kids[0]).top;
    const row = kids.filter((k) => Math.abs(rect(k).top - top) < 4 && rect(k).width < vw * 0.8);
    if (row.length < 2) continue;
    const columnBottom = (k) => Math.max(...kids.filter((s) => Math.abs(rect(s).left - rect(k).left) < 4).map((s) => rect(s).bottom));
    const diff = spread(row.map(columnBottom));
    if (diff > 16) report.ragged.push({ columns: row.map(label).map((t) => t.slice(0, 25)), bottomDiff: diff });
  }

  // 3. A card whose content stops well short of its bottom has a hole inside it.
  for (const card of boxes) {
    if (!seen(card) || card.children.length === 0) continue;
    const pad = parseFloat(getComputedStyle(card).paddingBottom) || 0;
    const last = Math.max(...[...card.children].filter(seen).map((c) => rect(c).bottom), rect(card).top);
    const gap = Math.round(rect(card).bottom - pad - last);
    if (gap > 40) report.emptyInside.push({ card: label(card).slice(0, 40), emptyPx: gap });
  }

  // 4. Headings: three lines or more, or one word alone on the last line.
  for (const h of root.querySelectorAll('h1, h2, h3')) {
    if (!seen(h)) continue;
    const lh = parseFloat(getComputedStyle(h).lineHeight) || parseFloat(getComputedStyle(h).fontSize) * 1.2;
    const lines = Math.round(rect(h).height / lh);
    const words = text(h).trim().split(/\s+/);
    let orphan = false;
    const node = [...h.childNodes].filter((n) => n.nodeType === 3).pop();
    if (node && words.length > 2) {
      const s = node.textContent;
      const lastSpace = s.trimEnd().lastIndexOf(' ');
      const prevSpace = s.trimEnd().lastIndexOf(' ', lastSpace - 1);
      if (lastSpace > 0 && prevSpace >= 0) {
        const range = document.createRange();
        range.setStart(node, lastSpace + 1); range.setEnd(node, s.trimEnd().length);
        const lastTop = range.getBoundingClientRect().top;
        range.setStart(node, prevSpace + 1); range.setEnd(node, lastSpace);
        orphan = lines > 1 && Math.abs(range.getBoundingClientRect().top - lastTop) > 2;
      }
    }
    if (lines >= 3 || orphan) report.headings.push({ heading: label(h), lines, orphan });
  }

  // 5. Small text and small tap targets.
  for (const el of root.querySelectorAll('*')) {
    if (!seen(el) || ![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    const size = parseFloat(getComputedStyle(el).fontSize);
    if (size < limits.smallText) report.smallText.push({ text: label(el).slice(0, 30), px: size });
  }
  // A link inside a sentence is exempt; a link alone in a list item (the nav) is not.
  const inSentence = (el) => [...el.parentElement.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
  for (const el of root.querySelectorAll('button, a, input, select, [role="button"], [role="radio"], [role="tab"]')) {
    if (!seen(el) || inSentence(el)) continue;
    const r = rect(el);
    const after = getComputedStyle(el, '::after');
    const grown = after.content !== 'none' && parseFloat(after.height) >= 44;
    if (r.height < 44 && !grown) report.smallTargets.push({ target: label(el).slice(0, 30), h: Math.round(r.height) });
  }

  // 6. Text contrast against the nearest background. On a gradient every colour stop counts and the
  // worst one is reported. Gradient text is skipped, and text over a picture is only counted
  // (`textOnPicture`): judge both by eye.
  const pen = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  // color-mix() computes to color(srgb 0.98 ...), whose numbers are not 0-255, so the canvas reads it.
  // A colour it cannot read stays transparent, never the colour before it.
  const rgb = (c) => {
    if (c.startsWith('rgb')) return c.match(/[\d.]+/g).map(Number);
    pen.clearRect(0, 0, 1, 1);
    pen.fillStyle = 'transparent';
    pen.fillStyle = c;
    pen.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = pen.getImageData(0, 0, 1, 1).data;
    return [r, g, b, a / 255];
  };
  const COLOUR = /(?:rgba?|color|oklab|oklch|lab|lch)\([^)]*\)/g;
  const opaque = (c) => (c[3] ?? 1) === 1;
  const lum = ([r, g, b]) => [r, g, b].map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);
  const contrast = (fg, bg) => { const [hi, lo] = [lum(fg), lum(bg)].sort((a, b) => b - a); return (hi + 0.05) / (lo + 0.05); };
  const over = ([r, g, b, a = 1], base) => [r, g, b].map((v, i) => v * a + base[i] * (1 - a));
  const pictures = [...root.querySelectorAll('img, canvas, video')].filter(seen).map((el) => ({ el, r: rect(el) }));
  // The colours that can lie behind an element, or null when a picture is there.
  const backdrop = (el) => {
    const { left, right, top, bottom } = rect(el);
    const x = (left + right) / 2;
    const y = (top + bottom) / 2;
    const under = pictures.filter(({ r }) => x > r.left && x < r.right && y > r.top && y < r.bottom);
    // See-through layers are kept on the way up, then laid over the first solid colours found.
    const layers = [];
    let solid = [[255, 255, 255]];
    for (let n = el; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      // A title often lies over an <img> that is its neighbour, not its parent. A solid card between
      // the two ends the walk before it gets here.
      if (s.backgroundImage.includes('url(') || under.some((p) => n.contains(p.el))) return null;
      const stops = (s.backgroundImage.match(COLOUR) || []).map(rgb);
      const veils = stops.filter((c) => !opaque(c));
      if (veils.length) layers.push({ colours: veils, everywhere: false });
      if (stops.some(opaque)) { solid = stops.filter(opaque); break; }
      const fill = rgb(s.backgroundColor);
      if (opaque(fill)) { solid = [fill]; break; }
      if (fill[3] > 0) layers.push({ colours: [fill], everywhere: true });
    }
    // A gradient's veil covers only part of the box, so the colour without it counts too.
    return layers.reverse().reduce((bases, { colours, everywhere }) => [...(everywhere ? [] : bases), ...bases.flatMap((base) => colours.map((c) => over(c, base)))], solid);
  };
  for (const el of root.querySelectorAll('p, span, li, a, button, label, h1, h2, h3, h4, h5, h6, td, th, pre')) {
    if (!seen(el) || !text(el).trim() || el.children.length > 2) continue;
    const s = getComputedStyle(el);
    if (s.webkitBackgroundClip === 'text' || s.backgroundClip === 'text') continue;
    const stops = backdrop(el);
    if (!stops) { report.textOnPicture += 1; continue; }
    const ratio = Math.min(...stops.map((bg) => contrast(over(rgb(s.color), bg), bg)));
    const large = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.66 && Number(s.fontWeight) >= 700);
    if (ratio < (large ? 3 : 4.5)) report.lowContrast.push({ text: label(el).slice(0, 30), ratio: ratio.toFixed(2) });
  }

  // 7. Sideways scroll. overflow-x: hidden cuts content off instead of scrolling, so ask
  // each scroller for its real width, not only the document.
  const scrollWidth = Math.max(...[document.documentElement, document.body, root].map((el) => el.scrollWidth));
  if (scrollWidth > vw) report.overflow.push({ scrollWidth });

  // How much of a screen each section takes, for reading only: its height follows its content.
  const navBar = document.querySelector('header');
  const view = vh - (navBar ? rect(navBar).height : 0);
  const sections = [...root.querySelectorAll('section')].filter((s) => seen(s) && !s.parentElement.closest('section'));
  // A page without <section> tags is read by the top-level blocks of <main>.
  const blocks = [...(root.children.length === 1 ? root.children[0] : root).children].filter(seen);
  for (const section of sections.length ? sections : blocks) {
    const heading = section.querySelector('h1, h2');
    report.sections.push({ section: heading ? label(heading) : label(section).slice(0, 30), screens: +(rect(section).height / view).toFixed(2) });
  }

  // 8. Loose space, by the project's limits: between the content of two sections, a gap or padding
  // inside one, or a tall field.
  const tooLoose = (px, limit) => limit !== null && px > limit;
  const edge = (section, side) => { const all = [...section.children].filter(seen).map((c) => rect(c)[side]); return side === 'top' ? Math.min(...all) : Math.max(...all); };
  sections.forEach((section, i) => {
    const next = sections[i + 1];
    if (!next || next.parentElement !== section.parentElement) return;
    const px = Math.round(edge(next, 'top') - edge(section, 'bottom'));
    if (tooLoose(px, limits.betweenSections)) report.loose.push({ what: 'between sections', after: label(section).slice(0, 25), px });
  });
  for (const grid of root.querySelectorAll('section *')) {
    const s = getComputedStyle(grid);
    if (!/grid|flex/.test(s.display) || grid.children.length < 2 || !seen(grid)) continue;
    const px = Math.max(parseFloat(s.rowGap) || 0, parseFloat(s.columnGap) || 0);
    if (tooLoose(px, limits.innerGap)) report.loose.push({ what: 'gap', in: label(grid).slice(0, 25), px });
  }
  for (const section of root.querySelectorAll('section')) {
    if (!seen(section)) continue;
    const s = getComputedStyle(section);
    const padding = Math.max(parseFloat(s.paddingTop) || 0, parseFloat(s.paddingLeft) || 0);
    const rowGap = parseFloat(s.rowGap) || 0;
    if (tooLoose(padding, limits.sectionPadding)) report.loose.push({ what: 'padding', section: label(section).slice(0, 25), px: padding });
    if (tooLoose(rowGap, limits.sectionRowGap)) report.loose.push({ what: 'row gap', section: label(section).slice(0, 25), px: rowGap });
  }
  for (const field of fields) if (seen(field) && tooLoose(rect(field).height, limits.fieldHeight)) report.loose.push({ what: 'field', field: label(field).slice(0, 25), px: Math.round(rect(field).height) });

  // 9. A field and the button beside it share one centre line.
  for (const input of fields) {
    if (!seen(input)) continue;
    const ir = rect(input);
    const beside = (b) => {
      const br = rect(b);
      // Beside it: on the same lines, and close (a button in the next column is not its button).
      const gap = Math.max(br.left - ir.right, ir.left - br.right);
      return seen(b) && !input.contains(b) && br.top < ir.bottom && br.bottom > ir.top && gap >= -1 && gap <= 48;
    };
    // A field's own row is at most three levels up; higher, a button belongs to another part.
    for (let row = input.parentElement, i = 0; row && i < 3; row = row.parentElement, i++) {
      const button = [...row.querySelectorAll(ACTION)].find(beside);
      if (!button) continue;
      const br = rect(button);
      const off = Math.abs((br.top + br.bottom) / 2 - (ir.top + ir.bottom) / 2);
      if (off > 2) report.offCentre.push({ field: label(input).slice(0, 25), button: label(button).slice(0, 25), px: Math.round(off) });
      break;
    }
  }

  // 10. Holes (Viktor, 2026-12-07: "a lot of empty spaces"). Paint every piece of ink (text lines,
  // pictures, controls) into an 8px grid over the content column, then find the largest empty
  // rectangle in each box and each screen. White space between lines is many thin strips; a hole
  // is one big block (a heading with nothing beside it, a short column next to a tall one).
  const CELL = 8;
  const sy = window.scrollY;
  const fixed = [...document.querySelectorAll('*')].filter((el) => ['fixed', 'sticky'].includes(getComputedStyle(el).position));
  const shown = (el) => { const r = rect(el); const s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.opacity !== '0' && !el.closest('[inert], [aria-hidden="true"]') && !fixed.some((f) => f.contains(el)); };
  const ink = [];
  const words = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (!n.textContent.trim() || !shown(n.parentElement)) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    const lines = [...range.getClientRects()].filter((r) => r.width > 0);
    ink.push(...lines);
    if (lines.length) words.push({ y: lines[0].top + sy, n: n.textContent.trim().split(/\s+/).length });
  }
  // A graphic is 48px or more on both sides (huashu-design's bar); smaller icons sit in text.
  const graphics = [...root.querySelectorAll('img, svg, canvas, video')].filter((g) => !g.parentElement.closest('svg') && shown(g) && rect(g).width >= 48 && rect(g).height >= 48).map(rect);
  ink.push(...graphics);
  for (const c of root.querySelectorAll('button, input, select, textarea, [role="progressbar"], .MuiChip-root')) if (shown(c)) ink.push(rect(c));
  if (ink.length) {
    const left = Math.max(0, Math.min(...ink.map((r) => r.left)));
    const right = Math.min(vw, Math.max(...ink.map((r) => r.right)));
    const top0 = rect(root).top + sy;
    const cols = Math.ceil((right - left) / CELL);
    const rows = Math.ceil(rect(root).height / CELL);
    const grid = new Uint8Array(cols * rows);
    const span = (a, b, base, max) => [Math.max(0, Math.floor((a - base) / CELL)), Math.min(max - 1, Math.floor((b - base) / CELL))];
    // 6px of padding joins the lines of a paragraph into one block, as the eye reads it.
    for (const r of ink) {
      const [c0, c1] = span(r.left - 6, r.right + 6, left, cols);
      const [r0, r1] = span(r.top + sy - 6, r.bottom + sy + 6, top0, rows);
      for (let y = r0; y <= r1; y++) grid.fill(1, y * cols + c0, y * cols + c1 + 1);
    }
    // The largest empty rectangle in a region (largest rectangle in a histogram, row by row).
    const largestHole = (x0, x1, y0, y1) => {
      const [c0, c1] = span(x0, x1, left, cols);
      const [r0, r1] = span(y0, y1, top0, rows);
      const w = c1 - c0 + 1;
      const h = new Array(Math.max(0, w)).fill(0);
      let best = { area: 0 };
      for (let y = r0; y <= r1; y++) {
        for (let x = 0; x < w; x++) h[x] = grid[y * cols + c0 + x] ? 0 : h[x] + 1;
        const stack = [];
        for (let x = 0; x <= w; x++) {
          const cur = x < w ? h[x] : 0;
          let start = x;
          while (stack.length && stack[stack.length - 1][1] >= cur) {
            const [s, ht] = stack.pop();
            if (ht * (x - s) > best.area) best = { area: ht * (x - s), w: (x - s) * CELL, h: ht * CELL, x: Math.round(left + (c0 + s) * CELL), y: Math.round(top0 + (y - ht + 1) * CELL) };
            start = s;
          }
          stack.push([start, cur]);
        }
      }
      return best;
    };
    // Big enough to read as a hole: 160px on both sides (35% of the width on a phone).
    const minSide = Math.min(160, vw * 0.35);
    const isHole = (b) => b.area && b.w >= minSide && b.h >= 160;
    for (const box of boxes) {
      if (!shown(box) || rect(box).height < 160) continue;
      const r = rect(box);
      const b = largestHole(r.left, r.right, r.top + sy, r.bottom + sy);
      const share = (b.w * b.h) / (r.width * r.height);
      if (isHole(b)) report.holes.push({ in: label(box).slice(0, 30), w: b.w, h: b.h, atPageY: b.y, x: b.x, share: +share.toFixed(2), level: share >= 0.25 ? 'fail' : 'warn' });
    }
    // Each screen of the page: its largest hole, its graphics and its words, for the critique.
    const pageBottom = top0 + rect(root).height;
    for (let y = top0, i = 1; y < pageBottom - 80; y += vh, i++) {
      const b = largestHole(left, right, y, Math.min(y + vh, pageBottom));
      const screen = {
        screen: i,
        hole: b.area ? `${b.w}x${b.h} at page y ${b.y}` : 'none',
        graphics: graphics.filter((g) => g.top + sy >= y && g.top + sy < y + vh).length,
        words: words.filter((k) => k.y >= y && k.y < y + vh).reduce((n, k) => n + k.n, 0),
      };
      report.screens.push(screen);
      if (isHole(b)) report.holes.push({ in: `screen ${i}`, w: b.w, h: b.h, atPageY: b.y, x: b.x, level: b.w * b.h >= 0.25 * (right - left) * vh ? 'fail' : 'warn' });
    }
  }

  // Findings keep the 12 worst (holes biggest first); `screens` is a log of the whole page, kept whole.
  const dedupe = (list) => [...new Map(list.map((x) => [JSON.stringify(x), x])).values()];
  report.holes.sort((a, b) => b.w * b.h - a.w * a.h);
  for (const key of Object.keys(report)) if (Array.isArray(report[key])) report[key] = key === 'screens' ? report[key] : dedupe(report[key]).slice(0, 12);
  return report;
})();
