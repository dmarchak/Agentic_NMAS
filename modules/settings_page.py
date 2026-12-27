"""The v2 Settings page per network (P.8 step 7; boards A to J, approved 2026-10-05).

What the page draws, from `list_settings` alone, so the screen and the resolver cannot
disagree:

- **the scope bar** (board H): Installation (every network), Default (the base for the
  networks that inherit) and one network, with a picker that leads with the networks that
  differ from Default: the standalone ones first, then those inheriting with values of their
  own, then the ones inheriting everything, one collapsed group;
- **a network's mode** (boards I and J): inherits from Default, or standalone, with who made
  it so and when (the list's settings record);
- **one card per group** (boards A and I): its state as a chip, its three-way choice
  (inherit, its own, not applicable) for a network, and every field's value with where it
  came from. A secret is "set" or "unset", never its value; a URL goes through the redactor;
- **Default's cards** (boards D and G): each names who takes its values, counting only the
  networks that chose to inherit, with own, not configured and not applicable apart.

Reads only: it writes nothing and creates no list (a page asked about a list nobody has is
refused by `routes/list_param`, before this runs).
"""

import json
import logging
import re

from modules.words import series

log = logging.getLogger(__name__)

#: The tabs a network's settings are split across, and the groups on each. Integrations are
#: the outside services; Network is the deploy tuning and the network's own addresses. Board
#: A's host-wide tabs (AI, Server, Security posture, Diagnostics) are Installation's (F).
INTEGRATIONS = ("grafana", "grafana_roles", "prometheus", "loki", "kea", "monitoring_profile",
                "s3_archive")
#: Self-healing (board H, artboard A; H9) is each network's own heal policy and who is told,
#: drawn by its own tab (`templates/v2/_heal.html`, `modules/heal_page.py`): no generic card.
TABS = (("integrations", "Integrations"), ("network", "Network"), ("heal", "Self-healing"))
#: Tabs drawn by their own template, holding no generic card.
OWN_TABS = ("heal",)

#: A chip's colour for each state (the page's tokens): a state to act on leads in colour.
STATE_KIND = {"own": "ok", "inherited": "info", "not_configured": "warn",
              "unset_everywhere": "warn", "not_applicable": "muted"}

#: The words a field label is built from: the key without its service's prefix.
_PREFIXES = ("grafana_", "prometheus_", "loki_", "kea_",
             "s3_", "syslog_", "nsot_")
_ACRONYMS = {"url": "URL", "tls": "TLS", "uid": "UID", "db": "DB", "ip": "IP", "vrfs": "VRFs",
             "ntp": "NTP", "snmp": "SNMP", "ztp": "ZTP", "dhcp4": "DHCPv4", "id": "ID",
             # C1051: every other abbreviation and proper name a key holds, as people write it
             # ("Reads answer cap KiB", "NetBox excluded VRFs", never "kib" or "Netbox").
             "dhcp6": "DHCPv6", "ai": "AI", "sdn": "SDN", "usd": "USD", "api": "API",
             "kib": "KiB", "promql": "PromQL", "prom": "Prometheus", "cpu": "CPU",
             "cf": "Cloudflare", "aud": "AUD", "jwks": "JWKS", "ttl": "TTL", "smtp": "SMTP",
             "tftp": "TFTP", "yang": "YANG", "vmids": "VM IDs", "wf": "Workflow",
             "netbox": "NetBox", "github": "GitHub", "netflow": "NetFlow",
             "proxmox": "Proxmox", "oxidized": "Oxidized", "jenkins": "Jenkins",
             "anthropic": "Anthropic", "netmiko": "Netmiko", "grafana": "Grafana",
             "loki": "Loki", "kea": "Kea", "prometheus": "Prometheus", "flask": "Flask"}


