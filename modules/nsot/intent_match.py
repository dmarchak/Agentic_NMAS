"""Does a capture match the device's COMMITTED INTENT? (register C89 (c), (d))

A capture becomes the golden, so comparing a capture against the golden is
empty by construction: the trap of validating a masked render against itself.
The comparison that survives a capture is the one against committed intent,
and it is the deploy plan's own: `build_artifact(...).intent_drift`, the
render of committed intent against a config. Nothing here is a second copy
of that computation.

Three states, never two:
- ``match``: the render of committed intent reproduces the capture;
- ``differs``: it does not, with the counts and the lines (masked: the
  render is masked by construction), and each line's class by P2's rules
  (`differs.classify`: a VTP switch's VLAN database, order only, a line not
  modelled, the device's own certificate, or unexplained);
- ``unknown``: no committed intent, or the render could not be made. Unknown
  is not a match: a baseline asserts intent, and an unmade comparison cannot
  support one.

The capture is compared in the form it is STORED (`strip_for_repo`, the
filter `golden_body` applies), never raw. A raw `show running-config` carries
`! NVRAM config last updated at ...` after every save and `ntp clock-period`
on a device running NTP, and the render has neither, so the raw comparison
counted each as a departure. Measured on the host: r2's restore commit
(ed6548e) says `Intent-Match: no: r2 (-2)`, the second line being the NVRAM
comment, while its committed golden departs by one. A deploy saves the
device, so after every deploy a device at intent read "no" and denied the
baseline.
"""

import logging
from modules import words as W
import os
import re

log = logging.getLogger(__name__)

#: How many differing lines a result carries. The counts are always whole.
LINE_CAP = 20


#: *carried*'s default: the intent committed at HEAD.
HEAD = object()


def intent_match(repo: str, list_name: str, hostname: str, config_text: str,
                 platform: str = "", *, cap: int = LINE_CAP, carried=HEAD) -> dict:
    """``{"state", "adds", "removes", "reordered", "lines", "why"}``, *lines* the first
    *cap* differing lines, masked (every one with ``cap=None``: Restore intent's preview, which
    draws every line its replace removes and gives).

    *carried* is the intent text the commit recording this capture carries with it, or
    ``None`` when that commit removes the device's intent (C2103: a restore commits the ref's
    intent with the captures, so judging HEAD's judged the intent the restore replaced).
    Omitted, the intent committed at HEAD."""
    from modules.nsot import normalize
    from modules.nsot.render_artifact import build_artifact

    got = _prepared(repo, list_name, hostname, platform, carried=carried)
    if got.get("why"):
        return _unknown(got["why"])
    try:
        intent, src, platform = got["intent"], got["src"], got["platform"]
        stored = "\n".join(normalize.strip_for_repo(config_text or ""))
        artifact = build_artifact(hostname, stored, platform, template=src["template"],
                                  host_vars=intent, template_root=src["root"])
    except Exception as exc:                   # noqa: BLE001
        log.warning("intent_match: %s: could not render committed intent: %s", hostname, exc)
        return _unknown(f"committed intent could not be rendered: {exc}")
    drift = artifact.intent_drift
    details = (artifact.report or {}).get("details") or {}
    # Masked here, once, for every reader of the result (C1688, 2026-10-25): the rendered
    # intent is hydrated with the network's real secrets, so a `+` line can carry a value, and
    # the lines reach the device page's Intent row, Reload's gate, the deploy and revert
    # previews (explain) and Save All's baseline refusal (baseline_denial).
    from modules import redact
    lines = [redact.redact_text(l) for l in
             ([f"+ {m.get('line', '')}" for m in details.get("extra") or []]
              + [f"- {m.get('line', '')}" for m in details.get("missing") or []])]
    classes, mode = _classes(details, config_text, intent, stored, platform) \
        if drift.get("differs") else ([], "")
    classes = [dict(c, lines=[redact.redact_text(l) for l in c.get("lines") or []])
               for c in classes]
    return {"state": "differs" if drift.get("differs") else "match",
            "adds": drift.get("adds", 0), "removes": drift.get("removes", 0),
            "reordered": drift.get("reordered", 0),
            "lines": lines[:cap] if cap is not None else lines, "why": "",
            "classes": classes, "vtp_mode": mode}


