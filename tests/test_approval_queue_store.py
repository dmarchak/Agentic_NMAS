"""The approval queue's store holds across processes and never erases a decision
(CONCURRENCY_AUDIT R4, 2026-10-02).

Re-measured before the fix: `_save_queue` truncated in place with no lock, `_load_queue` read
an unreadable file as an empty queue, `get_pending()` and `get_all()` SAVED on every call
(the main page polls them from every tab every 30 s), and `resolve()` saved the list it read
before its execution again afterwards, over whatever the drift run had added meanwhile.

- two PROCESSES adding items at once lose none;
- a read writes nothing, an expired item included;
- an unreadable queue refuses every write (the file kept, a `.corrupt-` copy beside it) and
  is its own answer to a read: 503 with the reason, never an empty list;
- an item added while an approval executes is kept;
- two approvers at once: the second is told it is decided;
- a save replaces the file (a new inode), never a truncate in place.
"""

import json
import os
import subprocess
import sys
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CHILD = '''
import sys
sys.path.insert(0, {root!r})
from modules import approval_queue as Q
path, tag, net, n = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
Q._queue_path = lambda *a: path
for i in range(n):
    Q.add_approval("update_golden_config", f"{{tag}} {{i}}", f"{{net}}.{{i}}",
                   device_hostname=f"{{tag}}{{i}}")
'''


@pytest.fixture
def queue(tmp_path, monkeypatch):
    from modules import approval_queue as Q
    path = str(tmp_path / "approval_queue.json")
    monkeypatch.setattr(Q, "_queue_path", lambda *a: path)
    monkeypatch.setattr("modules.inventory.is_stale", lambda ip, ln="": False)
    return Q, path


def _add(Q, host="r1"):
    return Q.add_approval("update_golden_config", f"drift on {host}",
                          f"192.0.2.{int(host[1:]) if host[1:].isdigit() else 1}",
                          device_hostname=host)


