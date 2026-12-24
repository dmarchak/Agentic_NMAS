"""K11 (the operator, 2026-10-18: "a network with no profile still gets monitoring"): a network
that inherits from Default (P.8's mode) and has no monitoring profile of its own takes
Default's, as a setting would.

- its own profile wins; an inheriting network with none takes Default's, named as Default's;
  a standalone network with none has none; Default with none has none; a broken profile
  raises, never read as none;
- the render (`profile.effective_for`) and onboarding's profile step (`profile_apply`) take
  the inherited profile, so the lines a ZTP device receives at Verify are the lines its intent
  renders;
- the Monitoring › Profile page says the profile is inherited, and from where.
"""

import pathlib
import re

import pytest

from modules import list_settings as L
from modules.nsot import profile as P

DEFAULT_DOC = {"sections": {"syslog": {"applies": {}, "data": {"logging_hosts": ["192.0.2.5"]}}}}
OWN_DOC = {"sections": {"ntp": {"applies": {}, "data": {"ntp_servers": ["192.0.2.6"]}}}}


class _Ref:
    def __init__(self, name):
        self.name, self.repo_dir = name, f"/repos/{name}"


@pytest.fixture
def world(monkeypatch):
    """Committed profiles by repository, and each network's settings mode."""
    docs = {"/repos/Default": DEFAULT_DOC}
    modes = {"Lab9": L.INHERIT, "Alone": L.STANDALONE, "Own": L.INHERIT}

    def read_committed(repo):
        got = docs.get(repo)
        if got == "broken":
            raise P.ProfileRefused("profiles/monitoring.yml at HEAD is not a profile")
        return got

    monkeypatch.setattr(P, "read_committed", read_committed)
    monkeypatch.setattr(L, "mode", lambda name: modes[name])
    monkeypatch.setattr("modules.nsot.listref.resolve", lambda name: _Ref(name))
    return docs


class TestWhichProfileANetworkTakes:
    def test_an_inheriting_network_with_none_takes_default_s(self, world):
        assert P.read_for("Lab9", "/repos/Lab9") == {"doc": DEFAULT_DOC, "from": "Default"}

    def test_its_own_profile_wins(self, world):
        world["/repos/Own"] = OWN_DOC
        assert P.read_for("Own", "/repos/Own") == {"doc": OWN_DOC, "from": "Own"}

    def test_a_standalone_network_with_none_has_none(self, world):
        assert P.read_for("Alone", "/repos/Alone") == {"doc": None, "from": ""}

    def test_default_with_none_has_none(self, world):
        world.pop("/repos/Default")
        assert P.read_for("Default", "/repos/Default") == {"doc": None, "from": ""}
        assert P.read_for("Lab9", "/repos/Lab9") == {"doc": None, "from": ""}

    def test_a_broken_default_profile_raises_never_none(self, world):
        world["/repos/Default"] = "broken"
        with pytest.raises(P.ProfileRefused):
            P.read_for("Lab9", "/repos/Lab9")


class TestTheRenderAndOnboardingTakeIt:
    def test_effective_for_renders_default_s_sections(self, world, monkeypatch):
        monkeypatch.setattr(P, "role_of", lambda ln, host: "router")
        got = P.effective_for("/repos/Lab9", "Lab9", "tw-ztp-a", {"hostname": "tw-ztp-a"},
                              "cisco_iosxe")
        assert got.get("logging_hosts") == ["192.0.2.5"], got

    def test_a_standalone_network_renders_its_intent_unchanged(self, world, monkeypatch):
        monkeypatch.setattr(P, "role_of", lambda ln, host: "router")
        intent = {"hostname": "a1"}
        assert P.effective_for("/repos/Alone", "Alone", "a1", intent, "cisco_iosxe") == intent

    def test_onboarding_s_profile_step_reads_the_inherited_profile(self, world, monkeypatch):
        """`profile_apply.for_capture` (Verify's preview, phase 2's profile step) asks
        `read_for`, so its 'no profile' answer comes only when nothing is inherited either."""
        from modules.nsot import profile_apply
        asked = []
        monkeypatch.setattr(P, "read_for",
                            lambda ln, repo: asked.append(ln) or {"doc": None, "from": ""})
        got = profile_apply.for_capture("Lab9", "tw-ztp-a", "cisco_iosxe", "router",
                                        "hostname tw-ztp-a\n", repo="/repos/Lab9")
        assert asked == ["Lab9"] and not got["applies"]
        assert "inherits none from Default" in got["why"]