def field_label(key: str) -> str:
    """A setting's label from its key: ``grafana_fleet_dashboard_uid`` is "Fleet dashboard
    UID"; a group of one keeps its whole key's words."""
    words = key
    for p in _PREFIXES:
        if key.startswith(p) and len(key) > len(p):
            words = key[len(p):]
            break
    parts = [_ACRONYMS.get(w, w) for w in words.split("_")]
    text = " ".join(parts)
    return text[:1].upper() + text[1:]


def tab_groups(tab: str) -> tuple:
    from modules.settings_scope import network_groups

    groups = network_groups()
    if tab in OWN_TABS:
        return ()
    if tab == "network":
        return tuple(g for g in groups if g not in INTEGRATIONS)
    return tuple(g for g in INTEGRATIONS if g in groups)


def _fields(list_name: str, group: str, store: dict) -> list:
    from modules import list_settings as L
    from modules.secrets_store import SECRET_KEYS
    from modules.settings_scope import group_keys

    out = []
    for k in group_keys(group):
        value, origin = L.resolve(list_name, k, store)
        out.append({"key": k, "label": field_label(k), "value": L.shown(k, value),
                    "origin": origin, "secret": k in SECRET_KEYS})
    return out


def card(list_name: str, group: str, store: dict = None, default_keys=None) -> dict:
    """One group's card for the network *list_name* (never Default: see `default_card`)."""
    from modules import list_settings as L

    store = L.load(list_name) if store is None else store
    st = L.group_state(list_name, group, store, default_keys)
    decl = {}
    if st["state"] == "not_applicable":
        keys = [group] + [k for k in store["not_applicable"] if k != group]
        decl = next((store["not_applicable"][k] for k in keys if k in store["not_applicable"]),
                    {})
    # The card's choices are drawn from its `choice` (the UX fork's step 11c: the other two as
    # links at its foot, its own as Override where the group inherits).
    return _chip(dict(st, kind=STATE_KIND[st["state"]], fields=_fields(list_name, group, store),
                      declaration=decl))


#: A group set nowhere that runs on its built-in values (`runs_on_builtin`), as its chip says
#: (C4264): working as designed, so never the warn kind a group with nothing to run on keeps.
BUILTIN_WORDS = "built-in values"


def _chip(c: dict) -> dict:
    """*c* with its chip's words and kind for a group set nowhere that runs on its built-in
    values; any other card as it is. Its state is unchanged: the switch and the body read it."""
    if c["state"] in ("not_configured", "unset_everywhere") and runs_on_builtin(c["group"]):
        return dict(c, words=BUILTIN_WORDS, kind="muted", builtin=True)
    return dict(c, builtin=False)


def default_card(group: str, who: dict = None) -> dict:
    """One group's card on Default's view: its values (Default's own layer) and who takes
    them (board G), counting only the networks that chose to inherit."""
    from modules import integration_groups as IG
    from modules import list_settings as L
    from modules.settings_schema import stored_keys
    from modules.settings_scope import group_keys, group_label

    who = IG.who(group) if who is None else who
    fields = _fields(L.DEFAULT_LIST, group, None)
    stored = stored_keys()
    set_any = any(k in stored for k in group_keys(group))
    return _chip({"group": group, "label": group_label(group), "state": "own" if set_any else
                  "unset_everywhere", "words": L.SET_HERE if set_any else "unset",
                  "kind": "ok" if set_any else "warn", "fields": fields, "who": who,
                  "inherited_by": len(who["inherit"])})


def _network_summary(name: str, store: dict, groups: tuple, default_keys) -> dict:
    """One row of the picker: the network, its mode, and what of it differs from Default."""
    from modules import list_settings as L

    parts = {"own": [], "not_configured": [], "not_applicable": [], "inherit": []}
    for g in groups:
        st = L.group_state(name, g, store, default_keys)
        if st["state"] == "own":
            parts["own"].append(st["label"])
        elif st["state"] == "not_configured":
            parts["not_configured"].append(st["label"])
        elif st["state"] == "not_applicable":
            parts["not_applicable"].append(st["label"])
        elif store["mode"] == L.STANDALONE:
            parts["inherit"].append(st["label"])         # a standalone group that chose to
    differs = any(parts[k] for k in ("own", "not_configured", "not_applicable"))
    return {"name": name, "mode": store["mode"], "parts": parts,
            "bucket": ("standalone" if store["mode"] == L.STANDALONE else
                       "differs" if differs else "inherits")}


