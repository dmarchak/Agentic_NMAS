"""The endpoint history (C1793; modules/endpoint_history.py): "where was this MAC last week?" still
answers, after a move and after a retirement.

- A change is recorded from what the endpoint layer itself computes (`endpoints.locate` over
  parsed MAC tables, never a typed value): placed, moved (with when it was last seen at the old
  place), and left (its device gone from the network); the same place read again is no change.
- The reader's after-store step keeps them per network, once however often it runs, and catches
  up what an interrupted run stored and did not record.
- A controller that could not be read loses no location and records no move (its switches).
- Retention moves a change past it to the data lake, never the row saying where an endpoint is
  now; with no archive nothing moves and why is said.
- History draws them under "Endpoints seen and moved" alone, about both devices of a move.
IPv6: the endpoints carry both families' addresses throughout (the fixture's ND table).
"""
import json
import os

import pytest

from modules import endpoint_history as EH
from modules import endpoints as E
from modules import history_sources as HS
from modules.nsot import listref
from tests.registered_networks import register

NET = "Branch"
MAC, MAC2 = "aa:c1:ab:99:f6:e2", "aa:c1:ab:00:00:02"
DAY = 86400
T0 = 1_790_000_000


def _table(*rows):
    """An IOS MAC table's lines for (vlan, mac, port), read by the pack's own pattern."""
    text = "".join(f"  {v}    {m}    DYNAMIC     {p}\n" for v, m, p in rows)
    got = E.parse("cisco_ios", "mac_table", text)
    assert len(got) == len(rows), text
    return got


def _arp(address="192.0.2.50", mac="aac1.ab99.f6e2"):
    return [{"mac": E.mac_of(mac), "address": address, "interface": "Vlan10"}]


def _nd(address="2001:db8:10::50", mac="aac1.ab99.f6e2"):
    return [{"mac": E.mac_of(mac), "address": address, "interface": "Vlan10"}]


def _locate(reads, previous=None, now=T0, **kw):
    return E.locate(reads, [{"mac": MAC, "address": "192.0.2.50", "hostname": "h1"}], {},
                    previous=(previous or {}).get("endpoints"), now=now, **kw)


def _on(device, port="Gi1/0", mac="aac1.ab99.f6e2", others=("edge1", "edge2")):
    """A read of both switches, the host in *device*'s table."""
    reads = {d: {"mac_table": [], "arp": [], "ipv6_neighbors": []} for d in others}
    reads[device].update(mac_table=_table(("10", mac, port)), arp=_arp(), ipv6_neighbors=_nd())
    return reads


QUIET = {"edge1": {}, "edge2": {}}


@pytest.fixture
def net(monkeypatch, tmp_path):
    """One registered network, its folder empty, its stored endpoints what `store` says."""
    register(monkeypatch, tmp_path, NET)
    monkeypatch.setattr(EH, "_networks", lambda: [NET])
    monkeypatch.setattr(EH, "_SEEN", {})
    monkeypatch.setattr(EH, "_LAST_EXPIRE", {"at": None})
    held = {}
    monkeypatch.setattr(E, "stored", lambda network: dict(
        held.get("value") or {}, state="read" if held.get("value") else "absent", why=""))

    def store(value):
        held["value"] = value
        return value
    store.path = EH._path(NET)
    assert store.path.startswith(str(tmp_path))
    return store


def _rows():
    return EH.changes(EH.read(NET)["rows"])


