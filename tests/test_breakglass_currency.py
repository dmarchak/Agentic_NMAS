"""C182: does the emergency access backup hold the credential NMAS holds NOW?

The record lives on the operator's laptop; the credentials NMAS holds live on
the host, encrypted with the host's key. `verify` proved the record opens and
compared it with nothing, and a rotation made it stale with nothing saying so.
Both sides now compute the same salted digest: `digests` on the host,
`verify --against` beside the record. No credential crosses, none is printed,
and no device is contacted. Each export is logged (digests only), so job
health names a device whose entry a rotation has made stale, and the rotation
message says to export again.
"""

import json
import os
import socket
import sys

import pytest

import modules.breakglass as bg
from tests.test_breakglass import _cli

PASS = "a-long-enough-passphrase"
RECORD = [{"hostname": h, "ip": f"192.0.2.{i}", "username": "admin", "password": pw,
           "platform": "cisco_iosxe"}
          for i, (h, pw) in enumerate((("r1", "old-r1-pass-1234"), ("s1", "old-s1-pass-1234"),
                                       ("bp-ztp-a", "probe-pass-12345")), 1)]
NOW = {"r1": "old-r1-pass-1234",          # unchanged
       "s1": "new-s1-pass-5678",          # rotated since the export
       "r2": "r2-pass-never-exported"}    # managed, not in the record


def _now_digests():
    return {h: bg.currency_digest(h, "admin", pw) for h, pw in NOW.items()}


class TestTheDigest:
    def test_it_is_salted_by_hostname_and_covers_the_username(self):
        a = bg.currency_digest("r1", "admin", "same")
        assert a == bg.currency_digest("r1", "admin", "same")
        assert a != bg.currency_digest("r2", "admin", "same"), "two devices, one password"
        assert a != bg.currency_digest("r1", "other", "same")
        assert "same" not in a

    def test_compare_names_each_state(self):
        rows = {r["device"]: r["state"] for r in bg.compare(
            bg.digests_of(RECORD), _now_digests())}
        assert rows == {"r1": "current", "s1": "differs", "bp-ztp-a": "left",
                        "r2": "missing"}


class TestTheEnableSecret:
    """C336: a record whose enable secret is older than the one held is not current, though
    its login is; a record exported before enable digests were kept is judged as before."""

    def _held(self, secret):
        return [dict(d, secret=secret if d["hostname"] == "r1" else "") for d in RECORD]

    def test_its_digest_is_its_own_and_salted_by_hostname(self):
        a = bg.enable_digest("r1", "en-secret-1234")
        assert a != bg.enable_digest("r2", "en-secret-1234")
        assert a != bg.currency_digest("r1", "", "en-secret-1234"), "never a login digest"
        assert "en-secret" not in a

    def test_an_older_enable_secret_differs_and_a_record_without_them_is_unchanged(self):
        then, now = self._held("old-enable-1234"), self._held("new-enable-5678")
        logins = bg.digests_of(then)
        assert logins == bg.digests_of(now), "the logins are the same"
        rows = {r["device"]: r["state"] for r in bg.compare(
            logins, bg.digests_of(now), bg.enable_digests_of(then), bg.enable_digests_of(now))}
        assert rows["r1"] == "differs" and rows["s1"] == "current", rows
        before = {r["device"]: r["state"] for r in bg.compare(
            logins, bg.digests_of(now), None, bg.enable_digests_of(now))}
        assert before["r1"] == "current", "a record keeping no enable digests: logins alone"

    def test_the_export_log_keeps_them_and_job_health_names_the_device(self, tmp_path):
        from modules.job_health import breakglass_rows
        then, now = self._held("old-enable-1234"), self._held("new-enable-5678")
        row = bg.record_export(str(tmp_path), list_name="default", devices=then,
                               path="/media/x.bg", key_fingerprint="fp", actor="op")
        assert row.get("enable") == bg.enable_digests_of(then)
        assert "old-enable-1234" not in (tmp_path / bg.EXPORT_LOG).read_text()
        exports = {"state": "ok", "by_list": {"default": row}}
        rows = breakglass_rows(exports=exports, current={"default": bg.digests_of(now)},
                               current_enable={"default": bg.enable_digests_of(now)},
                               intact={"state": "absent", "by_sha": {}},
                               drills={"state": "absent", "rows": []},
                               all_exports={"state": "absent", "rows": []},
                               unreachable={})
        stale = [r for r in rows if r["unit"] == "breakglass:default"]
        assert stale and stale[0].get("devices") == ["r1"], rows
        assert "older credential for r1" in stale[0]["detail"]


