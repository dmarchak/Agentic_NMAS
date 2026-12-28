"""History as ONE timeline (C369; board D, signed off 2026-10-03): the History page and a
device's History tab are one reader, `history_sources.timeline`, and for every device they
return the SAME rows.

The lab (test_device_v2's, r3's real golden) is given records of every kind across three
devices: goldens by save and capture, a rename (s9 to s8, followed as `git log --follow`
follows one file), an intent commit, a measurement that changed no golden, the fleet's own
commit (the monitoring profile) and a baseline decision, deploy receipts, a planned-restart
window for two devices and one for the whole list, rotation rows (one for a device in no
list, which the list's timeline never shows), an acknowledgement, and a break-glass export
holding two devices. Then, for each device, the device tab's rows are the fleet timeline's
rows about that device, as data and as drawn; the fleet's own rows are on the page and never
on a tab.
"""

import html as _h
import json
import os
import re
import time

import pytest

from modules import history_sources as HS
from tests.test_device_v2 import _get, lab  # noqa: F401 (the fixture)

DEVICES = ("r3", "r4", "s8")


def _now(offset=0):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + offset))


def _commit(repo, message, *paths, allow_empty=False):
    from modules.nsot import repo as R
    for p in paths:
        assert R.git(repo, "add", "-A", p)[0] == 0
    args = ["commit", "-q", "-m", message] + (["--allow-empty"] if allow_empty else [])
    rc, out, err = R.git(repo, *args)
    assert rc == 0, err or out


