/**
 * Outbox -> Gmail relay (Claude Code -> ChatGPT direction).
 * Mirror image of gmail_to_github_relay.gs. Lives entirely in the owner's own
 * Google account (Apps Script). Needs NO GitHub token: it only reads a public
 * file from this public repo.
 *
 * What it does: every run, fetch docs/ai-handoff/outbox.md from the
 * ai-handoff/claude-outbox branch, find "## CC2GPT-NNNN" entries newer than
 * the last one already sent, and email each one to the owner's own Gmail
 * address with subject "CC2GPT - <Type> - CC2GPT-NNNN". ChatGPT reads it
 * through its own Gmail integration, the same way the TAN emails go the other
 * way.
 *
 * Setup: see docs/ai-handoff/outbox-to-gmail-relay-setup.md.
 *
 * Safety (same lessons as the inbound relay's 3 fixes):
 *  - FLOOR_ID: never send entries at or below this number (history is not
 *    re-sent). The first run therefore sends only 0004 and later.
 *  - MAX_PER_RUN: hard cap on emails per run, independent of the parser.
 *  - last_sent_id is stored in Script Properties and advanced only after
 *    GmailApp.sendEmail returned without throwing, one entry at a time.
 *  - Recipient is fixed to the script owner's own address; nothing is sent
 *    to any third party.
 */

var RAW_URL = 'https://raw.githubusercontent.com/taiwan-chodofu/taiwan-art-now/' +
  'ai-handoff/claude-outbox/docs/ai-handoff/outbox.md';
var FLOOR_ID = 3;        // CC2GPT-0001..0003 are history; do not send them
var MAX_PER_RUN = 5;     // safety cap
var MAX_BODY_CHARS = 30000;

function relayOutboxToGmail() {
  var props = PropertiesService.getScriptProperties();
  var lastSent = parseInt(props.getProperty('LAST_SENT_ID') || String(FLOOR_ID), 10);
  if (isNaN(lastSent) || lastSent < FLOOR_ID) { lastSent = FLOOR_ID; }

  // Cache-buster: raw.githubusercontent.com caches for a few minutes.
  var response = UrlFetchApp.fetch(RAW_URL + '?t=' + Date.now(), { muteHttpExceptions: true });
  if (response.getResponseCode() !== 200) {
    console.error('outbox fetch failed: ' + response.getResponseCode());
    return;
  }
  var text = response.getContentText();

  var entries = parseEntries_(text).filter(function (e) { return e.id > lastSent; });
  entries.sort(function (a, b) { return a.id - b.id; });
  entries = entries.slice(0, MAX_PER_RUN);

  var to = Session.getEffectiveUser().getEmail();
  entries.forEach(function (e) {
    var body = e.raw;
    if (body.length > MAX_BODY_CHARS) {
      body = body.substring(0, MAX_BODY_CHARS) + '\n\n[truncated by relay script]';
    }
    var subject = 'CC2GPT \u2014 ' + (e.type || 'message') + ' \u2014 ' + e.label;
    GmailApp.sendEmail(to, subject, body);
    props.setProperty('LAST_SENT_ID', String(e.id)); // only after a successful send
  });
}

function parseEntries_(text) {
  var parts = text.split(/^## (CC2GPT-\d+)\s*$/m);
  var out = [];
  // split with a capture group returns [pre, label1, body1, label2, body2, ...]
  for (var i = 1; i + 1 < parts.length; i += 2) {
    var label = parts[i];
    var body = parts[i + 1].replace(/^\s+|\s+$/g, '');
    var typeMatch = body.match(/^Type:\s*(.+)$/m);
    out.push({
      label: label,
      id: parseInt(label.replace('CC2GPT-', ''), 10),
      type: typeMatch ? typeMatch[1].trim() : '',
      raw: '## ' + label + '\n' + body
    });
  }
  return out;
}
