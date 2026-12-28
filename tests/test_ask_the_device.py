"""Ask the device (C547; board A, signed off 2026-10-08; NSOT_READS.md section 3).

The device page's tab on test_device_v2's lab (r3, with r2's real config as its golden). The
device session is faked at the connection seam (`connection.with_temp_connection`), answering
from real captures; the reads engine, its hold, masking, record and job, the routes and the
templates all run for real.
"""

import html as html_mod
import os
import re
import threading

import pytest

from tests.test_device_v2 import lab  # noqa: F401 (the fixture)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures")


def _text(*parts):
    with open(os.path.join(FIX, *parts), encoding="utf-8") as fh:
        return fh.read()


class Device:
    """r3's session: answers by command, every command recorded."""

    def __init__(self):
        self.answers = {"show running-config": _text("configs", "fleet", "r2.cfg"),
                        "show ip interface": _text("operational", "r3__show_ip_interface.txt")}
        self.sent = []
        # Open unless a test holds the answer back: a test of the card's RUNNING state holds it
        # until it has read the started card (C613: answering at once, the job sometimes
        # finished before the card was drawn, and the card drew the answer instead).
        self.release = threading.Event()
        self.release.set()

    def __call__(self, dev, fn):
        return fn(self)

    def answer(self, command):
        self.sent.append(command)
        assert self.release.wait(30), "the test never released the device's answer"
        return self.answers.get(command, f"% no capture for {command}")


@pytest.fixture
def ask(lab, monkeypatch):  # noqa: F811
    device = Device()
    monkeypatch.setattr("modules.connection.with_temp_connection", device)
    monkeypatch.setattr("modules.commands.run_device_command", lambda conn, c: conn.answer(c))
    lab["device"] = device
    return lab


def _quiet(lab):  # noqa: F811
    """What drawing Ask must leave as it was: every command the device was sent (the fake's
    `sent`) and test_device_capture_v2's `_left` (the repository's head, the reads started):
    only Run sends."""
    from tests.test_device_capture_v2 import _left
    return list(lab["device"].sent), _left(lab)


def _get(lab, url):  # noqa: F811
    r = lab["client"].get(url)
    return r, html_mod.unescape(r.get_data(as_text=True))


def _run(lab, command, hold=False):  # noqa: F811
    """Run as the card does (htmx), wait for the job, and read the card as its announcement
    makes the page read it. *hold*: the device answers only after the started card is read,
    so that card is the running one, every time."""
    from modules.nsot import capture_job
    if hold:
        lab["device"].release.clear()
    try:
        r = lab["client"].post("/v2/device/r3/ask", data={"list": "Lab", "command": command},
                               headers={"HX-Request": "true"})
    finally:
        lab["device"].release.set()
    body = r.get_data(as_text=True)
    assert r.status_code == 200, body[:300]
    job = re.search(r"job=([0-9a-f]{32})", body)
    if job:
        assert capture_job.wait(job.group(1), 30)
        return _get(lab, f"/v2/device/r3/ask?job={job.group(1)}&command={command}")[1], body
    return html_mod.unescape(body), body


