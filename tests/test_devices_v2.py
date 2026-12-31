"""The v2 Devices list (NSOT_GUI_BRIEF 3.3; step 4), from `modules/device_list`.

On test_profile_apply's lab (r2's REAL config and intent; r6 in its real
shape), with real golden commits whose `Intent-Match:` trailers `save_golden`
computes. The list costs a FIXED number of reads whatever its size (the
brief's scale rule): one bounded `git log` over `golden/`, one over the commits
carrying `Intent-Match:`, and one `git ls-tree` over `host_vars/`, never a read
per device. A device's intent state is its state at its last MEASUREMENT (a Save
All that found it unchanged included), and says which and when.
"""

import os
import re
import time

import pytest

from modules.nsot import intent_match  # its `said` read in the test's body
from tests.overview_held import hold
from tests.test_profile_apply import lab  # noqa: F401 (the fixture)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R2 = {"hostname": "r2", "ip": "203.0.113.12", "device_type": "cisco_xe",
      "platform": "cisco_iosxe", "role": "router"}
R6 = {"hostname": "r6", "ip": "203.0.113.16", "device_type": "cisco_xe",
      "platform": "cisco_iosxe", "role": "router"}


@pytest.fixture
def inv(lab, monkeypatch):
    rows = [dict(R2), dict(R6)]
    monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [dict(r) for r in rows])
    # Lab registered, as an installation's current list is (C1080): the page's network
    # rewriter (routes/page_network) then writes Lab into every request these pages carry, as
    # on a host; unregistered, it wrote nothing. Its folder is the lab's own, to both list
    # folder resolvers (C1280).
    from tests.registered_networks import register
    lists = os.path.dirname(os.path.dirname(lab["repo"]))
    register(monkeypatch, lists, "Lab")
    monkeypatch.setattr("modules.config.LISTS_DIR", lists)
    lab["rows"] = rows
    lab["monkeypatch"] = monkeypatch
    return lab


def _ref():
    from modules.nsot import listref
    return listref.resolve("Lab")


def _capture(host, text):
    """A real capture commit: `save_golden` computes its Intent-Match trailer
    against the intent committed NOW."""
    from modules.nsot.repo import GoldenItem, save_golden
    ip = {"r2": R2["ip"], "r6": R6["ip"]}[host]
    out = save_golden("Lab", [GoldenItem(host, text, ip, platform="cisco_iosxe")],
                      source="capture", actor="t", baseline=False)
    assert out.get("commit"), out


class TestTheTrailerIsRead:
    def test_each_shape_save_golden_writes(self):
        from modules.device_list import _intent_of
        assert _intent_of("r2", "yes (9 of 9)")["state"] == "at_intent"
        assert _intent_of("r2", "no: r2 (+1 -1)") == {"state": "departs", "words": "differs (+1 -1)",
                                                  "why": "1 line in intent not on the device, 1 line on the device not in intent"}
        assert _intent_of("r6", "no: r2 (+1 -1); r6 (-1)")["words"] == "differs (-1)"
        assert _intent_of("r6", "no: r2 (+1 -1)")["state"] == "at_intent"     # not named: matched
        assert _intent_of("r2", "no: r2 (unknown (no committed intent))")["state"] == "unknown"
        # A short word in the row; the reason, whole, on its hover (the operator, 2026-10-02).
        got = _intent_of("r2", "no: r2 (unknown (no committed intent: nothing says what "
                               "this device should be))")
        assert got["words"] == "unknown"
        assert got["why"] == "no committed intent: nothing says what this device should be"
        assert _intent_of("r2", "")["state"] == "unrecorded"
        # A name that is a prefix of another is not that other.
        assert _intent_of("r1", "no: r10 (+1)")["state"] == "at_intent"

    def test_the_literal_read_is_the_pattern_it_replaced(self):
        """C855: `_intent_of` compiled `(?:^no: |; )<host> \\(([^)]*)\\)` for each device it
        was asked about (past `re`'s 512-entry cache, every time). Its literal read answers
        as that pattern did, on trailers built to reach its corners: a host that prefixes
        another or holds a pattern character, a nested or missing parenthesis, a host named
        twice, a `; ` first, a newline."""
        import random

        from modules.device_list import _intent_of

        def pattern(host, trailer):                # the reader before C855, verbatim
            m = re.search(rf"(?:^no: |; ){re.escape(host)} \(([^)]*)\)", trailer)
            return m.group(1) if m else None

        hosts = ["r1", "r10", "r1.x", "a+b", "s(1)", "x)y", "e f"]
        details = ["+1 -1", "-2", "unknown (no committed intent)", "unknown", "", "a\nb",
                   "unknown (cut", "+3"]
        rng, seen = random.Random(855), set()
        for _ in range(4000):
            parts = [f"{rng.choice(hosts)} ({rng.choice(details)})"[:rng.choice((99, 99, 6))]
                     for _ in range(rng.randint(1, 4))]
            trailer = rng.choice(("no: ", "no: ", "; ", "")) + rng.choice(("; ", ";", ", ")
                                                                        ).join(parts)
            for host in hosts:
                want = pattern(host, trailer)
                got = _intent_of(host, trailer)
                seen.add(got["state"])
                if want is None:
                    assert got == {"state": "at_intent", "words": "at intent"}, (host, trailer)
                elif want.startswith("unknown"):
                    why = want[len("unknown"):].strip().lstrip("(").strip()
                    assert got == {"state": "unknown", "words": "unknown",
                                   "why": why or "not established"}, (host, trailer, got)
                else:
                    assert got == {"state": "departs", "words": f"differs ({want})",
                                   "why": intent_match.said(want)}, (
                        host, trailer, got)
        assert seen == {"at_intent", "departs", "unknown"}


def _log(*records):
    """`git log`'s output in `last_measured`'s format: each record (sha, ct, Source,
    Device-Name, Devices, Devices-Measured, Intent-Match, Baseline)."""
    return "".join("\x1f".join(r) + "\x1e\n" for r in records)


class TestOneDevicesMeasurement:
    """C855: the device page asks `last_measured` for ITS device (*only*) and gets exactly
    that device's entry of the whole answer, by the same rule over the same log: every
    trailer shape a save wrote, a host that prefixes another, a host named twice, a name
    with a comma or a space, a device the log never measured."""

    LOG = _log(
        ("a" * 40, "500", "save_all", "", "r2", "r1,r2, r3",
         "no: r2 (+1 -1); r3 (unknown (no committed intent))", ""),
        ("b" * 40, "400", "capture", "r4", "", "", "yes (1 of 1)", "earned 2026-10-01"),
        ("c" * 40, "300", "pipeline", "", "r5, r1 ,r6", "", "no: r6 (-2)", ""),
        ("d" * 40, "200", "save", "", "r7", " , ", "no: r7 (+1)", ""),
        ("e" * 40, "150", "repair", "r10,r1x", "", "r10,r1x,r8,r8", "no: r10 (+3)", ""),
        ("f" * 40, "100", "", "", "", "", "", ""),
        ("1" * 40, "50", "onboarding", "r9", "", "", "", ""))

    def test_one_device_is_its_entry_of_all(self, monkeypatch):
        from modules import device_list

        monkeypatch.setattr("modules.nsot.repo.git", lambda *_a, **_k: (0, self.LOG, ""))
        every, err = device_list.last_measured("/nowhere")
        assert err == "" and set(every) == {"r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8",
                                            "r9", "r10", "r1x"}, every
        assert every["r1"]["sha"] == "aaaaaaa" and every["r6"]["changed"] is True
        assert every["r1"]["changed"] is False and every["r4"]["baseline"] is True
        for host in sorted(every) + ["r11", "r", "", " r1", "r1,r2", "r1 "]:
            got = device_list.last_measured("/nowhere", only=host)
            assert got == (({host: every[host]} if host in every else {}), ""), host

    def test_an_unreadable_log_is_its_error_either_way(self, monkeypatch):
        from modules import device_list

        monkeypatch.setattr("modules.nsot.repo.git", lambda *_a, **_k: (128, "", "bad"))
        assert device_list.last_measured("/nowhere", only="r1") == ({}, "bad")


