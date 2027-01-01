"""The gateway: Mercury's one way to a model (PHASE8_PLAN 13.2, AI_ANTHROPIC_PLAN 3.1).

`ask(feature, prompt, schema, parts, ...)` returns ``{"ok": True, "output": <the validated
StrictModel>, "call_id", "cost_usd"}`` or ``{"ok": False, "error": <kind>, "detail", "call_id"}``,
and every call, sent or refused, is one `ai_calls` row. In order, before anything is sent:

0. **The call names its trigger** (PHASE8_PLAN 18.3 rule 1, `triggers.check`): a person's
   press, an evaluation run, or a background job on a finding; none, or one out of shape, is
   refused (`trigger`) before anything is read. The row records it.
1. **Hosted AI is allowed** on this installation: the admin's setting `ai_hosted`, with who,
   when and the recorded reason (PHASE8_PLAN 13.1, 15.8). Off by default. **A background
   call's feature is on for its network** (rule 2, `background.admit`): off by default, else
   refused (`feature_off`). **Any other call's feature has not been switched off** (rule 3,
   `pressed.refusal`): on by default, else refused by the same name.
2. **A key is set** (`anthropic_api_key`, in the secrets store, typed by a person). **The
   provider's workspace usage limit is not held** (C2084, `provider_limit`): once the provider
   refused a call because the workspace reached its usage limit, every later call is refused
   here (`workspace_limit`), in the same words, without asking the provider, until the moment
   it named (or `provider_limit.RECHECK_S` when it named none); a person's press of the AI
   card's Test (`connection_check`, `provider_limit.rechecks`) still asks, and any answer
   clears the hold.
3. **The task** is one `profiles.TASKS` pins: its model, its prompt bound and its answer
   bound (the operator's ruling of 2026-10-25: pinned per task, never chosen at run time).
   **The prompt** is a registered, versioned file; **the schema** a registered StrictModel.
4. **Masked for egress**: first **what a person typed or pasted** (C1845, PHASE8_PLAN 18.1
   A1 (b)): the task's typed parts (`TYPED_PARTS`; a task naming none is refused,
   `typed_undeclared`) masked by position and by known value (`mask_typed`), and what was
   masked said back in words, never the value (`typed_said`: on the result and the row as
   ``typed_masked``; a question with nothing to mask is sent as typed, and nothing is said).
   Then the request built (the prompt as the system text, each part as delimited data, never
   as instructions), then `redact.egress_payload` over all of it; a known stored secret still
   present refuses the call (`unmasked_secret`), naming its label, and a person in it while no
   label key is installed refuses it too (`label_key`, C3458), naming the key.
5. **The prompt's length** (C1898): the provider's count of the masked request (`Counter`,
   `anthropic_adapter.count_tokens`), or, when the count is not had, the fallback
   over-estimate from its size (`CHARS_PER_TOKEN`, calibrated against the recorded calls: an
   estimate before the provider's count, never a gate below the window), the row saying
   which (``prompt_count``). **The only size bound is the model's context window** (the
   operator, 2026-11-16; `profiles.context_window`): a prompt that, with the task's typical
   answer (`background.typical_output`), does not fit inside it is refused
   (`prompt_too_long`), both numbers and how the prompt was measured named, and the most the
   prompt may be (``prompt_bound``) on the result, so a caller's fit cuts only to stay inside
   it. Mercury's own per-task prompt bounds are gone (a pin's ``max_prompt_tokens`` is kept
   in its file and enforced by nothing).
6. **The spending limits, the only governor**, read under one lock across threads and
   processes (C2039, `reservations`) with what other calls hold now: the installation's day
   cap (always, unless an admin chose no cap: `day_cap` None, said), a background call's (or
   a counted person's call's) feature day and month caps on its network
   (`background.remaining`), and the caller's own cap (`ask`'s *spend_cap*: an incident's
   investigation's per-incident cap). Each one's remaining is cap − spent − held; the
   tightest decides. **A call's hold** is its counted prompt's cost plus its task's typical
   output (the median, `background.typical_output`): **it is refused** only when a remaining
   cannot cover that, the refusal naming the cap, its amount and what remains. **Its
   max_tokens is the model's maximum** (`profiles.max_output`, inside the context window),
   and **the caps are enforced live** (the operator's change of 2026-11-16, after a failed
   restore and a switch's starting together were refused on phantom cost): while it streams, its
   running cost (prompt plus output so far) is checked against every applicable cap under the
   same lock, counting every other call's hold or live spend (`LIVE_STEP_TOKENS`,
   `reservations.live_check`), and the stream is closed (billing stops) the moment the tokens
   before its next check could pass one: ``budget_ran_out``, "budget ran out mid-answer",
   never parsed. **The prompt is priced conservatively**: every prompt token at the
   cache-write rate (the dearer of input and cache write; the gateway does not know at send
   time which prefix the provider still holds), at the rates of the prompt's length (Haiku's
   long tier over 100,000 tokens). The reservation is settled by the call's recorded row.

**One press, one provider request** (C1854): from the caps on, a call runs through
`presses.once`: a press whose key was already seen, or whose request is already in flight (the
same feature, network, subject, prompt, model, access scope and masked body), gets that call's
result (`from_row`) and sends nothing, the join its own row (verdict ``joined``, cost 0).

Then the adapter sends it, streamed; a refusal, a `max_tokens` stop (never parsed: "budget ran
out mid-answer", naming the cap or the model's maximum that set max_tokens), an answer that is
not the schema, a stream broken off or ended by an error event (recorded ``partial``, its cost
from the usage the stream reported, or said unknown and counted at its reservation), and each
provider failure are each their own kind, never a parser's crash (13.5).

**An evaluation round's calls as one batch** (`ask_batch`; the operator's decision of
2026-10-29, PHASE8_PLAN 15.12): an evaluation trigger only, each request through the same gates
and builder (`_prepared`), at the batch rate; its section below says what it holds to.
"""
import json
import logging
import re

from pydantic import ValidationError

from modules import words as W
from modules.ai import (anthropic_adapter, background, calls, pressed, profiles, prompts,
                        provider_limit, schemas, triggers)
from modules.money import exact_usd as _usd

log = logging.getLogger(__name__)

#: Characters per token the FALLBACK estimate assumes, when the provider's count is not had
#: (C1898: an error, a timeout, rate-limited, or no count asked): deliberately high, so the
#: estimate is over the real input, never under. Calibrated 2026-10-28 against the recorded
#: calls' real input (input plus cache read plus cache write tokens): 10,395 sent calls, their
#: characters ``len(json.dumps(request, ensure_ascii=False))``; the fewest characters a token
#: any of them had was 1.956 (an sdn_classify call on Haiku, 49,318 characters and 25,210
#: tokens), so 1.8 is over every recorded call, by 8.7% at the tightest; median over by 1.44x
#: (tests/test_ai_token_count.py reads a sample, `CALIBRATION` the whole set's numbers). The
#: earlier 3.0 was UNDER every one of them (0.65 to 0.89 of the real). The recorded usage
#: replaces either once the call is answered.
CHARS_PER_TOKEN = 1.8
#: The calibration's numbers, whole (the dataset is a report's, not the repository's: numbers
#: only, ~/Documents/nmas-reports/overnight/2026-10-28-calibration-calls.tsv on the laptop).
CALIBRATION = {"calls": 10395, "fewest_chars_per_token": 1.9563,
               "tightest": {"feature": "sdn_classify", "model": "claude-haiku-5-5",
                            "chars": 49318, "real_input": 25210},
               "read": "2026-10-28"}

#: The default the schema seeds (modules/settings_schema.py): a day's spend for the
#: installation. PHASE8_PLAN 7 caps a month at $50 globally; $1.50 a day is under that. No
#: call has a cap of its own (the operator, 2026-11-16): `profiles.cap_per_call` is a task's
#: measured typical cost.
DEFAULT_CAP_PER_DAY = 1.50


# ── What a person typed or pasted (C1845; PHASE8_PLAN 18.1 A1 prerequisite (b)) ─────────────

#: The parts of each task's data that hold what a person typed or pasted, by the part's name.
#: Every task `profiles.TASKS` pins is named here, with its typed parts or none: `ask` refuses a
#: task not named (`typed_undeclared`) before anything is built, so no new feature reaches a
#: model without saying which of its data a person wrote (tests/test_ai_typed_text.py holds this
#: to the pins, and every field the routes into the gateway read to it). Mercury's own data
#: (an evidence pack, a detection, the network's slice: PHASE8_PLAN 15.11's classes) is no
#: typed part: it passes the request's own mask once, unchanged by this one.
TYPED_PARTS = {
    "nl_query": ("question",),        # Ask in words, both builders: the question as typed
    "intent_patch": ("sentence",),    # Change it in words: the sentence, its quoted text
                                      # already held back as placeholders (intent_words)
    "explain": (),                    # an evidence pack: Mercury's own data
    "sdn_explain": (),                # the same, an SDN detection's pack (the replan, 2026-11-09)
    "sdn_classify": (),               # a detection's pack: Mercury's own data
    "sdn_analyse": (),                # a network's collected snapshot: Mercury's own data (the
                                      # planted issues a person typed are never sent: Lab 9 B1)
    "sdn_policy": ("sentence",),      # SDN › Policies (Lab 9 B2): the policy as typed, its
                                      # quoted text held back as placeholders (policy_intent);
                                      # the names part is Mercury's own (NetBox's names)
    "sdn_analyse_tools": (),          # the same snapshot's facts, its hosts and the reads
                                      # Mercury answered from it: Mercury's own data (Lab 9 B4)
    "heal_analysis": (),              # a heal incident's pack and its step log: Mercury's own
                                      # data (its configuration said only by kind)
    "change_record": (),              # a deploy preview's shape: Mercury's own data (the
                                      # stated reasons a person typed are never sent)
    "connection_check": (),           # a word Mercury chose
    "compile_check": (),              # nothing: the check's schemas are Mercury's own
    "assistant": ("question",),       # the toolbar assistant (P7): the question as typed; the
                                      # passages are the manual's, published with the product
    "fixit_troubleshoot": ("note",),  # AI troubleshooting on an incident's page (S5): the note
                                      # as typed; the pack, the attempts and Seen before are
                                      # Mercury's own data
}

#: What each mask's label is, in a person's words: the label is the redact rule's
#: (`redact._POSITIONAL`, `redact._EGRESS`); a label not here is a value Mercury holds, masked by
#: value (its label the store's name for it, never shown to the person).
MASK_WORDS = {
    "snmp_community": "an SNMP community",
    "user_password": "a user's password",
    "enable_secret": "an enable secret",
    "key_string": "a key string",
    "pre_shared_key": "a pre-shared key",
    "shared_key": "a TACACS or RADIUS key",
    "server_host_key": "a TACACS or RADIUS server's key",
    "dynamic_author_key": "a RADIUS dynamic-authorization client's key",
    "pac_key": "a RADIUS PAC key",
    "key_wrap_encryption_key": "a RADIUS key-wrap encryption key",
    "key_wrap_mac_key": "a RADIUS key-wrap message authentication code key",
    "config_key": "the password-encryption master key",
    "nhrp_authentication": "an NHRP authentication string",
    "vtp_password": "a VTP domain password",
    "ikev2_pre_share_key": "an IKEv2 pre-shared key",
    "ospf_virtual_link_key": "an OSPF virtual link's key",
    "ospfv3_ipsec_encryption_key": "an OSPFv3 IPsec encryption key",
    "ospfv3_ipsec_authentication_key": "an OSPFv3 IPsec authentication key",
    "server_block_key": "a server block's key",
    "ospf_key": "an OSPF authentication key",
    "neighbor_password": "a neighbor's password",
    "snmp_user_auth": "an SNMPv3 user's authentication password",
    "snmp_user_priv": "an SNMPv3 user's privacy password",
    "isakmp_key": "an IKE (ISAKMP) key",
    "server_key": "a server's or group's key",
    "fhrp_authentication": "an HSRP, VRRP or GLBP authentication string",
    "ntp_key": "an NTP authentication key",
    "line_password": "a line password",
    "http_client_password": "an HTTP client password",
    "ftp_password": "an FTP client password",
    "isis_password": "an IS-IS password",
    "l2tp_tunnel_password": "an L2TP tunnel password",
    "ppp_password": "a PPP password",
    "url_userinfo": "a URL's user and password",
    "sealed": "an encrypted secret",
    "egress_password": "a password or secret",
    "egress_key": "an authentication key",
    "egress_snmp_auth": "an SNMPv3 authentication key",
    "egress_snmp_priv": "an SNMPv3 privacy key",
    "egress_hash": "a password hash",
    # Show output's own forms (Tier 1's review of the AI's reads, 2026-11-14).
    "egress_labelled": "a labelled password or key in a device's answer",
    "egress_fhrp_auth": "a first-hop redundancy authentication string",
    "egress_isakmp_key": "an ISAKMP pre-shared key",
    "typed_secret": "a word written as a password or secret",
}
#: A value masked because Mercury holds it (`redact.known_secret_values`).
BY_VALUE_WORDS = "a credential Mercury holds"
#: The refusal of a request naming a person while no label key is installed (C3458,
#: `display_names.LabelKeyMissing`): nothing is sent, and no key is made by the request.
LABEL_KEY_REFUSAL = "label_key"

_MASK = re.compile(r"<redacted:([^<>\s]*)>")


def _new_masks(before: str, after: str) -> list:
    """The labels of the masks *after* holds that *before* did not, in their order (a mask a
    person typed themselves is not one this made)."""
    held = {}
    for label in _MASK.findall(before):
        held[label] = held.get(label, 0) + 1
    out = []
    for label in _MASK.findall(after):
        if held.get(label):
            held[label] -= 1
        else:
            out.append(label)
    return out


