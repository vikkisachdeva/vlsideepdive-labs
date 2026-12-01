// ECO timing engine shared by the STA games: paths of cells, corners, ECO moves, budgets.
window.ECO = (function () {
  const SZ = { 1: 1, 2: 0.72, 4: 0.55 }, VT = { H: 1.15, S: 1, L: 0.82 }, LK = { H: 1, S: 3, L: 9 }, AR = { 1: 1, 2: 1.6, 4: 2.8 };
  const DLY = { DLY1: { d: 0.04, a: 2 }, DLY2: { d: 0.08, a: 3 }, DLY4: { d: 0.15, a: 5 } };
  const VTN = { H: 'HVT', S: 'SVT', L: 'LVT' }, NEXTVT = { H: 'S', S: 'L', L: 'H' };
  const steps = s => Math.log2(s);
  const r2 = v => Math.round(v * 100) / 100;
  let L, st, hist, root, cb;

  function cellDelay(id, f) {
    const c = st.cells[id];
    if (c.removed) return 0;
    return c.base * SZ[c.size || 1] * VT[c.vt || 'S'] * f;
  }
  function pathTiming(p, cor) {
    const f = cor.f, segs = [];
    let t = (L.lat && L.lat[p.from]) || 0;
    const items = p.stages;
    for (let i = 0; i < items.length; i++) {
      const it = items[i];
      if (typeof it === 'string') {
        const c = st.cells[it]; if (c.removed) continue;
        let d = cellDelay(it, f);
        // load of the next real cell's input
        for (let j = i + 1; j < items.length; j++) {
          const n = items[j];
          if (typeof n === 'string') { const nc = st.cells[n]; if (nc.removed) { d += (nc.rmPenalty || 0) * f; continue; } d += 0.05 * f * steps(nc.size || 1); break; }
          if (n.wire) break;
        }
        segs.push({ n: c.name || it, d, kind: c.type === 'DFF' ? 'ff' : c.buf ? 'buf' : 'gate', type: c.type, size: c.size || 1, vt: c.vt || 'S' });
        t += d;
      } else if (it.slot) {
        for (const x of st.slots[it.slot]) { const d = DLY[x].d * f; segs.push({ n: x, d, kind: 'dly', type: 'DLY' }); t += d; }
      } else if (it.wire) {
        const w = st.wires[it.wire]; const d = (w.buffered ? w.bufd : w.d) * f;
        segs.push({ n: w.buffered ? 'wire + BUF' : 'long wire', d, kind: 'wire', type: w.buffered ? 'BWIRE' : 'WIRE' }); t += d;
      }
    }
    const cap = st.cells[p.to], latC = (L.lat && L.lat[p.to]) || 0, unc = p.unc || 0;
    const derL = cor.dl || 1, derE = cor.de || 1;
    const arr = t * derL;
    const fl = cor.ff != null ? cor.ff : cor.f;
    const req = p.T + latC * derE - unc - cap.tsu * fl + (cor.cppr || 0);
    const arrMin = t * (cor.dhl || 1);
    const holdReq = latC * (cor.dhe || 1) + cap.th * fl;
    return { segs, arr, req, setup: req - arr, hold: arrMin - holdReq, holdReq, arrMin };
  }
  function budgets() {
    let area = 0, leak = 0;
    for (const id in st.cells) { const c = st.cells[id]; if (c.removed || c.type === 'DFF') continue; area += (c.area || 2) * AR[c.size || 1]; leak += LK[c.vt || 'S'] * (c.size || 1); }
    for (const s in st.slots) for (const x of st.slots[s]) area += DLY[x].a;
    for (const id in st.wires) if (st.wires[id].buffered) area += 2;
    return { area: r2(area), leak: r2(leak), moves: st.moves };
  }
  function evaluate() {
    const rows = [];
    let ok = true;
    for (const p of L.paths) for (const cor of L.corners) {
      const tm = pathTiming(p, cor);
      const s = (p.check || ['setup', 'hold']).includes('setup') && cor.checks.includes('setup') ? r2(tm.setup) : null;
      const h = (p.check || ['setup', 'hold']).includes('hold') && cor.checks.includes('hold') ? r2(tm.hold) : null;
      if ((s !== null && s < 0) || (h !== null && h < 0)) ok = false;
      if (s !== null || h !== null) rows.push({ p, cor, tm, s, h });
    }
    const b = budgets(), B = L.budget || {};
    const over = [];
    if (B.moves != null && b.moves > B.moves) over.push('moves');
    if (B.area != null && b.area > B.area) over.push('area');
    if (B.leak != null && b.leak > B.leak) over.push('leakage');
    return { rows, ok: ok && !over.length, timingOk: ok, b, over };
  }
  function act(fn) { hist.push(JSON.stringify(st)); fn(); st.moves++; render(); }
  function undo() { if (!hist.length) return; st = JSON.parse(hist.pop()); render(); }
  const fmt = v => (v < -1e-9 ? '−' : '') + Math.abs(v).toFixed(2);


  // ---- schematic drawing: real gate symbols in a row, wired together
  const VTF = { H: '#9cc3f5', S: '#3d7bd9', L: '#1d4596' };
  function sym(sg, x, cy) {
    const t = sg.type || 'GATE', sc = { 1: 1, 2: 1.14, 4: 1.28 }[sg.size || 1] || 1;
    const w = 40 * sc, h = 30 * sc, y = cy - h / 2;
    const fill = t === 'DFF' ? '#6d4ad6' : t === 'DLY' ? '#d97706' : VTF[sg.vt || 'S'];
    const st = `fill="${fill}" stroke="var(--text)" stroke-width="1.5"`;
    const bub = bx => `<circle cx="${bx + 4}" cy="${cy}" r="4" fill="var(--panel)" stroke="var(--text)" stroke-width="1.5"/>`;
    let g = '', out = x + w;
    if (t === 'DFF') {
      g = `<rect x="${x}" y="${cy - 26}" width="46" height="52" rx="4" ${st}/><path d="M${x} ${cy + 12} l9 6 l-9 6" fill="none" stroke="#fff" stroke-width="1.5"/><text x="${x + 5}" y="${cy - 8}" fill="#fff" font-size="11" font-weight="700">D</text><text x="${x + 33}" y="${cy - 8}" fill="#fff" font-size="11" font-weight="700">Q</text>`;
      out = x + 46;
    } else if (/^N?AND/.test(t)) {
      g = `<path d="M${x} ${y} H${x + w * 0.5} A${h / 2} ${h / 2} 0 0 1 ${x + w * 0.5} ${y + h} H${x} Z" ${st}/>`;
      if (t.startsWith('NAND')) { g += bub(x + w * 0.5 + h / 2); out = x + w * 0.5 + h / 2 + 8; } else out = x + w * 0.5 + h / 2;
    } else if (/^X?N?OR|^XOR/.test(t)) {
      const ox = t.startsWith('X') ? 6 : 0;
      g = `<path d="M${x + ox} ${y} Q${x + ox + w * 0.3} ${cy} ${x + ox} ${y + h} Q${x + ox + w * 0.7} ${y + h} ${x + ox + w} ${cy} Q${x + ox + w * 0.7} ${y} ${x + ox} ${y} Z" ${st}/>`;
      if (ox) g += `<path d="M${x} ${y} Q${x + w * 0.3} ${cy} ${x} ${y + h}" fill="none" stroke="var(--text)" stroke-width="1.5"/>`;
      out = x + ox + w;
      if (t === 'NOR2' || t === 'XNOR2') { g += bub(out); out += 8; }
    } else if (t === 'INV' || t === 'BUF') {
      g = `<path d="M${x} ${y} L${x + w * 0.8} ${cy} L${x} ${y + h} Z" ${st}/>`; out = x + w * 0.8;
      if (t === 'INV') { g += bub(out); out += 8; }
    } else if (t === 'DLY') {
      g = `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" ${st}/><text x="${x + w / 2}" y="${cy + 4}" text-anchor="middle" fill="#fff" font-size="11" font-weight="700">${GK.esc(sg.n)}</text>`;
    } else if (t === 'WIRE' || t === 'BWIRE') {
      const L2 = 70; let d = `M${x} ${cy}`;
      for (let i = 1; i <= 7; i++) d += ` Q${x + (i - 0.5) * L2 / 7} ${cy + (i % 2 ? -7 : 7)} ${x + i * L2 / 7} ${cy}`;
      g = `<path d="${d}" fill="none" stroke="#7b8a91" stroke-width="3"/>`;
      if (t === 'BWIRE') g += `<path d="M${x + 26} ${cy - 11} l18 11 l-18 11z" fill="#2a9d8f" stroke="var(--text)" stroke-width="1.5"/>`;
      out = x + L2;
    } else {
      // compound gate (AOI, OAI ...): labelled body with an inverting output
      g = `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" ${st}/><text x="${x + w / 2}" y="${cy + 4}" text-anchor="middle" fill="#fff" font-size="10" font-weight="700">${GK.esc(t)}</text>`;
      g += bub(x + w); out = x + w + 8;
    }
    return { g, out, w: out - x };
  }
  function schematic(p, tm) {
    const items = [...tm.segs, { n: p.to, type: 'DFF', cap: true, d: 0 }];
    const gap = 26, cy = 58;
    let x = 10, g = '', prev = null;
    for (const sg of items) {
      const s = sym(sg, x, cy);
      if (prev !== null) g += `<path d="M${prev} ${cy} H${x}" stroke="var(--text)" stroke-width="2"/>`;
      g += s.g;
      const mid = (x + s.out) / 2;
      g += `<text x="${mid}" y="${cy - 30}" text-anchor="middle" fill="var(--text)" font-size="12" font-weight="700">${GK.esc(sg.type === 'WIRE' || sg.type === 'BWIRE' ? (sg.type === 'BWIRE' ? 'wire+BUF' : 'wire') : sg.n)}</text>`;
      if (!sg.cap) g += `<text x="${mid}" y="${cy + 38}" text-anchor="middle" fill="var(--muted)" font-size="12">${sg.d.toFixed(2)}</text>`;
      if (sg.size > 1 && sg.type !== 'DFF') g += `<text x="${mid}" y="${cy + 52}" text-anchor="middle" fill="var(--accent)" font-size="11" font-weight="700">X${sg.size}</text>`;
      if (sg.vt && sg.vt !== 'S' && sg.type !== 'DLY') g += `<text x="${mid}" y="${cy + (sg.size > 1 ? 64 : 52)}" text-anchor="middle" fill="var(--accent)" font-size="11" font-weight="700">${VTN[sg.vt]}</text>`;
      prev = s.out; x = s.out + gap;
    }
    const W = x - gap + 12;
    return `<div class="schw"><svg viewBox="0 0 ${W} 124" style="min-width:${Math.round(W * 0.82)}px;max-width:${Math.round(W * 1.05)}px" role="img" aria-label="Schematic of ${GK.esc(p.n)}">${g}</svg></div>`;
  }

  function bar(rowsFor) {
    // timeline of the worst setup corner for each path
    return L.paths.map(p => {
      const rs = rowsFor.filter(r => r.p === p);
      const setupRow = rs.filter(r => r.s !== null).sort((a, b) => a.s - b.s)[0];
      const holdRow = rs.filter(r => r.h !== null).sort((a, b) => a.h - b.h)[0];
      const R = setupRow || holdRow; const tm = R.tm;
      const span = Math.max(tm.arr, setupRow ? tm.req : tm.holdReq, 0.1) * 1.06;
      const segs = tm.segs.map(s => `<div class="seg ${s.kind}" style="flex:${Math.max(s.d, 0.001)}" title="${GK.esc(s.n)} ${s.d.toFixed(3)} ns"><span>${GK.esc(s.n)}</span></div>`).join('');
      const fill = (tm.arr / span) * 100;
      const reqPct = ((setupRow ? tm.req : tm.holdReq) / span) * 100;
      const sTxt = setupRow ? `<span class="chip ${setupRow.s < 0 ? 'bad' : 'ok'}">setup ${fmt(setupRow.s)} ns <small>${setupRow.cor.n}</small></span>` : '';
      const hTxt = holdRow ? `<span class="chip ${holdRow.h < 0 ? 'bad' : 'ok'}">hold ${fmt(holdRow.h)} ns <small>${holdRow.cor.n}</small></span>` : '';
      return `<div class="pth"><div class="row" style="justify-content:space-between"><b>${GK.esc(p.n)}</b><span class="row">${sTxt}${hTxt}</span></div>
        ${schematic(p, tm)}
        <div class="track"><div class="segs" style="width:${fill}%">${segs}</div><div class="req" style="left:${reqPct}%"><i style="transform:translateX(${reqPct > 75 ? -100 : -50}%)">${setupRow ? 'required' : 'hold limit'} ${(setupRow ? tm.req : tm.holdReq).toFixed(2)}</i></div></div>
        <div class="mute" style="font-size:13px">arrival ${tm.arr.toFixed(2)} ns${setupRow ? ` · required ${tm.req.toFixed(2)} ns (${setupRow.cor.n})` : ''}</div></div>`;
    }).join('');
  }
  function cellRows() {
    const used = new Set(); L.paths.forEach(p => p.stages.forEach(s => typeof s === 'string' && used.add(s)));
    return [...used].map(id => {
      const c = st.cells[id]; if (c.lock && !c.vtOnly) return '';
      const isF = c.type === 'DFF';
      const d = cellDelay(id, 1);
      const btns = [];
      if (!isF && !c.removed && (L.actions || []).includes('size')) btns.push(`<button class="btn sm ghost" data-a="dn" data-c="${id}" ${(c.size || 1) <= 1 ? 'disabled' : ''}>− size</button><button class="btn sm ghost" data-a="up" data-c="${id}" ${(c.size || 1) >= 4 ? 'disabled' : ''}>+ size</button>`);
      if (!c.removed && (L.actions || []).includes('vt') && (!isF || c.vtOnly)) btns.push(`<button class="btn sm ghost" data-a="vt" data-c="${id}">→ ${VTN[NEXTVT[c.vt || 'S']]}</button>`);
      if (c.buf && (L.actions || []).includes('rmbuf')) btns.push(`<button class="btn sm ghost" data-a="rm" data-c="${id}">${c.removed ? 'Put back' : 'Remove buffer'}</button>`);
      return `<tr><td><b>${GK.esc(c.name || id)}</b> <span class="mute">${GK.esc(c.type)}${isF ? '' : '_X' + (c.size || 1)}</span></td><td><span class="chip">${VTN[c.vt || 'S']}</span></td><td class="r num">${c.removed ? 'removed' : d.toFixed(2)}</td><td class="r"><div class="row" style="justify-content:flex-end">${btns.join('')}</div></td></tr>`;
    }).join('');
  }
  function slotRows() {
    const s = Object.keys(st.slots).map(k => `<tr><td><b>${GK.esc(L.slots[k].name)}</b><div class="mute" style="font-size:13px">${GK.esc(L.slots[k].note || '')}</div></td><td>${st.slots[k].map(x => `<span class="chip">${x}</span>`).join(' ') || '<span class="mute">empty</span>'}</td><td class="r"><div class="row" style="justify-content:flex-end">${Object.keys(DLY).map(x => `<button class="btn sm ghost" data-a="dly" data-s="${k}" data-x="${x}">+${x}</button>`).join('')}<button class="btn sm ghost" data-a="dlyrm" data-s="${k}" ${st.slots[k].length ? '' : 'disabled'}>−</button></div></td></tr>`).join('');
    const w = Object.keys(st.wires).map(k => `<tr><td><b>${GK.esc(L.wires[k].name)}</b></td><td><span class="chip">${st.wires[k].buffered ? 'buffered' : st.wires[k].d.toFixed(2) + ' ns'}</span></td><td class="r"><button class="btn sm ghost" data-a="wire" data-w="${k}">${st.wires[k].buffered ? 'Remove buffer' : 'Insert buffer'}</button></td></tr>`).join('');
    return s + w;
  }
  function render() {
    const E = evaluate(), B = L.budget || {};
    const lim = (v, m, u = '') => m == null ? `${v}${u}` : `${v}${u} / ${m}${u}`;
    const outOfMoves = B.moves != null && E.b.moves >= B.moves && !E.ok;
    root.innerHTML = `
      <div class="grid2">
        <div class="stack">
          <div class="panel"><h2>Paths</h2>${bar(E.rows)}</div>
          <div class="panel"><h2>Slack by corner</h2><div class="tblw"><table class="t"><tr><th>Path</th><th>Corner</th><th class="r">Setup</th><th class="r">Hold</th></tr>
            ${E.rows.map(r => `<tr><td>${GK.esc(r.p.n)}</td><td>${GK.esc(r.cor.n)}</td><td class="r num ${r.s === null ? 'mute' : r.s < 0 ? 'bad' : 'ok'}">${r.s === null ? '—' : fmt(r.s)}</td><td class="r num ${r.h === null ? 'mute' : r.h < 0 ? 'bad' : 'ok'}">${r.h === null ? '—' : fmt(r.h)}</td></tr>`).join('')}</table></div></div>
        </div>
        <div class="stack">
          <div class="panel"><div class="meter">
            <div><small>Moves</small><output class="${B.moves != null && E.b.moves > B.moves ? 'bad' : ''}">${lim(E.b.moves, B.moves)}</output></div>
            <div><small>Area</small><output class="${E.over.includes('area') ? 'bad' : ''}">${lim(E.b.area.toFixed(1), B.area != null ? B.area.toFixed(1) : null)}</output></div>
            <div><small>Leakage</small><output class="${E.over.includes('leakage') ? 'bad' : ''}">${lim(E.b.leak, B.leak)}</output></div></div>
            <div class="row" style="margin-top:10px"><button class="btn sm ghost" data-a="undo" ${hist.length ? '' : 'disabled'}>Undo</button><button class="btn sm ghost" data-a="reset">Reset level</button></div>
            <div class="msg ${E.ok ? 'ok' : outOfMoves || E.over.length ? 'bad' : ''}" style="margin-top:10px" role="status">${E.ok ? 'Timing clean and within budget. Level complete!' : E.over.length ? 'Over budget: ' + E.over.join(', ') + '. Undo a move.' : outOfMoves ? 'Out of moves. Undo or reset.' : E.timingOk ? 'Timing is clean.' : 'Violations remain. Pick your next ECO.'}</div></div>
          ${cellRows() ? `<div class="panel"><h2>Cells</h2><div class="tblw"><table class="t"><tr><th>Cell</th><th>Vt</th><th class="r">Delay</th><th class="r">ECO</th></tr>${cellRows()}</table></div></div>` : ''}
          ${slotRows() ? `<div class="panel"><h2>Delay cells and wires</h2><div class="tblw"><table class="t">${slotRows()}</table></div><p class="mute" style="font-size:13px;margin:8px 0 0">DLY1 0.04 ns (area 2) · DLY2 0.08 ns (area 3) · DLY4 0.15 ns (area 5), at the typical corner.</p></div>` : ''}
        </div></div>`;
    root.querySelectorAll('[data-a]').forEach(b => b.onclick = () => {
      const a = b.dataset.a, c = st.cells[b.dataset.c];
      if (a === 'undo') return undo();
      if (a === 'reset') return start(L, root, cb);
      if (B.moves != null && st.moves >= B.moves) return;
      if (a === 'up') act(() => c.size = Math.min(4, (c.size || 1) * 2));
      if (a === 'dn') act(() => c.size = Math.max(1, (c.size || 1) / 2));
      if (a === 'vt') act(() => c.vt = NEXTVT[c.vt || 'S']);
      if (a === 'rm') act(() => c.removed = !c.removed);
      if (a === 'dly') act(() => st.slots[b.dataset.s].push(b.dataset.x));
      if (a === 'dlyrm') act(() => st.slots[b.dataset.s].pop());
      if (a === 'wire') act(() => { const w = st.wires[b.dataset.w]; w.buffered = !w.buffered; });
    });
    cb && cb(E);
  }
  function start(level, el, onEval) {
    L = level; root = el; cb = onEval; hist = [];
    st = { cells: JSON.parse(JSON.stringify(L.cells)), slots: {}, wires: {}, moves: 0 };
    for (const k in (L.slots || {})) st.slots[k] = [...(L.slots[k].init || [])];
    for (const k in (L.wires || {})) st.wires[k] = { d: L.wires[k].d, bufd: L.wires[k].bufd, buffered: false };
    render();
  }
  return { start, evaluate: () => evaluate(), state: () => st };
})();
