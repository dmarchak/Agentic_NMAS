"""Troubleshooting › Incidents and the sidebar's Troubleshooting section (board T,
~/Documents/nmas-reports/boards/troubleshooting-nav.html; the GUI review's proposal 17 and its
finding IN9; provisional, operator review pending, the operator 2026-11-13).
`modules/incidents_list.py`, `routes/incidents_v2.py`, `templates/v2/incidents.html`,
`templates/v2/_heal_auto_chip.html`, and the sidebar and top bar in `templates/v2/base.html`.

On the heal's lab (tests/test_incident_page.py's `client`), every incident planted from
tests/fixtures/incident_page/ (the stores as the heal modules' own writers left them: a heal
done with no human, a heal rolled back, a can't-fix that took another device's incident in with
a related one watching). No device, no network.

- **Each row is its incident page's:** the list's model gives each incident the state and the
  title its own page draws (THE state function, THE title builder) and THE incident address;
  the expectations are read through the incident page, never through the list's code. Open
  groups by what each waits for, Closed by how each ended; a folded incident is not a row and
  is counted; search and the device filter narrow it.
- **Page speed:** one read of each heal store whatever the count; the routes write nothing and
  carry the strict policy; the page draws the viewer through `identity.viewer()`.
- **Drawn:** the template, rendered from the model, says an unreadable store and an empty
  network; 900 incidents draw a summary and closed groups, at most `SHOWN` rows a group, no
  long expanded list (test_large_fleets' scan).
- **The top bar's Self-healing chip** (the operator, 2026-11-14: "a status chip in the top bar
  beside the AI chip, shown only while Auto is in force ... Nothing in the normal state"):
  nothing in dry run, off, an expired Auto or under the stop switch; in Auto, amber, "Self-
  healing: Auto until" the expiry in the viewer's zone by the clock (UTC on hover), linking to
  the network's Self-healing tab, reading itself again once at the expiry; several networks
  say how many and name the soonest; an unreadable answer is said.
- **Pressed, in Firefox** (where one runs; skipped naming why elsewhere): the sidebar's
  Troubleshooting section is above OBSERVE with the board's two entries and no chip, and each
  opens its page; on the list, Closed, a row's title, the incident page's breadcrumb back to
  its tab, and the search narrowing the rows; the Auto chip drawn beside the AI chip, before
  it (after it on a phone), at 1440, 1280 and 500 px, inside the bar, without moving it.
"""
import json
import os
import re
import time

import pytest

from modules import incident_page as IP
from modules import incidents_list as L
from tests.test_heal_decide import lab  # noqa: F401  (the fixture `client` builds on)
from tests.test_incident_page import NET, client  # noqa: F401  (the fixture)
from tests.test_large_fleets import LIMIT, expanded_devices
from tests.test_sdn_connections import networks  # noqa: F401  (the fixture `lab` builds on)

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "incident_page")


