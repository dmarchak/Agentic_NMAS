"""One-shot authorization for NetBox writes.

Confirming an import or removal must authorize *that operation only*. It must
not leave NetBox open for writes, and it must not still be valid if NetBox
changed between the preview the operator approved and the confirm they clicked.

Two independent conditions are required before any write executes:

* ``netbox_allow_writes`` — the persistent master switch, meaning "writes are
  permitted at all". Never flipped as a side effect of confirming.
* A single-use token bound to a hash of the previewed plan.
"""

import time

import pytest

from modules import netbox_authz
from modules.netbox_authz import (
    compute_plan_hash, consume_token, issue_token, verify_plan_unchanged,
)
from tests.fake_clock import patch_clock


@pytest.fixture(autouse=True)
def clean_tokens():
    netbox_authz.clear_tokens()
    yield
    netbox_authz.clear_tokens()


def _plan(*names):
    return {"creates": [{"endpoint": "dcim/devices", "name": n, "id": -1,
                         "payload": {"name": n}} for n in names]}


class TestPlanHash:
    def test_same_plan_same_hash(self):
        assert compute_plan_hash(_plan("R1", "R2")) == compute_plan_hash(_plan("R1", "R2"))

    def test_different_plan_different_hash(self):
        assert compute_plan_hash(_plan("R1")) != compute_plan_hash(_plan("R1", "R2"))

    def test_order_insensitive(self):
        """The plan is built from a thread pool, so ordering varies."""
        assert compute_plan_hash(_plan("R1", "R2")) == compute_plan_hash(_plan("R2", "R1"))

    def test_synthetic_ids_ignored(self):
        """Placeholder ids depend on visit order and carry no identity."""
        a = {"creates": [{"endpoint": "dcim/interfaces", "name": "Gi1",
                          "id": -1, "payload": {"device": -2}}]}
        b = {"creates": [{"endpoint": "dcim/interfaces", "name": "Gi1",
                          "id": -9, "payload": {"device": -7}}]}
        assert compute_plan_hash(a) == compute_plan_hash(b)

    def test_real_ids_are_significant(self):
        """A delete of object 5 is not the same approval as a delete of 6."""
        a = {"deletes": [{"endpoint": "dcim/devices", "name": "R1", "id": 5}]}
        b = {"deletes": [{"endpoint": "dcim/devices", "name": "R1", "id": 6}]}
        assert compute_plan_hash(a) != compute_plan_hash(b)

    def test_payload_change_detected(self):
        a = {"updates": [{"endpoint": "dcim/devices", "name": "R1", "id": 5,
                          "payload": {"status": "active"}}]}
        b = {"updates": [{"endpoint": "dcim/devices", "name": "R1", "id": 5,
                          "payload": {"status": "offline"}}]}
        assert compute_plan_hash(a) != compute_plan_hash(b)

    def test_empty_plan_is_stable(self):
        assert compute_plan_hash({}) == compute_plan_hash({"creates": []})

    def test_every_field_of_an_entry_is_bound(self):
        """Lab 7 (b)'s mutation sample (2026-10-17): the hash ignoring an entry's NAME
        (`entry.get(None, "")`) or its ENDPOINT survived every test, since each test that
        changed a plan also changed its length. Changed alone, each must move the hash: a
        create of R2 is not the approval a create of R1 was, and a device is not an
        interface."""
        base = {"creates": [{"endpoint": "dcim/devices", "name": "R1", "id": -1,
                             "payload": {"name": "x"}}]}
        renamed = {"creates": [dict(base["creates"][0], name="R2")]}
        moved = {"creates": [dict(base["creates"][0], endpoint="dcim/interfaces")]}
        assert compute_plan_hash(base) != compute_plan_hash(renamed)
        assert compute_plan_hash(base) != compute_plan_hash(moved)

    def test_a_list_in_a_payload_is_bound_by_its_contents(self):
        """Lab 7 (b): a list inside a payload (tags, tagged VLANs) normalised to a list of
        placeholders (`_normalize(None)` for each item) survived: a changed tag list would
        have passed the confirm. Only the synthetic ids inside it collapse."""
        a = {"updates": [{"endpoint": "dcim/devices", "name": "R1", "id": 5,
                          "payload": {"tags": [1, 2]}}]}
        b = {"updates": [{"endpoint": "dcim/devices", "name": "R1", "id": 5,
                          "payload": {"tags": [1, 3]}}]}
        assert compute_plan_hash(a) != compute_plan_hash(b)
        c = {"updates": [{"endpoint": "dcim/devices", "name": "R1", "id": 5,
                          "payload": {"tags": [1, -4]}}]}
        d = {"updates": [{"endpoint": "dcim/devices", "name": "R1", "id": 5,
                          "payload": {"tags": [1, -9]}}]}
        assert compute_plan_hash(c) == compute_plan_hash(d)


