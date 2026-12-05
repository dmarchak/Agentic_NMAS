# System health

Settings › System health answers one question: is {{product}} itself working? Home's list
leaves out the items about {{product}} itself, so it holds your network's. Home keeps one line,
**Mercury itself: N issues**, and that line links here.

## What it shows {#what-it-shows}

- **One sentence** counts the items about {{product}} itself, or says **Nothing about
  Mercury itself needs a person**.
- **The items**, drawn as Home's list draws its own: critical first, then warnings, then
  unknown, alike items grouped under one line. Each names what is wrong, its cause and its
  action, and has the same controls as on Home: **Run the check again**, **Acknowledge…** and
  the rest. They are about:
  - the background readers' own jobs, the updater and the running version;
  - the scheduled jobs and the host's own services;
  - the records store and log redaction;
  - CI and its verdicts on commits;
  - the integrations, Grafana's dashboards and notifications;
  - NetBox's inventory read.
- **What was checked**: every source, what it found, how old its value is, when it was last
  read and how many items it raised. A source whose last refresh failed says so, and shows its
  last good value.

A source that could not be read, a stale value and a host step a release owes stay on Home:
each of them can hide a problem with your network.

## Where it comes from {#where-from}

Home and this page draw the same value, which the background holds, so they never disagree.
The page never waits on a source, and it updates itself when a source is read again. The
sidebar's count leaves these items out, and so do Home's own counts. Home's line about
{{product}} itself turns red while one of them is critical.
