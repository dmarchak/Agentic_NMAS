"""A read-only account's new password carried to every device that holds it (C3427,
`modules/nsot/read_account_replace.py`), on a credential store in this test's own folder; the
coverage, each device's rotation plan and the rotation run are faked at their seams (the
rotation's own order is tests/test_credential_rotation.py's `TestAnotherAccountTakesItsGivenPassword`).

- **The preview** names each device the coverage says holds the account, its masked program
  and fingerprint, and one fingerprint over them; it is refused, naming why, with no new
  password waiting, no device holding it, the coverage unreadable, a device it cannot plan or
  one whose intent names no reference; it writes nothing.
- **The apply** needs a verified person and the preview's fingerprint, else sends nothing;
  carries the pending password, never another, to each device in order; makes it current once
  every device took it, and stops at the first that did not, the new one still waiting.
- **No password** is in any answer.
"""
import json

import pytest

from modules import credentials as C
from modules.nsot import credential_rotation as cr
from modules.nsot import read_account_replace as RR

DEPLOY_PW, RO_PW, RO_NEW = "Deploy-Pass-5531", "ReadOnly-Pass-8812", "ReadOnly-Pass-9934"
HOLDERS = [{"network": "Default", "device": "edge1", "profile": "default", "holds": True},
           {"network": "Default", "device": "edge2", "profile": "default", "holds": True},
           {"network": "Default", "device": "edge3", "profile": "default", "holds": False},
           {"network": "Branch", "device": "edge4", "profile": "branch", "holds": True}]
REF = "read-account:profile:default"


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "_FILE", str(tmp_path / "credential_profiles.json"))
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    C.save_profile("default", username="netops", password=DEPLOY_PW)
    C.set_read_account("default", "mercury-ro", RO_PW, actor="op@x", verified="access")
    state = {"coverage": {"value": {"devices": HOLDERS}, "at": "2026-12-20T20:00:00Z",
                          "why": ""},
             "plans": {}, "runs": [], "states": {}, "refs": {}}
    monkeypatch.setattr("modules.nsot.read_account.held", lambda: state["coverage"])

    def plan(network, device, *, account=""):
        assert account == "mercury-ro"
        return state["plans"].get(device) or {
            "ok": True, "new_program": [f"username {account} privilege 1 algorithm-type "
                                        "scrypt secret <redacted>"],
            "fingerprint": f"fp-{device}"}
    monkeypatch.setattr(cr, "plan", plan)
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / name))

    def intent(repo, device):
        assert repo == str(tmp_path / "Default" / "config_repo")
        ref = state["refs"].get(device, REF)
        return {"users": [{"name": "netops", "secret_ref": "login:netops"},
                          {"name": "mercury-ro", **({"secret_ref": ref} if ref else {})}]}
    monkeypatch.setattr("modules.nsot.hostvars.read_committed", intent)

    def run(network, device, **kw):
        state["runs"].append({"device": device, **kw})
        return {"state": state["states"].get(device, cr.ROTATED_PERSISTED), "reason": "r"}
    monkeypatch.setattr("modules.nsot.rotate_op.run", run)
    return state


def _pend():
    C.set_read_account_pending("default", RO_NEW, actor="op@x", verified="access", now=7.0)


class TestThePreview:
    def test_each_device_holding_it_with_its_program_and_one_fingerprint(self, world, tmp_path):
        _pend()
        before = (tmp_path / "credential_profiles.json").read_text()
        p = RR.plan("default")
        assert p["ok"] is True and p["username"] == "mercury-ro"
        assert [(d["device"], d["fingerprint"], d["ref"]) for d in p["devices"]] == [
            ("edge1", "fp-edge1", REF), ("edge2", "fp-edge2", REF)]
        assert p["devices"][0]["program"] == [
            "username mercury-ro privilege 1 algorithm-type scrypt secret <redacted>"]
        assert len(p["fingerprint"]) == 16 and RR.plan("default")["fingerprint"] == p[
            "fingerprint"]
        assert (tmp_path / "credential_profiles.json").read_text() == before
        assert RO_NEW not in json.dumps(p) and world["runs"] == []

    def test_the_fingerprint_binds_each_device_s_plan(self, world):
        _pend()
        first = RR.plan("default")["fingerprint"]
        world["plans"]["edge2"] = {"ok": True, "new_program": ["x"], "fingerprint": "fp-moved"}
        assert RR.plan("default")["fingerprint"] != first

    @pytest.mark.parametrize("set_up,said", [
        (lambda w: None, "default's read-only account has no new password waiting"),
        (lambda w: (_pend(), w.update(coverage={"value": None, "why": "not read yet"})),
         "which devices hold it cannot be told (not read yet)"),
        (lambda w: (_pend(), w["coverage"]["value"].update(devices=HOLDERS[2:])),
         "no device holds default's read-only account mercury-ro, so there is nothing to "
         "carry it to"),
        (lambda w: (_pend(), w["plans"].update(edge2={"ok": False, "error": "no 'username "
                                                       "mercury-ro' line in the capture"})),
         "edge2 (Default): no 'username mercury-ro' line in the capture"),
        (lambda w: (_pend(), w["refs"].update(edge1="")),
         "edge1 (Default): its intent names no reference for mercury-ro"),
    ])
    def test_refused_naming_why(self, world, set_up, said):
        set_up(world)
        p = RR.plan("default")
        assert p["ok"] is False and p["error"] == said and p["fingerprint"] == ""


