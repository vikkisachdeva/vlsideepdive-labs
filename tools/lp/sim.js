// node sim.js <dir-or-json>  : run Icarus (the site's /verilog/worker.js) in headless Chromium.
// Usage from code: const {simAll}=require('./sim'); await simAll([{files:{...}, top:'tb'}]) -> [{ok,out,vcd}]
const { chromium } = require('playwright');
const BASE = process.env.BASE || 'http://localhost:8765';
let browser, page;
async function init() {
  if (page) return page;
  browser = await chromium.launch(); page = await browser.newPage();
  await page.goto(BASE + '/404.html');
  await page.evaluate(async (base) => {
    window.__w = new Worker(base + '/verilog/worker.js');
    await new Promise((res) => { window.__w.onmessage = (e) => { if (e.data.type === 'ready') res(); }; window.__w.postMessage({ type: 'load', base: base + '/verilog/' }); });
    window.__run = (files, top) => new Promise((res) => {
      const out = [];
      window.__w.onmessage = (e) => { const d = e.data; if (d.type === 'line') out.push((d.stream === 'err' ? '!' : '') + d.line); if (d.type === 'done') res({ ok: d.ok, phase: d.phase, out: out.join('\n'), vcd: (d.vcd && d.vcd[0] && d.vcd[0].text) || '' }); };
      window.__w.postMessage({ type: 'run', files, std: '2012', top, base: base + '/verilog/' });
    });
  }, BASE);
  return page;
}
async function sim(files, top = 'tb') { const p = await init(); return p.evaluate(([f, t]) => window.__run(f, t), [files, top]); }
async function close() { if (browser) await browser.close(); browser = page = null; }
module.exports = { sim, close };
if (require.main === module) {
  const fs = require('fs'), path = require('path');
  (async () => {
    const files = {}; for (const f of process.argv.slice(2)) files[path.basename(f)] = fs.readFileSync(f, 'utf8');
    const r = await sim(files, process.env.TOP || 'tb'); console.log(r.out); console.log('ok', r.ok, r.phase, 'vcd', r.vcd.length); await close();
  })();
}