def mask_typed(parts: dict, names, values: dict) -> dict:
    """``{"parts", "masked"}``: *parts* with each typed part (*names*) masked as it leaves the
    host (`redact.redact_typed`: by position, by the egress shapes, by the known values
    *values*, and each secret word's clause by its shape, C2340), every other part the very
    object given; and what was masked, per part and line,
    ``[{"part", "line", "lines", "labels"}]``, never a value. A typed part absent, or holding
    nothing to mask, is left as it is."""
    from modules import redact

    out, found = dict(parts), []
    for name in names:
        text = parts.get(name)
        if not isinstance(text, str) or not text:
            continue
        masked = redact.redact_typed(text, values)
        if masked == text:
            continue
        out[name] = masked
        before, after = text.split("\n"), masked.split("\n")
        if len(before) != len(after):
            # A held value spanning lines: said for the text whole.
            before, after = [text], [masked]
        for n, (b, a) in enumerate(zip(before, after), 1):
            if a != b:
                found.append({"part": name, "line": n, "lines": len(after),
                              "labels": _new_masks(b, a) or ["secret"]})
    return {"parts": out, "masked": found}


def _listed(words: list) -> str:
    return W.series(words)


def typed_said(masked: list) -> dict:
    """What `mask_typed` masked, for the person who typed it (shown on the screen that sent it)
    and the call's row: ``{"values", "lines", "said"}``, the words naming each mask's kind and,
    for text of more than one line, its line; never a value. ``{}`` when nothing was masked."""
    if not masked:
        return {}
    def kinds(labels):
        return [MASK_WORDS.get(label, BY_VALUE_WORDS) for label in labels]
    count = sum(len(m["labels"]) for m in masked)
    parts = sorted({m["part"] for m in masked})
    where = f" in the {_listed(parts)}" if len(parts) > 1 else ""
    if any(m["lines"] > 1 for m in masked):
        n = len(masked)
        said = (f"{n} line{'s' if n > 1 else ''} {'were' if n > 1 else 'was'} masked before "
                f"sending{where}: " + "; ".join(
                    f"{_listed(kinds(m['labels']))} on line {m['line']}"
                    + (f" of the {m['part']}" if where else "") for m in masked))
    else:
        said = (f"{count} value{'s' if count > 1 else ''} {'were' if count > 1 else 'was'} "
                f"masked before sending{where}: "
                + _listed([w for m in masked for w in kinds(m["labels"])]))
    return {"values": count, "lines": [m["line"] for m in masked], "said": said}


def hosted_allowed() -> dict:
    """``{"allowed": bool, "why": str, "by", "at", "reason"}`` from the admin's setting."""
    from modules.settings_schema import get_setting
    got = get_setting("ai_hosted") or {}
    if not isinstance(got, dict) or not got.get("reason") or not got.get("by"):
        return {"allowed": False, "why": "hosted AI is off: an admin allows it in Settings, "
                "with a recorded reason", "by": "", "at": "", "reason": ""}
    # `by` and `reason` are there (the guard above); only `at` may be absent.
    return {"allowed": True, "why": "", "by": got["by"], "at": got.get("at", ""),
            "reason": got["reason"]}


def _switched_off(feature: str, trigger: dict) -> str:
    """Why *feature*'s own switch refuses this call, or ``""`` (PHASE8_PLAN 18.3 rules 2 and 3):
    a background call's, per network, off until an admin turns it on (`background.admit`); any
    other call's, for the installation, on until one turns it off (`pressed.refusal`)."""
    if trigger["kind"] == triggers.BACKGROUND:
        return background.admit(trigger)
    return pressed.refusal(feature)


#: Said in a cap's refusal while no day cap is set: what the person chose, and what stands.
NO_DAY_CAP_WORDS = ("no day cap is set (an admin chose no cap: Mercury does not stop AI "
                    "spend; the provider's own limit is the backstop)")


def day_cap():
    """The installation's day cap in US dollars, or None: **no cap**, an admin's explicit
    choice (the key stored as null, behind a typed confirmation on the AI card; the operator,
    2026-10-27). A key never set reads as the schema's default; a stored value that is not a
    number (a hand-edited file) as the gateway's, the same one, never as no cap."""
    from modules.settings_schema import get_setting

    # The schema declares the key's default, and the default is named here too, so a key never
    # set is never read as None: None here is only a stored null.
    raw = get_setting("ai_cap_usd_per_day", DEFAULT_CAP_PER_DAY)
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return DEFAULT_CAP_PER_DAY


def caps(feature: str) -> dict:
    """The task's measured typical cost per call (``per_call``, `profiles.cap_per_call`: no
    longer a cap, labelled `profiles.PER_CALL_LABEL`) and the installation's day cap
    (`day_cap`: None is no cap)."""
    return {"per_call": profiles.cap_per_call(feature), "per_day": day_cap(),
            "per_call_label": profiles.PER_CALL_LABEL}


def _api_key() -> str:
    from modules.secrets_store import get_secret
    return get_secret("anthropic_api_key") or ""


#: A frame's own tag in a part's text, opening or closing, any case (C3652): escaped before the
#: text is framed, so no text can close its part or open another (a question holding
#: `</data><data name="rule">` once reached the model as a part named "rule").
_FRAME_TAG = re.compile(r"<(/?)(data|context)\b", re.IGNORECASE)


def _unframed(text) -> str:
    """*text* with every frame tag's ``<`` written ``&lt;``: the same for every feature. A part
    that is not text (a list, a mapping) is sent as JSON, its keys sorted so a fixed part's
    bytes never move, never as Python's text of it (C3973); its characters are kept as they
    are (``ensure_ascii`` off), so the egress masking reads every value as the part holds it."""
    if not isinstance(text, str):
        text = json.dumps(text, ensure_ascii=False, sort_keys=True, default=str)
    return _FRAME_TAG.sub(lambda m: "&lt;" + m.group(1) + m.group(2), text)


def _delimited(tag: str, parts: dict) -> str:
    return "\n\n".join(f'<{tag} name="{name}">\n{_unframed(parts[name])}\n</{tag}>'
                       for name in sorted(parts))


#: The tasks whose person's press is sent with the cache marks all the same (the operator,
#: 2026-11-16: "prompt caching on the fixed prefix ... for every call, person-pressed and
#: automatic alike"): one press of an investigation makes two to four calls within minutes over
#: one prefix, so what call 1 writes, calls 2 on read (C2261's reason, one call a press, does
#: not hold for it). **The toolbar assistant** too (the operator's cost diet, 2026-11-29,
#: docs/design/ai-cost-diet.md 2 item 3, amending C2261 for the assistant alone: its fixed
#: prefix, the prompt, the contexts and the schema, about 11,000 tokens, was sent uncached
#: twice in one exchange; a two-pass exchange, a retry and a follow-up within 5 minutes read it
#: at a tenth of the input price or less).
CACHED_PRESSES = ("fixit_troubleshoot", "assistant")
#: Every task asks the model's maximum output, as the operator's order of 2026-11-16 has it.
#: The toolbar assistant's 2,000 (the cost diet of 2026-11-29, `PIN_SIZED`) is gone (the
#: operator, 2026-12-01: "Remove token caps, I need it to work as well as possible"): with
#: Opus thinking, its answer was cut off at 2,000 with nothing written. The spend caps stay.
#: The tasks never sized below the model's maximum: no measured or fixed output bound either
#: (the assistant's bound is measured from short, thinking-off answers, so it would cut Opus's
#: thinking the same way).
UNCAPPED = ("assistant",)
#: Each task's context blocks that differ from one request to the next (an incident's own):
#: sent in a system block AFTER the fixed context, each block marked, so the fixed prefix (the
#: prompt, the formats, the read set) is byte-identical across every request of the task and
#: the whole system prefix across one investigation's calls.
PER_REQUEST_CONTEXT = {"fixit_troubleshoot": ("catalogue", "network")}
#: The tasks whose call asks the provider's count (`Counter`) only when the fallback
#: over-estimate (`CHARS_PER_TOKEN`, over every recorded call) is over the room the context
#: window leaves for the largest answer (`profiles.prompt_room`; the operator, 2026-11-16: an
#: investigation's call spent 3.9 s beside the model's 14.3 s on its count and its send;
#: "never a network round trip per request"): an over-estimate within it proves the real
#: prompt within the window, so the round trip decides nothing. The row says the prompt was
#: estimated and why, and the caps price the call by that over-estimate (dearer than the
#: count, never cheaper; its max_tokens sized after it); the recorded usage replaces it once
#: the call is answered.
COUNTED_ONLY_OVER = ("fixit_troubleshoot",)
#: The calibration holds for text that is mostly ASCII (the recorded calls'); a non-ASCII
#: character may be a token by itself. So the count is skipped only when at most this share of
#: the body's characters is non-ASCII (`_ascii_enough`). Derived, not measured: at a share s,
#: the worst real input is (1 - s) / 1.956 + s tokens a character (the calibration's tightest
#: for the rest, one a character for the non-ASCII), still under the estimate's 1 / 1.8 while
#: s is under about 9%; 5% keeps half that margin.
NON_ASCII_MOST = 0.05


def _ascii_enough(body: dict) -> bool:
    """Whether *body*'s text is ASCII but for at most `NON_ASCII_MOST` of its characters."""
    text = json.dumps(body, ensure_ascii=False)
    return sum(1 for c in text if ord(c) > 127) <= NON_ASCII_MOST * max(len(text), 1)


def build_request(prompt: dict, schema_model, parts: dict, pin: dict, context: dict = None,
                  profile: dict = None, cache_ttl: str = None, cache: bool = True,
                  volatile=()) -> dict:
    """The Messages API body. **The stable prefix, cached** (the operator, 2026-10-25): the
    prompt, then the *context* (what every call of a feature shares, as 8.1's builder
    vocabulary), as system blocks, the last marked `cache_control` (the 5-minute TTL). **The
    call's own parts, uncached**: each as data, delimited by its name, in one user turn (a
    question, an evidence pack). The answer's schema in `output_config.format`. Nothing
    volatile (a time, an id) is ever in the system blocks: any byte that moves there misses
    the cache for everything after it. **The request's settings are the task's *pin*'s**
    (its file, `profiles.load_pins`): its model and `max_tokens`; its `thinking` off sent in
    the model's own form (*profile*'s `thinking_off`), adaptive sending none; its
    `temperature` sent when it names one, null sending none. `ask` checks the pin's settings
    against the model before this is built. *cache_ttl* (`BATCH_CACHE_TTL`, a batched
    request's: `ask_batch`) is the one cache mark's TTL; none is the 5-minute default, the mark
    sent as it always was. *cache* False sends no mark at all (C2261, the operator's decision
    of 2026-11-01: a person's single press, more than five minutes from the next, wrote a
    prefix nothing read; amended for the toolbar assistant by the cost diet of 2026-11-29,
    `CACHED_PRESSES`); the prompt's bytes are the same either way, only the mark differs.
    *volatile* names the context blocks a request's own (`PER_REQUEST_CONTEXT`): they follow
    the fixed context in a block of their own, and with *cache* both blocks are marked."""
    system = [{"type": "text", "text": prompt["text"]}]
    fixed = {k: v for k, v in (context or {}).items() if k not in set(volatile)}
    own = {k: v for k, v in (context or {}).items() if k in set(volatile)}
    if fixed:
        system.append({"type": "text", "text": _delimited("context", fixed)})
    marks = [system[-1]]
    if own:
        system.append({"type": "text", "text": _delimited("context", own)})
        marks.append(system[-1])
    for block in marks if cache else ():
        block["cache_control"] = ({"type": "ephemeral", "ttl": cache_ttl} if cache_ttl
                                  else {"type": "ephemeral"})
    body = {
        "model": pin["model"],
        "max_tokens": int(pin["max_tokens"]),
        "system": system,
        "messages": [{"role": "user", "content": _delimited("data", parts) or "(no data)"}],
        "output_config": {"format": {"type": "json_schema",
                                     "schema": schemas.schema_for(schema_model)}},
    }
    if pin.get("thinking") == "off":
        body["thinking"] = dict((profile or {})["thinking_off"])
    if pin.get("temperature") is not None:
        body["temperature"] = pin["temperature"]
    return body


def tokens_of_chars(chars: int) -> int:
    """The fallback estimate of a request of *chars* characters, in tokens (`CHARS_PER_TOKEN`:
    calibrated to be over the real input)."""
    return int(chars / CHARS_PER_TOKEN) + 1


def prompt_tokens(body: dict) -> int:
    """The request's prompt, in tokens, by the fallback estimate from its size (an
    over-estimate: `CHARS_PER_TOKEN`). The provider's count, when it answers, replaces it
    (`Counter`)."""
    return tokens_of_chars(len(json.dumps(body, ensure_ascii=False)))


def worst_case_usd(model: str, body: dict, tokens: int = None) -> float:
    """The call's cost if nothing is read from the cache: the whole input (*tokens*, the
    provider's count or the fallback estimate; the estimate when not given) priced as a cache
    write (the dearer of the two), plus all of `max_tokens` (every body `build_request` makes
    carries it)."""
    return profiles.cost_usd(model, 0, int(body["max_tokens"]),
                             cache_write_tokens=prompt_tokens(body) if tokens is None
                             else int(tokens))


# ── The provider's token count (C1898) ──────────────────────────────────────────────────────

#: The most counts one `Counter` asks (a press's context-budget selection, or a call): past
#: it the fallback estimate is used, said. A selection that drops one piece at a time could
#: otherwise ask once per piece.
MAX_COUNTS = 8
#: A candidate request is skipped without a count when this press's measured tokens per
#: character puts it more than this fraction over the budget (`Counter.measure`).
SKIP_MARGIN = 0.05