class TestWhatThePlaceCarries:
    def test_a_first_place_says_since_and_one_read_again_keeps_it(self):
        first = _locate(_on("edge1"))
        (h1,) = E.find(first["endpoints"], "h1")
        assert h1["since"] == h1["last_seen"] and "before" not in h1
        (again,) = E.find(_locate(_on("edge1"), first, T0 + 900)["endpoints"], "h1")
        assert again["since"] == h1["since"] and again["last_seen"] > h1["last_seen"]

    def test_a_move_carries_the_place_before_with_its_last_sighting(self):
        first = _locate(_on("edge1"))
        quiet = _locate(QUIET, first, T0 + 900)
        moved = _locate(_on("edge2", "Gi0/3"), quiet, T0 + 1800)
        (h1,) = E.find(moved["endpoints"], "2001:db8:10::50")
        assert h1["device"] == "edge2" and h1["since"] == HS.iso(T0 + 1800)
        assert h1["before"] == {"device": "edge1", "interface": "GigabitEthernet1/0",
                                "vlan": "10", "since": HS.iso(T0), "last_seen": HS.iso(T0)}

    def test_a_place_whose_device_left_is_dropped_by_name(self):
        first = _locate(_on("edge1"))
        got = _locate({"edge2": {}}, first, T0 + 900)
        assert E.find(got["endpoints"], MAC) == []
        (d,) = got["dropped"]
        assert (d["mac"], d["device"], d["last_seen"], d["hostname"]) == (
            MAC, "edge1", HS.iso(T0), "h1")
        assert _locate(QUIET, first, T0 + 900)["dropped"] == []

    def test_an_unread_controller_s_hosts_keep_their_place(self):
        host = {"mac": MAC2, "device": "of:0000000000000001", "interface": "port 2",
                "addresses": ["2001:db8:10::60"], "last_seen": HS.iso(T0)}
        first = _locate(QUIET, controller=[host])
        unread = _locate(QUIET, first, T0 + 900, controller_unread=True)
        (h,) = E.find(unread["endpoints"], MAC2)
        assert h["device"] == "of:0000000000000001" and unread["dropped"] == []
        gone = _locate(QUIET, first, T0 + 900)
        assert E.find(gone["endpoints"], MAC2) == [] and len(gone["dropped"]) == 1


