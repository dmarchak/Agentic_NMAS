"""C157: the credential store gets the settings file's C20 fixes.

The store holds the only copy of every device credential. It had all three
properties that erased the settings file on 2026-09-23, fixed there and never
here: an unreadable read returned EMPTY and the next save wrote it back; the
lock was one process's `threading.Lock` while host CLIs write the same file;
and every save shared one temp name. The settings erasure was survivable only
because settings are reconstructible; credentials are not.
"""

import json
import logging
import multiprocessing
import os
import stat

import pytest


@pytest.fixture
def store(tmp_path, monkeypatch):
    from modules import credentials
    path = tmp_path / "credential_profiles.json"
    monkeypatch.setattr(credentials, "_FILE", str(path))
    return credentials, path


def _writer(prefix, n):
    from modules import credentials
    for i in range(n):
        credentials.set_device_override(f"{prefix}.{i}", "admin", f"Pw{prefix}{i}xyz", "")


def test_two_processes_writing_at_once_lose_nothing(store):
    """C20's lost update, across PROCESSES: each writes its own keys at the
    same time; every key must survive, and the file must still parse."""
    credentials, path = store
    ctx = multiprocessing.get_context("fork")
    n = 60
    procs = [ctx.Process(target=_writer, args=(p, n)) for p in ("10.1", "10.2")]
    for p in procs:
        p.start()
    for p in procs:
        p.join(60)
        assert p.exitcode == 0, p.exitcode
    data = json.loads(path.read_text())
    assert len(data["device_overrides"]) == 2 * n, len(data["device_overrides"])


def test_a_fresh_install_with_no_store_saves_its_first_profile_and_override(store):
    """No file yet (a new installation): the first profile and the first device credential
    are saved and read back (C1265's sample: 2 of `_load`'s mutants survived, its empty answer
    losing a key, and every writer indexes both keys directly)."""
    credentials, path = store
    assert not path.exists()
    assert credentials.list_profiles() == []
    assert credentials.has_device_override("192.0.2.31") is False
    assert credentials.save_profile("first", "admin", "Pw1first1")["ok"] is True
    assert credentials.set_device_override("192.0.2.31", "admin", "Pw2first2", "")["ok"]
    assert [p["name"] for p in credentials.list_profiles()] == ["first"]
    assert credentials.has_device_override("192.0.2.31") is True


@pytest.mark.parametrize("held", [{"profiles": {}}, {"device_overrides": {}}, {}])
def test_a_store_missing_a_section_still_takes_both_writes(store, held):
    """A readable store lacking one section (written by an older version, or by hand) is read
    with the missing section empty, never refused or broken (C1265's sample: 10 of `_load`'s
    mutants on its two `setdefault`s survived)."""
    credentials, path = store
    path.write_text(json.dumps(held))
    assert credentials.list_profiles() == []
    assert credentials.has_device_override("192.0.2.32") is False
    credentials.save_profile("p", "admin", "Pw3part3")
    credentials.set_device_override("192.0.2.32", "admin", "Pw4part4", "")
    data = json.loads(path.read_text())
    assert set(data["profiles"]) == {"p"} and set(data["device_overrides"]) == {"192.0.2.32"}


def test_an_unreadable_store_refuses_every_write_and_keeps_the_file(store):
    credentials, path = store
    path.write_text('{"profiles": {"default": {"username": "a"')   # a fragment
    before = path.read_bytes()
    with pytest.raises(credentials.CredentialStoreUnreadable):
        credentials.set_device_override("10.9.9.9", "admin", "Pw9secret9", "")
    assert path.read_bytes() == before, "the store was overwritten"
    kept = [p for p in path.parent.iterdir() if ".corrupt-" in p.name]
    assert kept and stat.S_IMODE(kept[0].stat().st_mode) == 0o600, kept
    # A READ survives on empty (the settings reader's rule) and writes nothing.
    assert credentials.has_device_override("10.9.9.9") is False
    assert path.read_bytes() == before


def test_an_unreadable_store_says_what_was_wrong_on_both_paths(store, caplog):
    """Lab 7 (b), the second sample: the log is where an unreadable store's cause is kept (the
    write path's refusal names only its kind), so both the write path's preservation and the
    read path's "reading as empty" name the error the file gave."""
    credentials, path = store
    path.write_text('{"profiles": {"default": {"username": "a"')   # a fragment
    with caplog.at_level(logging.ERROR):
        with pytest.raises(credentials.CredentialStoreUnreadable):
            credentials.set_device_override("192.0.2.98", "admin", "Pw9secret8", "")
        credentials.has_device_override("192.0.2.98")
    said = [r.getMessage() for r in caplog.records]
    assert any("unreadable store (JSONDecodeError" in m and "preserved as" in m
               for m in said), said
    assert any(m.startswith("credentials: unreadable store (JSONDecodeError")
               and "reading as empty" in m for m in said), said