class Counter:
    """A request's prompt in tokens, by the provider's count (`anthropic_adapter.count_tokens`)
    where it answers, else the fallback estimate (`prompt_tokens`), saying which: ``{"tokens",
    "how": "counted" | "estimated" | "scaled", "why", ...}``.

    It counts only the masked request (`redact.egress_payload`; a stored secret still in it is
    never sent, not even to be counted), with the same key as the send, never logged, and only
    when *allowed* (the call's own gates passed: `counter`). The same request is counted once
    (by digest). *count* replaces the adapter's count (tests)."""

    def __init__(self, model: str, key: str = "", *, allowed: bool = True, why_not: str = "",
                 count=None, feature: str = "", prompt: str = ""):
        self.model, self._key, self.allowed, self.why_not = model, key, allowed, why_not
        self._count = count
        #: The task a usage-limit refusal of the count is recorded against (C2096).
        self.feature = feature
        #: The prompt the counted requests are built from, ``<name>.v<N>`` as a call's row
        #: names it (C2157): the builder, where two builders share one task (`nl_query`).
        self.prompt = prompt
        self._seen = {}
        self.asked = 0
        #: The most tokens a character this counter's counts measured (None before one).
        self.ratio = None

    def measure(self, body: dict, budget: int = None, *, masked: bool = False) -> dict:
        """*body*'s prompt in tokens. With *budget* (a selector's): a request the fallback
        estimate already puts within it is not counted (the estimate is over the real), and
        one this counter's measured ratio puts over it by more than `SKIP_MARGIN` is not
        either (``scaled``: a selector's skip, never what a call is judged on). *masked*: the
        body is already masked (the gateway's own)."""
        import hashlib

        from modules import display_names, redact

        unlabelled = False
        if not masked:
            try:
                body = redact.egress_payload(body)
            except display_names.LabelKeyMissing:
                # A person in it and no label key (C3458): estimated here, never counted by
                # the provider; the call that would send it is refused (`label_key`).
                body, unlabelled = redact.egress_payload(body, people=False), True
        chars = len(json.dumps(body, ensure_ascii=False))
        est = tokens_of_chars(chars)

        def estimated(why):
            return {"tokens": est, "how": "estimated", "why": why,
                    "chars_per_token": CHARS_PER_TOKEN}

        if unlabelled:
            return estimated(display_names.NO_LABEL_KEY)

        if budget is not None and est <= budget:
            return estimated("the fallback over-estimate is within the bound, so no count "
                             "was asked")
        digest = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=True)
                                .encode("utf-8")).hexdigest()
        if digest in self._seen:
            return dict(self._seen[digest])
        if not self.allowed:
            return estimated(self.why_not)
        if budget is not None and self.ratio is not None \
                and chars * self.ratio > budget * (1 + SKIP_MARGIN):
            return {"tokens": int(chars * self.ratio) + 1, "how": "scaled",
                    "why": f"over the bound {budget} by this press's measured "
                           f"{self.ratio:.4f} tokens a character; not counted"}
        if redact.contains_known_secret(body):
            return estimated("a stored secret is still in the request after masking, so it "
                             "was not sent to be counted")
        if self.asked >= MAX_COUNTS:
            return estimated(f"this press asked {MAX_COUNTS} counts already; the fallback "
                             "over-estimate is used")
        self.asked += 1
        try:
            got = (self._count or anthropic_adapter.count_tokens)(body, self._key)
        except anthropic_adapter.WorkspaceLimit as exc:
            # The count is the first request a call makes, so it is often the one that meets
            # the provider's usage limit (C2096): held here as a send's refusal is, and said
            # (`held`), so the call is refused for the limit, never by the fallback's size.
            hold = provider_limit.record(exc, feature=self.feature, prompt=self.prompt)
            out = estimated(f"the provider's count was refused for its usage limit "
                            f"({exc.kind}); the fallback over-estimate is used")
            out["held"] = provider_limit.said(hold)["words"]
            out["hold"] = hold
            return out
        except Exception as exc:                        # noqa: BLE001 (said, never a crash)
            kind = getattr(exc, "kind", type(exc).__name__)
            out = estimated(f"the provider's count failed ({kind}: {exc}); the fallback "
                            "over-estimate is used")
        else:
            out = {"tokens": int(got.tokens), "how": "counted", "why": "",
                   "latency_s": round(float(got.latency_s), 3)}
            self.ratio = max(self.ratio or 0.0, got.tokens / max(chars, 1))
        self._seen[digest] = out
        return dict(out)


def counter(feature: str, prompt: tuple, *, actor: str, trigger: dict = None,
            count=None) -> Counter:
    """A press's `Counter` for a context-budget selector (`nl_query.select_context`,
    `explain.budgeted`), run before `ask`: it counts only where the call itself would get as
    far as being sent (its trigger, hosted AI allowed, a background feature on, a key, a
    pinned task, a registered *prompt*); otherwise it estimates, saying why, and sends
    nothing. `ask` asks its own gates again whatever this said.

    *prompt* is ``(name, version)``, the one the call will `ask` with (C2157): two builders
    share one task (Ask in words' Metrics and Logs, `nl_query`), so the prompt is what names
    the builder here, as it is on a call's row. The Counter carries it, and a usage-limit
    refusal of its count records it."""
    pin = profiles.TASKS.get(feature) or {}
    named_prompt = f"{prompt[0]}.v{prompt[1]}"
    named = triggers.check(trigger, actor, feature)
    why = "" if named["ok"] else named["why"]
    if not why and not hosted_allowed()["allowed"]:
        why = hosted_allowed()["why"]
    if not why:
        why = _switched_off(feature, named["trigger"])
    key = "" if why else _api_key()
    if not why and not key:
        why = "no Anthropic API key is set"
    if not why and not provider_limit.rechecks(feature, named["trigger"]["kind"]):
        hold = provider_limit.holding()
        if hold:
            why = provider_limit.said(hold)["words"]
            key = ""
    if not why and not pin:
        why = f"{feature!r} is not a task profiles.TASKS pins"
    if not why:
        # The prompt, as `ask` refuses it (`prompt`): a builder whose prompt cannot be sent
        # is not counted either.
        try:
            prompts.load(*prompt)
        except prompts.PromptError as exc:
            why = str(exc)
    return Counter(pin.get("model", ""), key, allowed=not why,
                   why_not=f"not counted: {why}" if why else "", count=count, feature=feature,
                   prompt=named_prompt)


def _limit_fields(hold: dict) -> dict:
    """What a call's row keeps of the provider's workspace limit (C2084): when it was met, the
    moment the provider named (or None), when Mercury asks again, and the provider's words."""
    return {"limit": {"since": hold["since"], "until": hold.get("until"),
                      "recheck_at": hold["recheck_at"], "provider": hold.get("said") or "",
                      "call_id": hold.get("call_id") or ""}}


def _text_of(reply_body: dict) -> str:
    return "".join(b.get("text", "") for b in reply_body.get("content") or []
                   if b.get("type") == "text")


def ask(feature: str, prompt: tuple, schema_model, parts: dict, *, actor: str,
        trigger: dict = None, context: dict = None, send=None, today: str = None,
        thinking: str = None, subject: dict = None, network: str = "", count=None,
        spend_cap: dict = None, stop_if=None, model: str = None, _retried: str = "",
        _size: str = "bound") -> dict:
    """One schema-bound call of the task *feature* (the module's docstring has the order): its
    model and bounds are its pin in `profiles.TASKS`; *model* replaces the pin's model for this
    call alone only where the task offers that choice to a person's press
    (`profiles.choice_refusal`, else refused and recorded; `profiles.chosen_pin`). *context* is the
    stable prefix every call of the task shares, cached; *parts* the call's own data,
    uncached. *send* replaces the adapter (tests); *today* the UTC day the caps count.
    *thinking* (one of `profiles.THINKING`) replaces the task's for this call alone, as a
    measurement of both asks; by default the task's pin, "adaptive" when it names none. The
    row records which was sent. *subject* is what the call is about, written with it (15.14:
    the device, the alert or the query, ``{"kind", "id", "devices"}``), on every row, sent or
    refused. *trigger* is what started the call (`triggers`); a call without one is refused.
    *network* is the network the call is about (a list's folder name; "" for the
    installation's own, the connection check): with the subject, the prompt, the model and
    the requester's access scope, what makes two presses one request (C1854), and recorded on
    the row as ``network`` when named, sent or refused (C2942: History › Export lists a
    person's call under its network). *count* replaces the adapter's token count (tests), as
    *send* its send.

    *spend_cap* is the caller's own spending limit beside the installation's and the
    feature's (the operator, 2026-11-16: an incident's investigation's per-incident cap):
    ``{"name", "said", "usd", "spent", "scope", "kind"}``, *spent* a function answering
    ``{"state": "ok", "usd"}`` (what the caller's scope has spent, read inside the
    reservations' lock), *scope* the key its calls in flight are held under; judged at the
    start and live as the others are (`_capped_send`). A stream that ended on an error event
    after its output began (``stream_error``) is asked once more as a new call, through every
    gate and cap again (so only while the remaining still covers it), both calls recorded:
    the result is the second's, its ``cost_usd`` both calls', ``also_calls`` the first's id.
    A thinking call stopped at its measured bound (``max_tokens``) is asked once more the same
    way, its max_tokens what the remaining can pay (at most the model's maximum); a retry that
    stops at max_tokens set by a cap is ``budget_ran_out``, naming the cap. *stop_if*
    (``stop_if() -> why or ""``) closes a stream its caller stopped, recorded in the caller's
    words (``True``: "its caller stopped it")."""
    # Laps (the speed pass, 2026-11-17; measurement only): the gates, the request's build and
    # the provider's count (``prepare_s``, of which ``count_s``), then the send (``send_s``).
    import time as _time
    t_prep = _time.monotonic()
    # The person's choice as the caller gave it (None: the pin's), kept apart from the model
    # sent (`model` below), so a retry asks with the same choice and never the sent model as one.
    chosen = model
    prep = _prepared(feature, prompt, schema_model, parts, actor=actor, trigger=trigger,
                     context=context, thinking=thinking, subject=subject, count=count,
                     row_extra={"network": network} if network else None, chosen=chosen)
    if "refused" in prep:
        return prep["refused"]
    t_send = _time.monotonic()
    laps = {"prepare_s": round(t_send - t_prep, 1), "count_s": prep.get("count_s", 0.0)}
    row, body, model, key, told = (prep["row"], prep["body"], prep["model"], prep["key"],
                                   prep["told"])
    max_tokens, est, refuse = prep["max_tokens"], prep["est"], prep["refuse"]

    # One press, one provider request (C1854): the caps, the send and the record run once per
    # press key and once per identical request in flight; a press that joins one gets that
    # call's result, rebuilt from its row (modules/ai/presses.py).
    def spend():
        return _capped_send(feature, row, body, model, max_tokens, schema_model, key,
                            send=send, today=today, refuse=refuse, tokens=est,
                            typical=prep["typical"], recount=prep["recount"],
                            spend_cap=spend_cap, size_mode=_size, stop_if=stop_if)

    # The request's identity beside its body (presses.IDENTITY): everything that changes the
    # answer or who may see it, named here where each is known.
    from modules import identity
    from modules.ai import presses
    about = {"network": network or "", "subject": row["subject"], "prompt": row["prompt"],
             "model": model, "scope": identity.access_scope()}
    got = presses.once(feature, body, about=about, actor=actor, make=spend, refuse=refuse,
                       rebuild=lambda kept, why: _joined(row, kept, schema_model, why,
                                                         about["scope"]),
                       wait_s=press_wait_s())
    error_mid = (got.get("error") == anthropic_adapter.StreamError.kind
                 and got.get("output_began"))
    # A thinking call stopped at its measured bound (the operator, 2026-11-16): asked once more
    # with max_tokens what the remaining can pay after other calls' holds.
    at_bound = (got.get("error") == "max_tokens" and got.get("sized_kind") == "measured_bound"
                and not got.get("sized_retry"))
    if (error_mid or at_bound) and not _retried:
        # Never retried silently, never twice: a new call, its own row, judged by every cap
        # again, the first call's cost counted in the caller's own cap (`_spent_plus`).
        log.info("ai: %s's call %s %s; asked once more", feature, got.get("call_id"),
                 "ended on an error event mid-answer" if error_mid else
                 "stopped at its measured bound")
        again = ask(feature, prompt, schema_model, parts, actor=actor, trigger=trigger,
                    context=context, send=send, today=today, thinking=thinking,
                    subject=subject, network=network, count=count,
                    spend_cap=_spent_plus(spend_cap, got.get("cost_usd")), stop_if=stop_if,
                    model=chosen, _retried=got.get("call_id") or "-",
                    _size="bound" if error_mid else "remaining")
        if at_bound and again.get("error") in ("over_cap", "feature_cap"):
            # The remaining could not pay a retry at all: the first answer was cut by the
            # budget, said so, naming the cap.
            again = dict(again, error="budget_ran_out",
                         detail=f"budget ran out mid-answer: the answer stopped at its measured "
                                f"bound and its retry could not start ({again.get('detail')})")
        got = dict(again, cost_usd=float(again.get("cost_usd") or 0.0)
                   + float(got.get("cost_usd") or 0.0),
                   also_calls=[got.get("call_id") or ""] + list(again.get("also_calls") or []),
                   retried_after=got.get("detail") or "")
    if got.get("error") == "max_tokens" and got.get("sized_kind") == "cap":
        # Sized by a cap and stopped there (a first call or its retry): no budget is left to
        # ask again with, so the budget ran out, named with its cap, amount and remaining
        # (the operator's words, 2026-11-16). Sized by the model's maximum, it stays
        # max_tokens, its detail naming "the model's maximum output (128K)".
        got = dict(got, error="budget_ran_out",
                   detail=f"budget ran out mid-answer ({got.get('sized_cap')}); "
                          f"{got.get('detail')}")
    laps["send_s"] = round(_time.monotonic() - t_send, 1)
    got = dict(got, laps=laps)
    return dict(got, **told) if told else got


def _spent_plus(spend_cap, usd):
    """*spend_cap* with *usd* (a first call's recorded cost, not yet on the caller's own
    record) added to what it says was spent, so a retry's cap checks count it (the review,
    2026-11-16); None stays None."""
    if not spend_cap or not usd:
        return spend_cap
    base = spend_cap["spent"]

    def spent():
        got = base()
        if got.get("state") != "ok":
            return got
        return dict(got, usd=float(got.get("usd") or 0.0) + float(usd))

    return dict(spend_cap, spent=spent)


