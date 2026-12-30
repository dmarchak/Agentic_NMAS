"""Integration health as a reader job: the fourth instance of
modules/reader_job.py, consumed by the status bar on every page AND by Needs
attention (the operator's question, decided 2026-09-28).

**One producer, two consumers.** "Prometheus is unreachable" is a Needs
attention row with a cause and an action, and the status bar is a colour
drawn from the SAME stored value. Built as a tenth source, the bar would
have probed every integration on every page load (the section 0a shape job
health left) and been a second answer to one question.

**A check stays live** (rule 11): the Settings panel's per-integration Test
button is a person asking NOW, and keeps calling `test_connection()`
directly. Only the strip and the bar, which describe, read this value.

**The probes run in parallel**, so a read is bounded by the slowest single
integration (its 5 s timeout and two retries, about 16 s) rather than by
their sum, which with every integration down would outlast the interval.

An integration left unconfigured is a STATE, not a fault: stored as
`not_configured`, never a row. Where its emptiness switches a guard off,
job health's `unset_guard` row already says so.
"""

import logging
import time
from concurrent.futures import ThreadPoolExecutor

from modules import reader_job

log = logging.getLogger(__name__)

INTERVAL_SECONDS = 60

def _groups_of(reg) -> dict:
    """``{integration name: the settings group it reads}`` for the registered integrations a
    network chooses for; a group's integration is the one its card's Test asks
    (`settings_page.integration_for`)."""
    from modules.settings_page import integration_for
    from modules.settings_scope import network_groups

    out = {}
    for group in network_groups():
        cls = integration_for(group)
        if cls is not None and cls.name in reg:
            out[cls.name] = group
    return out


def group_of(name: str):
    """The settings group integration *name* reads, or None when no network chooses for it."""
    return _groups_of({name}).get(name)


def item_for(value: dict, name: str, group: str, list_name: str):
    """The probe's answer for integration *name* as network *list_name* reads it: Default's
    (``integrations``) when the network reads Default's configuration of settings group
    *group* (or *group* is None: no network chooses for it), else the network's own
    (``configs``), never Default's for another network's (C972); None when none was probed
    or the network declared it not applicable. An unreadable list store raises
    (`integration_groups.group_id`)."""
    from modules import integration_groups as IG

    gid = IG.group_id(group, list_name) if group else IG.DEFAULT_GROUP
    if gid is None:
        return None
    if gid == IG.DEFAULT_GROUP:
        return next((i for i in value.get("integrations") or [] if i.get("name") == name), None)
    return ((value.get("configs") or {}).get(name) or {}).get(gid)


def _default_values(groups_of: dict) -> dict:
    """``{integration name: fingerprint}`` of Default's configuration as it is probed
    (`integration_groups.fingerprint`); one that cannot be read is left out, so its answer
    is not claimed for any values."""
    from modules import integration_groups as IG
    from modules.list_settings import DEFAULT_LIST

    out = {}
    for name, group in groups_of.items():
        try:
            out[name] = IG.fingerprint(group, DEFAULT_LIST)
        except Exception:                               # noqa: BLE001 - left unclaimed
            log.warning("integrations: Default's %s values could not be read", group)
    return out


def _own_configs(groups_of: dict) -> tuple:
    """``([(name, configuration id, the network whose client reads it, fingerprint)],
    error)``: every network's own configuration of a registered integration, Default's left
    out (it is `integrations`' own), each distinct configuration once
    (`integration_groups.groups`), so Settings' cards say whether each network's integration
    works from this one stored value (the UX fork's step 11b), and for which values. An
    unreadable network store fails the listing, said, never a guess."""
    from modules import integration_groups as IG

    out = []
    try:
        for name, group in groups_of.items():
            for g in IG.groups((group,)):
                if g["id"] != IG.DEFAULT_GROUP:
                    out.append((name, g["id"], g["list"], IG.fingerprint(group, g["list"])))
    except Exception as exc:                            # noqa: BLE001 - said in the value
        return [], (f"each network's own configurations could not be listed "
                    f"({type(exc).__name__}: {exc})")
    return out, ""


def _probe(name, cls, list_name: str = "") -> dict:
    t0 = time.monotonic()
    try:
        st = (cls(list_name=list_name) if list_name else cls()).status()
    except Exception as exc:                            # noqa: BLE001
        st = {"state": "down", "label": getattr(cls, "label", name),
              "message": f"the probe raised {type(exc).__name__}: {exc}"}
    try:
        from modules.redact import redact_text
        message = redact_text(str(st.get("message") or ""))
    except Exception:                                   # noqa: BLE001
        message = "(the message could not be redacted, so it is withheld)"
    return {"name": name, "label": st.get("label") or getattr(cls, "label", name),
            "state": st.get("state") or "down", "message": message,
            "took_ms": int((time.monotonic() - t0) * 1000)}


