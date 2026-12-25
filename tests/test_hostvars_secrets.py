"""host_vars staging and secret handling.

The critical property: an IOS password hash carries a per-hash salt and cannot
be regenerated from plaintext. The store therefore holds the **hash string**,
and templates emit it verbatim. If the store held plaintext, every round trip
would fail on those lines permanently.
"""

import os

import pytest

from modules.nsot import hostvars
from modules.nsot.parsers import get_parser

from tests.js_source import read_shipped

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "configs")


def _config(name):
    return read_shipped(os.path.join(FIXTURES, name))


class TestHashDetection:
    @pytest.mark.parametrize("value", [
        "9 $9$abcdefghij", "5 $1$aB3x$K9mNpQ", "8 $8$xyz", "7 0822455D0A16",
        "$9$bare", "$1$bare", "$5$bare", "$8$bare",   # each bare prefix (the serial mutation
    ])                                                 # pass, 2026-10-14: $5$ and $8$ survived)
    def test_hashes_are_detected(self, value):
        assert hostvars._looks_hashed(value)

    @pytest.mark.parametrize("value", ["0 admin", "public", "plaintextpw", ""])
    def test_plaintext_is_not_a_hash(self, value):
        assert not hostvars._looks_hashed(value)


class TestSecretExtraction:
    def test_user_secret_becomes_a_ref(self):
        out = get_parser("cisco_ios").parse(_config("s1_vios_l2.cfg"))
        user = next(u for u in out["users"] if u["name"] == "admin")
        assert user["secret_ref"] == "user_admin_secret"
        assert "$1$" not in str(user), "the hash leaked into the user entry"

    def test_hash_value_is_stored_verbatim(self):
        out = get_parser("cisco_ios").parse(_config("s1_vios_l2.cfg"))
        stored = out["secrets"]["user_admin_secret"]
        assert stored.startswith("5 $1$"), stored
        assert hostvars._looks_hashed(stored)

    def test_type_zero_plaintext_is_kept_as_is(self):
        """IOS-XE fixture uses `password 0 admin` — not a hash, still verbatim."""
        out = get_parser("cisco_xe").parse(_config("r1_c8000v.cfg"))
        assert out["secrets"]["user_admin_password"] == "0 admin"

    def test_snmp_community_becomes_a_ref(self):
        out = get_parser("cisco_ios").parse(_config("s1_vios_l2.cfg"))
        assert "snmp_community_ro" in out["secrets"]
        community = out["snmp"]["communities"][0]
        assert community["ref"] == "snmp_community_ro"
        assert "public" not in str(community)


class TestYamlOutput:
    def test_secrets_never_appear_in_yaml(self):
        out = get_parser("cisco_ios").parse(_config("s1_vios_l2.cfg"))
        text = hostvars.to_yaml(out)
        for value in out["secrets"].values():
            assert value not in text, "a secret value was written to YAML"

    def test_secret_refs_are_listed(self):
        out = get_parser("cisco_ios").parse(_config("s1_vios_l2.cfg"))
        data = hostvars.from_yaml(hostvars.to_yaml(out))
        assert "user_admin_secret" in data["secret_refs"]

    def test_yaml_is_deterministic(self):
        out = get_parser("cisco_ios").parse(_config("s1_vios_l2.cfg"))
        assert hostvars.to_yaml(out) == hostvars.to_yaml(out)

    def test_lineno_is_excluded(self):
        out = get_parser("cisco_xe").parse(_config("r1_c8000v.cfg"))
        assert "lineno" not in hostvars.to_yaml(out)


class TestStaging:
    def test_writes_to_staging_not_the_repo(self, tmp_path):
        """Phase 3a is read-only with respect to git."""
        out = get_parser("cisco_ios").parse(_config("s1_vios_l2.cfg"))
        path = hostvars.write_staged(str(tmp_path), out)
        assert ".nsot" in path and "staging" in path
        assert os.path.exists(path)
        assert not os.path.exists(os.path.join(tmp_path, "host_vars"))

    def test_round_trips_through_disk(self, tmp_path):
        out = get_parser("cisco_ios").parse(_config("s1_vios_l2.cfg"))
        hostvars.write_staged(str(tmp_path), out)
        loaded = hostvars.read_staged(str(tmp_path), "s1")
        assert loaded["hostname"] == "s1"
        assert len(loaded["interfaces"]) == len(out["interfaces"])

    def test_store_secrets_dry_run_writes_nothing(self):
        out = get_parser("cisco_ios").parse(_config("s1_vios_l2.cfg"))
        result = hostvars.store_secrets(out, "s1", dry_run=True)
        assert result["dry_run"] is True
        assert result["count"] == len(out["secrets"])
        # Names and kinds only — never values.
        for entry in result["moved"]:
            assert set(entry) == {"ref", "kind"}

    def test_hash_kind_is_recorded(self):
        out = get_parser("cisco_ios").parse(_config("s1_vios_l2.cfg"))
        moved = {e["ref"]: e["kind"]
                 for e in hostvars.store_secrets(out, "s1", list_name="lab")["moved"]}
        assert moved["lab:s1:user_admin_secret"] == "hash"
        assert moved["lab:s1:snmp_community_ro"] == "plaintext"


