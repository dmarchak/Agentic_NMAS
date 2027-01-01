"""The v2 Devices list (NSOT_GUI_BRIEF 3.3; step 4): every device of a list,
pending onboardings among them, each with its status, address, platform,
role, intent state, when it was last MEASURED and when its golden last changed.

**No per-device work per request** (the brief's scale rule, measured at 900
devices: a `git log` per device is 7.2 s). The whole list costs a fixed
number of reads, whatever its size:

- the inventory (one read) and the manifest's pending devices (one read);
- the reachability reader's stored value (one read, never a probe);
- the onboarding-progress reader's stored value, for the pending rows (one read: each pending
  device's ZTP stage and its probe's answer, as its page reads them, C1477);
- ONE bounded `git log` over `golden/`: when each device's golden last CHANGED;
- ONE bounded `git log` over the commits carrying `Intent-Match:` (every save
  since C89, the decision a Save All records when nothing changed included):
  when each device was last MEASURED, by which workflow, and its state against
  committed intent then (`last_measured()`, which the device page reads too, for its
  one device: `only=`, C855);
- ONE `git ls-tree` over `host_vars/`: which devices have committed intent;
- ONE bounded `git log` over what a device's intent is rendered from (its
  `host_vars/`, the network's monitoring profile, the template library) since the
  oldest measurement, and ONE `git rev-list` over the same window to order those
  commits against the measurements (C532).

**A measurement is any read the tool compared with the golden and recorded**
(2026-10-02, the operator: the list read only golden commits, so a Save All
that found a device unchanged, the best evidence there is, did not count). The
intent state is the newest measurement's, and says which and when. A changing
commit before 2026-10-02 named only the devices whose golden moved
(`Devices-Measured:` names every device read since), so an older unchanged read in
a changing Save All is not recoverable.

**One owner of a device's intent state (C532): `intent_state()`**, which the list
and the device page both draw. The list said s1 "departs (+1)" from its last
measurement's `Intent-Match:` trailer while s1's page, comparing live, said it
matched: an intent commit after the measurement had made the trailer stale, and
the list drew it as current through every refresh. So the recorded state is drawn
only while nothing it was judged against has moved since; once the device's
committed intent, the monitoring profile or the template library has a commit
after its measurement, the state is **intent changed since measured**, naming
what moved and when, never the stale departure or the stale "at intent" (the
wrong state that looks right). The device page draws the same state beside its
live comparison and says which is which.
"""

import logging
from modules import words as W
import re
import socket
import threading
import time

from modules.words import series

log = logging.getLogger(__name__)

#: How far back the one `git log` reads. A device captured less recently than
#: this many golden commits ago says so rather than guessing.
LOG_BOUND = 400

#: How many commits the read of what moved a device's intent takes (C532), newest first,
#: since the oldest measurement it is compared with. Those are intent, profile and template
#: commits only; a window that fills is truncated, and a device measured before its oldest
#: commit says its state is not established rather than guessing.
INTENT_BOUND = 400

#: How many commits, newest first since the oldest measurement, are read to ORDER an intent
#: commit against a measurement (C532). Two commits in one second have one commit time, and
#: an intent edit and the capture after it often do; their place in history decides. Beyond
#: this window, commit times decide, and a tie there is said as moved (the answer that sends
#: a person to measure again, never the one that keeps a stale state).
ORDER_BOUND = 2000

_FIELD, _RECORD = "\x1f", "\x1e"


def _golden_history(repo: str, only: str = None) -> tuple:
    """``({device: {"at", "sha", "commit", "source", "intent"}}, error, full)`` from one
    bounded `git log` over `golden/`: the commit that last CHANGED each device's golden.
    *full* says the read returned its whole bound (so it may be truncated). *only* answers
    for one device by the same log and rule, as `last_measured` does (C855)."""
    from modules.nsot import repo as R

    fmt = _FIELD.join(["%H", "%ct", "%(trailers:key=Device-Name,valueonly,separator=%x2c)",
                       "%(trailers:key=Devices,valueonly,separator=%x2c)",
                       "%(trailers:key=Intent-Match,valueonly)",
                       "%(trailers:key=Source,valueonly)"]) + _RECORD
    rc, out, err = R.git(repo, "log", f"-n{LOG_BOUND}", f"--format={fmt}", "--", "golden/")
    if rc != 0:
        return {}, (err or out or "git log failed").strip(), False
    records = out.split(_RECORD)
    seen = {}
    for record in records:
        parts = record.strip("\n").split(_FIELD)
        if len(parts) < 6:
            continue
        sha, ct, names, devices, intent, source = parts[:6]
        intent = intent.strip()
        for host in _names(names or devices, only):
            if host in seen:
                continue
            seen[host] = {"at": int(ct or 0), "sha": sha[:7], "commit": sha,
                          "source": source.strip(), "intent": _intent_of(host, intent)}
        if only is not None and seen:
            break                                 # the newest is the one asked for
    return seen, "", sum(1 for r in records if r.strip("\n")) >= LOG_BOUND


#: A save's `Source:` in words, for "measured by ...". Anything else reads as its slug.
SOURCE_WORDS = {"save_all": "Save all configs", "capture": "a capture", "pipeline": "a deploy",
                "save": "a Save", "restore": "a restore", "rotation": "a rotation",
                "scheduled_rotation": "a scheduled rotation",
                "onboarding": "onboarding",
                "adopt": "adoption", "approval": "an approval", "manual": "a save",
                "repair": "a repair", "extraction": "an extraction", "ai": "the agent",
                "intent-edit": "an intent edit",
                # Board H, H6: a heal's golden commit (routes.deploy.HEAL_SOURCE).
                "heal_to_intent": "self-healing"}


def _split(text: str) -> list:
    return [h.strip() for h in (text or "").split(",") if h.strip()]


#: The separator of a trailer's names with the space around it: `_names` reads a list as
#: `_split` does, without a call per name.
_COMMA = re.compile(r"\s*,\s*")


def _listed(text: str) -> bool:
    """Whether a trailer's comma-separated value names any device (`_split` non-empty)."""
    return bool((text or "").replace(",", "").strip())


def _names(text: str, only: str = None) -> list:
    """The devices a trailer's value names (`_split`); with *only*, ``[only]`` if it is one
    of them, else ``[]``: a test on the text, so one device's question costs no call per
    device the trailer names (C855: a Save All's commit names the whole network)."""
    if only is None:
        return _split(text)
    if not only or "," in only or only != only.strip():
        return []                                 # `_split` yields no such name
    return [only] if f",{only}," in "," + _COMMA.sub(",", (text or "").strip()) + "," else []


