"""C1496: Settings › Installation › Connections lists every credential with its expiry or age.

The credential-health reader already judges each credential Mercury and its tooling uses
(`modules/readers/credential_health.py`); until this card, a person saw one only as a Needs
attention row once it warned. Through the real app and templates, the reader's stored value
the one fixture, in the shape `reader_job.read_cached` answers and with entries in the shape
the reader's own `_entry` builds.
"""
import re
from html import unescape

import pytest

from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

PAGE = "/v2/settings/installation?tab=connections"
PART = "/v2/settings/installation/credentials"
NOW = 1_800_000_000.0


def _entry(cid, label, state, **kw):
    from modules.readers import credential_health as CH
    return CH._entry(cid, label, kind=kw.pop("kind", "expiry"), state=state, now=NOW,  # noqa: SLF001
                     renew_at=kw.pop("renew_at", f"renew {cid}"),
                     put_at=kw.pop("put_at", f"put {cid}"), **kw)


def _stored(creds, errors=()):
    return {"state": "ok", "why": "", "doc": {"last_good": {
        "value_at": "2026-12-21T01:00:00Z",
        "value": {"credentials": list(creds), "errors": list(errors)}}}}


@pytest.fixture
def reader(networks, monkeypatch):  # noqa: F811
    """What the credential-health reader stored, the test's; every other reader as it is."""
    from modules import reader_job
    held = {"got": _stored([])}
    real = reader_job.read_cached

    def read_cached(name):
        return held["got"] if name == "credential-health" else real(name)
    monkeypatch.setattr(reader_job, "read_cached", read_cached)

    def drawn(path=PART):
        return networks["client"].get(path).get_data(as_text=True)
    return dict(networks, held=held, drawn=drawn)


def _text(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def _groups(html):
    """Each group drawn, in order: (its label, open or folded, its rows' keys)."""
    out = []
    for m in re.finditer(r'<details class="cred-group" data-keep="cred-(\w+)"( open)?>(.*?)'
                         r'</details>', html, re.S):
        out.append((m.group(1), bool(m.group(2)),
                    re.findall(r'data-key="cred-([^"]+)"', m.group(3))))
    return out


def test_every_credential_is_listed_by_state_the_ones_to_act_on_first_and_open(reader):
    reader["held"]["got"] = _stored([
        _entry("netbox", "NetBox's API token", "ok", expires_at=NOW + 200 * 86400),
        _entry("device:edge1", "edge1's login credential", "warning", kind="age",
               set_at=NOW - 200 * 86400),
        _entry("proxmox", "Proxmox's API token", "danger", expires_at=NOW + 3 * 86400),
        _entry("held:ai", "The AI provider key", "listed", kind="age",
               why="no record dates it"),
        _entry("grafana", "Grafana's token", "expired", expires_at=NOW - 86400)])
    html = reader["drawn"]()
    assert _groups(html) == [("expired", True, ["grafana"]), ("danger", True, ["proxmox"]),
                             ("warning", True, ["device:edge1"]), ("ok", False, ["netbox"]),
                             ("listed", False, ["held:ai"])]
    text = _text(html)
    assert ("To act on: 1 expired, 1 expiring within 7 days, 1 expiring within 30 days or "
            "older than kept.") in text
    row = _text(re.search(r'<tr data-key="cred-proxmox">(.*?)</tr>', html, re.S).group(1))
    assert row == "Proxmox's API token expires 2027-01-18, in 3 days renew proxmox put proxmox"
    row = _text(re.search(r'<tr data-key="cred-device:edge1">(.*?)</tr>', html, re.S).group(1))
    assert "set 2026-06-29, 200 days ago" in row
    assert "no record dates it" in _text(html) and "5 credentials" in text


def test_with_nothing_to_act_on_it_says_so(reader):
    reader["held"]["got"] = _stored([
        _entry("netbox", "NetBox's API token", "ok", expires_at=NOW + 200 * 86400)])
    text = _text(reader["drawn"]())
    assert ("None to act on: all 1 are within their expiry and age, or listed." in text
            and "To act on" not in text)


def test_a_reader_that_never_stored_says_so_and_draws_no_list(reader):
    reader["held"]["got"] = {"state": "absent", "doc": None, "why": "its reader has not run yet"}
    html = reader["drawn"]()
    assert "Not read yet: its reader has not run yet." in _text(html) and not _groups(html)


def test_a_source_the_reader_could_not_read_says_the_list_is_a_subset(reader):
    reader["held"]["got"] = _stored(
        [_entry("netbox", "NetBox's API token", "ok", expires_at=NOW + 200 * 86400)],
        errors=["tls: OSError: refused"])
    text = _text(reader["drawn"]())
    assert "This list is missing what 1 source could not read: tls: OSError: refused." in text


def test_a_large_fleet_s_logins_are_counted_past_what_a_group_draws(reader):
    from modules import installation_settings as I
    n = I.CREDENTIAL_SHOWN + 30
    reader["held"]["got"] = _stored([
        _entry(f"device:sw{i}", f"sw{i}'s login credential", "ok", kind="age",
               set_at=NOW - i * 86400) for i in range(n)])
    html = reader["drawn"]()
    ((state, opened, keys),) = _groups(html)
    assert state == "ok" and not opened and len(keys) == I.CREDENTIAL_SHOWN
    assert keys[0] == f"device:sw{n - 1}", "the oldest leads"
    assert f"30 more in this group are not drawn here: the {I.CREDENTIAL_SHOWN} above" in \
        _text(html)


def test_connections_draws_it_and_it_redraws_when_the_reader_announces(reader):
    reader["held"]["got"] = _stored([
        _entry("proxmox", "Proxmox's API token", "danger", expires_at=NOW + 3 * 86400)])
    html = reader["drawn"](PAGE)
    m = re.search(r'<section [^>]*id="credential-list"[^>]*>', html)
    assert m and 'data-key="cred-proxmox"' in html, "the card is on Connections"
    assert 'hx-get="/v2/settings/installation/credentials' in m.group(0), m.group(0)
    assert 'hx-trigger="nmas:credential_health from:body"' in m.group(0)
