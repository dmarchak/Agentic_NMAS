"""The Self-healing tab (board H, artboard A; part H9; docs/HEAL_TO_INTENT.md sections 5 to 7,
9 and 10), through the real app, its routes (routes/heal_v2.py), its templates and
modules/heal/policy.py, on a temporary store of four networks. No device, no network.

- **The tab is drawn** under the strict policy, as Incidents › Self-healing's Guards tab (the
  fork's step 9c; Settings' Self-healing tab opens it there), with every
  control the board draws: Change mode…, Turn off, History of this policy, Change fix kinds…,
  an Edit… per hard stop, Who is told's Save and Stop self-healing everywhere….
- **A change is previewed in place and confirmed by hash:** a choice draws What this changes and
  the confirm naming its work, writing nothing; the confirm, as htmx sends it, saves and draws
  the tab with its answer; a confirm after the policy moved is refused in the change card,
  what was typed kept. AUTO is drawn disabled on a network not marked lab, and on a lab
  network its expiry is typed as people write a time ("2026-11-20 18:00 UTC").
- **The fix kinds and a hard stop** are changed the same way.
- **Turn off** is one press; **Who is told** names a team and its events, refused when the team
  does not exist or another person changed it since the card drew it.
- **The kill switch:** Stop asks why and stops every network; the tab then says so on every
  network with Resume…, previewed, and confirmed with a reason.
"""

import json
import re
import time
from datetime import datetime
from html import unescape
from zoneinfo import ZoneInfo

import pytest

from modules import heal_notify
from modules.heal import policy as H
from modules.sdn import modes as MD
from tests.test_sdn_connections import make_networks

HX = {"HX-Request": "true"}


@pytest.fixture
def networks(tmp_path, monkeypatch):
    """Default, Branch and Lab-3 under *tmp_path* (tests/test_sdn_connections.py's store),
    and the real app's client."""
    import app as A

    make_networks(tmp_path, monkeypatch)
    # C4252: a switch to Auto starts the retry pass on its own thread (`policy.apply`,
    # `retry.run_soon`), which outlived its test and wrote heal/incidents.json into the next
    # test's store on the same worker (CI #2208's teardown error). No test here asks the retry
    # pass (tests/test_heal_retry.py's); it is not started.
    monkeypatch.setattr("modules.heal.retry.run_soon", lambda *a, **k: None)
    return {"client": A.app.test_client(), "dir": tmp_path}
BASE = "/v2/settings/network/{n}/heal"


def _get(n, path):
    r = n["client"].get(path, headers=HX)
    return r, r.get_data(as_text=True)


def _post(n, path, data=None):
    r = n["client"].post(path, data=data or {}, headers=HX)
    return r, r.get_data(as_text=True)


def _hidden(html, name):
    m = re.search(rf'<input type="hidden" name="{name}" value=(["\'])(.*?)\1>', html, re.S)
    assert m, f"no hidden {name}"
    import html as h
    return h.unescape(m.group(2))


def _mark_lab(network="Default"):
    MD.set_stage(network, "lab", actor="admin@example.com", actor_verified="access",
                 reason="the course lab's network")


def _until(hours=24):
    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(time.time() + hours * 3600))


def modal_of(html, mid):
    """The body of the modal *mid* the tab draws (`_heal_change.html`), or None."""
    m = re.search(rf'<dialog class="modal[^"]*" id="{re.escape(mid)}"[^>]*>(.*?)</dialog>',
                  html, re.S)
    return m.group(1) if m else None


def dialog_tag(html, mid):
    m = re.search(rf'<dialog class="modal[^"]*" id="{re.escape(mid)}"[^>]*>', html)
    return m.group(0) if m else ""


def outside_modals(html):
    """The tab without its modals: what a person sees before pressing anything."""
    return re.sub(r"<dialog\b.*?</dialog>", "", html, flags=re.S)


def _preview_and_confirm(n, network, data, reason="Lab 10's walk"):
    base = BASE.format(n=network)
    r, html = _post(n, base + "/preview", data)
    assert r.status_code == 200, html
    fp, seen = _hidden(html, "fingerprint"), _hidden(html, "seen")
    return _post(n, base, dict(data, fingerprint=fp, seen=seen, reason=reason))


# ── The tab ───────────────────────────────────────────────────────────────────────────────

#: Who fixes a kind, by its tier, as the Fix kinds table says it (C2820's survey, item 27).
TIER_WORDS = {1: "Mercury by itself", 2: "A person approves", 3: "No configuration fix",
              4: "A person only"}


def test_no_tier_number_stands_in_for_words_on_the_tab(networks):
    """A tier is said in words, its number on hover only (C2820's survey, item 27;
    MERCURY_CHARTER, "Human-facing means human-readable", rule 3: never "Tier 2" instead of
    the words): the tab, the Fix kinds change and each kind's own change, on a network and on
    one marked lab (the session clear Tier 1 there), hold no "Tier <n>" and no numbered badge
    ("1 auto" … "4 never") in the text a person reads; each kind's row says who fixes it, the
    security row (Tier 2, always proposed) "A person approves", never "A person only"."""
    from tests.test_settings_words_name_no_codes import visible
    numbered = re.compile(r"\bTier [1-4]\b|\b(?:1 auto|2 propose|3 alert|4 never)\b")
    for lab in (False, True):
        if lab:
            _mark_lab()
        html = networks["client"].get("/v2/self-healing?tab=guards&list=Default").get_data(
            as_text=True)
        text = visible(html)
        assert not numbered.search(text), numbered.findall(text)
        fix = html.split('id="h-heal-kinds"', 1)[1].split("</table>")[0]
        rows = fix.split("<tr>")[2:]
        assert len(rows) >= 10, f"the floor: {len(rows)} kind rows"
        for row in rows:
            said = [t for n, t in TIER_WORDS.items() if f'title="Tier {n}"' in row]
            assert len(said) == 1 and said[0] in visible(row), row
        security = [r for r in rows if "A security control removed" in r]
        assert len(security) == 1 and TIER_WORDS[2] in security[0], security
        # C2820's item 31: no backtick around a configuration word in a row a person reads.
        assert "gains a dampening line in intent" in visible(fix)
        assert "`" not in visible(fix), visible(fix)
    assert "Allow a kind in Auto only after its lab scenario has passed: one more kind at a " \
           "time." in text
    # Pressed: the session clear allowed in Auto; the store holds it, and its row, drawn again,
    # still says who fixes it in words, now pressed Heal.
    r, _tab = _preview_and_confirm(networks, "Default", {
        "part": "kinds", "heal_kinds_auto": ["", "session_clear"], "heal_kinds_propose": [""]})
    assert r.status_code == 200
    assert H.current("Default")["kinds_auto"] == ["session_clear"]
    html = networks["client"].get("/v2/self-healing?tab=guards&list=Default").get_data(as_text=True)
    fix = html.split('id="h-heal-kinds"', 1)[1].split("</table>")[0]
    row = fix.split("BGP session clear", 1)[1].split("</tr>")[0]
    assert 'title="Tier 1">Mercury by itself<' in row, row
    assert 'aria-pressed="true" disabled title="In force now">Heal<' in row, row
    assert not numbered.search(visible(html))


def test_the_hard_stops_labels_read_as_phrases(networks):
    """C2820's survey, item 29: a hard stop's label, drawn on its Edit… field and in its
    value's words, says what it counts in a person's words: no log mnemonic ("UPDOWN") and no
    broken phrase ("removal units a heal", "sections a heal")."""
    r, html = _get(networks, BASE.format(n="Default") + "/tab")
    assert r.status_code == 200
    assert "updown" not in html.lower(), "drawn through `capitalize`, which lowers the rest"
    assert "A flap: times one interface went down or up" in html
    assert "A flap: within (minutes), also how long a port must stay steady" in html
    odd = [w for w in H.GUARD_WORDS.values()
           if re.search(r"\b[A-Z]{3,}\b", w) or re.search(r"\b(?:units|sections) a heal$", w)]
    assert not odd, odd

