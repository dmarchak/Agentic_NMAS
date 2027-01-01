"""Settings › Installation (board F, approved 2026-10-05; its records database card, board F2,
approved 2026-10-09): the settings that are the installation's own, for every network, never a
network's or Default's.

Built so far: the Connections tab's **Records database** card (F2). Its three conditions, the
operator's (2026-10-09):

1. **Save and Test work with the database down or the password wrong.** Save writes the
   installation's settings file and appends to the installation's settings record, a FILE, as
   the verified person; it never opens the database it configures. Test asks the database and
   says what it answered, a failure included.
2. **Test checks what host step 6a made and names the check that failed**
   (`records_db.TEST_STEPS`); the rest are "not tried".
3. **The card states the rotation order**: the server first (`scripts/host-steps/
   postgres-rotate.sh`), then Replace here, then Test.

The card is drawn from :func:`records_card`; the last Test's answer is kept (who, when, each
check) so it is readable later, and a Save or Replace after it says the Test is out of date.

Board F3 (signed off 2026-10-09) adds the NetBox connection, Proxmox, Commit author and Server
cards on Connections (the Server card drew its own tab on the board; C1364), every setting a control: :data:`CARDS`, drawn
by :func:`card`, saved by :func:`save_card`, tested by :func:`test_card`, their tokens replaced
by :func:`replace_secret`, and NetBox's master switch turned off by :func:`netbox_writes_off`.
"""

import json
import logging
import math
import os
import re
import time

from modules import change_windows as _change_windows
from modules import other_credentials as _other_credentials
from modules.ai.router_reads import PING_CHOICE, PING_CHOICE_KEY
from modules.fixit import policy as _fixit_policy

log = logging.getLogger(__name__)

#: The page's tabs (board F), in order. Server's one card is on Connections (C664: the operator,
#: 2026-10-11, "we don't need an entire tab for one setting"); an old `?tab=server` link opens
#: Connections. "AI and workflow" left with the AI family (D15, 2026-10-14). AI came back as
#: Settings › AI (board AI3, signed off under the Phase 7 mode 2026-10-27; C1843): each
#: network's background AI features, turned on after their estimate (modules/ai/settings_view).
#: Console servers (O8 of out-of-band ZTP, board A of
#: docs/boards/console-ztp.html): the installation's console-server ports, their keys and host
#: keys (routes/console_servers_v2.py).
#: Notifications (board H, artboard B; H9): the email relay, the webhooks and the teams
#: (modules/notify, templates/v2/_notify.html).
TABS = (("connections", "Connections"), ("access", "Access and identity"),
        ("platforms", "Platforms and roles"), ("console", "Console servers"),
        ("diagnostics", "Diagnostics"), ("ai", "AI"), ("notifications", "Notifications"))
BUILT_TABS = ("connections", "access", "platforms", "console", "diagnostics", "ai",
              "notifications")
#: The records database card's fields, in the card's order (the password is a secret, drawn
#: as set or unset and changed only by Replace…).
FIELDS = ("records_db_host", "records_db_port", "records_db_name", "records_db_user")
SECRET = "records_db_password"
#: Save's steps, in order: the manual's How it works page names each.
SAVE_STEPS = ("check", "write", "record")
#: Replace's steps: the new password checked, stored as a secret, recorded, then the Test.
REPLACE_STEPS = ("check", "store", "record", "test")
#: The password rule host step 6a and postgres-rotate.sh enforce on the server, so Mercury's
#: copy can only be one the server could have been given.
PASSWORD_RULE = re.compile(r"[A-Za-z0-9._~-]{24,}")
PASSWORD_WORDS = "letters, digits and . _ ~ - only, 24 characters or more"
#: The installation's settings record and the last Test's answer: owner-only files in data/.
RECORD = "settings_record.jsonl"
LAST_TEST = "records_db_test.json"


class Refused(ValueError):
    """Nothing was saved; the message names the field and why."""


def _now() -> float:
    return time.time()


def _iso(epoch) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(epoch))) if epoch else ""


def _path(name: str) -> str:
    from modules.config import DATA_DIR

    return os.path.join(DATA_DIR, name)


def _record(entry: dict) -> dict:
    """Append *entry* to the installation's settings record, owner-only. What it records is
    already done when this runs: a record that cannot be written says so."""
    from modules import records_migrate
    from modules.inventory_edit import actor_label

    now = _now()
    entry = dict(entry, at=now, at_iso=_iso(now), scope="installation",
                 actor_label=actor_label(entry.get("actor", ""),
                                         entry.get("actor_verified", "")))
    try:
        # C1328: under the file's cross-process lock, as every line store appends.
        records_migrate.file_append(_path(RECORD), entry)
        entry["recorded"] = True
    except OSError as exc:
        log.error("installation settings: %s done and NOT recorded: %s", entry.get("kind"), exc)
        entry.update(recorded=False, record_error=f"{type(exc).__name__}: {exc}")
    return entry


def changes(kinds=None) -> dict:
    """The installation's recorded changes, newest first. ``state``: ``absent`` (none yet),
    ``ok``, or ``unreadable`` (never read as none)."""
    p = _path(RECORD)
    if not os.path.exists(p):
        return {"state": "absent", "rows": []}
    try:
        with open(p, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{type(exc).__name__}: {exc}"}
    rows = [r for r in rows if kinds is None or r.get("kind") in kinds]
    return {"state": "ok", "rows": list(reversed(rows))}


def last_test() -> dict:
    """The last Test's answer: ``{"state": "absent"|"ok"|"unreadable", ...}`` with ``at``,
    ``actor_label``, ``ok``, ``steps`` and ``error`` when there is one."""
    p = _path(LAST_TEST)
    if not os.path.exists(p):
        return {"state": "absent"}
    try:
        with open(p, encoding="utf-8") as fh:
            return dict(json.load(fh), state="ok")
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "error": f"{type(exc).__name__}: {exc}"}


def _steps_drawn(result: dict) -> list:
    """Every TEST_STEPS check, in order: passed or failed with its detail, or not tried."""
    from modules import records_db as RD

    got = {s["name"]: s for s in result.get("steps") or []}
    out = []
    for name in RD.TEST_STEPS:
        s = got.get(name)
        out.append({"name": name, "words": RD.STEP_WORDS[name],
                    "state": "not_tried" if s is None else ("pass" if s["ok"] else "fail"),
                    "detail": (s or {}).get("detail", "")})
    return out


#: The Records database card's settings, as its form names them.
RECORDS_FIELDS = (("records_db_host", "Host"), ("records_db_port", "Port"),
                  ("records_db_name", "Database"), ("records_db_user", "Role"),
                  (SECRET, "Password"))
#: The kinds its Save and its Replace… are recorded as.
RECORDS_KINDS = ("records_db_save", "records_db_replace")


def records_changed() -> dict:
    """Who last changed each setting of the Records database card, and when (C3768)."""
    from modules import settings_changed

    return settings_changed.recorded(RECORDS_FIELDS, RECORDS_KINDS)


def records_card() -> dict:
    """The Records database card (board F2). ``state``: ``off`` (no host: every store on its
    files), ``untested`` (configured, never tested), ``answering`` (the last Test passed),
    ``failing`` (it failed); ``stale`` when a Save or Replace came after that Test."""
    from modules import records_db as RD

    c = RD.config()
    answer = last_test()
    saved = changes(kinds=RECORDS_KINDS)
    last_change = (saved["rows"] or [{}])[0].get("at", 0) if saved["state"] == "ok" else 0
    if not c["host"]:
        state = "off"
    elif answer["state"] != "ok":
        state = "untested"
    else:
        state = "answering" if answer.get("ok") else "failing"
    stale = state in ("answering", "failing") and last_change > answer.get("at", 0)
    version = next((s["detail"] for s in answer.get("steps") or []
                    if s["name"] == "version" and s["ok"]), "")
    # Off: no Test is drawn, an old one included (its checks would read as today's).
    return {"state": state, "stale": stale, "config": c, "test": answer,
            "loaded": _records_drawn(c),
            "steps": _steps_drawn(answer) if answer["state"] == "ok" and state != "off" else [],
            "version": version, "stores": [RD.STORE_WORDS[s] for s in RD.stores()],
            "test_unreadable": answer["state"] == "unreadable",
            "record_unreadable": saved["state"] == "unreadable",
            "rule_words": PASSWORD_WORDS}


def _typed(form: dict) -> dict:
    """The card's fields as the schema types them, refusing (naming the field) a value that is
    not one. An empty host is "off": every store on its files."""
    out = {}
    host = (form.get("records_db_host") or "").strip()
    if host and not re.fullmatch(r"[A-Za-z0-9.:_-]+", host):
        raise Refused(f"Host {host!r} is not a host name or address")
    out["records_db_host"] = host
    raw_port = (form.get("records_db_port") or "").strip() or "5433"
    if not raw_port.isdigit() or not 1 <= int(raw_port) <= 65535:
        raise Refused(f"Port {raw_port!r} is not a port number (1 to 65535)")
    out["records_db_port"] = int(raw_port)
    for key, label in (("records_db_name", "Database"), ("records_db_user", "Role")):
        value = (form.get(key) or "").strip()
        if host and not value:
            raise Refused(f"{label} is empty: with a host set, Mercury needs it to sign in")
        if value and not re.fullmatch(r"[A-Za-z0-9_]+", value):
            raise Refused(f"{label} {value!r} is not a PostgreSQL name (letters, digits, _)")
        out[key] = value or ("mercury")
    return out


