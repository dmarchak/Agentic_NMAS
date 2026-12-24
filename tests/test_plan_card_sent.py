"""The plan card shows exactly what each step sends, from what the step's hash binds
(db800983, the operator, 2026-11-16: "show what each step sends before Approve";
`modules/fixit/plan.py` `sent_of`). The debt pass, 2026-11-18 (docs/FAST_LANE_DEBT.md's row
for db800983).

Per step kind, on the step's own preview as it is handed in (``drawn``):
- **A command plan** (a built-in's key): config mode's entry, the program in order, its exit;
  not saved.
- **The collector's close:** the host's one action naming both ends and the helper, nothing to
  the device; IPv4 and IPv6 ends.
- **A re-subscribe with the collector step:** the host's close first, then the device's lines
  (each removal, then each re-add), in the order run; a Re-add the receiver its re-adds alone.
- **An intent deploy:** entry, program, exit; saved once its verify passes.
- **An intent edit:** its diff, nothing to the device.
- **Any other operation:** refused by name (C4067), never drawn as sending nothing.
No device, no store.
"""
import pytest

from modules.fixit import plan as PL
from modules.heal import resubscribe as R

PROGRAM = ["interface GigabitEthernet1/0", " shutdown", " no shutdown"]
UNITS = [{"remove": ["telemetry ietf subscription 101", " no receiver ip address"],
          "readd": ["telemetry ietf subscription 101", " receiver ip address 192.0.2.9 57500"]},
         {"remove": ["telemetry ietf subscription 102", " no receiver ip address"],
          "readd": ["telemetry ietf subscription 102", " receiver ip address 192.0.2.9 57500"]}]


def test_a_command_plan_step_is_config_mode_its_program_and_its_exit_not_saved():
    got = PL.sent_of("errdisable-recover", {"program": PROGRAM}, "s1")
    assert got["lines"] == [PL.CONFIG_IN, *PROGRAM, PL.CONFIG_OUT]
    assert (got["device"], got["save"], got["host"]) == ("s1", PL.NOT_SAVED, "")


@pytest.mark.parametrize("remote,local", [("192.0.2.7:57400", "192.0.2.9:57500"),
                                          ("[2001:db8::7]:57400", "[2001:db8::9]:57500")])
def test_the_collectors_close_is_the_hosts_one_action_and_nothing_to_the_device(remote, local):
    got = PL.sent_of(R.CLOSE_KEY, {"close": {"remote": remote, "local": local}}, "r7")
    assert got["lines"] == [] and got["binds"] == "sends nothing to r7"
    assert got["host"] == f"close TCP session {remote} -> {local} (mercury-collector-close)"
    assert got["parts"] == [{"system": "the Mercury host (collector)", "actions": [got["host"]]}]


def test_a_resubscribe_with_the_collector_step_is_the_close_then_the_devices_lines():
    close = {"remote": "192.0.2.7:57400", "local": "192.0.2.9:57500"}
    got = PL.sent_of(R.COLLECTOR_KEY, {"close": close, "units": UNITS}, "r7")
    removals = [ln for u in UNITS for ln in u["remove"]]
    readds = [ln for u in UNITS for ln in u["readd"]]
    assert got["lines"] == removals + readds, "each removal, then each re-add"
    assert [p["system"] for p in got["parts"]] == ["the Mercury host (collector)", "r7"]
    assert got["parts"][1] == {"system": "r7", "lines": removals + readds, "save": PL.NOT_SAVED}
    readd = PL.sent_of(R.READD_KEY, {"units": UNITS}, "r7")
    assert readd["lines"] == readds and readd["host"] == "" and len(readd["parts"]) == 1


def test_a_proposals_collector_step_names_no_session_and_still_draws_the_hosts_part():
    """C4220: a proposal's own preview never names the collector's session (the catalog's
    `_collector_plan`), so a live page's step, drawn by the catalog's own drawer, carries no
    `close`; its host part is still the first, in the close-alone step's words."""
    from modules.heal import catalog
    p = {"ok": True, "refusals": [], "dialect": "cisco_iosxe", "hash": "h1",
         "collector_step": "named on the card's own preview",
         "units": [{"sub": "101", "line": "receiver ip address 192.0.2.9 57500", "hash": "u1",
                    **UNITS[0]}]}
    drawn = catalog._resubscribe_drawn(p)
    assert drawn["close"] == {}, "floor: the drawer carries no session for a proposal"
    got = PL.sent_of(R.COLLECTOR_KEY, drawn, "r7")
    assert [x["system"] for x in got["parts"]] == ["the Mercury host (collector)", "r7"], got
    assert got["parts"][0] == {"system": "the Mercury host (collector)",
                               "actions": [PL.CLOSE_UNNAMED]}
    assert got["host"] == PL.CLOSE_UNNAMED and got["lines"] == UNITS[0]["remove"] + \
        UNITS[0]["readd"]
    alone = PL.sent_of(R.CLOSE_KEY, {"close": {}}, "r7")
    assert alone["host"] == PL.CLOSE_UNNAMED, "one set of words for both"
    plain = PL.sent_of(R.KEY, drawn, "r7")
    assert plain["host"] == "" and len(plain["parts"]) == 1, "no collector step, no host part"


def test_an_intent_deploy_is_saved_once_its_verify_passes_and_an_edit_sends_nothing():
    got = PL.sent_of("intent-deploy", {"program": PROGRAM}, "s1")
    assert got["lines"] == [PL.CONFIG_IN, *PROGRAM, PL.CONFIG_OUT]
    assert got["save"] == PL.SAVED_AFTER_VERIFY
    edit = PL.sent_of("intent-edit", {"diff": "- description old\n+ description new"}, "s1")
    assert edit["lines"] == [] and edit["diff"].startswith("- description old")
    assert edit["binds"].startswith("sends nothing to the device")


def test_c4067_any_other_operation_is_refused_naming_it_never_drawn_as_sending_nothing():
    """An operation the card cannot say the lines of (none today: every one a plan can name is
    above) is refused by name, never drawn as "its hash binds <op>'s parameters" as though it
    sent nothing (C4067)."""
    got = PL.sent_of("bgp-soft-clear", {}, "r2")
    assert got["lines"] == [] and got["binds"] == ""
    assert got["refused"].startswith("bgp-soft-clear is not an operation whose device lines "
                                     "the plan card can say"), got["refused"]
    assert "sending nothing" not in got["refused"] and "binds" not in got["refused"]


def test_c3899_a_command_plan_step_its_preview_refused_says_so_not_entry_and_exit():
    """C3899 (the operator, 2026-11-17, a router's plan): a command plan step its own preview
    refused drew no program, and the card drew config mode's entry and exit around nothing, as
    if it sent nothing, beside its refusal. Its refusal is said in place of its lines; a step
    whose preview drew its program is drawn as before, refusal or not."""
    why = "its line shapes are held PROVISIONAL until an admin approves adding them"
    got = PL.sent_of("errdisable-recover", {}, "edge1", refused=why)
    assert got["lines"] == [] and got["save"] == "", got
    assert got["refused"] == ("its own preview was refused, so what it would send is not "
                              f"shown: {why}"), got["refused"]
    drawn = PL.sent_of("errdisable-recover", {"program": PROGRAM}, "edge1", refused=why)
    assert drawn["lines"] == [PL.CONFIG_IN, *PROGRAM, PL.CONFIG_OUT] and "refused" not in drawn
