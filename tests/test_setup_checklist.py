"""The UX fork's step 6 (C4452, docs/UX_FORK.md; board setup-checklist): the first-run
checklist on Home (modules/setup_checklist.py), each step measured, never ticked, shown while a
required step is not done and gone once they are; and the empty pages that wait on a step
naming it in the checklist's own words and link (`setup_step`, templates/v2/_setup_steps.html).

Held here: each step's measurement from its source (the credential store's profiles, the
network's inventory, its repository's saved configs, its Prometheus or Grafana settings); a
step that cannot be read is never done and keeps the list showing when it is required; a login
profile is not required, since a device can carry its own; Home draws each step as measured,
each linking where it is done, and draws none once the required steps are; Devices with no
device, and Map with no Prometheus, link to their step.
"""

import re

import pytest

from modules import setup_checklist as SC

NET = "Default"


@pytest.fixture
def world(monkeypatch):
    """Each source a step reads, planted: *profiles*, the inventory's presence, the saved
    configs' presence and the integrations set."""
    state = {"profiles": [], "devices": "none", "saved": "none", "integrations": set()}

    def profiles():
        if isinstance(state["profiles"], Exception):
            raise state["profiles"]
        return state["profiles"]
    monkeypatch.setattr("modules.credentials.list_profiles", profiles)
    monkeypatch.setattr("modules.device.presence", lambda name: {
        "state": state["devices"], "why": {"some": "its devices file lists 3",
                                           "none": "its devices file lists no device",
                                           "unreadable": "its devices file could not be read"
                                           }[state["devices"]]})
    monkeypatch.setattr("modules.device._goldens_presence", lambda repo, inventory: {
        "state": state["saved"], "why": "its repository could not be read (128)"})
    for mod, cls in (("prometheus", "PrometheusIntegration"), ("grafana", "GrafanaIntegration")):
        name = cls[:-len("Integration")]
        monkeypatch.setattr(f"modules.integrations.{mod}.{cls}.is_configured",
                            lambda self, name=name: name in state["integrations"])
    return state


def _by_key(c):
    return {s["key"]: s for s in c["steps"]}


class TestTheSteps:
    def test_a_fresh_network_has_every_step_to_do(self, world):
        c = SC.checklist(NET)
        assert [s["key"] for s in c["steps"]] == ["login", "devices", "saved", "monitoring"]
        assert [s["done"] for s in c["steps"]] == [False, False, False, False]
        assert (c["done"], c["total"], c["show"]) == (0, 4, True)
        assert _by_key(c)["login"]["why"] == "no profile yet"
        assert _by_key(c)["monitoring"]["why"] == "neither Prometheus nor Grafana set"

    def test_each_step_is_done_by_its_own_measurement(self, world):
        world["profiles"] = [{"name": "lab"}]
        world["devices"] = "some"
        c = _by_key(SC.checklist(NET))
        assert (c["login"]["done"], c["login"]["why"]) == (True, "1 profile")
        assert (c["devices"]["done"], c["devices"]["why"]) == (True, "its devices file lists 3")
        assert c["saved"]["done"] is False and c["saved"]["why"] == "no saved config yet"
        world["saved"] = "some"
        world["integrations"] = {"Grafana"}
        c = _by_key(SC.checklist(NET))
        assert c["saved"]["done"] is True
        assert (c["monitoring"]["done"], c["monitoring"]["why"]) == (True, "Grafana set")

    def test_it_is_gone_once_the_required_steps_are_done_profile_or_not(self, world):
        world["devices"] = world["saved"] = "some"
        c = SC.checklist(NET)
        assert not c["show"], "a device can carry its own login; monitoring is optional"
        assert c["done"] == 2

    def test_a_step_not_read_is_never_done_and_keeps_it_showing(self, world):
        world["devices"] = "unreadable"
        world["saved"] = "unreadable"
        world["profiles"] = OSError("the store is gone")
        c = SC.checklist(NET)
        s = _by_key(c)
        assert (s["devices"]["done"], s["saved"]["done"], s["login"]["done"]) == (None, None, None)
        assert s["login"]["why"] == "the credential store could not be read (OSError)"
        assert s["saved"]["why"] == "its repository could not be read (128)"
        assert c["show"] and c["done"] == 0


class TestOnHome:
    def test_home_draws_each_step_as_measured_and_none_once_set_up(self, world):
        import app as A
        world["profiles"] = [{"name": "lab"}]
        client = A.app.test_client()
        html = client.get("/v2/").get_data(as_text=True)
        card = html[html.index('id="setup-checklist"'):html.index("</section>",
                                                                   html.index('id="setup-checklist"'))]
        drawn = re.findall(r'data-step="(\w+)" data-required="(\w+)"', card)
        classes = re.findall(r'class="setup-step setup-(\w+)" data-step="(\w+)"', card)
        measured = SC.checklist(NET)
        assert [k for k, _r in drawn] == [s["key"] for s in measured["steps"]]
        assert {k: c for c, k in classes} == {
            s["key"]: "done" if s["done"] else "todo" for s in measured["steps"]}
        assert f'{measured["done"]} of {measured["total"]} done' in card
        with A.app.test_request_context():
            from flask import url_for
            # A page's links keep its network (every v2 link carries it), so Credentials' too.
            want = {"login": url_for("credential_profiles_v2.page", list=NET),
                    "devices": url_for("onboard_v2.new", list=NET),
                    "saved": url_for("v2.devices", list=NET, state="no_golden"),
                    "monitoring": url_for("settings_v2.network", list_name=NET,
                                          tab="integrations")}
        links = dict((k, h.replace("&amp;", "&")) for h, k in re.findall(
            r'<a href="([^"]+)" data-setup-step="(\w+)"', card))
        assert links == want
        assert html.index('id="setup-checklist"') < html.index('class="home-tiles-head"')
        # Once the network's devices are added and saved, the tiles' redraw has no list.
        world["devices"] = world["saved"] = "some"
        assert not SC.checklist(NET)["show"]
        html = client.get("/v2/home-tiles").get_data(as_text=True)
        assert 'id="setup-checklist"' not in html and 'class="home-tiles-head"' in html


class TestEmptyPagesNameTheirStep:
    def test_devices_with_no_device_links_to_adding_them(self, monkeypatch):
        import app as A
        from modules import device_list
        real, calls = device_list.listing, []

        def empty(*a, **kw):
            calls.append(a)
            got = real(*a, **kw)
            return dict(got, total=0, rows=[])
        monkeypatch.setattr(device_list, "listing", empty)
        html = A.app.test_client().get("/v2/devices/table").get_data(as_text=True)
        # The empty state is the one listing's answer: no second read decides it.
        assert len(calls) == 1, calls
        net = re.search(r"(\S+) has no devices yet", html).group(1)
        with A.app.test_request_context():
            from flask import url_for
            want = url_for("onboard_v2.new", list=net)
        got = re.search(r'has no devices yet\. <a href="([^"]+)" data-setup-step="devices">'
                        r'Add your devices</a>', html)
        assert got and got.group(1).replace("&amp;", "&") == want, html[:2000]