class TestWhereAValueStands:
    """`hostvars._locate`, the leak check's and Keep's whole-token search: the line and the field
    a refusal names (the tier hand check, 2026-11-28: the field was pinned by no test)."""

    def test_the_line_and_its_key_are_named(self):
        text = "hostname: r9\nsnmp:\n  - options: version 2c __secret__:x Secret12345\n"
        assert hostvars._locate(text, "Secret12345") == (3, "options")
        assert hostvars._locate("Xkey: Secret12345\n", "Secret12345") == (1, "Xkey")

    def test_a_list_item_with_no_key_is_named_so(self):
        assert hostvars._locate("lines:\n- Secret12345 here\n", "Secret12345") == (
            2, "(list item)")

    @pytest.mark.parametrize("line", ["- password 0 Secret12345", "  - Secret12345: x",
                                      "- key Secret12345 x: y"])
    def test_the_field_named_never_holds_the_value(self, line):
        """The leak refusal names the field: a field holding the value would print it."""
        lineno, field = hostvars._locate("a: 1\n" + line + "\n", "Secret12345")
        assert (lineno, field) == (2, "(list item)")

    COLON = "Pre:fixSecret99"

    @pytest.mark.parametrize("value, line", [
        (COLON, f"- password 0 {COLON}"),
        (COLON, f"- 'snmp-server community {COLON} RO'"),
        (COLON, f"- neighbor 192.0.2.1 password 0 {COLON}"),
        (COLON, f"- neighbor 2001:DB8::1 password 0 {COLON}"),
        (COLON, f"{COLON}: y"),
        ("ntp:x9Secret", "- ntp:x9Secret here"),
        ("ntp:x9Secret", "ntp:x9Secret: y"),
    ])
    def test_a_value_holding_a_colon_is_never_named(self, value, line):
        """A value holding a colon: the text before its colon is no key, and no field named
        shares a word with the value (IPv4 and IPv6 neighbours alike)."""
        lineno, field = hostvars._locate("a: 1\n" + line + "\n", value)
        assert (lineno, field) == (2, "(list item)")

    @pytest.mark.parametrize("line, value", [
        ("description: Description", "Description"),
        ("secretval: SECRETVAL", "SECRETVAL"),
        ("neighbor_password: neighbor", "neighbor"),
        ("pre.fix99x: fix99", "fix99"),
    ])
    def test_a_key_the_value_resembles_is_never_named(self, line, value):
        """A key equal to the value in another case, holding it, or held by it is not named:
        naming it would print the value, or part of it (case and substrings alike)."""
        assert hostvars._locate(line + "\n", value) == (1, "(list item)")

    def test_a_key_beside_a_value_holding_a_colon_is_named(self):
        assert hostvars._locate(f"options: version 2c {self.COLON}\n", self.COLON) == (
            1, "options")
        assert hostvars._locate("neighbor: 2001:DB8::1 password 0 Pre:fixSecret99\n",
                                self.COLON) == (1, "neighbor")

    def test_a_value_inside_a_longer_token_is_not_found(self):
        assert hostvars._locate("a: Secret12345_b\nb: xSecret12345\n", "Secret12345") is None


