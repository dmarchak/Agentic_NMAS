"""C2982: a controller host's clock against Mercury's, read from the time its own answers carry,
drawn on SDN › Controllers and one Needs attention row while the two differ.

The captured answers keep no `Date` header, so each is answered here with one, in the shape the
lab's Ryu sends (RFC 9110's, read 2026-12-20)."""

import email.utils
import re

import pytest

from modules import attention as A
from modules import sdn_page as P
from modules.sdn import host_clock as H
from modules.sdn.drivers.base import Connection
from modules.sdn.drivers.ryu import RyuDriver
from tests.sdn_fakes import Response, Session
from tests.test_sdn_v2 import (T0, Captured, get, lab, networks, store_read,  # noqa: F401
                               value, words)

#: The controller's boot of 2026-11-10: its hardware clock was years behind.
YEARS = -(7 * 365 * 86400)


def date(epoch: float) -> str:
    return email.utils.formatdate(int(epoch), usegmt=True)


class TestWhatAnAnswerProves:
    @pytest.mark.parametrize("said,asked,answered,off", [
        (T0, T0 + 0.4, T0 + 0.41, 0.0),          # the same second: the header's own rounding
        (T0, T0 - 0.2, T0 + 9.0, 0.0),           # written somewhere inside a slow answer
        (T0 + 10, T0, T0 + 0.5, 9.5),            # ahead by at least that
        (T0 - 10, T0, T0 + 0.5, -9.0),           # behind by at least that
        (T0 + YEARS, T0, T0 + 0.5, YEARS + 1.0)])
    def test_the_least_the_two_clocks_can_differ_by(self, said, asked, answered, off):
        got = H.heard(date(said), asked, answered)
        assert got["offset_s"] == off and H.skewed(got) is (abs(off) >= 5)
        assert (got["said"], got["ours"]) == (H._iso(int(said)), H._iso(answered))

    def test_a_header_in_another_zone_is_the_same_instant(self):
        assert H.heard("Sun, 20 Dec 2026 05:00:00 +0500", *[1797724800.0] * 2) == \
            H.heard("Sun, 20 Dec 2026 00:00:00 GMT", *[1797724800.0] * 2)

    @pytest.mark.parametrize("header", [None, "", "yesterday", "Sun, 99 Foo 2026 00:00:00 GMT"])
    def test_no_readable_time_is_none_never_a_clock_that_agrees(self, header):
        assert H.heard(header, T0, T0) is None and H.kept(None, {"since": "x"}, "now") is None

    @pytest.mark.parametrize("base", ["http://192.0.2.10:8080", "http://[2001:db8::10]:8080"],
                             ids=("ipv4", "ipv6"))
    def test_the_driver_keeps_its_last_answer_s(self, base):
        drv = RyuDriver(Connection(base), wall=lambda: T0, session=Session(
            Response(body="[]", headers={"Date": date(T0 + 600)}), Response(body="[]")))
        assert drv.host_clock is None
        assert drv.test()["ok"] and drv.host_clock["offset_s"] == 600
        assert drv.test()["ok"] and drv.host_clock is None    # an answer that carries no time


class TestSince:
    def test_a_skew_keeps_its_first_read_and_ends_when_the_clocks_agree(self):
        off, right = {"offset_s": 60.0}, {"offset_s": 0.0}
        first = H.kept(off, None, "t1", ntp=lambda: "yes")
        assert (first["since"], first["own_ntp"]) == ("t1", "yes")
        again = H.kept(off, first, "t2", ntp=lambda: "yes")
        assert again["since"] == "t1"
        ended = H.kept(right, again, "t3", ntp=lambda: pytest.fail("asked with no skew"))
        assert ended["since"] == ""
        assert H.kept(off, ended, "t4", ntp=lambda: "")["since"] == "t4"

    @pytest.mark.parametrize("answer,said", [((0, "yes\n"), "yes"), ((0, "no\n"), "no"),
                                             ((0, ""), ""), ((1, "no such file"), "")])
    def test_mercury_s_own_ntp_is_asked_of_its_host(self, monkeypatch, answer, said):
        from modules import job_health
        asked = []
        monkeypatch.setattr(job_health, "_run", lambda cmd: asked.append(cmd) or answer)
        assert H.own_ntp() == said
        assert asked == [["timedatectl", "show", "-p", "NTPSynchronized", "--value"]]


