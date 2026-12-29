"""C2751: the planned window of every link-affecting operation covers the far end of each link
it touches (the operator's rule of 2026-11-08: "a planned window for any link-affecting
operation must cover the far end's device and interface too"; C2749 built it for the port
bounce, the OSPF reset, the session clear and the probes).

What C2749's survey left: the Reload's window named its device and the devices it predicted
unreachable, never its neighbours' side of each link, and a deploy that shut or changed an
interface declared no window at all (its receipts explain its own device's drops only,
`attention.DEPLOY_WINDOW_S`). So a far end's logged drop, its port's transitions and
self-healing's planned-work guard (guard 3) read the operation's own effect as a fault.

The class is constrained by its shape, not by its members:

- every window a product module or host script declares names its far ends
  (`record_planned(..., far_ends=)`), an AST scan with a floor and a planted case;
- a restart's far ends are every link of each device restarted (`neighbours.restart_far_ends`),
  a port-scoped operation's those of its ports (`neighbours.window_far_ends`), both through
  `neighbours.far_ends`, the one way far ends are found;
- a deploy's ports are the confirmed program's interface sections (`expected_effects.touched`,
  derive's own section reading), and its window restarts nothing (``"restarts": false``): it
  explains the far ends only, its own device staying its receipts', unsilenced, a restart of
  it still unplanned.

IPv4 and IPv6 beside each other (a link is found on either family's network).
"""

import ast
import os
import threading
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: Committed intent of three routers (made-up documentation addresses): core1's Gi2 faces
#: edge1's Gi1 and its Gi3 faces edge2's Gi1, each on an IPv4 /30 and an IPv6 /64; core1's
#: loopback is a /32 (no link).
LINKS = {
    "core1": {"interfaces": [
        {"name": "GigabitEthernet2", "ipv4": "192.0.2.1 255.255.255.252",
         "ipv6": ["2001:DB8:12::1/64", "FE80::1 link-local"]},
        {"name": "GigabitEthernet3", "ipv4": "192.0.2.5 255.255.255.252",
         "ipv6": ["2001:DB8:13::1/64"]},
        {"name": "Loopback0", "ipv4": "192.0.2.101 255.255.255.255"}]},
    "edge1": {"interfaces": [{"name": "GigabitEthernet1", "ipv4": "192.0.2.2 255.255.255.252",
                              "ipv6": ["2001:DB8:12::2/64"]}]},
    "edge2": {"interfaces": [{"name": "Gi1", "ipv4": "192.0.2.6 255.255.255.252",
                              "ipv6": ["2001:DB8:13::2/64"]}]},
}

IP = "192.0.2.50"
#: A program that shuts one interface and readdresses another (IPv6), and configures routing.
PROGRAM = ["interface GigabitEthernet2", " shutdown",
           "interface Gi3", " ipv6 address 2001:db8:13::1/64",
           "router ospf 1", " passive-interface default"]


def _only(family: str) -> dict:
    """LINKS with each interface's *family* address alone."""
    return {h: {"interfaces": [{k: v for k, v in i.items() if k in ("name", family)}
                               for i in hv["interfaces"]]} for h, hv in LINKS.items()}


@pytest.fixture
def store(tmp_path, monkeypatch):
    """This test's own planned-window store; Grafana never asked."""
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    monkeypatch.setattr("modules.restarts._grafana",
                        lambda name: pytest.fail("a window that restarts nothing asked Grafana"))
    return tmp_path


# ── The shape: every window names its far ends ──────────────────────────────────────────────

def _sources():
    """Every product module and host script holding Python: modules/, routes/, app.py and
    each script under scripts/ whose first line names python."""
    from tests.source_index import tracked

    out = list(tracked("modules", "routes", "app.py", suffix=".py", root=ROOT))
    for path in tracked("scripts", recursive=False, root=ROOT):
        name = os.path.basename(path)
        if os.path.isfile(path):
            with open(path, encoding="utf-8", errors="replace") as fh:
                first = fh.readline()
            if name.endswith(".py") or (first.startswith("#!") and "python" in first):
                out.append(path)
    return out


def windows_without_far_ends(source: str, where: str) -> tuple:
    """``(calls, missing)``: each call of `record_planned` in *source* (parsed), and those that
    pass no ``far_ends``."""
    calls, missing = [], []
    for node in ast.walk(ast.parse(source, filename=where)):
        if not isinstance(node, ast.Call):
            continue
        name = (node.func.attr if isinstance(node.func, ast.Attribute) else
                node.func.id if isinstance(node.func, ast.Name) else "")
        if name != "record_planned":
            continue
        calls.append(f"{where}:{node.lineno}")
        if not any(k.arg == "far_ends" for k in node.keywords):
            missing.append(f"{where}:{node.lineno}")
    return calls, missing


class TestEveryWindowNamesItsFarEnds:
    def test_every_window_a_product_or_script_declares_names_them(self):
        calls, missing = [], []
        for path in _sources():
            with open(path, encoding="utf-8") as fh:
                got = windows_without_far_ends(fh.read(), os.path.relpath(path, ROOT))
            calls += got[0]
            missing += got[1]
        # The floor (2026-11-08): the bounce, the session clear, the Reload, the app deploy,
        # the deploy's links, the API, the host's planned-restart command and the tier2 probe.
        assert len(calls) >= 8, f"the scan found only {calls}"
        assert missing == [], ("each planned window states the far ends of the links its "
                               "operation takes down (C2751), [] when it has none: "
                               + ", ".join(missing))

    def test_the_scan_finds_a_window_that_names_none(self):
        planted = ("from modules import restarts\n"
                   "restarts.record_planned(['x'], 0, 1, 'a', 'b', 'c', list_name='n')\n"
                   "record_planned(['x'], 0, 1, 'a', 'b', 'c', far_ends=[])\n")
        calls, missing = windows_without_far_ends(planted, "planted.py")
        assert calls == ["planted.py:2", "planted.py:3"] and missing == ["planted.py:2"]


