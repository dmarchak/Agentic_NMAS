"""The manual (NSOT_GUI_BRIEF section 10 and 10a; the operator, 2026-10-02).

Markdown in ``docs/manual/``, versioned with the code, rendered at
``/v2/help/<page>`` and, one section at a time, in the frame's side help panel
that every screen's info link opens. ONE source: the panel and the page render
the same file, never a second copy of the words.

**The renderer is a small, strict subset, written here** rather than
Python-Markdown: no Markdown library is on the deployment host or in
``requirements.lock``, and adding one is a host step (apt, then the lock
regenerated there, C37 and C40) that would hold the manual hostage to it. The
files are plain Markdown, so moving to Python-Markdown later changes no file.
What it renders: ``#``-``###`` headings (each an anchor), paragraphs, ``-`` and
``1.`` lists (one nested level), fenced code, inline code, ``**bold**``,
``*emphasis*``, links to another manual page or an app path, and a diagram line
``![description](diagrams/<name>.svg)``. Everything else is TEXT: every
character is escaped, there is no raw HTML, so the manual cannot inject markup.
A link of any other form is refused, so a typo cannot ship (the checks in
``tests/test_manual.py`` render every page).

**What the manual must cover is declared here and checked**: every sidebar
destination and device-page tab has a Screens page (``SCREENS``), every
operation has a How it works page (``OPERATIONS``), and an operation whose code
declares its steps has each step named in its page.
"""

import html
import importlib
import logging
import os
import re

log = logging.getLogger(__name__)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANUAL_DIR = os.path.join(ROOT, "docs", "manual")

