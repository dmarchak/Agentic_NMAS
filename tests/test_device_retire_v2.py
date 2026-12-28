"""The device page's Retire, on v2 (7.3; the device-actions canvas, board 12, signed off
2026-10-03 with the change asked: what is GENERATED is dropped at its next regeneration and
the result says so; what SURVIVES is named with how it is removed), and a retired device's
address showing its retired record (C185, the flagged choice agreed).

On test_retire_screen's world (r4 and r5 in the list 'Lab': a real repository, CSV, manifest
and credential store; NetBox holding r5 as device 9, created by hand). The plan is
`retire.plan`, the apply `retire.apply` with the export log as the break-glass basis, the
ones `/retire/*` use:

- the menu row runs here, and the menu says every action does;
- the card: the reason, the steps in order (the row last), the generated (the heartbeat rule;
  the scrape targets where a target directory is set) with when each drops, what survives
  with how each is removed (NetBox, Oxidized's row, a hand-built panel), what it leaves
  unchanged, the checks; with no export holding r5's credential it is refused and points at
  Credentials; a preview writes nothing; an empty reason offers no confirm;
- the confirm carries its list and retires as the person; the result says what was done, what
  was dropped (the targets read back) and what is still to remove; the device's address then
  shows its retired record; a plan that moved does nothing; no list or no hash refused;
- `targets_after` reads the files back (dropped, still, not managed); `retired_record` matches
  the trailer exactly;
- in a real browser, from the menu to the result, then the address showing the record.
"""

import html as html_mod
import json
import os
import re

import pytest

from modules.nsot.approval import unrevoked_templates as _LIVE_APPROVALS
from tests.conftest import TEST_PERSON
from tests.test_retire_screen import REASON, _export, _state, screen  # noqa: F401
from tests.test_retire import world  # noqa: F401


@pytest.fixture
def page(screen, monkeypatch):  # noqa: F811
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    return screen


@pytest.fixture
def exported(page):
    _export(page)
    return page


def _get(lab, url):
    r = lab["client"].get(url)
    return r, r.get_data(as_text=True)


def _vals(card):
    m = re.search(r"hx-vals='([^']*)'", card[card.index("op-confirm"):])
    return json.loads(html_mod.unescape(m.group(1)))


def _part(card, title):
    start = card.index(f"<h3>{title}</h3>")
    nxt = card.find('<div class="op-part">', start)
    return card[start:nxt if nxt > 0 else len(card)]


def _card(lab, reason=REASON):
    from urllib.parse import quote
    return _get(lab, f"/v2/device/r5/retire?reason={quote(reason)}")


def _targets(monkeypatch, tmp_path, devices):
    """A target directory, and a generation naming *devices* (what the keeper would write)."""
    from modules import prometheus_targets as PT
    d = tmp_path / "targets"
    d.mkdir(exist_ok=True)
    monkeypatch.setattr(PT, "target_dir", lambda *_a: str(d))
    monkeypatch.setattr(PT, "_record_path", lambda *_a: str(tmp_path / "targets-record.json"))
    groups = [{"targets": [ip], "labels": {"device": h}} for h, ip in devices]
    monkeypatch.setattr(PT, "generate", lambda *_a: {
        "files": {"nmas-snmp-all.json": groups}, "devices": len(groups), "inventory": 2,
        "notes": [], "excluded": {}})
    return d


