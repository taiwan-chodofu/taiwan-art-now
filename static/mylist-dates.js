/* Pure display-only date model. No storage, DOM or network access. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.MylistDates = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  function day(y, m, d) {
    const t = Date.UTC(y, m - 1, d);
    const v = new Date(t);
    return v.getUTCFullYear() === y && v.getUTCMonth() === m - 1 &&
      v.getUTCDate() === d ? t / 86400000 : null;
  }
  function parse(value) {
    const s = String(value || '').trim();
    if (/^(常設展覽|常設展|Permanent exhibition)$/i.test(s)) return {kind: 'permanent'};
    const m = s.match(/^(\d{4})[./-](\d{1,2})[./-](\d{1,2})\s*[-–—～~至]\s*(\d{4})[./-](\d{1,2})[./-](\d{1,2})$/);
    if (!m) return {kind: 'unknown'};
    const start = day(+m[1], +m[2], +m[3]);
    const end = day(+m[4], +m[5], +m[6]);
    return start === null || end === null || start > end ? {kind: 'unknown'} : {kind: 'range', start, end};
  }
  function classify(value, today) {
    const p = parse(value);
    if (p.kind !== 'range') return {status: p.kind};
    if (!Number.isInteger(today)) return {status: 'unknown'};
    return {status: today < p.start ? 'upcoming' : today > p.end ? 'ended' : 'ongoing',
      start: p.start, end: p.end, daysLeft: p.end - today};
  }
  function partition(items, today) {
    const active = [], ended = [];
    for (const item of items) {
      const state = classify(item.data ? item.data.dates : item.dates, today);
      (state.status === 'ended' ? ended : active).push({item, state});
    }
    const rank = {ongoing: 0, upcoming: 1, permanent: 2, unknown: 3};
    active.sort((a,b) => rank[a.state.status] - rank[b.state.status] ||
      (a.state.status === 'ongoing' ? a.state.end - b.state.end :
       a.state.status === 'upcoming' ? a.state.start - b.state.start : 0));
    ended.sort((a,b) => b.state.end - a.state.end);
    return {active: active.map(x => x.item), ended: ended.map(x => x.item)};
  }
  function taiwanDay(now = new Date()) {
    const parts = new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Taipei', year: 'numeric', month: 'numeric', day: 'numeric'
    }).formatToParts(now);
    const values = Object.fromEntries(parts.map(p => [p.type, p.value]));
    return day(+values.year, +values.month, +values.day);
  }
  return {day, parse, classify, partition, taiwanDay};
});
