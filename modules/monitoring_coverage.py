"""Which integrations each device is CONFIGURED for, read from its committed
golden (the operator, 2026-09-30).

r6 became an SNMP target when the targets were generated from the inventory
(C232), and Grafana's "Device unreachable (SNMP)" fired on it. That was a
false statement: r6 answers SSH and its heartbeat. The true one is that r6's
configuration has no SNMP. So:

- a device is an SNMP TARGET only once its committed golden configures SNMP
  (`prometheus_targets.generate()` asks `configured(...)["snmp"]`), the same
  way the IP SLA targets follow the goldens;
- a device NOT configured for an integration the network uses is a job-health
  row, `not_monitored`, saying which and why ("edge1 is not monitored by SNMP: its
  configuration has no SNMP"), drawn by Needs attention.

An integration is EXPECTED only when its connector is configured in the NMAS:
SNMP when Prometheus is, syslog and the heartbeat when Loki is. The monitoring
profile (NSOT_PLAN P.9, designed, not built) is what will put the lines there;
until it exists the row's action says so rather than naming a control that
does not exist. Telemetry and IP SLA are the profile's too, and are not rows
here: no NMAS connector says a network uses them (the Telegraf endpoint is not
a setting), and IP SLA is per device by nature.

A golden that cannot be READ is never "not configured": the row is `unknown`.
"""

import logging
import re

log = logging.getLogger(__name__)

#: What in a golden shows each integration configured, at column 0.
CHECKS = {
    # SNMPv2c: what snmp_exporter's `public_v2` auth module speaks. A v3-only
    # device would not answer it, so a `snmp-server user` alone does not count.
    "snmp": re.compile(r"^snmp-server community \S+", re.M),
    "syslog": re.compile(r"^logging host \S+", re.M),
    "heartbeat": re.compile(r"^event manager applet NMAS-HEARTBEAT\b", re.M),
    # Model-driven telemetry: a subscription in the committed configuration.
    # Decides whether the device page folds a device's telemetry panels
    # (the operator, 2026-09-30); never whether series happen to exist now.
    "telemetry": re.compile(r"^telemetry ietf subscription \d+", re.M),
}

#: The words for each, in a sentence "edge1 is not monitored by <words>".
WORDS = {"snmp": "SNMP", "syslog": "syslog", "heartbeat": "the syslog heartbeat"}
#: What the configuration lacks, in "its configuration has no <lack>".
LACK = {"snmp": "SNMP community", "syslog": "`logging host`",
        "heartbeat": "NMAS-HEARTBEAT applet"}

#: The monitoring profile's section that supplies each integration (P.9): the
#: heartbeat is part of the syslog block.
SECTION_OF = {"snmp": "snmp", "syslog": "syslog", "heartbeat": "syslog", "telemetry": "telemetry"}


def profile_view(ref, dev) -> dict:
    """What the list's committed monitoring profile says about one device:
    ``{"profile": bool, "applies": {section}, "excluded": {section: reason},
    "error": str}``. An unreadable profile is an error, never "no profile"."""
    from modules.nsot import hostvars, profile as _p
    from modules.nsot.platform import platform_for_device

    host = (dev.get("hostname") or "").strip()
    try:
        doc = _p.read_for(ref.name, ref.repo_dir)["doc"]               # inherited (K11)
        intent = hostvars.read_committed(ref.repo_dir, host)
    except Exception as exc:                            # noqa: BLE001
        return {"profile": False, "applies": set(), "excluded": {},
                "error": f"{type(exc).__name__}: {exc}"}
    applies = (set(_p.sections_for(doc, platform_for_device(dev),
                                   (dev.get("role") or "").strip(), intent))
               if doc else set())
    return {"profile": bool(doc), "applies": applies, "excluded": _p.excluded(intent or {}),
            "error": ""}


def action_for(ref, host: str, missing: list, view: dict) -> dict:
    """The row's ONE action: apply the profile where it covers what is
    missing, otherwise propose it; an unreadable profile says so."""
    need = sorted({SECTION_OF[k] for k in missing})
    if view.get("error"):
        return {"label": (f"Find why {ref.name}'s monitoring profile cannot be read "
                          f"({view['error']})"), "known": False}
    if set(need) <= set(view.get("applies") or ()):
        return {"label": f"Apply the monitoring profile to {host}", "open": "profile_apply",
                "device": host, "list": ref.name}
    lack = [s for s in need if s not in (view.get("applies") or ())]
    return {"label": (f"Propose {ref.name}'s monitoring profile, then apply it to {host}: "
                      + ("the network has none yet" if not view.get("profile") else
                         f"it has no {', '.join(lack)} section for {host}")),
            "open": "profile_propose", "list": ref.name}


def configured(golden_text: str) -> dict:
    """``{integration: bool}`` for one committed golden's text."""
    text = golden_text or ""
    return {name: bool(rx.search(text)) for name, rx in CHECKS.items()}


def expected(get=None) -> dict:
    """``{integration: connector}`` for the integrations this network USES:
    each one's connector is configured in the NMAS."""
    if get is None:      # rows() serves every list from one answer until step 5
        from modules.list_settings import default_layer as get
    out = {}
    if str(get("prometheus_url", "") or "").strip():
        out["snmp"] = "Prometheus"
    if str(get("loki_url", "") or "").strip():
        out["syslog"] = "Loki"
        out["heartbeat"] = "Loki"
    return out


