"""The incident card's saved plans (Gate 1b; routes/saved_plans_v2.py,
templates/v2/_saved_plans_saves.html, board saved-plans artboard S): Save as a self-heal script
and Save as a reusable action after a verified command-plan run, Promote on a script the
problem matches, Approve on a waiting shape, each through the approval rights' chokepoint and
answered in place.

The incident's records are stood in at their readers (the page's resolve, the fix-it record,
its attempts and the problem's classification); the run is a runner-shaped record written by
the operations' own record writer, as tests/test_saved_plans.py writes it.
"""
import re

import pytest

from modules import identity
from modules import problem as P
from modules.nsot import command_policy as POL
from modules.nsot import saved_plans as S
from tests.test_saved_plans import BPDU, NET, OTHER, PERSON, store  # noqa: F401 (the fixture)

INC = "hi-abcdef12"


@pytest.fixture
def card(store, monkeypatch):  # noqa: F811
    """r2's incident on Lab, its newest attempt a recovery that passed its own verify; the
    viewer a verified person (the access proxy's assertion stood in)."""
    import app as A
    from modules.nsot import privileged, reads

    rec = {"id": reads.new_id(), "list": NET, "device": "s1", "key": "errdisable-recover",
           "kind": "command_plan", "state": "done", "outcome": "done", "actor": PERSON,
           "at": "2026-11-15T10:00:00Z", "title": "Recover s1 Gi0/2, err-disabled by bpduguard",
           "params": {"device": "s1", "interface": "GigabitEthernet0/2", "cause": "bpduguard"}}
    privileged.record(NET, rec)
    monkeypatch.setattr("modules.incident_page.resolve", lambda network, iid: {
        "found": "page", "incident": {"id": iid, "device": "s1"}})
    monkeypatch.setattr("modules.fixit.section.incident_of", lambda network, found: {
        "incident": object(), "why": ""})
    monkeypatch.setattr("modules.fixit.incident.attempts", lambda inc, *a, **kw: {
        "attempts": [{"operation": "errdisable-recover", "passed": True, "run": rec["id"]}]})
    monkeypatch.setattr(P, "classify", lambda found: BPDU)
    monkeypatch.setattr(S, "_incidents_problems", lambda network: [(INC, BPDU)])
    who = {"actor": PERSON}
    monkeypatch.setattr(identity, "identify", lambda _r=None: identity.Identity(
        actor=who["actor"], email=who["actor"], kind="person", verified=True, outcome="ok",
        peer="198.51.100.7", peer_trusted=True, header_present=True, verification="access"))
    A.app.config["TESTING"] = True
    return dict(store, client=A.app.test_client(), who=who)


def _html(r):
    return re.sub(r"\s+", " ", r.get_data(as_text=True))


def _get(card):
    return card["client"].get(f"/v2/saved-plans/{INC}/card?list={NET}")


def drawn_of(html):
    """The card's `drawn` field, as its forms send it (C4057)."""
    m = re.search(r'name="drawn" value="([0-9a-f]*)"', html)
    return m.group(1) if m else ""


def runs_on_of(client, incident, network, **choices):
    """The `runs_on` field the line draws for the form's *choices* (its keep_* ticks and Dry
    run), from the line's own redraw route, as the browser has it when Save is pressed
    (C4050)."""
    args = "&".join(f"{k}={v}" for k, v in choices.items() if k.startswith("keep_")
                    or k == "dry_run")
    html = client.get(f"/v2/saved-plans/{incident}/runs-on?list={network}"
                      + (f"&{args}" if args else "")).get_data(as_text=True)
    m = re.search(r'name="runs_on" value="([0-9a-f]*)"', html)
    return m.group(1) if m else ""


def _post(card, what, **data):
    # As the card's form sends it: bound to the card it drew (C4057), unless the test says.
    data.setdefault("drawn", drawn_of(_get(card).get_data(as_text=True)))
    if what == "save-script":
        data.setdefault("runs_on", runs_on_of(card["client"], INC, NET, **data))
    if what == "promote" and "runs_on" not in data:
        # As the Promote button sends it: the line the card drew for that script (C4261).
        m = re.search(r'"key": "%s", "list": "[^"]*", "runs_on": "([0-9a-f]*)"'
                      % re.escape(data.get("key", "")), _get(card).get_data(as_text=True))
        data["runs_on"] = m.group(1) if m else ""
    return card["client"].post(f"/v2/saved-plans/{INC}/{what}?list={NET}", data=data,
                               headers={"HX-Request": "true"})


