"""Measure a device's own `show` grammar: its help tree, read-only (C4382; the operator's decision
of 2026-11-29, docs/handoff/OPERATOR.md "ai-read-forms"). Its command line is
`scripts/nmas-cli-grammar-probe`; what it writes is a grammar file (`modules/ai/cli_grammar.py`)
for the AI's read check, kept by platform and image train, committed only after review.

**What it sends, and nothing else.** ``show version`` once (a read, through the reads engine's
own `reads._answer`, masked), then lines that begin ``show`` and end `` ?`` (``show ?``, ``show
interfaces ?``, ``show interfaces GigabitEthernet1 ?``), each typed WITHOUT Enter: the device
answers ``?`` with its help and redraws the line. ``?`` is refused by the read-only allowlist
(`readonly_commands.refusal`) because it leaves a partial command at the prompt, so each help is
read to the redrawn line and the line is cleared at once, Ctrl-U, and the probe CONFIRMS the
line is empty (`screen_line`: the redraw and the device's erase applied as a terminal would)
before typing the next. A help that does not come back within its wait is skipped (C4434: the
walks of 2026-11-29 each ended at one such place, a different one each time, and every place
queued after it went unwalked): Ctrl-U, the line confirmed empty at the prompt with the device
quiet for `QUIET_S` (`recover`), its place said as skipped. A Ctrl-U not applied within its
wait (a router, 2026-12-07) is waited out once more, typing nothing, and its place walked. At
most `MOST_STALLS` of either. What the device sent at each is kept masked, its prompt said as
`<device>`. A line
it cannot confirm empty stops the walk there: nothing more is typed, and the session is closed
with nothing typed (`read_account_probe._abandon`: Netmiko's
own close types Enter and ``exit``, which would send the line). Every word after ``show`` is one
the device itself offered at that place, an interface the device's committed golden holds, or a
sample value of a typed slot (`SAMPLES`: RFC 5737 and RFC 3849's documentation addresses, a
range's lowest number, the word ``x``); never Enter after any of them.

**The walk** (`walk`): breadth first from ``show ?``. Every top-level keyword's own help is read
(`TOP_PLACES`), and below that only the paths along the walk's roots (by default the first words
of the grammar families, `router_reads.GRAMMAR_FAMILIES`, one home for what the AI reads; ``all`` for
the whole tree). Not asked, each said in its node: a path past the depth bound, one the AI's
reads leave out (`router_reads.COMMAND_LEFT_OUT`, `HEAVY`, the configuration forms
`CONFIG_FORMS`), one the check never takes from a grammar (`router_reads.grammar_word_left_out`:
a `GRAMMAR_DEEP_LEFT_OUT` word at any depth, or a keyword whose help names configuration, a
secret's position, packets, a log or a buffer where no family takes it:
`GRAMMAR_HELP_LEFT_OUT`), a file system (a keyword ending ``:``), and every
node still queued when a bound or the backup window stops the walk. An interface type is
recorded with its number slot (asked only for the types the golden holds an interface of), and
what follows a whole interface is asked once per place, with the first interface of the golden
whose type is offered there.

**The bounds, unmeasured until the first run** (no help answer has been timed on a lab device):
a help answer is waited for at most `read_account_probe.RAW_WAIT` (30 s, the raw step's bound
reused), the line's clearing as long; the walk asks at most `NODES` helps (4,000), at most
`DEPTH` words after ``show`` (6), and stops after `WALL_S` (3,600 s) from its first help, each
settable down or up to its ceiling (`MOST_DEPTH`, `MOST_NODES`, `MOST_WALL_S`). The record keeps
each help's time (`stats`: count, median, largest) and the walk's, so the bounds are reset to
about 2.5 times the first run's measurements.

**Preview, confirm by hash, record**, as the read-only account probe: without ``--confirm``
nothing connects; the preview names whom it signs in as (Mercury's account by default, as the
AI's reads do, `reads.ai_reads_as`; ``--as read_only`` the read-only account), the rule of what
is sent, the roots, the bounds and the samples, and the hash over all of them
(`deploy.command_fingerprint`). The device is held for the whole run (`device_ops.hold`). The
grammar is written to ``--out`` (never the data folder, never the product's own grammars), every
help line masked by `redact_text` before it is read, and holds no device name, address or
person: it is kept by platform and image train.

**Refused before anything connects:** a device the run's declared refusal list names
(``--refuse <name>``, repeatable: the operator's, nothing here names a device), a device whose
platform Mercury does not know, the installation's no-change windows
(`read_account_probe.no_change_now`); the command line adds the lab's nightly backup window, and
stops the walk when it opens (`stop_if`).

**The network watched (C4504).** A 2,000-help walk of a router tripped its network's fragile
management switch (2026-12-13: four routers lost OSPF to it in one second, and every device
missed Mercury's probes). The command line stops the walk once a device of its network that
answered Mercury when the walk began stops answering, by the reachability reader's own threshold
(`network_watch`); with no answer held for the network it says the walk runs unwatched.
"""

import argparse
from modules import words as W
import collections
import json
import os
import re
import statistics
import time
from modules import filestore

