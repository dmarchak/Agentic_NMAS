"""C2548: a fresh install's first device can be brought in with NetBox writes off.

The master switch comes on only with the confirm of an operation that writes to NetBox, its
person having ticked the box that says so (C619, board F3). Only a NetBox job's confirm drew that
box, and an import needs a device, so the first device could not be onboarded or adopted. Verify
was worse than refused: it rotated the device's credential, then stopped at NetBox.

On test_profile_new_devices' pending r7 and test_adopt_apply's r2, the switch a state this file
holds and its write recorded:

- Verify's and Adopt's previews say the switch is off and draw the box, and draw none while it
  is on;
- a confirm without the box sends nothing to the device and names the box;
- a confirm with it turns the switch on once what was previewed holds, never when it moved, and
  before anything is sent; who and with which confirm are on the installation's record.
"""

import pytest

from tests.test_adopt_apply import HOST, _apply, _plan as _adopt_plan
from tests.test_adopt_apply import lab as adopt_lab  # noqa: F401 (the fixture)
from tests.test_adopt_v2 import FORM, _plan as _adopt_page_plan
from tests.test_device_capture_v2 import lab as page_lab  # noqa: F401 (the fixture)
from tests.test_profile_apply import lab  # noqa: F401 (the fixture)
from tests.test_profile_new_devices import CONFIRM, IP7, pending  # noqa: F401 (the fixture)

BOX = 'name="permit_writes"'
WHO = "op@example.invalid"


@pytest.fixture
def switch(monkeypatch, tmp_path):
    """The master switch, off, and the installation's record in a folder of its own."""
    from modules import installation_settings as IS
    from modules import netbox_guard

    state = {"on": False, "writes": []}

    def write(values, actor=""):
        state["writes"].append((dict(values), actor))
        state["on"] = values["netbox_allow_writes"]
        return {"ok": True}
    monkeypatch.setattr(netbox_guard, "writes_allowed", lambda: state["on"])
    monkeypatch.setattr("modules.settings_schema.write_settings", write)
    monkeypatch.setattr(IS, "_path", lambda name: str(tmp_path / name))
    return state


def _recorded():
    from modules import installation_settings as IS
    return [(r["actor"], r["reason"]) for r in IS.changes(kinds=("netbox_writes_on",))["rows"]]


class TestVerify:
    def _preview(self, p):
        from modules.nsot.onboard import phase_two_plan
        s = p["steps"]([p["before"]])
        return phase_two_plan(p["repo"], "r7", "Lab", online=s["online"], reach=s["reach"],
                              capture=s["capture"])

    def _run(self, p, monkeypatch, captures, confirmed, **kw):
        """Phase two with its NetBox step the product's own name, as Verify runs it."""
        from modules.nsot import onboard
        steps = p["steps"](captures)
        netbox = steps.pop("netbox")
        monkeypatch.setattr(onboard, "create_netbox_record", netbox)
        return onboard.run_phase_two(p["repo"], "r7", "Lab", actor=WHO, confirmed=confirmed,
                                     **steps, **kw)

    @pytest.mark.parametrize("on,state", [(False, "at_apply"), (True, "pass")])
    def test_the_preview_says_whether_the_switch_is_on(self, pending, switch, on, state):  # noqa: F811
        from modules.preview_confirm import onboard_verify_preview
        switch["on"] = on
        plan = self._preview(pending)
        assert plan["ok"] and plan["writes_allowed"] is on
        (gate,) = [g for g in onboard_verify_preview(plan, CONFIRM)["targets"][0]["gates"]
                   if g["name"].startswith("NetBox writes")]
        assert gate["state"] == state

    def test_without_the_box_nothing_is_sent_and_the_credential_stays(self, pending, switch,  # noqa: F811
                                                                      monkeypatch):
        plan = self._preview(pending)
        out = self._run(pending, monkeypatch, [pending["before"]], plan["fingerprint"])
        assert out["ok"] is False and out["stopped_at"] == "rotate"
        assert "turn NetBox writes on with this confirm" in out["reason"]
        assert "Nothing was sent" in out["reason"]
        assert pending["rotated"] == [] and pending["sent"] == [] and switch["writes"] == []

    def test_with_the_box_the_switch_is_on_before_anything_is_sent(self, pending, switch,  # noqa: F811
                                                                   monkeypatch):
        plan, at, real = self._preview(pending), [], pending["steps"]

        def steps(captures):
            got = real(captures)
            rotate = got["rotate"]
            got["rotate"] = lambda *a, **k: (at.append(switch["on"]), rotate(*a, **k))[1]
            return got
        out = self._run(dict(pending, steps=steps), monkeypatch,
                        [pending["before"], pending["after"], pending["after"]],
                        plan["fingerprint"], permit_writes=True)
        assert out["ok"] is True, out["reason"]
        assert at == [True] and switch["writes"] == [({"netbox_allow_writes": True}, WHO)]
        assert _recorded() == [(WHO, "with the confirm of Verify of r7")]

    def test_a_device_that_moved_leaves_the_switch_off(self, pending, switch, monkeypatch):  # noqa: F811
        plan = self._preview(pending)
        moved = pending["before"].replace("hostname r7", "hostname r7\n!")
        out = self._run(pending, monkeypatch, [moved], plan["fingerprint"], permit_writes=True)
        assert out["ok"] is False and "changed since the preview" in out["reason"]
        assert switch["writes"] == [] and _recorded() == []

    @pytest.mark.parametrize("on", [False, True])
    def test_the_page_draws_the_box_and_sends_it(self, page_lab, switch, monkeypatch, on):  # noqa: F811
        from modules.nsot import onboard as O
        switch["on"] = on
        monkeypatch.setattr(O, "phase_two_plan", lambda *a, **k: {
            "ok": True, "device": "r7", "mgmt_ip": IP7, "writes_allowed": on,
            "fingerprint": "f" * 64, "verify": {"state": "answered"}})
        html = page_lab["client"].post("/v2/onboard/r7/verify/preview",
                                       data={"list_name": "Lab"}).get_data(as_text=True)
        assert "Verify r7" in html and (BOX in html) is (not on), html[:800]
        asked = []
        monkeypatch.setattr(O, "run_phase_two", lambda *a, **k: asked.append(
            k["permit_writes"]) or {"ok": False, "reason": "stopped", "steps": []})
        for sent in ({"permit_writes": "on"}, {}):
            page_lab["client"].post("/v2/onboard/r7/verify", data={
                "list_name": "Lab", "fingerprint": "f" * 64, **sent})
        assert asked == [True, False]


