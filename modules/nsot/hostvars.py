"""nsot/hostvars.py

Reading and writing extracted ``host_vars`` YAML.

Two stores, and the distinction is the whole point.

``config_repo/.nsot/staging/host_vars/<device>.yml`` is **gitignored scratch**:
what the extractor read off a captured config. It is a proposal.

``config_repo/host_vars/<device>.yml`` is **committed intent**: what the network
is supposed to look like, reviewed by a person and recorded in git. This is the
only intent source on the deploy path.

Deriving intent by parsing the device's current configuration makes intent a
function of current state, which guarantees an empty diff by construction — the
same error as comparing a masked render against itself. Both sides come from
one source, so the comparison cannot say anything. A device with no committed
intent has nothing to deploy *toward*, and is marked ``bootstrap`` and not
deployable rather than having its status quo treated as its goal.

Secrets never appear in YAML. The extractor replaces every secret value with a
``secret_ref`` and hands the value to the credential store. For a hashed secret
the *value is the hash string* — ``9 $9$…`` carries a per-hash salt and cannot
be regenerated, so the store holds it verbatim and the template emits it
verbatim. Storing plaintext there would make those lines fail every round trip,
permanently.
"""

import contextlib
import contextvars
import copy
import logging
from modules import words as W
import os
import re

from modules.nsot.features import dhcp as _dhcp, ospf as _ospf, rip as _rip
from modules import filestore

log = logging.getLogger(__name__)

STAGING_REL = os.path.join(".nsot", "staging", "host_vars")

#: Committed intent, version-controlled. Never gitignored.
COMMITTED_REL = "host_vars"


class SecretLeak(ValueError):
    """A resolved secret value reached something that gets committed."""


class NonPrintableContent(ValueError):
    """Committed intent contains a character an IOS CLI cannot accept."""

#: Secret kinds that must be emitted verbatim and never re-derived.
HASH_KINDS = ("secret", "password")


def staging_dir(repo: str) -> str:
    path = os.path.join(repo, STAGING_REL)
    filestore.make_dirs(path)
    return path


def staging_path(repo: str, hostname: str) -> str:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in hostname)
    return os.path.join(staging_dir(repo), f"{safe}.yml")


def unmodelled_children(children) -> list:
    """An unmodelled block's children in the one shape intent holds them, the shape the device
    prints them in (C2700, the operator, 2026-11-07): each child's text with whatever leading
    whitespace it carries replaced by one space per depth.

    A child is a child by structure, never by what was typed in front of it. Its depth is the
    whitespace it carries, at least 1 (a child is inside its block) and at most one deeper than
    the child before it (IOS enters one mode at a time, so its own output never skips a level):
    ``path x`` typed with no space is ``" path x"``, ``"    path x"`` typed first is
    ``" path x"``, and a parser's capture (``" key 1"``, ``"  key-string …"``) is unchanged, so a
    document already holding indented children reads as it did and nothing indents twice. A
    child of a child keeps its depth as the device printed it, one space more than its parent.

    The trap this closes: two devices' intent held ``path …`` with no leading space, the shipped
    template emitted children verbatim, the program sent was flat (``archive`` then a global
    ``path …``), IOS took it in archive mode and printed it nested, and verify's read-back, keyed
    on (section, line), missed both. A blank child is kept as it stands (nothing renders it)."""
    out, previous = [], 0
    for raw in children or []:
        if not isinstance(raw, str):
            out.append(raw)
            continue
        body = raw.lstrip()
        if not body:
            out.append(raw)
            continue
        depth = min(max(len(raw) - len(body), 1), previous + 1)
        out.append(" " * depth + body)
        previous = depth
    return out


def normalise_unmodelled(entries) -> list:
    """*entries* (an intent's top-level ``unmodeled``) with each block's children in their one
    shape (`unmodelled_children`). Read and written alike: the serialiser writes it, the
    renderer renders it, and the comparisons read it, so a child typed flat and one stored
    indented are the same line everywhere. A new list; *entries* is not changed."""
    out = []
    for entry in entries or []:
        if isinstance(entry, dict) and "children" in entry:
            entry = dict(entry, children=unmodelled_children(entry.get("children")))
        out.append(entry)
    return out


def to_yaml(host_vars: dict) -> str:
    """Serialise host_vars deterministically, with secrets removed.

    ``sort_keys=True`` matters: the fixed-point test requires that extracting
    twice produces byte-identical YAML, and dict ordering would otherwise make
    that depend on insertion order.
    """
    import yaml

    payload = {k: v for k, v in host_vars.items() if k != "secrets"}
    # `lineno` points into the source document, not the model. Rendering moves
    # lines around, so keeping it would break the fixed-point property for a
    # reason that has nothing to do with what was extracted. Each block's children are
    # written in their one shape (C2700): a child typed with no leading space is written
    # with its depth's.
    payload["unmodeled"] = [
        {k: v for k, v in entry.items() if k != "lineno"} if isinstance(entry, dict) else entry
        for entry in normalise_unmodelled(host_vars.get("unmodeled", []))
    ]
    # Idempotent over its own output. ``secrets`` is stripped on the way out,
    # so recomputing the refs from it on a second pass yielded an empty list
    # and silently destroyed them: to_yaml(from_yaml(to_yaml(x))) lost every
    # secret_ref. The existing fixed-point test could not see this — it runs
    # parse → render → parse, and both of those inputs come from the parser
    # and therefore always carry ``secrets``. The serialiser's own round trip
    # was never exercised.
    if "secrets" in host_vars:
        payload["secret_refs"] = sorted((host_vars.get("secrets") or {}).keys())
    else:
        payload["secret_refs"] = sorted(host_vars.get("secret_refs") or [])
    return yaml.safe_dump(payload, sort_keys=True, default_flow_style=False,
                          allow_unicode=True, width=10000)


#: The safe loader parsing intent: libyaml's where PyYAML was built with it (C2330: the same
#: values, about 8x faster on the repository's own YAML; every Needs attention read parsed
#: each device's intent with the pure-Python one, half the computation), else PyYAML's own.
def _safe_loader():
    """libyaml's safe loader where installed (`yaml_load.loader`)."""
    from modules import yaml_load
    return yaml_load.loader()


def from_yaml(text: str) -> dict:
    from modules import yaml_load
    return yaml_load.safe_load(text) or {}


# ---------------------------------------------------------------------------
# Mercury's own formatting (C1693): every committed intent document is `to_yaml`'s output
# ---------------------------------------------------------------------------

def round_trips(text: str) -> bool:
    """Whether *text* is Mercury's own serialisation of itself, ``to_yaml(from_yaml(text)) ==
    text``: the property a patch needs (feature 7's, bulk intent's), which rewrite a document
    through the serialiser and refuse one whose comments or layout that would drop. False for
    text that does not parse, or parses to something other than a mapping."""
    import yaml

    try:
        doc = from_yaml(text or "")
    except yaml.YAMLError:
        return False
    return isinstance(doc, dict) and to_yaml(doc) == text


def _as_serialised(doc: dict) -> dict:
    """*doc* as every reader takes it, so a document and its serialisation compare equal when
    they say the same: an absent ``unmodeled`` is ``[]`` (`to_yaml` writes it so, and readers
    read it with that default), an unmodelled entry's ``lineno`` is a pointer into a source
    text, not intent (`to_yaml` drops it), and ``secret_refs`` is a set of names (`to_yaml`
    sorts it; `hydrate_secrets` reads each). An unmodelled block's children are read in their
    one shape (`unmodelled_children`, C2700): a child typed flat and the same child indented say
    the same. Anything else, ``secrets`` included, is compared as it stands."""
    out = dict(doc)
    out["unmodeled"] = [{k: v for k, v in e.items() if k != "lineno"} if isinstance(e, dict)
                        else e for e in normalise_unmodelled(doc.get("unmodeled") or [])]
    out["secret_refs"] = sorted(doc.get("secret_refs") or [], key=str)
    return out


def same_document(a: dict, b: dict) -> bool:
    """Whether two parsed intent documents say the same, as every reader takes them
    (`_as_serialised`): the test that a change of text is a change of formatting only."""
    return (isinstance(a, dict) and isinstance(b, dict)
            and _as_serialised(a) == _as_serialised(b))


def canonical(text: str, hostname: str = "") -> str:
    """*text* in Mercury's own formatting: `to_yaml` of its parse. Raises `ValueError` when it
    does not parse to a mapping, or when the serialisation would not be the same document
    (``secrets`` held in the text, which `to_yaml` never writes): writing it would change what
    the document says, so nothing is written and the refusal says which keys moved."""
    doc = from_yaml(text or "")
    if not isinstance(doc, dict):
        raise ValueError("host_vars must be a YAML mapping")
    out = to_yaml(doc)
    again = from_yaml(out)
    if not same_document(again, doc):
        moved = sorted(k for k in set(doc) | set(again)
                       if _as_serialised(doc).get(k) != _as_serialised(again).get(k))
        raise ValueError(
            f"{hostname or doc.get('hostname') or 'this document'}: Mercury's own formatting "
            f"of it would change what it says ({', '.join(moved) or 'its keys'}), so it is "
            "not written; remove what the serialiser does not keep (a secrets block holds "
            "values, and intent holds only secret_refs)")
    return out


def write_staged(repo: str, host_vars: dict) -> str:
    """Write an extraction to the staging area. Nothing is committed."""
    hostname = host_vars.get("hostname") or "unknown"
    path = staging_path(repo, hostname)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(to_yaml(host_vars))
    log.info("hostvars: staged %s (not committed)", path)
    return path


def read_staged(repo: str, hostname: str):
    path = staging_path(repo, hostname)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return from_yaml(fh.read())


# ---------------------------------------------------------------------------
# Committed intent
# ---------------------------------------------------------------------------

def committed_dir(repo: str) -> str:
    """Where committed intent lives. PURE: resolving it creates nothing.

    It called `os.makedirs()`, so every READ of intent created `host_vars/`:
    a deploy PLAN created a directory in the repository it was previewing
    (found 2026-09-26 when the suite first ran from a pristine checkout). The
    two writers create it at the moment they write, via `_ensure_dir()`.
    """
    return os.path.join(repo, COMMITTED_REL)


def _ensure_dir(path: str) -> str:
    filestore.make_dirs(os.path.dirname(path))
    return path


def _safe_hostname(hostname: str) -> str:
    """The on-disk form of a device name. **One producer.**

    It was inline in `committed_path()`, which was fine while that was the
    only reader. `committed_at_head()` reads the same file out of git and
    needs the identical spelling — a second copy of this mapping is how the
    working-tree reader and the git reader come to disagree about which file
    they are talking about, which is the class of defect this whole change is
    correcting.
    """
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in hostname)


def committed_path(repo: str, hostname: str) -> str:
    return os.path.join(committed_dir(repo), f"{_safe_hostname(hostname)}.yml")


def committed_rel(hostname: str) -> str:
    """The repo-relative path of a device's intent: what a commit stages for
    it, and nothing else (C175)."""
    return f"{COMMITTED_REL}/{_safe_hostname(hostname)}.yml"