def _load(name: str) -> dict:
    with open(os.path.join(FIXTURES, f"{name}.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _stores():
    from modules.heal import decisions as HD
    from modules.heal import incidents as HI
    from modules.heal import steplog as SL

    return {"incidents": HI.path(NET), "decisions": HD.path(NET), "steps": SL._path(NET)}


def plant(docs: list) -> None:
    """Write the network's three heal stores from fixture documents, as they were captured."""
    from modules.heal import incidents as HI

    paths = _stores()
    for p in paths.values():
        os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(paths["incidents"], "w", encoding="utf-8") as fh:
        json.dump({"version": HI.VERSION,
                   "incidents": [i for d in docs for i in d["incidents"]]}, fh)
    for key in ("decisions", "steps"):
        with open(paths[key], "w", encoding="utf-8") as fh:
            fh.writelines(json.dumps(row) + "\n" for d in docs for row in d[key])


def tear(key: str) -> None:
    with open(_stores()[key], "w", encoding="utf-8") as fh:
        fh.write("{torn\n")


@pytest.fixture
def planted(client):  # noqa: F811
    # Premise corrected (measured 2026-11-18: rolled_back() on this branch leaves its incident
    # STANDING, 7d54cf24 and C3870, so tests/fixtures/incident_page/failed.json, re-captured
    # from it for its walks test, is open): the rolled-back heal its STORE closed, which these
    # tests hold on Open as needing a person (C4084; C3876 had held it on Closed), is the
    # capture taken before C3870, kept as closed_unconfirmed.json, unchanged.
    docs = {n: _load(f) for n, f in (("healed", "healed"), ("failed", "closed_unconfirmed"),
                                     ("busy", "busy"))}
    plant(list(docs.values()))
    return docs


def drawn(p: dict, **context) -> str:
    """The list's template rendered from the model *p*, in a request for its page."""
    import app as APP
    from flask import render_template

    from routes.device_v2 import _who

    with APP.app.test_request_context(f"/v2/incidents?list={NET}"):
        return render_template("v2/incidents.html", p=p, who=_who(), active_nav="incidents",
                               **context)


def listed(p: dict) -> dict:
    """The model's rows: {incident id: row}."""
    return {r["id"]: r for g in p["groups"] for r in g["rows"]}


class TestThePagesTimingLines:
    def test_each_page_logs_its_stages_and_lock_waits_at_warning(self, planted, caplog):
        """c601697f (speed pass round 1): the Incidents page and an incident's page each log
        their seconds, each stage's and the lock waits in one line at WARNING, the level the
        host's service writes, so the operator's run records them. The debt pass, 2026-11-18
        (docs/FAST_LANE_DEBT.md, c601697f's survey row)."""
        import logging
        import re
        iid = planted["healed"]["page"]
        with caplog.at_level(logging.WARNING):
            L.page(NET, "open")
            IP.page(NET, iid, attention={})
        lines = {r.name: r.getMessage() for r in caplog.records
                 if r.levelno == logging.WARNING and " page " in r.getMessage()
                 and "lock waits: " in r.getMessage()}
        assert re.match(rf"incidents page open on {NET}: \d+\.\d\d s; .+; lock waits: ",
                        lines.get("modules.incidents_list", "")), lines
        assert re.match(rf"incident page {iid} on {NET}: \d+\.\d\d s; .+; lock waits: ",
                        lines.get("modules.incident_page", "")), lines


class TestTheRows:
    def test_each_row_is_its_incident_pages_state_title_and_address(self, planted):
        from modules.heal import incidents as HI

        rows = {**listed(L.page(NET, "open")), **listed(L.page(NET, "closed"))}
        busy = planted["busy"]
        expected = [planted["healed"]["page"], planted["failed"]["page"], busy["page"],
                    busy["related"]]
        assert sorted(rows) == sorted(expected), sorted(rows)
        for iid in expected:
            pg = IP.page(NET, iid, attention={})
            r = rows[iid]
            assert (r["state"], r["title"], r["device"]) == (pg["state"], pg["title"],
                                                             pg["device"]), iid
            assert r["href"] == HI.incident_href(NET, iid, device=pg["device"]), iid
        assert busy["folded"] not in rows

    def test_open_groups_by_what_each_waits_for_and_closed_by_how_it_ended(self, planted):
        """Premise corrected (C4084, the operator, 2026-11-18: "an incident closes only on a
        healed outcome. 'Closed but not confirmed' stays open and needs a person"; C3876's
        reading, 2026-11-16, put it on Closed): the rolled-back heal its capture holds closed
        (closed before C3870 kept such an incident open) is on Open under Needs a person, as
        its own page says, never Closed and never Fixed."""
        p = L.page(NET, "open")
        assert [(g["key"], g["n"], g["open"]) for g in p["groups"]] == [
            ("needs_person", 2, True), ("watching", 1, True)]
        assert (p["total"], p["summary"], p["folded"]) == (3, ["2 needs a person",
                                                               "1 watching"], 1)
        assert planted["failed"]["page"] in {r["id"] for r in p["groups"][0]["rows"]}
        closed = L.page(NET, "closed")
        assert [(g["key"], g["n"]) for g in closed["groups"]] == [("fixed_mercury", 1)]
        (row,) = closed["groups"][0]["rows"]
        assert row["by"] == "Mercury" and row["ttr"] and row["ended"], row
        assert [(t["key"], t["n"]) for t in p["tabs"]] == [("open", 3), ("closed", 1)]

    def test_a_failed_ai_start_leads_a_watching_row_never_reading_it(self, planted,
                                                                    monkeypatch):
        """C3977: after an AI start failed, the watching incident's row says the failure
        (its troubleshooting section's own status), never "Mercury is reading it, before it
        decides" with no AI outcome."""
        p = L.page(NET, "open")
        (watching,) = [r for g in p["groups"] if g["key"] == "watching" for r in g["rows"]]
        assert "reading it, before it decides" in watching["status"], watching["status"]
        failed = "Couldn't troubleshoot: the provider refused the request"
        real = L._fixit_of
        # A failed start is kept in the incident's troubleshooting record (its `failed` start
        # line, `troubleshoot_job.record_failure`), so the incident is listed as having one.
        monkeypatch.setattr(L, "_fixit_ids", lambda network: {watching["id"]})
        monkeypatch.setattr(L, "_fixit_of", lambda network, found: dict(
            real(network, found), status=failed) if found["id"] == watching["id"]
            else real(network, found))
        (row,) = [r for g in L.page(NET, "open")["groups"] if g["key"] == "watching"
                  for r in g["rows"]]
        assert row["status"] == failed, row["status"]

    def test_search_and_the_device_filter_narrow_it(self, planted):
        """The filters narrow each tab (premise corrected, C4084: the failed capture is on Open,
        needing a person)."""
        busy = planted["busy"]
        assert list(listed(L.page(NET, "open", q=busy["related"]))) == [busy["related"]]
        p = L.page(NET, "open", device="edge-b")
        assert sorted(listed(p)) == sorted([busy["page"], planted["failed"]["page"]])
        assert (p["matched"], p["total"]) == (2, 3)
        assert sorted(listed(L.page(NET, "closed", device="edge-b"))) == [
            planted["healed"]["page"]]
        assert p["devices"] == sorted({"edge-b", "dist-c"}), p["devices"]

    def test_an_unreadable_store_is_said_never_read_as_empty(self, planted):
        tear("decisions")
        p = L.page(NET, "open")
        assert p["unreadable"] and "decisions cannot be read" in p["unreadable"][0]
        body = drawn(p)
        assert "couldn't be read" in body and "may be short" in body
        # Premise corrected (board T, 2026-11-14: the sidebar's open count removed with
        # `open_count`): the nearest live read, the rows every count was made from, says the
        # store it could not read, never a count of none.
        assert any("decisions cannot be read" in u for u in L.rows(NET)["unreadable"])


def test_c4066_mercury_working_never_says_fixing_while_it_may_only_read():
    """C4066: "Mercury working" is a heal, a saved script's run or an AI investigation (reads,
    no fix), so its wait names both, never only a fix; a heal's own wait says it fixes."""
    working = L.WAITS[IP.MERCURY_WORKING]
    assert "fixing" not in working and "fix" in working and "investigation" in working, working
    assert L.WAITS["healing"] == "Mercury is fixing it now"


class TestTheResolvedRowsAreKept:
    """C4616: a resolved incident's row is built once and kept while its own records and every
    store it is drawn from (the display names, the settings, the saved scripts, the network's
    run records) are unchanged; an open one is built at every computation; nothing is kept in
    a test session or when a store cannot be stated. Counted by the incident page's timeline,
    built once per row built."""

    @pytest.fixture
    def kept(self, planted, monkeypatch):
        import modules.attention_store as AS

        monkeypatch.setattr(AS, "COMPUTE_ON_READ", False)
        getattr(L, "_RESOLVED", {}).clear()
        built = []
        real = IP.timeline

        def counted(inc, entry, decisions, network=""):
            built.append((inc or {}).get("id") or entry.get("id") or "")
            return real(inc, entry, decisions, network)
        monkeypatch.setattr(IP, "timeline", counted)
        yield {"docs": planted, "built": built, "healed": planted["healed"]["page"]}
        getattr(L, "_RESOLVED", {}).clear()

    def _built_twice(self, kept) -> dict:
        first = L.rows(NET)
        n = len(kept["built"])
        second = L.rows(NET)
        return {"first": first, "second": second, "again": kept["built"][n:]}

    def test_a_resolved_row_is_built_once_while_nothing_it_draws_moves(self, kept):
        got = self._built_twice(kept)
        ids = {r["id"] for r in got["first"]["rows"]}
        resolved = {r["id"] for r in got["first"]["rows"] if r["resolved"]}
        assert resolved == {kept["healed"]}, "the fixture's floor: one resolved, others open"
        assert kept["built"][:len(ids)].count(kept["healed"]) == 1
        assert kept["healed"] not in got["again"]
        assert sorted(got["again"]) == sorted(ids - resolved)
        assert got["second"] == got["first"]

    def test_its_own_record_changed_builds_it_again(self, kept, monkeypatch):
        import modules.attention_store as AS
        from modules.heal import incidents as HI

        before = {r["id"]: r for r in L.rows(NET)["rows"]}[kept["healed"]]
        with open(HI.path(NET), encoding="utf-8") as fh:
            store = json.load(fh)
        for inc in store["incidents"]:
            if inc["id"] == kept["healed"]:
                inc["opened_at"] = "2026-09-21T13:50:00Z"
                inc["triggers"] = []
        with open(HI.path(NET), "w", encoding="utf-8") as fh:
            json.dump(store, fh)
        n = len(kept["built"])
        row = {r["id"]: r for r in L.rows(NET)["rows"]}[kept["healed"]]
        assert kept["healed"] in kept["built"][n:]
        # What a computation keeping nothing draws now: the kept list is never behind it.
        monkeypatch.setattr(AS, "COMPUTE_ON_READ", True)
        fresh = {r["id"]: r for r in L.rows(NET)["rows"]}[kept["healed"]]
        assert row == fresh
        assert row != before, "the change moved what the row draws"

    @pytest.mark.parametrize("store", ["display names", "settings", "saved scripts",
                                       "run records"])
    def test_a_change_to_a_store_it_draws_from_builds_it_again(self, kept, store):
        from modules import config, display_names
        from modules.nsot import privileged, saved_plans

        path = {"display names": display_names._path(),
                "settings": config.USER_SETTINGS_FILE,
                "saved scripts": saved_plans._path(),
                "run records": privileged.records_dir(NET)}[store]
        L.rows(NET)
        if os.path.exists(path):
            st = os.stat(path)
            os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))
        elif store == "run records":
            os.makedirs(path)
        else:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write({"display names": "{}", "settings": "{}",
                          "saved scripts": '{"plans": {}}'}[store])
        n = len(kept["built"])
        L.rows(NET)
        assert kept["healed"] in kept["built"][n:], store

    def test_nothing_is_kept_in_a_test_session(self, kept, monkeypatch):
        import modules.attention_store as AS

        monkeypatch.setattr(AS, "COMPUTE_ON_READ", True)
        assert kept["healed"] in self._built_twice(kept)["again"]
        assert L._RESOLVED == {}

    def test_a_store_that_cannot_be_stated_keeps_nothing(self, kept, monkeypatch):
        from modules import display_names

        def unstated():
            raise display_names.Unreadable("names cannot be stated", "PermissionError")
        monkeypatch.setattr(display_names, "stamp", unstated)
        assert kept["healed"] in self._built_twice(kept)["again"]
        assert L._RESOLVED == {}

    def test_an_incident_no_longer_listed_is_forgotten(self, kept):
        L.rows(NET)
        assert (NET, kept["healed"]) in L._RESOLVED
        plant([d for k, d in kept["docs"].items() if k != "healed"])
        L.rows(NET)
        assert (NET, kept["healed"]) not in L._RESOLVED


