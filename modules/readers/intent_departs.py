"""Which devices did their newest measurement read departing from their committed intent? A
reader job (C1822).

**What it answers.** A capture that takes in a change made outside Mercury leaves the device
departing from its intent, while the drift check, which compares the device with that saved
config, finds nothing: until this reader, only the device page and the Devices list said it.
Each cycle judges every network's devices by the Devices list's own intent state
(`device_list.intent_state`, C532) and keeps the departing ones, with their measurement (how,
when, which commit) and what departs; Needs attention raises a row for each
(`attention.intent_departs_source`) until a measurement reads the device at its intent or its
intent is changed to what it runs.

**Nothing is said twice.** The network's last drift run is judged with it, so a device that run
read changed after its measurement is "changed since measured" and its drift row says it; a
device on an open self-healing incident is that incident's row, and is kept here only as a
count. A state the measurement no longer vouches for (intent moved since, unknown) is not a
departure: the device page and the Devices list say those.

**Why a reader, and its cost.** Needs attention cannot judge every device per request
(CLAUDE.md, enterprise scale: C1822's first build cost about 31 Python calls a device on the
landing page, tests/test_scale.py). Each cycle costs the Devices list's own fixed number of git
reads per network (`device_list.reads`), one read of its drift record and one of its incident
store, whatever the network's size; the judging is in this job, never in a request.
"""

from modules import reader_job

NAME = "intent-departs"
INTERVAL_SECONDS = 300


def judge(list_name: str) -> dict:
    """``{"with_intent", "departing": [{"device", "at", "sha", "how", "why"}], "on_incident",
    "drift_error", "incidents_error"}`` for *list_name*. Raises when its history cannot be
    read, so the failure is said, never an empty list."""
    import time

    from modules import device_list as DL
    from modules.device_page import _drift_last
    from modules.heal import incidents as INC
    from modules.nsot import listref

    ref = listref.resolve(list_name)
    got = DL.reads(ref.repo_dir)
    if got.get("error") or got.get("intent_error"):
        raise RuntimeError(got.get("error") or got.get("intent_error"))
    drift = _drift_last(ref)
    drift_error = drift.get("_error") or ""
    try:
        incidents = INC.read(ref.name).get("incidents") or []
        incidents_error = ""
    except Exception as exc:                            # noqa: BLE001 - kept with the value
        # Unread, a departure is said, perhaps beside an incident's row: twice is better than
        # never; the source says the store could not be read.
        incidents, incidents_error = [], f"{type(exc).__name__}: {exc}"
    open_on = {i.get("device") for i in incidents if i.get("state") in INC.OPEN_STATES}
    departing, on_incident = [], []
    for host in sorted(got.get("with_intent") or ()):
        st = DL.intent_state(host, got, drift={} if drift_error else drift)
        if st.get("state") != "departs":
            continue
        if host in open_on:
            on_incident.append(host)
            continue
        m = DL.newest_measurement(host, got) or {}
        departing.append({
            "device": host,
            "at": (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(m["at"]))
                   if m.get("at") else ""),
            "sha": m.get("sha") or "", "how": m.get("how") or "",
            "why": st.get("why") or st.get("words") or ""})
    return {"with_intent": len(got.get("with_intent") or ()), "departing": departing,
            "on_incident": on_incident, "drift_error": drift_error,
            "incidents_error": incidents_error}


def read(lists=None) -> dict:
    """``{"lists": {id: judge(...) or {"error"}}}`` for every registered network, keyed by
    `listref.network_id` (C1903), read through `listref.keyed`."""
    from modules.device import get_device_lists
    from modules.nsot import listref

    names = lists if lists is not None else [d["name"] for d in get_device_lists()]
    if not names:
        raise ValueError("no device lists are registered, so no device can be judged")
    out = {}
    for name in names:
        try:
            out[listref.network_id(name)] = judge(name)
        except Exception as exc:                     # noqa: BLE001 - said per network
            out[listref.network_id(name)] = {"error": f"{type(exc).__name__}: {exc}"}
    return {"lists": out}


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what="which devices their newest measurement read departing from their committed intent, "
         "where no drift row or self-healing incident already says it",
    endpoints=("each list's config repository: the saved config and measurement history and "
               "the committed intent the Devices list reads (a fixed number of git reads)",
               "each list's last drift run and its self-healing incidents"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("the answer moves with a saved config, an intent or template commit, a "
                    "drift run or a self-healing decision, each of which wakes it at once "
                    "(reader_wakes); five minutes keeps a commit made outside Mercury from "
                    "waiting long, at the Devices list's fixed cost per network"),
    read=read,
    invalidates=("intent",),
    remedy="Read the error above: it names the network and what git answered",
    window="each network's repository at HEAD, its last drift run and its open incidents, "
           "at the read",
))
