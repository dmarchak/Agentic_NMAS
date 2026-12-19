"""What opened near a fix after it ran (C3107): whether a fix that passed its own verify was
followed by a new problem on its device or on a device cabled to it.

A fix's verify asks whether the problem it was run for is gone. It says nothing of a problem
the fix made beside it: a port brought back that loops, a neighbour's session lost. This read
answers that from two records kept already, the network's incidents and its committed intent,
each time it is asked; it keeps nothing, asks no device and decides nothing by itself.

Read by the incident's Fixed card (`fixit.section`), and by the save of a fix
(`nsot.saved_plans.save_fix`), which refuses to make a fix Automatic while a problem that
opened after its verified run is still open, and by an Automatic fix before it runs by itself
again (`nsot.saved_plans.fire`), which then waits for a person.
"""
import logging
import time

log = logging.getLogger(__name__)

#: How long after a fix a new problem near it is put beside it, in seconds: about 2.5 times the
#: 250 s a silent device's alert was measured to take at its longest to follow its cause
#: (C2869), so the slowest alert of a problem the fix made still falls inside it.
WATCH_S = 600
#: The new problems named; the rest are counted.
NAMED = 3


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _devices(inc: dict) -> set:
    return {d for d in [inc.get("device")] + [m.get("device") for m in inc.get("attached") or []
                                              if isinstance(m, dict)] if d}


def _began(inc: dict) -> float:
    """When *inc* began to stand: its last reopening (`incidents.reopened_at`), else its
    opening; 0.0 when neither is kept."""
    from modules.heal import incidents

    try:
        return incidents.reopened_at(inc) or float(inc.get("opened_epoch") or 0)
    except (TypeError, ValueError):
        return 0.0


def read(network: str, device: str, started, finished, *, incident: str = "",
         now: float = None) -> dict:
    """What opened on *device* or a device cabled to it from the fix's start (*started*) until
    `WATCH_S` after its end (*finished*), both epoch seconds, *incident* (the one it fixed)
    left out: ``{"state", "until", "why", "new", "more", "open"}``. *state*:

    - ``none``: no times to ask about (a record from before they were kept);
    - ``new``: something opened. *new* names each, newest last, at most `NAMED` (*more* counts
      the rest): ``{"incident", "device", "at", "words", "open", "href"}``; *open* counts those
      still open;
    - ``watching``: nothing so far, and the window runs until *until*;
    - ``clear``: nothing, and the window is over;
    - ``unreadable``, with *why*: the incidents, or the committed intent that says which device
      is cabled to which, could not be read. Never read as nothing.

    Intent is read only when another device's incident falls inside the window, so a page with
    none costs one read of the incidents."""
    from modules import neighbours
    from modules.heal import incidents

    now = time.time() if now is None else float(now)
    out = {"state": "none", "until": "", "why": "", "new": [], "more": 0, "open": 0}
    if not device or not finished:
        return out
    began, end = float(started or finished), float(finished) + WATCH_S
    out["until"] = _iso(end)
    got = incidents.read(network)
    if got["state"] == "unreadable":
        return dict(out, state="unreadable", why=got["error"])
    inside = [i for i in got["incidents"] if i.get("id") != incident
              and began <= _began(i) <= end]
    near, why = {device}, ""
    if any(device not in _devices(i) for i in inside):
        far, why = neighbours.restart_far_ends(network, [device])
        near |= {d for d, _port in far or []}
    found = [i for i in inside if _devices(i) & near]
    if not found:
        if why:
            return dict(out, state="unreadable", why=(
                f"{len(inside)} incident(s) opened on other devices after it, and which of them "
                f"is cabled to {device} could not be read: {why}"))
        return dict(out, state="watching" if now < end else "clear")
    found.sort(key=_began)
    new = [_row(network, i, near) for i in found]
    return dict(out, state="new", new=new[:NAMED], more=max(0, len(new) - NAMED),
                open=sum(1 for n in new if n["open"]))


def _row(network: str, inc: dict, near: set) -> dict:
    from modules.heal import incidents

    trig = [t for t in inc.get("triggers") or [] if isinstance(t, dict)]
    device = inc.get("device") if inc.get("device") in near else sorted(_devices(inc) & near)[0]
    return {"incident": inc.get("id") or "", "device": device, "at": _iso(_began(inc)),
            "words": str((trig[0] if trig else {}).get("words") or "a problem")[:200],
            "open": inc.get("state") in incidents.OPEN_STATES,
            "href": incidents.incident_href(network, inc.get("id") or "", device=device)}


def of_run(network: str, rec: dict, *, incident: str = "", now: float = None) -> dict:
    """`read` for the run record *rec*: its device, its start and its end."""
    from modules.nsot import run_links

    rec = rec if isinstance(rec, dict) else {}
    return read(network, rec.get("device") or "", run_links.epoch(rec.get("started_at")),
                run_links.epoch(rec.get("finished_at")), incident=incident, now=now)


def hold_words(got: dict) -> str:
    """Why a fix does not run by itself on this run's evidence (*got*, `read`'s answer), or
    ``""``: a problem that opened near it after the run is still open, or whether one did could
    not be read. What is held is the caller's to say."""
    if got.get("state") == "unreadable":
        return ("whether a new problem opened near this fix after it ran could not be read "
                f"({got['why']})")
    if not got.get("open"):
        return ""
    n = next((n for n in got["new"] if n["open"]), None)
    many = got["open"] != 1
    return (f"{got['open']} problem{'s' if many else ''} that opened on its device or a "
            f"neighbour after this fix ran {'are' if many else 'is'} still open"
            + (f": {n['device']}, {n['words']}" if n else ""))