def _measured_by(names: str, devices: str, measured: str, only: str = None) -> tuple:
    """``(hosts, moved)``: the devices one measurement commit READ, and the set whose golden
    MOVED. The one rule for the list and the page: `Devices-Measured:` names every device
    read; before that trailer, `Device-Name:` (else `Devices:`) named only the goldens that
    moved, and those are the devices read. With *only*, that device's part of the answer."""
    moved = set(_names(names if _listed(names) else devices, only))
    return (_names(measured, only) if _listed(measured) else sorted(moved)), moved


def last_measured(repo: str, bound: int = LOG_BOUND, only: str = None) -> tuple:
    """``({device: {"at", "sha", "source", "how", "changed", "baseline", "intent"}}, error)``:
    each device's NEWEST measurement, from ONE bounded `git log` over the commits carrying
    `Intent-Match:` (only a save writes it). A device is measured by a commit that names it
    in `Devices-Measured:` (every device read) or, before that trailer, in `Device-Name:` /
    `Devices:` (the goldens that moved). *changed* says whether its golden moved then.

    *only* (a device's page, C855) answers for that one device, ``{only: ...}`` or ``{}``, by
    the same log and the same rule, with no work per device the log's commits name: the page
    read every device's measurement to draw one, about 460 Python calls per device at 900."""
    from modules.nsot import repo as R

    fmt = _FIELD.join(["%H", "%ct", "%(trailers:key=Source,valueonly)",
                       "%(trailers:key=Device-Name,valueonly,separator=%x2c)",
                       "%(trailers:key=Devices,valueonly,separator=%x2c)",
                       "%(trailers:key=Devices-Measured,valueonly,separator=%x2c)",
                       "%(trailers:key=Intent-Match,valueonly)",
                       "%(trailers:key=Baseline,valueonly)"]) + _RECORD
    rc, out, err = R.git(repo, "log", f"-n{bound}", "-E", "--grep=^Intent-Match: ",
                         f"--format={fmt}")
    if rc != 0:
        return {}, (err or out or "git log failed").strip()
    seen = {}
    for record in out.split(_RECORD):
        parts = record.strip("\n").split(_FIELD)
        if len(parts) < 8:
            continue
        sha, ct, source, names, devices, measured, intent, baseline = parts[:8]
        hosts, moved = _measured_by(names, devices, measured, only)
        source = source.strip()
        for host in hosts:
            if host in seen:
                continue
            changed = host in moved
            seen[host] = {"at": int(ct or 0), "sha": sha[:7], "commit": sha, "source": source,
                          "how": SOURCE_WORDS.get(source, source.replace("_", " ") or "a save"),
                          "changed": changed, "baseline": baseline.strip().startswith("earned"),
                          "intent": _intent_of(host, intent.strip())}
        if only is not None and seen:
            break                                 # the newest is the one asked for
    return seen, ""


def measured_words(m: dict) -> str:
    """"Save All, no change" / "a deploy, golden changed", plus a baseline it earned."""
    return (f"{m['how']}, {'saved config changed' if m['changed'] else 'no change'}"
            + (", which earned a fleet snapshot" if m.get("baseline") else ""))


#: What a Last measured says when its newest read is the drift check's (C1809).
DRIFT_READ_WORDS = "the drift check, its saved config unchanged"


def measured_of(host: str, m: dict, drift=None) -> dict:
    """*host*'s Last measured, as the Devices list's row and the device page draw it, from its
    newest measurement *m* (`newest_measurement`): ``{"at", "iso", "sha", "words", "changed",
    "drift_read"}``. A later clean drift read in *drift* (the network's last drift run) counts
    as a measurement (C1809, the operator's (a), 2026-10-26): the device was read and found at
    the saved config *m* judged, so its time is the read's and its words say so, with no
    commit per run; *sha* stays the measurement's that recorded the intent verdict. The same
    newest evidence an "at intent"'s age is judged by (`_newest_evidence`, C1811)."""
    seen, _how = _newest_evidence(host, m, drift)
    out = {"at": m["at"], "iso": _iso(m["at"]), "sha": m["sha"], "words": measured_words(m),
           "changed": m["changed"], "drift_read": False}
    if seen > float(m["at"]):
        out.update(at=seen, iso=_iso(seen), words=DRIFT_READ_WORDS, changed=False,
                   drift_read=True)
    return out


def _departure(host: str, trailer: str):
    """*host*'s detail in a ``no: a (d1); b (d2)`` trailer, or None when it is not named: the
    first ``no: <host> (`` at the start or ``; <host> (`` anywhere, up to the next ``)``.
    Literal, so nothing is compiled per device (C855: a pattern built from each host was
    compiled for every device, and past `re`'s 512-entry cache, compiled every time)."""
    head = f"no: {host} ("
    if trailer.startswith(head):
        start = len(head)
    else:
        at = trailer.find(f"; {host} (")
        if at < 0:
            return None
        start = at + len(host) + 4
    end = trailer.find(")", start)
    return None if end < 0 else trailer[start:end]


def _intent_of(host: str, trailer: str) -> dict:
    """One device's state in a commit's `Intent-Match:` trailer."""
    if not trailer:
        return {"state": "unrecorded", "words": "not recorded at capture"}
    if trailer.startswith("yes"):
        return {"state": "at_intent", "words": "at intent"}
    detail = _departure(host, trailer)
    if detail is None:
        return {"state": "at_intent", "words": "at intent"}
    if detail.startswith("unknown"):
        # A short word in the row and the reason on its hover (the operator, 2026-10-02: the
        # whole sentence in a no-wrap badge pushed Last measured off the table). The trailer's
        # nested parenthesis is cut by the pattern above, so the reason is taken whole here.
        why = detail[len("unknown"):].strip().lstrip("(").strip()
        return {"state": "unknown", "words": "unknown", "why": why or "not established"}
    # C2820's survey, item 9: "departs" read as a key. The badge stays short (above) and its
    # hover says the lines in words.
    from modules.nsot.intent_match import said
    return {"state": "departs", "words": f"differs ({detail})",
            "why": said(detail)}