def _prepared(repo: str, list_name: str, hostname: str, platform: str = "", *,
              carried=HEAD) -> dict:
    """What *hostname* should be, ready to render: ``{"intent", "src", "platform"}``, its
    secrets hydrated, or ``{"why"}`` naming why not. One preparation for `intent_match` and
    `intended_config`, so the two never render different intents. *carried*: as
    `intent_match` says."""
    from modules.nsot import hostvars, templates_repo
    from modules.nsot import manifest as _manifest

    try:
        committed = hostvars.read_committed(repo, hostname) if carried is HEAD else \
            (None if carried is None else hostvars.from_yaml(carried))
    except Exception as exc:
        return {"why": f"committed intent could not be read: {exc}"}
    if committed is None:
        return {"why": "no committed intent: nothing says what this device should be"}
    try:
        if not platform:
            entry = _manifest.find_by_name(repo, hostname)[1] or {}
            platform = entry.get("platform") or committed.get("platform") or ""
        # What the device should be includes what it inherits from the
        # network's monitoring profile (P.9), through the one merge.
        from modules.nsot import profile as _profile
        effective = _profile.effective_for(repo, list_name, hostname, committed, platform)
        intent = hostvars.hydrate_secrets(effective, hostname, list_name)
        src = templates_repo.render_source(repo, hostname, platform)
    except Exception as exc:
        log.warning("intent_match: %s: could not prepare committed intent: %s", hostname, exc)
        return {"why": f"committed intent could not be rendered: {exc}"}
    return {"intent": intent, "src": src, "platform": platform}


def intended_config(repo: str, list_name: str, hostname: str, platform: str = "") -> dict:
    """The render of *hostname*'s committed intent, secrets resolved, as `build_artifact`
    renders it to validate (board H, H3: the heal's intersection rule compares it line by
    line). ``{"text", "platform", "why"}``. IN MEMORY ONLY: never stored, logged or returned
    to a page; a caller records only masked lines and hashes."""
    from modules.nsot import roundtrip

    got = _prepared(repo, list_name, hostname, platform)
    if got.get("why"):
        return {"text": None, "platform": platform, "why": got["why"]}
    intent, src = got["intent"], got["src"]
    kwargs = {"template_name": (src.get("template") or "base.j2").split("/")[-1]}
    if src.get("root"):
        kwargs["template_root"] = src["root"]
    try:
        text = roundtrip.render(intent, intent.get("platform", got["platform"]), **kwargs)
    except Exception as exc:
        return {"text": None, "platform": got["platform"],
                "why": f"committed intent could not be rendered: {type(exc).__name__}: {exc}"}
    return {"text": text, "platform": intent.get("platform", got["platform"]), "why": ""}


def _classes(details: dict, config_text: str, intent: dict, stored: str, platform: str):
    """``(classes, vtp mode)``: P2's rules over the difference (`differs.classify`), the VTP
    mode read from the golden as captured (its `! VTP:` header or its `vtp mode` line), the
    not-modelled lines from intent and, apart, from the golden's own parse. Every line, never only the
    capped ones. A rule that cannot be applied leaves its lines unexplained, never a guess."""
    from modules.nsot import differs
    from modules.nsot.parsers import get_parser

    mode = differs.vtp_mode(config_text)
    try:
        captured = get_parser(platform).parse(stored)
    except Exception as exc:                   # noqa: BLE001
        log.warning("intent_match: the saved config's parse for its not-modelled lines failed: %s", exc)
        captured = {}
    # Intent's not-modelled lines and the golden's apart, so a line only the device carries is
    # never said as carried in intent (C1812).
    return differs.classify(details, vtp_mode=mode, unmodelled=differs.unmodelled_of(intent),
                            golden_unmodelled=differs.unmodelled_of(captured)), mode


