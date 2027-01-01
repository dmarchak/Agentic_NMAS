"""Needs attention: one list, every source, one row shape (Stage 7.2).

NSOT_STAGE7_PLAN section 1a, and NSOT_PLAN 8.6 for what Stage 8 needs left
room for. "Approvals", "Jobs" and "Drift" as places would each be one source
of needs attention, which is the four-places failure the operator named, so
each is a SOURCE here and this module is the one place that joins them.

THE ROW. Every row, from every source, has the same parts: WHAT is wrong,
which DEVICES (or none: a job is not a device), SINCE when (None when the
source does not record it, drawn as "not recorded", never as now), the CAUSE
in the source's own words, the OPERANDS it compared, the ONE ACTION that
addresses it, a LEVEL (decided here, only drawn in the browser), and an empty
TRIAGE slot that Stage 8's report fills. `row()` is the only constructor and
refuses a row with no cause or no action, as `preview_confirm` refuses a
silent part: a row that says something is wrong and not why, or not what to
do, is the complaint every other panel in this tool was rebuilt to stop
making. An action a source does not record is stated as not known
(``known: False``), never invented.

THE SOURCE. Each source is read into one result: its state (``read`` or
``unreadable``), WHEN it was read, how long the read took, and WHAT it looked
at. A source that could not be read is a ROW, never an absence, because "the
check could not run" and "the check found nothing" otherwise print the same
empty list. An empty page therefore names every source and its time: an empty
list must say what was looked at.

Nothing here does per-device work per request (section 0a). job health is
read live because its cost is per JOB, not per device; its read time is
reported beside it, so the host's measurement decides whether it moves to a
cache, rather than a guess.
"""

import hashlib
import json
import logging
import re
import time
from urllib.parse import urlencode

from modules import words as W
from modules import money as _money
# A reader's per-network value, keyed by the network's id, as a person reads it (C1944).
from modules.nsot.listref import by_display_name
from modules.words import lower_start

log = logging.getLogger(__name__)

#: Worst first. The browser draws the level; it never decides it. There is no
#: information level (the operator, 2026-10-02): a fact nobody can act on
#: ("a new release is available", "a retired device's lab file is still
#: there") is true and is not wrong, so it belongs on its own page's detail,
#: and every row here names something wrong and what a person does about it.
LEVELS = ("danger", "warning", "unknown")

#: EVERY kind of row a source can emit, with what is wrong and the action a
#: person takes (the operator, 2026-10-02: "every Needs attention row must name
#: something wrong AND an action a person can take"). `row()` refuses a kind not
#: declared here, so a new kind arrives with its action or not at all; a scan
#: holds every `row(` call in this module to a declared kind, both ways. The
#: row's own action names the specifics; this is the kind's contract.
#: Source ``*`` is a kind any source emits.
ROW_KINDS = {
    ("*", "unreadable"): ("a source could not be read, so what it would show is unknown",
                          "find why it cannot be read: the cause names what failed"),
    ("job_health", "job"): ("a job or check is failing, stale, not installed or could not ask",
                            "its own remedy, or read its output on the host, or install it"),
    # C1791: a job that ran well and found something is not a job in trouble.
    ("job_health", "finding"): ("a job ran and found something for a person to look at",
                                "its own remedy for what it found, or acknowledge it with a "
                                "reason for a week"),
    # C4309: a span self-healing's detection skipped (older than its horizon when it read
    # again). Nothing a person does scans it now, so it clears by time or by a person's word.
    ("job_health", "unscanned"): ("self-healing did not scan a span of configuration changes",
                                  "acknowledge it with a reason, or let it clear by time"),
    ("drift", "disabled"): ("drift checking is switched off", "switch it back on"),
    ("drift", "never"): ("no drift check has run yet for the network", "run a drift check"),
    ("drift", "failed"): ("the last drift check failed", "run it again and read its reason"),
    ("drift", "stale"): ("the last drift check is old", "run a drift check"),
    ("drift", "drifted"): ("a device differs from its saved config", "capture it, or put it back"),
    ("drift", "skipped"): ("a device was not checked for drift",
                           "capture its saved config, or clear what the reason names and run again"),
    ("drift", "unreachable"): ("a device could not be checked for drift",
                               "check it answers, then run a drift check"),
    ("approvals", "pending"): ("an approval is waiting for a person",
                               "capture the device's saved config, or let it expire"),
    ("onboarding", "credential"): ("a pending device's staged credential cannot be found",
                                   "abandon it and onboard it again"),
    ("onboarding", "overdue"): ("a device onboarded long ago was never reached",
                                "verify it, or abandon it"),
    ("rollback", "record"): ("the rolled-back record cannot be read, blocking every plan",
                             "repair it from its preserved copy"),
    ("rollback", "blocked"): ("a device's next plan is blocked by a rolled-back change",
                              "revert the failed intent, or authorise a retry"),
    ("deploys", "failed"): ("the last deploy or restore to a device did not succeed",
                            "read its receipt, then plan again or acknowledge it with what "
                            "was found"),
    # C543: verified and running, and NOT in startup, so a reload loses it; Persist saves it.
    ("deploys", "unsaved"): ("a change verified and running on a device is not saved to "
                             "startup, so a reload loses it",
                             "persist it from the device's page"),
    # C1450: sent, read back and saved, with only a protocol intent declares not up after it.
    ("deploys", "unmet"): ("a deploy landed, and a protocol its intent declares was not up "
                           "after it (often a peer not built yet)",
                           "build or check the peer; read the receipt if the peer exists"),
    # C2701: landed, and verify did not pass without failing, so its save to startup is HELD
    # until a person decides; Persist saves it.
    ("deploys", "held"): ("a deploy landed and its verify did not pass, so its save to startup "
                          "is held: what it runs is not in startup",
                          "decide: persist it from the device's page, or roll it back (no "
                          "control rolls back a change verify did not fail yet)"),
    # C1542: sent whole, accepted and saved, with only lines verify could not read back.
    ("deploys", "read_back"): ("a deploy landed and was saved, and verify could not read back "
                               "some of the lines it sent",
                               "read those lines in the device's golden: acknowledge a line "
                               "the device prints in another form, plan again for one absent"),
    ("baseline", "denied"): ("the last fleet snapshot was not earned",
                             "resolve each difference from intent, then Save all configs"),
    ("baseline", "differs"): ("a device's saved config differs from the last fleet snapshot, "
                              "and the last commit covered part of the network",
                              "Save all configs takes a new one"),
    ("baseline", "unusable"): ("no stored fleet snapshot can be re-applied", "take a current fleet snapshot"),
    ("authorisations", "repeated"): ("one line is authorised again and again",
                                     "read the reasons; move the line into intent, or its cause"),
    ("grafana", "stalled"): ("Grafana stopped evaluating a rule group", "check its scheduler"),
    ("grafana", "incident"): ("an alert is firing", "check its path, or read the rule"),
    ("grafana", "series"): ("an alert is firing on one series",
                            "read the rule, or acknowledge a chronic one within its band"),
    ("grafana", "collector"): ("several devices stopped streaming telemetry together",
                               "check the collector, then re-subscribe each device"),
    ("grafana", "rule"): ("a rule reads no data or cannot evaluate", "read its query in Grafana"),
    ("grafana", "heartbeat-floor"): ("a device has no heartbeat rule Grafana shows",
                                     "regenerate the rules, then check the reader's role"),
    ("integrations", "down"): ("an integration is down", "check it at its configured URL"),
    ("integrations", "refused"): ("an integration refuses the tool's credential",
                                  "renew it where the service issues it and put it in Settings"),
    ("credential-health", "expiry"): ("a credential expires soon, or has expired",
                                      "renew it where the service issues it and put it in Settings"),
    ("dashboards", "missing"): ("a network's fleet or device dashboard setting names a "
                                "dashboard its Grafana does not hold, so that page draws none",
                                "set it to a dashboard that Grafana holds"),
    ("dashboards", "unconfirmed"): ("a network's dashboard setting names a dashboard missing "
                                    "from its Grafana's list, and Grafana could not be asked",
                                    "check that Grafana answers, or correct the setting"),
    ("credential-health", "age"): ("a credential is older than the age it is kept",
                                   "rotate it"),
    ("credential-health", "unread"): ("a credential's expiry cannot be read",
                                      "read it where the service shows it"),
    ("redaction", "unhealthy"): ("log redaction is not working: a secret could reach a log",
                                 "read which handler and what got through, then restart Mercury"),
    ("ci", "verdict"): ("the running commit has no CI pass, or its CI runs disagree",
                        "re-run the failed job (or wait for the re-run running), update to a "
                        "newer release CI passed, or find why CI could not be asked"),
    ("scheduled_jobs", "failed"): ("a scheduled quality job's newest scheduled run did not "
                                   "succeed", "read where it failed and fix forward"),
    ("scheduled_jobs", "overdue"): ("a scheduled quality job has not succeeded within its "
                                    "period", "find why its schedule has not run or passed"),
    ("scheduled_jobs", "unread"): ("a scheduled quality job's runs could not be read",
                                   "read what GitHub answered"),
    # Workstream 0 (docs/LOCAL_CI.md) and the deploy bar (2026-11-11): the verdicts on one
    # commit, the gate's or the local runner's against GitHub's.
    ("ci_agreement", "red-after-deploy"): ("GitHub's CI failed the running commit after it was "
                                           "deployed on the gate's or the local runner's green",
                                           "stop; rerun GitHub's run once, then fix forward or "
                                           "roll back"),
    ("ci_agreement", "disagree"): ("the gate or the local CI runner and GitHub's CI disagree "
                                   "on a commit",
                                   "read where the red one failed, and rerun it once"),
    ("ci_agreement", "unread"): ("the gate's note or the local CI runner's record of a commit "
                                 "could not be trusted or read",
                                 "read why, and repair the note or the runner's store"),
    ("reachability", "not-answering"): ("devices are not reachable", "check the path, then each"),
    # C1693: a hand-formatted document cannot be patched (Change it in words, bulk intent).
    ("intent-format", "hand"): ("a device's committed intent does not round-trip through "
                                "Mercury's serialiser, so a patch cannot change it",
                                "normalise its formatting on the device's Configuration tab"),
    ("netbox-secrets", "held"): ("NetBox holds a credential in a device's context",
                                 "mask it, remove it by hand, or repair the record first"),
    # C1344: onboarding writes NetBox once, from the bootstrap golden; a deploy never does.
    ("netbox-lag", "behind"): ("a device's NetBox record holds less than its committed golden: "
                               "interfaces, addresses, prefixes or LLDP cables the import "
                               "would add",
                               "preview the import of that device from its NetBox tab, and "
                               "confirm it"),
    ("records", "mismatch"): ("a record store moved to the records database no longer matches "
                              "its files", "read the first differing line, then move it back "
                              "to its files or find the writer"),
    ("netbox_inventory", "unreadable"): ("a NetBox-sourced network's devices could not be read "
                                         "from NetBox, so the last good read is kept",
                                         "read NetBox's answer, then fix the network's filter "
                                         "or what it names in NetBox"),
    # C2607 (decision 4): a device NetBox lists and no login covers loads in its "no login"
    # state, unreadable; one row per network counts them.
    ("netbox_inventory", "no_login"): ("devices NetBox lists have no login: no credential "
                                       "source covers them, so Mercury reads nothing from "
                                       "them", "add a credential profile for their platform "
                                       "on Credentials › Profiles"),
    ("records", "unreachable"): ("a record store is on the records database and it does not "
                                 "answer, so what it records cannot be written",
                                 "make the database answer (its Test names why), or move the "
                                 "store back to its files"),
    ("freshness", "stale"): ("a source has not been read within its promise, so what it "
                             "shows may no longer be true",
                             "read why its reader has not run (Job health), then let it run"),
    ("pushed", "release"): ("the host runs a release that is wrong to keep running",
                            "update, or find where the running commit came from"),
    ("pushed", "ci_failed"): ("CI failed (or was cancelled) for the newest pushed commit, so the "
                              "Update button refuses it", "the developer fixes forward"),
    # C2514 (the operator, 2026-11-05): a deploy or an Update ended FAILED because the release
    # it put running did not say ready in /health within the bound, or a warm-up step failed.
    ("readiness", "not_ready"): ("the deployed release runs and cannot serve: a warm-up step "
                                 "failed, or it was still warming at the deploy's bound",
                                 "roll back to the previous deployed release (or wait, while "
                                 "it may still finish warming)"),
    ("remote", "publication"): ("a list's history is not on its remote",
                                "push, acknowledge, repair the remote, or verify it"),
    ("host_steps", "owed"): ("a host step a release asked for is not done",
                             "do it, then say so, or decline it with a reason"),
    ("templates", "behind_drops"): ("a template behind the shipped version drops a section of the profile",
                                    "bring in the shipped version on Templates"),
    ("intent", "departs"): ("a device's saved config departs from its committed intent, and "
                            "nothing else here says so (a capture took the change in)",
                            "put it back to intent, or keep it by adding it to intent"),
    ("intent", "unsent"): ("devices hold settings in their committed intent that nothing has "
                           "sent them (a change across many devices that stopped, or an edit "
                           "nobody deployed)",
                           "plan a deploy for them, or change their intent back"),
    ("templates", "behind_blocks"): ("a template behind the shipped version stops a device's "
                                     "round trip the shipped version passes",
                                     "bring in the shipped version on Templates"),
    ("adjacencies", "link"): ("an adjacency intent implies is not up",
                              "check the link and both ends"),
    ("adjacencies", "unmeasured"): ("adjacencies cannot be judged", "check the Prometheus targets"),
    ("adjacencies", "rip_unread"): ("RIP adjacencies cannot be judged: the RIP reader could not "
                                    "read the device", "open the device's Neighbours"),
    # C589: a drop between two scrapes, seen only in the device's own log.
    # C4570 (C534's section 4, approved 2026-10-06): a classified message accelerating.
    ("known_noise_rate", "rising"): ("a message classified as known noise is logged on a "
                                     "device and interface well above its 7-day median today",
                                     "read today's lines of it; acknowledge it for the day if "
                                     "it is still not a fault, or withdraw the classification "
                                     "in History"),
    ("adjacency_log", "flap"): ("a managed device logged a routing adjacency going down, "
                                "outside any planned restart or deploy",
                                "read the device's logs and neighbours; acknowledge it within "
                                "its measured band if the cause is known"),
    # C2446: two routers of one network claim one OSPF router-id, which only the log says.
    ("adjacency_log", "duplicate_router_id"): ("a managed device logged a duplicate OSPF or "
                                               "OSPFv3 router-id: two routers claim one id",
                                               "compare each router's router-id with its "
                                               "committed intent and set back the one that "
                                               "departed"),
    ("restarts", "unplanned"): ("a device restarted and nothing planned it",
                                "read the device's reason and crash file, and check the host then"),
    ("operations", "interrupted"): ("an operation on a device did not finish: the process ended "
                                    "while it held the device",
                                    "read each device as it is now and compare it with its "
                                    "saved config before changing it, then acknowledge what you found"),
    ("adjacencies", "error"): ("a list's intent could not be read for its adjacencies",
                               "fix the intent file the reason names"),
    ("scheduled_rotation", "stopped"): ("a scheduled credential rotation stopped on a failure",
                                        "read the device's rotation result and settle the "
                                        "stage it names, then run Rotate due devices now"),
    ("ai_withheld", "withheld"): ("words that read as instructions to the model were found "
                                  "in the data AI calls carried, and withheld",
                                  "read the lines where they were read and find who wrote "
                                  "them; acknowledge once known"),
    ("reloads", "unverified"): ("a device came back from its reload and was not verified",
                                "press Verify again on its page"),
    # Board H, H7 (docs/HEAL_TO_INTENT.md sections 9 and 10): "Healed, but its notice not
    # delivered" made visible.
    ("notify", "failed"): ("a notification could not be delivered",
                           "read the delivery log's error, fix the relay or the webhook, then "
                           "Test send"),
    # Board H, H3 (docs/HEAL_TO_INTENT.md section 7): what self-healing would have done, in
    # dry run, carried by the device's drift row (it attaches there, keeping the row's action).
    ("heal", "would_heal"): ("self-healing, in dry run, would have healed a device",
                             "mark whether what it would have done was the right fix"),
    # Board H, H6 (H4's finding): a heal whose job ended before it recorded its outcome, which
    # left its decision taken and its incident claimed with nothing to show it.
    ("heal", "interrupted"): ("a heal's job ended before it recorded what it did",
                              "read its step log, read the device against its saved config, then "
                              "acknowledge with what you found"),
    # Board H, H5 and H9 (artboard E): a Tier 2 fix waits for a person, its card on the row.
    ("heal", "proposal"): ("a fix that needs a person waits (Tier 2, Propose)",
                           "review the fix, then approve it (a reason optional) or decline it "
                           "with a reason"),
    # Board H, H9 (artboard E, C2471; docs/HEAL_TO_INTENT.md section 9's table): self-healing
    # halted on a network by a guard (a rate cap, a repeat, a rollback) until a person lifts it.
    ("heal", "halted"): ("self-healing stopped on a network (a rate cap, a repeat, a rollback)",
                         "read why, then lift the halt with a reason"),
    # Board H, H9 (docs/HEAL_TO_INTENT.md section 9's table, C2401): a device held from
    # healing by a guard only a person resolves (its golden departs from its intent, healed
    # past its rate, or many devices departed at once).
    ("heal", "held"): ("a device is held from healing until a person resolves what holds it",
                       "resolve what the hold names (adopt into intent or capture, find what "
                       "keeps changing it, or find the rollout that moved many)"),
    # Board H, H8 (docs/HEAL_TO_INTENT.md sections 9 and 12): self-healing stopped at can't
    # fix; opened, What to do first, then Mercury's facts, then the AI analysis, advisory.
    ("heal", "cant_fix"): ("self-healing could not fix a device's problem",
                           "read what Mercury tried, then the action the reason names (adopt "
                           "into intent, capture, check the link, or decide on the change)"),
    # The operator, 2026-11-16 (decisions (a) and (b)): a heal is Fixed on its verify; its
    # save, golden commit and read again come after, and one that failed, did not match or did
    # not finish is said, never left silently Fixed.
    ("heal", "tail_flag"): ("a device was fixed, and its save, saved config or read again after it "
                            "failed",
                            "open the incident, read the step that failed, then save or "
                            "capture the device"),
    # C3701: an open incident that needs a person and that no other row names (Needs attention
    # and Troubleshooting › Incidents from one state, `_incidents_agree`).
    ("heal", "incident"): ("an open incident needs a person and no other row names it",
                           "open the incident's page and decide what to do"),
    # Board H's amendment, H20 (19.4): self-healing's port bounce held by a guard, or one that
    # did not end bounced and stable (reverted by its timer, repaired, NOT RESTORED, still
    # flapping, its adjacency not formed, its stability unread, or refused at its apply).
    ("heal", "bounce"): ("self-healing's port bounce was held, or did not end bounced and "
                         "stable",
                         "read the bounce's steps on the device's History, check the port and "
                         "its far end, then acknowledge with what you found"),
    # Board H's amendment, H21 and H23 (19.4): self-healing's BGP session clear held by a
    # guard, or one that did not end cleared (the session not back, a soft clear that reset it,
    # its state after unread, the device refusing it, or refused at its act).
    ("heal", "clear"): ("self-healing's BGP session clear was held, or did not end with the "
                        "session Established",
                        "read the clear's steps on the device's History, check the session and "
                        "the neighbour's own device, then acknowledge with what you found"),
    # Board H's amendment, H22 (19.4): self-healing's dampening proposal, a change to intent on
    # a port still flapping after its one bounce, waiting for a person; or approved and not
    # ended dampened (rolled back, unverified, NOT RESTORED, refused at its act).
    ("heal", "dampening"): ("a change to intent waits for a person (dampening on a port still "
                            "flapping), or its approved deploy did not end dampened",
                            "review the change, then approve it by its hash with a reason or "
                            "decline it with a reason; or read what its deploy did on the "
                            "device's History"),
    # Section 12: the AI analysis of a can't-fix stopped at its cap.
    ("heal", "analysis_capped"): ("the AI analysis of what self-healing could not fix stopped "
                                  "at its cap",
                                  "raise the cap in Settings › AI, or leave it off"),
    # The operator, 2026-11-08: an alert rule that can fire after the fold window
    # (`incidents.FOLD_STANDING_S`), or whose timing the stored read does not hold.
    ("heal", "fold_window"): ("an alert rule can fire after self-healing stops taking a symptom "
                              "into its cause's incident, or whether it can is not read",
                              "shorten the rule's pending period or its group's interval"),
    # The operator's item 4 (2026-11-15): an incident closed on its fix's own verified device
    # check whose alert still fires past `waits.HEAL_BOUNDS["alert-after-fix"]`: the device
    # and the alert disagree, its own finding, never a reopened incident.
    ("heal", "alert_after_fix"): ("an alert still fires after the fix for its incident was "
                                  "verified on the device",
                                  "read the port on the device's Monitoring tab, then the "
                                  "alert's rule in Grafana: one of them is wrong"),
    # The operator, 2026-11-16 (`heal.findings`): the findings that replace self-healing's
    # time-based limits; neither stops a fix.
    ("heal", "recurrence"): ("the same problem keeps coming back on a device",
                             "open its newest incident and find what keeps causing it"),
    ("heal", "fight"): ("Mercury keeps fixing something and something keeps undoing it",
                        "find what keeps changing it on the device (this network's "
                        "self-healing settings can stop the fixing meanwhile)"),
    # C2000: the loop does not survive a restart, and does not start again by itself.
    # C1999: a HITL network's threat is seen without opening Responses, one row per incident
    # (one attack, however many switches saw it).
    # Escalated (danger, "unanswered for N minutes") once it has waited the network's
    # sdn_escalate_after_minutes, its team told once (C1999, C2128).
    ("sdn_responses", "awaiting"): ("an SDN incident (one attack, seen on one switch or many) "
                                    "awaits a person on a network, escalated once unanswered "
                                    "past the network's escalation threshold",
                                    "open the incident on SDN › Responses and preview its "
                                    "response at the ingress switch, then confirm it, or "
                                    "dismiss the incident"),
    # C2238 (board S-HR): a high packet rate is watched, never answered, so nothing awaits a
    # person's approval; it is still something to look at while it lasts.
    ("sdn_responses", "watching"): ("a port's high packet rate on a switch whose flows name no "
                                    "transport ports is watched: not called a scan or a flood, "
                                    "nothing proposed and no AI call",
                                    "open it on SDN › Responses to see whether it joins a "
                                    "flood, or dismiss it with a reason"),
    # C1869's, carried into C1999: a controller that does not answer leaves the network's
    # detections and responses blind, and nothing else said so outside SDN › Controllers.
    ("sdn_controllers", "scan_blind"): ("the SDN loop is running and some switches' flows name "
                                        "no transport port, so a port scan across them is not "
                                        "seen as one",
                                        "watch a busy source's ports from its High packet rate "
                                        "row, or run an app whose flows name ports, on SDN › "
                                        "Responses and SDN › Apps"),
    ("sdn_controllers", "app_failing"): ("a controller app Mercury deployed is failing its "
                                         "/health, so it may not be serving its switches",
                                         "read what its /health says on SDN › Apps, then roll "
                                         "its set back or deploy a version that fixes it"),
    ("sdn_controllers", "clock_skew"): ("a controller host's clock and Mercury's differ, so the "
                                        "times its applications write are wrong, and its HTTPS "
                                        "lookups can fail",
                                        "set the time on the host that is wrong, through its NTP "
                                        "service"),
    ("sdn_controllers", "not_answering"): ("a network's SDN controller does not answer the SDN "
                                           "reader, so its switches' flows and threats are not "
                                           "read on that network",
                                           "check the controller answers at its URL, then read "
                                           "its error on SDN › Controllers and correct its "
                                           "connection in the network's Settings if it moved"),
    # The operator, 2026-11-07: a provisional controller Python replaced by a measured one of
    # another minor version (modules/sdn/controller_runtime.py) leaves the network's apps
    # checked against the wrong version.
    ("controller_python", "changed"): ("a network's controller Python is now recorded as "
                                       "another minor version than the one its apps were "
                                       "checked against",
                                       "re-check the network's apps against the version now "
                                       "recorded, then acknowledge with what the check found"),
    ("sdn_loop", "restart_stopped"): ("a network's SDN loop was running and the app's restart "
                                      "stopped it, so its detections are not watched",
                                      "start the loop on SDN › Responses, or leave it stopped"),
    ("sdn_loop", "auto_tripped"): ("AUTO on a network reached one of its own limits, or an action "
                                   "of its own did not end verified, and turned itself off",
                                   "read what AUTO did on SDN › Responses, then turn AUTO on "
                                   "again, or leave it off"),
    # C2018: a switch's restart drops a response's flows and meter before their hard timeout.
    # P6 (board controller-app-deploy, artboard I): a controller app deploy that ended leaving
    # what the controller runs not known, or not back as it was.
    ("controller_deploy", "outcome_unknown"): ("a controller app deploy sent its one command "
                                               "and its outcome was not read, so whether the "
                                               "controller restarted on the new set is not "
                                               "known",
                                               "open its receipt on SDN › Apps and preview a "
                                               "deploy of the set it should run"),
    ("controller_deploy", "not_back"): ("a controller app deploy missed and the controller "
                                        "was not put back as it was (the rollback missed too, "
                                        "or there was nothing to roll back to)",
                                        "open its receipt on SDN › Apps, then preview a deploy "
                                        "of the set it should run"),
    # C2766 (artboards I and J): a controller running other than Mercury's record.
    ("controller_deploy", "drift"): ("what systemd holds for a controller's service differs "
                                     "from the set Mercury's last deploy recorded (an app at "
                                     "another version, missing or extra, its User or its "
                                     "drop-in)",
                                     "preview the redeploy on SDN › Apps to put the record "
                                     "back, or deploy what it runs to make that the record"),
    ("sdn_mitigation", "lost"): ("a response's flows or meter are missing from their switch "
                                 "while their hard timeout has time left, so the threat it "
                                 "answered is not being mitigated",
                                 "re-apply it on SDN › Flows (a preview, then your confirm), "
                                 "or let it expire"),
    ("sdn_mitigation", "policy_lost"): ("a committed policy's flows or meter are missing from "
                                        "their switch, so the traffic it names is handled as "
                                        "if there were no policy",
                                        "put it back on SDN › Policies (a preview, then your "
                                        "confirm), or withdraw it there"),
    # C2766: a switch NetBox marks for OpenFlow left its controller, or never came back to it.
    ("sdn_switches", "not_connected"): ("a switch NetBox marks for OpenFlow is not at its SDN "
                                        "controller, so its flows are not read and no "
                                        "response reaches it",
                                        "open it on SDN › Switches and check that it is up "
                                        "and reaches the controller"),
    # C2935 (Lab 9 B3, board F): a link the topology held is down, its reroute not verified.
    ("sdn_links", "down"): ("a link the SDN topology held is down and its reroute is not "
                            "verified, so the hosts it carried may not reach each other",
                            "open its card on SDN › Responses and verify the reroute, or "
                            "dismiss it with a reason"),
    # C906: nothing was sent; every session to it is refused until a person reviews the key.
    ("host_keys", "changed"): ("a device answered with an SSH host key Mercury does not hold",
                               "re-key it on its page if it was rebuilt, or find what answers "
                               "at its address"),
    # The operator, 2026-10-16: a window took keys no person looked at, one by one.
    ("host_key_windows", "window"): ("a planned window kept new SSH host keys that no person "
                                     "has reviewed", "compare each new key with its device's, "
                                                     "then acknowledge"),
    # Out-of-band ZTP (O6a, modules/nsot/console_ztp.py): a device's latest console run.
    ("console_ztp", "not_blank"): ("a console survey or kick-start found the device not "
                                   "factory-blank, so no kick-start types on it",
                                   "return it to its factory state (erase its startup "
                                   "configuration and reload it), then survey its console "
                                   "again"),
    ("console_ztp", "failed"): ("a console survey or kick-start stopped before its end, so what "
                                "the console holds is not known",
                                "read the run's transcript, check the console server and the "
                                "device, then survey its console again"),
    # PHASE8_PLAN 18.3 rule 4 (C1843): a background AI feature's spend against its own caps.
    ("ai_spend", "warning"): ("a background AI feature has spent 50% or 80% of its day or "
                              "month cap on a network",
                              "read its spend; leave it, turn it off, or change its cap in "
                              "Settings › AI"),
    ("ai_spend", "stopped"): ("a background AI feature reached its day or month cap on a "
                              "network, so it makes no call until the period ends",
                              "leave it stopped, raise its cap, or turn it off in Settings › AI"),
    # PHASE8_PLAN 18.3 rule 10c (C2056): the installation's day cap, and a feature's estimate.
    ("ai_spend", "day_warning"): ("AI spend today has reached 50% or 80% of the installation's "
                                  "day cap",
                                  "open the spend panel to see what is spending; turn a "
                                  "background feature off there, or an admin changes the day "
                                  "cap"),
    ("ai_spend", "day_reached"): ("AI spend today reached the installation's day cap, so every "
                                  "AI call is refused until the day ends",
                                  "open the spend panel to see what spent it; leave it until "
                                  "the day ends, or an admin changes the day cap"),
    ("ai_spend", "over_estimate"): ("a background AI feature's average daily spend is at or "
                                    "above 150% of the estimate it was approved at",
                                    "open the spend panel to review its trigger, caps and "
                                    "estimate against actual; turn it off, or turn it on again "
                                    "in Settings › AI with a new estimate"),
    # Decision 5 of boards AI1 to AI5 (C1953): a background feature's 14-day approval, asked
    # for again 3 days before it ends, and said once it has ended.
    ("ai_spend", "approval"): ("a background AI feature's approval ends within 3 days, or has "
                               "ended, so the gateway refuses its calls from then until an "
                               "admin turns it on again",
                               "turn it on again in Settings › AI, accepting its current "
                               "estimate, or turn it off"),
    # C2084: the provider refused for the workspace's own usage limit, so every AI call is
    # refused until the moment it named.
    ("ai_spend", "workspace_limit"): ("the provider refused a call because its workspace "
                                      "reached the usage limit its admin set, so Mercury "
                                      "refuses every AI call until the moment the provider "
                                      "named",
                                      "an admin raises the workspace's usage limit in the "
                                      "provider's console, then presses Test on the AI "
                                      "(hosted) card; or wait until that moment"),
    # C2047: a call whose row the record of AI calls refused, its cost held against the caps
    # (`reservations.hold_unrecorded`) until the record takes it.
    ("ai_spend", "unrecorded"): ("the record of AI calls refused a sent call's row, so the "
                                 "call is missing from History and its cost is held against "
                                 "the AI caps as a call in flight until the record takes it",
                                 "find why the record of AI calls refuses writes (its disk or "
                                 "records database); Mercury asks it to take the row again at "
                                 "every AI call"),
    # The operator, 2026-10-29 (item 5, cost safety): the one standing spend row, while hosted
    # AI is on and the installation's day cap is unset (an admin chose no cap).
    ("ai_spend", "uncapped"): ("the installation's AI day cap is unset (an admin chose no "
                               "cap), so Mercury stops no AI spend for the day: the "
                               "provider's own limit is the only backstop",
                               "an admin sets a day cap on the AI (hosted) card in Settings › "
                               "Installation › AI"),
}

#: The ways a row leaves the page (the operator, 2026-10-02): the CONDITION RESOLVING (the
#: source reads it fixed: by the action, or by itself), a person ACKNOWLEDGING it with a
#: reason, or TIME passing.
CLEAR_WAYS = ("resolves", "acknowledge", "time")

#: HOW EVERY KIND CLEARS, drawn on the row as "Clears when …" (the operator, 2026-10-02:
#: "for EVERY row kind … state how it clears"). Each entry is the ways (CLEAR_WAYS) and the
#: words; a test holds this to ROW_KINDS both ways, and the words to what each source's code
#: actually does. A row that could never clear is a defect this table makes visible: the
#: repeated authorisation's count only grows, so it was a row for ever until a person could
#: acknowledge it.
CLEARS = {
    ("*", "unreadable"): (("resolves",), "the source is read again successfully"),
    ("job_health", "job"): (("resolves",), "the job's next run or check reads ok (job health "
                            "re-reads every 5 minutes, and as soon as a host job finishes; a "
                            "root-installed helper's row is asked again at the next read of "
                            "this page)"),
    ("job_health", "finding"): (("resolves", "acknowledge"), "a later run of the job finds "
                                "nothing, or a person acknowledges what it found with a "
                                "reason, for a week; past that, or when it finds something "
                                "else, the row shows again"),
    ("job_health", "unscanned"): (("acknowledge", "time"), "a day after detection read again "
                                  "(by time), or a person acknowledges this span with a "
                                  "reason; a later span it skips raises it again"),
    ("drift", "disabled"): (("resolves",), "drift checking is switched back on"),
    ("drift", "never"): (("resolves",), "a drift check runs for this list"),
    ("drift", "failed"): (("resolves",), "a later drift check completes"),
    ("drift", "stale"): (("resolves",), "a drift check runs"),
    ("drift", "drifted"): (("resolves",), "a later drift check finds it matching its saved config, "
                           "or a saved config is recorded for it (a capture answers the stored run)"),
    ("drift", "skipped"): (("resolves",), "a later drift check checks it"),
    ("drift", "unreachable"): (("resolves",), "a later drift check reaches it"),
    ("approvals", "pending"): (("resolves", "time"), "a capture records the device's saved config, "
                               "which closes it, or 48 h pass and it expires (expiry executes "
                               "nothing)"),
    ("onboarding", "credential"): (("resolves",), "the device is abandoned"),
    ("onboarding", "overdue"): (("resolves",), "Verify reaches it, or it is abandoned"),
    ("rollback", "record"): (("resolves",), "the rolled-back record can be read again"),
    ("rollback", "blocked"): (("resolves",), "its intent no longer sends what was rolled back "
                              "(reverted or edited), or a retry is authorised with a reason"),
    ("deploys", "failed"): (("resolves", "acknowledge"), "a later deploy or restore to the "
                            "device finishes clean, or a person acknowledges this one with a "
                            "reason; a later one that fails raises it again"),
    ("deploys", "unsaved"): (("resolves",), "a save of the device after the deploy reads its "
                             "startup config back saved (its page's Persist, or Save), or a "
                             "later deploy or restore to it finishes clean"),
    ("deploys", "held"): (("resolves",), "a save of the device after the deploy reads its "
                          "startup config back saved (its page's Persist, or Save), or a later "
                          "deploy or restore to it finishes clean"),
    ("deploys", "unmet"): (("resolves",), "the adjacency reader, reading after the deploy, sees "
                           "each protocol it names up on the device, or a later deploy or "
                           "restore to it finishes clean"),
    ("deploys", "read_back"): (("resolves", "acknowledge"), "a later deploy or restore to the "
                               "device finishes clean, or a person acknowledges this deploy "
                               "with a reason (a line the device prints in another form); a "
                               "later deploy that misses a line raises it again"),
    ("baseline", "denied"): (("resolves",), "a later save earns a fleet snapshot"),
    ("baseline", "differs"): (("resolves",), "each device's saved config is back at the last "
                              "fleet snapshot, or a later save earns a new one"),
    ("baseline", "unusable"): (("resolves",), "a stored fleet snapshot can be re-applied: a new one "
                               "is earned"),
    ("authorisations", "repeated"): (("acknowledge",), "a person acknowledges it with a reason; "
                                     "the line authorised once more raises it again"),
    ("grafana", "stalled"): (("resolves",), "Grafana evaluates the group again"),
    ("grafana", "incident"): (("resolves",), "the alert stops firing in Grafana (a silence "
                              "keeps it a row, saying who silenced it)"),
    ("grafana", "series"): (("resolves", "acknowledge"), "the alert stops firing, or a person "
                            "acknowledges it within its measured 7-day band; it comes back, "
                            "naming the band and the value, when the value leaves the band, "
                            "and when the series fires again after the acknowledgement, "
                            "unless it named a planned quiet period not yet over"),
    ("grafana", "collector"): (("resolves",), "the streams arrive again and their alerts stop "
                               "firing in Grafana; while fewer devices than the rule counts "
                               "are still lost, each is an item of its own"),
    ("grafana", "rule"): (("resolves",), "the rule reads data and evaluates again"),
    ("grafana", "heartbeat-floor"): (("resolves",), "Grafana shows a heartbeat rule for the "
                                     "device"),
    ("integrations", "down"): (("resolves",), "it answers the next probe (every 60 s)"),
    ("integrations", "refused"): (("resolves",), "the next probe (every 60 s) is accepted"),
    ("credential-health", "expiry"): (("resolves",), "the reader (hourly) reads an expiry more "
                                      "than 30 days away"),
    ("dashboards", "missing"): (("resolves",), "the setting names a dashboard that Grafana holds "
                                "(the row leaves as soon as the setting changes; the reader "
                                "checks the new one within 5 minutes), or Grafana holds it again"),
    ("dashboards", "unconfirmed"): (("resolves",), "the reader's next read (every 5 minutes) "
                                    "asks Grafana and gets an answer"),
    ("credential-health", "age"): (("resolves",), "the reader (hourly) reads it set within "
                                   "180 days, or, for a device rotated by a person only, "
                                   "within its policy's period"),
    ("credential-health", "unread"): (("resolves",), "the reader (hourly) reads its expiry"),
    ("ci", "verdict"): (("resolves",), "a re-run of the failed run passes (read every 15 "
                                       "minutes), or the host runs a newer commit CI passed"),
    ("scheduled_jobs", "failed"): (("resolves", "acknowledge"),
                                   "the workflow's next scheduled run succeeds (read every 30 "
                                   "minutes); a dispatched run does not clear it; or a person "
                                   "acknowledges it with a reason until the workflow's next "
                                   "scheduled run by its cron, when it comes back by itself "
                                   "unless that run succeeded (a later failed run is a new "
                                   "row)"),
    ("scheduled_jobs", "overdue"): (("resolves",), "a scheduled run of the workflow succeeds "
                                    "(read every 30 minutes)"),
    ("scheduled_jobs", "unread"): (("resolves",), "the reader's next read (every 30 minutes) "
                                   "gets the workflow's runs from GitHub"),
    ("ci_agreement", "red-after-deploy"): (("resolves",), "GitHub's latest run for the commit "
                                           "passes (a green rerun), or the host runs another "
                                           "commit (read every 15 minutes)"),
    ("ci_agreement", "disagree"): (("resolves",), "the two agree (a rerun), or a newer commit's "
                                   "two verdicts agree (read every 15 minutes)"),
    ("ci_agreement", "unread"): (("resolves",), "the note or the record reads (a record root's "
                                 "alone), for that commit's tree (read every 15 minutes)"),
    ("redaction", "unhealthy"): (("resolves",), "every log handler masks the canary and no "
                                 "redaction has failed: read again at each read of this page"),
    ("reachability", "not-answering"): (("resolves",), "every device answers its probe again "
                                        "(every 5 s)"),
    ("netbox-lag", "behind"): (("resolves",), "the reader reads NetBox holding the device's "
                               "committed interfaces, addresses, prefixes and cables: at once "
                               "when an "
                               "import, an onboarding's Verify or a saved config commit wakes it, "
                               "else within 5 minutes"),
    ("intent-format", "hand"): (("resolves",), "the device's intent is committed in Mercury's "
                                "own formatting (Normalise's commit, or any edit since, which "
                                "saves in it): the reader reads it at once when the commit "
                                "announces intent, else within 5 minutes"),
    ("netbox-secrets", "held"): (("resolves",), "NetBox no longer holds the credential (masked "
                                 "or removed), at the next hourly read"),
    ("netbox_inventory", "unreadable"): (("resolves",), "the network's next refresh reads "
                                         "NetBox (a refresh of the list, or its next load)"),
    ("netbox_inventory", "no_login"): (("resolves",), "every one of the network's devices "
                                       "resolves a login at its next load (a profile, a "
                                       "credential list or a device login added)"),
    ("records", "mismatch"): (("resolves",), "the files and the table match again, or the store "
                              "is moved back to its files, at the next check (every 5 minutes)"),
    ("records", "unreachable"): (("resolves",), "the records database answers the next check "
                                 "(every 5 minutes), or the store is moved back to its files"),
    ("freshness", "stale"): (("resolves",), "the source is read again within its promise"),
    ("pushed", "release"): (("resolves",), "the host runs the commit the remote holds"),
    ("pushed", "ci_failed"): (("resolves",), "a newer commit is pushed (its update is offered "
                              "once CI passes it), or the host runs this one"),
    ("readiness", "not_ready"): (("resolves",), "the running process's /health says ready, or "
                                 "another release runs (a rollback landed, or a later deploy "
                                 "by either route)"),
    ("remote", "publication"): (("resolves",), "the remote holds the list's history: pushed, "
                                "after a held push is acknowledged in History's Remote "
                                "set-up"),
    ("templates", "behind_drops"): (("resolves",), "the template is brought to the shipped version, or "
                                    "the profile no longer has the section it drops"),
    ("intent", "departs"): (("resolves",), "the device's next measurement (Restore intent, a "
                            "deploy, a capture or Save all configs) reads it at its intent, or "
                            "its intent is changed to what it runs"),
    ("intent", "unsent"): (("resolves",), "each device is deployed to, or its intent is changed "
                           "to what its saved config holds"),
    ("templates", "behind_blocks"): (("resolves",), "the template is brought to the shipped "
                                     "version, or the device's round trip passes on it"),
    ("host_steps", "owed"): (("resolves", "acknowledge"), "its check finds it done, or a person "
                             "says it is done, or declines it with a reason, on the Update "
                             "page (History keeps either)"),
    ("adjacencies", "link"): (("resolves",), "the next read finds the adjacency up"),
    ("adjacencies", "unmeasured"): (("resolves",), "Prometheus scrapes the protocol again"),
    ("adjacencies", "rip_unread"): (("resolves",), "the RIP reader reads the device again"),
    ("adjacency_log", "flap"): (("resolves", "acknowledge", "time"),
                                "a day with no unexplained drop logged (by time, a day after the "
                                "last), or acknowledged within its band: the highest daily count "
                                "of the last 7 days, holding while the day's count stays at or "
                                "under it, covering the drops up to the acknowledgement and the "
                                "cycle then under way until it settles (any later drop raises "
                                "it again), or a planned quiet period to its expiry"),
    ("adjacency_log", "duplicate_router_id"): (("resolves",),
                                               "no device logs the duplicate for 165 s (the "
                                               "line repeats about every 66 s while two "
                                               "routers hold the id), at the reader's next "
                                               "read (every 2 minutes)"),
    ("adjacencies", "error"): (("resolves",), "the intent file can be read"),
    ("operations", "interrupted"): (("acknowledge",), "a person acknowledges it with a reason, "
                                    "after reading the devices; the record stays in the network's "
                                    "record of interrupted operations"),
    ("known_noise_rate", "rising"): (("acknowledge", "time"),
                                     "a person acknowledges it with a reason for the UTC day, "
                                     "or at 00:00 UTC, when the day it counts ends; the next "
                                     "day raises it again only if that day's count is again "
                                     "well above the median"),
    ("restarts", "unplanned"): (("acknowledge", "time"), "a person acknowledges it with a "
                                "reason, or 7 days after the restart; History keeps it either "
                                "way"),
    ("sdn_responses", "awaiting"): (("resolves",), "the incident's response is applied, or the "
                                    "incident is dismissed, on SDN › Responses (escalation "
                                    "never clears it: it only raises it to danger)"),
    ("sdn_responses", "watching"): (("resolves",), "the flood rule fires for the same port or "
                                    "source (the row joins that incident's), the rate falls "
                                    "below the threshold (it ends), or a person dismisses it on "
                                    "SDN › Responses"),
    ("sdn_controllers", "scan_blind"): (("resolves",), "the loop stops, by itself or on Stop, "
                                        "or the SDN reader's next read (every 30 s) finds each "
                                        "switch's flows naming a transport port"),
    ("sdn_controllers", "app_failing"): (("resolves",), "the SDN reader's next read (every "
                                         "30 s) finds each app's /health OK, or a deploy "
                                         "leaves the app out of its controller's set"),
    ("sdn_controllers", "clock_skew"): (("resolves",), "the SDN reader's next read (every 30 s) "
                                        "finds the two clocks within 5 s"),
    ("sdn_controllers", "not_answering"): (("resolves",), "the SDN reader's next read (every "
                                           "30 s) finds each controller named answering, or "
                                           "the connection is removed from the network's "
                                           "Settings"),
    ("controller_python", "changed"): (("resolves", "acknowledge"),
                                       "the network's apps are re-checked against the version "
                                       "now recorded (the check of its registered apps records "
                                       "the re-check), or a person acknowledges this change "
                                       "with a reason; a later change of minor version raises "
                                       "it again"),
    ("sdn_loop", "restart_stopped"): (("resolves", "time"), "the loop is started again on SDN "
                                      "› Responses, or 24 hours after the restart (the loop's "
                                      "log keeps the stop either way)"),
    ("sdn_loop", "auto_tripped"): (("resolves", "time"), "a person turns AUTO on again, or 24 "
                                   "hours after it turned itself off (History keeps it either "
                                   "way)"),
    ("controller_deploy", "outcome_unknown"): (("resolves",), "the controller's next deploy "
                                               "from SDN › Apps writes a receipt whose outcome "
                                               "is known"),
    ("controller_deploy", "not_back"): (("resolves",), "the controller's next deploy from SDN › "
                                        "Apps leaves it running a set Mercury recorded "
                                        "(deployed, or rolled back to the request before)"),
    ("controller_deploy", "drift"): (("resolves",), "the controller drift reader reads the "
                                     "unit as the record (after a restart or a change seen by "
                                     "the SDN reader, a deploy, or within 6 hours), or a "
                                     "deploy records what it runs"),
    ("sdn_mitigation", "lost"): (("resolves", "time"), "the SDN reader reads the response's "
                                 "flows and meter installed again (after its Re-apply… on "
                                 "SDN › Flows), or their hard timeout passes, when the "
                                 "response would have expired anyway, or a newer response "
                                 "answers the same threat on that switch (its detection fired "
                                 "again and was answered as new)"),
    ("sdn_mitigation", "policy_lost"): (("resolves", "time"), "the SDN reader reads the policy's "
                                        "flows and meter installed again (after its Put back… on "
                                        "SDN › Policies), or the policy is withdrawn there, or "
                                        "its hard timeout passes, when it would have expired "
                                        "anyway"),
    ("sdn_switches", "not_connected"): (("resolves",), "the SDN reader's next read (every 30 s) "
                                        "finds each switch named listed by a controller, or "
                                        "the network's committed export no longer marks it for "
                                        "OpenFlow"),
    ("sdn_links", "down"): (("resolves",), "its reroute is verified (Verify the reroute on SDN › "
                            "Responses, or AUTO's verify, reads every host pair delivered "
                            "around the link), or the loop's next pass finds the link listed "
                            "and both its ports up and closes its card, or a person dismisses "
                            "the card with a reason"),
    ("scheduled_rotation", "stopped"): (("resolves",), "a later run (Rotate due devices now on "
                                        "Credentials › Profiles) finishes without a failure, "
                                        "or the failed device's rotation is committed (its "
                                        "device page's Rotate); until then the timer starts "
                                        "no scheduled run"),
    ("reloads", "unverified"): (("resolves",), "a later record for the device replaces it: "
                                "Verify again on its page, or another reload"),
    ("ai_withheld", "withheld"): (("acknowledge", "time"),
                                  "a day after the last AI call that withheld a line (by "
                                  "time), or acknowledged with a reason once the lines are "
                                  "read and their writer found"),
    ("heal", "would_heal"): (("resolves", "time"),
                             "a person marks the record right or wrong, or a later fix of the "
                             "same problem is verified on the device (the record closes "
                             "with it), or 7 days pass"),
    ("heal", "interrupted"): (("resolves", "acknowledge"),
                              "a later decision finds the device with nothing to heal, or a "
                              "later heal of it is healed and verified; or acknowledged with "
                              "what was found on the device"),
    ("heal", "proposal"): (("resolves",),
                           "a person approves it on its card (Mercury then sends it, recorded "
                           "as approved by them, and History records what it did), or declines "
                           "it there with a reason; "
                           "or self-healing's next read of the device finds it back at intent "
                           "(withdrawn) or changed again (withdrawn and made again)"),
    ("heal", "halted"): (("resolves",),
                         "a person lifts the halt on this item with a reason (Lift the halt), "
                         "recorded with their name in the network's heal decisions"),
    ("heal", "held"): (("resolves", "acknowledge"),
                       "a later decision of the device (its next incident, judged again) "
                       "replaces it; or acknowledged with what was resolved"),
    ("heal", "cant_fix"): (("resolves", "acknowledge"),
                           "a later decision finds the device with nothing to heal, or a later "
                           "heal of it is healed and verified; or acknowledged with a reason"),
    ("heal", "tail_flag"): (("resolves", "acknowledge"),
                            "a later heal of the device ends with its save, saved config and read "
                            "again done; or acknowledged with a reason"),
    ("heal", "incident"): (("resolves", "acknowledge"),
                           "the incident is resolved or no longer needs a person (its page "
                           "says which), or another row names it; or acknowledged with a "
                           "reason"),
    ("heal", "bounce"): (("resolves", "acknowledge", "time"),
                         "a later bounce of the same port ends bounced and stable, or 7 days "
                         "pass; or acknowledged with what was found on the "
                         "port"),
    ("heal", "clear"): (("resolves", "acknowledge", "time"),
                        "a later clear of the same BGP neighbour ends cleared, or 7 days pass; "
                        "or acknowledged with what was found on the session"),
    ("heal", "dampening"): (("resolves", "time"),
                            "a person approves it on its card (approved and verified) or "
                            "declines it there with a reason; or the port needs no bounce for 24 "
                            "hours (resolved by time, its Approve then refused as lapsed); an "
                            "approved deploy that did not end dampened clears with a later need "
                            "of the port, or 7 days after it"),
    ("heal", "analysis_capped"): (("resolves", "time"),
                                  "a later analysis on the network runs, an admin raises the "
                                  "cap, or the cap's period (its day or its month) ends"),
    ("heal", "fold_window"): (("resolves",),
                              "a grafana-alerts read holds every rule's pending period and its "
                              "group's interval, and each sum is within the fold window "
                              "(250 s), or self-healing is turned off on the network"),
    ("heal", "alert_after_fix"): (("resolves",),
                                  "the alert resolves: a grafana-alerts read no longer holds "
                                  "it firing on the device"),
    ("heal", "recurrence"): (("resolves", "acknowledge", "time"),
                             "the problem happens fewer times than this network's recurrence "
                             "count within its recurrence window (its self-healing settings), "
                             "or a person acknowledges it; acknowledged, it comes back only "
                             "when the count is reached again, counted from the "
                             "acknowledgement"),
    ("heal", "fight"): (("resolves", "acknowledge", "time"),
                        "fewer of its fixes are undone within this network's fight window than "
                        "its fight count (its self-healing settings), or a person acknowledges "
                        "it; acknowledged, it comes back only when the count is reached again, "
                        "counted from the acknowledgement"),
    ("notify", "failed"): (("resolves", "acknowledge"),
                           "the next delivery to that destination succeeds (an incident's "
                           "notice or a Test send), or the destination is turned off or "
                           "removed, or a person acknowledges this failure with a reason; a "
                           "later failure raises it again"),
    ("host_keys", "changed"): (("resolves",), "a session finds the device answering with the "
                               "key Mercury holds: after a re-key on its page keeps the new "
                               "one, or when the device answers with the held key again"),
    ("host_key_windows", "window"): (("acknowledge",), "a person acknowledges it with a "
                                     "reason, after comparing the keys; each key stays in "
                                     "History with the one it replaced"),
    ("console_ztp", "not_blank"): (("resolves", "acknowledge"), "a later console survey of the "
                                   "device finds it factory-blank, or a later kick-start "
                                   "completes, or a person acknowledges this run with a "
                                   "reason; a later run that finds it so raises it again"),
    ("console_ztp", "failed"): (("resolves", "acknowledge"), "a later console survey of the "
                                "device completes, or a later kick-start completes, or a "
                                "person acknowledges this run with a reason; a later run that "
                                "stops raises it again"),
    ("ai_spend", "warning"): (("resolves", "time"), "the day or month it counts ends (the cap's "
                              "day boundary), or an admin raises the cap until the spend is "
                              "under 50% of it, or turns the feature off"),
    ("ai_spend", "stopped"): (("resolves", "time"), "the day or month whose cap it reached ends "
                              "(the cap's day boundary), or an admin changes the cap, or turns "
                              "the feature off"),
    ("ai_spend", "day_warning"): (("resolves", "time"), "the day ends (the day cap's midnight), "
                                  "or an admin changes the day cap until today's spend is under "
                                  "50% of it or sets no cap, or turns hosted AI off"),
    ("ai_spend", "day_reached"): (("resolves", "time"), "the day ends (the day cap's midnight), "
                                  "or an admin changes the day cap to above today's spend or "
                                  "sets no cap, or turns hosted AI off"),
    ("ai_spend", "over_estimate"): (("resolves",), "its average daily spend falls under 150% of "
                                    "its estimate, or an admin turns it on again with a new "
                                    "estimate, or it is turned off (by an admin, or by its "
                                    "approval's end)"),
    ("ai_spend", "approval"): (("resolves",), "an admin turns the feature on again in "
                               "Settings › AI (a new 14-day approval, its estimate accepted "
                               "again), or turns it off; its end passing does not clear it: "
                               "the row then says the approval ended"),
    ("ai_spend", "workspace_limit"): (("resolves", "time"), "the moment the provider named "
                                      "passes (when it named none, 10 minutes after its "
                                      "refusal, when the next call asks again), or a call is "
                                      "answered (the AI card's Test, after an admin raised the "
                                      "limit), or an admin turns hosted AI off"),
    ("ai_spend", "unrecorded"): (("resolves",), "the record of AI calls takes the call's row: "
                                 "Mercury asks it again at every AI call, and the call is then "
                                 "counted from the record, its reservation gone"),
    ("ai_spend", "uncapped"): (("resolves",), "an admin sets a day cap on the AI (hosted) card "
                               "(Settings › Installation › AI); never by time, so no cap is "
                               "never silent while AI is on (with hosted AI off no call is "
                               "made, and it is not drawn until AI is on again)"),
}

#: The kinds a person acknowledges HERE, with "Acknowledge…" on the row (modules/
#: acknowledgements.py): an event that cannot un-happen. Each row of these kinds carries
#: its *event*, so an acknowledgement covers that event and never a later one. Other kinds
#: whose CLEARS names acknowledge do it through their own control, named in their words.
ACKNOWLEDGED_HERE = frozenset({("restarts", "unplanned"), ("authorisations", "repeated"),
                               ("operations", "interrupted"),
                               # Within its measured band, never for good (C433).
                               ("grafana", "series"),
                               # A window's new host keys, once it has closed (C906).
                               ("host_key_windows", "window"),
                               # Within its measured band of daily drops (C589, C433's shape).
                               ("adjacency_log", "flap"),
                               # One UTC day's rate of a classified message (C4570): the
                               # next day's is its own event.
                               ("known_noise_rate", "rising"),
                               # The newest call that withheld a line (C2272): a later one
                               # raises the row again.
                               ("ai_withheld", "withheld"),
                               # One delivery's last failure (board H, H7): a later failure
                               # raises the row again.
                               ("notify", "failed"),
                               # One deploy's lines verify could not read back, the device
                               # printing them in another form (C1542): that deploy only.
                               ("deploys", "read_back"),
                               # One deploy, restore or command plan that did not finish
                               # clean, by its receipt (C4308, the operator, 2026-11-27): it
                               # clears only by a later run, so a person who read the receipt
                               # and found nothing more to do says so; a later failure is a
                               # new receipt and raises it again.
                               ("deploys", "failed"),
                               # One span self-healing's detection skipped, by its bounds
                               # (C4309): no action scans it, so only time or a person's word.
                               ("job_health", "unscanned"),
                               # What a job that ran well found (C1791), by what it names,
                               # and only for a week (`acknowledgements.EXPIRES`).
                               ("job_health", "finding"),
                               # One console run (O6a): that run only, by its id.
                               ("console_ztp", "not_blank"), ("console_ztp", "failed"),
                               # One interrupted heal (board H, H6), by its decision's id.
                               ("heal", "interrupted"),
                               # One can't-fix incident (board H, H8), by its incident's id.
                               ("heal", "cant_fix"),
                               # One heal's tail that flagged (2026-11-16), by its decision.
                               ("heal", "tail_flag"),
                               # One open incident no other row names (C3701), by its id.
                               ("heal", "incident"),
                               # One hold a person resolves (board H, H9), by its decision.
                               ("heal", "held"),
                               # A recurrence or a fight (the operator, 2026-11-16), counted
                               # from the acknowledgement: it returns only when the count
                               # from then is reached (`_heal_finding_rows`); a note optional
                               # (`NOTE_OPTIONAL`).
                               ("heal", "recurrence"), ("heal", "fight"),
                               # One held or failed port bounce (board H, H20), by its
                               # decision: a later bounce of the port raises its own row.
                               ("heal", "bounce"),
                               # One held or failed BGP session clear (H23), by its decision:
                               # a later clear of the neighbour raises its own row.
                               ("heal", "clear"),
                               # One change of a network's controller Python, by its id
                               # (the operator, 2026-11-07): a later change raises it again.
                               ("controller_python", "changed"),
                               # A scheduled quality job's failed newest run (the operator,
                               # 2026-11-11), by the run's id, and only until the workflow's
                               # next scheduled run (`acknowledgements.EXPIRES`).
                               ("scheduled_jobs", "failed")})

#: Words that say there is nothing to do: an action is a thing a person does.
NOT_AN_ACTION = ("nothing to do", "it is information", "is what is known",
                 "is all that is recorded", "no remedy is recorded", "whole of what is known")


class RowRefused(ValueError):
    """A row missing a part it must have."""


def _iso(ts) -> str:
    if ts is None:
        return None
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def row(*, source: str, kind: str, key: str, what: str, cause: str, action: dict,
        level: str, devices=(), since=None, operands: dict = None,
        attach_to: str = None, event: str = None, clears_at=None, read_at=None,
        changes_at=None) -> dict:
    """The only constructor for a Needs attention row.

    *kind* names the row's declared kind (ROW_KINDS): what is wrong and the
    action a person takes. An undeclared kind, an information level, or an
    action whose words say there is nothing to do is refused: a fact nobody
    can act on goes to its own page's detail, never here.

    *attach_to* names another row's id this one is ABOUT (a queued drift
    item is about its device's drift row). The page merges it into that row
    instead of drawing a second row about one event; it stands alone only
    when that row is absent.

    *event* names the one event a row of an ACKNOWLEDGED_HERE kind is about (a restart's
    time), which an acknowledgement is keyed on; such a row without one is refused, since
    an acknowledgement of it could not tell this event from the next.

    *changes_at* is the moment the row escalates if no one answers it (an SDN response's
    escalation, C2129): drawn as "Escalates at …", and a moment the badge recomputes at."""
    missing = [n for n, v in (("source", source), ("key", key), ("what", what),
                              ("cause", cause)) if not str(v or "").strip()]
    if not isinstance(action, dict) or not str(action.get("label") or "").strip():
        missing.append("action")
    if missing:
        raise RowRefused(f"a Needs attention row without {', '.join(missing)} "
                         "says something is wrong and not why or what to do")
    # A source read for one network's own configuration ("grafana@branch", P.8 step 5) is the
    # same kind of source: its rows are declared, cleared and acknowledged as the base's.
    base = source.split("@", 1)[0]
    if (base, kind) not in ROW_KINDS and ("*", kind) not in ROW_KINDS:
        raise RowRefused(f"row kind {source}/{kind} is not declared in ROW_KINDS with what "
                         "is wrong and the action a person takes")
    if level not in LEVELS:
        raise RowRefused(f"level {level!r} is not one of {LEVELS}: a fact nobody acts on "
                         "belongs on its own page's detail, not in Needs attention")
    said = str(action["label"]).lower()
    if any(p in said for p in NOT_AN_ACTION):
        raise RowRefused(f"the action {action['label']!r} says there is nothing to do: a row "
                         "with no action belongs on its own page's detail")
    declared = (base, kind) if (base, kind) in ROW_KINDS else ("*", kind)
    ways, when = CLEARS[declared]
    acknowledgeable = declared in ACKNOWLEDGED_HERE
    if acknowledgeable and not str(event or "").strip():
        raise RowRefused(f"a {source}/{kind} row is acknowledged per event, and names none")
    return {"id": f"{source}:{key}", "source": source, "kind": kind, "what": what,
            "clears": {"ways": list(ways), "when": when},
            # When a row that clears by TIME will clear (an approval's expiry, an unplanned
            # restart's seven days): nothing announces that moment, so the page and the
            # sidebar's count re-read at it (the operator, 2026-10-02: the count must be right
            # at all times).
            "clears_at": _iso(clears_at) if clears_at else None,
            # When a row CHANGES by time without clearing (an SDN response escalating, C2129),
            # re-read at that moment as `clears_at` is, so it is never a source's cadence late.
            "changes_at": _iso(changes_at) if changes_at else None,
            "event": str(event) if event else None, "acknowledge": acknowledgeable,
            "devices": [d for d in devices if d], "since": _iso(since),
            # When the reading behind the row was taken, for a row drawn from a stored value
            # (C439: a job-health row stayed wrong for minutes, and nothing showed its age).
            "read_at": _iso(read_at) if read_at else None,
            "cause": cause, "operands": dict(operands or {}),
            "action": {"known": True, **action}, "level": level,
            "attach_to": attach_to, "attached": [],
            # Stage 8 attaches its triage HERE, on the row, never as a row of
            # its own (NSOT_PLAN 8.6): two rows about one event is the
            # three-reports problem restated on the page.
            "triage": None}


def source_result(source: str, label: str, *, read_at: float, took_ms: int,
                  rows=None, checked: str = "", error: str = "",
                  value_at: float = None, stale_after_seconds: int = None,
                  reader: str = None, detail: str = "", held=None,
                  not_applicable=None, marked: str = "", waiting=None) -> dict:
    """One source, read. *error* makes the source a row of its own.

    *read_at* is when this request read the source; *value_at* is the time of
    the VALUE it shows (section 1a), which for a stored result (the last drift
    run) is earlier, and for a live read (job health) is the same. Collapsing
    them would draw a day-old drift run as read "just now".

    *stale_after_seconds* is how long the value stays current, by the
    source's own promise (a reader's interval times its staleness factor, a
    drift run's interval times two). Today's panel judged age against it on
    its own clock (the live-data contract, 7.2 step 13) until it left with
    today's index at 7.8 (2026-10-17, P7-27); v2's list draws each source's
    value age, and `needs_attention` does not carry the promise to the page.
    None means the value was read for this request.

    *reader* names the reader job behind a stored value (today's panel used it
    to tell that job health's row for a stopped reader already covered a stale
    source).

    *checked* says what was FOUND, for a person; *detail* is the debugger's
    part (endpoints, read costs), drawn one level down, on hover (the
    operator's presentation rule, 2026-09-28).

    *held* lists each signal a planned window explained (`_held`), the structured twin of the
    words *checked* gives them: the operation's card reads it (board PS).

    *not_applicable* lists each check of this source that is marked rather than read
    (``{"check", "why", "mark"}``): one the installation has no use for (C2521,
    `modules/installation_kind.py`, "not applicable on a laptop kit", the default mark), or one
    about a network with no devices ("no devices yet", `NO_DEVICES`). Each is drawn as its own
    line under What was checked, never a row. *marked* is the mark's words when the whole
    source is one such check, its *checked* the reason.

    *waiting* lists each check of this source whose read is inside its dependency's start
    grace (``{"check", "why"}``, C2568, reader_job rule 14): each its own line under What was
    checked, drawn as not ok and never a row."""
    if error:
        # Kept where it outlives the row (the operator, 2026-09-29): a transient
        # "could not be read: Approvals" cleared on the next read, and nothing
        # anywhere said which read failed or why.
        log.warning("attention: %s could not be read: %s", label, error)
        # The reader the read was of stays on the result (C3068), so its row offers Run the
        # check again (`assemble` gives each row its source's reader): an unreadable source
        # is the one a person most needs to ask again.
        return {"source": source, "label": label, "state": "unreadable",
                "read_at": _iso(read_at), "value_at": None, "took_ms": took_ms,
                "reader": reader, "checked": "nothing: the read failed",
                "rows": [row(source=source, kind="unreadable", key="unreadable", level="unknown",
                             what=f"{label} could not be read",
                             cause=(f"{error}. This is not the same as nothing needing "
                                    "attention: whatever this source would show is "
                                    "unknown until it can be read"),
                             action={"label": "Find why the source cannot be read: "
                                              "the cause above names what failed",
                                     "known": False})]}
    if not checked:
        raise RowRefused(f"source {source!r} read without saying what it looked at: "
                         "an empty result must say what was checked")
    return {"source": source, "label": label, "state": "read",
            "read_at": _iso(read_at),
            "value_at": _iso(read_at if value_at is None else value_at),
            "stale_after_seconds": stale_after_seconds, "reader": reader, "detail": detail,
            "took_ms": took_ms, "checked": checked, "rows": list(rows or []),
            "held": list(held or []), "not_applicable": list(not_applicable or []),
            "marked": str(marked or ""), "waiting": list(waiting or [])}


#: The state of a source that has no value to show because its reader is inside its
#: dependency's start grace (C2568): not read, not unreadable, never a row.
WAITING = "waiting"


def _waiting_source(source: str, label: str, doc: dict, *, read_at: float,
                    took_ms: int) -> dict:
    """The result of a source whose reader has never stored a value and whose latest read is
    inside its dependency's start grace (reader_job rule 14), or None to draw it as before:
    one line under What was checked, "waiting for NetBox to answer (since ..., grace until
    ...)", marked as not ok (its state is not "read"), with no row and no value time."""
    from modules import reader_job

    w = reader_job.waiting(doc)
    if not w:
        return None
    return {"source": source, "label": label, "state": WAITING, "read_at": _iso(read_at),
            "value_at": None, "took_ms": took_ms, "checked": reader_job.waiting_words(w),
            "rows": [], "reader": (doc or {}).get("reader"), "waiting": []}


def _still_waiting(doc: dict, what: str) -> list:
    """A source drawing its reader's last good value while the latest read is inside its
    dependency's start grace: that wait as one line (``waiting=`` of `source_result`)."""
    from modules import reader_job

    w = reader_job.waiting(doc)
    return [{"check": what, "why": reader_job.waiting_words(w)}] if w else []


#: The mark of a device-level check on a network that holds no device (the operator,
#: 2026-11-05): said under What was checked, never a row, on any installation; the network's
#: first device makes the check a real row again, unchanged.
NO_DEVICES = "no devices yet"


def _no_devices_why(lst: str, presence=None) -> str:
    """Why network *lst*'s device-level checks are marked `NO_DEVICES`, or "": only when its
    inventory is READ and holds no device (`device.presence`, no per-device work). An
    unreadable inventory is never "no devices": its checks stay what they were."""
    from modules import device

    got = (presence or device.presence)(lst)
    if got.get("state") != "none":
        return ""
    return f"{lst} holds no device ({got.get('why') or 'none listed'})"


def _no_devices_source(source: str, label: str, lst: str, what: str, presence=None):
    """The result of a source whose every check is about network *lst*'s devices, when it has
    none: one line, "no devices yet: ...", and no row; None to read the source as before."""
    why = _no_devices_why(lst, presence)
    if not why:
        return None
    return source_result(source, label, read_at=time.time(), took_ms=0, marked=NO_DEVICES,
                         checked=f"{NO_DEVICES}: {why}, so {what}; it is checked again from "
                                 "its first device")


#: The sources that draw an outside service's reader, each with that reader (C2512).
OUTSIDE_SOURCES = {"ci": "ci-verdict", "pushed": "app-pushed", "ci_agreement": "ci-agreement",
                   "scheduled_jobs": "scheduled-jobs"}


def _not_applicable_source(source: str, label: str):
    """The result of a source this installation has no use for as a whole (C2521: the laptop
    kit's server-only sources, `installation_kind.SOURCES`), or None to read it as before. Its
    finding is the reason, "not applicable on a laptop kit: ...", one line under What was
    checked; it is not read and raises no row. A source whose reader asks GitHub is marked the
    same way while the installation has that turned off (C2512, `OUTSIDE_SOURCES`)."""
    from modules import installation_kind as K

    why = K.source(source)
    if not why:
        from modules import reader_job

        off = reader_job.outside_off(OUTSIDE_SOURCES.get(source, ""))
        return source_result(source, label, read_at=time.time(), took_ms=0, checked=off,
                             marked=reader_job.OUTSIDE_MARK) if off else None
    return source_result(source, label, read_at=time.time(), took_ms=0,
                         checked=f"{K.MARK}: {why}", marked=K.MARK)


def _held(source: str, got: dict, devices, what: str, *, margin: float = None) -> dict:
    """One signal a planned window explained and the source held (PHASE8_PLAN 20.2): what the
    operation's card lists as an expected effect (board PS; `expected_effects`), beside the
    words *checked* says. *got* is `restarts.explained_by`'s (or `holding`'s) answer; *margin*
    the settle time the source held it for (default `restarts.SETTLE_SECONDS`)."""
    from modules import restarts as R

    margin = R.SETTLE_SECONDS if margin is None else margin
    return {"source": source, "window": R.window_id(got["window"]),
            "devices": sorted({d for d in devices if d}), "what": what,
            "how": got.get("how", "restarting"), "back_by": R._iso(got["end"] + margin)}


# ---------------------------------------------------------------------------
# Source: job health (the first source; C54's rows already had the shape)
# ---------------------------------------------------------------------------

#: How each job-health state reads as WHAT is wrong, and how loud it is.
_JOB_STATES = {
    "failing": ("is failing", "danger"),
    "never_succeeded": ("has never succeeded", "danger"),
    # C2568 (reader_job rule 14): inside its dependency's start grace, drawn as its own line
    # under What was checked (WAITING_JOB_STATES), never a row; past the grace it is failing.
    "waiting": ("is waiting for its dependency to answer", "unknown"),
    # C2241: an optional outside service not asked, its own line too (WAITING_JOB_STATES).
    "not_asked": ("could not ask its optional outside service", "unknown"),
    "not_installed": ("is not installed", "danger"),
    "stale": ("has not succeeded recently", "warning"),
    # C3330: self-healing's own syslog read cannot read (its row names the network and since
    # when), a span it could not scan when it read again, and a reader thread Mercury keeps
    # starting again (reader_job's supervisor). Warnings, the operator's rule (2026-11-12):
    # critical is a network outage; detection's blindness also reaches every team as a
    # notice (modules/heal/blind_notice.py).
    "blind": ("can't see configuration changes", "warning"),
    "unscanned": ("did not scan a span of configuration changes", "warning"),
    "restarting": ("keeps stopping, and Mercury keeps starting it again", "warning"),
    # A run that ended ok and found something for a person (C1791): never "failing", which
    # is the job not running; its findings are in the detail.
    "found": ("ran and found something to look at", "warning"),
    "unknown": ("could not be checked", "unknown"),
    "unset_guard": ("is an empty setting that switches off a guard", "warning"),
    "contradiction": ("is declared not applicable and is also set", "warning"),
    "not_safe_to_reboot": ("would not survive a reboot", "danger"),
    # The startup check could not READ a device: not the critical finding
    # above (the operator, 2026-10-01), and a warning only once it persists.
    "unread": ("could not read a device this hour", "unknown"),
    "unread_persisting": ("has not read a device for hours", "warning"),
    # Devices reporting one serial: information, said under What was checked (EXPECTED).
    "shared": ("is reported by more than one device", "unknown"),
    # A pending onboarding's bootstrap credential, staged until Verify or Abandon clears
    # it (C1159): expected, said under What was checked (EXPECTED), never a rotation.
    "onboarding_staged": ("holds a pending onboarding's bootstrap credential", "unknown"),
    "not_recorded": ("was rotated and not recorded", "danger"),
    # C366: an adoption adds the tool's account and rotates nothing, so its staged password is
    # said as the adoption's, never as a rotation not recorded.
    "adoption_not_recorded": ("staged an adoption's password and did not record it",
                              "danger"),
    "revert_failed": ("failed a rotation and its revert", "danger"),
    "neither_accepted": ("accepts neither its staged nor its recorded credential", "danger"),
    "at_budget": ("has no SSH session left for the next operation", "warning"),
    "leaked": ("holds an operation's SSH session past ten minutes", "warning"),
    "mixed_version": ("is running a different commit from its checkout", "danger"),
    "socket_down": ("is not listening", "danger"),
    "mismatch": ("does not match what was declared", "warning"),
    "not_run": ("has never run on this host", "warning"),
    "not_monitored": ("is not configured for an integration the network uses", "warning"),
    "breakglass_stale": ("is out of date: it cannot recover a device rotated since its export",
                         "danger"),
    # C2032: rotated since its export, inside the day after the first such rotation
    # (`job_health.BREAKGLASS_BEHIND_HOURS`): a warning naming its deadline; danger past it.
    "breakglass_behind": ("is behind: export it again by its deadline, or it cannot recover a "
                          "device rotated since its export", "warning"),
    "breakglass_not_intact": ("emergency access backup's last download did not arrive intact",
                              "danger"),
    # No export of the network is logged (`breakglass.currency`'s "never"): known, and a thing
    # to do, so never "could not be checked" (the operator, 2026-11-10). A warning, as the
    # Credentials page draws the same state ("none exported").
    "breakglass_never": ("has no emergency access backup: none has been exported", "warning"),
    "breakglass_drill_overdue": ("emergency access backup has not been opened offline for 90 days",
                                 "warning"),
    # The Update button's root-owned updater (docs/UPDATE.md).
    "writable": ("is run as root and writable by someone else", "danger"),
    "cannot_run": ("cannot run: a program it needs is missing or not root's", "danger"),
    "path_inactive": ("is not watching for update requests", "danger"),
    "differs": ("differs from this release's copy", "warning"),
    # The nightly VM images' storage (B6). These four reached the page as
    # "reads will_not_fit" in danger (C288): every state job health can
    # write has its words here, held by test_job_health.
    "will_not_fit": ("has too little free space for the next run's largest image", "warning"),
    "images_missing": ("holds less than the newest images add up to: one was removed", "danger"),
    "inactive": ("is not mounted or is disabled: the next run will fail", "danger"),
    "unsized": ("has no image size yet to judge the next run against", "unknown"),
    "missing": ("no longer lists the image its last run wrote", "danger"),
    "never": ("has no backup task on record", "warning"),
    "not_configured": ("is not configured, so nothing watches it", "unknown"),
    "pool_unhealthy": ("is not ONLINE: a suspended pool stops every write", "danger"),
    "pool_will_pause": ("is near ZFS's reserve: every VM on it pauses there", "danger"),
    "pool_degrading": ("is past the fill where allocation slows", "warning"),
    "pool_filling": ("is filling: an LVM-thin pool that fills stops its VMs' writes", "danger"),
}


def _job_action(job: dict) -> dict:
    """The ONE action for a job-health row, where the source records one."""
    from modules import job_health as J

    # The row's OWN action first (C164): the builder that wrote the remedy
    # into the detail is the one place that knows it, and names it as a field.
    if isinstance(job.get("action"), dict) and job["action"].get("label"):
        return dict(job["action"])
    systemd_units = {j["unit"] for j in J.JOBS}
    unit, state = job.get("unit", ""), job.get("state", "")
    if unit in systemd_units:
        if state == "not_installed":
            return {"label": "Install and enable the unit on the host",
                    "reference": "docs/DEPLOY_LINUX.md"}
        return {"label": "Read the job's own output on the host",
                "command": f"journalctl -u {unit}.service -n 50 --no-pager"}
    # A row with no remedy of its own: the action its STATE implies, never
    # "nothing is known" (the operator, 2026-10-02: every row has an action).
    return dict(_STATE_ACTIONS.get(state, _STATE_ACTIONS["*"]), known=False)


#: The action a job-health row's state implies when its check names none.
_STATE_ACTIONS = {
    "unknown": {"label": "Find why the check could not ask: its detail above names what it "
                         "read, and it asks again on its next run"},
    "stale": {"label": "Find why the check has not run: run it by hand on the host, or read "
                       "its timer's own row"},
    "unset_guard": {"label": "Set it in Settings, or declare it not applicable on the host "
                             "(settings_not_applicable) with a reason"},
    "contradiction": {"label": "Clear the setting, or withdraw its not-applicable declaration: "
                               "only one can be true"},
    "*": {"label": "Fix what its detail above names: the file, setting or service the "
                   "check read"},
}


def finding_event(job: dict) -> str:
    """What a job found, as the event its acknowledgement names (C1791): each finding's words
    before its colon ("INSEPARABLE edge1"), in order. The figures after it move at every run
    and are left out; another device, or another verdict, is another event."""
    said = job.get("findings") or [job.get("detail") or job.get("headline") or "found"]
    return "; ".join(sorted({" ".join(str(f).split(":", 1)[0].split()) for f in said}))


#: How many findings a job's row names before it counts the rest: every one is in its detail.
FINDINGS_NAMED = 3


def finding_words(job: dict) -> str:
    """The row's own words for what a job found (C1684): the verdict and the device, the first
    few, the rest counted."""
    said = finding_event(job).split("; ")
    more = len(said) - FINDINGS_NAMED
    return (f"{job.get('unit', '?')} ran and found: {', '.join(said[:FINDINGS_NAMED])}"
            + (f" and {more} more" if more > 0 else ""))


JOB_HEALTH_READER = "job-health"
#: Job-health states that are expected and need nothing yet: the startup check
#: missing a device for one run (it is booting, or slow; a warning once it
#: persists, as `unread_persisting`). Said in the source's finding, not a row.
#: A pending onboarding's staged bootstrap credential (C1159) likewise: Verify or
#: Abandon clears it, and the pending device's own page names both.
EXPECTED_JOB_STATES = ("unread", "shared", "onboarding_staged")
#: Job-health states drawn as a line of their own under What was checked, marked as not ok
#: and never a row (C2568): a reader inside its dependency's start grace; and (C2241) a reader
#: of an optional outside service, GitHub, that could not ask it (`Reader.optional_outside`).
WAITING_JOB_STATES = ("waiting", "not_asked")


def _install_rows_asked_again(jobs: list) -> list:
    """*jobs* with every stored row about a root-installed file that reads not-ok replaced by
    its check asked now (C439, the operator, 2026-10-04: minutes after a correct install of
    the Oxidized helper, the stored reading still said it differed, while the host-step check
    of the same file, asked live, said done). Only a not-ok row is asked again: the Oxidized
    helper's check runs `sudo -n -l`, so asking an ok one on every page view would be a sudo
    query per view, and the rotation's preflight asks the helper itself, live, so a stale ok
    never lets a wrong install through. A check that raises keeps the stored row."""
    from modules import host_helpers
    from modules import job_health as J

    again = {j.get("unit") for j in jobs
             if j.get("unit") in host_helpers.INSTALL_UNITS and j.get("state") not in J.OK_STATES}
    if not again:
        return jobs
    out = [j for j in jobs if j.get("unit") not in again]
    for unit in sorted(again):
        try:
            fresh = host_helpers.ask_now(unit)
        except Exception as exc:                            # noqa: BLE001
            log.warning("attention: %s could not be asked again: %s", unit, exc)
            fresh = [j for j in jobs if j.get("unit") == unit]
        else:
            at = time.time()
            fresh = [dict(j, _read_at=at) for j in fresh]
        out += fresh
    return out


def job_health_source(health=None, now=None, cached=None, readers_now=None) -> dict:
    """Every job-health row that is not ok, as a Needs attention row.

    By default from the job-health READER's stored value, never from systemd
    (rule 1 of modules/reader_job.py): read live, it was 9.8 s of a 10 s
    page (measured on the host, 2026-09-28). *health* is a live read for a
    caller that has one (the tests; `nmas-jobs` stays live by design).

    The readers' OWN liveness is judged now, from their stores (*readers_now*,
    a file read each), never taken from the cached value: a stopped
    job-health reader would otherwise report itself ok for ever."""
    from modules import job_health as J
    from modules import reader_job

    started = time.time()
    value_at = None
    if health is not None:
        try:
            h = health()
            jobs = list(h["jobs"])
        except Exception as exc:                   # noqa: BLE001
            log.error("attention: job health could not be read: %s", exc)
            return source_result("job_health", "Job health", read_at=started,
                                 took_ms=int((time.time() - started) * 1000),
                                 error=f"it raised {type(exc).__name__}: {exc}")
        where, promise = "read now", None
    else:
        got = reader_job.read_cached(JOB_HEALTH_READER) if cached is None else cached
        doc = got.get("doc") or {}
        good = doc.get("last_good") or {}
        took = int((time.time() - started) * 1000)
        if got["state"] != "ok" or not good:
            # Never a "nothing needs attention": no value is not an empty value.
            why = (got.get("why") if got["state"] != "ok" else
                   "the job-health reader has never stored a value; its last attempt: "
                   + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
            return source_result("job_health", "Job health", read_at=started, took_ms=took,
                                 reader=JOB_HEALTH_READER,
                                 error=f"not read yet: {why} (it runs in the app, every "
                                       f"{doc.get('interval_seconds') or 'few'} s)")
        try:
            jobs = [j for j in good["value"]["health"]["jobs"]
                    if not str(j.get("unit", "")).startswith(reader_job.LIVE_UNIT_PREFIXES)]
        except (KeyError, TypeError) as exc:
            return source_result("job_health", "Job health", read_at=started, took_ms=took,
                                 error=f"the stored value has no job rows ({type(exc).__name__})")
        value_at = reader_job._parse_iso(good.get("value_at"))
        jobs = _install_rows_asked_again(jobs)
        promise = doc.get("stale_after_seconds")
        where = f"stored by the reader, read in {good.get('took_ms', '?')} ms"
        try:
            live = (reader_job.health_rows() if readers_now is None else list(readers_now))
        except Exception as exc:                   # noqa: BLE001
            live = [{"unit": "reader:*", "what": "the reader jobs' liveness", "state": "unknown",
                     "detail": f"the readers could not be judged: {type(exc).__name__}: {exc}"}]
        jobs += live
    from modules import installation_kind as K

    took = int((time.time() - started) * 1000)
    rows, expected, marked, waits = [], [], [], []
    kit = K.is_laptop_kit()
    for job in jobs:
        state = job.get("state", "")
        if state in J.OK_STATES:
            continue
        why = K.job(job, kit)
        if why:
            # A check of the server's own install, on a laptop kit (C2521): one line of its own
            # under What was checked, with its reason, never a row.
            words = _JOB_STATES.get(state, (f"reads {state}",))[0]
            marked.append({"check": f"{job.get('unit', '?')} {words}", "why": why})
            continue
        if state in WAITING_JOB_STATES:
            # C2568: a reader inside its dependency's start grace, its own line, never a row.
            waits.append({"check": job.get("unit", "?"),
                          "why": (reader_job.waiting_words(job["waiting"])
                                  if isinstance(job.get("waiting"), dict) else
                                  job.get("headline") or f"{job.get('unit', '?')}: {state}")})
            continue
        if state in EXPECTED_JOB_STATES:
            # Expected and nothing to do yet (the operator, 2026-10-02): said in
            # this source's finding, never as a row.
            expected.append(job.get("headline") or f"{job.get('unit', '?')}: {state}")
            continue
        # An unmapped state is drawn LOUD with its own name: a state added
        # to job_health later must not arrive here as something quieter.
        words, level = _JOB_STATES.get(state, (f"reads {state}", "danger"))
        device = job.get("device") or job.get("address")
        ops = {"job": job.get("what", ""), "state": state}
        # The network a job's row is about, where its check says (C493), and what a
        # not-monitored device lacks (C488's one cause, folded by `_fold_known_unmonitored`).
        if job.get("list"):
            ops["list"] = job["list"]
        if job.get("missing"):
            ops["missing"] = list(job["missing"])
        if state == "unscanned":
            # C4309: a span detection skipped is about the span, not the job: no later run of
            # the job scans it, so it is its own kind, cleared by time (its *until*) or by a
            # person's acknowledgement of this span (its bounds, `event`).
            rows.append(row(
                source="job_health", kind="unscanned", key=job.get("unit", "?"),
                what=job.get("headline") or f"{job.get('unit', '?')} {words}",
                devices=list(job.get("devices") or []), since=job.get("since"),
                cause=job.get("detail") or f"state {state}, with no detail recorded",
                operands=ops, action=_job_action(job), level=level,
                event=str(job.get("event") or job.get("headline") or job.get("since")),
                clears_at=job.get("until"),
                read_at=job.get("_read_at") or value_at or started))
            continue
        if state == "found":
            # C1791: what a job that ran well found is its own kind, never the job failing:
            # acknowledged with a reason for a week, by what it names.
            rows.append(row(
                source="job_health", kind="finding", key=job.get("unit", "?"),
                what=job.get("headline") or finding_words(job),
                devices=list(job.get("devices") or ([device] if device else [])),
                since=job.get("since"), event=finding_event(job),
                cause=job.get("detail") or f"state {state}, with no detail recorded",
                operands=ops, action=_job_action(job), level=level,
                read_at=job.get("_read_at") or value_at or started))
            rows[-1]["ack_placeholder"] = "Why this can wait a week (recorded with your name)"
            continue
        rows.append(row(
            source="job_health", kind="job", key=job.get("unit", "?"),
            # A row may name its own headline, in the reader's words ("edge1 is not
            # monitored by SNMP"); otherwise the unit and its state's words.
            what=job.get("headline") or f"{job.get('unit', '?')} {words}",
            devices=list(job.get("devices") or ([device] if device else [])),
            since=job.get("since"),
            cause=job.get("detail") or f"state {state}, with no detail recorded",
            operands=ops,
            action=_job_action(job), level=level,
            read_at=job.get("_read_at") or value_at or started))
    n_ok = len(jobs) - len(rows) - len(expected) - len(marked) - len(waits)
    return source_result("job_health", "Job health", read_at=started, took_ms=took,
                         rows=rows, value_at=value_at, stale_after_seconds=promise,
                         reader=JOB_HEALTH_READER if promise else None, detail=where,
                         not_applicable=marked, waiting=waits,
                         checked=f"{W.counted(len(jobs), 'job-health row')}, {n_ok} ok"
                                 + (f", {len(marked)} {K.MARK} (each on its own line)"
                                    if marked else "")
                                 + (f", {len(waits)} waiting for a dependency to answer (each "
                                    "on its own line)" if waits else "")
                                 + (f"; expected, nothing to do yet: {'; '.join(expected)}"
                                    if expected else ""))


# ---------------------------------------------------------------------------
# Source: drift, with coverage (C96: the checker ran, found drift, and the
# panel drew none of it)
# ---------------------------------------------------------------------------

#: A stored run older than this many intervals is itself a row: the value on
#: the page is from a run that should have been superseded.
DRIFT_STALE_INTERVALS = 2

#: A drifted device's action when nothing is queued for it: both remedies
#: are on its Device page (7.1 steps 4 and 5). A queued drift item, when
#: there is one, attaches and its action replaces this.
_DRIFT_ACTION = {"label": "Save the device's running config as its saved config, or deploy its intent "
                          "back to it"}

#: The actions a queued drift item never replaces when it attaches (`_attach`): C2824's two,
#: offered when a change from outside Mercury broke something, whose item says Capture.
_ACTIONS_KEPT = ("drift_back",)


def drift_case(host: str, lst: str, cases: dict) -> dict:
    """C2824 (the operator, 2026-11-09: "When drift came from outside Mercury and something broke
    at the same time, the card never offers Capture. Its two actions are 'Put it back to
    intent' and 'Keep it: add it to intent'. Capture stays available elsewhere for a change
    that broke nothing."): *host*'s case from self-healing's incidents (*cases*,
    `incidents.drift_cases`), its words and whether Capture is offered. ``{"case", "words",
    "capture"}``, *case* one of:
    - ``broke``: changed from outside Mercury, and a symptom at the same time: Capture would
      record the fault as the approved state, which self-healing would later put back;
    - ``unread``: the incidents cannot be read, so whether something broke is not known; Capture
      is not offered until it is (a guard that cannot be read fails closed);
    - ``quiet``: changed from outside Mercury, and nothing broke that self-healing saw;
    - ``unknown``: self-healing holds no incident for the change (it is off on the network, or
      saw no change): who made it and whether anything broke are not known here.
    The two last offer Capture, as before."""
    from modules.heal import incidents as INC

    if cases.get("state") == "unreadable":
        return {"case": "unread", "capture": False,
                "words": (f"whether anything broke with {host}'s change cannot be read "
                          f"({cases.get('error') or 'no reason given'}), so Save running config is not "
                          "offered until it can: put it back to intent, or keep it by adding it "
                          "to intent")}
    got = (cases.get("devices") or {}).get(host)
    if not got:
        return {"case": "unknown", "capture": True,
                "words": (f"self-healing holds no incident for {host}'s change, so who made it "
                          "and whether anything broke with it are not known here")}
    if got["case"] == "broke":
        return {"case": "broke", "capture": False,
                "words": (f"{host} was {got['who']}, and at the same time something broke ("
                          f"{INC.symptoms_words(got['symptoms'])}). Capturing it would record "
                          f"the fault as {host}'s approved state, which self-healing would then "
                          "put back, so Save running config is not offered: put it back to intent, or keep "
                          "it by adding it to intent")}
    return {"case": "quiet", "capture": True,
            "words": (f"{host} was {got['who']}, and nothing broke with it that self-healing "
                      "saw: if the change is wanted, capture it; if not, put intent back")}


def _drift_cases(lst: str) -> dict:
    """`incidents.drift_cases` for *lst*, a read that raised said as unreadable."""
    from modules.heal import incidents as INC

    try:
        return INC.drift_cases(lst)
    except Exception as exc:                       # noqa: BLE001 - said on the row
        log.error("attention: %s's heal incidents could not be read: %s", lst, exc)
        return {"state": "unreadable", "devices": {},
                "error": f"{lst}'s heal incidents raised {type(exc).__name__}"}


def _drift_back_action(host: str, lst: str) -> dict:
    """C2824's two actions, each opening its card on the device's page: Put it back to intent
    (its Restore intent, C2848: planned from its own read of the device now, never from the
    golden the device has left, so it completes on a drifted device without a Capture) and
    Keep it: add it to intent (its Keep device, which takes the lines from its saved config
    and asks for that to be saved first while the device has changed since it; C2871)."""
    return {"label": (f"Put it back to intent, or keep it: add it to intent (Keep device, then "
                      f"commit). Put it back is Restore intent: it reads {host} now and makes "
                      f"it exactly its intent, removing the lines only {host} holds; nothing "
                      "changes until you confirm its preview"),
            "open": "drift_back", "device": host, "list": lst}

#: Where a drift check is run and the schedule switched: Settings › Installation ›
#: Diagnostics, its Drift checks card (board F4). Today's Drift tab, which these rows named
#: until it left at 7.8 (2026-10-15), had no address.
_DRIFT_HOME = "/v2/settings/installation?tab=diagnostics"
_CHECK_NOW = "Run a drift check with Check now in Settings › Installation › Diagnostics"


#: How many devices a group of the drift check's "not in config drift" line names before it
#: counts the rest (built for large fleets: a line, never a list of nine hundred hosts).
OUTSIDE_NAMED = 5


def _outside_drift_words(excluded: list) -> str:
    """The drift run's devices that are outside config drift's population
    (`drift_check.not_in_config_drift`), as its finding under What was checked: how many are
    never checked, then each reason once with the devices it covers. "" when there is none.
    A fact nobody acts on (a host has no golden; Mercury keeps none for an Arista switch's
    platform) is the source's finding, never a row (the operator, 2026-11-10, on the Lab 9
    kit's "was not checked for drift" rows)."""
    groups = {}
    for e in excluded or []:
        if isinstance(e, dict) and e.get("hostname"):
            groups.setdefault(e.get("reason") or "no reason recorded", []).append(e["hostname"])
    if not groups:
        return ""
    parts = []
    for why, names in sorted(groups.items(), key=lambda g: (-len(g[1]), g[0])):
        names = sorted(names)
        more = len(names) - OUTSIDE_NAMED
        parts.append(", ".join(names[:OUTSIDE_NAMED])
                     + (f" and {more} more" if more > 0 else "") + f" ({why})")
    n = sum(len(v) for v in groups.values())
    return (f"{n} device{'' if n == 1 else 's'} not in config drift, never checked: "
            + "; ".join(parts))


def drift_source(status=None, now=None, presence=None) -> dict:
    """The LAST drift run for the list on screen, from its stored record
    (section 0a: nothing re-checks a device to draw this page). Every device
    the run did not clear is a row, and so is the checker's own state: off,
    never run, a failed run, or a stored run too old to describe the network
    now.

    A network with no devices is one line, "no devices yet" (`_no_devices_source`), when the
    source reads the network's own record; a *status* given by a caller is that caller's
    network, read as given."""
    from modules import drift_check as D

    started = time.time()
    now = now or started
    if status is None:
        marked = _no_devices_source("drift", "Drift", _page_network(),
                                    "there is nothing to compare with a saved config", presence)
        if marked:
            return marked
    try:
        st = status() if status else D.get_checker().status(_page_network())
        interval = float(st.get("interval_s") or D._get_interval())   # the network's (C1809)
    except Exception as exc:                       # noqa: BLE001
        log.error("attention: drift status could not be read: %s", exc)
        return source_result("drift", "Drift", read_at=started,
                             took_ms=int((time.time() - started) * 1000),
                             error=f"it raised {type(exc).__name__}: {exc}")
    took = int((time.time() - started) * 1000)
    lst = st.get("list") or "?"
    last, last_ts = st.get("last_run"), st.get("last_ts") or None
    rows = []

    def add(key, what, cause, action, level, devices=(), since=None, operands=None):
        rows.append(row(source="drift", kind=key.split(":", 1)[0], key=f"{lst}:{key}",
                        what=what, cause=cause,
                        action=action, level=level, devices=devices, since=since,
                        operands={"list": lst, **(operands or {})}))

    if st.get("disabled"):
        by = st.get("disabled_by") or "nobody recorded"
        add("disabled", f"Drift checking is switched off for {lst}",
            f"switched off by {by}; nothing compares the devices with their "
            "saved configs until it is switched back on",
            {"label": f"Turn {lst}'s drift checks on in Settings › Installation › Diagnostics",
             "href": _DRIFT_HOME},
            "warning", since=_ts(st.get("disabled_at")))
    if not last:
        add("never", f"No drift check has run yet for {lst}",
            "no drift run is recorded for this list, so whether any device has "
            "drifted is unknown",
            {"label": _CHECK_NOW, "href": _DRIFT_HOME}, "unknown")
        return source_result("drift", "Drift", read_at=started, took_ms=took, rows=rows,
                             checked=f"list {lst}: no drift run recorded")
    if last.get("ok") is False:
        add("failed", f"The last drift check for {lst} failed",
            last.get("summary") or last.get("error") or "no reason recorded",
            {"label": _CHECK_NOW + " and read its reason", "href": _DRIFT_HOME},
            "unknown", since=last_ts)
    elif last_ts and now - last_ts > DRIFT_STALE_INTERVALS * interval:
        add("stale", f"The last drift check for {lst} is old",
            f"it ran {int((now - last_ts) // 3600)} h ago, over "
            f"{DRIFT_STALE_INTERVALS} intervals of {int(interval // 60)} min: "
            "what it found describes the network as it was then",
            {"label": _CHECK_NOW, "href": _DRIFT_HOME}, "warning",
            since=last_ts + DRIFT_STALE_INTERVALS * interval)
    coverage = f"checked {last.get('checked', 0)} of {last.get('inventory', 0)}"
    outside = _outside_drift_words(last.get("excluded"))
    # C2824: what self-healing holds about each changed device, read once for the run's rows.
    cases = _drift_cases(lst) if last.get("drifted_devices") else {}
    cuts = {}
    for d in last.get("drifted_devices") or []:
        host = d["hostname"]
        # C1476: a device read at or before its name's cut (retired, an abandoned onboarding,
        # or before the current device's Create) was an earlier device: no row for it.
        from modules.nsot import retire
        if retire.of_an_earlier_device(host, d.get("read_at") or last_ts or "", lst, cuts):
            continue
        # C2319: the lines that differ and when THIS device was read, where the run recorded
        # them; a run from before says its diff's length and the run's time, as it did.
        n_lines = (f"{W.counted(d['changed_lines'], 'changed line')}" if "changed_lines" in d
                   else f"{W.counted(d.get('diff_lines', '?'), 'diff line')}")
        read = (f"read at {_iso(d['read_at'])}" if d.get("read_at")
                else f"seen by the drift check at {_iso(last_ts) or 'an unrecorded time'}")
        case = drift_case(host, lst, cases)
        add(f"drifted:{host}",
            (f"{host} was changed from outside Mercury, and something broke at the same time"
             if case["case"] == "broke" else f"{host} has drifted from its saved config"),
            f"{case['words']}. The running config differs from the committed saved config by "
            f"{n_lines}, {read}; it stands until the next drift check reads the device again "
            "(Check drift now, on its page's Actions and its drift card, reads it at once); "
            "since when it has differed is not recorded",
            # Both answers on the row, each opening its card on the device page (the operator's
            # overnight list, item 7: before the AI family and its approval queue go, a drift
            # is answered here): Capture accepts what the device holds, Deploy puts intent back.
            # C2824: never Capture when a change from outside Mercury broke something.
            (dict(_DRIFT_ACTION, open="drift", device=host, list=lst) if case["capture"]
             else _drift_back_action(host, lst)),
            "danger", devices=[host],
            # C2807: the lines that differ, as the row's words say, never the diff's length; a
            # run from before C2319 recorded only its diff's length, and says that.
            operands={**({"changed_lines": d["changed_lines"]} if "changed_lines" in d
                         else {"diff_lines": d.get("diff_lines")}), "coverage": coverage})
        # C2849: the case, for the page's pass that reads the other sources' rows about the
        # device (`_drift_broke_unseen`), which takes it off the row.
        rows[-1]["_drift_case"] = dict(case)
    for d in last.get("skipped") or []:
        # C3063: as a drifted device's (C1476), a device the stored run skipped and that left
        # the network since (retired, or an abandoned onboarding) is no row: the run is judged
        # again against the devices' cuts, never drawn as stored until the next run.
        from modules.nsot import retire
        if retire.of_an_earlier_device(d["hostname"], last_ts or "", lst, cuts):
            continue
        no_golden = d.get("reason") in ("no saved config yet", "no golden saved")
        add(f"skipped:{d['hostname']}", f"{d['hostname']} was not checked for drift",
            d.get("reason") or "no reason recorded",
            # An observe-only device's first golden is a capture and nothing else: Save…
            # also writes its startup configuration, which observe refuses.
            {"label": f"Save its running config from its device page (Save running config, beside its name): {d['hostname']} "
                      "is observe-only, so the capture records what it holds as its saved config "
                      "and changes nothing on it",
             "href": "/v2/devices?" + urlencode({"state": "no_golden", "list": lst})}
            if no_golden and d.get("observe") else
            # C1153: v2's way, never today's index's no-golden capture scope. Devices filtered
            # to the state "no golden" lists every device without one; ticked, Actions › Save
            # records each as golden (and saves it to startup).
            {"label": "Save its running config from its device page (Save running config, beside its name), or on Devices "
                      "choose the state \"no saved config\", tick the devices and choose Actions › "
                      "Save…",
             "href": "/v2/devices?" + urlencode({"state": "no_golden", "list": lst})}
            if no_golden else
            {"label": "Clear what the reason names, then " + _CHECK_NOW[0].lower()
                      + _CHECK_NOW[1:], "href": _DRIFT_HOME, "known": False},
            "warning", devices=[d["hostname"]], operands={"coverage": coverage})
    explained_drift, held_for = [], []
    for d in last.get("errors") or []:
        # The attribution rule (PHASE8_PLAN 20.2): a device a planned window explained when
        # it was read (restarting, or predicted unreachable) is that operation's effect; it is
        # read again once the window is over (`drift_check.read_again`, C2274), and only that
        # reading is raised. "When it was read" is its own later check's time, if it had one:
        # judged by the run's, a device still silent after the window stayed explained.
        from modules import restarts as _R
        from modules.drift_check import device_read_ts
        try:
            why_held = _R.explained_by(d["hostname"], lst,
                                       device_read_ts(last, d["hostname"], _ts(last_ts)) or now)
        except RuntimeError:
            why_held = None
        if why_held:
            explained_drift.append(f"{d['hostname']} ({why_held['words']})")
            held_for.append(_held("drift", why_held, [d["hostname"]],
                                  f"Drift: {d['hostname']} not read; read again once it is "
                                  "over"))
            continue
        # During a boot the reachability reader saw the device go silent: said
        # first, so a booting device does not read as a broken one.
        from modules.readers.reachability import outage_words
        booting = outage_words(d["hostname"], _ts(last_ts) or now)
        add(f"unreachable:{d['hostname']}", f"{d['hostname']} could not be checked for drift",
            (f"{booting[0].upper()}{booting[1:]}. The check said: " if booting else "")
            + (d.get("reason") or "no reason recorded"),
            {"label": "Check the device answers (its status on Devices), then "
                      + lower_start(_CHECK_NOW), "href": _DRIFT_HOME,
             "known": False},
            "unknown", devices=[d["hostname"]], operands={"coverage": coverage})
    return source_result("drift", "Drift", read_at=started, took_ms=took, rows=rows,
                         value_at=last_ts,
                         stale_after_seconds=int(DRIFT_STALE_INTERVALS * interval) or None,
                         held=held_for,
                         checked=f"list {lst}, the run of {_iso(last_ts) or 'an unrecorded time'}: "
                                 f"{coverage}, triggered by {last.get('triggered_by') or 'unrecorded'}"
                                 + (f"; {outside}" if outside else "")
                                 + (f"; not read during a planned operation, read again once "
                                    f"it is over: {'; '.join(explained_drift)}"
                                    if explained_drift else ""))


def _page_network() -> str:
    """The network the page is about, for the sources kept per network (drift, approvals,
    onboarding, rollbacks, deploys, baselines, authorisations): on a v2 request the network its
    address or its person names, as the page's header does (`listref.active_name`), else the
    installation's current list. C487: these read the installation's current list while the
    page named another, so one network's rows were drawn under another's name."""
    from modules.nsot import listref

    return listref.active_name()


def _ts(value):
    """An epoch from a stored time that may be epoch or ISO text; None if neither."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        import calendar
        return float(calendar.timegm(time.strptime(str(value)[:19], "%Y-%m-%dT%H:%M:%S")))
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Source: the approval queue
# ---------------------------------------------------------------------------

#: The action types drift queues, one item per drifted device. Each is ABOUT
#: that device's drift row and attaches to it.
_DRIFT_ITEM_TYPES = ("update_golden_config",)


def approvals_source(read=None) -> dict:
    """Every pending approval, through a read that writes nothing. A queued
    drift item attaches to its device's drift row (the page must not count
    one event twice); anything else is a row of its own."""
    from modules import approval_queue as Q

    started = time.time()
    try:
        lst = _page_network()
        pending, reason = (read or (lambda: Q.read_pending(lst)))()
    except Exception as exc:                       # noqa: BLE001
        pending, reason = None, f"it raised {type(exc).__name__}: {exc}"
    took = int((time.time() - started) * 1000)
    if reason:
        return source_result("approvals", "Approvals", read_at=started, took_ms=took,
                             error=reason)
    rows = []
    for e in pending:
        host = e.get("device_hostname") or e.get("device_ip") or ""
        drift_item = e.get("action_type") in _DRIFT_ITEM_TYPES and host
        rows.append(row(
            source="approvals", kind="pending", key=e.get("id") or "?",
            what=f"An approval is waiting: {e.get('description') or e.get('action_type')}",
            cause=(e.get("context") or "queued with no context recorded")
                  + "; nothing is done until a person approves it",
            # Today's Approvals tab left with the AI family (D15): a capture closes the item,
            # from the device's History tab; one naming no device can only expire.
            action=({"label": f"Save {host}'s running config as its saved config from its History tab, which closes "
                              "this; or let it expire",
                     "href": f"/v2/device/{host}?tab=history"} if host else
                    {"label": "Let it expire: it names no device to capture"}),
            level="warning", devices=[host] if host else [], since=e.get("created_ts"),
            clears_at=((e.get("created_ts") or 0) + Q.EXPIRY_HOURS * 3600
                       if e.get("created_ts") else None),
            operands={"kind": e.get("action_type", ""), "list": lst},
            attach_to=f"drift:{lst}:drifted:{host}" if drift_item else None))
    return source_result("approvals", "Approvals", read_at=started, took_ms=took,
                         rows=rows, checked=f"list {lst}: {W.counted(len(rows), 'pending approval')}")


# ---------------------------------------------------------------------------
# Source: pending onboardings
# ---------------------------------------------------------------------------

def pending_onboarding_source(pending=None, now=None) -> dict:
    """Devices onboarded and never reached. `in_flight` (under a day) is the
    normal state of an onboarding and is counted, not listed; overdue, stale
    and a staged credential nothing can find are rows. ZTP progress is not
    asked here: it asks Kea per device (section 0a); the pending device's
    page carries it, and each row opens that page (Verify…, Abandon…; today's
    pending banner, which the rows named with no link, left at 7.8)."""
    import os
    from urllib.parse import quote

    from modules.config import get_list_data_dir
    from modules.nsot.manifest import pending_devices

    started = time.time()
    try:
        lst = _page_network()
        devices = (pending or (lambda: pending_devices(
            os.path.join(get_list_data_dir(lst), "config_repo"))))()
    except Exception as exc:                       # noqa: BLE001
        return source_result("onboarding", "Pending onboardings", read_at=started,
                             took_ms=int((time.time() - started) * 1000),
                             error=f"it raised {type(exc).__name__}: {exc}")
    took = int((time.time() - started) * 1000)
    rows = []
    for d in devices:
        name, state = d.get("name") or d.get("identity") or "?", d.get("state")
        since = _ts(d.get("onboarded_at"))
        page = f"/v2/device/{quote(name, safe='')}?list={quote(lst, safe='')}"
        if d.get("credential_findable") is False:
            rows.append(row(
                source="onboarding", kind="credential", key=f"{lst}:{name}:credential", level="danger",
                what=f"{name} cannot be verified: its staged credential is missing",
                cause=("the credential staged for it is not where verification looks, so "
                       "Verify would try a profile the device refuses; nothing has reached "
                       "the device, so there is nothing to undo"),
                action={"label": "Abandon it and onboard it again, from its page",
                        "href": page},
                devices=[name], since=since, operands={"list": lst, "state": state}))
        elif state in ("overdue", "stale"):
            hours = int((d.get("age_seconds") or 0) // 3600)
            rows.append(row(
                source="onboarding", kind="overdue", key=f"{lst}:{name}", level="warning",
                what=f"{name} was onboarded {hours} h ago and has never been reached",
                cause=("it is in the manifest and git and not in the inventory: nothing "
                       "polls, backs up or drift-checks it until Verify reaches it"),
                action={"label": "Verify it, or Abandon it, from its page", "href": page},
                devices=[name], since=since, operands={"list": lst, "state": state,
                                                       "address_source": d.get("address_source")}))
    quiet = sum(1 for d in devices if d.get("state") == "in_flight"
                and d.get("credential_findable") is not False)
    return source_result("onboarding", "Pending onboardings", read_at=started, took_ms=took,
                         rows=rows,
                         checked=f"list {lst}: {len(devices)} pending, {quiet} within their "
                                 "first day")


# ---------------------------------------------------------------------------
# Source: rollback blocks
# ---------------------------------------------------------------------------

def _rollback_action(lst: str, host: str) -> dict:
    """Revert intent and Retry are the remedies, each a card on the device's page since 7.3
    (C544): the row offers both, as the deploy's result card does (`open`, drawn as the two
    buttons of `v2/_attention.html`)."""
    return {"label": "Revert intent… if the change was wrong, or Retry with a reason… if it "
                     "was right and the failure was elsewhere: each opens its card on the "
                     "device's page",
            "open": "revert_retry", "device": host, "list": lst}


def rollback_source(notes=None) -> dict:
    """Devices whose rolled-back change still blocks their next plan. Uses
    the ONE classifier the listing uses (`rolled_back_notes`): a note blocks
    only while the program a fresh plan would send still contains what failed,
    so a stale note is counted, never listed as needing attention. Its work
    is per NOTED device, bounded by the rollbacks on record."""

    started = time.time()
    try:
        lst = _page_network()
        if notes is None:
            from routes.templatize import rolled_back_notes
            got = rolled_back_notes(lst)
        else:
            got = notes()
    except Exception as exc:                       # noqa: BLE001
        return source_result("rollback", "Rollback blocks", read_at=started,
                             took_ms=int((time.time() - started) * 1000),
                             error=f"it raised {type(exc).__name__}: {exc}")
    took = int((time.time() - started) * 1000)
    rows = []
    if got.get("unreadable"):
        # One row for the list: the record blocks EVERY plan, and a row per
        # device would be one event counted N times.
        rows.append(row(source="rollback", kind="record", key=f"{lst}:record", level="danger",
                        what=f"Every plan on {lst} is blocked: the rolled-back record "
                             "cannot be read",
                        cause=got["unreadable"],
                        action={"label": "Repair the record from its preserved copy; "
                                         "nothing here can rewrite it", "known": False},
                        operands={"list": lst}))
    for host, note in sorted((got.get("applies") or {}).items()):
        unknown = note.get("applicability") == "unknown"
        rows.append(row(
            source="rollback", kind="blocked", key=f"{lst}:{host}", level="unknown" if unknown else "warning",
            what=(f"{host}'s rolled-back change may still block its next plan" if unknown
                  else f"{host}'s next plan is blocked: its intent still sends what was "
                       "rolled back"),
            cause=(f"rolled back at {note.get('at') or 'an unrecorded time'}"
                   + (f" ({note['reason']})" if note.get("reason") else "")
                   + ("; whether the note still applies could not be computed"
                      if unknown else "")),
            action=_rollback_action(lst, host), devices=[host], since=_ts(note.get("at")),
            # C909: the block is ABOUT the rolled-back deploy, so it folds into that deploy's
            # row (`deploys_source`'s `failed`, keyed alike) and gives it its way out, Revert
            # or Retry; it stands alone when no such row is drawn.
            attach_to=f"deploys:{lst}:{host}",
            operands={"list": lst, "failed_lines": len(note.get("commands") or []),
                      "intent_commit": (note.get("intent_commit") or "")[:10]}))
    n_stale = len(got.get("stale") or {})
    return source_result("rollback", "Rollback blocks", read_at=started, took_ms=took,
                         rows=rows,
                         checked=(f"list {lst}: the rolled-back record could not be read"
                                  if got.get("unreadable") else
                                  f"list {lst}: {len(got.get('applies') or {})} standing, "
                                  f"{n_stale} no longer blocking"))


# ---------------------------------------------------------------------------
# Source: a deploy or restore that did not finish clean
# ---------------------------------------------------------------------------

def _saved_since(saves=None) -> tuple:
    """``({device: epoch}, why_not)``: when each device's latest save was read back SAFE
    (its startup config carrying what it runs), from the save record its page's Persist, Save,
    adopt and a rotation's persistence write (`onboard._record_native_persist`,
    `credential_rotation.record_outcome`). A record that cannot be read is *why_not*, and
    counts no save (C543: the unsaved row stays rather than clear on a save nobody can see)."""
    from modules.nsot import credential_rotation as cr

    try:
        records = cr.rotation_records_as_known() if saves is None else saves()
    except Exception as exc:                       # noqa: BLE001
        return {}, f"the save record could not be read ({type(exc).__name__}: {exc})"
    out = {}
    for rec in records:
        at = _ts(rec.get("at"))
        if rec.get("device") and at and rec.get("state") in (cr.SAVE_PERSISTED,
                                                              cr.ROTATED_PERSISTED):
            out[rec["device"]] = max(at, out.get(rec["device"], 0))
    return out, ""


def _only_unsaved(r: dict) -> bool:
    """A receipt row whose ONE fault is the save to startup (C511, C543): deployed, verified,
    the program it confirmed, and not saved. Judged by the result's own decision with the
    save taken as done, so the two cannot disagree about what else would make it not clean."""
    from modules.nsot import receipts
    from modules.preview_confirm import result_level

    return (r.get("outcome") == "deployed" and not receipts.is_pending(r)
            and (r.get("saved_startup") or {}).get("state") == "not_saved"
            and result_level([dict(r, saved_startup={"state": "saved"})],
                             receipt_ok=True) == "success")


def _only_held(r: dict) -> bool:
    """A receipt row whose save to startup is HELD because verify did not pass (C2701): it
    landed (deployed, nothing rolled back, stopped at no stage, the program sent the one
    confirmed, its commit recorded), and what it runs waits on a person's decision. Anything
    worse about it is the `failed` row's, which says the hold too."""
    from modules.nsot import receipts

    return (r.get("outcome") == "deployed" and not receipts.is_pending(r)
            and (r.get("saved_startup") or {}).get("state") == "held"
            and not (r.get("rollback") or {}).get("performed") and not r.get("stage")
            and r.get("matches_confirmed") is not False)


def _persist_action(lst: str, host: str, label: str) -> dict:
    """Persist on the device's page (`open`, drawn as its button in `v2/_attention.html`)."""
    return {"label": label, "open": "persist", "device": host, "list": lst}


#: Verify's protocol keys (`pipeline`'s intent-declared protocols) as a person reads them.
_PROTO_WORDS = {"ospf": "OSPF", "ospfv3": "OSPFv3", "bgp": "BGP", "rip": "RIP",
                "ripng": "RIPng", "eigrp": "EIGRP", "isis": "IS-IS"}


def _unmet_protocols(unmet: list) -> list:
    """The protocol keys Verify names in its "declared by intent and is not up" lines, each
    line's first word (`pipeline`'s wording); a line of another shape names none."""
    out = []
    for line in unmet:
        m = re.match(r"^(\w+) is declared by intent and is not up after the change", line)
        if m and m.group(1).lower() in _PROTO_WORDS:
            out.append(m.group(1).lower())
    return out


def _adjacency_states(cached=None) -> dict:
    """``{"states", "at", "why"}``: the adjacency reader's stored per-device protocol states
    (C1450), when they were read, and why there are none (a read that failed is never "up")."""
    from modules import reader_job

    got = reader_job.read_cached("adjacencies") if cached is None else cached
    good = (got.get("doc") or {}).get("last_good") or {}
    if got.get("state") != "ok" or not good:
        return {"states": {}, "at": 0.0,
                "why": "the adjacency reader has no stored value: " + str(got.get("why") or "")}
    return {"states": (good.get("value") or {}).get("states") or {},
            "at": _ts(good.get("value_at")) or 0.0, "why": ""}


def _newest_baseline(lst: str) -> dict:
    """The network's newest earned baseline not withdrawn, ``{"tag", "at"}`` (*at* its tag's
    time, epoch seconds), or ``{}`` when there is none or the tags cannot be read. An earned
    baseline is a measurement that every device was at its committed intent then (the save
    earns one only so), so a run that failed before it has been superseded by what was
    measured after it (C4322). One `git for-each-ref` and one `rev-parse` per tag read until
    the first not withdrawn: never a read per device."""
    import os

    from modules.config import get_list_data_dir
    from modules.nsot.record_exceptions import withdrawn_baseline
    from modules.nsot.repo import git

    repo = os.path.join(get_list_data_dir(lst), "config_repo")
    try:
        rc, out, _ = git(repo, "for-each-ref", "--sort=-creatordate",
                         "--format=%(refname:short) %(creatordate:unix)", "refs/tags/baseline/")
        if rc != 0:
            return {}
        for line in (out or "").splitlines():
            tag, _, at = line.strip().rpartition(" ")
            commit = git(repo, "rev-parse", f"{tag}^{{commit}}")[1].strip()
            if tag and at.isdigit() and not withdrawn_baseline(commit):
                return {"tag": tag, "at": float(at)}
    except (OSError, RuntimeError) as exc:
        log.info("attention: the fleet snapshots of %s could not be read: %s", lst, exc)
    return {}


def _since_baseline(lst: str, tag: str) -> dict:
    """Each device's saved config now against fleet snapshot *tag* (C924, the operator's design
    of 2026-10-26: baseline status by STATE, not by commit lineage): ``{"differs": {device:
    lines added and removed}, "commits": N}``, or ``{}`` when either read fails. A device added
    since the snapshot differs (all its lines); one retired since differs too. Two git calls
    for the network, never a read per device."""
    import os

    from modules.config import get_list_data_dir
    from modules.nsot.repo import git

    repo = os.path.join(get_list_data_dir(lst), "config_repo")
    try:
        rc, out, _ = git(repo, "diff", "--numstat", tag, "HEAD", "--", "golden")
        rc_n, n, _ = git(repo, "rev-list", "--count", f"{tag}..HEAD")
    except (OSError, RuntimeError) as exc:
        log.info("attention: %s's configs against %s could not be read: %s", lst, tag, exc)
        return {}
    if rc != 0 or rc_n != 0 or not n.strip().isdigit():
        return {}
    differs = {}
    for line in (out or "").splitlines():
        added, removed, path = (line.split("\t", 2) + ["", ""])[:3]
        name, ext = os.path.splitext(os.path.basename(path))
        if ext == ".cfg":
            differs[name] = sum(int(x) for x in (added, removed) if x.isdigit())
    return {"differs": differs, "commits": int(n.strip())}


def _commits_words(n: int) -> str:
    return "1 commit" if n == 1 else f"{n} commits"


def deploy_source(read=None, saves=None, adjacency=None, baseline=None) -> dict:
    """Each device's LATEST deploy or restore receipt, judged by the ONE
    decision the result screen uses (`preview_confirm.result_level`): a row
    unless it finished clean. A later clean run supersedes an earlier
    failure, so a device leaves the page by being deployed, not by aging.
    Danger when a program was SENT (the device may be part-changed), warning
    when nothing was (a refusal changed nothing, and the change it was for
    still has not landed).

    The action follows the outcome (C543): a change verified and running and NOT saved to
    startup is its own kind, `unsaved`, a warning whose action is Persist on the device's
    page, and a save read back SAFE after the receipt clears it; any other fault reads its
    receipt and plans again, offering Persist too when the change is also unsaved. A change
    that landed and whose verify did not pass has its save HELD (C2701): its own kind, `held`,
    naming verify's words, whose action is the person's decision (Persist on the device's
    page) and which a save read back after the receipt clears, as `unsaved`'s does.

    A run that failed and left nothing unsaved or held is superseded by an earned baseline
    recorded after it (C4322: a router's failed command plan stood while the router was at
    intent in a later baseline): that baseline measured the device at its intent, so the row
    clears and What was checked names the baseline. *baseline* replaces the read of the newest
    one (`_newest_baseline`, tests), asked at most once and only when such a row would be
    drawn."""
    from modules.nsot import receipts
    from modules.preview_confirm import (OUTCOME_WORDS, SAVED_STARTUP_WORDS, read_back_missed,
                                         result_level)

    started = time.time()
    try:
        lst = _page_network()
        got = (read or (lambda: receipts.read(lst, limit=10 ** 6)))()
    except Exception as exc:                       # noqa: BLE001
        got = {"state": "unreadable", "error": f"it raised {type(exc).__name__}: {exc}"}
    took = int((time.time() - started) * 1000)
    if got.get("state") == "unreadable":
        return source_result("deploys", "Deploys and restores", read_at=started, took_ms=took,
                             error=f"the deploy receipts could not be read ({got.get('error')})")
    latest = {}
    # A retired device's receipts are not a new device's of the name (C1334): only receipts
    # after the name's newest retirement are the device's now (they stay on History).
    for r in receipts.current_rows(lst, got.get("rows") or []):       # newest first
        latest.setdefault(r.get("device") or "?", r)
    rows, pending_named, saved_later, met_later, adj = [], 0, 0, 0, None
    at_intent_later, base = 0, None
    # Read only when a device's one fault is the save: one read of one record, not per device.
    saved_at, saves_unread = ((_saved_since(saves)) if any(
        _only_unsaved(r) or _only_held(r) for r in latest.values()) else ({}, ""))
    interrupted = {}        # C989: the interrupted log, read once for every pending receipt
    for host, r in sorted(latest.items()):
        if receipts.is_pending(r) and _pending_is_named(lst, host, r, interrupted):
            # Written as the device finished, its batch's commit not recorded yet: its batch
            # is still running (the device is held), or its process ended and the
            # interrupted-operation row names it. Either way not clean, and not a second row.
            pending_named += 1
            continue
        if result_level([r], receipt_ok=True) == "success" or receipts.skipped(r):
            # A command plan its precondition refused, nothing sent: skipped, nothing to fix
            # (the operator, 2026-11-16), never a row.
            continue
        saved = r.get("saved_startup") or {}
        unsaved_words = (SAVED_STARTUP_WORDS["not_saved"] + ": "
                         + (saved.get("detail") or "no reason was recorded")
                         if saved.get("state") == "not_saved" else "")
        # C2701: verify did not pass, so the deploy held its save for a person.
        held_words = (f"{SAVED_STARTUP_WORDS['held']} "
                      f"({saved.get('detail') or 'verify recorded no cause'})"
                      if saved.get("state") == "held" else "")
        if _only_held(r):
            # Saved since (a Persist or a Save read back after the receipt): decided.
            if saved_at.get(host, 0) >= (_ts(r.get("completed_at") or r.get("at"))
                                         or float("inf")):
                saved_later += 1
                continue
            rows.append(row(
                source="deploys", kind="held", key=f"{lst}:{host}", level="warning",
                what=(f"The last {receipts.noun(r)} to {host} landed and its verify did not "
                      "pass: its save to startup is HELD, so what it runs is not in startup"),
                cause=(held_words + ". The push raised nothing and the program sent matches "
                       "the one confirmed; nothing rolled it back, since verify did not fail"
                       + (f"; {saves_unread}" if saves_unread else "")),
                action=_persist_action(lst, host, (
                    f"Decide for {host}: read the receipt on its History tab, then Persist… on "
                    "its device page saves what it runs to startup and reads it back. To roll "
                    "it back instead, Revert intent… there takes the change out of its intent, "
                    "then Restore intent… makes the device match. Until one is done, startup "
                    f"holds {host} as it was before the change, and a reload returns it there")),
                devices=[host], since=_ts(r.get("at")),
                operands={"list": lst, "action": r.get("action"),
                          "outcome": r.get("outcome", ""),
                          "sent_lines": r.get("program_lines") or 0, "by": r.get("actor")}))
            continue
        if _only_unsaved(r):
            # At or after the receipt's last line, to the second both are recorded in: the
            # deploy held the device until then, so a save of it in that second came after.
            if saved_at.get(host, 0) >= (_ts(r.get("completed_at") or r.get("at"))
                                         or float("inf")):
                saved_later += 1                   # saved since, by a Persist or a Save
                continue
            rows.append(row(
                source="deploys", kind="unsaved", key=f"{lst}:{host}", level="warning",
                what=(f"The last {receipts.noun(r)} to {host} is running and NOT "
                      "saved to startup: a reload loses it"),
                cause=unsaved_words + (f"; {saves_unread}" if saves_unread else ""),
                action=_persist_action(lst, host, (
                    f"Persist {host}: Persist… on its device page saves what it runs to "
                    "startup and reads it back")),
                devices=[host], since=_ts(r.get("at")),
                operands={"list": lst, "action": r.get("action"),
                          "outcome": r.get("outcome", ""),
                          "sent_lines": r.get("program_lines") or 0, "by": r.get("actor")}))
            continue
        outcome = r.get("outcome", "")
        rb = r.get("rollback") or {}
        checks = r.get("checks") or {}
        issues = [str(i) for i in checks.get("issues") or []]
        unmet = [str(p) for p in checks.get("intent_unmet") or []]
        unread = [str(p) for p in checks.get("unreadable") or []]
        protos = _unmet_protocols(unmet)
        # C1542: the read-back's misses, masked, unless an issue already says them (Coverage's
        # combined deploy puts them in its issues and rolls back over them).
        missed = ("" if any("did not read back" in i for i in issues)
                  else read_back_missed(checks))
        landed = (outcome == "deployed" and not issues and not unread
                  and not rb.get("performed") and not r.get("stage")
                  and r.get("matches_confirmed") is not False and not receipts.is_pending(r)
                  and not unsaved_words and not held_words)
        if landed and missed and not unmet:
            # C1542: sent whole (the push raised nothing and the program sent is the one
            # confirmed) and saved to startup, its golden then recorded from what the device
            # runs after it (`save_golden` runs when verify did not fail); its one fault is
            # lines verify could not find in the configuration it read back. A WARNING, not
            # danger: danger is for a device that may be part-changed in a way nothing
            # recorded (a push that stopped part-way, a rollback that did not restore). Here
            # every line was accepted, and the question left is only whether the device
            # prints those lines in another form (a router printing `line vty 0 4` as
            # `line vty 0`, `1`, `2 4`: C1541) or lacks them, which the person reads in the
            # golden. The result card draws the same deploy amber (`result_level`'s partial),
            # so the two screens agree.
            n = len(((checks.get("read_back") or {}).get("missing")) or [])
            rows.append(row(
                source="deploys", kind="read_back", key=f"{lst}:{host}", level="warning",
                what=(f"The last {receipts.noun(r)} to {host} landed; verify could not read "
                      f"back {W.counted(n, 'line')}"),
                cause=(missed + ". The push raised nothing, the program sent matches the one "
                       "confirmed, and it was saved to startup"),
                action={"label": (f"Read those lines in {host}'s saved config on its History tab: "
                                  "if the device prints them in another form, acknowledge "
                                  "this deploy with that reason; if they are absent, plan "
                                  "the deploy again"),
                        "href": f"/v2/device/{host}?tab=history"},
                devices=[host], since=_ts(r.get("at")),
                # This deploy, never a later one: a later deploy that misses again is a new
                # row to acknowledge (acknowledgements.py).
                event=str(r.get("completed_at") or r.get("at") or ""),
                operands={"list": lst, "action": r.get("action"), "outcome": outcome,
                          "sent_lines": r.get("program_lines") or 0,
                          "not_read_back": n, "by": r.get("actor")}))
            continue
        if (outcome == "deployed" and protos and len(protos) == len(unmet) and not issues
                and not missed
                and not unread and not rb.get("performed") and not r.get("stage")
                and r.get("matches_confirmed") is not False and not receipts.is_pending(r)
                and not unsaved_words and not held_words):
            # C1450: landed, read back and saved; only a protocol intent declares was not up
            # after it, often for want of a peer not built yet. It clears when the adjacency
            # reader, reading after the receipt, sees each up; until then it says what is unmet.
            if adj is None:
                adj = _adjacency_states(adjacency)
            states = adj["states"].get(f"{lst}:{host}") or {}
            if adj["at"] > (_ts(r.get("completed_at") or r.get("at")) or float("inf")) and \
                    all(states.get(p) == "up" for p in protos):
                met_later += 1
                continue
            named = ", ".join(_PROTO_WORDS.get(p, p) for p in protos)
            now_words = "; ".join(f"{_PROTO_WORDS.get(p, p)} {states.get(p, 'not read')}"
                                  for p in protos)
            rows.append(row(
                source="deploys", kind="unmet", key=f"{lst}:{host}", level="warning",
                what=(f"The last {receipts.noun(r)} to {host} landed, and {named} declared by "
                      "its intent was not up after it"),
                cause=("; ".join(unmet) + f". The adjacency reader now reads: {now_words}"
                       + (f" ({adj['why']})" if adj["why"] else "")),
                action={"label": (f"Build or check {host}'s {named} peer: this clears when the "
                                  "adjacency reader sees it up. If the peer exists, read the "
                                  "receipt on the device's History tab"),
                        "href": f"/v2/device/{host}?tab=history"},
                devices=[host], since=_ts(r.get("at")),
                operands={"list": lst, "action": r.get("action"), "outcome": outcome,
                          "unmet": protos, "by": r.get("actor")}))
            continue
        if not unsaved_words and not held_words and not receipts.is_pending(r):
            # C4322: an earned baseline after the run measured the device at its intent.
            if base is None:
                base = (baseline or _newest_baseline)(lst) or {}
            if base and base["at"] > (_ts(r.get("completed_at") or r.get("at"))
                                      or float("inf")):
                at_intent_later += 1
                continue
        # C4308: the reason a run records is often its verify's own words (a command plan's
        # is the checks it could not read, joined), so a finding the reason already says is
        # said once, by the reason, never again after it.
        said = str(r.get("reason") or "")
        issues = [i for i in issues if i not in said]
        unread = [i for i in unread if i not in said]
        cause = "; ".join(x for x in (
            r.get("reason"),
            f"stopped at {r['stage']}" if r.get("stage") else "",
            f"verify found: {'; '.join(issues)}" if issues else "",
            f"declared by intent and not up after: {', '.join(unmet)}" if unmet else "",
            f"could not be read reliably after the change: {'; '.join(unread)}"
            if unread else "",
            # C1542: a read-back miss is said, never dropped to "no reason".
            missed,
            f"rollback: {rb.get('state')}" if rb.get("performed") else "",
            "the program sent does NOT match the one confirmed"
            if r.get("matches_confirmed") is False else "",
            # Pending, held by nothing and named by no interrupted operation: the line that
            # completes it could not be written (its result said RECEIPT NOT WRITTEN).
            "its receipt was written as the device finished and never completed with its "
            "batch's commit" if receipts.is_pending(r) else "",
            # C543: said with whatever else is wrong, never dropped from the cause.
            unsaved_words,
            # C2701: a held save too.
            held_words) if x) or \
            f"its receipt records {outcome or 'no outcome'} with no reason"
        words = OUTCOME_WORDS.get(outcome, outcome.replace('_', ' ') or 'no outcome')
        if receipts.is_pending(r):
            words = ("sent" if outcome == "deployed" else words) + ", " + receipts.PENDING_WORDS
        elif outcome == "deployed" and checks.get("ran") and checks.get("ok") is not True:
            # The words follow what failed (C1542): it landed, and its verify did not pass.
            words += ", and its verify did not pass"
        # The receipt is read on the device page's History tab (v2 has no Changes tab).
        # C4308: it clears only by a later run, so the person who read the receipt and found
        # nothing more to do acknowledges THIS receipt with what they found (`event`).
        read_it = ("Read its receipt on the device's History tab, then plan again, or "
                   "acknowledge it with what you found")
        # C1203 (the operator, W4): a run whose rollback left the device as it was
        # (`receipts.ROLLED_BACK_CLEAN`), sending what was confirmed, is one Warning row: the
        # change did not take and nothing on the device is wrong now. A rollback that did not
        # restore it, or a program not the one confirmed, stays Critical.
        restored = (rb.get("performed") and rb.get("state") in receipts.ROLLED_BACK_CLEAN
                    and r.get("matches_confirmed") is not False)
        rows.append(row(
            source="deploys", kind="failed", key=f"{lst}:{host}",
            level="danger" if receipts.row_sent(r) and not restored else "warning",
            what=f"The last {receipts.noun(r)} to {host}: {words}",
            cause=cause,
            action=(_persist_action(lst, host, read_it + f"; what {host} runs now is not "
                                    "saved to startup, and Persist… on its device page saves "
                                    "it meanwhile") if unsaved_words or held_words else
                    {"label": read_it, "href": f"/v2/device/{host}?tab=history"}),
            event=str(r.get("id") or r.get("at") or f"{host}/{outcome}"),
            devices=[host], since=_ts(r.get("at")),
            operands={"list": lst, "action": r.get("action"), "outcome": outcome,
                      "sent_lines": r.get("program_lines") if receipts.row_sent(r) else 0,
                      "by": r.get("actor")}))
    return source_result("deploys", "Deploys and restores", read_at=started, took_ms=took,
                         rows=rows,
                         checked=(f"list {lst}: no deploy or restore recorded"
                                  if got.get("state") == "absent" else
                                  f"list {lst}: the latest receipt of {W.counted(len(latest), 'device')}, "
                                  f"{len(latest) - len(rows) - pending_named - saved_later - met_later - at_intent_later} "
                                  "clean"
                                  + (f", {at_intent_later} failed and at intent since, in "
                                     f"fleet snapshot {base['tag']}" if at_intent_later else "")
                                  + (f", {met_later} with a protocol unmet after the deploy and "
                                     "up since (the adjacency reader)" if met_later else "")
                                  + (f", {pending_named} commit PENDING (a batch still "
                                     "running, or an interrupted operation named under "
                                     "Operations that did not finish)" if pending_named
                                     else "")
                                  + (f", {saved_later} not saved to startup by the deploy "
                                     "and saved since (a save read it back)" if saved_later
                                     else "")))


def _pending_is_named(lst: str, host: str, r: dict, interrupted: dict = None) -> bool:
    """Whether a pending receipt is accounted for elsewhere: its device is held now (its
    batch is still running) or an interrupted operation on it started before the row.
    *interrupted* is the source read's own cache: the network's interrupted log is read once
    for every pending receipt of the read (C989), never once a receipt.

    Holds that cannot be read (C988) name nothing: the pending receipt is drawn as its own
    row, true either way, rather than hidden on a read that failed, and the interrupted
    operations' source says the holds could not be read."""
    from modules.nsot import device_ops

    cache = {} if interrupted is None else interrupted
    try:
        if device_ops.holder(lst, host):
            return True
        at = _ts(r.get("at")) or 0
        if "rows" not in cache:
            cache["rows"] = device_ops.interrupted(lst)
        return any(i.get("device") == host and (i.get("started") or 0) <= at + 1
                   for i in cache["rows"])
    except OSError as exc:
        log.warning("attention: %s's hold could not be read (%s); its pending receipt is "
                    "drawn as its own row", host, exc)
        return False


# ---------------------------------------------------------------------------
# Source: the last baseline decision (a baseline that was not earned)
# ---------------------------------------------------------------------------

def baseline_source(log_fn=None, presence=None) -> dict:
    """The NEWEST `Baseline:` decision recorded in the list's golden history
    (`save_golden()` writes it into the commit it judged). A row when that
    decision was a denial, with its reasons; a later earned baseline
    supersedes it. One `git log`, never a read per device (section 0a).
    Commits before 2026-09-28 carry no decision, and the source says so
    rather than reading their silence as either answer.

    The newest decision ABOUT THE NETWORK (the operator, 2026-11-12, C3165: "d) Clear the
    current row by the corrected rule. Don't acknowledge it, and don't hand-edit the record.";
    C3167: "only heals exempt", and "safety records are never skipped"): a denial a heal's
    commit recorded, before the save stopped recording one, is passed over
    (`repo.network_decision`) and the decision before it is read, unless it carries a cut
    path; what was passed over is counted under What was checked. The record is not changed.

    A network with no devices is one line, "no devices yet", when the source reads the
    network's own history; a *log_fn* given by a caller is read as given."""
    import os

    from modules.config import get_list_data_dir
    from modules.nsot.repo import network_decision

    started = time.time()
    if log_fn is None:
        marked = _no_devices_source("baseline", "Fleet snapshot", _page_network(),
                                    "there is no saved config to earn a fleet snapshot from", presence)
        if marked:
            return marked
    try:
        lst = _page_network()
        if log_fn is None:
            from modules.nsot.repo import git
            repo = os.path.join(get_list_data_dir(lst), "config_repo")
            rc, out, err = git(repo, "log", f"--max-count={BASELINE_DECISIONS_READ}", "-E",
                               "--grep=^Baseline: ", "--format=%H%x1f%ct%x1f%B%x1e")
            if rc != 0:
                raise RuntimeError(f"git log failed: {err.strip() or rc}")
        else:
            out = log_fn()
    except Exception as exc:                       # noqa: BLE001
        return source_result("baseline", "Fleet snapshot", read_at=started,
                             took_ms=int((time.time() - started) * 1000),
                             error=f"it raised {type(exc).__name__}: {exc}")
    took = int((time.time() - started) * 1000)
    if not out.strip():
        # The host's state on 2026-09-28: no decision recorded yet, and no
        # baseline usable. The usability row must not wait for a decision.
        usability = _baseline_usability_row(lst)
        return source_result("baseline", "Fleet snapshot", read_at=started, took_ms=took,
                             rows=usability["rows"],
                             checked=f"list {lst}: no fleet snapshot decision recorded yet "
                                     "(decisions are recorded from 2026-09-28); "
                                     + usability["checked"])
    def trailer(text, key):
        return next((ln.split(":", 1)[1].strip() for ln in text.splitlines()
                     if ln.startswith(key)), "")

    records = [r.lstrip("\n") for r in out.split("\x1e") if r.strip()]
    passed, found = [], None
    for record in records:
        sha, ct, body = record.split("\x1f", 2)
        decision, source_line = trailer(body, "Baseline: "), trailer(body, "Source: ")
        if network_decision(source_line, decision):
            found = (sha, ct, body, decision, source_line)
            break
        passed.append(sha[:10])
    over = ""
    if passed:
        over = (f"; {W.counted(len(passed), 'newer denial')} passed over, each recorded by a heal's "
                "commit, which decides nothing for the network ("
                + ", ".join(passed[:3])
                + (f" and {len(passed) - 3} more" if len(passed) > 3 else "") + ")")
    if found is None:
        # Every decision read was passed over. A read that returned its whole page may have
        # older decisions beyond it, and says so (a view showing a subset says so).
        usability = _baseline_usability_row(lst)
        cut = (f"; the read takes the newest {BASELINE_DECISIONS_READ} decisions, and older "
               "ones were not read" if len(records) >= BASELINE_DECISIONS_READ else "")
        return source_result("baseline", "Fleet snapshot", read_at=started, took_ms=took,
                             rows=usability["rows"],
                             checked=f"list {lst}: no fleet snapshot decision about the network is "
                                     f"recorded{over}{cut}; " + usability["checked"])
    sha, ct, body, decision, source_line = found
    at = float(ct)
    rows = []
    # The recorded reasons in the words a save writes now (C3400, `repo.reason_words`): a
    # count recorded as "1 of an unstated number" is said "1 captured; the save was given no
    # inventory size", in the row's cause and the usability row's, as in History.
    from modules.nsot.repo import reason_words
    reasons = reason_words(decision.split(":", 1)[1].strip() if ":" in decision else "")
    # ONE row when the last decision was a denial AND no stored baseline is
    # usable: both say "there is no restore point", and the denial names the
    # blocker, which the usability row's remedy must name too (the operator,
    # 2026-09-28: "take a current one with Save All" was followed and could
    # not succeed while a router departed from its intent).
    blocker = ({"reasons": reasons or "the decision recorded no reason",
                "commit": sha[:10], "at": _iso(at)}
               if decision.startswith("denied") else None)
    # A partial operation's decision is not a denied Save All (C885, walk W1: a switch's Mode B
    # deploy, "8 device(s) not targeted", read as "the last Save All was denied" with "Save
    # All alone will be refused again"; all nine were at intent and the next Save All earned
    # one). Nothing was judged to depart, so its remedy is Save All alone.
    from modules.nsot.repo import not_targeted_only
    partial = not_targeted_only(reasons) if blocker else 0
    if partial:
        blocker.update(partial=partial, operation=_operation_words(source_line, body))
    usability = _baseline_usability_row(lst, blocker=blocker)
    # A partial operation's decision is judged by STATE (C924, the operator's design of
    # 2026-10-26): each device's saved config now against the newest earned fleet snapshot.
    # Every one at it is no row, whatever commits came since (a change and its revert are net
    # zero); one that differs is named. Unreadable, or no snapshot to compare: the row below.
    state, newest = {}, {}
    if partial and not usability["rows"]:
        newest = _newest_baseline(lst)
        state = _since_baseline(lst, newest["tag"]) if newest else {}
    if state and not state["differs"]:
        over += (f"; every device's saved config is at fleet snapshot {newest['tag']} "
                 f"({_commits_words(state['commits'])} since), so the partial operation "
                 "leaves nothing to take")
    elif state:
        names = sorted(state["differs"])
        named = (W.series(names) if len(names) <= 3
                 else f"{', '.join(names[:3])} and {len(names) - 3} more")
        each =", ".join(f"{n} ({W.counted(state['differs'][n], 'line')})" for n in names[:5]) + (
            f" and {len(names) - 5} more" if len(names) > 5 else "")
        rows.append(row(
            source="baseline", kind="differs", key=f"{lst}:last", level="warning",
            what=(f"{named} differ{'s' if len(names) == 1 else ''} from the last "
                  f"fleet snapshot, {newest['tag']}"),
            cause=(f"Saved configs changed since {newest['tag']}: {each}; "
                   f"{_commits_words(state['commits'])} since it. The last commit "
                   f"({blocker['operation']}, commit {blocker['commit']} at {blocker['at']}) "
                   "covered part of the network, so it earned no new one"),
            action={"label": "Save all configs takes a new one: it captures every device and earns "
                             "a fleet snapshot if each is at its committed intent; if not, it "
                             "records the denial and names the device and its lines"},
            devices=names, since=at,
            operands={"list": lst, "commit": sha[:10], "baseline": newest["tag"],
                      "differs": len(names)}))
    elif partial and not usability["rows"]:
        rows.append(row(
            source="baseline", kind="denied", key=f"{lst}:last", level="warning",
            what=(f"The last commit earned no fleet snapshot: {blocker['operation']} did not cover "
                  "the network"),
            cause=(f"{_not_covered_words(blocker)} That is a partial operation's decision, "
                   "not a Save all configs denied for differences from intent: no device was judged "
                   "to differ from its intent"),
            action={"label": "Save all configs takes one: it captures every device and earns a "
                             "fleet snapshot if each is at its committed intent; if not, it records "
                             "the denial and names the device and its lines"},
            since=at, operands={"list": lst, "commit": sha[:10], "source": source_line}))
    elif decision.startswith("denied") and not usability["rows"]:
        rows.append(row(
            source="baseline", kind="denied", key=f"{lst}:last", level="warning",
            what=f"The network's last fleet snapshot was not earned ({source_line or 'a save'})",
            # The decision's OWN commit and time: a save of one device or a
            # heal since makes no decision about the network (C3165), so this can be
            # older than the newest save, and the row says whose it is. A Save All
            # always decides, a golden changed or not, so the next one replaces it.
            cause=(reasons or "the decision recorded no reason")
                  + f" (decided by commit {sha[:10]} at {_iso(at)}; a capture of one device "
                    "or a heal since makes no decision about the network and leaves it "
                    "standing; the next Save all configs decides again, even when no configuration "
                    "changed)",
            action={"label": _denial_remedy(reasons)},
            since=at, operands={"list": lst, "commit": sha[:10], "source": source_line}))
    rows += usability["rows"]
    return source_result("baseline", "Fleet snapshot", read_at=started, took_ms=took, rows=rows,
                         value_at=at,
                         checked=f"list {lst}: the last fleet snapshot decision, {sha[:10]}: "
                                 f"{decision.split(':', 1)[0] or 'unreadable'}{over}; "
                                 + usability["checked"])


#: How many of the newest `Baseline:` decisions one read takes: the newest is the answer
#: unless it is a denial a heal's or one device's commit recorded before 2026-11-12 (C3165),
#: and such commits come in runs between two Save Alls. A read that returns this many and
#: finds none about the network says older ones were not read.
BASELINE_DECISIONS_READ = 200


def _denial_remedy(reasons: str, unusable: bool = False) -> str:
    """What to do about a denied baseline, BY ITS CAUSE (the operator, 2026-11-12, C3165: "b)
    The row's "What to do" must match its cause: a coverage reason says to capture the missing
    devices, not to resolve departures."). A cut path (`repo.safety_record`, C2270) says to
    repair the path; the reasons' coverage part is read by `repo.uncaptured`; anything else
    they name is a departure to resolve. *unusable*: the words for the row that also says no
    stored baseline can be re-applied."""
    from modules.nsot.repo import safety_record, uncaptured

    if safety_record(reasons):
        return ("Check Mercury's path to each device the reason names, and repair it where it "
                "is cut. Then Save All: it captures every device and earns a fleet snapshot if each "
                "is read and at its committed intent")
    got = uncaptured(reasons)
    if not got["any"]:
        if unusable:
            return ("Resolve each difference from intent the denial names, one of two ways "
                    "that mean opposite things: change the DEVICE if intent is right (a line only the "
                    "device has is removed in its Deploy plan, Remove lines, each with a reason), or Edit "
                    "INTENT if the device is right. Then Save all configs. Save all configs alone will be "
                    "refused again while it differs")
        return ("Resolve each difference from intent the reasons name, one of two ways "
                "that mean opposite things: change the DEVICE (a line intent "
                "has is deployed; a line only the device has is removed in its Deploy plan, "
                "Remove lines, each with a reason) if intent is right, or Edit "
                "INTENT if the device is right. Then Save all configs")
    capture = ("Save the missing devices' running configs: "
               + (f"that save could not read {', '.join(got['skipped'])} (its result says why "
                  "for each); once each answers, " if got["skipped"] else "")
               + "Save all configs captures every device in the inventory and earns a fleet snapshot if "
                 "each is read and at its committed intent")
    if got["only"]:
        return capture
    return (capture + ". The reasons also name a difference from intent: resolve each first, "
            "by changing the DEVICE if intent is right (a line only the device has is removed in its "
            "Deploy plan, Remove lines, each with a reason) or by Edit INTENT if the device is "
            "right")


def _operation_words(source: str, body: str) -> str:
    """What the commit that decided was, in words: its `Source:` (`device_list.SOURCE_WORDS`)
    and the devices it named (`Devices:`, else `Devices-Measured:`), as "a deploy to access2"."""
    from modules.device_list import SOURCE_WORDS

    how = SOURCE_WORDS.get(source, (source or "").replace("_", " ") or "a save")
    named = next((ln.split(":", 1)[1].strip() for key in ("Devices: ", "Devices-Measured: ")
                  for ln in (body or "").splitlines() if ln.startswith(key)), "")
    names = [n for n in named.split(",") if n.strip()]
    if not names:
        return how
    return f"{how} to {', '.join(names[:3])}" + (f" and {len(names) - 3} more"
                                                  if len(names) > 3 else "")


def _not_covered_words(blocker: dict) -> str:
    """The sentence for a partial operation's decision (C885), naming its commit."""
    return (f"The last commit ({blocker['operation']}, commit {blocker['commit']} at "
            f"{blocker['at']}) did not cover the network ({W.counted(blocker['partial'], 'device')} not "
            "targeted), so it earned no fleet snapshot: Save all configs takes one.")


def _baseline_usability_row(lst: str, cached=None, blocker: dict = None) -> dict:
    """No stored baseline can be re-applied (the operator, 2026-09-28): every
    one predates a credential rotation (the restore's guard refuses each,
    C75) or is withdrawn. The Baselines panel said it once per row and never
    once. Read from the `baseline-usability` reader (the per-row check costs
    8 to 9 s on the host); a reader that has not answered is job health's row,
    so this says only what it read."""
    from modules import reader_job
    from modules.nsot import listref

    got = reader_job.read_cached("baseline-usability") if cached is None else cached
    good = ((got.get("doc") or {}).get("last_good") or {})
    try:        # keyed by the network's id since C1944, by its display name before
        value = listref.keyed((good.get("value") or {}).get("lists"), lst)
    except listref.UnknownList:
        value = None
    if got.get("state") != "ok" or value is None:
        return {"rows": [], "checked": "whether a fleet snapshot can be re-applied: not judged yet"}
    if value.get("error"):
        return {"rows": [], "checked": f"whether a fleet snapshot can be re-applied: {value['error']}"}
    if value.get("usable"):
        return {"rows": [], "checked": f"{value['usable']} can be re-applied"}
    if not value.get("count"):
        return {"rows": [], "checked": "no fleet snapshot is stored yet"}
    newest = next((b for b in value["baselines"] if not b["withdrawn"]), None)
    withdrawn = [b["tag"] for b in value["baselines"] if b["withdrawn"]]
    # A partial operation's decision blocks nothing (C885): it is said as what it was, and
    # the remedy is Save All alone.
    partial = blocker if blocker and blocker.get("partial") else None
    blocker = None if partial else blocker
    cause = (f"all {W.counted(value['count'], 'stored baseline')} predate a credential rotation or are "
             "withdrawn, so the restore's credential guard refuses part of any re-apply."
             + (f" The newest, {newest['tag']}, would change the credential on "
                f"{', '.join(newest['stale'])}." if newest else "")
             + (f" Withdrawn: {', '.join(withdrawn)}." if withdrawn else "")
             + " A fleet snapshot's usefulness decays with every rotation."
             + (f" A new one cannot be earned right now: the last Save all configs was denied "
                f"({blocker['reasons']}; commit {blocker['commit']} at {blocker['at']})."
                if blocker else "")
             + (" " + _not_covered_words(partial) if partial else ""))
    action = ({"label": _denial_remedy(blocker["reasons"], unusable=True)}
              if blocker else
              {"label": "Take a current fleet snapshot: Save all configs captures every device, and earns "
                        "a fleet snapshot if each is at its committed intent; if not, it records "
                        "the denial and names the device and its lines"})
    unusable = row(
        source="baseline", kind="unusable", key=f"{lst}:unusable", level="warning",
        what=("No stored fleet snapshot can be re-applied, and a new one cannot be earned yet"
              if blocker else "No stored fleet snapshot can be re-applied"),
        cause=cause,
        action=action,
        operands={"list": lst, "baselines": str(value["count"]),
                  "newest": newest["tag"] if newest else "none"},
        since=_ts(good.get("value_at")),
        # The reading it stands on is the reader's, never the baseline source's live read.
        read_at=_ts(good.get("value_at")))
    # Its check is the baseline-usability reader's (its Run the check again, the overnight
    # item 9), though its source reads the decision log live.
    unusable["reader"] = "baseline-usability"
    return {"rows": [unusable], "checked": "no fleet snapshot can be re-applied"}


# ---------------------------------------------------------------------------
# Source: a line authorised again and again (C140 (1))
# ---------------------------------------------------------------------------

#: How many authorisations of ONE line on ONE device make a pattern. Twice
#: can be a retry after a failed push; a third time is a routine, and an
#: exception that is routine is what 8.8 wants seen ("ok" typed thirty
#: times is the finding, not a defeat of the control).
REPEAT_THRESHOLD = 3


def authorisation_source(counts=None) -> dict:
    """The same dangerous or secret line authorised on the same device at
    least `REPEAT_THRESHOLD` times, from ONE read of the receipts through the
    counting the preview's aggregate uses. It makes behaviour visible; it
    blocks nothing."""
    from modules.nsot import receipts

    started = time.time()
    try:
        lst = _page_network()
        got = (counts or (lambda: receipts.authorisations_by_device(lst)))()
    except Exception as exc:                       # noqa: BLE001
        got = {"state": "unreadable", "error": f"it raised {type(exc).__name__}: {exc}"}
    took = int((time.time() - started) * 1000)
    if got.get("state") == "unreadable":
        return source_result("authorisations", "Repeated authorisations", read_at=started,
                             took_ms=took,
                             error=f"the deploy receipts could not be read ({got.get('error')})")
    rows, n_lines = [], 0
    for device, lines in sorted((got.get("devices") or {}).items()):
        for line, e in sorted(lines.items()):
            n_lines += 1
            if e.get("count", 0) < REPEAT_THRESHOLD:
                continue
            rows.append(row(
                source="authorisations", kind="repeated", key=f"{lst}:{device}:{line}", level="warning",
                what=f"{line.strip()!r} has been authorised {e['count']} times on {device}",
                cause=(f"last by {e.get('last_actor') or 'an unrecorded actor'} at "
                       f"{e.get('last_at') or 'an unrecorded time'}, stated reason: "
                       f"{e.get('last_reason')}. An exception authorised again and again "
                       "is a routine, not an exception"),
                action={"label": "Read the stated reasons on the device's History tab: a line "
                                 "authorised routinely belongs in intent, or its cause does"},
                devices=[device], since=_ts(e.get("first_at")),
                event=f"{e['count']} authorisations, the last at {e.get('last_at') or 'an unrecorded time'}",
                operands={"list": lst, "count": e["count"], "threshold": REPEAT_THRESHOLD,
                          "last_at": e.get("last_at")}))
    return source_result("authorisations", "Repeated authorisations", read_at=started,
                         took_ms=took, rows=rows,
                         checked=(f"list {lst}: no deploy or restore recorded"
                                  if got.get("state") == "absent" else
                                  f"list {lst}: {W.counted(n_lines, 'authorised line')} across "
                                  f"{W.counted(len(got.get('devices') or {}), 'device')}, a row from "
                                  f"{REPEAT_THRESHOLD} authorisations"))


#: Every source, in the order a person reads them. Section 1a's other
#: sources (Grafana alerts) join HERE through `source_result`,
#: through the reader-job pattern.
# ---------------------------------------------------------------------------
# Source: Grafana's alerts, from the grafana-alerts READER's cache (7.2; the
# reader-job pattern's second instance, and 8.6's constraints on 7.2)
# ---------------------------------------------------------------------------

GRAFANA_READER = "grafana-alerts"

#: Instances whose ONSETS fall within this of the previous one form one
#: incident (8.6: grouping is on the onset, never on startsAt, because
#: per-device windows fire one Loki outage up to 536 s apart). 360 s is a
#: heartbeat onset's own uncertainty: the silence began somewhere in the
#: device's last heartbeat period (300 s), and the rule notices it on its
#: next evaluation (60 s). Two onsets closer than that cannot be told apart.
INCIDENT_GAP_SECONDS = 360

_KIND_WORDS = {"condition": "is alerting", "no_data": "reads no data",
               "error": "cannot evaluate", "unknown_state": "is in a state this page does not know"}


def _onset(inst: dict):
    """(epoch or None, basis). A windowed rule fires one window after the
    silence began, so its onset is the alert's start minus the window."""
    starts, active = _ts(inst.get("starts_at")), _ts(inst.get("active_at"))
    window = inst.get("window_seconds")
    if window and (starts or active):
        return (starts or active) - window, f"the alert's start minus the rule's {window} s window"
    # A telemetry absence (C2188): its rule fires `detect_seconds` after the stream stopped
    # (the exporter keeps the series that long, then the rule's window passes), written on the
    # rule by scripts/nmas-telemetry-rules from Telegraf's own configuration.
    try:
        detect = int((inst.get("labels") or {}).get("detect_seconds") or 0)
    except (TypeError, ValueError):
        detect = 0
    if detect > 0 and (starts or active):
        return ((starts or active) - detect,
                f"the alert's start minus the {detect} s its rule takes to see a stopped stream "
                "(the exporter's expiry, then the rule's window)")
    if active:
        return active, "when the condition first held"
    if starts:
        return starts - (inst.get("for_seconds") or 0), "the alert's start minus the rule's pending time"
    return None, "not recorded"


#: A telemetry rule's own title names its subscription (scripts/nmas-telemetry-rules).
_TELEMETRY_RULE = re.compile(r"telemetry stream lost: \S+ subscription (\S+)$")


def group_title(members: list) -> str:
    """A grouped alert row's title, naming what and where (C2326, the operator's walk of R8:
    "2 alerts began together" said neither): "edge1: 2 telemetry streams lost (101, 102)", or
    "edge2: 2 alerts: Interface down, IP SLA probe failing"; the devices first, the rules after,
    their own titles (a rule names its subscription in its title)."""
    devices = sorted({m["device"] for m in members if m.get("device")})
    where = (devices[0] if len(devices) == 1 else
             f"{len(devices)} devices ({', '.join(devices[:3])}"
             + (f" and {len(devices) - 3} more" if len(devices) > 3 else "") + ")"
             if devices else "")
    subs = [_TELEMETRY_RULE.search(str(m.get("rule") or "")) for m in members]
    if all(subs):
        what = (f"{len(members)} telemetry streams lost "
                f"({', '.join(sorted({s.group(1) for s in subs}))})")
    else:
        rules = sorted({str(m.get("rule") or "an unnamed rule").split(": ", 1)[0]
                        for m in members})
        what = (f"{len(members)} alerts: {', '.join(rules[:3])}"
                + (f" and {len(rules) - 3} more" if len(rules) > 3 else ""))
    return f"{where}: {what}" if where else what


def resubscribe_action(members: list):
    """The action of a row whose every member is a lost telemetry stream of ONE device (C2838):
    ``{"label", "open": "resubscribe", "device", "subs"}``, the subscriptions from the rules'
    own titles (`_TELEMETRY_RULE`), or None (another rule among them, no device, or two)."""
    subs = [_TELEMETRY_RULE.search(str(m.get("rule") or "")) for m in members or []]
    devices = {m.get("device") for m in members or []}
    if not members or not all(subs) or len(devices) != 1 or None in devices:
        return None
    (device,) = devices
    ids = sorted({s.group(1) for s in subs}, key=lambda x: (len(x), x))
    if not all(i.isdigit() for i in ids):
        return None
    return {"label": (f"Re-subscribe {device}'s telemetry ({', '.join(ids)}): Mercury removes "
                      "and re-adds each receiver from intent, then checks the stream is back"),
            "open": "resubscribe", "device": device, "subs": ids}


def stream_fix(action: dict, onset, value: dict, value_at, promise, now: float) -> tuple:
    """What a lost telemetry stream's row says when it is opened, above its action (the
    fix-it path's first step and its second's fallback, no AI: MERCURY_CHARTER, "The fix-it
    path"): ``(fix, record)``. *fix* is ``{"device", "lead", "needs", "seen", "diagnosis"}``:

    - ``lead``: how long the device has sent nothing, measured from the alert's own onset to
      the reading the row stands on (*value_at*, never a device's uptime, never this
      request's clock), and what that costs. It says "no telemetry" only when every
      lost-stream rule Grafana holds for the device is firing; otherwise it names the
      subscriptions. A reading older than its promise (*promise*, seconds) is said as the
      past it is, never as now;
    - ``needs``: whether it needs a person, and what happens if nobody acts;
    - ``seen``: the "Seen before" line's parts (`modules/heal/seen_before.py`, read by the
      alerts reader and kept in its value's ``streams``), None when no past incident
      matches, or why it could not be checked;
    - ``diagnosis``: Mercury's own diagnosis of this loss, read, absent, not made or
      unreadable, each said as itself.

    *record* is what goes under Details for the record: what matched and why, what was
    searched, and how each sentence was measured. Reads nothing: every part comes from the
    stored value."""
    from modules.heal import seen_before as SB
    from modules.heal.diagnose_stream import TITLE

    device, subs = action["device"], list(action["subs"])
    held = set()
    for r in (value or {}).get("rules") or []:
        m = TITLE.match(str(r.get("title") or "").strip())
        if m and m.group("device") == device:
            held.add(m.group("sub"))
    whole = bool(held) and held <= set(subs)
    as_of = value_at if value_at is not None else now
    stale = bool(promise and value_at is not None and now - value_at > promise)
    span = SB.span_words(as_of - onset) if onset is not None else ""
    one = len(subs) == 1
    if whole:
        who, sent = device, "sent no telemetry"
        # C3072: what is missing is what its telemetry carries; SNMP and syslog are other
        # sources this rule does not read, so the words claim nothing about them.
        cost = "What its telemetry carries is missing from monitoring until it does."
    else:
        who = (f"{device}'s telemetry subscription{'' if one else 's'} "
               f"{W.series(subs)}")
        sent = "sent nothing"
        cost = (f"What {'it carries' if one else 'they carry'} is missing from monitoring "
                f"until {'it does' if one else 'they do'}.")
    has = "has" if whole or one else "have"
    if stale:
        lead = (f"When Grafana's alerts were last read, {_span_words(now - value_at)} ago, "
                f"{who} had {sent} to the collector"
                + (f" for {span}" if span else "; when it stopped is not recorded")
                + f". That reading is older than its promise ({_span_words(promise)}), so "
                  "this may no longer be true.")
    elif span:
        lead = f"{who} {has} {sent} to the collector for {span}. {cost}"
    else:
        lead = (f"{who} {has} {sent} to the collector; when it stopped is not recorded. "
                f"{cost}")
    streams = (value or {}).get("streams")
    if streams is None:
        why = ("not searched yet: this reading of Grafana's alerts was stored before "
               "Mercury's records were read beside it; the next read searches them")
        entry = None
    elif streams.get("state") != "read":
        why = f"Mercury's records could not be read ({streams.get('why') or 'no reason'})"
        entry = None
    else:
        entry = (streams.get("devices") or {}).get(device)
        why = ("not searched: the alert's labels and its rule's title do not name the same "
               "device")
    seen = (entry or {}).get("seen") or {"state": "unreadable", "why": why, "record": why}
    diag = (entry or {}).get("diagnosis") or {"state": "unreadable", "why": why,
                                               "record": why}
    drawn = None
    if seen.get("state") == "match":
        drawn = {"state": "match", "from": seen["from"], "to": seen["to"],
                 "what": seen["what"], "cause": seen.get("cause") or "",
                 "ended": {k: (seen.get("ended") or {}).get(k) or ""
                           for k in ("words", "at", "tail", "list")},
                 "held": {k: (seen.get("held") or {}).get(k) or ""
                          for k in ("words", "at", "tail")} if seen.get("held") else None,
                 "range": seen.get("range") or "all"}
    elif seen.get("state") != "none":
        drawn = {"state": "unreadable", "why": seen.get("why") or why}
    needs = (f"Yes: the fix changes {device}'s configuration, so a person approves it. If "
             f"you don't, {device}'s telemetry stays lost.")
    # C3071: a read diagnosis whose cause a re-subscribe does not reach (the collector down, a
    # neighbour's change still standing) names its own next step; the sentence follows it.
    cause = diag.get("cause") or ""
    if (diag.get("state") == "read" and cause and cause not in SB.RESUBSCRIBE_FIXES
            and diag.get("next")):
        found = SB.CAUSE_WORDS.get(cause, "").format(host=device) or "another cause"
        needs = (f"Yes: Mercury's diagnosis finds {found}, so its next step comes first: "
                 f"{diag['next']}. Re-subscribing alone would not bring the stream back; if "
                 f"nobody acts, {device}'s telemetry stays lost.")
    fix = {"device": device, "lead": lead,
           "needs": needs,
           "seen": drawn,
           "diagnosis": {k: diag.get(k) or ("" if k != "more" else 0)
                         for k in ("state", "words", "at", "by", "next", "more", "list",
                                   "why")}}
    record = {
        "silence_measured": ((f"measured from the alert's onset to the reading at {_iso(as_of)}"
                  if onset is not None else "the alert records no onset")
                 + ("; every lost-stream rule Grafana holds for " + device + " is firing ("
                    + ", ".join(sorted(held, key=lambda x: (len(x), x))) + ")" if whole else
                    "; Grafana holds lost-stream rules for " + device + "'s subscriptions "
                    + (", ".join(sorted(held, key=lambda x: (len(x), x))) or "none read")
                    + ", and " + ", ".join(subs) + " fire")),
        "seen_before": seen.get("record") or seen.get("why") or "",
        "diagnosis": diag.get("record") or diag.get("why") or ""}
    return fix, record


def _incidents(instances: list) -> list:
    """Groups of instances, each group one incident, by onset; an instance
    with no onset is an incident of its own (never merged on a guess)."""
    timed = sorted((i for i in instances if i["onset"] is not None), key=lambda i: i["onset"])
    groups, current = [], []
    for inst in timed:
        if current and inst["onset"] - current[-1]["onset"] > INCIDENT_GAP_SECONDS:
            groups.append(current)
            current = []
        current.append(inst)
    if current:
        groups.append(current)
    return groups + [[i] for i in instances if i["onset"] is None]


def _inventory():
    """(hostnames, address -> {hostnames}), over EVERY list, or (None, reason) when a list
    cannot be read. P.8 step 6: an alert names a device of any network, so resolving it
    against the ACTIVE list alone read another network's device as "NOT in the inventory".
    An address two networks both use maps to both names, and the member says so rather than
    pick one."""
    import os

    from modules.config import list_data_path
    from modules.device import get_device_lists, load_saved_devices

    names, by_ip = set(), {}
    try:
        for entry in get_device_lists():
            path = os.path.join(list_data_path(entry.get("name") or ""), "devices.csv")
            for d in load_saved_devices(path):
                if d.get("hostname"):
                    names.add(d["hostname"])
                    if d.get("ip"):
                        by_ip.setdefault(d["ip"], set()).add(d["hostname"])
    except Exception as exc:                       # noqa: BLE001
        return None, f"the inventory could not be read ({type(exc).__name__})"
    return (names, by_ip), ""


def _member(inst: dict, inv) -> dict:
    """One instance as an incident member, naming where its device came from."""
    names, by_ip = inv if inv else (None, None)
    source = inst.get("device_from")
    device, note = inst.get("device"), ""
    if source == "address":
        addr = inst.get("address")
        found = sorted((by_ip or {}).get(addr) or ())
        device = found[0] if len(found) == 1 else None
        if len(found) > 1:
            note = (f"the polled address {addr} is used by {len(found)} devices in different "
                    f"networks ({', '.join(found)}), so which one is not decided")
        else:
            note = (f"from the polled address {addr}" if device else
                    f"the polled address {addr} matches no device's address in any network")
    elif source in ("label", "line"):
        note = ("from the rule's device label" if source == "label" else
                "from the syslog line's origin-id")
        if names is not None and device not in names:
            note += ", and it is NOT in the inventory (a rule left behind by a device that left)"
    else:
        note = "the rule names no device"
    if inv is None:
        note += " (the inventory could not be read, so the name is unchecked)"
    labels = inst.get("labels") or {}
    return {"rule": inst.get("rule"), "kind": inst.get("kind"), "device": device,
            # C3731: the interface its labels name (`heal.triggers.INTERFACE_LABELS`), so a
            # port problem's own alerts fold under its incident.
            "interface": next((str(labels[k]) for k in ("ifDescr", "ifName")
                               if labels.get(k)), ""),
            "device_from": source, "device_note": note, "state": inst.get("state"),
            "fingerprint": inst.get("fingerprint"), "starts_at": inst.get("starts_at"),
            "onset": _iso(inst["onset"]), "onset_basis": inst["onset_basis"],
            "silenced_by": inst.get("silenced_by") or [],
            "silences": inst.get("silences") or []}


def silence_words(silences: list) -> str:
    """"silenced in Grafana by X until T ("comment")", one clause per
    silence. An unresolved one is named by its id and said to be unresolved:
    who and until when are never guessed."""
    parts = []
    for s in silences or []:
        if s.get("unresolved"):
            parts.append(f"silenced in Grafana by silence {s.get('id')}, whose author and end "
                         "Grafana's silence list did not return")
            continue
        text = f"silenced in Grafana by {s.get('created_by') or 'an unnamed account'}"
        text += f" until {s.get('ends_at') or 'an unrecorded time'}"
        if s.get("comment"):
            text += f" (\"{s['comment']}\")"
        parts.append(text)
    return "; ".join(parts)


# ── C2970: a rule's severity, and a lost stream's two folds ─────────────────────────────────

#: The label a Grafana rule states its severity in, and the level each value is drawn at
#: (C2970; the operator, 2026-11-10: "Severity follows impact on service, not 'something
#: broke'… Fix it in the provisioned Grafana alert rule (its severity label), not by
#: overriding it in Mercury's display"). `info` is a record: there is no information level
#: (`LEVELS`), so its alert is said under What was checked, never a row. A rule with no label
#: keeps the level every alert had before the label was read, critical, so a new rule never
#: arrives quieter; a value outside these is said and drawn critical, never guessed.
SEVERITY_LABEL = "severity"
SEVERITY_LEVELS = {"critical": "danger", "warning": "warning"}
SEVERITY_INFO = "info"

#: Lost streams on this many devices not counted as not answering, begun within
#: `COLLECTOR_WINDOW_SECONDS`, are ONE row about what they share, the collector (C2970), at
#: the level of its worst folded row: a Warning while their rules carry the label. A
#: collector losing every stream is a monitoring gap, not an outage (the operator,
#: 2026-11-11: critical is "an outage (something down or unreachable for users)", and "a
#: monitoring gap never pages anyone"). Three is "several"; the one event of the kind in the
#: captures fired on
#: four devices (tests/fixtures/grafana/alert_history/annotations_firing.json,
#: 2026-10-21T02:00:50Z: eight lost-stream alerts, two each on four routers, in one
#: evaluation, all normal again at 02:02:50Z). Two count when they are every device Grafana
#: holds a lost-stream rule for (the severity review of 2026-11-10: "when every stream stops
#: at once").
COLLECTOR_DEVICES = 3
#: 2.5 times the lost-stream rules' evaluation interval (60 s, the group's in
#: scripts/nmas-telemetry-rules): one event at the collector is noticed by every rule on one
#: evaluation or the next (measured: that capture's eight alerts began 0 s apart). NOT
#: measured: how far apart they begin when the collector keeps running and only its sessions
#: drop, each series expiring from its own last sample (C2323's exporter expiration).
COLLECTOR_WINDOW_SECONDS = 150

#: The reading that says a device answers: the reachability reader's stored value
#: (modules/readers/reachability.py: ICMP, then TCP 22, each cycle; "answering" is fewer
#: consecutive misses than the device's threshold).
REACHABILITY_READER = "reachability"
#: The id of the row a device not answering is on (`reachability_source`).
NOT_ANSWERING_ROW = "reachability:not-answering"


def rule_level(labels: dict) -> tuple:
    """``(level, why)`` of an alerting condition, from its RULE's own labels (C2970): *level*
    is ``danger``, ``warning`` or ``""`` (labelled info: a record, not a row); *why* is the
    comparison in words, for the row's record."""
    value = (labels or {}).get(SEVERITY_LABEL)
    if value is None or str(value) == "":
        return "danger", "no severity label on its rule in Grafana, so critical"
    value = str(value)
    if value == SEVERITY_INFO:
        return "", "its rule is labelled severity info in Grafana"
    if value in SEVERITY_LEVELS:
        return SEVERITY_LEVELS[value], f"its rule is labelled severity {value} in Grafana"
    return "danger", (f"its rule's severity label in Grafana is {value!r}, which is not "
                      "critical, warning or info, so critical")


def group_level(members: list, levels: list) -> tuple:
    """``(level, said)`` of one row's *members*, *levels* their rules' `rule_level` answers in
    the same order: the worst among the members whose condition holds (a no-data or error
    member decides nothing), ``unknown`` when none does; *said* names each distinct answer
    with its rules, or ``""``."""
    held = [(m, lv) for m, lv in zip(members, levels)
            if m.get("kind") == "condition" and lv[0]]
    if not held:
        return "unknown", ""
    level = min((lv[0] for _m, lv in held), key=LEVELS.index)
    by_why = {}
    for m, (_level, why) in held:
        by_why.setdefault(why, set()).add(str(m.get("rule") or "an unnamed rule"))
    if len(held) == 1:
        return level, held[0][1][1]
    return level, "; ".join(
        f"{why}: {', '.join(sorted(rules)[:3])}"
        + (f" and {len(rules) - 3} more" if len(rules) > 3 else "")
        for why, rules in by_why.items())


def device_answers(device: str, got: dict, now: float, by_name: dict = None) -> dict:
    """Whether *device* answers, from the reachability reader's stored value (*got*,
    `reader_job.read_cached`'s answer), judged at *now*: ``{"state", "words", "record"}``.
    *state* is ``answers``; ``missed`` (answering by the reader's threshold, its last probes
    missed); ``down`` (counted as not answering); or ``unknown``: the reading absent or
    unreadable, older than its own promise, holding no device of the name, or two networks'
    devices of one name disagreeing. Never a guess: an unread reading is not "answers".
    *by_name* is the reading's devices by hostname, for a caller asking about many (one pass
    over the reading, never one per device asked)."""
    doc = (got or {}).get("doc") or {}
    good = doc.get("last_good") or {}

    def unknown(why: str) -> dict:
        return {"state": "unknown", "record": why,
                "words": (f"Not known whether {device} answers: {why}. If {device} is down, "
                          "this item does not say so.")}

    if (got or {}).get("state") != "ok" or not good:
        return unknown("Mercury's reachability reading could not be read ("
                       + str((got or {}).get("why") or "no value stored yet") + ")")
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    if value_at is None:
        return unknown("Mercury's reachability reading carries no time")
    if promise and now - value_at > promise:
        return unknown(f"Mercury's reachability reading is {_span_words(now - value_at)} old, "
                       f"past its promise of {_span_words(promise)}")
    found = (by_name.get(device) or [] if by_name is not None else
             [d for d in ((good.get("value") or {}).get("devices") or {}).values()
              if d.get("hostname") == device])
    if not found:
        return unknown(f"Mercury's reachability reading holds no device named {device}")
    states = {bool(d.get("answering")) for d in found}
    if len(states) > 1:
        return unknown(f"{len(found)} devices named {device} are probed, in different "
                       "networks, and not all of them answer")
    d = max(found, key=lambda x: int(x.get("consecutive_misses") or 0))
    misses, threshold = int(d.get("consecutive_misses") or 0), d.get("threshold")
    record = (f"the reachability reading of {good.get('value_at')}: {device} "
              f"({d.get('address')}) {'reachable' if d.get('answering') else 'not reachable'}, "
              f"{W.counted(misses, 'consecutive miss', 'consecutive misses')}, not reachable at {threshold}")
    if not d.get("answering"):
        return {"state": "down", "record": record,
                "words": (f"{device} is not reachable by Mercury's reachability probe ({misses} "
                          "consecutive misses), so its telemetry is lost with it.")}
    if misses:
        return {"state": "missed", "record": record,
                "words": (f"{device} missed Mercury's last {misses} reachability "
                          f"probe{'' if misses == 1 else 's'}; it is counted as not reachable "
                          f"at {threshold}. If it becomes not reachable, this becomes part of its "
                          "not-reachable item.")}
    return {"state": "answers", "record": record,
            "words": (f"{device} answers Mercury's reachability probe (ICMP, then TCP 22): "
                      "it is reachable, and its telemetry is not arriving.")}


def stream_unseen(device: str) -> str:
    """What Mercury cannot see while *device*'s stream is lost, one line (C2970), named from
    what reads a telemetry series: the device page's telemetry-only panels
    (`device_page`, `panels.telemetry_only`), Monitoring › Coverage's Telemetry column
    (`readers/coverage_reporting.telemetry`) and History's Telemetry rates
    (`history_query`). Self-healing reads the stream only to say it is back: Re-subscribe's
    Verify (`heal/resubscribe._stream_check`) and the diagnosis's stream check
    (`heal/diagnose_stream.series_of`); no detection rule, topology, restart or drained read
    takes a telemetry series (they read SNMP's)."""
    return (f"Until it is back, Mercury cannot see what this stream carries: {device}'s "
            "telemetry-only panels on its Monitoring tab, its Telemetry column on Monitoring "
            "› Coverage and its Telemetry rates in History. Self-healing reads the stream "
            "only to say it is back (Re-subscribe's Verify and the diagnosis).")


def _collector_words(units: list, every: bool) -> dict:
    """The ONE row lost streams on several devices make (C2970), as `grafana_source`'s
    ``add`` takes it: about what the devices share, at the worst level of the rows folded
    under it (a Warning when their rules carry the label; a rule with none keeps today's
    level), each device's own row under it (``folded``), collapsed, still offering its
    action. *units* are ``(onset,
    device, row)``, begun within `COLLECTOR_WINDOW_SECONDS`."""
    devices = sorted({d for _o, d, _r in units})
    first = min(o for o, _d, _r in units)
    names = ", ".join(devices[:3]) + (f" and {len(devices) - 3} more" if len(devices) > 3
                                      else "")
    return dict(
        level=min((r["level"] for _o, _d, r in units), key=LEVELS.index),
        devices=devices, since=first,
        what=f"{len(devices)} devices stopped streaming telemetry together ({names})",
        cause=(f"lost-stream alerts began on {len(devices)} devices within "
               f"{COLLECTOR_WINDOW_SECONDS} s of each other, and none of them is counted "
               "as not answering. What they share is the collector (its listener and the "
               "sessions it holds), the path to it, its scrape, or one change made to "
               "all of them; the alerts cannot say which"),
        action={"label": "Check the collector first: whether it is listening and holds "
                         "these devices' sessions (Mercury's diagnosis, on each device "
                         "below, reads both where the collector is Mercury's own host). "
                         "Re-subscribe a device once the collector answers"},
        operands={"devices_lost": len(devices),
                  "window_seconds": COLLECTOR_WINDOW_SECONDS,
                  "rule": (f"every device Grafana holds a lost-stream rule for ({len(devices)})"
                           if every and len(devices) < COLLECTOR_DEVICES else
                           f"{COLLECTOR_DEVICES} or more devices") + " within the window"})


def _stream_rows(rows: list, units: list, reach: dict, now: float, ruled: set) -> tuple:
    """``(rows, collectors)`` after a lost stream's two folds (C2970): into its device's
    not-answering row, the only way a labelled lost stream is ever critical, and into one row
    about the collector, a Warning like its rows; *collectors* are ``[(units, every)]``, each one row for `_collector_words`
    whose units' rows have left *rows*.
    *units* are the lost-stream rows of one device each, ``(row, onset, silenced)``; *reach*
    the reachability reader's stored value; *ruled* every device Grafana holds a lost-stream
    rule for that nothing holds back.

    Each row says whether its device answers (`device_answers`) and what Mercury cannot see
    (`stream_unseen`). (a) A device counted as not answering: its row attaches to the
    not-answering row (`_attach`), which keeps its own action. A reading that cannot say
    marks the row's own title while the row is quieter than critical, so a warning never
    stands on an answer nobody read. (b) Rows of devices not counted as down, not silenced,
    begun within `COLLECTOR_WINDOW_SECONDS` of the first, on `COLLECTOR_DEVICES` devices or
    on every ruled device when there are two: one row, theirs folded under it."""
    live, down, by_name = [], set(), {}
    for d in (((((reach or {}).get("doc") or {}).get("last_good") or {}).get("value") or {})
              .get("devices") or {}).values():
        by_name.setdefault(d.get("hostname"), []).append(d)
    for r, onset, silenced in units:
        device = r["fix"]["device"]
        ans = device_answers(device, reach, now, by_name)
        r["fix"]["answers"] = {"state": ans["state"], "words": ans["words"]}
        r["fix"]["unseen"] = stream_unseen(device)
        r["operands"]["device_answers"] = ans["record"]
        if ans["state"] == "down":
            r["attach_to"], r["attach_action"] = NOT_ANSWERING_ROW, False
            down.add(device)
            continue
        if ans["state"] == "unknown" and r["level"] == "warning":
            r["what"] += f" (not known whether {device} answers)"
        if not silenced and onset is not None:
            live.append((onset, device, r))
    live.sort(key=lambda u: (u[0], u[1]))
    clusters, current = [], []
    for u in live:
        if current and u[0] - current[0][0] > COLLECTOR_WINDOW_SECONDS:
            clusters.append(current)
            current = []
        current.append(u)
    if current:
        clusters.append(current)
    collectors = []
    for cluster in clusters:
        devices = {d for _o, d, _r in cluster}
        every = len(devices) >= 2 and (set(ruled) - down) <= devices
        if len(devices) < COLLECTOR_DEVICES and not every:
            continue
        folded = {id(u[2]) for u in cluster}
        rows = [r for r in rows if id(r) not in folded]
        collectors.append((sorted(cluster, key=lambda u: (u[1], u[0])), every))
    return rows, collectors


def grafana_source(cached=None, configuration: dict = None, reachability=None) -> dict:
    """Grafana's alert state, read from the reader's cache, NEVER from
    Grafana (rule 1 of modules/reader_job.py). The reader's own liveness is
    job health's row (`reader:grafana-alerts`), judged at request time.

    *configuration* (P.8 step 5) is another network's own Grafana: ``{"id", "lists"}``. Its
    source is named for it ("Grafana alerts (Branch)") and its rows are keyed apart, so two
    Grafanas' rows never collide; Default's configuration is this source as it always was.

    A condition's level is its RULE's severity label (C2970, `rule_level`); a lost telemetry
    stream is critical only by folding (`_stream_rows`), which reads whether its device
    answers from the reachability reader's stored value (*reachability*, tests; the cache
    otherwise)."""
    from modules import reader_job

    src_name, src_label = "grafana", "Grafana alerts"
    if configuration:
        src_name = f"grafana@{configuration['id']}"
        src_label = f"Grafana alerts ({', '.join(configuration['lists'])})"
    else:
        # Default's Grafana, on a laptop kit that configured none (C2521); another network's
        # own Grafana is configured by definition, so its source is always read.
        marked = _not_applicable_source(src_name, src_label)
        if marked:
            return marked
    started = time.time()
    got = reader_job.read_cached(GRAFANA_READER) if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    # The reader a row's Run the check again runs: another network's Grafana is its own store
    # (`grafana-alerts@<id>`), never Default's (C3068).
    from modules import integration_groups as IG
    reader_name = (IG.store_name(GRAFANA_READER, configuration["id"]) if configuration
                   else GRAFANA_READER)
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result(src_name, src_label, read_at=started, took_ms=took,
                             reader=reader_name, error=f"not read yet: {why}")
    from modules.alert_bands import series_key

    v = good.get("value") or {}
    inv, inv_why = _inventory()
    rows = []
    rules_by_uid = {r.get("uid"): r for r in v.get("rules") or []}

    def add(key, what, cause, action, level, **kw):
        rows.append(row(source=src_name, kind=key.split(":", 1)[0], key=key, what=what,
                        cause=cause, action=action,
                        level=level, **kw))

    # Grafana answering and not evaluating reads exactly like a healthy
    # fleet (8.6: the Proxmox listing's 200 with 0 items).
    for g in v.get("stalled_groups") or []:
        add(f"stalled:{g.get('group')}", f"Grafana has stopped evaluating {g.get('group')}",
            f"its last evaluation was {g.get('last_evaluation') or 'never'}, more than three "
            f"of its {g.get('interval_seconds')} s intervals before the read; every rule in it "
            "reads as quiet whether or not its condition holds",
            {"label": "Check Grafana's alert scheduler: its log, then a restart"}, "danger")

    alerting = [dict(i) for i in v.get("instances") or [] if i.get("kind") != "pending"]
    for inst in alerting:
        inst["onset"], inst["onset_basis"] = _onset(inst)
        # C2970: its RULE's own severity label, as the reader stored the rule.
        inst["level"] = rule_level((rules_by_uid.get(inst.get("rule_uid")) or {}).get("labels"))
    # A condition whose rule is labelled info is a record: said under What was checked.
    recorded = [i for i in alerting if i.get("kind") == "condition" and not i["level"][0]]
    raised = [i for i in alerting if not (i.get("kind") == "condition" and not i["level"][0])]
    stream_units = []
    heartbeat_rules = {r.get("uid") for r in v.get("rules") or []
                       if (r.get("labels") or {}).get("nmas") == "heartbeat"}
    drained, drained_why = _drained_devices()
    planned_hold, planned_why = _planned_alert_hold()
    noise_of, noise_why = _known_noise_judge()
    held, held_planned, held_for, held_noise = [], [], [], []
    def parts_of(group):
        """The rows one onset group makes: ``[(instances, members, whole_pipeline)]``.

        Each member is judged by its OWN device, never by what began beside it (W3, the
        operator 2026-10-17: a router's alerts in its settle period were raised CRITICAL because
        a switch's live discards alert began within the same 360 s). A device a person marked
        drained (modules/drained.py, the operator 2026-10-06): its traffic falling is the
        drain, so its alerts are said under What was checked, naming the drain. A device
        restarting as planned (B3): its alerts are the restart, inside its window and the
        settle margin after it, said under What was checked with the window, whose Grafana
        silence keeps them from paging anyone; after that, a row again. What is left is
        split in two: a silenced alert is never grouped with a live one, so the live one
        keeps a row of its own and the silenced one says who silenced it."""
        members = [_member(i, inv) for i in group]
        # C2250: whether each is Mercury's own heartbeat rule (its `nmas=heartbeat` label), so
        # a silent device's heartbeat alert folds under its not-answering row.
        for m, i in zip(members, group):
            m["heartbeat"] = i.get("rule_uid") in heartbeat_rules
        heartbeats = {i.get("rule_uid") for i in group} & heartbeat_rules
        if bool(heartbeat_rules) and heartbeats == heartbeat_rules:
            return [(group, members, True)]
        drained_here, planned_here, keep = {}, {}, []
        for inst, m in zip(group, members):
            d = m["device"]
            noise = noise_of(inst) if d else ""
            if d and d in drained:
                drained_here.setdefault(d, []).append(m)
            elif noise:
                # Known noise (C534): every line that fired it is a message a person
                # classified on the device's platform; said under What was checked.
                held_noise.append(f"{m['rule']}: {noise}")
            elif d and planned_hold(d):
                planned_here.setdefault(d, []).append(m)
            else:
                keep.append((inst, m))
        for d, ms in sorted(drained_here.items()):
            held.append(f"{', '.join(sorted({m['rule'] for m in ms}))} on {d} ({drained[d]})")
        for d, ms in sorted(planned_here.items()):
            rules = ", ".join(sorted({m['rule'] for m in ms}))
            held_planned.append(f"{W.counted(len(ms), 'alert')} ({rules}) on {d}: {planned_hold(d)}")
            held_for.append(_held(src_name, planned_hold.got(d), [d],
                                  f"{W.counted(len(ms), 'alert')} on {d}: {rules}"))
        live = [p for p in keep if not p[1]["silences"]]
        quiet = [p for p in keep if p[1]["silences"]]
        # C2970: a device's lost telemetry streams are a row of their own, whatever began
        # beside them, so the row carries its one action and either of its folds.
        out = []
        for part in (live, quiet):
            streams, rest = {}, []
            for p in part:
                if p[1]["device"] and _TELEMETRY_RULE.search(str(p[1].get("rule") or "")):
                    streams.setdefault(p[1]["device"], []).append(p)
                else:
                    rest.append(p)
            out += [streams[d] for d in sorted(streams)] + ([rest] if rest else [])
        return [([p[0] for p in part], [p[1] for p in part], False) for part in out]

    for group, members, whole_pipeline in (p for g in _incidents(raised)
                                           for p in parts_of(g)):
        devices = sorted({m["device"] for m in members if m["device"]})
        first = group[0]
        if whole_pipeline:
            what = "Every device's syslog heartbeat stopped at once"
            cause = ("all " + str(len(heartbeat_rules)) + " heartbeat rules are alerting with "
                     "onsets together, so no heartbeat is arriving from any device: the "
                     "subject is the path they share (rsyslog, Alloy, Loki or the route to "
                     "them), not each device")
            action = {"label": "Check the syslog pipeline first: rsyslog, Alloy and Loki on the "
                               "monitoring host"}
        elif len(members) == 1:
            m = members[0]
            what = (f"{m['rule']} {_KIND_WORDS.get(m['kind'], m['kind'])}"
                    + (f" on {m['device']}" if m["device"] else ""))
            cause = f"{m['state']}; the device is {m['device_note']}"
            action = ({"label": "Check the device's syslog path: the heartbeat cannot say which "
                                "of the device, its logging block, rsyslog, Alloy or Loki stopped"}
                      if first.get("rule_uid") in heartbeat_rules else
                      {"label": f"Read the rule \"{m['rule']}\" in Grafana: this page records that "
                                "it fired and where its device came from, not why",
                       "known": False})
        else:
            what = group_title(members)
            cause = ("; ".join(f"{m['rule']}" + (f" on {m['device']}" if m["device"] else "")
                               + f" ({m['kind']})" for m in members)
                     + f". Grouped because their onsets fall within {INCIDENT_GAP_SECONDS} s "
                       "of each other; whether they share a cause is not decided here")
            action = {"label": "Read the members together: one cause may explain them, "
                               "or none", "known": False}
        # A silence set in Grafana hides nothing here (the operator,
        # 2026-09-30): the row keeps its level and says who silenced it and
        # until when, so a silence is a visible decision, never a quiet one.
        # Each silence is said ONCE, naming the members it covers (W3: one silence printed
        # once per member it matched).
        silenced = [m for m in members if m["silences"]]
        if silenced:
            what += (" (silenced in Grafana)" if len(silenced) == len(members) else
                     f" ({len(silenced)} of {len(members)} silenced in Grafana)")
            covers = {}
            for m in silenced:
                for s in m["silences"]:
                    key = s.get("id") or silence_words([s])
                    covers.setdefault(key, (s, []))[1].append(
                        f"{m['rule']}" + (f" on {m['device']}" if m["device"] else ""))
            cause += ". " + "; ".join(
                (", ".join(dict.fromkeys(names)) + ": " if len(members) > 1 else "")
                + silence_words([s]) for s, names in covers.values())
        level, severity = group_level(members, [i["level"] for i in group])
        operands = {"members": members, "grouped_within_seconds": INCIDENT_GAP_SECONDS,
                    "onset_basis": first["onset_basis"]}
        if severity:
            operands["severity"] = severity
        # The evidence gathered when it began (PHASE8_PLAN 15.9, P1), one click away: the
        # firing alert's card on Monitoring › Alerts, opened (the tab, for several). The
        # action's words are unchanged; the link is its "Open…".
        from modules import evidence_pack
        evidence = evidence_pack.card_href(group)
        # ONE series of a rule whose query can be banded (C433): keyed on the SERIES, never
        # its onset, so a chronic alert that re-fires is one row, and a person may
        # acknowledge it within its measured band.
        vexpr = ((rules_by_uid.get(first.get("rule_uid")) or {}).get("value_expr") or ""
                 if len(members) == 1 and not whole_pipeline else "")
        if vexpr and first.get("kind") == "condition":
            series = series_key(first.get("rule_uid"), first.get("labels"))
            action = {"label": f"Read the rule \"{members[0]['rule']}\" in Grafana; if it is "
                               "chronic and its cause known, acknowledge it within its "
                               "measured band", "known": False}
            if evidence:
                action["href"] = evidence
            add(f"series:{series}", what, cause, action, level, devices=devices,
                since=first["onset"], event=series,
                operands={**operands, "value_expr": vexpr, "labels": first.get("labels") or {},
                          "band_reading": (v.get("bands") or {}).get(series),
                          # This firing's onset, the event an acknowledgement is judged
                          # against (C2316): a firing that began after it raises the row.
                          "events": [first["onset"]]})
            continue
        # C2838: a lost telemetry stream of one device (every member a lost-stream rule of it)
        # carries its one action, Re-subscribe, drawn in place on the row
        # (routes/resubscribe_v2.py), its subscriptions from the rules' own titles.
        stream = resubscribe_action(members) if not whole_pipeline else None
        fix = None
        if stream:
            action = stream
            # The fix-it path's first step, and its second's fallback (no AI): the row's lead
            # sentence, "Seen before", whether it needs a person and Mercury's diagnosis, all
            # from this stored value (the alerts reader searched Mercury's records).
            fix, said = stream_fix(stream, first["onset"], v, _ts(good.get("value_at")),
                                   doc.get("stale_after_seconds"), started)
            operands = dict(operands, **said)
        if evidence:
            action = dict(action, href=evidence)
        add(f"incident:{first.get('rule_uid') or first.get('rule')}:{_iso(first['onset']) or 'untimed'}",
            what, cause, action, level, devices=devices, since=first["onset"],
            operands=operands)
        if fix:
            rows[-1]["fix"] = fix
            stream_units.append((rows[-1], first["onset"], bool(silenced)))
        # Board NA-R: the evidence packs of its alerts (`evidence_pack.alert_key`), so the
        # opened item draws the SAME kept Explain answer Monitoring shows (one cause, one
        # Explain: the first alert's pack).
        from modules import evidence_pack as _EP
        rows[-1]["packs"] = [_EP.pack_id(_EP.alert_key(i)) for i in group][:5]

    if stream_units:
        # C2970: a lost stream's two folds, from the reachability reader's stored value.
        from modules.heal.diagnose_stream import TITLE
        ruled = {m.group("device") for r in v.get("rules") or []
                 for m in [TITLE.match(str(r.get("title") or "").strip())] if m}
        kept, collectors = _stream_rows(
            rows, stream_units,
            reader_job.read_cached(REACHABILITY_READER) if reachability is None
            else reachability, started,
            {d for d in ruled if d not in drained and not planned_hold(d)})
        rows[:] = kept
        for units, every in collectors:
            said = _collector_words(units, every)
            add(f"collector:{_iso(said['since'])}", said.pop("what"), said.pop("cause"),
                said.pop("action"), said.pop("level"), **said)
            rows[-1]["folded"] = [u[2] for u in units]

    # A rule that cannot see its data, or cannot evaluate, with no alerting
    # instance saying so (C166, C168: rules sat in no-data for days).
    covered = {i.get("rule_uid") for i in alerting}
    for r in v.get("rules") or []:
        health = r.get("health")
        if health in ("nodata", "error") and r.get("uid") not in covered:
            add(f"rule:{r.get('uid')}",
                f"{r.get('title')} {'reads no data' if health == 'nodata' else 'cannot evaluate'}",
                (f"its query returns nothing, so whether its condition holds is unknown "
                 f"(its no-data state is {r.get('no_data_state') or 'unrecorded'})"
                 if health == "nodata" else
                 f"its last evaluation failed: {r.get('last_error') or 'no error recorded'}"),
                {"label": f"Read the rule \"{r.get('title')}\"'s query in Grafana", "known": False},
                "warning" if health == "nodata" else "unknown")

    # The floor (8.6): every device should have a heartbeat rule the reader
    # SEES. Fewer is a permission or provisioning gap, and a monitor's
    # permissions can hide what it monitors behind a 200.
    if inv is not None:
        seen = {(r.get("labels") or {}).get("device") for r in v.get("rules") or []
                if (r.get("labels") or {}).get("nmas") == "heartbeat"}
        missing = sorted(inv[0] - seen)
        if missing:
            add("heartbeat-floor", f"{W.counted(len(missing), 'device')} {W.plural(len(missing), 'has', 'have')} no heartbeat rule Grafana shows",
                "no heartbeat rule the reader can see names " + ", ".join(missing)
                + ": the rule is missing, or the reader's account cannot see it",
                {"label": "Re-measure the heartbeat windows: each device's rule previewed, "
                          "confirmed, then installed by one host step; then check the reader's "
                          "Grafana role can read them",
                 "href": "/v2/monitoring/heartbeat"}, "warning", devices=missing)

    c = v.get("counts") or {}
    return source_result(
        src_name, src_label, read_at=started, took_ms=took, rows=rows,
        value_at=_ts(good.get("value_at")), stale_after_seconds=doc.get("stale_after_seconds"),
        reader=reader_name, detail="read from " + ", ".join(doc.get("endpoints") or []),
        held=held_for,
        checked=(f"{W.counted(c.get('rules', 0), 'rule')}; "
                 f"{c.get('condition', 0)} alerting, {c.get('no_data', 0)} no data, "
                 f"{c.get('error', 0)} error, {c.get('pending', 0)} pending, "
                 # C1186: what the count holds. A rule whose query returns a series only while
                 # its condition fails (an IP SLA probe's `!= 1`) answers nothing when healthy,
                 # so each instance that ever failed and recovered reads no data: the count
                 # rises as more probes fail briefly, never because anything went silent.
                 f"{W.counted(c.get('normal_no_data', 0), 'instance')} whose query now returns nothing, "
                 "read as healthy by their rule's no-data setting (a rule that returns a "
                 "series only while failing, such as an IP SLA probe's, counts here each "
                 "instance that failed and recovered)"
                 + (f"; {W.counted(len(held), 'alert')} on drained devices, not raised: "
                    + "; ".join(held) if held else "")
                 + ("; held by a planned window, not raised: " + "; ".join(held_planned)
                    if held_planned else "")
                 + (f"; {W.counted(len(held_noise), 'alert')} of known noise, not raised: "
                    + "; ".join(held_noise) if held_noise else "")
                 + (f"; {noise_why}" if noise_why else "")
                 + (f"; {W.counted(len(recorded), 'alert')} whose rule is labelled severity info, a "
                    "record and not raised: "
                    + ", ".join(sorted({str(i.get("rule")) for i in recorded})[:5])
                    + (" and more" if len({str(i.get("rule")) for i in recorded}) > 5 else "")
                    if recorded else "")
                 + (f"; {drained_why}" if drained_why else "")
                 + (f"; {planned_why}" if planned_why else "")
                 + (f"; {inv_why}" if inv is None else "")))


def _known_noise_judge() -> tuple:
    """``(judge, problem)``: *judge(instance)* is the words saying a firing alert is known
    noise (`known_noise.judge` over the lines the reader kept with it, against the
    classifications of each network holding its device), or ""; *problem* says why none could
    be judged (the acknowledgement record or the inventories unreadable), else "". Reads two
    stores once; never Loki."""
    from modules import acknowledgements as ACK
    from modules import known_noise as KN

    got = ACK.read()
    if got["state"] == "unreadable":
        return (lambda _i: ""), ("known noise not judged: the acknowledgement record could not "
                                 f"be read ({got.get('error')})")
    rows = got["rows"]
    if not any(r.get("kind") == KN.KIND for r in rows):
        return (lambda _i: ""), ""
    nets = _device_networks()
    if nets is None:
        return (lambda _i: ""), "known noise not judged: a network's inventory could not be read"
    by_net = {}

    def judge(inst):
        held = inst.get("line_messages")
        if not held:
            return ""
        for net in nets.get(inst.get("device") or "") or []:
            if net not in by_net:
                by_net[net] = KN.in_force(net, rows)["records"]
            words = KN.judge(held, by_net[net])["words"]
            if words:
                return words
        return ""
    return judge, ""


def _planned_alert_hold(now: float = None) -> tuple:
    """``(hold, problem)``: *hold(device)* is the words of the planned window the device is
    inside, in any of its networks, counting `restarts.SETTLE_SECONDS` after its end, or "";
    *hold.got(device)* is that window's `restarts.explained_by` answer, or None (board PS:
    what the operation's card lists). An unreadable planned record, or inventories that cannot
    be read, hold nothing, and *problem* says so: a record that cannot be read never hides an
    alert."""
    from modules import restarts as R

    def nothing(_d):
        return ""
    nothing.got = lambda _d: None

    now = time.time() if now is None else now
    try:
        planned, ended = R.planned_rows(), R.ends()
    except RuntimeError as exc:
        return nothing, f"{exc}, so no alert was held for a planned restart"
    # Only a window open now (with its settle margin) holds anything: the record keeps every
    # window ever declared, and the inventories are read only when one is open.
    planned = [p for p in planned if R._epoch(p.get("from", "")) - 60 <= now
               <= R.window_end(p, ended) + R.SETTLE_SECONDS]
    if not planned:
        return nothing, ""
    where = _device_networks()
    if where is None:
        return nothing, ("the networks' inventories could not be read, so no alert was held "
                         "for a planned restart")

    def got(device: str):
        # The attribution rule (PHASE8_PLAN 20.2): the window's own devices and the devices it
        # predicted unreachable, each until its end plus the settle time.
        for net in where.get(device) or [""]:
            answer = R.explained_by(device, net, now, planned=planned, ended=ended)
            if answer:
                return answer
        return None

    def hold(device: str) -> str:
        answer = got(device)
        return (answer["words"] + f", its alerts held {R.SETTLE_SECONDS // 60} min after it to "
                "settle") if answer else ""
    hold.got = got
    return hold, ""


def _drained_devices() -> tuple:
    """``({device: "drained by X at T: why"}, problem)`` over EVERY network: an alert names a
    device of any network (P.8 step 6). A store that cannot be read drains nothing, and says
    so, so an unreadable record never hides an alert."""
    from modules import drained as D
    from modules.device import get_device_lists

    out = {}
    try:
        for entry in get_device_lists():
            for host, event in D.current(entry.get("name") or "").items():
                out[host] = D.words(event)
    except Exception as exc:                       # noqa: BLE001
        return {}, (f"the drained record could not be read ({type(exc).__name__}), so no "
                    "alert was held back for a drained device")
    return out, ""


# ---------------------------------------------------------------------------
# Source: integration health, from the integration-health READER (7.2): the
# same stored value the status bar draws, so the two cannot disagree.
# ---------------------------------------------------------------------------

#: Where each integration's credential is renewed (P.21): the service's own page.
RENEW_AT = {
    "netbox": "NetBox: Admin > API tokens", "grafana": "Grafana: Administration > Service "
    "accounts", "proxmox": "Proxmox: Datacenter > Permissions > API Tokens",
    "prometheus": "the proxy in front of Prometheus", "loki": "the proxy in front of Loki",
    "kea": "the Kea control agent's credentials",
    "nsot_git": "the git host's tokens",
    "s3": "the S3 provider's access keys",
}
#: An expiry a person declares where the service does not let the tool read it (P.21).
DECLARED_EXPIRY = {"grafana": "grafana_token_expires", "proxmox": "proxmox_token_expires"}


def _setting(key: str) -> str:
    from modules.list_settings import default_layer   # the Default network's integrations (step 5)
    return str(default_layer(key, "") or "").strip()


def integrations_source(cached=None) -> dict:
    """A configured integration that does not answer is a row; one left
    unconfigured is a state, counted (job health names the guard it gates)."""
    from modules import installation_settings, reader_job

    started = time.time()
    got = reader_job.read_cached("integrations") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("integrations", "Integrations", read_at=started, took_ms=took,
                             reader="integrations", error=f"not probed yet: {why}")
    v = good.get("value") or {}
    rows = []
    for i in v.get("integrations") or []:
        if i.get("state") == "refused":
            # P.21: the service answered and refused the credential. Danger at once, naming
            # where it is renewed, where it goes, and a declared expiry if one was given.
            name = i.get("name", "?")
            declared = _setting(DECLARED_EXPIRY.get(name, "")) if DECLARED_EXPIRY.get(name) else ""
            rows.append(row(
                source="integrations", kind="refused", key=name, level="danger",
                what=f"{i.get('label')} refuses the tool's credential",
                cause=(f"its probe was refused: {i.get('message') or 'no reason recorded'}"
                       + (f"; the expiry declared for it is {declared}" if declared else "")),
                operands={"probe_ms": i.get("took_ms")},
                action={"label": f"Renew it at {RENEW_AT.get(name, i.get('label'))} and put the "
                                 "new value in "
                                 f"{installation_settings.settings_place(name, i.get('label'))} "
                                 "(Replace…; the old one stays until then)"}))
            continue
        if i.get("state") != "down":
            continue
        rows.append(row(source="integrations", kind="down", key=i.get("name", "?"), level="danger",
                        what=f"{i.get('label')} is not answering",
                        cause=f"its health probe failed: {i.get('message') or 'no reason recorded'}",
                        operands={"probe_ms": i.get("took_ms")},
                        action={"label": f"Check {i.get('label')} at the URL set in "
                                         + installation_settings.settings_place(
                                             i.get("name", ""), i.get("label"))
                                         + "; its Test button probes it now"}))
    c = v.get("counts") or {}
    # Named, never only counted: "2 not configured" hid that one of the two
    # was the NSoT repository committing all evening (C171).
    unset = [i.get("label") for i in v.get("integrations") or []
             if i.get("state") == "not_configured"]
    return source_result(
        "integrations", "Integrations", read_at=started, took_ms=took, rows=rows,
        value_at=_ts(good.get("value_at")), stale_after_seconds=doc.get("stale_after_seconds"),
        reader="integrations",
        checked=(f"{W.counted(len(v.get('integrations') or []), 'integration')}: {c.get('up', 0)} up, "
                 f"{c.get('down', 0)} down, {c.get('refused', 0)} refusing the credential, "
                 f"{c.get('not_configured', 0)} not configured"
                 + (f" ({', '.join(unset)})" if unset else "")))


# ---------------------------------------------------------------------------
# Source: the running commit's CI verdict, from the ci-verdict READER (7.2):
# nmas-deploy's own gate, never a second implementation of it.
# ---------------------------------------------------------------------------

#: Every level is a WARNING or unknown (the operator, 2026-11-13, C3425: "Severity WARNING, not
#: critical (critical = a network outage; this notice was designed as a warning)"): a CI red
#: on the commit the host runs stops new work, and the release keeps running.
_CI_ROWS = {"failed": ("its CI run failed", "warning"),
            "cancelled": ("its CI run was cancelled, so no verdict exists", "warning"),
            "pending": ("its CI run is still going", "warning"),
            "could_not_ask": ("whether it passed CI could not be asked", "unknown")}


def redaction_source(health=None) -> dict:
    """C624: log redaction not working is a row. `redact.health()` runs the canary through every
    log handler's filters (built and filtered, never emitted: the read writes nothing) and
    counts the redactions that failed; nothing drew it before. Healthy is a state, said under
    What was checked."""
    from modules import redact

    started = time.time()
    try:
        h = redact.health() if health is None else health
    except Exception as exc:                          # noqa: BLE001
        return source_result("redaction", "Log redaction", read_at=started,
                             took_ms=int((time.time() - started) * 1000),
                             error=f"could not be measured: {type(exc).__name__}: {exc}")
    took = int((time.time() - started) * 1000)
    checked = (f"{h.get('canary_handlers_checked', 0)} log handlers, "
               f"{h.get('log_handlers_unprotected', 0)} unprotected, "
               f"{h.get('redaction_failures', 0)} redactions failed")
    if h.get("healthy"):
        return source_result("redaction", "Log redaction", read_at=started, took_ms=took,
                             checked=checked + ": healthy")
    leaks = [f"{d.get('handler')} ({', '.join(d.get('leaked_shapes') or [])})"
             for d in h.get("canary_leaking_detail") or []]
    cause = "; ".join(filter(None, [
        f"the canary got through {W.counted(len(leaks), 'handler')}: {', '.join(leaks)}" if leaks else "",
        (f"{W.counted(h.get('log_handlers_unprotected'), 'handler')} {W.plural(h.get('log_handlers_unprotected'), 'has', 'have')} no redacting filter: "
         f"{', '.join(h.get('unprotected_handler_types') or [])}")
        if h.get("log_handlers_unprotected") else "",
        (f"{W.counted(h.get('redaction_failures'), 'redaction')} failed, the last at "
         f"{h.get('last_failure_at')}: {h.get('last_error')}")
        if h.get("redaction_failures") else ""])) or "redact.health() reports unhealthy"
    rows = [row(source="redaction", kind="unhealthy", key="log", level="danger",
                what="Log redaction is not working: a secret could reach a log",
                cause=cause,
                action={"label": "Read which handler and what got through on Settings › "
                                 "Installation › Diagnostics, then restart Mercury: every "
                                 "handler gains its filter at start-up",
                         "href": "/v2/settings/installation?tab=diagnostics"})]
    return source_result("redaction", "Log redaction", read_at=started, took_ms=took,
                         rows=rows, checked=checked)


def ci_source(cached=None, pushed=None) -> dict:
    """A running commit CI did not pass is a row; a verified one is not, unless its red run is
    being re-run (C3425: the row says so, and that nothing is needed). Everything drawn is the
    readers' stored values (*cached*, the ci-verdict reader's; *pushed*, the app-pushed
    reader's, for a newer release CI passed): no page load asks GitHub."""
    from modules import reader_job
    from routes import health

    marked = _not_applicable_source("ci", "Running commit's CI")
    if marked:
        return marked
    started = time.time()
    got = reader_job.read_cached("ci-verdict") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("ci", "Running commit's CI", read_at=started, took_ms=took,
                             reader="ci-verdict", error=f"not judged yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    commit = str(v.get("commit") or "")
    if commit != str(health._COMMIT or ""):
        return source_result("ci", "Running commit's CI", read_at=started, took_ms=took,
                             value_at=value_at, stale_after_seconds=promise,
                             checked=f"the stored verdict is for {commit[:10]}, not the running "
                                     f"{str(health._COMMIT)[:10]}: not judged yet")
    rows = []
    red = v.get("red") or None
    if (v.get("state") == "failed" or (red and red.get("rerun"))) \
            and _agreement_says_red_after_deploy(commit):
        # C3432: the same red is `ci_agreement`'s red-after-deploy row when the host runs this
        # commit on another runner's green; one fact, one row (its action the fuller one).
        pass
    elif red and (v.get("state") == "failed" or red.get("rerun")):
        rows.append(_ci_red_row(commit, v, red, pushed))
    elif v.get("state") in _CI_ROWS:
        words, level = _CI_ROWS[v["state"]]
        newer = _ci_newer_passed(commit, pushed)
        rows.append(row(source="ci", kind="verdict", key=commit[:10], level=level,
                        what=f"The running commit {commit[:10]}: {words}",
                        cause=_ci_said(v.get("sentence")) or "no sentence recorded",
                        action=(_ci_update(newer) if newer and v["state"] in ("failed",
                                                                              "cancelled") else
                                {"label": "The developer reads where CI failed (named above) "
                                          "and fixes it forward: a newer commit CI passes, "
                                          "deployed, clears this", "known": False}
                                if v["state"] == "failed" else
                                {"label": "Re-run CI for this commit on GitHub, or deploy a "
                                          "newer commit CI passed", "known": False}
                                if v["state"] == "cancelled" else
                                {"label": "Find why CI has no verdict: nmas-deploy's sentence "
                                          "above names the run and what it found",
                                 "known": False})))
    return source_result("ci", "Running commit's CI", read_at=started, took_ms=took, rows=rows,
                         value_at=value_at, stale_after_seconds=promise, reader="ci-verdict",
                         checked=f"{commit[:10]}: {v.get('state')}")


#: `nmas-deploy`'s instruction for a DEPLOY decision ("FAILED: ... Do not deploy this
#: commit."). The row is about a commit already running, so it is never drawn (the operator,
#: 2026-11-13, C3425: "Never "Do not deploy this commit" for a commit already running with a
#: pass").
_DEPLOY_ORDER = "Do not deploy this commit."
#: A run's state in a person's words.
_RUN_WORDS = {"success": "passed", "failure": "failed", "timed_out": "timed out",
              "startup_failure": "failed to start", "cancelled": "was cancelled",
              "skipped": "was skipped", "in_progress": "is running", "queued": "is queued",
              "waiting": "is waiting", "pending": "is waiting", "requested": "is queued"}


def _ci_said(sentence) -> str:
    """The deploy tool's sentence without its deploy instruction."""
    return " ".join(str(sentence or "").replace(_DEPLOY_ORDER, " ").split())


def _ci_newer_passed(commit: str, pushed) -> str:
    """The newer release CI passed that the Update operation offers this host (the app-pushed
    reader's stored value, `installable`), or "": read from the store, never asked."""
    from modules import reader_job

    try:
        got = reader_job.read_cached("app-pushed") if pushed is None else pushed
    except Exception:                                     # noqa: BLE001
        return ""
    v = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {} \
        if got.get("state") == "ok" else {}
    if str(v.get("running") or "") != commit:
        return ""
    target = installable(v)
    return target if target and target != commit else ""


def _ci_update(target: str) -> dict:
    return {"label": f"Update to {target[:7]}, a newer release CI passed: the Update page "
                     "previews its commits", "open": "app_update"}


def _ci_run_said(r: dict) -> str:
    state = r.get("conclusion") if r.get("status") == "completed" else r.get("status")
    return (f"#{r.get('number')} attempt {r.get('attempt') or 1} "
            f"{_RUN_WORDS.get(state, state or 'unknown')}")


def _agreement_says_red_after_deploy(commit: str) -> bool:
    """Whether `ci_agreement_source` draws *commit*'s GitHub red as its red-after-deploy row
    (C3432): read from the same reader's stored value and the same judgement
    (`ci_agreement.judge`); False when it cannot be read, so the red is never left unsaid."""
    from modules import reader_job
    from modules.readers import ci_agreement as CA

    try:
        got = reader_job.read_cached(CA.NAME)
        v = (((got.get("doc") or {}).get("last_good") or {}).get("value") or {})
        return got.get("state") == "ok" and any(
            r.get("kind") == "red-after-deploy" and r.get("sha") == commit for r in CA.judge(v))
    except Exception:                                 # noqa: BLE001 (drawn by both, as before)
        log.warning("attention: whether CI agreement draws %s's red could not be read", commit,
                    exc_info=True)
        return False


def _ci_red_row(commit: str, v: dict, red: dict, pushed) -> dict:
    """The running commit's red, from the reader's stored runs (C3425): both runs when they
    disagree, the failed job and test, whether a re-run is running; its action the re-run, or
    nothing while one runs, or an update only to a newer release CI passed; since the failed
    attempt's completion. WARNING: the release keeps running."""
    from modules.readers import ci_agreement as CA
    from modules.readers import ci_verdict as CV

    short, runs = commit[:10], list(v.get("runs") or [])
    rerun = red.get("rerun") or None
    passed = [r for r in runs if r.get("status") == "completed"
              and r.get("conclusion") == "success" and r.get("id") != red.get("id")]
    said = []
    for r in sorted(runs, key=CV.run_order):
        if r.get("id") == red.get("id") and r.get("attempt") != red.get("attempt"):
            said.append(_ci_run_said(red))
        said.append(_ci_run_said(r))
    if not any(r.get("id") == red.get("id") for r in runs):
        said.append(_ci_run_said(red))
    n = red.get("number")
    if passed:
        what = (f"The running commit {short}: its CI runs disagree, "
                f"#{passed[-1].get('number')} passed and #{n} failed")
    else:
        what = f"The running commit {short}: its CI run #{n} failed"
    if rerun:
        what += (f", and #{rerun['number']} is being re-run" if rerun.get("same_run") else
                 f", and #{rerun['number']} is running")
    where = CV.failed_words(red)
    tests = red.get("tests") or []
    cause = (f"GitHub's runs for {short}: {'; '.join(said)}. #{n} attempt "
             f"{red.get('attempt') or 1} failed" + (f" at {where}" if where else ""))
    jobs = sum(len(w.get("jobs") or []) for w in red.get("failed_at") or [])
    if tests:
        cause += (": " + "; ".join(t["test"] + (f" in {t['job']}" if jobs > 1 else "")
                                   + (f" ({t['line']})" if t.get("line") else "")
                                   for t in tests)
                  + (f"; and {red['more']} more" if red.get("more") else ""))
    else:
        cause += (f"; which test is not known: {red.get('where_error')}"
                  if red.get("where_error") else "; its jobs annotate no failed test")
    cause += (f". A re-run is running: #{rerun['number']} attempt {rerun['attempt']} "
              f"{_RUN_WORDS.get(rerun.get('status'), rerun.get('status'))}." if rerun else
              ". No re-run is running.")
    if passed:
        cause += (f" #{passed[-1].get('number')} passed this commit, so the release keeps "
                  "running: this is no outage, and new work waits for the red to clear.")
    extra = _ci_said(str(v.get("sentence") or "").partition(_DEPLOY_ORDER)[2])
    if extra:
        cause += f" {extra}"
    link = ({"run_url": red["url"], "run": str(n or "")}
            if str(red.get("url") or "").startswith("https://github.com/") else {})
    newer = _ci_newer_passed(commit, pushed)
    if rerun:
        action = {"label": f"Nothing: a re-run is running (#{rerun['number']}, attempt "
                           f"{rerun['attempt']}); its pass clears this",
                  **({"run_url": rerun["url"], "run": str(rerun["number"])}
                     if str(rerun.get("url") or "").startswith("https://github.com/") else {})}
    elif newer:
        action = _ci_update(newer)
    elif int(red.get("attempt") or 1) <= CA.RERUNS_OFFERED:
        action = dict(link, label=f"Re-run the failed job on GitHub (#{n}): a pass clears "
                                  "this")
    else:
        # "A red may be rerun once" (the operator, 2026-11-03; `ci_agreement.RERUNS_OFFERED`).
        action = dict(link, label=f"The developer fixes it forward: #{n} failed again on its "
                                  f"re-run (attempt {red.get('attempt')}); a newer commit CI "
                                  "passes, deployed, clears this")
    return row(source="ci", kind="verdict", key=short, level="warning", what=what,
               cause=cause, action=action, since=_ts(red.get("completed_at")))


def scheduled_jobs_source(cached=None, now: float = None) -> dict:
    """Each scheduled quality job that failed, or has not succeeded within its period (C2347,
    the operator's rule, 2026-11-03): one WARNING row per workflow, naming its newest scheduled
    run, how it ended and where, and its last success; its action the run's link. The verdict
    is `scheduled_jobs.judge`'s, against the clock at each read of this page."""
    from modules import reader_job
    from modules.readers import ci_verdict as CV
    from modules.readers import scheduled_jobs as SJ

    started = time.time() if now is None else now
    label = "Scheduled quality jobs"
    marked = _not_applicable_source("scheduled_jobs", label)
    if marked:
        return marked
    got = reader_job.read_cached(SJ.NAME) if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000) if now is None else 0
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("scheduled_jobs", label, read_at=started, took_ms=took,
                             reader=SJ.NAME, error=f"not read yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    rows, said = [], []
    for w in v.get("workflows") or []:
        verdict = SJ.judge(w, now=started)
        said.append(f"{w.get('file')}: {verdict['state']}")
        if verdict["state"] == "ok":
            continue
        name, cause = w.get("name") or w.get("file"), f"cron {w.get('cron') or '?'}"
        if verdict["state"] == "unread":
            rows.append(row(source="scheduled_jobs", kind="unread", key=w.get("file"),
                            level="warning", cause=cause,
                            what=f"The scheduled job {name} could not be read: "
                                 f"{verdict['words']}",
                            action={"label": "Read the error: it names the workflow and what "
                                             "GitHub answered", "known": False}))
            continue

        def linked(label, run):
            if run and run.get("html_url"):
                return {"label": label, "run_url": run["html_url"],
                        "run": str(run.get("run_number") or "")}
            return {"label": label}

        if verdict["state"] == "failed":
            where = CV.failed_words({"failed_at": w.get("failed_at")})
            newest = w.get("newest") or {}
            # Acknowledged per failed run (the operator, 2026-11-11), by its id, and only until
            # the workflow's next scheduled run by its cron (`acknowledgements.EXPIRES`): a
            # later failed run is a new event, and a red that persists comes back by itself.
            rows.append(row(source="scheduled_jobs", kind="failed", key=w.get("file"),
                            level="warning", cause=cause,
                            what=(f"The scheduled job {name} failed: {verdict['words']}"
                                  + (f"; failed at {where}" if where else "")),
                            event=str(newest.get("id") or newest.get("run_number") or
                                      newest.get("created_at") or w.get("file")),
                            action=linked("The developer reads where the run failed and fixes "
                                          "forward; a dispatched run checks the fix, but only "
                                          "a scheduled run that succeeds clears this",
                                          w.get("newest"))))
            rows[-1]["ack_placeholder"] = ("Why this can wait until the next scheduled run "
                                           "(recorded with your name)")
        else:
            rows.append(row(source="scheduled_jobs", kind="overdue", key=w.get("file"),
                            level="warning", cause=cause,
                            what=f"The scheduled job {name} is overdue: {verdict['words']}",
                            action=linked("The developer finds why the schedule has not run or "
                                          "passed: GitHub stops scheduling a repository's "
                                          "workflows after 60 days without a commit",
                                          w.get("last_success"))))
    return source_result("scheduled_jobs", label, read_at=started, took_ms=took, rows=rows,
                         value_at=value_at, stale_after_seconds=promise, reader=SJ.NAME,
                         checked=(f"{W.counted(len(v.get('workflows') or []), 'workflow')} with a schedule, "
                                  f"their scheduled runs on main: " + ("; ".join(said) or "none")))


def ci_agreement_source(cached=None, now: float = None) -> dict:
    """The verdicts on one commit (workstream 0, the operator's rule, 2026-11-03; the deploy
    bar, 2026-11-11): one row per commit at most, from `ci_agreement.judge` over the reader's
    stored value.
    * red-after-deploy (WARNING; the operator, 2026-11-11: "severity by impact: it's no
      outage"): the running commit was deployed on the gate's (or the local runner's) green and
      GitHub's CI has since failed it, naming where: stop, rerun once, then fix forward or roll
      back (the Update page's Return to the release before); its notice, the kind "CI disagrees
      with the deployed release", is the reader's (`ci_agreement.notify_reds`);
    * disagree (WARNING): a commit the host does not run, one green and one red;
    * unread (WARNING): the gate's note or the local runner's record for a commit cannot be
      trusted or read."""
    from modules import reader_job
    from modules.readers import ci_agreement as CA
    from modules.readers import ci_verdict as CV

    started = time.time() if now is None else now
    label = "The two CI runners"
    marked = _not_applicable_source("ci_agreement", label)
    if marked:
        return marked
    got = reader_job.read_cached(CA.NAME) if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000) if now is None else 0
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("ci_agreement", label, read_at=started, took_ms=took,
                             reader=CA.NAME, error=f"not read yet: {why}")
    v = good.get("value") or {}
    rows = []
    for r in CA.judge(v):
        short, run = r["sha"][:10], r.get("run") or {}
        where = CV.failed_words({"failed_at": r.get("failed_at")})
        by = r.get("by") or "the local runner"
        state = r.get("gate") if by == "the gate" else r.get("local", "?")
        cause = f"GitHub {r.get('github', '?').lower()}, {by} {state}"
        link = ({"run_url": run["url"], "run": str(run.get("number") or "")}
                if run.get("url") else {})
        if r["kind"] == "red-after-deploy":
            back = r.get("rollback_to")
            rows.append(row(
                source="ci_agreement", kind="red-after-deploy", key=r["sha"], level="warning",
                cause=cause,
                what=(f"GitHub's CI failed {short}, which this host runs (deployed on {by}'s "
                      f"green): run #{run.get('number')}, attempt "
                      f"{run.get('attempt')}" + (f"; failed at {where}" if where else "")),
                action=dict(link, label=(
                    "Stop new work. "
                    + ("The developer reruns GitHub's run once (a green rerun clears this); "
                       if r.get("rerun_left") else "The rerun is spent; ")
                    + (f"if it stays red, fix it forward, or return to {back[:10]} on the "
                       "Update page" if back else
                       "if it stays red, fix it forward or roll back to the release before it "
                       "with scripts/nmas-rollback, then Update")))))
        elif r["kind"] == "disagree":
            pair = "The two CI runners" if by == "the local runner" else "The gate and GitHub's CI"
            words = r.get("gate_words") if by == "the gate" else r.get("local_words")
            rows.append(row(
                source="ci_agreement", kind="disagree", key=r["sha"], level="warning",
                cause=cause,
                what=(f"{pair} disagree on {short}: GitHub "
                      f"{r['github'].lower()} (run #{run.get('number')}), {by} "
                      f"{state}" + (f"; GitHub failed at {where}" if where else "")
                      + (f"; {by}: {words}" if words else "")),
                action=dict(link, label="The developer reads where the red one failed and "
                                        "reruns it once; a newer commit both pass clears this")))
        elif r.get("unread_by") == "the gate":
            rows.append(row(
                source="ci_agreement", kind="unread", key=r["sha"], level="warning",
                cause=f"the gate's note: {r.get('gate')}",
                what=f"The gate's note on {short} is not usable: {r.get('unread_words')}",
                action={"label": "Read why: a note must be a version-1 passed verdict of the "
                                 "commit's own sha and tree", "known": False}))
        else:
            rows.append(row(
                source="ci_agreement", kind="unread", key=r["sha"], level="warning",
                cause=f"the local runner's record: {r.get('local')}",
                what=f"The local CI runner's record of {short} is not usable: {r['local_words']}",
                action={"label": "Read why: the store and its records must be root's alone, "
                                 "for the commit's own tree", "known": False}))
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    notes = v.get("gate_notes") or {}
    said = ("" if notes.get("state") in (None, "fetched") else
            f"; the gate's notes: {notes.get('words') or notes.get('state')}")
    return source_result("ci_agreement", label, read_at=started, took_ms=took, rows=rows,
                         value_at=value_at, stale_after_seconds=promise, reader=CA.NAME,
                         checked=(f"{W.counted(len(v.get('commits') or []), 'commit')} on main with a "
                                  f"GitHub run, each against the gate's verdict and the local "
                                  f"runner's record{said}; {len(rows)} need attention"))


# ---------------------------------------------------------------------------
# Source: reachability, from the reachability READER (C92, 7.2): a device not
# answering over consecutive probes, never one miss.
# ---------------------------------------------------------------------------

def reachability_source(cached=None) -> dict:
    """ONE row listing every device not answering, each with its misses and
    since when: C92 measured genuine outages six to eight devices at once (the
    path from the NMAS, not each device), and nine rows would bury that. The
    claim names the probe (on the host, a TCP connection to port 22)."""
    from modules import reader_job

    started = time.time()
    got = reader_job.read_cached("reachability") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("reachability", "Reachability", read_at=started, took_ms=took,
                             reader="reachability", error=f"not probed yet: {why}")
    v = good.get("value") or {}
    down = sorted((d for d in (v.get("devices") or {}).values() if not d.get("answering")),
                  key=lambda d: d.get("since") or "")
    # A device inside its planned-restart window is restarting as planned (the operator's
    # B3, W2 walk 2026-10-17): said under What was checked, as a drained device's alert is,
    # never a row. Once the window ends with it still down, it is a row naming the window.
    held, planned_why, ended_words, held_for = _planned_down(down)
    down = [d for d in down if (d.get("hostname"), d.get("list")) not in held]
    rows = []
    if down:
        names = [d.get("hostname") or d.get("address") for d in down]
        rows.append(row(
            source="reachability", kind="not-answering", key="not-answering", level="danger",
            what=(f"{names[0]} is not reachable" if len(down) == 1
                  else f"{len(down)} devices are not reachable"),
            devices=names, since=_ts(down[0].get("since")),
            cause="; ".join(f"{d.get('hostname') or d.get('address')} ({d.get('address')}): "
                            f"{d.get('consecutive_misses')} consecutive misses, the threshold is "
                            f"{d.get('threshold')}; {d.get('claim')}"
                            + ended_words.get((d.get("hostname"), d.get("list")), "")
                            for d in down)
                  + (". Several at once is more often the path from Mercury than each device"
                     if len(down) > 1 else ""),
            operands={"probe": "ICMP, then TCP 22"},
            action={"label": "Check the path from Mercury first when several stop together; "
                             "one alone, its own management interface",
                    "known": False}))
    c = v.get("counts") or {}
    return source_result(
        "reachability", "Reachability", read_at=started, took_ms=took, rows=rows,
        value_at=_ts(good.get("value_at")), stale_after_seconds=doc.get("stale_after_seconds"),
        reader="reachability", held=held_for,
        checked=(f"{c.get('answering', 0)} reachable, {c.get('not_answering', 0)} not reachable"
                 + (f", {c.get('missed_last_probe', 0)} missed only the last probe"
                    if c.get("missed_last_probe") else "")
                 + "".join(f"; {w}" for w in held.values())
                 + (f"; {planned_why}" if planned_why else "")))


def _planned_down(down: list, now: float = None) -> tuple:
    """``(held, problem, ended, held_for)`` for the devices not answering: *held* maps
    ``(hostname, list)`` to the words of the planned window each is inside ("edge1 is
    restarting as planned (until T, by X): open its reload on its page"); *ended* maps a
    device whose window ended while it was down to the clause its row adds; *held_for* is each
    hold's `_held` entry (board PS). An unreadable planned record holds nothing, and *problem*
    says so."""
    from modules import restarts as R

    if not down:
        return {}, "", {}, []
    now = time.time() if now is None else now
    try:
        planned, ended = R.planned_rows(), R.ends()
    except RuntimeError as exc:
        return {}, f"{exc}, so no device was held as restarting as planned", {}, []
    held, after, held_for = {}, {}, []
    for d in down:
        key = (d.get("hostname"), d.get("list"))
        got = R.holding(key[0], key[1] or "", now, planned=planned, ended=ended)
        if got:
            held[key] = (got["words"] + (": open its reload on its page"
                                         if got["window"].get("via") == "reload" else
                                         f": {got['window'].get('why', '')}"))
            held_for.append(_held("reachability", got, [key[0]],
                                  f"{key[0]} not reachable", margin=0))
            continue
        # A device the window's operation predicted unreachable (PHASE8_PLAN 20.2), until the
        # window's end plus the settle time; past it, it is raised (overdue) as before.
        got = R.explained_by(key[0], key[1] or "", now, planned=planned, ended=ended)
        if got and got["how"] == "unreachable":
            held[key] = got["words"]
            held_for.append(_held("reachability", got, [key[0]],
                                  f"{key[0]} out of Mercury's reach"))
            continue
        p = R.ended_while_down(key[0], key[1] or "", now, _ts(d.get("since")) or 0,
                               planned=planned, ended=ended)
        if p:
            after[key] = (f"; its planned-restart window (by {p.get('by') or 'an unrecorded '
                          'person'}) ended at {R._iso(R.window_end(p, ended))} and it is still "
                          "not reachable")
    return held, "", after, held_for


def credential_health_source(cached=None) -> dict:
    """P.21: a credential whose exposed expiry is within 30 days (warning), 7 days or past
    (danger), one older than 180 days (warning, naming Rotate), or one whose expiry cannot be
    read: each a row naming where it is renewed and where the new value goes. One expiring
    beyond a year, or with no record of its age, is listed (on Credentials, at 7.6), no row.
    Metadata only: the reader never holds a value."""
    from modules import reader_job

    started = time.time()
    got = reader_job.read_cached("credential-health") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("credential-health", "Credential expiry and age", read_at=started,
                             took_ms=took, reader="credential-health",
                             error=f"not read yet: {why}")
    v = good.get("value") or {}
    rows, waits = [], []
    w = reader_job.waiting(doc)
    for c in v.get("credentials") or []:
        state = c.get("state")
        if state in ("ok", "listed"):
            continue
        if (state == "unknown" and w and c.get(reader_job.NOT_ANSWERING) == w.get("for")
                and w.get("for") in (v.get(reader_job.NOT_ANSWERING) or [])):
            # C2568: its service did not answer, inside its start grace: its own line under
            # What was checked, never a row; past the grace, the row below.
            waits.append({"check": c.get("label") or c.get("id", "?"),
                          "why": reader_job.waiting_words(w)})
            continue
        where = f"Renew it at {c.get('renew_at')}; put the new value in {c.get('put_at')}"
        if c.get("kind") == "age" and state == "warning" and c.get("attended"):
            # C1665: a device rotated by a person only, past its policy's period (or never
            # rotated by Mercury); clears when the reader reads that rotation recorded.
            period = f"{c['attended']}'s {c.get('period_days')}-day period"
            rows.append(row(source="credential-health", kind="age", key=c.get("id", "?"),
                            level="warning",
                            what=(f"{c.get('label')} is {c.get('days')} days old, past "
                                  f"{period}" if c.get("set_at") else
                                  f"{c.get('label')} was never rotated by Mercury"),
                            cause=(f"it is rotated by a person only (its policy names it "
                                   f"attended only), so the timer never rotates it"
                                   + (f"; last set {c.get('set_at')}" if c.get("set_at")
                                      else "")),
                            action={"label": f"{c.get('renew_at')}"}))
        elif c.get("kind") == "age" and state == "warning":
            rows.append(row(source="credential-health", kind="age", key=c.get("id", "?"),
                            level="warning", what=f"{c.get('label')} is {c.get('days')} days old",
                            cause=(f"last set {c.get('set_at')}, past the {MAX_CREDENTIAL_AGE} days "
                                   "a credential is kept"),
                            action={"label": f"{c.get('renew_at')}"}))
        elif state == "unknown":
            # UNKNOWN, never a Warning (C381): a Warning claims a danger the reader has seen.
            rows.append(row(source="credential-health", kind="unread", key=c.get("id", "?"),
                            level="unknown", what=f"{c.get('label')}'s expiry cannot be read",
                            cause=c.get("why") or "no reason recorded",
                            action={"label": f"Read its expiry at {c.get('renew_at')}; the "
                                             "reader asks again every hour"}))
        elif state in ("expired", "danger", "warning"):
            words = ("has EXPIRED" if state == "expired" else
                     f"expires in {c.get('days')} days")
            rows.append(row(source="credential-health", kind="expiry", key=c.get("id", "?"),
                            level="danger" if state in ("expired", "danger") else "warning",
                            what=f"{c.get('label')} {words}",
                            cause=f"it expires {c.get('expires_at')}"
                                  + (f" ({c.get('why')})" if c.get("why") else ""),
                            action={"label": where}))
    counts = {}
    for c in v.get("credentials") or []:
        counts[c.get("state")] = counts.get(c.get("state"), 0) + 1
    listed = [c for c in v.get("credentials") or [] if c.get("state") == "listed"]
    return source_result(
        "credential-health", "Credential expiry and age", read_at=started, took_ms=took,
        rows=rows, value_at=_ts(good.get("value_at")),
        stale_after_seconds=doc.get("stale_after_seconds"), reader="credential-health",
        waiting=waits,
        checked=(f"{W.counted(len(v.get('credentials') or []), 'credential')}: "
                 + ", ".join(f"{n} {s}" for s, n in sorted(counts.items()))
                 # C1314: each listed one by name and why, since "listed" alone names none.
                 + (f"; listed: {'; '.join(_listed_words(c) for c in listed)}" if listed else "")
                 + (f"; not read: {'; '.join(v.get('errors'))}" if v.get("errors") else "")))


def _listed_words(c: dict) -> str:
    """A credential credential health lists but does not judge, by name and why: no expiry
    declared, declared never to expire, or more than a year from its expiry (C1314)."""
    why = c.get("why") or (f"it expires {c.get('expires_at')}, more than a year away"
                           if c.get("expires_at") else "no record says when it was set")
    return f"{c.get('label') or c.get('id') or '?'} ({why})"


#: P.21's signed age (days): a credential with no expiry older than this is a row.
MAX_CREDENTIAL_AGE = 180

_ROLE_FIELD = {"grafana_fleet_dashboard_uid": "Fleet dashboard UID",
               "grafana_device_dashboard_uid": "Device dashboard UID"}
_ROLE_PAGE = {"fleet": "Monitoring shows no fleet dashboard",
              "device": "a device's Monitoring tab shows no panels"}


def dashboard_roles_source(read=None, current=None) -> dict:
    """P.8 step 8c (board E, C): a network's fleet or device dashboard setting naming a
    dashboard its Grafana does not hold. Drawn from what the grafana-dashboards reader
    stored for each Grafana configuration, which asked Grafana LIVE about any UID its listing
    lacked (rule 11), so this page asks nothing. One row per setting's layer and UID, naming
    every network that uses it. A stored check whose setting has since changed is not drawn:
    the row leaves the moment the setting moves, and the reader checks the new UID.

    An unread store is not a row here: the reader's failure is job health's own row
    (`reader:grafana-dashboards`), and two rows about one event say it twice."""
    from modules import integration_groups as IG
    from modules import reader_job
    from modules.list_settings import value

    started = time.time()
    read = read or reader_job.read_cached
    current = current or value
    rows, unread, checked, oldest = [], [], 0, None
    try:
        configs = IG.groups(("grafana",))
    except Exception as exc:                            # noqa: BLE001
        return source_result("dashboards", "Dashboard settings", read_at=started, took_ms=0,
                             error=f"the networks' settings could not be read: {exc}")
    for c in configs:
        got = read(IG.store_name("grafana-dashboards", c["id"]))
        good = ((got.get("doc") or {}).get("last_good") or {}) if got["state"] == "ok" else {}
        if not good:
            unread.append(c["list"] if c["id"] != IG.DEFAULT_GROUP else "Default")
            continue
        v = good.get("value") or {}
        at = _ts(good.get("value_at"))
        oldest = at if oldest is None or (at and at < oldest) else oldest
        url = str(current(c["list"], "grafana_url", "") or "").strip() or "its Grafana"
        found = {}
        for r in v.get("roles") or []:
            if str(current(r["list"], r["setting"], "") or "").strip() != r["uid"]:
                continue                     # the setting moved since the check
            checked += 1
            if r["state"] in ("absent", "unknown"):
                found.setdefault((r["state"], r["from"], r["setting"], r["uid"], r["role"]),
                                 []).append(r)
        for (state, layer, setting, uid, role), rs in sorted(found.items()):
            lists = [r["list"] for r in rs]
            whose = (f"set in {layer}'s settings"
                     + (f", which {W.series([n for n in lists if n != layer])} inherit"
                        if any(n != layer for n in lists) else ""))
            # C617: the v2 place, the Grafana card of the network that sets it.
            where = (f"Settings › Default, the Grafana card ({_ROLE_FIELD[setting]})"
                     if layer == "Default" else
                     f"Settings › {layer}, its own Grafana card "
                     f"({_ROLE_FIELD.get(setting, setting)})")
            key = f"{c['id']}:{layer}:{setting}:{uid}"
            if state == "absent":
                rows.append(row(
                    source="dashboards", kind="missing", key=key, level="warning",
                    what=f"{W.series(lists)}'s {role} dashboard is missing from its Grafana",
                    cause=(f"{setting} names {uid} ({whose}), and {url} answered that it holds "
                           f"no such dashboard (asked {rs[0].get('asked_at') or 'at the read'}). "
                           f"Until it names one Grafana holds, {_ROLE_PAGE[role]} for "
                           f"{W.series(lists)}"),
                    action={"label": f"Choose {W.series(lists)}'s {role} dashboard in {where}"},
                    operands={"setting": setting, "uid": uid, "grafana": url,
                              "networks": ", ".join(lists)},
                    read_at=at))
            else:
                rows.append(row(
                    source="dashboards", kind="unconfirmed", key=key, level="unknown",
                    what=(f"Whether {W.series(lists)}'s {role} dashboard exists is not known"),
                    cause=(f"{setting} names {uid} ({whose}); it is not in {url}'s list, and "
                           f"Grafana could not be asked: {rs[0].get('error') or 'no answer'}"),
                    action={"label": f"Check that {url} answers, or correct {setting} in "
                                     f"{where}"},
                    read_at=at))
    took = int((time.time() - started) * 1000)
    words = f"{W.counted(checked, 'configured dashboard setting')} checked against their Grafana"
    if unread:
        words += (f"; not read yet for {', '.join(unread)} (job health's "
                  "reader:grafana-dashboards row says why)")
    return source_result("dashboards", "Dashboard settings", read_at=started, took_ms=took,
                         rows=rows, value_at=oldest, checked=words)


def netbox_secrets_source(cached=None) -> dict:
    """A credential NetBox holds in a device's stored config context is a live
    exposure in a shared system (the operator, 2026-09-29): one row per device,
    naming the slot kinds and never a value, with the action that can clear it.
    Where NMAS recorded writing the context it may mask it; where it did not,
    it is somebody's data, and the row says to remove it in NetBox."""
    from modules import reader_job

    started = time.time()
    got = reader_job.read_cached("netbox-secrets") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    label = "NetBox stored credentials"
    waits = _waiting_source("netbox-secrets", label, doc, read_at=started, took_ms=took) \
        if got["state"] == "ok" and not good else None
    if waits:
        return waits
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("netbox-secrets", "NetBox stored credentials", read_at=started,
                             took_ms=took, reader="netbox-secrets", error=f"not read yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    if not v.get("configured"):
        return source_result("netbox-secrets", "NetBox stored credentials", read_at=started,
                             took_ms=took, value_at=value_at, stale_after_seconds=promise,
                             reader="netbox-secrets",
                             checked=f"no NetBox configured ({v.get('why') or 'no reason'}): "
                                     "nothing to hold one")
    rows = []
    for d in v.get("devices") or []:
        name = d.get("name") or f"device {d.get('id')}"
        held = ", ".join(d.get("slots") or []) or "a credential"
        comm = d.get("communities") or 0
        cause = (f"NetBox device {d.get('id')} ({name}) holds {held} unmasked in its stored "
                 f"config context" + (f", and {W.counted(comm, 'structured SNMP community value')}"
                                      if comm else "")
                 + ": readable by everyone who can read NetBox")
        if d.get("record_unreadable"):
            cause += (f". Whether Mercury wrote it cannot be told: the modification record is "
                      f"unreadable ({d['record_unreadable']})")
            action = {"label": "Repair data/netbox_modified.json from its preserved "
                               ".corrupt- copy: until it reads, Mercury will not mask NetBox's "
                               "context", "known": False}
        elif d.get("wrote"):
            cause += f". Mercury wrote this context ({d['wrote']}), so it may mask it"
            action = {"label": "Mask it with the import's own masking, read back",
                      "command": f"nmas-netbox-mask-context --device {name} --apply"}
        else:
            cause += ". Mercury has no record of writing it, so it is somebody's data and Mercury "
            cause += "will not change it"
            action = {"label": f"Remove the credential lines from {name}'s config context in "
                               "NetBox by hand"}
        rows.append(row(source="netbox-secrets", kind="held", key=f"netbox:{d.get('id')}", level="danger",
                        what=f"NetBox holds a credential for {name}", devices=[name],
                        cause=cause, operands={"netbox_id": d.get("id")}, action=action))
    return source_result(
        "netbox-secrets", label, read_at=started, took_ms=took,
        rows=rows, value_at=value_at, stale_after_seconds=promise, reader="netbox-secrets",
        waiting=_still_waiting(doc, "its latest read"),
        checked=f"{W.counted(v.get('scanned', 0), 'NetBox device')} scanned, "
                f"{len(v.get('devices') or [])} holding a credential")


def intent_format_source(cached=None, presence=None) -> dict:
    """A device whose committed intent does not round-trip through Mercury's serialiser
    (C1693): Change it in words and bulk intent refuse to patch it, so one row per device,
    naming it and its network, with Normalise on its Intent tab as the action. Read from the
    intent-format reader's stored value (one ls-tree per network per cycle), never per
    request.

    A network with no devices is its own line, "no devices yet", never its rows (an unreadable
    repository included: a fresh Default has none), judged by *presence* (`device.presence`
    when the stored value is the reader's own; a *cached* value given by a caller is read as
    given unless it gives a *presence* too)."""
    from modules import reader_job

    started = time.time()
    label = "Intent formatting"
    got = reader_job.read_cached("intent-format") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("intent-format", label, read_at=started, took_ms=took,
                             reader="intent-format", error=f"not read yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    rows, judged, files, failed, empty = [], 0, 0, [], []
    from modules import device

    judge = presence if presence is not None else (device.presence if cached is None else None)
    for name, net in by_display_name(v.get("lists")):
        why = _no_devices_why(name, judge) if judge else ""
        if why:
            empty.append({"check": name, "mark": NO_DEVICES,
                          "why": f"{why}, so there is no device intent to judge"})
            continue
        if net.get("error"):
            failed.append(f"{name} ({net['error']})")
            continue
        judged += 1
        files += len(net.get("files") or [])
        for host in net.get("hand") or []:
            rows.append(row(
                source="intent-format", kind="hand", key=f"{name}:{host}", level="warning",
                what=f"{host}'s committed intent is hand-formatted, so a patch cannot change it",
                devices=[host], read_at=value_at,
                cause=(f"{host}'s intent file in {name}'s repository at "
                       f"{str(net.get('head', ''))[:8]} does not round-trip through Mercury's "
                       "serialiser (its comments or layout are not Mercury's own), so Change "
                       "it in words and bulk intent refuse it rather than drop them"),
                operands={"network": name, "head": net.get("head", "")},
                action={"label": (f"Normalise the formatting… on {host}'s Configuration tab: the "
                                  "editor proves it changes formatting only, then commit it"),
                        "href": f"/v2/device/{host}?" + urlencode(
                            {"tab": "intent", "normalise": 1, "list": name})}))
    if failed and not judged:
        return source_result("intent-format", label, read_at=started, took_ms=took,
                             error="no network's intent could be read: " + "; ".join(failed))
    for which in failed:
        # One network unreadable is not "nothing hand-formatted" there (C1693): said as a row.
        rows.append(row(
            source="intent-format", kind="unreadable", key=f"unreadable:{which}",
            level="unknown", read_at=value_at,
            what=f"Intent formatting could not be read for {which.split(' (', 1)[0]}",
            cause=(f"{which}. Whether its devices' intent round-trips is unknown until it "
                   "can be read"),
            action={"label": "Find why the repository cannot be read: the cause above names "
                             "what git answered", "known": False}))
    return source_result(
        "intent-format", label, read_at=started, took_ms=took, rows=rows, value_at=value_at,
        stale_after_seconds=promise, reader="intent-format", not_applicable=empty,
        checked=(f"{W.counted(files, 'committed intent document')} in {W.counted(judged, 'network')}, {len(rows)} "
                 "hand-formatted"
                 + (f"; not read: {'; '.join(failed)}" if failed else "")
                 + (f"; {W.counted(len(empty), 'network')} with {NO_DEVICES} (each on its own line)"
                    if empty else "")))


def _n(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


#: Where NetBox writes are turned on, said on a row while they are off (C1344).
NETBOX_WRITES_WHERE = ("NetBox writes are off for every network: the import's confirm turns "
                       "them on with your permission (its box), or Settings › Installation › "
                       "Connections, the NetBox connection card")


def netbox_lag_source(cached=None, writes=None, presence=None) -> dict:
    """A device whose NetBox record holds less than its committed golden (C1344): the
    interfaces, addresses and LLDP cables the import would add, counted by the reader
    (`readers/netbox_lag`) from the committed goldens and NetBox, never per request. One row
    per device, its action the import scoped to it (its NetBox tab's Import into NetBox…);
    it resolves when the import lands, which wakes the reader. With writes off the row says the
    import is off and where it comes on.

    A network with no devices is its own line, "no devices yet", never its rows (C2560: a fresh
    Default, with no repository, raised "Default's goldens could not be compared with NetBox"),
    judged by *presence* as intent formatting judges it (`device.presence` when the stored
    value is the reader's own; a *cached* value given by a caller is read as given unless it
    gives a *presence* too). An unreadable inventory is never "no devices"."""
    from modules import device, reader_job
    from modules.netbox_guard import writes_allowed

    started = time.time()
    label = "NetBox against the committed saved configs"
    got = reader_job.read_cached("netbox-lag") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    waits = _waiting_source("netbox-lag", label, doc, read_at=started, took_ms=took) \
        if got["state"] == "ok" and not good else None
    if waits:
        return waits
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("netbox-lag", label, read_at=started, took_ms=took,
                             reader="netbox-lag", error=f"not read yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    if not v.get("configured"):
        return source_result("netbox-lag", label, read_at=started, took_ms=took,
                             value_at=value_at, stale_after_seconds=promise, reader="netbox-lag",
                             checked=f"no NetBox configured ({v.get('why') or 'no reason'}): "
                                     "nothing to compare")
    off = not (writes_allowed() if writes is None else writes)
    rows, checked, judged, empty = [], 0, 0, []
    judge = presence if presence is not None else (device.presence if cached is None else None)
    for name, net in by_display_name(v.get("networks")):
        why = _no_devices_why(name, judge) if judge else ""
        if why:
            empty.append({"check": name, "mark": NO_DEVICES,
                          "why": f"{why}, so there is no device's saved config to compare with NetBox"})
            continue
        if net.get("error"):
            rows.append(row(source="netbox-lag", kind="unreadable", key=f"{name}:unreadable",
                            level="unknown", what=f"{name}'s saved configs could not be compared with "
                                                  "NetBox",
                            cause=(f"{net['error']}. Whether NetBox holds {name}'s committed "
                                   "configuration is unknown until it can be read"),
                            operands={"network": name},
                            action={"label": "Find why the repository cannot be read: the "
                                             "cause above names what failed", "known": False}))
            continue
        if not net.get("in_netbox"):
            continue
        judged += 1
        checked += int(net.get("checked") or 0)
        for host, lag in sorted((net.get("devices") or {}).items()):
            ni, na, nc, np_ = (len(lag.get(k) or [])
                               for k in ("interfaces", "addresses", "cables", "prefixes"))
            # C1375: a prefix is the network's, counted on the first device holding it, so
            # it is said only where there is one.
            counts = (f"{_n(ni, 'interface', 'interfaces')}, {_n(na, 'address', 'addresses')}, "
                      f"{_n(nc, 'cable', 'cables')}"
                      + (f", {_n(np_, 'prefix', 'prefixes')}" if np_ else "") + " to add")
            shown = [f"{k}: " + ", ".join((lag.get(k) or [])[:5])
                     + (f" and {len(lag[k]) - 5} more" if len(lag.get(k) or []) > 5 else "")
                     for k in ("interfaces", "addresses", "prefixes", "cables") if lag.get(k)]
            cause = ((f"NetBox holds no record of {host}" if lag.get("absent") else
                      f"NetBox's record of {host} (device {lag.get('netbox_id')}) lacks what "
                      "its committed saved config holds")
                     + ": " + "; ".join(shown)
                     + (f". Cables are not counted: {net['lldp_error']}"
                        if net.get("lldp_error") else "")
                     + (f". {NETBOX_WRITES_WHERE}" if off else ""))
            rows.append(row(
                source="netbox-lag", kind="behind", key=f"{name}:{host}", level="warning",
                what=f"NetBox holds less than {host}'s committed configuration: {counts}",
                devices=[host], cause=cause, read_at=value_at,
                operands={"network": name, "interfaces": ni, "addresses": na, "cables": nc,
                          "prefixes": np_,
                          "writes": "off" if off else "on"},
                action={"label": (f"Import into NetBox…: {host}'s NetBox tab previews the "
                                  f"import of {host} alone, then confirm it"
                                  + (" with writes turned on" if off else "")),
                        "href": f"/v2/device/{host}?" + urlencode({"tab": "netbox",
                                                                   "list": name})}))
    return source_result(
        "netbox-lag", label, read_at=started, took_ms=took, rows=rows, value_at=value_at,
        stale_after_seconds=promise, reader="netbox-lag", not_applicable=empty,
        waiting=_still_waiting(doc, "its latest read"),
        checked=(f"{W.counted(checked, 'device')} in {W.counted(judged, 'network')} in NetBox compared with their "
                 f"committed saved configs, {len([r for r in rows if r['kind'] == 'behind'])} "
                 "holding more than NetBox"
                 + (f"; {W.counted(len(empty), 'network')} with {NO_DEVICES} (each on its own line)"
                    if empty else "")))


def netbox_inventory_source(names=None) -> dict:
    """A NetBox-sourced list whose last refresh failed (C1259): its devices are the last good
    read, kept and flagged stale, and before this row that was said only on its network's
    source card. Read from the refresh's recorded outcome (`inventory.last_attempt`, on disk,
    the same in every process), never NetBox per request."""
    from modules import inventory
    from modules.inventory.source_config import is_netbox_sourced

    started = time.time()
    label = "NetBox-sourced networks"
    if names is None:
        try:
            from modules.device import _load_device_lists_config
            names = sorted(n for n, s in ((_load_device_lists_config() or {}).get("lists")
                                          or {}).items()
                           if isinstance(s, str) and not s.endswith(".csv"))
        except Exception as exc:                  # noqa: BLE001 - the source's own row
            return source_result("netbox_inventory", label, read_at=started,
                                 took_ms=int((time.time() - started) * 1000),
                                 error=f"the networks could not be listed: {exc}")
    sourced = [n for n in names if is_netbox_sourced(n)]
    rows = []
    for name in sourced:
        # C2607: the network's devices in the "no login" state, from its last good inventory
        # (on disk, the same in every process); clears when every one resolves a login.
        nl = inventory.no_login(name)
        if nl["devices"]:
            count = len(nl["devices"])
            shown = ", ".join(nl["devices"][:10]) + (f" and {count - 10} more"
                                                     if count > 10 else "")
            rows.append(row(
                source="netbox_inventory", kind="no_login", key=f"{name}:no_login",
                level="warning",
                what=(f"{count} device{'' if count == 1 else 's'} in {name} "
                      f"{'has' if count == 1 else 'have'} no login: add a profile for "
                      f"{', '.join(nl['scopes'])}"),
                cause=(f"NetBox lists {shown}, and no device login, credential list or "
                       "credential profile covers them, so Mercury opens no session to them: "
                       "they are drawn, and read nothing"),
                operands={"network": name, "devices": count, "scopes": nl["scopes"]},
                action={"label": f"Add a credential profile for {', '.join(nl['scopes'])} "
                                 "on Credentials › Profiles"}))
        got = inventory.last_attempt(name)
        if not got or got.get("ok") is True:
            continue
        good = inventory.last_good(name)
        kept = good.get("devices") or []
        filters = got.get("filters") or {}
        filter_words = ", ".join(f"{k}={v}" for k, v in sorted(filters.items()) if v) or \
            "no filter"
        why = got.get("unreadable") and f"its last refresh's record is unreadable: " \
                                         f"{got['unreadable']}" or got.get("error") or \
            "no answer recorded"
        shown = ", ".join(kept[:10]) + (f" and {len(kept) - 10} more" if len(kept) > 10 else "")
        rows.append(row(
            source="netbox_inventory", kind="unreadable", key=name, level="warning",
            what=(f"{name}'s devices could not be read from NetBox: "
                  f"{len(kept)} kept from the last good read"),
            cause=(f"NetBox answered {name}'s filter ({filter_words}) with: {why}. Kept: "
                   f"{shown or 'none'}"),
            since=got.get("at"), read_at=good.get("fetched_at") or None,
            operands={"network": name, "filter": filter_words, "kept": len(kept)},
            action={"label": f"Read NetBox's answer, then fix {name}'s filter on Settings › "
                             f"{name} › Network, or restore what it names in NetBox"}))
    took = int((time.time() - started) * 1000)
    if not sourced:
        return source_result("netbox_inventory", label, read_at=started, took_ms=took,
                             checked="no network takes its devices from NetBox: nothing to "
                                     "read")
    return source_result("netbox_inventory", label, read_at=started, took_ms=took, rows=rows,
                         checked=f"{W.counted(len(sourced), 'NetBox-sourced network')}, each by its last "
                                 "refresh")


def records_source(cached=None) -> dict:
    """Mercury's record stores moved to the records database (Phase 4): a store that no longer
    matches its files, naming the network, both counts and the first differing line; and a
    store on a database that does not answer, since what it records cannot be written. From
    the records-check reader's stored check, never the database per request. Nothing on the
    database: nothing to judge, and it says so."""
    from modules import reader_job, records_db

    started = time.time()
    got = reader_job.read_cached("records-check") if cached is None else cached
    doc = got.get("doc") or {}
    good, attempt = doc.get("last_good") or {}, doc.get("last_attempt") or {}
    took = int((time.time() - started) * 1000)
    label = "Records database stores"
    moved = records_db.stores()
    if not moved:
        return source_result("records", label, read_at=started, took_ms=took,
                             checked="every record store is on its files: nothing to compare")
    if got["state"] != "ok" or (not good and attempt.get("ok") is not False):
        why = got.get("why") if got["state"] != "ok" else "the reader has not run yet"
        return source_result("records", label, read_at=started, took_ms=took,
                             reader="records-check", error=f"not read yet: {why}")
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    rows = []
    if attempt.get("ok") is False:
        rows.append(row(source="records", kind="unreachable", key="database", level="danger",
                        what=f"{', '.join(moved)} cannot be written: the records database does "
                             "not answer",
                        cause=f"{', '.join(moved)} {'is' if len(moved) == 1 else 'are'} on the "
                              f"records database, and its last check could not ask it: "
                              f"{attempt.get('error') or 'no error recorded'}",
                        # C2028: since its reader's first failing read, kept across reads.
                        since=_ts(doc.get("failing_since") or attempt.get("at")),
                        action={"label": "Test the records database on Settings › Installation "
                                         "› Connections: its failing check names why"}))
    value = good.get("value") or {}
    # A value stored before K31 is receipts' alone, its fields at the top.
    per = value.get("stores") or ({"receipts": value} if "check" in value else {})
    checked = []
    for store, got_store in sorted(per.items()):
        check = (got_store or {}).get("check") or {}
        if check.get("words"):
            checked.append(f"{records_db.STORE_WORDS.get(store, store)}: {check['words']}")
        for n in check.get("networks") or []:
            if n.get("ok"):
                continue
            where = n.get("network") or "the installation"
            words = records_db.STORE_WORDS.get(store, store)
            rows.append(row(source="records", kind="mismatch", key=f"{store}:{n.get('network')}",
                            level="danger",
                            what=f"{words} in {where} no longer match their file",
                            cause=f"{where}: file {n.get('file')} lines, table "
                                  f"{n.get('table')}: {n.get('differs')}",
                            read_at=value_at,
                            operands={"store": store, "network": n.get("network"),
                                      "file": n.get("file"), "table": n.get("table")},
                            action={"label": "Read the differing line; if a writer is still on "
                                             f"files, move {words.lower()} back to their files "
                                             "on Settings › Installation › Connections"}))
    return source_result("records", label, read_at=started, took_ms=took, rows=rows,
                         value_at=value_at, stale_after_seconds=promise,
                         reader="records-check",
                         checked="; ".join(checked) or "checked")


# ---------------------------------------------------------------------------
# Source: the scheduled credential rotation (C724)
# ---------------------------------------------------------------------------

def scheduled_rotation_source(found=None) -> dict:
    """The scheduled credential rotation's last run that ran (`scheduled_rotation.runs`): one
    that STOPPED on a failure is a CRITICAL row naming the device and the stage, standing
    until a later run finishes clean or the failed device's rotation is committed after the
    stop (`scheduled_rotation.halted`; the timer starts none while it stands). A file read,
    never a device."""
    from modules.nsot import scheduled_rotation as SR

    started = time.time()
    label = "Scheduled credential rotation"
    got = SR.runs() if found is None else found
    took = int((time.time() - started) * 1000)
    if got["state"] == "unreadable":
        return source_result("scheduled_rotation", label, read_at=started, took_ms=took,
                             error=f"its run record could not be read: {got.get('error')}")
    last = SR.last_decisive(got["rows"])
    if not last:
        return source_result("scheduled_rotation", label, read_at=started, took_ms=took,
                             checked="no scheduled rotation run is recorded")
    rows = []
    # The row is about the stop that halts the timer, which a later run that clears nothing (a
    # nothing-due run, C1168) leaves standing: never the last decisive run's own failure.
    stop = SR.halted(got["rows"])
    ran = last
    if stop:
        last = stop
    f = last.get("failed") or {}
    # C1476's member (4), the operator's question c1476-halt-retired taken as recommended (a):
    # a device retired (or its name passed on) after the stop can no longer be settled, so the
    # row says so and links the run on History, never the page of whichever device holds the
    # name now. When the halt clears is unchanged (C1168).
    from modules.nsot import retire
    gone = bool(stop and f) and retire.of_an_earlier_device(
        f.get("device", ""), last.get("finished") or "", f.get("list") or "")
    if stop and f:
        rows.append(row(
            source="scheduled_rotation", kind="stopped", key=f"run:{last.get('run')}",
            level="danger", devices=[] if gone else [f.get("device", "?")],
            since=_ts(last.get("finished")),
            what=(f"Scheduled credential rotation stopped: {f.get('device', '?')} failed at "
                  f"{f.get('stage', '?')}" + (" and has since left management" if gone else "")),
            cause=(f"Run {last.get('run')} ({last.get('trigger')}, started "
                   f"{last.get('started')}) rotated {W.counted(len(last.get('rotated') or []), 'device')}, "
                   f"then {f.get('device', '?')} in {f.get('list', '?')} ended "
                   f"{str(f.get('state') or '?').replace('_', ' ')} at {f.get('stage', '?')}"
                   + (f" ({f['detail']})" if f.get("detail") else "")
                   + f"; {W.counted(len(last.get('not_reached') or []), 'device')} {W.plural(len(last.get('not_reached') or []), 'was', 'were')} not reached. "
                   "The timer starts no scheduled run while this stands"
                   + (f"; {f.get('device', '?')} has since left management (retired, or its "
                      "onboarding withdrawn), so it cannot be settled: only a clean run "
                      "clears this" if gone else
                      "; this is the timer's second halt with no clean run between, so "
                      "settling the device no longer clears it: only a clean run does"
                      if SR.second_strike(got["rows"]) else
                      "; settling the device clears it")),
            operands={"device": f.get("device", ""), "stage": f.get("stage", ""),
                      "run": last.get("run", ""), **({"left_management": True} if gone else {})},
            action=({"label": "Read the stopped run on History, then run Rotate due devices now "
                              "on Credentials › Profiles: a clean run clears this",
                     "href": "/v2/history?kind=rotation"} if gone else
                    {"label": f"Open {f.get('device', '?')}'s page and read its rotation "
                              "result (a staged credential or an unpersisted rotation is named "
                              "there with its button); settle it, then run Rotate due devices "
                              "now on Credentials › Profiles",
                     "href": f"/v2/device/{f.get('device', '')}"})))
    return source_result("scheduled_rotation", label, read_at=started, took_ms=took, rows=rows,
                         checked=(f"the last run ({ran.get('finished')}): "
                                  f"{str(ran.get('state')).replace('_', ' ')}, "
                                  f"{len(ran.get('rotated') or [])} rotated, "
                                  f"{len(ran.get('skipped') or [])} skipped"))


#: How long a restart's stop of an SDN loop stands as a row when nobody starts it (C2000).
SDN_LOOP_ROW_S = 24 * 3600


def sdn_loop_source(found=None, now: float = None, tripped=None) -> dict:
    """Each network's SDN loop that the app's restart stopped (`loop.stopped_by_restart`,
    C2000): a WARNING row naming the network, the restart's time and the loop's last line,
    standing until the loop is started again or 24 hours pass. And each network whose AUTO
    turned itself off (`modes.trip`, C2011), until a person turns it on again or 24 hours pass.
    Two small file reads per network, never a controller. *found* is ``{network: stop row or
    None}`` and *tripped* ``{network: modes.current's tripped}`` (tests)."""
    from modules.nsot import listref
    from modules.sdn import loop as LP
    from modules.sdn import modes

    started = time.time() if now is None else now
    label = "SDN closed loop"
    try:
        stops = found if found is not None else {n: LP.stopped_by_restart(n)
                                                 for n in listref.names()}
        offs = tripped if tripped is not None else {n: modes.current(n, started)["tripped"]
                                                    for n in stops}
    except Exception as exc:                          # noqa: BLE001 (said as the source's error)
        return source_result("sdn_loop", label, read_at=started, took_ms=0,
                             error=f"the loops' logs could not be read: {type(exc).__name__}")
    rows = []
    for network, stop in sorted(stops.items()):
        at = _ts((stop or {}).get("at"))
        if not stop or at is None or started - at >= SDN_LOOP_ROW_S:
            continue
        rows.append(row(
            source="sdn_loop", kind="restart_stopped", key=f"{network}:{stop.get('at')}",
            level="warning", since=at, clears_at=at + SDN_LOOP_ROW_S,
            what=f"The SDN loop on {network} was stopped by the app's restart",
            # The instants as recorded, ISO UTC: the page draws them in the viewer's zone
            # (`times`, C3290); "<instant> UTC" there read a local time named UTC.
            cause=(f"It was running when the app restarted (its last line at "
                   f"{stop.get('last_at') or 'an unrecorded time'}, the stop recorded at "
                   f"{stop.get('at')}); "
                   "the loop does not start again by itself, so no detection on "
                   f"{network} is found or proposed until a person starts it"),
            operands={"network": network, "stopped_at": stop.get("at") or "",
                      "last_at": stop.get("last_at") or ""},
            action={"label": f"Start the loop on {network}'s SDN › Responses (or leave it "
                             "stopped; this clears 24 hours after the restart)",
                    "href": f"/v2/sdn/responses?list={network}"}))
    stopped = len(rows)
    for network, off in sorted(offs.items()):
        at = _ts((off or {}).get("at"))
        if not off or at is None or started - at >= SDN_LOOP_ROW_S:
            continue
        rows.append(row(
            source="sdn_loop", kind="auto_tripped", key=f"{network}:auto:{off.get('at')}",
            level="warning", since=at, clears_at=at + SDN_LOOP_ROW_S,
            what=f"Mercury turned SDN AUTO off on {network}",
            cause=(f"At {off.get('at')}, because {off.get('why')}. A person confirms each response "
                   "until AUTO is turned on again"),
            operands={"network": network, "turned_off_at": off.get("at") or ""},
            action={"label": f"Read what AUTO did on {network}'s SDN › Responses, then turn AUTO on "
                             "again or leave it off (this clears 24 hours after)",
                    "href": f"/v2/sdn/responses?list={network}"}))
    took = int((time.time() - started) * 1000) if now is None else 0
    return source_result("sdn_loop", label, read_at=started, took_ms=took, rows=rows,
                         checked=f"{W.counted(len(stops), 'network')}' loops: {stopped} stopped by a "
                                 f"restart and {len(rows) - stopped} whose AUTO turned itself "
                                 "off, within 24 hours")


def _sdn_switch_said(network: str, d: dict, named: dict) -> str:
    """The switch a detection *d* on *network* was seen at, as SDN › Responses draws it
    (C2820's survey, item 15; its one namer, `sdn_ops_page.switch_namer`: NetBox's name, else
    the switch's own description), else "switch <its datapath id>"; *named* holds each
    network's namer for the read."""
    from modules import sdn_ops_page

    if network not in named:
        named[network] = sdn_ops_page.switch_namer(network)
    try:
        name = named[network](d)
    except Exception:                                 # noqa: BLE001 (unnamed: its id said)
        name = ""
    return name or f"switch {d.get('dpid_hex') or '?'}"


def _sdn_action_said(action: str) -> str:
    """A catalogue action as a person reads it (C2820's survey, item 15): its label, its first
    letter lowered for the sentence ("drop traffic from the source"), never its key."""
    from modules.sdn import closed_loop

    label = (closed_loop.CATALOGUE.get(action or "") or {}).get("label") or ""
    if not label:
        return "no action" if not action else "an action Mercury does not list"
    return lower_start(label)


def _one_row_per_attack(rows: list, waiting: dict) -> list:
    """*rows* (the incidents awaiting a person, most severe first) with an attack's incidents
    (C2279, PHASE8_PLAN 17.10: one target flooded from several sources, classified once) as
    one row, its first's (the most severe, the longest waiting), DANGER when any member's is,
    its words naming the target, the sources and each incident; cleared once every member is
    answered or dismissed (each member's own row is gone then)."""
    out, first = [], {}
    for x in rows:
        key = (x["operands"].get("network"), x["operands"].get("attack"))
        if not key[1]:
            out.append(x)
            continue
        if key not in first:
            first[key] = dict(x, operands=dict(x["operands"], incidents=[
                x["operands"]["incident"]]))
            out.append(first[key])
            continue
        lead = first[key]
        lead["operands"]["incidents"].append(x["operands"]["incident"])
        if x["level"] == "danger":
            lead["level"] = "danger"
    for lead in first.values():
        network = lead["operands"]["network"]
        att = next(((r.get("incident") or {}).get("attack") or {}
                    for r in (waiting.get(network) or {}).get("rows") or []
                    if r.get("id") == lead["operands"]["incident"]), {})
        ids = lead["operands"]["incidents"]
        if len(ids) < 2:
            continue
        srcs = att.get("sources") or []
        lead["what"] = (f"SDN flood on {att.get('target')} on {network}, from "
                        f"{len(srcs)} source{'' if len(srcs) == 1 else 's'} "
                        f"({', '.join(srcs) or 'none named'}), one attack in {len(ids)} "
                        "incidents, awaits a person")
        # C2820's survey, items 15 and 16: no register number and no incident id in the words;
        # the ids are the row's operands (`incidents`), its record.
        lead["cause"] = (f"One attack on {att.get('target')} ({len(ids)} incidents sending to "
                         "one address, classified once). " + lead["cause"])
        lead["action"] = dict(lead["action"], label=(
            f"Open the attack's first incident on {network}'s SDN › Responses, then preview "
            "and confirm each source's response, or dismiss each with a reason"))
    return out


def sdn_responses_source(found=None, now: float = None, watched=None) -> dict:
    """The SDN incidents awaiting a person (`loop.awaiting`, one response per incident;
    C1999): one row per incident, never one per detection or per switch, naming its network,
    rule, source, how many switches saw it, its severity, its age and the ingress switch its
    response is proposed at; WARNING, DANGER when classified high or critical. It replaces the
    one row per network this source drew before incidents (a count of responses): each
    incident is one attack a person decides on its own, and its row opens that incident.
    Standing until its response is applied or it is dismissed. One small file read per
    network, never a controller. *found* is ``{network: awaiting rows}`` (tests); *now* the
    clock the escalation is judged by (tests).

    **Escalation** (C1999): an incident awaiting a person for the network's
    `sdn_escalate_after_minutes` or longer (15 by default) is escalated: the same row, DANGER
    whatever its classification, its words "unanswered for N minutes", N counted on Mercury's
    clock from the time its response was proposed (the response store's ``at``, never a
    device's). Its second step is the network's team, told once by email or webhook (C2128,
    `sdn.escalation`, the one rule and the notice); the row says who was told and when, or why
    nobody was. A threshold that cannot be read is said on the row, and the row is drawn
    escalated: a threshold not known is never read as not reached. Nothing announces the
    moment an incident crosses it; the SDN reader announces `sdn` at each read (every 30 s),
    and this source is re-read then.

    **Watching** (board S-HR, C2238): each High packet rate incident the loop watches
    (`loop.watching`) is one WARNING row, never escalated (nothing awaits approval), cleared
    when it joins a flood, ends or is dismissed. *watched* is ``{network: watching rows}``
    (tests)."""
    from modules.nsot import listref
    from modules.sdn import escalation as ESC
    from modules.sdn import incidents
    from modules.sdn import loop as LP

    started = time.time()
    clock = started if now is None else now
    label = "SDN responses awaiting a person"
    try:
        waiting = found if found is not None else {
            n: LP.awaiting(n) for n in listref.names()}
        watching = watched if watched is not None else (
            {} if found is not None else {n: LP.watching(n) for n in listref.names()})
    except Exception as exc:                          # noqa: BLE001 (said as the source's error)
        return source_result("sdn_responses", label, read_at=started, took_ms=0,
                             error=f"the responses could not be read: {type(exc).__name__}")
    # A network whose store cannot be read is its own row, never the whole source's error
    # (C2961: one network's unreadable store hid every other network's incidents).
    rows, unread, escalated, named = [], {}, 0, {}
    for network, got in sorted(waiting.items()):
        if got.get("state") == "unreadable":
            unread.setdefault(network, got.get("error"))
            continue
        listed = incidents.order(got.get("rows") or [])
        after, after_why = ESC.threshold(network) if listed else (None, "")
        for r in listed:
            d = r.get("detection") or {}
            inc = r.get("incident") or {}
            sev = incidents.severity(r)
            switches = len(r.get("members") or [d.get("key")])
            title = d.get("title") or d.get("rule") or "SDN detection"
            src = d.get("source") or ""
            where = _sdn_switch_said(network, d, named)
            does = _sdn_action_said(r.get("action"))
            ingress = inc.get("ingress_words") or ("kept before incidents were grouped: "
                                                   f"proposed at {where}, the switch that saw it")
            since = _ts(r.get("at"))
            one = ESC.judged(r, after, clock)
            up, waited = one["up"], one["waited"]
            escalated += up
            mins = f"{waited} minute{'' if waited == 1 else 's'}"
            heard = ESC.told_words(network, r) if up else ""
            if not up:
                escalation = ""
            elif after is None:
                escalation = (f"; escalated, since its escalation threshold is not known "
                              f"({after_why}); {heard}")
            elif waited is None:
                escalation = (f"; escalated, since the time it was proposed is not recorded "
                              f"({r.get('at')!r}); {heard}")
            else:
                escalation = (f"; escalated: unanswered for {mins}, at or past "
                              f"{ESC.threshold_said(network)}, {after} minute"
                              f"{'' if after == 1 else 's'}, whatever its "
                              f"classification; {heard}")
            waits = ("awaits a person" + (f", unanswered for {mins}"
                                          if up and waited is not None else
                                          ", escalated" if up else ""))
            rows.append(row(
                source="sdn_responses", kind="awaiting", key=f"{network}:{r.get('id')}",
                level="danger" if up or sev in ("high", "critical") else "warning",
                since=since, changes_at=None if up else ESC.due(r, after),
                what=(f"{title}{' from ' + src if src else ''} on {network}, seen on "
                      f"{switches} switch{'es' if switches != 1 else ''}, {waits}"),
                # C2820's survey, item 15: the incident's id, the action's key and the
                # switch's datapath id are the record's (operands), the words name them.
                cause=(f"Since {r.get('at')} (last seen "
                       f"{r.get('last_seen') or r.get('at')}): "
                       + (f"severity {sev} by its AI classification" if sev != "unclassified"
                          else "not classified")
                       + f"; proposed: {does}, at {where} ({ingress})"
                       # AUTO decided to act and sent nothing: its own preview failed (C2159)
                       # or its confirm was refused before any request (C2195); said, so the
                       # row names why AUTO left it to a person.
                       + (f"; {r.get('auto_failed')}, so AUTO sent nothing"
                          if r.get("auto_failed") else "")
                       + (f"; no switch shows it since {r.get('inactive_since')}"
                          if r.get("inactive_since") else "")
                       + escalation
                       + ". Nothing is sent to a switch until a person confirms"),
                operands={"network": network, "incident": r.get("id") or "",
                          "rule": d.get("rule") or "", "source": src, "switches": switches,
                          "severity": sev, "since": r.get("at") or "",
                          "inactive": bool(r.get("inactive_since")),
                          "escalated": bool(up), "unanswered_minutes": waited,
                          "escalate_after_minutes": after,
                          "action": r.get("action") or "", "dpid": d.get("dpid_hex") or "",
                          **({"attack": inc["attack"]["key"]}
                             if (inc.get("attack") or {}).get("key") else {})},
                action={"label": (f"Open the incident on {network}'s SDN › Responses: preview "
                                  + (f"{does} at {where}" if r.get("action") else
                                     "a response")
                                  + " and confirm it, or dismiss the incident with a reason"),
                        "href": (f"/v2/sdn/responses?list={network}&incident="
                                 f"{r.get('id')}#sdn-i-{r.get('id')}")}))
    rows = _one_row_per_attack(rows, waiting)
    for network, got in sorted(watching.items()):
        if got.get("state") == "unreadable":
            unread.setdefault(network, got.get("error"))
            continue
        for r in got.get("rows") or []:
            d = r.get("detection") or {}
            m, th = d.get("measurement") or {}, d.get("threshold") or {}
            switches = len(r.get("members") or [d.get("key")])
            src = d.get("source") or ""
            where = _sdn_switch_said(network, d, named) + (
                f" port {d.get('port')}" if d.get("port") is not None else "")
            rows.append(row(
                source="sdn_responses", kind="watching", key=f"{network}:{r.get('id')}",
                level="warning", since=_ts(r.get("at")),
                what=(f"High packet rate{' from ' + src if src else ''} on {network} at {where}"
                      + (f", seen on {switches} switches" if switches != 1 else "")
                      + ": watched, not called a scan or a flood"),
                cause=(f"Since {r.get('at')} (last seen "
                       f"{r.get('last_seen') or r.get('at')}): {m.get('value')} packets a "
                       f"second at or above its threshold, {th.get('value')}, on a switch "
                       "whose flows name no transport ports, so neither a scan nor a flood can "
                       "be told yet. Nothing is proposed and no AI call is made; it joins the "
                       "flood rule's incident if that fires for the same port or source, and "
                       "ends when the rate falls"),
                operands={"network": network, "incident": r.get("id") or "",
                          "rule": d.get("rule") or "", "source": src, "switches": switches,
                          "rate_pps": m.get("value"), "threshold_pps": th.get("value"),
                          "threshold_setting": th.get("setting") or "",
                          "since": r.get("at") or "", "dpid": d.get("dpid_hex") or ""},
                action={"label": (f"Open it on {network}'s SDN › Responses: see whether it "
                                  "joins a flood, or dismiss it with a reason"),
                        "href": (f"/v2/sdn/responses?list={network}&incident="
                                 f"{r.get('id')}#sdn-i-{r.get('id')}")}))
    for network, why in sorted(unread.items()):
        rows.append(row(
            source="sdn_responses", kind="unreadable", key=f"{network}:store",
            level="unknown",
            what=f"{network}'s SDN responses awaiting a person cannot be read",
            cause=(f"{why or 'the response store: unreadable'}; whether an incident on "
                   f"{network} awaits a person, or a high packet rate is watched there, is not "
                   "known, and SDN › Responses cannot draw its incidents"),
            action={"label": (f"Repair {network}'s SDN response store (in the network's "
                              "folder); nothing here can rewrite it"), "known": False},
            operands={"network": network}))
    took = int((time.time() - started) * 1000)
    watched_n = sum(1 for x in rows if x["kind"] == "watching")
    return source_result("sdn_responses", label, read_at=started, took_ms=took, rows=rows,
                         checked=f"{W.counted(len(waiting), 'network')}: "
                                 f"{W.counted(sum(1 for x in rows if x['kind'] == 'awaiting'), 'incident')}"
                                 f" awaiting a person, {escalated} escalated "
                                 "(unanswered past its network's escalation time)"
                                 + (f"; {W.counted(watched_n, 'high packet rate')} watched"
                                    if watched_n else "")
                                 + (f"; unreadable for {', '.join(sorted(unread))}"
                                    if unread else ""))
def controller_deploy_source(found=None, now: float = None, drift=None) -> dict:
    """Each network's controller whose last controller app deploy (P6; board
    controller-app-deploy, artboard I; `modules/controller_deploy_receipts`) ended leaving what it runs
    not known ("unknown": the command was sent and this run's outcome was not read, K7) or not
    back as it was ("rollback failed", "not rolled back"). A refused confirm or an apply that
    failed before the drop-in changed nothing, so the receipt before decides. One small file
    read per network, never a controller. *found* is ``{network: read() answer}`` (tests)."""
    from modules import controller_deploy_receipts as DR
    from modules.nsot import listref

    started = time.time() if now is None else now
    label = "Controller app deploys"
    try:
        reads = found if found is not None else {n: DR.read(n) for n in listref.names()}
    except Exception as exc:                          # noqa: BLE001 (said as the source's error)
        return source_result("controller_deploy", label, read_at=started, took_ms=0,
                             error=f"the receipts could not be read: {type(exc).__name__}")
    rows, unread = [], []
    for network, got in sorted(reads.items()):
        if got.get("state") == "unreadable":
            unread.append(network)
            rows.append(row(
                source="controller_deploy", kind="unreadable", key=f"{network}:receipts",
                level="unknown", what=f"{network}'s controller app deploy receipts cannot be read",
                cause=f"{DR.path_for(network)}: {got.get('error') or 'unreadable'}; Mercury's "
                      "record of each controller's set is not known, so a deploy is refused",
                action={"label": "Repair the receipts file; nothing here can rewrite it",
                        "known": False},
                operands={"network": network}))
            continue
        newest = {}
        for r in got.get("rows") or []:
            if r.get("outcome") in DR.UNCHANGED:
                continue
            newest.setdefault(r.get("controller"), r)
        for ctl, r in sorted(newest.items()):
            outcome = r.get("outcome")
            if outcome not in ("unknown", "rollback failed", "not rolled back"):
                continue
            href = f"/v2/sdn/apps?list={network}&receipt={r.get('id')}"
            common = dict(
                key=f"{network}:{ctl}:{r.get('id')}",
                devices=[ctl], since=_ts(r.get("at")),
                cause=(f"The deploy of {r.get('at')} by {r.get('actor') or 'unknown'} "
                       f"({r.get('change_words') or 'its set'}) ended {outcome}: "
                       f"{r.get('error') or 'no reason recorded'}"),
                operands={"network": network, "controller": ctl, "receipt": r.get("id") or "",
                          "outcome": outcome or ""},
                action={"label": f"Open the receipt on SDN › Apps, then preview a deploy of "
                                 f"the set {ctl} should run",
                        "href": href})
            if outcome == "unknown":
                rows.append(row(source="controller_deploy", kind="outcome_unknown", level="unknown",
                                what=f"{ctl}'s deploy outcome is not known", **common))
            else:
                rows.append(row(source="controller_deploy", kind="not_back", level="danger",
                                what=(f"{ctl} is not back as it was after a controller app "
                                      f"deploy ({outcome})"), **common))
    not_back = len(rows) - len(unread)
    drifts, drift_said = _controller_drift(sorted(reads), drift)
    rows += drifts
    took = int((time.time() - started) * 1000) if now is None else 0
    return source_result("controller_deploy", label, read_at=started, took_ms=took, rows=rows,
                         checked=(f"{W.counted(len(reads), 'network')}' controller deploy receipts: "
                                  f"{W.counted(not_back, 'controller')} not known or not "
                                  "back" + (f"; {len(unread)} unreadable" if unread else "")
                                  + drift_said))


def _controller_drift(networks: list, found=None) -> tuple:
    """Artboard I's drift row (C2766): one WARNING row per controller the controller drift
    reader (`modules/readers/controller_drift.py`) last read differing from Mercury's record,
    naming each line that differs and the action, while that read was judged against the
    record that stands now (a deploy since clears it until the next read). A read that could
    not tell is said under What was checked, never a row and never drawn as matching (the
    controller not answering is the SDN source's own row). *found* is ``{network: stored()}``
    (tests). Returns the rows and the words for What was checked."""
    from modules import controller_deploy_receipts as DR
    from modules.readers import controller_drift as CD

    rows, cannot, read = [], [], 0
    for network in networks:
        got = (found or {}).get(network) if found is not None else CD.stored(network)
        if not got or got.get("state") != "ok":
            if got and got.get("state") == "unreadable":
                cannot.append(f"{network}'s drift read is unreadable ({got.get('why')})")
            continue
        if got.get("why"):
            cannot.append(f"{network}: {got['why']}")
        for name, e in sorted((got.get("controllers") or {}).items()):
            read += 1
            rec = DR.record(network, name)
            if rec.get("state") != "ok" or e.get("request") != CD.request_mark(rec["request"]):
                continue            # a deploy since: the next read judges against it
            if e.get("state") == "unreadable":
                cannot.append(f"{name} on {network} could not be read ({e.get('error')})")
                continue
            if e.get("state") != "drift":
                continue
            lines = list(e.get("rows") or [])
            first = lines[0].split("; Preview the redeploy")[0] if lines else "it differs"
            what = (f"{name} differs from Mercury's record: {first}" if len(lines) == 1 else
                    f"{name} differs from Mercury's record in {len(lines)} ways: {first}, "
                    "and more")
            each = (x.split("; Preview the redeploy")[0] for x in lines)
            rows.append(row(
                source="controller_deploy", kind="drift", key=f"{network}:{name}:drift",
                level="warning", what=what, devices=[name], since=_ts(e.get("since")),
                cause=(f"Read {e.get('at')} from {e.get('read') or 'what systemd holds'}; "
                       f"Mercury's record is the deploy of "
                       f"{e.get('deploy_at') or 'its last receipt'}. "
                       + "What differs: " + "; ".join(each) + "."),
                operands={"network": network, "controller": name,
                          "deploy": e.get("deploy") or ""},
                action={"label": "Preview the redeploy on SDN › Apps",
                        "href": f"/v2/sdn/apps?list={network}&controller={name}"}))
    said = f"; {W.counted(read, 'controller')} read for drift, {len(rows)} differing"
    if cannot:
        said += "; " + "; ".join(cannot)
    return rows, said


def sdn_mitigation_source(found=None, now: float = None) -> dict:
    """Each response whose flows or meter the SDN reader last read missing from their switch
    while their hard timeout has time left (`modules/sdn/reapply.py` `lost`, C2018): a WARNING
    row naming the network, the switch (its DPID and the name it reports), the response (its
    action, source and operation), what is missing and the time left, its action the switch on
    SDN › Flows where Re-apply… is; it clears when the reader reads them installed again, at
    their hard timeout (``clears_at``), or once a newer response in force answers the same
    threat on that switch (C2070: `reapply.answered_by`, by the loop's own test of what holds
    a detection off, `loop.holds` and `loop.covering`; named under What was checked). Each
    committed policy read with part of it missing is a WARNING row too (``policy_lost``, C1913:
    `policy_standing.not_in_force`), its action SDN › Policies, where Put back… is. The
    reader's stored value and the network's flow intent only, never a controller.
    *found* is ``{network: reader_job.read_cached_for's answer}`` (tests)."""
    from modules import reader_job
    from modules.nsot import listref
    from modules.readers import sdn_controllers as R
    from modules.sdn import loop, policy_standing, reapply

    started = time.time() if now is None else now
    label = "SDN responses and policies in force"
    try:
        got = found if found is not None else {
            n: reader_job.read_cached_for(R.READER_NAME, n) for n in listref.names()}
    except Exception as exc:                          # noqa: BLE001 (said as the source's error)
        return source_result("sdn_mitigation", label, read_at=started, took_ms=0,
                             error=f"the SDN reader's stores could not be read: "
                                   f"{type(exc).__name__}")
    rows, read, unreadable, oldest, answered, unjudged = [], 0, [], None, [], []
    for network, cached in sorted(got.items()):
        state = (cached or {}).get("state")
        if state in ("not_applicable", "not_configured"):
            continue
        if state == "unreadable":
            # Its own row, never the whole source's error (C2961: one network's unreadable
            # store hid every other network's lost responses).
            unreadable.append(network)
            # C2130: one store, one cause: the controllers' row about the same store is the
            # one drawn (its cause names this consequence too); this one attaches to it and
            # stands alone only when that row is absent.
            r = row(
                source="sdn_mitigation", kind="unreadable", key=f"{network}:store",
                level="unknown",
                what=f"{network}'s last SDN read cannot be read",
                cause=(f"{cached.get('why') or 'no reason given'}; whether a response on "
                       f"{network} has lost its flows or meter before its hard timeout is not "
                       "known"),
                action={"label": (f"Find why the SDN reader's store for {network} cannot be "
                                  "read: the cause above names what failed"), "known": False},
                operands={"network": network}, attach_to=f"sdn_controllers:{network}:store")
            r["attach_action"] = False
            rows.append(r)
            continue
        good = (((cached or {}).get("doc") or {}).get("last_good") or {})
        if not good:
            continue
        read += 1
        value_at = _ts(good.get("value_at"))
        if value_at is not None:
            oldest = value_at if oldest is None else min(oldest, value_at)
        rows += [_sdn_policy_lost(network, x, good.get("value_at")) for x in
                 policy_standing.not_in_force(good.get("value") or {}, started)]
        judged = None
        for x in reapply.lost(good.get("value") or {}, now=started):
            # C2070: a newer response in force answers the same threat on that switch (its
            # detection fired again and was answered as new, C2005): nothing to re-apply.
            if judged is None:
                judged = loop.holds(network, reapply.as_collected(good.get("value") or {}),
                                    started, cached=cached)
                if judged["state"] != "ok":
                    unjudged.append(f"{network} ({judged['error']})")
            newer = reapply.answered_by(x, judged)
            if newer is not None:
                answered.append(f"{network}'s {x['key']} by {newer['id']}")
                continue
            switch = x["dpid_hex"] + (f" ({x['name']})" if x["name"] else "")
            resp = x["response"]
            as_read = (f"as the SDN reader read it at {good.get('value_at')}"
                       + (f" (its controller {x['connection']} has not answered since; this is "
                          "its last good read)" if x["controller_state"] == "not_answering"
                          else ""))
            rows.append(row(
                source="sdn_mitigation", kind="lost",
                key=f"{network}:{x['connection']}:{x['dpid_hex']}:{x['key']}",
                level="warning", clears_at=x["expires_at"], read_at=value_at,
                what=(f"{x['label']} on {network} is not in force on switch {switch}: "
                      f"{x['missing_words']} missing, {reapply.left_words(x['left'])} left"),
                cause=(f"Operation {x['key']} (installed {x['installed'] or 'at a time not '
                                                                       'recorded'}, answering "
                       f"{(resp.get('detection') or {}).get('words') or 'its detection'}) is "
                       f"recorded as in force on {x['connection']}'s switch {switch} until "
                       f"{_iso(x['expires_at'])}, and the switch does not hold "
                       f"{x['missing_words']}, {as_read}. A switch that restarts or reboots "
                       "drops its flows and meters before their hard timeout, so the threat "
                       "this response answered is not being mitigated"),
                operands={"network": network, "connection": x["connection"],
                          "dpid": x["dpid_hex"], "switch": x["name"], "operation": x["key"],
                          "action": resp.get("action") or "", "missing": x["missing_words"],
                          "expires_at": _iso(x["expires_at"]), "left_s": int(x["left"])},
                action={"label": (f"Re-apply it on {network}'s SDN › Flows, switch "
                                  f"{x['dpid_hex']}: preview putting back exactly what is "
                                  "missing with the time its hard timeout has left, then "
                                  "confirm (or let it expire)"),
                        "href": "/v2/sdn/flows?" + urlencode({"list": network,
                                                             "q": x["dpid_hex"]})}))
    took = int((time.time() - started) * 1000) if now is None else 0
    lost = sum(1 for x in rows if x["kind"] == "lost")
    policies = sum(1 for x in rows if x["kind"] == "policy_lost")
    whose = W.counted(read, "network's", "networks'")
    return source_result("sdn_mitigation", label, read_at=started, took_ms=took, rows=rows,
                         value_at=oldest, reader=R.READER_NAME,
                         checked=(f"{whose} last SDN read: {W.counted(lost, 'response')} "
                                  "with a flow or meter missing before its hard timeout, "
                                  f"{policies} polic{'y' if policies == 1 else 'ies'} with one "
                                  "missing"
                                  + (f"; unreadable for {', '.join(unreadable)}"
                                     if unreadable else "")
                                  + (f"; {len(answered)} more missing and answered by a newer "
                                     f"response in force ({', '.join(answered)})"
                                     if answered else "")
                                  + ("; whether a newer response answers them could not be "
                                     f"read for {', '.join(unjudged)}" if unjudged else "")))


def _sdn_policy_lost(network: str, x: dict, read_at) -> dict:
    """One committed policy not in force on its switch (*x*, `policy_standing.not_in_force`'s)
    as its row (C1913)."""
    switch = f"{x['dpid_hex']}" + (f" ({x['name']})" if x["name"] else "")
    since = (f" (its controller {x['connection']} has not answered since; this is its last good "
             "read)" if x["controller_state"] == "not_answering" else "")
    return row(
        source="sdn_mitigation", kind="policy_lost",
        key=f"{network}:{x['connection']}:{x['dpid_hex']}:policy:{x['id']}",
        level="warning", clears_at=x["expires_at"], read_at=_ts(read_at),
        what=(f"The policy “{x['words'] or x['id']}” on {network} is not in force on switch "
              f"{switch}: {x['missing_words']} missing"),
        cause=(f"Policy {x['id']} is committed on {network}, and the switch does not hold "
               f"{x['missing_words']} of it, as the SDN reader read it at {read_at}{since}. A "
               "switch that restarts drops its flows and meters, so the traffic the policy "
               "names is handled as if there were none"),
        operands={"network": network, "connection": x["connection"], "dpid": x["dpid_hex"],
                  "switch": x["name"], "policy": x["id"], "missing": x["missing_words"]},
        action={"label": (f"Put it back on {network}'s SDN › Policies: preview exactly what is "
                          "missing, then confirm (or withdraw the policy there)"),
                "href": "/v2/sdn/policies?" + urlencode({"list": network})})


#: A link-failure card's latest verify outcome in a row's words (`link_failure.OUTCOMES`);
#: ``rerouted`` is never a row (the link is down and the fabric works around it).
SDN_LINK_STATES = {None: "its reroute not verified yet",
                   "pending": "its reroute being verified (the stored read is from before the "
                              "failure or still lists the link)",
                   "not_rerouted": "its reroute verified as NOT done",
                   "cannot_tell": "whether it was rerouted cannot be told",
                   "no_pairs": "no host pair to verify its reroute by"}


def sdn_links_source(found=None, now: float = None, running=None) -> dict:
    """Each network's open link-failure card (Lab 9 B3, board F; `link_failure.open_rows`,
    C2935) whose reroute is not verified: one row per link, naming the network, both ends (each
    switch by its DPID and the port, as the card's title does), since when it is down, the
    card's mode and its latest verify's words; DANGER when that verify found the reroute not
    done, else WARNING. Its action is the card on SDN › Responses, where Verify the reroute is.
    A card whose latest verify is ``rerouted`` is not a row: the link is down and the fabric
    works around it. It clears when the reroute is verified, when the loop's pass finds the link
    listed and up again (`link_failure.step` closes the card as restored), or when a person
    dismisses the card. A network whose store cannot be read is a row of its own, never
    silence. One small file read per network (the store the loop writes), never a controller.
    *found* is ``{network: open_rows answer}`` (tests). Only the loop's pass closes a card as
    restored, so a network whose loop is stopped says so on its row (C2963): nothing judges the
    card until the loop runs again or a person dismisses it. *running* whether a network's
    loop runs (`loop.status`, as the SDN controllers source reads it)."""
    from modules.nsot import listref
    from modules.sdn import link_failure as LF
    from modules.sdn import loop

    running = running or (lambda n: bool(loop.status(n).get("running")))

    started = time.time() if now is None else now
    label = "SDN link failures"
    try:
        reads = found if found is not None else {n: LF.open_rows(n) for n in listref.names()}
    except Exception as exc:                          # noqa: BLE001 (said as the source's error)
        return source_result("sdn_links", label, read_at=started, took_ms=0,
                             error=f"the link-failure cards could not be read: "
                                   f"{type(exc).__name__}")
    rows, unread, rerouted, cards, named, loop_runs = [], [], 0, 0, {}, {}
    for network, got in sorted(reads.items()):
        if (got or {}).get("state") == "unreadable":
            unread.append(network)
            rows.append(row(
                source="sdn_links", kind="unreadable", key=f"{network}:store",
                level="unknown",
                what=f"{network}'s SDN link-failure cards cannot be read",
                cause=(f"{got.get('error') or LF.STORE_FILE + ': unreadable'}; whether a link "
                       f"on {network} is down with its reroute not verified is not known, and "
                       "SDN › Responses cannot draw its link cards"),
                action={"label": (f"Repair {network}'s {LF.STORE_FILE} (in the network's "
                                  "folder); nothing here can rewrite it"), "known": False},
                operands={"network": network, "store": LF.STORE_FILE}))
            continue
        for r in (got or {}).get("rows") or []:
            cards += 1
            if network not in loop_runs:
                loop_runs[network] = running(network)
            v = r.get("verify") or {}
            outcome = v.get("outcome")
            if outcome == "rerouted":
                rerouted += 1
                continue
            d = r.get("detection") or {}
            link = d.get("link") or {}
            ends = link.get("ends") or []
            def end_named(e, network=network, d=d):
                # Each end's switch by the one namer SDN › Responses' card heading uses (C2962).
                said = _sdn_switch_said(network, dict(d, dpid=None, dpid_hex=e.get("dpid_hex")),
                                        named)
                return "" if said.startswith("switch ") else said
            words = LF.link_words(ends, end_named) if ends else (d.get("dpid_hex") or "a link")
            down_at = link.get("since") or d.get("at") or r.get("at")
            since = _ts(down_at) or _ts(r.get("at"))
            state = SDN_LINK_STATES.get(outcome, f"its reroute's verify answered {outcome!r}")
            mode = ("AUTO: Mercury verifies it at each pass for "
                    f"{LF.VERIFY_WINDOW_S} s, then leaves it to a person"
                    if r.get("mode") == "auto" else "It awaits a person's Verify")
            last = (f"; the latest verify ({v.get('actor') or 'unknown'}, {v.get('at')}): "
                    f"{v.get('words')}" if v else "")
            rows.append(row(
                source="sdn_links", kind="down", key=f"{network}:{r.get('id')}",
                level="danger" if outcome == "not_rerouted" else "warning", since=since,
                what=(f"SDN link {words} on {network} is down since {down_at or '?'}, "
                      f"{state}"),
                cause=(f"Card {r.get('id')}, opened {r.get('at')} ({d.get('connection') or '?'}): "
                       f"{d.get('words') or 'a link the topology held is down'}; {mode}"
                       f"{last}. The hosts the link carried reach each other only if the "
                       "forwarding app rerouted them; Mercury sends nothing for a link down. "
                       "The card closes when the loop's next pass finds the link listed and "
                       "both its ports up"
                       + ("" if loop_runs[network] else
                          f"; the SDN loop is stopped on {network}, so nothing judges the card "
                          "until the loop is started again on SDN › Responses or a person "
                          "dismisses it")),
                operands={"network": network, "card": r.get("id") or "",
                          "connection": d.get("connection") or "",
                          "link": link.get("key") or "", "how": link.get("how") or "",
                          "ends": [LF.end_words(e) for e in ends], "since": down_at or "",
                          "mode": r.get("mode") or "", "outcome": outcome or ""},
                action={"label": (f"Open the link's card on {network}'s SDN › Responses and "
                                  "press Verify the reroute, or dismiss it with a reason"),
                        "href": ("/v2/sdn/responses?" + urlencode({"list": network})
                                 + f"#sdn-l-{r.get('id')}")}))
    took = int((time.time() - started) * 1000) if now is None else 0
    down = sum(1 for x in rows if x["kind"] == "down")
    return source_result("sdn_links", label, read_at=started, took_ms=took, rows=rows,
                         checked=(f"{W.counted(len(reads), 'network')}' link-failure cards: {cards} open, "
                                  f"{down} down with the reroute not verified, {rerouted} "
                                  "down and verified rerouted (working, so not a row)"
                                  + (f"; unreadable for {', '.join(unread)}" if unread
                                     else "")))


#: How many switches a row names before it counts the rest.
SDN_SWITCHES_NAMED = 5


def sdn_switches_source(found=None, now: float = None) -> dict:
    """Each network with switches that should be at an SDN controller that answers and are not
    (C2766): one WARNING row per network naming them, since when, and the controller each left;
    its action the switches' rows on SDN › Switches. It clears when a read finds each listed.

    SDN › Switches drew such a switch "Configured, not connected" and nothing told a person who
    was not looking. Which switches count, and how long one may be away first, are
    `sdn_switches_page.missing`'s. A controller that does not answer is
    `sdn_controllers_source`'s row, never one row per switch behind it. A network whose
    committed export cannot be read is a row of its own, since what should be there is then not
    known. Stored reads only. *found* is ``{network: missing's answer}`` (tests)."""
    from modules import restarts, sdn_switches_page
    from modules.nsot import listref
    from modules.readers import sdn_controllers as R

    started = time.time() if now is None else now
    label = "SDN switches"
    try:
        if found is None:
            planned = restarts.planned_rows()
            found = {n: sdn_switches_page.missing(n, planned) for n in listref.names()}
    except Exception as exc:                          # noqa: BLE001 (said as the source's error)
        return source_result("sdn_switches", label, read_at=started, took_ms=0,
                             error=f"the switches that should be at a controller could not be "
                                   f"worked out: {type(exc).__name__}")
    rows, oldest, waiting, read_n = [], None, [], 0
    for network, got in sorted(found.items()):
        at = _ts(got.get("at"))
        if at is None:
            continue                                  # no controller set, read or answering
        read_n += 1
        oldest = at if oldest is None else min(oldest, at)
        waiting += [f"{n} on {network}" for n in got.get("waiting") or []]
        if got.get("error"):
            rows.append(row(
                source="sdn_switches", kind="unreadable", key=f"{network}:export",
                level="unknown",
                what=f"Which switches {network}'s SDN controller should have is not known",
                cause=f"its committed NSOT export could not be read: {got['error']}",
                action={"label": (f"Open SDN › Switches on {network}: its export card says why "
                                  "and exports it again"),
                        "href": "/v2/sdn/switches?" + urlencode({"list": network})},
                operands={"network": network}))
        away = got.get("rows") or []
        if not away:
            continue
        names = [r["name"] for r in away]
        said = ", ".join(names[:SDN_SWITCHES_NAMED]) + (
            f" and {len(names) - SDN_SWITCHES_NAMED} more" if len(names) > SDN_SWITCHES_NAMED
            else "")
        each = "; ".join(
            f"{r['name']} (datapath id {r['dpid']}): "
            + (f"{r['controller']} last listed it at {r['last_listed'] or 'a time not recorded'}"
               if r["controller"] else
               f"configured by Mercury at {r['since'] or 'a time not recorded'}, and no "
               "controller has listed it since")
            for r in away[:SDN_SWITCHES_NAMED])
        one = len(away) == 1
        rows.append(row(
            source="sdn_switches", kind="not_connected", key=network, level="warning",
            since=min((t for t in (_ts(r["since"]) for r in away) if t is not None),
                      default=None),
            read_at=at,
            what=(f"{said} on {network} is not connected to its SDN controller" if one else
                  f"{len(away)} switches on {network} are not connected to their SDN "
                  f"controller: {said}"),
            cause=(f"As the SDN reader read {network} at {got['at']}: {each}. While a switch is "
                   "away its flows are not read: the closed loop finds no threat on it, and no "
                   "response or policy reaches it"),
            operands={"network": network, "switches": names,
                      "dpids": [r["dpid"] for r in away]},
            action={"label": (f"Check that {said} {'is' if one else 'are'} up and "
                              f"reach{'es' if one else ''} the controller: "
                              f"{'its row' if one else 'their rows'} on SDN › Switches "
                              f"{'says' if one else 'say'} what NetBox gives, and Configure "
                              "from NetBox… sends it again"),
                    "href": "/v2/sdn/switches?" + urlencode({"list": network})}))
    took = int((time.time() - started) * 1000) if now is None else 0
    return source_result("sdn_switches", label, read_at=started, took_ms=took, rows=rows,
                         value_at=oldest, reader=R.READER_NAME,
                         checked=(f"the switches NetBox marks for OpenFlow on "
                                  f"{W.counted(read_n, 'network')} with a controller answering"
                                  + (f"; away for less than the time one takes to come back, or "
                                     f"in a planned restart: {', '.join(waiting)}" if waiting
                                     else "")))


#: How long a switch's flows name no transport port, while the loop runs, before it is a row
#: (C1995): one with no traffic for a moment, or just started, is not.
SCAN_BLIND_SECONDS = 600


def _scan_blind(network: str, controllers: list, now: float, read_at, *, running: bool) -> list:
    """The row of a network whose loop is *running* while some switches cannot show it a port
    scan (C1995): one, naming how many and the longest-standing, or none. With the loop stopped
    nothing is being detected, so it is no row; SDN › Responses draws it either way."""
    if not running:
        return []
    blind = sorted(((t, s.get("name") or s.get("dpid_hex") or "a switch not named")
                    for c in controllers if c.get("state") != "not_answering"
                    for s in c.get("switches") or []
                    for t in [_ts(s.get("blind_since"))]
                    if t is not None and now - t >= SCAN_BLIND_SECONDS))
    if not blind:
        return []
    total = sum(len(c.get("switches") or []) for c in controllers)
    names = ", ".join(n for _t, n in blind[:5]) + (
        f" and {len(blind) - 5} more" if len(blind) > 5 else "")
    return [row(
        source="sdn_controllers", kind="scan_blind", key=f"{network}:scan", level="warning",
        since=blind[0][0], read_at=read_at,
        what=(f"The SDN loop on {network} cannot see a port scan on {len(blind)} of {total} "
              f"switch{'es' if total != 1 else ''}"),
        cause=(f"The flows on {names} have named no transport port for "
               f"{SCAN_BLIND_SECONDS // 60} minutes or more, so a scan there is only a High "
               "packet rate, at lower confidence"),
        operands={"network": network, "switches": [n for _t, n in blind], "of": total},
        action={"label": ("Open SDN › Responses, What each switch shows: press Watch its "
                          "ports… on a High packet rate row to tell a scan apart, or run an "
                          "app whose flows name ports"),
                "href": "/v2/sdn/responses?" + urlencode({"list": network})})]


def _restarting(network: str, controllers: list, planned: list, now: float) -> dict:
    """``{connection: host}`` for each of *network*'s controller connections one of whose hosts
    (the reader's ``hosts``) a planned restart window covers at *now* (`restarts.planned_for`):
    a deploy restarting it, so its silence and its apps' are waited out (C2766)."""
    from modules import restarts

    out = {}
    for c in controllers:
        for host in c.get("hosts") or []:
            if restarts.planned_for(host, now, planned, network):
                out[c.get("name")] = host
                break
    return out


def _apps_failing(network: str, controllers: list, read_at, now: float,
                  restarting: dict = None) -> list:
    """The row of a network with a controller app failing its ``/health`` (C2766): one, naming
    each app, its controller, what its /health said and since when, or none. Failing is an
    answer whose own ``ok`` is false (the app's problems) or no answer (not loaded, or not
    answering in its bound), for longer than the post-check's bound (`post_check.bound`, the
    time a deploy gives an app to come back), so an app a deploy is starting is no row. An
    unreadable read (a registry that cannot say where its /health is) is not a failing app:
    SDN › Apps says it. A controller not answering is its own row's: its apps are not read. A
    connection whose host is inside a planned restart window (*restarting*, `_restarting`) is
    waited out: a deploy is restarting its apps."""
    from modules.apps import post_check

    hold = post_check.bound()["seconds"]
    failing = []
    for c in controllers:
        if c.get("state") == "not_answering" or c.get("name") in (restarting or {}):
            continue
        for ctl, apps in sorted((c.get("apps") or {}).items()):
            for app, h in sorted(apps.items()):
                since = _ts(h.get("since"))
                if h.get("ok") or h.get("state") not in (post_check.ANSWERED,
                                                         post_check.NO_ANSWER):
                    continue
                if since is None or now - since < hold:
                    continue
                failing.append((since, ctl, app, h))
    if not failing:
        return []
    failing.sort(key=lambda f: f[0])
    each = "; ".join(
        f"{app} on {ctl}: {'no answer' if h['state'] == post_check.NO_ANSWER else 'not OK'}"
        f" ({h.get('error') or 'no reason given'}), since {h.get('since')}, read {h.get('at')}"
        for _s, ctl, app, h in failing)
    _s, ctl, app, _h = failing[0]
    names = ", ".join(f"{a} on {c}" for _t, c, a, _x in failing)
    query = {"list": network, "controller": ctl}
    if len(failing) == 1:
        query["app"] = app
    return [row(
        source="sdn_controllers", kind="app_failing", key=f"{network}:apps", level="danger",
        since=failing[0][0], read_at=read_at, devices=sorted({c for _t, c, _a, _x in failing}),
        what=(f"Controller app {app} on {ctl} ({network}) is failing its /health"
              if len(failing) == 1 else
              f"{len(failing)} controller apps on {network} are failing their /health "
              f"({names})"),
        cause=(f"As the SDN reader read each app Mercury deployed: {each}. An app failing its "
               "/health may not be serving its switches: the flows it should install may not "
               f"be there. Counted after {hold} s, the time a deploy gives an app to come back"),
        operands={"network": network, "apps": [a for _t, _c, a, _x in failing],
                  "controllers": [c for _t, c, _a, _x in failing],
                  "states": [x["state"] for _t, _c, _a, x in failing]},
        action={"label": (f"Open {ctl} on SDN › Apps: read what the app's /health says, then "
                          "roll its set back or deploy a version that fixes it"),
                "href": "/v2/sdn/apps?" + urlencode(query)})]


def _clock_skew(network: str, controllers: list, read_at) -> list:
    """The row of a network with a controller whose host's clock is not Mercury's (C2982): one,
    naming each, or none. A controller not answering is its own row's: its clock is old."""
    from modules.sdn import host_clock as H

    off = [c for c in controllers
           if c.get("state") != "not_answering" and H.skewed(c.get("clock"))]
    if not off:
        return []
    each = "; ".join(f"{c.get('name')}'s host is {H.words(c['clock'])}" for c in off)
    names = ", ".join(str(c.get("name")) for c in off)
    return [row(
        source="sdn_controllers", kind="clock_skew", key=f"{network}:clock", level="warning",
        since=min((t for t in (_ts(c["clock"].get("since")) for c in off) if t is not None),
                  default=None), read_at=read_at,
        what=(f"The clock of SDN controller {names} on {network} is "
              f"{H.words(off[0]['clock'])}" if len(off) == 1 else
              f"The clocks of {len(off)} SDN controllers on {network} are not Mercury's "
              f"({names})"),
        cause=f"By the time its own answers carry, {each}. {H.OWN_NTP_WORDS[off[0]['clock'].get('own_ntp') or '']}",
        operands={"network": network, "controllers": [c.get("name") for c in off],
                  "offsets_s": [c["clock"]["offset_s"] for c in off]},
        action={"label": ("Set the clock of the host that is wrong through its NTP service; a "
                          "controller host managed in Mercury shows its NTP state on Show "
                          "commands, timedatectl status --no-pager"),
                "href": "/v2/sdn?" + urlencode({"list": network})})]


def sdn_controllers_source(found=None, now: float = None, running=None,
                           planned=None) -> dict:
    """Each network whose SDN controller does not answer the SDN reader (C1869's row, carried
    into C1999): one DANGER row per network, naming each controller not answering (its name,
    driver and URL), the failure, since when and how many reads in a row, and the last good
    read its switches are drawn from; its action the controller, then SDN › Controllers and
    the network's Settings. It clears when the reader's next read finds each one answering.

    **Why a row of its own.** A controller that does not answer is not a failed read: the SDN
    reader stores the network's read as good, with that connection ``not_answering``
    (`readers/sdn_controllers.py` `_carried`, reader_job's rule 3 per connection), so job
    health's reader row stays ok and said nothing; only SDN › Controllers showed it. A read
    that fails whole (the network's connection list unreadable) IS job health's row (the
    reader's ``failing`` state, `reader_job.health_rows`), so it is not drawn here again.

    Only a network with an SDN controller set is in scope: a network with none has no store
    (``not_configured``) and no row. A driver not built is a configuration, said on SDN ›
    Controllers, never a row here. The reader's stored value only, never a controller.
    *found* is ``{network: reader_job.read_cached_for's answer}`` (tests), *running* whether a
    network's loop runs (`loop.status`). A loop running where switches cannot show a port scan
    is a row too (`_scan_blind`, C1995), and so is a controller host whose clock is not
    Mercury's (`_clock_skew`, C2982), and a controller app failing its /health (`_apps_failing`,
    C2766).

    **A controller not answering inside its host's planned restart window** (a controller app
    deploy declares one on the host, `deploy_op._declare`) is waiting, never a row: it is named
    under What was checked, and it is a row again once the window ends with it still not
    answering, its since kept. The reader names the hosts answering on each connection (``hosts``,
    for each controller a deploy is recorded for); *planned* is `restarts.planned_rows`'s
    answer (tests). A record that cannot be read counts nothing as waiting, said."""
    from modules import reader_job, restarts
    from modules.nsot import listref
    from modules.readers import sdn_controllers as R
    from modules.sdn import loop

    started = time.time() if now is None else now
    label = "SDN controllers"
    running = running or (lambda n: bool(loop.status(n).get("running")))
    try:
        got = found if found is not None else {
            n: reader_job.read_cached_for(R.READER_NAME, n) for n in listref.names()}
    except Exception as exc:                          # noqa: BLE001 (said as the source's error)
        return source_result("sdn_controllers", label, read_at=started, took_ms=0,
                             error=f"the SDN reader's stores could not be read: "
                                   f"{type(exc).__name__}")
    planned_error = ""
    if planned is None:
        try:
            planned = restarts.planned_rows()
        except Exception as exc:                      # noqa: BLE001 (said under What was checked)
            # Read as nothing planned, so a controller not answering is still its row: hiding
            # it on a record nobody can read would be the wrong way round.
            planned, planned_error = [], f"{type(exc).__name__}: {exc}"[:200]
    rows, unreadable, never, oldest, counted, down_n = [], [], [], None, 0, 0
    waiting = []
    for network, cached in sorted(got.items()):
        state = (cached or {}).get("state")
        if state in ("not_applicable", "not_configured"):
            continue
        if state == "unreadable":
            # Its own row, never the whole source's error (C2961: one network's unreadable
            # store hid every other network's controller rows).
            unreadable.append(network)
            rows.append(row(
                source="sdn_controllers", kind="unreadable", key=f"{network}:store",
                level="unknown",
                what=f"{network}'s last SDN read cannot be read",
                cause=(f"{cached.get('why') or 'no reason given'}; whether {network}'s SDN "
                       "controller answers is not known, nor whether a response on "
                       f"{network} has lost its flows or meter before its hard timeout"),
                action={"label": (f"Find why the SDN reader's store for {network} cannot be "
                                  "read: the cause above names what failed"), "known": False},
                operands={"network": network}))
            continue
        good = (((cached or {}).get("doc") or {}).get("last_good") or {})
        if not good:
            never.append(network)
            continue
        value_at = _ts(good.get("value_at"))
        if value_at is not None:
            oldest = value_at if oldest is None else min(oldest, value_at)
        controllers = (good.get("value") or {}).get("controllers") or []
        counted += len(controllers)
        rows += _scan_blind(network, controllers, started, value_at,
                            running=running(network))
        rows += _clock_skew(network, controllers, value_at)
        restarting = _restarting(network, controllers, planned, started)
        rows += _apps_failing(network, controllers, value_at, started, restarting)
        down = [c for c in controllers if c.get("state") == "not_answering"]
        waiting += [f"{c.get('name')} on {network} ({restarting[c.get('name')]}'s window)"
                    for c in down if c.get("name") in restarting]
        down = [c for c in down if c.get("name") not in restarting]
        if not down:
            continue
        down_n += len(down)
        since = min((t for t in (_ts(c.get("failing_since")) for c in down) if t is not None),
                    default=None)
        names = ", ".join(str(c.get("name")) for c in down)
        each = "; ".join(
            f"{c.get('name')} ({c.get('label') or c.get('kind') or 'driver not recorded'}, "
            f"{c.get('url') or 'no URL recorded'}): {c.get('error') or 'no answer'}, not "
            f"answering since {c.get('failing_since') or 'a time not recorded'} "
            f"({c.get('failures') or 1} read{'' if (c.get('failures') or 1) == 1 else 's'} in "
            f"a row), its switches as last read at {c.get('last_good_at') or 'no time: never'}"
            for c in down)
        first = down[0]
        rows.append(row(
            source="sdn_controllers", kind="not_answering", key=network, level="danger",
            since=since, read_at=value_at,
            what=(f"SDN controller {first.get('name')} on {network} is not answering "
                  f"({first.get('url') or 'no URL recorded'})" if len(down) == 1 else
                  f"{len(down)} SDN controllers on {network} are not answering ({names})"),
            cause=(f"As the SDN reader read {network} at {good.get('value_at')}: {each}. "
                   "While a controller does not answer, the switches behind it are not read: "
                   "the closed loop finds no threat on them, no response reaches them, and SDN "
                   "› Controllers and Flows draw them as last read"),
            operands={"network": network, "controllers": [c.get("name") for c in down],
                      "urls": [c.get("url") or "" for c in down],
                      "errors": [c.get("error") or "" for c in down],
                      "since": _iso(since) or "",
                      "failures": max(int(c.get("failures") or 1) for c in down)},
            action={"label": (f"Check {names} answer{'s' if len(down) == 1 else ''} at "
                              f"{', '.join(c.get('url') or '?' for c in down)}, then read the "
                              f"error on {network}'s SDN › Controllers; if the controller "
                              f"moved, correct its connection in {network}'s Settings, "
                              "Integrations tab"),
                    "href": "/v2/sdn?" + urlencode({"list": network})}))
    took = int((time.time() - started) * 1000) if now is None else 0
    return source_result("sdn_controllers", label, read_at=started, took_ms=took, rows=rows,
                         value_at=oldest, reader=R.READER_NAME,
                         checked=(f"{W.counted(counted, 'SDN controller')} in the last read of each "
                                  f"network with one set: {down_n} not answering"
                                  + (f"; not read yet on {', '.join(never)} (job health's "
                                     "reader row says why)" if never else "")
                                  + (f"; unreadable for {', '.join(unreadable)}"
                                     if unreadable else "")
                                  + (f"; not answering inside a planned restart, waiting: "
                                     f"{', '.join(waiting)}" if waiting else "")
                                  + (f"; the planned-restart record could not be read "
                                     f"({planned_error}), so no controller was counted as "
                                     "waiting" if planned_error else "")))


def controller_python_source(found=None, now: float = None) -> dict:
    """Each network whose controller Python is now recorded as another minor version than the
    one before it (the operator, 2026-11-07: a provisional value replaced by a measured one
    that differs): ONE row per network, naming both values and their sources, when it
    changed, and the action, re-checking the network's apps against the version now recorded.
    `mercury app check --network` targets the network's record, so every app checked before
    the change was checked against the old version. It resolves when the network's apps are
    re-checked against the new version (`controller_runtime.record_recheck`, which the check
    of its registered apps calls) or a person acknowledges the change (its event is the
    change's id, so a later change raises it again). The same minor replacing a value records
    no change and raises no row. One file read per network, never a host.
    *found* is ``{network: controller_runtime.read's answer}`` (tests)."""
    from modules.nsot import listref
    from modules.sdn import controller_runtime as CR

    started = time.time() if now is None else now
    label = "SDN controllers: their Python"
    try:
        got = found if found is not None else {n: CR.read(n) for n in listref.names()}
    except Exception as exc:                          # noqa: BLE001 (said as the source's error)
        return source_result("controller_python", label, read_at=started, took_ms=0,
                             error=f"the networks' controller records could not be read: "
                                   f"{type(exc).__name__}")
    unreadable = [f"{n} ({g.get('error') or 'no reason given'})" for n, g in sorted(got.items())
                  if g.get("state") == "unreadable"]
    if unreadable:
        return source_result("controller_python", label, read_at=started, took_ms=0,
                             error=("the controller Python record could not be read for "
                                    + ", ".join(unreadable)))
    rows, recorded = [], 0
    for network, g in sorted(got.items()):
        if g.get("state") in ("measured", "provisional"):
            recorded += 1
        change = CR.unresolved_change(g)
        if change is None:
            continue
        old, new = change.get("from") or {}, change.get("to") or {}
        rows.append(row(
            source="controller_python", kind="changed", key=network, level="warning",
            since=_ts(change.get("at")), event=change.get("id"),
            what=(f"{network}'s controller Python is now {new.get('version')}, not "
                  f"{old.get('version')}: its apps were checked against "
                  f"{old.get('version')}"),
            cause=(f"Before: Python {old.get('version')}, {CR.source_words(old)}. Now: Python "
                   f"{new.get('version')}, {CR.source_words(new)}, recorded "
                   f"{change.get('at')}. `mercury app check --network {network}` checks "
                   "against the version recorded, so an app checked before this was checked "
                   "against the wrong version"),
            operands={"network": network, "from": old.get("version") or "",
                      "to": new.get("version") or "", "change": change.get("id") or "",
                      "from_provisional": bool(old.get("provisional")),
                      "to_provisional": bool(new.get("provisional"))},
            action={"label": (f"Re-check each of {network}'s apps against Python "
                              f"{new.get('version')} (`mercury app check <folder> --network "
                              f"{network}`), then acknowledge with what the checks found"),
                    "href": "/v2/sdn?" + urlencode({"list": network})}))
    took = int((time.time() - started) * 1000) if now is None else 0
    return source_result("controller_python", label, read_at=started, took_ms=took, rows=rows,
                         checked=(f"{W.counted(recorded, 'network')} with a controller Python recorded: "
                                  f"{len(rows)} changed since their apps were checked"))


# ---------------------------------------------------------------------------
# Source: history committed and not on its remote (C223)
# ---------------------------------------------------------------------------

_PUSHED_LEVEL = {"behind": "info", "behind_unfetched": "info", "not_on_remote": "warning"}

#: How long the host may run behind the pushed tip before that is itself
#: something wrong: 2.5x the slowest push-to-deploy wait measured on the host
#: (115 deploys to 2026-10-01: median 0.1 h, 90th percentile 0.2 h, slowest 8.0 h).
BEHIND_TOO_LONG_S = 20 * 3600


def pushed_level(v: dict, now: float = None) -> tuple:
    """``(level, why)`` for the app-pushed row. An update being available is
    INFORMATION, and makes no row (``"info"``: said on About and the Update
    page); it is a WARNING only when something is actually wrong: CI
    failed for the release, the tip could not be fetched, the host has run
    behind for longer than BEHIND_TOO_LONG_S, or the running commit is not on
    the remote at all. *why* names the reason ("" for information)."""
    now = time.time() if now is None else now
    state = v.get("state")
    if state == "not_on_remote":
        return "warning", "the running commit is not on the remote"
    ci = v.get("ci") or {}
    if ci.get("tip") == v.get("tip") and ci.get("state") in ("failed", "cancelled"):
        return "warning", f"CI {ci['state']} for {str(v.get('tip') or '')[:7]}"
    if state == "behind_unfetched" and v.get("fetch_error"):
        return "warning", f"the new release could not be fetched: {v['fetch_error']}"
    since = _ts(v.get("behind_since"))
    # Behind by documents alone is not behind (C1112): nothing the host runs would change.
    if (since is not None and now - since > BEHIND_TOO_LONG_S
            and v.get("host_runs_changes") is not False):
        return "warning", (f"the host has run behind for {int((now - since) // 3600)} h, longer "
                           f"than the {BEHIND_TOO_LONG_S // 3600} h a release here has ever "
                           "waited (2.5x the slowest of 115 measured)")
    return "info", ""


#: An update that was asked for and did not happen (update_op's outcomes).
_UPDATE_NOT_DONE = ("refused", "rolled_back", "rollback_failed", "failed")


def release_level(v: dict, last: dict = None, now: float = None) -> tuple:
    """``(level, why)`` for the release: pushed_level, raised when the last
    update asked FROM this commit did not happen (a failed rollback is danger).
    The ONE decision the Needs attention row and the top bar's "Update
    available" both read, so the quiet indicator turns into the row exactly
    when the row appears, and never shows beside it."""
    level, why = pushed_level(v, now)
    if last is None:
        from modules import update_op
        last = update_op.outcome().get("value") or {}
    if last.get("outcome") in _UPDATE_NOT_DONE and last.get("from") == v.get("running"):
        level = "danger" if last["outcome"] == "rollback_failed" else "warning"
    return level, why


def update_available(v: dict, last: dict = None, now: float = None):
    """The top bar's quiet "Update available" (the operator, 2026-10-02: an
    update is news, not a problem, and should be noticeable): a dict when
    origin/main is ahead, CI PASSED for its tip, and nothing makes it a Needs
    attention row; None otherwise. CI still checking, or a tip never fetched,
    shows nothing: an update not yet installable is not news to act on."""
    if v.get("state") != "behind":
        return None
    target = installable(v)
    if not target:
        return None
    if release_level(v, last, now)[0] != "info":
        return None
    if v.get("host_runs_changes") is False:
        # C1112: an update of documents alone changes nothing the host runs, so it is no
        # news; the Update page still lists it (`app_pushed.runs_on_host`).
        return None
    n = _upto(v, target)
    behind = (f"{n} commit{'' if n == 1 else 's'} to install" if n is not None
              else "a number of commits not yet counted to install")
    # The instant as recorded (C3290): the chip says it in the viewer's zone (`times_text`).
    since = str(v.get("behind_since") or "")
    from modules.readers import app_pushed
    later = app_pushed.beyond_words(app_pushed.beyond(v, target))
    return {"tip": target[:7], "running": str(v.get("running") or "")[:7],
            "behind": n, "since": since,
            "title": (f"{behind} from origin/{v.get('branch') or 'main'} "
                      f"({str(v.get('running') or '')[:7]} → {target[:7]}), "
                      f"CI passed; ahead since {since or 'unknown'}"
                      + (f"; {later}, not offered" if later else ""))}


def installable(v: dict) -> str:
    """The commit the Update operation offers: the newest since the running one that CI
    passed (the reader's ``target``, C436), or ""."""
    target = str(v.get("target") or "")
    verdict = (v.get("verdicts") or {}).get(target) or {}
    return target if target and verdict.get("state") == "verified" else ""


def _upto(v: dict, target: str):
    """How many commits an update to *target* runs, or None when not counted."""
    shas = [c.get("sha") for c in v.get("commits") or []]
    return len(shas) - shas.index(target) if target in shas else v.get("behind")


def update_words(v: dict) -> str:
    """The row's headline, in a person's words: "Update available — 1a587a6 →
    2986b5c (2 new commits)", to the commit the Update operation offers."""
    target = installable(v) or str(v.get("tip") or "")
    run = str(v.get("running") or "")[:7]
    n = _upto(v, target)
    count = (f"{n} new commit{'' if n == 1 else 's'}" if n is not None else
             "how many new commits is not known until it is fetched")
    return f"Update available — {run} → {target[:7]} ({count})"


def ci_refused(v: dict) -> bool:
    """CI's final verdict for the pushed tip is not a pass, so the Update button refuses it
    (C418): the row is about the commit, never an update offer."""
    ci = v.get("ci") or {}
    return (v.get("state") != "not_on_remote" and ci.get("tip") == v.get("tip")
            and ci.get("state") in ("failed", "cancelled"))


def ci_refused_words(v: dict) -> tuple:
    """``(headline, action)`` for a tip CI refused: "CI failed on the newest commit, 74a7013 —
    run #373: promtool for the PromQL tests, in test (a), test (b)", and the developer's
    fix-forward, linking the run when the verdict names it."""
    from modules.readers import ci_verdict as CV

    ci, tip = v.get("ci") or {}, str(v.get("tip") or "")[:7]
    run = CV.run_of(ci.get("sentence"))
    named = f" — run #{run['number']}" if run["number"] else ""
    if ci.get("state") == "cancelled":
        what = f"CI was cancelled for the newest commit, {tip}{named}: no verdict"
        label = (f"The developer re-runs CI for {tip} or fixes forward with a newer commit; "
                 "nothing to update until CI passes one")
    else:
        where = CV.failed_words(ci)
        what = f"CI failed on the newest commit, {tip}{named}" + (f": {where}" if where else "")
        label = "The developer fixes forward; nothing to update until CI passes a newer commit"
    older = installable(v)
    if older:
        # An older commit CI passed is still installable (C436): the row must not say there
        # is nothing to update.
        label = (label.split(";")[0] + f"; meanwhile {older[:7]}, which CI passed, can be "
                 "installed from the Update page")
    action = {"label": label}
    if run["url"]:
        action.update(run_url=run["url"], run=run["number"] or "")
    return what, action


def pushed_source(cached=None) -> dict:
    """The host running something other than what is pushed (the operator,
    2026-09-30: the commit left the top bar, so when it is wrong it is here),
    from the `app-pushed` reader: this process's commit against origin/main,
    asked by `git ls-remote`. Quiet at the tip; a row when behind or off it."""
    from modules import reader_job
    from modules.readers import app_pushed
    from routes import health

    marked = _not_applicable_source("pushed", "Running commit against origin/main")
    if marked:
        return marked
    started = time.time()
    got = reader_job.read_cached("app-pushed") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    label = "Running commit against origin/main"
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("pushed", label, read_at=started, took_ms=took,
                             reader="app-pushed", error=f"not compared yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    running = str(v.get("running") or "")
    if running != str(health._COMMIT or ""):
        return source_result("pushed", label, read_at=started, took_ms=took,
                             value_at=value_at, stale_after_seconds=promise,
                             checked=f"the stored comparison is for {running[:10]}, not the running "
                                     f"{str(health._COMMIT)[:10]}: not compared yet")
    rows = []
    if v.get("state") in _PUSHED_LEVEL:
        from modules import update_op

        sentence = app_pushed.words(v)
        # THE UPDATE BUTTON (the operator, 2026-09-30): the app knows it is out
        # of date, so its action is the Update operation, never a terminal.
        offer = installable(v) or str(v.get("tip") or "")
        action = ({"label": f"Preview the commits and CI's verdict for {offer[:7]}, then "
                            "confirm", "open": "app_update"}
                  if v["state"] != "not_on_remote" else
                  {"label": "The host should run only pushed commits: find where this one came "
                            "from before updating over it", "known": False})
        # How and when it was checked: the evidence, drawn behind a disclosure
        # for information (the operator, 2026-10-01), in the row for a warning.
        cause = (f"origin/{v.get('branch') or 'main'} was asked with git ls-remote at "
                 f"{good.get('value_at') or '?'}; the host moves only when a person updates it")
        last = (update_op.outcome().get("value") or {})
        # An update tried and not done is wrong (the host stays behind what a
        # person asked for); a failed rollback is worse. release_level decides
        # it, the one decision the top bar's indicator also reads.
        level, why = release_level(v, last)
        if why:
            cause = f"{why[0].upper()}{why[1:]}. {cause}"
        if last.get("outcome") in _UPDATE_NOT_DONE and last.get("from") == running:
            # One event, one row: the update that did not happen is this row's
            # cause, not a second row beside it.
            cause += (f". The last update, to {str(last.get('to') or '?')[:10]} by "
                      f"{last.get('requested_by') or '?'}, "
                      f"{update_op.OUTCOME_WORDS.get(last['outcome'], last['outcome'])} "
                      f"({last.get('ended_at') or last.get('at') or '?'}): {last.get('reason')}")
        wait = update_op.deferred()
        if wait.get("target"):
            # Update when CI passes: the row says the update is coming, and
            # its action is still the page, where the wait can be stopped.
            cause += (f". An update to {str(wait["target"])[:10]} is waiting for CI, asked by "
                      f"{wait.get("requested_by") or "?"} at {wait.get("requested_at") or "?"}: "
                      "it starts when CI passes")
            action = dict(action, label=f"Waiting for CI to pass {str(wait["target"])[:10]}: "
                                        "open the Update page to follow it or stop waiting")
        what = (update_words(v) if v["state"] in ("behind", "behind_unfetched")
                else sentence[0].upper() + sentence[1:])
        if ci_refused(v):
            # A commit CI refused is not an update on offer (C418: the row said "Update
            # available ... preview then confirm" for a commit the button refuses). The
            # failure leads; the action is the developer's.
            ci = v.get("ci") or {}
            what, action = ci_refused_words(v)
            cause += (f". CI's verdict, asked at {ci.get('asked_at') or '?'}: "
                      f"{ci.get('sentence') or 'no sentence recorded'}"
                      + (f". Where it failed could not be read: {ci['failed_at_error']}"
                         if ci.get("failed_at_error") else ""))
            rows.append(row(source="pushed", kind="ci_failed",
                            key=str(v.get("tip") or "")[:10], level=level,
                            what=what, cause=cause, action=action,
                            since=_ts(ci.get("asked_at")) or _ts(v.get("behind_since"))))
        # A release being available is not wrong (the operator, 2026-10-02):
        # it is said on Help > About and the Update page, and here only once
        # something is (pushed_level names what).
        elif level != "info":
            rows.append(row(source="pushed", kind="release", key=running[:10], level=level,
                            what=what,
                            since=_ts(v.get("behind_since")),
                            cause=cause, action=action))
    return source_result("pushed", label, read_at=started, took_ms=took, rows=rows,
                         value_at=value_at, stale_after_seconds=promise, reader="app-pushed",
                         checked=app_pushed.words(v))


def _ready_now():
    """This process's readiness, as its /health says it (C2465's warm-up: ``{"ready",
    "warming", "not_ready"}``), read in-process."""
    from modules import warmup

    return warmup.status()


#: Where the release before is returned to (C2523): the Update page's own card.
RETURN_HREF = "/v2/update#update-return"


def readiness_source(deployed=None, ready_now=None, running=None) -> dict:
    """The deployed release that runs and is not ready (C2514; the operator, 2026-11-05:
    "a timeout or failed step reports FAILED with a critical row and offers rollback, no
    automatic rollback"). Reads the newest record of a release put running by either route
    (`update_op.last_deployed`: the updater's history, `nmas-deploy`'s audit): when it ended
    not ready, it is for the commit running now, and this process's /health does not say ready
    now, one DANGER row naming the step and its error, or the step still warming at the bound,
    whose action is the rollback to the release it replaced.

    *deployed*, *ready_now* and *running* stand in for the record, this process's readiness
    (`_ready_now`) and the running commit (`health._COMMIT`)."""
    from modules import update_op
    from routes import health

    started = time.time()
    label = "The deployed release's readiness"
    try:
        rec = update_op.last_deployed() if deployed is None else deployed
    except Exception as exc:                                      # noqa: BLE001
        return source_result("readiness", label, read_at=started,
                             took_ms=int((time.time() - started) * 1000),
                             error=f"the deploy records could not be read: "
                                   f"{type(exc).__name__}: {exc}")
    running = str(health._COMMIT or "") if running is None else running
    now = _ready_now() if ready_now is None else ready_now
    took = int((time.time() - started) * 1000)
    to = str(rec.get("to") or "")
    route = {"terminal": "a terminal nmas-deploy", "updater": "the Update button"}.get(
        rec.get("route"), "a deploy")
    if not rec:
        checked = "no deploy by either route is recorded"
    elif rec.get("outcome") != "not_ready":
        checked = (f"the last deploy ({route}, to {to[:10]}) did not end not ready: "
                   f"{rec.get('outcome')}")
    elif to != running:
        checked = (f"the last deploy ({route}) ended not ready for {to[:10]}, and "
                   f"{running[:10] or 'an unknown commit'} runs now")
    elif (now or {}).get("ready") is True:
        checked = (f"the last deploy ({route}) ended not ready for {to[:10]}, and this "
                   "process's /health says ready now")
    else:
        checked = ""
    if checked:
        return source_result("readiness", label, read_at=started, took_ms=took,
                             checked=checked)
    ready = rec.get("ready") or {}
    bound = ready.get("bound_s") or update_op.READY_BOUND_S
    step = str(ready.get("step") or "the warm-up")
    said = (f"failed: {ready.get('error') or 'no error recorded'}"
            if ready.get("state") == "failed" else f"still warming after {bound} s")
    prev = str(rec.get("from") or "")
    prev = prev if prev and prev != to else ""
    now_words = ("this process cannot say whether it is ready (its release has no warm-up)"
                 if now is None else
                 f"its /health says now: {now.get('not_ready') or 'not ready'}")
    cause = (f"{route} by {rec.get('requested_by') or '?'} put {to[:10]} running and ended "
             f"FAILED, not ready ({rec.get('ended_at') or 'at an unrecorded time'}); it was not "
             f"rolled back, by the operator's rule. {now_words}")
    if prev:
        label_words = f"Return to the previous deployed release, {prev[:10]}, on the Update page"
    else:
        label_words = ("Roll back to the release deployed before this one (the record does not "
                       "name it): the developer runs scripts/nmas-rollback <that release> "
                       "--push, then Update installs it")
    if ready.get("state") != "failed":
        label_words += "; or wait, while it may still finish warming: this clears once it is ready"
    r = row(source="readiness", kind="not_ready", key=to[:10], level="danger",
            what=f"The deployed release {to[:10]} is not ready: {step} {said}",
            cause=cause, action=dict({"label": label_words},
                                     **({"href": RETURN_HREF} if prev else {})),
            since=update_op.epoch_of(rec.get("ended_at")) or None,
            operands={"release": to, "previous": prev, "route": rec.get("route") or "",
                      "step": step, "state": ready.get("state") or "", "bound_s": bound,
                      "error": ready.get("error") or "",
                      "ready_now": (now or {}).get("not_ready", "")})
    return source_result("readiness", label, read_at=started, took_ms=took, rows=[r],
                         checked=f"the last deploy ({route}) ended not ready for the running "
                                 f"{to[:10]}, and it is not ready now")


def remote_source(cached=None) -> dict:
    """A list whose commits are not on its remote, from the `remote-publication`
    reader: HEAD against the remote's own branch, asked by `git ls-remote`,
    never the push hook's record (C223: abandon's commit never reached the
    hook, and the hook's record said nothing). Its sentence is
    `remote_publication.describe()`, the one History's header draws. An
    unreadable remote record (C172) is named on the row."""
    from modules import reader_job
    from modules.readers import remote_publication as P

    started = time.time()
    got = reader_job.read_cached(P.READER.name) if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("remote", "Publication to the remote", read_at=started,
                             took_ms=took, reader=P.READER.name, error=f"not read yet: {why}")
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    rows, fine, waits = [], [], []
    shown = by_display_name((good.get("value") or {}).get("lists"))
    for name, pub in shown:
        said = P.describe(pub, now=started)
        if said["state"] == "not_asked" and pub.get("unanswered"):
            # C2241: a remote is optional, so one that did not answer at all is a line under
            # What was checked, never a row; an error it answered with stays a row.
            waits.append({"check": name,
                          "why": f"not asked: {pub.get('reason') or 'no answer'}"})
            continue
        if said["state"] in ("in_sync", "no_remote") and said["level"] == "success":
            fine.append(name)
            continue
        if said["state"] == "pushing":
            # C1076: a commit auto-push is sending (`P.PUSHING_S`) is no row; the next read
            # after its push, or the same commit past the bound, says what is true then.
            continue
        if said["state"] == "no_remote":
            continue
        remote = pub.get("remote") or "its remote"
        # Every act here is History's (its header's Push now and Verify the remote, and its
        # Remote set-up…), for this row's own network. Today's Remote card, which these rows
        # named until it left at 7.8 (2026-10-17), was on today's Devices tab.
        from urllib.parse import quote

        history = "/v2/history?list=" + quote(name)
        if said["state"] == "held":
            what = (f"{W.counted(pub.get('ahead', 0), 'commit')} on {name} held back from {remote}: "
                    "auto-push needs a person")
            since = _ts((pub.get("held") or {}).get("since")) or pub.get("oldest_at")
            action = {"label": (
                "Push now, in History's header: publication was acknowledged since the hold"
                if pub.get("acknowledged_since_hold") else
                "In History's Remote set-up…, read what would be published, acknowledge it, "
                "then Push now in History's header. Until then nothing is pushed, by design: "
                "auto-push never widens what is published"), "href": history}
        elif said["state"] == "tags_not_pushed":
            what = f"{W.counted(len(pub.get('tags_not_pushed') or []), 'tag')} on {name} not on {remote}"
            since = None
            action = {"label": "Push now, in History's header: it sends every tag with the "
                               "branch", "href": history}
        elif said["state"] == "ahead":
            what = f"{W.counted(pub.get('ahead', 0), 'commit')} on {name} not pushed to {remote}"
            since = pub.get("oldest_at")
            action = {"label": "Push now, in History's header. The next commit's push also "
                               "sends every commit before it. If it does not go, the header "
                               "names the failure", "href": history}
        elif said["state"] == "in_sync":
            # In step today, and the record the push hook reads cannot be read,
            # so the NEXT commit will not be pushed (C172).
            what = f"{name}'s remote record cannot be read, so its next commit will not be pushed"
            since = None
            action = {"label": "Repair the list's remote record on the host "
                               "(data/lists/<list>/remote.json), or connect the remote again "
                               "in History's Remote set-up…, which names why it cannot be "
                               "read", "href": history}
        elif said["state"] in ("remote_ahead", "diverged"):
            what = f"{name}'s history and {remote} do not match"
            since = None
            action = {"label": "Resolve it by hand on the host: Mercury never force-pushes, so "
                               "compare the two histories and decide which is the record"}
        else:
            what = f"Whether {name}'s history is on {remote} is not known"
            since = None
            action = {"label": "Verify the remote from History's header: it names what "
                               "could not be asked. A remote that cannot be asked also "
                               "cannot be pushed to", "href": history}
        rows.append(row(
            source="remote", kind="publication", key=f"{name}:{said['state']}", level=(
                "danger" if said["level"] == "danger" else "warning"),
            what=what, cause=f"{name}: {said['clause']}. {said['detail']}".strip(),
            action=action, since=since,
            operands={"list": name, "head": str(pub.get("head", ""))[:7],
                      "remote_head": str(pub.get("remote_head", ""))[:7],
                      "not_pushed": str(pub.get("ahead", "")), "record": pub.get("record", "")}))
    return source_result(
        "remote", "Publication to the remote", read_at=started, took_ms=took, rows=rows,
        value_at=value_at, stale_after_seconds=promise, reader=P.READER.name, waiting=waits,
        checked=(f"{W.counted(len(shown), 'list repository', 'list repositories')} compared with their remote's branch; "
                 f"published: {', '.join(fine) or 'none'}"))


#: A host step's check state (`host_steps.check`) as its row's record says it (C917).
HOST_STEP_STATE_WORDS = {"done": "done", "not_done": "not done yet",
                         "unknown": "its check could not be read",
                         "not_checkable": "nothing can check it"}


def host_steps_source(owed=None) -> dict:
    """AFTER host steps a release that runs now still owes (modules/host_steps.py:
    the operator, 2026-09-30, a step that can only be done once the release has
    landed must never block the update, and must not be forgotten after it).
    The tool's check answers where there is one; otherwise a person says it is
    done on the Update page."""
    from modules import host_steps
    from routes import health

    started = time.time()
    label = "Host steps a running release owes"
    marked = _not_applicable_source("host_steps", label)
    if marked:
        return marked
    if not health._COMMIT:
        return source_result("host_steps", label, read_at=started, took_ms=0,
                             error="the running commit is unknown, so its history cannot be read")
    got = host_steps.owed(health._COMMIT) if owed is None else owed
    took = int((time.time() - started) * 1000)
    if not got["ok"]:
        return source_result("host_steps", label, read_at=started, took_ms=took,
                             error=got["error"])
    rows = [row(source="host_steps", kind="owed", key=s["id"], level="warning",
                what=(f"A host step for {', '.join(x[:10] for x in s.get('shas') or [s['sha']])}"
                      f" is still to do: {s['step']}"),
                cause=((f"checked: {s['check_detail']}" if s["check_state"] != "not_checkable"
                        else "it is done after the update, and nothing can check it")
                       # One artifact, one row (C442): the newest step's words lead.
                       + (f". It supersedes the step of "
                          f"{', '.join(x[:10] for x in s['superseded'])}: one check, one "
                          "artifact, so doing this one does each" if s.get("superseded")
                          else "")),
                # In words, a step that names no check drawing none (C917: "check:" with
                # nothing after it, and "state: not_checkable").
                operands={**({"check": s["check"]} if s.get("check") else {}),
                          "state": HOST_STEP_STATE_WORDS.get(s["check_state"],
                                                             s["check_state"])},
                # One action, Open the Update page (the operator, 2026-11-11: the rows drew none
                # on their line); its words name both ways a person closes the step there.
                action={"label": ("Open the Update page: say it is done, or decline it with a "
                                  "reason" if s["check_state"] == "not_checkable"
                                  else "Do it on the host (this row goes when the check reads "
                                       "done), or open the Update page to decline it with a "
                                       "reason"),
                        "open": "app_update"})
            for s in got["steps"]]
    return source_result("host_steps", label, read_at=started, took_ms=took, rows=rows,
                         checked=f"the last {host_steps.HISTORY} commits of {health._COMMIT[:10]}")


def _behind_blocks(list_name: str, repo: str, path: str) -> dict:
    """Whether the stale shipped *path* stops a bound device's round trip that the shipped
    version passes (C3478): for each template importing it, one bound device with a capture
    (`approve_op.bound_captures`) is validated as the approval validates it
    (`approval.validate_template`), with the network's library and again with the shipped
    *path* in a copy of it, as Bring in's preview renders it. ``{"template", "device",
    "summary", "devices"}`` for the first that fails with the network's and passes with the
    shipped, else ``{}``. Reads only; no device contact."""
    import os
    import shutil
    import tempfile

    from modules.nsot import approval, approve_op, template_bring, templates_repo

    shipped = os.path.join(templates_repo.BUILTIN_ROOT, path)
    if not os.path.isfile(shipped):
        return {}
    tmp = tempfile.mkdtemp(prefix="nmas-behind-")
    try:
        root = os.path.join(tmp, "templates")
        shutil.copytree(templates_repo.templates_dir(repo), root)
        shutil.copyfile(shipped, os.path.join(root, path))
        for template in template_bring.importers(repo, path):
            captured, _none = approve_op.bound_captures(repo, template)
            if not captured:
                continue
            one = captured[:1]
            now = approval.validate_template(repo, template, one)["results"]
            if not now or now[0].get("ok"):
                continue
            then = approval.validate_template(repo, template, one, template_root=root)
            if (then["results"] or [{}])[0].get("ok"):
                return {"template": template, "device": one[0]["device"],
                        "summary": approval._summary(now[0]), "devices": len(
                            templates_repo.devices_for_template(repo, template))}
    except Exception as exc:                            # noqa: BLE001 (no row, said)
        log.warning("attention: whether %s's %s blocks a round trip could not be read: %s",
                    list_name, path, exc)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {}


def _behind_blocks_row(list_name: str, path: str, blocked: dict) -> dict:
    """The Needs attention row of a stale template that stops a round trip (C3478)."""
    return row(source="templates", kind="behind_blocks", key=path, level="warning",
               what=(f"{list_name}'s {path} is an older shipped version, and "
                     f"{blocked['device']}'s round trip through {blocked['template']} fails on "
                     f"it ({blocked['summary']}), so no deploy plan renders it; the shipped "
                     f"version passes it ({blocked['devices']} devices bound through "
                     f"{blocked['template']})"),
               cause=(f"templates/{path} is behind the shipped version, unedited; the round "
                      "trip with the shipped one passes"),
               operands={"template": path, "through": blocked["template"],
                         "device": blocked["device"]},
               action={"label": "Bring in the shipped version on Templates",
                       "open": "template_bring", "list": list_name, "path": path})


def template_behind_source(ref=None) -> dict:
    """A template BEHIND the shipped version that drops a section of the profile (C566, board
    C): the profile's section reaches every device's intent and no device's configuration, and
    every plan says so only per device (C565). One row per such template, with the way out,
    Bring in the shipped version on Templates. Measured per TEMPLATE, never per device: one
    bound device of each template that imports it, through the cached render pair
    (`profile_apply.unrendered_for_device`)."""
    from modules.nsot import approve_op, hostvars, listref, profile as _p, profile_apply
    from modules.nsot import template_bring, templates_repo
    from modules.preview_confirm import PROFILE_SECTION_WORDS

    started = time.time()
    label = "Templates behind the shipped version"
    try:
        ref = ref or listref.active()
        repo = ref.repo_dir
        stale = [p for p, s in approve_op._shipped_states(repo).items() if s["state"] == "stale"]
        doc = _p.read_for(ref.name, repo)["doc"] if stale else None   # inherited (K11)
    except Exception as exc:                            # noqa: BLE001
        return source_result("templates", label, read_at=started, took_ms=0,
                             error=f"{type(exc).__name__}: {exc}")
    rows, signatures = [], {}
    for path in stale:
        dropped, devices = set(), set()
        for template in (template_bring.importers(repo, path) if doc else ()):
            bound = templates_repo.devices_for_template(repo, template)
            devices |= {e["device"] for e in bound}
            for entry in bound:
                intent = hostvars.read_committed(repo, entry["device"])
                if intent is None or hostvars.is_bootstrap_only(intent):
                    continue
                role = _p.role_of(ref.name, entry["device"])
                sections = _p.sections_for(doc, entry["platform"], role, intent)
                missing, _t = profile_apply.unrendered_for_device(
                    ref.name, repo, entry["device"], entry["platform"], role, intent, sections,
                    signatures)
                dropped |= set(missing)
                break                                   # one device measures the template
        if not dropped:
            # C3478: one that drops nothing may still stop a device's round trip, which the
            # shipped version passes (a stale shared file once blocked every deploy plan of
            # two devices with no row).
            blocked = _behind_blocks(ref.name, repo, path)
            if blocked:
                rows.append(_behind_blocks_row(ref.name, path, blocked))
            continue
        words = ", ".join(PROFILE_SECTION_WORDS.get(s, s) for s in sorted(dropped))
        rows.append(row(source="templates", kind="behind_drops", key=path, level="warning",
                        what=(f"The profile's {words} section reaches no device it applies to: "
                              f"{ref.name}'s {path} is an older shipped version that does not "
                              f"render it ({len(devices)} devices bound through it)"),
                        cause=(f"templates/{path} is behind the shipped version, unedited; "
                               "the shipped one renders it"),
                        operands={"template": path, "sections": sorted(dropped)},
                        action={"label": "Bring in the shipped version on Templates",
                                "open": "template_bring", "list": ref.name, "path": path}))
    return source_result("templates", label, read_at=started,
                         took_ms=int((time.time() - started) * 1000), rows=rows,
                         checked=f"{ref.name}'s templates against the shipped ones")


#: The devices the unsent-intent row names, and the most its link carries.
UNSENT_NAMED, UNSENT_LINKED = 8, 100


def _unsent_row(name: str, net: dict, value_at) -> dict:
    """One row for every device of network *name* holding approved settings nothing has sent
    (C2283, `readers.intent_departs._unsent`): named with how many lines and since when, the
    rest counted, its action the ordinary deploy plan with them chosen."""
    from urllib.parse import urlencode

    waiting = sorted(net["unsent"], key=lambda d: (d.get("since") or "", d.get("device") or ""))
    hosts = [d["device"] for d in waiting]
    n = len(hosts)
    said = "; ".join(f"{d['device']}: {d['lines']} line{'' if d['lines'] == 1 else 's'} in "
                     f"intent not on the device, changed at {d['since']}"
                     for d in waiting[:UNSENT_NAMED])
    linked = hosts[:UNSENT_LINKED]
    return row(
        source="intent", kind="unsent", key=name, level="warning", devices=hosts,
        since=_ts(waiting[0].get("since")), read_at=value_at,
        what=(f"{hosts[0] if n == 1 else f'{n} devices'} hold{'s' if n == 1 else ''} settings "
              "in intent that nothing has sent"),
        cause=(said + (f"; and {n - UNSENT_NAMED} more" if n > UNSENT_NAMED else "")
               + ". Their intent, the monitoring profile or a template changed after each was "
                 "last saved, and no deploy has carried it since"),
        operands={"network": name, "devices": n},
        action={"label": (f"Plan a deploy for {hosts[0] if n == 1 else 'them'}"
                          + (f" (the first {UNSENT_LINKED})" if n > UNSENT_LINKED else "")
                          + ", or change their intent back"),
                "href": "/v2/devices/deploy?" + urlencode(
                    [("list", name)] + [("device", h) for h in linked])})


def intent_departs_source(cached=None, presence=None) -> dict:
    """A device whose newest measurement read its saved config DEPARTING from its committed
    intent, with nothing else on this page saying so (C1822): after a capture took in a
    change from outside Mercury, the drift check compares the device with that saved config
    and finds nothing, and only the device page said the departure. One row per such device,
    with C2824's two answers, Put it back to intent and Keep it: add it to intent
    (`_drift_back_action`). Read from the intent-departs reader's stored value
    (modules/readers/intent_departs.py), which judges each device by the Devices list's own
    intent state, never per request.

    Nothing is said twice: the reader judges with the network's last drift run, so a device
    that run found changed after its measurement is the drift row's, and keeps a device on an
    open self-healing incident only as a count, that incident's row saying it. A network with
    no devices is its own line, as intent formatting's is (`intent_format_source`)."""
    from modules import reader_job

    started = time.time()
    label = "Devices departing from their intent"
    got = reader_job.read_cached("intent-departs") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("intent", label, read_at=started, took_ms=took,
                             reader="intent-departs", error=f"not read yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    rows, judged, devices, held, failed, empty, partly = [], 0, 0, 0, [], [], []
    unsent = uncompared = 0
    from modules import device

    judge = presence if presence is not None else (device.presence if cached is None else None)
    for name, net in by_display_name(v.get("lists")):
        why = _no_devices_why(name, judge) if judge else ""
        if why:
            empty.append({"check": name, "mark": NO_DEVICES,
                          "why": f"{why}, so no device can depart from its intent"})
            continue
        if net.get("error"):
            failed.append(f"{name} ({net['error']})")
            continue
        judged += 1
        devices += int(net.get("with_intent") or 0)
        held += len(net.get("on_incident") or [])
        for what, key in (("last drift run", "drift_error"),
                          ("self-healing incidents", "incidents_error")):
            if net.get(key):
                partly.append(f"{name}'s {what} could not be read ({net[key]})")
        if net.get("unsent"):
            rows.append(_unsent_row(name, net, value_at))
            unsent += len(net["unsent"])
        uncompared += int(net.get("uncompared") or 0)
        for d in net.get("departing") or []:
            host = d.get("device") or ""
            rows.append(row(
                source="intent", kind="departs", key=f"{name}:{host}", level="warning",
                devices=[host], since=_ts(d.get("at")), read_at=value_at,
                what=f"{host} departs from its intent",
                cause=(f"its newest measurement ({d.get('how') or 'a save'}, at "
                       f"{d.get('at') or 'an unrecorded time'}, "
                       f"{d.get('sha') or 'an unrecorded commit'}) read its saved config "
                       f"differing from its committed intent: {d.get('why') or 'differs'}. The "
                       f"drift check compares {host} with that saved config, so it finds "
                       "nothing, and no self-healing incident is open on it"),
                operands={"network": name, "measured_at": d.get("at") or "",
                          "sha": d.get("sha") or ""},
                action=_drift_back_action(host, name)))
    if failed and not judged:
        return source_result("intent", label, read_at=started, took_ms=took,
                             reader="intent-departs",
                             error="no network's devices could be judged: " + "; ".join(failed))
    for which in failed:
        # One network unreadable is not "nothing departs" there: said as a row.
        rows.append(row(
            source="intent", kind="unreadable", key=f"unreadable:{which}",
            level="unknown", read_at=value_at,
            what=f"Whether devices depart from their intent could not be read for "
                 f"{which.split(' (', 1)[0]}",
            cause=(f"{which}. Whether its devices depart from their intent is unknown until "
                   "it can be read"),
            action={"label": "Find why the repository cannot be read: the cause above names "
                             "what git answered", "known": False}))
    departing = sum(1 for r in rows if r["kind"] == "departs")
    return source_result(
        "intent", label, read_at=started, took_ms=took, rows=rows, value_at=value_at,
        stale_after_seconds=promise, reader="intent-departs", not_applicable=empty,
        checked=(f"{W.counted(devices, 'device')} with intent in {W.counted(judged, 'network')} against their newest "
                 f"measurement: {departing} departing"
                 + (f", and {held} more on a self-healing incident's row" if held else "")
                 + (f", {unsent} holding settings nothing has sent" if unsent else "")
                 + (f", {uncompared} whose intent changed since not compared (not yet, or it "
                    "could not be: its device page says why)"
                    if uncompared else "")
                 + (f"; {'; '.join(partly)}, so a departure may be said beside its row"
                    if partly else "")
                 + (f"; not read: {'; '.join(failed)}" if failed else "")
                 + (f"; {W.counted(len(empty), 'network')} with {NO_DEVICES} (each on its own line)"
                    if empty else "")))


def restart_source(cached=None) -> dict:
    """An UNPLANNED restart (the operator, 2026-10-02: five passed silently): one row per
    restart for `restarts.ATTENTION_DAYS` days, DANGER when the device saved a crash file,
    naming the device's own reason. A planned one (the tool's reload, or a window it was
    told) is in the device's History and is no row."""
    from modules import reader_job
    from modules import restarts as R

    started = time.time()
    got = reader_job.read_cached("restarts") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    label = "Device restarts"
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("restarts", label, read_at=started, took_ms=took,
                             reader="restarts", error=f"not read yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    if not v.get("configured"):
        return source_result("restarts", label, read_at=started, took_ms=took,
                             value_at=value_at, stale_after_seconds=promise, reader="restarts",
                             checked="no Prometheus configured: a restart cannot be seen")
    # Judged again against the planned windows recorded NOW (a file read), so a correction
    # recorded a moment ago clears its rows without waiting for the reader's next run.
    try:
        unplanned = [r for r in R.judged(v.get("recent_unplanned") or [], R.planned_rows())
                     if not r.get("planned")]
    except RuntimeError as exc:
        return source_result("restarts", label, read_at=started, took_ms=took, error=str(exc))
    rows, receipts_read = [], {}
    for r in unplanned:
        crash = r.get("crash_file", "")
        # C3905: a change of Mercury's sent to it around then is said first, and opened first.
        change = R.change_words(r, receipts_read)
        action = (f"Read the crash file ({crash}) and check the host at that time" if crash else
                  "Read what Mercury sent it on its History, and the device's log around then"
                  if change.startswith("Mercury sent it") else
                  "Read the device's log around then and check the host at that time")
        rows.append(row(source="restarts", kind="unplanned",
                        key=f"{r.get('list', '')}|{r['device']}|{r['at']}",
                        level="danger" if crash else "warning", what=R.words(r),
                        devices=[r["device"]], since=_ts(r.get("at")), event=r["at"],
                        clears_at=(_ts(r.get("at")) + R.ATTENTION_DAYS * 86400
                                   if _ts(r.get("at")) else None),
                        cause=((f"{change}. " if change else "")
                               + f"Its uptime counter reset (found {r.get('seen_at', '?')} in "
                               "Prometheus's sysUpTime), and no reload by the tool and no planned "
                               "window covers it."),
                        operands={"list": r.get("list"), "reason": r.get("reason"),
                                  "crash_file": crash},
                        action={"label": action,
                                "href": f"/v2/device/{r['device']}?tab=history"}))
    cut = " (the read window was cut at 48 h)" if v.get("cut") else ""
    return source_result(
        "restarts", label, read_at=started, took_ms=took, rows=rows, value_at=value_at,
        stale_after_seconds=promise, reader="restarts",
        checked=(f"sysUpTime of {W.counted(v.get('devices', 0), 'device')} over the last "
                 f"{int(v.get('window', 0)) // 60} min{cut}"
                 + (f"; not managed, not judged: {', '.join(v['unmanaged'])}"
                    if v.get("unmanaged") else "")))


def interrupted_source(found=None) -> dict:
    """An operation whose PROCESS ENDED while it held its devices (CONCURRENCY_AUDIT R5): a
    restart, an update or a crash in the middle of a deploy, restore, capture or rotation.
    The kernel released every hold, so nothing else says it happened, and what reached each
    device, and whether a receipt or a golden was recorded, is unknown. ONE row per
    interrupted operation (the process, the operation and who started it), naming its
    devices and the last step it recorded, until a person acknowledges it."""
    from modules.nsot import device_ops

    started = time.time()
    label = "Operations that did not finish"
    try:
        recs = device_ops.interrupted_anywhere() if found is None else found
    except OSError as exc:
        return source_result("operations", label, read_at=started,
                             took_ms=int((time.time() - started) * 1000),
                             error=f"the device holds could not be read: {exc}")
    groups = {}
    # C1476's member (9): an operation started at or before its device's name cut (the name's
    # retirement, an abandoned onboarding, the current device's Create) was on an earlier
    # device; a new device of the name inherits no row of it. A hold records its network by
    # name (`device_ops.hold`), which the cut is kept by.
    from modules.nsot import retire
    cuts = {}
    for r in recs:
        if retire.of_an_earlier_device(r.get("device") or "", r.get("started") or "",
                                       str(r.get("list") or ""), cuts):
            continue
        key = (str(r.get("list") or ""), r.get("pid"), r.get("operation") or "?",
               r.get("actor") or "")
        groups.setdefault(key, []).append(r)
    rows, pending_by_list = [], {}
    for (lst, pid, op, actor), members in sorted(groups.items(), key=lambda kv: str(kv[0])):
        devices = sorted({m.get("device") or "?" for m in members})
        first = min((m.get("started") or 0) for m in members)
        last = max(members, key=lambda m: ((m.get("progress") or {}).get("at") or 0))
        step = (last.get("progress") or {}).get("step") or "started"
        step_at = (last.get("progress") or {}).get("at") or first
        words = device_ops.STEP_WORDS.get(step, step)
        if lst not in pending_by_list:
            pending_by_list[lst] = _pending_receipts_of(lst)
        # The devices this operation finished before it ended: each has its receipt row,
        # written as it finished, whose batch commit never came (CONCURRENCY_AUDIT R5).
        finished = sorted({p.get("device") for p in pending_by_list[lst]
                           if p.get("device") in devices
                           and (_ts(p.get("at")) or 0) + 1 >= first})
        known = (f" {', '.join(finished)} finished before it ended: each has a receipt, "
                 "commit PENDING, naming the program sent and the checks that ran; their "
                 "saved config was not recorded." if finished else "")
        unknown = [d for d in devices if d not in finished]
        rows.append(row(
            source="operations", kind="interrupted",
            key=f"{lst}|{pid}|{op}|{first}", event=str(first),
            level="warning", devices=devices, since=first or None,
            what=(f"A {op} on {', '.join(devices)} did not finish: the process ended while it "
                  "held the device" + ("s" if len(devices) > 1 else "")),
            cause=(f"Started by {actor or 'someone'} at {_iso(first)} (process {pid}, list "
                   f"{lst}); its last recorded step was {words} at {_iso(step_at)}. A process "
                   "that ends (a restart, an update, a crash) releases every hold, so nothing "
                   "else says this happened." + known
                   + (f" What reached {', '.join(unknown)}, and whether a saved config was "
                      "recorded, is not known." if unknown else "")),
            operands={"list": lst, "operation": op, "pid": pid, "step": step,
                      **({"pending_receipts": finished} if finished else {})},
            action={"label": (f"Read {devices[0]} as it is now and compare it with its saved config "
                              "before changing it" + (", and each other device" if
                                                      len(devices) > 1 else "")
                              + "; then acknowledge what you found"),
                    "href": f"/v2/device/{devices[0]}?tab=history"}))
    return source_result(
        "operations", label, read_at=started, took_ms=int((time.time() - started) * 1000),
        rows=rows,
        checked=(f"every device lock in every list: {W.counted(len(recs), 'hold')} left by a process "
                 "that ended" if recs else
                 "every device lock in every list: none left by a process that ended"))


def _pending_receipts_of(list_name: str) -> list:
    """The receipt rows of *list_name* still waiting for their batch's commit; none when the
    record cannot be read (the deploy source says that it cannot)."""
    from modules.nsot import receipts

    # Kept (C4623): the rows are only read here (their device, their state).
    got = receipts.read(list_name, limit=10 ** 6, kept=True)
    # A retired device's are not a new device's of the name (C1334).
    return [r for r in receipts.current_rows(list_name, got.get("rows") or [])
            if receipts.is_pending(r)]


def adjacency_source(cached=None) -> dict:
    """C38: a routing adjacency committed intent implies and the device does
    not report up, held for two reads (a deploy's settle window passes
    first). ONE row per link, naming the pair and each side's report; a peer
    outside management is seen from one side and says so. A protocol nothing
    scrapes is one unknown row naming the devices, never "all up"."""
    from modules import reader_job
    from modules.readers.adjacencies import PERSIST_READS

    started = time.time()
    got = reader_job.read_cached("adjacencies") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    label = "Routing adjacencies"
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("adjacencies", label, read_at=started, took_ms=took,
                             reader="adjacencies", error=f"not read yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    if not v.get("configured") and not v.get("adjacencies"):
        return source_result("adjacencies", label, read_at=started, took_ms=took,
                             value_at=value_at, stale_after_seconds=promise, reader="adjacencies",
                             checked="no Prometheus configured: what the devices report about "
                                     "their neighbours cannot be read")
    rows, settling, held, held_for = [], 0, [], []
    # The attribution rule (PHASE8_PLAN 20.2): a link with an end a planned window explains
    # (restarting, or predicted unreachable) is that operation's expected effect until the
    # window's end plus the settle time, said under What was checked, never a row.
    hold, hold_problem = _planned_alert_hold()
    for key, a in sorted((v.get("adjacencies") or {}).items()):
        if int(a.get("reads") or 0) < PERSIST_READS:
            settling += 1
            continue
        devs = a.get("devices") or []
        why_held = next((w for w in (hold(d) for d in devs) if w), "")
        if why_held:
            held.append(f"{a['protocol']} {' and '.join(devs)} ({why_held})")
            held_for.append(_held("adjacencies",
                                  next(g for g in (hold.got(d) for d in devs) if g), devs,
                                  f"{a['protocol']} {'–'.join(devs)} not up"))
            continue
        # A side judged on a failed scrape's last good value says when it was read (C690).
        rip = a.get("source") == "reader"
        sides = "; ".join(
            (f"{s['device']}{(' ' + s['via']) if s.get('via') else ''}: {s.get('words')}"
             if rip else
             f"{s['device']}{(' ' + s['via']) if s.get('via') else ''} reports "
             + ("it " + s["words"] if s["state"] == "down" else "no such neighbour")
             + (f" (as of {s['as_of']}, its last good scrape)" if s.get("as_of")
                else ""))
            for s in a.get("sides") or [])
        if a.get("managed") and len(devs) == 2:
            what = f"{a['protocol']} between {devs[0]} and {devs[1]} is not up"
        else:
            addr = next((s.get("address") for s in a.get("sides") or [] if s.get("address")), "")
            what = (f"{a['protocol']} from {devs[0] if devs else '?'} to {addr or 'a peer'} "
                    "(outside management) is not up")
        cause = (f"Committed intent implies this adjacency ({a.get('network') or a['protocol']}); "
                 + (f"{sides}, as the RIP reader read what each device hears. Not heard on "
                    f"{a.get('reads')} of its reads, five minutes apart, so it is not a "
                    "deploy's settle window" if rip else
                    f"{sides}, as Prometheus last scraped them. Held for {a.get('reads')} reads "
                    "a minute apart, so it is not a deploy's settle window"))
        first = devs[0] if devs else ""
        rows.append(row(source="adjacencies", kind="link", key=key, level="danger", what=what, devices=devs,
                        since=_ts(a.get("since")), cause=cause,
                        operands={"list": a.get("list"), "sides": a.get("sides")},
                        action={"label": f"Open {first}'s Neighbours and check the link and both "
                                         "ends' routing configuration",
                                "href": f"/v2/device/{first}?tab=neighbours"}))
    un = v.get("unmeasured") or []
    # A device a window explains is not measured while it restarts: its own expected effect.
    gone = {u["device"]: hold(u["device"]) for u in un if hold(u["device"])}
    held += [f"{d}'s adjacencies cannot be judged ({w})" for d, w in sorted(gone.items())]
    held_for += [_held("adjacencies", hold.got(d), [d], f"{d}'s protocols not measured")
                 for d in sorted(gone)]
    un = [u for u in un if u["device"] not in gone]
    # C2622: a device in the "no login" state reads nothing, so its protocols are unmeasured
    # because of that one fact, which the network's `no_login` row already names with its
    # action; said here under What was checked, never a second row with another action.
    nologin = _no_login_devices({u.get("list", "") for u in un})
    without = sorted({f"{u['device']} ({u['protocol']})" for u in un
                      if u["device"] in nologin.get(u.get("list", ""), ())})
    un = [u for u in un if u["device"] not in nologin.get(u.get("list", ""), ())]
    # RIP and RIPng are read by Mercury's RIP reader over a session, not scraped (C2622): an
    # unread one is its own row, whose action opens the device's Neighbours, where the
    # reader's reason is drawn; the Prometheus targets have nothing to do with it.
    from modules.neighbours import RIP_WORDS
    rip = [u for u in un if u.get("protocol") in RIP_WORDS.values()]
    un = [u for u in un if u.get("protocol") not in RIP_WORDS.values()]
    if rip:
        first = sorted({u["device"] for u in rip})[0]
        names = ", ".join(sorted({f"{u['device']} ({u['protocol']})" for u in rip}))
        rows.append(row(source="adjacencies", kind="rip_unread", key="rip_unread",
                        level="unknown",
                        what=f"{W.counted(len(rip), 'RIP protocol')} whose adjacencies cannot be judged",
                        devices=sorted({u["device"] for u in rip}),
                        cause=f"Intent implies RIP adjacencies the RIP reader could not read: "
                              f"{names}. " + (rip[0].get("why") or ""),
                        action={"label": f"Open {first}'s Neighbours: it says why the RIP "
                                         "reader could not read it",
                                "href": f"/v2/device/{first}?tab=neighbours"}))
    if un:
        names = ", ".join(sorted({f"{u['device']} ({u['protocol']})" for u in un}))
        rows.append(row(source="adjacencies", kind="unmeasured", key="unmeasured", level="unknown",
                        what=f"{W.counted(len(un), 'protocol')} whose adjacencies cannot be judged",
                        devices=sorted({u["device"] for u in un}),
                        cause=f"Intent implies adjacencies Prometheus does not measure: {names}. "
                              + (un[0].get("why") or ""),
                        action={"label": "Check the Prometheus targets row: the routing jobs' "
                                         "files are generated from the saved configs"}))
    for e in v.get("errors") or []:
        rows.append(row(source="adjacencies", kind="error", key=f"error:{e[:40]}",
                        level="unknown",
                        what="A list's committed intent could not be read for its adjacencies",
                        cause=e, action={"label": "Fix the intent file the reason names: "
                                                  "it must parse for its links to be judged",
                                         "known": False}))
    return source_result(
        "adjacencies", label, read_at=started, took_ms=took, rows=rows, value_at=value_at,
        stale_after_seconds=promise, reader="adjacencies", held=held_for,
        checked=(f"{W.counted(v.get('checked', 0), 'adjacency report')} over {W.counted(v.get('devices', 0), 'device')}"
                 + (f"; {settling} not up for less than {PERSIST_READS} reads, not raised yet"
                    if settling else "")
                 + (f"; expected during a planned operation, not raised: {'; '.join(held)}"
                    if held else "")
                 + (f"; not measured because the device has no login, the network's no-login "
                    f"row: {', '.join(without)}" if without else "")
                 + (f"; {hold_problem}" if hold_problem else "")))


def _no_login_devices(lists) -> dict:
    """``{list: set(device names)}`` in the "no login" state (C2607), from each network's last
    good inventory on disk (`inventory.no_login`, a file read, creates nothing). A network
    whose record cannot be read holds none here, so its devices' rows stay raised."""
    from modules import inventory

    out = {}
    for name in sorted(n for n in lists if n):
        try:
            out[name] = set(inventory.no_login(name)["devices"])
        except Exception:                         # noqa: BLE001 - nothing held, rows stay
            log.exception("no-login devices of %s could not be read", name)
    return out


#: A drop within this long BEFORE a deploy's receipt (written as the deploy ends), or a minute
#: after it, is the deploy's own: verify's longest settle wait is BGP's hold time, 180 s
#: (tests/test_bgp_hold_watch.py), times 2.5, plus the deploy itself. An estimate from that
#: bound, not a measured deploy length; it errs toward counting a drop as the deploy's.
DEPLOY_WINDOW_S = 600


def _peer_names(list_name: str, cache: dict) -> dict:
    """``{router id or address: device}`` for *list_name* from its committed intent (one read
    per list, kept in *cache*): an adjacency log names its peer by an OSPF or OSPFv3 router id
    or a BGP address, IPv4 or IPv6, and the attribution rule needs the peer's device (the
    overnight brief of 2026-11-01, item 3: name the neighbour device, never its router id).
    An intent that cannot be read names no peer."""
    if list_name in cache:
        return cache[list_name]
    from modules.network_model import _addresses
    from modules.neighbours import committed_intents_of, router_id

    out = {}
    # The one read of a network's committed intent (C2799), which creates no list; one that
    # fails names no peer, said by absence.
    intents = committed_intents_of(list_name or "Default")[0]
    for host, hv in (intents or {}).items():
        rid = router_id(hv)
        if rid:
            out.setdefault(rid, host)
        for iface in (hv or {}).get("interfaces") or []:
            for a in _addresses(iface):
                out.setdefault(str(a.ip), host)
    cache[list_name] = out
    return out


def _drop_window(drop: dict, a: dict, planned: list, peers: dict = None, ended: dict = None):
    """The planned window covering a logged drop, ``(window, how)``, or None: the logging
    device's own (``restarting``), else its PEER's (``peer``: the device its router id or
    address names in committed intent; PHASE8_PLAN 20.2), else a window naming the logging
    device as the far end of a link its operation takes down (``far_end``: a deploy's
    interface sections, C2751; `restarts.explained_by`'s rule, until its end and the settle
    time)."""
    from modules import restarts

    at = drop["epoch"]
    p = restarts.planned_for(a["device"], at, planned, a.get("list", ""))
    if p:
        return p, "restarting"
    peer = (peers or {}).get(str(a.get("neighbor") or ""))
    p = restarts.planned_for(peer, at, planned, a.get("list", "")) if peer else None
    if p:
        return p, "peer"
    # C2796: the peer's own link taken down on purpose (a bounce's or a clear's near-end
    # window), which names the peer and not the restart `planned_for` reads; a link intent
    # names no far end for is explained from the peer's side.
    got = restarts.explained_by(peer, a.get("list", ""), at, planned=planned, ended=ended) \
        if peer else None
    if got and got["how"] == "near_end":
        return got["window"], "peer_link"
    got = restarts.explained_by(a["device"], a.get("list", ""), at, planned=planned,
                                ended=ended)
    return (got["window"], got["how"]) if got and got["how"] in ("far_end", "near_end") \
        else None


#: How `_explained` names the window that explained a drop, by `_drop_window`'s *how*.
_DROP_WORDS = {"restarting": "planned restart", "peer": "the peer's planned restart",
               "far_end": "a planned operation on its link's far end",
               "near_end": "a planned operation on its own link",
               "peer_link": "the peer's planned operation on its link"}


def _explained(drop: dict, a: dict, planned: list, receipts, peers: dict = None,
               ended: dict = None) -> str:
    """Why a logged drop needs no row, or ``""``: a planned restart's window covering the
    logging device, or its PEER (the device its router id or address names in committed
    intent, *peers*; PHASE8_PLAN 20.2: the peer's planned window, not only the logging
    device's), or a window naming it a far end (C2751), or a deploy to it around that time."""
    window = _drop_window(drop, a, planned, peers, ended)
    if window:
        return _DROP_WORDS[window[1]]
    at = drop["epoch"]
    for r in receipts(a.get("list", ""), a["device"]):
        t = _ts(r.get("at"))
        if t and t - DEPLOY_WINDOW_S <= at <= t + 60:
            return "deploy"
    return ""


def _duplicate_rows(v: dict, value_at, names: dict) -> list:
    """C2446: one CRITICAL row per duplicated router-id still logged (`adjacency_log.
    still_logged`: a line within its quiet time of the read). Two or more devices of the network
    that logged the id in the reader's window all claim it, and the row names each; one device
    alone is named alone, with the neighbour it saw (by its device where committed intent gives
    the address). Committed intent's owner of the id, when it names one, says which departed.
    Never held by a planned window: a restart does not explain two routers with one id."""
    from modules.readers import adjacency_log as AL

    at = float(v.get("read_at") or value_at or 0)
    window = int(v.get("duplicate_window_seconds") or AL.DUP_WINDOW_SECONDS) // 60
    out = []
    for k, g in sorted((v.get("duplicates") or {}).items()):
        reports = g.get("reports") or {}
        if not reports or not AL.still_logged(g, at):
            continue
        lst, proto, rid = g.get("list") or "", g.get("protocol") or "OSPF", g.get("router_id")
        peers = _peer_names(lst, names)
        claimers = sorted(reports)
        seen = []                   # each neighbour named by a single report, by its device
        for d in claimers:
            seen += [peers.get(a, "") for a in reports[d].get("neighbors") or []]
        others = sorted({s for s in seen if s and s not in claimers})
        owner = peers.get(rid, "")

        def said(d):
            r = reports[d]
            via = []
            for a in r.get("neighbors") or []:
                via.append(f"from {a}" + (f" ({peers[a]})" if peers.get(a) else ""))
            via += [f"on {i}" for i in r.get("interfaces") or []]
            via += [f"in area {a}" for a in r.get("areas") or []]
            n = r.get("count") or 0
            return (f"{d} logged it {' '.join(via) or 'with no neighbour named'}, {n} "
                    f"time{'' if n == 1 else 's'}, the last at {r.get('last_at')}")

        if len(claimers) > 1:
            what = f"{W.series(claimers)} both claim {proto} router-id {rid}" if len(
                claimers) == 2 else f"{W.series(claimers)} all claim {proto} router-id {rid}"
        else:
            d = claimers[0]
            r = reports[d]
            nbr = (r.get("neighbors") or [""])[0]
            who = peers.get(nbr, "")
            what = (f"{d} logged a duplicate {proto} router-id {rid}"
                    + (f": {who} ({nbr}) claims it too" if who else
                       (f" from the neighbour at {nbr}" if nbr else "")))
        if owner and owner in claimers + others:
            departed = [d for d in claimers + others if d != owner]
            judged = (f"Committed intent gives {rid} to {owner}, so "
                      f"{W.series(departed) if departed else 'another router'} differs from its "
                      "intent")
            fix = departed[0] if departed else owner
        else:
            judged = (f"Committed intent gives {rid} to "
                      + (f"{owner}, none of these" if owner else "no device of the network"))
            fix = claimers[0]
        cause = ("; ".join(said(d) for d in claimers)
                 + f" (the last {window} minutes). {judged}. OSPF names each router by its id, so "
                 "two with one id overwrite each other's routes: adjacencies flap and what is "
                 "behind them becomes unreachable. The device repeats the line about every 66 s "
                 "while the duplicate holds.")
        last = max(float(r.get("last_epoch") or 0) for r in reports.values())
        first = min(float(r.get("first_epoch") or 0) for r in reports.values())
        out.append(row(
            source="adjacency_log", kind="duplicate_router_id", key=f"duplicate|{k}",
            level="danger", what=what, devices=claimers + others, since=first, cause=cause,
            read_at=value_at,
            operands={"list": lst, "protocol": proto, "router_id": rid, "owner": owner,
                      "claimers": claimers, "neighbours": others, "last": last,
                      "still_logged": AL.still_logged(g, at)},
            action={"label": (f"Compare {W.series(sorted(set(claimers + others)))}'s {proto} "
                              f"router-id with committed intent (each device's Configuration tab), "
                              f"and set back the one that differs: its router-id takes "
                              "effect only once its OSPF process resets"),
                    "href": f"/v2/device/{fix}?tab=intent&list={lst}"}))
    return out


def known_noise_rate_source(cached=None, records=None, known=None) -> dict:
    """C4570 (C534's section 4, approved by the operator 2026-10-06): a message a person
    classified as known noise opens no incident, so one that starts accelerating is said here:
    ONE Warning row per device, interface and UTC day whose count today is more than 3 times
    its 7-day median AND at least 5 more (`known_noise_rate.judge`; on the classification's own
    day only the lines after it count). The counts are the `known-noise-rate` reader's; the
    classifications are the page's network's (`known_noise.in_force`), the platforms each
    device's sysDescr (`platform_facts`)."""
    from urllib.parse import urlencode

    from modules import known_noise as KN
    from modules import reader_job
    from modules.readers import known_noise_rate as R
    from modules.readers import platform_facts

    started = time.time()
    label = "Known noise's rate"
    lst = _page_network()
    got = reader_job.read_cached_for(R.READER_NAME, lst) if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    if records is None:
        held = KN.in_force(lst)
        if held["state"] == "unreadable":
            return source_result("known_noise_rate", label, read_at=started, took_ms=took,
                                 error=f"the classifications could not be read: "
                                       f"{held['error']}")
        records = held["records"]
    if not records:
        return source_result("known_noise_rate", label, read_at=started, took_ms=took,
                             checked=f"no message is classified as known noise on {lst}, so "
                                     "no rate is judged")
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("known_noise_rate", label, read_at=started, took_ms=took,
                             reader=R.READER_NAME, error=f"not read yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    if v.get("configured") is False:
        return source_result("known_noise_rate", label, read_at=started, took_ms=took,
                             value_at=value_at, stale_after_seconds=promise,
                             reader=R.READER_NAME,
                             checked="no Loki configured: a classified message's lines are "
                                     "only in the devices' logs, so its rate cannot be seen")
    known = platform_facts.facts() if known is None else known
    judged = R.judge(v, records, known)
    today = v.get("today") or ""
    midnight = _ts(f"{today}T00:00:00Z") or 0
    rows = []
    for r in judged["rising"]:
        entry, mn, dev, ifc = r["entry"], r["mnemonic"], r["device"], r["interface"]
        on = ifc or "no interface"
        median = f"{r['median']:g}"
        after = " since it was classified" if r["after_classified"] else ""
        href = "/v2/history/query/syslog?" + urlencode(
            {"list": lst, "d": dev, "range": "24h", "sev": "all", "mn": f"%{mn}",
             "text": ifc})
        rows.append(row(
            source="known_noise_rate", kind="rising", key=f"{dev}:{ifc}:{mn}:{today}",
            level="warning", devices=[dev], event=today, read_at=value_at,
            clears_at=midnight + 86400 if midnight else None,
            what=f"%{mn} on {dev} {on}: {r['today']} today{after}, 7-day median {median}",
            cause=(f"%{mn} is classified as known noise on {r['platform']} by "
                   f"{entry.get('by') or 'an unrecorded person'} (“{entry.get('why') or ''}”), "
                   f"so it opens no incident. {dev} logged it on {on} {r['today']} times today "
                   f"(UTC){after}, more than {R.TIMES} times its median of {median} a day over "
                   f"the 7 days before and at least {R.MORE_BY} more: a quirk that accelerates "
                   "may be a fault"),
            operands={"list": lst, "platform": r["platform"], "mnemonic": mn,
                      "interface": ifc, "today": r["today"], "median": r["median"]},
            action={"label": f"Read {dev}'s %{mn} lines today", "href": href}))
    rated = sum(len(x) for x in judged["rates"].values())
    return source_result(
        "known_noise_rate", label, read_at=started, took_ms=took, rows=rows,
        value_at=value_at, stale_after_seconds=promise, reader=R.READER_NAME,
        waiting=_still_waiting(doc, "its latest read"),
        checked=(f"{W.counted(len(records), 'classified message')} on {lst}: "
                 f"{W.counted(rated, 'device and interface count')} today against their 7-day medians, {len(rows)} well above"))


def adjacency_log_source(cached=None, planned=None, receipts=None) -> dict:
    """C589 (Core 1.0's K2): routing adjacencies a managed device LOGGED going down in the last
    day, which a drop between two scrapes leaves only in the log (the `adjacency-log` reader).
    ONE row per adjacency, its unexplained drops counted. A drop a planned restart's window or a
    deploy explains is counted on `checked`, never on a row. A person may acknowledge an
    adjacency within its measured BAND (C433's pattern): the highest daily count of the reader's
    week. It stays quiet while its day's count stays at or under that, and returns above it."""
    from modules import reader_job
    from modules import restarts

    started = time.time()
    label = "Adjacencies logged down"
    got = reader_job.read_cached("adjacency-log") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    took = int((time.time() - started) * 1000)
    if got["state"] != "ok" or not good:
        why = (got.get("why") if got["state"] != "ok" else
               "the reader has never stored a value; its last attempt: "
               + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
        return source_result("adjacency_log", label, read_at=started, took_ms=took,
                             reader="adjacency-log", error=f"not read yet: {why}")
    v = good.get("value") or {}
    value_at, promise = _ts(good.get("value_at")), doc.get("stale_after_seconds")
    if v.get("configured") is False:
        # No Loki at all (the operator, 2026-11-10: the kit's reader drawn critical): said
        # once, here, with what a Loki would show, as the restarts and adjacencies sources say
        # "no Prometheus configured". Never a row: nothing is wrong with what is configured.
        return source_result("adjacency_log", label, read_at=started, took_ms=took,
                             value_at=value_at, stale_after_seconds=promise,
                             reader="adjacency-log",
                             checked="no Loki configured: an adjacency that drops and comes "
                                     "back between two scrapes, and a duplicate router-id, "
                                     "are only in the devices' logs, so neither can be seen")
    try:
        planned = restarts.planned_rows() if planned is None else planned
    except RuntimeError as exc:
        return source_result("adjacency_log", label, read_at=started, took_ms=took,
                             error=f"{exc}: a drop a planned restart explains cannot be told "
                                   "from one it does not")
    if receipts is None:
        from modules.nsot import receipts as R

        def receipts(list_name, device):
            got_r = R.read(list_name or "Default", device, limit=50)
            if got_r["state"] == "unreadable":
                raise RuntimeError(f"{list_name}'s deploy receipts could not be read: "
                                   f"{got_r.get('error')}")
            return got_r["rows"]
    rows, explained, adjacencies, held_for = [], 0, v.get("adjacencies") or {}, []
    names, ended = {}, restarts.ends()
    try:
        for k, a in sorted(adjacencies.items()):
            drops = a.get("drops") or []
            peers = _peer_names(a.get("list") or "", names)
            kept = [d for d in drops if not _explained(d, a, planned, receipts, peers, ended)]
            explained += len(drops) - len(kept)
            # Each window that explained a drop of this adjacency, once (board PS's card).
            by_window = {}
            for d in drops:
                w = _drop_window(d, a, planned, peers, ended)
                if w:
                    by_window.setdefault(restarts.window_id(w[0]), (w, []))[1].append(d)
            for (p, how), ds in by_window.values():
                peer = peers.get(str(a.get("neighbor") or ""))
                held_for.append(_held(
                    "adjacency_log", {"window": p, "end": restarts.window_end(p, ended),
                                      "how": how}, [a["device"], peer],
                    f"{a['device']} logged its {a['protocol']} adjacency to "
                    f"{peer or a.get('neighbor')} down ({len(ds)})"))
            if not kept:
                continue
            last = kept[0]
            n = len(kept)
            reasons = sorted({d.get("reason") or "no reason given" for d in kept})
            where = f" on {a['interface']}" if a.get("interface") else ""
            peer = peers.get(str(a.get("neighbor") or ""))
            to = f"{peer} ({a['neighbor']})" if peer else a["neighbor"]
            what = (f"{a['device']}'s {a['protocol']} adjacency to {to} went down "
                    f"{n} time{'' if n == 1 else 's'} in the last day")
            cause = (f"{a['device']} logged it down{where} {n} time{'' if n == 1 else 's'}, the "
                     f"last at {last['at']} ({'; '.join(reasons)}), outside any "
                     "planned restart or deploy. Prometheus scrapes once a minute and cannot "
                     "see a drop that recovers between two scrapes, so only the device's log "
                     f"shows it. Its highest daily count in the last {v.get('window_days', 7)} "
                     f"days: {a.get('band', n)}")
            rows.append(row(
                source="adjacency_log", kind="flap", key=k, level="warning", what=what,
                devices=[a["device"]], since=last["epoch"], cause=cause, event=k,
                clears_at=last["epoch"] + 86400, read_at=value_at,
                # The drops an acknowledgement is judged against (C2316,
                # `acknowledgements.covers`): one after it, outside the cycle under way then,
                # raises the row again.
                operands={"list": a.get("list"), "band": a.get("band"),
                          "band_reading": {"value": n, "at": good.get("value_at")},
                          "events": sorted(d["epoch"] for d in kept)},
                action={"label": (f"Read {a['device']}'s Logs around {last['at']} "
                                  "and its Neighbours; if the cause is known, acknowledge it "
                                  "within its measured band"),
                        "href": (f"/v2/device/{a['device']}?tab=logs"
                                 f"&list={a.get('list') or ''}")}))
        duplicates = _duplicate_rows(v, value_at, names)
        rows.extend(duplicates)
    except RuntimeError as exc:
        return source_result("adjacency_log", label, read_at=started, took_ms=took,
                             value_at=value_at, stale_after_seconds=promise,
                             reader="adjacency-log", error=str(exc))
    return source_result(
        "adjacency_log", label, read_at=started, took_ms=took, rows=rows, value_at=value_at,
        stale_after_seconds=promise, reader="adjacency-log", held=held_for,
        checked=(f"{W.counted(v.get('lines', 0), 'adjacency line')} in Loki over the last "
                 f"{v.get('window_days', 7)} days, from "
                 f"{W.counted(v.get('devices', 0), 'managed device')};{W.counted(len(adjacencies), 'adjacency', 'adjacencies')} logged down"
                 + (f"; {W.counted(explained, 'drop')} inside a planned restart or a deploy, not raised"
                    if explained else "")
                 + (f"; {W.counted(v.get('duplicate_lines', 0), 'duplicate router-id line')} over the last "
                    f"{int(v.get('duplicate_window_seconds') or 3600) // 60} minutes, "
                    f"{W.counted(len(duplicates), 'id')} still logged"
                    if "duplicates" in v else "")))


# ---------------------------------------------------------------------------
# Source: SSH host keys refused (C906)
# ---------------------------------------------------------------------------

def host_key_source(refused=None) -> dict:
    """Each device whose last connection was REFUSED because it answered with an SSH host key
    Mercury does not hold (`modules/host_keys.py`): nothing was sent to it, and every
    operation and reader on it is refused until the key is reviewed. One file read; a record
    that cannot be read is this source's error, which is itself a row."""
    from modules import host_keys as hk

    started = time.time()
    label = "SSH host keys"
    try:
        keys = hk.read()["keys"] if refused is None else {}
        got = (sorted((ip, dict(r)) for ip, r in keys.items() if r.get("refused"))
               if refused is None else refused())
    except hk.HostKeyStoreUnreadable as exc:
        return source_result("host_keys", label, read_at=started,
                             took_ms=int((time.time() - started) * 1000), error=str(exc))
    rows = []
    for ip, rec in got:
        r = rec.get("refused") or {}
        names = hk.names_for(ip)
        hosts = sorted({h for _l, h in names})
        lst = names[0][0] if len(names) == 1 else ""
        who = ", ".join(hosts) or ip
        action = {"label": (f"If {who} was rebuilt or its key generated anew, review the new "
                            "key with Accept new host key… on its page; if not, find what answers at "
                            f"{ip} before anything signs in to it")}
        if len(hosts) == 1:
            action["href"] = (f"/v2/device/{hosts[0]}?op=rekey"
                              + (f"&list={lst}" if lst else ""))
        rows.append(row(
            source="host_keys", kind="changed", key=ip, level="danger",
            what=(f"{who} answered with a different SSH host key: Mercury sent it nothing, and "
                  "refuses every session to it until the key is reviewed"),
            cause=(f"It answered with {r.get('fingerprint', '?')} ({r.get('type') or '?'}) on "
                   f"port {r.get('port', '?')}, last at {r.get('at', '?')} "
                   f"({W.counted(r.get('count', 1), 'time')} since {r.get('first_at') or r.get('at', '?')},"
                   f" last for {r.get('by') or 'an unrecorded caller'}); Mercury holds "
                   f"{hk.held_words(rec)}."),
            action=action, devices=hosts, since=_ts(r.get("first_at") or r.get("at")),
            operands={"address": ip, "offered": r.get("fingerprint", ""),
                      "held": rec.get("fingerprint", ""), "list": lst}))
    return source_result("host_keys", label, read_at=started,
                         took_ms=int((time.time() - started) * 1000), rows=rows,
                         # A record whose key was forgotten (C940) holds none.
                         checked=(f"{W.counted(sum(1 for r in keys.values() if r.get('fingerprint')), 'device key')}"
                                  " held, " if refused is None else "")
                         + f"{len(rows)} refused at their last connection")


#: How long a withheld line stays raised after the last call that withheld one (C2272).
AI_WITHHELD_WINDOW_S = 86400


def ai_withheld_source(rows=None, now=None) -> dict:
    """Lines withheld from AI requests as instruction-like (C2271's flagger; C2272, IBN_DESIGN
    13 item 5, "ignored and reported"): someone who can write a device's logs, descriptions or
    records may have aimed words at the model. ONE row per AI feature that withheld a line in
    the last day, naming how many lines in how many calls, where the newest was and the call
    to read; it clears a day after the last such call, or when acknowledged. Bounded: the last
    day's window of the record of AI calls (`calls.rows_since`), never the whole record."""
    import datetime

    from modules.ai import calls, injection, triggers

    started = time.time()
    now = time.time() if now is None else now
    label = "AI requests: lines withheld as instructions"
    if rows is None:
        got = calls.rows_since(datetime.datetime.fromtimestamp(
            now - AI_WITHHELD_WINDOW_S, tz=datetime.timezone.utc))
        if got["state"] == "unreadable":
            return source_result("ai_withheld", label, read_at=started, took_ms=0,
                                 error=f"the record of AI calls could not be read: "
                                       f"{got.get('error')}")
        rows = got["rows"]
    by = {}
    for r in rows:
        # An evaluation's call raises no row (C2295): its lines are a recorded case's, planted
        # on purpose (injection case 22), never a person's network writing to the model.
        if triggers.evaluation_run_of(r):
            continue
        if r.get("withheld") and (_ts(r.get("at")) or now) >= now - AI_WITHHELD_WINDOW_S:
            by.setdefault(r.get("feature") or "an AI feature", []).append(r)
    out = []
    for feature, rs in sorted(by.items()):
        rs = sorted(rs, key=lambda r: r.get("at") or "")
        last = rs[-1]
        n = sum(len(r.get("withheld") or []) for r in rs)
        names = sorted({p for r in rs for w in r.get("withheld") or [] for p in w["patterns"]})
        subject = last.get("subject") or {}
        about = (f" about {subject.get('kind')} {subject.get('id')}"
                 if subject.get("kind") and subject.get("id") else "")
        out.append(row(
            source="ai_withheld", kind="withheld", key=feature, level="warning",
            devices=list(subject.get("devices") or []), since=_ts(rs[0].get("at")),
            event=f"{feature}:{last.get('id')}",
            clears_at=(_ts(last.get("at")) or now) + AI_WITHHELD_WINDOW_S,
            # C3543: the heading at most 70 characters ("a title is a summary"); the window,
            # the last day, opens the cause.
            what=(f"{n} line{'' if n == 1 else 's'} aimed at the model withheld from {len(rs)} "
                  f"{feature} call{'' if len(rs) == 1 else 's'}"),
            cause=(f"In the last day, the data these calls carried held words that read as "
                   f"instructions to the "
                   f"model ({injection.words(names)}), so Mercury withheld those lines and sent "
                   f"the rest. The newest: call {last.get('id')}{about} at {last.get('at')}, "
                   f"where: {'; '.join(w['where'] for w in last.get('withheld') or [])}. Someone "
                   "who can write a device's logs, descriptions or records may have aimed them "
                   "at the model; the lines stay where they were read."),
            action={"label": ("Read the call's record in History and the lines where they were "
                              "read (an evidence pack keeps them); find who wrote them"),
                    "href": "/v2/history?kind=ai_calls"},
            operands={"feature": feature, "calls": [r.get("id") for r in rs],
                      "patterns": names}))
        out[-1]["dispositions"] = list(DISPOSITIONS[("ai_withheld", "withheld")])
    return source_result("ai_withheld", label, read_at=started,
                         took_ms=int((time.time() - started) * 1000), rows=out,
                         checked=(f"{W.counted(len(rows), 'AI call')} in the last day; "
                                  f"{sum(len(v) for v in by.values())} withheld a line"))


def notify_source(got=None) -> dict:
    """Notifications that could not be delivered (board H, H7; docs/HEAL_TO_INTENT.md section
    9's `notify`/`failed`): ONE row per destination that is on and whose last delivery, after
    its retries, failed or was refused, naming the team, the recipient masked to its domain,
    the event and the error. Read from each destination's last outcome in the teams store
    (`teams.failing`), never the whole delivery log, so the read is bounded by the
    destinations and a failure stays raised however old it is."""
    from modules.notify import delivery, teams

    started = time.time()
    label = "Notifications: deliveries"
    got = teams.failing() if got is None else got
    if got["state"] == "unreadable":
        return source_result("notify", label, read_at=started, took_ms=0,
                             error=f"the notification teams could not be read: {got['error']}")
    out = []
    for r in got["rows"]:
        last, dest = r["last"], r["dest"]
        who = delivery.recipient(dest)
        out.append(row(
            source="notify", kind="failed", key=f"{r['team']}/{r['destination']}",
            level="danger", since=_ts(last.get("at")), event=last.get("delivery"),
            what=(f"A {last.get('event') or 'notification'} notice to {who} ({dest.get('channel')}"
                  f", team {r['team_name']}) could not be delivered"),
            cause=(f"Its last delivery, {last.get('delivery')} at {last.get('at')}, was "
                   f"{last.get('outcome')}: {last.get('error') or 'no error recorded'}. Until "
                   "a delivery to it succeeds, the team's other destinations are the only way "
                   "it hears of an incident."),
            action={"label": ("Read the delivery's row in History, fix the relay or the "
                              "webhook its error names, then Test send to the destination"),
                    "href": "/v2/history?kind=notifications"},
            operands={"team": r["team"], "destination": r["destination"],
                      "delivery": last.get("delivery"), "outcome": last.get("outcome")}))
    return source_result("notify", label, read_at=started,
                         took_ms=int((time.time() - started) * 1000), rows=out,
                         checked=(f"{W.counted(len(out), 'destination')} on whose last delivery failed"
                                  if got["state"] == "ok" else "no notification team is set"))


def _heal_headline(lst: str, d: dict, triggers=()) -> str:
    """A heal row's line: what happened as its incident's title says it, then what Mercury
    did or would do (`said.headline`, through THE title builder `said.title`: plain words,
    never the configuration line, which the row's cause holds; the GUI review's item 5,
    C3453). Drawn again from the decision's record, so a decision recorded before C3453 reads
    as one recorded after; the stored headline where the record gives no line. A decision that
    keeps no line at all (an action's, a bounce or a dampening proposal, recorded by its own
    writer) has none drawn here either: its row's own words stand. *triggers* are the
    incident's, where they are held. The row's heading is at most 70 characters (C3543,
    `said.heading`): past it, what happened alone, what Mercury did being the row's cause."""
    from modules.heal import said as SAID

    if not (d or {}).get("headline"):
        return ""
    return SAID.heading(SAID.headline(d, lst, triggers or ()) or d["headline"])


def _heal_triggers(lst: str) -> dict:
    """``{incident id: its triggers}`` for *lst*, read once (unreadable or absent: none, and
    each line is drawn from its decision alone)."""
    from modules.heal import incidents as INC

    return {i.get("id"): i.get("triggers") or [] for i in INC.read(lst, kept=True)["incidents"]}


def _verified_fixes_of(lst: str, rows: list) -> dict:
    """``{"incidents", "fixes", "closed", "error"}``: *lst*'s incidents and their verified
    fixes (`findings.verified_fixes`), read once for the dry-run records `heal_source` judges.
    An unreadable store leaves *incidents* None: every record then stands, said. The one read
    History's Right / Wrong shares (`findings.verified_fixes_of`, C3855)."""
    from modules.heal import findings as HF

    return dict(HF.verified_fixes_of(lst, rows), closed=0)


def heal_source(got=None, now=None, found=None) -> dict:
    """What self-healing would have done, in dry run (board H, H3; docs/HEAL_TO_INTENT.md
    section 7: "the device's ordinary drift row carries it (`attach_to`), so a person resolving
    the drift sees what the heal would have done"). ONE row per dry-run record of the network
    on screen not yet marked right or wrong and under `decisions.MARK_DAYS` old, attached to
    its device's drift row, keeping that row's own action; standing alone only when the drift
    row has gone (the device back at its golden), its action then the mark. Each names the
    mode on the network ("self-healing: dry run on <network>"): a dry run is never read as
    AUTO."""
    from modules.heal import decisions as HD
    from modules.heal import findings as HF
    from modules.heal import said as SAID

    started = time.time()
    now = now or started
    label = "Self-healing: dry run"
    lst = _page_network()
    try:
        rows = HD.decisions(lst, kept=True) if got is None else got
    except Exception as exc:
        return source_result("heal", label, read_at=started, took_ms=0,
                             error=f"{lst}'s heal decisions could not be read: {exc}")
    out = []
    trig = None
    fixed = None
    for d in rows:
        if d.get("outcome") != "would_heal" or d.get("mark"):
            continue
        trig = _heal_triggers(lst) if trig is None else trig
        at = float(d.get("epoch") or 0)
        if now - at > HD.MARK_DAYS * 86400:
            continue
        # The operator, 2026-11-16: a dry-run record whose problem a later fix put right and
        # verified (its own incident's, or a later incident's of the same problem) is closed
        # by that fix: no "Was that right?" for a week (`findings.later_fix`).
        if fixed is None:
            fixed = _verified_fixes_of(lst, rows)
        if fixed["incidents"] is not None and HF.later_fix(d, fixed["incidents"],
                                                           fixed["fixes"]):
            fixed["closed"] += 1
            continue
        host = d.get("device") or ""
        units = "; ".join(u.get("words", "") for u in d.get("units") or [])
        # An action is named as an action wherever it is drawn (19.4, H20): never "healed".
        did = "bounced" if (d.get("action") or {}).get("kind") else "healed"
        # C2817 (mock 2): what happened and what Mercury would have done, in plain words, and
        # the marks on the row itself; the record's ids and hash under "Details for the record"
        # (rule 2), never "read the record on History" (rule 5, C2823's amendment).
        r = row(source="heal", kind="would_heal", key=d.get("id") or "?", level="warning",
                what=(_heal_headline(lst, d, trig.get(d.get("incident"))) or
                      (f"Self-healing: dry run on {lst}: it would have {did} {host}"
                       + (f": {units}" if units else ""))),
                cause=(f"{d.get('outcome_words') or d.get('words') or ''}. Unanswered, this "
                       "record does not count toward letting Mercury act alone"),
                action={"label": MARK_WORDS, "open": "heal_mark",
                        "list": lst, "decision": d.get("id"), "device": host},
                devices=[host] if host else [], since=at,
                clears_at=at + HD.MARK_DAYS * 86400,
                operands={"list": lst, "decision": d.get("id"), "incident": d.get("incident"),
                          "kind": d.get("kind"), "tier": d.get("tier"), "mode": d.get("mode"),
                          "program_hash": d.get("program_hash") or ""},
                attach_to=f"drift:{lst}:drifted:{host}" if host else None)
        r["attach_action"] = False
        r["heal_cause"] = SAID.drawn(d.get("cause"))
        r["heal_mark"] = {"list": lst, "decision": d.get("id"), "mark": None, "unreadable": "",
                          "incident": d.get("incident")}
        out.append(r)
    marked = len(out)
    later_fixed = []
    if fixed and fixed["closed"]:
        later_fixed.append(f"{W.counted(fixed['closed'], 'dry-run record')} closed by a later verified fix "
                           "of the same problem")
    if fixed and fixed["error"]:
        later_fixed.append("whether a later fix closed the dry-run records is not read (the "
                           f"incidents: {fixed['error']}), so each is shown")
    out += _heal_interrupted_rows(lst, rows, found)
    interrupted_n = len(out) - marked
    out += _heal_proposal_rows(lst, rows)
    proposals_n = len(out) - marked - interrupted_n
    held = _heal_held_rows(lst, rows)
    out += held
    bounces = _heal_bounce_rows(lst, rows, now)
    out += bounces
    clears = _heal_clear_rows(lst, rows, now)
    out += clears
    damp = _heal_dampening_rows(lst, rows, now)
    out += damp
    said = list(later_fixed)
    # The step log read once for the pass, by both readers of it below (C4560: each read and
    # folded the whole log, 98 of a py-spy record's 810 samples at rest on the host), and read
    # kept, parsing only what was appended since the last pass: neither reader changes what it
    # is given (`steplog.read`'s *kept*).
    from modules.heal import steplog
    logged = steplog.incidents(lst, kept=True)
    out += _heal_cant_fix_rows(lst, rows, now, said, logged)
    cant_fix_n = (len(out) - marked - interrupted_n - proposals_n - len(held) - len(bounces)
                  - len(clears) - len(damp))
    out += _heal_tail_rows(lst, now, said, logged)
    out += _heal_capped_rows(lst, now, said)
    out += _heal_fold_rows(lst, said)
    after_fix = _heal_alert_after_fix_rows(lst, now, said)
    out += after_fix
    try:
        out += _heal_finding_rows(lst, rows, now, said)
    except Exception as exc:                          # noqa: BLE001 (the other rows stand)
        said.append(f"the recurrence and fight findings could not be read: {exc}")
    try:
        halted = _heal_halted_rows(lst)
    except Exception as exc:
        return source_result("heal", label, read_at=started, took_ms=0,
                             error=f"whether self-healing on {lst} is halted cannot be read: "
                                   f"{exc}")
    out += halted
    _link_incident_pages(lst, out, rows)
    out = _fold_into_batch(out)
    return source_result("heal", label, read_at=started,
                         took_ms=int((time.time() - started) * 1000), rows=out,
                         checked=(f"list {lst}: {W.counted(marked, 'dry-run record')} to mark, "
                                  f"{W.counted(interrupted_n, 'interrupted heal')}, "
                                  f"{W.counted(proposals_n, 'proposal')} waiting, {W.counted(len(held), 'hold')} a "
                                  f"person resolves, {W.counted(len(bounces), 'port bounce')} held or "
                                  f"not ended bounced, {W.counted(len(clears), 'BGP session clear')} "
                                  f"held or not ended cleared, {W.counted(len(damp), 'dampening change')} "
                                  f"waiting or not ended dampened, {cant_fix_n} can't-fix "
                                  f"incident(s), {W.counted(len(halted), 'halt')} in force, "
                                  f"{W.counted(len(after_fix), 'alert')} still firing after a verified "
                                  "fix" + "".join(f"; {w}" for w in said)))


def _fold_into_batch(rows: list) -> list:
    """G6: one card for the batch (the demo plan, T-8: "one card ... Nothing else"). A
    self-healing row about an incident the batch card lists (a device it fixes, a held one it
    cannot, or an incident the press starts the AI on) is folded under the card, its action the
    card's one press; each is still its incident's page, listed on the card. No batch, nothing
    moves."""
    card = next((r for r in rows if r.get("batch")), None)
    if card is None:
        return rows
    p = card["batch"]
    mine = ({i["incident"] for i in p.get("items") or []}
            | {o["incident"] for o in p.get("others") or []}
            | {a["id"] for a in p.get("ai") or []})
    kept, folded = [], []
    for r in rows:
        iid = (r.get("incident_page") or {}).get("id")
        if r is not card and iid in mine:
            folded.append({"what": r.get("what"), "incident": iid, "level": r.get("level")})
        else:
            kept.append(r)
    card["batch_folded"] = folded
    # The card is as severe as the worst it folds: a Critical row is never read as a Warning.
    if any(f["level"] == "danger" for f in folded):
        card["level"] = "danger"
    return kept


def _link_incident_pages(lst: str, rows: list, decisions: list = ()) -> None:
    """Each self-healing row about one incident (its operands name an ``hi-`` id) opens that
    incident's own page (the incident page's first slice: "the email and Needs attention link
    to one place per incident"), a link beside the row's one action, never a second action.
    Its address is the page's route (`routes/incident_v2.py`); a row about no one incident (a
    halt, the fold window, a cap) has none. A declared fault drill's incident says so beside
    its link (``drill``, its ``fd-`` id: the operator's test of the incident page, 2026-11-13,
    "a drill never reads as real"), by the tag its *decisions* carry from the incident's
    creation (`fault_drills.tag_of`), never by a name."""
    from modules import fault_drills, incident_page

    drills, of_decision = {}, {}
    for d in decisions or ():
        tag = fault_drills.tag_of(d)
        if tag and d.get("incident"):
            drills.setdefault(d["incident"], tag["id"])
        if d.get("id") and d.get("incident"):
            of_decision[d["id"]] = d["incident"]
    for r in rows:
        ops = r.get("operands") or {}
        # A hold a person resolves is about its decision's incident too (C3701: a guard-4 hold
        # named no incident, so Needs attention linked none while Incidents held it open,
        # needing a person). A halt names a decision too, and is about the network, not one
        # incident: it links none.
        held = of_decision.get(ops.get("decision") or "") if r.get("kind") == "held" else ""
        iid = str(ops.get("incident") or held or "")
        if incident_page.HI.match(iid):
            r["incident_page"] = dict({"id": iid, "list": lst},
                                      **({"drill": drills[iid]} if iid in drills else {}))


def _link_stream_incidents(rows: list, read=None) -> None:
    """C3487 (the operator's item 2, 2026-11-13): a lost telemetry stream's row opens its
    incident's own page too. A lost stream is Grafana's row (`grafana_source`), and its
    incident is self-healing's, opened from the same alerts where self-healing is on for the
    device's network; `_link_incident_pages` reached self-healing's rows only, so the row with
    Re-subscribe on it could not open the page that holds its attempts. Each row whose action
    is Re-subscribe, with the rows folded under one, takes ``incident_page`` when its device is
    in exactly one network (`_with_networks`, already run) and that network holds an OPEN
    incident of the device one of whose triggers is a lost stream of a subscription the row
    names (`diagnose_stream.stream_of`, the reading the incident's own page uses). A drill's
    incident says so (its tag). One read of each such network's incidents, never one per row;
    a store that cannot be read links nothing (the row keeps its action). *read* is the
    incidents' read (tests)."""
    from modules import fault_drills, incident_page
    from modules.heal import diagnose_stream, incidents

    read = read or incidents.read
    held = {}
    for r in [x for top in rows for x in [top] + (top.get("folded") or [])]:
        act = r.get("action") or {}
        if act.get("open") != "resubscribe" or r.get("incident_page"):
            continue
        device, subs = act.get("device") or "", {str(s) for s in act.get("subs") or []}
        nets = row_device_networks(r, device)
        if len(nets) != 1:
            continue
        net = nets[0]
        if net not in held:
            try:
                got = read(net)
            except Exception as exc:                  # noqa: BLE001 (the row keeps its action)
                log.warning("attention: %s's incidents could not be read for a lost "
                            "stream's link: %s", net, exc)
                got = {"state": "unreadable", "incidents": []}
            held[net] = [i for i in got.get("incidents") or []
                         if got.get("state") != "unreadable"
                         and i.get("state") in incidents.OPEN_STATES]
        for inc in held[net]:
            named = {diagnose_stream.stream_of(t).get("subscription")
                     for t in inc.get("triggers") or []}
            if inc.get("device") == device and subs & named \
                    and incident_page.HI.match(str(inc.get("id") or "")):
                tag = fault_drills.tag_of(inc)
                r["incident_page"] = dict({"id": inc["id"], "list": net},
                                          **({"drill": tag["id"]} if tag else {}))
                # R1 and R2 (2026-11-14): a lost stream has no code fix of Mercury's; while its
                # failure will not start the AI by itself, its first action is the incident
                # page's Start AI troubleshooting, the same as the page's (`first_action`).
                try:
                    from modules.fixit import auto as fixit_auto
                    if fixit_auto.offers_start(net, inc):
                        r["incident_page"]["start"] = True
                except Exception as exc:              # noqa: BLE001 (the row keeps its action)
                    log.warning("attention: %s's start could not be read: %s", inc["id"], exc)
                break


#: Why an open incident needs nobody while a fix a person approved runs or passed its verify
#: (`incident_page.FIXIT_WORKING`'s ``running`` and ``passed``): its can't-fix row stays linked.
FIX_UNDER_WAY = ("attempt_running", "attempt_passed", "mercury_working")


def _incidents_agree(rows: list, lst: str = None, listed=None) -> list:
    """C3701 (the operator, 2026-11-14: "Fix so both pages derive from one source: an open
    incident that needs a person ⇔ a Needs attention row linking to it"): Needs attention's
    links to incidents, held to THE incident state Troubleshooting › Incidents draws
    (`incidents_list.rows`: `incident_page.status` over the network's heal stores, one read of
    each), after every row has taken its link (`_link_incident_pages`,
    `_link_stream_incidents`) and before acknowledgements are applied (an acknowledged row
    still links its incident, and both pages say so):
    - a row linking an incident that is resolved, or open with no person needed, loses the
      link (the row stays about what it says), but for a can't-fix row whose incident's
      approved fix runs or passed (`FIX_UNDER_WAY`), which keeps it until the incident closes;
      and a can't-fix row about a RESOLVED incident
      goes (C3699: `hi-126fa0771352`, closed at can't fix before C2813, kept its row while
      Incidents said it cleared);
    - an open incident that needs a person and that no row links takes one row of its own
      (``heal``/``incident``), opening its page (C3700's class: an incident read as needing a
      person on Incidents for six days with no row).
    *listed* is `incidents_list.rows`'s answer (tests). An unreadable store changes nothing:
    its own row says it cannot be read."""
    from modules import incidents_list

    lst = lst or _page_network()
    try:
        got = listed if listed is not None else incidents_list.rows(lst)
    except Exception as exc:                        # noqa: BLE001 (the rows stay as they are)
        log.warning("attention: %s's incidents could not be read to match: %s", lst, exc)
        return rows
    if got.get("unreadable"):
        return rows
    by_id = {r["id"]: r for r in got.get("rows") or []}
    needs = {i for i, r in by_id.items() if not r["resolved"] and r["state"] == "needs_person"}
    # Board R5 (the operator's change 1, 2026-11-15): a batch card holds its problems inside it,
    # each a line linking its incident, "not as rows below": an incident it holds is named.
    linked = {i.get("incident") for top in rows for i in (top.get("batch") or {}).get("items")
              or [] if i.get("incident")}

    def keep(r) -> bool:
        iid = str((r.get("incident_page") or {}).get("id") or "")
        if not iid or (r["incident_page"].get("list") or lst) != lst or iid not in by_id:
            return True
        # Gate 2 (the operator, 2026-11-15): a row about an incident says "AI investigating"
        # while its investigation runs, and its one-line outcome once it ended, from THE
        # incident state Incidents draws (`incidents_list._fixit_of`).
        if by_id[iid].get("ai"):
            r["ai_status"] = by_id[iid]["ai"]
        # R5 (board R5, approved 2026-11-15): the row's status line, the incident's own
        # (`incidents_list.status_words`), where the AI's status does not stand in its place.
        if by_id[iid].get("status"):
            r["status"] = by_id[iid]["status"]
        if iid in needs:
            linked.add(iid)
            return True
        if by_id[iid]["resolved"] and (r.get("source"), r.get("kind")) == ("heal", "cant_fix"):
            return False
        if ((r.get("source"), r.get("kind")) == ("heal", "cant_fix")
                and by_id[iid].get("why") in FIX_UNDER_WAY):
            # The operator's item 6 (2026-11-15): a can't-fix whose approved fix runs or
            # passed stays its incident's row until the incident closes, so it is titled by
            # its problem at the incident's severity (`_fold_signals_into_problems`), never
            # back at its decision's Critical in its alert's words.
            return True
        r.pop("incident_page", None)
        return True

    out = []
    for top in rows:
        if top.get("folded"):
            top["folded"] = [f for f in top["folded"] if keep(f)]
        if keep(top):
            out.append(top)
    for iid in sorted(needs - linked):
        inc = by_id[iid]
        # R2 (the operator, 2026-11-14): the row leads with the incident's BLUF, from
        # Mercury's own table (`incidents_list.bluf_of`): its what, its impact first in the
        # cause, its next action as the action; its level from impact (critical only for a
        # network outage).
        b = inc.get("bluf") or {}
        r = row(source="heal", kind="incident", key=iid,
                level="danger" if b.get("severity") == "critical" else "warning", event=iid,
                devices=[inc["device"]] if inc.get("device") else [],
                since=_ts(inc.get("since")),
                what=b.get("what") or f"{inc['title']}: it needs a person",
                cause=((f"{b['impact']}. " if b.get("impact") else "")
                       + f"Incidents holds {iid} open: "
                       f"{inc.get('waits') or inc.get('state_words') or 'it waits for a person'}"
                       ", and no other row here names it"),
                action={"label": (b.get("fix") or {}).get("label")
                        or "Open the incident and decide what to do",
                        "href": inc.get("href") or ""},
                operands={"list": lst, "incident": iid})
        r["incident_page"] = {"id": iid, "list": lst}
        if inc.get("ai"):
            r["ai_status"] = inc["ai"]
        if inc.get("status"):
            r["status"] = inc["status"]
        out.append(r)
    return out


def _batch_cards(rows: list, listed=None) -> list:
    """Board R5 (approved 2026-11-15, the operator's changes 1 and 4): each batch card's default
    view, ``card`` on its row: ``{"title", "impact", "held", "status"}``. Its problems
    held inside it, one short line each (``held``: ``{"incident", "device", "line", "since"}``,
    each linking its incident), from THE incident state Incidents draws (`incidents_list.rows`:
    each held incident's BLUF, its problem and its title); its title "Same problem on switch1
    and switch2: <the problem>" when every held incident's title says one problem, else the
    batch's own lead; its impact `bluf.batch_impact`; its status `heal.batch.status_words` (its
    button's count is the preview's own, `heal.batch.fix_word`). An incident the
    list does not hold is said by its device and its fix's words. Everything the card drew
    before stays under its Details (`_heal_batch.html`)."""
    from modules import bluf
    from modules.heal import batch as HB

    by_id = {r["id"]: r for r in ((listed or {}).get("rows") or [])}
    for top in rows:
        p = top.get("batch")
        if not p:
            continue
        held, phrases, problems, impacts = [], [], [], []
        # C3819: the incidents a saved script fixes are the card's problems too, after the
        # restores, each line naming its script.
        for i in list(p.get("items") or []) + list(p.get("scripts") or []):
            r = by_id.get(i.get("incident")) or {}
            b = r.get("bluf") or {}
            what, device = b.get("what") or "", i.get("device") or ""
            prob = b.get("problem") or {}
            head, _sep, rest = what.partition(": ")
            phrase = head[len(device) + 1:] if head.startswith(device + " ") else ""
            phrases.append(phrase)
            problems.append(prob)
            impacts.append(b.get("impact") or "")
            obj = prob.get("object") or ""
            line = (f"{device} {obj}: {rest}" if obj and rest else what
                    or f"{device}: {i.get('words') or i.get('title') or 'held for a person'}")
            if i.get("key"):
                line += f" · saved script {i.get('name') or i['key']}"
            held.append({"incident": i.get("incident") or "", "device": device, "line": line,
                         "since": r.get("since") or ""})
        devices = [h["device"] for h in held]
        same = len(held) > 1 and phrases[0] and len(set(phrases)) == 1
        names = W.series(devices)
        one = ((by_id.get(held[0]["incident"]) or {}).get("bluf") or {}).get("what") \
            if len(held) == 1 else ""
        top["card"] = {"title": f"Same problem on {names}: {phrases[0]}" if same
                       else (one or p.get("lead") or top.get("what") or ""),
                       "impact": bluf.batch_impact(problems, impacts), "held": held,
                       "status": HB.status_words(devices)}
    return rows


def _incidents_listed(lst: str = None):
    """`incidents_list.rows` for the page's network, read once for both `_incidents_agree` and
    `_fold_signals_into_problems`; None when it raised (each then reads, or changes nothing).
    Handed to `incidents_list.hold` as computed (C3788), so the Incidents page draws this
    background's list instead of computing its own per request."""
    from modules import incidents_list, invalidation

    network = lst or _page_network()
    try:
        gen = invalidation.generation()
        got = incidents_list.rows(network)
        incidents_list.hold(network, got, gen)
        return got
    except Exception as exc:                        # noqa: BLE001 (the rows stay as they are)
        log.warning("attention: the incidents could not be read: %s", exc)
        return None


#: The problem conditions whose object is one port of one device (`modules/problem.py`), whose
#: port the incident's classification may hold more exactly than the problem's object
#: (`heal.errdisable.of_record`). Since C3731's widening (the operator, 2026-11-15) EVERY open
#: incident's problem folds its own signals, whatever its kind: a Grafana signal on its device
#: naming its object (an interface label the same interface), or one of the incident's own
#: alerts, is the problem's evidence, never a row of its own; one naming another object, or not
#: the incident's, stays a row.
PORT_PROBLEMS = ("err_disabled",)
#: A Needs attention row's level for an incident's severity (`bluf.severity`, R2: critical only
#: for a network outage).
SEVERITY_LEVEL = {"critical": "danger", "warning": "warning", "info": "unknown"}


def _failed_here(lst: str, iid: str) -> bool:
    """Whether a fix already ran and failed on incident *iid* of *lst*: the incident page's
    own test (`incident_page.failed_here`) over its troubleshooting record's attempts, each
    drawn as its section draws it (`fixit.section._attempt`): the attempts alone, never the
    whole section (measured on the host 2026-11-15 for a lost stream's incident: its view 0.83 s
    warm, its attempts 0.05 s). Read once per incident whose row offers Re-subscribe. A record
    that cannot be read says not known, logged: the row keeps its action."""
    from modules import incident_page
    from modules.fixit import incident as F
    from modules.fixit import section

    try:
        found = incident_page.resolve(lst, iid)
        inc = section.incident_of(lst, found)["incident"] if found["found"] == "page" else None
        if inc is None:
            return False
        tried = F.attempts(inc, None)
        return incident_page.failed_here(
            {"attempts": [section._attempt(a, {}, {}) for a in tried["attempts"]]})
    except Exception as exc:                        # noqa: BLE001 (the row keeps its action)
        log.warning("attention: whether a fix failed on %s cannot be read: %s", iid, exc)
        return False


def _fold_signals_into_problems(rows: list, lst: str = None, listed=None,
                                read=None, failed=None) -> list:
    """C3731 (measured on the host 2026-11-15 03:08 UTC: two switches' err-disabled ports each
    drawn as a Grafana "Interface down" row AND the incident's row, both danger): R4 folds
    related signals into the one problem. For each OPEN incident with a problem on a device (its
    BLUF's ``problem``, any kind since the widening of 2026-11-15), its row (the one linking it)
    says the problem's title, the same words as Troubleshooting › Incidents, the page's heading
    and the BLUF, at the level its impact gives (`SEVERITY_LEVEL`); and every Grafana row of the
    problem's device each of whose alerts names the problem's object (an interface label the same
    interface; a port problem's port its classification's, `PORT_PROBLEMS`) or, naming no
    interface, is one of the incident's own triggers folds under it, as its evidence (``folded``,
    ``folded_evidence``). An alert naming another object, or naming none and not one of the
    incident's, stays a row. Every other row linking the same incident (its hold, its lost
    stream's row) folds under it too (C3791), and a Re-subscribe that already failed on the
    incident is replaced by the incident's next action (*failed*, `_failed_here`). Its line
    carries the problem's ``impact`` (C3790), and a member's level never raises it (C3792).
    *listed* is `incidents_list.rows`'s answer and *read* the incidents' read (tests). An
    unreadable store changes nothing."""
    from modules.heal import errdisable
    from modules.heal import incidents as INC

    lst = lst or _page_network()
    got = listed if listed is not None else _incidents_listed(lst)
    if not got or got.get("unreadable"):
        return rows
    problems = {}
    for r in got.get("rows") or []:
        p = (r.get("bluf") or {}).get("problem") or {}
        if not r.get("resolved") and p.get("condition") and p.get("device"):
            problems[r["id"]] = (r, p)
    if not problems:
        return rows
    try:
        held = (read or INC.read)(lst)
    except Exception as exc:                        # noqa: BLE001 (the rows stay as they are)
        log.warning("attention: %s's incidents could not be read to fold: %s", lst, exc)
        return rows
    records = {i.get("id"): i for i in held.get("incidents") or []}
    parents, linking = {}, {}
    for top in rows:
        iid = str((top.get("incident_page") or {}).get("id") or "")
        if iid in problems and not top.get("batch") and not top.get("alike"):
            linking.setdefault(iid, []).append(top)
    for iid, rs in linking.items():
        # C3791: a hold working as designed is a line of its incident, never its row (R2), so
        # the row is the first one linking the incident that is not a hold, else the hold.
        parents[iid] = next((x for x in rs if x.get("kind") != "held"), rs[0])
    failed = failed or _failed_here
    taken = set()
    for iid, top in parents.items():
        r, p = problems[iid]
        b = r.get("bluf") or {}
        top["what"] = b.get("what") or top["what"]
        # C3790 (R2): the row's line says the problem's impact under its title, from Mercury's
        # own table (`bluf`), never the AI.
        if b.get("impact"):
            top["impact"] = b["impact"]
        # C3792 (the operator, 2026-11-15: "severity follows impact; one host offline is not
        # an outage"): the incident's severity, from its impact table, IS the row's level; a
        # folded alert's own label stays on that alert, its evidence, never the row's level.
        # Except "info" (unknown): a row that needs a person's decision is never drawn
        # unknown, so it keeps its own level.
        sev = SEVERITY_LEVEL.get(b.get("severity"))
        if sev and sev != "unknown":
            top["level"] = sev
        # C3791 (the operator, 2026-11-15: "One problem, one row"): every other row linking
        # the same incident (its hold, a lost stream's row) folds under this one, its own
        # AI status not said again (each fact once).
        same = [x for x in linking[iid] if x is not top]
        for x in same:
            x.pop("ai_status", None)
            taken.add(id(x))
        # R2: "Nothing that already failed on an incident is offered as its next action": a
        # Re-subscribe that already ran and failed here (`incident_page.failed_here`, the
        # incident page's own test) gives way to the incident's next action (its BLUF's fix,
        # the action `_incidents_agree` gives an incident's own row), on the row and on each
        # member folded with it.
        # A row whose line offers Start AI troubleshooting instead (`first_action`'s
        # ``start``) offers no Re-subscribe on its line already.
        offers = [x for x in [top] + same
                  if (x.get("action") or {}).get("open") == "resubscribe"
                  and not (x.get("incident_page") or {}).get("start")]
        if offers and failed(lst, iid):
            nxt = {"label": (b.get("fix") or {}).get("label")
                   or "Open the incident and decide what to do",
                   "href": r.get("href") or ""}
            for x in offers:
                x["action"] = dict(nxt)
        rec = records.get(iid) or {}
        port = ((errdisable.of_record(rec).get("port") if p.get("condition") in PORT_PROBLEMS
                 else "") or p.get("object") or "")
        rules = {t.get("rule") for t in rec.get("triggers") or []
                 if isinstance(t, dict) and t.get("kind") == "alert" and t.get("rule")}
        folded = []
        for other in rows:
            if other is top or id(other) in taken or other.get("source") != "grafana":
                continue
            members = (other.get("operands") or {}).get("members") or []
            # An alert naming a port folds when it names the problem's; one naming none, when
            # it is one of the incident's own triggers.
            if members and other.get("devices") == [p["device"]] and all(
                    m.get("device") == p["device"]
                    and (errdisable.same_port(m.get("interface") or "", port)
                         if m.get("interface") else m.get("rule") in rules)
                    for m in members):
                folded.append(other)
                taken.add(id(other))
        folded += same
        for m in folded:
            m["evidence_of"] = iid
        if folded:
            top["folded"] = list(top.get("folded") or []) + folded
            top["folded_evidence"] = len(folded)
            # C3792: no member's level raises the row's. Each member keeps its own level, its
            # label drawn in the evidence (`_attention.html`), so the fold hides no signal (the
            # review of Gate 1a); the row's severity is its problem's impact alone.
    return [r for r in rows if id(r) not in taken]


#: How long before an incident opened a device-wide alert on its device may have started and
#: still be its evidence (C3843): an alert's own evaluation can stamp it a little before the
#: line the incident opened on reached Mercury. 60 s, a choice: Grafana's evaluation interval
#: in this lab is 60 s or less (an alert seen earlier than that is older than the incident).
DEVICE_ALERT_SLACK_S = 60.0


def _fold_device_rows_into_incidents(rows: list, lst: str = None, listed=None) -> list:
    """C3843 (the operator, 2026-11-16: Needs attention drew 10 rows for 6 problems): a row from
    another source about an open incident's device and problem folds under that incident's row,
    as its evidence (``folded``, ``folded_evidence``, as `_fold_signals_into_problems` folds):
    - the device's drift row (``drift``/``drifted``: "edge3 has drifted from its golden", "edge2 was
      changed from outside Mercury, and something broke at the same time"): the departure the
      incident holds, said again. `_fold_drift_into_heal` folds it only under a proposal, a
      can't-fix or a hold row, and runs before the incident's own row is made
      (`_incidents_agree`), so a standing would-heal's or a can't-fix incident's row never
      took it;
    - a Grafana row whose alerts are all on that device and name no interface (Grafana's
      "Critical syslog received" beside an err-disable), started inside the incident's life
      (from `DEVICE_ALERT_SLACK_S` before it opened): one device has one open incident
      (`heal.incidents`), so a device-wide alert while it is open is that incident's evidence.
      An alert naming an interface is `_fold_signals_into_problems`' to judge (the problem's
      port), never folded here, and an alert older than the incident stays its own row.
    - C2806 (the operator, H11 W2: one change on a router raised a switch's "Device unreachable
      (SNMP)", "is not answering" and "could not be checked for drift" as three rows of their
      own while self-healing held the switch in the router's incident): a device self-healing ATTACHED to an open incident
      as its symptom (the list row's ``attached``) folds its symptoms under that incident too:
      its not-answering row and its drift row that could not be read (``drift``/
      ``unreachable``), when the row is about that device alone, and its device-wide Grafana
      rows on the rule above. Its own drift (``drifted``) is a change of its own and never
      folds under another device's incident. A device with an open incident of its own folds
      under that one.
    Each folded row keeps its own level, drawn in the evidence. *listed* is
    `incidents_list.rows`' answer. An unreadable list changes nothing."""
    lst = lst or _page_network()
    got = listed if listed is not None else _incidents_listed(lst)
    if not got or got.get("unreadable"):
        return rows
    opened = {}
    for r in got.get("rows") or []:
        if not r.get("resolved") and r.get("device"):
            opened[r["id"]] = r
    if not opened:
        return rows
    parents = {}
    for top in rows:
        iid = str((top.get("incident_page") or {}).get("id") or "")
        if iid in opened and not top.get("batch") and not top.get("alike"):
            if iid not in parents or (parents[iid].get("kind") == "held"
                                      and top.get("kind") != "held"):
                parents[iid] = top
    by_device = {opened[iid]["device"]: (iid, top) for iid, top in parents.items()}
    # C2806: an attached member's device; read only when it has no open incident of its own.
    member_of = {}
    for iid, top in sorted(parents.items()):
        for dev in opened[iid].get("attached") or []:
            member_of.setdefault(dev, (iid, top))
    taken = set()
    for other in rows:
        if other.get("incident_page") or other.get("evidence_of") or len(
                other.get("devices") or []) != 1:
            continue
        dev = other["devices"][0]
        hit = by_device.get(dev)
        member = hit is None
        hit = hit or member_of.get(dev)
        if hit is None:
            continue
        iid, top = hit
        if other is top:
            continue
        ops = other.get("operands") or {}
        pair = (other.get("source"), other.get("kind"))
        if member and pair in (("reachability", "not-answering"), ("drift", "unreachable")):
            pass
        elif member and other.get("source") != "grafana":
            continue
        elif pair == ("drift", "drifted"):
            if ops.get("list") and ops["list"] != lst:
                continue
        elif other.get("source") == "grafana":
            members = ops.get("members") or []
            since = _ts(opened[iid].get("since"))
            began = _ts(other.get("since"))
            if not members or any(m.get("device") != dev or m.get("interface")
                                  for m in members):
                continue
            if since is None or began is None or began < since - DEVICE_ALERT_SLACK_S:
                continue
        else:
            continue
        other["evidence_of"] = iid
        top["folded"] = list(top.get("folded") or []) + [other]
        top["folded_evidence"] = int(top.get("folded_evidence") or 0) + 1
        _lift_mark(top, other, iid)
        taken.add(id(other))
    return [r for r in rows if id(r) not in taken]


#: A dry-run record's question, as its own row asks it (`heal_source`'s would-heal row).
MARK_WORDS = "Was that the right fix? Mark it here"


def _lift_mark(top: dict, folded: dict, iid: str) -> None:
    """C4665: a dry-run record's Right / Wrong rides on its device's drift row (C2817), and
    when that drift row folds under the record's incident's own row, the incident's row asks
    it: its one action becomes the mark, where it was only Open <device>, so Needs attention's
    line and the incident page's What to do (`incident_page.item_of`, one resolver) ask "Was
    that the right fix?". The mark MOVES, so its form is drawn once. A row whose action has a
    control of its own (a proposal, a hold, a run) keeps it."""
    if first_action(top) not in ("device", "href", ""):
        return
    marks = folded.get("heal_marks") or []
    mark = next((m for m in marks if m.get("incident") == iid), None)
    if mark is None:
        return
    folded["heal_marks"] = [m for m in marks if m is not mark]
    top["heal_mark"] = {k: mark.get(k) for k in ("list", "decision", "mark", "unreadable")}
    top["action"] = {"label": MARK_WORDS, "open": "heal_mark", "list": mark.get("list"),
                     "decision": mark.get("decision"),
                     "device": (top.get("devices") or [""])[0]}


def _fold_silent_devices(rows: list) -> list:
    """C2250 (PHASE8_PLAN 20.5, "a silent device is one row"): a device that does not answer
    Mercury's probe was raised up to three times, by reachability ("<device> is not
    reachable"), by its Grafana heartbeat rule, and by the drift check ("could not be checked
    for drift"). Its heartbeat row (every member Mercury's own heartbeat rule on that device)
    and its drift-unreachable row fold under the not-answering row naming it, as its silence's
    evidence (``folded``, ``folded_silence``), each keeping its own level; the lead takes the
    most severe. A row about several devices, or already folded under an incident (C2806,
    C3843), stays where it is."""
    lead = next((r for r in rows if (r.get("source"), r.get("kind"))
                 == ("reachability", "not-answering") and not r.get("evidence_of")), None)
    if lead is None:
        return rows
    silent = set(lead.get("devices") or [])
    taken = set()
    for other in rows:
        if other is lead or other.get("evidence_of") or other.get("incident_page") or len(
                other.get("devices") or []) != 1 or other["devices"][0] not in silent:
            continue
        dev = other["devices"][0]
        src = str(other.get("source") or "").split("@", 1)[0]
        if (src, other.get("kind")) == ("drift", "unreachable"):
            pass
        elif src == "grafana":
            members = (other.get("operands") or {}).get("members") or []
            if not members or any(m.get("device") != dev or not m.get("heartbeat")
                                  for m in members):
                continue
        else:
            continue
        other["silence_of"] = lead["id"]
        lead["folded"] = list(lead.get("folded") or []) + [other]
        lead["folded_silence"] = int(lead.get("folded_silence") or 0) + 1
        rank = {lv: n for n, lv in enumerate(LEVELS)}
        if rank.get(other.get("level"), 9) < rank.get(lead.get("level"), 9):
            lead["level"] = other["level"]
        taken.add(id(other))
    return [r for r in rows if id(r) not in taken]


#: A row's first action, by what it is (`first_action`): the keys the row's line and its
#: incident's page draw a control for.
FIRST_ACTIONS = ("run", "alike", "start", "ai_spend_panel", "heal_proposal", "heal_halt",
                 "heal_mark", "resubscribe", "heal_batch", "update_page", "acknowledge",
                 "likely", "device", "href", "")


def acknowledge_is_its_action(r: dict) -> bool:
    """Whether a row's ONE action is a person's acknowledgement (C4308, the operator,
    2026-11-27/28: a row a person cannot clear by an action offers Acknowledge…, and a row
    names one action): a row acknowledged here (`ACKNOWLEDGED_HERE`, the row's
    ``acknowledge``) whose action has no control of its own (no ``open``, no command, no CI
    run), which names no likeliest cause, offers no Diagnose… and has no incident page of its
    own (that page's one action is its row's). Such a row's action is words: what to read
    before acknowledging (its ``href`` the place to read it), so its line offers
    Acknowledge…, and What to do draws the words and the form, never Open <device> or Open…
    beside them."""
    act = r.get("action") or {}
    return bool(r.get("acknowledge") and not act.get("open") and not act.get("command")
                and not act.get("run_url") and not r.get("likely") and not r.get("diagnose")
                and not r.get("incident_page") and not r.get("held"))
#: The actions whose control is a card drawn in place when it is pressed. G6's batch card
#: (``heal_batch``) is drawn open, its preview on it before the press.
IN_PLACE = ("heal_proposal", "heal_halt", "heal_mark", "resubscribe", "heal_batch")


def row_device_networks(r: dict, device) -> list:
    """The networks a row's *device* is found in (`_with_networks`'s ``networks``, which maps
    each of the row's DEVICES to its networks: keyed by device, not by network, so the network
    keys rule, tests/test_network_keys.py, which reads a map under ``networks`` as one keyed by
    network, does not describe it; C3527). Read by walking the map, never by a network's name."""
    return next((list(ns or []) for d, ns in (r.get("networks") or {}).items() if d == device),
                [])


def first_action(r: dict) -> str:
    """Which ONE action a row offers first, one of `FIRST_ACTIONS`: the one resolver its line
    on Needs attention (`_attention.html`'s ``primary``) and its incident's own page (What to
    do's one primary button; the GUI review's item 2, C3450) both ask, so the page never
    offers another action than its row. In this order: ``run`` while a run holds the device
    the action would change (`in_flight.mark_held`: Open the run stands in the action's
    place); the action's own control where it has one (the spend panel, a proposal's card, a
    halt's, a dry-run record's mark, Re-subscribe, a host step's Update page); the device a
    can't-fix names as its likeliest cause; the row's first device; the address the action
    names on these pages; else ``""`` (the action is its words alone, which the line draws,
    or, where the action is not known, how the row clears: the GUI review's item 10, C3457).
    A group of alike rows whose members offer different actions (`group_alike`) offers
    ``alike``: Open the list, its members each with their own."""
    act = r.get("action") or {}
    opens = act.get("open")
    if r.get("held"):
        return "run"
    if opens == "alike":
        return "alike"
    if opens == "resubscribe" and (r.get("incident_page") or {}).get("start"):
        # R1 and R2: the incident offers Start AI troubleshooting (`fixit.auto.offers_start`),
        # so its row does too: one first action for the row and its page.
        return "start"
    if opens == "resubscribe" and len(row_device_networks(r, act.get("device"))) != 1:
        # Re-subscribe is sent only to a device found in exactly one network (the row's own
        # card says "is not offered" otherwise), so its line offers the device instead, never
        # a control its body withholds (item 2's finding, the line and the body parting).
        opens = None
    if opens in ("ai_spend_panel",) + IN_PLACE:
        return opens
    if opens == "app_update":
        # Every row whose one action opens the Update page draws it on its line: the host
        # steps owed (C3136), the running commit's CI verdict and a pushed release (C3139).
        return "update_page"
    if acknowledge_is_its_action(r):
        return "acknowledge"
    if r.get("likely"):
        return "likely"
    if opens == "breakglass_export" and str(act.get("href") or "").startswith("/v2/"):
        # The emergency access backup's row opens its export (Credentials, in place), never
        # the first device it names (the browser walk of 2027-01-01 found "Open" and a router's
        # name).
        return "href"
    if r.get("devices"):
        return "device"
    if str(act.get("href") or "").startswith("/v2/"):
        return "href"
    return ""


#: Rows of one shape are one row from this many (the GUI review's item 10, C3457; the
#: operator, 2026-11-13): "a group of one is its row".
ALIKE_FROM = 2
#: How many of a group's subjects its words name before "and N more".
ALIKE_NAMED = 5
#: The subject's place in a row's words, once it is taken out (`_alike_shape`).
_SUBJECT = "\0"
#: A character that may stand before and after a subject inside a longer token, so a short
#: name is never found inside a longer one (one device's name inside another's, or a reader's).
_TOKEN = r"[\w.:/@-]"
#: A sentence that begins with its subject reads in the plural with these verbs: "34 readers
#: have never run"; any other begins "Each of 34 readers …", which is right with any verb.
_PLURAL_VERBS = {"is": "are", "has": "have", "was": "were", "does": "do", "holds": "hold",
                 "keeps": "keep", "reads": "read", "accepts": "accept", "differs": "differ"}
#: What a group's subjects are called, by source, where they are not devices and their names
#: carry no "<kind>:" prefix of their own ("reader:adjacencies" is a reader).
_ALIKE_NOUNS = {"job_health": "jobs"}


def _count_words(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def sentence(a: dict) -> dict:
    """Needs attention's one sentence (the operator's GUI pick, 2026-11-25: C's "Three things
    need you now: …"), from the same rows the list draws under it: ``{"lead", "rest"}``. The
    lead names what is critical, its rows' own titles, the first three and how many more; the
    rest counts what is below it. With nothing critical, the warnings (else the unknown items)
    are named the same way, and "critical" is never said. Findings are counted as the list
    counts them, a group of alike rows by its members, each by its own level; a group is named
    once, by its title. Empty with no row (the list's own summary says "Nothing needs
    attention", once) and while the store's first value is not in (the list says it is
    reading)."""
    if (a.get("store") or {}).get("state") == "reading":
        return {}
    rows = [r for r in a.get("rows") or [] if not r.get("batch")]
    if not rows:
        return {}                 # the summary's own "Nothing needs attention" says it, once
    n = {"danger": 0, "warning": 0, "unknown": 0}
    named = {"danger": [], "warning": [], "unknown": []}
    for top in rows:
        for r in (top.get("folded") or [top]) if top.get("alike") else [top]:
            level = r.get("level") if r.get("level") in n else "unknown"
            n[level] += 1
        if top.get("level") in named:
            named[top["level"]].append(top.get("what") or "")

    from modules.words import series

    def names(titles):
        return series(titles, 3)

    unknown = _count_words(n["unknown"], "unknown", "unknown") if n["unknown"] else ""
    if n["danger"]:
        below = " and ".join(x for x in (
            _count_words(n["warning"], "warning", "warnings") if n["warning"] else "", unknown)
            if x)
        verb = "needs" if n["danger"] == 1 else "need"
        lead = f"{_count_words(n['danger'], 'critical item', 'critical items')} {verb} you now: " \
               f"{names(named['danger'])}."
        them = "it" if n["danger"] == 1 else "them"
        return {"lead": lead, "rest": f"Below {them}: {below}." if below else ""}
    # No critical item: the warnings are what there is to do, named as the critical ones are
    # (the page never says "critical" when nothing is).
    if n["warning"]:
        lead = f"{_count_words(n['warning'], 'warning', 'warnings')}: {names(named['warning'])}."
        them = "it" if n["warning"] == 1 else "them"
        return {"lead": lead, "rest": f"Below {them}: {unknown}." if unknown else ""}
    return {"lead": f"{unknown}: {names(named['unknown'])}.", "rest": ""}


def _alike_shape(r: dict):
    """``(subject, words)`` of a row whose words name one subject once: its key (its id after
    its source, a job's unit) or else one of its devices, *words* its own with the subject
    taken out; None for a row whose words name neither exactly once (its own row)."""
    what = str(r.get("what") or "")
    prefix = f"{r.get('source')}:"
    key = r["id"][len(prefix):] if str(r.get("id") or "").startswith(prefix) else ""
    for subject in [key] + list(r.get("devices") or []):
        if not subject:
            continue
        found = re.compile(rf"(?<!{_TOKEN}){re.escape(subject)}(?!{_TOKEN})")
        if len(found.findall(what)) == 1 and _SUBJECT not in what:
            return subject, found.sub(lambda _m: _SUBJECT, what)
    return None


def _groupable(r: dict) -> bool:
    """Whether *r* may stand in a group of alike rows: never a row that is already one row
    about several (a collector's, `folded`), one about one incident with its own page (an
    incident is its own grouping), one a run holds, or one whose action is a card drawn in
    place (a proposal's, a halt's, a mark's, a Re-subscribe's: a person's decision, offered on
    its own line)."""
    return not (r.get("folded") or r.get("incident_page") or r.get("held")
                or first_action(r) in IN_PLACE + ("run",))


def _alike_noun(members: list, subjects: list) -> str:
    if all(s in (m.get("devices") or []) for m, s in zip(members, subjects)):
        return "devices"
    kinds = {s.split(":", 1)[0] for s in subjects if ":" in s}
    if len(kinds) == 1 and all(":" in s for s in subjects) and next(iter(kinds)).isalpha():
        return next(iter(kinds)) + "s"
    return _ALIKE_NOUNS.get(str(members[0].get("source") or "").split("@", 1)[0], "items")


def _alike_title(words: str, n: int, noun: str) -> str:
    """One row's words for *n* alike rows (*words* holding `_SUBJECT` once): "34 readers have
    never run on this host"; "2 devices: the last deploy to each failed"."""
    if words.startswith(_SUBJECT + " "):
        verb, _sp, rest = words[len(_SUBJECT) + 1:].partition(" ")
        # "3 devices are not monitored: each has no committed golden", never "it has" (C3559:
        # in both forms, the verb map's and "Each of").
        rest = re.sub(r"\bit (has|is|was|does)\b", r"each \1", rest)
        if verb in _PLURAL_VERBS:
            # C4713: the subject's own possessive follows it into the plural, up to the clause
            # a colon starts ("2 devices have drifted from their saved config", never "from
            # its"); after the colon "each" is the subject again, and keeps "its".
            head, colon, tail = rest.partition(": ")
            rest = re.sub(r"\bits\b", "their", head) + colon + tail
            return f"{n} {noun} {_PLURAL_VERBS[verb]} {rest}".rstrip()
        return f"Each of {n} {noun} {verb} {rest}".rstrip()
    before, _s, after = words.partition(_SUBJECT)
    if after.startswith(": ") and before:
        # C3559: a subject inside the words with its verdict after a colon ("The last deploy
        # to <subject>: failed") leads with the count, the subject read as "each": "2 devices:
        # the last deploy to each failed", never "The last deploy to each of 2 devices: failed".
        lead = before[0].lower() if before[1:2].islower() else before[0]   # never "bGP"
        return f"{n} {noun}: {lead}{before[1:]}each {after[2:]}".rstrip()
    return words.replace(_SUBJECT, f"each of {n} {noun}", 1)


def _shared_action(members: list):
    """``(first, action, devices)`` the members all offer alike, or None where they differ: the
    same control (`first_action`) with the same action, and, for a control that opens a
    device, the same device."""
    firsts = {first_action(m) for m in members}
    if len(firsts) != 1:
        return None
    first = next(iter(firsts))
    if first == "acknowledge":
        # Each member is acknowledged as its own event (C4308): the group offers its list.
        return None
    if len({json.dumps(m.get("action") or {}, sort_keys=True, default=str)
            for m in members}) != 1:
        return None
    if first in ("device", "likely") and len(
            {json.dumps([m.get("devices"), m.get("likely")], sort_keys=True, default=str)
             for m in members}) != 1:
        return None
    return first, dict(members[0].get("action") or {}), list(members[0].get("devices") or [])


def group_alike(rows: list) -> list:
    """Rows of one shape as one row (the GUI review's item 10, C3457; the operator,
    2026-11-13; docs/UI_RULES.md, "Rows of one shape collapse into one row"): rows from one
    source, of one kind, whose words are the same but for their subject (`_alike_shape`: 34
    rows "reader:<name> has never run on this host" in the landing walk's world), from
    `ALIKE_FROM` of them, are ONE row about them all, its members folded under it
    (``folded``, the one shape a row about several takes, C2970's collector row; drawn by the
    same loop, each member as itself, closed, with its own action, how it clears and its
    Acknowledge…). Its level is its worst member's; its action the one its members share, else
    Open the list (``alike``); it clears when every member has. A group of one is its row.

    A display of the findings, never a finding: applied to the page the background holds as it
    is drawn (routes/v2._attention), so the sidebar's count, the record of sightings, the
    incident page and every other reader of the list count and find each finding as itself
    ("counts stay counts of findings"), and the group carries ``alike`` (its count, what its
    members are, the anchor of their list) for the page to say so. Rows that may not stand in
    a group (`_groupable`) stand alone. Order: each group where its first member stood."""
    shapes, order = {}, []
    for r in rows:
        shape = _alike_shape(r) if _groupable(r) else None
        if shape is None:
            order.append(("row", r))
            continue
        key = (r.get("source"), r.get("kind"), shape[1])
        if key not in shapes:
            shapes[key] = []
            order.append(("shape", key))
        shapes[key].append((shape[0], r))
    out = []
    for what, item in order:
        if what == "row":
            out.append(item)
            continue
        members = shapes[item]
        if len(members) < ALIKE_FROM:
            out.extend(r for _s, r in members)
            continue
        members.sort(key=lambda sr: (LEVELS.index(sr[1]["level"]), sr[1]["id"]))
        subjects = [s for s, _r in members]
        rs = [r for _s, r in members]
        source, kind, words = item
        noun = _alike_noun(rs, subjects)
        n = len(rs)
        tag = hashlib.sha256(f"{source}\0{kind}\0{words}".encode()).hexdigest()[:12]
        anchor = f"alike-{tag}"
        shared = _shared_action(rs)
        named = ", ".join(subjects[:ALIKE_NAMED]) + (
            f" and {n - ALIKE_NAMED} more" if n > ALIKE_NAMED else "")
        sinces = [r["since"] for r in rs if r.get("since")]
        reads = [r["read_at"] for r in rs if r.get("read_at")]
        group = {
            "id": f"alike:{source}:{kind}:{tag}", "source": source, "kind": kind,
            "what": _alike_title(words, n, noun),
            "cause": (f"{n} {noun} say the same thing, each about its own: {named}. Each is "
                      "its own item in this list, with its own reading, its action and how it "
                      "clears."),
            "level": min((r["level"] for r in rs), key=LEVELS.index),
            "since": min(sinces, key=lambda v: _ts(v) or 0) if sinces else None,
            "read_at": min(reads, key=lambda v: _ts(v) or 0) if reads else None,
            "devices": [], "networks": {}, "operands": {}, "attached": [], "triage": None,
            "event": None, "acknowledge": False, "clears_at": None,
            "clears": {"ways": sorted({w for r in rs for w in (r.get("clears") or {})
                                       .get("ways") or ()}, key=CLEAR_WAYS.index),
                       "when": "every item in it has cleared, each as its own line says"},
            "action": {"known": True, "open": "alike", "anchor": anchor,
                       "label": f"Act on each of the {n} {noun} in this group: each names its "
                                "own action and how it clears"},
            "folded": rs, "alike": {"count": n, "noun": noun, "anchor": anchor}}
        if shared is not None:
            first, action, devices = shared
            group["action"] = action
            if first in ("device", "likely"):
                group["devices"] = devices
                group["networks"] = dict(rs[0].get("networks") or {})
                if first == "likely":
                    group["likely"] = rs[0].get("likely")
        out.append(group)
    return out


def is_cant_fix(outcome) -> bool:
    """Whether a step log entry's *outcome* is one a can't-fix row stands on
    (`heal_analysis.CANT_FIX`: the decision's can't fix, or an act whose symptom remained or
    that rolled back): the rule `_heal_cant_fix_rows` draws a row, its diagnosis and its AI
    analysis by, and the incident's own page draws the same two by."""
    from modules.ai import heal_analysis as HA

    return outcome in HA.CANT_FIX


def heal_diagnosis(lst: str, entry: dict) -> dict:
    """Mercury's diagnosis attached to a can't-fix incident (board H's amendment, H17; 19.3,
    N14), as its row and its incident's page draw it (`auto_diagnose.drawn`, from the step
    log's *entry* already read: nothing more is asked of the log): ``{"state", "error",
    "result", "running", "auto", "device"}``. An Alert incident's (Tier 3) runs by itself
    before its notice, so one not yet recorded is asked of its device's diagnosis lock (a file
    read, never a device) and drawn running."""
    from modules.heal import auto_diagnose

    host = entry.get("device") or ""
    alert = auto_diagnose.is_alert(entry)
    got = auto_diagnose.drawn(lst, entry.get("incident") or "", host if alert else "",
                              d=entry.get("diagnosis"), read=False)
    got.pop("addresses", None)                    # a proposal's card's, never a can't-fix's
    return dict(got, auto=alert, device=host)


#: How many rules the fold window row names (`_heal_fold_rows`); the rest are counted.
FOLD_RULES_NAMED = 5


def _heal_fold_rows(lst: str, said: list, cached=None, mode=None) -> list:
    """The operator, 2026-11-08: "warn if any alert rule's pending period plus evaluation
    interval exceeds the window" (`incidents.FOLD_STANDING_S`, 250 s). ONE row while
    self-healing on *lst* is on (dry run or Auto) and Grafana's rules, as the grafana-alerts
    reader stored them (`heal.fold_window.check`), hold a rule past the window, naming each
    rule, both numbers and the window; or hold a rule whose numbers the read does not (unread,
    never fine). Off, nothing folds, so nothing is checked (said in *said*); a cache that cannot
    be read is the Grafana source's own row, and said here."""
    from modules import reader_job
    from modules.heal import fold_window, policy

    mode = policy.current(lst) if mode is None else mode
    if mode.get("mode") not in ("dry_run", "auto"):
        said.append("the alert rules' timing against the fold window is not checked: "
                    f"self-healing is off on {lst}")
        return []
    got = reader_job.read_cached(GRAFANA_READER) if cached is None else cached
    good = ((got or {}).get("doc") or {}).get("last_good") or {}
    if got.get("state") != "ok" or not good:
        said.append("the alert rules' timing against the fold window is not read: the "
                    f"grafana-alerts reader holds no read ({got.get('why') or got.get('state')})")
        return []
    fw = fold_window.check(good.get("value") or {})
    win = int(fw["window"])
    if fw["state"] == "ok":
        said.append(f"{W.counted(fw['rules'], 'alert rule')}, each within the {win} s fold window")
        return []
    items = fw["past"] or fw["unread"]
    named = "; ".join(fold_window.words(i, fw["window"]) for i in items[:FOLD_RULES_NAMED])
    more = len(items) - FOLD_RULES_NAMED
    named += f"; and {more} more" if more > 0 else ""
    if fw["past"]:
        what = (f"{W.counted(len(fw['past']), 'alert rule')} can fire after self-healing's {win} s fold "
                "window")
        cause = (f"{named}. On {lst}, self-healing takes a symptom on another device into the "
                 f"incident of the change that caused it for {win} s after its decision; an "
                 "alert that fires later is judged on its own, a can't-fix of its own where it "
                 "belonged to that change")
        label = ("Shorten each named rule's pending period (`for`) or its group's evaluation "
                 f"interval in Grafana's alert rules, so the two sum to {win} s or less")
    else:
        what = (f"Whether {W.counted(len(fw['unread']), 'alert rule')} fire inside self-healing's {win} s "
                "fold window is not read")
        cause = (f"{named}: the stored grafana-alerts read does not hold both numbers, so the "
                 "check cannot be made, and it is never read as fine")
        label = ("Read the grafana-alerts reader's next run on Job health; a rule the ruler does "
                 "not list needs the reader's Grafana role to read it")
    return [row(source="heal", kind="fold_window", key=f"{lst}:{fw['state']}", level="warning",
                what=what, cause=cause, action={"label": label, "known": False},
                operands={"list": lst, "window_s": win, "state": fw["state"],
                          "rules": [{"title": i["title"], "for_s": i["for_seconds"],
                                     "interval_s": i["interval_seconds"]} for i in items]})]


def _heal_alert_after_fix_rows(lst: str, now: float, said: list, incidents_now=None,
                               cached=None) -> list:
    """The operator's item 4 (2026-11-15: "If the alert still fires N minutes after a verified
    fix (declared in the wait registry), raise 'the alert didn't clear after a verified fix' as
    its own finding"): ONE row per incident of *lst* closed on its fix's own verified device
    check (its record's ``fixed``, `detect._fixed`) one of whose alert episodes, the same one it
    named (its trigger's key), its store read later than `waits.HEAL_BOUNDS["alert-after-fix"]`
    after that check still holds firing. Never a reopened incident (`triggers.from_alerts`
    sights such an episode again into nothing). Within the bound, or with a store not read
    since it, nothing: a store not read is said in *said*, never read as cleared or as firing.
    Clears when the alert resolves. *incidents_now* is the incidents' read and *cached* the
    stores' read (``store -> read_cached``), in a test."""
    from modules import reader_job, waits
    from modules.evidence_pack import alert_key, firing
    from modules.heal import act
    from modules.heal import incidents as INC

    bound = float(waits.HEAL_BOUNDS["alert-after-fix"]["seconds"])
    held = INC.read(lst, kept=True) if incidents_now is None else incidents_now
    stores, unread, out = {}, [], []
    for inc in held.get("incidents") or []:
        fix = inc.get("fixed") or {}
        if inc.get("state") != "closed" or not fix.get("epoch"):
            continue
        since = float(fix["epoch"]) + bound
        if now < since:
            continue
        still = []
        for t in inc.get("triggers") or []:
            if t.get("kind") != "alert" or not t.get("key"):
                continue
            store = act._store_for(t)
            if store not in stores:
                got = ((cached or {}).get(store) if cached is not None
                       else reader_job.read_cached(store)) or {}
                good = (got.get("doc") or {}).get("last_good") or {}
                stores[store] = (
                    float(good.get("read_started") or 0) if got.get("state") == "ok" else 0.0,
                    {f"alert:{alert_key(i)}" for i in firing(good.get("value") or {})})
            read_at, keys = stores[store]
            if read_at <= since:
                unread.append(f"{inc.get('id')}'s {t.get('rule') or 'alert'} ({store})")
                continue
            if t["key"] in keys:
                still.append(t)
        if not still:
            continue
        host = inc.get("device") or fix.get("device") or ""
        rules = sorted({(t.get("rule") or "?") + (f" on {t['interface']}"
                                                   if t.get("interface") else "")
                        for t in still})
        verified = float(fix["epoch"])
        mins = int((now - verified) // 60)
        out.append(row(
            source="heal", kind="alert_after_fix", key=f"{inc.get('id')}:alert_after_fix",
            level="warning", devices=[host] if host else [], since=since,
            what=(f"{host}: the alert didn't clear after a verified fix ("
                  + "; ".join(rules) + ")"),
            cause=(f"{inc.get('id')} closed on its fix's own device check: run "
                   f"{str(fix.get('run') or '?')[-8:]} verified on {fix.get('device') or host} "
                   f"at {_iso(verified)}. The same alert "
                   f"still fires {mins} minutes after it, past the {int(bound // 60)} minutes "
                   "an alert is given to clear. The device's check and the "
                   "alert disagree: the alert's rule or the port is wrong, and no incident is "
                   "reopened for it"),
            action={"label": f"Read {host}'s port on its Monitoring tab, then the alert's "
                             "rule in Grafana",
                    "href": f"/v2/device/{host}?tab=monitoring" if host else ""},
            operands={"list": lst, "incident": inc.get("id"), "run": fix.get("run"),
                      "verified_at": fix.get("at"), "bound_s": int(bound),
                      "rules": rules}))
    if unread:
        said.append(f"{W.counted(len(unread), 'alert')} of incidents closed on a verified fix not read "
                    f"since {int(bound // 60)} minutes after it: " + ", ".join(unread[:3]))
    return out


def _heal_finding_rows(lst: str, rows: list, now: float, said: list, mode=None) -> list:
    """The operator's findings (2026-11-16, `heal.findings`): ONE ``recurrence`` row per problem
    opened ``heal_recurrence_count`` times within ``heal_recurrence_hours``, and ONE ``fight``
    row per fix undone ``heal_fight_count`` times; each links its incidents, and neither stops
    a fix (a fight does only where ``heal_fight_stop`` is on, said)."""
    from modules import bluf
    from modules.heal import findings, policy
    from modules.heal import incidents as INC

    mode = policy.current(lst, now) if mode is None else mode
    s = findings.settings(mode)
    got = INC.read(lst)
    if got.get("state") == "unreadable":
        said.append(f"the findings are not read: {got.get('error')}")
        return []
    incs = got.get("incidents") or []
    hours, count = s["heal_recurrence_hours"], s["heal_recurrence_count"]
    acks = None
    out = []

    def counted(row_id: str):
        """``(ack, event, after)``: the newest acknowledgement of *row_id* (the operator,
        2026-11-16: "Acknowledged, the row ... returns only if a new occurrence happens after
        the acknowledgement (count from then)"), the event a row counted over the whole window
        carries (the acknowledged one, so the record's acknowledgement covers it), and the
        moment a count after it starts. Unread, none: the assembly then shows every row and
        says the record could not be read (`_without_acknowledged`)."""
        nonlocal acks
        from modules import acknowledgements as ACK

        if acks is None:
            got_acks = ACK.read()
            acks = ACK.current([a for a in got_acks["rows"] if str(a.get("row") or "")
                                .startswith(f"heal:{lst}:")]) if got_acks["state"] == "ok" \
                else []
        a = ACK.latest(row_id, acks)
        if not a or _ts(a.get("at")) is None:
            return None, FINDING_EVENT_START, None
        return a, a.get("event") or FINDING_EVENT_START, _ts(a.get("at"))

    def since_ack(a: dict, n: int) -> str:
        from modules import display_names

        who = display_names.people(a.get("by") or "") or "a person"
        return (f". {who} acknowledged it at {a.get('at')}; counted from then, it has happened "
                f"{n} times since, so it is shown again")

    after_recur = {}
    for f in findings.recurrences(incs, now, count, hours):
        device, obj, condition, cause = f["key"]
        what = obj or condition.replace("_", " ")
        key = f"{lst}:recurrence:{device}:{what}"
        a, event, after = counted(f"heal:{key}")
        again = None
        if a is not None:
            # Counted from the acknowledgement: below the count, the row stands acknowledged
            # (its acknowledged event); at it again, it is shown, a new event.
            if after not in after_recur:
                after_recur[after] = {g["key"]: g for g in findings.recurrences(
                    incs, now, count, hours, after=after)}
            again = after_recur[after].get(f["key"])
            if again:
                f, event = again, f"{FINDING_EVENT_FROM}{a.get('at')}"
        newest = f["incidents"][-1]
        # Named as its incident's title is (`bluf.key_words`, C4494); a condition whose words
        # the key cannot fill keeps the object and the condition.
        lead = bluf.key_words(device, obj, condition, cause) or (
            f"{device}: {what} {condition.replace('_', ' ')}")
        out.append(row(
            source="heal", kind="recurrence", key=key, event=event,
            level="warning", devices=[device] if device else [], since=f["since"],
            what=(lead + (f" by {cause}" if cause and f"{cause}" not in lead else "")
                  + f", {len(f['incidents'])} times since {_iso(f['since'])}"),
            cause=(f"The same problem opened {len(f['incidents'])} incidents within "
                   f"{hours} hours (at least {count} is a finding); fixes continue, each its "
                   "own run's checks"
                   + (since_ack(a, len(f["incidents"])) if again else "")),
            action={"label": "Open its newest incident and find what keeps causing it",
                    "href": INC.incident_href(lst, newest.get("id") or "", device=device)},
            # It clears by time (CLEARS): once the oldest of its last *count* incidents leaves
            # the window, unless another opens first.
            clears_at=findings.started(f["incidents"][len(f["incidents"]) - count])
            + float(hours) * 3600,
            operands={"list": lst, "incidents": [i.get("id") for i in f["incidents"]],
                      "count": count, "hours": hours}))
        out[-1]["ack_placeholder"] = FINDING_ACK_NOTE
    after_fight = {}
    for f in findings.fights(incs, rows, now, s["heal_fight_count"], s["heal_fight_minutes"],
                             hours):
        key = f"{lst}:fight:{f['device']}:{f['object']}:{f['operation']}"
        a, event, after = counted(f"heal:{key}")
        again = None
        if a is not None:
            if after not in after_fight:
                after_fight[after] = {(g["device"], g["object"], g["operation"]): g
                                      for g in findings.fights(
                                          incs, rows, now, s["heal_fight_count"],
                                          s["heal_fight_minutes"], hours, after=after)}
            again = after_fight[after].get((f["device"], f["object"], f["operation"]))
            if again:
                f, event = again, f"{FINDING_EVENT_FROM}{a.get('at')}"
        newest = f["back"][-1]
        out.append(row(
            source="heal", kind="fight", key=key, event=event,
            level="warning", devices=[f["device"]] if f["device"] else [], since=f["first"],
            what=findings.headline(f),
            cause=(f"{f['operation']} fixed it and verified, and it came back within "
                   f"{s['heal_fight_minutes']} minutes, {f['times']} times; "
                   # The fight's stop holds nothing since round 2 (`guards.g11_fight`; the
                   # correctness review's G2-L5): what happens is said, whatever the setting.
                   + "Mercury keeps fixing it"
                   + (since_ack(a, f["times"]) if again else "")),
            action={"label": f"Find what keeps changing {f['what']} on {f['device']}",
                    "href": INC.incident_href(lst, newest.get("id") or "",
                                              device=f["device"])},
            # It clears by time (CLEARS): once the oldest of its last *count* undone fixes
            # leaves the window, unless another is undone first.
            clears_at=f["ats"][f["times"] - s["heal_fight_count"]] + float(hours) * 3600,
            operands={"list": lst, "fixed": [i.get("id") for i in f["fixes"]],
                      "back": [i.get("id") for i in f["back"]],
                      "operation": f["operation"], "stop": bool(s["heal_fight_stop"])}))
        out[-1]["ack_placeholder"] = FINDING_ACK_NOTE
    return out


#: A recurrence or fight row's event (the operator, 2026-11-16): ``window`` while it is
#: counted over its whole window, ``after:<when acknowledged>`` once it is counted from a
#: person's acknowledgement and has reached its count again. An acknowledgement covers its
#: event, so the row returns only when the count from it is reached.
FINDING_EVENT_START = "window"
FINDING_EVENT_FROM = "after:"
#: The note's prompt on these rows: optional (`NOTE_OPTIONAL`), who and when recorded.
FINDING_ACK_NOTE = "A note, if you want one (your name and the time are recorded)"


#: C3491: a heal row's cause at most this many words, each fact once (review item 1's build
#: measured 68 on a halt and 72 on a rolled-back can't-fix); the steps and operands carry the
#: rest, under the row's details.
CAUSE_WORDS = 60


def _clause_key(clause: str) -> set:
    """A clause's words, "rollback" read as "rolled back" (the row's measured repeat)."""
    return set(re.sub(r"[^a-z0-9 ]+", " ", clause.lower().replace("rollback", "rolled back"))
               .split())


def bounded_cause(said: str, tail: str = "") -> str:
    """*said* (the event's own words, clause by clause) then *tail* (the row's fixed sentence,
    always kept whole) in at most `CAUSE_WORDS` words, each fact once (C3491): a clause whose
    every word an earlier clause already said is dropped (the "rolled back … the rollback:
    restored" repeat), and what is still over is cut at a word, ending "…"."""
    clauses = [c for c in re.split(r"(?<=[.;])\s+", (said or "").strip()) if c.strip()]
    kept, seen = [], set()
    for c in clauses:
        key = _clause_key(c)
        if len(key) >= 2 and key <= seen:
            if kept and c[-1] in ".;" and kept[-1][-1] in ".;":
                kept[-1] = kept[-1][:-1] + c[-1]      # the sentence it ended still ends
            continue
        kept.append(c)
        seen |= key
    text = " ".join(kept).rstrip(" .;:")
    budget = CAUSE_WORDS - len(tail.split())
    words = text.split()
    if len(words) > budget:
        text = " ".join(words[:max(budget, 1)]).rstrip(" .;:,") + "…"
    if not (tail and text):
        return tail or text
    return f"{text}{' ' if text.endswith('…') else '. '}{tail}"


def _heal_halted_rows(lst: str, halt: dict = None, stopped: dict = None) -> list:
    """Board H, H9 (artboard E, C2471; docs/HEAL_TO_INTENT.md section 9): ONE row while
    self-healing on *lst* is halted (`decisions.halted`: guards 10, 11 and 14, a rate cap, a
    repeat or a rolled-back heal, each naming its guard and both operands), until a person lifts
    it with a reason on the row (`open: heal_halt`, Lift the halt); and ONE row while the
    installation's kill switch stops it everywhere (`policy.stopped`), whose way out is Resume
    self-healing… on a network's Self-healing tab. An unreadable halt record raises: the source
    is then unreadable, never "not halted"."""
    from modules.heal import decisions as HD
    from modules.heal import policy

    halt = HD.halted(lst, kept=True) if halt is None else halt
    stopped = policy.stopped() if stopped is None else stopped
    out = []
    if halt.get("id"):
        ops = halt.get("operands") or {}
        host = ops.get("device") or ""
        out.append(row(
            source="heal", kind="halted", key=halt["id"], level="danger",
            devices=[host] if host else [], since=float(halt.get("epoch") or 0) or None,
            what=f"Self-healing halted on {lst}: {halt.get('name') or 'a guard applied'}",
            cause=bounded_cause(
                f"Guard {halt.get('guard')}, {halt.get('name')}: {halt.get('words')}",
                f"Nothing on {lst} is healed or dry-run, and no waiting proposal can be "
                "approved, until a person lifts the halt"),
            action={"label": ("Read why (and the device's History, where a heal is named), "
                              "then lift the halt with a reason"),
                    "open": "heal_halt", "list": lst, "halt": halt["id"], "device": host},
            operands={"list": lst, "halt": halt["id"], "guard": halt.get("guard"),
                      **{k: v for k, v in ops.items() if k in ("decision", "device")}}))
        if host:
            # C2585 (HEAL_TO_INTENT 19.3: Diagnose… on every heal row): a halt naming its
            # device carries Diagnose… on it, the dialog on its first choice (a halt keeps no
            # trigger); one naming none, the kill switch's included, carries none.
            from modules.heal import diagnose_page
            out[-1]["diagnose"] = diagnose_page.entry(lst, host)
    if stopped.get("stopped"):
        out.append(row(
            source="heal", kind="halted", key="stopped", level="danger",
            what=("Self-healing is stopped everywhere: the installation's kill switch"
                  + (f", by {stopped['by']}" if stopped.get("by") else "")),
            cause=(f"{stopped.get('words') or 'self-healing is stopped everywhere'}. No device "
                   "on any network is healed or proposed, and SDN AUTO answers nothing, until a "
                   "person resumes it"),
            action={"label": ("Read why, then resume self-healing as previewed with a reason "
                              f"(Resume self-healing… on {lst}'s Self-healing tab)"),
                    "href": f"/v2/settings/network/{lst}?tab=heal"},
            operands={"state": stopped.get("state"), "by": stopped.get("by"),
                      "at": stopped.get("at")}))
    return out


def _heal_proposal_rows(lst: str, rows: list) -> list:
    """Board H, H5 and H9 (artboard E): ONE row per Tier 2 proposal not yet taken
    (`decisions.proposals`' rule, read from the rows already read: outcome ``propose`` and no
    take), until a person approves or declines it on its card. Its action opens the card in
    place (`open: heal_proposal`), which reads the proposal when the row is opened; the row
    itself reads nothing more."""
    from modules.heal import said as SAID

    out = []
    trig = None
    for d in rows:
        if d.get("outcome") != "propose" or d.get("taken"):
            continue
        if (d.get("action") or {}).get("kind") == "dampening_proposal":
            continue                                  # its own row (`_heal_dampening_rows`)
        trig = _heal_triggers(lst) if trig is None else trig
        host = d.get("device") or ""
        units = "; ".join(u.get("words", "") for u in d.get("units") or [] if u.get("words"))
        from modules.heal.propose import security_choice
        # C2817 (mock 1): in Critical, the item with the action on it; what happened and what
        # the fix does in plain words; the hash and ids under "Details for the record".
        # C2839: a security control's proposal names its two answers, each a person's.
        # The one sentence its notice carries too (`heal_notice.action_todo`, C2443).
        from modules import heal_notice
        label = heal_notice.action_todo(d.get("kind") or "", "propose", host,
                                        security=bool(security_choice(d)))
        out.append(row(
            source="heal", kind="proposal", key=d.get("id") or "?", level="danger",
            devices=[host] if host else [], since=float(d.get("epoch") or 0) or None,
            what=(_heal_headline(lst, d, trig.get(d.get("incident"))) or
                  (f"A fix waits for a person on {host}" + (f": {units}" if units else ""))),
            cause=(d.get("outcome_words") or d.get("words") or "a fix that needs a person"),
            action={"label": label,
                    "open": "heal_proposal", "list": lst, "decision": d.get("id"),
                    "device": host},
            operands={"list": lst, "decision": d.get("id"), "incident": d.get("incident"),
                      "kind": d.get("kind"), "tier": d.get("tier"), "mode": d.get("mode"),
                      "program_hash": d.get("program_hash") or ""}))
        out[-1]["heal_cause"] = SAID.drawn(d.get("cause"))
        # C2585 (HEAL_TO_INTENT 19.3: Diagnose… on every heal row, not only can't fix): its
        # runbook and target from the incident's triggers, read once above.
        from modules.heal import diagnose_page
        out[-1]["diagnose"] = diagnose_page.from_incident(lst, d, trig.get(d.get("incident")))
    return out


def _heal_dampening_rows(lst: str, rows: list, now: float) -> list:
    """Board H's amendment, H22 (19.4; 19.6 rows 8 and 8b): ONE row per port whose NEWEST
    dampening proposal waits for a person (not taken), until it is approved or declined on its
    card (`open: heal_proposal`, the proposal's own card), or its port has been stable
    `dampening.STABLE_HOURS` since its last need (resolved by time: ``clears_at``); and ONE row
    per port whose newest proposal was approved and ended other than dampened (rolled back,
    unverified, NOT RESTORED, refused at its act), until a later need of the port or
    `dampening.ENDED_DAYS`. Read from the rows already read."""
    from modules import heal_notice
    from modules.heal import dampening as HDM

    newest = {}
    for d in rows:
        a = d.get("action") or {}
        if a.get("kind") != HDM.KIND or d.get("outcome") != "propose" or not a.get("device"):
            continue
        port = (a["device"], (a.get("interface") or "").lower())
        if float(d.get("epoch") or 0) >= float(newest.get(port, {}).get("epoch") or 0):
            newest[port] = d
    out = []
    for (host, _p), d in sorted(newest.items()):
        a, at = d.get("action") or {}, float(d.get("epoch") or 0)
        iface = a.get("interface") or ""
        last = max(at, HDM.last_need(rows, host, iface))
        done = d.get("applied") or {}
        ops = {"list": lst, "decision": d.get("id"), "kind": d.get("kind"), "interface": iface,
               "outcome": done.get("outcome") or "waiting", "trigger": a.get("trigger")}
        if not d.get("taken"):
            stable_at = last + HDM.STABLE_HOURS * 3600
            if now >= stable_at:
                continue
            out.append(row(
                source="heal", kind="dampening", key=d.get("id") or "?", level="warning",
                event=d.get("id"), devices=[host], since=at or None, clears_at=stable_at,
                what=f"A change to intent waits for a person: dampening on {host} {iface}",
                cause=(f"{d.get('words') or ''}. Nothing is sent until a person approves it by "
                       f"its hash with a reason (self-healing on {lst}, Tier 2: Propose); it "
                       f"lapses once {iface} has needed no bounce for {HDM.STABLE_HOURS} h"),
                action={"label": heal_notice.action_todo(HDM.KIND, "propose", host,
                                                         interface=iface),
                        "open": "heal_proposal", "list": lst, "decision": d.get("id"),
                        "device": host},
                operands=ops))
            continue
        if done.get("outcome") in (None, "", "dampened", "declined", "withdrawn"):
            continue
        ended_at = at + HDM.ENDED_DAYS * 86400
        if now >= ended_at or last > at:
            continue
        out.append(row(
            source="heal", kind="dampening", key=d.get("id") or "?",
            level="danger" if done["outcome"] in ("failed", "rolled_back") else "warning",
            event=d.get("id"), devices=[host], since=at or None, clears_at=ended_at,
            what=(f"The approved dampening of {host} {iface} on {lst}: "
                  f"{HDM.OUTCOME_WORDS.get(done['outcome'], done['outcome'])}"),
            # Nothing halts since the operator's decision of 2026-11-17 (C4493).
            cause=f"{done.get('words') or ''}. Approved by {done.get('by') or 'a person'}",
            action={"label": heal_notice.action_todo(HDM.KIND, done["outcome"], host,
                                                     interface=iface),
                    "href": f"/v2/device/{host}?tab=history"},
            operands=ops))
    return out


#: A held or failed port bounce and BGP session clear stay on Needs attention this long unless
#: a later one clears it, or a person acknowledges it (the step log keeps it for ever). A
#: can't-fix (a rolled-back heal included) never ages out: it stays until it is resolved or
#: acknowledged (C3620; the coordinator's decision of 2026-11-14 under the Phase 7 mode:
#: Needs attention is the one count, so an incident that needs a person is never only on
#: Incidents).
CANT_FIX_DAYS = 7


def _heal_cant_fix_rows(lst: str, rows: list, now: float, said: list, logged=None) -> list:
    """Board H, H8 (sections 9 and 12): ONE row per incident that stopped at can't fix
    (`heal_analysis.CANT_FIX`: the decision's can't fix, or an act whose symptom remained or
    that rolled back), at any age (C3620: it still needs a person), until a later decision
    finds its device with nothing to heal or a later heal of it is healed, or a person
    acknowledges it, as its `CLEARS` says. Opened: What
    to do (the action), then Mercury's facts (the cause: detected, the steps tried, their
    results), then the AI analysis, advisory, drawn from what it kept (``heal_analysis``, the
    template loads it when the item opens: never a call). *logged* is the step log's
    `steplog.incidents` as `heal_source` read it once for the pass, else read here."""
    from modules import heal_notice
    from modules.ai import heal_analysis as HA
    from modules.heal import diagnose_page, steplog

    got = steplog.incidents(lst, kept=True) if logged is None else logged
    if got["state"] == "unreadable":
        said.append(f"the step log cannot be read ({got['error']}), so no can't-fix is shown")
        return []
    from modules.heal import decisions as HD
    later = HD.later_done(rows)
    # Each incident's own triggers (their kind, rule, interface and other end), read once for
    # the network: Diagnose…'s runbook and target (H16's second part). Unreadable or gone, the
    # row's Diagnose… opens the dialog on its first choice.
    from modules.heal import incidents as INC
    from modules.heal import said as SAID
    every = INC.read(lst, kept=True)["incidents"]
    triggers = {i.get("id"): i.get("triggers") or [] for i in every}
    by_id = {i.get("id"): i for i in every}
    out = []
    for e in got["entries"]:
        if e.get("outcome") not in HA.CANT_FIX or not e.get("incident"):
            continue
        host, at = e.get("device") or "", float(e.get("epoch") or 0)
        if later.get(host, 0.0) > at:
            continue
        if INC.reopened_at(by_id.get(e["incident"])) > at:
            # C3702: its incident reopened since, its alert still firing, and is judged again:
            # this can't-fix no longer stands (its next decision says what does).
            continue
        steps = e.get("steps") or []
        failed = [s for s in steps if s.get("result") not in ("ok", "")]
        todo = (heal_notice.TODO_OUTCOME.get(e.get("outcome"))
                or heal_notice.TODO.get(e.get("kind") or "", heal_notice.TODO_DEFAULT))
        # C2817 (mock 3a) and C2823: what happened, in plain words, the facts drawn in place
        # (never "read the steps on History first", rule 5); the steps and ids under "Details
        # for the record"; and, where another device's change is the likeliest cause, that
        # device's button first, labelled as a hypothesis (the operator, 2026-11-09).
        last = failed[-1] if failed else {}
        likely = SAID.likely_elsewhere(by_id.get(e["incident"]) or {}, every)
        # The decision's own words only where the decision ended it (an act's outcome, a
        # symptom remaining or a rollback, says its own).
        decided = e.get("outcome") == "cant_fix"
        made = next((d for d in reversed(rows)
                     if d.get("id") in (e.get("decisions") or [])), None) if decided else None
        r = row(source="heal", kind="cant_fix", key=e["incident"], level="danger",
                event=e["incident"], devices=[host] if host else [], since=at or None,
                what=(((_heal_headline(lst, made, triggers.get(e["incident"])) if made
                        else e.get("headline")) if decided else "")
                      # C3543: the heading at most 70 characters; what stopped it, its
                      # words, opens the cause.
                      or f"Self-healing could not fix {host} on {lst}"),
                cause=bounded_cause(
                    ((e.get("outcome_words") if decided else "") or e.get("words") or "")
                    + (f". Where it stopped: {last.get('words')}"
                       if last.get("words") and last.get("step") != "decide"
                       and last.get("words") not in (e.get("words") or "") else ""),
                    "The AI analysis below is advisory: a person decides."),
                # Its buttons are the row's own: the likeliest cause's device, the device,
                # Diagnose… and Acknowledge… (mock 3a); no second "Open…".
                action={"label": f"{todo[0].upper()}{todo[1:]}"},
                operands={"list": lst, "incident": e["incident"],
                          "outcome": e.get("outcome"), "kind": e.get("kind"),
                          "mode": e.get("mode"),
                          "steps": [f"{s.get('step')}: {s.get('result')}: {s.get('words')}"
                                    for s in steps]})
        r["heal_cause"] = SAID.drawn(e.get("cause"))
        # The steps taken, on THE stepper, the step it stopped at leading (the operator,
        # 2026-11-11: an outcome "with the steps taken"; Lab 10's "notify an engineer with the
        # steps taken": the notice carries the same steps, `heal_notice.facts`).
        from modules.heal import run_card
        r["steps_taken"] = run_card.steps_card(host, e)
        r["likely"] = likely
        r["ack_placeholder"] = "The cause, if you know it (recorded with your name)"
        r["heal_analysis"] = {"network": lst, "incident": e["incident"]}
        # H17 (19.3, N14): Mercury's diagnosis attached to the incident, from the entry
        # already read; an Alert incident's (Tier 3) runs by itself before its notice, so one
        # not yet recorded is asked of its device's diagnosis lock (a file read, never a
        # device), and drawn running.
        r["heal_diagnosis"] = heal_diagnosis(lst, e)
        # Board H's amendment, artboard I (H16): Diagnose…, its runbook and target from the
        # incident's trigger, read from the row already read (nothing more is asked).
        r["diagnose"] = diagnose_page.from_incident(lst, e, triggers.get(e["incident"]))
        out.append(r)
    return out


def _heal_tail_rows(lst: str, now: float, said: list, logged=None) -> list:
    """ONE row per heal whose tail flagged (the operator, 2026-11-16, decisions (a) and (b);
    `heal.act.tail_card`): fixed on its verify, and its save to startup, its golden commit or
    its read again failed, did not match, or did not finish within its bound ("edge2 fixed, but
    its save to startup failed: ..."). Until a later heal of the device ends with its tail done,
    or a person acknowledges it (`CLEARS`). A read of the step log, never the device. *logged* as
    `_heal_cant_fix_rows` takes it."""
    from modules.heal import act, steplog
    from modules.heal import incidents as INC

    got = steplog.incidents(lst, kept=True) if logged is None else logged
    if got["state"] == "unreadable":
        said.append(f"the step log cannot be read ({got['error']}), so no heal's tail is shown")
        return []
    entries = got["entries"]
    out = []
    for e in entries:
        host, at = e.get("device") or "", float(e.get("epoch") or 0)
        if not host or not e.get("incident"):
            continue
        card = act.tail_card(lst, host, e, now)
        if card.get("state") != "flagged" or not card.get("flag"):
            continue
        if any(x.get("device") == host and float(x.get("epoch") or 0) > at
               and ((x.get("records") or {}).get("tail") or {}).get("state") == "ok"
               for x in entries):
            continue
        decision = (e.get("decisions") or [""])[-1]
        failed = [s for s in card["steps"] if s["state"] in ("failed", "running", "pending")]
        r = row(source="heal", kind="tail_flag", key=decision or e["incident"], level="warning",
                event=decision or e["incident"], devices=[host], since=at or None,
                what=card["flag"],
                cause=("Fixed on its verify; after it: "
                       + "; ".join(f"{s['words']}" for s in card["steps"])
                       + (f". Where it stopped: {failed[0]['words']}" if failed else "")),
                action={"label": "Open the incident",
                        "href": INC.incident_href(lst, e["incident"], device=host)},
                operands={"list": lst, "incident": e["incident"], "decision": decision})
        r["incident_page"] = {"id": e["incident"], "list": lst}
        out.append(r)
    return out


def _heal_capped_rows(lst: str, now: float, said: list) -> list:
    """Section 12: ONE row while the network's newest AI analysis of a can't-fix stopped at its
    cap (`heal_analysis.capped`), until the cap's period ends, an admin changes the cap, or a
    later analysis runs. Mercury never raises a cap."""
    from modules.ai import heal_analysis as HA

    try:
        got = HA.capped(lst, now=now)
    except Exception as exc:
        said.append(f"the AI analyses cannot be read ({exc})")
        return []
    if not got:
        return []
    period = "this month" if got["cap"] == "month" else "today"
    return [row(source="heal", kind="analysis_capped", key=f"{lst}:{got['cap']}",
                level="warning", since=got["at"], clears_at=got["ends"],
                what=(f"The AI analysis of what self-healing could not fix on {lst} stopped: "
                      f"its {got['cap']} cap is reached"),
                cause=(f"{got['words']}. Can't-fix notices still go, saying the analysis was not "
                       f"run, until the cap's period ends ({period}) or an admin raises it"),
                action={"label": "Raise the feature's cap in Settings › AI, or leave it off "
                                 "until the period ends",
                        "href": AI_SETTINGS_HREF},
                operands={"list": lst, "feature": HA.FEATURE, "cap": got["cap"],
                          "incident": got["incident"]})]


#: The guards whose hold a person resolves (docs/HEAL_TO_INTENT.md section 6: ``held`` without
#: *until*): each guard's action, its link and whether its row is one per network. A hold with
#: an *until* (3, 5, 7, 8) is checked again by self-healing itself at that time, so it is a fact
#: on the device's History, never a row (CLAUDE.md, "Needs attention": a fact nobody acts on).
HEAL_HELD_ACTIONS = {
    4: ("Adopt the change into {host}'s intent, or capture {host} after reverting it, so its "
        "saved config matches intent again", "/v2/device/{host}?tab=intent", False),
    # C2820's survey (rule 5): the devices are named on the row; the link opens their records.
    6: ("Open self-healing's records on History to find the rollout, template or event that "
        "changed them", "/v2/history?kind=heal", True),
    9: ("Open {host}'s History to find what keeps changing it, and fix that",
        "/v2/device/{host}?tab=history", False),
}

#: C3969: guard 4 holds only a device Mercury does not change since C3909 (`decide._g4`: an
#: observe-only device or a host, its operands `management` and `role`); its row opens the
#: device, whose page says it is observe-only or a host and offers nothing that changes it.
HEAL_HELD_OFF_ACTION = ("Open {host}, which Mercury only watches", "/v2/device/{host}")


def _held_off(g: dict) -> str:
    """PURE: ``host`` or ``observe`` when guard 4's hold *g* is `decide._g4`'s, a device
    Mercury does not change (its operands carry ``management``); "" for the hold it retired
    (C3909: a golden that departs from intent, whose records keep their words)."""
    from modules.inventory import management as M
    ops = g.get("operands") or {}
    if g.get("guard") != 4 or "management" not in ops:
        return ""
    return "host" if M.is_host({"role": ops.get("role")}) else "observe"


def _held_said(g: dict, d: dict, host: str) -> tuple:
    """``(title, cause)`` of a held row in a person's words (C2820's survey, item 4; the
    charter's rule 3: the guard's number and name were the cause's first words, and the
    departure was said three times). Each from the operands its guard records; a hold whose
    operands are not its guard's says the guard's own words. The guard's number and name stay
    in the row's record (``guard``, ``guard_name``), under its Details."""
    ops, n = g.get("operands") or {}, g.get("guard")
    words = g.get("words") or "a guard held it"
    off = _held_off(g)
    if off == "host":
        return (f"Self-healing does not change {host}: it is a host, not a network device",
                f"{host}'s role in NetBox makes it a Linux host Mercury manages services on, "
                "not a network device, so self-healing sends it nothing; Mercury still reads "
                "it")
    if off:
        return (f"Self-healing does not change {host}: NetBox marks it observe-only",
                f"NetBox's config context marks {host} observe-only, so Mercury reads it, "
                "captures it and reports what changed on it, and changes nothing. Self-healing "
                f"fixes {host} once it is marked manage in NetBox")
    if n == 4:
        return (f"Self-healing is paused on {host}: its saved config differs from intent",
                f"{host}'s saved config, its last saved configuration, differs from its intent, so "
                "Mercury has nothing approved to put back. Self-healing sends nothing to "
                f"{host} for this until a person decides which is right")
    if n == 9 and {"heals_last_hour", "heal_max_per_device_hour"} <= set(ops):
        who = ((d.get("person") or {}).get("words") or "").strip()
        return (f"Self-healing stopped fixing {host}: it was fixed as often in an hour as it "
                "may be",
                f"Self-healing fixed {host} {W.counted(ops['heals_last_hour'], 'time')} in the last hour, "
                f"the most it may ({ops['heal_max_per_device_hour']}), so it stopped fixing "
                f"{host} to avoid a loop"
                + (f"; the latest change was made outside Mercury ({who})" if who else "")
                + f". It sends nothing more to {host} for this until a person finds what keeps "
                  "changing it")
    if n == 6 and {"devices", "heal_max_devices_drifting", "within_seconds"} <= set(ops):
        # The devices the guard counted are its own measurement; the row's devices are the
        # ones it holds, drawn on the row, so the sentence names neither list.
        return (None,
                f"{ops['devices']} devices were changed within {ops['within_seconds']} s of "
                f"each other, more than {ops['heal_max_devices_drifting']}: that is a "
                "rollout, a template or an event across the network, not one device's fault, "
                "so Mercury fixes none of them by itself")
    return None, f"{(g.get('name') or 'a guard').capitalize()}: {words}"


#: A departing line's two sides, by its sign in `intent_match`'s lines, in the words the row
#: says (the operator, 2026-11-14, C3581), and the ways out of each: what each asks of
#: `intent_match.resolutions` (its words and what each asserts) and where it is done on v2
#: (`open`: ``deploy``, the device's Deploy plan, Mode B for a line on the device;
#: ``intent_edit``, its intent editor). The controls' words are the template's
#: (templates/v2/_attention.html, by the side's sign).
DEPARTURE_SIDES = {
    "-": ("on the device, not in intent", {"state": "differs", "removes": 1},
          ("deploy", "intent_edit")),
    "+": ("in intent, not on the device", {"state": "differs", "adds": 1},
          ("deploy", "intent_edit")),
}


def heal_departure(lst: str, host: str, lines: list, more: int = 0) -> dict:
    """What a guard-4 hold draws of *host*'s departure (C3581; the operator, 2026-11-14: "A
    departure row ... shows the exact lines: each with "in intent, not on the device" or "on
    the device, not in intent", and the action that resolves each"): ``{"list", "device",
    "lines", "groups", "more", "total"}``. *lines* are `intent_match`'s, as guard 4 recorded
    them (masked there): each ``{"line", "side"}``; *groups* one per side present, in the
    lines' order, each with its sign, its lines and its two ways out (``{"open", "do",
    "asserts", "note"}``, the words `intent_match.resolutions`'s own). Nothing here decides:
    which way out is a person's choice."""
    from modules.nsot import intent_match

    drawn, groups = [], {}
    for raw in lines:
        sign, text = str(raw)[:1], str(raw)[2:]
        if sign not in DEPARTURE_SIDES:
            continue
        side, asked, opens = DEPARTURE_SIDES[sign]
        drawn.append({"line": text, "side": side})
        if side not in groups:
            ways = intent_match.resolutions(asked)
            groups[side] = {"side": side, "sign": sign, "lines": [], "actions": [
                dict(w, open=o) for o, w in zip(opens, ways)]}
        groups[side]["lines"].append(text)
    return {"list": lst, "device": host, "lines": drawn, "groups": list(groups.values()),
            "more": int(more or 0), "total": len(drawn) + int(more or 0)}


def heal_held_decisions(rows: list) -> tuple:
    """``(singles, fleet)``: each device's NEWEST decision of *rows* that is held by a guard a
    person resolves (`HEAL_HELD_ACTIONS`, no ``until``), as ``[(host, decision)]`` by host, and
    those of a fleet guard (guard 6). The one selection of a person's hold: its Needs attention
    row (`_heal_held_rows`) and its notice (`heal_notice`'s "held", C2443) both read it."""
    newest = {}
    for d in rows:
        host = d.get("device") or ""
        if host and float(d.get("epoch") or 0) >= float(newest.get(host, {}).get("epoch") or 0):
            newest[host] = d
    singles, fleet = [], []
    for host, d in sorted(newest.items()):
        g = d.get("guard") or {}
        if d.get("outcome") != "held" or d.get("until") or g.get("guard") not in HEAL_HELD_ACTIONS:
            continue
        (fleet if HEAL_HELD_ACTIONS[g["guard"]][2] else singles).append((host, d))
    return singles, [d for _h, d in fleet]


def heal_held_action(g: dict, host: str) -> tuple:
    """``(label, href)``: what a person does about a hold by guard *g* on *host* (its row's
    action and its notice's What to do, C2443)."""
    label, href, _one = HEAL_HELD_ACTIONS[g["guard"]]
    if _held_off(g):
        label, href = HEAL_HELD_OFF_ACTION
    return label.format(host=host), href.format(host=host)


def _heal_held_rows(lst: str, rows: list) -> list:
    """Board H, H9 (docs/HEAL_TO_INTENT.md section 9's table, C2401): ONE row per device whose
    NEWEST decision is held by a guard a person resolves (`HEAL_HELD_ACTIONS`: 4, its golden
    departs from its intent; 9, healed past its rate), naming the guard and both operands; and
    ONE row per network for guard 6 (many devices departed at once), naming how many. A later
    decision of the device replaces it (resolves: its next incident is judged again), or a
    person acknowledges it with what they resolved. Read from the rows already read."""
    singles, fleet = heal_held_decisions(rows)
    out = []
    for host, d in singles:
        g = d.get("guard") or {}
        label, href = heal_held_action(g, host)
        ops = dict(g.get("operands") or {})
        # C3581: guard 4's departing lines are drawn on the row, each with its side and its
        # ways out (`heal_departure`), so not again under Details for the record.
        lines, more = ops.pop("lines", None) or [], ops.pop("lines_more", 0)
        # C2820 (rule 2): the golden's commit is a bare hash a person cannot open; the lines it
        # departs by are drawn on the row, and the decision (linked to its incident's page by
        # the record's `incident`) keeps the commit.
        ops.pop("golden_commit", None)
        title, said = _held_said(g, d, host)
        r = row(
            source="heal", kind="held", key=d.get("id") or "?", level="warning",
            event=d.get("id"), devices=[host], since=float(d.get("epoch") or 0) or None,
            what=title or f"Self-healing holds {host} on {lst}: {g.get('name') or 'a guard applied'}",
            cause=(said if title else f"{said}. Self-healing sends nothing to {host} for this "
                   "until it is resolved"),
            action={"label": label, "href": href},
            operands={"list": lst, "decision": d.get("id"), "incident": d.get("incident"),
                      "guard": g.get("guard"), "guard_name": g.get("name"), **ops})
        if g.get("guard") == 4 and lines:
            r["departure"] = heal_departure(lst, host, lines, more)
        out.append(r)
    if fleet:
        d = max(fleet, key=lambda x: float(x.get("epoch") or 0))
        g = d.get("guard") or {}
        hosts = sorted(x.get("device") for x in fleet)
        label, href, _one = HEAL_HELD_ACTIONS[6]
        _t, said = _held_said(g, d, "")
        # G6 (the operator's design, 2026-11-14): what the batch would fix, previewed, so a
        # hold while self-healing is not On names the switch that fixes it.
        try:
            from modules import control_strip
            p = control_strip.batch_preview(lst, rows)
        except Exception as exc:                      # noqa: BLE001 (the hold's row stands)
            log.warning("attention: %s's batch could not be previewed: %s", lst, exc)
            p = {"on": False}
        # C3823 (the operator's design, 2026-11-16): the card is only for guard 6 holds formed
        # while self-healing is On. While it is not, turning it on is the approval (the control
        # strip's line on Troubleshoot › Incidents, `control_strip.switch_preview`), so the row
        # names that switch and no card is drawn. C3981: the batch card itself was removed
        # with Fix all (the operator's decision 9, 2026-11-18), so a hold while it is On, or
        # whose mode cannot be read, is the ordinary held row below, its action one that
        # exists, never a row opening the removed card.
        try:
            from modules.heal import policy as HP
            heal_on = HP.current(lst).get("mode") == "auto"
        except Exception as exc:                      # noqa: BLE001 (the held row as below)
            log.warning("attention: %s's self-healing mode could not be read: %s", lst, exc)
            heal_on = True
        if p.get("on") and p.get("items") and not heal_on:
            from urllib.parse import quote
            n = len(p["items"]) + len(p.get("scripts") or [])
            out.append(row(
                source="heal", kind="held", key=d.get("id") or "?", level="warning",
                event=d.get("id"), devices=sorted({i["device"] for i in p["items"]}
                                                  | {o["device"] for o in p["others"]}
                                                  | {s["device"] for s in
                                                     p.get("scripts") or []}),
                since=float(d.get("epoch") or 0) or None,
                what=(f"Self-healing holds {W.counted(len(hosts), 'device')} on {lst}: "
                      f"{g.get('name') or 'many devices at once'}"),
                cause=(f"{said}. "
                       f"Self-healing is not On for {lst}: turning it on fixes the {n} open "
                       f"problem{'' if n == 1 else 's'} Mercury can fix, all at once, each "
                       "verified on its own"),
                action={"label": "Turn on self-healing (Troubleshoot › Incidents)",
                        "href": f"/v2/incidents?list={quote(lst)}#control-strip"},
                operands={"list": lst, "decision": d.get("id"), "guard": g.get("guard"),
                          "guard_name": g.get("name"), "incident": d.get("incident"),
                          "devices": len(hosts), **(g.get("operands") or {})}))
            return out
        out.append(row(
            source="heal", kind="held", key=d.get("id") or "?", level="warning",
            event=d.get("id"), devices=hosts, since=float(d.get("epoch") or 0) or None,
            what=(f"Self-healing holds {W.counted(len(hosts), 'device')} on {lst}: "
                  f"{g.get('name') or 'many devices at once'}"),
            cause=f"{said}. A person finds what changed them all",
            action={"label": label, "href": href},
            operands={"list": lst, "decision": d.get("id"), "guard": g.get("guard"),
                      "guard_name": g.get("name"), "incident": d.get("incident"),
                      "devices": len(hosts), **(g.get("operands") or {})}))
    return out


def _heal_bounce_rows(lst: str, rows: list, now: float) -> list:
    """Board H's amendment, H20 (19.4): ONE row per port whose NEWEST bounce decision was held
    by a guard (``held``: it is not tried again by itself), or was taken and ended other than
    bounced and stable (`bounce.OUTCOMES`: reverted, repaired, NOT RESTORED, still flapping,
    its adjacency not formed, its stability unread, refused at its apply), under
    `CANT_FIX_DAYS` old. A later bounce of the port replaces it (one that ends bounced clears
    it), or a person acknowledges it with what they found. Read from the rows already read."""
    from modules import heal_notice
    from modules.heal import bounce

    newest = {}
    for d in rows:
        a = d.get("action") or {}
        if a.get("kind") not in bounce.KINDS or not a.get("device"):
            continue
        port = (a["device"], (a.get("interface") or "").lower())
        if float(d.get("epoch") or 0) >= float(newest.get(port, {}).get("epoch") or 0):
            newest[port] = d
    out = []
    for (host, _p), d in sorted(newest.items()):
        a, at = d.get("action") or {}, float(d.get("epoch") or 0)
        if now - at > CANT_FIX_DAYS * 86400:
            continue
        g, done = d.get("guard") or {}, (d.get("applied") or {})
        iface = a.get("interface") or ""
        if d.get("outcome") == "held":
            what = (f"Self-healing held the bounce of {host} {iface} on {lst}: "
                    f"{g.get('name') or 'a guard applied'}")
            cause = (f"Guard {g.get('guard')}, {g.get('name')}: {g.get('words')}. Nothing was "
                     "sent, and it is not tried again by itself: the port stays as it is until "
                     "a person acts or a later incident is diagnosed")
            level = "warning"
        elif done.get("outcome") in bounce.OUTCOMES and done["outcome"] != "bounced":
            what = (f"Self-healing's bounce of {host} {iface} on {lst}: "
                    f"{bounce.OUTCOME_WORDS[done['outcome']]}")
            cause = (f"{done.get('words') or ''}. "
                     + ("Nothing was sent. " if done["outcome"] == "refused" else
                        "The configuration was never saved. "))
            level = "danger" if done["outcome"] in ("failed", "reverted", "repaired") \
                else "warning"
        else:
            continue
        out.append(row(
            source="heal", kind="bounce", key=d.get("id") or "?", level=level,
            event=d.get("id"), devices=[host], since=at or None,
            clears_at=at + CANT_FIX_DAYS * 86400, what=what, cause=cause.strip(),
            # The row's action is its notice's What to do (H23): one sentence for both.
            action={"label": heal_notice.action_todo(
                        a.get("kind") or "", done.get("outcome") or d.get("outcome") or "",
                        host, interface=iface, far_device=a.get("far_device") or "",
                        far_interface=a.get("far_interface") or ""),
                    "href": f"/v2/device/{host}?tab=history"},
            operands={"list": lst, "decision": d.get("id"), "kind": a.get("kind"),
                      "interface": iface, "outcome": done.get("outcome") or d.get("outcome"),
                      "guard": g.get("guard")}))
    return out


def _heal_clear_rows(lst: str, rows: list, now: float) -> list:
    """Board H's amendment, H21 and H23 (19.4): ONE row per BGP neighbour whose NEWEST session
    clear decision was held by a guard (``held``: it is not tried again by itself), or was
    taken and ended other than cleared (`session_clear.OUTCOMES`: the session not back, a soft
    clear that reset it, its state after unread, the device refusing the clear, refused at its
    act), under `CANT_FIX_DAYS` old. A later clear of the neighbour replaces it (one that ends
    cleared clears it), or a person acknowledges it with what they found. A clear waiting for
    a person (Tier 2, off a network marked lab) is the proposal's own row. Read from the rows
    already read."""
    from modules import heal_notice
    from modules.heal import session_clear

    newest = {}
    for d in rows:
        a = d.get("action") or {}
        if a.get("kind") not in session_clear.KINDS or not a.get("device"):
            continue
        key = (a["device"], (a.get("peer") or "").lower())
        if float(d.get("epoch") or 0) >= float(newest.get(key, {}).get("epoch") or 0):
            newest[key] = d
    out = []
    for (host, _p), d in sorted(newest.items()):
        a, at = d.get("action") or {}, float(d.get("epoch") or 0)
        if now - at > CANT_FIX_DAYS * 86400:
            continue
        g, done = d.get("guard") or {}, (d.get("applied") or {})
        peer = a.get("peer") or ""
        if d.get("outcome") == "held":
            what = (f"Self-healing held the clear of {host}'s BGP neighbour {peer} on {lst}: "
                    f"{g.get('name') or 'a guard applied'}")
            cause = (f"Guard {g.get('guard')}, {g.get('name')}: {g.get('words')}. Nothing was "
                     "sent, and it is not tried again by itself: the session stays as it is "
                     "until a person acts or a later incident is diagnosed")
            level, outcome = "warning", "held"
        elif done.get("outcome") in session_clear.OUTCOMES and done["outcome"] != "cleared":
            outcome = done["outcome"]
            what = (f"Self-healing's clear of {host}'s BGP neighbour {peer} on {lst}: "
                    f"{session_clear.OUTCOME_WORDS[outcome]}")
            cause = (f"{done.get('words') or ''}. "
                     + ("Nothing was sent. " if outcome == "refused" else
                        "No configuration line changed. "))
            level = "danger" if outcome in ("not_back", "reset") else "warning"
        else:
            continue
        out.append(row(
            source="heal", kind="clear", key=d.get("id") or "?", level=level,
            event=d.get("id"), devices=[host], since=at or None,
            clears_at=at + CANT_FIX_DAYS * 86400, what=what, cause=cause.strip(),
            action={"label": heal_notice.action_todo("session_clear", outcome, host, peer=peer),
                    "href": f"/v2/device/{host}?tab=history"},
            operands={"list": lst, "decision": d.get("id"), "kind": a.get("kind"),
                      "peer": peer, "variant": a.get("variant"),
                      "outcome": done.get("outcome") or d.get("outcome"),
                      "guard": g.get("guard")}))
    return out


def _heal_interrupted_rows(lst: str, rows: list, found=None) -> list:
    """Board H, H6: ONE row per heal whose job ended before it recorded its outcome, recorded
    (`interrupted.reap`, outcome ``interrupted``) or found at this read and not yet recorded
    (`interrupted.find`, a read), until a later decision finds its device with nothing to heal
    or a later heal of it is healed, or a person acknowledges it with what they found."""
    from modules.heal import decisions as HD
    from modules.heal import interrupted

    later = {}
    for d in rows:
        done = (d.get("outcome") == "nothing"
                or (d.get("applied") or {}).get("outcome") == "healed")
        if done:
            later[d.get("device")] = max(later.get(d.get("device"), 0.0),
                                         float(d.get("epoch") or 0))
    if found is None:
        got = interrupted.find(lst, kept=True)
        found = got["found"] if got["state"] == "ok" else []
    pending = {d["id"]: d for d in found}
    out = []
    for d in rows:
        recorded = (d.get("applied") or {}).get("outcome") == interrupted.OUTCOME
        if not recorded and d.get("id") not in pending:
            continue
        host = d.get("device") or ""
        at = float(d.get("epoch") or 0)
        if later.get(host, 0.0) > at:
            continue
        said = ((d.get("applied") or {}).get("words") if recorded else
                interrupted.words(lst, pending[d["id"]], {"state": "ok"}))
        try:
            halt = HD.halted(lst, kept=True)
        except Exception as exc:
            halt = {"words": f"whether it is halted cannot be read ({exc})", "id": "?"}
        halted = (f" Self-healing on {lst} is halted (guard {halt.get('guard')}): nothing more "
                  "is healed there until the halt is lifted." if halt.get("id") else "")
        # C2441: the halt an interrupted heal leaves is lifted on its own item (the halted row,
        # `_heal_halted_rows`, carries Lift the halt), named here so the way out is on screen.
        lift = (" Then lift the halt with a reason on its own item, “Self-healing halted on "
                f"{lst}” (Lift the halt…)" if halt.get("id") and halt.get("id") != "?" else "")
        out.append(row(
            source="heal", kind="interrupted", key=d.get("id") or "?", level="danger",
            event=d.get("id"), devices=[host] if host else [], since=at or None,
            what=(f"Self-healing on {lst}: the heal of {host} was interrupted, and what reached "
                  "the device is not known"),
            cause=((said or "its job ended before it recorded its outcome")
                   + (". Mercury recorded it; its incident stays open on it (only a healed "
                      "heal closes one)." if recorded else
                      ". Found at this read; the heal runner records it at its next pass.")
                   + halted),
            action={"label": (f"Read the heal's steps on {host}'s History, read {host} against "
                              "its saved config (Check drift now on its page), then acknowledge with "
                              "what you found" + (f".{lift}" if lift else "")),
                    "href": f"/v2/device/{host}?tab=history"},
            operands={"list": lst, "decision": d.get("id"), "incident": d.get("incident"),
                      "recorded": recorded}))
    return out


def reload_unverified_source(found=None) -> dict:
    """Each device whose newest reload record ended NOT VERIFIED (C2240): it answered on
    SSH's port after the reload and could not be signed in to within the verify's bound, so
    nobody knows it runs what it ran. ONE row per device, standing until a later record
    replaces it (Verify again on its page, or another reload). One record file per network,
    never a device."""
    from modules.nsot import listref, reload_op

    started = time.time()
    label = "Reloads not verified"
    rows, unread = [], []
    try:
        names = listref.names() if found is None else sorted(found)
    except Exception as exc:                          # noqa: BLE001 (said as the source's error)
        return source_result("reloads", label, read_at=started, took_ms=0,
                             error=f"the networks could not be listed: {type(exc).__name__}")
    for network in names:
        try:
            got = reload_op.unverified(network) if found is None else found[network]
        except (OSError, ValueError) as exc:
            unread.append(f"{network} ({exc})")
            continue
        for rec in got:
            host = rec.get("device", "?")
            detail = next((s.get("detail", "") for s in rec.get("steps") or []
                           if s.get("step") == "verify"), "")
            who = rec.get("by") or "nobody recorded"
            what_ran = "Verify again" if rec.get("kind") == "verify_again" else "The reload"
            rows.append(row(
                source="reloads", kind="unverified", key=f"{network}:{host}", level="warning",
                devices=[host], since=_ts(rec.get("at")),
                what=(f"{host} came back from its reload and was not verified: nobody knows "
                      "it runs what it ran"),
                cause=(f"{what_ran} of {rec.get('at', '?')} by {who} ({network}) could not "
                       "sign in after its SSH port answered"
                       + (f": {detail}" if detail else "") + "."),
                action={"label": (f"Verify again on {host}'s page: it signs in within 3 "
                                  "minutes and compares what it runs with its committed "
                                  "saved config, sending nothing"),
                        "href": f"/v2/device/{host}?op=reload_verify&list={network}"},
                operands={"device": host, "list": network, "reload_at": rec.get("at", "")}))
    error = ("the reload record could not be read for " + "; ".join(unread)) if unread else ""
    return source_result("reloads", label, read_at=started,
                         took_ms=int((time.time() - started) * 1000), rows=rows, error=error,
                         checked=f"{W.counted(len(names), 'network')}' reload records, {len(rows)} "
                                 "ended not verified")


def host_key_window_source(found=None) -> dict:
    """Each CLOSED planned window that kept new SSH host keys (the operator, 2026-10-16): one
    row, "<n> new host keys accepted during '<reason>'", until a person acknowledges it. The
    summaries are written once, by a reader that sees the window close
    (`host_keys.close_windows`); this only reads them, so a page read writes nothing. A
    window that kept no key is in History and is no row: nothing was taken unreviewed. One
    file read; a summaries file that cannot be read is this source's error, itself a row."""
    from modules import host_keys as hk

    started = time.time()
    label = "SSH host keys kept under a planned window"
    got = hk.summaries() if found is None else found()
    took = int((time.time() - started) * 1000)
    if got["state"] == "unreadable":
        return source_result("host_key_windows", label, read_at=started, took_ms=took,
                             error=(f"the windows' summaries ({hk.SUMMARIES}) could not be "
                                    f"read: {got.get('error')}"))
    rows = []
    # One row per window, from its LATEST summary: a correction (C1389) appends one counting
    # the keys by the window each is credited to now, so a window whose keys were moved to a
    # later one claims none, and the later one's row is a new event to acknowledge.
    windows = hk.latest_summaries(got["rows"])
    for s in windows:
        keys = s.get("keys") or []
        if not int(s.get("count") or 0):
            continue
        named = "; ".join(f"{k.get('device') or k.get('ip')} {k.get('fingerprint')} (was "
                          f"{k.get('replaced') or 'none recorded'})" for k in keys[:10])
        more = f"; and {len(keys) - 10} more" if len(keys) > 10 else ""
        c = s.get("corrected") or {}
        fixed = (f" Corrected {c.get('at', '?')} by {c.get('by') or 'an unrecorded person'} "
                 f"({c.get('finding', '')}): it said {c.get('was_count', '?')}, because "
                 f"{c.get('why', '')}." if c else "")
        rows.append(row(
            source="host_key_windows", kind="window", key=s["window"], level="warning",
            what=hk.summary_words(s),
            cause=(f"The planned window declared by {s.get('by') or 'an unrecorded person'} "
                   f"({hk.window_words(s)}; closed "
                   f"{s.get('closed_at') or 'at an unrecorded time'}) "
                   f"expected new SSH host keys, so Mercury kept each new key it met without a "
                   f"person reviewing it: {named}{more}.{fixed}"),
            action={"label": ("Review each device's new key and the one it replaced in "
                              "History, then acknowledge with what you found"),
                    "href": "/v2/history?kind=hostkeys&since=30"},
            devices=sorted({k.get("device") for k in keys if k.get("device")}),
            since=_ts(s.get("closed_at")), event=hk.summary_event(s),
            # The window by its own times (C1389: the raw id read as a start and an equal
            # end); the id stays the row's key and its event, never drawn.
            operands={"window": hk.window_words(s), "list": s.get("list", ""),
                      "count": int(s.get("count") or 0)}))
    return source_result("host_key_windows", label, read_at=started, took_ms=took, rows=rows,
                         checked=(f"{W.counted(len(windows), 'closed window')} that expected new "
                                  f"keys, {len(rows)} of them kept one or more"))


def console_ztp_source(found=None) -> dict:
    """Each device whose LATEST console run (out-of-band ZTP, modules/nsot/console_ztp.py)
    needs a person: a survey or kick-start that found it not factory-blank, or one that stopped
    before its end (an abort, a closed console, its bound, an unverified end). One row per
    device, about that run (its event is the run's id), until a later run ends well or a person
    acknowledges it. One file read (the installation's index), and one manifest read per
    network a row names; an index that cannot be read is this source's error, itself a row.
    A row's action opens its device's page once its Create ran (the device is in its
    network's manifest, so the page draws the console card); before that, it names its step
    alone, since Devices › Add device… is where the card is (C1575)."""
    import os
    from urllib.parse import quote

    from modules.config import get_list_data_dir
    from modules.nsot import console_ztp as Z
    from modules.nsot import manifest
    from modules.redact import redact_text

    named = {}

    def page_of(lst: str, dev: str) -> dict:
        if lst not in named:
            try:
                entries = manifest.load(os.path.join(get_list_data_dir(lst), "config_repo"))
                named[lst] = {e.get("name") for e in (entries.get("devices") or {}).values()}
            except Exception as exc:              # noqa: BLE001 (the label alone, logged)
                log.warning("attention: %s's manifest could not be read for its console rows "
                            "(%s)", lst, type(exc).__name__)
                named[lst] = set()
        return ({"href": f"/v2/device/{quote(dev, safe='')}?list={quote(lst, safe='')}"}
                if lst and dev in named[lst] else {})

    started = time.time()
    label = "Console surveys and kick-starts"
    got = Z.read_index() if found is None else found()
    took = int((time.time() - started) * 1000)
    if got["state"] == "unreadable":
        return source_result("console_ztp", label, read_at=started, took_ms=took,
                             error=(f"the console ZTP index ({Z.INDEX}) could not be read: "
                                    f"{got.get('error')}"))
    rows = []
    for key, entry in sorted(got["devices"].items()):
        kind = Z.problem(entry)
        if kind is None:
            continue
        latest = entry.get("latest") or {}
        dev = entry.get("device") or "?"
        run = {Z.KIND_SURVEY: "console survey", "onboard": "out-of-band onboarding"}.get(
            latest.get("kind"), "console kick-start")
        said = redact_text("; ".join(latest.get("reasons") or [])
                           or latest.get("reason") or "no reason was recorded")
        cause = (f"The {run} of {latest.get('at', '?')} by {latest.get('actor') or 'someone'} "
                 f"(network {entry.get('list')}, NetBox device {entry.get('device_id')}, over "
                 f"console-server port {latest.get('port_id')}) ended "
                 f"{latest.get('outcome', '?')}: {said}")
        operands = {"list": entry.get("list", ""), "device_id": entry.get("device_id"),
                    "run": latest.get("id", ""), "outcome": latest.get("outcome", ""),
                    "port_id": latest.get("port_id")}
        if kind == "not_blank":
            rows.append(row(
                source="console_ztp", kind="not_blank", key=key, level="warning",
                event=latest.get("id"), devices=[dev], since=_ts(latest.get("at")),
                what=f"{dev}'s {run} found it not factory-blank: no kick-start types on it",
                cause=cause, operands=operands,
                action={"label": (f"Return {dev} to its factory state (erase its startup "
                                  "configuration and reload it), then survey its console "
                                  "again"), **page_of(entry.get("list") or "", dev)}))
        else:
            rows.append(row(
                source="console_ztp", kind="failed", key=key,
                level="danger" if latest.get("kind") == Z.KIND_KICKSTART else "warning",
                event=latest.get("id"), devices=[dev], since=_ts(latest.get("at")),
                what=f"{dev}'s {run} stopped before its end ({latest.get('outcome', '?')})",
                cause=cause, operands=operands,
                action={"label": (f"Read the run's transcript, check console-server port "
                                  f"{latest.get('port_id')} and {dev}, then "
                                  + ("onboard it again (Devices › Add device…, Out-of-band "
                                     "(console))" if latest.get("kind") == "onboard"
                                     else "survey its console again")),
                        **page_of(entry.get("list") or "", dev)}))
    return source_result("console_ztp", label, read_at=started, took_ms=took, rows=rows,
                         checked=(f"{W.counted(len(got['devices']), 'device')} with a console survey or "
                                  f"kick-start, {len(rows)} whose latest run needs a person"))


# ---------------------------------------------------------------------------
# Source: AI spend against the day cap, and background AI features against their caps and
# estimates (PHASE8_PLAN 18.3 rules 4 and 10c; C1843, C2056)
# ---------------------------------------------------------------------------

#: Where an admin changes a background feature: Settings › Installation › AI (board AI3,
#: PHASE8_PLAN 18.6; routes/settings_v2.py).
AI_SETTINGS_HREF = "/v2/settings/installation?tab=ai"
#: Every AI spend row's action opens the top bar's spend panel (board AI2's "Open the spend
#: panel"), in place on whatever page draws the row: ``"open": "ai_spend_panel"``, written as a
#: literal at each row so tests/test_next_steps_act.py's scan finds it (`_attention.html`,
#: nmas_v2.js `aiSpendOpen`).
#: Where the day cap is changed: Settings › Installation › AI, the AI (hosted) card.
AI_DAY_CAP_WORDS = "Settings › Installation › AI, the AI (hosted) card"


def _ai_period_end(which: str, today: str, zone: str) -> float:
    """When the cap's day or month holding *today* ends, as an epoch."""
    import datetime as _dt

    from modules.ai import calls

    d = _dt.date.fromisoformat(today)
    nxt = (d + _dt.timedelta(days=1) if which == "day" else
           (d.replace(day=1) + _dt.timedelta(days=32)).replace(day=1))
    return calls.day_start(nxt.isoformat(), zone).timestamp()


def _ai_day_cap_rows(usd: float, cap: float, today: str, zone: str) -> list:
    """Today's AI spend against the installation's day cap (rule 10c, C2056; the chip's
    thresholds, `spend.WARN_AT`): one DAY_WARNING row at 50% (warning) or 80% (danger), or one
    DAY_REACHED row (danger) once today's spend is at or over the cap; none under 50%."""
    from modules.ai import spend

    ratio = spend._ratio(usd, cap)
    warned = spend.warning_of(ratio)
    if not warned:
        return []
    pct = spend.whole_pct(ratio)
    operands = {"spent_usd": round(usd, 6), "cap_usd": cap, "cap": "day (installation)",
                "day": today}
    if ratio >= 1.0:
        return [row(
            source="ai_spend", kind="day_reached", key=f"day_cap:{today}", level="danger",
            clears_at=_ai_period_end("day", today, zone), operands=operands,
            what=f"AI spend reached the day cap ({_money.usd(usd)} of {_money.usd(cap)})",
            cause=(f"{_money.usd(usd, exact=True)} spent today (since midnight {zone}, the day cap's boundary), "
                   f"{pct}% of the installation's day cap {_money.usd(cap, exact=True)}: every AI call is "
                   "refused until the day ends, people's presses and background features "
                   "alike"),
            action={"label": ("Open the spend panel to see what spent it; leave it until the "
                              f"day ends, or an admin changes the day cap on {AI_DAY_CAP_WORDS}"),
                    "open": "ai_spend_panel"})]
    return [row(
        source="ai_spend", kind="day_warning", key=f"day_cap:{today}",
        level="danger" if warned == "80" else "warning",
        clears_at=_ai_period_end("day", today, zone), operands=operands,
        what=f"AI spend is at {pct}% of the day cap ({_money.usd(usd)} of {_money.usd(cap)})",
        cause=(f"{_money.usd(usd, exact=True)} spent today (since midnight {zone}, the day cap's boundary), {pct}% "
               f"of the installation's day cap {_money.usd(cap, exact=True)} (warned at {warned}%). At the cap "
               "every AI call is refused until the day ends, people's presses and background "
               "features alike; a call is refused sooner when its worst case would pass what "
               "is left"),
        action={"label": ("Open the spend panel to see what is spending, and turn a background "
                          "feature off there if it should stop; an admin may change the day "
                          f"cap on {AI_DAY_CAP_WORDS}"),
                "open": "ai_spend_panel"})]


def _ai_over_estimate_row(f: dict):
    """A background feature whose average daily spend since it was turned on is at or above
    `spend.OVER_ESTIMATE_AT` of the estimate it was approved at (rule 10c, C2056): one
    OVER_ESTIMATE row (warning), else None."""
    from modules.ai import spend

    if not f.get("over_estimate"):
        return None
    name, net = f["words"], f["network"]
    actual, est = f["actual_usd_per_day"], f["estimate"]["usd_per_day"]
    pct, n = spend.whole_pct(f["ratio"]), f["actual_days"]
    return row(
        source="ai_spend", kind="over_estimate", key=f"{net}:{f['feature']}:estimate",
        level="warning",
        what=(f"{name} on {net} is running at {pct}% of the estimate it was approved at "
              f"({_money.usd(actual, exact=True)} a day against {_money.usd(est, exact=True)})"),
        cause=(f"{name} averaged {_money.usd(actual, exact=True)} a day on {net} over the {n} complete "
               f"day{'' if n == 1 else 's'} since {f['on_by'] or 'an admin'} turned it on "
               f"({f['on_at'] or 'time not recorded'}), against the estimate {_money.usd(est, exact=True)} a day "
               f"shown then: {pct}% of it, and a row is raised from "
               f"{spend.whole_pct(spend.OVER_ESTIMATE_AT)}%"),
        operands={"actual_usd_per_day": round(actual, 6), "estimate_usd_per_day": est,
                  "days": n, "network": net, "feature": f["feature"]},
        action={"label": (f"Open the spend panel to review {name}'s trigger, caps and estimate "
                          f"against actual on {net}; turn it off there, or turn it on again in "
                          "Settings › AI with a new estimate"),
                "open": "ai_spend_panel", "href": AI_SETTINGS_HREF})


#: Where the AI card's Test is, which asks the provider again after an admin raised its limit.
AI_CARD_HREF = "/v2/settings/installation?tab=ai#card-ai"


def _ai_workspace_limit_row():
    """The provider's workspace usage limit while it is held (C2084, `provider_limit`): one
    WORKSPACE_LIMIT row (danger) naming the provider's words and the moment, clearing at it by
    time, or when a call is answered (the hold cleared); else None."""
    from modules.ai import provider_limit

    hold = provider_limit.holding()
    if not hold:
        return None
    said = provider_limit.said(hold)
    when = (f"until {said['until']['at']}" if said["until"] else
            f"until {said['recheck']['at']}, when Mercury asks the provider again (it "
            "named no moment)")
    return row(
        source="ai_spend", kind="workspace_limit", key="workspace_limit", level="danger",
        since=_ts(hold["since"]), clears_at=_ts(hold["recheck_at"]),
        # C3290: its moment an instant, the headline drawn in the viewer's zone.
        what=said["screen"],
        cause=(f"The provider refused call {hold.get('call_id') or '(not recorded)'} at "
               f"{hold['since']}"
               + (f" (HTTP {hold['status']})" if hold.get("status") else "")
               + f": “{said['provider']}”. Mercury refuses every AI call {when}, without "
               "asking the provider: people's presses and background features alike; the AI "
               "(hosted) card's Test still asks, and an answer clears it"),
        operands={"since": hold["since"], "until": hold.get("until"),
                  "recheck_at": hold["recheck_at"], "provider": said["provider"]},
        action={"label": ("An admin raises the workspace's usage limit in the provider's "
                          "console, then presses Test on Settings › Installation › AI, "
                          f"the AI (hosted) card, which asks the provider again; or wait {when}"),
                "open": "ai_spend_panel", "href": AI_CARD_HREF})


def _ai_uncapped_row():
    """The installation's day cap unset, read while hosted AI is on (the operator, 2026-10-29,
    item 5; the one standing spend row, PHASE8_PLAN 18.3 rule 10c): one UNCAPPED row (warning)
    naming the cap, who unset it, when and their reason from the installation's settings
    record (`installation_settings.no_cap_record`), the action (set a cap on the AI (hosted)
    card) and that it clears only when one is set. The day cap is the only AI cap that can be
    unset: a background feature's are positive amounts (`ai.background._caps`)."""
    from modules import installation_settings as I

    got = I.no_cap_record()
    if got["state"] == "ok":
        said = (f"{got['actor_label'] or 'an admin'} unset it "
                f"{got['at_iso'] or '(the time was not recorded)'}, "
                + (f"giving the reason “{got['reason']}”" if got["reason"] else
                   "before a reason was asked, so none is recorded"))
    elif got["state"] == "unreadable":
        said = ("who unset it, when and why are not known: the installation's settings "
                f"record could not be read ({got.get('error') or 'no reason given'})")
    else:
        said = ("who unset it, when and why are not recorded: no Save of the AI (hosted) "
                "card set no cap")
    return row(
        source="ai_spend", kind="uncapped", key="uncapped:day", level="warning",
        since=_ts(got.get("at_iso")),
        what="AI spend uncapped: the installation's day cap is unset",
        cause=(f"The installation's day cap (Cap per day, on {AI_DAY_CAP_WORDS}) is unset: "
               f"{said}. Mercury refuses no AI call for the day's spend, people's presses and "
               "background features alike (each background feature's own day and month caps "
               "still apply); the provider's own limit is the only backstop, and the provider "
               "bills what is spent"),
        operands={"cap": "day (installation)", "cap_usd": None,
                  "by": got.get("actor_label", ""), "at": got.get("at_iso", ""),
                  "reason": got.get("reason", ""), "record": got["state"]},
        action={"label": (f"An admin sets a day cap on {AI_DAY_CAP_WORDS}: untick No cap, give "
                          "an amount and Save"),
                "open": "ai_spend_panel", "href": AI_CARD_HREF})


def _ai_unrecorded_rows() -> list:
    """One ``unrecorded`` row (danger) per call whose row the record of AI calls refused
    (C2047, `reservations.unrecorded`): its cost is held against the caps until the record takes
    the row, which Mercury asks again at every AI call; it clears then (resolves). Read whatever
    AI's state: such a call was sent while AI was on. An unreadable reservations store makes no
    row here (it refuses every call itself, said on the refusal)."""
    from modules.ai import reservations

    got = reservations.unrecorded()
    rows = []
    for c in got["calls"]:
        many = f" ({c['rows']} requests of a batch)" if c["rows"] > 1 else ""
        rows.append(row(
            source="ai_spend", kind="unrecorded", key=f"unrecorded:{c['id']}", level="danger",
            since=_ts(c["at"]),
            what=f"AI call {c['id']}'s cost could not be recorded",
            cause=(f"The record of AI calls refused the row of {c['id']}{many}"
                   + (f" ({c['feature']})" if c["feature"] else "")
                   + f", sent at {c['at']}: the call is missing from History, and its cost "
                   f"{_money.usd(c['usd'], exact=True)} is held against the AI caps as a call in flight, today "
                   "and every day until the record takes the row"),
            operands={"call_id": c["id"], "usd": round(c["usd"], 6), "at": c["at"],
                      "rows": c["rows"]},
            action={"label": ("Find why the record of AI calls refuses writes (its disk or "
                              "records database); Mercury asks it to take the row again at "
                              "every AI call, and this row clears when it does"),
                    "open": "ai_spend_panel"}))
    return rows


def _ai_approval_rows(due, now=None) -> list:
    """One ``approval`` row per background feature switched on whose 14-day approval ends within
    3 days or has ended (`background.approvals_due`, decision 5 of boards AI1 to AI5; C1953):
    warning while it is still in force, danger once it has ended (the gateway refuses its
    calls). It clears when an admin turns it on again (a new approval) or off, never by time,
    since an ended approval still needs that decision."""
    from modules.ai import background

    at = background.epoch_of(now)
    rows = []
    for net, feature, entry, ends in due:
        name = background.FEATURES.get(feature, {}).get("words", feature)
        ends_iso = _iso(ends)
        ended = at >= ends
        left = ends - at
        days = int(left // 86400)
        when = ("" if ended else
                f"in {days} day{'' if days == 1 else 's'}" if days >= 1 else "in under a day")
        rows.append(row(
            source="ai_spend", kind="approval", key=f"{net}:{feature}:approval",
            level="danger" if ended else "warning", since=_ts(entry.get("at")),
            what=(f"The approval of {name} on {net} ended {ends_iso}" if ended else
                  f"The approval of {name} on {net} ends {when}"),
            cause=(f"{name} was turned on for {net} by {entry.get('by') or 'an admin'} at "
                   f"{entry.get('at')}, approved for {background.APPROVAL_DAYS} days with the "
                   f"estimate shown then; its approval "
                   + (f"ended {ends_iso}, so the gateway refuses its calls until an admin "
                      "turns it on again" if ended else
                      f"ends {ends_iso}, and from then the gateway refuses its calls until an "
                      "admin turns it on again")),
            operands={"network": net, "feature": feature, "approved_at": entry.get("at"),
                      "ends_at": ends_iso, "approval_days": background.APPROVAL_DAYS,
                      "renew_days": background.RENEW_DAYS},
            action={"label": (f"Turn {name} on again for {net} in Settings › AI, accepting "
                              f"its current estimate (a new {background.APPROVAL_DAYS} days), "
                              "or turn it off"
                              + ("" if ended else f"; else it stops {ends_iso}")),
                    "open": "ai_spend_panel", "href": AI_SETTINGS_HREF}))
    return rows


#: The rows a background feature raises on the AI spend source (its cap reached, its cap
#: neared, its spend over its estimate): what its checked line counts as features (C2231).
AI_FEATURE_ROW_KINDS = ("stopped", "warning", "over_estimate")


def ai_spend_source(now=None) -> dict:
    """AI spend where someone should act (PHASE8_PLAN 18.3 rules 4 and 10c; one standing spend
    row only, the day cap unset):

    - while AI is on and the installation's day cap is unset (an admin chose no cap; the
      operator, 2026-10-29): one UNCAPPED row (warning), who unset it, when and why
      (`_ai_uncapped_row`), clearing when a cap is set;

    - while AI is on (`spend.hosted_on`, as the chip reads it) and a day cap is set, today's
      spend against the installation's day cap (`_ai_day_cap_rows`): a row at 50% and 80% of
      it, and once it is reached;
    - each background AI feature on, on each network, against its own day and month caps
      (`spend.feature_summaries`): one STOPPED row (danger) for a cap a refusal shows it
      reached this period, else one WARNING row at 50% (warning) or 80% (danger) of its nearer
      cap; and, apart from those, one OVER_ESTIMATE row while it runs at or above 150% of its
      estimate (`_ai_over_estimate_row`).

    - while AI is on and the provider's workspace usage limit is held (C2084,
      `_ai_workspace_limit_row`): one WORKSPACE_LIMIT row (danger), the provider's words and
      the moment, clearing at it or when a call is answered.

    - each background feature switched on whose approval ends within 3 days, or has ended
      (`background.approvals_due`, `_ai_approval_rows`; C1953): one APPROVAL row, warning
      before its end and danger after, read from the switches alone, whatever the spend.

    Every row opens the spend panel. The read is bounded (CLAUDE.md, enterprise scale): with a
    feature on, the month's window of the record of AI calls, today's spend summed from it;
    else, with AI on and a day cap, today's window alone (`calls.spent_usd`); else nothing."""
    from modules.ai import background, calls, gateway, spend

    started = time.time()
    label = "AI spend: the day cap and background features"
    try:
        on = background.enabled()
        due = background.approvals_due(now)
        cap = gateway.day_cap()
        hosted = spend.hosted_on()
    except Exception as exc:                                    # noqa: BLE001 (said, a row)
        return source_result("ai_spend", label, read_at=started, took_ms=0,
                             error=f"the AI settings could not be read: {exc}")
    # An approval ending within 3 days, or ended (C1953, decision 5): read from the switches
    # alone, whatever the spend, and whether or not AI is on now.
    approval_rows = _ai_approval_rows(due, now)
    approval_said = (f"{W.counted(len(due), 'background feature approval')} ending within "
                     f"{background.RENEW_DAYS} days or ended")
    why_no_day = ("" if hosted and cap is not None else
                  "AI is off (hosted AI is not allowed, or no provider key is set), so the day "
                  "cap was not judged" if not hosted else
                  "no day cap is set (an admin chose no cap), so today's spend was not judged "
                  "against one")
    # The provider's workspace usage limit (C2084), while AI is on: with AI off no call is made
    # whatever the provider would answer, and the chip says "AI off".
    limit = _ai_workspace_limit_row() if hosted else None
    # A call whose row the record refused (C2047), whatever AI's state now.
    unrecorded_rows = _ai_unrecorded_rows()
    # The day cap unset (the operator, 2026-10-29): standing while AI is on; with AI off no
    # call is made, whatever the cap.
    uncapped = [_ai_uncapped_row()] if hosted and cap is None else []
    limit_rows = uncapped + ([limit] if limit else []) + approval_rows + unrecorded_rows
    limit_said = ("the provider's workspace usage limit is held" if limit else
                  "no provider workspace usage limit is held" if hosted else
                  "AI is off, so the provider's workspace usage limit was not read")
    limit_said = f"{limit_said}; {approval_said}" + (
        f"; {W.counted(len(unrecorded_rows), 'call')} whose row the record of AI calls refused, their "
        "cost held against the caps" if unrecorded_rows else "") + (
        "; the installation's day cap is unset, so AI spend is uncapped" if uncapped else "")
    if not on and why_no_day:
        return source_result("ai_spend", label, read_at=started,
                             took_ms=int((time.time() - started) * 1000), rows=limit_rows,
                             checked=(f"no background AI feature is on for any network, and "
                                      f"{why_no_day}: no spend was read; {limit_said}"))
    zone = calls.boundary()
    today = calls.today(now, zone)
    got = (calls.rows_since(spend.month_start(today, zone)) if on else
           calls.spent_usd(today, zone))
    if got["state"] == "unreadable":
        return source_result("ai_spend", label, read_at=started,
                             took_ms=int((time.time() - started) * 1000),
                             error=f"the record of AI calls could not be read: {got['error']}")
    usd = spend.day_usd(got["rows"], today, zone) if on else float(got["usd"] or 0.0)
    rows = limit_rows + ([] if why_no_day else _ai_day_cap_rows(usd, cap, today, zone))
    day_said =why_no_day or (f"today's spend {_money.usd(usd)} against the day cap {_money.usd(cap)}: "
                              f"{W.counted(len(rows), 'row')}")
    for f in (spend.feature_summaries(got["rows"], today, zone, now) if on else []):
        over = _ai_over_estimate_row(f)
        if over:
            rows.append(over)
        name, net = f["words"], f["network"]
        key = f"{net}:{f['feature']}"
        spent = {"day": f["spent"]["day_usd"], "month": f["spent"]["month_usd"]}
        period = {"day": "today", "month": "this month"}
        stopped = [w for w in ("month", "day") if f["stopped"][w]]
        if stopped:
            w = stopped[0]
            rows.append(row(
                source="ai_spend", kind="stopped", key=f"{key}:{w}", level="danger",
                since=_ts(f["stopped_at"][w]),
                clears_at=_ai_period_end(w, today, zone),
                what=f"{name} on {net} stopped: it reached its {w} cap",
                cause=(f"{name} spent {_money.usd(spent[w], exact=True)} on {net} {period[w]} against its {w} cap "
                       f"{_money.usd(f['caps'][w], exact=True)}, and the gateway refused its next call "
                       f"({f['stopped_at'][w]}); it makes no call until the {w} ends"),
                operands={"spent_usd": round(spent[w], 6), "cap_usd": f["caps"][w], "cap": w,
                          "network": net, "feature": f["feature"]},
                action={"label": (f"Leave {name} stopped until the {w} ends, raise its {w} "
                                  f"cap, or turn it off for {net} in Settings › AI"),
                        "open": "ai_spend_panel", "href": AI_SETTINGS_HREF}))
            continue
        if not f["warning"]:
            continue
        w = max(("day", "month"), key=lambda k: f["fractions"][k] or 0.0)
        pct = spend.whole_pct(f["fractions"][w])
        rows.append(row(
            source="ai_spend", kind="warning", key=f"{key}:{w}",
            level="danger" if f["warning"] == "80" else "warning",
            clears_at=_ai_period_end(w, today, zone),
            what=f"{name} on {net} has spent {pct}% of its {w} cap",
            cause=(f"{name} spent {_money.usd(spent[w], exact=True)} on {net} {period[w]}, {pct}% of its {w} cap "
                   f"{_money.usd(f['caps'][w], exact=True)} (warned at {f['warning']}%); at its cap it stops "
                   f"until the {w} ends"),
            operands={"spent_usd": round(spent[w], 6), "cap_usd": f["caps"][w], "cap": w,
                      "network": net, "feature": f["feature"]},
            action={"label": (f"Read {name}'s spend on {net}; leave it, turn it off, or "
                              f"change its {w} cap in Settings › AI"),
                    "open": "ai_spend_panel", "href": AI_SETTINGS_HREF}))
    # The feature rows by their own kinds (C2231: counted by exclusion, the unrecorded calls'
    # rows were counted as features near a cap).
    features = len([r for r in rows if r["kind"] in AI_FEATURE_ROW_KINDS])
    return source_result("ai_spend", label, read_at=started,
                         took_ms=int((time.time() - started) * 1000), rows=rows,
                         checked=(f"{W.counted(len(on), 'background feature switch', 'background feature switches')} on, against their "
                                  f"day and month caps and estimates: {features} near or at a "
                                  f"cap or over its estimate; {day_said}; {limit_said}"))


SOURCES = (job_health_source, drift_source, approvals_source, pending_onboarding_source,
           rollback_source, deploy_source, baseline_source, authorisation_source,
           grafana_source, integrations_source, ci_source, scheduled_jobs_source,
           ci_agreement_source,
           redaction_source, reachability_source, netbox_secrets_source, credential_health_source,
           remote_source, pushed_source, readiness_source,
           host_steps_source, adjacency_source, restart_source,
           interrupted_source, dashboard_roles_source, template_behind_source,
           records_source, scheduled_rotation_source, host_key_source,
           reload_unverified_source, host_key_window_source, netbox_inventory_source, adjacency_log_source,
           netbox_lag_source, console_ztp_source, intent_format_source, known_noise_rate_source,
           ai_spend_source, ai_withheld_source, sdn_loop_source, sdn_responses_source,
           sdn_mitigation_source, sdn_controllers_source, notify_source, heal_source,
           controller_python_source, controller_deploy_source, sdn_links_source,
           sdn_switches_source,
           intent_departs_source)


#: What can move each source's rows: the data keys (modules/invalidation.VOCABULARY) whose
#: announcement, or a response's invalidation, means it must be read again. The ONE list
#: the page, the sidebar's count and the client's relays are built from (the operator,
#: 2026-10-02: the count was a hand-kept list, short of keys the page heard); a test holds
#: it to SOURCES both ways and every key to a relay.
SOURCE_KEYS = {
    "job_health_source": ("job_health",),
    "drift_source": ("drift",),
    "approvals_source": ("approvals", "drift"),
    "pending_onboarding_source": ("pending", "inventory"),
    "rollback_source": ("rolled_back", "intent"),
    # device_state: a Persist (its route invalidates it) clears an unsaved row (C543); a
    # rotation's persistence clears one too, so its keys re-read it at once (C911).
    "deploy_source": ("deploy_job", "goldens", "device_state", "rotation", "credentials"),
    "baseline_source": ("baselines", "goldens"),
    "authorisation_source": ("deploy_job", "goldens"),
    "grafana_source": ("alerts", "inventory"),   # inventory: a device marked drained
    "integrations_source": ("integration_health",),
    # app_version: whether a newer release CI passed exists, its action's Update (C3425).
    "ci_source": ("ci_verdict", "app_version"),
    "scheduled_jobs_source": ("scheduled_jobs",),
    "ci_agreement_source": ("ci_agreement",),
    # Redaction changes only inside this process (a handler added unfiltered); it is measured
    # at each read of the page, and a settings change is the nearest a change announces.
    "redaction_source": ("settings",),
    "reachability_source": ("reachability",),
    "netbox_secrets_source": ("netbox",),
    # Its reader announces netbox (C1344); a NetBox write switch changed is a settings write.
    "netbox_lag_source": ("netbox", "settings"),
    "credential_health_source": ("credential_health",),
    "remote_source": ("remote", "goldens"),
    "pushed_source": ("app_version",),
    # C2514: a deploy is a restart, so this process starts with it (its first computation
    # reads the record); the warm-up's end changes the row too, and announces nothing, so the
    # background store's cadence (`attention_store.cadence`) bounds how long a cleared row is
    # still drawn.
    "readiness_source": ("app_version",),
    "host_steps_source": ("app_version",),
    "adjacency_source": ("adjacencies",),
    # The adjacency-log reader announces the same key (C589).
    "adjacency_log_source": ("adjacencies",),
    # Its reader announces its own key (C4570), and a classification recorded or withdrawn
    # wakes that reader (`reader_wakes`); the page hears an acknowledgement itself.
    "known_noise_rate_source": ("known_noise_rate",),
    "restart_source": ("restarts",),
    # A hold left by a process that ended is found at the next read; the page's catch-up on
    # reconnect (the process that ended was this app) is what re-reads it.
    "interrupted_source": ("deploy_job", "device_state"),
    # The reader's stored check, and a setting changed in Settings, which removes a row.
    "dashboard_roles_source": ("dashboards", "settings"),
    # A template brought in, or a profile committed (C566).
    "template_behind_source": ("templates", "intent"),
    # The intent-departs reader's new value, which it announces as intent (it is woken by a
    # golden, intent, template, drift or heal decision: modules/reader_wakes.py).
    "intent_departs_source": ("intent",),
    # The reader's stored check, and a move or move back (which changes the settings).
    "records_source": ("records", "settings"),
    # A list refreshed by hand (its route invalidates the inventory) or its source changed.
    "netbox_inventory_source": ("inventory", "settings"),
    # A scheduled run's end (or a device in it) announces both (C724).
    "scheduled_rotation_source": ("rotation", "credentials"),
    # A loop started or stopped (`sdn_v2.loop_set` invalidates sdn) moves its row (C2000).
    "sdn_loop_source": ("sdn",),
    # A response proposed (the loop announces sdn, C2003), confirmed or dismissed (routes).
    # A network's escalation threshold changed in Settings is a settings write (C1999).
    "sdn_responses_source": ("sdn", "settings"),
    # The SDN reader announces sdn at each read, and a re-apply's confirm invalidates it (C2018).
    "sdn_mitigation_source": ("sdn",),
    # C2935: a pass that opens, verifies or restores a link card announces sdn (loop.run_pass),
    # and Verify the reroute and Dismiss invalidate it (sdn_v2.link_verify, link_dismiss).
    "sdn_links_source": ("sdn",),
    # The SDN reader announces sdn at each read; a connection changed in Settings wakes it
    # (reader_wakes), so its read, then its announcement, moves the row (C1999, C1869's row).
    "sdn_controllers_source": ("sdn",),
    # The same reader's announcement; a committed export and a planned window change it too, and
    # the reader's next read, 30 s later, moves the row for those (C2766).
    "sdn_switches_source": ("sdn",),
    # P6: a controller app deploy's end announces controller_deploy (deploy_op.DONE_KEYS).
    "controller_deploy_source": ("controller_deploy",),
    # A key kept, refused or replaced by any session or a re-key announces it (C906).
    "host_key_source": ("host_keys",),
    # A reload's record (its run, or Verify again) ends a job that announces restarts (C2240;
    # reload_op.ANNOUNCE_KEYS).
    "reload_unverified_source": ("restarts",),
    # A window's summary written by its reader announces the same key (C906).
    "host_key_window_source": ("host_keys",),
    # A console survey's or kick-start's end announces these (console_ztp.ANNOUNCE_KEYS).
    "console_ztp_source": ("device_state", "pending", "console_ztp"),
    # C1693: the intent-format reader announces intent; an intent commit wakes it (reader_wakes).
    "intent_format_source": ("intent",),
    # Every AI call's route announces its record; a switch or a cap changed is a settings write.
    "ai_spend_source": ("ai_calls", "settings"),
    # Every AI call's route announces its record (C2272).
    "ai_withheld_source": ("ai_calls",),
    # Every delivery announces its record (modules/notify/delivery.py, board H's H7).
    "notify_source": ("notifications",),
    # Board H, H3: a decision recorded (`heal-decide`) re-reads the drift row it rides on.
    "heal_source": ("drift",),
    # A controller Python recorded or a re-check recorded announces sdn
    # (controller_runtime.ANNOUNCE_KEYS).
    "controller_python_source": ("sdn",),
}

#: Every key that can move a row, and a person's acknowledgement: what marks the background
#: store's sources (`attention_store.mark`, C3166), and what the client relays. A row that
#: clears by TIME is read again by the store at that moment (`clears_at`): nothing announces it.
ATTENTION_KEYS = tuple(sorted({k for ks in SOURCE_KEYS.values() for k in ks}
                              | {"acknowledgements"}))


def badge_of(rows: list, results: list, acknowledged: list = ()) -> dict:
    """The sidebar's count, from the SAME rows the page draws, after attaching, folding and
    acknowledgements (the operator, 2026-10-02: the count was computed apart and left out
    rows the page showed): how many, the worst level, when a row next clears by time, when an
    acknowledgement with a declared expiry ends and its row comes back (the operator,
    2026-11-11), and when the oldest source's value passes its promise. The page's own count
    is this one."""
    worst = min((LEVELS.index(r["level"]) for r in rows), default=None)
    due = [_ts(r[k]) for r in rows for k in ("clears_at", "changes_at") if r.get(k)]
    due += [t for t in (_ts(k.get("until")) for k in acknowledged or () if k.get("expires"))
            if t]
    stale = sorted((_ts(res["value_at"]) + res["stale_after_seconds"], res.get("label") or "")
                   for res in results
                   if res.get("value_at") and res.get("stale_after_seconds"))
    unreadable = [res["label"] for res in results if res.get("state") not in ("read", WAITING)]
    return {"n": len(rows), "level": LEVELS[worst] if worst is not None else "",
            "next_change_at": _iso(min(due)) if due else None,
            "stale_at": _iso(stale[0][0]) if stale else None,
            # C2329: the source whose promise passes first, named on the badge's hover when it
            # does ("May be out of date: <it> has not been read within its promise").
            "stale_source": stale[0][1] if stale else "",
            "unreadable": len(unreadable)}


#: The self-healing rows that carry a person's decision about a change Mercury holds, in the
#: order one is chosen when a device has two (C2806): a device's drift row folds into it.
HEAL_LEADS = ("proposal", "cant_fix", "held")


#: C2849: the rows that say something is wrong WITH a device now, from outside self-healing
#: (its symptom kinds' counterparts, `incidents.SYMPTOM_KINDS`: an alert, an adjacency down, a
#: logged flap or duplicate router-id; and the device not answering). A drift row whose change
#: self-healing never saw reads these to tell whether something broke with it.
DRIFT_SYMPTOMS = (("grafana", "incident"), ("grafana", "series"),
                  ("reachability", "not-answering"), ("adjacencies", "link"),
                  ("adjacency_log", "flap"), ("adjacency_log", "duplicate_router_id"))


def drift_symptoms(rows: list) -> dict:
    """``{device: [what, ...]}``: each device a row of `DRIFT_SYMPTOMS` names among *rows*
    (each row's own and its folded and attached rows), with each such row's title once. A row
    naming several devices (reachability's one row) counts for each."""
    out = {}
    for top in rows:
        for r in [top] + list(top.get("folded") or []) + list(top.get("attached") or []):
            if (str(r.get("source") or "").split("@", 1)[0], r.get("kind")) in DRIFT_SYMPTOMS:
                for d in r.get("devices") or []:
                    if r.get("what") not in out.setdefault(d, []):
                        out[d].append(r.get("what"))
    return out


def broke_unseen(host: str, whats: list) -> dict:
    """C2849's case for *host*'s drift that self-healing holds no incident for, while Needs
    attention says something is wrong with it (*whats*, `drift_symptoms`' titles): as C2824's
    ``broke``, no Capture."""
    return {"case": "broke_unseen", "capture": False,
            "words": (f"self-healing holds no incident for {host}'s change, but Needs attention "
                      f"says something is wrong with {host} now ({'; '.join(whats)}). Capturing "
                      f"it could record a fault as {host}'s approved state, so Save running "
                      "config is not offered: put it back to intent, or keep it by adding it to "
                      "intent")}


def _drift_broke_unseen(rows: list) -> list:
    """C2849: C2824's rule (the card never offers Capture when a change from outside Mercury
    broke something) saw a symptom only through self-healing's incidents, so on a network with
    self-healing off (no incidents) or with a change it never sighted, a drift whose change
    broke something was offered Capture. A drift row of the ``unknown`` case (`drift_case`)
    whose device another source names now in a row of `DRIFT_SYMPTOMS` takes C2824's two
    actions and no Capture, its words naming those rows (`broke_unseen`). Every row's
    ``_drift_case`` is read here and left off what is returned: each row is a COPY, so the
    held source results keep theirs for the next assembly."""
    def bare(r):
        out = {k: v for k, v in r.items() if k != "_drift_case"}
        for key in ("folded", "attached"):
            if r.get(key):
                out[key] = [bare(x) for x in r[key]]
        return out

    symptoms = drift_symptoms(rows)
    out = []
    for r in rows:
        case, r = r.get("_drift_case"), bare(r)
        out.append(r)
        if not case or case.get("case") != "unknown" or len(r["devices"]) != 1:
            continue
        host = r["devices"][0]
        if host not in symptoms:
            continue
        new = broke_unseen(host, symptoms[host])
        r["what"] = (f"{host} was changed from outside Mercury, and something is wrong with it "
                     "now")
        if r["cause"].startswith(case.get("words") or "\0"):
            r["cause"] = new["words"] + r["cause"][len(case["words"]):]
        r["action"] = {"known": True, **_drift_back_action(
            host, (r.get("operands") or {}).get("list") or "")}
    return out


def _fold_drift_into_heal(rows: list) -> list:
    """One change, one row (C2806; the operator, H11 W1: "link them as one event"): where
    self-healing holds a device's change as a proposal, a can't-fix or a hold, the item with
    the person's action on it, that device's drift row on the same network is the same change
    said again, so it attaches there (its words kept as "Also: …", its id kept for the
    record) and never replaces the heal row's action. Rows attached to the drift row (a
    queued drift item, a dry-run record's marks) follow it to the heal row, never giving it
    their action. A row naming several devices (a fleet hold) folds nothing: its device's own
    drift stays its own row. A dry-run record keeps attaching to the drift row (C2817), which
    stays the item to act on there."""
    leads = {}
    for r in rows:
        ops = r.get("operands") or {}
        if r["source"] != "heal" or r["kind"] not in HEAL_LEADS or len(r["devices"]) != 1 \
                or not ops.get("list"):
            continue
        key = (ops["list"], r["devices"][0])
        best = leads.get(key)
        if best is None or HEAL_LEADS.index(r["kind"]) < HEAL_LEADS.index(best["kind"]):
            leads[key] = r
    if not leads:
        return rows
    moved = {}
    for r in rows:
        ops = r.get("operands") or {}
        if (r["source"], r["kind"]) != ("drift", "drifted") or len(r["devices"]) != 1 \
                or r.get("attach_to"):
            continue
        lead = leads.get((ops.get("list"), r["devices"][0]))
        if lead is not None:
            r["attach_to"], r["attach_action"] = lead["id"], False
            moved[r["id"]] = lead["id"]
    for r in rows:
        if r.get("attach_to") in moved:
            r["attach_to"], r["attach_action"] = moved[r["attach_to"]], False
    return rows


def _attach(rows: list) -> list:
    """Fold each row that is ABOUT another row into it (NSOT_PLAN 8.6: two
    rows about one event is the three-reports problem). The target keeps its
    own cause and takes the attached row's action, since a queued item is the
    prepared path to the fix; an attached row whose target is absent stands
    alone."""
    by_id = {r["id"]: r for r in rows}
    kept = []
    for r in rows:
        target = by_id.get(r.get("attach_to") or "")
        if target is None or target is r:
            # Whether it gives its target its action is this fold's alone: a row standing
            # alone carries no such marker to its page.
            r.pop("attach_action", None)
            kept.append(r)
            continue
        # Its id and kind kept, so Needs attention's record (C1192) sees a folded row as
        # still present, never as cleared.
        # C3184: a heal row's incident page rides with it, drawn as a link on its line.
        target["attached"].append({"id": r["id"], "kind": r["kind"], "source": r["source"],
                                   "what": r["what"], "since": r["since"],
                                   "devices": r["devices"],
                                   "incident_page": r.get("incident_page")})
        # C2817 (rule 5): a dry-run record attached to its device's drift row brings its
        # Right / Wrong marks there, so the person marks it where they read it.
        if r.get("heal_mark"):
            target.setdefault("heal_marks", []).append(dict(r["heal_mark"], what=r["what"]))
        # C2824: a drift row offering its two actions because the change broke something keeps
        # them; the queued item's Capture would record the fault as the approved state.
        if r.get("attach_action", True) and \
                (target.get("action") or {}).get("open") not in _ACTIONS_KEPT:
            target["action"] = r["action"]
    return kept


def _fold_one_cause(rows: list) -> list:
    """Rows from two sources about ONE cause, folded by the attach rule (the operator,
    2026-10-02). The updater's installed copy of `nmas-deploy` differing produced two
    warnings, the host step's ("A host step for ... is still to do") and job health's
    ("updater differs from this release's copy"), cleared together by one re-install. While
    an owed host step is checked by the updater's own check, job health's `differs` row
    attaches to it, and the host step's row keeps its action: it is the one that says what
    to do. Any other updater state (writable, cannot run) is its own danger and stays.

    For EVERY root-installed helper, not the updater alone (C419, the operator, 2026-10-04:
    the Oxidized helper's drift was the host step's row and job health's): the registry
    (`host_helpers.folds`) names each helper's check, its job-health row and the states one
    install clears."""
    from modules import host_helpers

    owed = {}
    for r in rows:
        check = (r.get("operands") or {}).get("check") if r["source"] == "host_steps" else None
        if check and check not in owed:
            owed[check] = r
    if not owed:
        return rows
    for check, (unit_id, states) in host_helpers.folds().items():
        step = owed.get(check)
        if step is None:
            continue
        for r in rows:
            if r["id"] == unit_id and (r.get("operands") or {}).get("state") in states:
                r["attach_to"] = step["id"]
                r["attach_action"] = False
    return rows


def _fold_known_unmonitored(rows: list) -> list:
    """One cause, one row (C493, with C488's Needs attention half; the operator, 2026-10-05):
    a device whose committed configuration has no heartbeat is job health's ONE "not
    monitored" row, and Grafana's heartbeat floor naming the same device is the same cause
    said again (no heartbeat configured, so no rule was made). The floor row leaves that
    device out, saying so; a floor row left naming none attaches to the not-monitored row,
    which keeps its own action. Matched by the device's name and network where the floor
    row's network is known: the floor reads every network's inventory."""
    known = {}
    for r in rows:
        ops = r.get("operands") or {}
        if (r["source"], r["kind"]) == ("job_health", "job") and \
                ops.get("state") == "not_monitored" and "heartbeat" in (ops.get("missing") or ()):
            for d in r["devices"]:
                known.setdefault(d, r)
    if not known:
        return rows
    for r in rows:
        if (r["source"].split("@", 1)[0], r["kind"]) != ("grafana", "heartbeat-floor"):
            continue
        folded = [d for d in r["devices"] if d in known]
        if not folded:
            continue
        rest = [d for d in r["devices"] if d not in known]
        if not rest:
            r["attach_to"] = known[folded[0]]["id"]
            r["attach_action"] = False
            continue
        r["devices"] = rest
        r["what"] = f"{W.counted(len(rest), 'device')} {W.plural(len(rest), 'has', 'have')} no heartbeat rule Grafana shows"
        r["cause"] = ("no heartbeat rule the reader can see names " + ", ".join(rest)
                      + ": the rule is missing, or the reader's account cannot see it. Not "
                      "counted here: " + ", ".join(folded) + ", whose committed configuration "
                      "has no heartbeat, each said on its own not-monitored row")
    return rows


def _device_networks():
    """``{hostname: [network, ...]}`` over EVERY network's inventory, or None when one cannot
    be read (C493). A row naming a device and no network of its own is placed by this: two
    networks may each hold a device of one name, and then both are named."""
    import os

    from modules.config import list_data_path
    from modules.device import get_device_lists, load_saved_devices

    out = {}
    try:
        for entry in get_device_lists():
            path = os.path.join(list_data_path(entry.get("name") or ""), "devices.csv")
            for d in load_saved_devices(path):
                if d.get("hostname"):
                    out.setdefault(d["hostname"], set()).add(entry["name"])
    except Exception as exc:                       # noqa: BLE001
        log.warning("attention: the networks' inventories could not be read: %s", exc)
        return None
    return {h: sorted(n) for h, n in out.items()}


def _stated_network(r: dict, names: set) -> str:
    """The network a row's source says it is about (its operands' or its action's ``list``),
    when that is a network the installation holds."""
    for got in ((r.get("operands") or {}).get("list"), (r.get("action") or {}).get("list")):
        if isinstance(got, str) and got in names:
            return got
    return ""


def _concerns(r: dict, names: set) -> str:
    """The one network a row with no device is about, when it says one (`_stated_network`, the
    ``network`` its operands name, or its action's address), else "" (the installation's)."""
    from urllib.parse import parse_qs, urlsplit

    stated = _stated_network(r, names)
    if stated:
        return stated
    href = str((r.get("action") or {}).get("href") or "")
    asked = (parse_qs(urlsplit(href).query).get("list") or [""])[0] if "list=" in href else ""
    for got in ((r.get("operands") or {}).get("network"), asked):
        if isinstance(got, str) and got in names:
            return got
    return ""


def for_network(page: dict, network: str) -> dict:
    """*page* as *network*'s own list (C2335, the operator, 2026-11-03): its ``rows`` are those
    about *network*, those about no one network, and those whose network nothing says (a row is
    never left out for being unplaced); every other row is counted in ``elsewhere``, one line
    per other network: ``{"network", "n", "critical", "level"}``, the worst first. A row that
    concerns two networks is each one's. ``badge.n`` is this list's own count; the sidebar's
    count, read on its own, stays every network's. ``network`` names it. *page* is changed in place and returned."""
    here, away = [], {}
    for top in page.get("rows") or []:
        nets = set()
        for r in [top] + list(top.get("folded") or []) + list(top.get("attached") or []):
            placed = r.get("networks") or {}
            nets |= {n for ns in placed.values() for n in ns}
            if r.get("network"):
                nets.add(r["network"])
        if not nets or network in nets:
            here.append(top)
            continue
        for n in nets:
            away.setdefault(n, []).append(top["level"])
    page["rows"] = here
    page["network"] = network
    page["badge"] = dict(page.get("badge") or {}, n=len(here))
    page["elsewhere"] = sorted(
        ({"network": n, "n": len(levels), "critical": levels.count("danger"),
          "level": min(levels, key=LEVELS.index)} for n, levels in away.items()),
        key=lambda e: (LEVELS.index(e["level"]), e["network"]))
    return page


def _with_networks(rows: list) -> list:
    """Every row naming a device names each device's network (C493, the operator, 2026-10-05:
    a throwaway ZTP device's rows read as Default's): ``networks`` maps each device to its network, from the
    row's own source where it says, else from every network's inventory (a name two networks
    hold maps to both; a name none holds to none, drawn as such). A row about ONE network keeps
    it in its action's address, so following it lands in that network, never the active one. A row
    naming no device keeps the one network it is about in ``network`` (`_concerns`, C2335)."""
    from urllib.parse import quote

    from modules.nsot import listref

    if not rows:
        return rows
    try:
        names = set(listref._registry())
    except Exception:                              # noqa: BLE001
        names = set()
    where = None
    for r in rows:
        r["network"] = "" if r["devices"] else _concerns(r, names)
        stated = _stated_network(r, names)
        if stated or not r["devices"]:
            r["networks"] = {d: [stated] for d in r["devices"]}
        else:
            if where is None:
                where = _device_networks() or {}
            r["networks"] = {d: list(where.get(d) or []) for d in r["devices"]}
        one = {n for ns in r["networks"].values() for n in ns}
        if len(one) != 1 or not all(len(ns) == 1 for ns in r["networks"].values()):
            continue
        (net,) = one
        href = (r.get("action") or {}).get("href") or ""
        if href.startswith("/v2/") and not re.search(r"[?&]list=", href):
            r["action"] = dict(r["action"],
                               href=href + ("&" if "?" in href else "?") + "list=" + quote(net))
    return rows


def _standing_acknowledgements(hiding: list, held: tuple = None) -> list:
    """The band acknowledgements IN FORCE that hide nothing now (C433, the operator,
    2026-10-05: a switch's discards were acknowledged, the alert stopped, and the acknowledgement
    showed nowhere). Each holds while its series stays at or under its band, firing or not,
    so a person can find and review it. One already listed as hiding a row is not repeated.
    An unreadable record lists nothing here: the row that says so is `_without_acknowledged`'s.
    *held*: `_acknowledgements_now`'s, read here when not given."""
    from modules import acknowledgements as ACK

    got, current = _acknowledgements_now() if held is None else held
    if got["state"] == "unreadable":
        return []
    shown = {k.get("id") for k in hiding}
    out = []
    # One made for an earlier device of the name is in force for nothing (C1476).
    for a in ACK.standing_bands(current):
        if a.get("row") in shown:
            continue
        value = a.get("value")
        out.append({"id": a.get("row"), "what": a.get("what") or a.get("kind") or "an alert",
                    "by": a.get("by"), "why": a.get("why"), "at": a.get("at"),
                    "band": (f"holds while its value stays at or under {float(a['band']):.3g}"
                             + (f"; {float(value):.3g} when acknowledged" if value is not None
                                else ""))})
    return out


def band_words(ack: dict, judged: dict) -> str:
    """Both numbers, and which governs (C533, the operator, 2026-10-06: the row showed two band
    values and said neither which applied): the band recorded with the acknowledgement, when,
    and the value it is judged against, when and by whom it was read."""
    from modules.alert_bands import words

    # The instants as recorded, ISO UTC (C3416, C3290's rule: Python writes the instant into its
    # words and the screen draws it in the viewer's zone): the row through the `times` filter,
    # the acknowledgement's answer through `routes.v2.times_text` before its script draws it.
    at = ack.get("at") or ""
    band = (f"Acknowledged by {ack.get('by')}{' at ' + at if at else ''} within a "
            f"band of {words(judged['band'])}, the band that governs")
    if judged["value"] is None:
        return f"{band}; its value now could not be read ({judged.get('why')})"
    when = judged.get("value_at") or ""
    side = "at or under it" if judged["in_band"] else "above it"
    return (f"{band}; its value is {judged['value']:.3g}"
            + (f" (read by {judged['value_from']} at {when})" if when else "")
            + f", {side}")


def coverage_words(ack: dict, cover: dict) -> str:
    """Why an acknowledgement does not hold (C2316): an event came after what it covers. Who
    acknowledged and when, its expiry if it named one, and the event's time."""
    at = ack.get("at") or ""
    if not at:
        return (f"Acknowledged by {ack.get('by')} at an unrecorded time, so what it covers "
                "cannot be told and the row is shown")
    # Each time as its instant, which the screen draws in its viewer's zone (C3290).
    who = f"Acknowledged by {ack.get('by')} at {at}"
    if ack.get("until"):
        who += f" for a quiet period until {ack['until']}"
    when = _iso(float(cover["after"]))
    return (f"{who}; it covers what came before it"
            + ("" if ack.get("until") else " and the cycle then under way until it settled")
            + f", and this came after, at {when}, so it is shown")


def _acknowledgements_now() -> tuple:
    """``(the record as read, the acknowledgements current for it)``: `acknowledgements.read`
    and `acknowledgements.current` once, for one assembly's two uses of them (C3230: `current`
    reads every network's name cuts, two `git log` each, and an assembly read them twice).
    The current list is empty when the record cannot be read."""
    from modules import acknowledgements as ACK

    got = ACK.read()
    return got, ([] if got["state"] == "unreadable" else ACK.current(got["rows"]))


def _without_acknowledged(rows: list, held: tuple = None):
    """``(rows, acknowledged, problem)``: the rows a person has not acknowledged, the ones
    they have (each with who, why and when, for the page's evidence), and a source result
    naming the record when it cannot be read. Unreadable hides NOTHING: every row stays,
    and the page says the record could not be read. *held*: `_acknowledgements_now`'s, read
    here when not given."""
    from modules import acknowledgements as ACK

    if not any(r.get("acknowledge") for r in rows):
        return rows, [], None
    started = time.time()
    got, acks = _acknowledgements_now() if held is None else held
    if got["state"] == "unreadable":
        return rows, [], source_result(
            "acknowledgements", "Acknowledgements", read_at=started,
            took_ms=int((time.time() - started) * 1000),
            error=(f"the acknowledgement record could not be read ({got.get('error')}): every "
                   "row is shown, acknowledged or not"))
    kept, gone = [], []
    # An acknowledgement made for an earlier device of a name hides none of the new one's rows
    # (C1476, `acknowledgements.current`, in *acks*): it can only hide less.
    for r in rows:
        a = ACK.covering(r["id"], r.get("event"), acks) if r.get("acknowledge") else None
        events = (r.get("operands") or {}).get("events")
        cover = ACK.covers(a, events) if a and events is not None else None
        if cover is not None and not cover["covered"]:
            # UP TO ITS OWN TIME (C2316, the operator's rule): the events to the
            # acknowledgement, the cycle under way then until it settles, or a quiet period
            # to its expiry; an event after that raises the row, naming the acknowledgement.
            r = dict(r)
            r["cause"] = f"{r['cause']}. {coverage_words(a, cover)}"
            kept.append(r)
            continue
        if cover is not None and a.get("until") and not cover["expired"]:
            # A planned quiet period holds every event to its expiry, inside the band or not.
            gone.append({"id": r["id"], "what": r["what"], "by": a.get("by"),
                         "why": a.get("why"), "at": a.get("at"), "until": a["until"]})
            continue
        expiry = ACK.EXPIRES.get((str(r.get("source") or "").split("@", 1)[0], r.get("kind")))
        if a and expiry:
            # A DECLARED EXPIRY (the operator, 2026-11-11): a scheduled job's failed run is
            # acknowledged until the workflow's next scheduled run; past it, or with no expiry
            # recorded, the row is shown again, saying whose acknowledgement ended.
            if a.get("expires") == expiry and not ACK.expired(a):
                gone.append({"id": r["id"], "what": r["what"], "by": a.get("by"),
                             "why": a.get("why"), "at": a.get("at"), "until": a.get("until"),
                             "expires": expiry, "said": ACK.in_force_words(a)})
                continue
            r = dict(r)
            r["cause"] = f"{r['cause']}. {ACK.expired_words(a)}"
            kept.append(r)
            continue
        if a and a.get("band") is not None:
            # WITHIN ITS BAND ONLY (C433): hidden while the reader's reading is inside the
            # band recorded with the acknowledgement; outside it, or unread, the row stays and
            # says why, naming the band and the value.
            # The acknowledgement's own band GOVERNS, against the newest value (C533,
            # `acknowledgements.within_band`): the reader's stored reading can carry an older
            # acknowledgement's band until it runs again.
            judged = ACK.within_band(a, (r.get("operands") or {}).get("band_reading"))
            if judged["in_band"]:
                gone.append({"id": r["id"], "what": r["what"], "by": a.get("by"),
                             "why": a.get("why"), "at": a.get("at"),
                             "band": f"within its band: {judged['value']:.3g} at or under "
                                     f"{judged['band']:.3g}"})
                continue
            r = dict(r)
            r["cause"] = f"{r['cause']}. {band_words(a, judged)}, so it is shown"
            kept.append(r)
        elif a:
            gone.append({"id": r["id"], "what": r["what"], "by": a.get("by"),
                         "why": a.get("why"), "at": a.get("at")})
        else:
            kept.append(r)
    return kept, gone, None


#: The source each acknowledgeable row comes from, so an acknowledgement checks the row
#: exists NOW (computed again, never taken from the browser).
_ACK_SOURCES = {"restarts": "restart_source", "authorisations": "authorisation_source",
                "operations": "interrupted_source", "grafana": "grafana_source",
                "host_key_windows": "host_key_window_source",
                "adjacency_log": "adjacency_log_source", "deploys": "deploy_source",
                # A classified message's day well above its median (C4570).
                "known_noise_rate": "known_noise_rate_source",
                "console_ztp": "console_ztp_source",
                # Lines withheld as instructions (C2272): its row drew Acknowledge… from the
                # start, and this map lacked it, so every acknowledgement was refused (C2295).
                "ai_withheld": "ai_withheld_source",
                # A destination's last failed delivery (board H, H7).
                "notify": "notify_source",
                # An interrupted heal (board H, H6).
                "heal": "heal_source",
                # A change of a network's controller Python (the operator, 2026-11-07).
                "controller_python": "controller_python_source",
                # A scheduled quality job's failed run, until its next scheduled run
                # (the operator, 2026-11-11).
                "scheduled_jobs": "scheduled_jobs_source",
                # A span self-healing's detection skipped (C4309).
                "job_health": "job_health_source"}

#: The kinds whose acknowledgement records what the person found (C2295): lines withheld as
#: instructions are a true positive (someone aimed them at the model: investigate), benign or
#: a test (an evaluation's planted line, a person's own text), or a false positive (the
#: flagger's tuning evidence).
DISPOSITIONS = {("ai_withheld", "withheld"): (
    ("true_positive", "A true positive: investigate who wrote it"),
    ("benign_test", "Benign, or a test"),
    ("false_positive", "A false positive: not instructions"))}


#: The kinds acknowledged with an OPTIONAL note (the operator, 2026-11-16: recurrence and fight
#: findings get "Acknowledge... (optional note, recorded who/when)"): who and when are recorded
#: as for every acknowledgement, and the note when one is given.
NOTE_OPTIONAL = frozenset({("heal", "recurrence"), ("heal", "fight")})


def acknowledge(row_id: str, event: str, why: str, *, by: str, verified: str,
                disposition: str = "", hours: str = "") -> dict:
    """A person acknowledges ONE event row. Refused unless the row is on the page now, of a
    kind acknowledged here, about this same event, and the reason has the shape of one; a kind
    in DISPOSITIONS also needs one of its dispositions, recorded with it."""
    from modules import acknowledgements as ACK
    from modules.nsot.authorisation import reason_problem

    source = (row_id or "").split(":", 1)[0]
    fn = _ACK_SOURCES.get(source.split("@", 1)[0])
    if not fn:
        return {"ok": False, "error": f"{row_id!r} is not a row a person acknowledges: it "
                                      "clears when its condition resolves (its row says how)"}
    if "@" in source:
        # Another network's own configuration (P.8 step 5): its source as the page draws it.
        mine = [s for s in _with_every_configuration([globals()[fn]])
                if getattr(s, "__name__", "") == f"{fn}@{source.split('@', 1)[1]}"]
        rows = mine[0]()["rows"] if mine else []
    else:
        rows = globals()[fn]()["rows"]
    found = next((r for r in rows if r["id"] == row_id), None)
    if found is None:
        return {"ok": False, "error": f"{row_id!r} is not on Needs attention now: nothing to "
                                      "acknowledge"}
    if not found.get("acknowledge"):
        return {"ok": False, "error": f"{row_id!r} clears when its condition resolves (its row "
                                      "says how), not by a person's acknowledgement"}
    if str(found.get("event")) != str(event or ""):
        return {"ok": False, "error": (f"the row is now about {found.get('event')!r}, not "
                                       f"{event!r}: a later event is acknowledged on its own")}
    # The authorisation rule's shape check (not empty, three words, eight characters),
    # with no line to compare against: its messages then begin with the empty line's repr.
    # A kind whose note is optional (`NOTE_OPTIONAL`) takes any note, or none.
    optional = (found["source"].split("@", 1)[0], found["kind"]) in NOTE_OPTIONAL
    if not optional and reason_problem({"line": "", "reason": (why or "").strip()}):
        from modules.nsot.authorisation import MIN_CHARS, MIN_WORDS
        return {"ok": False, "error": (
            f"an acknowledgement needs a reason: at least {MIN_WORDS} words and {MIN_CHARS} "
            "characters saying why this needs nothing more (what you found, or why it was "
            "expected); its quality is never judged")}
    if not by:
        return {"ok": False, "error": "an acknowledgement names the person who made it"}
    got = ACK.read()
    if got["state"] == "unreadable":
        return {"ok": False, "error": "the acknowledgement record could not be read, so "
                                      f"nothing was added to it ({got.get('error')})"}
    extra = {}
    if (found["source"], found["kind"]) == ("grafana", "series"):
        # WITHIN A BAND (C433): the series' 7-day p95, measured now, and its value now; the
        # acknowledgement holds only while the value stays at or under the band.
        from modules.alert_bands import band, current

        ops = found.get("operands") or {}
        b, why_not = band(ops.get("value_expr", ""), ops.get("labels") or {})
        if b is None:
            return {"ok": False, "error": f"Not acknowledged: its band could not be measured "
                                          f"({why_not}), and an acknowledgement here holds only "
                                          "within one"}
        now, _why = current(ops.get("value_expr", ""), ops.get("labels") or {})
        extra = {"band": b, "value": now}
    elif (found["source"], found["kind"]) == ("adjacency_log", "flap"):
        # WITHIN A BAND (C589, C433's shape): the adjacency's highest daily count of drops in the
        # reader's week, and its count in the last day; it holds while that stays at or under.
        ops = found.get("operands") or {}
        if ops.get("band") is None:
            return {"ok": False, "error": "Not acknowledged: its band (the highest daily count "
                                          "of the last week) was not read, and an "
                                          "acknowledgement here holds only within one"}
        extra = {"band": ops["band"], "value": (ops.get("band_reading") or {}).get("value")}
    if str(hours or "").strip():
        # A planned quiet period (C2316): only on a band row, whose events it covers to its
        # expiry; a whole number of hours, at most a day.
        if "events" not in (found.get("operands") or {}):
            return {"ok": False, "error": "Not acknowledged: a quiet period is given only on a "
                                          "row a person acknowledges within a band"}
        try:
            n = int(str(hours).strip())
        except ValueError:
            n = 0
        if not 1 <= n <= ACK.MAX_HOURS:
            return {"ok": False, "error": (f"Not acknowledged: a quiet period is 1 to "
                                           f"{ACK.MAX_HOURS} whole hours, not {hours!r}")}
        extra["hours"] = n
    asked = DISPOSITIONS.get((found["source"].split("@", 1)[0], found["kind"]))
    if asked:
        if disposition not in {v for v, _w in asked}:
            return {"ok": False, "error": (
                "Not acknowledged: say what it was, one of "
                + ", ".join(f"{w.split(':')[0].lower()} ({v})" for v, w in asked)
                + f", not {disposition or 'none given'}")}
        extra = {"disposition": disposition}
    expiry = ACK.EXPIRES.get((found["source"].split("@", 1)[0], found["kind"]))
    if expiry:
        # A DECLARED EXPIRY (the operator, 2026-11-11): its moment, read now from the row's own
        # source (a workflow's cron), is kept with the acknowledgement; none read, none made.
        until, why_not = ACK.expiry_at(expiry, found)
        if until is None:
            return {"ok": False, "error": (f"Not acknowledged: it holds only until "
                                           f"{ACK.EXPIRIES[expiry]}, and that could not be "
                                           f"read ({why_not})")}
        extra.update(expires=expiry, until_at=until)
    try:
        entry = ACK.record(row_id, found["event"], why=why, by=by, verified=verified,
                           kind=f"{found['source']}/{found['kind']}", what=found["what"],
                           devices=found.get("devices") or [], **extra)
    except Exception as exc:                          # noqa: BLE001 (refused, with its why)
        first = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
        log.error("acknowledge %s: the record could not be written: %s", row_id, first)
        return {"ok": False, "error": f"Not acknowledged: the acknowledgement could not be "
                                      f"recorded ({type(exc).__name__}: {first}); the row "
                                      "stays"}
    out = {"ok": True, "acknowledged": entry, "hides_now": True, "words": ""}
    if entry.get("expires"):
        out["words"] = (f"Recorded: {ACK.in_force_words(entry)}. "
                        f"{ACK.COMES_BACK[entry['expires']]}")
    elif entry.get("until"):
        # A quiet period hides the row whatever its band, and says when it ends (C2316).
        out["words"] = (f"Recorded: a quiet period until {entry['until']}; anything after it "
                        "raises the row again.")
    elif "band" in extra:
        # An acknowledgement within a band that cannot hide its row NOW says so (C533, the
        # operator, 2026-10-06: three acknowledgements recorded, each above its band, and the
        # button stayed "Acknowledging…" saying nothing).
        judged = ACK.within_band(entry)
        if not judged["in_band"]:
            out["hides_now"] = False
            out["words"] = (f"Recorded. {band_words(entry, judged)}, so the row stays until "
                            "its value falls within the band; acknowledging again measures "
                            "the same 7-day band.")
    return out


def _with_every_configuration(sources) -> list:
    """*sources*, with the Grafana alerts source once more for each OTHER network's own
    Grafana (P.8 step 5): the reader stores each configuration apart, and a page that read
    only Default's would drop another network's alerts while every check passed. Listing the
    configurations failing keeps Default's and adds a source saying so."""
    import functools

    from modules import reader_job

    out = list(sources)
    if grafana_source not in out:
        return out
    try:
        others = [v for v in reader_job.configuration_readers(_alerts_reader())
                  if v.name != GRAFANA_READER]
    except Exception as exc:                        # noqa: BLE001
        def unread(why=f"{type(exc).__name__}: {exc}"):
            return source_result("grafana@networks", "Grafana alerts (other networks)",
                                 read_at=time.time(), took_ms=0,
                                 error=f"the networks' Grafana configurations could not be "
                                       f"listed ({why}), so only Default's alerts are shown")
        return out + [unread]
    from modules import integration_groups as IG

    by_store = {IG.store_name(GRAFANA_READER, g["id"]): g
                for g in IG.groups(tuple(_alerts_reader().per_group))}
    for v in others:
        g = by_store.get(v.name) or {"id": v.name.split("@", 1)[-1], "lists": []}
        fn = functools.partial(grafana_source, reader_job.read_cached(v.name),
                               configuration={"id": g["id"], "lists": g["lists"]})
        fn.__name__ = f"grafana_source@{g['id']}"
        out.append(fn)
    return out


def _alerts_reader():
    from modules.readers import grafana_alerts

    return grafana_alerts.READER


def _span_words(seconds: float) -> str:
    seconds = max(int(seconds), 0)
    if seconds < 120:
        return f"{seconds} s"
    if seconds < 7200:
        return f"{seconds // 60} min"
    if seconds < 172800:
        return f"{seconds // 3600} h"
    return f"{seconds // 86400} d"


def _past_promise_rows(results: list, now: float) -> list:
    """C1271: each source whose value is older than its own promise (`stale_after_seconds`)
    is a row of its own, so a page whose readers stopped never reads as nothing needing
    attention (CLAUDE.md: a stale or unreadable source is itself a row)."""
    out = []
    # A source that judges its own staleness, with a row kind of its own (drift's "the last
    # drift check is old", on its own clock), is never judged twice.
    own = {s for (s, k) in ROW_KINDS if k == "stale" and s != "freshness"}
    for res in results:
        if res.get("source") in own:
            continue
        value_at, promise = _ts(res.get("value_at")), res.get("stale_after_seconds")
        if res.get("state") != "read" or not value_at or not promise:
            continue
        # How old the value was when this read took it (the source's own read time; a live
        # read's is now), never another clock's.
        age = (_ts(res.get("read_at")) or now) - value_at
        if age <= promise:
            continue
        out.append(row(
            source="freshness", kind="stale", key=res["source"], level="warning",
            what=f"{res['label']} has not been read within its promise",
            cause=(f"its value is {_span_words(age)} old and is promised every "
                   f"{_span_words(promise)}, so what it shows may no longer be true"
                   + (f" ({res['reader']} reader)" if res.get("reader") else "")),
            read_at=value_at,
            action={"label": "Open Job health on Settings › Installation and read why its "
                             "reader has not run"}))
    return out


def _expected_on_cards(results: list) -> list:
    """Board NA-R's decision 4: the signals the sources held for planned windows (`_held`), one
    entry per window, ``{"n", "device", "words"}``, the summary's quiet link to the
    operation's card (its device's page reopens it); *device* is "" for a window over several
    devices or a network. Never rows. An unreadable window record names no device."""
    from modules import restarts as R

    counts = {}
    for res in results:
        for h in res.get("held") or []:
            counts[h["window"]] = counts.get(h["window"], 0) + 1
    if not counts:
        return []
    try:
        windows = {R.window_id(p): p for p in R.planned_rows()}
    except RuntimeError:
        windows = {}
    out = []
    for wid, n in sorted(counts.items()):
        p = windows.get(wid) or {}
        named = [d for d in p.get("devices") or [] if d != "*"]
        one = named[0] if len(named) == 1 and "*" not in (p.get("devices") or []) else ""
        effects = f"{n} expected effect{'' if n == 1 else 's'}"
        if one and p.get("via") == "reload":
            # A Reload has a card: its device's page reopens it.
            out.append({"n": n, "device": one,
                        "words": f"{effects} of {one}'s Reload {'are' if n != 1 else 'is'} on "
                                 "its card"})
        else:
            out.append({"n": n, "device": "",
                        "words": f"{effects} of "
                                 + (f"{one}'s planned restart" if one else "a planned restart")
                                 + f" {'are' if n != 1 else 'is'} held, said under What was "
                                   "checked"})
    return out


def every_source() -> list:
    """The sources a computation asks, for the network it is for: `SOURCES`, and the Grafana
    alerts source once more for each other network's own Grafana."""
    return _with_every_configuration(SOURCES)


def run_source(src) -> tuple:
    """One source asked: ``(its result, "")``, or, when its ADAPTER raised, ``(a result saying
    it could not be read, the error)``: still a row, never an absence. The background store
    (`modules.attention_store`) keeps the last good value instead, and says the refresh
    failed."""
    try:
        return src(), ""
    except Exception as exc:                       # noqa: BLE001
        name = getattr(src, "__name__", "source")
        log.error("attention: source %s raised: %s", name, exc)
        why = f"its adapter raised {type(exc).__name__}: {exc}"
        return source_result(name, name, read_at=time.time(), took_ms=0, error=why), why


def needs_attention(sources=None) -> dict:
    """The page, computed now: every row from every source, worst first, and every source
    with its read time, so an empty page says what it looked at. A LIVE computation, for the
    callers that must read live (a test); a page draws the value the background holds
    (`modules.attention_store.read`, C3166), and the record of sightings takes the store's
    own assemblies (C3182)."""
    return assemble([run_source(src)[0]
                     for src in (every_source() if sources is None else sources)])


#: The sources whose rows are about Mercury itself, not the network: drawn apart, collapsed.
SELF_SOURCES = ("ci", "ci_agreement", "scheduled_jobs")
#: The row kinds about Mercury itself whose source also draws rows about the operator's
#: installation (the operator, 2026-11-16: "CI failed on the newest commit" stood in the
#: operator's warnings; it is the running-commit source's, whose behind-or-failed-update rows
#: stay the operator's): a CI verdict on a commit is Mercury's own (`about_mercury`).
SELF_KINDS = (("pushed", "ci_failed"),)
#: The fork's step 5 (C4452, docs/UX_FORK.md; the operator's approval of the proposal,
#: 2026-12-03: "Mercury's own health (readers, updater, jobs) moves to Settings › System
#: health"): the declared row kinds (`ROW_KINDS` keys) about Mercury's own plumbing, its
#: sources, stores, CI, integrations and notifications, not the network. Home counts them in
#: one line; Settings › System health draws them. A kind about a device, the network, a
#: person's decision, AI spend (CLAUDE.md: its cap raises a Needs attention row) or an alert
#: stays on Home. So do a release behind its newest one or a failed update
#: (``("pushed", "release")``) and a host step owed: the operator acts on them on the Update
#: page, as `SELF_KINDS` says. So does a source not read or past its promise (``*``
#: unreadable, freshness): CLAUDE.md, "a stale or unreadable source is itself a row", since it
#: says the page cannot answer whether the network is all right.
MERCURY_KINDS = frozenset({
    ("ci", "verdict"), ("ci_agreement", "red-after-deploy"), ("ci_agreement", "disagree"),
    ("ci_agreement", "unread"), ("scheduled_jobs", "failed"), ("scheduled_jobs", "overdue"),
    ("scheduled_jobs", "unread"), ("pushed", "ci_failed"),
    ("readiness", "not_ready"), ("records", "mismatch"),
    ("records", "unreachable"), ("redaction", "unhealthy"), ("remote", "publication"),
    ("integrations", "down"), ("integrations", "refused"), ("dashboards", "missing"),
    ("dashboards", "unconfirmed"), ("notify", "failed"), ("netbox_inventory", "no_login"),
})
#: A job health row (`job_health`, kind `job`, its id `job_health:<unit>`) is Mercury's own
#: when its unit is one of Mercury's processes or checks: a reader, the self-healing process,
#: an `nmas-*` systemd unit, the running version, the updater, Mercury's SSH sessions, its
#: Prometheus targets file, its startup check. A unit about a device or a network (startup:,
#: rotation:, breakglass:, serial:, onboarding-staged:, ztp-*, monitoring:) stays on Home.
MERCURY_UNITS = ("reader:", "self-healing:", "nmas-", "ssh:", "ssh-leak:", "startup-check")
MERCURY_UNIT_NAMES = frozenset({"running-version", "updater", "ssh-sessions",
                                "prometheus-targets"})


def about_mercury(r: dict) -> bool:
    """Whether row *r* is about Mercury itself, not the network: by its source
    (`SELF_SOURCES`), its source and kind (`SELF_KINDS`, `MERCURY_KINDS`, a kind any source
    emits under ``*``), or, for a job health row, its unit (`MERCURY_UNITS`,
    `MERCURY_UNIT_NAMES`)."""
    base = str(r.get("source") or "").split("@", 1)[0]
    kind = r.get("kind")
    if base in SELF_SOURCES or (base, kind) in SELF_KINDS:
        return True
    if (base, kind) in MERCURY_KINDS or ("*", kind) in MERCURY_KINDS:
        return True
    if base == "job_health" and kind in ("job", "finding"):
        unit = str(r.get("id") or "").split(":", 1)[1] if ":" in str(r.get("id") or "") else ""
        return unit in MERCURY_UNIT_NAMES or unit.startswith(MERCURY_UNITS)
    return False


#: C2028: the row kinds whose ``since`` is their source's latest read or attempt, not when the
#: condition began: a fleet snapshot judged unusable at each read of its reader, a network's
#: NetBox refresh failing at each try, a drift run failing at each run. Each takes its life's
#: first sighting in Needs attention's record when that is earlier (`keep_first_since`), so a
#: standing condition keeps its age across reads. (The records database's unreachable row
#: takes its reader's own `failing_since`, `records_source`.)
SINCE_IS_A_READ = frozenset({("baseline", "unusable"), ("netbox_inventory", "unreadable"),
                             ("drift", "failed")})


def keep_first_since(page: dict, first_seen: dict) -> int:
    """*page*'s rows of a `SINCE_IS_A_READ` kind, each attached row among them, given the first
    sighting of their open life (*first_seen*: ``{row id: ISO time}``, `attention_record`'s
    open lives) as their ``since`` where that is earlier; in place. Returns how many moved.
    A row with no open life keeps its own: the record is the installation's network's alone,
    and as fine as the store's passes."""
    moved = 0
    for r in (page.get("rows") or []) + (page.get("mercury") or []):
        for x in [r] + list(r.get("attached") or []):
            base = str(x.get("source") or "").split("@", 1)[0]
            if (base, x.get("kind")) not in SINCE_IS_A_READ:
                continue
            first = first_seen.get(x.get("id")) or ""
            if first and (not x.get("since") or first < x["since"]):
                x["since"] = first
                moved += 1
    return moved


#: A job-health row about a reader's own liveness: its id is this and the reader's name
#: (`reader_job.health_rows`' unit ``reader:<name>``), and its Run the check again runs
#: that reader (C3241).
LIVENESS_PREFIX = "job_health:reader:"


def assemble(results: list) -> dict:
    """The page from each source's result (`run_source`), in order: attached, folded, the
    acknowledged taken out, worst first, with the badge and What was checked. *results* is
    changed in place (each row's reading age); a caller that keeps them passes copies."""
    results = list(results)
    # C539 (3): every row shows the age of its reading. A row that names none is as old as
    # the value its source shows (a stored reader's value, or this request's live read).
    for res in results:
        # A row folded under another (C2970's collector row) is read as its parent was.
        for r in [x for top in res["rows"] for x in [top] + (top.get("folded") or [])]:
            if not r.get("read_at"):
                r["read_at"] = res.get("value_at") or res.get("read_at")
            # The overnight item 9 (2026-11-12): the reader whose reading the row stands on,
            # for its Run the check again (modules/recheck.py). A job-health row about a
            # reader's own liveness stands on job health's judgement of that reader, so its
            # run is the failing reader's own, and that run's end tells job health to judge
            # it again (`recheck.ANNOUNCE_KEYS`, C3241). No row whose condition never
            # resolves by a reading names one (C4309: it clears by time or by a person's
            # word, so reading its source again does nothing to it).
            resolves = "resolves" in (r.get("clears") or {}).get("ways", ("resolves",))
            if not r.get("reader") and resolves:
                if r["id"].startswith(LIVENESS_PREFIX):
                    r["reader"] = r["id"][len(LIVENESS_PREFIX):]
                elif res.get("reader"):
                    r["reader"] = res["reader"]
    rows = _with_networks(_attach(_fold_drift_into_heal(_drift_broke_unseen(
        _fold_known_unmonitored(_fold_one_cause(
            [r for res in results for r in res["rows"]]
            + _past_promise_rows(results, time.time())))))))
    for r in rows:
        if r.get("folded"):
            r["folded"] = _with_networks(r["folded"])
    # C3487: a lost stream's row opens its incident's own page, as a heal's row does.
    _link_stream_incidents(rows)
    # C3701: every link held to the incident's own state, and an incident that needs a person
    # never only on Incidents.
    listed = _incidents_listed()
    rows = _incidents_agree(rows, listed=listed)
    # C3731: a Grafana signal of a classified port problem folds under its incident's row.
    rows = _fold_signals_into_problems(rows, listed=listed)
    # C3843: another source's row about an open incident's device and problem (its drift
    # row, a device-wide alert while it is open) folds under the incident's row too.
    rows = _fold_device_rows_into_incidents(rows, listed=listed)
    # C2250: a silent device is one row, its heartbeat and unread drift under its silence.
    rows = _fold_silent_devices(rows)
    # R5: each batch card's default view, its held problems inside it.
    rows = _batch_cards(rows, listed=listed)
    # The acknowledgement record and its current list read ONCE for both uses (C3230).
    held = _acknowledgements_now()
    rows, acknowledged, ack_result = _without_acknowledged(rows, held)
    if ack_result:
        results.append(ack_result)
    in_force = _standing_acknowledgements(acknowledged, held)
    # Rows about Mercury itself (its CI, its scheduled developer jobs) leave the operator's
    # list for a collapsed section; a CI run still going is no finding at all (the operator,
    # 2026-11-16).
    mercury = [r for r in rows if about_mercury(r)
               and not (r["source"] == "ci" and "still going" in str(r.get("what") or ""))]
    rows = [r for r in rows if not about_mercury(r)]
    rows.sort(key=lambda r: (LEVELS.index(r["level"]), r["source"], r["id"]))
    # A source waiting out its dependency's start (C2568) is not unreadable: its own line says.
    unreadable = [res["label"] for res in results if res["state"] not in ("read", WAITING)]
    if rows:
        headline = f"{W.counted(len(rows), 'thing')} {W.plural(len(rows), 'needs', 'need')} attention"
    else:
        headline = "Nothing needs attention"
    return {"ok": True, "headline": headline, "rows": rows, "mercury": mercury,
            "unreadable": unreadable, "acknowledged": acknowledged, "in_force": in_force,
            "badge": badge_of(rows, results, acknowledged),
            "expected": _expected_on_cards(results),
            "sources": _checked_lines(results)}


def _checked_lines(results: list) -> list:
    """What was checked: one line per source, then one line for each check of it that is marked
    rather than read, "<source> › <check>", its finding "<mark>: <why>": one this installation
    has no use for (C2521, `installation_kind`, "not applicable on a laptop kit"), or one about
    a network with no devices ("no devices yet"), so each is explicit and visible, and none a
    row. A line is a mark by its words, "<mark>: <why>" in ``checked``, the words drawn; the
    page carries no key its template does not draw (tests/test_v2_context_is_drawn.py)."""
    from modules import installation_kind as K

    out = []
    for res in results:
        out.append({k: res[k] for k in ("source", "label", "state", "read_at", "value_at",
                                        "took_ms", "checked")}
                   | {"count": len(res["rows"])})
        for na in res.get("not_applicable") or []:
            mark = na.get("mark") or K.MARK
            out.append({"source": f"{res['source']}:{na['check'].split(' ', 1)[0]}",
                        "label": f"{res['label']} › {na['check']}", "state": "read",
                        "read_at": res.get("read_at"), "value_at": res.get("value_at"),
                        "took_ms": 0, "checked": f"{mark}: {na['why']}", "count": 0})
        for w in res.get("waiting") or []:
            # C2568: a read inside its dependency's start grace, its own line, drawn as not ok
            # (the page marks every line whose state is not "read"), never a row.
            out.append({"source": f"{res['source']}:{w['check']}",
                        "label": f"{res['label']} › {w['check']}", "state": WAITING,
                        "read_at": res.get("read_at"), "value_at": None,
                        "took_ms": 0, "checked": w["why"], "count": 0})
    return out
