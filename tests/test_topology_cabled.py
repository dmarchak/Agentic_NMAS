"""NetBox's cables on Topology (the operator, 2026-12-01, Lab 9: three devices of the network
were drawn "not scraped", apart, because Topology read only LLDP scrapes and the SDN controller:
"topology should reference more than just SDN controller information for non-SDN devices in the
network"; C1863). A cable of the committed NSOT export between two devices of the map that no
measured link joins is drawn as its own link, cabled and not measured; a measured link wins; a
planned cable, or one to a device not on the map, is left out.

**The data.** `network_graph` over three managed devices with no LLDP scrape at all (the kit's
Prometheus scrapes nothing), the cables in `export._cable`'s shape with the kit's device names.
"""
from modules import topology_page as P
from modules.readers import topology_graph as T

DEVS = ["edge-router", "edge-MGMTSwitch", "edge-Controller"]


def _cable(a, pa, b, pb, status="connected", label=""):
    """A cable as the committed export holds it: built by the export's own projection
    (`export._cable`) from NetBox's terminations, so the shape is the export's, never typed
    here (the kit, 2026-12-01: each end is a list of ``[device, interface]``, and a test that
    typed one pair hid a reader that skipped every real cable)."""
    from modules.nsot import export as X

    def term(dev, port):
        return [{"object": {"device": {"name": dev}, "name": port}}]
    return X._cable({"a_terminations": term(a, pa), "b_terminations": term(b, pb),
                     "status": {"value": status}, "label": label})


def test_cabled_devices_are_drawn_on_their_cables_never_as_not_scraped():
    cables = [_cable("edge-MGMTSwitch", "Gi1/0/1", "edge-router", "Gi0/0/0", label="c7"),
              _cable("edge-Controller", "eno1", "edge-MGMTSwitch", "Gi1/0/2"),
              _cable("edge-router", "Gi0/0/1", "isp-edge", "ge-0/0/0"),
              _cable("edge-Controller", "eno2", "edge-router", "Gi0/0/2",
                     status="planned")]
    g = T.network_graph(DEVS, {}, {}, {}, {}, cables=cables)
    cabled = [l for l in g["layers"]["physical"] if l.get("kind") == "cabled"]
    assert sorted((l["a"], l["b"]) for l in cabled) == [
        ("edge-Controller", "edge-MGMTSwitch"),
        ("edge-MGMTSwitch", "edge-router")], cabled
    assert all(l["sources"] == [T.CABLED] and l["state"] == "unknown" for l in cabled)
    assert g["analysis"]["physical"]["not_scraped"] == [], "every device is cabled"
    assert not any(n.get("not_scraped") for n in g["nodes"].values())
    assert g["analysis"]["physical"]["cabled_only"] == sorted(DEVS), "placed, not measured"
    assert "isp-edge" not in g["nodes"], "a cable to a device not on the map is left out"
    assert (g["cables"]["read"], g["cables"]["drawn"]) == (4, 2)
    assert sorted(g["cables"]["left"]) == ["an end on no device of the map", "planned"], g["cables"]


def test_a_management_network_s_cables_never_hide_a_data_path_s_single_point_of_failure(
        monkeypatch):
    """Cables place devices; they carry nothing in the analyses: a management switch cabled
    to both ends of a measured chain (A - B - C, LLDP's links stood in for its scrape) leaves
    B the chain's single point of failure, as it is on the data path, and the management
    switch is placed by its cables, never an island."""
    chain = [{"a": "A", "port_a": "1", "b": "B", "port_b": "1", "kind": "both", "state": "up",
              "reported_by": ["A", "B"], "down_at": []},
             {"a": "B", "port_a": "2", "b": "C", "port_b": "1", "kind": "both", "state": "up",
              "reported_by": ["B", "C"], "down_at": []}]
    monkeypatch.setattr(T, "physical_links", lambda results, managed, polled: [
        dict(l) for l in chain])
    up = {d: {"lldp": 1} for d in "ABC"}
    g = T.network_graph(["A", "B", "C", "M"], {}, {}, {}, up,
                        cables=[_cable("M", "Gi1", "A", "Management1"),
                                _cable("M", "Gi2", "C", "Management1")])
    a = g["analysis"]["physical"]
    assert "B" in [s["device"] for s in a["spof"]], a["spof"]
    assert a["cabled_only"] == ["M"] and a["islands"] == [], a