def _state_path() -> str:
    import os
    from modules import config

    return os.path.join(config.DATA_DIR, "monitoring_coverage.json")


def _read_state() -> dict:
    import json
    import os

    path = _state_path()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            got = json.load(fh)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError) as exc:
        log.error("monitoring coverage: the first-seen record is unreadable (%s); gaps are "
                  "dated from now", exc)
        return {}


def _write_state(state: dict) -> None:
    import json

    from modules.filestore import write_atomic

    try:
        write_atomic(_state_path(), json.dumps(state, indent=2, sort_keys=True) + "\n")
    except OSError as exc:
        log.error("monitoring coverage: the first-seen record could not be written: %s", exc)


def _epoch(iso):
    import datetime as _dt

    try:
        return _dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def rows(devices=None, golden=None, get=None, now=None, keeper=None, record=True,
         profile=None) -> list:
    """One job-health row per device missing an expected integration; none
    when the device is covered or nothing is expected. *devices*: (ref, row)
    pairs, default every list; *golden*: (ref, hostname) -> text, ``""`` for
    no golden, raising when it cannot be read.

    SINCE WHEN (the operator, 2026-09-30: "the condition began at a known
    moment"). For SNMP it is when the target files stopped including the
    device: the keeper's record (`prometheus_targets.last_sync()["excluded"]`),
    the act that ended its monitoring. For syslog and the heartbeat nothing
    acts, so it is when this check first saw the gap, kept in
    `data/monitoring_coverage.json` while the gap stands and dropped when it
    closes; the row says which it is.

    *profile*: (ref, row) -> `profile_view()`'s answer, default the list's
    committed profile. It decides the row's action (apply, or propose first)
    and drops a section the device's intent excludes with a reason."""
    import time as _time

    from modules import prometheus_targets as P
    from modules.list_settings import is_default

    now = _time.time() if now is None else now
    want = expected(get)
    if not want:
        return []
    devices = P.inventory() if devices is None else devices
    golden = golden or P.read_golden
    if keeper is None:
        # Each device's own Prometheus owner's record (K11): another network's
        # keeper never dates this one's exclusion.
        keeper, records = {}, {}
        for ref, dev in devices:
            host = (dev.get("hostname") or "").strip()
            try:
                owner = P.owner_of(ref.name)
            except Exception:                           # noqa: BLE001
                continue
            if owner not in records:
                got = P.last_sync(owner)
                records[owner] = (got.get("excluded") or {}) if isinstance(got, dict) else {}
            if host in records[owner]:
                keeper[host] = records[owner][host]
    state, seen = (_read_state() if record else {}), {}
    out = []
    for ref, dev in devices:
        host = (dev.get("hostname") or "").strip()
        if not host:
            continue
        # One row per device of a network (C972): a host name two networks both hold is two
        # rows, never one id. Default's keep the id they always had.
        unit = (f"monitoring:{host}" if is_default(ref.name) else
                f"monitoring:{ref.name}:{host}")
        # The CHECK's name, never a claim: the operator read the old wording
        # ("edge1 is configured for every integration ...") as a second check
        # contradicting the headline. One check, one golden, one definition
        # (`configured()`, which the targets use too).
        what = (f"whether {host}'s committed configuration has what the network's integrations "
                f"need ({', '.join(WORDS[k] for k in sorted(want))})")
        try:
            text = golden(ref, host)
        except Exception as exc:                        # noqa: BLE001
            out.append({"unit": unit, "what": what, "state": "unknown", "device": host,
                        "list": ref.name, "max_age_minutes": 0,
                        "detail": f"{host}'s committed saved config could not be read ({type(exc).__name__}: "
                                  f"{exc}) -- not the same as not configured"})
            continue
        have = configured(text) if text else {k: False for k in CHECKS}
        missing = [k for k in ("snmp", "syslog", "heartbeat") if k in want and not have[k]]
        if not missing:
            continue
        # A section the device's intent EXCLUDES, with its stated reason, is a
        # decision, not a gap: no row for it (MONITORING_PROFILE.md 3).
        view = (profile or profile_view)(ref, dev)
        missing = [k for k in missing if SECTION_OF[k] not in (view.get("excluded") or {})]
        if not missing:
            continue
        firsts, basis = [], []
        for k in missing:
            key = f"{ref.name}/{host}/{k}"
            if k == "snmp" and (keeper.get(host) or {}).get("since"):
                when = _epoch(keeper[host]["since"])
                basis.append(f"SNMP since the target files stopped including it, "
                             f"{keeper[host]['since']}")
            else:
                when = _epoch(state.get(key)) or now
                basis.append(f"{WORDS[k]} since this check first saw it, "
                             f"{_iso_z(when)}")
            seen[key] = state.get(key) or _iso_z(when)
            firsts.append(when)
        if not text:
            headline = f"{host} is not monitored: it has no committed saved config"
            detail = (f"{host} has no committed saved config, so nothing shows it configured for "
                      f"{', '.join(WORDS[k] for k in missing)}")
        else:
            headline = f"{host} is not monitored by " + " or ".join(WORDS[k] for k in missing)
            detail = "; ".join(f"{host} is not monitored by {WORDS[k]}: its configuration has no "
                               f"{LACK[k]} (the network uses {want[k]})" for k in missing)
        # The device's network, so the row says whose device it is (C493).
        out.append({"unit": unit, "what": what, "state": "not_monitored", "device": host,
                    "list": ref.name, "max_age_minutes": 0, "missing": missing, "action": action_for(ref, host, missing, view),
                    "since": min(firsts), "since_basis": "; ".join(basis),
                    "headline": headline, "detail": detail + " (" + "; ".join(basis) + ")"})
    if record and seen != state:
        _write_state(seen)
    return out


