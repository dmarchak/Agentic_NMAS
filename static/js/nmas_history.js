/* History's two remote buttons (NSOT_GUI_BRIEF 3.4; routes/v2.py): Push now
 * (POST /remote/push, gated publish_remote) and Verify the remote
 * (POST /remote/verify, read-only). Each is busy ON ITSELF until the server
 * answers; then it says the answer beside itself in a few words. A push also
 * re-reads the remote, whose announcement (`remote`) redraws the header.
 *
 * ES5, Alpine's CSP build: getters and argument-free methods only, every
 * data-* attribute read from `$root` (C243's rule). `remoteOutcome` is PURE,
 * executed in duktape by tests/test_history_v2.py.
 */
(function (root) {
  'use strict';

  /* PURE. The words for an answer: *kind* "push" or "verify", *status* the
     HTTP status, *body* the parsed JSON (or null). */
  function remoteOutcome(kind, status, body) {
    if (!body) return {ok: false, words: 'No answer the page could read (HTTP ' + status + ')'};
    if (kind === 'verify') {
      var checks = body.checks || [];
      if (body.ok) return {ok: true, words: 'Verified: ' + checks.length + ' of ' + checks.length + ' checks passed'};
      /* Each failed check with its own remedy, the `fix` its check wrote (C1016). */
      var bad = [];
      for (var i = 0; i < checks.length; i++) {
        if (!checks[i].ok) bad.push(checks[i].name + (checks[i].detail ? ' (' + checks[i].detail + ')' : '')
                                    + (checks[i].fix ? '. To fix: ' + checks[i].fix : ''));
      }
      return {ok: false, words: body.error ? body.error : 'Not verified: ' + bad.join('; ')};
    }
    /* A tag the push named and could not send is a partial, never green (C328): it is kept
       to send at the next push. */
    var unsent = (body && body.tags_not_sent) || [];
    if (status === 200 && body.ok && unsent.length) {
      return {ok: false, words: 'Pushed the branch; not sent, kept for the next push: ' + unsent.join(', ')};
    }
    if (status === 200 && body.ok) return {ok: true, words: 'Pushed'};
    return {ok: false, words: 'Not pushed: ' + (body.error || body.reason || ('HTTP ' + status))};
  }

  /* The answer goes OUTSIDE the live header when the page has the slot (#hist-remote-answer,
     C2268): the push's own `remote` announcement redraws the header, and an answer beside the
     button went with it. Without the slot (the header drawn alone), beside the button. */
  function answer(self, ok, words) {
    var slot = root.document && root.document.getElementById('hist-remote-answer');
    if (!slot) { self.good = ok; self.said = words; return; }
    slot.textContent = words;
    slot.className = 'remote-said ' + (ok ? 'ok' : 'bad');
    slot.hidden = false;
    self.said = '';
  }

  function register() {
    root.Alpine.data('remotePost', function () {
      return {
        busy: false, said: '', good: false,
        get label() {
          return this.busy ? this.$root.getAttribute('data-busy') : this.$root.getAttribute('data-label');
        },
        get saidClass() { return this.good ? 'remote-said ok' : 'remote-said bad'; },
        go: function () {
          var self = this, el = self.$root;
          if (self.busy) return;
          self.busy = true;
          self.said = '';
          root.fetch(el.getAttribute('data-url'), {
            method: 'POST', headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
            body: '{}'
          }).then(function (r) {
            return r.json().then(function (b) { return remoteOutcome(el.getAttribute('data-kind'), r.status, b); },
                                 function () { return remoteOutcome(el.getAttribute('data-kind'), r.status, null); });
          }).then(function (o) {
            self.busy = false;
            answer(self, o.ok, o.words);
          }, function (e) {
            self.busy = false;
            answer(self, false, 'The request did not reach the server (' + e + ')');
          });
        }
      };
    });
  }

  root.NMAS_HISTORY = {remoteOutcome: remoteOutcome};
  if (root.document && root.document.addEventListener) {
    root.document.addEventListener('alpine:init', register);
  }
})(typeof window !== 'undefined' ? window : this);
