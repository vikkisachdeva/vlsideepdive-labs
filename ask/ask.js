// vlsideepdive labs: community Q&A ("Ask").
// Reads are public. Posting needs the site's email sign-in (handled by lb.js; this file reads the same session).
// Every rule below is also enforced in the database (supabase/qa.sql); the checks here only give instant feedback.
(function () {
  "use strict";
  const SESSION_KEY = "vdd-lb-session-v1";
  const TOPICS = [["general", "General"], ["logic", "Logic design"], ["verilog", "Verilog"], ["systemverilog", "SystemVerilog"], ["vhdl", "VHDL"], ["sva", "SVA & coverage"], ["dv", "DV / UVM"], ["synth", "Synthesis"], ["cdc", "CDC"], ["sta", "STA & constraints"], ["pd", "Physical design"], ["lp", "Low power"], ["career", "Career & interviews"]];
  const topicName = (t) => (TOPICS.find((x) => x[0] === t) || [t, t])[1];
  const PAGE = 20;
  const root = document.getElementById("ask-root");
  let cfg = null, isAdmin = false, myReports = new Set();

  // ---------- helpers ----------
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const ago = (iso) => {
    const s = (Date.now() - new Date(iso).getTime()) / 1000;
    if (s < 60) return "just now";
    if (s < 3600) return Math.floor(s / 60) + " min ago";
    if (s < 86400) return Math.floor(s / 3600) + " h ago";
    if (s < 86400 * 30) return Math.floor(s / 86400) + " d ago";
    return new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  };
  const readSession = () => { try { return JSON.parse(localStorage.getItem(SESSION_KEY) || "null"); } catch { return null; } };
  const writeSession = (s) => { try { s ? localStorage.setItem(SESSION_KEY, JSON.stringify(s)) : localStorage.removeItem(SESSION_KEY); } catch {} };

  async function session() {
    let s = readSession();
    if (!s || !cfg) return null;
    if (s.expires_at && s.expires_at * 1000 - Date.now() > 60000) return s;
    try {
      const r = await fetch(cfg.url.replace(/\/$/, "") + "/auth/v1/token?grant_type=refresh_token", { method: "POST", headers: { apikey: cfg.anonKey, "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: s.refresh_token }) });
      if (!r.ok) throw new Error(r.status);
      const t = await r.json();
      s = { access_token: t.access_token, refresh_token: t.refresh_token, expires_at: t.expires_at || Math.floor(Date.now() / 1000) + (t.expires_in || 3600), user: t.user ? { id: t.user.id, email: t.user.email } : s.user };
      writeSession(s);
      return s;
    } catch { return null; }
  }

  async function api(path, { method = "GET", body, auth = false, prefer } = {}) {
    const h = { apikey: cfg.anonKey, "Content-Type": "application/json" };
    const s = auth ? await session() : null;
    if (auth && !s) { const e = new Error("Please sign in first."); e.signin = true; throw e; }
    h.Authorization = "Bearer " + (s ? s.access_token : cfg.anonKey);
    if (prefer) h.Prefer = prefer;
    const r = await fetch(cfg.url.replace(/\/$/, "") + "/rest/v1/" + path, { method, headers: h, body: body === undefined ? undefined : JSON.stringify(body) });
    const txt = await r.text();
    let data = null; try { data = txt ? JSON.parse(txt) : null; } catch { data = txt; }
    if (!r.ok) {
      let m = (data && (data.message || data.msg || data.error)) || r.statusText;
      if (/profiles|foreign key/i.test(m)) m = "Choose a display name first (click your name at the top right).";
      if (/row-level security|permission denied/i.test(m)) m = "Please sign in first.";
      throw new Error(m);
    }
    return data;
  }

  // ---------- the same content rules as the database (instant feedback only) ----------
  const BAD = ["fuck","fucks","fucked","fucker","fuckers","fucking","fuckin","motherfucker","motherfuckers","fck","fcuk","fuk","fuq","wtf","stfu","shit","shits","shitty","bullshit","bitch","bitches","bastard","bastards","asshole","assholes","ass","arse","arsehole","dick","dicks","dickhead","cock","cocks","cunt","cunts","pussy","pussies","twat","wanker","wank","slut","sluts","whore","whores","hoe","hoes","prick","douche","douchebag","porn","porno","pornography","nude","nudes","naked","sex","sexy","horny","boobs","boob","tits","tit","penis","vagina","dildo","blowjob","handjob","cum","orgasm","nigger","nigga","niggas","faggot","fag","fags","retard","retards","retarded","rape","rapist","kys","chutiya","chutiye","chutia","chootiya","madarchod","maderchod","bhenchod","behenchod","bhenchodd","bsdk","bhosdike","bhosadike","bhosda","bhosdi","gandu","gaandu","gand","gaand","lund","lauda","loda","lavda","lawda","randi","raand","harami","haramzada","haramzadi","kamina","kamine","chod","chodu","chodna","jhatu","jhaat","tatte","tatti","behen ke","maa ki","teri maa ki"];
  const TLD = "com|net|org|in|io|co|ly|me|ai|app|dev|xyz|info|biz|site|online|link|gl|gg|tk|ml|ru|cn|us|uk|tv|to|sh|page|club|shop|store|live|tech|blog|so|be|cc|ws|edu|gov";
  function checkText(t) {
    if (!t) return null;
    const s = t.toLowerCase();
    if (/(https?|ftp)\s*:\s*\//.test(s) || /\bwww\s*\./.test(s) || new RegExp("(^|[^a-z0-9@])[a-z0-9][a-z0-9-]*(\\.|\\s+dot\\s+)(" + TLD + ")\\b").test(s) || /\b(bit\s*\.\s*ly|t\s*\.\s*me|wa\s*\.\s*me|youtu\s*\.\s*be|discord\s*\.\s*gg|tinyurl|linktr\s*\.\s*ee)/.test(s))
      return 'Links are not allowed. Describe the resource instead (for example: "the async FIFO lab on this site").';
    if (/[a-z0-9._%+-]+\s*@\s*[a-z0-9-]+\s*\.\s*[a-z]{2,}/.test(s) || /[a-z0-9._-]+\s*(\(at\)|\[at\]|\sat\s)\s*(gmail|yahoo|outlook|hotmail|rediff|proton|icloud)/.test(s))
      return "Email addresses are not allowed. Keep the discussion here, and keep your contact details private.";
    for (const m of s.matchAll(/\+?\d[\d -]*\d/g)) {
      const d = m[0].replace(/\D/g, ""), seps = (m[0].match(/[ -]/g) || []).length;
      if (d.length >= 10 && d.length <= 13 && !/^[01]+$/.test(d) && seps <= 3) return "Phone numbers are not allowed. Keep your contact details private.";
    }
    const fold = (map) => s.replace(/[0134578@$!|]/g, (c) => map["0134578@$!|".indexOf(c)]);
    let n = " " + (fold("oleastbasii") + " " + fold("oieastbasii")).replace(/[^a-z]+/g, " ").trim() + " ";
    const sq = n.replace(/([a-z])\1{2,}/g, "$1$1"), sq1 = sq.replace(/([a-z])\1/g, "$1");
    for (const w of BAD) if (n.includes(" " + w + " ") || sq.includes(" " + w + " ") || sq1.includes(" " + w + " ")) return "Please keep it clean: vulgar or abusive words are not allowed.";
    if (/\b(fuck|shit|bitch|cunt|chutiya|madarchod|bhenchod|behenchod|gandu|randi|bhosdike)/.test(n.replace(/\b([a-z]) (?=[a-z]\b)/g, "$1"))) return "Please keep it clean: vulgar or abusive words are not allowed.";
    return null;
  }

  // ---------- rendering ----------
  const who = (p) => {
    const pr = p.profiles || {};
    const name = esc(pr.display_name || "Learner");
    return pr.handle ? `<a class="who" href="/u/?h=${encodeURIComponent(pr.handle)}">${name}</a>` : `<span class="who">${name}</span>`;
  };
  const signInLink = '<a href="#" data-signin>Sign in</a>';
  function openSignIn() { const a = document.querySelector("header.top nav a.lb-acct"); if (a) a.click(); }
  const reportBtn = (kind, id) => myReports.has(kind + id) ? '<span class="flag">Reported</span>' : `<button class="btn sm" data-report="${kind}:${id}">Report</button>`;
  function postActions(kind, p, me) {
    const out = [];
    if (me && p.user_id === me) out.push(`<button class="btn sm" data-del="${kind}:${p.id}">Delete</button>`);
    else if (me) out.push(reportBtn(kind, p.id));
    if (isAdmin) {
      out.push(p.hidden ? `<button class="btn sm" data-hide="${kind}:${p.id}:0">Unhide</button>` : `<button class="btn sm" data-hide="${kind}:${p.id}:1">Hide</button>`);
      if (!(me && p.user_id === me)) out.push(`<button class="btn sm" data-del="${kind}:${p.id}">Delete</button>`);
    }
    return out.length ? `<div class="acts">${out.join("")}</div>` : "";
  }
  const hiddenFlag = (p) => p.hidden ? `<span class="flag">Hidden${p.report_count ? ` · ${p.report_count} report${p.report_count > 1 ? "s" : ""}` : ""}</span>` : "";

  async function loadMine() {
    const s = await session();
    isAdmin = false; myReports = new Set();
    if (!s) return null;
    try { isAdmin = !!(await api("rpc/qa_is_admin", { method: "POST", body: {}, auth: true })); } catch {}
    try { (await api(`qa_reports?select=kind,post_id&user_id=eq.${s.user.id}`, { auth: true })).forEach((r) => myReports.add(r.kind + r.post_id)); } catch {}
    return s.user.id;
  }

  async function renderList() {
    const params = new URLSearchParams(location.search);
    const topic = params.get("topic") || "", q = (params.get("s") || "").trim();
    const s = await session();
    const me = await loadMine();
    root.innerHTML = `
      ${s ? `<form class="card form" id="ask-form" novalidate>
        <label for="q-title">Your question</label>
        <input id="q-title" maxlength="150" placeholder="e.g. Why does my async FIFO report full one word early?" required>
        <label for="q-body">Details (optional)</label>
        <textarea id="q-body" maxlength="3000" placeholder="What did you try? Paste the error message or the relevant lines of code."></textarea>
        <div class="row"><select id="q-topic" aria-label="Topic">${TOPICS.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join("")}</select>
        <button class="btn pri" type="submit">Post question</button></div>
        <p class="msg" id="ask-msg" role="status"></p>
      </form>` : `<div class="card" style="margin-bottom:18px"><b>Want to ask or answer?</b> ${signInLink} with your email (no password). Reading is open to everyone.</div>`}
      <div class="ask-bar">
        <input type="search" id="q-search" placeholder="Search questions" value="${esc(q)}" aria-label="Search questions">
        <select id="q-filter" aria-label="Filter by topic"><option value="">All topics</option>${TOPICS.map(([v, l]) => `<option value="${v}"${v === topic ? " selected" : ""}>${esc(l)}</option>`).join("")}</select>
      </div>
      <ul class="qlist" id="qlist"><li class="empty">Loading questions…</li></ul>
      <div class="more" id="more"></div>`;
    wireCommon();
    const list = document.getElementById("qlist"), more = document.getElementById("more");
    let offset = 0;
    async function page() {
      let path = `qa_questions?select=id,user_id,topic,title,answer_count,report_count,hidden,created_at,video_id,profiles(display_name,handle)&order=created_at.desc&limit=${PAGE + 1}&offset=${offset}`;
      if (topic) path += `&topic=eq.${encodeURIComponent(topic)}`;
      if (q) path += `&title=ilike.${encodeURIComponent("*" + q.replace(/[*%,()]/g, " ") + "*")}`;
      try {
        const rows = await api(path, { auth: !!s });
        if (offset === 0) list.innerHTML = "";
        const show = rows.slice(0, PAGE);
        if (!show.length && offset === 0) list.innerHTML = `<li class="empty">${q || topic ? "No questions match. Try another search, or ask it yourself." : "No questions yet. Be the first to ask!"}</li>`;
        list.insertAdjacentHTML("beforeend", show.map((p) => `<li class="card qitem"><a class="qlink" href="?q=${p.id}"><p class="qt">${esc(p.title)}</p></a>
          <div class="qmeta"><span class="tag">${esc(topicName(p.topic))}</span><span>${p.answer_count} answer${p.answer_count === 1 ? "" : "s"}</span>${p.video_id && /^[A-Za-z0-9_-]{11}$/.test(p.video_id) ? `<a class="vbadge" href="https://www.youtube.com/watch?v=${p.video_id}" target="_blank" rel="noopener" title="${esc(p.video_title || "Watch on YouTube")}">▶ Video</a>` : ""}<span>asked by ${who(p)} · ${ago(p.created_at)}</span>${hiddenFlag(p)}</div></li>`).join(""));
        offset += PAGE;
        more.innerHTML = rows.length > PAGE ? '<button class="btn" id="more-btn">Show more</button>' : "";
        const mb = document.getElementById("more-btn"); if (mb) mb.onclick = page;
      } catch (e) { list.innerHTML = `<li class="empty">Could not load questions: ${esc(e.message)}</li>`; }
    }
    page();
    const go = () => { const u = new URL(location.href); const sv = document.getElementById("q-search").value.trim(), tv = document.getElementById("q-filter").value; sv ? u.searchParams.set("s", sv) : u.searchParams.delete("s"); tv ? u.searchParams.set("topic", tv) : u.searchParams.delete("topic"); history.pushState(null, "", u.pathname + u.search); renderList(); };
    document.getElementById("q-filter").onchange = go;
    let st; document.getElementById("q-search").oninput = () => { clearTimeout(st); st = setTimeout(go, 500); };
    const f = document.getElementById("ask-form");
    if (f) f.onsubmit = async (ev) => {
      ev.preventDefault();
      const msg = document.getElementById("ask-msg"), title = document.getElementById("q-title").value.trim(), body = document.getElementById("q-body").value.trim(), tp = document.getElementById("q-topic").value;
      msg.className = "msg err";
      if (title.length < 10) { msg.textContent = "Write a question of at least 10 characters."; return; }
      const why = checkText(title) || checkText(body); if (why) { msg.textContent = why; return; }
      const btn = f.querySelector("button[type=submit]"); btn.disabled = true; msg.className = "msg"; msg.textContent = "Posting…";
      try {
        const r = await api("qa_questions?select=id", { method: "POST", body: { title, body, topic: tp }, auth: true, prefer: "return=representation" });
        location.search = "?q=" + r[0].id;
      } catch (e) { msg.className = "msg err"; msg.textContent = e.message; btn.disabled = false; if (e.signin) openSignIn(); }
    };
  }

  async function renderQuestion(id) {
    const s = await session();
    const me = await loadMine();
    let qrow;
    try {
      const r = await api(`qa_questions?select=id,user_id,topic,title,body,answer_count,report_count,hidden,created_at,video_id,video_title,profiles(display_name,handle)&id=eq.${id}`, { auth: !!s });
      qrow = r && r[0];
    } catch (e) { root.innerHTML = `<p class="empty">Could not load the question: ${esc(e.message)}</p>`; return; }
    if (!qrow) { root.innerHTML = '<a class="back" href="./">← All questions</a><p class="empty">This question was removed or is hidden for review.</p>'; return; }
    document.title = qrow.title.slice(0, 70) + " · Ask · vlsideepdive labs";
    let answers = [];
    try { answers = await api(`qa_answers?select=id,user_id,body,report_count,hidden,created_at,profiles(display_name,handle)&question_id=eq.${id}&order=created_at.asc&limit=200`, { auth: !!s }); } catch {}
    root.innerHTML = `<a class="back" href="./">← All questions</a>
      <article class="card qfull"><h1>${esc(qrow.title)}</h1>
        <div class="qmeta"><span class="tag">${esc(topicName(qrow.topic))}</span><span>asked by ${who(qrow)} · ${ago(qrow.created_at)}</span>${hiddenFlag(qrow)}</div>
        ${qrow.body ? `<p class="body">${esc(qrow.body)}</p>` : ""}
        ${vlink(qrow)}
        ${postActions("q", qrow, me)}
      </article>
      ${videoCard(qrow)}
      <section class="answers"><h2>${answers.length} answer${answers.length === 1 ? "" : "s"}</h2>
        ${answers.length ? answers.map((a) => `<div class="card"><div class="qmeta"><span>${who(a)} · ${ago(a.created_at)}</span>${hiddenFlag(a)}</div><p class="body">${esc(a.body)}</p>${postActions("a", a, me)}</div>`).join("") : '<p class="empty">No answers yet. Know the answer? Share it.</p>'}
      </section>
      ${s ? (qrow.hidden ? '<p class="empty">This question is hidden for review, so new answers are closed.</p>' : `<form class="card form" id="ans-form" novalidate><label for="a-body">Your answer</label>
        <textarea id="a-body" maxlength="3000" placeholder="Explain the idea in your own words. Short code snippets are fine."></textarea>
        <div class="row"><span class="hint">No links, emails or phone numbers. Be kind.</span><button class="btn pri" type="submit">Post answer</button></div>
        <p class="msg" id="ans-msg" role="status"></p></form>`) : `<div class="card">${signInLink} to answer.</div>`}`;
    wireCommon();
    const f = document.getElementById("ans-form");
    if (f) f.onsubmit = async (ev) => {
      ev.preventDefault();
      const msg = document.getElementById("ans-msg"), body = document.getElementById("a-body").value.trim();
      msg.className = "msg err";
      if (body.length < 2) { msg.textContent = "Write an answer first."; return; }
      const why = checkText(body); if (why) { msg.textContent = why; return; }
      const btn = f.querySelector("button[type=submit]"); btn.disabled = true; msg.className = "msg"; msg.textContent = "Posting…";
      try { await api("qa_answers", { method: "POST", body: { question_id: qrow.id, body }, auth: true, prefer: "return=minimal" }); renderQuestion(id); }
      catch (e) { msg.className = "msg err"; msg.textContent = e.message; btn.disabled = false; if (e.signin) openSignIn(); }
    };
  }

  // Related vlsideepdive video: a thumbnail that loads the YouTube player only when clicked (no YouTube cookies before that).
  function vlink(q) {
    if (!q.video_id || !/^[A-Za-z0-9_-]{11}$/.test(q.video_id)) return "";
    return `<p class="vlink"><a href="https://www.youtube.com/watch?v=${q.video_id}" target="_blank" rel="noopener">▶ Watch the video answer: ${esc(q.video_title || "on YouTube")}</a></p>`;
  }
  function videoCard(q) {
    if (!q.video_id || !/^[A-Za-z0-9_-]{11}$/.test(q.video_id)) return "";
    const t = esc(q.video_title || "Watch the video on YouTube");
    return `<section class="vcard"><h2 class="sec-h">▶ Video answer</h2>
      <button class="vthumb" type="button" data-vid="${q.video_id}" aria-label="Play: ${t}"><img src="https://i.ytimg.com/vi/${q.video_id}/hqdefault.jpg" alt="" loading="lazy"><span class="vplay" aria-hidden="true">▶</span></button>
      <p class="vtitle"><a href="https://www.youtube.com/watch?v=${q.video_id}" target="_blank" rel="noopener">${t} ↗</a></p></section>`;
  }

  function wireCommon() {
    root.querySelectorAll("[data-vid]").forEach((b) => b.addEventListener("click", () => {
      const id = b.dataset.vid;
      if (!/^[A-Za-z0-9_-]{11}$/.test(id)) return;
      const f = document.createElement("iframe");
      f.src = `https://www.youtube-nocookie.com/embed/${id}?autoplay=1&rel=0`;
      f.title = "YouTube video"; f.allow = "autoplay; encrypted-media; picture-in-picture"; f.allowFullscreen = true; f.className = "vframe";
      b.replaceWith(f);
    }));
    root.querySelectorAll("[data-signin]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); openSignIn(); }));
    const table = (k) => (k === "q" ? "qa_questions" : "qa_answers");
    root.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
      const [k, id] = b.dataset.del.split(":");
      if (!confirm(k === "q" ? "Delete this question and all its answers? This cannot be undone." : "Delete this answer? This cannot be undone.")) return;
      b.disabled = true;
      try { await api(`${table(k)}?id=eq.${id}`, { method: "DELETE", auth: true, prefer: "return=minimal" }); k === "q" ? (location.search = "") : route(); }
      catch (e) { alert(e.message); b.disabled = false; }
    }));
    root.querySelectorAll("[data-hide]").forEach((b) => b.addEventListener("click", async () => {
      const [k, id, v] = b.dataset.hide.split(":");
      b.disabled = true;
      try { await api(`${table(k)}?id=eq.${id}`, { method: "PATCH", body: { hidden: v === "1" }, auth: true, prefer: "return=minimal" }); route(); }
      catch (e) { alert(e.message); b.disabled = false; }
    }));
    root.querySelectorAll("[data-report]").forEach((b) => b.addEventListener("click", () => {
      const [k, id] = b.dataset.report.split(":");
      const dlg = document.getElementById("rep");
      dlg.returnValue = "";
      dlg.onclose = async () => {
        if (dlg.returnValue !== "ok") return;
        const reason = (dlg.querySelector("input[name=r]:checked") || {}).value || "other";
        b.disabled = true;
        try { await api("qa_reports", { method: "POST", body: { kind: k, post_id: +id, reason }, auth: true, prefer: "return=minimal" }); myReports.add(k + id); b.outerHTML = '<span class="flag">Reported, thank you</span>'; }
        catch (e) { if (/duplicate/i.test(e.message)) b.outerHTML = '<span class="flag">Reported</span>'; else { alert(e.message); b.disabled = false; } }
      };
      dlg.showModal();
    }));
  }

  function route() {
    const id = new URLSearchParams(location.search).get("q");
    return /^\d{1,12}$/.test(id || "") ? renderQuestion(id) : renderList();
  }

  async function start() {
    try { const r = await fetch("/lb-config.json", { cache: "no-cache" }); if (r.ok) { const c = await r.json(); if (c.url && c.anonKey) cfg = c; } } catch {}
    if (!cfg) { root.innerHTML = '<p class="empty">The Q&amp;A board is not available right now.</p>'; return; }
    route();
  }
  window.addEventListener("popstate", route);
  // re-render when the user signs in or out (lb.js writes the session to localStorage)
  let last = JSON.stringify((readSession() || {}).user || null);
  setInterval(() => { const now = JSON.stringify((readSession() || {}).user || null); if (now !== last) { last = now; if (cfg) route(); } }, 1500);
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", start) : start();
})();
