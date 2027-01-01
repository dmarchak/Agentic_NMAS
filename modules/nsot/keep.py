"""Keep device: a device's committed intent taken from what it runs (docs/RESTORE_OR_KEEP_DESIGN.md,
item 3). Where a device departs from its intent and the device is right, Keep records it.

**The parse is Seed's** (`seed.entry_for`: the committed golden, the latest capture of the
running configuration, read through the platform parser, `roundtrip.validate_device`), offered
for a device with FULL intent, which Seed refuses. A device whose intent is absent or only
onboarding's bootstrap is refused here and pointed at Seed.

**The merge is the new piece** (:func:`merge`, pure): section by section the device's values
are taken, and what a saved configuration cannot show is kept from committed intent:

- an interface's ``no_shutdown: true`` (an up interface prints no `no shutdown`), unless the
  device shows the interface shut;
- each secret reference: a parsed secret's reference is renamed to the one the device's
  EFFECTIVE intent (its own, its network's layers and profile: `profile.effective_for`) names
  in its place (a user by name, the enable secret, an SNMP community by its access, an
  unmodelled line's by its own position-derived name), so an inherited community is the
  profile's reference, never "new";
- a switch's VLANs when its VTP mode is neither transparent nor off: a VTP server or client
  keeps them in vlan.dat, which a running configuration does not print;
- every key the parser does not model: a top-level key no parse emits (a key the device's own
  template reads), Mercury's own keys (``unmodeled_ack``, ``profile_exclude``), and an
  interface's key the parse left out. A key the parser models and the device does not hold
  (an ``archive`` the device lacks) is the device's value: absent.

An interface intent holds and the device lacks is the device's value too: dropped, and the
edit's diff names it. **What the device inherits stays inherited**: every value its network's
layers and profile already give it is left out of its own intent (each by its own merge's
rule: `profile.strip_given` with the layers' keys, `profile.strip_inherited` for the profile;
Keep is the one caller of the latter), so a later change to the
profile or a layer still reaches it.

**Secrets (this slice stores none).** Three functions read or judge secret values, and nothing
else here does: :func:`shared_references` refuses a parse that reads one reference in more
than one place (two SNMP communities of one access share the parser's one name and its last
value); :func:`secrets_held` compares each parsed value, in memory and in constant time, with
the value Mercury already holds for the reference the effective intent names in its place
(`hostvars.stored_value`, THE resolution a render hydrates through); and
:func:`values_in_clear` refuses a kept document holding any value the capture holds in a
secret position (one of the leak check's length or longer, `hostvars.MIN_CHECKABLE_SECRET`,
C4530), naming the line and field it stands in, beside :func:`lines_in_clear`, the configuration check's own per-line test
(`config_check.line_secrets`). A value that differs, a reference with no stored value, a secret
committed intent has no reference for, or a value left in clear in the kept document (a
modelled line's value is a reference since C2075, so the line test is the backstop for a shape
no parser references) refuses the keep, naming the reference or the line masked and never the
value: a changed or new secret is not kept by Keep.

**The path after the merge is the Intent editor's, never a second one** (`intent_patch`'s
shape): the kept document serialised by `hostvars.to_yaml` and checked by
`intent_edit.validate`; :func:`preview` hands it to `intent_edit.preview` (its two diffs: what
the edit changes in intent, and what a deploy would send, EMPTY for a true keep); the hash binds
the document, the golden's commit, the version of intent it was merged into and the lines a
deploy would send; :func:`commit` merges again into the version previewed (``base``), renders
again, refuses unless the hash is the one the person confirmed, and commits through
`intent_edit.commit` (which refuses when intent moved since), one commit as the person,
``Source: keep``, the lines a deploy would send recorded, the device held throughout.

**A saved config the device has left is never kept (C2871).** Keep reads the saved config, so
while the network's last drift check says the device has changed since it, a keep would commit
what the device ran before the change, under the words "as it runs": refused, naming the check
and the count (:func:`changed_since_saved`, the ``saved`` check), at the preview and again at
the confirm. Saving its running config first is the person's, on its own card.

Nothing here opens a session or writes to a device: the golden and intent are read from git.
"""

import copy
import hashlib
import json
import logging
from modules import words as W
import re

log = logging.getLogger(__name__)

#: The commit's `Source:`.
SOURCE = "keep"
#: What the device is held for while the keep commits (`device_ops`).
OPERATION = "keep device"
#: Mercury's own top-level keys a parse never emits and Keep keeps (`config_check.MERCURY_KEYS`
#: less those the parse writes itself: hostname, platform, unmodeled, secret_refs; `bootstrap`
#: is never in full intent).
MERCURY_OWN = ("unmodeled_ack", "profile_exclude")
#: The VTP modes in which a switch's running configuration prints its VLANs (IOS: a VTP server
#: or client keeps them in vlan.dat instead).
VLANS_PRINTED = ("transparent", "off")
#: What a reference inside a line (`__secret__:<ref>`) may hold: `hostvars._MARKER_REF`'s
#: characters.
MARKER_SAFE = re.compile(r"[A-Za-z0-9_]+")
#: Blocks judged whole against what the device inherits: the syslog block is whole or absent
#: (`hostvars.syslog_block_problems`), so an inherited one is dropped whole or kept whole.
WHOLE = ("logging.syslog",)
#: How many of the lines a deploy would send the commit records one by one.
TRAILER_LINES = 20


