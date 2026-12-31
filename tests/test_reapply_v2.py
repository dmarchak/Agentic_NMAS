"""History › Baselines › Re-apply… on v2 (2026-10-10; the `reapply` today's-page gap closed).

The page plans through THE restore plan (`routes.golden.restore_plan`, tested on its own) and
runs through a device Restore's job (`deploy_job.start_restore`); here, replaced at that edge:
- each device falls in one state: will be restored, needs a stated reason (sent to its own
  Restore, never confirmed here), blocked (an error, a refusal, or another operation's hold),
  or already as the baseline holds it; the counts come first; devices the baseline predates
  are listed as left as they are;
- the confirm body carries only the devices that can go, with the hashes drawn;
- what is drawn is masked; a name that is no baseline, and a withdrawn baseline, are said;
- the confirm starts the restore job with exactly the confirmed devices, and refuses a body
  missing a hash or naming no network;
- History's Re-apply… opens it on v2.
"""

import json
import re

import pytest

from tests.test_device_capture_v2 import lab  # noqa: F401 (the fixture)

TAG = "baseline/20261001T000000Z"
PLANTED = "PLANTEDCOMMUNITY55"


def _dev(name, **over):
    d = {"device": name, "deployable": True, "commands": [f"hostname {name}"],
         "capture_hash": f"c-{name}", "command_hash": f"h-{name}", "checks": [],
         "intent": {"action": "restore"}, "residue": [], "excluded_unrenderable": []}
    d.update(over)
    return d


PLAN = {"ok": True, "devices": [
    _dev("r1"),
    _dev("r2", authorisation_ok=False, dangerous=["no ip routing"]),
    _dev("r3", deployable=False, blocking_reasons=["no saved config at the fleet snapshot"]),
    _dev("r4", commands=[], intent={"action": "unchanged"}),
    _dev("r5", busy="r5 is held by a deploy (ana, 20 s)"),
    _dev("r6", commands=[f"snmp-server community {PLANTED} RO"]),
], "skipped": [{"hostname": "r9", "not_at_ref": True}]}


def _restores(monkeypatch):
    """Every restore job started from here on: the page and its preview are a plan, and start
    none (only the confirm does)."""
    started = []
    monkeypatch.setattr("modules.deploy_job.start_restore",
                        lambda *a, **k: started.append(a[:2]) or "job-never")
    return started


@pytest.fixture
def planned(lab, monkeypatch):  # noqa: F811
    monkeypatch.setattr("routes.golden.restore_plan", lambda *a, **k: json.loads(
        json.dumps(PLAN)))
    return dict(lab, started=_restores(monkeypatch))


def _page(lab, tag=TAG):  # noqa: F811
    """The Re-apply page as the person sees it: drawn at once, its preview region planned once
    it has drawn (C3166, tests/starting_slot.py)."""
    from tests import starting_slot
    r, html = _get(lab, f"/v2/history/reapply?list=Lab&tag={tag}")
    if starting_slot.slot(html, starting_slot.APPLY) is None:   # no fleet snapshot: no plan
        return r, html
    asked, region = _get(lab, starting_slot.url(html, starting_slot.APPLY))
    assert asked.status_code == 200, region[:600]
    return r, starting_slot.swap(html, region, starting_slot.APPLY)


def _get(lab, url):
    r = lab["client"].get(url)
    return r, r.get_data(as_text=True)


def test_the_page_draws_at_once_and_its_preview_plans_once_it_has_drawn(lab, monkeypatch):  # noqa: F811
    """C3166: the Re-apply page plans nothing: it draws its preview region as a starting slot,
    busy, whose request (once the page has drawn) plans the fleet snapshot once for the page's
    network and draws the counts and the confirm."""
    from tests import starting_slot

    plans = []

    def counted(*a, **k):
        plans.append(a[:2])
        return json.loads(json.dumps(PLAN))
    monkeypatch.setattr("routes.golden.restore_plan", counted)
    r = lab["client"].get(f"/v2/history/reapply?list=Lab&tag={TAG}")
    page = r.get_data(as_text=True)
    assert r.status_code == 200 and plans == []
    assert "Planning the re-apply" in page and 'class="tpl-counts"' not in page
    url = starting_slot.url(page, starting_slot.APPLY)
    assert url.startswith("/v2/history/reapply/preview?") and "list=Lab" in url, url
    drawn = starting_slot.drawn(lab["client"], page, starting_slot.APPLY)
    assert plans == [("Lab", TAG)], plans
    assert 'class="tpl-counts"' in drawn and 'id="apply-confirm"' in drawn