def request_body(feature: str, prompt: tuple, schema_model, parts: dict, *,
                 context: dict = None, thinking: str = None, kind: str = triggers.PERSON,
                 cache_ttl: str = None, model: str = None) -> dict:
    """The masked request body a call of the task *feature* sends, items 3 to 5 of the module's
    docstring: the pin, the model's profile and the pin's settings checked, the schema and the
    prompt, then the person's typed parts masked (`mask_typed`), instruction-like lines
    withheld (`injection.withhold_parts`), the body built (`build_request`), masked as it
    leaves (`redact.egress_payload`) and refused while a stored secret is still in it. **The
    one home of what is sent:** `_prepared` (every call and batched request) builds its body
    here, and so does AI troubleshooting's preview (`fixit_troubleshoot.preview`), so the
    preview cannot drift from what a press sends. *kind* is the trigger's kind (a person's
    single press is sent without the cache mark, C2261, but a task of `CACHED_PRESSES`'s);
    *cache_ttl* a batched request's TTL.
    *model*, a person's choice of model for this call (`ask`), replaces the pin's model and,
    where that model cannot send it, its thinking (`profiles.chosen_pin`), or is refused
    (``model_choice``, `profiles.choice_refusal`).

    ``{"row", "told"}`` and either ``{"refused": (kind, detail)}`` or ``{"body", "model",
    "max_tokens", "pin", "profile"}``: *row* the fields the call's row gains (the thinking
    sent, the schema, the prompt's sha256, what was masked and withheld, the request), *told*
    what every result says from there on. Reads the pin, the prompt file and the values
    Mercury keeps secret (to mask them, never returned); asks no provider, reads no API key and
    records nothing."""
    from modules import redact

    row, told = {}, {}
    out = {"row": row, "told": told}

    def refused(kind_, detail):
        return dict(out, refused=(kind_, detail))

    pin = profiles.TASKS.get(feature) or {}
    if not pin:
        return refused("unknown_task", f"{feature!r} is not a task profiles.TASKS pins; "
                       f"known: {', '.join(sorted(profiles.TASKS))}")
    if model is not None:
        why = profiles.choice_refusal(feature, model, kind == triggers.PERSON)
        if why:
            return refused("model_choice", f"{why}; nothing was sent")
        if model != pin["model"]:
            # The pin's own model is no choice: sent and recorded exactly as the pin.
            pin = profiles.chosen_pin(feature, model)
            row["model_chosen"] = model
    model = pin.get("model", "")
    if feature not in TYPED_PARTS:
        return refused("typed_undeclared", f"{feature!r} names no typed parts in "
                       "gateway.TYPED_PARTS: which of its data a person typed is not known, so "
                       "it could not be masked and said; nothing was sent")
    max_tokens = int(pin["max_tokens"])
    try:
        profile = profiles.profile(model)
    except KeyError as exc:
        return refused("unknown_model", str(exc))
    if profile["provider"] != profiles.ANTHROPIC:
        return refused("unknown_model", f"{model} is not served by the Anthropic adapter")
    # The request's settings are the pin file's; a measurement's *thinking* replaces its one.
    asked = dict(pin, thinking=thinking) if thinking is not None else pin
    mode = asked["thinking"]                    # every pin names it (profiles.PIN_KEYS)
    row["thinking"] = mode
    if mode not in profiles.THINKING:
        return refused("thinking", f"thinking {mode!r} is not one of "
                       f"{', '.join(profiles.THINKING)}; nothing was sent")
    if mode == "off" and not profile.get("thinking_off"):
        return refused("thinking", f"{model}'s profile names no way to turn thinking off; "
                       "nothing was sent")
    temperature = asked["temperature"]
    if temperature is not None and temperature not in profile.get("temperatures", ()):
        return refused("temperature", f"the pin's temperature {temperature!r} is not one "
                       f"{model} takes ({profile.get('temperatures') or 'none'}); nothing "
                       "was sent")
    ident = getattr(schema_model, "__ai_schema__", None)
    if ident is None or schemas.REGISTRY.get(ident) is not schema_model:
        return refused("schema", f"{getattr(schema_model, '__name__', schema_model)} is not "
                       "a registered AI schema")
    row["schema"] = f"{ident[0]}.v{ident[1]}"
    try:
        prompt_file = prompts.load(*prompt)
    except prompts.PromptError as exc:
        return refused("prompt", str(exc))
    row["prompt_sha256"] = prompt_file["sha256"]

    values = redact.known_secret_values()
    # What a person typed, masked here, once, for every entry point (C1845), and what was
    # masked said to them; then the whole request masked as it leaves.
    typed = mask_typed(parts, TYPED_PARTS[feature], values)
    said = typed_said(typed["masked"])
    if said:
        row["typed_masked"] = said
        told["typed_masked"] = said
    # Instruction-like lines in the retrieved data, never the person's own words, withheld
    # from the request and said on the row and every result from here on (C2271; IBN_DESIGN
    # 13 item 5: flagging, never relied on for security).
    from modules.ai import injection
    held = injection.withhold_parts(typed["parts"], skip=TYPED_PARTS[feature])
    if held["withheld"]:
        row["withheld"] = held["withheld"]
        told["withheld"] = held["withheld"]
    # A call's request is built as it always was; only a batched one names its TTL. A person's
    # single press is sent without the cache mark (C2261, the operator, 2026-11-01): presses
    # come minutes apart, so the prefix each wrote went unread; a batch, an evaluation and a
    # background feature's calls share their prefix and keep it, and so do the presses of
    # `CACHED_PRESSES` (an investigation's; the toolbar assistant's since the cost diet of
    # 2026-11-29, C2261 amended for it).
    ttl = {"cache_ttl": cache_ttl} if cache_ttl else {}
    marked = bool(cache_ttl) or kind != triggers.PERSON or feature in CACHED_PRESSES
    from modules import display_names
    try:
        body = redact.egress_payload(build_request(prompt_file, schema_model, held["parts"],
                                                   asked, context=context, profile=profile,
                                                   cache=marked,
                                                   volatile=PER_REQUEST_CONTEXT.get(feature, ()),
                                                   **ttl),
                                     values)
    except display_names.LabelKeyMissing as exc:
        # A person in the request and no label key to name them by (C3458): refused, never
        # sent with the address in it, and never a key made here (a preview builds this body).
        return refused(LABEL_KEY_REFUSAL, str(exc))
    leaked = redact.contains_known_secret(body)
    if leaked:
        return refused("unmasked_secret", "a stored secret is still in the request after "
                       f"masking ({', '.join(leaked)}); nothing was sent")
    row["request"] = body
    return dict(out, body=body, model=model, max_tokens=max_tokens, pin=pin, profile=profile)


def _prepared(feature: str, prompt: tuple, schema_model, parts: dict, *, actor: str,
              trigger: dict = None, context: dict = None, thinking: str = None,
              subject: dict = None, count=None, cache_ttl: str = None,
              row_extra: dict = None, chosen: str = None) -> dict:
    """`ask`'s gates and its request, items 0 to 5 of the module's docstring, the one code path
    `ask` and `ask_batch` share, so a batched request is built, masked, counted and bounded
    exactly as a call is: ``{"refused": <ask's refusal, recorded>}``, or ``{"row", "body",
    "model", "max_tokens", "key", "told", "est", "refuse"}`` (the masked body, the prompt's
    tokens, and the refusal that records the call's row). *cache_ttl* is the cached prefix's
    TTL (`build_request`: none for a call, ``"1h"`` for a batched request); *row_extra* is
    written on the row before anything is recorded (a batched request's ``batch``)."""
    call_id = calls.new_id()
    pin = profiles.TASKS.get(feature) or {}
    model = pin.get("model", "")
    # No verdict here: every path that records the row sets its own (a refusal's kind,
    # `_answered`'s, or "ok").
    row = {"id": call_id, "feature": feature, "actor": actor, "model": model,
           "prompt": f"{prompt[0]}.v{prompt[1]}", "schema": "", "detail": "", "cost_usd": 0.0,
           "subject": dict(subject or {}), **dict(row_extra or {})}
    # What was masked of the person's own words, once masked (C1845): on every result from
    # there on, as on the row.
    told = {}

    def refuse(kind, detail, **extra):
        out = calls.record(dict(row, verdict=kind, detail=detail, **extra))
        log.info("ai: %s refused for %s: %s", feature, kind, detail)
        return {"ok": False, "error": kind, "detail": detail, "call_id": call_id,
                "recorded": out.get("recorded", False), **told, **count_of(row)}

    def refused(kind, detail, **extra):
        return {"refused": refuse(kind, detail, **extra)}

    named = triggers.check(trigger, actor, feature)
    row["trigger"] = named["trigger"]
    if not named["ok"]:
        return refused("trigger", named["why"])
    hosted = hosted_allowed()
    if not hosted["allowed"]:
        return refused("ai_off", hosted["why"])
    off = _switched_off(feature, named["trigger"])
    if off:
        return refused("feature_off", off)
    key = _api_key()
    if not key:
        return refused("no_key", "no Anthropic API key is set (Settings: a person types it)")
    # The provider's workspace usage limit, held from its refusal (C2084): refused here, in the
    # same words, without asking the provider, but for the AI card's Test (the re-check).
    if not provider_limit.rechecks(feature, named["trigger"]["kind"]):
        hold = provider_limit.holding()
        if hold:
            return refused(provider_limit.KIND, provider_limit.said(hold)["words"],
                           **_limit_fields(hold))
    built = request_body(feature, prompt, schema_model, parts, context=context,
                         thinking=thinking, kind=named["trigger"]["kind"], cache_ttl=cache_ttl,
                         model=chosen)
    row.update(built["row"])
    told.update(built["told"])
    if "refused" in built:
        return refused(*built["refused"])
    body, max_tokens = built["body"], built["max_tokens"]
    profile = built["profile"]
    # The model sent: the pin's, or the person's choice (`request_body`), counted, capped and
    # recorded as itself from here on.
    model = row["model"] = built["model"]

    # The prompt's size (C1898): the provider's count of the masked request, every gate above
    # passed; the fallback over-estimate when the count is not had, said. Both on the row. A
    # task in `COUNTED_ONLY_OVER` is counted only when the over-estimate is over the room the
    # window leaves for the largest answer (`profiles.prompt_room`), or when its text is not
    # mostly ASCII (`NON_ASCII_MOST`), where the estimate may be under; and again, counted,
    # when the caps would refuse it on the estimate (`recount`, `_capped_send`).
    skip = feature in COUNTED_ONLY_OVER and _ascii_enough(body)
    counter_ = Counter(model, key, count=count, feature=feature, prompt=row["prompt"])
    import time as _time
    t_count = _time.monotonic()
    measured = counter_.measure(body, masked=True,
                                budget=profiles.prompt_room(feature) if skip else None)
    count_s = round(_time.monotonic() - t_count, 1)
    if measured.get("held"):
        # The count met the provider's usage limit (C2096): refused for it, as a send's
        # refusal would be, never judged by the fallback's size.
        return refused(provider_limit.KIND, measured["held"],
                       **_limit_fields(measured["hold"]))

    def keep(got):
        row["prompt_tokens"] = got["tokens"]
        # The request's characters beside its tokens (C3890): what a caller's own fit
        # measures, so a counted request gives that run's characters a token.
        row["prompt_count"] = dict({k: v for k, v in got.items() if k != "tokens"},
                                   chars=len(json.dumps(body, ensure_ascii=False)))
        return got["tokens"]

    est = keep(measured)

    def recount():
        """The provider's count of a prompt the caps were judging by the fallback
        over-estimate (skipped as within the window): the counted tokens, kept on the row, or
        None when it was counted already or the count is not had."""
        if not skip or row["prompt_count"].get("how") == "counted":
            return None
        again = counter_.measure(body, masked=True)
        return keep(again) if again.get("how") == "counted" else None

    how = ("counted by the provider" if measured["how"] == "counted" else
           f"by the fallback estimate, {CHARS_PER_TOKEN} characters a token "
           f"({measured['why']})")
    # The only size bound (the operator, 2026-11-16): the model's context window, the prompt
    # with the task's typical answer inside it.
    window = profiles.context_window(model)
    typical = background.typical_output(feature)
    bound = max(0, window - int(typical["tokens"]))
    row["prompt_bound"] = bound
    if est > bound:
        return refused("prompt_too_long", f"this prompt is {est:,} tokens ({how}); with the "
                       f"task's typical answer of {int(typical['tokens']):,} tokens "
                       f"({typical['basis']}) it is over {model}'s context window of "
                       f"{window:,} tokens ({profiles.LIMITS_SOURCE}): the prompt may be at "
                       f"most {bound:,}; nothing was sent")
    return {"row": row, "body": body, "model": model, "max_tokens": max_tokens, "key": key,
            "told": told, "est": est, "refuse": refuse, "recount": recount,
            "typical": typical, "count_s": count_s}


#: Added to the adapter's worst case for a press's wait: the caps' read and the record's write
#: around the send (an allowance, not measured).
PRESS_MARGIN_S = 15.0


def send_bound_s() -> float:
    """One call's longest time in the adapter WITHOUT a sign of life: each attempt's connect
    and idle bounds, every retry and the longest wait between them, 65 s x 3 + 20 s x 2 =
    235 s (from anthropic_adapter.TIMEOUT, its read bound the stream's idle bound, MAX_RETRIES
    and MAX_WAIT_S). A streamed answer has no whole bound (the operator, 2026-11-16): its
    reservation is kept alive by its live checks (`LIVE_EVERY_S`), so this bounds only a call
    whose process died. Derived from the adapter's bounds, not measured."""
    a = anthropic_adapter
    return (a.TIMEOUT[0] + a.TIMEOUT[1]) * (a.MAX_RETRIES + 1) + a.MAX_WAIT_S * a.MAX_RETRIES


def press_wait_s() -> float:
    """How long a press waits on an identical call in flight (`presses.once`): one call's
    longest time in the adapter (`send_bound_s`, 235 s), and `PRESS_MARGIN_S`."""
    return send_bound_s() + PRESS_MARGIN_S


