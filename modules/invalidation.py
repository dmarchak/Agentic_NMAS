"""What each mutating route invalidates (Stage 7.0; NSOT_STAGE7_GUI.md 6b).

**An action that changes state leaves the page showing the new state.**
Onboarding's Verify promoted a device and the device list still read
`0 devices` until a manual reload; a golden commit left the Remote card
showing the previous push; a drift run left the badge showing the last one.
Each was fixed as its own bug, which is how the fourth ends up written into
whatever ships next.

So the rule is structural. Every mutating route declares the DATA it
changes, from a finite vocabulary, or `Nothing` with a reason, and its
response carries the declaration:
- in the ``X-NMAS-Invalidates`` header, on every response;
- as ``invalidates`` in the body when that body is a JSON object.

Panels subscribe to keys (`static/js/nmas_invalidation.js`) and re-fetch on
the RESPONSE, never on a timer: a response means the write is done.

**The declaration names data, not panels.** The panel that issued a call is
usually not the one that is now wrong (Verify lives on the pending device's page;
what went stale was the device list). And **declaring too much costs one
spare re-fetch, while declaring too little is the defect**, so an uncertain
route declares the data it plausibly touches.

**A change the server makes AFTER a response, or on its own schedule, is
ANNOUNCED** (C58): a response header cannot carry it, because no response
is in flight when a background job finishes. `announce()` sends the same
keys over the page's Socket.IO connection, and the client dispatches them
through the same registry, so a panel subscribes once and hears both. The
keys come from the same vocabulary, checked at the call. The first caller is
the reader-job pattern (`modules/reader_job.py`, rule 9); an announcement is
never a timer's.

The population is `app.url_map`, not a list kept here: every rule with a
mutating method. `test_invalidation_map.py` fails on an undeclared one, on
a declaration for a route that no longer exists, and on a key outside the
vocabulary.
"""

import json
import logging
import re
import time
from typing import NamedTuple

log = logging.getLogger(__name__)

HEADER = "X-NMAS-Invalidates"
MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class Nothing(NamedTuple):
    """This route changes no displayed data. The reason is required, because
    "nothing" is a claim and an unexplained one cannot be checked."""
    reason: str


#: The data keys. A key names what changed, never where it is drawn.
VOCABULARY = {
    "inventory": "the devices in a list: rows, counts, online state",
    "history": "a record landed in one of History's sources (a write announced under a key "
               "`history_sources.ANNOUNCED` names, never a reader's re-read): its timeline "
               "reads again (C2406)",
    "lists": "the set of device lists",
    "active_list": "which list the page shows; everything on it",
    "goldens": "golden configs and their history",
    "intent": "committed intent (host_vars)",
    "templates": "the template library, bindings and template approvals",
    "baselines": "baseline tags",
    "adjacencies": "the routing adjacencies intent implies, against what each device reports (C38)",
    "restarts": "a device restart the restarts reader found, planned or not (modules/restarts.py)",
    "fault_drills": "a fault drill declared or ended on a device (modules/fault_drills.py)",
    "acknowledgements": "a person acknowledged a Needs attention event row (modules/acknowledgements.py)",
    "attention": "Needs attention's rows, as its background store last assembled them "
                 "(modules/attention_store.py, C3166): the list reads the held value again",
    "remote": "the remote: its push state and verification",
    "drift": "the drift checker's state and last run",
    "heal_decisions": "self-healing's decisions and the marks on them, as History's records "
                      "draw them (C2851: History heard neither)",
    "approvals": "the approval queue",
    "pending": "pending onboardings",
    "rolled_back": "blocked changes (what a rollback undid) and retry authorisations",
    "credentials": "credential profiles and device overrides",
    "netbox": "the NetBox objects Mercury shows or counts",
    "settings": "settings and integrations",
    "posture": "the identity gates' recorded posture",
    "people": "how each person is named on a screen: a display name set or returned to its "
              "default (modules/display_names.py, board E2a)",
    "time_zone": "the zone a person's screens draw their times in (modules/time_zones.py)",
    "device_state": "what a device runs: anything read live from it",
    "host_keys": "the SSH host key Mercury keeps for each device: kept on first contact, "
                 "refused when it changed, replaced by a re-key (modules/host_keys.py, C906)",
    "breakglass": "the break-glass export log, its intact checks and its drills (job health's "
                  "break-glass rows read them)",
    "topology": "the topology graph and its layout (P.11's reader, the brief's redefinition)",
    "logs": "the fleet's syslog counted per day (the Logs view's reader, C652)",
    "known_noise_rate": "each classified message's count per UTC day by device and interface, "
                        "for its rate against the 7-day median (C4570's reader)",
    "dhcp": "the network's Kea: subnets, reservations and leases (the DHCP reader, C529)",
    "path_trace": "a Topology path trace (board D): a hop read, or the trace finished, its "
                  "record ready to read by id",
    "ztp_discovery": "the devices asking on the ZTP segment that the tool does not know (the "
                     "discovery reader, board L)",
    "saved_views": "History › Query's saved views: their titles, who saved them, pinned or not "
                   "(modules/saved_views.py, C667)",
    "reveals": "the reveal record: who saw a masked value, when, which and why "
               "(modules/reveal_audit.py); History's timeline draws every kind (C818, C837)",
    "ai_calls": "the record of AI calls (modules/ai/calls.py): each call, its verdict and its "
                "cost; History's timeline draws it (Phase 8)",
    "ai_step": "the step a running AI troubleshooting investigation is on, in plain words "
               "(modules/troubleshoot_job.py `say`): its incident's status line draws it (board "
               "R5's screen 3), at most one announcement per step",
    "assistant": "a person's assistant question while it is answered (modules/ai/assistant_turns.py): "
                 "its step, its Stop, its end, and the conversation New conversation or a reopen "
                 "changed; the person's open panel re-reads it",
    "ai_feedback": "what people said of AI answers (Was this right?) and the review of each one "
                   "said wrong (modules/ai/feedback.py): the control under an answer and "
                   "Settings › Installation › AI's Answers said wrong draw it",
    "notifications": "the notifications' delivery log and each destination's last outcome "
                     "(modules/notify/delivery.py): History draws the log, Needs attention a "
                     "destination whose last delivery failed (board H, H7)",
    "job_health": "job-health rows, as the job-health reader last stored them",
    "alerts": "Grafana's alert rules and instances, as the grafana-alerts reader last stored them",
    "dashboards": "Grafana's dashboards and their models, as the grafana-dashboards reader last stored them, and each device's Performance checks against them, as the device-folds reader last stored them",
    "reachability": "whether each device answers, as the reachability reader last stored it",
    "drained": "whether each device is measured drained, as the drained reader last stored it",
    "integration_health": "whether each integration answers, as the integration-health reader last stored it",
    "credential_health": "each credential's expiry or age, as the credential-health reader last stored it",
    "records": "where each of Mercury's record stores is (files or the records database) and "
               "whether the moved ones still match their files, as the records-check reader "
               "last stored it (Phase 4)",
    "coverage_reporting": "when each device's monitoring data last arrived, as the coverage-reporting reader last stored it (Coverage's not-reporting cells)",
    "coverage": "Monitoring › Coverage's grid, each device's monitoring templates configured or missing, as the coverage-fleet reader last stored it (C3166)",
    "fleet_charts": "the fleet's top CPU, interface errors and traffic over each Overview "
                    "range, as the fleet-charts reader last stored them (Monitoring › Overview)",
    "history_newest": "each network's newest records over the last 7 days, History's "
                      "timeline as it opens, as the history-newest reader last stored them "
                      "(C3166)",
    "history_index": "each network's History sources, every row of all time, as History's "
                     "index last read them (C3166, modules/history_index.py): a filtered "
                     "view's rows",
    "activity_days": "how many records each network's timeline holds for each hour of the "
                     "last 14 days, as the activity-days reader last stored them (Activity's "
                     "bars)",
    "heartbeat_plan": "the heartbeat windows' re-measure, each device's installed window "
                      "beside the measured one, as the heartbeat-plan reader last stored it "
                      "(Monitoring › Heartbeat windows, C3166)",
    "device_overview": "each device's Overview from its network's repository (its records and "
                       "its saved config compared with its intent), as the device-overview "
                       "reader last stored it (a device page's Overview tab, C3166)",
    "ci_verdict": "the running commit's CI verdict, as the ci-verdict reader last stored it",
    "scheduled_jobs": "each scheduled workflow's newest scheduled runs, as the scheduled-jobs "
                      "reader last stored them",
    "ci_agreement": "whether GitHub's CI and the local runner agree on each recent commit, as "
                    "the ci-agreement reader last stored it",
    "app_version": "whether the running commit is what is pushed (origin/main), as the "
                   "app-pushed reader last stored it",
    "capture_preview": "a capture preview's device reads: finished, and its preview ready to read by id",
    "openflow_configure": ("SDN › Switches' Configure from NetBox…: its preview's or its "
                           "configure's job finished, its card ready to read by id"),
    "reads": "a Show commands run (Ask the device, Show commands): finished, its answers ready by id",
    "rotation": "a credential rotation run from the Device page: finished, its result ready to read by id",
    "saved_plans": "the saved self-heal scripts, reusable actions and line shapes waiting on an admin (Gate 1b): saved, promoted or approved",
    "privileged": "a Tier 2 command run from the Device page (Run a privileged command…): finished, its record ready to read by id",
    "reload": "a Reload's preview or run from the Device page (P.14): finished, ready to read by id",
    "restore_intent": "a Restore intent preview or run from the Device page (board restore-or-keep): finished, ready to read by id",
    "diagnosis": "a diagnosis Diagnose… ran from the Device page (board H, H16): finished, ready to read by id",
    "read_account": "which devices hold the read-only account, by their intent, goldens and probe "
                    "records (board R; the read-account-coverage reader's value)",
    "read_account_probe": "a read-only account probe run from Credentials (board R's R8, "
                          "modules/nsot/read_account_op.py): finished, ready to read by id, its "
                          "record written",
    "profile_test": "a credential profile's Test run from Credentials › Profiles (C2664, "
                    "modules/credential_profiles_page.py): finished, ready to read by id",
    "fleet_change": "a layer change's plan (board FC4, modules/nsot/fleet_change.py): finished, "
                    "ready to read by id",
    "persist_read": "Persist's preview read of what a device runs against what it boots (C886): "
                    "finished, ready to read by id",
    "device_holds": "an operation the app ran released a device: a card refused because it was held reads again",
    "device_progress": "an operation the app ran on a held device reached its next step: a running card redraws its stepper (C370)",
    "in_progress": "an operation run as a job started or finished, or a person opened a finished "
                   "one's result: the top bar's In progress chip reads again (C537)",
    "save": "a Save run from Devices (C593): finished, its result ready to read by id",
    "deploy_job": "a batch deploy run as a job (the v2 profile Apply): a device finished, or the batch, "
                  "its progress and result ready to read by id",
    "console_ztp": "a console survey or kick-start (out-of-band ZTP, modules/nsot/console_ztp.py) "
                   "ended: the console card reads its record by id",
    "sdn": "each network's SDN controllers, their switches, flows and meters, as the SDN reader "
           "last stored them (SDN › Controllers and Flows, PHASE8_PLAN 17.1 S11)",
    "controller_preview": ("a controller app deploy's preview (SDN › Apps, C2791): its job "
                           "ended, its plan card ready to read by id"),
    "controller_deploy": "a controller app deploy (P6, modules/apps/deploy_op.py) moved a step "
                         "or ended: its running card redraws, and SDN › Apps reads its receipt "
                         "and Mercury's record of the controller's set again",
    "nsot_export": "a network's committed NSOT export (modules/nsot/export_op.py): SDN › Apps' "
                   "export card, its controller hosts and every deploy's expected switches and "
                   "links read it again",
    "code_repo": "a network's code repository setting, Mercury's copy of it or the app versions "
                 "registered from it (modules/coderepo.py): its Settings card and SDN › Apps "
                 "read again",
    "console_servers": "Mercury's console-server store (modules/nsot/console_servers.py) and the "
                       "console servers' keys: Settings › Installation › Console servers reads "
                       "again",
}