class TestTheListing:
    def test_a_departing_capture_reads_departs_as_of_its_last_capture(self, inv):
        from modules.device_list import listing
        _capture("r6", inv["r6"].replace("\nend", "\nlogging buffered 8192\nend"))
        # r2: an intent edit (an NTP server) and a capture that carries it, so
        # its newest golden commit records it AT intent (its first golden
        # predates the intent).
        from modules.nsot import hostvars
        from modules.nsot.repo import save_host_vars
        hv = hostvars.read_committed(inv["repo"], "r2")
        hv["ntp_servers"] = list(hv.get("ntp_servers") or []) + ["192.0.2.123"]
        hostvars.write_committed(inv["repo"], hv)
        assert save_host_vars("Lab", ["r2"], actor="t", source="extraction")["ok"]
        _capture("r2", inv["captured"].replace("\nend", "\nntp server 192.0.2.123\nend"))
        d = listing(_ref())
        rows = {r["name"]: r for r in d["rows"]}
        assert rows["r6"]["intent"]["state"] == "departs"
        # The device holds a line its intent lacks: "-1" in the trailer's words.
        assert rows["r6"]["intent"]["words"] == "differs (-1)"
        assert rows["r6"]["measured"]["words"] == "a capture, saved config changed"
        assert rows["r2"]["intent"] == {"state": "at_intent", "words": "at intent"}
        assert rows["r6"]["measured"]["iso"] and rows["r6"]["platform"] == "cisco_iosxe"
        assert d["total"] == 2 and d["counts"]["departs"] == 1 and d["counts"]["at_intent"] == 1

    def test_no_intent_and_no_golden_are_their_own_states(self, inv):
        from modules.device_list import listing
        inv["rows"].append({"hostname": "r9", "ip": "192.0.2.9", "platform": "cisco_ios"})
        rows = {r["name"]: r for r in listing(_ref())["rows"]}
        assert rows["r9"]["intent"]["state"] == "no_intent" and rows["r9"]["measured"] is None

    def test_the_reads_are_fixed_whatever_the_size(self, inv, monkeypatch):
        """The scale rule: five git reads for two devices and for sixty (the golden history,
        the measurements, committed intent, and since C532 what moved intent since each
        measurement and the order to judge it by)."""
        from modules import device_list
        from modules.nsot import repo as R
        real, calls = R.git, []

        def counting(*a, **k):
            calls.append(a[1] if len(a) > 1 else "")
            return real(*a, **k)
        monkeypatch.setattr(R, "git", counting)
        device_list.listing(_ref())
        two = list(calls)
        calls.clear()
        inv["rows"] += [{"hostname": f"x{i}", "ip": f"192.0.2.{i}", "platform": "cisco_ios"}
                        for i in range(60)]
        device_list.listing(_ref())
        assert two == calls == ["log", "log", "ls-tree", "log", "rev-list"], (two, calls)

    def test_an_unreadable_history_is_unknown_never_no_golden(self, inv, monkeypatch):
        from modules import device_list
        from modules.nsot import repo as R
        real = R.git
        monkeypatch.setattr(R, "git", lambda *a, **k: (128, "", "fatal: bad object")
                            if len(a) > 1 and a[1] == "log" else real(*a, **k))
        d = device_list.listing(_ref())
        assert "the saved config history could not be read (fatal: bad object)" in d["error"]
        assert {r["intent"]["state"] for r in d["rows"]} == {"unknown"}

    def test_pending_onboardings_are_rows(self, inv, monkeypatch):
        from modules import device_list
        monkeypatch.setattr("modules.nsot.manifest.pending_devices", lambda repo: [{
            "name": "r7", "mgmt_ip": "", "reserved_address": "203.0.113.17", "state": "in_flight"}])
        rows = {r["name"]: r for r in device_list.listing(_ref())["rows"]}
        assert rows["r7"]["pending"] and rows["r7"]["status"]["words"] == "Pending onboarding"
        assert rows["r7"]["address"] == "awaiting DHCP (203.0.113.17)"

    def test_search_and_filters(self, inv):
        from modules.device_list import listing
        _capture("r6", inv["r6"].replace("\nend", "\nlogging buffered 8192\nend"))
        assert [r["name"] for r in listing(_ref(), q="R6")["rows"]] == ["r6"]
        assert [r["name"] for r in listing(_ref(), q="203.0.113.12")["rows"]] == ["r2"]
        assert [r["name"] for r in listing(_ref(), state="departs")["rows"]] == ["r6"]
        assert listing(_ref(), platform="cisco_ios")["rows"] == []


class TestTheColumnsSort:
    """C704 (NSOT_GUI_BRIEF section 13, 2026-09-29: drag-reorder removed "in favour of sortable
    columns", which were never built): each row carries its place in every column
    (`device_list.rank`), and the table sorts by it as the Fixes list does."""

    def _row(self, name, address, status="ok", intent="at_intent", platform="cisco_ios",
             at=0):
        return {"name": name, "address": address, "platform": platform,
                "status": {"state": status}, "intent": {"state": intent},
                "startup": {"state": "persisted"},
                "measured": {"at": at} if at else None}

    def test_names_sort_naturally_and_addresses_by_value_ipv4_and_ipv6(self):
        from modules import device_list
        rows = [self._row("r10", "192.0.2.10", at=300),
                self._row("r2", "192.0.2.9", status="danger", intent="departs", at=100),
                self._row("s1", "2001:db8::1", platform=""),
                self._row("r1", "2001:db8::", status="unknown", at=200),
                self._row("new", "awaiting DHCP (192.0.2.50)", status="warn",
                          intent="pending")]
        device_list.rank(rows)

        def by(col):
            return [r["name"] for r in sorted(rows, key=lambda r: r["sort"][col])]
        assert by("name") == ["new", "r1", "r2", "r10", "s1"]
        # By value, never as text ("192.0.2.10" < "192.0.2.9" as text); IPv4, then IPv6, then
        # what is not an address.
        assert by("address") == ["r2", "r10", "r1", "s1", "new"]
        assert by("status") == ["r2", "new", "r1", "r10", "s1"]
        assert by("intent") == ["r2", "new", "r1", "r10", "s1"]
        assert by("platform")[-1] == "s1"                 # no platform last
        # Oldest first, newest last (its header starts descending); ties keep the list order.
        assert by("measured") == ["s1", "new", "r2", "r1", "r10"]
        # Every column ranks every row once.
        for col in device_list.SORT_COLUMNS:
            assert sorted(r["sort"][col] for r in rows) == list(range(len(rows))), col
        # The table that draws these places, pressed in a real browser:
        # tests/test_devices_sort_in_a_browser.py.


class TestAPendingRowReadsItsProgress:
    """C1477 (the operator, 2026-10-21, R6's redo): the list said "awaiting DHCP · pending: not
    reached yet" for a ZTP device whose page said "fetched 12 times" and "Answering: ready to
    Verify". A pending row reads the onboarding-progress reader's stored value as the page
    does (its ZTP stage and its probe's answer), ONE read for every pending row, says ZTP for a
    ZTP device and the value's age, and its fragment redraws on `pending`. The stored value is
    made by the reader's own code (`onboarding_progress.read`) with the device's answers at its
    two seams, as tests/test_onboarding_progress.py does."""

    CREATED = "2026-10-21T01:50:00Z"
    VALUE_AT = "2026-10-21T02:14:10Z"
    R7 = {"name": "r7", "address_source": "ztp", "mgmt_ip": "", "mgmt_mac": "52:54:00:00:07:01",
          "reserved_address": "192.0.2.17", "onboarded_at": CREATED, "state": "in_flight"}
    R8 = {"name": "r8", "address_source": "static", "mgmt_ip": "192.0.2.18",
          "onboarded_at": CREATED, "state": "in_flight"}
    FETCHED = ("fetched its config 12 time(s) between 2026-10-21T02:01:13Z and "
               "2026-10-21T02:12:40Z (sha256 0123456789ab); next, Verify must reach it over "
               "SSH with the staged credential")

    def _pending(self, monkeypatch, *rows):
        monkeypatch.setattr("modules.nsot.manifest.pending_devices",
                            lambda repo: [dict(r) for r in rows])

    def _stored(self, monkeypatch, rows, answers=True, stage="fetched_not_reached"):
        """The reader's store holding *rows*' reads; returns the list of reads asked of it."""
        from modules import reader_job
        from modules.readers import onboarding_progress as OP

        def probe(ip):
            return (True, "accepted a TCP connection on port 22 within 2 s") if answers else (
                False, "answered neither ICMP nor TCP 22 within 2 s each")
        value = OP.read(pop=[("Lab", dict(r)) for r in rows], clock=lambda: 1_792_550_050.0,
                        progress=lambda row, list_name="": {"stage": stage,
                                                            "summary": self.FETCHED},
                        probe=probe)
        asked, real = [], reader_job.read_cached

        def cached(name):
            if name != OP.READER_NAME:
                return real(name)
            asked.append(name)
            return {"state": "ok", "doc": {"last_good": {"value": value,
                                                         "value_at": self.VALUE_AT}}}
        monkeypatch.setattr(reader_job, "read_cached", cached)
        return asked

    def _rows(self):
        from modules import device_list
        return {r["name"]: r for r in device_list.listing(_ref())["rows"]}

    def test_a_ztp_device_that_fetched_and_answers_says_so_with_its_age(self, inv, monkeypatch):
        self._pending(monkeypatch, self.R7)
        self._stored(monkeypatch, [self.R7])
        r7 = self._rows()["r7"]
        assert r7["intent"]["words"] == "reachable: ready to Verify", r7["intent"]
        assert "fetched its config 12 time(s)" in r7["intent"]["why"]
        assert "accepted a TCP connection on port 22" in r7["intent"]["why"]
        assert r7["address"] == "awaiting ZTP (192.0.2.17)", "a ZTP device said DHCP"
        assert r7["progress"] == {"at": self.VALUE_AT}

    def test_fetched_and_not_answering_is_its_stage(self, inv, monkeypatch):
        self._pending(monkeypatch, self.R7, self.R8)
        self._stored(monkeypatch, [self.R7, self.R8], answers=False)
        rows = self._rows()
        assert rows["r7"]["intent"]["words"] == "ZTP: fetched its config; not reachable yet"
        assert rows["r8"]["intent"]["words"] == "pending: not reachable yet"
        assert rows["r8"]["address"] == "192.0.2.18"

    def test_a_read_of_an_earlier_device_of_the_name_is_not_its_progress(self, inv,
                                                                         monkeypatch):
        """C1476's class: the stored read was made for an r7 created before this one."""
        self._pending(monkeypatch, self.R7)
        self._stored(monkeypatch, [dict(self.R7, onboarded_at="2026-10-20T15:00:00Z")])
        r7 = self._rows()["r7"]
        assert r7["intent"]["words"] == "pending: not read yet", r7["intent"]
        assert "since its Create" in r7["intent"]["why"]

    def test_no_stored_value_is_said_as_that(self, inv, monkeypatch):
        from modules import reader_job
        self._pending(monkeypatch, self.R7)
        monkeypatch.setattr(reader_job, "read_cached", lambda name: {
            "state": "absent", "doc": None, "why": "the reader has never run"})
        r7 = self._rows()["r7"]
        assert r7["intent"] == {"state": "pending", "words": "pending: not read yet",
                                "why": "the reader has never run"}
        assert r7["progress"] is None

    def test_one_read_for_every_pending_row(self, inv, monkeypatch):
        many = [dict(self.R8, name=f"p{i}", mgmt_ip=f"192.0.2.{100 + i}") for i in range(30)]
        self._pending(monkeypatch, self.R7, *many)
        asked = self._stored(monkeypatch, [self.R7, *many])
        rows = self._rows()
        assert asked == ["onboarding-progress"], asked
        assert sum(r["intent"]["words"] == "reachable: ready to Verify"
                   for r in rows.values()) == 31

    def test_the_fragment_draws_the_words_and_the_values_age(self, inv, monkeypatch):
        self._pending(monkeypatch, self.R7)
        asked = self._stored(monkeypatch, [self.R7])
        from modules.readers import onboarding_progress as OP
        judged = []
        monkeypatch.setattr(OP, "judge", lambda *a, **k: judged.append(a) or {})
        html = inv["client"].get("/v2/devices/table").get_data(as_text=True)
        assert len(asked) == 1 and judged == [], \
            ("one read of the stored progress, the device probed by nobody here", asked, judged)
        assert "reachable: ready to Verify" in html and "awaiting ZTP (192.0.2.17)" in html
        assert f'read <time class="stamp" datetime="{self.VALUE_AT}"' in html
        assert "nmas:pending from:body" in re.search(r'hx-trigger="([^"]*)"', html).group(1)


