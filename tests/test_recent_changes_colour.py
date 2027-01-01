"""The UX fork's step 5, slice 5c (C4452, docs/UX_FORK.md; board recent-changes): Home's Recent
changes draws each change's outcome in colour, by one rule (`receipts.level`): green only for a
change that landed as confirmed and verified, never over a partial.
"""

import pytest

from modules.nsot import receipts as R
from tests.test_device_v2 import lab  # noqa: F401 (the fixture, for the drawn read-back)

VERIFIED = {"ran": True, "ok": True}


@pytest.mark.parametrize("row, want", [
    ({"action": "deploy", "outcome": "deployed", "checks": VERIFIED,
      "matches_confirmed": True}, "ok"),
    # Landed, and not all of it shown true.
    ({"action": "deploy", "outcome": "deployed", "checks": {"ran": False}}, "warn"),
    ({"action": "deploy", "outcome": "deployed", "checks": VERIFIED,
      "commit_state": R.PENDING}, "warn"),
    # Not what was confirmed, or verify found a problem.
    ({"action": "deploy", "outcome": "deployed", "checks": VERIFIED,
      "matches_confirmed": False}, "danger"),
    ({"action": "restore", "outcome": "deployed", "checks": {"ran": True, "ok": False}}, "danger"),
    ({"action": "deploy", "outcome": "failed"}, "danger"),
    # A rollback: as it was is amber, not restored is red.
    ({"action": "deploy", "outcome": "failed",
      "rollback": {"performed": True, "state": "restored"}}, "warn"),
    ({"action": "deploy", "outcome": "failed",
      "rollback": {"performed": True, "state": "failed"}}, "danger"),
    # Nothing sent.
    ({"action": "deploy", "outcome": "refused"}, "muted"),
    ({"action": "deploy", "outcome": "skipped_drifted"}, "muted"),
    ({"action": "command_plan", "outcome": "failed", "stage": "pre_apply", "sent": False},
     "muted"),
    # A command plan by its own run's outcome.
    ({"action": "command_plan", "outcome": "deployed",
      "command_plan": {"outcome": "done"}}, "ok"),
    ({"action": "command_plan", "outcome": "failed", "sent": True,
      "command_plan": {"outcome": "rolled_back", "net_zero": {"after_rollback": []}}}, "warn"),
    ({"action": "command_plan", "outcome": "failed", "sent": True,
      "command_plan": {"outcome": "not_net_zero",
                       "net_zero": {"after_rollback": ["ip ospf cost 10"]}}}, "danger"),
    # An outcome the rule does not know is never green.
    ({"action": "deploy", "outcome": "something_new"}, "muted"),
])
def test_each_outcome_s_colour(row, want):
    assert R.level(row) == want


@pytest.mark.parametrize("row, want", [
    ({"action": "deploy", "outcome": "deployed"}, "deployed"),
    ({"action": "deploy", "outcome": "skipped_drifted"}, "skipped drifted"),
    # A rollback by its state: "rolled back" only when it restored the device (C1268).
    ({"action": "deploy", "outcome": "failed",
      "rollback": {"performed": True, "state": "restored"}}, "rolled back"),
    ({"action": "deploy", "outcome": "failed",
      "rollback": {"performed": True, "state": "incomplete"}}, "rollback incomplete"),
    ({"action": "deploy", "outcome": "failed",
      "rollback": {"performed": True, "state": "new_state"}}, "rollback state unknown"),
    ({"action": "deploy", "outcome": "failed", "rollback": {"performed": False}}, "failed"),
    ({"action": "command_plan", "outcome": "failed", "stage": "pre_apply", "sent": False},
     R.SKIPPED_WORDS),
    ({"action": "deploy"}, "outcome not recorded"),
])
def test_each_outcome_s_words(row, want):
    assert R.words(row) == want


def test_the_deploy_card_and_recent_changes_share_one_table_of_rollback_words():
    """The deploy card's headline reads the same table (`device_actions.deploy_job_card`): one
    owner of what a rollback's state is called."""
    import inspect

    from modules import device_actions
    src = inspect.getsource(device_actions.deploy_job_card)
    assert "receipts.ROLLBACK_WORDS" in src and '"Rollback incomplete"' not in src


