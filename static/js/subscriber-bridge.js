// Bridges Messenger favorites/visited sync, status and unsubscribe to the
// session-cookie-authenticated /api/private-subscribers/* routes, falling
// back to the legacy ref-based /api/subscribers/* routes for browsers that
// haven't completed /connect-devices yet. Remove the legacy fallback once
// every real subscriber has migrated (see docs/security/ADAPTER_README.md).
(function (global) {
  // When the private store is unreachable (e.g. a paused free-tier database)
  // every call would otherwise hold a server thread for seconds. Give up fast
  // and skip the private routes for a few minutes.
  var DOWN_KEY = 'tan_private_api_down_until';
  function privateDown() {
    try { return Number(sessionStorage.getItem(DOWN_KEY) || 0) > Date.now(); } catch (e) { return false; }
  }
  function markDown() {
    try { sessionStorage.setItem(DOWN_KEY, String(Date.now() + 5 * 60 * 1000)); } catch (e) {}
  }
  function timedFetch(url, opts, ms) {
    var ctl = typeof AbortController === 'function' ? new AbortController() : null;
    var timer = ctl ? setTimeout(function () { ctl.abort(); }, ms || 5000) : null;
    var o = opts || {};
    if (ctl) o.signal = ctl.signal;
    return fetch(url, o).then(function (r) {
      if (timer) clearTimeout(timer);
      if (r.status >= 500) markDown();
      return r;
    }, function (e) {
      if (timer) clearTimeout(timer);
      markDown();
      throw e;
    });
  }
  function syncMessenger(ref, favs, visited) {
    if (privateDown()) return;
    timedFetch('/api/private-subscribers/sync', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ favs: favs, visited: visited })
    }).then(function (r) {
      if (r.ok || !ref) return;
      return fetch('/api/subscribers/sync', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ref: ref, favs: favs, visited: visited })
      });
    }).catch(function () {});
  }

  function checkStatus(ref, onResult) {
    var first = privateDown() ? Promise.reject(0) : timedFetch('/api/private-subscribers/status', { credentials: 'same-origin' });
    first
      .then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); })
      .then(onResult)
      .catch(function () {
        if (!ref) { onResult({ subscribed: false }); return; }
        fetch('/api/subscribers/status?ref=' + encodeURIComponent(ref))
          .then(function (r) { return r.json(); })
          .then(onResult)
          .catch(function () { onResult({ subscribed: false }); });
      });
  }

  function unsubscribe(ref) {
    return fetch('/api/private-subscribers/unsubscribe', {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' }, body: '{}'
    }).then(function (r) {
      if (r.ok || !ref) return;
      return fetch('/api/subscribers/unsubscribe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ref: ref })
      });
    }).catch(function () {});
  }

  global.TanSubscriberBridge = { syncMessenger: syncMessenger, checkStatus: checkStatus, unsubscribe: unsubscribe };
})(window);