def _save_all(lab, texts):
    """A real Save All over the given captures, the whole two-device inventory."""
    from modules.nsot.repo import GoldenItem, save_golden
    ip = {"r2": R2["ip"], "r6": R6["ip"]}
    return save_golden("Lab", [GoldenItem(h, t, ip[h], platform="cisco_iosxe")
                               for h, t in texts.items()],
                       source="save_all", actor="t", inventory_size=2)


def _git(repo, *args):
    import subprocess
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True).stdout


class TestTheLastMeasurement:
    """The operator, 2026-10-02: the list read only golden commits, so a Save All
    that found a device UNCHANGED (the best evidence there is) did not count, its
    intent state was its last CHANGE's and its age that change's. A measurement
    is any save that read the device; expected values come from git directly."""

    def _base(self, inv):
        r6 = inv["r6"].replace("\nend", "\nlogging buffered 8192\nend")
        _capture("r6", r6)
        assert "r2.cfg" in _git(inv["repo"], "ls-tree", "--name-only", "HEAD", "golden/")
        return {"r2": inv["captured"], "r6": r6}

    def test_a_save_all_that_changed_nothing_is_the_last_measurement(self, inv):
        from modules.device_list import listing
        texts = self._base(inv)
        golden_sha = _git(inv["repo"], "log", "-1", "--format=%h", "--", "golden/r6.cfg").strip()
        out = _save_all(inv, texts)
        assert out["decision_only"] and out["changed"] == [], out
        decision = out["commit"][:7]
        rows = {r["name"]: r for r in listing(_ref())["rows"]}
        for host in ("r2", "r6"):
            assert rows[host]["measured"]["sha"] == decision, rows[host]
            assert rows[host]["measured"]["words"] == "Save all configs, no change"
            assert rows[host]["measured"]["changed"] is False
        assert rows["r6"]["golden_changed"]["sha"] == golden_sha != decision

    def test_the_intent_state_is_the_measurement_s_not_the_last_change_s(self, inv):
        """r2's golden was captured AT intent; intent then gains an NTP server, and a
        Save All reads r2 unchanged: r2 now departs (+1), which only that Save All
        knows. The old reader drew "at intent" from the older golden commit."""
        from modules.device_list import listing
        from modules.nsot import hostvars
        from modules.nsot.repo import save_host_vars
        texts = self._base(inv)
        _save_all(inv, texts)
        rows = {r["name"]: r for r in listing(_ref())["rows"]}
        assert rows["r2"]["intent"]["state"] == "at_intent"
        hv = hostvars.read_committed(inv["repo"], "r2")
        hv["ntp_servers"] = list(hv.get("ntp_servers") or []) + ["192.0.2.123"]
        hostvars.write_committed(inv["repo"], hv)
        assert save_host_vars("Lab", ["r2"], actor="t", source="extraction")["ok"]
        out = _save_all(inv, texts)
        trailer = _git(inv["repo"], "log", "-1", "--format=%(trailers:key=Intent-Match,valueonly)",
                       out["commit"]).strip()
        assert trailer.startswith("no: r2 (+1"), trailer
        rows = {r["name"]: r for r in listing(_ref())["rows"]}
        assert rows["r2"]["intent"] == {"state": "departs", "words": "differs (+1)",
                                    "why": "1 line in intent not on the device"}
        assert rows["r2"]["measured"]["sha"] == out["commit"][:7]

    def test_a_changing_save_all_names_every_device_it_read(self, inv):
        """r6 changes and r2 does not: `Devices:` names r6, `Devices-Measured:` both, and
        r2's last measurement is that commit with no change."""
        from modules.device_list import listing
        texts = self._base(inv)
        texts["r6"] = texts["r6"].replace("logging buffered 8192", "logging buffered 16384")
        out = _save_all(inv, texts)
        assert [c for c in out["changed"]] and out["unchanged"] == ["r2"], out
        trailers = _git(inv["repo"], "log", "-1", "--format=%(trailers)", out["commit"])
        assert "Devices: r6\n" in trailers and "Devices-Measured: r6,r2\n" in trailers, trailers
        rows = {r["name"]: r for r in listing(_ref())["rows"]}
        assert rows["r2"]["measured"]["sha"] == out["commit"][:7]
        assert rows["r2"]["measured"]["words"].startswith("Save all configs, no change")
        assert rows["r6"]["measured"]["words"].startswith("Save all configs, saved config changed")
        assert rows["r6"]["golden_changed"]["sha"] == out["commit"][:7]

    def test_the_page_draws_last_measured_with_the_golden_change_on_hover(self, inv, monkeypatch):
        texts = self._base(inv)
        out = _save_all(inv, texts)
        calls = _reads_counted(monkeypatch)
        html = inv["client"].get("/v2/devices/table").get_data(as_text=True)
        assert "ssh" not in calls, "drawing it opened a device session"
        # C704: the header is its sort button, its words unchanged.
        assert 'title="Sort by last measured">Last measured</button></th>' in html
        assert "Last capture" not in html
        assert "by Save all configs, no change" in html
        golden_sha = _git(inv["repo"], "log", "-1", "--format=%h", "--", "golden/r6.cfg").strip()
        assert re.search(rf'title="[^"]*saved config last changed [^"]*\({golden_sha}\); measurement '
                         rf'{out["commit"][:7]}"', html), html

    @pytest.mark.usefixtures("reader_stores_in_tmp")
    def test_the_overview_says_when_it_was_last_measured(self, inv, monkeypatch):
        texts = self._base(inv)
        out = _save_all(inv, texts)
        hold(inv["monkeypatch"], _ref(), inv["rows"])     # the Overview as its reader holds it
        calls = _reads_counted(monkeypatch)
        html = inv["client"].get("/v2/device/r2").get_data(as_text=True)
        assert "ssh" not in calls, "drawing it opened a device session"
        assert "<dt>Last measured</dt>" in html and "by Save all configs, no change" in html
        assert f"measurement {out['commit'][:7]}" in html


def _reads_counted(monkeypatch):
    """Every git read of the network's repository, by its command, and every device session
    opened: the Devices list draws from fixed reads, never one per device (the scale rule)."""
    from modules import connection
    from modules.nsot import repo as R
    real, calls = R.git, []

    def counting(*a, **k):
        calls.append(a[1] if len(a) > 1 else "")
        return real(*a, **k)
    monkeypatch.setattr(R, "git", counting)
    monkeypatch.setattr(connection, "open_ssh", lambda *a, **k: calls.append("ssh"))
    return calls