#: Monitoring > Coverage's columns (NSOT_GUI_BRIEF 14.3): each integration's
#: words, the regex that finds it in a committed golden (CHECKS, plus IP SLA),
#: and the profile section that supplies it.
COLUMNS = (("snmp", "SNMP"), ("syslog", "Syslog"), ("heartbeat", "Heartbeat"),
           ("ntp", "NTP"), ("lldp", "LLDP"), ("telemetry", "Telemetry"), ("ip_sla", "IP SLA"),
           ("management", "Mgmt sources"))
def sent_columns(sc: dict) -> list:
    """The templates whose lines a scoped program SENDS (`profile_apply.scoped`'s
    `to_send` and `by_section`), as section keys in Coverage's column order, then any other
    (CDP has no column): read from the plan's own sections, never from Coverage's cells, which
    can call a template unknown (LLDP on IOS-XE) that the program still sends. Syslog's
    heartbeat applet is the heartbeat. One home for the combined deploy's preview and its
    arrival watch."""
    send = {(tuple(r["chain"]), r["line"]) for r in (sc or {}).get("to_send") or []}
    got = set()
    for section, rows_ in ((sc or {}).get("by_section") or {}).items():
        for r in rows_:
            if (tuple(r["chain"]), r["line"]) not in send:
                continue
            head = (list(r["chain"]) or [r["line"]])[0].strip()
            got.add("heartbeat" if section == "syslog" and head.startswith("event manager applet")
                    else section)
    order = [k for k, _w in COLUMNS]
    return ([k for k in order if k in got] + sorted(k for k in got if k not in order))


_IP_SLA = re.compile(r"^ip sla \d+", re.M)
#: NTP and LLDP (artboard A's seven): the grid's alone, never a Needs attention row (`rows()`
#: reads CHECKS). An absent `lldp run` is LLDP off only where the platform's default is
#: MEASURED off; where it is not measured, the cell is unknown, never "not configured".
_NTP = re.compile(r"^ntp server \S+", re.M)
_LLDP_ON = re.compile(r"^lldp run\s*$", re.M)
_LLDP_OFF = re.compile(r"^no lldp run\s*$", re.M)
_SECTION_OF_COLUMN = {**SECTION_OF, "ip_sla": "ip_sla", "ntp": "ntp", "lldp": "lldp",
                      "management": "management"}
#: The management section (Phase 2, P1): configured when BOTH lines are in the golden.
_MGMT_TFTP = re.compile(r"^ip tftp source-interface \S+", re.M)
_MGMT_SSH = re.compile(r"^ip ssh source-interface \S+", re.M)


#: The connector that makes each integration one the network uses.
_CONNECTOR_OF = {"snmp": "Prometheus", "syslog": "Loki", "heartbeat": "Loki",
                 "telemetry": "Telegraf listener (telemetry_receiver)"}
#: A column the network does not use, in words (NTP and LLDP have no connector of their own).
_UNUSED_WORDS = {"ntp": "not used — no NTP servers are set (ntp_servers) and the profile has no "
                         "NTP section",
                 "lldp": "not used — nothing scrapes LLDP (no Prometheus connector) and the "
                          "profile has no LLDP section",
                 "management": "not used — the profile has no management sources section"}
_SECTION_WORDS = {"snmp": "SNMP", "syslog": "syslog", "telemetry": "telemetry",
                  "ip_sla": "IP SLA", "ntp": "NTP", "lldp": "LLDP", "cdp": "CDP",
                  "management": "management sources"}


def _not_rendered(ref, host: str, platform: str, role: str, intent: dict, doc: dict,
                  section: str, signatures: dict) -> str:
    """Why the device's template drops *section*, or "" (C566): a cell the profile would
    supply and Apply cannot send, since the program is rendered through that template. The
    plan's "not sent" item is the same judgement (`profile_apply.unrendered_for_device`)."""
    from modules.nsot import profile_apply

    data = (((doc or {}).get("sections") or {}).get(section) or {}).get("data")
    if not data:
        return ""
    missing, template = profile_apply.unrendered_for_device(
        ref.name, ref.repo_dir, host, platform, role, intent, {section: data}, signatures)
    if not missing:
        return ""
    return (f"not rendered — this network's template ({template}) renders none of the "
            f"profile's {_SECTION_WORDS.get(section, section)} section, so Apply cannot send "
            "it: bring in the shipped version on Templates")
#: A platform's name in words: the one table (C4275, `platform.FACT_WORDS`).
from modules.nsot.platform import FACT_WORDS as _PLATFORM_WORDS  # noqa: E402
from modules.nsot.ip_sla_policy import SHORT_WORDS as _IP_SLA_POLICY_WORDS  # noqa: E402


def _model_words(text: str, platform: str, host: str = "", known: tuple = None) -> str:
    """What the device IS, in a person's words: its model from the golden or its
    own sysDescr (`vios_l2` reads "vIOS"), else its platform."""
    from modules.device_page import model_of

    model, _basis, _golden = model_of(text or "", host, known)
    if model.lower().startswith("vios"):
        return "vIOS"
    return model or _PLATFORM_WORDS.get(platform, platform or "this platform")


