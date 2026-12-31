"""Restore intent: a device's running configuration replaced by the file its committed intent
renders (docs/RESTORE_OR_KEEP_DESIGN.md, item 2; board restore-or-keep E, signed off
2026-12-06). The one exception to merge-only (CLAUDE.md, "Merge-only; a removal is Mode B").

**This module is the preview, slice 1: it sends nothing that changes the device.** It reads
the device on one session (`read_device`: the running configuration through `config_read.read`,
``show file systems`` for the default file system and its free bytes, ``show archive`` for
whether the device can roll a replace back on its own timer), and judges (`judge`):

- the file: `intent_match.intended_config`, THE render of committed intent (its secrets
  hydrated, in memory only); refused when there is no committed intent, when it is only
  onboarding's bootstrap, or when it does not render;
- a masked value in the file (`render_artifact.contains_mask`, the deploy's own refusal words);
- an account the file would change or remove: the deploy's `assert_credentials_unchanged` for
  a change, and here a removal, since a replace removes what the file lacks (CLAUDE.md, "A
  deploy or restore may add an account, never change one");
- the management path missing from the file: each interface `removal.management_path` reads
  as the one Mercury reaches the device on in running is in the file with the same address,
  and the file has a ``line vty`` section and the account Mercury signs in with;
- the transfer: the device fetches the file from Mercury by TFTP, IPv4 only (C1245), so a
  device Mercury manages over IPv6 is refused by name;
- the device's default file system, with room for the file and the rollback file;
- the archive: with one, the replace runs on the device's own timer; without one, no timer
  rolls it back on its own, which the preview says (measured 2026-12-06: IOS-XE refuses
  ``time`` without an archive);
- observe-only and another operation holding the device, as Reload judges them.

The difference is `intent_match.intent_match`'s, the deploy plan's own comparison, with its
classes (`differs.classify`) and the lines its image prints by default named as left out
(`platform_defaults.printed`): those are not in the file and are printed again after it.

The confirm binds the file's hash, the running read's hash and intent's version (`fingerprint`);
a moved part is named by `BOUND_WORDS`. The apply (slice 2) and the route and screen (slice 3)
are not built yet.
"""

import hashlib
import ipaddress
import json
import logging

from modules import words as W
import os
import re
import time

log = logging.getLogger(__name__)

KIND = "restore intent"
#: The file names on the device's file system, each keyed by the fingerprint (board E).
INTENT_FILE = "mercury-intent-{key}.cfg"
BEFORE_FILE = "mercury-before-{key}.cfg"
#: The reads, each a whole command on the read-only allowlist.
READS = ("show file systems", "show archive", "show ip interface brief")
_READ = dict(read_timeout=60, strip_prompt=True, strip_command=True)

_FS = re.compile(r"^\*.*?\s(\S+:)(?=\s|$)", re.M)
#: ``show file systems``' line marked ``*``: its size and free bytes, then its name.
_FS_FREE = re.compile(r"^\*\s+(\d+)\s+(\d+)\s", re.M)
#: ``show archive``'s answers, measured 2026-11-29 (read-only, C4368): the IOS-XE router's
#: "Archive feature not enabled"; the vIOS-L2 switch's "The next archive file will be named …".
_ARCHIVE_OFF = re.compile(r"archive feature not enabled", re.I)
_ARCHIVE_ON = re.compile(r"next archive file will be named", re.I)

#: Each part the confirm binds, in words, for the refusal naming what moved.
BOUND_WORDS = {"file": "the file its intent renders", "running": "what it runs",
               "intent": "its committed intent",
               "transfer": "how the file travels (file system, responder, timer)"}


def file_system(text: str) -> str:
    """The default file system from ``show file systems`` (the line marked ``*``), or ""."""
    m = _FS.search(text or "")
    return m.group(1) if m else ""


def bytes_free(text: str):
    """The default file system's free bytes from ``show file systems``, or None."""
    m = _FS_FREE.search(text or "")
    return int(m.group(2)) if m else None


def archive_state(text: str) -> str:
    """``on``, ``off`` or ``unknown`` from ``show archive``'s answer: an answer neither measured
    form names is unknown, never off."""
    if _ARCHIVE_OFF.search(text or ""):
        return "off"
    if _ARCHIVE_ON.search(text or ""):
        return "on"
    return "unknown"


def _repo(list_name: str) -> str:
    from modules.config import get_list_data_dir
    return os.path.join(get_list_data_dir(list_name), "config_repo")


def _device(list_name: str, host: str):
    from modules.nsot.restore import _devices_of
    return next((d for d in _devices_of(list_name) if d.get("hostname") == host), None)


def server() -> tuple:
    """``(address, why not)``: the address the device fetches the file from, the host's one
    IPv4 address on the interface the ZTP responder serves udp/69 on (`features.dhcp.ztp_server`,
    the same derivation a ZTP pool's option 150 uses; never stored)."""
    from modules.nsot.features import FeatureIntentInvalid
    from modules.nsot.features.dhcp import ztp_server

    try:
        return ztp_server(), ""
    except FeatureIntentInvalid as exc:
        return "", str(exc).replace("a pool with ztp: true needs", "Restore intent needs")


#: `ping`'s answer, both dialects: "Success rate is 100 percent (5/5)".
_SUCCESS = re.compile(r"Success rate is (\d+) percent \((\d+)/(\d+)\)")


def read_device(device: dict, address: str = "") -> dict:
    """ONE session: the running configuration (`config_read.read`), then each of `READS`, and
    `ping <address>` when the responder's *address* is known (whether the device reaches it).
    ``{"running", "file_systems", "archive", "brief", "ping"}`` (*brief* the live interface
    addresses, a DHCP-learned one among them, L1). Reads only, so it takes no hold."""
    from modules import config_read
    from modules.connection import with_temp_connection

    def read(conn):
        out = {"running": config_read.read(conn, device.get("hostname", ""))}
        out["file_systems"] = conn.send_command("show file systems", **_READ) or ""
        out["archive"] = conn.send_command("show archive", **_READ) or ""
        out["brief"] = conn.send_command("show ip interface brief", **_READ) or ""
        out["ping"] = (conn.send_command(f"ping {address}", **_READ) or "") if address else ""
        return out

    return with_temp_connection(device, read)


