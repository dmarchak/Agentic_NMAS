"""Devices › Save (C593; 7.4's boards A and C, approved 2026-10-04): the ticked devices, or
every device of the network, saved to startup and recorded as golden together.

On test_capture's lab: r2's REAL configuration as its committed golden, in a real
repository. The device side is replaced at the two seams the operation is built from: the ONE
save of a startup config (`onboard.persist_on_device`, whose own tests drive its session) and
the running config's read (`routes.golden._read_running`). Everything else is real: the plan,
the hash, the holds, the job registry, `save_golden`, the routes and the templates.

- the plan reads stored records only (the inventory, the hourly startup check, reachability,
  the holds), groups each device with why, and binds a hash a moved device breaks;
- the page draws what is measured (accounts in startup) and never claims "startup differs";
- the confirm runs a job that holds each device while it saves, records each persist row as
  the person (`via: save`), and commits the persisted devices' goldens once, `Source: save`;
- a read-back that did not match is saved and NOT recorded; a device the manifest does not
  know is left out before anything is sent, and never spoils the batch;
- a moved plan, a write with no list, and an unknown job are refused or said;
- the Devices page draws the selection bar with Save in its Actions, and the Startup column
  in words that say what the check compares.
"""

import json
import os
import re
import subprocess
import sys
import threading

import pytest

from tests.test_capture import build_capture_lab
from tests.test_intent_match import _broken

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PW = "Save-Pw-4k8r2m"


@pytest.fixture
def lab(tmp_path, monkeypatch):
    from modules import device

    cap = build_capture_lab(monkeypatch, tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr("modules.config.DATA_DIR", str(data))
    pw = device.fernet.encrypt(PW.encode()).decode()
    rows = [{"hostname": "r2", "ip": "203.0.113.12", "device_type": "cisco_xe",
             "platform": "cisco_iosxe", "username": "nmas", "password": pw},
            # Answering, and not in the manifest: never onboarded.
            {"hostname": "r3", "ip": "192.0.2.13", "device_type": "cisco_xe",
             "platform": "cisco_iosxe", "username": "nmas", "password": pw},
            # Not answering at the last reachability read.
            {"hostname": "r4", "ip": "192.0.2.14", "device_type": "cisco_xe",
             "platform": "cisco_iosxe", "username": "nmas", "password": pw},
            # No driver recorded.
            {"hostname": "s9", "ip": "192.0.2.19", "device_type": "",
             "platform": "cisco_ios", "username": "nmas", "password": pw}]
    monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [dict(r) for r in rows])
    monkeypatch.setattr("modules.device.load_saved_devices", lambda *a, **k: [dict(r) for r in rows])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: str(name) == "Lab")
    _store("reachability", {"devices": {
        "203.0.113.12": {"hostname": "r2", "list": "Lab", "answering": True},
        "192.0.2.13": {"hostname": "r3", "list": "Lab", "answering": True},
        "192.0.2.14": {"hostname": "r4", "list": "Lab", "answering": False}}})
    sent, records = [], []
    answers = {}

    def persist(ip, username, password, secret, device_type):
        from modules.nsot import device_ops

        sent.append({"ip": ip, "held": device_ops.may_write(ip), "password_ok": password == PW})
        # As the real one does between its save and its read (C605; held to it below).
        device_ops.note("read_back")
        return dict(answers.get(ip) or {"ok": True, "state": "persisted",
                                        "detail": "the startup config carries every username "
                                                  "line the running config holds (1)"})

    monkeypatch.setattr("modules.nsot.onboard.persist_on_device", persist)
    monkeypatch.setattr("modules.nsot.onboard._record_native_persist",
                        lambda host, out, actor, via, **_k: records.append(
                            {"device": host, "state": out.get("state"), "actor": actor,
                             "via": via}))
    # r3 onboarded and never saved: in the manifest, with no saved config (C1285: the plan now
    # leaves out a device the manifest does not know, so a test about one says so, `_forget`).
    from modules.nsot import manifest
    manifest.upsert_device(cap["repo"], manifest.new_device_uid(), "r3", "192.0.2.13",
                           platform="cisco_iosxe")
    return dict(cap, rows=rows, sent=sent, records=records, answers=answers, data=str(data))


def _forget(lab, host):
    """*host* out of the network's manifest: a device never onboarded or adopted."""
    from modules.nsot import manifest
    with manifest.lock(lab["repo"]):
        data = manifest.load(lab["repo"])
        data["devices"] = {i: e for i, e in data["devices"].items() if e.get("name") != host}
        manifest.save(lab["repo"], data)


def _store(name, value):
    from modules import reader_job

    path = reader_job.store_path(name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"last_good": {"value": value, "value_at": "2026-10-08T10:00:00Z"}}, fh)


def _startup_check(lab, devices):
    import time

    with open(os.path.join(lab["data"], "startup_check.json"), "w") as fh:
        json.dump({"at": time.time() - 600, "devices": devices}, fh)


def _head(repo):
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


def _untouched(lab):
    """What only a confirmed Save changes: the saves sent to devices, the persist records,
    the repository's head and the jobs this process holds. A page that offers or plans Save
    leaves them all as they were."""
    from modules.nsot import capture_job
    return (list(lab["sent"]), list(lab["records"]), _head(lab["repo"]),
            sorted(capture_job._jobs))


def _message(repo, ref="HEAD"):
    return subprocess.run(["git", "-C", repo, "log", "-1", "--format=%B", ref],
                          capture_output=True, text=True).stdout


def _tags(repo):
    return subprocess.run(["git", "-C", repo, "tag", "-l", "baseline/*"], capture_output=True,
                          text=True).stdout.split()


def _page(lab, *devices, **args):
    q = "&".join([f"device={d}" for d in devices] + [f"{k}={v}" for k, v in args.items()])
    r = lab["client"].get(f"/v2/devices/save?list=Lab&{q}")
    assert r.status_code == 200, r.get_data(as_text=True)[:400]
    return r.get_data(as_text=True)


def _form(html):
    form = html[html.index('class="save-ft"'):]
    form = form[:form.index("</form>")]
    return {"list": re.search(r'name="list" value="([^"]*)"', form).group(1),
            "hash": re.search(r'name="hash" value="([^"]*)"', form).group(1),
            "device": re.findall(r'name="device" value="([^"]*)"', form)}


def _run(lab, *devices, form=None):
    """Confirm the page's own form, wait for the job, and return its card."""
    from modules.nsot import capture_job

    body = form or _form(_page(lab, *devices))
    r = lab["client"].post("/v2/devices/save/confirm", data=body)
    html = r.get_data(as_text=True)
    if r.status_code != 200:
        return r.status_code, html
    job = re.search(r"/v2/devices/save/job/([0-9a-f]+)", html).group(1)
    assert capture_job.wait(job, 60), f"save {job} still running after 60 s"
    return 200, lab["client"].get(f"/v2/devices/save/job/{job}?list=Lab").get_data(as_text=True)


