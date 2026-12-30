"""The device page's History tab (NSOT_GUI_BRIEF 3.3; step 4): one timeline of
the device's golden commits, intent commits and deploy and restore receipts,
newest first, from `device_page.history()`.

On test_device_v2's lab: r3 with r2's REAL config committed as its golden by
`save_golden` (Source: capture), then an intent commit and receipts written
through the real receipt store. A record that cannot be read is said; a cut
timeline says where it was cut.
"""

import re
import time

import pytest

from tests.test_device_v2 import _get, _text, lab  # noqa: F401 (the fixture)


def _receipt(outcome="deployed", at=None, reason="", **more):
    from modules.nsot import receipts
    row = {"id": "r1", "at": at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 5)),
           "action": "deploy", "device": "r3", "actor": "operator@example.com",
           "outcome": outcome, "program_lines": 3, "reason": reason, "golden_commit": "abc1234def",
           # Every kept row carries `sent` (`receipts.rows_for`, from 7.1), by its one answer.
           "sent": receipts.was_sent({"commands": ["x"], "outcome": outcome,
                                      "stage": more.get("stage", "")}), **more}
    assert receipts.write("Lab", [row])["ok"]


def _intent_commit(lab):
    from modules.nsot import hostvars
    from modules.nsot.parsers import get_parser
    from modules.nsot.repo import save_host_vars
    hv = get_parser("cisco_iosxe").parse(open(_r2(), encoding="utf-8").read())
    hv["hostname"] = "r3"
    hostvars.write_committed(lab["repo"], hv)
    assert save_host_vars("Lab", ["r3"], actor="t", source="extraction")["ok"]


def _r2():
    from tests.test_intent_match import R2
    return R2


def _kept(lab):
    """What the History tab reads and must leave as it was: the list's deploy receipts, byte
    for byte, and its repository's head (a read writes nothing, CLAUDE.md)."""
    from modules.nsot import receipts
    from modules.nsot import repo as R
    path = receipts.path_for("Lab")
    try:
        with open(path, "rb") as fh:
            kept = fh.read()
    except FileNotFoundError:
        kept = None
    return kept, R.git(lab["repo"], "rev-parse", "HEAD")[1]