def scope_bar(current: str) -> dict:
    """Board H: the three scopes and the picker. A list whose store cannot be read is its
    own row, never counted as inheriting."""
    from modules import integration_groups as IG
    from modules import list_settings as L
    from modules.settings_schema import stored_keys
    from modules.settings_scope import network_groups

    default_keys = stored_keys()
    groups = network_groups()
    rows, unreadable = [], []
    for name in IG.network_names():
        if L.is_default(name):
            continue
        try:
            store = L.load(name)
        except L.ListSettingsUnreadable:
            unreadable.append(name)
            continue
        rows.append(_network_summary(name, store, groups, default_keys))
    buckets = {b: [r for r in rows if r["bucket"] == b]
               for b in ("standalone", "differs", "inherits")}
    total = len(rows) + len(unreadable) + 1
    return {"current": current, "is_default": L.is_default(current), "networks": total,
            "inheriting": len(buckets["differs"]) + len(buckets["inherits"]),
            "standalone": buckets["standalone"], "differs": buckets["differs"],
            # A network that inherits everything is drawn by its name alone: its mode and
            # parts say only that it inherits, so they are not carried.
            "inherits": [{"name": r["name"]} for r in buckets["inherits"]],
            "unreadable": unreadable,
            "others": total - 1}


def mode_since(list_name: str) -> dict:
    """Who made the network's current mode, and when, from its settings record: the newest
    mode switch. ``{}`` when it has never been switched (every network starts inheriting)."""
    from modules import list_settings as L

    got = L.changes(list_name)
    if got["state"] != "ok":
        return {"state": got["state"], "error": got.get("error", "")}
    for r in got["rows"]:
        if r.get("kind") == "mode":
            return {"state": "ok", "at": r.get("at"), "by": r.get("actor_label") or
                    r.get("actor"), "to": r.get("to")}
    return {}


#: The settings drawn as a table (C1052, the operator, W2: "a table" for Verify settle
#: windows' raw JSON): a check per row, its timings per column, each cell whole seconds. The
#: form sends each cell as ``<key>.<row>.<column>``; `form_value` makes them the one value the
#: other fields send, so the card's drawn value, its R17 comparison and its validation are
#: the same. An empty cell is not set: verify reads the built-in drawn in it
#: (`convergence.window_for`).
TABLE_KEYS = ("verify_settle_windows",)
TABLE_COLUMNS = (("initial_wait", "First wait (s)"), ("timeout", "Wait at most (s)"),
                 ("interval", "Read every (s)"))
TABLE_ROW_WORDS = {"ospf": "OSPF", "rip": "RIP", "bgp": "BGP", "eigrp": "EIGRP",
                   "isis": "IS-IS", "interfaces": "Interfaces", "routes": "Routes",
                   "unexpected": "An untouched interface down"}
_TABLE_ROW = re.compile(r"[a-z0-9_]{1,40}")
_WHOLE = re.compile(r"[0-9]{1,9}")


def _table_builtins() -> dict:
    """Each check verify knows and its built-in timings: the consumer's own table, its
    fallback for an unnamed check left out (no check is called "default")."""
    from modules.nsot.convergence import DEFAULT_WINDOWS

    return {k: v for k, v in DEFAULT_WINDOWS.items() if k != "default"}


