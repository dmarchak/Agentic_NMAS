# Logs

The network's syslog as it arrives: the last 15 minutes of lines from every device, newest
first, redrawn when new lines come in. It is Monitoring's **Logs** tab, under Monitoring's
heading and tabs; the sidebar's Logs opens it too, for the network you are on
(`/v2/logs?list=<network>`). Anything older is Monitoring › Explore's **Syslog by device**, described
below. Mercury's own log is in Settings › Installation › Diagnostics, and one device's recent
lines are also its device page's Logs tab ([the device page](device-page#logs-tab)).

**SNMP traps are not on this page** or on a device's Logs tab: both draw syslog. A trap reaches
the network's Loki as a kind of its own, `snmptrapd`, labelled at ingest with its device and
its trap's OID (`trap_oid`), where the host's trap receiver forwards it. Read them in
Monitoring › Explore's [logs builder](history#ask-logs): **Kind** `snmptrapd`, the device under
**Devices**, and the range (24 hours for today's). A trap carries no severity, so leave
**Severity** unchosen: a severity chosen leaves every trap out. Where no trap has arrived in
the range, `snmptrapd` is not offered under Kind.

## How the tail is read {#tail-read}

Mercury's logs-tail reader asks the network's Loki every 5 seconds for the last 15 minutes of
lines, for every device in one query, and keeps at most 1000 lines; when it got 1000, the page
says the window was cut. The page is drawn from what the reader kept, never by asking Loki itself,
and it redraws only when the reader found something new, so the header says **checked every 5 s**
and the time of the newest line (hover it for the read's own time). A line's time is when
Mercury's collector received it, never the device's clock; its text is masked like every other
configuration text; the heartbeat lines are left out.

## Reading the tail {#tail}

- **The counts** come first, for the whole window whatever you filter: lines, error or worse,
  warnings, notice and below, and how many devices sent them.
- **Each minute**: under the counts, a bar for every minute of the window, its height the
  minute's lines, coloured by severity (error or worse on top, then warnings, then the rest),
  whatever you filter. Hover a bar for its minute and counts; press it to show only that
  minute's lines, with your other filters. **Every minute** (or **Clear filters**) shows the
  whole window again.
- **The filters**: device, severity (every severity, warning or worse, error or worse),
  mnemonic and text. **Show** applies them; **Clear filters** appears once one is set. The
  address carries them, so a link shows the same view.
- **The lines**: the newest 200 that match, newest first, each device a link to its page. When
  more match, the page says how many and asks you to filter. A line's time, device and
  mnemonic are each drawn whole on one line, never broken inside; on a phone a mnemonic
  longer than its column scrolls inside its cell.
- **Repeated lines**: lines in the window that are identical but for their time (the same
  device, mnemonic, severity and words), or alike but for the numbers in their words (a
  counter, an address), are one row wherever they fall among other lines,
  **×N** after the words (**×N alike (numbers differ)** when their numbers differ; the row
  shows the newest line's words), with the first and last times, at the newest copy's place; open it
  for each line at its own time. A line that arrives repeating a row joins it, and a row you
  opened stays open. (Syslog by device and a device's Logs tab fold only lines next to each
  other.) Lines that differ in any word,
  such as a counter, stay separate rows. Every count on the page is a count of lines, never
  of rows; when any row holds a repeat, the note under the table says so.
- **Pause** stops new lines being drawn after that second and counts the lines that arrived
  since; lines older than 15 minutes still leave the window while paused. **Resume** returns to
  the live window.
- **Older than 15 minutes** opens Monitoring › Explore's Syslog by device with the same filters.
  **Open these lines on Logs** there comes back here filtered to that device, and says so.

When there is nothing to draw, the sentence under the title says why: **Live device logs have
not been read yet** (and why the last attempt failed, if it did; Mercury reads them every 5 seconds, and the page fills itself when it has), or
**Live device logs can't be shown** because no log store is configured for the network, with a
link to the network's Settings › Integrations, where its Loki is set. When what Mercury last
read of the log store cannot be read, a red notice says so (nothing is drawn rather than lines
that may be wrong); when the last read failed, the page shows the error and its time over the
last window that was read.

## Syslog by device {#syslog-by-device}

Monitoring › Explore's ready-made question (see [History](history)): how many lines at a severity over
a time range, which devices sent the most, what each sent most often, and each device's own lines
one click away (`/v2/history/query/syslog?list=<network>`).

### The question {#question}

- **The range**: the last 24 h, 7 d (unless you choose another), 30 d or 120 d. A range in days
  is today so far and the days before it, in UTC.
- **Severity**: error or worse (0 to 3, unless you choose another), warning or worse, or every severity. It sets the
  headline and the table, and an opened device's lines.
- **Copy the link**: the address carries the whole question, so a link shows the same view.

### How it is counted {#counted}

Mercury's logs reader counts each day's lines once, from the network's Loki, by device and
mnemonic, and re-reads today and the last 24 hours every 5 minutes; the view sums what it kept.
Asking Loki for months of counts on every visit would take tens of seconds, and Loki answers at
most 30 days at a time. A line is the device's when it names the device in its own syslog origin
(as the device page's Logs tab matches it); a line from a name that is not one of this
network's devices is counted apart, below the table, and a line whose fields name no device or
no mnemonic is counted apart too, below the table, at any severity ("could not be read as a
device's syslog line"), so a fleet whose lines stop parsing never reads as quiet. The heartbeat lines are left out.
A message someone classified as **known noise** on a device's platform (see
[Self-healing's known noise](heal#known-noise)) is still counted in the
device's lines, which then say how many were known noise ("· 32 known noise", the messages on
hover), and **Most frequent** is of the other messages, so one message the team has judged
harmless cannot hide the rest. A count cannot tell interfaces apart, so a classified message is
counted as known noise whatever interface it names. A line below the table says what known
noise is; the classification is withdrawn in History. When nothing has been counted yet
(**Syslog by device: not counted yet**; Mercury counts every 5 minutes), or no log store is
configured for the network (**Syslog by device can't be shown**, with a link to its Settings ›
Integrations), the sentence under the title says so and no counts are drawn; when what Mercury
last counted cannot be read, a red notice says so; when its last read failed, it draws the last
good counts and says when they were read.

### What the range can hold {#coverage}

A notice says when the range reaches past what is kept: days before the log store's first line
("nothing to show is not nothing happened"), days past the network's Logs retention (deleted),
and days the reader is still counting (it adds up to 7 past days each read). It also says when
Loki holds lines older than the network's Logs retention setting says it keeps: the setting may
be lower than what Loki keeps (Settings › Integrations, Loki, Logs retention).

### The devices {#devices}

Each device that sent a line at the severity asked: its lines in the range, its newest line
(its time, or only its day when the reader counted it before it began watching), and its most
frequent mnemonic. The devices that sent nothing at that severity are named below the
table, and lines from names that are not this network's devices are counted apart.

### A device's lines {#lines}

Open a device to filter its lines by severity, mnemonic, time (From and To, UTC:
`2026-10-04` or `2026-10-04 09:30`, or `now`) and text, see its trend by mnemonic (lines per
day, from the first day counted, for its three most frequent mnemonics; none over 24 h), and read its lines newest first, 50 at a time (**the next
50**). Each line is drawn at the time Mercury's collector received it, never the device's own
clock, and masked like every other configuration text. The lines of its last 24 hours are the
ones Mercury's logs reader keeps, drawn at once; when the range reaches further back, the lines
before them are asked from Loki after the view has drawn ("Loading older lines", in place), at
most 30 days at a time, and the same ask within a minute is answered from the last one; a longer
range shows the newest 30 days and says so. Once asked, the view draws those older lines in place
each time it updates itself, asking Loki nothing; when the reader's own lines move past the next
whole minute, the older lines are asked again from there, so no minute between the two is left
out.
As on the tail, a line's time and mnemonic are never broken inside, and identical lines next to
each other, or lines alike but for their numbers, are one row, **×N** (or **×N alike (numbers
differ)**) with the first and last times, opening to each line (the lines
Loki answers for are grouped among themselves); the counts are of lines.
**Open the device's Logs tab** goes to its own page; **Open these lines on Logs** opens the tail
above, filtered to the device and the severity, mnemonic and text you set.
