/* NMAS redesign frame (the spike, NSOT_GUI_BRIEF 9b): Alpine components for
 * the menus and the phone drawer, the jump box, ages drawn locally, and the
 * live channel wired to htmx. Alpine's CSP build evaluates no expressions, so
 * every directive names a property or a method registered here.
 *
 * Live updates: a background reader ANNOUNCES its data key over the socket
 * (C58, nmas_invalidation.js). Each key a fragment draws becomes an htmx
 * event on <body> (`nmas:<key>`), and the fragment re-fetches itself with
 * `hx-trigger="nmas:<key> from:body"`. No polling: every change has a sender.
 * ES5 with pure helpers, executed in duktape by tests/test_device_v2.py.
 */
(function (root) {
  'use strict';

  /* The data keys a v2 fragment can listen for (modules/invalidation.py's
     vocabulary; the readers that announce them). */
  var KEYS = ['reachability', 'integration_health', 'alerts', 'drift', 'dashboards', 'reads',
              'job_health', 'ci_verdict', 'app_version', 'netbox', 'remote', 'baselines',
              // (C3166: `scheduled_jobs`, `ci_agreement`, `approvals` and `credential_health`
              // were heard only by Needs attention, whose keys now reach its background store,
              // never the page: no page region listens for them, so none is relayed.)
              // A batch deploy run as a job (P.9 d2), and the goldens it commits.
              'deploy_job', 'goldens',
              // C38's reader: the routing adjacencies intent implies.
              'adjacencies',
              // A device restart, planned or not (modules/restarts.py).
              'restarts',
              // A person acknowledged an event row (modules/acknowledgements.py).
              'acknowledgements',
              // Needs attention's background store recomputed and what the list draws moved
              // (modules/attention_store.py, C3166): the list reads the held value again.
              'attention',
              // A device's SSH host key kept, refused or re-keyed (modules/host_keys.py, C906).
              'host_keys',
              // What else moves a Needs attention row (attention.SOURCE_KEYS).
              'device_state', 'intent', 'inventory', 'pending', 'rolled_back',
              // A capture preview's reads finished (modules/nsot/capture_job.py): the
              // device page's Capture card reads its preview (7.3).
              'capture_preview',
              // An operation the app ran released a device: a card refused because it was
              // held reads again (modules/nsot/device_ops.py); and a rotation's job finished.
              'device_holds', 'rotation',
              // Where each record store is and whether a moved one still matches its files
              // (the records-check reader): the Records database card's stores.
              'records',
              // A Tier 2 run finished (modules/nsot/privileged.py): its card reads its record.
              'privileged',
              // A Reload's preview or run finished (modules/nsot/reload_op.py): its card
              // reads it by id (P.14, cutover blocker 6).
              'reload',
              // A diagnosis Diagnose… ran finished (modules/heal/diagnose_page.py): its card
              // reads it by id (board H, H16).
              'diagnosis',
              // Coverage's not-reporting cells: when each device's data last arrived.
              'coverage_reporting',
              // Coverage's grid: the coverage-fleet reader stored it (C3166).
              'coverage',
              // Monitoring › Overview's charts: the fleet-charts reader stored its answers.
              'fleet_charts',
              // Activity's bars: the activity-days reader stored its counts.
              'activity_days',
              // History's timeline as it opens: the history-newest reader stored its rows
              // (C3166).
              'history_newest',
              // Any other view of History: History's index re-read its sources and the rows
              // moved (C3166, modules/history_index.py).
              'history_index',
              // Heartbeat windows' plan: the heartbeat-plan reader stored a new one (C3166).
              'heartbeat_plan',
              // A device page's Overview: the device-overview reader stored new parts (C3166).
              'device_overview',
              // A held device's operation reached its next step: a running card redraws its
              // stepper (C370).
              'device_progress',
              // A template approved or revoked anywhere: the Templates table re-reads (C516).
              'templates',
              // A credential profile saved or deleted: Credentials › Profiles re-reads.
              'credentials',
              // Which devices hold the read-only account (board R, the
              // read-account-coverage reader): its card on Credentials › Profiles re-reads.
              'read_account',
              // A read-only account probe finished (board R's R8): its card reads it by id.
              'read_account_probe',
              // The topology reader's graph moved, or an island was declared (P.11).
              'topology',
              // The fleet's syslog counts moved (the Logs view, C652).
              'logs',
              // The network's Kea read again: subnets, reservations, leases (C529).
              'dhcp',
              // The SDN reader read a network's controllers again, or a connection was saved
              // or removed (PHASE8_PLAN 17.1 S11): SDN › Controllers and Flows re-read.
              'sdn',
              // A controller app deploy moved a step or ended (P6, modules/apps/deploy_op.py):
              // its running card and SDN › Apps re-read.
              'controller_deploy',
              // A controller app deploy's preview job ended (C2791, modules/sdn_apps_page.py):
              // its reading card reads the plan by id.
              'controller_preview',
              // Configure from NetBox…'s preview or configure job ended (C3082,
              // modules/sdn_switches_page.py): SDN › Switches' card reads it by id.
              'openflow_configure',
              // A network's NSOT export committed (C2777): SDN › Apps' export card and its
              // controllers re-read.
              'nsot_export',
              // A network's code repository saved or fetched: its Settings card and SDN › Apps
              // re-read.
              'code_repo',
              // A History › Query view saved, pinned or removed (C667).
              'saved_views',
              // A device asked anew, was picked or went quiet on the ZTP segment (board L).
              'ztp_discovery',
              // A Topology path trace read a hop, or finished (board D, C693).
              'path_trace',
              // (C2406: `reveals` and `heal_decisions` were heard only by History's timelines,
              // which now hear `history`, sent beside any write that lands one of their
              // records (`invalidation.with_history`): no page region listens for them.)
              // A record landed in one of History's sources: its timelines re-read (C2406).
              'history',
              // An AI call recorded (Phase 8): History's timeline re-reads.
              'ai_calls',
              // A running AI investigation's step (board R5's screen 3): its status line.
              'ai_step',
              // A credential profile's Test ended (C2664): its card on Profiles redraws.
              'profile_test',
              // A person's assistant question moved a step or ended, or their conversation
              // changed (the chat): its turn in the open panel re-reads.
              'assistant',
              // A network created or deleted (Settings): the top bar's network picker and
              // Settings' scope bar draw the list again (P7-05).
              'lists',
              // A person chose a network, or the one they were on was deleted: the picker
              // marks which is theirs again (P7-05).
              'active_list',
              // An access or identity decision recorded (Record this decision): Settings ›
              // Installation › Access and identity, at rest, reads again (P7-05).
              'posture',
              // A person's display name set or returned to its default (board E2a): the name
              // chip on every page, Needs attention and Settings' Display names card read
              // again; every other region draws the name at its next read.
              'people',
              // A person's time zone kept (Settings' Time zone card, or a first visit's send):
              // the card reads again; every other region draws its times at its next read.
              'time_zone',
              // A break-glass export, its intact check or a drill logged: Credentials' record
              // card reads the log again at once; job health's judgement follows (P7-05).
              'breakglass',
              // A job started or finished, or a result was opened (C537): the top bar's In
              // progress chip reads again.
              'in_progress',
              // A console survey or kick-start ended (out-of-band ZTP, O6b): its card reads
              // its record by id.
              'console_ztp',
              // A console-server port record or key saved, or a console server re-keyed (O8):
              // Settings › Installation › Console servers reads again.
              'console_servers'];

  /* PURE: the Acknowledge button's words, busy on itself. */
  function ackLabel(busy) { return busy ? 'Acknowledging…' : 'Acknowledge'; }

  /* PURE: a refused acknowledgement in words, from the status and the body. */
  function ackRefusal(status, body) {
    return 'Not acknowledged: ' + ((body && body.error) || ('HTTP ' + status));
  }

  /* PURE: what an answer does to the Acknowledge form (C533): a refusal says why, frees the
     button and keeps the form open; one recorded and NOT hiding its row (a value above the
     band) says so, with both numbers, and frees the button. One recorded that hides its row
     says so AT ONCE, closes the form and frees the button (`done`: no Acknowledge… and no
     Cancel are offered again); the row leaves at the list's next redraw. It once stayed busy
     waiting for that redraw, which the hold (C459) kept back because the sent reason was still
     shown: on the host, 2026-10-19, four rows sat on "Acknowledging…" for minutes after their
     acknowledgements were recorded. Never busy once an answer is in. */
  function ackAnswer(status, body) {
    if (status !== 200 || !body || !body.ok) {
      return {busy: false, isOpen: true, said: ackRefusal(status, body), note: ''};
    }
    if (body.hides_now === false) {
      return {busy: false, isOpen: false, said: '', note: body.words || 'Recorded; the row stays.'};
    }
    return {busy: false, isOpen: false, said: '', note: 'Acknowledged.', done: true};
  }

  /* The bound on an acknowledgement's answer: the POST answered in under 50 ms on the host
     (its app log, 2026-10-19, 20:36:40 to 20:37:01, four acknowledgements) and in 0.7 to
     1.6 ms in the app itself (ten recorded through the test client, 2026-10-19); the slowest
     step a person waited on that evening was the reader's announcement, about 2 s after the
     answer. 2.5 x that 2 s, rounded up: 6 s, past which the request is abandoned and the form
     says so. */
  var ACK_BOUND_MS = 6000;

  /* The focus a form's box takes once it is DRAWN (C3092). Alpine shows an `x-show` element in
     a timer of its own, so a focus asked in one timer raced it: measured with a real browser,
     2026-11-11, in 4 of 16 opens of the Acknowledge form the focus was asked of a box not yet
     shown, which takes no focus, and the person had to click the box. The box is asked again,
     one timer at a time, until it is shown, at most FOCUS_TRIES times (the show is one timer
     away, so the second ask finds it; the bound is for a form that never shows). *later*
     defers one call (the page's own timer by default; a test hands its own). */
  var FOCUS_TRIES = 20;
  function focusWhenShown(box, tries, later) {
    if (!box || !box.focus) return;
    if (box.offsetParent) { box.focus(); return; }
    if (tries > 0) {
      (later || function (f) { root.setTimeout(f, 0); })(function () {
        focusWhenShown(box, tries - 1, later);
      });
    }
  }

  /* PURE: the Acknowledge form when no answer came within *ms*: the button freed and the
     form closed (its reason no longer holds the list's redraw), saying honestly that whether
     it was recorded is not known and that the list's next redraw shows it. */
  function ackNoAnswer(ms) {
    return {busy: false, isOpen: false, note: '',
            said: 'No answer within ' + Math.round(ms / 1000) + ' s, so whether it was ' +
                  'recorded is not known: the list\'s next redraw shows it (the row leaves ' +
                  'if it was, and stays with Acknowledge… if not).'};
  }

  /* PURE: the send failed before any answer (C1394: a dropped connection or tunnel): the
     request may still have reached the server and been recorded, so the words say that is not
     known, never "Not acknowledged", and the form closes for the list's next redraw. */
  function ackSendFailed(message) {
    return {busy: false, isOpen: false, note: '',
            said: 'The send failed' + (message ? ' (' + message + ')' : '') + ', so whether ' +
                  'it was recorded is not known: the list\'s next redraw shows it (the row ' +
                  'leaves if it was, and stays with Acknowledge… if not).'};
  }

  /* PURE: an age in words, from two times in milliseconds. */
  function ageWords(thenMs, nowMs) {
    if (thenMs !== thenMs || thenMs === null) return '';
    var s = Math.round((nowMs - thenMs) / 1000);
    if (s < 0) s = 0;
    if (s < 45) return 'just now';
    if (s < 90) return '1 min ago';
    var m = Math.round(s / 60);
    if (m < 60) return m + ' min ago';
    var h = Math.round(m / 60);
    if (h < 36) return h + ' h ago';
    return Math.round(h / 24) + ' d ago';
  }

  /* PURE: the words for the live channel's state (the dot beside them is CSS). */
  function liveWords(state) {
    return {connected: 'Live', disconnected: 'Live updates stopped', silent: 'Live updates silent',
            failed: 'Live updates could not connect'}[state] || 'Connecting';
  }

  /* PURE: where the jump box goes, from its base path, what was typed, and the query its form's
     address carries (the page's network, written in by routes/page_network: a device opened
     from a page about one network is that network's device, W2's A1). */
  function jumpTarget(base, typed, query) {
    var name = String(typed || '').replace(/^\s+|\s+$/g, '');
    return name ? base + encodeURIComponent(name) + (query || '') : '';
  }

  /* C4462 (board top-search): the top bar's one search. Its answers (`#search-results`, drawn
     by v2.search as the box is typed in) carry the text they answer (`data-q`): Enter follows
     the marked one only when that is the text in the box now, else the box opens a device by
     name as it always did. ↑ and ↓ move the mark; Esc, or a press outside, closes them. */
  function searchAnswers(form) {
    var drop = form && form.querySelector('#search-results');
    return drop ? Array.prototype.slice.call(drop.querySelectorAll('.search-res')) : [];
  }
  function searchChosen(form, typed) {
    var drop = form && form.querySelector('#search-results');
    var now = String(typed || '').split(/\s+/).filter(Boolean).join(' ');
    if (!drop || drop.hidden || drop.getAttribute('data-q') !== now) return '';
    var on = drop.querySelector('.search-res.on') || drop.querySelector('.search-res');
    return on ? on.getAttribute('href') : '';
  }
  function searchClose(form) {
    var drop = form && form.querySelector('#search-results');
    if (drop) { drop.hidden = true; drop.innerHTML = ''; drop.setAttribute('data-q', ''); }
  }
  function onSearchKey(e) {
    var box = e.target;
    var form = box && box.closest ? box.closest('form.jump') : null;
    if (!form || box.name !== 'name') return;
    if (e.key === 'Escape') { searchClose(form); return; }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    var list = searchAnswers(form);
    if (!list.length) return;
    e.preventDefault();
    var at = list.findIndex(function (a) { return a.classList.contains('on'); });
    var next = (at + (e.key === 'ArrowDown' ? 1 : list.length - 1)) % list.length;
    list.forEach(function (a, i) {
      a.classList.toggle('on', i === next);
      a.setAttribute('aria-selected', i === next ? 'true' : 'false');
    });
  }
  function onSearchOutside(e) {
    var form = root.document.querySelector('form.jump');
    if (form && !form.contains(e.target)) searchClose(form);
  }

  /* The query of a form's drawn address ('?list=…'), or ''. */
  function addressQuery(form) {
    var action = (form && form.getAttribute && form.getAttribute('action')) || '';
    var at = action.indexOf('?');
    return at < 0 ? '' : action.slice(at);
  }

  /* A LIVE REDRAW NEVER REPLACES WHAT A PERSON IS EDITING (C459, the operator, 2026-10-05: on
     Needs attention, each refresh closed the open Acknowledge form and took the cursor). A
     region about to be swapped that holds an element being edited (a focused text field, a
     text field with unsent text, or anything marked `data-editing="true"`, as an open
     form is) is HELD: the swap is skipped, the element says newer data is waiting, and the
     region is asked again once the editing ends (the form sent, cancelled or emptied). The
     whole region holds, not just the row: moving a live Alpine component out of a swap
     re-creates it, which is the very thing that closed the form. */
  var TEXTY = /^(text|search|email|url|tel|password|number|)$/i;

  function isEditing(el) {
    if (!el || el.disabled) return false;
    if (el.getAttribute && el.getAttribute('data-editing') === 'true') return true;
    // A component that says it is NOT being edited (`data-editing="false"`: its form answered
    // or closed) holds nothing, whatever its fields still show: a form that has been answered
    // never keeps back the redraw that would show its result (the operator, 2026-10-19).
    if (el.closest && el.closest('[data-editing="false"]')) return false;
    var tag = (el.tagName || '').toLowerCase();
    if (tag === 'textarea' || (tag === 'input' && TEXTY.test(el.type || ''))) {
      if (el === root.document.activeElement) return true;
      // Unsent text counts only while the field is shown: a form closed by Cancel keeps its
      // text hidden, and holding a region for it would never let the redraw happen.
      return el.offsetParent !== null && (el.value || '') !== (el.defaultValue || '');
    }
    return false;
  }

  /* PURE over the DOM: the first element inside *region* a person is editing, or null. */
  function editingIn(region) {
    if (!region || !region.querySelectorAll) return null;
    var marked = region.querySelector('[data-editing="true"]');
    if (marked) return marked;
    var fields = region.querySelectorAll('input, textarea');
    for (var i = 0; i < fields.length; i++) if (isEditing(fields[i])) return fields[i];
    return null;
  }

  var HELD_WORDS = 'Newer data is waiting; it shows when you send or cancel.';

  /* A REFRESH NEVER DISRUPTS A PERSON MID-TASK (C1852, the operator's Walk 2, 2026-10-27: on
     Monitoring › Alerts › History each announcement redrew the list, closing the entry a person
     had open and dropping an Explain in flight, whose answer then had nowhere to land). Two
     more states hold a live redraw, as editing does:

     - SENDING: an action in the region is in flight (a request that is not a GET, marked on
       its element from the request's start to its end, `noteSending`). Its answer swaps into
       the region; replacing the region first leaves it nowhere. The hold ends with the answer.
     - OPEN: an entry in the region that loaded its own body when opened (`details[hx-get]`,
       open) is open. What the person reads and pressed there came by its own requests, which
       a redraw of the list cannot draw again. The entry says "Paused while you work" with
       Show it now (the redraw at once; open entries are opened again and load their bodies
       again); closing every such entry lets the redraw happen by itself.

     Paused, not kept: keeping a live entry through a swap means moving its nodes, with their
     requests in flight, through htmx's swap, then racing the reopened entry's own load. */
  var PAUSED_WORDS = 'Paused while you work: newer data is waiting.';
  var SENDING_WORDS = 'Newer data is waiting; it shows when this answers.';
  /* REVIEW (C2001, the operator's Lab 8 walk, 2026-10-27: on SDN › Responses each
     announcement redrew the region and took away the open preview and its Send, the step HITL
     exists for). A card in the region marked `data-holds-live` (an operation's preview, its
     refusal or its result, drawn in place by the person's own request) holds a live redraw as
     an open entry does: what it shows came by the person's request, which a redraw of the list
     cannot draw again. It says so with Show it now, which closes the card and redraws. */
  var REVIEW_WORDS = 'Paused while you review this: newer data is waiting.';

  /* PURE over the DOM: an element in *region* whose action is in flight, or null. */
  function sendingIn(region) {
    return region && region.querySelector ? region.querySelector('[data-nmas-sending]') : null;
  }

  /* PURE over the DOM: an open entry in *region* that loaded its own body, or null. */
  function openedIn(region) {
    return region && region.querySelector ? region.querySelector('details[hx-get][open]') : null;
  }

  /* PURE over the DOM: a card in *region* the person is reviewing (C2001), or null. */
  function reviewedIn(region) {
    return region && region.querySelector ? region.querySelector('[data-holds-live]') : null;
  }

  /* PURE: why a live redraw of *region* is held now ("editing", "sending", "open",
     "review"), or ''. */
  function holdReason(region) {
    if (editingIn(region)) return 'editing';
    if (sendingIn(region)) return 'sending';
    if (openedIn(region)) return 'open';
    if (reviewedIn(region)) return 'review';
    return '';
  }

  function isWrite(verb) {
    return !!verb && String(verb).toLowerCase() !== 'get';
  }

  function noteSending(e) {
    var d = (e && e.detail) || {}, el = d.elt;
    if (el && el.setAttribute && isWrite((d.requestConfig || {}).verb)) el.setAttribute('data-nmas-sending', '1');
  }

  function noteSent(e) {
    var el = e && e.detail && e.detail.elt;
    if (el && el.removeAttribute) el.removeAttribute('data-nmas-sending');
    if (el && el.removeAttribute) el.removeAttribute('data-nmas-live');
  }

  /* A live redraw's request is marked on its region (`data-nmas-live`) while it is in flight,
     so a busy style meant for a person's own press (Topology dimming, a tab fading) is not
     drawn on every announcement (C2810: the map dimmed on each step of a run). */
  function noteLiveAsk(e) {
    var d = (e && e.detail) || {}, el = d.elt;
    var ev = d.requestConfig && d.requestConfig.triggeringEvent;
    if (el && el.setAttribute && ev && typeof ev.type === 'string' && ev.type.indexOf('nmas:') === 0) {
      el.setAttribute('data-nmas-live', '1');
    }
  }

  /* ONE PRESS, ONE KEY (C1854): every request that is not a GET carries a key made for that
     press (`X-NMAS-Press`); an AI call already made under it is returned, never made again
     (modules/ai/presses.py). PURE but for the randomness it is handed. */
  function pressKey(crypto) {
    try {
      if (crypto && crypto.randomUUID) return crypto.randomUUID().replace(/-/g, '');
    } catch (err) { /* below */ }
    var bytes = null, out = '';
    try {
      if (crypto && crypto.getRandomValues) { bytes = new Uint8Array(16); crypto.getRandomValues(bytes); }
    } catch (err) { bytes = null; }
    for (var i = 0; i < 16; i++) {
      var b = bytes ? bytes[i] : Math.floor(Math.random() * 256);
      out += (b < 16 ? '0' : '') + b.toString(16);
    }
    return out;
  }

  function keyThePress(e) {
    var d = e && e.detail;
    if (!d || !d.headers || !isWrite(d.verb)) return;
    d.headers['X-NMAS-Press'] = pressKey(root.crypto);
  }

  /* C3292: one time zone named per screen, when its times arrive in fragments too. Each
     fragment this page asks for says which zone a region outside its target has named
     (`data-zone-named`: the shell's marker at the end of <body>, or a region a fragment that
     named one was swapped into), or 'none', so the server names the zone beside the
     fragment's first time only when nothing else on the page does (routes/v2._names_zone).
     A region inside the target is left out: the answer replaces it. */
  function zoneNamed(e) {
    var d = e && e.detail;
    if (!d || !d.headers) return;
    var marks = root.document.querySelectorAll('[data-zone-named]'), said = 'none';
    for (var i = 0; i < marks.length; i++) {
      var t = d.target;
      if (t && (t === marks[i] || (t.contains && t.contains(marks[i])))) continue;
      said = marks[i].getAttribute('data-zone-named') || 'none';
      break;
    }
    d.headers['X-NMAS-Zone-Named'] = said;
  }

  /* A fragment that named a zone answers with it (`X-NMAS-Zone-Named`): the region it was
     swapped into is marked with it, and a region whose new answer named none loses its mark. */
  function zoneMarked(e) {
    var d = e && e.detail, t = d && d.target, x = d && d.xhr;
    if (!t || !t.setAttribute || !x || !x.getResponseHeader) return;
    var z = x.getResponseHeader('X-NMAS-Zone-Named');
    if (z) t.setAttribute('data-zone-named', z);
    else t.removeAttribute('data-zone-named');
  }

  /* Was this swap caused by a LIVE update (a reader's or a job's announcement, `nmas:<key>`)?
     Only those are held: a person's own submission swaps the region it was sent from,
     typed reason and all, because that answer is what they asked for. */
  function isLiveUpdate(d) {
    var ev = d && d.requestConfig && d.requestConfig.triggeringEvent;
    return !!(ev && typeof ev.type === 'string' && ev.type.indexOf('nmas:') === 0);
  }

  /* The part of *region* a person editing *editing* is working in, where its note goes: its
     form or Alpine component when that is the region's own, else the field's parent. `<body>`
     carries x-data (the frame), so a field with no nearer component put the note on the page
     grid as a new column (Topology's Find box, the operator 2026-10-12). */
  function editUnit(editing, region) {
    var unit = editing.closest && editing.closest('form, [x-data]');
    if (!unit || unit === region || !region.contains(unit)) unit = editing.parentNode || region;
    return unit;
  }

  /* Every part of *region* a person is working in, which a merge leaves as it is (C2810): what
     is being edited, an entry open with the body it loaded, a card under review, the answer
     they are reading. */
  function heldParts(region) {
    var out = [], i;
    var fields = region.querySelectorAll('input, textarea, [data-editing="true"]');
    for (i = 0; i < fields.length; i++) {
      if (isEditing(fields[i])) out.push(fields[i].getAttribute('data-editing') === 'true'
                                          ? fields[i] : editUnit(fields[i], region));
    }
    var more = region.querySelectorAll('details[hx-get][open], [data-holds-live]');
    for (i = 0; i < more.length; i++) out.push(more[i]);
    var at = pointedAt(region);
    if (at) out.push(at);
    var said = answerRead(region);
    if (said) out.push(said);
    var unread = region.querySelectorAll('.set-result');
    for (i = 0; i < unread.length; i++) if (unread[i].nmasUnread) out.push(unread[i]);
    return out.filter(function (u) { return u !== region; });
  }

  /* C4228: a press that swaps a region (or a live part) itself has its answer captured as the
     server's drawing, so the redraw its own invalidation asks for, about 0.1 s later, removed
     it unless the focus was on it (measured 2026-11-24: removed with the focus on the button,
     the server's value changed or not; a press swapping a part inside a region is the page's
     own and was kept). Its answers (`.set-result`) are unread, kept parts, until the person
     presses or types in that region (`answersSeen`); then the next redraw draws the state in
     their place (`keptRevisited`). */
  function markUnread(el) {
    var said = el.querySelectorAll('.set-result');
    for (var i = 0; i < said.length; i++) said[i].nmasUnread = true;
    if (el.classList && el.classList.contains('set-result')) el.nmasUnread = true;
  }

  function answersSeen(e) {
    var t = e.target;
    for (var n = t && t.nodeType === 1 ? t : null; n && n.nodeType === 1; n = n.parentNode) {
      if (isRegion(n) || (n.hasAttribute && n.hasAttribute(LIVE_PART))) {
        var said = n.querySelectorAll('.set-result');
        for (var i = 0; i < said.length; i++) delete said[i].nmasUnread;
        return;
      }
    }
  }

  /* C4081: the answer a press drew in place and gave the focus to (`.set-result`: a modal's
     confirm answered in its region, `modalSettled`) is what the person is reading, a part they
     are working in. The redraw the press's own answer asks for (its X-NMAS-Invalidates keys,
     relayed as `nmas:<key>`) merged the region 55 ms (alone) to 140 ms (under load) after the
     focus was given, and the
     page the server draws holds no answer, so the merge removed it and the focus fell to the
     page (measured 2026-11-24 on Hand over's confirm). Kept while the focus is on it; once the
     focus has left, the next redraw draws the state in its place (`keptRevisited`). */
  function answerRead(region) {
    var a = root.document.activeElement;
    if (!a || a === region || !a.closest || !region.contains(a)) return null;
    var said = a.closest('.set-result');
    return said && said !== region && region.contains(said) ? said : null;
  }

  /* After a merge that kept a part a person was working in (an answer being read, a field's
     form, an open entry, a held card): each element from the part's parent up to the region is
     remembered as differing from the server's drawing (a marker in its copy), so the next merge
     goes down to the part again and draws what the server draws there once the person is done.
     Remembered as equal, the merge stopped above it (`morph` leaves an unchanged copy
     untouched): C4081 found it for an answer; C4230 measured it for an open entry and a form
     typed in (the row's old words under a card read as current, until something else in the
     card changed). Not the control under the pointer or focused (*pointed*, C2841's keep):
     revisited, the next merge went down through the opened record it sits in and Right moved
     80 to 182 px from where the person aimed (tests/test_live_marks.py, the same incident
     held); its staleness is C4223's, open. */
  function keptRevisited(keep, region, pointed) {
    for (var i = 0; i < keep.length; i++) {
      if (keep[i] !== pointed && keep[i].isConnected) revisitUp(keep[i].parentNode, region);
    }
    if (pointed && keep.indexOf(pointed) >= 0) drawOnLeave(pointed, region);
  }

  /* C4223: the control under the pointer or focused is kept as it was drawn while the person
     aims at it (C2841) and is not revisited then (above: going down through the opened record
     it sits in moved Right from where the person aimed). Once the pointer leaves it and it
     holds no focus, its region is merged again from the server's last answer the page keeps
     (`drawnFrom`), its path down to the control marked to be gone down again: the control draws
     what the server drew, with no request, and what the server left alone stays as it is. */
  function drawOnLeave(el, region) {
    if (!el || el.nmasLeaveWired || !el.addEventListener) return;
    el.nmasLeaveWired = true;
    function left() {
      el.removeEventListener('pointerleave', left);
      el.removeEventListener('blur', left);
      el.nmasLeaveWired = false;
      root.setTimeout(function () { redrawKept(el, region); }, 0);
    }
    el.addEventListener('pointerleave', left);
    el.addEventListener('blur', left);
  }

  function redrawKept(el, region) {
    if (!drawnFrom || !el.isConnected || !region.isConnected || !region.contains(el)) return;
    if (merging || pointedAt(region) === el) { drawOnLeave(el, region); return; }
    // Pressed (busy on itself, or a request of the region's in flight): its own answer draws
    // it, and a merge now would replace the part that answer is aimed at (C2841's Right,
    // disabled as it asks, which takes its focus). The next merge goes down to it instead.
    if (el.disabled || region.matches('.htmx-request, [data-nmas-sending]') ||
        region.querySelector('.htmx-request, [data-nmas-sending]')) {
      revisitUp(el.parentNode, region);
      return;
    }
    var copy = drawnFrom.get(region);
    if (!copy || copy.nodeType !== 1) return;
    var next = copy.cloneNode(true);
    stripRevisits(next);
    revisitUp(el.parentNode, region);
    var t = root.document.createElement('template');
    Array.prototype.slice.call(next.childNodes).forEach(function (n) { t.content.appendChild(n); });
    mergeRegion(false, region, t.content);
  }

  /* PURE over a copy: the markers `revisitUp` left in it taken out, so it is the server's
     drawing alone. */
  function stripRevisits(node) {
    for (var c = node.firstChild; c; ) {
      var after = c.nextSibling;
      if (c.nodeType === 8 && c.nodeValue === REVISIT) node.removeChild(c);
      else if (c.nodeType === 1) stripRevisits(c);
      c = after;
    }
    return node;
  }

  /* Each element from *n* up to *region* remembered as differing from the server's drawing,
     so the next merge goes down to *n* (a marker in each copy). */
  var REVISIT = 'a part kept while it was worked in';
  function revisitUp(n, region) {
    for (; n && n.nodeType === 1; n = n.parentNode) {
      var copy = drawnFrom.get(n);
      if (copy && copy.nodeType === 1 && !copy.nmasRevisit) {
        copy.appendChild(root.document.createComment(REVISIT));
        copy.nmasRevisit = true;
      }
      if (n === region) break;
    }
  }

  /* PURE over two elements: whether copy *was*, marked to be revisited, is *next* once its
     markers are taken out (what the server drew is the same). */
  function drawnAlike(was, next) {
    if (!was.nmasRevisit) return false;
    var bare = was.cloneNode(true), gone = [];
    var walk = root.document.createTreeWalker(bare, 128 /* NodeFilter.SHOW_COMMENT */);
    while (walk.nextNode()) if (walk.currentNode.nodeValue === REVISIT) gone.push(walk.currentNode);
    for (var i = 0; i < gone.length; i++) gone[i].parentNode.removeChild(gone[i]);
    return bare.isEqualNode(next);
  }

  /* C4226: a person's press inside a region that swaps the whole region (a card's Close whose
     `hx-target` is the region) went past the merge, so htmx replaced the region and every
     other card's typed text, tick and open state were gone (measured 2026-11-24, outerHTML and
     innerHTML, the focus in the field notwithstanding). Its answer now merges as a live one
     does, the parts a person is working in kept, except the pressed control's own unit (its
     form, card or component): that is the answer they asked for, drawn whole from it (`fresh`
     in `morph`), its fields as the server drew them. PURE over a swap's detail: that unit, or
     null where the press is htmx's own to swap (a live update, a press from outside the
     region, one whose unit the page holds no copy of, all the way up to the region, or one
     with no work of a person's outside its unit to keep).
     **Only where there is work to keep** (`workOutside`): with none, htmx's replacement is the
     answer exactly, and a merge would keep what the page itself set on the parts it merges
     (measured 2026-11-24: a topology drop's save, a script-sent form inside `#topo`, merged,
     kept the dragged device's `data-dx` and `transform`, so it was drawn 108 px from where
     the store had it; tests/test_topology_v2.py's three drag tests). **And only a person's
     press:** its triggering event is the browser's (`isTrusted`), never a script's submit (the
     topology's save is `htmx.trigger(form, 'submit')`, so text typed in its Find box is no
     reason to merge the map over a drag's offsets). */
  function pressedUnit(d) {
    if (!d || !d.target || !drawnFrom || isLiveUpdate(d) || !isRegion(d.target)) return null;
    var ev = d.requestConfig && d.requestConfig.triggeringEvent;
    if (!ev || ev.isTrusted !== true) return null;
    var region = d.target, src = (d.requestConfig && d.requestConfig.elt) || d.elt;
    if (!src || src.nodeType !== 1 || src === region || !region.contains(src)) return null;
    var unit = src.closest('form, .card, [x-data]');
    if (!unit || unit === region || !region.contains(unit)) unit = src;
    for (var n = unit; n && n !== region; n = n.parentNode) if (!drawnFrom.get(n)) return null;
    return drawnFrom.get(region) && workOutside(region, unit) ? unit : null;
  }

  /* Whether *region* holds a person's work outside *unit*: text typed, a tick, an option
     chosen, an open part, an answer unread (`heldParts`), anywhere but in the unit. The
     control they point at is no work of theirs (as `holdsWork`, C4229): at a drop the pointer
     is on the map. A part around the unit (a form around two cards) counts by its fields
     outside the unit. */
  function workOutside(region, unit) {
    var parts = heldParts(region), at = pointedAt(region);
    for (var i = 0; i < parts.length; i++) {
      var k = parts[i];
      if (k === at || unit.contains(k)) continue;
      if (!k.contains(unit)) return true;
      var f = k.querySelectorAll('input, textarea, [data-editing="true"]');
      for (var j = 0; j < f.length; j++) if (!unit.contains(f[j]) && isEditing(f[j])) return true;
    }
    return false;
  }

  /* C2841: the control a person is pointing at, or a button they have focused, in *region*:
     a part they are working in (a Right about to be pressed). A merge leaves it, and the row
     holding it, where it is, and holds a new row that would land above it (`mergeChildren`),
     so the press lands on what was aimed at. Two of the operator's four Right marks never
     posted: a later decision's row was drawn above the record, in the window, and the press
     landed on the line Right had moved down from. */
  var POINTED = 'button, a[href], summary, label, input, select, textarea';
  function pointedAt(region) {
    var el = null;
    try {
      var hovered = region.querySelectorAll(':hover');
      if (hovered.length) el = hovered[hovered.length - 1].closest(POINTED);
    } catch (x) { el = null; }
    // A disabled control takes no press, so there is none to land: one busy on itself (Run the
    // check again's "Checking…" under the pointer that pressed it) is drawn with its answer,
    // never kept busy until the pointer moves and another redraw comes (C3360).
    if (el && el.disabled) el = null;
    // A switch (the control strip's toggles, C3748) draws a state: held under the pointer it
    // would show the state from before a change made elsewhere, a wrong thing looking right.
    // It moves no row, so it is never held; its press sends the change it names.
    if (el && el.getAttribute && el.getAttribute('role') === 'switch') el = null;
    // So is a disclosure's summary that draws a count (the In progress chip, `data-draws-state`):
    // held under the pointer it said "1 running" while the list it opens said "Running now · 2"
    // (the operator, 2026-11-16); it moves no row, so it is drawn with its list.
    if (el && el.hasAttribute && el.hasAttribute('data-draws-state')) el = null;
    if (el && region.contains(el)) return el;
    var a = root.document.activeElement;
    return a && a.tagName === 'BUTTON' && a.getAttribute('role') !== 'switch' && a !== region &&
      region.contains(a) ? a : null;
  }

  /* Whether a part a person is working in is at or after *ref* among its siblings, in the
     window: a node drawn before *ref* would push it down. */
  function heldAfter(ref, ctx) {
    var at = shownAt(ref);
    if (!at || !ctx.keep.length || at.getBoundingClientRect().top >= root.innerHeight) return false;
    for (var n = at; n; n = n.nextSibling) {
      if (n.nodeType === 1 && holdsPart(n, ctx)) return true;
    }
    return false;
  }

  function holdWhileEditing(e) {
    var region = e.detail && e.detail.target;
    if (!e.detail || !e.detail.shouldSwap || !region || !isLiveUpdate(e.detail)) return;
    var why = holdReason(region);
    if (!why) return;
    // C2810: a region the merge can redraw is no longer held whole while a person edits, has
    // an entry open or reviews a card there. The merge leaves exactly that part as it is
    // (`heldParts`) and draws the rest, new rows above the window counted; the part says
    // newer data is waiting, and is drawn once the person is done, as before. An action in
    // flight still holds the whole region: its answer needs the place it was sent from.
    if (why === 'sending' || !mergeSpec(e.detail)) e.detail.shouldSwap = false;
    region.setAttribute('data-held', '1');
    // The skipped redraw's open entries are the person's own, still open: nothing to reopen.
    delete keptOpen[region.id];
    if (why !== 'editing') { notePaused(region, why); return; }
    var editing = editingIn(region);
    var unit = editUnit(editing, region);
    if (!unit.querySelector('.held-note')) {
      var note = root.document.createElement('span');
      note.className = 'held-note';
      note.setAttribute('role', 'status');
      note.textContent = HELD_WORDS;
      unit.appendChild(note);
    }
  }

  /* PURE over the DOM: the keys of the open `<details data-keep="…">` inside *region*. A
     details a person opened is their state, as a ticked box is (C472). */
  function openKeys(region) {
    var out = [];
    if (!region || !region.querySelectorAll) return out;
    var open = region.querySelectorAll('details[data-keep][open]');
    for (var i = 0; i < open.length; i++) out.push(open[i].getAttribute('data-keep'));
    return out;
  }

  /* Before ANY swap that replaces a region by its id (a live redraw, a person's own request,
     or the redraw a released hold asks for), note what was open; after it settles, open the
     same keys again in the region that replaced it. A key the new region no longer draws is
     simply not there. */
  var keptOpen = {};
  function rememberOpen(e) {
    var region = e.detail && e.detail.target;
    if (!region || !region.id) return;
    var keys = openKeys(region);
    // What is open NOW: an entry closed since an earlier skipped redraw is not opened again.
    if (keys.length) keptOpen[region.id] = keys;
    else delete keptOpen[region.id];
  }
  function reopenKept() {
    for (var id in keptOpen) {
      if (!Object.prototype.hasOwnProperty.call(keptOpen, id)) continue;
      var region = root.document.getElementById(id);
      var keys = keptOpen[id];
      delete keptOpen[id];
      if (!region) continue;
      var all = region.querySelectorAll('details[data-keep]');
      for (var i = 0; i < all.length; i++) {
        if (keys.indexOf(all[i].getAttribute('data-keep')) >= 0) all[i].open = true;
      }
    }
  }

  /* C4459: a filter form that applies at once (`data-apply-at-once`, Activity's; the proposal:
     "filters that apply at once, with no Show button"). A change sends it; a tick inside one
     of its menus (a <details>, Kind's) sends it when that menu closes, so several are chosen
     in one go rather than a page load per tick. */
  function sendFilters(form) {
    if (form.requestSubmit) form.requestSubmit(); else form.submit();
  }
  function applyAtOnce(e) {
    var form = e.target && e.target.form;
    if (!form || !form.hasAttribute('data-apply-at-once')) return;
    var menu = e.target.closest ? e.target.closest('details') : null;
    if (menu && form.contains(menu)) { menu.setAttribute('data-changed', 'true'); return; }
    sendFilters(form);
  }
  function applyOnMenuClose(e) {
    var menu = e.target;
    if (!menu || menu.tagName !== 'DETAILS' || menu.open) return;
    if (menu.getAttribute('data-changed') !== 'true') return;
    var form = menu.closest('form[data-apply-at-once]');
    if (!form) return;
    menu.removeAttribute('data-changed');
    sendFilters(form);
  }

  /* C4456: an intent's section list scrolls in its own column (nmas-v2.css), so a section
     chosen far down it would draw with the list at its top and the chosen one out of sight.
     The list scrolls itself, never the page, to show the chosen one. C4682: a tab strip is
     the same case sideways (`.tabs` scrolls across at phone width, and a chosen tab past
     the screen's edge was drawn out of view), so it scrolls itself across the same way. */
  function showChosenSection(scope) {
    var from = scope && scope.querySelectorAll ? scope : root.document;
    var lists = from.querySelectorAll('.intent-sec-list');
    for (var i = 0; i < lists.length; i++) {
      var on = lists[i].querySelector('.intent-sec-link.on');
      if (!on || lists[i].scrollHeight <= lists[i].clientHeight) continue;
      var top = on.getBoundingClientRect().top - lists[i].getBoundingClientRect().top
        + lists[i].scrollTop;
      if (top < lists[i].scrollTop || top + on.offsetHeight > lists[i].scrollTop + lists[i].clientHeight) {
        lists[i].scrollTop = Math.max(0, top - (lists[i].clientHeight - on.offsetHeight) / 2);
      }
    }
    var strips = root.document.querySelectorAll('.tabs');
    for (var j = 0; j < strips.length; j++) {
      var tab = strips[j].querySelector('.tab.on');
      if (!tab || strips[j].scrollWidth <= strips[j].clientWidth) continue;
      var left = tab.getBoundingClientRect().left - strips[j].getBoundingClientRect().left
        + strips[j].scrollLeft;
      if (left < strips[j].scrollLeft || left + tab.offsetWidth > strips[j].scrollLeft + strips[j].clientWidth) {
        strips[j].scrollLeft = Math.max(0, left - (strips[j].clientWidth - tab.offsetWidth) / 2);
      }
    }
  }

  /* Board NA-R: a section's open or closed state as this viewer last left it
     (`<details data-remember="…">`), kept in this browser only: a convenience, so a store the
     browser refuses forgets it and the section draws as its template says. */
  /* Only a person's own press on the section's summary is remembered (a click, which Enter and
     Space on it make too): a `toggle` cannot tell a person from a redraw, and a redrawn
     section drawn open fired one that overwrote what the person chose. */
  function rememberToggle(e) {
    var s = e.target && e.target.closest ? e.target.closest('summary') : null;
    var d = s ? s.parentNode : null;
    if (!d || d.tagName !== 'DETAILS' || !d.hasAttribute('data-remember')) return;
    try {
      // The press is about to flip it: what it will be is what is kept.
      root.localStorage.setItem('nmas-open:' + d.getAttribute('data-remember'), d.open ? '0' : '1');
    } catch (x) { /* storage refused: nothing kept */ }
  }
  /* Over the whole document after every swap: an outerHTML swap settles on the element it
     replaced, so its target holds none of the new sections (found by
     tests/test_attention_sections.py in a real browser). */
  function applyRemembered(scope) {
    var at = scope && scope.querySelectorAll ? scope : root.document;
    var all = at.querySelectorAll('details[data-remember]');
    for (var i = 0; i < all.length; i++) {
      var v = null;
      try { v = root.localStorage.getItem('nmas-open:' + all[i].getAttribute('data-remember')); }
      catch (x) { v = null; }
      if (v === '0') all[i].open = false;
      else if (v === '1') all[i].open = true;
    }
  }

  /* A sortable table (`table[data-sortable="<key>"]`, the Fixes list; the operator,
     2026-11-17): a header's button sorts the drawn rows by its column (each cell's `data-v`,
     its `th`'s `data-type` "num" or "text"); pressed again, the other way. The choice is kept
     in this browser only (`nmas-sort:<key>`), a convenience: a store the browser refuses
     forgets it and the table keeps the server's order. Applied again after every redraw. A
     stable sort, so rows equal in the column keep the server's order. */
  function sortTable(t, col, dir) {
    var body = t.tBodies && t.tBodies[0];
    var th = t.querySelectorAll('thead th[data-col]');
    if (!body || !th[col]) return;
    var num = th[col].getAttribute('data-type') === 'num';
    var rows = Array.prototype.slice.call(body.rows);
    rows.sort(function (a, b) {
      var x = a.cells[col] ? a.cells[col].getAttribute('data-v') || '' : '';
      var y = b.cells[col] ? b.cells[col].getAttribute('data-v') || '' : '';
      var c = num ? (parseFloat(x) || 0) - (parseFloat(y) || 0) : (x < y ? -1 : x > y ? 1 : 0);
      return dir === 'desc' ? -c : c;
    });
    for (var i = 0; i < rows.length; i++) body.appendChild(rows[i]);
    for (var j = 0; j < th.length; j++) {
      if (j === col) th[j].setAttribute('aria-sort', dir === 'desc' ? 'descending' : 'ascending');
      else th[j].removeAttribute('aria-sort');
    }
  }
  function sortClicked(e) {
    var b = e.target && e.target.closest ? e.target.closest('th[data-col] > button.th-sort') : null;
    var t = b ? b.closest('table[data-sortable]') : null;
    if (!t) return;
    var th = b.parentNode, col = parseInt(th.getAttribute('data-col'), 10);
    // A new column starts as its header says (`data-first`: runs and last run most first).
    var first = th.getAttribute('data-first') === 'desc' ? 'desc' : 'asc';
    var now = th.getAttribute('aria-sort');
    var dir = now === 'ascending' ? 'desc' : now === 'descending' ? 'asc' : first;
    sortTable(t, col, dir);
    try {
      root.localStorage.setItem('nmas-sort:' + t.getAttribute('data-sortable'),
                                JSON.stringify({col: col, dir: dir}));
    } catch (x) { /* storage refused: nothing kept */ }
  }
  function applySorted(scope) {
    var at = scope && scope.querySelectorAll ? scope : root.document;
    var all = at.querySelectorAll('table[data-sortable]');
    for (var i = 0; i < all.length; i++) {
      var v = null;
      try { v = JSON.parse(root.localStorage.getItem('nmas-sort:' + all[i].getAttribute('data-sortable')) || 'null'); }
      catch (x) { v = null; }
      if (v && typeof v.col === 'number' && (v.dir === 'asc' || v.dir === 'desc')) sortTable(all[i], v.col, v.dir);
    }
  }

  /* A LIVE REDRAW MERGES WHAT CHANGED INTO THE PAGE; IT NEVER REPLACES THE REGION (C2810, the
     operator, 2026-11-08: "Live refresh never interrupts the person. A refresh keeps scroll
     position, focus, open or closed disclosures, text in inputs, and marks (Right/Wrong). It
     doesn't flash, and nothing above the reader shifts: new items above the viewport show as
     'N new, show them' instead of pushing the page."). Each live region replaced itself whole
     on every announcement (outerHTML or innerHTML), so a focused button, an open entry with no
     key, a body loaded into a row and the reader's place went with it, and Needs attention was
     caught half drawn between the swap and the settle that reopened its rows.

     How: every element a region drew is remembered with the server's own copy of it
     (`drawnFrom`, the page's regions as parsed, before Alpine or htmx touched them, and each
     redraw's answer after). A live answer is compared with that copy, not with the page: an
     element whose copy equals its new version is left exactly as it is, whatever the person
     did to it (opened, typed in, focused, scrolled, marked). One that changed has only the
     attributes the server changed set, and its children merged the same way, matched by their
     key (`id`, `data-key`, or a disclosure's `data-keep`; a list's rows carry one) and
     otherwise by their place among their unkeyed siblings. What the page made itself (a body
     a person loaded into a row, Load more's rows, Alpine's parts, a held note) has no copy,
     so the merge keeps it where it is. A new keyed row that would land above the top of the
     window is drawn hidden, and "N new, show them" says so instead of pushing the page down.

     Mercury's own merge, not a library's (idiomorph, htmx's morph extension): anything that
     ships in Mercury has its licence decided by the operator, and this needs only what the
     page already holds. */
  var drawnFrom = typeof root.WeakMap === 'function' ? new root.WeakMap() : null;
  var MERGE_OUTER = 'nmas-merge-outer', MERGE_INNER = 'nmas-merge-inner';
  var NEW_WORDS = ' new, show them';
  /* A heading's tag: what "N new" never counts among what a merge holds (C4529). */
  var HEADING = /^H[1-6]$/;

  function isRegion(el) {
    return !!(el && el.nodeType === 1 && (el.getAttribute('hx-trigger') || '').indexOf('nmas:') >= 0);
  }

  /* htmx's own passing classes, and the marks this file puts on a region while it holds or
     asks (a hold, an action in flight, a live request), are never part of what the server
     drew. */
  var PAGE_MARKS = ['data-held', 'data-nmas-sending', 'data-nmas-live'];
  function scrub(el) {
    if (!el || el.nodeType !== 1) return;
    var marked = [el].concat(Array.prototype.slice.call(
      el.querySelectorAll('[data-held], [data-nmas-sending], [data-nmas-live]')));
    for (var m = 0; m < marked.length; m++) {
      for (var p = 0; p < PAGE_MARKS.length; p++) marked[m].removeAttribute(PAGE_MARKS[p]);
    }
    var all = [el].concat(Array.prototype.slice.call(el.querySelectorAll('[class*="htmx-"]')));
    for (var i = 0; i < all.length; i++) {
      var c = all[i].getAttribute('class');
      if (c === null || c.indexOf('htmx-') < 0) continue;
      var kept = c.split(/\s+/).filter(function (t) { return t && t.indexOf('htmx-') !== 0; });
      if (kept.length) all[i].setAttribute('class', kept.join(' '));
      else all[i].removeAttribute('class');
    }
  }

  /* Pair each node under *live* with its copy under *copy* (the same shape, node for node). */
  function remember(live, copy) {
    if (!drawnFrom || !live || !copy) return;
    drawnFrom.set(live, copy);
    var a = live.childNodes, b = copy.childNodes;
    if (a.length !== b.length) return;
    for (var i = 0; i < a.length; i++) remember(a[i], b[i]);
  }

  /* Remember *el* as the server drew it: a copy taken before anything on the page changed it. */
  function capture(el) {
    if (!drawnFrom || !el || el.nodeType !== 1) return;
    var copy = el.cloneNode(true);
    scrub(copy);
    remember(el, copy);
  }

  /* Every outermost region under *scope* (or *scope* itself). */
  function captureRegions(scope) {
    if (!drawnFrom || !scope || !scope.querySelectorAll) return;
    if (isRegion(scope)) { capture(scope); return; }
    var all = scope.querySelectorAll('[hx-trigger*="nmas:"]');
    for (var i = 0; i < all.length; i++) {
      var up = all[i].parentNode, inner = false;
      while (up && up !== scope && up.nodeType === 1) {
        if (isRegion(up)) { inner = true; break; }
        up = up.parentNode;
      }
      if (!inner) capture(all[i]);
    }
  }

  /* A swap that was not a merge drew a region afresh (its first load, a person's own request,
     a hold's redraw): remember it as drawn. Content a person loaded INTO a region (a row's
     body, Load more's page) is the page's own and stays unremembered, so a merge keeps it.
     Except a part the region itself draws, answered in place by a press (`data-live-part`:
     Needs attention's Run the check again): its answer is the server's drawing of that part,
     remembered as such, so the region's next redraw brings it to what the server draws then.
     Left unremembered, the merge kept the answer as the page's own and drew the server's new
     control beside it: two controls after one press (C3360). */
  var LIVE_PART = 'data-live-part';
  var merging = false;
  function captureSwapped(e) {
    if (merging || !drawnFrom) return;
    var t = e.detail && e.detail.target;
    if (!t || t.nodeType !== 1) return;
    // A merge's own swap: its region already holds the server's copy, and the page's changes
    // must not be taken for the server's.
    if (t.nmasMerged) { delete t.nmasMerged; return; }
    var now = t.isConnected ? t : (t.id ? root.document.getElementById(t.id) : null);
    if (!now) return;
    if (isRegion(now) || now.hasAttribute(LIVE_PART)) { capture(now); markUnread(now); return; }
    var up = now.parentNode;
    while (up && up.nodeType === 1) {
      if (isRegion(up)) return;                     // loaded into a region: the page's own
      up = up.parentNode;
    }
    captureRegions(now);
  }

  /* An out-of-band part the server sent with another answer (Monitoring's Firing count with
     its list, C2251) is the server's drawing too: remembered as drawn, so the region around it
     merges it rather than keeping it as the page's own. */
  function captureOob(e) {
    if (merging || !drawnFrom) return;
    var t = e.detail && e.detail.target;
    if (!t || t.nodeType !== 1) return;
    if (t.nmasOobMerged) { delete t.nmasOobMerged; return; }
    var now = t.isConnected ? t : (t.id ? root.document.getElementById(t.id) : null);
    if (now) capture(now);
  }

  /* An out-of-band part the page holds the server's copy of, sent again whole (its own
     element, the same id), merges as a region does: replaced, it was drawn again on every
     answer that carried it (Monitoring's Firing count, measured by tests/test_live_merge.py). */
  function mergeOob(e) {
    var d = e.detail, t = d && d.target, f = d && d.fragment;
    if (!d || !d.shouldSwap || !t || !f || !drawnFrom) return;
    var els = Array.prototype.filter.call(f.childNodes, function (n) { return n.nodeType === 1; });
    if (els.length !== 1 || els[0].tagName !== t.tagName || (els[0].id || '') !== (t.id || '')) return;
    if (!drawnFrom.get(t)) {
      // Outside any region, so never remembered: the same drawing again is left alone (and
      // remembered from now on); a different one is htmx's to replace.
      var now = t.cloneNode(true);
      scrub(now);
      if (!now.isEqualNode(els[0])) return;
      d.shouldSwap = false;
      remember(t, els[0]);
      t.nmasOobMerged = true;
      return;
    }
    d.shouldSwap = false;
    mergeRegion(true, t, f);
    delete t.nmasMerged;
    t.nmasOobMerged = true;       // its `htmx:oobAfterSwap` is not a fresh drawing to capture
  }

  /* PURE over a node: its key among its siblings, or '' (matched by its place). */
  function keyOf(n) {
    if (!n || n.nodeType !== 1) return '';
    var v = n.getAttribute('id');
    if (v) return '#' + v;
    v = n.getAttribute('data-key');
    if (v) return 'k:' + v;
    v = n.getAttribute('data-keep');
    return v ? 'p:' + v : '';
  }

  function tokens(s) { return String(s || '').split(/\s+/).filter(function (t) { return !!t; }); }

  /* Set on *live* only what the server changed between *was* and *next*: an attribute the
     server left alone keeps what the page made of it (a disclosure's open, Alpine's style). */
  function mergeAttrs(live, was, next) {
    var i, name, a, b;
    for (i = 0; i < next.attributes.length; i++) {
      name = next.attributes[i].name; b = next.attributes[i].value; a = was.getAttribute(name);
      if (a === b || name === 'open') continue;
      if (name === 'class') {
        var ta = tokens(a), tb = tokens(b), j;
        for (j = 0; j < ta.length; j++) if (tb.indexOf(ta[j]) < 0) live.classList.remove(ta[j]);
        for (j = 0; j < tb.length; j++) if (ta.indexOf(tb[j]) < 0) live.classList.add(tb[j]);
      } else {
        live.setAttribute(name, b);
      }
    }
    for (i = 0; i < was.attributes.length; i++) {
      name = was.attributes[i].name;
      if (name === 'open' || next.hasAttribute(name)) continue;
      if (name === 'class') {
        var gone = tokens(was.attributes[i].value);
        for (var k = 0; k < gone.length; k++) live.classList.remove(gone[k]);
      } else {
        live.removeAttribute(name);
      }
    }
  }

  function sameChildren(a, b) {
    var x = a.childNodes, y = b.childNodes;
    if (x.length !== y.length) return false;
    for (var i = 0; i < x.length; i++) if (!x[i].isEqualNode(y[i])) return false;
    return true;
  }

  /* Bring *live* (drawn from its copy) to *next*, keeping everything the server left alone. */
  /* PURE over two elements: whether *next* asks for something as it is drawn (an htmx `load`,
     `revealed` or `intersect` trigger) where *was* did not ask the same. */
  function startsAgain(was, next) {
    if (!was || was.nodeType !== 1 || !next || next.nodeType !== 1) return false;
    var a = was.getAttribute('hx-trigger') || '', b = next.getAttribute('hx-trigger') || '';
    return a !== b && /(^|[\s,])(load|revealed|intersect)([\s,]|$)/.test(b);
  }

  /* PURE over the DOM: whether *node* holds something a person did that its drawing does not:
     a checkbox or radio whose tick differs from the drawn one, a select whose choice differs
     from the drawn one (the first option when none is drawn selected), or a part being edited
     (`editingIn`: typed text, a focused field, `data-editing="true"`). */
  function personsIn(node) {
    if (!node || !node.querySelectorAll) return false;
    if (editingIn(node)) return true;
    var ticks = node.querySelectorAll('input[type=checkbox], input[type=radio]');
    for (var i = 0; i < ticks.length; i++) {
      if (!ticks[i].disabled && ticks[i].checked !== ticks[i].defaultChecked) return true;
    }
    var sels = node.querySelectorAll('select');
    for (var j = 0; j < sels.length; j++) {
      var s = sels[j], drawn = s.multiple ? -1 : 0;
      for (var k = 0; k < s.options.length; k++) {
        if (s.options[k].selected !== s.options[k].defaultSelected) {
          if (s.multiple) return true;
        }
        if (!s.multiple && s.options[k].defaultSelected) drawn = k;
      }
      if (!s.multiple && s.options.length && s.selectedIndex !== drawn) return true;
    }
    return false;
  }

  /* Returns the node that stands for *next* afterwards: *live* itself, or what replaced it. */
  function morph(live, next, ctx) {
    var was = drawnFrom.get(live);
    if (!was) return live;                           // the page's own: kept as it is
    if (live === ctx.fresh && live !== ctx.root && live.parentNode) {
      // The unit a person pressed in: drawn whole from the answer they asked for (C4226).
      var drawn = root.document.importNode(next, true);
      live.parentNode.replaceChild(drawn, live);
      remember(drawn, next);
      ctx.drew.push(drawn);
      return drawn;
    }
    if (was.isEqualNode(next)) return live;          // unchanged: untouched
    // C4315: the control under the pointer or focused, drawn disabled by the server, is not
    // held: a disabled control takes no press, so there is no press to land (`pointedAt`'s own
    // rule), and held it offered one the server had taken away (the Intent editor's Commit,
    // pressable under the pointer after its check said stopped; measured 2026-12-13 in
    // Firefox). Drawn in its place, as the server drew it.
    if (live === ctx.pointed && next.nodeType === 1 && next.hasAttribute('disabled') &&
        !live.hasAttribute('disabled')) {
      ctx.keep = ctx.keep.filter(function (k) { return k !== live; });
    }
    if (ctx.keep.indexOf(live) >= 0) return live;    // a person is working in it: drawn later
    if (live.nodeType !== 1) {
      if (live.nodeValue !== next.nodeValue) live.nodeValue = next.nodeValue;
      drawnFrom.set(live, next);
      return live;
    }
    // An Alpine component the server drew differently starts again from what it drew, as a
    // redraw always made it: its state (busy, a late answer's words) belongs to the drawing it
    // came with. One the server left alone keeps its state (an open menu, a form's choices).
    // So does an element whose new triggers fire as it is drawn (`load`, `revealed`): htmx
    // fires those on an element's first wiring only.
    // A component holding what a person did (a tick, a radio or an option they changed, text
    // they typed, or a kept part) is merged in place instead, so their work survives a redraw
    // they did not ask for (C4229: one Devices row's change cleared every tick). The control
    // under the pointer or focused is not such work (`holdsWork`).
    // A copy marked only to go down to a kept part again (`revisitUp`) is not the server
    // drawing the component differently: it is merged, never started again (C4230).
    var restart = startsAgain(was, next) ||
        (live.hasAttribute('x-data') && !holdsWork(live, ctx) && !personsIn(live) &&
         !drawnAlike(was, next));
    if (live !== ctx.root && restart && live.parentNode) {
      var made = root.document.importNode(next, true);
      live.parentNode.replaceChild(made, live);
      remember(made, next);
      return made;
    }
    mergeAttrs(live, was, next);
    if (!sameChildren(was, next)) mergeChildren(live, next, ctx);
    drawnFrom.set(live, next);
    return live;
  }

  /* The node a new one is placed before: hidden rows waiting to be shown are skipped. */
  function shownAt(node) {
    while (node && (node.nodeType !== 1 || node.hasAttribute('data-nmas-new'))) node = node.nextSibling;
    return node;
  }

  /* Whether a node placed before *ref* in *parent* lands above the top of the window, where
     drawing it would push down what the person is reading. */
  function landsAbove(ref, parent) {
    var at = shownAt(ref);
    if (at) return at.getBoundingClientRect().top < 0;
    return parent.getBoundingClientRect().bottom < 0;
  }

  function holdsPart(node, ctx) {
    for (var i = 0; i < ctx.keep.length; i++) {
      if (node === ctx.keep[i] || (node.contains && node.contains(ctx.keep[i]))) return true;
    }
    return false;
  }

  /* Whether *node* holds a kept part other than the control under the pointer or focused
     (`ctx.pointed`, C2841's keep). That keep is about where a press lands, and a component
     started again is drawn in the same place; its state belongs to its drawing. Counted as
     work, it kept the update page's Check again saying "Still no answer" after the check had
     answered and the server had drawn it anew (the pressed button keeps the focus). */
  function holdsWork(node, ctx) {
    for (var i = 0; i < ctx.keep.length; i++) {
      var k = ctx.keep[i];
      if (k === ctx.pointed) continue;
      if (node === k || (node.contains && node.contains(k))) return true;
    }
    return false;
  }

  /* PURE over nodes: the ids drawn in *node* (itself and every element under it). */
  function idsIn(node) {
    var out = [];
    if (!node || node.nodeType !== 1) return out;
    if (node.id) out.push(node.id);
    var all = node.querySelectorAll('[id]');
    for (var i = 0; i < all.length; i++) out.push(all[i].id);
    return out;
  }

  /* A new row that draws an id a kept row holds is that row's successor (the same record,
     drawn again under a new key: C2841's incident decided again, its dry run's Right in both).
     It goes right after the row the person is working in, never above it: drawn above, it was
     the page's first element of that id, so the Right the person pressed sent its answer into
     the new row (`hx-target="#heal-mark-…"`) and the row they aimed at never drew it, and the
     row above was hidden behind "N new, show them" though nothing new was there. Where it
     lands depended on the rows between them: none (a test alone) put it after; any (rows the
     same network's other records drew, measured 2026-11-09) put it above. */
  function successorsAfter(order, kept) {
    if (!kept.length) return order;
    var held = kept.map(function (k) { return idsIn(k); });
    var moved = [], out = [], i, j;
    for (i = 0; i < order.length; i++) {
      var o = order[i], owner = -1;
      if (o && o.fresh) {
        var ids = idsIn(o.fresh);
        for (j = 0; j < kept.length && owner < 0; j++) {
          for (var n = 0; n < ids.length; n++) if (held[j].indexOf(ids[n]) >= 0) { owner = j; break; }
        }
      }
      if (owner >= 0) moved.push({o: o, after: kept[owner]});
      else out.push(o);
    }
    for (i = 0; i < moved.length; i++) {
      for (j = 0; j < out.length; j++) {
        if ((out[j] && (out[j].node || out[j])) === moved[i].after) { out.splice(j + 1, 0, moved[i].o); break; }
      }
      if (j === out.length) out.push(moved[i].o);
    }
    return out;
  }

  /* C2850: the entry of *plan* (`mergeChildren`'s) for the KEYED child of *kids* that holds
     the control a person points at (`ctx.pointed`) and was matched to the server's drawing by
     its key, or null. That child is pinned: it keeps its place among its siblings while it is
     pointed at. Only a keyed child moves when the server orders its siblings anew; an unkeyed
     one is matched by its place among the unkeyed (whitespace included), so it is never
     reordered, and moved before the text it followed it was matched to nothing on the next
     merge and drawn anew (measured 2026-12-07: the History tab's whole list replaced, its
     held new row shown). */
  function pinnedIn(kids, used, plan, ctx) {
    if (!ctx.pointed) return null;
    for (var i = 0; i < kids.length; i++) {
      var c = kids[i];
      if (c.nodeType !== 1 || used.indexOf(c) < 0 || !keyOf(drawnFrom.get(c)) ||
          !(c === ctx.pointed || c.contains(ctx.pointed))) continue;
      for (var j = 0; j < plan.length; j++) if (plan[j].was === c) return plan[j];
    }
    return null;
  }

  /* Merge *next*'s children into *live*'s (see the comment above `drawnFrom`). */
  function mergeChildren(live, next, ctx) {
    var kids = Array.prototype.slice.call(live.childNodes);
    var mine = kids.filter(function (n) { return !drawnFrom.get(n); });
    // Every child the page's own (a body a person loaded in): it stays whole.
    if (kids.length && mine.length === kids.length) return;
    var byKey = {}, ownByKey = {}, loose = [], used = [], i, k;
    for (i = 0; i < kids.length; i++) {
      var was = drawnFrom.get(kids[i]);
      if (!was) { k = keyOf(kids[i]); if (k) ownByKey[k] = kids[i]; continue; }
      k = keyOf(was);
      if (k && !byKey[k]) byKey[k] = kids[i]; else loose.push(kids[i]);
    }
    var plan = [], from = 0, wanted = Array.prototype.slice.call(next.childNodes);
    for (i = 0; i < wanted.length; i++) {
      var n = wanted[i], m = null;
      k = keyOf(n);
      if (k) {
        m = byKey[k] || null;
        if (!m && ownByKey[k] && used.indexOf(ownByKey[k]) < 0) {
          // The page's own version of this keyed part (a person's answer drawn in its place).
          used.push(ownByKey[k]); plan.push({node: ownByKey[k]}); continue;
        }
      } else {
        for (var j = from; j < loose.length; j++) {
          var w = drawnFrom.get(loose[j]);
          if (used.indexOf(loose[j]) < 0 && w.nodeType === n.nodeType && w.nodeName === n.nodeName) {
            m = loose[j]; from = j + 1; break;
          }
        }
      }
      if (m && used.indexOf(m) < 0) { used.push(m); plan.push({node: morph(m, n, ctx), was: m}); }
      else plan.push({fresh: n});
    }
    // What the server no longer draws leaves, except a row a person loaded more rows after
    // (Load more's page follows it): it moved down a page, it did not end.
    var lastOwn = -1;
    for (i = 0; i < kids.length; i++) if (!drawnFrom.get(kids[i]) && keyOf(kids[i])) lastOwn = i;
    // And a part a person is working in stays until they are done.
    var keptBefore = [];
    for (i = 0; i < kids.length; i++) {
      var c = kids[i];
      if (used.indexOf(c) >= 0 || !drawnFrom.get(c)) continue;
      if (i < lastOwn && keyOf(drawnFrom.get(c))) { keptBefore.push(c); continue; }
      if (holdsPart(c, ctx)) { keptBefore.push(c); continue; }
      if (c.parentNode === live) live.removeChild(c);
    }
    // The page's own children, and rows kept so, stay after the ELEMENT they followed. Never
    // after the whitespace between rows: text is matched by its place among the unkeyed, so a
    // new row drawn above moves which text a kept row followed, and the row with it (C3399:
    // History's run of break-glass rows put the opened record above the run, one row up,
    // under the person's pointer, C2841's defect back).
    // C2850: the child holding the control a person points at (`ctx.pointed`), matched by its
    // key and drawn again, keeps its place as a kept row does, after the element it followed,
    // however the server orders it now (a self-healing row is its incident's, and an incident
    // decided again sorts to the top). Judged here, at every level the control sits under
    // (the row among its rows, and any keyed part it sits in among its own siblings), so
    // nothing it sits in moves under the pointer, and a new row the server draws above it is
    // still held behind "N new, show them" (`heldAfter`: the pinned row holds the pointed
    // control, a kept part). Once the pointer leaves, the region is merged again and the row
    // goes to its place (C4223, `drawOnLeave`).
    var pinned = pinnedIn(kids, used, plan, ctx);
    var after = {}, lead = [], anchor = null;
    for (i = 0; i < kids.length; i++) {
      var kid = kids[i];
      var stays = (!drawnFrom.get(kid) && used.indexOf(kid) < 0) || keptBefore.indexOf(kid) >= 0;
      if (stays || (pinned && kid === pinned.was)) {
        var put = stays ? kid : pinned;
        if (anchor === null) lead.push(put);
        else (after[anchor] = after[anchor] || []).push(put);
      } else if (used.indexOf(kid) >= 0 && kid.nodeType === 1) {
        anchor = used.indexOf(kid);
      }
    }
    var order = lead.slice();
    for (i = 0; i < plan.length; i++) {
      if (plan[i] !== pinned) order.push(plan[i]);
      var at = plan[i].node ? used.indexOf(plan[i].was || plan[i].node) : -1;
      if (at >= 0 && after[at]) order = order.concat(after[at]);
    }
    order = successorsAfter(order, keptBefore);
    var cur = live.firstChild;
    for (i = 0; i < order.length; i++) {
      var o = order[i];
      if (o && o.fresh) {
        var made = root.document.importNode(o.fresh, true);
        if (ctx.hold && keyOf(o.fresh) && (landsAbove(cur, live) || heldAfter(cur, ctx))) {
          made.setAttribute('data-nmas-new', '1');
          made.setAttribute('hidden', '');
        }
        live.insertBefore(made, cur);
        remember(made, o.fresh);
        markBelow(made, ctx);
        continue;
      }
      var node = o.node || o;
      if (node === cur) cur = cur.nextSibling;
      else live.insertBefore(node, cur);
    }
  }

  /* The focused element before a merge, to give its focus back if the merge moved it. */
  function focusIn(region) {
    var a = root.document.activeElement;
    return a && a !== root.document.body && region.contains(a) ? {el: a, id: a.id} : null;
  }
  function giveFocusBack(was, region) {
    if (!was || root.document.activeElement === was.el) return;
    var el = was.el.isConnected ? was.el : (was.id ? root.document.getElementById(was.id) : null);
    if (el && region.contains(el) && el.focus) {
      try { el.focus({preventScroll: true}); } catch (x) { el.focus(); }
    }
  }

  /* A countable row (the region's `data-count-new` selector) a merge drew below the window
     while a card holds the region (`ctx.paused`): drawn, and counted in the note, since
     nothing else says it arrived (the Lab 9 demo rehearsal, 2026-12-01: the scan incident that
     came while a card was open was found only by a reload). */
  function markBelow(made, ctx) {
    if (!ctx.paused || !ctx.countable || !made.matches || !made.matches(ctx.countable)) return;
    if (made.hasAttribute('data-nmas-new')) return;
    if (made.getBoundingClientRect().top >= root.innerHeight) made.setAttribute('data-nmas-new-below', '1');
  }

  /* The note's words: "N new, show them", or where the region names what it lists
     (`data-new-noun`), "1 new incident · Show". */
  function newWords(region, n) {
    var noun = region.getAttribute('data-new-noun');
    return noun ? n + ' new ' + noun + (n === 1 ? '' : 's') + ' · Show' : n + NEW_WORDS;
  }

  /* "N new, show them": the rows a merge drew hidden above the window (and, while a card holds
     the region, its countable rows drawn below it, `markBelow`), counted in one quiet control
     fixed at the top of the window, which moves nothing on the page. Pressed, they are drawn
     and the window goes to the first of them. */
  function drawNewNote(region) {
    if (!holdReason(region)) {
      // The hold is over: the rows below are where the person will find them as the list
      // draws again, so they are not counted any more.
      var below = region.querySelectorAll('[data-nmas-new-below]');
      for (var k = 0; k < below.length; k++) below[k].removeAttribute('data-nmas-new-below');
    }
    var waiting = region.querySelectorAll('[data-nmas-new], [data-nmas-new-below]');
    // C4529: a heading held with them (a new day's, over the rows it heads) labels the new
    // rows and is not one of them; counted only when nothing else waits, so it is still shown.
    var rows = Array.prototype.filter.call(waiting, function (n) { return !HEADING.test(n.tagName); });
    var note = null;
    for (var i = 0; i < region.children.length; i++) {
      if (region.children[i].classList.contains('live-new')) { note = region.children[i]; break; }
    }
    if (!waiting.length) { if (note) region.removeChild(note); return; }
    if (!note) {
      note = root.document.createElement('div');
      note.className = 'live-new';
      note.setAttribute('role', 'status');
      var b = root.document.createElement('button');
      b.type = 'button';
      b.className = 'btn btn-small live-new-show';
      b.title = 'Drawn where you are not reading; shown when you ask, so the page does not move';
      note.appendChild(b);
      region.insertBefore(note, region.firstChild);
    }
    note.firstChild.textContent = newWords(region, rows.length || waiting.length);
  }
  function showNew(e) {
    var b = e.target && e.target.closest ? e.target.closest('.live-new-show') : null;
    if (!b) return;
    var region = b.parentNode.parentNode;
    var waiting = region.querySelectorAll('[data-nmas-new], [data-nmas-new-below]');
    for (var i = 0; i < waiting.length; i++) {
      waiting[i].removeAttribute('data-nmas-new');
      waiting[i].removeAttribute('data-nmas-new-below');
      waiting[i].removeAttribute('hidden');
    }
    region.removeChild(b.parentNode);
    if (waiting.length && waiting[0].scrollIntoView) waiting[0].scrollIntoView({block: 'start'});
  }

  /* htmx wires what a merge added (its hx- attributes) here, at once: handed back to htmx's
     settle instead, its `[autofocus]` step would take the focus from the person on every
     redraw. Elements left as they were are not wired twice (htmx compares their attributes). */
  function wire(els) {
    if (!root.htmx || !root.htmx.process) return;
    for (var i = 0; i < els.length; i++) if (els[i].isConnected) root.htmx.process(els[i]);
  }

  /* A pressed unit a merge drew whole (C4226) is the answer htmx would have swapped in, and
     htmx says so with `htmx:load` once it has wired new content (its settle task): said here
     too, once wired, so what waits on that word (a second press after the first's answer is
     bound, tests/test_update_button.py's C1955) hears it. The autofocus step stays out. */
  function loaded(els) {
    if (!root.htmx || !root.htmx.trigger) return;
    for (var i = 0; i < els.length; i++) if (els[i].isConnected) root.htmx.trigger(els[i], 'htmx:load');
  }

  /* Merge an answer into its region: *outer* the region itself redrawn (its outerHTML), else
     its children (innerHTML). A region the page holds no copy of, or an answer that is not
     one element of the same kind, is replaced as htmx would have. Returns [] (htmx's settle has
     nothing left to wire). */
  function mergeRegion(outer, target, fragment, hold) {
    target.nmasMerged = true;
    var pressed = target.nmasPressed || null;
    delete target.nmasPressed;
    var drew = [];
    var done = mergeInto(outer, target, fragment, hold, pressed, drew);
    // Wired once the answer's own request has ended: a merged region is the element that
    // asked, and htmx drops a request (a redrawn card's `load`) from an element still asking.
    root.setTimeout(function () { wire(done); loaded(drew); }, 0);
    return [];
  }

  function mergeInto(outer, target, fragment, hold, pressed, drew) {
    var ctx = {hold: hold !== false, keep: heldParts(target), root: target,
               pointed: pointedAt(target), fresh: null, drew: drew || [],
               // A region a person's card holds (the Lab 9 demo rehearsal, 2026-12-01): the
               // rows it declares countable (`data-count-new`) that the merge draws out of
               // sight are counted too (`markBelow`), not only those above the window.
               paused: !!holdReason(target),
               countable: target.getAttribute('data-count-new') || ''};
    var before = [];
    if (pressed && pressed.isConnected && target.contains(pressed)) {
      // C4226: what the person pressed in is the answer's, never inside a part kept from it
      // (a form around both cards, kept for the text typed in the other, would keep the
      // pressed card as it was; `morph` draws the unit itself whole before any keep).
      ctx.keep = ctx.keep.filter(function (k) { return !k.contains(pressed); });
      ctx.fresh = pressed;
      revisitUp(pressed.parentNode, target);
      before = Array.prototype.slice.call(target.querySelectorAll('.set-result'));
    }
    var kept = focusIn(target);
    var els = Array.prototype.filter.call(fragment.childNodes, function (n) { return n.nodeType === 1; });
    var next = els.length === 1 ? els[0] : null;
    merging = true;
    try {
      if (outer && (!next || !drawnFrom.get(target) || next.tagName !== target.tagName ||
                    (next.id || '') !== (target.id || '') ||
                    startsAgain(drawnFrom.get(target), next))) {
        var parent = target.parentNode, made = [];
        Array.prototype.slice.call(fragment.childNodes).forEach(function (n) {
          parent.insertBefore(n, target);
          if (n.nodeType === 1) { capture(n); made.push(n); }
        });
        parent.removeChild(target);
        return made;
      }
      if (outer) {
        morph(target, next, ctx);
      } else if (!drawnFrom.get(target)) {
        while (target.firstChild) target.removeChild(target.firstChild);
        target.appendChild(fragment);
        capture(target);
        return [target];
      } else {
        var copy = drawnFrom.get(target).cloneNode(false);
        Array.prototype.slice.call(fragment.childNodes).forEach(function (n) { copy.appendChild(n); });
        mergeChildren(target, copy, ctx);
        drawnFrom.set(target, copy);
      }
    } finally {
      merging = false;
    }
    keptRevisited(ctx.keep, target, ctx.pointed);
    if (ctx.fresh) {
      // C4228 on a merged press: the answers it drew are unread until seen (`captureSwapped`
      // returns on a merge's own swap, so they are marked here).
      var said = target.querySelectorAll('.set-result');
      for (var s = 0; s < said.length; s++) if (before.indexOf(said[s]) < 0) markUnread(said[s]);
    }
    // Ages are the page's to draw: drawn before the browser paints the merge (clock times
    // come drawn by the server, in the viewer's zone).
    drawAges(target);
    giveFocusBack(kept, target);
    drawNewNote(target);
    return [target];
  }

  /* A live answer merges (`htmx:beforeSwap`, after the holds have had their say). */
  /* PURE over a swap's detail: the merge's swap for a live answer, or a person's press inside
     the region it swaps (C4226, `pressedUnit`), to a region the page holds the server's copy
     of, or '' (any other swap is htmx's own). */
  function mergeSpec(d) {
    if (!d || !d.target || !drawnFrom || !drawnFrom.get(d.target)) return '';
    if (!isLiveUpdate(d) && !pressedUnit(d)) return '';
    var src = (d.requestConfig && d.requestConfig.elt) || d.elt || d.target;
    var holder = src.closest ? src.closest('[hx-swap]') : null;
    var spec = d.swapOverride || (holder ? holder.getAttribute('hx-swap') : '') || 'innerHTML';
    var parts = String(spec).split(/\s+/);
    if (parts[0] === 'outerHTML') parts[0] = MERGE_OUTER;
    else if (parts[0] === 'innerHTML') parts[0] = MERGE_INNER;
    else return '';
    return parts.join(' ');
  }
  function mergeLive(e) {
    var d = e.detail, spec = d && d.shouldSwap ? mergeSpec(d) : '';
    if (!spec) return;
    d.swapOverride = spec;
    var unit = isLiveUpdate(d) ? null : pressedUnit(d);
    if (unit) d.target.nmasPressed = unit;
  }

  function defineMerge() {
    if (!root.htmx || !root.htmx.defineExtension || !drawnFrom) return;
    root.htmx.defineExtension('nmas-merge', {
      handleSwap: function (style, target, fragment) {
        if (style !== MERGE_OUTER && style !== MERGE_INNER) return false;
        return mergeRegion(style === MERGE_OUTER, target, fragment);
      }
    });
    // The extension is asked for by the page's <body>: every swap starts from inside it.
    var b = root.document.body, ext = b.getAttribute('hx-ext');
    if (!ext || tokens(ext.replace(/,/g, ' ')).indexOf('nmas-merge') < 0) {
      b.setAttribute('hx-ext', ext ? ext + ',nmas-merge' : 'nmas-merge');
    }
  }

  /* The page's regions as the server drew them, before Alpine (the last deferred script) or
     htmx (at DOMContentLoaded) touches them: this file runs between the two. */
  if (root.document && root.document.body && drawnFrom) {
    captureRegions(root.document.body);
    defineMerge();
  }

  /* Boards AI1 and AI2 (C1843): the spend panel under the top bar's AI chip is read when it
     opens, and again on each recorded call (`ai_calls`) while it is open: never while it is
     closed (every page carries it) and never on a timer. A Turn off pressed in it is answered
     in it, and its `settings` re-reads the chip alone, so the answer stays to be read. */
  /* Opened by a person, it reads at once (`nmas-ai-open`); re-read on a recorded call while
     open, it is a live redraw (`nmas:ai_spend`), which the page-wide hold keeps from replacing
     what a person is typing in it (C2268: with no `nmas:` prefix the hold never applied). */
  function aiSpendPanel(e) {
    var doc = root.document, d = doc.getElementById('ai-spend');
    var panel = d && d.open ? doc.getElementById('nmas-ai-panel') : null;
    var live = !!(e && typeof e.type === 'string' && e.type.indexOf('nmas:') === 0);
    if (panel && root.htmx) root.htmx.trigger(panel, live ? 'nmas:ai_spend' : 'nmas-ai-open');
    return !!panel;
  }
  /* Board P7 (card P7, stage 1): the assistant's box takes the focus when its panel opens, and
     on the first opening once its head and body are drawn. */
  function focusAssistant() {
    var box = root.document.getElementById('asst-q');
    if (box && !box.disabled && box.offsetParent) box.focus();
  }
  /* A panel opened again on page load (`init`) takes no focus: the page keeps it. */
  var asstQuiet = false;
  function assistantDrawn(e) {
    if (!e.target || e.target.id !== 'asst-body') return;
    if (asstQuiet) { asstQuiet = false; return; }
    focusAssistant();
  }
  /* Stage 2 (docs/design/assistant.md, "Persistent across pages"): whether the panel is open is
     this browser's convenience, kept in localStorage and read in a try, so a blocked store
     just starts closed. The thread itself is Mercury's (routes/assistant_v2.panel). */
  var ASST_OPEN_KEY = 'nmas-asst-open';
  function keepAssistantOpen(open) {
    try { root.localStorage.setItem(ASST_OPEN_KEY, open ? '1' : '0'); } catch (e) { /* closed */ }
  }
  function assistantWasOpen() {
    try { return root.localStorage.getItem(ASST_OPEN_KEY) === '1'; } catch (e) { return false; }
  }
  function aiSpendToggled(e) {
    if (e.target && e.target.id === 'ai-spend') aiSpendPanel();
  }
  /* C2056 (board AI2): a Needs attention row's "Open the spend panel" (`data-ai-open`, its href
     the panel's own fragment) opens the panel in place, as the chip does, and so does a page
     loaded with that fragment (the link opened in a new tab). Opening the <details> fires its
     `toggle`, which reads the panel (aiSpendPanel): one way in. Already open, there is no
     `toggle` to come, so it reads the panel itself: Firefox opens a <details> holding the
     fragment's target on its own, and that `toggle` can fire before htmx has wired the panel,
     its read lost (C2067). */
  var AI_PANEL_HASH = '#nmas-ai-panel';
  function aiSpendOpen() {
    var d = root.document.getElementById('ai-spend');
    if (!d) return false;
    if (d.open) return aiSpendPanel();
    d.open = true;
    return true;
  }
  function aiSpendOpenClicked(e) {
    var a = e.target && e.target.closest && e.target.closest('[data-ai-open]');
    if (!a) return;
    e.preventDefault();
    aiSpendOpen();
  }
  /* Esc, or the panel's own close, closes it and gives the chip its focus back. */
  function aiSpendClose(e) {
    var d = root.document.getElementById('ai-spend');
    if (!d || !d.open) return;
    var closing = e.type === 'keydown' ? e.key === 'Escape'
      : !!(e.target && e.target.closest && e.target.closest('[data-ai-close]'));
    if (!closing) return;
    d.open = false;
    var s = d.querySelector('summary');
    if (s && s.focus) s.focus();
  }
  /* C4452 (docs/UX_FORK.md step 2): a menu drawn as a <details data-close-outside> (the top
     bar's Status) closes on Esc, giving its summary the focus back, and on a press outside it. */
  function closeOutsideMenus(e) {
    var open = root.document.querySelectorAll('details[data-close-outside][open]');
    for (var i = 0; i < open.length; i++) {
      var d = open[i];
      if (e.type === 'keydown') {
        if (e.key !== 'Escape') continue;
        d.open = false;
        var s = d.querySelector('summary');
        if (s && s.focus) s.focus();
      } else if (!(e.target && d.contains(e.target))) {
        d.open = false;
      }
    }
  }

  /* The pause's words where the person is: in the open entry, under its summary (with Show it
     now), or beside the action in flight. One note per region; the reason it names is the
     current one. */
  function notePaused(region, why) {
    var old = region.querySelectorAll('.held-note');
    for (var i = 0; i < old.length; i++) old[i].parentNode.removeChild(old[i]);
    var note = root.document.createElement('p');
    note.className = 'held-note';
    note.setAttribute('role', 'status');
    note.setAttribute('data-held-why', why);
    var words = root.document.createElement('span');
    words.textContent = why === 'open' ? PAUSED_WORDS : (why === 'review' ? REVIEW_WORDS
                                                                           : SENDING_WORDS);
    note.appendChild(words);
    if (why === 'open' || why === 'review') {
      var button = root.document.createElement('button');
      button.type = 'button';
      button.className = 'btn btn-small btn-outline held-resume';
      button.textContent = 'Show it now';
      button.title = why === 'open'
        ? 'Redraws the list now; the entries open now stay open and load again'
        : 'Redraws the page now: this card closes, and nothing is sent';
      note.appendChild(root.document.createTextNode(' '));
      note.appendChild(button);
    }
    if (why === 'open') {
      var entry = openedIn(region);
      var summary = entry.querySelector('summary');
      if (summary && summary.nextSibling) entry.insertBefore(note, summary.nextSibling);
      else entry.appendChild(note);
    } else if (why === 'review') {
      var card = reviewedIn(region);
      card.insertBefore(note, card.firstChild);
    } else {
      var at = sendingIn(region);
      (at.parentNode || region).insertBefore(note, at.nextSibling);
    }
  }

  /* Ask a held region again: the redraw it skipped. Its open entries are noted first, so the
     redraw opens them again. */
  function redrawHeld(region, pressed) {
    region.removeAttribute('data-held');
    var notes = region.querySelectorAll('.held-note');
    for (var j = 0; j < notes.length; j++) {
      // The note whose Show it now was pressed stays, busy on itself, until the redraw lands.
      if (pressed && notes[j].contains(pressed)) continue;
      notes[j].parentNode.removeChild(notes[j]);
    }
    var url = region.getAttribute('hx-get');
    if (url && root.htmx) {
      // A hold that ended by itself merges, as a live redraw does (C2810); Show it now redraws
      // the region whole, as its words say (the card under review closes).
      var swap = region.getAttribute('hx-swap') || 'outerHTML';
      if (!pressed && drawnFrom && drawnFrom.get(region)) {
        swap = swap.replace(/^outerHTML/, MERGE_OUTER).replace(/^innerHTML/, MERGE_INNER);
      }
      var asked = root.htmx.ajax('GET', url, {target: region, swap: swap});
      if (pressed && asked && asked.then) {
        // A redraw that did not land (the region is still this one) leaves the hold as it
        // was and the button pressable again; the failure is said by `neverSilent`.
        var settle = function () {
          if (!pressed.isConnected) return;
          pressed.disabled = false;
          pressed.removeAttribute('aria-busy');
          pressed.textContent = 'Show it now';
          if (holdReason(region)) region.setAttribute('data-held', '1');
        };
        asked.then(settle, settle);
      }
    }
  }

  /* Once nothing holds a held region (no editing, no action in flight, no entry open), ask
     for it again; while a reason remains, its note says the current one. */
  function releaseHeld() {
    var held = root.document.querySelectorAll('[data-held="1"]');
    for (var i = 0; i < held.length; i++) {
      var region = held[i], why = holdReason(region);
      if (!why) { redrawHeld(region); continue; }
      var note = region.querySelector('.held-note');
      var noted = note ? (note.getAttribute('data-held-why') || 'editing') : '';
      if (noted !== why && why !== 'editing') notePaused(region, why);
    }
  }

  /* Show it now: the person asks for the newer list while an entry is open. Refused while an
     action in the region is in flight: its answer would have nowhere to land. */
  function resumeHeld(e) {
    var b = e.target && e.target.closest ? e.target.closest('.held-resume') : null;
    if (!b) return;
    var region = b.closest('[data-held="1"]');
    if (!region || sendingIn(region) || editingIn(region)) return;
    // Busy on itself until the redraw answers (C2001).
    b.disabled = true;
    b.setAttribute('aria-busy', 'true');
    b.textContent = 'Showing…';
    redrawHeld(region, b);
  }

  /* The live stepper's counter (the operator, 2026-11-16): the running step's seconds since it
     began, ticked in the page every second from its own start (`time[data-elapsed]`); the
     server is never asked. */
  function tickElapsed() {
    var list = root.document.querySelectorAll('time[data-elapsed]');
    var now = Date.now();
    for (var i = 0; i < list.length; i++) {
      var t = Date.parse(list[i].getAttribute('data-elapsed'));
      if (t !== t) continue;
      var s = Math.max(0, Math.round((now - t) / 1000));
      list[i].textContent = s >= 60 ? Math.floor(s / 60) + ' min ' + (s % 60) + ' s' : s + ' s';
    }
  }

  function drawAges(scope) {
    var list = (scope || root.document).querySelectorAll('time[data-age]');
    var now = Date.now();
    for (var i = 0; i < list.length; i++) {
      var t = Date.parse(list[i].getAttribute('data-age'));
      if (t === t) list[i].textContent = ageWords(t, now);
    }
  }

  /* One time zone per screen (docs/UI_RULES.md; the operator, 2026-11-12): the server draws
     every time in the viewer's kept zone (`_macros.clock`, routes/v2.clock_words), so this
     script writes none, but on a viewer's first visit (`firstVisitZone`). Its forms, the
     server's: data-clock '' "19:00", "seconds" "19:00:12", "date" "Oct 31 19:00",
     "date-seconds" "Oct 31 19:00:12", "date-year" "Oct 31 2026 19:00", "day" "Oct 31 2026". */
  function clockWords(t, mode) {
    var opts = mode === 'day' ? {year: 'numeric'} : {hour: '2-digit', minute: '2-digit', hour12: false};
    if (mode === 'date' || mode === 'date-seconds' || mode === 'date-year' || mode === 'day') { opts.month = 'short'; opts.day = 'numeric'; }
    if (mode === 'date-year') { opts.year = 'numeric'; }
    if (mode === 'seconds' || mode === 'date-seconds') { opts.second = '2-digit'; }
    try {
      // en-US writes "Oct 31, 2026, 19:00": every comma out, as the server writes it.
      return new Intl.DateTimeFormat('en-US', opts).format(new Date(t)).replace(/,/g, '');
    } catch (e) {
      return null;
    }
  }

  /* The viewer's zone at the instant *t*, its short name ("MST"), or '' without Intl. */
  function clockZone(t) {
    try {
      var parts = new Intl.DateTimeFormat('en-US', {timeZoneName: 'short'}).formatToParts(new Date(t));
      for (var i = 0; i < parts.length; i++) if (parts[i].type === 'timeZoneName') return parts[i].value;
    } catch (e) { /* no Intl: the words stand without it */ }
    return '';
  }

  /* The browser's own zone, its IANA name ("America/Denver"), or '' without Intl. */
  function browserZone() {
    try { return root.Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { return ''; }
  }

  /* A picker's choice (`_macros.clock_option`) names its time in its label, its zone always
     named, the instant's UTC on its hover ("2026-11-08 19:41:07 UTC"). */
  var CHOICE_UTC = /^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d) UTC$/;
  var CHOICE_WORDS = /(?:([A-Z][a-z]{2}) \d{1,2} (\d{4} )?)?\d\d:\d\d(:\d\d)? \S+/;

  /* This page's times drawn again in the browser's zone, the zone named beside the first as
     the server draws a page, every zone mark moved to it, and each picker's choice with its
     zone (C3292): the first visit's redraw (`firstVisitZone`). */
  function redrawTimes() {
    var list = root.document.querySelectorAll('time[data-clock]'), named = null;
    for (var i = 0; i < list.length; i++) {
      var t = Date.parse(list[i].getAttribute('datetime')), mode = list[i].getAttribute('data-clock') || '';
      var words = t === t ? clockWords(t, mode) : null;
      if (!words) continue;
      var z = mode === 'day' ? '' : clockZone(t);
      if (z && (named === null || z !== named)) { words += ' ' + z; if (named === null) named = z; }
      list[i].textContent = words;
    }
    if (named !== null) {
      var marks = root.document.querySelectorAll('[data-zone-named]');
      for (var m = 0; m < marks.length; m++) marks[m].setAttribute('data-zone-named', named);
    }
    var opts = root.document.querySelectorAll('option[title]');
    for (var j = 0; j < opts.length; j++) {
      var utc = CHOICE_UTC.exec(opts[j].getAttribute('title') || ''), was = CHOICE_WORDS.exec(opts[j].textContent);
      if (!utc || !was) continue;
      var at = Date.parse(utc[1] + 'T' + utc[2] + 'Z');
      var form = was[1] ? (was[2] ? 'date-year' : (was[3] ? 'date-seconds' : 'date')) : (was[3] ? 'seconds' : '');
      var now = at === at ? clockWords(at, form) : null, oz = at === at ? clockZone(at) : '';
      if (!now) continue;
      opts[j].textContent = opts[j].textContent.replace(was[0], oz ? now + ' ' + oz : now);
    }
  }

  /* A viewer's first visit (no zone kept for them: the page's <body data-tz-first>): the
     browser's zone is sent once, as their own setting (routes/settings_v2.time_zone,
     source=browser, kept only while none is), and on its answer this page's times are drawn
     once in it, the zone named beside the first, as the server draws every page after. A
     failed send changes nothing: the page keeps the host's zone, named. */
  function firstVisitZone() {
    var body = root.document.body, url = body && body.getAttribute('data-tz-first');
    var zone = browserZone();
    if (!url || !zone || !root.fetch) return;
    body.removeAttribute('data-tz-first');
    var form = new root.FormData();
    form.append('zone', zone);
    form.append('source', 'browser');
    root.fetch(url, {method: 'POST', body: form, headers: {'HX-Request': 'true'}}).then(function (r) {
      if (!r.ok) { if (root.console) root.console.warn('NMAS: the time zone was not kept: ' + r.status); return; }
      // C4539: the charts draw in the zone the page carries, now the one just kept.
      body.setAttribute('data-tz-kept', zone);
      redrawTimes();
    }, function (e) {
      if (root.console) root.console.warn('NMAS: the time zone was not kept: ' + e);
    });
  }

  function drawLive() {
    var dot = root.document.getElementById('nmas-live');
    if (!dot || !root.NMAS || !root.NMAS.live) return;
    var st = root.NMAS.live().state || 'not_connected';
    if (dot.getAttribute('data-live') === st) return;
    dot.setAttribute('data-live', st);
    var word = dot.querySelector('.live-word');
    if (word) word.textContent = liveWords(st);
    dot.setAttribute('title', liveWords(st) + (st === 'connected' ? ': panels update as their readers announce'
      : ': a background read that finishes now is not shown until the panel is next loaded'));
  }

  /* An announcement becomes an htmx event on <body>; the fragment that draws
     that key names it in its hx-trigger. One loader per key, written out, so
     the subscription scan (tests/test_invalidation_map.py) reads each one. */
  var relayedAt = {}, askedAt = {};
  function relay(key) {
    relayedAt[key] = Date.now();
    if (root.htmx) root.htmx.trigger(root.document.body, 'nmas:' + key);
  }

  /* PURE: the keys a fragment listens for (its hx-trigger) that were relayed AFTER its
     request began, so the answer it just drew may predate them. Measured 2026-10-02 in a
     real browser: an announcement relayed 18 ms after the sidebar's count began loading
     was dropped (a fragment's listener is not attached while it is fetching and settling),
     and the count stayed wrong until the next one. */
  function missedKeys(trigger, relayed, asked) {
    var out = [], re = /nmas:([a-z_]+) from:body/g, m;
    while ((m = re.exec(trigger || '')) !== null) {
      // Strictly later: a relay starts its own request in the same millisecond.
      if (relayed[m[1]] !== undefined && relayed[m[1]] > asked) out.push(m[1]);
    }
    return out;
  }

  function noteAsked(e) {
    var el = e.detail && e.detail.elt, target = e.detail && e.detail.target, now = Date.now();
    if (el && el.id) askedAt[el.id] = now;
    // And under the TARGET's id: a button that swaps a fragment into another element (a
    // card's confirm into the card) begins the request the new fragment answers; a job
    // announcing while it is in flight was lost (2026-10-03, the rotate card in a real browser).
    if (target && target.id && target !== el) askedAt[target.id] = now;
  }

  function catchUpMissed(e) {
    var el = e.detail && e.detail.elt;
    if (!el || !el.id || askedAt[el.id] === undefined) return;
    var asked = askedAt[el.id];
    delete askedAt[el.id];
    var now = root.document.getElementById(el.id);
    var missed = missedKeys(now ? now.getAttribute('hx-trigger') : '', relayedAt, asked);
    if (missed.length) relay(missed[0]);       // one re-read covers every key it listens to
  }

  /* PURE: the keys the regions drawn IN FLIGHT listen for, each once, from their hx-trigger
     values. A region in flight is one the server drew busy with a listener (`aria-busy="true"`
     and an `nmas:` trigger: a run still reading, a job still working). */
  function inFlightKeys(triggers) {
    var out = [], seen = {}, re = /nmas:([a-z_]+) from:body/g, m;
    for (var i = 0; i < (triggers || []).length; i++) {
      re.lastIndex = 0;
      while ((m = re.exec(triggers[i] || '')) !== null) {
        if (!seen[m[1]]) { seen[m[1]] = true; out.push(m[1]); }
      }
    }
    return out;
  }

  /* A page that loads holding a region IN FLIGHT is current only until that work ends, and
     its end is announced once. Announced before this page's channel first connected, it was
     never heard, and the region stayed "running" until a reload (C2988: a Show commands run
     that ended in the moment between its page being drawn and the channel connecting). So on
     the FIRST connect each key such a region listens for is relayed once: one re-read, made
     after the channel is hearing, so nothing later is missed. A page with nothing in flight
     asks nothing: a page just loaded is current (nmas_invalidation.js). Never a timer's read:
     it runs once, when the page's own tick first sees the channel connected. */
  var firstConnectSeen = false;
  function catchUpInFlight() {
    if (firstConnectSeen || !root.NMAS || !root.NMAS.live) return;
    if ((root.NMAS.live().state || '') !== 'connected') return;
    firstConnectSeen = true;
    var all = root.document.querySelectorAll('[aria-busy="true"][hx-trigger*="nmas:"]'), t = [];
    for (var i = 0; i < all.length; i++) t.push(all[i].getAttribute('hx-trigger'));
    var keys = inFlightKeys(t);
    for (var k = 0; k < keys.length; k++) relay(keys[k]);
  }
  function relayReachability() { relay('reachability'); }
  function relayIntegrationHealth() { relay('integration_health'); }
  function relayRecords() { relay('records'); }
  function relayCoverageReporting() { relay('coverage_reporting'); }
  function relayCoverage() { relay('coverage'); }
  function relayFleetCharts() { relay('fleet_charts'); }
  function relayActivityDays() { relay('activity_days'); }
  function relayHistoryNewest() { relay('history_newest'); }
  function relayHistoryIndex() { relay('history_index'); }
  function relayHeartbeatPlan() { relay('heartbeat_plan'); }
  function relayDeviceOverview() { relay('device_overview'); }
  function relayAlerts() { relay('alerts'); }
  function relayDrift() { relay('drift'); }
  function relayReads() { relay('reads'); }
  function relayDashboards() { relay('dashboards'); }
  function relaySettings() { relay('settings'); }
  function relayJobHealth() { relay('job_health'); }
  function relayCiVerdict() { relay('ci_verdict'); }
  function relayAppVersion() { relay('app_version'); }
  function relayNetbox() { relay('netbox'); }
  function relayRemote() { relay('remote'); }
  function relayBaselines() { relay('baselines'); }
  function relayDeployJob() { relay('deploy_job'); }
  function relayGoldens() { relay('goldens'); }
  function relayAdjacencies() { relay('adjacencies'); }
  function relayRestarts() { relay('restarts'); }
  // A fault drill declared (modules/fault_drills.py): History draws each declaration.
  function relayFaultDrills() { relay('fault_drills'); }
  function relayDrained() { relay('drained'); }
  function relayAcknowledgements() { relay('acknowledgements'); }
  function relayAttention() { relay('attention'); }
  function relayHostKeys() { relay('host_keys'); }
  // What else moves a Needs attention row (attention.SOURCE_KEYS, the operator,
  // 2026-10-02): the page and the sidebar's count could not hear these.
  function relayDeviceState() { relay('device_state'); }
  function relayIntent() { relay('intent'); }
  function relayInventory() { relay('inventory'); }
  function relayPending() { relay('pending'); }
  function relayRolledBack() { relay('rolled_back'); }
  function relayCapturePreview() { relay('capture_preview'); }
  function relayDeviceHolds() { relay('device_holds'); }
  function relayRotation() { relay('rotation'); }
  function relayPrivileged() { relay('privileged'); }
  // Gate 1b: the incident card's saved plans redraw when one is saved, promoted or approved.
  function relaySavedPlans() { relay('saved_plans'); }
  function relayReload() { relay('reload'); }
  function relayRestoreIntent() { relay('restore_intent'); }
  function relayDiagnosis() { relay('diagnosis'); }
  function relayPersistRead() { relay('persist_read'); }
  function relayFleetChange() { relay('fleet_change'); }
  function relayDeviceProgress() { relay('device_progress'); }
  function relayTemplates() { relay('templates'); }
  function relaySave() { relay('save'); }
  function relayCredentials() { relay('credentials'); }
  function relayReadAccount() { relay('read_account'); }
  function relayReadAccountProbe() { relay('read_account_probe'); }
  function relayTopology() { relay('topology'); }
  function relayLogs() { relay('logs'); }
  function relayDhcp() { relay('dhcp'); }
  function relaySdn() { relay('sdn'); }
  function relayControllerDeploy() { relay('controller_deploy'); }
  function relayControllerPreview() { relay('controller_preview'); }
  function relayOpenflowConfigure() { relay('openflow_configure'); }
  function relayNsotExport() { relay('nsot_export'); }
  function relayCodeRepo() { relay('code_repo'); }
  function relaySavedViews() { relay('saved_views'); }
  function relayDiscovery() { relay('ztp_discovery'); }
  function relayPathTrace() { relay('path_trace'); }
  function relayAiCalls() { relay('ai_calls'); }
  // Board R5's screen 3: an incident's status line redraws its investigation's live step.
  function relayAiStep() { relay('ai_step'); }
  // Credentials › Profiles: a profile's Test ended, so its card draws the answer (C2664).
  function relayProfileTest() { relay('profile_test'); }
  // The assistant's chat: a question's step or end redraws its turn in the open panel.
  function relayAssistant() { relay('assistant'); }

  /* A LONG PLAN IS READ BEFORE IT IS APPROVED (the operator's item 3, 2026-11-15: "collapse
     only long plans, and then Approve stays disabled until each step has been opened"; board
     R5's screen 4). A plan card of more than three steps draws each collapsed
     (`details[data-plan-step]`) and its Approve disabled (`data-needs-steps`); each step opened
     is marked, and once every one has been, Approve is enabled. The marks are the page's: a
     live redraw that leaves the card alone keeps them (the merge sets only what the server
     changed), and a new plan draws its own steps closed and its Approve disabled again. */
  function planStepOpened(e) {
    var d = e.target;
    if (!d || !d.hasAttribute || !d.hasAttribute('data-plan-step') || !d.open) return;
    d.setAttribute('data-opened', '1');
    var card = d.closest ? d.closest('[data-card="plan"]') : null;
    if (!card) return;
    var steps = card.querySelectorAll('details[data-plan-step]');
    var seen = card.querySelectorAll('details[data-plan-step][data-opened]');
    var approve = card.querySelector('[data-needs-steps]');
    if (!approve || !steps.length || seen.length !== steps.length) return;
    approve.disabled = false;
    approve.removeAttribute('data-needs-steps');
  }
  function relayAiFeedback() { relay('ai_feedback'); }
  function relayNotifications() { relay('notifications'); }
  /* C2406: a record landed in one of History's sources (its timeline's one key). */
  function relayHistory() { relay('history'); }
  function relayLists() { relay('lists'); }
  function relayActiveList() { relay('active_list'); }
  function relayPosture() { relay('posture'); }
  function relayPeople() { relay('people'); }
  function relayTimeZone() { relay('time_zone'); }
  function relayBreakglass() { relay('breakglass'); }
  function relayInProgress() { relay('in_progress'); }
  function relayConsoleZtp() { relay('console_ztp'); }
  function relayConsoleServers() { relay('console_servers'); }

  /* PURE: whether the sidebar's count may be out of date, and why, from the live channel's
     state and the moment its oldest source passes its promise (data-stale-at), naming that
     source (data-stale-source, C2329). '' when it is current. */
  function badgeDoubt(liveState, staleAtMs, nowMs, staleSource) {
    if (liveState && liveState !== 'connected') {
      return 'May be out of date: ' + liveWords(liveState).toLowerCase()
        + '. It catches up when they reconnect.';
    }
    if (staleAtMs === staleAtMs && staleAtMs !== null && nowMs > staleAtMs) {
      return 'May be out of date: ' + (staleSource ? staleSource + ', a source it counts,'
        : 'a source it counts') + ' has not been read within its promise.';
    }
    return '';
  }

  /* NEVER A FROZEN PAGE SHOWN AS CURRENT (C2003, the operator's Lab 8 walk, 2026-10-28: SDN ›
     Responses stopped updating and looked current). A live region's `.stale-note` carries the
     moment its drawing passes its promise (data-stale-at) and the promise (data-promise, in
     seconds), as the sidebar's count does; the page's one-second tick judges it, asking
     nothing. Not live yet (the first connect) is not a doubt: a page just loaded is current. */
  var NOT_LIVE = {disconnected: 1, silent: 1, failed: 1};
  /* What holds a redraw (`holdReason`), and what the person does to let it through. */
  var HELD_FOR = {review: ['the card open below', 'Send or close it'],
                  editing: ['what you are typing', 'Send or clear it'],
                  sending: ['the action in flight', 'Wait for its answer'],
                  open: ['the entry open below', 'Close it']};

  /* PURE: what a live region's note says after its "Last updated <age>", from the live
     channel's state, the moment its drawing passes its promise, the promise in seconds, now,
     why a redraw of it is held (`holdReason`, '' when nothing holds it), and whether a redraw
     already arrived and was held (the region's data-held). null when it is current; otherwise
     {words, reload}. Reload is offered only when nothing holds the region: a reload would
     close what holds it, the step HITL exists for (C2001). */
  function staleNote(liveState, staleAtMs, promiseS, nowMs, holdWhy, skipped) {
    var down = !!NOT_LIVE[liveState];
    var late = staleAtMs === staleAtMs && staleAtMs !== null && nowMs > staleAtMs;
    if (!down && !late) return null;
    var held = holdWhy ? HELD_FOR[holdWhy] || HELD_FOR.review : null;
    if (held && skipped && !down) {
      return {words: ': newer data is waiting, held for ' + held[0] + '. ' + held[1]
                + ' to see it.', reload: false};
    }
    var cause = down ? liveWords(liveState).toLowerCase()
      : 'no update has arrived in ' + (promiseS > 0 ? 'the ' + promiseS + ' s it promises'
                                                    : 'the time it promises');
    if (held) {
      return {words: ': ' + cause + ', so this page may be out of date; a reload would close '
                + held[0] + '. ' + held[1] + ' first.', reload: false};
    }
    return {words: ': ' + cause + ', so this page may be out of date.', reload: true};
  }

  /* This tab's own id, kept for the tab's life (sessionStorage), so the stalls of one tab can
     be told from another's; '' when storage is refused (a private window). */
  function tabId() {
    try {
      var id = root.sessionStorage.getItem('nmas-tab');
      if (!id) {
        id = Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
        root.sessionStorage.setItem('nmas-tab', id);
      }
      return id;
    } catch (e) { return ''; }
  }

  /* PURE: a stall's record as the page sends it (C2003; `stall_capture.PAGE_FIELDS` and
     `LIVE_FIELDS`): the page, the tab, when the note was shown, the drawing's time and
     promise, what the note says, the region and whether a redraw is held, the live
     connection's detail, and the last 20 live events (`NMAS.log()`). */
  function stallBody(page, tab, nowMs, drawnAt, staleAt, promiseS, words, regionId, held,
                     live, events) {
    return {page: {page: page, tab: tab, shown_at: new Date(nowMs).toISOString(),
                   drawn_at: drawnAt || '', stale_at: staleAt || '', promise_s: promiseS,
                   words: words, region: regionId || '', held: held || ''},
            live: live, events: (events || []).slice(-20)};
  }

  /* THE STALL CAPTURES ITSELF (C2003, the operator, 2026-11-02: "no live catching by me"):
     posted the moment a stale note is shown, to the record History's "Page stalls" reads.
     Fire and forget: a post that fails is said in the console, never on the page. */
  function reportStall(note, said, region, nowMs) {
    var N = root.NMAS;
    if (!root.fetch || !N || !N.liveDetail) return;
    var time = note.querySelector ? note.querySelector('time') : null;
    var body = stallBody(root.location.pathname + root.location.search, tabId(), nowMs,
                         time ? time.getAttribute('datetime') : '',
                         note.getAttribute('data-stale-at'),
                         parseInt(note.getAttribute('data-promise') || '0', 10),
                         said.words, region ? region.id : '', region ? holdReason(region) : '',
                         N.liveDetail(), N.log ? N.log() : []);
    root.fetch('/v2/diagnostics/stall', {
      method: 'POST', keepalive: true,
      headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
      body: JSON.stringify(body)
    }).then(function (r) {
      if (!r.ok && root.console) root.console.warn('NMAS: the stall was not recorded: ' + r.status);
    }, function (e) {
      if (root.console) root.console.warn('NMAS: the stall was not recorded: ' + e);
    });
  }

  /* A PAGE BEING LEFT IS NOT A STALL (C4649). Firefox cancels a page's requests the moment a
     navigation starts, the live channel's long poll among them, so the channel drops
     ("transport error") while the page being left still runs its tick until the next one
     arrives: every stall captured on the NMAS host (16, 2026-11-03 to 11-10) was a drop 0.1 to
     0.6 s before its note, on a tab whose next page connected 0.5 to 4.5 s after the drop.
     For LEAVE_GRACE_MS after `beforeunload` no note changes and no stall is recorded; a page
     still here after it (a download, a leave that did not happen) draws and records then. */
  var LEAVE_GRACE_MS = 12000;      // about 2.5 x the slowest next connection measured, 4.5 s
  var leftAt = null;
  if (root.addEventListener) {
    root.addEventListener('beforeunload', function () { leftAt = Date.now(); });
  }

  /* PURE: whether a page told it is being left at *leftAtMs* is still within the grace. */
  function leaving(leftAtMs, nowMs) {
    return leftAtMs !== null && nowMs >= leftAtMs && nowMs - leftAtMs < LEAVE_GRACE_MS;
  }

  /* Each live region's stale note, drawn from `staleNote`; the DOM is touched only when what
     it says changes. Run on the frame's one-second tick. */
  function drawStale() {
    var notes = root.document.querySelectorAll('.stale-note[data-stale-at]');
    if (!notes.length) return;
    var now = Date.now();
    if (leaving(leftAt, now)) return;
    var live = root.NMAS && root.NMAS.live ? (root.NMAS.live().state || '') : '';
    for (var i = 0; i < notes.length; i++) {
      var note = notes[i];
      // C2052: a Reload that follows the page's own address (a pick put there since it drew).
      var here = note.querySelector('.stale-reload[data-reload-here]');
      if (here && here.href !== root.location.href) here.href = root.location.href;
      var region = note.parentNode && note.parentNode.closest
        ? note.parentNode.closest('[hx-trigger]') : null;
      var at = Date.parse(note.getAttribute('data-stale-at') || '');
      var said = staleNote(live, at === at ? at : null,
                           parseInt(note.getAttribute('data-promise') || '0', 10), now,
                           region ? holdReason(region) : '',
                           !!region && region.getAttribute('data-held') === '1');
      var key = said ? said.words + (said.reload ? ' |reload' : '') : '';
      if ((note.getAttribute('data-said') || '') === key) continue;
      note.setAttribute('data-said', key);
      // C2003: the moment it is SHOWN (hidden until now), the stall records itself, once.
      if (said && note.hidden) reportStall(note, said, region, now);
      note.hidden = !said;
      if (!said) continue;
      var why = note.querySelector('.stale-why');
      if (why) why.textContent = said.words;
      var reload = note.querySelector('.stale-reload');
      if (reload) reload.hidden = !said.reload;
    }
  }

  /* The sidebar's count (on every v2 page): marked while it may be out of date. Run on the
     frame's one-second tick and after each push; it asks nothing. A row that clears by time
     (data-next-change-at) is read again by the background store at that moment, which pushes
     the count (C3166): the page never asks for it. */
  function drawBadge() {
    var el = root.document.getElementById('attention-count');
    if (!el) return;
    var now = Date.now();
    var stale = Date.parse(el.getAttribute('data-stale-at') || '');
    var live = root.NMAS && root.NMAS.live ? (root.NMAS.live().state || '') : '';
    var doubt = badgeDoubt(live, stale === stale ? stale : null, now,
                           el.getAttribute('data-stale-source') || '');
    if (doubt) {
      el.classList.add('count-maybe');
      if (!el.hasAttribute('data-title')) el.setAttribute('data-title', el.getAttribute('title') || '');
      el.setAttribute('title', doubt);
    } else if (el.classList.contains('count-maybe')) {
      el.classList.remove('count-maybe');
      el.setAttribute('title', el.getAttribute('data-title') || '');
      el.removeAttribute('data-title');
    }
  }

  /* PURE: the sidebar count's parts for a pushed badge (`attention_store.PUSH_EVENT`: its
     count, worst level, and when a row next clears by time and its oldest source passes its
     promise): the class, text and title templates/v2/_count.html draws for the same badge. */
  function badgeParts(b) {
    var n = (b && b.n) || 0, level = (b && b.level) || '';
    var worst = {danger: 'critical', warning: 'a warning', unknown: 'unknown'}[level] || level;
    return {className: n ? 'count count-' + level : 'count count-zero', text: String(n),
            title: n ? n + ' item' + (n === 1 ? '' : 's') + '; the worst is ' + worst
              : 'Nothing needs attention',
            nextChangeAt: (b && b.next_change_at) || '', staleAt: (b && b.stale_at) || '',
            staleSource: (b && b.stale_source) || ''};
  }

  /* PURE: whether a pushed badge assembled at *pushedAt* is older than the one drawn, assembled
     at *drawnAt* (ISO times in one format compare as text); unknown times are never older. */
  function pushIsOlder(pushedAt, drawnAt) {
    return !!(pushedAt && drawnAt && String(pushedAt) < String(drawnAt));
  }

  /* The count pushed over the page's live connection when it moves (C3166, the operator's
     addition 3: pushed, never polled): drawn in place, for this page's network only, never
     over a newer one. The last push is kept: the page's one load of the count may answer
     after it, older, and is drawn over again (`redrawPushedOver`, *again*). Each push heard is
     a line of the live client's record (C4648): its count and time, and why it was not drawn
     when it was not, so a count that missed a push names the stage that lost it. */
  var lastPush = null;
  function drawPushedBadge(msg, again) {
    var el = root.document.getElementById('attention-count');
    if (!msg || !msg.badge) return;
    var heard = {event: 'badge', n: msg.badge.n || 0, pushed_at: msg.at || ''};
    if (again) heard.again = true;
    var dropped = !el ? 'the page has no count'
      : (el.getAttribute('data-network') || '') && msg.network &&
        msg.network !== el.getAttribute('data-network') ? 'another network\'s'
      : pushIsOlder(msg.at, el.getAttribute('data-at'))
        ? 'older than the count drawn, ' + el.getAttribute('data-at') : '';
    if (dropped) heard.dropped = dropped;
    if (root.NMAS && root.NMAS.record) root.NMAS.record(heard);
    if (dropped) return;
    lastPush = msg;
    if (msg.at) el.setAttribute('data-at', msg.at);
    var p = badgeParts(msg.badge);
    el.className = p.className;
    el.textContent = p.text;
    el.removeAttribute('aria-busy');
    el.setAttribute(el.hasAttribute('data-title') ? 'data-title' : 'title', p.title);
    if (p.nextChangeAt) el.setAttribute('data-next-change-at', p.nextChangeAt);
    else el.removeAttribute('data-next-change-at');
    if (p.staleAt) el.setAttribute('data-stale-at', p.staleAt);
    else el.removeAttribute('data-stale-at');
    if (p.staleSource) el.setAttribute('data-stale-source', p.staleSource);
    else el.removeAttribute('data-stale-source');
    if (el.hasAttribute('data-title')) el.className += ' count-maybe';
    drawBadge();
  }

  /* PURE: whether the last push heard is drawn again over the count drawn at *drawnAt* showing
     *drawnText*: when the push is newer, and when both were assembled in the same second
     (times are to the second) and show different counts (C4648: CI #2882 drew the count's
     load, 0, over the push heard just before it, 1, both stamped 13:25:34Z, and the page kept
     0). On that tie the push is the newer: the store pushes each change of the count to the
     page's room in order, so a load newer than the last push heard is followed by a push of
     its own. */
  function pushRedrawsOver(drawnAt, drawnText, push) {
    if (!push) return false;
    if (!drawnAt || pushIsOlder(drawnAt, push.at)) return true;
    return String(drawnAt) === String(push.at || '') &&
      String(drawnText || '').trim() !== badgeParts(push.badge).text;
  }

  /* After a swap settles: a push newer than the count's drawn answer (or than its "Reading"
     answer, or tied with it and showing another count) is drawn again: it arrived while the
     count's one load was in flight, and the older answer replaced it. */
  function redrawPushedOver() {
    var el = root.document.getElementById('attention-count');
    if (!el || !lastPush) return;
    if (pushRedrawsOver(el.getAttribute('data-at'), el.textContent, lastPush)) {
      drawPushedBadge(lastPush, true);
    }
  }

  function wireAnnouncements() {
    var NMAS = root.NMAS;
    if (!NMAS || !NMAS.subscribe) return;
    NMAS.subscribe('reachability', 'v2Reachability', relayReachability);
    NMAS.subscribe('integration_health', 'v2IntegrationHealth', relayIntegrationHealth);
    NMAS.subscribe('records', 'v2Records', relayRecords);
    NMAS.subscribe('coverage_reporting', 'v2CoverageReporting', relayCoverageReporting);
    NMAS.subscribe('coverage', 'v2Coverage', relayCoverage);
    NMAS.subscribe('fleet_charts', 'v2FleetCharts', relayFleetCharts);
    NMAS.subscribe('activity_days', 'v2ActivityDays', relayActivityDays);
    NMAS.subscribe('history_newest', 'v2HistoryNewest', relayHistoryNewest);
    NMAS.subscribe('history_index', 'v2HistoryIndex', relayHistoryIndex);
    NMAS.subscribe('heartbeat_plan', 'v2HeartbeatPlan', relayHeartbeatPlan);
    NMAS.subscribe('device_overview', 'v2DeviceOverview', relayDeviceOverview);
    NMAS.subscribe('alerts', 'v2Alerts', relayAlerts);
    NMAS.subscribe('drift', 'v2Drift', relayDrift);
    NMAS.subscribe('reads', 'v2Reads', relayReads);
    NMAS.subscribe('dashboards', 'v2Dashboards', relayDashboards);
    NMAS.subscribe('settings', 'v2Settings', relaySettings);
    NMAS.subscribe('job_health', 'v2JobHealth', relayJobHealth);
    NMAS.subscribe('ci_verdict', 'v2CiVerdict', relayCiVerdict);
    NMAS.subscribe('app_version', 'v2AppVersion', relayAppVersion);
    NMAS.subscribe('netbox', 'v2Netbox', relayNetbox);
    NMAS.subscribe('remote', 'v2Remote', relayRemote);
    NMAS.subscribe('baselines', 'v2Baselines', relayBaselines);
    NMAS.subscribe('deploy_job', 'v2DeployJob', relayDeployJob);
    NMAS.subscribe('goldens', 'v2Goldens', relayGoldens);
    NMAS.subscribe('adjacencies', 'v2Adjacencies', relayAdjacencies);
    NMAS.subscribe('restarts', 'v2Restarts', relayRestarts);
    NMAS.subscribe('fault_drills', 'v2FaultDrills', relayFaultDrills);
    NMAS.subscribe('drained', 'v2Drained', relayDrained);
    NMAS.subscribe('acknowledgements', 'v2Acknowledgements', relayAcknowledgements);
    NMAS.subscribe('attention', 'v2Attention', relayAttention);
    NMAS.subscribe('host_keys', 'v2HostKeys', relayHostKeys);
    NMAS.subscribe('device_state', 'v2DeviceState', relayDeviceState);
    NMAS.subscribe('intent', 'v2Intent', relayIntent);
    NMAS.subscribe('inventory', 'v2Inventory', relayInventory);
    NMAS.subscribe('pending', 'v2Pending', relayPending);
    NMAS.subscribe('rolled_back', 'v2RolledBack', relayRolledBack);
    NMAS.subscribe('capture_preview', 'v2CapturePreview', relayCapturePreview);
    NMAS.subscribe('device_holds', 'v2DeviceHolds', relayDeviceHolds);
    NMAS.subscribe('rotation', 'v2Rotation', relayRotation);
    NMAS.subscribe('privileged', 'v2Privileged', relayPrivileged);
    NMAS.subscribe('saved_plans', 'v2SavedPlans', relaySavedPlans);
    NMAS.subscribe('reload', 'v2Reload', relayReload);
    NMAS.subscribe('restore_intent', 'v2RestoreIntent', relayRestoreIntent);
    NMAS.subscribe('diagnosis', 'v2Diagnosis', relayDiagnosis);
    NMAS.subscribe('persist_read', 'v2PersistRead', relayPersistRead);
    NMAS.subscribe('fleet_change', 'v2FleetChange', relayFleetChange);
    NMAS.subscribe('device_progress', 'v2DeviceProgress', relayDeviceProgress);
    NMAS.subscribe('templates', 'v2Templates', relayTemplates);
    NMAS.subscribe('save', 'v2Save', relaySave);
    NMAS.subscribe('credentials', 'v2Credentials', relayCredentials);
    NMAS.subscribe('read_account', 'v2ReadAccount', relayReadAccount);
    NMAS.subscribe('read_account_probe', 'v2ReadAccountProbe', relayReadAccountProbe);
    NMAS.subscribe('topology', 'v2Topology', relayTopology);
    NMAS.subscribe('logs', 'v2Logs', relayLogs);
    NMAS.subscribe('dhcp', 'v2Dhcp', relayDhcp);
    NMAS.subscribe('sdn', 'v2Sdn', relaySdn);
    NMAS.subscribe('controller_deploy', 'v2ControllerDeploy', relayControllerDeploy);
    NMAS.subscribe('controller_preview', 'v2ControllerPreview', relayControllerPreview);
    NMAS.subscribe('openflow_configure', 'v2OpenflowConfigure', relayOpenflowConfigure);
    NMAS.subscribe('nsot_export', 'v2NsotExport', relayNsotExport);
    NMAS.subscribe('code_repo', 'v2CodeRepo', relayCodeRepo);
    NMAS.subscribe('saved_views', 'v2SavedViews', relaySavedViews);
    NMAS.subscribe('ztp_discovery', 'v2Discovery', relayDiscovery);
    NMAS.subscribe('path_trace', 'v2PathTrace', relayPathTrace);
    NMAS.subscribe('ai_calls', 'v2AiCalls', relayAiCalls);
    NMAS.subscribe('ai_step', 'v2AiStep', relayAiStep);
    NMAS.subscribe('profile_test', 'v2ProfileTest', relayProfileTest);
    NMAS.subscribe('assistant', 'v2Assistant', relayAssistant);
    NMAS.subscribe('ai_feedback', 'v2AiFeedback', relayAiFeedback);
    NMAS.subscribe('notifications', 'v2Notifications', relayNotifications);
    NMAS.subscribe('history', 'v2History', relayHistory);
    NMAS.subscribe('lists', 'v2Lists', relayLists);
    NMAS.subscribe('active_list', 'v2ActiveList', relayActiveList);
    NMAS.subscribe('posture', 'v2Posture', relayPosture);
    NMAS.subscribe('people', 'v2People', relayPeople);
    NMAS.subscribe('time_zone', 'v2TimeZone', relayTimeZone);
    NMAS.subscribe('breakglass', 'v2Breakglass', relayBreakglass);
    NMAS.subscribe('in_progress', 'v2InProgress', relayInProgress);
    NMAS.subscribe('console_ztp', 'v2ConsoleZtp', relayConsoleZtp);
    NMAS.subscribe('console_servers', 'v2ConsoleServers', relayConsoleServers);
  }

  /* One click on the device page's Deploy (C1434, the operator's bar of 2026-10-26: a Why
     typed and Deploy pressed at once must send that Why). A reason field re-planned on its
     change, and the press itself caused that change (the field's blur on the button's
     mousedown): the redrawn card replaced the button before its click, or the click posted
     the authorisations planned before the Why. Now a reason field marked
     `data-sent-by-deploy` plans nothing as it changes; Deploy (`button[data-needs]`) is
     offered once every reason field it names holds text, and pressed it carries the card's
     form, so the server plans again with the reasons as typed and sends only the program the
     card drew (routes/device_v2.py `deploy_confirm`). The card is never redrawn while a
     person types, so their focus and caret stay where they are. */
  function reasonPlansAtDeploy(e) {
    var d = (e && e.detail) || {}, ev = d.triggeringEvent, t = ev && ev.target;
    if (ev && ev.type === 'change' && t && t.hasAttribute && t.hasAttribute('data-sent-by-deploy')) {
      e.preventDefault();
    }
  }
  /* PURE over the DOM: whether every field *button*'s `data-needs` names, inside *card*, holds
     text. A field the card does not draw is missing, never given. */
  function reasonsTyped(button, card) {
    var names = (button.getAttribute('data-needs') || '').split(/\s+/);
    for (var i = 0; i < names.length; i++) {
      if (!names[i]) continue;
      var f = card.querySelector('[name="' + names[i].replace(/"/g, '') + '"]');
      if (!f || !(f.value || '').trim()) return false;
    }
    return true;
  }
  /* A Deploy drawn waiting (`data-waits`) is already the confirm pattern, disabled: offered,
     it is marked the confirm (`op-confirm`) as the server marks an offered one. */
  function offerDeploy(b) {
    b.classList.add('op-confirm');
  }
  /* PURE over the DOM: whether *card* draws a check that blocks its Deploy: one failing, or
     one that could not be read again (C1847: a failing check and an enabled Deploy never
     appear together). */
  function checksBlock(card) {
    return !!card.querySelector('#deploy-checks [data-gate="fail"], #deploy-checks [data-gate="unread"]');
  }
  /* The fork's step 4 (C4452): a card's checks are folded under Details, open on arrival while
     one fails. A re-plan that turns a check failing or unread opens it too, so a reason Deploy
     waits on is never folded away; a person's own close is kept while every check passes. */
  function openBlockingDetails(scope) {
    var cards = scope.querySelectorAll ? scope.querySelectorAll('.op-card') : [];
    for (var i = 0; i < cards.length; i++) {
      var d = cards[i].querySelector('details[data-op-details]');
      if (d && !d.open && checksBlock(cards[i])) d.open = true;
    }
    if (scope.matches && scope.matches('.op-card') && checksBlock(scope)) {
      var own = scope.querySelector('details[data-op-details]');
      if (own) own.open = true;
    }
  }
  function drawDeploys(scope) {
    if (!scope || !scope.querySelectorAll) return;
    openBlockingDetails(scope);
    var list = scope.querySelectorAll('button[data-needs]');
    for (var i = 0; i < list.length; i++) {
      var b = list[i], card = b.closest('.op-card');
      if (!card || b.classList.contains('htmx-request')) continue;
      var typed = reasonsTyped(b, card), waits = b.hasAttribute('data-waits');
      var offered = typed && !checksBlock(card);
      if (offered && waits) offerDeploy(b);
      if (!offered && waits) b.classList.remove('op-confirm');
      if (waits || !b.hasAttribute('data-refused')) b.disabled = !offered;
      var ready = card.querySelector('#deploy-ready'), wait = card.querySelector('#deploy-waits');
      if (waits && ready && wait) {
        ready.hidden = !offered;
        wait.hidden = offered;
        b.setAttribute('aria-describedby', offered ? 'deploy-ready' : 'deploy-waits');
      }
    }
  }

  /* The checks follow the reasons as they are typed (C1847, the operator's Mode B re-walk of
     2026-10-27: "lines needing a reason: fail" and "Authorised lines 0" were drawn beside an
     enabled Deploy). A reason typed plans the card again REPLAN_MS after the last key, and
     only what the reasons decide is drawn again: the checks, the operands and the
     authorisation note. The fields keep their focus and caret and Deploy stays the same
     element, so a press is never lost (C1434). Until that plan answers, the reason's check
     and "authorised lines" read "checking", never the fail or pass drawn before the key: a
     press then plans again with the reasons as typed and sends only the program drawn (the
     guard, routes/device_v2.py `deploy_confirm`). A plan whose program moved since the card
     drew it, or that is not this card's shape, draws the whole card again, as a ticked box
     does. A plan that does not answer says so on the check, and Deploy waits. */
  var REPLAN_MS = 300;
  var REPLAN_REGIONS = ['deploy-checks', 'deploy-operands', 'deploy-auth-note', 'deploy-details-sum'];
  var replans = [];
  function replanOf(card) {
    for (var i = 0; i < replans.length; i++) if (replans[i].card === card) return replans[i];
    var r = {card: card, timer: null, ctl: null, seq: 0};
    replans.push(r);
    return r;
  }
  function stopReplan(card) {
    for (var i = 0; i < replans.length; i++) {
      var r = replans[i];
      if (card && r.card !== card) continue;
      if (r.timer) root.clearTimeout(r.timer);
      if (r.ctl) r.ctl.abort();
      r.timer = null; r.ctl = null; r.seq++;
    }
    replans = replans.filter(function (r) { return r.card.isConnected && r.card !== card; });
  }
  function drawGate(li, state, kind, words, why) {
    li.setAttribute('data-gate', state);
    var badge = li.querySelector('.badge');
    if (badge) { badge.className = 'badge badge-' + kind; badge.textContent = words; }
    if (why !== undefined) li.title = why;
  }
  function markChecking(card) {
    var li = card.querySelector('#deploy-checks [data-reason-gate]');
    if (li) drawGate(li, 'checking', 'info', 'checking', 'Checked again with your reasons as typed');
    var dd = card.querySelector('#deploy-operands [data-operand="authorised lines"]');
    if (dd) dd.textContent = 'checking';
    var note = card.querySelector('#deploy-auth-note');
    if (note) note.hidden = true;
  }
  function programOf(card) {
    var b = card && card.querySelector('button[data-op="deploy"][hx-vals]');
    try {
      var shown = JSON.parse(JSON.parse(b.getAttribute('hx-vals')).shown || '{}');
      return shown.program_hash || '';
    } catch (x) { return ''; }
  }
  function replanReasons(card) {
    var form = card.querySelector('.op-form'), r = replanOf(card);
    if (!form || !root.fetch) return;
    var seq = ++r.seq, ctl = root.AbortController ? new root.AbortController() : null;
    r.ctl = ctl;
    // The form's own values joined to its URL's query as htmx joins them for a GET.
    var url = form.getAttribute('hx-get'), q = new root.URLSearchParams(new root.FormData(form)).toString();
    root.fetch(url + (url.indexOf('?') >= 0 ? '&' : '?') + q, {
      headers: {'HX-Request': 'true', 'HX-Target': 'device-op', 'Accept': 'text/html'},
      signal: ctl ? ctl.signal : undefined
    }).then(function (resp) {
      return resp.text().then(function (body) { return [resp, body]; });
    }).then(function (got) {
      if (seq !== r.seq || !card.isConnected) return;
      r.ctl = null;
      var resp = got[0], body = got[1];
      if (!resp.ok || !isFragment(body, resp.headers.get('Content-Type'))) {
        throw new Error(failWords(resp.status, resp.statusText, body, resp.headers.get('Content-Type')) ||
                        ('the server answered ' + resp.status));
      }
      var next = new root.DOMParser().parseFromString(body, 'text/html').getElementById('device-op');
      var whole = !next || REPLAN_REGIONS.some(function (id) {
        return !card.querySelector('#' + id) || !next.querySelector('#' + id);
      });
      var was = programOf(card), now = programOf(next);
      if (whole || (was && now && was !== now)) {
        // Not this card's shape, or its program moved: the whole card, as a ticked box plans.
        if (root.htmx) root.htmx.trigger(form, 'change');
        return;
      }
      REPLAN_REGIONS.forEach(function (id) {
        card.querySelector('#' + id).replaceWith(card.ownerDocument.importNode(next.querySelector('#' + id), true));
      });
      drawDeploys(card);
    }).catch(function (e) {
      if (seq !== r.seq || !card.isConnected || (e && e.name === 'AbortError')) return;
      r.ctl = null;
      var li = card.querySelector('#deploy-checks [data-reason-gate]');
      if (li) {
        drawGate(li, 'unread', 'warn', "couldn't check");
        var span = li.querySelector('span:not(.badge)');
        if (span) span.textContent = "Couldn't load: the checks with your reasons (" +
          ((e && e.message) || 'no answer') + '). Type again to check again.';
      }
      drawDeploys(card);
    });
  }
  function reasonTyped(e) {
    var t = e && e.target;
    if (!t || !t.hasAttribute || !t.hasAttribute('data-sent-by-deploy')) return;
    var card = t.closest && t.closest('.op-card');
    if (!card || !card.querySelector('#deploy-checks')) return;
    var r = replanOf(card);
    if (r.timer) root.clearTimeout(r.timer);
    if (r.ctl) { r.ctl.abort(); r.ctl = null; }
    r.seq++;
    markChecking(card);
    r.timer = root.setTimeout(function () { r.timer = null; replanReasons(card); }, REPLAN_MS);
  }
  /* Deploy pressed, or the card replaced: a plan of the reasons still to come is dropped, so
     it never draws over the press's own answer. */
  function replanStops(e) {
    var elt = e && e.detail && e.detail.elt, card = elt && elt.closest && elt.closest('.op-card');
    if (card) stopReplan(card);
  }
  function drawDeployOf(e) {
    var card = e && e.target && e.target.closest && e.target.closest('.op-card');
    if (card) drawDeploys(card);
  }

  /* A form's submit button is busy on itself (C1023, the operator's B1 on walk W2). htmx
     reads `hx-disabled-elt`, and puts its `htmx-request` class, on the element that ISSUES the
     request: for a <form hx-post> that is the form, so the button's own
     `hx-disabled-elt="this"` was never read and its `op-busy` words never showed. NetBox's
     Import looked dead, and a second run was started. The button that submitted the form is
     held as htmx holds a button that posts itself: disabled, `htmx-request` and aria-busy,
     from the send until the answer has been drawn (htmx fires afterRequest after the swap,
     and on an error, an abort or a timeout). No timer. Only a button declaring
     `hx-disabled-elt="this"` is held; tests/test_v2_busy_on_itself.py requires it of every
     button that posts. */
  function declaresBusy(el) {
    return !!(el && el.tagName === 'BUTTON' && el.getAttribute('hx-disabled-elt') === 'this');
  }
  function submitterOf(form, evt) {
    if (!form || form.tagName !== 'FORM') return null;
    var s = evt && evt.submitter;
    if (s) return declaresBusy(s) ? s : null;
    // No submitter (a script submitted the form): its one declaring submit button, or none
    // when two could have sent it, rather than a guess.
    var found = null, els = form.elements || [];
    for (var i = 0; i < els.length; i++) {
      if (!declaresBusy(els[i]) || (els[i].type && els[i].type !== 'submit')) continue;
      if (found) return null;
      found = els[i];
    }
    return found;
  }
  var heldSubmitters = [];
  function holdSubmitter(e) {
    var d = (e && e.detail) || {};
    var b = submitterOf(d.elt, (d.requestConfig || {}).triggeringEvent);
    if (!b) return;
    for (var i = 0; i < heldSubmitters.length; i++) if (heldSubmitters[i].el === b) return;
    // A form's own hx-disabled-elt ("find button") has disabled it already, before this
    // listener runs (C3703): it is still the submitter, so it still shows its busy words, and
    // htmx, which disabled it, enables it again.
    var own = !b.disabled;
    b.disabled = true;
    b.classList.add('htmx-request');
    b.setAttribute('aria-busy', 'true');
    heldSubmitters.push({xhr: d.xhr, el: b, own: own});
  }
  function releaseSubmitter(e) {
    var xhr = e && e.detail && e.detail.xhr, keep = [];
    // An answer that sends the browser to another page (the network picker's choice): the
    // answer is that page, so the button stays busy until it replaces this one.
    if (xhr && xhr.getResponseHeader && (xhr.getResponseHeader('HX-Redirect')
                                         || xhr.getResponseHeader('HX-Refresh') === 'true')) return;
    for (var i = 0; i < heldSubmitters.length; i++) {
      var h = heldSubmitters[i];
      // Its own answer, or one whose answer came while its form was off the page (htmx then
      // fires afterRequest where this listener may not hear it).
      if (h.xhr === xhr || !h.xhr || h.xhr.readyState === 4) {
        if (h.own) h.el.disabled = false;
        h.el.classList.remove('htmx-request');
        h.el.removeAttribute('aria-busy');
      } else {
        keep.push(h);
      }
    }
    heldSubmitters = keep;
  }

  /* The tab that asked is drawn chosen at once, before the fragment arrives. */
  function markTab(e) {
    var tab = e.target;
    if (!tab || !tab.classList || !tab.classList.contains('tab')) return;
    var all = tab.parentNode.querySelectorAll('.tab');
    for (var i = 0; i < all.length; i++) {
      all[i].classList.remove('on');
      if (all[i].getAttribute('role') === 'tab' && !all[i].classList.contains('off')) {
        all[i].setAttribute('aria-selected', 'false');
      }
    }
    tab.classList.add('on');
    tab.setAttribute('aria-selected', 'true');
  }

  /* No clipboard (an http page, an old browser): select the command beside
     the button, so a person copies it by hand, never nothing. */
  function selectText(button) {
    var code = button && button.parentNode ? button.parentNode.querySelector('code') : null;
    if (!code || !root.getSelection || !root.document.createRange) return;
    var range = root.document.createRange();
    range.selectNodeContents(code);
    var sel = root.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  }

  function registerAlpine() {
    var A = root.Alpine;
    A.data('frame', function () {
      return {
        drawer: false,
        // The side help panel (NSOT_GUI_BRIEF 10a): an info link loads its
        // manual section into it (htmx) and opens it here.
        help: false,
        // The toolbar assistant's panel (board P7, card P7 stage 1), in the help panel's place:
        // one of the two side panels at a time.
        asst: false,
        // At phone width the go-to box is its button (board B, C537): open or not.
        jumpOpen: false,
        get drawerClass() { return this.drawer ? 'open' : ''; },
        // The operator's GUI pick (2026-11-25): a side panel (the assistant's, the help's) is
        // one the page reflows around, never one over it; the body says one is open, and the
        // frame gives up the panel's width (nmas-v2.css, `.side-open`).
        // The assistant's panel is resizable (nmas_assistant.js): open, the frame gives up its
        // own width (`asst-open`), not the help panel's.
        get sideClass() { return this.asst ? 'side-open asst-open' : (this.help ? 'side-open' : ''); },
        get jumpClass() { return this.jumpOpen ? 'open' : ''; },
        get jumpExpanded() { return this.jumpOpen ? 'true' : 'false'; },
        open: function () { this.drawer = true; },
        // The assistant's panel opens again on the next page when it was left open there
        // (keepAssistantOpen), and only where the page carries its shell (the Assistant on).
        // Opened so, it takes no focus: the page keeps it.
        init: function () {
          if (!assistantWasOpen() || !root.document.getElementById('asst-panel')) return;
          this.asst = true;
          asstQuiet = true;
          // Asked once htmx has read the page (its own DOMContentLoaded handler, registered
          // first, runs before this one), so the shell's trigger is listened for.
          // htmx is asked to read the body first (`process`, which it does once per element):
          // a browser may run this before htmx's own page read, and the trigger would then fall
          // on no listener, leaving the panel open and empty on the next page (measured in
          // Firefox 156: the shell drawn, its body never asked, until Assistant was pressed).
          var load = function () {
            var body = root.document.getElementById('asst-body');
            if (body && root.htmx) {
              root.htmx.process(body);
              root.htmx.trigger(body, 'nmas-asst-open');
            }
          };
          if (root.document.readyState === 'loading') {
            root.document.addEventListener('DOMContentLoaded', load);
          } else {
            this.$nextTick(load);
          }
        },
        close: function () { this.drawer = false; this.help = false; this.asst = false; },
        openHelp: function () {
          if (this.asst) keepAssistantOpen(false);
          this.asst = false;
          this.help = true;
        },
        closeHelp: function () { this.help = false; this.jumpOpen = false; },
        // Esc closes whichever side panel is open (one handler: the CSP build of Alpine runs a
        // method by name, never two calls in one expression).
        closeSides: function () {
          this.closeHelp();
          if (this.asst) keepAssistantOpen(false);
          this.asst = false;
        },
        // The panel's head and body are asked the first time it opens on a page (`once` on
        // #asst-body); its box takes the focus once drawn (assistantDrawn, below). Opening it
        // reads the person's thread and asks nothing.
        openAssistant: function () {
          this.help = false;
          this.asst = true;
          keepAssistantOpen(true);
          this.$nextTick(function () {
            var body = root.document.getElementById('asst-body');
            if (body && root.htmx) root.htmx.trigger(body, 'nmas-asst-open');
            focusAssistant();
          });
        },
        closeAssistant: function () { this.asst = false; keepAssistantOpen(false); },
        toggleJump: function () {
          var self = this;
          this.jumpOpen = !this.jumpOpen;
          if (this.jumpOpen) {
            this.$nextTick(function () { if (self.$refs.jumpbox) self.$refs.jumpbox.focus(); });
          }
        },
        jump: function () {
          var form = this.$el.closest ? this.$el.closest('form') : this.$el;
          var box = form.querySelector('input[name="name"]');
          // C4462: the search's marked answer, when its answers are for the text typed now.
          var chosen = searchChosen(form, box && box.value);
          if (chosen) { root.location.assign(chosen); return; }
          var target = jumpTarget(form.getAttribute('data-base'), box && box.value,
                                  addressQuery(form));
          if (target) root.location.assign(target);
        }
      };
    });
    A.data('copy', function () {
      return {
        copied: false,
        // A button that names what it copies keeps its words (data-label), Logs' "Copy the link".
        get label() { return this.copied ? 'Copied' : (this.$el.getAttribute('data-label') || 'Copy'); },
        copy: function () {
          var self = this, text = this.$el.getAttribute('data-copy') || '';
          var done = function () { self.copied = true; root.setTimeout(function () { self.copied = false; }, 1500); };
          if (root.navigator && root.navigator.clipboard && root.navigator.clipboard.writeText) {
            root.navigator.clipboard.writeText(text).then(done, function () { selectText(self.$el); });
          } else {
            selectText(self.$el);
          }
        }
      };
    });
    // Topology › Path…'s Flow tables form (docs/boards/sdn-trace.html, artboard A): Port is
    // off while the protocol is an ICMP echo, which has no port, so a disabled field sends
    // nothing. The server draws the same state first (no script: the field as drawn).
    A.data('ofproto', function () {
      return {
        proto: 'icmp',
        init: function () { this.proto = this.$el.getAttribute('data-proto') || 'icmp'; },
        get noPort() { return this.proto === 'icmp'; },
        get portHint() { return this.proto === 'icmp' ? 'no port' : '1 to 65535'; }
      };
    });
    // The theme menu (the operator, 2026-09-30): System, Light or Dark, kept
    // per browser by nmas_theme.js. Getters and argument-free methods only,
    // as Alpine's CSP build evaluates.
    A.data('theme', function () {
      var T = root.NMAS_THEME;
      function words(c) { return c === 'dark' ? 'Dark' : (c === 'light' ? 'Light' : 'System'); }
      return {
        isOpen: false,
        choice: T ? T.get() : 'system',
        get expanded() { return this.isOpen ? 'true' : 'false'; },
        get label() { return 'Theme: ' + words(this.choice); },
        get systemClass() { return this.choice === 'system' ? 'menu-item on' : 'menu-item'; },
        get lightClass() { return this.choice === 'light' ? 'menu-item on' : 'menu-item'; },
        get darkClass() { return this.choice === 'dark' ? 'menu-item on' : 'menu-item'; },
        get systemChecked() { return this.choice === 'system' ? 'true' : 'false'; },
        get lightChecked() { return this.choice === 'light' ? 'true' : 'false'; },
        get darkChecked() { return this.choice === 'dark' ? 'true' : 'false'; },
        toggle: function () { this.isOpen = !this.isOpen; },
        close: function () { this.isOpen = false; },
        pick: function (c) { this.choice = T ? T.set(c) : c; this.isOpen = false; },
        chooseSystem: function () { this.pick('system'); },
        chooseLight: function () { this.pick('light'); },
        chooseDark: function () { this.pick('dark'); }
      };
    });
    A.data('menu', function () {
      return {
        isOpen: false,
        get expanded() { return this.isOpen ? 'true' : 'false'; },
        toggle: function () { this.isOpen = !this.isOpen; },
        close: function () { this.isOpen = false; }
      };
    });
    // Acknowledge an EVENT row on Needs attention (the operator, 2026-10-02): a reason,
    // recorded with who and when. Busy on itself until the answer, bounded (ACK_BOUND_MS);
    // the answer is drawn in place at once ("Acknowledged.", a refusal's reason, or no answer
    // in time), and the response invalidates `acknowledgements`, so the list redraws and the
    // row leaves it. Cancel is offered only on an open, unsent form: once sent it would
    // suggest an undo that does not happen (the operator, 2026-10-19). C3545: the reason is
    // asked in a modal anchored to Acknowledge… (templates/v2/_attention.html `ack_form`): the
    // modal opening opens the form, its closing (Cancel, Escape) cancels it, and an answer
    // that records closes it, so the redraw that removes the row is not held by the modal; a
    // refusal, or no answer in time, is said inside it, open.
    A.data('acknowledge', function () {
      return {
        isOpen: false, busy: false, done: false, said: '', note: '',
        get offered() { return !this.done; },
        get label() { return ackLabel(this.busy); },
        get cancellable() { return this.isOpen && !this.busy; },
        // The hold's marker (C459): an open form, typing or in flight, holds the list's
        // redraw (in flight for at most ACK_BOUND_MS, so a redraw cannot take the answer's
        // place); an answered or closed one never does.
        get editing() { return this.isOpen ? 'true' : 'false'; },
        init: function () {
          var self = this, dlg = this.$root.querySelector('dialog.modal');
          if (!dlg) return;
          dlg.addEventListener('nmas:modal-open', function () { self.open(); });
          dlg.addEventListener('close', function () { self.cancel(); });
        },
        open: function () {
          var box = this.$root.querySelector('input[name="why"]');
          this.isOpen = true; this.said = ''; this.note = '';
          focusWhenShown(box, FOCUS_TRIES);
        },
        cancel: function () { if (this.busy) return; this.isOpen = false; this.said = ''; },
        send: function () {
          var self = this, el = this.$root, box = el.querySelector('input[name="why"]');
          // A disposition, where the row asks one (C2295: lines withheld as instructions).
          var pick = el.querySelector('select[name="disposition"]');
          // A planned quiet period's hours, where a band row offers one (C2316).
          var hours = el.querySelector('select[name="hours"]');
          var ctl = root.AbortController ? new root.AbortController() : null;
          var timer = root.setTimeout(function () {
            if (ctl) ctl.abort();
            drawn(ackNoAnswer(ACK_BOUND_MS));
          }, ACK_BOUND_MS);
          var answered = false;
          function drawn(next) {
            if (answered) return;
            answered = true;
            root.clearTimeout(timer);
            self.busy = next.busy; self.isOpen = next.isOpen; self.done = !!next.done;
            self.said = next.said; self.note = next.note;
            var dlg = el.querySelector('dialog.modal');
            if (!next.isOpen && !next.said && dlg && dlg.open) dlg.close();
          }
          self.busy = true;
          self.said = '';
          self.note = '';
          root.fetch(el.getAttribute('data-url'), {
            method: 'POST', headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
            body: JSON.stringify({row: el.getAttribute('data-row'), event: el.getAttribute('data-event'),
                                  why: box ? box.value : '', disposition: pick ? pick.value : '',
                                  hours: hours ? hours.value : ''}),
            signal: ctl ? ctl.signal : undefined
          }).then(function (r) {
            return r.json().then(function (b) { return [r.status, b]; }, function () { return [r.status, null]; });
          }).then(function (got) {
            drawn(ackAnswer(got[0], got[1]));
          }, function (e) {
            drawn((e && e.name === 'AbortError') ? ackNoAnswer(ACK_BOUND_MS)
              : ackSendFailed(e && e.message));
          });
        }
      };
    });
  }

  /* C388: a swap that yields nothing, or a request that fails, is never silent. htmx 2 swaps
     nothing on a 4xx or 5xx, and swaps an EMPTY slot when the selection (hx-select, passed
     down from an ancestor unless one disinherits it) matches nothing in the answer: C385, the
     emergency access backup's buttons, did nothing on the host. A drawn refusal (an HTML fragment,
     whatever its status) is the server's answer and is drawn; anything else says
     "Couldn't load <what>." in the region that was meant to update, keeping what it showed,
     the technical reason on hover and Try again beside it (C409: it was inserted beside the
     control, pushing its row apart). */
  function isFragment(body, contentType) {
    return /text\/html/i.test(contentType || '') && !!(body || '').replace(/\s+/g, '') &&
      !/^\s*<(!doctype|html)\b/i.test(body);
  }

  function failWords(status, statusText, body, contentType) {
    var why = '';
    if (/json/i.test(contentType || '')) {
      try { var got = JSON.parse(body); why = (got && typeof got.error === 'string') ? got.error : ''; }
      catch (x) { why = ''; }
    } else if (/text\/html/i.test(contentType || '')) {
      var title = /<title>([^<]*)<\/title>/i.exec(body || '');
      why = title ? title[1].replace(/\s+/g, ' ').trim() : '';
    } else if (body && body.length <= 200) {
      why = body.trim();
    }
    var code = 'HTTP ' + status + (statusText ? ' ' + statusText : '');
    return why ? why + ' (' + code + ')' : 'the server answered ' + code;
  }

  /* C2204: whether an answer swapped onto a live region would take the region away for good:
     the region listens for announcements (its hx-trigger names `from:body`), the swap replaces
     it whole (outerHTML), and the answer holds no element of its id, so the region and its
     listener are gone and the page never redraws it again (C2203's shape, met on SDN ›
     Responses, where the server puts its refusals beside the control). *ids* the ids the
     answer holds. */
  function losesLiveRegion(regionId, trigger, style, ids) {
    return !!regionId && /\bfrom:body\b/.test(trigger || '') &&
      /^outerHTML$/i.test(style || '') && (ids || []).indexOf(regionId) < 0;
  }

  /* The swap's style for a request: the answer's HX-Reswap (htmx gives it as the override),
     else the asking element's own or inherited hx-swap, else htmx's default. */
  function swapStyleOf(d, elt) {
    var spec = d.swapOverride;
    if (!spec && elt && elt.closest) {
      var holder = elt.closest('[hx-swap],[data-hx-swap]');
      spec = holder ? (holder.getAttribute('hx-swap') || holder.getAttribute('data-hx-swap')) : '';
    }
    return String(spec || (root.htmx && root.htmx.config && root.htmx.config.defaultSwapStyle) ||
                  'innerHTML').split(/\s+/)[0];
  }

  /* A person's refusal (an error status, its fragment drawn: `neverSilent`) that would take a
     live region away (`losesLiveRegion`) is drawn after the control that asked instead, as SDN
     › Responses' refusals are (C2203), so the region keeps its listener and what it showed. An
     answer that succeeded is the route's to shape (a Close may end a card on purpose); a live
     redraw, and an answer an hx-select picks from, are left to their own handlers. */
  function keepLiveRegion(e) {
    var d = e.detail || {}, t = d.target, body = d.serverResponse;
    if (!d.isError || !d.shouldSwap || !t || !t.id || isLiveUpdate(d) ||
        typeof body !== 'string' || !root.DOMParser) return;
    var elt = d.requestConfig ? d.requestConfig.elt : d.elt;
    if (!elt || !elt.parentNode || selectFor(elt) || xhrSelects(d)) return;
    if (!losesLiveRegion(t.id, t.getAttribute('hx-trigger') || t.getAttribute('data-hx-trigger'),
                         swapStyleOf(d, elt), answerIds(body))) return;
    d.target = elt;
    d.swapOverride = 'afterend';
  }

  function xhrSelects(d) {
    return !!((d.xhr && d.xhr.getResponseHeader && d.xhr.getResponseHeader('HX-Reselect')) ||
              d.select || d.selectOverride);
  }

  function answerIds(body) {
    var doc = new root.DOMParser().parseFromString(body, 'text/html'), out = [];
    var found = doc.querySelectorAll('[id]');
    for (var i = 0; i < found.length; i++) out.push(found[i].id);
    return out;
  }

  /* hx-select as htmx 2 resolves it for the element that asked: its own only, since the v2
     pages turn inheritance off (C409; "unset" is none). */
  function selectFor(el) {
    var v = el && el.getAttribute ? (el.getAttribute('hx-select') || el.getAttribute('data-hx-select')) : '';
    return v && v !== 'unset' ? v : null;
  }

  var COULDNT = 'data-couldnt';
  var INLINE = /^(A|BUTTON|INPUT|SELECT|TEXTAREA|SPAN|LABEL|IMG)$/;

  /* The region that was meant to update: the target, when it is on the page and can hold a
     notice; else the control's own card or section (its target is gone: C409's case). */
  function regionFor(target, control) {
    var r = (target && target.ownerDocument && target.ownerDocument.contains(target)) ? target : null;
    var BLOCK = '[role=menu], .op-card, .card, section, .tab-body, main';
    if (!r && control && control.closest) r = control.closest(BLOCK);
    // A control that is its own target (a menu row asking for itself): the notice goes in its
    // menu or card, below its row, never beside it.
    if (r && INLINE.test(r.tagName || '')) r = (r.parentElement && r.parentElement.closest(BLOCK)) || r.parentElement;
    return r;
  }

  /* What the control would have loaded, in a person's words: its own `data-what` ("the 6-hour
     view"), else what its region is. PURE. */
  /* C1119: a refusal a retry will not change (a 4xx the server answered with words, never 408,
     425 or 429, which a retry may pass) is drawn with those words in the card and no Try again;
     its status code stays on hover. '' for any other answer: a technical failure keeps its
     reason on hover and its Try again (C409). *said* is failWords'. */
  function refusalWords(status, said) {
    if (!(status >= 400 && status < 500) || [408, 425, 429].indexOf(status) >= 0) return '';
    if (!said || said.indexOf('the server answered ') === 0) return '';
    return said.replace(/ \(HTTP [^)]*\)$/, '');
  }

  function couldntWords(what, inCard) {
    return "Couldn't load " + (what || (inCard ? 'this card' : 'this view')) + '.';
  }

  /* An inline target outside every card and section (the frame's sidebar or top bar: the Needs
     attention count) holds no notice: a box there pushed the sidebar apart (the operator,
     2026-10-12). The failure is said ON the element: the count its own unreadable "?", anything
     else marked, the words and the reason on hover. It keeps its listener, so the next update
     tries again. */
  function sayCouldntInline(target, reason) {
    var words = couldntWords(target.getAttribute('data-what'), false);
    target.setAttribute(COULDNT, '');
    if (target.classList.contains('count')) {
      target.className = 'count count-unreadable';
      target.textContent = '?';
      target.title = 'Needs attention could not be read (' + reason + '): this is not the ' +
        'same as nothing needing attention. It is read again at the next update.';
    } else {
      target.classList.add('couldnt-inline');
      target.title = words + ' ' + reason;
    }
  }

  function sayCouldnt(target, control, reason, refused) {
    if (target && target.ownerDocument && target.ownerDocument.contains(target) &&
        INLINE.test(target.tagName || '') && target.closest &&
        !target.closest('[role=menu], .op-card, .card, section, .tab-body, main')) {
      sayCouldntInline(target, reason);
      return;
    }
    var region = regionFor(target, control);
    if (!region) return;
    var doc = region.ownerDocument, box = null;
    for (var c = region.firstElementChild; c; c = c.nextElementSibling) {
      if (c.hasAttribute(COULDNT)) { box = c; break; }
    }
    if (!box) {
      box = doc.createElement('div');
      box.className = 'notice notice-warn couldnt';
      box.setAttribute(COULDNT, '');
      box.setAttribute('role', 'alert');
      var p = doc.createElement('p'), again = doc.createElement('button');
      again.type = 'button';
      again.className = 'btn btn-small';
      again.textContent = 'Try again';
      box.appendChild(p);
      box.appendChild(again);
      // After the part of the region that holds the control, never above or beside it, so the
      // control's own row does not move.
      var holder = null;
      if (control && control !== region && region.contains(control)) {
        holder = control;
        while (holder.parentElement && holder.parentElement !== region) holder = holder.parentElement;
      }
      region.insertBefore(box, holder ? holder.nextSibling : region.firstChild);
    }
    var what = control && control.getAttribute ? control.getAttribute('data-what') : '';
    box.firstChild.textContent = couldntWords(what, !!(region.closest && region.closest('.op-card, .card'))) +
      (refused ? ' ' + refused : '');
    box.firstChild.title = reason;
    // A refusal a retry will not change offers no Try again (C1119).
    box.lastChild.hidden = !!refused;
    box.lastChild.onclick = function () {
      if (box.parentNode) box.parentNode.removeChild(box);
      if (control && doc.contains(control)) control.click();
      else if (root.location) root.location.reload();
    };
  }

  function clearCouldnt(target) {
    if (!target || !target.firstElementChild) return;
    for (var c = target.firstElementChild; c; c = c.nextElementSibling) {
      if (c.hasAttribute(COULDNT)) { target.removeChild(c); return; }
    }
  }

  function askedBy(d, e) {
    return (d.requestConfig && d.requestConfig.elt) || d.elt || (e && e.target) || null;
  }

  function neverSilent(e) {
    var d = e.detail || {}, xhr = d.xhr, target = d.target;
    if (!xhr || !target) return;
    var type = xhr.getResponseHeader('Content-Type') || '', body = d.serverResponse;
    if (d.isError) {
      // C2267: a LIVE redraw (an announcement's) that is answered with an error keeps what the
      // region shows and says it could not be read: swapping in the error's fragment would
      // replace the region with a notice that has no listener, so it would never update again.
      // A person's own request still swaps its error, since that answer is what they asked.
      if (!isFragment(body, type) || isLiveUpdate(d)) {
        d.shouldSwap = false;
        var said = failWords(xhr.status, xhr.statusText, body, type);
        sayCouldnt(target, askedBy(d, e), said, refusalWords(xhr.status, said));
        return;
      }
      d.shouldSwap = true;
    }
    if (!d.shouldSwap) return;
    // htmx's order: the HX-Reselect header, the request's own select, the override, the
    // element's (inherited) hx-select.
    var sel = xhr.getResponseHeader('HX-Reselect') || d.select || d.selectOverride ||
      selectFor(d.requestConfig ? d.requestConfig.elt : d.elt);
    if (sel && sel !== 'unset' && typeof body === 'string' && body.replace(/\s+/g, '') &&
        root.DOMParser) {
      var doc = new root.DOMParser().parseFromString(body, 'text/html'), found = false;
      try { found = !!doc.querySelector(sel); } catch (x) { found = false; }
      if (!found) {
        d.shouldSwap = false;
        sayCouldnt(target, askedBy(d, e), "the answer held nothing matching " + sel +
                   ' (HTTP ' + xhr.status + ')');
        return;
      }
    }
    clearCouldnt(target);
  }

  function noAnswer(words) {
    return function (e) {
      var d = e.detail || {}, path = d.pathInfo ? d.pathInfo.requestPath : '';
      sayCouldnt(d.target, askedBy(d, e), words + (path ? ' (' + path + ')' : ''));
    };
  }

  /* C389: the page as this browser received it, against what the tool sends. Every script a v2
     page loads is the tool's own, from /static/ (the strict policy, vendored libraries); any
     other was added between the tool and this browser: a proxy rewriting pages (an email
     decoder and an analytics beacon, measured on the host), or an extension. PURE: the added
     ones, from each script's [src, type] (a data block, typed JSON, is not a script). */
  function injectedScripts(scripts, origin) {
    var out = [];
    for (var i = 0; i < scripts.length; i++) {
      var src = scripts[i][0] || '', type = (scripts[i][1] || '').toLowerCase();
      if (type && !/javascript|ecmascript|module/.test(type)) continue;
      if (src && src.indexOf(origin + '/static/') === 0) continue;
      out.push(src || '(an inline script)');
    }
    return out;
  }

  function rewrittenWords(added) {
    return 'This page arrived changed: ' + added.length + ' script' + (added.length === 1 ? '' : 's') +
      ' the tool did not send (' + added.join(', ') + ') ' + (added.length === 1 ? 'was' : 'were') +
      ' added on the way, so what you see is not what the tool served and its tests check. ' +
      'Turn off page rewriting at the proxy in front of the tool (email obfuscation, analytics ' +
      'injection), or the browser extension adding ' + (added.length === 1 ? 'it' : 'them') + '.';
  }

  function checkServedPage(doc, origin) {
    var list = [], els = doc.getElementsByTagName('script');
    for (var i = 0; i < els.length; i++) list.push([els[i].src, els[i].getAttribute('type')]);
    var added = injectedScripts(list, origin);
    if (!added.length || doc.querySelector('[data-rewritten]')) return added;
    var box = doc.createElement('div'), p = doc.createElement('p');
    box.className = 'notice notice-warn';
    box.setAttribute('data-rewritten', '');
    box.setAttribute('role', 'alert');
    p.textContent = rewrittenWords(added);
    box.appendChild(p);
    var main = doc.querySelector('main') || doc.body;
    main.insertBefore(box, main.firstChild);
    return added;
  }

  /* Explain's citations as chips (_explain.html's `cited`; board AlertsExplain revised
     2026-10-29, "the answer card first"): a chip is a link to its pack piece's id, so it
     works with no script; with it, pressing the chip (a click, or Enter on it) opens every
     collapsed section holding the piece, scrolls to it, highlights it (the piece highlighted
     before loses it) and gives it the focus. PURE: the id a chip's href names, '' for any
     href that is not this page's own fragment. */
  function citeTarget(href) {
    if (!href || href.charAt(0) !== '#' || href.length < 2) return '';
    try { return decodeURIComponent(href.slice(1)); } catch (e) { return href.slice(1); }
  }

  /* Over *doc* (the page, or a stand-in in the tests): the piece with id *id* shown, as
     above. False, with nothing changed, when no such piece is on the page. */
  function jumpToCite(doc, id) {
    var el = id ? doc.getElementById(id) : null;
    if (!el) return false;
    for (var p = el; p && p !== doc; p = p.parentNode) {
      if (p.tagName === 'DETAILS' && !p.open) p.open = true;
    }
    var was = doc.querySelectorAll('.cite-hit');
    for (var i = 0; i < was.length; i++) was[i].classList.remove('cite-hit');
    el.classList.add('cite-hit');
    if (!el.getAttribute('tabindex')) el.setAttribute('tabindex', '-1');
    if (el.scrollIntoView) el.scrollIntoView({block: 'center'});
    if (el.focus) el.focus({preventScroll: true});
    return true;
  }

  function citeClicked(e) {
    // An SDN piece's own references (_evidence_pack.html's `cite`) jump the same way, and so
    // does a Needs attention row's Review the fix… (`att-jump`, board H artboard D): its row
    // opened, which loads the proposal's card, and the card focused.
    var a = e.target && e.target.closest ? e.target.closest('a.cite-chip, a.pack-cite, a.att-jump') : null;
    if (!a) return;
    if (jumpToCite(root.document, citeTarget(a.getAttribute('href')))) e.preventDefault();
  }

  /* THE MODAL (the operator's rule of 2026-11-12, docs/UI_RULES.md: an action's confirm
     "opens as a MODAL over the page, anchored to the action, with focus moved into it, and
     closed by Cancel or Escape"; templates/v2/_modal.html). A native <dialog> opened by
     showModal(): the page behind it is inert, so Tab stays inside it, and the browser's own
     Escape closes it. Placed beside its opener (`modalPlace`), and again as the window scrolls
     or resizes. Closed by Cancel or Escape, the opener has the focus back. A press inside it
     that redraws its region takes the modal away with the old region: the focus goes to the
     answer drawn in place (`.set-result`), else to the opener drawn again. A press that could
     not be answered closes it, so the region's "Couldn't …" is read. While it is open it holds
     a live redraw of its region as a card under review does (`data-holds-live`). */
  var MODAL_GUTTER = 16, MODAL_GAP = 6, MODAL_TOP = 64;   // MODAL_TOP: under the top bar (56 px)
  var modalPress = null;    // {dlg, key, region} of the press a modal is waiting on

  /* PURE: where a modal of size *box* ({w, h}) sits for an opener at *at* (its rectangle) in a
     window *view* ({w, h}): just below the opener, else just above it, else as low as it fits;
     its left edge at the opener's; always inside the window's gutters. {top, left} in px. */
  function modalPlace(at, box, view) {
    var g = MODAL_GUTTER;
    var left = Math.max(g, Math.min(at.left, view.w - g - box.w));
    var below = at.bottom + MODAL_GAP, above = at.top - MODAL_GAP - box.h;
    var top = below + box.h <= view.h - g ? below
      : (above >= g ? above : Math.max(g, view.h - g - box.h));
    return {top: Math.round(top), left: Math.round(left)};
  }

  /* PURE (C3553): how far the page scrolls so a modal of size *box* that fits neither below
     nor above its opener at *at* in *view* fits just below it, rather than covering it: that
     far when the page can still scroll it (*more*, px) and the opener stays under the top bar
     (*top*, px from the window's top); else 0, and it is placed as `modalPlace` says. */
  function modalRoom(at, box, view, more, top) {
    var g = MODAL_GUTTER;
    if (at.bottom + MODAL_GAP + box.h <= view.h - g) return 0;
    if (at.top - MODAL_GAP - box.h >= g) return 0;
    var need = Math.ceil(at.bottom + MODAL_GAP + box.h + g - view.h);
    return need <= more && at.top - need >= top ? need : 0;
  }

  /* *roomy*: the page may scroll to make the modal's room (`modalRoom`): as it opens, and
     as its contents or the window change, never while a person scrolls the page. */
  function placeModal(dlg, roomy) {
    var opener = dlg.nmasOpener;
    if (!opener || !opener.isConnected) return;
    var d = root.document.documentElement, view = {w: d.clientWidth, h: root.innerHeight};
    var r = opener.getBoundingClientRect(), b = dlg.getBoundingClientRect();
    var box = {w: b.width, h: b.height};
    if (roomy) {
      var need = modalRoom(r, box, view, d.scrollHeight - root.innerHeight - root.scrollY,
                           MODAL_TOP);
      if (need > 0) {
        root.scrollBy(0, need);
        r = opener.getBoundingClientRect();
      }
    }
    var at = modalPlace(r, box, view);
    dlg.style.top = at.top + 'px';
    dlg.style.left = at.left + 'px';
  }

  function placeOpenModals(e) {
    var open = root.document.querySelectorAll('dialog.modal[open]');
    var roomy = !(e && e.type === 'scroll');
    for (var i = 0; i < open.length; i++) placeModal(open[i], roomy);
  }

  /* *mid*: the modal a choice names (a dropdown's option, `modalChosen`); a button names its
     own. Once open, the modal is told (`nmas:modal-open`, on the dialog), so a modal with
     nothing left to choose previews as it opens (Self-healing's, C3158). */
  function openModal(opener, mid) {
    var id = mid || opener.getAttribute('data-modal-open');
    var dlg = id ? root.document.getElementById(id) : null;
    if (!dlg || !dlg.showModal || dlg.open) return false;
    dlg.nmasOpener = opener;
    dlg.setAttribute('data-holds-live', '1');
    dlg.showModal();
    placeModal(dlg, true);
    var first = dlg.querySelector('[data-modal-focus]');
    if (first && first.focus) {
      try { first.focus({preventScroll: true}); } catch (x) { first.focus(); }
    }
    if (root.CustomEvent) dlg.dispatchEvent(new root.CustomEvent('nmas:modal-open'));
    return true;
  }

  /* A choice that opens a modal (C3158; the operator's rule of 2026-11-12: Self-healing's
     mode "is a dropdown (Off / Dry run / Auto) opening the same modal"): a <select
     data-modal-select> whose chosen <option data-modal-choice="<id>"> names the modal opens it
     anchored to the dropdown, as a button's press opens its own. Closed by Cancel or Escape,
     the dropdown goes back to the choice it was drawn with: nothing changed. */
  function modalChosen(e) {
    var sel = e.target;
    if (!sel || sel.tagName !== 'SELECT' || !sel.hasAttribute('data-modal-select')) return;
    var opt = sel.options[sel.selectedIndex];
    var id = opt ? opt.getAttribute('data-modal-choice') : '';
    if (id) openModal(sel, id);
  }

  function drawnChoice(sel) {
    for (var i = 0; i < sel.options.length; i++) sel.options[i].selected = sel.options[i].defaultSelected;
  }

  /* The control that opens modal *id* in *region*: its button, or the dropdown whose option
     names it (that option chosen). */
  function openerOf(region, id) {
    var b = region.querySelector('[data-modal-open="' + id + '"]');
    if (b) return b;
    var opt = region.querySelector('option[data-modal-choice="' + id + '"]');
    var sel = opt ? opt.closest('select') : null;
    if (sel) opt.selected = true;
    return sel;
  }

  function modalClosed(e) {
    var dlg = e.target;
    if (!dlg || !dlg.classList || !dlg.classList.contains('modal')) return;
    dlg.removeAttribute('data-holds-live');
    var opener = dlg.nmasOpener;
    dlg.nmasOpener = null;
    if (opener && opener.isConnected && opener.tagName === 'SELECT') drawnChoice(opener);
    if (opener && opener.isConnected && opener.focus) {
      try { opener.focus({preventScroll: true}); } catch (x) { opener.focus(); }
    }
  }

  /* AN OPERATION OVER THE PAGE (the UX fork's step 7d, board device-op, docs/boards/
     device-op.html): a device's operation card (`id="device-op"`), asked by a person into the
     tab's place (`#tab-body`), is drawn in the page's layer (`#op-layer`, templates/v2/
     device.html) instead, the tab left as it was behind it. The card's routes, targets and
     answers without script are unchanged: only where the script draws it moves. A person's
     own swap into the tab's place that is not a card (the card's Cancel or Close, which put
     the tab back, a tab, the command bar) closes the layer, and so does Escape; a live redraw
     of the tab neither opens nor closes it. Not a modal <dialog>: the manual's side panel
     ("How does this work?" in the card) opens beside it, which showModal() would hold inert. */
  var OP_CARD = /\sid="device-op"/;

  function opLayer() {
    var layer = root.document.getElementById('op-layer');
    return layer && layer.firstElementChild ? layer : null;
  }

  function opIntoLayer(e) {
    var d = e.detail || {}, layer = opLayer();
    if (!layer || !d.target || d.target.id !== 'tab-body' || !d.shouldSwap || isLiveUpdate(d)) return;
    if (OP_CARD.test(d.serverResponse || '')) {
      // C4567: a card the page drew in the tab's place (a reopened run, C537, or the page
      // asked with its `op`) is the page's one operation card, and a new one replaces it there.
      // Drawn in the layer too, the page held two `#device-op`, and a press's
      // `hx-target="#device-op"` answered into the hidden one behind the layer (Capture's
      // Record: the result drawn behind, the preview left on top as if nothing was recorded).
      if (layer.hidden && d.target.querySelector('#device-op')) return;
      d.target = layer.firstElementChild;
      if (layer.hidden) openOpLayer(layer, askedBy(d, e));
    } else if (!layer.hidden) {
      closeOpLayer(layer, false);
    }
  }

  function openOpLayer(layer, by) {
    // The control that asked: a row of More closes with its menu, so the focus goes back to
    // More's own button.
    var wrap = by && by.closest ? by.closest('.menu-wrap') : null;
    layer.nmasOpener = (wrap && wrap.querySelector('button')) || by;
    layer.hidden = false;
    root.document.body.classList.add('op-open');
  }

  function closeOpLayer(layer, refocus) {
    layer.hidden = true;
    layer.firstElementChild.innerHTML = '';
    root.document.body.classList.remove('op-open');
    var opener = layer.nmasOpener;
    layer.nmasOpener = null;
    if (layer.nmasReload) { root.location.reload(); return; }
    if (refocus && opener && opener.isConnected && opener.focus) {
      try { opener.focus({preventScroll: true}); } catch (x) { opener.focus(); }
    }
  }

  /* A region of a device just retired answers "reload the page" (C1418: its address is the
     retired record now). The page whose own press retired it holds that reload while the
     result is on it, or on its way, so what is still to remove is read (C4592: the result was
     gone within 0.3 s of the press); the reload happens when the card is closed. */
  function holdReload(e) {
    var xhr = e.detail && e.detail.xhr, card = root.document.getElementById('device-op');
    if (!card || !xhr || !/HX-Refresh:/i.test(xhr.getAllResponseHeaders())) return;
    if (!card.hasAttribute('data-op-result') && !card.querySelector('.htmx-request')) return;
    e.preventDefault();
    var layer = opLayer();
    if (layer) layer.nmasReload = true;
  }

  /* The card drawn in the layer has the focus, on its title, so a keyboard and a reader start
     there; and again when a redraw inside it took the focused part away (a card that loads
     replaces itself), never when the person has moved it elsewhere (the manual's panel). */
  function opLayerDrawn(e) {
    var layer = opLayer();
    if (!layer || layer.hidden || !e.target || !layer.contains(e.target)) return;
    var title = layer.querySelector('#op-title'), at = root.document.activeElement;
    var lost = !at || at === root.document.body;
    if (!title || (at && layer.contains(at))) return;
    if (e.target !== layer.firstElementChild && !lost) return;
    title.setAttribute('tabindex', '-1');
    try { title.focus({preventScroll: true}); } catch (x) { title.focus(); }
  }

  /* Escape closes the layer, after anything open over or inside it has taken it: a modal
     (its own Escape), a menu drawn as <details data-close-outside>. */
  function opLayerEscape(e) {
    if (e.key !== 'Escape' || e.defaultPrevented) return;
    var layer = opLayer();
    if (!layer || layer.hidden) return;
    if (root.document.querySelector('dialog[open], details[data-close-outside][open]')) return;
    closeOpLayer(layer, true);
  }

  /* The Configuration tab's changes tray (the UX fork's step 8c, board device-config E). Each
     field of a section holds what committed intent holds (`data-before`, JSON); an edit is a
     change {path, before, after}, kept in this tab's session under the device and the intent
     commit the fields were drawn from, so it survives choosing another section (which draws
     the tab again) and is forgotten once intent moves on. The tray says how many and which,
     and carries them as the `changes` its Preview and deploy sends. Nothing here posts. */
  function trayOf() { return root.document.querySelector('[data-intent-tray]'); }
  function trayKey(t) { return 'nmas-intent-tray:' + t.dataset.host + ':' + t.dataset.sha; }
  function trayRead(t) {
    try { return JSON.parse(root.sessionStorage.getItem(trayKey(t)) || '[]') || []; }
    catch (x) { return []; }
  }
  function trayWrite(t, list) {
    try {
      if (list.length) root.sessionStorage.setItem(trayKey(t), JSON.stringify(list));
      else root.sessionStorage.removeItem(trayKey(t));
    } catch (x) { /* a full or refused store: the tray still draws this page's edits */ }
  }
  function fieldText(v) { return String(v); }
  function trayDraw() {
    var t = trayOf();
    if (!t) return;
    var list = trayRead(t), byPath = {};
    list.forEach(function (c) { byPath[JSON.stringify(c.path)] = c; });
    root.document.querySelectorAll('[data-intent-field]').forEach(function (f) {
      var c = byPath[JSON.stringify(JSON.parse(f.dataset.path))];
      var before = fieldText(JSON.parse(f.dataset.before));
      if (c && f.value !== c.after) f.value = c.after;
      var changed = !!c && c.after !== before;
      f.classList.toggle('is-changed', changed);
      if (changed) f.title = 'was “' + before + '”'; else f.removeAttribute('title');
    });
    var n = list.length;
    t.hidden = !n;
    t.querySelector('[data-tray-count]').textContent = n + (n === 1 ? ' change' : ' changes');
    t.querySelector('[data-tray-paths]').textContent =
      list.map(function (c) { return c.path.join('.'); }).join(', ');
    t.querySelector('[data-tray-changes]').value = JSON.stringify(list);
  }
  function trayEdited(e) {
    var f = e.target && e.target.closest ? e.target.closest('[data-intent-field]') : null;
    var t = f && trayOf();
    if (!t) return;
    var path = JSON.parse(f.dataset.path), before = JSON.parse(f.dataset.before);
    var key = JSON.stringify(path);
    var list = trayRead(t).filter(function (c) { return JSON.stringify(c.path) !== key; });
    if (f.value !== fieldText(before)) list.push({path: path, before: before, after: f.value});
    trayWrite(t, list);
    trayDraw();
  }
  function trayDiscarded(e) {
    var b = e.target && e.target.closest ? e.target.closest('[data-tray-discard]') : null;
    var t = b && trayOf();
    if (!t) return;
    trayWrite(t, []);
    root.document.querySelectorAll('[data-intent-field]').forEach(function (f) {
      f.value = fieldText(JSON.parse(f.dataset.before));
    });
    var plan = root.document.getElementById('intent-tray-plan');
    if (plan) plan.textContent = '';
    trayDraw();
  }

  /* The queue beside the case (the UX fork's step 9b, templates/v2/incidents.html): a row's
     title asks the list for its case, drawn in the pane beside it, only while the pane is
     drawn. Under the split's width (the pane not displayed) the title opens the case's own
     page, as its href says, and a `case` address loading there opens that page in its place;
     a press with Ctrl, Cmd or Shift opens the case's page in a new tab, as a link does. */
  function caseShown() {
    var pane = root.document.getElementById('inc-case');
    return !!pane && pane.getClientRects().length > 0;
  }
  function casePressed(e) {
    var d = (e && e.detail) || {}, el = d.elt, ev = d.triggeringEvent || {};
    if (!el || !el.hasAttribute) return;
    if (el.hasAttribute('data-case-row')) {
      if (ev.ctrlKey || ev.metaKey || ev.shiftKey) {
        e.preventDefault();
        root.open(el.href, '_blank');
      } else if (!caseShown()) {
        e.preventDefault();
        root.location.assign(el.href);
      }
    } else if (el.hasAttribute('data-case-load') && !caseShown()) {
      e.preventDefault();
      root.location.replace(el.getAttribute('data-case-load'));
    }
  }

  function modalClicked(e) {
    var t = e.target && e.target.closest ? e.target : null;
    if (!t) return;
    var opener = t.closest('[data-modal-open]');
    if (opener) {
      if (!opener.disabled && openModal(opener)) e.preventDefault();
      return;
    }
    var dlg = t.closest('dialog.modal');
    if (!dlg || !dlg.open) return;
    if (t.closest('[data-modal-close]')) { e.preventDefault(); dlg.close(); return; }
    // "How does this work?" opens beside the page, which the open modal holds inert: the
    // modal closes first (what was typed in it stays, for when it is opened again).
    if (t.closest('.how-link')) dlg.close();
  }

  function modalAsked(e) {
    var d = e.detail || {}, el = d.elt;
    var dlg = el && el.closest ? el.closest('dialog.modal') : null;
    if (!dlg || !dlg.open || !isWrite((d.requestConfig || {}).verb)) return;
    modalPress = {dlg: dlg, key: dlg.nmasOpener ? dlg.nmasOpener.getAttribute('data-modal-open') : '',
                  region: d.target && d.target.id ? d.target.id : ''};
  }

  function modalAnswered(e) {
    var p = modalPress, d = e.detail || {};
    if (!p || !d.elt || !p.dlg.contains(d.elt)) return;
    if (p.dlg.isConnected && p.dlg.open && !d.successful) {
      modalPress = null;
      p.dlg.close();
    }
  }

  function modalSettled(e) {
    var p = modalPress, by = askedBy(e.detail || {}, e);
    if (!p || !by || !p.dlg.contains(by)) return;     // another swap's settle (a live redraw)
    modalPress = null;
    if (p.dlg.isConnected) return;                   // answered inside the modal: it stays
    var region = p.region ? root.document.getElementById(p.region) : null;
    if (!region) return;
    // A refused confirm's answer draws its modal again to be opened (`data-modal-reopen`,
    // C3158): opened over the region, anchored to its opener, the focus on its refusal.
    var again = region.querySelector('dialog.modal[data-modal-reopen]');
    var by2 = again ? openerOf(region, again.id) : null;
    if (by2 && openModal(by2, again.id)) {
      var said = again.querySelector('.set-result');
      if (said) { said.setAttribute('tabindex', '-1'); said.focus(); }
      return;
    }
    var to = region.querySelector('.set-result');
    if (to) to.setAttribute('tabindex', '-1');
    else if (p.key) to = region.querySelector('[data-modal-open="' + p.key + '"]');
    if (to && to.focus) to.focus();
  }

  /* "AUTO UNTIL"'S QUICK CHOICES (C3158; docs/UI_RULES.md, "A time limit is never a typed UTC
     string"): a quick choice (a radio carrying data-quick-of="<picker id>") and the date-time
     picker beside it are one answer, the one chosen last. Choosing a quick choice empties the
     picker, and a time put in the picker clears the quick choices, each before htmx reads the
     form (heard in the capture phase), so the server reads exactly one and converts it once;
     the preview then draws the quick choice's time into the picker. */
  function quickChosen(e) {
    var t = e.target;
    if (!t || !t.getAttribute) return;
    var of = t.getAttribute('data-quick-of');
    if (of) {
      var picker = t.checked ? root.document.getElementById(of) : null;
      if (picker) picker.value = '';
      return;
    }
    if (!t.hasAttribute('data-quick-picker') || !t.value || !t.id) return;
    var quick = root.document.querySelectorAll('[data-quick-of="' + t.id + '"]');
    for (var i = 0; i < quick.length; i++) quick[i].checked = false;
  }

  /* A quick choice's preview names the time it resolved the choice to, in the viewer's zone
     (`data-quick-time`, for the picker `data-quick-for` names): that time goes into the
     picker, so the confirm sends exactly the time previewed, however long after. */
  function quickDrawn(e) {
    var at = e.target && e.target.querySelector ? e.target.querySelector('[data-quick-time]') : null;
    var picker = at ? root.document.getElementById(at.getAttribute('data-quick-for')) : null;
    if (picker) picker.value = at.getAttribute('data-quick-time');
  }

  /* A page the browser RESTORES from its back/forward cache comes back with its
     script state as it was left, and its live channel closed: a wait that
     ended hours ago still reads "waiting", with Stop waiting beside it (the
     operator, 2026-10-01). Every v2 page draws live state, so a restored one
     is loaded again rather than shown as it was. */
  function reloadIfRestored(e, loc) {
    if (e && e.persisted) { loc.reload(); return true; }
    return false;
  }
  if (root.addEventListener && root.location) {
    root.addEventListener('pageshow', function (e) { reloadIfRestored(e, root.location); });
  }

  /* A press that sends the browser to another page is busy on itself until that page replaces
     this one (C4216: Devices' Save… and Deploy…, History, Heartbeat and Coverage waited on
     their source with only the browser's own loading to show for it). A link this page
     follows, or the button that submitted a form htmx does not send, is marked `aria-busy`,
     which the stylesheet draws as a menu row's or a reading control's spinner. The mark ends
     with the page: a page restored from the back/forward cache is loaded again
     (`reloadIfRestored`), so no mark outlives its press. Never marked, because no page
     replaces this one: a press something else handled (`defaultPrevented`), a new tab or
     window (`target`, a modifier, not the main button), a `download` (a file never unloads
     the page; tests/test_v2_gets_busy_on_itself.py holds every attachment route's link
     declares it), another origin, a link to a place on this page, and htmx's own requests. */
  function navigatingControl(e, loc) {
    if (!e || e.defaultPrevented) return null;
    var t = e.target;
    if (e.type === 'submit') {
      if (!t || t.tagName !== 'FORM' || t.hasAttribute('hx-get') || t.hasAttribute('hx-post')
          || (t.target && t.target !== '_self')) return null;
      var s = e.submitter;
      if (!s || s.hasAttribute('hx-get') || s.hasAttribute('hx-post')
          || (s.getAttribute('formtarget') || '_self') !== '_self') return null;
      return s;
    }
    if (e.type !== 'click' || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) {
      return null;
    }
    var a = t && t.closest ? t.closest('a[href]') : null;
    if (!a || a.hasAttribute('download') || a.hasAttribute('hx-get') || a.hasAttribute('hx-post')
        || (a.target && a.target !== '_self') || a.getAttribute('aria-disabled') === 'true') {
      return null;
    }
    // A link that opens a modal on this page (its `href` only for a page without a script,
    // C3482's Save this view…) replaces nothing: the modal's own handler may run after this one.
    var mid = a.getAttribute('data-modal-open');
    if (mid && root.document && root.document.getElementById
        && root.document.getElementById(mid)) return null;
    var href = a.getAttribute('href') || '';
    if (href.charAt(0) === '#' || !loc || a.origin !== loc.origin) return null;
    if (a.pathname === loc.pathname && a.search === loc.search && a.hash) return null;
    return a;
  }
  function markNavigating(e) {
    var c = navigatingControl(e, root.location);
    if (c) c.setAttribute('aria-busy', 'true');
  }
  if (root.document && root.document.addEventListener) {
    // Bubbling, so a handler on the control itself has had its say (`defaultPrevented`).
    root.document.addEventListener('click', markNavigating);
    root.document.addEventListener('submit', markNavigating);
  }

  if (root.document && root.document.addEventListener) {
    root.document.addEventListener('alpine:init', registerAlpine);
    root.document.addEventListener('DOMContentLoaded', function () {
      if (root.location) checkServedPage(root.document, root.location.origin);
      if (root.location && root.location.hash === AI_PANEL_HASH) aiSpendOpen();
      wireAnnouncements();
      // The sidebar's count, pushed by the server's Needs attention store (C3166). And its
      // doubt judged again the moment the channel connects (registered after
      // nmas_invalidation.js's own handler, so the state is already connected): a count marked
      // "connecting" before the connection, by the tick or a push, read so for up to a tick
      // after it (measured 2026-11-12 in a real browser: the mark stood about 0.9 s past the
      // connect).
      if (root.__nmasSocket && root.__nmasSocket.on) {
        root.__nmasSocket.on('nmas_attention', drawPushedBadge);
        root.__nmasSocket.on('connect', function () { drawLive(); drawBadge(); });
      }
      drawAges();
      showChosenSection(root.document);
      firstVisitZone();
      drawLive();
      drawBadge();
      drawStale();
      drawDeploys(root.document);
      applyRemembered(root.document);
      applySorted(root.document);
      trayDraw();
      root.setInterval(function () { drawLive(); catchUpInFlight(); drawBadge(); releaseHeld(); drawStale(); }, 1000);
      root.setInterval(function () { drawAges(); }, 15000);
    });
    root.document.addEventListener('htmx:afterSettle', function (e) { drawAges(e.target); drawDeploys(e.target); catchUpMissed(e); reopenKept(); applyRemembered(root.document); applySorted(root.document); redrawPushedOver(); showChosenSection(root.document); });
    root.document.addEventListener('click', rememberToggle);
    root.document.addEventListener('change', applyAtOnce);
    root.document.addEventListener('toggle', applyOnMenuClose, true);
    root.document.addEventListener('keydown', onSearchKey);
    root.document.addEventListener('click', onSearchOutside);
    root.document.addEventListener('click', sortClicked);
    root.document.addEventListener('htmx:confirm', reasonPlansAtDeploy);
    root.document.addEventListener('input', gutterEdited);
    root.document.addEventListener('scroll', gutterEdited, true);
    root.document.addEventListener('focusin', jumpFill);
    root.document.addEventListener('change', jumpChosen);
    root.document.addEventListener('keydown', findKey);
    root.document.addEventListener('input', reasonTyped);   // before: it marks the checks drawDeployOf reads
    root.document.addEventListener('input', drawDeployOf);
    root.document.addEventListener('htmx:beforeRequest', replanStops);
    root.document.addEventListener('change', drawDeployOf);
    // Step 7d: Escape is heard before the menus close on it (the layer's swap hook is below,
    // after the holds).
    root.document.addEventListener('htmx:afterSettle', opLayerDrawn);
    root.document.addEventListener('htmx:beforeOnLoad', holdReload);
    root.document.addEventListener('keydown', opLayerEscape);
    root.document.addEventListener('input', trayEdited);
    root.document.addEventListener('change', trayEdited);
    root.document.addEventListener('click', trayDiscarded);
    root.document.addEventListener('htmx:afterSettle', trayDraw);
    root.document.addEventListener('htmx:confirm', casePressed);
    root.document.addEventListener('htmx:beforeSwap', rememberOpen);
    root.document.addEventListener('htmx:beforeRequest', noteAsked);
    root.document.addEventListener('htmx:beforeRequest', markTab);
    root.document.addEventListener('htmx:beforeRequest', noteSending);
    root.document.addEventListener('htmx:afterRequest', noteSent);
    root.document.addEventListener('htmx:configRequest', keyThePress);
    root.document.addEventListener('htmx:configRequest', zoneNamed);
    root.document.addEventListener('htmx:afterSwap', zoneMarked);
    root.document.addEventListener('click', resumeHeld);
    // `toggle` does not bubble: a long plan's steps are heard in the capture phase.
    root.document.addEventListener('toggle', planStepOpened, true);
    tickElapsed();
    if (root.setInterval) root.setInterval(tickElapsed, 1000);
    root.document.addEventListener('click', citeClicked);
    // The modal: opened and closed by its buttons; `close` does not bubble, so it is heard in
    // the capture phase; placed again as the window scrolls or resizes.
    root.document.addEventListener('click', modalClicked);
    root.document.addEventListener('change', modalChosen);
    root.document.addEventListener('close', modalClosed, true);
    // "Auto until"'s quick choices and its picker (C3158): heard first, before htmx reads the
    // form they are sent in.
    root.document.addEventListener('change', quickChosen, true);
    root.document.addEventListener('input', quickChosen, true);
    root.document.addEventListener('htmx:afterSettle', quickDrawn);
    root.document.addEventListener('htmx:beforeRequest', modalAsked);
    root.document.addEventListener('htmx:afterRequest', modalAnswered);
    root.document.addEventListener('htmx:afterSettle', modalSettled);
    // A modal whose answer grows it (a preview drawn inside it, C3158) is placed again, so its
    // foot never falls below the window.
    root.document.addEventListener('htmx:afterSettle', placeOpenModals);
    root.document.addEventListener('scroll', placeOpenModals, true);
    if (root.addEventListener) root.addEventListener('resize', placeOpenModals);
    // `toggle` does not bubble: heard in the capture phase.
    root.document.addEventListener('toggle', aiSpendToggled, true);
    root.document.addEventListener('nmas:ai_calls', aiSpendPanel);
    root.document.addEventListener('keydown', aiSpendClose);
    root.document.addEventListener('click', aiSpendClose);
    root.document.addEventListener('keydown', closeOutsideMenus);
    root.document.addEventListener('click', closeOutsideMenus);
    root.document.addEventListener('click', aiSpendOpenClicked);
    root.document.addEventListener('htmx:afterSettle', assistantDrawn);
    root.document.addEventListener('htmx:beforeSend', holdSubmitter);
    root.document.addEventListener('htmx:afterRequest', releaseSubmitter);
    root.document.addEventListener('htmx:beforeSwap', neverSilent);
    root.document.addEventListener('htmx:beforeSwap', keepLiveRegion);   // C2204: never take a live region away
    root.document.addEventListener('htmx:beforeSwap', holdWhileEditing);  // after: the last word on a swap
    // Step 7d: a person's operation card goes to the layer over the page once the holds and
    // an error's answer have had their say (a live redraw is never moved).
    root.document.addEventListener('htmx:beforeSwap', opIntoLayer);
    root.document.addEventListener('htmx:beforeSwap', mergeLive);        // a swap the holds let through merges
    root.document.addEventListener('htmx:afterSwap', captureSwapped);
    root.document.addEventListener('click', answersSeen, true);  // before the press's own swap
    root.document.addEventListener('input', answersSeen, true);
    root.document.addEventListener('htmx:oobAfterSwap', captureOob);
    root.document.addEventListener('htmx:oobBeforeSwap', mergeOob);
    root.document.addEventListener('htmx:beforeRequest', noteLiveAsk);
    root.document.addEventListener('click', showNew);
    root.document.addEventListener('focusout', function () { root.setTimeout(releaseHeld, 0); });
    root.document.addEventListener('htmx:sendError', noAnswer('the server did not answer'));
    root.document.addEventListener('htmx:timeout', noAnswer('no answer in time'));
    root.document.addEventListener('htmx:targetError', function (e) {
      sayCouldnt(null, e.target, "no " + (e.detail && e.detail.target) + " on this page");
    });
    root.document.addEventListener('keydown', function (e) {
      var t = e.target && e.target.tagName;
      if (e.key !== '/' || t === 'INPUT' || t === 'TEXTAREA' || t === 'SELECT') return;
      var box = root.document.querySelector('.jump input');
      if (box) { e.preventDefault(); box.focus(); }
    });
    root.document.addEventListener('keydown', queueKey);
  }

  /* B's queue on Needs attention (the operator's GUI pick, 2026-11-25: "B's Needs attention
     queue"): keyboard first. j and k move to the next and the previous row of the sections
     that are open (each row's own line, its summary, takes the focus: Enter opens it, as any
     disclosure), e presses the row's one action (its line's, `_attention.html`'s `primary`),
     and a opens the row at its Acknowledge… form, its reason box focused (a row that offers
     no acknowledgement does nothing). Never while typing, never with a modifier, and only on
     a page that draws the list. PURE
     over its arguments: the index of the row to move to from *at* (-1: none yet) among *n*,
     by *key*; -1 for a key it does not move by. */
  function queueStep(key, at, n) {
    if (!n || (key !== 'j' && key !== 'k')) return -1;
    if (at < 0) return key === 'j' ? 0 : n - 1;
    return key === 'j' ? Math.min(n - 1, at + 1) : Math.max(0, at - 1);
  }

  function queueKey(e) {
    var t = e.target && e.target.tagName;
    if (e.ctrlKey || e.metaKey || e.altKey || t === 'INPUT' || t === 'TEXTAREA' ||
        t === 'SELECT' || (e.target && e.target.isContentEditable)) return;
    if (e.key !== 'j' && e.key !== 'k' && e.key !== 'e' && e.key !== 'a') return;
    var list = root.document.getElementById('attention');
    if (!list) return;
    var lines = Array.prototype.filter.call(
      list.querySelectorAll('details.att-grp[open] > details.att > summary.att-line'),
      function (s) { return s.offsetParent !== null; });
    var at = lines.indexOf(root.document.activeElement);
    if (e.key === 'e') {
      if (at < 0) return;
      var act = lines[at].querySelector('.att-primary a, .att-primary button');
      if (act) { e.preventDefault(); act.click(); }
      return;
    }
    if (e.key === 'a') {
      if (at < 0) return;
      // The row's OWN acknowledgement, by its id: a group's members each have theirs.
      var row = lines[at].parentNode;
      var id = row && row.getAttribute('data-attention-row');
      var ack = id && row.querySelector('.att-ack[data-row="' + id.replace(/"/g, '') + '"] > button');
      if (!ack) return;
      e.preventDefault();
      row.open = true;
      ack.click();
      return;
    }
    var to = queueStep(e.key, at, lines.length);
    if (to < 0) return;
    e.preventDefault();
    lines[to].focus();
    if (lines[to].scrollIntoView) lines[to].scrollIntoView({block: 'nearest'});
  }

  /* C901: the intent editor's line numbers. One number a line, as the text box never wraps:
     "1\n2\n3" for a text of three lines, "1" for an empty one. */
  function gutterNumbers(text) {
    var n = String(text || '').split('\n').length, out = [];
    for (var i = 1; i <= n; i++) out.push(String(i));
    return out.join('\n');
  }

  /* An edit or a scroll of the editor's text box: its gutter (the box before it) numbers its
     lines again, only when their count moved, and scrolls with it. */
  function gutterEdited(e) {
    var box = e && e.target;
    if (!box || !box.classList || !box.classList.contains('ie-text')) return;
    var gutter = box.previousElementSibling;
    if (!gutter || !gutter.classList.contains('ie-gutter')) return;
    var want = gutterNumbers(box.value);
    if (gutter.textContent !== want) gutter.textContent = want;
    gutter.scrollTop = box.scrollTop;
  }

  /* C1428 (C1064): the places Jump to offers in the intent editor's text, as it stands: each
     top-level key by its own name, each interface by its name (a list item, so its line is the
     item's first, `- …`), and each part of routing. PURE: ``[{label, line}]``, *line* 0-based. */
  var JUMP_KEY = /^([A-Za-z_][\w-]*):/;
  function intentPlaces(text) {
    var lines = String(text || '').split('\n'), out = [], within = '', item = -1, m, i;
    for (i = 0; i < lines.length; i++) {
      var line = lines[i];
      m = JUMP_KEY.exec(line);
      if (m) {
        within = m[1]; item = -1;
        out.push({label: m[1], line: i});
        continue;
      }
      if (within === 'interfaces') {
        if (/^- /.test(line)) item = i;
        m = /^(?:- | {2})name: *['"]?([^'"]+?)['"]? *$/.exec(line);
        if (m && item >= 0) out.push({label: 'Interfaces \u203a ' + m[1], line: item});
      } else if (within === 'routing') {
        m = /^ {2}([A-Za-z_][\w-]*):/.exec(line);
        if (m) out.push({label: 'Routing \u203a ' + m[1], line: i});
      }
    }
    var sections = out.filter(function (p) { return p.label.indexOf('\u203a') < 0; });
    var parts = out.filter(function (p) { return p.label.indexOf('\u203a') >= 0; });
    return parts.concat(sections);
  }

  /* C1428: Find's next (or, *back*, previous) place of *query* in *text* after (before) the
     offset *from*, case ignored, from the top again past the last. PURE: ``{at, n, of, line}``
     (*n* 1-based among *of* places, *line* 1-based), or null where it is not in the text. */
  function findIn(text, query, from, back) {
    var hay = String(text || '').toLowerCase(), q = String(query || '').toLowerCase();
    if (!q) return null;
    var all = [], k = hay.indexOf(q);
    while (k >= 0) { all.push(k); k = hay.indexOf(q, k + 1); }
    if (!all.length) return null;
    var pick = -1, j;
    if (back) {
      for (j = all.length - 1; j >= 0; j--) if (all[j] < from) { pick = j; break; }
      if (pick < 0) pick = all.length - 1;
    } else {
      for (j = 0; j < all.length; j++) if (all[j] >= from) { pick = j; break; }
      if (pick < 0) pick = 0;
    }
    return {at: all[pick], n: pick + 1, of: all.length,
            line: hay.slice(0, all[pick]).split('\n').length};
  }

  /* The editor's text box shows line *line* (0-based) at its top, the range selected. */
  function showInText(box, start, end, line) {
    box.setSelectionRange(start, end);
    var lh = parseFloat(root.getComputedStyle(box).lineHeight) || 20;
    box.scrollTop = Math.max(0, line * lh);
    if (box.scrollIntoView) box.scrollIntoView({block: 'nearest'});
    gutterEdited({target: box});
  }

  /* Jump to's list, built from the text as it stands each time it is opened. */
  function jumpFill(e) {
    var pick = e && e.target;
    if (!pick || pick.id !== 'ie-jump') return;
    var box = root.document.getElementById('ie-text');
    if (!box) return;
    var first = pick.options[0];
    while (pick.options.length > 1) pick.remove(1);
    pick.value = '';
    intentPlaces(box.value).forEach(function (p) {
      var o = root.document.createElement('option');
      o.value = String(p.line);
      o.textContent = p.label + ' (line ' + (p.line + 1) + ')';
      pick.appendChild(o);
    });
    if (first) first.selected = true;
  }

  function jumpChosen(e) {
    var pick = e && e.target;
    if (!pick || pick.id !== 'ie-jump' || pick.value === '') return;
    var box = root.document.getElementById('ie-text');
    if (!box) return;
    var lines = box.value.split('\n'), line = +pick.value, at = 0, i;
    if (line >= lines.length) return;
    for (i = 0; i < line; i++) at += lines[i].length + 1;
    box.focus();
    showInText(box, at, at + lines[line].length, line);
  }

  /* Find: Enter the next place, Shift+Enter the one before, never submitting the form; Escape
     back to the text, the place found selected. */
  function findKey(e) {
    var field = e && e.target;
    if (!field || field.id !== 'ie-find') return;
    var box = root.document.getElementById('ie-text');
    var said = root.document.getElementById('ie-find-said');
    if (!box) return;
    if (e.key === 'Escape') { e.preventDefault(); box.focus(); return; }
    if (e.key !== 'Enter') return;
    e.preventDefault();
    var got = findIn(box.value, field.value, e.shiftKey ? box.selectionStart : box.selectionEnd,
                     e.shiftKey);
    if (said) said.textContent = !field.value ? '' : got ?
      got.n + ' of ' + got.of + ', line ' + got.line : 'Not in the document';
    if (got) showInText(box, got.at, got.at + field.value.length, got.line - 1);
  }

  root.NMAS_V2 = {ageWords: ageWords, liveWords: liveWords, jumpTarget: jumpTarget, KEYS: KEYS,
                  reloadIfRestored: reloadIfRestored, ackLabel: ackLabel, ackRefusal: ackRefusal,
                  ackAnswer: ackAnswer, ackNoAnswer: ackNoAnswer, ackSendFailed: ackSendFailed,
                  ACK_BOUND_MS: ACK_BOUND_MS,
                  focusWhenShown: focusWhenShown, FOCUS_TRIES: FOCUS_TRIES,
                  badgeDoubt: badgeDoubt, badgeParts: badgeParts, drawPushedBadge: drawPushedBadge,
                  pushIsOlder: pushIsOlder, pushRedrawsOver: pushRedrawsOver,
                  redrawPushedOver: redrawPushedOver,
                  staleNote: staleNote, missedKeys: missedKeys,
                  inFlightKeys: inFlightKeys,
                  stallBody: stallBody, drawStale: drawStale, leaving: leaving,
                  LEAVE_GRACE_MS: LEAVE_GRACE_MS,
                  isFragment: isFragment, losesLiveRegion: losesLiveRegion,
                  failWords: failWords, refusalWords: refusalWords, couldntWords: couldntWords, injectedScripts: injectedScripts,
                  rewrittenWords: rewrittenWords, openKeys: openKeys, submitterOf: submitterOf,
                  navigatingControl: navigatingControl,
                  reasonsTyped: reasonsTyped, holdReason: holdReason, pressKey: pressKey,
                  citeTarget: citeTarget, jumpToCite: jumpToCite, modalPlace: modalPlace,
                  modalRoom: modalRoom,
                  // C2810's merge, for its tests in a real browser.
                  keyOf: keyOf, capture: capture, mergeInto: mergeInto,
                  // B's queue keys (Stage 5 step 3).
                  queueStep: queueStep,
                  // C901: the intent editor's line numbers.
                  gutterNumbers: gutterNumbers,
                  // C1428: the intent editor's Jump to and Find.
                  intentPlaces: intentPlaces, findIn: findIn,
                  // C3292: the zone a fragment is told its page named, its mark, the first visit's redraw.
                  zoneNamed: zoneNamed, zoneMarked: zoneMarked, redrawTimes: redrawTimes};
})(typeof window !== 'undefined' ? window : this);