def test_a_store_holding_no_template_secret_answers_empty_for_any(store):
    """Lab 7 (b), the second sample: a store no template secret was ever written to (a
    fresh one, or one with only profiles and overrides) has no `template_secrets` section;
    asking it for any secret answers "", never an error."""
    credentials, path = store
    assert credentials.get_template_secret("lab:r1:snmp_community") == ""
    credentials.set_device_override("192.0.2.97", "admin", "Pw9secret7", "")
    assert "template_secrets" not in json.loads(path.read_text())
    assert credentials.get_template_secret("lab:r1:snmp_community") == ""


def test_every_write_is_logged_with_its_keys_never_a_value(store, caplog):
    credentials, _path = store
    with caplog.at_level(logging.INFO, logger="modules.credentials"):
        credentials.set_device_override("10.7.7.7", "admin", "Sup3rSecretPw", "")
        credentials.clear_device_override("10.7.7.7")
    text = caplog.text
    assert "+10.7.7.7" in text and "-10.7.7.7" in text, text
    assert f"pid {os.getpid()}" in text
    assert "Sup3rSecretPw" not in text


def test_a_save_outside_the_lock_is_refused(store):
    credentials, _path = store
    with pytest.raises(RuntimeError, match="outside the store lock"):
        credentials._save({"profiles": {}, "device_overrides": {}})


# What each write logs as changed (C156, `_key_changes`): mutation run #68's 11 survivors in
# `_key_changes` (C2551, campaign step 3a). Every planted value is built by concatenation.
PLANTED = "Pw" + "planted" + "3a1"
PLANTED_2 = "Pw" + "planted" + "3a2"


def _logged_changes(caplog) -> list:
    """What each store write logged as changed: the last argument of its "write by pid" line."""
    return [r.args[-1] for r in caplog.records
            if r.getMessage().startswith("credentials: write by pid")]


def test_kills_credentials__key_changes_mutmut_2_and_3_a_profile_write_names_its_profile(
        store, caplog):
    """A profile saved is logged by its name under ``profiles``. It kills mutants 2 and 3
    (the section's name ``"profiles"`` replaced by ``"XXprofilesXX"`` or ``"PROFILES"``,
    so a profile's write logged "no key changed")."""
    credentials, _path = store
    with caplog.at_level(logging.INFO, logger="modules.credentials"):
        credentials.save_profile("ops", "admin", PLANTED)
    assert _logged_changes(caplog) == ["profiles: +ops"]


def test_kills_credentials__key_changes_mutmut_6_and_7_a_template_secret_write_names_its_key(
        store, caplog):
    """A template secret stored is logged by its key under ``template_secrets``. It kills
    mutants 6 and 7 (``"template_secrets"`` replaced by ``"XXtemplate_secretsXX"`` or
    ``"TEMPLATE_SECRETS"``, so a template secret's write logged "no key changed")."""
    credentials, _path = store
    with caplog.at_level(logging.INFO, logger="modules.credentials"):
        credentials.set_template_secret("lab:r1:snmp_community", PLANTED)
    assert _logged_changes(caplog) == ["template_secrets: +lab:r1:snmp_community"]


def test_kills_credentials__key_changes_mutmut_10_and_11_a_controller_write_names_its_key(
        store, caplog):
    """An SDN controller's credential stored is logged by its key under
    ``controller_credentials``. It kills mutants 10 and 11 (``"controller_credentials"``
    replaced by ``"XXcontroller_credentialsXX"`` or ``"CONTROLLER_CREDENTIALS"``, so a
    controller credential's write logged "no key changed")."""
    credentials, _path = store
    with caplog.at_level(logging.INFO, logger="modules.credentials"):
        credentials.set_controller_credential("default/odl", username="admin",
                                              password=PLANTED)
    assert _logged_changes(caplog) == ["controller_credentials: +default/odl"]


def test_kills_credentials__key_changes_mutmut_32_a_changed_entry_is_named_and_an_unchanged_one_is_not(
        store, caplog):
    """A profile saved again with a new password is logged as changed (``~ops``), and a
    profile the write left as it was is not named. It kills mutant 32 (``a[k] != b[k]``
    replaced by ``a[k] == b[k]``, which named the unchanged profile as changed and never the
    changed one)."""
    credentials, _path = store
    credentials.save_profile("lab", "admin", PLANTED)
    credentials.save_profile("ops", "admin", PLANTED)
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="modules.credentials"):
        credentials.save_profile("ops", "admin", PLANTED_2)
    assert _logged_changes(caplog) == ["profiles: ~ops"]


def test_kills_credentials__key_changes_mutmut_38_a_sections_names_are_space_separated_in_order():
    """Within one section the names are separated by one space: the added (``+``), then the
    removed (``-``), then the changed (``~``). It kills mutant 38 (the names joined by
    ``"XX XX"``)."""
    from modules import credentials
    assert credentials._key_changes({"profiles": {"b": 1, "c": 1}},
                                    {"profiles": {"a": 1, "c": 2}}) == "profiles: +a -b ~c"