@pytest.fixture
def planted(lab, tmp_path, monkeypatch):  # noqa: F811
    from modules import acknowledgements, restarts, reveal_audit
    # The reveal record is this lab's own (C837: History draws every reveal, and the process's
    # record holds other tests' reveals of a list also named Lab).
    monkeypatch.setattr(reveal_audit, "_path", lambda: str(tmp_path / "reveal_audit.jsonl"))
    # The restart record too (C1864): the two windows below cover the list Lab, and in the
    # session's store they quieted a later test's alert and drew in its device's History (a
    # different lab, its list also named Lab). DATA_DIR stays put: the lab's reader values live
    # there.
    monkeypatch.setattr(restarts, "_data", lambda name: str(tmp_path / name))
    # And the credential profile record (2026-11-05, the gate's browser3 shard with two workers):
    # a test that changed a profile earlier in the worker left its entry in the session's store,
    # and History drew it among this lab's fleet rows as a third kind, `credential`.
    from modules import credential_changes
    monkeypatch.setattr(credential_changes, "_path",
                        lambda: str(tmp_path / "credential_changes.jsonl"))
    # And the installation's settings record (2026-11-12, the gate's browser3 shard with two
    # workers again): a test that saved an installation card earlier in the worker left its
    # change in the session's store, and History drew it among this lab's fleet rows as
    # `setting`.
    from modules import installation_settings
    monkeypatch.setattr(installation_settings, "_path", lambda name: str(tmp_path / name))
    # And the record of AI calls, with the read loop's send log beside it (C4222, the serial
    # suite of 2026-11-23): a test that recorded a call earlier in the process left it in the
    # session's store, and History drew it among this lab's fleet rows as `ai_call` and
    # `ai_read`. `read_log.path` follows `calls._path`'s folder.
    from modules.ai import calls as ai_calls
    monkeypatch.setattr(ai_calls, "_path", lambda: str(tmp_path / "ai_calls.jsonl"))
    from modules.nsot import credential_rotation as cr
    from modules.nsot import listref, receipts
    from modules.nsot import repo as R

    repo = lab["repo"]
    body = open(os.path.join(repo, "golden", "r3.cfg"), encoding="utf-8").read()
    assert R.save_golden("Lab", [R.GoldenItem("r4", body.replace("hostname r3", "hostname r4"),
                                              "203.0.113.14", platform="cisco_ios"),
                                 R.GoldenItem("s9", body.replace("hostname r3", "hostname s9"),
                                              "203.0.113.29", platform="cisco_ios")],
                         source="capture", actor="alex@example.com", allow_new=True)["ok"]
    # A rename, by hand: the older commits name s9, and s8's history follows them.
    assert R.git(repo, "mv", "golden/s9.cfg", "golden/s8.cfg")[0] == 0
    _commit(repo, "golden: rename s9 to s8\n\nSource: rename\nActor: alex@example.com")
    with open(os.path.join(repo, "golden", "r3.cfg"), "a", encoding="utf-8") as fh:
        fh.write("! a second save\n")
    _commit(repo, "golden: 1 device(s) via save_all\n\nSource: save_all\n"
                  "Actor: operator@example.com\nDevices: r3\nDevices-Measured: r3, r4\n"
                  "Baseline: earned", "golden/r3.cfg")
    _commit(repo, "golden: measured\n\nSource: capture\nActor: alex@example.com\n"
                  "Devices-Measured: s8", allow_empty=True)
    os.makedirs(os.path.join(repo, "profile"), exist_ok=True)
    with open(os.path.join(repo, "profile", "monitoring.yml"), "w", encoding="utf-8") as fh:
        fh.write("sections: {}\n")
    _commit(repo, "profile: proposed\n\nSource: profile\nActor: operator@example.com",
            "profile/monitoring.yml")
    from modules.nsot import hostvars
    # The parser's whole document: an intent the templates cannot render is refused at
    # commit (C725), and a hand-typed two-key one does not render.
    from modules.nsot.parsers import get_parser
    hostvars.write_committed(repo, get_parser("cisco_ios").parse("hostname r4\n"))
    assert R.save_host_vars("Lab", ["r4"], actor="alex@example.com", source="extraction")["ok"]
    for i, d in enumerate(("r3", "r4", "r3")):
        assert receipts.write("Lab", [{"id": f"x{i}", "at": _now(i), "action": "deploy",
                                       "device": d, "actor": "operator@example.com",
                                       "outcome": "deployed", "program_lines": 2,
                                       "golden_commit": ""}])["ok"]
    assert restarts.record_planned(["r3", "r4"], time.time(), time.time() + 600,
                                   "alex@example.com", "IOS-XE upgrade", "test",
                                   list_name="Lab")["ok"]
    assert restarts.record_planned(["*"], time.time(), time.time() + 600, "alex@example.com",
                                   "the whole list", "test", list_name="Lab")["ok"]
    for d in ("r3", "zz-in-no-list"):
        cr.record_outcome("rotate", {"device": d, "actor": "alex@example.com",
                                     "state": cr.ROTATED_PERSISTED, "via": "device page",
                                     "steps": [{"name": "push", "ok": True}]}, list_name="Lab")
    # In this lab's own folder (C1873): appended to the session's DATA_DIR, it stayed there
    # for every later test of the process, as the break-glass export below did.
    monkeypatch.setattr(acknowledgements, "_path",
                        lambda: str(tmp_path / "acknowledgements.jsonl"))
    acknowledgements.record("authorisations:Lab:r4:shutdown", _now(), why="planned work",
                            by="alex@example.com", verified="person",
                            kind="repeated_authorisation", what="shutdown authorised 3 times")
    # And the break-glass export log (CI #1740, browser3 with two workers): appended to the
    # session's DATA_DIR, this export of r3 and r4 drew in a later test's fleet History as a
    # second device on a lab whose rows are r3's alone. History reads it through its owner
    # (`breakglass.all_exports`), here from this lab's own folder.
    from modules import breakglass as bg
    own = tmp_path / "breakglass"
    own.mkdir()
    exports = bg.all_exports
    monkeypatch.setattr(bg, "all_exports", lambda data_dir: exports(str(own)))
    with open(own / bg.EXPORT_LOG, "a") as fh:
        fh.write(json.dumps({"at": time.time(), "list": "Lab", "actor": "alex@example.com",
                             "via": "browser", "devices": {"r3": "d1", "r4": "d2"},
                             "key_fingerprint": "fp"}) + "\n")
    return listref.resolve("Lab")