class TestPageSpeedAndReads:
    N = 900

    @pytest.fixture
    def fleet(self, client):  # noqa: F811
        """900 incidents, each the healed fixture's records with its ids (the incident's, its
        decisions' and its steps') and its device renamed (a minimal edit of a real capture),
        on 900 devices the fleet scan recognises."""
        text = json.dumps(_load("healed"))
        iid = _load("healed")["page"]
        docs = []
        for n in range(self.N):
            one = re.sub(r"\b(h[ds])-[0-9a-f]{4}([0-9a-f]{8})\b",
                         lambda m, n=n: f"{m.group(1)}-{n:04x}{m.group(2)}", text)
            docs.append(json.loads(one.replace(iid, f"hi-{n:012x}")
                                   .replace("edge-b", f"edg{n:04d}")))
        plant(docs)
        return docs

    def test_900_draw_a_summary_and_closed_groups_and_no_long_list(self, fleet):
        p = L.page(NET, "closed")
        assert (p["total"], [(g["key"], g["n"], g["open"], len(g["rows"]), g["more"])
                             for g in p["groups"]]) == (
            self.N, [("fixed_mercury", self.N, False, L.SHOWN, self.N - L.SHOWN)])
        body = drawn(p)
        assert re.findall(r'<details class="inc-group card" data-group="([a-z_]+)" '
                          r'data-keep="inc-group-\1"( open)?>', body) == [("fixed_mercury", "")]
        assert body.count('class="inc-row"') == L.SHOWN
        assert f"{self.N - L.SHOWN} more: search, or choose a device" in body
        assert len(expanded_devices(body)) <= LIMIT

    def test_one_read_of_each_store_whatever_the_count(self, fleet, monkeypatch):
        from modules.heal import decisions as HD
        from modules.heal import incidents as HI
        from modules.heal import steplog as SL

        calls = {"incidents": 0, "steps": 0, "decisions": 0}
        for key, mod in (("incidents", HI), ("steps", SL), ("decisions", HD)):
            real = mod.read

            def counted(network, _real=real, _key=key, **kw):
                calls[_key] += 1
                return _real(network, **kw)
            monkeypatch.setattr(mod, "read", counted)
        L.page(NET, "closed")
        assert calls == {"incidents": 1, "steps": 1, "decisions": 1}, calls

    def test_the_routes_are_strict_draw_the_viewer_and_write_nothing(self, planted, client,  # noqa: F811
                                                                     monkeypatch):
        from modules import csp, identity

        before = {p: open(p, "rb").read() for p in _stores().values()}
        for path in ("/v2/incidents", "/v2/incidents/heal-auto"):
            r = client.get(f"{path}?list={NET}")
            assert r.status_code == 200, path
            assert r.headers["Content-Security-Policy"] == csp.STRICT_POLICY, path
        assert {p: open(p, "rb").read() for p in _stores().values()} == before
        other = identity.Identity(actor="second@example.invalid", email="second@example.invalid",
                                  kind="person", verified=True, outcome="ok",
                                  peer="198.51.100.7", peer_trusted=True, header_present=True, verification="access")
        monkeypatch.setattr(identity, "viewer", lambda: other)
        body = client.get(f"/v2/incidents?list={NET}").get_data(as_text=True)
        assert ">second<" in body and "second@example.invalid" not in body
        assert identity.viewer() is other

    def test_every_open_incident_is_a_row_with_no_batch_card(self, planted, client,  # noqa: F811
                                                             monkeypatch):
        """d2093c59 (the operator, 2026-11-17: "Remove that card entirely: the incidents
        show as the normal list rows"): with Needs attention holding a batch over an open
        incident, the page still draws that incident as its own row, folded into no card."""
        import routes.incidents_v2 as R

        busy = planted["busy"]["page"]
        monkeypatch.setattr(R, "_batch_rows", lambda network: [
            {"batch": True, "card": {"held": [{"incident": busy}]}}])
        seen = []
        real = L.page

        def spy(*a, **k):
            seen.append(tuple(k.get("batched") or ()))
            return real(*a, **k)
        monkeypatch.setattr(L, "page", spy)
        body = client.get(f"/v2/incidents?list={NET}").get_data(as_text=True)
        assert seen == [()], seen
        assert busy in listed(real(NET, "open")) and busy in body

CHIP = "/v2/incidents/heal-auto"


def auto_on(now=None, hours=2):
    """Auto confirmed on the lab's network by a person, from *now* for *hours* (the policy's
    own writer, tests/test_heal_policy.py's `auto`): its expiry as the policy now reads it.

    The switch-on's retry (`heal.retry.run_soon`, its own thread: the operator, 2026-11-16,
    "switched on, every open incident whose fixes failed is tried again once") is recorded,
    not started, as tests/test_heal_switch_batch.py records it: these tests hold the chip, and
    a retry thread on a planted standing incident outlived its test into the next one's store
    (measured 2026-11-18, -n 2: test_a_chip_says_a_store_it_cannot_read's teardown found
    lists/default/heal/incidents.json.lock, its setup log "Default's retry (switched_on)
    failed: Refused: no heal incident hi-… is held")."""
    from modules.heal import policy, retry
    from tests.test_heal_policy import auto

    now = time.time() if now is None else now
    retries = []
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(retry, "run_soon",
                   lambda network, trigger, **kw: retries.append(dict(kw, trigger=trigger)))
        auto(NET, now=now, hours=hours)
    return policy.current(NET)


def chip_of(client) -> str:  # noqa: F811
    r = client.get(f"{CHIP}?list={NET}")
    assert r.status_code == 200, r.status_code
    return r.get_data(as_text=True)