class TestThePlan:
    def test_each_device_is_grouped_with_why(self, lab):
        from modules.nsot import save_op

        # Premise corrected (C1285): r3, which the manifest does not know, is refused in the
        # plan, named, as the run refuses it; the confirm's count is what is saved.
        _forget(lab, "r3")
        p = save_op.plan("Lab", ["r2", "r3", "r4", "s9", "nope"])
        groups = {d["host"]: (d["group"], d["why"]) for d in p["devices"]}
        assert groups["r2"] == ("save", "")
        assert groups["r3"] == ("refused", "r3 is not in Lab's manifest, so its saved config "
                                "has nothing to attach to: onboard or adopt it first. Nothing "
                                "was sent to it")
        assert groups["r4"] == ("not_answering", "not reachable at the last reachability read")
        assert groups["s9"][0] == "refused" and "no device_type" in groups["s9"][1]
        assert groups["nope"] == ("refused", "nope is not in Lab's inventory")
        assert p["counts"] == {"save": 1, "not_answering": 1, "held": 0, "refused": 3}
        assert p["save"] == ["r2"] and p["fleet"] is False

    def test_c1285_the_manifest_is_read_once_whatever_the_selection(self, lab, monkeypatch):
        """C1285: the plan reads the manifest once for the whole selection (a request may not
        do per-device work), and resolves each device against what it read."""
        from modules.nsot import manifest, save_op

        reads = []
        real = manifest.load
        monkeypatch.setattr(manifest, "load", lambda repo: reads.append(repo) or real(repo))
        p = save_op.plan("Lab", ["r2", "r3", "r4", "s9"])
        assert len(reads) == 1, reads
        assert p["save"] == ["r2", "r3"], "r3 onboarded, never saved"

    def test_c1285_an_entry_gone_between_the_runs_plan_and_its_send_is_still_left_out(
            self, lab, monkeypatch):
        """The run asks the manifest again after its own plan (the same check): r3 leaves the
        manifest in that instant, planted by the plan itself, and is left out, named, nothing
        sent to it, the batch kept for r2."""
        from modules.nsot import save_op

        real = save_op.plan

        def plan_then_forget(list_name, hostnames):
            got = real(list_name, hostnames)
            if "r3" in got["save"] and sys._getframe(1).f_code.co_name == "run":
                _forget(lab, "r3")
            return got
        form = _form(_page(lab, "r2", "r3"))
        monkeypatch.setattr(save_op, "plan", plan_then_forget)
        lab["running"]["r2"] = _broken(lab["captured"])
        status, html = _run(lab, form=form)
        assert status == 200
        assert [s["ip"] for s in lab["sent"]] == ["203.0.113.12"], "nothing sent to r3"
        assert "r3 is not in Lab&#39;s manifest" in html

    def test_c1285_a_device_leaving_the_manifest_after_the_confirm_moves_the_plan(self, lab):
        """What is confirmed is what is sent: r3 confirmed, then gone from the manifest, so the
        run's plan leaves it out, its hash moves and nothing is sent."""
        form = _form(_page(lab, "r2", "r3"))
        _forget(lab, "r3")
        status, html = _run(lab, form=form)
        assert status == 409 and lab["sent"] == [] and lab["records"] == []
        assert "the selection&#39;s plan changed since you saw it" in html
        assert "Nothing was sent" in html

    def test_it_asks_no_device(self, lab, monkeypatch):
        def _never(*a, **k):
            raise AssertionError("the plan opened a session")
        monkeypatch.setattr("modules.connection.open_ssh", _never)
        from modules.nsot import save_op
        save_op.plan("Lab", ["r2", "r3"])
        _page(lab, "r2", "r3")
        assert lab["sent"] == []

    def test_the_hash_binds_each_device_to_save(self, lab):
        """Persist's own device checks and hash (`persist_op.row_checks`), so the two
        operations cannot disagree about a device."""
        from modules.nsot import save_op

        before = save_op.plan("Lab", ["r2", "r3"])["hash"]
        assert save_op.plan("Lab", ["r3", "r2"])["hash"] == before, "the order is not the plan"
        lab["rows"][0]["ip"] = "192.0.2.12"
        assert save_op.plan("Lab", ["r2", "r3"])["hash"] != before
        lab["rows"][0]["ip"] = "203.0.113.12"
        # A device left out is not in the hash; one joining or leaving the save is.
        assert save_op.plan("Lab", ["r2", "r3", "s9"])["hash"] == before
        assert save_op.plan("Lab", ["r2"])["hash"] != before

    def test_a_held_device_is_left_out_naming_its_holder(self, lab):
        from modules.nsot import device_ops, save_op

        held, done = threading.Event(), threading.Event()

        def _other():
            with device_ops.hold("Lab", "r3", "deploy", "someone@example.com"):
                held.set()
                done.wait(10)

        worker = threading.Thread(target=_other)
        worker.start()
        try:
            assert held.wait(10)
            (r3,) = [d for d in save_op.plan("Lab", ["r3"])["devices"]]
        finally:
            done.set()
            worker.join(10)
        assert r3["group"] == "held" and "someone@example.com" in r3["why"]

    def test_the_whole_network_may_earn_a_baseline(self, lab):
        from modules.nsot import save_op

        lab["rows"][:] = lab["rows"][:2]
        assert save_op.plan("Lab", ["r2", "r3"])["fleet"] is True
        assert save_op.plan("Lab", ["r2"])["fleet"] is False




class TestThePage:
    def test_it_draws_what_is_measured_and_never_startup_differs(self, lab):
        _startup_check(lab, [{"list": "Lab", "device": "r2", "state": "not_persisted"},
                             {"list": "Lab", "device": "r3", "state": "persisted"}])
        html = _page(lab, "r2", "r3", "r4", "s9")
        assert "Save 4 devices: to startup, and as saved config" in html
        assert "Before it runs" in html
        summary = html[html.index('class="save-sum"'):html.index("</div>\n", html.index('class="save-sum"'))]
        for words in ("2</strong>to save", "1</strong>not reachable: left out",
                      "1</strong>cannot be saved from here: left out"):
            assert words in summary.replace("\n", ""), (words, summary)
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
        assert "1 accounts not in startup; 1 accounts in startup." in said
        assert "whether the rest of startup differs is not measured" in said
        assert "startup differs" not in said.replace("the rest of startup differs", "")
        assert "Recording without saving is not offered here" in said
        # A plan, drawn: nothing was sent to a device and nothing recorded.
        assert lab["sent"] == [] and lab["records"] == []

    def test_the_confirm_is_bound_and_busy_on_itself(self, lab):
        before = _untouched(lab)
        html = _page(lab, "r2", "r4")
        # The plan and its confirm: nothing sent, recorded, committed or started.
        assert _untouched(lab) == before, (before, _untouched(lab))
        form = _form(html)
        assert form["list"] == "Lab" and form["device"] == ["r2", "r4"]
        from modules.nsot import save_op
        assert form["hash"] == save_op.plan("Lab", ["r2", "r4"])["hash"]
        foot = html[html.index('class="save-ft"'):]
        assert 'class="op-idle">Save 1 device<' in foot and 'class="op-busy">' in foot
        assert 'hx-disabled-elt="this"' in foot and 'data-op="save"' in foot
        assert 'aria-label="How does Save work?"' in foot
        assert "You are confirming as test-person." in foot          # board E2a
        assert f"Bound to plan {form['hash']}" in foot

    def test_nothing_to_save_offers_no_confirm(self, lab):
        html = _page(lab, "r4", "s9")
        assert "op-confirm" not in html
        assert "Nothing in the selection can be saved now" in html
        # Save confirmed anyway for those two, bound to their own plan: nothing is sent to a
        # device or recorded.
        from modules.nsot import save_op
        planned = save_op.plan("Lab", ["r4", "s9"])["hash"]
        status, out = _run(lab, form={"list": "Lab", "hash": planned, "device": ["r4", "s9"]})
        assert status == 409 and "nothing in the selection can be saved now" in out, out[:400]
        assert lab["sent"] == [] and lab["records"] == [], lab["sent"]

    def test_every_device_and_none(self, lab):
        html = _page(lab, all=1)
        assert "Save 4 devices" in html and _form(html)["device"] == ["r2", "r3", "r4", "s9"]
        assert "No device chosen" in _page(lab)
        # A plan, drawn: nothing was sent to a device and nothing recorded.
        assert lab["sent"] == [] and lab["records"] == []

    def test_with_no_device_chosen_the_title_names_the_task_not_a_count(self, lab):
        """Stage 5 step 6 (the survey's Save line: "Title 'Save 0 devices' reads oddly; name
        the task, then give the state in the sentence"): nothing chosen, the title names the
        task alone and the empty state says what to do; nothing is asked of a device."""
        html = _page(lab)
        h1 = re.sub(r"<[^>]+>", "", re.search(r"<h1>(.*?)</h1>", html, re.S).group(1))
        assert re.sub(r"\s+", " ", h1).strip().startswith("Save: to startup, and as saved config"), h1
        assert "0 device" not in h1 and "No device chosen" in html
        assert "op-confirm" not in html
        assert lab["sent"] == [] and lab["records"] == [], "nothing was asked of a device"

    def test_an_unknown_network_is_said(self, lab):
        before = _untouched(lab)
        r = lab["client"].get("/v2/devices/save?list=Elsewhere&device=r2")
        assert _untouched(lab) == before, (before, _untouched(lab))
        assert r.status_code == 404 and "There is no device list named 'Elsewhere'" in \
            r.get_data(as_text=True)


