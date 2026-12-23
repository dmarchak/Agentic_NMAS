"""Whether a device has a VLAN database (C1692; the operator's decision, 2026-10-28).

A `vlan <N>` line creates a VLAN only on a device with a VLAN database (a switch). A router's
intent holds ``vlans: []`` all the same, so the intent patch alone could not tell, and an
`add_vlan` on a router would have reached a deploy as `vlan 40`. So a device has VLANs only by:

1. **A declaration**, per config dialect and device type: Mercury's platform table
   (`platform_capabilities.json`, ``vlan_database``), keyed by the device's dialect
   (`platform.platform_for_device`) and its device type as NetBox names it (the inventory's
   ``_model``, NetBox's ``device_type.model``), else as Mercury reads it itself (C3590:
   `_model_of`, the device page's model: the committed capture's chassis or udi line, else
   the image its own SNMP sysDescr names). A device type not listed is not declared.
2. **Else a measurement**: the device's own answer to :data:`CHECK`, as Show commands (or Ask
   the device) recorded it (`reads`), the newest readable one, with its time and its run. A
   recorded answer from before the name's cut (`retire.name_cuts`: its retirement, abandon or
   Create) is an earlier device's, never this one's.
3. **Else unknown**, which refuses the VLAN, naming the check to run. Mercury runs the check
   itself on such a device (C3590): the endpoint reader asks it in the session it reads the
   device's MAC table in (:func:`unknown_device`, :func:`ask`), so a switch no table names is
   measured with no one pressing anything, and the run is in History as any read is.

Never by a name or a role: a device named like a switch, or in a role called a switch, is
answered by its declaration or its measurement alone (refusing by resemblance is safe,
allowing by resemblance is not).

**The check, `show vlan id 1`:** VLAN 1 is in every VLAN database and is never deleted, so a
device with one lists it (measured on two vIOS-L2 switches, VTP server and transparent,
2026-10-24: tests/fixtures/console/vios_l2_*_show_vlan_id_1.txt), and `vlan_read.parse` reads
the table. **A C8000V router lists VLAN 1 too, on no port** (C4508: both lab routers asked
through Show commands, 2026-12-08, tests/fixtures/operational/r2__show_vlan_id_1.txt), so only
VLAN 1 on a port says "yes"; VLAN 1 on no port is unreadable (a switch whose every port left
VLAN 1 is then unknown, and is answered by its NetBox device type). A device refusing the
command (IOS's ``% Invalid input detected at '^' marker.``) has no VLAN database: the refusal's
shape is IOS's and IOS-XE's own for a command they lack (`show foobar`,
tests/fixtures/operational/*__show_foobar.txt). An answer of any other shape is unreadable,
which leaves the device unknown and the VLAN refused. A wrong "no" refuses; only a VLAN table
with VLAN 1 on a port says "yes".

An answer is read once per request, from stored data only: the inventory (served from memory
for a NetBox list), the table, the device's committed capture and the platform-facts store (its
model, where NetBox names none), and the network's recorded Show commands runs. Never a device
read: :func:`ask` is the reader's alone.

**One check for every intent write path** (C2043, C2044): :func:`judge` refuses a change that
ADDS a VLAN (an entry of ``vlans`` present after and not before) to a device whose answer is
not yes, in :func:`refusal`'s words, which the intent patch (per operation), the intent
editor's commit, bulk intent and Revert intent (C2062: a revert's inverse that puts a VLAN
back) all use. Removing a VLAN, or leaving the list as it was, is
never asked about, so a document committed before the check stays committable.
"""

import json
import logging
import os
import re
import time

log = logging.getLogger(__name__)

TABLE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "platform_capabilities.json")
#: The check: one read at the privileged prompt (`readonly_commands`: a ``show``).
CHECK = "show vlan id 1"
_CHECK_WORDS = ("show", "vlan", "id", "1")
#: IOS's refusal of a command it lacks, its own line (captured on IOS and IOS-XE).
REFUSED = re.compile(r"% Invalid input detected at '\^' marker\.\s*$")
#: How many of a device's newest Show commands runs are read for the check's answer.
RUNS_READ = 200

DECLARED, MEASURED, UNKNOWN = "declared", "measured", "unknown"


def _table() -> dict:
    with open(TABLE_FILE, encoding="utf-8") as fh:
        return json.load(fh)