# ── The far ends: one way to find them ──────────────────────────────────────────────────────

class TestTheFarEnds:
    @pytest.mark.parametrize("family", ["ipv4", "ipv6"])
    def test_a_restart_takes_every_link_down(self, family):
        from modules.neighbours import window_far_ends
        assert window_far_ends(_only(family), ["core1"]) == [("edge1", "GigabitEthernet1"),
                                                             ("edge2", "Gi1")]
        assert window_far_ends(_only(family), ["edge2"]) == [("core1", "GigabitEthernet3")]

    @pytest.mark.parametrize("family", ["ipv4", "ipv6"])
    def test_named_ports_take_only_their_links_down(self, family):
        from modules.neighbours import window_far_ends
        assert window_far_ends(_only(family), ["core1"], ["Gi2"]) == [
            ("edge1", "GigabitEthernet1")]
        assert window_far_ends(_only(family), ["core1"], ["Loopback0"]) == [], "a /32"

    def test_a_far_end_the_window_names_itself_is_left_out(self):
        from modules.neighbours import window_far_ends
        assert window_far_ends(LINKS, ["core1", "edge1"]) == [("edge2", "Gi1")]
        assert window_far_ends(LINKS, ["*"]) == [], "the whole network has none outside it"

    @staticmethod
    def _network(tmp_path, monkeypatch, *, listed=True, repository=True):
        from modules.nsot import listref
        repo = tmp_path / "config_repo"
        if repository:
            (repo / ".git").mkdir(parents=True)
        monkeypatch.setattr(listref, "exists", lambda name: listed)
        monkeypatch.setattr(listref, "resolve",
                            lambda name: type("Ref", (), {"repo_dir": str(repo)})())

    def test_intent_that_cannot_be_read_names_no_far_end_and_says_why(self, tmp_path,
                                                                       monkeypatch):
        from modules import neighbours
        self._network(tmp_path, monkeypatch)
        monkeypatch.setattr(neighbours, "committed_intents_of",
                            lambda network: ({}, "host_vars/edge1.yml did not parse"))
        assert neighbours.restart_far_ends("Lab", ["core1"]) == (
            None, "host_vars/edge1.yml did not parse")
        assert neighbours.restart_far_ends("Lab", ["*"]) == ([], ""), "reads nothing"

    def test_intent_read_whole_names_the_restarts_far_ends(self, tmp_path, monkeypatch):
        from modules import neighbours
        self._network(tmp_path, monkeypatch)
        monkeypatch.setattr(neighbours, "committed_intents_of", lambda network: (LINKS, ""))
        assert neighbours.restart_far_ends("Lab", ["edge1"]) == (
            [("core1", "GigabitEthernet2")], "")

    @pytest.mark.parametrize("listed,repository", [(True, False), (False, False)])
    def test_a_network_with_no_repository_yet_has_none(self, tmp_path, monkeypatch, listed,
                                                       repository):
        from modules import neighbours
        self._network(tmp_path, monkeypatch, listed=listed, repository=repository)
        monkeypatch.setattr(neighbours, "committed_intents_of",
                            lambda network: pytest.fail("read a repository that is not there"))
        assert neighbours.restart_far_ends("Lab", ["core1"]) == ([], "")

    def test_each_acts_own_intent_read_is_none_when_intent_cannot_be_read(self, monkeypatch):
        # C2795: the bounce's and the session clear's acts read through the one reader, which
        # returns None on any error, so their windows refuse rather than name no far end.
        from modules import neighbours
        from modules.heal import bounce, session_clear
        monkeypatch.setattr(neighbours, "committed_intents_of",
                            lambda network: ({}, "host_vars/edge1.yml did not parse"))
        for sources in (bounce.Sources, session_clear.Sources):
            assert sources("Lab").intents() == (None, "host_vars/edge1.yml did not parse")
        monkeypatch.setattr(neighbours, "committed_intents_of", lambda network: (LINKS, ""))
        for sources in (bounce.Sources, session_clear.Sources):
            assert sources("Lab").intents() == (LINKS, "")


class TestTheDeploysPorts:
    def test_each_interface_section_with_a_line_and_each_removed_interface(self):
        from modules.nsot.expected_effects import touched
        program = PROGRAM + ["interface Loopback9", "!", "no interface Gi4.10",
                             "default interface GigabitEthernet5", "hostname edge9"]
        assert touched(program) == ["GigabitEthernet2", "GigabitEthernet3",
                                    "GigabitEthernet4.10", "GigabitEthernet5"]

    def test_a_program_touching_no_interface_touches_none(self):
        from modules.nsot.expected_effects import touched
        assert touched(["router ospf 1", " network 192.0.2.0 0.0.0.3 area 0",
                        "ipv6 route 2001:db8::/32 Null0"]) == []


#: LINKS with core1's routing in committed intent: OSPF over both links' IPv4 /30s, OSPFv3 on
#: Gi3, and two BGP sessions, one to edge2's IPv4 address, one to edge1's IPv6 address, and a
#: third sourced from the loopback.
ROUTED = {**LINKS, "core1": {
    "interfaces": [dict(LINKS["core1"]["interfaces"][0]),
                   {**LINKS["core1"]["interfaces"][1], "ospfv3": True},
                   dict(LINKS["core1"]["interfaces"][2])],
    "routing": {"ospf": [{"networks": ["network 192.0.2.0 0.0.0.3 area 0",
                                       "network 192.0.2.4 0.0.0.3 area 0",
                                       "network 192.0.2.101 0.0.0.0 area 0"], "settings": []}],
                "bgp": {"neighbors": ["neighbor 192.0.2.6 remote-as 65002",
                                      "neighbor 2001:DB8:12::2 remote-as 65001",
                                      "neighbor 198.51.100.9 remote-as 65001",
                                      "neighbor 198.51.100.9 update-source Loopback0"]}}}}


