"""C4570's first piece (C534's section 4, approved by the operator 2026-10-06): a message
classified as known noise opens no incident, so its RATE is kept and said: today's count per
device and interface against the median a day of the 7 days before, and a count more than 3
times the median AND at least 5 more raises one Warning row per device, interface and UTC day.

- **The reader** (`modules/readers/known_noise_rate.py`): one filtered count per classified
  message per UTC day, by device and interface, from the real line as Loki holds it; the past
  days kept, today and the day that was today at the previous read asked again; on a
  classification's own day, its lines before it was made counted once.
- **The judgement:** the two rules at their edges, the platform each device's sysDescr names,
  and the classification's own day never raising its own row.
- **Needs attention:** one row per device, interface and day, naming the counts, the person's
  classification and the lines to read; acknowledged for the day, it is drawn no more.
- **The incident:** a held classification says its rate beside it.
"""
import calendar
import re
import time

import pytest

from tests.test_acknowledge import _ack, _attention, _only, store  # noqa: F401 (the fixture)
from tests.test_known_noise import INTVULN, WHY, TestTheControl, classify, KN
from tests.test_known_noise import world  # noqa: F401  (the fixture)
from tests.test_sdn_connections import networks  # noqa: F401  (the fixture `world` builds on)

#: Noon UTC on a day, and its midnight.
NOW = calendar.timegm((2026, 12, 18, 12, 0, 0))
MIDNIGHT = NOW - NOW % 86400
MN = "LINK-2-INTVULN"
FACTS = ({"s1": {"image": "vios_l2"}, "s2": {"image": "vios_l2"}, "r1": {"image": "c8000v"}},
         "2026-12-18T11:59:00Z", "")


def _day(back: int) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(MIDNIGHT - back * 86400))


def _R():
    import importlib

    return importlib.import_module("modules.readers.known_noise_rate")


class _Loki:
    """Loki's answers by the query's end time: ``{end: {(dev, ifc): n}}``."""

    def __init__(self, by_end):
        self.by_end, self.asked = by_end, []

    def configured(self):
        return True

    def ask(self, path, query, time):                  # noqa: A002 (Loki's parameter)
        self.asked.append((path, query, int(time)))
        return [{"metric": dict({"dev": dev}, **({"ifc": ifc} if ifc else {})),
                 "value": [int(time), str(n)]}
                for (dev, ifc), n in (self.by_end.get(int(time)) or {}).items()]


def _held(at="2026-12-10T08:00:00Z", network="Default", platform="vios_l2", mnemonic=MN):
    return {(network, platform, mnemonic): {"row": f"known-noise:{network}:{platform}:{mnemonic}",
                                            "event": "GigabitEthernet0/2", "kind": "known_noise",
                                            "at": at, "by": "op@example.invalid", "why": WHY}}


def _value(today=None, past=None, before=None, at="2026-12-10T08:00:00Z"):
    """The reader's value: *today* and each past day's ``{dev: {ifc: n}}``."""
    days = {_day(b): v for b, v in (past or {}).items()}
    days[_day(0)] = today or {}
    out = {"configured": True, "today": _day(0), "mnemonics": {MN: days}, "before": {}}
    if before is not None:
        out["before"][f"{MN}@{at}"] = before
    return out


def _records(at="2026-12-10T08:00:00Z"):
    (k, v), = _held(at).items()
    return {(k[1], k[2]): v}


# ── The reader ─────────────────────────────────────────────────────────────────────────────

