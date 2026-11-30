"""A platform's own `show` grammar (C4382; the operator's decision of 2026-11-29,
docs/handoff/OPERATOR.md "ai-read-forms": "Agree with your recommendation 1").

The AI's device reads were judged by a hand-kept list of forms (`router_reads.SHOW_FAMILIES`),
which refused plain reads such as ``show interfaces GigabitEthernet3 description``. A device
already says what it accepts: its help, ``show ?`` and ``show <words> ?``, lists at each place
the keywords it offers there and the values it takes, each as a typed placeholder. This module
is that help, read and kept:

- **read** (`parse_help`): one help answer, the lines between the echo of the typed line and the
  prompt redrawn after it, each ``  <token>  <description>``; the token's kind (`kind_of`): a
  keyword, an interface type (IOS writes them capitalised: ``GigabitEthernet``, ``Loopback``),
  ``<cr>`` (the command may end here), ``|`` (an output modifier may follow), or a typed slot:
  ``<1-4094>`` a number in its range, ``A.B.C.D`` an IPv4 address (``Hostname or A.B.C.D``
  too: only the address is taken), ``A.B.C.D/nn`` an IPv4 prefix, ``X:X:X:X::X`` an IPv6
  address, ``X:X:X:X::X/<0-128>`` an IPv6 prefix, ``H.H.H`` a MAC, ``WORD`` a name, ``LINE``
  free text to the line's end; anything else is an unknown placeholder, kept as written;
- **kept** (`node_of`): a tree of nodes, each ``{"walked", "keywords": {word: {"help",
  "node"}}, "types": {Type: {"help", "number"?}}, "after_interface"?: node, "slots": [{"kind",
  "text", "help", "low"?, "high"?, "node"?}], "cr", "pipe"}``; a node the walk did not ask is
  ``{"walked": false, "why"}``, and one the device answered with an error ``{"walked": true,
  "error"}``. The file is one JSON document per platform and image train (`FORMAT`, `name_of`),
  measured by the probe (`modules/cli_grammar_probe.py`), never typed by hand.

Where the files are kept (`DIR`, ``modules/ai/cli_grammars/``): with the product, committed.
A grammar widens what the AI may send to a device, so it arrives the way every other widening
does, in a reviewed commit; a probe run writes to the folder its operator names, never here,
and never into the data folder, where a file would widen the reads with nobody reviewing it.
"""

import json
import logging
import os
import re
import threading

log = logging.getLogger(__name__)

#: The grammar file's format.
FORMAT = 1
#: Where the product's grammars are kept (the module's docstring says why here).
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cli_grammars")

#: One help line: two spaces, the token (a placeholder may hold single spaces, ``Hostname or
#: A.B.C.D``), two or more spaces, its description; a token alone is ``<cr>``'s or ``|``'s.
HELP_LINE = re.compile(r"^  (\S(?:(?! {2}).)*?)(?: {2,}(\S.*?))?\s*$")
#: A description wrapped onto its own line: more indented than a token.
CONTINUED = re.compile(r"^ {3,}(\S.*?)\s*$")
RANGE = re.compile(r"<(\d{1,20})-(\d{1,20})>")
KEYWORD = re.compile(r"[a-z0-9][A-Za-z0-9_.:-]{0,63}")
TYPE = re.compile(r"[A-Z][A-Za-z0-9-]{0,63}")
#: A train: the image's major and minor numbers (``17.6`` of ``17.6.1a``, ``15.2`` of
#: ``15.2(CML_NIGHTLY_20180619)FLO_DSGS7``), as a golden's ``version`` line names it.
TRAIN = re.compile(r"(\d{1,3})\.(\d{1,3})")
_GOLDEN_VERSION = re.compile(r"^version (\d{1,3}\.\d{1,3})\s*$", re.M)
_IOS_VERSION = re.compile(r"Cisco IOS Software.*?, Version ([0-9][^ ,]*)")
_ANY_VERSION = re.compile(r"\bVersion ([0-9][^ ,]*)")


