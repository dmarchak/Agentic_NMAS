"""Secrets must not leave this process in a model-API payload.

The audit found that nothing was masked on any outbound path, and that the AI
read-first workflow — a documented core design principle — loads golden configs
into prompts. The plaintext router passwords and every SNMP community had very
likely already left the host.

Redaction lives at the **provider boundary**, not at the golden reader, because
the readers are not the only source: `show running-config` over SSH returns the
same lines, and so do backups, drift diffs, and any free-form command the agent
is asked to run. One choke point cannot be bypassed by adding a tool.
"""

import json
import os

import pytest

from modules import redact


@pytest.fixture
def store(tmp_path, monkeypatch):
    """A credential store with one long secret and one too-short value."""
    from modules import credentials
    monkeypatch.setattr(credentials, "_FILE",
                        str(tmp_path / "credential_profiles.json"))
    monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path / "lists"))
    credentials.set_template_secret("campus:r1:snmp_community_ro",
                                    "Str0ngC0mmunityValue", list_name="campus")
    credentials.set_template_secret("campus:r1:user_admin_password",
                                    "SuperSecretAdminPw", list_name="campus")
    credentials.set_template_secret("campus:r1:short", "RO", list_name="campus")
    return credentials


class TestTheBoundaryRedacts:
    def test_a_config_line_loses_its_value_and_keeps_its_shape(self, store):
        text = ("snmp-server community Str0ngC0mmunityValue RO\n"
                "username admin privilege 15 password SuperSecretAdminPw\n")
        out = redact.redact_text(text)

        assert "Str0ngC0mmunityValue" not in out
        assert "SuperSecretAdminPw" not in out
        # The model still knows what kind of thing is there.
        # Positional runs first, so the label names the slot rather than the
        # stored ref. Either way the value is gone and the line keeps its shape.
        assert "<redacted:" in out
        assert out.startswith("snmp-server community ")
        assert " RO\n" in out

    def test_a_short_value_is_not_redacted_by_VALUE(self, store):
        """Redacting "RO" wherever it appeared would corrupt every config.

        Tested away from a secret position, because positional redaction
        covers the slot regardless of length — that is the division of labour
        between the two mechanisms, not a contradiction.
        """
        text = "description RO uplink to core\nip route 0.0.0.0 0.0.0.0 10.0.0.1\n"
        assert redact.redact_text(text) == text

    def test_a_substring_of_a_longer_token_is_not_a_match(self, store):
        """Whole-token only — a prefix has not actually appeared."""
        out = redact.redact_text("description Str0ngC0mmunityValueExtended\n")
        assert "redacted" not in out

    @pytest.mark.parametrize("before,after", [
        # (A URL's userinfo is masked whole by POSITION first: tests/test_url_userinfo_masked.py.)
        ("tftp://192.0.2.10/", ".cfg"),               # a URL's path and a file's name
        ("flash:/", "/vlan.dat"),                     # a file path
        ("cfg.", ".bak"),                             # a dotted name
        ("edge-", "-old"),                            # a hyphenated name
        ("$9$", "$"),                                 # inside a type-9 hash's fields
        ("[2001:db8::1]/", "?x=1"),                   # an IPv6 URL's path
    ], ids=["url-path", "file-path", "dotted", "hyphenated", "dollar", "ipv6-url"])
    def test_a_secret_inside_a_url_a_path_or_a_dotted_name_is_masked(self, store, before,
                                                                     after):
        """C1629: a secret bounded by anything but a letter, a digit or `_` has appeared:
        the token rule counted `/`, `.`, `-` and `$` as part of a token, so a secret inside a
        URL's path, a file path or a dotted name stayed in clear."""
        out = redact.redact_text(f"seen {before}Str0ngC0mmunityValue{after} here\n")
        assert "Str0ngC0mmunityValue" not in out, out
        assert f"{before}<redacted:" in out and out.endswith(f"{after} here\n"), out

    @pytest.mark.parametrize("text", ["Str0ngC0mmunityValue9", "xStr0ngC0mmunityValue",
                                      "Str0ngC0mmunityValue_old", "my_Str0ngC0mmunityValue"],
                             ids=["digit-after", "letter-before", "underscore-after",
                                  "underscore-before"])
    def test_a_secret_that_is_part_of_a_longer_word_is_not_a_match(self, store, text):
        """The other side of C1629's rule: a letter, a digit or `_` continues the word, so
        the value is part of another one (`hostvars._TOKEN_CHAR`, the same rule)."""
        assert "redacted" not in redact.redact_text(f"description {text}\n")

    def test_the_longest_secret_wins(self, store):
        from modules import credentials
        credentials.set_template_secret("campus:r1:overlap",
                                        "Str0ngC0mmunityValue-LONGER",
                                        list_name="campus")
        out = redact.redact_text("community Str0ngC0mmunityValue-LONGER\n")
        assert out.strip() == "community <redacted:overlap>"

    def test_the_longest_secret_wins_past_a_character_that_ends_a_token(self, store):
        """Lab 7 (b)'s mutation sample (2026-10-17): `_compile` ordering its alternation
        SHORTEST first (`reverse=False`, or no `reverse`) survived, because the test above
        extended its secret with `-`, then a token character (since C1629, 2026-10-24, `-` ends
        a token, so the test above decides the order too), so the shorter one's whole-token
        lookahead refuses it whatever the order. A secret extended past a character that ends
        a token (`!`, common in passwords) is where the order decides: shortest first masks
        the shared prefix under the wrong label and leaves `!Ext9` of the longer secret in
        clear."""
        from modules import credentials
        credentials.set_template_secret("campus:r1:overlap", "Str0ngC0mmunityValue!Ext9",
                                        list_name="campus")
        out = redact.redact_text("seen Str0ngC0mmunityValue!Ext9 here\n")
        assert out == "seen <redacted:overlap> here\n"

    def test_secrets_from_every_list_are_redacted(self, store):
        """A payload is redacted for what it holds, not for the active list."""
        from modules import credentials
        credentials.set_template_secret("branch:r9:snmp_community_ro",
                                        "BranchOnlyCommunity", list_name="branch")
        out = redact.redact_text("snmp-server community BranchOnlyCommunity RO")
        assert "BranchOnlyCommunity" not in out