def first_boot(repo: str, hostname: str) -> bool:
    """Is *hostname*'s committed intent still its first-boot config, onboarding's bootstrap
    only (C1188)? `hostvars.is_bootstrap_only`, the plan's own test (C148, C154), on the
    COMMITTED document. Such an intent has nothing to compare a device with, and its render
    fails on the first section the role's template reads; the next step is Seed intent, never
    a template's exception. False when the intent cannot be read (that is its own words)."""
    from modules.nsot import hostvars

    try:
        return hostvars.is_bootstrap_only(hostvars.read_committed(repo, hostname))
    except Exception:                          # noqa: BLE001
        return False


def first_boot_words(hostname: str) -> str:
    """The one short form a first-boot intent is said in, wherever it is checked (C1188)."""
    return (f"Intent can't be checked yet: {hostname}'s intent is its first-boot config. "
            "Next: More › Start intent from saved config…")


def _unknown(why: str) -> dict:
    return {"state": "unknown", "adds": 0, "removes": 0, "reordered": 0,
            "lines": [], "why": why, "classes": [], "vtp_mode": ""}


def words(result: dict) -> str:
    """One device's state in the trailer's words."""
    if result["state"] == "match":
        return "matches"
    if result["state"] == "differs":
        parts = [f"+{result['adds']}" if result["adds"] else "",
                 f"-{result['removes']}" if result["removes"] else "",
                 f"{result['reordered']} reordered" if result["reordered"] else ""]
        return " ".join(p for p in parts if p) or "differs"
    return f"unknown ({result['why']})"


#: `words`' detail of a device that differs: its signed counts and reordered sections, in order.
_DETAIL = re.compile(r"(?:[+-]\d+|\d+ reordered)(?: (?:[+-]\d+|\d+ reordered))*")


def said(detail: str) -> str:
    """A trailer's detail (`words`: ``+1 -1``, ``-2``, ``3 reordered``) in a person's words
    (C2820's survey, item 9: "departs (+1 -1)" read as a key). A `+` line is in intent and not
    on the device; a `-` line is on the device and not in intent. A detail of any other shape
    is returned as it is (never a sign found inside other text, such as a time's)."""
    if not _DETAIL.fullmatch((detail or "").strip()):
        return detail or ""
    out = []
    for tok in re.findall(r"[+-]\d+|\d+ reordered", detail):
        if tok.endswith("reordered"):
            n = int(tok.split()[0])
            out.append(f"{n} section{'' if n == 1 else 's'} in a different order")
        else:
            n = int(tok[1:])
            line = f"{n} line{'' if n == 1 else 's'}"
            out.append(f"{line} in intent not on the device" if tok[0] == "+"
                       else f"{line} on the device not in intent")
    return ", ".join(out) or (detail or "")


def state_said(state: dict) -> str:
    """An intent state's words (`device_list.intent_state`: ``differs (+2 -2)``) with the
    detail said (`said`), for a sentence that already says it differs; any other words, or
    the state's name when it has none, as they are."""
    words = state.get("words") or state.get("state") or ""
    m = re.fullmatch(r"differs \((.*)\)", words)
    return said(m.group(1)) if m else words


def trailer(results: dict) -> str:
    """The ``Intent-Match:`` trailer for a save, computed at commit time
    whatever the path: ``yes (9 of 9)``, or ``no: r2 (+1 -1)``, naming every
    device that does not match, unknown included."""
    total = len(results)
    off = {h: r for h, r in sorted(results.items()) if r["state"] != "match"}
    if not off:
        return f"Intent-Match: yes ({total} of {total})"
    named = "; ".join(f"{h} ({words(r)})" for h, r in off.items())
    return f"Intent-Match: no: {named}"