class TestARoutingProcesssLines:
    """C2797: a deploy's routing-process lines move adjacencies with no interface section of
    their own; the interfaces they move are named from committed intent, so the deploy's
    window covers those links' far ends."""

    @pytest.mark.parametrize("program, ports", [
        (["router ospf 1", " passive-interface GigabitEthernet2"], ["GigabitEthernet2"]),
        (["router ospf 1", " no passive-interface Gi3"], ["GigabitEthernet3"]),
        (["router ospf 1", " passive-interface default"],
         ["GigabitEthernet2", "GigabitEthernet3"]),
        (["router ospf 1", " no network 192.0.2.4 0.0.0.3 area 0"], ["GigabitEthernet3"]),
        (["router ospf 1", " shutdown"], ["GigabitEthernet2", "GigabitEthernet3"]),
        (["no router ospf 1"], ["GigabitEthernet2", "GigabitEthernet3"]),
        (["router ospfv3 1", " passive-interface default"], ["GigabitEthernet3"]),
        (["ipv6 router ospf 1", " passive-interface GigabitEthernet3"], ["GigabitEthernet3"]),
        (["router bgp 65000", " neighbor 192.0.2.6 shutdown"], ["GigabitEthernet3"]),
        (["router bgp 65000", " no neighbor 2001:DB8:12::2 remote-as 65001"],
         ["GigabitEthernet2"]),
        (["router bgp 65000", " address-family ipv4", "  neighbor 198.51.100.9 shutdown"],
         ["Loopback0"]),
        (["no router bgp 65000"], ["GigabitEthernet2", "GigabitEthernet3", "Loopback0"]),
    ], ids=["passive", "no-passive", "passive-default", "no-network", "process-shutdown",
            "no-router-ospf", "ospfv3-default", "ipv6-router-ospf", "bgp-v4-shutdown",
            "bgp-v6-removed", "bgp-update-source", "no-router-bgp"])
    def test_each_line_names_the_interfaces_whose_adjacencies_it_moves(self, program, ports):
        from modules.nsot.expected_effects import routing_touched
        moved, sections = routing_touched(program, ROUTED, "core1")
        assert moved == ports and len(sections) == 1, (moved, sections)

    def test_a_routing_line_that_moves_no_adjacency_names_none(self):
        from modules.nsot.expected_effects import routing_touched
        assert routing_touched(["router ospf 1", " router-id 192.0.2.101",
                                " log-adjacency-changes", "router bgp 65000",
                                " neighbor 192.0.2.6 description edge2",
                                "interface GigabitEthernet2", " no passive-interface x"],
                               ROUTED, "core1") == ([], [])

    def test_the_deploys_window_names_them_and_their_far_ends(self):
        from modules.pipeline import link_window
        got = link_window("Lab", "core1", ["router ospf 1", " passive-interface Gi2",
                                           "router bgp 65000", " neighbor 192.0.2.6 shutdown"],
                          (ROUTED, ""))
        assert got["interfaces"] == ["GigabitEthernet2", "GigabitEthernet3"], got
        assert got["far_ends"] == [("edge1", "GigabitEthernet1"), ("edge2", "Gi1")], got

    def test_unreadable_intent_names_the_process_so_the_window_is_refused(self):
        from modules.pipeline import link_window
        got = link_window("Lab", "core1", ["router ospf 1", " passive-interface Gi2"],
                          ({}, "host_vars/core1.yml did not parse"))
        assert got["interfaces"] == ["router ospf 1"] and got["far_ends"] == [], got
        assert got["error"] == "host_vars/core1.yml did not parse"


# ── A window that restarts nothing ──────────────────────────────────────────────────────────

def _links_window(now: float) -> dict:
    from modules import restarts
    got = restarts.record_planned(["core1"], now, now + 600, "ana@example.invalid",
                                  "the deploy of core1: its program changes GigabitEthernet2",
                                  "deploy", list_name="Lab", interfaces=["GigabitEthernet2"],
                                  far_ends=[("edge1", "GigabitEthernet1")], restarts=False)
    assert got["ok"], got
    return got


