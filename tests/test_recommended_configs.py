"""Monitoring › Profile's Recommended configurations (C4471, board recommended-configs; the
operator, 2026-12-06: "The coverage profile should include recommended configurations like
archive, syslog, etc, and give users a 1 button click option to add them to intent and
deploy.").
- **The reading is Coverage's:** each device's committed golden holds the archive block with a
  path line or not (the real r4 and s1 fleet configurations with their archive spliced in, as
  tests/test_dampening_and_archive_intent.py splices it), an unread golden is unknown, never
  lacking; whether committed intent holds it rides beside (`prerequisites.standing`), and
  `monitoring_coverage.fleet` carries it per device.
- **The count:** held of read, the devices lacking it in Coverage's order, those whose intent
  holds it already, those not read (`monitoring_profile_page.recommended`).
- **One plan across devices:** `prerequisites.offer_many` is each device's own `offer` (the
  one code path C4470's offer takes), their steps one CHANGE plan; at most `per_plan()`
  devices, the rest left; a device that cannot be offered is named and left out; none, refused.
- **The page:** the row with its count and Add to the N missing it…, the plan's own card drawn in
  the slot under the profile after one read per device, Approve bound to its hash, nothing
  committed or sent before it; Cancel empties the slot.
"""

import json
import re
import subprocess
from html import unescape

import pytest

from modules.nsot import prerequisites as P
from tests import coverage_held
from tests.test_dampening_and_archive_intent import _cfg, _with_archive
from tests.test_committed_before_p1 import host  # noqa: F401 (the fixture)
from tests.test_plan_description_deploy import lab  # noqa: F401 (the fixture)
from tests.test_prerequisites import FS_IOS, FS_XE, _plan

# Profile's counts are the coverage reader's held grid, read into the test's own store (C4554).
pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")


class TestTheReading:
    def test_a_golden_holding_the_archive_holds_it_in_each_dialect(self):
        for device in ("r4", "s1"):
            got = P.standing(_with_archive(device), {})
            assert got == {"archive": {"golden": True, "intent": False}}, device

    def test_a_golden_without_one_lacks_it_and_an_unread_one_is_unknown(self):
        assert P.standing(_cfg("r4"), {}) == {"archive": {"golden": False, "intent": False}}
        assert P.standing(None, {}) == {"archive": {"golden": None, "intent": False}}

    def test_an_archive_block_without_a_path_is_not_one(self):
        text = _with_archive("r4", [" log config", "  logging enable"])
        assert P.standing(text, {})["archive"]["golden"] is False

    def test_intent_holding_it_is_said_beside(self):
        got = P.standing(_cfg("r4"), {"archive": {"path": "bootflash:mercury-arch"}})
        assert got == {"archive": {"golden": False, "intent": True}}


class TestTheCount:
    def test_held_of_read_the_missing_in_order_and_the_unread_apart(self):
        from modules.monitoring_profile_page import recommended
        c = {"devices": [
            {"host": "r1", "recommended": {"archive": {"golden": True, "intent": True}}},
            {"host": "r3", "recommended": {"archive": {"golden": False, "intent": False}}},
            {"host": "r2", "recommended": {"archive": {"golden": False, "intent": True}}},
            {"host": "r4", "recommended": {"archive": {"golden": None, "intent": False}}},
            {"host": "r5"}]}
        assert recommended(c) == [{
            "key": "archive", "words": "a configuration archive",
            "why": P.PREREQUISITES["archive"].why, "hold": 1, "of": 3,
            "missing": ["r3", "r2"], "in_intent": ["r2"], "unknown": ["r4"]}]


class TestOnePlanAcrossDevices:
    def test_each_device_s_own_offer_one_plan(self, host):  # noqa: F811
        asked = []
        got = P.offer_many("Lab", ["r2", "s1"], "archive",
                           reader=lambda d, c: asked.append((d["hostname"], c)) or FS_XE)
        assert got["ok"] and got["devices"] == ["r2", "s1"] and got["refused"] == []
        assert got["params"] == {"steps": _plan("r2", "bootflash:mercury-arch")["steps"]
                                 + _plan("s1", "bootflash:mercury-arch")["steps"]}
        assert sorted(asked) == [("r2", "show file systems"), ("s1", "show file systems")]

    def test_the_first_per_plan_devices_and_the_rest_left(self, host):  # noqa: F811
        hosts = ["r2"] + [f"r9{n}" for n in range(7)]
        got = P.offer_many("Lab", hosts, "archive", reader=lambda d, c: FS_XE)
        assert P.per_plan() == 5
        assert got["devices"] == ["r2"] and got["left"] == hosts[5:]
        assert [r["device"] for r in got["refused"]] == hosts[1:5]
        assert got["refused"][0]["why"] == "r90 has no committed intent"
        assert len(got["params"]["steps"]) == 2

    def test_none_offered_is_refused_naming_each(self, host):  # noqa: F811
        got = P.offer_many("Lab", ["r90", "r91"], "archive", reader=lambda d, c: FS_XE)
        assert got["ok"] is False
        assert got["refused"] == ("no device could be offered: r90 has no committed intent; "
                                  "r91 has no committed intent")

    def test_no_device_or_a_key_no_prerequisite_has(self, host):  # noqa: F811
        assert P.offer_many("Lab", [], "archive") == {
            "ok": False, "refused": "no device of Lab lacks a configuration archive"}
        assert P.offer_many("Lab", ["r2"], "ntp")["refused"].startswith("'ntp' is not")