#: The most words after ``show`` a line the walk asks may hold.
DEPTH = 6
#: The most help answers the walk asks for (its places, and the interface types' numbers).
NODES = 4000
#: The most seconds from the walk's first help to its last.
WALL_S = 3600.0
#: Each bound's ceiling: a run may ask for less or more, never past these.
MOST_DEPTH, MOST_NODES, MOST_WALL_S = 8, 20000, 7200.0
#: The places whose help is always read, whatever the roots: ``show ?`` and each top-level
#: keyword's (every keyword the device offers at the first two places is recorded).
TOP_PLACES = 2
#: What a typed slot is filled with to ask what follows it (documentation values only).
SAMPLES = {"ipv4": "192.0.2.1", "ipv6": "2001:db8::1", "prefix4": "192.0.2.0/24",
           "prefix6": "2001:db8::/32", "mac": "0000.5e00.5301", "word": "x"}
#: The most stalls a walk rides out (`recover`, C4434): places skipped because their help did
#: not come back, and clears waited out because a Ctrl-U was not applied, together, each
#: costing up to two waits; past it the walk stops. Unmeasured: the record keeps each (three
#: walks of 2026-11-29 each stopped at a help, and one of 2026-12-07 at a clear, each at its
#: first, a different place each time).
MOST_STALLS = 10
#: How long the line must stay empty at the prompt, nothing more arriving, before a recovered
#: line is taken as clear (`recover`).
QUIET_S = 2.0
CTRL_U = "\x15"
POLL_S = 0.05
#: C4504: how often the walk reads the reachability reader's held answer (`network_watch`):
#: about one of its probe cycles (641 probes in an hour on 2026-12-13, one each 5.6 s).
WATCH_EVERY_S = 5.0
_CSI = re.compile(r"\x1b\[([0-9;]*)([A-Za-z])")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")


class Unclear(RuntimeError):
    """A help answer, or the line's clearing, that the probe could not confirm: the walk stops
    there, nothing more typed. *read* is what the device had sent by then (C4390: the stop's
    text, kept masked in the walk's record, tells which reply shape was missed)."""

    def __init__(self, message: str, read: str = ""):
        super().__init__(message)
        self.read = read


# ---------------------------------------------------------------------------- the terminal

def screen_line(text: str) -> tuple:
    """``(before the cursor, after it)`` of the last line *text* leaves on a terminal: a
    newline starts a line, a carriage return goes to its start, a backspace one left, ESC [ K
    erases to the line's end, ESC [ n D and C move, a bell is nothing, every other character
    is written where the cursor is."""
    line, cur, i = [], 0, 0
    text = text or ""
    while i < len(text):
        c = text[i]
        if c == "\x1b":
            m = _CSI.match(text, i)
            if m:
                n = int(m.group(1) or "1") if m.group(1).isdigit() else 1
                if m.group(2) == "K":
                    del line[cur:]
                elif m.group(2) == "D":
                    cur = max(0, cur - n)
                elif m.group(2) == "C":
                    cur += n
                i = m.end()
                continue
        elif c == "\n":
            line, cur = [], 0
        elif c == "\r":
            cur = 0
        elif c == "\x08":
            cur = max(0, cur - 1)
        elif c >= " " and c != "\x7f":
            while len(line) < cur:
                line.append(" ")
            if cur < len(line):
                line[cur] = c
            else:
                line.append(c)
            cur += 1
        i += 1
    whole = "".join(line)
    return whole[:cur], whole[cur:]


def _gone(conn) -> bool:
    """Has the device closed *conn*'s session: its SSH channel reads closed, or its transport
    is no longer active. A reset can come between writes, and paramiko's read then returns
    nothing rather than raising, so it looked like a help that never came back (a router,
    2026-12-07 23:08 UTC, C4491). Read from the session's own state alone: netmiko's
    `is_alive` writes a NUL byte to the device, so it is never asked."""
    channel = getattr(conn, "remote_conn", None)
    if channel is None or not hasattr(channel, "closed"):
        return False
    if channel.closed:
        return True
    transport = getattr(channel, "transport", None)
    return transport is not None and not transport.is_active()


def _read_some(conn) -> str:
    """What *conn* has sent since the last read; `EOFError` when nothing came and the device
    has closed the session (`_gone`), which the walk takes as a lost session (C4487)."""
    got = conn.read_channel() or ""
    if not got and _gone(conn):
        raise EOFError("the device closed the session: its channel reads closed")
    return got


def _read_until(conn, done, wait_s: float, clock, sleep, start: str = "") -> str:
    """What *conn* sends until ``done(text)`` holds (``text`` begins with *start*), or raise
    `Unclear` after *wait_s* seconds."""
    text = start
    deadline = clock() + wait_s
    while True:
        text += _read_some(conn)
        if done(text):
            return text
        if clock() >= deadline:
            raise Unclear(f"no answer within {wait_s:g} s", read=text)
        sleep(POLL_S)


def ask_help(conn, line: str, prompts, *, wait_s: float, clock, sleep) -> tuple:
    """``(answer, prompt)``: *line* (``show ... ?``) typed without Enter, read until the device
    redraws it after its help (a newline, then a prompt of *prompts* and the line without its
    ``?``)."""
    redraw = line[:-1].rstrip()
    found = {}

    def done(text):
        if "\n" not in text.replace("\r", "\n"):
            return False
        before, _after = screen_line(text)
        for p in prompts:
            if before.rstrip() == (p + redraw).rstrip():
                found["prompt"] = p
                return True
        return False

    conn.write_channel(line)
    try:
        text = _read_until(conn, done, wait_s, clock, sleep)
    except Unclear as exc:
        raise Unclear(f"`{line}`: {exc}: the line was not redrawn after its help",
                      read=exc.read) from exc
    return text, found["prompt"]