class TestAWindowThatRestartsNothing:
    def test_it_explains_the_far_end_and_only_its_port(self, store):
        from modules import restarts
        from modules.heal.flaps import planned_spans
        now = time.time()
        got = _links_window(now)
        assert got["record"]["restarts"] is False
        assert got["silence"]["state"] == "not_restarting"
        assert got["silence_words"] == "no Grafana silence: the operation restarts no device"
        why = restarts.explained_by("edge1", "Lab", now + 10)
        assert why and why["how"] == "far_end", why
        assert why["words"].startswith("edge1 GigabitEthernet1 is the far end of core1 "
                                       "GigabitEthernet2, taken down on purpose (deploy"), why
        assert len(planned_spans("Lab", "edge1", "Gi1")) == 1

    def test_its_own_device_is_not_restarting(self, store):
        from modules import restarts
        now = time.time()
        _links_window(now)
        rows = restarts.planned_rows()
        assert restarts.holding("core1", "Lab", now + 10) is None
        assert restarts.explained_by("core1", "Lab", now + 10) is None, \
            "its own device is its receipts', as before"
        assert restarts.planned_for("core1", now + 10, rows, "Lab") is None, \
            "a restart of the device during the deploy is unplanned"

    def test_a_window_recorded_before_the_field_restarts_its_devices(self, store):
        from modules import restarts
        from modules.restarts import _append
        now = time.time()
        _append("planned_restarts.jsonl", {
            "devices": ["core1"], "list": "Lab", "from": restarts._iso(now),
            "until": restarts._iso(now + 600), "by": "ana@example.invalid", "why": "a reload",
            "via": "reload", "recorded_at": restarts._iso(now)})
        assert restarts.holding("core1", "Lab", now + 10) is not None

    def test_c4496_a_restart_window_holds_its_own_network_s_device_only(self, store):
        """A reload's window names core1 on Lab: a same-named core1 on another network is
        neither held nor explained by it, and a caller naming no network still is."""
        from modules import restarts
        from modules.restarts import _append
        now = time.time()
        _append("planned_restarts.jsonl", {
            "devices": ["core1"], "list": "Lab", "from": restarts._iso(now),
            "until": restarts._iso(now + 600), "by": "ana@example.invalid", "why": "a reload",
            "via": "reload", "recorded_at": restarts._iso(now)})
        assert restarts.holding("core1", "Lab", now + 10) is not None, "the premise"
        assert restarts.explained_by("core1", "Lab", now + 10)["how"] == "restarting"
        assert restarts.holding("core1", "Other", now + 10) is None
        assert restarts.explained_by("core1", "Other", now + 10) is None
        assert restarts.holding("core1", "", now + 10) is not None, "no network asked: any"

    def test_c973_a_window_naming_no_network_covers_default_only(self, store):
        """A window recorded before windows named their network (no `list`), by name and by
        "*", covers Default's devices only, the one network there was then; never a device
        of another network, whose unplanned restart it would hide."""
        from modules import restarts
        from modules.restarts import _append
        now = time.time()
        for devices in (["core1"], ["*"]):
            _append("planned_restarts.jsonl", {
                "devices": devices, "from": restarts._iso(now), "until": restarts._iso(now + 600),
                "by": "ana@example.invalid", "why": "an old window",
                "recorded_at": restarts._iso(now)})
        assert restarts.holding("core1", "Default", now + 10) is not None, "the premise"
        assert restarts.holding("edge9", "Default", now + 10) is not None, "its \"*\""
        assert restarts.holding("core1", "Lab", now + 10) is None
        assert restarts.holding("edge9", "Lab", now + 10) is None
        assert restarts.explained_by("core1", "Lab", now + 10) is None

    def test_the_adjacency_log_reads_the_far_ends_drop_as_planned(self, store):
        from modules import attention as A
        from modules import restarts
        now = time.time()
        _links_window(now)
        rows = restarts.planned_rows()
        drop = {"epoch": now + 20, "at": restarts._iso(now + 20)}
        logged = {"device": "edge1", "list": "Lab", "neighbor": "192.0.2.1",
                  "protocol": "ospf"}
        got = A._drop_window(drop, logged, rows, {}, {})
        assert got and got[1] == "far_end", got
        assert A._explained(drop, logged, rows, lambda *a: [], {}, {}) == \
            "a planned operation on its link's far end"
        other = dict(logged, device="edge2")
        assert A._drop_window(drop, other, rows, {}, {}) is None
        assert A._explained(drop, other, rows, lambda *a: [], {}, {}) == ""

    def test_history_never_calls_it_a_restart(self, store):
        from modules import history_sources as H
        now = time.time()
        _links_window(now)
        ref = type("Ref", (), {"name": "Lab"})()
        got = H.restart_windows({"ref": ref, "limit": 10, "since": now - 60, "device": "",
                                 "members": None})
        (event,) = got["events"]
        assert event["what"].startswith("Planned window declared (links taken down, "
                                         "nothing restarted)"), event
        record = dict(event["record"])
        assert record["Far ends"] == "edge1 GigabitEthernet1"
        assert record["Interfaces"] == "GigabitEthernet2"


# ── A window whose own device is its link's near end (C2796) ────────────────────────────────

def _near_window(now: float, via: str = "heal-bounce") -> dict:
    from modules import restarts
    got = restarts.record_planned(["core1"], now, now + 120, "self-healing",
                                  "the bounce of core1 GigabitEthernet2", via, list_name="Lab",
                                  interfaces=["GigabitEthernet2"],
                                  far_ends=[("edge1", "GigabitEthernet1")], restarts=False,
                                  near_end=True)
    assert got["ok"], got
    return got


class _NoGrafana:
    """A network with no Grafana configured: a near-end window asks it for its silence."""

    def is_configured(self):
        return False


@pytest.fixture
def near(store, monkeypatch):
    """`store`, where a near-end window may ask Grafana (it keeps its silence, C2796): every
    ask is counted, and a deploy's window still asks nothing (`TestAWindowThatRestartsNothing`
    holds it on `store`)."""
    asked = []
    monkeypatch.setattr("modules.restarts._grafana",
                        lambda name: asked.append(name) or _NoGrafana())
    return asked