def _refusal(status: int, stage: str, error: str, **extra) -> dict:
    return {"status": status, "ok": False, "stage": stage, "error": error, **extra}


# ── the merge: pure ──────────────────────────────────────────────────────────

def _modelled() -> frozenset:
    """Every top-level key the parser models (the schema's list, `bulk_intent.known_top_level`),
    Mercury's own keys aside: one absent from a parse is a section the device does not hold."""
    from modules.nsot import bulk_intent, config_check
    return frozenset(bulk_intent.known_top_level()) - frozenset(config_check.MERCURY_KEYS)


def _placed(doc: dict, account_names: dict = None) -> list:
    """``[(position, reference)]`` for every secret reference *doc* names in a position a parse
    names one: ``("user", name)``, ``("enable",)``, ``("snmp", access, n)`` (the n-th community
    of that access) and ``("ref", name)`` for any other (an unmodelled line's, whose name the
    parser derives from its position). *account_names* names the account of a read-only
    account's reference whose ``users`` entry leaves its name out (the store's)."""
    from modules.nsot import hostvars

    out, names = [], account_names or {}
    for user in doc.get("users") or []:
        if isinstance(user, dict) and user.get("secret_ref"):
            ref = str(user["secret_ref"])
            name = str(user.get("name") or names.get(ref) or "")
            if name:
                out.append((("user", name), ref))
    if doc.get("enable_secret_ref"):
        out.append((("enable",), str(doc["enable_secret_ref"])))
    snmp = doc.get("snmp") if isinstance(doc.get("snmp"), dict) else {}
    seen = {}
    for community in snmp.get("communities") or []:
        if isinstance(community, dict) and community.get("ref"):
            access = str(community.get("access") or "RO").upper()
            seen[access] = seen.get(access, -1) + 1
            out.append((("snmp", access, seen[access]), str(community["ref"])))
    placed = {ref for _pos, ref in out}
    for ref in hostvars.named_refs({k: v for k, v in doc.items() if k != "secret_refs"}):
        if ref not in placed:
            out.append((("ref", ref), ref))
    return out


def shared_references(parsed: dict) -> list:
    """The references *parsed* names in more than one position, sorted: the parser names every
    community of one access alike and keeps the last value, so the values of such positions
    cannot be told apart and none of them is judged. Names only."""
    from collections import Counter

    places = Counter(ref for _pos, ref in _placed(parsed))
    return sorted(ref for ref, count in places.items() if count > 1)


def renames(effective: dict, parsed: dict, account_names: dict = None) -> dict:
    """``{parsed reference: effective intent's reference or None}`` for every secret the parse
    found: the reference the device's effective intent names in the same position, or None
    where it names none (a secret new to intent). Names only; no value is read."""
    theirs = dict(_placed(effective, account_names))
    mine = {ref: pos for pos, ref in _placed(parsed)}
    return {ref: theirs.get(mine.get(ref))
            for ref in sorted((parsed.get("secrets") or {}).keys())}


def _renamed(node, names: dict, unsafe: set):
    """*node* with every parsed reference renamed to committed intent's: the reference fields
    (``secret_ref``, ``enable_secret_ref``, a community's ``ref``) and each ``__secret__:<ref>``
    marker in any string; a marker's new name a line cannot hold is added to *unsafe* and the
    marker left as parsed."""
    from modules.nsot.hostvars import _MARKER_REF

    def marker(m):
        new = names.get(m.group(1)) or m.group(1)
        if not MARKER_SAFE.fullmatch(new):
            unsafe.add(new)
            return m.group(0)
        return "__secret__:" + new

    if isinstance(node, str):
        return _MARKER_REF.sub(marker, node)
    if isinstance(node, list):
        return [_renamed(v, names, unsafe) for v in node]
    if isinstance(node, dict):
        out = {}
        for key, value in node.items():
            if key in ("secret_ref", "enable_secret_ref", "ref") and isinstance(value, str):
                out[key] = names.get(value) or value
            else:
                out[key] = _renamed(value, names, unsafe)
        return out
    return node


def _interfaces(committed: dict, parsed: dict, kept: list, kept_keys: list) -> list:
    """The device's interfaces, in its order, each with committed intent's keys the parse left
    out and its ``no_shutdown: true`` (unless the device shows it shut)."""
    from modules.nsot import ifnames

    held = [i for i in committed.get("interfaces") or [] if isinstance(i, dict)]
    out = []
    for device in parsed.get("interfaces") or []:
        if not isinstance(device, dict):
            continue
        entry = copy.deepcopy(device)
        name = str(device.get("name") or "")
        mine = next((i for i in held if ifnames.same_interface(str(i.get("name") or ""), name)),
                    None)
        if mine is not None:
            for key, value in mine.items():
                if key not in entry:
                    entry[key] = copy.deepcopy(value)
                    kept.append(f"{name}: {key} (not in the parse)")
                    kept_keys.append(f"{name}: {key}")
            if mine.get("no_shutdown") and not entry.get("shutdown"):
                entry["no_shutdown"] = True
                kept.append(f"{name}: no shutdown (a saved configuration never prints it)")
        out.append(entry)
    return out