#: Profile's counts as the coverage reader holds them before its first read (C4554): where the
#: profile comes from is read from the repository either way.
_NOTHING_HELD = {"profile": {}, "devices": [], "held": {"at": "", "error": "not read yet",
                                                        "reading": True}}


class TestTheProfilePageSaysWhereItComesFrom:
    def test_an_inherited_profile_is_named_as_default_s(self, world, monkeypatch):
        from modules import monitoring_coverage, monitoring_profile_page as MP
        monkeypatch.setattr(monitoring_coverage, "held", lambda name, **kw: _NOTHING_HELD)
        got = MP.sections(_Ref("Lab9"))
        assert got["committed"] and got["inherited_from"] == "Default"

    def test_its_own_profile_names_no_inheritance(self, world, monkeypatch):
        from modules import monitoring_coverage, monitoring_profile_page as MP
        monkeypatch.setattr(monitoring_coverage, "held", lambda name, **kw: _NOTHING_HELD)
        world["/repos/Own"] = OWN_DOC
        got = MP.sections(_Ref("Own"))
        assert got["committed"] and got["inherited_from"] == ""

    def test_the_template_draws_it(self):
        from app import app
        with app.test_request_context("/v2/monitoring/profile"):
            from flask import render_template
            html = render_template("v2/_profile_table.html", p={
                "list": "Lab9", "ok": True, "error": "", "committed": True, "rows": [],
                "not_rendered": 0, "inherited_from": "Default", "commit": "", "committed_at": ""})
        assert "Lab9 has no profile of its own, so its devices take Default's" in html