def _repeats(html):
    """The plan's repeated-baseline notice in words, or None."""
    m = re.search(r'<div class="notice notice-warn save-repeats">(.*?)</div>', html, re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else None


def _said(html):
    from html import unescape

    return unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))).replace(" .", ".").strip()


class TestTheNoGoldenScope:
    """C1232: today's toolbar's "Capture devices with no golden" (`/golden/capture/preview`,
    `scope: no_golden`) on v2, as a scope of Devices › Save: every device of the network with
    no committed golden, decided from git (the one enumerator, `repo.list_goldens`), never from
    files on disk. The plan names the devices it chose and each one it left out with why; with
    none to choose it says what it looked at and offers no confirm."""

    def test_only_the_devices_with_no_committed_golden_are_planned(self, lab):
        from modules.nsot import save_op

        html = _page(lab, scope="no_golden")
        assert 'class="save-ft"' in html, _said(html)[-300:]
        form = _form(html)
        assert form["device"] == ["r3", "r4", "s9"], form
        assert form["hash"] == save_op.plan("Lab", ["r3", "r4", "s9"])["hash"]
        said = _said(html)
        assert ("Only the devices of Lab with no committed saved config: 3 of the 4 looked at in "
                "Lab's repository.") in said, said
        assert 'data-keep="save-scope-left"' in html, said
        left = html[html.index('data-keep="save-scope-left"'):]
        left = _said(left[left.index("<summary>"):left.index("</details>")])
        assert left.startswith("1 already has a committed saved config: left out"), left
        assert "r2 its saved config committed" in left, left
        # A plan, drawn: nothing was sent to a device and nothing recorded.
        assert lab["sent"] == [] and lab["records"] == []

    def test_decided_from_git_never_from_the_file_on_disk(self, lab):
        """r2's golden file removed from the working tree is still committed: still left out."""
        from modules.nsot import manifest

        _ident, entry = manifest.find_by_name(lab["repo"], "r2")
        os.remove(os.path.join(lab["repo"], entry["golden"]))
        html = _page(lab, scope="no_golden")
        assert 'class="save-ft"' in html, _said(html)[-300:]
        assert _form(html)["device"] == ["r3", "r4", "s9"]
        # A plan, drawn: nothing was sent to a device and nothing recorded.
        assert lab["sent"] == [] and lab["records"] == []

    def test_nothing_to_save_says_what_was_looked_at(self, lab):
        lab["rows"][:] = lab["rows"][:1]                     # r2, with its golden, is all
        html = _page(lab, scope="no_golden")
        said = _said(html)
        assert ("Every device of Lab has a committed saved config (1 device looked at in Lab's "
                "repository): nothing to save, and no device was asked.") in said, said
        assert "op-confirm" not in html and 'class="save-ft"' not in html
        assert re.search(r'<a class="btn" href="/v2/devices(\?[^"]*)?">Back</a>', html), html
        # As it says: no device was asked and nothing recorded.
        assert lab["sent"] == [] and lab["records"] == []

    def test_an_unknown_scope_is_refused_naming_the_one_there_is(self, lab):
        r = lab["client"].get("/v2/devices/save?list=Lab&scope=everything")
        said = _said(r.get_data(as_text=True))
        assert r.status_code == 400, r.status_code
        assert ("the scope 'everything' is not one Save knows; the one it knows is "
                "'no_golden' (the devices with no committed saved config). Nothing was planned.") \
            in said, said
        assert 'class="save-ft"' not in r.get_data(as_text=True)
        assert lab["sent"] == [] and lab["records"] == []

    def test_the_confirm_never_reaches_a_device_left_out(self, lab):
        """The scoped plan's own form confirmed: r2, left out for its golden, is never sent to
        and its golden never moves."""
        lab["rows"][:] = lab["rows"][:2]                     # r2 (golden) and r3 (none)
        html = _page(lab, scope="no_golden")
        assert 'class="save-ft"' in html, _said(html)[-300:]
        form = _form(html)
        assert form["device"] == ["r3"]
        from modules.nsot import save_op
        before = save_op._golden_sha(lab["repo"], "r2")
        assert before, "floor: r2's golden is committed"
        status, html = _run(lab, form=form)
        # Premise corrected (C1285): r3 is onboarded now (the fixture), so it is saved; r2
        # still never is, and its golden never moves.
        assert status == 200 and [s["ip"] for s in lab["sent"]] == ["192.0.2.13"], lab["sent"]
        assert save_op._golden_sha(lab["repo"], "r2") == before

    def test_the_devices_page_offers_it(self, lab, monkeypatch):
        from modules.nsot import listref

        monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
        before = _untouched(lab)
        html = lab["client"].get("/v2/devices").get_data(as_text=True)
        assert _untouched(lab) == before, (before, _untouched(lab))
        bar = html[html.index('id="dev-bar"'):html.index('class="table-wrap"')]
        assert 'href="/v2/devices/save?list=Lab&amp;scope=no_golden"' in bar, bar
        at = bar.index('href="/v2/devices/save?list=Lab&amp;scope=no_golden"')
        row = bar[bar.rindex('<div class="menu-row">', 0, at):]
        row = row[:row.index("</div>")]
        assert 'data-op="save"' in row and "Save the devices of Lab with no saved config…" in row, row
        # Premise corrected (C4738, "One per card"; board how-per-card's D): the row carries
        # no (i); the menu's one link, at its foot, names save.
        assert "how-link" not in row, row
        foot = bar[bar.index('class="menu-foot"'):]
        assert re.search(r'data-manual="[^"]*\bsave\b', foot), foot[:400]