def _users(committed: dict, merged_users: list) -> list:
    """The device's ``users``, each with committed intent's reference; a read-only account's
    entry keeps its committed form, whose name and line form are the credential store's
    (`hostvars.read_account_users`), with the device's privilege."""
    from modules.nsot import hostvars

    held = {str(u["secret_ref"]): u for u in committed.get("users") or []
            if isinstance(u, dict) and u.get("secret_ref")}
    out = []
    for user in merged_users:
        ref = str(user.get("secret_ref") or "") if isinstance(user, dict) else ""
        mine = held.get(ref)
        if mine is not None and hostvars.read_account_profile(ref):
            entry = copy.deepcopy(mine)
            if "privilege" in user:
                entry["privilege"] = user["privilege"]
            out.append(entry)
        else:
            out.append(user)
    return out


def merge(committed: dict, parsed: dict, account_names: dict = None,
          effective: dict = None, vtp_mode: str = "") -> dict:
    """*parsed* (a parse of the device's capture) merged into *committed* intent, neither
    changed: ``{"ok": True, "doc", "renames", "kept", "kept_keys"}``, *doc* holding references
    where the parser moved a value to one (no ``secrets``), *renames* ``{parsed reference:
    effective reference or None}`` (*effective* the device's intent with what it inherits,
    *committed* when not given), *kept* what committed intent gave the document, in words,
    *kept_keys* the keys the parse does not model that it kept (what a deploy may render);
    or the refusal of a parse reading one reference in two places, or of a reference a line
    cannot hold. *vtp_mode* is the capture's (`differs.vtp_mode`, its caller's read). Pure:
    reads and writes nothing."""
    from modules.nsot import hostvars

    shared = shared_references(parsed)
    if shared:
        return _refusal(409, "secrets", (
            f"Not kept: the parser reads {', '.join(shared)} in more than one place of the "
            "running configuration (two SNMP communities of one access are both named so), "
            "and keeps only the last value, so whether each one is the value Mercury holds "
            "cannot be told. Keep does not record such a device. Nothing was written."),
            refs=shared)
    effective = committed if effective is None else effective
    names = renames(effective, parsed, account_names)
    modelled = _modelled()
    doc, kept, kept_keys = {}, [], []
    for key, value in parsed.items():
        if key not in ("secrets", "secret_refs"):
            doc[key] = copy.deepcopy(value)
    for key, value in committed.items():
        if key in doc or key in ("secrets", "secret_refs"):
            continue
        if key in modelled and key not in MERCURY_OWN:
            continue                    # the parser models it and the device holds none
        doc[key] = copy.deepcopy(value)
        kept.append(f"{key} (not in the parse)")
        if key not in MERCURY_OWN:
            kept_keys.append(key)
    doc["interfaces"] = _interfaces(committed, parsed, kept, kept_keys)
    if (vtp_mode or "").lower() not in VLANS_PRINTED and "vlans" in committed:
        doc["vlans"] = copy.deepcopy(committed["vlans"])
        if doc["vlans"] != parsed.get("vlans"):
            kept.append("vlans (its VTP mode is neither transparent nor off, so it keeps its "
                        "VLANs in vlan.dat, which its running configuration does not print)")
    unsafe = set()
    doc = _renamed(doc, {p: c for p, c in names.items() if c}, unsafe)
    if unsafe:
        return _refusal(409, "reference", (
            f"Not kept: committed intent names {', '.join(sorted(unsafe))} where the running "
            "configuration's line holds a secret, and a reference inside a line "
            "(__secret__:<ref>) holds only letters, digits and underscores. Give it such a "
            "name in the intent editor first. Nothing was written."), refs=sorted(unsafe))
    doc["users"] = _users(committed, doc.get("users") or [])
    for parsed_ref, ref in sorted(names.items()):
        if ref and ref != parsed_ref:
            kept.append(f"the reference {ref} (the parse names it {parsed_ref})")
    doc["secret_refs"] = hostvars.named_refs(doc)
    return {"ok": True, "doc": doc, "renames": names, "kept": kept, "kept_keys": kept_keys}


# ── the secrets: the functions that read or judge their values ───────────────

def secrets_held(list_name: str, hostname: str, secrets: dict, names: dict) -> list:
    """The irreversible tier's (docs/TIER_HAND_CHECK.md). ``[{"ref", "why"}]``, names and words
    only, for each value in *secrets* (the parse's, ``{parsed reference: value}``) that
    committed intent does not already hold: *why* is ``"new"`` (the effective intent names no
    reference in its place, *names* ``{parsed: effective or None}``), ``"no stored value"`` (its
    reference holds none) or ``"differs"``. Each stored value is read through
    `hostvars.stored_value` (the device's own, else a read-only account's from its profile,
    else the network's: what a render hydrates) and compared with the parsed one by
    `hmac.compare_digest`, in memory. Nothing is stored, logged or returned but the names."""
    import hmac

    from modules.nsot import hostvars

    out = []
    for parsed_ref in sorted(secrets or {}):
        ref = (names or {}).get(parsed_ref)
        if not ref:
            out.append({"ref": parsed_ref, "why": "new"})
            continue
        held = hostvars.stored_value(list_name, hostname, ref) or ""
        value = secrets[parsed_ref]
        if not held:
            out.append({"ref": ref, "why": "no stored value"})
        elif not (isinstance(value, str)
                  and hmac.compare_digest(held.encode("utf-8"), value.encode("utf-8"))):
            out.append({"ref": ref, "why": "differs"})
    return out