class TestTheRecord:
    def test_a_host_placed_moved_and_its_switch_retired(self, net):
        """The operator's question, end to end: after the move and after the retirement, where
        the MAC was still answers, each place with when it was first and last seen there."""
        a = net(_locate(_on("edge1")))
        assert EH.after_endpoints_read(lambda: T0) is True
        b = net(_locate(_on("edge1"), a, T0 + DAY))
        assert EH.after_endpoints_read(lambda: T0 + DAY) is False, "the same place: no change"
        c = net(_locate(_on("edge2", "Gi0/3"), b, T0 + 2 * DAY))
        EH.after_endpoints_read(lambda: T0 + 2 * DAY)
        net(_locate({"edge1": {}}, c, T0 + 3 * DAY))
        EH.after_endpoints_read(lambda: T0 + 3 * DAY)
        assert [r["event"] for r in _rows()] == ["placed", "moved", "left"]
        got = EH.stays(EH.read(NET)["rows"], MAC)
        assert [(s["device"], s["interface"], s["since"], s["last_seen"], s["now"])
                for s in got] == [
            ("edge2", "GigabitEthernet0/3", HS.iso(T0 + 2 * DAY), HS.iso(T0 + 2 * DAY), False),
            ("edge1", "GigabitEthernet1/0", HS.iso(T0), HS.iso(T0 + DAY), False)]
        assert _rows()[0]["addresses"] == ["192.0.2.50", "2001:db8:10::50"]

    def test_the_place_held_now_is_marked(self, net):
        net(_locate(_on("edge1")))
        EH.after_endpoints_read(lambda: T0)
        (stay,) = EH.stays(EH.read(NET)["rows"], MAC)
        assert stay["now"] is True and stay["device"] == "edge1"

    def test_a_second_worker_records_nothing_twice(self, net, monkeypatch):
        net(_locate(_on("edge1")))
        EH.after_endpoints_read(lambda: T0)
        monkeypatch.setattr(EH, "_SEEN", {})                  # another process's memory
        assert EH.after_endpoints_read(lambda: T0 + 1) is False
        assert len(_rows()) == 1

    def test_a_run_that_stored_and_never_recorded_is_caught_up(self, net):
        """The move's read stored its value and died; the next read, at the new place already,
        still records the move with the old place's last sighting."""
        a = net(_locate(_on("edge1")))
        EH.after_endpoints_read(lambda: T0)
        b = _locate(_on("edge2", "Gi0/3"), a, T0 + 900)
        net(_locate(_on("edge2", "Gi0/3"), b, T0 + 1800))
        EH.after_endpoints_read(lambda: T0 + 1800)
        moved = _rows()[-1]
        assert moved["event"] == "moved" and moved["at"] == HS.iso(T0 + 900)
        assert moved["was"]["device"] == "edge1" and moved["was"]["last_seen"] == HS.iso(T0)

    def test_an_endpoint_never_placed_is_no_change(self, net):
        reads = {"edge1": {"mac_table": [], "arp": _arp(), "ipv6_neighbors": _nd()}}
        value = net(_locate(reads))
        assert [e["device"] for e in value["endpoints"]] == [""]
        assert EH.after_endpoints_read(lambda: T0) is False and _rows() == []

    def test_an_unreadable_store_adds_nothing_and_says_so(self, net, monkeypatch):
        from modules import records_migrate
        monkeypatch.setattr(records_migrate, "store_rows_kept", lambda *a, **k: {
            "state": "unreadable", "rows": [], "error": "OSError: planted"})
        got = EH.record(NET, _locate(_on("edge1")), now=T0)
        assert got["ok"] is False and "planted" in got["error"]
        assert not os.path.exists(net.path)

    def test_the_reader_runs_it_after_each_store(self, monkeypatch):
        from modules.readers import endpoints as R
        ran = []
        monkeypatch.setattr(EH, "after_endpoints_read", lambda: ran.append(1) or True)
        assert R.READER.after_store() is True and ran == [1]

    def test_the_reader_says_when_a_controller_could_not_be_read(self, net):
        """Wired: the reader tells `locate` so, or one unread controller would record every
        host behind it as gone."""
        from modules.readers import endpoints as R
        was = _locate(QUIET, controller=[{"mac": MAC2, "device": "of:0000000000000001",
                                          "interface": "port 2", "last_seen": HS.iso(T0)}])
        got = R.read(population_fn=lambda: [(NET, {"hostname": "edge1"}, "cisco_ios")],
                     read_fn=lambda row, dialect: {}, clock=lambda: T0 + 9000,
                     leases_fn=lambda n: {"leases": [], "said": ""},
                     ports_fn=lambda n, hosts: {}, interval_fn=lambda n: 15,
                     stored_fn=lambda n: dict(was, state="read", why=""),
                     networks_fn=lambda: [NET],
                     controller_fn=lambda n, at: {"hosts": [], "said": "could not be read"})
        (value,) = got["lists"].values()
        assert [e["device"] for e in E.find(value["endpoints"], MAC2)] == ["of:0000000000000001"]


