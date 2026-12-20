"""C3768: each Settings card says who last changed its settings, and when, from the records
every Save and switch already writes (`modules/settings_changed.py`), through the real app on
the settings tests' temporary store.

- A Save names the person and the setting; a later Save of another setting leads, and each
  setting keeps its own last change.
- A setting a network takes from Default was last changed by whoever changed it on Default, or
  by the network's own switch, whichever came later; another network's change is never drawn.
- A card nothing recorded says so, and a record that cannot be read is said, never "none".
"""

import json
import re

from modules import list_settings as L
from modules import settings_changed
from tests import test_settings_v2 as SV

networks = SV.networks


def _line(html, card_id):
    """The card's line and its rows, as words."""
    card = re.search(rf'<section class="card set-card[^"]*" id="card-{card_id}".*?</section>',
                     html, re.S)
    assert card, f"no card {card_id}"
    m = re.search(r'<(p|details) class="[^"]*set-changed.*?</\1>', card.group(0), re.S)
    assert m, f"{card_id} draws no last change"
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0))).strip()


def _rows(*rows):
    return {"state": "ok", "rows": list(rows)}


def _row(kind, at, by, **more):
    return dict({"kind": kind, "at": at, "actor_label": by, "actor": by}, **more)


FIELDS = [{"key": "grafana_url", "label": "URL", "origin": L.INHERITED},
          {"key": "grafana_token", "label": "Token", "origin": L.INHERITED}]


class TestWhoLastChangedANetworksSettings:
    def _ask(self, monkeypatch, records, fields=FIELDS, name="Lab-3"):
        asked = []

        def changes(which):
            asked.append(which)
            return records.get(which, {"state": "absent", "rows": []})
        monkeypatch.setattr(L, "changes", changes)
        reads = {}
        got = settings_changed.network(name, "grafana", fields, reads)
        settings_changed.network(name, "grafana", fields, reads)
        assert len(asked) == len(set(asked)), "a page reads each record once"
        return got

    def test_the_newest_leads_and_each_setting_keeps_its_own(self, monkeypatch):
        own = [dict(f, origin=L.SET_HERE) for f in FIELDS]
        got = self._ask(monkeypatch, {"Lab-3": _rows(
            _row("values", "2026-12-03T00:00:00Z", "carol", group="loki", written=["loki_url"]),
            _row("values", "2026-12-02T00:00:00Z", "bob", group="grafana",
                 written=["grafana_token"]),
            _row("values", "2026-12-01T00:00:00Z", "alice", group="grafana",
                 written=["grafana_token", "grafana_url"]))}, own)
        assert got["last"] == {"label": "Token", "by": "bob", "at": "2026-12-02T00:00:00Z"}
        assert [(r["label"], r["by"]) for r in got["rows"]] == [("URL", "alice"),
                                                              ("Token", "bob")]

    def test_a_setting_taken_from_default_names_defaults_change(self, monkeypatch):
        got = self._ask(monkeypatch, {"Default": _rows(
            _row("values", "2026-12-02T00:00:00Z", "dana", group="grafana",
                 written=["grafana_url"]))})
        assert got["last"]["by"] == "dana"
        assert got["rows"][1] == {"label": "Token", "by": "", "at": ""}

    def test_a_setting_of_its_own_never_names_defaults_change(self, monkeypatch):
        own = [dict(f, origin=L.SET_HERE) for f in FIELDS]
        got = self._ask(monkeypatch, {"Default": _rows(
            _row("values", "2026-12-02T00:00:00Z", "dana", group="grafana",
                 written=["grafana_url"]))}, own)
        assert got["last"] is None and got["problem"] == ""

    def test_the_networks_later_switch_is_the_last_change_of_every_setting(self, monkeypatch):
        records = {"Lab-3": _rows(_row("group", "2026-12-05T00:00:00Z", "erin",
                                       group="grafana", written=[])),
                   "Default": _rows(_row("values", "2026-12-02T00:00:00Z", "dana",
                                         group="grafana", written=["grafana_url"]))}
        got = self._ask(monkeypatch, records)
        assert [r["by"] for r in got["rows"]] == ["erin", "erin"]
        records["Default"]["rows"][0]["at"] = "2026-12-06T00:00:00Z"
        got = self._ask(monkeypatch, records)
        assert [r["by"] for r in got["rows"]] == ["dana", "erin"]

    def test_a_mode_switch_is_no_settings_change(self, monkeypatch):
        got = self._ask(monkeypatch, {"Lab-3": _rows(
            _row("mode", "2026-12-05T00:00:00Z", "erin", group="grafana"))})
        assert got["last"] is None

    def test_another_groups_switch_is_not_this_ones(self, monkeypatch):
        got = self._ask(monkeypatch, {"Lab-3": _rows(
            _row("group", "2026-12-05T00:00:00Z", "erin", group="loki", written=[]))})
        assert got["last"] is None, "Loki's switch moved none of Grafana's settings"

    def test_a_record_that_cannot_be_read_is_said(self, monkeypatch):
        got = self._ask(monkeypatch, {"Default": {"state": "unreadable", "rows": [],
                                                  "error": "JSONDecodeError: torn"}})
        assert got["problem"] == "JSONDecodeError: torn" and got["last"] is None