def read_committed(repo: str, hostname: str):
    """Committed intent for *hostname*, or ``None`` if it has none.

    ``None`` is meaningful and must not be papered over: it means nobody has
    said what this device is supposed to look like.
    """
    # From GIT, never from disk (C104, 2026-09-27). This used to open the
    # working file, and the deploy plan, the baseline's intent comparison,
    # rotation and onboarding all read intent through here: so a hand edit
    # to host_vars/ that nobody committed was what got DEPLOYED, while
    # everything that says "committed" claimed otherwise. A working file
    # that differs is ignored and named in the log, once per path.
    raw, _state = committed_at_head(repo, hostname)
    if raw is None:
        return None
    if (_PROPOSED.get() or {}).get((os.path.realpath(repo), hostname)) is not None:
        # A plan's proposed intent stands in for the commit (`proposed`, C3646): the disk is
        # never compared with it, so a preview neither logs a difference nobody made nor marks
        # the path warned, which would have silenced a real hand edit later (C4739).
        return from_yaml(raw)
    path = committed_path(repo, hostname)
    try:
        with open(path, encoding="utf-8", newline="") as fh:
            on_disk = fh.read()
    except OSError:
        on_disk = None
    if on_disk != raw and path not in _INTENT_WORKTREE_WARNED:
        _INTENT_WORKTREE_WARNED.add(path)
        log.warning("hostvars: %s differs from its commit on disk; committed "
                    "intent is what every reader uses", os.path.relpath(path, repo))
    return from_yaml(raw)


#: Paths already warned about in this process (see read_committed).
_INTENT_WORKTREE_WARNED: set = set()


def read_pending(repo: str, hostname: str):
    """The intent text a commit about to be made carries for *hostname*: the file as its
    writer left it, which the commit's `git add` takes, or ``None`` when the commit removes it
    (C2103). Only for the commit that names the file; every other reader takes HEAD's
    (`read_committed`)."""
    try:
        with open(committed_path(repo, hostname), encoding="utf-8", newline="") as fh:
            return fh.read()
    except FileNotFoundError:
        return None


def list_committed(repo: str) -> list:
    directory = os.path.join(repo, COMMITTED_REL)
    if not os.path.isdir(directory):
        return []
    return sorted(f[:-4] for f in os.listdir(directory) if f.endswith(".yml"))


#: Below this, a stored value cannot be distinguished from ordinary config
#: text and value-checking it would refuse legitimate commits. ``admin`` is the
#: worked example: stored as a value it would trip on
#: ``username admin privilege 15``, and a false refusal blocks the entire
#: intent path behind an error that looks like a security incident.
MIN_CHECKABLE_SECRET = 8

#: Characters that continue a token. A match flanked by one of these is part of
#: a longer string and is not the secret — ``Secret12`` inside ``Secret123456``
#: is a different value, not a leak.
_TOKEN_CHAR = r"[A-Za-z0-9_]"
#: A YAML key as intent writes one: the only text `_locate` names as a field.
_KEY_SHAPE = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*")
#: The words of a text, for "shares no word with the value".
_WORDS = re.compile(r"[A-Za-z0-9_]+")


def _locate(text: str, value: str):
    """``(lineno, field)`` where *value* appears as a whole token, or ``None``. The field is the
    line's key (``options`` of ``- options: …``), named only when the text before the line's
    first colon is a key's shape and resembles *value* in no word, case aside (no word of
    either within the other); anything else is ``(list item)`` (the tier hand check,
    2026-11-28: a keyless item's whole text was named, then a value holding a colon had the
    part before it named, then a key equal to the value in another case, or holding a word of
    it, was named, each printing the value, or part of it, in the leak refusal's words)."""
    pattern = re.compile(f"(?<!{_TOKEN_CHAR})" + re.escape(value)
                         + f"(?!{_TOKEN_CHAR})")
    for lineno, line in enumerate(text.splitlines(), 1):
        if not pattern.search(line):
            continue
        key, colon, _rest = line.partition(":")
        head = key.strip()
        if head.startswith("-"):
            head = head[1:].strip()
        if not colon or not _KEY_SHAPE.fullmatch(head) or _resembles(head, value):
            head = ""
        return lineno, (head or "(list item)")
    return None


def _resembles(head: str, value: str) -> bool:
    """Whether *head* and *value* share any part, case aside: a word of the value within the
    head, or a word of the head within the value."""
    head, value = head.lower(), value.lower()
    return (any(word in head for word in _WORDS.findall(value))
            or any(word in value for word in _WORDS.findall(head)))


def list_name_for_repo(repo: str) -> str:
    """The device list a repo belongs to: ``data/lists/<slug>/config_repo``.

    Derived, not passed. A ``list_name`` parameter alongside a ``repo`` argument
    is two sources for one answer, and the audit found exactly that shape in
    ``restore.build_targets()`` — repo from the argument, inventory from a
    global. The repo path is already threaded everywhere and cannot disagree
    with the repo being written to.
    """
    return os.path.basename(os.path.dirname(os.path.abspath(repo)))


def assert_no_secret_values(text: str, hostname: str) -> None:
    """Refuse to write a resolved secret into something git will keep.

    The masking contract in one function: committed host_vars hold
    ``secret_refs`` — *names* — and the credential store holds values. A preview
    masks; a deploy resolves in memory and calls ``assert_no_mask()``. Nothing
    in between ever writes a value to disk.

    Checked structurally (no ``secrets:`` mapping) **and** by value, because the
    structural check alone would miss a value pasted into an unrelated field by
    a hand edit — exactly what the editor route makes possible.

    The value check is **deliberately incomplete**, and saying so matters more
    than the check. It skips anything shorter than
    :data:`MIN_CHECKABLE_SECRET` and requires a whole-token match, because a
    short stored value is indistinguishable from ordinary configuration text:
    a stored ``admin`` would refuse ``username admin privilege 15`` and take
    the whole intent path down behind an error that reads like a breach. Short
    secrets are covered by the structural refusal and by the extractor
    substituting refs at extraction time; they are not covered here, and
    pretending otherwise would be worse than the gap.
    """
    if "\nsecrets:" in "\n" + text:
        raise SecretLeak(
            f"{hostname}: committed host_vars must not contain a 'secrets' "
            "mapping — values live in the credential store, names in secret_refs")

    from modules.credentials import (get_template_secret, list_template_secrets,
                                     split_template_secret_key)

    # EVERY list's secrets, narrowed only by device. This is a leak guard, and
    # narrowing it by list would make a wrong list derivation silently check
    # nothing — a guard that fails open. Scanning wider costs a few string
    # searches and cannot produce a false negative; the device narrowing is
    # pre-existing and deliberate (see the docstring).
    for entry in list_template_secrets():
        name = entry["name"]
        if split_template_secret_key(name)[1] != hostname:
            continue
        value = get_template_secret(name)
        if not value or len(value) < MIN_CHECKABLE_SECRET:
            if value:
                log.debug("hostvars: %s is shorter than %d characters — not "
                          "value-checked", name, MIN_CHECKABLE_SECRET)
            continue
        found = _locate(text, value)
        if found:
            lineno, field = found
            raise SecretLeak(
                f"{hostname}: the resolved value of secret '{name}' appears on "
                f"line {lineno}, in field '{field}'. Commit the secret_ref "
                f"('{name.split(':', 1)[1]}') instead — the value belongs in "
                "the credential store.")

    # Every profile's read-only account (C2657): one value for every device, so every device's
    # intent is checked for it; its reference is committed, never its password.
    from modules.credentials import read_account_login, read_accounts
    for profile in read_accounts():
        value = read_account_login(profile)["password"]
        if len(value) < MIN_CHECKABLE_SECRET:
            continue
        found = _locate(text, value)
        if found:
            lineno, field = found
            raise SecretLeak(
                f"{hostname}: the read-only account of profile '{profile}' has its password on "
                f"line {lineno}, in field '{field}'. Commit its reference "
                f"('{READ_ACCOUNT_PREFIX}{profile}') instead — the value belongs in the "
                "credential store.")


def assert_printable(text: str, hostname: str) -> None:
    """Refuse intent containing anything an IOS CLI cannot accept.

    The first boundary. Catching it here means the character never reaches a
    plan, so nobody confirms a command list that cannot be sent. The deploy
    path checks again before connecting — this is a value an operator types,
    and a guard on typed input belongs where the typing happens *and* where the
    sending happens.
    """
    from modules.nsot import normalize

    # Line by line, so each place is the line and the column a person sees in an editor
    # (C767: the newlines were stripped and the column counted across the whole file). What
    # is refused is unchanged: every character outside 0x20-0x7E but the newlines.
    found = [(lineno, column, char, code)
             for lineno, line in enumerate(text.split("\n"), 1)
             for column, char, code in normalize.find_non_printable(line)]
    if found:
        where = ", ".join(f"{char!r} (U+{code:04X}) at line {lineno}, column {column}"
                          for lineno, column, char, code in found[:3])
        if len(found) > 3:
            where += f", and {len(found) - 3} more"
        raise NonPrintableContent(
            f"{hostname}: host_vars contains {W.counted(len(found), 'character')} an IOS "
            f"CLI cannot accept — {where}. "
            "Use printable ASCII (0x20-0x7E); an em dash or a smart quote "
            "desynchronises the device's line parser and truncates the command.")


# ---------------------------------------------------------------------------
# The authoring schema: what a hand-written interface may omit, and what it
# may not misspell
# ---------------------------------------------------------------------------

#: Every key the interface macro reads, with the value that means "absent".
#:
#: **The template renders under `StrictUndefined`**, so a dict lacking any of
#: these raises `UndefinedError: 'dict object' has no attribute
#: 'no_switchport'` — for a key the author has never heard of and that does
#: nothing. A parser always emits all thirty, so every render this project had
#: ever done was fed a complete dict and the authoring path was the first to
#: meet it. That is the shortest distance between *"this tool lets you write
#: configuration"* and *"this tool doesn't"*.
#:
#: Filling an absent key with its falsy default changes **no output**: the
#: macro's `{% if i.x %}` emits nothing either way. `test_authoring_schema.py`
#: pins that against the whole fleet, and pins this set equal to what the
#: parsers actually emit — a second copy of a key list is how the two come to
#: disagree.
INTERFACE_DEFAULTS = {
    "name": "", "description": "", "ipv4": "", "vrf": "", "mtu": "",
    "negotiation": "", "encapsulation": "", "channel_group": "",
    "switchport_mode": "", "switchport_access_vlan": "",
    "switchport_trunk_encapsulation": "",
    "no_switchport": False, "shutdown": False, "no_shutdown": False,
    "ipv6_enable": False, "no_ip_address": False,
    "ipv6": [], "ipv6_nd": [], "ospf": [], "ospfv3": [], "ripng": [],
    "vrrp": [], "vrrp_groups": [], "mop": [], "ip_nat": [], "switchport": [],
    "switchport_trunk_vlans": [], "helper_addresses": [], "dhcpv6_relay": [],
    "hold_queue": [], "dampening": False, "unmodeled": [],
    # The routing packs' interface fields (K7, `modules/nsot/features`).
    "ospf_interface": {}, "ospfv3_interface": {}, "ripng_interface": [],
}


