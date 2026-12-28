"""Tier 2, "Run a privileged command…" (modules/nsot/privileged.py, routes/privileged_v2.py;
boards T2-A to T2-D, approved 2026-10-08; NSOT_TIER2_PRIVILEGED.md).

Built from the probe's measurements on r2 and s1: the reads its verify judges are those
captures (`tests/fixtures/operational/`, the README's Tier 2 section), the prompts it answers
are the ones the devices asked (`tests/fixtures/tier2/`). Where a test needs a state no capture
holds (a debug on, a buffer with lines), it is the capture with one line added, said so.
The device session is faked at the connection seam; the engine, the hold, the record, the
routes and History run for real.
"""

import html as html_mod
import os
import re

import pytest

from modules.nsot import privileged as P
from tests.test_device_v2 import lab  # noqa: F401 (the fixture)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OPS = os.path.join(ROOT, "tests", "fixtures", "operational")
T2 = os.path.join(ROOT, "tests", "fixtures", "tier2")
R2_CFG = os.path.join(ROOT, "tests", "fixtures", "configs", "fleet", "r2.cfg")


def _cap(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


class TestTheMeasuredPrompts:
    def test_the_prompts_are_what_the_devices_asked(self):
        assert _cap(T2, "r2__clear_counters_Loopback0.txt").strip().splitlines()[-1] == \
            P.COUNTERS_PROMPT
        assert _cap(T2, "r2__clear_logging.txt").strip().splitlines()[-1] == P.LOGGING_PROMPT
        assert P.COMMANDS["clear-arp"]["prompt"] is None
        assert P.COMMANDS["undebug-all"]["prompt"] is None


class TestVerifyOnTheRealReads:
    @pytest.mark.parametrize("host, seconds", [("r2", 5), ("s1", 2)])
    def test_counters_cleared_just_now(self, host, seconds):
        before = _cap(OPS, f"{host}__show_interfaces_Loopback0.txt")
        after = _cap(OPS, f"{host}__show_interfaces_Loopback0__after_clear_counters.txt")
        assert P.verify("clear-counters", before, after) == {
            "ok": True, "words": f'cleared {seconds} s ago (Last clearing of "show interface" '
                                 'counters)'}
        got = P.verify("clear-counters", before, before)
        assert got["ok"] is False and "reads never" in got["words"], got

    def test_counters_with_no_clearing_line_decide_nothing(self):
        assert P.verify("clear-counters", "", "Loopback0 is up")["ok"] is None

    @pytest.mark.parametrize("host", ["r2", "s1"])
    def test_logging_emptied(self, host):
        after = _cap(OPS, f"{host}__show_logging__after_clear_logging.txt")
        # A buffer with a line: the capture with one line added after its header.
        before = after.rstrip("\n") + "\n*Oct  8 17:40:01.000: %SYS-5-CONFIG_I: Configured\n"
        assert P.verify("clear-logging", before, after)["ok"] is True
        assert P.verify("clear-logging", before, before)["ok"] is False
        assert P.verify("clear-logging", before, "Syslog logging: enabled")["ok"] is None

    @pytest.mark.parametrize("host", ["r2", "s1"])
    def test_nothing_on_is_the_measured_form_exactly(self, host):
        text = _cap(OPS, f"{host}__show_debugging.txt")
        assert P.nothing_on(text)
        on = text + "\nIP routing:\n  IP routing debugging is on\n"   # the capture, one debug added
        assert not P.nothing_on(on)
        assert P.verify("undebug-all", on, on)["ok"] is None, "never claimed by resemblance"

    def test_arp_back(self):
        row = "Internet  198.51.100.{n}   1   5254.0000.000{n}  ARPA   GigabitEthernet3\n"
        two = row.format(n=1) + row.format(n=2)
        assert P.verify("clear-arp", two, two)["ok"] is True
        assert P.verify("clear-arp", two, row.format(n=1))["ok"] is False


def _loopback_address():
    """r2's real config (the lab fixture's committed golden for r3): Loopback0's address."""
    text = _cap(R2_CFG)
    block = re.search(r"^interface Loopback0\n((?: .*\n)+)", text, re.M).group(1)
    return re.search(r"ip address (\S+)", block).group(1)


@pytest.fixture
def t2(lab, monkeypatch):  # noqa: F811
    """The lab, r3 reached on its golden's Loopback0 address (as this lab's devices are), its
    session faked: reads answered from the captures, sends recorded."""
    import modules.device as D
    real = D.load_saved_devices
    loop = _loopback_address()

    def devices(path):
        out = real(path)
        for d in out:
            if d.get("hostname") == "r3":
                d["ip"] = loop
        return out

    monkeypatch.setattr("modules.device.load_saved_devices", devices)
    session = Session()
    monkeypatch.setattr("modules.connection.with_temp_connection", session)
    monkeypatch.setattr("modules.commands.run_device_command",
                        lambda conn, cmd, **kw: conn.read(cmd))
    monkeypatch.setattr("time.sleep", lambda s: None)
    lab["session"], lab["loop"] = session, loop
    return lab


class Session:
    """r3 at the connection seam: each read answered in turn from *reads*, each send's answer
    from *sends*; everything sent recorded."""

    def __init__(self):
        self.reads, self.sends, self.sent, self.calls = {}, {}, [], {}

    def __call__(self, dev, fn):
        return fn(self)

    def read(self, cmd):
        seq = self.reads.get(cmd, f"% no capture for {cmd}")
        self.calls[cmd] = self.calls.get(cmd, 0) + 1
        return seq[min(self.calls[cmd], len(seq)) - 1] if isinstance(seq, list) else seq

    def send_command_timing(self, text, **kw):
        self.sent.append(text)
        return self.sends.get(text, "r3#")


def _touched(t2):
    """What drawing the card must leave as it was: what the device session sent and read
    (the fake's `sent` and `calls`) and the runs started (`capture_job`'s jobs)."""
    from modules.nsot import capture_job
    s = t2["session"]
    return list(s.sent), dict(s.calls), sorted(capture_job._jobs)


COUNTERS_BEFORE = _cap(OPS, "r2__show_interfaces_Loopback0.txt").replace("Loopback0", "GigabitEthernet2")
COUNTERS_AFTER = _cap(OPS, "r2__show_interfaces_Loopback0__after_clear_counters.txt").replace(
    "Loopback0", "GigabitEthernet2")


class TestThePlan:
    def test_the_choices_are_the_devices_own_and_never_the_management_one(self, t2):
        p = P.plan("Lab", "r3", "", "")
        assert p["management"] == "Loopback0"
        assert "GigabitEthernet2" in p["interfaces"] and "Loopback0" not in p["interfaces"]
        assert [c["key"] for c in p["commands"]] == ["clear-counters", "clear-arp",
                                                     "clear-logging", "undebug-all"]
        assert "clear-bgp-soft" in p["not_measured"]

    @pytest.mark.parametrize("key, arg, words", [
        ("clear-counters", "Loopback0", "the address Mercury reaches r3 on"),
        ("clear-arp", "Loopback0", "Tier 2 never clears it"),
        ("clear-counters", "GigabitEthernet99", "is not an interface of r3"),
        ("clear-counters", "", "choose an interface"),
        ("clear-logging", "GigabitEthernet2", "takes no argument"),
        # H21: the BGP clears are self-healing's (privileged.SESSION_CLEARS), not this menu's.
        ("clear-bgp-soft", "", "is not on this menu"),
        ("reload", "", "is not a Tier 2 command here"),
    ])
    def test_refused_before_anything_is_read(self, t2, key, arg, words):
        p = P.plan("Lab", "r3", key, arg)
        assert not p["ok"] and words in " ".join(p["refusals"]), p["refusals"]

    def test_the_hash_binds_the_device_and_the_command(self, t2):
        a = P.plan("Lab", "r3", "clear-counters", "GigabitEthernet2")
        assert a["ok"] and a["hash"] == P.plan("Lab", "r3", "clear-counters", "GigabitEthernet2")["hash"]
        assert a["hash"] != P.plan("Lab", "r3", "clear-counters", "GigabitEthernet3")["hash"]
        assert a["command"] == "clear counters GigabitEthernet2" and a["prompt"] == P.COUNTERS_PROMPT


REASON = "fleet snapshot before watching CRC errors"


class TestApply:
    def _apply(self, t2, key="clear-counters", arg="GigabitEthernet2", reason=REASON, **kw):
        h = P.plan("Lab", "r3", key, arg)["hash"]
        return P.apply("Lab", "r3", key, arg, actor="op@example.invalid",
                       confirmed_hash=kw.get("hash", h), reason=reason)

    def test_the_measured_prompt_answered_once_before_kept_verified_recorded(self, t2):
        s = t2["session"]
        s.reads["show interfaces GigabitEthernet2"] = [COUNTERS_BEFORE, COUNTERS_AFTER]
        s.sends["clear counters GigabitEthernet2"] = _cap(T2, "r2__clear_counters_Loopback0.txt")
        rec = self._apply(t2)
        assert rec["state"] == "done", rec
        assert s.sent == ["clear counters GigabitEthernet2", "\n"], s.sent
        assert rec["answered"] == P.COUNTERS_PROMPT
        assert "403 packets output" in rec["before"], "the evidence kept first (T2-4)"
        assert rec["verify"]["ok"] and rec["reason"] == REASON
        assert P.get("Lab", rec["id"])["state"] == "done"

    def test_any_other_question_is_not_answered(self, t2):
        s = t2["session"]
        s.reads["show interfaces GigabitEthernet2"] = COUNTERS_BEFORE
        s.sends["clear counters GigabitEthernet2"] = "Proceed? [yes/no]:"
        rec = self._apply(t2)
        assert rec["state"] == "refused" and "not the measured prompt" in rec["why"], rec
        assert "\n" not in s.sent

    def test_a_short_reason_or_a_moved_plan_sends_nothing(self, t2):
        with pytest.raises(P.Refused, match="3 words or more"):
            self._apply(t2, reason="because")
        with pytest.raises(P.Refused, match="the plan changed"):
            self._apply(t2, hash="0" * 16)
        assert t2["session"].sent == []

    def test_undebug_with_nothing_on_says_it_changed_nothing(self, t2):
        s = t2["session"]
        s.reads["show debugging"] = _cap(OPS, "r2__show_debugging.txt")
        s.sends["undebug all"] = _cap(T2, "r2__undebug_all.txt")
        rec = self._apply(t2, key="undebug-all", arg="")
        assert rec["state"] == "done" and rec["changed_nothing"] is True, rec
        assert s.sent == ["undebug all"], "no prompt, so nothing answered"

    def test_each_read_after_the_send_is_kept_with_what_it_found(self, t2):
        """C3085: an ARP clear's settle reads are each kept, with pass or fail and what they
        found, not only the last one's words."""
        row = "Internet  198.51.100.{n}   1   5254.0000.000{n}  ARPA   GigabitEthernet2\n"
        two, one = row.format(n=1) + row.format(n=2), row.format(n=1)
        s = t2["session"]
        s.reads["show ip arp GigabitEthernet2"] = [two, one, two]
        rec = self._apply(t2, key="clear-arp")
        assert rec["state"] == "done", rec
        kept = rec.get("reads") or []
        assert [k["result"] for k in kept] == ["fail", "pass"], kept
        assert [k["words"] for k in kept] == ["1 of 2 ARP entries back",
                                              "2 of 2 ARP entries back"]
        assert {k["command"] for k in kept} == {"show ip arp GigabitEthernet2"}
        assert P.get("Lab", rec["id"])["reads"] == kept, "kept in the run's record"

    def test_a_device_error_is_a_failure(self, t2):
        s = t2["session"]
        s.reads["show ip arp GigabitEthernet2"] = ""
        s.sends["clear arp-cache interface GigabitEthernet2"] = (
            "% Invalid input detected at '^' marker.\nr3#")
        rec = self._apply(t2, key="clear-arp")
        assert rec["state"] == "failed" and rec["why"].startswith("% Invalid input"), rec


class TestItsEndIsListedUntilOpened:
    """C3082: a privileged command ended with nothing under In progress's "Finished, not opened
    yet" and no way back to its card but History. Its job now names its page (the card on the
    device's page, on its result) and ends in the card's own words and level."""

    def _run(self, t2, key, arg):
        from modules.nsot import capture_job
        got = P.start("Lab", "r3", key, arg, actor="op@example.invalid",
                      confirmed_hash=P.plan("Lab", "r3", key, arg)["hash"], reason=REASON)
        assert capture_job.wait(got["job"], 30), got
        return got

    def _finished(self, got):
        from modules import in_flight
        rows = in_flight.chip(["Lab"], "someone@example.invalid")["finished"]
        return next((f for f in rows if f.get("job") == got["job"]), None)

    def test_a_verified_run_is_listed_green_and_reopens_its_card_on_its_result(self, t2):
        s = t2["session"]
        s.reads["show interfaces GigabitEthernet2"] = [COUNTERS_BEFORE, COUNTERS_AFTER]
        s.sends["clear counters GigabitEthernet2"] = _cap(T2, "r2__clear_counters_Loopback0.txt")
        got = self._run(t2, "clear-counters", "GigabitEthernet2")
        row = self._finished(got)
        assert row is not None, "the run is listed under Finished, not opened yet"
        assert (row["level"], row["words"]) == ("ok", "done, verified"), row
        assert row["href"] == (f"/v2/device/r3?list=Lab&tab=overview&op=privileged"
                               f"&key=clear-counters&arg=GigabitEthernet2&result={got['run']}"
                               f"&job={got['job']}"), \
            "its link is the card's own address on its result, as the confirm's redirect draws"

    def test_a_failed_run_is_listed_red_with_the_device_s_words(self, t2):
        s = t2["session"]
        s.reads["show ip arp GigabitEthernet2"] = ""
        s.sends["clear arp-cache interface GigabitEthernet2"] = (
            "% Invalid input detected at '^' marker.\nr3#")
        row = self._finished(self._run(t2, "clear-arp", "GigabitEthernet2"))
        assert row["level"] == "danger" and row["words"].startswith("failed: % Invalid input"), row

    @pytest.mark.parametrize("state, level", [("done", "ok"), ("unverified", "warn"),
                                              ("refused", "danger"), ("failed", "danger")])
    def test_each_end_reads_as_its_card_says(self, state, level):
        from modules import in_flight
        ended = P.ended({"state": state, "why": "the device asked 'x'"})
        assert ended["state"] == state and in_flight.PAGE_LEVELS[state] == level
        assert ended["words"].startswith(P.ENDED_WORDS[state]), ended


class TestHistoryOpensItsCard:
    """C3177: a Tier 2 run's History row had no Open the card, its card drawn only from its
    job, which Mercury forgets. The row now opens the device's page on the run's record, and
    the page draws the card's own result state from that record, after a restart too."""

    def _ended(self, t2, monkeypatch):
        from modules.nsot import capture_job
        s = t2["session"]
        s.reads["show interfaces GigabitEthernet2"] = [COUNTERS_BEFORE, COUNTERS_AFTER]
        s.sends["clear counters GigabitEthernet2"] = _cap(T2, "r2__clear_counters_Loopback0.txt")
        got = TestItsEndIsListedUntilOpened()._run(t2, "clear-counters", "GigabitEthernet2")
        monkeypatch.setattr(capture_job, "_jobs", {})     # Mercury restarted: no job held
        return got

    def _row(self, t2, run):
        html = t2["client"].get("/v2/device/r3/history?list=Lab").get_data(as_text=True)
        rows = re.findall(r'<details class="hist-row tl-row"[^>]*data-kind="privileged".*?'
                          r'</div>\s*</details>', html, re.S)
        (row,) = [r for r in rows if run in r]
        return row

    def test_a_finished_run_s_row_opens_its_result_card_from_its_record(self, t2, monkeypatch):
        got = self._ended(t2, monkeypatch)
        m = re.search(r'<a class="btn btn-small" href="([^"]+)"[^>]*>Open the card</a>',
                      self._row(t2, got["run"]))
        assert m, "the row opens its card"
        want = f"/v2/device/r3?list=Lab&result={got['run']}"
        assert html_mod.unescape(m.group(1)) == want
        body = html_mod.unescape(t2["client"].get(want).get_data(as_text=True))
        body = body[body.index('id="tab-body"'):]
        assert re.search(r'<section class="op-card op-ok" id="device-op"', body), body[:400]
        title = re.search(r'<h2 id="op-title">(.*?)</h2>', body, re.S).group(1)
        assert "clear counters GigabitEthernet2</span> on r3" in title, "the command it sent"
        assert "Sent, answered" in body and "and verified: cleared" in body
        assert f'"{REASON}"' in body, "the record's reason, as its card draws it"
        assert "started" in body and "while you were elsewhere" in body, "the reopened banner"
        # The card is the record's: no job is held now to draw it from.
        from modules.nsot import capture_job, privileged
        assert capture_job.card_jobs() == []
        assert privileged.get("Lab", got["run"])["state"] == "done"

    def test_a_running_run_or_another_device_s_opens_no_card(self, t2, monkeypatch):
        from modules.nsot import privileged
        got = self._ended(t2, monkeypatch)
        rec = privileged.get("Lab", got["run"])
        running = dict(rec, id="20261109T101500000000Z-" + "b" * 32, state="running",
                       finished_at=None)
        privileged._write("Lab", running)
        assert not re.search(r">Open the card</a>", self._row(t2, running["id"]))
        # The running record on its own device, and the ended one on another device's page.
        for device, run in (("r3", running["id"]), ("r9", got["run"])):
            body = t2["client"].get(f"/v2/device/{device}?list=Lab&result={run}").get_data(
                as_text=True)
            assert 'id="device-op"' not in body[body.index('id="tab-body"'):], (device, run)
        # Reading them wrote nothing: the running record is as it was.
        assert privileged.get("Lab", running["id"]) == running

    @pytest.mark.parametrize("key, command, arg", [
        ("clear-counters", "clear counters GigabitEthernet2", "GigabitEthernet2"),
        ("clear-arp", "clear arp-cache interface Vlan100", "Vlan100"),
        ("clear-logging", "clear logging", ""),
        ("undebug-all", "undebug all", ""),
        # Not its key's shape: no interface is guessed.
        ("clear-counters", "clear arp-cache interface Vlan100", ""),
        ("clear-counters", "clear counters ", ""),
        ("clear-counters", "clear counters Gi0/1 extra", ""),
        ("telemetry-resubscribe", "telemetry ietf subscription 101", ""),
    ])
    def test_a_record_s_interface_is_read_from_the_command_it_sent(self, key, command, arg):
        assert P.arg_of({"key": key, "command": command}) == arg


class TestTheCard:
    def _get(self, t2, url):
        r = t2["client"].get(url)
        return html_mod.unescape(r.get_data(as_text=True))

    def test_the_menu_row_and_the_choose_card(self, t2):
        kept = _touched(t2)
        page = self._get(t2, "/v2/device/r3/actions")
        assert re.search(r'data-op="privileged"[^>]*>Run a privileged command…</a>', page)
        html = self._get(t2, "/v2/device/r3/privileged?list=Lab")
        assert "Run a privileged command on r3" in html
        assert "<option>GigabitEthernet2</option>" in html
        assert "<option>Loopback0</option>" not in html
        assert "Loopback0 carries the address Mercury reaches it on, and is never offered" in html
        assert re.search(r'value="clear-bgp-soft" disabled', html)
        assert _touched(t2) == kept, "the menu and the choose card send and start nothing"

    def test_a_job_that_ends_between_the_card_s_two_reads_is_drawn_done(self, t2, monkeypatch):
        """C642: the card read the run's record, then the job. A job that finished between the
        two drew its run as a result still "running", in red, listening for nothing (twice
        under the gate's parallel shard). The job is read first now: seen ended, the record
        read after it is final. Here the job ends exactly when it is read."""
        from modules.nsot import capture_job, privileged as P2
        ended = {"yes": False}

        def job(job_id):
            ended["yes"] = True
            return {"state": "done", "elapsed_s": 1}

        def record(list_name, run_id):
            return {"id": run_id, "device": "r3", "command": "clear counters GigabitEthernet2",
                    "reason": REASON, "actor": "a@b",
                    "state": "done" if ended["yes"] else "running",
                    "verify": {"words": "cleared"}}
        monkeypatch.setattr(capture_job, "get", job)
        monkeypatch.setattr(P2, "get", record)
        kept = _touched(t2)
        html = self._get(t2, "/v2/device/r3/privileged?list=Lab&key=clear-counters"
                             "&arg=GigabitEthernet2&result=20261010T000000000000Z-" + "0" * 32
                             + "&job=" + "1" * 32)
        assert _touched(t2) == kept, "drawing a result sends, reads and starts nothing"
        assert "done, verified" in html and ">running<" not in html, html[:400]

    def test_preview_then_confirm_then_the_result(self, t2):
        from modules.nsot import capture_job
        s = t2["session"]
        s.reads["show interfaces GigabitEthernet2"] = [COUNTERS_BEFORE, COUNTERS_BEFORE,
                                                       COUNTERS_AFTER]
        s.sends["clear counters GigabitEthernet2"] = _cap(T2, "r2__clear_counters_Loopback0.txt")
        r = t2["client"].post("/v2/device/r3/privileged/preview",
                              data={"list": "Lab", "key": "clear-counters",
                                    "arg": "GigabitEthernet2"}, headers={"HX-Request": "true"})
        html = html_mod.unescape(r.get_data(as_text=True))
        job = re.search(r"job=([0-9a-f]{32})", html)
        run = re.search(r"(?:run=|name=\"run\" value=\")([0-9TZ]+-[0-9a-f]{32})", html).group(1)
        if job:                                   # still reading when the card was drawn
            assert capture_job.wait(job.group(1), 30)
        html = self._get(t2, f"/v2/device/r3/privileged?list=Lab&key=clear-counters"
                             f"&arg=GigabitEthernet2&run={run}")
        assert "403 packets output" in html and P.COUNTERS_PROMPT in html
        assert "Does not apply: cleared counters cannot be put back" in html
        h = re.search(r'name="hash" value="([0-9a-f]{16})"', html).group(1)
        r = t2["client"].post("/v2/device/r3/privileged/confirm", headers={"HX-Request": "true"},
                              data={"list": "Lab", "key": "clear-counters",
                                    "arg": "GigabitEthernet2", "hash": h, "reason": "too short"})
        assert "Refused:" in html_mod.unescape(r.get_data(as_text=True))
        r = t2["client"].post("/v2/device/r3/privileged/confirm", headers={"HX-Request": "true"},
                              data={"list": "Lab", "key": "clear-counters",
                                    "arg": "GigabitEthernet2", "hash": h, "reason": REASON})
        html = html_mod.unescape(r.get_data(as_text=True))
        # The job may finish before the card is drawn (it did once under the gate's parallel
        # browser shard, 2026-10-09): then the card IS the result, drawn done, with no job to
        # follow, as the preview's own step above allows.
        job = re.search(r"job=([0-9a-f]{32})", html)
        if job:
            result = re.search(r"result=([0-9TZ-]+[0-9a-f]{32})", html).group(1)
            assert capture_job.wait(job.group(1), 30)
            html = self._get(t2, f"/v2/device/r3/privileged?list=Lab&key=clear-counters"
                                 f"&arg=GigabitEthernet2&result={result}")
        assert "done, verified" in html and REASON in html, html[:300]
        assert "cleared 5 s ago" in html
        assert "1 read of `show interfaces GigabitEthernet2`: 1 pass" in html, \
            "C3085: the reads after the send, counted on the card"

    def test_history_shows_the_run(self, t2):
        s = t2["session"]
        s.reads["show interfaces GigabitEthernet2"] = [COUNTERS_BEFORE, COUNTERS_AFTER]
        s.sends["clear counters GigabitEthernet2"] = P.COUNTERS_PROMPT
        h = P.plan("Lab", "r3", "clear-counters", "GigabitEthernet2")["hash"]
        P.apply("Lab", "r3", "clear-counters", "GigabitEthernet2", actor="op@example.invalid",
                confirmed_hash=h, reason=REASON)
        from modules.history_sources import privileged
        from modules.nsot import listref
        got = privileged({"ref": listref.resolve("Lab"), "device": "", "limit": 50,
                          "since": None, "members": None})
        (e,) = got["events"]
        assert e["what"] == "Privileged: clear counters GigabitEthernet2"
        assert e["outcome"] == "done, verified" and e["detail"] == REASON


@pytest.mark.parametrize("width", [1366, 390])
@pytest.mark.parametrize("state", ["choose", "confirm", "result"])
def test_the_card_in_a_real_browser_stays_inside_itself(t2, width, state):
    """Boards T2-A to T2-C and T2 phone: every cell ends inside its card; no sideways scroll."""
    from tests import browser
    from tests.test_v2_layout_in_a_browser import CELLS_INSIDE_JS
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    from modules.nsot import reads
    s = t2["session"]
    s.reads["show interfaces GigabitEthernet2"] = [COUNTERS_BEFORE, COUNTERS_BEFORE, COUNTERS_AFTER]
    s.sends["clear counters GigabitEthernet2"] = P.COUNTERS_PROMPT
    query = "op=privileged&list=Lab"
    if state in ("confirm", "result"):
        run = reads.run("Lab", ["r3"], ["show interfaces GigabitEthernet2"], "op@example.invalid",
                        session=s)["id"]
        query += f"&key=clear-counters&arg=GigabitEthernet2&run={run}"
    if state == "result":
        h = P.plan("Lab", "r3", "clear-counters", "GigabitEthernet2")["hash"]
        rec = P.apply("Lab", "r3", "clear-counters", "GigabitEthernet2",
                      actor="op@example.invalid", confirmed_hash=h, reason=REASON)
        query += f"&result={rec['id']}"
    import app as A
    with browser.Served(A.app) as srv, browser.Browser() as b:
        from tests.test_invalidation_map import _wrote_in_a_browser
        kept = _wrote_in_a_browser()
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": width, "height": 1000})
            b.go(srv.url(f"/v2/device/r3?{query}"))
            b.wait_for("return !!window.Alpine && !document.querySelector('.htmx-request')", 15)
            assert b.js("return !!document.getElementById('device-op')")
            got, n = b.js(CELLS_INSIDE_JS)
            assert not got, "\n".join(got)
            wide = b.js("return document.documentElement.scrollWidth - window.innerWidth")
            assert wide <= 1, f"the page scrolls sideways by {wide}px at {width}px"
            assert _wrote_in_a_browser() == kept, 'drawing it in a browser wrote the store or started a job'
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()




class TestAProbesRunIsMercurys:
    """C4520, C4521: a host probe that holds a device and sends configuration has its run in
    this record for the whole hold (`P.probe_run`), with ``config_change``, so
    `heal.attribution`'s rule 4 reads the lines it sends as Mercury's own; before C4521 the
    replace and revert probes held the device and wrote no run, so their lines read as
    changes from outside Mercury once the hold ended."""

    NET, DEV, T0 = "Default", "edge1", 1_765_500_000.0

    @pytest.fixture(autouse=True)
    def _own_list(self, tmp_path, monkeypatch):
        """The network's data folder is the test's own (tests/test_saved_plans.py's `store`)."""
        folder = tmp_path / "lists" / "default"
        folder.mkdir(parents=True)
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(folder))
        monkeypatch.setattr("modules.config.list_data_path", lambda name: str(folder))

    def _run(self, judge, body=lambda rec: None):
        ticks = iter([self.T0, self.T0 + 300])
        with P.probe_run(self.NET, self.DEV, "a-probe", "a probe: one leg", "agent (a test)",
                         "measuring a test", judge, clock=lambda: next(ticks),
                         legs=["one"]) as rec:
            during = P.get(self.NET, rec["id"])
            body(rec)
        return during, P.get(self.NET, rec["id"])

    def _attribute(self, at):
        from modules.heal import attribution as AT

        return AT.attribute(self.NET, self.DEV, at, holder=lambda n, d: None,
                            receipts=lambda n, d: [], rotations=lambda n: {})

    def test_it_is_written_before_the_body_and_ended_by_its_judge(self):
        during, end = self._run(lambda: ("done", ""))
        assert (during["state"], during["finished_at"], during["config_change"]) == \
            ("running", None, True)
        assert (during["started_at"], during["key"], during["legs"]) == \
            (self.T0, "a-probe", ["one"])
        assert (end["state"], end["outcome"], end["finished_at"]) == \
            ("done", "measured", self.T0 + 300)
        got = self._attribute(self.T0 + 120)
        assert got["by"] == "mercury" and got["evidence"]["operation"]["id"] == end["id"], got

    def test_a_refused_run_claims_no_line(self):
        _, end = self._run(lambda: ("refused", "REFUSED: nothing was sent"))
        assert (end["state"], end["outcome"], end["config_change"]) == \
            ("refused", "refused", False)
        assert self._attribute(self.T0 + 120)["by"] != "mercury"

    def test_a_run_not_restored_ends_failed_and_still_claims_its_lines(self):
        _, end = self._run(lambda: ("failed", "the device differs from BEFORE"))
        assert (end["state"], end["outcome"], end["why"]) == \
            ("failed", "not_restored", "the device differs from BEFORE")
        assert self._attribute(self.T0 + 120)["by"] == "mercury"

    def test_a_body_that_raises_ends_failed_naming_only_the_type_and_raises(self):
        def boom(rec):
            raise RuntimeError("a device's answer: secret-ish text")

        seen = {}
        with pytest.raises(RuntimeError):
            self._run(lambda: ("done", ""), body=lambda rec: (seen.update(rec), boom(rec)))
        end = P.get(self.NET, seen["id"])
        assert (end["state"], end["outcome"]) == ("failed", "not_restored"), end
        assert end["why"] == "the run stopped (RuntimeError)", end["why"]


