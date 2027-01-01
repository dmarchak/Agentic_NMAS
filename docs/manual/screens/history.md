# History

What happened to the network and its devices, and when, in four tabs: **Timeline**, one
timeline of everything the tool records; **Query**, questions asked of the network's history;
**Fleet snapshots**, the network's fleet snapshots; and **Export**, the call and cost log and the
false-positive and failure log, downloaded for a report. The remote's state is at the top of
Timeline, Fleet snapshots and Export; Query's pages open on their question without it.

## The remote {#remote}

One sentence says whether everything is committed and whether it is pushed to the network's
remote repository, with when that was last checked. It names up to five paths that are not
committed, and how many more, and lists each with what it is and what clears it: a saved config no
save committed (Save running config on the device's page records it through the save path),
intent not committed (save it from the device's Configuration tab), a template not committed (save it
again from Templates' Edit…), Mercury's own record (committed with the network's next commit),
or a file nothing in Mercury writes (changed outside Mercury on the host). A network whose folder has no repository yet (one made before
networks were created with theirs) says "No repository yet: the network's first commit makes
it": its first save, seed or other commit through the tool makes the repository. Any other
failure to read the folder says "The working tree could not be read", with git's own error.
Both are read with the remote, every two minutes and after every commit, so the page draws at
once and a path changed since says so at the next read; before the first read the sentence says
whether anything is uncommitted is not read yet.
**Verify the remote** runs the read-only
checks against it (the key's scope first, and only if the key is scoped to one repository a
read, that it is private and the right repository).
**Push now** appears while something is not pushed; it needs a person, and the sentence
redraws once the remote is read again. **Set up the remote…** (or **Remote set-up…** once one
is configured) opens the network's remote card in place ([Publish to a remote](publish-remote)).

Under it, from the network's own record, so they stay whatever redraws the card:
- the last failed push: when, who and why. A successful push clears it.
- the last Verify: when, who, and whether every check passed or which failed, each failed
  check with **To fix:** and what to do. Every Verify is also a line in the Timeline (kind
  **Remote verifies**, under The repository), so an earlier one is kept when the next is run:
  who, whether it ran the read-only checks or the write probe too, and each failed check with
  its remedy. The network keeps its newest 200.

When that record cannot be read, the card says so ("The list's remote record cannot be read"),
naming why.

## Timeline {#timeline}

The page is named **Activity** in the sidebar and its heading. It opens on **Last 14 days**: a
bar for each day in your time zone, today last, its height the records the timeline holds for
that day and, red at its foot, the part that went wrong (a deploy that rolled back, or that
landed and whose verify did not pass, a restart that crashed, a heal that failed or was interrupted: the same rule that draws a row's kind red
below). The bars count every kind, device and person; the filters narrow the list, not the
bars. Hover a bar, or tab to it, for its day and counts. A bar opens the list at the end of its
day, keeping the filters (the same as **Jump to** that day), and stays marked while the list
starts there; **Back to the newest** returns. Mercury counts the last 14 days in the
background, every 5 minutes and at once when an operation records something, and the card says
how long ago ("counted 2 min ago"); until the first count it says so and draws no bars. A
network with more records in 14 days than one count reads (800) says "at least", and a record
store that could not be read is named above the bars, never drawn as a shorter bar.

Every record the tool keeps, across every device, newest first, for the time you choose (7 days
by default). It also holds the records that belong to no one device: a commit to the monitoring
profile or the templates, a Save all configs' fleet snapshot decision (earned, denied with why, or not
taken: a deploy that did not cover the network, or a heal's commit, which decides nothing for
the network; its Details for the record say the same cause first, then the reasons its commit
recorded, a count recorded as "of an unstated number" said as "N captured; the save was given
no inventory size"), an update of the app (by the Update button or by nmas-deploy on the
host, each row saying which; a wait for CI asked for on the Update page is a row when it is
asked for and another when it ends, saying how, even when nothing was updated), and each
[import into NetBox, Remove from NetBox and Stop tracking](netbox-import) of this network (kind
**NetBox**: who confirmed it, when it started and ended, and its counts in the NetBox page's
own words; an import of every network is on each network's timeline it names). A device's
History tab is this same timeline filtered to that device, read by the same code, so the two
can never show different things.

**The list draws at once.** Mercury keeps every record store's rows in the background, read
again a couple of seconds after an operation records something and at least every 5 minutes,
so the page waits on none of the stores: opened as it opens, and with a filter, another time,
**Jump to** or **Load more**, the rows are drawn from what it keeps, by the same code that
would read the stores now. Hover the count above the rows for when they were read. A page
deeper than the rows kept is read from that store when you ask, as is a device chosen in the
device filter, one AI call, and one commit. A device's History tab is kept the same way from
the first time it is opened, for an hour after it was last opened. If the newest background
read failed, a line above the rows says so and why, and the rows are those of the last read
that worked.

Each record is one line:

- **When.**
- **Kind.**
- **Device:** one device, a few, how many, "every device" (a window for the whole list), or
  **fleet** for a record about no one device.
- **What.**
- **Who.**

Lines next to each other that are alike (the same kind, what, device, person, outcome and
marks) are one line, "Show commands: show clock ×25", with the first and last times; open it
for each of its lines. A line that differs, between them, keeps them apart, and a commit or an
AI call always has a line of its own.

Open a line for the full record underneath. It shows:

- the reason and each step with its result;
- how the person was identified;
- for a commit, **Show the change**: its diff, with every secret masked;
- for an AI call, what it was about (the alert, the question's network, or the installation),
  the model, the tokens in and out, the cache's write and read, the cost, and what became of
  the answer (filled the builder, shown, asked a question back, or refused by validation, with
  why). **Show the prompt and the answer** draws two windows:
  - **Sent to the model:** the instructions, then each context block and each data block by
    its name, exactly as they left the host, with the model, the most tokens out, the
    thinking and the answer's schema. A large part is folded, its size said.
  - **Received:** the answer, laid out for reading.

  Secrets show only as their masks: the prompt was masked before it left the host, and the
  unmasked form is never stored. A call refused before it was sent says so. **Open what it
  produced** opens what the answer made: Explain's answer in its alert's evidence pack, or the
  builder as Ask in words filled it (every choice in its address).

  **A batched evaluation call** says **AI call (batched)**. An evaluation round may send its
  calls as one batch through the provider's Message Batches API, at half the standard rates;
  a person's press and a background feature never do. Its record names the batch, the
  request's own name in it and the rate, and its cost is priced at the batch rate. A request
  the provider did not answer says why: **batch errored**, **batch canceled** or **batch
  expired** costs nothing, because the provider does not bill it. **batch unfinished** or
  **batch missing** counts the request's worst case, because whether it was billed is not
  known.

  **An evaluation run's calls are not on the Timeline until asked for.** A call made by an
  evaluation run, not a person's press or a background feature, is left out of the Timeline
  when no kind is chosen, and **AI calls** does not show it either. Choose **AI evaluation
  calls** to see them. Each is drawn as an AI call, and its record names its **Evaluation
  run** and, where the run asks cases, the **Evaluation case** this call asked. A link to one call by its id still opens it;
- for an **AI read** (shown with the AI calls), one read a self-healing analysis asked Mercury
  for between its two calls: the device, the command as Mercury matched it, why the model
  asked and the hypothesis it tests, and the verdict: **run** (whom it signed in as, the
  read-only account; the bytes sent, masked and cut, with their sha256 and the whole answer's;
  how many lines were withheld for a secret's shape; whether it left the host in the second
  call), or **refused** or **failed** with the reason, drawn in danger. The answer's text is not
  here: the bytes that left the host are the second call's prompt, under **Show the prompt and
  the answer** on that call. **Open pass 1's call**, **Open pass 2's call** and **Open the read
  on Activity › Reads** open the two calls and the read itself. A **Show commands** row of such a
  read says whom each device signed in as;
- for a **Show commands** row, a run a person (or the agent, for a person) asked. A read an
  operation or a heal made as part of its own run is not a row: it is in that operation's
  record, and the operation's row says its reads in a line for each step, counted
  ([How Show commands works](show-commands#an-operations-reads)). A read kept before that
  rule (2026-11-11) stays the row it was recorded as, its detail saying what it was for;
- for a **self-healing** incident that changed a device (a heal back to intent, or an action
  such as a bounce), **Download the change record (.md)** saves Mercury's change record for it,
  masked, as a Markdown file ([How self-healing works](heal#records)); a dry run
  and a heal refused before its program have none, and draw no link;
- for an operation's run whose record keeps its steps (a self-healing run, a telemetry
  re-subscribe or **Re-add the receiver**), **Open the card** opens that run's card on its
  device's page, in place of the tab, with its five-stage stepper, drawn from the run's own
  record: it opens the same at any age and after Mercury restarts. A self-healing decision that
  ran nothing (a dry run, a proposal, a can't-fix) is no run, and has no card. A finished
  Tier 2 command's row (**Run a privileged command…**) has **Open the card** too: its result
  card, before and after, the verdict and the reason, drawn from the run's record at any age;
  so does a diagnosis you ran (**Diagnose…**), its card opening on the device it read first,
  drawn from the self-healing step log's record (a refused one read nothing, and has none).
  A deploy's, a restore's and a re-apply's row has it as well, its result card drawn from the
  receipt, and so has a reload's and a **Verify again**'s, drawn from the reload's record. A
  credential rotation's has it too: the rotation and its persistence are two rows of one run, and
  both open the one card, which says how the run ended. An onboarding **Verify**'s row has it
  once its device is in the inventory: the result its pending page drew, from the onboarding
  record, on the device's own page (an Abandon's device has left, and has none). Such
  a card offers nothing to do next: what still stands is on Needs attention. A deploy whose
  receipt names no saved config for the lines it sent is drawn amber, never green. A deploy's
  or a restore's record says what verify read (each routing protocol's neighbours, the route
  count and the interfaces up, before the change and after it, a count it could not read as
  "not read"), whether the change was saved to startup, and what a rollback could not put
  back. A run that
  sent something also has **After it** in its record: the problems that opened on the device or
  a neighbour from its start until ten minutes after its end, and what was watching; with none
  it says "Quiet", and where self-healing is off, "Not watched". A row whose
  batch is still committing has none yet, and an onboarding's holds its
  record alone. A step that read the device through the read engine (a verify's reads, a Tier 2
  command's before-read) also offers **Open the <step> step's last read**, which opens that
  read's stored, masked answer on its run page, one press from the record;
- for an approved **plan**'s run (an incident's plan, or one the assistant's answer proposed),
  one row naming every device its steps act on, on each of those devices' own History tabs too,
  beside each step's own record. **Open the card** opens an incident's plan on its incident and
  any other on its own page. A plan the AI proposed is by "the AI, requested by" the person who
  asked "· approved by" the person who pressed Approve, who is the one accountable; its AI call
  is in the record. Its intent change's and its deploy's own rows say the same, and name the
  plan's run they were a step of;
- for a **self-healing** row, a line its decision ended (would have put it back, a proposal,
  can't fix) leads with its incident's own title, in plain words ("edge-b: static route added
  outside Mercury"), the configuration line in its detail; and **Open the incident** opens its
  incident's own page, beside
  **Open the card** when it has one; a decision that ran nothing has its page too
  ([An incident's page](incident));
- **Open (device)'s History** for each device the record names. A device's own History tab
  shows the AI calls about that device.

The Fleet snapshots tab works the same way, with each fleet snapshot's reasons under its line.

Filters:

- **Device:** that device's records only; the fleet's own records drop out. When the name
  belonged to a device that was retired and a new device has been onboarded under it, the
  records start at the retirement: its row says the earlier records are the retired device's,
  and History of every device still holds them. A device's History tab reads the same way.
- **Person.**
- **Kind,** in four groups:
  - **The repository:** saved configs, intent, commits (saved config, intent and profile together) and
    measured-unchanged saves.
  - **What ran on a device:** deploys and restores, rotations, persists, privileged commands
    (Tier 2), reloads, onboarding and adopt, runs cut off midway, and authorised retries.
  - **What happened to a device:** restarts, planned windows, and endpoints seen and moved
    (below).
  - **Decisions and records:** approvals, acknowledgements, break-glass exports, credential
    profiles, expected islands, Topology layouts, saved views, reveals, SSH host keys,
    fleet snapshot decisions, app updates, a device's role edited on the host (from and to,
    with the reason given), NetBox imports and removals, Grafana writes (each
    silence Mercury set, moved or expired in Grafana, for whom, with Grafana's answer; one
    Grafana refused is drawn in red; and each re-measure of the heartbeat windows, written from
    the heartbeat check's row on Needs attention, who wrote it and each of the network's
    devices' windows), alert rule changes in Grafana (below), Show commands runs, and page
    stalls (live updates): each time a page showed its "may be out of date" note, the page
    recorded itself: its address and tab, what the note said, its live connection's state,
    session, reconnect attempts, last error and the last update and heartbeat it heard, and
    Mercury's own view of that connection (whether it knew the session, and when it last sent
    a heartbeat and an update). Each is drawn in red; nothing is needed from you when one
    appears, it is the evidence a stall's cause is read from.
- **Since.**
- **Jump to:** a day; the timeline starts at its end (below).

**Endpoints seen and moved.** Each time {{product}} finds a host on a switch port for the
first time, or on a different one, it keeps a row: "web1 moved from edge1 GigabitEthernet1/0 to edge2
GigabitEthernet0/3". Open the row for its MAC, its IPv4 and IPv6 addresses, the VLAN, and when
it was first and last seen at the place it left. When a switch leaves the network, the hosts
last seen on it keep a row too, so where a host was still answers after a retirement. A network
of many hosts makes many of these, so the Timeline leaves them out until you choose this kind;
a device's own History tab does the same. A host that changes VLAN on the same port makes no
row, and neither does one that changes address. The read is on a schedule
(`endpoint_read_interval_minutes`), so a host that moved twice between two reads shows one
move. Rows are kept `endpoint_history_retention_days` days (90 by default), then move to the
network's S3/MinIO archive; with no archive they stay, and where a host is now always stays.
To find one host, type its name, address or MAC in the top bar's
[search](getting-started#search).

**Alert rule changes in Grafana.** A change to an alert rule made in Grafana itself (its
editor, its API or its provisioning files) is a row of its own: "Alert rule changed in
Grafana: Device unreachable (SNMP), version 12 → 13: threshold C: below 1 → below 2". Mercury
reads every rule's definition each minute and compares it with the last one it recorded: a rule
added, removed, or whose version or definition moved is one row, with what changed in short
(the query, the threshold or condition, the pending period, labels, annotations, paused),
never the whole rule. **Who** is the account Grafana says last saved the rule (a login, a
service account, or its file provisioning); where Grafana names no one, the row says
"Grafana does not say". The row's time is when Grafana saved it; open the row for when
Mercury saw it, both versions, both hashes and where it was read. The first time Mercury reads
a Grafana's rules it records each at its version as one row, "Alert rules first recorded",
which is not a change. Saves that changed nothing a rule evaluates (its version moved, its
definition hash did not), found in one read and saved by one account, are one row, "Grafana
re-saved 27 rules: no change to what they evaluate", each rule listed when it is opened; a
save whose definition moved always stands alone. A rule generated per device (a heartbeat
rule, carrying a `device` label) shows on that device's History too; any other rule's change shows on the network's
History only, because a query that mentions a device is not an exact claim about which device
it is. A read of Grafana that failed, or whose rules came back incomplete, records nothing.
Rows appear when the page next loads.

A row's **who** is a verified person's display name (the name set for them in Settings ›
Access and identity, else the part of their identity before the "@"), or, for a
host command, the host login labelled "host login, not a verified identity". The **Person**
filter lists the same names. Opened, a row's "By" names the person the same way, and **The
identity as recorded** under it, closed until you open it, holds the identity the record keeps;
every other line, a self-healing record's steps under **Details for the record** among them,
names a person by display name. Every row of one heal (its self-healing row, its deploy
receipt, and the commits it made: the saved config it recorded, or the measurement when the saved config
was unchanged) reads one attribution, **Mercury's self-healing · policy set by <name>**; an
approved proposal ran as the person who approved it, so its rows name that person. A deploy of
part of intent is named by what it sent:
**Monitoring profile applied**, **IP SLA probes sent** or **Monitoring templates deployed**,
never "Deployed". A withdrawn approval names what withdrew it and why.

**Every kind** and **Commits only** are one click away in the Kind menu. Beside each kind, the
menu says how many rows of it the time range holds, before the person and kind filters. **12+**
means at least 12: History read only a record's newest rows for this page, and the record holds
older ones that may fall inside the range, so the true number may be higher. A kind with no number was not read for this
view: a kind shown only when chosen, or a kind other than the ones chosen. Hover a number to
read which it is.

Under the filters, the
kinds most often looked for are one click away too: **All**, **Saved configs**, **Intent**, **Deploys
and restores**, **Measured, unchanged** and **Restarts**, each keeping your device, person and
time filters. A kind is chosen before the list is cut to its newest records, so a device's last
saved config is found under **Saved configs** however many saves came after it. A kind the tool does not
know (a mistyped link) is not applied, and the list says so above its rows ("Not applied: the
kind filter 'goldn' is not a kind History records") and draws every kind; a device or person
that is not a name is said the same way. Each filter is part of the page's
address, so a view is a link you can share. A record store that could not be read is said
above the list.

**Load more and Jump to.** The timeline shows 50 records at a time, newest first, and says how
many it read ("Showing the newest 50 of 316 read"). **Load more**, under the last record, reads
the next 50 older than it and draws them in place under it; it shows "Loading…" until they
arrive. It asks for the records older than the last one shown, by its time and its id, never
by a page number, so records that arrive while you read do not shift what comes next. Every
filter applies to the records it reads, and the page's address takes the place it reached
(`before=<time>~<id>`): Back returns to the place before, and a link you share opens at the
same place, with **Back to the newest** above the records. **Jump to**, beside Since, starts
the timeline at the end of a chosen day (`on=YYYY-MM-DD`), with every other filter; Load more
then reads back from there. The day is yours: it runs from midnight to midnight in your time
zone, the one every time on the page is drawn in, so the first records are the ones the page
dates that day. A link you share opens at the same day in its reader's own time zone. When nothing older is left, the list says "No older
record than these." Most records are read from the place itself, so any depth costs the same.
A few stores can only give their newest records (deploy and restore receipts, app updates,
Show commands runs, Tier 2 runs and console runs): Mercury reads more of them when a page
needs it, up to 3,200 records a store, and a page further back than that says, under the
records, which store it could not reach ("Load more does not reach further back in …"), never
drawing it as nothing having happened.

**One AI call.** Explain's answer ("This call in History") and Ask in words' filled notice
("this call in History") link to the call's own row, `?call=<id>`: that one call, opened,
however old, with **Every AI call** and **Every record** beside it.

**From an AI call to the device, both ways.** A change drafted in words and committed (Change
it in words) is an intent change whose row links **Open the AI call that drafted it**; the
call's row says it was committed. A deploy's row says how its verify ended, beside the lines
it sent: verified, NOT verified (marked on the row and drawn red, each cause under Details), or
verify not run and why; a run that sent nothing has no verify to say. A deploy's row names the
intent it deployed and links **Open
the intent change it deployed**, and an intent change's row links **Open its deploys**. Both
open `?commit=<sha>`: that commit's row and every deploy that sent it, among the newest rows
of each record, said as such. A deploy recorded before Mercury recorded this says "not
recorded", and a restore says it sent a saved config, not intent.

A network with no repository yet says so once above the list ("No repository yet: the network's
first commit makes it"), naming the records the repository will hold (the saved config and intent
histories, the measured saves, the other commits, the fleet snapshot decisions), never "could not be
read"; a repository git cannot read keeps each of those as could not be read, with git's own
error. A commit whose record is known to be wrong says so in its row.

**A saved config that departs from intent is marked.** A saved config row whose commit recorded the device
departing from its intent says so beside its title, from the commit's own `Intent-Match:`
line: "captured, differs from intent (1 line in intent not on the device, 1 line on the device
not in intent)" for a Save running config, Save or Save all configs ("recorded, …" for any other save). When the
capture took in a change no rule explains, the mark says how the device's own log says it was
changed, kept with the capture: "captured, differs from intent (…); changed out-of-band, by
console per SYS-5-CONFIG_I". On History, a commit of several
devices names each one it marks. The opened row holds both lines whole (**Intent-Match** and
**Out-of-band**, the log line masked). See [Drift](drift#out-of-band).

**Only this network's records.** Some records are kept once for every network and name a device
but no network: rotations and persists, acknowledgements, older reveals and planned windows
declared with no network. The timeline draws one of those only when its device is one of this
network's, so a network with no devices draws none of them, never another network's. When the
network's inventory cannot be read, the page says so above the list and draws none of them,
since which are this network's cannot be told.

**Who changed it, and can it be trusted.** Under the filters, one line counts the commits in the
window the filters draw by how their person was identified: signed in through the access proxy
(verified), signed in with the installation's local account (a sign-in too, never counted as
not verified), by the policy a verified person confirmed, a host login, not verified, or made
before the tool recorded how. For example,
"41 of 52 commits in this window carry a verified identity", with a badge for each other kind.
When a filter narrows the window, the line says which ("shown (person: alex)"). A window with no
commit says so rather than "0 of 0". **Show only these** keeps your filters and lists just the
commits not verified; **Show every identity** undoes it. Each commit's own row says how its
person was identified when it was not a verified sign-in.

## What AI cost {#ai-cost}

With only **AI calls** chosen under Kind, **What it cost, by feature, by who asked and by day**
stands above the list, closed. Open it to read the record of AI calls:

- **the total**, and how many calls it paid for;
- **By feature:** each AI feature by the name its control or its setting carries, the dearest
  first;
- **By who asked:** each person, each background feature ("by itself"), and every evaluation run
  together;
- **By day:** the days with a call, the newest first, in your time zone; the days without one
  are counted in a line under them.

**Last 7 days** and **Last 30 days** choose the range, today included. The network's own name and
**Every network** choose whose calls. The bars compare the rows of one table with its largest.
A table names 20 rows at most and says how many more there are; [Export](#export) has every call.
The figures count evaluation runs too, which the list below leaves out until asked for, and they
count a press that joined a call already running as no call, because it cost nothing. They read
again when an AI call is recorded while the fold is open. If the record cannot be read, the fold
says what was spent is unknown, never $0. What a background feature was estimated to cost,
beside what it does cost, is in [the spend panel](getting-started#ai-spend).

## What the answers lacked {#ai-gaps}

An AI answer may say what context it lacked: an interface's state, a device's neighbours, where
an endpoint is, or a route. Mercury looks each one up once, in what it already holds, and asks
the model once more with what it found; History draws that second call as the first one's
follow-up, with the two calls' cost together. With only **AI calls** chosen under Kind, **What
the answers lacked, by kind** stands under What it cost, closed. Open it to read:

- **how many answers** asked for more context in the range;
- **By kind:** each kind of context, how many times it was asked for, found and not found. Not
  found means Mercury holds no such read (routes are not collected yet) or the thing asked about
  is not in it. A need of a kind Mercury does not look up is counted under the table as refused;
- **The newest rounds:** the five newest, each with its time, feature and what it lacked. The
  time opens that call on its own, with its follow-up.

A kind asked for often and seldom found is context worth collecting or giving the feature. The
range and the network are chosen as in What it cost, and a round counts in the range and the
network of the call it followed. If the record cannot be read, the fold says so; it never says
nothing was lacking.

## Reveal a version {#reveal}

A saved config row (on a device's History tab, or on History when the commit is one device's) offers
**Reveal <device>'s version…**: the device's saved config at that commit, unmasked, drawn under the
row. **Show the change** is masked, like every screen; a reveal is the one place secrets are
drawn in the clear. It asks why you need to see it (at least three words and eight
characters, as every reveal's reason), needs a verified person, and is recorded in the reveal
record (who, when, which device and which commit, and your reason, masked) before the text is
drawn; a refusal (no person, no reason) draws nothing, and so
does a reveal the record could not take: nothing is ever shown unrecorded.

## Reveals on the Timeline {#reveals}

Every reveal the reveal record holds is one row on the Timeline under **Reveals** (in Decisions
and records), and on the device's History tab: a saved config version, a saved config diff, a pending
device's bootstrap config (to a person, or served to the device over TFTP), and a log line.
Each says who, when and which object (the device and the commit, the line's stream and time),
and the reason where the reveal asked for one (a log line's); how the person was identified is
under the row. **The value is never drawn**: the record holds what was looked at, never what was
seen. A reveal recorded before reveals named their network is drawn by its device's name, and
says so. The break-glass export is its own row, under Break-glass exports. The Timeline redraws
when a log line or a bootstrap config is revealed; a saved config version, revealed in place inside
the Timeline, is listed the next time it is drawn, so the redraw does not take away the version
you are reading.

A live update of the Timeline keeps what you were doing: only the rows that changed are
redrawn, so the rows you opened, a change or a version you loaded into a row, the rows Load more
added and your place on the page all stay. New records that would arrive above where you are
reading wait behind **N new, show them** at the top of the window instead of pushing the page
down; pressing it draws them and takes you to them. A new day's heading waits with them (it is
not counted as one), so records arriving after midnight move nothing either. The control under your pointer (a dry-run
record's **Right**, say) and its row stay exactly where they are while you point at it, and a new
record that would arrive above it waits behind **N new, show them** even when it would land
inside the window, so a press lands on what you aimed at; a control the update turns off is
drawn off at once, even under your pointer, as there is then no press to land. A dry-run record decided again later
(self-healing judged its incident again) still carries its **Right** and **Wrong…** for the dry
run, which Needs attention asks you to mark.

## Query {#query}

Ask the network's history, starting from a question. The tab says first **what the history
holds**: how many days of metrics are kept at full detail and whether a long-term store answers
past them (both from this network's settings), and how long logs are kept and when the log
store began (the logs reader's own count). Then the **ready-made questions**, each opening its
answer: **Syslog by device** opens the network's syslog by device (see [Logs](logs));
**Interface errors and discards over time** opens a chart of discards per second, for every
device or, choosing one, by its interfaces, over 24 hours to a year. It is asked of the
network's Grafana the way a Monitoring panel is, from the store that keeps the range: a range
past the days the live store keeps is refused, naming the setting, unless a long-term store is
set. Its own query is shown under the chart; the device, the interface and the range are in
the address, so Copy the link carries the question. The page draws at once and asks Grafana
nothing itself: with a device chosen, its **Interface** choices say "listing its
interfaces…" (the one chosen kept) until Grafana has named the interfaces the device's series
carry, and say why when it cannot. Hover the chart to read it, as in
Grafana: the time under the pointer, then each series with a value there, largest first, in
the chart's unit (every Monitoring panel's chart reads out the same way). **CPU and memory trend** is asked the same
way, per device: each device's CPU (its 5-minute busy) and its memory (the Processor pool's
used share) as two lines on one percent axis; memory is drawn only where the device's scrape
carries a memory pool, and the page says so under the chart. **Routing neighbour changes**
draws each device's established neighbours over time, per protocol (OSPF and OSPFv3
neighbours in state full, BGP peers established): a dip is a neighbour going down, its return
the neighbour coming back, and a neighbour down and back between two reads (60 s) is not seen.
Needs attention lists such a drop all the same when the device logged it going down outside any
planned restart or deploy: one row per adjacency, clearing a day after its last drop, or
acknowledged while its daily count stays within its measured band.
**Restarts** draws each fall of a device's uptime counter in the step it fell in, and under the
chart **Mercury's restart record** for the range: each restart, planned or not (judged against
the planned windows recorded), its window and the device's own reason, and the day the record
began. A fall the chart shows with no row in the record is one Mercury did not record.
**Telemetry rates** draws the telemetry series each device's stream holds (IOS-XE model-driven
telemetry), by YANG model for one device: a device that stops streaming falls to nothing.

**Your own query.** Under each metrics answer, **The query (PromQL), editable** holds the
question's own query: change it and press **Run**, and the chart draws yours, from the same
store and over the same range. The title is marked **edited**, the question's own query is
shown beside yours, and **Back to the question's own query** returns to it. Your query is in
the address, so Copy the link carries it. **Ask your own (PromQL or LogQL)…**, under the
questions, opens the metrics builder ([below](#ask-metrics)); **Code** on its Mode switch is
this page with no question, where you choose the language, write the query and Run it.
PromQL is drawn by the chart (at most 4 expressions, one a line, each its own series), asked
only of a Prometheus data source through Grafana's query endpoint. A LogQL query is asked of
the network's Loki over at most 30 days (Loki answers at most 30 days 1 hour at a time),
through its query endpoints only, waiting at most 1 min 5 s (Loki's default query timeout
and 5 s), once the page has drawn ("Asking Loki: your query's answer is drawn here" until it
answers): a log
query draws its newest 200 lines; a metric query (`count_over_time`, `rate`, `sum by …`) draws
its series on the same chart as a metrics answer, the 20 largest, a point every 5 minutes at
24 h and every hour at 7 or 30 days. Every line and label is masked like every other log line
Mercury shows, and the bounds are said under the answer. A refusal names the bound and what
passed it. A query is at most 2000 characters of printable ASCII. These are reads: nothing is
written, and nothing reaches a device. Its **Source** and **Mode** switches open the builders
described below: the metrics builder (Metrics, Builder) and the logs builder (Logs, Builder).
A PromQL query in the metrics builder's own shape (one the builder could have formed: a
metric, its label matchers, and the builder's operations, top and windows) is read back:
**Builder** opens the metrics builder with that query's choices and the range, where the
builder offers it, and asks it, so you can go on choosing from where the code left off. It is
read back only when the builder, reading those choices, forms the same query byte for byte.
Any other query (a LogQL query, a Grafana variable, a window or operation the builder does
not offer) is not: the box says **The builder can't read this back** and why, and Builder
opens the builder afresh. Reading back asks Prometheus nothing.

**Saved views.** **Save this view…**, beside Copy the link on any answer (Syslog by device
included), asks a title (at most 80 characters) in a box that opens over the page beside it,
so nothing on the page moves, and saves the question as you asked it (the question, its device and
interface, its range, your own query) for everyone on this network, with your name and the
time. The Query tab lists them under **Saved by your team**, pinned first, then the newest:
each opens its question as saved. **Pin** brings a view to the front for everyone and
**Unpin** returns it; **Remove…** asks first (**Remove** removes it, **Keep** leaves it), and
removes only the saved link: the history it asks is untouched. A network keeps at most 100. Each save, pin and removal is listed on the
Timeline under **Saved views**. If the saved views' file cannot be read, the tab says so and
nothing can be saved until it is repaired, so no one's views are written over. The sidebar's Logs is the live tail
([Logs](logs)); Syslog by device's "Open these lines on Logs" opens it filtered.

## Ask your own: the logs builder {#ask-logs}

Ask a question of the network's logs by choosing, not by writing LogQL. **Source** switches
between Metrics and Logs and **Mode** between Builder and Code (Code is the box where a query is
written by hand; **Edit as code** hands it the query the builder formed). Each choice is in the
address, so **Copy the link** carries the whole question, and **Save this view…** saves it for
the network like any other view. A link or a saved view that carries the answer opens with the
builder drawn at once and **Asking Loki…** where the answer goes, **Ask** busy, until Loki
answers; the page itself never waits on Loki.

The rows run in the order a question depends on them: the scope first (**Range**, then
**Kind**, then **Devices**), then the choices read over that scope (**Severity**,
**Mnemonic**, **Text**, **Show**). Changing the range or a kind draws the lists below it
again, from what Mercury's background read of Loki's labels and bounds (every 5 minutes, for
1 hour, 24 hours, 7 days and 30 days: the smallest that covers the range, said with when it was
read), so a choice never waits on Loki; only **Ask** asks it. A choice the new scope no longer
holds (a kind, a device or a mnemonic) is kept, its
chip still on and in the address, and marked **not seen in this range**; it is never dropped
without a word, so choosing the old range again brings it back.

- **Ask in words**, at the top of both builders, fills the choices from a question as you
  would say it, through one recorded AI call (see [Ask in words](ask-in-words)). It carries
  the **AI** mark; when hosted AI cannot answer it is disabled with the reason under it, and
  everything below it works as ever (see [The AI mark](installation-settings#ai-mark)).
  When it does not fill the builder (it is refused, it asks a question back, or
  Mercury answers itself), the builder still holds what it held before your words: it is
  marked **Left from your previous question** (or, if nothing was chosen, as the builder's
  defaults), the query box is outlined, and **Ask** is off. **Keep these choices** turns Ask
  back on for the choices as they are; changing any choice does too.
- **Start from** sets every choice at once to a common question: interfaces going down, OSPF
  adjacency changes, configuration changes and who made them, errors and worse.
- **Range** (its choices and bounds are described after the query, below) comes first because
  every list under it is read over it.
- **Kind** offers the values of Loki's `job` label over the range: whatever the network's log
  store holds, read from Loki, never assumed. Choose one or more, or every job.
- **Devices** offers the devices Loki holds lines from in the range, of the kinds chosen (**+ device**), the network's
  roles (**by role**), or **all**. Where Loki's `device` label covers the whole range a device is
  matched by it; a range starting before the label's first line matches each device by its own
  name before the line's timestamp, which reads the older lines too, and the row says which.
- **Severity at or worse than** keeps lines of that severity or worse: by Loki's `severity`
  label where it covers the range, else by the digit in each line's mnemonic (`%LINK-3-UPDOWN`
  is 3). A line with no severity, a trap, is left out once a severity is chosen.
- **Mnemonic** offers the mnemonics Mercury's logs reader counted for the chosen devices over
  the range, the most frequent first; **+ more** lists the rest.
- **Text contains** and **excludes** keep or leave out lines holding the text, exactly as typed.
  Loki compares text case by case, so "down" does not find "Down" or "DOWN". Tick **any case**
  beside **contains** to keep the lines holding the text in any case (the query becomes
  `|~ "(?i)…"`, the text written so that each character matches only itself). It is off until
  you tick it; **Ask in words** ticks it whenever it fills a text, so the same question finds
  the same lines however the answer happened to case the word. **excludes** is always exact.
- **Show** draws the **Lines**, newest first, or **Counts over time**: the matching lines
  counted in each window (a minute to a day), one series per device, mnemonic or any label
  Loki holds, drawn on the same chart as a metrics answer. Click a point to name its window and
  open **Show these lines**: the Lines view for that series in that window.

**The query** is drawn as it forms, the last choice marked, with a sentence saying what that
part does and what the whole query reads. Every value you choose reaches Loki inside one quoted
string, escaped, so a quote, a backslash or a line break in it can never become part of the
query's own structure; a label name, which cannot be quoted, must be one Loki holds. Mercury's
heartbeat lines are always left out.

**These filters cannot match together** appears above the query when no line could ever
match the choices: a mnemonic chosen while **Text contains** names a different mnemonic (a
line carries one), a severity every chosen mnemonic is milder than (the digit in its name),
or excluded text that every matching line holds. It says which, and its first button drops
the leftover (the choice you made earlier, usually one a Start-from chip or Ask in words
set), the second the other one. It is a warning: Ask still runs.

**Range** is 1 h, 24 h, 7 days, 30 days, or **From… to…**: the last so many minutes, hours or
days, or two times in UTC, your local time shown beside each; **Apply** or **Cancel**. The **Bounds**
under it are Loki's own, read from its configuration (the longest span one ask can cover, how
long an ask may take, the most lines and series an ask returns, how long lines are kept) and
Mercury's (200 lines a page, at most 1,000 windows a series, the 20 series with the most lines
drawn).

**Ask** sends the query; the button says **Asking Loki…** until the answer is drawn below it,
and changing any choice afterwards removes the answer, since it no longer matches the query.
The answer is one of: the counts (the chart, then each series' lines in the range, its most in
one window and its last window with a line); the lines (time received, device, severity, kind,
the line masked like every log line Mercury shows, each masked value marked; 200 a page,
**Older ›** for the next and **‹ Newest** back to the first; a line with a masked value offers
**Reveal…**, below);
**Refused**, naming the bound and the range or count that passed it, with the choice that fits;
**Couldn't load**, naming what Loki answered or how long it was waited for, when the live tail
last read Loki well, with **Ask again** (nothing is drawn from an earlier answer);
or **No lines in range**, saying how many lines the same jobs and devices sent in the range and
whether the range is inside what Loki keeps, so an empty answer is not mistaken for a gap, with
**Drop the text filter** when a text filter is set. A
line's time is when the collector received it, never the device's clock.

**Counts over time** are drawn over the windows they count: Loki's count at a time covers the
window that ends then, so each step is drawn from the window's start to its end (a line
received on 22 Oct at 13:00, counted per day, is drawn over 22 Oct, never 23 Oct). The
answer's title spans the whole windows inside the range, and a window that crosses midnight
names both dates. Hovering the chart names the window under the pointer.

**One time zone per view.** Every time in an answer (its title, when it was read, the legend's
windows, the Lines view's times) and the builder's read times are in the time zone kept for
you, as on every screen, the zone named beside the first; hover a time for the same instant
in UTC. A span names both dates, and a read that may be a year old keeps its year. The
chart's axis and hover are in the same zone, kept for you; until one is kept (your first
visit keeps your browser's), they are in your browser's. **From… to…** is typed in UTC,
your local time shown beside each. These are reads:
nothing is written, and nothing reaches a device. **Edit as code** from Counts over time opens
Code mode with the count query, drawn there on the same chart.

**Reveal…** on a line asks why you need to see it (at least three words), then reads that one
line from Loki again and draws it unmasked under its masked form, to you only: a verified
person, never a service. Who, when, which line (its stream and time) and the reason are
recorded first and listed on the Timeline under **Reveals**; the value never is.
How it works: [Reveal a log line](reveal-log-line).

## Ask your own: the metrics builder {#ask-metrics}

Ask a question of the network's metrics by choosing, not by writing PromQL. It shares the logs
builder's head (**Source**, **Mode**), its range, its query box and its actions; **Edit as code**
hands the PromQL formed to Code mode. The network's **Saved queries** are listed beside it, each
one click from its answer. The page draws at once, saying it is reading the network's metrics
from Prometheus, and the builder appears in that place once Prometheus has answered.

As on the logs builder, the scope comes first: **Range** is the row after **Start from**,
before **What**, **Devices** and **Interfaces**, since the metrics and their labels are read
over it. A metric, device or interface chosen that the new range no longer holds is kept in
the address, its chip still on, and marked **not seen in this range**; a metric Prometheus
holds nothing of over the range forms no query, and **Ask** says so. When **Ask in words**
does not fill the builder, it is marked **Left from your previous question** and Ask is off
until **Keep these choices** or a change, as on the logs builder. Times are in your browser's
time zone, named, with UTC on hover. Each point of the chart is drawn at the instant it was
read for: a rate or an increase over a window covers the window that ends there, and the line
joins those instants; nothing is held over the window after it.

- **Start from** sets every choice at once to a common question: errors per interface (the top
  5), CPU per device over 7 days, BGP sessions not established, bytes in per role. A question
  whose metric Prometheus does not hold is drawn but is not a link.
- **What** searches the metric names Prometheus holds over the range, and their help text, and
  lists the matches, each with its type (counter, gauge) and its unit where one is known. The
  names, help and types are Prometheus's own, never a list Mercury keeps.
- **Devices** offers the values of the `device` label the chosen metric carries (**+ device**),
  its `role` label's values (**by role**), or **all**. **Interfaces** offers the IF-MIB interface
  names it carries (`ifDescr`, else `ifName`); a metric with no such label has no Interfaces row.
- **Filters** keep or leave out series by any label the metric carries: **+ filter** opens the
  editor, a label, how it matches (= is exactly, != is not, =~ matches a pattern, !~ does not; a
  pattern is RE2, anchored at both ends) and a value, with the values the label holds offered
  and how many series the filter would keep or leave out.
- **Operations** apply in order. A counter (Prometheus's metadata says so) always starts with a
  **rate per second** or an **increase** over a window, never its raw value. A gauge (a level or
  a state, such as an interface's status: 1 up, 2 down) may start with **changes**: how many
  times its value changed in the window before each point, never by how much (PromQL's
  `changes()`). Its window is offered up to 90 days, and it starts at the range's own length
  (24 h is 1 day), so the answer is the count over the whole range: "interface status
  changes on one device today" is `changes(ifOperStatus{device="…"}[1d])` over 24 h. A
  window the range's own length (a rate's or an increase's too, 1 h over 1 h) is asked once,
  at the range's end, and answered as one number a series; a shorter window draws a line of
  counts over the range. It is
  refused on a counter, whose value rises at nearly every scrape, and anywhere but first; a
  metric Prometheus gives no type is offered both. **+ operation** adds
  × 8 (bytes to bits, for a metric counted in bytes), per minute (× 60, after a rate), a group
  (sum, avg, min, max or count, by a label the series still carry), or a comparison that keeps
  only the values equal to, not equal to, above or below a number. The unit follows the chain:
  bytes, × 8 is bits, a rate is per second, changes are counted per window.
- **Top** keeps the 5 or 10 highest series at each step (`topk`); over a range, more than that
  many series can appear.

**The query** is drawn as it forms, the last choice marked, with a sentence saying what that
part does and what the whole query reads. Every value you choose reaches Prometheus inside one
quoted string, escaped, so a quote, a backslash or a line break in it can never become part of
the query's own structure; several values are matched as exact names; a metric or label name,
which cannot be quoted, must be one Prometheus holds.

**Range** is 1 h, 24 h, 7 days, 30 days, 90 days, or **From… to…** (the last so many minutes,
hours or days, or two times in UTC, your local time beside each). The step widens with the
range so that a series is at most 1,000 points (15 s at 1 h to 3 h at 90 days). The limits in
From… to… are Prometheus's own, read from its flags (how long it keeps, how long one ask may
run, how many samples one ask may load), the long-term store Code mode reads past what
Prometheus keeps, Mercury's (1,000 points a series, 200 series an answer, the 20 highest drawn)
and Loki's for the logs builder.

**Ask** sends the query; the button says **Asking Prometheus…** until the answer is drawn, and
changing any choice afterwards removes the answer. The answer is one of: the chart, with each
series' value now and its highest and lowest in the range (past 20 series, the 20 highest are
drawn and the rest counted); for a window the range's own length, a table of one number a
series over the whole range, highest first, with no chart; **Refused**, naming the bound and
what passed it, with the choice that fits: a rate's or a count of changes' window shorter than
two scrapes of the metric's slowest job, more samples than Prometheus loads in one ask (first
**Ask as one number per device**, the same count over the whole range asked once, where the
window can be the range's length, then **Narrow to the last 24 h**), more than 200 series; **Couldn't load**, naming what
Prometheus answered (its own words for a query it refused) or how long it was waited for, and
what its probe last found, with **Ask again**; or **No data in range**, saying whether the
range is inside what Prometheus keeps, so no samples is not mistaken for a zero. These are
reads: nothing is written, and nothing reaches a device.

## Fleet snapshots {#baselines}

Every fleet snapshot: when it was taken, what its commit recorded it earned, and whether it can be
re-applied without changing a credential a device holds now (a fleet snapshot older than a
rotation cannot). A withdrawn fleet snapshot is drawn with why. The judgement is made in the
background whenever a commit or a tag moves.

**Re-apply…** on a fleet snapshot's row opens its re-apply, which draws at once and plans once it has
drawn ("Planning the re-apply…"): every device the fleet snapshot holds, with
the counts first (will be restored, needs a stated reason, blocked, already as the fleet snapshot
holds it, and the devices it predates, left as they are), each device's program and checks
one level down. A device whose program needs a stated reason (a dangerous line, a secret
added back) is not part of the batch: its link,
**Restore <device> to <fleet snapshot> on its own page…**, opens that device's Restore at that
fleet snapshot, where each line is given its reason.
One confirm, **Re-apply to N device(s)** (it needs a verified person, and is drawn disabled
with the reason otherwise), restores the rest, one device at a time, each
verified and rolled back alone, its configuration and its intent from the fleet snapshot; the batch
is drawn below as it runs. Like every restore it is merge-only: a line the device gained since
the fleet snapshot is not removed. See [Restore and re-apply a fleet snapshot](restore).

## Export {#export}

Two logs of what History already records, downloaded for a report, each as **Download CSV**
or **Download JSON**. Choose the **Network** (one, or **Every network**) and the whole UTC
days **From** and **To** (the last 7 days by default, at most 31), then **Show**. A longer
range, a From after its To, or a network no one has is said in place of the logs, and nothing
is read.

- **AI calls and cost:** every AI call in the range, one row each: when, the feature, what
  started it (a person's press with who, a background job with its job, an evaluation with
  its run), the model, the prompt and its version, the tokens in and out, the cache's write
  and read, the dollars, the latency, the verdict and what it means (ok, refused by
  validation, refused at a cap, refused by a gate, failed, or a press that joined another's
  call), and the call's History link. Then a total per UTC day and per feature. The line
  under the heading counts the range: calls, dollars, and each kind of refusal. One
  network's log holds the calls that name it, a person's, a background job's or an
  evaluation's, sent or refused. A call that names no network (the installation's own, such
  as the connection check, or one recorded before 2026-11-10) is counted under the line and
  listed in **Every network**'s log.
- **False positives and failures:** each SDN detection dismissed, with its reason and who;
  each AI classification the check refused; each response AUTO decided on and could not
  send, a protected-flow refusal named as one; each flow change, policy, response or
  re-apply of a verified person's that the protected set refused, counted with AUTO's under
  protected-flow refusals, each row saying which it was; each flow operation whose Verify failed or
  whose request the controller refused, with what its rollback achieved; each evaluation call
  that found a threat in traffic no rule fired on; each planted issue each analysis in the
  range missed (Analyse this network's and Analyse with the trace tool's), linking that
  analysis's call; each detection a false-positive run (`nmas-sdn-false-positives`) found on
  traffic declared normal, with its rule, evidence and run; each analyst evaluation run
  (`nmas-sdn-b4-eval`) that missed its case's planted issue, kept a false-positive finding or
  answered a benign case as a threat, per technique, linking its call; each run of each
  classification case a recording (`nmas-sdn-cases`) missed, with the case file's
  expectation, what was got, the judge's misses and the run, linking its call where it made
  one; each run of each case the other AI tasks' recordings missed (`nmas-intent-cases`,
  `nmas-heal-cases`, `nmas-nl-cases` and `nmas-assistant-cases`), with its script, the case
  file's expectation and what was got, each cut to a line, the judge's misses and the run,
  linking its call where it made one; and each AI answer a person said was wrong, with its
  review. One row each, with its record's link. The line counts each kind, and names the
  most given dismissal reason. A recording made before the release that began keeping its
  script's misses is only in its own report, and the card and the file say so.

Both files open with the log, the range, the network, when they were made and who made them.
Amounts are the ledger's own cost per call, summed by UTC day from the rows read now, never
carried forward. Every text is masked as History masks what it draws. A file lists at most
10000 rows and says how many it left out; its totals count every row. A range with nothing
in it says so, and its files still download, saying none. A record that cannot be read is
said on the card and in the file, never a shorter log. The cards redraw when an AI call, an
SDN record or an answer said wrong is recorded; a refusal by the protected set is counted
when the tab is next opened. Nothing is written. See
[Activity › Export: the two logs](history-export).

