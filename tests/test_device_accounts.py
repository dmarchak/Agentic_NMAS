"""C3861: every login account the devices hold, per network, each against intent (Credentials ›
Profiles, Accounts on the devices; `modules/nsot/device_accounts.py`, read by the
read-account-coverage reader). On tests/test_read_account_fleet.py's `lab` (r2's real capture and
committed intent) and on planted values; no device.

- A saved config's ``username`` lines give each account's name, level and whether it has a
  password, never the value, over however many lines IOS prints it on.
- An account is drawn once a network: how many devices hold it, which do not, and where a device
  and its intent disagree, in words that say what puts it right. Those to look at come first.
- A device with no saved config is left out and counted, never read as holding none.
- Read by the reader, an unchanged saved config once; a value kept before this is "not read yet".
- 900 devices draw a bounded card, and search finds an account or a device.

IPv6: an account's line is the same for either management address; none is in any assertion.
"""
import json
import re

import pytest

from modules.nsot import device_accounts as DA
from modules.nsot import read_account as RA
from tests.test_read_account_fleet import RO, lab  # noqa: F401

SAVED = {"admin": {"level": 15, "password": True}}


def value(devices: dict, name="Lab", **extra) -> dict:
    """A reader's value holding *devices* (``{device: (saved, intent)}``) on one network."""
    return dict({"networks": {"n1": {"name": name, "error": ""}}, "accounts": {"n1": {
        d: {"saved": s, "intent": i} for d, (s, i) in devices.items()}}}, **extra)


def rows(v: dict, q: str = "") -> dict:
    (net,) = DA.view(v, q)["networks"]
    return {a["account"]: a for a in net["accounts"]}


class TestASavedConfigsAccounts:
    def test_each_name_its_level_and_whether_it_has_a_password(self):
        got = DA.usernames(
            "hostname edge1\n"
            "username admin privilege 15 secret 9 $9$NotReal$abcdef\n"
            "username viewer secret 9 $9$NotReal$ghijkl\n"
            "username open privilege 7 nopassword\n"
            " username indented privilege 15 secret 0 nope\n")
        assert got == {"admin": {"level": 15, "password": True},
                       "viewer": {"level": 1, "password": True},
                       "open": {"level": 7, "password": False}}
        assert "NotReal" not in json.dumps(got)

    @pytest.mark.parametrize("text", [
        "username ops privilege 15\nusername ops secret 9 $9$x\n",
        "username ops secret 9 $9$x\nusername ops privilege 15\n"])
    def test_one_account_over_two_lines_is_one(self, text):
        assert DA.usernames(text) == {"ops": {"level": 15, "password": True}}

    def test_a_value_is_never_read_as_a_level(self):
        assert DA.usernames("username ops password 0 a privilege 15\n") == {
            "ops": {"level": 1, "password": True}}


class TestIntentsAccounts:
    def test_names_levels_and_the_read_only_accounts_name_from_the_store(self):
        doc = {"users": [{"name": "admin", "privilege": 15, "secret_ref": "a"}, {"name": "v"},
                         {"privilege": 3, "secret_ref": "read-account:profile:default"},
                         {"privilege": 3, "secret_ref": "read-account:profile:gone"}, "odd"]}
        assert DA.intent_users(doc, {"default": {"username": RO}}) == {
            "admin": 15, "v": 1, RO: 3}

    def test_no_intent_is_not_an_empty_one(self):
        assert DA.intent_users(None, {}) is None and DA.intent_users({}, {}) == {}


class TestAgainstIntent:
    @pytest.mark.parametrize("saved,intent,words", [
        (SAVED, {}, "on the device and not in its intent"),
        ({}, {"admin": 15}, "in its intent and not on the device"),
        (SAVED, {"admin": 5}, "level 15 on the device and 5 in its intent"),
        (SAVED, {"admin": 15}, ""), (SAVED, None, ""), (None, {"admin": 15}, "")])
    def test_where_they_disagree(self, saved, intent, words):
        got = DA.disagreement("admin", saved, intent)
        assert got.startswith(words) and bool(got) == bool(words)


