"""C468: Settings › NetBox › Test says NetBox's own reason, and names a missing permission.

The Test turned every 401 and 403 into "Authentication failed — check the API token". An
expired token, a token NetBox does not know, and a source address the token does not allow each
need a different repair, and a person could not tell them apart. And `api/status/` needs no
permission at all, so a token missing a VIEW the tool reads passed the Test and failed later,
in a sync, one type at a time (C100's survey, 2026-10-05). The refusal texts below are NetBox's
own `detail` words as its API returns them.
"""

import pytest

from modules import netbox_client as nc
from tests import source_index


class _R:
    def __init__(self, status, detail=None, body=None):
        self.status_code = status
        self._doc = body if body is not None else ({"detail": detail} if detail else {})
        self.content = b"x"
        self.text = str(self._doc)

    @property
    def ok(self):
        return self.status_code < 400

    def json(self):
        return self._doc


class _Session:
    """Answers `api/status/` with *status*, and each read probe 200 unless refused."""

    def __init__(self, status=None, refuse=()):
        self.status = status or _R(200, body={"netbox-version": "4.6.9"})
        self.refuse = dict(refuse)

    def get(self, url, params=None, timeout=None):
        if url.endswith("/api/status/"):
            return self.status
        path = url.split("/api/", 1)[1]
        if path in self.refuse:
            return _R(403, self.refuse[path])
        return _R(200, body={"count": 0, "results": []})


@pytest.fixture
def wire(monkeypatch):
    def _wire(session):
        monkeypatch.setattr(nc, "_build_session", lambda *a, **k: session)
        monkeypatch.setattr(nc, "set_user_setting", lambda *a, **k: None)
    return _wire


@pytest.mark.parametrize("detail, advice", [
    ("Token expired", "has expired"),
    ("Source IP 192.0.2.7 is not permitted to authenticate using this token.", "Allowed IPs"),
    ("Invalid v2 token", "does not know this token"),
])
def test_a_refused_token_says_netboxs_reason_and_what_to_do(wire, detail, advice):
    wire(_Session(status=_R(403, detail)))
    ok, msg = nc.test_connection("http://nb.invalid", "nbt_x.y")
    assert ok is False
    assert detail in msg, msg
    assert advice in msg, msg
    assert "Authentication failed" not in msg


def test_a_token_missing_a_view_is_named_by_type(wire):
    wire(_Session(refuse={"users/tokens/": "You do not have permission to perform this action.",
                          "extras/tags/": "You do not have permission to perform this action."}))
    ok, msg = nc.test_connection("http://nb.invalid", "nbt_x.y")
    assert ok is False, "a token that cannot read what the tool reads passed the Test"
    assert "Users › token" in msg and "Extras › tag" in msg, msg
    assert "Connected to NetBox (version 4.6.9)" in msg


def test_a_token_that_reads_everything_passes(wire):
    """The control: the probes must not refuse a token that can read every type."""
    wire(_Session())
    ok, msg = nc.test_connection("http://nb.invalid", "nbt_x.y")
    assert ok is True, msg
    assert f"every type the tool reads answered ({len(nc.READ_PROBES)})" in msg


def test_the_probes_are_the_types_the_service_account_grants_view_on():
    """READ_PROBES and SERVICE_ACCOUNTS 1.3's `nmas-view` list must not drift apart: each
    probe's type is named there."""
    import os
    import re

    doc = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "docs", "SERVICE_ACCOUNTS.md"), encoding="utf-8").read()
    view = doc[doc.index("**`nmas-view`**"):doc.index("**`nmas-add`**")].lower()
    missing = [label for _p, label in nc.READ_PROBES
               if re.sub(r"^.* › ", "", label).lower() not in view]
    assert missing == [], f"probed but not granted view in SERVICE_ACCOUNTS 1.3: {missing}"


#: Read paths the Test does not probe, each with why: a fallback reached only when its probed
#: name is refused.
NOT_PROBED = {"dcim/roles/": "NetBox 3.x's name for device roles, read only when "
                             "dcim/device-roles/ (probed) is refused (`_ensure_device_role`)"}