class TestANearEndWindow:
    """C2796: a port bounce's or a session clear's window named its device as one it
    restarts, so the device page and Needs attention said "<device> is restarting as planned",
    and a real restart inside it was counted planned. Declared as a near end, it restarts
    nothing and still explains its own device's signals, as a link taken down on purpose; it
    keeps the silence it had (the link it takes down raises its device's alerts)."""

    def test_its_device_is_not_restarting_and_a_restart_inside_is_unplanned(self, near):
        from modules import restarts
        now = time.time()
        got = _near_window(now)
        assert got["record"]["restarts"] is False and got["record"]["near_end"] is True
        assert got["silence"]["state"] == "not_configured", got["silence"]
        assert near == ["Lab"], "the near-end window asked its network's Grafana once"
        assert _links_window(now + 1)["silence"]["state"] == "not_restarting", \
            "a deploy's links window still silences nothing"
        assert near == ["Lab"], "and the deploy's window asked nothing"
        rows = restarts.planned_rows()
        assert restarts.holding("core1", "Lab", now + 10) is None
        assert restarts.planned_for("core1", now + 10, rows, "Lab") is None

    def test_it_explains_its_own_device_as_the_near_end_and_the_far_end_as_before(self, near):
        from modules import restarts
        now = time.time()
        _near_window(now)
        why = restarts.explained_by("core1", "Lab", now + 10)
        assert why and why["how"] == "near_end", why
        assert why["words"].startswith("core1 GigabitEthernet2 is taken down on purpose "
                                       "(heal-bounce, by self-healing); expected back by "), why
        assert "restart" not in why["words"]
        assert restarts.explained_by("edge1", "Lab", now + 10)["how"] == "far_end"
        assert restarts.explained_by("core2", "Lab", now + 10) is None
        assert restarts.explained_by("core1", "Other", now + 10) is None

    def test_its_named_port_s_flaps_are_planned_and_another_port_s_are_not(self, near):
        from modules.heal.flaps import planned_spans
        now = time.time()
        _near_window(now)
        assert len(planned_spans("Lab", "core1", "Gi2")) == 1
        assert planned_spans("Lab", "core1", "Gi3") == []
        assert len(planned_spans("Lab", "edge1", "Gi1")) == 1

    def test_a_deploy_s_window_still_leaves_its_device_to_its_receipts(self, near):
        from modules import restarts
        now = time.time()
        _links_window(now)
        assert restarts.explained_by("core1", "Lab", now + 10) is None
        assert "near_end" not in restarts.planned_rows()[-1]

    def test_the_adjacency_log_reads_its_own_device_s_drop_as_its_own_link(self, near):
        from modules import attention as A
        from modules import restarts
        now = time.time()
        _near_window(now)
        rows = restarts.planned_rows()
        drop = {"epoch": now + 20, "at": restarts._iso(now + 20)}
        logged = {"device": "core1", "list": "Lab", "neighbor": "192.0.2.2",
                  "protocol": "ospf"}
        got = A._drop_window(drop, logged, rows, {}, {})
        assert got and got[1] == "near_end", got
        assert A._explained(drop, logged, rows, lambda *a: [], {}, {}) == \
            "a planned operation on its own link"
        assert A._drop_window(drop, dict(logged, device="edge1"), rows, {}, {})[1] == "far_end"

    def test_a_neighbour_intent_names_no_far_end_for_reads_its_drop_as_the_peer_s_link(
            self, near):
        """The review of C2796: a neighbour whose adjacency to the bounced device drops, on a
        link intent names no far end for (unnumbered), was explained by the peer's restart
        window; it is explained by the peer's near-end window now, never an unplanned row."""
        from modules import attention as A
        from modules import restarts
        now = time.time()
        _near_window(now)
        rows = restarts.planned_rows()
        drop = {"epoch": now + 20, "at": restarts._iso(now + 20)}
        logged = {"device": "edge3", "list": "Lab", "neighbor": "192.0.2.1", "protocol": "ospf"}
        got = A._drop_window(drop, logged, rows, {"192.0.2.1": "core1"}, {})
        assert got and got[1] == "peer_link", got
        assert A._explained(drop, logged, rows, lambda *a: [], {"192.0.2.1": "core1"}, {}) == \
            "the peer's planned operation on its link"
        assert A._drop_window(drop, logged, rows, {"192.0.2.1": "core2"}, {}) is None

    def test_a_window_naming_no_port_never_says_its_device_is_down(self, near):
        from modules import restarts
        now = time.time()
        got = restarts.record_planned(["core1"], now, now + 120, "self-healing", "the clear",
                                      "heal-clear", list_name="Lab", restarts=False,
                                      near_end=True)
        assert got["ok"], got
        why = restarts.explained_by("core1", "Lab", now + 10)
        assert why["how"] == "near_end" and why["words"].startswith(
            "a link or session of core1 is taken down on purpose (heal-clear, by "), why

    def test_the_bounce_and_the_clear_declare_a_near_end_window(self, near, monkeypatch):
        from modules import restarts
        from modules.heal import bounce, session_clear
        now = time.time()
        got = bounce.declare_window("Lab", "core1", "GigabitEthernet2", now, 120,
                                    by="self-healing", why="the bounce", via=bounce.VIA,
                                    intents={})
        assert got["ok"], got
        got = session_clear.Sources("Lab").window("Lab", "core1", "GigabitEthernet2", now + 1,
                                                  120, by="self-healing", why="the clear")
        assert got["ok"], got
        rows = restarts.planned_rows()[-2:]
        assert [(r["restarts"], r.get("near_end")) for r in rows] == [(False, True)] * 2, rows
        assert restarts.holding("core1", "Lab", now + 10) is None

    def test_near_end_alone_on_a_restart_window_changes_nothing(self, near):
        from modules import restarts
        now = time.time()
        got = restarts.record_planned(["core1"], now, now + 120, "ana@example.invalid",
                                      "a reload", "reload", list_name="Lab", near_end=True)
        assert got["ok"] and "near_end" not in got["record"]
        assert restarts.explained_by("core1", "Lab", now + 10)["how"] == "restarting"


# ── The deploy: the window before the push ──────────────────────────────────────────────────

def _ctx(link_window):
    from modules.pipeline import PipelineContext
    ctx = PipelineContext(config_type="template", device_ips=[IP], params={}, ip_params_map={},
                          selected_devices=[{"ip": IP, "hostname": "core1"}],
                          connections_pool={}, pool_lock=threading.Lock(),
                          config_id="tpl-core1", list_name="Lab")
    ctx.confirmed_commands = {IP: list(PROGRAM)}
    ctx.link_window = {IP: link_window} if link_window is not None else None
    return ctx


LINK_WINDOW = {"device": "core1", "interfaces": ["GigabitEthernet2", "GigabitEthernet3"],
               "far_ends": [("edge1", "GigabitEthernet1"), ("edge2", "Gi1")],
               "by": "ana@example.invalid", "error": "",
               "why": "the deploy of core1: its program changes GigabitEthernet2, "
                      "GigabitEthernet3"}