class TestItsCommitIsDefaultS:
    """C1362: Coverage and a device's Overview logged the profile's commit in the network's own
    repository, which holds none, so an inheriting network's Coverage read "commit , " and its
    devices' Overview drew no Inherits line. Real repositories here, each a git repository; the
    profile committed in Default's alone."""

    @pytest.fixture
    def repos(self, tmp_path, monkeypatch):
        import subprocess

        def commit(repo, doc):
            (repo / "profiles").mkdir(parents=True, exist_ok=True)
            (repo / P.PROFILE_REL).write_text(P.dump({"version": 1, **doc}))
            git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
            subprocess.run(git + ["add", "-A"], check=True, capture_output=True)
            subprocess.run(git + ["commit", "-qm", "profile"], check=True, capture_output=True)
            return subprocess.run(git + ["log", "-1", "--format=%h"], check=True,
                                  capture_output=True, text=True).stdout.strip()

        made = {}
        for name in ("Default", "Lab9", "Own"):
            repo = tmp_path / name
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            made[name] = repo
        shas = {"Default": commit(made["Default"], DEFAULT_DOC)}
        subprocess.run(["git", "-C", str(made["Lab9"]), "-c", "user.name=t", "-c",
                        "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m",
                        "an empty network"], check=True)
        shas["Own"] = commit(made["Own"], OWN_DOC)

        class Ref:
            def __init__(self, name):
                self.name, self.repo_dir = name, str(made[name])
                self.csv_path = str(made[name] / "devices.csv")

        monkeypatch.setattr(L, "mode", lambda name: L.INHERIT)
        monkeypatch.setattr("modules.nsot.listref.resolve", lambda name: Ref(name))
        return Ref, shas

    def test_coverage_logs_it_in_default_s_repository_and_names_default(self, repos):
        from modules import monitoring_coverage as M
        Ref, shas = repos
        got = M.fleet(Ref("Lab9"), devices=[], get=lambda k, d=None: d)["profile"]
        assert got.get("commit") == shas["Default"] and got["committed_at"], got
        assert got["inherited_from"] == "Default"

    def test_coverage_of_a_network_with_its_own_names_no_inheritance(self, repos):
        from modules import monitoring_coverage as M
        Ref, shas = repos
        got = M.fleet(Ref("Own"), devices=[], get=lambda k, d=None: d)["profile"]
        assert got["commit"] == shas["Own"] and got["inherited_from"] == "", got

    def test_the_overview_s_records_log_it_in_default_s_and_name_default(self, repos):
        from modules import device_page
        Ref, shas = repos
        got = device_page.records(Ref("Lab9"), {"hostname": "tw-ztp-a"})["profile"]
        assert got["sha"] == shas["Default"] and got["from"] == "Default", got
        own = device_page.records(Ref("Own"), {"hostname": "tw-ztp-a"})["profile"]
        assert own["sha"] == shas["Own"] and own["from"] == "", own

    @pytest.mark.parametrize("inherited,said", [
        ("Default", "Default's monitoring profile, which Lab9 inherits, supplies what r6 lacks"),
        ("", "The network's monitoring profile supplies what r6 lacks")],
        ids=["inherited", "own"])
    def test_monitored_by_says_whose_profile_its_apply_takes(self, inherited, said):
        """The device's Monitored by card (routes/device_v2.py renders it with the held grid's
        profile as ``mb.profile``): its Apply sentence names whose profile it applies."""
        from flask import render_template

        from app import app
        mb = {"list": "Lab9", "profile": {}, "inherited_from": inherited, "columns": [],
              "row": {"supplies": True, "selectable": True, "gaps": ["syslog"], "cells": {}},
              "held": {"at": "2026-12-17T04:00:00Z", "error": ""}}
        with app.test_request_context("/v2/device/r6/monitored-by"):
            html = render_template("v2/_monitored_by.html", device={"hostname": "r6"}, mb=mb)
        assert said in re.sub(r"\s+", " ", html), html

    @pytest.mark.parametrize("name,said", [
        ("Lab9", "The monitoring profile, Default's, which Lab9 inherits: commit <code>{sha}"),
        ("Own", "The monitoring profile: commit <code>{sha}")], ids=["inherited", "own"])
    def test_coverage_draws_whose_it_is_and_its_commit(self, repos, name, said):
        """Coverage's own template (routes/v2.py renders it with `fleet`'s answer alone)."""
        from flask import render_template

        from app import app
        from modules import monitoring_coverage as M
        Ref, shas = repos
        c = M.fleet(Ref(name), devices=[], get=lambda k, d=None: d)
        with app.test_request_context("/v2/monitoring/coverage"):
            html = render_template("v2/_coverage.html", c=c)
        line = re.search(r'<p class="muted cov-profile">.*?</p>', html, re.S).group(0)
        assert said.format(sha=shas.get(name, shas["Default"])) in line, line

STATES = ("ok", "gap", "gap_open", "excluded", "unused", "not_applicable", "unknown",
          "not_reporting", "declined", "not_rendered", "not_monitored", "not_read", "unjudged")


def test_every_cell_state_the_coverage_reader_writes_draws_an_icon():
    """C870: a Monitored by cell whose state the card's ICON map lacked (not reporting,
    declined, not rendered) drew an empty icon beside its words. Every state
    modules/monitoring_coverage.py writes is drawn with a mark, and one it adds later
    draws the info mark rather than nothing."""
    from flask import render_template

    from app import app
    src = (pathlib.Path(__file__).resolve().parent.parent / "modules" / "monitoring_coverage.py").read_text()
    written = set(re.findall(r'"state": "([a-z_]+)"', src))
    assert len(written) >= 10 and written <= set(STATES), written - set(STATES)
    states = STATES + ("a_state_added_later",)
    mb = {"list": "Lab9", "profile": {}, "inherited_from": "",
          "columns": [{"key": s, "words": s, "connector": ""} for s in states],
          "row": {"supplies": False, "selectable": False, "gaps": [],
                  "cells": {s: {"state": s, "words": "w"} for s in states}},
          "held": {"at": "2026-12-17T04:00:00Z", "error": ""}}
    with app.test_request_context("/v2/device/r6/monitored-by"):
        html = render_template("v2/_monitored_by.html", device={"hostname": "r6"}, mb=mb)
    for s in states:
        li = re.search(r'<li class="cov cov-%s">(.*?)</li>' % s, html, re.S)
        assert li, s
        drawn = re.search(r"<svg[^>]*>(.*?)</svg>", li.group(1), re.S)
        assert drawn and re.search(r"<(path|circle|rect|line|polyline)\b", drawn.group(1)), (s, li.group(1))