def clear_line(conn, line: str, prompt: str, *, wait_s: float, clock, sleep) -> None:
    """Ctrl-U, then the line confirmed empty: the redraw of *line* at *prompt* with the device's
    erase applied (`screen_line`) leaves the prompt alone, nothing after it. `Unclear` when it
    does not within *wait_s*."""
    redraw = prompt + line[:-1]

    def done(text):
        before, after = screen_line(text)
        return before.rstrip() == prompt.rstrip() and not after.strip()

    conn.write_channel(CTRL_U)
    try:
        _read_until(conn, done, wait_s, clock, sleep, start=redraw)
    except Unclear as exc:
        raise Unclear(f"after `{line}`: {exc}: the line was not confirmed empty",
                      read=exc.read) from exc


def recover(conn, line: str, prompt: str, read: str, prompts, *, wait_s: float, clock,
            sleep, send: bool = True) -> str:
    """After a help that did not come back (`ask_help`'s `Unclear`, C4434): Ctrl-U, then the
    line confirmed empty at a prompt of *prompts*, the device quiet for `QUIET_S` with it so.
    The device takes its input in order, so the Ctrl-U is applied after the help however late
    it comes; a late help can arrive in pieces with the prompt alone on the screen between
    them, hence the quiet. *prompt* is where the stalled line was typed and *read* what the
    device had sent since. After a clear that did not come back (`clear_line`'s `Unclear`, a
    router 2026-12-07: its help answered, its Ctrl-U not applied within 30 s), *send* False:
    its Ctrl-U is already with the device, so nothing is typed and the wait is all. What was
    read, or `Unclear` when the line is not confirmed empty within *wait_s* and the quiet
    after it; nothing else is typed either way."""
    def empty(text):
        before, after = screen_line(text)
        return not after.strip() and any(before.rstrip() == p.rstrip() for p in prompts)

    if send:
        conn.write_channel(CTRL_U)
    text = prompt + (read or "")
    deadline = clock() + wait_s + QUIET_S        # the answer's wait, then the quiet
    quiet_since = None
    while True:
        got = _read_some(conn)
        now = clock()
        if got:
            text += got
            quiet_since = None
        if empty(text):
            quiet_since = now if quiet_since is None else quiet_since
            if now - quiet_since >= QUIET_S:
                return text
        else:
            quiet_since = None
        if now >= deadline:
            what = "its help did not come back" if send else "its Ctrl-U was not applied"
            raise Unclear(f"after `{line}`: no answer within {wait_s:g} s: {what} and the line "
                          "was not confirmed empty", read=text)
        sleep(POLL_S)


# ---------------------------------------------------------------------------- the walk

def default_roots() -> tuple:
    """The walk's roots by default: each family a grammar may fill
    (`router_reads.GRAMMAR_FAMILIES`), as word tuples. The rest of the families take their
    listed forms alone, so walking them would only load the device (the first walk, on a
    router 2026-11-29, stopped under `show arp dynamic nve ?`, a family read whole)."""
    from modules.ai import router_reads as RR

    return tuple(dict.fromkeys(tuple(family.split()) for family in RR.GRAMMAR_FAMILIES))


def _left_out(path: tuple, help_text: str = "", marks: tuple = None,
              after_interface: bool = False) -> str:
    """Why the walk does not ask *path* (words after ``show``) because the AI never reads it, or
    ``""``: the AI's own lists, by the check's own abbreviation rule (`router_reads`), and the
    grammar's own words left out (`router_reads.grammar_word_left_out`: a
    `GRAMMAR_DEEP_LEFT_OUT` word at any depth, or a keyword whose *help_text*
    `GRAMMAR_HELP_LEFT_OUT` matches where no family takes it; the reviews of 2026-11-29).
    *marks* are *path*'s words as `router_reads.family_takes` reads them (a keyword, or
    None for a value), *path* all keywords when not given; *after_interface*: its last word
    follows an interface directly."""
    from modules.ai import router_reads as RR

    if path:
        marks = tuple(path) if marks is None else tuple(marks)
        why = RR.grammar_word_left_out(
            path[-1], help_text if marks[-1] is not None else "",
            after_interface=after_interface,
            a_family_word=marks[-1] is not None and RR.family_takes(marks[:-1], path[-1]))
        if why:
            return f"left out of the grammar's reads: {why}"
    words = ["show"] + list(path)
    for full, reason in RR.COMMAND_LEFT_OUT + RR.HEAVY:
        if RR._abbreviates(words, full):
            return f"left out of the AI's reads: {reason}"
    for full, reason in RR.GRAMMAR_LEFT_OUT:
        if RR._abbreviates(words, full):
            return f"read only in the AI's listed forms: {reason}"
    for full in RR.CONFIG_FORMS:
        if RR._abbreviates(words, full):
            return "a configuration form: show_config's, never show's"
    if path and path[-1].endswith(":"):
        return "a file system: a file may be configuration"
    return ""


def _type_key(name: str) -> str:
    """An interface name's or type's canonical type, lower case (``gigabitethernet``)."""
    from modules.nsot.ifnames import canonical

    m = re.match(r"[A-Za-z][A-Za-z-]*", canonical(name or ""))
    return m.group(0).lower() if m else ""


