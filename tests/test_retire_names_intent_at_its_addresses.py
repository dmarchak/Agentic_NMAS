"""C1433: Retire names, as still to remove, every other device's intent that points at an
address the retired device was known by (a static route, a neighbour, a server, an ACL),
never editing it. s3's static route to a retired router's loopback was found by hand
(C1422).

On tests/test_retire.py's world: r5 is retired, its intent a real router's
(tests/fixtures/committed/r2.yml, renamed); r4's intent is the same capture with its own
interface and routing taken out, and the entries under test put in.
"""

import copy
import os

import pytest
import yaml

import modules.nsot.retire as RT
from tests.test_retire import world  # noqa: F401  (the fixture)

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "committed", "r2.yml")


def _real(hostname: str) -> dict:
    with open(FIXTURE, encoding="utf-8") as fh:
        doc = yaml.safe_load(fh)
    return dict(copy.deepcopy(doc), hostname=hostname)


def _intent(world, docs: dict):  # noqa: F811
    from modules.nsot import hostvars
    for doc in docs.values():
        hostvars.write_committed(world["repo"], doc)
    got = world["R"]._commit_paths("Lab", [f"host_vars/{h}.yml" for h in docs], "intent", [],
                                   "test")
    assert got.get("ok") and got.get("commit"), got


def _r4(**entries) -> dict:
    """r4: the capture with no interface of r5's, its routing's own loopback (the router-id
    and the network statement) edited to r4's, then *entries*."""
    import json
    doc = _real("r4")
    doc["interfaces"] = []
    doc["routing"] = json.loads(json.dumps(doc["routing"]).replace("10.255.1.12", "10.255.1.14"))
    doc["static_routes"], doc["ntp_servers"] = [], []
    doc.update(entries)
    return doc


@pytest.fixture
def pointing(world):  # noqa: F811
    _intent(world, {"r5": _real("r5"), "r4": _r4(
        static_routes=[{"family": "ipv4", "spec": "10.255.1.12 255.255.255.255 10.255.2.12"},
                       {"family": "ipv6", "spec": "2001:DB8:1::12/128 2001:DB8:2:C::1"}],
        ntp_servers=["2001:db8:1:0::12"])})
    return world


def _pointing(p):
    return [w for w in p["survives"] if "intent naming" in w["what"]]


def test_another_devices_intent_at_its_addresses_is_named_still_to_remove(pointing):
    before = pointing["R"].git(pointing["repo"], "rev-parse", "HEAD")[1].strip()
    p = RT.plan("Lab", "r5", "replaced by r9")
    [w] = _pointing(p)
    assert w["what"].startswith(
        "r4's intent naming 10.255.1.12, 10.255.2.12, 2001:db8:1::12, 2001:db8:2:c::1 "), w
    for where in ("static_routes[0].spec", "static_routes[1].spec", "ntp_servers[0]"):
        assert where in w["what"], (where, w["what"])
    assert w["how"].startswith("still to remove: r5 was known by those addresses") and \
        "retire edits no other device's intent, so change r4's intent and deploy it" in w["how"]
    assert any(n.startswith("r4's intent naming") for n in p["not_doing"]), p["not_doing"]
    assert pointing["R"].git(pointing["repo"], "rev-parse", "HEAD")[1].strip() == before, \
        "a plan is a read: nothing committed"


def test_a_mask_is_never_one_of_its_addresses(pointing):
    """r4's static route carries r5's mask (255.255.255.255) beside its address; the mask is
    no address r5 was known by."""
    [w] = _pointing(RT.plan("Lab", "r5", "replaced by r9"))
    assert "255.255" not in w["what"], w["what"]


def test_a_link_local_address_is_never_one_of_its_addresses():
    """A link-local IPv6 address names a link, and each neighbour on it has its own."""
    got = RT.own_addresses({"interfaces": [{"name": "Gi2", "ipv4": "192.0.2.15 255.255.255.0",
                                            "ipv6": ["FE80::5 link-local", "2001:DB8::5/64"]}]})
    assert got == {"192.0.2.15", "2001:db8::5"}, got


def test_nothing_named_when_no_other_intent_points_at_it(world):  # noqa: F811
    _intent(world, {"r5": _real("r5"), "r4": _r4()})
    assert _pointing(RT.plan("Lab", "r5", "replaced by r9")) == []


def test_its_management_address_alone_is_enough(world):  # noqa: F811
    """A device whose intent holds no interface address is still known by its management
    address (its row's), and an intent naming that is named."""
    _intent(world, {"r4": _r4(ntp_servers=["192.0.2.15"])})
    [w] = _pointing(RT.plan("Lab", "r5", "replaced by r9"))
    assert w["what"] == "r4's intent naming 192.0.2.15 (at ntp_servers[0])", w


def test_many_paths_are_counted_past_five(world):  # noqa: F811
    _intent(world, {"r4": _r4(static_routes=[
        {"family": "ipv4", "spec": f"198.51.{i}.0 255.255.255.0 192.0.2.15"}
        for i in range(8)])})
    [w] = _pointing(RT.plan("Lab", "r5", "replaced by r9"))
    assert w["what"].endswith("static_routes[4].spec and 3 more)"), w["what"]
