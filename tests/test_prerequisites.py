"""A command's prerequisite configurations (C4470; modules/nsot/prerequisites.py): the offer to
configure what a refused command needs, as THE plan a change to a device's intent is.
- **The archive's offer:** r2's committed intent holds no archive (the host's committed
  document), so the offer is `plan_engine.CHANGE`'s two steps, ``archive.path`` from absent to
  the device's default file system and ``mercury-arch`` (from the real ``show file systems``
  captures: IOS-XE's ``bootflash:``, vIOS's ``flash0:``), then its deploy; the plan engine
  previews it and its deploy sends the archive block alone.
- **Read once, or not at all:** the read is the allowlisted ``show file systems`` on the
  inventory's device; a caller holding it already (Restore's preview) passes it and nothing is
  read; intent already holding the archive offers the deploy alone and reads nothing.
- **Refused, naming what was compared:** a key no prerequisite has, a network Mercury does not
  hold, a device with no committed intent or not in the inventory, an answer naming no default
  file system, a read that fails.
"""
import os
import re

import pytest

from modules import plan_engine as E
from modules.nsot import prerequisites as P
from tests.test_committed_before_p1 import host  # noqa: F401 (the fixture)
from tests.test_plan_description_deploy import lab  # noqa: F401 (the fixture)


def _cap(name: str) -> str:
    here = os.path.join(os.path.dirname(__file__), "fixtures", "operational", name)
    with open(here, encoding="utf-8") as f:
        return f.read()


FS_XE = _cap("r1__show_file_systems.txt")
FS_IOS = _cap("s1__show_file_systems.txt")
ABSENT = {"__absent__": True}


def _plan(host_name: str, path: str) -> dict:
    return {"steps": [
        {"operation": "intent-edit", "params": {"device": host_name, "changes": [
            {"path": "archive.path", "before": ABSENT, "after": path}]}},
        {"operation": "intent-deploy", "params": {"device": host_name}}]}


def _inventory(monkeypatch, *rows):
    monkeypatch.setattr("modules.nsot.restore._devices_of", lambda list_name: [
        dict(r) for r in rows])


class TestTheArchive:
    def test_r2_without_one_is_offered_its_intent_change_then_its_deploy(self, lab):  # noqa: F811
        got = P.offer("Lab", "r2", "archive", answer=FS_XE)
        assert got == {"ok": True, "key": "archive", "words": "a configuration archive",
                       "why": P.PREREQUISITES["archive"].why, "plan": "change",
                       "value": "bootflash:mercury-arch", "deploy_only": False,
                       "params": _plan("r2", "bootflash:mercury-arch")}
        preview = E.preview("Lab", E.CHANGE, got["params"])
        assert preview["ok"], preview.get("refused")
        assert [s["kind"] for s in preview["steps"]] == ["intent-edit", "intent-deploy"]
        program = preview["steps"][1]["drawn"]["program"]
        assert "archive" in program and " path bootflash:mercury-arch" in program, program

    def test_the_value_is_the_default_file_system_each_dialect_reports(self, host):  # noqa: F811
        assert P.offer("Lab", "r2", "archive", answer=FS_IOS)["value"] == "flash0:mercury-arch"
        assert P.offer("Lab", "r2", "archive", answer=FS_XE)["value"] == \
            "bootflash:mercury-arch"

    def test_the_read_is_show_file_systems_on_the_inventory_s_device(self, host,  # noqa: F811
                                                                     monkeypatch):
        _inventory(monkeypatch, {"hostname": "r2", "ip": "192.0.2.12"})
        asked = []
        got = P.offer("Lab", "r2", "archive",
                      reader=lambda device, command: asked.append((device["ip"], command))
                      or FS_XE)
        assert asked == [("192.0.2.12", "show file systems")]
        assert got["params"] == _plan("r2", "bootflash:mercury-arch")

    def test_intent_holding_it_offers_the_deploy_alone_and_reads_nothing(self, host,  # noqa: F811
                                                                         monkeypatch):
        from modules.nsot import hostvars
        held = hostvars.read_committed
        monkeypatch.setattr(hostvars, "read_committed", lambda repo, name: dict(
            held(repo, name), archive={"path": "bootflash:mercury-arch"}))

        def never(device, command):
            raise AssertionError("read when intent holds it")
        got = P.offer("Lab", "r2", "archive", reader=never)
        assert got["ok"] and got["deploy_only"] is True
        assert got["value"] == "bootflash:mercury-arch"
        assert got["params"] == {"steps": [{"operation": "intent-deploy",
                                            "params": {"device": "r2"}}]}