#: Announcers that are not reader jobs (C188 step 2): a background job a
#: request started, announcing when it finishes. Declared here so the keys
#: they send are senders to `keys_in_use`, exactly as a reader's are.
ANNOUNCERS = {
    # modules/attention_store.py (C3166): a recompute that changed what the list draws.
    "needs-attention": ("attention",),
    # modules/history_index.py (C3166): a read of History's sources that moved its rows.
    "history-index": ("history_index",),
    "capture-preview": ("capture_preview",),   # modules/nsot/capture_job.py
    # modules/device_actions.py (C3082): a confirmed capture recorded (or refused), as a job;
    # its card's key, and what a golden commit moves (the capture confirm's own, before).
    "capture-record": ("capture_preview", "goldens", "remote", "baselines", "drift",
                       "approvals"),
    # modules/troubleshoot_job.py (the operator, 2026-11-14): an AI troubleshooting investigation's
    # job ended (Start AI troubleshooting, Modify, Ask the AI again, R1's automatic start).
    # Its step, as a person reads it, while it runs (`troubleshoot_job.say`, board R5's screen 3).
    "fixit-investigation": ("ai_calls", "drift", "in_progress", "ai_step"),
    # modules/ai/assistant_turns.py (the chat, the operator 2026-11-28): a question's step, and
    # its end (the calls it made recorded, the exchange kept in the person's conversation).
    "assistant-turn": ("ai_calls", "assistant"),
    # routes/settings_v2.display_name (board E2a): a display name changed, for every open
    # page's name chip and Needs attention; the posting page hears its own response.
    "display-names": ("people",),
    # modules/recheck.py (the overnight item 9): a Run the check again's run ended, so the list
    # draws its control again (idle with the new reading, or the failure) for every viewer.
    "recheck": ("attention", "job_health"),
    # modules/apps/deploy_op.py (P6): each step of a controller app deploy, and at its end the
    # receipt, the SDN region and the planned-restart window it declared and ended.
    "controller-deploy": ("controller_deploy", "sdn", "restarts"),
    # modules/sdn_switches_page.py (C3082): Configure from NetBox…'s preview job ended, and its
    # confirm's job (each switch configured, recorded), which also moves SDN's regions.
    # modules/sdn_apps_page.py (C2791): a controller app deploy's preview job ended; its host
    # reads were a reads-engine run, recorded.
    "controller-preview": ("controller_preview", "reads"),
    "openflow-configure": ("openflow_configure",),
    "openflow-configure-run": ("openflow_configure", "sdn"),
    # modules/nsot/export_op.py (C2777): a network's NSOT export committed, for every open page.
    "nsot-export": ("nsot_export",),
    # modules/coderepo.py: a fetch of a network's code repository (its copy, its registry).
    "code-repo": ("code_repo",),
    # modules/sdn/analyst.py (Lab 9 B1): a collection's end, its snapshot kept (or its failure).
    "sdn-analyst": ("sdn",),
    "show-commands": ("reads",),               # modules/nsot/reads.py: a run's end
    "rotation": ("rotation",),                 # modules/nsot/rotate_op.py
    "scheduled-rotation": ("rotation", "credentials"),  # modules/nsot/scheduled_rotation.py (C724)
    "netbox-job": ("netbox",),                 # modules/netbox_jobs.py: a preview or import landed
    # modules/nsot/save_op.py (C593): the run's end, its commit and what each device boots.
    "save": ("save", "goldens", "remote", "baselines", "drift", "device_state"),
    "privileged": ("privileged",),             # modules/nsot/privileged.py: a Tier 2 run's end
    # modules/plan_engine.py: a plan's end, its record and what its steps wrote.
    "plan": ("privileged", "dhcp", "intent", "remote", "pending", "credentials", "in_progress",
             # A deploy step's (C3646): what a deploy changes, as Deploy's own job announces it.
             "deploy_job", "device_state", "baselines", "drift", "rolled_back", "goldens",
             # A NetBox status step's (C4422).
             "netbox"),
    "reload": ("reload", "restarts", "device_state"),  # modules/nsot/reload_op.py: a preview's or run's end
    # modules/nsot/restore_intent.py: a preview's or run's end (a run's new saved config, and
    # what the device runs).
    "restore_intent": ("restore_intent", "goldens", "remote", "device_state", "drift",
                       "rolled_back"),
    "diagnosis": ("diagnosis",),  # modules/heal/diagnose_page.py: a diagnosis run's end (H16)
    "fleet-change": ("fleet_change",),     # modules/nsot/fleet_change.py: a plan's end
    # modules/nsot/read_account.py (C3529): Add's or Update's commit ended, each network's
    # intent committed; the coverage reader is woken by `intent` and announces `read_account`
    # once it has read again.
    "read-account-commit": ("fleet_change", "intent"),
    # modules/nsot/read_account_replace.py: a new read-only password carried (C3427).
    "read-account-replace": ("fleet_change", "rotation", "credentials"),
    # modules/nsot/read_account_op.py (board R's R8): a probe's end, its record written and the
    # device released.
    "read-account-probe": ("read_account_probe", "device_holds"),
    # modules/credential_profiles_page.py: a profile's Test ends (C2664).
    "profile-test": ("profile_test",),
    # modules/nsot/fleet_change.py: a run's end (the approval and canary, or Go on's rest).
    "fleet-change-run": ("fleet_change", "deploy_job", "device_state", "baselines", "drift",
                         "rolled_back", "goldens", "remote", "intent", "approvals"),
    "persist-read": ("persist_read",),         # modules/nsot/persist_op.py: the preview read's end
    # modules/nsot/template_coverage.py: a coverage check's end (Templates › Coverage).
    "template-coverage": ("templates",),
    # modules/alert_backfill.py (C4274): Read Grafana's past in's end (the alert history).
    "alert-backfill": ("alerts",),
    "path-trace": ("path_trace",),             # modules/path_trace.py: a level read, and its end
    # routes/adopt_v2.py: an adoption's end (the inventory row, its first golden, NetBox).
    "adopt": ("inventory", "goldens", "netbox", "remote"),
    "device-ops": ("device_holds", "device_progress"),  # modules/nsot/device_ops.py: each release, each step
    # modules/nsot/capture_job.py (C537): every job's start and end, for the In progress chip.
    "in-progress": ("in_progress",),
    # modules/op_progress.py: a job's run wrote its next step (`moved`): every running card
    # and the In progress list redraw, as they do on a held device's step.
    "run-progress": ("device_progress",),
    # modules/host_keys.py (C906): a device's key kept, refused or replaced, by any session.
    "host-keys": ("host_keys",),
    # modules/inventory/__init__.py (C1880): a background NetBox refresh whose first read landed
    # or whose devices moved, so Devices draws them without a reload.
    "inventory-refresh": ("inventory",),
    # modules/nsot/console_ztp.py (O6a): a console survey's or kick-start's end; the console
    # card (O6b, templates/v2/_console_ztp.html) hears its own key.
    "console-ztp": ("device_state", "pending", "console_ztp"),
    # modules/deploy_job.py: each device finishing, and at the end what a
    # deploy changes (the keys today's /deploy/apply declared until 7.8).
    # A restore run as a job (the v2 device page) also moves intent and approvals.
    # modules/arrival_watch.py: the combined deploy's watch, as each first arrival lands.
    "arrival-watch": ("deploy_job",),
    # modules/nsot/repo.save_templates: each template-library commit (C516).
    "template-library": ("templates",),
    # modules/drift_check.DriftChecker.record: each run recorded, scheduled or asked for
    # (board F4's Diagnostics card redraws when a Check now finishes).
    "drift-check": ("drift",),
    "deploy-job": ("deploy_job", "device_state", "baselines", "drift", "rolled_back",
                   "goldens", "remote", "intent", "approvals"),
    # modules/notify/delivery.py (board H, H7): each delivery's end, an event's, a Test
    # send's or a code's; and a destination verified.
    "notify": ("notifications",),
    # modules/heal/decide.py (board H, H3): a pass's decisions recorded; a dry-run record
    # rides on its device's drift row (`attention.heal_source`).
    "heal-decide": ("drift", "heal_decisions"),
    # modules/heal/auto_diagnose.py (board H, H17): an automatic diagnosis's end, attached to
    # its incident (C2584: a Diagnose… card waiting on its device reads again), and the heal's
    # Needs attention rows, which draw it.
    "heal-diagnose": ("diagnosis", "drift"),
    # modules/heal/act.py (board H, H4): a heal's job ended, sent through THE apply or refused:
    # what a deploy changes on its one device.
    "heal-act": ("drift", "goldens", "remote", "baselines", "device_state", "rolled_back"),
    # modules/heal/batch.py (G6): a batch's job ended: Auto turned on, and what its heals
    # changed on each device (each heal's own job announces as `heal-act` too).
    "heal-batch": ("drift", "goldens", "remote", "baselines", "device_state", "rolled_back",
                   "settings"),
    # modules/heal/dampening.py (board H's amendment, H22): an approved dampening proposal's
    # job ended: the intent it committed (or put back) and what its deploy changed.
    "heal-dampening": ("drift", "goldens", "remote", "baselines", "device_state",
                       "rolled_back", "intent"),
}