def test_c4749_every_type_the_product_reads_is_probed():
    """C4749: the Test probed neither IPAM VLAN group (the import) nor IPAM service (the export,
    the OpenFlow values), so a token without view on either passed it and failed at that read.
    The population is by the property: every NetBox path the product passes as a literal to a
    read (`_nb_get`, `_nb_first`, the export's own `get`), parsed, never matched as text."""
    import ast
    import os
    import pathlib
    import re

    root = pathlib.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    shape = re.compile(r"^(dcim|ipam|extras|vpn|core|users|tenancy|virtualization|circuits)"
                       r"/[a-z0-9-]+/?$")
    read = {}
    for f in map(pathlib.Path, source_index.tracked("modules", "routes", suffix=".py")):
        rel = str(f.relative_to(root))
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"), rel)):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", "")
            at = 2 if name in ("_nb_get", "_nb_first") else \
                0 if name == "get" and rel == "modules/nsot/export.py" else None
            if at is None or len(node.args) <= at:
                continue
            arg = node.args[at]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str) \
                    and shape.match(arg.value):
                read.setdefault(arg.value.rstrip("/") + "/", set()).add(rel)
    # A floor, and the planted cases the scan must find: the two types C4749 named.
    assert len(read) >= 20, f"the scan found only {len(read)} read paths"
    assert {"ipam/vlan-groups/", "ipam/services/"} <= set(read), sorted(read)
    probed = {p for p, _label in nc.READ_PROBES}
    missing = {p: sorted(by) for p, by in read.items() if p not in probed | set(NOT_PROBED)}
    assert missing == {}, f"read by the product and not probed by the Test: {missing}"
    assert set(NOT_PROBED) <= set(read), "a path no longer read needs no excuse"


class TestTheNetBoxCardsTest:
    """The same Test on its v2 home: Settings › Installation › Connections, the NetBox
    connection card. Today's Settings modal's Test (/netbox/test_connection) was the function's
    one caller until it left at 7.8 (2026-10-15); the card had asked `api/status/` only, so a
    token missing a view passed it. The card asks in its own auth scheme and keeps nothing."""

    @pytest.fixture
    def card(self, monkeypatch):
        from modules import installation_settings as I
        from modules.integrations.netbox import NetBoxIntegration

        asked = []

        def session(token, verify_tls, auth_scheme="Bearer"):
            asked.append(auth_scheme)
            return self.session

        def kept(*a, **k):
            raise AssertionError("the card's Test wrote a setting")

        monkeypatch.setattr(nc, "_build_session", session)
        monkeypatch.setattr(nc, "set_user_setting", kept)
        c = NetBoxIntegration()
        saved = {"netbox_url": "http://nb.invalid", "netbox_auth_scheme": "Token"}
        monkeypatch.setattr(c, "_setting", lambda k, d=None: saved.get(k, d))
        monkeypatch.setattr(c, "_secret", lambda k, d="": "nbt_x.y")
        return lambda: (I.test_card("netbox", client=c), asked)

    def test_a_token_missing_a_view_fails_the_cards_test_naming_the_type(self, card):
        self.session = _Session(refuse={
            "users/tokens/": "You do not have permission to perform this action."})
        got, asked = card()
        assert got["ok"] is False, "a token that cannot read what the tool reads passed the Test"
        assert "Users › token" in got["error"], got
        assert set(asked) == {"Token"}, f"the card's own scheme only: {asked}"

    def test_a_refused_token_says_netboxs_reason_in_the_card(self, card):
        self.session = _Session(status=_R(403, "Token expired"))
        got, asked = card()
        assert got["ok"] is False and "Token expired" in got["error"] and "has expired" in \
            got["error"], got
        assert "tried Token)" in got["error"] and asked == ["Token"], (got, asked)

    def test_a_token_that_reads_everything_passes_the_card(self, card):
        """The control."""
        self.session = _Session()
        got, _asked = card()
        assert got["ok"] is True, got
        assert f"every type the tool reads answered ({len(nc.READ_PROBES)})" in got["message"]


def test_c2449_a_token_that_cannot_read_the_journal_is_named(wire):
    """C2449: a heal's NetBox journal entry is read and appended under permission 5; a token
    without its view passed the Test and the census named it later (exit 2)."""
    wire(_Session(refuse={"extras/journal-entries/":
                          "You do not have permission to perform this action."}))
    ok, msg = nc.test_connection("http://nb.invalid", "nbt_x.y")
    assert ok is False, msg
    assert "Extras › journal entry" in msg, msg
