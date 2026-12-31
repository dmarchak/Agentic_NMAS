"""Every board-built screen is compared with its board, and the comparison is kept (C650; the
operator, 2026-10-10: "a screenshot of the page next to the board, compared region by region —
the browser tests checked behaviour, not fidelity, which is why this got through").

A record, `docs/fidelity/<screen>.md`, names the boards it compared (files on the mockups
canvas), the templates it compared and their sha256, and a verdict per region: `same`,
`deviation` (each one a line in docs/STANDING_APPROVAL_LOG.md, said with its reason) or `later`
(a later step of the plan, named). The shots it was read from are taken by
tests/test_board_shots.py (run only when asked).

- every signed-off screen (tests/signed_off_screens.SIGNED_OFF) has a record or is on
  UNCHECKED, which only shrinks;
- a record's templates are unchanged since it was written (a changed template needs its regions
  compared again and the record's hash written again);
- every region has a verdict, and a deviation names its line in the approval log.
"""

import hashlib
import os
import re

from tests.signed_off_screens import SIGNED_OFF

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIDELITY = os.path.join(ROOT, "docs", "fidelity")

#: Screen -> its record.
RECORDS = {"topology.html": "topology.md", "history_syslog.html": "logs.md",
           "logs.html": "logs-tail.md", "dhcp.html": "dhcp.md", "onboard.html": "onboard.md",
           # The plan engine's page (2026-11-14): its card whole, where In progress reopens it.
           "plan.html": "plan.md",
           # C1302: Settings › Installation beside boards F3, F2 and F4 (2026-12-29).
           "settings_installation.html": "settings-installation.md",
           # C1302: Re-apply and Update, board-less, beside their sign-off's words (2026-12-29).
           "reapply.html": "reapply.md", "update.html": "update.md",
           # C1302: a manual page beside the manual's mockup, PersistRunningHelp (2026-12-29).
           "help.html": "help.md",
           # C1302: Monitoring › Profile and Propose beside C566 board A, Coverage beside board
           # B, and Coverage's combined deploy beside artboard A2 (2026-12-29).
           "monitoring_profile.html": "monitoring-profile.md", "coverage.html": "coverage.md",
           "coverage_deploy.html": "coverage-deploy.md",
           # C1528: Monitoring › Heartbeat beside board heartbeat-tab (2026-12-31).
           "heartbeat.html": "heartbeat-tab.md",
           # C1302: Monitoring › Dashboards beside MonitoringCharts, and the device page's
           # Performance, Inventory and Neighbours beside DeviceMonitoring, DeviceNetBox and the
           # plan's words for Neighbours (2026-12-29).
           "monitoring.html": "monitoring.md", "tab:monitoring": "tab-monitoring.md",
           "tab:netbox": "tab-netbox.md", "tab:neighbours": "tab-neighbours.md",
           # The Fixes pages (C3849; the skip-mode debt pass, 2026-11-18): compared with
           # docs/boards/fix-bpdu-guard.html, fix-manual-controls.html and fixes-list.html.
           "fix.html": "fix.md", "fixes.html": "fixes.md",
           "history_ask_logs.html": "history-ask-logs.md",
           "history_ask_metrics.html": "history-ask-metrics.md",
           # C650: the screens the operator walked in W1 (2026-10-16), compared with their
           # boards, the walk's captures and the shots.
           "landing.html": "landing.md", "devices.html": "devices.md",
           "device.html": "device.md",
           "history.html": "history.md", "credentials.html": "credentials.md",
           "show_commands.html": "show-commands.md",
           "show_commands_run.html": "show-commands-run.md",
           "tab:ask": "tab-ask.md", "tab:history": "tab-history.md",
           "tab:intent": "tab-intent.md", "tab:overview": "tab-overview.md",
           # C650: the screens the operator's walks W2 (2026-10-16) and W3 (2026-10-17) touched,
           # and the batch Apply W1 ran (steps 16 to 18) and its records left out, each compared
           # with its boards from those sittings' captures.
           "netbox.html": "netbox.md", "templates.html": "templates.md",
           "intent_layers.html": "intent-layers.md",
           "settings.html": "settings.md", "apply.html": "apply.md", "tab:logs": "tab-logs.md",
           # C650: three of the four screens W4 (2026-10-17) touched, compared with their boards
           # from local board shots and read beside W4's captures (2026-10-18); About waits on
           # the operator's screenshot (docs/walks/P7-27.md, step 12).
           "save.html": "save.md", "pending.html": "pending.md",
           # Lab 9 Objective 2 (C2902): SDN › Switches, board lab9-sdn artboard A.
           "sdn_switches.html": "sdn-switches.md",
           # Lab 9 Objective B2: SDN › Policies, board lab9-sdn artboard E.
           "sdn_policies.html": "sdn-policies.md",
           "retired.html": "retired.md",
           # About, from the operator's screenshot in the P7-27 walk (2026-10-18, step 12).
           "about.html": "about.md",
           # The one-decision out-of-band onboarding's run page (board C of
           # docs/boards/oob-onboarding.html, 2026-10-23).
           "oob_run.html": "oob-run.md",
           # PHASE8_PLAN 17.1 S11: SDN › Controllers and Flows (boards SdnControllers, SdnFlows
           # and SdnPhone, signed off under the Phase 7 mode 2026-10-27).
           "sdn.html": "sdn.md",
           # One incident's own page (board incident-page, part B, text only; signed off under
           # the Phase 7 mode 2026-11-11): its first slice, an hi- incident, read-only.
           "incident.html": "incident.md",
           # Its hand-over's write-up page (board recurring-fixes v2, step 8; the fix-it plan's
           # S4), compared in the same record as the page it is reached from.
           "incident_handover.html": "incident.md",
           # Troubleshooting › Incidents (board T, the sidebar's Troubleshooting section;
           # provisional, operator review pending, the operator 2026-11-13).
           "incidents.html": "incidents.md",
           # The UX fork's step 5a (C4452, branch ux/redesign only): Settings › System health,
           # board system-health (docs/boards/system-health.html, self-signed 2026-12-03).
           "system_health.html": "system-health.md",
           # C1319 (Core 1.0's K27): Recently cleared, board recently-cleared
           # (docs/boards/recently-cleared.html, self-signed 2026-12-30).
           "attention_cleared.html": "recently-cleared.md",
           # The UX fork's step 9c (C4452, branch ux/redesign only): Incidents › Self-healing,
           # board self-healing (docs/boards/self-healing.html, self-signed 2026-12-04).
           "self_healing.html": "self-healing.md"}

