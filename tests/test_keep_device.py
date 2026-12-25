"""Keep device (docs/RESTORE_OR_KEEP_DESIGN.md item 3): a device's intent taken from what it runs,
`modules/nsot/keep.py`.

On the host's REAL committed documents (tests/fixtures/committed/README.md, the fixture `host`
of tests/test_committed_before_p1.py): r2, an IOS-XE router, and s1, a vIOS-L2 switch, each
with its committed intent (written by an older parser, so its printed form differs from
today's parse of the same device) and its committed golden. Every change to a golden is one
line of the real capture replaced, read back by the platform parser.

- A device whose running configuration is its intent but for the document's printed form:
  the kept intent is the parse's values, and a deploy of it sends nothing.
- What a saved configuration cannot show survives: committed `no_shutdown`, secret
  references (renamed to committed intent's), and keys the parse does not model.
- A changed or new secret refuses the keep, naming the reference; nothing is committed and the
  planted value is nowhere in the answer or the log.
- The commit is bound to the preview: intent moved since, or the golden moved since, is
  refused; a device without full intent is refused and pointed at Seed.
- An interface's IPv4 and IPv6 addresses changed on the device are both kept.

Expected documents are the parser's own output on the same capture (the source Keep takes the
device's values from) or the fixture's YAML with a hand-written edit, never keep's.
"""

import json
import logging
import os
import re
import subprocess

import pytest
import yaml

from tests.test_committed_before_p1 import SECRETS, host  # noqa: F401  (the fixture)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures", "committed")
PLATFORMS = {"r2": "cisco_iosxe", "s1": "cisco_ios"}
ADDRESSES = {"r2": "192.0.2.12", "s1": "192.0.2.21"}
ACTOR = "person@example.invalid"
#: A secret value planted in a capture: it must appear nowhere Keep answers or logs.
PLANTED = "Pl4ntedCommunity7"


@pytest.fixture(autouse=True)
def _own_credential_store(monkeypatch, tmp_path):
    """Each test its own, empty credential store (C4378): the leak guard
    (`hostvars.assert_no_secret_values`) enumerates the store's keys, and the committed
    fixtures' SECRETS are masked placeholders, so a key another test in the same worker left
    behind (`lab:r2:snmp_community_ro`) made a commit holding that placeholder refuse, and the
    test passed or failed by which tests ran before it (the gate of 2026-11-29, shard
    browser1)."""
    monkeypatch.setattr("modules.credentials._FILE", str(tmp_path / "credential_profiles.json"))


def _text(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as fh:
        return fh.read()


def _git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True,
                          text=True).stdout.strip()


def _head(host):
    return _git(host["repo"], "rev-parse", "HEAD")


def _capture(host, device, text):
    """*text* committed as *device*'s golden: a new capture of what it runs."""
    from modules.nsot.repo import GoldenItem, save_golden
    got = save_golden("Lab", [GoldenItem(device, text, ADDRESSES[device],
                                         platform=PLATFORMS[device])],
                      source="capture", actor="t", baseline=False)
    assert got["ok"], got


def _commit_intent(host, device, doc):
    """*doc* committed as *device*'s intent, in Mercury's own formatting."""
    from modules.nsot import hostvars
    from modules.nsot.repo import save_host_vars
    with open(os.path.join(host["repo"], "host_vars", f"{device}.yml"), "w",
              encoding="utf-8") as fh:
        fh.write(hostvars.to_yaml(doc))
    assert save_host_vars("Lab", [device], actor="t", source="intent-edit")["ok"]


def _parse(text, device):
    """The platform parser's own reading of *text* (the values Keep takes)."""
    from modules.nsot.roundtrip import validate_device
    got = validate_device(text, PLATFORMS[device])
    assert got.get("ok") and not got.get("error"), got.get("error")
    return got["host_vars"]


def _stripped(doc, device):
    """*doc* less what the network's profile gives *device* (the profile's own
    `strip_inherited`), the syslog block whole or absent (`hostvars.syslog_block_problems`): an
    inherited one left empty is absent."""
    from modules.nsot import profile
    from tests.test_committed_before_p1 import DEVICES
    out = profile.strip_inherited(doc, yaml.safe_load(_text("profile.yml")),
                                  PLATFORMS[device], DEVICES[device]["role"])
    block = (out.get("logging") or {}).get("syslog")
    if isinstance(block, dict) and not any(block.values()):
        out["logging"]["syslog"] = {}
    return out


def _kept_doc(answer):
    return yaml.safe_load(answer["yaml"])


def _iface(doc, name):
    return next(i for i in doc["interfaces"] if i["name"] == name)


def _refused(got, status, stage):
    assert got["ok"] is False, {k: got.get(k) for k in ("status", "stage", "error")}
    assert (got["status"], got["stage"]) == (status, stage), got
    return got["error"]


#: The two lines the network's profile gives each device (its `management` section, P1) and
#: each capture lacks (tests/test_committed_before_p1.py's walk: exactly what a deploy sends).
PROFILE_LINES = "ip ssh source-interface Loopback0\nip tftp source-interface Loopback0\n"
#: The line of each capture the profile's two lines are placed after, among its `ip ssh` lines.
SSH_ANCHOR = {"r2": "ip ssh server algorithm mac hmac-sha2-512\n", "s1": "ip ssh version 2\n"}


def _at_intent(host, device):
    """*device*'s capture as a device running its whole intent (its own and its profile's two
    lines), committed as its golden. Returns the capture."""
    anchor = SSH_ANCHOR[device]
    text = _text(f"{device}.cfg")
    assert anchor in text
    text = text.replace(anchor, anchor + PROFILE_LINES, 1)
    _capture(host, device, text)
    return text


# ── the device as it runs, but for the printed form ──────────────────────────