def _not_applicable_words(section: str, doc: dict, text: str, platform: str,
                          host: str = "", known: tuple = None) -> str:
    """Why a section the profile holds is not for this device, plainly."""
    # Said only where it is TRUE: classic IOS (vIOS here) has no model-driven
    # telemetry. A section scoped away from a platform that has it says the
    # profile's scope instead, never a claim about the platform.
    if section == "telemetry" and platform == "cisco_ios":
        return (f"not applicable — {_model_words(text, platform, host, known)} doesn't support "
                "model-driven telemetry")
    sec = (doc or {}).get("sections", {}).get(section) or {}
    scope = [_PLATFORM_WORDS.get(p, p) for p in sec.get("platforms") or []] + \
        [f"the {r} role" for r in sec.get("roles") or []]
    return (f"not applicable — the profile's {_SECTION_WORDS.get(section, section)} section is "
            f"for {' and '.join(scope) or 'other devices'}")


def _ip_sla_words(doc: dict, host: str = "", intents: dict = None) -> str:
    """IP SLA unconfigured, in the words of the agreed policy (P.9 decision 5):
    a probe measures ONE path, so its target is a per-device choice; the
    profile's policy decides how targets are suggested. The IP SLA page is named
    as holding a suggestion only when the policy names a target for *host*
    (`ip_sla_policy.targets`, the rule its suggestions take); otherwise the
    policy's own reason is said (C603: "review the suggested probes" pointed at a
    page suggesting nothing for that device)."""
    sec = ((doc or {}).get("sections") or {}).get("ip_sla") or {}
    policy = sec.get("policy")
    if not policy:
        return ("no probes configured — IP SLA targets are chosen per device; set a policy "
                "on the IP SLA page to add them")
    if policy == "none":
        return "no probes — the profile's IP SLA policy is to probe nothing"
    lead = f"no probes yet — the profile's policy is to {_IP_SLA_POLICY_WORDS[policy]}"
    if host and intents is not None and host in intents:
        from modules.nsot import ip_sla_policy
        found, why = ip_sla_policy.targets(intents, host, policy)
        if not found:
            return f"{lead}, and it suggests no probe for {host}: {why}"
    return f"{lead}; review the suggested probes on the IP SLA page"


def _ip_sla_pending(intent, text) -> list:
    """The IP SLA operations committed to *intent* that the golden *text* does not define,
    by number."""
    ids = []
    for op in (intent or {}).get("ip_sla") or []:
        try:
            ids.append(int(op.get("id")))
        except (TypeError, ValueError, AttributeError):
            continue
    have = {int(m) for m in re.findall(r"^ip sla (\d+)\s*$", text or "", re.M)}
    return [i for i in ids if i not in have]


def _lldp(text, platform: str) -> tuple:
    """(True | False | None, why when None): does LLDP run, from the committed golden. A
    present `lldp run` or `no lldp run` decides; an absent line is the platform's MEASURED
    default (platform_defaults.json), and unknown where that is not measured."""
    from modules.nsot.profile_propose import platform_default

    if not text:
        return False, ""
    if _LLDP_ON.search(text):
        return True, ""
    if _LLDP_OFF.search(text):
        return False, ""
    state = platform_default(platform, "lldp run").get("state")
    if state in ("on", "off"):
        return state == "on", ""
    where = _PLATFORM_WORDS.get(platform, platform or "its platform")
    return None, (f"unknown — its configuration has no `lldp run`, and whether LLDP runs "
                  f"without it on {where} is not measured")


def _expected_columns(get) -> dict:
    """``{column: connector}`` for what this network USES: SNMP and syslog as
    `expected()` decides, telemetry when Telegraf's listener is set. IP SLA is
    a per-device policy (MONITORING_PROFILE.md section 9, decision 5), never
    expected of every device."""
    out = dict(expected(get))
    if get("ntp_servers", None):
        out["ntp"] = "ntp_servers"
    if str(get("prometheus_url", "") or "").strip():
        out["lldp"] = "Prometheus"
    if str(get("telemetry_receiver", "") or "").strip():
        out["telemetry"] = "Telegraf"
    return out


def _reporting(key, host, report, heartbeat_configured) -> dict:
    """A CONFIGURED cell, judged by the not-reporting reader's stored arrivals: ``ok`` with
    the reader's word beside "configured" (reporting, unproven, or unknown, said), or
    ``not_reporting`` naming for how long and the device tab where its cause is looked for
    (artboard A: never a redeploy)."""
    from modules.readers import coverage_reporting as CR

    value, _at, why = report
    if key in CR.NOT_READ:
        got = {"state": "not_read", "words": CR.NOT_READ[key]}
    elif value is None:
        got = {"state": "unjudged", "words": f"whether it reports is unknown: {why}"}
    else:
        got = CR.judge(key, host, value, heartbeat_configured=heartbeat_configured)
    if got["state"] == "not_reporting":
        return {"state": "not_reporting", "words": f"not reporting — {got['words']}",
                "where": got["where"], "reporting": got}
    return {"state": "ok", "words": "configured", "reporting": got}