def _with_intent(repo: str, only: str = None) -> tuple:
    """``(devices with committed intent, error)``: one `git ls-tree` over `host_vars/`, or
    over *only*'s one file (the device page: no line per device of the network)."""
    from modules.nsot import repo as R

    rc, out, err = R.git(repo, "ls-tree", "--name-only", "HEAD",
                         "host_vars/" if only is None else f"host_vars/{only}.yml")
    if rc != 0:
        return set(), (err or "git ls-tree failed").strip()
    return {line.rsplit("/", 1)[-1][:-4] for line in out.splitlines()
            if line.endswith(".yml")}, ""


def _intent_paths() -> list:
    """What a device's intent is RENDERED from, as `git log` pathspecs: committed intent
    (`host_vars/`), the network's monitoring profile every device inherits, and the template
    library that renders it, less the approvals record (approving a template renders nothing
    differently). `intent_match` reads exactly these to compare a golden with intent; a
    secret's VALUE is not in git and is not among them."""
    from modules.nsot import approval, profile, templates_repo

    return ["host_vars/", profile.PROFILE_REL, templates_repo.TEMPLATES_REL + "/",
            f":(exclude){approval.APPROVALS_REL}"]


def _intent_moves(repo: str, floor: int, only: str = None) -> tuple:
    """``({"devices": {device: move}, "network": move or None, "reach": at or None}, error)``:
    the newest commit since *floor* (the oldest measurement asked about) that moved each
    device's own committed intent, and the newest that moved what every device inherits
    (the profile or the template library). Each move is ``{"commit", "sha", "at", "what",
    "changes"}``, *changes* each commit in the window that touched it, newest first, with its
    paths' blobs before and after (C1065: `_moved_since` compares content, so a put-back is no
    move).
    *reach* is the oldest commit time read when the read filled `INTENT_BOUND` (it may be
    truncated there), else None. One bounded `git log`, whatever the network's size.

    *only* (the device page) reads the SAME window and answers for that one device by a
    test on each commit's text, so the page and the list agree even where the window is
    truncated, with no work per device a commit names (a bulk intent change names them all)."""
    from modules.nsot import profile, templates_repo
    from modules.nsot import repo as R

    fmt = _RECORD + _FIELD.join(["%H", "%ct"])
    # Each path's blob before and after each commit (C1065), so a put-back is told apart from
    # a change in this same read: `--raw` with whole blob ids, renames as delete and add.
    rc, out, err = R.git(repo, "log", f"-n{INTENT_BOUND}", f"--since=@{int(floor)}",
                         f"--format={fmt}", "--raw", "--no-renames", "--no-abbrev", "--",
                         *_intent_paths())
    if rc != 0:
        return {"devices": {}, "network": None, "reach": None}, (
            err or out or "git log failed").strip()
    # `R.git` strips its output, and `str.strip` counts the separator as space: the first
    # record's leading one is gone, so empties are dropped rather than the first.
    records = [r for r in out.split(_RECORD) if r.strip("\n")]
    reach = None
    if len(records) >= INTENT_BOUND:
        reach = int(records[-1].partition("\n")[0].partition(_FIELD)[2] or 0)
    profile_line, library = f"\n{profile.PROFILE_REL}\n", f"\n{templates_repo.TEMPLATES_REL}/"
    mine = f"\nhost_vars/{only}.yml\n" if only is not None else ""
    devices, network = {}, None
    for record in records:
        head, _nl, body = record.strip("\n").partition("\n")
        sha, _sep, ct = head.partition(_FIELD)
        blobs = _raw_blobs(body)
        at, text = int(ct or 0), "\n" + "\n".join(blobs) + "\n"
        if profile_line in text or library in text:
            if network is None:
                network = {"commit": sha, "sha": sha[:7], "at": at, "changes": [],
                           "what": ("the network's monitoring profile" if profile_line in text
                                    else "the template library")}
            network["changes"].append(_change(sha, at, {
                p: b for p, b in blobs.items()
                if p == profile.PROFILE_REL or p.startswith(templates_repo.TEMPLATES_REL + "/")}))
        if only is None:
            for path in blobs:
                if path.startswith("host_vars/") and path.endswith(".yml"):
                    host = path[len("host_vars/"):-len(".yml")]
                    if host not in devices:
                        devices[host] = _own_move(host, sha, at)
                    devices[host]["changes"].append(_change(sha, at, {path: blobs[path]}))
        elif only and mine in text:
            if only not in devices:
                devices[only] = _own_move(only, sha, at)
            devices[only]["changes"].append(_change(
                sha, at, {f"host_vars/{only}.yml": blobs[f"host_vars/{only}.yml"]}))
    return {"devices": devices, "network": network, "reach": reach}, ""


def _raw_blobs(body: str) -> dict:
    """``{path: (blob before, blob after)}`` from one commit's `git log --raw` lines
    (``:<mode> <mode> <before> <after> <status>\t<path>``); an absent side is all zeros."""
    out = {}
    for line in body.splitlines():
        if not line.startswith(":"):
            continue
        meta, _tab, path = line.partition("\t")
        fields = meta.split()
        if path and len(fields) >= 4:
            out[path] = (fields[2], fields[3])
    return out


def _change(sha: str, at: int, blobs: dict) -> dict:
    return {"commit": sha, "at": at, "blobs": blobs}


def _moved_since(move: dict, m: dict, order: dict):
    """*move* when what it covers is different now from at measurement *m*, else None (C1065:
    an intent put back, or a template put back to the fingerprint measured, read "changed").
    Compared by content, from the commits after *m* in the one read (`_intent_moves`): each
    path's blob before the first of them against its blob after the newest. The move named is
    the newest of them; one with no commits after *m* has not moved."""
    if not move:
        return None
    after = [c for c in move.get("changes") or [] if _after(c, m, order)]
    if not after:
        return None
    first, now = {}, {}
    for c in after:                                   # newest first
        for path, (before, then) in c["blobs"].items():
            now.setdefault(path, then)
            first[path] = before
    if all(first[p] == now[p] for p in first):
        return None
    return dict(move, commit=after[0]["commit"], sha=after[0]["commit"][:7], at=after[0]["at"])


def _own_move(host: str, sha: str, at: int) -> dict:
    return {"commit": sha, "sha": sha[:7], "at": at, "changes": [],
            "what": f"its committed intent (host_vars/{host}.yml)"}