def complete_interfaces(host_vars: dict) -> dict:
    """*host_vars* with every absent interface key filled with its default.

    Returns a **copy**; the caller's document is never mutated, because the
    committed file is the record and a render must not edit it.
    """
    if not isinstance(host_vars, dict):
        return host_vars
    interfaces = host_vars.get("interfaces")
    if not isinstance(interfaces, list):
        return host_vars
    filled = []
    for entry in interfaces:
        if not isinstance(entry, dict):
            filled.append(entry)
            continue
        merged = {key: (copy.copy(value) if isinstance(value, (list, dict)) else value)
                  for key, value in INTERFACE_DEFAULTS.items()}
        merged.update(entry)
        filled.append(merged)
    return {**host_vars, "interfaces": filled}


def complete_schema(host_vars: dict) -> dict:
    """*host_vars* with every absent TOP-LEVEL key the parsers emit filled with its empty
    value (`BaseParser.SCHEMA_DEFAULTS`, the one list), then every absent interface key
    (`complete_interfaces`). Returns a copy.

    AN INTENT COMMITTED BEFORE ITS KEY EXISTED (C568, the operator's walk, 2026-10-07): P1
    added `source_interfaces` to the schema and to the shipped `_common.j2`; every intent on
    the host was committed before P1, without it, and the render of a device's own intent
    (Apply's measure of what the profile adds) raised on `v.source_interfaces` for all nine,
    so nothing could be deployed. A key the schema gains must not break an intent committed
    before it: absent is the key's empty value, which renders what a parser emitting it
    renders. A bootstrap intent stays one: its sections (`interfaces`, `routing`, ...) are not
    schema defaults, and the plan refuses it before any render."""
    if not isinstance(host_vars, dict):
        return host_vars
    from modules.nsot.parsers.base import BaseParser

    out = dict(host_vars)
    for key, default in BaseParser.SCHEMA_DEFAULTS.items():
        if key not in out:
            out[key] = copy.deepcopy(default)
    return complete_interfaces(out)


def unknown_interface_keys(host_vars: dict) -> list:
    """``[(index, key)]`` for interface keys nothing reads.

    **The opposite half of the same problem, and the silent one.**
    `StrictUndefined` catches a *missing* key and can never catch a
    *misspelled* one: `descripton` is simply never read, the line does not
    render, and nothing says a word. That is the failure a human author
    actually has — and before this, the noisy half fired on the keys they were
    right to omit while the quiet half said nothing about the key they got
    wrong.
    """
    found = []
    for index, entry in enumerate(host_vars.get("interfaces") or []):
        if not isinstance(entry, dict):
            continue
        for key in entry:
            if key not in INTERFACE_DEFAULTS:
                found.append((index, key))
    return found


#: The keys each section of intent holds whose keys intent knows (C1183, the operator, W4 step
#: 48, 2026-10-17: a BGP block one level up, `routing.asn` with `routing.bgp: null`, passed
#: every check and rendered nothing). A section is a dotted path from the top, `[]` for each
#: item of a list; "" is the top level (`known_top_level`). Each set is what the parsers emit
#: there (`BaseParser.parse` and its handlers; `tests/test_authoring_schema.py` reads every real
#: capture's parse against it) and what the shipped templates read there. A section not named
#: is open: its keys are data (`flags`, `http`, `source_interfaces`) or another reader's
#: (`bootstrap`, `profile_exclude`, `unmodeled_ack`), and nothing beneath it is judged here.
INTENT_SECTIONS = {
    "interfaces[]": frozenset(INTERFACE_DEFAULTS),
    "interfaces[].vrrp_groups[]": frozenset({"group", "family", "settings", "terminator"}),
    "routing": frozenset({"ospf", "ospfv3", "ripng", "rip", "bgp"}),
    "routing.bgp": frozenset({"asn", "settings", "neighbors", "networks",
                              "address_families"}),
    "routing.bgp.address_families[]": frozenset({"afi", "settings", "neighbors", "networks"}),
    # The routing feature packs' fields (K7, `modules/nsot/features`, docs/FEATURE_PACKS.md)
    # beside the lines no pack models (`settings`, `networks`, `raw`), which every intent
    # written before the packs holds.
    "routing.rip": frozenset({"settings", "networks", "neighbors"}) | frozenset(_rip.RIP),
    "routing.rip.timers": frozenset(_rip.TIMERS),
    "routing.rip.redistribute[]": frozenset(_ospf.REDISTRIBUTE),
    "routing.rip.default_information": frozenset(_rip.DEFAULT_INFORMATION),
    "routing.ospf[]": frozenset({"process", "vrf", "settings", "networks", "neighbors"})
    | frozenset(_ospf.PROCESS),
    "routing.ospf[].areas[]": frozenset(_ospf.AREA),
    "routing.ospf[].areas[].networks[]": frozenset(_ospf.NETWORK),
    "routing.ospf[].areas[].ranges[]": frozenset(_ospf.RANGE),
    "routing.ospf[].redistribute[]": frozenset(_ospf.REDISTRIBUTE),
    "routing.ospf[].default_information": frozenset(_ospf.DEFAULT_INFORMATION),
    "routing.ospfv3[]": frozenset({"process", "raw"}) | frozenset(_ospf.PROCESS_V3),
    "routing.ospfv3[].areas[]": frozenset(_ospf.AREA_V3),
    "routing.ospfv3[].areas[].ranges[]": frozenset(_ospf.RANGE),
    "routing.ospfv3[].redistribute[]": frozenset(_ospf.REDISTRIBUTE),
    "routing.ospfv3[].default_information": frozenset(_ospf.DEFAULT_INFORMATION),
    "routing.ripng[]": frozenset({"name", "raw"}) | frozenset(_rip.RIPNG),
    "routing.ripng[].redistribute[]": frozenset(_ospf.REDISTRIBUTE),
    "interfaces[].ospf_interface": frozenset(_ospf.INTERFACE),
    "interfaces[].ospfv3_interface": frozenset(_ospf.INTERFACE),
    "interfaces[].ripng_interface[]": frozenset(_rip.RIPNG_INTERFACE),
    # The DHCP server pack (Lab 9 A4, `modules/nsot/features/dhcp.py`): a router's own pools.
    "dhcp_server": frozenset(_dhcp.SERVER),
    "dhcp_server.excluded[]": frozenset(_dhcp.EXCLUDED),
    "dhcp_server.pools[]": frozenset(_dhcp.POOL) | frozenset(_dhcp.RAW_POOL),
    "dhcp_server.pools[].lease": frozenset(_dhcp.LEASE),
    # The configuration archive (H22, docs/HEAL_TO_INTENT.md 13f): its path alone.
    "archive": frozenset({"path"}),
    "logging":frozenset({"console", "settings", "hosts", "syslog"}),
    "logging.syslog": frozenset({"trap", "origin_id", "source_interface", "hosts",
                                 "heartbeat"}),
    "snmp": frozenset({"communities", "settings", "hosts"}),
    "snmp.communities[]": frozenset({"ref", "access"}),
    "snmp.hosts[]": frozenset({"address", "options"}),
    "spanning_tree": frozenset({"lines"}),
    "redundancy": frozenset({"settings"}),
    "control_plane": frozenset({"settings"}),
    "call_home": frozenset({"body"}),
    "vlans[]": frozenset({"id", "name", "extra"}),
    "users[]": frozenset({"name", "privilege", "secret_ref", "secret_kind"}),
    # The reads a custom privilege level may run (`modules/nsot/privilege_exec.py`).
    "privilege_exec[]": frozenset({"level", "command", "all"}),
    "tracks[]": frozenset({"id", "spec"}),
    "static_routes[]": frozenset({"family", "spec"}),
    "acls[]": frozenset({"type", "name", "entries"}),
    "lines[]": frozenset({"spec", "settings"}),
    "prefix_lists[]": frozenset({"name", "entries"}),
    "ip_sla[]": frozenset({"id", "settings"}),
    "telemetry[]": frozenset({"subscription", "settings"}),
    "pki_trustpoints[]": frozenset({"name", "settings"}),
    "vrfs[]": frozenset({"name", "settings", "address_families"}),
    "vrfs[].address_families[]": frozenset({"family", "settings", "terminator"}),
    "unmodeled[]": frozenset({"line", "children", "lineno"}),
}


def known_top_level() -> frozenset:
    """Every top-level key intent holds: what the parsers emit (`bulk_intent.known_top_level`,
    the schema's own list), what Mercury itself reads (`config_check.MERCURY_KEYS`), and
    `secrets`, which the secret guard refuses by name rather than this check."""
    from modules.nsot import bulk_intent, config_check
    return frozenset(bulk_intent.known_top_level() | set(config_check.MERCURY_KEYS)
                     | {"secrets"})


def _section_keys(section: str):
    return known_top_level() if section == "" else INTENT_SECTIONS.get(section)


def _read_under(key: str, near: str = "") -> list:
    """Every section that reads *key*, the top level as ``""``: those inside *near* (where the
    key was found) first, since a key one level up belongs there most often."""
    inside = (near + ".") if near else ""
    found = [s for s in [""] + sorted(INTENT_SECTIONS) if key in (_section_keys(s) or ())]
    return sorted(found, key=lambda s: (not (inside and s.startswith(inside)), s))


def unknown_keys(host_vars: dict, reads=None) -> list:
    """``[(path, key, read_under)]``, in document order, for every key of a known section that
    nothing reads THERE (C1183). *path* is the key's parent as a tuple (a list item by its
    index); *read_under* lists the sections that do read the key (a misplaced key), empty for
    a key no section reads. *reads*, the names the device's own template reads, lets a key no
    section knows through (a person's template may read a key the shipped one does not); a
    key the schema reads ELSEWHERE is refused whatever a template names."""
    found = []

    def walk(node, path, section):
        known = _section_keys(section)
        if known is None or not isinstance(node, dict):
            return
        for key, value in node.items():
            if key not in known:
                where = _read_under(key, section)
                if where or not (reads and key in reads):
                    found.append((path, key, where))
                continue
            child = f"{section}.{key}" if section else str(key)
            if isinstance(value, dict):
                walk(value, path + (key,), child)
            elif isinstance(value, list):
                for index, item in enumerate(value):
                    walk(item, path + (key, index), child + "[]")

    walk(host_vars if isinstance(host_vars, dict) else {}, (), "")
    return found


def dotted(path: tuple, key: str = "") -> str:
    """*path* (and *key*) as a person reads it: ``routing.bgp.address_families[0].asn``."""
    out = ""
    for part in tuple(path) + ((key,) if key != "" else ()):
        out += f"[{part}]" if isinstance(part, int) else (f".{part}" if out else str(part))
    return out


#: `vs_intent` answers *"what does my edit change"*, and "what is committed"
#: has to mean **committed**. See :func:`committed_at_head`.
NEVER_COMMITTED = "never_committed"
COMMITTED = "committed"


#: Proposed documents standing in for committed ones, ``{(repo's real path, hostname):
#: text}``, inside `proposed` only.
_PROPOSED = contextvars.ContextVar("hostvars_proposed", default=None)


@contextlib.contextmanager
def proposed(repo: str, texts: dict):
    """Inside the block, `committed_at_head` (and so every committed-intent reader, the deploy's
    plan among them) reads each of *texts* (``{hostname: text}``) as *repo*'s committed intent
    for that device: a fleet change's plan for each ticked device's own document (board FC phase
    2 (f); `intent_layers.proposed` is its twin for a layer). Writes nothing; the context
    variable keeps it to the caller's own thread and request."""
    real = os.path.realpath(repo)
    token = _PROPOSED.set({**(_PROPOSED.get() or {}),
                           **{(real, h): t for h, t in texts.items()}})
    try:
        yield
    finally:
        _PROPOSED.reset(token)


