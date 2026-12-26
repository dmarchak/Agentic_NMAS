"""C704: the Devices table's columns sort, pressed in a real browser.

The mockup review (NSOT_GUI_BRIEF section 13, 2026-09-29) removed drag-reorder "in favour of
sortable columns", which were never built. The table is the Fixes list's sortable table
(`nmas_v2.js`): each header but the tick column is a button; each cell's data-v is the row's
place in its column, computed on the server (`device_list.rank`, held by
tests/test_devices_v2.py's `TestTheColumnsSort`). On test_devices_v2's inventory (r2 and r6,
the lab's real shapes): the markup the route draws, then a real browser that presses Device
twice, reads the rows' order and each header's aria-sort, lets the list redraw on an
announcement and reads the order again, which the table applies after every redraw.
"""

import re

from tests.test_devices_selection_survives import SETTLED, _announce_and_wait, served  # noqa: F401
from tests.test_devices_v2 import _ref, inv  # noqa: F401 (the fixture)
from tests.test_profile_apply import lab  # noqa: F401 (the fixture)

COLUMNS = ("name", "status", "address", "platform", "intent", "startup", "measured")
LABELS = ("Device", "Status", "Address", "Platform", "Intent", "Startup", "Last measured")
ORDER = ("return Array.prototype.map.call(document.querySelectorAll('#devices tbody tr'), "
         "function (r) { return r.getAttribute('data-key'); })")
SORTED = ("return Array.prototype.map.call(document.querySelectorAll("
          "'#devices thead th[aria-sort]'), function (t) { return [t.textContent.trim(), "
          "t.getAttribute('aria-sort')]; })")
PRESS = ("var b = document.querySelector('#devices thead th[data-sort-key=\"' + arguments[0] "
         "+ '\"] > button.th-sort'); b.click(); return 1")


def _markup(inv):  # noqa: F811
    """What the route draws, checked against the rows' own ranks: each header but the tick
    column a sort button, and each cell's data-v the row's place in its column."""
    from modules.device_list import listing
    rows = {r["name"]: r for r in listing(_ref())["rows"]}
    assert set(rows) == {"r2", "r6"}, rows
    html = inv["client"].get("/v2/devices").get_data(as_text=True)
    assert '<table class="table dev-table" data-sortable="devices">' in html
    for n, (col, label) in enumerate(zip(COLUMNS, LABELS), 1):
        th = re.search(rf'<th scope="col" data-col="{n}" data-type="num" data-first="'
                       rf'(asc|desc)" data-sort-key="{col}"><button type="button" '
                       rf'class="th-sort" title="Sort by {label.lower()}">{label}'
                       r'</button>(.*?)</th>', html, re.S)
        assert th, label
        # C903: Status, Intent and Startup carry an (i) opening the manual's entry for the
        # column (tests/test_devices_columns_explained.py holds the entries); the rest none.
        about = {"status": "status", "intent": "intent", "startup": "startup"}.get(col)
        assert (f'data-manual="devices#{about}"' in th.group(2)) if about else (
            th.group(2) == ""), (label, th.group(2))
    # The tick column holds its place (the script counts headers by position) and takes no sort.
    assert re.search(r'<th scope="col" data-col="0">(?:(?!</th>).)*</th>', html, re.S)
    assert not re.search(r'<th scope="col" data-col="0">(?:(?!</th>).)*th-sort', html, re.S)
    for host, r in rows.items():
        row = re.search(rf'<tr data-key="dev-{host}">(.*?)</tr>', html, re.S).group(1)
        assert re.findall(r'data-v="(\d+)"', row) == [str(r["sort"][c]) for c in COLUMNS], host
    return [f"dev-{r}" for r in rows]


def test_in_a_browser_a_header_sorts_its_column_and_a_redraw_keeps_it(inv, served):  # noqa: F811
    drawn = _markup(inv)
    srv, b = served
    b.go(srv.url("/v2/devices"))
    b.wait_for("return window.htmx && document.querySelector('#dev-r6') && " + SETTLED, 15)
    # A choice an earlier test left in this browser is forgotten, then the list drawn afresh.
    b.js("try { localStorage.removeItem('nmas-sort:devices'); } catch (x) {} return 1")
    b.go(srv.url("/v2/devices"))
    b.wait_for("return window.htmx && document.querySelector('#dev-r6') && " + SETTLED, 15)
    assert b.js(ORDER) == drawn and b.js(SORTED) == [], (b.js(ORDER), b.js(SORTED))

    b.js(PRESS, "name")
    assert b.js(ORDER) == ["dev-r2", "dev-r6"]
    assert b.js(SORTED) == [["Device", "ascending"]]
    b.js(PRESS, "name")
    assert b.js(ORDER) == ["dev-r6", "dev-r2"], "pressed again, the other way"
    assert b.js(SORTED) == [["Device", "descending"]]
    assert b.js("return JSON.parse(localStorage.getItem('nmas-sort:devices'))") == {
        "col": 1, "dir": "desc"}

    # The list redraws on its keys (another person's change); the order is applied again.
    _announce_and_wait(b, "reachability")
    assert b.js(ORDER) == ["dev-r6", "dev-r2"], b.js(ORDER)
    assert b.js(SORTED) == [["Device", "descending"]]
