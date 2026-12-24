"""Troubleshooting › Fixes and a fix's page (a61bb071, C3849 pieces 2 to 4; the operator,
2026-11-16): the list's filters and counts (`fix_page.listing`: a deleted fix only under its
filter, a search by name), and what each check of a fix reads and cannot prove on a down port,
from its own module's declaration (`errdisable.SAYS` through `fix_page._check`).

The store through tests/test_saved_plans.py's `store` fixture (a verified run saved as a fix by
its own writer). Paid for docs/FAST_LANE_DEBT.md's row for a61bb071 ("C3849 pieces 2 to 4"),
the debt pass, 2026-11-18.

Each test holds one purpose:
- the list counts the saved and built-in fixes, shows a deleted one only under the Deleted
  filter and counts it, and a search keeps the fixes it names;
- a check says what its module declares for the fix's own cause, every cause labelled for a fix
  that takes more than one, and a check its module declares nothing of says its own read;
- the count line says whether any fix has run, "none has run yet" before any run record;
- at phone width each fix is a block that fits its card, never a table wrapping its names a
  few letters to a line (C4577), in a real browser.
"""
from modules import fix_page as FP
from modules.heal import errdisable as ED
from modules.nsot import command_plan as CP
from modules.nsot import saved_plans as S
from tests.test_saved_plans import NET, WHO, script, store  # noqa: F401

CLEARED = {"name": "The cause has cleared", "expect": "errdisable.cause_cleared"}


def keys(listing: dict) -> set:
    return {r["key"] for r in listing["rows"]}


def test_the_list_counts_and_filters_and_a_deleted_fix_shows_only_under_its_filter(
        store):  # noqa: F811
    kept = script(store)
    gone = script(store, run_id=store["run"](), name="Port security recovery")
    S.retire(gone["key"], network=NET, reason="replaced by the BPDU fix", **WHO)
    every = FP.listing(NET)
    assert (every["saved"], every["deleted"]) == (1, 1), every
    assert every["total"] == every["saved"] + every["built"] and every["built"] >= 1
    assert kept["key"] in keys(every) and gone["key"] not in keys(every)
    # The groups are not carried since 67b90db3; ``shown`` is their count: the default list
    # holds the saved and the built-in fixes, never the deleted.
    assert every["shown"] == every["saved"] + every["built"], every["shown"]
    deleted = FP.listing(NET, kind="deleted")
    assert keys(deleted) == {gone["key"]}
    assert deleted["shown"] == 1, deleted["shown"]
    saved = FP.listing(NET, kind="saved")
    assert keys(saved) == {kept["key"]}
    found = FP.listing(NET, q="bpdu GUARD")
    assert kept["key"] in keys(found) and gone["key"] not in keys(found)
    assert FP.listing(NET, q="no fix is named this")["rows"] == []


def test_a_check_says_what_its_module_declares_for_the_fixs_own_cause(store):  # noqa: F811
    e = script(store)
    f = S.fixes(NET)[e["key"]]
    t = CP.parse(S.read()["plans"][e["key"]]["template"])
    said = ED.SAYS["check_cause_cleared"]["bpduguard"]
    got = FP._check(f, t, CLEARED)
    assert got == {"name": CLEARED["name"], "reads": said["reads"],
                   "limits": [{"label": "", "words": said["limit"]}]}, got


def test_a_fix_for_either_cause_labels_each_and_an_undeclared_check_says_its_read(
        store):  # noqa: F811
    e = script(store)
    t = CP.parse(S.read()["plans"][e["key"]]["template"])
    got = FP._check({}, t, CLEARED)
    labels = [x["label"] for x in got["limits"]]
    assert labels == [ED.CAUSES["bpduguard"], ED.CAUSES["psecure-violation"]], labels
    assert got["reads"].startswith(f"{ED.CAUSES['bpduguard']}: ")
    assert f"; {ED.CAUSES['psecure-violation']}: " in got["reads"]
    plain = {"name": "The port reads connected", "read": "show interfaces status",
             "expect": "errdisable.port_connected"}
    assert FP._check({}, t, plain) == {"name": plain["name"], "reads": "show interfaces status",
                                       "limits": []}
    recovery = {"name": "The switch does not recover the cause itself",
                "read": "show errdisable recovery", "expect": "errdisable.not_recovering_itself"}
    assert FP._check({}, t, recovery)["reads"] == ED.SAYS["check_no_recovery"]["reads"]


def test_a_condition_is_said_in_words_never_its_key_spliced_in():
    """C4032: Fixes' column said the two telemetry built-ins' condition as "its telemetry
    telemetry-lost"; every matchable condition is said by the plain-words table, its key never
    in the words (only err-disabled's, whose words are the key's own, keeps it)."""
    from modules import problem as P
    assert FP._cond_words({"condition": "telemetry_lost"}) == "its telemetry lost"
    assert FP._cond_words({"condition": "neighbour_down"}) == "a routing neighbour down"
    for cond in P.MATCHABLE:
        words = FP._cond_words({"condition": cond})
        if cond != "err_disabled":
            assert cond.replace("_", "-") not in words, (cond, words)
    assert FP._cond_words({"condition": "err_disabled", "cause": "BPDU guard",
                           "port_role": "access"}) == \
        "a switch port err-disabled by BPDU guard, on an access port"


