/* Immediate payoff toast shown right after tapping want-to-go / seen.
   Shared by detail and nearby pages (home has its own inline copy).
   Needs static/mylist-dates.js for the remaining-days message. */
(function () {
  var SOON = 14;
  var T = {
    zh: {fav: '已加入想去', visited: '已記錄觀展', left: function (d) { return d === 0 ? '今天是最後一天' : '還剩 ' + d + ' 天'; }, soon: '，建議盡早安排', upcoming: '尚未開幕', n: function (n) { return '今年第 ' + n + ' 檔'; }, list: '我的清單 →'},
    ja: {fav: '行きたいに追加', visited: '観た展示を記録', left: function (d) { return d === 0 ? '今日が最終日' : 'あと' + d + '日'; }, soon: '。早めの予定がおすすめ', upcoming: '開幕前です', n: function (n) { return '今年' + n + '件目'; }, list: 'マイリスト →'},
    en: {fav: 'Saved', visited: 'Marked as seen', left: function (d) { return d === 0 ? 'Last day today' : d + ' days left'; }, soon: ' — plan it soon', upcoming: 'Not open yet', n: function (n) { return 'No. ' + n + ' this year'; }, list: 'My list →'}
  };
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function show(kind, dates, lang) {
    try {
      var t = T[lang]; if (!t) return;
      var detail = '';
      if (kind === 'fav') {
        var st = window.MylistDates ? MylistDates.classify(dates, MylistDates.taiwanDay()) : {status: 'unknown'};
        if (st.status === 'ongoing') detail = t.left(st.daysLeft) + (st.daysLeft <= SOON ? t.soon : '');
        else if (st.status === 'upcoming') detail = t.upcoming;
      } else {
        var v = {}; try { v = JSON.parse(localStorage.getItem('taiwan_art_visited') || '{}'); } catch (e) {}
        var yr = String(new Date().getFullYear()), n = 0;
        Object.keys(v).forEach(function (k) {
          var d = v[k] && typeof v[k] === 'object' ? v[k].date : v[k];
          if (String(d || '').indexOf(yr) === 0) n++;
        });
        if (n > 0) detail = t.n(n);
      }
      var el = document.getElementById('actionToast');
      if (!el) {
        el = document.createElement('div');
        el.id = 'actionToast';
        el.setAttribute('role', 'status');
        el.style.cssText = 'position:fixed;left:16px;right:16px;bottom:calc(var(--bn-h, 0px) + 16px + env(safe-area-inset-bottom));max-width:360px;margin:0 auto;background:#333;color:#fff;border-radius:12px;padding:10px 14px;z-index:9998;display:flex;align-items:center;gap:10px;font-size:0.82rem;box-shadow:0 4px 16px rgba(0,0,0,0.25);';
        document.body.appendChild(el);
      }
      var href = '/?lang=' + encodeURIComponent(lang) + '&open=mylist&from=toast';
      el.innerHTML = '<span style="flex:1;">' + (kind === 'fav' ? '♥ ' : '✓ ') + esc(t[kind]) + (detail ? '｜' + esc(detail) : '') + '</span>'
        + '<a href="' + href + '" id="actionToastList" style="flex-shrink:0;color:#fff;font-weight:700;text-decoration:underline;padding:8px 4px;">' + esc(t.list) + '</a>';
      el.style.display = 'flex';
      document.getElementById('actionToastList').onclick = function () {
        if (typeof gtag === 'function') gtag('event', 'action_toast_click', {kind: kind});
      };
      if (typeof gtag === 'function') gtag('event', 'action_toast_shown', {kind: kind});
      clearTimeout(window._actionToastTimer);
      window._actionToastTimer = setTimeout(function () { el.style.display = 'none'; }, 4500);
    } catch (e) {}
  }
  window.TanActionToast = {show: show};
})();
