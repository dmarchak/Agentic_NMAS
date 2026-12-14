"""C1993 (3): a v2 page opened for one network draws none of another network's devices.

The operator, walking Lab 8 (2026-10-27): ``/v2/monitoring/heartbeat?list=SDN lab`` drew
Default's devices under SDN lab's header and picker. The order's third part: a test that walks
every v2 page with ``?list=`` set to a network whose data differs, failing on any row from
another network.

**On two networks made by the real create path** (tests/test_page_network.py's ``two``):
Default holds a device of its own, `THEIRS`, in its inventory and with a committed golden;
Branch holds `OURS`. Every v2 page reached by following links from Branch's Needs attention,
Devices, History and its device's page, each link keeping ``list=Branch``, is read as a person
reads it (its text, tags and scripts removed), and none may name `THEIRS`. The same walk for
Default must find it (the control: the check can see a device it is looking for).

What it cannot see, stated: a page reached only by a form or a script, a device named only
inside an attribute, and data only a running reader fills (no reader runs here).

**Pages that act for the whole installation** (`INSTALLATION_WIDE`) say so on the page, and
each names how: the heartbeat page draws every network's devices told to heartbeat
(tests/test_heartbeat_remeasure.py holds that it says so).
"""

import os
import re
from html import unescape
from urllib.parse import parse_qsl, urlencode, urlsplit

import pytest

from tests.test_intent_match import R2
from tests.test_network_born_a_repository import store  # noqa: F401
from tests.test_page_network import two  # noqa: F401

#: Default's device (a name no other fixture or page holds, so a match is this device).
THEIRS = "dflt-core7"
#: Branch's device.
OURS = "brch-edge4"
#: Where the walk starts, each for the network it is opened with.
START = ("/v2/", "/v2/devices", "/v2/history", "/v2/device/{device}")
#: A page under these paths is not a network's: the manual, and the installation's settings.
NOT_A_NETWORK_S = ("/v2/help", "/v2/settings")
#: The pages that act for the whole installation and say so on the page, with how.
INSTALLATION_WIDE = {
    "/v2/monitoring/heartbeat": "every network's devices told to heartbeat, said above its "
                                "rows (C1993 part 1, tests/test_heartbeat_remeasure.py)",
    "/v2/credentials/profiles": "the installation's profiles and their scheduled rotation: "
                                "every network's devices, the summary naming the networks and "
                                "each row its own (`TestTheInstallationSRotation`)",
}
#: A bound on the walk, about 2.5x the 81 pages Branch's walk reached (measured 2026-12-14).
MAX_PAGES = 200

_LINK = re.compile(r'<a\b[^>]*\bhref="(/v2/[^"#]*)"')
_HIDDEN = re.compile(r"<(script|style|template)\b.*?</\1>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")


def _text(html: str) -> str:
    """What a person reads: the page's text, its scripts, styles and tags removed."""
    return re.sub(r"\s+", " ", unescape(_TAG.sub(" ", _HIDDEN.sub(" ", html))))


def _key(href: str, network: str):
    """The page a link opens for *network*: its path with ``tab`` and ``edit``, and the network
    it names. None when it names another network, or a page that is no network's."""
    parts = urlsplit(unescape(href))
    q = dict(parse_qsl(parts.query))
    if q.get("list", network) != network or parts.path.startswith(NOT_A_NETWORK_S):
        return None
    keep = [(k, q[k]) for k in ("tab", "edit") if k in q] + [("list", network)]
    return parts.path + "?" + urlencode(keep)


def _walk(client, network: str, device: str) -> dict:
    todo = [_key(s.format(device=device), network) for s in START]
    seen, pages = set(), {}
    while todo:
        url = todo.pop(0)
        if url is None or url in seen:
            continue
        seen.add(url)
        assert len(pages) < MAX_PAGES, f"the walk reached {MAX_PAGES} pages, its bound"
        r = client.get(url, headers={"Accept": "text/html"})
        body = r.get_data(as_text=True)
        if r.status_code != 200 or r.mimetype != "text/html" or "<html" not in body[:600].lower():
            continue
        pages[url] = body
        todo += [k for k in (_key(h, network) for h in _LINK.findall(body)) if k not in seen]
    return pages