_COMMIT = ("goldens", "remote")        # a golden commit also moves the remote's state

#: endpoint -> keys, or Nothing(reason).
DECLARED = {
    # Inventory and lists. Today's inventory refresh (inventory.refresh), the capture's
    # (golden.capture_preview, golden.capture_apply) and the monitoring profile's
    # (templatize.profile_propose_preview and _apply) left at 7.8 (2026-10-17, P7-27) with
    # today's index: Settings › a network's Refresh now, the device page's Capture… and
    # Devices › Save, and Monitoring › Profile (their v2 entries).
    # Credentials.
    "v2.history_view_save": ("saved_views",),
    "v2.history_view_pin": ("saved_views",),
    "v2.history_view_remove": ("saved_views",),
    "v2.history_ask_logs_reveal": ("reveals",),
    # C837: History's timeline draws every reveal the record holds.
    "onboard_v2.bootstrap": ("reveals",),
    "topology_v2.expected_declare": ("topology",),
    "topology_v2.expected_withdraw": ("topology",),
    "topology_v2.positions_save": ("topology",),
    "topology_v2.positions_reset": ("topology",),
    "topology_v2.path_run": ("path_trace", "reads"),
    # C529 step 2: a reservation written to Kea and recorded in the network's repository.
    "dhcp_v2.reservation_confirm": ("dhcp",),
    "dhcp_v2.subnet_confirm": ("dhcp",),
    "dhcp_v2.exclusion_confirm": ("dhcp",),
    "dhcp_v2.lease_confirm": ("dhcp",),
    "credential_profiles_v2.save": ("credentials",),
    "credential_profiles_v2.delete": ("credentials",),
    "credential_profiles_v2.policy_save": ("credentials",),
    "credential_profiles_v2.read_account_save": ("credentials",),
    # Board R: Add commits each ticked device's intent (one commit per network), as a job
    # (C3529); the job announces `intent`, which wakes the coverage reader.
    "credential_profiles_v2.read_account_add": Nothing(
        "starts the commit as a job and answers at once; the job ANNOUNCES fleet_change and "
        "intent when it ends (ANNOUNCERS read-account-commit)"),
    "credential_profiles_v2.read_account_add_preview": Nothing(
        "starts a preview as a job and answers at once: it reads each ticked device's committed "
        "intent and writes nothing; the job ANNOUNCES fleet_change when it ends (ANNOUNCERS "
        "fleet-change)"),
    # C3427: Carry it to the devices…, its preview and its run as jobs; Drop the new password.
    "credential_profiles_v2.read_account_carry_preview": Nothing(
        "starts a preview as a job and answers at once: it reads each device holding the "
        "account and writes nothing; the job ANNOUNCES fleet_change when it ends (ANNOUNCERS "
        "fleet-change)"),
    "credential_profiles_v2.read_account_carry_confirm": Nothing(
        "starts the run as a job and answers at once; the job ANNOUNCES fleet_change, rotation "
        "and credentials when it ends (ANNOUNCERS read-account-replace)"),
    "credential_profiles_v2.read_account_drop": ("credentials",),
    "credential_profiles_v2.read_account_rollout_plan": Nothing(
        "starts the rollout's preview as a job and answers at once; the job ANNOUNCES "
        "fleet_change when it ends (ANNOUNCERS fleet-change); it writes nothing"),
    "credential_profiles_v2.read_account_rollout_confirm": Nothing(
        "starts the rollout as a job and answers at once; the run ANNOUNCES what a deploy moves "
        "as it ends (ANNOUNCERS fleet-change-run, device-ops)"),
    "credential_profiles_v2.read_account_probe_confirm": Nothing(
        "starts the probe as a job and answers at once; the job ANNOUNCES read_account_probe and "
        "device_holds when it ends (ANNOUNCERS read-account-probe)"),
    "credential_profiles_v2.test": Nothing(
        "starts a profile's Test as a job and answers at once; the job ANNOUNCES profile_test "
        "when it ends (ANNOUNCERS profile-test); it changes nothing"),
    "credential_profiles_v2.read_account_rollout_go_on": Nothing(
        "starts the run's next part as a job and answers at once (ANNOUNCERS fleet-change-run, "
        "device-ops)"),
    # Goldens, the repository and the remote.
    # Capture (7.1 step 4): Save All is now the whole-fleet form of it.
    "device_v2.capture_confirm": Nothing(
        "starts the record as a job and answers at once; the job ANNOUNCES capture_preview and "
        "what a golden commit moves when it ends (ANNOUNCERS capture-record, "
        "device_actions.RECORD_ANNOUNCE_KEYS; routes.golden.apply_captures)"),
    # Today's re-apply (golden.restore_apply) and the Remote card's acknowledge, auto-push and
    # write probe (remote.acknowledge, remote.auto_push, remote.verify_write) left at 7.8
    # (2026-10-17, P7-21): v2's restore and re-apply confirms and History › Remote set-up's
    # acts (remote_v2.*) are declared here and below.
    "remote.push": ("remote",),
    "remote.verify": ("remote",),
    "remote_v2.connect": ("remote",),
    # An import, a removal, or Stop tracking (C954: Mercury's created and removal records and
    # the network's last import, which the NetBox page draws); settings when writes come on.
    "netbox_v2.confirm": ("netbox", "settings"),
    "remote_v2.write_probe": ("remote",),
    "remote_v2.acknowledge": ("remote",),
    "remote_v2.auto_push": ("remote",),
    # Intent, templates and deploys.
    "v2.ip_sla_policy_set": ("intent", "remote"),
    "v2.ip_sla_commit": ("intent", "remote"),
    "v2.decline_confirm": ("intent", "remote"),
    "v2.heartbeat_apply": Nothing("writes the generated heartbeat rules file, which no panel reads; the page redraws itself, and nothing alerts differently until a person installs it on the host"),
    "intent_v2.commit": ("intent", "remote"),
    "intent_v2.secrets_set": ("credentials", "remote"),
    "intent_v2.words_commit": ("intent", "remote", "ai_calls"),
    # A read writes only its run's record; its end is the job's announcement (`reads`).
    "reads_v2.ask_run": ("reads",),
    "reads_v2.show_commands_run": ("reads",),
    # A saved set is drawn by Show commands' pick card, which the response redraws itself.
    "reads_v2.logging_path_run": ("reads",),
    "privileged_v2.preview": ("reads",),
    "privileged_v2.confirm": ("privileged",),
    # C2838: a re-subscribe's run is a job whose record is the operations' record; its end
    # announces `privileged` (and its verify's reads, `reads`, as each run lands).
    "resubscribe_v2.confirm": ("privileged",),
    "resubscribe_v2.readd": ("privileged",),
    "resubscribe_v2.close_confirm": ("privileged",),
    # The plan engine: its record, and what each step's own operation changes (a reservation;
    # intent and its remote).
    "plans_v2.approve": ("privileged", "dhcp", "intent", "remote", "pending", "credentials",
                         "in_progress", "deploy_job", "device_state", "baselines", "drift",
                         "rolled_back", "goldens",
                         # A NetBox status step's (C4422).
                         "netbox"),
    # Gate 1b: the saved plans an incident's card draws (and a saved action's catalog entry).
    "saved_plans_v2.save_script": ("saved_plans",),
    "saved_plans_v2.device_run": Nothing("starts a job and answers at once; the runner ANNOUNCES privileged as the run records each step and ends (command_plan_run.ANNOUNCE_KEYS)"),
    "saved_plans_v2.save_action": ("saved_plans",),
    "saved_plans_v2.promote": ("saved_plans",),
    "saved_plans_v2.approve_shape": ("saved_plans",),
    # Delete… and Restore… on a fix's page: the saved plans every card and page draws.
    "fixes_v2.delete": ("saved_plans",),
    "fixes_v2.restore": ("saved_plans",),
    "fixes_v2.new_save": ("saved_plans",),
    "fixes_v2.edit_save": ("saved_plans",),
    "fixes_v2.automatic": ("saved_plans",),
    "fixes_v2.mode": ("saved_plans",),
    "fixes_v2.share": ("saved_plans",),
    # Not now (board R5's screen 5): the offer hidden for the incident, its choice a line of the
    # incident's troubleshooting record; the incident's page draws its card again.
    "saved_plans_v2.not_now": ("saved_plans", "drift"),
    "reads_v2.show_commands_ignore": ("reads",),
    "reads_v2.show_commands_save_set": ("reads",),
    "templates_v2.approve": ("templates", "remote"),
    "templates_v2.revoke": ("templates", "remote"),
    "templates_v2.bring": ("templates", "remote"),
    "templates_v2.edit_commit": ("templates", "remote"),
    "templates_v2.bindings_apply": ("templates", "remote"),
    "templates_v2.seed": ("templates", "remote"),
    # Today's template editor's save and Approve (templates.write_template, templates.approve)
    # and intent editor's commit (templatize.edit_committed) left at 7.8 (2026-10-17, P7-23).
    # Today's device-action JSON routes (retire, persist and rotate's preview and apply,
    # templatize's seed, revert and retry) left the same day (P7-24): the device_v2 entries.
    "v2.profile_propose_commit": ("intent", "remote"),
    "device_v2.revert_confirm": ("intent", "remote", "rolled_back"),
    # Keep device's confirm: one intent commit (Source: keep); nothing reaches the device.
    "device_v2.keep_confirm": ("intent", "remote"),
    "device_v2.retry_confirm": ("rolled_back",),
    "device_v2.seed_confirm": ("intent", "remote"),
    # Retirement leaves nothing the name keeps (C1332 to C1342): its tags, template override,
    # queue items, rollback block, Kea reservations, Topology entries, NetBox record and key.
    "device_v2.retire_confirm": ("inventory", "goldens", "baselines", "intent", "templates",
                                 "credentials", "settings", "remote", "approvals",
                                 "rolled_back", "dhcp", "topology", "netbox", "host_keys"),
    # Onboarding on v2 (cutover blocker 3). Verify runs phase 2, which PROMOTES: the device list
    # is the first of the three measured cases. Today's onboarding routes and its deploy wizard
    # (onboard.*, deploy.plan, deploy.apply) left at 7.8 (2026-10-17, P7-25).
    # A pending onboarding is a wait the In progress chip lists (C1193), so each also says
    # `in_progress`.
    "onboard_v2.create": ("pending", "intent", "credentials", "remote", "in_progress"),
    "onboard_v2.verify": ("pending", "inventory", "credentials", "netbox",
                          "device_state", "baselines", "in_progress") + _COMMIT,
    # A ZTP device's abandon removes its Kea reservation and releases its leases (C1403).
    "onboard_v2.abandon": ("pending", "intent", "credentials", "remote", "in_progress", "dhcp"),
    # NetBox. Today's NetBox tab's import and removal routes (/netbox/safety/*) left at 7.8
    # (2026-10-17); v2's NetBox page's confirm (`netbox_v2.confirm`) is declared with v2's routes.
    # Today's NetBox Test (/netbox/test_connection), which persisted the auth scheme that
    # worked, left with today's Settings modal at 7.8 (2026-10-15); the NetBox card's Test
    # (settings_v2.install_test, below) keeps nothing.
    # Settings, posture and the collectors.
    "settings_v2.group_switch": ("settings",),
    "settings_v2.mode_switch": ("settings",),
    "settings_v2.group_save": ("settings",),
    "settings_v2.records_save": ("settings",),
    # A controller connection saved or removed: Settings' card and SDN › Controllers and Flows,
    # which draw the connection list beside the SDN reader's stored read.
    "settings_v2.sdn_save": ("settings", "sdn"),
    "settings_v2.sdn_remove": ("settings", "sdn"),
    # C2009: the SDN controllers card draws the stage; SDN › Responses' Mode card says it and
    # whether Turn AUTO on may be pressed.
    "settings_v2.sdn_stage": ("settings", "sdn"),
    # A network's code repository (board code-repository): its setting, and Fetch now, which
    # fills Mercury's copy and registers the app versions SDN › Apps lists.
    "settings_v2.code_repo_save": ("settings", "code_repo"),
    "settings_v2.code_repo_fetch": ("code_repo",),
    "settings_v2.code_review_save": ("settings", "code_repo"),
    # Heal to intent (board H, H1 and H9; routes/heal_v2.py): the policy, who is told and the
    # kill switch are settings.
    "heal_v2.policy_confirm": ("settings",),
    "heal_v2.turn_off": ("settings",),
    # The control strip's Self-healing toggle (C3748): the network's heal policy, a setting.
    # C3823: turned on with its line's hash, the batch's job too (`heal-batch` announces).
    "control_v2.heal": ("settings", "drift"),
    # A finished batch run's line dismissed from the strip by one person (`seen_runs`, the
    # In progress list's own per-person marks): their chip and list draw without it too.
    "control_v2.run_seen": ("in_progress",),
    # The device state class's switch (board H artboard N, H28): a network setting.
    "ai_classes_v2.device_state_on": ("settings",),
    "ai_classes_v2.device_state_off": ("settings",),
    "ai_classes_v2.configuration_on": ("settings",),
    "ai_classes_v2.configuration_off": ("settings",),
    "heal_v2.notify_save": ("settings",),
    "heal_v2.stop_everywhere": ("settings",),
    "heal_v2.resume": ("settings",),
    # A self-healing proposal (board H, H5 and H9, artboard E): approve and decline each take
    # the decision at once, so its Needs attention row (`attention.heal_source`, which rides
    # on drift) leaves; the approved heal ANNOUNCES heal-act's keys as it finishes.
    "heal_proposal_v2.approve": ("drift",),
    "heal_proposal_v2.decline": ("drift",),
    # Lift the halt (C2471): the halted row (`attention.heal_source`, riding on drift) leaves.
    "heal_proposal_v2.lift": ("drift", "heal_decisions"),   # C2498: the lift, a History row
    # Right / Wrong (C2399): the dry-run record's row (`attention.heal_source`, riding on
    # drift) leaves; the History row it was pressed on draws the mark in place, and every
    # History open elsewhere draws it (C2851, `heal_decisions`); the pressing tab's redraw
    # says "by you" as its answer did (`is_viewer`, routes/v2.py).
    "heal_proposal_v2.mark": ("drift", "heal_decisions"),
    "incident_v2.known_noise": ("acknowledgements", "heal_decisions"),
    # The incident page's AI troubleshooting section (routes/fixit_v2.py): each post draws the
    # section again in place, and an incident's page open elsewhere (its live region rides on
    # drift) reads the incident's record again; a hand-over's send moves the notifications log.
    "fixit_v2.approve": ("privileged", "drift", "in_progress"),
    "fixit_v2.fix_with_script": ("privileged", "drift", "in_progress"),   # C3805
    "fixit_v2.deny": ("drift",),
    "fixit_v2.modify": ("ai_calls", "drift"),
    "fixit_v2.ask_again": ("ai_calls", "drift"),
    "fixit_v2.start": ("ai_calls", "drift"),
    "fixit_v2.handover": ("drift", "notifications"),
    "fixit_v2.handover_send": ("drift", "notifications"),
    # Notifications (board H, artboard B; H9; routes/notify_v2.py): the relay's password is a
    # setting's companion; teams, destinations, codes and sends move the notifications record.
    "notify_v2.relay_password": ("settings",),
    "notify_v2.relay_test": ("notifications",),
    "notify_v2.team_add": ("notifications", "settings"),
    "notify_v2.email_add": ("notifications",),
    "notify_v2.code_send": ("notifications",),
    "notify_v2.code_verify": ("notifications",),
    "notify_v2.dest_enabled": ("notifications",),
    "notify_v2.dest_test": ("notifications",),
    "notify_v2.dest_remove": ("notifications",),
    "notify_v2.webhook_add": ("notifications",),
    "notify_v2.webhook_edit": ("notifications",),
    # The Test keeps its answer, which the card draws for every viewer (board F2).
    "settings_v2.records_test": ("settings",),
    "settings_v2.records_replace": ("settings",),
    "settings_v2.records_store_apply": ("settings", "records"),
    "network_v2.choose": ("active_list",),
    "settings_v2.network_create": ("lists", "settings"),
    "settings_v2.network_source_apply": ("inventory", "settings"),
    "settings_v2.network_source_refresh": ("inventory",),
    "settings_v2.network_delete": ("lists", "settings", "active_list"),
    "settings_v2.install_save": ("settings",),
    "settings_v2.install_replace": ("settings",),
    "settings_v2.install_writes_off": ("settings",),
    "settings_v2.install_ratify": ("posture", "settings"),
    "settings_v2.install_own_pages": ("posture", "settings"),
    "settings_v2.display_name": ("people",),
    # The viewer's own time zone: only their pages move, each drawn in it at its next read;
    # the posting card draws its own result.
    "settings_v2.time_zone": ("time_zone",),
    "settings_v2.approval_right": ("posture", "settings"),
    "settings_v2.local_sign_in": ("posture",),
    "settings_v2.local_sign_out": ("posture",),
    "settings_v2.platforms_test": ("reads",),
    "settings_v2.platforms_apply": ("settings", "inventory"),
    "settings_v2.diag_drift_interval": ("drift",),
    "settings_v2.diag_drift_switch": ("drift",),
    # The third measured case, a drift run's state (today's /drift/check/sync until 7.8).
    "settings_v2.diag_drift_check": ("drift",),
    "device_v2.drift_check_now": ("drift",),
    "device_v2.diagnose_run": Nothing("starts the diagnosis as a job and answers at once; the "
                                      "job ANNOUNCES diagnosis when it ends (ANNOUNCERS "
                                      "diagnosis)"),
    # A device and its files.
    "device_v2.persist_confirm": ("device_state",),   # persist_op.apply
    # C906: the key Mercury holds for the device, read by Needs attention and History.
    "device_v2.rekey_confirm": ("host_keys",),
    # C2003: a page's own stall record; History reads it when opened, and no open screen
    # draws it live.
    "v2.stall_capture": Nothing("appends one diagnostic row about the posting page's own "
                                "stall; no open screen draws it, History reads it when "
                                "opened"),
    # Out-of-band ZTP (O6b, routes/console_ztp_v2.py): the console survey and kick-start.
    "console_ztp_v2.survey_preview": Nothing("reads NetBox's console path and Mercury's stores "
                                             "and computes the survey's program and hash; it "
                                             "contacts no console and writes nothing"),
    "console_ztp_v2.kickstart_preview": Nothing("reads NetBox's console path, the latest survey "
                                                "and the stores and renders the exact lines and "
                                                "their hash; it contacts no console and writes "
                                                "nothing"),
    "console_ztp_v2.survey_confirm": Nothing("starts the survey as a job and answers at once; "
                                             "the run ANNOUNCES console_ztp, device_state and "
                                             "pending when it ends (ANNOUNCERS console-ztp)"),
    "console_ztp_v2.kickstart_confirm": Nothing("starts the kick-start as a job and answers at "
                                                "once; the run ANNOUNCES console_ztp, "
                                                "device_state and pending when it ends "
                                                "(ANNOUNCERS console-ztp)"),
    # The one-decision out-of-band onboarding (routes/oob_onboard_v2.py).
    "oob_onboard_v2.preview_view": Nothing("reads NetBox (the Planned record, its console path, "
                                           "address and cable), Mercury's stores and committed "
                                           "intent, and computes the review and its hash; it "
                                           "contacts no device and writes nothing"),
    "oob_onboard_v2.confirm": Nothing("starts the onboarding as a job and answers at once; the "
                                      "run ANNOUNCES console_ztp, device_state and pending when "
                                      "it ends (ANNOUNCERS console-ztp), and each step "
                                      "device_progress"),
    # Settings › Installation › Console servers (O8, routes/console_servers_v2.py).
    "console_servers_v2.port_save": ("console_servers",),
    "console_servers_v2.port_remove": ("console_servers",),
    "console_servers_v2.key_generate": ("console_servers",),
    "console_servers_v2.rekey_preview": Nothing("reads the key a console server presents now, "
                                                "in the key exchange only, and shows it beside "
                                                "the one held; it keeps nothing"),
    # C1560: the key Mercury holds for a console server, read by Needs attention and History.
    "console_servers_v2.rekey_confirm": ("host_keys", "console_servers"),
    # The Update button: a request is written now; the version moves when the
    # root-owned updater acts, and the page waits on /health for it.
    "update.apply": ("app_version",),
    "update.return_to": ("app_version",),
    "update.step_done": ("app_version",),
    # A declined host step leaves "Still to do on the host" and its Needs attention row (the
    # host-steps source re-reads on app_version).
    "update.step_decline": ("app_version",),
    "attention.acknowledge": ("acknowledgements",),
    # C2971: a withdrawal brings its row back and redraws History (the acknowledgements key).
    "v2.attention_withdraw": ("acknowledgements",),
    # A person's mark seen (C3081): their In progress list and chip draw without the entry.
    "v2.seen_run": ("in_progress",),
    "device_v2.fault_drill_declare": ("fault_drills",),
    # A fault drill ended early: History's "Fault drill ended" row, and the device's Actions
    # menu, which offers Declare a fault drill… again.
    "device_v2.fault_drill_end": ("fault_drills",),
    "restarts.planned": ("restarts",),
    # C1361: the device page's card declares or ends a window through the same records.
    "device_v2.planned_restart_declare": ("restarts",),
    "device_v2.planned_restart_end": ("restarts",),
    # C539: each writes a log job health's break-glass rows read, so it wakes that reader.
    "v2.credentials_drill": ("breakglass",),
    "v2.credentials_check": Nothing("appends the check's verdict to its own log, which History "
                                    "reads; the answer is the verdict, drawn in place"),
    "v2.credentials_intact": ("breakglass",),
    "breakglass.export": ("breakglass",),
    "v2.profile_apply_confirm": Nothing("starts a job and answers at once; the batch deploys and ANNOUNCES deploy_job as each device finishes, and what a deploy changes at the end (ANNOUNCERS)"),
    "v2.pair_apply_confirm": Nothing("starts a job and answers at once; the paired deploy runs the batch apply, which ANNOUNCES deploy_job as each end finishes and settles, and what a deploy changes at the end (ANNOUNCERS)"),
    "v2.save_confirm": Nothing("starts a job and answers at once; the Save ANNOUNCES save when it finishes, with the commit and what each device boots (ANNOUNCERS save)"),
    "device_v2.restore_confirm": Nothing("starts a job and answers at once; the restore ANNOUNCES deploy_job as it finishes, and what a restore changes (ANNOUNCERS deploy-job)"),
    "device_v2.deploy_confirm": Nothing("starts a job and answers at once; the deploy ANNOUNCES deploy_job as it finishes, and what a deploy changes (ANNOUNCERS)"),
    "device_v2.rotate_confirm": Nothing("rotate_op.confirm_and_start: starts the job and answers at once; the job ANNOUNCES rotation when it finishes (ANNOUNCERS)"),
    "credential_profiles_v2.rotate_due_confirm": Nothing("starts the run as a job and answers at once; the run ANNOUNCES rotation and credentials after each device and when it finishes (ANNOUNCERS)"),
    "device_v2.rotate_preview": Nothing("reads the device's account line live and computes the plan; it writes nothing"),
    # Reads sent as POST: a body carries the question, and nothing is stored.
    "device_v2.capture_start": Nothing("starts the same capture preview job for one device "
                                       "(routes.golden.start_capture_preview); it records nothing, and the "
                                       "job ANNOUNCES capture_preview when it finishes"),
    "device_v2.golden_reveal": Nothing("draws one golden version in place INSIDE History's "
                                       "timeline, the region `reveals` redraws: announcing it "
                                       "would wipe the version it just drew; the timeline "
                                       "lists the reveal (C837) when it is next drawn"),
    "v2.history_reapply_confirm": Nothing("starts the re-apply as a job and answers at once; "
                                          "the batch ANNOUNCES deploy_job as each device "
                                          "finishes, and what a restore changes at the end "
                                          "(ANNOUNCERS deploy-job)"),
    "device_v2.persist_read": Nothing("starts Persist's preview read as a job; the job "
                                      "ANNOUNCES persist_read when it finishes (ANNOUNCERS "
                                      "persist-read)"),
    "intent_layers_v2.change_approve": Nothing("starts the approval and the run as a job and "
                                              "answers at once; the run ANNOUNCES fleet_change "
                                              "and what a deploy moves when it ends, and "
                                              "device_progress at each step (ANNOUNCERS "
                                              "fleet-change-run, device-ops)"),
    "intent_layers_v2.change_go_on": Nothing("starts the rest of the run as a job and answers "
                                            "at once (ANNOUNCERS fleet-change-run, device-ops)"),
    "intent_layers_v2.change_plan": Nothing("starts a layer change's plan as a job; the job "
                                           "ANNOUNCES fleet_change when it ends (ANNOUNCERS "
                                           "fleet-change)"),
    "device_v2.reload_start": Nothing("starts the preview's read as a job; the job ANNOUNCES "
                                      "reload when it finishes (ANNOUNCERS reload)"),
    "device_v2.reload_verify": Nothing("starts Verify again as a job and answers at once; the "
                                       "job ANNOUNCES reload, restarts and device_state when it "
                                       "ends (ANNOUNCERS reload)"),
    "device_v2.reload_confirm": Nothing("starts the reload as a job and answers at once; the "
                                        "run ANNOUNCES reload, restarts and device_state when "
                                        "it ends, and device_progress at each step "
                                        "(ANNOUNCERS reload, device-ops)"),
    "device_v2.restore_intent_start": Nothing("starts the preview's read as a job; the job "
                                              "ANNOUNCES restore_intent when it finishes "
                                              "(ANNOUNCERS restore_intent)"),
    "device_v2.restore_intent_confirm": Nothing("starts the restore as a job and answers at "
                                                "once; the run ANNOUNCES restore_intent, goldens, "
                                                "remote, device_state, drift and rolled_back "
                                                "when it ends, and "
                                                "device_progress at each step (ANNOUNCERS "
                                                "restore_intent, device-ops)"),
    "templates_v2.bindings_preview": Nothing("reads the bindings and the manifest and names the "
                                            "devices a change would move; writes nothing"),
    "templates_v2.edit_check": Nothing("renders the edit in a temporary copy of the library, "
                                       "removed after; the repository is not written"),
    "templates_v2.coverage_check": Nothing("starts the coverage check as a job and answers at "
                                           "once; the job keeps its answer and ANNOUNCES "
                                           "templates when it ends (ANNOUNCERS "
                                           "template-coverage)"),
    "adopt_v2.preview": Nothing("reads the device over the supplied login and computes the "
                                "adoption's plan; it sends nothing and writes nothing"),
    "adopt_v2.confirm": Nothing("starts the adoption as a job and answers at once; the job "
                                "ANNOUNCES inventory, goldens, netbox and remote when it ends, "
                                "and device_progress at each step (ANNOUNCERS adopt, "
                                "device-ops)"),
    "onboard_v2.preview": Nothing("builds Add device's plan and review; creates nothing (the "
                                  "same core as onboard.plan)"),
    "onboard_v2.verify_preview": Nothing("reads one pending device and computes what Verify "
                                         "would send; it writes nothing"),
    "onboard_v2.abandon_preview": Nothing("Abandon's dry run: names what it would remove and "
                                          "removes nothing"),
    "intent_v2.check": Nothing("checks and renders an intent edit as it is typed"),
    "intent_v2.acknowledge": Nothing("rewrites the editor's document; the commit writes it"),
    "intent_v2.reopen": Nothing("opens the editor again; writes nothing"),
    "update.check": Nothing("starts the app-pushed reader, which announces app_version itself "
                            "when it finishes"),
    "v2.attention_recheck": Nothing("starts the row's reader, which announces its own keys when it "
                                 "finishes (Needs attention's store re-reads the row's source "
                                 "on them); the press draws its control busy in its answer"),
    "jobs.job_finished": Nothing("starts the job-health reader, which announces job_health "
                                 "itself when it finishes"),
    "settings_v2.group_test": Nothing("tests an integration's connection and reports in the card"),
    "settings_v2.sdn_test": Nothing("tests an SDN controller with the values as typed and answers beside Test; saves nothing"),
    "settings_v2.sdn_saved_test": Nothing("tests a saved SDN controller and answers on its row; changes nothing"),
    "heal_v2.policy_preview": Nothing("previews a heal policy change; writes nothing"),
    "heal_v2.resume_preview": Nothing("previews resuming self-healing; writes nothing"),
    "sdn_v2.controller_test": Nothing("tests a saved SDN controller and answers on its card; the card's state stays the reader's"),
    "sdn_v2.flow_preview": Nothing("previews a flow change in its card; the confirm sends; one the protected set refuses is recorded for a verified person and answers 409, and a refusal declares nothing (C656): History and History › Export read it when next loaded"),
    "sdn_dhcp_v2.preview": Nothing("previews DHCP steering in its card; the confirm sends"),
    "sdn_dhcp_v2.remove_preview": Nothing("previews removing DHCP steering in its card; the "
                                          "confirm sends"),
    "sdn_v2.watch_tripwire": Nothing("previews a watched row's tripwire in its card; the flow editor's confirm sends; one the protected set refuses is recorded for a verified person and answers 409, and a refusal declares nothing (C656): History and History › Export read it when next loaded"),
    "sdn_v2.response_preview": Nothing("previews a response in its card; the confirm sends; one the protected set refuses is recorded for a verified person and answers 409, and a refusal declares nothing (C656): History and History › Export read it when next loaded"),
    "sdn_v2.reapply_preview": Nothing("previews a lost response's re-apply in its card; the confirm sends; one the protected set refuses is recorded for a verified person and answers 409, and a refusal declares nothing (C656): History and History › Export read it when next loaded"),
    # C2765: its host reads are a reads-engine run, recorded (History › Reads). C2791: the
    # preview runs as a job, so the job announces both when it ends.
    "sdn_v2.apps_preview": Nothing(
        "starts the preview as a job and answers at once: it reads the controller host and the "
        "controller and sends nothing; the job ANNOUNCES controller_preview and reads (its host "
        "reads are a recorded reads-engine run) when it ends (ANNOUNCERS controller-preview)"),
    # Board nsot-export (C2777): the preview reads NetBox and writes nothing; the confirm commits
    # the network's NSOT export, which SDN › Apps and every deploy read, and publishes it.
    # C2860: each runs as a job (export_op.start_preview, start_confirm), its start and end
    # announced on `in_progress`, which the card follows.
    "sdn_v2.export_preview": ("in_progress",),
    # C2973: the hosts found. The preview and the write are jobs, each announced on `netbox`
    # when it ends (ANNOUNCERS netbox-job), which the card follows.
    "sdn_hosts_v2.preview": Nothing("starts a read on a thread; the job announces netbox when it lands (ANNOUNCERS netbox-job)"),
    "sdn_hosts_v2.choose": Nothing("draws a preview again for a person's ticks and names; writes nothing"),
    "sdn_hosts_v2.confirm": ("netbox", "settings"),
    "sdn_v2.export_confirm": ("nsot_export", "remote", "in_progress"),
    # Lab 9 Objective 2 (C2902): SDN › Switches. The previews read and write nothing; a
    # template's confirmation is a commit (published); a configuration changes the switches and
    # records the run, so SDN's regions read again.
    "sdn_switches_v2.configure_preview": Nothing(
        "starts the preview as a job and answers at once: it reads the chosen switches and writes "
        "nothing; the job ANNOUNCES openflow_configure when it ends (ANNOUNCERS openflow-configure)"),
    "sdn_switches_v2.template_preview": Nothing("reads a template and a saved capture and draws them in the templates card; the confirm commits"),
    "sdn_switches_v2.verify": Nothing("asks the SDN reader to read now; the reader's own announcement (sdn) redraws the tab when it has"),
    "sdn_switches_v2.template_confirm": ("sdn", "remote"),
    "sdn_switches_v2.configure_confirm": Nothing(
        "starts the configure as a job and answers at once, after refusing a confirm whose "
        "switches do not hash to the preview's; the job ANNOUNCES openflow_configure and sdn "
        "when it ends (ANNOUNCERS openflow-configure-run)"),
    "sdn_v2.apps_version_test": ("code_repo",),
    "sdn_v2.apps_publish_preview": Nothing("reads a registered app version's record and draws what Publish would record; the confirm publishes"),
    "sdn_v2.apps_publish_confirm": ("code_repo",),
    # The operator's decision of 2026-11-10: a Draft added to the code repository, recorded in
    # its record and fetched, so the card and SDN › Apps read again.
    "sdn_v2.apps_draft_preview": Nothing("checks an uploaded folder and reads the code repository's branch now, drawing the commit Add would make; the confirm adds it"),
    "sdn_v2.apps_draft_confirm": ("code_repo",),
    # PHASE8_PLAN 17.1 S8 to S10: a flow operation, a response, a dismissal, the mode and the
    # loop: SDN's region (Flows and Responses) reads again.
    "sdn_v2.flow_confirm": ("sdn",),
    # C2904 (board lab9-sdn B): DHCP steering's flows and their records, read by SDN's region.
    "sdn_dhcp_v2.confirm": ("sdn",),
    "sdn_dhcp_v2.remove_confirm": ("sdn",),
    # P6: the confirm starts the job, which announces each step and its end itself
    # (ANNOUNCERS controller-deploy); the In progress chip reads again as the job starts.
    "sdn_v2.apps_confirm": ("controller_deploy", "in_progress"),
    "sdn_v2.response_confirm": ("sdn",),
    "sdn_v2.reapply_confirm": ("sdn",),
    # Lab 9 B2: a policy's flows through the same core; SDN's tabs (Flows, Policies) read again.
    "sdn_policies_v2.confirm": ("sdn",),
    "sdn_policies_v2.committed_confirm": ("sdn",),
    "sdn_policies_v2.committed_preview": Nothing("previews a committed policy's withdrawal or put-back in its card; the confirm sends; one the protected set refuses is recorded for a verified person and answers 409, and a refusal declares nothing (C656): History and History › Export read it when next loaded"),
    "sdn_policies_v2.draft": ("ai_calls",),
    "sdn_policies_v2.check": Nothing("checks a drafted policy again with the person's choice and draws it in the answer's slot; the confirm sends; one the protected set refuses is recorded for a verified person and answers 409, and a refusal declares nothing (C656): History and History › Export read it when next loaded"),
    "sdn_policies_v2.preview": Nothing("compiles and plans a checked policy in its card; the confirm sends; one the protected set refuses is recorded for a verified person and answers 409, and a refusal declares nothing (C656): History and History › Export read it when next loaded"),
    "sdn_v2.response_dismiss": ("sdn",),
    # Lab 9 B3 (board F): a link-failure card's verify or dismissal, and the capability matrix
    # read again, each redraw SDN › Responses.
    "sdn_v2.link_verify": ("sdn",),
    "sdn_v2.link_dismiss": ("sdn",),
    "sdn_v2.capabilities_read": ("sdn",),
    # C2313: a watching row made a response awaiting a person (its Needs attention row too).
    "sdn_v2.watch_propose": ("sdn",),
    "sdn_v2.mode_set": ("sdn",),
    "sdn_v2.declared_add": ("sdn",),
    "sdn_v2.declared_end": ("sdn",),
    "sdn_v2.policy_set": ("settings", "sdn"),
    "sdn_v2.loop_set": ("sdn",),
    # PHASE8_PLAN 17.1 S7: a person's Classify is one recorded AI call, and its answer is kept
    # with the response awaiting them (its proposed action can change).
    "sdn_v2.response_classify": ("ai_calls", "sdn"),
    # Lab 9 B1 (board I): SDN › Flows' Analyse this network. Collect now starts the read job
    # (which announces sdn when its snapshot is kept); Analyse is one recorded AI call, its
    # analysis kept as the network's latest; the planted-issue sheet is the network's own.
    "sdn_analyse_v2.collect": ("sdn",),
    "sdn_analyse_v2.ask": ("ai_calls", "sdn"),
    # Lab 9 B4: Analyse with the trace tool, up to two recorded calls and the send log's reads,
    # its analysis kept beside B1's.
    "sdn_analyse_v2.ask_tools": ("ai_calls", "sdn"),
    # Check this answer again: no call; the network's analysis record gains the re-check, and
    # the call's record of use a row (History's view of the call).
    "sdn_analyse_v2.recheck": ("ai_calls", "sdn"),
    "sdn_analyse_v2.planted_add": ("sdn",),
    "sdn_analyse_v2.planted_why": ("sdn",),
    # C2913: a planted issue corrected or taken off the sheet, the network's own record.
    "sdn_analyse_v2.planted_edit": ("sdn",),
    "sdn_analyse_v2.planted_remove": ("sdn",),
    # A card's Test keeps nothing, but the AI card's is one recorded call (Phase 8).
    "settings_v2.install_test": ("ai_calls",),
    "v2.monitoring_alert_explain": ("ai_calls",),
    "v2.monitoring_alert_history_evidence": ("alerts",),
    "v2.monitoring_alert_pack_rebuild": ("alerts",),
    "v2.monitoring_alerts_history_backfill_start": Nothing("starts Read Grafana's past in as a "
                                                           "job and answers at once; the job "
                                                           "records the transitions and "
                                                           "ANNOUNCES alerts when it ends "
                                                           "(ANNOUNCERS alert-backfill)"),
    "assistant_v2.ask": ("ai_calls", "reads", "assistant"),   # P7: recorded AI calls (or none: a gap), the reads they asked for, the person's turn started
    "assistant_v2.stop": ("assistant",),        # the chat: Stop on the person's own turn
    "assistant_v2.new": ("assistant",),         # the chat: New conversation (the old one kept)
    "assistant_v2.reopen": ("assistant",),      # the chat: a past conversation made current
    "v2.history_ask_metrics_words": ("ai_calls",),
    "v2.history_ask_logs_words": ("ai_calls",),
    "intent_v2.words": ("ai_calls",),
    # PHASE8_PLAN 16.11 item 3: a change record drafted is one recorded AI call, nothing else.
    "device_v2.deploy_change_record": ("ai_calls",),
    # PHASE8_PLAN 16.11 item 1: Was this right? and its review keep a verdict or a review.
    "ai_feedback_v2.say": ("ai_feedback",),
    "ai_feedback_v2.review": ("ai_feedback",),
    "settings_v2.install_ai_allow": ("settings",),
    "settings_v2.install_ai_off": ("settings",),
    # Settings › AI's background features (C1843): the switches are a setting.
    # Turning automatic AI troubleshooting on also takes a start line in each open incident the
    # person ticked (C3732): the incident pages' key; each job announces its own end.
    "settings_v2.ai_on": ("settings", "drift"),
    "settings_v2.ai_off": ("settings",),
    "settings_v2.ai_caps": ("settings",),
    # Gate 2 (C3769): Automatic starts investigations on open incidents (drift: the incident
    # pages and their rows draw "AI investigating").
    "settings_v2.ai_ts_level": ("settings", "drift"),
    "settings_v2.ai_ts_limits": ("settings",),
    "settings_v2.platforms_preview": Nothing("previews a map change from each list's last inventory; writes nothing"),
    "settings_v2.network_source_preview": Nothing("reads NetBox with proposed filters for the preview; writes nothing"),
    "settings_v2.network_create_preview": Nothing("checks a new network's name and the folder it derives; writes nothing"),
    "settings_v2.network_delete_preview": Nothing("counts what a network holds and where its data would go; writes nothing"),
    "netbox_v2.preview": Nothing("starts a dry run on a thread; the job announces netbox when it lands (ANNOUNCERS netbox-job)"),
    "remote_v2.publication": Nothing("reads what a first push would publish; writes nothing"),
    "settings_v2.records_store_preview": Nothing("counts a record store's lines in the files and the table for a move's preview; writes nothing"),
}


