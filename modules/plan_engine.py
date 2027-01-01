"""The plan engine (the operator, 2026-11-14: "the AI may propose a PLAN of catalog operations
... The person approves the plan once by hash; Mercury executes in order, verifies each step,
stops and reports on the first failure, never retries on its own").

**A plan is an ordered list of steps**, each one of Mercury's existing operations with its
parameters held to a strict schema (`STEP_KINDS`, each parameter a `catalog.Param`). A plan is
named from `PLANS` with its own parameters; its steps are derived from them, never typed by
whoever proposed it. Nothing here composes a command.

- `preview(network, plan, params)`: every step's own preview (the operation's own dry run: the
  DHCP reservation's `dhcp_reservations.plan`, the intent patch's `intent_patch.preview`),
  drawn masked, each with its own hash; and the plan's hash over all of them (`plan_hash`). A
  step whose own preview refuses refuses the plan, naming it. Writes nothing.
- `run(...)`: the plan approved ONCE by a verified person, by the plan's hash. The plan is
  previewed again and refused, naming both hashes, when it moved. Then each step in order:
  its own preview again (its hash must be the one approved, or the plan stops there), its own
  apply (which re-checks its own hash), its own verify (the reservation's read-back; the
  intent read back holding the change), and its own record (the reservation's commit in the
  Kea owner's repository, the intent's git commit). **The first step that does not pass stops
  the plan**: it is reported, with why, and no later step runs. Nothing is retried: another
  try is another approval.
- `start(...)`: `run` as a job, the request's verified identity carried into it.

**An incident's fix** (C3694, the operator's R1, 2026-11-14): the catalog's operations
(`modules/heal/catalog.py`) are step kinds too, each previewed by the fix-it check
(`fixit.plan.step_preview`: the incident's scope, the heal guards, committed intent, a repeat of
a failed attempt refused) and applied by Re-subscribe's own apply as the approver, its run
naming the incident; the plan ``incident-fix`` (`INCIDENT_FIX`) is an incident's proposal, its
steps the proposal's, approved on the incident's page (routes/fixit_v2.py, ``approve``).

**The plan's own record** is one run record in the operations' record (`privileged.record`,
key `KEY`), with each step's outcome, its receipt and the plan's hash, and its steps on THE
stepper (`op_progress`, its declared steps `step_labels`).

**Who proposes.** The toolbar assistant may name a plan and its parameters
(`modules/ai/assistant.py`); `checked` holds that to the schema before anything is previewed.
A change it is asked for is the plan ``change`` (`CHANGE`): its steps named one by one, each a
step kind that needs no incident (`CHANGE_ADMITTED`), held by the same check of a plan's steps
an incident's fix is (`_steps_refusal`).
The person sees the preview and approves it; nothing an AI wrote runs. A secret is never a
plan's parameter: no step here takes one.

**What Mercury holds is derived, never asked for** (the operator's test B1, 2026-11-14: a
reservation asked a person for "a Kea subnet id"). A reservation's subnet is the subnet of the
network's DHCP that contains its address (`dhcp_subnet_for`, through the DHCP page's own Kea
read); its preview names what was found and from where (Kea's subnet; the NetBox prefix
holding it, when NetBox has one), its ``resolved`` subnet is bound in the plan's hash, and the
apply uses exactly that one. ``subnet`` is accepted only as a person's choice when several
contain the address; none is refused in plain words.
"""

import hashlib
import ipaddress
import json
import logging
from modules import words as W
import re
import threading
import time
from dataclasses import dataclass

from modules.heal.catalog import Param, kind_of, listed, said
from modules import yaml_load

log = logging.getLogger(__name__)

#: The run record's key (`privileged.runs`), and the job's kind.
KEY = "plan"
JOB_KIND = "plan"
#: What a plan's end tells open pages: its record, and what its steps write (a reservation;
#: intent and its remote), through its own declared announcer (`invalidation.ANNOUNCERS`).
ANNOUNCE_KEYS = ("privileged", "dhcp", "intent", "remote", "pending", "credentials", "in_progress",
                 # A deploy step's (C3646): what Deploy's own job announces at its end.
                 "deploy_job", "device_state", "baselines", "drift", "rolled_back", "goldens",
                 # A NetBox status step's (C4422).
                 "netbox")
ANNOUNCER = "plan"
#: The most steps a plan holds.
MOST_STEPS = 10
#: The run's steps, as the manual names them (each plan step is ``step-<n>``, `step_labels`).
STEPS = (("approve", "Preview the plan again and compare its hash with the one approved"),
         ("step", "Each step in order: its own preview again, its own apply, verify and "
                  "record; the first that does not pass stops the plan"),
         ("record", "Record the plan's outcome, each step's own"))
#: ``partial``: every step passed, and one leaves work that is its own approval (never green;
#: the record's state the operations' "unverified", drawn warn).
RECORD_STATE = {"done": "done", "partial": "unverified", "stopped": "failed",
                "refused": "refused", "failed": "failed"}
#: A run's outcome as a page job's payload names it (`in_flight.page_finished_row`).
PAGE_STATE = {"done": "done", "partial": "partial", "stopped": "stopped", "refused": "refused",
              "failed": "stopped"}
OUTCOME_WORDS = {"done": "every step ran and was verified",
                 "partial": "every step ran; one leaves its own approval to come",
                 "stopped": "stopped at a step that did not pass; no later step ran",
                 "refused": "nothing ran",
                 "failed": "failed during the run: read each step's own record"}


class Refused(ValueError):
    """Nothing was previewed or run; ``code`` names the check."""

    def __init__(self, code: str, words: str):
        super().__init__(words)
        self.code = code


# ── The parameters' shapes ──────────────────────────────────────────────────────────────────

_HOST = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}\Z")
_IFNAME = re.compile(r"[A-Za-z][A-Za-z-]{0,30}[0-9][0-9/.:]{0,15}\Z")
_MAC = re.compile(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\Z")


def _text(pattern, words):
    def refusal(value) -> str:
        if not isinstance(value, str):
            return kind_of(value)
        return "" if pattern.match(value) else said(value)
    refusal.words = words
    return refusal


def _address(value) -> str:
    if not isinstance(value, str):
        return kind_of(value)
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return said(value)
    return ""


def _description(value) -> str:
    if not isinstance(value, str):
        return kind_of(value)
    if not (1 <= len(value) <= 240 and value.isascii() and value.isprintable()):
        return f"{said(value)} ({len(value)} characters)"
    from modules.redact import redact_text
    if redact_text(value) != value:
        # Masked on every screen, so a person would approve a value they never saw.
        return "a value that reads as a secret"
    return ""


def _subnet(value) -> str:
    """Empty (Mercury finds it), Kea's own number for it, or its prefix: the person's choice
    among the subnets that contain the address, as Mercury offered them (`dhcp_subnet_for`)."""
    if not isinstance(value, str):
        return kind_of(value)
    if value == "" or re.fullmatch(r"[0-9]{1,9}", value):
        return ""
    if "/" in value:
        try:
            ipaddress.ip_network(value, strict=True)
            return ""
        except ValueError:
            pass
    return said(value)


DEVICE = Param("device", "one device name of the network (1 to 63 letters, digits, `.`, `_` "
                         "or `-`)", _text(_HOST, "a device name"))
INTERFACE = Param("interface", "an interface name in the platform's shape (GigabitEthernet1)",
                  _text(_IFNAME, "an interface name"))
DESCRIPTION = Param("description", "1 to 240 printable ASCII characters, nothing that reads as a "
                                  "secret (it would be masked, so approved unseen)", _description)
MAC = Param("mac", "a MAC address, six pairs of lower-case hex digits with colons",
            _text(_MAC, "a MAC address"))
ADDRESS = Param("address", "one IPv4 or IPv6 address", _address)
HOSTNAME = Param("hostname", "the name the reservation gives the client (1 to 63 letters, "
                             "digits, `.`, `_` or `-`)", _text(_HOST, "a hostname"))
#: Optional (B1, the operator's test 2026-11-14: a request for "a Kea subnet id" is jargon and a
#: value Mercury holds): left out, Mercury finds the subnet of its DHCP that contains the
#: address (`dhcp_subnet_for`); given only as a person's choice when several contain it.
SUBNET = Param("subnet", "optional, and left out unless the person chose it: Mercury finds the "
                         "subnet of its DHCP that contains the address; when several do, the "
                         "person's choice, the subnet's prefix as Mercury offered it "
                         "(192.0.2.0/24)", _subnet)


def _held(params, schema, what: str, optional=()) -> dict:
    """*params* held to *schema* (a tuple of `Param`): exactly its names, each of its shape; a
    name in *optional* may be left out, and is then held as ``""``."""
    names = [p.name for p in schema]
    if isinstance(params, dict):
        params = dict(params, **{n: "" for n in optional if n in names and n not in params})
    if not isinstance(params, dict):
        raise Refused("wrong_type", f"{what}'s parameters are an object giving {listed(names)}, "
                                    f"and {kind_of(params)} was given")
    unknown = [k for k in params if k not in names]
    if unknown:
        raise Refused("unknown_parameter", (
            f"{what} takes exactly the parameters {listed(names)}, and "
            f"{listed(said(k) for k in unknown[:8])} was also given: a parameter the schema "
            "does not name is refused, whatever it holds"))
    missing = [n for n in names if n not in params]
    if missing:
        raise Refused("missing_parameter", f"{what} takes {listed(names)}, and no "
                                           f"{listed(missing)} was given")
    for p in schema:
        value = params[p.name]
        if p.refusal(value):
            # The parameter and its rule, never the value (a wrong-shaped value may be anything
            # a person or a model wrote: it is not echoed into the refusal or the call record).
            # A list or a mapping is said by its rule's own words (C4332: a change's steps named
            # the step and its operation, "a list whose step 2 the plan engine refuses (…)", and
            # the person read only "a list was given"): those are Mercury's words, naming a
            # step's or a change's number, an admitted operation, or a field's path already held
            # to a path of names (`changes_of`), never a free value the model wrote.
            given = ("text not of that shape" if isinstance(value, str) else
                     (p.refusal(value) or kind_of(value)) if isinstance(value, (list, dict))
                     else kind_of(value))
            raise Refused("wrong_shape", f"{what}'s parameter {p.name} is {p.takes}, and "
                                         f"{given} was given")
    return {p.name: params[p.name] for p in schema}


def _digest(doc) -> str:
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":"),
                                     default=str).encode("utf-8")).hexdigest()[:16]


# ── The step kinds: each one of Mercury's existing operations ───────────────────────────────

@dataclass(frozen=True)
class StepKind:
    key: str
    words: str
    params: tuple
    preview: object
    apply: object
    #: The route a person uses for the same operation by hand (its own gate and stages).
    by_hand: str
    #: What the step's end says and its level when it passed: ``ok`` (green) or ``partial``
    #: (it passed, and leaves work that is its own approval: never green).
    done_level: str = "ok"
    done_words: str = ""
    #: The keys its own operation announces (`invalidation.DECLARED` of `by_hand`).
    announces: tuple = ()
    #: Its parameters that may be left out (held as ``""``), each one Mercury derives.
    optional: tuple = ()
    #: Its apply is a device operation that refuses anyone but a verified person itself (a
    #: catalog operation's, `resubscribe.apply`): it is handed how the approver was verified.
    as_person: bool = False
    #: Its own record (an intent commit, a deploy's receipt) names the plan it was a step of
    #: (C3698): its apply takes ``plan``, `plan_step`'s.
    names_plan: bool = False
    #: Its preview takes ``candidate`` (C3646): ``{device: intent text}``, the intent an earlier
    #: step of the same plan would commit, so a deploy step's program is computed from it
    #: (`hostvars.proposed`) and an intent step refuses a second change to one device.
    candidate: bool = False
    #: The announcer of the job its by-hand route starts, when that route itself only starts
    #: a job (`invalidation.Nothing`): Deploy's job announces what a deploy changes.
    job_announcer: str = ""
    #: In an incident's fix (`FIX_ADMITTED`): the values an attempt of it is compared by, each
    #: ``(name, kind)`` in `fixit.incident.canonical`'s kinds, and ``attempt_of(params,
    #: resolved) -> {name: value}``, those values from its parameters and what its preview
    #: resolved, so a step that already ran and failed is refused unless one differs.
    attempt_params: tuple = ()
    attempt_of: object = None


# ── Where an address lives in Mercury's DHCP (B1: derived by code, never asked for) ─────────

def _kea(network: str):
    """The network's Kea, as the DHCP page's own reads ask it (`dhcp_reservations._plan`)."""
    from modules.integrations.kea import KeaIntegration

    return KeaIntegration(list_name=network)


def _family(address: str) -> str:
    return "IPv6" if ipaddress.ip_address(address).version == 6 else "IPv4"


def kea_config_of(network: str, family: str, *, kea=None, cache: dict = None) -> dict:
    """``{"state": "ok"|"unconfigured"|"unreadable", "config", "words"}``: Kea's configuration
    for *family*, through the DHCP page's own read (`dhcp_reservations.kea_config`), once per
    *cache* (a dict a caller keeps for one question). A read: nothing is written."""
    from modules import dhcp_reservations as D

    cache = {} if cache is None else cache
    if family in cache:
        return cache[family]
    if "kea" not in cache:
        cache["kea"] = kea if kea is not None else _kea(network)
    k = cache["kea"]
    svc = D.FAMILY[family]["svc"]
    try:
        configured = k.is_configured()
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        configured, why = False, f"its settings could not be read ({type(exc).__name__})"
    else:
        why = ""
    if not configured:
        from modules.installation_settings import settings_place
        got = {"state": "unconfigured", "config": None, "words": (
            why or f"Kea is not configured for {network} ({settings_place('kea', 'Kea')})")}
    else:
        try:
            got = {"state": "ok", "config": D.kea_config(k, family), "words": ""}
        except D.Refused as exc:
            got = {"state": "unreadable", "config": None, "words": str(exc)}
        except Exception as exc:                      # noqa: BLE001 (said, never raised)
            got = {"state": "unreadable", "config": None,
                   "words": f"Kea's {svc} could not be read ({type(exc).__name__})"}
    cache[family] = got
    return got


def kea_subnets(network: str, family: str, *, kea=None, cache: dict = None) -> dict:
    """``{"state", "words", "subnets": [{"id", "prefix", "shared", "comment", "family"}]}``:
    every subnet Kea's *family* configuration holds, those in shared networks too
    (`dhcp_reservations._subnets`). A read."""
    from modules import dhcp_reservations as D

    got = kea_config_of(network, family, kea=kea, cache=cache)
    if got["state"] != "ok":
        return {"state": got["state"], "words": got["words"], "subnets": []}
    out = []
    for s, shared in D._subnets(got["config"], family):
        comment = (s.get("user-context") or {}).get("comment") if isinstance(
            s.get("user-context"), dict) else ""
        out.append({"id": s.get("id"), "prefix": s.get("subnet", ""), "shared": shared or "",
                    "comment": str(comment or "")[:80], "family": family})
    return {"state": "ok", "words": "", "subnets": out}


def subnet_label(s: dict) -> str:
    more = [f"Kea subnet {s['id']}"]
    if s.get("shared"):
        more.append(f"shared network {s['shared']}")
    if s.get("comment"):
        more.append(s["comment"])
    return f"{s['prefix']} ({', '.join(more)})"


def _subnet_found(address: str, s: dict) -> dict:
    svc = "DHCPv6" if s.get("family") == "IPv6" else "DHCPv4"
    return {"what": f"the subnet of Mercury's DHCP containing {address}",
            "value": subnet_label(s), "source": f"Kea's {svc} configuration, read now"}


def dhcp_subnet_for(network: str, address: str, chosen: str = "", *, kea=None,
                    cache: dict = None) -> dict:
    """The subnet of the network's DHCP holding *address* (B1: found by code, never asked of a
    person or a model): ``{"state", "subnet", "candidates", "choices", "words", "found"}``.

    *state* ``found`` (one subnet, or the one *chosen* among several), ``several`` (more than
    one contains it and none is chosen: *choices* each ``{"label", "value"}``, *value* the
    subnet's prefix, what the plan's ``subnet`` takes), ``none`` ("192.0.2.50 is in no subnet
    Mercury's DHCP serves"), ``not_in_chosen`` (*chosen* is not one that contains it),
    ``unconfigured`` or ``unreadable`` (Kea, said). *found* the facts drawn with where each
    came from. *chosen* is Kea's number for the subnet or its prefix. A read: nothing is
    written."""
    out = {"state": "", "subnet": None, "candidates": [], "choices": [], "words": "",
           "found": []}
    try:
        family = _family(address)
    except ValueError:
        return dict(out, state="none", words=f"{said(address)} is not an address")
    got = kea_subnets(network, family, kea=kea, cache=cache)
    if got["state"] != "ok":
        return dict(out, state=got["state"], words=got["words"])
    inside = [s for s in got["subnets"] if _contains(s["prefix"], address)]
    out["candidates"] = inside
    if not inside:
        return dict(out, state="none", words=(
            f"{address} is in no subnet Mercury's DHCP serves (Kea's "
            f"{'DHCPv6' if family == 'IPv6' else 'DHCPv4'} configuration, read now: "
            f"{len(got['subnets'])} subnets)"))
    choices = [{"label": subnet_label(s), "value": s["prefix"]} for s in inside]
    if chosen:
        hit = [s for s in inside if str(s["id"]) == chosen or same_prefix(s["prefix"], chosen)]
        if len(hit) != 1:
            return dict(out, state="not_in_chosen", choices=choices, words=(
                f"{address} is not in the subnet {chosen}: of the subnets Mercury's DHCP "
                f"serves, {listed(c['label'] for c in choices)} "
                f"{'contains' if len(choices) == 1 else 'contain'} it"))
        inside = hit
    if len(inside) > 1:
        return dict(out, state="several", choices=choices, words=(
            f"{address} is in {len(inside)} of the subnets Mercury's DHCP serves: "
            f"{listed(c['label'] for c in choices)}. Which one should hold it?"))
    s = inside[0]
    return dict(out, state="found", subnet=s, words=f"{address} is in {subnet_label(s)}",
                found=[_subnet_found(address, s)])