def profile_facts(ref) -> tuple:
    """The network's monitoring profile as Coverage and Monitoring › Profile name it: ``(got,
    doc, prof)``, *got* `profile.read_for`'s answer (inherited, K11), *doc* the profile, and
    *prof* ``{"committed", "error", "sections", "inherited_from"}`` with, once committed, its
    ``commit``, ``committed_at`` and each section's ``sources``. Two reads of the repository,
    never a device's saved config."""
    from modules.nsot import profile as _p
    from modules.nsot import repo as R

    try:
        got = _p.read_for(ref.name, ref.repo_dir)                     # inherited (K11)
        doc = got["doc"]
        prof = {"committed": bool(doc), "error": "",
                "sections": sorted((doc or {}).get("sections") or {}),
                "inherited_from": _p.inherited_from(got, ref.name)}
    except Exception as exc:                            # noqa: BLE001
        got, doc = {}, None
        prof = {"committed": False, "error": f"{type(exc).__name__}: {exc}", "sections": [],
                "inherited_from": ""}
    if prof["committed"]:
        # Logged where it was read: Default's repository for an inheriting network (C1362).
        rc, out, _e = R.git(_p.repo_of(got, ref.name, ref.repo_dir), "log", "-1",
                            "--format=%h%x09%cI", "--", _p.PROFILE_REL)
        sha, _, at = (out.strip().partition("\t") if rc == 0 else ("", "", ""))
        prof.update(commit=sha, committed_at=at,
                    sources={k: ((doc["sections"].get(k) or {}).get("source") or "")
                             for k in prof["sections"]})
    return got, doc, prof