@pytest.fixture
def runner(store, monkeypatch):
    """The real runner and its real `config_diff` (which declares the window last); every
    other stage stubbed, the push recording the windows recorded at that moment."""
    import modules.pipeline as P
    from modules import restarts
    pushed = []
    for name in P.STAGE_NAMES:
        if name == "config_diff":
            continue

        def stage(ctx, _n=name):
            if _n == "deploy":
                pushed.append([dict(w) for w in restarts.planned_rows()])
                ctx.push_results = {IP: {"ok": True, "output": ""}}
        monkeypatch.setattr(P, f"_stage_{name}", stage)
    monkeypatch.setattr(P, "_stage_rollback", lambda ctx: pytest.fail("rolled back"))
    return pushed


class TestTheDeploysWindow:
    def test_it_is_recorded_before_the_push_and_ends_with_the_run(self, runner):
        from modules import restarts
        from modules.pipeline import PipelineRunner
        ctx = PipelineRunner(_ctx(dict(LINK_WINDOW))).run()
        assert ctx.final_status == "success", ctx.error
        (at_push,) = runner
        (w,) = at_push
        assert w["devices"] == ["core1"] and w["restarts"] is False and w["via"] == "deploy"
        assert w["interfaces"] == ["GigabitEthernet2", "GigabitEthernet3"]
        assert restarts.far_ends_of(w) == [{"device": "edge1", "interface": "GigabitEthernet1"},
                                           {"device": "edge2", "interface": "Gi1"}]
        assert w["by"] == "ana@example.invalid"
        rec = ctx.link_window_record[IP]
        assert rec["declared"] is True and rec["ended"], rec
        assert restarts.window_id(w) in restarts.ends(), "ended as the run ended"
        assert "its far ends: edge1 GigabitEthernet1, edge2 Gi1" in rec["words"]

    def test_intent_that_cannot_be_read_stops_the_run_before_the_send(self, runner):
        from modules import restarts
        from modules.nsot import receipts
        from modules.pipeline import PipelineRunner
        lw = dict(LINK_WINDOW, far_ends=[], error="host_vars/edge1.yml did not parse")
        ctx = PipelineRunner(_ctx(lw)).run()
        assert runner == [], "nothing was pushed"
        assert ctx.final_status == "failed" and ctx.stages_failed == ["config_diff"]
        assert "committed intent could not be read (host_vars/edge1.yml did not parse)" \
            in ctx.error and "Nothing was sent." in ctx.error, ctx.error
        assert restarts.planned_rows() == []
        assert receipts.was_sent({"commands": PROGRAM, "outcome": "failed",
                                  "stage": ctx.stages_failed[-1]}) is False

    def test_a_window_that_cannot_be_recorded_stops_the_run_before_the_send(
            self, runner, monkeypatch):
        from modules import restarts
        from modules.pipeline import PipelineRunner
        monkeypatch.setattr(restarts, "record_planned", lambda *a, **k: {
            "ok": False, "error": "the restart record could not be read"})
        ctx = PipelineRunner(_ctx(dict(LINK_WINDOW))).run()
        assert runner == [] and ctx.stages_failed == ["config_diff"]
        assert "the window could not be recorded (the restart record could not be read)" \
            in ctx.error, ctx.error

    def test_no_far_end_in_intent_needs_no_window_and_says_so(self, runner):
        from modules import restarts
        from modules.pipeline import PipelineRunner
        ctx = PipelineRunner(_ctx(dict(LINK_WINDOW, far_ends=[]))).run()
        assert ctx.final_status == "success" and runner == [[]]
        assert ctx.link_window_record[IP]["declared"] is False
        assert ctx.link_window_record[IP]["words"] == (
            "no window: committed intent names no far end for core1 GigabitEthernet2, "
            "GigabitEthernet3")
        assert restarts.planned_rows() == []

    def test_a_program_touching_no_interface_declares_none(self, runner):
        from modules.pipeline import PipelineRunner
        ctx = PipelineRunner(_ctx({})).run()
        assert ctx.final_status == "success" and runner == [[]]
        assert ctx.link_window_record == {}


def _cutting(link_window, reach_lost):
    ctx = _ctx(link_window)
    ctx.expected_effects = {IP: {"reach_lost": reach_lost}}
    return ctx


class TestADeployThatCutsDevicesOff:
    """C2274: a deploy whose program cuts Mercury's path to other devices
    (`expected_effects.for_device`'s ``reach_lost``) names them in its window as expected
    unreachable while the run lasts; the window ends with the run, so one still cut off is
    raised after it."""

    def test_the_window_names_them_and_ends_with_the_run(self, runner):
        from modules import restarts
        from modules.pipeline import PipelineRunner
        ctx = PipelineRunner(_cutting(dict(LINK_WINDOW), {
            "state": "known", "cut": ["core1", "sw9", "sw10"], "why": "w"})).run()
        assert ctx.final_status == "success", ctx.error
        (w,) = runner[0]
        assert w["expected"]["unreachable"] == ["sw10", "sw9"], w
        assert "core1" not in w["expected"]["unreachable"], "its own device is the near end"
        rec = ctx.link_window_record[IP]
        assert rec["words"].endswith("; expected unreachable while it runs: sw10, sw9"), rec
        assert restarts.window_id(w) in restarts.ends(), "ended as the run ended"

    def test_with_no_far_end_in_intent_a_cut_still_declares_one(self, runner):
        from modules.pipeline import PipelineRunner
        ctx = PipelineRunner(_cutting(dict(LINK_WINDOW, far_ends=[]), {
            "state": "known", "cut": ["sw9"], "why": "w"})).run()
        (w,) = runner[0]
        assert w["expected"] == {"unreachable": ["sw9"]}, w
        rec = ctx.link_window_record[IP]
        assert rec["declared"] is True
        assert "its far ends: none in committed intent" in rec["words"], rec

    @pytest.mark.parametrize("lost", [
        # Unknown is judged by its state, never by what its list happens to hold.
        {"state": "unknown", "cut": ["sw9"], "why": "this host's addresses could not be read"},
        {"state": "known", "cut": ["core1"], "why": "w"}, None])
    def test_an_unknown_cut_or_none_predicts_nothing(self, runner, lost):
        # The wrong thing that would look right: an unknown cut explaining every signal.
        from modules.pipeline import PipelineRunner
        ctx = PipelineRunner(_cutting(dict(LINK_WINDOW, far_ends=[]), lost)).run()
        assert runner == [[]] and ctx.link_window_record[IP]["declared"] is False

    def test_a_cut_device_inside_it_is_explained_as_the_deploy_s_never_a_restart(self, store):
        from modules import restarts
        now = time.time()
        got = restarts.record_planned(
            ["core1"], now, now + 600, "ana@example.invalid", "the deploy of core1",
            "deploy", list_name="Lab", interfaces=["GigabitEthernet2"], unreachable=["sw9"],
            restarts=False)
        assert got["ok"], got
        why = restarts.explained_by("sw9", "Lab", now + 5)
        assert why["how"] == "unreachable", why
        assert why["words"].startswith(
            "sw9 is out of Mercury's reach as expected while the deploy of core1 takes "
            "GigabitEthernet2 down (by ana@example.invalid)"), why
        assert "restarts" not in why["words"]
        assert restarts.explained_by("sw9", "Lab", now + 600 + restarts.SETTLE_SECONDS
                                     + 60) is None, "past the window and settle: raised"