def values_in_clear(capture: str, text: str) -> list:
    """The irreversible tier's. Each line of *capture* (the device's configuration) one of whose
    values in a secret position (`config_check.secret_values`, redaction's own positions)
    stands in *text* as a whole token (the leak check's own token, `hostvars._locate`), masked
    (`redact.redact_positional`), with where it stands (*text*'s line and the field `_locate`
    names, built never to print the value): a secret the parser left in a line, which a commit
    of *text* would put in git in clear. A value shorter than the leak check's floor
    (`hostvars.MIN_CHECKABLE_SECRET`) is not looked for, as the leak check does not look for
    it: a short value is ordinary text as often as a secret (C4530: a 6-character SNMP
    community standing as a word in two interfaces' descriptions refused Keep on both
    devices), and its own line is the configuration check's (`lines_in_clear`). Values are
    compared in memory; only masked lines are returned."""
    from modules import redact
    from modules.nsot.config_check import secret_values
    from modules.nsot.hostvars import MIN_CHECKABLE_SECRET, _locate

    out = []
    for line in (capture or "").splitlines():
        for _label, value in secret_values(line):
            if len(value) < MIN_CHECKABLE_SECRET:
                continue
            at = _locate(text, value)
            if at:
                out.append(f"{redact.redact_positional(line.strip())} (its value on line "
                           f"{at[0]} of the intent, in field '{at[1]}')")
                break
    return out


def lines_in_clear(text: str) -> list:
    """Each line of *text* the configuration check's own per-line test finds a secret on
    (`config_check.line_secrets`): ``"line <n> (<labels>)"``, never the value."""
    from modules.nsot.config_check import line_secrets

    out = []
    for number, line in enumerate((text or "").splitlines(), 1):
        labels, hashed = line_secrets(line)
        if labels or hashed:
            out.append(f"line {number} ({', '.join(labels) or 'a password hash'})")
    return out


_WHY_WORDS = {
    "new": "new: committed intent names no reference in its place",
    "no stored value": "Mercury holds no value for it to compare with",
    "differs": "the device's value is not the one Mercury holds for it",
}


def _secrets_words(hostname: str, refused: list) -> str:
    each = "; ".join(f"{r['ref']} ({_WHY_WORDS[r['why']]})" for r in refused)
    return (f"Not kept: {hostname}'s running configuration holds a secret Keep does not "
            f"record. Each of its secrets was compared with the value Mercury holds for the "
            f"reference committed intent names in its place: {each}. A changed or new secret "
            "is not kept by Keep, which records only a secret whose value Mercury already "
            "holds. Nothing was written.")


def _clear_words(hostname: str, lines: list, found: list) -> str:
    said = "; ".join(lines[:6] + found[:6])
    more = len(lines) + len(found) - min(len(lines), 6) - min(len(found), 6)
    return (f"Not kept: the intent Keep would write for {hostname} holds a secret in clear, "
            f"which the parser leaves in its line rather than move to a reference: {said}"
            + (f"; and {more} more" if more > 0 else "") + ". Keep never writes a secret "
            "value into intent. Nothing was written.")


# ── the plan, the preview and the commit ─────────────────────────────────────