class TestTheMenu:
    def test_the_row_runs_here_and_every_action_does(self, page):
        kept = _state(page)
        _r, body = _get(page, "/v2/device/r5")
        menu = body[body.index('role="menu"'):body.index('class="tabs"')]
        assert 'hx-get="/v2/device/r5/retire?back=overview&amp;list=Lab"' in menu
        # The row pressed (C2364): it opens the retire card in place.
        r, card = _get(page, "/v2/device/r5/retire?back=overview&list=Lab")
        assert r.status_code == 200 and "Retire r5 from management" in card
        assert "manage_device" not in menu and "/manage/" not in menu
        # The menu holds items only (the operator, 2026-11-11): its general explanation is
        # the manual's Actions section, opened by the (i) beside the menu.
        assert "Every action runs here." not in menu
        _r, body = _get(page, "/v2/device/r5?op=retire")
        assert "Retire r5 from management" in body[body.index('id="tab-body"'):]
        assert _state(page) == kept, "drawing the menu or the retire card wrote"

    def test_the_page_opened_to_retire_plans_once_it_has_drawn(self, page, monkeypatch):
        """C3166: Retire's plan asks NetBox, Kea and Prometheus, so the device page opened with
        `?op=retire` plans nothing: it draws the card's starting slot, whose own request (once
        the page has drawn) plans once and draws the plan with the reason the address carried."""
        from modules.nsot import retire

        plans = []
        real = retire.plan

        def counted(*a, **k):
            plans.append(a)
            return real(*a, **k)
        monkeypatch.setattr(retire, "plan", counted)
        _r, body = _get(page, "/v2/device/r5?op=retire&reason=decommissioned")
        assert plans == []
        slot = body[body.index('id="device-op"') - 60:]
        slot = slot[:slot.index("</section>")]
        assert 'hx-trigger="load"' in slot and 'aria-busy="true"' in slot
        url = html_mod.unescape(re.search(r'hx-get="([^"]+)"', slot).group(1))
        assert url.startswith("/v2/device/r5/retire?") and "list=Lab" in url, url
        assert "reason=decommissioned" in url, url
        _r, card = _get(page, url)
        assert len(plans) == 1 and plans[0][1:] == ("r5", "decommissioned"), plans
        assert "What Retire does" in card and "Nothing is sent to r5" in _words(card)
        assert 'value="decommissioned"' in card and 'hx-trigger="load"' not in card


def _words(html: str) -> str:
    """*html* as a person reads it: tags dropped, entities read, spaces folded."""
    return " ".join(html_mod.unescape(re.sub(r"<[^>]+>", " ", html)).split())