class TestTheCard:
    def test_after_a_verified_run_it_offers_both_saves_with_the_match_and_parameters(
            self, card):
        r = _get(card)
        html = _html(r)
        assert r.status_code == 200
        assert "Recover s1 Gi0/2, err-disabled by bpduguard ran and passed its own verify" in html
        assert 'data-match="condition">condition: err_disabled (always)' in html
        assert 'name="keep_cause" value="1" checked> cause: BPDU guard' in html
        assert 'data-preview="match">1 of the 1 open incidents' in html
        assert 'data-fill="cause">cause: BPDU guard as bpduguard' in html
        # Board R5's simple card (approved 2026-11-15): the offer's Save (Automatic: saving a
        # verified fix is the approval, 6b91dc45), Customize… holding the reusable action's.
        assert "Save this fix so Mercury handles it automatically?" in html
        assert 'data-save="default"' in html and "Save as a reusable action" in html
        assert 'data-refused="action"' not in html, "rights unset: every person holds them"
        # Review 7: and the card says so, until the Approval rights card names who holds each.
        assert ('data-rights="unset">Until Settings › Installation › Access and identity '
                'names who holds them, '
                'every verified person holds self-healing and admin rights.') in html
        card["rights"]["admin"] = [PERSON]
        assert "every verified person holds self-healing rights." in _html(_get(card))
        card["rights"]["self_healing"] = [PERSON]
        assert 'data-rights="unset"' not in _html(_get(card))
        card["rights"].clear()
        # Pressed where it is drawn (its own hx-post), the script is saved as drawn: the match
        # the ticks kept and the fills the card named. Premise corrected (C4306: a match on any
        # port is saved Manual only): its port role kept, so the Save is Automatic.
        url = re.search(r'hx-post="([^"]*save-script[^"]*)"', html).group(1)
        r = card["client"].post(url.replace("&amp;", "&"), headers={"HX-Request": "true"},
                                data={"name": "BPDU guard recovery", "keep_cause": "1",
                                      "keep_port_role": "1",
                                      "drawn": drawn_of(html), "runs_on": re.search(
                                          r'name="runs_on" value="([0-9a-f]*)"', html).group(1)})
        assert r.status_code == 200
        e = S.scripts(NET)["fix-bpdu-guard-recovery"]                     # 3a659d6b's key
        assert e["match"] == {"condition": "err_disabled", "cause": "BPDU guard",
                              "port_role": "access"}
        assert e["mode"] == "auto" and e["promoted_by"] == PERSON, "Save is the approval"

    def test_save_names_the_count_and_the_devices_it_will_run_on(self, card, monkeypatch):
        """Ruling 3 (the operator, 2026-11-18: "Save names the count and the devices it will
        run on. No new confirm"; G3-M1, C4050): the default Save's line and its title name the
        other open incidents it runs on and their devices, from the script-saved retry's own
        selection (`heal.retry.would_run`, asked with the card's match, its own incident
        left out), before the press; Save stays one press."""
        from modules.heal import retry
        asked = []

        def would_run(network, match, *, now=None, exclude=()):
            asked.append((network, dict(match), tuple(exclude)))
            return {"auto": True, "devices": ["s3", "s5"], "error": "",
                    "incidents": [{"incident": "hi-s3", "device": "s3"},
                                  {"incident": "hi-s5", "device": "s5"}]}
        monkeypatch.setattr(retry, "would_run", would_run)
        html = _html(_get(card))
        line = re.search(r'<p class="simple-impact">(.*?)</p>', html).group(1)
        assert "Save runs it now on 2 other open incidents, on s3 and s5" in line, line
        assert 'data-runs-on="2" data-devices="s3 s5"' in line, line
        save = re.search(r'<button[^>]*data-save="default"[^>]*>', html).group(0)
        assert "Save runs it now on 2 other open incidents, on s3 and s5" in save, save
        assert "hx-confirm" not in save, "no new confirm"
        ((network, match, exclude),) = asked
        assert network == NET and exclude == (INC,), asked
        assert match["condition"] == "err_disabled" and match["cause"] == "BPDU guard", match
        # Not in Auto, the same selection is named for when self-healing is switched on.
        monkeypatch.setattr(retry, "would_run", lambda network, match, **kw: {
            "auto": False, "devices": ["s3"], "error": "",
            "incidents": [{"incident": "hi-s3", "device": "s3"}]})
        assert ("It runs on 1 other open incident, on s3, once self-healing is on"
                in _html(_get(card)))

    def test_a_save_whose_other_incidents_moved_is_refused_and_starts_nothing(
            self, card, monkeypatch):
        """C4050: the line names the other open incidents Save runs on, and the press is bound
        to them (its `runs_on` field); one opened between the draw and the press refuses the
        Save, naming both and the list now, with nothing saved and no retry started."""
        from modules.heal import retry
        hits = [{"incident": "hi-edge1", "device": "edge1"}]

        def would_run(network, match, **kw):
            return {"auto": True, "devices": sorted({h["device"] for h in hits}), "error": "",
                    "incidents": list(hits)}
        monkeypatch.setattr(retry, "would_run", would_run)
        started = []
        monkeypatch.setattr(retry, "run_soon", lambda *a, **kw: started.append((a, kw)))
        html = _get(card).get_data(as_text=True)
        drawn = re.search(r'name="runs_on" value="([0-9a-f]{16})"', html).group(1)
        hits.append({"incident": "hi-edge2", "device": "edge2"})
        # Its port role kept (C4306: a match on any port is saved Manual only, retrying nothing).
        r = _post(card, "save-script", name="BPDU guard recovery", keep_cause="1",
                  keep_port_role="1", runs_on=drawn)
        said = _html(r)
        assert r.status_code == 409, r.status_code
        assert f"moved since its line was drawn (drawn {drawn}, now " in said, said[:600]
        assert "Save runs it now on 2 other open incidents, on edge1 and edge2" in said
        assert S.scripts(NET) == {} and started == []
        # Pressed again from the line as it reads now, it saves and starts the retry.
        r = _post(card, "save-script", name="BPDU guard recovery", keep_cause="1",
                  keep_port_role="1")
        assert r.status_code == 200 and S.scripts(NET) and len(started) == 1, _html(r)[:600]
        # The retry it starts runs only on what the line named (`retry.run`'s *only*).
        assert sorted(started[0][1]["only"]) == ["hi-edge1", "hi-edge2"], started

    def test_an_automatic_save_whose_list_cannot_be_read_is_refused(self, card, monkeypatch):
        """C4050 (the review): a line that could not read the other incidents names nothing,
        so an Automatic Save is refused, nothing saved or started; Dry run still saves."""
        from modules.heal import retry

        def unread(network, match, **kw):
            raise OSError("the incidents store could not be read")
        monkeypatch.setattr(retry, "would_run", unread)
        started = []
        monkeypatch.setattr(retry, "run_soon", lambda *a, **kw: started.append((a, kw)))
        # Its port role kept (C4306: a match on any port saves Manual only, naming nothing).
        r = _post(card, "save-script", name="BPDU guard recovery", keep_cause="1",
                  keep_port_role="1")
        assert r.status_code == 409 and "cannot name what it would run on" in _html(r), \
            _html(r)[:600]
        assert S.scripts(NET) == {} and started == []
        r = _post(card, "save-script", name="BPDU guard recovery", keep_cause="1",
                  dry_run="1")
        assert r.status_code == 200 and S.scripts(NET) and started == [], _html(r)[:600]

    def test_promote_names_what_it_runs_on_and_is_bound_to_it(self, card, monkeypatch):
        """C4261: Promote's line names the other open incidents it runs on now, its press is
        bound to them (refused, nothing changed, when they moved), and the retry it starts
        runs only on those named (`retry.run`'s *only*). Premise corrected (C4304: a fix whose
        match leaves the port's role unset is never made Automatic): its port role kept."""
        from modules.heal import retry
        r = _post(card, "save-script", name="BPDU guard recovery", keep_cause="1",
                  keep_port_role="1", dry_run="1")
        key = S.scripts(NET)["fix-bpdu-guard-recovery"]["key"]
        hits = [{"incident": "hi-edge1", "device": "edge1"}]
        asked = []
        monkeypatch.setattr(retry, "would_run", lambda network, match, **kw: asked.append(kw) or {
            "auto": True, "devices": sorted({h["device"] for h in hits}), "error": "",
            "incidents": list(hits)})
        started = []
        monkeypatch.setattr(retry, "run_soon", lambda *a, **kw: started.append(kw))
        html = _html(_get(card))
        asked[:] = [kw for kw in asked if kw.get("exclude") != (INC,)]   # Save's own line
        # The card's own incident counts (the review of C4261): the retry has always sent it
        # back too when it stands, so the line asks for every match, none left out.
        assert f'data-runs-on="{key}">Promote runs it now on 1 open incident, on edge1' \
            in html, html[:900]
        assert asked and all(kw.get("exclude") == ("",) for kw in asked), asked
        drawn = re.search(r'"key": "%s", "list": "[^"]*", "runs_on": "([0-9a-f]{16})"'
                          % re.escape(key), html).group(1)
        hits.append({"incident": "hi-edge2", "device": "edge2"})
        r = _post(card, "promote", key=key, runs_on=drawn)
        assert r.status_code == 409 and "moved since its line was drawn" in _html(r), \
            _html(r)[:600]
        assert S.scripts(NET)[key]["mode"] != "auto" and started == []
        r = _post(card, "promote", key=key)
        assert r.status_code == 200 and S.scripts(NET)[key]["mode"] == "auto", _html(r)[:600]
        assert [sorted(kw["only"]) for kw in started] == [["hi-edge1", "hi-edge2"]], started

    def test_the_runs_on_line_follows_the_ticks_and_the_dry_run_box(self, card, monkeypatch):
        """C4205 (the review of 33bf385f, MEDIUM: the line counted the default match while Save
        sends what Customize… has ticked): the form redraws the line on every change, asking
        `heal.retry.would_run` with the match Save would send (`kept_match`: an unticked field
        left out), and with Dry run ticked it says nothing is changed."""
        from modules.heal import retry
        asked = []

        def would_run(network, match, *, now=None, exclude=()):
            asked.append(dict(match))
            wide = "cause" not in match
            return {"auto": True, "devices": ["s3", "s5"] if wide else ["s5"], "error": "",
                    "incidents": [{"incident": f"hi-{d}", "device": d}
                                  for d in (["s3", "s5"] if wide else ["s5"])]}
        monkeypatch.setattr(retry, "would_run", would_run)
        html = _html(_get(card))
        form = re.search(r'<form id="saved-script-[^"]*"[^>]*>', html).group(0)
        assert f'hx-get="/v2/saved-plans/{INC}/runs-on' in form and 'hx-trigger="change"' in form
        assert f'hx-target="#runs-on-{INC}"' in form, form
        assert f'id="runs-on-{INC}"' in html
        # The cause unticked: the match Save sends has no cause, and the line counts its two.
        # Premise corrected (C4306): the port role ticked throughout, since a match on any port
        # saves Manual only and runs on nothing by itself (tests/test_fix_choice.py).
        got = _html(card["client"].get(
            f"/v2/saved-plans/{INC}/runs-on?list={NET}&keep_port_role=1"))
        assert "cause" not in asked[-1] and asked[-1]["condition"] == "err_disabled", asked
        assert "Save runs it now on 2 other open incidents, on s3 and s5" in got, got
        assert f'id="runs-on-{INC}"' in got and 'data-runs-on="2"' in got, got
        # Ticked again, the narrower match and its one incident.
        got = _html(card["client"].get(
            f"/v2/saved-plans/{INC}/runs-on?list={NET}&keep_cause=1&keep_port_role=1"))
        assert asked[-1]["cause"] == "BPDU guard", asked
        assert "Save runs it now on 1 other open incident, on s5" in got, got
        # Dry run: it records what it would do there and changes nothing.
        got = _html(card["client"].get(
            f"/v2/saved-plans/{INC}/runs-on?list={NET}&keep_cause=1&keep_port_role=1"
            "&dry_run=1"))
        assert "In Dry run it changes nothing: it records what it would do on 1 other open " \
               "incident, on s5, each when it is next decided" in got, got

    def test_no_verified_run_says_so_and_offers_nothing(self, card, monkeypatch):
        monkeypatch.setattr("modules.fixit.incident.attempts", lambda inc, *a, **kw: {
            "attempts": []})
        html = _html(_get(card))
        assert "Nothing to save yet: no command plan ran and passed its own verify" in html
        assert "Save as a self-heal script" not in html
        # And a save asked for anyway is refused, saying why, with nothing saved.
        r = _post(card, "save-script", name="BPDU guard recovery")
        assert r.status_code == 409 and "Not saved: no command plan ran" in _html(r)
        assert S.scripts(NET) == {}


