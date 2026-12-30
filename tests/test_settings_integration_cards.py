"""Settings › Integrations, each integration a card that says whether it works (the UX fork's
step 11b, board settings-integrations, self-signed under the Phase 7 mode on the interface
proposal the operator approved 2026-12-03: "Each integration is a card showing Connected, Not
set up or Failing with one button; its fields open only when you set it up").

- The integrations reader probes each network's own configuration of an integration once, as it
  probes Default's (`integration_health.read`'s ``configs``), so the top bar and Needs attention
  read what they read before.
- Each Integrations card is one line: where its values come from, its answer from that stored
  value (`settings_page.health`) and one button (Change, Fix, Set up); its switch and fields
  open under it. No card asks a service while the page draws.

Fed by the settings tests' four networks (tests/test_settings_v2.py, `networks`): Default sets
Grafana and Loki; Branch has its own Grafana; Remote is standalone with its own Prometheus and
Loki inherited; Lab-3 inherits everything.
"""

import dataclasses
import os
import re
from html import unescape

import pytest

from modules import list_settings as L
from modules import reader_job as R
from modules import settings_page as S
from modules.readers import integration_health as IH
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture)

T0 = 1_790_000_000.0
CALLS = []


def fake(name, label, answers):
    """A registered integration whose probe answers by the network it is built for (``""``,
    Default's configuration), recording each probe."""
    class C:
        def __init__(self, list_name=""):
            self.list_name = list_name

        def status(self):
            CALLS.append((name, self.list_name))
            state, message = answers.get(self.list_name, ("not_configured", ""))
            return {"ok": True, "state": state, "label": label, "message": message}
    C.name, C.label = name, label
    return C


REG = {"grafana": fake("grafana", "Grafana", {
           "": ("up", "Grafana 10.4"),
           "Branch": ("down", "could not connect to http://192.0.2.60:3000: connection refused")}),
       "prometheus": fake("prometheus", "Prometheus", {"Remote": ("up", "Prometheus 2.45")}),
       "loki": fake("loki", "Loki", {"": ("up", "ready")}),
       "kea": fake("kea", "Kea", {}),
       "s3": fake("s3", "S3 archive", {}),
       "monitoring_profile": fake("monitoring_profile", "Monitoring profile", {})}


def _store():
    """The integrations reader's stored value, its probes the fakes'."""
    CALLS.clear()
    return R.run_once(dataclasses.replace(IH.READER, read=lambda: IH.read(REG, controllers=[])),
                      clock=lambda: T0)


def _files(n):
    out = []
    for root, _dirs, names in os.walk(n["dir"]):
        for name in names:
            p = os.path.join(root, name)
            st = os.stat(p)
            out.append((p, st.st_size, st.st_mtime_ns))
    return sorted(out)


def _cards(n, network):
    """``{group: (answer, button, why, open)}`` as the page draws its Integrations cards."""
    r = n["client"].get(f"/v2/settings/network/{network}?tab=integrations")
    assert r.status_code == 200
    return _read(unescape(r.get_data(as_text=True)))


def _read(html):
    out = {}
    for m in re.finditer(r'<section class="card set-card[^"]*" id="card-([a-z_0-9]+)".*?</section>',
                         html, re.S):
        sec = m.group(0)
        fold = re.search(r'<details class="set-fold"[^>]*>', sec)
        if not fold:
            out[m.group(1)] = None
            continue
        head = sec[sec.index("<summary"):sec.index("</summary>")]
        answer = re.search(r'<span class="badge badge-[a-z]+"[^>]*>([^<]+)</span>', head).group(1)
        button = re.search(r'<span class="set-fold-shut">([^<]+)</span>', head).group(1)
        why = re.search(r'<span class="set-why[^"]*">([^<]+)</span>', head)
        out[m.group(1)] = (answer, button, why.group(1) if why else "", " open" in fold.group(0))
    return out