class TestThePage:
    def _get(self, lab, url):
        r = lab["client"].get(url)
        return r, r.get_data(as_text=True)

    def test_the_page_draws_each_row_with_its_link(self, inv, monkeypatch):
        from modules import csp
        calls = _reads_counted(monkeypatch)
        r, html = self._get(inv, "/v2/devices")
        assert calls == ["log", "log", "ls-tree", "log", "rev-list"], calls
        assert r.status_code == 200 and r.headers.get("Content-Security-Policy") == csp.STRICT_POLICY
        assert not re.search(r"\sstyle=|\son[a-z]+=", html)
        for host in ("r2", "r6"):
            assert f'<a href="/v2/device/{host}?list=Lab">{host}</a>' in html
        assert "<h1>Devices <span class=\"muted\">· 2</span>" in html
        assert re.search(r'<a class="nav-item nav-sub active" href="/v2/devices\?list=Lab" '
                         r'aria-current="page">', html)

    def test_a_held_device_s_row_reads_as_its_operation_linked(self, inv, monkeypatch):
        # Board PS (C2274): the row names the operation and its step (the person on hover, by
        # display name: C3838, c4948c2c); it opens the page whose card is the operation's. The
        # other row is as it was.
        from modules.nsot import device_ops as D
        with D.hold("Lab", "r2", "deploy", "ops@example.com"):
            D.note("verify")
            # Drawing the row reads the hold; it neither ends it nor moves its step.
            _r, html = self._get(inv, "/v2/devices/table")
            assert D.holder("Lab", "r2")["progress"]["step"] == "verify"
        assert ('<a class="status-op" href="/v2/device/r2?list=Lab"><span class="badge badge-warn" '
                'title="Deploying, by ops: its card is on r2&#39;s page">'
                'Deploying · step ') in html, html
        assert html.count('class="status-op"') == 1
        _r, html = self._get(inv, "/v2/devices/table")
        assert 'class="status-op"' not in html, "released, the row is as it was"

    def test_a_search_says_how_many_it_shows(self, inv, monkeypatch):
        calls = _reads_counted(monkeypatch)
        _r, html = self._get(inv, "/v2/devices/table?q=r6")
        assert calls == ["log", "log", "ls-tree", "log", "rev-list"], \
            ("a search reads what the whole list reads, then filters", calls)
        assert html.lstrip().startswith('<section class="card devices" id="devices"')
        assert "Showing 1 of 2." in html and "/v2/device/r2" not in html
        _r, html = self._get(inv, "/v2/devices/table?q=nothing")
        assert 'No device of 2 matches "nothing".' in html

    def test_it_redraws_on_keys_v2_relays(self, inv, monkeypatch):
        from modules import invalidation
        calls = _reads_counted(monkeypatch)
        _r, html = self._get(inv, "/v2/devices/table")
        assert "ssh" not in calls, "drawing it opened a device session"
        keys = re.findall(r"nmas:(\w+) from:body", re.search(r'hx-trigger="([^"]*)"', html).group(1))
        src = open(os.path.join(ROOT, "static", "js", "nmas_v2.js"), encoding="utf-8").read()
        # inventory: a drained mark; intent and templates: what an intent state is judged
        # against moved (C532), so the state becomes "intent changed since measured"; pending:
        # a pending onboarding's progress moved (C1477, the onboarding-progress reader);
        # device_holds, device_progress and restarts: a device's planned state moved (board PS,
        # C2274: a hold ended, an operation stepped, a window was declared).
        assert keys == ["reachability", "goldens", "intent", "templates", "inventory", "pending",
                        "device_holds", "device_progress", "restarts"]
        # A batch steps every device: the step redraws the list at most once in 5 s.
        assert "nmas:device_progress from:body throttle:5s" in html
        for k in keys:
            assert k in invalidation.VOCABULARY and f"NMAS.subscribe('{k}'" in src

    def test_the_selection_opens_v2_s_deploy_for_the_ticked_devices(self, inv, monkeypatch):
        """The deploy is the Actions menu's first row (C593, board A), on v2 since 2026-10-10
        (board B): the bar's form sends the ticked devices to Devices › Plan a deploy."""
        calls = _reads_counted(monkeypatch)
        _r, html = self._get(inv, "/v2/devices")
        assert "ssh" not in calls, "drawing it opened a device session"
        form = re.search(r'<form method="get" action="/v2/devices/deploy\?list=Lab" '
                         r'class="dev-form"[^>]*>'
                         r'(.*?)</form>', html, re.S)
        assert form and 'name="device" value="r6"' in form.group(1)
        assert "data-todays-page" not in form.group(0) and "(today's page)" not in form.group(1)
        assert "Plan a deploy for the ticked devices…" in form.group(1)

    def test_the_deploy_page_plans_the_ticked_devices_whole_intent(self, inv, monkeypatch):
        """The batch Apply's page with scope `intent`: the plan's empty scope (the whole
        committed intent), a Devices crumb, and the confirm body carrying `intent`."""
        seen = {}

        def plan(list_name, order, remove=None, authorise=None, scope="x"):
            seen["scope"], seen["order"] = scope, list(order)
            return [{"device": d, "deployable": False, "blocking_reasons": ["planted"],
                     "to_add": [], "removal_warnings": []} for d in order]
        monkeypatch.setattr("routes.deploy.plan_devices", plan)
        from tests import starting_slot  # noqa: PLC0415 (the file collects on its parent)
        r, html = self._get(inv, "/v2/devices/deploy?device=r6&device=r7")
        assert r.status_code == 200, html[:300]
        # C3166: the page plans nothing; its preview region plans once the page has drawn,
        # its address naming the page's network (`Lab`, this fixture's current one, which is
        # one listref knows).
        assert seen == {}
        monkeypatch.setattr("modules.nsot.listref.exists", lambda n: n == "Lab")
        html = starting_slot.drawn(inv["client"], html, starting_slot.APPLY)
        assert seen == {"scope": "", "order": ["r6", "r7"]}
        assert "Deploy committed intent" in html and '<a href="/v2/devices' in html
        assert '<input type="hidden" name="scope" value="intent">' in html

    def test_the_confirm_runs_the_batch_on_the_whole_intent(self, inv, monkeypatch):
        """The confirm body says `intent`; the job is started with the plan's empty scope,
        never the profile's."""
        from modules import deploy_job
        got = {}
        monkeypatch.setattr("modules.nsot.listref.exists", lambda n: True)
        monkeypatch.setattr(deploy_job, "start", lambda *a, **k: got.update(k) or "job1")
        from tests.v2_confirm import post_confirm
        r = post_confirm(inv["client"], "/v2/monitoring/apply/confirm", {
            "list": "Lab", "scope": "intent", "order": ["r6"],
            "confirmations": {"r6": "c"}, "command_hashes": {"r6": "h"}})
        assert r.status_code == 202, r.get_data(as_text=True)
        assert got["scope"] == ""


def _onboard_acts(monkeypatch):
    """Each onboarding act a pending device's page offers (Verify, Abandon, the bootstrap
    credential's mint and stage), recorded: drawing a page starts none of them."""
    from modules.nsot import onboard
    acted = []
    for name in ("verify_device", "abandon_onboarding", "mint_bootstrap_credential",
                 "stage_bootstrap_credential"):
        monkeypatch.setattr(onboard, name, lambda *a, _n=name, **k: acted.append(_n))
    return acted


class TestAPendingDevicesPage:
    """The brief's pending page (3.3): a device onboarded and not yet reached
    is in no inventory by design, so its row's link must not lead to a 404
    (f1863ba drew the row and its link, and the link 404'd)."""

    PENDING = {"identity": "uid:x", "name": "r7", "mgmt_ip": "", "address_source": "dhcp",
               "mgmt_mac": "aa:bb:cc:00:02:47", "reserved_address": "203.0.113.17",
               "onboarded_at": "2026-10-01T09:00:00Z", "age_seconds": 3600,
               "state": "in_flight", "credential_findable": True}

    def _get(self, lab, url):
        r = lab["client"].get(url)
        return r, r.get_data(as_text=True)

    def test_every_rows_link_answers(self, inv, monkeypatch):
        monkeypatch.setattr("modules.nsot.manifest.pending_devices", lambda repo: [dict(self.PENDING)])
        calls = _reads_counted(monkeypatch)
        _r, html = self._get(inv, "/v2/devices/table")
        assert "ssh" not in calls, "drawing it opened a device session"
        links = re.findall(r'<a href="(/v2/device/[^"]+)">', html)
        assert "/v2/device/r7?list=Lab" in links and len(links) == 3
        acted = _onboard_acts(monkeypatch)
        for url in links:
            assert inv["client"].get(url).status_code == 200, url
        assert acted == [], "a row's page started an onboarding act"

    def test_the_pending_page_says_where_it_is_and_what_is_next(self, inv, monkeypatch):
        from modules import csp
        monkeypatch.setattr("modules.nsot.manifest.pending_devices", lambda repo: [dict(self.PENDING)])
        acted = _onboard_acts(monkeypatch)
        r, html = self._get(inv, "/v2/device/r7")
        assert acted == [], "drawing the pending page verified, abandoned or minted"
        assert r.status_code == 200 and r.headers.get("Content-Security-Policy") == csp.STRICT_POLICY
        assert not re.search(r"\sstyle=|\son[a-z]+=", html)
        assert "Pending onboarding: pending" in html
        assert "awaiting DHCP (Kea reservation → 203.0.113.17)" in html
        # Its three actions on v2 (cutover blocker 3), each a form carrying the network.
        for words, route in (("Verify…", "/v2/onboard/r7/verify/preview"),
                             ("Get the bootstrap config…", "/v2/onboard/r7/bootstrap"),
                             ("Abandon…", "/v2/onboard/r7/abandon/preview")):
            assert words in html and f'hx-post="{route}?list=Lab"' in html, words
        assert 'data-todays-page="onboard"' not in html
        assert '<a href="/v2/devices?list=Lab">Devices</a>' in html

    def test_a_credential_that_cannot_be_found_says_re_create(self, inv, monkeypatch):
        row = dict(self.PENDING, credential_findable=False, state="overdue")
        monkeypatch.setattr("modules.nsot.manifest.pending_devices", lambda repo: [row])
        acted = _onboard_acts(monkeypatch)
        _r, html = self._get(inv, "/v2/device/r7")
        assert acted == [], "drawing the pending page started an onboarding act"
        assert "Abandon and re-create it: nothing has reached the device" in html

    def test_a_name_neither_in_the_inventory_nor_pending_is_still_a_404(self, inv, monkeypatch):
        monkeypatch.setattr("modules.nsot.manifest.pending_devices", lambda repo: [dict(self.PENDING)])
        acted = _onboard_acts(monkeypatch)
        assert inv["client"].get("/v2/device/r99").status_code == 404
        assert acted == [], "drawing the pending page started an onboarding act"