class TestSaving:
    def test_a_save_is_bound_to_the_card_it_drew(self, card, monkeypatch):
        """C4057: the form carries what the card drew (`drawn`); a Save pressed after the
        match moved is refused naming both, and nothing is saved, by either Save."""
        import dataclasses

        drawn = drawn_of(_get(card).get_data(as_text=True))
        assert len(drawn) == 16, "floor: the card carries what it drew"
        moved = dataclasses.replace(BPDU, cause="loopback")
        monkeypatch.setattr(P, "classify", lambda found: moved)
        for what, extra in (("save-script", {}), ("save-action", {"words": "x"})):
            r = _post(card, what, name="BPDU guard recovery", drawn=drawn, **extra)
            html = _html(r)
            assert r.status_code == 409, (what, r.status_code)
            assert f"moved since it was drawn (drawn {drawn}, now " in html, html[:600]
            assert "cause loopback" in html, html[:600]
        assert S.scripts(NET) == {} and S.actions(NET) == {}

    def test_saved_as_a_script_in_dry_run_then_promoted(self, card):
        """Customize's Dry run (6b91dc45: a plain Save is Automatic): saved, it is board R5's
        one line, "Saved: <name>, Dry run.", with Promote… opening the promote in place.
        Premise corrected (C4304, the operator, 2026-11-27: a fix whose match leaves the port's
        role unset is never made Automatic): the port role is kept, so the promotion stands."""
        r = _post(card, "save-script", name="BPDU guard recovery", keep_cause="1",
                  keep_port_role="1", dry_run="1")
        html = _html(r)
        assert r.status_code == 200 and 'data-saved="script"' in html
        assert "BPDU guard recovery</a>, Dry run." in html, html[:600]
        e = S.scripts(NET)["fix-bpdu-guard-recovery"]
        assert e["match"] == {"condition": "err_disabled", "cause": "BPDU guard",
                              "port_role": "access"}
        assert e["fills"]["cause"] == {"BPDU guard": "bpduguard"}
        assert "Promote BPDU guard recovery" in html
        r = _post(card, "promote", key=e["key"])
        assert r.status_code == 200 and "Promoted BPDU guard recovery" in _html(r)
        assert S.scripts(NET)[e["key"]]["mode"] == "auto"

    def test_a_person_without_the_right_is_refused_with_why(self, card):
        card["rights"].update(admin=[OTHER], self_healing=[OTHER])
        html = _html(_get(card))
        # Drawn by display name (C3715: a screen names people by display name, never an
        # identity), the refusal's words otherwise as recorded.
        assert f"{identity.display_name(PERSON)} does not hold the admin right" in html
        assert PERSON not in html and OTHER not in html
        assert re.search(r'save-action[^>]*hx-disabled-elt="this" disabled', html)
        r = _post(card, "save-action", name="Bounce interface", words="x")
        assert r.status_code == 403 and "Not saved: Refused: " in _html(r)
        assert S.actions() == {}
        r = _post(card, "save-script", name="BPDU guard recovery")
        assert r.status_code == 403 and S.scripts(NET) == {}

    def test_an_admin_saves_a_reusable_action(self, card):
        card["rights"]["admin"] = [PERSON]
        r = _post(card, "save-action", name="Bounce interface", words="Shut and no shut")
        # Board R5: the saved line "Saved: <name>, in the catalog"; a saved fix keyed fix-
        # (3a659d6b).
        assert r.status_code == 200 and 'data-saved="action"' in _html(r)
        assert "Bounce interface</a>, in the catalog" in _html(r)
        assert list(S.actions()) == ["fix-bounce-interface"]