def _h(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def _gate(key: str, name: str, state: str, detail: str) -> dict:
    return {"key": key, "name": name, "state": state, "detail": detail}


def _accounts_gate(host: str, text: str, running: str) -> dict:
    """No account the device holds is changed or removed by the file (the deploy's own
    comparison for a change, `deploy.assert_credentials_unchanged`; a removal here, since a
    replace removes what the file lacks). Names the account and the form, never a value."""
    from types import SimpleNamespace

    from modules.nsot.deploy import assert_credentials_unchanged
    from modules.nsot.render_artifact import CredentialWouldChange, credential_lines

    held = credential_lines(running)
    problems = []
    try:
        assert_credentials_unchanged(
            text, SimpleNamespace(capture_credentials=held, device=host), operation="restore")
    except CredentialWouldChange as exc:
        problems.append(str(exc))
    gone = sorted(set(held) - set(credential_lines(text)))
    if gone:
        problems.append(f"the file lacks {W.counted(len(gone), 'account')} {host} holds, so the replace "
                        f"would remove them: {', '.join(gone)}. A restore may add an account, "
                        "never change or remove one; rotate or remove an account through its "
                        "own path")
    if problems:
        return _gate("accounts", "No account changes", "fail", "; ".join(problems))
    return _gate("accounts", "No account changes", "pass",
                 f"each of the {W.counted(len(held), 'account')} {host} holds is in the file, unchanged")


def _route_to_mercury(host: str, text: str, running: str, mgmt_ip: str) -> tuple:
    """``(problem, words)``: whether the file still carries the device's packets to Mercury's
    own address toward it (`bounce.manager_toward`), as running does (`removal.way_back`).
    Refused only when running reaches Mercury by what it writes, the file does not, and the
    file runs no routing protocol that could. One taken away where another way is left, or
    may be, is said: a route nobody's intent holds is what a restore is for."""
    from modules.heal.bounce import manager_toward
    from modules.nsot.removal import _chains, learns_routes, management_path, way_back

    chains = _chains(running)
    mgmt = set(management_path(chains, mgmt_ip))
    vrf = next((line.split()[-1] for line, chain in chains
                if chain and chain[0] in mgmt
                and re.match(r"(ip )?vrf forwarding ", line.strip())), "")
    if vrf:
        return "", f"its route to Mercury is in VRF {vrf}, which this does not judge"
    manager, why = manager_toward(mgmt_ip)
    if not manager:
        return (f"Mercury's own address toward {host} could not be read ({why}), so whether the "
                "file keeps the route to it cannot be judged", "")
    now, then = way_back(running, manager), way_back(text, manager)
    named = lambda got: "; ".join(f"`{line}`" for line in got["lines"])  # noqa: E731
    if then["how"] == "connected":
        return "", f"Mercury ({manager}) on a network the file's interfaces hold"
    if then["how"] == "static":
        return "", f"the route to Mercury ({manager}), {named(then)}"
    left = (f"; the file's {named(then)} has a next hop it reaches by nothing"
            if then["how"] == "unresolved" else "")
    if now["how"] not in ("connected", "static"):
        return "", (f"{host}'s running configuration writes no way of its own to Mercury "
                    f"({manager}), so a routing protocol carries it, which this does not judge")
    by = named(now) if now["lines"] else "a network its interfaces hold"
    if learns_routes(text):
        return "", (f"running reaches Mercury ({manager}) by {by}, which the file takes away"
                    f"{left}; the file runs a routing protocol that may carry it, which this "
                    "does not judge")
    return (f"{host} reaches Mercury ({manager}) by {by} in running, and nothing in the file "
            f"reaches it{left}, so the replace would cut Mercury off: put the route in intent "
            "first", "")


def _path_gate(host: str, text: str, running: str, mgmt_ip: str, username: str) -> dict:
    """The management path is in the file: each interface running holds Mercury's address on
    (`removal.management_path`) is in the file with the same address, a ``line vty`` section,
    the account Mercury signs in with, and a route to Mercury (`_route_to_mercury`). Running naming none is refused: an unreadable path
    neither passes nor fails."""
    from modules.nsot.removal import _chains, management_path
    from modules.nsot.render_artifact import credential_lines

    name = "The management path is in the file"
    have = management_path(_chains(running), mgmt_ip)
    if not have:
        return _gate("path", name, "fail", (
            f"no interface in {host}'s running configuration holds its management address "
            f"{mgmt_ip or '(none in the inventory)'} or takes one by DHCP, so whether the file "
            "keeps the path Mercury reaches it on cannot be judged"))
    got = management_path(_chains(text), mgmt_ip)
    problems = [f"{header} holds {how} in running and "
                + (f"{got[header]} in the file" if header in got else "not in the file")
                for header, how in sorted(have.items()) if got.get(header) != how]
    if not re.search(r"^line vty ", text or "", re.M):
        problems.append("the file has no `line vty` section, and running's is how Mercury "
                        "signs in")
    if username and f"username:{username}" not in credential_lines(text):
        problems.append(f"the file has no `username {username}` line, the account Mercury "
                        "signs in with")
    lost, route = _route_to_mercury(host, text, running, mgmt_ip)
    if lost:
        problems.append(lost)
    if problems:
        return _gate("path", name, "fail", "; ".join(problems))
    shown = ", ".join(f"{h.removeprefix('interface ')} with {how}" for h, how in sorted(have.items()))
    return _gate("path", name, "pass",
                 f"{shown}, `line vty`, the account Mercury signs in with; {route}")


def _transfer_gate(host: str, mgmt_ip: str, address: str, address_why: str,
                   ping: str, peers: list = ()) -> dict:
    """The device fetches the file from Mercury's responder by TFTP, IPv4 only (C1245): the
    responder's *address* is known, and the device's `ping` to it answered; *peers* the
    addresses it is served to (`addresses`: running's and the live ones, L1), named."""
    name = "The file can reach it"
    try:
        family = ipaddress.ip_address((mgmt_ip or "").split("/")[0]).version
    except ValueError:
        return _gate("transfer", name, "fail", (
            f"{host}'s management address {mgmt_ip!r} is not an address, so the TFTP fetch "
            "the restore uses has no family to judge"))
    if family == 6:
        return _gate("transfer", name, "fail", (
            f"{host} is managed over IPv6 ({mgmt_ip}), and the device fetches the file by "
            "TFTP from Mercury over IPv4 only: Restore intent cannot serve a device "
            "managed over IPv6 yet"))
    if not address:
        return _gate("transfer", name, "fail", address_why or (
            "Mercury's responder address is not known, so the device has nowhere to fetch "
            "the file from"))
    m = _SUCCESS.search(ping or "")
    if not m:
        return _gate("transfer", name, "fail", (
            f"{host}'s `ping {address}` (Mercury's responder) gave no success rate, so whether "
            "it reaches the responder is not known"))
    if int(m.group(2)) == 0:
        return _gate("transfer", name, "fail", (
            f"{host} does not reach Mercury's responder at {address}: `ping {address}` "
            f"answered {m.group(2)} of {m.group(3)}"))
    return _gate("transfer", name, "pass", (
        f"{host} reaches Mercury's responder at {address} ({m.group(2)} of {m.group(3)} "
        f"pings) and fetches the file by TFTP over IPv4, served only to {host}'s own "
        "addresses" + (f" ({', '.join(peers)}, read live)" if peers else "")
        + " while the restore holds it"))


def _storage_gate(host: str, reads: dict, size: int, running: str) -> dict:
    """The default file system, with room for the file and the rollback file."""
    name = "Room on its file system"
    fs = file_system(reads.get("file_systems"))
    if not fs:
        return _gate("storage", name, "fail", (
            f"`show file systems` on {host} names no default file system (no line marked "
            "`*`), so there is nowhere to put the file"))
    free = bytes_free(reads.get("file_systems"))
    need = size + len((running or "").encode("utf-8"))
    if free is None:
        return _gate("storage", name, "fail", (
            f"`show file systems` on {host} gives no free bytes for {fs}, so whether the "
            f"file and the rollback file ({need} bytes) fit is not known"))
    if free < need:
        return _gate("storage", name, "fail", (
            f"{fs} has {free} bytes free and the file and the rollback file need {need}"))
    return _gate("storage", name, "pass",
                 f"{fs} has {free} bytes free; the file and the rollback file need {need}")


def _archive_gate(host: str, reads: dict) -> dict:
    """Whether the device can roll a replace back on its own timer."""
    state = archive_state(reads.get("archive"))
    name = "Its own timer"
    if state == "on":
        return _gate("archive", name, "pass", (
            f"{host} has an archive, so the replace runs with its own timer: if the session "
            "is lost, the device rolls itself back"))
    if state == "off":
        # The independent review's H3 (2026-12-06): without the device's own timer, a file
        # that cuts Mercury's path leaves nothing to put it back, and the checks that would
        # make that safe are not built yet. Refused until they are (C4469).
        return _gate("archive", name, "fail", (
            f"{host} has no archive, so no timer rolls the replace back on its own if it cuts "
            "Mercury's path; the checks that would make that safe (the route to Mercury in "
            "the file, a repair route independent of the path) are not built yet, so Restore "
            "waits for them on a device without an archive"))
    return _gate("archive", name, "fail", (
        f"`show archive` on {host} answered neither 'Archive feature not enabled' nor a next "
        "archive file, so whether it can roll back on its own timer is not known"))


def printed_left_out(running: str, platform: str) -> list:
    """The lines *running* holds that its image prints by default (`platform_defaults.printed`):
    not in the file, printed again after it, never a difference."""
    from modules.nsot import platform_defaults
    from modules.nsot.removal import _chains

    return [line.strip() for line, chain in _chains(running)
            if platform_defaults.printed(" > ".join(chain), line, platform)]


def _holds(text: str, name: str) -> bool:
    """Whether the file *text* holds what `normalize.excluded_unrenderable` names as *name*: a
    block's header line, or ``<section>: <line>`` as that line inside that section."""
    lines = (text or "").split("\n")
    section, _sep, child = name.partition(": ")
    if child and section.startswith(("interface ", "router bgp ")):
        at = next((i for i, ln in enumerate(lines) if ln.rstrip() == section), None)
        if at is None:
            return False
        for ln in lines[at + 1:]:
            if not ln[:1].isspace():
                return False
            if ln.strip() == child:
                return True
        return False
    return any(ln.strip() == name for ln in lines)


def _difference(repo: str, list_name: str, host: str, running: str, platform: str,
                text: str) -> dict:
    """What the replace changes, as the deploy plan compares (`intent_match`), masked, with its
    classes and the printed defaults left out."""
    from modules.nsot.intent_match import intent_match

    # Every line, never the first 20 a check carries: the preview draws each line the replace
    # removes and gives (CLAUDE.md, Restore's exception to merge-only).
    got = intent_match(repo, list_name, host, running, platform, cap=None)
    from modules import redact
    from modules.nsot import normalize

    left = printed_left_out(running, platform)
    # C4478: what the device holds and intent cannot is out of the comparison; the file keeps
    # it from the device (`_kept`), and the preview names it, so nothing it keeps is unsaid.
    # Names are printed (`banner exec ^C`): the file is read as printed (C4477, its review).
    kept = [redact.redact_text(h) for h in normalize.excluded_unrenderable(running)
            if _holds(printed(text), h)]
    return {"state": got["state"], "adds": got["adds"], "removes": got["removes"],
            "reordered": got["reordered"], "lines": got["lines"], "classes": got["classes"],
            "why": got["why"], "printed_left_out": len(left), "kept": kept,
            "file_lines": len((text or "").splitlines())}


def transfer_of(fs: str, address: str, timed: bool) -> str:
    """How the file travels and lands, as the steps name it: the file system, the responder's
    address, and whether the replace is timed (the review's M3: each changes what is sent)."""
    return f"{fs}|{address}|{'timed' if timed else 'untimed'}"


#: The device's own `version` line, as its running configuration prints it.
_VERSION = re.compile(r"^version \S+[ \t]*$", re.M)


def version_line(running: str) -> str:
    """*running*'s ``version`` line, or "" where it prints none."""
    m = _VERSION.search(running or "")
    return m.group(0).rstrip() if m else ""


#: Lines a device prints that no render gives and that the device cannot remove: a replace
#: whose file lacks them removes them every pass and never converges (C4477, the switch's
#: third live run: `no boot-start-marker`, `no boot-end-marker` in each of five passes).
DEVICE_MARKERS = ("boot-start-marker", "boot-end-marker")


#: An access-list entry's number as a device prints it: IPv6's `sequence 10 `, IPv4's `10 `.
_ENTRY_NUMBER = re.compile(r"^(sequence\s+)?(\d+)\s+")
#: A line under an access list's header that is an entry, numbered or not: a rule or a remark
#: (the second review's M-b: `statistics per-entry` is the list's, never numbered).
_ENTRY = re.compile(r"^(?:sequence\s+)?(?:\d+\s+)?(?:permit|deny|evaluate|dynamic|remark)\b")
#: The largest entry number IOS takes.
_MAX_ENTRY = 2147483647


def _family(header: str) -> str:
    """An access list's address family, by its header."""
    return "ipv6" if header.lstrip().startswith("ipv6 ") else "ip"


def _style(printed: list):
    """How a list's printed rules are numbered: ``sequence`` (`sequence 10 permit`),
    ``numbered`` (`10 permit`), ``unnumbered``, or None where it prints no rule. A remark's
    form, and a line that is no entry, say nothing of the rules'."""
    got = None
    for e in printed:
        s = e.strip()
        if not _ENTRY.match(s):
            continue
        m = _ENTRY_NUMBER.match(s)
        if s[m.end():].startswith("remark") if m else s.startswith("remark"):
            continue
        style = ("sequence" if m.group(1) else "numbered") if m else "unnumbered"
        if got in (None, "unnumbered"):
            got = style
    return got


def _kept(running: str) -> dict:
    """What *running* holds that intent cannot (C4478): the lines `normalize.strip_for_roundtrip`
    takes from both sides of every comparison, so the Intent check never sees them, and a
    replace whose file lacks them removes them (the switch's third run: `no banner login`,
    `no banner incoming`, `no banner exec`) or never converges on what the device re-makes.
    ``blocks``: each run of top-level blocks (a banner with its body, a certificate chain, the
    device's own trustpoint, its licence UDI), with the top-level line it follows (``after``,
    "" for none); ``children``: each line inside a section (AutoInstall's client-id, IOS-XE's
    own BGP logging), with its section's header (``in``). The device's printed form, verbatim."""
    from modules.nsot import normalize as n

    lines = (running or "").replace("\r\n", "\n").split("\n")
    blocks, children = [], []
    serial = n._device_serial(running or "")
    after, run, in_banner, in_block, section, interface = "", None, False, False, "", ""
    prev = ""
    for line in lines:
        stripped = line.strip()
        if in_banner:
            # Verbatim, trailing spaces kept (the review's LOW); it ends only at its delimiter:
            # a bare `!` is banner text (the review's HIGH: ended there, the file's banner had
            # no `^C` and would have swallowed every line after it on the device).
            run["lines"].append(line)
            if "^C" in line:
                in_banner = False
            continue
        if in_block:
            if line.startswith((" ", "\t")) or stripped == "quit":
                # A certificate's `quit` is printed indented by a tab, which the file's gate
                # refuses as nothing a device's CLI takes (`_unsendable_lines`); its indent is
                # only whitespace to IOS, so a space stands for it. A banner's text is never
                # changed: one holding a tab is refused, never altered.
                run["lines"].append(line.rstrip().replace("\t", " "))
                continue
            in_block = False
        opens_banner = any(stripped.startswith(p) for p in n._BANNER_OPENERS)
        if opens_banner or n._opens_device_owned(stripped, line):
            if run is None:
                run = {"after": after, "lines": []}
                blocks.append(run)
            run["lines"].append(line if opens_banner else line.rstrip())
            in_banner = opens_banner and line.count("^C") < 2
            in_block = not opens_banner
            continue
        if not line[:1].isspace():
            if stripped and stripped != "!":
                after, run = line.rstrip(), None
            section, prev = line.rstrip(), line.rstrip()
            interface = stripped[len("interface "):] if stripped.startswith("interface ") else ""
        elif n._autoinstall_client_id(line, interface, serial) or n._bgp_own(line, section):
            children.append({"in": section, "after": prev, "line": line.rstrip()})
        elif stripped:
            prev = line.rstrip()
    if in_banner:
        run["unclosed"] = True              # its `^C` never came: never served (`judge`)
    return {"blocks": blocks, "children": children}


#: The byte IOS writes a banner's delimiter as in its own files, and prints as `^C`: measured
#: 2026-12-07 on the switch's own archive copy (`more /binary`: six 0x03 bytes for its three
#: banners, no `^C`), after its fourth Restore run listed the banners in each of five passes,
#: their text "failed to apply" from a file that gave the printed `^C` (C4477).
BANNER_DELIMITER = "\x03"


def printed(text: str) -> str:
    """*text* as a device prints it: each banner delimiter shown as `^C`. What the preview
    draws, the record keeps and the file's gates judge (the render itself is judged printable
    on its own, so the one byte outside printable ASCII a file holds is a kept banner's)."""
    return (text or "").replace(BANNER_DELIMITER, "^C")


def _delimited(block: list) -> list:
    """A kept block's lines as the file gives them: each banner's printed `^C` as IOS's own
    delimiter byte (`BANNER_DELIMITER`); any other line as it is."""
    from modules.nsot import normalize as n

    out, in_banner = [], False
    for line in block:
        opens = any(line.strip().startswith(p) for p in n._BANNER_OPENERS)
        if opens or in_banner:
            out.append(line.replace("^C", BANNER_DELIMITER))
            # Inside a banner only its closing `^C` ends it, whatever the line begins with
            # (C4480: a body line beginning with a banner keyword and holding the close kept
            # the banner open past its end); outside one, an opener without its close opens one.
            in_banner = ("^C" not in line) if in_banner else line.count("^C") < 2
        else:
            out.append(line)
    return out


def _with_kept(lines: list, kept: dict) -> list:
    """*lines* (the file) with what the device holds and intent cannot (`_kept`), where the file
    lacks it: each run of blocks after the top-level block it followed on the device (its
    indented body passed), or before ``end`` where the file has no such line; each child line
    after the line it followed in its section on the device where the file holds that line
    there, else straight after the section's header, where the file has that section. A
    section the file does not hold takes its children with it, as intent asks."""
    out = list(lines)
    have = {printed(ln).rstrip() for ln in out}
    for child in kept.get("children") or ():
        if child.get("line") in have:
            continue
        at = next((i for i, ln in enumerate(out) if ln.rstrip() == child.get("in")), None)
        if at is None:
            continue
        end = at + 1
        while end < len(out) and out[end][:1].isspace():
            end += 1
        follows = next((i for i in range(at + 1, end)
                        if out[i].rstrip() == child.get("after")), at)
        out.insert(follows + 1, child["line"])
    for block in kept.get("blocks") or ():
        got = [ln for ln in block.get("lines") or ()]
        if not got or got[0] in have:
            continue
        at = next((i for i, ln in enumerate(out)
                   if block.get("after") and ln.rstrip() == block["after"]), None)
        if at is not None:
            at += 1
            while at < len(out) and out[at][:1].isspace():
                at += 1
        else:
            at = next((i for i, ln in enumerate(out) if ln.rstrip() == "end"), len(out))
        out[at:at] = _delimited(got)
        have.update(got)
    return out


def device_forms(running: str) -> dict:
    """What the file carries from *running* so the replace converges (C4477): its ``version``
    line (C4475), the markers it prints (`DEVICE_MARKERS`), each access list's lines as it
    prints them, by the list's header line, and how it numbers each address family's rules
    (`_style`), which a list it does not hold yet takes (the first review's M1). Holds no
    secret: a version, two fixed words, access-list lines and three words. The serving
    record carries it, so the responder gives the same bytes."""
    from modules.nsot.deploy import _ACL_HEADER

    lines = (running or "").replace("\r\n", "\n").split("\n")
    top = {ln.rstrip() for ln in lines if ln and not ln[0].isspace()}
    entries, header = {}, None
    for ln in lines:
        if ln and not ln[0].isspace():
            header = ln.rstrip() if _ACL_HEADER.match(ln) else None
            if header:
                entries.setdefault(header, [])
        elif header and ln.strip():
            entries[header].append(ln.rstrip())
    numbering = {}
    for header, held in entries.items():
        style, fam = _style(held), _family(header)
        if style and numbering.get(fam) in (None, "unnumbered"):
            numbering[fam] = style
    return {"version": version_line(running),
            "markers": [m for m in DEVICE_MARKERS if m in top],
            "entries": entries, "numbering": numbering, "kept": _kept(running)}


def _in_intent_order(found: list) -> list:
    """*found* (each ``(kind, indent, text, device line, intent's number)``) in the order intent
    asks the device to evaluate it: by intent's own numbers where it numbers every rule, each
    unique, each remark and other line moving with the rule after it (the second review's
    H-a: a list printed with its numbers falling, a standard list's hashed hosts, is asked in
    number order); else as rendered."""
    rules = [f for f in found if f[0] == "rule"]
    nums = [f[4] for f in rules]
    if not rules or None in nums or len(set(nums)) != len(nums):
        return list(found)
    groups, group = [], []
    for f in found:
        group.append(f)
        if f[0] == "rule":
            groups.append(group)
            group = []
    ordered = sorted(groups, key=lambda g: g[-1][4])
    return [f for g in ordered for f in g] + group


def _numbered(found: list, style: str) -> list:
    """Each line of one list (``(kind, indent, text, device line, intent's number)``, in
    intent's order) as the device is given it, on a device that numbers its entries: every
    rule and remark numbered, rising, so the device evaluates them in intent's order and no
    number repeats (the first review's H1, the second's M-a); a line that is no entry as it
    is. The anchors are intent's own numbers where it numbers every rule, else the device's
    numbers for the entries it holds; the entries between are numbered inside the gaps; where
    the anchors fall, leave no room or pass `_MAX_ENTRY`, the list is numbered 10, 20, ..."""
    prefix = "sequence " if style == "sequence" else ""
    seq = [i for i, f in enumerate(found) if f[0] in ("rule", "remark")]
    rules = [found[i] for i in seq if found[i][0] == "rule"]
    anchors = {}
    if rules and all(f[4] is not None for f in rules):
        anchors = {i: found[i][4] for i in seq if found[i][0] == "rule"}
    else:
        for i in seq:
            dev = found[i][3]
            m = _ENTRY_NUMBER.match(dev.strip()) if dev else None
            if m:
                anchors[i] = int(m.group(2))
    numbers, last, pending = {}, 0, []
    for i in seq + [None]:
        if i is not None and i not in anchors:
            pending.append(i)
            continue
        upto = anchors[i] if i is not None else last + 10 * (len(pending) + 1)
        step = (upto - last) // (len(pending) + 1)
        if step < 1:
            break
        for k, j in enumerate(pending, 1):
            numbers[j] = last + step * k
        if i is not None:
            numbers[i] = last = anchors[i]
        pending = []
    if len(numbers) != len(seq) or any(n > _MAX_ENTRY for n in numbers.values()):
        numbers = {i: 10 * (k + 1) for k, i in enumerate(seq)}
    out = []
    for i, (_kind, indent, text, dev, _n) in enumerate(found):
        if i not in numbers:
            out.append(indent + text)
        else:
            line = f"{indent}{prefix}{numbers[i]} {text}"
            out.append(dev if dev is not None and dev.strip() == line.strip() else line)
    return out


def as_forms(forms) -> dict:
    """*forms* as `device_forms` gives them; a bare string is a version line, the shape a
    serving record written before C4477 carries (expand, then contract)."""
    if isinstance(forms, dict):
        return forms
    return {"version": forms} if isinstance(forms, str) and forms else {}


def in_device_forms(text: str, forms) -> str:
    """The file as the device is given it, in its own forms where intent and it agree (C4477):
    led by its version line (`with_version`); each marker it prints beside its partner, or
    after the ``hostname`` line (or the version line), where the render has none; and each
    access list's entries in the order intent asks (`_in_intent_order`), numbered as the
    device numbers that list's rules, or its family's where it lacks the list (`_style`):
    unnumbered where it prints them so (the switch, C4426), every entry numbered and rising
    where it numbers them (`_numbered`), as rendered where it holds no list of that family. An
    entry the device holds, under the same header, takes its printed line where it is the
    same entry by the deploy's rule (`deploy.acl_entry_form`) and that line keeps the order;
    a line that is no entry (`_ENTRY`) is never numbered. Nothing intent asks for is added,
    dropped or reordered: the difference the preview draws is the same; only forms change."""
    from modules.nsot.deploy import _ACL_HEADER, acl_entry_form

    forms = as_forms(forms)
    text = with_version(text, str(forms.get("version") or ""))
    if not text:
        return text
    lines = text.replace("\r\n", "\n").split("\n")
    top = {ln.rstrip() for ln in lines if ln and not ln[0].isspace()}
    start, end = DEVICE_MARKERS
    for m in [m for m in forms.get("markers") or () if m in DEVICE_MARKERS and m not in top]:
        pair = end if m == start else start
        if pair in top:                                      # the review's L1: beside its pair
            at = next(i for i, ln in enumerate(lines) if ln.rstrip() == pair)
            at -= 1 if m == start else 0
        else:
            at = next((i for i, ln in enumerate(lines) if ln.startswith("hostname ")),
                      next((i for i, ln in enumerate(lines) if ln.startswith("version ")), -1))
        lines[at + 1:at + 1] = [m]
        top.add(m)
    lines = _with_kept(lines, forms.get("kept") or {})
    held = forms.get("entries") or {}
    numbering = forms.get("numbering") or {}
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        out.append(ln)
        i += 1
        if not (ln and not ln[0].isspace() and _ACL_HEADER.match(ln)):
            continue
        header = ln.rstrip()
        # A list the device holds keeps its own style; one it lacks takes the family's (the
        # second review's L-b).
        style = _style(held.get(header) or ()) or numbering.get(_family(header))
        unused, found, start = list(held.get(header) or ()), [], i
        while i < len(lines) and lines[i][:1].isspace() and lines[i].strip():
            body = lines[i]
            i += 1
            indent, s = body[:len(body) - len(body.lstrip())], body.strip()
            if not _ENTRY.match(s):
                found.append(("other", indent, s, None, None))
                continue
            want = acl_entry_form([header], body)
            same = next((e for e in unused if acl_entry_form([header], e) == want), None)
            if same is not None:
                unused.remove(same)
            m = _ENTRY_NUMBER.match(s)
            text = s[m.end():] if m else s
            found.append(("remark" if text.startswith("remark") else "rule", indent, text,
                          same, int(m.group(2)) if m else None))
        if style in ("numbered", "sequence"):
            out.extend(_numbered(_in_intent_order(found), style))
        elif style == "unnumbered":
            out.extend(dev if dev is not None else indent + text
                       for _k, indent, text, dev, _n in _in_intent_order(found))
        else:
            out.extend(lines[start:i])
    return "\n".join(out)


def with_version(text: str, version: str) -> str:
    """The file as the device is given it: the committed intent's render led by the device's
    own ``version`` line (C4475: the switch refused the render alone, "%The input file is not
    a valid config file", where the replace probe's files, the device's own copies, carried
    it). The fingerprint binds the running configuration it is read from, and the serving
    record carries it, so the preview, the run and the responder give the same bytes."""
    if not text or not version or text.startswith("version "):
        return text
    return f"{version}\n{text}"


def fingerprint(text: str, running: str, intent_base: str, transfer: str = "") -> str:
    """What the confirm binds: the file, what the device runs, intent's version, and how the
    file travels (`transfer_of`), so every line the steps name is bound."""
    shown = json.dumps({"file": _h(text), "running": _h(running), "intent": intent_base or "",
                        "transfer": transfer or ""}, sort_keys=True)
    return hashlib.sha256(shown.encode("utf-8")).hexdigest()[:16]


def _bound(text: str, running: str, intent_base: str, transfer: str = "") -> dict:
    return {"file": _h(text)[:12], "running": _h(running)[:12],
            "intent": (intent_base or "")[:12], "transfer": transfer or ""}


def moved(bound: dict, now: dict) -> list:
    """Each part of *bound* that differs in *now*, in words with both values."""
    return [f"{BOUND_WORDS[k]} ({bound.get(k) or 'none'} at the preview, {now.get(k) or 'none'} "
            "now)" for k in BOUND_WORDS if bound.get(k) != now.get(k)]


def _refused(host: str, why: str) -> dict:
    return {"ok": False, "host": host, "error": f"Not restored: {why}. Nothing was sent."}


def _section(config: str, header_of, platform: str) -> list:
    """The children of the top-level section *header_of* picks (a header test), each
    canonicalised (`ifnames.canonicalise_line`), the defaults an image prints and those it
    never prints left out (`platform_defaults.printed` and `hidden`, as the deploy plan
    compares); ``None`` when no section is picked."""
    from modules.nsot import ifnames, platform_defaults
    from modules.nsot.removal import _chains

    out, found = [], False
    for line, chain in _chains(config):
        if not chain:
            found = found or header_of(line.strip())
            continue
        if not header_of(chain[0].strip()):
            continue
        if platform_defaults.printed(" > ".join(chain), line, platform) \
                or platform_defaults.hidden(chain, line):
            continue
        out.append(ifnames.canonicalise_line(line.strip()))
    return out if found else None


def _protected_gate(list_name: str, host: str, running: str, text: str, platform: str) -> dict:
    """B, the protected set (`modules/protected.py`), asked of a whole replace: every interface
    and VLAN protected on *host* (`protected.for_network`'s objects) has the same section in
    the file as in running, printed defaults aside, so the replace changes none of them. A set
    that cannot be read refuses; a network whose devices are not NetBox's has no protected
    objects (said), its management path the check above."""
    from modules import protected

    name = "Nothing protected changes"
    pset = protected.for_network(list_name)
    on = protected.held_on(pset, host)
    if on["state"] == "none":
        return _gate("protected", name, "pass", f"{on['words']}; the management path is "
                                                "checked above")
    if on["state"] != "ok":
        return _gate("protected", name, "fail", on["words"])
    objects = on["objects"]
    problems = []
    for header, why, pick in protected.sections(objects):
        have, got = _section(running, pick, platform), _section(text, pick, platform)
        if have == got:
            continue
        if have is None or got is None:
            where = "running" if got is None else "the file"
            problems.append(f"{header} ({why}) is in {where} and not in "
                            f"{'the file' if got is None else 'running'}")
            continue
        gone = [x for x in have if x not in got]
        added = [x for x in got if x not in have]
        problems.append(f"{header} ({why}) differs: {W.counted(len(gone), 'line')} only in running, "
                        f"{len(added)} only in the file" + ("" if gone or added
                                                           else ", the order changed"))
    if problems:
        return _gate("protected", name, "fail", "; ".join(problems) + (
            ". No write may change a protected object (B), and a replace changes every line "
            "it differs on"))
    return _gate("protected", name, "pass", (
        f"{W.counted(len(objects.get('interfaces', {})), 'protected interface')} and "
        f"{W.counted(len(objects.get('vlans', {})), 'VLAN')} on {host}, each the same in the file "
        f"({pset.get('source')})"))


#: How far ahead the no-change window check looks: the run holds the device up to about 9
#: minutes where the device's own timer runs (its timer of `TIMER_MINUTES`, the settle bound
#: and the watch; slice 3's review), so a run started now must also end before a window.
RUN_SPAN_S = 10 * 60


def _window_gate(host: str, now=None) -> dict:
    """No configured no-change window (`change_windows`, the installation's one source; none
    by default) covers now or the run's next `RUN_SPAN_S`: a window holds every change, and a
    replace the size of a device's whole configuration is never begun into one (C4469)."""
    from modules import change_windows

    now = time.time() if now is None else float(now)
    set_ = change_windows.windows()
    if not set_:
        return _gate("window", "No no-change window holds it", "pass",
                     "no no-change window is set")
    for t in range(int(now), int(now) + RUN_SPAN_S + 1, 60):
        w = change_windows.holding(t, given=set_)
        if w:
            when = "holds every change now" if t == int(now) else (
                f"begins within the run's {RUN_SPAN_S // 60} minutes")
            return _gate("window", "No no-change window holds it", "fail", (
                f"{change_windows.words(w, t)} {when}, and the run holds {host} up to about "
                f"{RUN_SPAN_S // 60} minutes: preview it again after the window"))
    return _gate("window", "No no-change window holds it", "pass", (
        f"none of the {W.counted(len(set_), 'no-change window')} set covers now or the run's next "
        f"{RUN_SPAN_S // 60} minutes"))


def judge(list_name: str, host: str, device: dict, reads: dict, *, holding: bool = False,
          address: str = "", address_why: str = "", now=None) -> dict:
    """The preview from *reads*: the file, the difference, the gates, the steps and the
    fingerprint; or a refusal (``{"ok": False, "error"}``) when there is no file to judge.
    *holding*: the apply judging under its own hold. *address*: Mercury's responder address
    (`server`), or "" with *address_why*. *now*: the clock the no-change window is judged at
    (the clock when None). Writes nothing."""
    from modules import redact
    from modules.inventory import management
    from modules.nsot import device_ops, intent_edit
    from modules.nsot.intent_match import first_boot, first_boot_words, intended_config
    from modules.nsot.render_artifact import _unsendable_lines, contains_mask, refusal_words

    repo = _repo(list_name)
    platform = device.get("platform") or ""
    running = reads.get("running") or ""
    if first_boot(repo, host):
        return _refused(host, first_boot_words(host))
    rendered = intended_config(repo, list_name, host, platform)
    text = in_device_forms(rendered.get("text"), device_forms(running))
    if not text:
        return _refused(host, f"{host} has no file to restore: {rendered.get('why')}")
    opened = intent_edit.open_doc(list_name, host)
    base = opened.get("base") or "" if opened.get("ok") else ""
    gates = []
    observe = management.hold_refusal(list_name, host, KIND)
    gates.append(_gate("management", "Mercury may change it", "fail" if observe else "pass",
                       observe.removeprefix("REFUSED: ").removesuffix(" Nothing was sent.")
                       if observe else "it is not marked observe-only in NetBox"))
    unsendable = _unsendable_lines(rendered.get("text") or "") \
        or _unsendable_lines(printed(text))
    unclosed = [redact.redact_text(b["lines"][0]) for b in _kept(running)["blocks"]
                if b.get("unclosed")]
    if contains_mask(printed(text)):
        gates.append(_gate("mask", "The file is whole", "fail",
                           refusal_words(printed(text), "restore intent")))
    elif unclosed:
        # C4478's review, HIGH: a banner the file keeps must end at its delimiter, or IOS reads
        # every line after it as banner text.
        gates.append(_gate("mask", "The file is whole", "fail", (
            f"{host}'s {unclosed[0]} never closes in its running configuration (no `^C` after "
            "it), so the file would carry a banner that swallows every line after it: it is "
            "never served")))
    elif unsendable:
        gates.append(_gate("mask", "The file is whole", "fail", (
            "the file holds what a device's CLI cannot take, so it is never served: "
            + "; ".join(unsendable[:3])
            + (f"; and {W.counted(len(unsendable) - 3, 'more line')}" if len(unsendable) > 3 else ""))))
    else:
        gates.append(_gate("mask", "The file is whole", "pass", (
            f"it renders from {host}'s committed intent"
            + (f" (document {base[:7]})" if base else "") + " by its template"
            + (f", led by the version line {host} prints" if text.startswith("version ") else "")
            + ", with no value masked or missing")))
    mgmt_ip = str(device.get("ip") or "")
    gates.append(_path_gate(host, text, running, mgmt_ip, str(device.get("username") or "")))
    gates.append(_accounts_gate(host, text, running))
    gates.append(_protected_gate(list_name, host, running, text, platform))
    gates.append(_transfer_gate(host, mgmt_ip, address, address_why, reads.get("ping") or "",
                                addresses(running, reads.get("brief") or "")))
    gates.append(_storage_gate(host, reads, len(text.encode("utf-8")), running))
    gates.append(_archive_gate(host, reads))
    gates.append(_window_gate(host, now))
    busy = "" if holding else device_ops.busy_text(list_name, host)
    gates.append(_gate("busy", "No other operation holds it", "fail" if busy else "at_apply",
                       busy or "checked again when the restore takes the device"))
    fs = file_system(reads.get("file_systems")) or "<fs>:"
    timed = archive_state(reads.get("archive")) == "on"
    transfer = transfer_of(fs, address, timed)
    key = fingerprint(text, running, base, transfer)
    intent_file, before_file = INTENT_FILE.format(key=key), BEFORE_FILE.format(key=key)
    difference = _difference(repo, list_name, host, running, platform, text)
    if difference["state"] not in ("match", "differs"):
        # What the replace would change cannot be said, so it is never offered (the slice 3
        # review's M1): a failing check, in the run's refusal too.
        gates.append(_gate("compare", "Compared with its intent", "fail", (
            f"what {host} runs could not be compared with its intent "
            f"({difference.get('why') or 'no reason given'}), so what the replace changes is "
            "not known")))
    # C4470: a device read as keeping no archive is offered one (Configure it…, Cancel) under
    # the refusal, by the one prerequisite table; an answer not read offers nothing.
    offer = {}
    if archive_state(reads.get("archive")) == "off":
        from modules.nsot import prerequisites
        offer = prerequisites.drawn(list_name, host, "archive")
    return {"ok": True, "host": host, "list": list_name, "platform": platform,
            "gates": gates, "failing": [g for g in gates if g["state"] == "fail"],
            "offer": offer,
            "at_intent": difference["state"] == "match", "difference": difference,
            "file": redact.redact_text(printed(text)), "file_name": f"{fs}{intent_file}",
            "timed": timed,
            "steps": steps(fs, intent_file, before_file, address, timed=timed),
            "fingerprint": key, "bound": _bound(text, running, base, transfer)}


def steps(fs: str, intent_file: str, before_file: str, address: str = "", *,
          timed: bool = False) -> list:
    """Every step in order, each device command exact as `apply` sends it (board E's "In
    order")."""
    return [
        "Hold the device; read its running configuration again and judge it again; if what "
        "this preview binds moved, or a check fails, stop with nothing sent.",
        f"copy running-config {fs}{before_file}: the rollback file, read back by dir.",
        f"copy tftp://{address or '<Mercury>'}/{intent_file} {fs}{intent_file}: the device "
        "fetches the file, served only to its own addresses while it is held; its size "
        "checked.",
        replace_line(fs, intent_file, timed) + (
            f": the device puts itself back after {TIMER_MINUTES} minutes unless confirmed."
            if timed else ": no timer puts it back; Mercury's rollback below does."),
        "Read it again on a new session, its host key compared, and compare it with its "
        "intent: at intent" + (" and `configure confirm` there" if timed else "")
        + ", or roll back.",
        f"To roll back: {replace_line(fs, before_file)}, then read back and say what it "
        "achieved.",
        "Record: the receipt, a new saved config, and both files removed from the device.",
    ]


# ── serving the file (slice 2's serving rule, the design's "Slice 2's serving rule") ─────────

#: The file name a device asks the responder for: the fingerprint the person confirmed.
SERVED_FILE = re.compile(r"mercury-intent-([0-9a-f]{16})\.cfg")
#: An interface's IPv4 address line (primary or secondary), under an `interface` header.
_IPV4_LINE = re.compile(r"^ ip address (\d{1,3}(?:\.\d{1,3}){3}) \d{1,3}(?:\.\d{1,3}){3}"
                        r"(?: secondary)?\s*$")


def hold_detail(key: str) -> str:
    """The hold's detail while the restore with fingerprint *key* holds the device: what the
    responder's gate compares (one home for the words)."""
    return f"fingerprint {key}"


def file_hash(text: str) -> str:
    """The whole SHA-256 of the file as served (the confirm's own hash is its first 16)."""
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def addresses(running: str, brief: str = "") -> list:
    """Every IPv4 address an interface holds in *running* (primary and secondary), and every
    one the device's live `show ip interface brief` names (*brief*: an `ip address dhcp`
    interface's lease is in no configuration, C4469's L1), sorted: the addresses the device
    may fetch the file from (measured 2026-12-06: the IOS-XE router reached the responder
    through a data interface, not its management one)."""
    out, interface = set(), False
    for raw in (brief or "").splitlines():
        # A row's second column: its address, or `unassigned` (and the header's `IP-Address`),
        # which no IPv4 address parses as.
        cols = raw.split()
        try:
            out.add(str(ipaddress.IPv4Address(cols[1])))
        except (IndexError, ValueError):
            continue
    for raw in (running or "").splitlines():
        if raw and not raw[0].isspace():
            interface = raw.startswith("interface ")
            continue
        m = _IPV4_LINE.match(raw.rstrip())
        if interface and m:
            out.add(str(ipaddress.IPv4Address(m.group(1))))
    return sorted(out, key=ipaddress.IPv4Address)


def _serving_dir() -> str:
    from modules import config
    return os.path.join(config.DATA_DIR, "restore-serving")


def _serving_path(list_name: str, host: str) -> str:
    from modules.nsot.device_ops import _list_key, _safe
    return os.path.join(_serving_dir(), f"{_list_key(list_name)}__{_safe(host)}.json")


def open_serving(list_name: str, host: str, key: str, sha256: str, peers: list,
                 forms=None) -> str:
    """Write the serving record the responder's gate reads (owner-only, atomic): the list, the
    device, the fingerprint *key*, the confirmed file's *sha256*, the *peers* it may be served
    to, and the device's *forms* the file carries (`device_forms`; its version line kept
    under ``version`` too, the record's shape before C4477). Holds no secret: a hash,
    addresses, a version, two fixed markers, access-list entries, and what the device holds
    and intent cannot (`_kept`: banner text, public certificate bodies, its licence line and
    serial). Returns its path."""
    from modules import config
    from modules.filestore import write_atomic

    path = _serving_path(list_name, host)
    config.secure_dir(os.path.dirname(path))
    write_atomic(path, json.dumps({"list": list_name, "device": host, "fingerprint": key,
                                   "sha256": sha256, "peers": sorted(peers),
                                   "version": str(as_forms(forms).get("version") or ""),
                                   "forms": as_forms(forms)}, sort_keys=True))
    return path


def close_serving(list_name: str, host: str) -> None:
    """Remove the serving record, if there is one: the file is served no more."""
    try:
        os.unlink(_serving_path(list_name, host))
    except FileNotFoundError:
        pass


def serving_records() -> list:
    """Every serving record, each a dict; one that cannot be read is ``{"_unread": why}``."""
    folder = _serving_dir()
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".json"))
    except FileNotFoundError:
        return []
    out = []
    for name in names:
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                got = json.load(fh)
            out.append(got if isinstance(got, dict) else {"_unread": f"{name} is not an object"})
        except (OSError, ValueError) as exc:
            out.append({"_unread": f"{name} could not be read: {exc}"})
    return out