#: Every page, in the Help navigation's order: (slug, title, group, file).
#: The slug is the URL (``/v2/help/<slug>``); "about" is the installation page.
H = "How it works"
PAGES = (
    ("getting-started", "The model: intent, saved config, device", "Getting started", "getting-started.md"),
    ("third-party", "Third-party components and their licences", "Getting started", "third-party.md"),
    ("deploy", "Deploy a change", H, "how-it-works/deploy.md"),
    ("capture", "Save running config and Save all configs", H, "how-it-works/capture.md"),
    ("restore", "Restore and re-apply a fleet snapshot", H, "how-it-works/restore.md"),
    ("removal", "Remove lines", H, "how-it-works/removal.md"),
    ("revert-retry", "Revert or retry after a rollback", H, "how-it-works/revert-retry.md"),
    ("rotate", "Rotate a credential", H, "how-it-works/rotate.md"),
    ("persist", "Persist", H, "how-it-works/persist.md"),
    ("save", "Save to startup and as saved config", H, "how-it-works/save.md"),
    ("seed", "Start intent from saved config", H, "how-it-works/seed.md"),
    ("fleet-change", "Plan a shared settings change", H, "how-it-works/fleet-change.md"),
    ("read-account-rollout", "Roll out the read-only account", H,
     "how-it-works/read-account-rollout.md"),
    ("read-account-probe", "Probe the read-only account", H,
     "how-it-works/read-account-probe.md"),
    ("onboard", "Onboard a device", H, "how-it-works/onboard.md"),
    ("adopt", "Adopt a device", H, "how-it-works/adopt.md"),
    ("retire", "Retire a device", H, "how-it-works/retire.md"),
    ("drift-check", "Check drift", H, "how-it-works/drift-check.md"),
    ("netbox-import", "Import into NetBox, or remove", H, "how-it-works/netbox-import.md"),
    ("breakglass-export", "Export the emergency access backup", H, "how-it-works/breakglass-export.md"),
    ("publish-remote", "Publish to the remote: push and verify", H, "how-it-works/publish-remote.md"),
    ("monitoring-templates", "Apply a monitoring template", H, "how-it-works/monitoring-templates.md"),
    ("update", "Update the app", H, "how-it-works/update.md"),
    ("edit-intent", "Edit a device's intent", H, "how-it-works/edit-intent.md"),
    ("approve-template", "Approve a template", H, "how-it-works/approve-template.md"),
    ("bring-template", "Bring in a shipped template", H, "how-it-works/bring-template.md"),
    ("edit-template", "Edit a template", H, "how-it-works/edit-template.md"),
    ("reload", "Reload a device", H, "how-it-works/reload.md"),
    ("restore-intent", "Restore a device to its intent", H, "how-it-works/restore-intent.md"),
    ("keep-device", "Keep a device as it runs", H, "how-it-works/keep-device.md"),
    ("rekey", "Accept a device's new SSH host key", H, "how-it-works/rekey.md"),
    ("set-secret-value", "Set a secret reference's value", H, "how-it-works/set-secret-value.md"),
    ("dhcp-reservation", "Reserve an address: add, change or remove a DHCP reservation", H,
     "how-it-works/dhcp-reservation.md"),
    ("dhcp-subnet", "Change a DHCP subnet: its pool, options and lease times", H,
     "how-it-works/dhcp-subnet.md"),
    ("dhcp-exclusion", "Exclude addresses from a DHCP pool", H,
     "how-it-works/dhcp-exclusion.md"),
    ("dhcp-lease-release", "Release a DHCP lease", H, "how-it-works/dhcp-lease-release.md"),
    ("decline-section", "Decline a monitoring section on one device", H,
     "how-it-works/decline-section.md"),
    ("show-commands", "Show commands: ask devices read-only commands", H,
     "how-it-works/show-commands.md"),
    ("logging-path", "Test the logging path", H, "how-it-works/logging-path.md"),
    ("reveal-log-line", "Reveal a log line", H, "how-it-works/reveal-log-line.md"),
    ("alert-evidence", "An alert's evidence pack", H, "how-it-works/alert-evidence.md"),
    ("alert-history", "Alert history: past alerts and their evidence", H,
     "how-it-works/alert-history.md"),
    ("ask-in-words", "Ask in words: a question fills the metrics builder", H,
     "how-it-works/ask-in-words.md"),
    ("intent-in-words", "Change it in words: a sentence drafts an intent change", H,
     "how-it-works/intent-in-words.md"),
    ("path-trace", "A path trace: the path packets take", H, "how-it-works/path-trace.md"),
    ("sdn-trace", "A flow-table trace: a packet through an SDN fabric", H,
     "how-it-works/sdn-trace.md"),
    ("sdn-analyse", "Analyse this network: what is abnormal in an SDN fabric", H,
     "how-it-works/sdn-analyse.md"),
    ("history-export", "History › Export: the two logs", H, "how-it-works/history-export.md"),
    ("sdn-analyse-tools", "Analyse with the trace tool: the analyst asking Mercury for reads", H,
     "how-it-works/sdn-analyse-tools.md"),
    ("privileged", "Run a privileged command (Tier 2)", H, "how-it-works/privileged.md"),
    ("heal-proposal", "Approve or decline a self-healing proposal", H,
     "how-it-works/heal-proposal.md"),
    ("heal", "Self-healing: a device restored to its intent", H, "how-it-works/heal.md"),
    ("heal-batch", "Turn on self-healing and fix all, and the control strip", H,
     "how-it-works/heal-batch.md"),
    ("fault-drill", "Declare a fault drill", H, "how-it-works/fault-drill.md"),
    ("planned-restart", "Declare a planned restart", H, "how-it-works/planned-restart.md"),
    ("incident-timeline", "An incident's timeline and its time to repair", H,
     "how-it-works/incident-timeline.md"),
    ("fixit-troubleshoot",
     "AI troubleshooting: Start, Approve, Modify, Deny and Hand over", H,
     "how-it-works/fixit-troubleshoot.md"),
    ("notifications", "Notifications: how a team is told", H,
     "how-it-works/notifications.md"),
    ("diagnose", "Diagnose: a runbook's reads, ranked into hypotheses", H,
     "how-it-works/diagnose.md"),
    ("plans", "A plan of operations, approved once", H, "how-it-works/plans.md"),
    ("telemetry-resubscribe", "Re-subscribe a lost telemetry stream", H,
     "how-it-works/telemetry-resubscribe.md"),
    ("errdisable-recover", "Recover an err-disabled interface", H,
     "how-it-works/errdisable-recover.md"),
    ("controller-app-deploy", "Deploy apps to an SDN controller", H,
     "how-it-works/controller-app-deploy.md"),
    ("nsot-export", "Commit a network's NSOT export", H, "how-it-works/nsot-export.md"),
    ("hosts-found", "Add the hosts found to NetBox", H, "how-it-works/hosts-found.md"),
    ("app-publish", "Publish an app version: run its tests, and review it", H,
     "how-it-works/app-publish.md"),
    ("code-repository", "A network's code repository: set it, and fetch it", H,
     "how-it-works/code-repository.md"),
    ("draft-write", "Add an app to the code repository as a Draft", H,
     "how-it-works/draft-write.md"),
    ("dhcp-steering", "Steer DHCP to the network's server", H, "how-it-works/dhcp-steering.md"),
    ("sdn-flows", "Change an SDN switch's flows, and respond to a threat", H,
     "how-it-works/sdn-flows.md"),
    ("sdn-policy", "An SDN policy in words: the intent controller", H,
     "how-it-works/sdn-policy.md"),
    ("openflow-config", "Configure a switch's OpenFlow from NetBox", H,
     "how-it-works/openflow-config.md"),
    ("settings-switch", "Inherit or stand alone: switch a network's settings", H,
     "how-it-works/settings-switch.md"),
    ("records-database", "The records database: save, test, replace its password", H,
     "how-it-works/records-database.md"),
    ("installation-settings", "The installation's settings: save, test, tokens, NetBox writes", H,
     "how-it-works/installation-settings.md"),
    ("ai-background", "Turn a background AI feature on or off for a network", H,
     "how-it-works/ai-background.md"),
    ("ai-feedback", "Was this right? on an AI answer, and the review of answers said wrong", H,
     "how-it-works/ai-feedback.md"),
    ("change-record", "A change record drafted from the deploy preview", H,
     "how-it-works/change-record.md"),
    ("assistant", "The assistant: how to do something, from the manual", H,
     "how-it-works/assistant.md"),
    ("background-checks", "Background checks: how the pages stay current", H,
     "how-it-works/background-checks.md"),
    ("drift", "Drift", "Concepts", "concepts/drift.md"),
    ("baselines", "How a fleet snapshot is earned", "Concepts", "concepts/baselines.md"),
    ("merge-and-mode-b", "Merge-only, and removing lines", "Concepts", "concepts/merge-and-mode-b.md"),
    ("credentials-lifecycle", "Credentials: rotate and persist", "Concepts",
     "concepts/credentials-lifecycle.md"),
    ("testing", "Run the tests and their coverage", "Concepts", "concepts/testing.md"),
    ("needs-attention", "Needs attention", "Screens", "screens/needs-attention.md"),
    ("incidents", "Incidents", "Screens", "screens/incidents.md"),
    ("incident", "An incident's page", "Screens", "screens/incident.md"),
    ("fixes", "Fixes", "Screens", "screens/fixes.md"),
    ("self-healing", "Self-healing", "Screens", "screens/self-healing.md"),
    ("devices", "Devices", "Screens", "screens/devices.md"),
    ("onboard-discovered", "Onboard devices: Discovered", "Screens",
     "screens/onboard-discovered.md"),
    ("device-page", "The device page", "Screens", "screens/device-page.md"),
    ("history", "History", "Screens", "screens/history.md"),
    ("monitoring", "Monitoring", "Screens", "screens/monitoring.md"),
    ("topology", "Topology", "Screens", "screens/topology.md"),
    ("sdn", "SDN", "Screens", "screens/sdn.md"),
    ("sdn-switches", "SDN › Switches", "Screens", "screens/sdn-switches.md"),
    ("sdn-policies", "SDN › Policies", "Screens", "screens/sdn-policies.md"),
    ("show-commands-screen", "Show commands", "Screens", "screens/show-commands.md"),
    ("logs", "Logs", "Screens", "screens/logs.md"),
    ("dhcp", "DHCP", "Screens", "screens/dhcp.md"),
    ("intent-layers", "Intent (shared settings)", "Screens", "screens/intent-layers.md"),
    ("templates", "Templates", "Screens", "screens/templates.md"),
    ("netbox", "NetBox", "Screens", "screens/netbox.md"),
    ("credentials", "Credentials", "Screens", "screens/credentials.md"),
    ("settings", "Settings", "Screens", "screens/settings.md"),
    ("settings-ai", "Settings › AI", "Screens", "screens/settings-ai.md"),
    ("system-health", "Settings › System health", "Screens", "screens/system-health.md"),
    ("recently-cleared", "Recently cleared", "Screens", "screens/recently-cleared.md"),
    ("help", "Help", "Screens", "screens/help.md"),
)
GROUPS = ("Getting started", "How it works", "Concepts", "Screens")