class TestTwoProcesses:
    def test_two_processes_adding_at_once_lose_nothing(self, queue, tmp_path):
        Q, path = queue
        script = tmp_path / "child.py"
        script.write_text(CHILD.format(root=ROOT))
        # Distinct addresses: the queue keeps one pending item per device and kind.
        procs = [subprocess.Popen([sys.executable, str(script), path, tag, net, "40"],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                 for tag, net in (("a", "192.0.2"), ("b", "198.51.100"))]
        for p in procs:
            out, err = p.communicate(timeout=120)
            assert p.returncode == 0, err.decode()[-2000:]
        hosts = sorted(e["device_hostname"] for e in json.load(open(path)))
        assert hosts == sorted([f"a{i}" for i in range(40)] + [f"b{i}" for i in range(40)])


class TestReadsWriteNothing:
    def test_a_read_leaves_the_file_as_it_was_an_expired_item_included(self, queue):
        Q, path = queue
        _add(Q)
        entries = json.load(open(path))
        entries[0]["created_ts"] = time.time() - (Q.EXPIRY_HOURS + 1) * 3600
        open(path, "w").write(json.dumps(entries))
        before = (open(path, "rb").read(), os.stat(path).st_ino)
        assert Q.get_pending() == []
        assert Q.get_all()[0]["status"] == "expired", "expiry still applies, in memory"
        assert (open(path, "rb").read(), os.stat(path).st_ino) == before


class TestAnUnreadableQueue:
    def test_writes_refuse_and_the_file_is_kept(self, queue):
        from modules.filestore import StoreUnreadable
        Q, path = queue
        open(path, "w").write('[{"id": "x", "status": "pend')
        before = open(path, "rb").read()
        with pytest.raises(StoreUnreadable):
            _add(Q)
        assert Q.mark_done("x", actor="a")["unreadable"] is True
        assert Q.withdraw("x", "a reason given", "test")["unreadable"] is True
        assert open(path, "rb").read() == before
        assert [f for f in os.listdir(os.path.dirname(path)) if ".corrupt-" in f]

    def test_a_read_says_so_never_an_empty_queue(self, queue):
        from modules.filestore import StoreUnreadable
        Q, path = queue
        open(path, "w").write("{torn")
        with pytest.raises(StoreUnreadable):
            Q.get_pending()
        # What a person sees: Needs attention's approvals source (today's /drift/status
        # carried the count and its error until it left at 7.8, 2026-10-15). Unreadable is
        # its own answer, never zero rows.
        from modules import attention
        src = attention.approvals_source()
        assert src["state"] == "unreadable", src
        (row,) = src["rows"]
        assert row["kind"] == "unreadable" and "could not be read" in row["cause"], row


class TestNothingApprovesAndExecutes:
    """C783: the approve-and-execute path left with the AI family; an item closes only by a
    capture, a withdrawal or expiry, none of which acts on a device here."""

    def test_the_queues_public_operations_add_read_and_close_only(self):
        import inspect

        from modules import approval_queue as Q
        public = sorted(n for n, f in inspect.getmembers(Q, inspect.isfunction)
                        if f.__module__ == Q.__name__ and not n.startswith("_"))
        # get_pending_count left with /drift/status, its one caller (7.8, 2026-10-15).
        assert public == ["add_approval", "get_all", "get_pending",
                          "mark_done", "read_list", "read_pending", "supersede_drift",
                          "withdraw"]


class TestTheWrite:
    def test_a_save_replaces_the_file(self, queue):
        Q, path = queue
        _add(Q, "r1")
        inode = os.stat(path).st_ino
        _add(Q, "r2")
        assert os.stat(path).st_ino != inode, "truncated in place, not replaced"


class TestTheDiffIsMaskedAtRest:
    """C2821 (the operator, H11 W6, 2026-11-08): the drift check's diff carried r3's cleartext
    OSPF key into this store, outside the goldens. A diff is kept masked, by position and by
    every value the installation holds, read back from the file itself."""

    KEY = "Lab6Ospf9Key"            # a made-up key, long enough for the value rule

    def _diff(self):
        return ("--- golden\n+++ running\n@@ -1,2 +1,4 @@\n interface GigabitEthernet4\n"
                "+ ip ospf authentication message-digest\n"
                f"+ ip ospf message-digest-key 1 md5 {self.KEY}\n"
                "+ snmp-server community Wr1teCommunity9 RW\n")

    def test_a_key_in_its_position_is_never_stored(self, queue, monkeypatch):
        Q, path = queue
        monkeypatch.setattr("modules.redact.known_secret_values", lambda: {})
        Q.add_approval("update_golden_config", "drift on r3", "192.0.2.13",
                       device_hostname="r3", diff=self._diff())
        raw = open(path, encoding="utf-8").read()
        assert self.KEY not in raw and "Wr1teCommunity9" not in raw
        (entry,) = json.load(open(path, encoding="utf-8"))
        assert "+ ip ospf message-digest-key 1 md5 <redacted" in entry["diff"], entry["diff"]
        assert "+ ip ospf authentication message-digest" in entry["diff"], "the rest is kept"

    def test_a_value_the_installation_holds_is_masked_wherever_it_is(self, queue, monkeypatch):
        Q, path = queue
        monkeypatch.setattr("modules.redact.known_secret_values",
                            lambda: {"Pr0seValue77x": "a test secret"})
        Q.add_approval("update_golden_config", "drift on r3", "192.0.2.13",
                       device_hostname="r3", diff="+ description holds Pr0seValue77x by mistake\n")
        assert "Pr0seValue77x" not in open(path, encoding="utf-8").read()

    def test_c337_a_repeated_drift_keeps_one_item_with_the_newest_diff_masked(
            self, queue, monkeypatch):
        Q, path = queue
        monkeypatch.setattr("modules.redact.known_secret_values", lambda: {})
        first = Q.add_approval("update_golden_config", "drift on r3: 1 changed line",
                               "192.0.2.13", device_hostname="r3", diff="+ description one\n")
        again = Q.add_approval("update_golden_config", "drift on r3: 3 changed lines",
                               "192.0.2.13", device_hostname="r3", diff=self._diff())
        (entry,) = json.load(open(path, encoding="utf-8"))
        assert again == first == entry["id"]
        assert entry["description"] == "drift on r3: 3 changed lines"
        assert "+ ip ospf authentication message-digest" in entry["diff"]
        assert "description one" not in entry["diff"] and self.KEY not in entry["diff"]

    def test_values_that_cannot_be_read_still_mask_by_position(self, queue, monkeypatch):
        Q, path = queue

        def unreadable():
            raise OSError("the key file is unreadable")
        monkeypatch.setattr("modules.redact.known_secret_values", unreadable)
        Q.add_approval("update_golden_config", "drift on r3", "192.0.2.13",
                       device_hostname="r3", diff=self._diff())
        assert self.KEY not in open(path, encoding="utf-8").read()


class TestTheTimesAreUTC:
    """C1797: the queue's times never depend on the host's zone."""

    def test_c1797_an_entry_written_under_another_zone_reads_back_at_its_true_instant(
            self, queue, monkeypatch):
        from modules import history_sources as H
        Q, path = queue
        was = os.environ.get("TZ")
        os.environ["TZ"] = "America/Denver"
        time.tzset()
        try:
            _add(Q, "r1")
            entry = json.load(open(path, encoding="utf-8"))[0]
            Q.withdraw(entry["id"], "superseded", "test")
            entry = json.load(open(path, encoding="utf-8"))[0]
        finally:
            if was is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = was
            time.tzset()
        # Read back in the reader's zone, whatever it is: the same instant.
        want = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(entry["created_ts"]))
        assert H.iso(entry["created_at"]) == want
        assert entry["created_at"].endswith("Z") and entry["resolved_at"].endswith("Z")
        assert abs(H.epoch(entry["expires_at"]) - entry["created_ts"]
                   - Q.EXPIRY_HOURS * 3600) < 2