#: Components many screens share, each compared with its own boards (the operator, 2026-10-12:
#: the one stepper, "add it to the board-fidelity records"): component -> its record.
COMPONENTS = {"_run_stepper.html": "stepper.md",
              # The re-key card on the device page (board rekey, self-signed under the Phase 7
              # mode 2026-12-31; C942, the card C906 built with no board).
              "_rekey.html": "rekey.md",
              # Restore intent's card on the device page (board restore-or-keep E and G,
              # signed off under the Phase 7 mode 2026-12-06; C4469's slice 3).
              "_restore_intent.html": "restore-or-keep.md",
              # Keep device's card beside it (board restore-or-keep B to D, the same sign-off;
              # RESTORE_OR_KEEP_DESIGN item 3's screen, C4375).
              "_keep_device.html": "restore-or-keep.md",
              # C718's Decline… and Undo decline… (canvas page C603, approved 2026-10-13).
              "_decline.html": "decline.md",
              # C537's In progress chip in every v2 page's top bar (canvas v66, boards A and B,
              # signed off under the Phase 7 mode 2026-10-16).
              "_in_progress.html": "in-progress.md",
              # P1's Alerts tab, an alert's evidence pack and Explain (canvas page "P1,
              # Monitoring › Alerts", signed off under the Phase 7 mode 2026-10-26).
              "_evidence_pack.html": "alerts-explain.md",
              # Monitoring › Alerts › History (board P1-H, AlertsHistory.dc.html, signed off
              # under the Phase 7 mode 2026-10-26): past alerts, Build evidence.
              "_alert_history.html": "alerts-history.md",
              # Settings › Integrations' SDN controllers card (board SdnSettings, signed off
              # under the Phase 7 mode 2026-10-27).
              "_sdn_settings.html": "sdn-settings.md",
              # Settings › Installation › AI, each network's background AI features (boards
              # AI3 and AI3b, signed off under the Phase 7 mode 2026-10-27; C1843).
              "_settings_ai.html": "settings-ai.md",
              # The top bar's AI chip and the spend panel it opens (boards AI1 and AI2, signed
              # off under the Phase 7 mode 2026-10-27; C1843).
              "_ai_chip.html": "ai-spend.md",
              # Was this right? under every AI answer, and Answers said wrong on Settings ›
              # Installation › AI (board FB, signed off under the Phase 7 mode 2026-10-28;
              # PHASE8_PLAN 16.11 item 1).
              "_ai_feedback.html": "ai-feedback.md",
              # A change record drafted in the deploy preview (board CR, signed off under the
              # Phase 7 mode 2026-10-28; PHASE8_PLAN 16.11 item 3).
              "_change_record.html": "change-record.md",
              # Board H (heal to intent, approved by the operator 2026-11-03; part H9): a
              # network's Self-healing tab (artboard A) and Settings › Installation ›
              # Notifications (artboard B).
              "_heal.html": "heal-policy.md", "_notify.html": "notifications.md",
              # Board H, artboards D and E (H9, C2448): a self-healing proposal's row on Needs
              # attention and its card, with Approve and Decline.
              "_heal_proposal.html": "heal-proposal.md",
              # History › Export (Lab 9 B5; board lab9-sdn H, self-signed under the Phase 7
              # mode 2026-11-10): History's Export tab, its two logs and their downloads.
              "_history_export.html": "history-export.md",
              # History › Query's library (board A, AskLibrary) and a question's answer (board
              # B, AskMetric), signed off on canvas v31; one record since C1766 (2026-12-24),
              # which had no hash line the check could read.
              "_history_query.html": "history-query.md",
              "_history_metric.html": "history-query.md",
              # Credentials › Profiles' Read-only account on the devices (board R, provisional,
              # operator review pending; the operator, 2026-11-13): coverage, Add, the rollout.
              "_read_account_fleet.html": "read-account.md",
              "_device_accounts.html": "read-account.md",
              # The toolbar assistant as a continuous chat (board assistant-chat, signed off
              # under the Phase 7 mode 2026-11-28; the operator's order of that day).
              "_assistant_panel.html": "assistant-chat.md",
              # The UX fork's step 10a (C4452, branch ux/redesign only): Monitoring › Overview,
              # board monitoring-overview (docs/boards/monitoring-overview.html, self-signed
              # 2026-12-04); the page around it (monitoring.html) is compared in monitoring.md.
              "_monitoring_overview.html": "monitoring-overview.md",
              # 10b: Monitoring › Explore's heading and tabs over the builders, and the
              # metrics builder's sentence, board monitoring-explore (self-signed 2026-12-04).
              "_monitoring_explore_head.html": "monitoring-explore.md",
              # 11a: Settings' side menu beside every Settings page, board settings-menu
              # (docs/boards/settings-menu.html, self-signed 2026-12-04).
              "_settings_menu.html": "settings-menu.md",
              # C4661: Override's preview, board settings-inherited B, folded into Settings' record.
              "_settings_switch.html": "settings.md",
              # 12a: the Map as a canvas, everything floating over it, board map-canvas
              # (docs/boards/map-canvas.html, self-signed 2026-12-05); topology.md keeps the
              # regions this board does not redraw.
              "_topology_map.html": "map-canvas.md",
              # 12b: Activity's bars over the last 14 days, board activity-days
              # (docs/boards/activity-days.html, self-signed 2026-12-05).
              "_activity_days.html": "activity-days.md",
              # Monitoring › Profile's Recommended configurations, board recommended-configs
              # (docs/boards/recommended-configs.html, self-signed 2026-12-06; C4471); the
              # profile's sections table is read against C566 board A in monitoring-profile.md.
              "_profile_table.html": "recommended-configs.md",
              # SDN › Apps' Hosts found (C2973; the text board host-discovery, self-signed
              # 2026-11-10).
              "_sdn_hosts.html": "sdn-hosts.md"}