class TestTheAutoChip:
    def test_nothing_is_drawn_in_dry_run_or_off(self, client):  # noqa: F811
        from modules.heal import policy

        # The lab is in dry run (tests/test_heal_decide.py's `lab`).
        assert policy.current(NET)["mode"] == "dry_run"
        assert chip_of(client).strip() == ""
        policy.turn_off(NET, actor="op@example.com", actor_verified="access")
        assert policy.current(NET)["mode"] == "off"
        assert chip_of(client).strip() == ""

    def test_in_auto_it_is_amber_says_until_in_local_time_and_opens_the_tab(self, client):  # noqa: F811
        cur = auto_on()
        assert cur["mode"] == "auto", cur["words"]
        body = chip_of(client)
        link = re.search(r'<a class="heal-auto-chip" href="([^"]+)"[^>]*>(.*?)</a>', body, re.S)
        assert link, body
        # C3748 (the operator, 2026-11-15): the chip opens the control strip for its network,
        # where Self-healing and AI troubleshooting are switched. Premise corrected (C3789,
        # the operator, 2026-11-15: "remove it from Needs attention; keep it only on
        # Incidents"): it opened Needs attention's strip before.
        assert link.group(1) == f"/v2/incidents?list={NET}#control-strip"
        words = link.group(2)
        assert re.sub(r"<[^>]+>", "", words).startswith("Self-healing: Auto until ")
        # The expiry is the policy's own, drawn by THE clock: its instant in `datetime`, the
        # UTC on its hover, the words in the viewer's zone.
        stamp = re.search(r'<time class="clock" datetime="([^"]+)"[^>]*title="([^"]+)"', words)
        assert stamp and stamp.group(1) == cur["until"], (stamp and stamp.group(1), cur["until"])
        assert "UTC" in stamp.group(2)
        # It reads itself again once, at the expiry.
        delay = int(re.search(r'hx-trigger="load delay:(\d+)s"', body).group(1))
        assert 2 * 3600 - 120 <= delay <= 2 * 3600 + 2, delay
        # Amber: the warn tokens, which have their dark values (tests/test_v2_theme.py).
        css = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "css",
                                "nmas-v2.css"), encoding="utf-8").read()
        rule = re.search(r"^\.heal-auto-chip \{(.*?)\}", css, re.S | re.M).group(1)
        assert "var(--warn-soft)" in rule and "var(--warn)" in rule and "var(--warn-line)" in rule

    def test_an_auto_not_in_force_draws_nothing(self, client):  # noqa: F811
        from modules.heal import policy

        expired = auto_on(now=time.time() - 3 * 3600, hours=1)
        assert (expired["mode"], expired["expired"]) == ("dry_run", True)
        assert chip_of(client).strip() == ""
        auto_on()
        assert policy.current(NET)["mode"] == "auto"
        policy.stop(actor="op@example.com", actor_verified="access", why="a test")
        assert policy.current(NET)["mode"] == "off"
        assert chip_of(client).strip() == ""

    def test_several_networks_in_auto_say_how_many_and_name_the_soonest(self, monkeypatch):
        from modules import integration_groups
        from modules.heal import policy
        from tests.test_heal_policy import iso

        now = time.time()
        held = {"A": {"mode": "auto", "until": iso(now + 7200)},
                "B": {"mode": "dry_run", "until": ""},
                "C": {"mode": "auto", "until": iso(now + 600)}}
        monkeypatch.setattr(integration_groups, "network_names", lambda: list(held))
        monkeypatch.setattr(policy, "current", lambda net, now=None, kill=None: held[net])
        got = L.heal_auto(now)
        assert (got["on"], got["network"], got["until"], got["n"], got["networks"]) == (
            True, "C", held["C"]["until"], 2, ["C", "A"])
        assert got["reread_s"] in (600, 601)
        import app as APP
        from flask import render_template
        with APP.app.test_request_context(f"{CHIP}?list={NET}"):
            body = render_template("v2/_heal_auto_chip.html", a=dict(got, error=""))
        assert "Self-healing: Auto on 2 networks until" in re.sub(r"<[^>]+>", "", body)
        # C3748: the chip opens the soonest network's control strip, on Incidents since C3789
        # (premise corrected: on Needs attention before).
        assert 'href="/v2/incidents?list=C#control-strip"' in body and "on C, A:" in body

    @staticmethod
    def _chip(monkeypatch, held, now):
        from modules import integration_groups
        from modules.heal import policy

        monkeypatch.setattr(integration_groups, "network_names", lambda: list(held))
        monkeypatch.setattr(policy, "current", lambda net, now=None, kill=None: held[net])
        got = L.heal_auto(now)
        import app as APP
        from flask import render_template
        with APP.app.test_request_context(f"{CHIP}?list={NET}"):
            return got, render_template("v2/_heal_auto_chip.html", a=dict(got, error=""))

    def test_until_off_chip_does_not_poll(self, monkeypatch):
        """The correctness review's G4-D4: an Auto with no expiry ("until turned off",
        cd0aa4cc) stores ``until`` empty; the chip read it as ending now, re-read itself every
        second in every open tab, and said "until at an unrecorded time"."""
        now = time.time()
        got, body = self._chip(monkeypatch, {"A": {"mode": "auto", "until": ""}}, now)
        assert (got["auto"], got["network"], got["reread_s"]) == (True, "A", 0), got
        assert "load delay" not in body and "hx-get" not in body, body
        words = re.sub(r"<[^>]+>", "", body)
        assert "unrecorded time" not in words and "Self-healing: Auto until turned off" in \
            words, words

    def test_an_auto_with_an_expiry_comes_before_one_until_turned_off(self, monkeypatch):
        from tests.test_heal_policy import iso

        now = time.time()
        held = {"A": {"mode": "auto", "until": ""}, "C": {"mode": "auto", "until": iso(now + 600)}}
        got, body = self._chip(monkeypatch, held, now)
        assert (got["network"], got["networks"]) == ("C", ["C", "A"]), got
        assert got["reread_s"] in (600, 601), got
        assert 'hx-trigger="load delay:60' in body, body

    def test_a_mode_that_cannot_be_read_is_said(self, client, monkeypatch):  # noqa: F811
        """The route's own answer when the read raises (called in a request, its template
        drawn): said, never drawn as nothing."""
        import app as APP
        from routes import incidents_v2

        def unreadable(now=None):
            raise OSError("the registry")
        monkeypatch.setattr(L, "heal_auto", unreadable)
        with APP.app.test_request_context(f"{CHIP}?list={NET}"):
            body = incidents_v2.heal_auto().get_data(as_text=True)
        assert "Self-healing: mode not known" in body and "could not be read (OSError)" in body


