# Show commands

Ask many devices the same read-only commands at once, and see where their answers differ.
Nothing here changes a device's configuration; only Tier 1 of
[the command policy](show-commands#tiers) runs. For one device, use **Ask the device** on its
page. How a read runs: [Show commands: ask devices read-only commands](show-commands).

## A new read {#new-read}

**Devices**: filter by name (a part of it, or a pattern such as `edge*`, several separated by
commas), role, platform and site. The card names how many devices match and lists them (the
first 30, then how many more); **Run on N devices** asks exactly those. Each device is held while it is read,
several at once up to the network's limit, and one another operation holds is skipped and named.

**Commands**: one or more, each checked as you type: `read-only`, a heavy read's cost, or which
tier it is in and where to go instead. **Add a command** and **Remove** change the list; up to 10
per run. Every command must be in Tier 1 before any device is asked, and `show tech-support` is asked of one device only,
on its page. An Open vSwitch server is read by its own list (`sudo -n ovs-vsctl show`,
`sudo -n ovs-ofctl -O OpenFlow13 dump-flows <bridge>` and the others in
[the command policy](show-commands#ovs)), asked only of such a server; a command typed close
to one of them (`ovs-vsctl show`) is refused naming the listed form to type instead.

**Or a saved set**: the network's saved sets, each with its commands; **Use** fills the card
with them. **Save these commands as a set…** takes a name and an optional description, and
**Save the set** commits the card's commands to the network's repository under that name, as
you; a name already taken is refused.

**Run on N devices** starts the run and opens its page. It is recorded in History, as yours.

**Test the logging path on N devices** sends each chosen device one line for its log, at the
level every chosen device's logging trap forwards (read from its saved config, informational at
most), and watches Loki for it, 30 seconds per device; it needs no command and changes no
configuration; the button's hover says so. It needs a verified person, and it is off, saying
why first on the same hover, when Loki is not configured. **In progress** lists the test too and opens its page; its finished row counts
the lines received and not, green only when every line arrived. How it works:
[Test the logging path](logging-path).

## The result {#the-result}

A run's page leads with the answers as a grid: devices down, commands across. Each column is
headed by its command and its counts: how many devices answered (and how many of those
answers were empty), how many distinct answers there were, and how many failed or were
skipped. Each row is the devices whose answers match on every command, named once with how many
are alike (past twelve names, the rest counted), so a fleet of hundreds that answers alike is a few
rows; the largest pattern is first, and past fifty patterns the grid says how many more are
not drawn. A cell names its answer by a letter within its command, A for the answer most
devices gave: the same letter in a column, the same answer. The letters are neutral until you
choose who to compare against (below): then each cell with the reference's answer says "same
as the reference", and every other answer is marked and says "differs". A cell opens to its
answer. A device that did not answer is its own cell, failed (red) or skipped (amber) with
why, never a letter; one not read yet says "still reading". While it runs, the page says **running**: who started it and when, the devices it is
asking (the first twelve named, then how many more), how many are read so far and which it is
still reading, and the answers as they arrive. It fills in by itself as devices answer and when
the run ends, with no reload; you can leave and come back: **In progress** lists the run while it
runs and once it ends, and opens this page. Its finished row says how it ended in the run's own
words, green only when every device answered every command, amber when some did not, red when
none did. A run is on its page from the moment
**Run** is pressed. If the run itself fails before it finishes, the page says **failed**, with
the reason and how many devices had been read; their answers are kept. "No such run" means the address names a run this network has no record of;
the network's runs are under [Recent runs](show-commands-screen#recent-runs).

Below the grid, each command's answers are **grouped**: devices whose answer is the same form one group, its answer shown
once, collapsed, named by its devices in a neutral colour (nothing was expected, so no group is
"right" or "wrong"). A group opens to its answer and its devices; a device opens its own answer
on its page. An empty answer says "No output (empty answer)". A device that did not answer is
never inside a group: it is listed as failed (red) or skipped (amber), with why. An answer
longer than the network's cap says it was cut, how many bytes are kept and shown and how many
were cut. A line longer than the screen is kept and drawn whole: its box scrolls sideways.

**Ignore when grouping**: when the answers begin with a table's header line, its columns are
offered to tick; **Group again** blanks the ticked ones and groups again. The choice is
recorded with the run, as you, and named above the groups; no device is asked again.

**Find a device** and **Find in the answers** narrow the grid and the groups. **Compare against** chooses
the reference: nobody, until you choose a device, or "the most common answer" when at least two
devices share one. **Show** chooses every answer grouped, only the differences (each group's
lines against the reference you chose), or the failed and skipped. **Compare … with**, on a
group, sets one of its devices beside a device you choose (**Side by side** draws them), each
side's lines the other lacks marked. How grouping and comparing work: [How answers are grouped](show-commands#grouping).

## A logging-path test's result {#logging-path}

The page leads with what to act on: how many devices' lines were **not received within 30 s**
(red), **not sent** (amber), **unknown** (Loki could not be asked: neither), and **received**
(green, with how long each took). A device not received says when Loki last received anything
from it, and offers **Open its Logs** and **Test it again**; **Test again** repeats the whole
test. A test that fails before it reaches a result says **failed**, with the reason and how
many lines had been sent and had arrived, and offers **Test again**.

## Recent runs {#recent-runs}

The network's latest runs, each with who ran it, the commands, how many devices, and the outcome;
open one to read its answers again. These are the runs a person asked (or the agent, for a
person). A read an operation or a heal made as part of its own run is not listed here: it is
in that operation's record ([How Show commands works](show-commands#an-operations-reads)).
