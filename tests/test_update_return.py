"""Return to the release that ran before this one, from the Update page (C2523;
modules/update_return.py; deploy/update/nmas-update).

Both halves against REAL git repositories, as tests/test_update_button.py drives the update:
the updater moves a real checkout back, with the gate, the restart and the health answers faked,
and the app's request is checked by the updater's own `validate`.
"""

import json
import os
import re
import time

import pytest

from tests.test_update_button import (
    _g, _gate, _local_git, _request, _updater, repos,  # noqa: F401 (the fixture)
)

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")


@pytest.fixture
def deployed(repos):  # noqa: F811
    """The checkout after two deploys, c0 then c1 then c2: it runs c2, and ran c1 before."""
    for sha in repos["shas"][1:]:
        _g(repos["work"], "merge", "-q", "--ff-only", sha)
    return repos


def _back(repos, **over):  # noqa: F811
    _c0, c1, c2 = repos["shas"]
    return _request(repos, **dict({"target": c1, "from": c2, "return": True,
                                   "acknowledged_host_steps": []}, **over))


def _ran(repos):  # noqa: F811
    return lambda repo: _g(repos["work"], "reflog", "--format=%H").split()


def _return(repos, req, gate=None, restarts=None, **kw):  # noqa: F811
    U = _updater()
    gate = gate or _gate()
    if not hasattr(gate, "deployed_shas"):
        gate.deployed_shas = _ran(repos)
    rec = U.update(U.validate(req, time.time()), repo=str(repos["work"]), gate=gate,
                   git=_local_git, unit=lambda: {"MainPID": 100},
                   restart=lambda: restarts.append(1) if restarts is not None else None,
                   health=lambda: (200, {}), sleep=lambda s: None, **kw)
    return rec


def _head(repos):  # noqa: F811
    return _g(repos["work"], "rev-parse", "HEAD")


class TestTheUpdaterGoesBackOneRelease:
    def test_it_runs_the_release_before_and_the_next_update_goes_forward_again(self, deployed):
        c1, c2 = deployed["shas"][1:]
        restarts, gate = [], _gate()
        rec = _return(deployed, _back(deployed), gate=gate, restarts=restarts)
        assert rec["outcome"] == "updated" and rec["return"] is True and restarts == [1]
        assert _head(deployed) == c1 and gate.calls["verdict"] == 1, "CI's verdict asked again"
        assert _g(deployed["work"], "symbolic-ref", "--short", "HEAD") == "main"
        rec = _return(deployed, _request(deployed, **{"from": c1}))
        assert rec["outcome"] == "updated" and "return" not in rec and _head(deployed) == c2

    def test_an_update_s_request_never_goes_back(self, deployed):
        req = _back(deployed)
        del req["return"]
        with pytest.raises(Exception, match="is not a fast-forward"):
            _return(deployed, req)
        with pytest.raises(Exception, match="is not a fast-forward"):
            _return(deployed, dict(_back(deployed), **{"return": False}))
        assert _head(deployed) == deployed["shas"][2]

    def test_a_commit_this_host_never_ran_is_refused(self, deployed):
        """Behind the running commit and on main is not enough: only what ran here."""
        c0, c1, c2 = deployed["shas"]
        gate = _gate()
        gate.deployed_shas = lambda repo: [c2, c0]
        with pytest.raises(Exception, match="is not a release this host ran before"):
            _return(deployed, _back(deployed), gate=gate)
        with pytest.raises(Exception, match="is not a release this host ran before"):
            _return(deployed, _back(deployed, target=c2), gate=gate)
        assert _head(deployed) == c2 and c1 not in gate.deployed_shas("")

    def test_a_return_forward_is_refused(self, deployed):
        c0, c1, c2 = deployed["shas"]
        _g(deployed["work"], "reset", "-q", "--hard", c1)
        with pytest.raises(Exception, match="is not behind"):
            _return(deployed, _back(deployed, target=c2, **{"from": c1}))
        assert _head(deployed) == c1

    def test_ci_failing_the_release_before_refuses_and_nothing_moves(self, deployed):
        with pytest.raises(Exception, match="CI gate does not pass"):
            _return(deployed, _back(deployed), gate=_gate(verdict=1))
        assert _head(deployed) == deployed["shas"][2]

    def test_a_running_sdn_loop_refuses_it_as_it_does_an_update(self, deployed):
        with pytest.raises(Exception, match="an SDN loop runs on Lab"):
            _return(deployed, _back(deployed), loops=lambda: ["Lab"])
        assert _head(deployed) == deployed["shas"][2]

    def test_a_release_before_that_does_not_come_up_puts_this_one_back(self, deployed):
        _c0, c1, c2 = deployed["shas"]
        rec = _return(deployed, _back(deployed), gate=_gate(up={c1: False}))
        assert rec["outcome"] == "rolled_back" and _head(deployed) == c2

    def test_the_steps_of_the_release_left_are_the_ones_asked_about(self, deployed):
        c0, c1, c2 = deployed["shas"]
        with pytest.raises(Exception, match="install python3-foo on the host"):
            _return(deployed, _back(deployed, target=c0))
        rec = _return(deployed, _back(deployed, target=c0, acknowledged_host_steps=[c1]))
        assert rec["outcome"] == "updated" and _head(deployed) == c0

    def test_return_is_a_yes_or_no_and_nothing_else_is_read(self, deployed):
        with pytest.raises(Exception, match="the request's return is not a bool"):
            _updater().validate(_back(deployed, **{"return": "yes"}), time.time())


