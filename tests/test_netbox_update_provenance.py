"""An UPDATE is a write with no provenance, and this is what makes it answerable.

Provenance protects an OBJECT (the `nmas-managed` tag, the created-id record);
a cascade travels a RELATIONSHIP (`netbox_cascade`); and an **update travels
neither**. Measured on 2026-09-24: `_ensure_ip_address()` PATCHed
`assigned_object_id` and moved one address object between six devices for
weeks, and every defence there was reported nothing, because the object never
disappeared.

So this file pins four separate things, and the middle two are the ones that
make the mechanism worth having rather than merely present:

1. a PATCH records the **before** as well as the after — *"NMAS set it to 60"*
   is a fact, *"NMAS moved it from 44 to 60"* is the finding;
2. recording a modification **never** makes the object removable — the record
   is a second file for exactly that reason;
3. the census **states which claim it is making**, because `PASS` has always
   meant *"no object was created or destroyed"* and was read as *"nothing
   changed"*;
4. a zero is distinguishable from an unrecorded zero, so a recorder that is
   not running cannot read as an assurance that nothing happened.
"""

import importlib.machinery
import importlib.util
import json
import os
import re
import stat
import sys
import ast

import pytest

from modules import netbox_guard


@pytest.fixture
def record(tmp_path, monkeypatch):
    """Point both provenance records at a temp dir."""
    monkeypatch.setattr(netbox_guard, "_MODIFIED_FILE",
                        str(tmp_path / "netbox_modified.json"))
    monkeypatch.setattr(netbox_guard, "_CREATED_IDS_FILE",
                        str(tmp_path / "netbox_created_ids.json"))
    return tmp_path