def committed_at_head(repo: str, hostname: str) -> tuple:
    """``(text | None, state)`` — committed intent read from **git**, not disk.

    `read_committed()` used to open the working file (it reads this now,
    C104), which was called correct for *"what would deploy"*: it was not,
    since a hand edit nobody committed was then deployed. The two are the same
    bytes only while nobody edits the file directly — and editing it directly
    is how a person actually works. Measured: with the file edited in place,
    the editor's `vs_intent` compared the edit against itself and was empty by
    construction, and `document_changed`, added precisely to disambiguate an
    empty diff, read the **same** working file and was fooled by the same
    cause. Two signals that look independent, sharing one source, so their
    agreement carried no information.

    Reads through :class:`repo.RefSource` with `host_vars/` declared, so the
    capability is bounded at the call site rather than by this function being
    careful.

    **Three states, not two.** `None` with :data:`NEVER_COMMITTED` is a
    different fact from committed-and-identical, and both currently render as
    an empty diff — the absent-versus-empty distinction that erased the
    settings file, arriving in the editor.
    """
    from modules.nsot.repo import RefSource

    stood = (_PROPOSED.get() or {}).get((os.path.realpath(repo), hostname))
    if stood is not None:
        return stood, COMMITTED
    source = RefSource(repo, "HEAD", allow=("host_vars/",))
    raw = source.read(f"{COMMITTED_REL}/{_safe_hostname(hostname)}.yml")
    if raw is None:
        return None, NEVER_COMMITTED
    return raw, COMMITTED


def committed_blob(repo: str, hostname: str):
    """The git blob id of *hostname*'s intent at HEAD, or None when none is committed.

    The editor's BASE (CONCURRENCY_AUDIT R2): the editor's GET hands it out with the text, the
    save sends it back, and a save whose base is no longer HEAD's blob is refused. Without it
    the last writer won silently: a person who opened r2 before another person's commit put
    their whole document back over it, and both saw success.
    """
    from modules.nsot.repo import git

    rc, out, _ = git(repo, "rev-parse", "--verify", "-q",
                     f"HEAD:{COMMITTED_REL}/{_safe_hostname(hostname)}.yml")
    return out if rc == 0 and out else None


def blob_text(repo: str, blob: str):
    """A blob's text, verbatim, or None when the object is not in the repository."""
    from modules.nsot.repo import git_raw

    rc, out, _ = git_raw(repo, "cat-file", "blob", blob)
    return out if rc == 0 else None


def last_intent_commit(repo: str, hostname: str) -> dict:
    """The newest commit that changed *hostname*'s intent: its short sha, time, actor and
    subject (`by`, the commit's `Actor:`), or {} when git has none (a refusal names who moved it)."""
    from modules.nsot.repo import git

    rc, out, _ = git(repo, "log", "-1",
                     "--format=%h%x1f%cI%x1f%(trailers:key=Actor,valueonly)%x1f%s",
                     "--", f"{COMMITTED_REL}/{_safe_hostname(hostname)}.yml")
    parts = out.split("\x1f") if rc == 0 and out else []
    if len(parts) < 4:
        return {}
    return {"commit": parts[0], "at": parts[1], "by": parts[2].strip(),
            "subject": parts[3]}


def intent_gap_note(repo: str, hostname: str) -> dict:
    """What the editor SAYS for a device with no committed intent.

    A state the payload carries and the screen does not name is the defect the
    state was added to prevent. And the same absence means opposite things:
    **mid-onboarding it is normal and expected**; for a device that has been
    in the fleet for weeks it is a gap — nothing has ever declared what that
    device should look like, so it is `bootstrap` and not deployable.
    """
    try:
        from modules.nsot import manifest as _m

        entry = _m.find_by_name(repo, hostname)[1] or {}
    except Exception:                          # noqa: BLE001
        entry = {}
    # PENDING IS DERIVED, NOT STORED. The manifest has no `pending` key --
    # `upsert_device(pending=True)` writes `onboarded_at` and leaves
    # `verified_at` None, and `manifest.pending_devices()` is the one place
    # that reads the pair. The first version of this function read
    # `entry["pending"]`, a field nothing writes, so every device answered
    # "not pending" and the mid-onboarding case was unreachable -- a field
    # declared and never written, which is the `next_ts` shape.
    is_pending = bool(entry.get("onboarded_at")) and not entry.get("verified_at")
    if is_pending:
        return {"severity": "info", "pending": True,
                "note": (f"{hostname} has no committed intent yet. It is "
                         "mid-onboarding, which is the normal state here — "
                         "intent is written once the device has been reached "
                         "and captured.")}
    since = entry.get("onboarded_at") or ""
    return {"severity": "warning", "pending": False, "onboarded_at": since,
            "note": (f"{hostname} has **no committed intent**"
                     + (f" and has been in the fleet since {since[:10]}"
                        if since else "")
                     + ". Nothing has ever declared what this device should "
                       "look like, so it is 'bootstrap' and cannot be "
                       "deployed. Seed it from its own capture (Extract, "
                       "review, Commit) and the next edit becomes a diff.")}


class PartialSyslogBlock(ValueError):
    """Committed intent carrying some of the syslog block and not the rest."""


#: The parts of the syslog block (NSOT_PLAN P.1), each with what it is for,
#: because a refusal that names a field without its purpose is one a reader
#: satisfies with any value.
SYSLOG_PARTS = {
    "trap": "the severity that leaves the device",
    # The device asserting its own name. Without it a Loopback0-sourced line
    # carries only an address, and the alert would key on an IP whose mapping
    # back to a NetBox name can go stale.
    "origin_id": "puts the hostname in every line, which the alert keys on",
    "source_interface": "the address the lines come from",
    "hosts": "where they go",
    "heartbeat": "the EEM interval that makes silence detectable",
}

#: Lines in `logging.settings` / `logging.hosts` that the block owns.
_SYSLOG_OWNED = {"trap": "trap ", "origin_id": "origin-id ",
                 "source_interface": "source-interface "}


def syslog_block_problems(host_vars: dict) -> list:
    """Why this intent's syslog block may not be committed; ``[]`` if it may.

    **One block, whole or absent.** Heartbeat, trap level, origin-id, source
    interface and hosts are one unit: a heartbeat with no host is silence
    nobody receives, and a host with no heartbeat is the pre-P.1 state in
    which "no lines" could not be told from "nothing happening". Absent is
    fine -- intent that predates P.1 is untouched -- and a partial block is
    refused with each missing part named.

    Also refused: the same fact in two places. A trap level in both
    ``logging.settings`` and the block renders twice, the device keeps the
    last, and the reader cannot tell which one is meant.
    """
    logging_ = (host_vars or {}).get("logging") or {}
    block = logging_.get("syslog")
    if not block:
        return []
    problems = []
    for part, purpose in SYSLOG_PARTS.items():
        value = block.get(part)
        missing = (not value) if part != "heartbeat" else not (
            isinstance(value, int) and value > 0)
        if missing:
            problems.append(f"syslog block has no {part} ({purpose})")
    for part, prefix in _SYSLOG_OWNED.items():
        if any(str(s).startswith(prefix) for s in logging_.get("settings") or []):
            problems.append(f"{part} is set in logging.settings as well as in "
                            "the syslog block -- one owner per fact")
    if logging_.get("hosts"):
        problems.append("logging.hosts is set as well as syslog.hosts -- one "
                        "owner per fact")
    return problems


#: Descriptions that are a run's notes, not the network's design (C428, the operator,
#: 2026-10-04: leftovers of live checks had sat in committed intent). Each pattern with why;
#: a refusal by resemblance is the safe direction, and it names the pattern it matched.
SESSION_DESCRIPTIONS = (
    (re.compile(r"\bNSoT-managed\s+-\s", re.I), "the tool's own test-run prefix"),
    (re.compile(r"\bsmoke\b", re.I), "a smoke run's note"),
    (re.compile(r"\bcheck\b", re.I), "a check run's note"),
    (re.compile(r"\b(?!VLAN\b)[A-Z]{2,5} ?\d{4}\b"), "a course code"),
)


def _descriptions(node, path="") -> list:
    """``[(path, value)]`` for every ``description`` anywhere in *node*."""
    out = []
    if isinstance(node, dict):
        for key, value in node.items():
            where = f"{path}.{key}" if path else str(key)
            if key == "description" and isinstance(value, str):
                out.append((where, value))
            else:
                out += _descriptions(value, where)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            out += _descriptions(value, f"{path}[{i}]")
    return out


def description_problems(host_vars: dict) -> list:
    """Why this AUTHORED intent's descriptions may not be committed; ``[]`` if they may: a
    description naming a test or a lab session (`SESSION_DESCRIPTIONS`). Like the syslog
    block's rule, this judges authored intent only: extracted intent records a device as it
    is, leftovers included, so they can be seen and changed."""
    problems = []
    for where, value in _descriptions(host_vars or {}):
        for rx, why in SESSION_DESCRIPTIONS:
            m = rx.search(value)
            if m:
                problems.append(f"{where} is {value!r}: {m.group(0).strip()!r} is {why}. A "
                                "description says what the port or address is for in the "
                                "design, never a run's notes")
                break
    return problems


#: Interface keys that cannot both be set (C1429, Lab 8 step 4, 2026-10-20): each pair renders
#: two lines that undo each other, and the device keeps whichever the interface template
#: (`_common.j2`'s `interface` macro) writes LAST, silently. ``(key, other keys, what renders)``.
CONTRADICTIONS = (
    ("no_shutdown", ("shutdown",),
     "` shutdown` and then ` no shutdown` both render, and the interface ends up enabled"),
    ("no_ip_address", ("ipv4",),
     "` ip address …` and then ` no ip address` both render, and the interface ends up with "
     "no address"),
    ("no_switchport", ("switchport_mode", "switchport_access_vlan", "switchport_trunk_vlans",
                       "switchport_trunk_encapsulation", "switchport"),
     "` no switchport` and then a ` switchport …` line both render, and the port ends up "
     "switched again"),
)


def contradiction_problems(host_vars: dict) -> list:
    """``[(index, message)]``: each interface holding a pair of keys that undo each other
    (`CONTRADICTIONS`), naming the interface, both keys and what the device would keep. A key
    set to an empty value (None, false, "", []) is not set. ``[]`` if none."""
    out = []
    for n, i in enumerate((host_vars or {}).get("interfaces") or []):
        if not isinstance(i, dict):
            continue
        for key, others, renders in CONTRADICTIONS:
            set_others = [o for o in others if i.get(o) not in (None, False, "", [], {})]
            if i.get(key) not in (None, False, "", [], {}) and set_others:
                out.append((n, f"{i.get('name') or f'interfaces[{n}]'} sets both "
                               f"{set_others[0]!r} and {key!r}: {renders}. Keep the one that "
                               "says what you mean and remove the other"))
    return out