class TestAdopt:
    def test_the_preview_is_made_and_names_the_box(self, adopt_lab, switch):  # noqa: F811
        out = _adopt_plan(adopt_lab)
        assert out["blocking"] == [] and out["fingerprint"] and out["writes_allowed"] is False
        (gate,) = [g for g in out["gates"] if g["name"] == "netbox_writes"]
        assert gate["state"] == "at_apply" and "NetBox writes are off" in gate["detail"]

    def test_without_the_box_nothing_is_sent(self, adopt_lab, switch):  # noqa: F811
        out = _apply(adopt_lab)
        assert out["ok"] is False and "Nothing was sent" in out["reason"], out["reason"]
        assert "turn NetBox writes on with this confirm" in out["reason"]
        assert adopt_lab["router"].sent == [] and switch["writes"] == []

    def test_with_the_box_it_adopts_and_records_who_turned_them_on(self, adopt_lab, switch):  # noqa: F811
        out = _apply(adopt_lab, permit_writes=True)
        assert out["ok"] is True, out["reason"]
        assert switch["on"] is True and adopt_lab["router"].sent
        assert _recorded() == [("op@example.com", f"with the confirm of the adoption of {HOST}")]

    def test_a_plan_that_moved_leaves_the_switch_off(self, adopt_lab, switch):  # noqa: F811
        out = _apply(adopt_lab, fingerprint="0" * 64, permit_writes=True)
        assert out["ok"] is False and "moved since the preview" in out["reason"]
        assert switch["writes"] == []

    @pytest.mark.parametrize("on", [False, True])
    def test_the_card_draws_the_box_and_sends_it(self, page_lab, monkeypatch, on):  # noqa: F811
        from modules.nsot import adopt, capture_job
        gates = [] if on else [{"name": "netbox_writes", "state": "at_apply", "detail": "off"}]
        monkeypatch.setattr(adopt, "plan", lambda *a, **k: _adopt_page_plan(
            writes_allowed=on, gates=gates))
        html = page_lab["client"].post("/v2/adopt/preview", data=FORM).get_data(as_text=True)
        assert "Adopt r9" in html and (BOX in html) is (not on)
        assert ("at the confirm" in html) is (not on) and "at_apply" not in html
        asked, ran = [], []
        monkeypatch.setattr(adopt, "apply", lambda *a, **k: asked.append(
            k["permit_writes"]) or {"ok": False, "reason": "", "steps": []})
        monkeypatch.setattr(capture_job, "start", lambda _l, _w, _a, work, **k: (
            ran.append(work("j")), "j")[1])
        for sent in ({"permit_writes": "on"}, {}):
            page_lab["client"].post("/v2/adopt/confirm",
                                    data=dict(FORM, fingerprint="f" * 64, **sent))
        assert asked == [True, False]


def test_history_says_who_turned_them_on_and_why(switch):
    from modules import history_sources as HS
    from modules import netbox_ops
    assert netbox_ops.permitted(True, WHO, "Verify of edge1") == ""
    (row,) = HS.installation_settings({"device": "", "since": None})["events"]
    assert row["what"].endswith("NetBox writes turned on")
    assert dict(row["record"])["Reason"] == "with the confirm of Verify of edge1"


def test_a_switch_that_could_not_be_written_sends_nothing(switch, monkeypatch):
    from modules import netbox_ops
    monkeypatch.setattr("modules.settings_schema.write_settings",
                        lambda *a, **k: {"ok": False, "error": "the store is unreadable"})
    assert "the store is unreadable" in netbox_ops.permitted(True, WHO, "Verify of edge1")
    assert _recorded() == []