def mutating_endpoints(app) -> set:
    """Every endpoint with a mutating method, from the app's own map."""
    return {r.endpoint for r in app.url_map.iter_rules()
            if (r.methods or set()) & MUTATING_METHODS and r.endpoint != "static"}


def undeclared(app) -> list:
    """Mutating endpoints with no declaration: the finding this exists for."""
    return sorted(mutating_endpoints(app) - set(DECLARED))


def ghost_declarations(app) -> list:
    """Declarations for endpoints the app no longer serves."""
    return sorted(set(DECLARED) - mutating_endpoints(app))


def keys_in_use() -> set:
    """Keys a route declares or a reader job announces (C58): both are
    senders, and a panel subscribed to either hears it. `HISTORY_KEY` is sent with any write
    that meets History's sources (`with_history`)."""
    from modules import reader_job
    return ({k for v in DECLARED.values() if not isinstance(v, Nothing) for k in v}
            | {k for r in reader_job.readers() for k in r.invalidates}
            | {k for keys in ANNOUNCERS.values() for k in keys} | {HISTORY_KEY})


#: The key every open History page listens for (C2406): sent beside a write's own keys when
#: they meet a History source's (`history_sources.ANNOUNCED`).
HISTORY_KEY = "history"


def history_keys() -> frozenset:
    """Every key a History source's writers announce (`history_sources.ANNOUNCED`)."""
    from modules import history_sources
    return frozenset(k for keys in history_sources.ANNOUNCED.values() for k in keys)