class TestTokenLifecycle:
    def test_token_works_once(self):
        token = issue_token("import", "Lab", "hash1")["token"]
        ok, err, approved = consume_token(token, "import", "Lab")
        assert ok and approved == "hash1"

    def test_token_cannot_be_replayed(self):
        """The whole point of one-shot: confirming twice must not write twice."""
        token = issue_token("import", "Lab", "hash1")["token"]
        assert consume_token(token, "import", "Lab")[0] is True
        ok, err, _ = consume_token(token, "import", "Lab")
        assert ok is False
        # WHICH state, with its operand (2026-09-28): "expired or already
        # used" named neither, and hid a third.
        assert err.startswith("This confirmation was already used, ")
        assert "expired" not in err

    def test_unknown_token_refused(self):
        """The third state, the one that happened: a token this server never
        issued (the import preview had masked it on its way out)."""
        ok, err, _ = consume_token("<redacted:token>", "import", "Lab")
        assert ok is False
        assert "not one this server issued" in err and "did not arrive intact" in err
        assert "expired" not in err and "already used" not in err

    def test_token_expires(self, monkeypatch):
        """A confirmation left open in a browser tab must not stay valid."""
        token = issue_token("import", "Lab", "hash1", ttl=60)["token"]
        later = time.time() + 3600
        patch_clock(monkeypatch, netbox_authz, now=lambda: later)
        ok, err, _ = consume_token(token, "import", "Lab")
        assert ok is False
        # Both operands: how long ago it expired, and the window.
        assert err.startswith("This confirmation expired 3540 s ago. The window is 60 s")
        assert "computed 3600 s ago" in err

    def test_a_token_is_expired_at_its_expiry_instant(self, monkeypatch):
        """Lab 7 (b): the purge's `expires_at <= now` read as `<` survived; the window is
        `ttl` seconds and not one instant more."""
        patch_clock(monkeypatch, netbox_authz, now=lambda: 1000.0)
        token = issue_token("import", "Lab", "hash1", ttl=60)["token"]
        patch_clock(monkeypatch, netbox_authz, now=lambda: 1060.0)
        ok, err, _ = consume_token(token, "import", "Lab")
        assert ok is False and err.startswith("This confirmation expired 0 s ago")

    def test_token_bound_to_operation(self):
        """A remove token must not authorize an import."""
        token = issue_token("remove", "Lab", "hash1")["token"]
        ok, err, _ = consume_token(token, "import", "Lab")
        assert ok is False
        assert "different operation" in err

    def test_token_bound_to_list(self):
        token = issue_token("import", "Lab", "hash1")["token"]
        ok, err, _ = consume_token(token, "import", "Production")
        assert ok is False
        assert "different device list" in err

    def test_failed_consume_still_burns_the_token(self):
        """No retry loop: a rejected token is gone, not re-usable."""
        token = issue_token("import", "Lab", "hash1")["token"]
        consume_token(token, "import", "WrongList")
        ok, _, _ = consume_token(token, "import", "Lab")
        assert ok is False

    def test_tokens_are_unguessable_and_distinct(self):
        tokens = {issue_token("import", "Lab", "h")["token"] for _ in range(50)}
        assert len(tokens) == 50
        assert all(len(t) >= 32 for t in tokens)


CHILD = '''
import sys
sys.path.insert(0, {root!r})
from modules import config
config.DATA_DIR = sys.argv[1]
from modules import netbox_authz as Z
if sys.argv[2] == "issue":
    print(Z.issue_token("import", "Lab", "hash-from-the-child")["token"])
else:
    print(Z.consume_token(sys.argv[3], "import", "Lab")[0])
'''


def _child(tmp_path, *args) -> str:
    import os
    import subprocess
    import sys
    from modules import config
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    script = tmp_path / "child.py"
    script.write_text(CHILD.format(root=root))
    got = subprocess.run([sys.executable, str(script), config.DATA_DIR, *args],
                         capture_output=True, text=True, timeout=120)
    assert got.returncode == 0, got.stderr[-2000:]
    return got.stdout.strip().splitlines()[-1]