#: Signed-off screens built before the fidelity step and not yet compared with their boards
#: (C650). Each is compared, and its differences fixed or logged, before it leaves this list.
#: W4's four (Save, the pending page, the retired record, About) were recorded 2026-10-18; the
#: eleven no walk touched were compared from board shots on 2026-12-29 (C1302). Empty: every
#: signed-off screen has its record.
UNCHECKED: set = set()
#: Only shrinks: 32 until 2026-10-16, when the twelve screens of the operator's walk W1 were
#: recorded; 20 until 2026-10-17, when the five screens of W2, W3 and W1's batch Apply were
#: (C650); 15 until 2026-10-18, when Save, the pending page and the retired record were; 12 until
#: About was, from the operator's screenshot the same day; 11 until 2026-12-29, when Settings ›
#: Installation, Re-apply, Update and Help were (C1302); 7 until Monitoring › Profile, Coverage
#: and Coverage's deploy were, the same day; 4 until Monitoring › Dashboards and the device
#: page's Performance, Inventory and Neighbours were, the same day (C1302 closed).
UNCHECKED_CEILING = 0

#: A device-page tab's record compares the template that draws the tab (templates/v2/device.html
#: includes one per tab); a page's record compares the page's own template.
TAB_TEMPLATES = {"tab:overview": "_overview.html", "tab:intent": "_intent.html",
                 "tab:history": "_history.html", "tab:monitoring": "_monitoring.html",
                 "tab:logs": "_logs.html", "tab:netbox": "_netbox.html",
                 "tab:neighbours": "_neighbours.html", "tab:ask": "_ask.html"}