def render_for_serving(list_name: str, host: str, forms=None) -> dict:
    """The file as served: ``{"text", "why"}``, rendered now by the one render
    (`intent_match.intended_config`), the platform the list's inventory gives the device, in
    the device's *forms* the record carries (`in_device_forms`). IN MEMORY ONLY: the responder hashes it, compares and sends it, never stores it."""
    from modules.nsot.intent_match import intended_config

    device = _device(list_name, host)
    if device is None:
        return {"text": None, "why": f"{host} is not in {list_name}'s inventory"}
    got = intended_config(_repo(list_name), list_name, host, device.get("platform") or "")
    return {"text": in_device_forms(got.get("text"), forms), "why": got.get("why") or ""}


# ── the replace's session: the probe's, moved here (one code path, the design's slice 2) ──────

#: The longest a replace's answer is waited for (the probe's measurement: 54.4 s for a timed
#: replace on the vIOS-L2 switch, so about 5.5 times it).
REPLACE_READ_S = 300
#: A `dir` answer's entry line, its last word the name; a listing at all; a copy that ended.
#: A replace IOS abandoned, its passes not converging (C4476); said with no `%`.
_REPLACE_ABORTED = re.compile(r"^\s*(Rollback aborted\b.*?)\s*$", re.M | re.I)
_DIR_ENTRY = re.compile(r"^\s*\d+\s+[-dlrwx]{4,}\s.*\s(\S+)\s*$", re.M)
_LISTING = re.compile(r"Directory of|bytes total", re.I)
_COPIED = re.compile(r"\bbytes copied\b", re.I)
#: The only names Mercury writes onto a device's file system: its own, never startup's.
MERCURY_FILE = re.compile(r"mercury-[a-z]+(?:-[a-z]+)*(?:-[0-9a-f]{16})?\.cfg")
#: A prompt the copy may meet that is never answered: Ctrl-C, and the step stops.
_UNEXPECTED = re.compile(r"\?\s*$|\[confirm\]|\[yes/no\]", re.I)
#: A copy's bound once its filename is answered, until the device's prompt returns: the copy's
#: read bound before C4473 kept; unmeasured until a run records the copy's own time (each
#: copy's *seconds*, kept with the run). How often the channel is read meanwhile.
COPY_READ_S = 60
COPY_POLL_S = 0.5