class TestTheReader:
    def test_the_count_query_reads_the_real_line_s_device_and_interface(self):
        """The query's two regexp stages, run here as Loki's RE2 runs them, read the device and
        the interface from a line as Loki held it (2026-12-18)."""
        from modules import device_logs

        q = _R().count_query(MN, 86400, loki=object())
        assert f'|= "%{MN}:"' in q and f'mn="%{MN}"' in q and "sum by (dev, ifc)" in q
        assert "[86400s]" in q
        fields = re.search(device_logs.LOGQL_FIELDS, INTVULN)
        ifc = re.search(_R().IFACE, INTVULN)
        assert (fields.group("dev"), fields.group("mn"), ifc.group("ifc")) == (
            "s2", f"%{MN}", "GigabitEthernet0/2")

    def test_each_day_is_counted_once_and_today_again(self, monkeypatch):
        monkeypatch.setattr("modules.device_logs.job_matcher", lambda *a, **k: 'job="syslog"')
        loki = _Loki({int(NOW): {("s2", "GigabitEthernet0/2"): 9},
                      int(MIDNIGHT): {("s2", "GigabitEthernet0/2"): 1, ("s1", ""): 2}})
        v = _R().read("Default", loki=loki, clock=lambda: NOW, previous={}, held=_held())
        days = v["mnemonics"][MN]
        assert days[_day(0)] == {"s2": {"GigabitEthernet0/2": 9}}
        assert days[_day(1)] == {"s2": {"GigabitEthernet0/2": 1}, "s1": {"": 2}}
        assert sorted(days) == [_day(b) for b in range(7, -1, -1)], "today and the 7 before"
        assert len(loki.asked) == 8
        # The next read asks today alone; a day past the 7 is dropped.
        old = dict(days, **{_day(9): {"s2": {"GigabitEthernet0/2": 50}}})
        again = _Loki({int(NOW + 300): {("s2", "GigabitEthernet0/2"): 10}})
        v2 = _R().read("Default", loki=again, clock=lambda: NOW + 300,
                       previous=dict(v, mnemonics={MN: old}), held=_held())
        assert [t for _p, _q, t in again.asked] == [int(NOW + 300)]
        assert _day(9) not in v2["mnemonics"][MN]
        assert v2["mnemonics"][MN][_day(0)] == {"s2": {"GigabitEthernet0/2": 10}}

    def test_on_its_own_day_the_lines_before_the_classification_are_counted_once(
            self, monkeypatch):
        monkeypatch.setattr("modules.device_logs.job_matcher", lambda *a, **k: 'job="syslog"')
        at = NOW - 3600
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))
        loki = _Loki({int(at): {("s2", "GigabitEthernet0/2"): 7}})
        v = _R().read("Default", loki=loki, clock=lambda: NOW, previous={}, held=_held(stamp))
        assert v["before"] == {f"{MN}@{stamp}": {"s2": {"GigabitEthernet0/2": 7}}}
        assert (int(at), f"[{int(at - MIDNIGHT)}s]") in {(t, q[q.rindex("["):q.rindex("]") + 1])
                                                         for _p, q, t in loki.asked}

    def test_nothing_classified_asks_nothing(self):
        loki = _Loki({})
        v = _R().read("Default", loki=loki, clock=lambda: NOW, previous={}, held={})
        assert v["mnemonics"] == {} and loki.asked == []


# ── The judgement ──────────────────────────────────────────────────────────────────────────

class TestTheJudgement:
    @pytest.mark.parametrize("past,today,rising", [
        ({}, 5, True),                         # median 0: 5 is more than 0 and 5 more
        ({}, 4, False),                        # not 5 more
        ({b: 2 for b in range(1, 8)}, 7, True),   # 7 > 6 and 7 >= 7
        ({b: 2 for b in range(1, 8)}, 6, False),  # not more than 3 times
        ({b: 10 for b in range(1, 8)}, 30, False),  # 3 times exactly is not more
        ({1: 40, 2: 40, 3: 40}, 6, True),      # the median of 7 days, the missing ones 0
    ])
    def test_more_than_3_times_the_median_and_at_least_5_more(self, past, today, rising):
        ifc = "GigabitEthernet0/2"
        v = _value(today={"s2": {ifc: today}},
                   past={b: {"s2": {ifc: n}} for b, n in past.items()})
        (rate,) = _R().judge(v, _records(), FACTS)["rates"][("vios_l2", MN)]
        assert (rate["today"], rate["rising"]) == (today, rising)

    def test_only_a_device_of_the_classification_s_platform_is_judged(self):
        v = _value(today={"s2": {"GigabitEthernet0/2": 9}, "r1": {"GigabitEthernet2": 9},
                          "s9": {"GigabitEthernet0/1": 9}})
        rates = _R().judge(v, _records(), FACTS)["rates"][("vios_l2", MN)]
        assert [r["device"] for r in rates] == ["s2"], "r1 is a c8000v and s9 names none"

    def test_each_interface_is_its_own(self):
        v = _value(today={"s2": {"GigabitEthernet0/2": 9, "GigabitEthernet0/3": 1}},
                   past={1: {"s2": {"GigabitEthernet0/3": 1}}})
        got = {r["interface"]: r["rising"]
               for r in _R().judge(v, _records(), FACTS)["rates"][("vios_l2", MN)]}
        assert got == {"GigabitEthernet0/2": True, "GigabitEthernet0/3": False}

    def test_on_its_own_day_classifying_never_raises_its_own_row(self):
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 3600))
        v = _value(today={"s2": {"GigabitEthernet0/2": 9}},
                   before={"s2": {"GigabitEthernet0/2": 7}}, at=at)
        (rate,) = _R().judge(v, _records(at), FACTS)["rates"][("vios_l2", MN)]
        assert (rate["today"], rate["rising"], rate["after_classified"]) == (2, False, True)
        v["mnemonics"][MN][_day(0)]["s2"]["GigabitEthernet0/2"] = 12
        (rate,) = _R().judge(v, _records(at), FACTS)["rates"][("vios_l2", MN)]
        assert (rate["today"], rate["rising"]) == (5, True), "five after it is well above 0"


# ── Needs attention ────────────────────────────────────────────────────────────────────────