def _order(repo: str, floor: int) -> tuple:
    """``({full sha: place, newest first}, error)``: one `git rev-list` since *floor*, the
    order commits of one second cannot be told apart by (`ORDER_BOUND`)."""
    from modules.nsot import repo as R

    rc, out, err = R.git(repo, "rev-list", f"-n{ORDER_BOUND}", f"--since=@{int(floor)}",
                         "HEAD")
    if rc != 0:
        return {}, (err or out or "git rev-list failed").strip()
    return {sha: i for i, sha in enumerate(out.split())}, ""


def reads(repo: str, only: str = None) -> dict:
    """Everything `intent_state` decides from, for the whole network or for *only* (the
    device page), in a fixed number of git reads whatever the network's size: the golden
    history, the measurements, which devices have committed intent, and (when any device has
    been measured) what moved their intent since, in order."""
    history, gold_err, full = _golden_history(repo, only)
    measured, meas_err = last_measured(repo, only=only)
    with_intent, intent_err = _with_intent(repo, only)
    out = {"history": history, "history_full": full, "measured": measured,
           "error": gold_err or meas_err, "with_intent": with_intent,
           "intent_error": intent_err,
           "moves": {"devices": {}, "network": None, "reach": None}, "order": {},
           "moves_error": ""}
    ats = [v["at"] for v in history.values()] + [v["at"] for v in measured.values()]
    if ats and not out["error"]:
        floor = min(ats)
        out["moves"], moves_err = _intent_moves(repo, floor, only)
        out["order"], order_err = _order(repo, floor)
        out["moves_error"] = moves_err or order_err
    return out


#: `reads` as last read, by ``(repository, device or None)``: ``(head, answer)`` (C4643).
_HELD_READS = {}
_HELD_READS_LOCK = threading.Lock()
#: The most answers held at once (a network's list and each device page opened), cleared whole
#: past it: each is a few kilobytes and its order map at most `ORDER_BOUND` entries.
_HELD_READS_MOST = 256


def held_reads(repo: str, only: str = None) -> dict:
    """`reads`, held while *repo*'s HEAD is the commit it was read at, a copy for each caller:
    what the Devices list and a device page draw from (C4643). Every read `reads` makes is of
    committed history (`git log` and `git rev-list` from HEAD, `git ls-tree HEAD`), so at an
    unchanged head the held answer is the one a read now would give. On the NMAS host,
    2026-12-23, the five reads were 0.33 of a warm Devices page's 0.36 s; the head is one
    `git rev-parse`. An answer with an error is never held, a head that cannot be read holds
    nothing, and a test session reads every time (`attention_store.COMPUTE_ON_READ`, as the
    Incidents list holds). Display only: the heal's decision reads `reads` itself."""
    import copy

    from modules import attention_store
    from modules.nsot import repo as R

    if attention_store.COMPUTE_ON_READ:
        return reads(repo, only)
    at = R.head(repo)
    key = (repo, only)
    if at:
        with _HELD_READS_LOCK:
            kept = _HELD_READS.get(key)
        if kept is not None and kept[0] == at:
            return copy.deepcopy(kept[1])
    got = reads(repo, only)
    if at and not (got["error"] or got["intent_error"] or got["moves_error"]):
        with _HELD_READS_LOCK:
            if len(_HELD_READS) >= _HELD_READS_MOST:
                _HELD_READS.clear()
            _HELD_READS[key] = (at, copy.deepcopy(got))
    else:
        with _HELD_READS_LOCK:
            _HELD_READS.pop(key, None)
    return got


def newest_measurement(host: str, got: dict):
    """*host*'s newest MEASUREMENT in *got* (`reads`), or None: a save that read it, whether
    or not its golden moved. A golden commit the measurement log does not reach (before C89
    wrote `Intent-Match:`) is still a measurement, so the newer of the two counts."""
    h, m = got["history"].get(host), got["measured"].get(host)
    if h and (m is None or h["at"] > m["at"]):
        return {"at": h["at"], "sha": h["sha"], "commit": h["commit"], "source": h["source"],
                "how": SOURCE_WORDS.get(h["source"], h["source"].replace("_", " ") or "a save"),
                "changed": True, "baseline": False, "intent": h["intent"]}
    return m


def _after(a: dict, b: dict, order: dict) -> bool:
    """Whether commit *a* came after commit *b*: by their place in history where `_order`
    read both, else by commit time; a tie there is said as after (see `ORDER_BOUND`)."""
    if a["commit"] == b["commit"]:
        return False
    ia, ib = order.get(a["commit"]), order.get(b["commit"])
    if ia is not None and ib is not None:
        return ia < ib
    if ia is not None or ib is not None:
        return ia is not None                    # the one outside the window is the older
    return a["at"] >= b["at"]


