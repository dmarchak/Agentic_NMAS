# Notifications: how a team is told

Mercury tells a network's team when self-healing needs a person or did something they should
know: a can't-fix, a fix waiting for a person, a device held, every automatic heal, an
incident cleared, and an SDN incident nobody answered. Who is told, and about which events, is chosen on each network's
**Self-healing** tab (**Who is told**); the teams, their addresses and webhooks and the email
relay are on Settings › Installation › **Notifications** ([Notifications](settings#notifications)).
A message carries Mercury's facts and a link, never a configuration line or a secret; each
leads with its bottom line, What to do and the link, then the facts: a can't-fix's with the
problem and its impact, an action's end with how it ended, a hand-over with who handed it over
and its impact, self-healing blind or paused with what happened and what it means, and CI
disagreeing with the release that failed and that it keeps running.

![A notification of a can't-fix: the notifier finds each new can't-fix recorded in the last ten minutes and not yet told, and takes it once under the store's lock; if the network's AI analysis is on it starts it as a background call and waits for it at most 60 seconds; it then sends the bottom line and the link first (the problem, its impact and the incident's own next action), then Mercury's facts, then the analysis or its state (pending, not run, couldn't analyse), to the network's team: an email through the relay and each webhook, signed; each attempt is a row in the delivery log, a failure tried three times and then raised under Needs attention; a pending analysis that arrives later is sent on the same thread. Nothing reaches a device.](diagrams/notifications.svg)

## A can't-fix, told {#cant-fix}

After each pass of self-healing's runner, the notifier tells each new can't-fix once:

1. `due`: it finds each can't-fix recorded in the last 10 minutes and not yet told. One
   recorded longer ago than that and never taken (Mercury was not running, say) is never told
   late: its Needs attention item and its incident say "Not told, and not analysed" where the
   analysis would be.
2. `claim`: it takes it once, under the store's lock, so it is told and analysed once, however
   many of Mercury's processes look. If Mercury restarts while a notice waits (for the
   diagnosis, the flap window or the analysis), the next pass finds it taken by a process that
   no longer runs and no message sent: while its incident is still open, and within an hour of
   being taken, it is taken again and told. Its analysis is not asked again; the message carries
   the one kept before the restart, or says "couldn't analyse: Mercury restarted while this
   notice waited for it, so it is not asked again".
3. `diagnose`: for an Alert incident, it runs Mercury's own diagnosis first, read-only, and
   waits for it up to 150 seconds, so the analysis and the message both carry it. A Never
   incident is told with none.
4. `cleared`: when that diagnosis reads the symptom gone (the adjacency up at both ends, or
   every probe answered), it waits until nothing has been logged about it for the flap window
   (10 minutes by default) since it was last seen. Still gone, read again from the readers'
   stored values, with nothing new in that time, the incident ends "cleared by itself at
   <time>, nothing to do": no message is sent and no analysis is asked. Seen again in that time,
   or not read gone, it is told as below. An incident that ended nothing to heal by the time it
   would be told is not told either.
5. `analyse`: when the network's AI analysis of a can't-fix is on (a background AI feature,
   off by default, turned on in Settings › AI), it starts it. Where the network's device state
   class is also on, the analysis may ask Mercury for up to 3 read-only reads: Mercury checks
   each against the AI read set, runs the ones it allows through its reads engine (as
   Mercury's account, or the read-only account under Settings › AI's hardened choice),
   logs each answer's size and hash before anything is sent, and asks a second call with the
   answers, masked. Each read is a row on History beside the two calls, and the incident's step
   log says what was asked, refused and run. With the class off, the analysis is one call and
   asks for no read.
6. `wait`: it waits for the analysis for up to 60 seconds, never longer, so a slow model never
   holds the notice.
7. `send`: it sends the outcome and the link to the incident first, then Mercury's facts (what
   was detected, Mercury's diagnosis by each hypothesis's rule, the ends it read and its
   strength, then the steps tried and their results), then the analysis, or its state
   (pending, not run, couldn't analyse), to every destination of the network's team that is
   verified and on. A diagnosis not finished in time is said so, and follows as its own event.
8. `follow_up`: when a pending analysis arrives, it is sent on the same thread.

The email's subject is the incident's title: "[Mercury] <the problem> (<network>): could not
fix" ("[Mercury] edge1: telemetry streams 101 and 102 lost: could not fix"; the network left out
where beside the title the subject would pass 69 characters, a header never folded). Its first
three lines are the bottom line, as the incident's page draws it: the problem and its impact
("edge1: telemetry streams 101 and 102 lost. Mercury can't see edge1's interfaces or CPU; traffic is
unaffected."), **What to do**, the incident's own next action, the one its page offers ("Start
AI troubleshooting, on the incident's page"; where the page offers nothing to press, what the
decision's kind says to do), and **Open in Mercury**, the incident's own page (`/v2/incident/<id>` on its
network, [An incident's page](incident)), which draws the incident's stages from its step log
after any restart. One function builds that address, so a can't-fix's email, an action's end
and their webhooks all link the same page. Then the facts: what happened in full (when, and
who the change's log line names), the **Outcome**, what Mercury decided, said once, what was
detected and when, the fix kind, Mercury's
diagnosis, then **What Mercury tried**: every step the incident's record holds, in order, as
the device page's stepper labels it ("Read edge-b", "Decide"), the steps recorded in one
minute on one line with that time, each with its result in words ("done", "failed", "not
fully done"). A step a guard or hold stopped, working as designed, says the hold in plain words,
never "failed" ("Find approved state: Self-healing won't write to edge1 until its saved config
matches intent (2 lines differ)."). A step that ended done is said by its label alone, and a
step whose words would repeat the outcome by its label and result, since the Outcome line says it once; what each step
recorded is on the incident's page. Then the AI analysis or its state, and when the email was
sent.
The email says it all in plain words: a platform by its name (IOS-XE), never a code key, a
log's mnemonic or the AI's model. When a removal Mercury would need is not measured on the
device's platform, the email says so and nothing more: measuring it is not a screen in Mercury
yet, so the email names no command to run.
Every time is in the time zone of the host Mercury runs on, named once on the last line ("Times
are in …"); a time on the other side of a daylight-saving change says its own zone beside it.
People are named by their display name, never by their sign-in identity; in anything the
analysis is sent, each person is a stable label ("person-3f9a1c"), never their identity or
name, and any address left in the request is replaced by its label before it leaves. With the address Mercury is reached by not set
(Settings › Installation › Notifications, the Email relay card), the link is the page's path
alone, and the email says why.

A can't-fix is told once per incident: an incident still standing on its decision and judged
again later ([Standing](heal#standing)) is never told a second time. Nothing in self-healing
reads the analysis or the notice: they are for a person.

## An action's end, told {#actions}

Self-healing's actions (a port bounce, an OSPF adjacency reset, a BGP session clear and an
approved dampening change; [Self-healing](heal#actions)) each end in their own job, often minutes
after the can't-fix that led to them was told. A heal to intent that put a device back by itself
(automatic, healed and verified) is told the same way, under **every automatic heal**; any other
end of a heal to intent stands on its incident, whose can't-fix is told. A fix that waits for a
person (a proposal, not yet approved or declined) is told once, under **a fix waiting for a
person**, What to do the words its Needs attention item's action says ("Review the fix for …,
then approve it … or decline it with a reason"); once approved, its own end is told as above.
A device self-healing holds until a person resolves it (NetBox marks it observe-only, or it is
a host) is told once, under **halted or held**, in its Needs attention item's own words, What
to do that item's action ("Open edge1, which Mercury only watches"); a hold of many devices changed at
once is told once for the network, on its newest incident. An incident whose team was told
something to act on (a can't-fix, a fix waiting or a hold) is told once more when it closes, under **cleared**, in the close's own words ("The
incident on edge1 closed: …"), What to do "nothing"; one never told, because it healed or
cleared by itself, is not told closed either. Each is told once,
on that incident's thread, so it arrives under the first message:

1. `due`: the notifier finds each action that ended in the last 10 minutes and is to be told:
   every end a person must look at, and an end that worked only when it was automatic (an
   approved action that worked is the approver's, and is not told); and each fix waiting, hold
   and close of the last 10 minutes not yet told.
2. `claim`: it takes it once, under the store's lock, however many of Mercury's processes look.
3. `send`: it sends what the action acted on and how it ended ("edge1 GigabitEthernet4 bounced,
   still flapping: ... a dampening change waits for a person"), the decision that chose it, its
   steps and their results, as the stepper says them, and **What to do** in the words of its
   Needs attention item, then the link to the incident's page, the same page a can't-fix links.
   The program's lines are withheld, as a can't-fix's are.

Which event it is sent as decides which teams are told, by their choices under **Who is told**:

- **can't fix**: a bounce still flapping, its adjacency not formed, not verified, reverted by
  its timer, repaired, NOT RESTORED, or nothing sent; a clear whose session did not come back,
  that reset its session, not verified, refused by the device, or nothing sent; an approved
  dampening rolled back, NOT RESTORED, not verified, or nothing sent (none of them halts the
  network since 2026-11-17);
- **halted or held**: a device held until a person resolves it, a hold of many devices at
  once, and SDN AUTO turning itself off (below);
- **every automatic heal**: an automatic bounce that ended bounced and stable, or an automatic
  clear that ended cleared, sent as "an action taken, verified"; and each detection SDN AUTO
  answered (below);
- **a fix waiting for a person**: a proposal not yet approved or declined, and an SDN incident
  left unanswered (below);
- **cleared**: an incident its team was told something to act on, closed.

## An SDN incident nobody answered {#unanswered}

An SDN incident awaiting a person on SDN › Responses longer than its network's escalation time
(**SDN: incident escalation (minutes)**, 15 unless set on the network's Settings) is told to the
network's team, as "an SDN incident is unanswered", under the **a fix waiting for a person**
choice. It says what was seen, from where, how long it has waited and the response proposed, and
links the incident. It is told once: an attack from several sources is one message, and one whose
delivery failed is the delivery log's row and Needs attention's, never sent again at each read.
A network that names no team for that choice tells nobody, and the incident's row on
[Needs attention](needs-attention) says so; a team named while it still waits is told then.

## What SDN AUTO did {#sdn-auto}

While a network is in SDN AUTO, Mercury may answer a detection with nobody pressing, so its team is
told each time, under **every automatic heal**: what was seen, from where, the action, and how it
ended (read back on the switch, taken back off it, or not). If the answer was wrong, remove its flow on
SDN › Flows, which the message links. When AUTO reaches one of its own limits and turns itself off,
the team is told why, under **halted or held**: a person confirms each response until one turns AUTO
on again. Each is told once, and only for what happened in the last day.

## Where it goes {#destinations}

- **Email**, through the installation's relay, to each verified address of the team. With no
  relay host set, no email is sent, and the card says so.
- **Webhooks**, each a receiver's URL: the generic format is JSON with an HMAC-SHA256 signature
  over its timestamp and body, so the receiver can check it came from Mercury.

Each destination is verified before it receives anything: an address or a webhook is added off
and sent a code, which a person reads where it arrived and types back on its team. **Test send**
sends one message now.

## The delivery log {#log}

Every attempt is a row in [History](history), kind notification: its channel, its recipient
masked to its domain (a webhook to its host), its outcome and its error. A failed delivery is
tried three times, and then raised under **Needs attention** with its error, until the next
delivery to that destination succeeds or a person acknowledges it. A notice that was not
delivered is never shown as sent.