def _records_drawn(c: dict) -> dict:
    """The records card's four fields as its form draws them and sends them back (R17)."""
    return {"records_db_host": str(c["host"] or ""), "records_db_port": str(c["port"]),
            "records_db_name": str(c["name"] or ""), "records_db_user": str(c["user"] or "")}


def save(form: dict, actor: str, verified: str, loaded=None) -> dict:
    """Save the card's fields (SAVE_STEPS): check them, write what the person changed to the
    installation's settings, record who and which fields. Never opens the database, so it works
    with it down. ``{"ok", "written", "nothing", "recorded", ...}``; raises `Refused` naming the
    field.

    *loaded* is what the card drew (CONCURRENCY_AUDIT R17, C813): a field still as drawn is not
    written, so another person's change to it since stands; a field the person changed that
    another person moved since refuses the Save, naming both values. Compared and written under
    one hold of the settings lock. A Save that does not say what it drew is refused."""
    from modules import records_db as RD
    from modules.config import settings_lock
    from modules.settings_schema import (NOT_LOADED, changed_since_loaded, moved_words,
                                         write_settings)

    if not isinstance(loaded, dict):
        raise Refused(NOT_LOADED)
    values = _typed(form)                                                     # check
    with settings_lock():
        c = RD.config()
        stored = {"records_db_host": c["host"], "records_db_port": c["port"],
                  "records_db_name": c["name"], "records_db_user": c["user"]}
        sent = {k: str(v) for k, v in values.items()}
        mine, moved = changed_since_loaded(sent, loaded, _records_drawn(c))
        if moved:
            raise Refused("; ".join(moved_words(moved)))
        changed = {k: values[k] for k in mine if stored[k] != values[k]}
        if not changed:
            return {"ok": True, "nothing": True, "written": [], "recorded": True}
        out = write_settings(changed, actor=actor)                            # write
    if not out["ok"]:
        raise Refused(out["error"])
    entry = _record({"kind": "records_db_save", "actor": actor, "actor_verified": verified,
                     "fields": sorted(changed)})                              # record
    return dict(entry, ok=True, nothing=False, written=sorted(changed))


def replace_password(new: str, actor: str, verified: str, tester=None) -> dict:
    """Replace Mercury's copy of the role's password (REPLACE_STEPS), then Test it. The server
    is changed first, by postgres-rotate.sh; this stores the same password as a secret and
    proves both sides agree. Raises `Refused` for a password the server could not have been
    given; never returns or records the value."""
    from modules.secrets_store import set_secret

    if not PASSWORD_RULE.fullmatch(new or ""):                                # check
        raise Refused(f"The new password must be {PASSWORD_WORDS} (the rule host step 6a "
                      f"and postgres-rotate.sh use); it was {len(new or '')} characters")
    if not set_secret(SECRET, new):                                           # store
        raise Refused("the secrets store refused the new password; nothing was replaced")
    entry = _record({"kind": "records_db_replace", "actor": actor, "actor_verified": verified,
                     "fields": [SECRET]})                                     # record
    return dict(entry, ok=True, tested=test(actor, verified, tester))         # test


def test(actor: str, verified: str, tester=None) -> dict:
    """Run the Test (records_db.test_connection) and keep its answer: who, when, each check.
    The database's own answer, a failure included; the settings are not changed."""
    from modules import records_db as RD
    from modules.config import open_secure
    from modules.inventory_edit import actor_label

    result = (tester or RD.test_connection)()
    now = _now()
    kept = {"at": now, "at_iso": _iso(now), "actor_label": actor_label(actor, verified),
            "ok": result["ok"],
            "steps": result.get("steps") or [], "error": result.get("error", "")}
    try:
        tmp = _path(LAST_TEST) + ".new"
        with open_secure(tmp, "w") as fh:
            json.dump(kept, fh, sort_keys=True)
        os.replace(tmp, _path(LAST_TEST))
        kept["kept"] = True
    except OSError as exc:
        log.error("installation settings: the records database Test's answer was not kept: %s",
                  exc)
        kept.update(kept=False, keep_error=f"{type(exc).__name__}: {exc}")
    return kept


# ── The other cards (board F3, signed off 2026-10-09) ─────────────────────────────────────────
#
# Board F's NetBox connection, Proxmox, Commit author and Server cards, on Connections (the
# board drew the Server card on its own tab; C1364), with every setting a control (the operator, 2026-10-09: nothing on
# Installation sends a person to today's page). The TFTP root is not drawn: it retires with the
# device file routes at 7.8, its only readers (C616). Each card is declared once here; one set
# of routes and one template draw them all.

#: A card's field kinds, and what each accepts.
KINDS = {
    "url": "an http:// or https:// address",
    "choice": "one of its choices",
    "switch": "on or off",
    "name": "letters, digits and . _ - only",
    "host": "a host name or address",
    "port": "a port number, 1 to 65535",
    "vmids": "VM ids, numbers separated by commas",
    "date": "a date, YYYY-MM-DD, or empty",
    "text": "text on one line",
    "email": "an email address",
    "usd": "a positive amount in US dollars, up to four decimals, with no maximum",
    "zone": "UTC, or a time zone's name such as America/Denver",
    # The email relay's (board H, artboard B; H9): each may be empty, which sends no email.
    "relay_host": "a DNS name or an IPv4 or IPv6 address, or empty for no relay",
    "sender": "one email address, or empty",
    "optional": "text on one line, or empty",
    # The no-change windows' one line (C2611; `change_windows.parse`).
    "windows": _change_windows.TEXT_WORDS,
    # The credentials Mercury does not hold (C1496; `other_credentials.parse`).
    "expiries": _other_credentials.WORDS,
}


def _f(key, label, kind, note="", choices=(), words=None):
    """One card field. *words*: what a person reads for each of a choice's stored values (the
    control's options and a saved change's words; a choice without one is drawn as stored)."""
    return {"key": key, "label": label, "kind": kind, "note": note, "choices": choices,
            "words": dict(words or {})}


#: "AI device reads sign in as" (`reads.AI_READS_AS_KEY`, C3661): its read-only choice is
#: offered and saved only while every device holds the account and its probe passed.
READS_AS_KEY = "ai_device_reads_as"

#: The toolbar's Assistant on or off (the operator, 2026-11-16; off by default): the one
#: switch base.html's Assistant button and panel, and the assistant's routes, read.
ASSISTANT_KEY = "ai_assistant_on"
#: What the assistant's routes answer while it is off.
ASSISTANT_OFF_WORDS = "The Assistant is off (Settings › Installation › AI, the Assistant card)."


def assistant_on() -> bool:
    """Whether the toolbar's Assistant is on: only a stored True is on, so a hand edit or a
    setting that cannot be read leaves it off (nothing drawn, its routes refusing). The key is
    read by its literal (`ASSISTANT_KEY`'s), so the read-for-a-list scan judges it host-wide
    (tests/test_network_settings_read_for_a_list.py)."""
    from modules.settings_schema import get_setting

    try:
        return get_setting("ai_assistant_on", False) is True
    except Exception as exc:                            # noqa: BLE001 (a page still draws)
        log.warning("the Assistant's setting could not be read (%s): read as off",
                    type(exc).__name__)
        return False