def dir_names(text: str):
    """The file names a ``dir`` answer lists, or None when the answer is no listing."""
    if not _LISTING.search(text or ""):
        return None
    return sorted(set(_DIR_ENTRY.findall(text)))


def _bounce():
    from modules.heal import bounce
    return bounce


def send_wait(session, conn, line: str, seconds: int = REPLACE_READ_S) -> tuple:
    """``(answer, lost, seconds taken)``: ONE line on *session*'s device, held, read until the
    device's prompt returns (a replace answers over seconds, with pauses a timed read would
    cut). Restore's run sends its replaces through it after `judge` (B asked by
    `_protected_gate`); the probe's replace and a Mercury file's delete use it too."""
    from modules.nsot import device_ops

    _bounce().assert_no_save([line])
    with device_ops.hold(session.network, session.host, session.operation, session.actor,
                         detail=session.detail, ip=session.device.get("ip", "")):
        t = session.clock()
        session._sent([line])
        try:
            prompt = re.escape(conn.find_prompt().strip())
            # C4466: on the switch's first run both timed replaces answered only a prompt
            # in 0.1 s, the untimed one its whole listing in 21.7 s: a prompt already in
            # the channel can end the read before the device answers. So the channel is
            # emptied first, and the read starts after the line's own echo.
            conn.clear_buffer()
            got = conn.send_command(line, expect_string=prompt, read_timeout=seconds,
                                    strip_prompt=False, strip_command=False,
                                    cmd_verify=True) or ""
            return got, "", round(session.clock() - t, 1)
        except Exception as exc:                      # noqa: BLE001 (recorded)
            return "", f"{type(exc).__name__}: {exc}", round(session.clock() - t, 1)


