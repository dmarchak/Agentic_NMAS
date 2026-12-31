"""C603 (the operator's Coverage walk, 2026-10-09: "s1 is marked as missing its IP SLA lines but
could not be selected"): a device whose IP SLA is not in its intent is drawn under the grid
with why in sight, and what can be done there: Add to intent… where the profile's policy
suggests a probe for it, Decline… always, never Add to intent… where the policy suggests none
(C718's board A, the operator's three states: missing, not in intent, not applicable or
declined). The suggestions are `ip_sla_policy.plan`'s (its reasons tested in
tests/test_ip_sla_policy.py); this holds what Coverage does with them. The device the policy
suggests nothing for is test_decline's lab device (r2's real config, its probes taken out of
intent), so its row's Decline… is pressed for real.

- **The rows:** `monitoring_coverage.not_covered` keeps each device's suggestion or the plan's
  reason it suggests none, and the plan's refusal for every device when it refuses.
- **The page:** the row's reason is in sight, not only on a hover; Add to intent… only where a
  probe is suggested; Decline… on every row, and the row's own Decline…, with a reason and
  confirmed, records the decline in that device's intent.
"""
import html as html_mod
import re

import pytest

from tests.conftest import TEST_PERSON
from tests.test_decline import HOST, LIST, WHY, _confirm_form
from tests.test_decline import lab  # noqa: F401

NO_DEFAULT = ("no static default route in its committed intent's global table (its default is "
              "learned, or it has none), so the gateway policy names no target")


@pytest.fixture
def planned(monkeypatch):
    """`ip_sla_policy.plan` answering as it does for two devices under the gateway policy:
    edge1 with a static default (a suggestion), HOST with none (skipped, the policy's
    reason)."""
    from modules.nsot import ip_sla_policy

    def plan(ref, hosts):
        return {"suggestions": [{"on": "edge1", "why": "edge1's default gateway, 192.0.2.1"}],
                "skipped": [{"device": HOST, "why": NO_DEFAULT}]}
    monkeypatch.setattr(ip_sla_policy, "plan", plan)


def test_each_row_keeps_its_suggestion_or_the_plans_reason(planned):
    from modules import monitoring_coverage as MC
    rows = MC.not_covered(None, {"ip_sla_missing": ["edge1", HOST, "core9"]})
    assert rows == [
        {"host": "edge1", "section": "ip_sla", "why": "edge1's default gateway, 192.0.2.1",
         "suggested": True},
        {"host": HOST, "section": "ip_sla", "why": NO_DEFAULT, "suggested": False},
        {"host": "core9", "section": "ip_sla", "why": "the policy suggests no probe for it",
         "suggested": False}]


def test_a_refused_plan_is_every_rows_reason(monkeypatch):
    from modules import monitoring_coverage as MC
    from modules.nsot import ip_sla_policy

    def plan(ref, hosts):
        raise ip_sla_policy.Refused("the profile has no IP SLA policy yet: choose one first")
    monkeypatch.setattr(ip_sla_policy, "plan", plan)
    rows = MC.not_covered(None, {"ip_sla_missing": [HOST]})
    assert rows == [{"host": HOST, "section": "ip_sla", "suggested": False,
                     "why": "the profile has no IP SLA policy yet: choose one first"}]
    assert MC.not_covered(None, {"ip_sla_missing": []}) == []


def test_the_row_says_why_in_sight_and_its_decline_is_recorded(lab, planned,  # noqa: F811
                                                                 monkeypatch):
    import routes.v2 as v2
    from modules import monitoring_coverage as MC
    from modules.nsot import decline, hostvars, listref, profile

    ref = listref.resolve(LIST)
    c = MC.fleet(ref, devices=[(ref, dict(lab["device"]))],
                 report=(None, "", "no reporting reader in this test"))
    c["not_covered"] = MC.not_covered(ref, {"ip_sla_missing": ["edge1", HOST]})
    monkeypatch.setattr(v2, "_coverage", lambda: c)
    client = lab["client"]
    html = client.get(f"/v2/monitoring/coverage?list={LIST}").get_data(as_text=True)
    table = html[html.index('id="cov-decline"'):]
    table = table[:table.index("</table>")]
    rows = dict(re.findall(r'<tr data-device="([^"]+)">(.*?)</tr>', table, re.S))
    assert set(rows) == {"edge1", HOST}, rows.keys()
    # HOST: the policy's reason drawn on the row (not a title), Decline…, no Add to intent….
    row = rows[HOST]
    seen = html_mod.unescape(re.sub(r'title="[^"]*"', "", row))
    assert "Not in intent" in row and NO_DEFAULT in seen and f"{HOST}'s intent has none" in seen
    assert "Decline…" in row and "Add to intent…" not in row
    # edge1: its suggestion in sight, and both actions.
    assert "192.0.2.1" in rows["edge1"] and "Add to intent…" in rows["edge1"] \
        and "Decline…" in rows["edge1"]
    # The row's own Decline… opens its device's card; given a reason and confirmed, the
    # decline is in that device's committed intent, by the person, with the reason.
    url = html_mod.unescape(re.search(r'data-op="decline-section" hx-get="([^"]+)"', row).group(1))
    card = client.get(url + "&reason=" + WHY.replace(" ", "+").replace(";", "%3B")
                      .replace("'", "%27")).get_data(as_text=True)
    assert f"Decline IP SLA on {HOST}" in card
    r = client.post("/v2/monitoring/decline/confirm", data=_confirm_form(card))
    assert r.status_code == 200 and f"IP SLA declined on {HOST}" in r.get_data(as_text=True)
    doc = hostvars.read_committed(lab["repo"], HOST)
    assert profile.excluded(doc) == {"ip_sla": WHY}
    assert decline.declines(doc)["ip_sla"]["by"] == TEST_PERSON