#: The cards, in the page's order. ``secret``: the secret Replace… changes (with ``with_id``,
#: a plain key replaced together with it: a Proxmox token is its id and secret), drawn before
#: field ``secret_at`` as board F3 orders it; ``integration``:
#: the client its Test asks, and whose stored health draws its badge.
CARDS = {
    "netbox": {
        "group": "netbox_connection", "title": "NetBox connection", "tab": "connections",
        "fields": (_f("netbox_url", "URL", "url"),
                   _f("netbox_auth_scheme", "Token sent as", "choice",
                      "NetBox 4.x tokens: Bearer; older: Token", ("Bearer", "Token")),
                   _f("netbox_verify_tls", "Check the certificate", "switch")),
        "secret": ("netbox_token", "API token"), "secret_at": 1, "with_id": None,
        "integration": "netbox",
        "note": "Each network's NetBox scope (its region) is per network, under that network.",
    },
    "proxmox": {
        "group": "proxmox", "title": "Proxmox", "tab": "connections",
        "fields": (_f("proxmox_url", "URL", "url"),
                   _f("proxmox_node", "Node", "name"),
                   _f("proxmox_token_expires", "Token expires", "date",
                      "typed in: the token is not allowed to read its own expiry"),
                   _f("proxmox_verify_tls", "Check the certificate", "switch"),
                   _f("proxmox_backup_vmids", "VMs whose backups are checked", "vmids"),
                   _f("proxmox_backup_storage", "Backup storage", "name")),
        "secret": ("proxmox_token_secret", "Token secret"), "secret_at": 2,
        "with_id": ("proxmox_token_id", "Token id"),
        "integration": "proxmox", "note": "",
    },
    "author": {
        "group": "git_author", "title": "Commit author", "tab": "connections",
        "fields": (_f("nsot_git_author_name", "Name", "text"),
                   _f("nsot_git_author_email", "Email", "email")),
        "secret": None, "with_id": None, "integration": None,
        "note": "The person is recorded in each commit's Actor: trailer; this is the commit's "
                "author line.",
    },
    "server": {
        "group": "web_server", "title": "Server", "tab": "connections",
        "fields": (_f("flask_host", "Listen address", "host"), _f("flask_port", "Port", "port")),
        "secret": None, "with_id": None, "integration": None,
        "note": "The listen address and port take effect at the next restart, and the result "
                "says so.",
    },
    # C2611, C4266: the daily spans in which no scheduled change starts (`change_windows`),
    # one line of text (`change_windows.text`, `parse`), beside the host's own Server card.
    "windows": {
        "group": "no_change_windows", "title": "No-change windows", "tab": "connections",
        "fields": (_f("no_change_windows", "Windows", "windows"),),
        "secret": None, "with_id": None, "integration": None,
        "note": "No scheduled change starts inside a window, and a run that reaches one stops "
                "there (the scheduled credential rotation today). Times are UTC, every day.",
    },
    # C1496: the credentials this installation relies on and Mercury does not hold, by name and
    # day, one line (`other_credentials.parse`), read by the credential-health reader.
    "others": {
        "group": "other_credentials", "title": "Other credentials", "tab": "connections",
        "fields": (_f("other_credentials", "Names and expiry days", "expiries"),),
        "secret": None, "with_id": None, "integration": None,
        "note": "Credentials this installation relies on that Mercury does not hold, such as a "
                "token a script uses. Needs attention warns 30 days before each one's day, and "
                "it is critical from 7. Give the name and the day, never the value.",
    },
    # C2512: whether Mercury asks GitHub at all (`reader_job.outside_off`), for a network where
    # an attempt to reach it is itself an incident.
    "outside": {
        "group": "outside_services", "title": "Outside services", "tab": "connections",
        "fields": (_f("ask_github", "Ask GitHub", "switch",
                      "on: Mercury asks whether a newer release was pushed, and what the "
                      "checks of each release said; off: it asks GitHub nothing and looks up "
                      "no name"),),
        "secret": None, "with_id": None, "integration": None,
        "note": "While it is off, Update offers no release, and an update waiting for its "
                "checks is not started. Each network's configuration repository has its own "
                "remote, under that network.",
    },
    # Phase 8's gateway (modules/ai; PHASE8_PLAN 13.1, 15.8, 15.12): the key, the two caps,
    # the hosted allowance with its recorded reason, and a Test that is one real, paid call
    # through the whole gateway, run only when a person presses it (never the integrations
    # reader's minute probe: `test` here, not `integration`). On the AI tab, moved there whole
    # from Connections (boards AI1 to AI5, decision 1; C1953), which keeps one line linking it.
    "ai": {
        "group": "ai_gateway", "title": "AI (hosted)", "tab": "ai",
        "fields": (_f("ai_cap_usd_per_day", "Cap per day", "usd",
                      "today's spend plus what a call is expected to cost (its prompt and its "
                      "task's typical answer), refused before it is sent, and held live while "
                      "it answers; no call has a cap of its own. No program maximum: the "
                      "limit is yours, and the provider bills what is spent"),
                   _f("ai_cap_day_boundary", "The day begins at", "zone",
                      "midnight in this zone, UTC unless set: when the day cap's count starts "
                      "again (a zone follows its daylight-saving changes)")),
        "secret": ("anthropic_api_key", "API key"), "secret_at": 0, "with_id": None,
        "integration": None, "test": "ai",
        "note": "Test sends one small call to the model, then one per AI troubleshooting "
                "request's answer format to check the provider accepts it, through the mask "
                "and the caps, and records each under History › AI calls.",
    },
    # AI troubleshooting on an incident's page (the operator's order of 2026-11-12, overnight
    # item 6: "a per-incident cap of $1.00", "AI mode Manual by default"; C3193): its mode and
    # its per-incident cap, on the AI tab beside the hosted card's day cap, saved, checked and
    # recorded (old and new, who and when) as every card's fields are. The cap is a positive
    # amount with no "no cap" (`_value`'s "usd"); Mercury never raises it.
    "fixit": {
        "group": "ai_troubleshoot", "title": "AI troubleshooting", "tab": "ai",
        "fields": (_f("ai_troubleshoot_mode", "AI mode", "choice",
                      "every network's default, for a network with no mode of its own: each "
                      "network is Off, Manual or "
                      "Automatic under AI troubleshooting below (and Automatic on the control "
                      "strip). Manual: a person's press on an incident's page starts AI "
                      "troubleshooting, and nothing starts by itself unless that network is "
                      "Automatic, within its spending limits; Off: none is offered or started, "
                      "and Mercury's own diagnosis still proposes a fix",
                      _fixit_policy.MODES, _fixit_policy.MODE_WORDS),
                   _f("ai_cap_usd_per_incident", "AI spend per incident", "usd",
                      "what one incident's AI calls may cost: spent plus the next attempt's "
                      "worst case, refused past it, naming both; there is no \"no cap\", and "
                      "Mercury never raises it"),
                   # "AI device reads sign in as" (the operator, 2026-11-14, C3661): Mercury's
                   # account by default; the read-only account offered only while every device
                   # holds it and its probe passed (`card` leaves it out otherwise, saying
                   # why), and refused at the Save then, naming the devices.
                   _f(READS_AS_KEY, "AI device reads sign in as", "choice",
                      "Mercury's account: the AI's device reads sign in as Show commands does; "
                      "the read-only account (hardened): offered only when every device holds "
                      "it and its probe passed", ("mercury", "read_only"),
                      {"mercury": "Mercury's account",
                       "read_only": "The read-only account (hardened)"})),
        "secret": None, "with_id": None, "integration": None,
        "note": "Every network's defaults: a network's own mode and spending limits, under AI "
                "troubleshooting below, take their place for it. An incident's page draws its "
                "spend against its network's cap; the day cap above still holds every call.",
    },
    # The toolbar's Assistant on or off (the operator, 2026-11-16: "hide it via a setting
    # (Settings > AI, "Assistant" on/off, default off for now)"): one switch, saved, checked
    # and recorded (old and new, who and when) as every card's fields are.
    "assistant": {
        "group": "ai_assistant", "title": "Assistant", "tab": "ai",
        "fields": (_f(ASSISTANT_KEY, "Assistant", "switch",
                      "on: every page's top bar draws the Assistant and its panel; off: none "
                      "is drawn, and its questions are refused"),),
        "secret": None, "with_id": None, "integration": None,
        "note": "Each question asked of the Assistant is one recorded AI call, within the caps "
                "above.",
    },
    # The AI features a person presses, one switch each (PHASE8_PLAN 18.3 rule 3, board AI3's
    # decision 4; `modules/ai/pressed.py`, which the gateway asks; C1953).
    "pressed": {
        "group": "ai_pressed", "title": "Features a person presses", "tab": "ai",
        "fields": (_f("ai_press_ask_in_words", "Ask in words", "switch"),
                   _f("ai_press_explain", "Explain an alert", "switch"),
                   _f("ai_press_intent_words", "Change intent in words", "switch"),
                   _f("ai_press_change_record", "Draft a change record", "switch"),
                   _f("ai_press_sdn_classify", "Classify an SDN detection", "switch"),
                   _f("ai_press_sdn_analyse", "Analyse an SDN network", "switch"),
                   _f("ai_press_sdn_policy", "Draft an SDN policy from words", "switch")),
        "secret": None, "with_id": None, "integration": None,
        "note": "Off stops new calls at once, for everyone; a call already running finishes. "
                "Test on the first card is always allowed.",
    },
    # "Let the read-only account ping and traceroute" (the operator, 2026-11-13; C3512: it was
    # set only in the settings file): one switch, saved, checked and recorded (old and new, who
    # and when) as every card's fields are; it changes no device by itself, each deploy of the
    # account's lines previews what it sends.
    "read_account": {
        "group": "ai_read_account", "title": "Read-only account", "tab": "ai",
        "fields": (_f(PING_CHOICE_KEY, PING_CHOICE, "switch",
                      "on: the read-only account's lines gain privilege exec all level 3 "
                      "ping and traceroute, which removes ping and traceroute from levels 0 "
                      "to 2 for every account on the device, and the AI's reads then ask a "
                      "sourced ping and a bounded traceroute; off (the default): neither line "
                      "is written, and the AI's ping is the plain one"),),
        "secret": None, "with_id": None, "integration": None,
        "note": "Saving changes no device: the account's lines reach a device only by a "
                "deploy, whose preview names each line and what it removes.",
    },
    # Notifications' email relay (board H, artboard B; H9): the installation's one relay, on
    # the Notifications tab beside the webhooks and teams, drawn by its own template
    # (`template`). Its password is the credential store's (`credentials.set_notify_secret`,
    # "relay"), never a setting, so `secret` is None and its Replace… and Test send to… are
    # routes/notify_v2.py's. Empty host: no email is sent.
    "relay": {
        "group": "notify_relay", "title": "Email relay", "tab": "notifications",
        "template": "v2/_notify_relay.html",
        "fields": (_f("notify_smtp_host", "Relay host", "relay_host",
                      "empty: no email is sent"),
                   _f("notify_smtp_port", "Port", "port"),
                   _f("notify_smtp_tls", "Security", "choice",
                      "plain only to a relay on this host's loopback",
                      ("starttls", "implicit", "none")),
                   _f("notify_smtp_username", "Username", "optional",
                      "empty: the relay takes mail without a login"),
                   _f("notify_smtp_from", "From", "sender", "the sender address, one address"),
                   _f("notify_link_base", "Mercury's address, for links", "url",
                      "what people open Mercury by (https://mercury.example), no path; empty: "
                      "a message's link is the page's path alone, and it says so")),
        "secret": None, "with_id": None, "integration": None,
        "note": "Uses the relay you choose. Mercury sends only from this host and stores the "
                "password encrypted.",
    },
}