def test_the_tab_draws_every_control_the_board_draws(networks):
    from modules import csp

    r = networks["client"].get("/v2/self-healing?tab=guards&list=Default")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
    # Premise corrected (the fork's step 9c, board self-healing; the operator, 2026-12-03,
    # "Approve all"): the panel is Incidents › Self-healing's Guards tab, which Settings'
    # Self-healing tab opens (tests/test_self_healing_v2.py).
    assert 'aria-current="page" data-tab="guards">Guards</a>' in html
    assert "Self-healing is each network's own: no network inherits it." in html
    tab = html.split('id="heal-tab"', 1)[1]
    for words in ("Self-healing on Default", "History of this policy",
                  "Fix kinds", "Change fix kinds…", "Hard stops and guards", "Who is told",
                  "Stop self-healing everywhere…", "Production's bar", "Policy fingerprint",
                  "Network stage", "Planned work a person declared", "A person only"):
        assert words in tab, words
    # Premise corrected (C3158, the operator's rule of 2026-11-12: "The mode is a dropdown
    # (Off / Dry run / Auto) opening the same modal"): Change mode… is the mode's dropdown.
    assert '<select id="heal-mode-pick" data-modal-select' in tab
    # Five since round 2 (premise corrected, the correctness review's G2-H2, 2026-11-18: the
    # grace, devices at once and the largest heal hold nothing since 70e89a47 and 9ffa279d,
    # measured by `test_no_hard_stop_row_claims_a_guard_that_holds_nothing`): the two findings
    # (106c117d), the repeat window, and the amendment's flap and bounce rows (19.4, H19); each
    # a button opening its modal (C3158: never a card in the right column).
    assert outside_modals(tab).count(">Edit…</button>") == 5
    assert "A problem back this often is a finding" in tab
    assert "A fix undone this often is a fight" in tab
    assert "A flap: transitions of one interface within" in tab and "3 in 10 min" in tab
    # Premise corrected (2026-11-13): the port bounce is built (H20, `actions.NOT_BUILT` empty),
    # so the row names what a second need becomes and never says it is unbuilt.
    assert "a second need within the repeat window is a dampening proposal for a person" in tab
    assert "no bounce is built" not in tab
    # Off by default: nothing heals, so no Turn off; the defaults heal nothing.
    assert ">Turn off<" not in tab and "never confirmed: the defaults are in force" in tab
    for kind in H.TIER1_KINDS + H.TIER2_KINDS:
        # The kinds are changed in their modals, never by a field drawn on the tab itself.
        assert f'value="{kind}"' not in outside_modals(tab), kind
    # Pressed: Change mode…'s confirm puts dry run in force, and the tab drawn again offers
    # Turn off, which one press then takes back to off.
    r, again = _preview_and_confirm(networks, "Default", {"part": "mode", "heal_mode": "dry_run"})
    assert r.status_code == 200 and H.current("Default")["mode"] == "dry_run"
    assert ">Turn off<" in again
    # C3554 (one decision, one control): with a mode in force, the Mode dropdown offers no
    # Off and the tab draws no Off change; Turn off is the one way to stop.
    pick = re.search(r'<select id="heal-mode-pick".*?</select>', again, re.S).group(0)
    assert 'value="off"' not in pick and ">Off<" not in pick, pick
    assert modal_of(again, "heal-mode-off") is None
    r, _off = _post(networks, BASE.format(n="Default") + "/off")
    assert r.status_code == 200 and H.current("Default")["set"] == "off"


def test_each_hard_stop_s_change_title_is_a_summary(networks):
    """C3543 (UI_RULES, "a title is a summary of at most 70 characters"): the repeat window's
    Edit… opened a modal titled "Change “The repeat window: a second bounce need becomes a
    dampening proposal” on Lab" (84 characters, on the walk). Each hard stop's modal title, a
    row's label in "Change “<label>” on <network>", is at most 70 characters on Default; what a
    second need within the window becomes is the bounce row's to say."""
    from modules import heal_page

    before = H.current("Default")
    _r, tab = _get(networks, BASE.format(n="Default") + "/tab")
    for label, keys, _fmt in heal_page.GUARD_ROWS:
        card = modal_of(tab, f"heal-guard-{keys[0]}")
        assert card is not None, keys
        title = re.search(r'<h3 class="modal-h"[^>]*>(.*?)</h3>', card, re.S).group(1)
        assert title == f"Change “{label}” on Default" and len(title) <= 70, (keys, title)
    assert "a second need within the repeat window is a dampening proposal" in tab
    # Reading the tab changed no policy.
    assert H.current("Default") == before


def test_no_hard_stop_row_claims_a_guard_that_holds_nothing(networks):
    """The correctness review's G2-H2 (2026-11-18; 70e89a47, 9ffa279d): round 2 retired the
    grace (a drifted read settles on its first read, `detect._one`), guard 6 (`decide._g6` is
    None), the program's size (`guards.g12_size` holds nothing) and the rolled-back halt
    (`guards.g14_rolled_back` halts nothing; no `decisions.halt` is written), and a held device
    is a wait; the card still drew each as a stop in force, with an Edit… for it. An operator
    confirming Auto on those words was shown a safety the code no longer has."""
    from modules.heal import decide, guards

    assert decide._g6({}, [], 0, 0, 0) is None and guards.g12_size([1, 2], 0, 0) is None
    assert guards.g14_rolled_back([{"outcome": "rolled_back"}], "s1", 0) is None
    # What the card is drawn from (`heal_page.view`, the tab's own data; a test of the data,
    # docs/TEST_INTEGRITY.md item 4: the card has no control of its own to press).
    from modules import heal_page
    v = heal_page.view("Default")
    rows = [g["label"] for g in v["guards"]]
    retired = {"heal_grace_seconds", "heal_max_devices_drifting", "heal_max_removed_units",
               "heal_max_units"}
    assert not [g["keys"] for g in v["guards"] if retired & set(g["keys"])], rows
    always = {label: words for label, words in v["always"]}
    assert not any("halts the policy" in w for w in always.values()), always
    # What still holds is still drawn: a person's planned window and a no-change window
    # (`guards.g3_planned`).
    assert "Planned work a person declared, and no-change windows" in always, always


def test_another_networks_tab_is_its_own(networks):
    """A policy confirmed on Default leaves Branch's tab at the defaults (never inherited)."""
    r, html = _preview_and_confirm(networks, "Default", {"part": "mode", "heal_mode": "dry_run"})
    assert r.status_code == 200, html
    _r, branch = _get(networks, BASE.format(n="Branch") + "/tab")
    assert "Self-healing on Branch" in branch and "never confirmed" in branch


# ── A change: preview in place, confirm by hash ────────────────────────────────────────────

def test_change_mode_previews_in_place_then_confirms_and_records(networks):
    base = BASE.format(n="Default")
    r, html = _get(networks, base + "/tab")
    # C3158: the dropdown's Dry run names its modal, which holds the mode as a hidden field
    # (nothing left to choose) and previews as it opens; Off, in force, opens nothing.
    assert r.status_code == 200
    pick = re.search(r'<select id="heal-mode-pick".*?</select>', html, re.S).group(0)
    assert '<option value="off" selected>Off</option>' in pick
    assert '<option value="dry_run" data-modal-choice="heal-mode-dry_run">Dry run</option>' in pick
    # Default is not marked lab, and Auto is offered with its modal all the same: the Mode
    # offers Auto wherever the policy allows it, and `policy.plan` allows it on any network
    # (C4029, the operator, 2026-11-18; cd0aa4cc).
    assert '<option value="auto" data-modal-choice="heal-mode-auto">Auto</option>' in pick, pick
    assert "marked lab" not in pick, pick
    assert modal_of(html, "heal-mode-auto") is not None and modal_of(html, "heal-mode-off") is None
    dry = modal_of(html, "heal-mode-dry_run")
    assert '<h3 class="modal-h" id="heal-mode-dry_run-h">Set Default to dry run</h3>' in dry
    assert '<input type="hidden" name="heal_mode" value="dry_run">' in dry
    assert 'hx-trigger="change, nmas:modal-open from:closest dialog"' in dry
    assert re.search(r"<button[^>]*data-modal-close[^>]*>Cancel</button>", dry)
    r, pv = _post(networks, base + "/preview", {"part": "mode", "heal_mode": "dry_run"})
    assert r.status_code == 200 and "What this changes" in pv
    assert "Set Default to dry run" in pv and "Dry run</strong>" in pv
    assert H.current("Default")["set"] == "off"                       # the preview wrote nothing
    fp, seen = _hidden(pv, "fingerprint"), _hidden(pv, "seen")
    r, tab = _post(networks, base, {"part": "mode", "heal_mode": "dry_run", "fingerprint": fp,
                                    "seen": seen, "reason": "dry run every kind first"})
    assert r.status_code == 200, tab
    assert "Confirmed:" in tab and "is dry run" in tab
    assert "settings" in r.headers["X-NMAS-Invalidates"]
    cur = H.current("Default")
    assert cur["mode"] == "dry_run" and cur["confirmed"]["reason"] == "dry run every kind first"
    assert ">Turn off<" in tab and "“dry run every kind first”" in tab
    # History of this policy lists the record just written.
    # C3467: the mode in words, its key on hover.
    assert 'confirmed <span title="dry_run">dry run</span>' in tab.split('id="heal-history"', 1)[1]