class TestRetireSaysWhatItDoes:
    """C2992 (the operator, the Lab 9 sitting, 2026-11-10: Retire… offered on an observe-only
    device, "the button should say what it does"): the row and the card's first part say that
    nothing is sent to the device, what changes in Mercury's records and in NetBox's record,
    and what survives and where, before anything is pressed."""

    def _observe(self, monkeypatch):
        """r5 as an observe-only device: its inventory row's mark, as NetBox's context sets it."""
        import routes.device_v2 as D
        real = D._device_or_404

        def marked(name):
            found, refusal = real(name)
            if found is not None:
                found = (found[0], dict(found[1], _management="observe",
                                        _management_from="the device's local config context"))
            return found, refusal
        monkeypatch.setattr(D, "_device_or_404", marked)

    @staticmethod
    def _no_session(monkeypatch):
        """Any session to a device fails the test: Retire's words are that none is opened."""
        monkeypatch.setattr("modules.connection.open_ssh", lambda *a, **kw: pytest.fail(
            "Retire opened a session to a device"))

    def _retire(self, lab):
        """Retire… pressed and confirmed: the card's own confirm, posted as the card sends it.
        The retire commit's message, read from the repository."""
        _r, card = _card(lab)
        r = lab["client"].post("/v2/device/r5/retire/confirm", data=_vals(card))
        assert r.status_code == 200 and "r5 is retired" in r.get_data(as_text=True)
        return lab["R"].git(lab["repo"], "log", "-1", "--format=%B")[1]

    def test_the_row_says_it_sends_nothing_and_what_it_changes(self, exported, monkeypatch):
        page = exported
        self._no_session(monkeypatch)
        _r, body = _get(page, "/v2/device/r5")
        menu = html_mod.unescape(body[body.index('role="menu"'):body.index('class="tabs"')])
        row = menu[menu.index('data-op="retire"'):]
        row = row[:row.index("</a>")]
        assert ('title="Sends nothing to r5: takes it out of management in Mercury\'s records '
                "and, where NetBox writes are on, in NetBox's record of it. Its preview lists "
                'every change, and what survives and where, before anything is done."') in row
        assert row.endswith(">Retire…"), "the row's name stays Retire…: its words are its hover"
        assert "Retire… is offered" not in menu, "a managed device's menu needs no such note"
        # Pressed and confirmed, it does what the row said: Mercury's records change (the
        # retire commit, and the address then shows the retired record), and no session to
        # any device was opened on the way (`_no_session` would have failed the test).
        message = self._retire(exported)
        assert "Retired-Device: r5" in message and f"Actor: {TEST_PERSON}" in message
        assert "Its record" in _get(exported, "/v2/device/r5")[1]

    def test_the_card_leads_with_what_it_does_from_the_plan(self, exported):
        before = _state(exported)
        _r, card = _card(exported)
        assert card.index("<h3>What Retire does</h3>") < card.index("<h3>Why</h3>")
        does = _words(_part(card, "What Retire does"))
        assert ("Nothing is sent to r5. No session is opened to it and its running "
                "configuration is not changed.") in does
        assert "In Mercury's records: r5 leaves Lab's inventory" in does
        steps = re.findall(r"<li>(.*?)</li>", _part(card, "What retire changes, in order"))
        todo = sum(1 for s in steps if "(already done)" not in s)
        assert f"({todo} step{'s' if todo != 1 else ''} to do, listed in order below)" in does
        # NetBox's record, in the plan's own words: this world's NetBox writes are off, so
        # the record is not changed, and the card says that, not that it is.
        assert "In NetBox's record of it: nothing to change in NetBox's record" in does
        assert "NetBox device 9 is NOT set to Decommissioning or renamed: NetBox writes are " \
            "off here" in does
        assert ".." not in does
        assert ("What survives, and where: its intent and saved config (host_vars/r5.yml, "
                "golden/r5.cfg) leave Lab's working tree and stay in its repository's "
                "history, in the parent of the retire commit; its credential survives only "
                "in the emergency access backup") in does
        assert _state(exported) == before, "a preview writes nothing"

    def test_netbox_s_record_is_said_as_the_plan_changes_it(self, exported, monkeypatch):
        """With NetBox writes on the plan sets the record to Decommissioning and renames it:
        the card's first part says so in the plan's words."""
        from modules import device_actions
        from tests.v2_card_models import spying
        with spying(device_actions, "retire_card") as calls:
            _card(exported)
        args = calls[-1][0]
        plan = dict(args[4])
        step = ("set NetBox device 9 to Decommissioning and rename it r5-retired-9, through "
                "Mercury's NetBox write gate with its before recorded, then read back")
        plan["steps"] = [dict(s, what=step, done=False) if s.get("key") == "netbox_record"
                         else s for s in plan["steps"]]
        plan["not_doing"] = [n for n in plan["not_doing"] if not n.startswith("NetBox device 9 "
                                                                              "is NOT")]
        assert any(s.get("key") == "netbox_record" for s in plan["steps"]), "the plan's step"
        c = device_actions.retire_card(*args[:4], plan)
        assert c["netbox"]["what"] == step
        assert not any("is NOT set" in n for n in c["netbox"]["not_done"])

    def test_on_an_observe_device_the_menu_and_the_card_say_why_it_is_offered(
            self, exported, monkeypatch):
        self._observe(monkeypatch)
        self._no_session(monkeypatch)
        _r, card = _card(exported)
        does = _words(_part(card, "What Retire does"))
        assert ("Nothing is sent to r5. No session is opened to it and its running "
                "configuration is not changed. r5 is observe (the device's local config "
                "context): Retire is offered all the same, because it changes records and "
                "never the device.") in does
        _r, body = _get(exported, "/v2/device/r5")
        # Premise corrected (C3127: "a status notice is a banner, not menu text"): the state
        # is said in the banner under the device's name, where it said it in the menu.
        said = ("r5 is observe (the device's local config context): nothing that changes it "
                "is offered. Retire… is offered: it sends nothing to r5, and changes Mercury's "
                "records and, where NetBox writes are on, NetBox's record of it.")
        menu = _words(body[body.index('role="menu"'):body.index('id="device-held"')])
        banner = _words(body[body.index('id="device-held"'):body.index('class="tabs"')])
        assert said in banner and said not in menu, (banner, menu)
        _r, held = _get(exported, "/v2/device/r5/held")
        assert said in _words(held), "the region redraws with it"
        # And it is true of an observe-only device: confirmed, it retires in Mercury's
        # records with no session opened to it.
        assert "Retired-Device: r5" in self._retire(exported)