def test_a_cable_to_an_sdn_switch_finds_its_node_by_netbox_s_name():
    """The kit, 2026-12-01: edge-sw2 is no device of lab9's inventory, so its node is
    keyed by its DPID with NetBox's name beside it; the router's cable to its Ethernet17 was
    skipped and the router stayed apart."""
    key = "of:0000001c73585257"
    nodes = {"edge-router": {"managed": True},
             key: {"managed": False, "sdn": {"dpid": 0x1C73585257,
                                            "netbox": "edge-sw2"}}}
    phys = []
    added = T._cabled([_cable("edge-sw2", "Ethernet17", "edge-router",
                              "Gi0/0/1")], nodes, phys)
    assert added["drawn"] == 1 and added["left"] == {}, (added, phys)
    (l,) = phys
    assert {l["a"], l["b"]} == {key, "edge-router"}
    assert {l["port_a"], l["port_b"]} == {"Ethernet17", "Gi0/0/1"}


def test_the_cables_are_read_from_the_export_s_body(monkeypatch):
    """The kit, 2026-12-01: the export keeps its records under ``body``, and the read took
    ``cables`` from the top, so every network had none and nothing said so. The document here
    is the export's own (`export.body_of` over NetBox's raw cable)."""
    from modules import config
    from modules.nsot import export as X
    from modules.nsot import listref, repo
    raw = {"a_terminations": [{"object": {"device": {"name": "edge-sw2"},
                                          "name": "Ethernet17"}}],
           "b_terminations": [{"object": {"device": {"name": "edge-router"},
                                          "name": "GigabitEthernet0/1"}}],
           "status": {"value": "connected"}, "label": "L6"}
    doc = {"schema_version": 1, "network": "lab9", "netbox_version": "4.6",
           "body": X.body_of({"cables": [raw]})}
    monkeypatch.setattr(listref, "exists", lambda name: True)
    monkeypatch.setattr(config, "list_data_path", lambda name: "/nonexistent/lab9")
    monkeypatch.setattr(repo, "has_repository", lambda path: True)
    monkeypatch.setattr(X, "read_in", lambda path, rev="HEAD", network="": {
        "ok": True, "export": doc, "sha256": "0" * 64, "error": ""})
    errors = []
    (c,) = T.cables_of("lab9", errors)
    # The export orders a cable's ends (`export._cable` sorts them), so edge-router's is "a".
    assert errors == [] and c["a"] == [["edge-router", "GigabitEthernet0/1"]], c
    assert c["b"] == [["edge-sw2", "Ethernet17"]], c


def test_a_measured_link_between_the_two_wins_over_the_cable():
    phys = [{"a": "edge-MGMTSwitch", "port_a": "Gi1/0/1", "b": "edge-router",
             "port_b": "Gi0/0/0", "kind": "both", "state": "up", "reported_by": DEVS[:2]}]
    nodes = {d: {"managed": True} for d in DEVS}
    added = T._cabled([_cable("edge-router", "Gi0/0/0", "edge-MGMTSwitch", "Gi1/0/1")],
                      nodes, phys)
    assert added["drawn"] == 0 and len(phys) == 1
    assert list(added["left"]) == ["the two already joined by a measured link"], added


def test_the_page_draws_a_cable_as_not_measured_naming_netbox():
    l = {"a": "edge-MGMTSwitch", "port_a": "Gi1/0/1", "b": "edge-router",
         "port_b": "Gi0/0/0", "kind": "cabled", "state": "unknown", "sources": [T.CABLED],
         "reported_by": [], "down_at": [], "cable": "c7"}
    nodes = {d: {"managed": True} for d in DEVS}
    drawn = P._link(l, {}, [], nodes)
    assert "unread" in drawn["cls"], drawn["cls"]
    assert P.source_words(l) == "NetBox"
    assert any("cabled in NetBox (cable c7); not measured" in str(r) for r in
               (drawn.get("rows") or []) + [drawn.get("what"), drawn.get("whats")]), drawn