#: The day cap (the operator, 2026-10-27): limits are the customer's, so there is no program
#: maximum. Two confirmations stand between a person and a costly mistake, each informative
#: and one more click, each drawn in the card with nothing written until it is pressed:
#:
#: - **A large increase**: the new cap at least LARGE_RATIO times the old one, or at least
#:   LARGE_STEP_USD more (a rise from $1.50 to $3 is large by the first, $100 to $160 by the
#:   second; $100 to $140 is neither). The confirmation says what it means: "Up to $X a day,
#:   about $Y a month at full use", the month MONTH_DAYS days.
#: - **No cap**: a control of its own (never an empty field), stored as null, confirmed only
#:   by typing NO_CAP_TYPED and giving a reason (one line, 1 to AI_REASON_MAX characters once
#:   its spaces are folded; the operator, 2026-10-29), kept in the card's record entry beside
#:   who, when and the change, and drawn on History. While it is set the card says NO_CAP_WORDS
#:   with who chose it, when and why (`no_cap_record`), the gateway refuses no call for the
#:   day's spend, `ai.controls.cap_state` answers no_cap for the toolbar, and Needs attention
#:   stands an "AI spend uncapped" row while hosted AI is on (`attention._ai_uncapped_row`).
#:   The installation's day cap is the only AI cap that can be unset: a background feature's
#:   day and month caps are positive amounts, refused otherwise (`ai.background._caps`).
NO_CAP_KEY = "ai_cap_usd_per_day"
LARGE_RATIO = 2.0
LARGE_STEP_USD = 50.0
MONTH_DAYS = 30
NO_CAP_TYPED = "no cap"
NO_CAP_WORDS = ("No cap is set: Mercury does not stop AI spend; the provider's own limit is "
                "the backstop")
#: The form's own fields beside a card's settings: the No cap choice, its typed confirmation
#: and its reason, and the large increase's confirm (the value confirmed, as drawn).
NO_CAP_FIELD, NO_CAP_TYPED_FIELD, CONFIRM_FIELD = "no_cap", "no_cap_typed", "confirm"
NO_CAP_REASON_FIELD = "no_cap_reason"

#: The hosted allowance's Allow (a person's recorded decision) and Turn off.
AI_HOSTED_ON_STEPS = ("check", "write", "record")
AI_HOSTED_OFF_STEPS = ("write", "record")
#: A reason's bounds: one line a person writes, long enough to say why.
AI_REASON_MIN, AI_REASON_MAX = 10, 300


def settings_place(name: str, label: str) -> str:
    """Where a person changes integration *name*'s settings on v2 (C617): its Installation card
    when it is the installation's own (NetBox, Proxmox), else the Default network's card or the
    network's own. One answer for every text that sends a person there."""
    card = next((s for s in CARDS.values() if s["integration"] == name), None)
    if card:
        # The card's own tab (C2156): every integration card is on Connections today, and a
        # card on another tab is named on it.
        tab = dict(TABS).get(card.get("tab") or "connections", "Connections")
        return f"Settings › Installation › {tab}, {card['title']}"
    return f"Settings › Default, the {label} card (or the network's own)"


#: A card's Save (its steps named on the manual's installation-settings page).
CARD_SAVE_STEPS = ("check", "write", "record")
#: A card's Replace…: the new secret checked, stored, recorded, then the card's Test.
CARD_REPLACE_STEPS = ("check", "store", "record", "test")
#: NetBox's Turn off: the master switch written off, then recorded. Turning it on is the confirm
#: of an operation that writes to NetBox (`netbox_ops.turn_writes_on`), never this card.
WRITES_OFF_STEPS = ("write", "record")
#: The fields a restart reads (the result says the change waits for one).
RESTART_KEYS = ("flask_host", "flask_port")
#: The record kinds the cards write (the records database's are its own, above).
CARD_KINDS = ("card_save", "card_replace", "netbox_writes_off", "netbox_writes_on", "ai_hosted_allow",
              "ai_hosted_off")


def _health(name: str) -> dict:
    """The integration's stored health (the integrations reader, every 60 s): ``state`` up,
    down, refused, not_configured or ``unread``, with its message and the value's time. Never a
    probe per page: Test is the person asking now."""
    from modules import reader_job

    got = reader_job.read_cached("integrations")
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    if got.get("state") != "ok" or not good:
        return {"state": "unread", "message": "the integrations reader has not stored a value",
                "at_iso": ""}
    item = next((i for i in (good.get("value") or {}).get("integrations") or []
                 if i.get("name") == name), None)
    if item is None:
        return {"state": "unread", "message": f"the reader's value names no {name}",
                "at_iso": ""}
    return {"state": item.get("state") or "down", "message": item.get("message") or "",
            "at_iso": good.get("value_at") or ""}


#: How a connection's stored health reads in Connections' sentence (`sentence`); the first
#: two are the state to act on, which the sentence leads with.
HEALTH_WORDS = {"down": "does not answer", "refused": "refuses its credential",
                "up": "answers", "not_configured": "is not set up",
                "unread": "has not been read yet"}
#: The same, said of two or more connections at once (C4701: "NetBox connection and Proxmox
#: has not been read yet").
HEALTH_WORDS_MANY = {"down": "do not answer", "refused": "refuse their credentials",
                     "up": "answer", "not_configured": "are not set up",
                     "unread": "have not been read yet"}
ACT_ON = ("down", "refused")


def sentence(cards: list) -> dict:
    """Connections' one sentence (Stage 5 step 2; the operator's GUI pick of 2026-11-25: C),
    from the health the same cards draw (`card`'s ``health``, the integrations reader's stored
    value, never a probe): ``{"lead", "rest"}``. The lead is a connection to act on (one that
    does not answer or refuses its credential), else every connection's state; empty for a tab
    whose cards carry no connection."""
    from modules.words import series

    by = {}
    for c in cards:
        h = c.get("health")
        if h:
            by.setdefault(h.get("state") or "unread", []).append(c["spec"]["title"])
    if not by:
        return {}

    def said(states):
        parts = [f"{series(by[s])} "
                 f"{(HEALTH_WORDS_MANY if len(by[s]) > 1 else HEALTH_WORDS).get(s, s)}"
                 for s in states if by.get(s)]
        return (series(parts) + ".") if parts else ""
    rest_states = [s for s in HEALTH_WORDS if s not in ACT_ON] + \
        [s for s in by if s not in HEALTH_WORDS]
    lead = said(ACT_ON)
    return {"lead": lead, "rest": said(rest_states)} if lead else \
        {"lead": said(rest_states), "rest": ""}


def _writes_state() -> dict:
    """NetBox's master switch: on or off, and the last Turn off on record (who, when)."""
    from modules.settings_schema import get_setting

    on = bool(get_setting("netbox_allow_writes", False))
    last = (changes(kinds=("netbox_writes_off",))["rows"] or [None])[0]
    return {"on": on, "last_off": None if on else last}


def card(name: str, ai_state: bool = True, typed: dict = None) -> dict:
    """One card as drawn: its fields with today's values (a secret only as set or not set),
    its integration's stored health, and NetBox's master switch; the AI card's allowance and
    today's spend, and who last changed it, unless *ai_state* is off (the Replace form draws
    none of them).

    *typed*, a refused Save's form (`form_keys`): each field is drawn as the person typed it,
    so the refusal can be corrected in place (the operator's walk, 2026-11-07: the relay card
    redrew Relay host empty after refusing it). Only a card's fields, which are settings: a
    card's secret is never one of them (Replace… is its own form, and its value is never drawn).
    What the card drew from the store (``loaded``, R17) stays the store's, so a field another
    person moved meanwhile is still refused, naming both."""
    from modules import settings_changed
    from modules.secrets_store import is_set
    from modules.settings_schema import DEFAULTS, get_setting

    spec = CARDS[name]
    fields = []
    for f in spec["fields"]:
        value = get_setting(f["key"], DEFAULTS.get(f["key"]))
        fields.append(dict(f, value=value, kind_words=KINDS[f["kind"]]))
    out = {"name": name, "spec": spec, "fields": fields, "health": None, "writes": None,
           "secret_set": bool(spec["secret"]) and is_set(spec["secret"][0]),
           "id_value": get_setting(spec["with_id"][0], "") if spec["with_id"] else ""}
    out["loaded"] = {f["key"]: _drawn(f, f["value"]) for f in fields}
    if ai_state:
        out["changed"] = settings_changed.installation(name)
    if typed is not None:
        secrets = {k for k in (spec["secret"] or ())[:1] + (spec["with_id"] or ())[:1] if k}
        for f in fields:
            if f["key"] in secrets:
                continue
            raw = typed.get(f["key"])
            if f["kind"] == "switch":
                f["value"] = raw not in (None, "", "off", "0", "false")
            elif f["kind"] == "expiries" and _other_credentials.SECRET_LIKE.search(raw or ""):
                continue                 # what reads as a value is not drawn back (C1496)
            elif raw is not None:
                f["value"] = raw
    for f in fields:
        if f["kind"] == "usd":
            f["amount"] = amount_text(f["value"])
        if f["kind"] == "windows" and isinstance(f["value"], list):
            f["value"] = _change_windows.text(f["value"])   # its one line (C2611)
        if f["key"] == READS_AS_KEY:
            f.update(reads_as_offer(f))
        if f["key"] == _fixit_policy.CAP_KEY:
            # C3873: say which networks' own limits take this amount's place for them.
            over = _fixit_policy.cap_overrides()
            if over:
                f["note"] = (f"{f['note']}. Not used on "
                             + ", ".join(f"{n} (its own {_fixit_policy.money(u)})"
                                         if u is not None else f"{n} (its own, unreadable)"
                                         for n, u in over)
                             + f": each network's own limit takes its place there "
                               f"({_fixit_policy.NETWORK_CAP_WHERE})")
    if spec["integration"]:
        out["health"] = _health(spec["integration"])
    if name == "netbox":
        out["writes"] = _writes_state()
    if spec.get("test") == "ai" and ai_state:
        from modules.ai import calls, gateway, profiles
        out["hosted"] = gateway.hosted_allowed()
        out["prices"] = profiles.table()
        # What the card draws of the day's spend, and no more: the counted rows' ids are the
        # caps' judges' (C2054), not the card's.
        got = calls.spent_usd(calls.today())
        out["spent"] = {k: got.get(k) for k in ("state", "usd", "calls", "error")}
        out["resets"] = calls.reset_info()
        out["reason_bounds"] = (AI_REASON_MIN, AI_REASON_MAX)
        # The No cap choice, beside the day cap's field: ticked while no cap is set, with the
        # card's words saying what that means.
        unset = gateway.day_cap() is None
        out["cap_words"] = money(gateway.day_cap())
        out["no_cap"] = {"key": NO_CAP_KEY, "set": unset, "words": NO_CAP_WORDS,
                         "typed": NO_CAP_TYPED, "by": no_cap_record() if unset else None}
    return out