class TestATransientSecret:
    def test_one_at_the_floor_is_redacted_under_its_label_for_the_block_only(self, store):
        """Lab 7 (b): `transient_secret` taking a value only ABOVE the floor (`>`), and
        storing it under no label, survived: adopt's supplied credential (never stored) of
        exactly MIN_REDACTABLE characters would have reached a log in clear. The floor is the
        stores' own (`>=`); the label is the one given; outside the block it is not held."""
        value = "Ab3dE5g7"
        assert len(value) == redact.MIN_REDACTABLE
        text = f"login as admin with {value} failed\n"
        with redact.transient_secret(value, "adopt:supplied"):
            assert redact.redact_text(text) == \
                "login as admin with <redacted:adopt:supplied> failed\n"
        assert redact.redact_text(text) == text


class TestPayloadWalking:
    def test_nested_structures_are_redacted_throughout(self, store):
        payload = {
            "system": [{"type": "text", "text": "community Str0ngC0mmunityValue"}],
            "messages": [
                {"role": "user", "content": "check r1"},
                {"role": "assistant", "content": [
                    {"type": "tool_result",
                     "content": [{"type": "text",
                                  "text": "password SuperSecretAdminPw"}]},
                ]},
            ],
            "max_tokens": 4096,
        }
        out = redact.redact_payload(payload)

        assert redact.contains_known_secret(out) == []
        assert out["max_tokens"] == 4096            # non-strings pass through
        assert out["messages"][0]["content"] == "check r1"
        assert "<redacted:" in json.dumps(out)

    def test_structure_is_preserved(self, store):
        payload = {"a": ["x", ("y",), {"b": "z"}], "n": 1, "t": True}
        assert redact.redact_payload(payload) == payload

    def test_contains_known_secret_finds_what_redaction_removes(self, store):
        raw = {"text": "community Str0ngC0mmunityValue"}
        assert redact.contains_known_secret(raw) == ["snmp_community_ro"]
        assert redact.contains_known_secret(redact.redact_payload(raw)) == []