def test_c4700_a_preview_says_what_it_would_send_never_that_it_sent(planned, monkeypatch):
    """C4700 (C1302's shot `reapply-page-1280`): each device's line said "1 line(s) sent" in a
    preview, where nothing has been sent, and under "blocked: nothing is sent". A device the
    re-apply restores says what the confirm would send; one it does not, that its program is
    not sent by it: pressing the confirm sends exactly the devices whose line says "to send"."""
    from modules import deploy_job
    from tests.v2_confirm import confirm_body, post_confirm

    _r, html = _page(planned)
    summary = {m.group(1): m.group(2) for m in re.finditer(
        r'<summary><strong>(r\d)</strong>(.*?)</summary>', html, re.S)}
    assert "line(s)" not in html and "lines sent" not in html, html
    assert "1 line to send" in summary["r1"], summary["r1"]          # will be restored
    for blocked in ("r2", "r3"):                                         # needs a reason; blocked
        assert "1 line planned, not sent in this re-apply" in summary[blocked], \
            summary[blocked]
    got = {}
    monkeypatch.setattr("modules.nsot.listref.exists", lambda n: n == "Lab")
    monkeypatch.setattr(deploy_job, "start_restore",
                        lambda *a, **k: got.update(sent=set(a[2])) or "job9")
    r = post_confirm(planned["client"], "/v2/history/reapply/confirm", confirm_body(html))
    assert r.status_code == 202, r.get_data(as_text=True)[:400]
    to_send = {d for d, words in summary.items() if re.search(r"\d+ lines? to send", words)}
    assert got["sent"] == to_send and not got["sent"] & {"r2", "r3"}, (got, to_send)


def test_each_device_falls_in_one_state_the_counts_first(planned):
    r, html = _page(planned)
    assert planned["started"] == [], "drawing the re-apply started a restore"
    assert r.status_code == 200
    counts = html[html.index('class="tpl-counts"'):html.index("</p>", html.index("tpl-counts"))]
    assert "will be restored <strong>2</strong>" in counts                 # r1, r6
    assert "needs a stated reason" in counts and "blocked: nothing is sent <strong>2</strong>" \
        in counts                                                          # r3, r5
    assert "already as the fleet snapshot holds it <strong>1</strong>" in counts  # r4
    assert "left as they are <strong>1</strong>" in counts and "the fleet snapshot predates it" in html
    assert "r5 is held by a deploy" in html
    # C1859: a device the batch leaves out says so before its reason, so its failing check
    # never reads as the batch's beside the enabled confirm.
    r5 = html[html.index('id="apply-r5"'):]
    r5 = r5[:r5.index("</details>")]
    assert '<p class="apply-refused">Not in this re-apply: r5 is held by a deploy' in r5, r5
    assert html.count("Not in this re-apply:") == len(re.findall(r'class="apply-refused"', html))
    assert 'href="/v2/device/r2?op=restore&amp;moment=' in html, "r2 is sent to its own Restore"


def test_the_confirm_carries_only_the_devices_that_can_go(planned):
    _r, html = _page(planned)
    assert planned["started"] == [], "drawing the re-apply started a restore"
    from tests.v2_confirm import confirm_body
    body = confirm_body(html)
    assert set(body["confirmations"]) == {"r1", "r6"}
    assert body["command_hashes"] == {"r1": "h-r1", "r6": "h-r6"} and body["tag"] == TAG
    assert "Re-apply to 2 devices" in html


def test_what_is_drawn_is_masked(planned):
    _r, html = _page(planned)
    assert planned["started"] == [], "drawing the re-apply started a restore"
    assert "snmp-server community" in html and PLANTED not in html


@pytest.mark.parametrize("tag,words", [("golden/r1/x", "golden/r1/x is not a fleet snapshot"),
                                       ("", "No fleet snapshot was chosen")])
def test_a_name_that_is_no_baseline_is_said(planned, tag, words):
    """Premise corrected (Stage 5 step 6; the empty case asserted "is not a baseline", drawn
    as "nothing is not a baseline"): a wrong tag is named as no baseline, no tag says none was
    chosen, and each links the Baselines tab a re-apply starts from."""
    _r, html = _page(planned, tag)
    assert planned["started"] == [], "drawing the re-apply started a restore"
    assert words in html and 'id="apply-confirm"' not in html
    assert "nothing is not a fleet snapshot" not in html
    assert re.search(r'<a href="/v2/history\?[^"]*tab=baselines[^"]*" data-choose-baseline>', html)