def _probe_controller(probe: dict) -> dict:
    """One SDN controller connection (PHASE8_PLAN 17.1 S2): its driver's `test()`, bounded by
    the connection's timeout, as a row the strip counts with the integrations."""
    t0 = time.monotonic()
    try:
        st = probe["probe"]()
    except Exception as exc:                            # noqa: BLE001
        st = {"state": "down", "message": f"the probe raised {type(exc).__name__}: {exc}"}
    try:
        from modules.redact import redact_text
        message = redact_text(str(st.get("message") or ""))
    except Exception:                                   # noqa: BLE001
        message = "(the message could not be redacted, so it is withheld)"
    return {"name": probe["name"], "label": probe["label"], "kind": "sdn_controller",
            "state": st.get("state") or "down", "message": message,
            "took_ms": int((time.monotonic() - t0) * 1000)}


def _controller_probes() -> list:
    try:
        from modules.sdn.connections import health_probes
        return health_probes()
    except Exception as exc:                            # noqa: BLE001 - said as a row
        words = f"the controller connections could not be listed ({type(exc).__name__}: {exc})"
        return [{"name": "sdn", "label": "SDN controllers",
                 "probe": lambda: {"state": "down", "message": words}}]


def read(registry=None, controllers=None, own=None) -> dict:
    """Every registered integration, probed, and every SDN controller connection across the
    networks (``controllers``, kept apart: the top bar counts both, while Needs attention's
    integration rows are the registered integrations', a controller's rows coming with its
    screens, PHASE8_PLAN 17.1 S11). *controllers*: the probes (`health_probes()` when None).

    ``integrations`` are Default's configurations, as before P.8; each network's own
    configuration of one is probed in the same pool, once however many networks share it, and
    kept apart under ``configs`` (``{name: {configuration id: item}}``), so the top bar and
    Needs attention read exactly what they read before. Each answer carries ``values``, the
    fingerprint of the values it was asked with (`integration_groups.fingerprint`), so a card
    never shows it for values changed since. *own*: the configurations to probe, ``[(name,
    configuration id, network, fingerprint)]`` (`_own_configs` when None); a listing that
    failed is said as ``configs_error``."""
    from modules.integrations import REGISTRY

    reg = REGISTRY if registry is None else registry
    if not reg:
        raise ValueError("no integrations are registered, so none can be probed")
    probes = _controller_probes() if controllers is None else controllers
    groups_of = _groups_of(reg)
    # Read before the probes, so an answer names the values it was asked with, never newer.
    default_values = _default_values(groups_of)
    own, own_error = _own_configs(groups_of) if own is None else (own, "")
    jobs = ([("integration", kv) for kv in reg.items()] + [("controller", p) for p in probes]
            + [("own", o) for o in own])
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        done = list(pool.map(lambda job: (
            _probe(*job[1]) if job[0] == "integration" else
            _probe_controller(job[1]) if job[0] == "controller" else
            _probe(job[1][0], reg[job[1][0]], job[1][2])), jobs))
    items = [dict(i, values=default_values[i["name"]]) if i["name"] in default_values else i
             for i in done[:len(reg)]]
    ctl = done[len(reg):len(reg) + len(probes)]
    counts = {"up": 0, "down": 0, "refused": 0, "not_configured": 0}
    for i in items:
        counts[i["state"]] = counts.get(i["state"], 0) + 1
    out = {"integrations": items, "counts": counts}
    if ctl:
        out["controllers"] = ctl
    configs = {}
    for (name, gid, network, values), item in zip(own, done[len(reg) + len(probes):]):
        configs.setdefault(name, {})[gid] = dict(item, network=network, values=values)
    if configs:
        out["configs"] = configs
    if own_error:
        out["configs_error"] = own_error
    return out


READER = reader_job.register(reader_job.Reader(
    name="integrations",
    what="whether each integration Mercury depends on answers, for the status bar and Needs attention",
    endpoints=("each integration's own health endpoint (its test_connection)",),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("all ten probed in 266 ms on the host when up (measured 2026-09-28); one "
                    "that is down is bounded by its 5 s timeout and two retries, and the probes "
                    "run in parallel, so an outage is named within a minute"),
    read=read,
    invalidates=("integration_health",),
    remedy="Read the error above: it names what the probe could not do",
    window="the state at the read",
))