#: A reservation's life over one call's longest time in the adapter (CLAUDE.md: a bound is
#: about 2.5x the time it covers).
RESERVATION_FACTOR = 2.5


def reservation_ttl_s() -> float:
    """How long a call's reservation against the caps lives unsettled (C2039,
    `reservations`): `RESERVATION_FACTOR` times one call's longest time in the adapter
    (`send_bound_s`, 235 s, derived from the adapter's bounds, not measured), 587.5 s. A live
    call is settled long before; only a process that died leaves one to expire. Its cost: a
    dead process's worst case is held against the caps for at most this long."""
    return RESERVATION_FACTOR * send_bound_s()


def from_row(row: dict, schema_model) -> dict:
    """A recorded call's result as `ask` returned it (a joined press's, C1854): its output
    validated again by its schema, as JSON as the answer was (a strict schema takes an enum's
    value only from JSON), or its refusal's kind and words."""
    out = {"call_id": row.get("id", ""), "cost_usd": float(row.get("cost_usd") or 0.0)}
    if row.get("verdict") == "ok":
        return dict(out, ok=True, output=schema_model.model_validate_json(
            json.dumps(row.get("output") or {})))
    return dict(out, ok=False, error=row.get("verdict") or "unknown",
                detail=row.get("detail") or "")


def _joined(row: dict, kept: dict, schema_model, why: str, scope: str) -> dict:
    """A press that joined the call *kept* (C1854): its own row in the record of AI calls,
    attributed to its actor (this press's *row*, without a request: none was sent), verdict
    ``joined``, cost 0, ``joined`` the call's id and *why*, its access *scope*; and the call's
    result (`from_row`), ``recorded`` whether this row was kept."""
    own = {k: v for k, v in row.items() if k != "request"}
    out = calls.record(dict(own, verdict=calls.JOINED, cost_usd=0.0, joined=kept["id"],
                            scope=scope, detail=f"joined call {kept['id']}: {why}"))
    # The joined call's measured prompt too (`count_of`, C3890), so a joiner gets exactly what
    # the press it joined got.
    return dict(from_row(kept, schema_model), recorded=out.get("recorded", False),
                **count_of(kept))


#: The live cap check's cadence (the operator, 2026-11-16: "the cap is enforced live"): a
#: streaming call checks its running cost against every applicable cap, under the
#: reservations' lock, on its first event, then each time its output grows by its STEP, and
#: at least every `LIVE_EVERY_S` (which also keeps its reservation alive, far inside
#: `reservation_ttl_s`'s 587 s). The step is `LIVE_STEP_TOKENS` far from a cap and half of
#: what the tightest cap's remaining can still pay for near one, so checks come closer as the
#: remaining shrinks and the cap is never passed between two of them. Far from a cap that is
#: one locked write of a small file a thousand tokens (about every 15 s at the 60-80 tokens a
#: second Sonnet streams, reasoned, not measured on this host), cheap beside the model's own
#: time.
LIVE_STEP_TOKENS = 1000
LIVE_EVERY_S = 15.0
#: The slack past a check one event may carry (a delta's tokens arrive in one event, so the
#: count can overshoot the step by at most one event's): REASONED, not measured, a text or
#: thinking delta carries a few tokens; 200 is generous. A call whose tightest remaining,
#: after its running cost, is under this aborts. The headroom each check leaves for the tokens
#: before the next is therefore (step + slack) tokens at the output rate.
LIVE_SLACK_TOKENS = 200


def start_room() -> float:
    """What a thinking call sized by a cap leaves unheld for another start (C3898, the
    operator, 2026-11-17: "record 'leave room for one start' as the intended fix"): the
    largest MEASURED typical cost per call among the AI tasks (`background.measured_cost`), 0
    when none is measured (an unmeasured task's stand-in is its worst case, no typical one)."""
    most = 0.0
    for name in profiles.TASKS:
        try:
            got = background.measured_cost(name)
        except Exception as exc:                          # noqa: BLE001 (that task left out)
            log.info("gateway: %s's typical cost could not be read: %s", name, exc)
            continue
        if got.get("measured"):
            most = max(most, float(got.get("usd_per_call") or 0.0))
    return most


def cap_sized_tokens(remaining: float, prompt_usd: float, rate: float, typical_tokens: int,
                     room: float) -> tuple:
    """``(tokens, roomed)``: the output tokens a thinking call sized by its tightest cap may
    ask for. *room* (`start_room`) is left unheld whenever what remains after it still pays
    this call's own typical answer (*typical_tokens*), so the next start fits too (*roomed*
    True); otherwise the whole *remaining*, as before (C3898). Each answer that stops at its
    max_tokens is said "budget ran out mid-answer", naming the cap."""
    whole = int((remaining - prompt_usd) / rate)
    if room > 0:
        kept = int((remaining - prompt_usd - room) / rate)
        if kept >= typical_tokens:
            return kept, True
    return whole, False


def asked_tokens(model: str, prompt_tokens: int, bound: dict = None, *,
                 visible: bool = False, feature: str = "") -> tuple:
    """THE max_tokens a request asks before any cap, ``(tokens, kind, by)``: the model's
    maximum output inside what its context window leaves after *prompt_tokens*, then, for a
    thinking call, its task's *bound* (`background.output_bound`) where that is smaller, except
    for a task of `UNCAPPED` (*feature*), which asks the model's maximum always. A press's
    sizing (`_capped_send`, where a thinking call is cut further to what the tightest
    cap can pay) and a batched request's (`ask_batch`; ruling 13, the operator, 2026-11-18:
    "Size batched evaluations to the model's maximum"), one code path. *visible*: a
    visible-output call's words for the window."""
    window = profiles.context_window(model)
    most = profiles.max_output(model)
    top = max(1, min(most, window - int(prompt_tokens)))
    kind = "model"
    by = (f"the model's maximum output ({most // 1000}K)" if top == most else
          f"what {model}'s context window ({window:,}) leaves after the prompt" if visible
          else f"what {model}'s context window leaves")
    if bound and int(bound["tokens"]) < top and feature not in UNCAPPED:
        top = int(bound["tokens"])
        kind = "fixed_bound" if bound.get("fixed") else "measured_bound"
        by = f"its {'fixed' if bound.get('fixed') else 'measured'} bound ({bound['basis']})"
    return top, kind, by


def _takes_progress(send) -> bool:
    """Whether a supplied *send* takes the adapter's ``progress`` hook (a parameter of that name
    or ``**kwargs``), so a test's stream reaches the live cap check as the adapter's does
    (C4082); a two-argument send is called as before."""
    import inspect

    try:
        params = inspect.signature(send).parameters.values()
    except (TypeError, ValueError):
        return False
    return any(p.name == "progress" or p.kind is inspect.Parameter.VAR_KEYWORD for p in params)