class TestTheTimeline:
    def test_the_golden_capture_is_there_with_its_workflow_and_person(self, lab):
        before = _kept(lab)
        r, html = _get(lab, "/v2/device/r3/history")
        assert r.status_code == 200
        assert _kept(lab) == before, "drawing the timeline wrote a receipt or a commit"
        text = _text(html)
        assert "Saved config recorded (capture)" in text
        summary = _text(re.search(r'<summary class="hist-sum">(.*?)</summary>', html, re.S).group(1))
        # Board E2a: the line names the person by display name, the part before the "@".
        assert "Saved config recorded (capture)" in summary and summary.strip().endswith(" operator")
        more = _text(re.search(r'<div class="hist-detail tl-more">(.*?)</div>', html, re.S).group(1))
        # Opened, By names the person the same way; the identity the record keeps is after
        # the row's record, in the closed "The identity as recorded", kept across redraws.
        assert "By operator (not verified)" in more
        assert "The identity as recorded operator@example.com (not verified)" in more
        assert '<details class="id-record small muted" data-keep="tl-who-' in html

    def test_a_long_note_expands_under_its_row_and_never_widens_the_summary(self, lab, monkeypatch):
        """The operator, 2026-10-02: r1's redeploy restart carried its reason, the window's
        why, a correction and who with how identified, in a narrow left column, so its row was
        many times taller than its neighbours. ONE line per row (what, marks, short who); the
        full wording expands UNDER it at full width."""
        from modules import device_page
        long_note = "the redeploy was planned; the tool could not record a window until 30c2fd4"
        asked = []
        monkeypatch.setattr(device_page, "history", lambda ref, dev, limit=None, kinds=None, before=None: asked.append(dev["hostname"]) or {
            "events": [{"at": "2026-10-01T16:58:00Z", "kind": "restart",
                        "what": "Restarted as planned", "marks": ["corrected"],
                        "who": "alex (host login, not a verified identity)",
                        "who_short": "alex", "correction": long_note,
                        "detail": "reason: Reload Command; planned: lab redeploy",
                        "sha": "", "outcome": "planned"}],
            "errors": [], "cut": [], "limit": 50})
        r, html = _get(lab, "/v2/device/r3/history")
        assert asked == ["r3"], asked
        summary = _text(re.search(r'<summary class="hist-sum">(.*?)</summary>', html, re.S).group(1))
        assert summary.strip().endswith("Restarted as planned · corrected alex"), summary
        assert long_note not in summary and "host login" not in summary
        more = _text(re.search(r'<div class="hist-detail tl-more">(.*?)</div>', html, re.S).group(1))
        for words in (long_note, "By alex (host login, not a verified identity)",
                      "reason: Reload Command"):
            assert words in more

    def test_the_short_name_drops_only_how_the_person_was_identified(self):
        from modules.history_sources import short_who
        assert short_who("alex (host login, not a verified identity)") == "alex"
        assert short_who("operator@example.com") == "operator@example.com"
        assert short_who("") == ""

    def test_three_records_newest_first(self, lab):
        time.sleep(1.1)                      # the intent commit is a second later than the golden
        _intent_commit(lab)
        _receipt()
        before = _kept(lab)
        _r, html = _get(lab, "/v2/device/r3/history")
        assert _kept(lab) == before, "drawing the timeline wrote a receipt or a commit"
        whats = re.findall(r"<strong>([^<]+)</strong>", html)
        # An intent line names its Source: trailer since C359 (2026-10-03).
        assert whats[:3] == ["Deployed: deployed", "Intent committed (extraction)",
                             "Saved config recorded (capture)"]
        assert "3 line(s) sent" in _text(html) and "abc1234def" in html

    @pytest.mark.parametrize("row", [
        # The host's s2, 2026-11-16: refused at the pre-apply checks, kept with sent false.
        {"outcome": "failed", "stage": "pre_apply", "sent": False,
         "reason": "The port is err-disabled"},
        # The host's r7, 2026-10-22: stopped at pre_snapshot, kept before C1540's fix as sent.
        {"outcome": "failed", "stage": "pre_snapshot", "sent": True,
         "reason": "Pre-snapshot failed for 1 device(s)"},
    ])
    def test_a_run_that_stopped_before_its_send_says_nothing_was_sent(self, lab, row):
        """C1540: History drew a receipt's program size as "3 line(s) sent" for a run that
        stopped before its send (the host's s2 and r7 receipts); it now says nothing was sent."""
        from modules import attention as A
        from modules.nsot import receipts
        _receipt(**row)
        kept = receipts.read("Lab", "r3")["rows"][0]
        assert receipts.row_sent(kept) is False
        _r, html = _get(lab, "/v2/device/r3/history")
        text = _text(html)
        assert "nothing sent" in text and "line(s) sent" not in text, text
        # Needs attention's deploys row reads the same answer: a warning, nothing sent, never
        # the danger a part-changed device is (its kept `sent` true on the second shape).
        (att,) = A.deploy_source(read=lambda: {"state": "ok", "rows": [dict(kept, list="Lab")]},
                                 baseline=lambda *a, **k: None)["rows"]
        assert (att["level"], att["operands"]["sent_lines"]) == ("warning", 0), att

    def test_a_deploy_whose_verify_did_not_pass_says_so_and_is_drawn_failed(self, lab):
        """C1661: a deploy that landed and whose verify did not pass read "Deployed: deployed"
        like one that passed; its row now says NOT verified on its line, is drawn failed, and
        its record names each cause from the receipt's own decision."""
        from modules.nsot import receipts
        _receipt(checks={"ran": True, "ok": False,
                         "issues": ["GigabitEthernet2 went down, which the program did not shut"]})
        before = receipts.read("Lab", "r3")["rows"]
        _r, html = _get(lab, "/v2/device/r3/history")
        text = _text(html)
        assert "3 line(s) sent; NOT verified" in text and "· NOT verified" in text, text
        assert re.search(r'badge-danger[^>]*>[^<]*receipt', html)
        # Each cause drawn is the one the receipt keeps, read from its store.
        kept = receipts.read("Lab", "r3")["rows"]
        drawn = re.search(r"Verify did NOT pass: (.+?) shut", text).group(1) + " shut"
        assert drawn == "; ".join(kept[0]["checks"]["issues"]), (drawn, kept)
        # Drawing it judged the receipt and wrote nothing back (a read writes nothing).
        assert kept == before

    @pytest.mark.parametrize("row, short, full", [
        ({"outcome": "deployed", "checks": {"ran": True, "ok": True}}, "verified",
         "Verify passed"),
        ({"outcome": "deployed", "checks": {"ran": True, "ok": False}}, "NOT verified",
         "Verify did NOT pass: its receipt records no cause for it"),
        ({"outcome": "failed", "stage": "deploy"}, "verify not run",
         "Verify not run: the run ended at its Send step"),
        ({"outcome": "deployed"}, "verify not run",
         "Verify not run: its receipt records no verify"),
        ({"outcome": "refused", "stage": "config_diff"}, "", ""),
    ], ids=["passed", "not-passed", "stopped-at-a-stage", "no-record", "nothing-sent"])
    def test_every_deploy_row_says_verified_not_verified_or_not_run_and_why(self, row, short,
                                                                            full):
        from modules.history_sources import _verify_words
        got = _verify_words({"action": "deploy", **row})
        assert (got["short"], got["full"]) == (short, full), got

    def test_c1129_the_record_says_what_verify_read_the_save_and_what_the_rollback_left(
            self, lab):
        """C1129: today's Changes tab drew a receipt's checks before and after, its save to
        startup and its rollback's remaining lines; v2's History row drew none of them. The
        record now says each, from the receipt, a count not read as "not read" and each
        remaining line masked again."""
        _receipt(outcome="rolled_back",
                 checks={"ran": True, "ok": False, "issues": ["Gi2 went down"],
                         "neighbours": {"ospf": [2, 1]}, "routes": [14, -1],
                         "interfaces_up": [6, 5]},
                 saved_startup={"state": "not_run", "detail": "the change was rolled back"},
                 rollback={"performed": True, "state": "incomplete",
                           "detail": "1 line could not be undone",
                           "remaining": ["ip sla 3", "username admin secret 5 $1$abcd$efghijk"]})
        from modules.nsot import receipts
        before = receipts.read("Lab", "r3")["rows"]
        _r, html = _get(lab, "/v2/device/r3/history")
        text = _text(html)
        for words in ("OSPF neighbours: 2 before, 1 after", "Routes: 14 before, not read after",
                      "Interfaces up: 6 before, 5 after",
                      "Not saved to startup: the change was rolled back",
                      "incomplete: 1 line could not be undone", "Rollback left", "ip sla 3"):
            assert words in text, (words, text)
        assert "$1$abcd$efghijk" not in html
        # What is drawn is the receipt's own: each line the rollback left, in the store's order,
        # and drawing it wrote nothing back.
        from modules.redact import redact_text
        kept = receipts.read("Lab", "r3")["rows"]
        left = "; ".join(redact_text(x) for x in kept[0]["rollback"]["remaining"])
        from markupsafe import escape
        assert left.startswith("ip sla 3; ") and str(escape(left)) in html, (left, html)
        assert kept == before

    def test_c1129_a_receipt_with_no_counts_draws_no_before_and_after(self):
        """A receipt written before the counts were kept, and a verify that did not run, have
        no before-and-after line: nothing is drawn as 0."""
        from modules.preview_confirm import before_after_words
        assert before_after_words({"ran": True, "ok": True}) == []
        assert before_after_words({"ran": False, "routes": [3, 3]}) == []
        assert before_after_words({"ran": True, "routes": [None, None]}) == []
        assert before_after_words({"ran": True, "neighbours": {"bgp": [None, 4]}}) == [
            "BGP neighbours: not read before, 4 after"]

    def test_c1129_the_deploy_card_draws_the_counts_too(self):
        """The deploy result card draws the same lines, from `verify_words`: one home."""
        from modules.preview_confirm import operation_result
        row = {"device": "r3", "action": "deploy", "outcome": "deployed", "sent": True,
               "program_lines": 1, "program": ["interface Loopback9"],
               "checks": {"ran": True, "ok": True,
                                              "neighbours": {"bgp": [3, 3]},
                                              "routes": [10, 10], "interfaces_up": [4, 4]}}
        (t,) = operation_result([row], {}, {"ok": True}, "deploy")["targets"]
        assert t["verify_words"][:3] == ["BGP neighbours: 3 before, 3 after",
                                         "Routes: 10 before, 10 after",
                                         "Interfaces up: 4 before, 4 after"], t["verify_words"]

    def test_a_failed_deploy_is_drawn_as_one(self, lab):
        _receipt(outcome="rolled_back", reason="verify failed: OSPF neighbour lost")
        before = _kept(lab)
        _r, html = _get(lab, "/v2/device/r3/history")
        assert _kept(lab) == before, "drawing the failed deploy wrote a receipt or a commit"
        assert re.search(r'badge-danger[^>]*>[^<]*receipt', html)
        assert "Deployed: rolled back" in html and "verify failed: OSPF neighbour lost" in html

    def test_an_unreadable_record_is_said_never_a_shorter_timeline(self, lab, monkeypatch):
        before = _kept(lab)
        monkeypatch.setattr("modules.nsot.receipts.read", lambda *a, **k: {
            "state": "unreadable", "rows": [], "error": "line 3 is not JSON"})
        _r, html = _get(lab, "/v2/device/r3/history")
        # An unreadable store is said, never rewritten or replaced by the read.
        assert _kept(lab) == before, "an unreadable record was written over"
        text = _text(html)
        assert "the deploy receipts could not be read: line 3 is not JSON" in text
        assert "not the same as nothing having happened" in text
        assert "Saved config recorded (capture)" in text

    def test_a_cut_timeline_says_where(self, lab, monkeypatch):
        from modules import device_page
        monkeypatch.setattr(device_page, "HISTORY_LIMIT", 1)
        _receipt()                           # a second record beside the golden
        before = _kept(lab)
        _r, html = _get(lab, "/v2/device/r3/history")
        assert _kept(lab) == before, "cutting the timeline wrote a receipt or a commit"
        # The one timeline (C369): the newest of how many, and where the rest are.
        assert re.search(r"Showing the newest 1 of \d+", html), html

    def test_the_tab_opens_with_what_happened_last(self, lab):
        """Stage 5 step 6 (C: the sentence first): the tab opens with its newest record, when
        and what, the first row below it, never a count (the rows are a page of the newest
        50); with nothing recorded, no sentence."""
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 5))
        _receipt(at=at)
        _r, html = _get(lab, "/v2/device/r3/history")
        said = re.search(r'<p class="doc-summary hist-said" data-said>(.*?)</p>', html, re.S)
        assert said, html[:2000]
        assert f'datetime="{at}"' in said.group(1)
        assert _text(said.group(1)).startswith("r3's newest record, ")
        assert _text(said.group(1)).endswith(": Deployed: deployed.")
        assert html.index("data-said") < html.index("<strong>Deployed: deployed</strong>")
        _r, none = _get(lab, "/v2/device/r9/history")
        assert "data-said" not in none
        # What it stands on: the receipt written is the device's newest record.
        from modules.nsot import receipts
        assert [r["at"] for r in receipts.read("Lab")["rows"] if r.get("device") == "r3"] == [at]

    def test_nothing_recorded_says_so(self, lab):
        before = _kept(lab)
        _r, html = _get(lab, "/v2/device/r9/history")
        # Asking about a device with nothing recorded records nothing for it.
        assert _kept(lab) == before, "an empty timeline wrote a receipt or a commit"
        assert "Nothing is recorded for r9 yet" in _text(html)