class TestTheRepeatedBaseline:
    """C860, C539 (2) on v2: a Save of the whole network just after a baseline says so first,
    with when, by whom and the tag. The plan reads no device, so it claims only what it
    measured: no golden has changed since, and every device to save had one at the baseline."""

    def test_a_baseline_just_taken_is_said_first_and_a_golden_since_ends_it(self, lab):
        lab["rows"][:] = lab["rows"][:1]                     # r2 is the whole network
        before = set(_tags(lab["repo"]))
        assert _repeats(_page(lab, all=1)) is None, "no fleet snapshot taken yet: nothing to repeat"
        status, _html = _run(lab, form=_form(_page(lab, all=1)))
        assert status == 200
        (tag,) = sorted(set(_tags(lab["repo"])) - before)
        html = _page(lab, all=1)
        said = _repeats(html)
        assert said == (f"A fleet snapshot was taken just now by test-person@example.invalid ({tag}), "
                        "and no saved config has changed since. This plan reads no device, so whether "
                        "one has changed since is not known here; if none has, this Save "
                        "records the same state again."), said
        # First: before the card says what Save does, the groups, or the confirm.
        assert html.index("save-repeats") < html.index("Each device saves its running config")
        assert "op-confirm" in html, "the confirm is still offered"
        # A golden committed after the baseline (r2 off its intent, so no new baseline is
        # earned): the baseline is no longer the state.
        lab["running"]["r2"] = _broken(lab["captured"])
        head = _head(lab["repo"])
        assert _run(lab, "r2")[0] == 200
        assert _head(lab["repo"]) != head and sorted(set(_tags(lab["repo"])) - before) == [tag]
        assert _repeats(_page(lab, all=1)) is None, "a saved config committed since the fleet snapshot"

    def test_said_only_for_the_whole_network_and_a_baseline_holding_each_device(self, lab):
        """The controls: a selection short of the network asks for no baseline, so it repeats
        none; a device with no golden at the baseline (r3, never onboarded) would be recorded
        new, so the Save would not repeat the baseline."""
        lab["rows"][:] = lab["rows"][:1]
        assert _run(lab, form=_form(_page(lab, all=1)))[0] == 200
        assert _repeats(_page(lab, all=1)), "the fleet snapshot just taken"
        lab["rows"][:] = [lab["rows"][0], {**lab["rows"][0], "hostname": "r3",
                                           "ip": "192.0.2.13"}]
        assert _repeats(_page(lab, "r2")) is None, "r2 alone is not the network"
        html = _page(lab, all=1)
        assert "Every device of Lab: the commit may earn a fleet snapshot." in html
        assert _repeats(html) is None, "r3 had no saved config at the fleet snapshot"


