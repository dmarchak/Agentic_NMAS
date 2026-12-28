"""Three defects the GUI research's inventory measured in today's pages
(docs/NSOT_GUI_RESEARCH.md Appendix A; the operator, 2026-09-29: fix them now,
whatever the layout becomes). Register C226 to C228.

* C226: a Settings control nothing read or saved (`#bgAgentEnabled`, a second
  "Background agent" switch beside the one that persists). Pinned as the CLASS:
  every control in the rendered Settings modal was referenced by the program
  that page assembled; since that modal left at 7.8 (2026-10-15), every control
  in v2's settings cards is a key its Save reads.
* C227: the device page loaded Bootstrap's CSS and bundle a second time, so
  every data-API handler was registered twice.
* C228: the empty device list said "Add one below." after Add Device was
  removed: its text must name a control the page has. Checked on v2's Devices page since
  P7-19 (2026-10-15); today's half, and C227's, left with today's pages at 7.8 (2026-10-17,
  P7-27).
"""

import os
import re

import pytest

from tests.test_device_v2 import lab  # noqa: F401 (the fixture: a list with two devices)
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


#: The settings cards' Saves: an Installation card's and a network group's (the records database
#: card and a network's inventory source have their own forms and their own tests).
_SAVES = re.compile(r'<form class="set-form"[^>]*action="/v2/settings/(?:installation/card/[^/"]+'
                    r'|network/[^/"]+/group/[^/"]+)/save".*?</form>', re.S)


def _unread(html: str, reads: set) -> tuple:
    """(controls, unread): every named input, select and textarea in the page's settings card
    forms, and those whose name the form's Save does not read."""
    names = []
    for form in _SAVES.findall(html):
        names += re.findall(r'<(?:input|select|textarea)\b[^>]*\bname="([^"]+)"', form)
    return names, sorted({n for n in names if n not in reads and not _a_table_cell_read(n)})


def _a_table_cell_read(name: str) -> bool:
    """A table setting's cell (C1052: Verify settle windows): read when the Save's own reader,
    `settings_page.form_value`, takes it into the setting's one value; a name it leaves out
    (a row or column it does not read) is unread like any other."""
    from modules.settings_page import TABLE_KEYS, form_value
    return any(form_value({name: "1"}, k) not in (None, "{}") for k in TABLE_KEYS)


def _saves_read() -> set:
    """What the settings Saves read: each Installation card's form (`installation_settings.
    form_keys`, the one list the card Save's route reads its form by: the card's fields, and on
    the AI card the No cap choice and its confirmations, C1861) and each network group's keys
    (`settings_scope.group_keys`), `loaded` (R17), and `drawn_origins`, each field's origin as
    the card drew it, which a network group's Save reads to name a moved field's (C1049)."""
    from modules import installation_settings as I
    from modules.settings_scope import group_keys, network_groups

    keys = {k for name in I.CARDS for k in I.form_keys(name)}
    keys |= {k for g in network_groups() for k in group_keys(g)}
    return keys | {"loaded", "drawn_origins"}


class TestEverySettingsControlIsRead:
    """C226, the class: a Settings control nothing read or saved. Today's Settings modal, where
    it was found, left at 7.8 (2026-10-15); its homes are v2's settings cards, each a form whose
    Save reads the card's own declared keys."""

    @pytest.fixture
    def pages(self, networks):
        out = ""
        for path in ("/v2/settings/installation", "/v2/settings/network/Default",
                     "/v2/settings/network/Default?tab=network"):
            out += networks["client"].get(path).get_data(as_text=True)
        return out

    def test_no_control_in_a_settings_card_is_read_by_nothing(self, pages):
        names, unread = _unread(pages, _saves_read())
        assert len(names) >= 30, f"the scan read the cards' controls ({len(names)})"
        assert unread == [], f"controls no Save reads: {unread}"

    def test_the_control_a_planted_unread_control_is_found(self, pages):
        # Planted in the first form the scan reads (the records card, which carries `loaded`
        # too since C813, is outside it, with its own tests).
        first = _SAVES.search(pages).group(0)
        planted = pages.replace(first, first.replace(
            '<input type="hidden" name="loaded"',
            '<input name="plantedDeadSwitch"><input type="hidden" name="loaded"', 1), 1)
        assert planted != pages
        _names, unread = _unread(planted, _saves_read())
        assert unread == ["plantedDeadSwitch"]
        # C1052: a table's cells count as read only as its reader takes them; a cell in a
        # column it does not read, planted beside the drawn ones, is unread.
        names, unread = _unread(pages, _saves_read())
        assert "verify_settle_windows.ospf.timeout" in names and unread == []
        planted = pages.replace(first, first.replace(
            '<input type="hidden" name="loaded"',
            '<input name="verify_settle_windows.ospf.hold"><input type="hidden" name="loaded"',
            1), 1)
        assert _unread(planted, _saves_read())[1] == ["verify_settle_windows.ospf.hold"]


# TestBootstrapLoadsOnce (C227: today's base supplied Bootstrap once) and
# TestTodaysListOpensTheDevicesV2Page (today's list's Manage opened the device's v2 page) left
# with today's index, its base and the vendored Bootstrap at 7.8 (2026-10-17, P7-27): no page
# loads Bootstrap (tests/test_csp.py holds every vendored file to a page that loads it), and `/`
# answers 302 to v2 (tests/test_no_new_v1_capability.py).


class TestTheEmptyListNamesAControlThatExists:
    def test_v2_s_empty_list_says_so_and_the_page_offers_add_device(self, lab, monkeypatch):
        """C228 on v2 (P7-19, 2026-10-15): the Devices page of a network with no device says
        so, names no control, and the page's head carries the way to add one, Add device…
        (onboarding). Today's empty list, held beside it until today's index left (7.8, P7-27),
        named v2's Add device… too."""
        from tests.test_device_capture_v2 import _left
        asked = []
        monkeypatch.setattr("modules.device.load_saved_devices",
                            lambda path=None: asked.append(path) or [])
        kept = _left(lab)
        r = lab["client"].get("/v2/devices")
        html = r.get_data(as_text=True)
        assert r.status_code == 200
        assert asked, "the page drew an empty list without reading the inventory"
        assert _left(lab) == kept, "drawing the empty list started a read or committed"
        notice = re.search(r'<p class="cov-head">(.*?)</p>', html, re.S)
        assert notice and "Lab has no devices yet." in notice.group(1), notice
        assert "below" not in notice.group(1) and "above" not in notice.group(1)
        assert re.search(r'<a class="btn" data-op="onboard" href="/v2/onboard/new[^"]*"[^>]*>'
                         r'Add device…</a>', html)
