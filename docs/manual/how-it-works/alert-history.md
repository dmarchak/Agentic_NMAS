# Alert history: past alerts and their evidence

{{product}} keeps every state change of every Grafana alert: when it went pending, when it
fired, when it cleared, when it read no data or could not evaluate. **Monitoring › Alerts ›
History** lists the alerts that fired and cleared, each with its evidence pack when one was
kept, and **Build evidence** for one that has none. Every time here is **Grafana's**, never a
device's clock and never when {{product}} happened to read it. Nothing here asks or changes a
device.

![The alert history: after each read of Grafana's alerts, every transition it shows (pending, firing, resolved, no data, error), timed by Grafana, is recorded once in the alert history; Grafana's own state history is read in once by the backfill, the same transition never recorded twice; History groups them into past alerts by rule; Build evidence rebuilds a past alert's pack as of its time, each section marked captured, rebuilt or cannot be rebuilt, and keeps it frozen for Explain; past its network's retention a transition moves to the data lake.](diagrams/alert-history.svg)

## What is recorded, and when {#recorded}

After each read of Grafana's alerts (every 60 s), each alert the read shows pending, firing,
reading no data or not evaluating is recorded with its rule, its labels, the device they name
(by the rule's device label, else the polled address) and the time Grafana says that state
began. A resolve is recorded from the alert's normal state, at the time Grafana says it became
normal, when its last recorded state was not normal; the reader keeps alerts that resolved
within the last hour, so a missed read still sees a resolve.

A heartbeat or telemetry alert that fired on its device's silence, Grafana's **Alerting
(NoData)**, is recorded as firing, its state words kept: for such a rule no data is the fault
(see [When no data is the fault](alert-evidence#absence)). One recorded as no data before
{{product}} read it this way is read as firing too, its line never rewritten.

Each transition is recorded **once**: it is known by its rule, its labels, the state Grafana
named and the second it began, whoever records it. A second read, a second worker, and the
backfill below never add a second line for it.

## Grafana's past {#backfill}

What fired before {{product}} kept history is in Grafana's own state history. Under History's
summary, **Grafana's past** says, for each alert configuration, whether it was read in: not
yet, when and for whom it was, and its last line (how many transitions it recorded), or where
it stopped. While one was not read in, **Read Grafana's past in** starts the read as a job: it
first finds the oldest row Grafana holds and says how many days that is, then reads a day at a
time back to it, splitting any day that fills a page, and records each transition the same
way, so reading it again adds nothing. While it runs the part says its latest line and In
progress lists it; when it ends, History draws what it recorded. A move between two normal
states (a rule edited) is not a transition and is not kept. It reads only Grafana's
annotations: no device, Loki or Prometheus, and it builds no evidence pack. A second press
while a read runs is refused, naming who started it.

## History {#history}

An alert's end is **cleared**: the condition stopped, which says nothing about whether
anything fixed it. Nothing here fires now, so nothing here is red: a count of past firings is
neutral (red is only for an alert firing now, on **Firing**).

The summary comes first: how many alerts fired and cleared in the range, on how many devices,
how many have an evidence pack, and the counts of the rest (pending and never fired, read no
data, could not evaluate). Below it, where the transitions came from and how far back they go.
Filter by words (rule, device or label), by rule, by device, by time (the last 24 hours, 7 days,
30 days, 90 days or all), and **Fired** or **All**. Each rule is a closed group with its count
(a rule generated per device, such as a heartbeat, is one group); open it for its alerts, the
newest first, at most 100 drawn. A row names the device, when it fired and cleared and for how
long, and its pack. Open a row for every state it passed through, and its pack or Build
evidence. An alert whose clear Grafana did not record, and which the reader no longer holds,
says so.

The list is drawn again each time the alerts reader reads Grafana (about every minute), but
never under you: while a row you opened is open, the list waits, and the row says **Paused
while you work: newer data is waiting**, with **Show it now** (the newer list at once, your open
rows opened again). Close the rows, and the newer list is drawn by itself. While Build evidence
or Explain is being answered, the list waits for the answer and says so beside it. The same holds
on **Firing**, and on any list whose rows load when opened.

## Build evidence {#build}

A past alert with no pack offers **Build evidence**. It is busy on itself until the pack is
drawn in its place. With hosted AI allowed, Explain is beside the pack. It is recorded as the
person who pressed it.

1. `find`: the alert, from the alert history, and any pack already kept for it; one that is
   kept is drawn, never built again.
2. `rebuild`: its pack as of the alert's time (when it fired), its window from 15 minutes before
   the onset: the other alerts of its network in the window, each as it stood at the alert's
   time (see [Other alerts](alert-evidence#concurrent)); History up to then; the Intent check
   at the repository's commit current then (the saved config, intent, templates and profile all of
   that commit, read from a throwaway copy); the health figures of the alert's device and of
   every device within two hops of it in the network model **as it is now**; and its log
   lines over the window.
3. `mark`: each section marked (below), and the pack marked **rebuilt afterwards**.
4. `keep`: masked, hashed and kept in the evidence pack record: frozen, so every Explain of it
   reads the same pack.
5. `show`: the pack drawn in place of the button, with Explain.

A row whose kept pack is of an older schema than this release builds (kept before 27 Oct 2026)
opens on that pack, which offers **Build again**: the pack built again with this release's
evidence, kept beside the old one, which stays (see
[Build again](alert-evidence#rebuild)). The row then opens on the new pack.

## What each section says it is {#marks}

Every pack built since 26 Oct 2026 marks each section:

- **captured at the time:** read when the alert was found firing. Every section of a pack built
  by the reader, and the alert itself in a rebuilt pack (its transitions were recorded when they
  happened);
- **rebuilt afterwards:** built later from what keeps its past, saying from what (the other
  alerts from the alert history, cut at the alert's time; History less what it recorded after
  the alert's time; the Intent check at the commit then; Prometheus and Loki asked over the
  alert's window; the device's inventory row as it is now);
- **cannot be rebuilt:** what reads a store keeping only its latest value: the neighbours, the
  network as observed, and the endpoints attached around the device. They say so, and why; a
  later read is never put in their place.

**Which devices are around it is the network model as it is now.** The network as it was
observed then was not captured, so a rebuilt pack finds the devices within two hops of the
alert's device in {{product}}'s network model (the inventory and committed intent, read when
the pack is built) and reads their health figures over the alert's window. The health section
says so ("the network model as it is now ... may differ from then"), and so does the topology
Explain sends with the pack: it carries the same words (`as_now`), and its observed half says
"could not read", because nothing observed then was kept. A device added, removed or recabled
since the alert may make the two-hop set differ from the one at the time.

The marks are in the pack, and in what Explain sends, so a rebuilt or missing part is never
read as observed. A pack built before the marks says "parts not marked".

## Retention and the data lake {#retention}

Each network sets how many days the history keeps a transition (`alert_history_retention_days`,
90 by default; docs/SETTINGS.md), counted from Grafana's time. Once a day, a transition older
than the longest retention of the networks sharing its Grafana is copied, masked, to the
network's S3/MinIO archive (`alert-history/<network>/…`), recorded as moved, and left out of
History. With no archive configured nothing moves, and the reader's log says so. The moved lines
stay in the record itself: dropping them needs a rewrite the records stores do not have yet.

## Where it is kept {#kept}

In the alert history record (`alert_history.jsonl` in the data folder, one line per transition,
or the records database once moved: Settings › Installation › Connections, the Record stores
card). If the record cannot be read, nothing is recorded, and History says so rather than
showing a quiet network.