class TestTheCard:
    def test_steps_generated_survives_and_a_preview_writes_nothing(self, exported, monkeypatch,
                                                                    tmp_path):
        _targets(monkeypatch, tmp_path, [("r4", "192.0.2.14"), ("r5", "192.0.2.15")])
        before = _state(exported)
        r, card = _card(exported)
        assert r.status_code == 200 and "default-src" in r.headers.get(
            "Content-Security-Policy", "")
        steps = re.findall(r"<li>(.*?)</li>", _part(card, "What retire changes, in order"))
        assert steps[-1].startswith("delete the CSV row"), "the row goes last"
        assert any("one commit: remove host_vars/r5.yml, golden/r5.cfg" in s for s in steps)
        gen = _part(card, "Generated, so dropped")
        assert "Prometheus&#39;s scrape targets" in gen and "drops it at its next run" in gen
        assert "Its Grafana heartbeat rule" in gen
        survives = _part(card, "What survives")
        assert "The NetBox device 9" in survives and "delete it in NetBox" in survives
        assert "Oxidized" not in survives, "Oxidized is retired (Phase 3)"
        assert "removed in Grafana" in survives
        assert "Its credential survives ONLY in the emergency access backup" in survives
        unchanged = _part(card, "Not changed")
        assert "running configuration is not changed" in unchanged
        assert "NetBox device 9 is KEPT" not in unchanged, "said once, under What survives"
        vals = _vals(card)
        assert vals["list"] == "Lab" and vals["reason"] == REASON and vals["hash"]
        assert _state(exported) == before, "a preview writes nothing"

    def test_without_an_export_it_is_refused_and_points_at_credentials(self, page):
        _r, card = _card(page)
        assert "op-confirm" not in card
        assert "Refused until the emergency access backup holds r5" in card
        assert 'href="/v2/credentials?list=Lab&amp;open=export"' in card
        _pressed_anyway(page, REASON)

    def test_an_empty_reason_offers_no_confirm(self, exported):
        _r, card = _card(exported, reason="")
        assert "op-confirm" not in card and "a reason is given" in card
        _pressed_anyway(exported, "")


def _pressed_anyway(lab, reason):
    """The confirm the card withholds, posted anyway with the plan's own hash: refused, and
    nothing in the list's folder or the settings moves."""
    from modules.nsot import retire as retire_op
    planned = retire_op.plan("Lab", "r5", reason)
    before = _state(lab)
    out = lab["client"].post("/v2/device/r5/retire/confirm", data={
        "list": "Lab", "hash": planned["hash"], "reason": reason}).get_data(as_text=True)
    assert "r5 is retired" not in out, out[:600]
    assert _state(lab) == before, "a refused retire wrote"