def _contains(prefix: str, address: str) -> bool:
    try:
        return ipaddress.ip_address(address) in ipaddress.ip_network(prefix, strict=False)
    except ValueError:
        return False


def same_prefix(a: str, b: str) -> bool:
    try:
        return ipaddress.ip_network(a, strict=False) == ipaddress.ip_network(b, strict=False)
    except ValueError:
        return False


def netbox_prefix_found(address: str) -> list:
    """The NetBox prefix most specific among those containing *address*, as a found fact
    (`modules/ai/netbox_reads.py`'s read of IPAM › Prefixes): one fact, its absence a fact too,
    NetBox not configured nothing, a failed read said. A read (one GET)."""
    from modules.ai import netbox_reads

    got = netbox_reads.read("netbox_prefixes", {"contains": address})
    what = f"NetBox's prefix containing {address}"
    if got["state"] == "unconfigured":
        return []
    if got["state"] != "ok":
        return [{"what": what, "value": f"not read: {got['why']}", "source": got["source"]}]
    rows = sorted(got["rows"], key=lambda r: prefixlen(r.get("prefix")), reverse=True)
    if not rows:
        return [{"what": what, "value": f"none: {got['said']}", "source": got["source"]}]
    top = rows[0]
    more = ", ".join(x for x in (top.get("description") or "", top.get("site") or "") if x)
    return [{"what": what, "value": f"{top.get('prefix')}" + (f" ({more})" if more else ""),
             "source": got["source"]}]


def prefixlen(prefix) -> int:
    try:
        return ipaddress.ip_network(str(prefix), strict=False).prefixlen
    except ValueError:
        return -1


def _reservation_values(p: dict) -> dict:
    family = "IPv6" if ipaddress.ip_address(p["address"]).version == 6 else "IPv4"
    return {"op": "add", "family": family, "subnet": p["subnet"], "key": "hw-address",
            "identity": p["mac"], "address": p["address"], "hostname": p["hostname"]}


def _owner_refusal(network: str) -> str:
    """The DHCP page's own check (C1181), its one home (`dhcp_reservations.owner_refusal`): a
    reservation is made on the network owning the Kea, never from one inheriting it."""
    from modules import dhcp_reservations as D

    return D.owner_refusal(network)


def _reservation_preview(network: str, p: dict) -> dict:
    """The reservation's own preview (`dhcp_reservations.plan`) on the subnet Mercury found for
    the address (`dhcp_subnet_for`, B1), or the person's choice among several: ``resolved``
    names it (the plan's hash binds it, `plan_hash`), and ``found`` what was found and from
    where (Kea's subnet; NetBox's prefix, when NetBox holds one), drawn first among the checks.
    Several subnets, none, or a choice that is not one is refused in plain words, with the
    candidates as ``choices``."""
    from modules import dhcp_reservations as D

    why = _owner_refusal(network)
    if why:
        return {"ok": False, "refused": why}
    home = dhcp_subnet_for(network, p["address"], p.get("subnet") or "")
    if home["state"] != "found":
        return {"ok": False, "refused": home["words"], "code": home["state"],
                "choices": home["choices"]}
    q = dict(p, subnet=str(home["subnet"]["id"]))
    got = D.plan(network, _reservation_values(q))
    if not got.get("ok"):
        return {"ok": False, "refused": got.get("refused") or "the reservation's own preview "
                                                                "refused it"}
    found = list(home["found"]) + netbox_prefix_found(p["address"])
    return {"ok": True, "hash": got["hash"], "resolved": {"subnet": q["subnet"]},
            "found": found, "drawn": {
                "title": got.get("title") or "", "change": got.get("change") or "",
                "found": found,
                "checks": [f"Found: {f['value']}, {f['what']} ({f['source']})" for f in found]
                + [str(c) for c in got.get("checks") or []],
                "not_done": [str(c) for c in got.get("not_done") or []]}}


def _reservation_apply(network: str, p: dict, confirmed: str, *, actor: str,
                       reason: str, plan: dict = None) -> dict:
    """The reservation's own apply (`dhcp_reservations.apply`): its own hash re-checked, the
    file tested, written and reloaded, read back (its verify), committed (its record, which
    names the plan run and, for a plan the AI proposed, who asked: `plan_trailers`, C3698).
    *p* carries the subnet the approved preview resolved (`_run`); one that does not is
    resolved again, and refused unless it is found."""
    from modules import dhcp_reservations as D

    why = _owner_refusal(network)
    if why:
        return {"ok": False, "outcome": "refused", "words": why, "receipt": {}}
    if not str(p.get("subnet") or "").isdigit():
        home = dhcp_subnet_for(network, p["address"], p.get("subnet") or "")
        if home["state"] != "found":
            return {"ok": False, "outcome": "refused", "words": home["words"], "receipt": {}}
        p = dict(p, subnet=str(home["subnet"]["id"]))
    got = D.apply(network, _reservation_values(p), confirmed, actor=actor, reason=reason,
                  trailers=plan_trailers(plan))
    receipt = {"outcome": got.get("outcome"), "commit": got.get("commit"),
               "rolled_back": got.get("rolled_back"), "at": got.get("at")}
    if not got.get("ok"):
        return {"ok": False, "outcome": got.get("outcome") or "failed",
                "words": got.get("error") or "the reservation was not made", "receipt": receipt}
    return {"ok": True, "outcome": "done", "receipt": receipt,
            "words": f"reserved {p['address']} for {p['mac']}: read back from Kea, recorded"}


def _description_patch(p: dict):
    from modules.nsot import intent_patch

    patch, why = intent_patch.parse({"hostname": p["device"], "operations": [{
        "op": "set_description", "interface": p["interface"], "description": p["description"]}]})
    if patch is None:
        raise Refused("wrong_shape", f"the description change is refused by intent's own "
                                     f"patch schema: {why}")
    return patch


def _description_preview(network: str, p: dict, *, candidate: dict = None) -> dict:
    """The description change's own preview: intent's own patch (`intent_patch.preview`) on
    committed intent. ``candidate`` is the patched text, handed to a deploy step of the same plan
    so its program is computed from intent with the description in it (C4384: "change a
    description, then deploy" was refused as a change the deploy could not see), as an intent
    change's is (`_intent_edit_preview`). Writes nothing."""
    from modules.nsot import intent_patch

    try:
        patch = _description_patch(p)
    except Refused as exc:
        return {"ok": False, "refused": str(exc)}
    if p["device"] in (candidate or {}):
        return {"ok": False, "refused": (
            f"an earlier step of this plan changes {p['device']}'s intent already: one intent "
            "change per device in a plan, so several changes to one device go in one "
            "intent-edit step")}
    # The Intent tab's own authority check (`sdn.authority`, its route DIRECT): a device only
    # its SDN controller configures is never edited here, naming its controller.
    from modules.device import load_saved_devices
    from modules.nsot import listref
    from modules.sdn import authority
    try:
        rows = load_saved_devices(listref.resolve(network).csv_path)
    except Exception as exc:                          # noqa: BLE001 (refused, said)
        return {"ok": False, "refused": f"{network}'s inventory could not be read "
                                        f"({type(exc).__name__}), so who configures "
                                        f"{p['device']} is not known"}
    managed = authority.refusal(network, [p["device"]], rows)
    if managed:
        return {"ok": False, "refused": managed["error"]}
    got = intent_patch.preview(network, p["device"], patch)
    if not got.get("ok"):
        return {"ok": False, "refused": got.get("error") or got.get("message") or
                "the intent change's own preview refused it"}
    if not got.get("changed"):
        return {"ok": False, "refused": got.get("message") or "intent already holds it"}
    return {"ok": True, "hash": _digest({"base": got["base"], "patch": got["patch"],
                                         "yaml": got["yaml"]}),
            "base": got["base"], "candidate": {p["device"]: got["yaml"]},
            "drawn": {"title": f"{p['device']} {p['interface']}: description "
                               f"\"{p['description']}\"",
                      "change": "; ".join(c.get("summary") or "" for c in got.get("changes")
                                          or []),
                      "checks": [f"intent's version {got['base'][:12]}, the one patched"],
                      "not_done": [f"deploys nothing by itself: {p['device']} changes only "
                                   "when a deploy step of this plan, or a person's Deploy…, "
                                   "sends this intent"]}}


def _description_apply(network: str, p: dict, confirmed: str, *, actor: str,
                       reason: str, plan: dict = None) -> dict:
    """Intent's own commit (`intent_patch.commit`), on the version previewed (refused if intent
    moved); verified by reading intent back: the same patch then changes nothing."""
    from modules.nsot import intent_patch

    now = _description_preview(network, p)
    if not now.get("ok") or now.get("hash") != confirmed:
        return {"ok": False, "outcome": "moved", "receipt": {}, "words": (
            f"{p['device']}'s intent is not the one approved (approved {confirmed}, now "
            f"{now.get('hash') or now.get('refused')}): nothing was committed")}
    patch = _description_patch(p)
    got = intent_patch.commit(network, p["device"], patch, reason, now["base"], actor,
                              source=PLAN_SOURCE, extra_trailers=plan_trailers(plan))
    receipt = {"commit": got.get("commit") or got.get("sha") or "", "stage": got.get("stage")}
    if not got.get("ok"):
        return {"ok": False, "outcome": "failed", "receipt": receipt,
                "words": got.get("error") or "intent's commit refused it"}
    back = intent_patch.preview(network, p["device"], patch)
    if not back.get("ok") or back.get("changed"):
        return {"ok": False, "outcome": "unverified", "receipt": receipt, "words": (
            f"committed, and {p['device']}'s intent read back does not hold the description")}
    return {"ok": True, "outcome": "done", "receipt": receipt, "words": (
        f"{p['device']} {p['interface']}'s description committed to intent, read back")}


# ── A device's NetBox status (C4422) ────────────────────────────────────────────────────────

def _netbox_status_refusal(value) -> str:
    from modules.netbox_ops import SETTABLE, STATUSES

    if isinstance(value, str) and value in SETTABLE:
        return ""
    if value in STATUSES:
        return "Decommissioning is Retire's, never a plan's"
    return "not one of NetBox's statuses"


NETBOX_STATUS = Param("status", "one of NetBox's device statuses: active, offline, planned, "
                                "staged, failed or inventory (decommissioning is Retire's)",
                      _netbox_status_refusal)


def _list_name(network: str) -> str:
    from modules.nsot import listref

    return listref.resolve(network).name


def _netbox_preview_facts(network: str, facts_of, tab: str):
    """A NetBox step's preview facts, read by the NetBox tab's own *facts_of(list_name)*
    (`netbox_ops`'s status, address and device facts): ``(facts, None)``, or ``(None,
    refusal)`` while NetBox is not configured, the facts are refused, or NetBox writes are off:
    a plan never turns the master switch on (the tab's *tab*, whose confirm may). Writes
    nothing."""
    from modules import netbox_ops
    from modules.netbox_guard import writes_allowed

    if not netbox_ops.configured():
        return None, {"ok": False, "refused": "NetBox is not configured (Settings › "
                                              "Installation › Connections)"}
    try:
        facts = facts_of(_list_name(network))
    except netbox_ops.Refused as exc:
        return None, {"ok": False, "refused": exc.payload.get("error") or str(exc)}
    if not writes_allowed():
        return None, {"ok": False, "refused": (
            "NetBox writes are off for every network (Writes allowed, on Settings › "
            "Installation › Connections, NetBox connection): a plan never turns them on; turn "
            f"them on there, or use {tab}, whose confirm may")}
    return facts, None


def _netbox_write_step(network: str, p: dict, confirmed: str, *, actor: str, reason: str,
                       plan, facts_of, write, doing: str, change: str, unset: str):
    """A NetBox step's write: its facts read again by *facts_of(list_name)* holding the
    network's NetBox writer, refused, naming both hashes, if they moved since the plan was
    approved, then *write* (`netbox_ops`'s, the one home the NetBox tab's confirm shares) as
    *actor*, its authority the plan's (`plan_authority`) and *change*. ``(facts, got, None)``,
    or ``(None, None, refusal)`` with nothing written; *unset* begins the refusal of a busy
    writer."""
    from modules import netbox_guard as nbg
    from modules import netbox_ops

    list_name = _list_name(network)
    try:
        with nbg.list_writer(list_name, doing, actor):
            try:
                facts = facts_of(list_name)
            except netbox_ops.Refused as exc:
                return None, None, {"ok": False, "outcome": "moved", "receipt": {}, "words": (
                    f"{p['device']}'s NetBox record is not the one approved "
                    f"({exc.payload.get('error') or exc}): nothing was written")}
            if _digest(facts["plan"]) != confirmed:
                return None, None, {"ok": False, "outcome": "moved", "receipt": {}, "words": (
                    f"{p['device']}'s NetBox record moved since the plan was approved "
                    f"(approved {confirmed}, now {_digest(facts['plan'])}): nothing was "
                    "written")}
            authority = (f"{plan_authority(plan, actor)}: {change}"
                         + (f" ({reason})" if reason else ""))
            got = write(list_name, facts, actor, authority)
    except nbg.NetBoxBusy as exc:
        return None, None, {"ok": False, "outcome": "refused", "receipt": {},
                            "words": f"{unset}: {exc}; nothing was written"}
    return facts, got, None


def _netbox_status_preview(network: str, p: dict) -> dict:
    """Set status's own preview (`netbox_ops.status_facts`, the NetBox tab's): the device's
    NetBox record and its status now. Refused while NetBox writes are off (`_netbox_preview_
    facts`). Writes nothing."""
    from modules import netbox_ops

    facts, refused = _netbox_preview_facts(network, lambda ln: netbox_ops.status_facts(
        ln, p["device"], p["status"]), "Set status… on the device's NetBox tab")
    if refused:
        return refused
    rec, was = facts["record"], netbox_ops.STATUSES.get(facts["record"]["status"],
                                                        facts["record"]["status"] or "none")
    to = netbox_ops.STATUSES[p["status"]]
    return {"ok": True, "hash": _digest(facts["plan"]),
            "drawn": {"title": f"{p['device']} in NetBox: status {was} → {to}",
                      "change": f"NetBox device {rec['id']}'s status, from {was} to {to}",
                      "checks": [f"NetBox device {rec['id']} read: named {p['device']}, "
                                 f"status {was}", "NetBox writes are on"],
                      "not_done": ["only the record's status changes: no device is reached "
                                   "and nothing in git changes"]}}


def _netbox_status_apply(network: str, p: dict, confirmed: str, *, actor: str,
                         reason: str, plan: dict = None) -> dict:
    """Set status's own write (`netbox_ops.write_status`, the one home the tab's confirm shares),
    on the record previewed (refused if its status moved), holding the network's NetBox writer;
    verified by reading the record back; recorded in Mercury's modification record, whose
    authority names the plan run and, for a plan the AI proposed, who asked (C3698)."""
    from modules import netbox_ops

    facts, got, refused = _netbox_write_step(
        network, p, confirmed, actor=actor, reason=reason, plan=plan,
        facts_of=lambda ln: netbox_ops.status_facts(ln, p["device"], p["status"]),
        write=netbox_ops.write_status, doing=f"setting {p['device']}'s NetBox status",
        change=f"set {p['device']}'s NetBox status to {p['status']}", unset="not set")
    if refused:
        return refused
    receipt = {"netbox_device": facts["record"]["id"], "from": got.get("from"),
               "to": got.get("to"), "read_back": got.get("now")}
    if not got.get("ok"):
        return {"ok": False, "outcome": "failed", "receipt": receipt,
                "words": got.get("error") or "the status was not set"}
    return {"ok": True, "outcome": "done", "receipt": receipt, "words": (
        f"{p['device']}'s NetBox status set to {netbox_ops.STATUSES[p['status']]}, read back "
        "from NetBox; its before in the modification record")}


# ── A NetBox record created: a planned device's address, a planned device (C3706) ────────────

def _cidr(value) -> str:
    """An IPv4 or IPv6 address with its prefix length (192.0.2.10/24, 2001:db8::10/64)."""
    import ipaddress

    if not isinstance(value, str):
        return kind_of(value)
    if "/" not in value:
        return "an address without its prefix length"
    try:
        ipaddress.ip_interface(value)
    except ValueError:
        return said(value)
    return ""


def _optional(check):
    """*check*, with ``""`` (left out) allowed."""
    def refusal(value) -> str:
        return "" if value == "" else check(value)
    return refusal