NTP = "ntp server 192.0.2.123"


def _ntp_into_intent(lab, host="r2"):
    """A real intent commit: *host*'s committed intent gains the NTP server."""
    from modules.nsot import hostvars
    from modules.nsot.repo import save_host_vars
    hv = hostvars.read_committed(lab["repo"], host)
    hv["ntp_servers"] = list(hv.get("ntp_servers") or []) + ["192.0.2.123"]
    hostvars.write_committed(lab["repo"], hv)
    assert save_host_vars("Lab", [host], actor="t", source="extraction")["ok"]


def _commit_file(lab, rel, text):
    """A real commit of one file through `repo.commit` (its config check included)."""
    from modules.nsot import repo as R
    path = os.path.join(lab["repo"], rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with R.repo_lock(lab["repo"]):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        assert R.git(lab["repo"], "add", "--", rel)[0] == 0
        rc, _sha, err = R.commit(lab["repo"], f"test: {rel}\n\nSource: test\nActor: t\n",
                                 list_name="Lab", paths=[rel], publish_now=False)
    assert rc == 0, err


@pytest.mark.usefixtures("reader_stores_in_tmp")
class TestOneIntentState:
    """C532: the Devices list said s1 "departs (+1)" from its last measurement's trailer while
    s1's page, comparing live, said it matched: an intent commit after the measurement left the
    list drawing a stale departure. ONE function (`device_list.intent_state`) decides a device's
    intent state, and the list's row and the device page are both drawn from it. On a real
    repository; the expected words come from git and from the commits each step made."""

    def _both(self, inv, host="r2"):
        """(the list's row state, the device page's state, the device page's HTML)."""
        from modules import device_page
        from modules.device_list import listing
        row = {r["name"]: r for r in listing(_ref())["rows"]}[host]["intent"]
        dev = next(dict(r) for r in inv["rows"] if r["hostname"] == host)
        page = device_page.records(_ref(), dev)["intent_state"]
        hold(inv["monkeypatch"], _ref(), inv["rows"])     # the Overview as its reader holds it
        html = inv["client"].get(f"/v2/device/{host}").get_data(as_text=True)
        return row, page, html

    def _texts(self, inv):
        return {"r2": inv["captured"].replace("\nend", f"\n{NTP}\nend"), "r6": inv["r6"]}

    def test_a_stale_departure_is_said_by_both_and_a_new_measurement_clears_it(self, inv):
        texts = self._texts(inv)
        # 1. A golden that departs: r2 runs an NTP server its intent lacks.
        _capture("r2", texts["r2"])
        row, page, _html = self._both(inv)
        assert row == page and row["state"] == "departs", (row, page)
        measured = _git(inv["repo"], "log", "-1", "--format=%h %ct", "--", "golden/r2.cfg").split()
        # 2. An intent commit after it: the trailer's departure is no longer known to be true.
        _ntp_into_intent(inv)
        intent = _git(inv["repo"], "log", "-1", "--format=%h", "--", "host_vars/r2.yml").strip()
        row, page, html = self._both(inv)
        assert row == page, (row, page)
        assert row["state"] == "intent_moved" and row["words"] == "intent changed since measured"
        assert row["recorded"]["state"] == "departs"
        assert row["why"].startswith(
            f"its committed intent (host_vars/r2.yml) changed in {intent} at "), row["why"]
        assert f"after its last measurement ({measured[0]}, " in row["why"], row["why"]
        # The device page answers once (C3714, the operator's Part C review: "two contradicting
        # statements never show together"): its Intent state says the live comparison, the
        # Intent check's, and names the Devices list's measured state as the list's.
        # Premise corrected (the UX fork's step 7a, board device-header): the Intent state
        # row became the Config health tile, which says the check's answer now and names
        # the Devices list's measured state as the list's.
        state = html[html.index('data-tile="config"'):]
        state = state[:state.index("</a>")]
        assert "runs its intent" in state and "compared now" in state
        assert "the Devices list shows “intent changed since measured”" in state, state
        assert "its last measurement read" not in state, "no second answer beside the first"
        assert "<strong>Intent</strong>: matches its committed intent" in html
        # The Overview redraws when what decides the state moves.
        trigger = re.search(r'id="overview"[^>]*hx-trigger="([^"]*)"', html, re.S).group(1)
        assert {"goldens", "intent", "templates"} <= set(re.findall(r"nmas:(\w+) from:body",
                                                                    trigger)), trigger
        table = inv["client"].get("/v2/devices/table").get_data(as_text=True)
        assert ">intent changed since measured</span>" in table and ">differs (" not in table
        assert "; that measurement read differs (-1)\"" in table     # what it recorded, on hover
        # 3. A new measurement that matches: both say "at intent".
        out = _save_all(inv, texts)
        assert out.get("commit"), out
        row, page, html = self._both(inv)
        assert row == page == {"state": "at_intent", "words": "at intent"}, (row, page)
        assert "intent changed since measured" not in html

    def test_commits_in_one_second_are_ordered_by_history(self, inv, monkeypatch):
        """An intent edit and the capture after it often share a commit time: their place in
        history decides, never the conservative tie."""
        # One second for all three, and now (C1811: a measurement days old is drawn as old).
        monkeypatch.setenv("GIT_COMMITTER_DATE",
                           time.strftime("%Y-%m-%dT%H:%M:%S+0000", time.gmtime()))
        texts = self._texts(inv)
        _capture("r2", texts["r2"])
        _ntp_into_intent(inv)
        row, page, _html = self._both(inv)
        assert row == page and row["state"] == "intent_moved", (row, page)
        _save_all(inv, texts)
        times = set(_git(inv["repo"], "log", "-3", "--format=%ct").split())
        assert len(times) == 1, times                 # the three commits share one second
        row, page, _html = self._both(inv)
        assert row == page == {"state": "at_intent", "words": "at intent"}, (row, page)

    def test_the_template_library_moves_every_device_and_an_approval_moves_none(self, inv):
        from modules.nsot import templates_repo
        texts = self._texts(inv)
        _ntp_into_intent(inv)
        _save_all(inv, texts)
        before = {h: self._both(inv, h)[0]["state"] for h in ("r2", "r6")}
        assert "intent_moved" not in before.values(), before
        # Approving a template renders nothing differently.
        _commit_file(inv, "templates/.approvals.json", '{"approvals": {}}\n')
        assert {h: self._both(inv, h)[0]["state"] for h in ("r2", "r6")} == before
        # An edit to the library does: every device's recorded state may no longer hold.
        rel = templates_repo.template_for_device(inv["repo"], "r2", "cisco_iosxe")
        body = templates_repo.read_template(inv["repo"], rel)
        _commit_file(inv, f"templates/{rel}", body + "{# C532 #}\n")
        for host in ("r2", "r6"):
            row, page, _html = self._both(inv, host)
            assert row == page and row["state"] == "intent_moved", (host, row, page)
            assert row["why"].startswith("the template library changed in "), row["why"]

    def test_c1065_an_intent_or_a_template_put_back_is_no_move(self, inv):
        """C1065: s1's intent put back, and the template put back to the fingerprint measured,
        yet every device read "intent changed since measured": the newest commit since the
        measurement decided, not what changed. Content decides: an edit and its put-back move
        nothing; the control, an edit left in place, moves every device it reaches."""
        from modules.nsot import templates_repo
        texts = self._texts(inv)
        _ntp_into_intent(inv)
        # The library as a network holds it, committed (the fixture seeds it uncommitted).
        rel = templates_repo.template_for_device(inv["repo"], "r2", "cisco_iosxe")
        with open(os.path.join(inv["repo"], "templates", rel), encoding="utf-8") as fh:
            body = fh.read()                          # the bytes measured, to put back
        _commit_file(inv, f"templates/{rel}", body)
        _save_all(inv, texts)
        before = {h: self._both(inv, h)[0] for h in ("r2", "r6")}
        assert all(v["state"] != "intent_moved" for v in before.values()), before
        with open(os.path.join(inv["repo"], "host_vars", "r2.yml"), encoding="utf-8") as fh:
            intent = fh.read()
        _commit_file(inv, "host_vars/r2.yml", intent + "# C1065\n")
        assert self._both(inv, "r2")[0]["state"] == "intent_moved"
        _commit_file(inv, "host_vars/r2.yml", intent)
        _commit_file(inv, f"templates/{rel}", body + "{# C1065 #}\n")
        _commit_file(inv, f"templates/{rel}", body)
        for host in ("r2", "r6"):
            row, page, _html = self._both(inv, host)
            assert row == page == before[host], (host, row.get("why"), before[host])
        # The control: a change left in place still moves every device.
        _commit_file(inv, f"templates/{rel}", body + "{# C1065 kept #}\n")
        for host in ("r2", "r6"):
            row, page, _html = self._both(inv, host)
            assert row == page and row["state"] == "intent_moved", (host, row, page)

    def test_a_truncated_read_of_intent_commits_says_not_established(self, inv, monkeypatch):
        """A read that returns its whole bound may be truncated: a device measured before its
        oldest commit and not seen in it says so, never "at intent"."""
        from modules import device_list
        texts = self._texts(inv)
        _save_all(inv, texts)
        _ntp_into_intent(inv, "r6")
        _ntp_into_intent(inv, "r2")
        monkeypatch.setattr(device_list, "INTENT_BOUND", 1)
        calls = _reads_counted(monkeypatch)
        r6, page6, _html = self._both(inv, "r6")
        assert "ssh" not in calls, "drawing it opened a device session"
        assert r6 == page6 and r6["state"] == "unknown", r6
        assert "is not established: the read of intent commits reaches back 1 commits" in r6["why"]
        r2, _page, _html = self._both(inv, "r2")
        assert r2["state"] == "intent_moved", r2

    def test_a_drift_run_after_the_measurement_says_changed_since_measured(self, inv):
        """C1811: "at intent" in green after the drift check found the device differs from
        its saved config. A drift run that read the device AFTER its measurement and found it
        changed makes both the row and the device page say "changed since measured", warn,
        with what the run found; a read before the measurement, or an undated entry, says
        nothing (a capture after it took the change in). Read from the two readers the pages
        draw (no control sets a drift run here; the badge's colour from its one table)."""
        from flask import get_template_attribute

        from modules import device_page, drift_check
        from modules.device_list import listing

        def states(host="r2"):
            rows = {r["name"]: r for r in listing(_ref())["rows"]}
            dev = next(dict(r) for r in inv["rows"] if r["hostname"] == host)
            return rows[host]["intent"], device_page.records(_ref(), dev)["intent_state"], rows

        texts = self._texts(inv)
        _save_all(inv, texts)
        recorded, _page, _rows = states()
        assert recorded["state"] in ("at_intent", "departs"), recorded
        at = int(_git(inv["repo"], "log", "-1", "--format=%ct", "--", "golden/r2.cfg").strip())

        def run(entry):
            drift_check._save_state({"last_check_ts": at + 60, "last_result": {
                "drifted_devices": [dict({"hostname": "r2", "changed_lines": 3}, **entry)]}},
                "Lab")

        run({"read_at": at - 60})
        assert states()[0] == recorded
        run({})
        assert states()[0] == recorded
        run({"read_at": at + 60})
        row, page, rows = states()
        assert row == page and row["state"] == "changed_since_measured", (row, page)
        assert row["words"] == "changed since measured" and row["recorded"] == recorded
        assert "found 3 changed lines against its saved config, after its last measurement" \
            in row["why"], row["why"]
        assert rows["r6"]["intent"]["state"] != "changed_since_measured"
        with inv["client"].application.app_context():
            assert get_template_attribute("v2/_macros.html", "INTENT_KIND")[
                "changed_since_measured"] == "warn", "never green over a device that moved"

    def test_an_old_at_intent_is_drawn_old_and_a_clean_drift_read_renews_it(self, inv):
        """C1811's age half (the operator's Walk 3: "at intent" in green, Last measured 34 h
        ago, on 11 devices): an "at intent" whose newest evidence is older than 2.5 times the
        drift check's schedule is "at intent when last read", grey; a drift read after the
        measurement that found the device unchanged is newer evidence and renews it."""
        from flask import get_template_attribute

        from modules import drift_check
        from modules.device_list import listing, stale_after

        def row(now):
            return {r["name"]: r for r in listing(_ref(), now=now)["rows"]}["r2"]["intent"]

        _ntp_into_intent(inv)
        _save_all(inv, self._texts(inv))
        at = int(_git(inv["repo"], "log", "-1", "--format=%ct", "--", "golden/r2.cfg").strip())
        stale = stale_after()
        assert stale == 2.5 * drift_check._get_interval() and stale > 0
        assert row(at + stale - 60) == {"state": "at_intent", "words": "at intent"}
        old = row(at + stale + 60)
        assert old["state"] == "at_intent_old" and old["words"] == "at intent when last read"
        assert old["recorded"]["state"] == "at_intent", old
        assert old["why"].startswith("its newest evidence is its last measurement at "), old
        drift_check._save_state({"last_check_ts": at + stale, "last_result": {
            "drifted_devices": [], "clean_devices": [{"hostname": "r2", "read_at": at + stale}]}},
            "Lab")
        assert row(at + stale + 60)["state"] == "at_intent"
        again = row(at + 2 * stale + 60)
        assert again["state"] == "at_intent_old" and again["why"].startswith(
            "its newest evidence is the drift check's read finding it unchanged at "), again
        with inv["client"].application.app_context():
            assert get_template_attribute("v2/_macros.html", "INTENT_KIND")[
                "at_intent_old"] == "muted", "never green over a read this old"

    def test_c1809_a_later_clean_drift_read_is_the_last_measured_on_the_list_and_the_page(
            self, inv):
        """C1809 (the operator's (a), Walk 3: Last measured moved only with a save, 34 h old
        on 11 devices while the drift check read them every 30 min): a clean drift read after
        the measurement is the device's Last measured, on its row and its page alike, its time
        the read's and its words the drift check's; the verdict's measurement is still named.
        A read before the measurement, or one that found it drifted, moves nothing."""
        from modules import device_page, drift_check
        from modules.device_list import DRIFT_READ_WORDS, listing

        def measured():
            rows = {r["name"]: r for r in listing(_ref())["rows"]}
            dev = next(dict(r) for r in inv["rows"] if r["hostname"] == "r2")
            return rows["r2"]["measured"], device_page.records(_ref(), dev)["measured"]

        def run(result):
            drift_check._save_state({"last_check_ts": at + 120, "last_result": result}, "Lab")

        _save_all(inv, self._texts(inv))
        at = int(_git(inv["repo"], "log", "-1", "--format=%ct", "--", "golden/r2.cfg").strip())
        row, page = measured()
        assert row["at"] == at and not row["drift_read"] and page["iso"] == row["iso"]
        saved = dict(row)
        run({"drifted_devices": [], "clean_devices": [{"hostname": "r2", "read_at": at - 60}]})
        assert measured()[0] == saved, "a read before the measurement says nothing newer"
        run({"drifted_devices": [{"hostname": "r2", "changed_lines": 2, "read_at": at + 90}],
             "clean_devices": []})
        assert measured()[0] == saved, "a drifted read is no measurement of the saved config"
        run({"drifted_devices": [], "clean_devices": [{"hostname": "r2", "read_at": at + 90}]})
        row, page = measured()
        assert (row["at"], row["drift_read"], row["changed"]) == (at + 90, True, False), row
        assert row["words"] == DRIFT_READ_WORDS and row["sha"] == saved["sha"]
        assert (page["iso"], page["words"], page["sha"]) == (row["iso"], row["words"],
                                                             row["sha"])
        others = {r["name"]: r for r in listing(_ref())["rows"]}
        assert not any((r.get("measured") or {}).get("drift_read") for n, r in others.items()
                       if n != "r2"), "only the device read is moved"

    def test_after_orders_by_history_then_by_time(self):
        from modules.device_list import _after
        a = {"commit": "a" * 40, "at": 100}
        b = {"commit": "b" * 40, "at": 100}
        assert _after(a, b, {"a" * 40: 0, "b" * 40: 1}) is True
        assert _after(a, b, {"a" * 40: 1, "b" * 40: 0}) is False
        assert _after(a, b, {"a" * 40: 0}) is True       # b older than the window
        assert _after(a, b, {"b" * 40: 0}) is False      # a older than the window
        assert _after(a, a, {}) is False                 # one commit is not after itself
        assert _after(dict(a, at=99), b, {}) is False
        assert _after(dict(a, at=101), b, {}) is True
        assert _after(a, b, {}) is True                  # a tie nothing orders: said as moved


class TestTheIntentRowBesideADriftedDevice:
    """C2320 (blind session 6's R3, 2026-11-03): r6 held `ip ospf authentication`, a line its
    golden did not, and its Intent row read "matches": the row compares the committed golden
    with intent, never the device. It names the golden it read, and while Since last capture
    says the device has changed since that golden, a match is a warning naming why."""

    MATCH = {"name": "Intent", "state": "ok", "text": "matches its committed intent",
             "on_device": [], "in_intent": [], "commit": "956e515"}

    def test_a_match_names_the_golden_it_read(self):
        from modules.device_page import intent_beside
        got = intent_beside(dict(self.MATCH), {"state": "ok", "text": "unchanged at the last run",
                                               "at": "2026-11-03 01:14:31"})
        assert got["state"] == "ok"
        assert got["text"] == ("matches its committed intent, read in its committed saved config "
                               "(956e515)")

    def test_a_match_while_the_device_has_changed_is_a_warning_naming_why(self):
        from modules.device_page import intent_beside
        drift = {"name": "Since last capture", "state": "warn", "open": True,
                 "at": "2026-11-03 00:43:42",
                 "text": "changed: differs from its saved config by 11 line(s)"}
        got = intent_beside(dict(self.MATCH), drift)
        assert got["state"] == "warn", got
        assert "but the device has changed since that saved config (changed: differs from its saved config "\
               "by 11 line(s), at the drift check of 2026-11-03 00:43:42)" in got["text"]
        assert got["text"].endswith("so whether the device itself matches is not known until "
                                    "the drift check reads it again")

    def test_a_departure_or_an_unknown_is_unchanged(self):
        from modules.device_page import intent_beside
        drift = {"state": "warn", "open": True, "text": "changed", "at": "x"}
        for row in ({"name": "Intent", "state": "warn", "text": "departs from its committed "
                     "intent: 1 line(s)"}, {"name": "Intent", "state": "unknown",
                                            "text": "no committed golden"}):
            assert intent_beside(dict(row), drift) == row


class TestADepartureIsANeedsAttentionRow:
    """C1822: a capture that took in a change from outside Mercury leaves the device departing
    from its intent while the drift check, comparing with that saved config, finds nothing;
    only the device page said it. The intent-departs reader judges each device by the Devices
    list's own intent state, and Needs attention raises a row for each departing one from the
    reader's stored value, saying nothing twice: a device on an open self-healing incident is
    that incident's row, and a state the measurement no longer vouches for is none. On the real
    repository; the expected words come from git."""

    @pytest.fixture
    def judged(self, inv, monkeypatch):
        """``judge()``: the reader's judgement of Lab now, with *drift* as its last drift run
        and *incidents* as its self-healing incidents."""
        from modules.heal import incidents as INC
        # Lab registered as a network is (its slug the one its folder already has), so its one
        # id answers (C1903) and a person reads its display name.
        monkeypatch.setattr("modules.device._load_device_lists_config",
                            lambda: {"lists": {"Lab": "lab"}})
        world = {"drift": {}, "incidents": []}
        monkeypatch.setattr("modules.device_page._drift_last", lambda ref: world["drift"])
        monkeypatch.setattr(INC, "read", lambda name, **kw: {"incidents": world["incidents"]})

        def judge(drift=None, incidents=None):
            world["drift"], world["incidents"] = drift or {}, incidents or []
            # Imported in the body's call, so before the reader it is red, never a setup error.
            from modules.readers import intent_departs
            # Keyed by the network's id (C1903), as every per-network reader value is.
            return intent_departs.read(lists=["Lab"])["lists"]["lab"]
        return judge

    @staticmethod
    def _source(net):
        from modules import attention
        return attention.intent_departs_source(
            cached={"state": "ok", "doc": {"stale_after_seconds": 750, "last_good": {
                "value_at": "2026-12-14T16:00:00Z", "value": {"lists": {"lab": net}}}}},
            presence=lambda name: {"state": "some"})

    def test_a_departing_capture_is_one_row_naming_its_measurement_and_two_answers(
            self, inv, judged):
        _capture("r6", inv["r6"].replace("\nend", "\nlogging buffered 8192\nend"))
        sha, at = _git(inv["repo"], "log", "-1", "--format=%h %ct", "--",
                       "golden/r6.cfg").split()
        when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(at)))
        net = judged()
        assert [d["device"] for d in net["departing"]] == ["r6"], net
        assert (net["departing"][0]["at"], net["departing"][0]["sha"]) == (when, sha)
        got = self._source(net)
        assert got["state"] == "read", got
        r = got["rows"][0]
        assert [x["devices"] for x in got["rows"]] == [["r6"]]
        assert (r["source"], r["kind"], r["level"]) == ("intent", "departs", "warning")
        assert r["what"] == "r6 departs from its intent" and r["since"] == when
        assert f"(a capture, at {when}, {sha}) read its saved config" in r["cause"], r
        # The one line the capture took in, said as the Devices list says it on hover.
        assert ("differing from its committed intent: 1 line on the device not in intent. "
                in r["cause"]), r["cause"]
        assert r["action"]["open"] == "drift_back" and r["action"]["device"] == "r6"
        assert "Put it back to intent, or keep it" in r["action"]["label"]
        assert got["checked"].startswith(
            f"{net['with_intent']} device{'' if net['with_intent'] == 1 else 's'} with intent in 1 "
            "network against their newest "
            "measurement: 1 departing"), got["checked"]

    def test_an_open_incident_on_the_device_is_its_row_and_a_closed_one_is_not(
            self, inv, judged):
        _capture("r6", inv["r6"].replace("\nend", "\nlogging buffered 8192\nend"))
        net = judged(incidents=[{"device": "r6", "state": "standing"}])
        assert net["departing"] == [] and net["on_incident"] == ["r6"], net
        got = self._source(net)
        assert got["rows"] == []
        assert ": 0 departing, and 1 more on a self-healing incident's row" in got["checked"]
        net = judged(incidents=[{"device": "r6", "state": "fixed"}])
        assert [d["device"] for d in net["departing"]] == ["r6"]

    def test_a_device_the_drift_check_read_changed_since_is_the_drift_row_s(
            self, inv, judged):
        _capture("r6", inv["r6"].replace("\nend", "\nlogging buffered 8192\nend"))
        at = int(_git(inv["repo"], "log", "-1", "--format=%ct", "--", "golden/r6.cfg"))
        before = {"drifted_devices": [{"hostname": "r6", "read_at": at - 60,
                                       "changed_lines": 2}]}
        assert len(judged(drift=before)["departing"]) == 1, \
            "a read before the measurement says nothing"
        after = {"drifted_devices": [{"hostname": "r6", "read_at": at + 60,
                                      "changed_lines": 2}]}
        assert judged(drift=after)["departing"] == []

    def test_an_intent_commit_after_the_measurement_is_no_row(self, inv, judged):
        _capture("r2", inv["captured"].replace("\nend", f"\n{NTP}\nend"))
        assert [d["device"] for d in judged()["departing"]] == ["r2"]
        _ntp_into_intent(inv)
        assert judged()["departing"] == []

    def test_an_unreadable_history_is_the_network_s_row_never_no_rows(self, inv, judged,
                                                                      monkeypatch):
        monkeypatch.setattr("modules.device_list._with_intent",
                            lambda repo, only=None: (set(), "ls-tree failed"))
        net = judged()
        assert net == {"error": "RuntimeError: ls-tree failed"}, net
        got = self._source(net)
        assert got["state"] == "unreadable", got
        assert got["rows"][0]["cause"].startswith(
            "no network's devices could be judged: Lab (RuntimeError: ls-tree failed). "), got

    def test_an_unread_drift_record_is_said_beside_the_rows(self, inv, judged):
        _capture("r6", inv["r6"].replace("\nend", "\nlogging buffered 8192\nend"))
        net = judged(drift={"_error": "the drift record could not be read (OSError)"})
        assert [d["device"] for d in net["departing"]] == ["r6"]
        got = self._source(net)
        assert ("; Lab's its last drift run could not be read" not in got["checked"]
                and "; Lab's last drift run could not be read (the drift record could not be "
                    "read (OSError)), so a departure may be said beside its row"
                in got["checked"]), got["checked"]