def test_a_withdrawn_baseline_is_said(lab, monkeypatch):  # noqa: F811
    from modules.nsot.restore import WithdrawnBaseline

    def withdrawn(*a, **k):
        raise WithdrawnBaseline({"tag": TAG, "decided": "2026-10-02", "by": "ana",
                                 "why": "a device was not at intent"})
    monkeypatch.setattr("routes.golden.restore_plan", withdrawn)
    started = _restores(monkeypatch)
    _r, html = _page(lab)
    assert started == [], "a withdrawn fleet snapshot started a restore"
    assert "is withdrawn" in html and "a device was not at intent" in html
    assert "Nothing was planned or sent" in html and 'id="apply-confirm"' not in html


class TestTheConfirm:
    def test_it_starts_the_restore_job_with_exactly_the_confirmed_devices(self, lab,  # noqa: F811
                                                                          monkeypatch):
        from modules import deploy_job
        got = {}
        monkeypatch.setattr("modules.nsot.listref.exists", lambda n: n == "Lab")
        monkeypatch.setattr(deploy_job, "start_restore",
                            lambda *a, **k: got.update(args=a, kw=k) or "job9")
        from tests.v2_confirm import job_of, post_confirm
        r = post_confirm(lab["client"], "/v2/history/reapply/confirm", {
            "list": "Lab", "tag": TAG, "confirmations": {"r1": "c-r1"},
            "command_hashes": {"r1": "h-r1"}})
        # The answer is the job's card in place, and the confirm drawn again as started (C850).
        html = r.get_data(as_text=True)
        assert r.status_code == 202 and job_of(r) == "job9", html[:400]
        assert 'id="apply-confirm" hx-swap-oob="true" disabled' in html
        assert got["args"][:4] == ("Lab", TAG, {"r1": "c-r1"}, {"r1": "h-r1"})
        assert got["kw"]["authorise"] == {} and got["kw"]["un_onboard"] is None

    @pytest.mark.parametrize("body", [
        {"list": "Lab", "tag": TAG, "confirmations": {"r1": "c"}, "command_hashes": {}},
        {"list": "Nope", "tag": TAG, "confirmations": {"r1": "c"},
         "command_hashes": {"r1": "h"}},
        {"list": "Lab", "tag": "golden/x", "confirmations": {"r1": "c"},
         "command_hashes": {"r1": "h"}},
    ])
    def test_a_body_missing_its_binding_starts_nothing(self, lab, monkeypatch, body):  # noqa: F811
        from modules import deploy_job
        monkeypatch.setattr("modules.nsot.listref.exists", lambda n: n == "Lab")
        monkeypatch.setattr(deploy_job, "start_restore", lambda *a, **k: pytest.fail("started"))
        from tests.v2_confirm import post_confirm
        r = post_confirm(lab["client"], "/v2/history/reapply/confirm", body)
        html = r.get_data(as_text=True)
        assert r.status_code == 400 and "Nothing was sent" in html and 'role="alert"' in html


def test_history_s_re_apply_opens_it_on_v2():
    import os
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "templates/v2/_history_body.html"), encoding="utf-8").read()
    assert "url_for('v2.history_reapply', list=ref.name, tag=r.tag)" in src
    assert 'data-todays-page="reapply"' not in src


def test_c1455_a_device_row_names_the_later_saves_the_re_apply_takes_back(lab, monkeypatch):  # noqa: F811
    """C1455: a fleet re-apply named no later save it takes back. A device whose saved config
    was saved again after the fleet snapshot says how many, the newest named; one that was not
    says nothing."""
    plan = json.loads(json.dumps(PLAN))
    plan["devices"][0]["later_saves"] = {"count": 4, "newest": {
        "sha": "abc1234", "when": "2026-12-01T09:30:00+00:00"}}
    asked = []
    monkeypatch.setattr("routes.golden.restore_plan", lambda *a, **k: asked.append(a) or plan)
    _r, html = _page(lab)
    assert len(asked) == 1, "the page's one plan names the saves; no read per device"
    row = html[html.index('id="apply-r1"'):]
    row = row[:row.index("</details>")]
    assert "Takes back 4 later saves of its saved config, the newest" in row, row
    assert "(abc1234)" in row and 'datetime="2026-12-01T09:30:00Z"' in row, "drawn by the clock"
    assert "merge-only" in row, row
    other = html[html.index('id="apply-r6"'):]
    assert "Takes back" not in other[:other.index("</details>")]
