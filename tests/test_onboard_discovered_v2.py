"""Devices › Onboard devices › Discovered (board L; `routes/onboard_v2.py`, `modules/
discovery_page.py`, `templates/v2/_onboard_discovered.html`): drawn from the discovery reader's
stored value, built by the reader's own `shape` from the host's Kea as captured with the range
the host step added (pools as Kea reports them), and leases from the capture with minimal edits.

- never read, and a range Kea does not run, each say so first; nothing is drawn as empty;
- the counts lead; asking now is open, the other groups collapsed, each with its own columns;
- a device's next request is its own cadence, and one seen once says its cadence is not known;
- Pick… opens Add device in place with the MAC and the ZTP way;
- the vendor filter and the search narrow every group and the page says it shows a subset;
- the region redraws on the reader's announcement.
"""

import html
import json
import os
import re

import pytest

from modules import reader_job
from modules.readers import ztp_discovery as Z
from tests.test_ztp_discovery_reader import (ADDRS, NOW, PLAIN, PNP, _captured, _config,
                                             _lease)
from tests.fake_clock import patch_clock

#: C1522: its tests write reader stores, or wake readers that do; each test keeps them
#: in its own folder.
pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

QUIET = "52:54:00:77:0e:31"
PICKED = "52:54:00:51:aa:02"
OTHER = "0c:d1:9e:44:02:b0"


def value(now=NOW):
    """Board L's three groups: three asking (two sending ciscopnp, one seen with a cadence), one
    picked (reserved, still on its discovery lease), one gone quiet."""
    config = _config()
    ztp = next(s for s in config["subnet4"] if s["id"] == 255)
    ztp["reservations"] = [{"hw-address": PICKED, "ip-address": "10.255.0.18"}]
    first = Z.shape(config, _captured() + [
        _lease("10.255.0.192", PNP, now - 21 * 60), _lease("10.255.0.208", PLAIN, now - 300),
        _lease("10.255.0.193", OTHER, now - 120, "cisco-0cd1.9e44.02b0-Gi1"),
        _lease("10.255.0.194", PICKED, now - 4000), _lease("10.255.0.209", QUIET, now - 6120)],
        {}, now - 20 * 60, {PICKED: ("r9", "2026-10-11T20:52:00Z")}, ADDRS)
    return Z.shape(config, _captured() + [
        _lease("10.255.0.192", PNP, now - 7), _lease("10.255.0.208", PLAIN, now - 60),
        _lease("10.255.0.193", OTHER, now - 3, "cisco-0cd1.9e44.02b0-Gi1"),
        _lease("10.255.0.194", PICKED, now - 40), _lease("10.255.0.209", QUIET, now - 6120)],
        first, now, {PICKED: ("r9", "2026-10-11T20:52:00Z")}, ADDRS)


def store(v, ok=True, error=""):
    path = reader_job.store_path(Z.READER_NAME)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    doc = {"last_attempt": {"at": "2026-10-11T23:20:00Z", "ok": ok, "error": error}}
    if v is not None:
        doc["last_good"] = {"value": dict(v, configured=True, read_at="2026-10-11T23:20:00Z"),
                            "value_at": "2026-10-11T23:20:00Z"}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)


def _left():
    """What drawing Discovered or the onboarding form must leave as it was: the network's
    folder by its files (test_explain_beta's `_files`) and the discovery reader's stored
    record by its bytes."""
    from modules import config
    from tests.test_explain_beta import _files
    path = reader_job.store_path(Z.READER_NAME)
    return (_files(config.get_list_data_dir("Lab")),
            open(path, "rb").read() if os.path.exists(path) else None)


@pytest.fixture
def web(tmp_path, monkeypatch):
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: reader_job.read_cached(name))
    patch_clock(monkeypatch, "modules.discovery_page", now=lambda: NOW)
    import app as A
    return {"client": A.app.test_client()}


def _page(web, query=""):
    got = web["client"].get(f"/v2/onboard/discovered?list=Lab{query}")
    assert got.status_code == 200
    return html.unescape(got.get_data(as_text=True))


def _region(web, query=""):
    got = web["client"].get(f"/v2/onboard/discovered/view?list=Lab{query}")
    assert got.status_code == 200
    return html.unescape(got.get_data(as_text=True))