def _capped_send(feature, row, body, model, max_tokens, schema_model, key, *, send, today,
                 refuse, tokens=None, typical=None, recount=None, spend_cap=None,
                 size_mode: str = "bound", stop_if=None) -> dict:
    """The part of `ask` that spends (the module's docstring, item 6; the operator,
    2026-11-16): the call's **hold** (its counted prompt priced as cache writes, plus its
    task's typical output, `background.typical_output`) judged against every applicable cap's
    remaining, counting every other call's hold or live spend, and reserved, under the
    reservations' one lock across threads and processes (C2039); **max_tokens the model's
    maximum** (inside the context window); the send, streamed, its **running cost checked live**
    against the same caps (`LIVE_STEP_TOKENS`, `reservations.live_check`) and the stream closed the
    moment the next tokens could pass one ("budget ran out mid-answer", never parsed); the
    answer checked and recorded; the reservation settled once the row is recorded, whatever
    the outcome. *spend_cap* is the caller's own cap (`ask`). A call with thinking on is sized
    by its measured bound instead (`output_bound`, its hold its whole max_tokens; *size_mode*
    "remaining" on its one retry, `ask`). *stop_if* (``stop_if() -> why or ""``) closes the
    stream when its caller stopped it, said in the caller's words."""
    import time as _time

    from modules.ai import reservations

    cap = caps(feature)
    # No day cap (an admin's choice) is said in every cap refusal, so nobody reads one as the
    # day cap's.
    uncapped = "" if cap["per_day"] is not None else f"; {NO_DAY_CAP_WORDS}"
    # The cap's day: its midnight the stated boundary's (calls.today; UTC by default), from a
    # clock asked for UTC by name (never a local time read by default).
    day = today or calls.today()
    trig = row["trigger"]
    is_background = trig["kind"] == triggers.BACKGROUND
    # A person's call that counts for a feature (C3751, a turn-on catch-up's) is held to that
    # feature's day and month caps as a background call is (Gate 2's review: each call of the
    # investigation, its second included, never only the start's plan).
    counted, counted_net = triggers.counted_feature(trig)
    capped_as = (trig if is_background else
                 {"feature": counted, "network": counted_net} if counted else None)
    typical = typical or background.typical_output(feature)
    typ = int(typical["tokens"])
    scope = str((spend_cap or {}).get("scope") or "")
    size = {"tokens": int(tokens if tokens is not None else prompt_tokens(body))}

    def priced():
        """``(prompt_usd, output_rate, rates)``: the prompt priced conservatively, every token
        at the cache-write rate of its length's tier, and one output token's price."""
        rates = profiles.prices_for(model, size["tokens"])
        return (size["tokens"] * rates["cache_write"] / 1_000_000,
                rates["output"] / 1_000_000, rates)

    def left(held):
        """Every applicable cap's remaining against *held* (the other calls' holds or live
        spend), ``[{"kind", "cap_kind", "name", "cap", "spent", "held", "calls",
        "remaining"}]``, or a refusal ``{"kind", "why", ...}`` when one cannot be read."""
        out = []
        spent = calls.spent_usd(day)
        if spent["state"] == "unreadable":
            return {"kind": "over_cap", "why": "the record of AI calls cannot be read, so "
                    f"today's spend is unknown ({spent['error']}){uncapped}; nothing was sent"}
        # A call whose row the record's spend counts is left out of what is in flight for the
        # caps read from the record, the day's and the feature's (C2054); a caller's own cap
        # reads its own spend, which has no row yet, so it keeps every reservation. A spend
        # naming no rows leaves every reservation in, the safe side.
        counted = reservations.uncounted(held, spent.get("ids", ()))
        if cap["per_day"] is not None:
            flying = reservations.in_flight(counted)
            # Each cap says how it clears and where it is changed (C3873; the correctness
            # review's test audit, half 1 row 11, restored what e4e09698 dropped).
            out.append({"kind": "over_cap", "cap_kind": "installation day",
                        "clears": ("it stops until the day ends or an admin raises the cap in "
                                   "Settings › AI"),
                        "name": "the installation's day cap", "cap": float(cap["per_day"]),
                        "spent": float(spent["usd"]), "held": flying["usd"],
                        "calls": flying["calls"],
                        "remaining": float(cap["per_day"]) - spent["usd"] - flying["usd"]})
        if capped_as:
            got = background.remaining(capped_as, day, reservations.in_flight(
                counted, feature=capped_as["feature"], network=capped_as["network"]))
            if "kind" in got:
                return {"kind": got["kind"], "why": got["why"], "cap_kind": got["cap"]}
            for which in ("day", "month"):
                r = got[which]
                out.append({"kind": "feature_cap", "cap_kind": which,
                            "clears": (f"it stops until the {which} ends or an admin raises "
                                       "the cap in Settings › AI"),
                            "name": f"{r['name']}'s {which} cap on {r['network']}",
                            "cap": r["cap"], "spent": r["spent"], "held": r["held"],
                            "calls": r["calls"], "remaining": r["cap"] - r["spent"] - r["held"]})
        if spend_cap:
            own = spend_cap["spent"]()
            if own.get("state") != "ok":
                return {"kind": "over_cap", "cap_kind": spend_cap.get("kind") or "own",
                        "why": f"{spend_cap['name']}: its spend is not known "
                               f"({own.get('error')}); nothing was sent"}
            flying = reservations.in_flight(held, scope=scope)
            out.append({"kind": "over_cap", "cap_kind": spend_cap.get("kind") or "own",
                        "name": spend_cap.get("said") or spend_cap["name"],
                        "cap": float(spend_cap["usd"]), "spent": float(own["usd"]),
                        "held": flying["usd"], "calls": flying["calls"],
                        "remaining": float(spend_cap["usd"]) - float(own["usd"])
                        - flying["usd"]})
        return sorted(out, key=lambda c: c["remaining"])

    # A call with thinking on (the operator, 2026-11-16: thinking streams no countable text and
    # its count arrives only at the end, so the live cap cannot see it): its max_tokens is the
    # smallest of the model's maximum, what the context window leaves, its task's measured
    # bound (`background.output_bound`; on a retry, `size_mode` "remaining", none) and what the
    # tightest remaining cap can pay after other calls' holds; its hold is its counted prompt
    # plus that max_tokens at the output rate. A visible-output call keeps the live abort.
    thinking = row.get("thinking") != "off"
    # A person's choice of another model than the pin (`model_chosen`): the task's measured
    # bound is its pin's calls' (another model, thinking off), so none applies; it is sized as a
    # retry is, the model's maximum within what the caps can pay (the review, 2026-11-28).
    bound = (background.output_bound(feature)
             if thinking and size_mode != "remaining" and not row.get("model_chosen")
             else None)
    # Read once, outside the reservations' lock (each task's measured cost may be a records
    # read): what a cap-sized call leaves for another start (C3898).
    room = start_room() if thinking else 0.0
    sized = {}

    def judge(held):
        """Inside the reservations' lock: refused only when the tightest remaining cannot
        cover this call's counted prompt plus its typical output; a thinking call's max_tokens
        sized here, under the same lock (`sized`)."""
        caps_left = left(held)
        if isinstance(caps_left, dict):
            return caps_left
        prompt_usd, rate, _ = priced()
        need = prompt_usd + typ * rate
        for c in caps_left:
            if need > c["remaining"]:
                return {"kind": c["kind"], "cap_kind": c["cap_kind"], "hold_usd": need, "why": (
                    f"{c['name']} {_usd(c['cap'])}: spent {_usd(c['spent'])} plus "
                    f"{_usd(c['held'])} held by {c['calls']} call(s) in flight leaves "
                    f"{_usd(max(0.0, c['remaining']))}, under this call's counted prompt "
                    f"({_usd(prompt_usd)}, {size['tokens']:,} tokens, each priced as a cache "
                    f"write) plus its typical answer ({typ:,} tokens, {_usd(typ * rate)}; "
                    f"{typical['basis']}), {_usd(need)}{uncapped}"
                    + (f"; {c['clears']}" if c.get("clears") else "")
                    + "; nothing was sent")}
        if not thinking:
            return None
        top, kind, by = asked_tokens(model, size["tokens"], bound, feature=feature)
        tight = None
        cap_words = ""
        if kind == "fixed_bound":
            # C4061: a fixed bound is never shrunk, so its whole hold (the prompt plus the
            # bound, not the typical answer the start rule judged) must fit every cap's
            # remaining, or the call is refused: never a cap passed by up to its bound.
            whole = prompt_usd + top * rate
            for c in caps_left:
                if whole > c["remaining"]:
                    return {"kind": c["kind"], "cap_kind": c["cap_kind"], "hold_usd": whole,
                            "why": (
                        f"{c['name']} {_usd(c['cap'])}: spent {_usd(c['spent'])} plus "
                        f"{_usd(c['held'])} held by {c['calls']} call(s) in flight leaves "
                        f"{_usd(max(0.0, c['remaining']))}, under this call's counted prompt "
                        f"({_usd(prompt_usd)}) plus {by} ({top:,} tokens, "
                        f"{_usd(top * rate)}), {_usd(whole)}, which is never cut"
                        + (f"; {c['clears']}" if c.get("clears") else "")
                        + "; nothing was sent")}
        if caps_left and kind != "fixed_bound":
            # A fixed bound is never shrunk by a cap: its start rule already holds it.
            c = caps_left[0]
            afford, roomed = cap_sized_tokens(c["remaining"], prompt_usd, rate, typ, room)
            if afford < top:
                top, kind, tight = max(1, afford), "cap", c
                cap_words = (f"{c['name']}, {_usd(c['cap'])}, "
                             f"{_usd(max(0.0, c['remaining']))} remaining after other calls' "
                             "holds" + (f", less {_usd(room)} left for another start"
                                        if roomed else ""))
                by = f"what {cap_words} can pay"
        sized.clear()
        sized.update(max_tokens=top, kind=kind, by=by, cap=tight, cap_words=cap_words)
        return {"usd": prompt_usd + top * rate}

    ttl = reservation_ttl_s()
    # A background call's reservation names its background feature and network (what its own
    # caps count, `reservations.in_flight`); a person's call that counts for a feature (C3751,
    # a turn-on catch-up) names that feature and network, counted; a person's or an
    # evaluation's otherwise, its task. A caller's own cap's calls carry its scope.
    counts = bool(counted) and not is_background

    def hold_now():
        prompt_usd, rate, _ = priced()
        return prompt_usd + typ * rate

    def reserve():
        return reservations.reserve(row["id"], hold_now(), judge=judge, ttl_s=ttl,
                                    feature=counted if counted else feature,
                                    network=counted_net if counted else "",
                                    background=is_background, day=day, counts=counts,
                                    scope=scope)

    held = reserve()
    if not held["ok"] and recount is not None:
        # Judged by the fallback over-estimate (the count skipped as within the window): the
        # provider's count asked, and the hold judged again by it, once.
        n = recount()
        if n is not None:
            size["tokens"] = int(n)
            held = reserve()
    if not held["ok"]:
        said = dict(held["refusal"])
        return refuse(said.pop("kind"), said.pop("why"), **said)
    prompt_usd, rate, _rates = priced()
    if thinking:
        max_tokens, max_kind, max_by = sized["max_tokens"], sized["kind"], sized["by"]
        hold_usd = prompt_usd + max_tokens * rate
    else:
        # A visible-output call: max_tokens the model's maximum, inside what the context
        # window leaves; the cap is enforced live (`progress`).
        max_tokens, max_kind, max_by = asked_tokens(model, size["tokens"], visible=True,
                                                    feature=feature)
        hold_usd = hold_now()
    body["max_tokens"] = max_tokens
    row["sized"] = {"max_tokens": max_tokens, "by": max_by, "kind": max_kind,
                    "cap_words": sized.get("cap_words") or "" if thinking else "",
                    "thinking": thinking, "retry": size_mode == "remaining",
                    "hold_usd": round(hold_usd, 6),
                    "prompt_tokens": size["tokens"], "prompt_usd": round(prompt_usd, 6),
                    "typical_output": typ, "typical_basis": typical["basis"],
                    **({"bound_basis": bound["basis"]} if bound else {}),
                    "pricing": "every prompt token at the cache-write rate of its tier "
                               "until the stream reports its input, cache-read and "
                               "cache-write tokens, then as reported"}
    # The live check (`LIVE_STEP_TOKENS`): what the stream's running cost is held at, and
    # why it was stopped.
    state = {"next": 0, "at": None, "usd": hold_usd, "stopped": None, "abort_kind": ""}

    def prompt_cost(lv):
        """The prompt's cost as the stream reported it (``message_start``'s input, cache-read
        and cache-write tokens), or the conservative price before it arrives."""
        usage = lv.get("usage") or {}
        inp = int(usage.get("input_tokens") or 0)
        cw = int(usage.get("cache_creation_input_tokens") or 0)
        cr = int(usage.get("cache_read_input_tokens") or 0)
        if inp + cw + cr:
            return profiles.cost_usd(model, inp, 0, cache_write_tokens=cw,
                                     cache_read_tokens=cr)
        return prompt_usd

    def progress(lv):
        """The adapter's after-each-event hook: ``""`` to go on, else why to stop."""
        now_ = _time.monotonic()
        out_n = int(lv.get("output_tokens") or 0)
        if state["at"] is not None and out_n < state["next"] \
                and now_ - state["at"] < LIVE_EVERY_S:
            return ""
        state["at"] = now_
        why = stop_if() if stop_if is not None else ""
        if why:
            # Its caller stopped it (the review, 2026-11-16): the stream is closed at once,
            # recorded partial, in the caller's words (C4324: a person's Stop is never a
            # watchdog's); a caller that names none is said as such, never given a cause.
            state["abort_kind"] = "job_stopped"
            said = why.strip() if isinstance(why, str) and why.strip() else \
                "its caller stopped it"
            return f"{said}, so the stream was closed"
        paid = prompt_cost(lv)
        running = paid + out_n * rate
        # The hold re-priced from what the stream reported (a cached pass holds what it costs).
        hold = paid + (max_tokens if thinking else typ) * rate
        slack = min(LIVE_SLACK_TOKENS, max(1, typ))

        def judge_live(others):
            if thinking:
                # Held at its whole max_tokens from the start: nothing to abort live. Checked at
                # the same cadence as a visible call (every `LIVE_STEP_TOKENS` or
                # `LIVE_EVERY_S`, the job-stop check with it), never on every event.
                state["next"] = out_n + LIVE_STEP_TOKENS
                state["usd"] = max(hold, running)
                return {"usd": running, "hold": hold}
            caps_left = left(others)
            if isinstance(caps_left, dict):
                return {"stop": caps_left["why"]}
            step = LIVE_STEP_TOKENS
            for c in caps_left:
                room = c["remaining"] - running
                if room < slack * rate:
                    state["stopped"] = dict(c, running_usd=running, output_tokens=out_n,
                                            how=lv.get("how") or "estimated")
                    return {"stop": (
                        f"budget ran out mid-answer ({c['name']}, {_usd(c['cap'])}, "
                        f"{_usd(max(0.0, c['remaining']))} remained after {_usd(c['spent'])} "
                        f"spent and {_usd(c['held'])} held by {c['calls']} other call(s)): "
                        f"its running cost {_usd(running)} at about {out_n:,} output tokens "
                        f"({lv.get('how') or 'estimated'}) left under {slack:,} tokens' room, "
                        "so the stream was closed")}
                step = min(step, max(1, int(room / rate / 2) - slack))
            state["next"] = out_n + step
            state["usd"] = max(hold, running + (step + slack) * rate)
            return {"usd": running + (step + slack) * rate, "hold": hold}

        return reservations.live_check(row["id"], judge=judge_live, ttl_s=ttl)

    recorded = False
    # The verdict and cost of the row the record was asked to take (C2047): a refused row's
    # reservation is kept as unrecorded, holding that cost, never left to expire.
    counted = ("exception", state["usd"])
    try:
        sent_at = provider_limit.clock()
        try:
            reply = (anthropic_adapter.send(body, key, progress=progress) if send is None
                     else send(body, key, progress=progress) if _takes_progress(send)
                     else send(body, key))
        except anthropic_adapter.StreamFailed as exc:
            out = _broken(row, exc, model, prompt_usd, rate, state)
        except anthropic_adapter.WorkspaceLimit as exc:
            # The workspace's usage limit (C2084): held, so every later call is refused here
            # without asking the provider, and said in the words every screen uses.
            hold = provider_limit.record(exc, call_id=row["id"], feature=feature)
            out = refuse(exc.kind, provider_limit.said(hold)["words"], attempts=exc.attempts,
                         ratelimit=exc.headers, **_limit_fields(hold))
        except anthropic_adapter.AdapterError as exc:
            out = refuse(exc.kind, str(exc), attempts=exc.attempts, ratelimit=exc.headers,
                         **_retried(exc))
        else:
            out = _received(row, reply, model, max_tokens, schema_model)
            # The provider answered, so its workspace limit (if one was held from before this
            # call was sent) no longer holds (C2084).
            provider_limit.clear(sent_at, call_id=row["id"])
        recorded = bool(out.get("recorded"))
        # A refusal's row (the adapter's kinds) costs what the row holds (nothing billed); an
        # answer's, its actual cost.
        counted = (out.get("error") or "ok",
                   float(out["cost_usd"]) if "cost_usd" in out else float(row["cost_usd"]))
        return out
    except BaseException as exc:
        # Not one of the adapter's kinds, nor an answer the gateway reads: whether the provider
        # billed it is unknown, so what the call was last held at (its hold, or its running
        # cost and headroom at its last live check) is what the record counts.
        most = float(state["usd"])
        counted = ("exception", most)
        got = calls.record(dict(row, verdict="exception", cost_usd=most, worst_usd=most,
                                cost_known=False,
                                detail=f"the call raised {type(exc).__name__} after it was "
                                       "reserved; whether the provider billed it is unknown, "
                                       f"so what it was last held at, {_usd(most)}, is counted"))
        recorded = bool(got.get("recorded"))
        raise
    finally:
        # Settled once its row is in the record: until then the reservation is what counts
        # it. A row the record refused keeps the reservation, unexpiring, holding its cost,
        # until the record takes the row again (C2047, `reservations.hold_unrecorded`).
        if recorded:
            reservations.settle(row["id"], ttl)
        else:
            reservations.hold_unrecorded(row["id"], [reservations.late_row(
                row, verdict=counted[0], cost_usd=counted[1])], ttl)


def _retried(source) -> dict:
    """C1987: the adapter's retries before this answer or error (``[{"why", "wait_s"}]``), and
    whether one of them resent a request the provider may have taken (a read timeout), so the
    call may be billed twice; nothing when the first attempt was the last."""
    retries = list(getattr(source, "retries", None) or [])
    if not retries:
        return {}
    return {"retries": retries, "may_bill_twice": bool(getattr(source, "may_bill_twice", False))}


def _broken(row, exc, model, prompt_usd, rate, state) -> dict:
    """A streamed call that ended without a whole answer (`anthropic_adapter.StreamFailed`:
    broken off, an error event, or closed by its live cap check, ``budget_ran_out``): recorded
    ``partial`` with its reason and never parsed. Its cost is the usage the stream reported
    (``message_start``'s input and cache tokens, the last ``message_delta``'s output tokens);
    where the provider's output count never arrived, the deltas counted
    (`anthropic_adapter.live_output_tokens`), and where no input usage arrived, the counted
    prompt priced as cache writes, ``cost_estimated`` then true: never zero for a stream the
    provider started. A stream that broke before ``message_start`` (nothing taken) is a
    refusal as before, its cost unknown and counted at the call's hold."""
    # Its job stopped (`_capped_send`'s *stop_if*) is its own kind, never a cap's.
    kind = state.get("abort_kind") or exc.kind
    usage = dict(exc.usage or {})
    stream = dict(exc.stream or {})
    tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",
                                                   "cache_read_input_tokens",
                                                   "cache_creation_input_tokens")}
    reported = stream.get("output_reported")
    out_n = int(reported if reported is not None else (stream.get("output_estimated") or 0))
    prompt_n = (tokens["input_tokens"] + tokens["cache_creation_input_tokens"]
                + tokens["cache_read_input_tokens"])
    estimated = reported is None or not prompt_n
    if prompt_n:
        cost = profiles.cost_usd(model, tokens["input_tokens"], out_n,
                                 cache_write_tokens=tokens["cache_creation_input_tokens"],
                                 cache_read_tokens=tokens["cache_read_input_tokens"])
    else:
        cost = prompt_usd + out_n * rate
    if not exc.partial:
        # The provider never started the answer: whether it billed anything is unknown, so the
        # call's hold is what counts, said.
        cost, estimated = float(state["usd"]), True
    tokens["output_tokens"] = out_n
    stopped = state.get("stopped")
    lead = ("budget ran out mid-answer: " if kind == "budget_ran_out"
            and not str(exc).startswith("budget ran out") else "")
    why = (lead + f"{exc} (partial: {'the cost is an estimate, ' if estimated else ''}"
           f"{_usd(cost)} recorded; nothing of the answer was parsed)")
    extra = {"partial": True, "partial_reason": kind, "cost_usd": round(cost, 6),
             "cost_estimated": estimated, "tokens": tokens, "stream": stream,
             "attempts": exc.attempts, "ratelimit": exc.headers, **_retried(exc)}
    if stopped:
        extra["cap_kind"] = stopped.get("cap_kind")
        extra["stopped_at"] = {k: stopped.get(k) for k in ("name", "cap", "remaining",
                                                            "running_usd", "output_tokens",
                                                            "how")}
    got = calls.record(dict(row, verdict=kind, detail=why, **extra))
    log.info("ai: %s ended partial (%s): %s", row.get("feature"), kind, why)
    return {"ok": False, "error": kind, "detail": why, "call_id": row["id"],
            "cost_usd": round(cost, 6), "partial": True, "output_began": exc.output_began,
            "recorded": got.get("recorded", False), **count_of(row),
            **({"cap_kind": extra["cap_kind"]} if stopped else {})}


