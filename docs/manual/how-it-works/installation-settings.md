# The installation's settings: save, test, tokens, NetBox writes

The installation's own settings apply to every network, standalone ones included: the central
NetBox, Proxmox, the author line of Mercury's commits and this host's address. They are on
**Settings › Installation**: the **NetBox connection**, **Proxmox**, **Commit author**,
**Server**, **No-change windows**, **Other credentials** and **Outside services** cards on the Connections tab
(beside the records database, which has its own page).
Its other tabs are Access and identity, Platforms and roles, and Diagnostics. Nothing here
contacts a device.

![An Installation card. Save checks each field, writes the ones that changed to the installation's settings for every network, and appends who, when and which fields to the installation's settings record. Test asks the service now with what is saved. Replace stores a new token as a secret, records it and tests it. Turn off writes NetBox's master switch off and records it; turning it on is the confirm of an authorised NetBox write. No device is contacted.](diagrams/installation-settings.svg)

Each card's badge is the service's health as the integrations reader last stored it (it asks
every minute; hover for its message): **reachable**, **not answering**, **refused**, **not
configured**, or **not read yet** when the reader has stored nothing. The page never asks a
service itself; **Test** is a person asking now.

## Save {#save}

**Save** writes the card's fields. A switch left unticked is saved as off.

1. `check`: each field is checked against its kind. Read: nothing else. Sent: nothing.
   Recorded: nothing. An address must start `http://` or `https://`; a node, storage or
   other name is letters, digits and `. _ -`; backup VMs are numbers separated by commas; a
   date is `YYYY-MM-DD` or empty; the port is a number from 1 to 65535; the bind address is
   letters, digits and `. : _ -`; an email is `name@domain`; the commit author's name is one
   line, not empty; the AI card's cap per day is an amount in US dollars more than $0, with
   no maximum (see [The day cap](#ai-cap)). A refusal names the field and what it accepts,
   and nothing is saved.
2. `write`: only the fields you changed are written, to the installation's settings, for
   every network. Read: the settings as they stand, compared with what the card showed when
   you opened it. Sent: nothing. Recorded: the values. A field you left as it was is not
   written, so a change another person made to it since stands. A field you changed that
   another person also changed since is refused, naming what it was when you opened the card
   and what it is now, and nothing is saved: the card is drawn again with the values now.
   Saving what is already stored writes nothing and says "Nothing changed".
3. `record`: the save is appended to the installation's settings record, a file. Read:
   nothing. Sent: nothing. Recorded: who, how that was established, when, the card, and each
   field written with its old and new value (a card's fields are never secrets: a token is
   changed by **Replace…**, which records only its name; a value is masked as it is kept
   all the same). **History** draws each save under the kind **Installation settings**, for
   example "AI (hosted): Cap per day $50.00 → $80.00", with who and when. If the record could not
   be written the card says so; the save is made either way.

The **Server** card's bind address and port are read when Mercury starts: its Save says the
change waits for the next restart, and Mercury listens where it did until then. The TFTP root
is not on this card: it was read only by today's device file pages, and it left with them
when they were removed (Mercury's own transfers serve their files from memory).

### No-change windows {#windows}

The **No-change windows** card holds the daily spans in which no scheduled change starts, on
one line: each window `HH:MM-HH:MM`, then `in` its time zone when it is not UTC, then its
reason, the windows separated by `;`, such as `01:00-02:00 a backup; 22:00-00:30 a freeze` (a
start after its end runs past midnight). A window kept in local time names its zone by its
IANA name, such as `02:30-03:30 in America/Denver a backup`: it then holds 02:30 to 03:30
local time in summer and in winter, where a window in UTC moves an hour against it twice a
year. A `;` separates two windows only where the next window's span follows it, so a reason
may hold `;` itself. An hour may be one digit; Save writes it as two. Empty is none, the
default. A part that is not a window, a time past 23:59, a zone the host does not know, a
window whose start is its end (it would hold nothing) or a reason over 200 characters refuses
the whole Save, naming it, and nothing is written. The scheduled credential rotation reads them: no run starts inside a window, and a
run that reaches one stops there.

### Other credentials {#others}

The **Other credentials** card names the credentials this installation relies on that Mercury
does not hold, such as a token a script on your own computer uses. Each is a name and the day it
expires, with where it is renewed after an `@`, on one line separated by `;`: `2030-01-31 build
token @ the code host's token page`. Empty is none, the default. Mercury reads the list every
hour, and at once when you save it: each one is an item on Needs attention from 30 days before
its day, and critical from 7 days. Renew it where it was made, then give its new day here, and
the item clears.

**Never give the value itself.** The card refuses a line that holds 20 or more letters and
digits in a row, saves nothing of it and does not show it again. A day that is not in the
calendar, a name given twice and a name over 80 characters refuse the whole Save, naming it.

### Credentials: expiry and age {#credential-list}

The **Credentials: expiry and age** card, at the foot of Connections, lists every credential the
hourly credential check judges, from what it last read: NetBox's, Proxmox's and Grafana's tokens,
the certificate of the service Mercury verifies, every device's login, the SNMP communities,
each profile's read-only account, the other secrets Mercury holds, and the ones named under Other
credentials. Its first line counts the ones to act on; then a group per state, the ones to act on
first and open (expired, expiring within 7 days, expiring within 30 days or older than kept, an
expiry that cannot be read), then the ones within their expiry and age, and the listed ones, each
folded. Each row says the credential's expiry or age, where it is renewed and where the new value
goes. A group draws its 50 nearest to expiry, or oldest, and counts the rest. A source the check
could not read is named above the groups, so the list says when it is short. It never shows a
value, and it redraws when the check reads again.

### Outside services {#outside}

**Ask GitHub** is whether {{product}} asks GitHub about its own releases: whether a newer one
was pushed, and what the checks of the running and the newer ones said. On is the default. Turn
it off on a network with no route to GitHub, or where trying to reach it is itself an incident.

Off, {{product}} sends GitHub nothing and looks up no name. Help › About and Update say it is
turned off, with a link to this card in place of **Check again**; Needs attention lists each
check it holds under What was checked, as turned off, and raises no row about one. Update
offers no release, and an update already waiting for its checks is not started: it ends when
its own time limit is reached. What was last read is kept, not drawn. Saving the card with the
switch on asks GitHub at once.

It holds nothing else: each network's configuration repository has its own remote, set under
that network, and a deploy started from a terminal on the host asks GitHub itself.

## Test {#test}

**Test** asks the service with the settings as saved (save first: it tests what is stored, not
what is typed), and changes nothing. NetBox is asked for its status in the card's auth scheme,
then for one row of each kind of object Mercury reads: a token missing permission to view one
fails the Test, naming each kind, and a refused token is drawn with NetBox's own reason and
what to do about it. Proxmox is asked for its version with the token. The answer is drawn in the card: the
version on success, the service's own words on failure (a refused token, a certificate that
does not verify, nothing listening). The badge stays the reader's and catches up within a
minute.

## Replace a token {#replace}

A token shows only as set or not set: it is never drawn back. **Replace…** opens in the card.
NetBox takes the new API token; Proxmox takes the token's id and its secret together, since a
Proxmox token is the pair.

1. `check`: the new token is not empty and holds no space or character a token never has;
   Proxmox's id has the form `user@realm!name`. Read: nothing. Sent: nothing. Recorded:
   nothing. A refusal replaces nothing.
2. `store`: the token is stored in the secrets store, encrypted (Proxmox's id in the
   installation's settings first). Read: nothing. Sent: nothing. Recorded: the token,
   encrypted.
3. `record`: the replace is appended to the installation's settings record. Recorded: who,
   when and the names of what was replaced, never the value.
4. `test`: the card's Test runs at once with the new token, and its answer is drawn.

Make the new token in NetBox or Proxmox first, then replace it here, then remove the old one
there once the Test passes.

## Turn NetBox writes off {#writes-off}

**Writes allowed** is the master switch for every network's NetBox writes. Mercury writes to
NetBox only while it is on, and only as an authorised operation a person confirmed. Turning
it on is that confirm's (a NetBox import or removal, a new device's Verify, or an adoption),
with its box ticked, once what was previewed has been checked again; never this card's.

1. `write`: the switch is written off in the installation's settings. Read: the switch.
   Sent: nothing. Already off: nothing is written and the card says so.
2. `record`: who and when are appended to the installation's settings record; the card shows
   them beside the switch while it stays off.

There is no confirm step: turning writes off takes nothing away a person must keep. An
operation that needs NetBox writes afterwards asks for its own confirm, which turns the switch
back on.

## AI (hosted) {#ai}

The **AI (hosted)** card, first on Settings › Installation's **AI** tab (it moved there from
Connections, which keeps one line linking to it), holds what Mercury's AI features need to
reach a hosted model: the
**API key** (a secret, typed by a person with **Replace…**, never drawn back), the **Cap per
day** in US dollars for the installation, and whether **hosted AI** is allowed. Its table,
read-only, names each task's pinned model (its exact id), the prices its cap uses (input and
output, cache write and read, US dollars per million tokens, from Anthropic's pricing page,
with the date they were read; the card says so when they are older than 90 days), and each
task's **typical cost per call (measured)**: the mean cost of its sent calls over the last 30
days, or its stand-in, said as not measured. It is no cap. A task's model never changes at run
time; changing it re-runs that task's recorded cases. **{{product}} sets no AI size limit of its
own** (the operator, 2026-11-16): a prompt is refused only when, with its task's typical answer,
it would not fit its model's context window, both numbers named; a Haiku prompt over 100,000
tokens is priced at its long tier, every rate five times; and a call may answer up to its
model's maximum output. An evaluation's batched request asks the same as a press does (the
operator, 2026-11-18), so an evaluation measures the press's own call. The spending limits are what bound every call ([The day
cap](#ai-cap)). Hosted AI is off until a person allows it. Every call goes through one gateway, which masks what leaves the
host, refuses a call over a cap before sending it, and records it under **Activity › AI calls**
(the feature, the model, the verdict, the cost, who asked). Every call also names what
started it, recorded with it: a person's press (the person the request verified), an
evaluation run, or a background job acting on something {{product}} found; a call that names
none is refused before anything is read or sent. No background feature runs today: each will
be off for every network until an admin turns it on. **Spent today** is the day's total
from that record; a record that cannot be read refuses every call. The day begins at midnight
in the zone **The day begins at** names, beside the cap: UTC unless set, or a time zone's name
such as America/Denver, its daylight-saving changes followed. The field is a time-zone picker,
the same one the Time zone card draws: it offers your own time zone first, then UTC, then every
zone this host knows, chosen from the list or typed to narrow it; beside it is the instant the
day next begins, in your time zone. **Spent today** says when the
count starts again, "resets 17:00 MST": in your time zone, with its UTC and the zone the day
begins in on hover. It is the same instant the gateway counts by. The card's **Test**
is one small, real call: the model is given a word Mercury chose and must give it back, so a
passing Test means the allowance, the key, the mask, the caps, the model and the record all
held. Then it sends each answer format AI troubleshooting asks for (its two passes), once
each, on the model troubleshooting itself uses, as a call cut short at 64 tokens: the
provider turns a format into a grammar before it
writes anything and refuses one too large for it, so a format it accepts passes and one it
refuses fails the Test, named with the provider's own words. Fakes in the tests accept any
format, so this is the check that the real provider does; run it before each rehearsal. The
three calls cost about a cent together, each recorded like any call.

## The day cap {#ai-cap}

The **Cap per day** is the most the installation's AI calls may spend in a day, in US
dollars. The spending limits are the only governor of an AI call: this cap, a background
feature's day and month caps on its network, and an incident's own cap
([The per-incident cap](fixit-troubleshoot#the-cap)). Before each call the gateway holds what
the call is expected to cost: its prompt as the provider counts it (Anthropic's own token
count, asked before the call; when the count cannot be had, a deliberately high estimate from
the request's size, and the call's row says which), every prompt token priced as a cache
write, plus its task's typical answer (the median of its measured answers). The call is
refused, sending nothing, only when what is left of a cap that applies (the cap, less what was
spent, less what calls in flight hold) cannot cover that hold. The refusal names the cap, what
was spent, what is held and by how many calls, what remains and the call's hold, how it clears
("it stops until the day ends or an admin raises the cap in Settings › AI"; for a feature's
month cap, until the month ends), and that nothing was sent.

**The caps are enforced while the answer comes.** Every request is streamed, and may answer up
to its model's maximum. While it streams, its running cost (its prompt and its answer so far)
is checked against every cap that applies, every 1,000 tokens or 15 seconds, counting every
other call's hold or spend so far, and the stream is closed the moment its next stretch could
pass one. The call then ends "budget ran out mid-answer", naming the cap; its answer is never
read, and what it cost is recorded as the stream reported it (else estimated, never zero). A
call that thinks before it answers cannot be counted as it streams, so it is sized before it is
sent instead: to 2.5 times its task's largest complete answer measured, and to what the tightest
cap can pay, and held at that; one stopped at that size is asked once more, at what the
remaining can pay. Sized by a cap, a call leaves one typical start's cost unheld (the largest
measured typical cost of any AI task) whenever what stays still pays its own typical answer,
so another start fits beside it; its sizing says "less $X left for another start". An answer
that broke off, or whose stream went silent past its bound, is
never read either.

**Calls at once never pass the cap together.** Each call's hold is reserved against the cap,
under one lock every worker shares, before it is sent, and released to what the call actually
cost once it is recorded. A second call made while the first is in flight is judged with the
first's hold, or its spend so far, counted. A reservation left by a worker that stopped mid-call is
released after about ten minutes (2.5 times the longest one call can take). If the
reservations cannot be read, every call is refused, saying so, until they can or until no
call they could hold is still in flight.

**A call the record could not take still counts.** If the record of AI calls refuses a sent
call's row (its disk or database refusing writes), the call's reservation is kept, never
released by time, holding what the call cost (its hold when that is unknown), and
**Needs attention** names the call: it is missing from History until the record takes it.
Mercury asks the record to take the row again before every AI call; when it does, the row
appears in History at the call's own time, the reservation goes and the Needs attention row
clears. Until then the call is counted against the cap as a call in flight, on every day,
never left out.

The provider bills what is spent, to the account the API key belongs to; the cap is
Mercury's own limit, set below the provider's.

The cap is yours to set: **{{product}} has no ceiling of its own**, so a deployment that
spends more than a laboratory does sets what it needs. A cap is an amount more than $0;
$0 and a negative amount are refused, saying so. To stop AI calls, turn hosted AI off
instead.

**A large increase asks first.** A new cap at least double the old one, or at least $50 more,
is not saved at once: the card shows what it means, "Up to $80.00 a day, about $2,400.00 a
month at full use" (a month counted as 30 days), with **Save** and **Cancel**. Nothing is written
until that Save, and one more press saves it. The confirmation keeps what the card showed
when you opened it, so a change another person made to the cap meanwhile is still refused,
naming both values. A smaller change, or a decrease, saves at once.

**No cap** is a choice of its own beside the field, never an empty field. Ticking it and
pressing Save shows a stronger confirmation: Mercury would not stop AI spend, and the
provider's own limit is the backstop. Type `no cap`, give your reason (one line, up to 300
characters), and press **Save with no cap** to set it. Without the words or without a reason
the press is refused in place, naming what is missing, and nothing is written; a reason you
gave is kept in the field for the next press. The reason is kept in the installation's
settings record beside who, when and the change, and History draws it (the row's **Reason**).
While no cap is set the card says "No cap is set: Mercury does not stop AI spend; the
provider's own limit is the backstop", followed by who chose it, when and their reason;
**Needs attention** shows a warning, "AI spend uncapped", for as long as hosted AI is on
(see [Needs attention](needs-attention)); the gateway refuses no call for the day's spend (a feature's and an incident's caps
still apply, and their refusal says no day cap is set), and the toolbar's spend chip, once built, shows "no
cap" for as long as it is set. To set a cap again, untick No cap, give an amount and Save.

Every change to the cap, like every Save on these cards, is recorded with who, when, and its
old and new value, and is drawn on **History** (the kind **Installation settings**): "AI
(hosted): Cap per day $50.00 → $80.00". Every amount Mercury shows is written this way, the
"$" first and always with cents; one call's cost keeps four places when it is no whole number
of cents ("$0.1251").

## The AI mark, and a control shown disabled {#ai-mark}

Every control that needs AI carries the same small **AI** mark: **Ask in words** on History's
Query tab, **Explain** in an alert's evidence pack, and this card's **Test**. Hover it to see the
task it runs, the model that task is pinned to, and about what one call of it costs (its
typical cost per call, measured, from the table above: no cap).

Before drawing such a control, {{product}} asks what the gateway would ask before sending
anything, in the same order: is hosted AI allowed, is this feature turned on, is a key stored (only whether one is; its
value is never read to draw a page), and would today's spend plus this task's typical cost per
call (measured, from the table above) still be within the cap per day. If any answer is no, the control is still drawn, never
hidden, but disabled, its box not fillable, and the reason is written under it:

- **hosted AI is off**: allow it on this card, in four steps;
- **this feature is turned off**: an admin turned it off on the **Features a person presses**
  card, on the same tab;
- **no Anthropic API key is set**: a person types it with **Replace…** on this card;
- **today's AI spend plus this task's per-call cap is over the day cap** (the words still say
  per-call cap; the amount is the task's typical cost per call): both amounts and the cap are
  named, with when the day's count resets (your time, and UTC's), or the cap per day
  can be raised here;
- **the record of AI calls cannot be read**: today's spend is unknown, so no call is made.

A person who may change settings also sees a link to this card. The path beside each control
needs no AI and stays usable whatever the state: the builder (Monitoring › Explore), the evidence
pack (Monitoring › Alerts), the intent editor (a device's Configuration tab), and this card's
**Save**, **Replace…** and **Allow**. The state is the one when the page was drawn: if hosted
AI is turned off in another tab, or the day's cap is reached meanwhile, the gateway still
refuses the call before anything is sent, and the control says why in place.

## Allow hosted AI {#ai-allow}

Sending network data to a hosted model, and paying for it, is a person's decision. While
hosted AI is off, the card opens with the four steps that turn it on:

1. **API key**: stored with **Replace…** on the card's own row. Until one is stored, **Allow**
   is disabled and says so.
2. **Cost terms**: tick **I accept the cost terms**. The provider bills this installation's
   account for every call, at the prices in the card's table; {{product}} bills nothing.
3. **Spending limits**: the cap per day {{product}} holds, changed on the card's own row, and
   **A spending limit is set with the provider too**. That second limit is recommended, not
   required: it still holds if {{product}}'s count is ever wrong. {{product}} cannot read it, so
   the tick only records what you said.
4. **Allow**, with a reason of your own, one line of 10 to 300 characters.

An installation whose AI was allowed before these steps existed stays allowed. It meets them
the next time AI is turned off and on.

What **Allow** does:

1. `check`: a key is stored, the cost terms are accepted and the reason is 10 to 300
   characters. Read: whether a key is stored, never its value. Sent: nothing. A refusal names
   every step not done, changes nothing, and hosted AI stays off.
2. `write`: who, when and the reason are written as the installation's allowance. Read:
   nothing. Sent: nothing.
3. `record`: the allowance, with the reason, the terms accepted and the date of their prices,
   and whether you said the provider's own limit is set, is appended to the installation's
   settings record and drawn on **History**.

## Turn hosted AI off {#ai-off}

1. `write`: the allowance is emptied. Already off: nothing is written and the card says so.
2. `record`: who and when are appended to the installation's settings record.

From then on every call is refused, named "hosted AI is off", until a person allows it again.

## Change the platform map {#platforms}

On the **Platforms and roles** tab: a device that comes from NetBox becomes something Mercury
can open a session to through the **platform map** (its NetBox platform → the netmiko driver, the config dialect Mercury renders
from, how it delivers and whether it supports NETCONF, with a default driver for a platform
the map lacks). What it is (router, switch or firewall) is **NetBox's**: its Device Role's
`mercury_kind` field, read with the inventory; a role without one is "not classified in
NetBox", never guessed from a hostname, and is set on the role in NetBox. Devices from a
local list keep the driver and role their list names. A driver is chosen from the drivers Mercury supports, a
dialect from the dialects it knows: neither is typed.

A change is never saved blind. **Remove**, **Add** and **Preview changes** each show what it
would do first, in a preview card drawn directly under the Platform map card; the page moves to
it when it arrives, and to the top of the tab when the change is refused or saved, where that
is said:

1. `check`: every row is checked: a supported driver, a known dialect, ssh or netconf, a NetBox
   slug; a new slug not already in the map. Removing a platform a device uses is refused,
   naming the devices.
2. `preview`: from each NetBox network's last inventory (never a refresh, so the preview
   writes nothing), every device whose driver the change moves, network by network; devices
   skipped today for an unmapped platform that would now load. **Test** opens one read-only session
   to one of the devices with its new driver and asks `show version`, through the same reads
   as Show commands (recorded there), so a driver that cannot reach the device is seen before
   it is saved.
3. `write`: **Save** writes the map, bound to the preview: if the map or any device moved
   since, nothing is saved and the card says to preview again.
4. `record`: who, when and how many devices changed are appended to the installation's
   settings record.
5. `refresh`: each NetBox network refreshes its inventory from NetBox, so its devices take the
   new driver.

## Record a decision about access {#record}

The **Access and identity** tab is read-only by design: a session must never lower the gate it
is using, and a wrong team domain or audience locks everyone out, or lets everyone in, without
saying so. It shows each of the twelve gates (for each action, whether it needs a verified
identity and whether it needs a person), the Cloudflare Access values (to a verified person
only), the service tokens and who you are. v2 changes none of these values, by design: a
value is changed in the installation's settings file on the host.

Each value is **defaulted** (nobody decided), **recorded** (agreed, equal to the default) or
**chosen** (differs from it). **Record this decision** turns defaulted into recorded:

1. `check`: each setting named must be an access or identity setting. Read: nothing. A
   refusal names the setting, and nothing is written.
2. `write`: the value already in force is written to the settings file, so nothing changes;
   one already in the file is left as it is.
3. `record`: who, when and the names of the settings are appended to the installation's
   settings record; the gate then reads "recorded by" that person, on that day.

## Display names {#display-names}

Every screen, every record's summary and every exported file names a person by their
**display name**, never by the identity they signed in with. With nothing set, the display name
is the part of the identity before the "@" (the identity `alex@…` is drawn as "alex"); a service
token is drawn by its label, and a host login as it is. The domain is never drawn.

The **Display names** card, on the Access and identity tab, lists you first and then every
other person who has set a name. Each row shows how that person is drawn and whether it is the
default or a name somebody set (who set it, and when). **The verified identity** under a row is
closed until you open it: it is the only place the page holds the identity itself.

- **Change…** opens the row's form. Type a name and press **Save**, or press **Use the
  default** to return to the part before the "@". An empty name is the default too.
- You set your own name. An admin sets anyone's; Mercury holds no roles yet, so every verified
  person is an admin. A service token and a request that is not verified set none.
- A name is refused, with nothing changed and what you typed kept in the form, when it holds an
  "@" (a display name holds no address), when it is longer than 32 printable characters or
  holds one that cannot be printed, when another person already has it or it is another
  person's default (two people are never drawn alike), and when it is a name Mercury uses for
  itself, a service or nobody. The refusal names the name and what it was compared with.
- If the file that holds the names cannot be read, the card says so, nothing is saved, and
  every person is drawn by their default until the file is put right.

A saved name is drawn at once on the name chip in the top bar, on Needs attention and on this
card, on every open page; every other part of a page draws it the next time it is read.

**What does not change.** Each record keeps the verified identity: a commit's `Actor:`, a
receipt, an acknowledgement, a self-healing step. Words recorded before display names existed
("as the policy set by <identity>, holding edge1") are never rewritten; they are drawn with the
name in place of the identity each time a screen reads them. Where a screen shows a record
exactly as it was written, the part that holds an identity is closed until you open it: **The
identity as recorded** under a History row's "By", a folded part of an AI call's prompt or
answer, and a commit's message in a preview. Activity › Export writes its files with display
names, and each file says so in its first lines. What an AI is sent names each person by a
stable label (`person-3f9a1c`), keyed under this installation's own secret; an older call's
prompt keeps what it sent. A notification's destination address is a
setting's value, not a person: Settings › Installation › Notifications draws it whole.

## Refuse changes from other pages {#own-pages}

A web page on another site can make a signed-in person's browser send a change to {{product}}.
With this check on, a change is refused unless the browser says it came from {{product}}'s own
pages: its `Sec-Fetch-Site`, `Origin` or `Referer` header. A change carrying none of them is
refused too, and so is a live connection from another address. Reading is never affected.

On the Access and identity tab, under **Requests**, **Refuse changes from other pages** turns it
on:

1. **Check.** The press is judged as if the check were on already. If it would be refused, nothing
   changes and the card says why. Behind an access proxy the usual reason is that {{product}} does
   not know the address people open it by: set **Mercury's address, for links** on the Connections
   tab first. Only a
   verified person who holds the Admin right may press it.
2. **Write.** The setting `require_same_origin_writes`, in force from the next request.
3. **Record.** Who turned it on and when, in the installation's settings record.

No screen turns it off, because a session must never lower the check it came through. The operator
does that in the settings file on the host. A script that posts to {{product}} must send an
`Origin` naming the address it calls.

## Approval rights {#approval-rights}

Running a fix is any verified person's. Two things reach further, and each has a right of its
own:

- **Self-healing**: save a fix from a run, and set one Automatic.
- **Admin**: save a reusable action, add a shape to the rule for raw lines, and change this card.

A right that names nobody is held by **every verified person**. Once it names somebody, only the
people named hold it. The AI holds neither, whatever is set.

The **Approval rights** card, on the Access and identity tab, lists who holds each right. A
holder of the Admin right changes it, one person at a time:

- **Give the right** gives it to the person chosen. The list holds the people who have opened
  Mercury, so nobody is named by a typing mistake. While every verified person holds the right
  the choice reads **Only**: after it, that person is the only holder.
- **Remove** takes it from one person. On the last holder the button reads **Open to
  everyone**: the right then names nobody, so every verified person holds it.
- The Admin right names you first, and another holder removes you from it: either change made
  the other way would take from you the right to undo it.

**What a removal stops.** A fix set Automatic runs by itself only while the person who set it
Automatic holds the Self-healing right. The card counts those fixes by person and marks one that
no longer runs by itself **(stopped)**; a holder of the right sets it Automatic again.

A change is refused, with nothing written, when the holders changed after the card was drawn and
when you do not hold the Admin right. Who, when and what changed are kept in the installation's
settings record.

## Time zone {#time-zone}

Every screen draws your times in **your time zone**, kept for you as your display name is: the
server draws them, so a page never shows them in another zone first. The zone is named once on
each screen, beside the first time; hover over any time for the same instant in UTC.

On your first visit no zone is kept for you, so the page draws its times in the zone of the host
Mercury runs on, named, and sends your browser's own zone (for example America/Denver) once;
that page's times are drawn again in it, and every page after draws them in it from the start.

The **Time zone** card, on the Access and identity tab beside Display names, says the zone your
times are drawn in and where it came from (your browser, or your choice, and when).

- **Change…** opens the form. Type a time zone's name, as your system's time zone database
  names it (America/Denver, Europe/London, Asia/Kolkata or UTC), and press **Save**.
- You set your own zone only: it is how you read the screens, never anyone else's. A service
  token and a request that is not verified set none, and their pages draw the host's zone.
- A zone is refused, with nothing changed and what you typed kept in the form, when the time
  zone database does not know it; the refusal names it. Your browser's zone never replaces one
  you chose.
- If the file that holds the zones cannot be read, the card says so, nothing is saved, and
  every time is drawn in the host's zone until the file is put right.

Records are stored in UTC and drawn in your zone wherever a screen shows them (History's
"Details for the record" and an incident's The record among them); what leaves Mercury
(receipts, commits, logs, exports, a hand-over's Markdown) says UTC.

## The local account {#local-account}

An installation that listens on its own machine only (the laptop kit) has no access proxy in
front of it, so nobody is a verified person there. Its **Local account** card, on the Access
and identity tab, lets the installation's one local account sign in.

It is offered only when three things hold, and the card names the one that does not: the
setting `local_account_enabled` is on (it is off by default), Mercury listens on loopback only
(127.0.0.1 or ::1), and an account is set. The account and its password are set on the machine
itself, with `scripts/nmas-local-account set-password <name>`; only a hash of the password is
kept. Behind an access proxy none of this applies, and identity is the proxy's.

- **Sign in** takes the account's name and password. A wrong one is refused, and each failure
  makes the next attempt wait longer (2 seconds, doubling, to 5 minutes). The password is never
  shown again, logged or kept.
- Signed in, you are recorded as "<name> (local account, kit)" on everything you do, never as a
  verified sign-in through an access proxy. The name chip in the top bar shows the name (or
  the display name set for it).
- The session ends 30 minutes after its last use, 12 hours after the sign-in, or when the
  password is set again.
- **Sign out** ends it at once.

Not signed in, the name chip links here when a sign-in is possible, and says why when it is
not.

## Console servers: a port's record {#console-servers}

Out-of-band ZTP reaches a device's console through a console server ([Out-of-band ZTP](onboard#out-of-band-ztp)). NetBox says WHICH console-server port a device's console is cabled to; the **Console servers** tab says HOW Mercury reaches that port, one record per port, keyed by the port's NetBox id: its driver (**Command bridge**, an SSH console server whose forced command bridges one console chosen by a container name, or **Raw TCP**, a console port reached directly or through an SSH jump host), the host (an IPv4 or IPv6 address, or a hostname), the container name or the TCP port, the jump host and SSH port, and the NAME of a key in the credential store, never a key and never a command. The tab lists every record with its NetBox port (or says NetBox could not be read), the SSH host key held for it, and NetBox's console-server ports with no record yet, each with **Set up…**. A console server's own device and port are made in NetBox first.

**Save the record** (Add a port record…, Set up… or Edit…), as you:

1. `check`: every field is checked against the driver's: a field the driver does not hold (a container on a raw TCP port, say), a missing one, a host that is no address or hostname, a port outside 1 to 65535, a key name that is not a name, or a container name the console host's bridge would refuse, is refused, every one named, and nothing is written.
2. `write`: the record replaces the port's, under the store's lock, atomically and owner-only; a store that cannot be read refuses every write and is kept as it is.
3. `record`: the write is logged in the store with who and when; the tab's Changes card draws the last ten.

**Remove…** says what stays (NetBox's port and cables, and the key) and that a device whose console path ends there cannot be surveyed until a record is set again; **Remove port <id>'s record** forgets it, logged the same way. Nothing here contacts a console server or a device.

## Console servers: a key {#console-server-keys}

Each console server signs Mercury in with a dedicated key that Mercury makes, so no person handles a secret and none crosses the console. **Generate a key…** asks for the key's name, the user on the console host, and the paths of the bridge wrapper and its allowlist on that host (the host step's paths, filled in). **Generate the key**, as you:

1. `check`: the name, the user and both paths are checked before a key is made; a name that already holds a key is refused unless you tick **Replace** (the console host then refuses the old key once the new line is installed).
2. `generate`: a new ed25519 key pair is made here.
3. `store`: the private half is stored encrypted in the credential store under the name. It is shown nowhere, now or later.
4. `show`: only the public key, its fingerprint, and the exact `authorized_keys` line, `restrict,command="<wrapper> <allowlist>" ssh-ed25519 …`, which you install for that user on the console host: the key can then do one thing, run the bridge, which opens only a console on its allowlist.

Name the key as a port record's Key. A refused console server's SSH host key is accepted on the same tab ([Accept a new host key](rekey#console-server)).

## Diagnostics: redaction {#redaction}

Every line Mercury logs is masked as it is written, by a filter on every log handler. The
**Redaction** card asks whether that works now: it builds a test record holding secret-shaped
lines (a canary) and runs it through each handler's filters without writing it anywhere, and
counts the handlers with no filter and the redactions that failed since start-up, with when
the first and the last failed (the logs to read start at the first). **Check
again** asks again; it writes nothing. Not healthy, it is also a row on Needs attention naming
the handler and what got through: every handler gains its filter when Mercury starts, so a
restart is the remedy, then a read here to see it healthy.

## Diagnostics: drift checks {#drift}

Mercury compares each device's running configuration with its saved config on a schedule, one for
every network; what it finds is on Needs attention. The **Drift checks** card sets the schedule
and shows each network's state, its last run and its next.

1. `check`: the schedule must be one of the seven offered (30 minutes to 24 hours); a network
   turned off or on must exist. A refusal names what was sent and what is allowed.
2. `write`: the schedule is written to its store (`agent_timers.json`, the file the AI agent's
   timers kept it in before they left) and the checker re-arms; a network's
   switch is written to its drift state with who and when.
3. `record`: who, when and what changed are appended to the installation's settings record.

**Check now** starts a network's check in the background (the schedule would run it anyway,
only later) and is refused while one runs, in this process or another, naming who started it;
the card redraws when the check records its result, and what it found is on Needs attention.
Each step of the run is on [Check drift](drift-check).

## Diagnostics: in flight {#in-flight}

The **In flight** card lists every network's held devices and running operations, each with
who, its current step and how long it has held the device (a step quiet for too long reads
stalled), and, folded, what finished in the last half hour, from the receipts. It redraws when
a hold or a step moves. It is a read; **Read again** reads it now.

## Diagnostics: the app's log {#log}

The **app's log** card shows the last 200, 500 or 2000 lines of Mercury's own log, filtered by
what a line contains, read when asked and never polled. Every line was masked as it was written
(the redaction above); nothing here unmasks one. A log not written yet and one that cannot be
read are said differently.