@pytest.fixture
def record(tmp_path, monkeypatch):
    path = str(tmp_path / "rcn.bg")
    bg.write_record(path, bg.build_payload(RECORD, list_name="default",
                                           fernet_key=b"k" * 44), PASS)
    monkeypatch.setattr("getpass.getpass", lambda prompt="": PASS)
    return path


class TestVerifyAgainstTheHost:
    def _run(self, capsys, monkeypatch, *argv):
        cli = _cli()
        monkeypatch.setattr("sys.argv", ["nmas-breakglass", *argv])
        rc = cli.main()
        return rc, capsys.readouterr().out

    def test_each_device_is_named_with_its_state_and_no_value_is_printed(
            self, record, tmp_path, capsys, monkeypatch):
        against = tmp_path / "digests.json"
        against.write_text(json.dumps({"list": "default", "devices": _now_digests()}))
        # Verification contacts no device: any connect attempt fails the test.
        monkeypatch.setattr(socket, "create_connection",
                            lambda *a, **k: pytest.fail("verify tried to connect"))
        rc, out = self._run(capsys, monkeypatch, "verify", record, "--against", str(against))
        assert rc == 1
        compare = out[out.index("compare :"):]
        assert "r1          current" in compare
        assert "s1          DIFFERS" in compare
        assert "bp-ztp-a    left management" in compare
        assert "r2          MISSING" in compare
        for value in [d["password"] for d in RECORD] + list(NOW.values()):
            assert value not in out

    def test_all_current_exits_zero(self, record, tmp_path, capsys, monkeypatch):
        same = {d["hostname"]: bg.currency_digest(d["hostname"], d["username"], d["password"])
                for d in RECORD}
        against = tmp_path / "digests.json"
        against.write_text(json.dumps({"list": "default", "devices": same}))
        rc, out = self._run(capsys, monkeypatch, "verify", record, "--against", str(against))
        assert "3 current, 0 not: nothing to do" in out

    def test_the_host_side_prints_json_only_and_no_value(self, capsys, monkeypatch):
        cli = _cli()
        monkeypatch.setattr(cli, "_devices", lambda ln: [
            {"hostname": h, "username": "admin", "password": pw} for h, pw in NOW.items()])
        monkeypatch.setattr("sys.argv", ["nmas-breakglass", "digests", "--list", "default"])
        assert cli.main() == 0
        out = capsys.readouterr().out
        doc = json.loads(out)
        assert doc["devices"] == _now_digests() and doc["list"] == "default"
        assert not [v for v in NOW.values() if v in out]


class TestTheExportIsLogged:
    def test_digests_only_and_owner_only(self, tmp_path):
        row = bg.record_export(str(tmp_path), list_name="default", devices=RECORD,
                               path="/media/x.bg", key_fingerprint="fp", actor="op")
        path = tmp_path / bg.EXPORT_LOG
        assert oct(os.stat(path).st_mode & 0o777) == "0o600"
        text = path.read_text()
        assert not [d["password"] for d in RECORD if d["password"] in text]
        assert row["devices"] == bg.digests_of(RECORD)
        assert bg.last_exports(str(tmp_path))["by_list"]["default"]["path"] == "/media/x.bg"

    def test_absent_and_unreadable_are_different_answers(self, tmp_path):
        assert bg.last_exports(str(tmp_path))["state"] == "absent"
        (tmp_path / bg.EXPORT_LOG).write_text("{not json\n")
        assert bg.last_exports(str(tmp_path))["state"] == "unreadable"


