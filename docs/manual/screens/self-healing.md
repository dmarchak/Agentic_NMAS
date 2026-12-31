# Self-healing

**Self-healing**, under **Incidents** in the sidebar, is one control panel for the network the
page is about: whether Mercury heals by itself, what it has healed, the guards it heals within,
the fixes it can run and every heal it ran. It has four tabs, each a link, so a reload or a
shared address opens the same tab. Opening any tab starts nothing and changes nothing; nothing
on this page acts on a device.

## Overview {#overview}

The control strip's switches first: **Self-healing** (on is Auto until someone turns it off; off
is Dry run) and **Automatic AI troubleshooting**, the same control the
[Incidents](incidents) page draws above its tabs, each press posting the same change
([The Self-healing toggle](heal-batch#self-healing-toggle)). Then the last 30 days (how many
self-healed, how many an approved AI fix ended, how many a person fixed, how many are open) and
one tile per category with its open count and its 30 days, the Incidents page's own strip and
tiles, so the two pages never disagree. **Every incident** and **How each closed** open the
Incidents page's tabs. When part of the
record could not be read, a notice says which part, and the counts are of what could be read.

## Fixes {#fixes}

The [Fixes](fixes) page under the control panel's tabs: every fix the network has, saved and
built-in, with **New fix…**. Its address, `/v2/fixes`, and every fix's own page are unchanged.

## Guards {#guards}

The network's heal policy, whole: first the installation's kill switch, **Stop self-healing
everywhere…**; then the mode in force with **Mode**, **Turn off** and the policy's history;
**Fix kinds**, each by its short name, its description on hover; **Hard stops and guards**,
each with **Edit…**; and **Who is told**. Each change opens over the page beside what you pressed, is
previewed, and needs a verified person and a reason; the answer is drawn in place. The kill
switch's **Stop self-healing everywhere…** and **Resume self-healing…** open over the page the
same way. Every card is described in
[Self-healing's policy](settings#self-healing). This tab was the Self-healing tab of the
network's Settings, whose address now opens it.

## Runs {#runs}

History's timeline of self-healing for the network over the last 30 days, the Overview's
period: each heal, its device, what it did or would have done in dry run, and its result,
newest first, read in place from [History](history). **All on History** opens the same record
there, with its filters to widen it.