class TestOnHome:
    """Through the real Recent changes route: each row's label has the colour its receipt's
    row, read back from the store, gets by the rule."""

    ROWS = [
        {"device": "edge1", "outcome": "deployed", "checks": VERIFIED, "matches_confirmed": True},
        {"device": "edge2", "outcome": "failed",
         "rollback": {"performed": True, "state": "restored"}},
        {"device": "edge3", "outcome": "failed", "rollback": {}},
        {"device": "edge4", "outcome": "refused"},
        {"device": "edge5", "outcome": "deployed", "checks": {"ran": False, "why": "not read"}},
    ]

    def test_each_row_is_drawn_in_its_rule_s_colour_with_its_words(self, lab, monkeypatch):  # noqa: F811
        import re

        from tests.test_device_v2 import _get, _text
        rows = [dict(r, id=f"c{i}", action="deploy", batch_id=f"b{i}",
                     at=f"2026-12-03T0{i}:00:00Z", actor="a", program_lines=1,
                     program_hash="x", program=["interface Loopback0"])
                for i, r in enumerate(self.ROWS)]
        assert R.write("Lab", rows)["ok"]
        reads, real = [], R.read

        def counted(list_name, device="", limit=50):
            reads.append(limit)
            return real(list_name, device=device, limit=limit)
        monkeypatch.setattr("modules.nsot.receipts.read", counted)
        _r, part = _get(lab, "/v2/recent?list=Lab")
        # One read of the receipts for every row the fragment draws, never one per row.
        assert len(reads) == 1, reads
        drawn = {m.group(3): (m.group(1), m.group(2)) for m in re.finditer(
            r'<span class="badge badge-(\w+)"[^>]*>([^<]*)</span> <strong>Deploy (\w+)</strong>',
            part)}
        stored = {r["device"]: r for r in R.read("Lab")["rows"]}
        assert set(drawn) == set(stored) == {r["device"] for r in self.ROWS}, _text(part)
        for dev, row in stored.items():
            assert drawn[dev] == (R.level(row), R.words(row)), (dev, drawn[dev])
        assert drawn["edge1"][0] == "ok" and drawn["edge2"] == ("warn", "rolled back")
        assert drawn["edge3"][0] == "danger" and drawn["edge4"][0] == "muted"
        assert drawn["edge5"][0] == "warn", "landed, not verified: never green"
        # C1059 (the operator, W2): the card lists deploys and restores only, and says so,
        # naming where a capture's record is.
        assert ("Deploys and restores, from their receipts. A capture's record is its commit, "
                "in the saved config history.") in part, _text(part)

    def test_c894_a_mode_b_deploy_names_the_lines_it_removed(self, lab):  # noqa: F811
        """C894 (the operator's walk W1): a Mode B deploy read "deployed · 3 lines" like a
        merge. Its row names how many lines it removed, as History's row for the receipt says;
        a merge's row names none."""
        from tests.test_device_v2 import _get, _text
        gone = [{"id": f"u{n}", "chain": ["interface Loopback9"], "line": f" description x{n}"}
                for n in range(2)]
        rows = [dict(id=f"m{i}", device=dev, action="deploy", batch_id=f"mb{i}",
                     at=f"2026-12-03T1{i}:00:00Z", actor="a", outcome="deployed",
                     checks=VERIFIED, matches_confirmed=True, program_lines=3,
                     program_hash="x", program=["interface Loopback9"], removals=rem)
                for i, (dev, rem) in enumerate((("edge6", gone), ("edge7", [])))]
        assert R.write("Lab", rows)["ok"]
        _r, part = _get(lab, "/v2/recent?list=Lab")
        line = {dev: _text(part.split(f"Deploy {dev}</strong>", 1)[1].split("</li>", 1)[0])
                for dev in ("edge6", "edge7")}
        kept = {r["device"]: r for r in R.read("Lab")["rows"]}
        assert "3 lines" in line["edge6"], line
        assert f"{len(kept['edge6']['removals'])} removed" in line["edge6"], (line, kept["edge6"])
        assert "removed" not in line["edge7"] and not kept["edge7"]["removals"], line

    def test_c4738_a_long_reason_is_one_line_and_read_whole_on_hover(self, lab):  # noqa: F811
        """C4738 (the operator's walk, 2027-01-01): change lines long enough to bury what
        happened. A line stays one line, outcome, action and device first; its reason is
        clipped at the end and read whole in the line's title, masked as the line is."""
        import html as H
        import os
        import re

        from tests.test_device_v2 import _get
        why = ("Staged for the operator from the ordered list: the edge3 and edge4 peering /31 "
               "into OSPF and its /64 into OSPFv3, Gi2 passive, previewed on the host, every "
               "step ok")
        rows = [dict(id=f"w{i}", device=dev, action="deploy", batch_id=f"wb{i}",
                     at=f"2026-12-03T1{i}:30:00Z", actor="a", outcome="deployed",
                     checks=VERIFIED, matches_confirmed=True, program_lines=1,
                     program_hash="x", program=["interface Loopback9"], reason=reason)
                for i, (dev, reason) in enumerate((("edge8", why), ("edge9", "")))]
        assert R.write("Lab", rows)["ok"]
        _r, part = _get(lab, "/v2/recent?list=Lab")
        spans = {m.group(2): m.group(1) for m in re.finditer(
            r'<span class="grow"([^>]*)>.*?<strong>Deploy (\w+)</strong>', part)}
        assert H.unescape(spans["edge8"]) == f' title="{why}"', spans
        assert spans["edge9"] == "", spans
        css = open(os.path.join(os.path.dirname(__file__), "..", "static", "css",
                                "nmas-v2.css"), encoding="utf-8").read()
        rule = re.search(r"^\.recent li > \.grow \{([^}]*)\}", css, re.M)
        assert rule and all(p in rule.group(1) for p in (
            "white-space: nowrap", "overflow: hidden", "text-overflow: ellipsis")), rule
