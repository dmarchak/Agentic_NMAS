"""Keep device on v2 (board restore-or-keep A to D; docs/RESTORE_OR_KEEP_DESIGN.md item 3, its
screen): the Overview's action, the card and its confirm.

- The Overview offers Keep device… beside Restore intent… only where the device departs,
  opening the card in place of the tab (and without script, `op=keep_device`).
- The Overview's tests run on test_capture's lab; the card's and the confirm's on
  tests/test_keep_device.py's world (r2 as the host holds it: its REAL saved config, committed
  intent and profile), since Keep refuses the lab's r2 for an account's password held in
  clear. The card is `keep.preview` there: the editor's two diffs, what was kept, the checks by stage, the kept document
  masked, and a confirm bound to the hash and the version merged into; a keep with nothing to
  keep offers only Close; a refused one names its stage, the later checks not reached.
- The confirm commits as the verified person with the reason and sends nothing; one refused
  (the hash moved, no network named) commits nothing and names why.
"""

import json
import re
import subprocess

import pytest

from tests.test_committed_before_p1 import host  # noqa: F401 (the fixture)
from tests.test_device_capture_v2 import lab  # noqa: F401 (the fixture)


@pytest.fixture(autouse=True)
def _own_credential_store(monkeypatch, tmp_path):
    """Each test its own, empty credential store, as tests/test_keep_device.py's (C4378)."""
    monkeypatch.setattr("modules.credentials._FILE", str(tmp_path / "credential_profiles.json"))


@pytest.fixture
def kept(host):  # noqa: F811
    """The card's and the confirm's world: tests/test_keep_device.py's, r2 and s1 as the host
    holds them (their real saved configs, committed intent and profile). test_capture's lab
    serves the Overview's tests only: Keep refuses its r2, whose saved config holds an account's
    password in clear (Keep never writes a secret value into intent)."""
    return host


def _head(repo):
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


def _card(lab):
    return lab["client"].get("/v2/device/r2/keep?back=overview").get_data(as_text=True)


def _form(html):
    """The confirm form's fields, as the browser posts them."""
    form = re.search(r'<form class="op-ft".*?</form>', html, re.S).group(0)
    fields = dict(re.findall(r'<input type="hidden" name="([a-z]+)" value="([^"]*)"', form))
    fields.update(re.findall(r"<input type=\"hidden\" name=\"([a-z]+)\" value='([^']*)'", form))
    from html import unescape
    return {k: unescape(v) for k, v in fields.items()}


class TestTheOverview:
    @pytest.mark.parametrize("state,offered", [("warn", True), ("danger", True),
                                               ("ok", False), ("unknown", False)])
    def test_keep_is_offered_beside_restore_only_where_it_departs(self, lab, monkeypatch,  # noqa: F811
                                                                 state, offered):
        from modules import device_page
        monkeypatch.setattr(device_page, "checks", lambda ref, dev, held=None: [
            {"name": "Intent", "state": state, "unreadable": False, "text": "the words"}])
        before = _head(lab["repo"])
        html = lab["client"].get("/v2/device/r2/overview").get_data(as_text=True)
        sec = re.search(r'id="intent-vs-runs".*?</section>', html, re.S).group(0)
        opens = re.search(r'hx-get="(/v2/device/r2/keep\?[^"]*)"', sec)
        assert bool(opens) is offered, sec
        if offered:
            assert "Keep device…" in sec and "op=keep_device" in sec
            assert sec.index("Restore intent…") < sec.index("Keep device…")
            card = lab["client"].get(opens.group(1).replace("&amp;", "&")).get_data(as_text=True)
            assert "Keep r2 as it runs" in card, card[:600]
        # Opening Keep's card is a read: nothing is committed until its confirm.
        assert _head(lab["repo"]) == before

    def test_the_link_without_script_draws_the_card_in_place_of_the_tab(self, lab):  # noqa: F811
        before = _head(lab["repo"])
        html = lab["client"].get("/v2/device/r2?tab=overview&op=keep_device") \
            .get_data(as_text=True)
        assert 'id="device-op"' in html and "Keep r2 as it runs" in html
        assert _head(lab["repo"]) == before