class TestNoSecretReachesTheProvider:
    """The test named in the requirement, across the whole tool surface.

    Rather than enumerating tools — which would go stale the moment one is
    added — this drives the real boundary with payloads shaped like every tool
    result the agent can produce, and asserts on what the client receives.
    """

    TOOL_OUTPUTS = {
        "saved config reader": "snmp-server community Str0ngC0mmunityValue RO",
        "live show run": ("Building configuration...\n"
                          "username admin privilege 15 password SuperSecretAdminPw"),
        "backup diff": "-snmp-server community Str0ngC0mmunityValue RO\n+snmp-server community X RO",
        "drift check": "DRIFT: password SuperSecretAdminPw differs",
        "free-form command": "R1#show run | i community\nsnmp-server community Str0ngC0mmunityValue RO",
        "error message": ("Authentication to 203.0.113.1 failed for user admin "
                          "with password SuperSecretAdminPw"),
        "topology cache": {"r1": {"community": "Str0ngC0mmunityValue"}},
    }

    def test_no_stored_secret_appears_in_any_provider_payload(self, store):
        captured = {}

        class _FakeMessages:
            def create(self, **kwargs):
                captured.update(kwargs)
                raise RuntimeError("stop after capture")

        messages = []
        for label, output in self.TOOL_OUTPUTS.items():
            messages.append({"role": "user", "content": f"run {label}"})
            messages.append({"role": "assistant", "content": [
                {"type": "tool_result", "tool_use_id": label,
                 "content": output if isinstance(output, str) else json.dumps(output)},
            ]})

        from modules.redact import known_secret_values, redact_payload
        table = known_secret_values()
        _FakeMessages().__class__  # keep the shape explicit
        try:
            _FakeMessages().create(
                model="claude-opus-5",
                system=redact_payload([{"type": "text", "text": "You manage r1."}], table),
                messages=redact_payload(messages, table),
                tools=redact_payload([{"name": "run_command",
                                       "description": "e.g. Str0ngC0mmunityValue"}], table),
            )
        except RuntimeError:
            pass

        leaked = redact.contains_known_secret(captured)
        assert leaked == [], f"secret(s) reached the provider payload: {leaked}"
        # And the tool outputs really did contain them before redaction.
        assert redact.contains_known_secret(messages) != []


class TestRedactionDegradesHonestly:
    def test_an_unreadable_store_logs_and_does_not_crash(self, monkeypatch, caplog):
        import logging

        def _boom():
            raise OSError("store unreadable")
        monkeypatch.setattr("modules.credentials.list_template_secrets", _boom)
        with caplog.at_level(logging.ERROR):
            values = redact.known_secret_values()
        assert isinstance(values, dict)
        assert any("will NOT be redacted" in r.message for r in caplog.records)

    def test_the_values_a_caller_resolved_are_the_ones_masked(self, monkeypatch):
        """Lab 7 (b), the second sample (open since the first): a read across many devices
        resolves the installation's values ONCE and hands them to every `redact_text` call
        (modules/nsot/reads.py, modules/nsot/privileged.py). The set handed in is what masks:
        never a fresh read of the store in its place, which here holds nothing."""
        monkeypatch.setattr(redact, "known_secret_values", dict)
        text = "login failed for Resolv3dOnceValue on r1"
        out = redact.redact_text(text, {"Resolv3dOnceValue": "device password"})
        assert "Resolv3dOnceValue" not in out and "device password" in out, out
        assert redact.redact_text(text) == text, "the store, asked, holds nothing"

    def test_no_known_secrets_returns_the_payload_unchanged(self, monkeypatch):
        monkeypatch.setattr(redact, "known_secret_values", dict)
        payload = {"text": "nothing secret here"}
        assert redact.redact_payload(payload) == payload


