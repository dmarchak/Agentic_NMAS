"""Activity's list as the UX proposal draws it (C4459; the parts the fork's step 12b left
unbuilt, docs/UX_FORK_ASSESSMENT.md "What was not built"), on tests/test_device_v2's `lab`
(the real app over a list built by the real save path):

- the list heads each day it holds in the viewer's zone ("Today", "Yesterday", then the date),
  once per day; a device's own History tab draws no heads;
- pressed in a real browser: the filters apply at once (no Show button, a change sends the
  form, and a tick in the Kind menu sends when the menu closes); Export is a button in the
  page's head, opening its page at its own address, no longer a tab;
- the identity count is the Unverified chip (tests/test_history_identity.py).
"""

import datetime as dt
import re
from zoneinfo import ZoneInfo

import pytest

from tests.test_device_capture_v2 import live_browser  # noqa: F401  (the fixture)
from tests.test_device_v2 import _get, lab  # noqa: F401  (the fixture)
from tests.test_history_identity import _plant


def _iso(d):
    return d.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class TestTheDayHeading:
    @pytest.mark.parametrize("zone", ["UTC", "America/Denver", "Asia/Kolkata"])
    def test_today_yesterday_then_the_date_in_the_viewers_zone(self, monkeypatch, zone):
        from routes import v2

        tz = ZoneInfo(zone)
        monkeypatch.setattr(v2, "viewer_zone", lambda: tz)
        noon = dt.datetime.now(tz).replace(hour=12, minute=0, second=0, microsecond=0)
        assert v2.day_heading(_iso(noon)) == "Today"
        assert v2.day_heading(_iso(noon - dt.timedelta(days=1))) == "Yesterday"
        older = noon - dt.timedelta(days=3)
        assert v2.day_heading(_iso(older)) == older.strftime("%a %b %-d %Y")

    def test_the_day_is_the_viewers_not_utcs(self, monkeypatch):
        """23:30 in Denver is the next morning in UTC: the head is Denver's day."""
        from routes import v2

        tz = ZoneInfo("America/Denver")
        monkeypatch.setattr(v2, "viewer_zone", lambda: tz)
        late = (dt.datetime.now(tz) - dt.timedelta(days=4)).replace(hour=23, minute=30)
        assert v2.day_heading(_iso(late)) == late.strftime("%a %b %-d %Y")
        assert _iso(late)[:10] != late.strftime("%Y-%m-%d")

    def test_an_unreadable_instant_heads_nothing(self):
        from routes import v2

        assert v2.day_heading("") == "" and v2.day_heading("not a time") == ""


HEADS = re.compile(r'<h3 class="hist-day" data-day="([^"]+)" data-key="day-\d{4}-\d\d-\d\d">')


def _held(**kw):
    """History's reader on the lab's network, as the page calls it."""
    from modules import history_sources as HS
    from modules.nsot import listref
    return HS.timeline(listref.resolve("Lab"), **kw)


class TestThePage:
    def test_the_list_heads_each_day_once(self, lab):  # noqa: F811
        _plant(lab["repo"])
        _r, html = _get(lab, "/v2/history")
        heads = HEADS.findall(html)
        # The list's commits were all made now: one day, headed once, above them.
        assert heads == ["Today"], heads
        assert html.index('class="hist-day"') < html.index("intent: change")
        # As many heads as the days the store's rows fall on.
        days = {e["at"][:10] for e in _held()["events"] if e.get("at")}
        assert len(days) == 1, days
        assert len(heads) == len(days), (heads, days)


class TestADevicesOwnTab:
    def test_draws_no_day_heads(self, lab):  # noqa: F811
        _r, html = _get(lab, "/v2/device/r3?tab=history")
        assert _r.status_code == 200
        assert 'class="hist-day"' not in html
        # Not for want of rows: the store holds the device's.
        assert _held(device="r3")["events"], "the tab had nothing to head"


# ------------------------------------------------ pressed in a real browser, where Firefox runs

SETTLED = "document.readyState === 'complete' && !!window.NMAS"


@pytest.fixture
def served(lab, live_browser):  # noqa: F811
    browser, srv, b = live_browser
    _plant(lab["repo"])
    yield {"b": b, "srv": srv}
    try:
        b.go("about:blank")
    finally:
        browser.close_socketio_sessions()


class TestInARealBrowser:
    def test_a_change_applies_at_once_and_kinds_when_their_menu_closes(self, served):
        b, srv = served["b"], served["srv"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(srv.url("/v2/history"))
        b.wait_for(f"return {SETTLED} && !!document.querySelector('form[data-apply-at-once]')", 15)
        # No Show button: nothing in the form submits it but a change.
        assert b.js("return document.querySelectorAll('form[data-apply-at-once] "
                    "[type=submit], form[data-apply-at-once] button').length") == 0
        # A select changed sends the form: the page loads again with it in the address.
        b.js("var s = document.querySelector('form[data-apply-at-once] select[name=since]');"
             " s.value = s.options[s.options.length - 1].value;"
             " s.dispatchEvent(new Event('change', {bubbles: true}));")
        b.wait_for("return /[?&]since=/.test(location.search) && "
                   f"{SETTLED} && !!document.querySelector('form[data-apply-at-once]')", 15)
        # Two kinds ticked in the open menu send nothing; closing it sends both at once.
        b.click("details.hist-kinds > summary")
        b.wait_for("return document.querySelector('details.hist-kinds').open", 5)
        before = b.js("return location.href")
        b.js("var boxes = document.querySelectorAll('details.hist-kinds input[name=kind]');"
             " [boxes[0], boxes[1]].forEach(function (x) { x.checked = true;"
             " x.dispatchEvent(new Event('change', {bubbles: true})); });")
        assert b.js("return location.href") == before
        b.click("details.hist-kinds > summary")
        b.wait_for("return (location.search.match(/[?&]kind=/g) || []).length === 2 && "
                   f"{SETTLED}", 15)
        assert "since=" in b.js("return location.search")

    def test_export_is_a_button_in_the_head_and_no_longer_a_tab(self, served):
        b, srv = served["b"], served["srv"]
        b.go(srv.url("/v2/history"))
        b.wait_for(f"return {SETTLED} && !!document.querySelector('[data-history-export]')", 15)
        tabs = b.js("return Array.prototype.map.call(document.querySelectorAll("
                    "'nav.tabs[aria-label=History] a'), function (a) { return a.textContent; })")
        assert "Export" not in tabs and "Timeline" in tabs, tabs
        b.click("[data-history-export]")
        # Pressed, it opens Export at its own address, which draws no button to itself.
        b.wait_for("return /[?&]tab=export/.test(location.search) && "
                   f"{SETTLED} && !document.querySelector('[data-history-export]')", 15)