class TestCommittedIntentNeverHoldsASecretValue:
    """The masking contract, at the one place that writes to git.

    Committed host_vars hold ``secret_refs`` — names. The credential store
    holds values. A preview masks; a deploy resolves in memory and calls
    ``assert_no_mask()``. Nothing in between ever writes a value to disk, and
    this is the guard that makes that structural rather than aspirational.
    """

    @pytest.fixture
    def store(self, tmp_path, monkeypatch):
        """A credential store holding one real secret for s1."""
        from modules import credentials
        values = {"lab:s1:user_admin_secret": "$9$RealHashValue$notregenerable"}
        monkeypatch.setattr(credentials, "get_template_secret",
                            lambda name: values.get(name, ""))
        monkeypatch.setattr(credentials, "list_template_secrets",
                            lambda: [{"name": n, "secret_kind": "hash",
                                      "rotatable": False} for n in values])
        return values

    def test_to_yaml_emits_refs_not_values(self, store):
        from modules.nsot import hostvars
        text = hostvars.to_yaml({"hostname": "s1",
                                 "secrets": {"user_admin_secret": store["lab:s1:user_admin_secret"]}})
        assert "secret_refs" in text
        assert store["lab:s1:user_admin_secret"] not in text

    def test_write_committed_refuses_a_resolved_value(self, tmp_path, store):
        """The refusal says where the value is and the ref to commit instead (the store's key
        less its network, as host_vars names it), and never prints the value. Its words were
        unasserted until Lab 7's mutation pass (2026-10-14) changed which part of the key they
        name and no test failed."""
        from modules.nsot import hostvars
        value = store["lab:s1:user_admin_secret"]
        with pytest.raises(hostvars.SecretLeak) as exc:
            hostvars.write_committed_text(
                str(tmp_path), "s1", f"hostname: s1\nbanner: {value}\n")
        words = str(exc.value)
        assert words == ("s1: the resolved value of secret 'lab:s1:user_admin_secret' appears "
                         "on line 2, in field 'banner'. Commit the secret_ref "
                         "('s1:user_admin_secret') instead — the value belongs in the "
                         "credential store.")
        assert value not in words

    @pytest.mark.parametrize("text", ["hostname: s1\nsecrets:\n  a: b\n",
                                      "secrets:\n  a: b\nhostname: s1\n"])
    def test_write_committed_refuses_a_secrets_mapping(self, tmp_path, store, text):
        """On any line, the first included, in words that say where values and names live
        (the serial mutation pass, 2026-10-14: a mapping on line 1, and the words, survived)."""
        from modules.nsot import hostvars
        with pytest.raises(hostvars.SecretLeak) as exc:
            hostvars.write_committed_text(str(tmp_path), "s1", text)
        assert str(exc.value) == ("s1: committed host_vars must not contain a 'secrets' "
                                  "mapping — values live in the credential store, names in "
                                  "secret_refs")

    def test_a_clean_document_is_written(self, tmp_path, store):
        from modules.nsot import hostvars
        path = hostvars.write_committed_text(
            str(tmp_path), "s1", "hostname: s1\nsecret_refs:\n- user_admin_secret\n")
        with open(path, encoding="utf-8") as fh:
            assert store["lab:s1:user_admin_secret"] not in fh.read()

    def test_no_committed_file_in_the_repo_holds_a_value(self, tmp_path, store):
        """The property stated directly, over every file in the store."""
        from modules.nsot import hostvars
        repo = str(tmp_path)
        hostvars.write_committed(repo, {
            "hostname": "s1",
            "secrets": {"user_admin_secret": store["lab:s1:user_admin_secret"]},
            "interfaces": [],
        })
        for name in hostvars.list_committed(repo):
            with open(hostvars.committed_path(repo, name), encoding="utf-8") as fh:
                body = fh.read()
            for value in store.values():
                assert value not in body, f"{name}.yml carries a resolved secret"

    def test_hydration_happens_in_memory_and_is_not_written(self, tmp_path, store):
        from modules.nsot import hostvars
        repo = str(tmp_path)
        hostvars.write_committed(repo, {
            "hostname": "s1",
            "secrets": {"user_admin_secret": store["lab:s1:user_admin_secret"]},
        })
        from tests.intent_fixture import commit_intent
        commit_intent(repo)
        committed = hostvars.read_committed(repo, "s1")
        assert "secrets" not in committed

        live = hostvars.hydrate_secrets(committed, "s1", "lab")
        assert live["secrets"]["user_admin_secret"] == store["lab:s1:user_admin_secret"]

        with open(hostvars.committed_path(repo, "s1"), encoding="utf-8") as fh:
            assert store["lab:s1:user_admin_secret"] not in fh.read()

    def test_a_reference_with_no_stored_value_is_not_silently_empty(self, tmp_path, store):
        from modules.nsot import hostvars
        live = hostvars.hydrate_secrets(
            {"hostname": "s1", "secret_refs": ["missing_ref"]}, "s1")
        assert "missing_ref" not in live["secrets"]