class TestTheReader:
    def test_each_network_s_own_configuration_is_probed_once(self, networks):
        CALLS.clear()          # C4629: the probes of this read alone, never an earlier test's
        v = IH.read(REG, controllers=[])
        assert {k: sorted(c) for k, c in v["configs"].items()} == {
            "grafana": ["branch"], "monitoring_profile": ["remote"], "prometheus": ["remote"]}
        assert v["configs"]["grafana"]["branch"]["state"] == "down"
        assert v["configs"]["grafana"]["branch"]["network"] == "Branch"
        # Lab-3 inherits everything: Default's probe answers for it, never one of its own.
        assert not [c for c in CALLS if c[1] == "Lab-3"]
        assert sorted(c for c in CALLS if c[1]) == [
            ("grafana", "Branch"), ("monitoring_profile", "Remote"), ("prometheus", "Remote")]

    def test_default_s_answers_are_what_the_top_bar_and_needs_attention_read(self, networks):
        v = IH.read(REG, controllers=[])
        assert {i["name"]: i["state"] for i in v["integrations"]} == {
            "grafana": "up", "prometheus": "not_configured", "loki": "up",
            "kea": "not_configured", "s3": "not_configured",
            "monitoring_profile": "not_configured"}
        assert v["counts"] == {"up": 2, "down": 0, "refused": 0, "not_configured": 4}

    def test_a_network_store_that_cannot_be_read_is_said_never_guessed(self, networks):
        (networks["dir"] / "lists" / "branch" / "settings.json").write_text("{not json")
        v = IH.read(REG, controllers=[])
        assert "configs" not in v and "could not be listed" in v["configs_error"]
        assert {i["name"] for i in v["integrations"]} == set(REG), "Default's are still read"

    def test_c972_history_s_probe_is_of_the_prometheus_its_network_reads(self, networks):
        """History's "what the probe last said" of Prometheus is the network's own
        configuration's answer, never Default's for every network (C972): Remote's own
        Prometheus is up while Default has none."""
        from modules import history_promq
        _store()
        assert history_promq._probe("Remote")["state"] == "up"
        assert history_promq._probe("Lab-3")["state"] == "not_configured", "it inherits Default's"
        assert history_promq._probe(L.DEFAULT_LIST)["state"] == "not_configured"