class TestJobHealthTracksIt:
    def _rows(self, exports, current):
        from modules.job_health import breakglass_rows
        return breakglass_rows(exports=exports, current=current)

    def _export(self, digests, at=1_790_000_000.0):
        return {"state": "ok", "by_list": {"default": {
            "at": at, "list": "default", "path": "/media/x.bg", "devices": digests}}}

    def test_devices_rotated_since_the_export_are_ONE_row_naming_them(self):
        """The operator, 2026-10-13: one record, one cause, one action, so ONE row for the
        record, its devices named inside it (Needs attention had one Critical row each)."""
        (row,) = self._rows(self._export(bg.digests_of(RECORD)), {"default": _now_digests()})
        assert row["unit"] == "breakglass:default" and row["state"] == "breakglass_stale"
        assert row["devices"] == ["r2", "s1"], "r1 is current; bp-ztp-a left: history"
        assert row["headline"].startswith(
            "The emergency access backup is out of date: 2 devices rotated since the last export "
            "(r2, s1)")
        assert "older credential for s1" in row["detail"] and "no entry for r2" in row["detail"]
        assert row["action"]["label"].startswith("Export it on Credentials…")
        # The interpreter the app runs, never a shell's python3 (Phase 4 section 8).
        assert row["action"]["command"].startswith(
            f"{sys.executable} scripts/nmas-breakglass export --list default --out /dev/shm/")

    def test_an_export_clears_it_and_one_more_rotation_is_one_row_naming_one(self):
        (r,) = self._rows(self._export(_now_digests()), {"default": _now_digests()})
        assert r["state"] == "ok"
        later = dict(_now_digests())
        later["r1"] = "a-new-digest"
        (row,) = self._rows(self._export(_now_digests()), {"default": later})
        assert row["state"] == "breakglass_stale" and row["devices"] == ["r1"]
        assert "1 device rotated since the last export (r1)" in row["headline"]

    def test_all_current_is_one_ok_row_naming_the_count(self):
        (r,) = self._rows(self._export(_now_digests()), {"default": _now_digests()})
        assert r["state"] == "ok" and "3 of 3 devices current" in r["detail"]
        # C1364: the copy is checked on Credentials, never by a host command.
        assert "on Credentials, Check a break-glass file…" in r["action"]["label"], r["action"]
        assert "command" not in r["action"]

    def test_no_export_logged_is_unknown_and_says_how_to_settle_it(self):
        """The name is from when no export logged read "unknown"; it is ABSENT, in its own
        state (the operator, 2026-11-10: the kit's "breakglass:lab9 could not be checked")."""
        (r,) = self._rows({"state": "absent", "by_list": {}}, {"default": _now_digests()})
        assert r["state"] == "breakglass_never" and "--against" in r["detail"]
        assert r["action"]["label"].startswith("Export the emergency access backup to establish "
                                               "the fleet snapshot")
        assert r["action"]["open"] == "breakglass_export" and r["action"]["list"] == "default", \
            "the row opens the browser export (7.3)"
        assert "/dev/shm/" in r["action"]["command"], "the host's way: never beside data/key.key"

    def test_an_unreadable_log_is_unknown_never_current(self):
        (r,) = self._rows({"state": "unreadable", "by_list": {}, "error": "bad"},
                          {"default": _now_digests()})
        assert r["state"] == "unknown" and "not the same as current" in r["detail"]

    def test_no_devices_is_no_row(self):
        assert self._rows({"state": "absent", "by_list": {}}, {"default": {}}) == []

    @pytest.mark.parametrize("exports", [{"state": "absent", "by_list": {}},
                                         {"state": "ok", "by_list": {"another": {"at": 1.0}}}])
    def test_absent_is_said_as_never_exported_naming_the_network_and_its_devices(self, exports):
        """No log at all, and a log holding only another network's export: both read, and
        neither holds one of this network. Never "could not be checked"."""
        (r,) = self._rows(exports, {"default": _now_digests()})
        assert (r["unit"], r["state"], r["list"]) == ("breakglass:default", "breakglass_never",
                                                      "default")
        assert r["headline"] == "No emergency access backup has been exported for default"
        assert "holds the credentials Mercury holds for its 3 devices" in r["detail"]
        assert "nothing recovers them" in r["detail"]
        assert r["action"]["label"].endswith("on Credentials, Export the record…")
        assert r["action"]["open"] == "breakglass_export"

    def test_absent_and_unreadable_are_two_states_with_two_sets_of_words(self):
        (absent,) = self._rows({"state": "absent", "by_list": {}}, {"default": _now_digests()})
        (unread,) = self._rows({"state": "unreadable", "by_list": {}, "error": "bad"},
                               {"default": _now_digests()})
        assert (absent["state"], unread["state"]) == ("breakglass_never", "unknown")
        assert "is unreadable" in unread["detail"] and "unreadable" not in absent["detail"]
        assert "headline" not in unread and "action" not in unread

    def test_needs_attention_draws_never_exported_as_a_warning_with_its_action(self):
        """The row a person reads: what is missing, never "could not be checked", a warning
        as the Credentials page draws the same state, and the action that opens the export.
        An unreadable log stays the unknown it was."""
        from modules import attention as A

        absent = self._rows({"state": "absent", "by_list": {}}, {"default": _now_digests()})
        unread = self._rows({"state": "unreadable", "by_list": {}, "error": "bad"},
                            {"default": _now_digests()})
        res = A.job_health_source(health=lambda: {"jobs": absent + unread})
        rows = {r["id"]: r for r in res["rows"]}
        never = rows["job_health:breakglass:default"]
        assert never["what"] == "No emergency access backup has been exported for default"
        assert never["level"] == "warning" and "could not be checked" not in never["what"]
        assert never["action"]["open"] == "breakglass_export"
        assert never["action"]["list"] == "default"
        assert never["operands"]["list"] == "default"
        assert A._JOB_STATES["breakglass_never"][1] == "warning"
        assert rows["job_health:breakglass"]["what"] == "breakglass could not be checked"
        assert rows["job_health:breakglass"]["level"] == "unknown"

    @pytest.mark.parametrize("case", ["stale", "never"])
    def test_its_button_opens_the_export_never_the_first_device_it_names(self, case):
        """The browser walk of 2027-01-01: the out-of-date row's one button read "Open r1",
        the first device it named, where its action says to export on Credentials. The row
        opens Credentials with its network's export opened in place."""
        from urllib.parse import parse_qs, urlsplit

        from modules import attention as A

        jobs = (self._rows(self._export(bg.digests_of(RECORD)), {"default": _now_digests()})
                if case == "stale" else
                self._rows({"state": "absent", "by_list": {}}, {"default": _now_digests()}))
        res = A.job_health_source(health=lambda: {"jobs": jobs})
        (row,) = [r for r in res["rows"] if r["id"] == "job_health:breakglass:default"]
        assert (row.get("devices") or []) == (["r2", "s1"] if case == "stale" else [])
        assert A.first_action(row) == "href", A.first_action(row)
        got = urlsplit(row["action"]["href"])
        assert got.path == "/v2/credentials"
        assert parse_qs(got.query) == {"list": ["default"], "open": ["export"]}

    def test_needs_attention_draws_the_stale_state_loud_and_named(self):
        from modules.attention import _JOB_STATES
        words, level = _JOB_STATES["breakglass_stale"]
        assert level == "danger" and "cannot recover a device rotated since" in words


