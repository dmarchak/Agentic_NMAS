/* The Update button's page (modules/update_op.py; docs/UPDATE.md).
 *
 * Every stage is visible (the operator, 2026-09-30, after the first real run
 * failed without a word):
 *   click     the button is busy on itself, "Sending the request…" (htmx);
 *   refused   the reason, on the page, and the button back (the server draws
 *             the panel again with it);
 *   accepted  a STEPPER drawn from the updater's own steps (its record names
 *             the step it is on), with the seconds on the step running;
 *   outcome   the last step done or failed with its reason, then a reload
 *             that draws "The last update".
 * It waits on FACTS, never a timer: /health's commit and the updater's record.
 *
 * THE CONFIRM IS NOT HERE (C850, Stage 7 acceptance criterion 6): Update, Stop
 * waiting and "It is done" are htmx posts in templates/v2/_update.html, each
 * answered by the panel drawn again (routes/update.py). This file FOLLOWS what
 * the answer draws: a request (`data-follow-id`) through the updater's record
 * and /health while the app restarts under it, and a wait for CI.
 *
 * WIRING, the first run's defect: a component's data-* attributes are read
 * from `$root` (the x-data element). `$el` is the element carrying the
 * directive, so the button's `x-bind:disabled` read `data-selectable` from the
 * button, found nothing, and disabled it: a click that did nothing and said
 * nothing. tests/test_update_button.py holds the rule for every v2 component
 * and clicks the shipped button in a real browser where one is available.
 *
 * ES5, Alpine's CSP build (getters and argument-free methods only). The logic
 * is `stepStates`, PURE, executed in duktape by the tests.
 */