#: A name NetBox holds (a site, a role, a model): one line of printable text, as the NetBox
#: tab's Plan a device takes it (`netbox_ops.DEVICE_FIELDS`, at most 64 characters).
_NETBOX_NAME = re.compile(r"[ -~]{1,64}\Z")
NETBOX_ADDRESS = Param("address", "an IPv4 or IPv6 address with its prefix length "
                                  "(192.0.2.10/24)", _cidr)
NETBOX_SITE = Param("site", "the site's name as NetBox holds it, or the network's own name "
                            "(the import makes that site)", _text(_NETBOX_NAME, "a site name"))
NETBOX_ROLE = Param("role", "the role's name as NetBox holds it, or Router, Switch or "
                            "Firewall (the import makes those)", _text(_NETBOX_NAME, "a role"))
NETBOX_MAKER = Param("manufacturer", "the manufacturer's name (made in NetBox where it holds "
                                     "none by that name)", _text(_NETBOX_NAME, "a manufacturer"))
NETBOX_MODEL = Param("model", "the model's name (made in NetBox where it holds none by that "
                              "name)", _text(_NETBOX_NAME, "a model"))
NETBOX_PLATFORM = Param("platform", "optional: the platform's name as NetBox holds it",
                        _optional(_text(_NETBOX_NAME, "a platform")))
NETBOX_DEVICE_ADDRESS = Param("address", "optional: its management address with its prefix "
                                         "length (192.0.2.10/24); needs its interface",
                              _optional(_cidr))
NETBOX_DEVICE_INTERFACE = Param("interface", "optional, with the address: the interface it is "
                                             "on, in the platform's shape (GigabitEthernet1)",
                                _optional(_text(_IFNAME, "an interface name")))


def _netbox_made_words(plan: dict) -> str:
    """What a NetBox write's dry run makes and changes, in words."""
    made, changed = len(plan.get("creates") or []), len(plan.get("updates") or [])
    return (f"{made} object{'s' if made != 1 else ''} created, {changed} "
            f"updated in NetBox, each recorded as Mercury's")


def _netbox_address_facts(p: dict):
    from modules import netbox_ops

    return lambda ln: netbox_ops.address_facts(ln, p["device"], p["address"], p["interface"])


def _netbox_address_preview(network: str, p: dict) -> dict:
    """Plan an address's own preview (`netbox_ops.address_facts`, the NetBox tab's): the
    planned device's record, the interface, and what the write makes, its own dry run. Writes
    nothing."""
    facts, refused = _netbox_preview_facts(network, _netbox_address_facts(p),
                                           "Plan an address… on the device's NetBox tab")
    if refused:
        return refused
    rec = facts["record"]
    return {"ok": True, "hash": _digest(facts["plan"]),
            "drawn": {"title": f"{p['device']} in NetBox: {facts['status']} on "
                               f"{facts['interface']}",
                      "change": (f"NetBox device {rec['id']}'s primary IPv{facts['family']} "
                                 f"address, {facts['status']} on {facts['interface']}: "
                                 f"{_netbox_made_words(facts['plan'])}"),
                      "checks": [f"NetBox device {rec['id']} read: named {p['device']}, "
                                 f"Planned, no primary IPv{facts['family']} address",
                                 "NetBox writes are on"],
                      "not_done": ["only NetBox changes: no device is reached and nothing in "
                                   "git changes"]}}


def _netbox_address_apply(network: str, p: dict, confirmed: str, *, actor: str,
                          reason: str, plan: dict = None) -> dict:
    """Plan an address's own write (`netbox_ops.write_address`), on the record previewed
    (refused if it moved), each object it makes tagged and recorded as Mercury's, then the
    record's primary read back."""
    from modules import netbox_ops

    facts, got, refused = _netbox_write_step(
        network, p, confirmed, actor=actor, reason=reason, plan=plan,
        facts_of=_netbox_address_facts(p), write=netbox_ops.write_address,
        doing=f"planning {p['device']}'s address in NetBox",
        change=f"plan {p['address']} on {p['device']} {p['interface']}", unset="not planned")
    if refused:
        return refused
    receipt = {"netbox_device": facts["record"]["id"], "to": facts["status"],
               "read_back": got.get("now"), "wrote": got.get("wrote") or []}
    if not got.get("ok"):
        return {"ok": False, "outcome": "failed", "receipt": receipt,
                "words": got.get("error") or "the address was not planned"}
    return {"ok": True, "outcome": "done", "receipt": receipt, "words": (
        f"{p['device']}'s NetBox record holds {facts['status']} on {facts['interface']} as its "
        "primary address, read back from NetBox")}


def _netbox_device_facts(p: dict):
    from modules import netbox_ops

    fields = {k: p.get(k, "") for k in netbox_ops.DEVICE_FIELDS}
    return lambda ln: netbox_ops.device_facts(ln, p["device"], fields)


def _netbox_device_preview(network: str, p: dict) -> dict:
    """Plan a device's own preview (`netbox_ops.device_facts`, the NetBox page's): a Planned
    record named for the device, what it is made from, and what the write makes, its own dry
    run. No driver is needed and no device is reached. Writes nothing."""
    facts, refused = _netbox_preview_facts(network, _netbox_device_facts(p),
                                           "Plan a device… on the NetBox page")
    if refused:
        return refused
    f, address = facts["fields"], facts["address"]
    return {"ok": True, "hash": _digest(facts["plan"]),
            "drawn": {"title": f"{p['device']} in NetBox: a Planned record",
                      "change": (f"a NetBox device {p['device']}, Planned, at {f['site']}, "
                                 f"role {f['role']}, {f['manufacturer']} {f['model']}"
                                 + (f", platform {f['platform']}" if f["platform"] else "")
                                 + (f", {address['status']} on {address['interface']}"
                                    if address else "")
                                 + f": {_netbox_made_words(facts['plan'])}"),
                      "checks": [f"NetBox holds no device named {p['device']}",
                                 f"the site, role and platform are NetBox's, or the import's "
                                 "own", "NetBox writes are on"],
                      "not_done": ["only NetBox changes: no device is reached, none is "
                                   "onboarded, and nothing in git changes"]}}


def _netbox_device_apply(network: str, p: dict, confirmed: str, *, actor: str,
                         reason: str, plan: dict = None) -> dict:
    """Plan a device's own write (`netbox_ops.write_device`), refused if what it would make
    moved, each object it makes tagged and recorded as Mercury's, then the record read back by
    its name."""
    from modules import netbox_ops

    facts, got, refused = _netbox_write_step(
        network, p, confirmed, actor=actor, reason=reason, plan=plan,
        facts_of=_netbox_device_facts(p), write=netbox_ops.write_device,
        doing=f"planning {p['device']} in NetBox", change=f"plan the device {p['device']}",
        unset="not planned")
    if refused:
        return refused
    receipt = {"netbox_device": facts["record"]["id"], "read_back": got.get("now"),
               "wrote": got.get("wrote") or [], "in_inventory": got.get("in_inventory")}
    if not got.get("ok"):
        return {"ok": False, "outcome": "failed", "receipt": receipt,
                "words": got.get("error") or "the device was not planned"}
    return {"ok": True, "outcome": "done", "receipt": receipt, "words": (
        f"{p['device']} planned in NetBox (device {facts['record']['id']}, Planned), read back "
        "from NetBox")}


#: Add device by ZTP, its words a plan says (C3078's tier 3, the operator, 2026-11-14).
ZTP_LATER = ("Verify waits for the device to boot and fetch its bootstrap, and is its own "
             "approval on the device's page: its program is read from the device then, so it "
             "cannot be bound into this plan's hash now")
ZTP_SECRET = ("the device's one-time credential is Mercury's: minted at Create and never "
              "shown here, in the plan or to the assistant")


def _ztp_data(network: str, p: dict) -> dict:
    """Add device's form as the ZTP path sends it, from the plan's parameters, through Add
    device's own mapping (`routes.onboard_v2.form_of`: its fields and the network's inventory
    source); what the form leaves to Mercury stays empty, for `build_plan` to derive or refuse.
    A *gateway* given is the DHCP relay's own address (C3650): the bootstrap config's gateway
    and option 3 (``ztp_router`` ``relay``), held to Add device's own relay check
    (`onboard.ztp_relayed_choice`: refused on a subnet that is not relayed, or naming another
    address than the relay's); left out, Mercury's own ZTP segment, with no option 3."""
    from routes.onboard_v2 import form_of

    gateway = p.get("gateway") or ""
    return form_of({"list_name": network, "hostname": p["hostname"],
                    "platform": p["platform"], "role": p["role"], "address_source": "ztp",
                    "mgmt_ip": p["address"], "mgmt_mac": p["mac"], "domain": p["domain"],
                    "manager_gateway": gateway, "ztp_router": "relay" if gateway else ""})


def _ztp_built(network: str, p: dict, secret: str):
    from modules.nsot.onboard import build_plan
    from routes.onboard import _plan_args

    return build_plan(**_plan_args(_ztp_data(network, p), network, secret=secret))


def _ztp_preview(network: str, p: dict) -> dict:
    """Add device's own plan (`onboard.build_plan`, with the placeholder secret its review
    uses, so no credential is minted or shown): refused while it is not onboardable; its hash
    the review's own (`onboard.plan_fingerprint` over `plan_shown`), the one Create re-checks
    under its hold."""
    from modules.nsot.onboard import plan_fingerprint, plan_shown

    try:
        built = _ztp_built(network, p, "PLACEHOLDER-not-the-real-credential")
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        return {"ok": False, "refused": f"Add device's own plan failed: {type(exc).__name__}: "
                                        f"{exc}"}
    if not built.onboardable:
        return {"ok": False, "refused": "Add device's own plan refuses it: "
                                        + "; ".join(built.blocking_reasons)}
    shown = plan_shown(built)
    s = built.summary or {}
    return {"ok": True, "hash": plan_fingerprint(shown), "shown": shown, "drawn": {
        "title": f"Create {p['hostname']} by ZTP, reserving {p['address']} for {p['mac']}",
        "change": ("its identity and intent committed, its one-time credential minted, its "
                   f"DHCP reservation {s.get('reservation_state') or 'written'}"),
        "checks": [str(a) for a in s.get("advisories") or []],
        "not_done": [ZTP_LATER, ZTP_SECRET]}}


def _ztp_apply(network: str, p: dict, confirmed: str, *, actor: str, reason: str) -> dict:
    """Add device's own Create (`routes.onboard.create_run`): the hostname held, the plan
    rebuilt and refused unless it is the one previewed, then its steps (the credential minted
    and staged, identity and intent committed, the reservation written, the config rendered).
    Passed only when every one of them ran (its own verify: the reservation `written` or
    `unchanged`); its record is the intent commit and Kea's. The device is then pending."""
    from routes.onboard import create_run

    now = _ztp_preview(network, p)
    if not now.get("ok") or now.get("hash") != confirmed:
        return {"ok": False, "outcome": "moved", "receipt": {}, "words": (
            f"Add device's plan for {p['hostname']} is not the one approved (approved "
            f"{confirmed}, now {now.get('hash') or now.get('refused')}): nothing was created")}
    got, _status = create_run(dict(_ztp_data(network, p), shown=now["shown"],
                                   fingerprint=now["hash"]), actor)
    receipt = {"failed_at": got.get("failed_at") or "", "reason": got.get("reason") or "",
               "reserve_record": got.get("reserve_record") or ""}
    if not got.get("ok") or got.get("failed_at"):
        return {"ok": False, "outcome": "failed", "receipt": receipt, "words": (
            got.get("error") or got.get("reason") or
            f"Create stopped at {got.get('failed_at') or 'a step'}")}
    return {"ok": True, "outcome": "done", "receipt": receipt, "words": (
        f"{p['hostname']} created and pending: {ZTP_LATER}")}