def cache_writes(usage: dict) -> dict:
    """``{"5m", "1h"}``: a batched answer's cache writes by TTL, from the provider's
    ``usage.cache_creation`` (``ephemeral_5m_input_tokens``, ``ephemeral_1h_input_tokens``).
    Without that breakdown every write is read as a 1-hour write, the dearer of the two (a
    batched request carries only the 1-hour mark, `BATCH_CACHE_TTL`), so a cost is never
    under what the provider bills."""
    total = int(usage.get("cache_creation_input_tokens") or 0)
    split = usage.get("cache_creation")
    if not isinstance(split, dict):
        return {"5m": 0, "1h": total}
    five = int(split.get("ephemeral_5m_input_tokens") or 0)
    hour = int(split.get("ephemeral_1h_input_tokens") or 0)
    # A breakdown that does not add up to the total: the rest is a 1-hour write (the dearer).
    return {"5m": five, "1h": hour + max(0, total - five - hour)}


def _received(row, reply, model, max_tokens, schema_model, batch: bool = False) -> dict:
    """The provider's answer checked and recorded (`_capped_send`'s, once sent; *batch*: a
    batched request's result, priced at the batch rate, `profiles.batch_cost_usd`)."""
    from modules import redact

    usage = reply.body.get("usage") or {}
    tokens = {k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens",
                                                   "cache_read_input_tokens",
                                                   "cache_creation_input_tokens")}
    prompt_total = (tokens["input_tokens"] + tokens["cache_creation_input_tokens"]
                    + tokens["cache_read_input_tokens"])
    extra = {}
    if batch:
        writes = cache_writes(usage)
        cost = profiles.batch_cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],
                                       cache_write_tokens=writes["5m"],
                                       cache_write_1h_tokens=writes["1h"],
                                       cache_read_tokens=tokens["cache_read_input_tokens"])
        charged = profiles.batch_prices_for(model, prompt_total)
        extra = {"cache_writes": writes}
    else:
        cost = profiles.cost_usd(model, tokens["input_tokens"], tokens["output_tokens"],
                                 cache_write_tokens=tokens["cache_creation_input_tokens"],
                                 cache_read_tokens=tokens["cache_read_input_tokens"])
        charged = profiles.prices_for(model, prompt_total)
    text = _text_of(reply.body)
    sent = dict(row, cost_usd=cost, price=charged, tokens=tokens, **extra,
                latency_s=round(reply.latency_s, 3),
                attempts=reply.attempts, ratelimit=reply.headers, **_retried(reply),
                stop_reason=reply.body.get("stop_reason", ""),
                response=redact.redact_egress(text),
                **({"stream": dict(reply.stream)} if getattr(reply, "stream", None) else {}))
    stop = reply.body.get("stop_reason")
    if stop == "refusal":
        details = reply.body.get("stop_details") or {}
        return _answered(sent, "refusal", "the model declined "
                         f"(category {details.get('category') or 'none given'})")
    if stop == "max_tokens":
        # Never parsed as an answer (the operator, 2026-11-16). A streamed call's max_tokens
        # is the model's maximum output (or what the context window leaves), never a cap: the
        # caps stop a stream live, as budget_ran_out.
        sized = row.get("sized") or {}
        by = sized.get("by") or "the task's pin"
        out = _answered(sent, "max_tokens", f"the answer was cut at max_tokens "
                        f"({max_tokens:,}, set by {by}); nothing of it was parsed")
        # A thinking call stopped at its measured bound is asked once more, sized to what the
        # remaining can pay (`ask`); one stopped by a cap on its retry is the budget's.
        return dict(out, sized_kind=sized.get("kind") or "", sized_retry=bool(sized.get("retry")),
                    sized_by=by, sized_cap=sized.get("cap_words") or "")
    try:
        output = schema_model.model_validate_json(text)
    except ValidationError as exc:
        # A ValidationError Pydantic raises always holds an error, each with its loc and msg.
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"]) or "the answer"
        return _answered(sent, "schema", f"the answer is not {row['schema']}: {where}: "
                         f"{first['msg']}")
    out = calls.record(dict(sent, verdict="ok", output=output.model_dump(mode="json")))
    return {"ok": True, "output": output, "call_id": row["id"], "cost_usd": cost,
            "recorded": out.get("recorded", False), **count_of(row)}


def count_of(row: dict) -> dict:
    """What a call's result says of its prompt's size once it is measured (C3890): its
    ``prompt_tokens`` and ``prompt_count`` (``how`` counted or estimated, and ``chars``, the
    masked request's characters as `Counter` measures them), and ``prompt_bound``, the most
    the prompt may be inside the model's context window (`_prepared`), copied from its row;
    ``{}`` before the count. A caller that fits its own requests reads a counted one's
    characters a token from it, and what it was over (`read_loop.overshoot_chars`)."""
    return {k: (dict(row[k]) if isinstance(row[k], dict) else row[k])
            for k in ("prompt_tokens", "prompt_count", "prompt_bound") if k in row}


def _answered(row, kind, detail):
    # An answered call's prompt was measured, so its result says what (`count_of`, C3890), as
    # an answer's, a refusal's and a partial's do.
    out = calls.record(dict(row, verdict=kind, detail=detail))
    return {"ok": False, "error": kind, "detail": detail, "call_id": row["id"],
            "cost_usd": row["cost_usd"], "recorded": out.get("recorded", False),
            **count_of(row)}


# ── Evaluation rounds through the Message Batches API (the operator's decision of 2026-10-29,
#    PHASE8_PLAN 15.12, "The measurement budget and screening") ──────────────────────────────
#
# An evaluation round, never a live feature, may send its calls as one batch, at half the
# standard rates (`profiles.BATCH_MULTIPLIER`). `ask_batch` takes only the evaluation trigger:
# a person's press and a background job are refused by name before anything is read or sent
# (no route reaches it: tests/test_ai_batch.py scans the routes). Each request goes through
# `_prepared`, `ask`'s own gates and builder, so it is masked, counted and bounded as a call
# is, and its body is a call's byte for byte but for its one cache mark's TTL (the 1-hour,
# `BATCH_CACHE_TTL`, on the last system block, where `build_request` always caches: the
# provider's batch page recommends it, with identical marks in every request, as cache hits in
# a batch are best-effort). The batch's worst case (each request's prompt as 1-hour cache
# writes plus all its `max_tokens`, at the batch rate) is judged against the evaluation's own
# stop and the day cap, and reserved (`reservations`) before the batch is submitted; a batch
# that would pass either is refused whole, both figures named (the operator: a round that would
# pass the day cap is asked for first). Every request is one row of the record, as a call is,
# priced at the batch rate; a result the provider says it does not bill (errored, canceled,
# expired) is recorded so, at no cost and never as a success; one whose bill is unknown (the
# wait's bound passed and the batch not ended, a result missing or unreadable) counts its worst
# case, said.

#: The cache mark's TTL on a batched request (`build_request`'s *cache_ttl*).
BATCH_CACHE_TTL = "1h"
#: The provider's own limits on one batch (its batch page, read 2026-10-29).
BATCH_MAX_REQUESTS = 100_000
BATCH_MAX_BYTES = 256 * 1024 * 1024
#: A request's custom_id, as the provider takes one.
_CUSTOM_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
#: The longest batch measured (C2167): the host's call ledger, read 2026-12-30, holds 26
#: batches (2026-10-29 to 2026-11-14, 3 to 543 requests each) that ended in 91 s to 426 s,
#: the longest 425.9 s (440 requests). The provider says only that most batches finish within
#: an hour (its batch page, read 2026-10-29). The wait's bound is 2.5 times the measured
#: longest (CLAUDE.md: a bound is about 2.5x the time it covers). A bound that fires asks the
#: provider to cancel the batch: once the cancel ends it, what it processed is still read, and
#: what it did not is not billed.
BATCH_EXPECTED_S = 426.0
BATCH_WAIT_S = 2.5 * BATCH_EXPECTED_S
#: Between two reads of the batch's state.
BATCH_POLL_S = 30.0
#: How long a batch past its bound is waited on once asked to cancel (an allowance, not
#: measured: a cancel ends what is not yet processed, and the batch then ends).
BATCH_CANCEL_WAIT_S = 300.0
#: The provider expires a batch's unprocessed requests 24 hours after it was created (expired
#: requests are not billed); until then a batch can still bill. A batch's reservation lives
#: that long and an hour more, so a process that died holds its batch's worst case for as long
#: as the batch could bill. Its cost: a dead process's round held against the caps a day.
BATCH_EXPIRY_S = 24 * 3600.0
BATCH_RESERVATION_TTL_S = BATCH_EXPIRY_S + 3600.0
#: The results the provider does not bill (its batch page's result types), each its verdict.
BATCH_NOT_BILLED = {"errored": "batch_errored", "canceled": "batch_canceled",
                    "expired": "batch_expired"}
#: A failed read of the batch's state that the next poll asks again.
_POLL_AGAIN = ("rate_limited", "overloaded", "provider_down")
#: The keys a batched request names (`ask_batch`).
BATCH_REQUEST_KEYS = ("custom_id", "feature", "prompt", "schema", "parts")


def batch_worst_case_usd(model: str, body: dict, tokens: int = None) -> float:
    """A batched request's cost if nothing is read from the cache: its whole prompt (*tokens*,
    the provider's count or the fallback estimate) written with the 1-hour TTL (the dearest
    input a batched request pays), plus all of `max_tokens`, at the batch rate."""
    return profiles.batch_cost_usd(model, 0, int(body["max_tokens"]),
                                   cache_write_1h_tokens=prompt_tokens(body) if tokens is None
                                   else int(tokens))


class _Batches:
    """The adapter's batch calls, looked up when each is called."""

    def create(self, batch_requests, key):
        return anthropic_adapter.batch_create(batch_requests, key)

    def get(self, batch_id, key):
        return anthropic_adapter.batch_get(batch_id, key)

    def cancel(self, batch_id, key):
        return anthropic_adapter.batch_cancel(batch_id, key)

    def results(self, batch_id, key):
        return anthropic_adapter.batch_results(batch_id, key)


def _batch_refused_whole(kind: str, why: str, requests, actor: str) -> dict:
    """A batch refused before any request was read: one row for each request named (as a
    refused call is one row), nothing sent."""
    results = {}
    for r in requests if isinstance(requests, list) else []:
        r = r if isinstance(r, dict) else {}
        cid = r.get("custom_id") if isinstance(r.get("custom_id"), str) else ""
        prompt = r.get("prompt") if isinstance(r.get("prompt"), (list, tuple)) else ("", "")
        call_id = calls.new_id()
        out = calls.record({"id": call_id, "feature": str(r.get("feature") or ""),
                            "actor": actor, "model": "",
                            "prompt": f"{prompt[0]}.v{prompt[1]}" if len(prompt) == 2 else "",
                            "schema": "", "cost_usd": 0.0, "trigger": None,
                            "subject": dict(r.get("subject") or {}),
                            "batch": {"custom_id": cid, "id": ""}, "verdict": kind,
                            "detail": why})
        if cid:
            results[cid] = {"ok": False, "error": kind, "detail": why, "call_id": call_id,
                            "cost_usd": 0.0, "recorded": out.get("recorded", False),
                            "custom_id": cid}
    log.info("ai: a batch refused for %s: %s", kind, why)
    return {"ok": False, "error": kind, "detail": why, "batch_id": "", "results": results,
            "cost_usd": 0.0, "worst_usd": 0.0}


def _batch_shape(requests) -> str:
    """Why *requests* is not a batch `ask_batch` takes, or ""."""
    if not isinstance(requests, list) or not requests:
        return "a batch holds at least one request, as a list"
    if len(requests) > BATCH_MAX_REQUESTS:
        return (f"a batch holds at most {BATCH_MAX_REQUESTS} requests (the provider's limit); "
                f"this one holds {len(requests)}")
    seen = set()
    for n, r in enumerate(requests, 1):
        if not isinstance(r, dict) or any(k not in r for k in BATCH_REQUEST_KEYS):
            return f"request {n} does not name each of {', '.join(BATCH_REQUEST_KEYS)}"
        cid = r["custom_id"]
        if not isinstance(cid, str) or not _CUSTOM_ID.match(cid):
            return (f"request {n}'s custom_id {cid!r} is not 1 to 64 letters, digits, _ or - "
                    "(the provider's shape)")
        if cid in seen:
            return f"the custom_id {cid!r} is named twice: results are matched by it"
        seen.add(cid)
    return ""