def test_history_draws_the_policy_change_and_turn_off_as_the_tab_does(networks):
    """C2404: the network's settings record is a History source, so a policy confirmed and
    then turned off are rows on History's Timeline, under its own kind filter, with who and
    why, as History of this policy lists them on the tab; a device's History draws none."""
    from types import SimpleNamespace

    from modules import history_sources as HS

    base = BASE.format(n="Default")
    _r, pv = _post(networks, base + "/preview", {"part": "mode", "heal_mode": "dry_run"})
    r, _tab = _post(networks, base, {"part": "mode", "heal_mode": "dry_run",
                                     "fingerprint": _hidden(pv, "fingerprint"),
                                     "seen": _hidden(pv, "seen"),
                                     "reason": "dry run every kind first"})
    assert r.status_code == 200
    H.turn_off("Default", actor="alex@example.com", actor_verified="access")
    page = networks["client"].get("/v2/history?list=Default&since=all&kind=network_settings")
    html = unescape(page.get_data(as_text=True))
    assert page.status_code == 200
    assert "Self-healing's policy confirmed: dry run" in html, html
    assert "Self-healing turned off" in html and "dry run every kind first" in html
    assert HS.KIND_FILTERS["network_settings"] == ("network_setting",)
    ctx = {"ref": SimpleNamespace(name="Default"), "device": "", "limit": 50, "since": None,
           "until": None}
    got = HS.network_settings(ctx)
    assert [e["what"] for e in got["events"]][:2] == [
        "Self-healing turned off", "Self-healing's policy confirmed: dry run"], got
    assert all(e["kind"] == "network_setting" for e in got["events"])
    assert HS.network_settings(dict(ctx, device="r1"))["events"] == []


def test_a_confirm_after_the_policy_moved_is_refused_in_the_card_keeping_what_was_typed(
        networks):
    base = BASE.format(n="Default")
    _r, pv = _post(networks, base + "/preview", {"part": "mode", "heal_mode": "dry_run"})
    fp = _hidden(pv, "fingerprint")
    # Another person changes a hard stop meanwhile.
    p = H.plan("Default", {"heal_max_per_network_hour": 4})
    H.apply("Default", {"heal_max_per_network_hour": 4}, p["fingerprint"], reason="other",
            actor="other@example.com", actor_verified="access", person=True)
    r, tab = _post(networks, base, {"part": "mode", "heal_mode": "dry_run", "fingerprint": fp,
                                    "reason": "my reason, kept", "modal": "heal-mode-dry_run"})
    assert r.status_code == 409, tab
    # C3158: the tab drawn again with the change's own modal marked to open again, the
    # refusal and what was typed inside it, and nothing said at the tab's head.
    assert "data-modal-reopen" in dialog_tag(tab, "heal-mode-dry_run"), tab
    body = modal_of(tab, "heal-mode-dry_run")
    assert "Not saved:" in body and "moved since the preview" in body
    assert "my reason, kept" in body
    assert "Not saved:" not in outside_modals(tab) and tab.count("data-modal-reopen") == 1
    assert H.current("Default")["set"] == "off"


def test_a_refused_confirm_whose_modal_is_no_longer_offered_is_said_at_the_tabs_head(
        networks):
    """Another person put the same mode in force meanwhile: the dropdown no longer offers it,
    so no modal opens again, and the refusal is said at the tab's head instead."""
    base = BASE.format(n="Default")
    _r, pv = _post(networks, base + "/preview", {"part": "mode", "heal_mode": "dry_run"})
    fp = _hidden(pv, "fingerprint")
    p = H.plan("Default", {"heal_mode": "dry_run"})
    H.apply("Default", {"heal_mode": "dry_run"}, p["fingerprint"], reason="other",
            actor="other@example.com", actor_verified="access", person=True)
    r, tab = _post(networks, base, {"part": "mode", "heal_mode": "dry_run", "fingerprint": fp,
                                    "reason": "mine", "modal": "heal-mode-dry_run"})
    assert r.status_code == 409 and "data-modal-reopen" not in tab
    assert "Not done:" in outside_modals(tab)


def test_auto_on_a_lab_network_takes_the_expiry_as_people_write_it(networks):
    """H1's callers outside the tab still send the expiry as people write a UTC time."""
    _mark_lab()
    base = BASE.format(n="Default")
    _r, html = _get(networks, base + "/tab")
    assert 'data-modal-choice="heal-mode-auto">Auto</option>' in html
    p = H.plan("Default", {"heal_kinds_auto": ["added_line"]})
    H.apply("Default", {"heal_kinds_auto": ["added_line"]}, p["fingerprint"], reason="kinds",
            actor="admin@example.com", actor_verified="access", person=True)
    until = _until(48)
    data = {"part": "mode", "heal_mode": "auto", "heal_mode_until": until}
    _r, pv = _post(networks, base + "/preview", data)
    assert "Turn on Auto for Default until " in pv and "Not confirmable" not in pv
    r, tab = _preview_and_confirm(networks, "Default", data)
    assert r.status_code == 200, tab
    assert H.current("Default")["mode"] == "auto"
    # Eight days away is refused in the preview, naming the limit.
    _r, far = _post(networks, base + "/preview", dict(data, heal_mode_until=_until(8 * 24)))
    assert "at most 7 days" in far



def test_c3968_a_past_expirys_refusal_says_both_moments_in_the_viewers_zone(networks):
    """C3968 (the heal agent's D5): Auto's expiry in the past is refused in the preview naming
    both moments, the expiry asked and now; they were drawn as stored instants
    ("2027-01-01T10:00:00Z (now 2027-01-02T01:30:00Z)"). The refusal is drawn through `times`
    now, each moment in the viewer's zone with its UTC on the hover, as the preview's other
    words are (C3158)."""
    from tests.test_local_times import kept_zone

    _mark_lab()
    base = BASE.format(n="Default")
    at = time.time() - 3 * 3600
    at -= at % 60
    kept = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))
    data = {"part": "mode", "heal_mode": "auto",
            "heal_mode_until": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(at))}
    before = H.current("Default")["mode"]
    with kept_zone("Asia/Kolkata"):
        r, pv = _post(networks, base + "/preview", data)
        assert r.status_code == 409, pv
        # Its effect: nothing was saved, the mode is as it was.
        assert H.current("Default")["mode"] == before != "auto"
        notice = re.search(r'<div class="notice notice-danger set-result" role="alert">.*?</div>',
                           pv, re.S).group(0)
        assert "AUTO&#39;s expiry is in the future" in notice or \
            "AUTO's expiry is in the future" in notice, notice
        assert f'<time class="clock" datetime="{kept}"' in notice, notice
        assert notice.count('<time class="clock"') == 2, notice
        assert not RAW_INSTANT.search(_words(notice)), _words(notice)


RAW_INSTANT = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")