#: A copy's byte count, both forms a device prints: "[OK - 4512 bytes]", "4512 bytes copied".
_BYTES = re.compile(r"\[OK - (\d+) bytes\]|\b(\d+) bytes copied\b", re.I)
#: What a copy may come from: running, or Mercury's responder by IPv4 (C1245) and a Mercury
#: file's name.
_SOURCE = re.compile(r"running-config|tftp://\d{1,3}(?:\.\d{1,3}){3}/(\S+)")


def copied_bytes(text: str):
    """The byte count a copy printed last, or None."""
    found = [int(a or b) for a, b in _BYTES.findall(text or "")]
    return found[-1] if found else None


class ReplaceSession(_bounce().Session):
    """The bounce's session (its held send, its masked reads, its record) with a replace's own
    sends: a copy to a Mercury file (`copy_to`: running's, or the file from Mercury's
    responder), a file deleted (`delete_file`); a line read to its prompt is `send_wait`; a
    timed replace's timer waited out (`settle`). The replace probe's run and Restore intent's
    apply both use it."""

    def __init__(self, *args, sleep=None, timer_minutes: int = 0, **kw):
        super().__init__(*args, **kw)
        #: How the session waits (*sleep*, seconds), beside the bounce's *clock*.
        self.sleep = sleep or time.sleep
        #: The timer a timed replace sets on the device, in its minutes, and when the replace
        #: was sent (`clock`); None while no timer may be pending.
        self.timer_minutes, self.timer_t0 = timer_minutes, None

    def settle(self) -> dict:
        """After a timed replace: wait for the timer's end and the bounce's SETTLE_BOUND_S,
        then until no rollback is pending (asked every POLL_S, up to WATCH_PAST_S more), so a
        rollback still running is never read as the end. ``{}`` without a timed replace (no
        `timer_t0`); else ``{"waited_until", "pending", "at"}`` (*pending* None when no read
        answered, *why* then said), and the timer cleared."""
        bounce = _bounce()
        if self.timer_t0 is None:
            return {}
        until = self.timer_t0 + self.timer_minutes * 60 + bounce.SETTLE_BOUND_S
        self.sleep(max(0.0, until - self.clock()))
        deadline = self.clock() + bounce.WATCH_PAST_S
        got = {"waited_until": bounce.utc(self.clock()), "pending": None}
        while True:
            try:
                conn = self.open()
                try:
                    got["pending"] = bounce.rollback_pending(self.read(conn,
                                                                       bounce.ROLLBACK_READ))
                finally:
                    bounce._close(conn)
            except Exception as exc:                  # noqa: BLE001 (recorded)
                got["pending"], got["why"] = None, self.mask(f"{type(exc).__name__}: {exc}")
            if got["pending"] is False or self.clock() >= deadline:
                break
            self.sleep(bounce.POLL_S)
        got["at"] = bounce.utc(self.clock())
        self.timer_t0 = None
        return got

    def _sent(self, lines: list) -> None:
        bounce = _bounce()
        self.rec["sent"].append({"at": bounce.utc(self.clock()),
                                 "lines": [self.mask(x) for x in lines]})

    def errors(self, text: str) -> list:
        """The device's errors in *text*: every `device_errors` line, and a replace IOS gave up
        on, which it says without a `%` (C4476: "Rollback aborted after 5 passes", the switch's
        answer to a file whose passes did not converge, 2026-12-06)."""
        return ([self.mask(x) for x in _bounce().device_errors(text)]
                + [self.mask(m.group(1).strip()) for m in _REPLACE_ABORTED.finditer(text or "")])

    def copy_running(self, conn, fs: str, name: str) -> dict:
        """The running configuration copied to *fs* *name* (`copy_to`)."""
        return self.copy_to(conn, "running-config", fs, name)

    def copy_to(self, conn, source: str, fs: str, name: str) -> dict:
        """*source* (running, or a Mercury file on Mercury's responder) copied to *fs* *name*:
        send, read, decide (a ``Destination filename`` prompt is answered with the name it
        offers, nothing else; any other prompt, before or after, gets Ctrl-C), then the file
        read back by ``dir``. ``{"answer", "error", "bytes"}`` (*bytes* the count the copy
        printed, or None); only a Mercury file name (`MERCURY_FILE`), never startup, and a
        source of `_SOURCE`'s shape, each refused before anything is sent."""
        from modules.nsot import device_ops

        line = f"copy {source} {fs}{name}"
        src = _SOURCE.fullmatch(source or "")
        if not MERCURY_FILE.fullmatch(name or "") or "startup" in line or not src or (
                src.group(1) is not None and not MERCURY_FILE.fullmatch(src.group(1))):
            raise _bounce().SaveRefused(f"{line}: only a Mercury file is copied to, from "
                                        "running or Mercury's responder")
        seconds = None
        with device_ops.hold(self.network, self.host, self.operation, self.actor,
                             detail=self.detail, ip=self.device.get("ip", "")):
            try:
                prompt = re.escape(conn.find_prompt().strip())
                self._sent([line])
                got = conn.send_command_timing(line, strip_prompt=False, strip_command=False,
                                               read_timeout=60, last_read=2.0,
                                               cmd_verify=False) or ""
                if re.search(r"Destination filename \[" + re.escape(name) + r"\]\?\s*$", got):
                    self._sent(["(Enter)"])
                    # C4473: the switch writes its flash in silence after the filename's
                    # answer (the replace probe's records and Restore's first live run,
                    # 2026-12-06: nothing within a 2 s quiet read), so the answer is read until
                    # the device's prompt returns, or a prompt never answered, within the
                    # copy's bound, everything it printed kept.
                    more, seconds, done = self._read_to_prompt(conn, prompt)
                    got += more
                    if not done:
                        # Past the bound: Ctrl-C, nothing more typed. Ctrl-C may not stop a
                        # copy already writing, so the file is said to be left (`running`),
                        # never deleted while it may still be written (the review's M1).
                        self._ctrl_c(conn)
                        return {"answer": self.mask(got), "seconds": seconds, "running": True,
                                "bytes": None, "error": (
                                    f"no answer within {COPY_READ_S} s after the filename's "
                                    "answer: the copy may still be running")}
                    if _UNEXPECTED.search(more):
                        self._ctrl_c(conn)
                        return {"answer": self.mask(got), "error": "an unexpected prompt "
                            "after the filename's answer", "bytes": None}
                    if not _COPIED.search(more) and not self.errors(more):
                        # The review's L3: neither a copy done nor a refusal, so the copy may
                        # still be running; nothing more is typed into it (send, read, decide).
                        self._ctrl_c(conn)
                        return {"answer": self.mask(got), "error": "no decisive answer after "
                                "the filename's answer (neither bytes copied nor a refusal)",
                                "bytes": None}
                elif _UNEXPECTED.search(got):
                    # A prompt not asked for is never answered: Ctrl-C, and the run stops.
                    self._ctrl_c(conn)
                    return {"answer": self.mask(got), "error": "an unexpected prompt",
                            "bytes": None}
                elif not _COPIED.search(got):
                    # Neither the filename's prompt nor a copy done: nothing more is typed into
                    # a session that may still be asking (send, read, decide).
                    self._ctrl_c(conn)
                    return {"answer": self.mask(got), "error": "no decisive answer to the copy "
                            "(neither its filename prompt nor bytes copied)", "bytes": None}
            except Exception as exc:                  # noqa: BLE001
                return {"answer": "", "error": self.mask(f"{type(exc).__name__}: {exc}"),
                        "bytes": None}
        errors = self.errors(got)
        try:
            names = dir_names(self.read(conn, f"dir {fs}"))
        except Exception as exc:                      # noqa: BLE001 (said, never raised: M1)
            return {"answer": self.mask(got), "bytes": copied_bytes(got), "error": "; ".join(
                errors + [self.mask(f"the dir read after the copy failed: "
                                    f"{type(exc).__name__}: {exc}")])}
        if not errors and (names is None or name not in names):
            errors = [f"{name} is not on {fs} after the copy (" + (
                "the dir read was no listing" if names is None else "dir lists it not") + ")"]
        return {"answer": self.mask(got), "error": "; ".join(errors),
                "bytes": copied_bytes(got), **({"seconds": seconds} if seconds is not None
                                               else {})}

    def _read_to_prompt(self, conn, prompt: str) -> tuple:
        """The filename's answer sent (Enter), then the channel read until the device's prompt
        returns or a prompt never answered, within `COPY_READ_S`: ``(text, seconds, done)``,
        *text* all it printed, a read that hit the bound included (the review's M1)."""
        ends = re.compile(rf"{prompt}\s*$|{_UNEXPECTED.pattern}", re.I)
        start = self.clock()
        conn.write_channel("\n")
        text = ""
        while True:
            text += conn.read_channel() or ""
            seconds = round(self.clock() - start, 1)
            if ends.search(text):
                return text, seconds, True
            if seconds >= COPY_READ_S:
                return text, seconds, False
            self.sleep(COPY_POLL_S)

    def _ctrl_c(self, conn) -> None:
        """Ctrl-C into a copy that asked or answered what is never answered, recorded."""
        self._sent(["(Ctrl-C)"])
        conn.write_channel("\x03")

    def delete_file(self, conn, fs: str, name: str) -> dict:
        """``delete /force`` of a Mercury file, then ``dir``: ``{"sent", "answer", "lost",
        "gone", "names_after"}``, *gone* None when the read was no listing."""
        if not MERCURY_FILE.fullmatch(name or ""):
            raise _bounce().SaveRefused(f"delete {fs}{name}: only a Mercury file is deleted")
        line = f"delete /force {fs}{name}"
        answer, lost, _s = send_wait(self, conn, line, 60)
        try:
            names = dir_names(self.read(conn, f"dir {fs}"))
        except Exception as exc:                      # noqa: BLE001 (said, never raised: M1)
            names = None
            lost = lost or f"the dir read after the delete failed: {type(exc).__name__}: {exc}"
        return {"sent": line, "answer": self.mask(answer), "lost": self.mask(lost),
                "gone": None if names is None else name not in names, "names_after": names}