def table_rows(key: str, value) -> list:
    """The table *value* draws: every check verify knows, then any other the value holds,
    each ``{"row", "words", "cells": [{"name", "col", "words", "value", "builtin"}]}``. A cell
    the value does not set is drawn empty over its built-in. *value* is the setting, or its
    JSON as the form drew or a person typed it; a value that is not a table draws empty."""
    if isinstance(value, str):
        try:
            value = json.loads(value) if value.strip() else {}
        except ValueError:
            value = {}
    value = value if isinstance(value, dict) else {}
    built = _table_builtins()
    names = list(built) + sorted(k for k in value if k not in built)
    out = []
    for r in names:
        have = value.get(r) if isinstance(value.get(r), dict) else {}
        out.append({"row": r, "words": TABLE_ROW_WORDS.get(r, r), "cells": [
            {"name": f"{key}.{r}.{c}", "col": c, "words": words,
             "value": "" if have.get(c) is None else str(have[c]),
             "builtin": (built.get(r) or {}).get(c, "")} for c, words in TABLE_COLUMNS]})
    return out


def form_value(form, key: str):
    """What the form sent for *key*: its field, or a table's cells as the one JSON value the
    field would have sent (C1052), keys sorted as the card draws a value, an empty cell left
    out and a cell that is not a whole number kept as typed, so the schema refuses it naming
    the setting. None when the form sent neither."""
    if key not in TABLE_KEYS:
        return form.get(key)
    prefix, cols = key + ".", {c for c, _w in TABLE_COLUMNS}
    out, sent = {}, False
    for name in form:
        if not name.startswith(prefix):
            continue
        row, _dot, col = name[len(prefix):].partition(".")
        if not _TABLE_ROW.fullmatch(row) or col not in cols:
            continue
        sent = True
        raw = (form.get(name) or "").strip()
        if raw:
            out.setdefault(row, {})[col] = int(raw) if _WHOLE.fullmatch(raw) else raw
    return json.dumps(out, sort_keys=True) if sent else None


def form_fields(list_name: str, group: str) -> list:
    """The inputs of a group's "its own" card (boards B and I): each key, its kind, and the
    value it starts from: today's (the network's own, or Default's it inherits, so a person
    starts from what works). A secret never starts from anything: it is entered, and an empty
    one keeps what is stored. A value the redactor would change (a URL carrying a credential)
    starts empty and says why: a masked value saved back would replace the real one."""
    from modules import list_settings as L
    from modules.secrets_store import SECRET_KEYS
    from modules.settings_schema import DEFAULTS
    from modules.settings_scope import group_keys

    out = []
    for k in group_keys(group):
        value, origin = L.resolve(list_name, k)
        d = DEFAULTS.get(k)
        kind = ("secret" if k in SECRET_KEYS else "switch" if isinstance(d, bool) else
                "number" if isinstance(d, int) else "table" if k in TABLE_KEYS else
                "json" if isinstance(d, (list, dict)) else "text")
        start, note = "", ""
        if kind == "secret":
            if L.is_default(list_name):
                # Default's secrets live in the secrets store, never in its settings file.
                from modules.secrets_store import is_set
                note = "set: leave empty to keep it" if is_set(k) else "unset: enter one"
                origin = L.SET_HERE if is_set(k) else L.UNSET_EVERYWHERE
            else:
                note = ("set: leave empty to keep it" if value and origin == L.SET_HERE else
                        f"enter {list_name}'s own: Default's is never copied")
        elif kind == "switch":
            start = "on" if value else "off"
        elif kind == "number":
            start = "" if value in (None, "") else str(value)
        elif value not in (None, "", [], {}):
            raw = json.dumps(value, sort_keys=True) if kind in ("json", "table") else str(value)
            if L.shown(k, value) != raw:
                note = "it holds a credential, so it is not shown: enter it again"
            else:
                start = raw
        out.append({"key": k, "label": field_label(k), "kind": kind, "value": start,
                    "note": note, "origin": origin})
    return out


def tab_of(group: str) -> str:
    return "integrations" if group in INTEGRATIONS else "network"


def is_group(group: str) -> bool:
    from modules.settings_scope import network_groups

    return group in network_groups()


