"""C566, board B (signed off 2026-10-07): Templates › Bring in the shipped version, end to end.

The operator's walk of P1 found the network's `_common.j2` an older shipped version, unedited,
that renders none of the profile's management section (C565). On v2 the row says "behind", its
Bring in the shipped version… previews the diff and what each bound device's render gains, and
the confirm commits the shipped file as the person, bound to both files, revoking the approvals
over it. Then the device's plan sends the section's two lines.

On test_profile_apply's lab (r2's real golden and intent), with the management section
proposed as on the host and `_common.j2` committed as the shipped version from before P1.
"""

import html as html_mod
import os
import re

import pytest

from tests.test_profile_apply import lab  # noqa: F401 (the fixture)
from tests.test_profile_reaches_the_program import (BEFORE_P1, LINES, _plan,
                                                   _propose_management, _stale_common)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _commit_stale(lab):  # noqa: F811
    from modules.nsot import repo as R
    _stale_common(lab)
    assert R.save_templates("Lab", ["_common.j2", "cisco_ios/base.j2", "cisco_iosxe/base.j2"],
                            actor="t", message="the host's copy")["ok"]


@pytest.fixture
def stale(lab, monkeypatch):  # noqa: F811
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    _propose_management(lab)
    _commit_stale(lab)
    return lab


def _left(lab):  # noqa: F811
    """The network's repository head and status (`repo.git`): the preview and the Templates
    page bring nothing in and commit nothing; only the confirm does."""
    from modules.nsot import repo as R
    return (R.git(lab["repo"], "rev-parse", "HEAD")[1],
            R.git(lab["repo"], "status", "--porcelain")[1])


def _hidden(html, name):
    m = re.search(rf'name="{name}" value="([^"]*)"', html)
    return m.group(1) if m else None


class TestTheRow:
    def test_the_shared_file_is_a_row_and_says_behind(self, stale):
        from modules.nsot import approve_op
        lib = approve_op.library("Lab")
        row = next(r for r in lib["rows"] if r["path"] == "_common.j2")
        assert row["kind"] == "shared" and row["shipped"]["state"] == "stale"
        assert sorted(row["importers"]) == ["cisco_ios/base.j2", "cisco_iosxe/base.j2"]
        assert lib["behind"] == 1
        kept = _left(stale)
        html = stale["client"].get("/v2/templates?list=Lab").get_data(as_text=True)
        assert _left(stale) == kept, "drawing the row brings in nothing"
        assert "1 behind the shipped version" in html
        assert 'href="/v2/templates?list=Lab&amp;bring=_common.j2"' in html
        assert "no approval of its own: imported by 2 templates" in html