def archive_problems(host_vars: dict) -> list:
    """``[message]``: a document holding the configuration archive twice, as the modelled
    ``archive.path`` (H22) AND as an unmodelled ``archive`` block (how intent committed
    before H22 holds it, C2700). Both would render, so the program would carry two ``archive``
    stanzas. Refused, naming both, rather than one silently preferred: which one a stored
    document keeps is the operator's (H22's report). ``[]`` if not both."""
    doc = host_vars if isinstance(host_vars, dict) else {}
    arch = doc.get("archive")
    path = str(arch.get("path") or "").strip() if isinstance(arch, dict) else ""
    blocks = [e for e in doc.get("unmodeled") or []
              if isinstance(e, dict) and (e.get("line") or "").strip() == "archive"]
    if not path or not blocks:
        return []
    held = "; ".join(" / ".join(c.strip() for c in e.get("children") or []) or "(no children)"
                     for e in blocks)
    return [f"the configuration archive is held twice: `archive.path` is {path!r}, and an "
            f"unmodelled `archive` block holds {held}. Both would render, so the device would "
            "be sent two archive stanzas. Keep one: remove `archive.path`, or remove the "
            "unmodelled `archive` block"]


def privilege_exec_problems(host_vars: dict) -> list:
    """``[message]``: each ``privilege_exec`` entry that is not one intent may hold (the
    operator, 2026-11-13; `modules/nsot/privilege_exec.py`, the one rule): a level outside 2 to
    14, a command that is not a read of the AI read set (``configure``, ``debug``, ``clear``,
    ``write``, ``copy``, ``reload`` and ``enable`` refused by name), ``all`` on leading words
    alone, or a command named twice. ``[]`` if none. Asked wherever intent is authored (the
    editor, bulk intent, the profile's layers) and again where it is written
    (`write_committed_text`), so no path sends a line the rule would not have written."""
    from modules.nsot import privilege_exec

    return privilege_exec.problems(host_vars)


class ArchiveHeldTwice(ValueError):
    """A document holding the configuration archive as `archive.path` and as an unmodelled
    block (`archive_problems`, both named)."""


class PrivilegeExecRefused(ValueError):
    """Authored intent whose ``privilege_exec`` holds an entry it may not (the entry named)."""


def unshut_problems(committed: dict, host_vars: dict) -> list:
    """``[(index, message)]``: each interface committed intent shuts (``shutdown: true``) that
    the edit sets ``shutdown: false`` without ``no_shutdown: true`` (R5, 2026-10-30): neither
    line then renders, and a merge-only deploy leaves the port shut, the plan offering nothing
    to bring it up. One admin state: up is ``no_shutdown: true``. ``[]`` if none, or with no
    committed intent to compare."""
    was = {str(i.get("name")): i for i in (committed or {}).get("interfaces") or []
           if isinstance(i, dict)}
    out = []
    for n, i in enumerate((host_vars or {}).get("interfaces") or []):
        if not isinstance(i, dict):
            continue
        before = was.get(str(i.get("name"))) or {}
        if before.get("shutdown") is True and i.get("shutdown") is False \
                and not i.get("no_shutdown"):
            out.append((n, f"{i.get('name') or f'interfaces[{n}]'} goes from shutdown: true to "
                           "shutdown: false with no_shutdown unset, so neither line renders and "
                           "a deploy leaves the port shut (merge-only sends nothing to undo it). "
                           "To bring it up, set no_shutdown: true as well"))
    return out


class SessionDescription(ValueError):
    """Authored intent carrying a description that is a run's notes (C428)."""


def write_committed(repo: str, host_vars: dict) -> str:
    """Write committed intent. Refuses anything carrying a resolved secret.

    **Does not judge the syslog block**, deliberately. This path takes
    EXTRACTED intent -- a device parsed as it is -- and a pre-P.1 device
    genuinely holds a partial block; refusing it would refuse to record a
    true fact, and blocked Extract -> Commit for every device in the fleet
    when it was tried. Whole-or-absent is a rule about AUTHORED intent, so it
    is enforced where intent is authored: `write_committed_text()` and the
    editor's gate. Onboarding's block is complete by construction
    (`onboard.syslog_baseline()` runs the same check before building one).
    """
    hostname = host_vars.get("hostname") or "unknown"
    text = to_yaml(host_vars)
    assert_no_secret_values(text, hostname)
    assert_printable(text, hostname)
    path = _ensure_dir(committed_path(repo, hostname))
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    log.info("hostvars: committed intent written for %s", hostname)
    return path


def write_committed_text(repo: str, hostname: str, text: str, *,
                         judge_descriptions: bool = True) -> str:
    """Write an edited document in Mercury's own formatting, after the same refusal.

    *judge_descriptions* False is for a RECORD, never authoring: a restore writes the intent a
    past ref held after the device is restored to it, and refusing there would leave the
    device restored and its intent not (C428's rule is about authored intent).

    The editor's path, feature 7's (through the editor's commit), bulk intent's and a
    restore's. **What is written is `canonical(text)`** (C1693, the operator, 2026-10-27:
    every intent write path saves in the canonical format): the same document, every key
    kept (`to_yaml` drops nothing but a ``secrets`` block, which `canonical` refuses rather
    than drop, and an unmodelled line's source ``lineno``), its comments and layout Mercury's.
    A hand-formatted document cannot be patched (feature 7 and bulk intent refuse it), so
    none is written from here; the leak check runs on the text given and the text written.
    """
    assert_printable(text, hostname)
    parsed = from_yaml(text)
    if not isinstance(parsed, dict):
        raise ValueError("host_vars must be a YAML mapping")
    if (parsed.get("hostname") or hostname) != hostname:
        raise ValueError(
            f"hostname in the document ({parsed.get('hostname')!r}) does not "
            f"match {hostname!r} — a host_vars file names its own device")
    problems = syslog_block_problems(parsed)
    if problems:
        raise PartialSyslogBlock(f"{hostname}: " + "; ".join(problems))
    problems = description_problems(parsed) if judge_descriptions else []
    if problems:
        raise SessionDescription(f"{hostname}: " + "; ".join(problems))
    # Whatever the path that wrote it: a `privilege_exec` entry is one the rule allows, or
    # nothing is written (a parse emits none it refuses, so a record never meets this).
    problems = privilege_exec_problems(parsed)
    if problems:
        raise PrivilegeExecRefused(f"{hostname}: " + "; ".join(problems))
    # The archive is held once (H22, C2747), whatever the path that wrote it: restore, adopt
    # and seed write here without the editor's check, and a document holding both would render
    # two archive stanzas. No authored document can hold both (every authoring gate refuses
    # it), so a restore's record never meets this.
    problems = archive_problems(parsed)
    if problems:
        raise ArchiveHeldTwice(f"{hostname}: " + "; ".join(problems))
    # The leak check on the text as given, so its refusal names that text's line; the canonical
    # text written holds the same values (the same document), checked again all the same.
    assert_no_secret_values(text, hostname)
    text = canonical(text, hostname)
    assert_no_secret_values(text, hostname)
    path = _ensure_dir(committed_path(repo, hostname))
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return path


# ---------------------------------------------------------------------------
# Rolled-back intent
# ---------------------------------------------------------------------------

ROLLED_BACK_REL = os.path.join(".nsot", "rolled_back.json")
#: The rollback blocks' store on the records database (K31: a document per network).
ROLLED_BACK_STORE = "rollback_blocks"


def _rolled_back_path(repo: str) -> str:
    return os.path.join(repo, ROLLED_BACK_REL)


def _lock_beside(repo: str, name: str):
    """A cross-process lock for *repo*'s record *name*, its lock file BESIDE the repository
    (``<repo>.<name>.lock``), never inside its working tree, as the repository lock is
    (C1184: `.nsot/rolled_back.json.lock` and `.nsot/retry_log.json.lock` were left untracked
    in the working tree after a retry and a revert)."""
    from modules.filestore import PathLock

    where = os.path.abspath(repo)
    return PathLock(os.path.join(os.path.dirname(where), f"{os.path.basename(where)}.{name}"))


def _rolled_back_lock(repo: str):
    """Serialises every read-modify-write of *repo*'s record, across processes
    (C158): the pipeline records a rollback on its own thread while a person
    authorises a retry, and a CLI can run beside the app."""
    return _lock_beside(repo, "rolled_back.json")


class RolledBackRecordUnreadable(RuntimeError):
    """``.nsot/rolled_back.json`` exists and cannot be read."""


def _unreadable_note(repo: str, why: str) -> dict:
    return {"unreadable": True, "intent_commit": "", "commands": [],
            "reason": (f"the record of rolled-back changes ({ROLLED_BACK_REL}) "
                       f"could not be read ({why}), so whether this device's "
                       "program is one that was rolled back is unknown; every "
                       "plan on this list is blocked until the file is repaired "
                       "(its damaged copy is kept beside it)")}


def _load_rolled_back(repo: str, for_write: bool = False) -> dict:
    """The record. ABSENT is ``{}``; UNREADABLE is not (C158).

    It returned ``{}`` for both, and every writer saved what it loaded, so one
    torn read followed by any rollback or retry erased every block; and the
    plan's reader lifted every block while the file was a fragment. That
    erases a SAFETY MECHANISM rather than data anybody would miss: the next
    plan offers exactly the program that failed. For a write it raises (and
    keeps the damaged file); for a read it returns ``{"__unreadable__": why}``,
    which :func:`rolled_back_note` turns into a block on every device."""
    import json

    from modules import records_docs
    path = _rolled_back_path(repo)
    if records_docs.on_database(ROLLED_BACK_STORE):
        # On the records database once moved (K31): a database that does not answer is
        # unreadable, with both of its answers (a write refused, every plan blocked).
        from modules.filestore import StoreUnreadable
        try:
            return records_docs.load(ROLLED_BACK_STORE, records_docs.repo_network(repo), {})
        except StoreUnreadable as exc:
            if for_write:
                raise RolledBackRecordUnreadable(
                    f"{exc}: saving would have lifted every rollback block on this list") \
                    from exc
            log.error("hostvars: the rollback blocks are unreadable (%s): every plan is "
                      "blocked until the records database answers", exc)
            return {"__unreadable__": "the records database did not answer"}
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise ValueError("not a mapping")
    except (OSError, ValueError) as exc:
        why = type(exc).__name__
        if for_write:
            from modules.filestore import preserve_corrupt
            preserve_corrupt(path, f"unreadable ({why})")
            raise RolledBackRecordUnreadable(
                f"{ROLLED_BACK_REL} could not be read ({why}), so nothing was "
                "written: saving would have lifted every rollback block on this "
                "list. The damaged file is preserved beside it.") from exc
        log.error("hostvars: %s is unreadable (%s): every plan is blocked "
                  "until it is repaired", ROLLED_BACK_REL, why)
        return {"__unreadable__": why}
    return data


def _save_rolled_back(repo: str, data: dict) -> None:
    import json

    from modules import records_docs
    from modules.filestore import write_atomic
    if records_docs.on_database(ROLLED_BACK_STORE):
        records_docs.save(ROLLED_BACK_STORE, records_docs.repo_network(repo), data)
        return
    write_atomic(_rolled_back_path(repo),
                 json.dumps(data, indent=2, sort_keys=True) + "\n", newline="\n")