def integration_for(group: str):
    """The integration a group configures, for its Test: the client whose URL key is the
    group's (`settings_scope.URL_KEYS`), or the client named as the group that speaks to no
    URL (the monitoring profile's connectors: its Test reads the exporter's auth module, asks
    Telegraf's listener and each NTP server, and says one-way syslog and traps cannot be
    tested; today's Integrations card had it until it left at 7.8, 2026-10-15). None for a
    group with neither (the deploy tuning)."""
    from modules.integrations import REGISTRY
    from modules.settings_scope import URL_KEYS

    url_key = URL_KEYS.get(group)
    by_url = next((cls for cls in REGISTRY.values() if url_key and cls.url_key == url_key),
                  None)
    if by_url is not None:
        return by_url
    named = REGISTRY.get(group)
    return named if named is not None and not named.url_key else None


def _editing(list_name: str, group: str, c: dict, reads: dict = None) -> dict:
    """Boards A and D (approved 2026-10-05): a card set here, Default's included, takes its
    fields in place, with Save and Test. ``editable``, ``inputs`` (`form_fields`) and
    ``testable`` added to the card *c*, and who last changed each of its settings (C3768;
    *reads*: the page's records, each read once)."""
    from modules import list_settings as L
    from modules import settings_changed

    editable = L.is_default(list_name) or c.get("state") == "own"
    c["editable"] = editable
    c["inputs"] = form_fields(list_name, group) if editable else []
    c["loaded"] = drawn(c["inputs"])
    # C1049: where each drawn value came from, so a refusal says an unset field as unset.
    c["drawn_origins"] = {f["key"]: f["origin"] for f in c["inputs"] if f["kind"] != "secret"}
    c["testable"] = editable and integration_for(group) is not None
    c["changed"] = settings_changed.network(list_name, group, c["fields"], reads)
    return c


def drawn(inputs: list) -> dict:
    """What a card's form drew, ``{key: value as drawn}``, a secret never (CONCURRENCY_AUDIT
    R17): the card sends it back as ``loaded``, so its Save writes only what the person changed
    and refuses a change to a field another person moved since, naming both values."""
    return {f["key"]: f["value"] for f in inputs if f["kind"] != "secret"}


def one_card(list_name: str, group: str) -> dict:
    """One group's card alone (a card drawn again after Cancel, a switch, a Save or a Test)."""
    from modules import list_settings as L

    c = default_card(group) if L.is_default(list_name) else card(list_name, group)
    c = _editing(list_name, group, c)
    if group in tab_groups("integrations"):
        # Drawn again as its page drew it: an Integrations card keeps its answer and its fold.
        c["health"] = health(list_name, c, held_health())
    return c


def network_view(list_name: str, tab: str = "integrations") -> dict:
    """Everything a network's Settings page draws for *tab*. An unreadable store is said, and
    nothing of the network is drawn as if it were known."""
    from modules import list_settings as L
    from modules.settings_schema import stored_keys

    tab = tab if tab in dict(TABS) else "integrations"
    out = {"network": list_name, "tab": tab, "tabs": TABS,
           "is_default": L.is_default(list_name), "cards": [], "error": ""}
    reads = {}
    try:
        if out["is_default"]:
            out["cards"] = [_editing(list_name, g, default_card(g), reads)
                            for g in tab_groups(tab)]
            return _with_health(out)
        store = L.load(list_name)
    except L.ListSettingsUnreadable as exc:
        out["error"] = str(exc)
        return out
    default_keys = stored_keys()
    out.update(mode=store["mode"], mode_words=L.MODE_WORDS[store["mode"]],
               since=mode_since(list_name),
               cards=[_editing(list_name, g, card(list_name, g, store, default_keys), reads)
                      for g in tab_groups(tab)])
    out["summary"] = _network_summary(list_name, store, tab_groups("integrations"),
                                      default_keys)["parts"]
    return _with_health(out)