def explain(result: dict) -> str:
    """The departure in WORDS a reader needs no key for (the operator,
    2026-09-28: "committed intent: -1" was the one line that decided the
    operation, and read as a number). A `-` line is on the device and not in
    intent; a `+` line is in intent and not on the device. Up to three lines
    of each kind, the rest counted."""
    if result.get("state") == "match":
        return "matches its committed intent"
    if result.get("state") != "differs":
        return f"cannot be compared with its committed intent ({result.get('why') or '?'})"
    lines = list(result.get("lines") or [])
    parts = []
    for sign, count, what in (("-", result.get("removes", 0),
                               "on the device that intent does not have"),
                              ("+", result.get("adds", 0),
                               "in intent that the device does not have")):
        if not count:
            continue
        mine = [l[2:] for l in lines if l.startswith(sign + " ")][:DENIAL_LINES]
        shown = "; ".join(f"`{l}`" for l in mine)
        more = count - len(mine)
        parts.append(f"{W.counted(count, 'line')} {what}" + (f" ({shown}" + (f"; and {more} more" if more > 0
                                                              else "") + ")" if mine else ""))
    if result.get("reordered"):
        parts.append(f"{W.counted(result['reordered'], 'section')} in a different order")
    return "differs from its committed intent: " + ("; ".join(parts) or "differs")


def resolutions(result: dict) -> list:
    """The two ways out of a departure, each with what it ASSERTS (the operator,
    2026-09-28): when a blocker has two resolutions that mean opposite things,
    the screen names both. Never an action here, and never one click: adopting
    the device into intent is the path that degrades the record if taken by
    reflex (a hand change laundered into what should be).

    A line on the device and not in intent (`-`) is removed through the
    device's Deploy plan (Mode B, 7.3 step 2): ticked, with a stated reason,
    and sent only where its platform was measured to remove exactly that line.
    Where it was not, the plan refuses it with the reason, and the line is
    removed by hand. Said, so "bring it back to intent" is not read as a
    button here: it is a decision made in the plan, never one click away."""
    if result.get("state") != "differs":
        return []
    out = []
    if result.get("removes"):
        out += [{"do": ("Remove it from the device: tick it in this device's Deploy plan "
                        "(Remove lines) and state why, then capture it"),
                 "asserts": "the device is wrong and intent is right",
                 "note": ("sent only where the platform was measured to remove exactly that "
                          "line; otherwise the plan refuses it, with the reason, and it is "
                          "removed by hand")},
                {"do": "Adopt it into intent: Edit intent and commit the line",
                 "asserts": "the device is right, and intent will deploy it from now on",
                 "note": "a deliberate edit, never automatic: a hand change adopted by reflex "
                         "becomes what the tool calls intended"}]
    if result.get("adds"):
        out += [{"do": "Deploy it: the device's plan adds what intent has",
                 "asserts": "intent is right and the device is behind it", "note": ""},
                {"do": "Remove it from intent: Edit intent",
                 "asserts": "the device is right and intent was wrong", "note": ""}]
    return out


#: How many of a device's differing lines a denial names (the rest counted).
DENIAL_LINES = 3


def baseline_denial(results: dict) -> list:
    """Why these captures cannot earn a baseline, or ``[]``. Each names the
    device, the counts AND the lines (masked, up to three, the rest counted:
    a view that shows a subset says so), because "r2 (+1 -1)" sends the reader
    looking, and "load-interval 30" is the blocker (the operator, 2026-09-28:
    Save All was run on the panel's advice and could not succeed)."""
    out = []
    for h, r in sorted(results.items()):
        if r["state"] == "match":
            continue
        lines = list(r.get("lines") or [])
        named = "; ".join(lines[:DENIAL_LINES])
        more = (r.get("adds", 0) + r.get("removes", 0)) - len(lines[:DENIAL_LINES])
        detail = (f": {named}" + (f"; and {more} more" if more > 0 else "")) if named else ""
        out.append(f"{h} does not match its committed intent ({words(r)}{detail})")
    return out