class TestSettingsNothingHasSentAreARow:
    """C2283: a change across many devices that stopped leaves the devices after the failure
    holding approved settings in intent and sent nothing, and only its own card said so, for
    half an hour. The reader compares each device whose intent moved after it was last saved, an
    hour after the move, and Needs attention raises one row a network, its action a deploy of
    exactly those devices. On the real repository and the real comparison."""

    judged = TestADepartureIsANeedsAttentionRow.judged
    _source = staticmethod(TestADepartureIsANeedsAttentionRow._source)

    @pytest.fixture(autouse=True)
    def due(self, monkeypatch):
        from modules.readers import intent_departs as D
        monkeypatch.setattr(D, "_compared", {}, raising=False)
        monkeypatch.setattr(D, "_unmade", set(), raising=False)
        monkeypatch.setattr(D, "UNSENT_AFTER_S", -1, raising=False)
        return D

    def test_intent_nothing_sent_is_one_row_whose_action_is_its_deploy(self, inv, judged):
        _ntp_into_intent(inv)
        net = judged()
        assert [(d["device"], d["lines"]) for d in net["unsent"]] == [("r2", 1)], net
        got = self._source(net)
        (r,) = got["rows"]
        assert (r["source"], r["kind"], r["level"], r["devices"]) == \
            ("intent", "unsent", "warning", ["r2"])
        assert r["what"] == "r2 holds settings in intent that nothing has sent"
        assert "r2: 1 line in intent not on the device, changed at 20" in r["cause"]
        assert r["action"]["href"] == "/v2/devices/deploy?list=Lab&device=r2"
        assert ", 1 holding settings nothing has sent" in got["checked"], got["checked"]

    def test_it_goes_when_the_device_is_saved_with_them_or_the_intent_goes_back(
            self, inv, judged):
        _ntp_into_intent(inv)
        assert judged()["unsent"]
        _capture("r2", inv["captured"].replace("\nend", f"\n{NTP}\nend"))
        assert judged()["unsent"] == []

    def test_an_edit_made_this_hour_is_not_said_yet(self, inv, judged, due, monkeypatch):
        monkeypatch.setattr(due, "UNSENT_AFTER_S", 3600)
        _ntp_into_intent(inv)
        net = judged()
        assert (net["unsent"], net["uncompared"]) == ([], 0)

    def test_the_comparison_is_made_once_until_something_moves(self, inv, judged, monkeypatch):
        from modules import device_page
        _ntp_into_intent(inv)
        real, asked = device_page._intent_check, []
        monkeypatch.setattr(device_page, "_intent_check",
                            lambda ref, dev: asked.append(dev["hostname"]) or real(ref, dev))
        assert judged()["unsent"] == judged()["unsent"] != []
        # r6's intent was committed after its saved config too, and has nothing to send.
        assert asked == ["r2", "r6"], "the second cycle reads what the first compared"

    def test_past_its_bound_a_cycle_counts_the_rest_never_none(self, inv, judged, due,
                                                               monkeypatch):
        monkeypatch.setattr(due, "UNSENT_PER_CYCLE", 0)
        _ntp_into_intent(inv)
        net = judged()
        assert (net["unsent"], net["uncompared"]) == ([], 2)
        assert "2 whose intent changed since not compared (not yet" in \
            self._source(net)["checked"]

    def test_a_comparison_that_could_not_be_made_is_counted_never_at_intent(
            self, inv, judged, monkeypatch):
        from modules import device_page
        _ntp_into_intent(inv)
        monkeypatch.setattr(device_page, "_intent_check",
                            lambda ref, dev: ({}, {"state": "unknown", "why": "no template"}))
        assert (judged()["unsent"], judged()["uncompared"]) == ([], 2)

    def test_one_that_cannot_be_compared_never_keeps_the_others_waiting(
            self, inv, judged, due, monkeypatch):
        """r2, first by name, cannot be compared and the cycle's bound is one: r6 is next."""
        from modules import device_page
        _ntp_into_intent(inv)
        monkeypatch.setattr(due, "UNSENT_PER_CYCLE", 1)
        monkeypatch.setattr(device_page, "_intent_check", lambda ref, dev: (
            {}, {"state": "unknown"} if dev["hostname"] == "r2" else
            {"state": "differs", "adds": 3}))
        assert judged()["unsent"] == []
        assert [(d["device"], d["lines"]) for d in judged()["unsent"]] == [("r6", 3)]

    def test_lines_only_the_device_has_are_not_a_deploy_s_to_send(self, inv, judged,
                                                                  monkeypatch):
        from modules import device_page
        _ntp_into_intent(inv)
        monkeypatch.setattr(device_page, "_intent_check",
                            lambda ref, dev: ({}, {"state": "differs", "adds": 0, "removes": 2}))
        assert (judged()["unsent"], judged()["uncompared"]) == ([], 0)

    def test_many_devices_are_one_row_the_first_named_and_linked(self):
        net = {"with_intent": 300, "departing": [], "on_incident": [], "uncompared": 0,
               "unsent": [{"device": f"edge{n:03}", "since": "2026-12-20T00:00:00Z", "lines": 2}
                          for n in range(300)]}
        (r,) = self._source(net)["rows"]
        assert r["what"] == "300 devices hold settings in intent that nothing has sent"
        assert "; and 292 more. " in r["cause"] and "edge008" not in r["cause"]
        assert r["action"]["href"].count("device=") == 100
        assert "(the first 100)" in r["action"]["label"]