class TestTheRun:
    def test_it_saves_holding_each_device_and_records_once_as_the_person(self, lab):
        lab["running"]["r2"] = _broken(lab["captured"])
        before = _head(lab["repo"])
        status, html = _run(lab, "r2")
        assert status == 200
        assert lab["sent"] == [{"ip": "203.0.113.12", "held": True, "password_ok": True}]
        assert lab["records"] == [{"device": "r2", "state": "persisted",
                                   "actor": "test-person@example.invalid", "via": "save"}]
        after = _head(lab["repo"])
        assert after != before
        msg = _message(lab["repo"])
        assert "Source: save" in msg and "Actor: test-person@example.invalid" in msg
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
        assert "1 device: 1 saved and recorded" in said and "done" in said
        assert f"Commit {after[:12]}" in said and "Source: save" in said
        assert "Retry" not in said

    def test_c1295_the_result_names_the_person_and_opens_its_commit(self, lab):
        """C1295 (board C): Save's result said "as the person who confirmed it" naming no one,
        and its History link opened the whole timeline. It names the person, and its link opens
        History at this commit, which answers."""
        from modules.display_names import people

        lab["running"]["r2"] = _broken(lab["captured"])
        status, html = _run(lab, "r2")
        assert status == 200
        after = _head(lab["repo"])
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
        who = people("test-person@example.invalid")
        assert f"as {who}, the person who confirmed it" in said, said
        link = re.search(r'<a href="([^"]+)" data-save-commit>Open it in History</a>', html)
        assert link, html
        href = link.group(1).replace("&amp;", "&")
        assert f"commit={after[:12]}" in href and "since=" in href, href
        page = lab["client"].get(href)
        assert page.status_code == 200 and after[:7] in page.get_data(as_text=True)

    def test_a_golden_moved_after_its_read_is_not_recorded_over(self, lab, monkeypatch):
        """C2030, 2026-10-28's measured race: Save All released r1 after reading it, the
        scheduled rotation then held it and committed its golden, and the Save's batch commit
        put the older capture over it. Here a writer that does not take the device's hold
        commits r2's golden after r2's turn (still held, waiting for the batch's commit; every
        operation that takes the hold is refused then, the test below): the Save records
        nothing over it, names both commits and the one that moved it, and the newer golden
        stands."""
        from modules.nsot import repo as R
        from modules.nsot import save_op

        lab["running"]["r2"] = _broken(lab["captured"])
        mark, moved = save_op._mark, {}

        def rotation_commits_between(job_id, host, state, **kw):
            if state == "through" and not moved:
                newer = lab["captured"].replace("hostname r2", "hostname r2\n! rotated", 1)
                assert newer != lab["captured"]
                got = R.save_golden("Lab", [R.GoldenItem("r2", newer, "203.0.113.12")],
                                    source="rotation", actor="rotation@example.invalid",
                                    allow_new=False, baseline=False)
                assert got["ok"] and got["commit"], got
                moved["sha"] = _head(lab["repo"])
            return mark(job_id, host, state, **kw)

        monkeypatch.setattr(save_op, "_mark", rotation_commits_between)
        golden = subprocess.run(["git", "-C", lab["repo"], "log", "-1", "--format=%H", "--",
                                 "golden/r2.cfg"], capture_output=True, text=True).stdout.strip()
        assert golden
        status, html = _run(lab, "r2")
        assert status == 200 and moved["sha"] != golden
        assert _head(lab["repo"]) == moved["sha"], "the newer saved config stands; nothing over it"
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
        assert ("saved to startup; not recorded: its saved config moved after its running config was "
                f"read (read against {golden[:12]}, now {moved['sha'][:12]}, "
                "&#34;golden: 1 device via rotation&#34;)") in said, said
        assert "press Save again to record what it runs now" in said
        assert lab["sent"] and lab["sent"][0]["held"] is True, "the save itself was sent"

    def test_each_device_stays_held_until_its_record_lands(self, lab, monkeypatch):
        """C2030 (2): the measured race began with Save releasing r1 at the end of its turn,
        before the batch's commit, and the scheduled rotation (in the app, or the host shell's
        rotation in a process of its own) taking it there. Now a device read to record is held
        through the commit: ANOTHER PROCESS asking for r2 while the batch commits is refused,
        naming the Save, and once the run has ended r2 is free."""
        from modules.nsot import repo as R
        from tests.test_device_ops import _other_process_tries

        lab["running"]["r2"] = _broken(lab["captured"])
        real, seen = R.save_golden, {}

        def committing(*a, **k):
            seen["during"] = _other_process_tries("r2")
            return real(*a, **k)

        monkeypatch.setattr(R, "save_golden", committing)
        before = _head(lab["repo"])
        status, html = _run(lab, "r2")
        assert status == 200 and _head(lab["repo"]) != before, "recorded"
        assert seen["during"].startswith(
            "busy: r2 is being saved (write memory) by test-person@example.invalid"), seen
        assert _other_process_tries("r2") == "free", "released once its record landed"
        assert "1 device: 1 saved and recorded" in re.sub(r"\s+", " ",
                                                          re.sub(r"<[^>]+>", "", html))

    def test_no_hold_outlives_the_run_however_it_ends(self, lab, monkeypatch):
        """The holds handed to the job's thread are released however the run ends: a device
        whose read-back did not match (released at the end of its turn), and a run whose
        commit raised (released by the run's own cleanup). A hold left would refuse every
        later operation on the device until the app restarted."""
        from modules.nsot import repo as R
        from tests.test_device_ops import _other_process_tries

        lab["answers"]["203.0.113.12"] = {"ok": False, "state": "not_persisted",
                                          "detail": "the startup config does not carry it"}
        assert _run(lab, "r2")[0] == 200
        assert _other_process_tries("r2") == "free"
        lab["answers"].clear()
        lab["running"]["r2"] = _broken(lab["captured"])

        def raises(*_a, **_k):
            raise OSError("the repository's disk is full")

        monkeypatch.setattr(R, "save_golden", raises)
        _run(lab, "r2")
        assert _other_process_tries("r2") == "free"

    def test_a_golden_that_already_matched_commits_nothing(self, lab):
        before = _head(lab["repo"])
        status, html = _run(lab, "r2")
        assert status == 200 and _head(lab["repo"]) == before
        assert "saved; its saved config already matched" in html
        assert "every saved config already matched" in html

    def test_a_read_back_that_did_not_match_is_saved_and_not_recorded(self, lab):
        lab["running"]["r2"] = _broken(lab["captured"])
        lab["answers"]["203.0.113.12"] = {
            "ok": False, "state": "not_persisted",
            "detail": "the startup config does not carry username nmas secret 9 <value>"}
        before = _head(lab["repo"])
        status, html = _run(lab, "r2")
        assert status == 200 and _head(lab["repo"]) == before, "nothing recorded"
        assert lab["records"][0]["state"] == "not_persisted"
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
        assert "1 device: 0 saved and recorded, 1 not" in said and "failed" in said
        assert "saved; the read-back did not match: not recorded" in said
        assert "does not carry username nmas" in said
        assert "Retry the 1 not saved" in said
        assert 'href="/v2/devices/save?list=Lab&amp;device=r2"' in html

    def test_c1296_a_device_not_saved_has_a_retry_of_its_own(self, lab):
        """C1296 (board C): a device not saved had only the batch's "Retry the N not saved".
        Its row offers Retry <device>, which opens Save for it alone, planned again; a saved
        device's row offers none."""
        lab["running"]["r2"] = _broken(lab["captured"])
        lab["answers"]["203.0.113.12"] = {
            "ok": False, "state": "not_persisted",
            "detail": "the startup config does not carry username nmas secret 9 <value>"}
        _status, html = _run(lab, "r2")
        rows = re.findall(r"<tr><th scope=\"row\">.*?</tr>", html, re.S)
        (row,) = [r for r in rows if ">r2</a>" in r]
        link = re.search(r'<a class="btn btn-small" data-op="save" data-save-retry-one '
                         r'href="([^"]+)"[^>]*>Retry r2</a>', row)
        assert link, row
        href = link.group(1).replace("&amp;", "&")
        assert href == "/v2/devices/save?list=Lab&device=r2", href
        form = _form(lab["client"].get(href).get_data(as_text=True))
        from modules.nsot import save_op
        assert form["device"] == ["r2"] and form["hash"] == save_op.plan("Lab", ["r2"])["hash"]

    def test_a_device_the_manifest_does_not_know_never_spoils_the_batch(self, lab):
        """`save_golden` refuses a whole batch for one unknown device: Save leaves it out
        BEFORE anything is sent to it, and records the rest."""
        _forget(lab, "r3")
        lab["running"]["r2"] = _broken(lab["captured"])
        before = _head(lab["repo"])
        status, html = _run(lab, "r2", "r3")
        assert status == 200
        assert [s["ip"] for s in lab["sent"]] == ["203.0.113.12"], "nothing sent to r3"
        assert _head(lab["repo"]) != before
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
        assert "2 devices: 1 saved and recorded, 1 not" in said and "partial" in said
        assert "r3 is not in Lab&#39;s manifest" in html and "onboard or adopt it first" in said

    def test_a_moved_plan_is_refused_with_nothing_sent(self, lab):
        form = _form(_page(lab, "r2"))
        lab["rows"][0]["username"] = "someone-else"
        status, html = _run(lab, form=form)
        assert status == 409 and lab["sent"] == [] and lab["records"] == []
        assert "the selection&#39;s plan changed since you saw it" in html
        assert "Nothing was sent" in html and "Plan it again" in html

    def test_the_whole_network_saved_earns_a_baseline(self, lab):
        """The operator, 2026-10-09: "v2 save all devices needs to add a new baseline". The
        whole network saved together is Save All (`Source: save_all`), whose baseline the
        decision WANTS; with every device at its intent it is earned, even with nothing to
        commit (an in-sync network is the strongest evidence, `repo.save_golden`)."""
        lab["rows"][:] = lab["rows"][:1]                     # r2 is the whole network
        before = _tags(lab["repo"])
        status, html = _run(lab, form=_form(_page(lab, all=1)))
        assert status == 200
        new = sorted(set(_tags(lab["repo"])) - set(before))
        assert len(new) == 1, new
        msg = _message(lab["repo"], new[0])
        assert "Source: save_all" in msg and "Baseline: earned" in msg
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
        assert f"fleet snapshot earned {new[0]}: every device of Lab was saved and recorded" in said
        assert "Source: save_all" in said and "No fleet snapshot" not in said

    def test_a_network_off_its_intent_is_saved_and_its_baseline_denied_saying_why(self, lab):
        lab["rows"][:] = lab["rows"][:1]
        lab["running"]["r2"] = _broken(lab["captured"])      # r2 departs from its intent
        before = _tags(lab["repo"])
        status, html = _run(lab, form=_form(_page(lab, all=1)))
        assert status == 200 and lab["records"][0]["state"] == "persisted"
        assert sorted(set(_tags(lab["repo"])) - set(before)) == [], "no fleet snapshot tag"
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
        assert "1 device: 1 saved and recorded" in said
        assert re.search(r"No fleet snapshot: [^.]*r2", said), said[said.find("No fleet snapshot") - 50:][:300]

    def test_a_selection_asks_for_no_baseline(self, lab):
        lab["running"]["r2"] = _broken(lab["captured"])
        before = _tags(lab["repo"])
        status, html = _run(lab, "r2")
        assert status == 200 and _tags(lab["repo"]) == before
        assert "Source: save" in _message(lab["repo"]) and "Source: save_all" not in _message(lab["repo"])
        assert "baseline" not in re.sub(r"<[^>]+>", "", html).lower()

    def test_the_job_makes_the_plan_again_when_its_turn_comes(self, lab):
        """The confirm checks the hash, and the job checks it again when it runs: a device
        that moved in between (here, its account) is refused with nothing sent."""
        from modules.nsot import save_op

        confirmed = save_op.plan("Lab", ["r2"])["hash"]
        lab["rows"][0]["username"] = "someone-else"
        got = save_op.run("Lab", ["r2"], "test-person@example.invalid", confirmed)
        assert got["state"] == "refused" and lab["sent"] == [] and lab["records"] == []
        assert f"({confirmed} -> " in got["detail"] and "Nothing was sent" in got["detail"]

    def test_a_write_with_no_list_or_no_plan_is_refused(self, lab):
        c = lab["client"]
        r = c.post("/v2/devices/save/confirm", data={"device": "r2", "hash": "x"})
        assert r.status_code == 400 and "names no network this server knows" in r.get_data(as_text=True)
        r = c.post("/v2/devices/save/confirm", data={"list": "Lab", "device": "r2"})
        assert r.status_code == 400 and "no plan to be bound to" in r.get_data(as_text=True)
        assert lab["sent"] == []

    def test_an_unknown_job_is_said(self, lab):
        before = _untouched(lab)
        html = lab["client"].get("/v2/devices/save/job/0123abcd?list=Lab").get_data(as_text=True)
        # Asked of a job nobody started, no job is started in its place.
        assert _untouched(lab) == before, (before, _untouched(lab))
        assert "This server has no record of that Save" in html

    @pytest.mark.parametrize("devices,level,words,drawn", [
        (("r2",), "ok", "1 saved", "1 device: 1 saved and recorded"),
        (("r2", "r3"), "warn", "1 of 2 saved", "2 devices: 1 saved and recorded, 1 not"),
    ])
    def test_a_save_is_listed_by_in_progress_and_its_page_reopens_it(self, lab, monkeypatch,
                                                                     devices, level, words,
                                                                     drawn):
        """C3601's Save of many devices: a Save confirmed and left is listed by In progress
        once its devices are released, with Save opened on its job as the link, which draws
        the run's result; a Save that recorded only some devices is amber, never green."""
        from modules import in_flight
        from modules.nsot import capture_job

        monkeypatch.setattr("modules.nsot.device_ops.in_flight", lambda name, now: [])
        monkeypatch.setattr("modules.seen_runs.is_seen", lambda viewer, job: False)
        if "r3" in devices:
            _forget(lab, "r3")
            lab["running"]["r2"] = _broken(lab["captured"])   # r3 unknown to the manifest
        r = lab["client"].post("/v2/devices/save/confirm", data=_form(_page(lab, *devices)))
        job = re.search(r"/v2/devices/save/job/([0-9a-f]+)", r.get_data(as_text=True)).group(1)
        assert capture_job.wait(job, 60)
        href = f"/v2/devices/save?list=Lab&job={job}"
        (done,) = [f for f in in_flight.chip([], "test-person@example.invalid")["finished"]
                   if f.get("href") == href]
        assert (done["level"], done["words"]) == (level, words), done
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", lab["client"].get(href)
                                          .get_data(as_text=True)))
        assert drawn in said, said[:600]
        # The same link once this server no longer holds the job (a restart): it says so,
        # under a heading that names no count it does not know.
        capture_job._jobs.pop(job)
        r = lab["client"].get(href)
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "This server has no record of that Save" in html
        assert "<h1>Save: to startup, and as saved config" in html, html[:800]