def reads_as_offer(f: dict) -> dict:
    """"AI device reads sign in as" as the card draws it (C3661): the read-only choice offered
    only while the coverage the reader holds (`read_account.held`, display only: never read live
    for a page) says every device holds the account and its probe passed; otherwise left out of
    the choices (unless it is the value saved, which stays drawn), its note naming why. The
    Save asks again, live (`save_card`)."""
    from modules.nsot import read_account

    got = read_account.held()
    if got["value"] is None:
        missing = [f"the read-only account's coverage is not read yet ({got['why']})"]
    else:
        missing = read_account.reads_as_unready(got["value"])
    if not missing:
        return {}
    shown = "; ".join(missing[:4]) + (f"; and {len(missing) - 4} more" if len(missing) > 4
                                      else "")
    choices = tuple(c for c in f["choices"] if c != "read_only" or f["value"] == "read_only")
    return {"choices": choices,
            "note": (f"{f['note']}. Not offered now: {shown} (Credentials › Profiles, the "
                     "read-only account's coverage)")}


def form_keys(name: str) -> tuple:
    """What a card's Save reads from its form: each field, and on the AI card the No cap
    choice, its typed confirmation and reason, and the large increase's confirm."""
    keys = tuple(f["key"] for f in CARDS[name]["fields"])
    if any(k == NO_CAP_KEY for k in keys):
        keys += (NO_CAP_FIELD, NO_CAP_TYPED_FIELD, NO_CAP_REASON_FIELD, CONFIRM_FIELD)
    return keys


def _one_line(text) -> str:
    """A reason as it is kept: one line, its runs of spaces and line breaks folded to one
    space, trimmed."""
    return " ".join((text or "").split())


def no_cap_record() -> dict:
    """Who chose no cap for the installation's day cap, when and why: the newest AI card Save
    that changed the day cap, when it changed it to none. ``state`` ``ok`` with
    ``actor_label``, ``at_iso`` and ``reason`` (empty for a Save from before a reason was
    asked); ``absent`` when no card Save set it (a hand-edited file, or the newest Save of the
    cap set an amount); ``unreadable`` with ``error`` (never read as absent)."""
    got = changes(kinds=("card_save",))
    if got["state"] == "unreadable":
        return {"state": "unreadable", "error": got.get("error", "")}
    for r in got["rows"]:
        c = next((c for c in r.get("changes") or [] if c.get("key") == NO_CAP_KEY), None)
        if c is None:
            continue
        if c.get("new") is not None:
            break
        return {"state": "ok", "actor_label": r.get("actor_label") or "",
                "at_iso": r.get("at_iso") or "", "reason": r.get("reason") or ""}
    return {"state": "absent"}


def money(value) -> str:
    """A cap as a person reads it, through the one formatter (`modules.money.usd`, an exact
    amount): "$80.00", "$2,400.00", "$1.50", "$0.0125"; None is no cap."""
    from modules.money import usd

    return "no cap" if value is None else usd(value, exact=True)


def amount_text(value) -> str:
    """An amount as its field holds it, the "$" drawn beside the field: "1.50", "5000.00",
    "0.0125"; no cap is an empty field, and what a person typed (a refused Save's form) is
    left as typed."""
    if value is None:
        return ""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    return money(value).lstrip("$").replace(",", "")


def value_words(kind: str, value, words: dict = None) -> str:
    """A card field's value in a change's words: money for an amount, on or off for a switch,
    a choice as its control draws it (*words*, the field's own: "Manual" for ``manual``),
    "empty" for nothing."""
    if kind == "usd":
        return money(value)
    if kind == "switch":
        return "on" if value else "off"
    if kind == "windows" and isinstance(value, list):
        return _change_windows.text(value) or "none"
    if value in (None, ""):
        return "empty"
    return (words or {}).get(value, str(value)) if isinstance(value, str) else str(value)


def _words_of(key: str) -> dict:
    """The words a card's choice field draws its values by, or ``{}``: declared once, on the
    field (`_f`)."""
    return next((f["words"] for c in CARDS.values() for f in c["fields"] if f["key"] == key),
                {})


def change_words(change: dict) -> str:
    """One recorded change: "Cap per day $50 → $80", "AI mode Manual → Off"."""
    kind, words = change.get("kind", ""), _words_of(change.get("key", ""))
    return (f"{change.get('label') or change.get('key', '?')} "
            f"{value_words(kind, change.get('old'), words)} → "
            f"{value_words(kind, change.get('new'), words)}")


def _kept(value):
    """A field's value as the record keeps it: masked by position and by known secret (a URL's
    user and password, a stored secret's value), though no card field is a secret."""
    if not isinstance(value, str):
        return value
    from modules.redact import redact_text
    return redact_text(value)


def is_large(old, new) -> bool:
    """A large increase of the day cap: from a cap to a higher one at least LARGE_RATIO times
    it, or at least LARGE_STEP_USD more. From no cap, or a decrease, is never large."""
    if old is None or new is None or new <= old:
        return False
    return new >= LARGE_RATIO * old or new - old >= LARGE_STEP_USD


def _confirmation(f: dict, old, new, form: dict, values: dict, loaded: dict, by_key: dict):
    """The confirmation the day cap's change needs before it is written, or None. ``kind``
    "large" (an increase `is_large` judges) or "no_cap" (from a cap to none, which needs the
    words typed AND a reason); ``refused`` when a No cap's confirmation was sent without
    either, naming each that is missing."""
    typed = form.get(NO_CAP_TYPED_FIELD)
    given = form.get(NO_CAP_REASON_FIELD)
    reason = _one_line(given)
    words = typed is not None and " ".join(typed.lower().split()) == NO_CAP_TYPED
    if new is None and old is not None:
        if words and 0 < len(reason) <= AI_REASON_MAX:
            return None
        kind = "no_cap"
    elif is_large(old, new):
        if (form.get(CONFIRM_FIELD) or "").strip() == _drawn(f, new):
            return None
        kind = "large"
    else:
        return None
    refused = ""
    if kind == "no_cap" and (typed is not None or given is not None):
        missing = []
        if not words:
            missing.append(f"the words {NO_CAP_TYPED!r} typed to confirm ("
                           + ("nothing was typed" if not (typed or "").strip()
                              else "something else was") + ")")
        if not reason:
            missing.append("a reason, one line (none was given)")
        elif len(reason) > AI_REASON_MAX:
            missing.append(f"a reason of at most {AI_REASON_MAX} characters (this one has "
                           f"{len(reason)})")
        refused = f"no cap needs {' and '.join(missing)}; the cap stays {money(old)}"
    return {"kind": kind, "label": f["label"], "old_words": money(old),
            "new_words": money(new), "confirm": _drawn(f, new),
            "implication": ("" if new is None else
                            f"Up to {money(new)} a day, about {money(new * MONTH_DAYS)} a month "
                            "at full use"),
            "sent": {k: _drawn(by_key[k], v) for k, v in values.items()},
            "loaded": loaded, "refused": refused, "typed": NO_CAP_TYPED,
            "reason": reason if kind == "no_cap" else "", "reason_max": AI_REASON_MAX}


def _drawn(f: dict, value) -> str:
    """A field's value as the card's form sends it back: a switch "on" or "", anything else
    its text. What the card drew (``loaded``, R17) and what a Save sent compare in this form."""
    if f["kind"] == "switch":
        return "on" if value else ""
    if f["kind"] == "windows" and isinstance(value, list):
        return _change_windows.text(value)
    return "" if value is None else str(value).strip()