def _with_health(view: dict) -> dict:
    """*view* with each Integrations card's answer to "does it work?" (`health`), from the
    integrations reader's one stored value: no card asks a service while the page draws."""
    if view["tab"] == "integrations" and view["cards"]:
        held = held_health()
        view["cards"] = [dict(c, health=health(view["network"], c, held))
                         for c in view["cards"]]
    return view


#: Each Integrations card's answer, its words, its chip's kind and its one button's words
#: (the UX fork's step 11b, board settings-integrations): a service Mercury asks is Connected
#: or Failing; a group that only configures (Grafana dashboards) is Set; either is Not set up
#: with nothing to run on.
HEALTH = {"connected": ("Connected", "ok", "Change"),
          "failing": ("Failing", "danger", "Fix"),
          "not_set_up": ("Not set up", "warn", "Set up"),
          "set": ("Set", "ok", "Change"),
          "builtin": (BUILTIN_WORDS[:1].upper() + BUILTIN_WORDS[1:], "muted", "Change"),
          "not_applicable": ("Not applicable", "muted", "Change"),
          "not_read": ("Not checked yet", "muted", "Change")}


def held_health() -> dict:
    """The integrations reader's last good value for the cards: ``{"value", "at", "why"}``,
    *value* None (and *why* said) when none is stored or it cannot be read."""
    from modules import reader_job
    from modules.readers import integration_health

    got = reader_job.read_cached(integration_health.READER.name)
    good = (got.get("doc") or {}).get("last_good") or {}
    if got["state"] != "ok" or not good:
        return {"value": None, "at": None,
                "why": got.get("why") or "Mercury has not checked it yet"}
    return {"value": good.get("value") or {}, "at": good.get("value_at"), "why": ""}


def health(list_name: str, c: dict, held: dict) -> dict:
    """Whether the integration *c* configures works for *list_name*: ``{"state", "words",
    "kind", "button", "why", "at"}``. Read from *held* (`held_health`), the reader's probe of
    the configuration this network uses (`integration_groups.group_id`: Default's, or its
    own), with the values it reads now (`integration_groups.fingerprint`); a configuration
    set or changed since the last probe is Not checked yet, never a guess."""
    from modules import integration_groups as IG

    def out(state, why="", at=None):
        words, kind, button = HEALTH[state]
        return {"state": state, "words": words, "kind": kind, "button": button, "why": why,
                "at": at}

    group = c["group"]
    if c["state"] == "not_applicable":
        return out("not_applicable")
    cls = integration_for(group)
    name = cls.name if cls is not None else None
    if name is None:
        if c["state"] in ("own", "inherited"):
            return out("set")
        return out("builtin" if c.get("builtin") else "not_set_up")
    if not IG.configured(group, list_name):
        return out("not_set_up")
    value = held["value"]
    if value is None:
        return out("not_read", held["why"])
    gid = IG.group_id(group, list_name)
    if gid == IG.DEFAULT_GROUP:
        item = next((i for i in value.get("integrations") or [] if i.get("name") == name), None)
    else:
        item = ((value.get("configs") or {}).get(name) or {}).get(gid)
    if item is None:
        return out("not_read", value.get("configs_error") or
                   "it was set after Mercury's last check; Mercury checks every minute")
    if item.get("values") != IG.fingerprint(group, list_name):
        # The check was of other values (changed since, or not recorded): never shown as
        # these values' answer.
        return out("not_read", "its values changed after Mercury's last check; Mercury "
                               "checks every minute")
    if item["state"] == "up":
        return out("connected", at=held["at"])
    if item["state"] == "not_configured":
        return out("not_set_up")
    return out("failing", item.get("message") or (
        "it refuses its credential" if item["state"] == "refused" else "it does not answer"),
        at=held["at"])



def _groups(n: int) -> str:
    return f"{n} group{'' if n == 1 else 's'}"