def plan(list_name: str, host: str) -> dict:
    """The preview: read the device, judge. Sends nothing that changes the device."""
    device = _device(list_name, host)
    if device is None:
        return _refused(host, f"{host} is not in {list_name}'s inventory")
    address, why = server()
    try:
        reads = read_device(device, address)
    except Exception as exc:                          # noqa: BLE001 (said on the card)
        return _refused(host, f"{host} could not be read: {type(exc).__name__}: {exc}")
    return judge(list_name, host, device, reads, address=address, address_why=why)


# ── the run (slice 2): the device write ────────────────────────────────────────────────────

#: A timed replace's timer, in the whole minutes the device counts: about 2.5 times the replace
#: and the new session's read after it (the router's timed replace took 54.4 s, C4466, and a
#: session opened and running read about 20 s more: 75 s, so 187 s), rounded up.
TIMER_MINUTES = 4

#: The run's results, each a state a person acts on (the receipt's outcome beside it).
RESULTS = {
    "restored": "at intent, verified on a new session",
    "not restored": "stopped before the replace, or the replace refused by the device: "
                    "nothing in its configuration changed",
    "rolled back": "not at intent after the replace, and put back as it was",
    "NOT rolled back": "not at intent after the replace, and NOT put back as it was",
    "unverified": "replaced, and no session opened after it to verify",
}


def replace_line(fs: str, name: str, timed: bool = False) -> str:
    """The replace onto a Mercury file, timed by `TIMER_MINUTES` where the device keeps an
    archive; ValueError for any other name."""
    if not MERCURY_FILE.fullmatch(name or ""):
        raise ValueError(f"{name!r} is not a Mercury file: only one is replaced onto")
    return f"configure replace {fs}{name} list force" + (
        f" time {TIMER_MINUTES}" if timed else "")


#: How long before a timed replace's timer ends a confirm is still sent: the confirm and the
#: read after it, about 20 s as a new session's read was measured (C4466), 2.5 times that and
#: rounded up. Past it the device's own timer is left to put it back (the review's M5).
CONFIRM_MARGIN_S = 60


def _verify(sess, list_name: str, host: str, platform: str, timed: bool,
            deadline: float = None) -> dict:
    """On a NEW session (its host key compared, as every session's is before a credential
    goes): the running configuration read and compared with intent (`intent_match`, the
    deploy plan's comparison); at intent and timed, ``configure confirm`` there only before
    *deadline* (the timer's end less `CONFIRM_MARGIN_S`), then the timer read gone and the
    configuration read again, still at intent. ``{"opened", "state", "why", "running",
    "confirmed"}``."""
    from modules import config_read
    from modules.heal.bounce import ROLLBACK_READ, _close, rollback_pending
    from modules.nsot.intent_match import intent_match, words

    out = {"opened": False, "state": "", "why": "", "running": "", "confirmed": None}
    try:
        conn = sess.open()
    except Exception as exc:                          # noqa: BLE001 (the result says it)
        out["why"] = sess.mask(f"no session opened: {type(exc).__name__}: {exc}")
        return out
    out["opened"] = True
    try:
        out["running"] = config_read.read(conn, host)
        got = intent_match(_repo(list_name), list_name, host, out["running"], platform)
        out.update(state=got["state"], why=sess.mask(
            words(got) if got["state"] == "match"
            else f"not at intent after the replace ({words(got)} against intent)"))
        if got["state"] == "match" and timed and deadline is not None \
                and sess.clock() > deadline:
            out["confirmed"] = False
            out["why"] = (f"at intent, but too near the timer's end to confirm (within "
                          f"{CONFIRM_MARGIN_S} s of its {TIMER_MINUTES} minutes): the device's "
                          "own timer is left to put it back")
        elif got["state"] == "match" and timed:
            answer, lost = sess.send(conn, ["configure confirm"])
            pending = rollback_pending(sess.read(conn, ROLLBACK_READ))
            # Read again after the confirm: a rollback that began before it lands silently.
            out["running"] = config_read.read(conn, host)
            again = intent_match(_repo(list_name), list_name, host, out["running"], platform)
            out["confirmed"] = (not lost and not pending and not sess.errors(answer)
                                and again["state"] == "match")
            if not out["confirmed"]:
                out["state"] = again["state"]
                out["why"] = sess.mask("`configure confirm` did not keep it at intent: " + (
                    lost or "; ".join(sess.errors(answer))
                    or ("a rollback is still pending" if pending
                        else f"the read after it is {again['state']}")))
    except Exception as exc:                          # noqa: BLE001 (the result says it)
        out.update(state=out["state"] or "unknown",
                   why=sess.mask(f"the read after the replace failed: "
                                 f"{type(exc).__name__}: {exc}"))
    finally:
        _close(conn)
    return out


def _after_the_timer(sess, host: str, before: str, out: dict) -> dict:
    """C4469's L2: a timed replace whose timer may still be pending is waited out, held
    (`ReplaceSession.settle`), then the device read ONCE on a new session against the
    configuration before, and what the timer did recorded into *out*: a run said NOT rolled
    back that the timer put back becomes ``rolled back``; one said rolled back that is not the
    configuration before after the timer becomes ``NOT rolled back``. ``{"settle", "state",
    "detail"}``, *state* ``before`` (equal to it), ``moved`` (not), or ``unread``."""
    from modules import config_read
    from modules.heal.bounce import _close
    from modules.nsot import roundtrip

    sess.step("wait out the device's timer")
    got = {"settle": sess.settle(), "state": "unread", "detail": ""}
    try:
        conn = sess.open()
        try:
            now = config_read.read(conn, host)
        finally:
            _close(conn)
    except Exception as exc:                          # noqa: BLE001 (the result says it)
        got["detail"] = sess.mask(f"after the timer's end {host} could not be read: "
                                  f"{type(exc).__name__}: {exc}")
        out["words"] = "; ".join(x for x in (out["words"], got["detail"]) if x)
        return got
    eq = roundtrip.configs_equivalent(before, now)
    rb = out["rollback"]
    pending = got["settle"].get("pending")
    if pending is not False:
        # The review of L2's L3: a wait that never read the timer gone says so, never silent.
        out["words"] = "; ".join(x for x in (out["words"], sess.mask(
            f"a rollback still pending on {host} at {got['settle'].get('at')}, after the "
            "watch past its timer's end" if pending else
            f"whether a rollback is still pending on {host} is not known: "
            + (got["settle"].get("why") or "no read answered"))) if x)
    if eq["equal"]:
        got.update(state="before", detail="equal to the configuration before, read on a new "
                   "session after the timer's end")
        if out["result"] == "NOT rolled back" and pending is False:
            out["result"] = "rolled back"
            rb.update(performed=True, state="restored", detail="; ".join(
                x for x in (rb["detail"], "put back by the device's own timer: "
                            + got["detail"]) if x))
            out["words"] += f"; the device's own timer put {host} back: {got['detail']}"
    else:
        got.update(state="moved", detail=sess.mask(
            f"after the timer's end {W.counted(len(eq['only_left']), 'line')} of the configuration "
            f"before missing, {len(eq['only_right'])} added"))
        if out["result"] == "rolled back" or (out["result"] == "not restored"
                                              and out.get("sent")):
            # C4474's review, L2: a refusal whose pending timer moved it is never "not
            # restored", which says nothing changed.
            out["result"] = "NOT rolled back"
            rb.update(state="partial", detail="; ".join(x for x in (rb["detail"],
                                                                    got["detail"]) if x))
        out["words"] = "; ".join(x for x in (out["words"], got["detail"]) if x)
    return got


