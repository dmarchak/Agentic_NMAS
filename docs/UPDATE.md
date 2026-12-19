# The Update button (built 2026-09-30)

Needs attention says when the host runs a commit behind what is pushed. Its
action is **Update…**, which opens the Update page (`/v2/update`). Help > About
links to the same page when the host is behind: one page, two entry points.
Updating needs no terminal. CI decides WHAT can run, and a person decides WHEN.

"CI passed" means a green verdict on the exact commit from either of two sources (the
operator's deploy bar, 2026-11-11: "a sha whose GATE passed may be pushed and deployed at once;
GitHub CI is a second check, not a requirement"): the commit gate's, which `scripts/nmas-gate`
records on origin as a note under `refs/notes/nmas-gate` after it pushes (it runs everything
CI runs, the container harness included), or GitHub's CI. A gate green is never held waiting
for GitHub; a red from GitHub known at the time refuses whatever the gate said; a GitHub red
that arrives after the update is a Needs attention warning (no outage: the release keeps
running) and one notice of the kind "CI disagrees with the deployed release", naming who
deployed it (stop, then rerun once, fix forward or roll back). `nmas-deploy`'s `ci_verdict` is the one judge, for the terminal deploy
and for the updater's root-owned copy of it.

## How it works

1. **The preview** is what the `app-pushed` reader stored, never a fetch made
   while the page loads. It shows:
   - the running commit and the target: the NEWEST commit since the running
     one that CI passed, which may be older than origin/main's tip (C436;
     while commits are pushed, the tip's CI is nearly always still running);
   - the commits between them;
   - CI's verdict for the target, by `nmas-deploy`'s own gate, naming which source passed
     it (the commit gate's recorded verdict, or GitHub's CI);
   - the commits beyond the target, counted by CI state ("3 newer: 1 running
     CI, 2 cancelled"), for information only. None of them is offered, and a
     cancelled, failed or pending commit is never a target. With no commit
     passed since the running one, nothing is offered (Update when CI passes
     waits for the tip);
   - each `Host-Step:` trailer of the commits up to the target, a box per
     step, saying "Done";
   - whether the checkout is clean;
   - whether the updater is installed as it must be;
   - since when origin/main has been ahead of the running commit.

   "Check again" asks origin and CI now instead of at the reader's next run
   (every 300 s).
2. **The confirm** is bound to a hash of what the preview showed. The apply
   recomputes it and refuses a preview that moved. It is gated `confirm`, so a
   verified person is required.
3. **The app writes a REQUEST and holds no privilege.** The request is one file
   in `data/update/requests/`, holding:
   - the target;
   - the commit it runs now;
   - the person;
   - the time;
   - the host steps the person said are done.

   The file is written outside that directory and renamed in. There is no sudo
   rule and no polkit grant. Each request is recorded in
   `data/update_requests.jsonl`.
4. **The root-owned updater** (`/usr/local/sbin/nmas-update`) is started by
   `nmas-update.path`. It treats the request as a request:
   - it reads the file without following a link, only if it is a regular file
     the service user owns;
   - it refuses a malformed or stale request (older than 15 min) by name,
     never quoting its content;
   - it RE-ASKS CI through its own root-owned copy of `nmas-deploy`'s gate;
   - it requires the target to still be ON origin/main after a fetch (an
     ancestor of the fetched tip, or the tip itself), and the checkout to be
     clean and at the commit the preview named. A push between the confirm
     and the apply does not refuse it (C436: 7992a15 was confirmed, bb179f7
     was pushed before the updater ran, and the updater refused). It moves the
     checkout by fast-forward to EXACTLY the confirmed commit, never past it.
     It refuses only when that commit left origin/main or its CI verdict
     changed;
   - it requires every host step to have been said done.

   So the most anything that can write the request can achieve is running a
   commit CI already passed.
5. **Git runs as the service user** (`/usr/sbin/runuser`, with that user's
   home). Only the restart, and moving or pruning the venv link
   (`/opt/mercury-venv`, Phase 4 section 8.4: when the target's lock names
   another venv, the link moves just before the restart, a rollback moves it
   back, and a target whose venv is not built and proved is refused with
   nothing moved), run as root. Nothing from the checkout is ever executed as
   root: the target's lock is read as the service user, as bytes.

   **Every program the updater runs is named by its absolute path**, from one
   table (`BINARIES`: `/usr/sbin/runuser`, `/usr/bin/git`,
   `/usr/bin/systemctl`). A minimal PATH is right for a root process; resolving
   a program by name is what broke the second real run (C246).

   **The updater tests itself before every update.** Its self-test checks that
   each of those programs exists, is a regular file owned by root that only
   root can write, and is executable. If the self-test fails, the update is
   refused at "Updater started" and nothing moves.
6. **Success is decided by identity**, as `nmas-deploy` decides it: systemd's
   MainPID changed, `/health` answers from that pid, and it reports the target
   commit. **A version that does not come up within 120 s is rolled back**: the
   checkout is reset to the commit it ran, the app restarted, and that is
   confirmed the same way.

   The 120 s comes from 120 restarts in the host's deploy audit: median 2.1 s,
   p90 10.2 s, and the slowest normal ones 17.5, 19.1 and 38.9 s. One took
   574.7 s and is not explained.

   **Running is not yet ready (C2465).** `/health` also answers `ready`,
   `warming` and `not_ready`: `ready` is true only once every step of the
   app's warm-up (`modules/warmup.py`: the record of AI calls read once, Needs
   attention's sources gathered once) has finished without an error;
   `warming` is each step's state, start, end, seconds and error; `not_ready`
   says which step is running or failed. A process still warming answers `ok`
   with the new commit and `ready` false: on the host on 2026-11-04 the first
   pages after a restart waited about 40 s behind the first read of a 471 MB
   record while `/health` already answered. Success above is decided by
   identity alone, unchanged; the post-deploy smoke check waits for `ready`
   (about 100 s, 2.5 times that 40 s) before it times a page. `ok`, `commit`,
   `started_at` and `pid` are what they were.
   **Then it must be READY (C2514; the operator, 2026-11-05: "Approved: C2514,
   deploy and Update wait for ready (100 s); a timeout or failed step reports
   FAILED with a critical row and offers rollback, no automatic rollback").**
   The step `ready` waits for `/health` to say `ready` (C2465's warm-up: every
   warm-up step finished without an error), by the gate's own
   `wait_for_ready`, so `nmas-deploy` and the updater judge it by one
   function. The bound is 100 s, about 2.5x the ~40 s the host's first pages
   waited after a restart on 2026-11-04 (`READY_BOUND_S`). The outcomes:
   - ready within the bound: the update goes on, and ends `updated`;
   - a warm-up step `failed` (the wait ends at once: ready cannot follow) or
     none ready at 100 s: the outcome is **`not_ready`, FAILED**, naming the
     step and its error, or the step still warming. A terminal `nmas-deploy`
     ends with **exit 11** (`NOT_READY`, its own code: exit 5 means the target
     is not confirmed running, and its remedy is a restart);
   - a `/health` with no `ready` (a version from before C2465), or an
     installed gate without `wait_for_ready` (from before C2514): said, and
     not waited for; the update ends as it did before.

   **Not ready is never rolled back.** The version came up, so the rollback is
   a person's decision: the readiness wait runs after the come-up check, outside
   the rollback above, and neither `nmas-deploy` nor the updater puts anything
   back. Needs attention raises one DANGER row from the newest record of a
   release put running by either route (`update_op.last_deployed`: the
   updater's `history.jsonl`, read past a later refusal, and `nmas-deploy`'s
   `data/deploy_audit.jsonl`): "The deployed release <sha> is not ready:
   <step> failed: <error>" or "<step> still warming after 100 s". Its action
   is the return to the release it replaced, on the Update page (below, "Return
   to the release before"); for a release still warming, waiting too. It clears when
   the running process's `/health` says ready, or when another release runs
   (a rollback landed, or a later deploy by either route).

   **The terminal deploy's gates (C2339; the operator, 2026-11-03: "one deploy
   path").** The updater declares `GATES = ("sdn_loop", "smoke", "return")`, and the app
   offers the in-app update only while the installed copy is this file and
   declares the first two (`update_op.updater_gates`); an older copy runs neither, so the
   update is drawn held until the re-install below. Both run the checkout's code
   as the SERVICE USER (`runuser`), in the interpreter the app's unit runs (read
   from its ExecStart), never as root:
   - `loops`, before anything moves: `scripts/nmas-sdn-loops-running` (the page's
     own `update_op.sdn_loops_running`). A loop running, or a log that cannot be
     read, refuses with nothing moved: the restart would stop the loop, and it
     does not resume by itself. Measured on the host 2026-12-10 at 0.12 to
     0.18 s; bounded at 10 s, since a bound that fires only refuses.
   - `smoke`, once the target runs and is ready: the root-owned gate's own
     `run_smoke` (`scripts/nmas-post-deploy-check`, with
     `--expect-local-account-off`, as `nmas-deploy --wait` runs it), handed the
     runner `runuser -u <user> -- <interpreter>`. A red smoke rolls back exactly
     as a version that does not come up is rolled back, then restarts the
     checkout's other units again; the update ends `rolled_back` at the step
     `smoke`, naming the smoke's last lines. An installed gate whose `run_smoke`
     cannot take a runner refuses before anything moves.
7. **Every stage is visible, and the page waits on facts** (`/health`'s commit
   and the updater's record, never a timer). On click the button disables and
   reads "Sending the request…"; a refusal is shown on the page with its reason;
   once accepted, a STEPPER follows the updater's own steps (request written,
   updater started, checkout checked, fetched, CI re-checked, no SDN loop
   running, checkout moved, restarting, waiting for the new version with its
   seconds, waiting for it to be ready with `/health`'s own reason, pages
   checked, running the target), each named by the key the updater's record
   carries. A target that answers and says it is not ready is the `ready` step,
   never "Updated", and one that answers while its updater still runs (the
   smoke) is that step, never "Updated".

   After a failure the stepper shows three states, never a bare list:
   - the completed steps are **done**;
   - the failed step reads "failed:" and its reason;
   - every later step is **not reached**, struck through and marked apart. A finished update reloads the page, which then draws **The
   last update**: updated, FAILED not ready, refused, rolled back, or ROLLBACK
   FAILED, with why.
   About shows it too.
   **The first real run (2026-09-30) did nothing and said nothing** (C243): the
   component read its attributes from the button instead of its root, so the
   button was disabled while looking clickable. Real-browser tests now click
   the shipped button (`tests/browser.py`, where Firefox runs).

   **The second real run (the same day) failed safely at the checkout step**
   (C246): `FileNotFoundError: runuser`. Nothing was moved, the request was
   consumed and the lock was released.

   If the last update did not happen, the Needs attention row names it as its
   cause, and a failed rollback is a danger row.

The updater's record is `/var/lib/nmas-update/outcome.json` and
`history.jsonl`. Both are written by root, mode 0644, and read by the app.
Nothing root writes lands in the service user's directories.

## The one-time install (the operator's step: first installation)

On the NMAS host, in the checkout the service runs, as the service user (who
has sudo):

```bash
cd <checkout>                                     # the checkout flask-app.service runs
python3 -c 'import yaml' && echo yaml ok          # the gate's copy needs PyYAML in the system python
sudo install -o root -g root -m 0755 deploy/update/nmas-update /usr/local/sbin/nmas-update
sudo install -d -o root -g root -m 0755 /usr/local/lib/nmas-update
sudo install -o root -g root -m 0644 scripts/nmas-deploy /usr/local/lib/nmas-update/nmas-deploy
d=$(mktemp -d) && scripts/nmas-render-units --out "$d" deploy/systemd/nmas-update.path deploy/systemd/nmas-update.service && cat "$d/nmas-update.path" "$d/nmas-update.service" && sudo install -o root -g root -m 0644 "$d/nmas-update.path" "$d/nmas-update.service" /etc/systemd/system/
sudo install -d -o root -g root -m 0755 /var/lib/nmas-update
install -d -m 0700 data/update/requests data/update/staging        # as the service user, NOT sudo
sudo systemctl daemon-reload
sudo systemctl enable --now nmas-update.path
```

### The check

```bash
stat -c '%U:%G %a %n' /usr/local/sbin/nmas-update /usr/local/lib/nmas-update \
  /usr/local/lib/nmas-update/nmas-deploy /etc/systemd/system/nmas-update.path \
  /etc/systemd/system/nmas-update.service /var/lib/nmas-update
systemctl is-active nmas-update.path
scripts/nmas-update-check                          # as the service user, never sudo
```

Expected:
- every file and directory reads `root:root` with `755` or `644`;
- the path unit reads `active`;
- `nmas-update-check` exits 0, printing `updater: ok` and
  `self-test: ok, every program it runs is present and root's`.

The self-test is the INSTALLED updater's own. It runs only after the check has
found the file root-owned and writable by nobody else, and it checks the same
absolute paths the updater runs. Ownership and modes alone could not have
caught C246.

`nmas-update-check` prints job health's own row (the same function). Job
health keeps asking. Its `updater` row is:
- **danger** (`writable`) if any of those files, or its directory, is not
  root-owned or can be written by the service user;
- **danger** (`cannot_run`) if its self-test fails: a program it runs is
  missing, not root's, or writable by someone else, or the installed copy
  predates the self-test;
- **danger** if the path unit is not watching;
- **not installed** while it is absent;
- a warning (`differs`) when this release's copy has moved on from the
  installed one.

## Return to the release before

C2523. The Update page offers the release that ran before the running one
(`modules/update_return.py`: the newest record of the running release being put in place, by
the updater or by `nmas-deploy`). The confirm writes the same request with one more field,
`"return": true`, and the updater (its `GATES` names `return`) then:

- requires the target to be BEHIND the running commit, still on origin/main, and one this
  checkout has been at (`nmas-deploy`'s `deployed_shas`, its reflog). So the most anything that
  can write a request achieves is still running a commit CI passed, and now only one that ran
  here;
- asks CI's verdict on it again, reads the `Host-Step:` lines of the commits being left, plans
  the venv, refuses while an SDN loop runs, and moves the checkout with `git reset --hard`;
- restarts, confirms by identity, waits for ready, runs the page smoke, and puts the release left
  back when any of those that can roll back fails.

An updater without `return` refuses the field by name, and the app says so before anyone presses.
One release back only: stored data expands first and contracts a release later, and the preview
refuses across a change of `settings_schema.SCHEMA_VERSION`.

origin/main still holds the release left, so Update offers it again, and `nmas-deploy` deploys
it. `scripts/nmas-rollback <sha> --push` is the developer's way to make the return the tip.

## Re-install

**Required after the release that runs every program by absolute path
(C246):** it changes both copies. `deploy/update/nmas-update` gains the absolute
paths and the self-test, and `scripts/nmas-deploy` gains `unit_state`'s program
argument. The button cannot deliver this release, because the installed updater
is the one that fails. Deploy it from the terminal, then run the commands below
once.

`nmas-update-check` must then print `self-test: ok`. The copy installed before
this release has no self-test, so the check reads `cannot_run` until it is
re-installed.

(The same was required after the release that repaired the button, C243, for
the shared lock.)

The installed updater and gate are COPIES, and they are what runs. When a
release changes `deploy/update/nmas-update`, `scripts/nmas-deploy` or either
unit:
- the Update preview says so;
- after the update, job health's row reads `differs`.

Re-install from the checkout, now at the new commit:

```bash
cd <checkout>
sudo install -o root -g root -m 0755 deploy/update/nmas-update /usr/local/sbin/nmas-update
sudo install -o root -g root -m 0644 scripts/nmas-deploy /usr/local/lib/nmas-update/nmas-deploy
d=$(mktemp -d) && scripts/nmas-render-units --out "$d" deploy/systemd/nmas-update.path deploy/systemd/nmas-update.service && cat "$d/nmas-update.path" "$d/nmas-update.service" && sudo install -o root -g root -m 0644 "$d/nmas-update.path" "$d/nmas-update.service" /etc/systemd/system/
sudo systemctl daemon-reload
scripts/nmas-update-check
```

**Units are rendered into a FRESH directory and installed by name, in one line**
(the operator, 2026-10-01). A host step once installed `/tmp/nmas-units/*.service`, and that
shared folder still held units rendered for earlier installs, which the glob would have
reinstalled silently. `scripts/nmas-render-units` refuses an `--out` that already holds a file,
`scripts/nmas-host-step-check` refuses a host step that installs from a glob or a fixed shared
folder, and one line means nothing depends on a variable set on an earlier line.

## A release that needs a host step

A step has a KIND, and is CHECKED by the tool wherever it can be (the
operator, 2026-09-30: a580660's step installed a file that exists only after the
update, and the page demanded it be said done before it; the same day the ticked
box never reached the request, because the click read the boxes from the wrong
element). `modules/host_steps.py` holds the rule:

```
Host-Step: [<check>] <text>         BEFORE: the update waits until it is done
Host-Step-After: [<check>] <text>   AFTER: never blocks; a Needs attention row
                                    once the release runs, until done
```

- **`[<check>]` names one of the tool's checks** (`host_steps.CHECKS`):
  `topology-renderer-gone` (the retired topology renderer's link and
  `nmas-topology.service`'s unit file are both removed, 7.8), `updater` (the
  updater's install check reads ok) and `oxidized-cred` (the installed Oxidized
  credential helper is this release's copy, root-owned, by the helper's own check;
  C416). A checked step is never ticked: done is measured, and a step the check
  finds NOT done blocks the update, naming what it found, whatever a box says.
- **A value a step reads from the app's own settings is shown and confirmed before it is
  installed** (C424): the app can write its settings, so a pin the app chose unseen pins
  nothing. The step prints the value and installs only on the operator's `y`
  (`printf '... %s? [y/N] ' "$p" && read -r ok && [ "$ok" = y ] && ...`); the step check
  refuses one that reads `user_settings.json` without that gate.
- **A commit changing a file a check answers for names that check in its step**
  (`STEP_CHECKS` in `scripts/nmas-host-step-check`, the same pairs as the
  registry in `modules/host_helpers.py`): `deploy/update/` and `scripts/nmas-deploy`
  take `[updater]`, and `scripts/nmas-oxidized-cred` `[oxidized-cred]` (`deploy/topology/`
  took `[topology-renderer-gone]` until the folder was retired, 7.8). A step without it is
  refused.
  `Host-Step-None` alone needs no check.
- **While such a step is owed, job health's row for the same helper is part of the
  step's row** (C419): one install clears both, so the page draws one row, the
  step's, with job health's beneath it as "Also:". The states one install clears
  are the registry's (`differs`; for the Oxidized helper also `not_installed`);
  any other state (writable, cannot run) stays its own row.
- **A step with no check** is said done by the person: a box on the preview for a
  BEFORE step (recorded in the request), and "It is done" on the Update page for
  an AFTER step (recorded in `data/host_steps_done.jsonl`, 0600, with who and when).
- **An owed AFTER step can be declined** with a reason on the Update page (the
  operator, 2026-11-11: the local CI runner's steps, "CI stays on GitHub-hosted
  runners"): `POST /update/host-step/decline`, a verified person, recorded beside
  the done rows in the same store (`decision: declined`, who, how established,
  when, the reason masked). It is no longer owed, and History keeps it. Declining
  is never saying it is done: a step whose check reads done is the check's.
- **The root-owned updater parses `Host-Step:` alone**, so an AFTER step never
  reaches it and needs no re-install of the updater.
- A new step that can be checked gets a check in `CHECKS` with its commit.

**A terminal deploy says the same, LAST on screen** (the operator, 2026-09-30:
08dbee5 needed the updater re-installed, `nmas-deploy` finished without a word,
and the updater stayed broken until job health caught it).
- After every deploy that leaves the checkout at the target, `nmas-deploy`
  prints each `Host-Step:` trailer of the commits it just deployed.
- **A step naming the updater is checked:** `nmas-deploy` runs
  `scripts/nmas-update-check`, and prints "Done", or "STILL NEEDED" with the
  exact commands.
- **Any other step** says it is not checkable from here, so confirm it by hand.
- **The updater's check runs on every deploy** where an updater is installed, so
  a step from an EARLIER release that is still undone is caught on the next
  deploy ("HOST STEP OUTSTANDING from an earlier release").
- A refusal before anything moved lists no steps.

**The exact commands have one owner:** `modules/update_op.py`'s
`REINSTALL_COMMANDS` and `INSTALL_COMMANDS`, each line held equal to this
document's by a test.
- Job health's `updater` row shows them on Needs attention with a copy button,
  this document as the detail.
- `nmas-update-check` prints them last.
- The row says when the condition began: the later of this release starting and
  the installed copy being written.

**Every commit that changes a host-installed file says what the host needs**
(the operator, 2026-09-30: between af8630a and e7b80c7 `scripts/nmas-deploy`
changed in 7551c2a and no step was said, so the updater's root-owned copy
silently differed). A commit touching `deploy/update/`, `scripts/nmas-deploy`,
`scripts/nmas-oxidized-cred`, `deploy/systemd/` or `deploy/postgres/` carries `Host-Step: <the step>`, or
`Host-Step-None: <why nothing is needed>` (a comment, a test-only edit), which
the preview never lists as a step to do. `scripts/nmas-host-step-check` holds the
list and the rule; the commit-msg hook refuses the commit
(`ln -sf ../../scripts/hooks/commit-msg .git/hooks/commit-msg`), and CI refuses a
pushed range with one that bypassed it, so `nmas-deploy` and the Update page
refuse that release.

## Update when CI passes

When CI is still checking a release and nothing else is in the way, the button
reads **Update to <target> when CI passes** (the operator, 2026-09-30, instead of
a refusal telling the person to run `nmas-deploy --wait`). The preview's CI line
is in a person's words; `nmas-deploy`'s own sentence, which names the run, is
on hover.
- **The confirm is the person's, recorded** in `data/update/deferred.json` with
  the same hash and the same host steps as an update now. No request is written.
- **The `app-pushed` reader releases it** after each read (every 300 s, or
  on Check again). When CI has passed THAT commit and every other gate still
  passes, the app writes the person's request for exactly that commit, in
  the updater's exact fields and dated then. The page that is open follows it
  on the usual stepper.
- **A newer push neither replaces nor ends it** (C436). The person chose one
  commit; a newer one is never installed in its place, and the wait goes on
  for the chosen one while it is still on origin/main.
- **Anything else ends the wait in words, and nothing is updated:**
  - CI failed or was cancelled for that commit;
  - the commit left origin/main;
  - another gate failed;
  - no verdict within 25 min (2.5x CI's job bound).

  The ending is drawn on the page, and recorded in
  `data/update/deferred_outcome.json` and the request audit.
- **Stop waiting** ends it as the person who pressed it. Needs attention's
  "behind" row says an update is waiting, and by whom.
- The root-owned updater is unchanged: it re-checks CI itself, as for any
  request.

## What it does not do

- It runs nothing from the repository as root.
- It touches no device, no list's repository and no NetBox.
- It does not update itself (see Re-install).
- It rolls back only a version that does not come up within 120 s. A defect
  found later is fixed by the next release. A version that comes up and is not
  ready within 100 s is FAILED and left running, never rolled back (C2514).
- `nmas-deploy` stays the host-side path. **It and the updater take ONE lock**
  (`data/update/lock`, C242): whichever holds it moves the checkout, and the
  other refuses by name (`nmas-deploy` exits 9). The Update preview shows a
  held lock as a failed check.

  The lock is a `flock` on an open file, never the file's presence. The file
  stays after every run (0 bytes) and blocks nobody. Each holder releases the
  lock on every path, and the kernel releases it if the holder dies. Tests
  cover a failure at every step, refused and failed, and a killed holder.

## Checking for an update

Help > About always offers **Check again**, which asks origin and CI now (the
reader otherwise asks every 300 s), so right after a push there is always a way
to ask. What it shows is stated as of when it was asked ("was the tip when last
asked"), never as a fact about now.

The row is the state, its timestamp and the button, nothing else (the
operator, 2026-09-30):
- while the check runs, the button reads **Checking…** and is disabled;
- it stays that way until the answer arrives, which is announced to the page
  even when nothing changed;
- the answer updates the row in place, and its timestamp reads "just now".
  That is the confirmation.

Words appear only when the person must act:
- a refusal ("Not asked: …");
- a failed check, shown beside the answer from before it;
- no answer within 2.5 times the slowest recorded run of the check (1.1 s
  measured on the host, so 3 s).

The Update page's Check again works the same way.

**The record stays, off the screen.** What caused each answer and how long it
took is on the timestamp's hover, for example "checked on your request, 1.1 s"
or "the scheduled check, 1.1 s". The reader's store keeps the last 20 runs with
their trigger and duration (`data/readers/app-pushed.json`, `runs`). A run on
request is logged in `logs/device_manager.log`:

```
reader app-pushed: run <id> on request by <person> took <N> ms: ok
```

**Found on the first check after the repair (C244, 2026-09-30):**
- the button reverted after 5 s because the request had been accepted, not
  because the check had finished;
- the reader announced only a changed answer, so a check that found nothing
  new reached no page;
- nothing recorded whether a click had run the check.

## A console message that is not a defect

Cloudflare's Web Analytics injects a beacon script into every page served
through the tunnel, and the pages' Content-Security-Policy blocks it, which the
browser console reports as a CSP violation. It is the policy working. The
policy is not widened for it; Web Analytics is turned off for the hostname in
Cloudflare instead (the operator, 2026-09-30).