class TestBehindBeforeOutOfDate:
    """C2032 (the operator, 2026-10-28): at fleet scale every rotation raised a Critical on the
    most sensitive item. The record is BEHIND, a warning naming its deadline, for a day after
    the first rotation it misses (`BREAKGLASS_BEHIND_HOURS`), and out of date, danger, past it;
    a device with no entry starts no clock, so that record is out of date at once."""

    ROTATED = 1_790_000_000.0

    def _rows(self, monkeypatch, now, current=None):
        from modules import job_health as J
        from modules.nsot import scheduled_rotation as SR
        monkeypatch.setattr(SR, "last_rotations",
                            lambda: {"s1": (self.ROTATED, J._iso(self.ROTATED))})
        exported = dict(_now_digests(), s1=bg.currency_digest("s1", "admin", "old-s1-pass-1234"))
        exports = {"state": "ok", "by_list": {"default": {
            "at": self.ROTATED - 3600, "list": "default", "path": "/media/x.bg",
            "devices": exported}}}
        return [r for r in J.breakglass_rows(exports=exports,
                                             current={"default": current or _now_digests()},
                                             intact={}, drills={}, all_exports={}, now=now)
                if r["unit"] == "breakglass:default"]

    def test_inside_the_day_it_is_behind_naming_its_deadline(self, monkeypatch):
        from modules import job_health as J
        (row,) = self._rows(monkeypatch, now=self.ROTATED + 23 * 3600)
        by = J._iso(self.ROTATED + J.BREAKGLASS_BEHIND_HOURS * 3600)
        assert J.BREAKGLASS_BEHIND_HOURS == 24
        assert row["state"] == "breakglass_behind" and row["devices"] == ["s1"]
        assert row["deadline"] == by
        assert row["headline"] == (
            "The emergency access backup is behind: 1 device rotated since the last export "
            f"(s1), since {J._iso(self.ROTATED)}; export it again by {by}")
        assert row["action"]["open"] == "breakglass_export", "the same one action"

    def test_past_the_day_it_is_out_of_date_naming_the_deadline_it_passed(self, monkeypatch):
        from modules import job_health as J
        (row,) = self._rows(monkeypatch, now=self.ROTATED + 25 * 3600)
        assert row["state"] == "breakglass_stale"
        assert row["headline"].endswith(
            f"past its {J._iso(self.ROTATED + 24 * 3600)} deadline")

    def test_a_device_with_no_entry_is_out_of_date_at_once(self, monkeypatch):
        current = dict(_now_digests(), r9=bg.currency_digest("r9", "admin", "r9-pass-55667"))
        (row,) = self._rows(monkeypatch, now=self.ROTATED + 60, current=current)
        assert row["state"] == "breakglass_stale" and "r9" in row["devices"]
        assert "deadline" not in row["headline"]

    def test_a_device_it_cannot_recover_not_answering_is_out_of_date_at_once(
            self, monkeypatch, tmp_path):
        """C2032's last clause: inside the day, a device the record cannot recover that the
        reachability reader's stored value holds as not answering makes the record out of date
        at once, naming it; another device not answering, or one in another network, leaves
        it behind; an unreadable value escalates nothing."""
        from modules import reader_job
        monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))

        def stored(devices):
            path = reader_job.store_path("reachability")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"last_good": {"value": {"devices": devices},
                                         "value_at": "2026-09-30T10:00:00Z"}}, fh)

        def dev(host, answering, list_name="default"):
            return {"answering": answering, "hostname": host, "list": list_name,
                    "since": "2026-09-30T08:00:00Z"}

        inside = self.ROTATED + 3600
        (row,) = self._rows(monkeypatch, now=inside)
        assert row["state"] == "breakglass_behind", "floor: nothing stored, behind"
        stored({"192.0.2.1": dev("s1", True), "192.0.2.2": dev("r1", False),
                "192.0.2.3": dev("s1", False, "other")})
        (row,) = self._rows(monkeypatch, now=inside)
        assert row["state"] == "breakglass_behind" and row["not_answering"] == [], row
        stored({"192.0.2.1": dev("s1", False), "2001:db8::2": dev("r1", False)})
        (row,) = self._rows(monkeypatch, now=inside)
        assert row["state"] == "breakglass_stale" and row["not_answering"] == ["s1"], row
        assert row["headline"].endswith(
            "; s1 is not answering, and the record cannot recover it"), row["headline"]
        assert "deadline" not in row["headline"]
        with open(reader_job.store_path("reachability"), "w", encoding="utf-8") as fh:
            fh.write("{not json")
        (row,) = self._rows(monkeypatch, now=inside)
        assert row["state"] == "breakglass_behind", "an unread value escalates nothing"

    def test_needs_attention_draws_behind_as_a_warning_and_the_page_names_the_deadline(
            self, monkeypatch):
        from modules import attention as A
        from modules import job_health as J
        rows = self._rows(monkeypatch, now=self.ROTATED + 3600)
        got = A.job_health_source(health=lambda: {"jobs": rows})
        (r,) = [x for x in got["rows"] if x["id"] == "job_health:breakglass:default"]
        assert r["level"] == "warning" and r["what"].startswith(
            "The emergency access backup is behind")
        assert A._JOB_STATES["breakglass_behind"][1] == "warning"
        from modules import breakglass_page as P
        cached = {"state": "ok", "doc": {"last_good": {
            "value": {"health": {"jobs": rows}}, "value_at": J._iso(self.ROTATED + 3600)}}}
        page = P.record("default", cached=cached, intact={}, exports={
            "state": "ok", "by_list": {"default": {"at": self.ROTATED - 3600, "devices": {}}}})
        assert page["state"] == "stale" and page["stale"] == ["s1"]
        assert page["words"].endswith("; export it again by " + J._iso(self.ROTATED + 24 * 3600))


