(function () {
  'use strict';
  const allowed = {discover: ['bottom_nav', 'home_banner'], mylist: ['bottom_nav']};
  const viewed = new WeakSet();
  function emit(name, el) {
    const feature = el.dataset.featureEntry, placement = el.dataset.featurePlacement;
    if (!Object.prototype.hasOwnProperty.call(allowed, feature) || !allowed[feature].includes(placement)) return;
    try { if (typeof window.gtag === 'function') window.gtag('event', name, {feature, placement}); } catch (_) {}
  }
  function init() {
    const entries = document.querySelectorAll('[data-feature-entry][data-feature-placement]');
    if ('IntersectionObserver' in window) {
      const observer = new IntersectionObserver(records => {
        for (const r of records) {
          if (!r.isIntersecting || r.intersectionRatio < 0.5 || document.visibilityState !== 'visible' || viewed.has(r.target)) continue;
          viewed.add(r.target);
          emit('feature_entry_view', r.target);
          observer.unobserve(r.target);
        }
      }, {threshold: 0.5});
      entries.forEach(el => observer.observe(el));
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') entries.forEach(el => { if (!viewed.has(el)) { observer.unobserve(el); observer.observe(el); } });
      });
    }
    entries.forEach(el => el.addEventListener('click', () => emit('feature_entry_click', el), {capture: true}));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, {once: true}); else init();
})();