def _value(f: dict, raw):
    """One field's value as the schema types it, or `Refused` naming the field and the kind."""
    kind, label = f["kind"], f["label"]
    if kind == "switch":
        return raw not in (None, "", "off", "0", "false")
    text = (raw or "").strip()

    def no():
        return Refused(f"{label} {text!r} is not {KINDS[kind]}")

    if kind == "url":
        if text and not re.fullmatch(r"https?://[^\s/]+(/\S*)?", text):
            raise no()
        return text
    if kind == "choice":
        if text not in f["choices"]:
            raise no()
        return text
    if kind == "name":
        if text and not re.fullmatch(r"[A-Za-z0-9._-]+", text):
            raise no()
        return text
    if kind == "host":
        if not re.fullmatch(r"[A-Za-z0-9.:_-]+", text):
            raise no()
        return text
    if kind == "port":
        if not text.isdigit() or not 1 <= int(text) <= 65535:
            raise no()
        return int(text)
    if kind == "vmids":
        if not re.fullmatch(r"[0-9, ]*", text):
            raise no()
        return ", ".join(t for t in re.split(r"[ ,]+", text) if t)
    if kind == "date":
        if text and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            raise no()
        if text:
            try:
                time.strptime(text, "%Y-%m-%d")
            except ValueError:
                raise no() from None
        return text
    if kind == "email":
        if not re.fullmatch(r"[^\s@]+@[^\s@]+", text):
            raise no()
        return text
    if kind == "usd":
        # No program maximum (the operator, 2026-10-27: limits are the customer's); a
        # thousands comma is taken ("5,000"). More than $0: a cap of nothing is no cap's job.
        plain = (text.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d{1,4})?", text)
                 else text)
        if not re.fullmatch(r"-?\d+(\.\d{1,4})?", plain) or not math.isfinite(float(plain)):
            raise no()
        if float(plain) <= 0:
            raise Refused(f"{label} {text!r} is not a positive amount: it must be more than $0"
                          + ("; to stop AI, turn hosted AI off; for no cap, choose No cap"
                             if f["key"] == NO_CAP_KEY else ""))
        return float(plain)
    if kind in ("relay_host", "sender"):
        from modules.notify import addresses
        if not text:
            return text
        try:
            return (addresses.check_host(text) if kind == "relay_host"
                    else addresses.check_email(text))
        except ValueError:
            raise no() from None
    if kind == "optional":
        if "\n" in text or "\r" in text:
            raise no()
        return text
    if kind == "windows":
        if "\n" in text or "\r" in text:
            raise no()
        try:
            return _change_windows.parse(text)
        except ValueError as exc:
            raise Refused(f"{label}: {exc}; each window is HH:MM-HH:MM, then in its zone if "
                          "it is not UTC, then its reason, "
                          "separated by ;") from None
    if kind == "expiries":
        if "\n" in text or "\r" in text:
            raise no()
        try:
            return _other_credentials.text(_other_credentials.parse(text))
        except ValueError as exc:
            raise Refused(f"{label}: {exc}. Nothing was saved") from None
    if kind == "zone":
        from modules.ai import calls
        if not re.fullmatch(r"[A-Za-z0-9_+/-]{1,64}", text) or not calls.valid_boundary(text):
            raise no()
        return text
    if "\n" in text or "\r" in text or not text:
        raise no()
    return text


def save_card(name: str, form: dict, actor: str, verified: str, loaded=None) -> dict:
    """Save a card's fields (CARD_SAVE_STEPS): check each, write what the person changed to the
    installation's settings, record who and, for each field changed, its old and new value (a
    card's fields are never secrets: those go through Replace…; each value is masked as it is
    kept all the same). A switch the form did not send is off.
    ``{"ok", "written", "nothing", "restart", "recorded", "changes", ...}``.

    The day cap's change may need a confirmation first (`_confirmation`: a large increase, or
    no cap): then nothing is written and ``{"ok": False, "confirm": {...}}`` comes back, the
    card drawing it with the values as sent and *loaded* as drawn, for one more press.

    *loaded* is what the card drew (CONCURRENCY_AUDIT R17): a field still as drawn is not
    written, so another person's change to it since stands; a field the person changed that
    another person moved since refuses the Save, naming both values. Compared and written under
    one hold of the settings lock. A Save that does not say what it drew is refused."""
    from modules.config import settings_lock
    from modules.settings_schema import (DEFAULTS, NOT_LOADED, changed_since_loaded,
                                         get_setting, moved_words, write_settings)

    spec = CARDS[name]
    if not isinstance(loaded, dict):
        raise Refused(NOT_LOADED)
    by_key = {f["key"]: f for f in spec["fields"]}
    # No cap is its own control: chosen, the day cap's field is not read (never an empty
    # field meaning none).
    values = {k: (None if k == NO_CAP_KEY and form.get(NO_CAP_FIELD) == "on"         # check
                  else _value(f, form.get(k))) for k, f in by_key.items()}
    with settings_lock():
        now = {k: get_setting(k, DEFAULTS.get(k)) for k in by_key}
        mine, moved = changed_since_loaded({k: _drawn(by_key[k], v) for k, v in values.items()},
                                           loaded, {k: _drawn(by_key[k], v)
                                                    for k, v in now.items()})
        if moved:
            raise Refused("; ".join(moved_words(moved)))
        changed = {k: values[k] for k in mine if values[k] != now[k]}
        if not changed:
            return {"ok": True, "nothing": True, "written": [], "recorded": True,
                    "restart": False}
        if changed.get(READS_AS_KEY) == "read_only":
            # Offered only when every device holds it and its probe passed (C3661): asked now,
            # live, never from what the card drew.
            from modules.nsot import read_account
            why = read_account.reads_as_refusal()
            if why:
                raise Refused(f"AI device reads sign in as stays "
                              f"{_words_of(READS_AS_KEY).get(now[READS_AS_KEY], now[READS_AS_KEY])}"
                              f": {why}")
        if NO_CAP_KEY in changed:
            ask = _confirmation(by_key[NO_CAP_KEY], now[NO_CAP_KEY], changed[NO_CAP_KEY],
                                form, values, loaded, by_key)
            if ask:
                return {"ok": False, "confirm": ask, "written": []}
        out = write_settings(changed, actor=actor)                                   # write
    if not out["ok"]:
        raise Refused(out["error"])
    changes = [{"key": k, "label": by_key[k]["label"], "kind": by_key[k]["kind"],
                "old": _kept(now[k]), "new": _kept(changed[k])} for k in sorted(changed)]
    # No cap's reason (confirmed above, never empty) is kept beside who, when and the change,
    # masked at rest as every kept value is.
    why = ({"reason": _kept(_one_line(form.get(NO_CAP_REASON_FIELD)))}
           if NO_CAP_KEY in changed and changed[NO_CAP_KEY] is None else {})
    entry = _record(dict({"kind": "card_save", "card": name, "actor": actor,        # record
                          "actor_verified": verified, "fields": sorted(changed),
                          "changes": changes}, **why))
    return dict(entry, ok=True, nothing=False, written=sorted(changed),
                change_words=[change_words(c) for c in changes],
                restart=any(k in changed for k in RESTART_KEYS))


def test_card(name: str, client=None, actor: str = "") -> dict:
    """The card's Test: its integration asked now, with what is saved; nothing changed. The
    answer is drawn in the card (the badge stays the reader's, refreshed on its minute). The
    AI card's Test is the gateway's connection check, one recorded call as *actor*."""
    from modules.integrations import get_integration

    spec = CARDS[name]
    if spec.get("test") == "ai":
        from modules.ai import connection, triggers
        # A person's press of Test or Replace… (their routes pass the request's actor).
        # The ping, then each AI troubleshooting schema once (`connection.card_test`).
        got = connection.card_test(actor=actor, trigger=triggers.person(actor))
        now = _now()
        if got.get("error") == "ai_off":
            # The installation's own setting refused it (C1678): information, never a failure.
            why = got.get("detail") or "not allowed"
            return {"ok": False, "off": True, "error": "",
                    "message": f"Not sent: hosted AI is off until allowed ({why})",
                    "at": now, "at_iso": _iso(now), "call_id": got.get("call_id", "")}
        return {"ok": bool(got.get("ok")), "message": got.get("detail") or "",
                "error": "" if got.get("ok") else
                f"{(got.get('error') or 'failed').replace('_', ' ')}: {got.get('detail') or ''}",
                "at": now, "at_iso": _iso(now), "call_id": got.get("call_id", "")}
    if not spec["integration"]:
        raise Refused(f"{spec['title']} has no Test: it configures no service to ask")
    c = client or get_integration(spec["integration"])
    # A person's Test asks more than the reader's minute probe where the client says so
    # (NetBox: each type the tool reads, C468); otherwise the same `test_connection`.
    ask = getattr(c, "test_now", None) or c.test_connection
    try:
        got = ask()
    except Exception as exc:                                            # noqa: BLE001
        got = {"ok": False, "error": f"the test raised {type(exc).__name__}: {exc}"}
    now = _now()
    return {"ok": bool(got.get("ok")), "message": got.get("message") or "",
            "error": got.get("error") or "", "at": now, "at_iso": _iso(now)}