def _words(html):
    """What a person reads: the tags gone, and with them every attribute (a hover, a
    machine-readable ``datetime=``, a hidden field's value)."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_autos_expiry_is_drawn_in_the_viewers_zone_never_as_the_stored_instant(networks):
    """C3158 (the review, 2026-11-13: the confirm read "…until 2026-11-18T11:49:00Z"): the
    preview's confirm button, its summary and its gate draw Auto's expiry through the one
    clock, in the viewer's zone, its UTC on the hover; and the tab the confirm answers with
    (drawn whole inside `times`, C3290) says it the same way in its Confirmed notice, its
    Mode row and its policy history."""
    from tests.test_local_times import kept_zone

    _mark_lab()
    base = BASE.format(n="Default")
    p = H.plan("Default", {"heal_kinds_auto": ["added_line"]})
    H.apply("Default", {"heal_kinds_auto": ["added_line"]}, p["fingerprint"], reason="kinds",
            actor="admin@example.com", actor_verified="access", person=True)
    at = time.time() + 48 * 3600
    at -= at % 60
    kept = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))
    data = {"part": "mode", "heal_mode": "auto",
            "heal_mode_until": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(at))}
    clock = f'<time class="clock" datetime="{kept}" data-clock="date"'
    with kept_zone("Asia/Kolkata"):
        local = datetime.fromtimestamp(at, ZoneInfo("Asia/Kolkata"))
        said = f"until {local.strftime('%b')} {local.day} {local.strftime('%H:%M')}"
        _r, pv = _post(networks, base + "/preview", data)
        button = re.search(r'<span class="op-idle">(Turn on Auto.*?)</span>\s*<span class="op-busy"',
                           pv, re.S).group(1)
        assert clock in button and said in _words(button), button
        # The preview's own sentences too (its summary, through `times`). Its program, one
        # level down, lists each stored value as it will be stored, the instant among them:
        # a program is quoted, never reworded.
        program = re.compile(r'<ol class="set-steps mono small"[^>]*>.*?</ol>', re.S)
        assert f"heal_mode_until: none -&gt; {kept}" in "".join(program.findall(pv))
        assert f"AUTO {said}" in _words(pv)
        assert not RAW_INSTANT.search(_words(program.sub("", pv))), _words(pv)
        r, tab = _preview_and_confirm(networks, "Default", data)
        assert r.status_code == 200 and H.current("Default")["until"] == kept
        # The Confirmed notice, the Mode row and the policy history's line, each a clock.
        assert tab.count(clock) >= 3, tab.count(clock)
        words = _words(tab)
        assert f"self-healing is Auto {said}" in words, words
        assert f"at the expiry ( {said[len('until '):]}" in words, words
        assert f"confirmed Auto {said}" in words, words
        assert not RAW_INSTANT.search(words), RAW_INSTANT.findall(words)


def test_the_fix_kinds_and_a_hard_stop_are_changed_the_same_way(networks):
    base = BASE.format(n="Default")
    _r, tab = _get(networks, base + "/tab")
    card = modal_of(tab, "heal-kinds")
    assert "Change the fix kinds on Default" in card
    assert 'name="heal_kinds_propose" value="qos_policy" checked' in card
    assert ('data-modal-open="heal-kinds" aria-haspopup="dialog" aria-controls="heal-kinds"'
            in outside_modals(tab))
    r, tab = _preview_and_confirm(networks, "Default", {
        "part": "kinds", "heal_kinds_auto": [""],
        "heal_kinds_propose": ["", "process_reset", "secret_added_back"]})
    assert r.status_code == 200, tab
    assert H.current("Default")["kinds_propose"] == ["process_reset", "secret_added_back"]
    # A hard stop the tab still draws (premise corrected, the correctness review's G2-H2,
    # 2026-11-18: devices at once holds nothing since 9ffa279d and its row is gone): a port's
    # bounces an hour, changed the same way.
    card = modal_of(tab, "heal-guard-heal_bounce_per_port_hour")
    assert "Change “A port is bounced at most” on Default" in card
    assert 'name="heal_bounce_per_port_hour"' in card
    r, tab = _preview_and_confirm(networks, "Default", {"part": "heal_bounce_per_port_hour",
                                                        "heal_bounce_per_port_hour": "0"})
    assert r.status_code == 200, tab
    assert H.current("Default")["guards"]["heal_bounce_per_port_hour"]["value"] == 0
    # A part that is not one is refused naming the parts there are.
    from modules import heal_page
    with pytest.raises(H.PolicyRefused, match="'nonsense' is not a part of the heal policy"):
        heal_page.change("Default", "nonsense")


def test_a_kind_in_both_lists_is_drawn_once_at_its_networks_tier(networks):
    """The BGP session clear is Auto only on a network marked lab and proposed elsewhere
    (`actions.tier_of`), so it is in both policy lists; Fix kinds draws it once, at the tier
    its network gives it, and the change card carries its other list's setting unchanged
    (the operator's overnight item 9, 2026-11-12: it was listed twice)."""
    words = "BGP session clear: one named neighbour"

    def kinds_card(network):
        tab = networks["client"].get(f"/v2/self-healing?tab=guards&list={network}")
        html = tab.get_data(as_text=True)
        fix = html.split('id="h-heal-kinds"', 1)[1].split("</table>")[0]
        return fix, modal_of(html, "heal-kinds").split("</form>")[0]

    fix, card = kinds_card("Branch")
    assert fix.count(words) == 1 and card.count(words) == 1
    row = fix.split(words, 1)[1].split("</tr>")[0]
    assert "A person approves" in row and "Alert only" in row
    assert 'name="heal_kinds_propose" value="session_clear"' in card
    assert 'name="heal_kinds_auto" value="session_clear"' not in card
    # Marked lab, it is Tier 1, and its proposal setting rides in the card as it was.
    p = H.plan("Default", {"heal_kinds_propose": ["qos_policy", "session_clear"]})
    H.apply("Default", {"heal_kinds_propose": ["qos_policy", "session_clear"]},
            p["fingerprint"], reason="kinds", actor="admin@example.com",
            actor_verified="access", person=True)
    _mark_lab()
    fix, card = kinds_card("Default")
    assert fix.count(words) == 1 and card.count(words) == 1
    row = fix.split(words, 1)[1].split("</tr>")[0]
    assert "Mercury by itself" in row and "Dry run only" in row
    assert '<input type="checkbox" name="heal_kinds_auto" value="session_clear">' in card
    assert '<input type="hidden" name="heal_kinds_propose" value="session_clear">' in card
    r, _tab = _preview_and_confirm(networks, "Default", {
        "part": "kinds", "heal_kinds_auto": ["", "session_clear"],
        "heal_kinds_propose": ["", "qos_policy", "session_clear"]})
    assert r.status_code == 200
    assert H.current("Default")["kinds_auto"] == ["session_clear"]
    assert H.current("Default")["kinds_propose"] == ["qos_policy", "session_clear"]


def test_turn_off_is_one_press(networks):
    _preview_and_confirm(networks, "Default", {"part": "mode", "heal_mode": "dry_run"})
    r, tab = _post(networks, BASE.format(n="Default") + "/off")
    assert r.status_code == 200 and "Turned off" in tab
    assert H.current("Default")["set"] == "off" and ">Turn off<" not in tab


# ── Who is told ───────────────────────────────────────────────────────────────────────────

def test_who_is_told_names_a_team_and_its_events_and_refuses_a_stale_card(networks):
    from modules.notify import teams

    team = teams.add_team("Default on-call", by="alex")["team"]
    teams.add_email(team, "noc@example.com", by="alex")
    _r, tab = _get(networks, BASE.format(n="Default") + "/tab")
    loaded = _hidden(tab, "loaded")
    assert f'<option value="{team}">Default on-call</option>' in tab
    # C2775: the card says what "every automatic heal" covers, not only the manual.
    assert ("Every automatic heal includes a bounce or clear that worked and each SDN AUTO "
            "answer.") in unescape(tab), tab
    r, tab = _post(networks, BASE.format(n="Default") + "/notify",
                   {"team": team, "events": ["cant_fix", "halted"], "loaded": loaded})
    assert r.status_code == 200 and "Saved:" in tab and "1 address, 0 webhooks" in tab
    # C3480: the answer is drawn after the form, so Save does not move when it appears.
    told = tab[tab.index('id="heal-told"'):]
    assert told.index("Saved:") > told.index('<span class="op-idle">Save</span>') > 0
    assert heal_notify.teams_for("Default", "held") == [team]
    assert heal_notify.teams_for("Default", "healed") == []
    assert heal_notify.teams_for("Branch", "cant_fix") == []          # its own, never inherited
    r, tab = _post(networks, BASE.format(n="Default") + "/notify",
                   {"team": "", "events": [], "loaded": loaded})       # drawn before the save
    assert r.status_code == 409 and "another person changed Who is told" in tab
    told = tab[tab.index('id="heal-told"'):]
    assert told.index("Not saved:") > told.index('<span class="op-idle">Save</span>') > 0
    r, tab = _post(networks, BASE.format(n="Default") + "/notify",
                   {"team": "0123456789ab", "events": [],
                    "loaded": _hidden(tab, "loaded")})
    assert r.status_code == 409 and "no team &#39;0123456789ab&#39;" in tab
    assert heal_notify.teams_for("Default", "cant_fix") == [team]


# ── The kill switch ───────────────────────────────────────────────────────────────────────

def test_stop_everywhere_then_resume_with_a_reason(networks):
    """C3158 (the operator's modal rule of 2026-11-12): Stop self-healing everywhere… and
    Resume self-healing… each open a modal anchored to them, never a card drawn into the tab:
    Stop's asks why and stops at one press; Resume's previews each network's mode as it opens,
    and a refused confirm opens it again with the refusal and the preview inside it."""
    _r, tab = _get(networks, BASE.format(n="Branch") + "/tab")
    assert re.search(r'<button type="button" class="btn btn-danger btn-small"[^>]*'
                     r'data-modal-open="heal-stop"[^>]*>Stop self-healing everywhere…</button>',
                     tab), "Stop self-healing everywhere… opens no modal"
    stop = modal_of(tab, "heal-stop")
    assert stop and "Stop self-healing everywhere?" in stop and 'name="why"' in stop
    assert 'id="heal-stop"' not in outside_modals(tab)
    assert modal_of(tab, "heal-resume") is None              # nothing stopped: nothing to resume
    r, pv = _post(networks, "/v2/settings/installation/heal/resume/preview?list_name=Branch")
    assert r.status_code == 409 and "Couldn't load:" in pv and "nothing to resume" in pv
    r, tab = _post(networks, "/v2/settings/installation/heal/stop?list_name=Branch",
                   {"why": "drill"})
    assert r.status_code == 200 and "Stopped everywhere" in tab and H.stopped()["stopped"]
    assert "Self-healing on Branch" in tab and modal_of(tab, "heal-stop") is None
    _r, other = _get(networks, BASE.format(n="Lab-3") + "/tab")
    assert "Self-healing is stopped everywhere." in other
    assert re.search(r'<button type="button"[^>]*data-modal-open="heal-resume"[^>]*>'
                     r'Resume self-healing…</button>', other), "Resume self-healing… opens no modal"
    body = modal_of(other, "heal-resume")
    assert body and "resume/preview" in body and "nmas:modal-open from:closest dialog" in body
    assert "data-modal-reopen" not in dialog_tag(other, "heal-resume")
    r, pv = _post(networks, "/v2/settings/installation/heal/resume/preview?list_name=Lab-3")
    assert r.status_code == 200 and "Each network, as it will be once resumed" in pv
    assert "<dialog" not in pv and 'id="heal-tab"' not in pv  # the modal's body, not the tab
    fp = _hidden(pv, "fingerprint")
    r, tab = _post(networks, "/v2/settings/installation/heal/resume?list_name=Lab-3",
                   {"fingerprint": fp, "reason": ""})
    assert r.status_code == 409 and H.stopped()["stopped"]
    assert "data-modal-reopen" in dialog_tag(tab, "heal-resume")
    again = modal_of(tab, "heal-resume")
    assert "Not resumed:" in again and "reason" in again and _hidden(again, "fingerprint") == fp
    r, tab = _post(networks, "/v2/settings/installation/heal/resume?list_name=Lab-3",
                   {"fingerprint": fp, "reason": "drill over"})
    assert r.status_code == 200 and "Self-healing resumed everywhere" in tab
    assert not H.stopped()["stopped"]


def test_the_kill_switch_leads_and_the_mode_is_said_once(networks):
    """C4571 (the GUI review's proposal 14, SH4 to SH6): the kill switch is the tab's first
    card, above the network's columns; "Now:" is drawn only when it says what the chip's mode
    does not (stopped everywhere), never repeating a mode in force with its Set row; the
    policy fingerprint is one level down, in History of this policy; a fix kind's row leads
    with its short name, its description on hover."""
    from markupsafe import escape

    from modules import heal_page

    base = BASE.format(n="Branch")
    _r, tab = _get(networks, base + "/tab")
    page = outside_modals(tab)
    assert 0 <= page.index('id="heal-kill"') < page.index('class="heal-cols"')
    assert "Now: " not in page.split('id="h-heal-mode"', 1)[1].split("</dl>")[0]
    history = page.split('id="heal-history"', 1)[1].split("</details>")[0]
    assert "Policy fingerprint" in history and "Policy fingerprint" not in \
        page.split('id="heal-history"', 1)[0]
    fix = page.split('id="h-heal-kinds"', 1)[1].split("</table>")[0]
    label = escape(heal_page.KIND_LABELS["missing_line"])
    assert f'<td><span title="{label}">Missing line</span><span class="sr-only">: ' in fix
    assert f"<td>{label}</td>" not in fix
    # Stopped everywhere, the chip is danger and "Now:" says why; the kill card is gone, its
    # answer said once by the notice above and Resume self-healing….
    _post(networks, "/v2/settings/installation/heal/stop?list_name=Branch", {"why": "drill"})
    _r, tab = _get(networks, base + "/tab")
    page = outside_modals(tab)
    assert "Now: off: self-healing is stopped everywhere" in page
    assert 'id="heal-kill"' not in page and "Self-healing is stopped everywhere." in page


def test_a_request_that_is_not_htmx_is_answered_in_json(networks):
    """H1's callers outside the tab: the preview and the confirm answer JSON, and the confirm
    puts the change in force."""
    r = networks["client"].post(BASE.format(n="Default") + "/preview",
                                data={"heal_mode": "dry_run"})
    body = r.get_json()
    assert r.status_code == 200 and body["confirmable"]
    assert H.current("Default")["set"] == "off"                       # the preview wrote nothing
    r = networks["client"].post(BASE.format(n="Default"),
                                data={"heal_mode": "dry_run", "fingerprint": body["fingerprint"],
                                      "seen": json.dumps(body["operands"]), "reason": "Lab 10"})
    assert r.status_code == 200 and r.get_json()["mode"] == "dry_run"
    assert H.current("Default")["mode"] == "dry_run"


@pytest.mark.parametrize("typed, kept", [("2026-11-20 18:00 UTC", "2026-11-20T18:00:00Z"),
                                         ("2026-11-20 18:00", "2026-11-20T18:00:00Z"),
                                         ("2026-11-20T18:00:00Z", "2026-11-20T18:00:00Z"),
                                         ("next tuesday", "next tuesday")])
def test_autos_expiry_as_typed(typed, kept):
    from modules import heal_page
    assert heal_page.parse_until(typed) == kept


# ── C3158: the toggles are the control, every change a modal, Auto until local ─────────────

def test_each_kinds_toggle_is_a_button_opening_its_own_modal_with_that_kind_flipped(networks):
    """The operator's rule (2026-11-12, C3158): "the Fix kinds table's Heal / Dry run only
    toggle IS the control; pressing it opens that modal (what this changes, reason, Confirm)".
    Each Tier 1 and Tier 2 kind's row draws the setting in force as a pressed button that does
    nothing (disabled, "In force now") and the other as a button opening the kind's own modal,
    whose form carries the policy's lists with that one kind flipped and previews as it
    opens; its preview and confirm, as htmx sends them, put the flip in force."""
    base = BASE.format(n="Default")
    _r, tab = _get(networks, base + "/tab")
    fix = outside_modals(tab).split('id="h-heal-kinds"', 1)[1].split("</table>")[0]
    assert "<span class=\"seg-btn" not in fix                 # no span drawn as a control
    rows = 0
    for kind in dict.fromkeys(H.TIER1_KINDS + H.TIER2_KINDS):   # the session clear in both
        mid = f"heal-kind-{kind}"
        opener = re.search(rf'<button type="button" class="seg-btn" aria-pressed="false" '
                           rf'data-modal-open="{mid}" aria-haspopup="dialog" '
                           rf'aria-controls="{mid}"[^>]*>([^<]+)</button>', fix)
        assert opener, kind
        rows += 1
        assert modal_of(tab, mid) is not None, mid
    assert rows >= 12, rows
    assert fix.count('aria-pressed="true" disabled title="In force now"') == rows
    # Missing line: Dry run only now (the defaults heal nothing); its toggle's Heal opens it.
    body = modal_of(tab, "heal-kind-missing_line")
    assert "Missing line: Heal on Default" in body
    assert "Now: Dry run only. After you confirm: <strong>Heal</strong>" in body
    assert 'hx-trigger="change, nmas:modal-open from:closest dialog"' in body
    sent = re.findall(r'<input type="hidden" name="(heal_kinds_(?:auto|propose))" '
                      r'value="([a-z_]*)">', body)
    assert ("heal_kinds_auto", "missing_line") in sent
    data = {"part": "kinds", "modal": "heal-kind-missing_line",
            "heal_kinds_auto": [v for k, v in sent if k == "heal_kinds_auto"],
            "heal_kinds_propose": [v for k, v in sent if k == "heal_kinds_propose"]}
    _r, pv = _post(networks, base + "/preview", data)
    assert "Save the fix kinds for Default" in pv and "missing_line" in pv
    r, tab = _preview_and_confirm(networks, "Default", data)
    assert r.status_code == 200 and H.current("Default")["kinds_auto"] == ["missing_line"]
    # Drawn again, Missing line's Heal is the one pressed, and Dry run only opens the flip back.
    fix = outside_modals(tab).split('id="h-heal-kinds"', 1)[1].split("</table>")[0]
    row = fix.split("Missing line: re-apply", 1)[1].split("</tr>")[0]
    assert '<button type="button" class="seg-btn on" aria-pressed="true" disabled title="In ' \
           'force now">Heal</button>' in row
    assert "Now: Heal. After you confirm: <strong>Dry run only</strong>" in \
        modal_of(tab, "heal-kind-missing_line")


def test_a_refused_toggle_opens_its_own_modal_again_keeping_the_reason(networks):
    base = BASE.format(n="Default")
    r, tab = _post(networks, base, {"part": "kinds", "modal": "heal-kind-missing_line",
                                    "heal_kinds_auto": ["", "missing_line"],
                                    "heal_kinds_propose": ["", "qos_policy"],
                                    "fingerprint": "0" * 16, "reason": "kept for the retry"})
    assert r.status_code == 409
    assert "data-modal-reopen" in dialog_tag(tab, "heal-kind-missing_line")
    body = modal_of(tab, "heal-kind-missing_line")
    assert "Not saved:" in body and "kept for the retry" in body
    assert H.current("Default")["kinds_auto"] == []


def _lab_with_a_kind():
    _mark_lab()
    p = H.plan("Default", {"heal_kinds_auto": ["added_line"]})
    H.apply("Default", {"heal_kinds_auto": ["added_line"]}, p["fingerprint"], reason="kinds",
            actor="admin@example.com", actor_verified="access", person=True)


def test_auto_until_is_quick_choices_and_a_picker_in_the_viewers_zone(networks):
    """The operator's rule (2026-11-12, C3158): ""Auto until" is never a typed UTC string:
    quick choices (1 h, 2 h, 4 h, 8 h, 24 h, 7 days) plus a date-time picker in local time,
    showing the UTC beside it". Auto's modal draws the six as radios beside a picker in the
    viewer's kept zone, named, and no typed UTC field."""
    from tests.test_local_times import kept_zone

    _lab_with_a_kind()
    with kept_zone("Asia/Kolkata"):
        _r, tab = _get(networks, BASE.format(n="Default") + "/tab")
    body = modal_of(tab, "heal-mode-auto")
    assert body is not None and "Turn on Auto for Default" in body
    assert re.findall(r'<input type="radio" name="heal_mode_for" value="(\d+)" '
                      r'data-quick-of="heal-until-local">\s*([^<]+?)</label>', body) == [
        ("1", "1 h"), ("2", "2 h"), ("4", "4 h"), ("8", "8 h"), ("24", "24 h"),
        ("168", "7 days")]
    assert ('<input type="datetime-local" id="heal-until-local" name="heal_mode_until_local" '
            'value="" step="60"') in body
    assert "Or a time, Asia/Kolkata" in body
    assert 'name="heal_mode_until"' not in body and "UTC</span>" not in body
    assert "its UTC is drawn here once a time is chosen" in body
    # Nothing left to choose is not true of Auto: it previews only once a time is chosen.
    assert "nmas:modal-open" not in body
    # Pressed as drawn (its hidden fields, the 24 h choice, the picker empty), previewed and
    # confirmed with the picker the preview drew: Auto is in force for 24 hours.
    form = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)">', body))
    data = dict(form, heal_mode_until_local="", heal_mode_for="24")
    base = BASE.format(n="Default")
    with kept_zone("Asia/Kolkata"):
        before = time.time()
        _r, pv = _post(networks, base + "/preview", data)
        picker = re.search(r'<span hidden data-quick-for="heal-until-local" '
                           r'data-quick-time="([^"]+)"></span>', pv).group(1)
        r, _tab = _post(networks, base, dict(data, heal_mode_until_local=picker,
                                             fingerprint=_hidden(pv, "fingerprint"),
                                             seen=_hidden(pv, "seen"), reason="24 h"))
    assert r.status_code == 200 and H.current("Default")["mode"] == "auto"
    until = H.parse_until(H.current("Default")["until"])
    assert before + 24 * 3600 - 60 <= until <= time.time() + 24 * 3600, until - before