class TestTheConfirm:
    def test_it_retires_as_the_person_and_the_address_shows_the_record(self, exported,
                                                                       monkeypatch, tmp_path):
        d = _targets(monkeypatch, tmp_path, [("r4", "192.0.2.14")])
        _r, card = _card(exported)
        r = exported["client"].post("/v2/device/r5/retire/confirm", data=_vals(card))
        out = r.get_data(as_text=True)
        assert r.status_code == 200 and "r5 is retired" in out and "op-ok" in out, out[:600]
        dropped = _part(out, "Dropped")
        assert "Prometheus&#39;s targets were regenerated without r5 (read back at" in dropped
        assert "heartbeat rule" in dropped
        assert "Oxidized" not in _part(out, "Still to remove")
        assert "this address shows its retired record" in out and "Back to Devices" in out
        # THE stepper (the one stepper, 2026-10-12): every step of the plan, done.
        steps = re.findall(r'<li class="run-step run-step-([a-z_]+)" data-step="([a-z_]+)"', out)
        assert steps and {s for s, _k in steps} == {"done"}, steps
        assert [k for _s, k in steps][-1] == "row" and out.count("data-run-stepper") == 1
        assert json.loads((d / "nmas-snmp-all.json").read_text())[0]["labels"]["device"] == "r4"
        msg = exported["R"].git(exported["repo"], "log", "-1", "--format=%B")[1]
        assert "Retired-Device: r5" in msg and f"Actor: {TEST_PERSON}" in msg
        r, page_html = _get(exported, "/v2/device/r5")
        assert r.status_code == 200 and "Its record" in page_html
        # By display name (board E2a); the record keeps the identity.
        assert f"Retired by {TEST_PERSON.split('@')[0]}" in page_html and REASON in page_html
        assert f"Retired by {TEST_PERSON}" not in page_html, "the identity is never the words"
        # C1300: how the person was established, as History says it (a verified sign-in
        # says nothing more), never the trailer's raw word.
        said = page_html[page_html.find("Retired by"):][:300]
        trailer = re.search(r"^Actor-Verified: (\S+)$", msg, re.M).group(1)
        assert ("(access)" not in said and "(none)" not in said
                and f"({trailer})" not in said), (trailer, said)
        assert {"none": "(not verified)", "access": f"Retired by "
                f"{TEST_PERSON.split('@')[0]}: &ldquo;"}.get(trailer, "") in said, (trailer, said)
        head = exported["R"].git(exported["repo"], "rev-parse", "HEAD")[1]
        assert head[:12] in page_html
        assert "/v2/history?device=r5" in page_html.replace("&amp;", "&")
        # C1301: the retire commit links its own row in History, as the board draws it.
        link = re.search(r'Commit <a class="mono" href="([^"]+)"[^>]*>([0-9a-f]{12})</a>',
                         page_html)
        assert link and link.group(2) == head[:12], page_html[page_html.find("Retired by"):][:400]
        assert f"commit={head.strip()}" in link.group(1).replace("&amp;", "&"), link.group(1)

    def test_an_open_page_s_regions_reload_it_into_the_retired_view(self, exported,
                                                                   monkeypatch, tmp_path):
        """C1418 (Lab 8 step 1, r6): a page left open while its device was retired kept asking
        for its regions and drew "Couldn't load this view" until reloaded. A region asked as
        htmx asks, for a RETIRED device, now answers HX-Refresh; one for a name nothing ever
        held still says it could not be found."""
        _targets(monkeypatch, tmp_path, [("r4", "192.0.2.14")])
        _r, card = _card(exported)
        assert exported["client"].post("/v2/device/r5/retire/confirm",
                                       data=_vals(card)).status_code == 200
        for region in ("status", "overview", "actions"):
            r = exported["client"].get(f"/v2/device/r5/{region}",
                                       headers={"HX-Request": "true"})
            assert r.status_code == 200 and r.headers.get("HX-Refresh") == "true", \
                (region, r.status_code, dict(r.headers))
            assert r.headers.get("Content-Security-Policy"), "the strict policy on every answer"
        plain = exported["client"].get("/v2/device/r5/status")
        assert "HX-Refresh" not in plain.headers, "only an htmx region asks the page to reload"
        never = exported["client"].get("/v2/device/nosuch9/status", headers={"HX-Request": "true"})
        assert never.status_code == 404 and "HX-Refresh" not in never.headers

    def test_a_plan_that_moved_does_nothing(self, exported):
        _r, card = _card(exported)
        vals = dict(_vals(card), hash="0" * 16)
        before = _state(exported)
        out = exported["client"].post("/v2/device/r5/retire/confirm",
                                      data=vals).get_data(as_text=True)
        assert "op-ok" not in out and "the plan changed since you confirmed it" in out
        assert "data-run-stepper" not in out, "nothing ran: no steps drawn"
        assert _state(exported) == before

    @pytest.mark.parametrize("drop, said", [("list", "names no list"),
                                            ("hash", "carried no plan")])
    def test_a_confirm_without_its_list_or_hash_is_refused(self, exported, drop, said):
        _r, card = _card(exported)
        vals = dict(_vals(card))
        vals.pop(drop)
        before = _state(exported)
        r = exported["client"].post("/v2/device/r5/retire/confirm", data=vals)
        assert r.status_code == 400 and said in r.get_data(as_text=True)
        assert _state(exported) == before


def test_a_free_device_draws_the_card_again(exported):
    kept = _state(exported)
    _r, out = _get(exported, "/v2/device/r5/when-free?op=retire&back=history")
    assert "Retire r5 from management" in out and 'id="device-op"' in out
    assert _state(exported) == kept, "drawing the card again wrote"