def _cached(value):
    """The reader's stored value, read just now (an old one is a staleness row of its own)."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return {"state": "ok", "doc": {"last_good": {"value": value, "value_at": now},
                                   "stale_after_seconds": 900}}


class TestNeedsAttention:
    def _source(self, value, monkeypatch, records=None):
        from modules import attention as A

        monkeypatch.setattr(A, "_page_network", lambda: "Default")
        return A.known_noise_rate_source(cached=_cached(value), known=FACTS,
                                         records=_records() if records is None else records)

    def test_one_row_per_device_interface_and_day_naming_both_counts(self, monkeypatch):
        out = self._source(_value(today={"s2": {"GigabitEthernet0/2": 9, "": 1}}), monkeypatch)
        (row,) = out["rows"]
        assert row["what"] == "%LINK-2-INTVULN on s2 GigabitEthernet0/2: 9 today, 7-day median 0"
        assert (row["level"], row["event"], row["acknowledge"]) == ("warning", _day(0), True)
        assert "op@example.invalid" in row["cause"] and WHY in row["cause"]
        href = row["action"]["href"]
        assert href.startswith("/v2/history/query/syslog?") and "d=s2" in href
        assert "mn=%25LINK-2-INTVULN" in href and "range=24h" in href
        assert row["clears_at"] == time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                 time.gmtime(MIDNIGHT + 86400))
        assert "2 device and interface count(s)" in out["checked"]

    def test_none_classified_is_no_row_and_said(self, monkeypatch):
        out = self._source(_value(today={"s2": {"GigabitEthernet0/2": 9}}), monkeypatch,
                           records={})
        assert out["rows"] == [] and "no message is classified" in out["checked"]

    def test_a_steady_rate_is_no_row(self, monkeypatch):
        steady = {b: {"s2": {"GigabitEthernet0/2": 9}} for b in range(1, 8)}
        out = self._source(_value(today={"s2": {"GigabitEthernet0/2": 9}}, past=steady),
                           monkeypatch)
        assert out["rows"] == []

    def test_acknowledged_for_the_day_it_is_drawn_no_more(self, monkeypatch, store):  # noqa: F811
        """Acknowledge…, pressed on the row, records the day as the person's, and the rows
        the page draws leave it out."""
        from modules import acknowledgements as ACK
        from modules import attention as A
        from modules import reader_job

        real = reader_job.read_cached_for
        value = _value(today={"s2": {"GigabitEthernet0/2": 9}})
        monkeypatch.setattr(A, "_page_network", lambda: "Default")
        monkeypatch.setattr("modules.readers.platform_facts.facts", lambda: FACTS)
        monkeypatch.setattr(reader_job, "read_cached_for",
                            lambda name, lst: (_cached(value) if name == "known-noise-rate"
                                               else real(name, lst)))
        classify()
        _only(monkeypatch, "known_noise_rate_source")
        (row,) = _attention()["rows"]
        assert row["source"] == "known_noise_rate"
        why = "a storm on the uplink, known and expected today"
        got = _ack(row["id"], row["event"], why)
        assert got.status_code == 200, got.get_json()
        rec = [r for r in ACK.read()["rows"] if r["row"] == row["id"]]
        assert [(r["event"], r["why"]) for r in rec] == [(_day(0), why)]
        assert _attention()["rows"] == [], "acknowledged for the day, it is drawn no more"


# ── The incident ───────────────────────────────────────────────────────────────────────────

class TestTheIncidentSaysItsRate:
    page = TestTheControl.page
    _iid = staticmethod(TestTheControl._iid)
    _post = TestTheControl._post

    def test_recorded_the_box_says_its_rate_today(self, page, monkeypatch):
        """Record pressed: the box it answers with says the classification's rate beside it,
        from the reader's stored value (the lines before it was made not counted)."""
        from modules import reader_job

        real = reader_job.read_cached_for
        value = _value(today={"s2": {"GigabitEthernet0/2": 9}},
                       past={1: {"s2": {"GigabitEthernet0/2": 1}}})

        def cached(name, lst):
            if name != "known-noise-rate":
                return real(name, lst)
            held = KN().in_force("Default")["records"].get(("vios_l2", MN)) or {}
            value["before"] = {f"{MN}@{held.get('at')}": {}}
            return _cached(value)

        monkeypatch.setattr(reader_job, "read_cached_for", cached)
        monkeypatch.setattr("modules.readers.platform_facts.facts", lambda: FACTS)
        r = self._post(page)
        body = r.get_data(as_text=True)
        assert r.status_code == 200 and "Recorded as known noise by you" in body, body
        assert ("Its rate today (UTC): s2 GigabitEthernet0/2 9 since it was classified, "
                "7-day median 0, <strong class=\"warn-text\">well above</strong>.") in body

    def test_with_no_rate_read_it_says_so(self, page, monkeypatch):
        from modules import reader_job

        real = reader_job.read_cached_for
        monkeypatch.setattr(reader_job, "read_cached_for",
                            lambda name, lst: ({"state": "absent", "doc": None, "why": "never"}
                                               if name == "known-noise-rate"
                                               else real(name, lst)))
        r = self._post(page)
        assert "Its rate is not known: the rate has not been read yet." in r.get_data(
            as_text=True)