def walk(conn, prompts, *, interfaces=(), roots=None, depth: int = DEPTH, nodes: int = NODES,
         wall_s: float = WALL_S, values: dict = None, wait_s: float = None,
         clock=time.monotonic, sleep=time.sleep, stop_if=None, reopen=None) -> tuple:
    """``(tree, stats)``: the device's help, breadth first from ``show ?`` (the module's
    docstring). *interfaces* are the golden's (the samples for an interface's place), *roots*
    word tuples or ``"all"``, *values* the known secret values masked in every answer; *stop_if*
    ``() -> why or ""``, asked before each help. *reopen* ``() -> a new session``, signed in as
    the first was: a session the device closes during a place (a router, 2026-12-07, at
    `show interfaces etherchannel module ?`) skips that place and the walk goes on in a new
    one, counted among the stalls; with no *reopen*, or none opening, the walk stops there and
    keeps what it walked."""
    from modules.ai import cli_grammar as G
    from modules.read_account_probe import RAW_WAIT
    from modules.redact import redact_text

    wait_s = RAW_WAIT if wait_s is None else wait_s
    roots = default_roots() if roots is None else roots
    by_type = {}
    for name in interfaces or ():
        by_type.setdefault(_type_key(name), name)
    tree = {}
    queue = collections.deque([("place", (), tree)])
    stats = {"helps": 0, "seconds": [], "not_asked": {}, "stopped": "", "skipped": [],
             "slow_clears": [], "lost_sessions": []}
    started = clock()
    last_prompt = ""

    def kept(text):
        # What the device sent, kept in the record: masked, its prompt said as `<device>`
        # (a grammar is kept by platform and names no device; a router's stop read its own
        # prompt and the line, 2026-12-07), the last 400 characters (C4390).
        text = redact_text(text or "", values or {})
        for p in prompts:
            if len(p) > 1:
                text = text.replace(p, "<device>" + p[-1])
        return text[-400:]

    def past_bound(exc):
        # The stalls' bound (`MOST_STALLS`): skipped helps, slow clears and lost sessions.
        if len(stats["skipped"]) + len(stats["slow_clears"]) \
                + len(stats["lost_sessions"]) >= MOST_STALLS:
            raise Unclear(f"{exc}; {MOST_STALLS} stalls already, the stalls' bound",
                          read=exc.read) from exc

    def along(path):
        if len(path) < TOP_PLACES or roots == "all":
            return True
        return any(path[:len(r)] == r or r[:len(path)] == path for r in roots)

    # Each queued place's words as `router_reads.family_takes` reads them (a keyword, or None
    # for a value), and whether its place is directly after an interface, by the node's id.
    marks_of = {id(tree): ((), False)}

    def schedule(parent, path, child, mark, help_text="", interface=False):
        # *mark*: the last word as a keyword, or None for a value; *interface*: that value is
        # an interface, so the child's own keywords follow one directly.
        held_marks, after_interface = marks_of[id(parent)]
        marks = held_marks + (mark,)
        why = (_left_out(path, help_text, marks, after_interface and mark is not None)
               or ("" if len(path) <= depth else "past the depth bound")
               or ("" if along(path) else "outside the walk's roots"))
        if why:
            child.update(walked=False, why=why)
            stats["not_asked"][why] = stats["not_asked"].get(why, 0) + 1
        else:
            marks_of[id(child)] = (marks, interface)
            queue.append(("place", path, child))

    while queue:
        kind, path, node = queue.popleft()
        stop = ("the node bound" if stats["helps"] >= nodes else
                "the wall-clock bound" if clock() - started >= wall_s else
                (stop_if() if stop_if else ""))
        if stop:
            stats["stopped"] = f"stopped at {stop}"
            for _k, _p, rest in [(kind, path, node)] + list(queue):
                if _k == "place":
                    rest.update(walked=False, why=stats["stopped"])
            break
        line = "show " + " ".join(path + ("?",))
        t0 = clock()
        try:
            try:
                text, prompt = ask_help(conn, line, prompts, wait_s=wait_s, clock=clock,
                                        sleep=sleep)
            except Unclear as stalled:
                # C4434: a help that did not come back skips its place, once the line is
                # confirmed empty; with no prompt seen yet, or past the stalls' bound, it stops.
                if not last_prompt:
                    raise
                past_bound(stalled)
                recover(conn, line, last_prompt, stalled.read, prompts, wait_s=wait_s,
                        clock=clock, sleep=sleep)
                why = f"skipped: {stalled}; the line was confirmed empty after it"
                stats["skipped"].append({"line": line, "read": kept(stalled.read)})
                if kind == "number":
                    node["number_error"] = why
                else:
                    node.update(walked=False, why=why)
                continue
            stats["helps"] += 1
            last_prompt = prompt
            try:
                clear_line(conn, line, prompt, wait_s=wait_s, clock=clock, sleep=sleep)
            except Unclear as slow:
                # A clear that did not come back (a router, 2026-12-07): its help was read, so
                # once the line is confirmed empty after a further wait, typing nothing, the
                # place is walked as any other; else, or past the stalls' bound, it stops.
                past_bound(slow)
                recover(conn, line, "", slow.read, prompts, wait_s=wait_s, clock=clock,
                        sleep=sleep, send=False)
                stats["slow_clears"].append({"line": line, "read": kept(slow.read)})
        except (OSError, EOFError) as lost:
            # The device closed the session (a router, 2026-12-07: `Connection reset by peer`
            # 30 s into a help). Nothing typed reaches a closed session; a new one starts at
            # its prompt with an empty line, so the place is skipped and the walk goes on.
            why = f"the device closed the session at `{line}` ({type(lost).__name__}: {lost})"
            try:
                past_bound(Unclear(why))
                if reopen is None:
                    raise Unclear(why)
                try:
                    conn = reopen()
                except Exception as exc:                 # noqa: BLE001 (the record says it)
                    first = redact_text((str(exc).splitlines() or [""])[0], values or {})[:200]
                    raise Unclear(f"{why}; a new session did not open: {type(exc).__name__}"
                                  + (f": {first}" if first else "")) from exc
            except Unclear as exc:
                stats["stopped"] = f"stopped: {exc}"
                stats["stopped_read"] = ""
                for _k, _p, rest in [(kind, path, node)] + list(queue):
                    if _k == "place":
                        rest.update(walked=False, why=stats["stopped"])
                break
            stats["lost_sessions"].append({"line": line})
            skipped = f"skipped: {why}; the walk went on in a new session"
            if kind == "number":
                node["number_error"] = skipped
            else:
                node.update(walked=False, why=skipped)
            continue
        except Unclear as exc:
            stats["stopped"] = f"stopped: {exc}"
            # C4390: the last of what the device had sent, masked, so the reply shape the walk
            # missed can be told (a pager prompt, an error line, a redraw it did not know).
            stats["stopped_read"] = kept(exc.read)
            for _k, _p, rest in [(kind, path, node)] + list(queue):
                if _k == "place":
                    rest.update(walked=False, why=stats["stopped"])
            break
        stats["seconds"].append(round(clock() - t0, 3))
        entries, error = G.parse_help(redact_text(text, values or {}), line, prompts)
        if kind == "number":
            slots = [t for t, _w in entries if G.kind_of(t)["kind"] not in ("cr", "pipe")]
            node.update({"number": slots[0]} if slots and not error else
                        {"number_error": error or "no number offered"})
            continue
        if error:
            node.update(walked=True, error=error)
            continue
        node.update(G.node_of(entries))
        for word, entry in node["keywords"].items():
            entry["node"] = {}
            schedule(node, path + (word,), entry["node"], word, entry.get("help") or "")
        offered = {_type_key(t): t for t in node["types"]}
        held = [(k, by_type[k]) for k in offered if k in by_type]
        for k, _name in held:
            if len(path) + 1 <= depth and along(path):
                queue.append(("number", path + (offered[k],), node["types"][offered[k]]))
        if held:
            node["after_interface"] = {}
            schedule(node, path + (held[0][1],), node["after_interface"], None, interface=True)
        for slot in node["slots"]:
            sample = (str(slot["low"]) if slot["kind"] == "range" else SAMPLES.get(slot["kind"]))
            if sample:
                slot["node"] = {}
                schedule(node, path + (sample,), slot["node"], None)
    took = stats.pop("seconds")
    stats.update(seconds=round(clock() - started, 3), help_seconds={
        "count": len(took), "median": statistics.median(took) if took else 0.0,
        "largest": max(took) if took else 0.0})
    return tree, stats