class TestTheTab:
    def test_the_tab_is_built_and_the_fragment_strict(self, lab):
        from modules import csp
        r, html = _get(lab, "/v2/device/r3?tab=history")
        assert 'hx-get="/v2/device/r3/history?list=Lab"' in html and 'id="history"' in html
        r, frag = _get(lab, "/v2/device/r3/history")
        assert r.headers.get("Content-Security-Policy") == csp.STRICT_POLICY
        assert not re.search(r"\sstyle=|\son[a-z]+=", frag)
        assert frag.lstrip().startswith('<section class="card history" id="history"')
        keys = re.findall(r"nmas:(\w+) from:body", re.search(r'hx-trigger="([^"]*)"', frag).group(1))
        # + rotation and device_state (C359): a persist and a rotation re-read History; +
        # inventory: a device marked drained or cleared (modules/drained.py); + reveals: a
        # log line of the device revealed (C818); + fault_drills: a fault drill declared on
        # the device is a History row (C3142); + heal_decisions: a pass's self-healing
        # decisions are History rows (C2851). C2406: it hears `history` alone, which a write
        # under each of those keys carries, so each still redraws it, a reader's timer never.
        # + history_index (C3166): the timeline index announces when a read moved the rows it
        # holds for the tab, a read after a write, never on its timer alone.
        from modules import invalidation
        assert keys == ["history", "history_index"]
        assert invalidation.ANNOUNCERS["history-index"] == ("history_index",)
        for key in ("goldens", "heal_decisions", "deploy_job", "restarts", "fault_drills",
                    "acknowledgements", "rotation", "device_state", "inventory", "reveals"):
            assert "history" in invalidation.with_history([key], "a write"), key
            assert "history" not in invalidation.with_history([key], "reader:a-reader"), key