class TestTheRunningCard:
    def _card(self, job, rows):
        """The running card for *rows* ``(host, state, trail)``, as the job keeps them."""
        import time

        from flask import render_template

        import app as A
        from modules import save_page
        from modules.nsot import save_op

        for host, state, trail in rows:
            save_op._mark(job, host, state, trail=trail)
        s = save_page.job_card("Lab", job, {"state": "running", "elapsed_s": 41,
                                            "started_at": time.time() - 41})
        with A.app.test_request_context():
            return s, render_template("v2/_save.html", s=s)

    def test_a_row_per_device_on_the_stepper_and_the_commit_its_own_row(self, lab):
        """Board C605 (approved 2026-10-09): a device through its turn waits for the commit
        and is never counted as running (the host's "9 running" was 8 and r1 waiting)."""
        import time

        t = time.time() - 30
        s, html = self._card("a" * 32, [
            ("r1", "through", [["save", t], ["read_back", t + 4], ["read_running", t + 10],
                               ["commit_wait", t + 22]]),
            ("s1", "running", [["save", t], ["read_back", t + 9]]),
            ("r6", "waiting", []),
            ("s9", "not_persisted", [["save", t], ["read_back", t + 5]])])
        assert s["counts"] == {"failed": 1, "running": 1, "waiting": 1, "through": 1}
        assert s["grouped"] is False, "under 25 devices, every row is drawn"
        r1 = next(r for r in s["rows"] if r["host"] == "r1")
        assert [(x["key"], x["state"]) for x in r1["steps"]] == [
            ("save", "done"), ("read_back", "done"), ("read_running", "done"),
            ("commit_wait", "running"), ("recorded", "waiting")]
        assert [x["took_s"] for x in r1["steps"][:3]] == [4, 6, 12]
        s9 = next(r for r in s["rows"] if r["host"] == "s9")
        assert [x["state"] for x in s9["steps"]][:2] == ["done", "failed"]
        assert 'hx-trigger="nmas:save from:body, nmas:device_progress from:body"' in html
        assert "Saving 4 devices" in html and "1 of 4 through their turn" in html
        assert "at most 6 at once" in html
        assert re.search(r'class="run-step run-step-running"[^>]*aria-current="step"', html)
        assert "waiting its turn: starts when one of the 6 running finishes" in html
        assert "waits for every device&#39;s turn, then one commit for the batch" in html
        assert 'name="q"' not in html, "no search under 25 devices"

    def test_from_25_devices_the_rows_group_with_a_search(self, lab):
        import time

        t = time.time() - 5
        rows = [(f"d{i:02}", "waiting", []) for i in range(24)] + [("s9", "running",
                                                                   [["save", t]])]
        s, html = self._card("b" * 32, rows)
        assert s["grouped"] is True and 'name="q"' in html
        assert 'data-keep="save-run-running" open' in html
        assert 'data-keep="save-run-waiting">' in html, "waiting collapsed"

    def test_a_real_run_keeps_each_device_s_steps_in_order(self, lab):
        """The run notes each step as it begins, on the device's hold (save, then the
        read-back persist notes, then the running read), keeps the trail when it lets go, and
        adds the wait for the commit and the record."""
        from modules.nsot import capture_job, save_op

        lab["running"]["r2"] = _broken(lab["captured"])
        r = lab["client"].post("/v2/devices/save/confirm", data=_form(_page(lab, "r2")))
        job = re.search(r"/v2/devices/save/job/([0-9a-f]+)", r.get_data(as_text=True)).group(1)
        assert capture_job.wait(job, 60)
        row = save_op.live(job)["r2"]
        assert row["state"] == "saved_recorded"
        names = [n for n, _at in row["trail"]]
        assert names == ["save", "read_back", "read_running", "commit_wait", "recorded"], names
        ats = [a for _n, a in row["trail"]]
        assert ats == sorted(ats)

    def test_persist_notes_its_read_back_between_the_save_and_the_read(self):
        """The real `persist_on_device`, its session faked: the hold's trail has `read_back`
        after the save was sent and before `show startup-config`."""
        from modules.nsot import device_ops, onboard

        seen = []

        class Conn:
            def enable(self):
                pass

            def save_config(self):
                seen.append("save_config")

            def send_command(self, cmd, read_timeout=None):
                trail = [n for n, _a in (device_ops.holder("Lab", "r9") or {})
                         .get("progress", {}).get("trail", [])]
                seen.append((cmd, "read_back" in trail))
                return "username admin secret 9 x\n" if "startup" in cmd or "username" in cmd \
                    else ""

            def disconnect(self):
                pass

        with device_ops.hold("Lab", "r9", "save", "t@example.com", ip="192.0.2.99"):
            onboard.persist_on_device("192.0.2.99", "admin", "pw", "", "cisco_xe",
                                      connect=lambda **k: Conn())
        assert seen[0] == "save_config"
        assert seen[1] == ("show startup-config", True), seen

    def test_the_job_announces_what_its_announcer_declares(self, lab):
        from modules import invalidation
        from modules.nsot import capture_job

        status, _html = _run(lab, "r2")
        assert status == 200
        jobs = [j for j in capture_job._jobs.values() if j.get("kind") == "save"]
        assert jobs and all(j["keys"] == invalidation.ANNOUNCERS["save"] for j in jobs)


