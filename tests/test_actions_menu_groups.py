"""A device's More menu in groups by the question each answers, while a run holds the device
(C3717; board device-more, docs/boards/device-more.html). Through the real app's Actions
fragment on the re-subscribe's lab (tests/test_held_actions.py's world), and a real hold
(`device_ops.hold`). No device, no network. The groups' order and each item's when-to-use
words, More pressed in a real browser: tests/test_v2_layout_in_a_browser.py
(`TestTheMoreMenuIsGrouped`).

- **Held:** the groups stay; each changing item greyed with the words of the hold the server
  refuses by (`in_flight.held_action`), the reads and the declarations offered with their
  when-to-use words; released, the changing items are offered again with theirs.
"""
import re

from markupsafe import escape

from tests.test_heal_resubscribe import NET
from tests.test_heal_resubscribe import lab as resub_lab  # noqa: F401
from tests.test_held_actions import menu, row_of, world  # noqa: F401
from tests.test_in_flight import no_hold_survives_a_test  # noqa: F401 (autouse)
from tests.test_sdn_connections import networks  # noqa: F401 (the lab builds on it)

GROUPS = [
    ("Change what it runs", ["Start intent from saved config…", "Restore from…", "Remove lines…",
                             "Run a privileged command…"]),
    ("Undo a change", ["Revert intent…", "Retry rolled-back change…"]),
    ("Startup and sign-in", ["Rotate credential…", "Persist", "Accept new host key…"]),
    ("Restart it", ["Reload…", "Declare a planned restart…", "Verify again…"]),
    ("Check and test it", ["Check drift now…", "Diagnose…", "Declare a fault drill…"]),
]
ITEM = re.compile(r'role="menuitem"[^>]*>(?:<span class="op-idle">)?([^<]+)<')
READS = ["Declare a planned restart…", "Check drift now…", "Diagnose…", "Declare a fault drill…"]


def groups_of(html):
    """[(heading, [item labels]), ...] in the order drawn, then what follows the last group."""
    body = html.split('<div class="menu" role="menu"', 1)[1]
    parts = body.split('<div class="menu-group" role="group" ')[1:]
    out = []
    for part in parts:
        key = re.match(r'aria-labelledby="(am-g-[a-z]+)">', part).group(1)
        head = re.match(r'aria-labelledby="am-g-[a-z]+"><div class="menu-head" id="'
                        + key + r'" aria-hidden="true">([^<]+)</div>', part)
        assert head, f"group {key} draws no heading named by its label"
        out.append((head.group(1), [m.strip() for m in ITEM.findall(part.split("\n      </div>")[0])]))
    tail = parts[-1].split("\n      </div>", 1)[1]
    return out, [m.strip() for m in ITEM.findall(tail)]


def title_of(row):
    m = re.search(r'role="menuitem"[^>]*title="([^"]+)"', row)
    return m.group(1) if m else ""


def offered(html):
    return re.findall(r'<a role="menuitem"[^>]*>([^<]+)</a>', html)


def test_held_the_groups_stay_and_only_what_changes_nothing_is_offered(world):  # noqa: F811
    from modules import in_flight
    from modules.nsot import device_ops
    with device_ops.hold(NET, "r2", "rotate", "ops@example.invalid"):
        html = menu(world)
        held = in_flight.held_action(NET, "r2")
    groups, tail = groups_of(html)
    assert groups == GROUPS and tail == ["Retire…"]
    assert sorted(offered(html)) == sorted(READS), offered(html)
    for label in offered(html):
        assert title_of(row_of(html, label)), f"{label!r} says nothing on hover while held"
    # The greyed words are the hold the server refuses by, not words of the menu's own.
    assert held and title_of(row_of(html, "Persist")) == f"Not offered: {escape(held['short'])}"
    # Released: nothing holds it, and the changing items are offered again, saying when.
    after = menu(world)
    assert in_flight.held_action(NET, "r2") is None
    assert {"Persist", "Rotate credential…", "Reload…"} <= set(offered(after)), offered(after)
    assert "startup on the device" in title_of(row_of(after, "Persist"))
    assert groups_of(after) == (GROUPS, ["Retire…"])