#: Pages whose action or screen is still on TODAY'S app (the redesign has not carried it
#: yet). Help's index marks each, so a person knows where to go (the operator, 2026-10-02:
#: onboarding's page existed and nothing said its action lived on today's app). A page
#: leaves this set in the commit that builds its screen in v2.
#: Held to that by tests/test_manual.py: no page here has a v2 control (`data-op="<slug>"`),
#: and no Screens page here is a v2 sidebar destination (`SCREENS`).
#: (C644, 2026-10-10: twelve operations built on v2 and the NetBox screen were still marked.)
#: (2026-10-15: drift-check left with today's Drift tab; its Check now is Diagnostics'.)
#: (2026-10-15, P7-19: logs and dhcp left. Both are v2 sidebar screens, Logs since C675 and
#: DHCP since C529, and stayed marked because the check read operations' controls only.)
ON_TODAYS_APP = frozenset()

#: Every sidebar destination (its label in ``templates/v2/base.html``) and the
#: Screens page it opens.
SCREENS = {
    "Needs attention": "needs-attention", "Devices": "devices", "History": "history",
    # Board T's Troubleshooting section (provisional, operator review pending). Self-healing
    # left the sidebar (the operator, 2026-11-28: it only opened Settings' Self-healing tab,
    # whose section is on the Settings page).
    "Incidents": "incidents", "Fixes": "fixes",
    "Monitoring": "monitoring", "Topology": "topology", "SDN": "sdn", "Show commands": "show-commands-screen", "Logs": "logs", "DHCP": "dhcp", "Intent": "intent-layers", "Templates": "templates",
    "NetBox": "netbox", "Credentials": "credentials", "Help": "help", "Settings": "settings",
    # The sidebar's destinations and sub-items on the fork (C4452, docs/UX_FORK.md,
    # modules/nav.py): each opens a page above, so each names that page. The names above stay
    # while pages still call themselves by them (step 3, the words, settles each).
    "Home": "needs-attention", "Map": "topology", "Configuration": "intent-layers",
    "Activity": "history", "Services": "dhcp", "All devices": "devices",
    "Run commands": "show-commands-screen", "Dashboards": "monitoring", "Explore": "history",
    "Fleet snapshots": "history", "General": "settings", "System health": "system-health",
    # The fork's step 9c (board self-healing): Incidents › Self-healing, one control panel.
    "Self-healing": "self-healing",
}

#: Every device-page tab (``routes/device_v2.TABS``) and its anchor on the
#: device page's Screens page.
DEVICE_TABS = {
    "overview": "overview", "intent": "intent", "history": "history-tab",
    "monitoring": "monitoring-tab", "logs": "logs-tab", "netbox": "netbox-tab",
    "neighbours": "neighbours", "ask": "ask-the-device",
}

