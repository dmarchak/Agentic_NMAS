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
import re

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
    # C3535: a decision reads the coverage now (`read_account.coverage_now`); by default the
    # read now finds what the reader last held, ``state["live"]`` a device read since.
    state["live"] = None
    monkeypatch.setattr("modules.nsot.read_account.read_coverage",
                        lambda previous=None: (state["live"] if state["live"] is not None
                                               else state["coverage"]["value"]))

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

    def test_a_controller_managed_holder_is_refused_before_anything_is_sent(
            self, world, monkeypatch):
        """The carry's request names no device, so its plan asks `sdn.authority` of each
        holder: edge2 recorded as an OpenFlow switch of lab-ctl refuses the whole plan, naming
        it, and the run sends nothing."""
        from types import SimpleNamespace

        from modules import device
        from modules.nsot import listref
        from modules.sdn import authority
        _pend()
        monkeypatch.setattr(listref, "resolve", lambda name: SimpleNamespace(csv_path="x"))
        monkeypatch.setattr(device, "load_saved_devices", lambda path=None: [
            {"hostname": "edge1", "ip": "192.0.2.11"},
            {"hostname": "edge2", "ip": "2001:db8::12", "platform": "openflow via lab-ctl"}])
        monkeypatch.setattr(authority, "_connections", lambda network: [{"name": "lab-ctl"}])
        p = RR.plan("default")
        assert p["ok"] is False and p["error"].startswith(
            "edge2 (Default): Refused: edge2 is managed by its controller, lab-ctl"), p["error"]
        got = RR.run("default", "anything", actor="op@x", verified="access")
        assert got["error"].startswith("Refused before anything was sent: edge2 (Default)")
        assert world["runs"] == []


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


class TestAStoppedRunResumes:
    """C3427: each device that takes it is recorded at once, so a run that stopped carries it
    only to the rest, Drop is refused while a device holds it, and once every device holds it
    the new password is made current and recorded on History."""

    def test_the_done_device_is_passed_over_and_the_rest_carried(self, world):
        from modules import credential_changes

        _pend()
        world["states"]["edge2"] = cr.REVERTED
        first = RR.run("default", RR.plan("default")["fingerprint"], actor="op@x",
                       verified="access")
        assert [(r["device"], r["took"]) for r in first["results"]] == [("edge1", True),
                                                                        ("edge2", False)]
        assert C.read_accounts()["default"]["pending"]["taken"] == [["Default", "edge1"]]
        with pytest.raises(C.ReadAccountRefused, match=r"edge1 \(Default\)"):
            C.drop_read_pending("default", actor="op@x", verified="access")
        world["runs"].clear()
        world["states"].pop("edge2")
        p = RR.plan("default")
        assert [d["device"] for d in p["devices"]] == ["edge2"]
        assert p["already"] == [{"network": "Default", "device": "edge1"}]
        got = RR.run("default", p["fingerprint"], actor="op@x", verified="access")
        assert [r["device"] for r in world["runs"]] == ["edge2"] and got["promoted"] is True
        assert got["already"] == p["already"] and got["recorded"] is True
        assert C.read_accounts()["default"]["pending"] is None
        (rec,) = [e for e in credential_changes.entries()["rows"]
                  if e["action"] == "read_account_promoted"]
        assert (rec["profile"], rec["actor"]) == ("default", "op@x")

    def test_every_device_done_makes_it_current_sending_nothing(self, world):
        _pend()
        for d in ("edge1", "edge2"):
            C.note_read_pending_taken("default", "Default", d)
        p = RR.plan("default")
        assert p["ok"] is True and p["devices"] == [] and len(p["already"]) == 2
        got = RR.run("default", p["fingerprint"], actor="op@x", verified="access")
        assert got["promoted"] is True and world["runs"] == []

    def test_a_take_the_store_cannot_record_stops_the_run(self, world, monkeypatch):
        _pend()

        def broken(*a, **k):
            raise OSError("disk full")
        monkeypatch.setattr(C, "note_read_pending_taken", broken)
        got = RR.run("default", RR.plan("default")["fingerprint"], actor="op@x",
                     verified="access")
        assert got["ok"] is False and got["promoted"] is False
        assert got["error"].startswith("edge1 took the new password, and the store did not "
                                       "record it (OSError)")
        assert [r["device"] for r in world["runs"]] == ["edge1"] and got["left"] == ["edge2"]


@pytest.fixture
def client(world):
    import app as A
    return A.app.test_client()


