"""C487 (the operator, 2026-10-05): Needs attention for a second network filed Default's devices
under it, from a stale drift store: nine Critical "has drifted" rows naming Default's devices
from a run of 2026-08-30, "drift checking is switched off for throwaway, by nobody recorded" and
"the last drift check for throwaway is old (881 h)". The drift state's reader adopted the
installation-wide file (it predates per-network state) for ANY network with none of its own, and
wrote the copy into that network's folder.

The survey (every per-network store a reader or writer opens, and what it does when the network
has none of its own) found three more that wrote or acted outside the named network; each is
held here, on Default and Branch, Branch made through the real create path (C931):

- the drift state: a network with no run says "no drift check has run yet", writes nothing,
  and its first write holds only its own; only Default adopts the installation-wide file; a copy
  another network took before is not read as its own, and its next write drops it;
- Needs attention's per-network sources read the network the page names, not the
  installation's current list;
- a capture's queue item is closed in its own network's queue;
- a read of another network's golden runs no legacy rename in the active network's folder.
"""

import html as _html
import json
import os

import pytest

from tests.test_network_born_a_repository import _create, store  # noqa: F401 (the fixture)

#: Default's last run as the installation-wide file held it on the host (2026-08-30), and the
#: switch it recorded: disabled, by nobody.
LEGACY = {"disabled": True, "disabled_at": "2026-08-30T02:42:00Z", "disabled_by": None,
          "last_check_ts": 1756521551.0,
          "last_result": {"ok": True, "checked": 9, "inventory": 0, "drifted": 9,
                          "drifted_devices": [{"hostname": f"r{i}", "diff_lines": 4}
                                              for i in range(1, 6)]
                          + [{"hostname": f"s{i}", "diff_lines": 2} for i in range(1, 5)],
                          "triggered_by": "scheduled", "summary": "drift on all nine"}}


@pytest.fixture
def two(store):  # noqa: F811
    """Default and Branch (created on v2), and the installation-wide drift file Default held."""
    from modules import config

    _create(store, "Branch")
    legacy = os.path.join(config.DATA_DIR, "drift_state.json")
    with open(legacy, "w", encoding="utf-8") as fh:
        json.dump(LEGACY, fh)
    store["legacy"] = legacy
    store["branch_state"] = store["data"] / "lists" / "branch" / "drift_state.json"
    return store


def _status(name):
    from modules import drift_check as D

    return D.DriftChecker().status(name)


class TestTheDriftStateIsTheNetworksOwn:
    def test_a_network_with_no_run_has_none_yet_and_nothing_is_written(self, two):
        from modules import drift_check as D

        st = _status("Branch")
        assert st["last_run"] is None and st["disabled"] is False, st
        assert st["state"] == "idle"
        D.DriftChecker().next_ts("Branch")             # the scheduler's read
        assert not two["branch_state"].exists(), "a read wrote Default's state into Branch"

    def test_its_first_write_holds_only_its_own(self, two):
        from modules import drift_check as D

        D.set_disabled(False, actor="op@example.invalid", list_name="Branch")
        got = json.loads(two["branch_state"].read_text(encoding="utf-8"))
        assert "last_result" not in got and "migrated_from" not in got, got
        assert got["disabled"] is False

    def test_default_still_adopts_the_file_it_held(self, two):
        st = _status("Default")
        assert st["disabled"] is True
        assert st["last_run"]["summary"] == "drift on all nine"

    def test_a_copy_taken_before_is_not_read_as_the_networks_and_its_next_write_drops_it(
            self, two):
        """A network that adopted the file before this rule (the host's throwaway) holds the
        copy. Its own key written since (a person's switch) stays."""
        from modules import drift_check as D

        copy = dict(LEGACY, migrated_from=two["legacy"])
        two["branch_state"].write_text(json.dumps(copy), encoding="utf-8")
        st = _status("Branch")
        assert st["last_run"] is None and st["disabled"] is False, st
        D.set_disabled(True, actor="op@example.invalid", list_name="Branch")
        got = json.loads(two["branch_state"].read_text(encoding="utf-8"))
        assert "migrated_from" not in got and "last_result" not in got, got
        assert got["disabled"] is True and got["disabled_by"] == "op@example.invalid"

    def test_a_run_naming_another_network_is_not_this_ones(self, two):
        """The copy's other sign, when the installation file is gone."""
        os.remove(two["legacy"])
        two["branch_state"].write_text(json.dumps(
            {"last_check_ts": 5.0, "migrated_from": "x",
             "last_result": {"list": "Default", "drifted_devices": [{"hostname": "r1"}]}}),
            encoding="utf-8")
        assert _status("Branch")["last_run"] is None

    def test_c1140_drift_with_no_network_named_is_refused_never_the_active_ones(self, two):
        """C1140: drift's state, its switch, its run lock, a run and the scheduler's status and
        trigger took the active network when none was named; each is refused now, naming it,
        and nothing is written in the active network's folder."""
        from modules import drift_check as D

        default_state = two["data"] / "lists" / "default" / "drift_state.json"
        before = default_state.read_bytes() if default_state.exists() else None
        checker = D.DriftChecker()
        for call in (lambda: D._load_state(""), lambda: D._state_file(),  # noqa: SLF001
                     lambda: D._run_lock_path(""), lambda: D.running_now(),  # noqa: SLF001
                     lambda: D.set_disabled(True, actor="op@example.invalid"),
                     lambda: D.run_drift_check("scheduled"), lambda: checker.status(),
                     lambda: checker.trigger(), lambda: checker.is_running()):
            with pytest.raises(ValueError, match="no network named"):
                call()
        after = default_state.read_bytes() if default_state.exists() else None
        assert after == before, "an unnamed drift call wrote in the active network's folder"
        assert not os.path.isdir(os.path.join(two["data"], "drift_runs")), "a lock was made"