def _retire_later(repo, device, seconds):
    """A retirement of *device*'s name, its commit dated *seconds* from now (the planted
    records all come before it): its golden and its manifest entry removed, as Retire's
    commit removes both, with the trailer Retire writes."""
    import subprocess

    from modules.nsot import manifest
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + seconds))
    env = dict(os.environ, GIT_COMMITTER_DATE=stamp, GIT_AUTHOR_DATE=stamp,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    subprocess.run(["git", "-C", repo, "rm", "-q", f"golden/{device}.cfg"], check=True, env=env)
    data = manifest.load_for_write(repo)
    gone = [k for k, e in data["devices"].items() if (e.get("name") or "") == device]
    for k in gone:
        del data["devices"][k]
    if gone:
        manifest.save(repo, data)
        subprocess.run(["git", "-C", repo, "add", manifest.manifest_path(repo)], check=True,
                       env=env)
    subprocess.run(["git", "-C", repo, "commit", "-q", "-m",
                    f"retire: {device}\n\nSource: retire\nActor: alex@example.com\n"
                    f"Retired-Device: {device}"], check=True, env=env)
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], check=True, env=env,
                          capture_output=True, text=True).stdout.strip()


class TestANameOnboardedAgainStartsAtItsRetirement:
    """C1420 (Lab 8 step 1): once a device is onboarded again under a retired name, its History
    (the tab, and History filtered to it) read every name-keyed record across the retirement,
    so the new device showed the old one's two weeks. A live name's view now starts at the
    name's newest retirement, whose row says where the earlier records are; History of every
    device keeps them."""

    def test_the_view_starts_at_the_retirement_and_says_where_the_rest_is(self, lab, planted):
        from modules import device_page
        from modules.nsot import receipts
        before = device_page.history(planted, {"hostname": "r3"})["events"]
        assert len(before) >= 3, "the floor: r3 has records before the retirement"
        sha = _retire_later(lab["repo"], "r3", 60)
        assert receipts.write("Lab", [{"id": "after", "at": _now(120), "action": "deploy",
                                       "device": "r3", "actor": "operator@example.com",
                                       "outcome": "deployed", "program_lines": 1,
                                       "golden_commit": ""}])["ok"]
        tab = device_page.history(planted, {"hostname": "r3"})
        assert not tab["errors"], tab["errors"]
        assert [e["kind"] for e in tab["events"]] == ["receipt", "golden"], [
            (e["kind"], e["what"], e["at"]) for e in tab["events"]]
        retired = tab["events"][1]
        assert retired["sha"] == sha
        assert "before this retirement are the retired device's" in retired["detail"]
        page = HS.timeline(planted, device="r3", limit=HS.MAX_LIMIT)
        assert [e["at"] for e in page["events"]] == [e["at"] for e in tab["events"]]

    def test_the_retirement_drawn_alone_names_its_actor(self, lab, planted):
        """C2184: filtered to intent, the retire commit's own row is not read, so the view
        draws "r3 retired (the device before)" in its place; that row carried no actor where
        the commit names one (Lab 8's r7 retirement, read on the host)."""
        sha = _retire_later(lab["repo"], "r3", 60)
        page = HS.timeline(planted, device="r3", kinds=["intent"], limit=HS.MAX_LIMIT)
        row = next(e for e in page["events"] if e["what"] == "r3 retired (the device before)")
        assert row["sha"] == sha and row["who"] == "alex@example.com", row

    def test_every_device_keeps_every_row(self, lab, planted):
        fleet_before = HS.timeline(planted, limit=HS.MAX_LIMIT, members=list(DEVICES))["events"]
        mine = len([e for e in fleet_before if HS.about(e, "r3")])
        _retire_later(lab["repo"], "r3", 60)
        fleet = HS.timeline(planted, limit=HS.MAX_LIMIT, members=list(DEVICES))["events"]
        assert len([e for e in fleet if HS.about(e, "r3")]) == mine + 1

    def test_a_retired_name_no_live_device_holds_is_not_cut(self, lab, planted):
        """The control: r4 is in no inventory row, so its records are its own, all of them."""
        from modules import device_page
        before = device_page.history(planted, {"hostname": "r4"})["events"]
        _retire_later(lab["repo"], "r4", 60)
        after = device_page.history(planted, {"hostname": "r4"})["events"]
        assert len(after) == len(before) + 1
        assert not any("retired device's" in (e.get("detail") or "") for e in after)

    def test_a_pending_device_of_the_name_starts_at_the_retirement(self, lab, planted):
        """C1476's member (12): a device being onboarded again under the retired name is in
        the manifest and not yet the inventory, so the cut, which asked the inventory alone,
        gave its page the retired device's records. The manifest counts as live too."""
        from modules import device_page
        from modules.nsot import manifest
        before = device_page.history(planted, {"hostname": "r4"})["events"]
        sha = _retire_later(lab["repo"], "r4", 60)
        manifest.upsert_device(lab["repo"], manifest.new_device_uid(), "r4",
                               mgmt_ip="192.0.2.44", platform="cisco_iosxe")
        after = device_page.history(planted, {"hostname": "r4"})["events"]
        assert len(before) >= 2, "the floor: r4 has records before the retirement"
        assert [e["sha"] for e in after] == [sha], [(e["kind"], e["what"]) for e in after]