def record_rolled_back(repo: str, hostname: str, intent_commit: str,
                       reason: str = "", pipeline_id: str = "",
                       commands: list = None) -> dict:
    """Note that deploying this device's current intent was rolled back.

    Rollback restores the *device*. It says nothing about the *intent*, which
    still asserts the change should be there — so the next plan computes the
    same diff and offers to push the thing that just failed verification. The
    tool would loop, confidently, and each attempt would look like a fresh
    proposal.

    Keyed on **the command program that failed**, which is the only thing that
    answers the question the note asks. Two weaker keys were tried first and
    both lift the block while the failing change is still in intent:

    * the intent **commit sha** — any later commit clears it, including one
      that does not touch the rolled-back setting at all
    * a **content hash of the whole host_vars document** — editing an unrelated
      field changes the hash, so the same ``shutdown`` is offered again

    The test is **containment**, not equality: the block stands while the failed
    lines are still among the lines that would be sent. Equality lifts whenever
    the program merely grows — an unrelated edit that adds its own sent line
    bundles the failed change back out with it.

    Lifting is therefore only ever "the failed change is genuinely absent". A
    deliberate retry is :func:`authorise_retry`, an explicit recorded action,
    never a side effect of editing something else.

    Local operational state, like the migration marker — gitignored. The
    version-controlled record of what happened is the intent history itself.
    """
    import json
    import time as _time

    from modules.nsot.deploy import command_fingerprint

    commands = list(commands or [])
    entry = {
        "intent_commit": intent_commit,
        "commands": commands,
        "command_fingerprint": command_fingerprint(commands) if commands else "",
        "at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
        "reason": reason,
        "pipeline_id": pipeline_id,
    }
    with _rolled_back_lock(repo):
        data = _load_rolled_back(repo, for_write=True)
        data[hostname] = entry
        _save_rolled_back(repo, data)
    log.warning("hostvars: %s intent %s is marked rolled back — %s",
                hostname, intent_commit[:8], reason or "no reason given")
    return entry


def rolled_back_note(repo: str, hostname: str, current_commands: list = None):
    """The standing note for *hostname*, or ``None``.

    *current_commands* is the program a fresh plan would send. The note stands
    while that program matches the one that failed, and lifts when it does not
    — an unrelated edit leaves the program identical and therefore leaves the
    block in place, which is the whole point.

    Called without *current_commands* it reports the raw note, for listing.
    A note with no recorded program falls back to the commit sha rather than
    being silently ignored.
    """
    data = _load_rolled_back(repo)
    if "__unreadable__" in data:
        # Fail CLOSED: an unreadable record blocks every device, with or
        # without a program, because the question it answers cannot be.
        return _unreadable_note(repo, data["__unreadable__"])
    entry = data.get(hostname)
    if not entry:
        return None
    if current_commands is None:
        return entry

    failed = entry.get("commands")
    if failed:
        from modules.nsot.deploy import program_contains
        return entry if program_contains(list(current_commands), failed) else None

    current = intent_commits(repo, hostname, limit=1)
    current_sha = current[0]["sha"] if current else ""
    if current_sha and current_sha != entry.get("intent_commit"):
        return None
    return entry


# ---------------------------------------------------------------------------
# Targeted revert
# ---------------------------------------------------------------------------

_MISSING = object()


def _walk(doc, path=()):
    """``{path: leaf}`` for a host_vars document.

    A list whose items all carry a ``name`` is keyed by that name rather than
    by index, so ``interfaces`` survives insertion and reordering: the path to
    Gi0/1's description stays the same when Gi0/2 gains one. Any other list is
    a single leaf, because nothing identifies its items.
    """
    if isinstance(doc, dict):
        out = {}
        for key, value in doc.items():
            out.update(_walk(value, path + (key,)))
        return out
    if isinstance(doc, list) and doc and all(
            isinstance(i, dict) and i.get("name") for i in doc):
        out = {}
        for item in doc:
            out.update(_walk(item, path + (item["name"],)))
        return out
    return {path: doc}


def _keyed(value) -> bool:
    """Whether *value* is a list :func:`_walk` keys by name."""
    return isinstance(value, list) and bool(value) and all(
        isinstance(i, dict) and i.get("name") for i in value)


def _items(doc, path=()) -> dict:
    """``{path: item}`` for every item of a name-keyed list in *doc*, at the path
    :func:`_walk` gives its fields under (the list's path and the item's name)."""
    out = {}
    if isinstance(doc, dict):
        for key, value in doc.items():
            out.update(_items(value, path + (key,)))
    elif _keyed(doc):
        for item in doc:
            out[path + (item["name"],)] = item
            out.update(_items(item, path + (item["name"],)))
    return out


def _resolve(doc, path):
    """The node at *path* in *doc*, keyed as :func:`_walk` keys it, or ``_MISSING``."""
    node = doc
    for key in path:
        if isinstance(node, dict):
            if key not in node:
                return _MISSING
            node = node[key]
        elif isinstance(node, list):
            node = next((i for i in node if isinstance(i, dict) and i.get("name") == key),
                        _MISSING)
            if node is _MISSING:
                return _MISSING
        else:
            return _MISSING
    return node


def _set_path(doc, path, value):
    """Set *path* in *doc*, mirroring :func:`_walk`'s keying. Deletes on _MISSING.

    C2194: a dict missing on the way to a value being set is made (a revert putting back a
    block a commit removed whole), and a path ending at a keyed list's item sets or removes
    that item. False when the path cannot be reached: the caller refuses, naming it, never
    skips it in silence."""
    node = doc
    for key in path[:-1]:
        if isinstance(node, dict):
            if key not in node:
                if value is _MISSING:
                    return True
                node[key] = {}
            node = node[key]
        elif isinstance(node, list):
            match = next((i for i in node
                          if isinstance(i, dict) and i.get("name") == key), None)
            if match is None:
                return value is _MISSING
            node = match
        else:
            return False

    leaf = path[-1]
    if isinstance(node, dict):
        if value is _MISSING:
            node.pop(leaf, None)
        else:
            node[leaf] = value
        return True
    if isinstance(node, list):
        at = next((n for n, i in enumerate(node)
                   if isinstance(i, dict) and i.get("name") == leaf), None)
        if value is _MISSING:
            if at is not None:
                node.pop(at)
            return True
        if not (isinstance(value, dict) and value.get("name") == leaf):
            return False
        if at is None:
            node.append(value)
        else:
            node[at] = value
        return True
    return False


def _prune(doc, path, before_flat: dict) -> None:
    """After a removal at *path*: each container on its way that is now empty, and that the
    intent before the reverted commit did not hold, is removed too, so a revert of an added
    block leaves no empty husk behind (C2194)."""
    for end in range(len(path) - 1, 0, -1):
        prefix = path[:end]
        node = _resolve(doc, prefix)
        if node is _MISSING or node not in ({}, []):
            return
        if any(k[:end] == prefix for k in before_flat):
            return
        _set_path(doc, prefix, _MISSING)


def put_back_committed(repo: str, paths: list) -> None:
    """A failed commit leaves each written file as it was committed, or
    removes one nothing had committed: an uncommitted intent file is what
    the Git tab names as residue, and no writer may leave one (C106's rule;
    `_commit_paths` only unstages)."""
    from modules.nsot.repo import git_raw

    for path in paths:
        rel = os.path.relpath(path, repo).replace(os.sep, "/")
        rc, out, _ = git_raw(repo, "show", f"HEAD:{rel}")
        if rc == 0:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(out)
        else:
            try:
                os.remove(path)
            except OSError:
                pass


def _shown(value) -> str:
    """A flattened intent value for a preview line; absent is said, not blank."""
    if value is _MISSING:
        return "(absent)"
    text = repr(value)
    return text if len(text) <= 200 else text[:197] + "..."


def plan_revert(repo: str, hostname: str, sha: str = "") -> dict:
    """What undoing one intent commit would commit, computed and NOT written.

    ``{ok, target, subject, reverted_paths, changes, kept_later_commits,
    document}`` where *document* is the whole intent after the revert and
    *changes* names each path with its value now and after the revert. A
    conflict is ``{ok: False, conflict: True, conflicts: [...], error}`` with
    the paths named. Revert intent's apply (`intent_ops.revert_apply`) writes what this
    computes, so a preview and its apply are one computation (7.3).

    Why a revert is not a snapshot restore: with ``A`` shutdown Gi0/1 (rolled back) then ``B``
    describe Gi0/2 (unrelated), restoring "the previous committed intent" either restores
    ``A``, which still holds the shutdown, or walks back past it and discards ``B``. This
    applies the inverse of ``A``'s own diff onto current intent: every path ``A`` changed goes
    back to what it was before ``A``, and nothing else is touched. A path a later commit also
    changed is a conflict, refused with the paths named, because which edit wins is the
    operator's call."""
    commits = intent_commits(repo, hostname, limit=50)
    if not commits:
        return {"ok": False, "error": f"'{hostname}' has no committed intent."}

    target = sha or commits[0]["sha"]
    position = next((i for i, c in enumerate(commits)
                     if c["sha"].startswith(target)), None)
    if position is None:
        return {"ok": False,
                "error": f"{target[:8]} is not an intent commit for {hostname}"}
    target = commits[position]["sha"]
    subject = commits[position]["subject"]

    if position + 1 >= len(commits):
        return {"ok": False, "target": target, "subject": subject, "error": (
            f"{target[:8]} is the first intent commit for '{hostname}', so "
            "there is no earlier state for its change to be undone to. Edit "
            "the intent instead.")}

    before = committed_at(repo, hostname, commits[position + 1]["sha"])
    after = committed_at(repo, hostname, target)
    current = read_committed(repo, hostname)
    if before is None or after is None or current is None:
        return {"ok": False, "target": target, "subject": subject,
                "error": "could not read intent around that commit"}

    flat_before, flat_after = _walk(before), _walk(after)
    flat_current = _walk(current)

    # C2194: an item a commit added to or removed from a name-keyed list (a named VLAN, an
    # interface) is undone as the item, never field by field: its fields have no list item to
    # be set into, and the list's own path, empty after the commit, is no leaf to undo.
    items_before, items_after, items_current = _items(before), _items(after), _items(current)

    def outermost(paths):
        held = set(paths)
        return sorted(p for p in held if not any(p[:k] in held for k in range(1, len(p))))

    removed = outermost(p for p in items_before if p not in items_after)
    added = outermost(p for p in items_after if p not in items_before)
    whole = removed + added
    lists = {p[:-1] for p in set(items_before) | set(items_after)}

    def by_item(path) -> bool:
        if any(path[:len(w)] == w for w in whole):
            return True
        return path in lists and all(v is _MISSING or v == [] for v in (
            flat_before.get(path, _MISSING), flat_after.get(path, _MISSING)))

    changed = [p for p in set(flat_before) | set(flat_after)
               if flat_before.get(p, _MISSING) != flat_after.get(p, _MISSING)
               and not by_item(p)]
    if not changed and not whole:
        return {"ok": False, "target": target, "subject": subject,
                "error": f"{target[:8]} changed nothing to undo"}

    conflicts = [p for p in changed
                 if flat_current.get(p, _MISSING) != flat_after.get(p, _MISSING)]
    conflicts += [p for p in removed if p in items_current]
    conflicts += [p for p in added if items_current.get(p, _MISSING) != items_after[p]]
    if conflicts:
        named = [".".join(str(part) for part in p) for p in sorted(conflicts)]
        return {"ok": False, "conflict": True, "target": target, "subject": subject,
                "conflicts": named, "error": (
                    f"refusing to revert {target[:8]}: a later commit changed the same "
                    f"setting(s) — {', '.join(named[:5])}. Decide which edit should win "
                    "and make that edit explicitly.")}

    reverted, changes, unreached = [], [], []

    def done(path, now, then):
        dotted = ".".join(str(part) for part in path)
        reverted.append(dotted)
        changes.append({"path": dotted, "now": _shown(now), "after": _shown(then)})

    for path in sorted(changed):
        value = flat_before.get(path, _MISSING)
        # Never a copy of the sentinel: a deepcopy of `_MISSING` is a new object, which
        # `_set_path` would write into the document as a value.
        if _set_path(current, path, value if value is _MISSING else copy.deepcopy(value)):
            if value is _MISSING:
                _prune(current, path, flat_before)
            done(path, flat_current.get(path, _MISSING), value)
        else:
            unreached.append(path)
    for path in added:
        if _set_path(current, path, _MISSING):
            _prune(current, path, flat_before)
            done(path, items_current.get(path, _MISSING), _MISSING)
        else:
            unreached.append(path)
    for path in removed:
        item = copy.deepcopy(items_before[path])
        where = _resolve(current, path[:-1])
        if isinstance(where, list) and (not where or _keyed(where)):
            # Back where it stood among the items before the commit.
            held = _resolve(before, path[:-1])
            names = [i.get("name") for i in held] if isinstance(held, list) else []
            earlier = set(names[:names.index(path[-1])]) if path[-1] in names else set()
            at = sum(1 for i in where if i.get("name") in earlier)
            where.insert(at, item)
            put = True
        elif where is _MISSING:
            put = _set_path(current, path[:-1], [item])
        else:
            put = False
        if put:
            done(path, _MISSING, item)
        else:
            unreached.append(path)
    if unreached:
        named = [".".join(str(part) for part in p) for p in sorted(unreached)]
        return {"ok": False, "target": target, "subject": subject, "error": (
            f"refusing to revert {target[:8]}: {', '.join(named[:5])} cannot be put back as "
            "it was in today's intent, so the revert would not be whole. Edit the intent "
            "instead.")}
    return {"ok": True, "target": target, "subject": subject, "reverted_paths": reverted,
            "changes": changes, "kept_later_commits": [c["sha"] for c in commits[:position]],
            "kept_subjects": [c["subject"] for c in commits[:position]],
            "document": current}


