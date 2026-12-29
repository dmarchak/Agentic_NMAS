# Deploy a change

A deploy moves a device toward its committed intent: it sends the lines intent has and the
device lacks, checks the device is still working, and records what landed. It changes the
device's running configuration, its startup configuration (saved only once verify passes;
held for a person when verify does not pass),
its saved config in the list's repository, and the deploy record.

![The deploy in three bands. In the tool, the plan reads the committed saved config and committed intent and builds the exact program, which a person confirms; the run then reads the device, sends the program over SSH, reads the device again on a new session and verifies; the batch commits one saved config and writes a receipt per device. A failed verify sends an undo program back to the device.](diagrams/deploy.svg)

## Before the deploy: the plan

You change intent and commit it (the Intent tab's **Edit**, see
[Edit a device's intent](edit-intent)). Then you open the plan from one of three places: **Plan a deploy…** beside a device's name on its
v2 page, whose card plans that one device (the same plan, drawn in place of the tab, the
stages shown as they run; a link that opens the device's page at its Deploy card, such as
**Deploy intent…**, draws the page at once and the card plans once the page has drawn:
"Planning the deploy: rendering <device>'s committed intent against its last capture…"); the v2 Devices list's selection bar, **Plan a deploy for the ticked devices…**, which
opens Devices › Plan a deploy with them (every device's whole committed intent, one preview in
a rollout order you set, one confirm, the batch run as a job); or Monitoring > Coverage's
**Deploy missing templates…**, which plans every missing profile line and the IP SLA probes
committed to intent for the devices you tick (see
[Monitoring templates](monitoring-templates)). The monitoring profile's lines alone are
planned by **Apply monitoring profile…** on a device's Monitoring tab, or Needs attention's
**Preview the apply…**. A deploy of one device's intent also opens from Needs attention's
**Deploy intent to <device>…**, and from onboarding's **Deploy its intent…**; a change across
ticked devices runs its own deploys, a canary then batches ([Plan a shared settings change](fleet-change)).
The page asks the server for the plan
(`/v2/device/<device>/deploy` for one device, `/v2/monitoring/apply/preview` for several), and
the server answers from git and the credential store. Planning opens no device session:

1. **Read the committed saved config.** Read: the device's saved config as committed at HEAD in the list's
   repository (never the working file), and the device's row in this list's inventory for its
   platform. Sent: nothing. Recorded: nothing. The saved config is the capture the program is
   computed against; a saved config nothing committed, or one committed without a `Source:`
   trailer, refuses the plan by name.
2. **Render intent.** Read: committed intent (`host_vars/<device>.yml` at HEAD), the network's
   committed shared settings the device takes (network, site, role, tag, merged under it; see
   [Intent (shared settings)](intent-layers)), the network's monitoring profile (merged in under both,
   the device's own value winning), the template the device is
   bound to in the network's library and that template's approval record, and the secrets
   intent names, from the credential store into memory only. Sent: nothing. Recorded: nothing.
   A device with no committed intent, or only onboarding's bootstrap intent, is refused here,
   because rendering its status quo as its goal would plan nothing and report success; a
   render still holding a mask, or one that would rewrite an account the device holds, is
   refused too.
3. **Compute the program.** Read: the render and the saved config. Sent: nothing. Recorded: nothing.
   The program is each line the render has and the saved config lacks, preceded by its full section
   chain (`interface …`, `router ospf …`), one `exit` per open level, never `end`; then any
   running IP SLA operation intent changes, deleted and defined again (the device refuses to
   edit a running one), refused naming the probe on a platform where that delete has not been
   measured; then any removals you selected ([Remove lines](removal)), last. This exact list, byte
   for byte, is what will be sent.
4. **Attribute every line.** Read: the previous committed intent, rendered against the same
   saved config; the device's own intent rendered alone; for a line pending before your edit,
   the device's last five saved configs; and, for each of the shared settings it
   takes, its own intent rendered with the shared settings up to that one, and the commit that
   last changed each one's file. Sent: nothing. Recorded: nothing. Each line is labelled from
   your edit, restoring a departure (a line the device had at one of its last five saved
   configs and has lost since, named with the capture that first lacked it and its source),
   already pending before it (an earlier edit never deployed), from shared settings (named, with its
   commit: the first whose render sends the line), or from the monitoring profile, because merge-only
   sends every missing line and you should see what rides along.
5. **Check the gates.** Read: the template's approval, the render's report, the receipts (how
   often each flagged line was authorised on this device before; a fix's run that left the
   configuration as before, or whose port tripped again, authorised nothing), the rolled-back
   record and
   the device lock. Sent: nothing. Recorded: nothing. Each gate is drawn by name: template
   approved; committed intent; the template reproduces the device; every line modelled or
   acknowledged; printable ASCII; lines needing a reason: the dangerous ones (`shutdown`,
   `no ip address`, `no router ospf|bgp|eigrp|isis`, `reload`, `erase nvram`,
   `crypto key zeroize`), each authorised by its exact text with your reason, and every line
   ticked for removal, whose reason is the one you type beside its tick. While a line
   still needs its reason, the Deploy button is drawn disabled, and the card names the line;
   as you type, this check reads "checking" and, a moment after your last key, the card's
   checks are planned again with your reasons, so it reads pass (and Authorised lines counts
   the line) or fails naming why; Deploy is offered only while every reason box holds text
   and no check is drawn failing, and pressing it plans again with your reasons as typed
   (below);
   blocked change (the program does not re-send
   a change that was rolled back); and no other operation holds the device. Two more are
   checked at apply: the device and its stored capture are unchanged since the preview (the
   capture by its hash, the device by reading it before anything is sent; see `pre_snapshot`
   below), and no credential changes.

A dangerous line is one that can cut the device or its users off, or hand out a command that
can: `shutdown`, `no ip address`, `no router` of a routing process, `reload`, erasing the saved
configuration or the device's keys, and a `privilege` line that gives accounts below level 15 a
command that is not a read (`privilege exec level 1 reload`). The read-only account's own
`privilege` lines give it reads alone, and need no reason.

To authorise a dangerous line you tick its box and type a reason (at least three words, not a
copy of the line); typing it redraws only the card's checks, operands and authorisation note,
never the box you type in, so you can type one reason after another, and the device is
planned again with them when you press Deploy, so its hash covers each reason.
The confirm is bound to a hash of the program and its authorisations. The apply recomputes it, and if the
stored saved config, the intent or the template moved before you confirm, it refuses that device
with nothing sent, saying which side moved. **The device itself is compared only at apply**,
at `pre_snapshot`: the program is computed against the stored saved config, and a change made on
the device since its last capture is found there, before anything is sent, and the device is
skipped as drifted. Save its running config first, then preview again (see
[Save running config and Save all configs](capture)). When the last drift check already found
the device changed, the card says so under What, before the plan, with the run's words and
time and **Save <device>'s running config…** beside it, which opens the capture card in place.

## Confirm and apply {#confirm-and-apply}

You press the card's **Deploy N line(s) to <device>** (or, for several devices, the batch
Apply's confirm). The device card posts its form, each reason as typed when you pressed, with
the program it drew (its hash without the reasons, and its capture's), to
`/v2/device/<device>/deploy/confirm`, which plans again with those reasons: if that is the
program drawn on the same capture, it is confirmed by the new plan's hashes, the reasons in
them; if anything moved, nothing is sent and the card draws the plan as it is now, naming what
moved (the capture, each line now sent or no longer sent, the lines ticked, the declared
effects). The batch Apply posts the hashes it was shown, carried in the card it drew (never
fetched again), to `/v2/monitoring/apply/confirm`. Either starts the apply as a job. The apply
needs a verified person: the request's Cloudflare Access assertion, checked, from a trusted
peer. That person is the actor recorded everywhere below.

When the device card cannot be confirmed (a reason still owed, nothing to send, a failing
gate, or the device held by another operation), it says why in place of the confirm and
offers **Preview it again**, which plans afresh; a refused confirm offers it too. Every
operation card on the device page (capture, persist, accept new host key, restore, rotate) uses the same
words for the same thing: nothing is sent by it, and the new preview is read as it is now.

1. **Recompute and compare.** Read: each device's committed saved config, intent, profile and
   template again. Sent: nothing. Recorded: nothing. The program is rebuilt and its hash
   compared with the confirmed one, and the stored saved config's hash with the confirmed capture
   hash; a mismatch refuses that device alone, naming both hashes.
2. **Hold the devices.** Read: the device lock. Sent: nothing. Recorded: a lock per device
   (a file lock the kernel releases if the holder dies), held until the receipts are written. A
   device another operation holds is refused by name, never queued.
3. **Prepare each device.** Read: the render again, with real secrets in memory. Sent:
   nothing. Recorded: nothing. The mask and credential checks run again, every selected removal
   must carry a reason of the right shape, and every addition must be a line of the render
   (merge-only). A device with nothing to send is read once over SSH (`show running-config`)
   so it counts as measured, and its pipeline does not run; that read is compared with the
   stored capture as `pre_snapshot` compares its own, and a device that differs is skipped as
   drifted.

## The run, stage by stage

Each device with something to send runs one pipeline, on its own SSH session pool, closed when
the run ends. Its stages, in the order the code declares them:

1. `netbox_query`. Read: the device's NetBox record and interfaces over NetBox's API, only
   when NetBox's URL and token are set. Sent: nothing. Recorded: whether NetBox was available,
   in the audit entry. On this path nothing it reads changes the program, and a NetBox that
   does not answer never stops a deploy.
2. `template_render`. Read: the confirmed program. Sent: nothing. Recorded: nothing. Nothing
   is rendered again: the confirmed list is the only thing that may be sent, and an attempt to
   replace it raises.
3. `ci_gate`. Read: the program. Sent: nothing, and no session is open yet. Recorded: nothing.
   Every line matching a dangerous pattern must be authorised by its exact text with a reason
   of the right shape; this local check runs on every path, whether or not a hash was compared.
4. `pre_snapshot`. Read: the first SSH session, to the device's management address with the
   credential its inventory row holds: the neighbour tables of every routing protocol the
   device answers for (`show bgp all summary`, `show ip ospf neighbor`,
   `show ospfv3 neighbor`, `show ip protocols` for RIP and others), the interface states,
   `show ip route summary`, and `show running-config`. Sent: nothing. Recorded: the running
   configuration as the pre-change snapshot, for a rollback, kept on the run and written to
   the `pre_change/` folder of the list the deploy carries. A device that cannot be read
   reliably here is refused with nothing sent. **The running configuration is then compared
   with the stored capture the program was computed against** (section by section, the
   saved config's header, the device's banner and its self-signed certificate left out). A device that differs was changed
   since its capture: it is skipped as drifted with nothing sent, and its result names how
   many lines are only in the capture and only on the device, the first few of each, masked.
   Save its running config, then preview again. A running configuration that cannot be read cannot be
   compared, so that device is refused with nothing sent.

   **One narrow exception: new hardware.** A NIC added to the device since its capture prints
   its default block, and the capture lacks the interface; capturing would record that as the
   saved config. The device goes on, its device-only lines accepted, only when every line found only
   on the device meets all three conditions, and nothing is only in the capture:
   - the interface is absent from the capture entirely. An interface the capture has, now at
     its defaults, is someone defaulting it, and is refused;
   - its block is exactly the platform's measured default for an interface nobody has
     configured, every line in order. One line more refuses. Measured only for IOS-XE
     GigabitEthernet on the C8000v, 17.06, so every other platform and interface type refuses;
   - the confirmed program configures that same interface. A default block on an interface the
     program does not touch is refused.

   The receipt names the interface and the accepted lines (`new_hardware`). The capture
   recorded after verify becomes the saved config, which withdraws the device's pending drift item
   and answers its drift-check row. Anything else is refused as above, in the same words.
5. `config_diff`. Read: the program and the pre-change running configuration. Sent: nothing.
   Recorded: the counts, in the audit entry. It compares each program line's text with the
   running configuration's lines (by text, not by section) and refuses a program whose every
   line is already present, or one adding more than 200 lines. With no running configuration
   it is skipped. Then **the protected set**: on a network whose devices come from NetBox, no
   program may change an interface or VLAN NetBox marks as protected (the interface holding
   the device's management address, anything tagged `mercury-protected`, and what derives
   from them). Read: the network's committed NetBox export (NetBox itself when none is
   committed) and the running configuration read before the change. A line the program sends
   in a protected interface's or VLAN's section is refused unless that section already holds
   it, under the same parents (a default too: the program sends one only where the device
   holds something else), and so is a `no` or `default` naming one, and an `interface range`
   on a device with a protected interface; the refusal names the object, why it is protected
   and the line, and nothing is sent. A set that cannot be read refuses, and so does a device
   the export does not hold yet (export NetBox again). A batch reads the set once for all its
   devices. A network whose devices are not NetBox's has no protected objects, and nothing is
   refused here. The rollback is not asked again: it puts back only what this run sent. Last,
   before anything is sent, **the links' planned window**: when the
   program changes an interface (any line in an `interface` section, or a `no interface` or
   `default interface` line), or a routing process's line moves an adjacency on one (a
   `passive-interface`, a `network … area`, a `neighbor … shutdown` or removed neighbor, a
   process shut or removed: the interfaces it runs on, from committed intent), Mercury records
   a planned window naming the device, those interfaces and the far end of each link, the other device committed intent puts on the
   same IPv4 or global IPv6 network. Read: committed intent, and the device's hold (the
   window is recorded as the person running the operation). Recorded: the window, in the
   planned-restart record, for up to 10 minutes; it ends when the run ends, and History shows
   it as "Planned window declared (links taken down, nothing restarted)". It restarts
   nothing: the device's own alerts are not silenced and a restart of it during the run is
   still unplanned. What it does is keep the far ends' drops quiet: the far end's logged
   adjacency drop, its link's transitions and self-healing's planned-work guard read as the
   deploy's expected effect until the window's end plus the settle margin of 19 minutes,
   never a row or an incident. When the program shuts an interface that is Mercury's only
   path to other devices (Expected effects' "Mercury loses its path to …"), the window names
   those devices too, as expected unreachable: the device page, Devices and Topology draw
   each "Unreachable as expected" while it does not answer, and Needs attention holds its
   unreachable row until the window's end plus the settle margin. The window ends with the
   run, so a device still cut off after that is raised as overdue, naming the deploy. A
   program that changes no interface, or whose interfaces committed intent puts no far end
   on and that cuts off no device, needs no window, and the result says which. When
   committed intent cannot be read, or the window cannot be recorded, the run stops here and
   nothing is sent, naming why. A far end whose device carries NetBox's tag
   `mercury-hands-off` stops it too: no operation on another device may take that device's
   link down or reset its adjacency, whichever operation's window names it ([Reload](reload)).
6. `deploy`. Read: the device's replies. Sent: `enable`, then the program in configuration
   mode on the pooled SSH session; NOT saved to startup yet (`save_startup` does that once
   verify passes, so a change that fails verify never reaches startup). A reply line such as `% Invalid input`
   or `ERROR:` stops the push. NETCONF is used instead only where the platform map and the
   `netconf_enabled` setting both allow it, falling back to SSH on a NETCONF error. Recorded:
   the time the push ended, for the BGP watch. Nothing is negated except a re-created IP SLA
   operation's delete and a removal you chose.
7. `post_snapshot`. Read: the push's session is closed and a NEW one opened; the same facts as
   `pre_snapshot`, `show running-config`, and `show vlan id <N>` for each VLAN the program
   configures. Sent: nothing. Recorded: nothing yet; verify and `save_golden` use it.
8. `verify`. Read: the two snapshots, and the device again while it waits. Sent: nothing.
   Recorded: what it compared, for the receipt (how the interfaces were compared, by name or
   counted; the settle an unexpected loss was given; whether verify failed at once), said in
   words on the result. The card's "What verify checks" lists, before you confirm, each check
   by the object it reads, what it expects and when it reads; a device adjacent to one
   neighbour twice (over a shared segment and a point-to-point link, say) has a check for each
   adjacency, by its interface, since Verify counts the neighbour table's rows and losing either
   fails it. Interfaces are judged first, by name, against
   what the program intends: one it shuts going down is its effect, never a loss; one it did not
   touch going down is an unexpected hard failure, given a short settle (10 s by default, one
   installation-wide window networks inherit) and then failed at once, without waiting out the
   windows and hold time below; one it brings up (`no shutdown`) must be up within the
   interfaces' window. A read that named no interface is counted instead, and the receipt says
   which comparison ran. The plan's Expected effects name, before you confirm, the adjacencies
   the program drops on purpose: one on an interface it shuts, a BGP session sourced from one
   or to a peer on its subnet, every RIP source on a shut interface's subnet where intent runs
   RIP, every RIPng next hop on a shut interface intent enables RIPng on, and each adjacency a
   routing-process line ends with no interface shut: a `passive-interface`, a process's
   `shutdown`, a removed `network … area` or process, a BGP neighbour shut or removed (all
   read from committed intent; a `no passive-interface` or an added `network` drops nothing).
   Verify leaves exactly those out of its neighbour comparison: OSPF and BGP
   by the peer's identity, RIP's sources by the shut subnet and RIPng's next hops by the shut
   interface, as the device prints them; an OSPF adjacency whose identity intent does not give
   (no explicit router-id) is still compared, and its loss still fails. An interface the
   program shuts must be down. What the program cannot show, you declare on the card, each with
   your reason, and the declarations are in the confirm's hash and the receipt: **an adjacency
   moves** (one the program drops, to an interface it brings up with OSPF on it) must re-form
   on that interface within its protocol's settle window, or verify fails, naming where it
   formed instead or who formed there in its place; **a session ends** (decommissioned at the
   far end) is expected to go; **routes are expected to change**, and a smaller route table is
   recorded, never a failure. A neighbour nobody declared forming beside the expected ones is
   a note in the result. A neighbour lost, in any protocol read before
   the push, is waited out for its settle window (by default OSPF 45 s, BGP 60 s, RIP 90 s, others 45 s)
   and fails only if it persists; a count still rising is reported as not yet converged. The
   route table must keep 90% of its routes, re-read for up to 90 s; BGP is read once more no earlier than its configured hold time after the push
   (180 s when none is set), except for a program that touches only management sections
   (terminal lines, logging, SNMP, NTP, banners, users, the management sources,
   `ip tftp|ssh source-interface`, and command privileges, `privilege exec`), which no session
   depends on, and one whose every other
   line is cosmetic (an interface's `description`, an `alias`, `logging buffered`, a banner,
   SNMP's location or contact), which no session can depend on: the result says the hold
   was not waited and why. A program with any other line waits the whole hold. In that
   read, each BGP neighbour the program adds is found by its address: one not Established
   means verify does not pass, and nothing is rolled back for it, as for a protocol intent
   declares and the device lacks (the preview lists each added neighbour). A change that
   can stop OSPF's hellos matching (an interface's OSPF authentication, timers, area or
   network type; a filter, VLAN or encapsulation on an interface; a key chain) leaves the
   neighbour reading FULL until the dead interval passes, so OSPF and OSPFv3 are read once
   more that long after the push (40 s, or the longest configured), and a neighbour gone by
   then fails verify. A link changed on both ends is read again the same way. Every
   new line is read back from the configuration read after the push, whatever the program
   touches; a `vlan <N>` line and the `name` under it are read where a switch keeps them,
   `show vlan id <N>` (one read per VLAN after the push: a switch in VTP server or client mode
   prints no VLAN in its configuration), and must show the VLAN, named as sent. An account's
   line (`username <name> … secret|password …`, or the enable secret) is read for what can
   be read, since the device stores its value in another form: the account there, with the
   privilege sent, and a secret of the kind the device makes from it (type 5, 8 or 9 for a
   `secret`, 0 or 7 for a `password`); its value is never compared or shown. Removals must
   read back gone, and re-created IP SLA operations as intent defines
   them. A failure triggers a rollback. A protocol intent declares that the
   device was not running before and is still not up, a read that could not be trusted, or a
   new line not read back makes verify not pass, without a rollback: undoing the change cannot
   fix those. The result's verify line is the receipt's own decision: "Verify did NOT pass",
   with each cause (a sent line not read back is named, masked: "3 sent line(s) did not read
   back: …"), and the card's headline says the deploy was done and its verify did not pass;
   it never reads "Verify passed" while the receipt records otherwise.
9. `save_startup`. Read: verify's result for each device. Sent: `write memory`, on a fresh SSH
   session, to each device whose push completed AND whose verify passed; nothing to any other.
   Recorded: whether each saved; the result says "Saved to startup after verify". A device
   whose verify did not pass without failing (a protocol intent declares not up, a read not
   trusted, a sent line not read back), or recorded no verify at all, is not saved: its save
   is **held** until a person decides, recorded as its own state, and the result says "Held,
   NOT saved to startup: verify did not pass (…)" with verify's own words, then that Persist…
   on its device page saves it, and that Revert intent… and then Restore intent… roll it back
   ([A change whose save was held](revert-retry#held-save)); the card offers Persist… and Revert
   intent…. Until one is done, startup holds the device as it was before the change, so a
   reload returns it there. A hold starts no rollback and is not a failed save. Needs
   attention keeps a row for it (a warning, its button Persist on the device's page) until a
   save of the device reads its startup config back saved (Persist, or Save) or a later
   deploy finishes clean. A receipt recorded before the hold says "Saved to startup, although
   verify did not pass", as it did then. The confirm says the save waits on verify. A save that
   fails leaves the change running and NOT in startup (a reload would lose it): said in the
   result, never rolled back over, since the change itself passed. Needs attention keeps a
   row for it whose button opens Persist on the device's page, until a save of the device
   reads its startup config back saved (Persist, or Save) or a later deploy finishes clean.
10. `save_golden`. Read: `post_snapshot`'s running configuration. Sent: nothing. Recorded: the
   capture, staged in `.nsot/staging/post_deploy/` and handed to the batch, which commits once
   for every device (see [What is recorded](#what-is-recorded)). It runs when verify did not
   fail, and records nothing for a device rolled back, with no post-change read, or whose
   save to startup was held because verify did not pass: that device's saved config stays the
   last verified one, so it never holds a line verify refused.
11. `audit_log`. Read: the run's results. Sent: nothing. Recorded: a JSON entry,
    `pipeline_audit/tpl-<device>.json` in the data directory: stages, push results, the
    snapshot counts, verify and whether a rollback ran, without the program. It is written
    whatever happened, and the next deploy to that device overwrites it; the receipt is the
    durable record.

## When verify fails: the rollback

A failure in `deploy`, `post_snapshot` or `verify` starts the rollback on a device where a push
was attempted, including one whose push failed half-way:

1. **Read what landed.** Read: `show running-config` on a fresh SSH session, compared with the
   pre-change snapshot section by section: a line is new only if the device did not hold it
   under the same headers. Sent: nothing. Recorded: the lines that landed and the lines lost,
   in the result. A push that completed rejected nothing, so everything it sent is undone; on
   a push that stopped part-way, what landed differs from what was sent, only what landed is
   undone, and a line the device rejected is reported as never applied.
2. **Build the undo.** Read: the pushed program, the snapshot and what landed. Sent: nothing.
   Recorded: nothing. An old line is sent back where the change replaced it, a new line is
   negated where there was none (an interface's access group or IPv6 traffic filter is one
   setting per direction, so a new list applied inbound replaced the one held inbound, and
   that one is sent back), a section the push created is removed by one negation, a
   removed line is put back verbatim, and a re-created IP SLA operation gets its old
   definition back. A command the device keeps several of, one line each (`ntp server`,
   `logging host`, `ip route`, `ipv6 route`, `ipv6 address`, `ip helper-address`,
   `passive-interface`, a RIP `network`, and the flags sharing a first word such as `ipv6
   cef`), replaces nothing: an added one is undone by its own `no` form, and the ones the
   device held are left alone. A line naming an instance the device held, with other
   options, sends the held line back instead, and nothing is negated beside a
   `passive-interface default`. Every undo line must answer something the push sent, and the
   undo is exempt from the dangerous-line gate, since undoing `no shutdown` is `shutdown`.
3. **Send it.** Sent: the undo in configuration mode on the pooled session, NOT saved: a
   change is saved only once it passes, so startup still holds the device as it was before
   the push. Recorded: nothing yet.
4. **Read it back.** Read: `show running-config` on a fresh session; the undo is computed again
   against it, and "nothing to undo" is read back too before it is said. Sent: nothing.
   Recorded: the outcome, by name: restored, nothing to undo,
   incomplete (with what remains), sent but unverified, failed, or not attempted (no
   pre-change snapshot). Where a pushed line is still there beside an old line of the same
   setting the undo sent back, and its command is not one Mercury knows the device keeps
   several of, incomplete names the pushed line and says so: re-sending the old line did not
   remove it.
5. **Block the change.** Recorded: the device's current intent commit and the failed additions,
   in `.nsot/rolled_back.json` in the list's repository (or, once the Rollback blocks store is
   moved to the records database, there). The next plan refuses while those
   lines would be sent again, until you revert the intent or lift the block with a reason.

## What is recorded

After the last device, in this order:

1. **One saved config commit for the batch.** Read: the captures the devices handed back, and the
   inventory. Sent: nothing. Recorded: one commit in the list's repository naming the devices
   that succeeded, with `Source: pipeline`, `Actor:` you, `Actor-Verified: access`, a
   `Program-Hash:` per device, `Failed-Devices:`, `Intent-Match:` and the `Baseline:` decision,
   and a `golden/<device>/<time>` tag per changed device. It is tagged `baseline/<time>` only if
   every inventory device was targeted and succeeded (or, outside the deploy, stands at its
   committed intent by its saved config and the last drift run), every capture matches its committed
   intent, and no program cut Mercury's path to a device: a device Mercury can no longer reach
   is not shown at its intent, so that deploy's `Baseline:` says it was denied and why. When no
   device succeeded, nothing is committed. A device whose saved config departs from its
   committed intent is named in the result's What it did not do ("Not at its intent", with the
   lines on the device that intent lacks and the lines intent has that the device lacks), and
   the result is not drawn green: what was sent landed, and the device is still not at intent.
2. **Publish.** Sent: the commit to the list's remote, by `git push` where a remote is set, and
   each changed saved config, masked, to the S3 archive where one is configured. Recorded: the push's outcome, which the Remote
   card and Needs attention read. The post-commit hooks run in the background and never hold
   the commit. A commit that changed a saved config also wakes the Prometheus targets keeper, which
   rewrites, from the committed saved configs, each Prometheus's own target files: Default's for
   the networks that inherit it, and a network's own for a network with its own Prometheus,
   each in the targets directory that network's settings name, changing only files whose
   content moved.
3. **Write the receipts.** Recorded: one masked row per device, sent, failed or refused, in
   `deploy_receipts.jsonl` in the list's data folder (or, once the Deploy receipts store is
   moved to the records database, there): the program, its hash against the
   confirmed one, you, each authorisation's reason, the checks verify ran, the rollback and the
   commit. Each device's row is written the moment that device finishes, marked **commit
   pending**, and here a second line names it and fills in the batch's commit (or that it
   recorded none); a device refused before it started gets its whole row here. So a restart
   or a crash in the middle of a batch still leaves a receipt for each device it reached.
   Every screen draws a row still pending as PENDING, never as done; when its process ended,
   Needs attention's "did not finish" row names it. The result on screen is drawn from these
   rows, and the device page's History tab reads them back. Then the device locks are
   released.
4. **Watch it and its neighbours for ten minutes.** Read: nothing on a device; the network's
   incidents, and committed intent for which device is cabled to which. Recorded, once, on each
   receipt that sent something: every problem that opened on the device or one cabled to it
   since the run began, or that a new symptom there joined, and what was watching (the devices'
   logs, Grafana's alerts, neighbour sessions). With none it says "Quiet", naming what was
   watching, and never that all is well. A watcher that had not read to the end of the ten
   minutes is waited for a little longer, then named. Where self-healing is off no problem is
   recorded, so it says "Not watched". The run's row on History draws it as **After it**.
   Nothing is undone by it: a problem it names is on Needs attention or its incident's page.

## Many devices at once

A batch deploys one device after another (`deploy_max_workers`, default 1), in the order the
confirm lists them: on Devices › Plan a deploy and
the monitoring profile's Apply, the order you set by dragging a device's grip or with Earlier
and Later, which changes the page and plans nothing (no device's program or hash depends on
its place); on Coverage's Deploy missing templates, the order Earlier and Later plan again.
Leave out plans again on every one of them, because it changes what is confirmed. The order is
not in any hash: the confirm sends it as the list shows it, the server refuses one that is not
exactly the confirmed devices, each once, and the job and the receipts record the devices in
it. A device refused at apply is skipped and the rest
proceed. The batch runs through the same rollout engine every batch deploy runs (the
operator, 2026-11-14): at its first failed device the circuit breaker trips, that device is
rolled back, the remaining devices are not attempted, each saying so, and the team is told
through the network's Who is told, with what the failed device's rollback achieved. With more
than one at once (`deploy_max_workers`), the devices already running beside it finish, each
verified or rolled back, and no other begins. A restore of several devices runs the same way.
A failed device is one that
did not end deployed with its verify passed: a push the device rejected, a refusal on the way to
the device, a verify that raised, or a verify that did not pass (intent unmet, unreadable after
the change, a sent line not read back). A drifted device (its stored capture moved since the
preview, or the device changed since its capture) is skipped with nothing sent and does not
count. Sequential on purpose: a bad
change stops after the first devices it breaks, instead of reaching the whole fleet at once.
The Apply runs as a job, answering at once and drawing each device's start and finish as it
happens.

## Both ends of a link: the paired deploy {#the-paired-deploy}

A change to both ends of a link (a description, a trunk's VLANs, an OSPF setting), drafted in
words as one draft and committed as one commit (see
[Change it in words](intent-in-words)), is deployed as ONE change: **Deploy both ends…** on the
commit's answer opens Devices › Plan a deploy with both devices ticked and the link carried
(`/v2/monitoring/apply?scope=intent&pair=<device>:<port>,<device>:<port>`). The plan is the
batch's own: each device's exact program, one preview and one confirm by hash, as a verified
person. The page says the link, what verify will read across it, and that either end failing
rolls both back; a device cannot be left out of it, and the plan is not offered when the
devices are not exactly the link's two ends, when an end's interface is not in its device's
committed intent, or when either end cannot be deployed now (both ends, or neither). The
rollout order is Mercury's, not the person's: the page states it with its reason (for
example "edge2 first: Mercury reaches edge2 through edge1 GigabitEthernet4, the link being
changed"),
and draws no grip, Earlier or Later. The confirm posts to
`/v2/monitoring/apply/confirm-pair`, which checks the same again, the order with it, and
starts the apply as a job. Its steps, in the order the code declares them:

1. `order`. Read: the Topology reader's last stored read as the network's model maps it (the
   physical links LLDP reports, and where Mercury's own host attaches: the managed interface
   whose subnet holds one of the host's addresses, IPv4 or IPv6), never a device. Mercury's
   management path to each end is every shortest path from its host to that device over the
   links that carry traffic. The end Mercury reaches THROUGH the other end goes first, so the
   other end's change cannot cut Mercury off from it before it is changed or rolled back;
   when neither is reached through the other, the first end is the one the link names first.
   The pair is not offered, and nothing is sent, when the read cannot be used (never read,
   older than its promise, no attachment found, or no path to an end: the order is refused
   rather than guessed), or when the link is the only management path to an end and either
   program can take the link down (anything on its interface other than a description, or an
   OSPF or OSPFv3 process line): then the near end first cuts the far end off before it is
   changed, and the far end first leaves it unreachable for its rollback should the near end
   fail, so no order keeps both ends reachable through every step and its rollback. The page
   names the path either way. The confirm judges the order again from the read as it is
   then, and the apply a third time with the programs it recomputes: an order that moved
   since the preview is refused, naming both, and **Plan both ends again** shows the new one.
   Sent: nothing. Recorded: nothing.
2. `both_or_neither`. Read: each device's program again, as any apply does, and the device
   locks. Sent: nothing. Recorded: nothing. A device refused here (its program moved since the
   preview, another operation holds it, or its capture moved) refuses the other too, by name,
   with nothing sent to either: half a link change is never started.
3. `first_end`. The first device in the rollout order runs the whole pipeline above, its own
   verify included, with two differences. Its save to startup is held, so a change its far
   end then fails is never in startup; while the pair runs, the end's Save step reads
   pending, "held until the link verifies: both ends save together", never done. And the link's own line protocol on this end, and its
   adjacency across the link where the link's verify reads it (the change touches OSPF or
   OSPFv3 there), are an expected transient: a change made on one end at a time can take them
   down until the far end has it too (OSPF authentication on one end drops the adjacency), so
   they are judged once, by `link_verify` after both ends. This end's own verify leaves them
   out of its comparison, before and after alike, and its result says "the link to edge2:
   judged after both ends", with what it saw down meanwhile. The adjacency is named by the far
   end's router ID AND the link's interface: every other interface, and every other adjacency
   (the far end's router ID on another interface among them, where two routers also meet on a
   core VLAN), is judged as in any deploy, and a loss there rolls this end back with nothing sent
   to the other. A far end whose router ID committed intent does not give leaves its
   adjacency judged here too, and the result says so.
4. `second_end`. The second device runs the same, and only when the first deployed: anything
   else (a refusal, a failed push, a failed verify, the device found changed since its capture)
   and the second is never sent. Its line protocol is judged as in any deploy; the link's
   adjacency, which its change brings back, is left out of both sides of its own count, so its
   return cannot net against an adjacency lost elsewhere on it and hide it.
5. `link_verify`. Once both have applied, the link itself is read on both ends, each read a
   command the read-only allowlist passes, on a session of its own: the link's line protocol
   on each end (`show interfaces | include (line protocol|Internet address)`), and, when either
   program touches OSPF or OSPFv3 on the link (or brings the port up where intent puts an
   adjacency), the adjacency across it (`show ip ospf neighbor`, `show ospfv3 neighbor`): FULL
   on both ends, to the far end's router ID, when committed intent puts it across the link,
   gone when it no longer does. Each check is polled within the network's settle windows, as
   verify polls (`verify_settle_windows`: interfaces, then OSPF's 45 s). A port the program
   shuts is expected administratively down, and the far end of a port shut on one end only is
   not judged (an emulated link can stay up when its partner is shut). When either program
   touches a switchport line and committed intent makes both ends trunks, the trunk is read on
   both ends (`show interfaces trunk`): each end trunking, one native VLAN on both, and every
   VLAN active on both ends forwarding on at least one (spanning tree may block a VLAN at one
   end of a redundant link, never at both). Where intent does not make both ends trunks, the
   trunk is read as its line protocol alone, and the plan says the VLANs are not read. A
   tunnel is read as its line protocol on both ends. A read that could not be made, or not trusted, neither passes nor fails: the
   change stands, saved, and the result is never drawn green. A link that was not up before
   the change, and that the change does not bring up, is not judged, and says so.
6. `paired_rollback`. If either end failed (its push or its own verify, which its pipeline has
   already rolled back) or the link's verify failed, the other end is rolled back too, by the
   same rollback a failed verify runs: what landed read back first, the undo built from that
   run's own pre-change read, the device read back after it. Each rolled-back device's intent
   is marked rolled back, as a single device's is after its rollback, so the next plan does not
   offer the change again; an end that was never sent is marked the same way, so its half is
   never offered alone: one not attempted because its far end failed first, and one attempted
   but stopped before anything was sent (found changed since its capture when it was read
   before the change, or its read failing). Nothing was sent to such an end, so it is never
   said to be rolled back; its result keeps its own reason. **Revert or retry** (see [Revert or retry after a rollback](revert-retry))
   lifts it, on each device. The capture each end handed the batch is dropped: the device is
   back, so it is not its saved config.
7. `save_both`. When nothing failed, the held saves run on both ends (the one save there is,
   recorded per device as above): an end whose own verify did not pass stays held for a
   person, as a single device's does.
8. `record`. Each device's receipt is written once the pair has settled: what it was sent, its
   own verify, and, under the link, the link's verify and why the end was rolled back when its
   far end or the link failed. The job's card says the link's verify, and a failed pair offers
   **Plan both ends again**, never a retry of one end.

## What a deploy does not do {#what-a-deploy-does-not-do}

- It does not read the device to compute the program: the stored saved config is the fleet snapshot. A
  hand change since the last capture is detected at `pre_snapshot`, and the device is skipped
  with nothing sent; it is never undone.
- It removes nothing you did not tick, and never changes an existing account's credential.
- It does not re-render at apply: what you confirmed is what is sent.
- It does not roll back for a protocol that was not running before, or for a read it could not
  trust: it says verify did not pass and leaves the change in place.