def intent_state(host: str, got: dict, drift: dict = None, stale_after: float = None,
                 now: float = None) -> dict:
    """THE intent state of *host* (C532), from *got* (`reads`): what the Devices list draws
    in its row and the device page beside its live comparison. ``{"state", "words"}``, with
    ``"why"`` for the hover where there is one; `STATES` lists the states.

    The state its newest measurement recorded (`Intent-Match:`), only while nothing that
    measurement judged against has moved since: a commit after it to the device's intent,
    the monitoring profile or the template library makes it ``intent_moved``, naming what
    and when, because the recorded "departs" or "at intent" may no longer be true. With
    *drift*, the network's last drift run (the Devices list and the device page pass it), a
    device that run found differing from its saved config after the measurement is
    ``changed_since_measured`` (C1811), for the same reason. With *stale_after* (seconds;
    `stale_after()`), an "at intent" whose newest evidence (the measurement, or a later clean
    drift read) is older than that is ``at_intent_old``: drawn grey, never green, as what was
    true when it was last read (C1811's age half)."""
    if got["error"]:
        return {"state": "unknown", "words": "unknown: the history could not be read"}
    if got["intent_error"]:
        return {"state": "unknown", "words": "unknown",
                "why": f"committed intent could not be listed ({got['intent_error']})"}
    if host not in got["with_intent"]:
        return {"state": "no_intent", "words": "no intent"}
    m = newest_measurement(host, got)
    if m is None:
        return {"state": "no_golden", "words": (
            f"no saved config in the last {LOG_BOUND} saved config commits" if got["history_full"]
            else "no saved config")}
    recorded = dict(m["intent"])
    if got["moves_error"]:
        return {"state": "unknown", "words": "unknown",
                "why": (f"what moved its intent since it was measured could not be read "
                        f"({got['moves_error']}); it recorded {recorded['words']}")}
    order = got["order"]
    own = _moved_since(got["moves"]["devices"].get(host), m, order)
    network = _moved_since(got["moves"]["network"], m, order)
    move = (own if network is None or (own and _after(own, network, order))
            else network)
    if move and _after(move, m, order):
        return {"state": "intent_moved", "words": "intent changed since measured",
                "since": _iso(move["at"]), "recorded": recorded,
                "why": (f"{move['what']} changed in {move['sha']} at {_iso(move['at'])}, "
                        f"after its last measurement ({m['sha']}, {_iso(m['at'])}). Its "
                        "device page compares it now; a "
                        "capture or Save all configs measures it again")}
    reach = got["moves"]["reach"]
    if reach is not None and m["at"] <= reach:
        return {"state": "unknown", "words": "unknown",
                "why": (f"whether its intent changed since it was measured ({_iso(m['at'])}) "
                        f"is not established: the read of intent commits reaches back "
                        f"{INTENT_BOUND} commits, to {_iso(reach)}; it recorded "
                        f"{recorded['words']}")}
    found = _drifted_after(host, m, drift)
    if found:
        return {"state": "changed_since_measured", "words": "changed since measured",
                "since": _iso(found["read_at"]), "recorded": recorded,
                "why": (f"the drift check read it at {_iso(found['read_at'])} and found "
                        f"{found['lines']} against its saved config, after its last "
                        f"measurement ({m['sha']}, {_iso(m['at'])}). Its device page compares "
                        "it now; a capture or Save all configs measures it again")}
    if recorded.get("state") == "at_intent" and stale_after:
        seen, how = _newest_evidence(host, m, drift)
        if (time.time() if now is None else now) - seen > stale_after:
            return {"state": "at_intent_old", "words": "at intent when last read",
                    "since": _iso(seen), "recorded": recorded,
                    "why": (f"its newest evidence is {how} at {_iso(seen)}, older than 2.5 "
                            f"times the drift check's schedule ({stale_after / 2.5 / 3600:g} h), "
                            "so whether it still runs its intent is not established since; the "
                            "next drift check, a capture or Save all configs reads it again")}
    return recorded


def stale_after(list_name: str = "") -> float:
    """How old an "at intent" may be before it is drawn as old (C1811): 2.5 times the drift
    check's schedule, the read that would have found a change (CLAUDE.md's bounds from a
    measured time; no setting of its own): *list_name*'s own schedule (C1809), else the
    installation's."""
    from modules import drift_check
    if list_name:
        return 2.5 * float(drift_check.interval_for(list_name))
    return 2.5 * float(drift_check._get_interval())              # noqa: SLF001


def _newest_evidence(host: str, m: dict, drift) -> tuple:
    """``(epoch, words)``: the newest read that found *host* as measurement *m* recorded it,
    the measurement itself or a later drift read that found it unchanged from its saved
    config (its saved config being the one *m* judged)."""
    seen, how = float(m["at"]), "its last measurement"
    for d in (drift or {}).get("clean_devices") or []:
        if isinstance(d, dict) and d.get("hostname") == host:
            read_at = d.get("read_at")
            if isinstance(read_at, (int, float)) and read_at > seen:
                seen, how = float(read_at), "the drift check's read finding it unchanged"
    return seen, how


def _drifted_after(host: str, m: dict, drift) -> dict:
    """*host*'s entry in *drift* (the network's last drift run, `drift_check`'s
    ``last_result``) when that run read the device AFTER measurement *m* and found its running
    config differs from its saved one (C1811): what was measured may no longer be what runs.
    A capture after the read takes the change in, so a read before *m* says nothing. An entry
    without its read time (a run before C2319) is not dated, so it claims nothing."""
    for d in (drift or {}).get("drifted_devices") or []:
        if not isinstance(d, dict) or d.get("hostname") != host:
            continue
        read_at = d.get("read_at")
        if isinstance(read_at, (int, float)) and read_at > m["at"]:
            return {"read_at": read_at,
                    "lines": (f"{W.counted(d['changed_lines'], 'changed line')}" if "changed_lines" in d
                              else "a difference")}
    return {}


def _status(reach: dict, ip: str) -> dict:
    row = ((reach or {}).get("devices") or {}).get(ip)
    if reach is None or not row:
        return {"state": "unknown", "words": "not probed yet"}
    return ({"state": "ok", "words": "Reachable"} if row.get("answering") else
            {"state": "danger", "words": "Not reachable", "since": row.get("since")})


def status_of(reach: dict, ip: str, host: str, planned_ctx: dict, list_name: str,
              now: float) -> dict:
    """A device's status as Devices draws it: the reachability reader's word (`_status`), or,
    under a planned operation (board PS, `planned_state.state`), that operation, amber while
    it is planned and red past it. Home's Devices up tile counts the same (the UX fork's step
    5b, C4452: one status, two pages)."""
    from modules import planned_state as PS

    status = _status(reach, ip)
    planned = PS.state(planned_ctx, host, list_name,
                       ((reach or {}).get("devices") or {}).get(ip), now)
    if planned:
        status = {"state": "warn" if planned["level"] == "plan" else "danger",
                  "words": planned["short"], "title": planned["title"],
                  "link": planned["link"], "href": planned.get("href") or "", "since": None}
    return status


def _iso(ts) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)) if ts else ""


STATES = ("at_intent", "departs", "intent_moved", "changed_since_measured", "at_intent_old",
          "unrecorded", "no_intent", "no_golden", "pending", "unknown")


#: The Startup column (C593, board A: "Startup is the hourly startup check's last reading").
#: The check compares the `username` lines only, so the words say ACCOUNTS: "saved" would
#: claim the whole startup config matches running, which nothing measures.
STARTUP_WORDS = {
    "persisted": ("accounts saved", "the hourly check found every username line of the running "
                                    "config in startup; it compares accounts only"),
    "not_persisted": ("accounts not saved", "the hourly check found a username line of the "
                                            "running config missing from startup: a reload "
                                            "would boot without it"),
    "unknown": ("unknown", "the hourly check could not read it"),
}
STARTUP_NEVER = {"state": "never", "words": "not checked",
                 "why": "the hourly startup check has not recorded this device"}


