// Regression test for the showPwaFab() initialization-order ReferenceError.
// Extracts the real "PWA Install Prompt" IIFE from templates/index.html
// (not a reimplementation) and drives it across repeated page loads to
// simulate the 1st, 2nd, 3rd and 4th+ page views within one browser session,
// the same way sessionStorage-backed view counting works in production.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');

function extractPwaInstallScript() {
  const raw = fs.readFileSync(path.resolve(__dirname, '../templates/index.html'), 'utf8');
  const begin = raw.indexOf('  // PWA Install Prompt');
  if (begin < 0) throw new Error('PWA Install Prompt block not found');
  const end = raw.indexOf('})();', begin);
  if (end < 0) throw new Error('PWA Install Prompt block close not found');
  let block = raw.slice(begin, end + '})();'.length);
  // The real block interpolates {{ current_lang }} into a query string;
  // substitute a fixed value the same way Jinja would for a real request.
  block = block.replace(/\{\{\s*current_lang\s*\}\}/g, 'ja');
  return block;
}

function page_html(script) {
  return '<!doctype html><meta charset="utf-8"><title>pwa-fab-init-order fixture</title><script>' + script + '</script>';
}

async function withServer(script, fn) {
  const server = http.createServer((req, res) => {
    if (req.url.startsWith('/add-to-home')) {
      res.writeHead(200, { 'Content-Type': 'text/html' });
      res.end('<!doctype html><title>add-to-home</title>ok');
      return;
    }
    res.writeHead(200, { 'Content-Type': 'text/html' });
    res.end(page_html(script));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address();
  try {
    await fn('http://127.0.0.1:' + port + '/');
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
}

async function loadAndInspect(page, url) {
  const errors = [];
  const onError = (e) => errors.push(String(e));
  page.on('pageerror', onError);
  try {
    await page.goto(url, { waitUntil: 'load' });
  } finally {
    page.off('pageerror', onError);
  }
  const state = await page.evaluate(() => ({
    hasShowPwaFab: typeof window.showPwaFab === 'function',
    hasShowPWAInstall: typeof window.showPWAInstall === 'function',
    views: sessionStorage.getItem('taiwan_art_views'),
    visitedBefore: localStorage.getItem('taiwan_art_visited_before'),
    gtagCalls: window.__gtagCalls || [],
  }));
  return { errors, state };
}

(async () => {
  const script = extractPwaInstallScript();
  const browser = await chromium.launch();
  try {
    // --- Core regression: views 1, 2, 3, 4, 5 must never throw, and must
    // always leave both functions defined after the IIFE runs. ---
    await withServer(script, async (url) => {
      const page = await browser.newPage();
      await page.addInitScript(() => {
        window.__gtagCalls = [];
        window.gtag = (...args) => window.__gtagCalls.push(args);
      });

      for (let view = 1; view <= 5; view++) {
        const { errors, state } = await loadAndInspect(page, url);
        assert.deepEqual(errors, [], `view ${view}: no uncaught errors (got: ${errors.join('; ')})`);
        assert.equal(state.hasShowPwaFab, true, `view ${view}: window.showPwaFab must be defined`);
        assert.equal(state.hasShowPWAInstall, true, `view ${view}: window.showPWAInstall must be defined`);
        assert.equal(state.views, String(view), `view ${view}: sessionStorage view counter`);
        assert.equal(state.visitedBefore, '1', `view ${view}: taiwan_art_visited_before must be set every load`);
        // Fixing the crash must not introduce any new analytics calls --
        // nothing in this IIFE calls gtag() merely from loading/counting a
        // page view, regardless of view count.
        assert.deepEqual(state.gtagCalls, [], `view ${view}: no gtag() calls from page load alone`);
      }
      await page.close();
    });
    console.log('PASS: views 1-5 never throw; showPwaFab/showPWAInstall defined every time; no spurious analytics');

    // --- Eligibility unchanged: prior dismissal still short-circuits the
    // whole IIFE (neither function gets defined), exactly as before the fix. ---
    await withServer(script, async (url) => {
      const page = await browser.newPage();
      await page.addInitScript(() => {
        localStorage.setItem('taiwan_art_pwa_dismissed', '1');
      });
      const { errors, state } = await loadAndInspect(page, url);
      assert.deepEqual(errors, []);
      assert.equal(state.hasShowPwaFab, false, 'dismissed: showPwaFab must stay undefined');
      assert.equal(state.hasShowPWAInstall, false, 'dismissed: showPWAInstall must stay undefined');
      await page.close();
    });
    console.log('PASS: prior dismissal still short-circuits the whole prompt (unchanged)');

    // --- Eligibility unchanged: standalone/installed mode still
    // short-circuits the whole IIFE. ---
    await withServer(script, async (url) => {
      const page = await browser.newPage();
      await page.addInitScript(() => {
        const realMatchMedia = window.matchMedia.bind(window);
        window.matchMedia = (q) => {
          if (q === '(display-mode: standalone)') return { matches: true };
          return realMatchMedia(q);
        };
      });
      const { errors, state } = await loadAndInspect(page, url);
      assert.deepEqual(errors, []);
      assert.equal(state.hasShowPwaFab, false, 'standalone: showPwaFab must stay undefined');
      assert.equal(state.hasShowPWAInstall, false, 'standalone: showPWAInstall must stay undefined');
      await page.close();
    });
    console.log('PASS: standalone/installed mode still short-circuits the whole prompt (unchanged)');

    // --- Analytics path unchanged: once reachable (view 3+, the exact
    // case the bug broke), the existing showPWAInstall() fallback path
    // (no deferredPrompt => redirect + gtag) still fires the same event
    // it always did. This is the regression that mattered in production:
    // before the fix, this path was unreachable from view 3 onward because
    // showPWAInstall was never assigned.
    //
    // gtag() fires synchronously just before window.location.href navigates
    // away, so the call must be recorded outside the page's own JS context
    // (which gets torn down by the navigation) -- an exposed Node-side
    // function survives that, a page-global array would not. ---
    await withServer(script, async (url) => {
      const page = await browser.newPage();
      const gtagLog = [];
      await page.exposeFunction('__recordGtag', (...args) => gtagLog.push(args));
      await page.addInitScript(() => {
        window.gtag = (...args) => window.__recordGtag(...args);
      });
      // Reach view 3 first (the previously-crashing view count).
      await loadAndInspect(page, url);
      await loadAndInspect(page, url);
      await loadAndInspect(page, url);
      gtagLog.length = 0;
      await Promise.all([
        page.waitForURL(/\/add-to-home/),
        page.evaluate(() => window.showPWAInstall()),
      ]);
      assert.equal(gtagLog.length, 1, 'exactly one gtag call from the install-prompt-shown path');
      assert.equal(gtagLog[0][1], 'pwa_prompt_shown', 'existing event name unchanged');
      assert.ok(page.url().includes('/add-to-home'), 'existing redirect target unchanged');
      await page.close();
    });
    console.log('PASS: showPWAInstall() fallback path (analytics + redirect) now reachable from view 3+, behavior unchanged');

    console.log('All PWA init-order regression checks passed');
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