class TestTheStates:

    def test_never_read_says_so(self, web, monkeypatch):
        """Stage 5 step 6, the survey's Discovered line ("banner only"): the page's sentence
        under its tabs says it, never a box."""
        from tests.test_dhcp_v2 import kea_never_asked
        store(None, ok=False, error="Kea (dhcp4) could not be asked: refused")
        asked = kea_never_asked(monkeypatch)
        text = _page(web)
        assert asked == [], "not read yet is said: the page never asks Kea itself"
        said = re.search(r'<p class="doc-summary" data-said data-not-read>(.*?)</p>', text, re.S)
        assert said and said.start() > text.index('aria-label="Onboard devices"'), "under the tabs"
        assert said.group(1).startswith(
            "Unknown devices' requests to the DHCP server have not been read yet: the last "
            "attempt failed, Kea")
        assert "notice-warn" not in text
        assert "Asking now" not in text

    def test_no_kea_says_so_as_the_sentence_with_where_to_set_it(self, web):
        """No Kea for the network: the sentence says the stored reason and links to where Kea
        is set, never a box; drawing it writes nothing."""
        store(None)  # `store` marks every value configured; this one is written as read
        path = reader_job.store_path(Z.READER_NAME)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"last_attempt": {"at": "2026-10-11T23:20:00Z", "ok": True, "error": ""},
                       "last_good": {"value": {"configured": False},
                                     "value_at": "2026-10-11T23:20:00Z"}}, fh)
        with open(path, "rb") as fh:
            kept = fh.read()
        text = _page(web)
        from modules import discovery_page
        why = discovery_page.view("Lab", {})["why"]
        assert why and (f"<p class=\"doc-summary\" data-said>Unknown devices can't be listed: "
                        f"{why}. Set its Kea in <a href=") in text
        assert "data-set-integration>Settings › Lab › Integrations</a>." in text
        assert "notice-warn" not in text and "no DHCP server to read here" not in text
        with open(path, "rb") as fh:
            assert fh.read() == kept, "drawing it wrote nothing"

    def test_a_range_kea_does_not_run_says_so_first(self, web, monkeypatch):
        from tests.test_dhcp_v2 import kea_never_asked
        v = value()
        v["range"] = dict(v["range"], state="off", pools=[], problem="")
        store(v)
        asked = kea_never_asked(monkeypatch)
        assert "Kea runs no discovery range:" in _region(web)
        assert asked == [], "the range's state is the reader's: the region asked Kea"


class TestTheGroups:

    def test_the_counts_lead_and_each_group_has_its_columns(self, web, monkeypatch):
        from tests.test_dhcp_v2 import kea_never_asked
        store(value())
        asked = kea_never_asked(monkeypatch)
        text = _region(web)
        assert asked == [], "the counts are the discovery reader's, never a live ask"
        assert "<strong>3</strong> asking now" in text
        assert "not listed: 1 MAC already reserved, 1 pending onboarding" in text
        assert '<details class="card dv-grp" id="dv-asking" data-keep="dv-asking" open>' in text
        assert "Picked, not taken (1)" in text and "Gone quiet (1)" in text
        assert "10.255.0.192/28, 10.255.0.208/28" in text
        assert "Stopped asking 1 h 42 min ago" in text
        assert ">r9</a>" in text and "Not taken yet:" in text

    def test_next_request_is_the_device_s_own_cadence(self, web, monkeypatch):
        from tests.test_dhcp_v2 import kea_never_asked
        store(value())
        asked = kea_never_asked(monkeypatch)
        text = _region(web)
        assert asked == [], "the cadence is the reader's gaps: the region asked Kea"
        assert "within 4 min" in text, "the plain device's one gap: 300 s ago, then 60 s ago"
        v = value()
        v["devices"][0]["gaps"] = []
        store(v)
        assert "one request seen: its cadence is not known yet" in _region(web)

    def test_pick_opens_add_device_with_the_mac_and_the_ztp_way(self, web, monkeypatch):
        from tests.test_dhcp_v2 import kea_never_asked
        store(value())
        asked = kea_never_asked(monkeypatch)
        text = _region(web)
        assert f'hx-get="/v2/onboard/new?list=Lab&mac={PNP}"' in text
        form = html.unescape(web["client"].get(f"/v2/onboard/new?list=Lab&mac={PNP}")
                             .get_data(as_text=True))
        assert f'value="{PNP}"' in form
        assert '<option value="ztp" selected>' in form
        assert asked == [], "Pick and the form it opens asked Kea"

    def test_a_mac_that_is_not_one_is_dropped(self, web, monkeypatch):
        from tests.test_dhcp_v2 import kea_never_asked
        asked, kept = kea_never_asked(monkeypatch), _left()
        form = web["client"].get("/v2/onboard/new?list=Lab&mac=x\"><b>").get_data(as_text=True)
        assert (asked, _left()) == ([], kept), "drawing the form asked Kea or wrote"
        assert "<b>" not in form and '<option value="static" selected>' in form


class TestTheFilter:

    def test_a_vendor_narrows_every_group_and_says_so(self, web, monkeypatch):
        from tests.test_dhcp_v2 import kea_never_asked
        store(value())
        asked = kea_never_asked(monkeypatch)
        text = _region(web, "&vendor=ciscopnp")
        assert asked == [], "a filter narrows the reader's read: it asked Kea"
        assert "Showing 3 of 5: vendor class ciscopnp." in text, "two asking and the picked one"
        assert PLAIN not in text and QUIET not in text

    def test_the_search_finds_a_client_id(self, web, monkeypatch):
        from tests.test_dhcp_v2 import kea_never_asked
        store(value())
        asked = kea_never_asked(monkeypatch)
        text = _region(web, "&q=0cd1.9e44")
        assert asked == [], "a search reads the reader's read: it asked Kea"
        assert "Showing 1 of 5: matching “0cd1.9e44”." in text and OTHER in text


def test_the_region_redraws_on_the_reader_s_announcement(web, monkeypatch):
    from tests.test_dhcp_v2 import kea_never_asked
    store(value())
    asked, kept = kea_never_asked(monkeypatch), _left()
    assert 'hx-trigger="nmas:ztp_discovery from:body"' in _page(web)
    assert (asked, _left()) == ([], kept), "drawing the page asked Kea or wrote"