def _startup_states(list_name: str, errors: list) -> dict:
    """``{hostname: {"state", "words", "why"}}`` from the hourly startup check's ONE stored
    record; an unreadable record is said in *errors*, never drawn as "not checked"."""
    from modules.nsot import startup_check

    try:
        results = startup_check.read_results() or {}
    except (OSError, ValueError) as exc:
        errors.append(f"the startup check's record could not be read ({exc}): Startup is "
                      "unknown")
        return {}
    at = results.get("at")
    out = {}
    for d in results.get("devices") or []:
        if d.get("list") != list_name:
            continue
        words, why = STARTUP_WORDS.get(d.get("state"), STARTUP_WORDS["unknown"])
        out[d.get("device")] = {"state": d.get("state", "unknown"), "words": words,
                                "why": why + (f": {d['detail']}" if d.get("detail") else ""),
                                "at": _iso(at) if at else ""}
    return out


def listing(ref, *, q: str = "", state: str = "", platform: str = "", now: float = None) -> dict:
    """The list as the page draws it, filtered by *q* (a substring of the name
    or address), *state* (one of `STATES`) and *platform*."""
    from modules.device import load_saved_devices
    from modules.device_page import _cached
    from modules.nsot import manifest
    from modules.nsot.platform import platform_for_device

    now = now or time.time()
    errors = []
    try:
        inventory = list(load_saved_devices(ref.csv_path))
    except Exception as exc:                      # noqa: BLE001
        return {"list": ref.name, "error": f"the inventory could not be read: {exc}",
                "rows": [], "total": 0, "platforms": [], "counts": {}}
    got = held_reads(ref.repo_dir)
    history, hist_err = got["history"], got["error"]
    if hist_err:
        errors.append(f"the saved config history could not be read ({hist_err}): intent states and "
                      "measurement ages are unknown")
    if got["intent_error"]:
        errors.append(f"committed intent could not be listed ({got['intent_error']})")
    if got["moves_error"]:
        errors.append(f"what moved intent since each measurement could not be read "
                      f"({got['moves_error']}): intent states are unknown")
    # C1811: the network's last drift run, ONE read of its record, each row then answered
    # from it (the device page's own reader).
    from modules.device_page import _drift_last
    drift = _drift_last(ref)
    if drift.get("_error"):
        errors.append(f"{drift['_error']}: whether a device changed since it was measured "
                      "is unknown")
        drift = {}
    stale = stale_after(ref.name)
    reach, _at, _why = _cached("reachability")
    try:
        pending = manifest.pending_devices(ref.repo_dir)
    except Exception as exc:                      # noqa: BLE001
        pending = []
        errors.append(f"pending onboardings could not be read ({exc})")

    # Drained, MEASURED (modules/drained.py, C551): what the drained reader holds for the whole
    # network, one read of its store, never measured on the request (C3166).
    from modules import drained as _drained
    try:
        drained_held = _drained.held(ref.name)
        if drained_held["error"] and not drained_held["at"]:
            raise RuntimeError(drained_held["error"])
        drained_now = drained_held["verdicts"]
        if drained_held["error"]:
            # The instant as recorded: the notice draws it in the viewer's zone (`times`, C3290).
            errors.append(f"the newest drained measurement failed ({drained_held['error']}): "
                          f"Drained is as measured at {drained_held['at']}")
    except Exception as exc:                      # noqa: BLE001
        drained_held, drained_now = {"at": ""}, {}
        errors.append(f"whether a device is drained could not be measured ({exc})")
    # The instant as measured: the badge's hover says it in the viewer's zone (C3290).
    drained_at = (f"; measured {drained_held['at']}" if drained_held.get("at") else "")

    startup = _startup_states(ref.name, errors)
    # A device under a planned operation (board PS): ONE read of the network's holds and
    # windows, each row then answered from it.
    from modules import planned_state as PS
    planned_ctx = PS.read(ref.name, now)
    if planned_ctx["error"]:
        errors.append(f"which devices are under a planned operation is unknown: "
                      f"{planned_ctx['error']}")

    rows = []
    for dev in inventory:
        host = dev.get("hostname", "")
        h = history.get(host)
        m = newest_measurement(host, got)
        intent = intent_state(host, got, drift, stale, now)    # THE state, the page's too
        status = status_of(reach, dev.get("ip", ""), host, planned_ctx, ref.name, now)
        if dev.get("_login"):
            # C2607: listed by NetBox, unreadable by Mercury: the state, never a probe's
            # answer (no session is opened to it); its words on hover.
            status = {"state": "warn", "words": "No login", "title": dev["_login"],
                      "since": None}
        rows.append({"name": host, "pending": False, "status": status,
                     "address": dev.get("ip", ""), "platform": platform_for_device(dev) or "",
                     "role": dev.get("role", ""), "intent": intent,
                     "startup": startup.get(host) or STARTUP_NEVER,
                     "drained": (_drained.words(drained_now[host]) + "; " + _drained.HOVER
                                 + drained_at if host in drained_now
                                 else ""),
                     "measured": (measured_of(host, m, drift) if m and not hist_err
                                  else None),
                     "golden_changed": ({"at": h["at"], "iso": _iso(h["at"]), "sha": h["sha"]}
                                        if h and not hist_err else None)})
    # Where each pending device has got to, as its page reads it (C1477): the
    # onboarding-progress reader's stored value, ONE read for every pending row (its ZTP stage
    # and its probe's answer), never the manifest's creation state; the value's age is drawn.
    from modules.readers import onboarding_progress as OP

    progress, progress_at, progress_why = (OP.stored_network(ref.name) if pending
                                           else ({}, "", ""))
    for p in pending:
        way = {"ztp": "ZTP", "dhcp": "DHCP"}.get(p.get("address_source"), "")
        words, why = OP.row_words(progress.get(p.get("name", "")), p.get("onboarded_at", ""))
        if progress_why:
            words, why = "pending: not read yet", progress_why
        rows.append({"name": p.get("name", ""), "pending": True,
                     "status": {"state": "warn", "words": "Pending onboarding"},
                     "address": p.get("mgmt_ip") or (
                         f"awaiting {way or 'DHCP'} ({p['reserved_address']})"
                         if p.get("reserved_address") else "no address recorded"),
                     "platform": "", "role": "", "measured": None, "golden_changed": None,
                     "startup": {"state": "none", "words": "none", "why": "not onboarded yet"},
                     "drained": "", "intent": {"state": "pending", "words": words, "why": why},
                     "progress": {"at": progress_at} if progress_at else None})

    total = len(rows)
    counts = {s: sum(1 for r in rows if r["intent"]["state"] == s) for s in STATES}
    platforms = sorted({r["platform"] for r in rows if r["platform"]})
    q = (q or "").strip().lower()
    shown = [r for r in rows
             if (not q or q in r["name"].lower() or q in (r["address"] or "").lower())
             and (not state or r["intent"]["state"] == state)
             and (not platform or r["platform"] == platform)]
    rank(shown)
    return {"list": ref.name, "error": "; ".join(errors), "rows": shown, "total": total,
            "managed": len(inventory),
            # C1880: an empty NetBox inventory not yet read (or whose read failed) is unread,
            # never "no devices yet"; asked only of an empty list.
            "unread": "" if inventory else _netbox_unread(ref.name),
            "counts": counts, "platforms": platforms, "q": q, "state": state,
            "platform": platform, "bound": LOG_BOUND,
            # Asked only of an empty list, whose sentence counts them; else the part below the
            # list loads them itself (`v2.devices_reported`), so the list never waits on it.
            **(_empty_counts(ref.name) if not total else {"reported": 0, "adopted": 0})}