def _tidy(sess, fs: str, names: list) -> list:
    """Each Mercury file the run wrote, deleted on a session of its own; what each achieved."""
    from modules.heal.bounce import _close

    if not names:
        return []
    try:
        conn = sess.open()
    except Exception as exc:                          # noqa: BLE001 (said in the record)
        return [{"file": n, "gone": None, "why": sess.mask(f"no session opened: {exc}")}
                for n in names]
    out = []
    try:
        for n in names:
            try:
                got = sess.delete_file(conn, fs, n)
                out.append({"file": n, "gone": got["gone"], "lost": got["lost"]})
            except Exception as exc:                  # noqa: BLE001 (said, never raised: M1)
                out.append({"file": n, "gone": None,
                            "why": sess.mask(f"{type(exc).__name__}: {exc}")})
    finally:
        _close(conn)
    return out


def _record(list_name: str, host: str, device: dict, actor: str, out: dict,
            actor_kind: str = "person", reason: str = "") -> None:
    """The receipt (`receipts.rows_for`, one row) and, at intent, the new saved config
    (`save_golden`, one commit); each one's answer into *out*, a failure said, never raised."""
    from modules.nsot import receipts
    from modules.nsot.repo import GoldenItem, save_golden

    golden = {}
    if out["result"] == "restored":
        try:
            saved = save_golden(list_name, [GoldenItem(
                host, out["verify"]["running"], str(device.get("ip") or ""),
                netbox_id=device.get("_netbox_id"), device_uid=device.get("device_uid", ""))],
                source="restore_intent", actor=actor, allow_new=False,
                message=f"restore intent: {host} replaced by its intent "
                        f"({out['fingerprint']})")
            out["golden"] = {"ok": bool(saved.get("ok")), "commit": saved.get("commit", ""),
                             "error": saved.get("error", "")}
            if saved.get("ok") and saved.get("commit"):
                golden = {"devices": [host], "commit": saved["commit"]}
        except Exception as exc:                      # noqa: BLE001 (said in the result)
            out["golden"] = {"ok": False, "commit": "", "error": f"{type(exc).__name__}: {exc}"}
    rb = out["rollback"]
    # A receipt's stage is where a run STOPPED (receipts, `command_plan_run`): a restored run
    # stopped nowhere, so it records none; and its verify says whether it passed, `ok`, as
    # every receipt's checks do (`receipts._checks`, read by `preview_confirm.result_level`).
    # C4484: a switch's restored run recorded "verify" and no `ok`, and Needs attention drew it
    # CRITICAL, "done, and its verify did not pass ... stopped at verify".
    from modules.redact import redact_text
    restored = out["result"] == "restored"
    verify_why = redact_text(str(out["verify"].get("why") or ""))
    result = {"device": host, "outcome": "deployed" if restored else "failed",
              "started_at": out.get("started_at") or "",
              "stage": "" if restored else out["stage"],
              "reason": out["words"], "commands": out["program"],
              "program_hash": out["fingerprint"],
              "verify": {"state": out["verify"]["state"], "ok": restored,
                         "issues": [] if restored or not verify_why else [verify_why]},
              "rolled_back": rb["performed"],
              "rollback_outcome": {"state": rb["state"], "detail": rb["detail"]},
              "rollback_commands": rb["commands"],
              # The person's stated reason, with the line it is for (the receipt's place for
              # testimony, masked like the program, C140).
              **({"authorised": [{"line": out["program"][0], "reason": reason}]}
                 if reason else {})}
    try:
        rows = receipts.rows_for({"results": [result], "golden": golden}, list_name=list_name,
                                 action=KIND, actor=actor, actor_kind=actor_kind,
                                 command_hashes={host: out["fingerprint"]})
        got = receipts.write(list_name, rows)
        out["receipt"] = {"id": rows[0]["id"] if rows else "", "written": bool(got.get("ok")),
                          "error": str(got.get("error") or "")}
    except Exception as exc:                          # noqa: BLE001 (said in the result)
        out["receipt"] = {"id": "", "written": False, "error": f"{type(exc).__name__}: {exc}"}


def apply(list_name: str, host: str, confirmed: str, actor: str, *, opener=None,
          clock=None, sleep=None, actor_kind: str = "person", reason: str = "") -> dict:
    """Restore intent's run: ONE decision, confirmed by *confirmed* (`judge`'s fingerprint) as
    *actor* (the receipt's *actor_kind*: ``person`` by default, ``service`` from the lab's
    harness, scripts/nmas-restore-run). Held for the whole run (`hold_detail`, so the responder serves only this file):
    read again and judged again (B asked by `_protected_gate`), refused unless the fingerprint
    is the confirmed one and nothing fails (a device without an archive fails: no timer puts
    it back); the rollback file (running copied to the device's file system); the file fetched
    from Mercury's responder, served only through its gate while this run holds the device,
    its size checked; the replace, on the device's own timer; verify on a new session
    (`_verify`: confirmed only before the timer's end), or rolled back by replacing the
    rollback file and read back, the timer confirmed only once it reads back equal; a timer
    not read gone after a confirm waited out under the hold and what it did read once
    (`_after_the_timer`, *timer*); recorded
    (`_record`); the files deleted (`_tidy`), the rollback file KEPT when the device is not
    back where it was. A stop after the first write is recorded, never called nothing sent. A
    refusal before anything is sent is ``{"ok": False, "error"}``; a run is ``{"ok", "result",
    "words", ...}``, *result* one of `RESULTS`, holding no configuration text."""
    from modules import config_read, redact
    from modules.nsot import normalize, roundtrip
    from modules.heal.bounce import ROLLBACK_READ, _close, rollback_pending
    from modules.nsot import device_ops

    device = _device(list_name, host)
    if device is None:
        return _refused(host, f"{host} is not in {list_name}'s inventory")
    address, address_why = server()
    try:
        with device_ops.hold(list_name, host, KIND, actor, detail=hold_detail(confirmed),
                             ip=str(device.get("ip") or "")):
            try:
                reads = read_device(device, address)
            except Exception as exc:                  # noqa: BLE001 (refused, nothing sent)
                return _refused(host, f"{host} could not be read again: "
                                      f"{type(exc).__name__}: {exc}")
            j = judge(list_name, host, device, reads, holding=True, address=address,
                      address_why=address_why, now=(clock or time.time)())
            if not j.get("ok"):
                return j
            if j["fingerprint"] != confirmed:
                return _refused(host, (
                    f"what was confirmed (fingerprint {confirmed}) is not what is there now "
                    f"({j['fingerprint']}): the file, {host}'s running configuration or its "
                    "intent moved since the preview. Preview it again"))
            if j["failing"]:
                return _refused(host, "; ".join(f"{g['name']}: {g['detail']}"
                                                for g in j["failing"]))
            text = render_for_serving(list_name, host,
                                      device_forms(reads["running"])).get("text") or ""
            if _h(text)[:12] != j["bound"]["file"]:
                return _refused(host, (f"the file rendered now ({_h(text)[:12]}) is not the "
                                       f"one judged ({j['bound']['file']})"))
            from modules.nsot import receipts
            fs, timed, running = file_system(reads["file_systems"]), j["timed"], reads["running"]
            intent_file = INTENT_FILE.format(key=confirmed)
            before_file = BEFORE_FILE.format(key=confirmed)
            sess = ReplaceSession(list_name, device, "", actor, redact.known_secret_values(),
                                  operation=KIND, detail=hold_detail(confirmed),
                                  label="Restore intent", opener=opener, clock=clock,
                                  sleep=sleep, timer_minutes=TIMER_MINUTES)
            out = {"ok": False, "host": host, "list": list_name, "fingerprint": confirmed,
                   "started_at": receipts.started(),
                   "result": "not restored", "words": "", "stage": "", "sent": False,
                   "timed": timed, "program": [replace_line(fs, intent_file, timed)],
                   "fetch": {}, "replace": {}, "verify": {"state": "", "running": ""},
                   "rollback": {"performed": False, "state": "", "detail": "",
                                "commands": []},
                   "files": [], "receipt": {}, "golden": {}, "steps": sess.rec["steps"]}
            written = []
            try:
                conn = sess.open()
            except Exception as exc:                  # noqa: BLE001 (refused, nothing sent)
                return _refused(host, f"no session opened: {type(exc).__name__}: {exc}")
            try:
                try:
                    _send_file(sess, conn, out, list_name, host, fs, address, text,
                               before_file, intent_file, running, written,
                               brief=reads.get("brief") or "")
                    if out["stage"] == "replace":
                        out["sent"] = True
                        t0 = sess.clock()
                        if timed:
                            # From here the device's own timer may be pending: the hold ends
                            # only once it is confirmed gone or waited out (L2).
                            sess.timer_t0 = t0
                        answer, lost, took = send_wait(sess, conn, out["program"][0])
                        if timed:
                            # The review of L2's M2: the device may count its minutes from
                            # the replace's end, so the wait is measured from there.
                            sess.timer_t0 = sess.clock()
                        out["replace"] = {"answer": sess.mask(answer)[-4000:],
                                          "lost": sess.mask(lost), "seconds": took,
                                          "errors": sess.errors(answer)}
                        if out["replace"]["errors"] and not lost:
                            # C4474: a replace the device answered with an error is read on
                            # its own session, as the probe reads one. As it was, line for
                            # line in order (its review's L1: equivalent is not unchanged),
                            # it refused the replace: nothing replaced, nothing rolled back,
                            # a pending timer waited out (its L2). Moved, or the read failed
                            # (its H1), the replace is verified as any other (its M1: a `%`
                            # line is not always a refusal) and rolled back if not at intent.
                            try:
                                now = config_read.read(conn, host)
                                pending = rollback_pending(sess.read(conn, ROLLBACK_READ))
                                same = (roundtrip.configs_equivalent(running, now)["equal"]
                                        and normalize.strip_for_diff(running)
                                        == normalize.strip_for_diff(now))
                                out["replace"]["after"] = {"equal": same, "pending": pending}
                            except Exception as exc:  # noqa: BLE001 (verified, then said)
                                out["replace"]["after"] = {
                                    "equal": False, "pending": None, "why": sess.mask(
                                        f"the read after it failed: {type(exc).__name__}: "
                                        f"{exc}")}
                            after = out["replace"]["after"]
                            if after["equal"] and after["pending"] is False:
                                sess.timer_t0 = None
                finally:
                    _close(conn)
                errors = "; ".join(out["replace"].get("errors") or [])
                after = out["replace"].get("after") or {}
                if out["sent"] and after.get("equal"):
                    out["result"] = "not restored"
                    out["words"] = (f"{host} refused the replace ({errors}): read on the same "
                                    "session it is as it was, line for line, so nothing was "
                                    "replaced and nothing was rolled back" + (
                                        "; its rollback timer is pending, so it is waited out "
                                        "under the hold, sending nothing"
                                        if after.get("pending") else ""))
                elif out["sent"]:
                    out["stage"] = "verify"
                    sess.step("verify on a new session")
                    v = _verify(sess, list_name, host, j["platform"], timed,
                                deadline=t0 + TIMER_MINUTES * 60 - CONFIRM_MARGIN_S)
                    if errors:
                        # The device's own words stay with the result, whatever it is.
                        v["why"] = "; ".join(x for x in (
                            f"{host} answered the replace with {errors}"
                            + (f" ({after['why']})" if after.get("why") else ""),
                            v.get("why")) if x)
                    out["verify"] = v
                    if v["confirmed"]:
                        sess.timer_t0 = None
                    if v["state"] == "match" and (not timed or v["confirmed"]):
                        out["result"], out["ok"] = "restored", True
                        out["words"] = f"{host} is at intent, verified on a new session" + (
                            ", the timer confirmed" if timed else "") + (
                            f"; the replace printed {errors}" if errors else "")
                    elif not v["opened"] and not timed:
                        out["result"] = "unverified"
                        out["words"] = (f"replaced, and {v['why']}: whether {host} is at "
                                        "intent, or reachable, is not known")
                    else:
                        out["stage"] = "rollback"
                        sess.step("roll back")
                        rb = out["rollback"]
                        rb["performed"] = True
                        rb["commands"] = [replace_line(fs, before_file)]
                        why = v["why"] or f"the read after the replace is {v['state']}"
                        try:
                            conn = sess.open()
                        except Exception as exc:      # noqa: BLE001 (the result says it)
                            rb.update(state="not run", detail=sess.mask(
                                f"no session opened to roll back: {type(exc).__name__}: "
                                f"{exc}" + (f"; the device's own timer puts it back "
                                            f"{W.counted(TIMER_MINUTES, 'minute')} after the replace"
                                            if timed else "")))
                        else:
                            try:
                                answer, lost, _s = send_wait(sess, conn, rb["commands"][0])
                                now = config_read.read(conn, host)
                                eq = roundtrip.configs_equivalent(running, now)
                                pending = rollback_pending(sess.read(conn, ROLLBACK_READ))
                                # The review's H1: a pending timer is confirmed only once the
                                # device reads back as it was; otherwise the device's own
                                # timer is left to put it back.
                                if eq["equal"] and pending:
                                    sent_at = sess.clock()
                                    c_answer, c_lost = sess.send(conn, ["configure confirm"])
                                    # The review of L2's M1: the timer is read gone only by a
                                    # confirm sent before the timer's end less its margin,
                                    # answered with no error and nothing lost; otherwise the
                                    # device's own revert may be running, and it is waited out.
                                    if (sent_at <= t0 + TIMER_MINUTES * 60 - CONFIRM_MARGIN_S
                                            and not c_lost and not sess.errors(c_answer)
                                            and not rollback_pending(
                                                sess.read(conn, ROLLBACK_READ))):
                                        sess.timer_t0 = None
                                rb.update(state="restored" if eq["equal"] else "partial",
                                          detail=("equal to the configuration before"
                                                  if eq["equal"] else sess.mask(
                                                      f"{W.counted(len(eq['only_left']), 'line')} of the "
                                                      "configuration before missing, "
                                                      f"{len(eq['only_right'])} added"))
                                          + (f"; {sess.mask(lost)}" if lost else "")
                                          + ("; the device's own timer is still pending "
                                             "and is left to put it back"
                                             if pending and not eq["equal"] else ""))
                            except Exception as exc:  # noqa: BLE001 (the result says it)
                                rb.update(state="unknown", detail=sess.mask(
                                    f"the rollback's read failed: {type(exc).__name__}: "
                                    f"{exc}"))
                            finally:
                                _close(conn)
                        done = rb["state"] == "restored"
                        out["result"] = "rolled back" if done else "NOT rolled back"
                        out["words"] = f"{why}; rolled back: {rb['detail']}"
            except Exception as exc:                  # noqa: BLE001 (recorded, never raised)
                # A stop after a write (the review's M1, M2): said and recorded.
                out["ok"] = False
                if out["sent"] and out["result"] not in ("rolled back",):
                    out["result"] = "NOT rolled back"
                out["words"] = "; ".join(x for x in (out["words"], sess.mask(
                    f"stopped at the {out['stage'] or 'start'}: {type(exc).__name__}: {exc}"))
                    if x)
            finally:
                # L2: a timer that may still be pending is waited out under the hold, and
                # what it did read once and recorded, before anything is tidied or recorded.
                if sess.timer_t0 is not None:
                    try:
                        out["timer"] = _after_the_timer(sess, host, running, out)
                    except Exception as exc:          # noqa: BLE001 (said, never raised)
                        out["timer"] = {"state": "unread", "detail": sess.mask(
                            f"the wait for the timer failed: {type(exc).__name__}: {exc}")}
                        out["words"] = "; ".join(x for x in (out["words"],
                                                             out["timer"]["detail"]) if x)
                # The review's H2: the rollback file is the only copy of the configuration
                # before; it stays on the device while the device is not back where it was.
                keep = out["result"] in ("NOT rolled back", "unverified")
                out["files"] = _tidy(sess, fs, [n for n in written
                                                if not (keep and n == before_file)])
                if keep and before_file in written:
                    out["kept"] = f"{fs}{before_file}"
                    out["words"] += (f"; the configuration before is kept on {host} as "
                                     f"{fs}{before_file}")
                for name in out.get("left", []):
                    out["words"] += (f"; {fs}{name} is left on {host}: its copy may still have "
                                     "been running, so it was not deleted")
                _record(list_name, host, device, actor, out, actor_kind, reason)
                # The review's H4: the configuration read is the golden's, never the answer's.
                out["verify"].pop("running", None)
            return out
    except device_ops.DeviceBusy as exc:
        return _refused(host, f"{host} could not be held: {exc}")
    except device_ops.HoldsUnreadable as exc:
        return _refused(host, f"{host}'s hold could not be read: {exc}")