#: Every operation and the code that declares its steps: ``(module, attribute)``,
#: whose value is a sequence of step keys (or of ``(key, words)`` pairs), each of
#: which its page must name. ``None`` with a reason where the code declares no
#: step list yet: the stepper work (brief 10a) adds one, and this list only
#: shrinks (``UNDECLARED_CEILING`` in the test).
OPERATIONS = {
    "deploy": ("modules.pipeline", "STAGE_NAMES"),
    "capture": None,
    "restore": ("modules.pipeline", "STAGE_NAMES"),
    "removal": ("modules.pipeline", "STAGE_NAMES"),
    "rotate": ("modules.nsot.rotate_op", "STEPS"),
    "scheduled-rotation": ("modules.nsot.scheduled_rotation", "STEPS"),
    "persist": ("modules.nsot.persist_op", "STEPS"),
    "seed": None,
    "onboard": ("modules.nsot.onboard", "STEPS"),
    "onboard-phase-two": ("modules.nsot.onboard", "PHASE_TWO_STEPS"),
    "onboard-ztp": ("modules.nsot.onboard", "ZTP_STEPS"),
    "adopt": ("modules.nsot.adopt", "APPLY_STEPS"),
    "retire": ("modules.nsot.retire", "STEPS"),
    "dhcp-lease-release": ("modules.dhcp_leases", "STEPS"),
    "monitoring-templates": ("modules.pipeline", "STAGE_NAMES"),
    "update": ("modules.update_op", "STEPS"),
    "settings-switch": ("modules.list_settings", "SWITCH_STEPS"),
    "records-database": ("modules.installation_settings", "SAVE_STEPS"),
    "records-database-test": ("modules.records_db", "TEST_STEPS"),
    "records-database-replace": ("modules.installation_settings", "REPLACE_STEPS"),
    "network-create": ("modules.network_admin", "CREATE_STEPS"),
    "network-source": ("modules.network_source", "STEPS"),
    "network-delete": ("modules.network_admin", "DELETE_STEPS"),
    "records-store-move": ("modules.records_migrate", "MOVE_STEPS"),
    "records-store-back": ("modules.records_migrate", "BACK_STEPS"),
    "fault-drill": ("modules.fault_drills", "STEPS"),
    "planned-restart": ("modules.restarts", "DECLARE_STEPS"),
    "installation-settings": ("modules.installation_settings", "CARD_SAVE_STEPS"),
    "installation-settings-replace": ("modules.installation_settings", "CARD_REPLACE_STEPS"),
    "netbox-writes-off": ("modules.installation_settings", "WRITES_OFF_STEPS"),
    "drift-schedule": ("modules.installation_diagnostics", "DRIFT_STEPS"),
    "record-decision": ("modules.installation_settings", "RATIFY_STEPS"),
    "platform-map": ("modules.platform_maps", "SAVE_STEPS"),
    "path-trace": ("modules.path_trace", "STEPS"),
    # Board D of docs/boards/sdn-trace.html (C2578): Path… on the Flow tables layer.
    "sdn-trace": ("modules.sdn_trace_page", "STEPS"),
    # Lab 9 B1 (board I of docs/boards/lab9-sdn.html): Analyse this network on SDN › Flows.
    "sdn-analyse": ("modules.sdn.analyst", "STEPS"),
    "history-export": ("modules.history_export", "STEPS"),
    # Lab 9 B4 (board I's alternative): Analyse with the trace tool, the read loop over the
    # kept snapshot.
    "sdn-analyse-tools": ("modules.ai.sdn_analyst_tools", "STEPS"),
    "edit-intent": ("modules.nsot.intent_edit", "STEPS"),
    # Board R: the read-only account's rollout through the batch deploy.
    "read-account-rollout": ("modules.nsot.read_account", "STEPS"),
    "read-account-probe": ("modules.nsot.read_account_op", "STEPS"),
    "approve-template": ("modules.nsot.approve_op", "STEPS"),
    "bring-template": ("modules.nsot.template_bring", "STEPS"),
    "edit-template": ("modules.nsot.template_edit", "STEPS"),
    "template-bindings": ("modules.nsot.template_bindings", "STEPS"),
    "reload": ("modules.nsot.reload_op", "STEPS"),
    "restore-intent": ("modules.nsot.restore_intent", "STEPPER"),
    "keep-device": ("modules.nsot.keep", "STEPS"),
    "rekey": ("modules.nsot.rekey_op", "STEPS"),
    "dhcp-reservation": ("modules.dhcp_reservations", "STEPS"),
    "dhcp-subnet": ("modules.dhcp_subnets", "STEPS"),
    "dhcp-exclusion": ("modules.dhcp_exclusions", "STEPS"),
    "decline-section": ("modules.nsot.decline", "STEPS"),
    "show-commands": ("modules.nsot.reads", "STEPS"),
    "logging-path": ("modules.nsot.logging_path", "STEPS"),
    "reveal-log-line": ("modules.log_reveal", "STEPS"),
    "alert-explain": ("modules.ai.explain_answers", "STEPS"),
    "alert-history": ("modules.alert_history", "BUILD_STEPS"),
    "alert-rebuild": ("modules.alert_history", "REBUILD_STEPS"),
    "ask-in-words": ("modules.ai.nl_query", "STEPS"),
    "intent-in-words": ("modules.ai.intent_words", "STEPS"),
    "privileged": ("modules.nsot.privileged", "STEPS"),
    # Board H, H5 and H9 (artboard E): a self-healing proposal approved by its hash, or declined.
    "heal-proposal": ("modules.heal.propose", "STEPS"),
    # The incident page's Fixing it (the operator's R1, 2026-11-14): a plan's preflight, and
    # Approve, Modify, Deny, Ask the AI again and Start AI troubleshooting.
    "fixit-troubleshoot": ("modules.fixit.section", "STEPS"),
    # The fix-it plan's S5: Troubleshoot with AI, one investigation a person's press asks for.
    "fixit-ai": ("modules.ai.fixit_troubleshoot", "STEPS"),
    "sdn-flows": ("modules.sdn.flow_ops", "STEPS"),
    # Lab 9 Objective B2 (board lab9-sdn E): a policy in words, the intent controller.
    "sdn-policy": ("modules.sdn.policy_intent", "STEPS"),
    # Lab 9 Objective 2 (C2902): a switch's OpenFlow configuration from the NSOT export.
    "openflow-config": ("modules.sdn.openflow_config", "CLI_STEPS"),
    # C2904 (board lab9-sdn B): DHCP steering, compiled from the NSOT, one plan per switch.
    "dhcp-steering": ("modules.sdn.dhcp_steer", "STEPS"),
    # P6 (board controller-app-deploy): a controller's apps deployed as one operation.
    "controller-app-deploy": ("modules.apps.deploy_op", "STEPS"),
    # C2777 (board nsot-export): a network's NSOT export committed as one operation.
    "nsot-export": ("modules.nsot.export_op", "STEPS"),
    # C2973 (board "Hosts found"): the end hosts the network shows, added to NetBox.
    "hosts-found": ("modules.nsot.hosts_op", "STEPS"),
    # The SDN design revision 7, 11c.2 and 11c.3 (board code-repository): a fetch.
    "code-repository": ("modules.coderepo", "STEPS"),
    # C2854 (board app-publish): a version's publication.
    "app-publish": ("modules.apps.publish_op", "STEPS"),
    # The operator's decision of 2026-11-10 (board authoring-from-words F): a Draft added.
    "draft-write": ("modules.apps.draft_write", "STEPS"),
    # PHASE8_PLAN 17.1 S7: Classify a detection with AI, on the same page as the response.
    "sdn-classify": ("modules.sdn.closed_loop", "CLASSIFY_STEPS"),
    "save": ("modules.nsot.save_op", "STEPS"),
    "template-coverage": ("modules.nsot.template_coverage", "STEPS"),
    # Out-of-band ZTP (LAB9_PLAN.md section 8): the console survey and kick-start, on
    # onboarding's page; a console-server port's record and key, and its re-key.
    "console-survey": ("modules.nsot.console_ztp", "SURVEY_STEPS"),
    "console-kickstart": ("modules.nsot.console_ztp", "KICKSTART_STEPS"),
    "oob-onboard": ("modules.nsot.oob_onboard", "STEPS"),
    "console-server-port": ("modules.nsot.console_servers", "SAVE_STEPS"),
    "console-server-key": ("modules.nsot.console_keys", "STEPS"),
    "console-server-rekey": ("modules.nsot.console_rekey", "STEPS"),
    # Settings › AI (board AI3b, C1843): turning a background AI feature on for a network.
    "ai-background": ("modules.ai.settings_view", "TURN_ON_STEPS"),
    # PHASE8_PLAN 16.11 item 1 (board FB): Was this right? under every AI answer, and its review.
    "ai-feedback": ("modules.ai.feedback", "STEPS"),
    # PHASE8_PLAN 16.11 item 3 (board CR): a change record drafted in the deploy preview.
    "change-record": ("modules.ai.change_record", "STEPS"),
    # Card P7, stage 1 (board P7): the toolbar assistant's answer from the manual.
    "assistant": ("modules.ai.assistant", "STEPS"),
    # C1909: both ends of a link deployed as one change, on the deploy page.
    "paired-deploy": ("modules.nsot.paired_deploy", "STEPS"),
    # C235 (board H-S): a value typed for a secret reference, on the Intent tab.
    "set-secret-value": ("modules.nsot.secret_refs", "STEPS"),
    # Board H's amendment, H16 (artboards I and J): Diagnose…, each runbook's steps.
    "diagnose": ("modules.heal.diagnose", "STEPS"),
    "diagnose-reach": ("modules.heal.diagnose_reach", "STEPS"),
    # C2828: the lost-stream runbook self-healing runs on a lost telemetry stream.
    "diagnose-stream": ("modules.heal.diagnose_stream", "STEPS"),
    # C2838: re-subscribe a lost telemetry stream, and its one-step Re-add the receiver.
    "telemetry-resubscribe": ("modules.heal.resubscribe", "STEPS"),
    "telemetry-readd": ("modules.heal.resubscribe", "READD_STEPS"),
    # C3078: the re-subscribe with the collector step, on the same page.
    "telemetry-collector-resubscribe": ("modules.heal.resubscribe", "COLLECTOR_STEPS"),
    # The collector step alone, a plan's step (2026-11-16), on the same page.
    "telemetry-collector-close": ("modules.heal.resubscribe", "CLOSE_STEPS"),
    # G7 (C3712): an err-disabled switch port recovered, the first built-in command plan, run
    # by the command-plan runner (C3757, path 2): its steps are the runner's.
    "errdisable-recover": ("modules.nsot.command_plan_run", "STEPS"),
    # The plan engine: a plan approved once by its hash, each step its own operation.
    "plans": ("modules.plan_engine", "STEPS"),
    # Board H, H10: the heal loop (its pass, its decision and its act) and its notices.
    "heal": ("modules.heal.decide", "STEPS"),
    # G6 and C3748: guard 6's batch fixed by one press, and the control strip's toggles.
    "heal-batch": ("modules.heal.batch", "STEPS"),
    "heal-detect": ("modules.heal.detect", "STEPS"),
    "heal-act": ("modules.heal.act", "STEPS"),
    # Board H's amendment, H20 (19.4): the port bounce's decision and its act.
    "heal-bounce-decide": ("modules.heal.bounce", "DECIDE_STEPS"),
    "heal-bounce": ("modules.heal.bounce", "STEPS"),
    # Board H's amendment, H21 (19.4): the BGP session clear's decision and its act.
    "heal-clear-decide": ("modules.heal.session_clear", "DECIDE_STEPS"),
    "heal-clear": ("modules.heal.session_clear", "STEPS"),
    # Board H's amendment, H22 (19.4): the dampening proposal's approved act.
    "heal-dampening": ("modules.heal.dampening", "STEPS"),
    "notifications": ("modules.heal_notice", "STEPS"),
    # Board H's amendment, H23 (19.4): an action's end told on its incident's thread.
    "notifications-actions": ("modules.heal_notice", "ACTION_STEPS"),
}
#: The page each operation's steps are named on (an operation may have two
#: declared sequences on one page: onboarding's two phases and its ZTP form).
OPERATION_PAGE = {"onboard-phase-two": "onboard", "onboard-ztp": "onboard",
                  "alert-explain": "alert-evidence",
                  "sdn-classify": "sdn-flows",
                  "alert-rebuild": "alert-evidence",
                  "scheduled-rotation": "rotate",
                  "records-database-test": "records-database",
                  "records-database-replace": "records-database",
                  "network-create": "settings-switch",
                  "network-source": "settings-switch",
                  "network-delete": "settings-switch",
                  "records-store-move": "records-database",
                  "records-store-back": "records-database",
                  "installation-settings-replace": "installation-settings",
                  "netbox-writes-off": "installation-settings",
                  "drift-schedule": "installation-settings",
                  "record-decision": "installation-settings",
                  "platform-map": "installation-settings",
                  "template-bindings": "edit-template",
                  "template-coverage": "templates",
                  "console-survey": "onboard", "console-kickstart": "onboard",
                  "oob-onboard": "onboard",
                  "console-server-port": "installation-settings",
                  "console-server-key": "installation-settings",
                  "console-server-rekey": "rekey",
                  "paired-deploy": "deploy", "diagnose-reach": "diagnose",
                  "diagnose-stream": "diagnose", "telemetry-readd": "telemetry-resubscribe",
                  "telemetry-collector-resubscribe": "telemetry-resubscribe",
                  "telemetry-collector-close": "telemetry-resubscribe",
                  "heal-detect": "heal", "heal-act": "heal",
                  "heal-bounce-decide": "heal", "heal-bounce": "heal",
                  "heal-clear-decide": "heal", "heal-clear": "heal",
                  "heal-dampening": "heal", "notifications-actions": "notifications",
                  "fixit-ai": "fixit-troubleshoot"}