def test_the_picker_is_read_in_the_viewers_zone_converted_once_and_said_beside_it(networks):
    """A time put in the picker is the viewer's own (Asia/Kolkata, UTC+05:30): the preview
    draws its UTC beside the picker (out of band) and the confirm in the viewer's time naming
    the zone; the policy keeps the one UTC instant the server converted."""
    from tests.test_local_times import kept_zone

    _lab_with_a_kind()
    base = BASE.format(n="Default")
    at = time.time() + 30 * 3600
    at -= at % 60
    kept = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))
    local = datetime.fromtimestamp(at, ZoneInfo("Asia/Kolkata"))
    data = {"part": "mode", "heal_mode": "auto", "modal": "heal-mode-auto",
            "heal_mode_until_local": local.strftime("%Y-%m-%dT%H:%M")}
    with kept_zone("Asia/Kolkata"):
        _r, pv = _post(networks, base + "/preview", data)
        utc = re.search(r'<output class="set-origin heal-until-utc" id="heal-until-utc" '
                        r'for="heal-until-local" data-utc-of="heal-until-local" '
                        r'aria-live="polite" hx-swap-oob="true">'
                        r'([^<]*)</output>', pv)
        assert utc and utc.group(1) == time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(at))
        assert "data-quick-time" not in pv                # the picker the person set is left
        button = re.search(r'<span class="op-idle">(Turn on Auto.*?)</span>\s*'
                           r'<span class="op-busy"', pv, re.S).group(1)
        said = f"{local.strftime('%b')} {local.day} {local.strftime('%H:%M')}"
        assert f"until {said}" in _words(button) and button.endswith("(Asia/Kolkata)"), button
        r, _tab = _preview_and_confirm(networks, "Default", data)
    assert r.status_code == 200 and H.current("Default")["until"] == kept