def replace_secret(name: str, form: dict, actor: str, verified: str, client=None) -> dict:
    """Replace a card's secret (CARD_REPLACE_STEPS): check, store it as a secret (with its id
    when the card has one), record the names, then Test. The value is never returned, logged
    or recorded."""
    from modules.secrets_store import set_secret
    from modules.settings_schema import write_settings

    spec = CARDS[name]
    if not spec["secret"]:
        raise Refused(f"{spec['title']} holds no secret")
    key, label = spec["secret"]
    new = (form.get(key) or "").strip()
    # Printable ASCII but space: `!` to `~` (0x21 to 0x7e), written as the characters, so the
    # class has no letters whose case could change and nothing in it mean the same either way.
    if not new or not re.fullmatch(r"[!-~]+", new):                                # check
        raise Refused(f"the new {label.lower()} is empty or holds a space or a character a "
                      "token never has; nothing was replaced")
    fields = [key]
    if spec["with_id"]:
        id_key, id_label = spec["with_id"]
        new_id = (form.get(id_key) or "").strip()
        if not re.fullmatch(r"[^\s@!]+@[^\s@!]+![A-Za-z0-9._-]+", new_id):
            raise Refused(f"{id_label} {new_id!r} is not a Proxmox token id "
                          "(user@realm!name); nothing was replaced")
        out = write_settings({id_key: new_id}, actor=actor)                        # store
        if not out["ok"]:
            raise Refused(out["error"])
        fields.insert(0, id_key)
    if not set_secret(key, new):
        raise Refused(f"the secrets store refused the new {label.lower()}; "
                      + ("its id was written, the secret was not" if spec["with_id"]
                         else "nothing was replaced"))
    entry = _record({"kind": "card_replace", "card": name, "actor": actor,          # record
                     "actor_verified": verified, "fields": fields})
    return dict(entry, ok=True, tested=test_card(name, client, actor=actor))        # test


def ai_allow(reason: str, actor: str, verified: str, *, terms: bool = False,
             provider_limit: bool = False) -> dict:
    """Allow hosted AI (AI_HOSTED_ON_STEPS): a person's decision about data leaving the host and
    about money, so every step of the card's list is held (board AI5, PHASE8_PLAN 18.3 rule 7,
    C1953): an API key is stored, the cost terms are accepted (*terms*), and a reason of their
    own is given (one line, 10 to 300 characters); a refusal names each one missing. Written
    with who and when as `ai_hosted` and recorded. The gateway refuses every call until it is
    set. What was accepted, and whether the person says the provider's own spending limit is
    set (*provider_limit*: Mercury cannot read it), is in the record alone: a new key in the
    stored allowance is one the release before this would refuse to read after a rollback."""
    from modules.ai import profiles
    from modules.secrets_store import is_set
    from modules.settings_schema import write_settings

    text = " ".join((reason or "").split())                                        # check
    missing = []
    if not is_set(CARDS["ai"]["secret"][0]):
        missing.append("no API key is stored (Replace… on this card)")
    if not terms:
        missing.append("the cost terms are not accepted")
    if not AI_REASON_MIN <= len(text) <= AI_REASON_MAX:
        missing.append(f"a reason of {AI_REASON_MIN} to {AI_REASON_MAX} characters is "
                       f"required (this one has {len(text)})")
    if missing:
        raise Refused("; ".join(missing) + ": hosted AI stays off")
    now = _now()
    out = write_settings({"ai_hosted": {"by": actor, "at": _iso(now), "reason": text}},
                         actor=actor)                                                # write
    if not out["ok"]:
        raise Refused(out["error"])
    entry = _record({"kind": "ai_hosted_allow", "card": "ai", "actor": actor,       # record
                     "actor_verified": verified, "fields": ["ai_hosted"], "reason": text,
                     "changes": [
                         {"key": "ai_cost_terms", "label": "Cost terms", "kind": "text",
                          "old": "not accepted",
                          "new": f"accepted, at the prices read {profiles.PRICES_AS_OF}"},
                         {"key": "ai_provider_limit", "label": "The provider's own limit",
                          "kind": "text", "old": "not said",
                          "new": "said to be set" if provider_limit else "not said"}]})
    return dict(entry, ok=True, nothing=False)


def ai_off(actor: str, verified: str) -> dict:
    """Turn hosted AI off (AI_HOSTED_OFF_STEPS): the allowance emptied and recorded. Off already:
    nothing written."""
    from modules.settings_schema import get_setting, write_settings

    if not (get_setting("ai_hosted", {}) or {}).get("reason"):
        return {"ok": True, "nothing": True, "recorded": True}
    out = write_settings({"ai_hosted": {}}, actor=actor)                            # write
    if not out["ok"]:
        raise Refused(out["error"])
    entry = _record({"kind": "ai_hosted_off", "card": "ai", "actor": actor,         # record
                     "actor_verified": verified, "fields": ["ai_hosted"]})
    return dict(entry, ok=True, nothing=False)


def netbox_writes_off(actor: str, verified: str) -> dict:
    """Turn NetBox's master switch off (WRITES_OFF_STEPS) and record who and when. No confirm:
    turning writes off takes nothing a person must keep. Off already: nothing written."""
    from modules.settings_schema import get_setting, write_settings

    if not get_setting("netbox_allow_writes", False):
        return {"ok": True, "nothing": True, "recorded": True}
    out = write_settings({"netbox_allow_writes": False}, actor=actor)               # write
    if not out["ok"]:
        raise Refused(out["error"])
    entry = _record({"kind": "netbox_writes_off", "card": "netbox", "actor": actor,  # record
                     "actor_verified": verified, "fields": ["netbox_allow_writes"]})
    return dict(entry, ok=True, nothing=False)


def netbox_writes_on(actor: str, verified: str, reason: str) -> dict:
    """Record that a confirm turned NetBox's master switch on (`netbox_ops.turn_writes_on`, the
    one writer), with which confirm it was: History had who turned it off and not who on."""
    return _record({"kind": "netbox_writes_on", "card": "netbox", "actor": actor,
                    "actor_verified": verified, "fields": ["netbox_allow_writes"],
                    "reason": reason})


# ── Access and identity (board F4, decision A, signed off 2026-10-10) ─────────────────────────
#
# Read-only by design (docs/SETTINGS.md): a session must never lower the gate it is using, and a
# wrong team domain or audience locks everyone out or lets everyone in, silently. The one control
# is Record this decision, ratify: it writes the value ALREADY in force, so it cannot change
# behaviour, and it is recorded in the installation's settings record (C625).

#: Record this decision's steps, named on the manual's page.
RATIFY_STEPS = ("check", "write", "record")
#: What each gated action is, in a person's words (identity.GATED_ACTIONS' order).
ACTION_WORDS = {
    "reveal": ("Reveal", "show a stored secret"),
    "approve": ("Approve", "approve a template or a queued change"),
    "confirm": ("Confirm", "confirm a previewed device change"),
    "publish_remote": ("Publish", "push the record to its remote"),
    "configure": ("Configure", "change Mercury's own settings, gates and records"),
    "break_glass": ("Break-glass", "the removed terminal's: no action uses it now (exporting "
                                   "the emergency access backup is Reveal, checking it Configure)"),
}
#: The Cloudflare Access card's keys and the service tokens card's.
ACCESS_CARD_KEYS = ("cf_access_team_domain", "cf_access_aud", "cf_access_trusted_peers",
                    "cf_access_jwks_ttl")
SERVICE_CARD_KEYS = ("service_allowed_operations", "cf_access_service_labels")
#: The agent card's (C3597): read only, as the gates are.
AGENT_CARD_KEYS = ("agent_identities", "agent_network")
#: The Requests card's (C2611): the two checks `request_origin` makes of every request, read
#: only, as the gates are (a session must never lower the check it came through).
REQUEST_CARD_KEYS = ("allowed_host_names", "require_same_origin_writes")


def _identity_keys() -> tuple:
    from modules.settings_scope import group_keys

    return group_keys("identity")


def _ratified() -> dict:
    """``{key: entry}``: the newest Record this decision of each key, from the record."""
    out = {}
    for row in reversed(changes(kinds=("ratify",))["rows"]):
        for key in row.get("fields") or []:
            out[key] = row
    return out


def _origin(key: str, origin: str, value, default, ratified: dict) -> dict:
    """A key's origin in a person's words: defaulted (nobody decided), recorded (in the file,
    equal to the default; by whom and when when the record holds it) or chosen (differs)."""
    if origin == "default":
        return {"state": "defaulted", "words": "defaulted, nobody decided"}
    if origin != "file":
        return {"state": "unknown", "words": "origin unknown: the settings file was not read"}
    if value != default:
        return {"state": "chosen", "words": "chosen: differs from the default"}
    row = ratified.get(key)
    if row:
        return {"state": "recorded",
                "words": f"recorded by {row.get('actor_label')}, {row.get('at_iso', '')[:10]}"}
    return {"state": "recorded", "words": "recorded in the file (who and when not recorded here)"}


def require_own_pages(actor: str, verified: str, person: bool, trial: str) -> dict:
    """Refuse changes from other pages (C2522): `require_same_origin_writes` turned on, the one
    request check a screen raises, and never lowers (a session must never lower the check it
    came through). *trial* is why the press itself would then be refused
    (`request_origin.trial`), "" when it would pass. A holder of the admin right; recorded.
    Raises `Refused`, nothing written."""
    from modules import identity
    from modules.config import settings_lock
    from modules.settings_schema import get_setting, write_settings

    why = identity.right_refusal("admin", actor=actor, actor_verified=verified, person=person)
    if why:
        raise Refused(why.removeprefix("Refused: "))
    if trial:
        raise Refused(f"this press would itself be refused once the check is on: {trial}")
    with settings_lock():
        if get_setting("require_same_origin_writes", False):
            raise Refused("changes from other pages are refused already")
        out = write_settings({"require_same_origin_writes": True}, actor=actor)
    if not out.get("ok"):
        raise Refused(str(out.get("error") or "the settings file could not be written"))
    return _record({"kind": "own_pages", "actor": actor, "actor_verified": verified,
                    "fields": ["require_same_origin_writes"], "to": True})