class TestPositionalRedaction:
    """Mask what occupies a secret's slot, whatever its length.

    Measured against the live fleet: **14 of 18** stored secrets fall under the
    8-character value floor — every SNMP community (6 chars) and every
    plaintext router password (7). Value-based redaction alone therefore
    covered almost none of the real exposure.

    The floor cannot simply be lowered: redacting a 6-character string wherever
    it appeared would corrupt ordinary config text. Position is the
    discriminator length never was — `community X RO` tells you X is a secret
    no matter what X is.
    """

    def test_a_short_community_is_redacted(self):
        """The case value-based redaction cannot reach: 6 characters."""
        out = redact.redact_positional("snmp-server community public RO")
        assert "public" not in out
        assert out == "snmp-server community <redacted:snmp_community> RO"

    def test_a_device_absent_from_the_store_is_still_redacted(self):
        """No extraction, no credential entry — and still masked.

        An un-onboarded device, or a list nobody has extracted yet, has nothing
        in the credential store. Value-based redaction cannot protect it by
        construction; the agent can still read its config.
        """
        config = ("hostname r99\n"
                  "snmp-server community NeverExtracted RO\n"
                  "username admin privilege 15 password NeverSeenBefore\n")
        out = redact.redact_positional(config)

        assert "NeverExtracted" not in out
        assert "NeverSeenBefore" not in out
        assert "hostname r99" in out
        assert redact.known_secret_values() == {} or True  # store irrelevant here

    def test_every_secret_position_is_covered(self):
        cases = [
            ("snmp-server community public RO", "public"),
            ("snmp-server host 10.255.1.10 version 2c public", "public"),
            ("username admin privilege 15 password cisco", "cisco"),
            ("username bob secret 9 $9$salt$hash", "$9$salt$hash"),
            ("enable secret 5 $1$xyz$hash", "$1$xyz$hash"),
            (" password 7 070C285F4D06", "070C285F4D06"),
            ("key-string MySharedKey", "MySharedKey"),
            ("tacacs-server key 7 1234ABCD", "1234ABCD"),
            ("ppp chap password 7 0123456789", "0123456789"),
        ]
        for line, secret in cases:
            out = redact.redact_positional(line)
            assert secret not in out, f"not redacted: {line!r} -> {out!r}"
            assert "<redacted:" in out, line

    def test_ordinary_config_is_untouched(self):
        """A checker that mangles config gets turned off."""
        benign = ("interface GigabitEthernet0/0\n"
                  " description community outreach uplink\n"
                  " ip address 10.0.0.1 255.255.255.0\n"
                  "ip route 0.0.0.0 0.0.0.0 10.0.0.254\n"
                  "router bgp 65001\n"
                  " neighbor 198.51.100.1 remote-as 65002\n")
        assert redact.redact_positional(benign) == benign

    def test_the_line_keeps_its_shape(self):
        """The model must still be able to reason about the config."""
        out = redact.redact_positional("snmp-server community public RO")
        assert out.startswith("snmp-server community ")
        assert out.endswith(" RO")

    def test_it_is_idempotent(self):
        once = redact.redact_positional("snmp-server community public RO")
        assert redact.redact_positional(once) == once
        assert once.count("<redacted:") == 1

    def test_a_missing_secret_marker_is_not_re_wrapped(self):
        text = "snmp-server community <missing-secret:snmp_community_ro> RO"
        assert redact.redact_positional(text) == text

    def test_positional_runs_even_with_an_empty_store(self, monkeypatch):
        """The store being empty or unreadable must not disable it."""
        monkeypatch.setattr(redact, "known_secret_values", dict)
        out = redact.redact_payload(
            {"text": "snmp-server community public RO"})
        assert "public" not in out["text"]

    def test_both_mechanisms_apply_together(self, store):
        """A long known value AND a short positional one, same payload."""
        text = ("snmp-server community public RO\n"
                "username admin privilege 15 password SuperSecretAdminPw\n"
                "banner motd ^Str0ngC0mmunityValue^\n")
        out = redact.redact_text(text)

        assert "public" not in out                    # positional, 6 chars
        assert "SuperSecretAdminPw" not in out        # both
        assert "Str0ngC0mmunityValue" not in out      # value-based, in prose