def _row(frm, to, at, **over):
    return dict({"outcome": "updated", "from": frm, "to": to, "ended_at": at}, **over)


A, B, C = "a" * 40, "b" * 40, "c" * 40


class TestWhichReleaseRanBefore:
    def _of(self, running, updater=(), audit=()):
        from modules import update_return
        return update_return.previous(running, list(updater), list(audit)).get("sha", "")

    def _audit(self, frm, to, at, **over):
        return dict({"exit": 0, "from": frm, "to": to, "restart_issued_at": at, "ended_at": at,
                     "user": "op"}, **over)

    def test_it_is_the_newest_record_of_this_one_by_either_route(self):
        upd = _row(A, C, "2026-12-01T10:00:00Z")
        term = self._audit(B, C, "2026-12-02T10:00:00.000Z")
        assert self._of(C, [upd]) == A and self._of(C, [], [term]) == B
        assert self._of(C, [upd], [term]) == B

    def test_a_redeploy_of_the_same_release_hides_nothing(self):
        assert self._of(C, [], [self._audit(B, C, "2026-12-01T10:00:00Z"),
                                self._audit(C, C, "2026-12-02T10:00:00Z")]) == B

    def test_after_a_return_there_is_none(self):
        left = _row(A, B, "2026-12-01T10:00:00Z")
        back = _row(C, B, "2026-12-03T10:00:00Z", **{"return": True})
        assert self._of(B, [left, back]) == ""
        assert self._of(B, [left], [self._audit(C, B, "2026-12-03T10:00:00Z",
                                                gate="revert")]) == ""

    def test_what_ended_without_moving_names_none(self):
        assert self._of(C, [_row(B, C, "2026-12-01T10:00:00Z", outcome="refused")]) == ""
        assert self._of(C, [_row(B, C, "2026-12-01T10:00:00Z", outcome="rolled_back")]) == ""
        assert self._of(C, [_row("short", C, "2026-12-01T10:00:00Z")]) == ""
        assert self._of("", [_row(B, "", "2026-12-01T10:00:00Z")]) == ""


SCHEMA = "modules/settings_schema.py"