def test_the_count_line_says_whether_any_fix_has_run(store):  # noqa: F811
    """Stage 5 step 6 (the survey's Fixes line: "Add the state to the count line ('none has
    run yet')"): with no run record the listing counts no fix as run and the count line says
    "none has run yet"; once a verified run is saved as a fix, that fix counts as run and the
    line names how many have."""
    import re

    import app as A

    def line():
        r = A.app.test_client().get(f"/v2/fixes?list={NET}")
        assert r.status_code == 200, r.status_code
        html = r.get_data(as_text=True)
        return re.sub(r"\s+", " ", html.split('class="inc-list-sum"', 1)[1].split("</p>", 1)[0])
    before = FP.listing(NET)
    assert "none has run yet" in line(), line()
    assert (before.get("ran"), before.get("runs_capped")) == (0, False), before
    script(store)
    after = FP.listing(NET)
    assert after["ran"] >= 1 and after["ran"] <= after["total"], after
    said = line()
    assert f"{after['ran']} {'has' if after['ran'] == 1 else 'have'} run" in said, said
    assert "none has run yet" not in said


def test_a_built_in_plan_s_name_is_a_summary_and_its_page_leads_with_it(store):  # noqa: F811
    """C3543 (UI_RULES, "a title is a summary of at most 70 characters"): a built-in plan's
    name was its words cut at the first colon, and one plan's first clause ran to 136 characters
    ("Restart an IOS-XE device's telemetry stack (its NETCONF-YANG processes, never the device),
    after …"), the fix page's h1. The name is cut at the first colon or bracket
    (`command_plan.name_of`), each built-in's at most 70, and its page's h1 draws it, the
    sentence it summarises on its hover (the card's lines are one line each, R5)."""
    import app as A

    plans = CP.builtin()
    assert len(plans) >= 3, sorted(plans)
    for t in plans.values():
        name = CP.name_of(t)
        assert name and len(name) <= 70 and t.words.startswith(name), (t.key, name)
    t = plans["telemetry-stack-restart"]
    assert CP.name_of(t) == "Restart an IOS-XE device's telemetry stack"
    r = A.app.test_client().get(f"/v2/fixes/{t.key}?list={NET}")
    assert r.status_code == 200, r.status_code
    tag, h1 = r.get_data(as_text=True).split('id="fx-title"', 1)[1].split(">", 1)
    assert h1.split("<", 1)[0].strip() == "Restart an IOS-XE device&#39;s telemetry stack", h1
    # The sentence the name summarises is on its hover, whole.
    assert "(its NETCONF-YANG processes, never the device), after the collector" in tag, tag
    # Reading the page saved nothing and ran nothing.
    assert S.read()["plans"] == {} and FP.listing(NET)["ran"] == 0


def test_every_built_in_plan_s_run_card_is_drawn(store):  # noqa: F811
    """C4574: Run… on a built-in's page raised (a name `run_card` never imported), so the press
    answered "Couldn't load" for every built-in. Each one's page offers Run…, and the address
    its button asks for answers with that plan's card."""
    import html as _h
    import re

    import app as A

    c, drawn = A.app.test_client(), 0
    for t in CP.builtin().values():
        page = c.get(f"/v2/fixes/{t.key}?list={NET}").get_data(as_text=True)
        asked = re.search(rf'hx-get="(/v2/fixes/{re.escape(t.key)}/run[^"]*)"', page)
        if asked is None:
            continue
        r = c.get(_h.unescape(asked.group(1)), headers={"HX-Request": "true"})
        assert r.status_code == 200, (t.key, r.status_code)
        card = r.get_data(as_text=True)
        assert 'id="fix-run-title">Run this fix</h2>' in card, (t.key, card)
        drawn += 1
    assert drawn >= 3, drawn


def test_at_phone_width_each_fix_is_a_block_that_fits_its_card(store):  # noqa: F811
    """C4577 (C3777's shot at 390 px: "Adde d line", "Mercu ry built- in"): in a real browser
    at Firefox's narrowest window (488 px, under the 700 px breakpoint) each fix's row is a
    block, the table fits its card with nothing scrolled sideways, and each cell but the name
    carries its column's name."""
    import pytest

    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the route tests above still run")
    import app as A

    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 488, "height": 900})
            b.go(srv.url(f"/v2/fixes?list={NET}"))
            b.wait_for("return !!document.querySelector('.fix-table tbody tr')", 20)
            # Pressed as a saved fix's change presses it (`saved_plans`): the live region
            # draws itself again, and the redrawn table is the one measured.
            from tests.test_swaps_in_a_browser import MARK_REDRAW, redrawn
            b.js(MARK_REDRAW, "fixes-live")
            b.js("document.body.dispatchEvent(new CustomEvent('nmas:saved_plans')); return 1")
            b.wait_for("return " + redrawn("fixes-live"), 20)
            got = b.js("var w = document.querySelector('.fix-table').closest('.table-wrap');"
                       "var rows = w.querySelectorAll('.fix-table tbody tr');"
                       "return {inner: window.innerWidth, scroll: w.scrollWidth,"
                       " client: w.clientWidth, rows: rows.length,"
                       " blocks: Array.prototype.filter.call(rows, function (r) {"
                       "   return getComputedStyle(r).display === 'block'; }).length,"
                       " labelled: w.querySelectorAll('.fix-table tbody td[data-l=Source]').length}")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert got["inner"] < 700 and got["rows"] >= 1, got
    assert got["blocks"] == got["rows"] == got["labelled"], got
    assert got["scroll"] <= got["client"] + 1, got