# ---------------------------------------------------------------------------- the plan

def _bounded(name: str, value, low, high):
    if not (isinstance(value, (int, float)) and low <= value <= high):
        return f"REFUSED: --{name} {value!r} is not {low} to {high}"
    return ""


def plan(network: str, host: str, dev: dict, scope: dict, *, signs_in: str = "mercury",
         roots=None, depth: int = DEPTH, nodes: int = NODES, wall_s: float = WALL_S,
         refuse=()) -> dict:
    """What a run would send, touching no device: whom it signs in as, the rule of what is
    typed, the roots, the bounds, the samples, the hash. ``{"refused": why}`` when it would not
    run. *scope* is the AI read check's (`router_reads.scope_for`): the device's dialect and
    golden interfaces."""
    from modules.nsot import reads
    from modules.nsot.deploy import command_fingerprint

    if host in set(refuse or ()):
        return {"refused": f"REFUSED: {host} is a device this run refuses (--refuse {host}); "
                           "nothing connects"}
    if dev is None:
        return {"refused": f"REFUSED: {host} is not a device of {network}"}
    d = ((scope or {}).get("devices") or {}).get(host) or {}
    platform = d.get("dialect") or ""
    if not platform:
        return {"refused": f"REFUSED: {host}'s platform is not known (its committed intent "
                           "names none Mercury reads): a grammar is kept by platform"}
    for name, value, low, high in (("depth", depth, 1, MOST_DEPTH),
                                   ("nodes", nodes, 1, MOST_NODES),
                                   ("wall-s", wall_s, 1, MOST_WALL_S)):
        why = _bounded(name, value, low, high)
        if why:
            return {"refused": why}
    if signs_in == "read_only":
        account = reads.read_account_for(dev)
        if not account.get("ok"):
            return {"refused": f"REFUSED: no read-only account for {host}: "
                               f"{account.get('error')}"}
        who = {"account": "read_only", "username": account["username"],
               "source": account["source"]}
    else:
        who = {"account": "mercury", "username": dev.get("username") or "",
               "source": "Mercury's account, then enable, as the AI's reads sign in"}
    roots = default_roots() if roots is None else roots
    samples = dict(SAMPLES, range="the range's lowest number",
                   interface="the saved config's first interface of a type offered there")
    rule = ("show version, once; then only lines beginning `show ` and ending ` ?`, each typed "
            "without Enter, each word one the device offered at its place, a saved config "
            "interface or a sample; each help read to the redrawn line, then Ctrl-U and the "
            "line confirmed empty before the next (a help that does not come back: Ctrl-U, "
            "the line confirmed empty, its place skipped); never Enter after one; a session "
            "the device closes: its place skipped, and the walk goes on in a new session "
            "signed in as the first, nothing typed in the old one")
    program = ["show version", "show ?", "show <the words the device offers> ? (each place "
               "the walk reaches), then Ctrl-U"]
    bounds = {"depth": depth, "nodes": nodes, "wall_s": wall_s}
    declared = [{"network": network, "device": host, "platform": platform, "signs in as": who,
                 "rule": rule, "roots": roots if roots == "all" else [list(r) for r in roots],
                 "bounds": bounds, "samples": samples,
                 "interfaces": list(d.get("interfaces") or ())}]
    return {"network": network, "device": host, "platform": platform, "who": who,
            "rule": rule, "roots": roots, "bounds": bounds, "samples": samples,
            "interfaces": list(d.get("interfaces") or ()), "golden_train": d.get("image") or "",
            "program": program, "hash": command_fingerprint(program, None, declared=declared)}


