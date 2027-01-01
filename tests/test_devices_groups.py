"""The Devices list past 50 rows (C450, board devices-at-scale; CLAUDE.md "Built for large
fleets"), `device_list.groups`.

- At or under `GROUP_OVER` rows the list is one table, as before: no groups.
- Past it, one group per outcome in the sentence's order, each device in the first that holds
  it, the heading its count; the groups needing a look open while the open rows fit, the rest
  closed.
- On the page, 900 devices draw as folds, the box ticking every row shown sits in the bar, and
  every group's boxes are the one form's, so ALL MATCHING counts them all.
- Coverage past the same bound (board D): not reporting, a saved config unreadable, a template
  missing, fully covered, each device once; the ones to look at open while they fit, one box
  above the groups ticking every offered row.
"""
import re

import pytest

from modules import device_list as DL
from tests.test_large_fleets import FLEET, expanded_devices, fleet, lab  # noqa: F401 (fixtures)


def _r(name, status, intent):
    return {"name": name, "status": {"state": status}, "intent": {"state": intent}}


def _d(rows):
    return {"rows": rows, "total": len(rows), "error": ""}


def _many(n, status="ok", intent="at_intent", tag="x"):
    return [_r(f"{tag}{i}", status, intent) for i in range(n)]


def test_at_or_under_the_bound_the_list_is_one_table():
    assert DL.groups(_d(_many(DL.GROUP_OVER))) == []
    assert DL.groups({"rows": _many(DL.GROUP_OVER + 1), "error": "unreadable"}) == []
    assert len(DL.groups(_d(_many(DL.GROUP_OVER + 1)))) == 1


def test_each_device_sits_in_the_first_group_that_holds_it_in_the_sentences_order():
    rows = ([_r("down-and-differs", "danger", "departs"), _r("differs-and-planned", "planned",
                                                              "departs"),
             _r("planned", "planned", "at_intent"), _r("onboarding", "warn", "pending"),
             _r("unprobed-and-moved", "unknown", "intent_moved"),
             _r("moved", "ok", "intent_moved"), _r("changed", "ok", "changed_since_measured"),
             _r("old", "ok", "at_intent_old")] + _many(60))
    got = DL.groups(_d(rows))
    assert [(g["key"], [r["name"] for r in g["rows"]][:1]) for g in got] == [
        ("down", ["down-and-differs"]), ("departs", ["differs-and-planned"]),
        ("planned", ["planned"]), ("warn", ["onboarding"]), ("unknown", ["unprobed-and-moved"]),
        ("intent_moved", ["moved"]), ("changed_since_measured", ["changed"]),
        ("at_intent_old", ["old"]), ("rest", ["x0"])]
    assert sum(len(g["rows"]) for g in got) == len(rows)
    assert [g["words"] for g in got] == [
        "1 not answering", "1 differing from its intent", "1 under an operation",
        "1 waiting to be onboarded", "1 not probed yet", "1 with intent changed since measured",
        "1 changed on the device since measured", "1 at intent when last read, not read since",
        "60 answer and run their intent"]


def test_the_groups_needing_a_look_open_while_they_fit_and_the_rest_are_closed():
    rows = _many(3, "danger", tag="d") + _many(2, "ok", "departs", tag="p") + _many(895)
    got = {g["key"]: g for g in DL.groups(_d(rows))}
    assert (got["down"]["open"], got["departs"]["open"], got["rest"]["open"]) == (True, True,
                                                                                 False)
    assert got["down"]["words"] == "3 not answering"
    assert got["departs"]["words"] == "2 differing from their intent"
    # A look group past the bound is closed like the rest: never one long list.
    big = {g["key"]: g for g in DL.groups(_d(_many(320, "danger", tag="d") + _many(580)))}
    assert big["down"]["open"] is False
    # The second look group opens only while the open rows stay within the bound.
    two = {g["key"]: g for g in DL.groups(_d(_many(40, "danger", tag="d")
                                             + _many(20, "ok", "departs", tag="p")))}
    assert (two["down"]["open"], two["departs"]["open"]) == (True, False)