def _left_if_running(out: dict, got: dict, name: str, written: list) -> None:
    """A copy past its bound may still be writing *name* (Ctrl-C need not stop it): the file is
    taken off the run's list to tidy and said to be left on the device (the review's M1)."""
    if got.get("running") and name in written:
        written.remove(name)
        out.setdefault("left", []).append(name)


def _send_file(sess, conn, out: dict, list_name: str, host: str, fs: str, address: str,
               text: str, before_file: str, intent_file: str, running: str,
               written: list, brief: str = "") -> None:
    """The run's sends before the replace: the rollback file, then the fetch through the
    responder's gate (the serving record open only for the copy). Leaves ``out["stage"]`` at
    ``replace`` when both landed whole, with ``out["words"]`` naming why not otherwise."""
    out["stage"] = "rollback file"
    sess.step("the rollback file")
    written.append(before_file)
    got = sess.copy_running(conn, fs, before_file)
    # C4473: each copy's answer (masked by `copy_to`) is kept with the run, so a copy that
    # failed says what the device printed.
    out["copies"] = [{"file": before_file, **got}]
    _left_if_running(out, got, before_file, written)
    if got["error"]:
        out["words"] = f"the rollback file was not written ({got['error']}): nothing was replaced"
        return
    out["stage"] = "fetch"
    sess.step("the fetch")
    written.append(intent_file)
    open_serving(list_name, host, out["fingerprint"], file_hash(text), addresses(running, brief),
                 device_forms(running))
    try:
        got = sess.copy_to(conn, f"tftp://{address}/{intent_file}", fs, intent_file)
    finally:
        close_serving(list_name, host)
    out["copies"].append({"file": intent_file, **got})
    _left_if_running(out, got, intent_file, written)
    size = len(text.encode("utf-8"))
    out["fetch"] = {"bytes": got["bytes"], "size": size, "error": got["error"]}
    if got["error"] or got["bytes"] != size:
        out["words"] = ("the file was not fetched whole (" + (
            got["error"] or f"the copy printed {got['bytes']} bytes, the file is {size}")
            + "): nothing was replaced")
        return
    out["stage"] = "replace"
    sess.step("the replace")


# ── the screen's jobs (slice 3): the preview's read and the run, each a job ─────────────────

#: What Restore's jobs announce: their own card, and what the run moves (a new saved config,
#: what the device runs).
ANNOUNCE_KEYS = ("restore_intent", "goldens", "remote", "device_state", "drift",
                 "rolled_back")
ANNOUNCER = "restore_intent"
#: The run's steps, for the one stepper (`device_actions.stepper`): (key, words, waits,
#: names). Each is noted as it BEGINS (`ReplaceSession.step`, the session's label first).
STEPPER = (
    ("file", "Rollback file",
     "the running configuration copied to the device's own file system, read back by dir",
     ("Restore intent: the rollback file",)),
    ("fetch", "Fetch the file",
     "the device fetches the file from Mercury's responder, served only while it is held, "
     "its size checked", ("Restore intent: the fetch",)),
    ("replace", "Replace",
     "configure replace onto the file, on the device's own timer where it keeps an archive",
     ("Restore intent: the replace",)),
    ("verify", "Verify",
     "a new session, its host key compared, and what it runs compared with its intent; "
     "confirmed there, or rolled back", ("Restore intent: verify on a new session",)),
)
#: Names noted that belong to a step already declared: the rollback and the timer's wait are
#: the verify's own outcome.
DETOURS = {"Restore intent: roll back": "verify",
           "Restore intent: wait out the device's timer": "verify"}
#: The run's stages, its steps under each (`run_stepper.stages`, C3163): the rollback file and
#: the fetch before anything is replaced, the replace, the verify (confirmed or rolled back).
STAGES = (("preparing", "Preparing", ("file", "fetch")),
          ("replacing", "Replacing", ("replace",)),
          ("verifying", "Verifying", ("verify",)))


def preview_start(list_name: str, host: str, actor: str) -> str:
    """The preview as a job (it reads the device); its card redraws on `restore_intent`."""
    from modules.nsot import capture_job
    from modules.outbound import mask_payload

    return capture_job.start(list_name, f"reading {host} for Restore intent", actor,
                             lambda _j: mask_payload(plan(list_name, host)),
                             kind="restore intent preview", announce_keys=ANNOUNCE_KEYS,
                             announcer=ANNOUNCER)


def confirm_and_start(list_name: str, host: str, fingerprint: str, reason: str, *,
                      actor: str, ident=None) -> dict:
    """THE confirm: a reason in the shape of one, then the run (`apply`) as a job, as the
    verified person. ``{"job"}`` or ``{"error", "status"}``. The run reads the device again
    and refuses a fingerprint that moved; nothing is judged here from what the browser sent."""
    from modules import identity
    from modules.nsot import capture_job
    from modules.nsot.authorisation import reason_problem
    from modules.outbound import mask_payload

    reason = " ".join((reason or "").split())
    problem = reason_problem({"reason": reason, "line": f"restoring {host} to its intent"})
    if problem:
        return {"status": 400, "error": f"Not restored: {problem}. Nothing was sent."}
    if not fingerprint:
        return {"status": 400, "error": "Not restored: the confirm carried no preview to be "
                                        "bound to. Nothing was sent."}

    def work(_job_id):
        with identity.carried(ident):
            return mask_payload(apply(list_name, host, fingerprint, actor, reason=reason))

    job = capture_job.start(list_name, f"restoring {host} to its intent", actor, work,
                            kind=KIND, announce_keys=ANNOUNCE_KEYS, announcer=ANNOUNCER,
                            device=host, card="restore_intent")
    log.info("restore intent: %s/%s started by %s as job %s", list_name, host, actor, job)
    return {"job": job}