#: Why an operation has no declared step list yet, said rather than left blank.
UNDECLARED = {
    "capture": "the capture job reads, previews and records in code paths with no step tuple",
    "seed": "seed's preview, confirm and apply are three routes with no step tuple",
}


class ManualError(ValueError):
    """A page that cannot be rendered: an unknown link form, a missing
    diagram, a page the manual does not declare."""


def page(slug: str) -> dict:
    """``{"slug", "title", "group", "file"}`` for a declared page, or raise."""
    for s, title, group, rel in PAGES:
        if s == slug:
            return {"slug": s, "title": title, "group": group, "file": rel}
    raise ManualError(f"no manual page named {slug!r}")


def nav() -> list:
    """The Help navigation: ``[{"group", "pages": [{"slug", "title", "todays_app"}]}]``."""
    return [{"group": g, "pages": [{"slug": s, "title": t, "todays_app": s in ON_TODAYS_APP}
                                   for s, t, gg, _f in PAGES if gg == g]}
            for g in GROUPS]


#: The manual names the product through this placeholder, filled from `modules.brand`, the one
#: place the name is kept (NSOT_STAGE7_PLAN 19): a rename is one change, never a sweep of prose.
PRODUCT = "{{product}}"
#: The third-party page's list, drawn from docs/THIRD_PARTY.json (its one owner) when read.
THIRD_PARTY_LIST = "{{third_party}}"


