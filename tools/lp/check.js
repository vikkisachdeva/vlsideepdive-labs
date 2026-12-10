// Verify every lab: the starter fails and the solution passes each required action.
// Usage: node check.js [labId-substring] [--power-json]  (needs the local server for sim/power)
const fs = require("fs"), path = require("path");
global.window = {};
const E = require("../../lp/engine.js");
require("../../lp/labs-data.js");
const D = window.LP_DATA;
const filt = process.argv.slice(2).find((a) => !a.startsWith("--"));
const writePower = process.argv.includes("--power-json");
const VERBOSE = process.env.V;
let simMod = null;
const getSim = () => (simMod = simMod || require("./sim"));

async function runAction(l, files, a, baseline) {
  if (a === "check") {
    const r = E.staticCheck(files, { top: l.top });
    const ok = (r.errors || 0) === 0 && (!l.noWarnings || (r.warnings || 0) === 0);
    return { ok, out: r.report };
  }
  if (a === "ppa") {
    const name = l.order[0];
    const r = E.runPPA(l.ppa.model, files[name], l.ppa.data);
    return { ok: r.pass, out: r.report };
  }
  // sim / power
  let simFiles = files;
  const hasUpf = Object.keys(files).some((f) => /\.upf$/i.test(f));
  if (hasUpf && l.pa !== false) {
    const pa = E.paElaborate(files, { top: l.top });
    if (pa.error) return { ok: false, out: "PA error: " + pa.error };
    simFiles = pa.files;
  }
  const r = await getSim().sim(simFiles, l.tb || "tb");
  const out = Array.isArray(r.out) ? r.out.join("\n") : r.out;
  if (!r.ok && r.phase === "compile") return { ok: false, out: "COMPILE\n" + out };
  const lpErr = (out.match(/LP ERROR/g) || []).length;
  let ok = /(^|\n)PASS\b/.test(out) && !/(^|\n)FAIL\b/.test(out) && !lpErr;
  let p = null;
  if (a === "power") {
    if (!r.vcd) return { ok: false, out: out + "\n(no VCD)" };
    p = E.powerEstimate(files, r.vcd, { top: l.top });
    if (baseline && l.power.target) { const pct = (100 * p.total) / baseline; if (pct > l.power.target) ok = false; p.pct = pct; }
  }
  return { ok, out, p };
}

(async () => {
  const power = {};
  let bad = 0;
  for (const l of D.labs) {
    if (filt && !l.id.includes(filt)) continue;
    if (!l.actions.length) { console.log(`${l.id.padEnd(8)} quiz only (${l.quiz.length} questions)`); continue; }
    const req = l.require || l.actions;
    const sol = Object.assign({}, l.files, l.solution);
    let baseline = null, rows = {};
    if (req.includes("power")) {
      const s = await runAction(l, l.files, "power", null);
      if (s.p) { baseline = s.p.total; for (const r of s.p.rows) rows[r.label] = +r.total.toFixed(2); }
      power[l.id] = { baseline: +baseline.toFixed(2), rows };
    }
    const msgs = [];
    let starterAll = true, solAll = true;
    for (const a of req) {
      const s = await runAction(l, l.files, a, baseline);
      const t = await runAction(l, sol, a, baseline);
      starterAll = starterAll && s.ok; solAll = solAll && t.ok;
      msgs.push(`${a}: starter ${s.ok ? "PASS" : "fail"}${s.p && s.p.pct ? ` (${s.p.pct.toFixed(0)}%)` : ""} / solution ${t.ok ? "PASS" : "FAIL"}${t.p && t.p.pct ? ` (${t.p.pct.toFixed(0)}%)` : ""}`);
      if (!t.ok || VERBOSE) console.log(`---- ${l.id} solution ${a}\n${t.out}`);
      if (VERBOSE) console.log(`---- ${l.id} starter ${a}\n${s.out}`);
    }
    const good = !starterAll && solAll;
    if (!good) bad++;
    console.log(`${good ? "ok  " : "BAD "} ${l.id.padEnd(8)} ${msgs.join(" | ")}`);
  }
  if (writePower) {
    const pj = path.join(__dirname, "power.json");
    const old = fs.existsSync(pj) ? JSON.parse(fs.readFileSync(pj, "utf8")) : {};
    fs.writeFileSync(pj, JSON.stringify(Object.assign(old, power), null, 1));
    console.log("power.json updated:", Object.keys(power).join(" "));
  }
  console.log(bad ? `${bad} lab(s) need work` : "all labs OK");
  if (simMod) await simMod.close();
})();