class TestTheChipsAndTheEmptyList:
    def test_the_chips_say_the_open_count_and_the_mode(self, planted, client):  # noqa: F811
        """Premise corrected (the operator, 2026-11-14, board T: "Remove the 'N open' chip from
        Incidents in the sidebar ... no Self-healing chip in the sidebar at all; the sidebar is
        navigation only. Instead, a status chip in the top bar"; the name predates it): the
        sidebar draws no count chip and no mode chip, whatever is open, and the top bar's chip
        says the mode, from the policy itself: nothing in dry run, "Auto until" in Auto."""
        from modules.heal import policy
        page = client.get(f"/v2/incidents?list={NET}").get_data(as_text=True)
        nav = page.split('<nav', 1)[1].split('</nav>', 1)[0]
        assert L.page(NET, "open")["total"] >= 1, "incidents are open"
        assert "nav-chip" not in nav and not re.search(r">\s*\d+ open\s*<", nav), nav
        assert policy.current(NET)["mode"] == "dry_run" and L.heal_auto()["auto"] is False
        assert chip_of(client).strip() == ""
        cur = auto_on()
        assert cur["mode"] == "auto" and L.heal_auto()["network"] == NET
        assert "Self-healing: Auto until " in re.sub(r"<[^>]+>", "", chip_of(client))

    def test_a_chip_says_a_store_it_cannot_read(self, planted, client, monkeypatch):  # noqa: F811
        """Premise corrected (board T, the operator 2026-11-14: the sidebar's chips removed;
        the name predates it): the top bar's chip, its store unreadable (the installation's
        settings, where the stop switch is kept), says so, never drawn as nothing."""
        from modules.config import SettingsUnreadable
        from modules.heal import policy

        def torn(*_a, **_k):
            raise SettingsUnreadable("user_settings.json: torn")
        monkeypatch.setattr(policy, "stopped", torn)
        with pytest.raises(SettingsUnreadable):
            L.heal_auto()
        before = {k: open(p, "rb").read() for k, p in _stores().items()}
        body = chip_of(client)
        assert {k: open(p, "rb").read() for k, p in _stores().items()} == before, \
            "the chip's read wrote nothing"
        assert "Self-healing: mode not known" in body and "could not be read" in body, body

    def test_an_empty_network_says_so(self, client):  # noqa: F811
        p = L.page(NET, "open")
        assert (p["total"], p["groups"], p["unreadable"]) == (0, [], [])
        body = drawn(p)
        assert f"No incident is open on {NET}." in body and 'class="inc-row"' not in body

    def test_the_answer_comes_before_the_periods_board(self, planted, client):  # noqa: F811
        """Stage 5 step 6 (the answer within the first screen): the page's sentence ("N open
        · ..." or "No incident is open") leads the live region, and the period's board, its
        evidence, follows it; it was drawn under the board, last on the first screen."""
        page = client.get(f"/v2/incidents?list={NET}").get_data(as_text=True)
        live = page.split('id="incidents-live"', 1)[1]
        assert "data-board" in live, "the page draws the period's board"
        assert live.index('class="inc-list-sum"') < live.index("data-board"), \
            "the answer is drawn after the board"
        p = L.page(NET, "open")
        assert p["total"] >= 1, "incidents are open, so the answer is their counts"
        assert f'data-total="{p["total"]}"' in live.split("data-board", 1)[0], \
            "the sentence before the board is the open tab's count"


def tags(body: str, attr: str) -> list:
    """Every element of *body* carrying *attr*, as (tag, its attributes), in page order."""
    from html.parser import HTMLParser

    found = []

    class _P(HTMLParser):
        def handle_starttag(self, tag, attrs):
            got = dict(attrs)
            if attr in got:
                found.append((tag, got))
    _P().feed(body)
    return found


def asked(url: str) -> tuple:
    """A URL as (its path, its query as one value a key)."""
    from urllib.parse import parse_qs, urlsplit

    u = urlsplit(url)
    return u.path, {k: v[0] for k, v in parse_qs(u.query).items()}


class TestTheQueueBesideTheCase:
    """The UX fork's step 9b (board incident-queue; docs/UX_FORK.md row 9): at a desktop's
    width the list is a queue, and a row's case is drawn beside it from the case's own page;
    its address this page's with ``case``. Each expectation is read from the list's model and
    the case's own page, never from the template."""

    def test_each_row_asks_the_list_for_its_case_and_pushes_that_address(
            self, planted, client):  # noqa: F811
        model = listed(L.page(NET, "open"))
        body = client.get(f"/v2/incidents?list={NET}").get_data(as_text=True)
        rows = {a["hx-get"]: a for _t, a in tags(body, "data-case-row")}
        with_page = {i: r for i, r in model.items() if r["href"]}
        assert with_page, "the open tab holds incidents with a page"
        assert len(rows) == len(with_page), sorted(rows)
        for got, a in rows.items():
            path, q = asked(got)
            assert path == "/v2/incidents" and q["list"] == NET and q["tab"] == "open", got
            row = with_page[q["case"]]
            # The case beside the queue, and the queue again with the row marked; the address
            # pushed is the list's with the case; the link itself still the case's own page.
            assert (a["hx-select"], a["hx-target"], a["hx-swap"], a["hx-select-oob"],
                    a["hx-push-url"]) == ("#inc-case", "#inc-case", "outerHTML",
                                          "#incidents-live", "true"), a
            assert a["href"] == row["href"], a

    def test_a_case_is_drawn_from_its_own_page_and_its_row_is_marked(self, planted,
                                                                     client):  # noqa: F811
        iid = planted["healed"]["page"]
        own = IP.page(NET, iid, attention={})
        assert own["kind"] == "page" and own["resolved"], "a healed incident is on Closed"
        body = client.get(f"/v2/incidents?list={NET}&tab=closed&case={iid}").get_data(
            as_text=True)
        (_t, pane), = tags(body, "data-case")
        assert pane["data-case"] == iid
        (_t, load), = tags(body, "data-case-load")
        from modules.heal import incidents as HI
        # THE incident address (`incident_href`, the one builder), and a selection its own
        # page holds.
        assert load["hx-get"] == load["data-case-load"] == HI.incident_href(
            NET, iid, device=own["device"]), load
        assert (load["hx-select"], load["hx-trigger"]) == ("#incident-live", "load"), load
        case_page = client.get(load["hx-get"]).get_data(as_text=True)
        assert 'id="incident-live"' in case_page and own["title"] in case_page
        marked = [a["data-incident"] for _t, a in tags(body, "data-incident")
                  if a.get("aria-current") == "true"]
        assert marked == [iid], marked
        (_t, live), = [t for t in tags(body, "hx-get") if t[1].get("id") == "incidents-live"]
        assert asked(live["hx-get"])[1].get("case") == iid, \
            "the queue's own redraw keeps the row marked"

    def test_no_case_asks_for_one_and_an_empty_list_draws_no_pane(self, planted,
                                                                  client):  # noqa: F811
        body = client.get(f"/v2/incidents?list={NET}").get_data(as_text=True)
        assert L.page(NET, "open")["total"] >= 1
        (_t, pane), = tags(body, "data-case")
        assert pane["data-case"] == "" and not tags(body, "data-case-load")
        assert "Choose an incident to see its case." in body

    def test_an_empty_network_draws_the_list_alone(self, client):  # noqa: F811
        p = L.page(NET, "open")
        assert p["total"] == 0
        assert not tags(drawn(p, case=""), "data-case")

    @pytest.mark.parametrize("asked_for", ["", "   ", "a/b", "a b", "a\\b", "x" * 81, "x\x00"])
    def test_a_case_that_is_no_id_is_not_drawn(self, planted, client, asked_for):  # noqa: F811
        from routes import incidents_v2 as R

        assert R.chosen_case(asked_for) == ""
        body = client.get("/v2/incidents", query_string={"list": NET, "case": asked_for}
                          ).get_data(as_text=True)
        assert not tags(body, "data-case-load")

    def test_an_id_is_taken_whole(self):
        from routes import incidents_v2 as R

        longest = "hi-" + "a" * (R.CASE_MOST - 3)
        assert R.chosen_case(f" {longest} ") == longest
        assert R.chosen_case(longest + "b") == ""


