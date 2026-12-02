// Bridges Messenger favorites/visited sync, status and unsubscribe to the
// session-cookie-authenticated /api/private-subscribers/* routes, falling
// back to the legacy ref-based /api/subscribers/* routes for browsers that
// haven't completed /connect-devices yet. Remove the legacy fallback once
// every real subscriber has migrated (see docs/security/ADAPTER_README.md).
(function (global) {
  function syncMessenger(ref, favs, visited) {
    fetch('/api/private-subscribers/sync', {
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
    fetch('/api/private-subscribers/status', { credentials: 'same-origin' })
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