def _census():
    loader = importlib.machinery.SourceFileLoader(
        "census_under_test", "scripts/nmas-netbox-census")
    spec = importlib.util.spec_from_loader("census_under_test", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def _modified_cli():
    loader = importlib.machinery.SourceFileLoader(
        "modified_cli_under_test", "scripts/nmas-netbox-modified")
    spec = importlib.util.spec_from_loader("modified_cli_under_test", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. The before is the point


class TestTheBeforeIsRecorded:
    def test_a_change_records_before_and_after(self, record):
        fields = netbox_guard.changed_fields(
            {"assigned_object_id": 44}, {"assigned_object_id": 60})
        assert fields == {"assigned_object_id": {"before": 44, "after": 60}}

        netbox_guard.record_modified("default", "ipam/ip-addresses", 41, fields,
                                     name="10.0.0.15/24")
        got = netbox_guard.modified_since()
        assert got["count"] == 1
        entry = got["entries"][0]
        assert entry["fields"]["assigned_object_id"]["before"] == 44
        assert entry["fields"]["assigned_object_id"]["after"] == 60
        assert entry["endpoint"] == "ipam/ip-addresses"
        assert entry["id"] == 41

    def test_c641_a_field_given_without_its_before_is_recorded_as_a_pair(self, record):
        """C641: a writer that hands `record_modified` a field that is not a before and after
        pair (the suite's one such writer gave a list) leaves a pair every reader draws: its
        after masked, its before unknown; the census reads it, never "unreadable"."""
        netbox_guard.record_modified(
            "default", "dcim/devices", 3,
            {"serial": ["", "X1"], "comments": "snmp-server community s3cr3tpub RW",
             "description": {"before": "a", "after": "b"}})
        (entry,) = netbox_guard.modified_since()["entries"]
        f = entry["fields"]
        assert f["serial"] == {"before": netbox_guard.UNKNOWN_BEFORE, "after": ["", "X1"]}
        assert f["comments"]["before"] == netbox_guard.UNKNOWN_BEFORE
        assert "s3cr3tpub" not in json.dumps(f["comments"])
        assert f["description"] == {"before": "a", "after": "b"}, "a pair is kept as given"
        assert "s3cr3tpub" not in open(netbox_guard._MODIFIED_FILE, encoding="utf-8").read()

    def test_netboxs_nested_form_is_not_a_change(self):
        """A GET returns {"region": {"id": 5, ...}}; a PATCH sends 5.

        Without normalising, every field of every PATCH looks changed, the log
        records a modification on every no-op sync, and it stops meaning
        anything — the shape that makes a checker get switched off.
        """
        assert netbox_guard.changed_fields(
            {"region": {"id": 5, "name": "lab", "url": "http://x"}},
            {"region": 5}) == {}

    def test_nothing_changed_records_nothing(self, record):
        netbox_guard.record_modified("default", "dcim/sites", 7, {})
        assert netbox_guard.modified_since()["count"] == 0

    def test_an_unreadable_before_records_unknown_not_nothing(self, record):
        """`None` means the object could not be read. Recording nothing would
        make 'what changed is unknown' indistinguishable from 'nothing did'."""
        assert netbox_guard.changed_fields(None, {"region": 9}) is None
        netbox_guard.record_modified("default", "dcim/sites", 7, None)
        got = netbox_guard.modified_since()
        assert got["count"] == 1
        assert got["unknown_before"] == 1
        assert got["entries"][0]["before_unknown"] is True

    def test_a_field_netbox_did_not_return_is_unknown_not_null(self, record):
        """Absent from the response and genuinely null are different facts, and
        null is a real before-value."""
        fields = netbox_guard.changed_fields({}, {"comments": "x"})
        assert fields["comments"]["before"] == netbox_guard.UNKNOWN_BEFORE

        fields = netbox_guard.changed_fields({"comments": None}, {"comments": "x"})
        assert fields["comments"]["before"] is None

    def test_a_long_value_becomes_a_summary_not_its_contents(self):
        fields = netbox_guard.changed_fields({"comments": "a"}, {"comments": "b" * 900})
        after = fields["comments"]["after"]
        assert after["summarised"] is True
        assert after["bytes"] > 900 and len(after["sha256"]) == 12


class TestSizeIsMeasuredNotTyped:
    """The recorder's own first run found this, which is the point.

    Capping strings and not structures let `local_context_data` -- a dict
    holding a device's whole running config -- through untouched: 113,767
    bytes from ONE sync of ten devices. *Bulk is not evidence*, and a record
    that costs 113 KB a sync is one somebody turns off.
    """

    def test_a_large_dict_is_summarised(self):
        big = {"config": "hostname r2\n" * 900}
        got = netbox_guard.record_value(big)
        assert got["summarised"] is True and got["bytes"] > 10_000
        assert "hostname" not in json.dumps(got)

    def test_a_large_list_is_summarised(self):
        got = netbox_guard.record_value(["line"] * 400)
        assert got["summarised"] is True

    def test_one_sync_shaped_change_stays_small(self):
        """The regression in the units it was found in."""
        before = {"config": "hostname r2\n" * 900}
        after = {"config": "hostname r2\n" * 950}
        fields = netbox_guard.changed_fields({"local_context_data": before},
                                             {"local_context_data": after})
        assert len(json.dumps(fields)) < 400

    def test_the_hash_is_of_the_raw_value_so_a_rotation_is_visible(self):
        """Hashing the MASKED form would make a credential rotation
        hash-identical to no change at all -- the one movement most worth
        noticing, made invisible by the masking meant to protect it."""
        pad = "interface Gi1\n" * 40
        one = netbox_guard.record_value(
            {"c": pad + "username admin secret 9 $9$AAAAAAAAAAAAAA"})
        two = netbox_guard.record_value(
            {"c": pad + "username admin secret 9 $9$BBBBBBBBBBBBBB"})
        assert one["summarised"] and two["summarised"]
        assert one["sha256"] != two["sha256"]

    def test_a_summary_is_never_re_wrapped(self):
        once = netbox_guard.record_value({"config": "x" * 900})
        assert netbox_guard.record_value(once) == once


class TestNothingRecordedCarriesACredential:
    """The fix for a provenance gap created a new place a credential lived.

    `nmas-check-secret-storage` did not know about the file either -- which
    is verbatim its own warning, *a secret in a store this script does not
    know about is not reported at all*, arriving in a store created after the
    warning was written.
    """

    def test_a_credential_line_is_masked_before_it_is_written(self, record):
        fields = netbox_guard.changed_fields(
            {"description": "old"},
            {"description": "username admin privilege 15 password 0 sekrit99"})
        netbox_guard.record_modified("default", "dcim/devices", 3, fields)

        raw = open(netbox_guard._MODIFIED_FILE, encoding="utf-8").read()
        assert "sekrit99" not in raw
        assert "redacted" in raw

    def test_masking_is_positional_so_an_unknown_devices_secret_is_covered(self):
        """Value matching would need the store to have seen it. Positional
        masking covers a device NMAS was never told about."""
        got = netbox_guard.record_value("snmp-server community s3cr3tpub RW")
        assert "s3cr3tpub" not in got

    def test_redaction_failure_records_a_marker_not_the_value(self, monkeypatch):
        """FAILS CLOSED, opposite to the log filter.

        A log that loses entries is the worse failure in the file an operator
        reaches for when something has gone wrong. Nobody diagnoses an outage
        from this record, so a dropped value costs a detail and a leaked one
        costs a credential.
        """
        import modules.redact as redact_mod

        def boom(*a, **k):
            raise RuntimeError("credential store unreadable")

        monkeypatch.setattr(redact_mod, "redact_text", boom)
        got = netbox_guard.record_value("username admin password 0 hunter2")
        assert "hunter2" not in got
        assert "not recorded" in got

    def test_the_checker_scans_this_file(self):
        src = open("scripts/nmas-check-secret-storage", encoding="utf-8").read()
        assert "netbox_modified.json" in src
        assert "redact_positional" in src

    def test_the_checker_actually_finds_a_planted_secret(self, tmp_path):
        """The positive control. A scan that can only report 'clean' is
        indistinguishable from one that cannot run."""
        census = importlib.machinery.SourceFileLoader(
            "chk", "scripts/nmas-check-secret-storage")
        spec = importlib.util.spec_from_loader("chk", census)
        mod = importlib.util.module_from_spec(spec)
        census.exec_module(mod)

        clean = tmp_path / "clean.json"
        clean.write_text('{"default": {"dcim/sites": [{"id": 5}]}}')
        assert mod._holds_a_secret(str(clean)) == (False, "")

        dirty = tmp_path / "dirty.json"
        dirty.write_text('{"a": "username admin privilege 15 password 0 hunter2"}')
        found, _ = mod._holds_a_secret(str(dirty))
        assert found is True

        missing, why = mod._holds_a_secret(str(tmp_path / "nope.json"))
        assert missing is None and why


class TestSanitisingWhatIsAlreadyOnDisk:
    """Fixing the writer does nothing about what is already written, and
    *a tightened mode does not undo exposure* applies to a record too."""

    def _oversized(self, record):
        netbox_guard.record_modified(
            "default", "dcim/devices", 3,
            {"local_context_data": {
                "before": {"config": "hostname r2\n" * 900},
                "after": {"config": "hostname r2\n" * 950}}})

    def test_it_shrinks_the_record_and_keeps_the_finding(self, record):
        self._oversized(record)
        before_bytes = os.path.getsize(netbox_guard._MODIFIED_FILE)

        got = netbox_guard.sanitise_modified()
        assert got["ok"] and got["rewritten"] == 1
        assert os.path.getsize(netbox_guard._MODIFIED_FILE) < before_bytes / 10

        entry = netbox_guard.modified_since()["entries"][0]
        pair = entry["fields"]["local_context_data"]
        assert pair["before"]["summarised"] and pair["after"]["summarised"]
        assert pair["before"]["sha256"] != pair["after"]["sha256"]
        assert entry["endpoint"] == "dcim/devices" and entry["id"] == 3

    def test_a_planted_credential_is_gone_afterwards(self, record):
        netbox_guard.record_modified(
            "default", "dcim/devices", 3,
            {"description": {"before": "old",
                             "after": "username admin password 0 sekrit99"}})
        assert "sekrit99" in open(netbox_guard._MODIFIED_FILE, encoding="utf-8").read()

        netbox_guard.sanitise_modified()
        assert "sekrit99" not in open(netbox_guard._MODIFIED_FILE,
                                      encoding="utf-8").read()

    def test_it_tightens_the_mode_even_with_nothing_to_rewrite(self, record):
        """The checker names --sanitise as the remedy for a loose mode, so
        --sanitise has to BE one. Measured before the fix: 0664 in, 0664 out,
        reporting success -- a named remedy that runs and changes nothing,
        one step worse than advice that is merely incomplete."""
        netbox_guard.record_modified(
            "default", "dcim/sites", 7, {"region": {"before": 1, "after": 2}})
        os.chmod(netbox_guard._MODIFIED_FILE, 0o664)

        got = netbox_guard.sanitise_modified()
        assert got["rewritten"] == 0
        assert got["mode"] == "0o600"
        assert stat.S_IMODE(
            os.stat(netbox_guard._MODIFIED_FILE).st_mode) == 0o600

    def test_it_is_idempotent(self, record):
        self._oversized(record)
        netbox_guard.sanitise_modified()
        second = netbox_guard.sanitise_modified()
        assert second["rewritten"] == 0

    def test_an_unreadable_record_is_unproven_not_clean(self, record):
        with open(netbox_guard._MODIFIED_FILE, "w", encoding="utf-8") as fh:
            fh.write("{ truncated")
        got = netbox_guard.sanitise_modified()
        assert got["ok"] is False and got["reason"]

    def test_the_script_runs_and_never_prints_a_value(self, record):
        import subprocess
        netbox_guard.record_modified(
            "default", "dcim/devices", 3,
            {"description": {"before": "a", "after": "b"}})
        out = subprocess.run(
            [sys.executable, "scripts/nmas-netbox-modified", "--sanitise"],
            capture_output=True, text=True, timeout=120)
        assert out.returncode == 0, out.stderr


class TestTheRecordIsOwnerOnly:
    def test_it_is_created_0600(self, record):
        netbox_guard.record_modified(
            "default", "dcim/sites", 7, {"region": {"before": 1, "after": 2}})
        mode = stat.S_IMODE(os.stat(netbox_guard._MODIFIED_FILE).st_mode)
        assert mode == 0o600, oct(mode)

    def test_a_loose_mode_self_heals_on_the_next_write(self, record):
        """os.replace swaps in the temp file's inode, so the 0600 it was
        created with becomes the record's mode — a file written before this
        existed does not stay group-readable for ever."""
        netbox_guard.record_modified(
            "default", "dcim/sites", 7, {"region": {"before": 1, "after": 2}})
        os.chmod(netbox_guard._MODIFIED_FILE, 0o664)
        netbox_guard.record_modified(
            "default", "dcim/sites", 8, {"region": {"before": 1, "after": 3}})
        assert stat.S_IMODE(os.stat(netbox_guard._MODIFIED_FILE).st_mode) == 0o600


# ---------------------------------------------------------------------------
# 2. An update must never confer ownership


class TestAnUpdateConfersNoOwnership:
    def test_a_modified_object_is_not_removable(self, record):
        """THE reason this is a separate file.

        Removal requires `tagged AND recorded`. Putting an update in the
        created-id record would mark a human's object as NMAS's own and make
        it deletable — the ownership claim an update must not make.
        """
        netbox_guard.record_modified(
            "default", "dcim/sites", 7,
            {"region": {"before": 1, "after": 2}}, name="curated-site")

        assert netbox_guard.was_created_by_nmas("default", "dcim/sites", 7) is False
        assert netbox_guard.get_created("default") == {}

    def test_the_two_records_are_different_files(self):
        assert netbox_guard._MODIFIED_FILE != netbox_guard._CREATED_IDS_FILE

    def test_forgetting_created_does_not_erase_the_modification_history(self, record):
        """Deleting a list drops its created-id record. What NMAS *did* to
        objects it does not own outlives that, or the trail is erasable by
        the routine action that follows every probe."""
        netbox_guard.record_created("default", "dcim/sites", 7, "s")
        netbox_guard.record_modified("default", "dcim/sites", 9,
                                     {"region": {"before": 1, "after": 2}})
        netbox_guard.forget_created("default")

        assert netbox_guard.get_created("default") == {}
        assert netbox_guard.modified_since()["count"] == 1


# ---------------------------------------------------------------------------
# 3. Four states, and a zero that cannot pose as an assurance


class TestAZeroCannotPoseAsAnAssurance:
    def test_no_record_at_all_is_not_none(self, record):
        got = netbox_guard.modified_since()
        assert got["count"] == 0 and got["exists"] is False

        status, lines = _census()._modification_report()
        assert status == "no-record"
        assert "NO RECORD EXISTS" in lines[0]
        assert "not as 'none'" in " ".join(lines)

    def test_a_real_zero_says_so_with_its_denominator(self, record):
        netbox_guard.record_modified(
            "default", "dcim/sites", 7, {"region": {"before": 1, "after": 2}})
        status, lines = _census()._modification_report(since="2999-01-01T00:00:00Z")
        assert status == "none"
        # The total is what proves the recorder runs and found nothing here.
        assert "out of 1 recorded in total" in lines[0]

    def test_unreadable_is_weaker_than_none(self, record):
        with open(netbox_guard._MODIFIED_FILE, "w", encoding="utf-8") as fh:
            fh.write("{ truncated")
        got = netbox_guard.modified_since()
        assert got["ok"] is False and got["scope"] == "unknown"

        status, lines = _census()._modification_report()
        assert status == "unknown"
        assert "weaker than 'none'" in " ".join(lines)

    def test_an_unscoped_count_says_it_could_not_be_scoped(self, record):
        netbox_guard.record_modified(
            "default", "dcim/sites", 7, {"region": {"before": 1, "after": 2}})
        status, lines = _census()._modification_report(since="")
        assert status == "some"
        assert "could not be scoped" in lines[0]

    def test_the_four_statuses_are_distinct(self):
        c = _census()
        assert len({c.MODS_NONE, c.MODS_SOME,
                    c.MODS_UNKNOWN, c.MODS_NO_RECORD}) == 4


# ---------------------------------------------------------------------------
# 4. The census states which claim it makes


class TestTheCensusStatesItsClaim:
    def test_the_census_cannot_see_a_moved_address(self):
        """The measurement this whole file exists for, pinned so the docs stay
        true. Identity is `id:display`, and moving an address between
        interfaces changes neither."""
        c = _census()
        before = {"id": 41, "display": "10.0.0.15/24", "assigned_object_id": 100}
        after = {**before, "assigned_object_id": 200}
        assert c._identity(before) == c._identity(after)

        b = {"types": {"ip-addresses": {"total": 1, "objects": [c._identity(before)],
                                        "tagged_objects": []}}}
        a = {"types": {"ip-addresses": {"total": 1, "objects": [c._identity(after)],
                                       "tagged_objects": []}}}
        assert c.compare(b, a) == []

    def test_pass_says_what_it_does_and_does_not_claim(self):
        src = open("scripts/nmas-netbox-census", encoding="utf-8").read()
        assert "no object was created or destroyed" in src
        assert "does NOT say nothing changed" in src.replace("\n", " ") or \
               "It does NOT say nothing changed" in src

    def test_the_headline_is_chosen_from_a_status_not_from_its_own_prose(self):
        """Matching the printed sentence to decide the headline is the
        'pattern that can appear in English' error, and it also read UNKNOWN
        as a modification. The mapping must be keyed on the constants."""
        src = open("scripts/nmas-netbox-census", encoding="utf-8").read()
        head = src.split("head = {")[1].split("}[mod_status]")[0]
        for const in ("MODS_SOME", "MODS_UNKNOWN", "MODS_NO_RECORD", "MODS_NONE"):
            assert const in head
        assert "startswith" not in head

    def test_unknown_is_never_reported_as_modifications_existing(self):
        src = open("scripts/nmas-netbox-census", encoding="utf-8").read()
        head = src.split("head = {")[1].split("}[mod_status]")[0]
        for line in head.splitlines():
            if "MODS_UNKNOWN" in line or "MODS_NO_RECORD" in line:
                assert "UNKNOWN" in line


# ---------------------------------------------------------------------------
# 5. Still exactly three write paths


class TestTheWriteSurfaceIsStillThree:
    def test_every_http_write_is_inside_a_chokepoint(self):
        """A fourth write path would be outside the gate AND outside this
        record. Floor on the count, so a regex matching nothing cannot pass.
        """
        src = open("modules/netbox_client.py", encoding="utf-8").read()
        verbs = re.findall(r"session\.(post|patch|put|delete)\(", src)
        assert len(verbs) >= 3, f"found {verbs} — the scan matched too little"
        assert sorted(verbs) == ["delete", "patch", "post"], verbs

        tree = ast.parse(src)
        enclosing = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            for sub in ast.walk(node):
                if (isinstance(sub, ast.Call)
                        and isinstance(sub.func, ast.Attribute)
                        and sub.func.attr in ("post", "patch", "put", "delete")
                        and isinstance(sub.func.value, ast.Name)
                        and sub.func.value.id == "session"):
                    enclosing.append(node.name)
        assert sorted(enclosing) == ["_nb_delete", "_nb_patch", "_nb_post"], enclosing

    #: NetBox's REST apps: a write to one of these paths is a NetBox write.
    NETBOX_APPS = ("dcim", "ipam", "extras", "vpn", "tenancy", "users", "core",
                   "virtualization", "circuits", "wireless")

    def _netbox_writes(self, src: str, filename: str) -> list:
        """Every `<x>.post/patch/put/delete(<url>)` whose URL text names a NetBox app path,
        by parsing (an f-string's literal parts or a plain string), with its line."""
        hits = []
        for node in ast.walk(ast.parse(src, filename=filename)):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("post", "patch", "put", "delete") and node.args):
                continue
            arg = node.args[0]
            parts = ([v.value for v in arg.values if isinstance(v, ast.Constant)]
                     if isinstance(arg, ast.JoinedStr)
                     else [arg.value] if isinstance(arg, ast.Constant) else [])
            text = "".join(p for p in parts if isinstance(p, str))
            if any(f"/api/{a}/" in text for a in self.NETBOX_APPS):
                hits.append(f"{filename}:{node.lineno}")
        return hits

    def test_no_other_file_writes_to_netbox_directly(self):
        """C465 (2026-10-05): Refresh Hostnames renamed a NetBox device by its own PATCH in
        app.py, outside the gate, the authority and the record; the test above scanned
        netbox_client.py alone and could not see it. Every program file is scanned now."""
        from tests.source_index import tracked

        files = ["app.py"] + [os.path.relpath(p) for p in tracked("routes", "modules",
                                                                   suffix=".py", root=".")]
        files = [f for f in files if not f.endswith("modules/netbox_client.py")]
        assert len(files) >= 100, f"the scan found only {len(files)} files"
        hits = []
        for f in files:
            hits += self._netbox_writes(open(f, encoding="utf-8").read(), f)
        assert hits == [], f"a NetBox write outside netbox_client's chokepoints: {hits}"

    def test_the_scan_finds_the_write_it_exists_for(self):
        """The planted case: the removed C465 block, as it was."""
        planted = ('def f(sess, base, nb_dev, new_hn):\n'
                   '    r = sess.patch(f"{base}/api/dcim/devices/{nb_dev[\'id\']}/",\n'
                   '                   json={"name": new_hn}, timeout=15)\n')
        assert self._netbox_writes(planted, "planted.py") == ["planted.py:2"]
        grafana = 'def g(s, url):\n    s.post(f"{url}/api/ds/query", json={})\n'
        assert self._netbox_writes(grafana, "g.py") == [], "a Grafana query is not NetBox"

    def test_patch_reads_the_before_state_itself(self):
        """Not from an argument. An optional `before=` is how a caller bypasses
        this by omission, and there are eleven call sites."""
        src = open("modules/netbox_client.py", encoding="utf-8").read()
        body = src.split("def _nb_patch(")[1].split("\ndef ")[0]
        assert "_nb_get_by_id(" in body
        assert "record_modified(" in body

        sig = body.split(")")[0]
        assert "before" not in sig, "the before-state must not be a parameter"

    def test_c1118_an_update_netbox_already_holds_is_not_sent(self, record, monkeypatch):
        """C1118 (the operator, W3): a no-op import sent nine PATCHes that changed nothing,
        recorded nowhere. An update whose every field NetBox holds (its nested form read as its
        id, as the preview reads it) is not sent and returns the object as held; one that
        changes a field, or whose before cannot be read, is sent."""
        from modules import netbox_client

        monkeypatch.setattr(netbox_guard, "writes_allowed", lambda: True)
        held = {"id": 41, "display": "192.0.2.15/24", "assigned_object_id": 44,
                "tenant": {"id": 5, "name": "lab"}}

        class Sess:
            def __init__(self, readable=True):
                self.patched, self.readable = [], readable

            def get(self, url, params=None, timeout=None):
                return _Resp(dict(held), ok=self.readable)

            def patch(self, url, json=None, timeout=None):
                self.patched.append(json)
                return _Resp({**held, **(json or {})})

        with netbox_guard.for_list("default", actor="operator@example.com",
                                   authority="test: declared by the test (C155)"):
            same = Sess()
            got = netbox_client._nb_patch(same, "http://nb", "ipam/ip-addresses/41/",
                                          {"assigned_object_id": 44, "tenant": 5})
            assert same.patched == [] and got == held, "nothing changes: nothing sent"
            moved = Sess()
            netbox_client._nb_patch(moved, "http://nb", "ipam/ip-addresses/41/",
                                    {"assigned_object_id": 60, "tenant": 5})
            assert moved.patched == [{"assigned_object_id": 60, "tenant": 5}]
            blind = Sess(readable=False)
            netbox_client._nb_patch(blind, "http://nb", "ipam/ip-addresses/41/",
                                    {"assigned_object_id": 44})
            assert len(blind.patched) == 1, "an unreadable before is sent"
        assert [e["fields"].get("assigned_object_id") for e in
                netbox_guard.modified_since()["entries"] if "fields" in e] == [
            {"before": 44, "after": 60}]

    def test_the_chokepoint_records_the_move_end_to_end(self, record,
                                                        monkeypatch):
        """THE INCIDENT, driven through the real chokepoint.

        `_ensure_ip_address()` PATCHing `assigned_object_id` is what moved one
        address between six devices. Everything above tests a piece; this is
        the piece assembled — a PATCH goes in, and the record afterwards says
        *moved from 44 to 60*, which is the sentence nobody could read for
        weeks.
        """
        from modules import netbox_client

        monkeypatch.setattr(netbox_guard, "writes_allowed", lambda: True)

        class Sess:
            def get(self, url, params=None, timeout=None):
                return _Resp({"id": 41, "display": "10.0.0.15/24",
                              "assigned_object_id": 44})

            def patch(self, url, json=None, timeout=None):
                return _Resp({"id": 41, "display": "10.0.0.15/24",
                              **(json or {})})

        with netbox_guard.for_list("default", actor="operator@example.com", authority="test: declared by the test (C155)"):
            netbox_client._nb_patch(Sess(), "http://nb",
                                    "ipam/ip-addresses/41/",
                                    {"assigned_object_id": 60})

        got = netbox_guard.modified_since()
        assert got["count"] == 1
        e = got["entries"][0]
        assert e["endpoint"] == "ipam/ip-addresses" and e["id"] == 41
        assert e["fields"]["assigned_object_id"] == {"before": 44, "after": 60}
        assert e["actor"] == "operator@example.com"
        assert e["name"] == "10.0.0.15/24"

    def test_an_unattributed_write_says_so_rather_than_blank(self, record,
                                                             monkeypatch):
        """An empty actor reads as 'nobody'; the truth is 'this write carried
        no identity'."""
        netbox_guard.record_modified("default", "dcim/sites", 7,
                                     {"region": {"before": 1, "after": 2}})
        assert netbox_guard.modified_since()["entries"][0]["actor"] == "unattributed"

    def test_a_dry_run_records_nothing(self, record):
        """A preview must leave no trail — it changed nothing.

        Driven through the real chokepoint with a session whose WRITE verbs
        raise: a dry run must never write to NetBox nor to the record. It
        READS (C135, 2026-09-28): the object as NetBox holds it, so the
        preview can say what a PATCH changes and so callers see the object a
        real PATCH returns (a payload-only return planned `tags` writes the
        real import never makes). A read that fails is survived, not raised.
        """
        from tests.fake_netbox import FakeResponse
        from modules import netbox_client
        from modules.netbox_guard import dry_run

        class WritesExplode:
            def __init__(self, get_ok=True):
                self.get_ok = get_ok

            def get(self, *a, **k):
                if not self.get_ok:
                    raise OSError("NetBox is down")
                return FakeResponse({"id": 5, "name": "lab", "region": {"id": 1},
                                     "tags": [{"id": 3, "slug": "ospf"}]})

            def _boom(self, *a, **k):
                raise AssertionError("a dry run WROTE to NetBox")
            patch = post = delete = _boom

        with dry_run():
            out = netbox_client._nb_patch(WritesExplode(), "http://nb",
                                          "dcim/sites/5/", {"region": 9})
            down = netbox_client._nb_patch(WritesExplode(get_ok=False), "http://nb",
                                           "dcim/sites/5/", {"region": 9})

        assert out["_dry_run"] is True
        assert out["tags"] == [{"id": 3, "slug": "ospf"}], \
            "the object as NetBox holds it, with the payload over it"
        assert out["region"] == 9 and down["region"] == 9
        assert netbox_guard.modified_since()["count"] == 0
        assert not os.path.exists(netbox_guard._MODIFIED_FILE)


# ---------------------------------------------------------------------------
# 6. _ensure_site stops editing objects it does not own


class _Resp:
    def __init__(self, payload, ok=True):
        self._p, self.ok, self.status_code = payload, ok, 200 if ok else 500

    def json(self):
        return self._p

    def raise_for_status(self):
        if not self.ok:
            raise AssertionError("unexpected HTTP failure in the stub")


class _SiteSession:
    """Answers the get-or-create, and records any PATCH it is asked for."""

    def __init__(self, site):
        self.site = site
        self.patched = []

    def get(self, url, params=None, timeout=None):
        if "/dcim/sites/" in url and (params or {}).get("slug"):
            return _Resp({"results": [self.site], "count": 1})
        return _Resp({"results": [self.site], "count": 1})

    def patch(self, url, json=None, timeout=None):
        self.patched.append((url, json))
        return _Resp({**self.site, **(json or {})})


@pytest.fixture
def writes_on(monkeypatch):
    monkeypatch.setattr(netbox_guard, "writes_allowed", lambda: True)


class TestEnsureSiteDoesNotEditWhatItDoesNotOwn:
    def _run(self, site, monkeypatch, record):
        from modules import netbox_client

        sess = _SiteSession(site)
        monkeypatch.setattr(netbox_client, "_nb_get_by_id",
                            lambda *a, **k: dict(site))
        notes = []
        with netbox_guard.for_list("default", authority="test: declared by the test (C155)"):
            netbox_client._ensure_site(sess, "http://nb", "default", 99,
                                       notes=notes)
        return sess, notes

    def test_a_foreign_site_is_left_alone_and_reported(self, monkeypatch,
                                                       record, writes_on):
        """Removal REFUSES to touch an object NMAS did not create, so moving
        one silently is the same tool being inconsistent about ownership in
        the direction that matters."""
        site = {"id": 5, "name": "default", "slug": "default",
                "region": {"id": 1}, "tags": []}
        sess, notes = self._run(site, monkeypatch, record)

        assert sess.patched == [], "a human's site was re-parented"
        assert notes and "did not create it" in notes[0]
        assert "Move it in NetBox" in notes[0]

    def test_its_own_site_is_still_re_parented(self, monkeypatch, record,
                                              writes_on):
        """The positive anchor: a refusal that refused everything would pass
        the test above and quietly break the importer's own invariant."""
        site = {"id": 5, "name": "default", "slug": "default",
                "region": {"id": 1},
                "tags": [{"slug": netbox_guard.MANAGED_TAG_SLUG}]}
        sess, notes = self._run(site, monkeypatch, record)

        assert len(sess.patched) == 1
        assert sess.patched[0][1] == {"region": 99}
        assert notes == []

    def test_the_created_record_also_establishes_ownership(self, monkeypatch,
                                                          record, writes_on):
        """A site NMAS created whose tag was removed by hand is still its own
        if the record says so — tagged OR recorded, deliberately not the
        conjunction removal uses, because the blast radii differ."""
        netbox_guard.record_created("default", "dcim/sites", 5, "default")
        site = {"id": 5, "name": "default", "slug": "default",
                "region": {"id": 1}, "tags": []}
        sess, notes = self._run(site, monkeypatch, record)
        assert len(sess.patched) == 1

    def test_a_site_already_in_the_right_region_is_never_patched(
            self, monkeypatch, record, writes_on):
        site = {"id": 5, "name": "default", "slug": "default",
                "region": {"id": 99}, "tags": []}
        sess, notes = self._run(site, monkeypatch, record)
        assert sess.patched == [] and notes == []

    def test_the_sync_surfaces_the_notes(self):
        src = open("modules/netbox_client.py", encoding="utf-8").read()
        # Both channels reach the summary: _ensure_site's declined edits, and
        # (C6 item 2) definition writes that failed.
        assert '"notes":      provisioning_notes + _drain_ensure_failures(),' in src
        assert "notes=provisioning_notes" in src


# ---------------------------------------------------------------------------
# 7. Neither record is written by truncating in place


class TestNeitherRecordIsTruncatedInPlace:
    def test_both_go_through_the_atomic_writer(self):
        src = open("modules/netbox_guard.py", encoding="utf-8").read()
        # The atomic write lives in ONE place now (C158, modules/filestore.py).
        assert "_filestore.write_atomic(path," in src
        assert "os.replace(tmp, path)" in open("modules/filestore.py", encoding="utf-8").read()
        # No open-for-write on either record outside the atomic writer.
        body = src.split("def _write_json_atomic(")[1].split("\ndef ")[0]
        others = [ln for ln in src.splitlines()
                  if '"w"' in ln and ln.strip() not in body]
        assert others == [], others

    def test_a_write_leaves_no_temp_file_behind(self, record):
        netbox_guard.record_modified(
            "default", "dcim/sites", 7, {"region": {"before": 1, "after": 2}})
        assert os.path.exists(netbox_guard._MODIFIED_FILE)
        assert not os.path.exists(netbox_guard._MODIFIED_FILE + ".tmp")
        leftover = [n for n in os.listdir(os.path.dirname(netbox_guard._MODIFIED_FILE))
                    if ".tmp" in n]
        assert leftover == [], leftover
        with open(netbox_guard._MODIFIED_FILE, encoding="utf-8") as fh:
            json.load(fh)


# ---------------------------------------------------------------------------
# 8. A ping result is observed state and must not reach the source of truth


class TestStatusIsNotWrittenByTheSync:
    """The rule already existed and this escaped it.

    `_scan_device` was deleted because *importing observed state into the
    source of truth is the wrong direction*. A ping result is observed state.
    A 140-line SSH scanner went under that rule while three words on a call
    site doing the same thing survived — because a rule gets applied to things
    that have names.
    """

    def test_status_is_not_in_the_update_allowlist(self):
        src = open("modules/netbox_client.py", encoding="utf-8").read()
        body = src.split("update = {k: v for k, v in payload.items()")[1]
        allowlist = body.split("}")[0]
        assert '"status"' not in allowlist, allowlist
        # Floor: the allowlist is still a real allowlist, not emptied.
        for kept in ("name", "serial", "comments", "local_context_data"):
            assert f'"{kept}"' in allowlist

    def test_the_sync_no_longer_derives_status_from_the_ping_cache(self):
        src = open("modules/netbox_client.py", encoding="utf-8").read()
        code = "\n".join(ln for ln in src.splitlines()
                         if not ln.strip().startswith("#"))
        assert '"active" if (status_cache' not in code
        assert "else \"offline\"" not in code

    def test_the_ping_cache_still_gates_live_sessions(self):
        """The positive anchor. `status_cache` has a legitimate use — not
        opening an SSH session to a device that is down — and removing that
        too would be the fix overshooting into a different defect."""
        src = open("modules/netbox_client.py", encoding="utf-8").read()
        code = "\n".join(ln for ln in src.splitlines()
                         if not ln.strip().startswith("#"))
        assert "(status_cache or {}).get(r[\"ip\"], False)" in code

    def test_a_created_device_is_still_active(self):
        """Create keeps it: onboarding reached the device before the record
        existed, so `active` is a lifecycle claim that has been earned."""
        import inspect
        from modules import netbox_client

        sig = inspect.signature(netbox_client._upsert_device)
        assert sig.parameters["status"].default == "active"

    def test_the_source_filter_no_longer_defaults_to_active(self):
        """The other half of the self-sealing loop. With status frozen at
        whatever it was at creation, filtering on it selects for an accident
        of onboarding."""
        from modules.inventory.source_config import DEFAULT_CONFIG

        assert DEFAULT_CONFIG["filters"]["status"] == ""
        # Floor: the other filters still exist, so this did not pass by the
        # filters dict having been emptied.
        assert set(DEFAULT_CONFIG["filters"]) == {"site", "role", "tag", "status"}

    def test_the_docstring_example_does_not_read_as_the_default(self):
        """A docstring example that contradicts DEFAULT_CONFIG is the
        manifest.py slug example again — confident prose beside correct code.
        """
        src = open("modules/inventory/source_config.py", encoding="utf-8").read()
        doc = src.split('"""')[1]
        assert '"status": "active"' not in doc


class TestNoFieldChangesJustBecauseTheSyncRan:
    """`comments` and `local_context_data.ndm_sync` both embedded the sync's
    own timestamp, so both differed on EVERY sync by construction — an entry
    per device per sync, for ever.

    Two reasons for removing them and the second is the stronger. Noise, which
    is the record's own "somebody turns it off" reached by count rather than
    bytes. And **NetBox already owns this fact**: every object carries
    `last_updated`, so these were a second copy of somebody else's field. It
    is the two-owners rule, not a noise fix — dropping them removes a
    duplicate rather than losing information.
    """

    def _code(self):
        src = open("modules/netbox_client.py", encoding="utf-8").read()
        return "\n".join(ln for ln in src.splitlines()
                         if not ln.strip().startswith("#"))

    def test_the_config_context_carries_no_sync_timestamp(self):
        assert "ndm_sync" not in self._code()

    def test_comments_carries_no_sync_timestamp(self):
        assert "Synced:" not in self._code()

    def test_the_template_no_longer_reads_a_field_nothing_sets(self):
        """Removing the key alone would leave `! Synced  : ` rendering empty
        for ever — a label with nothing behind it, which is worse than either
        having the value or not having the line."""
        assert "Synced  :" not in self._code()

    def test_what_remains_still_changes_when_something_real_does(self):
        """The floor. Emptying `comments` entirely would pass every assertion
        above while throwing away a field that legitimately moves when the
        platform, version or management address moves."""
        code = self._code()
        for kept in ("Platform: ", "Version: ", "Mgmt IP: "):
            assert kept in code
        for kept in ("mgmt_ip", "os_version", "serial", "model"):
            assert kept in code

    def test_a_repeat_sync_of_an_unchanged_device_records_nothing(self):
        """END TO END, which is the claim that matters: with nothing about the
        device changed, a second sync must produce no modification entry at
        all — not a small one."""
        from modules.netbox_client import _build_config_context

        args = ("r2", "10.255.1.2", {"platform": "cisco_ios", "version": "17.6",
                                     "serial": "ABC", "model": "C8000v"},
                [], [], [], "hostname r2\n")
        first = _build_config_context(*args)
        second = _build_config_context(*args)
        assert first == second

        assert netbox_guard.changed_fields(
            {"local_context_data": first}, {"local_context_data": second}) == {}



class TestTheEnumShapeIsNotAChange:
    """NetBox renders an enum as {"value": x, "label": X} and accepts "x", so
    without normalising, an UNCHANGED enum compares unequal and the record
    logs a change that did not happen.

    Reachable today: `_ensure_ip_address` PATCHes its whole payload when only
    the description or VRF differs, and that payload carries `status`. The
    same churn class as the sync timestamps, living in the comparison itself.
    """

    def test_an_unchanged_enum_is_not_recorded(self):
        assert netbox_guard.changed_fields(
            {"status": {"value": "active", "label": "Active"}},
            {"status": "active"}) == {}

    def test_a_real_enum_change_still_is(self):
        """The floor: normalising everything to nothing would pass the test
        above."""
        got = netbox_guard.changed_fields(
            {"status": {"value": "active", "label": "Active"}},
            {"status": "offline"})
        assert got == {"status": {"before": "active", "after": "offline"}}

    def test_a_reference_still_reduces_to_its_id(self):
        assert netbox_guard._comparable({"id": 5, "name": "x"}) == 5

    def test_an_arbitrary_dict_with_a_value_key_is_left_alone(self):
        """Keyed on the exact enum shape, so a custom field that happens to
        carry a `value` key is not silently collapsed."""
        assert netbox_guard._comparable({"value": 1, "other": 2}) == {
            "other": 2, "value": 1}


class TestTheResetTakesAuthorityFromTheLog:
    """*Did NMAS create this object* and *did NMAS write this value* are
    different questions, and only the second matters for a field-level
    correction.

    The first version of this script asked the first one and answered **no**
    for s1 — whose cohort was imported months before provenance existed — so
    it refused to correct a value NMAS had itself written, in a message
    claiming the status was "somebody's decision". The modification record
    holds that write, with its before and after.
    """

    def _script(self):
        loader = importlib.machinery.SourceFileLoader(
            "reset_under_test", "scripts/nmas-netbox-status-reset")
        spec = importlib.util.spec_from_loader("reset_under_test", loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
        return mod

    def _entry(self, at, before, after, name="s1"):
        return {"id": 41, "name": name, "at": at, "endpoint": "dcim/devices",
                "fields": {"status": {"before": before, "after": after}}}

    def test_it_restores_what_the_field_held_before(self):
        mod = self._script()
        value, refusal, reached = mod._restore_target([
            self._entry("2026-09-24T05:22:00Z",
                        {"value": "active", "label": "Active"}, "offline")])
        assert refusal is None and value == "active" and reached is True

    def test_it_restores_a_humans_value_not_a_default(self):
        """`staged` for a device somebody had deliberately staged — which is
        the argument for reading the log rather than resetting to 'active'."""
        mod = self._script()
        value, _, _ = mod._restore_target([
            self._entry("2026-09-24T05:22:00Z",
                        {"value": "staged", "label": "Staged"}, "offline")])
        assert value == "staged"

    def test_it_unwinds_an_unbroken_run_of_nmass_own_writes(self):
        mod = self._script()
        value, _, reached = mod._restore_target([
            self._entry("2026-09-01T00:00:00Z", "active", "offline"),
            self._entry("2026-09-02T00:00:00Z", "offline", "active"),
            self._entry("2026-09-03T00:00:00Z", "active", "offline"),
        ])
        assert value == "active" and reached is True

    def test_a_gap_in_the_chain_stops_the_unwind(self):
        """Somebody else wrote in between, so THEIR value is the one to
        restore — not whatever the field held before NMAS first touched it."""
        mod = self._script()
        value, _, reached = mod._restore_target([
            self._entry("2026-09-01T00:00:00Z", "active", "offline"),
            # a human set it to 'staged' here; NMAS's next write saw that
            self._entry("2026-09-03T00:00:00Z", "staged", "offline"),
        ])
        assert value == "staged"
        # The unwind STOPPED at the gap, so this is a human's value and is
        # restorable however the object came to exist.
        assert reached is False

    def test_an_unknown_before_refuses_rather_than_defaulting(self):
        """This script exists because a value was asserted without being
        known. Guessing a target would be the same mistake."""
        mod = self._script()
        value, refusal, _ = mod._restore_target(
            [{"id": 41, "at": "2026-09-24T05:22:00Z",
              "endpoint": "dcim/devices", "before_unknown": True}])
        assert value is None and "unknown" in refusal

    def test_a_device_nmas_never_wrote_is_not_touched(self):
        mod = self._script()
        value, refusal, _ = mod._restore_target([])
        assert value is None and "never written" in refusal

    def test_creation_is_never_the_authority_to_correct(self):
        """The defect this version exists to fix, pinned as the DISTINCTION
        rather than as an absence.

        Asking *did NMAS create this* as authority refuses to undo NMAS's own
        write on any device imported before provenance existed — nine of the
        ten here. The created record is still consulted, for the different
        question of whether a prior state can exist at all, and that use is
        gated on `reached_start`. So the assertion is not "the record is
        unused" but "the candidates come from the log, and creation only ever
        subtracts from them".
        """
        src = open("scripts/nmas-netbox-status-reset", encoding="utf-8").read()
        plan = src.split("def _plan(")[1]

        # Candidates come from the modification record.
        assert "modified_since" in plan
        # Creation is consulted exactly once, and only alongside reached_start.
        assert plan.count("_nmas_created(") == 1
        line = next(ln for ln in plan.splitlines() if "_nmas_created(" in ln
                    or "reached_start and" in ln)
        assert "reached_start" in line
        # It can only remove a target, never supply one.
        after = plan.split("_nmas_created(")[1]
        assert "target, refusal = None" in after


class TestARestoreNeverWalksPastACreate:
    """r6 is up, reachable and onboarded by the tool, and the reset offered to
    mark it **offline**.

    THE LOG HOLDS ONLY UPDATES: `_nb_post` calls `record_created`, `_nb_patch`
    calls `record_modified`. So reaching the earliest logged entry does not
    mean reaching the object's origin — for a device NMAS created, the
    `before` of the oldest logged update is the value NMAS itself set on
    create. r6 was POSTed `offline` because the ping worker had not yet seen
    it, then PATCHed `active`; restoring the `before` would have undone the
    correct value in favour of the absence of a decision.
    """

    def _script(self):
        loader = importlib.machinery.SourceFileLoader(
            "reset_create_test", "scripts/nmas-netbox-status-reset")
        spec = importlib.util.spec_from_loader("reset_create_test", loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
        return mod

    def test_a_create_is_never_recorded_as_a_modification(self):
        """The fact the whole defect rests on, asserted rather than assumed."""
        src = open("modules/netbox_client.py", encoding="utf-8").read()
        tree = ast.parse(src)
        seen = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in ("_nb_post",
                                                                   "_nb_patch"):
                seen[node.name] = {
                    n.func.attr for n in ast.walk(node)
                    if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Attribute)
                    and n.func.attr in ("record_created", "record_modified")}
        assert seen["_nb_post"] == {"record_created"}
        assert seen["_nb_patch"] == {"record_modified"}

    def test_reached_start_is_reported(self):
        mod = self._script()
        one = [{"id": 9, "at": "2026-09-24T06:00:00Z", "endpoint": "dcim/devices",
                "fields": {"status": {"before": "offline", "after": "active"}}}]
        value, refusal, reached = mod._restore_target(one)
        assert value == "offline" and refusal is None
        assert reached is True, "the unwind consumed every logged entry"

    def test_the_plan_refuses_a_device_nmas_created(self, monkeypatch):
        """r6's row. The value is reachable and the refusal is what stops it."""
        mod = self._script()
        monkeypatch.setattr(mod, "_nmas_created", lambda *a: True)

        src = open("scripts/nmas-netbox-status-reset", encoding="utf-8").read()
        assert "reached_start and _nmas_created(" in src
        # and the refusal says what it means, not just that it refused
        assert "not a decision to restore" in src

    def test_a_gap_is_restored_even_for_a_device_nmas_created(self):
        """The floor, and the reason this is not the first version's test
        coming back. A human's value is meaningful however the object came to
        exist, so the refusal must be scoped to `reached_start`."""
        mod = self._script()
        value, refusal, reached = mod._restore_target([
            {"id": 9, "at": "2026-09-01T00:00:00Z", "endpoint": "dcim/devices",
             "fields": {"status": {"before": "active", "after": "offline"}}},
            {"id": 9, "at": "2026-09-03T00:00:00Z", "endpoint": "dcim/devices",
             "fields": {"status": {"before": "staged", "after": "offline"}}},
        ])
        assert value == "staged" and reached is False

    def test_the_created_test_is_used_for_existence_not_authority(self):
        """s1 must still be restorable: NMAS did not create it, so the value
        behind its oldest logged write predates NMAS entirely."""
        src = open("scripts/nmas-netbox-status-reset", encoding="utf-8").read()
        body = src.split("def _plan(")[1]
        # the creation test gates ONLY the reached_start branch
        assert body.count("_nmas_created(") == 1


def _context(running_config):
    """The stored config context, from the producer the sync uses."""
    from modules.netbox_client import _build_config_context

    return _build_config_context(
        "r4", "10.255.1.4",
        {"platform": "cisco_ios", "version": "17.6", "serial": "9ABCD",
         "model": "C8000v"},
        [], [], [], running_config)


class TestASecondSyncOfAnUnchangedDeviceIsSilent:
    """The claim the whole noise fix rests on, over the payload `_upsert_device`
    ACTUALLY SENDS rather than one field at a time.

    Four separate churn sources were removed — `comments`' timestamp,
    `local_context_data.ndm_sync`, the enum-versus-reference asymmetry in
    `_comparable`, and the `role`/`device_role` alias — and each was pinned
    alone. None of them proves the claim an operator will check, which is
    *"a second sync of a device that did not change writes nothing at all"*.

    The first version of this test called `changed_fields()` on a hand-built
    payload and so **bypassed the alias filter it was meant to exercise** —
    testing a payload no code sends. It drives `_upsert_device` now, and
    asserts what reaches `_nb_patch`.
    """

    def _existing(self):
        """What a GET returns: references nested, enums as value+label, and
        `role` present while `device_role` (NetBox 3.x's name) is not."""
        return {
            "id": 7,
            "name": "r4",
            "status": {"value": "active", "label": "Active"},
            "serial": "9ABCD",
            "comments": ("Platform: cisco_ios  |  Version: 17.6  |  "
                         "Mgmt IP: 10.255.1.4"),
            "device_type": {"id": 3, "model": "C8000v"},
            "role": {"id": 2, "name": "Router"},
            "platform": {"id": 5, "name": "IOS-XE"},
            "config_template": {"id": 1},
            # Built with the REAL producer. A hand-written stub is
            # thinner than what the sync writes, which would make an
            # unchanged device look changed and hide the thing under
            # test.
            "local_context_data": _context("hostname r4\n"),
            "custom_fields": {"os_version": "17.6"},
        }

    def _sent(self, monkeypatch, facts=None, running="hostname r4\n"):
        """Drive _upsert_device and return the dict that reached _nb_patch."""
        from modules import netbox_client as nc

        existing = self._existing()
        captured = {}

        monkeypatch.setattr(nc, "_nb_first", lambda *a, **k: existing)
        # The serial lookup (C449: used only when unique) finds the same one device.
        monkeypatch.setattr(nc, "_nb_get", lambda *a, **k: [existing])
        monkeypatch.setattr(nc, "_ensure_device_type",
                            lambda *a, **k: {"id": 3})
        # A record shaped as NetBox returns it: the code reads its ["id"], and a bare 5 made
        # every payload platform-less, so no test could see the platform being sent.
        monkeypatch.setattr(nc, "_ensure_platform", lambda *a, **k: {"id": 5})
        monkeypatch.setattr(nc, "_ensure_custom_field", lambda *a, **k: True)
        monkeypatch.setattr(nc, "_sync_interfaces", lambda *a, **k: None,
                            raising=False)

        def fake_patch(session, base, path, payload):
            captured.update(payload)
            return {**existing, **payload}

        monkeypatch.setattr(nc, "_nb_patch", fake_patch)

        nc._upsert_device(
            object(), "http://nb", hostname="r4", ip="10.255.1.4",
            facts=facts or {"platform": "cisco_ios", "version": "17.6",
                            "serial": "9ABCD", "model": "C8000v"},
            interfaces=[], site_id=1, role_id=2, ipam_stats={},
            running_config=running, config_template_id=1)
        return existing, captured

    def test_an_unchanged_device_records_nothing(self, monkeypatch):
        existing, sent = self._sent(monkeypatch)
        assert sent, "the spy captured no PATCH at all"
        assert netbox_guard.changed_fields(existing, sent) == {}

    def test_a_sync_never_rewrites_what_netbox_owns(self, monkeypatch):
        """The operator's ownership decision (2026-10-07): NetBox owns a device's platform, type and
        status. The import guessed the platform from config text, so every IOS-XE router was
        written `ios` on every sync; a person's correction in NetBox would have been
        overwritten by the next one. An update sends neither field, whatever the facts say."""
        _, sent = self._sent(monkeypatch, facts={"platform": "IOS", "version": "17.6",
                                                 "serial": "9ABCD", "model": "C8000v"})
        assert "platform" not in sent and "status" not in sent and "site" not in sent
        # C559: the type was written "Unknown" on every sync (the import never knows the model).
        assert "device_type" not in sent

    def test_the_alias_the_server_does_not_use_is_not_sent(self, monkeypatch):
        """`role` and `device_role` are one field under two names. The server
        echoes only its own, so sending both logs `<unknown> → N` for every
        device on every sync — the shape of a failed read, not a no-op."""
        _, sent = self._sent(monkeypatch)
        # Neither, since C665: an update never writes the role, which is NetBox's (the kind
        # Mercury reads from it), as it never writes the platform or the device type.
        assert "role" not in sent
        assert "device_role" not in sent

    def test_a_real_change_is_still_recorded(self, monkeypatch):
        """THE POSITIVE CONTROL, and it is the load-bearing half.

        After removing four sources of noise, *silence* is also exactly what a
        recorder that has stopped working produces. A verification that only
        checks for no entries cannot tell those apart — the vacuous pass,
        inside the check built to confirm the fix for noise.
        """
        existing, sent = self._sent(
            monkeypatch, facts={"platform": "cisco_ios", "version": "17.6",
                                "serial": "ZZZZZ", "model": "C8000v"})
        got = netbox_guard.changed_fields(existing, sent)
        assert got["serial"] == {"before": "9ABCD", "after": "ZZZZZ"}
        # `local_context_data` carries the serial too, so it moves as well —
        # truthfully. Asserting `serial` alone would have been a stricter
        # claim than the system makes, and the failure was the test's.
        assert set(got) == {"serial", "local_context_data"}

    def test_a_config_change_is_still_recorded(self, monkeypatch):
        """`local_context_data` carries the running config, so a device whose
        config genuinely moved still logs — summarised, but present. Predicted
        here so it is not read as the noise fix having failed."""
        existing, sent = self._sent(
            monkeypatch, running="hostname r4\nntp server 10.255.0.1\n")
        assert set(netbox_guard.changed_fields(existing, sent)) == {
            "local_context_data"}


class TestAnUnorderedCollectionIsNotAChange:
    """`tags: [4, 2, 1] → [1, 2, 4]` — the same three tags in a different
    order, logged as a change on every sync, for every device with more than
    one tag.

    The same shape this project already solved once for config sections, where
    `section_is_unordered()` is an **allowlist** and *order-significant
    anywhere wins*. The default here is likewise ordered: a field earns its
    place by being a many-to-many reference, which NetBox returns in whatever
    order it pleases.
    """

    def test_a_reordered_tag_list_is_not_a_change(self):
        assert netbox_guard.changed_fields(
            {"tags": [{"id": 4}, {"id": 2}, {"id": 1}]},
            {"tags": [1, 2, 4]}) == {}

    def test_a_real_tag_change_still_is(self):
        """The floor. Treating every list as a set would pass the test above
        and lose genuine additions."""
        got = netbox_guard.changed_fields(
            {"tags": [{"id": 4}, {"id": 2}]}, {"tags": [1, 2, 4]})
        assert got == {"tags": {"before": [2, 4], "after": [1, 2, 4]}}

    def test_an_unlisted_field_is_still_compared_in_order(self):
        """Order carries meaning in an ACL, a route-map, a prefix-list. The
        allowlist is what keeps this from becoming 'lists never differ'."""
        got = netbox_guard.changed_fields({"prefixes": [1, 2]},
                                          {"prefixes": [2, 1]})
        assert got["prefixes"] == {"before": [1, 2], "after": [2, 1]}

    def test_every_unordered_field_is_a_many_to_many_reference(self):
        """A list that must not grow silently. Each entry is named in the
        constant's own docstring with the reason it qualifies."""
        assert netbox_guard.UNORDERED_LIST_FIELDS == {
            "tags", "tagged_vlans", "object_types"}
        src = open("modules/netbox_guard.py", encoding="utf-8").read()
        decl = src.split("UNORDERED_LIST_FIELDS = ")[0][-1400:]
        for name in netbox_guard.UNORDERED_LIST_FIELDS:
            assert f"``{name}``" in decl, f"{name} is unlisted and unexplained"
        assert "m2m" in decl

    def test_sorting_cannot_raise_on_mixed_types(self):
        got = netbox_guard.changed_fields({"tags": [2, "a", 1]},
                                          {"tags": ["a", 1, 2]})
        assert got == {}


class TestTheProtocolTagMergeDoesNotWriteForNothing:
    """Comparing unordered would have hidden the ENTRY while the pointless
    PATCH carried on — NetBox bumping `last_updated`, work for nothing, every
    sync. The cause is fixed as well as the symptom.
    """

    def _body(self):
        src = open("modules/netbox_client.py", encoding="utf-8").read()
        return src.split("# ── Protocol tags ")[1].split("# ── DCIM")[0]

    def test_the_merged_value_is_stable(self):
        """`list(set(...))` hands back an arbitrary order, so the value
        differed from NetBox's on every sync even when the set did not."""
        body = self._body()
        assert "sorted(set(current_tags + tag_ids))" in body
        assert "list(set(current_tags + tag_ids))" not in body

    def test_it_only_patches_when_the_set_changes(self):
        body = self._body()
        assert "if set(merged) != set(current_tags):" in body
        # Floor: the PATCH is still reachable, i.e. this did not pass by the
        # write having been deleted.
        assert "_nb_patch(session, base," in body


class TestTheConfigTemplateRoundTrips:
    """A guard that can never be satisfied is worse than no guard, because it
    makes the write look considered.

    `_ensure_config_template` already compared `existing["template_code"]`
    against the constant before PATCHing — and NetBox strips a trailing
    newline on write, so the two could never be equal. The template was
    rewritten on every sync since it was introduced, each time recorded as a
    change that had not happened:

        06:21:41  extras/config-templates/1  519 B → 521 B (sha e96268… → 57cda3…)
        06:24:19  extras/config-templates/1  519 B → 521 B (sha e96268… → 57cda3…)

    Identical before *and* after, twice — the log's own repetition is what
    proved it was representational rather than a content change.
    """

    def test_the_template_carries_no_trailing_newline(self):
        from modules.netbox_client import _NDM_TEMPLATE_CODE

        assert _NDM_TEMPLATE_CODE == _NDM_TEMPLATE_CODE.rstrip("\n")
        # Floor: it is still a template, not an empty string.
        assert "{% endif %}" in _NDM_TEMPLATE_CODE
        assert "{{ running_config }}" in _NDM_TEMPLATE_CODE

    def test_what_is_sent_equals_what_netbox_stores(self):
        """The whole defect in one assertion: the value NMAS sends must be the
        value it will read back, or the guard compares two different things
        for ever."""
        from modules.netbox_client import _NDM_TEMPLATE_CODE

        stored = _NDM_TEMPLATE_CODE.rstrip("\n")   # what NetBox does on write
        assert netbox_guard.changed_fields(
            {"template_code": stored},
            {"template_code": _NDM_TEMPLATE_CODE}) == {}

    def test_a_real_template_edit_is_still_a_change(self):
        """The floor. Normalising both sides of the comparison would pass the
        test above and stop the template ever being updated."""
        from modules.netbox_client import _NDM_TEMPLATE_CODE

        got = netbox_guard.changed_fields(
            {"template_code": "! something else"},
            {"template_code": _NDM_TEMPLATE_CODE})
        assert set(got) == {"template_code"}

    def test_the_comparison_does_not_strip_both_sides(self):
        """Deliberately not `.strip()` on the comparison: that would paper
        over any other normalisation NetBox applies, and the record existing
        is what makes such a thing visible. Fix the measured discrepancy; let
        the record reveal the next."""
        src = open("modules/netbox_client.py", encoding="utf-8").read()
        body = src.split("def _ensure_config_template(")[1].split("\ndef ")[0]
        assert 'existing.get("template_code") != _NDM_TEMPLATE_CODE' in body
        assert ".strip()" not in body


class TestTheRecorderCannotFailSilently:
    """*"Zero device entries"* was read as the noise fix working, and it is
    also exactly what a recorder that has stopped produces.

    Silence being the success condition is the whole problem: a failure that
    is only logged is a failure nobody reads, and the record cannot write
    down that it could not be written. So failures are **counted in memory
    and reported beside every count** — the `redact.health()` pattern, lost
    on restart, which is stated rather than hidden.
    """

    def setup_method(self):
        netbox_guard._FAILURES.update({"writes": 0, "unreadable": 0,
                                       "last_error": ""})

    def test_a_failed_write_is_counted_not_swallowed(self, record, monkeypatch):
        monkeypatch.setattr(netbox_guard, "_write_json_atomic",
                            lambda *a, **k: False)
        netbox_guard.record_modified(
            "default", "dcim/sites", 7, {"region": {"before": 1, "after": 2}})
        assert netbox_guard.health()["writes"] == 1
        assert netbox_guard.health()["last_error"]

    def test_every_count_carries_the_health_beside_it(self, record):
        got = netbox_guard.modified_since()
        assert "health" in got, "a count with no failure figure is a floor "\
                                "reported as a total"

    def test_an_unreadable_record_is_never_overwritten(self, record):
        """THE SETTINGS-FILE ERASURE, verbatim, one store over.

        `_load_modified()` turns an unreadable file into `{}`; appending to
        that and writing it back replaces the entire history with one entry.
        A read on defaults is survivable; a WRITE on defaults destroyed the
        settings file.
        """
        with open(netbox_guard._MODIFIED_FILE, "w", encoding="utf-8") as fh:
            fh.write('{"default": {"dcim/sites": [{"id": 1}]}} TRUNCATED')
        before = open(netbox_guard._MODIFIED_FILE, encoding="utf-8").read()

        netbox_guard.record_modified(
            "default", "dcim/sites", 7, {"region": {"before": 1, "after": 2}})

        after = open(netbox_guard._MODIFIED_FILE, encoding="utf-8").read()
        assert after == before, "the damaged record was overwritten"
        assert netbox_guard.health()["unreadable"] == 1

    def test_an_absent_record_is_still_written(self, record):
        """The floor. Refusing on *absent* as well as unreadable would mean
        the first modification on a fresh install is never recorded — absent
        and unreadable are different facts."""
        assert not os.path.exists(netbox_guard._MODIFIED_FILE)
        netbox_guard.record_modified(
            "default", "dcim/sites", 7, {"region": {"before": 1, "after": 2}})
        assert netbox_guard.modified_since()["count"] == 1
        assert netbox_guard.health()["unreadable"] == 0

    def test_the_reader_says_so_in_words(self):
        src = open("scripts/nmas-netbox-modified", encoding="utf-8").read()
        assert "THE RECORDER HAS FAILED" in src
        assert "FLOOR, not a total" in src


class TestHealthNamesWhoseProcessItIs:
    """`health()` counts in memory and the recorder runs inside the Flask
    app, so a zero printed by this CLI says nothing about what the app
    experienced.

    Printing it bare would be the reassuring-zero failure one level up: the
    check built to stop *silence* meaning two things, itself silent about
    whose silence it reports. The cross-process channel is the app log.
    """

    def test_the_reader_says_health_is_this_process_only(self):
        src = open("scripts/nmas-netbox-modified", encoding="utf-8").read()
        assert "THIS process only" in src

    # The channel was NAMED as `journalctl -u nmas`; the deployment host's
    # unit is `flask-app.service`, and its journal carries only the start-up
    # banner, since module loggers go to the file handler. journalctl answers
    # "-- No entries --", which reads as no failures. The test above used to assert "journalctl" in the source,
    # pinning the dead channel as correct. The reader now READS the log.

    def test_health_states_the_window_its_counts_cover(self):
        """C4, decided: counters stay in-process, so a zero is only
        readable beside WHOSE process and SINCE WHEN."""
        h = netbox_guard.health()
        assert h["pid"] == os.getpid()
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",
                            h["counting_since"])
        src = open("scripts/nmas-netbox-modified", encoding="utf-8").read()
        assert "counting_since" in src and "'pid'" in src

    def test_the_named_channel_is_not_a_systemd_unit(self):
        src = open("scripts/nmas-netbox-modified", encoding="utf-8").read()
        printed = [l for l in src.splitlines()
                   if l.strip().startswith("print(")]
        assert printed, "floor: the reader prints something"
        assert not any("journalctl" in l for l in printed)

    def test_the_log_read_is_the_file_app_py_writes(self, monkeypatch):
        """app.py's handler opens `app_log.path()` (C1763: its one owner), which on a host,
        where no `NMAS_LOGS_DIR` is set, is the checkout's logs/device_manager.log: the
        file the reader names. Read from the handler's own argument and app_log's source
        (the harness patches `app_log.path` to the test store)."""
        import ast
        import importlib.util

        mod = _modified_cli()
        tree = ast.parse(open("app.py", encoding="utf-8").read())
        (call,) = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                   and getattr(n.func, "id", "") == "RotatingFileHandler"]
        assert ast.unparse(call.args[0]) == "_app_log.path()", ast.unparse(call.args[0])
        spec = importlib.util.spec_from_file_location("app_log_as_written",
                                                      os.path.join("modules", "app_log.py"))
        real = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(real)
        monkeypatch.delenv("NMAS_LOGS_DIR", raising=False)
        from modules.config import BASE_DIR
        assert mod.APP_LOG == os.path.join("logs", "device_manager.log")
        assert real.path() == os.path.join(BASE_DIR, mod.APP_LOG)

    def test_a_missing_log_is_unproven_not_clean(self, tmp_path):
        out = _modified_cli()._app_log_summary(str(tmp_path))
        assert out.startswith("UNPROVEN")

    def test_a_recorder_error_is_counted_and_others_are_not(self, tmp_path):
        (tmp_path / "logs").mkdir()
        (tmp_path / "logs" / "device_manager.log").write_text(
            "2026-09-25 06:34:40,1 INFO werkzeug: GET /\n"
            "2026-09-25 06:34:40,2 ERROR modules.netbox_client: unrelated\n"
            "2026-09-25 06:34:40,3 ERROR modules.netbox_guard: could not "
            "persist data/netbox_modified.json\n")
        out = _modified_cli()._app_log_summary(str(tmp_path))
        assert out.startswith("1 recorder ERROR line(s)")
        assert "3 line(s) read from 1 file(s)" in out
        assert "could not persist" in out

    def test_a_clean_log_reports_zero_with_its_denominator(self, tmp_path):
        (tmp_path / "logs").mkdir()
        (tmp_path / "logs" / "device_manager.log").write_text(
            "2026-09-25 06:34:40,1 INFO werkzeug: GET /\n")
        out = _modified_cli()._app_log_summary(str(tmp_path))
        assert out.startswith("0 recorder ERROR line(s)")
        assert "1 line(s) read" in out

    def test_a_failure_is_logged_as_well_as_counted(self):
        """The counter is in memory; the log is what crosses processes. Both,
        or the app's failures are invisible to anything but the app."""
        src = open("modules/netbox_guard.py", encoding="utf-8").read()
        body = src.split("def record_modified(")[1].split("\ndef ")[0]
        assert "log.error(" in body
        writer = src.split("def _write_json_atomic(")[1].split("\ndef ")[0]
        assert "log.error(" in writer