def _browser():
    from tests import browser

    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the model's and the template's checks "
                    "above still run")
    return browser


class TestTheSwitchesStayPut:
    """C3848 (the operator, 2026-11-16: "the switch must not move while the run part below it
    changes"): in Firefox, on Incidents, the control strip's two switches keep their boxes while
    a batch run appears below them, grows to its devices and leaves, each drawn by the strip's
    own re-read (`nmas:device_progress`), as a running batch announces."""

    #: Each switch's box, how many run parts the strip draws, and the strip's height.
    BOXES = ("var s = document.getElementById('control-strip');"
             " if (!s) return null;"
             " var b = Array.prototype.map.call(s.querySelectorAll('button.ctl-switch'),"
             " function (e) { var r = e.getBoundingClientRect();"
             " return [r.left, r.top, r.width, r.height]; });"
             " return b.length === 2 ? {boxes: b, runs: s.querySelectorAll('.ctl-run').length,"
             " height: s.getBoundingClientRect().height, text: s.textContent} : null;")

    @staticmethod
    def running(devices: int) -> dict:
        """A batch run as `control_strip._run_card` draws one running: its steps and
        *devices* device rows."""
        from modules import run_stepper as RS
        from modules.heal import batch

        rec = RS.from_record(batch.STEPS, [], ended=False, labels=batch.STEP_LABELS)
        rows = [RS.row(batch.SWITCH, "running", rec["steps"], device=False)]
        rows += [RS.row(f"edge-{i}", "running", [], detail="restoring")
                 for i in range(devices)]
        return {"job": "c3848", "state": "running", "outcome": "", "ended": False,
                "words": f"Restoring {devices} open problems the switch named.",
                "stepper": RS.card(rows, label=batch.SWITCH, key="heal-batch"),
                "started_at": time.time(), "line": None}

    def test_c3848_the_switches_keep_their_place_as_the_run_below_changes(
            self, client, monkeypatch):  # noqa: F811
        browser = _browser()
        import app as APP
        from modules import control_strip

        held = {"run": None}
        monkeypatch.setattr(control_strip, "batch_run", lambda network, now=None: held["run"])
        progress = ("document.body.dispatchEvent(new Event('nmas:device_progress'));"
                    " return 1")
        reads = []
        with browser.Served(APP.app) as srv, browser.Browser() as b:
            try:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": 1280, "height": 900})
                b.go(srv.url(f"/v2/incidents?list={NET}"))
                reads.append(b.wait_for(f"var g = (function () {{ {self.BOXES} }})();"
                                        " return g && g.runs === 0 && g;", 15))
                # Each state waits for its own words, so no read is the swap before it.
                for state in (self.running(2), self.running(9), None):
                    held["run"] = state
                    want, words = (0, "") if state is None else (1, state["words"])
                    b.js(progress)
                    reads.append(b.wait_for(
                        f"var g = (function () {{ {self.BOXES} }})();"
                        f" return g && g.runs === {want} && g.text.indexOf({words!r}) >= 0"
                        " && g;", 15))
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()
        assert [r["runs"] for r in reads] == [0, 1, 1, 0], reads
        assert reads[2]["height"] > reads[1]["height"] > reads[0]["height"], (
            f"the run part did not appear and grow below the switches: {reads}")
        assert all(r["boxes"] == reads[0]["boxes"] for r in reads), (
            f"a switch moved as the run below it changed: {[r['boxes'] for r in reads]}")


