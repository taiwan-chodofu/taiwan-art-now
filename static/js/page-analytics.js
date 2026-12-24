// Lightweight GA4 events for pages without their own tracking (trip planner,
// shared list; the essay pages have their own tracking in essay.js). Reads <body data-ga-page="...">. No personal data:
// only page type, region id and counts are sent.
(function () {
  'use strict';
  function send(name, params) {
    try { if (typeof window.gtag === 'function') window.gtag('event', name, params || {}); } catch (_) {}
  }
  function on(selector, name, params) {
    document.addEventListener('click', function (e) {
      var el = e.target.closest && e.target.closest(selector);
      if (el) send(name, typeof params === 'function' ? params(el) : params);
    }, true);
  }
  function init() {
    var body = document.body, page = body && body.dataset.gaPage;
    if (page === 'plan') {
      if (body.dataset.gaRegion) send('plan_view', {region: body.dataset.gaRegion, days: Number(body.dataset.gaDays || 0)});
      on('.venue a', 'plan_exhibition_click', function () { return {region: body.dataset.gaRegion || ''}; });
    } else if (page === 'shared_list') {
      send('shared_list_view', {count: Number(body.dataset.gaCount || 0)});
      on('a.row', 'shared_list_click');
      on('a.cta', 'shared_list_cta_click');
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, {once: true}); else init();
})();