RETRY_LOG_REL = os.path.join(".nsot", "retry_log.json")
#: The retry log's store on the records database (K31: a document per network).
RETRY_LOG_STORE = "retry_log"


def authorise_retry(repo: str, hostname: str, actor: str = "user",
                    reason: str = "") -> dict:
    """Deliberately allow a rolled-back change to be attempted again.

    The only way a block lifts while the failed change is still in intent. It
    is an action someone takes and it is recorded, because "we tried this, it
    was rolled back, and we chose to try it again" is exactly the sequence an
    audit needs to see — and exactly the sequence that disappears if a retry is
    a side effect of an unrelated edit.
    """
    import json
    import time as _time

    data = _load_rolled_back(repo)
    if "__unreadable__" in data:
        return {"ok": False, "error": _unreadable_note(repo, data["__unreadable__"])["reason"]}
    note = data.get(hostname)
    if not note:
        return {"ok": False, "error": f"'{hostname}' has no rolled-back note"}

    from modules.filestore import StoreUnreadable, read_json_for_write, write_atomic

    record = {"device": hostname, "actor": actor, "reason": reason,
              "at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
              "note": note}
    # The audit of every decision to re-send a change that failed (C213): it
    # was read with an unreadable file taken as EMPTY and written back by
    # truncating in place, so one torn read erased every earlier retry and
    # recorded the new one alone. Locked, atomic, and unreadable REFUSES.
    from modules import records_docs

    path = os.path.join(repo, RETRY_LOG_REL)
    on_db = records_docs.on_database(RETRY_LOG_STORE)
    with _lock_beside(repo, "retry_log.json"):
        try:
            log_entries = (records_docs.load(RETRY_LOG_STORE, records_docs.repo_network(repo), [])
                           if on_db else read_json_for_write(path, empty=[]))
        except StoreUnreadable as exc:
            return {"ok": False, "error": (
                f"{exc} Nothing was authorised: the block stands, because a retry "
                "the audit cannot record is a retry nobody can see later.")}
        if not isinstance(log_entries, list):
            return {"ok": False, "error": (
                f"{RETRY_LOG_REL} does not hold a list, so nothing was authorised: "
                "the block stands.")}
        log_entries.append(record)
        if on_db:
            try:
                records_docs.save(RETRY_LOG_STORE, records_docs.repo_network(repo), log_entries)
            except Exception as exc:                  # noqa: BLE001 (refused, the block stands)
                return {"ok": False, "error": (
                    f"the retry log could not be written to the records database ({exc}). "
                    "Nothing was authorised: the block stands.")}
        else:
            filestore.make_dirs(os.path.dirname(path))
            write_atomic(path, json.dumps(log_entries, indent=2, sort_keys=True) + "\n",
                         newline="\n")

    clear_rolled_back(repo, hostname)
    log.warning("hostvars: retry of a rolled-back change authorised for %s by "
                "%s — %s", hostname, actor, reason or "no reason given")
    return {"ok": True, "device": hostname, "record": record}


def retry_log_read(repo: str) -> dict:
    """Every authorised retry, newest last, with its state: ``{"state": "absent"|"unreadable"|
    "ok", "rows", "error"}``. The one read of the log (C1324: `intent_ops` opened the file itself
    to tell unreadable from none); from its file or, once moved, the records database (K31)."""
    import json

    from modules import records_docs
    from modules.filestore import StoreUnreadable
    if records_docs.on_database(RETRY_LOG_STORE):
        try:
            rows = records_docs.load(RETRY_LOG_STORE, records_docs.repo_network(repo), None)
        except StoreUnreadable as exc:
            return {"state": "unreadable", "rows": [], "error": str(exc)}
        return ({"state": "absent", "rows": [], "error": ""} if rows is None else
                {"state": "ok", "rows": rows, "error": ""})
    path = os.path.join(repo, RETRY_LOG_REL)
    if not os.path.exists(path):
        return {"state": "absent", "rows": [], "error": ""}
    try:
        with open(path, encoding="utf-8") as fh:
            entries = json.load(fh)
        if not isinstance(entries, list):
            raise ValueError("not a list")
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{type(exc).__name__}: {exc}"}
    return {"state": "ok", "rows": entries, "error": ""}


def retry_log(repo: str) -> list:
    """Every authorised retry, newest last; [] for absent AND for unreadable (C337 names it)."""
    return retry_log_read(repo)["rows"]


def clear_rolled_back(repo: str, hostname: str) -> bool:
    """Drop the note — used when the intent is reverted or overridden."""
    with _rolled_back_lock(repo):
        data = _load_rolled_back(repo, for_write=True)
        if hostname not in data:
            return False
        data.pop(hostname)
        _save_rolled_back(repo, data)
    return True


def intent_commits(repo: str, hostname: str, limit: int = 20, rev: str = "") -> list:
    """Commits that changed this device's committed intent, newest first (from *rev* back, when
    one is given: C337, the revert chooser's rollback note older than the commits it lists)."""
    from modules.nsot.repo import git

    rel = os.path.join(COMMITTED_REL, os.path.basename(committed_path(repo, hostname)))
    # Who and by which path, from the commit's own trailers (History drew every intent commit
    # with nobody named, C359's survey, 2026-10-03). Each record ends in a field of its own,
    # ".", because `git()` strips its output and Python counts \x1e and \x1f as whitespace: a
    # last record whose trailers were empty lost its separators and was dropped (C1962), so a
    # `limit=1` read of a newest commit with no Source: answered no commit at all.
    rc, out, _ = git(repo, "log", f"-{limit}", *([rev] if rev else []),
                     "--format=%H\x1f%s\x1f%aI\x1f%(trailers:key=Actor,valueonly,separator=%x2c)"
                     "\x1f%(trailers:key=Source,valueonly,separator=%x2c)\x1f.\x1e",
                     "--", rel)
    if rc != 0 or not out:
        return []
    entries = []
    for record in out.split("\x1e"):
        parts = record.strip("\n").split("\x1f")
        if len(parts) == 6 and parts[5] == ".":
            entries.append({"sha": parts[0], "subject": parts[1], "date": parts[2],
                            "actor": parts[3].strip(), "source": parts[4].strip()})
    return entries


def committed_at(repo: str, hostname: str, ref: str):
    """This device's committed intent as of *ref*, or ``None``."""
    from modules.nsot.repo import git

    rel = os.path.join(COMMITTED_REL, os.path.basename(committed_path(repo, hostname)))
    rc, out, _ = git(repo, "show", f"{ref}:{rel}")
    if rc != 0 or not out.strip():
        return None
    return from_yaml(out)


def intent_change(repo: str, hostname: str) -> dict:
    """The most recent intent commit and the YAML diff it introduced.

    What a reviewer needs to answer "is this push mine?". The deploy is
    merge-only, so it pushes every line the render has and the device lacks —
    not only the line the operator changed. Anything that drifted on the device
    since the capture rides along in the same push unless it is visible first.
    """
    from modules.nsot.repo import git

    rel = os.path.join(COMMITTED_REL, os.path.basename(committed_path(repo, hostname)))
    commits = intent_commits(repo, hostname, limit=2)
    if not commits:
        return {"sha": "", "subject": "", "diff": "", "previous_sha": ""}

    latest = commits[0]
    previous = commits[1]["sha"] if len(commits) > 1 else ""
    rc, diff, _ = git(repo, "show", "--format=", "--unified=1", latest["sha"],
                      "--", rel)
    return {"sha": latest["sha"], "subject": latest["subject"],
            "date": latest["date"], "previous_sha": previous,
            "diff": diff if rc == 0 else ""}


#: A secret named inside an opaque string (`roundtrip.render`'s `resolve_secrets` filter).
_MARKER_REF = re.compile(r"__secret__:([A-Za-z0-9_]+)")


def named_refs(host_vars: dict) -> list:
    """Every secret reference *host_vars* names, sorted: THE list of what a render asks
    `secret()` for, read from where the shipped templates read it (`users[].secret_ref`,
    `enable_secret_ref`, `snmp.communities[].ref`, a ``__secret__:<ref>`` marker in any
    string) together with ``secret_refs``. Hydration, the Secret references card, the preview's
    masked list and a restore's check each read this, so a reference written in one place
    and not the other is never left unresolved (an account added under ``users`` alone was
    refused at its deploy as masked content, C2284, 2026-11-01)."""
    doc = host_vars or {}
    out = {str(r) for r in doc.get("secret_refs") or [] if r}
    out |= {str(u.get("secret_ref")) for u in doc.get("users") or []
            if isinstance(u, dict) and u.get("secret_ref")}
    if doc.get("enable_secret_ref"):
        out.add(str(doc["enable_secret_ref"]))
    snmp = doc.get("snmp") if isinstance(doc.get("snmp"), dict) else {}
    out |= {str(c.get("ref")) for c in snmp.get("communities") or []
            if isinstance(c, dict) and c.get("ref")}

    def strings(node):
        if isinstance(node, str):
            yield node
        elif isinstance(node, dict):
            for k, v in node.items():
                if k != "secrets":
                    yield from strings(v)
        elif isinstance(node, list):
            for v in node:
                yield from strings(v)

    for text in strings(doc):
        out |= set(_MARKER_REF.findall(text))
    return sorted(out)