def test_a_quick_choice_is_resolved_once_drawn_into_the_picker_and_confirmed_as_previewed(
        networks):
    """A quick choice is hours from the preview: the preview resolves it once (to the minute
    below), hands that time to the picker in the viewer's zone (`data-quick-time`, which the
    page puts in the picker), and the confirm, which sends the picker beside the still-chosen
    quick choice, keeps exactly the instant previewed, however long after the preview it is
    pressed."""
    from tests.test_local_times import kept_zone

    _lab_with_a_kind()
    base = BASE.format(n="Default")
    data = {"part": "mode", "heal_mode": "auto", "modal": "heal-mode-auto",
            "heal_mode_until_local": "", "heal_mode_for": "4"}
    with kept_zone("America/Denver"):
        before = time.time()
        _r, pv = _post(networks, base + "/preview", data)
        picker = re.search(r'<span hidden data-quick-for="heal-until-local" '
                           r'data-quick-time="([^"]*)"></span>', pv)
        assert picker, pv
        at = datetime.strptime(picker.group(1), "%Y-%m-%dT%H:%M").replace(
            tzinfo=ZoneInfo("America/Denver")).timestamp()
        assert at % 60 == 0 and before + 4 * 3600 - 60 < at <= time.time() + 4 * 3600
        fp, seen = _hidden(pv, "fingerprint"), _hidden(pv, "seen")
        r, _tab = _post(networks, base, dict(data, heal_mode_until_local=picker.group(1),
                                             fingerprint=fp, seen=seen, reason="4 h"))
    assert r.status_code == 200, _tab
    assert H.current("Default")["until"] == time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                         time.gmtime(at))
    # Seven days is the longest choice and is never past the policy's limit.
    _r, week = _post(networks, base + "/preview", dict(data, heal_mode_for="168"))
    assert "Turn on Auto for Default until" in week and "Not confirmable" not in week
    # No time chosen at all is no expiry: AUTO until turned off (C3750, cd0aa4cc: the
    # operator's change to N8, 2026-11-16), confirmable, never refused.
    _r, none = _post(networks, base + "/preview", dict(data, heal_mode_for=""))
    assert "none was given" not in none and "Not confirmable" not in none, none[-1500:]
    assert "Turn on Auto for Default until" in none


def test_the_conversions_one_each_way():
    from modules import heal_page

    denver, kolkata = ZoneInfo("America/Denver"), ZoneInfo("Asia/Kolkata")
    # A picker's time is the viewer's: MST (UTC−7) in November, MDT (UTC−6) in July.
    assert heal_page.parse_until_local("2026-11-18T04:49", denver) == "2026-11-18T11:49:00Z"
    assert heal_page.parse_until_local("2026-07-18T04:49", denver) == "2026-07-18T10:49:00Z"
    assert heal_page.parse_until_local("2026-11-18T04:49", kolkata) == "2026-11-17T23:19:00Z"
    assert heal_page.parse_until_local("tomorrow", denver) == "tomorrow"   # the policy names it
    # And back into the picker, the same minute.
    assert heal_page.local_value("2026-11-18T11:49:00Z", denver) == "2026-11-18T04:49"
    assert heal_page.local_value("not a time", denver) == ""
    # A quick choice: hours from now, to the minute below; anything else is sent on as it is.
    now = 1_800_000_000 + 59
    assert heal_page.until_in("4", now) == time.strftime(
        "%Y-%m-%dT%H:%M:%SZ", time.gmtime(1_800_000_000 + 4 * 3600))
    assert heal_page.until_in("3", now) == "3" and heal_page.until_in("x", now) == "x"


# ── In a real browser: the toggle, the dropdown and Auto until, pressed ───────────────────────

ENTER, ESCAPE, DOWN = "", "", ""


def _keys(b, *keys):
    """Real key presses to whatever has the focus (WebDriver's actions), one after another."""
    acts = []
    for k in keys:
        acts += [{"type": "keyDown", "value": k}, {"type": "keyUp", "value": k}]
    b._call("POST", f"/session/{b.session}/actions",
            {"actions": [{"type": "key", "id": "keyboard", "actions": acts}]})


#: Where a modal is and where its opener is, and what has the focus (the modal's own rule,
#: `_modal.html`: placed by its opener, below it or else above it, its left edge at the
#: opener's, inside the window's 16 px gutters).
PLACE = ("var d = document.getElementById(arguments[0]), o = arguments[1] ?"
         " document.querySelector(arguments[1]) : null;"
         "var r = d.getBoundingClientRect(), a = o ? o.getBoundingClientRect() : null;"
         "return {open: d.open, top: r.top, bottom: r.bottom, left: r.left, width: r.width,"
         " height: r.height, at: a && {top: a.top, bottom: a.bottom, left: a.left},"
         " vw: document.documentElement.clientWidth, vh: window.innerHeight,"
         " inside: d.contains(document.activeElement),"
         " focus: document.activeElement === o};")


def _settled(b, mid):
    """The modal's place once its preview has been drawn and the page has placed it again."""
    b.wait_for("var r = document.getElementById(arguments[0]).getBoundingClientRect();"
               " return r.bottom <= window.innerHeight - 15 || r.top <= 17", 10.0, mid)


def _anchored(p):
    """The modal sits by its opener as the rule says, measured here, not by the page's own
    placing function: left at the opener's (kept inside the gutters), and just below the
    opener, or just above it when below has no room."""
    g, gap = 16, 6
    left = max(g, min(p["at"]["left"], p["vw"] - g - p["width"]))
    below_fits = p["at"]["bottom"] + gap + p["height"] <= p["vh"] - g
    above_fits = p["at"]["top"] - gap - p["height"] >= g
    assert abs(p["left"] - left) <= 1, p
    if below_fits:
        assert abs(p["top"] - (p["at"]["bottom"] + gap)) <= 1, p
    elif above_fits:
        assert abs(p["bottom"] - (p["at"]["top"] - gap)) <= 1, p
    else:                                     # neither: as low as it fits, its foot in view
        assert abs(p["top"] - max(g, p["vh"] - g - p["height"])) <= 1, p
    assert p["bottom"] <= p["vh"] - g + 1 or p["top"] <= g + 1, p