class TestTheDevicesPage:
    def test_the_bar_offers_save_for_the_ticked_and_for_every_device(self, lab, monkeypatch):
        from modules.nsot import listref

        monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
        before = _untouched(lab)
        html = lab["client"].get("/v2/devices").get_data(as_text=True)
        assert _untouched(lab) == before, (before, _untouched(lab))
        bar = html[html.index('id="dev-bar"'):html.index('class="table-wrap"')]
        assert 'x-data="deviceSelect"' in html
        assert 'formaction="/v2/devices/save?list=Lab"' in bar and 'data-op="save"' in bar
        assert 'x-bind:disabled="nonePicked"' in bar
        assert 'href="/v2/devices/save?list=Lab&amp;all=1"' in bar
        assert "Save every device of Lab (4)" in bar
        # The deploy is on v2 since 2026-10-10 (board B): the bar's form opens it.
        assert "Plan a deploy for the ticked devices…" in bar and "today" not in bar
        assert 'action="/v2/devices/deploy?list=Lab"' in html

    def test_the_startup_column_says_what_the_check_compares(self, lab, monkeypatch):
        from modules.nsot import listref

        monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
        _startup_check(lab, [{"list": "Lab", "device": "r2", "state": "not_persisted",
                              "detail": "the startup config does not carry username nmas"},
                             {"list": "Lab", "device": "r3", "state": "persisted"}])
        before = _untouched(lab)
        kept = open(os.path.join(lab["data"], "startup_check.json"), encoding="utf-8").read()
        html = lab["client"].get("/v2/devices").get_data(as_text=True)
        # The column draws the startup check's record and never checks a device itself.
        assert _untouched(lab) == before, (before, _untouched(lab))
        assert open(os.path.join(lab["data"], "startup_check.json"),
                    encoding="utf-8").read() == kept
        # C704: the cell carries its row's place in the column (`data-v`) after its label.
        cells = dict(re.findall(r'<a href="/v2/device/(\w+)\?list=Lab">.*?data-label="Startup:"'
                                r'[^>]*>(.*?)</td>', html, re.S))
        assert "accounts not saved" in cells["r2"] and "does not carry username nmas" in cells["r2"]
        assert "accounts saved" in cells["r3"] and "it compares accounts only" in cells["r3"]
        assert "not checked" in cells["r4"]
        with open(os.path.join(lab["data"], "startup_check.json"), "w") as fh:
            fh.write("{ not json")
        html = lab["client"].get("/v2/devices").get_data(as_text=True)
        assert "the startup check&#39;s record could not be read" in html or \
            "the startup check's record could not be read" in html


class TestTheSelectionWords:
    @pytest.mark.parametrize("names, words", [
        (["r2", "r3"], ("2 selected", "· r2, r3", "(2)")),
        ([f"s{i}" for i in range(10)], ("10 selected", "· s0, s1, s2, s3, s4, s5, s6, s7 and 2 more",
                                         "(10)")),
    ])
    def test_as_the_browser_computes_them(self, names, words):
        import dukpy
        src = open(os.path.join(ROOT, "static", "js", "nmas_apply.js"), encoding="utf-8").read()
        got = dukpy.evaljs("var window = {};\n" + src + "\nwindow.NMAS_APPLY.deviceWords("
                           f"{json.dumps(names)})")
        assert (got["summary"], got["detail"], got["count"]) == words


# ------------------------------------------------ clicking what ships, where Firefox runs

@pytest.fixture(scope="module")
def live_browser():
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tests above still run")
    import app as A
    with browser.Served(A.app) as srv, browser.Browser() as b:
        yield browser, srv, b


@pytest.fixture
def served(lab, live_browser, monkeypatch):
    from modules.nsot import listref

    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    browser, srv, b = live_browser
    yield {"b": b, "srv": srv, "lab": lab}
    try:
        b.go("about:blank")
    finally:
        browser.close_socketio_sessions()


CARD = "document.getElementById('save-op')"
SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"