class TestTheReadsAreHeldAtOneHead:
    """C4643: on the NMAS host the five git reads were 0.33 of a warm Devices page's 0.36 s,
    every request, though each reads only committed history. They are held while the
    network's HEAD is unchanged (one `git rev-parse`), and read again once a commit lands."""

    @pytest.fixture
    def held(self, inv, monkeypatch):
        from modules import attention_store, device_list
        from modules.nsot import repo as R
        monkeypatch.setattr(attention_store, "COMPUTE_ON_READ", False)
        getattr(device_list, "_HELD_READS", {}).clear()
        real, calls = R.git, []

        def counting(*a, **k):
            calls.append(a[1] if len(a) > 1 else "")
            return real(*a, **k)
        monkeypatch.setattr(R, "git", counting)
        inv["calls"] = calls
        yield inv
        getattr(device_list, "_HELD_READS", {}).clear()

    def test_a_second_listing_at_one_head_reads_nothing_again(self, held):
        from modules import device_list
        first = device_list.listing(_ref())
        assert held["calls"] == ["log", "log", "ls-tree", "log", "rev-list"], held["calls"]
        held["calls"].clear()
        again = device_list.listing(_ref())
        assert held["calls"] == []
        assert again["rows"] == first["rows"]

    def test_a_commit_moves_the_head_and_the_list_reads_it(self, held):
        from modules import device_list
        before = {r["name"]: r for r in device_list.listing(_ref())["rows"]}
        r6 = held["r6"].replace("\nend", "\nlogging buffered 8192\nend")
        _capture("r6", r6)
        sha = _git(held["repo"], "log", "-1", "--format=%h", "--", "golden/r6.cfg").strip()
        held["calls"].clear()
        rows = {r["name"]: r for r in device_list.listing(_ref())["rows"]}
        assert held["calls"] == ["log", "log", "ls-tree", "log", "rev-list"], held["calls"]
        assert rows["r6"]["measured"]["sha"] == sha
        assert (before["r6"]["measured"] or {}).get("sha") != sha

    def test_an_answer_with_an_error_is_read_again(self, held, monkeypatch):
        from modules import device_list
        from modules.nsot import repo as R
        counting, broken = R.git, [True]
        monkeypatch.setattr(R, "git", lambda *a, **k: (128, "", "fatal: bad object")
                            if broken[0] and len(a) > 1 and a[1] == "log"
                            else counting(*a, **k))
        assert "could not be read (fatal: bad object)" in device_list.listing(_ref())["error"]
        broken[0] = False
        assert not device_list.listing(_ref())["error"]

    def test_each_caller_gets_its_own_copy(self, held):
        from modules import device_list
        repo = _ref().repo_dir
        first = device_list.held_reads(repo)
        assert first["history"]
        first["history"].clear()
        first["measured"].clear()
        again = device_list.held_reads(repo)
        assert again["history"] and again["measured"]
        again["history"].clear()
        assert device_list.held_reads(repo)["history"]

    def test_a_head_that_cannot_be_read_holds_nothing(self, held, monkeypatch):
        from modules import device_list
        from modules.nsot import repo as R
        monkeypatch.setattr(R, "head", lambda repo: "")
        device_list.listing(_ref())
        held["calls"].clear()
        device_list.listing(_ref())
        assert held["calls"] == ["log", "log", "ls-tree", "log", "rev-list"], held["calls"]

    def test_a_test_session_reads_every_time(self, held, monkeypatch):
        from modules import attention_store, device_list
        monkeypatch.setattr(attention_store, "COMPUTE_ON_READ", True)
        device_list.listing(_ref())
        held["calls"].clear()
        device_list.listing(_ref())
        assert held["calls"] == ["log", "log", "ls-tree", "log", "rev-list"], held["calls"]


