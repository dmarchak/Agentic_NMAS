"""Settings: an inherited value says where it comes from, with Override (the UX fork's step 11c,
board settings-inherited, self-signed under the Phase 7 mode on the interface proposal the
operator approved 2026-12-03: "An inherited value says "from Default · Override" where it is
drawn, instead of being a separate layer to choose").

- A network's card whose group takes Default's values (or nothing's) draws each value with
  where it came from and **Override**, which opens the switch to its own at that value: the
  preview, today's, with that field focused and every field starting from Default's value.
- The group's other choices are links at the card's foot; the three-way row is gone. A group
  that is the network's own, not applicable or not configured has no Override: its values are
  not Default's.
- Default's own cards have neither: Default inherits from nothing.

Fed by the settings tests' four networks (tests/test_settings_v2.py, `networks`): Default sets
Grafana and Loki; Branch has its own Grafana; Remote is standalone with its own Prometheus and
Loki inherited; Lab-3 inherits everything.
"""

import re
from html import unescape

from modules import list_settings as L
from modules.settings_scope import group_keys
from tests.test_settings_integration_cards import _files
from tests.test_settings_v2 import _card, _form, networks  # noqa: F401 (the fixture)


def _page(n, network, tab="integrations"):
    r = n["client"].get(f"/v2/settings/network/{network}?tab={tab}")
    assert r.status_code == 200
    return r.get_data(as_text=True)


def _overrides(card):
    """``{field key: (origin words, href)}`` for each value the card draws with Override."""
    out = {}
    for dd in re.findall(r"<dd>(.*?)</dd>", card, re.S):
        m = re.search(r'<a class="set-over"[^>]*href="([^"]+)"[^>]*>Override</a>', dd)
        if m:
            href = unescape(m.group(1))
            key = re.search(r"focus=(\w+)", href).group(1)
            origin = re.search(r'<span class="set-origin">([^<]*)</span>', dd)
            out[key] = (origin.group(1) if origin else "", href)
    return out


def _others(card):
    """``{choice: (words, href)}`` for the links at the card's foot."""
    foot = re.search(r'<div class="set-other"[^>]*>(.*?)</div>', card, re.S)
    if not foot:
        return {}
    return {to: (words, unescape(href)) for to, href, words in re.findall(
        r'data-to="(\w+)" href="([^"]+)"[^>]*>([^<]*)</a>', foot.group(1))}


def _focused(html):
    """The fields a preview draws focused."""
    return re.findall(r'<(?:input|select|textarea) id="f-(\w+)"[^>]*\sautofocus', html)


TITLES = {"inherit": "{label}: inherit from Default for {net}",
          "own": "Make {label} {net}&#39;s own",
          "not_applicable": "{label}: not applicable for {net}"}


