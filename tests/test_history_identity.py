"""7.5's identity line on History (board HistoryIdentity, canvas version 112; C70's final step):
the commits in the window the filters draw, counted by their ``Actor-Verified:`` trailer, and a
filter keeping only those not signed in through the access proxy. Since C4459 (the UX
proposal: "an audit filter chip ('Unverified 11'), not a banner") the line is that chip.

- each commit event carries its trailer's value ("" before the trailer existed);
- the count: verified, host login, not verified (an unknown value too), before verification;
- the chip: the commits not verified counted, the rest on its hover; none drawn where nothing
  needs a look (every commit verified, or none shown), never "0 of 0";
- the filter keeps the commits not verified, survives a filter changed, and the chip pressed
  again undoes it.
"""

import html as _h
import re

from modules import history_sources as HS
from tests.test_device_v2 import _get, lab  # noqa: F401 (the fixture)
from tests.test_history_one_timeline import _commit


def _text(page):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _h.unescape(page)))


def _plant(repo):
    """Five of the fleet's own commits (each touches a file, as History's read needs), one per
    Actor-Verified value, the last with none (before the trailer existed)."""
    import os
    os.makedirs(os.path.join(repo, "profile"), exist_ok=True)
    for i, how in enumerate(("access", "access", "host-shell", "none", "")):
        path = os.path.join("profile", f"identity-{i}.yml")
        with open(os.path.join(repo, path), "w", encoding="utf-8") as fh:
            fh.write(f"n: {i}\n")
        trailer = f"\nActor-Verified: {how}" if how else ""
        actor = f"\nActor: p{i}@example.com" if how else ""
        _commit(repo, f"intent: change {i}\n\nSource: intent{actor}{trailer}",
                path)


def test_each_value_is_counted_under_its_words():
    events = [{"verified": v} for v in ("access", "access", "host-shell", "none", "", "odd")] + \
        [{"kind": "restart"}]
    got = HS.identity(events)
    assert got["commits"] == 6 and got["verified"] == 2 and got["unverified"] == 4
    assert got["others"] == [("host login", 1), ("not verified", 2),
                             ("by the policy a verified person confirmed", 0),
                             ("signed in with the local account", 0),
                             ("before verification was recorded", 1)]


def test_a_local_account_sign_in_is_established_and_counted_under_its_words():
    """C3002: a commit verified as ``local-account`` (the installation's one local account,
    `identity.LOCAL_ACCOUNT`) was counted "not verified", while the row beside it named its
    person; it is a sign-in, counted under its own words and never as unverified, and the
    Unverified filter keeps it out."""
    events = [{"verified": v} for v in ("local-account", "local-account", "none")]
    got = HS.identity(events)
    assert got["commits"] == 3 and got["unverified"] == 1
    assert dict(got["others"])["signed in with the local account"] == 2
    assert dict(got["others"])["not verified"] == 1
    assert "local-account" in HS.ESTABLISHED


def test_a_commit_drawn_as_two_events_is_counted_once():
    """A Save All's commit is a measurement and a baseline decision, one sha (the host's
    history, 2026-10-11: three such commits were counted as six)."""
    events = [{"verified": "none", "sha": "a" * 40, "kind": "measured"},
              {"verified": "none", "sha": "a" * 40, "kind": "decision"},
              {"verified": "access", "sha": "b" * 40, "kind": "intent"}]
    got = HS.identity(events)
    assert (got["commits"], got["verified"], got["unverified"]) == (2, 1, 1)


def test_a_commit_event_carries_its_trailer(lab):  # noqa: F811
    _plant(lab["repo"])
    from modules.nsot import listref
    h = HS.timeline(listref.resolve("Lab"), kinds=["commits"])
    mine = {e["what"]: e["verified"] for e in h["events"] if e["what"].startswith("intent: change")}
    assert mine == {"intent: change 0": "access", "intent: change 1": "access",
                    "intent: change 2": "host-shell", "intent: change 3": "none",
                    "intent: change 4": ""}, mine