class TestTheSecretCheckDoesNotRefuseLegitimateCommits:
    """A false refusal blocks the entire intent path behind a scary error.

    The first version compared by plain substring with a 3-character floor. A
    stored value of ``admin`` would have refused ``username admin privilege
    15`` — ordinary configuration, in the field it belongs in, reported as a
    leaked secret.
    """

    @pytest.fixture
    def short_secret(self, monkeypatch):
        from modules import credentials
        values = {"s1:user_admin_name": "admin"}
        monkeypatch.setattr(credentials, "get_template_secret",
                            lambda name: values.get(name, ""))
        monkeypatch.setattr(credentials, "list_template_secrets",
                            lambda: [{"name": n, "secret_kind": "plaintext",
                                      "rotatable": True} for n in values])
        return values

    @pytest.fixture
    def long_secret(self, monkeypatch):
        from modules import credentials
        values = {"s1:snmp_community_ro": "Str0ngC0mmunityValue"}
        monkeypatch.setattr(credentials, "get_template_secret",
                            lambda name: values.get(name, ""))
        monkeypatch.setattr(credentials, "list_template_secrets",
                            lambda: [{"name": n, "secret_kind": "plaintext",
                                      "rotatable": True} for n in values])
        return values

    def test_a_short_value_does_not_refuse_ordinary_config(self, tmp_path, short_secret):
        """A stored secret too short to check never refuses ordinary YAML: written, in
        Mercury's own formatting (C1693)."""
        from modules.nsot import hostvars
        text = "hostname: s1\nusers:\n- username admin privilege 15\n"
        path = hostvars.write_committed_text(str(tmp_path), "s1", text)
        assert open(path, encoding="utf-8").read() == hostvars.canonical(text)

    def test_the_floor_is_documented_not_incidental(self):
        from modules.nsot import hostvars
        assert hostvars.MIN_CHECKABLE_SECRET >= 8

    def test_a_partial_token_match_is_not_a_leak(self, tmp_path, long_secret):
        """Str0ngC0mmunityValue inside Str0ngC0mmunityValueExtended is a
        different value, not this one."""
        from modules.nsot import hostvars
        text = "hostname: s1\nbanner: Str0ngC0mmunityValueExtended\n"
        path = hostvars.write_committed_text(str(tmp_path), "s1", text)
        assert open(path, encoding="utf-8").read() == hostvars.canonical(text)

    def test_a_whole_token_match_is_still_refused(self, tmp_path, long_secret):
        from modules.nsot import hostvars
        with pytest.raises(hostvars.SecretLeak):
            hostvars.write_committed_text(
                str(tmp_path), "s1",
                f"hostname: s1\nbanner: {long_secret['s1:snmp_community_ro']}\n")

    def test_the_refusal_names_the_field_and_the_secret(self, tmp_path, long_secret):
        from modules.nsot import hostvars
        with pytest.raises(hostvars.SecretLeak) as exc:
            hostvars.write_committed_text(
                str(tmp_path), "s1",
                f"hostname: s1\nbanner: {long_secret['s1:snmp_community_ro']}\n")
        message = str(exc.value)
        assert "s1:snmp_community_ro" in message
        assert "banner" in message
        assert "line 2" in message

    def test_the_refusal_says_what_to_write_instead(self, tmp_path, long_secret):
        from modules.nsot import hostvars
        with pytest.raises(hostvars.SecretLeak) as exc:
            hostvars.write_committed_text(
                str(tmp_path), "s1",
                f"hostname: s1\nbanner: {long_secret['s1:snmp_community_ro']}\n")
        assert "secret_ref" in str(exc.value)
        assert "snmp_community_ro" in str(exc.value)

    def test_another_devices_secret_is_not_checked(self, tmp_path, long_secret):
        """Refs are namespaced by device; s2's store entry is not s1's business."""
        from modules.nsot import hostvars
        text = f"hostname: s2\nbanner: {long_secret['s1:snmp_community_ro']}\n"
        path = hostvars.write_committed_text(str(tmp_path), "s2", text)
        assert open(path, encoding="utf-8").read() == hostvars.canonical(text)


