// vlsideepdive games kit: header, levels, goal bar, win state, saved progress.
window.GK = (function () {
  let cfg = null, cur = 0, done = [], won = false;
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const key = () => 'gk-done-' + cfg.id;
  function save() { try { localStorage.setItem(key(), JSON.stringify(done)); } catch (e) {} }
  function mount(c) {
    cfg = c;
    try { const v = JSON.parse(localStorage.getItem(key()) || '[]'); if (Array.isArray(v)) done = v; } catch (e) {}
    const top = document.getElementById('gk-top');
    top.innerHTML = `<a class="gk-back" href="/games/">← All games</a>
      <div class="gk-head"><div><h1>${esc(c.title)}</h1><p>${c.lede}</p></div><nav class="gk-lv" aria-label="Levels"></nav></div>
      <div class="gk-goal"><div class="gk-n"></div><div><b class="gk-t"></b><span class="gk-d"></span></div>
      <div class="row"><div class="gk-badge" role="status">In progress</div><button class="btn sm gk-next" hidden>Next level →</button></div></div>`;
    const vids = c.videos || (c.video ? [c.video] : []);
    if (vids.length || c.udemy) {
      const band = document.createElement('div');
      band.className = 'gk-band';
      band.innerHTML = `<div class="gk-media">${vids.length ? `<div class="gk-vids">${vids.map(v => `<a class="gk-yt" href="https://www.youtube.com/watch?v=${v.id}" target="_blank" rel="noopener">
          <span class="gk-thumb"><img src="https://i.ytimg.com/vi/${v.id}/hqdefault.jpg" alt="" loading="lazy"><span class="gk-play" aria-hidden="true"></span></span>
          <span class="gk-yt-txt"><small>Watch the lesson on YouTube</small><b>${esc(v.title)}</b><span class="gk-ytbtn">▶ Watch on YouTube</span></span></a>`).join('')}</div>` : ''}
        ${c.udemy ? `<a class="gk-ud" href="${c.udemy.href}" target="_blank" rel="noopener"><small>Need a certificate?</small><b>${esc(c.udemy.title)}</b><span>The games and labs stay free. For a certificate of completion, Q&amp;A with Vikas and lifetime access, take the full course on Udemy.</span><span class="gk-udbtn">Take the course on Udemy ↗</span></a>` : ''}</div>`;
      const learn = document.querySelector('.learn');
      const anchor = learn ? learn.closest('.gk-band') : null;
      if (anchor) anchor.parentNode.insertBefore(band, anchor); else document.body.appendChild(band);
    }
    top.querySelector('.gk-next').onclick = () => load(Math.min(cur + 1, cfg.levels.length - 1));
    const m = location.hash.match(/^#level-(\d+)$/);
    const start = m ? Math.min(Math.max(+m[1] - 1, 0), c.levels.length - 1) : 0;
    load(start);
    window.addEventListener('hashchange', () => { const n = location.hash.match(/^#level-(\d+)$/); if (n && +n[1] - 1 !== cur) load(Math.min(Math.max(+n[1] - 1, 0), cfg.levels.length - 1)); });
  }
  function nav() {
    const el = document.querySelector('.gk-lv');
    el.innerHTML = cfg.levels.map((l, i) => `<button data-i="${i}" aria-current="${i === cur}" class="${done.includes(i) ? 'done' : ''}">${i + 1}. ${esc(l.t)}</button>`).join('');
    el.querySelectorAll('button').forEach(b => b.onclick = () => load(+b.dataset.i));
  }
  function load(i) {
    cur = i; won = false;
    const L = cfg.levels[i];
    document.querySelector('.gk-n').textContent = i + 1;
    document.querySelector('.gk-t').textContent = L.t;
    document.querySelector('.gk-d').innerHTML = L.d;
    setBadge(false);
    try { history.replaceState(null, '', '#level-' + (i + 1)); } catch (e) {}
    nav();
    cfg.onLevel(i, L);
  }
  function setBadge(ok) {
    const b = document.querySelector('.gk-badge'), n = document.querySelector('.gk-next');
    b.textContent = ok ? 'Level complete' : 'In progress';
    b.className = 'gk-badge' + (ok ? ' win' : '');
    n.hidden = !(ok && cur < cfg.levels.length - 1);
  }
  function win(ok) {
    ok = !!ok;
    if (ok === won) return;
    won = ok; setBadge(ok);
    if (ok && !done.includes(cur)) { done.push(cur); save(); nav(); }
  }
  // Format helpers
  const ns = (v, d = 2) => (v < -1e-9 ? '−' : '') + Math.abs(v).toFixed(d) + ' ns';
  const ps = v => (v < -1e-9 ? '−' : '') + Math.abs(Math.round(v)) + ' ps';
  return { mount, load, win, esc, ns, ps, level: () => cur };
})();