def test_kills_credentials__key_changes_mutmut_43_sections_are_separated_by_a_semicolon():
    """Two sections changed in one write are separated by ``"; "``, in the store's section
    order. It kills mutant 43 (the sections joined by ``"XX; XX"``)."""
    from modules import credentials
    assert credentials._key_changes(
        {}, {"profiles": {"a": {}}, "ssh_keys": {"k": {}}}) == "profiles: +a; ssh_keys: +k"


def test_kills_credentials__key_changes_mutmut_44_and_45_a_write_changing_no_key_says_so(
        store, caplog):
    """A write that changes no key (a profile that does not exist, deleted) is logged as
    exactly "no key changed". It kills mutants 44 and 45 (the words replaced by
    ``"XXno key changedXX"`` or ``"NO KEY CHANGED"``)."""
    credentials, _path = store
    with caplog.at_level(logging.INFO, logger="modules.credentials"):
        credentials.delete_profile("absent")
    assert _logged_changes(caplog) == ["no key changed"]


# Every store write kept where it lasts (C4602): the log line rotates out of the app's log in
# about two weeks on the NMAS host, so each write is also one line beside the store.

def _kept(path) -> list:
    from modules import credentials
    kept = path.parent / credentials.WRITES
    return [json.loads(line) for line in kept.read_text(encoding="utf-8").splitlines()]


def test_each_write_is_kept_beside_the_store_by_its_writer_and_keys_never_a_value(store):
    """An override set and then cleared leaves two lines beside the store, each naming its
    writer and the key it added or removed, both addresses' families; no value is in it, and
    the file is owner-only."""
    credentials, path = store
    credentials.set_device_override("192.0.2.33", "admin", PLANTED, "")
    credentials.set_device_override("2001:db8::33", "admin", PLANTED_2, "")
    credentials.clear_device_override("192.0.2.33")
    got = _kept(path)
    assert [g["changes"] for g in got] == ["device_overrides: +192.0.2.33",
                                           "device_overrides: +2001:db8::33",
                                           "device_overrides: -192.0.2.33"]
    assert [g["writer"].split(":") for g in got] == [[__name__, "test_each_write_is_kept_beside_"
                                                     "the_store_by_its_writer_and_keys_never_a_"
                                                     "value"]] * 3, "the writer is the caller"
    assert all(g["pid"] == os.getpid() and g["at"].endswith("Z") for g in got)
    text = (path.parent / credentials.WRITES).read_text(encoding="utf-8")
    assert PLANTED not in text and PLANTED_2 not in text and "admin" not in text
    if os.name == "posix":
        assert stat.S_IMODE((path.parent / credentials.WRITES).stat().st_mode) == 0o600


def test_a_write_that_cannot_be_kept_is_still_made_and_said(store, monkeypatch, caplog):
    """The store is written before the line is kept: a line that cannot be appended leaves the
    write made and says so, naming the writer and the file, never raising."""
    from modules import config
    credentials, path = store

    def refuse(p, mode="w", **kw):
        if p.endswith(credentials.WRITES):
            raise PermissionError("refused")
        return open(p, mode, **kw)
    monkeypatch.setattr(config, "open_secure", refuse)
    with caplog.at_level(logging.WARNING, logger="modules.credentials"):
        credentials.set_device_override("192.0.2.34", "admin", PLANTED, "")
    assert "192.0.2.34" in json.loads(path.read_text())["device_overrides"]
    assert any(f"was not kept in {credentials.WRITES} (PermissionError)" in r.getMessage()
               for r in caplog.records)
    assert not (path.parent / credentials.WRITES).exists()


def test_a_refused_write_keeps_no_line(store, monkeypatch):
    """A write the store refuses (made while the AI acts) is not kept: only a write made is."""
    from modules import identity
    credentials, path = store
    monkeypatch.setattr(identity, "ai_refusal", lambda what: "refused while the AI acts")
    with pytest.raises(credentials.RefusedForTheAI):
        credentials.set_device_override("192.0.2.35", "admin", PLANTED, "")
    assert not (path.parent / credentials.WRITES).exists()


def test_a_write_that_fails_keeps_no_line(store, monkeypatch):
    """A write the disk refuses is not kept: the line follows the store's own write, so the
    record never names a change the store does not hold."""
    from modules import filestore
    credentials, path = store

    def fail(p, text, **kw):
        raise OSError("disk full")
    monkeypatch.setattr(filestore, "write_atomic", fail)
    with pytest.raises(OSError):
        credentials.set_device_override("192.0.2.36", "admin", PLANTED, "")
    assert not path.exists()
    assert not (path.parent / credentials.WRITES).exists()