def kind_of(token: str) -> dict:
    """What one help token is: ``{"kind": ...}`` and, for a range, its ``low`` and ``high``.
    Kinds: ``cr``, ``pipe``, ``keyword``, ``type`` (an interface type), ``range``, ``prefix4``,
    ``prefix6``, ``ipv4``, ``ipv6``, ``mac``, ``word``, ``line``, ``unknown``."""
    token = (token or "").strip()
    if token == "<cr>":
        return {"kind": "cr"}
    if token == "|":
        return {"kind": "pipe"}
    m = RANGE.fullmatch(token)
    if m:
        return {"kind": "range", "low": int(m.group(1)), "high": int(m.group(2))}
    if "A.B.C.D/" in token:
        return {"kind": "prefix4"}
    if "X:X:X:X::X/" in token:
        return {"kind": "prefix6"}
    if "A.B.C.D" in token:
        return {"kind": "ipv4"}
    if "X:X:X:X::X" in token:
        return {"kind": "ipv6"}
    if token == "H.H.H":
        return {"kind": "mac"}
    if token == "WORD":
        return {"kind": "word"}
    if token == "LINE":
        return {"kind": "line"}
    if KEYWORD.fullmatch(token):
        return {"kind": "keyword"}
    if TYPE.fullmatch(token):
        # Capitalised: an interface type (``BDI`` too). A placeholder of capitals Mercury does
        # not know is read as one as well: it is then refused at the check, as an interface the
        # golden does not hold (refusing by resemblance is safe).
        return {"kind": "type"}
    return {"kind": "unknown"}


def parse_help(text: str, typed: str, prompts=()) -> tuple:
    """``(entries, error)`` of one help answer: *entries* ``[(token, description)]`` in the
    device's order, *error* the device's ``%`` line when it refused the line instead (then no
    entries). *typed* is the line typed (its echo is skipped) and *prompts* the prompts a
    redrawn line starts with (those lines are skipped)."""
    entries, error = [], ""
    echo = (typed or "").strip()
    for raw in (text or "").replace("\r", "").split("\n"):
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.strip() == echo or any(line.startswith(p) for p in prompts if p):
            continue
        if line.lstrip().startswith("%"):
            error = error or line.strip()
            continue
        if line.strip() == "^":
            continue
        cont = CONTINUED.match(line)
        if cont and entries:
            token, words = entries[-1]
            entries[-1] = (token, f"{words} {cont.group(1)}".strip())
            continue
        m = HELP_LINE.match(line)
        if m:
            entries.append((m.group(1), m.group(2) or ""))
    return ([], error) if error else (entries, "")


def node_of(entries: list) -> dict:
    """A walked node from one help answer's *entries* (`parse_help`): its keywords, interface
    types, typed slots, and whether ``<cr>`` and ``|`` are offered. Children are not walked
    here: each child's ``node`` is the walk's to fill."""
    node = {"walked": True, "keywords": {}, "types": {}, "slots": [], "cr": False,
            "pipe": False}
    for token, words in entries:
        k = kind_of(token)
        kind = k["kind"]
        if kind == "cr":
            node["cr"] = True
        elif kind == "pipe":
            node["pipe"] = True
        elif kind == "keyword":
            node["keywords"].setdefault(token, {"help": words})
        elif kind == "type":
            node["types"].setdefault(token, {"help": words})
        else:
            node["slots"].append(dict(k, text=token, help=words))
    return node


def train_of(version: str) -> str:
    """An image's train, ``"17.6"`` of ``"17.06.01a"`` or ``"17.6.1a"``; ``""`` when none."""
    m = TRAIN.match(version or "")
    return f"{int(m.group(1))}.{int(m.group(2))}" if m else ""


def image_of(show_version: str) -> str:
    """The image version a ``show version`` answer names: the ``Cisco IOS Software`` line's
    (IOS-XE prints a second, zero-padded form first, ``17.06.01a``), else the first
    ``Version`` named; ``""`` when none."""
    m = _IOS_VERSION.search(show_version or "") or _ANY_VERSION.search(show_version or "")
    return m.group(1) if m else ""


def golden_train(golden: str) -> str:
    """The train a committed golden's ``version`` line names (``version 17.6``), or ``""``."""
    m = _GOLDEN_VERSION.search(golden or "")
    return m.group(1) if m else ""