def test_in_a_real_browser_the_toggle_and_the_dropdown_open_their_modal_anchored_to_them(
        networks):
    """In Firefox (skipped naming why where none runs): a fix kind's toggle, pressed from the
    keyboard, opens its modal anchored to it with the focus inside and its preview drawn;
    Escape closes it and gives the toggle the focus back. The mode dropdown, moved by its
    arrow key, opens Dry run's modal anchored to it; Cancel closes it, the dropdown back on
    Off. On a network marked lab, Auto's 4 h quick choice draws its time into the picker in
    the viewer's zone with the UTC beside it, and the confirm names that time and zone; an
    empty reason's refusal opens the modal again with the focus on the refusal; with a reason
    the confirm puts Auto in force until exactly the time drawn."""
    from tests import browser
    from tests.test_local_times import kept_zone

    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tab's own checks above still run")
    import app as APP

    page = "/v2/self-healing?tab=guards&list=Default"
    toggle = '#heal-kinds button[data-modal-open="heal-kind-missing_line"]'
    with kept_zone("Asia/Kolkata"), browser.Served(APP.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
            b.go(srv.url(page))
            b.wait_for("return !!document.getElementById('heal-tab')")
            # The toggle: a real button, reached and pressed from the keyboard.
            assert b.js(f"var t = document.querySelector('{toggle}');"
                        " return !!t && t.tagName === 'BUTTON' && t.tabIndex === 0"), toggle
            b.js(f"var t = document.querySelector('{toggle}'); t.scrollIntoView({{block: 'center'}});"
                 " t.focus(); return 1")
            assert b.js(f"return document.activeElement === document.querySelector('{toggle}')")
            _keys(b, ENTER)
            b.wait_for("return document.getElementById('heal-kind-missing_line').open")
            b.wait_for("return !!document.querySelector("
                       "'#heal-kind-missing_line-preview .heal-changes')")
            _settled(b, "heal-kind-missing_line")
            opened = b.js(PLACE, "heal-kind-missing_line", toggle)
            assert opened["inside"], opened
            _anchored(opened)
            words = b.js("return document.getElementById('heal-kind-missing_line').innerText")
            assert "Save the fix kinds for Default" in words and "Reason" in words, words
            _keys(b, ESCAPE)
            b.wait_for("return !document.getElementById('heal-kind-missing_line').open")
            assert b.js(PLACE, "heal-kind-missing_line", toggle)["focus"]
            # The dropdown, moved from the keyboard: Dry run's modal, then Cancel.
            b.js("var s = document.getElementById('heal-mode-pick');"
                 " s.scrollIntoView({block: 'center'}); s.focus(); return 1")
            _keys(b, DOWN)
            b.wait_for("return document.getElementById('heal-mode-dry_run').open")
            b.wait_for("return !!document.querySelector('#heal-mode-dry_run-preview .heal-changes')")
            _settled(b, "heal-mode-dry_run")
            dry = b.js(PLACE, "heal-mode-dry_run", "#heal-mode-pick")
            assert dry["inside"], dry
            _anchored(dry)
            b.click("#heal-mode-dry_run [data-modal-close]")
            b.wait_for("return !document.getElementById('heal-mode-dry_run').open")
            back = b.js("var s = document.getElementById('heal-mode-pick');"
                        " return {value: s.value, focus: document.activeElement === s}")
            assert back == {"value": "off", "focus": True}, back
            assert H.current("Default")["set"] == "off"
            # Auto, on a network marked lab: the 4 h quick choice, then the confirm.
            _lab_with_a_kind()
            b.go(srv.url(page))
            b.wait_for("return !!document.querySelector("
                       "'#heal-mode-pick option[data-modal-choice=\"heal-mode-auto\"]')")
            b.js("var s = document.getElementById('heal-mode-pick'); s.value = 'auto';"
                 " s.dispatchEvent(new Event('change', {bubbles: true})); return 1")
            b.wait_for("return document.getElementById('heal-mode-auto').open")
            _anchored(b.js(PLACE, "heal-mode-auto", "#heal-mode-pick"))
            b.click('#heal-mode-auto input[name="heal_mode_for"][value="8"]')
            b.wait_for("return document.getElementById('heal-until-local').value !== '' &&"
                       " /UTC$/.test(document.getElementById('heal-until-utc').textContent)")
            first = b.js("return document.getElementById('heal-until-local').value")
            # Then 4 h: the quick choice chosen last is the answer, the picker's 8 h time
            # emptied before the form is sent and the 4 h one drawn into it.
            b.click('#heal-mode-auto input[name="heal_mode_for"][value="4"]')
            b.wait_for("return document.getElementById('heal-until-local').value !== '' &&"
                       " document.getElementById('heal-until-local').value !== arguments[0]",
                       10.0, first)
            b.wait_for("return !!document.querySelector('#heal-mode-auto-preview .op-idle')"
                       " && /until/.test(document.querySelector("
                       "'#heal-mode-auto-preview .op-idle').textContent)")
            drawn = b.js("return {local: document.getElementById('heal-until-local').value,"
                         " utc: document.getElementById('heal-until-utc').textContent,"
                         " button: document.querySelector('#heal-mode-auto-preview .op-idle')"
                         ".textContent, quick: document.querySelector("
                         "'#heal-mode-auto input[name=heal_mode_for][value=\"4\"]').checked}")
            local = datetime.strptime(drawn["local"], "%Y-%m-%dT%H:%M").replace(
                tzinfo=ZoneInfo("Asia/Kolkata"))
            eight = datetime.strptime(first, "%Y-%m-%dT%H:%M").replace(
                tzinfo=ZoneInfo("Asia/Kolkata"))
            assert 4 * 3600 - 120 <= (eight - local).total_seconds() <= 4 * 3600 + 120, \
                (first, drawn)
            assert drawn["utc"] == local.astimezone(ZoneInfo("UTC")).strftime(
                "%Y-%m-%d %H:%M:%S UTC"), drawn
            said = f"{local.strftime('%b')} {local.day} {local.strftime('%H:%M')}"
            assert drawn["button"] == f"Turn on Auto for Default until {said} (Asia/Kolkata)", \
                drawn
            assert drawn["quick"], drawn
            # Confirmed with no reason: refused, the modal opened again, the focus on why.
            _settled(b, "heal-mode-auto")
            b.click("#heal-mode-auto-preview button.btn-primary")
            b.wait_for("var d = document.getElementById('heal-mode-auto');"
                       " return d && d.open && !!d.querySelector('.set-result')")
            again = b.js("var d = document.getElementById('heal-mode-auto');"
                         " return {said: d.querySelector('.set-result').innerText,"
                         " focus: document.activeElement === d.querySelector('.set-result'),"
                         " local: document.getElementById('heal-until-local').value}")
            assert "Not saved:" in again["said"] and again["focus"], again
            assert again["local"] == drawn["local"], again
            assert H.current("Default")["set"] == "off"
            b.wait_for("return !!document.querySelector('#heal-mode-auto-preview .op-idle')")
            b.type("#heal-mode-auto textarea[name=reason]", "Lab 10's walk")
            _settled(b, "heal-mode-auto")
            b.click("#heal-mode-auto-preview button.btn-primary")
            b.wait_for("return !document.getElementById('heal-mode-auto') ||"
                       " !document.getElementById('heal-mode-auto').open")
            b.wait_for("var s = document.querySelector('#heal-mode .set-result');"
                       " return !!s && document.activeElement === s")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert H.current("Default")["mode"] == "auto"
    assert H.current("Default")["until"] == local.astimezone(ZoneInfo("UTC")).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def _room(at, h, vh, more, top=64):
    """static/js/nmas_v2.js `modalRoom`, run in duktape."""
    import os

    import dukpy
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = open(os.path.join(root, "static", "js", "nmas_v2.js"), encoding="utf-8").read()
    return dukpy.evaljs("var window = {};\n" + src + "\nwindow.NMAS_V2.modalRoom("
                        f"{json.dumps(at)}, {{w: 600, h: {h}}}, {{w: 1280, h: {vh}}}, {more}, "
                        f"{top});")


@pytest.mark.parametrize("at,h,more,want", [
    ({"top": 100, "bottom": 130}, 700, 2000, 0),     # it fits below: placed there, no scroll
    ({"top": 800, "bottom": 830}, 700, 2000, 0),     # it fits above
    ({"top": 435, "bottom": 465}, 700, 2000, 287),   # neither: the page scrolls 287 px
    ({"top": 435, "bottom": 465}, 700, 100, 0),      # the page cannot scroll so far
    ({"top": 100, "bottom": 130}, 850, 2000, 0),     # the opener would go under the top bar
])
def test_c3553_a_modal_that_fits_neither_side_scrolls_the_page_to_fit_below(at, h, more, want):
    """C3553: Auto's modal (about 700 px) fitted neither below nor above its opener at
    1280×900, so it was placed as low as it fits, covering the Mode dropdown. The page scrolls
    just enough that it fits below (465 + 6 + 700 + 16 - 900 = 287), when the page can scroll
    that far and the opener stays under the top bar; otherwise nothing scrolls and it is
    placed as before."""
    assert _room(at, h, 900, more) == want


def test_c3553_in_a_real_browser_auto_s_modal_opens_below_its_dropdown_never_over_it(
        networks):
    """C3553 in Firefox at 1280×700 (the host's modal, about 700 px, met it at 900; this
    test's, about 400 px, fits on one side at 900): the Mode dropdown in the middle of the
    window, Auto's modal (taller than the room on either side) opens just below it, inside the
    window, the dropdown left in view under the top bar."""
    from tests import browser

    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the pure checks above still run")
    import app as APP

    _lab_with_a_kind()
    with browser.Served(APP.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 700})
            b.go(srv.url("/v2/self-healing?tab=guards&list=Default"))
            b.wait_for("return !!document.querySelector("
                       "'#heal-mode-pick option[data-modal-choice=\"heal-mode-auto\"]')")
            before = b.js("var s = document.getElementById('heal-mode-pick');"
                          " s.scrollIntoView({block: 'center'});"
                          " return s.getBoundingClientRect().top")
            b.js("var s = document.getElementById('heal-mode-pick'); s.value = 'auto';"
                 " s.dispatchEvent(new Event('change', {bubbles: true})); return 1")
            b.wait_for("return document.getElementById('heal-mode-auto').open")
            _settled(b, "heal-mode-auto")
            p = b.js(PLACE, "heal-mode-auto", "#heal-mode-pick")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    # The case is reached: from the middle of the window it fits on neither side.
    assert p["height"] > p["vh"] - before - 6 - 16 and p["height"] > before - 6 - 16, (before, p)
    assert p["top"] >= p["at"]["bottom"] + 5, f"the modal covers its dropdown: {p}"
    assert p["bottom"] <= p["vh"] - 15 and p["at"]["top"] >= 56, p



