"""C4727: the re-key card at a phone's width, in a real browser.

C942's shots found the card's summary running past its edge at 390: the two SHA256 fingerprints
it names are one unbroken word each, so the last one overflowed the card and widened the page;
and the two keys kept two columns where board rekey D stacks each under its label. On Save's
lab (tests/test_save_v2.py), r2 kept with one real RSA key and answering now with another (the
key read replaced at `connection.read_host_key`, as tests/test_rekey_v2.py does), the page
opened with `?op=rekey` as the Needs attention row opens it, held to a phone's column as the
board shots hold it (tests/test_board_shots.py `_f1_walk`). Then Details is pressed open, and what
it acts on (the same two fingerprints among its operands) stays inside the card too.
"""

import json

import pytest

from tests.test_save_v2 import lab  # noqa: F401 (the fixture)

PHONE = 390

MEASURE = """
var card = document.getElementById('device-op');
var p = card.querySelector('.op-part p');
var keys = card.querySelector('.op-part dl');   // the What part's first list: the two keys
var dt = keys.querySelectorAll('dt'), dd = keys.querySelectorAll('dd');
var out = {card_right: card.getBoundingClientRect().right,
           summary_overflow: p.scrollWidth - p.clientWidth,
           page_width: document.documentElement.scrollWidth, pairs: []};
for (var i = 0; i < dt.length; i++) {
  var a = dt[i].getBoundingClientRect(), b = dd[i].getBoundingClientRect();
  out.pairs.push({dt_left: a.left, dd_left: b.left, dt_bottom: a.bottom, dd_top: b.top,
                  dd_right: b.right});
}
return JSON.stringify(out);
"""

OPENED = """
var card = document.getElementById('device-op');
var d = card.querySelector('details[data-op-details]');
var right = card.getBoundingClientRect().right, worst = 0;
// Every element the opened Details draws, against the card's edge (the window itself is
// wider than the phone's column: Firefox keeps a window at least about 500 px wide).
d.querySelectorAll('*').forEach(function (e) {
  worst = Math.max(worst, e.getBoundingClientRect().right - right, e.scrollWidth - e.clientWidth);
});
return JSON.stringify({open: d.open, rows: d.querySelectorAll('dd').length, worst: worst});
"""


def test_the_card_stays_inside_a_phone_and_stacks_its_two_keys(lab, monkeypatch):  # noqa: F811
    import paramiko

    from modules import host_keys as HK
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    keys = [paramiko.RSAKey.generate(2048) for _ in range(2)]
    now = HK.offered(keys[1])
    monkeypatch.setattr("modules.connection.read_host_key", lambda ip, **kw: dict(now))
    HK.check("203.0.113.12", keys[0], owner="test:first-contact")
    import app as A_
    with browser.Served(A_.app) as served, browser.Browser() as b:
        b._call("POST", f"/session/{b.session}/window/rect", {"width": PHONE, "height": 1000})
        b.go(served.url("/v2/device/r2?op=rekey&list=Lab"))
        b.wait_for("return !!document.querySelector('#device-op .op-confirm')", 20)
        b.js(f"document.documentElement.style.maxWidth = '{PHONE}px'; "
             f"document.body.style.maxWidth = '{PHONE}px'; return 1")
        got = json.loads(b.js(MEASURE))
        b.js("document.querySelector('#device-op details[data-op-details] > summary').click(); "
             "return 1")
        b.wait_for("return document.querySelector('#device-op details[data-op-details]').open")
        opened = json.loads(b.js(OPENED))
    assert got["summary_overflow"] <= 1, f"the summary runs past its part: {got}"
    assert got["card_right"] <= PHONE + 1, f"the card runs past the phone's column: {got}"
    assert len(got["pairs"]) == 2, got
    for pair in got["pairs"]:
        assert abs(pair["dd_left"] - pair["dt_left"]) <= 1, f"a key is not under its label: {got}"
        assert pair["dd_top"] >= pair["dt_bottom"] - 1, f"a key is beside its label: {got}"
        assert pair["dd_right"] <= got["card_right"], f"a key runs past the card: {got}"
    assert opened["open"] and opened["rows"] >= 2, opened
    assert opened["worst"] <= 1, f"the opened Details runs past the card: {opened}"