class TestEveryCheckableSecretOfTheDeviceIsChecked:
    """The value check skips another device's secret and a short one, and must go on to the
    next: a skip that ended the scan would let the leak after it through, a guard failing
    open. Its floor is inclusive: a value exactly MIN_CHECKABLE_SECRET long is checked (the
    serial mutation pass, 2026-10-14: `break` for either `continue`, and `<=` for `<`,
    survived)."""

    LEAKED = "Str0ngC0mmunityValue"

    def _store(self, monkeypatch, values):
        from modules import credentials
        monkeypatch.setattr(credentials, "get_template_secret",
                            lambda name: values.get(name, ""))
        monkeypatch.setattr(credentials, "list_template_secrets",
                            lambda: [{"name": n, "secret_kind": "plaintext",
                                      "rotatable": True} for n in values])

    @pytest.mark.parametrize("before", [{"lab:s2:snmp_community_ro": "AnotherDevicesValue"},
                                        {"lab:s1:user_admin_name": "admin"}],
                             ids=["another device's secret first", "a short secret first"])
    def test_a_skipped_secret_does_not_end_the_check(self, tmp_path, monkeypatch, before):
        from modules.nsot import hostvars
        self._store(monkeypatch, {**before, "lab:s1:snmp_community_ro": self.LEAKED})
        with pytest.raises(hostvars.SecretLeak):
            hostvars.write_committed_text(str(tmp_path), "s1",
                                          f"hostname: s1\nbanner: {self.LEAKED}\n")

    def test_a_value_exactly_at_the_floor_is_checked(self, tmp_path, monkeypatch):
        from modules.nsot import hostvars
        value = "Ab3dEf7h"
        assert len(value) == hostvars.MIN_CHECKABLE_SECRET
        self._store(monkeypatch, {"lab:s1:snmp_community_ro": value})
        with pytest.raises(hostvars.SecretLeak):
            hostvars.write_committed_text(str(tmp_path), "s1",
                                          f"hostname: s1\nbanner: {value}\n")


class TestToYamlIsAFixedPointOverItsOwnOutput:
    """``to_yaml`` destroyed every ``secret_ref`` on a second pass.

    It strips ``secrets`` on the way out and recomputes ``secret_refs`` *from
    that key*. Feed its own output back in — which is exactly what
    read-staged → write-committed does — and the key is gone, so the refs come
    back empty.

    The existing fixed-point test could not see this. It runs parse → render →
    parse and compares ``to_yaml`` of both; both inputs come from the parser
    and therefore always carry ``secrets``. The *parser* was tested for a fixed
    point; the *serialiser* never was.
    """

    def _doc(self):
        return {"hostname": "s4",
                "secrets": {"snmp_community_ro": "abc", "user_admin_secret": "xyz"},
                "interfaces": []}

    def test_a_second_pass_preserves_the_refs(self):
        from modules.nsot import hostvars
        once = hostvars.to_yaml(self._doc())
        twice = hostvars.to_yaml(hostvars.from_yaml(once))
        assert once == twice

    def test_a_third_pass_is_still_stable(self):
        from modules.nsot import hostvars
        text = hostvars.to_yaml(self._doc())
        for _ in range(3):
            text_next = hostvars.to_yaml(hostvars.from_yaml(text))
            assert text_next == text
            text = text_next

    def test_the_refs_survive_by_name(self):
        from modules.nsot import hostvars
        twice = hostvars.from_yaml(
            hostvars.to_yaml(hostvars.from_yaml(hostvars.to_yaml(self._doc()))))
        assert twice["secret_refs"] == ["snmp_community_ro", "user_admin_secret"]

    def test_an_empty_secrets_mapping_still_means_no_refs(self):
        """Present-but-empty is a real answer and must not fall back."""
        from modules.nsot import hostvars
        doc = hostvars.from_yaml(hostvars.to_yaml(
            {"hostname": "s4", "secrets": {}, "secret_refs": ["stale"]}))
        assert doc["secret_refs"] == []

    def test_round_tripping_through_the_committed_store_keeps_refs(self, tmp_path):
        from modules.nsot import hostvars
        repo = str(tmp_path)
        from tests.intent_fixture import commit_intent
        hostvars.write_committed(repo, self._doc())
        commit_intent(repo)
        first = hostvars.read_committed(repo, "s4")
        hostvars.write_committed(repo, first)
        commit_intent(repo, "fixture: re-commit")
        second = hostvars.read_committed(repo, "s4")
        assert second["secret_refs"] == ["snmp_community_ro", "user_admin_secret"]


