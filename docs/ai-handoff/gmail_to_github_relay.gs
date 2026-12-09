/**
 * Gmail -> GitHub relay for "TAN -" subject emails.
 * Lives entirely in the owner's own Google account (Apps Script).
 * Never shares Gmail access with anything outside this script.
 *
 * Setup: see docs/ai-handoff/gmail-to-github-relay-setup.md in this repo.
 *
 * Required Script Properties (Project Settings -> Script Properties):
 *   GITHUB_PAT           - fine-grained PAT, this repo only, Issues: Read/Write only
 *   RELAY_ISSUE_NUMBER   - the issue number created for this relay (e.g. "168")
 *
 * 2026-12-09 fix #1: the original query matched on subject text alone
 * ("TAN -"), which falsely matched a LinkedIn notification containing the
 * substring "Tan - Executive Director" and relayed it as a false positive.
 * Restricting to the owner's own sender address (RELAY_SENDER) closes that
 * hole and is more reliable than trying to match an exact dash character.
 *
 * 2026-12-09 fix #2: the query also required is:unread, using "already read"
 * as the "already relayed" signal. That conflated the owner's own act of
 * opening/reading the email (to check it, forward it, etc.) with the
 * script's own completion state -- a real test email was read by the owner
 * before the script ran, silently fell out of the query forever, and never
 * got relayed. Read/unread status has been removed from the query entirely;
 * the LABEL_NAME label (applied only after a successful GitHub post) is now
 * the sole "already relayed" signal.
 *
 * 2026-12-09 fix #3: removing is:unread (fix #2) had a side effect -- the
 * query then matched every "TAN" email ever sent in this project's history
 * (none of them had the tan-relayed label yet, since the label is new).
 * The script started bulk-relaying that entire backlog in one run, hammered
 * the GitHub API in a tight loop, and failed partway with
 * "Exception: Address unavailable" (api.github.com). No backlog item
 * actually got posted (verified: comment count on the issue stayed at 1),
 * but this was an unintended near-backfill, not a design goal. RELAY_SINCE
 * bounds the query to emails from the day this relay went live, and
 * MAX_THREADS_PER_RUN caps the worst case for any future run regardless of
 * query, so a bug like this fails small instead of large.
 */

var REPO = 'taiwan-chodofu/taiwan-art-now';
var RELAY_SENDER = 'gkawashima5@gmail.com';
var LABEL_NAME = 'tan-relayed';
var RELAY_SINCE = '2026/12/09'; // relay went live this day; do not relay older history
var MAX_THREADS_PER_RUN = 20; // safety cap, independent of the query above
var GMAIL_QUERY = 'subject:TAN from:' + RELAY_SENDER + ' in:inbox -label:' + LABEL_NAME +
  ' after:' + RELAY_SINCE;

function relayTanEmailsToGitHub() {
  var props = PropertiesService.getScriptProperties();
  var token = props.getProperty('GITHUB_PAT');
  var issueNumber = props.getProperty('RELAY_ISSUE_NUMBER');

  if (!token || !issueNumber) {
    throw new Error('Missing GITHUB_PAT or RELAY_ISSUE_NUMBER script property. ' +
      'Set both in Project Settings -> Script Properties before running.');
  }

  var label = GmailApp.getUserLabelByName(LABEL_NAME) || GmailApp.createLabel(LABEL_NAME);
  var threads = GmailApp.search(GMAIL_QUERY).slice(0, MAX_THREADS_PER_RUN);

  threads.forEach(function (thread) {
    var messages = thread.getMessages();
    var allOk = true;

    messages.forEach(function (msg) {
      var subject = msg.getSubject();
      var sentAt = msg.getDate().toISOString();
      var body = msg.getPlainBody();

      // Keep the comment body reasonable in size; GitHub comments have a cap.
      var MAX_BODY_CHARS = 60000;
      if (body.length > MAX_BODY_CHARS) {
        body = body.substring(0, MAX_BODY_CHARS) + '\n\n[truncated by relay script]';
      }

      var commentBody =
        '**' + subject + '**\n\n' +
        'Relayed-at (script run, UTC): ' + new Date().toISOString() + '\n' +
        'Email-sent-at (UTC): ' + sentAt + '\n\n' +
        '---\n\n' + body;

      var url = 'https://api.github.com/repos/' + REPO + '/issues/' + issueNumber + '/comments';
      var response = UrlFetchApp.fetch(url, {
        method: 'post',
        contentType: 'application/json',
        headers: { 'Authorization': 'token ' + token },
        payload: JSON.stringify({ body: commentBody }),
        muteHttpExceptions: true,
      });

      var code = response.getResponseCode();
      if (!(code >= 200 && code < 300)) {
        allOk = false;
        console.error('GitHub comment post failed (' + code + '): ' + response.getContentText());
      }
    });

    // Only label (and thus exclude from future searches) once every message
    // in the thread was successfully relayed. A failed post leaves the
    // thread unlabeled so it is retried on the next run, regardless of
    // whether the owner has read it in the meantime.
    if (allOk) {
      thread.addLabel(label);
    }
  });
}
