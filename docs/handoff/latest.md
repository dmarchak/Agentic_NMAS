# Handoff: the register's findings worked through (2027-01-02)

## The session from 2027-01-01 20:34 UTC to 2027-01-02 09:30 UTC: read this first

- **CRITICAL (one row, read on the host at about 02:40 UTC):** the emergency access backup is
  out of date since 2026-12-21 (11 devices rotated since the last export). A verified person's
  new export on Credentials clears it. Two warnings beside it: recurring unclassified alerts on
  s1 (6 in 24 h) and s2 (31 in 24 h); each clears when a person presses Known noise… (C534).
- **The host runs 77bbf8963** (deployed 07:02 UTC, smoke OK, 0 tracebacks; heal Default dry
  run, SDN lab off; main's CI #3138 and #3139 green). **Main is 77bbf8963.**
- **Committed and on main this session, in order** (each pre-gated, CI green):
  - cff12ae91 C4730: the intent departs walk deletes the s4 uplink's description.
  - 8e52fbc67 C4741: `tests/browser.Browser(viewport=)`, so a phone's board shot loads at the
    phone's width (WebDriver BiDi).
  - 0ad265b85 C4744: two board-shot walks that failed whatever the viewport pass again.
  - 794138641 C4743: the phone-width browser tests load the page at the phone's width.
  - e690511bb C2076: no masking rule from before C745 crosses a line (the secrets tier, hand
    check logged in docs/TIER_HAND_CHECK.md).
  - cb9c9c9af C4745: a ProCurve account line keeps its account keyword when masked (hand check
    logged).
  - 77bbf8963 C337: a seed that does not commit keeps none of the secrets it stored (hand check
    logged).
- **Committed, NOT on main yet** (pre-gate y85 over 77bbf8963..the register commit, then
  `ci/y85`; read the pre-gate's result and the CI run first):
  - 3d1424f07 C2615: importing the device chain opens no application key (hand check logged).
    Its own CI run, #3140 on ci/y83, failed one test: the store test's probe assumed the import
    loaded the key, and held only when an earlier test had already used it.
  - a872c967a C2615: importing config reads no bind setting (FLASK_HOST and FLASK_PORT read on
    first use).
  - 67d7d6183 C2615: the forward fix for #3140 (the probe loads the key by its first encrypt;
    the old probe, run alone, fails as CI did).
  - The session-end register commit: this file, docs/handoff/2027-01-01.md (the session
    before, moved), OPERATOR.md's new entry, C3968 closed, C4746 registered and closed, C2363
    narrowed.
- **CI:** main's #3137 on cb9c9c9af failed one browser start (geckodriver never answered its
  port) and passed on a re-run; closed as C4746 (two in about 196 runs, with C4663; a third
  adds a retry of the start).
- **Waiting on the operator** (docs/handoff/OPERATOR.md): `c2363-check-controls` (new: whether
  the 9 check-control tests leave C2363's presence-only population; recommended yes);
  `c4741-testing-phone-words` (TESTING.md's phone-shot rule sentence, a protected section); the
  staged confirms, batches 1 to 6 (~/Documents/nmas-reports/staged-confirms-20270101T0629Z.md),
  none pressed.
- **Register:** 778 open (A 5, B 158, UNKNOWN 81, C 534).
- **Resume in this order (after 10:30 UTC):** (1) `ci/y85`'s CI: green, fast-forward main to
  its tip (`git merge-base --is-ancestor origin/main <tip>` first) and deploy it; red, fix
  forward before anything else. If pre-gate y85 did not finish, run it again over
  77bbf8963..the tip. (2) Keep closing what needs nothing from the operator: C2615's last part
  (config's import still creates and chmods DATA_DIR and LISTS_DIR) and C337's last item (the
  seed screen's one-device form, a board first) are the open halves of this session's work.
- Stray folders: older /tmp and /var/tmp `nmas-pregate-*` folders were left by earlier runs;
  none was removed by name.

The sessions before this one: docs/handoff/2027-01-01.md.