class TestTheDeployCarriesIt:
    def test_the_ports_far_ends_and_person_come_from_the_program_intent_and_hold(
            self, monkeypatch):
        from modules.pipeline import link_window
        monkeypatch.setattr("modules.nsot.device_ops.holder", lambda network, host: {
            "actor": "ana@example.invalid", "operation": "restore"})
        got = link_window("Lab", "core1", PROGRAM, (_only("ipv6"), ""))
        assert got == {"device": "core1", "interfaces": ["GigabitEthernet2", "GigabitEthernet3"],
                       "far_ends": [("edge1", "GigabitEthernet1"), ("edge2", "Gi1")],
                       "by": "ana@example.invalid", "error": "",
                       "why": "the restore of core1: its program changes GigabitEthernet2, "
                              "GigabitEthernet3"}

    def test_intent_that_cannot_be_read_is_carried_to_refuse(self, monkeypatch):
        from modules.pipeline import link_window
        monkeypatch.setattr("modules.nsot.device_ops.holder", lambda network, host: None)
        got = link_window("Lab", "core1", PROGRAM, ({}, "the committed intent could not be "
                                                        "listed (128)"))
        assert got["far_ends"] == [] and got["by"] == ""
        assert got["error"] == "the committed intent could not be listed (128)"
        assert link_window("Lab", "core1", ["router ospf 1"], (LINKS, "")) == {}

    def test_the_real_deploy_hands_the_pipeline_its_window(self, tmp_path, monkeypatch):
        """Through the real `_deploy_one` and runner (tests/test_attention_actions_follow_outcome's
        harness, its stages stubbed, in its own store): the run's context carries the
        program's ports and the person holding the device."""
        import modules.pipeline as P
        monkeypatch.setattr("modules.config.list_data_path",
                            lambda name: str(tmp_path / "lists" / name))
        monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
        from tests.test_attention_actions_follow_outcome import NO_STARTUP, _apply
        seen = []
        real = P._end_link_windows
        monkeypatch.setattr(P, "_end_link_windows",
                            lambda ctx, **k: (seen.append(ctx.link_window), real(ctx, **k)))
        _apply(monkeypatch, startup=NO_STARTUP)
        (carried,) = [c for c in seen if c]
        (lw,) = carried.values()
        assert lw["device"] == "s4" and lw["interfaces"], lw
        assert lw["by"], "the run's hold names its person"


# ── The other restarts: a person's window and the controller app deploy ─────────────────────

@pytest.fixture
def restarts_store(tmp_path, monkeypatch):
    """A window that restarts its devices, in this test's own store; Grafana not configured."""
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    monkeypatch.setattr("modules.restarts._grafana", lambda name: _NoGrafana())
    return tmp_path


class TestTheOtherRestartsName:
    def test_a_persons_window_names_its_devices_far_ends(self, restarts_store, monkeypatch):
        from app import app
        from modules import neighbours
        monkeypatch.setattr(neighbours, "restart_far_ends", lambda network, devices: (
            neighbours.window_far_ends(LINKS, devices), ""))
        app.config["TESTING"] = True
        got = app.test_client().post("/restarts/planned", json={
            "list": "Default", "devices": ["edge2"], "minutes": 20, "why": "a line card swap"})
        assert got.status_code == 200, got.get_json()
        assert got.get_json()["record"]["expected"]["far_ends"] == [
            {"device": "core1", "interface": "GigabitEthernet3"}]

    def test_a_persons_window_with_intent_unread_is_refused_naming_why(
            self, restarts_store, monkeypatch):
        from app import app
        from modules import neighbours, restarts
        monkeypatch.setattr(neighbours, "restart_far_ends",
                            lambda network, devices: (None, "host_vars/core1.yml did not parse"))
        app.config["TESTING"] = True
        got = app.test_client().post("/restarts/planned", json={
            "list": "Default", "devices": ["edge2"], "minutes": 20, "why": "a line card swap"})
        assert got.status_code == 409
        assert got.get_json()["error"] == (
            "committed intent of Default could not be read (host_vars/core1.yml did not "
            "parse), so the far ends of edge2's links cannot be told: no window was recorded")
        assert restarts.planned_rows() == []

    def test_the_controller_app_deploys_window_names_the_switches_far_ends(
            self, restarts_store, monkeypatch):
        from modules import neighbours, restarts
        from modules.apps import deploy_op
        monkeypatch.setattr(neighbours, "restart_far_ends", lambda network, devices: (
            neighbours.window_far_ends(LINKS, devices), ""))
        into = {}
        now = time.time()
        got = deploy_op._declare("Lab", into)(["edge1"], now, now + 300, "ana@example.invalid",
                                              "controller app deploy 0123456789ab", [])
        assert got["ok"], got
        assert restarts.far_ends_of(into["window"]) == [
            {"device": "core1", "interface": "GigabitEthernet2"}]

    def test_the_controller_app_deploy_with_intent_unread_records_nothing(
            self, restarts_store, monkeypatch):
        from modules import neighbours, restarts
        from modules.apps import deploy_op
        monkeypatch.setattr(neighbours, "restart_far_ends",
                            lambda network, devices: (None, "no network is named 'Lab'"))
        now = time.time()
        got = deploy_op._declare("Lab", {})(["edge1"], now, now + 300, "ana@example.invalid",
                                            "controller app deploy 0123456789ab", [])
        assert got["ok"] is False and "no network is named 'Lab'" in got["error"]
        assert restarts.planned_rows() == []


