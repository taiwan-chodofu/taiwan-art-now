/**
 * Gmail -> GitHub relay for "TAN -" subject emails.
 * Lives entirely in the owner's own Google account (Apps Script).
 * Never shares Gmail access with anything outside this script.
 *
 * Setup: see docs/ai-handoff/gmail-to-github-relay-setup.md in this repo.
 *
 * Required Script Properties (Project Settings -> Script Properties):
 *   GITHUB_PAT           - fine-grained PAT, this repo only, Issues: Read/Write only
 *   RELAY_ISSUE_NUMBER    - the issue number created for this relay (e.g. "168")
 */

var REPO = 'taiwan-chodofu/taiwan-art-now';
var GMAIL_QUERY = 'subject:"TAN -" is:unread in:inbox';
var LABEL_NAME = 'tan-relayed';

function relayTanEmailsToGitHub() {
  var props = PropertiesService.getScriptProperties();
  var token = props.getProperty('GITHUB_PAT');
  var issueNumber = props.getProperty('RELAY_ISSUE_NUMBER');

  if (!token || !issueNumber) {
    throw new Error('Missing GITHUB_PAT or RELAY_ISSUE_NUMBER script property. ' +
      'Set both in Project Settings -> Script Properties before running.');
  }

  var label = GmailApp.getUserLabelByName(LABEL_NAME) || GmailApp.createLabel(LABEL_NAME);
  var threads = GmailApp.search(GMAIL_QUERY);

  threads.forEach(function (thread) {
    var messages = thread.getMessages();
    var relayedAny = false;

    messages.forEach(function (msg) {
      if (!msg.isUnread()) return;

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
      if (code >= 200 && code < 300) {
        msg.markRead();
        relayedAny = true;
      } else {
        // Leave unread so it is retried next run; log for manual inspection.
        console.error('GitHub comment post failed (' + code + '): ' + response.getContentText());
      }
    });

    if (relayedAny) {
      thread.addLabel(label);
    }
  });
}