def test_a_held_card_keeps_the_reason_typed_when_it_reads_again(exported):
    """C515 (the throwaway session's STOP 8): the card re-planned with "Reason: none given"
    after a reason was typed. A held card re-read itself through a URL frozen with the
    reason of its last plan; it sends its FORM now (C473's shape), so what is typed survives."""
    import os
    src = open(os.path.join(os.path.dirname(__file__), "..", "templates", "v2", "_retire.html"),
               encoding="utf-8").read()
    (held,) = [l for l in src.splitlines() if "when_free" in l and "op='retire'" in l]
    assert 'hx-include="find .op-form"' in held and "reason=" not in held, held
    kept = _state(exported)
    _r, out = _get(exported, "/v2/device/r5/when-free?op=retire&back=history"
                             "&reason=returned+to+the+provider")
    assert 'value="returned to the provider"' in out
    assert _state(exported) == kept, "the held card reading again wrote"


class TestARevokedApprovalIsNotSaidToStay:
    """C955 (C936's sibling): the card listed every template carrying an approvals record,
    revoked or not (`approval.approved_templates`), so a revoked template was said to "stay
    approved" under What survives. Only a live approval stays (`approval.unrevoked_templates`).
    A real approve of r5's template against r5's real capture, then a real revoke."""

    REL = "cisco_iosxe/base.j2"

    def test_approved_it_survives_revoked_it_is_not_said(self, exported, monkeypatch):
        from modules.nsot import approval
        from tests.test_template_approval import _commit_approvals, _config

        # The world lists one approval by hand; here the record is real.
        monkeypatch.setattr(approval, "unrevoked_templates", _LIVE_APPROVALS)
        repo = exported["repo"]
        got = approval.approve(repo, self.REL, [{"device": "r5", "platform": "cisco_iosxe",
                                                 "running_config": _config("r5")}],
                               actor="approver@example.invalid")
        assert got["ok"], got.get("error")
        _commit_approvals(repo)
        _r, card = _card(exported)
        assert f"The approval of {self.REL}" in _part(card, "What survives"), \
            "the control: a live approval is said to stay"
        assert approval.revoke(repo, self.REL, reason="a defect found in its evidence",
                               actor="approver@example.invalid")["ok"]
        _commit_approvals(repo)
        with open(approval.approvals_path(repo), encoding="utf-8") as fh:
            assert json.load(fh)[self.REL]["revoked"], "the tombstone is in the record"
        _r, card = _card(exported)
        assert self.REL not in card, "a revoked template is said to stay approved"
        assert "op-confirm" in card, "the retirement is still confirmable"


class TestTheReadBack:
    def test_targets_after_says_dropped_still_or_not_managed(self, monkeypatch, tmp_path):
        from modules import prometheus_targets as PT
        from modules.nsot import retire as RT
        monkeypatch.setattr(PT, "target_dir", lambda *_a: "")
        assert RT.targets_after("r5", "192.0.2.15")["state"] == "not_managed"
        _targets(monkeypatch, tmp_path, [("r4", "192.0.2.14")])
        assert RT.targets_after("r5", "192.0.2.15")["state"] == "dropped"
        _targets(monkeypatch, tmp_path, [("r4", "192.0.2.14"), ("r5", "192.0.2.15")])
        got = RT.targets_after("r5", "192.0.2.15")
        assert got["state"] == "still" and "nmas-snmp-all.json" in got["statement"]
        monkeypatch.setattr(PT, "generate", lambda *_a: (_ for _ in ()).throw(OSError("disk")))
        assert RT.targets_after("r5", "192.0.2.15")["state"] == "failed"

    def test_a_retirement_that_stopped_draws_where_on_the_stepper(self):
        """The one stepper (2026-10-12): already done, done by this run, failed with its error,
        not reached; a refusal before any step draws none."""
        from modules.nsot import retire as RT
        plan = {"steps": [{"key": "override", "what": "no override", "done": True},
                          {"key": "commit", "what": "one commit", "done": False},
                          {"key": "legacy", "what": "delete the file", "done": False},
                          {"key": "row", "what": "delete the row", "done": False}]}
        out = {"ok": False, "failed_at": "legacy", "error": "disk full", "done": ["commit"]}
        run = RT.result_run("r5", out, plan)
        (row,) = run["rows"]
        assert [(s["key"], s["state"]) for s in row["steps"]] == [
            ("override", "done"), ("commit", "done"), ("legacy", "failed"),
            ("row", "not_reached")]
        assert row["group"] == "failed"
        # C3163: its stages, each the plan's steps under it; one with none is left out.
        assert [(g["name"], g["state"], g["sentence"]) for g in run["stages"]] == [
            ("Credentials", "done", "Nothing to do"),
            ("Intent", "done", "1 done now"),
            ("Monitoring", "failed", "Stopped at Legacy file deleted: disk full"),
            ("Done", "not_reached", "Not reached: the run stopped before it")]
        # Why it stopped is read once: in the stage's sentence, not again on its step.
        (failed,) = run["stages"][2]["steps"]
        assert (failed["said"], failed["note"]) == ("", "")
        assert (run["stage_at"], run["stage_of"]) == (3, 4)
        assert RT.result_run("r5", {"ok": False, "error": "break-glass: x"}, plan) is None

    def test_retired_record_matches_the_trailer_exactly(self, world):  # noqa: F811
        from modules.nsot import retire as RT
        R, repo = world["R"], world["repo"]
        with open(os.path.join(repo, "note.txt"), "w") as fh:
            fh.write("x\n")
        R.git(repo, "add", "note.txt")
        R.git(repo, "commit", "-q", "-m", "retire: r55\n\nRetired-Device: r55\nActor: a@b\n"
                                          "Reason: gone")
        assert RT.retired_record(repo, "r5") is None, "r55's retirement is not r5's"
        rec = RT.retired_record(repo, "r55")
        assert rec["reason"] == "gone" and rec["actor"] == "a@b"