def only_families(tree: dict, families) -> int:
    """*tree* kept only along *families*' paths (`router_reads.GRAMMAR_FAMILIES`, each words
    after ``show``), in place: a top-level keyword or a place no family's path runs through
    keeps its own entry (its help) and nothing under it, said as not walked. The check reads a
    grammar only along those paths, so the rest only carried what a device holds (a VRF's name
    under `show vrf ?`, C4389). Returns the number of places left out."""
    paths = [tuple(f.split()) for f in families]
    gone = [0]

    def count(node):
        if not isinstance(node, dict):
            return 0
        n = 1
        for e in (node.get("keywords") or {}).values():
            n += count(e.get("node"))
        for e in (node.get("types") or {}).values():
            n += count(e.get("node") if isinstance(e, dict) else None)
        return n + count(node.get("after_interface"))

    def keep(node, depth, along):
        """Under *node* (*depth* words in), keep the places *along* (the families whose words
        so far match) run through; a family whose words end at a place keeps all of it."""
        if not isinstance(node, dict):
            return
        for word, entry in (node.get("keywords") or {}).items():
            here = [p for p in along if p[depth] == word]
            if any(len(p) == depth + 1 for p in here):
                continue                              # a family's own words end here: all of it
            if here:
                keep(entry.get("node"), depth + 1, here)
                continue
            sub = entry.get("node")
            if isinstance(sub, dict) and (sub.get("keywords") or sub.get("types")
                                          or sub.get("after_interface")):
                gone[0] += count(sub) - 1
                entry["node"] = {"walked": False, "keywords": {}, "types": {}, "slots": [],
                                 "why": "outside the families a grammar fills"}

    keep(tree, 0, paths)
    return gone[0]


def without_configured_names(tree: dict, configuration: str) -> list:
    """*tree* with every keyword that is one of the device's own configured names left out, in
    place: a keyword whose help is only its own name (how IOS lists a VRF, an access list or a
    route map it holds, `show ip route vrf ?`) and that *configuration* (the device's
    committed golden) names as a word. Such a keyword is this device's value, never its
    platform's grammar, so a shipped grammar holds none (C4389: the first captures held a
    VRF's name), and its family's own slot (`{name}`) still takes it. Returns the paths left
    out, words after ``show``."""
    words = set(re.findall(r"[^\s]+", configuration or ""))
    gone = []

    def prune(node, path):
        if not isinstance(node, dict):
            return
        keywords = node.get("keywords") or {}
        for word in list(keywords):
            entry = keywords[word] or {}
            if (str(entry.get("help") or "").strip() == word) and word in words:
                del keywords[word]
                gone.append(" ".join(path + [word]))
                continue
            prune(entry.get("node"), path + [word])
        for kind, entry in (node.get("types") or {}).items():
            prune(entry.get("node") if isinstance(entry, dict) else None, path + [kind])
        prune(node.get("after_interface"), path + ["<interface>"])

    prune(tree, [])
    return gone


def name_of(platform: str, train: str) -> str:
    """A grammar file's name: ``<platform>__<train>.json`` (``cisco_iosxe__17.6.json``)."""
    return f"{platform}__{train}.json"


_LOADED = {}
_LOADED_LOCK = threading.Lock()


def shipped(platform: str, train: str, folder: str = None):
    """The committed grammar for *platform* and *train* (its whole document), or None: none
    kept, a name that is not one token each, or a file that does not read as this `FORMAT`
    (said in the log; the check then keeps the hand-kept forms, the closed side). Read once a
    file, by its modification time."""
    if not (platform and train and re.fullmatch(r"[a-z0-9_]{1,40}", platform)
            and re.fullmatch(r"\d{1,3}\.\d{1,3}", train)):
        return None
    path = os.path.join(folder or DIR, name_of(platform, train))
    try:
        stamp = os.stat(path).st_mtime_ns
    except OSError:
        return None
    with _LOADED_LOCK:
        held = _LOADED.get(path)
        if held and held[0] == stamp:
            return held[1]
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        log.warning("cli grammar: %s could not be read: %s", path, exc)
        return None
    if not (isinstance(doc, dict) and doc.get("format") == FORMAT
            and isinstance(doc.get("tree"), dict)):
        log.warning("cli grammar: %s is not a format %s grammar", path, FORMAT)
        return None
    with _LOADED_LOCK:
        _LOADED[path] = (stamp, doc)
    return doc
