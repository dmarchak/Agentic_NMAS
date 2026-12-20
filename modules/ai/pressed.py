"""The AI features a person presses, each with its one switch for the installation (PHASE8_PLAN
18.3 rule 3; board AI3, decision 4; C1953).

**Off stops new calls at once, for everybody.** The gateway asks `refusal` before anything else
about a call is read, so a feature turned off is refused whatever screen, script or stale page
asks, and the refusal is recorded like any other. A call already in flight finishes. The
controls ask it too (`controls.readiness`), so the button is drawn disabled with the reason
beside it. Every switch is on by default: each of these already waits for a person's press.

**What has no switch here** (`ELSEWHERE`, each with why): a feature with a control of its own
keeps that one, and the AI card's Test must work while an admin is setting AI up. A background
call is not asked about here either: it runs only where its own switch is on
(`background.admit`), so turning off a person's Classify leaves the SDN loop's alone.

A switch is on only while its stored value is True: a hand edit that is not, or settings that
cannot be read, leave it off, and the refusal says which.
"""
import logging

log = logging.getLogger(__name__)

#: Each task's switch (the setting's key) and what a person calls the feature. Two tasks share
#: one where a person sees one feature: Explain (an SDN detection's is the same button), and
#: the two ways to analyse an SDN network.
SWITCH_OF = {
    "nl_query": ("ai_press_ask_in_words", "Ask in words"),
    "explain": ("ai_press_explain", "Explain an alert"),
    "sdn_explain": ("ai_press_explain", "Explain an alert"),
    "intent_patch": ("ai_press_intent_words", "Change intent in words"),
    "change_record": ("ai_press_change_record", "Draft a change record"),
    "sdn_classify": ("ai_press_sdn_classify", "Classify an SDN detection"),
    "sdn_analyse": ("ai_press_sdn_analyse", "Analyse an SDN network"),
    "sdn_analyse_tools": ("ai_press_sdn_analyse", "Analyse an SDN network"),
    "sdn_policy": ("ai_press_sdn_policy", "Draft an SDN policy from words"),
}
#: The tasks with no switch here, each with why.
ELSEWHERE = {
    "assistant": "the Assistant's own switch, on its card",
    "fixit_troubleshoot": "each network's AI troubleshooting: Off, Manual or Automatic",
    "heal_analysis": "a background feature, off for each network until an admin turns it on",
    "connection_check": "the AI card's Test, how an admin checks the key",
    "compile_check": "the AI card's Test, its second part",
}
#: Where the switches are.
CARD_ANCHOR = "card-pressed"
CARD_WORDS = "Settings › Installation › AI, Features a person presses"


def _stored() -> dict:
    """Every switch as stored, each key by its literal, so the scans of what reads a setting
    see each one."""
    from modules.settings_schema import get_setting

    return {"ai_press_ask_in_words": get_setting("ai_press_ask_in_words", True),
            "ai_press_explain": get_setting("ai_press_explain", True),
            "ai_press_intent_words": get_setting("ai_press_intent_words", True),
            "ai_press_change_record": get_setting("ai_press_change_record", True),
            "ai_press_sdn_classify": get_setting("ai_press_sdn_classify", True),
            "ai_press_sdn_analyse": get_setting("ai_press_sdn_analyse", True),
            "ai_press_sdn_policy": get_setting("ai_press_sdn_policy", True)}


def refusal(task: str) -> str:
    """Why a press of *task* is refused by its switch, or ``""``: on, or a task with no switch
    here (`ELSEWHERE`)."""
    if task not in SWITCH_OF:
        return ""
    key, words = SWITCH_OF[task]
    try:
        on = _stored()[key] is True
    except Exception as exc:                        # noqa: BLE001 (unreadable is off, said)
        log.warning("the switch %s could not be read (%s): read as off", key,
                    type(exc).__name__)
        return (f"whether “{words}” is on could not be read ({type(exc).__name__}), so it is "
                f"treated as off ({CARD_WORDS})")
    return "" if on else f"“{words}” is turned off for this installation ({CARD_WORDS})"