def third_party_markdown(path: str = None) -> str:
    """Every third-party component, from docs/THIRD_PARTY.json: the vendored front-end files,
    then the Python packages, each with its version and licence, as manual list items."""
    import json

    path = path or os.path.join(ROOT, "docs", "THIRD_PARTY.json")
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    # Every `vendored` entry: the interface's libraries and fonts, and a generated file the
    # tool ships for its monitoring (the SNMP exporter's modules), so not "the interface" alone.
    out = ["## Kept in the repository {#vendored}", ""]
    for entry in sorted(doc.get("vendored", {}).values(), key=lambda e: e["component"].lower()):
        out.append(f"- **{entry['component']}** {entry['version']}: {entry['licence']}")
    out += ["", "## Python packages {#python}", ""]
    for name, entry in sorted(doc.get("python", {}).items(), key=lambda kv: kv[0].lower()):
        out.append(f"- **{name}** {entry['version']}: {entry['licence']}")
    return "\n".join(out)


def source(slug: str) -> str:
    """A page's markdown, with the product's name and any generated part filled in."""
    from modules import brand

    with open(os.path.join(MANUAL_DIR, page(slug)["file"]), encoding="utf-8") as fh:
        text = fh.read()
    if THIRD_PARTY_LIST in text:
        text = text.replace(THIRD_PARTY_LIST, third_party_markdown())
    return text.replace(PRODUCT, brand.PRODUCT_SHORT)