class TestTheCards:
    def test_each_card_says_whether_it_works_with_one_button(self, networks, monkeypatch):
        from modules.integrations import REGISTRY

        _store()
        before = _files(networks)
        CALLS.clear()
        # Every registered client's probe recorded too: a card that asked one would be seen.
        for name, cls in REGISTRY.items():
            for method in ("status", "test_connection"):
                monkeypatch.setattr(cls, method, lambda self, _n=name: CALLS.append(_n))
        branch = _cards(networks, "Branch")
        assert branch["grafana"] == (
            "Failing", "Fix",
            "Could not connect to http://192.0.2.60:3000: connection refused", False)
        assert branch["loki"] == ("Connected", "Change", "", False)
        assert branch["prometheus"] == ("Not set up", "Set up", "", False)
        assert branch["kea"] == ("Not set up", "Set up", "", False)
        assert branch["grafana_roles"] == ("Not set up", "Set up", "", False)
        remote = _cards(networks, "Remote")
        assert remote["prometheus"] == ("Connected", "Change", "", False)
        assert remote["loki"] == ("Connected", "Change", "", False)
        assert remote["grafana"] == ("Not set up", "Set up", "", False)
        default = _cards(networks, "Default")
        assert default["grafana"] == ("Connected", "Change", "", False)
        assert default["prometheus"] == ("Not set up", "Set up", "", False)
        # A connected answer says when it was checked, on hover.
        html = networks["client"].get("/v2/settings/network/Branch").get_data(as_text=True)
        loki = html[html.index('id="card-loki"'):]
        assert re.search(r'<span class="badge badge-ok" title="checked [^"]+">Connected</span>',
                         loki[:loki.index("</summary>")])
        # The Network tab's cards configure no service: none is folded.
        network = _read(unescape(networks["client"].get(
            "/v2/settings/network/Branch?tab=network").get_data(as_text=True)))
        assert network and set(network.values()) == {None}
        assert CALLS == [], "no card asks a service while the page draws"
        assert _files(networks) == before

    def test_nothing_checked_yet_is_said_never_drawn_as_working(self, networks):
        before = _files(networks)
        branch = _cards(networks, "Branch")
        assert branch["grafana"][:2] == ("Not checked yet", "Change")
        assert branch["grafana"][2] == "Its reader has not run yet"
        assert branch["kea"] == ("Not set up", "Set up", "", False), "nothing to check"
        assert _files(networks) == before

    def test_a_save_draws_the_card_open_and_new_values_not_checked_yet(self, networks):
        """Save changes Branch's own Grafana: the card answers in place, open, and the last
        check (of the old address) is never shown as the new address's answer."""
        from tests.test_settings_v2 import _save

        _store()
        r, html = _save(networks, "Branch", "grafana", {"grafana_url": "http://192.0.2.61:3000"})
        assert r.status_code == 200 and "Grafana saved" in html
        answer, button, why, opened = _read(html)["grafana"]
        assert (answer, button, opened) == ("Not checked yet", "Change", True)
        assert why == "Its values changed after Mercury's last check; Mercury checks every minute"
        _store()
        assert _cards(networks, "Branch")["grafana"][0] == "Failing", "the next check answers"

    def test_a_switch_to_its_own_is_not_checked_until_the_next_check(self, networks):
        from tests.test_settings_v2 import _form

        _store()
        prev = networks["client"].get(
            "/v2/settings/network/Lab-3/group/loki/switch?to=own").get_data(as_text=True)
        r = networks["client"].post("/v2/settings/network/Lab-3/group/loki/switch",
                                    data=dict(_form(prev), loki_url="http://192.0.2.80:3100"))
        assert r.status_code == 200
        answer, _button, why, opened = _read(unescape(r.get_data(as_text=True)))["loki"]
        assert (answer, opened) == ("Not checked yet", True)
        assert "set after Mercury's last check" in why
        assert L.resolve("Lab-3", "loki_url") == ("http://192.0.2.80:3100", L.SET_HERE)
        _store()
        assert ("loki", "Lab-3") in CALLS, "the next check asks Lab-3's own Loki"
        assert _cards(networks, "Lab-3")["loki"][0] == "Not set up", "and answers for it"

    def test_a_switch_to_not_applicable_says_so(self, networks):
        from tests.test_settings_v2 import _form

        _store()
        prev = networks["client"].get(
            "/v2/settings/network/Lab-3/group/kea/switch?to=not_applicable").get_data(as_text=True)
        r = networks["client"].post("/v2/settings/network/Lab-3/group/kea/switch",
                                    data=dict(_form(prev), reason="addresses come from the ISP"))
        assert r.status_code == 200
        assert _read(unescape(r.get_data(as_text=True)))["kea"] == (
            "Not applicable", "Change", "", True)
        assert _cards(networks, "Lab-3")["kea"] == ("Not applicable", "Change", "", False)


@pytest.mark.parametrize("state,words,button", [
    ("up", "Connected", "Change"), ("down", "Failing", "Fix"), ("refused", "Failing", "Fix"),
    ("not_configured", "Not set up", "Set up")])
def test_each_probe_state_is_one_answer(networks, state, words, button):
    from modules import integration_groups as IG

    c = S.one_card("Default", "loki")
    held = {"value": {"integrations": [{"name": "loki", "state": state, "message": "",
                                        "values": IG.fingerprint("loki", "Default")}]},
            "at": "2026-12-05T00:00:00Z", "why": ""}
    h = S.health("Default", c, held)
    assert (h["words"], h["button"]) == (words, button)
    if state == "refused":
        assert h["why"] == "it refuses its credential"