def with_history(keys, by: str) -> list:
    """*keys* as a write announces them: with `HISTORY_KEY` beside them when they meet a
    History source's keys and *by* is no reader's re-read (`READER_BY`: a reader's run
    announces its value, not a record; one that records a row announces that row as a writer,
    e.g. `restarts.RECORD_ANNOUNCER`), so an open History page reads again once per write, never
    on a reader's timer."""
    keys = list(keys)
    if HISTORY_KEY not in keys and not str(by).startswith(READER_BY) \
            and set(keys) & history_keys():
        keys.append(HISTORY_KEY)
    return keys


def keys_for(endpoint: str) -> tuple:
    declared = DECLARED.get(endpoint)
    if declared is None or isinstance(declared, Nothing):
        return ()
    return tuple(declared)


#: The event name the page listens for. One name, read by the client
#: (static/js/nmas_invalidation.js) and pinned by a test against it.
ANNOUNCE_EVENT = "nmas_invalidate"

_emitter = None

#: The channel's heartbeat. The page names a dead socket when none arrives
#: for 2.5 intervals. 30 s is half the fastest reader's interval (60 s,
#: Grafana's rule evaluation): the channel is judged faster than the fastest
#: data it carries, so "live updates stopped" is drawn within 75 s.
HEARTBEAT_EVENT = "nmas_heartbeat"
HEARTBEAT_SECONDS = 30