def _section_at(lines: list, slug: str, anchor: str) -> tuple:
    """(line index, heading words) of the ``##`` or ``###`` heading *anchor* names, by the
    rule `render` draws anchors with (an explicit ``{#id}``, else the words'); raises."""
    for i, line in enumerate(lines):
        m = _HEAD.match(line)
        if m and len(m.group(1)) in (2, 3) and (m.group(3) or anchor_of(m.group(2))) == anchor:
            return i, m.group(2)
    raise ManualError(f"the manual page {slug!r} has no section {anchor!r}")


def section_title(slug: str, anchor: str) -> str:
    """The words of the heading *anchor* names on the page *slug*; an unknown one raises."""
    _i, words = _section_at(source(slug).splitlines(), slug, anchor)
    return _INLINE.sub(lambda m: next(g for g in m.groups()[:4] if g is not None), words)


def gist(slug: str, anchor: str = "") -> str:
    """The page's first sentence, or its section *anchor*'s, as plain words: what a card's one
    "How does this work?" panel says of each operation the card offers (C4738, board
    how-per-card B), read from the page's own file, never a second copy of its words. The
    first paragraph after the title (or the section's heading), its links, code and emphasis
    reduced to their words, cut after its first full stop. An unknown section raises."""
    lines = source(slug).splitlines()
    start = 1
    if anchor:
        start = _section_at(lines, slug, anchor)[0] + 1
    para = []
    for line in lines[start:]:
        s = line.strip()
        if not s:
            if para:
                break
            continue
        if s.startswith(("#", "!", "|", "<", ">", "-", "```")):
            if para:
                break
            continue
        para.append(s)
    text = " ".join(para)
    text = _INLINE.sub(lambda m: next(g for g in (m.group(1), m.group(2), m.group(3),
                                                   m.group(4)) if g is not None), text)
    m = re.search(r"^(.+?[.!?])(\s|$)", text)
    return m.group(1) if m else text


def declared_steps(op: str) -> list:
    """The step keys the code declares for *op*, read from the code itself."""
    ref = OPERATIONS[op]
    if ref is None:
        return []
    mod = importlib.import_module(ref[0])
    out = []
    for item in getattr(mod, ref[1]):
        out.append(item[0] if isinstance(item, (tuple, list)) else item)
    return out


# --------------------------------------------------------------------- render

def anchor_of(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


_INLINE = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|\*(.+?)\*|\[([^\]]+)\]\(([^)\s]+)\)")


def _href(target: str) -> str:
    """A link's target: another manual page (``slug`` or ``slug#anchor``), an
    anchor on this page (``#anchor``) or an app path (``/v2/...``)."""
    if target.startswith("#"):
        return target
    if target.startswith("/v2/"):
        return target
    slug, _hash, anchor = target.partition("#")
    if any(s == slug for s, _t, _g, _f in PAGES):
        return f"/v2/help/{slug}" + (f"#{anchor}" if anchor else "")
    raise ManualError(f"a link the manual cannot resolve: {target!r} (a manual page slug, "
                      "slug#anchor, #anchor or a /v2/ path)")


def _inline(text: str, links: list) -> str:
    out, pos = [], 0
    for m in _INLINE.finditer(text):
        out.append(html.escape(text[pos:m.start()]))
        code, bold, em, label, target = m.groups()
        if code is not None:
            out.append(f"<code>{html.escape(code)}</code>")
        elif bold is not None:
            out.append(f"<strong>{_inline(bold, links)}</strong>")
        elif em is not None:
            out.append(f"<em>{_inline(em, links)}</em>")
        else:
            href = _href(target)
            links.append(target)
            out.append(f'<a href="{html.escape(href)}">{_inline(label, links)}</a>')
        pos = m.end()
    out.append(html.escape(text[pos:]))
    return "".join(out)


_DIAGRAM = re.compile(r"^!\[([^\]]+)\]\(diagrams/([a-z0-9-]+)\.svg\)$")
_HEAD = re.compile(r"^(#{1,3}) (.+?)(?: \{#([a-z0-9-]+)\})?$")
_BULLET = re.compile(r"^( *)(?:- |(\d+)\. )(.*)$")


def diagram(name: str) -> str:
    """A diagram's SVG, read from ``docs/manual/diagrams``. The repository's
    own file, drawn with classes the stylesheet themes (no inline style, so
    the strict policy holds and dark mode applies)."""
    path = os.path.join(MANUAL_DIR, "diagrams", f"{name}.svg")
    if not os.path.isfile(path):
        raise ManualError(f"a diagram the manual names does not exist: diagrams/{name}.svg")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    if re.search(r"<script|\son[a-z]+=|style=|javascript:", text, re.I):
        raise ManualError(f"diagrams/{name}.svg carries script or inline style")
    # The file is a standalone SVG (with its namespace); inline it without one.
    return text[text.index("<svg"):].replace(' xmlns="http://www.w3.org/2000/svg"', "", 1)