@pytest.fixture
def released(tmp_path, monkeypatch):
    """The app's side: a checkout with two releases, the second running, the settings' shape in
    each, and the writers pointed at the test's own folder."""
    import subprocess

    from modules import update_op

    work = tmp_path / "app"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    (work / "modules").mkdir()
    shas = []
    for i, (msg, version) in enumerate([("the one before", 1), ("the one running", 1)]):
        (work / SCHEMA).write_text(f"SCHEMA_VERSION = {version}\n# {i}\n")
        _g(work, "add", "-A")
        _g(work, "commit", "-q", "-m", msg)
        shas.append(_g(work, "rev-parse", "HEAD"))
    for name in ("requests", "staging"):
        monkeypatch.setattr(update_op, f"{'REQUEST' if name == 'requests' else 'STAGING'}_DIR",
                            str(tmp_path / name))
    monkeypatch.setattr(update_op, "AUDIT", str(tmp_path / "audit.jsonl"))
    return {"work": work, "shas": shas, "requests": tmp_path / "requests"}


def _kw(released, **over):
    before, running = released["shas"]
    return dict({"running": running, "root": str(released["work"]),
                 "back": {"sha": before, "running": running, "at": "2026-12-01T10:00:00Z"},
                 "install": {"state": "ok"}, "pending_now": [], "now_outcome": {}, "holder": "",
                 "waiting": {}, "operations": [], "loops": [], "kit": "",
                 "gates_run": {"sdn_loop", "smoke", "return"}}, **over)


class TestTheAppsHalf:
    def test_a_no_change_window_never_holds_a_return(self, released, monkeypatch):
        """C1681: a window holds an update; a return puts a bad release right."""
        from modules import change_windows, update_return
        monkeypatch.setattr(change_windows, "holding", lambda *a, **k: {
            "start": "00:00", "end": "23:59", "reason": "a freeze"})
        p = update_return.plan(**_kw(released))
        assert p["selectable"], p["why_not"]
        assert update_return.request(p["hash"], [], "p@example.invalid", **_kw(released))["ok"]

    def test_the_preview_names_what_is_left_and_its_request_is_the_updater_s(self, released):
        from modules import update_return

        p = update_return.plan(**_kw(released))
        assert p["selectable"], p["why_not"]
        assert [c["subject"] for c in p["facts"]["commits"]] == ["the one running"]
        got = update_return.request(p["hash"], [], "person@example.invalid", **_kw(released))
        assert got["ok"], got
        (name,) = os.listdir(released["requests"])
        doc = json.loads((released["requests"] / name).read_text())
        assert doc["return"] is True and [doc["target"], doc["from"]] == released["shas"]
        assert _updater().validate(doc, time.time()) == doc, "the seam, both halves"

    @pytest.mark.parametrize("over, words", [
        ({"gates_run": {"sdn_loop", "smoke"}}, "the installed updater can return to a release"),
        ({"loops": ["Lab"]}, "the restart would stop it"),
        ({"holder": "a terminal deploy holds it"}, "a terminal deploy holds it"),
        ({"back": {}}, "no deploy record names the release"),
        ({"kit": "a laptop kit updates by its own installer"}, "a laptop kit")])
    def test_each_refusal_is_a_gate_by_name_and_writes_nothing(self, released, over, words):
        from modules import update_return

        p = update_return.plan(**_kw(released, **over))
        assert not p["selectable"] and words in p["why_not"], p["why_not"]
        got = update_return.request(p["hash"], [], "person@example.invalid",
                                    **_kw(released, **over))
        assert not got["ok"] and not os.path.exists(released["requests"])

    def test_settings_moved_to_another_shape_refuse_it_naming_both(self, released):
        from modules import update_return

        (released["work"] / SCHEMA).write_text("SCHEMA_VERSION = 2\n")
        _g(released["work"], "commit", "-qam", "migrated")
        running = _g(released["work"], "rev-parse", "HEAD")
        p = update_return.plan(**_kw(released, running=running))
        assert "version 1 then and 2 now" in p["why_not"]

    def test_local_changes_a_moved_preview_and_an_unticked_step_refuse(self, released):
        from modules import update_return

        work = released["work"]
        p = update_return.plan(**_kw(released))
        got = update_return.request("0" * 16, [], "person@example.invalid", **_kw(released))
        assert not got["ok"] and "has changed" in got["reason"]
        assert "no verified person" in update_return.request(p["hash"], [], "",
                                                              **_kw(released))["reason"]
        (work / SCHEMA).write_text("SCHEMA_VERSION = 1\n# edited\n")
        assert SCHEMA in update_return.plan(**_kw(released))["why_not"]
        _g(work, "commit", "-qam", "more\n\nHost-Step-After: install foo on the host")
        running = _g(work, "rev-parse", "HEAD")
        kw = _kw(released, running=running)
        p = update_return.plan(**kw)
        got = update_return.request(p["hash"], [], "person@example.invalid", **kw)
        assert not got["ok"] and "install foo on the host" in got["reason"]
        assert not os.path.exists(released["requests"])
        assert update_return.request(p["hash"], [running], "person@example.invalid", **kw)["ok"]