class TestCommittedIntentMustBePrintableAscii:
    """The first of the two boundaries.

    Catching it at commit means the character never reaches a plan, so nobody
    confirms a command list that cannot be sent. The deploy path checks again
    before connecting: this is a value an operator types, and a guard on typed
    input belongs where the typing happens *and* where the sending happens.
    """

    def test_an_em_dash_is_refused_at_commit(self, tmp_path):
        from modules.nsot import hostvars
        with pytest.raises(hostvars.NonPrintableContent):
            hostvars.write_committed_text(
                str(tmp_path), "s4",
                "hostname: s4\ndescription: NSoT-managed — CSCI 5840 Lab 4\n")

    def test_the_error_names_character_codepoint_and_column(self, tmp_path):
        from modules.nsot import hostvars
        with pytest.raises(hostvars.NonPrintableContent) as exc:
            hostvars.write_committed_text(
                str(tmp_path), "s4", "hostname: s4\ndescription: a — b\n")
        message = str(exc.value)
        assert "U+2014" in message and "column" in message

    def test_the_refusal_names_the_line_and_its_column_and_what_to_type_instead(self, tmp_path):
        """The whole refusal: the character on line 2 at the column an editor shows, never
        a column counted across the lines before it (C767), and what to type instead (the
        serial mutation pass, 2026-10-14: the words, and the newlines' handling, survived)."""
        from modules.nsot import hostvars
        with pytest.raises(hostvars.NonPrintableContent) as exc:
            hostvars.write_committed_text(
                str(tmp_path), "s4", "hostname: s4\ndescription: a — b\n")
        assert str(exc.value) == (
            "s4: host_vars contains 1 character(s) an IOS CLI cannot accept — '—' (U+2014) "
            "at line 2, column 16. Use printable ASCII (0x20-0x7E); an em dash or a smart "
            "quote desynchronises the device's line parser and truncates the command.")

    def test_what_is_refused_is_every_non_printable_but_the_newlines(self):
        """Where a character sits never decides whether it is refused: a tab, a carriage
        return and a smart quote on any line are, a newline is not; past three, the rest
        are counted."""
        from modules.nsot import hostvars
        hostvars.assert_printable("hostname: s4\n\ndescription: plain\n", "s4")
        with pytest.raises(hostvars.NonPrintableContent) as exc:
            hostvars.assert_printable("a\tb\r\nc\n“d”\n", "s4")
        words = str(exc.value)
        assert "contains 4 character(s)" in words
        assert ("'\\t' (U+0009) at line 1, column 2, '\\r' (U+000D) at line 1, column 4, "
                "'“' (U+201C) at line 3, column 1, and 1 more.") in words
        with pytest.raises(hostvars.NonPrintableContent) as exc:     # exactly three: no "more"
            hostvars.assert_printable("a\tb\r\nc\n“d\n", "s4")
        assert "'“' (U+201C) at line 3, column 1. Use printable" in str(exc.value)

    def test_the_ascii_version_is_accepted(self, tmp_path):
        """The same description with an ASCII hyphen (not the en dash that corrupted one on
        a device) is accepted and written (in Mercury's own formatting, C1693)."""
        from modules.nsot import hostvars
        text = "hostname: s4\ndescription: mgmt identity - a b\n"
        path = hostvars.write_committed_text(str(tmp_path), "s4", text)
        assert open(path, encoding="utf-8").read() == hostvars.canonical(text)

    def test_write_committed_refuses_it_too(self, tmp_path):
        """Both entry points, not just the editor."""
        from modules.nsot import hostvars
        with pytest.raises(hostvars.NonPrintableContent):
            hostvars.write_committed(str(tmp_path),
                                     {"hostname": "s4", "banner": "a — b"})