class TestADeletedNetworksFolderIsNeverMadeAgain:
    def test_c1092_a_drift_write_for_a_deleted_network_is_refused_and_a_read_makes_nothing(
            self, two, monkeypatch):
        """C1092: the accessor leaves a deleted network's folder unmade (C1074), but drift's
        atomic write and its lock file made it again; a writer is refused now, naming it, a
        read makes no folder, and a live network writes as before."""
        from modules import drift_check as D
        from modules import network_admin, network_store

        monkeypatch.setattr(network_admin, "is_deleted", lambda name: name == "Gone")
        gone = two["data"] / "lists" / "gone"
        with pytest.raises(network_store.NetworkDeleted, match="'Gone' was deleted"):
            D._save_state({"disabled": True}, "Gone")  # noqa: SLF001
        with pytest.raises(network_store.NetworkDeleted):
            D.set_disabled(True, actor="op@example.invalid", list_name="Gone")
        assert D._load_state("Gone") == {}  # noqa: SLF001
        assert not gone.exists(), sorted(p.name for p in gone.iterdir())
        D._save_state({"disabled": True}, "Branch")  # noqa: SLF001
        assert json.loads(two["branch_state"].read_text(encoding="utf-8"))["disabled"] is True

    def test_c1092_the_line_shape_store_of_a_deleted_network_is_refused_and_never_made(
            self, two, monkeypatch):
        """C1092: the line-shape store's lock and atomic write made a deleted network's folder
        again; a proposal, an approval and a run's measurement are refused now, naming it, and
        nothing is made, while a live network's proposal is held as before."""
        from modules import network_admin
        from modules.nsot import command_policy as CP

        monkeypatch.setattr(network_admin, "is_deleted", lambda name: name == "Gone")
        gone = two["data"] / "lists" / "gone"
        shape = "interface {interface} > description {description}"
        got = CP.propose("Gone", "cisco_ios", shape, by="ai:fixit", why="a fix")
        assert got["ok"] is False and "'Gone' was deleted" in got["words"], got
        assert CP.approve("Gone", "cisco_ios", shape, actor="op@example.invalid",
                          actor_verified="access", person=True, admin=True)["ok"] is False
        assert CP.record_measurement("Gone", "cisco_ios", [shape], device="edge1", run="r",
                                     outcome="ok", answer="") == []
        assert not gone.exists(), sorted(p.name for p in gone.iterdir())
        assert CP.propose("Branch", "cisco_ios", shape, by="ai:fixit", why="a fix")["ok"]


class TestThePipelineWritesOnlyToTheNetworkItCarries:
    def test_c1140_a_run_naming_no_network_is_refused_before_any_device(self):
        """C1140: a pipeline run whose context named no network asked the installation's
        active list which network it was writing to; it is refused now, naming it."""
        import threading

        from modules import pipeline as P

        ctx = P.PipelineContext(config_type="template", device_ips=["192.0.2.11"], params={},
                                ip_params_map={}, selected_devices=[], connections_pool={},
                                pool_lock=threading.Lock(), config_id="c1140")
        with pytest.raises(P.PipelineStageError, match="names no network"):
            P._list_of(ctx)                                           # noqa: SLF001
        ctx.list_name = "Branch"
        assert P._list_of(ctx) == "Branch"                            # noqa: SLF001