#: THE reference naming a credential profile's read-only account (C2657, the operator,
#: 2026-11-13: the account is added to devices through intent): ``read-account:profile:<name>``,
#: the words the reads engine already names its source by (`credentials.resolve_read`'s
#: ``source``), so the Intent tab, Settings and an AI read's record say one thing. A ``users``
#: entry naming it takes its account NAME and its PASSWORD from the credential store's
#: ``read_accounts`` (`credentials.read_account_login`), never from intent; its name may be left
#: out of intent, and one written there must be the store's.
READ_ACCOUNT_PREFIX = "read-account:profile:"
#: The form a read account's line takes while its value is the store's plaintext: measured on
#: IOS-XE 17.06 and vIOS-L2 15.2 (`credential_rotation.rotation_commands`), explicit about the
#: hash rather than the image's default.
READ_ACCOUNT_TYPED_KIND = "algorithm-type scrypt secret"
#: Its form once the device's own form of the value is stored for that device (the capture
#: after a verified deploy, `credential_rotation.capture_typed_secrets`): the value carries its
#: type digit (``9 $9$…``), so the line renders as the device keeps it and a later deploy
#: changes nothing.
READ_ACCOUNT_DEVICE_KIND = "secret"
#: A value the device itself produced, by its type digit (`credential_rotation.DEVICE_FORM`).
_DEVICE_FORM = re.compile(r"^[5789] \S+$")


def read_account_profile(ref) -> str:
    """The profile *ref* names when it is a read-only account's reference, else ``""``."""
    ref = str(ref or "")
    return ref[len(READ_ACCOUNT_PREFIX):] if ref.startswith(READ_ACCOUNT_PREFIX) else ""


def stored_value(list_name: str, hostname: str, ref: str) -> str:
    """THE resolution of one secret reference to its stored value (hydration and a restore's
    checks read this): the device's own value first (an override, or the device's own form a
    capture stored), then, for a read-only account's reference, that profile's read account in
    ``read_accounts`` and nowhere else (never a template or profile secret of the same name);
    for any other reference, the network's profile (P.9: one SNMP community per network).
    ``""`` when none holds one. Never logged."""
    from modules.credentials import (get_template_secret, profile_secret_key,
                                     read_account_login, template_secret_key)

    own = get_template_secret(template_secret_key(list_name, hostname, ref))
    if own:
        return own
    profile = read_account_profile(ref)
    if profile:
        login = read_account_login(profile)
        return login["password"] if login["ok"] else ""
    return get_template_secret(profile_secret_key(list_name, ref)) if list_name else ""


def captured_read_accounts(list_name: str, hostname: str, host_vars: dict) -> frozenset:
    """The read-only account references *host_vars* names whose device's own form is stored for
    *hostname* (kind ``hash``, the capture after a verified deploy): what a render that resolves
    no value (the Intent check's) needs to draw the line as the device keeps it. Reads kinds,
    never a value."""
    from modules.credentials import template_secret_key, template_secret_kind

    return frozenset(
        ref for ref in named_refs(host_vars) if read_account_profile(ref)
        and template_secret_kind(template_secret_key(list_name, hostname, ref)) == "hash")


def read_account_users(host_vars: dict, *, decide: bool = True,
                       captured: frozenset = frozenset()) -> dict:
    """*host_vars* (a copy when anything changes) with each ``users`` entry that names a read
    account's reference completed from the store: its ``name`` the account's (read from
    `credentials.read_account_login`, which also holds the password; only the name is used
    here), and its ``secret_kind`` by the form its value takes in ``secrets``: the device's own
    form (``9 $9$…``) renders ``secret``, anything else (the store's plaintext, or no value
    yet) ``algorithm-type scrypt secret``. *captured* (`captured_read_accounts`) names the
    references whose device form is stored, for a render that resolves no value.

    *decide* False (`roundtrip.render`, every render) fills only what is absent, so a render of
    a hydrated document keeps what hydration decided. Never raises: a profile with no read
    account, or an entry naming another account than the store's, leaves the entry's name as
    the placeholder `roundtrip.render` writes for a reference with no value
    (``<missing-secret:<ref>>``) or as intent wrote it, and `hydrate_secrets` resolves no
    value for it, so the preview says it has none and the deploy's mask guard refuses it by
    name (`render_artifact.refusal_words`); nothing is ever sent for it."""
    users = (host_vars or {}).get("users") if isinstance(host_vars, dict) else None
    if not isinstance(users, list) or not any(
            isinstance(u, dict) and read_account_profile(u.get("secret_ref")) for u in users):
        return host_vars
    from modules.credentials import read_account_login

    secrets = host_vars.get("secrets") or {}
    out = []
    for user in users:
        profile = read_account_profile((user or {}).get("secret_ref")) \
            if isinstance(user, dict) else ""
        if not profile:
            out.append(user)
            continue
        user = dict(user)
        ref = user["secret_ref"]
        if decide or not user.get("name"):
            try:
                login = read_account_login(profile)
            except Exception as exc:                  # noqa: BLE001 (said; nothing resolves)
                log.warning("hostvars: the read-only account of %r could not be read: %s",
                            profile, type(exc).__name__)
                login = {"ok": False, "username": ""}
            held = login["username"] if login.get("ok") else ""
            if not user.get("name"):
                user["name"] = held or f"<missing-secret:{ref}>"
            elif held and user["name"] != held:
                log.warning("hostvars: a users entry names %r for %s, whose read-only account "
                            "is %r: nothing resolves for it", user["name"], ref, held)
        if decide or not user.get("secret_kind"):
            value = str(secrets.get(ref) or "")
            user["secret_kind"] = (READ_ACCOUNT_DEVICE_KIND
                                   if ref in captured or _DEVICE_FORM.match(value)
                                   else READ_ACCOUNT_TYPED_KIND)
        out.append(user)
    return {**host_vars, "users": out}


def with_read_account(host_vars: dict, profile: str, privilege: int = 1) -> tuple:
    """``(document, change)``: *host_vars* (a copy) whose ``users`` holds *profile*'s read-only
    account by its reference at *privilege*, and what changed, in words: ``"added"``,
    ``"privilege <a> to <b>"`` or ``""`` (it held it so already). The one ``users`` entry an
    action that adds the account to a device, or to many, writes (``{privilege, secret_ref}``:
    no name and no password, both the credential store's), so nobody types the YAML; the
    result goes through the intent editor like any edit. A change of privilege here is a change
    of INTENT only: a deploy still refuses to change an account its device's golden holds
    (`deploy.assert_credentials_unchanged`)."""
    ref = f"{READ_ACCOUNT_PREFIX}{profile}"
    doc = dict(host_vars or {})
    users = [dict(u) if isinstance(u, dict) else u for u in doc.get("users") or []]
    for user in users:
        if isinstance(user, dict) and user.get("secret_ref") == ref:
            was = user.get("privilege", 1)
            if str(was) == str(privilege):
                return doc, ""
            user["privilege"] = privilege
            doc["users"] = users
            return doc, f"privilege {was} to {privilege}"
    doc["users"] = users + [{"privilege": privilege, "secret_ref": ref}]
    return doc, "added"


def _read_account_resolvable(host_vars: dict, ref: str) -> bool:
    """Whether *ref*, a read account's reference, may take a value in *host_vars*: every
    ``users`` entry naming it names the store's account, or leaves its name out. An entry
    naming another account takes no value, so nothing is sent for it."""
    from modules.credentials import read_account_login

    login = read_account_login(read_account_profile(ref))
    if not login["ok"]:
        return False
    return all(not u.get("name") or u.get("name") == login["username"]
               for u in host_vars.get("users") or []
               if isinstance(u, dict) and u.get("secret_ref") == ref)


def hydrate_secrets(host_vars: dict, hostname: str,
                    list_name: str = "") -> dict:
    """Return a copy with ``secrets`` resolved from the credential store.

    **In memory only.** The result must never be written anywhere — it is the
    deploy-time render input, and ``assert_no_mask()`` guards the other end.
    Committed intent carries ``secret_refs``; this is where names become values,
    once, as late as possible.

    A read-only account's reference (``read-account:profile:<name>``, C2657) resolves through
    `stored_value` like any other, and its ``users`` entry is completed from the store
    (`read_account_users`): the account's name, and the form of its line by its value's.
    """
    # Every reference the document names (`named_refs`), not the `secret_refs` list alone.
    refs = sorted(set(named_refs(host_vars)) | set((host_vars.get("secrets") or {}).keys()))

    secrets = {}
    for ref in refs:
        value = stored_value(list_name, hostname, ref)
        if value and read_account_profile(ref) and not _read_account_resolvable(host_vars, ref):
            value = ""
        if value:
            secrets[ref] = value
        else:
            log.warning("hostvars: %s references secret %r with no stored value "
                        "in list %r (neither its own nor the profile's)", hostname, ref, list_name)
    return read_account_users({**host_vars, "secrets": secrets})


def store_secrets(host_vars: dict, hostname: str, dry_run: bool = True,
                  list_name: str = "") -> dict:
    """Move extracted secret values into the credential store.

    Returns what was moved — names only, never values. With *dry_run* (the
    Phase 3a default) nothing is written; the report just says what would move.

    *list_name* scopes the key. It is required in practice: without it the key
    is built unscoped and two networks' devices of the same name collide.
    """
    from modules.credentials import template_secret_key

    secrets = host_vars.get("secrets") or {}
    moved = []
    for ref, value in sorted(secrets.items()):
        kind = "hash" if _looks_hashed(value) else "plaintext"
        key = template_secret_key(list_name, hostname, ref)
        moved.append({"ref": key, "kind": kind})
        if not dry_run:
            from modules.credentials import set_template_secret
            set_template_secret(key, value, secret_kind=kind, list_name=list_name)
    return {"moved": moved, "dry_run": dry_run, "count": len(moved)}


def _looks_hashed(value: str) -> bool:
    """True for an IOS password hash, which must be emitted verbatim.

    Type 5 (``$1$``), type 8 (``$8$``), type 9 (``$9$``), and the numeric
    ``<type> <hash>`` form all carry salts that cannot be regenerated.
    """
    text = (value or "").strip()
    if text.startswith(("$1$", "$5$", "$8$", "$9$")):
        return True
    parts = text.split(None, 1)
    return len(parts) == 2 and parts[0] in ("5", "7", "8", "9")


#: Why a device whose committed intent is only onboarding's bootstrap cannot be
#: planned (C148, C154): said by the plan in place of rendering it.
BOOTSTRAP_ONLY_REASON = (
    "its committed intent is only the bootstrap onboarding wrote (no interfaces, "
    "routing or users), so there is nothing to render toward. Seed its intent "
    "from its saved config first: Start intent from saved config, on its Device page")


def is_bootstrap_only(doc) -> bool:
    """True for the intent onboarding commits before any full intent exists.

    Measured on the host 2026-09-28: every full intent carries `interfaces`
    and no `bootstrap` key; probe-r1a's carries `bootstrap`, `hostname`,
    `logging`, `secret_refs` and `unmodeled` only. The plan rendered it and
    raised an UndefinedError, drawn as "An unexpected error occurred" (C154).
    """
    return isinstance(doc, dict) and ("bootstrap" in doc or "interfaces" not in doc)