#: The order a sorted column puts its values in, those needing a look first (C704).
STATUS_ORDER = ("danger", "warn", "planned", "unknown", "ok")
INTENT_ORDER = ("departs", "changed_since_measured", "intent_moved", "unknown", "unrecorded",
                "no_intent", "no_golden", "pending", "at_intent_old", "at_intent")
STARTUP_ORDER = ("not_persisted", "unknown", "never", "none", "persisted")


_DIGITS = re.compile(r"(\d+)")


def _natural(text: str) -> tuple:
    """*text* in the order a person reads names: a2 before a10."""
    return tuple([(0, int(p), "") if p.isdigit() else (1, 0, p)
                  for p in _DIGITS.split((text or "").lower()) if p])


def _address_key(text: str) -> tuple:
    """An address in numeric order, IPv4 before IPv6 and each by its value; anything that is
    not one address (a pending row's "awaiting DHCP (…)") after them, by its words. Parsed by
    `socket.inet_pton`, one call a family: the list ranks every row on every draw."""
    text = (text or "").strip()
    for family, version in ((socket.AF_INET, 4), (socket.AF_INET6, 6)):
        try:
            return (0, version, int.from_bytes(socket.inet_pton(family, text), "big"), "")
        except OSError:
            pass
    return (1, 0, 0, text.lower())


#: The Devices table's sortable columns, in its `data-col` order (C704).
SORT_COLUMNS = ("name", "status", "address", "platform", "intent", "startup", "measured")
_STATUS_PLACE = {s: n for n, s in enumerate(STATUS_ORDER)}
_INTENT_PLACE = {s: n for n, s in enumerate(INTENT_ORDER)}
_STARTUP_PLACE = {s: n for n, s in enumerate(STARTUP_ORDER)}


def _keys(r: dict) -> tuple:
    """*r*'s key in each of `SORT_COLUMNS`, built once (C704): a state's place in its order,
    those needing a look first and an unknown one after them, ties by name."""
    name = _natural(r.get("name", ""))
    platform = r.get("platform") or ""
    return (name,
            (_STATUS_PLACE.get((r.get("status") or {}).get("state"), len(STATUS_ORDER)), name),
            _address_key(r.get("address", "")),
            (not platform, platform.lower()),
            (_INTENT_PLACE.get((r.get("intent") or {}).get("state"), len(INTENT_ORDER)), name),
            (_STARTUP_PLACE.get((r.get("startup") or {}).get("state"), len(STARTUP_ORDER)),
             name),
            (r.get("measured") or {}).get("at") or 0)


def rank(rows: list) -> None:
    """Give each row its place in every sortable column (C704: ``row["sort"]``, the column's
    name to its 0-based position), so the page's sortable table (`nmas_v2.js`, as the Fixes
    list sorts) orders the drawn rows numerically by a key computed here: names naturally,
    addresses by value, IPv4 and IPv6 alike, states with those needing a look first. Ties keep
    the list's order. Each row's keys are built once and each column sorted as (key, index)
    pairs, so no function runs per comparison."""
    keys = [_keys(r) for r in rows]
    places = [[0] * len(SORT_COLUMNS) for _ in rows]
    for c in range(len(SORT_COLUMNS)):
        for n, (_key, i) in enumerate(sorted([(k[c], i) for i, k in enumerate(keys)])):
            places[i][c] = n
    for r, got in zip(rows, places):
        r["sort"] = dict(zip(SORT_COLUMNS, got))


def _netbox_unread(network: str) -> str:
    """Why *network*'s empty inventory is unread (`device.netbox_unread`), or ``""``: a local
    list, or a NetBox inventory read and empty. The cache alone: no NetBox I/O, and it starts
    no refresh (`load_saved_devices` started the one the list needs)."""
    from modules.inventory.source_config import is_netbox_sourced
    if not is_netbox_sourced(network):
        return ""
    from modules.device import netbox_unread
    from modules.inventory import read_state
    return netbox_unread(read_state(network))


def _empty_counts(network: str) -> dict:
    """What an empty list's sentence counts (C1989): the switches its controllers report, and
    the OpenFlow switches NetBox marks that Mercury reads through a controller only."""
    got = reported(network)
    return {"reported": len(got["rows"]), "adopted": len(got["adopted"]["rows"])}


def reported(network: str) -> dict:
    """The switches *network*'s controllers report and no device here is (C1989;
    `sdn_switches_page.not_adopted`), and under ``adopted`` the switches NetBox marks for
    OpenFlow that are not devices here (part 3; `sdn_switches_page.not_devices`): a wrong store
    is its ``error``, never an empty answer."""
    from modules import sdn_switches_page
    try:
        got = sdn_switches_page.not_adopted(network)
    except Exception as exc:                      # noqa: BLE001 - said where it is drawn
        log.warning("devices: %s's controllers' switches could not be read: %s", network, exc)
        got = {"at": "", "rows": [], "error": f"{type(exc).__name__}: {exc}"}
    try:
        got["adopted"] = sdn_switches_page.not_devices(network)
    except Exception as exc:                      # noqa: BLE001 - said where it is drawn
        log.warning("devices: %s's OpenFlow switches could not be read: %s", network, exc)
        got["adopted"] = {"rows": [], "waiting": "", "error": f"{type(exc).__name__}: {exc}"}
    return got


def _devices(n: int) -> str:
    return f"{n} device{'' if n == 1 else 's'}"