def declared(dialect: str, model: str):
    """The table's entry for *dialect* and device type *model* (``{"has", "basis", "source",
    ...}``), or None when it declares none. The device type is compared whole, ignoring case:
    never a prefix or a family."""
    dialect, model = (dialect or "").strip(), (model or "").strip()
    if not dialect or not model:
        return None
    types = (_table().get("vlan_database") or {}).get(dialect) or {}
    for name, entry in types.items():
        if name.casefold() == model.casefold() and isinstance(entry.get("has"), bool):
            return dict(entry, device_type=name)
    return None


def is_check(command: str) -> bool:
    """Whether *command* is the check, whole: its four words (IOS abbreviations allowed) and
    nothing after them, no output modifier (a filtered answer is another answer)."""
    from modules.nsot import reads

    words = str(command or "").split()
    return (len(words) == len(_CHECK_WORDS) and "|" not in str(command)
            and reads.matches(command, _CHECK_WORDS))


def read_answer(text) -> dict:
    """What the check's answer *text* says: ``{"has": True | False | None, "why"}``. A VLAN
    table, or IOS's line naming its VLAN database: True. IOS's refusal of the command: False.
    Anything else: None (unreadable, which neither allows nor declares anything)."""
    from modules.nsot import vlan_read

    text = str(text or "")
    got = vlan_read.parse("1", text)
    if got["state"] == "present":
        ports = (vlan_read.ROW.match(got["row"]).group(4) or "").strip()
        if not ports:
            # A C8000V router lists VLAN 1 too, on no port (C4508: both lab routers asked,
            # 2026-12-08, tests/fixtures/operational/r2__show_vlan_id_1.txt), so a VLAN 1
            # holding no port says nothing about a VLAN database: unreadable, which refuses.
            return {"has": None, "why": (f"it lists VLAN 1 on no port ({got['row']}), as a "
                                         "C8000V router answers too")}
        return {"has": True, "why": f"it lists VLAN 1 ({got['row']})"}
    if got["state"] == "absent":
        return {"has": True, "why": f"it answers from a VLAN database ({got['row']})"}
    refused = next((ln.strip() for ln in text.splitlines() if REFUSED.search(ln.strip())), "")
    if refused:
        return {"has": False, "why": f"it refuses the command ({refused})"}
    return {"has": None, "why": got["why"]}


def _when(at) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(at)))


def measured(list_name: str, hostname: str, *, cut: dict = None):
    """The newest readable answer *hostname* gave to the check in *list_name*'s recorded Show
    commands runs (its newest :data:`RUNS_READ`): ``{"has", "why", "at", "run"}``, or None.
    An unreadable or failed answer is passed over for an older readable one (a failed read
    keeps the last good value); an answer from before the name's cut is an earlier device's,
    and ends the search. Reads files only, where `reads` writes them, through the network's
    folder named and never created (`config.list_data_path`; C3519: it was made for a network
    that had none)."""
    from modules.config import list_data_path
    from modules.nsot import reads, retire

    got = reads.runs(list_name, device=hostname, limit=RUNS_READ,
                     data_dir=list_data_path(list_name))
    cut = retire.name_cuts(list_name) if cut is None else cut
    for run in got["runs"]:
        result = (run.get("results") or {}).get(hostname) or {}
        for answer in result.get("answers") or []:
            if answer.get("state") != reads.ANSWERED or not is_check(answer.get("command")):
                continue
            at = answer.get("at") or run.get("started_at")
            if not isinstance(at, (int, float)) or retire.before_retirement(cut, hostname, at):
                return None
            read = read_answer(answer.get("answer"))
            if read["has"] is None:
                continue
            return dict(read, at=_when(at), run=run.get("id", ""))
    return None


def _inventory(list_name: str) -> list:
    """*list_name*'s devices as the inventory serves them (`load_saved_devices`: from memory
    for a NetBox list). A seam for tests."""
    from modules.device import load_saved_devices
    from modules.nsot import listref

    return load_saved_devices(listref.resolve(list_name).csv_path)


def _model_of(list_name: str, device: dict) -> tuple:
    """``(model, basis)``: *device*'s model as Mercury reads it itself, where NetBox names no
    device type (C3590): the device page's (`device_page.hardware`: its committed capture's
    chassis or udi line, else the image its own SNMP sysDescr names, as the platform-facts
    reader stored it). Stored data only, never a device read. A seam for tests."""
    from modules import device_page
    from modules.nsot import listref

    got = device_page.hardware(listref.resolve(list_name), device)
    return (got.get("model") or "").strip(), got.get("model_from") or ""