# ── A far end that must not be disturbed (the operator, 2026-11-08, decision 6; C2805) ──────

@pytest.fixture
def netbox_lab(monkeypatch):
    """'Lab' as a NetBox-sourced network whose inventory (NetBox's shape, `_tags` the tags'
    slugs) holds core1, edge1 and edge2, edge2 tagged `mercury-hands-off`; the inventory is
    held in the returned dict, so a test can change it or make it unreadable."""
    from modules.inventory import source_config
    held = {"devices": [{"hostname": "core1", "ip": IP, "_tags": []},
                        {"hostname": "edge1", "ip": "192.0.2.51", "_tags": ["lab-a"]},
                        {"hostname": "edge2", "ip": "2001:db8:13::2",
                         "_tags": ["lab-a", "mercury-hands-off"]}]}
    monkeypatch.setattr(source_config, "load", lambda name: {
        "source": source_config.SOURCE_NETBOX if name == "Lab" else "local"})

    def devices(path):
        if held.get("error"):
            raise OSError(held["error"])
        return [dict(d) for d in held["devices"]]
    monkeypatch.setattr("modules.device.load_saved_devices", devices)
    # A NetBox network's deploy asks its protected set at stage 5 (C2782), before the windows:
    # this lab's protects nothing on its three devices, so the windows are what is judged.
    monkeypatch.setattr("modules.protected.for_network", lambda network: {
        "state": "ok", "source": "the test's protected set", "error": "",
        "objects": {d["hostname"]: {} for d in held["devices"]}})
    return held


class TestAHandsOffFarEnd:
    def _record(self, far, devices=("core1",), **kw):
        from modules import restarts
        now = time.time()
        return restarts.record_planned(list(devices), now, now + 300, "ana@example.invalid",
                                       "a port bounce of core1 Gi3", "test", list_name="Lab",
                                       far_ends=far, restarts=False, **kw)

    def test_a_window_naming_a_tagged_far_end_is_refused_naming_it(self, store, netbox_lab):
        from modules import restarts
        got = self._record([("edge1", "GigabitEthernet1"), ("edge2", "Gi1")])
        assert got["ok"] is False
        assert got["error"] == (
            "this window names edge2 Gi1 as a far end, and it carries NetBox's tag "
            "mercury-hands-off on Lab, so no operation on another device may take its link "
            "down or reset its adjacency (the operator, 2026-11-08): nothing was sent")
        assert restarts.planned_rows() == []

    def test_untagged_far_ends_are_recorded(self, store, netbox_lab):
        got = self._record([("edge1", "GigabitEthernet1")])
        assert got["ok"], got

    def test_the_tagged_device_aimed_at_itself_is_its_persons_choice(self, store, netbox_lab):
        """Only a far end is refused: the device's own window (a Reload of it, the lab's
        redeploy) names it among its devices, never as a far end."""
        got = self._record([("core1", "GigabitEthernet3")], devices=("edge2",))
        assert got["ok"], got

    def test_a_far_end_not_in_the_inventory_is_refused(self, store, netbox_lab):
        from modules import restarts
        netbox_lab["devices"] = netbox_lab["devices"][:2]
        got = self._record([("edge2", "Gi1")])
        assert got["ok"] is False and got["error"].startswith(
            "this window names edge2 as a far end, and it is not in Lab's inventory as read "
            "now, so whether it carries NetBox's tag mercury-hands-off cannot be told")
        assert restarts.planned_rows() == []

    def test_an_inventory_that_cannot_be_read_refuses(self, store, netbox_lab):
        netbox_lab["error"] = "the cache is not filled yet"
        got = self._record([("edge1", "GigabitEthernet1")])
        assert got["ok"] is False and got["error"] == (
            "Lab's inventory could not be read (the cache is not filled yet), so whether a far "
            "end carries NetBox's tag mercury-hands-off cannot be told: nothing was sent")

    def test_a_correction_records_what_happened(self, store, netbox_lab):
        """A correction records a window that already ran: refusing it would lose the record
        of what was done, not stop anything."""
        got = self._record([("edge2", "Gi1")],
                           correction="recorded late after the probe already ran on core1")
        assert got["ok"], got

    def test_the_deploy_naming_it_stops_before_the_send(self, runner, netbox_lab):
        from modules import restarts
        from modules.pipeline import PipelineRunner
        ctx = PipelineRunner(_ctx(dict(LINK_WINDOW))).run()
        assert runner == [], "nothing was pushed"
        assert ctx.final_status == "failed" and ctx.stages_failed == ["config_diff"]
        assert ("the window could not be recorded (this window names edge2 Gi1 as a far end, "
                "and it carries NetBox's tag mercury-hands-off on Lab") in ctx.error, ctx.error
        assert restarts.planned_rows() == []