def test_a_list_never_takes_the_grid_of_a_record_s_labels_and_values():
    """C4576: `tl-record` is the two-column grid of a `dl`; a `ul` drawn with it puts its rows
    side by side, the first as wide as its whole line, past the card's edge (the shapes
    waiting, the match and the parameters on the incident's card, a saved action's list; Needs
    attention's once, 2026-11-28). Held for every template, so no list can take it again."""
    from tests import source_index

    grid = re.compile(r'<(\w+)[^>]*\bclass="(?:[^"]* )?tl-record(?: [^"]*)?"')
    assert grid.findall('<ul class="small tl-record">') == ["ul"], "floor: a list is found"
    found = [(path, tag) for path in source_index.tracked("templates", suffix=".html")
             for tag in grid.findall(open(path, encoding="utf-8").read())]
    assert len([t for _p, t in found if t == "dl"]) >= 8, found
    assert [(p, t) for p, t in found if t != "dl"] == []


class TestTheShapes:
    def test_a_waiting_shape_is_drawn_with_its_proposal_and_approved_by_an_admin(self, card):
        shape = "interface {interface} > description {description}"
        assert POL.propose(NET, "cisco_ios", shape, by="ai:fixit", why="a clumsy fix")["ok"]
        html = _html(_get(card))
        assert (f"<code>{shape.replace('>', '&gt;')}</code> (cisco_ios), proposed by the AI: "
                "a clumsy fix") in html
        assert "not measured yet: its first approved run measures it" in html
        card["rights"]["admin"] = [OTHER]
        r = _post(card, "approve-shape", dialect="cisco_ios", shape=shape)
        assert r.status_code == 403 and "does not hold the admin right" in _html(r)
        card["who"]["actor"] = OTHER
        r = _post(card, "approve-shape", dialect="cisco_ios", shape=shape)
        assert r.status_code == 200 and "approved; its first run measures it" in _html(r)
        assert POL.provisional(NET) == []

    # ── On Self-healing's Fixes tab (C3777) ──

    SHAPE = "interface {interface} > description {description}"

    @staticmethod
    def _region(html):
        """The waiting shapes' own live region of the Fixes tab, or of an Approve's answer."""
        return html.split('id="fix-shapes"', 1)[1].split('id="fixes-live"', 1)[0]

    def _tab(self, card):
        r = card["client"].get(f"/v2/fixes?list={NET}")
        assert r.status_code == 200, r.status_code
        return self._region(_html(r))

    def test_the_fixes_tab_lists_what_waits_and_its_approve_answers_there(self, card):
        """C3777: a shape waiting on an admin was drawn only on an incident's card, so nobody
        saw what waits. The Fixes tab lists it; the address its own button posts to approves
        it, refuses a person without the admin right, and answers with the list in place."""
        assert "<section" not in self._tab(card), "nothing waits, so nothing is drawn"
        assert POL.propose(NET, "cisco_ios", self.SHAPE, by="ai:fixit", why="a clumsy fix")["ok"]
        card["rights"]["admin"] = [OTHER]
        tab = self._tab(card)
        assert "1 command shape waits on an admin" in tab and "a clumsy fix" in tab, tab
        press = re.search(r'<button[^>]*hx-post="([^"]+)"[^>]*>', tab)
        assert " disabled" in press.group(0).replace("hx-disabled-elt", ""), press.group(0)

        def approve():
            return card["client"].post(press.group(1).replace("&amp;", "&"), data={
                "dialect": "cisco_ios", "shape": self.SHAPE, "list": NET},
                headers={"HX-Request": "true"})
        r = approve()
        assert r.status_code == 403 and "does not hold the admin right" in self._region(_html(r))
        assert len(POL.provisional(NET)) == 1
        card["who"]["actor"] = OTHER
        assert "hx-disabled-elt=\"this\" disabled" not in self._tab(card)
        r = approve()
        said = self._region(_html(r))
        assert r.status_code == 200 and "approved; its first run measures it" in said, said
        assert "data-holds-live" in said and "<section" not in said, said
        assert POL.provisional(NET) == []

    def test_the_fixes_tab_counts_every_network_and_says_one_it_cannot_read(
            self, card, monkeypatch):
        """Another network's waiting shapes are counted with a link to its own Fixes, past
        `SHAPES_SHOWN` the rest are counted, and a store that cannot be read is named, never
        read as nothing waiting."""
        from modules import fix_page as FP

        for n in range(FP.SHAPES_SHOWN + 2):
            assert POL.propose(NET, "cisco_ios", f"{self.SHAPE} {n}", by="ai:fixit",
                               why="w")["ok"]
        real = POL.read_store
        monkeypatch.setattr("modules.nsot.listref.names", lambda: [NET, "Branch", "Torn", "Quiet"])
        monkeypatch.setattr(POL, "read_store", lambda network: {
            "Branch": {"shapes": {"k": {"state": "provisional", "dialect": "cisco_ios",
                                        "shape": self.SHAPE}}},
            "Torn": {"unreadable": "JSONDecodeError"}, "Quiet": {}}.get(network) or (
                {} if network == "Quiet" else real(network)))
        tab = self._tab(card)
        assert f"{FP.SHAPES_SHOWN + 2} command shapes wait on an admin" in tab
        assert tab.count("data-shape=") == FP.SHAPES_SHOWN and "And 2 more" in tab
        there = tab.split("data-elsewhere", 1)[1].split("</p>", 1)[0]
        assert re.search(r'href="/v2/fixes\?list=Branch">Branch \(1\)</a>', there), there
        assert "Quiet" not in there and "Torn" not in there, there
        assert "could not be read for Torn (JSONDecodeError)" in tab, tab