class TestTheCard:
    def test_the_preview_draws_the_diffs_what_was_kept_the_checks_and_the_document(
            self, kept):  # noqa: F811
        from modules.nsot import keep
        p = keep.preview("Lab", "r2")
        assert p["ok"] and p["changed"], p.get("error")
        before = _head(kept["repo"])
        html = _card(kept)
        assert _head(kept["repo"]) == before, "the preview committed"
        assert "What Keep changes in r2's intent" in html, html
        assert "What a deploy would send to r2, after this commit" in html
        if p["kept"]:
            assert 'data-keep="kept"' in html and all(
                k.replace("'", "&#39;") in html for k in p["kept"]), p["kept"]
        else:
            assert "Nothing: every value in it is r2's saved config's." in html
        for g in keep.checks(p, "r2"):
            assert f'data-keep-check="{g["stage"]}"' in html, g
        assert html.count('data-keep-check=') == len(keep.CHECKS) + 3
        assert 'data-keep="keep-document"' in html
        f = _form(html)
        assert (f["hash"], f["base"], f["list"]) == (p["hash"], p["base"], "Lab"), f
        assert json.loads(f["bound"]) == p["bound"]
        # The Intent editor's own checks and acknowledgement form are the editor's, not Keep's.
        assert "ie-ack-form" not in html and "the version you opened" not in html

    def test_a_keep_whose_deploy_still_sends_lines_says_so_and_records_it(
            self, kept):  # noqa: F811
        """Board D1: r2 as captured lacks its profile's two lines, so the card says the device
        will not read at intent and the button names the lines a deploy would still send; the
        confirm records that count in its commit."""
        html = _card(kept)
        assert 'data-keep="not-at-device"' in html and "will not read at intent" in html
        assert "a deploy would still send 2 lines" in html
        f = dict(_form(html), back="overview", summary="r2 is right")
        assert kept["client"].post("/v2/device/r2/keep/confirm", data=f).status_code == 200
        message = subprocess.run(["git", "-C", kept["repo"], "log", "-1", "--format=%B"],
                                 capture_output=True, text=True).stdout
        assert "Deploy-Sends: 2" in message, message

    def test_what_was_kept_from_committed_intent_is_each_named(
            self, kept, monkeypatch):  # noqa: F811
        """r2 as the host holds it keeps nothing from committed intent; a preview that kept
        something names each item (keep.preview's own words, escaped). Drawing it writes
        nothing."""
        from modules.nsot import keep
        real = keep.preview
        names = ["the VTY's access-class, which the parser does not model", "r2's 'banner'"]
        monkeypatch.setattr(keep, "preview", lambda ln, h: dict(real(ln, h), kept=names))
        before = _head(kept["repo"])
        html = _card(kept)
        listed = re.search(r'<ul class="small" data-keep="kept">(.*?)</ul>', html, re.S).group(1)
        assert re.findall(r"<li>(.*?)</li>", listed) == [n.replace("'", "&#39;") for n in names]
        assert _head(kept["repo"]) == before

    def test_once_kept_there_is_nothing_to_keep_and_only_close(self, kept):  # noqa: F811
        """Board C2: kept once, the card read again says keep.py's message and offers Close
        only."""
        f = dict(_form(_card(kept)), back="overview", summary="kept")
        assert kept["client"].post("/v2/device/r2/keep/confirm", data=f).status_code == 200
        html = _card(kept)
        assert 'data-keep="nothing"' in html and "Nothing to keep" in html
        assert "keep/confirm" not in html and "Close" in html

    def test_a_refused_keep_names_its_stage_and_its_confirm_commits_nothing(
            self, kept, monkeypatch):  # noqa: F811
        """Board D2: refused at the secrets stage, the reference named, never a value; the
        checks before it passed, it failed, the rest not reached; no confirm. A confirm posted
        anyway is refused at the same stage, and nothing is committed."""
        from modules.nsot import keep
        monkeypatch.setattr(keep, "plan", lambda *a, **k: keep._refusal(
            409, "secrets", "Not kept: r2_enable differs from the value Mercury holds.",
            refs=["r2_enable"]))
        html = _card(kept)
        assert 'data-keep="refused"' in html and "r2_enable differs" in html
        assert "keep/confirm" not in html and "Read it again" in html
        states = dict(re.findall(
            r'data-keep-check="([a-z]+)"><span class="badge[^"]*">([^<]+)<', html))
        assert states["parse"] == "pass" and states["secrets"] == "fail", states
        assert states["clear"] == "not reached" and states["validator"] == "not reached", states
        from modules.nsot import intent_edit
        before = _head(kept["repo"])
        got = kept["client"].post("/v2/device/r2/keep/confirm", data={
            "list": "Lab", "hash": "0" * 16, "base": intent_edit.open_doc("Lab", "r2")["base"],
            "summary": "anyway"})
        assert got.status_code == 409 and "r2_enable differs" in got.get_data(as_text=True)
        assert _head(kept["repo"]) == before