def _through(client, path, data):
    """POST *path*, which answers with its job's card at once; wait for the job and return
    what its job's route draws."""
    from modules.nsot import capture_job

    r = client.post(path, data=data)
    html = r.get_data(as_text=True)
    assert 'data-ra-job="' in html, html[:400]
    job = html.split('data-ra-job="', 1)[1].split('"', 1)[0]
    assert capture_job.wait(job, 20), f"{path}'s job {job} did not end in 20 s"
    return job, client.get(f"/v2/credentials/profiles/read-account/carry/"
                           f"{'preview/' if path.endswith('/preview') else ''}{job}")


BASE = "/v2/credentials/profiles/read-account"


class TestTheScreen:
    """The card's waiting password with Carry it to the devices… and Drop the new password; the
    preview and the run as jobs in the card's place, each reopened from In progress by its
    kind; no password in any answer."""

    def test_the_row_offers_carry_and_drop(self, world, client):
        _pend()
        html = client.get(BASE).get_data(as_text=True)
        row = html.split('data-read-account="default"', 1)[1].split("</tr>", 1)[0]
        assert "new password waiting" in row and 'data-cr-pending="default"' in row
        assert "every device still holds the current one" in row
        assert "Carry it to the devices…" in row and "Drop the new password" in row
        assert RO_NEW not in html and RO_PW not in html
        # The row's Carry, pressed where it posts (its form's name and the address it names),
        # starts the preview's job, which plans the two devices holding the account.
        from modules.nsot import capture_job
        post = re.search(r'hx-post="([^"]*carry/preview[^"]*)"', row).group(1)
        name = re.search(r'name="name" value="([^"]*)"', row).group(1)
        r = client.post(post, data={"name": name})
        job = r.get_data(as_text=True).split('data-ra-job="', 1)[1].split('"', 1)[0]
        assert capture_job.wait(job, 20) and capture_job.get(job)["state"] == "done"
        assert [d["device"] for d in capture_job.get(job)["payload"]["plan"]["devices"]] == [
            "edge1", "edge2"]

    def test_nothing_waiting_is_refused_at_once_and_starts_no_job(self, world, client):
        from modules.nsot import capture_job
        before = set(capture_job._jobs)
        for url, data in ((f"{BASE}/carry/preview", {"name": "default"}),
                          (f"{BASE}/carry", {"name": "default", "hash": "x"}),
                          (f"{BASE}/carry/preview", {})):
            r = client.post(url, data=data)
            html = r.get_data(as_text=True)
            assert r.status_code == 400 and "data-ra-carry-not-offered" in html, url
            assert ("has no new password waiting" in html) == bool(data), url
            assert "Nothing was sent" in html and "data-ra-job=" not in html, url
        assert set(capture_job._jobs) == before

    def test_preview_then_carry_then_current(self, world, client):
        _pend()
        job, r = _through(client, f"{BASE}/carry/preview", {"name": "default"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "Carry default's new password to 2 devices" in html
        assert "edge1" in html and "edge2" in html and "&lt;redacted&gt;" in html
        fp = html.split('name="hash" value="', 1)[1].split('"', 1)[0]
        assert fp == RR.plan("default")["fingerprint"]
        again = client.get(f"{BASE}/job/{job}").get_data(as_text=True)
        assert "Carry default's new password to 2 devices" in again
        r = client.post(f"{BASE}/carry", data={"name": "default", "hash": fp})
        assert r.status_code == 202
        from modules.nsot import capture_job
        run_job = r.get_data(as_text=True).split('data-ra-job="', 1)[1].split('"', 1)[0]
        assert capture_job.wait(run_job, 20)
        out = client.get(f"{BASE}/carry/{run_job}").get_data(as_text=True)
        assert "carried to every device, now in use" in out and "data-ra-carried" in out
        assert out.count("holds the new password") == 2
        assert C.read_account_login("default")["password"] == RO_NEW
        assert RO_NEW not in out and RO_NEW not in again
        assert "carried to every device" in client.get(f"{BASE}/job/{run_job}").get_data(
            as_text=True)

    def test_a_moved_fingerprint_is_refused_over_the_preview_again(self, world, client):
        _pend()
        _job, r = _through(client, f"{BASE}/carry", {"name": "default",
                                                      "hash": "0000000000000000"})
        html = r.get_data(as_text=True)
        assert r.status_code == 409 and "data-ra-carry-refused" in html
        assert "The plan changed since the preview you confirmed" in html
        assert world["runs"] == [] and C.read_accounts()["default"]["pending"] is not None

    def test_a_stopped_run_offers_the_rest(self, world, client):
        _pend()
        world["states"]["edge1"] = cr.REVERTED
        _job, r = _through(client, f"{BASE}/carry",
                           {"name": "default", "hash": RR.plan("default")["fingerprint"]})
        html = r.get_data(as_text=True)
        assert "stopped" in html and "data-ra-carry-stopped" in html
        assert "Carry it to the rest…" in html and "Not reached: edge2" in html

    def test_drop_forgets_it_and_is_refused_once_a_device_holds_it(self, world, client):
        _pend()
        C.note_read_pending_taken("default", "Default", "edge1")
        r = client.post(f"{BASE}/drop", data={"name": "default"})
        html = r.get_data(as_text=True)
        assert r.status_code == 400 and "data-cr-drop-refused" in html and "edge1" in html
        assert C.read_accounts()["default"]["pending"] is not None
        C.promote_read_pending("default", actor="op@x", verified="access")
        C.set_read_account_pending("default", "ReadOnly-Pass-7777", actor="op@x",
                                   verified="access")
        r = client.post(f"{BASE}/drop", data={"name": "default"})
        assert r.status_code == 200 and "data-cr-dropped" in r.get_data(as_text=True)
        assert C.read_accounts()["default"]["pending"] is None
        assert C.read_account_login("default")["password"] == RO_NEW


class TestReplaceHoldsItWaiting:
    """`credential_profiles_page.save_read` on an account a device holds keeps the new password
    waiting, the current one in use; another account's name is refused, nothing written."""

    def test_waiting_and_another_name_refused(self, world):
        from modules import credential_profiles_page as P

        got = P.save_read("default", "someone-else", RO_NEW, actor="op@x", verified="access")
        assert got == {"ok": False, "error": "default's read-only account is mercury-ro: an "
                                             "account is added, never changed"}
        assert C.read_accounts()["default"]["pending"] is None
        got = P.save_read("default", "mercury-ro", RO_NEW, actor="op@x", verified="access")
        assert got["ok"] is True and got["pending"] is True and got["replaced"] is False
        assert got["holding"] == ["edge1 (Default)", "edge2 (Default)"]
        assert C.read_account_login("default")["password"] == RO_PW
        assert C.read_pending_login("default")["password"] == RO_NEW
        assert RO_NEW not in json.dumps(got)

    def test_c3535_a_holder_the_reader_has_not_read_yet_is_counted(self, world):
        """C3535: the reader's last value names no device holding the account (a golden was
        captured since it read), the coverage read now names edge1: the save keeps the new
        password waiting for edge1, never makes it current and strands edge1."""
        from modules import credential_profiles_page as P

        world["coverage"] = {"value": {"devices": []}, "at": "2026-12-20T20:00:00Z", "why": ""}
        world["live"] = {"devices": HOLDERS[:1]}
        got = P.save_read("default", "mercury-ro", RO_NEW, actor="op@x", verified="access")
        assert got["ok"] is True and got["pending"] is True and got["replaced"] is False
        assert got["holding"] == ["edge1 (Default)"]
        assert C.read_account_login("default")["password"] == RO_PW
        assert C.read_pending_login("default")["password"] == RO_NEW

    def test_c3535_a_coverage_that_cannot_be_read_now_refuses_and_writes_nothing(
            self, world, monkeypatch):
        from modules import credential_profiles_page as P

        def unreadable(previous=None):
            raise OSError("the goldens could not be read")
        monkeypatch.setattr("modules.nsot.read_account.read_coverage", unreadable)
        before = C.read_accounts()["default"]
        got = P.save_read("default", "mercury-ro", RO_NEW, actor="op@x", verified="access")
        assert got == {"ok": False, "error": (
            "whether a device holds default's read-only account cannot be told (its coverage "
            "could not be read now: OSError: the goldens could not be read), and a replaced "
            "password must reach every device that holds it; nothing was saved")}
        assert C.read_accounts()["default"] == before
        assert C.read_account_login("default")["password"] == RO_PW

    def test_drop_needs_a_verified_person(self, world):
        from modules import credential_profiles_page as P

        _pend()
        assert P.drop_read("default", actor="op@x", verified="none") == {
            "ok": False, "error": "a new password is dropped by a verified person"}
        assert C.read_accounts()["default"]["pending"] is not None
        got = P.drop_read("default", actor="op@x", verified="access")
        assert got["ok"] is True and C.read_accounts()["default"]["pending"] is None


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