# ── A saved action on a device's interface (board saved-plans D) ────────────────────────────

#: A reusable action whose parameters an interface fills alone, as an admin saved it: the
#: shipped recovery's own lines and shapes, with its cause left out.
BOUNCE = {"kind": "command_plan", "key": "action-bounce-interface",
          "title": "Bounce {device} {interface_short}", "words": "Shut and no shut one port",
          "net_zero": True,
          "parameters": {"device": {"type": "device", "words": "a device"},
                         "interface": {"type": "interface", "words": "an access port",
                                       "access_port": True, "not_management": True}},
          "steps": [{"mode": "config",
                     "commands": ["interface {interface}", " shutdown", " no shutdown"]}],
          "verify": [{"name": "The port reads connected", "read": "show interfaces status",
                      "expect": "errdisable.port_connected", "poll": "errdisable-poll",
                      "within": "errdisable-connect"}],
          "reason": "Shut and no shut one port, never saved; net zero"}


@pytest.fixture
def device(card, monkeypatch):
    """r2's page on Lab with one saved action acting on one interface, its committed intent
    holding two interfaces; the runner's preview and run stood in at their seams, the job run
    at once."""
    from modules.nsot import command_plan as CP
    from modules.nsot import command_plan_run as CR

    def change(doc):
        # An action saved before C3849 on Lab: its network the one its run was on, not shared
        # (4816fadb, the operator, 2026-11-16: "a saved fix belongs to the network it was
        # saved on").
        doc["plans"][BOUNCE["key"]] = {"key": BOUNCE["key"], "kind": "action",
                                       "name": "Bounce interface", "template": BOUNCE,
                                       "from_run": {"network": NET}}
    S._update(change)
    monkeypatch.setattr("modules.nsot.hostvars.read_committed", lambda repo, host: {
        "interfaces": [{"name": "GigabitEthernet0/2"}, {"name": "GigabitEthernet0/3"}]})
    seen = {"run": []}
    monkeypatch.setattr(CP, "preview", lambda network, key, values, **kw: {
        "ok": True, "hash": "h-bounce", "title": f"Bounce r2 {values['interface']}",
        "refusals": [], "drawn": {"program": ["interface GigabitEthernet0/2", " shutdown",
                                              " no shutdown"],
                                  "preconditions": [], "verify": [{"name": "The port reads "
                                                                           "connected"}]}})

    def run(network, key, values, **kw):
        seen["run"].append((key, values, kw))
        return {"id": kw["run_id"], "state": "done"}
    monkeypatch.setattr(CR, "run", run)
    seen["job"] = []
    monkeypatch.setattr("modules.nsot.capture_job.start", lambda lst, label, actor, work, **kw:
                        (seen["job"].append(dict(kw, payload=work("j-1"))), "j-1")[1])
    return dict(card, seen=seen)