class TestRetention:
    @pytest.fixture
    def kept(self, net, monkeypatch):
        """h1 placed on day 0, moved on day 10; another host placed on day 0 and never moved."""
        def both(device, port):
            reads = _on(device, port)
            reads["edge1"]["mac_table"] = reads["edge1"]["mac_table"] + _table(
                ("20", "aac1.ab00.0002", "Gi2/0"))
            return reads
        a = net(_locate(both("edge1", "Gi1/0")))
        EH.record(NET, a, now=T0)
        EH.record(NET, net(_locate(both("edge2", "Gi0/3"), a, T0 + 10 * DAY)), now=T0 + 10 * DAY)
        assert [(r["mac"], r["event"]) for r in _rows()] == [
            (MAC2, "placed"), (MAC, "placed"), (MAC, "moved")]
        monkeypatch.setattr(EH, "retention_days", lambda network: 5)
        return net

    def test_a_change_past_it_moves_and_where_an_endpoint_is_now_never_does(self, kept):
        put = {}
        got = EH.expire(NET, now=T0 + 20 * DAY, archive=put.__setitem__)
        assert got["moved"] == 1 and got["kept"] == 0 and got["object"] in put
        (row,) = [json.loads(x) for x in put[got["object"]].decode().splitlines()]
        assert (row["mac"], row["event"]) == (MAC, "placed")
        assert got["object"].startswith(f"endpoint-history/{NET}/")
        assert [(r["mac"], r["event"]) for r in _rows()] == [(MAC2, "placed"), (MAC, "moved")]
        assert EH.expire(NET, now=T0 + 20 * DAY, archive=put.__setitem__)["moved"] == 0
        # The place before the move still answers, from the move's own row.
        assert [s["device"] for s in EH.stays(EH.read(NET)["rows"], MAC)] == ["edge2", "edge1"]

    def test_a_moved_row_is_not_recorded_again(self, kept, monkeypatch):
        EH.expire(NET, now=T0 + 20 * DAY, archive=lambda k, b: None)
        before = len(_rows())
        assert EH.record(NET, E.stored(NET), now=T0 + 20 * DAY)["added"] == 0
        assert len(_rows()) == before

    def test_with_no_archive_nothing_moves_and_why_is_said(self, kept, monkeypatch):
        monkeypatch.setattr("modules.list_settings.value", lambda n, k, d=None: d)
        got = EH.expire(NET, now=T0 + 20 * DAY)
        assert got["moved"] == 0 and got["kept"] == 1
        assert got["why"] == (f"{NET} has no S3/MinIO archive configured, so endpoint changes "
                              "past retention stay here, unmoved")
        assert len(_rows()) == 3

    def test_an_archive_that_refuses_moves_nothing(self, kept):
        def refuse(key, body):
            raise OSError("AccessDenied")
        got = EH.expire(NET, now=T0 + 20 * DAY, archive=refuse)
        assert got["moved"] == 0 and "AccessDenied" in got["why"] and len(_rows()) == 3

    def test_the_retention_is_the_network_s_setting(self, monkeypatch):
        from modules.settings_schema import DEFAULTS
        from modules.settings_scope import SCOPES
        monkeypatch.setattr("modules.list_settings.value", lambda n, k, d=None: {
            (NET, "endpoint_history_retention_days"): 14}.get((n, k), d))
        assert EH.retention_days(NET) == 14 and EH.retention_days("Other") == 90
        assert DEFAULTS[EH.RETENTION_SETTING] == EH.RETENTION_DAYS
        assert SCOPES[EH.RETENTION_SETTING] == ("network", "endpoints")


class TestHistoryDrawsIt:
    @pytest.fixture
    def moved(self, net):
        a = net(_locate(_on("edge1")))
        EH.record(NET, a, now=T0)
        EH.record(NET, net(_locate(_on("edge2", "Gi0/3"), a, T0 + 900)), now=T0 + 900)
        return listref.resolve(NET)

    def test_the_kind_shows_them_and_the_timeline_does_not_until_asked(self, moved):
        members = ["edge1", "edge2"]
        asked = HS.timeline(moved, members=members, kinds=["endpoints"])
        assert [e["what"] for e in asked["events"]] == [
            "h1 moved from edge1 GigabitEthernet1/0 to edge2 GigabitEthernet0/3",
            "h1 seen on edge1 GigabitEthernet1/0"]
        record = dict(asked["events"][0]["record"])
        assert record["MAC"] == MAC and record["Last seen there"] == HS.iso(T0)
        assert "2001:db8:10::50" in record["Addresses"]
        plain = HS.timeline(moved, members=members)
        assert [e for e in plain["events"] if e["kind"] == "endpoint"] == []

    def test_many_moves_never_cut_the_timeline_short(self, moved, monkeypatch):
        """With no kind chosen the record is not read: its newest rows, all left out, would
        make the page say it could not be read back far enough."""
        asked, real = [], HS.SOURCES["endpoint_moves"]
        monkeypatch.setitem(HS.SOURCES, "endpoint_moves",
                            lambda ctx: asked.append(1) or real(ctx))
        HS.timeline(moved, members=["edge1"], limit=1)
        assert asked == []
        got = HS.timeline(moved, members=["edge1"], limit=1, kinds=["endpoints"])
        assert asked and got["more"] and len(got["events"]) == 1

    def test_a_move_is_both_devices(self, moved):
        for device, n in (("edge1", 2), ("edge2", 1)):
            got = HS.timeline(moved, device=device, members=["edge1", "edge2"],
                              kinds=["endpoints"])
            assert len(got["events"]) == n, device

    def test_a_controller_s_switch_is_no_device(self, net):
        host = {"mac": MAC2, "device": "of:0000000000000001", "interface": "port 2",
                "last_seen": HS.iso(T0)}
        EH.record(NET, net(_locate(QUIET, controller=[host])), now=T0)
        got = HS.timeline(listref.resolve(NET), members=["edge1"], kinds=["endpoints"])
        (e,) = got["events"]
        assert e["what"] == f"{MAC2} seen on switch of:…0001 port 2"
        assert e["devices"] == [] and e["devices_words"] == "an SDN controller's switch"

    def test_an_unreadable_record_is_an_error_never_no_moves(self, moved, monkeypatch):
        monkeypatch.setattr(EH, "read", lambda n: {"state": "unreadable", "rows": [],
                                                   "error": "planted"})
        got = HS.timeline(moved, members=["edge1"], kinds=["endpoints"])
        assert got["events"] == [] and any("planted" in x for x in got["errors"])


