"""A new secret store is NOTICED, not discovered later.

Four times a store existed that `nmas-check-secret-storage` did not know
about -- netbox_modified.json, netbox_created_ids.json, and (2026-09-25)
credential_profiles.json and secret.key, both 0664, beneath a run that
printed "every file holding a secret is owner-only". Now every file under
data/ must match a declared class, and one that matches none fails the run.
"""

import importlib.machinery
import importlib.util
import os
import stat

import pytest


def _checker():
    loader = importlib.machinery.SourceFileLoader(
        "secret_checker_under_test", "scripts/nmas-check-secret-storage")
    spec = importlib.util.spec_from_loader("secret_checker_under_test", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


C = _checker()

#: The live data/ inventory, measured on the NMAS host 2026-09-25 (one
#: representative per group). The table must classify every one.
LIVE = ["agent_activity.json", "agent_timers.json", "ai_debug.log",
        "ai_usage_log.jsonl", "chat_histories/main.json", "checkpoints/main.json",
        "config_cache/10_255_1_24.json", "credential_profiles.json",
        "device_lists.json", "drift_state.json", "jenkins_checks.json", "key.key",
        "lists/default/config_repo/golden/r1.cfg",
        "lists/default/approval_queue.json", "lists/default/change_log.json",
        "lists/default/compliance_policy.json", "lists/default/devices.csv",
        "lists/default/devices.csv.bak-20260920T211420",
        "lists/default/devices.csv.pre-platform", "lists/default/drift_state.json",
        "lists/default/network_kb.json", "lists/default/pipeline_commits.json",
        "lists/default/playbooks/index.json", "lists/default/pre_change/r1.cfg",
        "lists/default/proto_topology_cache.json", "lists/default/remote.json",
        "lists/default/topology_positions.json", "lists/default/variables.json",
        "lists/default/golden_configs/r1.cfg", "netbox_created_ids.json",
        "netbox_modified.json", "netbox_sync_status.json",
        "pipeline_audit/tpl-s4.json", "provider_config.json", "quick_actions.json",
        "reveal_audit.jsonl", "secret.key", "user_settings.json",
        "user_settings.json.bak-2026-09-24-070743"]


def _tree(tmp_path, files):
    for rel, mode in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x")
        p.chmod(mode)
    return C.classify_data_tree(str(tmp_path))


def test_the_live_inventory_is_fully_classified(tmp_path):
    got = _tree(tmp_path, {rel: 0o600 for rel in LIVE})
    assert got["unclassified"] == [], got["unclassified"]
    assert sum(got["counts"].values()) == len(LIVE)
    assert got["counts"]["secret"] >= 9, "floor: the secret class is populated"


def test_a_new_file_is_UNCLASSIFIED_until_declared(tmp_path):
    got = _tree(tmp_path, {"key.key": 0o600, "new_store.json": 0o600,
                           "lists/default/tokens.db": 0o600})
    assert got["unclassified"] == ["lists/default/tokens.db", "new_store.json"]


@pytest.mark.parametrize("rel", ["credential_profiles.json", "secret.key",
                                 "lists/default/devices.csv"])
def test_a_loose_secret_store_fails(tmp_path, rel):
    got = _tree(tmp_path, {rel: 0o664})
    assert [r for r, _ in got["loose"]] == [rel]


def test_config_bearing_files_are_reported_not_failed_on_mode(tmp_path):
    got = _tree(tmp_path, {"config_cache/a.json": 0o664,
                           "lists/default/config_repo/golden/r1.cfg": 0o664})
    assert got["loose"] == [] and got["counts"]["config"] == 2


def _files(tmp_path, files):
    """*files*: ``{rel: (mode, content)}``; the tree classified. An empty *content* is an
    empty file (a lock that holds nothing)."""
    for rel, (mode, content) in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        p.chmod(mode)
    return C.classify_data_tree(str(tmp_path))


class TestTheLockRule:
    """C2440: 2,042 files the host held were UNCLASSIFIED, 106 of them `filestore.PathLock`
    lock files beside their stores (opened O_CREAT, never written). An empty lock the table
    does not name is plain; a lock holding bytes is a holder record, declared by its writer or
    UNCLASSIFIED."""

    def test_an_empty_lock_beside_a_store_is_plain(self, tmp_path):
        got = _files(tmp_path, {"attention_record.json.lock": (0o600, ""),
                                "lists/default/heal/decisions.jsonl.take.lock": (0o600, ""),
                                "locks/kea-fragment-1bac6a676283ff33.lock": (0o600, "")})
        assert got["unclassified"] == [] and got["counts"] == {"plain": 3}

    def test_a_lock_holding_bytes_is_not_plain_by_the_rule(self, tmp_path):
        got = _files(tmp_path, {"new_store.json.lock": (0o600, '{"pid": 1}')})
        assert got["unclassified"] == ["new_store.json.lock"]

    def test_a_declared_holder_record_lock_takes_its_declared_class(self, tmp_path):
        got = _files(tmp_path, {"device_ops/default/r1.lock": (0o600, '{"pid": 1}'),
                                "ssh_slots/192.0.2.1/0.lock": (0o600, "a person (pid 1)"),
                                "drift_runs/default.lock": (0o600, '{"pid": 1}')})
        assert got["unclassified"] == [] and got["counts"] == {"no-secret": 3}

    def test_a_secret_stores_lock_stays_secret(self, tmp_path):
        """The table first: a lock its secret store's pattern names is held to 0600, never
        made plain by the rule (the host held five beside removed networks' devices.csv)."""
        rel = "lists_removed/relay_probe-20261019T213129Z/devices.csv.lock"
        got = _files(tmp_path, {rel: (0o664, "")})
        assert got["counts"] == {"secret": 1}
        assert [r for r, _ in got["loose"]] == [rel]


class TestTheAtomicTemporary:
    """`filestore.write_atomic`'s temporary (``<store>.tmp-`` and mkstemp's eight characters)
    holds its store's content, so it takes its store's class."""

    def test_a_temporary_takes_its_stores_class(self, tmp_path):
        got = _files(tmp_path, {"attention_record.json.tmp-901ly2q8": (0o600, "x"),
                                "lists/default/reads/a.json.tmp-05__gzbh": (0o600, "x")})
        assert got["unclassified"] == []
        assert got["counts"] == {"no-secret": 1, "config": 1}

    def test_a_loose_temporary_of_a_secret_store_fails(self, tmp_path):
        got = _files(tmp_path, {"snmp_traps.json.tmp-k7eyk56k": (0o664, "x")})
        assert got["counts"] == {"secret": 1}
        assert [r for r, _ in got["loose"]] == ["snmp_traps.json.tmp-k7eyk56k"]

    def test_a_temporary_of_an_undeclared_store_stays_unclassified(self, tmp_path):
        got = _files(tmp_path, {"new_store.json.tmp-abcd1234": (0o600, "x"),
                                "snmp_traps.json.tmp-not-mkstemp": (0o600, "x")})
        assert got["unclassified"] == ["new_store.json.tmp-abcd1234",
                                       "snmp_traps.json.tmp-not-mkstemp"]


class TestARemovedNetwork:
    """`network_admin` moves a deleted network's folder whole to
    ``lists_removed/<folder>-<UTC>``: each file keeps its class under lists/."""

    R = "lists_removed/w2_walk-20261016T234131Z/"

    def test_its_device_csv_is_secret_and_held_to_0600(self, tmp_path):
        got = _files(tmp_path, {self.R + "devices.csv": (0o664, "x")})
        assert got["counts"] == {"secret": 1}
        assert [r for r, _ in got["loose"]] == [self.R + "devices.csv"]

    def test_its_other_files_take_their_networks_classes(self, tmp_path):
        got = _files(tmp_path, {self.R + "config_repo/.git/HEAD": (0o664, "x"),
                                self.R + "deploy_receipts.jsonl": (0o600, "x"),
                                self.R + "source.json": (0o600, "x"),
                                self.R + "config_repo.lock.holder": (0o600, "pid 1")})
        assert got["unclassified"] == [] and got["loose"] == []
        assert got["counts"] == {"config": 1, "no-secret": 2, "plain": 1}


@pytest.mark.parametrize("rel, kind", [
    ("lists/default/settings.json", "secret"),           # list_settings seals its SECRET_KEYS
    ("breakglass_exports.jsonl", "secret"),             # breakglass.currency_digest per device
    ("lists/default/reads/20261008T152722517607Z-c3aa.json", "config"),
    ("lists/default/privileged/20261008T200944087734Z-381d.json", "config"),
    ("assistant_threads/1c61.past/20261129T182106Z-573a71e3.jsonl", "config"),
    ("readers/logs-buffer/logs-tail/r1.json", "config"),
    ("readers/dhcp.json", "no-secret"),
    ("console_servers.json", "no-secret"),
    ("time_zones.json", "plain"),
])
def test_the_stores_the_host_held_land_in_their_writers_class(tmp_path, rel, kind):
    """C2440: a representative of the host's unclassified shapes, classed by what its writer
    puts in it."""
    got = _files(tmp_path, {rel: (0o600, "x")})
    assert got["counts"] == {kind: 1}, got


def test_c4497_a_parked_rotation_password_is_a_secret_held_to_0600(tmp_path):
    """C4497: a credential rotation's parked password lies under the network's repository,
    whose files are config; it is a secret, so a loose one fails, and the repository's other
    files stay config."""
    from modules.nsot.credential_rotation import STAGING_REL

    parked = f"lists/default/config_repo/{STAGING_REL}/edge1.enc"
    got = _files(tmp_path, {parked: (0o600, "x"),
                            "lists/default/config_repo/golden/edge1.cfg": (0o600, "x")})
    assert got["counts"] == {"secret": 1, "config": 1}, got
    got = _files(tmp_path / "loose", {parked: (0o640, "x")})
    assert [r for r, _ in got["loose"]] == [parked]


@pytest.mark.parametrize("rel", ["lists/default/settings.json", "breakglass_exports.jsonl"])
def test_a_loose_new_secret_store_fails(tmp_path, rel):
    got = _files(tmp_path, {rel: (0o664, "x")})
    assert [r for r, _ in got["loose"]] == [rel]


def test_the_credential_store_is_written_owner_only(tmp_path, monkeypatch):
    """The main credential store was 0664: written by a plain open()."""
    from modules import credentials
    target = tmp_path / "credential_profiles.json"
    monkeypatch.setattr(credentials, "_FILE", str(target))
    old = os.umask(0o002)
    try:
        with credentials._lock:            # every save holds it (C157)
            credentials._save({"profiles": {}, "device_overrides": {}})
    finally:
        os.umask(old)
    assert stat.S_IMODE(target.stat().st_mode) == 0o600


def test_the_session_key_is_created_owner_only(tmp_path):
    """Parsed, never matched as a substring: app.py's session key is assigned from
    `read_or_create_key` (R30), which creates the file owner-only under a loose umask."""
    import ast

    from modules.config import read_or_create_key

    tree = ast.parse(open("app.py", encoding="utf-8").read())
    assigned = [n.value for n in tree.body if isinstance(n, ast.Assign)
                and any(getattr(t, "attr", "") == "secret_key" for t in n.targets)]
    assert [getattr(v.func, "id", "") for v in assigned if isinstance(v, ast.Call)] == \
        ["read_or_create_key"]
    assert ast.unparse(assigned[0].args[0]) == "SECRET_KEY_FILE"
    path = tmp_path / "secret.key"
    old = os.umask(0o002)
    try:
        read_or_create_key(str(path), lambda: os.urandom(24))
    finally:
        os.umask(old)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_the_device_csv_is_written_owner_only(tmp_path):
    """devices.csv holds every device's encrypted credentials; it was 0664."""
    from modules import device
    path = tmp_path / "devices.csv"
    path.write_text("")
    path.chmod(0o664)
    old = os.umask(0o002)
    try:
        device.write_devices_csv([], str(path))
    finally:
        os.umask(old)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