class TestSecretsAreScopedToTheirDeviceList:
    """The collision that made one network deploy another network's credentials.

    The key was ``<hostname>:<ref>`` in one installation-wide store, built by
    four separate f-strings in three modules. Two lists that each contain a
    device called ``r1`` — the actual name in the reference lab, and the
    likeliest name in any second one — shared one key. The second list's
    extraction silently replaced the first's, and the first network then
    rendered and deployed the second network's SNMP community, with **every
    guard on the deploy path satisfied**: none of them asks which network a
    secret belongs to.
    """

    @pytest.fixture
    def store(self, tmp_path, monkeypatch):
        from modules import credentials
        monkeypatch.setattr(credentials, "_FILE",
                            str(tmp_path / "credential_profiles.json"))
        return credentials

    def test_two_lists_with_the_same_device_name_do_not_collide(self, store):
        from modules.nsot import hostvars

        hostvars.store_secrets({"secrets": {"snmp_community_ro": "NET-A-VALUE"}},
                               "r1", dry_run=False, list_name="campus")
        hostvars.store_secrets({"secrets": {"snmp_community_ro": "NET-B-VALUE"}},
                               "r1", dry_run=False, list_name="branch")

        assert store.get_template_secret(
            store.template_secret_key("campus", "r1", "snmp_community_ro")) == "NET-A-VALUE"
        assert store.get_template_secret(
            store.template_secret_key("branch", "r1", "snmp_community_ro")) == "NET-B-VALUE"
        assert len(store.list_template_secrets()) == 2

    def test_hydration_resolves_this_lists_secret(self, store):
        """The end the bug came out of: the wrong value reaching a render."""
        from modules.nsot import hostvars

        for list_name, value in (("campus", "NET-A-VALUE"), ("branch", "NET-B-VALUE")):
            hostvars.store_secrets({"secrets": {"snmp_community_ro": value}},
                                   "r1", dry_run=False, list_name=list_name)

        intent = {"hostname": "r1", "secret_refs": ["snmp_community_ro"]}
        campus = hostvars.hydrate_secrets(intent, "r1", "campus")
        branch = hostvars.hydrate_secrets(intent, "r1", "branch")

        assert campus["secrets"]["snmp_community_ro"] == "NET-A-VALUE"
        assert branch["secrets"]["snmp_community_ro"] == "NET-B-VALUE"

    def test_listing_can_be_filtered_to_one_list(self, store):
        from modules.nsot import hostvars
        for list_name in ("campus", "branch"):
            hostvars.store_secrets({"secrets": {"snmp_community_ro": "v"}},
                                   "r1", dry_run=False, list_name=list_name)

        assert [e["name"] for e in store.list_template_secrets("campus")] == \
               ["campus:r1:snmp_community_ro"]
        assert len(store.list_template_secrets()) == 2

    def test_a_write_may_not_replace_another_lists_secret(self, store):
        """Defence for the case that caused the bug: a hand-built key.

        List-scoped keys already make the collision impossible through
        `template_secret_key`. This guard covers a caller that constructs the
        key itself, which is exactly what the four f-strings were.
        """
        store.set_template_secret("campus:r1:snmp_community_ro", "NET-A",
                                  list_name="campus")
        with pytest.raises(store.SecretOwnedByAnotherList) as excinfo:
            store.set_template_secret("campus:r1:snmp_community_ro", "NET-B",
                                      list_name="branch")

        assert "campus" in str(excinfo.value)
        assert store.get_template_secret("campus:r1:snmp_community_ro") == "NET-A"

    def test_a_list_may_update_its_own_secret(self, store):
        """Rotation must still work — the guard is about OTHER lists."""
        store.set_template_secret("campus:r1:snmp_community_ro", "OLD",
                                  list_name="campus")
        store.set_template_secret("campus:r1:snmp_community_ro", "NEW",
                                  list_name="campus")
        assert store.get_template_secret("campus:r1:snmp_community_ro") == "NEW"

    def test_the_key_is_built_in_exactly_one_place(self):
        """Four f-strings in three modules is how the shapes drifted apart.

        C1244: this grepped for the text ``{host}:{`` or ``{hostname}:{``, a proxy: it refused
        a Kea service's ``f"{host}:{port}"`` (no secret) and passed a key built with any other
        variable's name. The property, parsed: no key the template-secret store is handed
        (`KEY_TAKERS`' first argument, or the variable it names in its function) is built by
        hand, an f-string, a ``+`` or ``%`` of strings or a ``.format``; a key comes from its
        builders (`credentials.template_secret_key`, `profile_secret_key`) or from the store's
        own list. Comments and prose are never code, so a mention is never a construction.
        """
        found, strays = _key_scan(_product_sources())
        assert found >= KEY_TAKERS_AT_LEAST, (
            f"the floor: {found} calls handing the store a key, fewer than "
            f"{KEY_TAKERS_AT_LEAST}: the scan no longer sees them")
        assert strays == [], (
            "a template-secret key is built outside its builders:\n" + "\n".join(strays))

    def test_the_key_scan_finds_a_hand_built_key_and_passes_a_built_one(self):
        planted = {"planted.py": (
            "def a(n, h, r, v):\n"
            "    set_template_secret(f\"{n}:{h}:{r}\", v)\n"
            "def b(n, h, r):\n"
            "    key = n + ':' + h\n"
            "    return credentials.get_template_secret(key)\n"
            "def c(n, h, r):\n"
            "    return get_template_secret(template_secret_key(n, h, r))\n"
            "def d(n, h, r):\n"
            "    key = template_secret_key(n, h, r)\n"
            "    return delete_template_secret(key)\n"
            "def e(host, port):\n"
            "    return f\"{host}:{port}\"\n")}
        found, strays = _key_scan(planted)
        assert found == 4, found
        assert [x.split(":")[1] for x in strays] == ["2", "5"], strays