def _page(released, monkeypatch):
    """The Update page with a release before this one, its preview read from `released`."""
    import app as A
    from modules import update_return
    from routes import health

    real = update_return.plan
    monkeypatch.setattr(health, "_COMMIT", released["shas"][1])
    monkeypatch.setattr(update_return, "previous", lambda running, *a: {
        "sha": released["shas"][0], "running": running, "at": "2026-12-01T10:00:00Z"})
    monkeypatch.setattr(update_return, "plan", lambda **kw: real(**_kw(released, **kw)))
    return dict(released, client=A.app.test_client())


@pytest.fixture
def page(released, monkeypatch):
    """`_page` for the cards tests/test_confirm_buttons_drawn.py draws."""
    return _page(released, monkeypatch)


class TestThePage:
    def test_the_button_previews_and_the_confirm_is_followed(self, released, monkeypatch):
        page = _page(released, monkeypatch)
        before = page["shas"][0]
        html = page["client"].get("/v2/update").get_data(as_text=True)
        assert f"Return to {before[:10]}…" in html and 'hx-get="/update/return' in html
        html = page["client"].get("/update/return").get_data(as_text=True)
        assert "the one running" in html and "No network device is touched" in html
        digest = re.search(r'"hash": "([0-9a-f]{16})"', html.replace("&#34;", '"')).group(1)
        r = page["client"].post("/update/return/confirm", data={"hash": digest})
        html = r.get_data(as_text=True)
        assert r.status_code == 202, html
        (name,) = os.listdir(page["requests"])
        doc = json.loads((page["requests"] / name).read_text())
        assert doc["requested_by"] == "test-person@example.invalid" and doc["return"] is True
        assert f'data-follow-id="{doc["id"]}"' in html and f'data-target="{before}"' in html
        # Once the updater has done it, the page says the last update was a return.
        row = dict(_row(page["shas"][1], before, "2026-12-01T10:00:00Z"), **{
            k: doc[k] for k in ("id", "return")})
        monkeypatch.setattr("modules.update_op.last_update",
                            lambda **kw: {"state": "ok", "value": row})
        html = page["client"].get("/v2/update").get_data(as_text=True)
        assert "A return to the release that ran before: updated" in html

    def test_a_refusal_is_drawn_in_the_card_with_its_reason(self, released, monkeypatch):
        page = _page(released, monkeypatch)
        r = page["client"].post("/update/return/confirm", data={"hash": "0" * 16})
        html = r.get_data(as_text=True)
        assert r.status_code == 409 and "has changed" in html and 'id="update-return"' in html
        assert not os.path.exists(page["requests"])

    def test_with_no_release_before_the_card_is_not_drawn(self, released, monkeypatch):
        page = _page(released, monkeypatch)
        from modules import update_return

        monkeypatch.setattr(update_return, "previous", lambda running, *a: {})
        html = page["client"].get("/v2/update").get_data(as_text=True)
        assert 'id="update-return"' not in html and 'id="update-panel"' in html
        r = page["client"].post("/update/return/confirm", data={"hash": "0" * 16})
        assert r.status_code == 409 and not os.path.exists(page["requests"])