#: When this process last SENT a heartbeat and an announcement (and its keys): the app's half
#: of a stall's record (C2003, `stall_capture.server_view`). Process memory, never a store.
_last = {"server_last_heartbeat_at": "", "server_last_announce_at": "",
         "server_last_announce_keys": []}


#: How many changes this process has seen (C1262): each announcement, and each mutating route's
#: declared invalidation. Every one of them is also handed to Needs attention's background store
#: (`attention_store.mark`, C3166), which recomputes the sources its keys touch. Process memory.
_generation = [0]


def _changed(keys, by: str) -> None:
    """A change under *keys*, announced or declared by a route: counted, and handed to Needs
    attention's background store, which marks the sources those keys move (debounced, so a
    burst is one recompute). A store that cannot take it is logged, never raised: the change
    itself happened, and the store's own cadence reads the source again."""
    _generation[0] += 1
    try:
        from modules import attention_store
        attention_store.mark(keys, by)
    except Exception as exc:                            # noqa: BLE001 (the change still stands)
        log.error("invalidation: Needs attention's store did not take %s from %s: %s",
                  list(keys), by, exc)
    # And History's held reads (C3166, the timeline index): the sources the keys touch.
    try:
        from modules import history_index
        history_index.mark(keys, by)
    except Exception as exc:                            # noqa: BLE001 (its cadence reads it)
        log.error("invalidation: History's index did not take %s from %s: %s",
                  list(keys), by, exc)


