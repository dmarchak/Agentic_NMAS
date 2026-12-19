"""Keep it: add it to intent, with nothing typed (C2871).

Its three links (a security proposal's, the drift card's, the drift row's) opened the Intent
editor, where the person typed lines Mercury held. Each opens Keep device now
(`modules/nsot/keep.py`), which takes them from the device's saved config, and a saved config
the device has left since is refused: a keep of it would commit what the device ran before the
change under the words "as it runs".

On tests/test_keep_device.py's world: r2's and s1's real captures, committed intent and profile.
The drift record is the store's own (`drift_check._save_state`), in the shape a run leaves.
"""

import re
import subprocess

import pytest

from tests.test_committed_before_p1 import host  # noqa: F401  (the fixture)
from tests.test_keep_device import _at_intent, _capture, _refused

ADDED = "ip name-server vrf Mgmt 192.0.2.53\n"


@pytest.fixture(autouse=True)
def _own_credential_store(monkeypatch, tmp_path):
    """Each test its own, empty credential store, as tests/test_keep_device.py's (C4378)."""
    monkeypatch.setattr("modules.credentials._FILE", str(tmp_path / "credential_profiles.json"))


def _drift(**last):
    """The network's last drift run, as `drift_check` stores it."""
    from modules import drift_check
    drift_check._save_state({"last_check_ts": 1.0, "last_result": dict(
        {"timestamp": "2026-11-09 14:00:00", "drifted_devices": [], "skipped": []},
        **last)}, "Lab")


def _changed(lines=3):
    _drift(drifted_devices=[{"hostname": "r2", "diff_lines": 9, "changed_lines": lines}])


