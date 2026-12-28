"""The Overview shows the difference between a device's golden and its INTENT,
and the profile commit its intent inherits (the operator, 2026-09-30: r6 read
"Drift: clean", which compares the device with its golden, while its golden
carried `cdp run` that its effective intent no longer had; and "Committed
intent e2703d7, 5 d ago" read as unchanged while the profile had changed what r6
should run that day).

On `test_profile_apply`'s lab: r2's REAL config and its committed intent, and r6
in its real shape (r2's without SNMP or the discovery flags). r6's golden is then
given `cdp run`, the line r6 holds on the host.
"""
import pytest

from tests.overview_held import hold
from tests.test_onboard_phase2 import _acted
from tests.test_profile_apply import lab  # noqa: F401  (the fixture)

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")


def _ref():
    from modules.nsot import listref
    return listref.resolve("Lab")


def _dev(host):
    return {"hostname": host, "ip": "203.0.113.16" if host == "r6" else "203.0.113.12",
            "platform": "cisco_iosxe", "device_type": "cisco_xe"}


def _ready(monkeypatch, held=True):
    """The device found in the lab's list (whose inventory the lab holds in memory, not in a
    devices.csv), after the device-overview reader has read the lab as it stands (C3166;
    *held* False draws whatever the reader last held)."""
    from modules import device_page
    if held:
        hold(monkeypatch, _ref(), [_dev(h) for h in ("r2", "r6")])
    monkeypatch.setattr(device_page, "find_device", lambda name, ref=None: (_ref(), _dev(name)))


def _page(lab, monkeypatch, host="r6", held=True):  # noqa: F811
    """The real Overview route, after `_ready`."""
    _ready(monkeypatch, held)
    return lab["client"].get(f"/v2/device/{host}/overview").get_data(as_text=True)


def _head(lab):  # noqa: F811
    """The network's repository head (`repo.git`): the Overview draws what is committed and
    commits nothing."""
    from modules.nsot import repo as R
    return R.git(lab["repo"], "rev-parse", "HEAD")[1]


def _give_r6(lab, line):  # noqa: F811
    from modules.nsot.repo import GoldenItem, save_golden
    save_golden("Lab", [GoldenItem("r6", lab["r6"] + line, "203.0.113.16", platform="cisco_iosxe")],
                source="capture", actor="t", baseline=False)


class TestTheIntentRow:
    def test_a_golden_at_its_intent_is_ok(self, lab):  # noqa: F811
        from modules import device_page
        row = device_page.intent_check(_ref(), _dev("r2"))
        assert row["name"] == "Intent" and row["state"] == "ok", row
        assert not row["on_device"] and not row["in_intent"]

    def test_a_line_only_the_device_has_is_named(self, lab):  # noqa: F811
        from modules import device_page
        _give_r6(lab, "cdp run\n")
        row = device_page.intent_check(_ref(), _dev("r6"))
        assert row["state"] == "warn", row
        assert row["on_device"] == ["cdp run"] and row["in_intent"] == []
        assert "on the device that intent does not have" in row["text"]
        # C1832: each line carries its own explanation, aligned with its list.
        assert row["on_device_why"] == ["not explained by a rule"] and row["in_intent_why"] == []

    def test_drift_clean_and_intent_differing_are_both_drawn(self, lab, monkeypatch):  # noqa: F811
        _give_r6(lab, "cdp run\n")
        _ready(monkeypatch)
        acted, head = _acted(monkeypatch), _head(lab)
        html = lab["client"].get("/v2/device/r6/overview").get_data(as_text=True)
        assert (acted, _head(lab)) == ([], head), "drawing the departure reads no device and commits nothing"
        assert "on the device, not in intent:" in html and "<code>cdp run</code>" in html

    def test_the_lines_are_one_level_down_closed_and_counted(self, lab, monkeypatch):  # noqa: F811
        """Board restore-or-keep A: the departure's lines are folded under "The N lines, both
        directions, masked", closed by default and held open across a redraw (`data-keep`),
        N the check's own lines on both sides."""
        import re

        from modules import device_page
        _give_r6(lab, "cdp run\n")
        html = _page(lab, monkeypatch)
        row = device_page.intent_check(_ref(), _dev("r6"))
        assert row["state"] == "warn" and row["on_device"] == ["cdp run"], row
        fold = re.search(r'<details class="drift-open" data-keep="intent-lines"([^>]*)>(.*?)'
                         r'</details>', html, re.S)
        assert fold and " open" not in fold.group(1), html[:600]
        assert "<summary>The 1 line, both directions, masked</summary>" in fold.group(2)
        assert "on the device, not in intent:" in fold.group(2)
        assert "<code>cdp run</code>" in fold.group(2)
        # C1832: one line a row, its explanation beside it, never run together on one line.
        assert ('<span class="check-line"><code>cdp run</code> <span class="muted small">not '
                'explained by a rule</span></span>') in fold.group(2), fold.group(2)

    def test_no_golden_is_unknown_never_ok(self, lab):  # noqa: F811
        from modules import device_page
        row = device_page.intent_check(_ref(), _dev("r9"))
        assert row["state"] == "unknown"

    def test_a_first_boot_intent_names_seed_intent_not_a_template_error(  # noqa: F811
            self, lab, monkeypatch):
        """C1188 (W4 step 43, 2026-10-17): s5's Intent check printed the template's raw
        exception (`_common.j2` line 6, `services`, the intent's 35 keys) and never named
        Actions › Seed intent…. A device whose committed intent is onboarding's bootstrap
        (`hostvars.is_bootstrap_only`, the plan's own test) says so, and what to do."""
        from modules import device_page
        from modules.nsot import hostvars
        real = hostvars.read_committed

        def committed(repo, host, *a, **k):
            if host == "r6":
                return {"hostname": "r6", "bootstrap": {"source": "ztp"},
                        "secret_refs": {}, "unmodeled": []}
            return real(repo, host, *a, **k)

        monkeypatch.setattr(hostvars, "read_committed", committed)
        row = device_page.intent_check(_ref(), _dev("r6"))
        assert row["state"] == "unknown", row
        assert row["text"] == ("Intent can't be checked yet: r6's intent is its first-boot "
                               "config. Next: More › Start intent from saved config…"), row
        # The control: a device with its full intent is checked as before.
        assert device_page.intent_check(_ref(), _dev("r2"))["state"] == "ok"

    def test_c1213_a_first_boot_row_keeps_the_comparison_s_words_behind_details(  # noqa: F811
            self, lab, monkeypatch):
        """C1213 (C1188's remainder): the Overview's Intent row said the short form only, the
        comparison's own words nowhere. They wait behind Details, closed, masked; a device
        whose intent is checked draws no Details."""
        import re

        from modules import device_page
        from modules.nsot import hostvars
        real = hostvars.read_committed

        def committed(repo, host, *a, **k):
            if host == "r6":
                return {"hostname": "r6", "bootstrap": {"source": "ztp"},
                        "secret_refs": {}, "unmodeled": []}
            return real(repo, host, *a, **k)

        monkeypatch.setattr(hostvars, "read_committed", committed)
        row = device_page.intent_check(_ref(), _dev("r6"))
        assert row["state"] == "unknown" and row["details"], row
        assert row["details"] not in row["text"], row
        html = _page(lab, monkeypatch)
        fold = re.search(r'<details class="drift-open" data-keep="intent-details"'
                         r' data-intent-details([^>]*)>(.*?)</details>', html, re.S)
        assert fold and " open" not in fold.group(1), html[:800]
        from markupsafe import escape
        assert "<summary>Details</summary>" in fold.group(2)
        assert str(escape(row["details"])) in fold.group(2), fold.group(2)
        assert "Intent can&#39;t be checked yet" in html or "Intent can't be checked yet" in html
        # The control: r2's checked intent carries no comparison words to fold.
        assert not device_page.intent_check(_ref(), _dev("r2")).get("details")
        assert "data-intent-details" not in _page(lab, monkeypatch, host="r2")
        # Masked on the way out: comparison words quoting a secret line fold it masked.
        from modules.nsot import intent_match
        monkeypatch.setattr(intent_match, "intent_match", lambda *a, **k: {
            "state": "unknown", "why": "near: snmp-server community examplecomm RO",
            "lines": [], "classes": [], "vtp_mode": ""})
        masked = device_page.intent_check(_ref(), _dev("r6"))["details"]
        assert "examplecomm" not in masked and "<redacted:snmp_community>" in masked, masked