def generation() -> int:
    return _generation[0]


def last_emits() -> dict:
    """A copy of when this process last sent a heartbeat and an announcement ("" for never)."""
    return {k: (list(v) if isinstance(v, list) else v) for k, v in _last.items()}


def heartbeat_message() -> dict:
    return {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "interval_seconds": HEARTBEAT_SECONDS}


def heartbeat_loop(sleep, beats: int = None) -> int:
    """Send the heartbeat for ever (or *beats* times, for tests). A beat that
    cannot be sent is logged and the loop goes on: the page names the
    silence, which is the point. Returns the beats sent."""
    sent, n = 0, 0
    while beats is None or n < beats:
        n += 1
        sleep(HEARTBEAT_SECONDS)
        try:
            if _emitter is None:
                raise RuntimeError("no emitter")
            msg = heartbeat_message()
            _emitter(HEARTBEAT_EVENT, msg)
            _last["server_last_heartbeat_at"] = msg["at"]
            sent += 1
        except Exception as exc:                        # noqa: BLE001
            log.error("heartbeat not sent: %s; open pages will mark themselves "
                      "as not updating", exc)
    return sent


def set_emitter(emit) -> None:
    """The app hands over its socket's emit once, at import (no thread)."""
    global _emitter
    _emitter = emit