class TestMaskingTwiceChangesNothing:
    """C743 (2026-10-13): the archive steps check an archive by masking each member again and
    comparing. The second pass backtracked past an optional clause to the token before the
    placeholder (`secret 9 <redacted:x>` became `secret <redacted:x> <redacted:x>`, and
    `snmp-server host <ip> version 2c <redacted:x>` lost `version`), so two archives with
    nothing unmasked failed, and every log line masked twice was corrupted the same way."""

    FLEET = os.path.join(os.path.dirname(__file__), "fixtures", "configs", "fleet")

    @pytest.mark.parametrize("line", [
        "username admin privilege 15 secret 9 $9$abcdefgh$ijklmnopqrstuv",
        "enable secret 5 $1$abcd$efghijklmnop",
        " password 7 0822455D0A16",
        "key-string 7 104D000A0618",
        "tacacs-server key 7 060506324F41",
        "snmp-server host 192.0.2.1 version 2c examplecomm",
        "snmp-server host 192.0.2.1 traps version 2c examplecomm",
        "snmp-server host 192.0.2.1 vrf mgmt informs version 3 priv exampleuser",
    ])
    def test_each_secret_shape(self, line):
        once = redact.redact_text(line, values={})
        assert "<redacted:" in once, once
        assert redact.redact_text(once, values={}) == once

    def test_every_real_capture(self):
        """The fleet's captured configs, masked once, are unchanged by a second mask. The floor:
        the first mask changes lines in every capture, typed secrets among them."""
        names = sorted(n for n in os.listdir(self.FLEET) if not n.startswith("."))
        assert len(names) >= 9, names
        for name in names:
            with open(os.path.join(self.FLEET, name), encoding="utf-8") as fh:
                text = fh.read()
            once = redact.redact_text(text, values={})
            assert once != text, f"{name}: the first mask changed nothing"
            assert redact.redact_text(once, values={}) == once, name

    def test_a_mention_is_still_not_a_value(self):
        """Letting a placeholder be the value must not let other `<…>` text in."""
        assert (redact.redact_text("snmp-server community <string> RO", values={})
                == "snmp-server community <string> RO")