def fleet(ref, devices=None, golden=None, get=None, profile=None, report=None,
          recommended=False) -> dict:
    """Monitoring > Coverage for one list: every device, each integration it is
    CONFIGURED for from its committed golden, and what the list's monitoring
    profile would supply where it is not (the operator's design, 14.3).

    A cell's state is decided HERE, never in the browser: ``ok`` (configured),
    ``gap`` (expected and missing, and the profile supplies it), ``gap_open``
    (expected and missing, and the profile does not supply it, saying why),
    ``excluded`` (the device's intent excludes it, with the reason),
    ``unused`` (missing, and the network does not use it), ``unknown`` (the
    golden could not be read: never "not configured"). A device is offered for
    "Apply monitoring profile" when the profile applies to it; it starts ticked
    when the profile supplies one of its gaps; one that cannot be offered says
    why beside its box."""
    from modules import prometheus_targets as P
    from modules.nsot import hostvars
    from modules.nsot import profile as _p
    from modules.nsot.platform import platform_for_device
    from modules.readers import platform_facts

    if get is None:
        from modules import list_settings

        def get(key, default=None):        # the list this grid is for (P.8 step 4b)
            return list_settings.value(ref.name, key, default)
    golden = golden or P.read_golden
    want = _expected_columns(get)
    if report is None:
        # ONE stored read for the whole grid (enterprise scale), never a query per device.
        from modules.device_page import _cached
        from modules.readers.coverage_reporting import NAME
        report = _cached(NAME, ref.name)   # this network's Prometheus and Loki (P.8 step 5)
    if devices is None:
        from modules.device import load_saved_devices
        devices = [(ref, d) for d in load_saved_devices(ref.csv_path)]
    got, doc, prof = profile_facts(ref)
    for key in ("ntp", "lldp", "management"):
        # NTP and LLDP have no connector of their own: a profile holding the section is the
        # network using it.
        if key in prof["sections"]:
            want.setdefault(key, "the monitoring profile")
    rows, covered = [], 0
    signatures = {}                                # each template library's, once (C566)
    known = platform_facts.facts()                 # ONE stored read for the grid (C426)
    # Every golden read once, first: a device's IP SLA cell is credited by a probe that runs
    # on ANOTHER device (C717: s1 and s4 read "no probes" while r1's ip sla 3 and r2's ip
    # sla 2 measured them), by the rule the IP SLA page uses (`ip_sla_policy.measured_paths`).
    reads = {}
    for _ref, dev in devices:
        host = (dev.get("hostname") or "").strip()
        if host and host not in reads:
            try:
                reads[host] = (golden(ref, host), None)
            except Exception as exc:                    # noqa: BLE001
                reads[host] = (None, exc)
    from modules.nsot import ip_sla_policy
    from modules.neighbours import committed_intents
    all_intents, _err = committed_intents(ref.repo_dir)
    sla_paths = ip_sla_policy.measured_paths(
        ip_sla_policy.running_probes({h: t for h, (t, _e) in reads.items() if t}),
        all_intents or {})
    for _ref, dev in devices:
        host = (dev.get("hostname") or "").strip()
        if not host:
            continue
        platform = platform_for_device(dev) or ""
        role = (dev.get("role") or "").strip()
        row = {"host": host, "platform": platform, "role": role, "cells": {}, "gaps": [],
               "supplies": [], "not_reporting": [], "selectable": False, "checked": False,
               "why_not": ""}
        text, exc = reads[host]
        if exc is None:
            row["golden"] = "ok" if text else "none"
        else:
            row["golden"] = "unreadable"
            row["error"] = f"{type(exc).__name__}: {exc}"
        try:
            intent = hostvars.read_committed(ref.repo_dir, host)
        except Exception:                               # noqa: BLE001
            intent = None
        if recommended:
            # C4471: each recommended configuration the device holds, from this same reading
            # (Monitoring › Profile's Recommended configurations counts these, and asks for
            # them; Coverage's own pages do not draw them); no golden, unknown.
            from modules.nsot.prerequisites import standing
            row["recommended"] = standing(text if row["golden"] == "ok" else None, intent)
        if profile is not None:
            view = profile(ref, dev)
        else:
            view = {"applies": set(_p.sections_for(doc, platform, role, intent)) if doc else set(),
                    "excluded": _p.excluded(intent or {}), "error": prof["error"]}
        have = configured(text) if text else {}
        have["ip_sla"] = bool(text and _IP_SLA.search(text))
        have["ntp"] = bool(text and _NTP.search(text))
        have["lldp"], lldp_why = _lldp(text, platform)
        have["management"] = bool(text and _MGMT_TFTP.search(text) and _MGMT_SSH.search(text))
        for key, words in COLUMNS:
            section = _SECTION_OF_COLUMN[key]
            # Every cell in a person's words, saying WHY (the operator,
            # 2026-10-01: "none (a policy per device)" explained nothing).
            if text is None:
                cell = {"state": "unknown", "words": "unknown — its saved config could not be read"}
            elif have.get(key):
                # Configured: judged by `reporting` below, from the not-reporting reader's
                # value, which Coverage's page judges again against what that reader holds
                # when it draws. A cell carrying `reporting` is a configured one.
                cell = {"state": "ok", "words": "configured", "reporting": {}}
            elif have.get(key) is None:
                cell = {"state": "unknown", "words": lldp_why}
            elif section in (view.get("excluded") or {}):
                # C718: a person's decline names who and when; an older exclusion only its
                # reason. Neither is a gap: the summary counts a decline as declined.
                from modules.nsot.decline import declines
                d = declines(intent or {}).get(section) or {}
                if d.get("by"):
                    cell = {"state": "declined", "declined": d, "section": section,
                            # C3290: the instant; the grid's hover says it in the viewer's
                            # zone (`times_text`), its decliner by display name (`people`).
                            "words": f"declined by {d['by']}, {d['at']}: \"{d['reason']}\""}
                else:
                    cell = {"state": "excluded",
                            "words": f"excluded — {view['excluded'][section]}"}
            elif key == "ip_sla" and _ip_sla_pending(intent, text):
                # Committed to its intent and not on the device: missing, and the combined
                # deploy sends it (artboard A2), never "no probes yet".
                n = len(_ip_sla_pending(intent, text))
                cell = {"state": "gap", "words": (f"missing — {n} probe{'s' if n != 1 else ''} "
                                                  "committed to its intent, not yet sent")}
                row["supplies"].append(key)
            elif key == "ip_sla" and (by := ip_sla_policy.measured_from(host, sla_paths)):
                # Measured from the other end, by design (a router probes the switch, sparing
                # its CPU): covered, and said where (C717).
                cell = {"state": "ok", "measured_from": by["prober"],
                        "words": f"measured from {by['prober']} (ip sla {by['id']})"}
            elif key == "ip_sla":
                cell = {"state": "unused", "words": _ip_sla_words(doc, host, all_intents)}
            elif key not in want:
                cell = {"state": "unused", "words": _UNUSED_WORDS.get(key) or (
                    f"not used — this network has no {_CONNECTOR_OF[key]} connector")}
            elif section in (view.get("applies") or ()) and (dropped := _not_rendered(
                    ref, host, platform, role, intent, doc, section, signatures)):
                # The profile supplies it and the device's template drops it (C566): missing,
                # and not something Apply can send, so never offered as one.
                cell = {"state": "not_rendered", "words": dropped}
            elif section in (view.get("applies") or ()):
                cell = {"state": "gap", "words": "missing — the profile supplies it"}
                row["supplies"].append(key)
            elif section in prof["sections"]:
                # The profile SCOPES the section away from this device (its
                # platform or role): a decision, never a gap. Telemetry on a
                # vIOS switch is the measured case: the platform cannot stream.
                cell = {"state": "not_applicable",
                        "words": _not_applicable_words(section, doc, text, platform,
                                                       host, known)}
            else:
                cell = {"state": "gap_open", "words": (
                    "missing — no monitoring profile yet" if not doc else
                    f"missing — the profile has no {_SECTION_WORDS.get(section, section)} section")}
            if cell["state"] in ("gap", "gap_open", "not_rendered"):
                row["gaps"].append(key)
            row["cells"][key] = cell
        if text is not None and not row["gaps"]:
            covered += 1
        if prof["error"]:
            row["why_not"] = f"the profile cannot be read ({prof['error']})"
        elif not doc:
            row["why_not"] = "the network has no monitoring profile yet"
        elif intent is None:
            row["why_not"] = f"{host} has no committed intent"
        elif not view.get("applies"):
            row["why_not"] = "no section of the profile applies to it (platform or role)"
        elif not row["supplies"]:
            # OFFERED ONLY FOR A GAP THE PROFILE SUPPLIES (C295, the operator,
            # 2026-10-01): s1, s2, s4 and r6 were tickable for IP SLA, and the
            # apply could send nothing, since IP SLA was not in the profile.
            row["why_not"] = _nothing_to_apply(row, doc)
        else:
            row["selectable"] = True
            row["checked"] = True
        rows.append(row)
    return reporting({
            "list": ref.name, "columns": [{"key": k, "words": w, "connector": want.get(k, "")}
                                          for k, w in COLUMNS],
            "profile": prof, "devices": rows, "covered": covered, "total": len(rows),
            "unknown_cells": sum(1 for r in rows for c in r["cells"].values()
                                 if c["state"] == "unknown"),
            # The devices running no IP SLA probe, each a link to the IP SLA
            # page, where the policy suggests probes (P.9 d4).
            "not_rendered": sum(1 for r in rows for c in r["cells"].values()
                                if c["state"] == "not_rendered"),
            "ip_sla_missing": [r["host"] for r in rows
                               if (r["cells"].get("ip_sla") or {}).get("state") == "unused"],
            # C718: each section a person declined, with who, when and why (board C's rows):
            # one row per device and SECTION, though a section may draw several columns
            # (syslog's heartbeat).
            "declined": list({(r["host"], _SECTION_OF_COLUMN.get(k, k)): {
                "host": r["host"], "section": _SECTION_OF_COLUMN.get(k, k),
                "section_words": _decline_words(_SECTION_OF_COLUMN.get(k, k)),
                "words": c["words"], **c["declined"]}
                for r in rows for k, c in r["cells"].items()
                if c["state"] == "declined"}.values())}, report)