def _dev(device, query=""):
    return device["client"].get(f"/v2/saved-plans/device/r2/actions?list={NET}{query}")


class TestTheDeviceActions:
    def test_it_is_offered_for_an_interface_and_runs_through_the_runner(self, device):
        assert list(S.interface_actions()) == [BOUNCE["key"]]
        html = _html(_dev(device))
        assert "Saved actions on an interface" in html and "Preview Bounce interface…" in html
        assert '<option value="GigabitEthernet0/3">' in html
        html = _html(_dev(device, f"&key={BOUNCE['key']}&interface=GigabitEthernet0/2"))
        assert "Run Bounce r2 GigabitEthernet0/2" in html and "Bound to h-bounce" in html
        r = device["client"].post(f"/v2/saved-plans/device/r2/run?list={NET}",
                                  headers={"HX-Request": "true"},
                                  data={"key": BOUNCE["key"], "interface": "GigabitEthernet0/2",
                                        "hash": "h-bounce"})
        assert r.status_code == 200
        (key, values, kw) = device["seen"]["run"][0]
        assert key == BOUNCE["key"] and values == {"device": "r2",
                                                   "interface": "GigabitEthernet0/2"}
        assert kw["confirmed"] == "h-bounce" and kw["person"] is True
        assert kw["actor"] == PERSON and kw["actor_verified"] == "access"
        # In progress reopens it at the device's Overview with its run (a page's job), and
        # the Overview's slot asks for that run's card.
        (job,) = device["seen"]["job"]
        assert job["page"] == (f"/v2/device/r2?tab=overview&list={NET}&run={kw['run_id']}")
        assert "device" not in job and job["payload"]["run"] == kw["run_id"]
        from flask import render_template
        import app as A
        with A.app.test_request_context(job["page"]):
            slot = render_template("v2/_saved_actions_slot.html", device={"hostname": "r2"},
                                   list_name=NET)
        assert f"run={kw['run_id']}" in slot

    def test_an_action_an_interface_does_not_fill_alone_is_not_offered(self, device):
        """The incident's recovery takes its cause too, so no interface fills it alone
        (`interface_actions`). Since da740aa1 (the operator, 2026-11-16: a fix's first run is
        a person's "on a matching incident or a chosen port") a chosen port runs it with its
        choice asked beside the port (`port_actions`): offered with its cause's select. A key
        that is neither a saved action of the network nor a built-in fix is refused, nothing
        run; the built-in recovery itself is Run… on a chosen device (fc937efe, the operator,
        2026-11-17: "same as saved fixes"), the runner bound to the hash sent."""
        def change(doc):
            doc["plans"].pop(BOUNCE["key"])
        S._update(change)
        # The recovery saved as a reusable action: its parameters are a device, an interface
        # and a cause, so no interface fills it alone.
        e = S.save_action(NET, run_id=device["run"](), name="Recover a port", words="x",
                          actor=PERSON, actor_verified="access", person=True)
        assert e["key"] in S.actions() and e["key"] not in S.interface_actions()
        html = _html(_dev(device))
        assert f'data-action="{e["key"]}"' in html and "Preview Recover a port…" in html
        assert f'name="c__{e["key"]}__cause"' in html, "its choice asked beside the port"
        r = device["client"].post(f"/v2/saved-plans/device/r2/run?list={NET}",
                                  headers={"HX-Request": "true"},
                                  data={"key": "no-such-fix", "interface": "Gi0/2", "hash": "h"})
        assert r.status_code == 409 and not device["seen"]["run"]
        assert "no saved action on one interface, nor a built-in fix" in _html(r)
        r = device["client"].post(f"/v2/saved-plans/device/r2/run?list={NET}",
                                  headers={"HX-Request": "true"},
                                  data={"key": "errdisable-recover", "interface": "Gi0/2",
                                        "hash": "h"})
        assert r.status_code == 200
        ((key, _values, kw),) = device["seen"]["run"]
        assert key == "errdisable-recover" and kw["confirmed"] == "h"

    def test_the_ai_or_an_unverified_viewer_may_not_run_it(self, device, monkeypatch):
        with identity.as_ai("assistant"):
            html = _html(_dev(device, f"&key={BOUNCE['key']}&interface=GigabitEthernet0/2"))
        assert 'data-refused="run"' in html and "ai:assistant may not approve" in html
        assert re.search(r'device/r2/run\?list=Lab"[^>]*\sdisabled[\s>]', html), \
            "Run is drawn disabled for the AI"
        monkeypatch.setattr(identity, "identify", lambda _r=None: identity.Identity())
        r = device["client"].post(f"/v2/saved-plans/device/r2/run?list={NET}",
                                  headers={"HX-Request": "true"},
                                  data={"key": BOUNCE["key"], "interface": "GigabitEthernet0/2",
                                        "hash": "h-bounce"})
        assert r.status_code in (401, 403) and not device["seen"]["run"]