class TestTheSearchSaysWhereItWas:
    """The top bar's search (`modules/search.py`), over the record `TestTheRecord` keeps."""

    @pytest.fixture
    def asked(self, net):
        """Moved from edge1 to edge2; `search(typed)` and how often it read the record."""
        from modules import search

        a = net(_locate(_on("edge1")))
        EH.record(NET, a, now=T0)
        self.now = net(_locate(_on("edge2", "Gi0/3"), a, T0 + 900))
        EH.record(NET, self.now, now=T0 + 900)
        reads = []

        def typed(text, ends=None, history=None):
            return search.find(NET, text, [{"name": "edge1"}, {"name": "edge2"}],
                               endpoints=dict(ends or self.now, state="read", why=""),
                               history=history or (lambda: reads.append(1) or EH.read(NET)))
        typed.reads = reads
        return typed

    @pytest.mark.parametrize("text", [
        "h1", "192.0.2.50", "2001:db8:10::50", "2001:DB8:10:0::50", "aac1.ab99.f6e2",
        "AA-C1-AB-99-F6-E2"])
    def test_named_whole_it_answers_with_the_place_before(self, asked, text):
        (was,) = asked(text)["earlier"]
        assert was["words"] == "h1 · 192.0.2.50"
        assert was["where"] == (f"edge1 GigabitEthernet1/0 · VLAN 10 · {HS.iso(T0)} to "
                                f"{HS.iso(T0)}")
        assert was["args"] == {"kind": "endpoints", "since": "", "device": "edge1"}

    @pytest.mark.parametrize("text", ["h", "aa:c1:ab", "edge1", "save all"])
    def test_part_of_a_name_never_reads_the_record(self, asked, text):
        assert asked(text)["earlier"] == [] and asked.reads == []
        assert asked("h1")["earlier"] and asked.reads == [1], "control: a whole name does"

    def test_one_whose_switch_was_retired_still_answers_by_its_address(self, asked, net):
        gone = net(_locate({"edge9": {}}, self.now, T0 + 1800))
        EH.record(NET, gone, now=T0 + 1800)
        got = asked("2001:db8:10::50", ends=gone)
        assert got["endpoints"] == [] and got["any"], got
        assert [w["where"].split(" · ")[0] for w in got["earlier"]] == [
            "edge2 GigabitEthernet0/3", "edge1 GigabitEthernet1/0"], "newest first"

    def test_an_unreadable_record_is_said_never_nowhere_before(self, asked):
        got = asked("192.0.2.50", history=lambda: {"state": "unreadable", "rows": [],
                                                   "error": "planted"})
        assert (got["no_earlier"], got["earlier"]) == ("planted", [])
        assert got["endpoints"], "where it is now still answers"