def reporting(c: dict, report) -> dict:
    """Judge each CONFIGURED cell of grid *c* by the not-reporting reader's stored value
    *report* (`device_page._cached`'s ``(value, at, why)``), in place, and count what it found:
    configured and its data not arriving, per cell and per device (artboard A's head: "3 not
    reporting on 2"), and, once, why reporting could not be judged. `fleet` judges by the value
    it read; Coverage's page judges its held grid again by the value that reader holds when the
    page draws (C3166), so a device that stops reporting is drawn so at the reporting reader's
    own pace, never at the coverage reader's. No device is read: one stored value."""
    for row in c.get("devices") or []:
        row["not_reporting"] = []
        cells = row.get("cells") or {}
        # A configured cell is one carrying `reporting` (`fleet`); so is a configured heartbeat.
        heartbeat = "reporting" in (cells.get("heartbeat") or {})
        for key in [k for k, cell in cells.items() if "reporting" in cell]:
            cell = _reporting(key, row["host"], report, heartbeat)
            if cell["state"] == "not_reporting":
                row["not_reporting"].append(key)
            cells[key] = cell
    rows = c.get("devices") or []
    c["not_reporting"] = sum(len(r["not_reporting"]) for r in rows)
    c["not_reporting_devices"] = sum(1 for r in rows if r["not_reporting"])
    c["reporting_unknown"] = next((cell["reporting"]["words"] for r in rows
                                   for cell in r["cells"].values()
                                   if (cell.get("reporting") or {}).get("state") == "unjudged"),
                                  "")
    return c


def _decline_words(section: str) -> str:
    from modules.nsot.decline import WORDS
    return WORDS.get(section, section)


def _nothing_to_apply(row: dict, doc: dict) -> str:
    """Why a device the profile applies to has nothing for Apply to send:
    what it is missing that the profile does not supply, each with why, or
    that it already holds everything the profile supplies."""
    policy = ((((doc or {}).get("sections") or {}).get("ip_sla") or {}).get("policy"))
    missing = []
    for key, words in COLUMNS:
        cell = row["cells"].get(key) or {}
        if key == "ip_sla" and cell.get("state") == "unused" and not policy:
            missing.append("IP SLA isn't in the profile yet")
        elif key == "ip_sla" and cell.get("state") == "unused" and policy != "none":
            # A policy suggests probes; they are reviewed and sent from the IP
            # SLA page, never by the profile's Apply (P.9 d4).
            missing.append("IP SLA: its probes are suggested and sent from the IP SLA page")
        elif cell.get("state") in ("gap_open", "not_rendered"):
            missing.append(f"{words}: {cell['words'].split(' — ', 1)[-1]}")
    if missing:
        return "nothing for Apply to send: " + "; ".join(missing)
    return "nothing for Apply to send: it already has everything the profile supplies"


def _iso_z(epoch) -> str:
    import time as _time

    return _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime(epoch))


def not_covered(ref, c: dict) -> list:
    """C718's board A: each device whose IP SLA is not in its intent, and why, in the IP SLA
    page's own words (its suggestion for the device, or why it suggests none), so the row can
    offer Add to intent… and Decline… beside it. One computation from committed intent."""
    from modules.nsot import ip_sla_policy

    hosts = c.get("ip_sla_missing") or []
    if not hosts:
        return []
    try:
        p = ip_sla_policy.plan(ref, hosts)
    except ip_sla_policy.Refused as exc:
        return [{"host": h, "section": "ip_sla", "why": str(exc), "suggested": False}
                for h in hosts]
    out = []
    for h in hosts:
        mine = [s for s in p.get("suggestions") or [] if s.get("on") == h]
        skipped = [s["why"] for s in p.get("skipped") or [] if s.get("device") == h]
        why = ("; ".join(s["why"] for s in mine) if mine else
               "; ".join(skipped) or "the policy suggests no probe for it")
        out.append({"host": h, "section": "ip_sla", "why": why, "suggested": bool(mine)})
    return out


#: What the coverage-fleet reader holds judges no arrival: `held` judges each configured cell
#: by the not-reporting reader's value when the page draws, so what is held moves only when
#: what a device is configured with does (the reader announces only then).
_NOT_JUDGED_HERE = (None, None, "judged when the page draws")


def grid(ref) -> dict:
    """Coverage's grid for *ref*, as its page draws it before its reporting is judged: `fleet`
    with each device's recommended configurations (Monitoring › Profile's counts, C4554) and
    the IP SLA rows not in intent (`not_covered`). The coverage-fleet reader's one computation
    (C3166), which both pages draw."""
    c = fleet(ref, report=_NOT_JUDGED_HERE, recommended=True)
    c["not_covered"] = not_covered(ref, c)
    return c