#: How a reader names itself announcing (`reader_job.announce_via_page`): never a wake.
READER_BY = "reader:"


def announce(keys, by: str, ok: bool = True) -> dict:
    """Tell every open page that the data under *keys* changed, and who
    changed it. Raises when it cannot: the caller counts it (a reader counts
    a failed announcement and keeps its value), and nothing pretends it was
    heard. The message carries key NAMES only, never data, because it goes
    to every connection. A write's keys meeting History's carry `HISTORY_KEY` too
    (`with_history`): a message to pages only, so the store and the readers woken hear the
    data keys alone."""
    keys = list(keys)
    unknown = [k for k in keys if k not in VOCABULARY]
    if not keys or unknown:
        raise ValueError(f"announce({by!r}): keys outside the vocabulary: {unknown or 'none given'}")
    if _emitter is None:
        raise RuntimeError("no emitter: announcements need the app's socket, and this process "
                           "has none")
    # Counted, and handed to Needs attention's store, before it is sent (C3166).
    _changed(keys, by)
    msg = _emit(with_history(keys, by), by, ok)
    # C539: a job that changed a store re-reads, at once, each reader that reports on it, so a
    # Needs attention row it resolved clears for every viewer. A READER's own announcement
    # wakes nothing: it changed no store, and some readers announce keys the wake table holds
    # (baseline-usability announces `baselines`, which wakes it), so waking on it would loop.
    if not str(by).startswith(READER_BY):
        from modules import reader_wakes
        reader_wakes.wake(keys, by)
    return msg


def _emit(keys: list, by: str, ok: bool = True, skip_sid: str = "") -> dict:
    """The one send of an announcement to every open page (`announce`, `announce_history`,
    `_tell_other_pages`), the page whose socket is *skip_sid* left out when one is named: the
    message, kept as this process's last (`last_emits`)."""
    if _emitter is None:
        raise RuntimeError("no emitter: announcements need the app's socket, and this process "
                           "has none")
    msg = {"keys": list(keys), "by": by, "ok": bool(ok),
           "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if skip_sid:
        _emitter(ANNOUNCE_EVENT, msg, skip_sid=skip_sid)
    else:
        _emitter(ANNOUNCE_EVENT, msg)
    _last.update(server_last_announce_at=msg["at"], server_last_announce_keys=msg["keys"])
    # C58: what this request has told every page already (a commit's own announcement), so its
    # route's keys are not told to them again after it (`_tell_other_pages`).
    from flask import g, has_request_context
    if has_request_context() and not skip_sid:
        g.nmas_told_every_page = set(getattr(g, "nmas_told_every_page", set())) | set(keys)
    return msg


def announce_history(by: str) -> bool:
    """Tell every open History page that a record landed, *by* the write that landed it (a
    route's, whose own keys reached only the page that posted; a reader's recorded row):
    whether it was sent. A message to pages only: it changes no store, so it marks and wakes
    nothing. A process with no socket (a test, a script) has nobody to tell; any other
    failure is logged, and History shows the row when it is next drawn."""
    try:
        _emit([HISTORY_KEY], by)
        return True
    except RuntimeError:
        return False
    except Exception as exc:                            # noqa: BLE001 (the write stands)
        log.warning("invalidation: History's record from %s was not announced: %s", by, exc)
        return False


#: The request header naming the posting page's socket (static/js/nmas_invalidation.js sets it
#: on a page's own writes), so a write's keys told to every other page leave out the one its
#: answer's header already reached (C58).
SOCKET_HEADER = "X-NMAS-Socket"
#: A socket's id as Socket.IO makes it; anything else names no socket and is ignored.
_SID_SHAPE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _tell_other_pages(keys, by: str, sid: str = "") -> list:
    """C58's last member: a route's keys reached only the page that posted (its answer's
    header), so another browser's page showed the data as before until something else
    refreshed it. Every other open page now hears the write's keys, the posting page's socket
    (*sid*, when its request named one) left out; a key a reader the write wakes announces
    itself (`reader_wakes.readers_for`, each reader's own `invalidates`) is left to that
    reader, which announces it once its value is read again, and History's key is left to
    `announce_history`, which tells every History page once per write; a key this request
    announced to every page already (a commit's own announcement) is not told again. The keys
    told; [] when
    none is left or the process has no socket (a test, a script)."""
    from modules import reader_job, reader_wakes

    woken = set(reader_wakes.readers_for(keys))
    reannounced = {k for r in reader_job.readers() if r.name in woken for k in r.invalidates}
    from flask import g, has_request_context
    already = set(getattr(g, "nmas_told_every_page", set())) if has_request_context() else set()
    told = [k for k in keys if k not in reannounced and k != HISTORY_KEY and k not in already]
    if not told or _emitter is None:
        return []
    _emit(told, by, skip_sid=sid if _SID_SHAPE.match(sid or "") else "")
    return told


#: The request's `flask.g` attribute holding what a refused press still recorded (C3040).
_RECORDED_ATTR = "nmas_recorded_while_refused"
#: Of those, the keys an open page hears from a refusal: the AI chip, its spend panel and
#: History hear `ai_calls`; History alone hears `HISTORY_KEY`. No region that draws a
#: refusal's reason hears either (C656).
_HEARD_FROM_A_REFUSAL = ("ai_calls", HISTORY_KEY)


def recorded_while_refused(*keys) -> None:
    """A record this request wrote under *keys* (an AI call's row, `ai_calls`; a protected-flow
    refusal kept as its person's press, `sdn`), told even when its answer is a refusal (C3040:
    a 4xx announces nothing, on purpose, so History › Export and the AI chip showed it only at
    their next load). Outside a request it does nothing: a job's own records are announced by
    the job."""
    from flask import g, has_request_context

    if has_request_context():
        got = list(getattr(g, _RECORDED_ATTR, []))
        setattr(g, _RECORDED_ATTR, got + [k for k in keys if k in VOCABULARY and k not in got])


def _refused_but_recorded(response, endpoint: str):
    """A refusal's answer, telling what it recorded and nothing else: History's index marks the
    sources *keys* touch, and the page that posted and every open History page hear only
    `_HEARD_FROM_A_REFUSAL`, never the route's own keys (C656: they redraw the region showing
    the refusal's reason, wiping it). A refusal that recorded nothing is answered as ever."""
    from flask import g

    keys = list(getattr(g, _RECORDED_ATTR, []))
    if not keys:
        return response
    try:
        from modules import history_index
        history_index.mark(keys, endpoint)
    except Exception as exc:                            # noqa: BLE001 (the record stands)
        log.error("invalidation: History's index did not take %s from %s: %s", keys,
                  endpoint, exc)
    heard = [k for k in keys if k in _HEARD_FROM_A_REFUSAL] + [HISTORY_KEY]
    response.headers[HEADER] = ",".join(dict.fromkeys(heard))
    announce_history(endpoint)
    return response


def install(app) -> None:
    """Attach the declaration to every response of a declared route."""

    @app.after_request
    def _declare_invalidations(response):
        from flask import request

        # By METHOD as well as endpoint: one Flask endpoint can serve both a
        # read and a write (`monitoring_config` is GET and POST), and keying
        # on the endpoint alone made every READ of that panel announce an
        # invalidation and changed its response (found measuring payloads
        # for 7.0 (3); a read-only endpoint could not show it).
        if request.method not in MUTATING_METHODS:
            return response
        # An identity refusal is made by the gate BEFORE any view runs, so
        # nothing can have changed, and a refusal announcing an invalidation
        # is a claim about a write that did not happen (found by the payload
        # check, whose fixture was refused and carried `invalidates`).
        # C656: nor does any other refusal (4xx, 5xx): it wrote nothing, and its keys made the
        # page redraw the region that was showing the refusal's reason, wiping it.
        if response.status_code >= 400:
            return _refused_but_recorded(response, request.endpoint or "")
        keys = keys_for(request.endpoint or "")
        if not keys:
            return response
        response.headers[HEADER] = ",".join(keys)
        # C1262: a write this route made stands as a change, as an announcement does; Needs
        # attention's store recomputes the sources its keys move (C3166), so a fix made through
        # Mercury clears its row within one debounce.
        _changed(keys, request.endpoint or "")
        # C539: the readers whose answer this route's write changes are read again at once.
        from modules import reader_wakes
        reader_wakes.wake(keys, request.endpoint or "")
        # C58: every other open page hears the write's keys, the posting page left out.
        try:
            _tell_other_pages(keys, request.endpoint or "",
                              request.headers.get(SOCKET_HEADER, ""))
        except Exception as exc:                        # noqa: BLE001 (the write stands)
            log.warning("invalidation: %s's keys were not told to other pages: %s",
                        request.endpoint, exc)
        # C2406: the header reaches only the page that posted; a write that lands a History
        # record is told to every open History page.
        if HISTORY_KEY in with_history(keys, request.endpoint or ""):
            announce_history(request.endpoint or "")
        if response.mimetype == "application/json" and not response.direct_passthrough:
            try:
                body = json.loads(response.get_data(as_text=True))
            except ValueError:
                return response
            if isinstance(body, dict) and "invalidates" not in body:
                body["invalidates"] = list(keys)
                response.set_data(json.dumps(body))
        return response