def test_the_rest_says_nothing_known_to_be_wrong_unless_every_one_runs_its_intent():
    rows = _many(60) + [_r("odd", "ok", "unrecorded")]
    assert DL.groups(_d(rows))[-1]["words"] == "61 with nothing known to be wrong"


SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"


def _form(html, cls):
    at = html.index(f'class="{cls}"')
    return html[at:html.index("</form>", at)]


def test_nine_hundred_devices_draw_as_folds_and_the_bars_box_ticks_every_one(fleet):  # noqa: F811
    """The page and its redrawn table draw folds, at most 50 names outside a closed one, every
    box in the one form and the bar's one box, no sentence, the headings summing to 900; in
    Firefox the bar's box pressed ticks all 900, in closed groups too, and the selection is ALL
    MATCHING; pressed again, none."""
    import app as A
    from tests import browser

    client = A.app.test_client()
    for path in ("/v2/devices", "/v2/devices/table"):
        html = client.get(path).get_data(as_text=True)
        assert len(expanded_devices(html)) <= DL.GROUP_OVER, path
        form = _form(html, "dev-form")
        assert len(set(re.findall(r'name="device" value="([^"]+)"', form))) == len(FLEET), path
        assert re.search(r'<label class="dev-all-bar"><input type="checkbox" id="dev-all" '
                         r'x-ref="all"[^>]*> Select the 900 shown</label>', form), path
        assert form.count('x-ref="all"') == 1 and "data-sentence" not in html, path
        heads = re.findall(r'<details class="dev-group" data-group="(\w+)"[^>]*>\s*<summary>'
                           r'<strong>(\d+) ', form)
        assert sum(int(n) for _, n in heads) == len(FLEET), (path, heads)
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the drawn page above was checked")
    ticked = ("return Array.from(document.querySelectorAll('.dev-form input[name=device]'))"
              ".filter(function (e) { return e.checked; }).length")
    bar = "return document.querySelector('#dev-bar strong').textContent.trim()"
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(srv.url("/v2/devices"))
            b.wait_for("return !!window.Alpine && !!document.getElementById('dev-all') && "
                       + SETTLED, 20)
            assert b.js(ticked) == 0
            b.click("#dev-all")
            b.wait_for(bar + " === 'All 900 selected'", 10)
            assert b.js(ticked) == len(FLEET), "every group's boxes, the closed ones too"
            assert b.js("return document.querySelector('.dev-form input[name=match]')"
                        ".disabled") is False, "all 900 ticked: the selection is ALL MATCHING"
            b.click("#dev-all")
            b.wait_for(bar + " === '0 selected'", 10)
            assert b.js(ticked) == 0
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()


# Coverage (C450, board devices-at-scale D): the grid past the same bound.

def _cov(host, gaps=(), not_reporting=(), golden="ok"):
    return {"host": host, "gaps": list(gaps), "not_reporting": list(not_reporting),
            "golden": golden}


def test_coverage_at_or_under_the_bound_or_reading_is_one_grid():
    from modules import monitoring_coverage as MC

    assert MC.groups({"devices": [_cov(f"x{i}") for i in range(DL.GROUP_OVER)]}) == []
    assert MC.groups({"devices": [_cov(f"x{i}") for i in range(60)],
                      "held": {"reading": True}}) == []