def held(list_name: str, recommended: bool = False, host: str = None) -> dict:
    """Coverage's grid for *list_name* as the coverage-fleet reader (modules/readers/
    coverage_fleet.py) last stored it, never computed here (C3166: no page load reads every
    device's saved config): the grid with ``held``: ``{"at": iso of the grid ("" when none
    is held), "error": why the newest read failed, or why nothing is held yet}``. Before the
    first read, an empty grid of no device with ``held.reading`` set, which the page says,
    never "no devices". Each row's ``recommended`` (`fleet`'s) only when *recommended* is
    asked: Monitoring › Profile draws it, Coverage does not (C4554). With *host*, the grid
    holds that one device's row (none when the read has not reached it), and only that row is
    copied and judged: a device page's Monitored by card (C3166)."""
    from modules import reader_job
    from modules.nsot import listref
    from modules.readers import coverage_fleet

    got = reader_job.read_cached(coverage_fleet.NAME)
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    attempt = doc.get("last_attempt") or {}
    failed = (f"the coverage reader's read failed: {attempt.get('error') or 'no reason given'}"
              if attempt.get("ok") is False else "")
    try:
        net = listref.keyed((good.get("value") or {}).get("networks") or {}, list_name)
    except listref.UnknownList as exc:
        net, failed = None, str(exc)
    if got["state"] != "ok" or not good or not net or not net.get("grid"):
        # Absent and unreadable are different states (an absent store's path is never drawn).
        why = (got.get("why") if got["state"] == "unreadable" else "") or failed or (
            f"the coverage reader has not read {list_name} yet")
        if net and net.get("error"):
            why = f"the coverage reader could not read {list_name}: {net['error']}"
        return {"list": list_name, "devices": [], "total": 0, "columns": [],
                "profile": {}, "not_covered": [], "declined": [],
                "held": {"at": "", "error": why, "reading": True}}
    # Each configured cell judged by what the not-reporting reader holds NOW, one stored read
    # (the grid holds its own copy, so the stored value is never changed).
    import copy

    from modules.device_page import _cached
    from modules.readers.coverage_reporting import NAME as REPORTING
    grid = net["grid"]
    if host is not None:
        grid = dict(grid, devices=[r for r in grid.get("devices") or [] if r.get("host") == host])
    c = reporting(copy.deepcopy(grid), _cached(REPORTING, list_name))
    if not recommended:
        for row in c.get("devices") or []:
            row.pop("recommended", None)
    return dict(c, held={"at": net.get("at", ""), "error": (
        f"its newest read failed: {net['error']}" if net.get("error") else failed),
        "reading": False})


#: Past this many devices the grid is drawn grouped (C450, board devices-at-scale D; the
#: large-fleets rule), as the Devices list is (`device_list.GROUP_OVER`, the one bound).
def _group_over() -> int:
    from modules import device_list

    return device_list.GROUP_OVER


#: The grid's groups, in the summary's order, each device in the first that holds it: its
#: key, its words for one device and for several, and whether it is one to look at.
GROUPS = (("not_reporting", "not reporting", "not reporting", True),
          ("unreadable", "whose saved config could not be read",
           "whose saved config could not be read", True),
          ("gaps", "with a missing template", "with a missing template", True),
          ("full", "fully covered", "fully covered", False))


def category(row: dict) -> str:
    """The one group a grid row sits in (C450): not reporting, its saved config unreadable,
    a template missing, else fully covered, the summary line's own order."""
    if row.get("not_reporting"):
        return "not_reporting"
    if row.get("golden") == "unreadable":
        return "unreadable"
    if row.get("gaps"):
        return "gaps"
    return "full"


def groups(c: dict) -> list:
    """Coverage's groups (C450, board devices-at-scale D): ``[]`` at or under the bound or
    before the reader's first read (one grid, as before), else one ``{"key", "words",
    "rows", "open"}`` per group holding a row. A group to look at opens while the open rows
    stay within the bound, so the page never draws one long grid; fully covered is closed."""
    rows = c.get("devices") or []
    bound = _group_over()
    if (c.get("held") or {}).get("reading") or len(rows) <= bound:
        return []
    held = {}
    for r in rows:
        held.setdefault(category(r), []).append(r)
    out, drawn = [], 0
    for key, one, many, look in GROUPS:
        got = held.get(key)
        if not got:
            continue
        show = look and drawn + len(got) <= bound
        drawn += len(got) if show else 0
        out.append({"key": key, "words": f"{len(got)} {one if len(got) == 1 else many}",
                    "rows": got, "open": show})
    return out


def decline_groups(c: dict) -> list:
    """The table under the grid past the bound (C450, board devices-at-scale D): ``[]`` while
    its rows (not in intent, then declined) stay within `device_list.GROUP_OVER` (one table,
    as before), else one ``{"key", "words", "rows", "open"}`` per part holding a row, each
    open while the open rows stay within the bound. At 900 devices with no IP SLA policy
    every device is a not-in-intent row with the same reason."""
    parts = (("not_covered", c.get("not_covered") or [], "not in intent"),
             ("declined", c.get("declined") or [], "declined"))
    bound = _group_over()
    if sum(len(rows) for _, rows, _w in parts) <= bound:
        return []
    out, drawn = [], 0
    for key, rows, words in parts:
        if not rows:
            continue
        show = drawn + len(rows) <= bound
        drawn += len(rows) if show else 0
        out.append({"key": key, "words": f"{len(rows)} {words}", "rows": rows, "open": show})
    return out