class TestTheCardsDrawIt:
    def test_a_save_on_default_is_named_on_default_and_where_it_is_taken(self, networks):
        html = SV._get(networks, "/v2/settings/network/Default")[1]
        assert _line(html, "grafana") == "No change to these settings is recorded."
        SV._save(networks, "Default", "grafana", {"grafana_url": "http://192.0.2.11:3000"})
        who = L.changes("Default")["rows"][0]["actor_label"]
        assert who
        for page in ("Default", "Lab-3"):
            html = SV._get(networks, f"/v2/settings/network/{page}")[1]
            line = _line(html, "grafana")
            assert line.startswith("Last changed by ") and ": URL " in line, line
            assert "URL test-person, just now" in line, line
            assert "Token no change recorded" in line
        # Branch keeps its own Grafana: Default's change is not its settings'.
        html = SV._get(networks, "/v2/settings/network/Branch")[1]
        assert "Last changed" not in _line(html, "grafana")

    def test_an_installation_card_names_its_secret_and_its_fields(self, networks):
        from modules import installation_settings as I

        I._record({"kind": "card_save", "card": "proxmox", "actor": "alice",
                   "fields": [I.CARDS["proxmox"]["fields"][0]["key"]]})
        I._record({"kind": "card_replace", "card": "netbox", "actor": "bob",
                   "fields": ["netbox_token"]})
        I._record({"kind": "netbox_writes_off", "card": "netbox", "actor": "carol"})
        # A later row of another card that names this card's key is not this card's change.
        I._record({"kind": "card_save", "card": "proxmox", "actor": "dana",
                   "fields": ["netbox_token"]})
        netbox = settings_changed.installation("netbox")
        assert netbox["last"]["label"] == "API token" and "bob" in netbox["last"]["by"]
        assert all("carol" not in r["by"] and "alice" not in r["by"] for r in netbox["rows"])
        html = SV._get(networks, "/v2/settings/installation")[1]
        assert ": API token" in _line(html, "netbox")
        assert _line(html, "author") == "No change to these settings is recorded."
        # Drawing the page recorded nothing.
        assert [r["actor"] for r in I.changes()["rows"]] == \
            ["dana", "carol", "bob", "alice"]

    def test_the_relays_password_is_among_its_settings(self, networks):
        from modules import installation_settings as I

        I._record({"kind": "card_replace", "card": "relay", "actor": "bob",
                   "fields": ["relay password"]})
        html = SV._get(networks, "/v2/settings/installation?tab=notifications")[1]
        assert ": Password" in _line(html, "relay")
        # Drawing the page recorded nothing.
        assert [r["fields"] for r in I.changes()["rows"]] == [["relay password"]]

    def test_a_torn_record_is_said_on_the_card(self, networks):
        (networks["dir"] / "settings_record.jsonl").write_text("{torn\n", encoding="utf-8")
        assert settings_changed.installation("netbox")["last"] is None
        html = SV._get(networks, "/v2/settings/installation")[1]
        assert _line(html, "netbox").startswith("Who last changed these is not known: the "
                                                "record of changes could not be read")
        assert json.loads(json.dumps(settings_changed.installation("netbox")))["problem"]