class TestTheDeviceAsItRuns:
    @pytest.mark.parametrize("device", ["r2", "s1"])
    def test_a_deploy_of_the_kept_intent_sends_nothing(self, host, device):
        from modules.nsot import keep
        _at_intent(host, device)
        got = keep.preview("Lab", device)
        assert got["ok"] is True and got["changed"] is True, got.get("error")
        assert got["deploy_sends"] == 0 and got["at_device"] is True, got["diffs"]["deploy_rows"]
        assert got["diffs"]["deploy_rows"] == []

    @pytest.mark.parametrize("device", ["r2", "s1"])
    def test_the_kept_intent_is_the_parses_values_less_what_it_inherits(self, host, device):
        """The device's own values are the parse's, less every value its network's profile
        already gives it (the profile's own strip, `profile.strip_inherited`, on the parse):
        an inherited value written as the device's own would stop a later profile change
        reaching it."""
        from modules.nsot import hostvars, keep
        parsed = _parse(_at_intent(host, device), device)
        expected = _stripped(parsed, device)
        doc = _kept_doc(keep.preview("Lab", device))
        for key, value in expected.items():
            if key == "secrets":
                continue
            assert doc[key] == yaml.safe_load(yaml.safe_dump(value)), key
        assert doc["ntp_servers"] == []
        # References only: each name the kept document holds, never a value.
        assert doc["secret_refs"] == hostvars.named_refs(
            {k: v for k, v in expected.items() if k != "secrets"})
        assert "secrets" not in doc

    def test_a_line_the_profile_gives_and_the_device_lacks_is_still_sent(self, host):
        """r2 as captured lacks its profile's two lines: Keep records the device, which does
        not decline the network's profile, so a deploy still sends them, and the preview says
        the device will not read as at intent rather than look like a true keep."""
        from modules.nsot import keep
        got = keep.preview("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        assert got["at_device"] is False and got["deploy_sends"] == 2
        assert [r["text"] for r in got["diffs"]["deploy_rows"]] == PROFILE_LINES.splitlines()
        assert "does not read as at intent" in got["message"]

    def test_the_preview_writes_nothing(self, host):
        from modules.nsot import keep
        before, status = _head(host), _git(host["repo"], "status", "--porcelain")
        keep.preview("Lab", "r2")
        assert _head(host) == before
        assert _git(host["repo"], "status", "--porcelain") == status

    def test_the_confirm_commits_the_previewed_document_as_the_person(self, host):
        from modules.nsot import keep
        _at_intent(host, "r2")
        shown = keep.preview("Lab", "r2")
        got = keep.commit("Lab", "r2", shown["hash"], shown["base"], ACTOR)
        assert got["ok"] is True and got["changed"] is True, got.get("error")
        assert _git(host["repo"], "show", "HEAD:host_vars/r2.yml") + "\n" == shown["yaml"]
        message = _git(host["repo"], "log", "-1", "--format=%B")
        assert "Source: keep" in message and f"Actor: {ACTOR}" in message, message
        assert "Kept-From: r2@" in message
        assert "Deploy-Sends: 0" in message
        assert _git(host["repo"], "show", "--name-only", "--format=", "HEAD") \
            == "host_vars/r2.yml"

    def test_kept_intent_kept_again_is_nothing_to_keep(self, host):
        from modules.nsot import keep
        shown = keep.preview("Lab", "r2")
        assert keep.commit("Lab", "r2", shown["hash"], shown["base"], ACTOR)["ok"]
        again = keep.preview("Lab", "r2")
        assert again["ok"] is True and again["changed"] is False, again
        assert again["message"].startswith("Nothing to keep")
        # Nothing was rendered, so nothing is claimed about what a deploy would send.
        assert again.get("at_device") is None and again.get("deploy_sends") is None
        assert "intent is unchanged" in again["message"]


# ── what a saved configuration cannot show ───────────────────────────────────

class TestWhatTheCaptureCannotShow:
    def test_committed_no_shutdown_survives_on_an_up_interface(self, host):
        from modules.nsot import keep
        doc = yaml.safe_load(_text("r2.yml"))
        _iface(doc, "GigabitEthernet2")["no_shutdown"] = True
        _commit_intent(host, "r2", doc)
        kept = _kept_doc(keep.preview("Lab", "r2"))
        assert _iface(kept, "GigabitEthernet2")["no_shutdown"] is True
        assert _iface(kept, "GigabitEthernet3")["no_shutdown"] is False

    def test_no_shutdown_yields_to_an_interface_the_device_shows_shut(self, host):
        from modules.nsot import keep
        doc = yaml.safe_load(_text("r2.yml"))
        _iface(doc, "GigabitEthernet3")["no_shutdown"] = True
        _commit_intent(host, "r2", doc)
        capture = _text("r2.cfg").replace(
            " description P2P to s2 Gi0/2 - RIPng\n",
            " description P2P to s2 Gi0/2 - RIPng\n shutdown\n", 1)
        _capture(host, "r2", capture)
        kept = _kept_doc(keep.preview("Lab", "r2"))
        gi3 = _iface(kept, "GigabitEthernet3")
        assert (gi3["shutdown"], gi3["no_shutdown"]) == (True, False)

    def test_committed_secret_references_survive_renamed(self, host, monkeypatch):
        """Committed intent names its own references (not the parser's names): the kept intent
        names them, in the user, the community and the marker the community's host line holds,
        and each value is compared against the reference committed intent names."""
        from modules.nsot import keep
        doc = yaml.safe_load(_text("r2.yml"))
        doc["users"][0]["secret_ref"] = "admin_login"
        doc["snmp"]["communities"][0]["ref"] = "community_main"
        doc["snmp"]["hosts"][0]["options"] = "version 2c __secret__:community_main"
        doc["secret_refs"] = ["admin_login", "community_main"]
        _commit_intent(host, "r2", doc)
        _at_intent(host, "r2")
        held = {"admin_login": SECRETS["user_admin_secret"],
                "community_main": SECRETS["snmp_community_ro"]}
        monkeypatch.setattr("modules.credentials.get_template_secret",
                            lambda key: held.get(key.rsplit(":", 1)[-1]))
        monkeypatch.setattr("modules.nsot.hostvars.hydrate_secrets",
                            lambda hv, h, ln="": {**hv, "secrets": dict(held)})
        got = keep.preview("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        kept = _kept_doc(got)
        assert kept["users"][0]["secret_ref"] == "admin_login"
        assert kept["snmp"]["communities"][0]["ref"] == "community_main"
        assert kept["snmp"]["hosts"][0]["options"] == "version 2c __secret__:community_main"
        assert kept["secret_refs"] == ["admin_login", "community_main"]
        assert "user_admin_secret" not in got["yaml"] and "snmp_community_ro" not in got["yaml"]
        assert got["deploy_sends"] == 0, got["diffs"]["deploy_rows"]

    def test_keys_the_parse_does_not_model_survive(self, host):
        from modules.nsot import keep
        doc = yaml.safe_load(_text("r2.yml"))
        doc["unmodeled_ack"] = {"lines": ["alias exec shr show running-config"]}
        doc["profile_exclude"] = [{"section": "ntp", "reason": "the carrier's clock"}]
        _commit_intent(host, "r2", doc)
        kept = _kept_doc(keep.preview("Lab", "r2"))
        assert kept.get("unmodeled_ack") == doc["unmodeled_ack"]
        assert kept.get("profile_exclude") == doc["profile_exclude"]

    def test_a_modelled_section_the_device_lacks_is_the_devices(self, host):
        """`archive` is a section the parser models; the device holds none, so the kept intent
        holds none (the device's value), where a key the parse does not model is kept."""
        from modules.nsot import keep
        doc = yaml.safe_load(_text("r2.yml"))
        doc["archive"] = {"path": "flash:archive"}
        _commit_intent(host, "r2", doc)
        assert "archive" not in _kept_doc(keep.preview("Lab", "r2"))


# ── secrets: a changed or new one is never kept ──────────────────────────────

class TestAChangedSecretIsRefused:
    def _changed_community(self, host):
        capture = _text("r2.cfg").replace("snmp-server community <redacted:snmp_community> RO",
                                          f"snmp-server community {PLANTED} RO", 1)
        assert PLANTED in capture
        _capture(host, "r2", capture)

    def test_the_preview_is_refused_naming_the_reference(self, host, caplog):
        from modules.nsot import keep
        self._changed_community(host)
        with caplog.at_level(logging.DEBUG):
            got = keep.preview("Lab", "r2")
        error = _refused(got, 409, "secrets")
        assert "snmp_community_ro" in error and "not kept by Keep" in error
        assert got["refs"] == ["snmp_community_ro"]
        assert PLANTED not in json.dumps(got, default=str)
        assert PLANTED not in caplog.text

    def test_the_confirm_is_refused_and_nothing_is_committed(self, host, caplog):
        from modules.nsot import intent_edit, keep
        base = intent_edit.open_doc("Lab", "r2")["base"]
        self._changed_community(host)
        before = _head(host)
        with caplog.at_level(logging.DEBUG):
            got = keep.commit("Lab", "r2", "0" * 16, base, ACTOR)
        _refused(got, 409, "secrets")
        assert _head(host) == before
        assert PLANTED not in json.dumps(got, default=str) and PLANTED not in caplog.text

    def test_a_secret_new_to_intent_is_refused_as_new(self, host):
        from modules.nsot import keep
        capture = _text("r2.cfg").replace(
            "username admin privilege 15 secret 9 <redacted:user_password>\n",
            "username admin privilege 15 secret 9 <redacted:user_password>\n"
            f"username second privilege 1 secret 0 {PLANTED}\n", 1)
        _capture(host, "r2", capture)
        got = keep.preview("Lab", "r2")
        error = _refused(got, 409, "secrets")
        assert "user_second_secret (new" in error
        assert PLANTED not in json.dumps(got, default=str)

    def test_a_reference_with_no_stored_value_is_refused(self, host, monkeypatch):
        from modules.nsot import keep
        monkeypatch.setattr("modules.credentials.get_template_secret",
                            lambda key: None if key.endswith(":snmp_community_ro")
                            else SECRETS.get(key.rsplit(":", 1)[-1]))
        error = _refused(keep.preview("Lab", "r2"), 409, "secrets")
        assert "snmp_community_ro (Mercury holds no value" in error

    def test_only_names_leave_the_comparison(self, host):
        from modules.nsot import keep
        got = keep.secrets_held("Lab", "r2", {"snmp_community_ro": PLANTED,
                                             "user_admin_secret": SECRETS["user_admin_secret"],
                                             "enable_secret": PLANTED},
                                {"snmp_community_ro": "snmp_community_ro",
                                 "user_admin_secret": "user_admin_secret",
                                 "enable_secret": None})
        assert got == [{"ref": "enable_secret", "why": "new"},
                       {"ref": "snmp_community_ro", "why": "differs"}]

    def test_the_value_compared_is_this_devices_on_this_network(self, host, monkeypatch):
        """The stored value is read for the network and the device the keep is for: a value
        held for another device of the network, or for the device's name in another network,
        is not this one's."""
        from modules.credentials import template_secret_key
        from modules.nsot import keep
        held = {template_secret_key("Lab", "r2", "snmp_community_ro"): PLANTED}
        monkeypatch.setattr("modules.credentials.get_template_secret", lambda key: held.get(key))
        names = {"snmp_community_ro": "snmp_community_ro"}
        assert keep.secrets_held("Lab", "r2", {"snmp_community_ro": PLANTED}, names) == []
        for network, device in (("Lab", "s1"), ("Other", "r2")):
            assert keep.secrets_held(network, device, {"snmp_community_ro": PLANTED},
                                     names) == [{"ref": "snmp_community_ro",
                                                 "why": "no stored value"}]


# ── each secret position, pinned ─────────────────────────────────────────────

class TestEachSecretPosition:
    def test_a_shape_with_no_reference_places_nothing(self):
        """A user with no secret, no SNMP section, a community with no reference: no position,
        and nothing read from a key the entry does not hold."""
        from modules.nsot import keep
        assert keep._placed({"users": [{"name": "plain", "privilege": 1}]}) == []
        # A reference whose user has no name, here or in the store, has no user's place.
        assert keep._placed({"users": [{"privilege": 15, "secret_ref": "r_x"}]}) == [
            (("ref", "r_x"), "r_x")]
        assert keep._placed({"snmp": {"communities": [{"access": "RO"}]}}) == []
        assert keep._placed({"snmp": None, "enable_secret_ref": ""}) == []

    def test_a_community_with_no_access_is_read_only(self):
        """IOS's community with no access word is read-only, as the parser reads it."""
        from modules.nsot import keep
        parsed = {"snmp": {"communities": [{"ref": "snmp_community_ro", "access": "RO"}]},
                  "secrets": {"snmp_community_ro": "v"}}
        assert keep.renames({"snmp": {"communities": [{"ref": "comm_a"}]}}, parsed) == {
            "snmp_community_ro": "comm_a"}

    def test_a_read_and_a_write_community_keep_their_references_in_any_order(
            self, host, monkeypatch):
        from modules.nsot import keep
        doc = yaml.safe_load(_text("r2.yml"))
        doc["snmp"]["communities"] = [{"access": "RO", "ref": "comm_read"},
                                      {"access": "RW", "ref": "comm_write"}]
        doc["snmp"]["hosts"][0]["options"] = "version 2c __secret__:comm_read"
        doc["secret_refs"] = ["comm_read", "comm_write", "user_admin_secret"]
        _commit_intent(host, "r2", doc)
        held = {"comm_read": "ReadValue1", "comm_write": "WriteValue2",
                "user_admin_secret": SECRETS["user_admin_secret"]}
        monkeypatch.setattr("modules.credentials.get_template_secret",
                            lambda key: held.get(key.rsplit(":", 1)[-1]))
        _capture(host, "r2", _at_intent(host, "r2")
                 .replace("snmp-server community <redacted:snmp_community> RO\n",
                          "snmp-server community WriteValue2 RW\n"
                          "snmp-server community ReadValue1 RO\n", 1)
                 .replace("version 2c <redacted:snmp_community>", "version 2c ReadValue1", 1))
        got = keep.plan("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        kept = yaml.safe_load(got["text"])
        assert {c["access"]: c["ref"] for c in kept["snmp"]["communities"]} == {
            "RO": "comm_read", "RW": "comm_write"}

    def test_the_first_of_two_committed_communities_of_one_access_is_its_place(
            self, host, monkeypatch):
        """Committed intent holds two read-only communities and the device one: the device's is
        judged against the first, by position."""
        from modules.nsot import keep
        doc = yaml.safe_load(_text("r2.yml"))
        doc["snmp"]["communities"] = [{"access": "RO", "ref": "comm_a"},
                                      {"access": "RO", "ref": "comm_b"}]
        doc["snmp"]["hosts"][0]["options"] = "version 2c __secret__:comm_a"
        doc["secret_refs"] = ["comm_a", "comm_b", "user_admin_secret"]
        _commit_intent(host, "r2", doc)
        held = {"comm_a": SECRETS["snmp_community_ro"], "comm_b": "BetaValue2",
                "user_admin_secret": SECRETS["user_admin_secret"]}
        monkeypatch.setattr("modules.credentials.get_template_secret",
                            lambda key: held.get(key.rsplit(":", 1)[-1]))
        _at_intent(host, "r2")
        got = keep.plan("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        assert [c["ref"] for c in yaml.safe_load(got["text"])["snmp"]["communities"]] == [
            "comm_a"]

    def test_the_enable_secret_keeps_its_committed_reference(self, host, monkeypatch):
        from modules.nsot import keep
        doc = yaml.safe_load(_text("r2.yml"))
        doc["enable_secret_ref"], doc["enable_secret_keyword"] = "enable_main", "secret"
        doc["secret_refs"] = ["enable_main", "snmp_community_ro", "user_admin_secret"]
        _commit_intent(host, "r2", doc)
        held = {**SECRETS, "enable_main": "9 EnableValue1"}
        monkeypatch.setattr("modules.credentials.get_template_secret",
                            lambda key: held.get(key.rsplit(":", 1)[-1]))
        anchor = "username admin privilege 15"
        _capture(host, "r2", _at_intent(host, "r2").replace(
            anchor, "enable secret 9 EnableValue1\n" + anchor, 1))
        got = keep.plan("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        kept = yaml.safe_load(got["text"])
        assert kept["enable_secret_ref"] == "enable_main"
        assert "enable_main" in kept["secret_refs"] and "enable_secret" not in kept["secret_refs"]

    def test_a_read_only_accounts_user_is_placed_by_the_stores_name(self, host, monkeypatch):
        """Committed intent names Mercury's read-only account by its reference alone (its name
        is the credential store's): the device's user of that name is its place, judged
        against the store's value, and its committed form is kept."""
        from modules.nsot import keep
        ref = "read-account:profile:ops"
        doc = yaml.safe_load(_text("r2.yml"))
        doc["users"].append({"privilege": 15, "secret_ref": ref})
        doc["secret_refs"] = sorted(doc["secret_refs"] + [ref])
        _commit_intent(host, "r2", doc)
        monkeypatch.setattr("modules.credentials.read_account_login", lambda profile: {
            "ok": profile == "ops", "username": "reader", "password": "9 ReaderValue1",
            "error": ""})
        anchor = "username admin privilege 15"
        _capture(host, "r2", _at_intent(host, "r2").replace(
            anchor, "username reader privilege 15 secret 9 ReaderValue1\n" + anchor, 1))
        got = keep.plan("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        users = yaml.safe_load(got["text"])["users"]
        assert {"privilege": 15, "secret_ref": ref} in users
        assert "user_reader_secret" not in got["text"]

    HTTP = "ip http client password 0 {}\n"

    def _unmodelled(self, host, monkeypatch, line_in_intent: bool):
        """r2's capture with an unmodelled line holding a secret (the parser references it by a
        name derived from its position); committed intent with that line, or naming its
        reference only in `secret_refs`."""
        capture = _at_intent(host, "r2").replace("\nend", "\n" + self.HTTP.format(
            "HttpValue1") + "end", 1)
        parsed = _parse(capture, "r2")
        ref = next(r for r in parsed["secrets"] if r.startswith("unmodeled_"))
        doc = yaml.safe_load(_text("r2.yml"))
        if line_in_intent:
            doc["unmodeled"] = [{"children": [], "line":
                                 f"ip http client password 0 __secret__:{ref}"}]
        else:
            doc["secret_refs"] = sorted(doc["secret_refs"] + [ref])
        _commit_intent(host, "r2", doc)
        held = {**SECRETS, ref: "HttpValue1"}
        monkeypatch.setattr("modules.credentials.get_template_secret",
                            lambda key: held.get(key.rsplit(":", 1)[-1]))
        _capture(host, "r2", capture)
        return ref

    def test_an_unmodelled_lines_secret_is_judged_at_its_own_reference(self, host,
                                                                       monkeypatch):
        from modules.nsot import keep
        ref = self._unmodelled(host, monkeypatch, line_in_intent=True)
        got = keep.plan("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        assert f"__secret__:{ref}" in got["text"] and "HttpValue1" not in got["text"]

    def test_a_reference_named_only_in_the_list_is_no_place(self, host, monkeypatch):
        """`secret_refs` lists names, not places: a reference committed intent lists and holds
        nowhere is new where the device holds it."""
        from modules.nsot import keep
        ref = self._unmodelled(host, monkeypatch, line_in_intent=False)
        error = _refused(keep.plan("Lab", "r2"), 409, "secrets")
        assert f"{ref} (new" in error


# ── the clear checks, pinned ─────────────────────────────────────────────────

class TestTheClearChecks:
    def test_a_value_is_found_only_as_a_whole_token(self):
        """A capture's value standing inside a longer word of the kept text is not that value;
        standing alone it is."""
        from modules.nsot import keep
        capture = "snmp-server community Pl4ntedToken RO\n"
        assert keep.values_in_clear(capture, "description XPl4ntedToken\n") == []
        assert keep.values_in_clear(capture, "description Pl4ntedTokenY\n") == []
        assert keep.values_in_clear(capture, "description 9Pl4ntedToken\n") == []
        assert keep.values_in_clear(capture, "description xPl4ntedToken\n") == []
        assert keep.values_in_clear(capture, "description Pl4ntedTokeny\n") == []
        # A token goes on through an underscore (the leak check's own token, `hostvars._locate`).
        assert keep.values_in_clear(capture, "description Pl4ntedToken_two\n") == []
        assert keep.values_in_clear(capture, "- 'Pl4ntedToken'\n") == [
            "snmp-server community <redacted:snmp_community> RO (its value on line 1 of the "
            "intent, in field '(list item)')"]

    def test_a_value_shorter_than_the_leak_check_s_floor_is_not_looked_for(self):
        """C4530: r3's and r4's 6-character SNMP community stood as a word in an interface's
        description, so Keep refused both devices, naming only the SNMP lines. The leak check
        looks for no value shorter than its floor (`hostvars.MIN_CHECKABLE_SECRET`): a short
        value is ordinary text as often as a secret, and its own line is the configuration
        check's. Keep's check takes the same floor; a value at it is still found, and named
        with the line and field it stands in."""
        from modules.nsot import keep
        from modules.nsot.hostvars import MIN_CHECKABLE_SECRET
        assert MIN_CHECKABLE_SECRET == 8
        text = "interfaces:\n- name: GigabitEthernet2\n  description: Rack424 uplink Rack4242\n"
        assert keep.values_in_clear("snmp-server community Rack424 RO\n", text) == []
        assert keep.values_in_clear("snmp-server community Rack4242 RO\n", text) == [
            "snmp-server community <redacted:snmp_community> RO (its value on line 3 of the "
            "intent, in field 'description')"]
        # A short value passed over is not the line's end: its other values are still looked for.
        got = keep.values_in_clear(
            "snmp-server user u g v3 auth sha Rack424 priv aes 128 Rack4242\n", text)
        assert len(got) == 1 and "Rack42" not in got[0], got
        assert got[0].endswith("(its value on line 3 of the intent, in field 'description')"), got

    def test_each_line_found_is_named_by_its_number_and_labels(self):
        from modules.nsot import keep
        text = ("hostname: r2\n- tacacs-server key Aa1 key-string Bb2\n"
                "- '$9$abcdefgh$abcdefghijklmnop'\n")
        # The key runs to the line's end (C2085), `key-string Bb2` inside it: one value,
        # named once (C2099).
        assert keep.lines_in_clear(text) == ["line 2 (shared_key)",
                                             "line 3 (a password hash)"]
        assert keep.lines_in_clear("") == []


# ── the confirm is bound to the preview ──────────────────────────────────────

class TestTheConfirmIsBound:
    def test_intent_moved_since_the_preview_is_refused(self, host):
        from modules.nsot import keep
        shown = keep.preview("Lab", "r2")
        doc = yaml.safe_load(_text("r2.yml"))
        _iface(doc, "GigabitEthernet3")["description"] = "moved by someone else"
        _commit_intent(host, "r2", doc)
        theirs = _head(host)
        got = keep.commit("Lab", "r2", shown["hash"], shown["base"], ACTOR)
        _refused(got, 409, "moved")
        assert _head(host) == theirs

    def test_a_golden_moved_since_the_preview_is_refused_naming_both_hashes(self, host):
        from modules.nsot import keep
        shown = keep.preview("Lab", "r2")
        _capture(host, "r2", _text("r2.cfg").replace(
            "description P2P to s2 Gi0/2 - RIPng", "description P2P to s2, recabled", 1))
        before = _head(host)
        got = keep.commit("Lab", "r2", shown["hash"], shown["base"], ACTOR)
        error = _refused(got, 409, "moved")
        assert shown["hash"] in error and got["hash"] in error and got["hash"] != shown["hash"]
        assert _head(host) == before

    def test_a_device_with_only_the_bootstrap_is_pointed_at_seed(self, host):
        from modules.nsot import keep
        _commit_intent(host, "r2", {"bootstrap": {"source": "static"}, "hostname": "r2",
                                    "logging": {}, "secret_refs": [], "unmodeled": []})
        error = _refused(keep.preview("Lab", "r2"), 409, "intent")
        assert "Start intent from saved config" in error and "bootstrap" in error

    def test_a_device_with_no_intent_is_pointed_at_seed(self, host):
        from modules.nsot import keep
        _git(host["repo"], "rm", "-q", "host_vars/s1.yml")
        _git(host["repo"], "-c", "user.name=t", "-c", "user.email=t@example.invalid",
             "commit", "-q", "-m", "s1 has no intent")
        assert _git(host["repo"], "ls-tree", "HEAD", "host_vars/s1.yml") == ""
        error = _refused(keep.preview("Lab", "s1"), 409, "intent")
        assert "Start intent from saved config" in error and "no committed intent" in error

    def test_intent_that_cannot_be_opened_says_why(self, host, monkeypatch):
        """A failure to open committed intent is worded from the failure, never as "no
        committed intent"."""
        from modules.nsot import intent_edit, keep
        monkeypatch.setattr(intent_edit, "open_doc", lambda ln, h: {
            "status": 500, "ok": False, "error": "the repository could not be read"})
        error = _refused(keep.preview("Lab", "r2"), 409, "intent")
        assert "the repository could not be read" in error
        assert "no committed intent" not in error and "Seed" not in error

    def test_hand_formatted_intent_is_refused_before_its_layout_is_lost(self, host):
        from modules.nsot import keep
        with open(os.path.join(host["repo"], "host_vars", "r2.yml"), "w",
                  encoding="utf-8") as fh:
            fh.write(_text("r2_hand_formatted.yml"))
        from modules.nsot.repo import save_host_vars
        assert save_host_vars("Lab", ["r2"], actor="t", source="intent-edit")["ok"]
        _refused(keep.preview("Lab", "r2"), 409, "format")


# ── addresses, both families ─────────────────────────────────────────────────

class TestAddresses:
    def test_an_interfaces_ipv4_and_ipv6_addresses_are_both_kept(self, host):
        from modules.nsot import keep
        capture = (_at_intent(host, "r2")
                   .replace(" ip address 10.255.3.12 255.255.255.0\n",
                            " ip address 10.255.3.99 255.255.255.0\n", 1)
                   .replace(" ipv6 address 2001:DB8:3::12/64\n",
                            " ipv6 address 2001:DB8:3::99/64\n", 1))
        _capture(host, "r2", capture)
        got = keep.preview("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        gi2 = _iface(_kept_doc(got), "GigabitEthernet2")
        assert gi2["ipv4"] == "10.255.3.99 255.255.255.0"
        assert gi2["ipv6"] == ["2001:DB8:3::99/64"]
        edit = [r["text"] for r in got["diffs"]["edit_rows"]]
        assert any("10.255.3.99" in t for t in edit) and any("2001:DB8:3::99" in t
                                                              for t in edit), edit
        assert got["deploy_sends"] == 0, got["diffs"]["deploy_rows"]


# ── a value in clear never reaches intent (C2075's shapes) ───────────────────

#: Each shape of a secret the parser once left in clear in intent (C2075), planted in r2's
#: capture as one line beside a real one: ``(name, anchor, the anchor with the planted line,
#: the label of the reference the parser now makes for it)``.
IN_CLEAR = [
    ("a terminal line's password", "line vty 0 4\n", f"line vty 0 4\n password 0 {PLANTED}\n",
     "line_password"),
    ("an interface's OSPF key", " description P2P to s2 Gi0/2 - RIPng\n",
     f" description P2P to s2 Gi0/2 - RIPng\n ip ospf authentication-key {PLANTED}\n",
     "ospf_key"),
    ("a BGP neighbor's password", "\nend",
     f"\nrouter bgp 65001\n neighbor 192.0.2.1 remote-as 65002\n"
     f" neighbor 192.0.2.1 password 0 {PLANTED}\nend", "neighbor_password"),
    ("a community with an access list", "snmp-server community <redacted:snmp_community> RO\n",
     "snmp-server community <redacted:snmp_community> RO\n"
     f"snmp-server community {PLANTED} RO 10\n", "snmp_community"),
    ("a host's own community", "snmp-server host 10.255.1.10 version 2c",
     f"snmp-server host 10.255.1.11 version 2c {PLANTED}\n"
     "snmp-server host 10.255.1.10 version 2c", "snmp_community"),
    # IPv6 beside IPv4: the same two shapes on an IPv6 neighbor and an IPv6 SNMP host.
    ("an IPv6 BGP neighbor's password", "\nend",
     f"\nrouter bgp 65001\n neighbor 2001:DB8:9::1 remote-as 65002\n"
     f" neighbor 2001:DB8:9::1 password 0 {PLANTED}\nend", "neighbor_password"),
    ("an IPv6 host's own community", "snmp-server host 10.255.1.10 version 2c",
     f"snmp-server host 2001:DB8:9::10 version 2c {PLANTED}\n"
     "snmp-server host 10.255.1.10 version 2c", "snmp_community"),
]


class TestAValueInClearIsRefused:
    @pytest.mark.parametrize("name, anchor, planted, label", IN_CLEAR,
                             ids=[c[0] for c in IN_CLEAR])
    def test_a_capture_holding_one_is_refused_naming_the_line_masked(
            self, host, caplog, name, anchor, planted, label):
        """Since C2075 the parser makes each a reference (``modelled_<label>_<digest>``), so
        intent never holds it in clear: Keep refuses it as a secret committed intent names no
        reference for, naming the reference, never the value, and writes nothing."""
        from modules.nsot import keep
        capture = _at_intent(host, "r2")
        assert anchor in capture
        _capture(host, "r2", capture.replace(anchor, planted, 1))
        before = _head(host)
        with caplog.at_level(logging.DEBUG):
            got = keep.preview("Lab", "r2")
        error = _refused(got, 409, "secrets")
        assert re.search(rf"modelled_{label}_[0-9a-f]{{10}} \(new: committed intent names no "
                         r"reference in its place\)", error), error
        assert "Nothing was written" in error, error
        assert PLANTED not in json.dumps(got, default=str) and PLANTED not in caplog.text
        assert _head(host) == before

    def test_a_kept_key_holding_one_is_refused_by_the_line_test(self, host, caplog):
        """A value in clear in what committed intent gives the kept document (here Mercury's
        own `unmodeled_ack`, which the editor's check lets through: it refuses only a value it
        holds) is refused at the preview by the configuration check's own per-line test. Such
        intent was committed before the check refused it (C2075's history), so it is written
        by git here: Mercury's commit refuses it today."""
        from modules.nsot import hostvars, keep
        doc = yaml.safe_load(_text("r2.yml"))
        doc["unmodeled_ack"] = {"lines": [f"neighbor 192.0.2.1 password 0 {PLANTED}"]}
        with open(os.path.join(host["repo"], "host_vars", "r2.yml"), "w",
                  encoding="utf-8") as fh:
            fh.write(hostvars.to_yaml(doc))
        _git(host["repo"], "add", "host_vars/r2.yml")
        _git(host["repo"], "-c", "user.name=t", "-c", "user.email=t@example.invalid",
             "commit", "-q", "--no-verify", "-m", "intent committed before the check")
        assert PLANTED in _git(host["repo"], "show", "HEAD:host_vars/r2.yml")
        _at_intent(host, "r2")
        with caplog.at_level(logging.DEBUG):
            got = keep.preview("Lab", "r2")
        error = _refused(got, 409, "clear")
        assert "neighbor_password" in error
        assert PLANTED not in json.dumps(got, default=str) and PLANTED not in caplog.text


# ── one reference, one position ──────────────────────────────────────────────

class TestOneReferenceOnePosition:
    def test_two_communities_of_one_access_are_refused(self, host):
        """The parser names every RO community `snmp_community_ro` and keeps the last value, so a
        changed first community would pass on the second's value: refused, naming the
        reference."""
        from modules.nsot import keep
        line = "snmp-server community <redacted:snmp_community> RO\n"
        _capture(host, "r2", _at_intent(host, "r2").replace(
            line, f"snmp-server community {PLANTED} RO\n" + line, 1))
        got = keep.preview("Lab", "r2")
        error = _refused(got, 409, "secrets")
        assert "snmp_community_ro" in error and "more than one place" in error
        assert PLANTED not in json.dumps(got, default=str)

    def test_a_reordered_pair_is_refused_whatever_the_order(self, host, monkeypatch):
        from modules.nsot import keep
        doc = yaml.safe_load(_text("r2.yml"))
        doc["snmp"]["communities"] = [{"access": "RO", "ref": "comm_a"},
                                      {"access": "RO", "ref": "comm_b"}]
        doc["snmp"]["hosts"][0]["options"] = "version 2c __secret__:comm_a"
        doc["secret_refs"] = ["comm_a", "comm_b", "user_admin_secret"]
        _commit_intent(host, "r2", doc)
        held = {"comm_a": "AlphaValue1", "comm_b": "BetaValue2",
                "user_admin_secret": SECRETS["user_admin_secret"]}
        monkeypatch.setattr("modules.credentials.get_template_secret",
                            lambda key: held.get(key.rsplit(":", 1)[-1]))
        line = "snmp-server community <redacted:snmp_community> RO\n"
        _capture(host, "r2", _at_intent(host, "r2").replace(
            line, "snmp-server community BetaValue2 RO\nsnmp-server community AlphaValue1 RO\n",
            1))
        error = _refused(keep.preview("Lab", "r2"), 409, "secrets")
        assert "more than one place" in error


# ── what the device inherits stays inherited ─────────────────────────────────

class TestInheritedValuesStayInherited:
    def test_intent_holding_the_skeleton_keeps_it_and_the_profile_gives_the_values(self, host):
        """Committed intent as an extraction writes it, every value the profile gives left
        out (`profile.strip_inherited`): the kept intent leaves them out too, its inherited
        community is not "new", and a deploy sends nothing."""
        from modules.nsot import keep
        stripped = _stripped(yaml.safe_load(_text("r2.yml")), "r2")
        assert stripped["ntp_servers"] == [] and stripped["snmp"]["communities"] == []
        _commit_intent(host, "r2", stripped)
        _at_intent(host, "r2")
        got = keep.preview("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        kept = _kept_doc(got)
        assert kept["ntp_servers"] == [] and kept["snmp"]["communities"] == []
        assert kept["snmp"]["hosts"] == [] and kept["logging"]["syslog"] == stripped[
            "logging"]["syslog"]
        assert got["deploy_sends"] == 0, got["diffs"]["deploy_rows"]

    SUPERSETS = [
        # A second SNMP host beside the profile's: the profile's merge takes a device's list
        # whole (`profile._overlay`), so the device keeps both or loses the network's.
        ("snmp hosts", "snmp-server host 10.255.1.10 version 2c",
         "snmp-server host 10.255.1.11 version 2c <redacted:snmp_community> \n"
         "snmp-server host 10.255.1.10 version 2c",
         lambda d: [h["address"] for h in d["snmp"]["hosts"]],
         ["10.255.1.10", "10.255.1.11"]),
        # A third telemetry subscription beside the profile's two.
        ("telemetry", "netconf-yang\n",
         "telemetry ietf subscription 103\n encoding encode-kvgpb\n"
         " filter xpath /memory-ios-xe-oper:memory-statistics/memory-statistic\n"
         " stream yang-push\n update-policy periodic 1000\n"
         " receiver ip address 10.255.1.10 57000 protocol grpc-tcp\nnetconf-yang\n",
         lambda d: sorted(str(t["subscription"]) for t in d["telemetry"]),
         ["101", "102", "103"]),
    ]

    def test_a_value_a_layer_overrides_stays_the_devices_own(self, host):
        """The network layer gives another NTP server than the profile, and the device runs the
        profile's: stripped as the profile's it would inherit the layer's instead, so it stays
        the device's own (the kept intent with what it inherits is what the device runs)."""
        from modules.nsot import keep, profile
        from modules.nsot import repo as R
        os.makedirs(os.path.join(host["repo"], "layers"), exist_ok=True)
        with open(os.path.join(host["repo"], "layers", "network.yml"), "w",
                  encoding="utf-8") as fh:
            fh.write(yaml.safe_dump({"ntp_servers": ["10.255.1.99"]}))
        assert R._commit_paths("Lab", ["layers/network.yml"], "layer: the network's",
                               ["Actor: t"], "layer")["ok"]
        _at_intent(host, "r2")
        got = keep.preview("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        kept = _kept_doc(got)
        assert kept["ntp_servers"] == ["10.255.1.10"]
        assert profile.effective_for(host["repo"], "Lab", "r2", kept, "cisco_iosxe")[
            "ntp_servers"] == ["10.255.1.10"]
        # The preview says so: a whole key made the device's own.
        assert any(k.startswith("ntp_servers kept as the device's own") for k in got["kept"]), \
            got["kept"]

    @pytest.mark.parametrize("name, anchor, planted, read, runs", SUPERSETS,
                             ids=[s[0] for s in SUPERSETS])
    def test_a_device_holding_more_than_a_profile_list_keeps_what_it_runs(
            self, host, name, anchor, planted, read, runs):
        """A device holding the profile's entries and one of its own: the kept intent, with what
        it inherits, is what the device runs, and a deploy sends nothing."""
        from modules.nsot import keep, profile
        capture = _at_intent(host, "r2")
        assert anchor in capture
        _capture(host, "r2", capture.replace(anchor, planted, 1))
        got = keep.preview("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        effective = profile.effective_for(host["repo"], "Lab", "r2", _kept_doc(got),
                                          "cisco_iosxe")
        assert sorted(read(effective)) == runs
        assert got["deploy_sends"] == 0 and got["at_device"] is True, got["diffs"]["deploy_rows"]


# ── VLANs a running configuration does not show ──────────────────────────────

class TestVlans:
    VLAN_30 = "vlan 30\n name IPV6\n"

    def test_a_vtp_server_keeps_its_committed_vlans(self, host):
        """On a VTP server or client a switch keeps its VLANs in vlan.dat, not the running
        configuration: the capture's absence of one is not the device's value."""
        from modules.nsot import keep
        capture = _at_intent(host, "s1")
        assert "vtp mode transparent\n" in capture and self.VLAN_30 in capture
        _capture(host, "s1", capture.replace("vtp mode transparent\n", "", 1)
                 .replace(self.VLAN_30, "", 1))
        got = keep.preview("Lab", "s1")
        assert got["ok"] is True, got.get("error")
        assert "30" in [str(v["id"]) for v in _kept_doc(got)["vlans"]]
        assert any("vlan.dat" in k for k in got["kept"]), got["kept"]

    def test_the_captures_measured_vtp_mode_is_read(self, host):
        """The mode the capture's header measured (`! VTP: VTP Operating Mode`, the one reading
        of it, `differs.vtp_mode`) decides, where the configuration prints no `vtp mode`."""
        from modules.nsot import keep
        capture = _at_intent(host, "s1").replace("vtp mode transparent\n", "", 1).replace(
            self.VLAN_30, "", 1)
        _capture(host, "s1", "! VTP: VTP Operating Mode : Transparent\n" + capture)
        got = keep.preview("Lab", "s1")
        assert got["ok"] is True, got.get("error")
        assert "30" not in [str(v["id"]) for v in _kept_doc(got)["vlans"]]

    def test_a_transparent_switch_takes_the_devices_vlans(self, host):
        from modules.nsot import keep
        _capture(host, "s1", _at_intent(host, "s1").replace(self.VLAN_30, "", 1))
        got = keep.preview("Lab", "s1")
        assert got["ok"] is True, got.get("error")
        assert "30" not in [str(v["id"]) for v in _kept_doc(got)["vlans"]]


# ── the confirm binds what a deploy would send ───────────────────────────────

class TestTheDeployRowsAreBound:
    def test_the_hash_binds_the_text_the_golden_commit_the_base_and_the_rows(self, host):
        """The golden is bound by its commit, never by a hash over its text (which holds its
        secrets, C2109's class)."""
        import hashlib

        from modules.nsot import keep
        _at_intent(host, "r2")
        got = keep.preview("Lab", "r2")
        golden = _git(host["repo"], "log", "-1", "--format=%H", "--", "golden/r2.cfg")
        base = _git(host["repo"], "rev-parse", "HEAD:host_vars/r2.yml")
        rows = "\n".join(r["text"] for r in got["diffs"]["deploy_rows"])
        edit = "\n".join(r["text"] for r in got["diffs"]["edit_rows"])
        h = hashlib.sha256()
        for part in (got["yaml"], golden, base, rows, edit):
            h.update(part.encode("utf-8"))
            h.update(b"\0")
        assert golden and got["hash"] == h.hexdigest()[:16]

    def test_what_the_edit_changes_moving_is_refused_naming_it(self, host):
        """The edit's own diff is bound too: intent committed since the preview moves what the
        edit changes, and the confirm names that, from the parts the preview bound."""
        from modules.nsot import keep
        _at_intent(host, "r2")
        shown = keep.preview("Lab", "r2")
        doc = yaml.safe_load(_text("r2.yml"))
        _iface(doc, "GigabitEthernet3")["description"] = "moved by someone else"
        _commit_intent(host, "r2", doc)
        got = keep.commit("Lab", "r2", shown["hash"], shown["base"], ACTOR,
                          bound=shown["bound"])
        error = _refused(got, 409, "moved")
        assert "what the edit changes" in error, error

    @pytest.mark.parametrize("bound", ["edit", ["edit"], 7])
    def test_bound_parts_that_are_no_mapping_are_refused_by_type(self, host, bound):
        from modules.nsot import keep
        _at_intent(host, "r2")
        shown = keep.preview("Lab", "r2")
        got = keep.commit("Lab", "r2", "0" * 16, shown["base"], ACTOR, bound=bound)
        error = _refused(got, 400, "bound")
        assert type(bound).__name__ in error and repr(bound) not in error

    def test_a_bound_value_is_shown_short(self, host):
        """The confirm's parts are the client's: each is shown cut to a short string."""
        from modules.nsot import keep
        _at_intent(host, "r2")
        shown = keep.preview("Lab", "r2")
        long = "x" * 40
        got = keep.commit("Lab", "r2", "0" * 16, shown["base"], ACTOR,
                          bound={**shown["bound"], "edit": long})
        error = _refused(got, 409, "moved")
        assert "x" * 12 in error and "x" * 13 not in error

    def test_a_device_departing_in_lines_a_deploy_keeps_is_not_at_intent(self, host,
                                                                         monkeypatch):
        """Nothing to send is not at intent while the device holds lines the kept intent does
        not, which a merge-only deploy leaves in place (the editor's `departs`)."""
        from modules.nsot import intent_edit, keep
        real = intent_edit.preview

        def departing(*a, **k):
            got = real(*a, **k)
            got["diffs"] = dict(got["diffs"], departs=1, departs_rows=[
                {"kind": "keep", "text": "ip domain lookup", "section": "(global)"}])
            return got
        _at_intent(host, "r2")
        monkeypatch.setattr(intent_edit, "preview", departing)
        got = keep.preview("Lab", "r2")
        assert got["deploy_sends"] == 0 and got["at_device"] is False
        assert "1 line(s) this intent does not" in got["message"], got["message"]

    def test_a_profile_change_since_the_preview_is_refused(self, host):
        """The kept document is unchanged, but what a deploy of it sends moved (a trap the
        network's profile now asks for): the confirm is refused."""
        from modules.nsot import keep
        from modules.nsot import repo as R
        _at_intent(host, "r2")
        shown = keep.preview("Lab", "r2")
        assert shown["deploy_sends"] == 0
        doc = yaml.safe_load(_text("profile.yml"))
        doc["sections"]["snmp"]["data"]["snmp"]["settings"].append("enable traps config")
        with open(os.path.join(host["repo"], "profiles", "monitoring.yml"), "w",
                  encoding="utf-8") as fh:
            fh.write(yaml.safe_dump(doc, sort_keys=False))
        assert R._commit_paths("Lab", ["profiles/monitoring.yml"], "profile: a trap",
                               ["Actor: t"], "profile")["ok"]
        assert keep.preview("Lab", "r2")["yaml"] == shown["yaml"]
        before = _head(host)
        got = keep.commit("Lab", "r2", shown["hash"], shown["base"], ACTOR)
        _refused(got, 409, "moved")
        assert _head(host) == before

    def test_a_kept_key_a_deploy_renders_is_named(self, host):
        """A key the parse does not model and the device's template reads is kept, and when a
        deploy of the kept intent would send what it renders, the preview names the key."""
        from modules.nsot import keep
        from modules.nsot import repo as R
        rel = os.path.join("templates", "cisco_iosxe", "base.j2")
        path = os.path.join(host["repo"], rel)
        with open(path, encoding="utf-8") as fh:
            template = fh.read()
        tail = "{{- c.unmodeled_block(vars) }}\nend"
        assert tail in template
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(template.replace(tail, "{%- if vars.kept_line is defined %}\n"
                                      "{{ vars.kept_line }}\n{%- endif %}\n" + tail, 1))
        assert R.save_templates("Lab", ["cisco_iosxe/base.j2"], actor="t",
                                message="a kept line")["ok"]
        doc = yaml.safe_load(_text("r2.yml"))
        doc["kept_line"] = "ip domain lookup source-interface Loopback0"
        _commit_intent(host, "r2", doc)
        _at_intent(host, "r2")
        got = keep.preview("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        assert _kept_doc(got)["kept_line"] == doc["kept_line"]
        assert got["deploy_sends"] >= 1
        assert "kept_line" in got["message"], got["message"]


# ── a reference a line cannot hold, and the hold's refusals ──────────────────

class TestRefusalsAreReadable:
    def test_a_reference_a_marker_cannot_hold_is_refused(self, host, monkeypatch):
        from modules.nsot import keep
        doc = yaml.safe_load(_text("r2.yml"))
        doc["snmp"]["communities"][0]["ref"] = "community:main"
        doc["snmp"]["hosts"][0]["options"] = "version 2c <redacted:snmp_community>"
        doc["secret_refs"] = ["community:main", "user_admin_secret"]
        _commit_intent(host, "r2", doc)
        held = {"community:main": SECRETS["snmp_community_ro"],
                "user_admin_secret": SECRETS["user_admin_secret"]}
        monkeypatch.setattr("modules.credentials.get_template_secret",
                            lambda key: held.get(key.split(":", 2)[-1]))
        _at_intent(host, "r2")
        error = _refused(keep.preview("Lab", "r2"), 409, "reference")
        assert "community:main" in error

    def test_a_hold_that_cannot_be_read_is_a_refusal(self, host, monkeypatch):
        from modules.nsot import device_ops, keep

        def unreadable(*_a, **_k):
            raise device_ops.HoldsUnreadable("/holds", PermissionError(13, "Permission denied"))
        monkeypatch.setattr(device_ops, "acquire", unreadable)
        shown = keep.preview("Lab", "r2")
        error = _refused(keep.commit("Lab", "r2", shown["hash"], shown["base"], ACTOR),
                         409, "busy")
        assert "could not be read" in error

    def test_an_observe_only_device_is_a_management_refusal(self, host, monkeypatch):
        from modules.nsot import keep
        monkeypatch.setattr("modules.inventory.management.hold_refusal",
                            lambda *_a: "r2 is observe-only: mercury_manage is false")
        shown = keep.preview("Lab", "r2")
        error = _refused(keep.commit("Lab", "r2", shown["hash"], shown["base"], ACTOR),
                         409, "management")
        assert "observe-only" in error
