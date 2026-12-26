"""C972's remainder: the NetBox import and the LAG reader leave out each network's OWN
excluded VRFs (`netbox_excluded_vrfs`, a per-network setting), where both read the Default
network's, so a named network's sync used Default's exclusion (the code said "the sync that
asks carries no list down to here yet").

On tests/test_settings_v2's temporary store of four networks: Branch declares its emulator's
management VRF, Default declares none.
"""

import ast
import inspect
import textwrap

from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)


def _declare_on_branch(vrfs=("mgmt-x",)):
    from modules import list_settings
    got = list_settings.write("Branch", {"netbox_excluded_vrfs": list(vrfs)})
    assert got.get("ok"), got


def test_each_network_reads_its_own_exclusion(networks):
    from modules import netbox_client as nc
    _declare_on_branch()
    assert nc.excluded_vrfs("Branch") == {"mgmt-x"}
    assert nc.excluded_vrfs("Default") == set(), "Branch's exclusion is not Default's"
    assert nc.excluded_vrfs() == set(), "no network carried reads Default's, as before"


def test_a_network_that_sets_none_inherits_defaults(networks):
    """The setting inherits as every network setting does: a network that sets nothing reads
    the Default network's value, and a standalone network (the fixture's Remote) does not."""
    from modules import list_settings
    from modules import netbox_client as nc
    assert list_settings.write("Default", {"netbox_excluded_vrfs": ["clab-mgmt"]}).get("ok")
    assert nc.excluded_vrfs("Lab-3") == {"clab-mgmt"}
    assert nc.excluded_vrfs("Remote") == set(), "a standalone network inherits nothing"
    _declare_on_branch()
    assert nc.excluded_vrfs("Branch") == {"mgmt-x"}


def test_the_sync_carries_its_network_to_each_device_write():
    """Parsed: the one call of `_upsert_device` in the sync passes `excluded` as
    `excluded_vrfs(list_name)`, the network being synced."""
    from modules import netbox_client as nc
    tree = ast.parse(textwrap.dedent(inspect.getsource(nc._sync_list_to_netbox_impl)))
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
             and getattr(n.func, "id", "") == "_upsert_device"]
    assert len(calls) == 1, "the sync writes each device through one call"
    (kw,) = [k for k in calls[0].keywords if k.arg == "excluded"]
    assert isinstance(kw.value, ast.Call) and kw.value.func.id == "excluded_vrfs"
    assert [a.id for a in kw.value.args] == ["list_name"], ast.dump(kw.value)


def test_the_lag_reader_leaves_out_each_networks_own(networks, monkeypatch):
    """Two networks in one read: each network's LAG is judged with its own exclusion."""
    from modules.readers import netbox_lag
    _declare_on_branch()
    seen = {}

    def network_lag(list_name, hosts, goldens, held, stored, skip):
        seen[list_name] = skip
        return {}
    monkeypatch.setattr(netbox_lag, "network_lag", network_lag)
    monkeypatch.setattr(netbox_lag, "netbox_holds", lambda *a, **k: {})
    monkeypatch.setattr(netbox_lag, "records", lambda *a, **k: {})
    netbox_lag.read(population=lambda: [("Default", "HEAD", ["r1"]), ("Branch", "HEAD", ["r2"])],
                    ready=lambda: (True, "", None, "http://netbox.example.invalid"),
                    goldens_for=lambda *a: ({}, {}, ""), links_for=lambda *a: {})
    assert seen == {"Default": set(), "Branch": {"mgmt-x"}}, seen