#: The card, and htmx at rest (a swapped-in control binds while it settles).
CARD = "document.querySelector('#device-op')"
SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"


class TestInARealBrowser:
    def test_the_result_stays_until_it_is_closed_then_the_retired_record(self, exported):
        """C4592: the result is what still has to be removed, and it was gone within 0.3 s of
        the press: the regions behind it, asked again as the device left, answer "reload the
        page" (C1418), and the page reloaded over the card. It now waits for the card to be
        closed; the address then shows the retired record."""
        from tests import browser

        if not browser.available()[0]:
            pytest.skip(browser.available()[1])
        import app as A
        with browser.Served(A.app) as srv, browser.Browser() as b:
            b.go(srv.url("/v2/device/r5"))
            b.wait_for("return !!window.Alpine && window.NMAS && "
                       f"NMAS.live().state === 'connected' && {SETTLED}", 20)
            b.js("window.refreshes = 0; document.addEventListener('htmx:beforeOnLoad', "
                 "function (e) { if (e.detail.xhr.getResponseHeader('HX-Refresh')) "
                 "window.refreshes += 1; }); return 1")
            b.click('#actions-menu button[aria-haspopup="menu"]')
            b.wait_for("var m = document.querySelector('#actions-menu .menu');"
                       "return m && getComputedStyle(m).display !== 'none'", 5)
            b.click('#actions-menu .menu-item[data-op="retire"]')
            b.wait_for(f"return {CARD} && !!{CARD}.querySelector('[name=reason]') && {SETTLED}",
                       15)
            b.js(f"var i = {CARD}.querySelector('[name=reason]'); i.value = arguments[0]; "
                 "i.dispatchEvent(new Event('input', {bubbles: true})); "
                 "i.dispatchEvent(new Event('change', {bubbles: true})); return 1", REASON)
            b.wait_for(f"return {CARD} && !!{CARD}.querySelector('.op-confirm') && {SETTLED}",
                       15)
            b.click("#device-op .op-confirm")
            b.wait_for("return window.refreshes > 0", 20)
            b.wait_for(f"return {CARD} && {CARD}.hasAttribute('data-op-result') && {SETTLED}",
                       10)
            text = b.js(f"return {CARD}.textContent")
            assert "r5 is retired" in text and "Still to remove" in text, text[:300]
            b.js("document.getElementById('op-title').dispatchEvent("
                 "new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); return 1")
            b.wait_for("return !!document.querySelector('.retired-card')", 15)
            assert b.js("return location.pathname") == "/v2/device/r5"
            b.go("about:blank")
            browser.close_socketio_sessions()