class TestPressedInARealBrowser:
    #: The sidebar as the browser drew it: its headings and its items, in order.
    SIDEBAR = ("return Array.prototype.map.call(document.querySelectorAll("
               "'nav.sidebar .nav-head, nav.sidebar .nav-item > span:first-of-type'),"
               " function (e) { return e.textContent.trim(); })")
    WHERE = "return location.pathname + location.search"

    def test_the_sidebars_troubleshooting_section_opens_its_pages(self, planted):
        browser = _browser()
        import app as APP

        with browser.Served(APP.app) as srv, browser.Browser() as b:
            try:
                b.go(srv.url(f"/v2/devices?list={NET}"))
                before = b.wait_for(self.SIDEBAR)
                b.click('nav.sidebar a.nav-item[href^="/v2/incidents"]')
                landed = b.wait_for("return location.pathname === '/v2/incidents' &&"
                                    " document.querySelector('.inc-list-sum') &&"
                                    " [location.search, document.querySelector("
                                    "'nav.sidebar a.nav-item.active span').textContent,"
                                    " document.querySelector('.inc-list-sum').textContent"
                                    ".trim()]")
                after = b.js(self.SIDEBAR)
                # Navigation only: each item of the section is its icon and its label (the
                # operator, 2026-11-14: no chip on either).
                kids = b.js("return Array.prototype.map.call(document.querySelectorAll("
                            "'nav.sidebar a.nav-item[href^=\"/v2/incidents\"],"
                            " nav.sidebar a.nav-item[href*=\"tab=heal\"]'), function (a) {"
                            " return Array.prototype.map.call(a.children, function (c) {"
                            " return c.tagName.toLowerCase(); }).join(' '); })")
                # Premise corrected (board T, 2026-11-14: the sidebar's "N open" chip removed):
                # the open count is the page's own Open tab's, read in the browser.
                count = b.wait_for("var t = document.querySelector('a.tab[data-tab=open]');"
                                   " return t && t.textContent.trim()")
                # The operator, 2026-11-28: Self-healing left the sidebar (it only opened
                # Settings' Self-healing tab): no sidebar item leads there.
                heal = b.js("return document.querySelectorAll("
                            "'nav.sidebar a[href*=\"tab=heal\"]').length")
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()
        # Premise corrected (C4452, docs/UX_FORK.md; the operator, 2026-12-03, "Approve all"):
        # no section headings; Incidents is a destination after Map, and its pages, Incidents
        # and Fixes, are drawn beneath it once it is open. Self-healing is not drawn (the
        # operator, 2026-11-28: "Remove it from the sidebar").
        assert not [s for s in before if s.isupper()], before
        # Premise corrected again (the fork's step 9c, board self-healing; the proposal the
        # operator approved 2026-12-03, later than 2026-11-28's removal: "Incidents ›
        # Self-healing as one control panel"): its pages are Incidents and Self-healing, whose
        # Fixes tab is the Fixes page; Self-healing is a page now, never Settings' tab.
        assert before[before.index("Map") + 1] == "Incidents", before
        assert "Self-healing" not in before and "Fixes" not in before, before
        section = after[after.index("Incidents") + 1:after.index("Monitoring")]
        assert section == ["Incidents", "Self-healing"], after
        # Premise corrected (C4084, the operator, 2026-11-18: "'Closed but not confirmed' stays
        # open and needs a person"; C3876 had put the rolled-back heal its store closed on
        # Closed): it is on Open, as TestTheRows holds: 3 open.
        assert landed[1] == "Incidents" and landed[2].startswith("3 open"), landed
        # The destination is its icon and its label; its page beneath it the label alone.
        assert kids == ["svg span", "span"], kids
        assert count == "Open · 3", count
        assert heal == 0, heal

    def test_a_row_opens_its_incident_whose_breadcrumb_leads_back_and_search_narrows(
            self, planted):
        browser = _browser()
        import app as APP

        healed, busy = planted["healed"]["page"], planted["busy"]
        with browser.Served(APP.app) as srv, browser.Browser() as b:
            try:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": 1440, "height": 900})
                b.go(srv.url(f"/v2/incidents?list={NET}"))
                b.wait_for("return document.querySelector('.inc-list-sum')")
                b.click('nav.tabs a[data-tab="closed"]')
                b.wait_for("return /tab=closed/.test(location.search) &&"
                           " document.querySelector('.inc-row')")
                # Premise corrected (the UX fork's step 9b, board incident-queue; the operator,
                # 2026-12-03, "Approve all", and 2026-12-04, "continue with 9b"): at a
                # desktop's width a row's title draws its case beside the list, and the case's
                # own page is one link above it, "Open on its own page".
                b.click(f'li[data-incident="{healed}"] a.inc-row-title')
                b.wait_for("return document.querySelector('#inc-case #incident-live')")
                b.click("#inc-case .inc-case-own a")
                on_page = b.wait_for(
                    f"return location.pathname === '/v2/incident/{healed}' &&"
                    " Array.prototype.map.call(document.querySelectorAll("
                    "'nav.crumbs a'), function (a) { return a.textContent.trim(); })")
                b.click('nav.crumbs a[href*="tab=closed"]')
                back = b.wait_for("return location.pathname === '/v2/incidents' &&"
                                  " Array.prototype.map.call(document.querySelectorAll("
                                  "'.inc-row'), function (r) { return r.dataset.incident; })")
                b.go(srv.url(f"/v2/incidents?list={NET}"))
                b.wait_for("return document.getElementById('inc-q')")
                # Board R5 (approved 2026-11-15): the search sits behind one "Search or
                # filter…" link, opened by a person's press before it is typed into.
                b.click("details.inc-search > summary")
                b.wait_for("return document.querySelector('details.inc-search').open")
                b.type("#inc-q", busy["related"])
                b.click(".inc-list-filter button[type=submit]")
                found = b.wait_for("return /q=/.test(location.search) &&"
                                   " Array.prototype.map.call(document.querySelectorAll("
                                   "'.inc-row'), function (r) { return r.dataset.incident; })")
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()
        assert on_page == ["Incidents", "Closed"], on_page
        # Premise corrected (C4084, the operator, 2026-11-18: "'Closed but not confirmed' stays
        # open and needs a person"; C3876 had put the rolled-back heal its store closed on
        # Closed after the healed one): Closed holds the heal Mercury fixed alone.
        assert back == [healed], back
        assert found == [busy["related"]], found

    #: The queue and its case as the browser drew them: the address, the pane's case and the
    #: case's own title in it, the marked rows, and whether the pane is displayed.
    QUEUE = ("var p = document.getElementById('inc-case');"
             " var t = p && p.querySelector('#incident-live #inc-title');"
             " return {where: location.pathname + location.search,"
             " pane: p ? p.dataset.case : null, shown: !!p && p.getClientRects().length > 0,"
             " title: t ? t.textContent.trim() : null,"
             " marked: Array.prototype.map.call(document.querySelectorAll("
             "'.inc-row[aria-current=true]'), function (r) { return r.dataset.incident; })}")

    def test_a_row_draws_its_case_beside_the_queue_kept_by_a_reload_cleared_by_back(
            self, planted):
        browser = _browser()
        import app as APP

        iid = planted["busy"]["page"]
        own = IP.page(NET, iid, attention={})
        assert own["kind"] == "page" and not own["resolved"], "the busy incident is open"
        with browser.Served(APP.app) as srv, browser.Browser() as b:
            try:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": 1440, "height": 900})
                b.go(srv.url(f"/v2/incidents?list={NET}"))
                before = b.wait_for("var q = (function () {" + self.QUEUE + "})();"
                                    " return document.querySelector('.inc-case-none') && q")
                b.click(f'li[data-incident="{iid}"] a.inc-row-title')
                chosen = b.wait_for("var q = (function () {" + self.QUEUE + "})();"
                                    " return q.title && q")
                b.go(srv.url(chosen["where"]))
                reloaded = b.wait_for("var q = (function () {" + self.QUEUE + "})();"
                                      " return q.title && q")
                b.js("history.back(); return 1")
                b.wait_for("return location.search.indexOf('case=') < 0")
                gone = b.wait_for("var q = (function () {" + self.QUEUE + "})();"
                                  " return document.querySelector('.inc-case-none') && q")
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()
        assert (before["pane"], before["shown"], before["marked"]) == ("", True, []), before
        path, q = asked(chosen["where"])
        assert path == "/v2/incidents" and q["case"] == iid, chosen
        assert (chosen["pane"], chosen["title"], chosen["marked"]) == (iid, own["title"],
                                                                      [iid]), chosen
        assert {k: reloaded[k] for k in ("pane", "title", "marked")} == {
            k: chosen[k] for k in ("pane", "title", "marked")}, reloaded
        assert (gone["pane"], gone["marked"]) == ("", []), gone

    def test_under_the_splits_width_a_row_and_a_case_address_open_the_cases_page(
            self, planted):
        browser = _browser()
        import app as APP

        iid = planted["busy"]["page"]
        with browser.Served(APP.app) as srv, browser.Browser() as b:
            try:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": 900, "height": 900})
                b.go(srv.url(f"/v2/incidents?list={NET}"))
                listed_ = b.wait_for("var q = (function () {" + self.QUEUE + "})();"
                                     " return document.querySelector('.inc-row') && q")
                b.click(f'li[data-incident="{iid}"] a.inc-row-title')
                pressed = b.wait_for(f"return location.pathname === '/v2/incident/{iid}'"
                                     " && location.pathname + location.search")
                b.go(srv.url(f"/v2/incidents?list={NET}&case={iid}"))
                sent = b.wait_for(f"return location.pathname === '/v2/incident/{iid}'"
                                  " && document.getElementById('incident-live')"
                                  " && location.pathname + location.search")
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()
        assert listed_["shown"] is False, listed_
        assert pressed == sent == f"/v2/incident/{iid}?list={NET}", (pressed, sent)


