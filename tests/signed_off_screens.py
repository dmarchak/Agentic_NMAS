"""The v2 screens, each with the mockup sign-off it was built from (the operator, 2026-10-02:
"no new screen or tab without a mockup and my sign-off"; rules_audit check 4).

`tests/test_signed_off_screens.py` holds every page template under `templates/v2/` that
extends the frame, and every device-page tab, to this registry EXACTLY: a new page or tab
fails until it is entered here, and entering it means naming the sign-off (when, and where
it is recorded). A screen built without one is UNSIGNED with its reason and what happens to
it; that list only shrinks.

What this cannot check: that the mockup drew every link and control the built screen has,
and that the sign-off happened. It makes the question unavoidable; the answer is a person's.
"""

#: page template (or "tab:<key>") -> (date signed off, where it is recorded)
SIGNED_OFF = {
    "landing.html": ("2026-09-29", "NSOT_GUI_BRIEF section 13: the mockup review of the landing "
                                   "page, the device list and the Device page"),
    "devices.html": ("2026-09-29", "NSOT_GUI_BRIEF section 13 (the device list); its selection "
                                   "bar, Actions and Startup column from 7.4's board A "
                                   "(FleetSelect), approved 2026-10-04 (C593)"),
    "topology.html": ("2026-10-04", "P.11 Topology, boards A (the desktop map: OSPF over physical, "
                                    "an island, a SPOF and a path trace), B (phone, list first) "
                                    "and C (the wall), signed off 2026-10-04 (NSOT_TOPOLOGY_BRIEF); "
                                    "step 2 builds A and B, server SVG; the wall is a later step"),
    "save.html": ("2026-10-04","7.4's board C (SaveAll, 'one Save does both'), approved "
                                "2026-10-04 (C593): the plan from stored records, the run in "
                                "place, the result with Retry the failed. Its first count is "
                                "what is measured, not the board's 'startup differs'"),
    "device.html": ("2026-09-29", "NSOT_GUI_BRIEF section 13 (the Device page); the spike in "
                                  "option A approved 2026-09-30 (brief 9b). Its ACTIONS on v2 "
                                  "(signed off 2026-10-02, the mockups' 'Device actions on v2' "
                                  "page): the preview in place of the tab's content, the result "
                                  "in place with its next steps, the refusal when the device "
                                  "moved, a check failing on a holder, and the phone width; one "
                                  "change, the read timings on hover. Built in the order "
                                  "capture, persist, rotate, deploy with Mode B. The rest "
                                  "(boards 8 to 12, signed off 2026-10-03 with two changes, "
                                  "redrawn): seed, restore (a job, carrying its list), revert "
                                  "and retry, retire (its retired record at the address), the "
                                  "Actions menu every action runs from; built in the order "
                                  "restore, revert and retry, seed, retire"),
    "about.html": ("2026-09-30", "NSOT_STAGE7_PLAN 1g, mockup version 7 (Help > About carries "
                                 "the version)"),
    "monitoring.html": ("2026-09-30", "NSOT_STAGE7_PLAN 1g, the Services mockups (fleet-wide "
                                      "Monitoring, native panels). Its Alerts tab (PHASE8_PLAN "
                                      "15.9, P1's evidence pack, one card per firing alert): "
                                      "built ahead of its board (the operator's ruling of "
                                      "2026-10-25, 15.12); its board P1 drawn and signed off "
                                      "under the Phase 7 mode 2026-10-26 and compared, "
                                      "docs/fidelity/alerts-explain.md. Its History view (the "
                                      "alert history, the operator's order of 2026-10-26): "
                                      "board P1-H, AlertsHistory.dc.html, signed off under the "
                                      "Phase 7 mode 2026-10-26 before it was built, compared, "
                                      "docs/fidelity/alerts-history.md. Its Overview tab (the "
                                      "UX fork's step 10a, C4452, branch ux/redesign only): "
                                      "board monitoring-overview (docs/boards/"
                                      "monitoring-overview.html, artboards A to C), "
                                      "self-signed under the Phase 7 mode 2026-12-04 on the "
                                      "interface proposal the operator approved 2026-12-03; "
                                      "compared, docs/fidelity/monitoring-overview.md"),
    "history.html": ("2026-10-03", "board D, History as one timeline (C369), signed off "
                                   "2026-10-03 by the operator: one reader (modules/"
                                   "history_sources.timeline) across every device and the fleet's "
                                   "own records, filtered by device, person, kind and time, "
                                   "Commits a kind; Baselines and Authorisations keep their tabs. "
                                   "Before it: NSOT_GUI_BRIEF 3.4, signed off 2026-10-02. Its "
                                   "Export tab (Lab 9 B5): docs/boards/lab9-sdn.html artboard "
                                   "H, self-signed under the Phase 7 mode 2026-11-10 "
                                   "(docs/STANDING_APPROVAL_LOG.md, 'Board lab9-sdn H'); "
                                   "compared, docs/fidelity/history-export.md"),
    "plan.html": ("2026-11-14", "the plan card's board (drafted for the review sitting, "
                                "self-signed under the Phase 7 operating mode and logged in "
                                "docs/STANDING_APPROVAL_LOG.md, C3648): the card whole in the "
                                "frame, where In progress reopens a plan's run"),
    "credentials.html": ("2026-10-03", "board 7, the emergency access backup on Source of truth > "
                                       "Credentials (its placement signed off 2026-10-03, the card "
                                       "the same night's revision): the record's state, the export "
                                       "(A), checked intact by the browser (B), Check a break-glass "
                                       "file (C) and the offline drill (D), every section built. "
                                       "Its Profiles tab: the board drawn 2026-10-10 under the "
                                       "Phase 7 mode (docs/STANDING_APPROVAL_LOG.md), counted as "
                                       "signed off"),
    "help.html": ("2026-10-02", "NSOT_GUI_BRIEF 10b, the manual's mockup"),
    "dhcp.html": ("2026-10-06", "Item 5, DHCP on v2, boards A to D (canvas v59, page 'Item 5, "
                                "DHCP on v2'), approved 2026-10-06 with the sidebar move; built "
                                "2026-10-11 as board A's read-only page (C529 step 1)"),
    "sdn.html": ("2026-10-27", "OBSERVE › SDN (PHASE8_PLAN 17.1 S11): its Controllers and Flows "
                               "tabs, boards SdnControllers, SdnFlows and SdnPhone (with "
                               "SdnSettings, Settings › Integrations' SDN controllers card), "
                               "drawn under the Phase 7 mode and counted as signed off "
                               "2026-10-27 (docs/STANDING_APPROVAL_LOG.md, the 'SDN boards S1 "
                               "to S7' row); compared, docs/fidelity/sdn.md (the settings "
                               "card: sdn-settings.md). Its Apps tab (P6, the controller app "
                               "deploy, not built yet): docs/boards/controller-app-deploy.html, "
                               "artboards A to L, blob 45d12134 as committed in edd666d4, "
                               "signed off BY THE OPERATOR (not self-signed) on 2026-11-07 "
                               "with K1, K2 and K4 to K8 as recommended, K3 changed and K9 "
                               "both (docs/STANDING_APPROVAL_LOG.md, its 2026-11-07 row)"),
    "sdn_switches.html": ("2026-11-10", "OBSERVE › SDN › Switches (Lab 9 Objective 2, C2902): "
                                        "docs/boards/lab9-sdn.html artboard A (the verify "
                                        "view, Configure from NetBox…'s preview and result, "
                                        "the OpenFlow templates card), revised and self-signed "
                                        "under the Phase 7 mode 2026-11-10 "
                                        "(docs/STANDING_APPROVAL_LOG.md, its 'Board lab9-sdn A' "
                                        "row); compared, docs/fidelity/sdn-switches.md"),
    "sdn_policies.html": ("2026-11-10", "OBSERVE › SDN › Policies (Lab 9 Objective B2, the "
                                        "intent controller): docs/boards/lab9-sdn.html "
                                        "artboard E (Describe a policy, Checked against NetBox "
                                        "and the network, Questioned or refused before any "
                                        "flow, Refused by a protected flow), self-signed under "
                                        "the Phase 7 mode 2026-11-10, its preview SDN › Flows' "
                                        "card (docs/STANDING_APPROVAL_LOG.md, its 'Board "
                                        "lab9-sdn E' row); compared, "
                                        "docs/fidelity/sdn-policies.md"),
    "logs.html": ("2026-10-11", "the sidebar's Logs, a live tail (C675, the operator's design, "
                                "2026-10-11): board D (LogsTail, canvas v110, page 'History, "
                                "Query'), drawn under the Phase 7 mode and counted as signed off "
                                "(docs/STANDING_APPROVAL_LOG.md); under Monitoring's heading "
                                "and tabs with its minutes and a repeat folded, board "
                                "monitoring-logs (the UX fork's step 10c, self-signed, its "
                                "'Board monitoring-logs' row)"),
    "history_ask_metrics.html": ("2026-10-15", "History › Query › Ask your own, the metrics "
                                               "builder: board E3 (QueryBuilderMetrics3 and "
                                               "QueryBuilderMetrics3Phone, canvas page "
                                               "'History, Query'), approved by the operator "
                                               "with F3 on 2026-10-15; compared in "
                                               "docs/fidelity/history-ask-metrics.md. Drawn "
                                               "as Monitoring › Explore with its question a "
                                               "sentence (the UX fork's step 10b, C4452, "
                                               "branch ux/redesign only): board "
                                               "monitoring-explore (docs/boards/"
                                               "monitoring-explore.html, artboards A to C), "
                                               "self-signed under the Phase 7 mode 2026-12-04 "
                                               "on the interface proposal the operator "
                                               "approved 2026-12-03; compared, "
                                               "docs/fidelity/monitoring-explore.md"),
    "history_ask_logs.html": ("2026-10-15", "History › Query › Ask your own, the logs "
                                            "builder: board F3 (QueryBuilderLogs3 and "
                                            "QueryBuilderLogs3Phone, canvas page 'History, "
                                            "Query'), approved by the operator with E3 on "
                                            "2026-10-15; compared in "
                                            "docs/fidelity/history-ask-logs.md. Drawn under "
                                            "Monitoring › Explore (the UX fork's step 10b, "
                                            "board monitoring-explore, self-signed "
                                            "2026-12-04; docs/fidelity/"
                                            "monitoring-explore.md)"),
    "history_syslog.html": ("2026-10-04", "History › Query board C (AskLogs, 'Syslog by "
                                          "device'), signed off with A and B on canvas v31 "
                                          "(NSOT_STAGE7_PLAN 15.5 to 15.9); built 2026-10-10 "
                                          "(C652), at its board's home since C667"),
    "intent_layers.html": ("2026-11-01", "board FC's FC2 (FleetChanges.dc.html, Source of "
                                         "Truth › Intent, a new sidebar item), approved with "
                                         "changes by the operator 2026-11-01 (C2283): the "
                                         "network's layers and the chosen one's values, read-"
                                         "only in phase 1; its writes are phase 2's "
                                         "(STANDING_APPROVAL_LOG, 2026-11-02)"),
    "templates.html": ("2026-10-05", "7.6's Templates, boards A to C (canvas v47, page '7.6 "
                                     "Source of truth, Templates'), signed off 2026-10-05: the "
                                     "network's configuration templates with their approvals "
                                     "(A); Approve…, the check device by device naming every "
                                     "failing line and where to acknowledge it (B); the result "
                                     "in place and Revoke… with its reason (C). Editing and "
                                     "bindings stay on today's page until their own boards. "
                                     "Its Coverage tab: the board drawn 2026-10-10 under the "
                                     "Phase 7 mode (docs/STANDING_APPROVAL_LOG.md), counted as "
                                     "signed off"),
    "apply.html": ("2026-10-02", "the stepper mockup (\"Applying to 3 devices... in the order you "
                                 "set\"), signed off 2026-10-02, with the rollout order decided "
                                 "at the 2026-09-29 review. 7.4's selection may change it; then "
                                 "it needs a new mockup"),
    "monitoring_profile.html": ("2026-10-07", "C566 board A, Monitoring › Profile and Propose on v2, canvas v80 page C566"),
    "show_commands.html": ("2026-10-08", "C548 boards B and E (canvas page 'reads'), signed off "
                                         "2026-10-08 with NSOT_READS.md and R1 to R5; named "
                                         "Show commands under OBSERVE (R4)"),
    "show_commands_run.html": ("2026-10-08", "C548 boards C, D and E (canvas page 'reads'), "
                                             "signed off 2026-10-08: the summary, the groups, "
                                             "side by side and only the differences"),
    "coverage.html": ("2026-10-02", "the REDRAW, artboards A (the grid) and A2 (Deploy missing "
                                    "templates), signed off 2026-10-02: row checkboxes only, no "
                                    "box on a fully covered device; icons only with the why on "
                                    "hover; a not-reporting cell links to its diagnosis, never a "
                                    "redeploy; one combined program per device, verified and "
                                    "rolled back as one, in a settable order stopping at the "
                                    "first failure; configured-but-not-reporting templates "
                                    "excluded and named. Built to it in three steps: the "
                                    "not-reporting reader (2026-10-03), the grid and selection "
                                    "(2026-10-03; Deploy missing templates opens the profile's "
                                    "batch preview until the combined deploy replaces it), then "
                                    "the combined deploy"),
    "coverage_deploy.html": ("2026-10-02", "artboard A2, Deploy missing templates (the mockups' "
                                           "CoverageDeploy board), signed off with Coverage's "
                                           "redraw: a card per device in a settable order "
                                           "(Earlier, Later, Leave out), its ONE program, its "
                                           "checks, a configured template not reporting named "
                                           "with Diagnose, the bound statement, Back and one "
                                           "confirm. The combined deploy, Coverage's third step"),
    "update.html": ("2026-10-02","reviewed IN USE: designed in docs/UPDATE.md, used on the host "
                                  "repeatedly and corrected through C243, C244, C246, C268, "
                                  "C274, C279 and C285. Its next change gets a mockup"),
    "settings.html": ("2026-10-05", "P.8 Settings per network, the canvas's settings page: "
                                    "boards A to E approved 2026-10-05, F to J (inheritance "
                                    "optional) approved the same day as redrawn (NSOT_P8_DESIGN "
                                    "section 6 step 7 and section 8). Built: a network's cards "
                                    "with each group's three-way choice and its previewed "
                                    "switch (A, B, C, I, J2), the mode and its switch (J1), "
                                    "Default's cards counting who inherits (D, G), the scope "
                                    "bar and picker (H). Installation (F) is its own page "
                                    "(settings_installation.html, below). Not yet: G's warning "
                                    "on a Default change, board I's creation form (the v1 gap "
                                    "the operator accepted). Its Self-healing tab: board H, "
                                    "artboard A (docs/boards/heal-to-intent.html), approved by "
                                    "the operator 2026-11-03 (docs/STANDING_APPROVAL_LOG.md, "
                                    "\"Board H approved by the operator\"), built in H9 and "
                                    "compared, docs/fidelity/heal-policy.md"),
    "settings_installation.html": ("2026-10-09", "Settings › Installation: board F (approved "
                                   "2026-10-05) with board F2, its records database card "
                                   "(approved 2026-10-09 with the operator's three conditions) "
                                   "and board F3, its other cards with every setting a control "
                                   "(signed off 2026-10-09, the TFTP root retired), and board F4, "
                                   "the four remaining tabs (signed off 2026-10-10). Built: the "
                                   "page, its tabs, Connections (the Records database, NetBox "
                                   "connection, Proxmox and Commit author cards), Server, "
                                   "Diagnostics (redaction, drift checks, in flight, the app's "
                                   "log), Access and identity (read-only; Record this decision) "
                                   "and Platforms and roles (preview, Test, bound confirm); AI "
                                   "and workflow left with the AI family (D15, 2026-10-14). "
                                   "Every tab is drawn. Its AI tab (each network's background "
                                   "AI features, C1843): boards AI3 (SettingsAi) and AI3b "
                                   "(SettingsAiOn) on the mockups canvas's page \"C1843: AI cost "
                                   "safety\", signed off under the Phase 7 mode 2026-10-27 "
                                   "(docs/STANDING_APPROVAL_LOG.md, \"Boards AI1 to AI5\"), "
                                   "compared, docs/fidelity/settings-ai.md. Its Notifications "
                                   "tab (the email relay, webhooks and teams): board H, "
                                   "artboard B (docs/boards/heal-to-intent.html), approved by "
                                   "the operator 2026-11-03, built in H9 and compared, "
                                   "docs/fidelity/notifications.md"),
    "netbox.html": ("2026-10-10", "Source of truth › NetBox (cutover blocker 2; the operator's "
                                  "decision 5 of 2026-10-05, a v2 board): drawn under the Phase "
                                  "7 operating mode and counted as signed off (docs/STANDING_"
                                  "APPROVAL_LOG.md). The connection and the master switch; every "
                                  "network with its devices, last import and removals; Import "
                                  "into NetBox…, Remove from NetBox… and Import every network…, "
                                  "each a preview job and a confirm that may turn writes on. "
                                  "C954 (2026-10-16, its own board, NetboxStopTracking, counted "
                                  "as signed off the same way): the Remove card's Stop tracking "
                                  "instead…, its preview, confirm, result and refusal"),
    "tab:overview": ("2026-09-29", "NSOT_GUI_BRIEF section 13 (the Device page's Overview)"),
    "tab:monitoring": ("2026-09-30", "NSOT_STAGE7_PLAN 1g, the Services mockups (the device "
                                     "page's service sections)"),
    "tab:logs": ("2026-09-30", "NSOT_STAGE7_PLAN 1g, the Services mockups (Logs)"),
    "tab:netbox": ("2026-09-30", "NSOT_STAGE7_PLAN 1g, the Services mockups (the NetBox "
                                 "browser's device slice)"),
    "tab:intent": ("2026-09-30", "NSOT_STAGE7_PLAN 1g: the OBSERVE heading and the device "
                                 "tabs approved, step (a); its Normalise the formatting… and "
                                 "the editor's proof by board H-N (C1693, canvas "
                                 "`IntentNormalise.dc.html`, version 165, signed off under the "
                                 "Phase 7 mode 2026-10-27)"),
    "tab:history": ("2026-10-03", "board D (C369), signed off 2026-10-03: the History page's "
                                  "timeline filtered to the device, the same reader and drawing. "
                                  "Before it: NSOT_STAGE7_PLAN 1g, step (a)"),
    "tab:neighbours": ("2026-09-30", "NSOT_STAGE7_PLAN 1g: the device tabs approved, step (a)"),
    "tab:ask": ("2026-10-08", "C547, board A (canvas page 'reads'), signed off 2026-10-08 with "
                              "the design NSOT_READS.md and R1 to R5; the tab's name approved "
                              "2026-09-30 (NSOT_STAGE7_PLAN 1g)"),
    "onboard.html": ("2026-10-11", "board L (canvas `ZtpDiscovery.dc.html`, version 111), "
                                   "Devices › Onboard devices › Discovered, redrawn from "
                                   "NSOT_STAGE7_PLAN 16's measurements and signed off under the "
                                   "Phase 7 mode (docs/STANDING_APPROVAL_LOG.md)"),
    "pending.html": ("2026-10-10", "board E's pending page (cutover blocker 3), drawn under the "
                                   "Phase 7 mode and so signed off by the operator's standing "
                                   "approval (docs/STANDING_APPROVAL_LOG.md): the onboarding "
                                   "state, then Verify… (preview, confirm by fingerprint), Get "
                                   "the bootstrap config… (a recorded reveal) and Abandon… (its "
                                   "dry run, confirm by fingerprint), each in place. Built "
                                   "2026-10-01 (C291) with no mockup"),
    "reapply.html": ("2026-10-10", "History › Baselines › Re-apply…, drawn under the Phase 7 "
                                   "mode and so signed off by the operator's standing approval "
                                   "(docs/STANDING_APPROVAL_LOG.md): the counts by state, each "
                                   "device collapsed with its program and checks, a device "
                                   "needing a reason sent to its own Restore, one confirm whose "
                                   "batch is drawn in place (the batch Apply's job view)"),
    "oob_run.html": ("2026-10-23", "board C of docs/boards/oob-onboarding.html (a console "
                                   "run's own page: its card live while it runs, then its "
                                   "result), drawn and counted as signed off under the Phase 7 "
                                   "mode (docs/STANDING_APPROVAL_LOG.md)"),
    "retired.html": ("2026-10-03","the device-actions canvas, board 12 (Retire), its last card: "
                                   "a retired device's address shows its retired record (C185); "
                                   "NSOT_STAGE7_PLAN, the boards 8 to 12 sign-off"),
    "incident.html": ("2026-11-11", "board incident-page, parts B, C and F (one incident's own "
                                    "page; text only, kept with the operator's reports, "
                                    "incident-page-board.md): the operator's design change of "
                                    "2026-11-11 (\"each incident gets its own page\"), drawn and "
                                    "counted as signed off under the Phase 7 mode "
                                    "(docs/STANDING_APPROVAL_LOG.md, \"Board incident-page B "
                                    "(one incident's own page\"). Built: its first slice, a "
                                    "read-only page for a self-healing incident (an hi- id); "
                                    "compared, docs/fidelity/incident.md"),
    "incident_handover.html": ("2026-11-12", "board recurring-fixes v2, step 8 (the hand-over's "
                                             "write-up; text only, kept with the operator's "
                                             "reports, recurring-fixes-board-v2.md), its own "
                                             "page drawn in the fix-it build plan's S4 "
                                             "(/v2/incident/<id>/handover/<version>), counted "
                                             "as signed off under the Phase 7 mode "
                                             "(docs/STANDING_APPROVAL_LOG.md, \"Board "
                                             "recurring-fixes v2\"); compared, "
                                             "docs/fidelity/incident.md"),
    "incidents.html": ("2026-11-13", "board T, the sidebar's Troubleshooting section "
                                     "(troubleshooting-nav.html, kept with the operator's "
                                     "reports; the GUI review's proposal 17 and finding IN9): "
                                     "Incidents, its Open and Closed tabs, the incident's own "
                                     "home. Provisional, operator review pending: approved "
                                     "provisionally by the operator for initial implementation "
                                     "and testing (2026-11-13, docs/STANDING_APPROVAL_LOG.md, "
                                     "\"Board T\"); compared, docs/fidelity/incidents.md"),
    "fix.html": ("2026-11-16", "board fix-bpdu-guard (docs/boards/fix-bpdu-guard.html, "
                               "artboards 1 and 2: a fix's own page and its Run…), approved by "
                               "the operator 2026-11-16 with six changes (C3849 pieces 3 and "
                               "4); Delete… and Restore… inside How it runs by the operator's "
                               "decision the same day. Not compared yet (skip mode, "
                               "docs/FAST_LANE_DEBT.md)"),
    "fixes.html": ("2026-11-16", "board fixes-list (docs/boards/fixes-list.html, revised "
                                 "2026-11-16), approved by the operator 2026-11-16 (\"build it "
                                 "with the fix page\") with three conditions (C3849 piece 2). "
                                 "Not compared yet (skip mode, docs/FAST_LANE_DEBT.md)"),
    # The UX fork's step 5a (C4452, branch ux/redesign only): Mercury's own health, which the
    # interface proposal (approved 2026-12-03, "Approve all, but implement as a fork") moves
    # from Home to Settings; drawn as board system-health and self-signed under the Phase 7
    # mode (docs/STANDING_APPROVAL_LOG.md, "Board system-health").
    "system_health.html": ("2026-12-03", "board system-health (docs/boards/system-health.html, "
                                         "artboards A to C), self-signed under the Phase 7 mode "
                                         "on the interface proposal the operator approved "
                                         "2026-12-03; compared, docs/fidelity/system-health.md"),
    # C1319 (Core 1.0's K27): Needs attention's rows that cleared, from its record, on a screen
    # of its own (the operator, 2026-10-18), with which were open at a moment (C2703).
    "attention_cleared.html": ("2026-12-30", "board recently-cleared (docs/boards/"
                                             "recently-cleared.html, artboards A to D), "
                                             "self-signed under the Phase 7 mode "
                                             "(docs/STANDING_APPROVAL_LOG.md, \"Board "
                                             "recently-cleared\"); compared, "
                                             "docs/fidelity/recently-cleared.md"),
    # The UX fork's step 9c (C4452, branch ux/redesign only): Incidents › Self-healing, one
    # control panel (Overview, Fixes, Guards, Runs), self-signed under the Phase 7 mode
    # (docs/STANDING_APPROVAL_LOG.md, "Board self-healing").
    "self_healing.html": ("2026-12-04", "board self-healing (docs/boards/self-healing.html, "
                                        "artboards A to D), self-signed under the Phase 7 mode "
                                        "on the interface proposal the operator approved "
                                        "2026-12-03; compared, docs/fidelity/self-healing.md"),
    # C1528: the Heartbeat windows page, built 2026-10-01 (C300) with no mockup and reached only
    # from a failing check's row, drawn as Monitoring's Heartbeat tab and self-signed under the
    # Phase 7 mode (docs/STANDING_APPROVAL_LOG.md, "Board heartbeat-tab").
    "heartbeat.html": ("2026-12-31", "board heartbeat-tab (docs/boards/heartbeat-tab.html, "
                                     "artboards A to C), self-signed under the Phase 7 mode: "
                                     "Monitoring's Heartbeat tab, the page's content as built; "
                                     "compared, docs/fidelity/heartbeat-tab.md"),
}

#: built without a recorded sign-off: (why, what happens to it). Only shrinks.
UNSIGNED = {
    "ip_sla.html": ("built 2026-10-01 (P.9 d4) with no mockup",
                    "removed: replaced by the monitoring templates (C322)"),
    "not_found.html": ("the 404 page, no mockup", "kept: a page with nothing to sign off"),
}

UNSIGNED_CEILING = 2