# C1880: an empty NetBox inventory not read yet is unread, never an empty network; the
# background refresh's first read announces `inventory`, so the list draws without a reload.

def _empty_netbox(inv):
    mp = inv["monkeypatch"]
    del inv["rows"][:]
    mp.setattr("modules.inventory.source_config.is_netbox_sourced", lambda name: name == "Lab")
    import modules.inventory as I
    mp.setattr(I, "_memory", {})
    # No background refresh lands under the test (it would reach no NetBox and record a failure).
    mp.setattr(I, "refresh_async", lambda name: None)
    return mp, I


def test_c1880_an_inventory_not_read_yet_is_said_and_never_drawn_as_no_devices(inv):
    mp, I = _empty_netbox(inv)
    html = inv["client"].get("/v2/devices/table").get_data(as_text=True)
    assert ("Lab's devices are not drawn: its NetBox inventory has not been read yet. The "
            "list draws here when NetBox's inventory is read.") in html
    assert "has no devices yet" not in html
    from modules import device_list
    assert device_list.listing(_ref())["unread"] == "its NetBox inventory has not been read yet"
    assert I.read_state("Lab") == {"never_loaded": True, "error": ""}
    # Read and empty (the persisted last good inventory holds none): an empty network.
    mp.setattr(I, "last_good", lambda name: {"fetched_at": 1, "devices": [], "skipped": {}})
    html = inv["client"].get("/v2/devices/table").get_data(as_text=True)
    assert "Lab has no devices yet" in html and "are not drawn" not in html
    assert device_list.listing(_ref())["unread"] == ""


def test_c1880_a_failed_first_read_says_why(inv):
    _mp, I = _empty_netbox(inv)
    I._memory["Lab"] = {"devices": [], "error": "NetBox answered 503", "fetched_at": 0}
    html = inv["client"].get("/v2/devices/table").get_data(as_text=True)
    assert "its NetBox inventory&#39;s last read failed: NetBox answered 503" in html
    assert "has no devices yet" not in html
    assert I.read_state("Lab") == {"never_loaded": False, "error": "NetBox answered 503"}


def test_c1880_a_local_list_with_no_devices_is_an_empty_network(inv):
    del inv["rows"][:]
    html = inv["client"].get("/v2/devices/table").get_data(as_text=True)
    assert "Lab has no devices yet" in html and "are not drawn" not in html
    from modules import device_list
    got = device_list.listing(_ref())
    assert (got["total"], got["unread"]) == (0, ""), "a local list is never unread"


def test_c1880_the_refresh_announces_a_first_read_and_moved_devices_only(monkeypatch):
    import modules.inventory as I
    said = []
    monkeypatch.setattr("modules.invalidation.announce",
                        lambda keys, by, ok=True: said.append((list(keys), by)))
    one = {"devices": [{"hostname": "a", "ip": "192.0.2.1"}]}
    assert I._announce_if_moved("N", None, one) is True, "the first read landed"
    assert I._announce_if_moved("N", one, {"devices": [dict(one["devices"][0])]}) is False
    assert I._announce_if_moved("N", one, {"devices": [{"hostname": "a", "ip": "2001:db8::1"}]})
    assert I._announce_if_moved("N", one, None) is False, "nothing read: nothing to draw"
    assert said == [(["inventory"], "inventory-refresh")] * 2


def test_c1880_a_background_refresh_announces_when_it_lands(monkeypatch):
    import threading
    import modules.inventory as I
    monkeypatch.setattr(I, "_memory", {})
    monkeypatch.setattr(I, "_refreshing", set())
    said = []
    monkeypatch.setattr("modules.invalidation.announce",
                        lambda keys, by, ok=True: said.append((list(keys), by)))

    def refresh(name):
        I._memory[name] = {"devices": [{"hostname": "a", "ip": "192.0.2.1"}]}
        return {"ok": True}
    monkeypatch.setattr(I, "refresh_list", refresh)
    I.refresh_async("N")
    for t in threading.enumerate():
        if t.name == "inventory-refresh-N":
            t.join(10)
    assert said == [(["inventory"], "inventory-refresh")]