class TestTheRefusals:
    def test_a_key_no_prerequisite_has(self, host):  # noqa: F811
        assert P.offer("Lab", "r2", "ntp") == {"ok": False, "refused": (
            "'ntp' is not a prerequisite Mercury can configure (archive)")}

    def test_a_network_mercury_does_not_hold(self, host):  # noqa: F811
        assert P.offer("Nowhere", "r2", "archive", answer=FS_XE) == {
            "ok": False, "refused": "'Nowhere' is not a network Mercury holds"}

    def test_a_device_with_no_committed_intent(self, host):  # noqa: F811
        got = P.offer("Lab", "r99", "archive", answer=FS_XE)
        assert got == {"ok": False, "refused": "r99 has no committed intent"}

    def test_a_device_not_in_the_inventory(self, host, monkeypatch):  # noqa: F811
        _inventory(monkeypatch, {"hostname": "s1", "ip": "192.0.2.11"})
        assert P.offer("Lab", "r2", "archive") == {
            "ok": False, "refused": "r2 is not in Lab's inventory"}

    def test_an_answer_naming_no_default_file_system(self, host):  # noqa: F811
        got = P.offer("Lab", "r2", "archive", answer="% Invalid input detected")
        assert got == {"ok": False, "refused": (
            "r2: `show file systems` names no default file system (no line marked `*`), so "
            "there is nowhere to name for the archive")}

    def test_a_read_that_fails(self, host, monkeypatch):  # noqa: F811
        _inventory(monkeypatch, {"hostname": "r2", "ip": "192.0.2.12"})

        def fails(device, command):
            raise TimeoutError("no answer in 60 s")
        assert P.offer("Lab", "r2", "archive", reader=fails) == {"ok": False, "refused": (
            "`show file systems` on r2 could not be read (TimeoutError: no answer in 60 s)")}

    def test_the_default_read_refuses_a_command_off_the_allowlist(self):
        with pytest.raises(ValueError):
            P._read({"hostname": "r2"}, "configure terminal")


def _answering(monkeypatch, answer: str, asked: list):
    """The device's session stood in at the connection (`with_temp_connection`): each command
    sent recorded, *answer* its answer."""
    class Conn:
        def send_command(self, command, **kw):
            asked.append(command)
            return answer
    monkeypatch.setattr("modules.connection.with_temp_connection",
                        lambda device, fn: fn(Conn()))


def _head(repo):
    import subprocess
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