def access_view(ident) -> dict:
    """Board F4's Access and identity tab: the twelve gates paired per action, the Cloudflare
    Access values (shown to a verified person only), the service tokens, the checks every
    request meets (C2611: the host names it may be addressed to, and whether a write must come
    from Mercury's own pages, `request_origin`'s own reads), and the viewer."""
    from modules import agent_role, identity, request_origin
    from modules.settings_schema import DEFAULTS, get_setting, origin_of

    person = bool(getattr(ident, "verified", False)) and getattr(ident, "kind", "") == "person"
    p = identity.posture(reveal_config=person)
    ratified = _ratified()
    by_key = {g["key"]: g for g in p["gates"]}
    gates, off = [], 0
    for action in identity.GATED_ACTIONS:
        cells = []
        for prefix in ("require_identity_for", "require_person_for"):
            g = by_key[f"{prefix}_{action}"]
            off += 0 if g["value"] else 1
            cells.append(dict(g, origin_words=_origin(g["key"], g["origin"], g["value"],
                                                      g["default"], ratified)))
        name, means = ACTION_WORDS.get(action, (action, ""))
        gates.append({"action": action, "name": name, "means": means, "cells": cells,
                      "defaulted": [c["key"] for c in cells
                                    if c["origin_words"]["state"] == "defaulted"]})

    def card_origins(keys):
        return {k: _origin(k, origin_of(k), get_setting(k, DEFAULTS.get(k)), DEFAULTS.get(k),
                           ratified) for k in keys}

    ttl, ttl_problem = identity.jwks_ttl()
    labels = get_setting("cf_access_service_labels", {}) or {}
    return {
        "readable": p["settings_readable"], "read_failure": p["settings_read_failure"],
        "gates": gates, "off": off, "total": 2 * len(identity.GATED_ACTIONS),
        "access_configured": p["access_configured"], "access_set": p["access_values_set"],
        "access": p.get("access"), "person": person,
        "ttl": ttl, "ttl_problem": ttl_problem,
        "ttl_bounds": (identity.JWKS_TTL_MIN, identity.JWKS_TTL_MAX),
        "access_origins": card_origins(ACCESS_CARD_KEYS),
        "service_ops": p["service_allowed_operations"],
        "labels": [{"id": (f"{cid[:4]}…{cid[-2:]}" if len(cid) > 8 else "…"), "name": name}
                   for cid, name in sorted(labels.items(), key=lambda kv: kv[1])],
        "service_origins": card_origins(SERVICE_CARD_KEYS),
        # C3597: who acts as the agent and the one network it changes (modules/agent_role.py).
        "agent": {"count": len(agent_role.identities()), "network": agent_role.network(),
                  "may": len(agent_role.AGENT_MAY)},
        "agent_origins": card_origins(AGENT_CARD_KEYS),
        "requests": {"hosts": request_origin.allowed_hosts(),
                     "same_origin": request_origin.same_origin_required()},
        "request_origins": card_origins(REQUEST_CARD_KEYS),
        "you": {"actor": getattr(ident, "actor", ""), "kind": getattr(ident, "kind", ""),
                "verified": bool(getattr(ident, "verified", False)),
                "peer_trusted": bool(getattr(ident, "peer_trusted", False)),
                "may": [(ACTION_WORDS.get(a, (a,))[0], identity.may(ident, a)[0])
                        for a in identity.GATED_ACTIONS]},
    }


def ratify_keys(keys, actor: str, verified: str) -> dict:
    """Record this decision (RATIFY_STEPS) for *keys*: each must be one of the identity group's
    and defaulted; `settings_schema.ratify` writes the value already in force (never a change);
    the decision is appended to the installation's settings record (C625)."""
    from modules.settings_schema import origin_of, ratify

    allowed = set(_identity_keys())
    keys = [k for k in dict.fromkeys(keys or []) if k]
    stray = sorted(set(keys) - allowed)                                          # check
    if not keys or stray:
        raise Refused(("nothing was named to record" if not keys else
                       f"{', '.join(stray)} {'is' if len(stray) == 1 else 'are'} not an "
                       "access or identity setting"))
    todo = [k for k in keys if origin_of(k) != "file"]
    if not todo:
        return {"ok": True, "nothing": True, "recorded": True, "written": []}
    written = []
    for key in todo:                                                             # write
        out = ratify(key, actor=actor)
        if not out.get("ok"):
            raise Refused(f"{key}: {out.get('error')}"
                          + (f" ({', '.join(written)} were recorded)" if written else ""))
        written.append(key)
    entry = _record({"kind": "ratify", "card": "access", "actor": actor,         # record
                     "actor_verified": verified, "fields": written})
    return dict(entry, ok=True, nothing=False, written=written)


# ── Connections › Credentials: every credential's expiry or age (C1496) ─────────────────────

#: The credential-health reader's states, the one to act on first; each a group of the list.
CREDENTIAL_STATES = (
    ("expired", "Expired", "danger"),
    ("danger", "Expires within 7 days", "danger"),
    ("warning", "Expires within 30 days, or older than it is kept", "warn"),
    ("unknown", "Its expiry cannot be read", "warn"),
    ("ok", "Within its expiry and age", "ok"),
    ("listed", "Listed: no expiry within a year, or no record of when it was set", "muted"))
#: Each state to act on, counted in the list's lead sentence.
CREDENTIAL_LEAD = {"expired": "expired", "danger": "expiring within 7 days",
                   "warning": "expiring within 30 days or older than kept",
                   "unknown": "whose expiry cannot be read"}
#: The states a person acts on: their groups are drawn open, the rest folded.
CREDENTIAL_ACT = ("expired", "danger", "warning", "unknown")
#: The most rows one group draws; the rest are counted, never dropped silently (a fleet's
#: device logins are one row each).
CREDENTIAL_SHOWN = 50


def _credential_when(c: dict) -> str:
    """A credential's expiry or age in words, from the reader's own fields."""
    days = c.get("days")
    if c.get("expires_at"):
        if c.get("state") == "expired":
            return f"expired {c['expires_at'][:10]}"
        return f"expires {c['expires_at'][:10]}" + (f", in {days:g} days" if days is not None
                                                      else "")
    if c.get("set_at"):
        return f"set {c['set_at'][:10]}" + (f", {days:g} days ago" if days is not None else "")
    return c.get("why") or "no expiry and no record of when it was set"


def credentials_view(cached=None) -> dict:
    """Every credential the credential-health reader judges (C1496), for Connections: its
    stored value only, never a service or a value. ``{"state", "why", "at", "total", "lead",
    "groups": [{"state", "label", "tone", "count", "open", "rows", "more"}], "errors"}``, the
    groups in `CREDENTIAL_STATES`' order, each row ``{"id", "label", "state", "when",
    "renew_at", "put_at", "why"}``. *errors* are the sources the reader could not read: the
    list is then a subset, and says so. *state* is the stored value's: ``absent`` (never
    read, *why* says why) or ``unreadable`` is drawn as such, never as an empty list."""
    from modules import reader_job

    got = reader_job.read_cached("credential-health") if cached is None else cached
    doc = got.get("doc") or {}
    good = doc.get("last_good") or {}
    out = {"state": got.get("state") or "absent", "why": got.get("why") or "", "at": "",
           "total": 0, "lead": "", "groups": [], "errors": []}
    if out["state"] == "ok" and not good:
        out["state"] = "absent"
        out["why"] = ("the reader has never stored a value; its last attempt: "
                      + ((doc.get("last_attempt") or {}).get("error") or "none recorded"))
    if out["state"] != "ok":
        return out
    value = good.get("value") or {}
    creds = [c for c in value.get("credentials") or [] if isinstance(c, dict)]
    out.update(at=good.get("value_at") or "", total=len(creds),
               errors=[str(e) for e in value.get("errors") or []])
    for state, label, tone in CREDENTIAL_STATES:
        mine = [c for c in creds if c.get("state") == state]
        if not mine:
            continue
        # The nearest expiry, or the oldest, first: the one to renew next leads its group.
        mine.sort(key=lambda c: (c.get("days") is None,
                                 (c.get("days") or 0) if c.get("expires_at")
                                 else -(c.get("days") or 0), str(c.get("label"))))
        out["groups"].append({
            "state": state, "label": label, "tone": tone, "count": len(mine),
            "open": state in CREDENTIAL_ACT,
            "rows": [{"id": c.get("id", ""), "label": c.get("label") or c.get("id", "?"),
                      "state": state, "when": _credential_when(c),
                      "renew_at": c.get("renew_at") or "", "put_at": c.get("put_at") or "",
                      "why": c.get("why") or ""} for c in mine[:CREDENTIAL_SHOWN]],
            "more": max(0, len(mine) - CREDENTIAL_SHOWN)})
    act = [f"{g['count']} {CREDENTIAL_LEAD[g['state']]}" for g in out["groups"] if g["open"]]
    out["lead"] = ("To act on: " + ", ".join(act) + "." if act else
                   f"None to act on: all {len(creds)} are within their expiry and age, or "
                   "listed." if creds else "")
    return out