def _await_batch(provider, batch, key, *, bound_s: float, started: float, sleep, clock,
                 words: str) -> dict:
    """Read *batch*'s state every `BATCH_POLL_S` until it has ended or *bound_s* has passed
    since *started*: ``{"batch", "ended", "why"}``, *why* naming what ran when it has not."""
    polls = 0
    while batch.status != "ended":
        ran = clock() - started
        if ran > bound_s:
            counts = batch.counts or {}
            return {"batch": batch, "ended": False, "why": (
                f"the batch {batch.id} ran {ran:.0f} s and had not ended, past {words} "
                f"({polls} reads of its state, the last {batch.status!r}, "
                f"{int(counts.get('processing') or 0)} of its requests still processing)")}
        sleep(BATCH_POLL_S)
        polls += 1
        try:
            batch = provider.get(batch.id, key)
        except anthropic_adapter.AdapterError as exc:
            if exc.kind in _POLL_AGAIN:
                log.info("ai: the batch %s's state could not be read (%s), asked again",
                         batch.id, exc.kind)
                continue
            return {"batch": batch, "ended": False, "why": (
                f"the batch {batch.id}'s state could not be read ({exc.kind}: {exc}) after "
                f"{polls} reads")}
    return {"batch": batch, "ended": True, "why": ""}


def ask_batch(requests: list, *, actor: str, trigger: dict, today: str = None,
              stop_usd: float = None, provider=None, count=None, sleep=None,
              clock=None) -> dict:
    """An evaluation round's calls as one batch through the provider's Message Batches API
    (the section's comment above has what it holds to). *requests* are ``[{"custom_id",
    "feature", "prompt", "schema", "parts", "context"?, "subject"?, "thinking"?,
    "network"?}]``, each what `ask` takes for one call (a named network recorded on its row,
    C2942); *trigger* an evaluation trigger (`triggers.evaluation`),
    *actor* its run's; *stop_usd* the evaluation's own stop, the most this batch may cost.
    *provider* replaces the adapter's batch calls (tests: ``create``, ``get``, ``cancel``,
    ``results``), *count* its token count, *sleep* and *clock* the wait's.

    ``{"ok", "error", "detail", "batch_id", "results": {custom_id: <ask's result for it>},
    "cost_usd", "worst_usd"}``: ``ok`` when the batch ended and every request's result was
    read, whatever each one's verdict; results are keyed by custom_id (the provider returns
    them in any order)."""
    import time as _time

    from modules.ai import reservations

    sleep = sleep or _time.sleep
    clock = clock or _time.monotonic
    provider = provider or _Batches()
    kind = trigger.get("kind") if isinstance(trigger, dict) else None
    if kind != triggers.EVALUATION:
        named = f"a {kind} trigger" if kind in triggers.KINDS else "no trigger"
        return _batch_refused_whole("batch_trigger", (
            "a batch is for evaluation runs only (PHASE8_PLAN 15.12: never a live feature); "
            f"this one names {named}: a person's press or a background job asks one call at a "
            "time (gateway.ask); nothing was read or sent"), requests, actor)
    bad = _batch_shape(requests)
    if bad:
        return _batch_refused_whole("batch_shape", f"{bad}; nothing was sent", requests, actor)

    results, ready = {}, []
    for r in requests:
        cid = r["custom_id"]
        prep = _prepared(r["feature"], tuple(r["prompt"]), r["schema"], r["parts"] or {},
                         actor=actor, trigger=trigger, context=r.get("context"),
                         thinking=r.get("thinking"), subject=r.get("subject"), count=count,
                         cache_ttl=BATCH_CACHE_TTL,
                         row_extra={"batch": {"custom_id": cid, "id": "",
                                              "multiplier": profiles.BATCH_MULTIPLIER},
                                    **({"network": r["network"]} if r.get("network")
                                       else {})})
        if "refused" in prep:
            results[cid] = dict(prep["refused"], custom_id=cid)
            continue
        # No per-call cap (the operator, 2026-11-16: the spending limits are the only
        # governor): the batch's whole worst case is judged against the evaluation's stop and
        # the day cap below. A batched request asks what a press asks before any cap (ruling
        # 13, the operator, 2026-11-18: "Size batched evaluations to the model's maximum"):
        # the model's maximum output inside what the context window leaves after its prompt,
        # a thinking call's task bound kept as the press keeps it (`asked_tokens`), so an
        # evaluation measures the press's own request, max_tokens included.
        bound = (background.output_bound(r["feature"])
                 if prep["row"].get("thinking") != "off" else None)
        prep["body"]["max_tokens"] = prep["max_tokens"] = asked_tokens(
            prep["model"], prep["est"], bound, feature=r["feature"])[0]
        worst = batch_worst_case_usd(prep["model"], prep["body"], prep["est"])
        ready.append(dict(prep, custom_id=cid, worst=worst, schema_model=r["schema"],
                          feature=r["feature"]))
    if not ready:
        return {"ok": False, "error": "nothing_sent", "batch_id": "", "results": results,
                "cost_usd": 0.0, "worst_usd": 0.0,
                "detail": "every request was refused before a batch was submitted (each "
                          "result names why); nothing was sent"}
    total = sum(p["worst"] for p in ready)
    n = len(ready)

    def refuse_all(kind, why):
        for p in ready:
            results[p["custom_id"]] = dict(p["refuse"](kind, why, worst_usd=p["worst"],
                                                       batch_worst_usd=total),
                                           custom_id=p["custom_id"])
        return {"ok": False, "error": kind, "detail": why, "batch_id": "", "results": results,
                "cost_usd": 0.0, "worst_usd": total}

    size = sum(len(json.dumps(p["body"], ensure_ascii=False).encode("utf-8")) for p in ready)
    if size > BATCH_MAX_BYTES:
        return refuse_all("batch_shape", f"the batch's requests are {size} bytes, over the "
                          f"provider's {BATCH_MAX_BYTES} a batch; nothing was sent")
    if stop_usd is not None and total > float(stop_usd):
        return refuse_all("over_stop", (
            f"this batch's worst case {_usd(total)} ({n} requests at the batch rate) is over "
            f"the evaluation's stop {_usd(float(stop_usd))}; nothing was sent"))
    cap = day_cap()
    uncapped = "" if cap is not None else f"; {NO_DAY_CAP_WORDS}"
    day = today or calls.today()

    def judge(held):
        spent = calls.spent_usd(day)
        if spent["state"] == "unreadable":
            return {"kind": "over_cap", "why": "the record of AI calls cannot be read, so "
                    f"today's spend is unknown ({spent['error']}){uncapped}; nothing was sent"}
        flying = reservations.in_flight(reservations.uncounted(held, spent.get("ids", ())))
        if cap is not None and spent["usd"] + flying["usd"] + total > cap:
            return {"kind": "over_cap", "why": (
                f"today's spend {_usd(spent['usd'])} plus {_usd(flying['usd'])} reserved by "
                f"{flying['calls']} call(s) in flight plus this batch's worst case "
                f"{_usd(total)} ({n} requests at the batch rate) is over the day cap "
                f"{_usd(cap)}: a round that would pass the day cap is asked for first; "
                "nothing was sent")}
        return None

    features = sorted({p["feature"] for p in ready})
    batch_key = "ai-batch-" + calls.new_id()[len("ai-"):]
    held = reservations.reserve(batch_key, total, judge=judge, ttl_s=BATCH_RESERVATION_TTL_S,
                                feature=features[0] if len(features) == 1 else "batch",
                                day=day)
    if not held["ok"]:
        said = dict(held["refusal"])
        return refuse_all(said.pop("kind"), said.pop("why"))

    pending = {p["custom_id"]: p for p in ready}
    unrecorded = []

    def done(p, out):
        results[p["custom_id"]] = dict(out, custom_id=p["custom_id"], **p["told"])
        pending.pop(p["custom_id"], None)
        if not out.get("recorded"):
            unrecorded.append(reservations.late_row(
                p["row"], verdict=out.get("error") or "ok",
                cost_usd=out.get("cost_usd", p["worst"])))

    def counted_worst(p, kind, why):
        # Whether the provider billed it is unknown: its worst case is what the record counts.
        done(p, _answered(dict(p["row"], cost_usd=p["worst"], worst_usd=p["worst"]), kind,
                          f"{why}; whether the provider billed it is unknown, so its worst "
                          f"case {_usd(p['worst'])} is counted"))

    def summary(ok, kind="", detail="", batch_id=""):
        return {"ok": ok, "error": kind, "detail": detail, "batch_id": batch_id,
                "results": results, "worst_usd": total,
                "cost_usd": round(sum(float(r.get("cost_usd") or 0) for r in results.values()),
                                  6)}

    key = ready[0]["key"]
    try:
        sent_at = provider_limit.clock()
        started = clock()
        try:
            batch = provider.create([{"custom_id": p["custom_id"], "params": p["body"]}
                                     for p in ready], key)
        except anthropic_adapter.WorkspaceLimit as exc:
            hold = provider_limit.record(exc, call_id=batch_key, feature=features[0])
            words = provider_limit.said(hold)["words"]
            for p in list(pending.values()):
                done(p, p["refuse"](exc.kind, words, ratelimit=exc.headers,
                                    **_limit_fields(hold)))
            return summary(False, exc.kind, words)
        except anthropic_adapter.AdapterError as exc:
            why = f"the batch was not submitted ({exc.kind}: {exc})"
            for p in list(pending.values()):
                done(p, p["refuse"](exc.kind, why, ratelimit=exc.headers))
            return summary(False, exc.kind, why)
        provider_limit.clear(sent_at, call_id=batch_key)
        for p in ready:
            p["row"]["batch"] = dict(p["row"]["batch"], id=batch.id)
        waited = _await_batch(provider, batch, key, bound_s=BATCH_WAIT_S, started=started,
                              sleep=sleep, clock=clock, words=(
                                  f"its bound of {BATCH_WAIT_S:.0f} s (2.5 times the "
                                  f"{BATCH_EXPECTED_S:.0f} s the longest measured batch "
                                  "took)"))
        batch = waited["batch"]
        if not waited["ended"]:
            why = waited["why"]
            log.warning("ai: %s; it is asked to cancel", why)
            try:
                batch = provider.cancel(batch.id, key)
            except anthropic_adapter.AdapterError as exc:
                why += f"; asking it to cancel failed ({exc.kind}: {exc})"
            else:
                again = _await_batch(provider, batch, key, bound_s=BATCH_CANCEL_WAIT_S,
                                     started=clock(), sleep=sleep, clock=clock, words=(
                                         f"the {BATCH_CANCEL_WAIT_S:.0f} s a cancel is "
                                         "waited on"))
                batch = again["batch"]
                if again["ended"]:
                    waited = again
                else:
                    why += f"; it was asked to cancel, and {again['why']}"
            if not waited["ended"]:
                for p in list(pending.values()):
                    counted_worst(p, "batch_unfinished", why)
                return summary(False, "batch_unfinished", why, batch.id)
        latency = round(clock() - started, 3)
        try:
            lines = provider.results(batch.id, key)
        except anthropic_adapter.AdapterError as exc:
            why = (f"the batch {batch.id} ended and its results could not be read "
                   f"({exc.kind}: {exc})")
            for p in list(pending.values()):
                counted_worst(p, "batch_unread", why)
            return summary(False, "batch_unread", why, batch.id)
        got = {}
        for line in lines:
            cid = line.get("custom_id") if isinstance(line, dict) else None
            if cid in pending and cid not in got:
                got[cid] = line.get("result") if isinstance(line.get("result"), dict) else {}
            else:
                log.warning("ai: the batch %s's result for %r matches no request waiting on "
                            "one: ignored", batch.id, cid)
        for p in list(pending.values()):
            res = got.get(p["custom_id"])
            kind = res.get("type") if isinstance(res, dict) else None
            row = dict(p["row"], latency_s=latency)
            if kind == "succeeded" and isinstance(res.get("message"), dict):
                reply = anthropic_adapter.Reply(status=200, body=res["message"],
                                                headers=batch.headers, attempts=1,
                                                latency_s=latency)
                done(p, _received(row, reply, p["model"], p["max_tokens"], p["schema_model"],
                                  batch=True))
            elif kind in BATCH_NOT_BILLED:
                done(p, _answered(dict(row, cost_usd=0.0, billed=False), BATCH_NOT_BILLED[kind],
                                  _not_billed_words(kind, res, batch.id)))
            elif res is None:
                counted_worst(p, "batch_missing", f"the batch {batch.id} ended with no result "
                              f"for {p['custom_id']}")
            else:
                counted_worst(p, "batch_unknown_result", f"the batch {batch.id}'s result for "
                              f"{p['custom_id']} is {kind!r}, not one the provider names")
        return summary(True, batch_id=batch.id)
    except BaseException as exc:
        for p in list(pending.values()):
            got = calls.record(dict(p["row"], verdict="exception", cost_usd=p["worst"],
                                    worst_usd=p["worst"], detail=(
                                        f"the batch raised {type(exc).__name__} after it was "
                                        "reserved; whether the provider billed it is unknown, "
                                        f"so its worst case {_usd(p['worst'])} is counted")))
            pending.pop(p["custom_id"], None)
            if not got.get("recorded"):
                unrecorded.append(reservations.late_row(p["row"], verdict="exception",
                                                        cost_usd=p["worst"]))
        raise
    finally:
        # Settled once every request's row is in the record: until then the reservation is
        # what counts the batch. Rows the record refused keep it, unexpiring, holding their
        # cost alone, until the record takes them again (C2047, `hold_unrecorded`).
        if not pending and not unrecorded:
            reservations.settle(batch_key, BATCH_RESERVATION_TTL_S)
        elif not pending:
            reservations.hold_unrecorded(batch_key, unrecorded, BATCH_RESERVATION_TTL_S)


def _not_billed_words(kind: str, result: dict, batch_id: str) -> str:
    """A result the provider does not bill, in words: an error's own type and message, masked
    and cut, never the request."""
    from modules import redact

    if kind == "errored":
        err = result.get("error") if isinstance(result.get("error"), dict) else {}
        inner = err.get("error") if isinstance(err.get("error"), dict) else err
        said = f"{inner.get('type', '')}: {inner.get('message', '')}".strip(": ")
        said = redact.redact_egress(said, values={})[:300] or "no error given"
        return f"the batch {batch_id} could not answer this request ({said}); not billed"
    return {"canceled": f"the batch {batch_id} was canceled before this request was "
                        "processed; not billed",
            "expired": f"the batch {batch_id} expired before this request was processed (24 "
                       "hours after it was created); not billed"}[kind]