#: The store's functions handed a template-secret key as their first argument.
KEY_TAKERS = frozenset({"get_template_secret", "set_template_secret", "delete_template_secret",
                        "template_secret_kind"})
#: Calls handing the store a key in modules/, routes/ and scripts/ (21 found, 2026-12-25).
KEY_TAKERS_AT_LEAST = 15


def _product_sources() -> dict:
    from tests import source_index

    out = {}
    for path in source_index.tracked("modules", "routes", "scripts", suffix=".py"):
        with open(path, encoding="utf-8") as fh:
            out[os.path.relpath(path, source_index.ROOT)] = fh.read()
    return out


def _hand_built(node) -> bool:
    import ast

    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        return True
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "format")


def _key_scan(sources: dict) -> tuple:
    """``(calls handing the store a key, ["<file>:<line>: <why>", ...])``."""
    import ast

    found, strays = 0, []
    for path, text in sorted(sources.items()):
        tree = ast.parse(text)
        scopes = [n for n in ast.walk(tree)
                  if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))] + [tree]
        seen = set()
        for scope in scopes:
            assigned = {}
            for n in ast.walk(scope):
                if isinstance(n, ast.Assign):
                    for t in n.targets:
                        if isinstance(t, ast.Name):
                            assigned.setdefault(t.id, []).append(n.value)
            for n in ast.walk(scope):
                if not isinstance(n, ast.Call) or not n.args or id(n) in seen:
                    continue
                name = (n.func.id if isinstance(n.func, ast.Name) else
                        n.func.attr if isinstance(n.func, ast.Attribute) else "")
                if name not in KEY_TAKERS:
                    continue
                seen.add(id(n))
                found += 1
                arg = n.args[0]
                values = assigned.get(arg.id, []) if isinstance(arg, ast.Name) else [arg]
                if any(_hand_built(v) for v in values):
                    strays.append(f"{path}:{n.lineno}: {name}'s key is built by hand")
    return found, strays


class TestLegacySecretMigration:
    """Existing keys predate list scoping and all belong to the only list."""

    @pytest.fixture
    def store(self, tmp_path, monkeypatch):
        from modules import credentials
        monkeypatch.setattr(credentials, "_FILE",
                            str(tmp_path / "credential_profiles.json"))
        credentials.set_template_secret("r1:snmp_community_ro", "LEGACY-A")
        credentials.set_template_secret("s1:user_admin_secret", "LEGACY-B",
                                        secret_kind="hash")
        return credentials

    def test_dry_run_writes_nothing(self, store):
        result = store.migrate_template_secrets_to_list_scope("Default")
        assert result["dry_run"] is True
        assert result["count"] == 2
        assert store.get_template_secret("r1:snmp_community_ro") == "LEGACY-A"
        assert store.get_template_secret("default:r1:snmp_community_ro") == ""

    def test_apply_moves_keys_and_preserves_values_and_kinds(self, store):
        store.migrate_template_secrets_to_list_scope("Default", dry_run=False)

        assert store.get_template_secret("default:r1:snmp_community_ro") == "LEGACY-A"
        assert store.get_template_secret("default:s1:user_admin_secret") == "LEGACY-B"
        assert store.get_template_secret("r1:snmp_community_ro") == ""

        kinds = {e["name"]: e["secret_kind"] for e in store.list_template_secrets()}
        assert kinds["default:s1:user_admin_secret"] == "hash"
        assert kinds["default:r1:snmp_community_ro"] == "plaintext"

    def test_migration_is_idempotent(self, store):
        store.migrate_template_secrets_to_list_scope("Default", dry_run=False)
        again = store.migrate_template_secrets_to_list_scope("Default", dry_run=False)

        assert again["count"] == 0
        assert len(again["skipped"]) == 2
        assert store.get_template_secret("default:r1:snmp_community_ro") == "LEGACY-A"

    def test_a_migrated_key_is_owned_and_guarded(self, store):
        """After migration the ownership guard protects it."""
        store.migrate_template_secrets_to_list_scope("Default", dry_run=False)
        with pytest.raises(store.SecretOwnedByAnotherList):
            store.set_template_secret("default:r1:snmp_community_ro", "X",
                                      list_name="branch")