def preview_lines(p: dict) -> list:
    who = p["who"]
    roots = ("every keyword (all)" if p["roots"] == "all"
             else ", ".join(" ".join(r) for r in p["roots"]))
    b = p["bounds"]
    return ["PREVIEW: nothing connects and nothing is sent.",
            f"  network {p['network']}, device {p['device']} ({p['platform']})",
            f"  signs in as {who['username'] or 'the inventory login'}: {who['source']}; "
            "its password from the store, never shown",
            "  the device held for the whole run (one operation per device): no deploy, heal "
            "or other probe of it until the walk ends",
            f"  sends: {p['rule']}",
            f"  every top-level keyword's help, and below that the roots: {roots}",
            f"  bounds: {b['depth']} words after show, {b['nodes']} helps, {b['wall_s']:g} s "
            "(unmeasured: the record keeps each help's time)",
            "  samples: " + "; ".join(f"{k} {v}" for k, v in sorted(p["samples"].items())),
            f"  hash: {p['hash']}",
            f"  --confirm {p['hash']} --actor <you> --out <folder> runs exactly this program."]


# ---------------------------------------------------------------------------- the run

def _open(params: dict, plain: bool):
    """A session signed in as *params*' login (`connection.open_ssh`, the one opener)."""
    from modules.connection import open_ssh
    return open_ssh(params, plain=plain, owner="probe:cli-grammar")


def _params(p: dict, dev: dict, values: dict) -> tuple:
    """``(connection params, values, privileged)`` for whom the plan signs in as; the read-only
    account's password is added to the values masked."""
    from modules.connection import stored_connection_params
    from modules.nsot import reads

    if p["who"]["account"] != "read_only":
        return stored_connection_params(dev), values, True
    account = reads.read_account_for(dev, p["network"])
    if not account.get("ok") or account["username"] != p["who"]["username"]:
        raise RuntimeError("the read-only account changed since the plan")
    password = account.pop("password")
    if len(password) >= 8:
        values = dict(values, **{password: "the read-only account's password"})
    return (stored_connection_params(reads.as_read_account(dev, dict(account, password=password))),
            values, False)


def answering(network: str, read=None) -> dict:
    """``{hostname: answering}`` for *network*'s devices, as the reachability reader last held
    it (`reader_job.read_cached`, its own miss threshold), or ``{}`` when it holds none. *read*
    is the store seam."""
    from modules import reader_job

    got = (read or reader_job.read_cached)("reachability") or {}
    value = ((got.get("doc") or {}).get("last_good") or {}).get("value") or {}
    return {d.get("hostname"): d.get("answering") is True
            for d in (value.get("devices") or {}).values()
            if isinstance(d, dict) and d.get("list") == network and d.get("hostname")}


def network_watch(network: str, read=None, clock=time.monotonic):
    """C4504: a stop for the walk (`walk`'s *stop_if*), and the devices it watches. A walk of a
    router tripped the network's fragile management switch (measured 2026-12-13: 3.5 minutes
    into a 2,000-help walk, four routers lost their OSPF adjacency to it in one second and
    every device missed Mercury's probes; a 300-help walk did not). So the walk stops, typing
    nothing more, once a device of *network* that answered Mercury when the watch began has
    stopped answering, by the reachability reader's own threshold, read at most every
    `WATCH_EVERY_S`. Returns ``(stop, watched)``: *watched* the devices answering at its start
    (none when the reader holds no answer for *network*: the walk is then unwatched, which the
    command line says)."""
    at_start = answering(network, read)
    watched = sorted(h for h, ok in at_start.items() if ok)
    state = {"next": clock() + WATCH_EVERY_S, "said": ""}

    def stop() -> str:
        if state["said"] or not watched or clock() < state["next"]:
            return state["said"]
        state["next"] = clock() + WATCH_EVERY_S
        now = answering(network, read)
        gone = [h for h in watched if now.get(h) is False]
        if gone:
            state["said"] = (f"the network's answer: {', '.join(gone)} stopped answering "
                             "Mercury after the walk began (the reachability reader)")
        return state["said"]

    return stop, watched