def test_coverage_groups_each_device_once_in_the_summarys_order_the_covered_closed():
    from modules import monitoring_coverage as MC

    rows = ([_cov("nr-and-gap", ["snmp"], ["syslog"]), _cov("unread", golden="unreadable"),
             _cov("gap", ["snmp"])] + [_cov(f"x{i}") for i in range(60)])
    got = MC.groups({"devices": rows})
    assert [(g["key"], g["words"], g["open"]) for g in got] == [
        ("not_reporting", "1 not reporting", True),
        ("unreadable", "1 whose saved config could not be read", True),
        ("gaps", "1 with a missing template", True), ("full", "60 fully covered", False)]
    assert [g["rows"][0]["host"] for g in got] == ["nr-and-gap", "unread", "gap", "x0"]
    many = {g["key"]: g for g in MC.groups({"devices": [_cov(f"g{i}", ["snmp"])
                                                         for i in range(120)]})}
    assert many["gaps"]["open"] is False, "a group past the bound is closed: no long grid"


def test_the_table_under_the_grid_groups_past_the_bound_too():
    from modules import monitoring_coverage as MC

    few = {"not_covered": [{"host": f"g{i}"} for i in range(30)],
           "declined": [{"host": f"d{i}"} for i in range(20)]}
    assert MC.decline_groups(few) == []
    many = {"not_covered": [{"host": f"g{i}"} for i in range(900)],
            "declined": [{"host": f"d{i}"} for i in range(3)]}
    got = MC.decline_groups(many)
    assert [(g["key"], g["words"], g["open"], len(g["rows"])) for g in got] == [
        ("not_covered", "900 not in intent", False, 900), ("declined", "3 declined", True, 3)]


def test_coverage_at_nine_hundred_draws_folds_and_its_box_ticks_every_offered_row(
        fleet, monkeypatch):  # noqa: F811
    """The page and its redrawn grid draw folds, at most 50 names outside a closed one, the
    headings summing to 900, one box above them; in Firefox that box pressed ticks every
    offered row, in closed groups too, and the bar counts them; pressed again, none."""
    import app as A
    from modules import monitoring_coverage as MC
    from tests import browser

    # The fleet's network has no monitoring profile, so the real reader's grid offers no row to
    # tick. A profile offering SNMP is planted on each row missing it: the one edit that makes
    # the box drawn and its press tested.
    real = MC.held

    def offering(*a, **k):
        got = real(*a, **k)
        for row in got.get("devices") or []:
            if row.get("gaps"):
                row.update(selectable=True, supplies=["snmp"])
        return got
    monkeypatch.setattr(MC, "held", offering)
    client = A.app.test_client()
    offered = 0
    for path in ("/v2/monitoring/coverage", "/v2/monitoring/coverage/table"):
        html = client.get(path).get_data(as_text=True)
        assert len(expanded_devices(html)) <= DL.GROUP_OVER, path
        form = _form(html, "cov-form")
        heads = re.findall(r'<details class="dev-group cov-group" data-group="(\w+)"[^>]*>\s*'
                           r'<summary><strong>(\d+) ', form)
        assert sum(int(n) for _, n in heads) == len(FLEET), (path, heads)
        offered = len(set(re.findall(r'name="device" value="([^"]+)"', form)))
        assert offered > DL.GROUP_OVER, "the fleet offers rows to tick, or the press tests nothing"
        assert form.count('x-ref="all"') == 1, path
        assert f"Select the {offered} devices with a missing template" in form, path
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the drawn page above was checked")
    ticked = ("return Array.from(document.querySelectorAll('.cov-form input[name=device]'))"
              ".filter(function (e) { return e.checked; }).length")
    bar = "return document.querySelector('#cov-bar strong').textContent.trim()"
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(srv.url("/v2/monitoring/coverage"))
            b.wait_for("return !!window.Alpine && !!document.querySelector('.cov-all-bar input')"
                       " && " + SETTLED, 20)
            assert b.js(ticked) == 0
            b.click(".cov-all-bar input")
            b.wait_for(bar + f" === '{offered} devices selected'", 10)
            assert b.js(ticked) == offered, "every group's boxes, the closed ones too"
            b.click(".cov-all-bar input")
            b.wait_for(f"return ({ticked.replace('return ', '')}) === 0", 10)
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