def _answering(monkeypatch, asked: list):
    """Each device's session stood in at the connection: r2 answers the real IOS-XE capture,
    s1 the real vIOS one; each command sent recorded with its device."""
    answers = {"r2": FS_XE, "s1": FS_IOS}

    def session(device, fn):
        class Conn:
            def send_command(self, command, **kw):
                asked.append((device["hostname"], command))
                return answers[device["hostname"]]
        return fn(Conn())
    monkeypatch.setattr("modules.connection.with_temp_connection", session)


def _head(repo):
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


class TestThePage:
    URL = "/v2/monitoring/profile/recommended/archive?list=Lab"

    def test_the_row_counts_from_coverage_and_offers_one_press(self, lab,  # noqa: F811
                                                              monkeypatch):
        asked = []
        _answering(monkeypatch, asked)
        before = _head(lab["repo"])
        coverage_held.read(monkeypatch, "Lab")
        body = unescape(lab["client"].get("/v2/monitoring/profile?list=Lab")
                        .get_data(as_text=True))
        assert asked == [] and _head(lab["repo"]) == before and lab["calls"] == [], \
            "drawing the count reads no device and writes nothing: Coverage's reading is local"
        row = re.search(r'<tr data-recommended="archive">(.*?)</tr>', body, re.S)
        assert row, "Recommended configurations draws the archive's row"
        row = row.group(1)
        assert "A configuration archive" in row and "0 of 2 hold it" in row
        assert "r2, s1 lack it" in row and ">Add to the 2 missing it…<" in row
        assert f'hx-get="{self.URL}"' in row and 'hx-target="#prereq-rec-archive"' in row
        assert '<div id="prereq-rec-archive" class="prereq-offer" data-prereq-state="closed">' \
            in body, "the slot sits outside the table its intent's change redraws"
        assert body.index('id="prereq-rec-archive"') > body.index("</section>")

    def test_the_press_draws_one_plan_for_both_approve_bound(self, lab,  # noqa: F811
                                                             monkeypatch):
        from modules import plan_engine as E
        asked = []
        _answering(monkeypatch, asked)
        before = _head(lab["repo"])
        resp = lab["client"].get(self.URL, headers={"HX-Request": "true"})
        raw = resp.get_data(as_text=True)
        html = unescape(raw)
        assert resp.status_code == 200, html[:400]
        assert sorted(asked) == [("r2", "show file systems"), ("s1", "show file systems")]
        assert 'id="prereq-rec-archive"' in html and 'data-prereq-state="card"' in html
        assert ("Configure a configuration archive on r2, s1</strong>: added to each one’s "
                "intent, then deployed. Approve it once") in html
        hidden = json.loads(unescape(re.search(r'name="params" value="([^"]*)"', raw).group(1)))
        assert hidden == {"steps": _plan("r2", "bootflash:mercury-arch")["steps"]
                          + _plan("s1", "flash0:mercury-arch")["steps"]}, \
            "each device's own file system, from its own answer"
        want = E.preview("Lab", E.CHANGE, hidden)["hash"]
        assert re.search(r'hx-post="/v2/plans/approve\?list=Lab"[^>]*hx-vals=\'\{"hash": "'
                         + want, html), "Approve is the plan card's own, bound to its hash"
        assert self.URL + "&amp;close=1" in raw
        assert _head(lab["repo"]) == before and lab["calls"] == [], \
            "nothing committed or deployed until Approve"

    def test_cancel_empties_the_slot_and_reads_nothing(self, lab, monkeypatch):  # noqa: F811
        asked = []
        _answering(monkeypatch, asked)
        before = _head(lab["repo"])
        html = lab["client"].get(self.URL + "&close=1").get_data(as_text=True)
        assert html.strip() == ('<div id="prereq-rec-archive" class="prereq-offer" '
                                'data-prereq-state="closed"></div>')
        assert asked == [] and _head(lab["repo"]) == before and lab["calls"] == []

    def test_a_key_not_recommended_is_refused_in_place(self, lab, monkeypatch):  # noqa: F811
        asked = []
        _answering(monkeypatch, asked)
        html = unescape(lab["client"].get(
            "/v2/monitoring/profile/recommended/ntp?list=Lab").get_data(as_text=True))
        assert "Couldn't offer it: 'ntp' is not a recommended configuration." in html
        assert asked == [] and lab["calls"] == []

    def test_a_device_holding_it_is_counted_and_never_offered(self, lab,  # noqa: F811
                                                               monkeypatch):
        """s1's committed golden holds the archive (its block spliced in as the fleet's s1
        holds it): 1 of 2, the press names r2 alone, and the plan reads and configures r2
        alone."""
        from modules import prometheus_targets
        read = prometheus_targets.read_golden

        def golden(ref, host):
            text = read(ref, host)
            return text + "archive\n path flash0:mercury-arch\n!\n" if host == "s1" else text
        monkeypatch.setattr(prometheus_targets, "read_golden", golden)
        asked = []
        _answering(monkeypatch, asked)
        coverage_held.read(monkeypatch, "Lab")
        body = unescape(lab["client"].get("/v2/monitoring/profile?list=Lab")
                        .get_data(as_text=True))
        row = re.search(r'<tr data-recommended="archive">(.*?)</tr>', body, re.S).group(1)
        assert "1 of 2 hold it" in row and "r2 lacks it" in row and ">Add to r2…<" in row
        raw = lab["client"].get(self.URL, headers={"HX-Request": "true"}).get_data(as_text=True)
        assert asked == [("r2", "show file systems")]
        hidden = json.loads(unescape(re.search(r'name="params" value="([^"]*)"', raw).group(1)))
        assert hidden == _plan("r2", "bootflash:mercury-arch")
        assert lab["calls"] == []

    def test_a_device_whose_intent_holds_it_is_said_and_deployed_alone(self, lab,  # noqa: F811
                                                                       monkeypatch):
        """r2's committed intent holds the archive and its golden does not: the row says so,
        and the plan deploys r2 from its intent, reading nothing of it, beside s1's two steps."""
        from modules.nsot import hostvars
        held = hostvars.read_committed

        def with_archive(repo, name):
            doc = held(repo, name)
            return dict(doc, archive={"path": "bootflash:mercury-arch"}) if name == "r2" else doc
        monkeypatch.setattr(hostvars, "read_committed", with_archive)
        asked = []
        _answering(monkeypatch, asked)
        coverage_held.read(monkeypatch, "Lab")
        body = unescape(lab["client"].get("/v2/monitoring/profile?list=Lab")
                        .get_data(as_text=True))
        row = re.search(r'<tr data-recommended="archive">(.*?)</tr>', body, re.S).group(1)
        assert "0 of 2 hold it" in row and "· r2 holds it in intent, deployed alone" in row
        raw = lab["client"].get(self.URL, headers={"HX-Request": "true"}).get_data(as_text=True)
        html = unescape(raw)
        assert asked == [("s1", "show file systems")], "r2's value is its intent's: not read"
        assert "added to each one’s intent, then deployed (r2: deployed from the intent that " \
               "holds it)" in html
        hidden = json.loads(unescape(re.search(r'name="params" value="([^"]*)"', raw).group(1)))
        assert hidden == {"steps": [{"operation": "intent-deploy", "params": {"device": "r2"}}]
                          + _plan("s1", "flash0:mercury-arch")["steps"]}
        assert lab["calls"] == []

    def test_a_plan_over_more_than_it_holds_names_who_waits_and_who_is_not_in_it(
            self, lab, monkeypatch):  # noqa: F811
        """The press's drawing (`prerequisite_drawn`) of `offer_many`'s answer for r2 and seven
        devices without committed intent: four of them in the plan's five places, refused and
        named in one line; the other three left, named, to be offered again."""
        from routes.device_v2 import prerequisite_drawn
        asked = []
        _answering(monkeypatch, asked)
        got = P.offer_many("Lab", ["r2"] + [f"r9{n}" for n in range(7)], "archive")
        o = {"key": "archive", "network": "Lab", "slot": "rec-archive", "across": True,
             "url": self.URL, "device": ", ".join(got["devices"])}
        with lab["client"].application.test_request_context(self.URL):
            html = unescape(prerequisite_drawn(o, "Lab", got).get_data(as_text=True))
        assert asked == [("r2", "show file systems")], "only the device it can offer is read"
        assert ("Not in this plan: r90 has no committed intent; r91 has no committed intent; "
                "r92 has no committed intent; r93 has no committed intent.") in html
        assert ("3 more lack it (r94, r95, r96): a plan configures 5 devices at most, so they "
                "are offered again here once this one has run.") in html
        assert "Configure a configuration archive on r2</strong>: added to each one’s" in html