def render(text: str) -> dict:
    """``{"html", "page", "title", "anchors", "links", "sections", "lead", "diagrams"}``.
    *sections* maps each anchor (an ``##`` or ``###`` heading) to its own HTML, for
    the side panel: an ``###`` runs to the next heading of its level or higher. *lead* is the page's first diagram when it comes before any section
    (the brief 10b: drawn first in the panel, before *html*, the page's text without it).
    *page* is what the Help page draws: the same blocks with the lead diagram in the flow of
    the text, where its file places it, marked ``diagram-lead`` (the operator, 2026-11-13:
    "the Help pages' text full width with the diagram above or in line"; it had been a
    column beside the text). *diagrams* names every diagram the page draws."""
    lines = text.splitlines()
    blocks, anchors, links, drawn = [], [], [], []
    page_blocks = []        # the page's own order: every block, the lead diagram in its place
    lead = ""
    title = ""
    current = None          # (anchor, [html]) of the open ## section
    sub = None              # (anchor, [html]) of the open ### sub-section
    sections = {}
    para, lst = [], []      # paragraph lines; list items [(indent, ordered, html)]
    i = 0

    def emit(h):
        blocks.append(h)
        page_blocks.append(h)
        if current is not None:
            current[1].append(h)
        if sub is not None:
            sub[1].append(h)

    def flush_para():
        if para:
            emit("<p>" + _inline(" ".join(para), links) + "</p>")
            para.clear()

    def flush_list():
        if not lst:
            return
        out, stack = [], []
        for indent, ordered, item in lst:
            level = 1 if indent >= 2 else 0
            tag = "ol" if ordered else "ul"
            while len(stack) > level + 1:
                out.append(f"</li></{stack.pop()}>")
            if len(stack) < level + 1:
                out.append(f"<{tag}>")
                stack.append(tag)
            elif out:
                out.append("</li>")
            out.append(f"<li>{item}")
        while stack:
            out.append(f"</li></{stack.pop()}>")
        emit("".join(out))
        lst.clear()

    while i < len(lines):
        line = lines[i].rstrip()
        if line.startswith("```"):
            flush_para()
            flush_list()
            body = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                body.append(lines[i])
                i += 1
            emit("<pre><code>" + html.escape("\n".join(body)) + "</code></pre>")
            i += 1
            continue
        h = _HEAD.match(line)
        if h:
            flush_para()
            flush_list()
            level, words, explicit = len(h.group(1)), h.group(2), h.group(3)
            if level == 1:
                title = words
                i += 1
                continue
            anchor = explicit or anchor_of(words)
            if anchor in anchors:
                raise ManualError(f"two headings share the anchor {anchor!r}")
            anchors.append(anchor)
            # A `###` sub-section runs to the next heading of its level or higher, inside its
            # `##` section; the panel resolves either (K33: five info links named a `###`).
            if level == 2:
                current = (anchor, [])
                sections[anchor] = current
                sub = None
            else:
                sub = (anchor, [])
                sections[anchor] = sub
            emit(f'<h{level} id="{anchor}">{_inline(words, links)}</h{level}>')
            i += 1
            continue
        d = _DIAGRAM.match(line)
        if d:
            flush_para()
            flush_list()
            desc, name = d.groups()
            fig = (f'<figure class="diagram">{diagram(name)}<figcaption>'
                   f'<strong>The diagram in words.</strong> {_inline(desc, links)}'
                   "</figcaption></figure>")
            drawn.append(name)
            if current is None and not lead:
                lead = fig
                page_blocks.append(fig.replace('<figure class="diagram">',
                                               '<figure class="diagram diagram-lead">', 1))
            else:
                emit(fig)
            i += 1
            continue
        b = _BULLET.match(line)
        if b:
            flush_para()
            indent, number, rest = len(b.group(1)), b.group(2), b.group(3)
            # Continuation lines, indented past the marker.
            j = i + 1
            while j < len(lines) and lines[j].startswith(" " * (indent + 2)) \
                    and not _BULLET.match(lines[j]) and lines[j].strip():
                rest += " " + lines[j].strip()
                j += 1
            lst.append((indent, number is not None, _inline(rest, links)))
            i = j
            continue
        if not line.strip():
            flush_para()
            flush_list()
            i += 1
            continue
        flush_list()
        para.append(line.strip())
        i += 1
    flush_para()
    flush_list()
    return {"html": "\n".join(blocks), "page": "\n".join(page_blocks), "title": title,
            "anchors": anchors, "links": links, "lead": lead, "diagrams": drawn,
            "sections": {a: "\n".join(h for h in body) for a, (_a, body) in sections.items()}}


def load(slug: str) -> dict:
    """A declared page, rendered: its declared title, group and HTML."""
    p = page(slug)
    out = render(source(slug))
    out.update(slug=slug, group=p["group"], nav_title=p["title"])
    return out


def section(slug: str, anchor: str = "") -> dict:
    """What the side panel draws: the page's ``##`` or ``###`` section named by *anchor*,
    or the whole page when no anchor is given. An unknown anchor raises."""
    out = load(slug)
    if not anchor:
        return {"slug": slug, "title": out["title"], "html": out["html"], "anchor": "",
                "lead": out["lead"]}
    if anchor not in out["sections"]:
        raise ManualError(f"the manual page {slug!r} has no section {anchor!r}")
    return {"slug": slug, "title": out["title"], "html": out["sections"][anchor],
            "anchor": anchor, "lead": out["lead"]}