class TestTheRoute:
    URL = "/v2/device/r2/prerequisite/archive?list=Lab"

    def test_configure_it_draws_the_plan_s_own_card_approve_bound_to_its_hash(
            self, lab, monkeypatch):  # noqa: F811
        import json
        import re
        from html import unescape
        asked = []
        _answering(monkeypatch, FS_XE, asked)
        before = _head(lab["repo"])
        resp = lab["client"].get(self.URL, headers={"HX-Request": "true"})
        raw = resp.get_data(as_text=True)
        html = unescape(raw)
        assert resp.status_code == 200, html[:400]
        assert asked == ["show file systems"], "one allowlisted read, nothing else sent"
        assert 'id="prereq-archive-r2"' in html and 'data-prereq-state="card"' in html
        assert "Configure a configuration archive on r2</strong>: added to r2’s intent, " \
               "then deployed" in html
        assert 'id="plan-card-prereq-archive-r2"' in html
        hidden = unescape(re.search(r'name="params" value="([^"]*)"', raw).group(1))
        assert json.loads(hidden) == _plan("r2", "bootflash:mercury-arch")
        want = E.preview("Lab", E.CHANGE, json.loads(hidden))["hash"]
        assert re.search(r'hx-post="/v2/plans/approve\?list=Lab"[^>]*hx-vals=\'\{"hash": "'
                         + want, html), "Approve is the plan card's own, bound to its hash"
        assert "/v2/device/r2/prerequisite/archive?list=Lab&amp;close=1" in raw, "Cancel"
        assert _head(lab["repo"]) == before and lab["calls"] == [], \
            "the offer commits nothing and deploys nothing until Approve"

    def test_an_offer_mercury_cannot_make_is_said_in_place(self, lab, monkeypatch):  # noqa: F811
        from html import unescape
        asked = []
        _answering(monkeypatch, "% Invalid input detected", asked)
        before = _head(lab["repo"])
        html = unescape(lab["client"].get(self.URL, headers={"HX-Request": "true"})
                        .get_data(as_text=True))
        assert 'data-prereq-state="refused"' in html
        assert ("Couldn't offer it: r2: `show file systems` names no default file system (no "
                "line marked `*`), so there is nowhere to name for the archive.") in html
        assert asked == ["show file systems"]
        assert _head(lab["repo"]) == before and lab["calls"] == [], "a refusal writes nothing"

    def test_cancel_empties_the_offer_s_place_and_reads_nothing(self, lab,  # noqa: F811
                                                                monkeypatch):
        asked = []
        _answering(monkeypatch, FS_XE, asked)
        before = _head(lab["repo"])
        html = lab["client"].get(self.URL + "&close=1", headers={"HX-Request": "true"}) \
            .get_data(as_text=True)
        assert html.strip() == ('<div id="prereq-archive-r2" class="prereq-offer" '
                                'data-prereq-state="closed"></div>')
        assert asked == []
        assert _head(lab["repo"]) == before and lab["calls"] == [], "Cancel writes nothing"


class TestWhatElseItsDeploySends:
    """C4472: a deploy of intent sends everything intent holds that the device lacks, so the
    plan configuring the archive may send more; each other top-level block is named."""

    PROGRAM = ("archive\n path bootflash:mercury-arch\n exit\n"
               "ipv6 access-list EDGE-WEB6-OUT\n"
               " permit ipv6 2001:DB8:10::/64 host 2001:DB8::53\n exit\n")

    def test_another_block_is_named_and_the_archive_is_not(self):
        assert P.others(self.PROGRAM, "archive") == ["ipv6 access-list EDGE-WEB6-OUT"]

    def test_the_archive_alone_names_nothing(self):
        assert P.others("archive\n path flash0:mercury-arch\nexit\nend\n", "archive") == []

    def test_on_the_card_beside_the_plan_from_its_own_preview(self, lab,  # noqa: F811
                                                              monkeypatch):
        """r2's intent gains a VRF r2's golden lacks: its deploy sends that block too, and the
        card says so above the plan's lines."""
        from html import unescape
        from modules.nsot import hostvars
        held = hostvars.read_committed

        def with_vrf(repo, name):
            doc = held(repo, name)
            return dict(doc, vrfs=list(doc.get("vrfs") or []) + [{"name": "EDGE-TEST", "settings": [], "address_families": []}]) \
                if name == "r2" else doc
        monkeypatch.setattr(hostvars, "read_committed", with_vrf)
        asked = []
        _answering(monkeypatch, FS_XE, asked)
        html = unescape(lab["client"].get(TestTheRoute.URL, headers={"HX-Request": "true"})
                        .get_data(as_text=True))
        also = re.search(r'<p class="small warn-text" data-prereq-also>(.*?)</p>', html, re.S)
        assert also, html[:600]
        assert also.group(1).startswith("Its deploy also sends what intent holds and the "
                                         "device lacks (r2: ")
        assert "archive" not in also.group(1).split("(r2: ", 1)[1]
        assert lab["calls"] == []


class TestTheOfferDrawn:
    def test_an_offer_names_its_words_and_slot(self):
        assert P.drawn("Lab", "r2", "archive") == {
            "state": "offer", "key": "archive", "device": "r2", "network": "Lab",
            "words": "a configuration archive", "lacks": "no configuration archive",
            "why": P.PREREQUISITES["archive"].why, "slot": "archive-r2"}

    def test_a_key_no_prerequisite_has_draws_none(self):
        assert P.drawn("Lab", "r2", "") == {} and P.drawn("Lab", "r2", "ntp") == {}
