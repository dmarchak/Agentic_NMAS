"""Settings › Installation › Access and identity's Approval rights card (C3776;
modules/approval_rights.py): who holds the self-healing and admin rights is read and changed on
a screen, one person at a time, through the one chokepoint (`identity.right_refusal`), and no
press can take from the presser the right to undo it."""

import re

import pytest

from tests.conftest import TEST_PERSON
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

ALEX = "alex@example.invalid"
SAM = "sam@other.example.invalid"
CARD = "/v2/settings/installation/approval-rights"


@pytest.fixture
def card(networks):  # noqa: F811
    """The card's client, with two people Mercury has met (their first visit kept a zone)."""
    from modules import time_zones

    for who in (ALEX, SAM):
        time_zones.set_zone(who, "UTC", by=who, actor_verified="access", source="browser")
    return networks


def _rights():
    from modules.settings_schema import get_setting
    return get_setting("access_rights", {}) or {}


def _html(card):
    return card["client"].get(CARD).get_data(as_text=True)


def _drawn(html, right):
    row = html.split(f'data-right="{right}"', 1)[1]
    return re.search(r'name="drawn" value="([0-9a-f]+)"', row).group(1)


def _press(card, right, who, change="give", drawn=None):
    from modules import display_names

    r = card["client"].post(CARD + "/save", headers={"HX-Request": "true"}, data={
        "right": right, "person": display_names.person_key(who), "change": change,
        "drawn": drawn or _drawn(_html(card), right)})
    return r, r.get_data(as_text=True)


class TestTheCard:
    def test_unset_says_every_verified_person_and_offers_the_people_met(self, card):
        html = _html(card)
        assert html.count("every verified person</span>") == 2, html
        healing = html.split('data-right="self_healing"', 1)[1].split("</tr>", 1)[0]
        admin = html.split('data-right="admin"', 1)[1].split("</tr>", 1)[0]
        assert ">alex</option>" in healing and ">sam</option>" in healing
        assert "test-person (you)</option>" in admin and ">alex</option>" not in admin, \
            "the admin right's first holder is the person pressing"
        assert ALEX not in html, "a person is chosen by name, their identity never on the page"
        # The choice as the card carries it, pressed: the right is that person's.
        key = re.search(r'<option value="([0-9a-f]+)">sam</option>', healing).group(1)
        r = card["client"].post(CARD + "/save", data={
            "right": "self_healing", "person": key, "change": "give",
            "drawn": _drawn(html, "self_healing")}, headers={"HX-Request": "true"})
        assert r.status_code == 200 and _rights() == {"self_healing": [SAM]}

    def test_a_right_given_is_held_by_that_person_only_and_recorded(self, card):
        from modules import identity
        from modules.installation_settings import changes

        r, html = _press(card, "self_healing", ALEX)
        assert r.status_code == 200 and "alex now holds the Self-healing right" in html, html
        assert "and nobody else does" in html
        assert r.headers["X-NMAS-Invalidates"] == "posture,settings"
        assert _rights() == {"self_healing": [ALEX]}
        who = {"actor_verified": "access", "person": True}
        assert identity.right_refusal("self_healing", actor=ALEX, **who) == ""
        assert "does not hold the self-healing right" in identity.right_refusal(
            "self_healing", actor=SAM, **who)
        (row,) = changes(kinds=("approval_right",))["rows"]
        assert (row["person"], row["right"], row["change"], row["actor"], row["holders"]) == (
            ALEX, "self_healing", "given", TEST_PERSON, [ALEX])

    def test_the_last_holder_removed_opens_it_to_everyone_and_the_button_says_so(self, card):
        _press(card, "self_healing", ALEX)
        html = _html(card)
        assert "Open to everyone" in html and ">Remove<" not in html
        r, html = _press(card, "self_healing", ALEX, change="take")
        assert "names nobody now, so every verified person holds it" in html
        assert _rights() == {}

    def test_one_right_changed_leaves_the_other(self, card):
        _press(card, "admin", TEST_PERSON)
        _press(card, "self_healing", SAM)
        _press(card, "self_healing", ALEX)
        assert _rights() == {"admin": [TEST_PERSON], "self_healing": [ALEX, SAM]}
        assert ">Remove<" in _html(card)

    def test_it_counts_the_fixes_each_person_set_automatic(self, card, monkeypatch):
        from modules.nsot import saved_plans as S

        auto = {"kind": "script", "mode": "auto", "promoted_by": ALEX}
        monkeypatch.setattr(S, "read", lambda: {"plans": {
            "a": auto, "b": dict(auto, promoted_by=SAM), "c": auto,
            "d": dict(auto, mode="dry_run"), "e": dict(auto, retired={"by": SAM}),
            "f": dict(auto, promoted_by="ai:fixit")}})
        assert S.automatic_by() == {ALEX: 2, SAM: 1}
        assert "Set Automatic now: 2 by alex, 1 by sam." in _html(card)
        r, html = _press(card, "self_healing", SAM)
        assert r.status_code == 200 and _rights() == {"self_healing": [SAM]}
        assert "2 by alex (stopped)" in html and "1 by sam (stopped)" not in html
        monkeypatch.setattr(S, "read", lambda: {"plans": {}, "unreadable": "ValueError"})
        assert "which ones run by themselves is not known" in _html(card)


class TestWhatItRefuses:
    def test_a_person_without_the_admin_right_reads_it_and_changes_nothing(self, card):
        from modules.settings_schema import write_settings

        drawn = _drawn(_html(card), "self_healing")
        assert write_settings({"access_rights": {"admin": [ALEX]}})["ok"]
        html = _html(card)
        assert "You can read this card and not change it" in html and "<form" not in html
        r, html = _press(card, "self_healing", SAM, drawn=drawn)
        assert r.status_code == 409 and "does not hold the admin right" in html
        assert _rights() == {"admin": [ALEX]}

    def test_the_first_admin_named_is_the_person_pressing(self, card):
        r, html = _press(card, "admin", ALEX)
        assert r.status_code == 409 and "name yourself first" in html and _rights() == {}

    def test_an_admin_never_removes_themselves_while_another_holds_it(self, card):
        _press(card, "admin", TEST_PERSON)
        _press(card, "admin", ALEX)
        assert 'disabled title="Another holder of the Admin right removes you' in _html(card)
        r, html = _press(card, "admin", TEST_PERSON, change="take")
        assert r.status_code == 409 and "removes you, not you" in html
        assert _rights() == {"admin": [ALEX, TEST_PERSON]}

    def test_a_card_drawn_before_another_change_is_refused(self, card):
        drawn = _drawn(_html(card), "self_healing")
        _press(card, "self_healing", ALEX)
        r, html = _press(card, "self_healing", SAM, drawn=drawn)
        assert r.status_code == 409 and "changed since this card was drawn" in html
        assert _rights() == {"self_healing": [ALEX]}

    def test_a_person_mercury_has_not_met_is_refused(self, card):
        r, html = _press(card, "self_healing", "nobody@example.invalid")
        assert r.status_code == 409 and "nobody Mercury has met" in html and _rights() == {}

    def test_a_service_changes_nothing(self, card, monkeypatch):
        from tests.test_display_names import _as

        drawn = _drawn(_html(card), "self_healing")
        _as(monkeypatch, "service:backup", kind="service")
        r, html = _press(card, "self_healing", ALEX, drawn=drawn)
        assert r.status_code in (403, 409) and _rights() == {}, html