class TestTheConfirm:
    def test_the_confirm_commits_as_the_person_with_the_reason_and_sends_nothing(
            self, kept, monkeypatch):  # noqa: F811
        from modules import connection
        monkeypatch.setattr(connection, "with_temp_connection",
                            lambda *a, **k: pytest.fail("a device was contacted"))
        before = _head(kept["repo"])
        f = _form(_card(kept))
        f.update(back="overview", summary="r2 is right: the uplink moved")
        html = kept["client"].post("/v2/device/r2/keep/confirm", data=f).get_data(as_text=True)
        assert 'data-keep="kept-commit"' in html, html[:900]
        after = _head(kept["repo"])
        assert after != before and after[:7] in html
        message = subprocess.run(["git", "-C", kept["repo"], "log", "-1", "--format=%B"],
                                 capture_output=True, text=True).stdout
        assert "r2 is right: the uplink moved" in message and "Source: keep" in message
        assert "Actor: " in message and "Kept-From: r2@" in message

    def test_a_confirm_whose_hash_moved_commits_nothing_and_names_both(self, kept):  # noqa: F811
        before = _head(kept["repo"])
        f = _form(_card(kept))
        f.update(hash="0" * 16, summary="kept")
        got = kept["client"].post("/v2/device/r2/keep/confirm", data=f)
        html = got.get_data(as_text=True)
        assert got.status_code == 409 and 'data-keep="refused"' in html, html[:600]
        assert "moved since the preview" in html and "0" * 16 in html
        assert re.search(r'data-keep-check="moved"><span class="badge[^"]*">fail<', html)
        assert _head(kept["repo"]) == before

    def test_the_form_s_bound_parts_reach_the_confirm_and_name_what_moved(
            self, kept):  # noqa: F811
        """The confirm carries the preview's bound parts back, so a moved refusal names the part
        that moved with both values (board D3), read from what the form posted."""
        f = _form(_card(kept))
        bound = json.loads(f["bound"])
        bound["golden"] = "0" * 12
        f.update(hash="0" * 16, summary="kept", bound=json.dumps(bound))
        before = _head(kept["repo"])
        html = kept["client"].post("/v2/device/r2/keep/confirm", data=f).get_data(as_text=True)
        assert "000000000000 then" in html, html[:900]
        assert _head(kept["repo"]) == before

    def test_a_confirm_naming_no_network_is_refused(self, kept):  # noqa: F811
        before = _head(kept["repo"])
        got = kept["client"].post("/v2/device/r2/keep/confirm", data={"hash": "x", "base": "y"})
        assert got.status_code == 400 and _head(kept["repo"]) == before


class TestTheChecks:
    def test_a_preview_passes_each_and_leaves_the_confirm_s_to_it(self):
        from modules.nsot import keep
        got = keep.checks({"ok": True}, "r2")
        assert [g["state"] for g in got] == ["pass"] * len(keep.CHECKS) + ["at_apply"] * 3

    def test_the_validator_s_refusal_is_its_stage(self):
        from modules.nsot import keep
        got = {g["stage"]: g["state"] for g in keep.checks(
            {"ok": False, "refused_by": "validator", "error": "x"}, "r2")}
        assert got["validator"] == "fail" and got["clear"] == "pass", got

    def test_a_confirm_refused_by_the_hold_never_reached_the_plan(self):
        from modules.nsot import keep
        got = keep.checks({"ok": False, "stage": "busy", "error": "x"}, "r2", at_confirm=True)
        states = [g["state"] for g in got]
        assert states[:2] == ["pass", "fail"] and set(states[2:]) == {"not_reached"}, got
        assert [g["stage"] for g in got] == list(keep.STEPS[:-1])