def sentence(d: dict) -> dict:
    """The Devices list's one sentence (the operator's GUI pick, 2026-11-25: C; Stage 5 step 6),
    from the rows the list draws under it: ``{"lead", "rest"}``. The lead names the devices that
    need a look (not answering, then differing from their intent); the rest counts the others
    by what keeps them from "answers and runs its intent" (under an operation, waiting to be
    onboarded, not probed yet, intent changed since measured). Only when every row answers
    and is at its intent does it say so. A search or filter says it speaks of the rows shown.
    Empty for an unreadable list or no row."""
    rows = d.get("rows") or []
    if d.get("error") or not rows:
        return {}

    def status(r):
        return (r.get("status") or {}).get("state")

    def intent(r):
        return (r.get("intent") or {}).get("state")
    down = [r["name"] for r in rows if status(r) == "danger"]
    differ = [r["name"] for r in rows if intent(r) == "departs" and status(r) != "danger"]
    shown = "" if len(rows) == d.get("total") else f"Of the {len(rows)} shown, "
    look = []
    if down:
        look.append(f"{_devices(len(down))} not answering ({series(down, 3)})")
    if differ:
        look.append(f"{_devices(len(differ))} differing from {'its' if len(differ) == 1 else 'their'}"
                    f" intent ({series(differ, 3)})")
    counted = []
    for state, words in (("planned", "under an operation"), ("warn", "waiting to be onboarded"),
                         ("unknown", "not probed yet")):
        n = sum(1 for r in rows if status(r) == state)
        if n:
            counted.append(f"{n} {words}")
    moved = sum(1 for r in rows if intent(r) == "intent_moved" and status(r) != "danger")
    if moved:
        counted.append(f"{moved} with intent changed since measured")
    changed = sum(1 for r in rows if intent(r) == "changed_since_measured"
                  and status(r) != "danger")
    if changed:
        counted.append(f"{changed} changed on the device since measured")
    old = sum(1 for r in rows if intent(r) == "at_intent_old" and status(r) != "danger")
    if old:
        counted.append(f"{old} at intent when last read, not read since")
    if look:
        lead = shown + " and ".join(look) + "."
        rest = ("Besides: " + ", ".join(counted) + ".") if counted else ""
    elif counted:
        lead = shown + "nothing known to be wrong."
        rest = ", ".join(counted)
        rest = rest[:1].upper() + rest[1:] + "."
    elif all(status(r) == "ok" and intent(r) == "at_intent" for r in rows):
        lead = shown + f"All {_devices(len(rows))} answer and run their intent."
        rest = ""
    else:
        lead, rest = shown + "nothing known to be wrong.", ""
    return {"lead": lead[:1].upper() + lead[1:], "rest": rest}


#: Past this many rows the list is drawn grouped (C450, board devices-at-scale A; CLAUDE.md
#: "Built for large fleets"): a summary by outcome, the groups needing a look open while they
#: stay within it, the rest closed. At or under it the list is one table, as before.
GROUP_OVER = 50

#: The groups, in the sentence's order, each device in the first that holds it: its key, and
#: its words for one device and for several.
GROUPS = (("down", "not answering", "not answering"),
          ("departs", "differing from its intent", "differing from their intent"),
          ("planned", "under an operation", "under an operation"),
          ("warn", "waiting to be onboarded", "waiting to be onboarded"),
          ("unknown", "not probed yet", "not probed yet"),
          ("intent_moved", "with intent changed since measured",
           "with intent changed since measured"),
          ("changed_since_measured", "changed on the device since measured",
           "changed on the device since measured"),
          ("at_intent_old", "at intent when last read, not read since",
           "at intent when last read, not read since"))

#: The groups opened while they fit: the ones the sentence's lead names.
LOOK = ("down", "departs")


def category(r: dict) -> str:
    """The one group row *r* sits in (C450): the first of GROUPS that holds it, else
    "rest". Not answering comes before everything, then differing from its intent, then
    the status the sentence counts, then the intent ones."""
    status = (r.get("status") or {}).get("state")
    intent = (r.get("intent") or {}).get("state")
    if status == "danger":
        return "down"
    if intent == "departs":
        return "departs"
    if status in ("planned", "warn", "unknown"):
        return status
    if intent in ("intent_moved", "changed_since_measured", "at_intent_old"):
        return intent
    return "rest"


def groups(d: dict) -> list:
    """The Devices list's groups (C450, board devices-at-scale): ``[]`` for an unreadable
    list or GROUP_OVER rows or fewer (drawn as one table), else one ``{"key", "words",
    "rows", "open"}`` per group holding a row, in GROUPS' order and "rest" last. The
    headings count each row once, standing in for the sentence. A LOOK group opens while
    the open rows stay within GROUP_OVER, so the page never draws one long list; every
    other group is closed."""
    rows = d.get("rows") or []
    if d.get("error") or len(rows) <= GROUP_OVER:
        return []
    held = {}
    for r in rows:
        held.setdefault(category(r), []).append(r)
    out, drawn = [], 0
    for key, one, many in GROUPS:
        got = held.get(key)
        if not got:
            continue
        show = key in LOOK and drawn + len(got) <= GROUP_OVER
        drawn += len(got) if show else 0
        out.append({"key": key, "words": f"{len(got)} {one if len(got) == 1 else many}",
                    "rows": got, "open": show})
    rest = held.get("rest")
    if rest:
        every = all((r.get("status") or {}).get("state") == "ok"
                    and (r.get("intent") or {}).get("state") == "at_intent" for r in rest)
        words = ("answer and run their intent" if len(rest) > 1 else "answers and runs its intent") \
            if every else "with nothing known to be wrong"
        out.append({"key": "rest", "words": f"{len(rest)} {words}", "rows": rest, "open": False})
    return out


def matching(ref, values):
    """The devices an action on Devices' selection names when the selection is ALL MATCHING
    (the operator's walk, 2026-10-18, B): None unless *values* (a request's) carry
    ``match=1``; then every device of *ref* the list shows under the search and filters they
    carry that can be ticked (a pending onboarding cannot), resolved HERE from the same
    `listing` the page drew. A ``device`` sent beside ``match`` is never read, so the page's
    names neither widen nor narrow it, and a selection of 900 never travels as 900 names."""
    if (values.get("match") or "") != "1":
        return None
    got = listing(ref, q=values.get("q", ""), state=values.get("state", ""),
                  platform=values.get("platform", ""))
    return [r["name"] for r in got["rows"] if not r["pending"] and r["name"]]