@pytest.fixture
def clocked(lab, monkeypatch):  # noqa: F811 - the fixture, used
    """The lab whose controller's host clock stands *off* seconds from Mercury's:
    ``clocked(off)``, then one run of the reader."""
    from modules.sdn import drivers

    real, held = drivers.make, {}

    class Stamped(Captured):
        def request(self, method, url, **kwargs):
            got = super().request(method, url, **kwargs)
            got.headers["Date"] = date(T0 + held["off"])
            return got

    monkeypatch.setattr(drivers, "make", lambda kind, conn, **kw: real(
        kind, conn, **dict(kw, session=Stamped(), wall=lambda: T0)))
    monkeypatch.setattr(H, "own_ntp", lambda: held.get("ntp", "yes"))

    def read(off, **kw):
        held.update(kw, off=off)
        store_read()
        return value()["controllers"][0]["clock"]
    return read


class TestWhereItIsSaid:
    def test_a_wrong_clock_is_on_its_card_and_one_row_until_it_is_right(self, lab,  # noqa: F811
                                                                        clocked):
        assert clocked(YEARS)["since"] == H._iso(T0 + 10)
        (card,) = P.controllers_view("Default")["controllers"]
        assert card["clock"]["skewed"]
        said = words(get(lab, "/v2/sdn?list=Default")[1])
        # Seven years apart on the same day of the year, near enough: each names its year.
        assert re.search(r"behind Mercury's · it said Sep 2\d 2019 [\d:]+ \w+ at Sep 2\d 2026 ",
                         said)
        (r,) = A.sdn_controllers_source(now=T0 + 20, running=lambda n: False)["rows"]
        assert (r["kind"], r["level"], r["since"]) == ("clock_skew", "warning", H._iso(T0 + 10))
        assert r["what"].startswith("The clock of SDN controller lab-controller on Default is ")
        assert r["what"].endswith(" behind Mercury's")
        assert ("lab-controller's host is 2554 d 23 h 59 min behind Mercury's. Mercury's own "
                "host is set by NTP") in r["cause"]

        clocked(0)
        assert A.sdn_controllers_source(now=T0 + 20, running=lambda n: False)["rows"] == []
        said = words(get(lab, "/v2/sdn?list=Default")[1])
        assert "agrees with Mercury's" in said and "behind Mercury's" not in said

    @pytest.mark.parametrize("ntp,said", [("no", "not set by NTP either"),
                                          ("", "could not be read")])
    def test_it_never_names_the_wrong_clock_unless_its_own_is_set(self, lab,  # noqa: F811
                                                                  clocked, ntp, said):
        clocked(90, ntp=ntp)
        (r,) = A.sdn_controllers_source(now=T0 + 20, running=lambda n: False)["rows"]
        assert said in r["cause"] and "is the wrong one" not in r["cause"]
        assert r["what"].endswith("1 min 30 s ahead of Mercury's")

    def test_a_controller_that_stopped_answering_is_its_own_row_alone(self, lab,  # noqa: F811
                                                                      clocked):
        clocked(YEARS)
        held = value()["controllers"][0]
        for state, kinds in (("partial", ["clock_skew"]), ("not_answering", ["not_answering"])):
            found = {"Default": {"state": "ok", "doc": {"last_good": {
                "value_at": H._iso(T0), "value": {"controllers": [dict(held, state=state)]}}}}}
            got = A.sdn_controllers_source(found=found, now=T0, running=lambda n: False)["rows"]
            assert [r["kind"] for r in got] == kinds


def test_a_linux_host_s_clock_and_ntp_state_is_a_listed_read():
    from modules import discovery
    assert discovery.command_refusal("linux", "timedatectl status --no-pager") == ""
    for command in ("timedatectl set-time 2026-12-20", "timedatectl set-ntp true", "timedatectl"):
        assert "Nothing was sent" in discovery.command_refusal("linux", command)