class TestInARealBrowser:
    def test_tick_actions_save_confirm_and_the_result_by_announcement(self, served):
        """The path a person takes: tick a device, Actions, Save (1)…, the plan, the confirm;
        the result arrives in place when the job announces `save` (the relay, never a
        timer)."""
        b, lab = served["b"], served["lab"]
        lab["running"]["r2"] = _broken(lab["captured"])
        before = _head(lab["repo"])
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(served["srv"].url("/v2/devices"))
        b.wait_for("return !!window.Alpine && " + SETTLED, 15)
        assert b.js("return document.querySelector('#dev-bar strong').textContent") == "0 selected"
        assert b.js("return document.querySelector('#dev-bar button[data-op=save]').disabled")
        b.click("#dev-r2")
        b.wait_for("return document.querySelector('#dev-bar strong').textContent === '1 selected'", 5)
        b.click('#dev-bar button[aria-haspopup="menu"]')
        b.wait_for("var m=document.querySelector('#dev-bar [role=menu]'); return m && m.offsetParent", 5)
        assert "Save (1)" in b.js("return document.querySelector('#dev-bar button[data-op=save]')"
                                  ".textContent")
        b.click("#dev-bar button[data-op=save]")
        b.wait_for(f"return {CARD} && {CARD}.querySelector('.op-confirm') && {SETTLED}", 15)
        assert "/v2/devices/save" in b.js("return location.pathname")
        assert lab["sent"] == []
        b.js("window.__notReloaded = 1; return 1")
        b.click("#save-op .op-confirm")
        b.wait_for(f"return {CARD} && {CARD}.textContent.indexOf('1 saved and recorded') >= 0 "
                   f"&& {SETTLED}", 20)
        assert b.js("return window.__notReloaded") == 1
        assert len(lab["sent"]) == 1 and _head(lab["repo"]) != before
        assert "Source: save" in _message(lab["repo"])

    def test_the_running_card_draws_each_device_s_step_then_the_result(self, served,
                                                                       monkeypatch):
        """C605 in a real browser: the run held at r2's read-back, its row shows the step it
        is in and the commit waits; released, the result arrives by announcement."""
        import threading

        from modules.nsot import device_ops

        b, lab = served["b"], served["lab"]
        lab["running"]["r2"] = _broken(lab["captured"])
        reached, release = threading.Event(), threading.Event()

        def slow(ip, username, password, secret, device_type):
            device_ops.note("read_back")
            reached.set()
            release.wait(30)
            return {"ok": True, "state": "persisted", "detail": "carried"}
        monkeypatch.setattr("modules.nsot.onboard.persist_on_device", slow)
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        try:
            b.go(served["srv"].url("/v2/devices/save?list=Lab&device=r2"))
            b.wait_for(f"return {CARD} && {CARD}.querySelector('.op-confirm') && {SETTLED}", 15)
            b.click("#save-op .op-confirm")
            assert reached.wait(20), "the run never reached r2's read-back"
            # The card redraws on the device's own step (device_progress), never a timer. It
            # may first show the step before (C751: under the full suite's load the card drawn
            # before the announcement arrived answered first), so wait for the step itself.
            got = b.wait_for(
                "var r=document.querySelector('.run-row-running[data-row=r2]');"
                "var c=r && r.querySelector('.run-step-running .run-words');"
                "var m=document.querySelector('.run-final');"
                "return c && m && c.textContent.trim().indexOf('Read back') === 0 && "
                "[c.textContent.trim(), m.textContent.replace(/\\s+/g,' ')]", 15)
            assert got[0].startswith("Read back"), got
            assert "waits for every device's turn" in got[1], got
            assert b.js("return !!document.querySelector('#save-op input[name=q]')") is False
        finally:
            release.set()
        b.wait_for(f"return {CARD} && {CARD}.textContent.indexOf('1 saved and recorded') >= 0", 20)

    @pytest.mark.parametrize("path", ["/v2/devices", "/v2/devices/save?list=Lab&device=r2&device=r4&device=s9"])
    def test_at_phone_width_nothing_runs_past_the_screen(self, served, monkeypatch, path):
        from modules import csp
        # For the frame the page is measured in, and nothing else (as the layout test does).
        monkeypatch.setattr(csp, "STRICT_POLICY", csp.STRICT_POLICY.replace(
            "frame-ancestors 'none'", "frame-ancestors 'self'"))
        from tests.test_invalidation_map import _wrote_in_a_browser
        kept = _wrote_in_a_browser()
        b = served["b"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        b.go(served["srv"].url("/v2/devices"))
        b.wait_for("return !!window.Alpine", 10)
        b.js("var f=document.createElement('iframe'); f.id='phone'; f.width='390';"
             "f.height='800'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
             "f.style.border='0'; f.style.zIndex='9999';"
             f"f.src=location.origin + {json.dumps(path)};"
             "document.documentElement.appendChild(f); return 1")
        b.wait_for("var d=document.getElementById('phone').contentDocument;"
                   "return d && d.querySelector('#devices, #save-op') && d.defaultView.Alpine", 15)
        got = b.js("var w=document.getElementById('phone').contentWindow, d=w.document;"
                   "return {inner: w.innerWidth, scroll: d.documentElement.scrollWidth};")
        assert got["inner"] == 390 and got["scroll"] <= 390, got
        assert _wrote_in_a_browser() == kept, 'drawing it in a browser wrote the store or started a job'


def _unsteady_r2(**record):
    """r2 answering at the reachability read, with *record*'s fields beside it."""
    _store("reachability", {"devices": {
        "203.0.113.12": dict({"hostname": "r2", "list": "Lab", "answering": True}, **record),
        "192.0.2.13": {"hostname": "r3", "list": "Lab", "answering": True},
        "192.0.2.14": {"hostname": "r4", "list": "Lab", "answering": False}}})


class TestAnUnsteadyDeviceIsSavedLast:
    """C1490: Save All started in one of the lab's stalls failed on the devices that stalled,
    each saved when retried alone. A device answering at the reachability read that missed its
    last probe, or came back from not answering within `RECENT_RETURN_S`, is named on the plan
    ("their saves may fail") and saved after the rest, one at a time; it is never left out."""

    def test_a_missed_probe_or_a_recent_return_is_named_and_an_older_return_is_not(self, lab):
        import time

        from modules.nsot import save_op
        _unsteady_r2(last_result="missed", consecutive_misses=1, threshold=3)
        p = save_op.plan("Lab", ["r2", "r3"])
        why = {d["host"]: d["unsteady"] for d in p["devices"]}
        assert why["r2"] == ("missed its last probe at the reachability read (1 of the 3 "
                             "misses that make it not reachable)") and why["r3"] == ""
        assert p["last"] == ["r2"] and p["save"] == ["r2", "r3"]
        back = lambda s: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - s))
        _unsteady_r2(last_result="answered", back_at=back(120))
        assert save_op.plan("Lab", ["r2", "r3"])["last"] == ["r2"]
        _unsteady_r2(last_result="answered", back_at=back(save_op.RECENT_RETURN_S + 120))
        assert save_op.plan("Lab", ["r2", "r3"])["last"] == []

    def test_the_order_sends_nothing_new_so_the_confirm_s_hash_holds(self, lab):
        from modules.nsot import save_op
        steady = save_op.plan("Lab", ["r2", "r3"])["hash"]
        _unsteady_r2(last_result="missed", consecutive_misses=1, threshold=3)
        assert save_op.plan("Lab", ["r2", "r3"])["hash"] == steady

    def test_the_plan_says_so_and_the_run_saves_it_after_the_rest_on_its_own(
            self, lab, monkeypatch):
        from modules.nsot import onboard
        _unsteady_r2(last_result="missed", consecutive_misses=1, threshold=3)
        html = _page(lab, "r2", "r3")
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html))
        assert ("1 of the 2 to save missed a probe at the reachability read or came back just "
                "before it (r2): their saves may fail, so they are saved after the rest, one "
                "at a time.") in said
        assert "missed its last probe at the reachability read" in said
        threads, real = [], onboard.persist_on_device

        def persist(ip, *a, **k):
            threads.append((ip, threading.current_thread().name.split("_")[0]))
            return real(ip, *a, **k)
        monkeypatch.setattr(onboard, "persist_on_device", persist)
        lab["running"]["r2"] = _broken(lab["captured"])
        _forget(lab, "r3")
        status, result = _run(lab, "r2", "r3")
        assert status == 200
        # r3 is in no manifest, so only r2 reaches its save: on the one-at-a-time worker.
        assert threads == [("203.0.113.12", "save-last")], threads
        assert lab["records"] and lab["records"][0]["device"] == "r2"