class TestHowItWasFixedNamesWhoPressed:
    """C4298 (the operator, 2026-11-27, the s1 walk: "I pressed that fix myself. The card credits
    'Mercury's self-healing', which is wrong for the audit trail: a person's press must say who
    pressed it"): with no attempt recorded, the run the incident's close names says who. A
    person's press records the verified person (``actor_verified``); an automatic fire records
    none (`saved_plans.fire`), so only it, or a close naming no run, is Mercury's self-healing.
    The runs are written by the operations' own record writer; the card's words are read back."""

    def _run(self, store, **who):  # noqa: F811
        from modules.nsot import privileged, reads
        rec = {"id": reads.new_id(), "list": NET, "device": "s1", "kind": "command_plan",
               "key": "script-bpdu-guard-recovery-access-ports", "state": "done",
               "outcome": "done", "at": "2026-11-27T21:39:25Z", **who}
        privileged.record(NET, rec)
        return rec["id"]

    @staticmethod
    def _how(fixed: dict) -> dict:
        """The card's how line for a fixed incident with no attempt recorded, as `card_of`
        builds it from the incident's close."""
        from modules.fixit import section
        out = {"state": "resolved", "ended": "fixed", "network": NET, "id": INC,
               "device": "s1", "attempts": []}
        found = {"incident": {"id": INC, "device": "s1", "fixed": fixed,
                              "closed_at": "2026-11-27T21:40:05Z"}}
        return section.card_of(out, found)["how"]

    def test_c4064_a_close_naming_a_later_fix_is_the_fix_named(self, store):  # noqa: F811
        """C4064: an attempt passed, then the incident closed on another fix (a heal act's
        verify, or another run): the card names the fix the close names, never the attempt.
        A close naming the attempt's own run names the attempt."""
        from modules.fixit import section
        attempt = {"n": 1, "run": "run-ai-plan", "device": "s1", "state": "passed",
                   "source": "", "actor": PERSON, "finished": "2026-11-27T21:30:00Z"}

        def how(fixed):
            out = {"state": "resolved", "ended": "fixed", "network": NET, "id": INC,
                   "device": "s1", "attempts": [attempt]}
            found = {"incident": {"id": INC, "device": "s1", "fixed": fixed,
                                  "closed_at": "2026-11-27T21:40:05Z"}}
            return section.card_of(out, found)

        for fixed in ({"act": "decision-1", "device": "s1", "at": "2026-11-27T21:40:05Z"},
                      {"run": "run-another", "device": "s1"}):
            card = how(fixed)
            assert card["how"]["words"] == ("Mercury's self-healing, verified on the device"), (
                fixed, card["how"])
            assert card["fixed_at"] != attempt["finished"], card
        card = how({"run": "run-ai-plan", "device": "s1"})
        assert card["how"]["run"] == "run-ai-plan" and "Attempt 1" in card["how"]["words"], card

    def test_a_persons_press_names_the_person_and_links_its_run(self, store):  # noqa: F811
        from modules import display_names
        rid = self._run(store, actor=PERSON, actor_verified="access")
        how = self._how({"run": rid, "device": "s1", "name": "BPDU guard recovery (access ports)",
                         "script": "script-bpdu-guard-recovery-access-ports"})
        assert how["words"] == f"Run by {display_names.people(PERSON)}, verified on the device", how
        assert (how["device"], how["run"]) == ("s1", rid), how
        assert how["fix"]["key"] == "script-bpdu-guard-recovery-access-ports", how

    def test_an_automatic_fire_and_a_close_with_no_run_are_mercurys_self_healing(
            self, store):  # noqa: F811
        rid = self._run(store, actor=PERSON, actor_verified="", person=False)
        for fixed in ({"run": rid, "device": "s1"}, {"at": "2026-11-27T21:40:05Z"}):
            how = self._how(fixed)
            assert how["words"] == "Mercury's self-healing, verified on the device", (fixed, how)
            assert how["run"] == ""
