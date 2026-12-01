"""A new incident while a card is open on SDN › Responses (the Lab 9 demo rehearsal,
2026-12-01 03:09 UTC): the operator had a card open, the region said "Paused while you review
this: newer data is waiting" inside it, and the scan incident that arrived meanwhile was found
only by a reload. Measured on main and on the kit's pin before the fix: the live merge drew the
new incident, but below the window, with nothing saying it had come. While a card holds the
region, a new incident drawn out of sight is counted in "1 new incident · Show", fixed at the
top of the window; Show brings it into view. One drawn in sight needs no count.

**The data.** The route tests' controller (tests/test_sdn_ops_v2.py's ``lab``); responses
proposed through the loop's own `propose`, the new one after a card's preview is open; the
announcement the SDN loop sends (`nmas:sdn` on the body), as tests/test_sdn_ops_v2.py sends it.
Sources IPv4 and IPv6.
"""
import pytest

from modules.sdn import loop as LP
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture
from tests.test_sdn_ops_v2 import READY, _announce_sdn, lab  # noqa: F401 - the fixture

NOTE = ("var n = document.querySelector('#sdn .live-new'), r = n && n.getBoundingClientRect();"
        "return n ? {words: n.textContent.trim(), inView: r.top >= 0 && r.bottom <= "
        "window.innerHeight, fixed: getComputedStyle(n).position === 'fixed'} : null")


def _scan(key, source):
    return {"key": key, "rule": "scan", "title": "SDN scan", "network": "Default",
            "connection": "lab-controller", "dpid": 1, "dpid_hex": "0000000000000001",
            "source": source, "targets": ["192.0.2.2"], "confidence": "high",
            "words": f"{source} reached 25 distinct destination ports"}


def _open_card(b, rid, scrolled):
    slot = f"#sdn-rp-{rid}"
    if scrolled:
        b.js(f"var d = document.querySelector('#sdn-i-{rid}'); d.open = true;"
             " d.scrollIntoView({block: 'start'}); return 1")
    b.js(f"document.querySelector('form[hx-post*=\"/response/{rid}/preview\"]"
         " button[type=submit]').click(); return 1")
    b.wait_for(f"return !!document.querySelector('{slot} input[name=hash]')", 15)
    if scrolled:
        b.js(f"document.querySelector('{slot}').scrollIntoView({{block: 'center'}}); return 1")
    return slot


def _row(b, rid):
    return b.js(f"var r = document.querySelector('#sdn-i-{rid}'), c = r && "
                "r.getBoundingClientRect(); return r ? {hidden: !!(r.hidden || r.offsetParent "
                "=== null), inView: c.top < window.innerHeight && c.bottom > 0} : null")


@pytest.mark.parametrize("source", ["192.0.2.99", "2001:db8::99"], ids=["ipv4", "ipv6"])
def test_a_new_incident_out_of_sight_while_a_card_is_open_is_counted_and_shown(lab, source):  # noqa: F811
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tests above still run")
    import app as A
    rows = [LP.propose("Default", _scan(f"k-{i}", f"192.0.2.{10 + i}"), "drop_source", "low",
                       why="HITL") for i in range(14)]
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url("/v2/sdn/responses?list=Default"))
            b.wait_for(READY, 15)
            slot = _open_card(b, rows[-1]["id"], scrolled=True)
            new = LP.propose("Default", _scan("k-new", source), "drop_source", "low",
                             why="HITL")
            _announce_sdn(b)
            b.wait_for("return !!document.getElementById('sdn').getAttribute('data-held')", 15)
            b.wait_for("return !!document.querySelector('#sdn .live-new')", 15)
            row, note = _row(b, new["id"]), b.js(NOTE)
            card = b.js(f"return !!document.querySelector('{slot} input[name=hash]')")
            assert card, "premise: the card the person is reviewing is still open"
            assert row and not row["inView"], f"premise: drawn out of sight, {row}"
            assert note == {"words": "1 new incident · Show", "inView": True, "fixed": True}, note
            b.js("document.querySelector('#sdn .live-new-show').click(); return 1")
            b.wait_for(f"var r = document.querySelector('#sdn-i-{new['id']}'), c = r && "
                       "r.getBoundingClientRect(); return !!r && !r.hidden && c.top >= 0 && "
                       "c.top < window.innerHeight", 15)
            assert b.js("return !document.querySelector('#sdn .live-new')"), "the note is gone"
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()


def test_a_new_incident_drawn_in_sight_needs_no_count(lab):  # noqa: F811
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tests above still run")
    import app as A
    first = LP.propose("Default", _scan("k-open", "192.0.2.1"), "drop_source", "low", why="HITL")
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url("/v2/sdn/responses?list=Default"))
            b.wait_for(READY, 15)
            _open_card(b, first["id"], scrolled=False)
            new = LP.propose("Default", _scan("k-new", "192.0.2.71"), "drop_source", "low",
                             why="HITL")
            _announce_sdn(b)
            b.wait_for(f"return !!document.querySelector('#sdn-i-{new['id']}')", 15)
            assert _row(b, new["id"]) == {"hidden": False, "inView": True}
            assert b.js(NOTE) is None
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
