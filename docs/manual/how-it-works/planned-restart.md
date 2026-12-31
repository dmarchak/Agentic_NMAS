# Declare a planned restart

A planned-restart window tells Mercury, before a device restarts, that the restart is on
purpose. Inside the window the device's restart, the reads it misses while it is down and the
alerts it raises are read as planned, not as an outage, and Grafana's alerts for it are
silenced. Mercury's own Reload declares its window itself. Declare one yourself for a restart
Mercury does not make: a power cycle, a reload from the device's console, a rebuild.

![Declaring a planned restart: you declare it before the restart; Mercury finds the far end of each of the device's links, checks the window, silences Grafana's alerts and records it, and nothing is sent to the device; inside the window the restart, the lost reads and the alerts read as planned, and a window ended early covers no later restart.](diagrams/planned-restart.svg)

## Declaring it, step by step

Declare it on the device page, **More › Declare a planned restart…**. It is offered on every
device, held or not, since it sends nothing to the device. Choose how long the window lasts
(15 minutes, 30 minutes, 1, 2 or 4 hours; 30 minutes by default), say why, and tick **New host
keys** if the device comes back with new SSH host keys (rebuilt from fresh disks). The window
starts when you press **Declare the window**. A script declares the same window through
Mercury's planned-restart API (the lab's redeploy does), which also takes a later start, up to
a day and several devices; both record through the same path.

1. **Find the far ends** (`far_ends`). Read: the network's committed intent. Sent: nothing.
   Recorded: nothing yet. A restart takes every link of the device down, so the window also
   covers the far end of each of its links: the card names them before you press ("core2
   (Gi2), access3 (Gi1)"). If committed intent cannot be read, the far ends cannot be told,
   and the window is refused, naming why.
2. **Check the window** (`check`). Read: the network's inventory and the restart record.
   Sent: nothing. Recorded: nothing. Refused, in the record's own words: no reason; a far end
   tagged `mercury-hands-off` in NetBox, or not in the inventory; a restart record that cannot
   be read; and a window covering a restart Mercury has already seen, since a window declared
   after the fact never makes a restart planned (acknowledge that restart on Needs attention
   instead). A refusal about the length or the reason is drawn at that field.
3. **Silence the alerts** (`silence`). Sent: a silence to Grafana for the window's devices,
   until its end. The answer says whether it was set; a silence that could not be set is said,
   never only logged.
4. **Record the window** (`record`). Recorded: one row in the planned restarts, append-only:
   the device, its far ends, from and until, who declared it (a verified person), why, and
   whether new host keys are expected. History draws it. The card answers in place:
   "Declared: <device>, and the far ends …, until HH:MM, by <you>, because "<why>"."

## Ending it early {#end}

A window lasts until its end unless you end it first. End it once the restart is over (or
called off), so a later restart is not read as planned and no later new host key is kept.
Opened while a window holds the device, the card leads with that window (who, until when,
why) and offers **End the window now** with a reason; it still offers a new window below.

- **Recorded:** one row naming the window, who ended it, when and why. Nothing earlier is
  rewritten.
- **Refused, naming what was compared:** no reason, and a window that has already ended.
- **The answer is in place:** "Ended at HH:MM: …". A refusal reads "Couldn't end the window:
  <why>."