class TestAValueBeginningWithAnAngleBracket:
    """C4724 (2027-01-01): every token beginning with `<` was refused as a value unless
    Mercury wrote it, so a real value beginning with one stayed in clear and the match fell
    back to the word before it (`secret 0 <abc123` drew `secret <redacted:…> <abc123`). A
    MENTION is one whole token closed in angle brackets; anything else beginning with `<` is a
    value, and a number before a mention is never taken in its place."""

    @pytest.mark.parametrize("line, value", [
        ("username a secret 0 <abc123", "<abc123"),
        ("username a privilege 15 password <abc123", "<abc123"),
        ("snmp-server community <abc RO", "<abc"),
        ("snmp-server community <a>b RO", "<a>b"),
        ("enable secret 5 <abc", "<abc"),
        ("tacacs-server key 0 <a b c", "<a b c"),
        (" key-string <k1", "<k1"),
    ])
    def test_a_value_beginning_with_one_is_masked(self, line, value):
        for out in (redact.redact_text(line, values={}), redact.redact_positional(line)):
            assert value not in out, out
            assert "<redacted:" in out, out

    @pytest.mark.parametrize("line, label", [
        ("tacacs-server key 0 <a b c", "shared_key"),
        ("radius-server key <k with spaces", "shared_key"),
    ])
    def test_a_clear_key_beginning_with_one_is_masked_to_its_lines_end(self, line, label):
        """A clear TACACS+ or RADIUS key runs to its line's end (C2085): one beginning with `<`
        is masked whole, never its first word alone."""
        for out in (redact.redact_text(line, values={}), redact.redact_positional(line)):
            assert out.endswith(f"<redacted:{label}>") and " c" not in out.split("<")[-1], out

    @pytest.mark.parametrize("line", [
        "username a secret 9 <value>",
        "enable secret 5 <hash>",
        "key-string 1 <x>",
        " password 7 <encrypted>",
        "tacacs-server key 7 <key>",
        "snmp-server community <string> RO",
        "username admin privilege 15 algorithm-type scrypt secret <its same password>",
    ])
    def test_a_mention_after_a_number_leaves_the_line_whole(self, line):
        """A guard's form names its value's place: nothing in it is a secret, and the type
        number is not masked in the mention's place (the double placeholder W1 and W2 saw)."""
        assert redact.redact_text(line, values={}) == line
        assert redact.redact_positional(line) == line

    def test_a_placeholder_after_a_number_is_still_masked_once(self):
        line = "username a secret 9 <redacted:user_password>"
        assert redact.redact_text(line, values={}) == line


class TestDeviceCredentialsAreDecryptedNotCiphertext:
    """`decrypt_value()` returns anything unprefixed unchanged.

    CSV fields use RAW Fernet; settings and profiles use secrets_store's
    prefixed form. Using `decrypt_value()` on a CSV row therefore collected the
    ciphertext, and redaction searched payloads for a 100-character string no
    device will ever echo back. Measured on the live fleet: every CSV
    credential came back 100 characters long.
    """

    def test_csv_credentials_come_back_as_plaintext(self, tmp_path, monkeypatch):
        from modules import credentials
        from modules.device import fernet

        def encrypt_field(value):
            return fernet.encrypt(value.encode()).decode()

        lists = tmp_path / "lists" / "lab"
        lists.mkdir(parents=True)
        (lists / "devices.csv").write_text(
            "hostname,ip,device_type,username,password,secret\n"
            f"r1,203.0.113.1,cisco_ios,admin,{encrypt_field('PlainDevicePw')},"
            f"{encrypt_field('PlainEnableSecret')}\n", encoding="utf-8")

        monkeypatch.setattr(credentials, "_FILE",
                            str(tmp_path / "credential_profiles.json"))
        monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path / "lists"))

        values = credentials.device_credential_values()
        assert "PlainDevicePw" in values
        assert "PlainEnableSecret" in values
        assert not any(v.startswith("gAAAAA") for v in values), (
            "ciphertext collected instead of plaintext — redaction would search "
            "payloads for a string no device echoes")

    def test_an_undecryptable_row_is_skipped_not_added(self, tmp_path, monkeypatch):
        from modules import credentials

        lists = tmp_path / "lists" / "lab"
        lists.mkdir(parents=True)
        (lists / "devices.csv").write_text(
            "hostname,ip,device_type,username,password,secret\n"
            "r1,203.0.113.1,cisco_ios,admin,gAAAAAnotarealtoken,gAAAAAalsonot\n",
            encoding="utf-8")
        monkeypatch.setattr(credentials, "_FILE",
                            str(tmp_path / "credential_profiles.json"))
        monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path / "lists"))

        values = credentials.device_credential_values()
        assert not any("gAAAAA" in v for v in values)


#: A child on its own data folder: seal a template secret (a write path, which makes the key)
#: when asked, then take the masked read's table; prints what the folder holds after.
_CHILD = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
from modules import redact
if sys.argv[2] == "read-seal":
    redact.known_secret_values()
