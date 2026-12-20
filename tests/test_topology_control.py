"""C2027's last part (the operator, 2026-10-28): the controller and Mercury's own host in
Topology's weak points and what-if. Neither forwards traffic, so the fabric's own analysis leaves
them out (tests/test_sdn_topology_hosts.py); what they take with them is control. One question:
does the page say which switches lose their only controller, and only those?

The network is the captured one of tests/test_sdn_topology_hosts.py (Ryu's two switches, their
link and hosts); a second controller is the same capture under another name, a minimal edit."""
import copy
import json
import re

import pytest

from modules import topology_expected as TE
from modules import topology_page as P
from modules.readers.topology_graph import MANAGER
from tests.test_sdn_topology_hosts import _controller, _graph, _web

C1, C2 = "ctl:c1", "ctl:c2"


def graph(*controllers):
    g = _graph({"state": "read", "controllers": list(controllers)})
    return g["nodes"], g["layers"]["physical"]


def second(switches=None, url="198.51.100.7:8080"):
    """The same capture read by another controller, listing its first *switches* of it."""
    c = copy.deepcopy(_controller())
    c.update(name="c2", northbound=url)
    if switches is not None:
        c["switches"] = c["switches"][:switches]
    return c


def names(nodes):
    return sorted(P.label(k, nodes) for k, v in nodes.items() if v.get("sdn"))


class TestWhichSwitchesItAloneControls:
    def test_one_controller_is_the_only_one_of_every_switch(self):
        nodes, phys = graph(_controller())
        (c,) = P.control(nodes, phys)
        assert (c["key"], c["name"], len(c["switches"])) == (C1, "c1", 2)
        assert c["only"] == c["switches"]

    def test_a_switch_two_list_is_neither_s_alone(self):
        nodes, phys = graph(_controller(), second(switches=1))
        one, two = P.control(nodes, phys)
        assert (len(one["switches"]), len(one["only"])) == (2, 1)
        assert two["switches"] and two["only"] == []

    @pytest.mark.parametrize("northbound,here", [
        ("127.0.0.1:8080", True), ("[::1]:8080", True), ("localhost:8080", True),
        ("127.0.0.1", True), ("[::1]", True), ("198.51.100.7:8080", False),
        ("[2001:db8::7]:8080", False), ("controller.example.net:8080", False), ("", False)])
    def test_whether_it_runs_on_mercury_s_own_host(self, northbound, here):
        assert P._on_this_host(northbound) is here


class TestTheWeakPoint:
    def test_the_only_controller_is_one_naming_its_switches(self):
        nodes, phys = graph(_controller())
        (w,) = P._control_points(nodes, phys)
        assert (w["kind"], w["title"], w["key"]) == ("spof", "c1", "spof:ctl:c1")
        assert w["holds"] == names(nodes) and len(w["holds"]) == 2
        assert "the only controller of " + ", ".join(w["holds"]) in w["words"]
        assert "its own fail mode, which is not read here" in w["words"]
        assert "own host, so losing that host loses both" in w["words"]

    def test_two_that_list_the_same_switches_are_none(self):
        nodes, phys = graph(_controller(), second())
        assert P._control_points(nodes, phys) == []

    def test_a_controller_elsewhere_is_not_said_to_share_mercury_s_host(self):
        nodes, phys = graph(second())
        (w,) = P._control_points(nodes, phys)
        assert "own host" not in w["words"]

    def test_its_acceptance_is_named_as_a_person_reads_it(self):
        assert TE.words_for("spof:ctl:c1") == "c1 as a single point of failure"
        assert TE.words_for("spof:edge1") == "edge1 as a single point of failure"