def test_in_a_real_browser_a_change_made_elsewhere_is_drawn_in_the_open_tab(networks):
    """C2405: the tab carried no live trigger, so a policy another person changed (another
    tab, another viewer) was drawn only once the page was loaded again. It now hears
    `settings`, which every policy change announces, and is merged in place: the new mode is
    drawn, and the tab, its dropdown and the focus on it are the same nodes as before."""
    from tests import browser

    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tab's own checks above still run")
    import app as APP
    from modules import invalidation as I

    assert I.DECLARED["heal_v2.policy_confirm"] == ("settings",)
    page = "/v2/self-healing?tab=guards&list=Default"
    with browser.Served(APP.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url(page))
            b.wait_for("return !!document.getElementById('heal-tab') && !!window.htmx")
            assert H.current("Default")["set"] == "off"
            b.js("window.__tab = document.getElementById('heal-tab');"
                 "window.__pick = document.getElementById('heal-mode-pick');"
                 "window.__pick.focus(); return 1")
            before = b.js("return document.querySelector('#heal-mode .heal-kv').innerText")
            # Another person confirms Dry run (their own request, never this page's).
            _preview_and_confirm(networks, "Default", {"part": "mode", "heal_mode": "dry_run"})
            assert H.current("Default")["set"] == "dry_run"
            b.js("htmx.trigger(document.body, 'nmas:settings'); return 1")
            b.wait_for("return document.querySelector('#heal-mode .heal-kv').innerText !== "
                       "arguments[0] && !document.querySelector('.htmx-request')", 10.0, before)
            got = b.js("return {same: document.getElementById('heal-tab') === window.__tab,"
                       " pick: document.getElementById('heal-mode-pick') === window.__pick,"
                       " focus: document.activeElement === window.__pick,"
                       " set: /Lab 10's walk/.test(document.querySelector("
                       "'#heal-mode .heal-kv').innerText)}")
            assert got == {"same": True, "pick": True, "focus": True, "set": True}, got
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()


def test_in_a_real_browser_a_card_a_person_opened_stays_through_the_tabs_redraw(networks):
    """C2405's cost, measured: with the tab live, a change elsewhere redraws it while a person
    has something open that a press opened (Stop self-healing everywhere…'s modal, asking why;
    C3158), the redraw at rest drawing it closed. What they opened stays open, with what they
    typed, as their work."""
    from tests import browser

    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tab's own checks above still run")
    import app as APP

    page = "/v2/self-healing?tab=guards&list=Default"
    with browser.Served(APP.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url(page))
            b.wait_for("return !!document.getElementById('heal-tab') && !!window.htmx")
            b.click("#heal-kill .heal-kill-btn button[data-modal-open='heal-stop']")
            b.wait_for("const d = document.getElementById('heal-stop'); return !!d && d.open &&"
                       " !document.querySelector('.htmx-request')")
            b.js("document.querySelector('#heal-stop input[name=why]').value = 'a drill';"
                 " return 1")
            _preview_and_confirm(networks, "Default", {"part": "mode", "heal_mode": "dry_run"})
            b.js("htmx.trigger(document.body, 'nmas:settings'); return 1")
            b.wait_for("return /Lab 10's walk/.test(document.querySelector("
                       "'#heal-mode .heal-kv').innerText) && !document.querySelector("
                       "'.htmx-request')", 10.0)
            assert b.js("const d = document.getElementById('heal-stop'); return !!d && d.open"), \
                "the stop modal the person opened was closed by the redraw"
            assert b.js("return document.querySelector('#heal-stop input[name=why]').value") \
                == "a drill", "what the person typed was lost in the redraw"
            # Held as their work, not stuck: their own Cancel closes it.
            b.wait_for("const d = document.getElementById('heal-stop'), r = d &&"
                       " d.getBoundingClientRect(); return !!r && r.top >= 0 &&"
                       " r.bottom <= window.innerHeight", 10.0)
            b.click("#heal-stop button[data-modal-close]")
            b.wait_for("const d = document.getElementById('heal-stop'); return !!d && !d.open &&"
                       " !document.querySelector('.htmx-request')", 10.0)
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()


def test_a_kinds_toggle_in_dry_run_previews_the_kinds_it_changes():
    """C3550: in Off or Dry run a fix kind's toggle changes `heal_kinds_auto`; its preview's
    "Kinds that heal without a person" row says the change (outside Auto, "only in Auto"),
    never "none" on both sides as unchanged."""
    from modules import heal_page
    from modules.heal import policy as P
    before = {P.MODE_KEY: "dry_run", P.KINDS_AUTO_KEY: ["missing_line"], P.KINDS_PROPOSE_KEY: []}
    after = dict(before, **{P.KINDS_AUTO_KEY: ["missing_line", "changed_line"]})
    plan = {"before": before, "after": after, "gates": [], "confirmable": True,
            "fingerprint": "f", "operands": {}, "stopped": {"stopped": False, "words": ""}}
    row = next(r for r in heal_page.preview("Default", plan, "kinds")["rows"]
               if r["where"] == "Kinds that heal without a person")
    assert row["now"] == "Missing line, only in Auto"
    assert row["after"] == "Missing line; Changed line, only in Auto" and not row["same"]
    auto = heal_page.preview("Default", dict(plan, before=dict(before, heal_mode="auto"),
                                             after=dict(after, heal_mode="auto")), "kinds")
    row = next(r for r in auto["rows"] if r["where"] == "Kinds that heal without a person")
    assert row["after"] == "Missing line; Changed line", "in Auto, the kinds alone"


def test_c3557_a_viewer_who_may_not_configure_sees_every_opener_disabled_with_its_reason(
        networks, monkeypatch):
    """The Mode dropdown, each kind's toggle, Change fix kinds…, each hard stop's Edit… and
    Stop self-healing everywhere… are gated as their confirms are: a viewer who may not
    configure sees each disabled with its reason, never a modal it can only preview."""
    from modules import identity

    real = identity.may
    monkeypatch.setattr(identity, "may", lambda ident, kind, operation="": (
        (False, "requires an admin") if kind == "configure" else real(ident, kind, operation)))
    _mark_lab()
    r = networks["client"].get("/v2/self-healing?tab=guards&list=Default")
    tab = outside_modals(r.get_data(as_text=True).split('id="heal-tab"', 1)[1])
    openers = re.findall(r"<button[^>]*data-modal-open=[^>]*>", tab)
    assert len(openers) >= 8, openers
    refused = 'disabled aria-disabled="true" data-refused="Not available to you: requires an admin"'
    assert all(refused in tag for tag in openers), [t for t in openers if refused not in t]
    select = re.search(r'<select id="heal-mode-pick"[^>]*>', tab).group(0)
    assert refused in select
    assert '<span class="small muted" data-refused-words>(Not available to you: requires an ' \
           'admin)</span>' in tab
    # Pressed all the same (a hand-made request), the change is refused by its route's gate
    # and the mode stays as it was.
    r, said = _post(networks, BASE.format(n="Default"), {"heal_mode": "dry_run",
                                                         "reason": "a viewer's try"})
    assert r.status_code == 403, said
    _r, html = _get(networks, BASE.format(n="Default") + "/tab")
    assert '<option value="off" selected>Off</option>' in html