class TestTheAccounts:
    def test_one_on_some_devices_is_said_with_where_it_is_not(self):
        lab_user = {"lab": {"level": 15, "password": True}}
        got = rows(value({"a": (dict(SAVED, **lab_user), {"admin": 15, "lab": 15}),
                          "b": (SAVED, {"admin": 15}), "c": (None, {"admin": 15})}))
        assert (got["lab"]["on"], got["lab"]["of"], got["lab"]["kind"]) == (1, 2, "info")
        assert got["lab"]["on_some"] == ["a"] and got["lab"]["missing"] == ["b"]
        assert (got["admin"]["on"], got["admin"]["kind"]) == (2, "ok")
        assert list(got) == ["lab", "admin"]

    def test_one_that_differs_or_has_no_password_comes_first(self):
        got = DA.view(value({"a": (dict(SAVED, z={"level": 1, "password": False},
                                        y={"level": 1, "password": True}),
                                   {"admin": 15, "z": 1})}))
        assert got["look"] == 2 and got["total"] == 3
        assert [a["account"] for a in got["networks"][0]["accounts"]] == ["y", "z", "admin"]
        assert got["networks"][0]["accounts"][1]["no_password"] == ["a"]

    def test_devices_are_named_in_their_names_order(self):
        got = rows(value({d: ({}, {"admin": 15}) for d in ("edge10", "edge9", "edge1")}))
        assert got["admin"]["missing"] == ["edge1", "edge9", "edge10"]
        assert [d["device"] for d in got["admin"]["differs"]] == ["edge1", "edge9", "edge10"]

    def test_a_device_with_no_saved_config_is_left_out_and_counted(self):
        (net,) = DA.view(value({"a": (SAVED, {"admin": 15}), "b": (None, {"ghost": 1})}))[
            "networks"]
        assert (net["read"], net["unread"]) == (1, 1)
        assert [a["account"] for a in net["accounts"]] == ["admin"]

    def test_search_finds_an_account_or_a_device_holding_it(self):
        v = value({"edge1": (SAVED, {"admin": 15}),
                   "core1": ({"ops": {"level": 1, "password": True}}, {"ops": 1})})
        assert set(rows(v)) == {"admin", "ops"}
        assert set(rows(v, "OPS")) == {"ops"} and set(rows(v, "edge")) == {"admin"}
        assert rows(v, "nobody") == {}

    def test_900_devices_are_a_bounded_card(self):
        devices = {f"d{n:03}": ({f"u{n:03}": {"level": 1, "password": False},
                                 "admin": {"level": 15, "password": True}}, {})
                   for n in range(900)}
        (net,) = DA.view(value(devices))["networks"]
        assert len(net["accounts"]) == DA.ACCOUNTS and net["left"] == 901 - DA.ACCOUNTS
        admin = net["accounts"][0]
        assert admin["account"] == "admin" and admin["differ_count"] == 900
        assert len(admin["differs"]) == DA.NAMED
        assert len(net["accounts"][1]["missing"]) == DA.NAMED
        assert net["accounts"][1]["missing_more"] == 899 - DA.NAMED

    def test_a_value_kept_before_this_is_not_read_yet(self):
        assert DA.view({"networks": {}, "devices": []})["held"] is False


class TestTheReaderAndTheCard:
    def test_the_reader_compares_each_device_and_reads_a_saved_config_once(
            self, lab, monkeypatch):  # noqa: F811
        import modules.nsot.repo as R

        first = RA.read_coverage({})
        (devices,) = first["accounts"].values()
        assert devices["r2"]["saved"]["admin"] == {"level": 15, "password": True}
        assert devices["r2"]["intent"]["admin"] == 15
        calls, real = [], R.committed_golden_for
        monkeypatch.setattr(R, "committed_golden_for",
                            lambda repo, entry: calls.append(entry) or real(repo, entry))
        assert RA.read_coverage(first)["accounts"] == first["accounts"] and calls == []
        # One kept before this holds no names: each saved config is read once more.
        RA.read_coverage({k: v for k, v in first.items() if k != "usernames"})
        assert len(calls) == 1

    def test_the_card_draws_what_is_held_and_reads_nothing_itself(self, monkeypatch):
        """Where an account is not as intent has it, what search leaves, what could not be read,
        and nothing read yet, each in words; a page never reads a device or a saved config."""
        import app as A
        import modules.nsot.repo as R
        held, reads = {}, []
        monkeypatch.setattr(RA, "held", lambda: held)
        monkeypatch.setattr(R, "committed_golden_for", lambda *a, **k: reads.append(a))

        def draw(v, q="", why=""):
            held.clear()
            held.update(value=v, at="2026-12-20T00:00:00Z", why=why)
            r = A.app.test_client().get("/v2/credentials/profiles/accounts",
                                        query_string={"q": q})
            return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.get_data(as_text=True)))

        v = value({"edge1": (dict(SAVED, old={"level": 15, "password": True}), {"admin": 15}),
                   "core1": (SAVED, {"admin": 15})})
        text = draw(v)
        assert "2 accounts 1 to look at" in text and "on 1 of 2" in text
        assert "edge1 : on the device and not in its intent" in text
        assert "Not on core1." in text and "on every device" in text
        assert "No account on Lab matches “zz”." in draw(v, "zz")
        assert "Not read yet: no read yet" in draw(None, why="no read yet")
        assert "within five minutes" in draw({"networks": {}})
        assert "Other could not be read: no repo" in draw(
            {"networks": {"n2": {"name": "Other", "error": "no repo"}}, "accounts": {}})
        assert reads == []
