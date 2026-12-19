# Restore or keep: one choice whenever a device departs from intent (design note)

The operator's order, 2026-11-27 (after r8's baseline was refused, "+4 -27", and r8's intent had
to be drafted by hand, as r6's and r7's were for Lab 9): "a 'Restore or keep' choice whenever a
device departs from intent. Show the diff, then two actions: 'Restore intent': a true config
replace (configure replace, or the startup-plus-reload revert where replace isn't supported),
previewed, approved, then verified; 'Keep device': update intent from the running config,
previewed and committed. Prerequisite: the comparison ignores each platform's known printed
defaults (IOS-XE: mop, mgcp, license level, spanning-tree extend system-id, and so on), so a
restored device can actually show 'at intent'." Charter: CORE (intent is the source of truth,
and a departure that cannot be ended either way leaves a device outside it). A plan item:
docs/plan/week-2026-11-23.md, Stage 6.

## The industry need

A network engineer finds a device that differs from what it should be, and has to decide one of
two things: the device is wrong (put it back), or the record is wrong (the change was right;
record it). Commercial tools offer both. Cisco NSO's `sync-to` pushes the model onto the device
and `sync-from` takes the device into the model, each previewed as a diff (`compare-config`).
Nautobot's and NetBox's golden-config compliance shows the difference per feature and offers a
remediation (intended lines rendered as commands) or a backup to re-baseline. Ansible's
`*_config` modules with `replace: config`, and IOS's own `configure replace`, make a device equal
to a file. Mercury meets the need when one screen shows the difference, offers both answers, and
each answer ends with the device at intent, verified, the way every Mercury operation does:
preview, confirm by hash, apply holding the device, verify, roll back on failure, record. It
improves on them in two ways: "Restore" is a real replace (exactly intent, nothing left over),
proven by the same comparison that found the departure; and "Keep" commits intent through the
Intent editor's own two diffs, so the person reads what changes in intent and what a deploy of it
would send.

## What exists today

| Piece | What it does | Why it is not enough |
|---|---|---|
| The departure | The drift check (every 30 minutes) and the heal's read find a device departing from its golden (`modules/drift_check.py`); the Intent row and the device Overview's "Intent against what it runs" compare committed intent with the committed golden (`nsot/intent_match.py`); Save All refuses a baseline on a difference | It is shown, but the only ends offered are a deploy (merge-only) or a person's hand edit of intent |
| Deploy and restore | `pipeline.py` and `nsot/restore.py`: preview the exact program, confirm by hash, apply, verify, roll back, record | **Merge-only** (`nsot/deploy.py`: "`configure replace` is a documented future option, not built"): lines on the device and absent from intent stay. r8's plan (2026-11-27) would send `line vty 0 4` and its three settings and remove none of 27 lines |
| Removal (Mode B) | A person ticks each line with a reason; only a shape measured to remove exactly itself is sent (`nsot/removal.py`) | Line by line, and refused for every shape not measured: r8's `mgcp`, `mop`, `license` and `spanning-tree` lines all read "no measured shape covers this line". Its vty words claim a merge that does not happen (C4305) |
| Reload | Boots the startup the device holds, gated (`nsot/reload_op.py`, P.14: running must equal startup, startup carries every account, the image exists, the SSH host key survives, the blast radius named) | Boots only what is saved. Its docstring names "revert by reload (booting a moment from history, the charter's Phase 2) … with a boot file" as not built |
| Seed intent | A device's first full intent parsed from its committed golden, previewed as a diff against intent, confirmed by hash, one commit (`nsot/seed.py`, C148) | Offered only when intent is absent or bootstrap-only (`seed.intent_state`), so a device with full intent cannot be re-seeded: Lab 9 rewrote r6's and r7's intent by hand (`lab/lab9/reseed_prepare.py`), and r8's was drafted by hand on 2026-11-27. It parses a saved configuration, which never prints `no shutdown`, so a re-seed would drop each `no_shutdown: true` |
| The comparison's noise | `normalize.strip_for_repo` drops what a stored configuration never holds (the NVRAM comment, `ntp clock-period`); `deploy.classify_diff` knows defaults a device holds (`held_defaults`); P2's rules (`nsot/differs.py`) explain some differences without clearing them | No per-platform table of lines the device prints by default, so an image's defaults read as a departure on every first boot (C1538: r6 and r7, 71 lines; C4300: r8, 27 lines) |