def run(p: dict, dev: dict, actor: str, values: dict, cap: int, *, opener=None, stop_if=None,
        wait_s: float = None, clock=time.monotonic, sleep=time.sleep) -> dict:
    """The plan *p* run, holding the device: ``show version``, then the walk; the grammar
    document (`cli_grammar.FORMAT`), or with ``error`` when it could not sign in. *opener* is
    the session seam (``opener(params, plain)``, `_open` by default)."""
    from modules.ai import cli_grammar as G
    from modules.nsot import device_ops, reads
    from modules.read_account_probe import _abandon
    from modules.redact import redact_text

    doc = {"format": G.FORMAT, "platform": p["platform"], "signed_in_as": p["who"]["account"],
           "captured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "hash": p["hash"],
           "bounds": dict(p["bounds"]),
           "roots": p["roots"] if p["roots"] == "all" else [" ".join(r) for r in p["roots"]]}
    try:
        params, values, privileged = _params(p, dev, values)
    except RuntimeError as exc:
        return dict(doc, error=f"could not sign in: {exc}")
    with device_ops.hold(p["network"], p["device"], "probe", actor, detail="CLI grammar",
                         ip=dev.get("ip", "")):
        try:
            conn = (opener or _open)(params, not privileged)
        except Exception as exc:                        # noqa: BLE001 (the record says it)
            first = next((ln for ln in str(exc).splitlines() if ln.strip()), "")
            return dict(doc, error=f"could not sign in: {type(exc).__name__}: "
                                   f"{redact_text(first, values)[:200]}")
        session = {"conn": conn}                        # the one open, whichever it is now
        try:
            if privileged:
                conn.enable()
            ver = reads._answer(conn, "show version", values, cap, dev.get("device_type", ""))
            text = ver.get("answer") or ""
            image = G.image_of(text)
            base = getattr(conn, "base_prompt", "") or ""
            prompts = tuple(dict.fromkeys((base + "#", base + ">")))

            def reopen():
                # A session the device closed (`walk`): the old one closed with nothing typed,
                # a new one signed in as the first, still holding the device.
                _abandon(session["conn"])
                session["conn"] = (opener or _open)(params, not privileged)
                if privileged:
                    session["conn"].enable()
                return session["conn"]

            tree, stats = walk(conn, prompts, interfaces=p["interfaces"], roots=p["roots"],
                               depth=p["bounds"]["depth"], nodes=p["bounds"]["nodes"],
                               wall_s=p["bounds"]["wall_s"], values=values, wait_s=wait_s,
                               clock=clock, sleep=sleep, stop_if=stop_if, reopen=reopen)
        finally:
            _abandon(session["conn"])
    train = G.train_of(image) or p.get("golden_train") or ""
    line = next((ln.strip() for ln in text.splitlines() if image and image in ln), "")
    return dict(doc, image=image, train=train, image_line=line,
                golden_train=p.get("golden_train") or "", complete=not stats["stopped"],
                stats=stats, tree=tree)


def write_grammar(doc: dict, out: str) -> str:
    """*doc* written as ``<out>/<platform>__<train>.json`` (`cli_grammar.name_of`); refused
    (ValueError) into the data folder or the product's own grammars, or with no train."""
    from modules import config
    from modules.ai import cli_grammar as G

    folder = os.path.realpath(out)
    for kept, words in ((config.DATA_DIR, "the data folder"),
                        (G.DIR, "the product's own grammars (a reviewed commit puts one there)")):
        kept = os.path.realpath(kept)
        if folder == kept or folder.startswith(kept + os.sep):
            raise ValueError(f"--out {out} is inside {words}")
    if not doc.get("train"):
        raise ValueError("neither show version nor the saved config named the image's train")
    filestore.make_dirs(folder)
    path = os.path.join(folder, G.name_of(doc["platform"], doc["train"]))
    with open(path, "w", encoding="utf-8") as fh:
        # Never sorted: a node's keywords keep the device's own order, which a refusal names.
        fh.write(json.dumps(doc, indent=1) + "\n")
    return path


def summary_lines(doc: dict, host: str, actor: str) -> list:
    if doc.get("error"):
        return [f"{host}: {doc['error']}"]
    s = doc["stats"]
    h = s["help_seconds"]
    out = [f"{host} ({doc['platform']} {doc.get('image') or 'image not named'}, train "
           f"{doc.get('train') or 'none'}), signed in as {doc['signed_in_as']}, run by {actor}:",
           f"  {s['helps']} helps in {s['seconds']:g} s (median {h['median']:g} s, largest "
           f"{h['largest']:g} s); " + (s["stopped"] or "the walk finished")]
    for skip in s.get("skipped") or ():
        out.append(f"  skipped: {skip['line']} (its help did not come back; the line was "
                   "confirmed empty after it)")
    for slow in s.get("slow_clears") or ():
        out.append(f"  waited out: {slow['line']} (its Ctrl-U was not applied within the wait; "
                   "the line was confirmed empty after a further wait, and the place walked)")
    for lost in s.get("lost_sessions") or ():
        out.append(f"  skipped: {lost['line']} (the device closed the session during it; the "
                   "walk went on in a new session)")
    for why, n in sorted(s["not_asked"].items()):
        out.append(f"  not asked: {n} ({why})")
    if doc.get("golden_train") and doc.get("train") and doc["golden_train"] != doc["train"]:
        out.append(f"  the saved config names train {doc['golden_train']}, the device {doc['train']}: "
                   "the check keys on the saved config's, so this grammar is not used for it yet")
    return out


