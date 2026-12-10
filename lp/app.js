// vlsideepdive Low Power (UPF) labs: page logic. Lab data: labs-data.js (window.LP_DATA), engine: engine.js (window.LPE).
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const D = window.LP_DATA, E = window.LPE;
  const LABS = D.labs, TRACKS = D.tracks;
  const byId = (id) => LABS.find((l) => l.id === id);
  const KEY_FILES = "vdd-lp-lab-v1", KEY_PASS = "vdd-vlabs-pass-v1", KEY_QUIZ = "vdd-vlabs-quiz-v1", KEY_SEEN = "vdd-solution-seen-v1", KEY_REV = "vdd-revealed-v1";
  const jget = (k) => { try { return JSON.parse(localStorage.getItem(k) || "null") || {}; } catch (_) { return {}; } };
  const jset = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const hash = (o) => { const s = JSON.stringify(o); let h = 0; for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0; return h; };
  const ACTION_LABEL = { check: "Low-power check", sim: "Power-aware simulation", power: "Simulate + power estimate", ppa: "Evaluate the plan" };

  const st = { lab: null, files: {}, order: [], cur: null, action: null, running: false, results: {}, vcd: "", baseline: null };
  let cm = null;

  // ---------------------------------------------------------------- simulator worker
  let worker = null, workerReady = null;
  function getWorker() {
    if (workerReady) return workerReady;
    const base = new URL("/verilog/", location.href).href;
    worker = new Worker(base + "worker.js");
    workerReady = new Promise((res) => {
      worker.onmessage = (e) => { if (e.data.type === "ready") res(worker); };
      worker.postMessage({ type: "load", base });
    });
    return workerReady;
  }
  function simulate(files, top, onLine) {
    return getWorker().then((w) => new Promise((res) => {
      const out = [];
      w.onmessage = (e) => {
        const d = e.data;
        if (d.type === "line") { out.push(d.line); onLine && onLine(d.line, d.stream); }
        if (d.type === "stage") setStatus(d.stage + "…");
        if (d.type === "done") res({ ok: d.ok, phase: d.phase, out, vcd: (d.vcd && d.vcd[0] && d.vcd[0].text) || "" });
      };
      w.postMessage({ type: "run", files, std: "2012", top, base: new URL("/verilog/", location.href).href });
    }));
  }
  function stopSim() { if (worker) { worker.terminate(); worker = null; workerReady = null; } }

  // ---------------------------------------------------------------- UI helpers
  function setStatus(t) { $("#status").textContent = t; }
  const con = $("#console");
  function clearOut() { con.innerHTML = ""; $("#summary").hidden = true; $("#summary").innerHTML = ""; }
  function line(t, cls) {
    const d = document.createElement("div");
    d.className = "ln " + (cls || "");
    d.textContent = t;
    con.appendChild(d);
  }
  function lineAuto(t) {
    let c = "";
    if (/^Error\b|^FAIL|LP ERROR|^NOT MET|\bNOT MET\b|VIOLAT/.test(t.trim())) c = "err";
    else if (/^Warning\b/.test(t.trim())) c = "warn";
    else if (/^PASS\b|^\s*MET\b|No violations/.test(t.trim())) c = "pass";
    else if (/^(Power domains|Power state table|Crossings|Summary|Goals|Domain plan|Block timing|Workload|Idle periods|Paths|Memory idle|Dynamic power|Power-up)/.test(t)) c = "sec";
    else if (/^LP: /.test(t)) c = "lpi";
    line(t, c);
  }
  function chips(list) {
    const s = $("#summary"); s.innerHTML = "";
    for (const [k, v, bad] of list) { const c = document.createElement("div"); c.className = "chip " + (bad ? "bad" : ""); c.innerHTML = `<span class="k">${esc(k)}</span><span class="v">${esc(v)}</span>`; s.appendChild(c); }
    s.hidden = !list.length;
  }

  // ---------------------------------------------------------------- tracks and lab list
  function curTrack() { return (st.lab && st.lab.track) || TRACKS[0].id; }
  function renderTracks() {
    const box = $("#tracks"); box.innerHTML = "";
    for (const t of TRACKS) {
      const n = LABS.filter((l) => l.track === t.id).length;
      const b = document.createElement("button");
      b.type = "button"; b.className = "track" + (t.id === curTrack() ? " active" : ""); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", t.id === curTrack());
      b.innerHTML = `<span class="track-t">${esc(t.title)}</span><span class="track-n">${n} lab${n === 1 ? "" : "s"}</span>`;
      b.addEventListener("click", () => { const first = LABS.find((l) => l.track === t.id); if (first) load(first.id); });
      box.appendChild(b);
    }
    const t = TRACKS.find((x) => x.id === curTrack());
    $("#track-note").textContent = t ? t.note : "";
  }
  function renderList() {
    const box = $("#examples"); box.innerHTML = "";
    const pass = jget(KEY_PASS), quiz = jget(KEY_QUIZ);
    const sel = $("#ex-select"); sel.innerHTML = "";
    for (const l of LABS.filter((x) => x.track === curTrack())) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "ex" + (st.lab && l.id === st.lab.id ? " active" : ""); b.dataset.id = l.id;
      const q = quiz[l.id];
      const done = pass[l.id] ? '<span class="ex-done">✓ passed</span>' : "";
      const qs = q && q.checked ? `<span class="ex-done">${q.score === q.total ? "✓ " : ""}quiz ${q.score}/${q.total}</span>` : "";
      b.innerHTML = `<span class="ex-tag">${esc(l.tag)}${done}${qs}</span><span class="ex-diff"><span class="diff ${l.diff.toLowerCase()}">${esc(l.diff)}</span></span><span class="ex-title">${esc(l.title)}</span>`;
      b.addEventListener("click", () => load(l.id));
      box.appendChild(b);
    }
    for (const l of LABS) { const o = document.createElement("option"); o.value = l.id; o.textContent = `${l.tag} · ${l.title}`; if (st.lab && l.id === st.lab.id) o.selected = true; sel.appendChild(o); }
  }
  $("#ex-select").addEventListener("change", (e) => load(e.target.value));

  // ---------------------------------------------------------------- editor
  function modeFor(name) { return /\.s?v$/i.test(name) ? "verilog" : /\.(upf|tcl)$/i.test(name) ? "tcl" : null; }
  function initEditor() {
    const ta = $("#code");
    if (window.CodeMirror) {
      cm = window.CodeMirror.fromTextArea(ta, { lineNumbers: true, matchBrackets: true, indentUnit: 2, tabSize: 2, extraKeys: { "Ctrl-Enter": run, "Cmd-Enter": run } });
      cm.on("change", () => { if (st.cur) { st.files[st.cur] = cm.getValue(); saveFiles(); } });
    } else {
      ta.addEventListener("input", () => { if (st.cur) { st.files[st.cur] = ta.value; saveFiles(); } });
      ta.style.width = "100%"; ta.style.height = "100%"; ta.style.font = "13px/1.55 'JetBrains Mono', monospace"; ta.style.border = "0"; ta.style.padding = "10px"; ta.style.background = "var(--code-bg)"; ta.style.color = "var(--text)";
    }
  }
  function setEditor(name) {
    st.cur = name;
    const v = st.files[name] || "";
    if (cm) { cm.setOption("mode", modeFor(name)); cm.setOption("readOnly", !!(st.lab.readonly || []).includes(name)); cm.setValue(v); cm.clearHistory(); }
    else { $("#code").value = v; $("#code").readOnly = !!(st.lab.readonly || []).includes(name); }
    renderTabs();
  }
  function renderTabs() {
    const box = $("#tabs"); box.innerHTML = "";
    for (const f of st.order) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "tab" + (f === st.cur ? " active" : ""); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", f === st.cur);
      b.textContent = f + ((st.lab.readonly || []).includes(f) ? " (read-only)" : "");
      b.addEventListener("click", () => setEditor(f));
      box.appendChild(b);
    }
  }
  function saveFiles() { const all = jget(KEY_FILES); all[st.lab.id] = st.files; jset(KEY_FILES, all); }

  // ---------------------------------------------------------------- load a lab
  function load(id, push = true) {
    const l = byId(id) || LABS[0];
    if (st.running) stopRun();
    st.lab = l; st.results = {}; st.vcd = ""; st.baseline = l.power ? l.power.baseline : null;
    window.vddCurrentLab = l.id;
    const saved = jget(KEY_FILES)[l.id];
    st.files = Object.assign({}, l.files, saved || {});
    st.order = l.order.filter((f) => f in st.files);
    if (push) { const u = new URL(location.href); u.searchParams.set("lab", l.id); history.replaceState(null, "", u); }
    // brief
    $("#lab-brief").hidden = false;
    $(".brief-problem").textContent = l.problem;
    const ol = $(".brief-tasks"); ol.innerHTML = ""; for (const t of l.tasks) { const li = document.createElement("li"); li.textContent = t; ol.appendChild(li); }
    $(".brief-learn").textContent = l.learn;
    let w = $("#lab-brief .brief-watch"); if (w) w.remove();
    w = document.createElement("div"); w.className = "brief-watch";
    w.innerHTML = `<div class="bw-row"><span class="bw-ic" aria-hidden="true">📺</span><span class="bw-txt"><b>Watch for this lab:</b> <a target="_blank" rel="noopener" href="https://www.youtube.com/watch?v=${D.video.id}${l.watch ? "&t=" + l.watch + "s" : ""}">${esc(D.video.title)}</a>${l.watchNote ? " · " + esc(l.watchNote) : ""}</span></div>`;
    $("#lab-brief .pane-head").after(w);
    // actions
    const sel = $("#script"); sel.innerHTML = "";
    for (const a of l.actions) { const o = document.createElement("option"); o.value = a; o.textContent = ACTION_LABEL[a]; sel.appendChild(o); }
    $("#script-wrap").hidden = l.actions.length < 2;
    st.action = l.actions[0] || null;
    $("#run").disabled = !l.actions.length;
    $("#run-label").textContent = l.actions.length ? ACTION_LABEL[st.action] : "Quiz only";
    $("#editor").hidden = !st.order.length;
    $("#show-solution").hidden = !l.solution || !Object.keys(l.solution).length;
    setEditor(st.order.includes(l.first) ? l.first : st.order[0]);
    clearOut(); line(l.actions.length ? `Ready. Press ${ACTION_LABEL[st.action]} (Ctrl+Enter).` : "This lab is a quiz: answer the questions below.", "meta");
    $("#wave-pane").hidden = true; $("#power-pane").hidden = true;
    renderTracks(); renderList(); renderQuiz();
    setStatus("Ready");
    document.dispatchEvent(new CustomEvent("vdd-track"));
    document.body.dataset.track = l.track;
  }
  $("#script").addEventListener("change", (e) => { st.action = e.target.value; $("#run-label").textContent = ACTION_LABEL[st.action]; });

  // ---------------------------------------------------------------- run
  function stopRun() { stopSim(); st.running = false; $("#run").disabled = false; $("#stop").disabled = true; setStatus("Stopped"); }
  $("#stop").addEventListener("click", stopRun);
  async function run() {
    if (st.running || !st.lab.actions.length) return;
    const l = st.lab, a = st.action, files = Object.assign({}, st.files);
    st.running = true; $("#run").disabled = true; $("#stop").disabled = false;
    clearOut(); $("#wave-pane").hidden = true; $("#power-pane").hidden = true;
    try { (window.vddQ = window.vddQ || []).push("sim"); } catch (_) {}
    let ok = false;
    try {
      if (a === "check") ok = doCheck(files);
      else if (a === "sim") ok = await doSim(files, false);
      else if (a === "power") ok = await doSim(files, true);
      else if (a === "ppa") ok = doPPA(files);
    } catch (e) { line("Internal error: " + (e && e.message || e), "err"); }
    st.running = false; $("#run").disabled = false; $("#stop").disabled = true;
    st.results[a] = { ok, h: hash(files) };
    markPass();
    setStatus(ok ? "Done ✓" : "Done");
    try { if (window.vddSubscribe && Math.random() < 0.15) window.vddSubscribe(); } catch (_) {}
  }
  $("#run").addEventListener("click", run);
  document.addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && !cm) { e.preventDefault(); run(); } });

  function doCheck(files) {
    line(`$ lp_check ${Object.keys(files).filter((f) => /\.(s?v|upf)$/.test(f)).join(" ")}`, "meta");
    const r = E.staticCheck(files, { top: st.lab.top });
    for (const t of r.report.split("\n")) lineAuto(t);
    const M = r.M || {};
    chips([["Power domains", M.domains ? Object.keys(M.domains).length : 0], ["Crossings", (M.crossings || []).length], ["Errors", r.errors || 0, (r.errors || 0) > 0], ["Warnings", r.warnings || 0]]);
    const ok = (r.errors || 0) === 0 && (!st.lab.noWarnings || (r.warnings || 0) === 0);
    if (ok) line("PASS: the power intent checks clean.", "pass");
    else line(r.errors ? "FAIL: fix the errors and run again." : "FAIL: this lab also wants zero warnings.", "err");
    return ok;
  }

  async function doSim(files, power) {
    const l = st.lab;
    let simFiles = files;
    const hasUpf = Object.keys(files).some((f) => /\.upf$/i.test(f));
    if (hasUpf && l.pa !== false) {
      line("$ power-aware simulation: the UPF is applied to the RTL (corruption, isolation, retention, LP checks)", "meta");
      const pa = E.paElaborate(files, { top: l.top });
      if (pa.error) { line("Error: the power intent could not be applied:", "err"); for (const t of pa.error.split("\n")) line("  " + t, "err"); line("Run the low-power check to see why.", "meta"); return false; }
      simFiles = pa.files;
    } else line("$ iverilog -g2012 " + Object.keys(files).filter((f) => /\.s?v$/.test(f)).join(" ") + " && vvp a.vvp", "meta");
    const r = await simulate(simFiles, l.tb || "tb", (t) => lineAuto(t));
    if (!r.ok && r.phase === "compile") { line("Compile failed: see the messages above.", "err"); return false; }
    st.vcd = r.vcd;
    if (r.vcd) showWave(r.vcd);
    const out = r.out.join("\n");
    const lpErr = (out.match(/LP ERROR/g) || []).length;
    const passLine = /(^|\n)PASS\b/.test(out), failLine = /(^|\n)FAIL\b/.test(out);
    let ok = passLine && !failLine && !lpErr;
    const ch = [["Testbench", passLine && !failLine ? "PASS" : "FAIL", !(passLine && !failLine)]];
    if (hasUpf && l.pa !== false) ch.push(["LP errors", lpErr, lpErr > 0]);
    if (power && r.vcd) {
      const p = E.powerEstimate(files, r.vcd, { top: l.top });
      line("");
      for (const t of E.powerReport(p, st.baseline, l.power && l.power.target).split("\n")) lineAuto(t);
      showBars(p);
      ch.push(["Power", p.total.toFixed(1) + " uW"]);
      if (st.baseline) { const pct = (100 * p.total) / st.baseline; ch.push(["vs start", pct.toFixed(0) + "%", l.power.target && pct > l.power.target]); if (l.power.target && pct > l.power.target) ok = false; }
    }
    chips(ch);
    if (lpErr) line(`FAIL: ${lpErr} low-power error${lpErr > 1 ? "s" : ""} during simulation.`, "err");
    else if (ok) line("Lab passed ✓", "ok2");
    return ok;
  }

  function doPPA(files) {
    const l = st.lab;
    const name = st.order[0];
    line(`$ ppa_explore ${name}`, "meta");
    const r = E.runPPA(l.ppa.model, files[name], l.ppa.data);
    for (const t of r.report.split("\n")) lineAuto(t);
    chips([["Goals", r.pass ? "all met" : "not met", !r.pass]]);
    return r.pass;
  }

  function markPass() {
    const l = st.lab, h = hash(st.files);
    const ok = (l.require || l.actions).every((a) => st.results[a] && st.results[a].ok && st.results[a].h === h);
    if (!ok) return;
    const p = jget(KEY_PASS);
    if (!p[l.id]) { p[l.id] = Date.now(); jset(KEY_PASS, p); }
    try { document.dispatchEvent(new CustomEvent("vdd-pass", { detail: { id: l.id, solution: !!jget(KEY_SEEN)[l.id] } })); } catch (_) {}
    if ((l.require || l.actions).length > 1) line(`All steps of this lab pass (${(l.require || l.actions).map((a) => ACTION_LABEL[a]).join(" + ")}). Lab passed ✓`, "ok2");
    renderList();
  }

  // ---------------------------------------------------------------- power bars
  function showBars(p) {
    const box = $("#power-bars"); box.innerHTML = "";
    const base = st.lab.power && st.lab.power.rows ? st.lab.power.rows : {};
    const rows = p.rows.filter((r) => r.total > 0.05 || base[r.label]);
    const max = Math.max(1, ...rows.map((r) => Math.max(r.total, base[r.label] || 0)), st.baseline || 0, p.total);
    const add = (label, now, was) => {
      const d = document.createElement("div"); d.className = "lp-bar";
      d.innerHTML = `<span>${esc(label)}</span><span class="trk">${was != null ? `<i class="base" style="width:${(100 * was) / max}%"></i>` : ""}<i style="width:${(100 * now) / max}%;height:60%;top:20%"></i></span><span class="v">${now.toFixed(1)} uW</span>`;
      box.appendChild(d);
    };
    for (const r of rows) add(r.label, r.total, base[r.label]);
    add("TOTAL", p.total, st.baseline);
    $("#power-pane").hidden = false;
  }

  // ---------------------------------------------------------------- waveform (simple VCD viewer)
  const wv = { sigs: [], tmax: 1, t0: 0, t1: 1, cursor: null };
  function showWave(text) {
    const { sigs, tmax } = E.parseVCD(text);
    const want = st.lab.wave || null;
    let list = Object.values(sigs).filter((s) => s.scope === (st.lab.tb || "tb"));
    if (want) list = want.map((n) => sigs[n] || sigs[(st.lab.tb || "tb") + "." + n]).filter(Boolean);
    const seen = new Set(); wv.sigs = list.filter((s) => (seen.has(s.full) ? false : seen.add(s.full))).slice(0, 24);
    wv.tmax = Math.max(1, tmax); wv.t0 = 0; wv.t1 = wv.tmax; wv.cursor = null;
    $("#wave-pane").hidden = false;
    $("#wave-meta").textContent = `${wv.sigs.length} signals · 0 to ${wv.tmax} ns`;
    drawWave();
  }
  function fmt(v, w) {
    if (/[xz]/i.test(v)) return /^[xX]+$/.test(v) ? "X" : /^[zZ]+$/.test(v) ? "Z" : v;
    const radix = $("#radix").value;
    const n = parseInt(v, 2);
    if (radix === "bin" || w === 1) return v;
    if (radix === "dec") return String(n);
    return n.toString(16).toUpperCase();
  }
  function valAt(s, t) { let v = s.vals.length ? s.vals[0][1] : "x"; for (const [tt, vv] of s.vals) { if (tt > t) break; v = vv; } return v; }
  function drawWave() {
    const cv = $("#wave"), wrap = cv.parentElement, dpr = window.devicePixelRatio || 1;
    const W = Math.max(320, wrap.clientWidth || 800), rowH = 26, nameW = Math.min(170, W * 0.3), H = 24 + wv.sigs.length * rowH;
    cv.width = W * dpr; cv.height = H * dpr; cv.style.width = W + "px"; cv.style.height = H + "px";
    const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const css = getComputedStyle(document.body);
    const col = (v, d) => (css.getPropertyValue(v) || d).trim() || d;
    const fg = col("--text", "#222"), muted = col("--muted", "#777"), acc = col("--accent", "#e8642c"), bad = col("--err", "#c0392b"), bg = col("--wave-bg", "#fff");
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    const x = (t) => nameW + ((t - wv.t0) / (wv.t1 - wv.t0)) * (W - nameW - 8);
    g.font = "12px 'JetBrains Mono', monospace"; g.fillStyle = muted;
    for (let k = 0; k <= 5; k++) { const t = wv.t0 + ((wv.t1 - wv.t0) * k) / 5; g.fillText(Math.round(t) + "", x(t) - 6, 14); }
    wv.sigs.forEach((s, i) => {
      const y = 24 + i * rowH, mid = y + rowH / 2, hi = y + 5, lo = y + rowH - 5;
      g.fillStyle = fg; g.fillText(s.name.length > 20 ? s.name.slice(0, 19) + "…" : s.name, 6, mid + 4);
      const pts = s.vals.filter((p, j) => p[0] <= wv.t1 && (j + 1 >= s.vals.length || s.vals[j + 1][0] >= wv.t0));
      for (let j = 0; j < pts.length; j++) {
        const [t, v] = pts[j], tn = j + 1 < pts.length ? pts[j + 1][0] : wv.t1;
        const xa = Math.max(nameW, x(t)), xb = Math.min(W - 8, x(tn));
        const isX = /[xX]/.test(v);
        g.strokeStyle = isX ? bad : acc; g.lineWidth = 1.5;
        if (s.width === 1 && !isX) {
          const yy = v === "1" ? hi : v === "0" ? lo : mid;
          g.beginPath(); g.moveTo(xa, yy); g.lineTo(xb, yy); g.stroke();
          if (j + 1 < pts.length) { const v2 = pts[j + 1][1]; const y2 = v2 === "1" ? hi : v2 === "0" ? lo : mid; g.beginPath(); g.moveTo(xb, yy); g.lineTo(xb, y2); g.stroke(); }
        } else {
          if (isX) { g.fillStyle = "rgba(192,57,43,.18)"; g.fillRect(xa, hi, xb - xa, lo - hi); }
          g.beginPath(); g.moveTo(xa + 2, hi); g.lineTo(xb - 2, hi); g.moveTo(xa + 2, lo); g.lineTo(xb - 2, lo); g.moveTo(xa, mid); g.lineTo(xa + 2, hi); g.moveTo(xa, mid); g.lineTo(xa + 2, lo); g.stroke();
          const label = fmt(v, s.width);
          if (xb - xa > g.measureText(label).width + 6) { g.fillStyle = isX ? bad : fg; g.fillText(label, xa + 5, mid + 4); }
        }
      }
    });
    if (wv.cursor != null) { g.strokeStyle = muted; g.setLineDash([4, 3]); g.beginPath(); g.moveTo(x(wv.cursor), 18); g.lineTo(x(wv.cursor), H); g.stroke(); g.setLineDash([]); }
    wv.x = x; wv.nameW = nameW; wv.W = W;
  }
  $("#wave").addEventListener("click", (e) => {
    const r = e.target.getBoundingClientRect(), px = e.clientX - r.left;
    if (px < wv.nameW) return;
    wv.cursor = wv.t0 + ((px - wv.nameW) / (wv.W - wv.nameW - 8)) * (wv.t1 - wv.t0);
    drawWave();
    $("#wave-values").innerHTML = `<div class="ln meta">t = ${Math.round(wv.cursor)} ns: ${wv.sigs.map((s) => `${esc(s.name)}=${esc(fmt(valAt(s, wv.cursor), s.width))}`).join("  ")}</div>`;
  });
  const zoom = (f) => { const c = wv.cursor != null ? wv.cursor : (wv.t0 + wv.t1) / 2, half = ((wv.t1 - wv.t0) * f) / 2; wv.t0 = Math.max(0, c - half); wv.t1 = Math.min(wv.tmax, c + half); if (wv.t1 - wv.t0 < 4) wv.t1 = wv.t0 + 4; drawWave(); };
  $("#zoom-in").addEventListener("click", () => zoom(0.5));
  $("#zoom-out").addEventListener("click", () => zoom(2));
  $("#zoom-fit").addEventListener("click", () => { wv.t0 = 0; wv.t1 = wv.tmax; drawWave(); });
  $("#radix").addEventListener("change", drawWave);
  $("#dl-vcd").addEventListener("click", () => download("wave.vcd", st.vcd));
  addEventListener("resize", () => { if (!$("#wave-pane").hidden) drawWave(); });

  // ---------------------------------------------------------------- quiz
  function renderQuiz() {
    const l = st.lab, qs = l.quiz || [];
    $("#quiz").hidden = !qs.length;
    const box = $("#quiz-list"); box.innerHTML = "";
    qs.forEach((q, i) => {
      const li = document.createElement("li");
      li.innerHTML = `<div class="quiz-q">${esc(q.q)}</div><div class="quiz-opts" role="radiogroup">${q.options.map((o, k) => `<label><input type="radio" name="q${i}" value="${k}"><span>${esc(o)}</span></label>`).join("")}</div><div class="quiz-fb" hidden aria-live="polite"></div>`;
      box.appendChild(li);
    });
    const r = jget(KEY_QUIZ)[l.id];
    $("#quiz-score").textContent = r && r.checked ? `Score ${r.score}/${r.total}` : "";
  }
  function checkQuiz(reveal) {
    const l = st.lab, qs = l.quiz || []; let score = 0;
    [...$("#quiz-list").children].forEach((li, i) => {
      const q = qs[i], picked = li.querySelector("input:checked"), fb = li.querySelector(".quiz-fb");
      const right = picked && +picked.value === q.answer;
      if (right) score++;
      if (reveal) li.querySelectorAll("input")[q.answer].checked = true;
      fb.hidden = false; fb.className = "quiz-fb " + (right || reveal ? "ok" : "bad");
      fb.textContent = (right ? "Correct. " : reveal ? "" : picked ? "Not quite. " : "Pick an answer. ") + (right || reveal ? q.explain : "");
    });
    if (reveal) { const rv = jget(KEY_REV); rv[KEY_QUIZ + ":" + l.id] = 1; jset(KEY_REV, rv); }
    else { const all = jget(KEY_QUIZ); all[l.id] = { checked: true, score, total: qs.length }; jset(KEY_QUIZ, all); }
    $("#quiz-score").textContent = reveal ? "" : `Score ${score}/${qs.length}`;
    if (!reveal) { try { window.vddQuizNudge && window.vddQuizNudge(); } catch (_) {} }
    renderList();
  }
  $("#quiz-check").addEventListener("click", () => checkQuiz(false));
  $("#quiz-reveal").addEventListener("click", () => checkQuiz(true));
  $("#quiz-reset").addEventListener("click", renderQuiz);

  // ---------------------------------------------------------------- buttons
  function download(name, text) { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); }
  $("#download-file").addEventListener("click", () => st.cur && download(st.cur, st.files[st.cur]));
  $("#copy-file").addEventListener("click", () => { try { navigator.clipboard.writeText(st.files[st.cur] || ""); setStatus("Copied"); } catch (_) {} });
  $("#copy-output").addEventListener("click", () => { try { navigator.clipboard.writeText(con.innerText); setStatus("Copied"); } catch (_) {} });
  $("#share").addEventListener("click", () => { const u = new URL(location.href); u.search = "?lab=" + st.lab.id; try { navigator.clipboard.writeText(u.href); setStatus("Link copied"); } catch (_) { setStatus(u.href); } });
  $("#reset").addEventListener("click", () => {
    if (!confirm("Reset this lab to its starting files? Your edits are lost.")) return;
    const all = jget(KEY_FILES); delete all[st.lab.id]; jset(KEY_FILES, all); load(st.lab.id, false);
  });
  $("#show-solution").addEventListener("click", () => {
    const l = st.lab; if (!l.solution) return;
    const seen = jget(KEY_SEEN); if (!seen[l.id]) { seen[l.id] = Date.now(); jset(KEY_SEEN, seen); }
    Object.assign(st.files, l.solution); saveFiles(); setEditor(st.cur);
    clearOut(); line("Loaded the solution. Run it to see the clean result. (Labs passed after viewing the solution don't count for the leaderboard.)", "meta");
  });

  // ---------------------------------------------------------------- start
  initEditor();
  const want = new URLSearchParams(location.search).get("lab");
  const track = new URLSearchParams(location.search).get("track");
  load(byId(want) ? want : track && LABS.find((l) => l.track === track) ? LABS.find((l) => l.track === track).id : LABS[0].id, !!want);
  getWorker().then(() => { if (!st.running) setStatus("Ready"); });
})();