## What is missing

1. **The prerequisite: known printed defaults, per platform.** A table in `modules/nsot/platform.py`
   (the one platform table, C4275), per platform the exact lines its image prints by default when
   nothing sets them, measured on a real device, each with where it was read: for `cisco_iosxe`
   (C8000v 17.6) `no mop enabled` and `no mop sysid` under an interface, the four `mgcp behavior …`
   and `mgcp profile default` lines, `spanning-tree extend system-id` (the licence level, first
   listed, is configuration: see "Changed by the build's review" below). Every comparison (the Intent row, Save All's baseline, the
   drift check, the heal's departure) leaves out a table line present on the device and absent
   from intent, and only that: a changed line (`mop enabled`) is not in the table and still
   differs, and a line intent declares is compared as today. The table is code, not a setting
   (no new setting: a measured fact). Not in it: the device-owned `license udi` serial (already
   left out by Seed), and the terminal lines' grouping (`line vty 0`, `1` with `length 0`,
   `2 4`), which is a real setting (`length 0`), not a default: Restore removes it (a replace),
   Keep records it.

   **Measured 2026-11-28** (read masked through `scripts/nmas-config-read` from the Default
   network's goldens of r6, r7 and r8, the three C8000v, after each one's first boot from a
   startup file; identical on all three):

   | Section | Line, exactly | Depth |
   |---|---|---|
   | (global) | `license boot level network-premier addon dna-premier` (configuration, not in the table: the review below) | 0 |
   | (global) | `spanning-tree extend system-id` | 0 |
   | (global) | `mgcp behavior rsip-range tgcp-only` | 0 |
   | (global) | `mgcp behavior comedia-role none` | 0 |
   | (global) | `mgcp behavior comedia-check-media-src disable` | 0 |
   | (global) | `mgcp behavior comedia-sdp-force disable` | 0 |
   | (global) | `mgcp profile default` (no children) | 0 |
   | `interface GigabitEthernet<n>` | `no mop enabled` | 1 |
   | `interface GigabitEthernet<n>` | `no mop sysid` | 1 |

   `license boot level …` names the image's licence level, which a person may change: it joins
   the table only as the line this image prints when nothing sets it, so another level differs.

   **Where it applies (read 2026-11-28 for the build):** not in `platform_defaults.HIDDEN`.
   That table is the opposite direction (a target line the device holds without printing), and
   `deploy.classify_diff` treats a HIDDEN target line as satisfied and never sends it, so a
   printed default added there would keep intent's `no mop enabled` from ever reaching a device
   printing `mop enabled`: a deploy that never converges. The printed defaults are left out of
   the device's side only, where a comparison reads it and intent lacks the line:
   `roundtrip.canonical_lines` (through `change_rows` and `canonical_diff`), `roundtrip.compare`'s
   running side (Intent-Match, so the Intent row and Save All's baseline), and the drift check's
   residue; never in the program the deploy builds or in verify's read-back.

   **Built 2026-11-28:** `platform_defaults.PRINTED`, eight lines for the `cisco_iosxe` dialect
   only, left out of the device's side where the caller names the platform:
   `roundtrip.compare(…, platform=)` through `build_artifact`'s intent report (Intent-Match: the
   device page's Intent row, Save All's baseline refusal, Reload's gate, the deploy and revert
   previews' words and the heal's departure, `heal/decide.py` asking `intent_match`), and
   `roundtrip.change_rows(…, device_platform=)` (the Intent editor's "how the device departs"
   rows and the configuration check's intent-match). A question about whether a template
   reproduces a capture (approval, the template report, restore's gap) names no platform and
   compares every line. The drift check needs nothing: it compares a device with its golden,
   which holds what it prints.

   **Changed by the build's review:** `license boot level …` is NOT in the table. The lab's image
   install step sets it, and the operator ruled it configuration on 2026-10-09
   (lab/clab-sync/clab-startup-sync.sh), so the three goldens were booted from files that set
   it: no measurement of an image that prints it unset exists. A level a person sets departs
   from intent lacking it. The table is keyed by dialect, not model or version (an IOS device
   holding `spanning-tree extend system-id` set it); see the register for the version question.
2. **Restore intent: a true replace.** Where the platform has `configure replace` (IOS-XE; IOS
   15.x with an archive), the rendered intent is sent as a file to the device's own flash and
   replaced onto running: preview (the exact file, masked, and the diff it will make, both
   directions), confirm by hash, apply holding the device, verify by the same comparison (at
   intent, with the defaults table), roll back by replacing the pre-change running (read and
   kept before the replace), record. Where it has none, the startup-plus-reload revert: the file
   written to startup, then the Reload operation with its gates (its first gate changes for this
   operation alone: running differs from startup on purpose, and the preview says so), the
   planned-restart window declared first. Unknowns, each a measurement on a real device before
   building (a device-facing feature starts from what a real device does): the file transfer (SCP into flash, or
   Mercury's TFTP), `configure replace`'s behaviour on vIOS-L2, and whether a replace keeps the
   SSH host key and the management path (it is a change to the path the tool reaches the device
   on, so it needs the independent repair route that rule names, or the reload revert's own).

   **Measured 2026-11-29 01:06 UTC, read-only** (`scripts/nmas-capture-output`, masked; the
   operator allowed it to the agent the same night, C4368): the IOS-XE router (IOS XE 17.6.1a,
   Virtual XE) answers `show archive` with "Archive feature not enabled", and its bootflash
   holds 4,012,085,248 of 5,183,766,528 bytes free; the vIOS-L2 switch (15.2, vios_l2
   ADVENTERPRISEK9) has an archive already configured, naming its next file
   `flash0:mercury-arch-<timestamp>-0`, maximum 10, none saved, and flash0 holds 2,018,598,912
   of 2,142,715,904 bytes free. So a rendered file of a few kilobytes fits either device's own
   storage many times over, and the switch already carries an archive path Mercury configured.
   **Measured 2026-12-06 01:30 UTC on the vIOS-L2 switch, a device write in a planned window**
   (`scripts/nmas-replace-probe`, C4463; running only, never saved, the device held; the
   record, masked, in the operator's reports folder). The running configuration (274 lines) was
   copied to `flash0:` as a file, two documentation-address host lines planted, and each leg
   replaced the plant away onto that file and came back to BEFORE:
   - **Untimed** (`configure replace flash0:<file> list force`): accepted; it listed exactly
     the two lines it removed (`no ipv6 host …`, `no ip host …`), "Total number of passes: 1",
     "Rollback Done", in 21.7 s; the running configuration equal to BEFORE.
   - **Timed, confirmed** (`… time 1`, then `configure confirm` on a new session): the
     rollback pending and the configuration at BEFORE after the replace; confirmed; still at
     BEFORE once the timer and the settle bound had passed.
   - **Timed, not confirmed:** the device rolled itself back to the planted state 157.2 s
     after the replace, that is about 97 s after its 1-minute timer ended (the rollback is
     itself a replace and takes time; a verify must wait for it, never read the timer's end).
   - **The path survived:** after the timed replace and after the untimed one, a new SSH
     session opened and the device presented the host key Mercury holds.
   - **Each timed replace leaves an archive file** (`flash0:mercury-arch-<timestamp>-<n>`,
     the archive's own, maximum 10, rolling); the probe lists them and deletes only its own.
   - **A timed replace takes longer** (measured again at 04:34 UTC, its answer read whole after
     C4466): "Rollback Confirmed Change: Backing up current running config to
     flash0:mercury-arch-…", then the same listing and "Rollback Done", in 54.4 s against the
     untimed 21.7 s; the backup is part of it.

   **Measured 2026-12-06 04:34 UTC on the IOS-XE router** (IOS XE 17.6.1a; its first run at
   01:41 sent no replace, its `ipv6 host` plant not landing, C4465):
   - **Untimed:** accepted; it listed exactly the two lines it removed (both `no ip host …`, the
     IPv6 entry being an `ip host` line on this image), "Rollback Done", in 1.2 s; the running
     configuration equal to BEFORE.
   - **The path survived:** a new SSH session opened and presented the host key Mercury holds.
   - **Timed: refused** with no archive: "%Turn config archive on before using Rollback
     Confirmed Change", the configuration untouched. So on a device with no archive there is no
     device-side timer: Restore's own rollback (replacing the pre-change running configuration
     Mercury read and kept) is the way back while the session stands, and a replace that cuts
     the path needs the independent repair route (CLAUDE.md, "A change to the path the tool
     reaches a device on"). Whether Restore configures an archive first is the build's
     decision, a configuration change of its own.
   - Run under `--accept-no-timer`, the decision in docs/STANDING_APPROVAL_LOG.md.

   **What the build takes from this:** `configure replace <fs>:<file> list force` on both
   dialects, its listing parsed for what it removed and added and compared with the preview;
   the read from the line's echo to the prompt, never a timed read (C4466); a verify that waits
   out a timed replace's rollback, never the timer's end (157 s against a 60 s timer); the
   device's archive files named, never deleted.

   Still unmeasured: the file transfer onto flash, the build's own first measurement. Neither
   device runs an SCP server (`ip scp server enable` is in neither golden), so the device pulls
   the file: the console kick-start's `copy tftp://<server>/<file>` from Mercury's ZTP
   responder, served to that one device's address while the operation holds it
   (`ztp_responder.console_gate`, `console_kickstart.copy_line` and `verify_copy`), never a
   fleet-wide server enabled for it.

   **Measured 2026-12-06 05:45 UTC, read-only** (the host's sockets and addresses through
   `scripts/nmas-host`; each device through `scripts/nmas-capture-output`, Mercury's
   allowlisted reads, masked): the responder listens on udp/69 on the host's lab-segment
   interface alone (systemd's socket, bound to that device), not on the LAN the devices are
   managed on. Both devices reach its address anyway: the vIOS-L2 switch 5 of 5 pings (its
   `show ip route` has no entry: its default gateway carries it), the IOS-XE router 5 of 5 by
   OSPF through a data interface, not its management one. So on this lab the device can fetch
   from the responder's own address, and the path it fetches on is not always the management
   path. The preview can ask the same question before a confirm (a `ping` to the responder's
   address, on the allowlist); whether the TFTP fetch itself is answered is still the apply's
   first measurement.

   **The build, in three slices** (planned 2026-12-06; board restore-or-keep E and G, signed
   off the same day):
   1. **The preview, sending nothing:** `restore_intent.preview(list, device)` renders the file
      by `intent_match.intended_config` (the one render), reads the device's running
      configuration live, and draws the difference by `intent_match`'s own comparison and
      `differs.classify`'s classes, masked, the printed-defaults table's lines named as left
      out; a removal of a line Mercury does not model, or of the device's own certificate, is
      said by its class. Refused, naming both operands: no committed intent or no render; a
      masked value in the file (`render_artifact.assert_no_mask`); an account the file would
      change (`credential_lines`, as a deploy refuses); the management path missing from the
      file; an IPv6 config server (the copy is IPv4 only, C1245, said by name on the screen);
      the device held. Bound by `preview_confirm` to the file's hash, the running read's and
      intent's version.

      **Built 2026-12-06** (`modules/nsot/restore_intent.py`, C4469; no route or screen yet):
      `plan` reads on one session (the running configuration by `config_read.read`, `show file
      systems`, `show archive`); `judge` draws the gates by name with what each compared: the
      file whole (`contains_mask`, the deploy's refusal words), the management path in the
      file (each interface `removal.management_path` reads in running, with the same address,
      IPv4 or IPv6; a `line vty` section; the account Mercury signs in with), no account
      changed (`deploy.assert_credentials_unchanged`) or removed, the transfer (a device managed
      over IPv6 refused by name, C1245), room on the default file system for the file and the
      rollback file, the archive (with one, the device's own timer; without, an
      acknowledgement), observe-only and another hold. The difference is `intent_match`'s, its
      classes and the printed defaults named as left out. The default file system's reading
      moved here from the probe, which now imports it. The route to Mercury is judged since
      2026-12-19 (`_route_to_mercury`, `removal.way_back`): where running reaches Mercury's
      own address by what it writes (a connected network, or the longest matching static route
      with a next hop that resolves) and the file does not, the file is refused, unless it runs
      a routing protocol that may carry it, which is said and not judged; nor is a management
      VRF. Asking the device its live route (`show ip cef`, `bounce.cef_command`) would judge
      both. Not judged yet: a repair route independent of the path
      (board E's fourth check), for a device without an archive, which is refused until then.

      **Slice 2's serving rule (decided 2026-12-06 from the measurement below; the agent's
      recommended option under the Phase 7 mode, docs/STANDING_APPROVAL_LOG.md):** the
      responder serves a Restore file only by its own gate, `ztp_responder.restore_gate`,
      reached only by a file name of the form `mercury-intent-<fingerprint>.cfg`, and only when
      every part holds, each read at the request: the peer is IPv4 (C1245); a serving record
      the apply wrote (owner-only, one per held device, removed once the copy ends) names that
      fingerprint and lists the peer among the device's interface addresses as its running
      configuration held them at the apply's read (the IOS-XE router fetched on a data
      interface, so its management address alone would refuse it); the device is held by
      Restore intent with that fingerprint; and the file rendered now hashes to the hash the
      person confirmed. The responder renders the file itself at the request, as it renders a
      bootstrap: no file holding secrets is written on the host. Every request, served or
      refused, is the audit row the responder already writes (its hash, never its text). The
      file carries the network's real secrets to the device, so this is the irreversible
      tier's: its hand check in docs/TIER_HAND_CHECK.md before it deploys, beside the apply's
      independent review.
   2. **The apply, a device write** (its independent review before any deploy): hold; read
      running again against the bound hash; copy running to the device's file system and read
      it back (the rollback file); serve the rendered file to that device's address alone
      (`ztp_responder.console_gate`'s shape) and `copy tftp://` it (`console_kickstart`'s
      copy and `verify_copy`), its size checked, the transfer the first measurement; the
      replace (timed where the device has an archive), its listing compared with the preview;
      verify by `intent_match` on a new session, the host key compared; confirm a timed replace
      from that session, or roll back by replacing the kept file; record (receipt, golden by
      `save_golden`), both files deleted. The read and the copy come out of the probe into the
      module, the probe then calling them (one code path).

      **Built 2026-12-06, not yet run on a device** (`restore_intent.apply`, C4469; no route
      calls it yet): held for the whole run with the fingerprint as the hold's detail; read and
      judged again under the hold, refused with nothing sent unless the fingerprint is the
      confirmed one and nothing fails (the review below removed the acknowledgement). `judge`
      now asks B, the
      protected set (`_protected_gate`: `protected.for_network`'s interfaces and VLANs for the
      device, each section the same in the file as in running with the defaults the deploy
      plan leaves out left out here too; an unreadable set refuses; a network whose devices
      are not NetBox's says so). Then: the rollback file (`copy_to`, read back by `dir`); the
      serving record opened, the fetch (`copy_to` from `tftp://<responder>/`), the record
      closed however the copy ends, the byte count the copy printed equal to the file's; the
      replace (`replace_line`: timed by `TIMER_MINUTES`, 4, where the device keeps an
      archive); `_verify` on a new session (`intent_match`; timed, `configure confirm` there
      and the timer read gone); not at intent, or not confirmed, rolled back by replacing the
      kept file, a pending timer confirmed, and read back against the running configuration
      before; recorded (`_record`: one receipt row, action `restore intent`, the confirmed
      fingerprint as its hash; at intent, the new saved config by `save_golden`); both files
      deleted (`_tidy`, each one's result said, never claimed). A stop before the replace is
      recorded too, as not sent. The probe's replace sends through the same held line
      (`send_wait`, now the module's). Not built yet: the replace's listing compared with the
      preview, and a repair route as a preview check. Since built: the no-change window
      (2026-12-18) and the route to Mercury (2026-12-19).

      **Its live runs on the vIOS-L2 switch, 2026-12-06, at its intent** (the harness,
      `scripts/nmas-restore-run`): the first stopped at the rollback file, the switch writing
      its flash in silence past the copy's quiet read (C4473, fixed: read to the prompt). The
      second fetched the file whole and sent the replace, which the switch answered
      `%The input file is not a valid config file.` (C4475); the run carried on to verify,
      confirm and roll back a change that never landed (C4474, fixed: a replace answered with
      an error is read on its own session and ends Not restored where the device is as it
      was, line for line; where it moved it is verified as any replace, its independent
      review's H1, M1 and two LOWs fixed with it). The file is now led by the device's own `version` line (`with_version`), the one
      shape the probe's files (the device's own copies) had and the render lacked. The
      third (23:18 UTC, 4ff5437a) measured it: the file was accepted and the replace ran, but
      its passes never converged (C4477): each removed the boot markers the switch prints
      and cannot remove (the file had none), and swapped the named ACL's two entries as the
      switch prints them, unnumbered, for the file's numbered `10` and `20`, which the switch
      prints unnumbered again; the first pass also removed the banners intent does not hold,
      and they stayed removed. IOS gave up, "Rollback aborted after 5 passes", a line the run
      did not read as a failure (C4476, fixed). **C4477's decision (the agent's, under the
      Phase 7 mode):** the file carries the device's own forms of what intent and the device
      agree on, the forms the Intent check normalises away (`device_forms`,
      `in_device_forms`):
      - its version line;
      - the markers it prints (`DEVICE_MARKERS`), beside their pair or after the `hostname`
        line where the render has none;
      - each access list's entries in the order intent asks: by intent's own numbers where
        it numbers every rule (each remark moving with the rule after it), else as rendered.
        Each list is numbered as the device numbers that list's rules, or that address
        family's where it lacks the list:
        - unnumbered where it prints them so (the switch), lists it lacks included;
        - where it numbers them, every rule and remark numbered and rising (`_numbered`).
          The anchors are intent's numbers where it gives them, else the device's for the
          entries it holds; the entries between are numbered inside the gaps; where the
          anchors fall, leave no room or pass IOS's largest number, the list is numbered
          10, 20, … in its style (`sequence N` or `N`);
        - as rendered where it holds no list of that family.

        A line under the header that is no entry (`statistics per-entry`) is never
        numbered.

      An entry is the same entry by the deploy's rule (`deploy.acl_entry_form`). Nothing
      intent asks for is added, dropped or reordered, so the difference the preview draws is
      unchanged.

      The fingerprint binds the running configuration the forms are read from. The serving
      record carries the forms beside its `version` (the shape before them), so the preview,
      the run and the responder give the same bytes.

      Its independent review found that the device's own numbers, taken alone, could put a
      deny ahead of the vty's permit, or repeat a number (H1, fixed by numbering in intent's
      order), and that a list the switch lacks kept intent's numbers (M1, fixed by the
      family's form). A second review of the fix found intent's own numbers dropped, so a
      list numbered against its text order changed evaluation (H-a), remarks colliding with
      renumbered entries (M-a), a line that is no entry numbered (M-b), numbers past IOS's
      range (L-a), and a held list given its family's style (L-b): each fixed, with its
      control. The next run on the switch measures whether the replace converges. Two
      things are unmeasured until the IOS-XE router's run: numbering on a device that
      numbers its entries, including how it prints a remark; and whether one pass converges
      on a standard list it prints hosts first.

      **C4478 (the agent's decision under the Phase 7 mode):** the same run's first pass
      removed the switch's three banners while the preview read it at intent. What the device
      holds and intent cannot hold is out of every comparison (`normalize.strip_for_roundtrip`):
      its banners, its own certificates, self-signed trustpoint and licence line, AutoInstall's
      client-id and IOS-XE's own BGP logging. The file keeps each as the device holds it
      (`_kept`, `_with_kept`): a run of blocks after the block it followed on the device,
      else before `end`; a child line under its section's header, where the file has that
      section. The preview names each under What changes. Whether the switch takes its banners
      back from a file in its printed form (`^C`) is measured by the next run.

      **Measured by that run (the fourth, 2026-12-07 01:40 UTC, fingerprint d1b9d4ee27b778f5,
      receipt 871f99925bf44406; rolled back, equal to before):** the boot markers and the
      access lists converged; only the banners repeated, IOS listing their text lines as
      "failed to apply" in each pass. The switch's own archive copy, read with
      `more /binary`, holds the byte 0x03 for each of its six banner delimiters and no `^C`:
      a file gives a banner's delimiter as that byte, and `^C` is only how it is printed.
      **The agent's decision under the Phase 7 mode:** the file gives each kept banner's
      delimiters as 0x03 (`restore_intent.BANNER_DELIMITER`, `_delimited`); the preview, the
      record and the file's gates read it as printed (`printed`), the render itself judged
      strictly printable on its own, so the one byte outside printable ASCII a file can hold
      is a kept banner's; the responder judges the printed form and serves the bytes as they
      are, the hash taken over those bytes. Whether the banners converge is measured by the
      fifth run.

      **Measured by the fifth run (2026-12-07 02:20 UTC, 012928e8, fingerprint
      20890c1dbcc5c817, receipt 7ddb77bab9234f25): RESTORED.** At intent on a new session,
      the timer confirmed, both files removed; the replace's answer read "Total number of
      passes: 0" with nothing failing to apply, and the switch's new saved config equalled its
      committed golden, its three banners in it. Restore intent works end to end on IOS; the
      IOS-XE router's run (numbered entries and remarks) waits on its archive.

      **Its independent review, 2026-12-06 (NOT SAFE as first built; each finding fixed the
      same day):** H1, a timed rollback refused under the pending timer was followed by a
      `configure confirm` that kept the rejected configuration and cancelled the device's own
      rollback: the confirm is now sent only once the read-back equals the configuration
      before. H2, the rollback file, the only copy of the configuration before, was deleted
      on a failed run: it is kept and named while the device is not back where it was. H3, a
      device without an archive had no timer and no checked repair route: Restore is refused
      there until the route-to-Mercury and repair-route checks exist. H4, the answer carried
      the raw running configuration: dropped once the saved config is written. M1 and M2, an
      exception after a write (a failed `dir`, the hold refusing mid-run) escaped as "nothing
      was sent": every stop after a write is recorded. M3, the file system, the responder and
      the timer are bound into the fingerprint (`transfer_of`). M4, the acknowledgement's
      reason was never recorded: there is no acknowledgement now that a device without an
      archive is refused. M5, a confirm could race the timer: none is sent within
      `CONFIRM_MARGIN_S` (60 s) of the timer's end, and the configuration is read again after
      it. L3, a copy may no longer end without a byte count or a refusal. Beside them: a file
      holding what a device's CLI cannot take (`render_artifact._unsendable_lines`) fails the
      preview's "The file is whole" and is refused by the serving gate naming the line, where
      the gate's ASCII encoding would have raised. Its two LOWs, fixed 2026-12-06: L2, the
      hold ended while a pending timer could still revert: the replace probe's settle is
      `ReplaceSession.settle`, and a timer not read gone after a confirm is waited out under
      the hold, the device read once after it and what the timer did recorded (its own
      review's two MEDIUMs fixed with it: a late or erroring confirm is never read as the
      timer gone, and the wait counts from the replace's end); L1, a fetch from an address
      `ip address dhcp` holds was always refused although the preview passed: the reads gain
      `show ip interface brief`, the addresses served to are running's and the live ones,
      and the preview's "The file can reach it" names them. Restore's run holds the device up
      to about 9 minutes after a timed replace, so slice 3's route runs it as a job.
      Not a finding: `golden_state.managed_addresses` maps the fleet's addresses to devices
      for neighbour attribution; `addresses` lists one device's interface IPv4 addresses
      (interface sections only) for the serving record.
   3. **The route and the screen:** declared in `route_gates` and `invalidation`, the five
      stages in `operation_stages`, the Overview's and the incident card's buttons (board A, E,
      G, I), the manual's How it works page; compared with the board before it is called
      done.

      **Built 2026-12-06** (C4469): the Overview's Restore intent… where the Intent check
      departs; the device page's operation card (`templates/v2/_restore_intent.html`, the four
      routes `device_v2.restore_intent_*`), its preview a job (`restore_intent.preview_start`)
      and its confirm (`confirm_and_start`, a reason in the shape of one) running `apply` as a
      job as the verified person, the reason kept with the replace line in the receipt; the one
      stepper from the run's declared steps (`STEPPER`, `DETOURS`); declared in `route_gates`,
      `invalidation` (`restore_intent`) and `operation_stages`; the manual's
      how-it-works/restore-intent.md and its diagram; compared with the board in
      docs/fidelity/restore-or-keep.md (the card in place of the tab where the board drew a
      modal, logged). The incident card's buttons (board I) wait for item 4, beside Keep's.
3. **Keep device: intent from the running configuration.** Seed's parse, offered for a device
   with full intent: the capture parsed through the platform parser and merged into committed
   intent section by section, keeping what a saved configuration cannot show (`no_shutdown`,
   secret refs, keys the parser does not model), previewed by the Intent editor's own two diffs
   (what the edit changes; what a deploy would send, which must be empty), confirmed by hash, one
   commit as the person, `Source: keep`. It replaces the hand edits of Lab 9 and of r8.

   **Read for the build (2026-11-28, code only):** the path after the merge already exists in
   `nsot/intent_patch.py`, which is the shape to follow. Its `patched_text` produces the new
   document through `hostvars`' serialiser and checks it with `intent_edit.validate`. It refuses
   a document that does not round-trip (a hand edit's comments). `preview` hands the text to
   `intent_edit.preview` with the blob it came from, and `commit` re-applies it at that base
   through `intent_edit.commit`, which refuses if intent moved since.

   Keep's new piece is the merge alone. The capture's parse (`roundtrip.validate_device`, as
   `seed.entry_for` runs it) is merged into committed intent:
   - section by section, the device's values taken;
   - committed `no_shutdown`, `secrets` refs and keys the parse does not model kept;
   - the merged document handed to that same preview and commit, never a second commit path.

   The parse carries secret VALUES (`host_vars["secrets"]`, ref to value, which Seed stores in
   the credential store at apply). Keep must therefore decide, per value, whether it is the
   value committed intent's ref already holds (keep the ref) or a new one. That is code that
   stores secret values, the irreversible tier (CLAUDE.md, "Mutation is a weekly measurement"):
   its proof is the hand check in docs/TIER_HAND_CHECK.md before it deploys. Keep a device
   whose secrets match first, and refuse, naming the ref, where a value differs.

   **Its screen, built 2026-12-07 (C4375; board restore-or-keep A to D):** Keep device… beside
   Restore intent… on the Overview where the Intent check departs, opening the device page's
   operation card (`device_v2.keep_card`, `_keep_device.html`): `keep.preview` drawn through
   the Intent editor's own two diffs (`_intent_check.html`), what was kept, the checks by stage
   (`keep.checks`, the plan's nine and the confirm's three, in the order the code makes them),
   the kept document masked, and a confirm (`device_v2.keep_confirm`) bound to the hash, the
   version merged into and the bound parts, committing through `keep.commit` as the verified
   person with a one-line reason. Nothing is sent to the device, and the preview reads only
   the committed golden and intent, so it answers in the request. The incident card's buttons
   are item 4's.
4. **The screen.** On the device's Overview ("Intent against what it runs") and on a departure's
   incident card: the diff (masked, one level down, both directions, the defaults table's lines
   named as left out), then the two actions side by side, "Restore intent" and "Keep device",
   each opening its preview; a board drawn first (CLAUDE.md, "No new screen or tab without a
   mockup"), and the manual's pages for both operations. A device whose difference is only table
   lines reads "at intent" and offers neither.

   **The incident card, built 2026-12-07 (C4469; board restore-or-keep I):** a configuration-
   drift incident (a configuration change or the drift check) that needs a person, whose device
   departs from its intent by the device page's own Intent check (`device_page.intent_check`,
   read once per build of the held page, `incident_page._departure`), offers Restore intent…
   as the card's one primary and Keep device… beside it, each a link to the device page's own
   card (`op=restore_intent`, `op=keep_device`: one code path, two entry points), and draws the
   departure's lines, masked, as the Details' first part. A device at its intent, or one that
   cannot be compared, keeps Open <device>. The Overview's lines are folded one level down
   (board A) under "The N lines, both directions, masked", closed until opened, held open
   across a redraw, each side in the Intent check's own words.

## Order

The defaults table and its use in the comparison first (it alone ends C1538's and C4300's kind of
departure, and Restore cannot show "at intent" without it); then Keep (Seed's parse exists; the
merge and its tests are the work); then Restore, after its measurements. Each operation gets the
independent review that device-writing code gets before its deploy.
