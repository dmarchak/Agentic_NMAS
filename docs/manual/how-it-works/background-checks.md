# Background checks: how the pages stay current

{{product}} reads every source a page draws (NetBox, Grafana, Loki, the scheduled workflows,
the devices' saved state, the credential health) in the background, each on its own schedule,
and keeps what it read with when it read it. A page draws what is held, at once, and says how
old each value is; it never waits on a source, and there is no refresh button. What a page
shows is for reading only: the heal, a deploy and every check made before acting read live.

![Background checks: each source has a reader on its own schedule, about every 20 seconds while a page of its network is open or it has a row and about every 2 minutes otherwise; it reads the service and keeps the value with its age; an operation that can move a row has the readers its change touches read again about 2 seconds after it, once however many steps it announces; a service not answering is tried again after 15 seconds, doubling to 5 minutes, and within its start grace is drawn as waiting; pages draw the held value at once and update themselves as reads land; Run the check again runs one check now, as its schedule runs it; the heal, deploys and checks before acting read live.](diagrams/background-checks.svg)

## Each source's schedule {#schedule}

A source is read about every 20 seconds while someone has a page of its network open, or while
it has a Needs attention row; about every 2 minutes otherwise. Some checks read less often by
design (the scheduled workflows, NetBox's stored credentials, the credential health read every
half hour or hour), and a few only when something they read changes (Templates behind the
shipped version, after a commit to the network's repository). Each value keeps the time it was
read, and **What was checked** on Needs attention shows it in its **Checked** column; a value
older than its source promised is a row of its own ("… has not been read within its promise").

## After an operation {#after-an-operation}

Anything {{product}} does that can move a row (a deploy, a heal, an approval decided, a Save
all configs, a NetBox import, a rotation) announces what it changed. Each background check whose
answer that change moves runs once about 2 seconds after the first announcement, however many
steps the operation announces, so a fix made through {{product}} clears its row within seconds,
or the row stays with its new reading's age. An acknowledgement takes its row off at once, on
every open page.

## When a service is not answering {#not-answering}

A read that fails because its service does not answer at all (the connection refused, reset, or
timed out before any answer) is tried again after 15 seconds, doubling to 5 minutes or the
check's own interval, whichever is shorter, until a read succeeds; the check says when its next
try is. A service that answers with an error is a failure, said as one.

A service that is still starting (NetBox after a restart, say) has a start grace, about two and
a half times its measured start time, counted from the service's own start (or from
{{product}}'s, said so, when that cannot be read). Within it the check is drawn as **waiting**
for that service under **What was checked**, never as a row and never as fine; past it, a
read that still fails is a row.

## A press of Run the check again {#run-the-check-again}

An item a background check raised can have its check run once, now, from the opened item
([Run the check again](needs-attention#run-the-check-again)): the same reads and time limits as
its schedule's run, recorded as the person's request. A press waits for a run already reading,
answers from a reading taken within the last 15 seconds, and does not jump a service's backoff;
each says why.

## Reading, not deciding {#display-only}

The held values draw pages and nothing else. The heal (its detection, its decision, its guards,
the apply and its verify), a deploy's reads before and after, and every check made at the
moment of acting read the device or the service live, so a decision is never made on a page's
copy. Nothing here changes a device, NetBox or a setting.