class TestThePreview:
    def test_the_deep_link_previews_once_the_page_has_drawn(self, stale, monkeypatch):
        """C3166: Bring in…'s preview renders every bound device, so the Templates page opened
        with `?bring=` previews nothing: it draws the card's starting slot, whose own request
        (once the page has drawn) previews once and draws the diff."""
        from modules.nsot import template_bring
        from tests import starting_slot

        previews = []
        real = template_bring.preview

        def counted(*a, **k):
            previews.append(a)
            return real(*a, **k)
        monkeypatch.setattr(template_bring, "preview", counted)
        html = stale["client"].get("/v2/templates?list=Lab&bring=_common.j2").get_data(
            as_text=True)
        assert previews == [] and "Comparing the shipped file" in html
        r, card = starting_slot.follow(stale["client"], html, "tpl-card")
        assert r.status_code == 200 and previews == [("Lab", "_common.j2")], previews
        assert "Bring in the shipped" in card and "source_interfaces" in html_mod.unescape(card)

    def test_it_shows_the_diff_and_what_r2_gains(self, stale):
        kept = _left(stale)
        html = html_mod.unescape(stale["client"].get(
            "/v2/templates/bring?list=Lab&path=_common.j2").get_data(as_text=True))
        assert _left(stale) == kept, "the preview brings in and commits nothing"
        assert "Bring in the shipped" in html and "source_interfaces" in html
        assert re.search(r"r2</a>: gains 2, loses 0", html), html[html.find("On the devices"):][:600]
        for line in LINES:
            assert f"+ {line}" in html
        assert _hidden(html, "copy_blob") and _hidden(html, "shipped_blob")

    def test_a_current_copy_is_not_offered(self, lab, monkeypatch):  # noqa: F811
        monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
        kept = _left(lab)
        html = lab["client"].get("/v2/templates/bring?list=Lab&path=_common.j2").get_data(
            as_text=True)
        assert _left(lab) == kept, "a current copy is left as it is"
        assert "is already the shipped version: nothing to bring in" in html
        assert 'name="copy_blob"' not in html

    def test_an_edited_copy_is_not_offered(self, stale):
        from modules.nsot import repo as R
        shipped = _hidden(stale["client"].get("/v2/templates/bring?list=Lab&path=_common.j2")
                          .get_data(as_text=True), "shipped_blob")
        path = os.path.join(stale["repo"], "templates", "_common.j2")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("{#- a local note -#}\n")
        assert R.save_templates("Lab", ["_common.j2"], actor="t", message="edit")["ok"]
        html = html_mod.unescape(stale["client"].get(
            "/v2/templates/bring?list=Lab&path=_common.j2").get_data(as_text=True))
        assert "a merge a person makes" in html and 'name="copy_blob"' not in html
        # Brought in anyway, bound to the edited copy as it is now: refused, and the local
        # edit is kept (no commit).
        head = R.git(stale["repo"], "rev-parse", "HEAD")[1]
        edited = R.git(stale["repo"], "rev-parse", "HEAD:templates/_common.j2")[1]
        r = stale["client"].post("/v2/templates/bring", data={
            "list": "Lab", "path": "_common.j2", "copy_blob": edited, "shipped_blob": shipped})
        assert r.status_code == 409, (r.status_code, r.get_data(as_text=True)[:400])
        assert R.git(stale["repo"], "rev-parse", "HEAD")[1] == head
        with open(path, encoding="utf-8") as fh:
            assert fh.read().endswith("{#- a local note -#}\n"), "the local edit was overwritten"


class TestTheConfirm:
    def _confirm(self, stale, **over):
        card = stale["client"].get("/v2/templates/bring?list=Lab&path=_common.j2").get_data(
            as_text=True)
        data = {"list": "Lab", "path": "_common.j2", "copy_blob": _hidden(card, "copy_blob"),
                "shipped_blob": _hidden(card, "shipped_blob")}
        data.update(over)
        return stale["client"].post("/v2/templates/bring", data=data)

    def test_it_commits_the_shipped_file_and_then_r2_is_sent_the_lines(self, stale):
        from modules.nsot import templates_repo
        _body, d = _plan(stale)
        assert d["unrendered"][0]["section"] == "management"
        r = self._confirm(stale)
        html = r.get_data(as_text=True)
        assert r.status_code == 200, html
        assert "is the shipped version" in html
        # C938: the link names which Coverage it opens (Templates has a Coverage tab too).
        assert ('<a href="/v2/monitoring/coverage?list=') in html and \
            "Open Monitoring › Coverage</a>" in html, html
        shipped = open(os.path.join(templates_repo.BUILTIN_ROOT, "_common.j2"),
                       encoding="utf-8").read()
        copy = open(os.path.join(stale["repo"], "templates", "_common.j2"),
                    encoding="utf-8").read()
        assert copy == shipped
        import subprocess
        log = subprocess.run(["git", "-C", stale["repo"], "log", "-1", "--format=%s"],
                             capture_output=True, text=True).stdout
        assert log.startswith("template: ") and "_common.j2" in log
        _body, d = _plan(stale)
        assert "unrendered" not in d
        assert LINES <= {c.strip() for c in d["commands"]}

    def test_a_moved_copy_refuses_and_writes_nothing(self, stale):
        before = open(os.path.join(stale["repo"], "templates", "_common.j2"),
                      encoding="utf-8").read()
        r = self._confirm(stale, copy_blob="0" * 40)
        html = html_mod.unescape(r.get_data(as_text=True))
        assert r.status_code == 409
        assert "Not brought in: the preview was of the network's copy 0000000000" in html
        assert open(os.path.join(stale["repo"], "templates", "_common.j2"),
                    encoding="utf-8").read() == before

    def test_the_history_before_p1_is_the_stale_copy(self):
        """The fixture's premise: the shipped file before P1 lacks the lines (C565)."""
        assert BEFORE_P1


