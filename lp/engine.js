// vlsideepdive Low Power lab engine: a small UPF reader, a static low-power checker,
// a power-aware simulation model generator (for Icarus Verilog), a toggle-based power
// estimator and the PPA explorer models. Works in the browser (window.LPE) and in Node.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.LPE = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // ------------------------------------------------------------------------------------------
  // Tcl-style tokenizer for UPF
  // ------------------------------------------------------------------------------------------
  function tclWords(src) {
    const cmds = [];
    let i = 0, line = 1;
    const n = src.length;
    let words = [], startLine = 1;
    const flush = () => { if (words.length) cmds.push({ words, line: startLine }); words = []; };
    while (i < n) {
      const c = src[i];
      if (c === "\\" && src[i + 1] === "\n") { i += 2; line++; continue; }
      if (c === "\n" || c === ";") { if (c === "\n") line++; i++; flush(); continue; }
      if (c === " " || c === "\t" || c === "\r") { i++; continue; }
      if (c === "#" && !words.length) { while (i < n && src[i] !== "\n") i++; continue; }
      if (!words.length) startLine = line;
      if (c === "{") {
        let d = 1, j = i + 1;
        while (j < n && d) { if (src[j] === "{") d++; else if (src[j] === "}") d--; if (src[j] === "\n") line++; j++; }
        words.push({ t: src.slice(i + 1, j - 1), b: true }); i = j; continue;
      }
      if (c === '"') {
        let j = i + 1; while (j < n && src[j] !== '"') { if (src[j] === "\n") line++; j++; }
        words.push({ t: src.slice(i + 1, j), b: true }); i = j + 1; continue;
      }
      let j = i, d = 0;
      while (j < n) {
        const ch = src[j];
        if (ch === "[") d++; else if (ch === "]") d--;
        if (!d && (ch === " " || ch === "\t" || ch === "\n" || ch === ";" || ch === "\r")) break;
        if (ch === "\\" && src[j + 1] === "\n") break;
        j++;
      }
      words.push({ t: src.slice(i, j), b: false }); i = j;
    }
    flush();
    return cmds;
  }
  // [get_ports a] / [get_nets b] / [get_cells x] -> the object names
  function objNames(t) {
    t = t.trim();
    const m = /^\[\s*get_\w+\s+(.*)\]$/.exec(t);
    if (m) t = m[1].replace(/^\{|\}$/g, "");
    return t.split(/\s+/).filter(Boolean);
  }
  function list(t) { return (t || "").replace(/[{}]/g, " ").split(/\s+/).filter(Boolean); }

  const UPF_CMDS = {
    create_power_domain: ["elements", "include_scope", "supply"],
    create_supply_net: ["domain", "reuse"],
    create_supply_port: ["domain", "direction"],
    connect_supply_net: ["ports"],
    set_domain_supply_net: ["primary_power_net", "primary_ground_net"],
    create_power_switch: ["domain", "input_supply_port", "output_supply_port", "control_port", "on_state", "off_state", "ack_port", "ack_delay"],
    add_port_state: ["state"],
    create_pst: ["supplies"],
    add_pst_state: ["pst", "state"],
    set_isolation: ["domain", "elements", "applies_to", "clamp_value", "isolation_power_net", "isolation_ground_net", "isolation_signal", "isolation_sense", "location", "source", "sink", "no_isolation"],
    set_isolation_control: ["domain", "isolation_signal", "isolation_sense", "location"],
    set_level_shifter: ["domain", "elements", "applies_to", "rule", "location", "input_supply_net", "output_supply_net", "no_shift", "threshold"],
    set_retention: ["domain", "elements", "retention_power_net", "retention_ground_net", "save_signal", "restore_signal"],
    set_retention_control: ["domain", "save_signal", "restore_signal"],
    set_scope: [], load_upf: ["scope"], upf_version: [], set_design_top: [],
    map_isolation_cell: ["domain", "lib_cells"], map_level_shifter_cell: ["domain", "lib_cells"], map_retention_cell: ["domain", "lib_cells", "lib_cell_type"],
    use_interface_cell: ["domain", "strategy", "lib_cells"], create_logic_port: ["direction"], create_logic_net: [], connect_logic_net: ["ports"],
    associate_supply_set: ["handle"], create_supply_set: ["function"], set_port_attributes: ["ports", "clamp_value", "receiver_supply", "driver_supply"],
  };
  const FLAG_ONLY = new Set(["include_scope", "no_isolation", "no_shift"]);
  const MULTI = new Set(["state"]);

  function parseUPF(src) {
    const out = { cmds: [], errors: [] };
    for (const { words, line } of tclWords(src)) {
      const name = words[0].t;
      if (!UPF_CMDS[name]) { out.errors.push({ line, msg: `unknown or unsupported command "${name}"` }); continue; }
      const allowed = UPF_CMDS[name];
      const c = { cmd: name, line, pos: [], opt: {} };
      for (let k = 1; k < words.length; k++) {
        const w = words[k];
        if (!w.b && /^-[a-z_]+$/.test(w.t)) {
          const o = w.t.slice(1);
          if (!allowed.includes(o)) { out.errors.push({ line, msg: `${name}: option -${o} is not supported in this lab` }); if (!FLAG_ONLY.has(o) && words[k + 1] && !/^-[a-z_]/.test(words[k + 1].t)) k++; continue; }
          if (FLAG_ONLY.has(o)) { c.opt[o] = true; continue; }
          const v = words[k + 1]; k++;
          if (!v) { out.errors.push({ line, msg: `${name}: -${o} needs a value` }); continue; }
          if (MULTI.has(o)) (c.opt[o] = c.opt[o] || []).push(v.t); else c.opt[o] = v.t;
        } else c.pos.push(w.t);
      }
      out.cmds.push(c);
    }
    return out;
  }

  // ------------------------------------------------------------------------------------------
  // Verilog-lite reader (enough for the lab designs: ANSI ports, declarations, always blocks,
  // continuous assigns, named-port instances, // lp: pragmas)
  // ------------------------------------------------------------------------------------------
  function stripComments(src) {
    // keep length and newlines (so offsets stay valid); collect lp pragmas by line
    const pr = {};
    let out = "", i = 0, line = 1;
    while (i < src.length) {
      if (src[i] === "/" && src[i + 1] === "/") {
        let j = i; while (j < src.length && src[j] !== "\n") j++;
        const body = src.slice(i + 2, j), m = /\blp:\s*(.*)$/.exec(body);
        if (m) pr[line] = (pr[line] ? pr[line] + " " : "") + m[1].trim();
        out += " ".repeat(j - i); i = j; continue;
      }
      if (src[i] === "/" && src[i + 1] === "*") {
        let j = i + 2; while (j < src.length && !(src[j] === "*" && src[j + 1] === "/")) j++;
        const seg = src.slice(i, j + 2); out += seg.replace(/[^\n]/g, " "); line += (seg.match(/\n/g) || []).length; i = j + 2; continue;
      }
      if (src[i] === '"') { let j = i + 1; while (j < src.length && src[j] !== '"') j++; out += src.slice(i, j + 1); i = j + 1; continue; }
      if (src[i] === "\n") line++;
      out += src[i]; i++;
    }
    return { text: out, pragmas: pr };
  }
  function pragmaMap(s) { // "off_value=1 retain cap=4" -> {off_value:"1", retain:true, cap:"4"}
    const o = {}; if (!s) return o;
    for (const t of s.split(/[\s,;]+/)) { if (!t) continue; const m = /^([\w-]+)=(.*)$/.exec(t); if (m) o[m[1]] = m[2]; else o[t] = true; }
    return o;
  }
  function widthOf(rng) {
    if (!rng) return 1;
    const m = /\[\s*(\d+)\s*:\s*(\d+)\s*\]/.exec(rng);
    return m ? Math.abs(+m[1] - +m[2]) + 1 : 1;
  }
  function lineAt(text, off) { let l = 1; for (let i = 0; i < off; i++) if (text.charCodeAt(i) === 10) l++; return l; }

  const KW = new Set(["module", "endmodule", "input", "output", "inout", "wire", "reg", "logic", "assign", "always", "always_ff", "always_comb", "always_latch", "initial", "begin", "end", "if", "else", "case", "endcase", "for", "integer", "parameter", "localparam", "function", "endfunction", "task", "endtask", "generate", "endgenerate", "genvar", "default", "posedge", "negedge", "or", "and", "not", "buf", "real", "time", "forever", "repeat", "while", "fork", "join", "casez", "casex", "signed", "unsigned", "bit", "int", "byte"]);

  function parseVerilog(files) {
    const mods = {};
    for (const [fname, src] of Object.entries(files)) {
      if (!/\.(s?v)$/i.test(fname)) continue;
      const { text, pragmas } = stripComments(src);
      const re = /\bmodule\s+(\w+)\s*(#\s*\([\s\S]*?\)\s*)?\(([\s\S]*?)\)\s*;([\s\S]*?)\bendmodule\b/g;
      let m;
      while ((m = re.exec(text))) {
        const name = m[1], headOff = m.index + m[0].indexOf("(", m[0].indexOf(name) + name.length + (m[2] ? m[2].length : 0));
        const mod = { name, file: fname, src, text, start: m.index, end: m.index + m[0].length, ports: {}, portOrder: [], decl: {}, regs: {}, always: [], assigns: [], insts: [], pragmas: {}, bodyOff: m.index + m[0].length - m[4].length - "endmodule".length, attrs: {} };
        // ports (ANSI)
        const hdr = m[3], hdrOff = m.index + m[0].indexOf(m[3], m[0].indexOf("("));
        let dir = null, kind = "wire", rng = "";
        const pre = /(input|output|inout)?\s*(wire|reg|logic)?\s*(signed\s+)?(\[[^\]]*\])?\s*(\w+)\s*(,|$)/g;
        let pm; let off = 0;
        for (const part of hdr.split(",")) {
          const pp = part.trim();
          const lead = part.length - part.replace(/^\s+/, "").length;
          const ln = lineAt(text, hdrOff + off + lead); off += part.length + 1;
          if (!pp) continue;
          const q = /^(input|output|inout)?\s*(wire|reg|logic)?\s*(signed\s+)?(\[[^\]]*\])?\s*(\w+)$/.exec(pp);
          if (!q) continue;
          if (q[1]) { dir = q[1]; kind = q[2] || "wire"; rng = q[4] || ""; } else if (q[2]) { kind = q[2]; rng = q[4] || ""; } else if (q[4]) rng = q[4];
          const nm = q[5];
          mod.ports[nm] = { dir, width: widthOf(rng), kind, line: ln, pragma: pragmaMap(pragmas[ln]) };
          mod.portOrder.push(nm);
          if (kind === "reg") mod.regs[nm] = { width: widthOf(rng), line: ln, pragma: pragmaMap(pragmas[ln]) };
        }
        void pre; void pm;
        const body = m[4], bOff = m.index + m[0].length - "endmodule".length - body.length;
        // declarations
        const dre = /\b(wire|reg|logic|input|output)\s+(signed\s+)?(\[[^\]]*\])?\s*([^;=]+?)\s*(=[^;]*)?;/g;
        let d;
        while ((d = dre.exec(body))) {
          const ln = lineAt(text, bOff + d.index);
          for (const nmRaw of d[4].split(",")) {
            const nm = nmRaw.trim().split(/\s|\[/)[0]; if (!/^\w+$/.test(nm) || KW.has(nm)) continue;
            const info = { width: widthOf(d[3]), kind: d[1], line: ln, pragma: pragmaMap(pragmas[ln]) };
            if (d[1] === "input" || d[1] === "output") { mod.ports[nm] = Object.assign({ dir: d[1] }, info); if (!mod.portOrder.includes(nm)) mod.portOrder.push(nm); }
            else mod.decl[nm] = info;
            if (d[1] === "reg" || d[1] === "logic") mod.regs[nm] = info;
            if (d[5] && d[1] === "wire") mod.assigns.push({ lhs: nm, rhs: d[5].slice(1).trim(), line: ln });
          }
        }
        // always blocks: clock + assigned regs
        const are = /\balways(?:_ff)?\s*@\s*\(([^)]*)\)/g;
        let a;
        while ((a = are.exec(body))) {
          // find block extent: from here to next 'always'/'assign'/'endmodule' or instance start
          const from = a.index + a[0].length;
          let to = body.length;
          const nxt = /\b(always|always_ff|always_comb|assign|initial|endmodule)\b/g; nxt.lastIndex = from;
          const nn = nxt.exec(body); if (nn) to = nn.index;
          const blk = body.slice(from, to);
          const sens = a[1];
          const ck = /posedge\s+(\w+)/.exec(sens);
          const lhs = new Set();
          const lre = /(\w+)\s*(\[[^\]]*\])?\s*<?=(?!=)/g; let l;
          while ((l = lre.exec(blk))) { if (!KW.has(l[1]) && mod.regs[l[1]]) lhs.add(l[1]); }
          mod.always.push({ clock: ck ? ck[1] : null, seq: !!ck, regs: [...lhs], line: lineAt(text, bOff + a.index) });
        }
        // continuous assigns
        const asre = /\bassign\s+(\w+)\s*(\[[^\]]*\])?\s*=\s*([^;]+);/g; let as;
        while ((as = asre.exec(body))) mod.assigns.push({ lhs: as[1], rhs: as[3].trim(), line: lineAt(text, bOff + as.index), off: bOff + as.index, len: as[0].length });
        // instances:  type [#(...)] name ( .p(expr), ... );
        const ire = /(?:\(\*\s*([^*]*?)\s*\*\)\s*)?\b(\w+)\s*(#\s*\((?:[^()]|\([^()]*\))*\)\s*)?(\w+)\s*\(\s*(\.[\s\S]*?)\)\s*;/g; let it;
        while ((it = ire.exec(body))) {
          const type = it[2], iname = it[4];
          if (KW.has(type) || KW.has(iname)) continue;
          const conns = {}; const connOff = bOff + it.index + it[0].indexOf(it[5]);
          const cre = /\.(\w+)\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)/g; let cc;
          while ((cc = cre.exec(it[5]))) conns[cc[1]] = { expr: cc[2].trim(), off: connOff + cc.index + cc[0].indexOf("(") + 1, len: cc[2].length };
          const attrs = {};
          if (it[1]) for (const kv of it[1].split(",")) { const q = /(\w+)\s*=\s*"?([^"]*)"?/.exec(kv.trim()); if (q) attrs[q[1]] = q[2]; }
          mod.insts.push({ type, name: iname, conns, line: lineAt(text, bOff + it.index), attrs, params: it[3] || "" });
        }
        mods[name] = mod;
      }
    }
    return mods;
  }
  const idsIn = (expr) => (expr.match(/[A-Za-z_]\w*/g) || []).filter((w) => !KW.has(w) && !/^\d/.test(w));
  const baseName = (expr) => { const m = /^\s*([A-Za-z_]\w*)\s*(\[[^\]]*\])?\s*$/.exec(expr); return m ? m[1] : null; };

  // ------------------------------------------------------------------------------------------
  // Power intent model
  // ------------------------------------------------------------------------------------------
  const LP_CELLS = { ISO_LO: { kind: "iso", clamp: "0" }, ISO_HI: { kind: "iso", clamp: "1" }, LS_LH: { kind: "ls" }, LS_HL: { kind: "ls" }, ELS_LO: { kind: "els", clamp: "0" }, ELS_HI: { kind: "els", clamp: "1" }, AON_BUF: { kind: "aonbuf" } };

  function buildModel(files, opts = {}) {
    const errors = [];
    const upfName = Object.keys(files).find((f) => /\.upf$/i.test(f));
    const mods = parseVerilog(files);
    if (!upfName) return { fatal: "no .upf file in this lab" };
    const upf = parseUPF(files[upfName]);
    for (const e of upf.errors) errors.push({ sev: "error", code: "UPF_SYNTAX", msg: `${upfName}:${e.line}: ${e.msg}` });
    const topName = opts.top || (mods.top ? "top" : Object.keys(mods).find((k) => !Object.values(mods).some((m) => m.insts.some((i) => i.type === k)) && k !== "tb"));
    const top = mods[topName];
    if (!top) return { fatal: `top module "${opts.top || "top"}" not found`, errors };
    const M = { files, mods, top, topName, upf, upfName, errors, domains: {}, instDom: {}, supplies: {}, pst: [], switches: [], iso: [], ls: [], ret: [], retCtrl: {}, isoCtrl: {} };
    const loc = (c) => `${upfName}:${c.line}`;
    for (const c of upf.cmds) {
      const o = c.opt, nm = c.pos[0];
      switch (c.cmd) {
        case "create_power_domain": {
          const els = list(o.elements);
          M.domains[nm] = { name: nm, elements: els, scope: !!o.include_scope || els.includes("."), pnet: null, line: c.line };
          for (const e of els) if (e !== ".") {
            if (!top.insts.find((i) => i.name === e)) errors.push({ sev: "error", code: "UPF_ELEMENT", msg: `${loc(c)}: domain ${nm}: no instance "${e}" in ${topName}` });
            else if (M.instDom[e]) errors.push({ sev: "error", code: "UPF_ELEMENT", msg: `${loc(c)}: instance ${e} is already in domain ${M.instDom[e]}` });
            else M.instDom[e] = nm;
          }
          break;
        }
        case "set_domain_supply_net":
          if (!M.domains[nm]) errors.push({ sev: "error", code: "UPF_REF", msg: `${loc(c)}: unknown domain ${nm}` });
          else M.domains[nm].pnet = o.primary_power_net;
          break;
        case "create_supply_net": case "create_supply_port":
          M.supplies[nm] = M.supplies[nm] || { name: nm, states: {} }; break;
        case "add_port_state": {
          const s = (M.supplies[nm] = M.supplies[nm] || { name: nm, states: {} });
          for (const st of o.state || []) { const p = list(st); if (p.length >= 2) s.states[p[0]] = /^off$/i.test(p[1]) ? null : +p[1]; }
          break;
        }
        case "create_pst": M.pstSupplies = list(o.supplies); break;
        case "add_pst_state": {
          const vals = list((o.state || [])[0]);
          M.pst.push({ name: nm, vals, line: c.line });
          break;
        }
        case "create_power_switch": {
          const inp = list(o.input_supply_port), outp = list(o.output_supply_port), ctl = list(o.control_port), on = (o.on_state || "").trim();
          const sw = { name: nm, domain: o.domain, in: inp[1] || inp[0], out: outp[1] || outp[0], ctrl: ctl[1] || ctl[0], line: c.line, onExpr: on };
          const oe = /\{?\s*\w+\s+\w+\s+\{?\s*(!?)\s*(\w+)\s*\}?\s*\}?/.exec(on) || /(!?)\s*(\w+)\s*$/.exec(on);
          sw.activeLow = !!(oe && oe[1] === "!");
          M.switches.push(sw);
          break;
        }
        case "set_isolation": {
          if (o.no_isolation) { M.iso.push({ name: nm, domain: o.domain, none: true, elements: list(o.elements), line: c.line }); break; }
          M.iso.push({ name: nm, domain: o.domain, elements: list(o.elements), applies: o.applies_to || "outputs", clamp: o.clamp_value != null ? String(o.clamp_value) : "0", pnet: o.isolation_power_net || null, signal: o.isolation_signal ? objNames(o.isolation_signal)[0] : null, sense: o.isolation_sense || "high", location: o.location || "self", line: c.line });
          break;
        }
        case "set_isolation_control": {
          const s = M.iso.filter((i) => i.name === nm && i.domain === o.domain);
          if (!s.length) errors.push({ sev: "error", code: "UPF_REF", msg: `${loc(c)}: set_isolation_control ${nm}: no set_isolation ${nm} -domain ${o.domain}` });
          for (const i of s) { i.signal = objNames(o.isolation_signal || "")[0] || null; i.sense = o.isolation_sense || "high"; if (o.location) i.location = o.location; }
          break;
        }
        case "set_level_shifter":
          M.ls.push({ name: nm, domain: o.domain, elements: list(o.elements), applies: o.applies_to || "both", rule: o.rule || "both", location: o.location || "self", none: !!o.no_shift, line: c.line });
          break;
        case "set_retention":
          M.ret.push({ name: nm, domain: o.domain, elements: list(o.elements), pnet: o.retention_power_net || null, save: o.save_signal ? list(o.save_signal) : null, restore: o.restore_signal ? list(o.restore_signal) : null, line: c.line });
          break;
        case "set_retention_control": {
          const r = M.ret.find((x) => x.name === nm && x.domain === o.domain);
          if (!r) errors.push({ sev: "error", code: "UPF_REF", msg: `${loc(c)}: set_retention_control ${nm}: no set_retention ${nm} -domain ${o.domain}` });
          else { r.save = list(o.save_signal); r.restore = list(o.restore_signal); }
          break;
        }
        default: break;
      }
    }
    // checks on references
    for (const s of [...M.iso, ...M.ls, ...M.ret]) if (s.domain && !M.domains[s.domain]) errors.push({ sev: "error", code: "UPF_REF", msg: `${upfName}:${s.line}: strategy ${s.name}: unknown domain ${s.domain}` });
    const scopeDom = Object.values(M.domains).find((d) => d.scope);
    M.topDom = scopeDom ? scopeDom.name : null;
    if (!M.topDom) errors.push({ sev: "error", code: "UPF_TOP", msg: `${upfName}: no domain includes the top scope (use -include_scope or -elements {.})` });
    for (const i of top.insts) if (!M.instDom[i.name] && !LP_CELLS[i.type]) M.instDom[i.name] = M.topDom;
    for (const i of top.insts) if (LP_CELLS[i.type]) M.instDom[i.name] = M.topDom;
    for (const d of Object.values(M.domains)) if (!d.pnet) errors.push({ sev: "error", code: "UPF_SUPPLY", msg: `${upfName}:${d.line}: domain ${d.name} has no primary power net (set_domain_supply_net)` });
    // states: per PST state, per supply -> voltage or null (off)
    M.states = M.pst.map((p) => {
      const v = {};
      (M.pstSupplies || []).forEach((s, k) => {
        const sup = M.supplies[s], st = p.vals[k];
        if (!sup) { errors.push({ sev: "error", code: "UPF_PST", msg: `${upfName}: PST supply ${s} has no add_port_state` }); return; }
        if (!(st in sup.states)) { errors.push({ sev: "error", code: "UPF_PST", msg: `${upfName}:${p.line}: state ${p.name}: ${s} has no port state "${st}"` }); return; }
        v[s] = sup.states[st];
      });
      return { name: p.name, v };
    });
    if (!M.states.length) {
      // no PST: every supply in its first state (on)
      const v = {}; for (const s of Object.values(M.supplies)) { const ks = Object.keys(s.states); v[s.name] = ks.length ? s.states[ks[0]] : 1; }
      M.states = [{ name: "(default)", v }];
    }
    M.domV = (d, st) => { const dm = M.domains[d]; if (!dm || !dm.pnet) return 1; const v = st.v[dm.pnet]; return v === undefined ? 1 : v; };
    M.netV = (net, st) => { const v = st.v[net]; return v === undefined ? 1 : v; };
    M.switchable = (d) => M.states.some((st) => M.domV(d, st) === null);
    // connectivity of the top module
    buildNets(M);
    return M;
  }

  function buildNets(M) {
    const top = M.top, nets = {};
    const net = (n) => (nets[n] = nets[n] || { name: n, drivers: [], loads: [], width: (top.decl[n] || top.ports[n] || {}).width || 1 });
    for (const [p, info] of Object.entries(top.ports)) {
      if (info.dir === "input") net(p).drivers.push({ kind: "port", name: p, dom: M.topDom });
      else if (info.dir === "output") net(p).loads.push({ kind: "port", name: p, dom: M.topDom });
    }
    for (const a of top.assigns) {
      net(a.lhs).drivers.push({ kind: "assign", name: a.lhs, dom: M.topDom, rhs: a.rhs, line: a.line });
      for (const id of idsIn(a.rhs)) if (top.decl[id] || top.ports[id]) net(id).loads.push({ kind: "assign", name: a.lhs, dom: M.topDom, line: a.line });
    }
    for (const al of top.always) { /* top-level flops: treated as top-domain loads/drivers through regs */
      for (const r of al.regs) net(r).drivers.push({ kind: "reg", name: r, dom: M.topDom });
    }
    for (const i of top.insts) {
      const mod = M.mods[i.type], cell = LP_CELLS[i.type];
      for (const [p, c] of Object.entries(i.conns)) {
        let dir;
        if (cell) dir = /^(Y|Z|Q|OUT)$/i.test(p) ? "output" : "input";
        else if (mod && mod.ports[p]) dir = mod.ports[p].dir;
        else { M.errors.push({ sev: "error", code: "RTL_PORT", msg: `${top.file}:${i.line}: ${i.name}: ${i.type} has no port ${p}` }); continue; }
        const ends = { kind: cell ? "cell" : "inst", inst: i.name, type: i.type, port: p, dom: M.instDom[i.name], expr: c.expr, conn: c, cell, attrs: i.attrs, line: i.line };
        if (dir === "output") { const b = baseName(c.expr); if (b) net(b).drivers.push(ends); }
        else for (const id of idsIn(c.expr)) if (top.decl[id] || top.ports[id] || nets[id]) net(id).loads.push(Object.assign({ exprIds: idsIn(c.expr) }, ends));
      }
    }
    M.nets = nets;
  }
  const endName = (e) => (e.kind === "inst" || e.kind === "cell" ? `${e.inst}.${e.port}` : e.kind === "port" ? `port ${e.name}` : `assign ${e.name}`);
  function driverDomain(M, sig) {
    const n = M.nets[sig];
    if (!n) return { dom: null, why: `no net "${sig}" in ${M.topName}` };
    if (!n.drivers.length) return { dom: null, why: `net "${sig}" has no driver` };
    const d = n.drivers[0];
    return { dom: d.dom, end: d };
  }
  const onIn = (M, dom, st) => M.domV(dom, st) !== null;

  // ------------------------------------------------------------------------------------------
  // Static low-power checks
  // ------------------------------------------------------------------------------------------
  function matchEl(list, inst, port) { if (!list || !list.length) return true; return list.some((e) => e === `${inst}/${port}` || e === port || e === inst || e === `${inst}.${port}`); }

  function staticCheck(files, opts = {}) {
    const M = buildModel(files, opts);
    if (M.fatal) return { findings: [{ sev: "error", code: "SETUP", msg: M.fatal }], M, report: "Error: " + M.fatal };
    const F = M.errors.slice();
    const add = (sev, code, msg) => F.push({ sev, code, msg });
    const crossings = [];
    // 1. crossings (follow through LP cells for netlist mode)
    const cellsOnPath = (load) => {
      // starting at a load that is an LP cell: walk forward through cells to real sinks
      const res = [];
      const walk = (ld, cells) => {
        if (ld.kind !== "cell") { res.push({ sink: ld, cells }); return; }
        const inst = M.top.insts.find((i) => i.name === ld.inst);
        const outPort = Object.keys(inst.conns).find((p) => /^(Y|Z|Q|OUT)$/i.test(p));
        if (!outPort) { res.push({ sink: ld, cells }); return; }
        if (!/^(A|D|I|IN)$/i.test(ld.port)) return; // enable pins etc. are not the data path
        const on = baseName(inst.conns[outPort].expr); const n = M.nets[on];
        if (!n || !n.loads.length) { res.push({ sink: { kind: "dangling", name: on, dom: M.topDom }, cells: cells.concat([inst]) }); return; }
        for (const l2 of n.loads) walk(l2, cells.concat([inst]));
      };
      walk(load, []);
      return res;
    };
    for (const n of Object.values(M.nets)) {
      for (const drv of n.drivers) {
        if (drv.kind === "cell") continue;
        for (const ld of n.loads) {
          for (const { sink, cells } of cellsOnPath(ld)) {
            if (sink.kind === "dangling") continue;
            if (!drv.dom || !sink.dom || drv.dom === sink.dom) continue;
            if (sink.kind === "inst" && ld.kind === "inst") {
              const sm = M.mods[sink.type]; const sp = sm && sm.ports[sink.port];
              if (sp && /iso_ctrl|pwr_ctrl/.test(Object.keys(sp.pragma).join(" "))) { /* control inputs of the PMU are fine */ }
            }
            crossings.push({ net: n.name, drv, sink, cells, width: n.width });
          }
        }
      }
    }
    M.crossings = crossings;
    // helper: strategies
    const isoFor = (x) => {
      const s1 = M.iso.filter((s) => s.domain === x.drv.dom && !s.none && (s.applies === "outputs" || s.applies === "both") && x.drv.kind === "inst" && matchEl(s.elements, x.drv.inst, x.drv.port));
      const s2 = M.iso.filter((s) => s.domain === x.sink.dom && !s.none && (s.applies === "inputs" || s.applies === "both") && x.sink.kind === "inst" && matchEl(s.elements, x.sink.inst, x.sink.port));
      return s1.concat(s2);
    };
    const noIso = (x) => M.iso.some((s) => s.none && (s.domain === x.drv.dom || s.domain === x.sink.dom) && (matchEl(s.elements, x.drv.inst, x.drv.port) || matchEl(s.elements, x.sink.inst, x.sink.port)));
    const lsFor = (x) => {
      const a = M.ls.filter((s) => s.domain === x.drv.dom && (s.applies === "outputs" || s.applies === "both") && x.drv.kind === "inst" && matchEl(s.elements, x.drv.inst, x.drv.port));
      const b = M.ls.filter((s) => s.domain === x.sink.dom && (s.applies === "inputs" || s.applies === "both") && x.sink.kind === "inst" && matchEl(s.elements, x.sink.inst, x.sink.port));
      return a.concat(b);
    };
    const offValue = (x) => {
      if (x.sink.kind === "inst") { const sm = M.mods[x.sink.type]; const sp = sm && sm.ports[x.sink.port]; if (sp && sp.pragma.off_value != null) return String(sp.pragma.off_value); }
      if (x.sink.kind === "port") { const pp = M.top.ports[x.sink.name]; if (pp && pp.pragma.off_value != null) return String(pp.pragma.off_value); }
      const tn = M.top.decl[x.net]; if (tn && tn.pragma.off_value != null) return String(tn.pragma.off_value);
      return null;
    };
    const feedthroughOf = (x) => {
      if (x.drv.kind !== "inst") return null;
      const dm = M.mods[x.drv.type]; if (!dm) return null;
      const a = dm.assigns.find((a) => a.lhs === x.drv.port && /^\s*\w+\s*$/.test(a.rhs) && dm.ports[a.rhs.trim()] && dm.ports[a.rhs.trim()].dir === "input");
      if (!a) return null;
      const inst = M.top.insts.find((i) => i.name === x.drv.inst); const c = inst.conns[a.rhs.trim()];
      const src = c && baseName(c.expr);
      const sd = src ? driverDomain(M, src).dom : null;
      return { inPort: a.rhs.trim(), srcNet: src, srcDom: sd };
    };
    const netlistMode = M.top.insts.some((i) => LP_CELLS[i.type]);
    const isoSupply = (s, x) => {
      if (s.pnet) return s.pnet;
      if (s.location === "parent") return (M.domains[M.topDom] || {}).pnet;
      return (M.domains[s.domain] || {}).pnet;
    };
    let nIso = 0, nLs = 0;
    for (const x of crossings) {
      const where = `${endName(x.drv)} (${x.drv.dom}) -> ${endName(x.sink)} (${x.sink.dom}) on net ${x.net}`;
      const needIsoStates = M.states.filter((st) => !onIn(M, x.drv.dom, st) && onIn(M, x.sink.dom, st));
      const bothOn = M.states.filter((st) => onIn(M, x.drv.dom, st) && onIn(M, x.sink.dom, st));
      const lhStates = bothOn.filter((st) => M.domV(x.drv.dom, st) < M.domV(x.sink.dom, st) - 1e-9);
      const hlStates = bothOn.filter((st) => M.domV(x.drv.dom, st) > M.domV(x.sink.dom, st) + 1e-9);
      const ft = needIsoStates.length ? feedthroughOf(x) : null;
      if (ft && ft.srcDom && ft.srcDom !== x.drv.dom && needIsoStates.every((st) => onIn(M, ft.srcDom, st))) {
        add("error", "FEEDTHROUGH", `${where}: ${x.drv.inst}.${x.drv.port} is just ${x.drv.inst}.${ft.inPort} passed through switchable domain ${x.drv.dom}. In ${needIsoStates.map((s) => s.name).join(", ")} the signal from ${ft.srcDom} is lost. Route ${ft.srcNet} around ${x.drv.dom} (or through an always-on buffer) instead of isolating it.`);
        continue;
      }
      // ---- netlist mode: check implemented cells ----
      if (netlistMode) {
        const isoCells = x.cells.filter((c) => LP_CELLS[c.type].kind === "iso" || LP_CELLS[c.type].kind === "els");
        const lsCells = x.cells.filter((c) => LP_CELLS[c.type].kind === "ls" || LP_CELLS[c.type].kind === "els");
        if (needIsoStates.length && !noIso(x)) {
          const strat = isoFor(x)[0];
          if (!isoCells.length) add("error", "NL_ISO_MISSING", `${where}: the UPF needs isolation${strat ? ` (${strat.name}, clamp ${strat.clamp})` : ""} but the netlist has no isolation cell on this path.`);
          else {
            const c = isoCells[0], cl = LP_CELLS[c.type].clamp;
            if (strat && cl !== strat.clamp) add("error", "NL_ISO_CLAMP", `${where}: isolation cell ${c.name} is ${c.type} (clamps to ${cl}) but strategy ${strat.name} says -clamp_value ${strat.clamp}.`);
            const sup = c.attrs.supply, want = strat ? isoSupply(strat, x) : null;
            if (want && sup !== want) add("error", "NL_ISO_SUPPLY", `${where}: isolation cell ${c.name} is powered by ${sup || "(no supply attribute)"} but the UPF puts it on ${want}.`);
            const en = c.conns.EN && baseName(c.conns.EN.expr);
            if (strat && strat.signal && en !== strat.signal) add("error", "NL_ISO_ENABLE", `${where}: isolation cell ${c.name} enable is "${en || "unconnected"}" but the UPF isolation signal is ${strat.signal}.`);
            nIso++;
          }
        }
        if (lhStates.length) {
          if (!lsCells.length) add("error", "NL_LS_MISSING", `${where}: ${M.domV(x.drv.dom, lhStates[0])} V drives ${M.domV(x.sink.dom, lhStates[0])} V in ${lhStates[0].name}: the netlist needs a low-to-high level shifter (LS_LH or ELS_*).`);
          else nLs++;
        }
        continue;
      }
      // ---- RTL + UPF mode ----
      const isos = isoFor(x);
      if (needIsoStates.length && !noIso(x)) {
        if (!isos.length) add("error", "ISO_MISSING", `${where}: ${x.drv.dom} is OFF while ${x.sink.dom} is ON in ${needIsoStates.map((s) => s.name).join(", ")}, and no isolation strategy covers this signal. The receiver sees a floating (X) input.`);
        else {
          const s = isos[0]; nIso++;
          const want = offValue(x);
          if (want != null && want !== s.clamp) add("error", "ISO_CLAMP", `${where}: strategy ${s.name} clamps to ${s.clamp}, but ${endName(x.sink)} needs ${want} while ${x.drv.dom} is off (see the lp: off_value note on that port).`);
          if (!s.signal) add("error", "ISO_CTRL_MISSING", `${where}: strategy ${s.name} has no isolation signal (set_isolation_control).`);
          else {
            const dd = driverDomain(M, s.signal);
            if (!dd.dom) add("error", "ISO_CTRL", `strategy ${s.name}: isolation signal ${s.signal}: ${dd.why}.`);
            else { const bad = needIsoStates.filter((st) => !onIn(M, dd.dom, st)); if (bad.length) add("error", "ISO_CTRL_DOMAIN", `strategy ${s.name}: isolation signal ${s.signal} is driven from ${dd.dom} (${endName(dd.end)}), which is OFF in ${bad.map((b) => b.name).join(", ")}, exactly when isolation must hold. Drive it from an always-on domain.`); }
          }
          const sup = isoSupply(s, x);
          if (sup) { const bad = needIsoStates.filter((st) => M.netV(sup, st) === null); if (bad.length) add("error", "ISO_SUPPLY", `strategy ${s.name}: the isolation cells are powered by ${sup}${s.pnet ? "" : ` (location ${s.location})`}, which is OFF in ${bad.map((b) => b.name).join(", ")}. An unpowered isolation cell cannot clamp. Use -isolation_power_net with an always-on supply, or -location parent.`); }
        }
      } else if (isos.length && !needIsoStates.length && M.states.length > 1) {
        add("warning", "ISO_UNNEEDED", `${where}: strategy ${isos[0].name} isolates a signal whose source is never off while the receiver is on (extra cells, extra delay).`);
      }
      const lss = lsFor(x).filter((s) => !s.none);
      if (lhStates.length) {
        const ok = lss.filter((s) => s.rule === "low_to_high" || s.rule === "both");
        if (!ok.length) add("error", "LS_MISSING", `${where}: in ${lhStates.map((s) => s.name).join(", ")} a ${M.domV(x.drv.dom, lhStates[0])} V signal drives a ${M.domV(x.sink.dom, lhStates[0])} V receiver. Its high level is too low for the receiver: add a low_to_high level shifter.`);
        else nLs++;
      }
      if (hlStates.length && !lhStates.length) {
        if (!lss.length) add("info", "LS_HL", `${where}: ${M.domV(x.drv.dom, hlStates[0])} V drives ${M.domV(x.sink.dom, hlStates[0])} V (high to low). This library's receivers tolerate it; a high_to_low shifter is optional.`);
        else nLs++;
      }
      if (needIsoStates.length && lhStates.length && isos.length && lss.length) {
        const il = isos[0].location, ll = lss[0].location;
        if (il !== ll) add("error", "ISO_LS_LOCATION", `${where}: this crossing needs both isolation and level shifting. Isolation is at "${il}" but the level shifter is at "${ll}", so a segment is either unshifted or unisolated. Put both at the same location so an enable level shifter (ELS) can be used.`);
      }
    }
    // 2. power switches
    for (const sw of M.switches) {
      const dd = sw.ctrl ? driverDomain(M, sw.ctrl) : { dom: null, why: "no control port" };
      if (!dd.dom) add("error", "SW_CTRL", `power switch ${sw.name}: control ${sw.ctrl}: ${dd.why}.`);
      else {
        const bad = M.states.filter((st) => !onIn(M, dd.dom, st));
        if (bad.length) add("error", "SW_CTRL_DOMAIN", `power switch ${sw.name}: control ${sw.ctrl} is driven from ${dd.dom} (${endName(dd.end)}), which is OFF in ${bad.map((b) => b.name).join(", ")}. Nothing could ever switch ${sw.domain} back on. Drive it from an always-on domain.`);
      }
      for (const st of M.states) {
        if (M.netV(sw.out, st) !== null && M.netV(sw.in, st) === null) add("error", "PST_ILLEGAL", `PST state ${st.name}: ${sw.out} is ON but its switch input ${sw.in} is OFF. This state cannot exist.`);
        if (M.netV(sw.out, st) !== null && dd.dom && !onIn(M, dd.dom, st)) add("error", "PST_ILLEGAL", `PST state ${st.name}: ${sw.out} is ON but the switch control comes from ${dd.dom}, which is OFF.`);
      }
    }
    // state-dependency pragmas: // lp: needs=PD_X on an instance port of the PMU etc.
    for (const i of M.top.insts) {
      const mod = M.mods[i.type]; if (!mod) continue;
      for (const [pn, p] of Object.entries(mod.ports)) if (p.pragma.needs) {
        for (const st of M.states) if (onIn(M, M.instDom[i.name], st) && !onIn(M, p.pragma.needs, st))
          add("error", "PST_ILLEGAL", `PST state ${st.name}: ${i.name} (${M.instDom[i.name]}) is ON and reads ${i.name}.${pn}, which needs ${p.pragma.needs} ON, but ${p.pragma.needs} is OFF. Remove this state from the PST or keep ${p.pragma.needs} on.`);
      }
    }
    // 3. retention
    let retBits = 0, retFlops = 0;
    for (const [inst, dom] of Object.entries(M.instDom)) {
      const i = M.top.insts.find((x) => x.name === inst); const mod = i && M.mods[i.type]; if (!mod || !M.domains[dom]) continue;
      for (const [r, info] of Object.entries(mod.regs)) {
        const covering = M.ret.filter((s) => s.domain === dom && (!s.elements.length || s.elements.includes(`${inst}/${r}`) || s.elements.includes(inst)));
        const isFlop = mod.always.some((a) => a.seq && a.regs.includes(r));
        if (!isFlop) continue;
        if (covering.length) { retBits += info.width; retFlops++; }
        if (!M.switchable(dom)) { if (covering.length) add("warning", "RET_UNNEEDED", `${inst}/${r}: retention in ${dom}, which is never switched off.`); continue; }
        if (info.pragma.retain && !covering.length) add("error", "RET_MISSING", `${inst}/${r} (${info.width} bit${info.width > 1 ? "s" : ""}) must survive power-down of ${dom} (lp: retain) but no set_retention covers it.`);
        if (info.pragma.rebuild && covering.length) add("warning", "RET_UNNEEDED", `${inst}/${r} is retained by ${covering[0].name} but is rebuilt after reset anyway (lp: rebuild): ${info.width} retention flop${info.width > 1 ? "s" : ""} of area and leakage for nothing.`);
      }
    }
    for (const s of M.ret) {
      if (!s.save || !s.restore) { add("error", "RET_CTRL_MISSING", `retention ${s.name}: no save/restore signals (set_retention_control).`); continue; }
      for (const [what, sig] of [["save", s.save[0]], ["restore", s.restore[0]]]) {
        const dd = driverDomain(M, sig);
        if (!dd.dom) add("error", "RET_CTRL", `retention ${s.name}: ${what} signal ${sig}: ${dd.why}.`);
        else { const bad = M.states.filter((st) => !onIn(M, s.domain, st) && !onIn(M, dd.dom, st)); if (bad.length) add("error", "RET_CTRL_DOMAIN", `retention ${s.name}: ${what} signal ${sig} comes from ${dd.dom}, which is OFF in ${bad.map((b) => b.name).join(", ")}.`); }
      }
      if (s.pnet) { const bad = M.states.filter((st) => !onIn(M, s.domain, st) && M.netV(s.pnet, st) === null); if (bad.length) add("error", "RET_SUPPLY", `retention ${s.name}: retention supply ${s.pnet} is OFF in ${bad.map((b) => b.name).join(", ")}, so the saved state is lost.`); }
      else if (M.switchable(s.domain)) add("error", "RET_SUPPLY", `retention ${s.name}: no -retention_power_net. The shadow latches need an always-on supply.`);
    }
    // order and report
    const rank = { error: 0, warning: 1, info: 2 };
    F.sort((a, b) => rank[a.sev] - rank[b.sev]);
    const nErr = F.filter((f) => f.sev === "error").length, nWarn = F.filter((f) => f.sev === "warning").length;
    const report = formatReport(M, F, { nIso, nLs, retBits, retFlops, netlistMode });
    return { findings: F, M, report, errors: nErr, warnings: nWarn, retBits, retFlops };
  }

  function pad(s, n) { s = String(s); return s.length >= n ? s : s + " ".repeat(n - s.length); }
  function formatReport(M, F, x) {
    const L = [];
    L.push("Low-power static check (vlsideepdive LP checker)");
    L.push(`Design ${M.topName}, power intent ${M.upfName}${x.netlistMode ? " (netlist mode: checking inserted cells)" : ""}`);
    L.push("");
    L.push("Power domains");
    for (const d of Object.values(M.domains)) {
      const insts = Object.entries(M.instDom).filter(([, v]) => v === d.name).map(([k]) => k).filter((k) => !LP_CELLS[(M.top.insts.find((i) => i.name === k) || {}).type]);
      L.push(`  ${pad(d.name, 10)} supply ${pad(d.pnet || "?", 12)} ${M.switchable(d.name) ? "switchable " : "always-on  "} ${d.scope ? "(top scope) " : ""}${insts.join(" ")}`);
    }
    if (M.pst.length) {
      L.push("");
      L.push("Power state table");
      const sup = M.pstSupplies || [];
      L.push("  " + pad("state", 12) + sup.map((s) => pad(s, 12)).join(""));
      for (const st of M.states) L.push("  " + pad(st.name, 12) + sup.map((s) => pad(st.v[s] === null ? "OFF" : st.v[s] === undefined ? "?" : st.v[s].toFixed(2) + " V", 12)).join(""));
    }
    L.push("");
    L.push(`Crossings between domains: ${M.crossings ? M.crossings.length : 0}   isolated: ${x.nIso}   level-shifted: ${x.nLs}${x.retFlops ? `   retention flops: ${x.retBits} bit${x.retBits > 1 ? "s" : ""}` : ""}`);
    L.push("");
    if (!F.length) L.push("No violations. The power intent is consistent with the design.");
    for (const f of F) L.push(`${f.sev === "error" ? "Error" : f.sev === "warning" ? "Warning" : "Info"} [${f.code}] ${f.msg}`);
    L.push("");
    const ne = F.filter((f) => f.sev === "error").length, nw = F.filter((f) => f.sev === "warning").length;
    L.push(`Summary: ${ne} error${ne === 1 ? "" : "s"}, ${nw} warning${nw === 1 ? "" : "s"}`);
    return L.join("\n");
  }

  // ------------------------------------------------------------------------------------------
  // Power-aware simulation: rewrite the top module with corruption, isolation, retention and
  // run-time low-power checks, so plain Icarus Verilog simulates the power intent.
  // ------------------------------------------------------------------------------------------
  function paElaborate(files, opts = {}) {
    const M = buildModel(files, opts);
    if (M.fatal) return { error: M.fatal };
    const errs = M.errors.filter((e) => e.sev === "error");
    if (errs.length) return { error: errs.map((e) => e.msg).join("\n") };
    const top = M.top, text = top.src;
    const edits = []; // {off,len,text}
    const add = []; // model lines, inserted before endmodule
    const decl = []; // new wires, declared right after the module header (used in instance connections)
    const domOn = {};
    // domain on expressions
    for (const d of Object.values(M.domains)) {
      if (!M.switchable(d.name)) { domOn[d.name] = "1'b1"; continue; }
      const sw = M.switches.find((s) => s.domain === d.name || s.out === d.pnet);
      if (!sw) { domOn[d.name] = "1'b1"; add.push(`  // lp: domain ${d.name} has no power switch: simulated as always on`); continue; }
      domOn[d.name] = `lp_on_${d.name}`;
      add.push(`  wire lp_on_${d.name} = (${sw.ctrl} === 1'b${sw.activeLow ? 0 : 1});`);
    }
    const W = (w) => (w > 1 ? `[${w - 1}:0] ` : "");
    const X = (w) => `${w}'bx`;
    const usedNames = new Set();
    // isolation per crossing: rewrite driver connection to <net>__lp_src, drive <net> = corrupted
    const isoIdx = {};
    const crossByNet = {};
    // recompute crossings on this M (same algorithm as static but simple: inst/port drivers in switchable domains)
    for (const n of Object.values(M.nets)) for (const drv of n.drivers) if (drv.kind === "inst" && drv.dom && M.switchable(drv.dom)) {
      const sinks = n.loads.filter((l) => l.dom !== drv.dom);
      if (sinks.length) (crossByNet[n.name] = crossByNet[n.name] || { net: n, drv, sinks: [] }).sinks.push(...sinks);
    }
    const isoMatch = (drv, sink) => M.iso.find((s) => !s.none && ((s.domain === drv.dom && (s.applies === "outputs" || s.applies === "both") && matchEl(s.elements, drv.inst, drv.port)) || (sink.kind === "inst" && s.domain === sink.dom && (s.applies === "inputs" || s.applies === "both") && matchEl(s.elements, sink.inst, sink.port))));
    const isoActive = (s) => s.signal ? `(${s.signal} === 1'b${s.sense === "low" ? 0 : 1})` : "1'b0";
    const isoPwr = (s) => {
      const net = s.pnet || (s.location === "parent" ? (M.domains[M.topDom] || {}).pnet : (M.domains[s.domain] || {}).pnet);
      const d = Object.values(M.domains).find((dd) => dd.pnet === net);
      return d ? domOn[d.name] : "1'b1";
    };
    let k = 0; const isoWire = {};
    for (const { net, drv, sinks } of Object.values(crossByNet)) {
      const w = net.width, src = `${net.name}__lp_src`;
      edits.push({ off: drv.conn.off, len: drv.conn.len, text: src });
      decl.push(`  wire ${W(w)}${src};`);
      add.push(`  assign ${net.name} = ${domOn[drv.dom]} ? ${src} : ${X(w)};   // corrupted when ${drv.dom} is off`);
      for (const sk of sinks) {
        if (sk.kind !== "inst") continue;
        const s = isoMatch(drv, sk); if (!s) continue;
        const iw = `${net.name}__lp_iso${k++}`;
        const clamp = s.clamp === "1" ? `{${w}{1'b1}}` : s.clamp === "latch" ? `${net.name}__lp_lat` : `{${w}{1'b0}}`;
        decl.push(`  wire ${W(w)}${iw};`);
        add.push(`  assign ${iw} = !${isoPwr(s)} ? ${X(w)} : ${isoActive(s)} ? ${clamp} : ${net.name};   // ${s.name}: clamp ${s.clamp}`);
        isoWire[`${net.name}|${sk.inst}.${sk.port}`] = iw;
        edits.push({ off: sk.conn.off, len: sk.conn.len, text: sk.conn.expr.replace(new RegExp(`\\b${net.name}\\b`), iw) });
        isoIdx[s.name] = s;
        usedNames.add(iw);
      }
    }
    // corruption of flops inside switchable domains + retention
    for (const d of Object.values(M.domains)) {
      if (!M.switchable(d.name) || domOn[d.name] === "1'b1") continue;
      const on = domOn[d.name];
      const insts = Object.entries(M.instDom).filter(([, v]) => v === d.name).map(([kk]) => top.insts.find((i) => i.name === kk)).filter(Boolean);
      const regs = [];
      for (const i of insts) { const mod = M.mods[i.type]; if (!mod) continue; for (const [r, info] of Object.entries(mod.regs)) regs.push({ path: `${i.name}.${r}`, inst: i.name, r, w: info.width }); }
      const rets = M.ret.filter((s) => s.domain === d.name);
      const retained = (rg) => rets.find((s) => !s.elements.length || s.elements.includes(`${rg.inst}/${rg.r}`) || s.elements.includes(rg.inst));
      add.push(`  // ---- ${d.name}: power-down corrupts its state ----`);
      add.push(`  always @(${on}) if (${on} !== 1'b1) begin $display("LP: %0t ${d.name} OFF", $time);${regs.map((rg) => ` force ${rg.path} = ${X(rg.w)};`).join("")} end`);
      add.push(`  always @(posedge ${on}) begin $display("LP: %0t ${d.name} ON", $time);${regs.map((rg) => ` release ${rg.path};`).join("")} end`);
      // run-time checks: isolation must be on before power goes off, and stay on until power is back
      for (const s of Object.values(isoIdx).filter((s) => s.domain === d.name)) {
        if (!s.signal) continue;
        add.push(`  always @(negedge ${on}) #0 if (!${isoActive(s)}) $display("LP ERROR: %0t ${d.name} switched off while isolation ${s.name} (${s.signal}) is not enabled", $time);`);
        add.push(`  always @(${s.signal}) if (!${isoActive(s)} && ${on} !== 1'b1 && $time > 0) $display("LP ERROR: %0t isolation ${s.name} released while ${d.name} is still off", $time);`);
      }
      for (const s of rets) {
        const rr = regs.filter(retained);
        if (!s.save || !s.restore || !rr.length) continue;
        const sv = s.save[0], ssn = (s.save[1] || "high") === "low" ? "negedge" : "posedge";
        const rs = s.restore[0], rsn = (s.restore[1] || "high") === "low" ? "negedge" : "posedge";
        const rpOn = (() => { const dd = Object.values(M.domains).find((x) => x.pnet === s.pnet); return dd ? domOn[dd.name] : "1'b1"; })();
        add.push(`  // ---- ${s.name}: retention of ${rr.map((r) => r.path).join(", ")} ----`);
        add.push(`  reg lp_saved_${s.name};`);
        add.push(`  initial lp_saved_${s.name} = 0;`);
        for (const rg of rr) add.push(`  reg ${W(rg.w)}lp_ret_${rg.inst}_${rg.r};`);
        add.push(`  always @(${ssn} ${sv}) if (${on} === 1'b1) begin${rr.map((rg) => ` lp_ret_${rg.inst}_${rg.r} = ${rg.path};`).join("")} lp_saved_${s.name} = 1; $display("LP: %0t ${s.name} save", $time); end else $display("LP ERROR: %0t ${s.name} save while ${d.name} is off", $time);`);
        add.push(`  always @(${ssn === "posedge" ? "negedge" : "posedge"} ${on}) #0 if (!lp_saved_${s.name}) $display("LP ERROR: %0t ${d.name} switched off without a retention save (${s.name}): state is lost", $time);`);
        add.push(`  always @(${on}) if (${on} !== 1'b1 && ${rpOn} !== 1'b1) begin${rr.map((rg) => ` lp_ret_${rg.inst}_${rg.r} = ${X(rg.w)};`).join("")} end`);
        add.push(`  always @(${rsn} ${rs}) if (${on} === 1'b1) begin${rr.map((rg) => ` ${rg.path} = lp_ret_${rg.inst}_${rg.r};`).join("")} lp_saved_${s.name} = 0; $display("LP: %0t ${s.name} restore", $time); end else $display("LP ERROR: %0t ${s.name} restore while ${d.name} is off", $time);`);
      }
    }
    // X reaching an on receiver: report once per sink
    for (const { net, drv, sinks } of Object.values(crossByNet)) {
      for (const sk of sinks) {
        if (sk.kind !== "inst") continue;
        const s = isoMatch(drv, sk);
        const seen = s ? null : net.name;
        const sig = s ? isoWire[`${net.name}|${sk.inst}.${sk.port}`] : net.name;
        if (!sig) continue;
        const sOn = domOn[sk.dom] || "1'b1";
        add.push(`  reg lp_xr_${sk.inst}_${sk.port}; initial lp_xr_${sk.inst}_${sk.port} = 0;`);
        add.push(`  always @(${sig}) if ($time > 0 && ${sOn} === 1'b1 && ^(${sig}) === 1'bx && !lp_xr_${sk.inst}_${sk.port}) begin lp_xr_${sk.inst}_${sk.port} = 1; $display("LP ERROR: %0t X from ${drv.dom} reaches ${sk.inst}.${sk.port} (net ${net.name})${seen ? ": no isolation" : ""}", $time); end`);
      }
    }
    // apply edits to top source (descending offsets)
    let s = text;
    edits.sort((a, b) => b.off - a.off);
    for (const e of edits) s = s.slice(0, e.off) + e.text + s.slice(e.off + e.len);
    // insert added lines before the top module's endmodule (find after edits)
    const re = new RegExp(`\\bmodule\\s+${top.name}\\b[^;]*?\\)\\s*;`);
    const mm = re.exec(s);
    const at = mm.index + mm[0].length;
    s = s.slice(0, at) + "\n  // ===== LP model: driver-side copies of nets that leave switchable domains =====\n" + decl.join("\n") + "\n" + s.slice(at);
    const em = s.indexOf("endmodule", at);
    s = s.slice(0, em) + "  // ===== added by the LP power-aware simulation model =====\n" + add.join("\n") + "\n  // ===== end of LP model =====\n" + s.slice(em);
    const out = Object.assign({}, files);
    out[top.file] = s;
    for (const f of Object.keys(out)) if (/\.upf$/i.test(f)) delete out[f];
    return { files: out, added: add.length, model: M };
  }

  // ------------------------------------------------------------------------------------------
  // VCD reader + toggle-based dynamic power
  // ------------------------------------------------------------------------------------------
  function parseVCD(text) {
    const sigs = {}; const byId = {}; const scope = [];
    let i = 0; const toks = text.split(/\s+/); let t = 0, endDefs = false, tmax = 0;
    while (i < toks.length) {
      const w = toks[i];
      if (!endDefs) {
        if (w === "$scope") { scope.push(toks[i + 2]); i += 4; continue; }
        if (w === "$upscope") { scope.pop(); i += 2; continue; }
        if (w === "$var") {
          const width = +toks[i + 2], id = toks[i + 3], name = toks[i + 4];
          let j = i + 5; while (toks[j] !== "$end") j++;
          const full = scope.concat([name]).join(".");
          const s = { name, scope: scope.join("."), full, width, id, vals: [], toggles: 0, rise: 0 };
          (byId[id] = byId[id] || []).push(s); sigs[full] = s; i = j + 1; continue;
        }
        if (w === "$enddefinitions") { endDefs = true; i += 2; continue; }
        i++; continue;
      }
      if (!w) { i++; continue; }
      if (w[0] === "#") { t = +w.slice(1); if (t > tmax) tmax = t; i++; continue; }
      if (w[0] === "$") { i++; continue; }
      let val, id;
      if (w[0] === "b" || w[0] === "B") { val = w.slice(1); id = toks[i + 1]; i += 2; }
      else { val = w[0]; id = w.slice(1); i++; }
      for (const s of byId[id] || []) {
        const prev = s.vals.length ? s.vals[s.vals.length - 1][1] : null;
        const v = val.length < s.width ? val.padStart(s.width, val[0] === "1" ? "0" : val[0]) : val;
        if (prev != null) {
          for (let b = 0; b < s.width; b++) {
            const a = prev[b], c = v[b];
            if ((a === "0" && c === "1") || (a === "1" && c === "0")) { s.toggles++; if (c === "1" && s.width === 1) s.rise++; }
          }
        }
        s.vals.push([t, v]);
      }
    }
    return { sigs, tmax };
  }

  // Energy model (arbitrary but consistent units, shown as uW at 100 MHz-equivalent):
  //   flop clock pin + local clock tree: E_CK per flop bit per rising clock edge
  //   net toggle: E_NET x cap per bit transition (cap from // lp: cap=N, default 1)
  //   ICG cell (module with // lp: icg): E_ICG per rising edge at its clock input
  const E = { CK: 1.0, NET: 0.5, ICG: 2.0 };
  function powerEstimate(files, vcdText, opts = {}) {
    const mods = parseVerilog(files);
    const { sigs, tmax } = parseVCD(vcdText);
    const tbScope = opts.tbScope || "tb", dutInst = opts.dut || "dut";
    const topMod = mods[opts.top || "top"];
    const rows = [];
    const visit = (mod, path, label) => {
      if (!mod) return;
      let ck = 0, data = 0, flops = 0;
      const isIcg = Object.values(mod.ports).some((p) => p.pragma.icg) || /lp:\s*icg/.test(mod.src.slice(mod.start, mod.end));
      if (isIcg) { const cn = Object.keys(mod.ports).find((p) => /^(clk|ck|clock|cp)$/i.test(p)) || mod.portOrder[0]; const cs = sigs[`${path}.${cn}`]; ck += (cs ? cs.rise : 0) * E.ICG; }
      for (const a of mod.always) {
        if (isIcg) break;
        if (!a.seq || !a.clock) continue;
        const cs = sigs[`${path}.${a.clock}`];
        const edges = cs ? cs.rise : 0;
        let bits = 0; for (const r of a.regs) bits += (mod.regs[r] || { width: 1 }).width;
        if (isIcg) { ck += edges * E.ICG; continue; }
        ck += edges * bits * E.CK; flops += bits;
      }
      for (const [nm, info] of Object.entries(Object.assign({}, mod.decl, Object.fromEntries(Object.entries(mod.ports).filter(([, p]) => p.dir === "output"))))) {
        const s = sigs[`${path}.${nm}`]; if (!s) continue;
        const cap = info.pragma && info.pragma.cap ? +info.pragma.cap : 1;
        data += s.toggles * E.NET * cap;
      }
      const sub = [];
      for (const i of mod.insts) { if (mods[i.type]) sub.push(i); }
      rows.push({ label, module: mod.name, path, clock: ck, data, flops, icg: isIcg });
      for (const i of sub) visit(mods[i.type], `${path}.${i.name}`, `${label}/${i.name}`);
    };
    visit(topMod, `${tbScope}.${dutInst}`, opts.top || "top");
    const T = Math.max(1, tmax);
    const scale = 1000 / T; // energy per 1000 time units
    for (const r of rows) { r.clock *= scale; r.data *= scale; r.total = r.clock + r.data; }
    const total = rows.reduce((a, r) => a + r.total, 0), clock = rows.reduce((a, r) => a + r.clock, 0);
    return { rows, total, clock, data: total - clock, tmax: T };
  }
  function powerReport(p, baseline, target) {
    const L = [];
    L.push("Dynamic power estimate from simulation switching activity (toggle counts)");
    L.push(`  ${pad("instance", 22)}${pad("clock", 10)}${pad("data", 10)}${pad("total", 10)}`);
    for (const r of p.rows) if (r.total > 0.005 || r.flops) L.push(`  ${pad(r.label, 22)}${pad(r.clock.toFixed(1), 10)}${pad(r.data.toFixed(1), 10)}${pad(r.total.toFixed(1), 10)}${r.icg ? " (clock gate)" : ""}`);
    L.push(`  ${pad("TOTAL", 22)}${pad(p.clock.toFixed(1), 10)}${pad(p.data.toFixed(1), 10)}${pad(p.total.toFixed(1), 10)}  uW`);
    if (baseline) {
      const pct = (100 * p.total) / baseline;
      L.push(`  Starting design: ${baseline.toFixed(1)} uW. Now: ${pct.toFixed(0)}% of that (${pct <= 100 ? "saved " + (100 - pct).toFixed(0) + "%" : "worse by " + (pct - 100).toFixed(0) + "%"}).`);
      if (target) L.push(`  Target: ${target}% of the starting power or less: ${pct <= target ? "MET" : "NOT MET"}`);
    }
    return L.join("\n");
  }

  // ------------------------------------------------------------------------------------------
  // PPA explorer: a config file (key = value, [sections]) + a model per lab
  // ------------------------------------------------------------------------------------------
  function parseCfg(src) {
    const cfg = { _: {} }, order = []; let sec = cfg._;
    const errs = [];
    src.split("\n").forEach((raw, k) => {
      const line = raw.replace(/#.*/, "").trim(); if (!line) return;
      const h = /^\[\s*([\w-]+)(?:\s+([\w-]+))?\s*\]$/.exec(line);
      if (h) { const key = h[2] ? `${h[1]} ${h[2]}` : h[1]; sec = cfg[key] = { _type: h[1], _name: h[2] || h[1], _line: k + 1 }; order.push(key); return; }
      const m = /^([\w.-]+)\s*=\s*(.*)$/.exec(line);
      if (!m) { errs.push(`line ${k + 1}: expected "key = value"`); return; }
      sec[m[1]] = m[2].trim();
    });
    cfg._order = order; cfg._errs = errs;
    return cfg;
  }
  const num = (v, d) => (v === undefined || v === "" || isNaN(+v) ? d : +v);
  const VT = 0.30;
  const delayScale = (V) => (V / Math.pow(V - VT, 1.3)) / (1.0 / Math.pow(1.0 - VT, 1.3)); // alpha-power, 1.0 at 1.0 V
  const leakScale = (V) => Math.pow(V, 3);                                                  // ~V^3 near nominal

  const PPA = {};
  // a1: how many domains
  PPA.domains = function (cfg, data) {
    const blocks = data.blocks, out = [], errs = [];
    const doms = cfg._order.filter((k) => cfg[k]._type === "domain").map((k) => cfg[k]);
    const where = {};
    for (const d of doms) for (const b of (d.blocks || "").split(/[\s,]+/).filter(Boolean)) { if (!blocks[b]) errs.push(`domain ${d._name}: unknown block ${b}`); else if (where[b]) errs.push(`block ${b} is in two domains`); else where[b] = d; }
    for (const b of Object.keys(blocks)) if (!where[b]) errs.push(`block ${b} is in no domain`);
    if (errs.length) return { errs };
    let leak = 0, leakAll = 0, area = 0, cross = 0, lines = [];
    for (const d of doms) {
      const bs = Object.keys(blocks).filter((b) => where[b] === d), sw = /^(yes|true|1)$/i.test(d.switchable || "no");
      // a switchable domain is off only when ALL its blocks are idle: overlap of idle fractions
      const offFrac = sw ? Math.min(...bs.map((b) => blocks[b].idle)) : 0;
      const dl = bs.reduce((a, b) => a + blocks[b].leak, 0);
      leakAll += dl; leak += dl * (1 - offFrac);
      const aonInBlock = bs.some((b) => blocks[b].aon);
      if (sw && aonInBlock) errs.push(`domain ${d._name}: ${bs.filter((b) => blocks[b].aon).join(", ")} must stay always-on (wake-up logic) but the domain is switchable`);
      const ports = bs.reduce((a, b) => a + blocks[b].ports, 0);
      if (sw) { area += data.switchArea * bs.reduce((a, b) => a + blocks[b].area, 0) + data.domainFixed; cross += ports; }
      lines.push(`  ${pad(d._name, 10)} ${pad(sw ? "switchable" : "always-on", 11)} ${pad(bs.join(","), 26)} off ${pad((offFrac * 100).toFixed(0) + "%", 5)} leakage ${(dl * (1 - offFrac)).toFixed(2)} mW`);
    }
    area += cross * data.isoArea;
    const totalArea = Object.values(blocks).reduce((a, b) => a + b.area, 0);
    const ovh = (100 * area) / totalArea;
    const saved = (100 * (leakAll - leak)) / leakAll;
    out.push("Domain plan"); out.push(...lines);
    out.push(""); out.push(`Average leakage: ${leak.toFixed(2)} mW (all on: ${leakAll.toFixed(2)} mW), saved ${saved.toFixed(0)}%`);
    out.push(`Power-gating overhead: switches + isolation on ${cross} crossing signals = ${ovh.toFixed(1)}% area, ${doms.filter((d) => /^(yes|true|1)$/i.test(d.switchable || "")).length} switchable domain(s)`);
    const t = data.target;
    const res = [[`leakage saved >= ${t.saved}%`, saved >= t.saved], [`area overhead <= ${t.area}%`, ovh <= t.area], [`domains <= ${t.maxDomains}`, doms.length <= t.maxDomains]];
    return { lines: out, results: res, errs };
  };
  // a2: voltages per domain to meet timing at min power
  PPA.voltages = function (cfg, data) {
    const errs = [], out = []; let pdyn = 0, ls = 0, ok = true; const res = [];
    const allowed = data.levels;
    const volt = {};
    for (const [b, info] of Object.entries(data.blocks)) {
      const sec = cfg[`domain ${info.domain}`] || {};
      const V = num(sec.voltage, NaN);
      if (isNaN(V)) { errs.push(`[domain ${info.domain}]: voltage missing`); continue; }
      if (!allowed.includes(V)) { errs.push(`[domain ${info.domain}]: voltage ${V} is not one of the library corners ${allowed.join(", ")} V`); continue; }
      volt[info.domain] = V;
      const delay = info.path * delayScale(V), per = 1000 / info.f;
      const met = delay <= per + 1e-9; ok = ok && met;
      const p = info.alphaC * V * V * info.f;
      pdyn += p;
      out.push(`  ${pad(b, 8)} ${pad(info.domain, 8)} ${V.toFixed(2)} V  path ${delay.toFixed(2)} ns / period ${per.toFixed(2)} ns  ${met ? "met     " : "VIOLATED"}  dynamic ${p.toFixed(1)} mW`);
      res.push([`${b} meets ${info.f} MHz`, met]);
    }
    if (errs.length) return { errs };
    for (const [a, b, n] of data.links) if (Math.abs(volt[a] - volt[b]) > 1e-9) ls += n;
    const lsP = ls * data.lsPower;
    out.unshift("Block timing and power");
    out.push(""); out.push(`Level shifters on domain crossings: ${ls} (${lsP.toFixed(1)} mW)`);
    out.push(`Total dynamic power: ${(pdyn + lsP).toFixed(1)} mW`);
    res.push([`total power <= ${data.target} mW`, pdyn + lsP <= data.target]);
    return { lines: out, results: res };
  };
  // a3: DVFS vs fixed voltage
  PPA.dvfs = function (cfg, data) {
    const ops = cfg._order.filter((k) => cfg[k]._type === "opp").map((k) => cfg[k]);
    const errs = [], out = [], res = [];
    if (!ops.length) return { errs: ["define at least one [opp NAME] with voltage and freq"] };
    for (const o of ops) {
      o.V = num(o.voltage, NaN); o.f = num(o.freq, NaN);
      if (isNaN(o.V) || isNaN(o.f)) { errs.push(`[opp ${o._name}]: voltage and freq needed`); continue; }
      const fmax = data.fmaxAt1V / delayScale(o.V);
      if (o.f > fmax + 1e-6) errs.push(`[opp ${o._name}]: ${o.f} MHz is too fast at ${o.V} V (max ${fmax.toFixed(0)} MHz)`);
    }
    if (errs.length) return { errs };
    const use = cfg.phases || {};
    let E = 0, late = false;
    out.push("Workload phases");
    for (const ph of data.phases) {
      const name = use[ph.name]; const o = ops.find((x) => x._name === name);
      if (!o) return { errs: [`[phases]: ${ph.name} = <opp name> is missing or names no opp`] };
      const t = (ph.cycles * 1000) / o.f;  // ms: Mcycles / MHz = s
      const e = data.ceff * o.V * o.V * ph.cycles + data.leak * leakScale(o.V) * ph.window;   // mJ-ish
      const meets = t <= ph.window + 1e-9; late = late || !meets; E += e;
      out.push(`  ${pad(ph.name, 8)} ${pad(o._name, 8)} ${o.V.toFixed(2)} V ${String(o.f).padStart(5)} MHz  busy ${t.toFixed(1)} of ${ph.window} ms  ${meets ? "on time" : "LATE   "}  energy ${e.toFixed(2)} mJ`);
    }
    if (ops.length > data.maxOpps) errs.push(`at most ${data.maxOpps} operating points (the PMIC supports ${data.maxOpps})`);
    out.push(""); out.push(`Total energy: ${E.toFixed(2)} mJ`);
    res.push(["every phase finishes in its window", !late], [`energy <= ${data.target} mJ`, E <= data.target]);
    return { lines: out, results: res, errs };
  };
  // a4: power-gating break-even
  PPA.gating = function (cfg, data) {
    const thr = num((cfg.policy || cfg._).gate_if_idle_us, NaN);
    if (isNaN(thr)) return { errs: ["[policy] gate_if_idle_us = <microseconds> is missing"] };
    let E = 0, Eon = 0, lateWake = 0;
    const out = ["Idle periods (from the workload trace)"];
    for (const p of data.idles) {
      const stay = data.leak * p.us;                      // nJ: uW * us / 1000 -> keep units relative
      const gated = data.leakOff * p.us + data.cost;
      const g = p.us > thr;
      const e = (g ? gated : stay) * p.n; E += e; Eon += stay * p.n;
      if (g && p.maxWake < data.wake) lateWake += p.n;
      out.push(`  ${String(p.us).padStart(6)} us x ${String(p.n).padStart(4)}  ${g ? "gated " : "stay on"}  ${e.toFixed(0)} nJ${g && p.maxWake < data.wake ? "  (wake-up too slow for this one)" : ""}`);
    }
    const be = data.cost / (data.leak - data.leakOff);
    out.push(""); out.push(`Energy in idle: ${E.toFixed(0)} nJ (never gating: ${Eon.toFixed(0)} nJ). Break-even idle time: ${be.toFixed(1)} us`);
    return { lines: out, results: [[`idle energy <= ${data.target} nJ`, E <= data.target], ["no idle period gated when its wake-up deadline is shorter than the wake-up time", lateWake === 0]] };
  };
  // a5: switch in-rush
  PPA.inrush = function (cfg, data) {
    const s = cfg.switches || cfg._;
    const g = Math.round(num(s.groups, NaN)), dly = num(s.stagger_ns, NaN);
    if (!(g >= 1) || isNaN(dly)) return { errs: ["[switches] groups = N and stagger_ns = T are needed"] };
    if (data.total % g) return { errs: [`${data.total} switch cells cannot be split into ${g} equal groups`] };
    const peak = data.peakAll / g * (1 + 0.15 * Math.max(0, 1 - dly / data.settle));
    const wake = (g - 1) * dly + data.settle;
    const out = ["Power-up of the switchable domain", `  ${g} group${g > 1 ? "s" : ""} of ${data.total / g} switch cells, ${dly} ns apart`, `  peak in-rush current: ${peak.toFixed(0)} mA`, `  wake-up time: ${wake.toFixed(0)} ns`];
    return { lines: out, results: [[`peak current <= ${data.maxPeak} mA (supply droop limit)`, peak <= data.maxPeak], [`wake-up <= ${data.maxWake} ns`, wake <= data.maxWake]] };
  };
  // a6: SRAM low-power modes
  PPA.sram = function (cfg, data) {
    const pol = cfg.policy || cfg._, out = ["Memory idle periods"], res = [];
    let E = 0, bad = [];
    for (const p of data.idles) {
      const mode = pol[p.name];
      const m = data.modes[mode];
      if (!m) return { errs: [`[policy] ${p.name} = ${Object.keys(data.modes).join(" | ")} is missing or unknown`] };
      const e = (m.leak * p.us + m.cost) * p.n; E += e;
      const okWake = m.wake <= p.maxWake, okData = m.keeps || !p.keep;
      if (!okWake) bad.push(`${p.name}: ${mode} wakes in ${m.wake} us but this period must wake in ${p.maxWake} us`);
      if (!okData) bad.push(`${p.name}: ${mode} loses the memory contents, which are needed after this idle period`);
      out.push(`  ${pad(p.name, 10)} ${pad(mode, 12)} ${String(p.us).padStart(6)} us x ${p.n}  ${e.toFixed(0)} nJ  ${okWake && okData ? "" : "PROBLEM"}`);
    }
    out.push(""); out.push(`Memory idle energy: ${E.toFixed(0)} nJ`); for (const b of bad) out.push("  " + b);
    res.push(["every wake-up deadline met and no needed data lost", !bad.length], [`energy <= ${data.target} nJ`, E <= data.target]);
    return { lines: out, results: res };
  };
  // a7: peak vs average power
  PPA.peak = function (cfg, data) {
    const s = cfg.schedule || cfg._, out = [], res = [];
    const conc = Math.round(num(s.max_concurrent, NaN)), thr = num(s.throttle, 1);
    if (!(conc >= 1)) return { errs: ["[schedule] max_concurrent = N is needed"] };
    if (thr <= 0 || thr > 1) return { errs: ["[schedule] throttle must be between 0 and 1 (clock fraction)"] };
    // jobs of equal size; each running engine draws p mW at full clock; idle floor 'base'
    const n = data.jobs, p = data.pEngine * thr, perJob = data.jobMs / thr;
    const waves = Math.ceil(n / conc), time = waves * perJob;
    const peak = data.base + Math.min(conc, n) * p;
    const energy = data.base * time + n * data.pEngine * data.jobMs;  // energy of work is the same; base burns longer
    const avg = energy / data.window;
    out.push("Batch of " + n + " jobs on " + data.engines + " engines", `  ${conc} at a time, clock x${thr}: ${waves} wave(s), done in ${time.toFixed(1)} ms of a ${data.window} ms window`, `  peak power ${peak.toFixed(0)} mW, average power over the window ${avg.toFixed(0)} mW`);
    res.push([`peak <= ${data.maxPeak} mW (IR-drop limit)`, peak <= data.maxPeak], [`average <= ${data.maxAvg} mW`, avg <= data.maxAvg], [`finishes within ${data.window} ms`, time <= data.window]);
    if (conc > data.engines) return { errs: [`only ${data.engines} engines`] };
    return { lines: out, results: res };
  };
  // g7: multi-Vt + memory bank gating
  PPA.vt = function (cfg, data) {
    const vt = cfg.vt || {}, mem = cfg.memory || {}, out = ["Paths"], res = [];
    let leak = 0, worst = Infinity;
    for (const p of data.paths) {
      const t = (vt[p.name] || "svt").toLowerCase();
      const f = data.flavours[t]; if (!f) return { errs: [`[vt] ${p.name} = ${Object.keys(data.flavours).join(" | ")}`] };
      const slack = data.period - p.delay * f.delay; worst = Math.min(worst, slack);
      leak += p.leak * f.leak;
      out.push(`  ${pad(p.name, 10)} ${pad(t.toUpperCase(), 4)} delay ${(p.delay * f.delay).toFixed(2)} ns  slack ${slack.toFixed(2)} ns  leakage ${(p.leak * f.leak).toFixed(2)} mW`);
    }
    const banks = Math.round(num(mem.banks_on, data.banks));
    if (banks < data.banksNeeded) return { errs: [`[memory] banks_on = ${banks}: the application needs ${data.banksNeeded} banks`] };
    const mleak = banks * data.bankLeak; leak += mleak;
    out.push(`Memory: ${banks} of ${data.banks} banks powered, ${mleak.toFixed(2)} mW`);
    out.push(""); out.push(`Total leakage: ${leak.toFixed(2)} mW, worst slack ${worst.toFixed(2)} ns`);
    res.push(["all paths meet timing (slack >= 0)", worst >= -1e-9], [`leakage <= ${data.target} mW`, leak <= data.target]);
    return { lines: out, results: res };
  };
  function runPPA(model, src, data) {
    const cfg = parseCfg(src);
    if (cfg._errs.length) return { report: cfg._errs.join("\n"), pass: false };
    const r = PPA[model](cfg, data);
    if (r.errs && r.errs.length) return { report: "Error: " + r.errs.join("\nError: "), pass: false };
    const L = r.lines.slice(); L.push(""); L.push("Goals");
    for (const [t, ok] of r.results) L.push(`  ${ok ? "MET     " : "NOT MET "} ${t}`);
    const pass = r.results.every((x) => x[1]);
    L.push(""); L.push(pass ? "PASS: all goals met." : "FAIL: some goals are not met.");
    return { report: L.join("\n"), pass };
  }

  return { parseUPF, parseVerilog, buildModel, staticCheck, paElaborate, parseVCD, powerEstimate, powerReport, runPPA, parseCfg, delayScale, leakScale };
});