class TestTheCard:
    def test_an_inherited_value_says_from_default_with_override_at_that_value(self, networks):
        before = _files(networks)
        card = _card(_page(networks, "Lab-3"), "loki")
        over = _overrides(card)
        assert set(over) == set(group_keys("loki")), over
        assert over["loki_url"][0] == "from Default", over
        assert "http://192.0.2.10:3100" in card
        # Each Override opens the switch to its own at its own value, and saves nothing.
        for key, (_words, href) in over.items():
            assert href == f"/v2/settings/network/Lab-3/group/loki/switch?to=own&focus={key}"
            prev = networks["client"].get(href).get_data(as_text=True)
            assert TITLES["own"].format(label="Loki", net="Lab-3") in prev
            assert _focused(prev) == [key], (key, _focused(prev))
        assert _files(networks) == before, "Override saved something"
        assert L.resolve("Lab-3", "loki_url") == ("http://192.0.2.10:3100", L.INHERITED)

    def test_the_other_choices_are_links_at_the_foot_and_the_row_is_gone(self, networks):
        before = _files(networks)
        html = _page(networks, "Lab-3")
        loki = _card(html, "loki")
        assert 'class="seg-btn' not in loki and "set-choice" not in html
        # Inheriting: its own is Override's, so the foot offers only not applicable.
        assert {k: w for k, (w, _h) in _others(loki).items()} == {
            "not_applicable": "Not applicable…"}
        grafana = _card(_page(networks, "Branch"), "grafana")
        assert _overrides(grafana) == {}, "Branch's own values are not Default's"
        assert {k: w for k, (w, _h) in _others(grafana).items()} == {
            "inherit": "Inherit from Default…", "not_applicable": "Not applicable…"}
        # Each link opens its own switch's preview, and saves nothing.
        for net, label, links in (("Lab-3", "Loki", _others(loki)),
                                  ("Branch", "Grafana", _others(grafana))):
            for to, (_words, href) in links.items():
                prev = networks["client"].get(href).get_data(as_text=True)
                assert TITLES[to].format(label=label, net=net) in prev, (net, to)
        assert _files(networks) == before, "a choice's link saved something"

    def test_the_fleet_dashboard_says_it_is_never_defaults_in_a_card_that_inherits(self, networks):
        """C2324: Default's fleet dashboard names Default's devices, so an inheriting network's
        Grafana dashboards card draws its fleet field unset and never Default's, with Override,
        while the device dashboard beside it is Default's."""
        assert L.write("Default", {"grafana_fleet_dashboard_uid": "default-fleet",
                                   "grafana_device_dashboard_uid": "nmas-device"})["ok"]
        card = _card(_page(networks, "Lab-3"), "grafana_roles")
        over = _overrides(card)
        assert over["grafana_device_dashboard_uid"][0] == "from Default", over
        assert unescape(over["grafana_fleet_dashboard_uid"][0]) == (
            "not set here, and never taken from Default (Default's names Default's devices): "
            "Override sets Lab-3's own"), over
        assert "default-fleet" not in card and "nmas-device" in card
        text = unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", card)))
        assert "Every value here but the one never Default's is Default's." in text
        assert L.resolve("Lab-3", "grafana_fleet_dashboard_uid") == ("", L.NEVER_DEFAULTS)

    def test_a_group_not_applicable_or_not_configured_has_no_override(self, networks):
        prev = networks["client"].get(
            "/v2/settings/network/Lab-3/group/kea/switch?to=not_applicable").get_data(as_text=True)
        assert networks["client"].post("/v2/settings/network/Lab-3/group/kea/switch", data=dict(
            _form(prev), reason="addresses come from the ISP here")).status_code == 200
        kea = _card(_page(networks, "Lab-3"), "kea")
        assert _overrides(kea) == {}
        assert {k: w for k, (w, _h) in _others(kea).items()} == {
            "inherit": "Inherit from Default…", "own": "Set its own…"}
        grafana = _card(_page(networks, "Remote"), "grafana")      # standalone: not configured
        assert _overrides(grafana) == {} and "Configure Grafana…" in grafana
        assert set(_others(grafana)) == {"inherit", "not_applicable"}

    def test_a_group_set_nowhere_offers_override_on_its_built_in_values(self, networks):
        before = _files(networks)
        html = _page(networks, "Lab-3", "network")
        cards = re.findall(r'<section class="card set-card[^"]*" id="card-(\w+)"', html)
        assert cards, "the Network tab draws its groups"
        g = cards[0]
        over = _overrides(_card(html, g))
        assert set(over) == set(group_keys(g)), (g, over)
        assert all(w.startswith("built-in default") for w, _h in over.values()), over
        key, (_w, href) = next(iter(over.items()))
        assert _focused(networks["client"].get(href).get_data(as_text=True)) == [key]
        assert _files(networks) == before, "Override saved something"

    def test_defaults_cards_have_neither(self, networks):
        before = _files(networks)
        html = _page(networks, "Default")
        for g in ("grafana", "loki", "kea"):
            card = _card(html, g)
            assert _overrides(card) == {} and _others(card) == {}, g
        assert _files(networks) == before, "Default's page wrote something"


class TestPressingOverride:
    def test_override_opens_its_own_at_that_value_seeded_from_default(self, networks):
        href = _overrides(_card(_page(networks, "Lab-3"), "loki"))["loki_url"][1]
        prev = networks["client"].get(href).get_data(as_text=True)
        assert "Make Loki Lab-3&#39;s own" in prev or "Make Loki Lab-3's own" in prev
        focused = re.findall(r'<(?:input|select|textarea) id="f-(\w+)"[^>]*\sautofocus', prev)
        assert focused == ["loki_url"], focused
        assert re.search(r'id="f-loki_url"[^>]*value="http://192.0.2.10:3100"', prev)
        assert L.resolve("Lab-3", "loki_url") == ("http://192.0.2.10:3100", L.INHERITED), \
            "pressing Override saved nothing"

    def test_confirming_it_makes_the_group_its_own_and_the_card_says_so(self, networks):
        href = _overrides(_card(_page(networks, "Lab-3"), "loki"))["loki_url"][1]
        prev = networks["client"].get(href).get_data(as_text=True)
        r = networks["client"].post("/v2/settings/network/Lab-3/group/loki/switch",
                                    data=dict(_form(prev), loki_url="http://192.0.2.80:3100"))
        assert r.status_code == 200, r.get_data(as_text=True)
        assert L.resolve("Lab-3", "loki_url") == ("http://192.0.2.80:3100", L.SET_HERE)
        card = _card(_page(networks, "Lab-3"), "loki")
        assert _overrides(card) == {}
        assert set(_others(card)) == {"inherit", "not_applicable"}

    def test_an_unknown_focus_focuses_nothing(self, networks):
        before = _files(networks)
        prev = networks["client"].get("/v2/settings/network/Lab-3/group/loki/switch"
                                      "?to=own&focus=nope").get_data(as_text=True)
        assert " autofocus" not in prev and 'id="f-loki_url"' in prev
        assert _files(networks) == before, "the preview saved something"