class TestAcrossProcesses:
    """C1512: a confirm that lands on another worker process than its preview's is judged by
    the same store: issued in one process, it is consumed in another exactly once."""

    def test_a_token_another_process_issued_is_consumed_here_once(self, tmp_path):
        token = _child(tmp_path, "issue")
        ok, err, approved = consume_token(token, "import", "Lab")
        assert (ok, err, approved) == (True, "", "hash-from-the-child")
        ok, err, _ = consume_token(token, "import", "Lab")
        assert ok is False and err.startswith("This confirmation was already used, ")

    def test_a_token_this_process_issued_is_spent_for_another(self, tmp_path):
        token = issue_token("import", "Lab", "hash1")["token"]
        assert _child(tmp_path, "consume", token) == "True"
        ok, err, _ = consume_token(token, "import", "Lab")
        assert ok is False and err.startswith("This confirmation was already used, ")

    def test_the_store_keeps_no_token_only_its_digest(self):
        import hashlib
        token = issue_token("import", "Lab", "hash1")["token"]
        text = open(netbox_authz._path(), encoding="utf-8").read()
        assert token not in text
        assert hashlib.sha256(token.encode()).hexdigest() in text

    def test_a_spent_confirmation_keeps_only_when_it_was_used(self):
        """What a spent confirmation confirmed (its operation, network and plan hash) leaves the
        store when it is used: the refusal of a second use reads its time alone."""
        import hashlib
        import json
        token = issue_token("import", "Lab", "hash1")["token"]
        assert consume_token(token, "import", "Lab")[0] is True
        with open(netbox_authz._path(), encoding="utf-8") as fh:
            store = json.load(fh)
        spent = store["spent"][hashlib.sha256(token.encode()).hexdigest()]
        assert list(spent) == ["used_at"] and isinstance(spent["used_at"], float), spent
        assert "hash1" not in json.dumps(store)
        ok, err, _ = consume_token(token, "import", "Lab")
        assert ok is False and err.startswith("This confirmation was already used, ")

    def test_an_unreadable_store_refuses_and_consumes_nothing(self):
        token = issue_token("import", "Lab", "hash1")["token"]
        path = netbox_authz._path()
        good = open(path, encoding="utf-8").read()
        open(path, "w", encoding="utf-8").write("{not json")
        ok, err, _ = consume_token(token, "import", "Lab")
        assert ok is False and "could not be read" in err
        open(path, "w", encoding="utf-8").write(good)
        assert consume_token(token, "import", "Lab")[0] is True, "nothing was consumed"


class TestPlanReverification:
    def test_unchanged_plan_passes(self):
        plan = _plan("R1", "R2")
        ok, err = verify_plan_unchanged(compute_plan_hash(plan), plan)
        assert ok

    def test_changed_plan_aborts(self):
        """Someone added a device in NetBox between preview and confirm."""
        approved = compute_plan_hash(_plan("R1", "R2"))
        ok, err = verify_plan_unchanged(approved, _plan("R1"))
        assert ok is False
        assert "NetBox changed since preview" in err


class TestMasterSwitchIndependence:
    """Confirming must never turn the master switch on by itself. Through
    `netbox_ops.authorize`, the one confirm v2's NetBox page calls (today's
    route-level `_authorize` wrapped it until the NetBox tab left at 7.8,
    2026-10-17)."""

    # The switch moving only with a confirm that passes, and never with a plain one, is
    # driven through the core with the real switch in test_netbox_switch_after_confirm.py
    # (C330).

    @staticmethod
    def _authorize(data, recompute):
        from modules import netbox_ops
        try:
            netbox_ops.authorize(data, "import", "Lab", recompute, actor="ops@example.com")
        except netbox_ops.Refused as exc:
            return False, exc.payload, exc.status
        return True, None, 0

    def test_master_switch_checked_before_token_is_burned(self, monkeypatch):
        """An unauthorized instance must not consume the operator's token."""
        from modules import netbox_guard
        monkeypatch.setattr(netbox_guard, "writes_allowed", lambda: False)

        token = issue_token("import", "Lab", "hash1")["token"]
        ok, err, status = self._authorize({"token": token}, recompute=lambda: {})
        assert ok is False and status == 403
        assert netbox_authz.active_token_count() == 1, "token was burned despite 403"

    def test_authorize_rejects_missing_token(self, monkeypatch):
        from modules import netbox_guard
        monkeypatch.setattr(netbox_guard, "writes_allowed", lambda: True)
        ok, err, status = self._authorize({}, recompute=lambda: {})
        assert ok is False and status == 400

    def test_authorize_rejects_changed_plan(self, monkeypatch):
        from modules import netbox_guard
        monkeypatch.setattr(netbox_guard, "writes_allowed", lambda: True)

        approved = compute_plan_hash(_plan("R1", "R2"))
        token = issue_token("import", "Lab", approved)["token"]
        ok, err, status = self._authorize({"token": token}, recompute=lambda: _plan("R1"))
        assert ok is False and status == 409
        assert "NetBox changed since preview" in err["error"]
        assert err["stale"] is True

    def test_authorize_accepts_matching_plan(self, monkeypatch):
        from modules import netbox_guard
        monkeypatch.setattr(netbox_guard, "writes_allowed", lambda: True)

        plan = _plan("R1", "R2")
        token = issue_token("import", "Lab", compute_plan_hash(plan))["token"]
        ok, err, status = self._authorize({"token": token}, recompute=lambda: plan)
        assert ok is True and err is None