(function (root) {
  'use strict';

  var TERMINAL = ['updated', 'updated_partly', 'refused', 'rolled_back', 'rollback_failed', 'failed',
                  'not_ready'];

  /* PURE. Each step's state (done, current, failed, pending) and its note,
     from what the page last read. *keys*: the stepper's steps in order, from
     'request' to 'running'; *health*: /health's body or null (restarting);
     *status*: /update/status's body or null; *id*: the request made here. */
  function stepStates(keys, target, id, health, status, elapsedS, timeoutS) {
    var s = Math.round(elapsedS);
    var o = status && status.outcome && status.outcome.state === 'ok' ? status.outcome.value : null;
    var mine = !!(o && o.id === id);
    var words = (status && status.outcome_words) || {};
    var st = {};
    var i;
    for (i = 0; i < keys.length; i++) st[keys[i]] = {state: 'pending', note: ''};
    st.request = {state: 'done', note: ''};
    function upTo(key, state, note) {
      var k = keys.indexOf(key);
      for (var j = 0; j < keys.length; j++) {
        if (j < k) st[keys[j]] = {state: 'done', note: ''};
      }
      if (k >= 0) st[key] = {state: state, note: note || ''};
    }
    // After a failure every later step is NOT REACHED, never a bare pending
    // line: the first real run listed 'Running 4e40bd05b4' under a failure at
    // step 3 with nothing saying it never happened (C246).
    function failAt(key, note) {
      upTo(key, 'failed', 'failed: ' + (note || 'no reason recorded'));
      var k = keys.indexOf(key);
      for (var j = k + 1; j < keys.length; j++) st[keys[j]] = {state: 'not_reached', note: 'not reached'};
    }
    var short = String(target || '').slice(0, 10);
    // C1404: the app runs the target and another unit of the checkout may not; that update is
    // drawn by its outcome below, never as a plain Updated. C2514: nor is a target that runs
    // and says it is not ready yet (`ready: false`); a /health with no `ready` predates it.
    var warming = !!(health && health.commit === target && health.ready === false);
    // C2339: nor while this request's updater still runs: its page smoke comes after the
    // target answers, and a red one rolls the target back.
    if (health && health.commit === target && !warming &&
        (!mine || (o.outcome !== 'rolled_back' && o.outcome !== 'updated_partly' &&
                   o.outcome !== 'not_ready' && o.outcome !== 'running'))) {
      upTo('running', 'done', 'running ' + short);
      return {steps: st, done: true, reload: true, failed: false,
              words: 'Updated: the app runs ' + short + '. Reloading…'};
    }
    if (mine && TERMINAL.indexOf(o.outcome) >= 0) {
      var at = o.step && keys.indexOf(o.step) >= 0 ? o.step : 'started';
      if (o.outcome === 'updated') {
        upTo('running', 'done', 'running ' + short);
        return {steps: st, done: true, reload: true, failed: false,
                words: 'Updated: the app runs ' + short + '. Reloading…'};
      }
      if (o.outcome === 'updated_partly') {
        upTo('running', 'done', 'running ' + short);
        return {steps: st, done: true, reload: false, failed: true,
                words: 'The update ' + (words[o.outcome] || o.outcome) + ': ' + (o.reason || 'no reason recorded')};
      }
      failAt(at, o.reason || '');
      return {steps: st, done: true, reload: false, failed: true,
              words: 'The update ' + (words[o.outcome] || o.outcome) + ': ' + (o.reason || 'no reason recorded')};
    }
    if (warming) {
      // The target runs and is warming: the step it is on, with /health's own reason.
      upTo('ready', 'current', (health.not_ready || 'warming') + ', ' + s + ' s');
      return {steps: st, done: false, reload: false, failed: false, words: ''};
    }
    if (s >= timeoutS) {
      failAt(mine && o.step ? o.step : 'started',
           'no word from the updater in ' + Math.round(timeoutS / 60) + ' min, its unit\'s own limit');
      return {steps: st, done: true, reload: false, failed: true,
              words: 'The updater has not reported. On the host: journalctl -u nmas-update.service -n 50'};
    }
    if (mine && o.outcome === 'running') {
      var step = keys.indexOf(o.step) >= 0 ? o.step : 'started';
      upTo(step, 'current', step === 'wait' || step === 'restart' ? s + ' s' : '');
      if (!health && (step === 'restart' || step === 'wait')) {
        st[step].note = 'the app is restarting, ' + s + ' s';
      }
      return {steps: st, done: false, reload: false, failed: false, words: ''};
    }
    if (!health) {
      upTo('wait', 'current', 'the app is restarting, ' + s + ' s');
      return {steps: st, done: false, reload: false, failed: false, words: ''};
    }
    var queued = status && status.pending && status.pending.length;
    upTo('started', 'current', queued && s >= 60
      ? 'not started in a minute: is nmas-update.path active on the host (Job health says)?'
      : (queued ? 'the request is waiting for the updater, ' + s + ' s' : s + ' s'));
    return {steps: st, done: false, reload: false, failed: false, words: ''};
  }

  /* PURE. UPDATE WHEN CI PASSES: what the page does with /update/status while
     it waits. *status*: its body or null; *target*: the release waited for.
     {state: waiting|requested|ended|unknown, id, words}. */
  function waitOutcome(status, target) {
    if (!status) return {state: 'unknown', id: '', words: ''};
    var w = status.waiting || {};
    if (w.target && w.target === target) return {state: 'waiting', id: '', words: ''};
    var e = status.wait_ended || {};
    if (e.target === target && e.outcome === 'requested' && e.request_id) {
      return {state: 'requested', id: e.request_id, words: ''};
    }
    if (e.target === target && e.outcome) {
      return {state: 'ended', id: '', words: 'The wait for CI ended: ' + (e.words || e.outcome) + '.'};
    }
    return {state: 'ended', id: '', words: 'The wait for CI ended, and how is not recorded here: the page shows the release as it is now.'};
  }

  /* Check again's words, PURE (executed in duktape by the tests). */
  function checkLabel(busy) {
    return busy ? 'Checking…' : 'Check again';
  }
  function checkLateWords(bound, basis) {
    return 'No answer after ' + bound + ' s, longer than this check has taken here ('
      + basis + '). It may still be running: this line changes when it answers, '
      + 'and if it does not, the app log names the run ("on request by").';
  }
  /* A press while an earlier check is still owed its answer, past the bound: the press did
     something, and says what (C436: "Check again did nothing until I reloaded"). */
  function checkStillWords(runningFor, bound) {
    return 'Still no answer from the check asked ' + Math.round(runningFor) + ' s ago (the '
      + 'bound is ' + bound + ' s): a new one starts once it answers or fails. The app log '
      + 'names the run ("on request by").';
  }

  function getJson(url) {
    return root.fetch(url, {headers: {'Accept': 'application/json'}, cache: 'no-store'})
      .then(function (r) { return r.ok ? r.json() : null; }, function () { return null; })
      .then(function (b) { return b; }, function () { return null; });
  }

  /* stepStates()'s states as THE stepper's (templates/v2/_run_stepper.html), and a row's
     group words as modules/run_stepper.GROUPS says them. */
  var RUN_STATE = {pending: 'waiting', current: 'running', done: 'done', failed: 'failed',
                   not_reached: 'not_reached', partial: 'partial'};
  var STEP_WORDS = {waiting: 'pending', running: 'running now', done: 'done', failed: 'failed',
                    not_reached: 'not reached: the run stopped before it',
                    partial: 'not fully done'};
  var ROW_WORDS = {failed: 'failed', running: 'running', waiting: 'waiting their turn',
                   done: 'done'};

  /* PURE. A stage's state and note from its steps' (*under*: their keys) in a stepStates()
     answer: modules/run_stepper.stage_state's order, and the step it stopped or is at. */
  function stageOf(under, states) {
    var run = [], worst = ['failed', 'running', 'partial'];
    for (var i = 0; i < under.length; i++) {
      run.push(RUN_STATE[(states[under[i]] || {}).state] || 'waiting');
    }
    for (var w = 0; w < worst.length; w++) {
      var at = run.indexOf(worst[w]);
      if (at >= 0) return {state: worst[w], at: under[at], note: states[under[at]].note || ''};
    }
    function all(x) { return run.every(function (r) { return r === x; }); }
    if (all('done')) return {state: 'done', at: '', note: ''};
    if (all('not_reached')) return {state: 'not_reached', at: '', note: ''};
    return {state: run.indexOf('done') >= 0 ? 'running' : 'waiting', at: '', note: ''};
  }

  /* Draw a stepStates() answer into the server-rendered stepper (run_stepper): each step's
     class, state and note in the row's own steps, each stage's from its steps (its note on
     the hover, and drawn under it at phone width), and the row's group. */
  function drawSteps(card, states) {
    var each = card.querySelectorAll('.run-every [data-step]');
    var seen = {}, names = {};
    for (var e = 0; e < each.length; e++) {
      var key = each[e].getAttribute('data-step');
      var one = states[key] || {state: 'pending', note: ''};
      var now = RUN_STATE[one.state] || 'waiting';
      seen[now] = true;
      each[e].className = 'run-step run-step-' + now;
      if (now === 'running') each[e].setAttribute('aria-current', 'step');
      else each[e].removeAttribute('aria-current');
      each[e].querySelector('.run-state').textContent = STEP_WORDS[now];
      each[e].querySelector('.run-why').textContent = one.note ? ': ' + one.note : '';
      names[key] = each[e].querySelector('strong').textContent;
    }
    var items = card.querySelectorAll('[data-steps]');
    for (var i = 0; i < items.length; i++) {
      var s = stageOf(items[i].getAttribute('data-steps').split(' '), states);
      var run = s.state;
      if (s.at) s.note = names[s.at] + (s.note ? ': ' + s.note : '');
      items[i].className = 'run-step run-step-' + run;
      if (run === 'running') items[i].setAttribute('aria-current', 'step');
      else items[i].removeAttribute('aria-current');
      items[i].title = s.note || '';
      var note = items[i].querySelector('.run-note');
      if (!note) {
        note = items[i].ownerDocument.createElement('span');
        note.className = 'run-note';
        items[i].appendChild(note);
      }
      note.textContent = s.note || '';
    }
    var group = seen.failed ? 'failed' : seen.running ? 'running'
      : (seen.done && !seen.waiting && !seen.not_reached) ? 'done' : 'waiting';
    var row = card.querySelector('.run-row');
    if (row) row.className = 'run-row run-row-' + group;
    var mark = card.querySelector('.run-mark');
    if (mark) mark.className = 'run-mark run-mark-' + group;
    var said = card.querySelector('.run-name .sr-only');
    if (said) said.textContent = ROW_WORDS[group] + ': ';
  }

  function register() {
    var A = root.Alpine;
    A.data('update', function () {
      return {
        phase: 'idle', words: '', refusal: '', started: 0,
        // A wait recorded before this page loaded: follow it. An update the
        // wait released, or the one the confirm just requested (its answer
        // names it), still running: follow its stepper (a redraw can land
        // between the release and this component hearing of it). A refusal
        // the server drew is said in the notice.
        init: function () {
          var el = this.$root;
          this.refusal = el.getAttribute('data-refusal') || '';
          var follow = el.getAttribute('data-follow-id');
          if (follow) {
            el.setAttribute('data-update-hold', 'yes');
            this.phase = 'running';
            this.started = Date.now();
            this.poll(follow);
          } else if (el.getAttribute('data-waiting') === 'yes') {
            this.phase = 'waiting';
            this.words = el.getAttribute('data-waiting-words') || '';
            this.follow();
          }
        },
        get showButton() { return this.phase === 'idle'; },
        get running() { return this.phase === 'running' || this.phase === 'done'; },
        get waiting() { return this.phase === 'waiting'; },
        get refused() { return this.refusal !== ''; },
        // UPDATE WHEN CI PASSES: the wait ends when the app-pushed reader
        // releases it, and that reader ANNOUNCES; the page reads the status on
        // each announcement, never on a timer of its own.
        //
        // A wait does NOT hold the panel (the operator, 2026-10-01): the
        // server draws a wait in force, so a redraw comes back waiting, with
        // the reader's newest answer. Holding it froze "asked 7 min ago" and
        // swallowed Check again's answer, which arrives as that redraw, so
        // the button said "No answer after 12 s" about a run that had
        // answered. Only the stepper and a refusal hold it.
        follow: function () {
          var self = this, el = this.$root;
          el.removeAttribute('data-update-hold');
          var target = el.getAttribute('data-target');
          function heard() {
            if (!root.document.body.contains(el)) {      // redrawn: the new panel follows
              root.document.body.removeEventListener('nmas:app_version', heard);
              return;
            }
            if (self.phase !== 'waiting') return;
            getJson(el.getAttribute('data-status-url')).then(function (st) {
              var r = waitOutcome(st, target);
              if (self.phase !== 'waiting' || r.state === 'waiting' || r.state === 'unknown') return;
              root.document.body.removeEventListener('nmas:app_version', heard);
              if (r.state === 'requested') {
                el.setAttribute('data-update-hold', 'yes');
                self.phase = 'running';
                self.words = '';
                self.started = Date.now();
                self.poll(r.id);
              } else {
                self.phase = 'idle';                  // the server draws how it ended
                self.refusal = r.words;
              }
            });
          }
          root.document.body.addEventListener('nmas:app_version', heard);
        },
        poll: function (id) {
          var self = this, el = this.$root;
          var timeout = parseInt(el.getAttribute('data-timeout'), 10) || 900;
          var list = el.querySelector('[data-run-stepper]');
          var keys = [];
          var items = list.querySelectorAll('.run-every [data-step]');
          for (var i = 0; i < items.length; i++) keys.push(items[i].getAttribute('data-step'));
          Promise.all([getJson(el.getAttribute('data-health-url')),
                       getJson(el.getAttribute('data-status-url'))]).then(function (got) {
            var r = stepStates(keys, el.getAttribute('data-target'), id, got[0], got[1],
                               (Date.now() - self.started) / 1000, timeout);
            drawSteps(list, r.steps);
            self.words = r.words;
            // Finished: the result is held against background redraws, and released by the
            // person's own Check again (its answer IS a redraw; C436).
            if (r.done) { self.phase = 'done'; el.setAttribute('data-update-hold', 'result'); }
            if (r.reload) { root.setTimeout(function () { root.location.reload(); }, 1500); }
            else if (!r.done) { root.setTimeout(function () { self.poll(id); }, 2000); }
          });
        }
      };
    });
    // "Check again": ask origin and CI now instead of at the reader's next run.
    // Its attributes are on the element that carries x-data AND x-on.
    //
    // BUSY ON ITSELF, UNTIL THE ANSWER ARRIVES (the operator, 2026-09-30, the
    // rule for every v2 control). The button reads "Checking…" and is
    // disabled; nothing is narrated beside it. The answer arrives as the
    // reader's announcement, which re-draws the panel holding this component,
    // and the row's timestamp then reads "just now": that is the
    // confirmation. The server draws the button busy while the run is owed an
    // answer, so a re-draw mid-run stays busy. Words appear only when the
    // person must act: a refusal, or no answer within the bound (2.5x the
    // slowest recorded run).
    A.data('check', function () {
      return {
        busy: false, said: '',
        init: function () {
          var el = this.$root;
          var running = parseFloat(el.getAttribute('data-running-for'));
          if (running >= 0) this.wait(running, el.getAttribute('data-bound'), el.getAttribute('data-bound-basis'));
        },
        get label() { return checkLabel(this.busy); },
        wait: function (runningFor, bound, basis) {
          var self = this, b = parseFloat(bound);
          self.busy = true;
          self.said = '';
          if (!(b > 0)) return;
          root.setTimeout(function () {
            if (!self.busy) return;
            self.busy = false;
            self.said = checkLateWords(b, basis);
          }, Math.max(0, b - runningFor) * 1000);
        },
        run: function () {
          var self = this;
          self.busy = true;
          self.said = '';
          // The answer arrives as a redraw of the panel. A panel held for an update's result
          // swallowed it, so the line never changed and every press "did nothing" until a
          // reload (C436, the operator, 2026-10-04: the run answered in 1.6 s). The person
          // asked for the redraw: release the result's hold (the server still draws the
          // last update's outcome). A hold for an update in flight stays.
          var held = releaseResultHolds();
          root.fetch(this.$root.getAttribute('data-url'), {method: 'POST', headers: {'Accept': 'application/json'}})
            .then(function (r) {
              return r.json().then(function (b) { return [r.status, b]; }, function () { return [r.status, null]; });
            })
            .then(function (got) {
              var b = got[1] || {};
              var bound = parseFloat(b.bound_seconds);
              if (got[0] < 300 && b.ok && b.started === false && bound > 0
                  && (b.running_for || 0) >= bound) {
                self.busy = false;
                self.said = checkStillWords(b.running_for, bound);
              } else if (got[0] < 300 && b.ok) {
                self.wait(b.running_for || 0, b.bound_seconds, b.bound_basis);
              } else {
                restoreHolds(held);
                self.busy = false;
                self.said = 'Not asked: ' + (b.error || ('HTTP ' + got[0]));
              }
            }, function (e) { restoreHolds(held); self.busy = false; self.said = 'Not asked: ' + e.message; });
        }
      };
    });
  }

  /* Was this swap a redraw nobody asked for (a reader's or a job's announcement, `nmas:<key>`)?
     The answer to the person's own Update, Stop waiting or "It is done" is what they asked
     for, and always lands. PURE over the event's detail. */
  function isAnnounced(d) {
    var ev = d && d.requestConfig && d.requestConfig.triggeringEvent;
    return !!(ev && typeof ev.type === 'string' && ev.type.indexOf('nmas:') === 0);
  }

  /* A panel holding an update in flight ("yes"), or its finished stepper or refusal
     ("result"), is never swapped out from under the person reading it by a redraw nobody
     asked for. Check again releases a "result" hold, since its answer is a redraw. */
  function holdSwap(e) {
    var target = e.detail && e.detail.target;
    if (!isAnnounced(e.detail)) return;
    if (target && target.querySelector
        && target.querySelector('[data-update-hold="yes"], [data-update-hold="result"]')) {
      e.detail.shouldSwap = false;
    }
  }

  /* The confirm's own request (Update, Stop waiting) announces app_version, and that redraw
     can land BEFORE the confirm's answer, drawing the panel as if nothing had been asked and
     losing the answer (found by the real-browser test, 2026-09-30). The panel is held from the
     click until the answer swaps in, which replaces this element; an answer that could not be
     drawn ("Couldn't load", said in place by nmas_v2.js) leaves it held as a result, released
     by Check again. Only the component's own posts: its "How does this work?" link is an htmx
     GET of the help panel, and holds nothing. */
  function confirmOf(e) {
    var elt = e.detail && e.detail.elt;
    if (!elt || !elt.closest || !elt.hasAttribute || !elt.hasAttribute('hx-post')) return null;
    return elt.closest('[x-data="update"]');
  }
  function holdWhileAsking(e) {
    var c = confirmOf(e);
    if (c) c.setAttribute('data-update-hold', 'yes');
  }
  function holdIfNotAnswered(e) {
    var c = confirmOf(e);
    if (c && root.document.body.contains(c)) c.setAttribute('data-update-hold', 'result');
  }
  function releaseResultHolds() {
    var held = root.document.querySelectorAll('[data-update-hold="result"]');
    for (var i = 0; i < held.length; i++) held[i].removeAttribute('data-update-hold');
    return held;
  }
  function restoreHolds(held) {
    for (var i = 0; i < held.length; i++) held[i].setAttribute('data-update-hold', 'result');
  }

  if (root.document && root.document.addEventListener) {
    root.document.addEventListener('alpine:init', register);
    root.document.addEventListener('htmx:beforeSwap', holdSwap);
    root.document.addEventListener('htmx:beforeRequest', holdWhileAsking);
    root.document.addEventListener('htmx:afterRequest', holdIfNotAnswered);
  }
  root.NMAS_UPDATE = {stepStates: stepStates, stageOf: stageOf, STEP_WORDS: STEP_WORDS,
                      TERMINAL: TERMINAL, checkLabel: checkLabel,
                      waitOutcome: waitOutcome, isAnnounced: isAnnounced,
                      checkLateWords: checkLateWords, checkStillWords: checkStillWords};
})(typeof window !== 'undefined' ? window : this);