class TestTakingItOut:
    def test_a_controller_s_switches_lose_it_and_the_fabric_loses_nothing(self):
        nodes, phys = graph(_controller())
        got = P.what_if(phys, nodes, C1)
        assert got["control"] == {"manager": False, "with_it": [], "lose": names(nodes),
                                  "keep": []}
        assert got["lost"] == sorted(k for k, v in nodes.items() if v.get("sdn"))

    def test_a_switch_another_controller_lists_keeps_one(self):
        nodes, phys = graph(_controller(), second(switches=1))
        got = P.what_if(phys, nodes, C1)["control"]
        assert (len(got["lose"]), len(got["keep"])) == (1, 1)
        (marked,) = P.what_if(phys, nodes, C1)["lost"]
        assert P.label(marked, nodes) == got["lose"][0], "the one marked on the map"
        assert sorted(got["lose"] + got["keep"]) == names(nodes)

    def test_mercury_s_host_takes_the_controllers_on_it_and_no_other(self):
        nodes, phys = graph(_controller(), second())
        got = P.what_if(phys, nodes, MANAGER)["control"]
        assert (got["with_it"], got["lose"], got["keep"]) == (["c1"], [], names(nodes))
        nodes, phys = graph(_controller())
        got = P.what_if(phys, nodes, MANAGER)["control"]
        assert (got["with_it"], got["lose"]) == (["c1"], names(nodes))


@pytest.fixture
def web(tmp_path, monkeypatch):
    """The page's client with one controller; ``web()`` draws the map again with a query."""
    import os

    import app as A
    from modules import reader_job

    _web(tmp_path, monkeypatch, [_controller()])
    client = A.app.test_client()
    yield {"client": client, "dir": tmp_path / "lab"}
    os.remove(reader_job.store_path("topology-graph"))


def panel(html):
    at = html.index('id="topo-wi-h"')
    return " ".join(re.sub(r"<[^>]+>", " ", html[at:html.index("</section>", at)]).split())


class TestThePage:
    def test_the_weak_point_is_accepted_with_why_and_kept_with_its_switches(self, web):
        url = "/v2/topology/map?list=Lab"
        html = web["client"].get(url).get_data(as_text=True)
        assert "the only controller of" in html
        assert "Accept…" in html[html.index('data-key="weak-spof-ctl:c1"'):][:1500]
        assert re.search(r'data-node="ctl:c1".*?SPOF', html, re.S)
        r = web["client"].post("/v2/topology/expected", data={
            "list": "Lab", "device": "spof:ctl:c1", "reason": "one controller, by design"})
        assert r.status_code == 200, r.get_data(as_text=True)[:500]
        kept = json.loads((web["dir"] / "topology_expected.json").read_text())["islands"]
        nodes, _phys = graph(_controller())
        assert kept["spof:ctl:c1"]["holds"] == names(nodes)
        html = web["client"].get(url).get_data(as_text=True)
        assert "Accepted: one controller, by design" in html
        assert not re.search(r'data-node="ctl:c1"(?:(?!data-node=).)*?SPOF', html, re.S)

    def test_taking_one_out_names_what_the_model_says_it_takes(self, web):
        """Each choice the page offers, taken: the switches it names are the model's."""
        nodes, phys = graph(_controller())
        html = web["client"].get("/v2/topology/map?list=Lab").get_data(as_text=True)
        assert '<option value="ctl:c1">c1</option>' in html
        assert f'<option value="{MANAGER}">' in html
        html = web["client"].get("/v2/topology/map?list=Lab&out=ctl:c1").get_data(as_text=True)
        lose = P.what_if(phys, nodes, C1)["control"]["lose"]
        assert len(lose) == 2
        said = panel(html)
        assert "Taking out c1" in said and "lose their only controller" in said
        assert all(n in said for n in lose)
        assert html.count(">no controller</text>") == len(lose) and ">cut off</text>" not in html
        said = panel(web["client"].get(f"/v2/topology/map?list=Lab&out={MANAGER}").get_data(
            as_text=True))
        assert "Nothing is read, changed or healed" in said
        assert "the devices keep forwarding. Its host also runs c1, which goes with it." in said

    def test_a_network_with_no_controller_is_offered_neither(self, web):
        from tests.test_sdn_topology_hosts import sdn_value
        from tests.test_topology_v2 import _store

        _store(sdn_value([]))
        nodes, phys = graph()
        html = web["client"].get("/v2/topology/map?list=Lab").get_data(as_text=True)
        assert P._control_points(nodes, phys) == []
        assert '<optgroup label="Control">' not in html
