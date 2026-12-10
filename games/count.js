// Count game visitors (learners) and players (hands-on learners) with the site's shared counters in /lb.js.
(function () {
  const s = document.createElement('script'); s.src = '/lb.js?v=1a9ef4c2b1'; s.defer = true; document.head.appendChild(s);
  let sent = false;
  function played(e) {
    if (sent || !e.target.closest || e.target.closest('a')) return;
    if (!e.target.closest('button,input,select,label,svg,canvas,[data-play]')) return;
    sent = true; (window.vddQ = window.vddQ || []).push('game');
  }
  if (!/^\/games\/(index\.html)?$/.test(location.pathname)) document.addEventListener('click', played, true);
})();