#: The Unverified chip (C4459; the proposal: "The verified-identity summary becomes an audit
#: filter chip ('Unverified 11'), not a banner"): its pressed state, address, hover and count.
CHIP = re.compile(r'<a class="chip hist-unverified( on)?" id="hist-identity" '
                  r'aria-pressed="(true|false)"\s+href="([^"]*)"\s+title="([^"]*)">'
                  r'Unverified <span class="chip-n">(\d+)</span></a>')


def test_the_chip_counts_the_others_and_its_hover_says_the_rest(lab):  # noqa: F811
    _plant(lab["repo"])
    _r, page = _get(lab, "/v2/history")
    m = CHIP.search(page)
    assert m, _text(page)[:2000]
    on, pressed, href, title, n = m.groups()
    assert not on and pressed == "false" and "identity=unverified" in _h.unescape(href)
    title = _h.unescape(title)
    got = re.search(r"(\d+) of (\d+) commits here carry a verified identity", title)
    assert got and int(got.group(1)) >= 2 and int(got.group(2)) >= 5, title
    assert int(n) == int(got.group(2)) - int(got.group(1)) >= 3, (n, title)
    assert "1 host login" in title and f"press to show only the {n} that do not" in title
    # The chip's numbers are the store's: History's reader counts the same window the same.
    from modules.nsot import listref
    held = HS.timeline(listref.resolve("Lab"))["identity"]
    assert held["unverified"] >= 3 and held["verified"] >= 2, held
    assert (int(n), int(got.group(1)), int(got.group(2))) == (
        held["unverified"], held["verified"], held["commits"]), held


def test_the_filter_keeps_the_others_survives_a_change_and_is_undone(lab):  # noqa: F811
    _plant(lab["repo"])
    _r, page = _get(lab, "/v2/history?identity=unverified")
    text = _text(page)
    assert "intent: change 2" in text and "intent: change 3" in text and "intent: change 4" in text
    assert "intent: change 0" not in text and "intent: change 1" not in text
    # Pressed while it filters; pressed again, every identity (the address without it).
    m = CHIP.search(page)
    assert m and m.group(1) == " on" and m.group(2) == "true", _text(page)[:2000]
    assert "identity=" not in _h.unescape(m.group(3)) and int(m.group(5)) >= 3
    assert "Showing only the commits not verified" in _h.unescape(m.group(4))
    # The filters' form carries it, so a filter changed keeps it.
    assert '<input type="hidden" name="identity" value="unverified">' in page
    # What it keeps is the store's commits not signed in, and its count is theirs.
    from modules.nsot import listref
    held = HS.timeline(listref.resolve("Lab"), unverified=True)
    kept = {e["what"] for e in held["events"] if e["what"].startswith("intent: change")}
    assert kept == {"intent: change 2", "intent: change 3", "intent: change 4"}, kept
    assert int(m.group(5)) == held["identity"]["commits"], held["identity"]


def test_nothing_to_look_at_draws_no_chip_and_never_zero_of_zero(lab):  # noqa: F811
    """Every commit shown verified, or none shown: nothing to act on, so no chip (where the
    line said "carries a verified identity" or "no identity to count")."""
    _plant(lab["repo"])
    from modules.nsot import listref
    for person in ("p0@example.com", "nobody"):
        _r, page = _get(lab, f"/v2/history?person={person}")
        assert 'id="hist-identity"' not in page, person
        assert "0 of 0" not in _text(page)
        # The store agrees there is nothing to look at: no commit shown is unverified.
        assert HS.timeline(listref.resolve("Lab"), person=person)["identity"]["unverified"] == 0


def test_kinds_that_show_no_commit_draw_no_identity_line(lab):  # noqa: F811
    """The overnight brief, 2026-11-01, item 6: "No commit shown (kinds: ai_calls)…" counted
    nothing a person could act on; such a line is not drawn."""
    _plant(lab["repo"])
    from tests.test_committed_before_p1 import _left
    kept = _left(lab)
    _r, page = _get(lab, "/v2/history?kind=ai_calls")
    assert _left(lab) == kept, "drawing History committed, wrote the tree or started"
    assert 'id="hist-identity"' not in page and "no identity to count" not in _text(page)
    # The planted commits touch profile/: the fleet's own commits, kind `commits`.
    _r, page = _get(lab, "/v2/history?kind=commits")
    assert 'id="hist-identity"' in page, "a kind that shows commits keeps its line"