class TestTheProfileItInherits:
    def test_the_profile_commit_is_drawn_beside_the_intent_commit(self, lab, monkeypatch):  # noqa: F811
        from modules import device_page
        from modules.nsot import profile_propose as pp
        assert pp.apply("Lab", pp.propose("Lab")["hash"], "op@example.invalid")["outcome"] == "committed"
        rec = device_page.records(_ref(), _dev("r6"))
        assert rec["intent"]["sha"] and rec["profile"]["sha"] and rec["profile"]["sha"] != rec["intent"]["sha"]
        _ready(monkeypatch)
        acted, head = _acted(monkeypatch), _head(lab)
        html = lab["client"].get("/v2/device/r6/overview").get_data(as_text=True)
        assert (acted, _head(lab)) == ([], head), "drawing the profile's commit reads no device and commits nothing"
        assert "Inherits" in html and rec["profile"]["sha"] in html

    def test_an_inherited_profile_is_drawn_as_its_network_s(self, lab, monkeypatch):  # noqa: F811
        """C1362: a profile read from Default's repository (`records`' ``from``, held by
        tests/test_profile_inheritance.py) is drawn as Default's, its commit beside it."""
        from modules import device_page
        from modules.nsot import profile_propose as pp
        assert pp.apply("Lab", pp.propose("Lab")["hash"], "op@example.invalid")["outcome"] == "committed"
        real = device_page.records

        def inherited(ref, dev):
            got = real(ref, dev)
            got["profile"]["from"] = "Default"
            return got
        from flask import render_template

        from app import app
        from routes.device_v2 import _overview_ctx
        own = real(_ref(), _dev("r6"))["profile"]
        assert own["sha"] and own["from"] == "", own     # the lab's network has its own
        monkeypatch.setattr(device_page, "records", inherited)
        hold(monkeypatch, _ref(), [_dev("r6")])
        with app.test_request_context("/v2/device/r6/overview"):
            html = render_template("v2/_overview.html", **_overview_ctx(_ref(), _dev("r6")))
        assert f"Default's monitoring profile <span class=\"mono\">{own['sha']}</span>" in html

    def test_no_profile_draws_no_inherits_line(self, lab, monkeypatch):  # noqa: F811
        from modules import device_page
        assert device_page.records(_ref(), _dev("r6"))["profile"] == {}
        _ready(monkeypatch)
        acted, head = _acted(monkeypatch), _head(lab)
        html = lab["client"].get("/v2/device/r6/overview").get_data(as_text=True)
        assert (acted, _head(lab)) == ([], head), "drawing the Overview reads no device and commits nothing"
        assert "<dt>Inherits</dt>" not in html