def of(list_name: str, hostname: str, *, measure: bool = True) -> dict:
    """*hostname*'s VLAN database, and where the answer came from: ``{"hostname", "platform",
    "device_type", "device_type_from", "has": True | False | None, "source": declared |
    measured | unknown, "words", "at", "check"}``. *words* says the answer and its source, for
    a refusal or a preview to quote. The device type is NetBox's (the inventory's ``_model``),
    else the model Mercury reads itself (`_model_of`, C3590: an inventory naming no device
    type left every device undeclared). *measure* False reads the declaration by NetBox's
    device type alone (a network with no data folder has recorded no run and holds no
    capture, and reading them would make the folder): an undeclared device is then unknown."""
    from modules.nsot import platform

    try:
        device = next((d for d in _inventory(list_name) if d.get("hostname") == hostname), {})
    except Exception as exc:                          # noqa: BLE001 (unknown, said)
        log.warning("vlan capability: %s's inventory unreadable: %s", list_name, exc)
        device = {}
    dialect = platform.platform_for_device(device) if device else ""
    model = str(device.get("_model") or "").strip()
    model_from = "NetBox's device type" if model else ""
    if device and not model and measure:
        try:
            model, model_from = _model_of(list_name, device)
        except Exception as exc:                      # noqa: BLE001 (no model, said below)
            log.info("vlan capability: %s's model unreadable: %s", hostname, exc)
            model, model_from = "", ""
        model_from = model_from if model else ""
    out = {"hostname": hostname, "platform": dialect, "device_type": model,
           "device_type_from": model_from, "has": None, "source": UNKNOWN, "at": "",
           "check": CHECK}
    entry = declared(dialect, model)
    if entry is not None:
        state = "a VLAN database" if entry["has"] else "no VLAN database"
        owed = f"; owed: {entry['owed']}" if entry.get("owed") else ""
        read = ("" if model_from in ("", "NetBox's device type")
                else f", read from {model_from}")
        return dict(out, has=entry["has"], source=DECLARED, words=(
            f"declared: {state} (Mercury's platform table, {dialect} device type "
            f"{entry['device_type']}{read}, {entry.get('basis', '')}: "
            f"{entry.get('source', '')}{owed})"))
    try:
        seen = measured(list_name, hostname) if measure else None
    except Exception as exc:                         # noqa: BLE001 (unknown, said)
        log.warning("vlan capability: %s's Show commands runs unreadable: %s", list_name, exc)
        seen = None
    if seen is not None:
        state = "a VLAN database" if seen["has"] else "no VLAN database"
        return dict(out, has=seen["has"], source=MEASURED, at=seen["at"], words=(
            f"measured: {state} ({hostname}'s answer to \"{CHECK}\" at {seen['at']}, Show "
            f"commands run {seen['run']}: {seen['why']})"))
    return dict(out, words=unknown_words(hostname, dialect, model))


#: How long a device Mercury asked, or found answered, is left before it is looked at again. One
#: with a readable answer is never asked twice; this is for one that gave none, or whose answer
#: says nothing (VLAN 1 on no port), and for a device replaced under its name.
ASK_AGAIN_SECONDS = 86400
#: Whom the check Mercury runs itself is recorded as.
ASKED_BY = "Mercury's VLAN database check"


def unknown_device(list_name: str, hostname: str, dialect: str) -> bool:
    """Whether the check would answer something nothing else does (C3590): *dialect* is one the
    platform table keys (the check is IOS's own command), and *hostname* is neither declared nor
    measured. Stored data only."""
    if dialect not in (_table().get("vlan_database") or {}):
        return False
    return of(list_name, hostname)["source"] == UNKNOWN


def ask(list_name: str, hostname: str, conn) -> dict:
    """The check, asked on *conn*, the session its caller holds open to *hostname*, through the
    one read path (`reads.run`: the allowlist, the masking, the kept run), so :func:`measured`
    finds it and History shows it. `read_answer`'s answer with the ``run``; ``has`` None with
    why when the device did not answer."""
    from modules.nsot import reads

    run = reads.run(list_name, [hostname], [CHECK], ASKED_BY, by=reads.OPERATION, inline=True,
                    purpose="whether it has a VLAN database",
                    session=lambda _dev, fn: fn(conn))
    got = (run.get("results") or {}).get(hostname) or {}
    answer = next(iter(got.get("answers") or []), {})
    if answer.get("state") != reads.ANSWERED:
        return {"has": None, "run": run.get("id", ""),
                "why": answer.get("why") or got.get("why") or "it did not answer"}
    return dict(read_answer(answer.get("answer")), run=run.get("id", ""))