class TestEachDeviceIsARotation:
    def test_the_account_reaches_the_rotation_and_the_save_signs_in_as_the_login(
            self, monkeypatch):
        import contextlib

        from modules.nsot import device_ops
        from modules.nsot import rotate_op as RO

        seen = {}
        monkeypatch.setattr(device_ops, "hold", lambda *a, **k: contextlib.nullcontext())
        monkeypatch.setattr(device_ops, "note", lambda *a, **k: None)

        def rotate(network, device, **kw):
            seen["rotate"] = kw
            return {"state": cr.ROTATED_PENDING_PERSIST, "new_hash": "9 $9$aa$bb",
                    "username": "mercury-ro", "mgmt_ip": "192.0.2.11"}
        monkeypatch.setattr(cr, "rotate", rotate)
        monkeypatch.setattr(RO, "_inventory_password", lambda n, d: DEPLOY_PW)
        monkeypatch.setattr(RO, "_inventory_login", lambda n, d: ("netops", DEPLOY_PW))
        monkeypatch.setattr(cr, "platform_of", lambda n, d: "cisco_ios")
        monkeypatch.setattr(cr, "persist", lambda result, **kw: seen.setdefault("persist", kw))
        account = {"username": "mercury-ro", "password": RO_NEW, "ref": REF}
        RO.run("Default", "edge1", actor="op@x", fingerprint="fp", account=account)
        assert seen["rotate"]["account"] == account
        assert (seen["persist"]["username"], seen["persist"]["password"]) == ("netops",
                                                                              DEPLOY_PW)
        seen.clear()
        RO.run("Default", "edge1", actor="op@x", fingerprint="fp")
        assert "account" not in seen["rotate"] and seen["persist"]["username"] == "mercury-ro"


class TestTheApply:
    def test_every_device_takes_the_pending_password_then_it_is_current(self, world):
        _pend()
        fp = RR.plan("default")["fingerprint"]
        got = RR.run("default", fp, actor="op@x", verified="access")
        assert got["ok"] is True and got["promoted"] is True and got["left"] == []
        assert [r["device"] for r in world["runs"]] == ["edge1", "edge2"]
        for r in world["runs"]:
            assert r["account"] == {"username": "mercury-ro", "password": RO_NEW, "ref": REF}
            assert r["fingerprint"] == f"fp-{r['device']}" and r["source"] == RR.SOURCE
        assert C.read_account_login("default")["password"] == RO_NEW
        assert C.read_accounts()["default"]["pending"] is None
        assert RO_NEW not in json.dumps(got)

    def test_it_stops_at_the_first_device_that_did_not_take_it(self, world):
        _pend()
        world["states"]["edge1"] = cr.REVERTED
        got = RR.run("default", RR.plan("default")["fingerprint"], actor="op@x",
                     verified="access")
        assert got["ok"] is False and got["promoted"] is False
        assert [r["device"] for r in world["runs"]] == ["edge1"] and got["left"] == ["edge2"]
        assert got["error"].startswith("edge1 did not take it (r): stopped there; 1 device(s)")
        assert C.read_account_login("default")["password"] == RO_PW
        assert C.read_accounts()["default"]["pending"] is not None

    def test_a_save_not_yet_proven_still_counts_as_taken(self, world):
        _pend()
        world["states"]["edge1"] = cr.ROTATED_UNVERIFIED
        got = RR.run("default", RR.plan("default")["fingerprint"], actor="op@x",
                     verified="access")
        assert got["promoted"] is True

    @pytest.mark.parametrize("confirmed,verified,said", [
        ("0000000000000000", "access", "The plan changed since the preview you confirmed"),
        (None, "none", "a password is carried to devices by a verified person"),
    ])
    def test_refused_with_nothing_sent(self, world, confirmed, verified, said):
        _pend()
        fp = RR.plan("default")["fingerprint"]
        got = RR.run("default", confirmed or fp, actor="op@x", verified=verified)
        assert got["ok"] is False and got["error"].startswith(said)
        assert world["runs"] == [] and C.read_accounts()["default"]["pending"] is not None


class TestTheDeployLoginIsTheInventorys:
    """The rotation of another account signs in for its save as the device's own deploy login,
    read from the inventory as it is NOW (`rotate_op._inventory_login`): the saved row's name
    and its password decrypted, nothing for a device the inventory lacks."""

    def test_the_saved_row_s_login_is_read_back(self, tmp_path, monkeypatch):
        from modules import device
        from modules.nsot import rotate_op as RO
        path = str(tmp_path / "devices.csv")
        device.save_device({"hostname": "edge1", "ip": "192.0.2.11", "username": "netops",
                            "password": DEPLOY_PW, "secret": "", "device_type": "cisco_xe"},
                           path)
        monkeypatch.setattr(cr, "_csv_path_for", lambda ln: path if ln == "Default" else "")
        assert RO._inventory_login("Default", "edge1") == ("netops", DEPLOY_PW)
        assert RO._inventory_password("Default", "edge1") == DEPLOY_PW
        assert RO._inventory_login("Default", "edge2") == ("", "")