_PLATFORM = re.compile(r"[a-z0-9][a-z0-9_-]{0,48}\Z")
_ROLE = re.compile(r"[a-z0-9][a-z0-9_-]{0,48}\Z")
_DOMAIN = re.compile(r"(?=.{1,253}\Z)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
                     r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+\Z")


ZTP_PARAMS = (
    Param("hostname", "the new device's name (1 to 63 letters, digits, `.`, `_` or `-`)",
          _text(_HOST, "a device name")),
    Param("platform", "the platform's NetBox slug, as Add device lists it (cisco-ios-xe)",
          _text(_PLATFORM, "a platform slug")),
    Param("role", "the device's role slug, as NetBox holds it (router, switch)",
          _text(_ROLE, "a role slug")),
    MAC, Param("address", "the address Mercury reserves for it, on Mercury's own ZTP segment "
                          "or a relayed subnet (one IPv4 or IPv6 address)", _address),
    Param("domain", "the device's domain name, lower case (example.net)",
          _text(_DOMAIN, "a domain name")),
    Param("gateway", "optional, and only for a device behind a DHCP relay: the relay's own "
                     "address on the device's subnet (one IPv4 or IPv6 address), its "
                     "bootstrap's gateway and its DHCP option 3; left out on Mercury's own "
                     "ZTP segment", _optional(_address)),
)
#: Mercury derives each when it is left out (`_ztp_data`).
ZTP_OPTIONAL = ("gateway",)


# ── The catalog's operations as steps (C3694: an incident's fix is a plan of them) ─────────

_INCIDENT = re.compile(r"(?:hi-[0-9a-f]{6,40}|resp-[0-9a-f]{6,40}|al-[a-z0-9][a-z0-9-]{0,63})\Z")
_PROPOSAL = re.compile(r"p[0-9]{1,6}\Z")
INCIDENT = Param("incident", "the id of the incident the plan fixes (hi-, resp- or al- and its "
                             "token)", _text(_INCIDENT, "an incident's id"))
PROPOSAL = Param("proposal", "the proposal line of the incident's record the plan is (p and a "
                             "number)", _text(_PROPOSAL, "a proposal's id"))


def _session_refusal(value) -> str:
    if not isinstance(value, str):
        return kind_of(value)
    if len(value) > 60 or any(ch not in "0123456789abcdefABCDEF.:[]" for ch in value):
        return said(value)
    return ""


#: The collector step's session (its device's end, as the close helper's dry run names it):
#: Mercury derives it at Approve, and the plan's hash binds it, so the session closed is the
#: one the approval bound, refused naming both if it moved (as `resubscribe_v2.close_confirm`
#: binds the card's).
SESSION = Param("session", "the collector's session from the device, as the close helper's dry "
                           "run named it when the plan was approved (Mercury derives it)",
                _session_refusal)


def _catalog_params(key: str) -> tuple:
    """A catalog operation's step parameters: the incident and its proposal, then exactly the
    catalog's own schema (`catalog.CATALOG`), held by the catalog's own checks; the collector
    step also its session (`SESSION`, derived)."""
    from modules.heal import resubscribe as R
    from modules.heal.catalog import CATALOG

    return ((INCIDENT, PROPOSAL) + tuple(CATALOG[key].params)
            + ((SESSION,) if key in R.COLLECTOR_STEP_KEYS else ()))


def collector_session(network: str, device: str, subs) -> dict:
    """``{"session", "refused", "local", "quiet_s", "dry_run"}``: the session the collector step
    would close now, its device's end as the close helper's DRY RUN names it (`resubscribe.plan`
    with ``collector``: it closes nothing), with the collector's end, how long it has been
    quiet and the dry run's own words, or why there is none. Asked when the plan is proposed,
    inside the job recording it (`read_sessions`, kept with the proposal and drawn
    from it, C3725), at Approve and again at the step's preview and apply, never on a page
    draw."""
    from modules.heal import resubscribe as R

    # The close alone names the session (`close_only`: the same dry run, without the
    # receiver removal's measurement, which is the re-subscribe's own preview's to ask).
    got = R.plan(network, device, list(subs), collector=True, close_only=True)
    close = got.get("close") or {}
    remote = str(close.get("remote") or "")
    if got.get("ok") and got.get("nothing_to_close"):
        # Nothing stale to close (the review of 2026-11-16): the collector step alone passes
        # on it, said; ``nothing`` carries why, and no session is bound.
        return {"session": "", "refused": "", "nothing": str(got["nothing_to_close"]),
                "local": "", "quiet_s": None, "dry_run": ""}
    if not got.get("ok") or not remote:
        return {"session": "", "refused": "; ".join(got.get("refusals") or [])
                or "the collector's session could not be named", "local": "", "quiet_s": None,
                "dry_run": ""}
    return {"session": remote, "refused": "", "local": str(close.get("local") or ""),
            "quiet_s": close.get("quiet_s"),
            "dry_run": str((close.get("dry_run") or {}).get("words") or "")}


def read_sessions(network: str, steps: list, *, now: float = None) -> dict:
    """The collector session each collector step of a proposed plan closes, read ONCE, when the
    proposal is made, by the job making it (C3725; the operator, 2026-11-15: "Read the session
    in the plan's preflight (inside the background job, when the proposal is made), store it
    with the plan, and draw it from the stored record, so the page never waits"). *steps* are
    ``[{"operation", "params"}]`` in the catalog's form, the device among each step's
    parameters; the answer is ``{"<n>": {"session", "local", "quiet_s", "dry_run", "refused",
    "at"}}`` by step number, ``{}`` for a plan with no collector step, handed to
    `fixit.incident.record_proposal` (``sessions``), which keeps it and reads nothing. Each is
    the close helper's DRY RUN (`collector_session`: it closes nothing), its words masked; a
    read that fails is kept as its reason, never raised, so the proposal is still kept and
    says why it cannot run."""
    from modules.heal import resubscribe as R
    from modules.redact import redact_text

    at = time.time() if now is None else float(now)
    out = {}
    for n, s in enumerate(steps or (), 1):
        if not isinstance(s, dict) or s.get("operation") not in R.COLLECTOR_STEP_KEYS:
            continue
        p = s.get("params") or {}
        try:
            got = collector_session(network, p["device"], p.get("subscriptions") or [])
        except Exception as exc:                          # noqa: BLE001 (kept, never raised)
            log.error("plan engine: step %d's collector session was not read: %s", n, exc)
            got = {"session": "", "refused": f"the collector's sessions could not be read "
                                             f"({type(exc).__name__}: {exc})"}
        out[str(n)] = {"session": str(got.get("session") or ""),
                       "nothing": redact_text(str(got.get("nothing") or "")),
                       "local": str(got.get("local") or ""), "quiet_s": got.get("quiet_s"),
                       "dry_run": redact_text(str(got.get("dry_run") or "")),
                       "refused": redact_text(str(got.get("refused") or "")),
                       "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))}
    return out


def _catalog_preview(key: str):
    """A catalog step's preview: the operation's own preview held to its incident's scope and
    the heal guards; a repeat of what already failed in the incident passes, its risk the plan
    card's (C3919; `fixit.plan.step_preview`, a read)."""
    def preview(network: str, p: dict) -> dict:
        from modules.fixit import plan as FP
        from modules.heal import resubscribe as R

        got = FP.step_preview(network, key, p)
        bound = str(p.get("session") or "")
        if got.get("ok") and bound:
            # The collector step's session, bound at Approve: read again (the close helper's
            # dry run) and refused, naming both, when it moved since.
            now = collector_session(network, p["device"], p.get("subscriptions") or [])
            if key == R.CLOSE_KEY and now.get("nothing"):
                # The collector step alone: the approved session is gone, so nothing is
                # closed and nothing is bound; its run says so.
                return got
            if now["session"] != bound:
                return {"ok": False, "hash": "", "drawn": got.get("drawn") or {}, "refused": (
                    f"the collector's session moved since the plan was approved: the approval "
                    f"bound the session from {bound}, and the collector holds "
                    f"{('one from ' + now['session']) if now['session'] else 'none'} now"
                    + (f" ({now['refused']})" if now["refused"] else ""))}
        return got
    return preview


def _catalog_apply(key: str):
    """A catalog step's apply: the operation's OWN apply (`resubscribe.apply`), as the approver,
    holding the device, with each subscription's hash and the selection's from its plan read
    now and refused unless the selection's is the one approved (*confirmed*); its run record
    names the incident, the attempt and the proposal (`fixit.incident.run_link`), so the run is
    the incident's attempt. The collector step closes exactly the session the approval bound
    (its ``session``, in the plan's hash): read again when the step runs, and refused, naming
    both sessions, when it moved."""
    def apply(network: str, p: dict, confirmed: str, *, actor: str, reason: str,
              actor_verified: str = "", person: bool = False, plan: dict = None) -> dict:
        from modules.fixit import plan as FP
        from modules.heal import resubscribe as R

        readd = key == R.READD_KEY
        collector = key in R.COLLECTOR_STEP_KEYS
        # The collector step alone (the operator, 2026-11-16): the same close, nothing sent.
        close_only = key == R.CLOSE_KEY
        subs = [p["subscription"]] if readd else list(p["subscriptions"])
        now = R.plan(network, p["device"], subs, readd=readd, close_only=close_only)
        if not now.get("ok") or now.get("hash") != confirmed:
            return {"ok": False, "outcome": "moved", "receipt": {}, "words": (
                f"its program moved since it was approved (approved {confirmed}, now "
                f"{now.get('hash') or '; '.join(now.get('refusals') or []) or 'refused'}); "
                "nothing was sent")}
        program, close = now["hash"], ""
        if collector:
            withc = R.plan(network, p["device"], subs, collector=True, close_only=close_only)
            program = withc.get("hash") or ""
            close = str((withc.get("close") or {}).get("remote") or "")
            bound = str(p.get("session") or "")
            nothing = close_only and withc.get("ok") and withc.get("nothing_to_close")
            if nothing:
                # The collector step alone with nothing stale to close now (none at Approve, or
                # the approved session already gone): it closes nothing, so no session needs
                # binding; its run says so (the review of 2026-11-16).
                close = ""
            elif not bound or close != bound:
                return {"ok": False, "outcome": "moved", "receipt": {}, "words": (
                    f"the collector's session is not the one approved: the approval bound the "
                    f"session from {bound or 'no session'}, and the collector holds "
                    f"{('one from ' + close) if close else 'none to close'} now; nothing was "
                    "sent")}
        rec = R.apply(network, p["device"], subs, actor=actor, actor_verified=actor_verified,
                      person=person, confirmed={u["sub"]: u["hash"] for u in now["units"]},
                      program=program, previewed=",".join(subs), reason=reason, readd=readd,
                      collector=collector, previewed_close=close, close_only=close_only,
                      fixit=FP.run_link_of(network, p), plan_step=plan)
        ok = rec.get("state") == "done"
        words = R.OUTCOME_WORDS.get(rec.get("outcome") or "", "") or str(rec.get("why") or "")
        return {"ok": ok, "outcome": rec.get("outcome") or "", "words": words or (
                    "re-subscribed and verified" if ok else "it did not pass"),
                "receipt": {"run": rec.get("id") or "", "state": rec.get("state") or ""}}
    return apply


def _catalog_kinds() -> tuple:
    from modules.heal.catalog import CATALOG

    return tuple(StepKind(k, op.words, _catalog_params(k), _catalog_preview(k),
                          _catalog_apply(k), op.confirm_endpoint, announces=("privileged",),
                          as_person=True, names_plan=True,
                          optional=("session",) if any(p.name == "session"
                                                       for p in _catalog_params(k)) else ())
                 for k, op in CATALOG.items())


# ── Intent changes and their deploys (the operator, 2026-11-15; C3646, C3756) ──────────────
#
# "Lasting changes: the AI proposes an intent patch (YAML), and the existing intent -> Jinja ->
# deploy path does the rest. No new device-writing code." Two step kinds, each one of Mercury's
# existing paths:
#
# - **``intent-edit``**: a device and an intent patch, bulk intent's compare-and-set steps
#   (`bulk_intent`: each ``{path, before, after}``, its paths and their keying, a list item by
#   its ``name``), for any field the intent schema models. The path is held to the schema
#   (`bulk_intent.unknown_paths`), each *before* to what is COMMITTED, and the patched document
#   to the editor's whole check (`intent_edit.validate`, through `intent_edit.preview`: every
#   key where intent reads it, the feature packs, the secret guard, the sign-in account's
#   reference). Previewed as the masked intent diff and the render's; committed through the
#   editor's one write path (`intent_edit.commit`: `repo.save_host_vars`, so `repo.commit`,
#   its ``Actor:`` the approving person and ``Actor-Verified:`` how they were verified, as the
#   job carries it), on the version previewed; verified by reading committed intent back.
#   **A removal from intent** (a line the patched render no longer holds) is marked: the step
#   names each line a merge-only deploy leaves on the device (``device_keeps``, the editor's
#   ``diffs.not_removed``); it reaches the device only through a deploy step naming that
#   line's removal by its id (Mode B), with the approving person's reason.
# - **``intent-deploy``**: a device's deploy by THE deploy's planner (`routes.deploy.
#   plan_devices`, the same function), computed from the CANDIDATE intent when an earlier step
#   of the same plan changes that device's intent (`hostvars.proposed`: the patched document
#   read as committed), else from committed intent; its hash binds the program (unmasked,
#   `deploy.command_fingerprint` with the removals selected) and the capture it was compared
#   with, and the preview draws the program masked. At run time, after the intent commit, the
#   program is computed again from what is committed and the step refuses, naming what moved,
#   when it differs (`_run`, `_moved_parts`); then THE apply (`routes.deploy.apply_batch`)
#   exactly as a person's Deploy: merge-only, the selected removals (Mode B: only a shape
#   measured to remove exactly itself, `removal.with_removals`), each line needing a reason
#   (a removal, a dangerous line) given the approving person's reason (as heal's Approve
#   does, `heal.propose`), the device held, verify, rollback on failure, the receipt.
#
# In an incident's fix (`INCIDENT_FIX`) each is held to the incident's scope (its own device)
# and the heal guards a person's proposal is held to (`fixit.validate.check`: the device
# managed by Mercury, guard 3's planned work, holds and windows); a deploy that would cut
# Mercury's path to a device is refused, as heal's is.

#: The most compare-and-set changes one intent step holds: a person reads each at the preview.
MOST_CHANGES = 32
#: The most removals one deploy step selects.
MOST_REMOVALS = 64
#: The intent change's commit `Source:` (the description step's too).
PLAN_SOURCE = "plan"
#: The step kinds an incident's fix admits beside the catalog's operations.
FIX_ADMITTED = ("intent-edit", "intent-deploy")
_REMOVAL_ID = re.compile(r"[0-9a-f]{12}\Z")


def changes_of(value) -> tuple:
    """``(changes, why)``: an intent patch as a list of ``{"path": [names], "before", "after"}``
    (bulk intent's compare-and-set steps), or ``(None, why)``. *value* is the list, or its YAML
    text (the assistant's parameters are text). A path is a dotted text or a list of names; an
    absent value is bulk intent's ``{"__absent__": true}``. The path's place in the schema is
    the preview's to judge (`bulk_intent.unknown_paths`), naming it. Reads nothing."""
    if isinstance(value, str):
        import yaml
        try:
            value = yaml_load.safe_load(value)
        except yaml.YAMLError as exc:
            mark = getattr(exc, "problem_mark", None)
            return None, ("YAML that does not parse" + (
                f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""))
    if not isinstance(value, list):
        return None, kind_of(value)
    if not 1 <= len(value) <= MOST_CHANGES:
        return None, f"a list of {len(value)} changes, past 1 to {MOST_CHANGES}"
    out, seen = [], set()
    for n, c in enumerate(value, 1):
        if not isinstance(c, dict) or set(c) != {"path", "before", "after"}:
            return None, f"a list whose change {n} is not exactly {{path, before, after}}"
        from modules.nsot.bulk_intent import split_path
        path = split_path(c["path"]) if isinstance(c["path"], str) else c["path"]
        if (not isinstance(path, list) or not path
                or not all(isinstance(k, str) and k for k in path)):
            return None, f"a list whose change {n}'s path is not a path of names"
        if tuple(path) in seen:
            return None, f"a list whose change {n} decides {'.'.join(path)} a second time"
        seen.add(tuple(path))
        out.append({"path": list(path), "before": c["before"], "after": c["after"]})
    return out, ""


def _changes_refusal(value) -> str:
    return changes_of(value)[1]


def removal_ids(value) -> tuple:
    """``(ids, why)``: the removals a deploy step selects (Mode B), each by the id the deploy's
    preview gives its line (`removal.unit_id`, twelve hex digits): a list of them, or a text of
    them separated by commas or spaces; empty for none."""
    if isinstance(value, str):
        value = [v for v in re.split(r"[,\s]+", value) if v]
    if not isinstance(value, list):
        return None, kind_of(value)
    if len(value) > MOST_REMOVALS:
        return None, f"a list of {len(value)} removals, past {MOST_REMOVALS}"
    if not all(isinstance(v, str) and _REMOVAL_ID.match(v) for v in value):
        return None, "a list holding something that is not a removal's id"
    if len(set(value)) != len(value):
        return None, "a list naming one removal twice"
    return list(value), ""


def _removal_refusal(value) -> str:
    return removal_ids(value)[1]


def _or_empty(base: Param) -> Param:
    """*base*, or empty: a step's incident and proposal, given only in an incident's fix."""
    def refusal(value) -> str:
        return "" if value == "" else base.refusal(value)
    return Param(base.name, f"{base.takes}, in an incident's fix only (else left out)", refusal)


CHANGES = Param("changes", (
    f"the intent patch: 1 to {MOST_CHANGES} changes (a list, or its YAML text), each exactly "
    "{path, before, after}: the path of a field intent models (dotted names, a list item by its "
    "name, a routing process by its number, a VLAN by its id: "
    "interfaces.GigabitEthernet2.shutdown, routing.ospf.1.settings), the value intent holds "
    "there now, and the "
    "value it becomes; an absent value is {__absent__: true}. A new access list, prefix "
    "list, VLAN, user, track, VRF or IP SLA is added by naming it in the path, its before "
    "{__absent__: true}: the whole item (acls.<name>, after {type, entries}) or one field of it "
    "(acls.<name>.entries); an interface is never added. A configuration line intent "
    "does not model (a route-map and its match and set lines, an interface's ip policy "
    "route-map, any other line) is carried unmodelled and deployed as written: device-wide in "
    "unmodeled (a list of {line, children}), on an interface in "
    "interfaces.<name>.unmodeled (a list of lines); every unmodelled line the device will hold "
    "is also listed in unmodeled_ack.lines in the same change (the person approving the plan "
    "acknowledges them), or the deploy refuses it"), _changes_refusal)
REMOVE = Param("remove", (
    f"optional: the lines the deploy removes (Mode B), at most {MOST_REMOVALS}, each by the id "
    "the deploy's preview gives it; only a shape measured to remove exactly itself is removed, "
    "with the approving person's reason"), _removal_refusal)
STEP_INCIDENT, STEP_PROPOSAL = _or_empty(INCIDENT), _or_empty(PROPOSAL)


def _incident_scope(network: str, p: dict, what: str) -> str:
    """Why a step of an incident's fix may not act (``""`` outside one, or when it may): the
    incident has a page and names *p*'s device (a fix acts on its incident's own device), the
    device is Mercury's to change, and guard 3 (planned work, holds and windows) does not hold
    it: the checks a person's proposal is held to (`fixit.validate.check`). A read."""
    if not p.get("incident"):
        return ""
    from modules.fixit import plan as FP
    from modules.heal import guards
    from modules.inventory.management import refusal_for

    incident, why = FP._incident_for(network, p["incident"])   # noqa: SLF001 (the one lookup)
    if incident is None:
        return why
    device = p["device"]
    if not incident.device:
        return f"{incident.id} names no device, and {what} acts on one ({device} was proposed)"
    if device != incident.device:
        return (f"the step names the device {device}, and {incident.id} is {incident.device}'s: "
                "a step of an incident's fix acts on its incident's own device")
    why = refusal_for(network, device, what=what)
    if why:
        return why.removesuffix(" Nothing was sent.")
    g = guards.g3_planned(network, device, time.time())
    if g:
        return f"guard {g['guard']} ({g['name']}) holds {device}: {g['words']}"
    return ""


def _value_words(value) -> str:
    from modules.nsot import bulk_intent as B

    if B._is_absent(value):                           # noqa: SLF001 (bulk intent's own test)
        return "nothing (absent)"
    text = json.dumps(value, sort_keys=True, default=str)
    return text if len(text) <= 80 else text[:77] + "..."


def _one_line(value) -> str:
    """One value of a change as a diff line's text: a string as it is, anything else as
    compact JSON."""
    return value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)


def _change_lines(changes: list) -> list:
    """An intent patch as a diff a person reads (the operator, 2026-12-01: "present intent
    changes as a diff"; the card drew "path from [the whole list] to [the whole list]", cut at
    80 characters, so the one line a drain adds was hidden): ``[(sign, text)]``, the shape
    DHCP's previews draw (`op-diff`). Per change, its path (``@``); for a list, each item
    removed (``-``) and added (``+``) in order, and how many stay (`` ``); for any other value,
    the old (``-``, none when absent) and the new (``+``, none when removed). Masked by the
    caller. Reads nothing.

    A list is compared as a sequence (C4451): an ACL's entries swapped, or an item added
    again, is a change its card must show, and comparing by membership drew both as "2
    lines unchanged", an approval of what reads as nothing. A list whose order means
    nothing then shows a reorder as a line removed and added again: more than it changes,
    never less."""
    from difflib import SequenceMatcher

    from modules.nsot import bulk_intent as B

    out = []
    for c in changes:
        out.append(("@", ".".join(c["path"])))
        before, after = c["before"], c["after"]
        if isinstance(before, list) or isinstance(after, list):
            old = [] if B._is_absent(before) else list(before or [])   # noqa: SLF001
            new = [] if B._is_absent(after) else list(after or [])     # noqa: SLF001
            keys_new = [_one_line(i) for i in new]
            keys_old = [_one_line(i) for i in old]
            kept = 0
            for op, i1, i2, j1, j2 in SequenceMatcher(None, keys_old, keys_new,
                                                      autojunk=False).get_opcodes():
                if op == "equal":
                    kept += i2 - i1
                    continue
                out += [("-", k) for k in keys_old[i1:i2]]
                out += [("+", k) for k in keys_new[j1:j2]]
            if kept:
                out.append((" ", f"{kept} line{'s' if kept != 1 else ''} unchanged"))
            continue
        if not B._is_absent(before):                                   # noqa: SLF001
            out.append(("-", _one_line(before)))
        if not B._is_absent(after):                                    # noqa: SLF001
            out.append(("+", _one_line(after)))
    return out


def _masked(text: str) -> str:
    from modules.redact import redact_text

    return redact_text(text or "")


def _reads_as_secret(value) -> bool:
    """Whether any text inside *value* (a patch's values, at any depth) is one the mask changes
    (`redact_text`), so a screen would draw it masked."""
    if isinstance(value, str):
        return _masked(value) != value
    if isinstance(value, dict):
        return any(_reads_as_secret(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(_reads_as_secret(v) for v in value)
    return False


def _intent_edit_preview(network: str, p: dict, *, candidate: dict = None) -> dict:
    """The intent change's own preview: the patch held to the schema and to what is committed,
    the patched document through the editor's preview (its whole check, and the render against
    what is committed and against the device's capture), masked. Its hash binds the version
    patched, the patch and the patched text; ``candidate`` is that text, for a deploy step of
    the same plan (never drawn). Writes nothing."""
    import copy
    import difflib

    from modules.nsot import bulk_intent as B
    from modules.nsot import hostvars, intent_edit
    from modules.sdn import authority

    device = p["device"]
    changes, why = changes_of(p["changes"])
    if why:
        return {"ok": False, "refused": f"the intent patch is {why}"}
    if device in (candidate or {}):
        return {"ok": False, "refused": (
            f"an earlier step of this plan changes {device}'s intent already: one intent change "
            "per device in a plan, every change to it in that one step")}
    bad = B.unknown_paths(changes)
    if bad:
        return {"ok": False, "refused": _masked(
            "the intent patch names a path the intent schema does not model: "
            + ", ".join(".".join(path) for path in bad))}
    for refusal in (_incident_scope(network, p, "an intent change"),
                    authority.device_refusal(network, device)):
        if refusal:
            return {"ok": False, "refused": refusal}
    opened = intent_edit.open_doc(network, device)
    if not opened["ok"]:
        return {"ok": False, "refused": opened.get("error") or "no committed intent"}
    text, base = opened["yaml"], opened["base"]
    doc = hostvars.from_yaml(text)
    if not isinstance(doc, dict) or hostvars.to_yaml(doc) != text:
        return {"ok": False, "refused": (
            f"{device}'s committed intent is hand-formatted: it does not round-trip through "
            "Mercury's serialiser, so writing the patch would silently drop its comments or "
            "layout. Normalise the formatting… on its Configuration tab first")}
    moved = [c for c in changes if B._norm(B.get_path(doc, c["path"])) != B._norm(c["before"])]
    if moved:
        first = moved[0]
        return {"ok": False, "refused": _masked("the intent patch expects what intent no longer "
                                                "holds: " + "; ".join(
            f"{'.'.join(c['path'])}: the patch expects {_value_words(c['before'])}, and "
            f"{device}'s committed intent ({base[:12]}) holds "
            f"{_value_words(B.get_path(doc, c['path']))}" for c in moved[:6])),
            # C4386: the lead, in a person's words.
            "plain": _masked(
                f"Mercury won't do this: the plan was written for {device}'s intent as it is "
                f"not ({'.'.join(first['path'])}: the plan expected "
                f"{_value_words(first['before'])}, and intent holds "
                f"{_value_words(B.get_path(doc, first['path']))}). Ask again, so the plan is "
                f"written from {device}'s intent as it is")}
    after = copy.deepcopy(doc)
    unset = [".".join(c["path"]) for c in changes if not B.set_path(after, c["path"], c["after"])]
    if unset:
        return {"ok": False, "refused": _masked(
            "the intent patch cannot be placed at " + ", ".join(unset) + f": {device}'s intent "
            "holds no item of that name there (a patch never invents an interface)")}
    if B._norm(after) == B._norm(doc):
        return {"ok": False, "refused": f"{device}'s committed intent already holds the patch"}
    try:
        new_text = hostvars.canonical(hostvars.to_yaml(after), device)
    except ValueError as exc:
        return {"ok": False, "refused": _masked(str(exc))}
    if _reads_as_secret([[c["before"], c["after"]] for c in changes]):
        # Masked on every screen, so a person would approve a value they never saw.
        return {"ok": False, "refused": "the intent patch holds a value that reads as a secret: "
                                        "it would be masked, so approved unseen"}
    shown = intent_edit.preview(network, device, new_text)
    if not shown.get("ok"):
        where = (f" (line {shown['line']}, column {shown.get('column')})"
                 if shown.get("line") else "")
        return {"ok": False, "refused": _masked(
            f"the patched intent is refused by the editor's check{where}: "
            f"{shown.get('error') or shown.get('message') or 'refused'}")}
    diffs = shown.get("diffs") or {}
    keeps = [r["text"] for r in diffs.get("not_removed") or []
             if r.get("kind") == "keep" and r.get("text")]
    doc_diff = "".join(difflib.unified_diff(
        text.splitlines(True), new_text.splitlines(True), fromfile=f"committed ({device})",
        tofile=f"patched ({device})"))
    not_done = [f"deploys nothing by itself: {device} changes only when a deploy step of this "
                "plan, or a person's Deploy…, sends this intent"]
    if keeps:
        not_done.append(
            f"a merge-only deploy leaves on {device} what this removes from intent: "
            + "; ".join(keeps[:8]) + (f"; and {len(keeps) - 8} more" if len(keeps) > 8 else "")
            + ". A deploy step takes a line off only when its removals name that line's id "
            "(Remove lines), with the approving person's reason")
    refused, differs, risk = _repeat_check(network, p, "intent-edit")
    if refused:
        return {"ok": False, "refused": refused, "code": "refused"}
    if differs:
        not_done.append(differs)
    return {"ok": True, "risk": risk, "base": base, "candidate": {device: new_text}, "device_keeps": keeps,
            "hash": _digest({"base": base, "changes": changes, "text": new_text}),
            "drawn": {
                "title": f"{device}'s intent: {len(changes)} change"
                         f"{'s' if len(changes) != 1 else ''}",
                "change": _masked("; ".join(
                    f"{'.'.join(c['path'])} from {_value_words(c['before'])} to "
                    f"{_value_words(c['after'])}" for c in changes)),
                "lines": [(sign, _masked(text)) for sign, text in _change_lines(changes)],
                "diff": _masked(doc_diff), "render": _masked(shown.get("vs_intent") or ""),
                "device_keeps": keeps,
                "checks": [f"intent's version {base[:12]}, the one patched",
                           "the editor's check passed: every key where intent reads it, the "
                           "feature packs, the secret guard"]
                + ([] if shown.get("deployable", True) else [
                    "its render is not deployable as it stands: "
                    + "; ".join(shown.get("blocking_reasons") or [])]),
                "not_done": not_done}}


def _intent_edit_apply(network: str, p: dict, confirmed: str, *, actor: str,
                       reason: str, plan: dict = None) -> dict:
    """The editor's own commit (`intent_edit.commit`, as *actor*, the reason its subject), on
    the version previewed and only when the preview is the one approved; verified by reading
    committed intent back: it must be the patched text, byte for byte."""
    from modules.nsot import hostvars, intent_edit

    device = p["device"]
    now = _intent_edit_preview(network, p)
    if not now.get("ok") or now.get("hash") != confirmed:
        return {"ok": False, "outcome": "moved", "receipt": {}, "words": (
            f"{device}'s intent change is not the one approved (approved {confirmed}, now "
            f"{now.get('hash') or now.get('refused')}): nothing was committed")}
    text = now["candidate"][device]
    got = intent_edit.commit(network, device, text, reason, now["base"], actor,
                             source=PLAN_SOURCE, extra_trailers=plan_trailers(plan))
    receipt = {"commit": got.get("commit") or "", "stage": got.get("stage") or ""}
    if not got.get("ok") or not got.get("commit"):
        return {"ok": False, "outcome": "failed", "receipt": receipt, "words": _masked(
            got.get("error") or got.get("message") or "intent's commit refused it")}
    # Read back from the commit itself, never from HEAD, which a later commit may have moved
    # (that is the deploy step's to see, by its program).
    back = hostvars.committed_at(intent_edit._repo_for(network), device, receipt["commit"])
    if back != hostvars.from_yaml(text):
        return {"ok": False, "outcome": "unverified", "receipt": receipt, "words": (
            f"committed ({receipt['commit'][:12]}), and {device}'s intent read back from that "
            "commit is not the patched intent")}
    return {"ok": True, "outcome": "done", "receipt": receipt, "words": (
        f"{device}'s intent change committed ({receipt['commit'][:12]}), read back")}


def _deploy_entry(network: str, device: str, ids: list, texts: dict = None,
                  authorise: list = None) -> dict:
    """THE deploy's plan for *device* (`routes.deploy.plan_devices`), with *texts* (``{device:
    intent text}``) read as its committed intent (`hostvars.proposed`), the removals *ids*
    selected and *authorise* given. A read: contacts no device, writes nothing."""
    from modules.nsot import hostvars, intent_edit
    from routes.deploy import plan_devices

    with hostvars.proposed(intent_edit._repo_for(network), texts or {}):
        return plan_devices(network, [device], remove={device: ids} if ids else None,
                            authorise={device: authorise} if authorise else None)[0]


def _program_of(entry: dict) -> tuple:
    """``(program, ids, keys)``: the program's hash with its removals and no authorisation
    (C1434's ``program_hash``: the reasons come at Approve), the removals' ids and the keys of
    the lines they remove."""
    from modules.nsot.deploy import command_fingerprint

    rm = entry.get("removals") or {}
    ids, keys = list(rm.get("ids") or []), list(rm.get("keys") or [])
    return command_fingerprint(list(entry.get("commands") or []), [], ids, []), ids, keys


def _deploy_preview(network: str, p: dict, *, candidate: dict = None) -> dict:
    """The deploy step's own preview: THE deploy's plan (`_deploy_entry`) from the candidate
    intent an earlier step of the plan would commit, else from committed intent; refused when
    the deploy's plan refuses it, sends nothing, would cut Mercury's path, or (in an incident's
    fix) acts outside the incident's scope or under a guard. Its hash binds the program, the
    removals, the lines needing a reason and the capture; ``resolved`` names the program's and
    the capture's hashes (so a run that moved says which); drawn masked. Writes nothing."""
    from modules import pipeline
    from modules.nsot import authorisation

    device = p["device"]
    ids, why = removal_ids(p.get("remove") or [])
    if why:
        return {"ok": False, "refused": f"the removals are {why}"}
    why = _incident_scope(network, p, "a deploy")
    if why:
        return {"ok": False, "refused": why}
    texts = {device: candidate[device]} if device in (candidate or {}) else {}
    entry = _deploy_entry(network, device, ids, texts)
    if entry.get("refused") or entry.get("error"):
        return {"ok": False, "refused": _masked(
            f"the deploy's plan refuses it: {entry.get('refused') or entry.get('error')}")}
    if not entry.get("deployable", True) or entry.get("blocking_reasons"):
        return {"ok": False, "refused": _masked("the deploy's plan refuses it: " + "; ".join(
            entry.get("blocking_reasons") or ["not deployable"])),
            **({"plain": _masked(". ".join(entry["blocking_said"]))}
               if entry.get("blocking_said") else {})}
    commands = list(entry.get("commands") or [])
    if not commands:
        return {"ok": False, "refused": (
            f"the deploy of {device} sends nothing: the device already holds what a merge-only "
            "deploy of " + ("the patched" if texts else "its committed") + " intent carries")}
    lost = (entry.get("expected_effects") or {}).get("reach_lost") or {}
    if lost and lost.get("state") != "known" and not lost.get("cut"):
        # Whether it cuts the path is not known (the program shuts an interface and the cut
        # could not be computed): a plan, an incident's fix or a change, refuses it as heal's
        # does; a person's own Deploy… draws the sentence and leaves it to them.
        return {"ok": False, "refused": (
            f"whether the deploy cuts Mercury's path to a device is "
            f"{lost.get('state') or 'not stated'} (needed: known): "
            f"{lost.get('why') or 'no reason was given'}; deploy {device} by hand with "
            "Deploy…, which says so, or make the cut known first")}
    if lost.get("cut"):
        return {"ok": False, "refused": (
            "the deploy would cut Mercury's path (" + (", ".join(lost.get("cut") or [])
                                                     or str(lost.get("why") or "unknown"))
            + "), and a change to that path needs a repair route independent of it")}
    program, ids, keys = _program_of(entry)
    flagged = authorisation.flagged(commands, keys)
    capture = entry.get("capture_hash") or ""
    pending = 0
    if texts:
        had = set(_deploy_entry(network, device, []).get("to_add") or [])
        pending = len([line for line in entry.get("to_add") or [] if line in had])
    dangerous = pipeline.dangerous_commands(commands)
    residue = [str(r) for r in entry.get("residue_in_context") or entry.get(
        "removal_warnings") or []]
    removed = list((entry.get("removals") or {}).get("removed") or [])
    checks = [("the deploy's own plan from the patched intent of an earlier step of this plan "
               "(not yet committed): at run time it is computed again from what is committed "
               "and refused, naming what moved, when it differs") if texts else
              "the deploy's own plan from committed intent",
              f"compared with {device}'s captured config ({capture})",
              f"its program's hash {program}: what is approved is what is sent, byte for byte"]
    if pending:
        checks.append(f"{pending} of the lines it sends were pending before this plan's "
                      "change (committed earlier, or changed on the device): they ride along")
    if removed:
        checks.append(f"removes (Remove lines): {W.counted(len(removed), 'line')} selected by id")
    if flagged:
        checks.append(f"{W.counted(len(flagged), 'line')} {W.plural(len(flagged), 'needs', 'need')} a stated reason ({len(keys)} removed, "
                      f"{len(dangerous)} dangerous): your reason at Approve is recorded as each "
                      "one's")
    not_done = ["verify, rollback on failure and the receipt are the deploy's own"]
    if residue:
        not_done.append(f"a merge-only deploy leaves on {device} {W.counted(len(residue), 'line')} intent "
                        "does not hold, none removed unless selected by id: "
                        + "; ".join(residue[:5]) + ("; …" if len(residue) > 5 else ""))
    refused, differs, risk = _repeat_check(network, p, "intent-deploy", {"program": program})
    if refused:
        return {"ok": False, "refused": refused, "code": "refused"}
    if differs:
        checks.append(differs)
    return {"ok": True, "risk": risk, "flagged": flagged, "ids": ids,
            "resolved": {"program": program, "capture": capture},
            "hash": _digest({"device": device, "program": program, "capture": capture,
                             "remove": ids, "flagged": flagged}),
            "drawn": {"title": f"Deploy {device}: {len(commands)} line"
                               f"{'s' if len(commands) != 1 else ''}"
                               + (", from this plan's intent change" if texts else ""),
                      "change": _masked("sends: " + "; ".join(c.strip() for c in commands)),
                      "program": [_masked(c) for c in commands],
                      "checks": checks, "not_done": not_done}}


def _deploy_apply(network: str, p: dict, confirmed: str, *, actor: str, reason: str,
                  actor_verified: str = "", person: bool = False, plan: dict = None) -> dict:
    """THE apply (`routes.deploy.apply_batch`) as the approving person: the deploy's plan
    computed again from what is committed now, refused, naming what moved, unless it is the one
    approved; each line needing a reason given the approver's; then held, sent, verified,
    rolled back on failure and recorded by the deploy's own pipeline, as a person's Deploy."""
    from modules.nsot.deploy import DEPLOYED
    from routes.deploy import apply_batch

    device = p["device"]
    why = person_refusal(actor, actor_verified, person)
    if why:
        return {"ok": False, "outcome": "refused", "receipt": {}, "words": why}
    now = _deploy_preview(network, p)
    if not now.get("ok") or now.get("hash") != confirmed:
        return {"ok": False, "outcome": "moved", "receipt": {}, "words": (
            f"{device}'s deploy is not the one approved (approved {confirmed}, now "
            f"{now.get('hash') or now.get('refused')}"
            + _moved_parts({"program": p.get("program"), "capture": p.get("capture")},
                           now.get("resolved")) + "): nothing was sent")}
    ids = now["ids"]
    authorise = [{"line": k, "reason": reason} for k in now["flagged"]]
    entry = _deploy_entry(network, device, ids, authorise=authorise)
    if _program_of(entry)[0] != now["resolved"]["program"]:
        return {"ok": False, "outcome": "moved", "receipt": {}, "words": (
            f"{device}'s program moved while the reasons were given: nothing was sent")}
    if entry.get("authorisation_ok") is False:
        return {"ok": False, "outcome": "refused", "receipt": {}, "words": _masked(
            f"the deploy's authorisation check refused it: {entry.get('authorisation_error')}")}
    report = apply_batch(network, {device: entry.get("capture_hash")},
                         {device: entry.get("command_hash")},
                         authorise={device: authorise} if authorise else None,
                         remove={device: ids} if ids else None, actor=actor,
                         actor_kind="person", stop_at_first=True,
                         hold_detail="a plan's deploy step", plan=plan)
    got = next((r for r in report.get("results") or [] if r.get("device") == device), {})
    ok = got.get("outcome") == DEPLOYED and (got.get("verify") or {}).get("ok") is not False
    receipt = {"outcome": got.get("outcome") or "", "rolled_back": bool(got.get("rolled_back")),
               "golden": str((report.get("golden") or {}).get("commit") or "")
               if isinstance(report.get("golden"), dict) else ""}
    words = (f"{device} deployed and verified ({W.counted(len(entry.get('commands') or []), 'line')}), "
             "its receipt written" if ok else _masked(
                 f"{device} did not deploy and verify: {got.get('outcome') or 'no result'}"
                 + (f" ({got.get('reason') or got.get('error')})"
                    if got.get("reason") or got.get("error") else "")))
    return {"ok": ok, "outcome": "done" if ok else (got.get("outcome") or "failed"),
            "receipt": receipt, "words": words}


def ai_step_refusal(key) -> str:
    """``""``, or why the AI may not propose a step of kind *key*: the AI's engineer role
    (`identity.ai_never_proposes`) judged by the gate the step's own by-hand route is declared
    under (`route_gates.GATES`), so a step a person would take through a settings, users,
    credentials, notifications or template-approval route is refused at preflight whatever its
    kind. A kind the engine does not have is the schema's to refuse (``""`` here)."""
    from modules import identity, route_gates

    kind = STEP_KINDS.get(key) if isinstance(key, str) else None
    if kind is None:
        return ""
    gate = route_gates.GATES.get(kind.by_hand)
    return identity.ai_never_proposes(kind.by_hand, gate.kind if gate else "",
                                      gate.reason if gate else "")


def _edit_attempt(p: dict, resolved: dict) -> dict:
    return {"changes": changes_of(p["changes"])[0] or []}


def _deploy_attempt(p: dict, resolved: dict) -> dict:
    return {"remove": removal_ids(p.get("remove") or [])[0] or [],
            "program": str((resolved or {}).get("program") or "")}


def _repeat_check(network: str, p: dict, key: str, resolved: dict = None) -> tuple:
    """``(refusal, differs, risk)`` for a step of an incident's fix: the catalog's repeat rule
    (`fixit.plan.admitted_repeat`, `fixit.incident.repeat_of`) on the values the step kind
    compares an attempt by (`StepKind.attempt_of`): an attempt that ran with the same values
    and failed is its *risk*, naming the attempt (C3919: a person decides, never refused); one
    that ran with other values names what differs. ``("", "", "")`` outside an incident's
    fix; a *refusal* only when the incident cannot be read."""
    if not p.get("incident"):
        return "", "", ""
    from modules.fixit import plan as FP

    return FP.admitted_repeat(network, p, key, STEP_KINDS[key].attempt_of(p, resolved or {}))


def _moved_parts(approved, now) -> str:
    """What moved between a step's approved preview and its preview now, by what each resolved
    (a deploy's program and capture): ``"; its program: approved X, now Y"``, or ``""``."""
    approved, now = dict(approved or {}), dict(now or {})
    moved = [k for k in approved if approved.get(k) and approved.get(k) != now.get(k)]
    return "".join(f"; its {k}: approved {approved[k]}, now {now.get(k) or 'none'}"
                   for k in moved)


class _StepKinds(dict):
    """The step kinds: a dict that, read in any way, first registers the saved reusable actions
    as the store holds them now (`_sync_saved`, the store's identity compared each time), so
    the kinds are never a process's stale copy."""

    def _synced(self):
        _sync_saved(self)
        return self

    def __getitem__(self, key):
        return dict.__getitem__(self._synced(), key)

    def __contains__(self, key):
        return dict.__contains__(self._synced(), key)

    def get(self, key, default=None):
        return dict.get(self._synced(), key, default)

    # The sync changes the dict under `_KINDS_LOCK`, and every walk is over a copy taken under
    # it, so a sync in one thread never changes a dict another thread is iterating.
    def _copy(self) -> dict:
        self._synced()
        with _KINDS_LOCK:
            return dict(dict.items(self))

    def __iter__(self):
        return iter(self._copy())

    def __len__(self):
        return dict.__len__(self._synced())

    def keys(self):
        return self._copy().keys()

    def values(self):
        return self._copy().values()

    def items(self):
        return self._copy().items()


_KINDS_LOCK = threading.RLock()


STEP_KINDS = _StepKinds({k.key: k for k in (
    StepKind("dhcp-reservation", "Add a DHCP reservation (Kea, the network's own)",
             (MAC, ADDRESS, HOSTNAME, SUBNET), _reservation_preview, _reservation_apply,
             "dhcp_v2.reservation_confirm", announces=("dhcp",), optional=("subnet",),
             names_plan=True),
    StepKind("intent-description", "Set an interface's description in a device's intent",
             (DEVICE, INTERFACE, DESCRIPTION), _description_preview, _description_apply,
             "intent_v2.commit", announces=("intent", "remote"), candidate=True,
             names_plan=True),
    StepKind("ztp-create", "Create a device by ZTP (Add device's Create)", ZTP_PARAMS,
             _ztp_preview, _ztp_apply, "onboard_v2.create", done_level="partial",
             done_words="created and pending: Verify is its own approval",
             announces=("pending", "intent", "credentials", "remote", "in_progress"),
             optional=ZTP_OPTIONAL),
    # The general intent change (the operator, 2026-11-15): any field intent models, by its
    # schema; the description step above is one of its cases, kept as it was.
    StepKind("intent-edit", "Change a device's intent (any field intent models, held to its "
                            "schema and to what is committed)",
             (DEVICE, CHANGES, STEP_INCIDENT, STEP_PROPOSAL), _intent_edit_preview,
             _intent_edit_apply, "intent_v2.commit", announces=("intent", "remote"),
             optional=("incident", "proposal"), candidate=True, names_plan=True,
             attempt_params=(("changes", "doc"),), attempt_of=_edit_attempt),
    # C3646: a deploy bound by its hash, its program from the candidate intent.
    StepKind("intent-deploy", "Deploy a device's intent (the deploy's own plan, bound by its "
                              "hash: merge-only, Remove lines by id, verify, rollback)",
             (DEVICE, REMOVE, STEP_INCIDENT, STEP_PROPOSAL), _deploy_preview, _deploy_apply,
             "device_v2.deploy_confirm",
             announces=("deploy_job", "device_state", "baselines", "drift", "rolled_back",
                        "goldens", "remote"),
             optional=("remove", "incident", "proposal"), as_person=True, candidate=True,
             job_announcer="deploy-job", names_plan=True, attempt_params=(("remove", "set"), ("program", "one")),
             attempt_of=_deploy_attempt),
    # C4422 (the operator, 2026-12-01): a device's NetBox status, the NetBox tab's own write.
    StepKind("netbox-status", "Set a device's NetBox status (its NetBox record's status alone; "
                              "NetBox writes must be on)",
             (DEVICE, NETBOX_STATUS), _netbox_status_preview, _netbox_status_apply,
             "netbox_v2.confirm", announces=("netbox",), names_plan=True),
    # C3706: a NetBox record created, as the NetBox tab's Plan an address… and the NetBox page's
    # Plan a device… create it, each through its own preview and write.
    StepKind("netbox-address", "Plan a device's management address in NetBox (its Planned "
                               "record's interface, address and primary; NetBox writes must "
                               "be on)",
             (DEVICE, NETBOX_ADDRESS, INTERFACE), _netbox_address_preview,
             _netbox_address_apply, "netbox_v2.confirm", announces=("netbox",),
             names_plan=True),
    StepKind("netbox-device", "Plan a device in NetBox (a Planned record, with its address "
                              "when one is given; NetBox writes must be on)",
             (DEVICE, NETBOX_SITE, NETBOX_ROLE, NETBOX_MAKER, NETBOX_MODEL, NETBOX_PLATFORM,
              NETBOX_DEVICE_ADDRESS, NETBOX_DEVICE_INTERFACE), _netbox_device_preview,
             _netbox_device_apply, "netbox_v2.confirm", announces=("netbox",),
             optional=("platform", "address", "interface"), names_plan=True),
) + _catalog_kinds()})


# ── The plans: each an ordered list of step kinds, derived from its own parameters ──────────

@dataclass(frozen=True)
class Plan:
    key: str
    words: str
    params: tuple
    steps: object
    title: object
    #: Its parameters that may be left out (held as ``""``), each one Mercury derives.
    optional: tuple = ()


def _link_steps(p: dict) -> list:
    if p["device_a"] == p["device_b"]:
        raise Refused("same_device", (
            f"a link has two ends on two devices, and both ends given are {p['device_a']}'s"))
    return [("intent-description", {"device": p["device_a"], "interface": p["interface_a"],
                                    "description": p["description"]}),
            ("intent-description", {"device": p["device_b"], "interface": p["interface_b"],
                                    "description": p["description"]})]


def _as(name: str, base: Param) -> Param:
    return Param(name, base.takes, base.refusal)


def _steps_refusal(value, admitted: tuple, *, catalog_ops: bool, network: str = None) -> str:
    """What a plan's ``steps`` is instead of a list of 1 to `MOST_STEPS` steps, each exactly
    ``{operation, params}``: a step kind of *admitted* held to its step kind's schema less the
    incident and proposal (an incident's fix gives them; a change has none), or, when
    *catalog_ops* (an incident's fix), a catalog operation held to the catalog's schema
    (`catalog.checked`) with the collector step's session; or ``""``. The one check of a plan's
    steps: an incident's fix (`_fix_steps_refusal`) and a change (`_change_steps_refusal`)."""
    from modules.heal import catalog

    if not isinstance(value, list):
        return kind_of(value)
    if not 1 <= len(value) <= MOST_STEPS:
        return f"a list of {len(value)}"
    keys = {"operation", "params"} | ({"session"} if catalog_ops else set())
    for n, s in enumerate(value, 1):
        if not isinstance(s, dict) or not {"operation", "params"} <= set(s) or set(s) - keys:
            return (f"a list whose step {n} is not exactly {{operation, params}}"
                    + (" (and the collector step's session)" if catalog_ops else ""))
        if "session" in s and _session_refusal(s["session"]):
            return f"a list whose step {n} names no session ({_session_refusal(s['session'])})"
        if isinstance(s["operation"], str) and s["operation"] in admitted:
            if "session" in s:
                return f"a list whose step {n} ({s['operation']}) names a session"
            kind = STEP_KINDS[s["operation"]]
            try:
                _held(s["params"], tuple(p for p in kind.params
                                         if p.name not in ("incident", "proposal")),
                      f"step {n} ({s['operation']})", kind.optional)
            except Refused as exc:
                return f"a list whose step {n} the plan engine refuses ({exc})"
            continue
        if not catalog_ops:
            # Never echoed: what was named may be anything a model wrote.
            return (f"a list whose step {n} names an operation that is not one a change "
                    f"admits ({listed(admitted)})")
        try:
            catalog.checked(s["operation"], s["params"], network=network)
        except catalog.Refused as exc:
            return f"a list whose step {n} the catalog refuses ({exc})"
    return ""


def _fix_steps_refusal(value, network: str = None) -> str:
    """What an incident plan's ``steps`` is instead of its steps: a catalog operation, or an
    intent change or a deploy (`FIX_ADMITTED`, C3756) (`_steps_refusal`)."""
    return _steps_refusal(value, FIX_ADMITTED, catalog_ops=True, network=network)


def _change_steps_refusal(value) -> str:
    """What a change's ``steps`` is instead of its steps: each a step kind a change admits
    (`CHANGE_ADMITTED`), never a catalog operation (an incident's) (`_steps_refusal`)."""
    return _steps_refusal(value, CHANGE_ADMITTED, catalog_ops=False)


FIX_STEPS = Param("steps", f"1 to {MOST_STEPS} steps, in order, each exactly {{operation, "
                           "params}: a catalog operation, intent-edit or intent-deploy, held to "
                           "its schema", _fix_steps_refusal)


def _fix_steps(p: dict) -> list:
    """An incident plan's steps: each catalog operation, intent change or deploy with the
    incident and its proposal."""
    return [(s["operation"], dict({"incident": p["incident"], "proposal": p["proposal"]},
                                  **s["params"], **({"session": s["session"]}
                                                    if s.get("session") else {})))
            for s in p["steps"]]


#: The plan an incident's proposal is (C3694; `modules/fixit/plan.py` previews it before it is
#: drawn and routes/fixit_v2.py's Approve starts it by its hash).
INCIDENT_FIX = "incident-fix"

#: The plan a change is (the operator, 2026-11-28: "When prompted to make a change it should
#: present a plan for approval before making any changes"): the toolbar assistant's proposal of
#: Mercury's own operations, named step by step, each previewed by its own step kind, the plan
#: approved once by its hash on the plan's card (routes/plans_v2.py) and run by `run`, as every
#: plan is. Its steps are the step kinds that need no incident (`CHANGE_ADMITTED`); a catalog
#: operation is an incident's fix, never a change's.
CHANGE = "change"
CHANGE_ADMITTED = ("intent-edit", "intent-deploy", "intent-description", "dhcp-reservation",
                   "ztp-create", "netbox-status", "netbox-address", "netbox-device")
CHANGE_STEPS = Param("steps", f"1 to {MOST_STEPS} steps, in order, each exactly {{operation, "
                              "params}: one of intent-edit, intent-deploy, intent-description, "
                              "dhcp-reservation, ztp-create, netbox-status, netbox-address or "
                              "netbox-device, its params held to its step "
                              "kind's schema", _change_steps_refusal)


def _change_steps(p: dict) -> list:
    """A change's steps, each its step kind with its parameters as named (the step kind's own
    schema holds them again, `checked`: no incident and no proposal). A deploy of a device after
    a step that changes the device's intent without handing that intent on (a step kind with no
    ``candidate``: Add device's Create; an interface's description hands it on, C4384) is
    refused: its program
    would be computed from intent without that change, so what is approved is not what runs."""
    unseen = {}
    for n, s in enumerate(p["steps"], 1):
        kind = STEP_KINDS[s["operation"]]
        params = s["params"]
        if s["operation"] == "intent-deploy" and params.get("device") in unseen:
            m, words = unseen[params["device"]]
            raise Refused("unseen_intent", (
                f"step {n} deploys {params['device']}, but step {m} ({words}) does not hand "
                "the intent it writes to a later step, so the deploy would send intent without "
                f"it. Deploy {params['device']} as its own change once step {m} is done"))
        if "intent" in kind.announces and not kind.candidate:
            device = params.get("device") or params.get("hostname")
            if device:
                unseen.setdefault(device, (n, kind.words))
    return [(s["operation"], dict(s["params"])) for s in p["steps"]]


def _change_title(p: dict) -> str:
    """A change's title by the devices its steps act on: "Change edge1: 2 steps"."""
    devices = [d for d in dict.fromkeys(
        str((s.get("params") or {}).get("device") or (s.get("params") or {}).get("hostname")
            or "") for s in p["steps"] if isinstance(s, dict)) if d]
    n = len(p["steps"])
    on = f"Change {', '.join(devices)}" if devices else "Make a change"
    return f"{on}: {n} step{'s' if n != 1 else ''}"


def change_operations() -> list:
    """What the toolbar assistant is told a change's steps may be (`CHANGE_ADMITTED`): each step
    kind's key, its words and each parameter it takes, less the incident and proposal (a
    change has none)."""
    return [{"operation": key, "words": STEP_KINDS[key].words,
             "params": [{"name": p.name, "takes": p.takes} for p in STEP_KINDS[key].params
                        if p.name not in ("incident", "proposal")]}
            for key in CHANGE_ADMITTED]


PLANS = {p.key: p for p in (
    Plan("dhcp-reservation", "Reserve an address for a client in the network's DHCP",
         (MAC, ADDRESS, HOSTNAME, SUBNET),
         lambda p: [("dhcp-reservation", dict(p))],
         lambda p: f"Reserve {p['address']} for {p['hostname']} ({p['mac']})",
         optional=("subnet",)),
    Plan("describe-link", "Describe a link at both ends in intent (two devices' interfaces)",
         (_as("device_a", DEVICE), _as("interface_a", INTERFACE), _as("device_b", DEVICE),
          _as("interface_b", INTERFACE), DESCRIPTION),
         _link_steps,
         lambda p: (f"Describe the link {p['device_a']} {p['interface_a']} – "
                    f"{p['device_b']} {p['interface_b']}")),
    # Tier 3 (the operator, 2026-11-14: "add a ZTP device"). Of Add device's four confirm-bound
    # steps, Create is bound here; Verify reads the device after it boots, so its program is
    # not known at approval and stays its own approval (`ZTP_LATER`); the bootstrap reveal is
    # never a plan's (`ZTP_SECRET`); Abandon is the undo, never a step.
    Plan("add-ztp-device", "Add a device by ZTP: Create it (its identity and intent, its "
                           "one-time credential, its DHCP reservation)",
         ZTP_PARAMS, lambda p: [("ztp-create", dict(p))],
         lambda p: f"Add {p['hostname']} by ZTP at {p['address']} ({p['mac']})"
                   + (f" behind the relay {p['gateway']}" if p.get("gateway") else ""),
         optional=ZTP_OPTIONAL),
    # C3694 (the operator's R1, 2026-11-14): an incident's fix, a plan of catalog operations
    # the AI (or Mercury's diagnosis) proposed, each step held to its incident's scope and the
    # heal guards at its own preview (`fixit.plan.step_preview`).
    Plan(INCIDENT_FIX, "Fix an incident: the steps its proposal names, in order",
         (INCIDENT, PROPOSAL, FIX_STEPS), _fix_steps, lambda p: _fix_title(p)),
    Plan(CHANGE, "Make a change: the steps named, in order", (CHANGE_STEPS,), _change_steps,
         _change_title),
)}


def _fix_title(p: dict) -> str:
    """An incident plan's title by the devices it acts on, never by the incident's id (the
    operator, 2026-11-16: "No IDs as titles"): "Fix edge1's incident: 1 step"."""
    devices = list(dict.fromkeys(str((s.get("params") or {}).get("device") or "")
                                 for s in p["steps"] if isinstance(s, dict)))
    devices = [d for d in devices if d]
    on = (f"{devices[0]}'s incident" if len(devices) == 1 else
          f"the incident on {', '.join(devices)}" if devices else "the incident")
    n = len(p["steps"])
    return f"Fix {on}: {n} step{'s' if n != 1 else ''}"


def checked(plan, params) -> tuple:
    """``(plan, parameters, steps)``: a named plan held to `PLANS`, its parameters to its schema,
    and its steps derived, each held to its kind's schema; or raises `Refused`. Reads nothing."""
    if not isinstance(plan, str) or plan not in PLANS:
        raise Refused("not_a_plan", (
            f"a plan is one of Mercury's ({listed(sorted(PLANS))}), and "
            f"{said(plan) if isinstance(plan, str) else kind_of(plan)} was named"))
    p = PLANS[plan]
    held = _held(params, p.params, p.key, p.optional)
    steps = p.steps(held)
    if not 1 <= len(steps) <= MOST_STEPS:
        raise Refused("steps", f"{p.key} derived {len(steps)} steps, past 1 to {MOST_STEPS}")
    out = []
    for n, (kind, sp) in enumerate(steps, 1):
        out.append({"n": n, "kind": kind,
                    "params": _held(sp, STEP_KINDS[kind].params, f"step {n} ({kind})",
                                    STEP_KINDS[kind].optional)})
    return p, held, out


def plan_hash(plan: str, params: dict, steps: list, network: str = "") -> str:
    """The plan's one hash: the network it acts on, the plan, its parameters, and each step's
    kind, parameters and own hash, in order, and what its preview resolved (the subnet Mercury
    found for a reservation's address, B1), when it resolved anything. Another network, another
    order, another parameter, another subnet found, or a step whose own preview moved is
    another hash."""
    return _digest({"network": network, "plan": plan, "params": params,
                    "steps": [[s["kind"], s["params"], s.get("hash", "")]
                              + ([s["resolved"]] if s.get("resolved") else [])
                              for s in steps]})


def words_of(key) -> str:
    """A plan's or a step kind's key in a person's words (its own ``words``), else the value
    itself: a screen names no code key (R2)."""
    if isinstance(key, str):
        if key in STEP_KINDS:
            return STEP_KINDS[key].words
        if key in PLANS:
            return PLANS[key].words
    return str(key)


def _said(value) -> str:
    """A bound value in words: a mapping its ``name: value`` pairs, a list its items, a key of
    a plan or step kind its words (`words_of`)."""
    if isinstance(value, dict):
        return "; ".join(f"{k}: {_said(v)}" for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return ", ".join(_said(v) for v in value)
    return words_of(value)


def bound_rows(network: str, plan: str, params: dict, steps: list, plan_hash_: str) -> list:
    """Everything the plan's hash binds (`plan_hash`), as rows a person reads before Approve
    (C3725: "everything the hash binds is shown in the preview"): ``[(label, words)]``, the
    network, the plan, each of its parameters, then each step: its operation, each of its
    parameters, what its preview resolved (a reservation's subnet) and its own hash; and the
    plan's hash. A key is said by its words (`words_of`), never as a code."""
    rows = [("Network", str(network)), ("Plan", words_of(plan))]
    rows += [(f"Its {k}", _said(v)) for k, v in (params or {}).items() if k != "steps"]
    for s in steps or []:
        n = s.get("n")
        rows.append((f"Step {n}", words_of(s.get("kind") or s.get("operation") or "")))
        rows += [(f"Step {n}'s {k}", _said(v)) for k, v in (s.get("params") or {}).items()]
        rows += [(f"Step {n}: Mercury found its {k}", _said(v))
                 for k, v in (s.get("resolved") or {}).items()]
        rows.append((f"Step {n}'s own hash", str(s.get("hash") or "none")))
    rows.append(("The plan's hash", str(plan_hash_ or "none")))
    return rows


def preview(network: str, plan, params) -> dict:
    """The plan, every step previewed by its own operation: ``{"ok", "plan", "title", "words",
    "params", "steps", "hash", "refused", "code"}``, each step ``{"n", "kind", "words",
    "params", "ok", "hash", "drawn", "refused", "resolved", "found", "choices"}``: *resolved*
    what its preview derived (a reservation's subnet), *found* what was found and from where
    (drawn among its checks), *choices* the candidates when a value is the person's to choose
    (``{"label", "value"}``; its refusal names them in words). Writes nothing."""
    try:
        p, held, steps = checked(plan, params)
    except Refused as exc:
        return {"ok": False, "code": exc.code, "refused": str(exc), "steps": [], "hash": ""}
    from modules.redact import redact_payload

    refused = plain = ""
    # The intent each intent step would commit (C3646), handed to every later step that takes
    # it: a deploy step's program is computed from it, never from intent as committed before.
    candidate = {}
    for s in steps:
        kind = STEP_KINDS[s["kind"]]
        got = kind.preview(network, s["params"],
                           **({"candidate": dict(candidate)} if kind.candidate else {}))
        if got.get("ok"):
            candidate.update(got.get("candidate") or {})
        s.update(words=STEP_KINDS[s["kind"]].words, ok=bool(got.get("ok")),
                 hash=got.get("hash") or "", drawn=redact_payload(got.get("drawn") or {}),
                 refused=got.get("refused") or "", resolved=dict(got.get("resolved") or {}),
                 found=redact_payload(list(got.get("found") or [])),
                 choices=redact_payload(list(got.get("choices") or [])))
        if not s["ok"] and not refused:
            # Its reason first, the step's own words after it (C3976): a card that keeps a
            # refusal's first 400 characters (`troubleshoot_job.record_failure`) still names
            # what was compared and both operands, where a catalog step's words (up to about
            # 500 characters) left no room for them.
            refused = (f"step {s['n']} is refused by its own preview: {s['refused']} "
                       f"(step {s['n']}: {s['words']})")
            # C4386 (the operator, 2026-11-29): the card leads with the reason and what to do,
            # in a person's words, the step's own words behind Details.
            plain = redact_payload(got.get("plain") or "") or (
                f"Mercury won't run this plan: step {s['n']} "
                f"({STEP_LABELS.get(s['kind'], s['words'])}) is refused by its own check. What "
                "it compared is under Details")
    return {"ok": not refused, "code": "step_refused" if refused else "", "refused": refused,
            "plain": plain if refused else "",
            "plan": p.key, "title": p.title(held), "words": p.words, "params": held,
            "network": network,
            "steps": steps, "hash": "" if refused else plan_hash(p.key, held, steps, network)}


# ── The run ─────────────────────────────────────────────────────────────────────────────────

def step_labels(steps: list) -> list:
    """The plan's declared steps for THE stepper: approve, then one per step, then record."""
    return ([("approve", "Preview the plan again and compare its hash with the one approved")]
            + [(f"step-{s['n']}", f"Step {s['n']}: {s['words']}: its own preview, apply, "
                                  "verify and record") for s in steps]
            + [("record", "Record the plan's outcome, each step's own")])


#: Each step kind's label on THE stepper (two to four words, docs/UI_RULES.md); its whole words
#: are the step's hover.
STEP_LABELS = {"dhcp-reservation": "DHCP reservation", "intent-description": "Set a description",
               "ztp-create": "Create by ZTP", "telemetry-resubscribe": "Re-subscribe telemetry",
               "telemetry-readd": "Re-add the receiver",
               "telemetry-collector-resubscribe": "Close, then re-subscribe",
               "telemetry-collector-close": "Close the collector session",
               "intent-edit": "Change intent", "intent-deploy": "Deploy intent"}
#: A run's outcome -> its one row's group on THE stepper (never done over a partial or a stop).
ROW_GROUP = {"running": "running", "done": "done", "partial": "partial", "stopped": "failed",
             "refused": "failed", "failed": "failed"}


def run_card(rec: dict) -> dict:
    """A plan's run drawn on THE stepper (`run_stepper.card`, `run_stepper` the one macro,
    tests/test_one_stepper.py) from its own record: one row, the plan, its steps in order, each
    its recorded state (one whose done leaves its own approval to come, ZTP's Create, amber as
    needing a person, never green; a moved or failed one failed), the steps after
    a stop not reached, and before the end each step not yet run waiting its turn."""
    from modules import run_stepper as RS

    outcome = rec.get("outcome") or "running"
    ended = rec.get("state") != "running"
    steps = []
    for s in rec.get("plan_steps") or []:
        kind = STEP_KINDS.get(s.get("kind"))
        state = {"done": "needs" if kind and kind.done_level == "partial" else "done",
                 "running": "running", "failed": "failed", "refused": "failed"}.get(
            s.get("state"), "not_reached" if ended else "waiting")
        steps.append(dict(RS.step(f"step-{s.get('n')}",
                                  STEP_LABELS.get(s.get("kind"), f"Step {s.get('n')}"), state,
                                  note=str(s.get("words_said") or "")[:300]),
                          title=f"Step {s.get('n')}: {s.get('words') or ''}"))
    group = ROW_GROUP.get(outcome, "failed") if ended else "running"
    row = RS.row(rec.get("title") or rec.get("plan") or "the plan", group, steps, device=False,
                 detail="" if steps else str(rec.get("why") or "")[:300])
    return RS.card([row], label="The plan's steps", key="plan",
                   group_words={"partial": "done; a step leaves its own approval to come"})


def person_refusal(actor: str, actor_verified: str, person: bool) -> str:
    """Why the approval is not a verified person's, or ``""`` (an allowlist of the ways a
    request's identity is established, `identity.REQUEST_VERIFICATIONS`)."""
    from modules import identity

    # The AI proposes and never approves (its engineer role): no plan is approved while an AI
    # entry point runs (`identity.as_ai`), whoever the approval names.
    never = identity.ai_acting_refusal("approve a plan")
    if never:
        return never + ": nothing ran"
    if (person is True and actor and actor != identity.UNVERIFIED
            and isinstance(actor_verified, str)
            and actor_verified in identity.REQUEST_VERIFICATIONS):
        return ""
    return (f"a plan is approved by a verified person, and this request is not one (actor "
            f"{actor or 'none'}, verified {actor_verified or 'none'}): nothing ran")


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(epoch)))


def _record(network: str, rec: dict) -> dict:
    """The plan's run record, in the operations' record History reads."""
    from modules.nsot import privileged

    return privileged.record(network, rec)


def _announce() -> None:
    try:
        from modules import invalidation
        invalidation.announce(invalidation.ANNOUNCERS[ANNOUNCER], by=ANNOUNCER)
    except Exception as exc:                          # noqa: BLE001 (a page's freshness only)
        log.info("plan engine: a run recorded, not announced: %s", exc)


def proposed_by_ai(asked_by: str = "", call: str = "") -> dict:
    """What a run's record keeps of a plan an AI answer proposed (C3698): ``{"source": "ai",
    "for": the person who asked, "" when the AI looked by itself, "call": the AI call}``. Only
    the route that holds the proposal's own record says it; a plan a person built says none."""
    return {"source": "ai", "for": str(asked_by or "")[:200], "call": str(call or "")[:120]}


def plan_step(rec: dict, n) -> dict:
    """What the record of step *n* of the plan run *rec* keeps of it (C3698): the run, its
    title, the step, and whose proposal it was (`proposed_by_ai`) when an AI answer's."""
    return {"run": str(rec.get("id") or ""), "title": str(rec.get("title") or "")[:200], "step": n,
            **({"proposed": dict(rec["proposed"])} if rec.get("proposed") else {})}


def plan_trailers(plan) -> list:
    """*plan* (`plan_step`'s) as the trailers of the step's own commit; `proposed_of` reads the
    second back. The commit's ``Actor:`` stays the person who approved the plan."""
    if not plan:
        return []
    out, asked = [f"Plan-Run: {plan['run']}"], plan.get("proposed") or {}
    if asked.get("source") == "ai":
        out.append("Proposed-By: ai" + (f", requested by {asked['for']}" if asked.get("for")
                                        else ""))
        if asked.get("call"):
            out.append(f"AI-Call: {asked['call']}")
    return [" ".join(line.split()) for line in out]         # one line each, whatever a name holds


def plan_authority(plan, actor: str) -> str:
    """A step's authority in words, for a record that keeps words rather than fields (NetBox's
    modification record): the plan run, approved by *actor* by its hash, and for a plan the AI
    proposed who asked for it (`by_words`); "a plan approved by <actor> by its hash" for none."""
    if not plan:
        return f"a plan approved by {actor} by its hash"
    asked = plan.get("proposed") or {}
    who = (by_words({"actor": actor, "proposed": asked}) if asked.get("source") == "ai"
           else f"approved by {actor}")
    return f"plan run {plan.get('run') or '?'} ({who}), approved by its hash"


def proposed_of(trailer: str) -> dict:
    """A commit's ``Proposed-By:`` value as `proposed_by_ai` says it, ``{}`` for none."""
    m = re.fullmatch(r"ai(?:, requested by (.+))?", str(trailer or "").strip())
    return proposed_by_ai(m[1] or "") if m else {}


def devices_of(rec: dict) -> list:
    """The devices a plan's run acts on, by its kept steps, in their order: a plan's record names
    none of its own, so every reader of its devices asks here (C4594)."""
    return [d for d in dict.fromkeys(str((s.get("params") or {}).get("device") or "")
                                     for s in rec.get("plan_steps") or []) if d]


def by_words(rec: dict) -> str:
    """Who a plan's run is by, as its record names them (C3698; the operator, 2026-11-14: "AI,
    requested by <person>" and "approved by <person>"): the AI's plan with who asked for it and
    who approved it, else the approver alone. A screen draws it through ``people``."""
    actor = rec.get("actor") or "nobody recorded"
    asked = rec.get("proposed") or {}
    if asked.get("source") != "ai":
        return f"approved by {actor}"
    if not asked.get("for"):
        return f"the AI, looking by itself · approved by {actor}"
    if asked["for"] == rec.get("actor"):
        return f"the AI, requested and approved by {actor}"
    return f"the AI, requested by {asked['for']} · approved by {actor}"


def run(network: str, plan, params, confirmed: str, *, actor: str, actor_verified: str,
        person: bool, reason: str, run_id: str = "", clock=time.time,
        proposed: dict = None) -> dict:
    """The approved plan, in order, as *actor*: the run's record, written. Never raises; a
    refusal is a record too, with nothing run. *proposed* (`proposed_by_ai`): the AI answer
    the plan came from, kept on the record beside the person who approved it."""
    from modules import op_progress
    from modules.nsot import reads

    refresh_saved_kinds()

    now = clock()
    rec = {"id": run_id or reads.new_id(), "key": KEY, "list": network, "plan": str(plan)[:64],
           "actor": actor, "actor_verified": (actor_verified if isinstance(actor_verified, str)
                                              and actor_verified else "none"),
           "reason": (reason or "").strip()[:500], "started_at": now, "at": _iso(now),
           "finished_at": None, "state": "running", "outcome": "running", "hash": "",
           "command": f"plan {str(plan)[:64]}", "config_change": False, "plan_steps": [],
           "steps": []}
    if proposed:
        rec["proposed"] = dict(proposed)
    # An incident's plan names its incident, so every link to the run opens the incident's
    # card (`run_page`), its record read back by History and the In progress chip.
    if plan == INCIDENT_FIX and isinstance(params, dict) and params.get("incident"):
        rec["incident"] = str(params["incident"])[:64]

    def step(name, result, words, **more):
        rec["steps"].append(dict({"step": name, "result": result, "words": words,
                                  "at": _iso(clock())}, **more))
        op_progress.moved()

    def finish(outcome, words):
        rec.update(outcome=outcome, state=RECORD_STATE[outcome], why=words,
                   finished_at=clock())
        step("record", "ok", OUTCOME_WORDS[outcome])
        _record(network, rec)
        _announce()
        log.info("plan engine: %s on %s: %s %s", actor, network, rec["plan"], outcome)
        return rec

    mark = _hold_mark(network, rec["id"], actor)
    try:
        return _run_marked(network, plan, params, confirmed, rec, step, finish, actor=actor,
                           actor_verified=actor_verified, person=person)
    finally:
        if mark is not None:
            try:
                mark.release()
            except OSError as exc:                    # the run's record is written already
                log.warning("plan engine: run %s on %s: its mark could not be released: %s",
                            rec["id"], network, exc)


def mark_id(run_id: str) -> str:
    """The name of a plan run's mark (`heal.interrupted.Mark`): held by the process running
    it from before its record is first written until after its end is (C4106)."""
    return f"plan-{run_id}"


def reap_interrupted(network: str, *, now: float = None) -> dict:
    """C4500: each plan run of *network* whose process ended mid-run (its mark left, unheld:
    a restart, an update, a crash) and whose record still says running, ended in that record
    as ``failed``: its running step failed, whether it landed unknown, and why naming the
    process and when it started, so its run page, History and the In progress chip stop
    drawing it running. The mark is then removed (a record already ended, or none, leaves
    only the mark to remove). Run at each heal pass (`heal.act.run`), as the heal's own
    reaper is. ``{"reaped": [run ids], "failed": [words]}``; never raises."""
    import os

    from modules.heal import interrupted
    from modules.nsot import privileged

    now = time.time() if now is None else float(now)
    out = {"reaped": [], "failed": []}
    try:
        folder = os.path.dirname(interrupted.path(network, mark_id("x")))
        names = sorted(os.listdir(folder))
    except FileNotFoundError:
        return out
    except (OSError, ValueError) as exc:
        out["failed"].append(f"{network}'s plan marks cannot be read: {exc}")
        return out
    for name in names:
        run_id = name[len("plan-"):-len(".lock")] if (
            name.startswith("plan-") and name.endswith(".lock")) else ""
        if not re.fullmatch(privileged.RUN_ID, run_id):
            continue
        try:
            state, left = interrupted.mark_state(network, mark_id(run_id))
            if state != "left":
                continue
            rec = privileged.get(network, run_id)
            if rec and rec.get("key") == KEY and rec.get("state") == "running":
                _record(network, interrupted_record(rec, left, now))
                out["reaped"].append(run_id)
                log.warning("plan engine: run %s on %s: %s", run_id, network, rec["why"])
            os.unlink(interrupted.path(network, mark_id(run_id)))
        except Exception as exc:                      # noqa: BLE001 (said; the next pass tries)
            out["failed"].append(f"{network}'s plan run {run_id}: {type(exc).__name__}: {exc}")
    if out["reaped"]:
        _announce()
    return out


def interrupted_record(rec: dict, left: dict, now: float) -> dict:
    """*rec*, a plan run left running by a process that ended, ended as ``failed`` at *now*
    (`reap_interrupted`): its running step failed, its outcome unknown, as a run that raised
    records it (`_run_marked`); *left* is its mark's record (the process and its start)."""
    why = (f"its process ({left.get('pid', '?')}) ended while it ran, started "
           f"{left.get('started_at') or 'at an unrecorded time'}: a restart, an update or a "
           f"crash; found {_iso(now)}")
    for kept in rec.get("plan_steps") or []:
        if kept.get("state") == "running":
            kept.update(state="failed", outcome="unknown", words_said=(
                "its process ended while it ran; whether it landed is unknown: read its own "
                "record"))
    rec.update(outcome="failed", state=RECORD_STATE["failed"], why=why, finished_at=now,
               interrupted=True)
    rec.setdefault("steps", []).append({"step": "record", "result": "ok", "at": _iso(now),
                                        "words": f"{OUTCOME_WORDS['failed']}: {why}"})
    return rec


def _hold_mark(network: str, run_id: str, actor: str):
    """Take run *run_id*'s mark for this process (C4106: a record left ``running`` by a
    process that ended is read as stopped, `detect._plan_word`), or ``None`` when it cannot be
    taken: the run goes on, said, and its record is then read as running until it ends, as
    before the mark."""
    from modules.heal import interrupted

    try:
        return interrupted.Mark(network, mark_id(run_id), by=actor).acquire()
    except Exception as exc:                          # noqa: BLE001 (said; the run goes on)
        log.warning("plan engine: run %s on %s holds no mark (%s): were its process to end "
                    "mid-run, its record would read running", run_id, network, exc)
        return None


def _run_marked(network, plan, params, confirmed, rec, step, finish, *, actor,
                actor_verified, person) -> dict:
    """`run`'s body while its mark is held: `_run`, its incident's close on a verified end,
    and the record of a run that raised. Never raises."""
    try:
        got = _run(network, plan, params, confirmed, rec, step, finish, actor=actor,
                   actor_verified=actor_verified, person=person)
        if got.get("incident") and got.get("state") == RECORD_STATE["done"]:
            # Verified: its incident closes now, Fixed, on this run's verify (the operator,
            # 2026-11-16), as a verified saved script's does (`saved_plans.close_fixed`).
            from modules.heal import detect
            detect.close_verified(network, got["incident"], by=actor)
        return got
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        log.exception("plan engine: %s on %s failed", rec["plan"], network)
        for kept in rec.get("plan_steps") or []:
            if kept.get("state") == "running":
                # The step that raised: whether its own operation landed is not known.
                kept.update(state="failed", outcome="unknown", words_said=(
                    f"it raised ({type(exc).__name__}: {exc}); whether it landed is unknown: "
                    "read its own record"))
        try:
            return finish("failed", f"{type(exc).__name__}: {exc}; whether the running step "
                                    "landed is unknown: read each step's own record")
        except Exception:                             # noqa: BLE001 (the record itself failed)
            log.exception("plan engine: %s on %s: its record could not be written",
                          rec["plan"], network)
            rec.update(outcome="failed", state="failed")
            return rec


def _run(network, plan, params, confirmed, rec, step, finish, *, actor, actor_verified,
         person) -> dict:
    """`run`'s body, inside its one try: every write and every step's own operation."""
    from modules import op_progress

    why = person_refusal(actor, actor_verified, person)
    p = preview(network, plan, params) if not why else {"ok": False, "steps": []}
    op_progress.attach(step_labels(p.get("steps") or []), rec["steps"], run=rec["id"])
    if why:
        step("approve", "refused", why)
        return finish("refused", why)
    if not p["ok"]:
        step("approve", "refused", p["refused"] + ". Nothing ran")
        return finish("refused", p["refused"] + ". Nothing ran")
    rec.update(hash=p["hash"], title=p["title"])
    if str(confirmed or "") != p["hash"]:
        words = (f"the plan is not the one approved: you approved {confirmed or 'no hash'}, "
                 f"and the plan previewed now is {p['hash']}. Nothing ran; preview it again")
        step("approve", "refused", words)
        return finish("refused", words)
    if len(rec["reason"].split()) < 3:
        words = "a plan is approved with a reason of at least three words. Nothing ran"
        step("approve", "refused", words)
        return finish("refused", words)
    rec["plan_steps"] = [{"n": s["n"], "kind": s["kind"], "words": s["words"],
                          "params": s["params"], "hash": s["hash"], "state": "not_run",
                          "outcome": "", "words_said": "", "receipt": {},
                          **({"resolved": s["resolved"]} if s.get("resolved") else {})}
                         for s in p["steps"]]
    step("approve", "ok", f"the plan is the one approved ({p['hash']}): {p['title']}")
    _record(network, rec)
    for s, kept in zip(p["steps"], rec["plan_steps"]):
        kind = STEP_KINDS[s["kind"]]
        name = f"step-{s['n']}"
        again = kind.preview(network, s["params"])
        if (not again.get("ok") or again.get("hash") != s["hash"]
                or dict(again.get("resolved") or {}) != dict(s.get("resolved") or {})):
            # Naming what moved, by what its preview resolved (C3646: a deploy step's program,
            # computed again from what the earlier steps committed, and its capture).
            words = (f"step {s['n']} ({s['words']}) moved since the plan was approved "
                     f"(approved {s['hash']}, now "
                     f"{again.get('hash') or again.get('refused') or 'refused'}"
                     f"{_moved_parts(s.get('resolved'), again.get('resolved'))}): it and "
                     "every step after it did not run")
            kept.update(state="refused", outcome="moved", words_said=words)
            step(name, "refused", words)
            return finish("stopped", words)
        rec["config_change"] = True
        # Running from here: a step that raises is "failed, whether it landed unknown", never
        # "did not run" (`run`'s except).
        kept["state"] = "running"
        _record(network, rec)
        # Applied with what the approved preview resolved (a reservation's subnet, bound in
        # the plan's hash), never derived again here.
        got = kind.apply(network, dict(s["params"], **(s.get("resolved") or {})), s["hash"],
                         actor=actor, reason=rec["reason"],
                         **({"actor_verified": actor_verified, "person": person}
                            if kind.as_person else {}),
                         **({"plan": plan_step(rec, s["n"])} if kind.names_plan else {}))
        kept.update(state="done" if got.get("ok") else "failed",
                    outcome=got.get("outcome") or "", words_said=got.get("words") or "",
                    receipt=got.get("receipt") or {})
        _record(network, rec)
        if not got.get("ok"):
            words = (f"step {s['n']} ({s['words']}) did not pass: {got.get('words')}. "
                     "No later step ran, and nothing is retried")
            step(name, "failed", words)
            return finish("stopped", words)
        step(name, "ok", f"step {s['n']}: {got.get('words')}")
    partial = [STEP_KINDS[s["kind"]] for s in p["steps"]
               if STEP_KINDS[s["kind"]].done_level == "partial"]
    if partial:
        return finish("partial", f"{p['title']}: " + "; ".join(k.done_words for k in partial))
    return finish("done", f"{p['title']}: every step ran and was verified")


def start(network: str, plan, params, confirmed: str, *, actor: str, actor_verified: str,
          person: bool, reason: str, run_id: str = "", proposed: dict = None) -> dict:
    """Refuse now (``{"refused"}``, nothing run) or start `run` as a job (``{"job",
    "run"}``), the request's verified identity carried into it (`capture_job.start`). *run_id*
    is the run's id when the caller recorded it first (an incident's approve line); *proposed*
    as `run` keeps it."""
    from modules.nsot import capture_job, reads

    refresh_saved_kinds()
    why = person_refusal(actor, actor_verified, person)
    if why:
        return {"refused": why, "not_a_person": True}
    p = preview(network, plan, params)
    if not p["ok"]:
        return {"refused": p["refused"] + ". Nothing ran"}
    if str(confirmed or "") != p["hash"]:
        return {"refused": (f"the plan is not the one approved: you approved "
                            f"{confirmed or 'no hash'}, and the plan previewed now is "
                            f"{p['hash']}. Nothing ran; preview it again")}
    run_id = run_id or reads.new_id()
    # Listed under In progress, its card reopenable at its own address (capture_job's *page*):
    # an incident's plan its incident's card, any other its own page (`run_page`).
    page = run_page(network, plan, params, run_id)
    # What the job's end announces: the record, and what each of its steps' own operations
    # announce (`StepKind.announces`).
    keys = tuple(dict.fromkeys(("privileged",) + tuple(
        k for s in p["steps"] for k in STEP_KINDS[s["kind"]].announces)))

    def work(_job_id):
        with _lock:
            _JOB_RUNS[_job_id] = (network, run_id)
        rec = run(network, plan, params, confirmed, actor=actor, actor_verified=actor_verified,
                  person=person, reason=reason, run_id=run_id, proposed=proposed)
        return payload_of(rec)
    job = capture_job.start(network, p["title"], actor, work, kind=JOB_KIND,
                            announce_keys=keys, announcer=ANNOUNCER, page=page)
    return {"job": job, "run": run_id}


def payload_of(rec: dict) -> dict:
    """A run's job payload as In progress reads a page job's (`in_flight.page_finished_row`):
    its ``state`` (`PAGE_STATE`), the record's why as ``stopped`` or ``error``, and its own
    ``words`` (a plan's are not a rollout's)."""
    outcome = rec.get("outcome") or "failed"
    state = PAGE_STATE.get(outcome, "stopped")
    why = str(rec.get("why") or "")[:200]
    out = {"run": rec.get("id"), "state": state,
           "words": f"{OUTCOME_WORDS.get(outcome, outcome)}" + (f": {why}" if why else "")}
    out["stopped" if state in ("stopped", "partial") else "error"] = why
    return out


def record_of(network: str, run_id: str):
    """The plan run *run_id*'s record, or None (not a plan's, or not there yet)."""
    from modules.nsot import privileged

    try:
        rec = privileged.get(network, run_id)
    except (ValueError, OSError):
        return None
    return rec if isinstance(rec, dict) and rec.get("key") == KEY else None


#: A running plan job's id -> (its network, its run's record id): the run a chip row, a held
#: device or an incident's card names, in this process's memory as the jobs are. Set as the
#: job's work begins (`start`), read only while `capture_job` still holds the job.
_JOB_RUNS: dict = {}
_lock = threading.Lock()


def run_page(network: str, plan, params, run_id: str) -> str:
    """Where a plan's run is opened, while it runs and for its result (the operator,
    2026-11-16: "One home: the run's home is its incident card, with the run's stepper"): an
    incident's plan its incident's card, at the stepper (``#inc-run``); any other plan its own
    page (``{job}`` standing for its job's id, `capture_job.start`'s *page*). The one place it
    is built."""
    from urllib.parse import quote

    incident = (params or {}).get("incident") if isinstance(params, dict) else None
    if plan == INCIDENT_FIX and incident:
        return f"/v2/incident/{quote(str(incident))}?list={quote(network)}#inc-run"
    return (f"/v2/plans/preview?list={quote(network)}&plan={quote(str(plan))}&run={run_id}"
            "&job={job}")


def run_of_job(job_id: str) -> str:
    """The run record id of plan job *job_id*, or ``""`` (not a plan's job, or not held)."""
    from modules.nsot import capture_job

    with _lock:
        for gone in [j for j in _JOB_RUNS if capture_job.get(j) is None]:
            _JOB_RUNS.pop(gone, None)
        return (_JOB_RUNS.get(job_id) or ("", ""))[1]


def jobs_by_device(network: str) -> dict:
    """Each device a running plan job of *network* acts on now (the step running, else the
    first not yet run) -> that job's row (`capture_job.card_jobs`), with its ``run``: what
    joins a held device to the plan's run, so the device's banner, header and In progress row
    open the run's home (`run_page`), never a second copy of it. One record read per running
    plan job; none when none runs."""
    from modules.nsot import capture_job

    out = {}
    for job in capture_job.card_jobs():
        if job["state"] != "running" or job["kind"] != JOB_KIND or job["list"] != network:
            continue
        rid = run_of_job(job["job"])
        rec = record_of(network, rid) if rid else None
        steps = (rec or {}).get("plan_steps") or []
        now = next((s for s in steps if s.get("state") == "running"),
                   next((s for s in steps if s.get("state") == "not_run"), None))
        device = str(((now or {}).get("params") or {}).get("device") or "")
        if device:
            out.setdefault(device, dict(job, run=rid))
    return out


# ── Command plans as steps (C3757, path 2: "One execution path: G7's recovery becomes the
# first built-in command plan on path 2") ─────────────────────────────────────────────────
#
# An incident's plan admits a built-in command plan as a step beside the catalog's operations
# (`catalog.COMMAND_PLANS`, each a template shipped with Mercury, declared as a
# `catalog.PlanStep`): previewed by the fix-it check, as a catalog step is
# (`fixit.plan.step_preview`: the incident's scope, the heal guards, then the declaration's own
# preview validating its parameters against Mercury's model and holding its lines to
# Mercury's rule for raw lines), and applied ONLY through its declaration's ``apply`` (the one
# contract; it enters the deploy pipeline), as the approver, its hash the one approved, its run
# naming the incident's attempt. The runner holds the device and re-reads the preconditions at
# apply; one device per step, and the engine stops on the first step that does not pass. No
# branch of `_catalog_apply` reaches it.

def _declared_apply(key: str):
    """The step's apply: its declaration's own (`catalog.COMMAND_PLANS[key].apply`), looked up
    when the step runs, so the declaration is the one way in."""
    def apply(network: str, p: dict, confirmed: str, *, actor: str, reason: str,
              actor_verified: str = "", person: bool = False) -> dict:
        from modules.heal.catalog import entries

        # A built-in command plan or a saved reusable action: one declaration's shape each.
        step = entries()[key]
        return step.apply(network, p, confirmed, actor=actor, reason=reason,
                          actor_verified=actor_verified, person=person)
    return apply


def _command_plan_kinds(plans=None) -> dict:
    from modules.heal.catalog import COMMAND_PLANS

    return {k: StepKind(k, op.words, (INCIDENT, PROPOSAL) + tuple(op.params),
                        _catalog_preview(k), _declared_apply(k), op.confirm_endpoint,
                        announces=("privileged",), as_person=True)
            for k, op in (COMMAND_PLANS if plans is None else plans).items()}


#: The saved reusable actions registered as step kinds now (`refresh_saved_kinds`).
_SAVED_KINDS = set()


def _sync_saved(kinds: dict) -> None:
    """The reusable actions people saved (`catalog.saved_actions`, the store as it is now),
    registered in *kinds* as step kinds by the same declaration as the built-in command plans
    (`_command_plan_kinds`), and a removed one's kind removed. Asked by `STEP_KINDS` on every
    read (`_StepKinds`), so a save in any process is a step kind at once."""
    from modules.heal.catalog import saved_actions

    now = saved_actions()
    with _KINDS_LOCK:
        for key in list(_SAVED_KINDS - set(now)):
            dict.pop(kinds, key, None)
            STEP_LABELS.pop(key, None)
            _SAVED_KINDS.discard(key)
        for key, kind in _command_plan_kinds({k: v for k, v in now.items()
                                              if k not in _SAVED_KINDS}).items():
            dict.__setitem__(kinds, key, kind)
            STEP_LABELS[key] = "Run a saved action"
            _SAVED_KINDS.add(key)


def refresh_saved_kinds() -> None:
    """The saved reusable actions registered as step kinds now (`_sync_saved`)."""
    _sync_saved(STEP_KINDS)


def _command_plan_labels() -> dict:
    from modules.nsot import command_plan

    return {t.key: "Run reviewed commands" for t in command_plan.builtin().values()}


STEP_KINDS.update(_command_plan_kinds())
STEP_LABELS.update(_command_plan_labels())
refresh_saved_kinds()