def unknown_words(hostname: str, dialect: str = "", model: str = "") -> str:
    """What an unknown answer says, naming what would answer it: the check, run through Show
    commands, or the device's NetBox device type, by which the platform table declares."""
    measure = (f"not declared and not measured: run \"{CHECK}\" on {hostname} (Show commands, "
               f"or Ask the device on its page) to measure it")
    if not model:
        return (f"{measure}, or name its device type in NetBox, by which Mercury's platform "
                f"table declares a VLAN database (none is named)")
    return (f"{measure}; Mercury's platform table declares nothing for "
            f"{dialect or 'an unknown platform'} device type {model}")


# ── the one check every intent write path asks (C1692, C2043, C2044) ──────────
#
# The intent patch (`intent_patch`, per operation, its apply pure), the intent editor's commit
# (`intent_edit.commit_many`), bulk intent (`bulk_intent.plan`) and Revert intent
# (`intent_ops.revert_entry`, its preview and apply; C2062) each refuse a VLAN added to
# a device whose answer is not yes, in these words. A VLAN removed, or a list left as it was,
# is never asked about, so a document committed before this check stays committable.

def _vlan_keys(doc) -> list:
    """``[(key, label)]`` for each entry of *doc*'s ``vlans``: a mapping by its ``id`` (as
    text, so ``40`` and ``"40"`` are one VLAN), anything else by its whole value."""
    vlans = doc.get("vlans") if isinstance(doc, dict) else None
    if vlans in (None, "", [], {}):
        return []
    out = []
    for entry in vlans if isinstance(vlans, list) else [vlans]:
        if isinstance(entry, dict) and entry.get("id") not in (None, ""):
            label = str(entry["id"]).strip()
            out.append(("id:" + label, label))
        else:
            label = json.dumps(entry, sort_keys=True, default=str)
            out.append(("entry:" + label, label))
    return out


def added(before, after) -> list:
    """The VLANs the intent document *after* holds and *before* does not, by id, in *after*'s
    order: what a change ADDS. A VLAN removed, renamed or left as it was is not added."""
    had = {key for key, _label in _vlan_keys(before)}
    out = []
    for key, label in _vlan_keys(after):
        if key not in had and label not in out:
            out.append(label)
    return out


def refusal(hostname: str, capability, adds: str) -> str:
    """The refusal of *adds* (what is added, as its caller names it: ``operations[0] adds VLAN
    40``) on *hostname*, or ``""`` when *capability* (`of`'s answer) says it has a VLAN
    database. A declared or measured "no", and an unknown (none given is unknown), each name
    the device, its platform and device type, where the answer came from, and, unknown, what
    would answer it. Never judged from a name or a role."""
    cap = capability if isinstance(capability, dict) else {}
    if cap.get("has") is True:
        return ""
    what = (f"{hostname} ({cap.get('platform') or 'platform not known'}, device type "
            f"{cap.get('device_type') or 'not named'})")
    if cap.get("has") is False:
        return (f"{adds}, and {what} has no VLAN database: "
                f"{cap.get('words') or 'said by its caller'}. Nothing is added")
    return (f"{adds}, and whether {what} has a VLAN database is "
            + (cap.get("words") or unknown_words(hostname, cap.get("platform") or "",
                                                 cap.get("device_type") or ""))
            + ". A VLAN is added only where a VLAN database is declared or measured")


#: Given as *capability* to :func:`judge` when no network was named to read the answer from.
NOT_READ = {"has": None, "words": "not read: no network was named to read it from"}


def judge(list_name: str, hostname: str, before, after, *, subject: str,
          capability=None) -> dict:
    """Whether the change from intent document *before* to *after* may be committed for
    *hostname*: ``{"ok": True, "added", "capability"}``, or the refusal ``{"ok": False,
    "status": 409, "stage": "capability", "hostname", "added", "capability", "error"}``, its
    words :func:`refusal`'s with *subject* (``this edit``, ``the change``) as what adds.

    The device's answer is read (`of`) only when the change adds a VLAN, and only when its
    caller did not hand in the *capability* it read for this request already."""
    vlans = added(before, after)
    if not vlans:
        return {"ok": True, "added": [], "capability": None}
    if capability is None:
        capability = of(list_name, hostname) if list_name else dict(NOT_READ)
    words = refusal(hostname, capability, (
        f"{subject} adds VLAN {vlans[0]}" if len(vlans) == 1
        else f"{subject} adds VLANs {', '.join(vlans)}"))
    if not words:
        return {"ok": True, "added": vlans, "capability": capability}
    return {"ok": False, "status": 409, "stage": "capability", "hostname": hostname,
            "added": vlans, "capability": capability, "error": words}