class TestTheTab:
    def test_it_is_built_and_drawn_under_the_strict_policy(self, ask):
        kept = _quiet(ask)
        r, html = _get(ask, "/v2/device/r3?tab=ask")
        assert _quiet(ask) == kept, "drawing the tab sent, started or committed"
        assert r.status_code == 200 and "'unsafe-inline'" not in r.headers["Content-Security-Policy"]
        assert 'id="ask"' in html and "Ask r3" in html
        assert "show ip interface brief" in html and "None yet." in html
        assert "Nothing here changes r3" in html
        # C588: the box is named as the policy is (Tier 1 holds send log, which writes a line).
        # Premise corrected (Stage 5 step 6, the tier on hover as for Fix kinds): the label
        # says it in words and names the tier on its hover.
        assert '<label class="ask-label" for="ask-command" title="Tier 1 of Mercury\'s ' \
               'command policy: reads and diagnostics, send log included">A read or ' \
               'diagnostic command</label>' in html

    def test_the_tab_is_a_section_with_no_box(self, ask):
        """Stage 5 step 6 (the survey's Ask line: "Unbox the tab body as Overview does"): the
        tab's section is the tab body's own, which the stylesheet draws with no box, as the
        Overview, History, Intent and Neighbours tabs; opening it sends nothing to the device."""
        import re
        _r, html = _get(ask, "/v2/device/r3?tab=ask")
        body = html.split('<div id="tab-body" class="tab-body">', 1)[1]
        assert re.match(r'\s*(<p class="op-reopened">.*?</p>\s*)?<section class="card ask" '
                        r'id="ask"', body, re.S), body[:300]
        css = open("static/css/nmas-v2.css", encoding="utf-8").read()
        rule = re.search(r"#tab-body > #ask\.card\.ask \{([^}]*)\}", css)
        assert rule and "background: none" in rule.group(1) and "border: 0" in rule.group(1)
        assert ask["device"].sent == [], "opening the tab sent nothing"

    def test_a_picked_command_is_filled_and_checked(self, ask):
        kept = _quiet(ask)
        _r, html = _get(ask, "/v2/device/r3/ask?command=show ip route")
        assert _quiet(ask) == kept, "filling the command sent, started or committed"
        assert 'value="show ip route"' in html and "read-only" in html
        attrs, words = _run_button(html)
        assert attrs.get("type") == "submit" and "disabled" not in attrs, attrs
        assert words.startswith("Run"), words


class TestCheckedAsTyped:
    @pytest.mark.parametrize("command, words", [
        ("reload", "Refused:"), ("write erase", "Refused:"),
        ("show running-config | redirect flash:x", "redirect"),
    ])
    def test_a_write_says_why_and_run_stays_off(self, ask, command, words):
        _r, html = _get(ask, f"/v2/device/r3/ask/check?command={command}")
        assert words in html and ("Nothing will be sent" in html or "Nothing was sent" in html)
        assert "disabled" in _run_button(html)[0], html
        assert ask["device"].sent == []

    def test_a_heavy_read_says_what_it_costs(self, ask):
        _r, html = _get(ask, "/v2/device/r3/ask/check?command=sh tech")
        assert "runs for minutes and loads the device's CPU" in html
        assert "disabled" not in _run_button(html)[0]
        # Its cost is said before anything runs: the check sends nothing.
        assert ask["device"].sent == []

    def test_a_read_says_read_only(self, ask):
        _r, html = _get(ask, "/v2/device/r3/ask/check?command=show ip route")
        assert "read-only" in html and "disabled" not in _run_button(html)[0]
        assert ask["device"].sent == [], "the check judged the text and sent nothing"


def _run_button(html: str) -> tuple:
    """Ask's Run button, parsed: ``(attributes, its idle words)``. Its attributes are read as
    attributes, never by substring: `hx-disabled-elt` holds the word "disabled" (C1101)."""
    from html.parser import HTMLParser

    class Find(HTMLParser):
        attrs, words, inside = None, "", False

        def handle_starttag(self, tag, attrs):
            d = dict(attrs)
            if tag == "button" and d.get("data-op") == "show-commands" and self.attrs is None:
                self.attrs, self.inside = d, True

        def handle_endtag(self, tag):
            if tag == "button":
                self.inside = False

        def handle_data(self, data):
            if self.inside and not self.words.strip():
                self.words += data

    f = Find()
    f.feed(html)
    assert f.attrs is not None, "no Run button drawn"
    return f.attrs, f.words.strip()