class TestNeedsAttention:
    """Board C's row: while a template is behind and drops a profile section, Needs attention
    names it, with Bring in the shipped version; it clears once the file is brought in."""

    def test_the_row_names_the_template_and_the_section(self, stale):
        from modules import attention
        from modules.nsot import listref
        got = attention.template_behind_source(listref.resolve("Lab"))
        (row,) = got["rows"]
        assert row["id"] == "templates:_common.j2" and row["kind"] == "behind_drops"
        assert row["operands"]["sections"] == ["management"]
        assert row["action"]["open"] == "template_bring" and row["action"]["path"] == "_common.j2"
        assert "older shipped version that does not render it" in row["what"]

    def test_it_clears_once_the_file_is_brought_in(self, stale):
        from modules import attention
        from modules.nsot import listref
        assert TestTheConfirm()._confirm(stale).status_code == 200
        assert attention.template_behind_source(listref.resolve("Lab"))["rows"] == []

    def test_a_current_template_raises_no_row(self, lab, monkeypatch):  # noqa: F811
        from modules import attention
        from modules.nsot import listref
        _propose_management(lab)
        assert attention.template_behind_source(listref.resolve("Lab"))["rows"] == []


class TestARoundTripItBlocks:
    """C3478: a stale shipped file that drops no profile section can still stop a bound
    device's round trip, which the shipped version passes: Needs attention names it, with Bring
    in the shipped version, and it clears once the file is brought in. On the stale fixture r2's
    real round trip passes on the older file (its golden holds none of P1's lines, measured
    2026-11-25), so the round trip stands in, keyed on where it renders from: it fails on the
    network's library and passes on the copy holding the shipped file."""

    @staticmethod
    def _round_trip(monkeypatch, seen):
        from modules.nsot import approval

        def validate(repo, template, devices, template_root=""):
            seen.append((template, [d["device"] for d in devices], bool(template_root)))
            ok = bool(template_root)
            return {"ok": ok, "template": template, "results": [
                {"device": devices[0]["device"], "ok": ok, "missing": 0 if ok else 2}]}
        monkeypatch.setattr(approval, "validate_template", validate)

    def test_the_row_names_the_template_the_device_and_the_way_out(self, lab, monkeypatch):  # noqa: F811
        from modules import attention
        from modules.nsot import listref
        monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
        _commit_stale(lab)                    # no profile section proposed: nothing dropped
        seen = []
        self._round_trip(monkeypatch, seen)
        got = attention.template_behind_source(listref.resolve("Lab"))
        assert seen == [("cisco_iosxe/base.j2", ["r2"], False),
                        ("cisco_iosxe/base.j2", ["r2"], True)], "one device, both libraries"
        assert [(r["id"], r["kind"]) for r in got["rows"]] == [
            ("templates:_common.j2", "behind_blocks")], got
        row = got["rows"][0]
        assert row["operands"]["device"] == "r2" and row["action"]["open"] == "template_bring"
        assert "the shipped version passes it" in row["what"], row["what"]
        assert "2 line(s) not reproduced" in row["what"], row["what"]

    def test_a_round_trip_that_fails_on_both_raises_no_row(self, lab, monkeypatch):  # noqa: F811
        from modules import attention
        from modules.nsot import approval, listref
        monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
        _commit_stale(lab)
        monkeypatch.setattr(approval, "validate_template", lambda repo, t, d, template_root="": {
            "ok": False, "results": [{"device": d[0]["device"], "ok": False, "missing": 1}]})
        assert attention.template_behind_source(listref.resolve("Lab"))["rows"] == []

    def test_it_clears_once_the_file_is_brought_in(self, lab, monkeypatch):  # noqa: F811
        from modules import attention
        from modules.nsot import listref, template_bring
        monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
        _commit_stale(lab)
        self._round_trip(monkeypatch, [])
        assert attention.template_behind_source(listref.resolve("Lab"))["rows"]
        p = template_bring.preview("Lab", "_common.j2")
        assert template_bring.bring("Lab", "_common.j2", p["copy_blob"], p["shipped_blob"],
                                    "a person")["ok"]
        assert attention.template_behind_source(listref.resolve("Lab"))["rows"] == []
