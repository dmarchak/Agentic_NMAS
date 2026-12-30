# Recently cleared

Recently cleared answers two questions about Needs attention's past: which items went away,
and when and how; and which items were open at a moment, and at what level. Open it from the
**Recently cleared** line under Needs attention, on Home or on Settings › System health.

{{product}} keeps a record of Needs attention as it is put together in the background. Each
time the list is assembled, the record notes every item on it: when the item was first seen,
when it was last seen, and every change of its level. When an item leaves the list, the
record notes when and how. This page draws that record. It never asks a source again.

## What it shows {#what-it-shows}

- **The range's counts**: how many items cleared in the range, split by how each cleared:
  - **resolved**: its source was read and the item was gone;
  - **by time**: it was due to clear at a time, and that time passed;
  - **acknowledged**: a person hid it, with their reason, shown beside it.
- **The filters**: the range (the last 24 hours, 7 days or 30 days, which is everything the
  record keeps), the level each item had when it cleared, and a search over its words, its
  devices and its source.
- **The groups**, one for each way of clearing, the newest first. The first group is open and
  the others are closed. A group draws 20 items; **Show them** opens the rest, up to 500.
- **Each item**: its level, what it said, its source, its devices, when it came and when it
  cleared, both in your time zone, and how long it lasted. If its level changed while it was
  open, hover over the level to see each change and when it happened.
- **When the record was last updated** ("sighted … ago"), at the top right.

## Open at a moment {#open-at-a-moment}

Pick a date and time in your own time zone, then press **Show**. The page lists every item that
was open then: seen by that time, and not yet cleared. Each item has the level it had at that
moment, and the line above counts them by level. An item that has not cleared yet says **still
open**.

A level the record cannot know is shown as **Not known**, never guessed. That happens when the
item was opened before {{product}} started keeping level changes, or when the moment is
earlier than the oldest change the record still holds for it. A moment before the record's
first entry is said as that.

## How exact it is {#how-exact}

The record is updated each time Needs attention is assembled. That happens every few seconds
while someone has the list open, and on each source's own schedule otherwise. An item that
appeared and cleared between two assemblies was never on the list, so the record does not have
it. Times are as exact as the assemblies.

## What is kept {#what-is-kept}

Cleared items are kept for 30 days, and at most 5,000 of them. The oldest go first, and the page
says how many were dropped when it shows the whole record. An item's text is masked before it
is kept. Each item keeps its newest 50 level changes, and counts any older ones it dropped.

## When the record cannot be shown {#states}

- **Nothing sighted yet**: {{product}} has just started and the list has not been assembled
  yet. The page fills itself when it has.
- **The record could not be read**: the page names the error and shows no items, because an
  empty list would claim nothing cleared. The next update keeps the unreadable file aside and
  starts a new record.

The page updates itself each time the record changes. It has no refresh button.