# ---------------------------------------------------------------------------- main

def refusal(args, now: float = None) -> str:
    """The run's refusals before anything connects (the command line adds the lab's)."""
    from modules.read_account_probe import no_change_now

    for name in ("network", "device"):
        value = getattr(args, name) or ""
        if not _NAME.match(value):
            return f"REFUSED: --{name} {value!r} is not one name"
    if args.device in set(args.refuse or ()):
        return (f"REFUSED: {args.device} is a device this run refuses (--refuse "
                f"{args.device}); nothing connects")
    if args.confirm:
        if not (args.actor or "").strip():
            return "REFUSED: --confirm needs --actor (who is accountable)"
        if not (args.out or "").strip():
            return "REFUSED: --confirm needs --out (the folder the grammar is written to)"
        held = no_change_now(now)
        if held:
            return (f"REFUSED: it is inside {held}; a measurement taken now measures what the "
                    "window is kept for. Run it after the window's end.")
    return ""


def _roots(text: str):
    if not text:
        return None
    if text.strip() == "all":
        return "all"
    return tuple(tuple(r.split()) for r in text.split(",") if r.split())


def main(argv=None, refuse=None, stop_if=None, *, opener=None, clock=time.monotonic,
         sleep=time.sleep) -> int:
    """The command line: *refuse* is the caller's refusal (`refusal` by default; the script's
    adds the lab's backup window) and *stop_if* stops the walk (the script's: the window
    opening); *opener*, *clock* and *sleep* are `run`'s seams, *clock* the watch's too. Exit 0 the grammar written (or the preview), 1 refused before anything
    connected, 2 could not sign in, 3 the walk stopped before it finished (written, said)."""
    from modules.ai import router_reads as RR
    from modules.nsot import reads
    from modules.read_account_probe import _inventory
    from modules.redact import known_secret_values

    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--network", default="")
    ap.add_argument("--device", default="")
    ap.add_argument("--confirm", default="")
    ap.add_argument("--actor", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--as", dest="signs_in", choices=reads.AI_READS_AS, default="")
    ap.add_argument("--refuse", action="append", default=[])
    ap.add_argument("--roots", default="", help="comma-separated word paths, or all")
    ap.add_argument("--depth", type=int, default=DEPTH)
    ap.add_argument("--nodes", type=int, default=NODES)
    ap.add_argument("--wall-s", dest="wall_s", type=float, default=WALL_S)
    args = ap.parse_args(argv)

    why = (refuse or refusal)(args)
    if why:
        print(why)
        return 1
    signs_in = args.signs_in or reads.ai_reads_as()
    dev = _inventory(args.network).get(args.device)
    scope = RR.scope_for(args.network, [args.device], reads_as=signs_in) if dev else {}
    p = plan(args.network, args.device, dev, scope, signs_in=signs_in, roots=_roots(args.roots),
             depth=args.depth, nodes=args.nodes, wall_s=args.wall_s, refuse=args.refuse)
    if p.get("refused"):
        print(p["refused"])
        return 1
    if not args.confirm:
        print("\n".join(preview_lines(p)))
        return 0
    if args.confirm != p["hash"]:
        print(f"REFUSED: --confirm {args.confirm} and the program's hash now, {p['hash']}, "
              "differ: the program moved since its preview. Nothing connected; preview it "
              "again.")
        return 1
    watch, watched = network_watch(args.network, clock=clock)
    print(f"  watched: {W.counted(len(watched), 'device')} of {args.network} answering Mercury now; the "
          "walk stops if one stops answering" if watched else
          f"  UNWATCHED: the reachability reader holds no answer for {args.network}, so the "
          "walk cannot stop when the network stops answering")

    def stop() -> str:
        return (stop_if() if stop_if else "") or watch()

    doc = run(p, dev, args.actor.strip(), known_secret_values(), reads.cap_bytes(args.network),
              opener=opener, stop_if=stop, clock=clock, sleep=sleep)
    if isinstance(doc.get("tree"), dict):
        # The device's own configured names (a VRF's, an access list's) never ship in a
        # grammar (C4389): read from its committed golden, counted, never printed.
        from modules.ai import cli_grammar as G
        _intents, goldens = RR._committed(args.network, [args.device])
        gone = G.without_configured_names(doc["tree"], (goldens or {}).get(args.device) or "")
        doc.setdefault("stats", {})["configured_names_left_out"] = len(gone)
        # Only the families a grammar fills are kept (C4389: a VRF's name under `show vrf ?`).
        doc["stats"]["outside_families_left_out"] = G.only_families(
            doc["tree"], RR.GRAMMAR_FAMILIES)
        print(f"  configured names left out (the device's own, never the platform's): "
              f"{len(gone)}")
    print("\n".join(summary_lines(doc, args.device, args.actor.strip())))
    if doc.get("error"):
        return 2
    try:
        path = write_grammar(doc, args.out)
    except ValueError as exc:
        print(f"REFUSED: not written: {exc}")
        return 1
    print(f"written: {path}")
    return 0 if doc["complete"] else 3