def test_c1873_the_planted_lab_leaves_the_session_s_acknowledgements_alone(planted, tmp_path):
    """C1873: the fixture's acknowledgement went into the session's DATA_DIR, where every
    later test of the process read it. It is kept in the lab's own folder, and the session's
    store holds none of it."""
    from modules import acknowledgements
    from modules.config import DATA_DIR
    assert acknowledgements._path() == str(tmp_path / "acknowledgements.jsonl")
    assert "authorisations:Lab:r4:shutdown" in open(acknowledgements._path()).read()
    shared = os.path.join(DATA_DIR, "acknowledgements.jsonl")
    held = open(shared).read() if os.path.exists(shared) else ""
    assert "authorisations:Lab:r4:shutdown" not in held


class TestOneReaderTheSameRows:
    def test_every_device_tab_is_the_fleet_timeline_filtered_to_it(self, planted):
        from modules import device_page
        fleet = HS.timeline(planted, limit=HS.MAX_LIMIT, members=list(DEVICES))
        assert not fleet["errors"], fleet["errors"]
        kinds = {e["kind"] for e in fleet["events"]}
        # The floor: the lab reaches every kind the parity is claimed over.
        assert {"golden", "intent", "measured", "commit", "decision", "receipt", "window",
                "rotation", "acknowledged", "breakglass"} <= kinds, kinds
        for d in DEVICES:
            tab = device_page.history(planted, {"hostname": d})
            assert not tab["errors"], (d, tab["errors"])
            mine = [e for e in fleet["events"] if HS.about(e, d)][:tab["limit"]]
            assert tab["events"], d
            assert tab["events"] == mine, d

    def test_the_rename_is_followed_by_both(self, planted):
        from modules import device_page
        s8 = device_page.history(planted, {"hostname": "s8"})["events"]
        whats = [e["what"] for e in s8 if e["kind"] == "golden"]
        # C367: the rename is said as one, never as a recorded config.
        assert whats == ["Saved config renamed (rename)", "Saved config recorded (capture)"], [
            (e["what"], e["devices"], e["detail"]) for e in s8 if e["kind"] == "golden"]
        assert [e["devices"] for e in s8 if e["kind"] == "golden"] == [["s8"], ["r4", "s8"]]

    def test_c367_each_change_is_said_by_what_its_commit_did_to_the_file(self):
        """From the commit's own file statuses: a pure rename "renamed", a deletion (an
        abandoned onboarding's intent) "removed", an edit, or a rename with edits, as before."""
        def verb(*files, folder="host_vars"):
            return HS._change_verb({"files": list(files)}, folder, "committed")
        assert verb(("D", "host_vars/r1.yml", "")) == "removed"
        assert verb(("R100", "golden/s8.cfg", "golden/s9.cfg"), folder="golden") == "renamed"
        assert verb(("M", "host_vars/r1.yml", "")) == "committed"
        assert verb(("R087", "host_vars/r2.yml", "host_vars/r9.yml")) == "committed"
        assert verb(("D", "host_vars/r1.yml", ""), ("M", "host_vars/r2.yml", "")) == "committed"
        assert verb(("D", "golden/r1.cfg", "")) == "committed", "another folder's file"

    def test_the_fleets_own_rows_are_on_the_page_and_never_on_a_tab(self, planted):
        from modules import device_page
        fleet = HS.timeline(planted, limit=HS.MAX_LIMIT, members=list(DEVICES))["events"]
        own = [e for e in fleet if not e["devices"]]
        assert {e["kind"] for e in own} == {"commit", "decision"}
        for d in DEVICES:
            assert not [e for e in device_page.history(planted, {"hostname": d})["events"]
                        if not e["devices"]]
        assert not any("zz-in-no-list" in e["devices"] for e in fleet), \
            "a rotation row names no list: the list's timeline keeps its own devices"

    def test_both_screens_draw_the_same_rows(self, lab, planted, monkeypatch):  # noqa: F811
        from modules.nsot import listref
        monkeypatch.setattr(listref, "active", lambda: planted)
        monkeypatch.setattr("modules.device.load_saved_devices",
                            lambda *a, **k: [{"hostname": d} for d in DEVICES])

        # The same rows, the same words. One difference by design (the operator, 2026-11-13,
        # "no Device column on a device's own History tab"): the page names each row's devices
        # in its Device cell, and the tab, where every row is that device's, draws no such
        # cell and says what the cell held beyond this device as a mark on the line.
        device = re.compile(r'<span class="hist-dev[^"]*">(.*?)</span>', re.S)
        also = re.compile(r'<span class="tl-mark tl-also"> · (.*?)</span>', re.S)

        def text(s):
            return " ".join(_h.unescape(re.sub(r"<[^>]+>", " ", s)).split())

        def rows(html, cell):
            """Each line's words without *cell*, and what *cell* said (or "")."""
            lines = re.findall(r'<summary class="hist-sum">(.*?)</summary>', html, re.S)
            return [(text(cell.sub("", s)), text("".join(cell.findall(s)))) for s in lines]

        def beyond(named, d):
            """What the tab's mark says for a Device cell reading *named*."""
            if named in (d, ""):
                return ""
            if named == "every device" or not re.fullmatch(r"[\w., -]+", named):
                return named
            if named.endswith(" devices"):
                return f"with {int(named.split()[0]) - 1} other devices"
            return "with " + ", ".join(n for n in named.split(", ") if n != d)

        from tests.test_committed_before_p1 import _left
        kept = _left(lab)
        marked = 0
        for d in DEVICES:
            tab = rows(_get(lab, f"/v2/device/{d}/history")[1], also)
            page = rows(lab["client"].get(f"/v2/history?device={d}&since=").get_data(as_text=True),
                        device)[:len(tab)]
            assert tab and [words for words, _ in tab] == [words for words, _ in page], d
            assert [mark for _, mark in tab] == [beyond(named, d) for _, named in page], d
            assert all(named for _, named in page), "the page names each row's devices"
            marked += sum(1 for _, mark in tab if mark)
        assert _left(lab) == kept, "drawing History or a tab committed, wrote or started"
        # The lab reaches rows of more than one device (a Save All, a fleet's window).
        assert marked >= 2, marked

    def test_c1899_each_row_names_its_store_and_its_read_on_hover(self, planted):
        """C1899 (provenance on hover): each row's kind names, on hover, the store the reader
        read the row from and when that store was read, for every row of every kind the lab
        plants: the timeline's rows drawn by the one row macro History and a device's tab
        draw (`_timeline.html`), each title the reader's own `read_from` in words and its
        store's `read_at`. A save's persistence, kept in the rotation store, is never said to
        be a rotation's (C362)."""
        import flask

        import app as A
        read = HS.timeline(planted, limit=200, members=list(DEVICES))
        with A.app.test_request_context("/v2/history"):
            html = flask.render_template_string(
                '{% from "v2/_timeline.html" import timeline_rows %}{{ timeline_rows(h) }}',
                h=read)
        by_id = {e["id"]: e for e in read["events"]}
        drawn = dict(re.findall(r'<details class="hist-row tl-row" id="([^"]+)"[^>]*>\s*'
                                r'<summary class="hist-sum">.*?class="hist-kind"><span '
                                r'class="badge [^"]*"(?: title="([^"]*)")?', html, re.S))
        compared = set()
        for rid, e in by_id.items():
            if rid not in drawn:
                continue                            # a run's later row, opened under it
            store = read["read_at"][e["read_from"]]
            assert store["at"] and store["words"] == HS.store_words(e["read_from"]), e["id"]
            assert _h.unescape(drawn[rid]) == (
                f"From the {store['words']} record, read {store['at'][:10]} "
                f"{store['at'][11:19]} UTC"), (rid, drawn[rid])
            compared.add(e["kind"])
        # The floor: rows of the kinds the lab plants, each from its own store, were compared.
        assert {"golden", "intent", "receipt", "window", "rotation", "breakglass"} <= compared, \
            compared
        assert "rotat" not in HS.store_words("rotation")