def _head(host):  # noqa: F811
    return subprocess.run(["git", "-C", host["repo"], "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()


def _card(host):  # noqa: F811
    return host["client"].get("/v2/device/r2/keep?back=overview").get_data(as_text=True)


def _fields(host):  # noqa: F811
    from tests.test_keep_device_v2 import _form
    return dict(_form(_card(host)), summary="r2 is right")


class TestASavedConfigTheDeviceHasLeft:
    def test_is_refused_naming_the_check_and_its_count(self, host):  # noqa: F811
        from modules.nsot import keep
        _at_intent(host, "r2")
        _changed(3)
        words = _refused(keep.preview("Lab", "r2"), 409, "saved")
        assert "the last drift check" in words and "3 changed line(s)" in words, words

    def test_another_devices_change_refuses_nothing(self, host):  # noqa: F811
        from modules.nsot import keep
        _at_intent(host, "r2")
        _drift(drifted_devices=[{"hostname": "s1", "diff_lines": 9, "changed_lines": 3}])
        got = keep.preview("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        assert got["since_saved"]["changed"] is False

    def test_is_refused_at_the_confirm_when_the_check_found_it_since_the_preview(
            self, host):  # noqa: F811
        """The preview was of a saved config the device still ran; the drift check read a change
        before the confirm. Nothing is committed."""
        from modules.nsot import keep
        _at_intent(host, "r2")
        shown = keep.preview("Lab", "r2")
        assert shown["ok"] and shown["changed"], shown.get("error")
        before = _head(host)
        _changed()
        _refused(keep.commit("Lab", "r2", shown["hash"], shown["base"], "p@example.invalid"),
                 409, "saved")
        assert _head(host) == before

    def test_saving_its_running_config_lets_it_be_kept(self, host):  # noqa: F811
        """The whole path: changed since its saved config, refused; its running config saved
        (the save answers the drift record); kept, the added line in its intent, typed by
        nobody."""
        from modules.nsot import hostvars, keep
        text = _at_intent(host, "r2")
        _changed(1)
        assert keep.preview("Lab", "r2")["stage"] == "saved"
        anchor = "ip tftp source-interface Loopback0\n"
        assert anchor in text
        _capture(host, "r2", text.replace(anchor, anchor + ADDED, 1))
        shown = keep.preview("Lab", "r2")
        assert shown["ok"] is True, shown.get("error")
        assert ADDED.strip() in shown["yaml"], shown["yaml"]
        done = keep.commit("Lab", "r2", shown["hash"], shown["base"], "p@example.invalid")
        assert done["ok"] is True, done.get("error")
        assert ADDED.strip() in hostvars.committed_at_head(host["repo"], "r2")[0]

    @pytest.mark.parametrize("record, said", [
        ({"drifted_devices": []}, "unchanged at the last run"),
        ({"excluded": [{"hostname": "r2", "reason": "no login"}]}, "never checked: no login"),
    ])
    def test_a_device_not_found_changed_is_kept_the_card_saying_what_is_known(
            self, host, record, said):  # noqa: F811
        from modules.nsot import keep
        _at_intent(host, "r2")
        _drift(**record)
        got = keep.preview("Lab", "r2")
        assert got["ok"] is True, got.get("error")
        assert said in got["since_saved"]["text"], got["since_saved"]


class TestTheCard:
    def test_the_refusal_offers_the_save_and_never_a_second_read_of_the_same_config(
            self, host):  # noqa: F811
        _at_intent(host, "r2")
        fields = _fields(host)
        _changed()
        html = host["client"].post("/v2/device/r2/keep/confirm", data=fields) \
            .get_data(as_text=True)
        first = re.search(r'data-keep="save-first">.*?</p>', html, re.S)
        assert first, html
        opens = re.search(r'hx-get="([^"]+)"', first.group(0)).group(1).replace("&amp;", "&")
        saving = host["client"].get(opens).get_data(as_text=True)
        assert "Save r2's running config" in saving, saving[:600]
        assert "Read it again" not in html
        assert "That check ran" in html
        assert 'data-keep-check="saved"' in html
        assert 'data-keep="save-first"' in _card(host), "the preview offers it too"

    def test_nothing_to_keep_offers_the_save_for_a_change_made_since(
            self, host):  # noqa: F811
        """Nothing to keep was the answer a person got for a change the saved config did not
        hold yet, with nothing to press."""
        from modules.nsot import keep
        _at_intent(host, "r2")
        done = host["client"].post("/v2/device/r2/keep/confirm", data=_fields(host))
        assert done.status_code == 200, done.get_data(as_text=True)
        again = keep.preview("Lab", "r2")
        assert again["ok"] and not again["changed"], again.get("message")
        html = _card(host)
        assert 'data-keep="nothing"' in html and "/v2/device/r2/capture?" in html, html

    def test_a_refusal_of_another_kind_keeps_read_it_again_and_the_editor(
            self, host):  # noqa: F811
        _at_intent(host, "r2")
        before = _head(host)
        html = host["client"].post("/v2/device/r2/keep/confirm", data=dict(
            _fields(host), hash="0" * 64)).get_data(as_text=True)
        assert _head(host) == before
        assert "Read it again" in html and 'data-keep="save-first"' not in html, html
        assert re.search(r'data-next-acts="intent_edit" href="[^"]*edit=1', html), html


class TestEveryKeepItOpensKeepDevice:
    """The three links, drawn through the templates' own macros by the tests that own each
    screen (test_drift_outside_broke, test_heal_security); here, that no template sends a
    person to the editor to type what Mercury holds."""

    def test_no_keep_it_link_opens_the_editor(self):
        import os

        from tests.source_index import tracked
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        found = []
        for path in tracked("templates/v2", suffix=".html"):
            text = open(os.path.join(root, path), encoding="utf-8").read()
            for m in re.finditer(r"<a [^\n]*?</a>", text):
                for link in re.findall(r"<a (?:(?!<a ).)*?</a>", m.group(0)):
                    if "Keep it: add it to intent" in link:
                        found.append((os.path.basename(path), link))
        assert len(found) == 3, [f for f, _l in found]
        assert [f for f, l in found if "op='keep_device'" not in l or "edit=1" in l] == []