class TestTheAutoChipInARealBrowser:
    """In Firefox, on the fork's top bar (C4452, docs/UX_FORK.md step 2; the operator,
    2026-12-03, "Approve all"): in Auto the top bar's Status dot is amber, and its menu, opened,
    carries the chip with its words whole, amber, on the screen, at 1440, 1280 and 500 px.
    Auto lives in the menu, so nothing in the bar moves when it ends (the bar read once nothing
    in it is still changing). Pressed, the chip opens the network's control strip.

    Premise corrected from the bar's own chip (board T; the operator, 2026-11-14 and 2026-11-15,
    C3748 and C3789): a chip just before the AI chip, "Auto" alone up to 1366 px."""

    #: The Status menu's dot and the chip in it: their colours, the chip's box, the words it
    #: shows (its visible part), the screen's width and the amber tokens to compare with.
    STATUS = ("var w = window, d = document, s = d.getElementById('nmas-status'),"
              " c = d.querySelector('#nmas-heal-auto .heal-auto-chip'),"
              " ai = d.getElementById('nmas-ai');"
              " if (!s || !c || !ai || /reading/.test(ai.textContent)) return null;"
              " function box(e) { var r = e.getBoundingClientRect();"
              " return [r.left, r.right, r.top, r.bottom]; }"
              " function token(n) { var p = d.createElement('span');"
              " p.style.background = 'var(--' + n + ')'; d.body.appendChild(p);"
              " var v = getComputedStyle(p).backgroundColor; p.remove(); return v; }"
              " var shown = Array.prototype.filter.call(c.children, function (k) {"
              " return k.getBoundingClientRect().width > 1; }).map(function (k) {"
              " return k.textContent.trim(); });"
              " return {open: s.open, chip: box(c), width: w.innerWidth, shown: shown,"
              " dot: getComputedStyle(s.querySelector('.status-dot')).backgroundColor,"
              " bg: getComputedStyle(c).backgroundColor, warn: token('warn'),"
              " warn_soft: token('warn-soft')};")
    #: The bar once nothing in it is still changing: every item's box, read twice 0.3 s apart
    #: and equal (the AI chip and the strip arrive on their own).
    BAR = ("return JSON.stringify(Array.prototype.map.call(document.querySelectorAll("
           "'header.topbar > *'), function (e) { var r = e.getBoundingClientRect();"
           " return [r.left, r.right]; }))")
    REMOVE = "document.getElementById('nmas-heal-auto').innerHTML = ''; return 1"

    def settled(self, b, bound=10.0):
        """The bar (`BAR`) once two reads 0.3 s apart agree; fails naming the reads."""
        reads, deadline = [b.js(self.BAR)], time.monotonic() + bound
        while True:
            time.sleep(0.3)
            reads.append(b.js(self.BAR))
            if reads[-1] == reads[-2]:
                return reads[-1]
            if time.monotonic() > deadline:
                raise AssertionError(f"the top bar did not settle within {bound} s: {reads}")

    #: A desktop, a laptop and a phone (500 px, the narrowest window geckodriver makes;
    #: tests/browser.py).
    @pytest.mark.parametrize("width", [1440, 1280, 500])
    def test_it_is_in_the_status_menu_the_dot_amber_and_the_bar_unmoved(self, client, width):  # noqa: F811
        browser = _browser()
        import app as APP

        cur = auto_on()
        assert cur["mode"] == "auto"
        with browser.Served(APP.app) as srv, browser.Browser() as b:
            try:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": width, "height": 900})
                b.go(srv.url(f"/v2/devices?list={NET}"))
                closed = b.wait_for(self.STATUS, 15)
                bar_with = self.settled(b)
                b.click("#nmas-status > summary")
                b.wait_for("return document.getElementById('nmas-status').open", 5)
                got = b.js(self.STATUS)
                b.js("document.getElementById('nmas-status').open = false; return 1")
                b.js(self.REMOVE)
                bar_without = self.settled(b)
                # Pressed, it opens the control strip for the network (C3748, C3789).
                b.go(srv.url(f"/v2/devices?list={NET}"))
                b.wait_for("return !!document.querySelector('#nmas-heal-auto .heal-auto-chip')",
                           15)
                b.click("#nmas-status > summary")
                b.wait_for("return document.getElementById('nmas-status').open", 5)
                b.click("#nmas-heal-auto a.heal-auto-chip")
                opened = b.wait_for("return location.pathname === '/v2/incidents' && "
                                    "!!document.querySelector('#control-strip [data-ctl=heal]')"
                                    " && location.pathname + location.search + location.hash",
                                    15)
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()
        assert opened == f"/v2/incidents?list={NET}#control-strip", opened
        assert not closed["open"] and closed["dot"] == closed["warn"], (
            f"the closed Status dot is not amber: {closed}")
        chip = got["chip"]
        assert got["open"] and got["width"] == width, got
        assert 0 <= chip[0] and chip[1] <= width and chip[1] > chip[0], f"off the screen: {got}"
        assert got["bg"] == got["warn_soft"], f"not amber: {got['bg']} against {got['warn_soft']}"
        assert len(got["shown"]) == 1 and got["shown"][0].startswith(
            "Self-healing: Auto until "), got["shown"]
        # Auto is in the menu, not the bar: the bar's items are where they were without it, and
        # none runs past the screen.
        assert bar_with == bar_without, (bar_with, bar_without)
        boxes = [x for x in json.loads(bar_with) if x[1] > x[0]]
        assert max(r for _l, r in boxes) <= width, bar_with




class TestThePageReadsTheHeldListUncopied:
    """C4644: on the NMAS host `held`'s deep copy of 583 rows was 0.24 of a warm Incidents
    page's 0.44 s. The page and Home's tile read the held list uncopied (`held_shared`); the
    page copies each row of its tab before marking it acknowledged, so no mark reaches the
    held list."""

    @pytest.fixture
    def shared(self, planted, monkeypatch):
        import copy

        import modules.attention_store as AS
        from modules import invalidation

        monkeypatch.setattr(AS, "COMPUTE_ON_READ", False)
        monkeypatch.setattr(L, "_held", {})
        value = L.rows(NET)
        assert value["rows"], "the fixture's floor: rows to draw"
        L.hold(NET, value, invalidation.generation())
        copied, real = [], copy.deepcopy
        monkeypatch.setattr(copy, "deepcopy",
                            lambda x, *a, **k: copied.append(id(x)) or real(x, *a, **k))
        return {"value": value, "copied": copied, "before": real(value)}

    def test_the_page_draws_the_held_list_without_a_deep_copy(self, shared):
        p = L.page(NET)
        assert listed(p)
        assert id(shared["value"]) not in shared["copied"]
        assert shared["value"] == shared["before"]

    def test_home_s_tile_counts_the_held_list_without_a_deep_copy(self, shared):
        from modules import home_tiles as HT
        tile = HT.open_incidents(NET)
        assert id(shared["value"]) not in shared["copied"]
        assert tile["value"] == sum(1 for r in shared["value"]["rows"] if not r["resolved"])

    def test_an_acknowledgement_marks_the_page_s_row_never_the_held_one(self, shared,
                                                                       monkeypatch):
        from modules import acknowledgements as ACK
        row = next(r for r in shared["value"]["rows"] if not r["resolved"] and r["ack_ids"])
        ack = {"row": row["ack_ids"][0], "by": "service:test", "why": "known and watched"}
        monkeypatch.setattr(ACK, "read", lambda *a, **k: {"state": "ok", "rows": [ack]})
        monkeypatch.setattr(ACK, "current", lambda rows, *a, **k: list(rows))
        p = L.page(NET)
        assert "known and watched" in listed(p)[row["id"]]["acknowledged"]
        assert shared["value"] == shared["before"]

    def test_the_page_is_the_page_a_fresh_computation_draws(self, shared, monkeypatch):
        import modules.attention_store as AS
        drawn_held = L.page(NET)
        monkeypatch.setattr(AS, "COMPUTE_ON_READ", True)
        drawn_now = L.page(NET)
        drawn_held.pop("read_at")
        drawn_now.pop("read_at")
        assert drawn_held == drawn_now