def keep_hash(text: str, golden_commit: str, base: str, rows, edit=None) -> str:
    """What the confirm binds: the kept document, the golden's commit (never a hash over its
    text, which holds its secrets), the version of intent it was merged into, the lines a
    deploy of it would send (*rows*) and what the edit changes (*edit*), each the rows' texts,
    None when nothing was rendered."""
    h = hashlib.sha256()
    for part in (text, golden_commit, base, "\n".join(rows or ()), "\n".join(edit or ())):
        h.update((part or "").encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()[:16]


#: Each part the confirm binds, in words, for the refusal naming what moved.
BOUND_WORDS = {"document": "the kept document", "golden": "its saved config",
               "base": "the version of intent it was merged into",
               "deploy": "what a deploy would send", "edit": "what the edit changes"}


#: The checks a keep passes, in `plan`'s order, each a refusal's ``stage`` (the validator's,
#: which has none, read from ``refused_by``), then those made at the confirm (`commit`); the
#: card draws each passed, failed or not reached (board restore-or-keep B and D). ``{host}``
#: is the device's name.
CHECKS = (
    ("device", "{host} is in its network's inventory"),
    ("intent", "{host} has full intent, not only onboarding's bootstrap: Seed is not the path"),
    ("saved", "Its saved config is what it runs, as far as the last drift check read: one the "
              "device has left would keep what it ran before the change"),
    ("parse", "Its saved config parses through its platform's parser"),
    ("format", "Its committed intent round-trips through Mercury's formatting, so no comment "
               "or layout is lost"),
    ("profile", "What {host} inherits from its network's layers and profile is read, and stays "
                "inherited"),
    ("reference", "Each reference intent names where a line holds a secret is one a line can "
                  "carry"),
    ("secrets", "Each secret its saved config holds is the value Mercury holds for the "
                "reference intent names in its place, compared in memory; none is shown"),
    ("clear", "No secret value in clear in the kept intent"),
    ("validator", "The kept document passes the Intent editor's check: it parses, names {host}, "
                  "and every key is one intent reads where it sits"),
)
#: The checks `commit` makes besides `plan`'s, each where it makes it: the version and the
#: hold before the plan runs again, the hash after it.
BEFORE_PLAN = (
    ("base", "{host}'s intent is still the version this preview merged into: if it moved, "
             "nothing is written"),
    ("busy", "{host} is held while it commits; another operation on it refuses this by name"),
)
AFTER_PLAN = (
    ("moved", "What Keep commits is what this preview binds: if its saved config, the merge or "
              "what a deploy would send moved, nothing is written"),
)
#: Keep's steps, as its confirm takes them (its How it works page names each): the checks
#: before the plan runs again, the plan's own, the hash, then the one commit.
STEPS = tuple(s for s, _w in BEFORE_PLAN + CHECKS + AFTER_PLAN) + ("commit",)
#: A refusal's stage drawn as another's check: the confirm's bound parts are the hash's, and a
#: device no longer managed is the hold's refusal.
_DRAWN_AS = {"bound": "moved", "management": "busy"}


def checks(answer: dict, hostname: str, at_confirm: bool = False) -> list:
    """``[{"stage", "state", "words"}]`` for *answer*, a preview's (`preview`) or, with
    *at_confirm*, a confirm's (`commit`), in the order its code makes them: each passed
    ``pass``, the refusing one ``fail``, those after it ``not_reached``; on a preview, the
    confirm's own ``at_apply`` (or ``not_reached`` when the preview was refused): the states
    every operation card's checks draw (`op_details`). The
    validator's refusal names no stage (``refused_by``); one this list does not name is
    drawn failing its first check."""
    stage = "" if answer.get("ok") else (answer.get("stage") or (
        "validator" if answer.get("refused_by") == "validator" else "device"))
    stage = _DRAWN_AS.get(stage, stage)
    order = list(BEFORE_PLAN + CHECKS + AFTER_PLAN) if at_confirm else list(CHECKS)
    names = [s for s, _w in order]
    at = names.index(stage) if stage in names else (len(names) if not stage else 0)
    out = [{"stage": s, "words": w.format(host=hostname),
            "state": "pass" if i < at else "fail" if i == at else "not_reached"}
           for i, (s, w) in enumerate(order)]
    if not at_confirm:
        out += [{"stage": s, "words": w.format(host=hostname),
                 "state": "at_apply" if not stage else "not_reached"}
                for s, w in BEFORE_PLAN + AFTER_PLAN]
    return out


def _bound(text: str, golden_commit: str, base: str, rows, edit) -> dict:
    """The parts the hash binds, each short (a commit or blob by its first 12 characters, the
    rest by a digest of what is drawn, which holds references and masked lines only): what the
    preview hands back, so a confirm refused names the part that moved and both values."""
    def digest(part) -> str:
        return hashlib.sha256((part or "").encode("utf-8")).hexdigest()[:12]
    return {"document": digest(text), "golden": (golden_commit or "")[:12],
            "base": (base or "")[:12], "deploy": digest("\n".join(rows or ())),
            "edit": digest("\n".join(edit or ()))}


def _ref(list_name: str):
    from modules.nsot import listref
    return listref.resolve(list_name)


def _device(list_name: str, hostname: str):
    from modules.device import load_saved_devices
    return next((d for d in load_saved_devices(_ref(list_name).csv_path)
                 if d.get("hostname") == hostname), None)


def changed_since_saved(list_name: str, hostname: str) -> dict:
    """``{"changed", "text", "at"}``: whether the network's last drift check found *hostname*
    changed since its saved config, in the words and time the Overview's Since last capture row
    draws (`device_page.drift_row`, the one reading of that record). Saving the running config
    answers the drift record's row (`drift_check.answer_by_golden`), so a save clears it. A
    record that is absent, unreadable or never compared the device is not ``changed``: its
    words say which, and the card draws them. Contacts no device."""
    from modules import device_page

    row = device_page.drift_row(_ref(list_name), hostname)
    return {"changed": bool(row.get("open")), "text": row.get("text") or "",
            "at": row.get("at") or ""}


def _seed_words(hostname: str, state: str) -> str:
    what = ("no committed intent" if state == "never" else
            "only the bootstrap onboarding committed")
    return (f"Not kept: {hostname} has {what}, and Keep merges the device into FULL intent. "
            f"Start intent from saved config, on its Device page, is the path for a device without it. Nothing "
            "was written.")


def _account_names(doc: dict) -> dict:
    """``{read-only account reference: the account's name}`` for each ``users`` entry naming one,
    from the credential store's account (`hostvars.read_account_users`: the name only)."""
    from modules.nsot import hostvars

    if not any(isinstance(u, dict) and hostvars.read_account_profile(u.get("secret_ref"))
               for u in doc.get("users") or []):
        return {}
    done = hostvars.read_account_users(doc, decide=False)
    return {str(u["secret_ref"]): str(u.get("name") or "") for u in done.get("users") or []
            if isinstance(u, dict) and hostvars.read_account_profile(u.get("secret_ref"))
            and not str(u.get("name") or "").startswith("<missing-secret:")}


def _inherited(list_name: str, hostname: str, committed: dict, platform: str) -> dict:
    """What *hostname* inherits, read once: ``{"effective"}`` (its committed intent with its
    network's layers and profile, `profile.effective_for`), ``{"layers"}`` (what its layers give
    alone: the same chain with no profile, over an intent holding only the device's own
    declines), ``{"profile", "role"}`` (the profile it takes and its role, for the profile's own
    strip)."""
    from modules.nsot import profile

    repo = _ref(list_name).repo_dir
    effective = profile.effective_for(repo, list_name, hostname, committed, platform)
    declines = {"profile_exclude": committed["profile_exclude"]} \
        if committed.get("profile_exclude") else {}
    # `doc={}`: no profile, so the chain answers the layers merged under the declines alone.
    layers = profile.effective_for(repo, list_name, hostname, declines, platform, doc={}) or {}
    layers = {k: v for k, v in layers.items() if k not in ("secret_refs", "profile_exclude")}
    return {"effective": effective, "layers": layers,
            "profile": profile.read_for(list_name, repo)["doc"],
            "role": profile.role_of(list_name, hostname)}


def _less_inherited(list_name: str, hostname: str, doc: dict, platform: str,
                    inherits: dict, kept: list) -> dict:
    """*doc* less what *hostname* inherits, each source judged by its own merge rule: its layers'
    values by the layers' (`intent_layers.KEYS`, entry by entry), its profile's by the
    profile's (`profile.strip_inherited`: `KEYED_LISTS` entry by entry, any other list whole).
    Then, as a constraint and not a rule: each top-level key whose value with what it inherits
    (`profile.effective_for`) is not the value *doc* has with it (a layer overriding a value the
    device shares with the profile) is put back as *doc* holds it, so the kept intent with what
    it inherits is always what the device runs; each put back is said in *kept*."""
    from modules.nsot import intent_layers, profile

    out = profile.strip_given(doc, inherits["layers"], keyed=intent_layers.KEYS, whole=WHOLE)
    if inherits["profile"]:
        out = profile.strip_inherited(out, inherits["profile"], platform, inherits["role"],
                                      whole=WHOLE)
    repo = _ref(list_name).repo_dir
    keyed = set(profile.KEYED_LISTS) | set(intent_layers.KEYS)

    def alike(value, path=""):
        # A keyed list's merge places the device's entries first and the inherited after, so
        # its order says where an entry came from, never what the device runs: compared as a
        # set. Any other list is one value, its order its own.
        if isinstance(value, dict):
            return {k: alike(v, f"{path}.{k}" if path else str(k)) for k, v in value.items()}
        if isinstance(value, list):
            items = [alike(v, path) for v in value]
            return sorted(items, key=lambda v: json.dumps(v, sort_keys=True, default=str)) \
                if path in keyed else items
        return value

    want = profile.effective_for(repo, list_name, hostname, doc, platform) or {}
    have = profile.effective_for(repo, list_name, hostname, out, platform) or {}
    for key in sorted((set(want) | set(have)) - {"secret_refs"}):
        if alike(want.get(key), key) != alike(have.get(key), key):
            if key in doc:
                out[key] = copy.deepcopy(doc[key])
            else:
                out.pop(key, None)
            kept.append(f"{key} kept as the device's own: with what it inherits it would differ "
                        "from what the device runs")
    return out


def plan(list_name: str, hostname: str, text: str = None, base: str = None) -> dict:
    """The kept intent for *hostname*: its capture parsed (Seed's), merged into committed intent
    (*text*, at blob *base*; HEAD's when not given), less what it inherits, its secrets judged,
    the result checked by the editor's own validator. ``{"ok": True, "text", "was", "base",
    "golden", "golden_commit", "kept", "kept_keys", "renames"}`` (names only), or the refusal.
    Writes nothing."""
    from modules.nsot import differs, hostvars, intent_edit, profile, seed

    device = _device(list_name, hostname)
    if device is None:
        return _refusal(404, "device", f"Not kept: {hostname} is not in {list_name}'s "
                                       "inventory. Nothing was written.")
    if text is None:
        opened = intent_edit.open_doc(list_name, hostname)
        if not opened["ok"]:
            if opened.get("committed") is False:
                return _refusal(409, "intent", _seed_words(hostname, "never"))
            return _refusal(409, "intent", (
                f"Not kept: {hostname}'s committed intent could not be opened: "
                f"{opened.get('error') or 'no reason was given'}. Nothing was written."))
        text, base = opened["yaml"], opened["base"]
    since = changed_since_saved(list_name, hostname)
    if since["changed"]:
        return _refusal(409, "saved", (
            f"Not kept: Keep takes intent from {hostname}'s saved config, and the last drift "
            f"check found {hostname} has changed since it ({since['text']}): keeping now would "
            "record what it ran before the change. Save its running config first, then keep it. "
            "Nothing was written."), since_saved=since)
    entry = seed.entry_for(list_name, device)
    if entry["error"]:
        return _refusal(409, "parse", f"Not kept: {entry['error']}. Nothing was written.")
    try:
        committed_doc = hostvars.from_yaml(text)
    except Exception:                                 # noqa: BLE001 (the validator says why)
        committed_doc = None
    if isinstance(committed_doc, dict) and hostvars.is_bootstrap_only(committed_doc):
        return _refusal(409, "intent", _seed_words(hostname, "bootstrap"))
    checked = intent_edit.validate(hostname, text, list_name)
    if not checked["ok"]:
        return {**checked, "refused_by": "validator", "error": (
            f"Not kept: {hostname}'s committed intent is refused by the editor's check: "
            + checked["error"])}
    committed = checked["parsed"]
    # Keep writes the whole document through the serialiser, so a hand-formatted one would
    # lose its comments or layout silently (the intent patch's rule, `intent_patch`).
    if hostvars.to_yaml(committed) != text:
        return _refusal(409, "format", (
            f"Not kept: {hostname}'s committed intent is hand-formatted: it does not round-trip "
            "through Mercury's serialiser, so writing the kept intent would silently drop its "
            "comments or layout. Normalise the formatting… on its Configuration tab first. Nothing "
            "was written."))
    try:
        inherits = _inherited(list_name, hostname, committed, entry["platform"])
    except profile.ProfileRefused as exc:
        return _refusal(409, "profile", f"Not kept: what {hostname} inherits cannot be read: "
                                        f"{exc}. Nothing was written.")
    parsed = entry["_host_vars"]
    merged = merge(committed, parsed, _account_names(inherits["effective"]),
                   inherits["effective"], vtp_mode=differs.vtp_mode(entry["_golden"]))
    if not merged["ok"]:
        return merged
    refused = secrets_held(list_name, hostname, parsed.get("secrets") or {}, merged["renames"])
    if refused:
        return _refusal(409, "secrets", _secrets_words(hostname, refused),
                        refs=[r["ref"] for r in refused])
    try:
        doc = _less_inherited(list_name, hostname, merged["doc"], entry["platform"], inherits,
                              merged["kept"])
    except profile.ProfileRefused as exc:
        return _refusal(409, "profile", f"Not kept: what {hostname} inherits cannot be read: "
                                        f"{exc}. Nothing was written.")
    doc["secret_refs"] = hostvars.named_refs({k: v for k, v in doc.items()
                                              if k != "secret_refs"})
    new_text = hostvars.to_yaml(doc)
    lines, found = lines_in_clear(new_text), values_in_clear(entry["_golden"], new_text)
    if lines or found:
        return _refusal(409, "clear", _clear_words(hostname, lines, found))
    checked = intent_edit.validate(hostname, new_text, list_name)
    if not checked["ok"]:
        return {**checked, "refused_by": "validator", "error": (
            "Not kept: the kept intent is refused by the editor's check: " + checked["error"])}
    return {"ok": True, "text": new_text, "was": text, "base": base,
            "golden": entry["golden"], "golden_commit": entry["_golden_commit"],
            "since_saved": since, "kept": merged["kept"], "kept_keys": merged["kept_keys"],
            "renames": merged["renames"]}


def _rendered(list_name: str, hostname: str, got: dict) -> tuple:
    """``(shown, rows, edit)``: the editor's preview of the kept text (its two diffs), the texts
    of the lines a deploy of it would send and of what the edit changes; ``(None, None, None)``
    when the text is what is committed (nothing rendered)."""
    from modules.nsot import intent_edit

    if got["text"] == got["was"]:
        return None, None, None
    shown = intent_edit.preview(list_name, hostname, got["text"])
    diffs = shown.get("diffs") or {}
    return (shown, [r["text"] for r in diffs.get("deploy_rows") or []],
            [r["text"] for r in diffs.get("edit_rows") or []])


def preview(list_name: str, hostname: str) -> dict:
    """What Keep would commit for *hostname*: the kept document handed to `intent_edit.preview`
    exactly (its two diffs), with ``hash`` (what the confirm binds), ``base``, ``golden``,
    ``kept``, ``yaml`` (the document, masked), ``deploy_sends`` (the lines a deploy of it would
    still send) and ``at_device`` (none: a true keep). An unchanged intent renders nothing and
    claims neither. Writes nothing."""
    from modules.redact import redact_text

    got = plan(list_name, hostname)
    if not got["ok"]:
        return got
    shown, rows, edit = _rendered(list_name, hostname, got)
    carried = {"hash": keep_hash(got["text"], got["golden_commit"], got["base"], rows, edit),
               "bound": _bound(got["text"], got["golden_commit"], got["base"], rows, edit),
               "base": got["base"], "golden": got["golden"], "kept": got["kept"],
               "since_saved": got["since_saved"],
               "yaml": redact_text(got["text"])}
    if shown is None:
        return {"status": 200, "ok": True, "changed": False, **carried, "message": (
            f"Nothing to keep: {hostname}'s intent is unchanged: it is already what Keep "
            f"writes from its saved config {got['golden']}. Nothing was rendered, so what a deploy "
            "would send is its own preview's to say.")}
    if not shown.get("ok"):
        return shown
    diffs = shown.get("diffs") or {}
    sends, departs = int(diffs.get("sent") or 0), int(diffs.get("departs") or 0)
    rendering = got["kept_keys"] if sends else []
    said = [f"Keep records {hostname} as it runs (its saved config {got['golden']})"]
    if sends:
        said.append(
            f"a deploy of this intent would still send {W.counted(sends, 'line')}, each named in what a "
            "deploy would send (a section the network's profile gives it, or a line the "
            "template renders and the device lacks)"
            + ("; it keeps from committed intent what the parse does not model, which a "
               "deploy may render: " + ", ".join(rendering) if rendering else ""))
    if departs:
        said.append(
            f"the device holds {W.counted(departs, 'line')} this intent does not, each named in how the "
            "device departs, which a merge-only deploy leaves in place")
    words = (said[0] + ": a deploy of this intent sends nothing, and the device holds "
             "nothing it does not." if len(said) == 1 else
             said[0] + ", and " + "; and ".join(said[1:]) + ": until that is settled the "
             "device does not read as at intent.")
    return {**shown, "changed": True, "at_device": sends == 0 and departs == 0,
            "deploy_sends": sends, "departs": departs, "kept_rendering": rendering,
            **carried, "message": words}


def _sent_trailers(rows) -> list:
    """The commit's record of what a deploy of the kept intent would send: its count and each
    line, masked, the first `TRAILER_LINES`."""
    from modules.redact import redact_text

    rows = list(rows or [])
    out = [f"Deploy-Sends: {len(rows)}"]
    out += [f"Deploy-Line: {redact_text(r)}" for r in rows[:TRAILER_LINES]]
    if len(rows) > TRAILER_LINES:
        out.append(f"Deploy-Line: and {len(rows) - TRAILER_LINES} more")
    return out


def _confirmed_parts(bound):
    """The confirm's *bound* parts as the preview's own shape: ``{part: short string}`` for the
    parts `BOUND_WORDS` names (each the client's, cut to 12 characters), ``{}`` for none; or
    None when *bound* is no mapping."""
    if bound is None:
        return {}
    if not isinstance(bound, dict):
        return None
    return {part: str(bound[part])[:12] for part in BOUND_WORDS if bound.get(part) is not None}


def _moved_words(bound: dict, now: dict) -> str:
    """Each bound part whose value moved, with both values; "" when *bound* names none."""
    moved = [f"{words} ({bound[part]} then, {now[part]} now)"
             for part, words in BOUND_WORDS.items()
             if part in bound and bound[part] != now[part]]
    return "; ".join(moved)


def commit(list_name: str, hostname: str, confirm: str, base: str, actor: str,
           summary: str = "", bound: dict = None) -> dict:
    """Commit the keep the person confirmed by *confirm* (the preview's ``hash``), merged into
    the version previewed (*base*) and rendered again, as *actor*, the device held: refused
    when the hash computed now is another (the golden, the parse, the merge, what a deploy
    would send or what the edit changes moved; named, from the preview's *bound* parts when
    the confirm carries them), and by `intent_edit.commit` when intent moved since *base*. One
    commit, ``Source: keep``, recording what a deploy would send."""
    from modules.nsot import device_ops, hostvars, intent_edit

    base, confirm = (base or "").strip(), (confirm or "").strip()
    parts = _confirmed_parts(bound)
    if parts is None:
        return _refusal(400, "bound", (
            f"Not kept: the confirm's bound parts are a {type(bound).__name__}, and the "
            "preview hands back a mapping of its parts. Nothing was written. Preview the keep "
            "again."))
    if not base or not confirm:
        return _refusal(400, "base", (
            f"Not kept: the confirm did not say which version of {hostname}'s intent and which "
            "preview it was for. Nothing was written. Preview the keep again."))
    text = hostvars.blob_text(_ref(list_name).repo_dir, base)
    if text is None:
        return _refusal(409, "base", (
            f"Not kept: the version this keep was previewed on ({base[:12]}) is not in "
            f"{hostname}'s repository. Nothing was written. Preview the keep again."))
    try:
        with device_ops.hold(list_name, hostname, OPERATION, actor):
            got = plan(list_name, hostname, text=text, base=base)
            if not got["ok"]:
                return got
            shown, rows, edit = _rendered(list_name, hostname, got)
            if shown is not None and not shown.get("ok"):
                return shown
            now = keep_hash(got["text"], got["golden_commit"], base, rows, edit)
            if now != confirm:
                current = _bound(got["text"], got["golden_commit"], base, rows, edit)
                which = _moved_words(parts, current)
                return _refusal(409, "moved", (
                    f"Not kept: what Keep would commit for {hostname} moved since the preview: "
                    + (which + ". " if which else "")
                    + f"The preview's hash was {confirm[:16]}, and the one computed now from its "
                    f"saved config {got['golden']} is {now}. Nothing was written. Preview the keep "
                    "again."), hash=now, bound=current)
            out = intent_edit.commit(
                list_name, hostname, got["text"],
                summary or f"kept as it runs (its saved config {got['golden']})", base, actor,
                source=SOURCE,
                extra_trailers=[f"Kept-From: {hostname}@{got['golden']}"] + _sent_trailers(rows))
    except device_ops.NotManaged as exc:
        return _refusal(409, "management", f"Not kept: {exc}. Nothing was written.")
    except device_ops.DeviceBusy as exc:
        return _refusal(409, "busy", f"Not kept: {exc}. Nothing was written.")
    except device_ops.HoldsUnreadable as exc:
        return _refusal(409, "busy", (
            f"Not kept: whether another operation holds {hostname} could not be read ({exc}), "
            "so it is not held for Keep. Nothing was written."))
    return {**out, "kept": got["kept"], "golden": got["golden"]}