class TestTheRotationNamesTheRecord:
    @pytest.mark.parametrize("state", ["rotated_and_persisted",
                                       "rotated_persistence_not_attempted",
                                       "rotated_persistence_unverified",
                                       "rotated_not_recorded"])
    def test_every_rotated_state_says_to_export_again(self, state):
        from modules.nsot.credential_rotation import summarise
        assert "emergency access backup now holds its OLD credential" in summarise(
            {"device": "s1", "state": state})

    @pytest.mark.parametrize("state", ["reverted", "not_started"])
    def test_an_unchanged_device_does_not(self, state):
        from modules.nsot import credential_rotation as CR
        s = {"reverted": CR.REVERTED, "not_started": CR.NOT_STARTED}[state]
        assert "break-glass" not in CR.summarise({"device": "s1", "state": s})


class TestTheCliExportLogsItself:
    """Its control passed until this existed: the log was written by the
    module and nothing drove `export` to show the CLI calls it."""

    def test_an_export_writes_the_log_row_for_its_list(self, tmp_path, capsys, monkeypatch):
        from cryptography.fernet import Fernet

        cli = _cli()
        key = Fernet.generate_key()
        monkeypatch.setattr(cli, "_devices", lambda ln: [dict(d, secret="", list_name=ln,
                                                               container="") for d in RECORD])
        monkeypatch.setattr(cli, "_live_key", lambda data_dir="": key)
        monkeypatch.setattr(cli, "_live_stores", lambda data_dir="": {})
        monkeypatch.setattr(cli, "_data_dir", lambda data_dir="": str(tmp_path))
        monkeypatch.setattr("getpass.getpass", lambda prompt="": PASS)
        out = tmp_path / "rcn.bg"
        monkeypatch.setattr("sys.argv", ["nmas-breakglass", "export", "--list", "default",
                                         "--out", str(out)])
        assert cli.main() == 0
        assert "logged  :" in capsys.readouterr().out
        logged = bg.last_exports(str(tmp_path))["by_list"]["default"]
        assert logged["devices"] == bg.digests_of(RECORD)
        assert logged["path"] == str(out)