VERDICTS = ("same", "deviation", "later")


def templates_hash(paths) -> str:
    """sha256 over each compared file, in the order the record names them, path and bytes."""
    h = hashlib.sha256()
    for p in paths:
        h.update(p.encode() + b"\0")
        with open(os.path.join(ROOT, p), "rb") as fh:
            h.update(fh.read())
        h.update(b"\0")
    return h.hexdigest()


def _record(name):
    with open(os.path.join(FIDELITY, name), encoding="utf-8") as fh:
        text = fh.read()
    paths = re.search(r"^Templates compared: (.+)$", text, re.M).group(1)
    paths = [p.strip().strip("`") for p in paths.split(",")]
    digest = re.search(r"^Templates sha256: `?([0-9a-f]{64})`?$", text, re.M).group(1)
    rows = re.findall(r"^\| *(\S[^|]*?) *\|[^\n]*\| *\*\*(\w+)\*\*([^|\n]*)\|$", text, re.M)
    return {"text": text, "paths": paths, "digest": digest, "rows": rows}


def test_every_signed_off_screen_has_a_record_or_is_unchecked():
    assert set(RECORDS) | UNCHECKED == set(SIGNED_OFF), \
        sorted(set(SIGNED_OFF) ^ (set(RECORDS) | UNCHECKED))
    assert not set(RECORDS) & UNCHECKED
    assert len(UNCHECKED) <= UNCHECKED_CEILING, "UNCHECKED only shrinks"
    tabs = {s for s in SIGNED_OFF if s.startswith("tab:")}
    assert tabs <= set(TAB_TEMPLATES), sorted(tabs - set(TAB_TEMPLATES))
    for tpl in TAB_TEMPLATES.values():
        assert os.path.isfile(os.path.join(ROOT, "templates", "v2", tpl)), tpl


def test_each_record_compares_the_templates_as_they_are():
    for screen, name in {**RECORDS, **COMPONENTS}.items():
        r = _record(name)
        assert f"templates/v2/{TAB_TEMPLATES.get(screen, screen)}" in r["paths"], name
        assert templates_hash(r["paths"]) == r["digest"], (
            f"{name}: its templates changed since they were compared with the boards; compare "
            f"them again (tests/test_board_shots.py) and write the hash: "
            f"{templates_hash(r['paths'])}")


