"""Who sees AI amounts (C1953 part 3; PHASE8_PLAN 18.3 rule 10d; boards AI1 to AI3, decision
6; modules/ai/amounts.py). Through the real chip and spend panel routes, the network card's
real Save, the real settings files and the real admin right; only the provider key's presence
is planted.

Each test holds one purpose:
- the switch, saved on through the network's card, hides every amount from a viewer the admin
  right does not name (the chip's colour and "on", never a figure; every other amount
  "(amount hidden)"; the panel saying so), and saved off shows them again;
- Settings › AI says who sees the chosen network's amounts and links to the switch's card;
- an admin of that network still sees them;
- with the admin right naming nobody, every verified person holds it, so nothing is hidden;
- the choice is each network's own: one network's switch hides nothing on another;
- a choice that cannot be read hides them;
- only `money.usd`'s shape is an amount: a "$" in a hash or a command's word is left.
"""
import re
from html import unescape

import pytest

from tests.conftest import TEST_PERSON
from tests.test_ai_spend_v2 import CHIP, PANEL, _chip, _spent, spend  # noqa: F401
from tests.test_settings_ai_v2 import ai  # noqa: F401 (the fixture spend builds on)
from tests.test_settings_v2 import _form as _switch_form
from tests.test_settings_v2 import loaded_of
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

OTHER = "someone-else@example.com"
GROUP = "ai_amounts_admins_only"
CARD = "/v2/settings/network/{}/group/" + GROUP
AI_TAB = "/v2/settings/installation?tab=ai"


class _Amounts:
    """`modules.ai.amounts`, imported when a test reads it, so the file collects without it."""

    def __getattr__(self, name):
        from modules.ai import amounts as module
        return getattr(module, name)


amounts = _Amounts()


def _get(w, path):
    r = w.client.get(path, headers={"HX-Request": "true"})
    assert r.status_code == 200, path
    return unescape(r.get_data(as_text=True))


def _admins(*names):
    from modules.settings_schema import write_settings
    assert write_settings({"access_rights": {"admin": list(names)}}, actor="test")["ok"]


def _form(w, network, on):
    """What the network's card sends on Save: the switch, and what the card drew."""
    raw = w.client.get(CARD.format(network)).get_data(as_text=True)
    return {GROUP: "on" if on else "off", "loaded": loaded_of(raw)}


def _figures(html):
    return amounts.AMOUNT.findall(html)


def test_the_switch_on_hides_every_amount_from_a_non_admin_and_off_shows_them(spend):
    _spent(1.25)
    _admins(OTHER)
    assert _chip(_get(spend, CHIP))["short"] == "$1.25"
    r = spend.client.post(CARD.format("Default") + "/save", data=_form(spend, "Default", True))
    assert r.status_code == 200, r.get_data(as_text=True)[:400]
    c = _chip(_get(spend, CHIP))
    # The colour still says how near the day cap ($1.50) today's spend is; no figure anywhere.
    assert (c["level"], c["state"], c["short"]) == ("red", "on", "on")
    assert c["text"] == "on · 0 background on", c
    assert "admins only" in c["title"] and "admins only" in c["label"]
    assert not _figures(c["title"] + c["label"] + c["text"])
    panel = _get(spend, PANEL)
    assert _figures(panel) == [] and amounts.HIDDEN in panel, panel
    assert "Amounts are shown to admins on network Default." in panel
    r = spend.client.post(CARD.format("Default") + "/save", data=_form(spend, "Default", False))
    assert r.status_code == 200
    assert _chip(_get(spend, CHIP))["short"] == "$1.25"
    assert amounts.HIDDEN not in _get(spend, PANEL)


def test_settings_ai_says_who_sees_amounts_and_links_to_the_switch(spend):
    """Board AI3 draws the choice on Settings › AI; it is set on the network's own card."""
    line = re.compile(r'<p class="ai-amounts small" id="ai-amounts" data-admins-only="(on|off)">'
                      r'(.*?)</p>', re.S)
    m = line.search(_get(spend, AI_TAB))
    assert m and m.group(1) == "off" and "everyone who can make AI calls" in m.group(2)
    href = re.search(r'<a href="([^"]+)">Change on Settings › Default › Network, '
                     r'AI: amounts to admins only</a>', m.group(2))
    assert href and href.group(1).startswith("/v2/settings/network/Default"), m.group(2)
    assert href.group(1).endswith("#card-" + GROUP), href.group(1)
    assert f'id="card-{GROUP}"' in _get(spend, href.group(1).split("#")[0])
    _admins(OTHER, TEST_PERSON)
    r = spend.client.post(CARD.format("Default") + "/save", data=_form(spend, "Default", True))
    assert r.status_code == 200
    m = line.search(_get(spend, AI_TAB))
    assert m.group(1) == "on" and "admins only (2 named)" in m.group(2), m.group(2)


def test_an_admin_of_that_network_still_sees_them(spend):
    _spent(0.42)
    _admins(OTHER, TEST_PERSON)
    r = spend.client.post(CARD.format("Default") + "/save", data=_form(spend, "Default", True))
    assert r.status_code == 200
    assert _chip(_get(spend, CHIP))["short"] == "$0.42"
    assert "$0.42" in _get(spend, PANEL)


def test_the_switch_on_with_no_admin_named_hides_nothing(spend):
    """A right naming nobody is every verified person's (`identity.holds`)."""
    _spent(0.42)
    _admins()
    r = spend.client.post(CARD.format("Default") + "/save", data=_form(spend, "Default", True))
    assert r.status_code == 200
    assert _chip(_get(spend, CHIP))["short"] == "$0.42"


def test_the_choice_is_each_networks_own(spend):
    _spent(0.42)
    _admins(OTHER)
    # Branch takes the group from Default, so its own switch is made Branch's own first, with
    # the value on, through the switch's preview and confirm (as a person presses them).
    prev = spend.client.get(CARD.format("Branch") + "/switch?to=own").get_data(as_text=True)
    form = _switch_form(prev)
    form.update({"to": "own", GROUP: "on"})
    r = spend.client.post(CARD.format("Branch") + "/switch", data=form)
    assert r.status_code == 200, " ".join(re.sub(r"<[^>]+>", " ", r.get_data(as_text=True))
                                          .split())
    assert _chip(_get(spend, CHIP))["short"] == "$0.42"
    assert _chip(_get(spend, CHIP + "?list=Branch"))["short"] == "on"


def test_a_choice_that_cannot_be_read_hides_them(networks, monkeypatch):  # noqa: F811
    from modules import list_settings

    def unreadable(*_a, **_k):
        raise OSError("the network's settings file cannot be read")
    _admins(OTHER)
    monkeypatch.setattr(list_settings, "value", unreadable)
    assert amounts.admins_only("Default") is True
    assert amounts.seen("Default", TEST_PERSON) is False
    assert amounts.seen("Default", OTHER) is True


@pytest.mark.parametrize("text,left", [
    ("username a secret 9 $9$Abc.def/ghi", True),
    ("interface $interface", True),
    ("a share of $12.3 and $5", True),
    ("today $0.42", False),
    ("a month of $1,234.56", False),
    ("a call of $0.0042.", False),
    ("answered, $0.00123", False),
    ("a refund of -$3.00", False),
    ("a version $1.50.3", True),
])
def test_only_moneys_shape_is_an_amount(text, left):
    got, n = amounts.hide(text)
    assert (got == text) is left and (n == 0) is left, got
    if not left:
        assert amounts.HIDDEN in got and not re.search(r"\$\d", got), got