#: Scripts whose device hold enters no `P.probe_run`, each with why its lines need no run of
#: its own there (C4521); every other script holding a device must enter one in that ``with``.
HOLDS_WITHOUT_A_PROBE_RUN = {
    "nmas-persist-native": "saves the startup configuration only, sending no configuration "
                           "line, and records the save as onboarding's native persist",
    "nmas-tier2-probe": "sends exec commands only (clears and reads), configuring nothing",
    "nmas-telemetry-reset-probe": "records its own run (`P.record`) with config_change from "
                                  "before its send, carrying its samples and times",
}


def _holds(source: str) -> list:
    """Each ``with`` in *source* entering `device_ops.hold`: whether the same ``with`` enters
    `privileged.probe_run` after it. Parsed, never matched as text."""
    import ast

    out = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.With):
            items = [ast.unparse(i.context_expr) for i in node.items]
            at = [i for i, x in enumerate(items) if x.startswith("device_ops.hold(")]
            if at:
                out.append(any(x.startswith("privileged.probe_run(") for x in items[at[0] + 1:]))
    return out


class TestEveryHoldingScriptRecordsItsRun:
    def _scripts(self):
        folder = os.path.join(ROOT, "scripts")
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            if text.startswith("#!") and "python" in text.splitlines()[0] or name.endswith(".py"):
                yield name, text

    def test_the_check_finds_a_hold_with_no_run(self):
        """The planted case: a hold alone is found, a hold with a run after it is not."""
        assert _holds("with device_ops.hold(n, d, 'probe', a):\n    send()\n") == [False]
        assert _holds("with device_ops.hold(n, d, 'probe', a), privileged.probe_run(n, d, k, c, "
                      "a, r, j):\n    send()\n") == [True]
        assert _holds("with privileged.probe_run(n, d, k, c, a, r, j), device_ops.hold(n, d, "
                      "'probe', a):\n    send()\n") == [False], "the run must start in the hold"

    def test_every_script_holding_a_device_enters_a_probe_run_or_says_why_not(self):
        found, missing = {}, []
        for name, text in self._scripts():
            got = _holds(text)
            if got:
                found[name] = got
                if not all(got) and name not in HOLDS_WITHOUT_A_PROBE_RUN:
                    missing.append(name)
        assert len(found) >= 6, f"the population shrank: {sorted(found)}"
        # The scripts excused only go down (scripts/nmas-test-weakening-check holds this bound).
        assert len(HOLDS_WITHOUT_A_PROBE_RUN) <= 3, sorted(HOLDS_WITHOUT_A_PROBE_RUN)
        assert not missing, f"holds a device with no run in Mercury's record: {missing}"
        assert set(HOLDS_WITHOUT_A_PROBE_RUN) <= set(found), \
            set(HOLDS_WITHOUT_A_PROBE_RUN) - set(found)
        for name in ("nmas-removal-probe", "nmas-replace-probe", "nmas-revert-probe"):
            assert found.get(name) == [True], (name, found.get(name))