def _naming(pages: dict, device: str) -> list:
    return sorted(url for url, html in pages.items()
                  if re.search(rf"(?<![\w.-]){re.escape(device)}(?![\w.-])", _text(html))
                  and urlsplit(url).path not in INSTALLATION_WIDE)


@pytest.fixture
def held(two):  # noqa: F811
    """Default holding `THEIRS` and Branch `OURS`, each in its inventory with a committed
    golden, saved as a capture saves one."""
    from modules import device
    from modules.nsot.repo import GoldenItem, save_golden

    config = open(R2, encoding="utf-8").read()
    for network, slug, name, ip in (("Default", "default", THEIRS, "192.0.2.71"),
                                    ("Branch", "branch", OURS, "192.0.2.72")):
        device.save_device({"hostname": name, "ip": ip, "device_type": "cisco_xe",
                            "username": "nmas", "password": "", "secret": ""},
                           os.path.join(str(two["data"]), "lists", slug, "devices.csv"))
        out = save_golden(network, [GoldenItem(name, config, ip, platform="cisco_iosxe")],
                          source="capture", actor="operator@example.com", allow_new=True,
                          baseline=False)
        assert out["ok"], out
    return two


class TestAScopedPageDrawsItsNetwork:
    def test_the_check_finds_a_network_s_own_device_on_its_pages(self, held):
        """The control: Default's walk names its own device, on its Devices page among others."""
        pages = _walk(held["client"], "Default", THEIRS)
        assert len(pages) >= 60, sorted(pages)   # the 81 measured, less a margin
        found = _naming(pages, THEIRS)
        assert "/v2/devices?list=Default" in found, found

    def test_no_page_opened_for_branch_names_default_s_device(self, held):
        pages = _walk(held["client"], "Branch", OURS)
        assert len(pages) >= 60, sorted(pages)   # the 81 measured, less a margin
        assert "/v2/devices?list=Branch" in _naming(pages, OURS)
        leaks = _naming(pages, THEIRS)
        assert not leaks, (f"{len(leaks)} of {len(pages)} pages opened for Branch name "
                           f"Default's {THEIRS}: {leaks}")


class TestTheInstallationSRotation:
    """Credentials › Profiles' Scheduled rotation lists every network's devices (profiles are
    the installation's): opened for Branch, it says it counts every network and names them, and
    Default's device opens in Default, never as a device of Branch (which has none of the
    name: a 404 before C1993's fix)."""

    def test_opened_for_branch_it_names_every_network_and_links_each_device_in_its_own(
            self, held):
        c = held["client"]
        html = c.get("/v2/credentials/profiles?list=Branch",
                     headers={"Accept": "text/html"}).get_data(as_text=True)
        assert "2 devices in every network (Branch, Default) due now" in _text(html), \
            _text(html)[:2000]
        hrefs = {unescape(h) for h in re.findall(
            rf'<a href="([^"]*/v2/device/{re.escape(THEIRS)}[^"]*)"', html)}
        assert hrefs, f"no link to {THEIRS} on the page"
        for h in hrefs:
            assert dict(parse_qsl(urlsplit(h).query)).get("list") == "Default", hrefs
            r = c.get(h, headers={"Accept": "text/html"})
            assert r.status_code == 200 and THEIRS in _text(r.get_data(as_text=True)), \
                (h, r.status_code)
        # What the summary names is the rotation's own reading: every network it counted.
        from modules.nsot import scheduled_rotation

        assert scheduled_rotation.page_view()["networks"] == ["Branch", "Default"]