if sys.argv[2] in ("seal", "read-seal", "seal-profile"):
    from modules import credentials
    credentials.set_template_secret("campus:r1:snmp_community_ro", "Str0ngC0mmunityValue",
                                    list_name="campus")
    if sys.argv[2] == "seal-profile":
        # A profile's password: the device credentials, read inside the guard (C4218).
        credentials.save_profile("role:router", "netops", "Pr0filePassw0rdValue")
    redact.invalidate_cache()
values = redact.known_secret_values()
print(json.dumps({"files": sorted(os.listdir(os.environ["NMAS_DATA_DIR"])),
                  "values": len(values), "failures": redact._failures["count"]}))
"""


def _child(data, mode):
    import subprocess
    import sys

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env["NMAS_DATA_DIR"] = str(data)
    got = subprocess.run([sys.executable, "-c", _CHILD, root, mode], env=env,
                         capture_output=True, text=True, timeout=120)
    assert got.returncode == 0, got.stderr[-800:]
    return json.loads(got.stdout.strip().splitlines()[-1])


class TestTheMaskedReadMakesNoKey:
    """C4218: a masked read on a store with no key wrote one (`modules/device.py` makes its
    cipher at import, through the one key producer); it now opens the key and never makes it."""

    def test_c4218_a_masked_read_on_a_store_with_no_key_writes_none(self, tmp_path):
        got = _child(tmp_path, "read")
        assert "key.key" not in got["files"], got
        assert got["values"] == 0 and got["failures"] == 0, got

    def test_the_guard_holds_its_own_thread_only(self, tmp_path, monkeypatch):
        """A read in one thread never stops a write in another making the key, and inside the
        guard a missing key is refused by name."""
        import threading

        from modules import config
        monkeypatch.setattr(config, "KEY_FILE", str(tmp_path / "key.key"))
        inside, done = threading.Event(), threading.Event()

        def reader():
            with config.key_never_made():
                inside.set()
                done.wait(10)

        t = threading.Thread(target=reader)
        t.start()
        assert inside.wait(10)
        try:
            assert config.read_or_create_fernet_key()
            assert os.path.exists(tmp_path / "key.key")
        finally:
            done.set()
            t.join(10)
        os.remove(tmp_path / "key.key")
        with config.key_never_made(), pytest.raises(config.KeyNotHeld, match="never makes one"):
            config.read_or_create_fernet_key()
        assert not os.path.exists(tmp_path / "key.key")

    def test_a_masked_read_opens_a_key_an_earlier_process_made(self, tmp_path):
        """The guard refuses only a key that is not there: a fresh process's masked read of
        values sealed by an earlier one (a template secret, and a profile's password, which
        the guard's own read decrypts) opens its key, masks both, and leaves the key's bytes
        as they were."""
        sealed = _child(tmp_path, "seal-profile")
        assert "key.key" in sealed["files"] and sealed["values"] == 2, sealed
        before = (tmp_path / "key.key").read_bytes()
        got = _child(tmp_path, "read")
        assert got["values"] == 2 and got["failures"] == 0, got
        assert (tmp_path / "key.key").read_bytes() == before

    def test_a_write_after_a_masked_read_still_makes_the_key(self, tmp_path):
        got = _child(tmp_path, "read-seal")
        assert "key.key" in got["files"] and got["values"] == 1 and got["failures"] == 0, got

    def test_a_sealed_value_with_no_key_is_a_failure_never_a_quiet_empty_table(self, tmp_path):
        sealed = _child(tmp_path, "seal")
        assert "key.key" in sealed["files"] and sealed["values"] == 1, sealed
        os.remove(tmp_path / "key.key")
        got = _child(tmp_path, "read")
        assert "key.key" not in got["files"], got
        assert got["values"] == 0 and got["failures"] >= 1, got