class TestNeedsAttentionReadsThePagesNetwork:
    """Each network holds a device, as C487's did (Default nine): a network with none marks
    its drift check "no devices yet" instead (tests/test_no_devices_yet.py, the operator,
    2026-11-05), and these tests are about which network the page reads."""

    def _page(self, client, monkeypatch, url):
        from modules import attention, device
        from modules.config import get_list_data_dir

        for name, ip in (("Default", "192.0.2.11"), ("Branch", "192.0.2.61")):
            device.save_device({"hostname": f"d-{name.lower()}", "ip": ip,
                                "device_type": "cisco_ios", "username": "u", "password": "p",
                                "secret": "s"},
                               os.path.join(get_list_data_dir(name), "devices.csv"))
        monkeypatch.setattr(attention, "SOURCES", (attention.drift_source,))
        r = client.get(url)
        assert r.status_code == 200, r.get_data(as_text=True)[:400]
        return _html.unescape(r.get_data(as_text=True))

    def test_the_second_network_says_no_drift_check_has_run_yet(self, two, monkeypatch):
        text = self._page(two["client"], monkeypatch, "/v2/attention?list=Branch")
        assert "No drift check has run yet for Branch" in text, text[:2000]
        for wrong in ("has drifted from its golden", "switched off for Branch", "is old"):
            assert wrong not in text, wrong
        assert not two["branch_state"].exists()

    def test_default_on_the_same_page_is_defaults(self, two, monkeypatch):
        text = self._page(two["client"], monkeypatch, "/v2/attention?list=Default")
        assert "r1 has drifted from its saved config" in text
        assert "Drift checking is switched off for Default" in text


class TestACaptureClosesItsOwnNetworksItem:
    def test_mark_done_names_the_network_and_leaves_the_active_ones(self, two):
        from modules import approval_queue as Q

        branch = Q.add_approval(action_type=Q.DRIFT_ACTION, description="drift on tw-a",
                                device_hostname="tw-a", device_ip="192.0.2.61",
                                list_name="Branch")
        default = Q.add_approval(action_type=Q.DRIFT_ACTION, description="drift on r1",
                                 device_hostname="r1", device_ip="192.0.2.11",
                                 list_name="Default")
        assert Q.mark_done(branch, "captured", actor="op", list_name="Branch")["ok"]
        assert [e["id"] for e in Q.get_pending("Branch")] == []
        assert [e["id"] for e in Q.get_pending("Default")] == [default]

    def test_c1140_a_queue_with_no_network_named_is_refused_never_the_active_ones(self, two):
        """C1140: an unnamed queue was the active network's; every caller carries its network,
        so none named is refused, naming it, and nothing is written to the active one's."""
        from modules import approval_queue as Q

        default = Q.add_approval(action_type=Q.DRIFT_ACTION, description="drift on r1",
                                 device_hostname="r1", device_ip="192.0.2.11",
                                 list_name="Default")
        for call in (lambda: Q.add_approval(action_type=Q.DRIFT_ACTION, description="x",
                                            device_hostname="r1", device_ip="192.0.2.11"),
                     lambda: Q.get_pending(), lambda: Q.read_pending(" "),
                     lambda: Q.get_all()):
            with pytest.raises(ValueError, match="no network was named"):
                call()
        assert [e["id"] for e in Q.get_all("Default")] == [default]


class TestAReadOfAnotherNetworkWritesNothingInTheActiveOne:
    def test_no_legacy_rename_in_the_active_networks_folder(self, two):
        from modules import goldens

        legacy = two["data"] / "lists" / "default" / "golden_configs"
        legacy.mkdir()
        (legacy / "192_0_2_11.cfg").write_text("! Golden config — r1 (192.0.2.11)\n",
                                                encoding="utf-8")
        before = sorted(os.listdir(legacy))
        goldens._golden_record("192.0.2.61", "Branch")
        assert sorted(os.listdir(legacy)) == before
        goldens._golden_record("192.0.2.11", "Default")     # the active list's own read does
        assert sorted(os.listdir(legacy)) == ["r1.cfg"]


class TestTheStaleReadsAndTheRotationsInventoryNameTheirNetwork:
    def test_c1140_no_network_named_is_refused_and_no_active_list_is_asked(self, two,
                                                                          monkeypatch):
        """C1140: `inventory.is_stale` and `stale_message`, and the rotation's inventory path
        (`credential_rotation._csv_path_for`), fell back to the installation's active list
        when no network was named; every caller carries its network, so none named is
        refused, naming it, and the active list is never asked. A network named is its own."""
        import os

        from modules import config, device, inventory
        from modules.nsot import credential_rotation as CR

        def asked(*_a, **_k):
            raise AssertionError("the installation's active list was asked")
        monkeypatch.setattr(config, "get_current_list_name", asked)
        monkeypatch.setattr(device, "get_current_device_list", asked)
        for call in (lambda: inventory.is_stale("192.0.2.11", ""),
                     lambda: inventory.is_stale("192.0.2.11", " "),
                     lambda: inventory.stale_message("192.0.2.11", "")):
            with pytest.raises(ValueError, match="inventory: no network named"):
                call()
        for name in ("", "  "):
            with pytest.raises(ValueError, match="credential rotation: no network named"):
                CR._csv_path_for(name)                                # noqa: SLF001
        # A network named is its own: Branch is a local list, so nothing of it is stale, and
        # its inventory is in its own folder.
        assert inventory.is_stale("192.0.2.11", "Branch") is False
        assert "192.0.2.11" in inventory.stale_message("192.0.2.11", "Branch")
        assert CR._csv_path_for("Branch") == os.path.join(             # noqa: SLF001
            config.get_list_data_dir("Branch"), os.path.basename(CR._csv_path_for("Default")))