class TestRun:
    def test_the_answer_in_place_masked_and_recorded(self, ask):
        html, started = _run(ask, "show running-config", hold=True)
        assert 'hx-trigger="nmas:reads from:body"' in started and 'aria-busy="true"' in started
        assert "username admin privilege 15" in html                 # the answer, in place
        assert "password 0 admin" not in html and "community public" not in html   # masked
        assert ask["device"].sent == ["show running-config"]
        assert "Recent reads on r3 (1)" in html
        # C4555: the answer's time says, on hover, what it measures.
        assert re.search(r'<div class="ask-meta"><span title="[^"]*, [0-9.]+ s: the command\'s '
                         r'own time on a session already open, sign-in not counted">', html), \
            html[html.find("ask-meta"):][:400]

    def test_a_write_is_refused_in_place_and_nothing_is_sent(self, ask):
        html, _ = _run(ask, "reload")
        assert "Not run:" in html and "Nothing was sent to r3" in html
        assert ask["device"].sent == []
        from modules.nsot import reads
        (r,) = reads.runs("Lab")["runs"]
        assert r["state"] == "refused" and r["commands"] == ["reload"]

    def test_compare_with_the_last_answer(self, ask):
        _run(ask, "show ip interface")
        old = ask["device"].answers["show ip interface"]
        ask["device"].answers["show ip interface"] = old.replace(
            "GigabitEthernet1 is up, line protocol is up",
            "GigabitEthernet1 is administratively down, line protocol is down", 1)
        html, _ = _run(ask, "show ip interface")
        assert "Compare with the last answer" in html
        from modules.nsot import reads
        newest = reads.runs("Lab")["runs"][0]["id"]
        _r, cmp = _get(ask, f"/v2/device/r3/ask?run={newest}&compare=show ip interface")
        assert "- GigabitEthernet1 is up, line protocol is up" in cmp
        assert "+ GigabitEthernet1 is administratively down, line protocol is down" in cmp

    def test_an_earlier_devices_runs_are_neither_listed_nor_compared(self, ask, monkeypatch):
        """C1476's member (8): the Ask tab listed every run by the device's name and offered
        the newest earlier answer for comparison, so a new device of a retired name was
        offered the retired one's runs. A run started at or before the name's cut
        (`retire.name_cuts`) is an earlier device's: not listed, never compared; the record
        keeps it."""
        from modules import reads_page
        from modules.nsot import reads, retire
        _run(ask, "show ip interface")
        (first,) = reads.runs("Lab")["runs"]
        assert [r["id"] for r in reads_page.recent("Lab", "r3")["rows"]] == [first["id"]], \
            "the control: before the cut, the run is listed"
        monkeypatch.setattr(retire, "name_cuts", lambda l: {"r3": {
            "name": "r3", "at": "", "epoch": first["started_at"], "why": "retired"}}
            if l == "Lab" else {})
        assert reads_page.recent("Lab", "r3")["rows"] == []
        html, _ = _run(ask, "show ip interface")
        assert "Compare with the last answer" not in html
        assert len(reads.runs("Lab")["runs"]) == 2, "the record keeps the earlier run"

    def test_a_device_another_operation_holds_is_read_beside_it(self, ask):
        """C3832 (the operator, 2026-11-16: "A device hold blocks operations that change the
        device, never read-only show commands"): a person's read of a device a deploy holds
        is answered beside it, and the hold stays the deploy's."""
        from modules.nsot import device_ops
        with device_ops.hold("Lab", "r3", "deploy", "other@example.invalid"):
            html, _ = _run(ask, "show ip interface")
            still = device_ops.holder("Lab", "r3")
        assert "Not read:" not in html and ask["device"].sent == ["show ip interface"], html
        assert still and still["operation"] == "deploy", "the hold stays the deploy's"

    def test_without_script_the_post_opens_the_page_at_its_card(self, ask):
        r = ask["client"].post("/v2/device/r3/ask", data={"list": "Lab",
                                                          "command": "show ip interface"})
        assert r.status_code == 302 and "tab=ask" in r.headers["Location"]
        from modules.nsot import capture_job
        job = re.search(r"job=([0-9a-f]{32})", r.headers["Location"]).group(1)
        assert capture_job.wait(job, 30)          # its record is written inside this test's store

    def test_an_unknown_job_says_so(self, ask):
        kept = _quiet(ask)
        _r, html = _get(ask, "/v2/device/r3/ask?job=" + "0" * 32)
        assert "This server has no record of that run" in html
        assert _quiet(ask) == kept, "reading an unknown run sent, started or committed"