def test_every_region_has_a_verdict_and_a_deviation_its_log_line():
    with open(os.path.join(ROOT, "docs", "STANDING_APPROVAL_LOG.md"), encoding="utf-8") as fh:
        log = fh.read()
    for name in {**RECORDS, **COMPONENTS}.values():
        rows = _record(name)["rows"]
        assert len(rows) >= 10, name
        for region, verdict, _rest in rows:
            assert verdict in VERDICTS, (name, region, verdict)
        for region, verdict, rest in rows:
            if verdict == "deviation":
                tag = re.search(r"\(log: ([^)]+)\)", rest)
                assert tag and tag.group(1) in log, (name, region, "names no approval log line")


def test_a_board_the_folder_lacks_is_refused_never_shot_as_a_404(tmp_path, monkeypatch):
    """The board shots serve NMAS_BOARDS_DIR; a board missing from it was shot as the server's
    404 page and the shot passed (2026-10-26: two records' comparisons rested on 404 shots).
    A missing board is refused by name; a present one is served."""
    import pytest

    from tests import test_board_shots as B
    (tmp_path / "Here.dc.html").write_text("<!doctype html><p>a board</p>")
    monkeypatch.setattr(B, "BOARDS", str(tmp_path))
    with B._Boards() as boards:
        assert boards.url("Here.dc.html").endswith("/Here.dc.html")
        assert boards.url("Here.dc.html?v=1").endswith("/Here.dc.html?v=1")
        with pytest.raises(AssertionError, match="board Gone.dc.html is not in NMAS_BOARDS_DIR"):
            boards.url("Gone.dc.html")


def test_c3472_a_page_only_shot_needs_no_boards_folder(monkeypatch):
    """C3472: with NMAS_BOARD_SHOTS alone the shots module runs (its skip asks only for the
    out folder), the board server serves nothing, and a board asked for skips its test naming
    NMAS_BOARDS_DIR, never a 404 shot and never a failure. The module is loaded as a copy of
    its own, so the suite's import of it keeps its marks."""
    import importlib.util

    import pytest

    monkeypatch.setenv("NMAS_BOARD_SHOTS", "/nonexistent-out")
    monkeypatch.delenv("NMAS_BOARDS_DIR", raising=False)
    spec = importlib.util.spec_from_file_location(
        "board_shots_page_only", os.path.join(os.path.dirname(__file__), "test_board_shots.py"))
    B = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(B)
    (skip,) = [m for m in B.pytestmark if m.name == "skipif"]
    assert skip.args == (False,), skip
    with B._Boards() as boards:
        assert boards.server is None
        with pytest.raises(pytest.skip.Exception, match="NMAS_BOARDS_DIR is not set"):
            boards.url("Here.dc.html")


def test_a_changed_template_is_refused(tmp_path):
    """The control: a record whose hash no longer matches is found."""
    r = _record(RECORDS["topology.html"])
    assert templates_hash(r["paths"]) == r["digest"]
    assert templates_hash(r["paths"][:-1]) != r["digest"]


def test_c3056_every_record_in_the_folder_is_checked_or_points_to_the_one_that_is():
    """C3056: a record no check names (history-metric.md, history-query.md, change-record.md,
    settings-inherited.md, settings-integrations.md, each found by hand) let its templates
    change unrefused. Every record in docs/fidelity/ is one RECORDS or COMPONENTS names, or a
    pointer saying which checked record it was folded into, one that exists and is checked."""
    checked = set(RECORDS.values()) | set(COMPONENTS.values())
    names = sorted(n for n in os.listdir(FIDELITY) if n.endswith(".md"))
    assert len(names) >= 60 and "settings.md" in names, len(names)
    for name in names:
        if name in checked:
            continue
        with open(os.path.join(FIDELITY, name), encoding="utf-8") as fh:
            text = fh.read()
        into = re.search(r"^Folded into docs/fidelity/([\w.-]+\.md) on ", text, re.M)
        assert into, f"{name}: no check names it; add it to RECORDS or COMPONENTS, or fold it"
        assert into.group(1) in checked, (name, into.group(1), "folded into an unchecked record")
        assert not re.search(r"^\| .*\*\*(same|deviation|later)\*\*", text, re.M), (
            name, "a pointer keeps no regions of its own")
