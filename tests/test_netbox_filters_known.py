"""C1226: every filter the product sends NetBox is one NetBox declares, and the fake answers a
filter NetBox does not know as NetBox does.

NetBox IGNORES a filter name it does not know (measured on the lab's NetBox 2026-10-17:
``dcim/devices/?no_such_filter=1`` counted every device, the control ``name=<absent>`` none). A
misspelt or retired filter would turn `_nb_first` into "the first object", and a get-or-create
would adopt an unrelated one; the fake answered such a filter with no match, the wrong answer,
so no test could see it. The names NetBox declares come from its own OpenAPI schema, read from
the lab's NetBox 4.6.9 (tests/fixtures/netbox/filters.json); the product's filters from its
source, by parsing (tests/netbox_filters.py).
"""

from tests import netbox_filters as F
from tests.fake_netbox import FakeNetBox

BASE = "http://127.0.0.1:9"


def test_c1226_every_filter_the_product_sends_is_one_netbox_declares():
    found = F.calls()
    assert len(found) >= 75, "floor: the product's NetBox reads are found"
    pairs = {(c["endpoint"], k) for c in found if c["endpoint"] for k in c["filters"]}
    assert len(pairs) >= 35, "floor: their filters are read, spreads included"
    assert ("ipam/prefixes", "vrf_id") in pairs, "a spread's keys are read (`_ensure_prefix`)"
    assert F.problems(found, F.known()) == []


def test_c1226_a_filter_netbox_does_not_declare_is_found():
    """The planted case: a misspelt filter, and an endpoint the fixture lacks."""
    names = F.known()
    planted = [{"file": "m.py", "line": 1, "endpoint": "dcim/devices",
                "filters": ["name", "sit_id"], "dynamic": False},
               {"file": "m.py", "line": 2, "endpoint": "dcim/nowhere", "filters": [],
                "dynamic": False}]
    got = F.problems(planted, names)
    assert len(got) == 2 and "dcim/devices/?sit_id=" in got[0] and "dcim/nowhere/" in got[1]


def test_c1226_the_fake_ignores_a_filter_netbox_does_not_know_as_netbox_does():
    fake = FakeNetBox()
    for i, name in enumerate(("r1", "r2"), start=1):
        fake.store.setdefault("dcim/devices", []).append({"id": i, "name": name})

    def count(**params):
        return len(fake.get(f"{BASE}/api/dcim/devices/", params=params).json()["results"])

    assert count(no_such_filter="1") == 2, "NetBox answers as if unfiltered"
    assert count(name="absent") == 0, "control: a filter NetBox knows still filters"
    assert count(name="r1", no_such_filter="1") == 1