def runs_on_builtin(group: str) -> bool:
    """True when every key of *group* has a built-in value (the schema's default, never empty):
    set nowhere, it still works on those values (a deploy's workers, a retention), unlike a
    group with nothing to run on (an integration's address or token)."""
    from modules.settings_schema import DEFAULTS
    from modules.settings_scope import group_keys

    return all(DEFAULTS.get(k) not in (None, "") for k in group_keys(group))



def sentence(view: dict) -> dict:
    """The page's one sentence (the operator's GUI pick, 2026-11-25: C, "Document"), from the
    same cards the page draws under it, so the two cannot disagree: ``{"lead", "rest"}``. The
    lead is the state to act on, a group with nothing to run on, set neither here nor in
    Default; the rest is where every other group's values come from, a group set nowhere
    whose every key has a built-in value counted as running on those (`runs_on_builtin`),
    never as missing. Empty for a page with no cards (the Self-healing tab, an unreadable
    store), which draws no sentence."""
    cards = view.get("cards") or []
    if view.get("error") or not cards:
        return {}
    by = {}
    for c in cards:
        state = c["state"]
        if state in ("not_configured", "unset_everywhere"):
            state = "builtin" if runs_on_builtin(c["group"]) else "nothing"
        by.setdefault(state, []).append(c["label"])
    gaps = by.get("nothing", [])
    nb = len(by.get("builtin", []))
    builtin = (f"{_groups(nb)} " + ("runs on its built-in value" if nb == 1 else
                                    "run on their built-in values")) if nb else ""
    if view.get("is_default"):
        lead = f"{_groups(len(gaps))} unset: {series(gaps, 3)}." if gaps else ""
        parts = []
        if by.get("own"):
            parts.append(f"{_groups(len(by['own']))} {'is' if len(by['own']) == 1 else 'are'} "
                         "set here, read by every network that inherits")
        if builtin:
            parts.append(builtin)
        rest = (series(parts) + ".") if parts else ""
        rest = rest[:1].upper() + rest[1:]
        return {"lead": lead, "rest": rest} if lead else {"lead": rest, "rest": ""}
    lead = (f"{_groups(len(gaps))} {'is' if len(gaps) == 1 else 'are'} set nowhere, here or "
            f"in Default: {series(gaps, 3)}." if gaps else "")
    parts = []
    if by.get("own"):
        parts.append(f"sets {_groups(len(by['own']))} itself ({series(by['own'], 3)})")
    if by.get("inherited"):
        parts.append(f"takes {_groups(len(by['inherited']))} from Default")
    if by.get("not_applicable"):
        parts.append(f"declares {_groups(len(by['not_applicable']))} not applicable "
                     f"({series(by['not_applicable'], 3)})")
    rest = (f"{view['network']} " + series(parts) + ".") if parts else ""
    if builtin:
        rest = (rest + " " if rest else "") + builtin[:1].upper() + builtin[1:] + "."
    return {"lead": lead, "rest": rest} if lead else {"lead": rest, "rest": ""}


#: The sections a network's tab draws beside its groups' cards, each by the id its own
#: template gives it, in the page's order (templates/v2/settings.html).
EXTRA_SECTIONS = {
    "integrations": (("sdn", "sdn-card", "SDN controllers"),),
    "network": (("source", "network-source", "Inventory source"),
                ("crepo", "code-repo-card", "Code repository"),
                ("aic", "ai-classes", "What AI may send"),
                ("delete", "network-delete", "Delete the network")),
}


def outline(view: dict, shown: dict = None) -> list:
    """The page's outline, beside its sections on a wide window: each section the tab draws,
    in order, its title and its state's words, a link to it. *shown*: which of the tab's own
    sections (EXTRA_SECTIONS) the page draws this time, by key."""
    shown = shown or {}
    out = [{"key": f"card-{c['group']}", "title": c["label"], "state": c.get("words", "")}
           for c in view.get("cards") or []]
    for key, anchor, title in EXTRA_SECTIONS.get(view.get("tab"), ()):
        if shown.get(key):
            out.append({"key": anchor, "title": title, "state": ""})
    return out