HEAD = re.compile(r'<div class="hist-head"[^>]*>(.*?)</div>', re.S)


def _columns(html):
    return re.findall(r"<span>([^<]*)</span>", HEAD.search(html).group(1))


class TestTheTabHasNoDeviceColumn:
    """The operator, 2026-11-13: "no Device column on a device's own History tab". Every row
    there is that device's, so the column is not drawn; the fleet's History keeps it. A row
    that is also another device's still says so, in its line.

    The one timeline macro (templates/v2/_timeline.html) drawn over the lab's own rows, as
    the reader returns them (`device_page.history`): with the device named (*here*, the tab)
    and without (the History page). In a real browser, where its cells line up under their
    headings and a pressed row opens: tests/test_v2_layout_in_a_browser.py."""

    DRAW = ('{% from "v2/_timeline.html" import timeline_rows, timeline_page %}'
            "{{ timeline_rows(h, here=here) }}|MORE|{{ timeline_page(h, here=here) }}")

    def _drawn(self, lab, here, change=None):
        import app as A
        from flask import render_template_string
        from modules import device_page
        from modules.nsot import listref

        got = device_page.history(listref.resolve("Lab"), {"hostname": "r3"})
        if change:
            change(next(e for e in got["events"] if e["kind"] == "golden"))
        with A.app.test_request_context("/v2/device/r3/history?list=Lab"):
            return render_template_string(self.DRAW, h=got, here=here).split("|MORE|")

    def test_the_tab_draws_no_device_column_and_history_keeps_it(self, lab):
        _receipt()
        tab, more = self._drawn(lab, "r3")
        assert tab.count('class="hist-sum"') >= 2, "the golden and the deploy are drawn"
        assert _columns(tab) == ["", "When", "Kind", "What", "Who"]
        assert 'class="hist-list hist-tl hist-own"' in tab and "hist-dev" not in tab
        # Each line has as many cells as its head: when, kind, what, who; Load more's rows
        # (the macro's page alone) the same.
        for line in re.findall(r'<summary class="hist-sum">(.*?)</summary>', tab + more, re.S):
            assert re.findall(r'<span class="(hist-\w+)', line) == [
                "hist-when", "hist-kind", "hist-what", "hist-who"], line
        assert more.count('class="hist-sum"') >= 2
        page, _more = self._drawn(lab, "")
        assert _columns(page) == ["", "When", "Kind", "Device", "What", "Who"]
        assert 'class="hist-list hist-tl"' in page
        devices = re.findall(r'<span class="hist-dev[^"]*">\s*([^<]*?)\s*</span>', page)
        assert set(devices) == {"r3"} and len(devices) == page.count('class="hist-sum"')

    @pytest.mark.parametrize("devices, said", [
        (["r3"], None),
        (["r3", "r9"], "with r9"),
        (["r3", "r8", "r9"], "with r8, r9"),
        (["r1", "r2", "r3", "r4", "r6", "s1", "s2", "s3", "s4"], "with 8 other devices"),
        (["*"], "every device"),
        ([], "fleet"),
    ])
    def test_a_row_that_is_not_this_devices_alone_says_so_in_its_line(self, lab, devices, said):
        """The lab's own golden row as the reader returns it, its devices changed: what the
        Device cell said beyond this device joins the line's marks; on the History page,
        which names the devices in their column, the line says nothing more."""
        from modules import history_sources

        def change(row):
            row["devices"] = list(devices)
            row["devices_words"] = history_sources.devices_words(devices)

        line = re.compile(r'data-kind="golden"[^>]*>\s*<summary class="hist-sum">(.*?)</summary>',
                          re.S)
        also = re.compile(r'<span class="tl-mark tl-also"> · ([^<]*)</span>')
        tab, _more = self._drawn(lab, "r3", change)
        assert also.findall(line.search(tab).group(1)) == ([said] if said else [])
        assert "hist-dev" not in tab
        page, _more = self._drawn(lab, "", change)
        assert also.findall(line.search(page).group(1)) == []
        assert (history_sources.devices_words(devices)
                in re.search(r'<span class="hist-dev[^"]*">\s*([^<]*?)\s*</span>',
                             line.search(page).group(1)).group(1))
