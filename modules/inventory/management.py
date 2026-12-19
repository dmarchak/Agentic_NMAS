"""What Mercury may change on a device it reads from NetBox (the SDN design, revision 4,
section 9a; C2606 and C2608).

Two facts, both NetBox's, decide it:

- **observe-only** (C2606, change D): NetBox's rendered ``config_context`` key
  ``mercury.management``, ``observe`` or ``manage``, default ``manage``. The RENDERED context
  is read (every context NetBox assigns by region, site, role, platform, tag and the rest,
  merged by weight, the device's own local config context data merged last, where it wins),
  never ``local_context_data`` alone. An observe device is read, captured and drift-REPORTED,
  and offered no deploy, restore, feature apply or heal: every device-changing operation
  refuses it, naming the key and where NetBox set it. A value that is neither word is read as
  ``observe`` (refusing by resemblance is safe; allowing by it is not), and said.
- **the host kind** (C2608, decision 5): a device whose role's ``mercury_kind`` is ``host`` is
  a Linux host Mercury manages services on (a controller), not a network device: excluded from
  goldens, deploys, config drift, heal, features, the fabric view's switch rows and interface
  monitoring. Its one declared write is controller management's deploy channel (the design's
  H, P6): its own hold (`HOST_DEPLOY`), the files staged over the session's guarded SFTP and
  the one command `sudo -n /usr/local/sbin/mercury-ryu-apply` (`modules/apps/transport.py`);
  any other write on a host's session is refused, naming P6.

The inventory stamps the first on each device it loads (`netbox_source.adapt_devices`:
``_management`` and ``_management_from``); the kind is the device's ``role``. Every check
here reads the device dict or the loaded inventory: no NetBox call, no per-device work per
request beyond a dict lookup.
"""

import logging

log = logging.getLogger(__name__)

#: The config context key, as a path into the rendered context.
KEY = ("mercury", "management")
KEY_WORDS = "mercury.management"
OBSERVE, MANAGE = "observe", "manage"
MODES = (OBSERVE, MANAGE)
#: The kind of a Linux host Mercury manages services on (`role_kind.KINDS`).
HOST = "host"
#: Where the mark came from, in words a person checks in NetBox.
FROM_LOCAL = "the device's local config context"
FROM_ASSIGNED = ("a config context NetBox assigns to it (by region, site, role, platform, tag "
                 "or the like)")
FROM_DEFAULT = "not set in NetBox: manage is the default"
FROM_UNRENDERED = ("not read: NetBox's answer carried no rendered config context, so manage, "
                   "the default")

#: The operations an observe-only device may still be held for: reads and Mercury's own
#: records (a capture commits a golden in git, never on the device). An allowlist: an
#: operation not named here is refused, so a new device-changing operation is refused until it
#: is judged and named.
#: - **No `reload`** (the operator, 2026-11-06; C2626): observe means Mercury changes nothing on
#:   the device, its running state included, and a router's reload takes down the lab's
#:   internet, DHCP and NTP. To reload one through Mercury, a person sets it to manage first,
#:   on NetBox's record.
#: - **No `onboard` or `onboard (create)`** (C2625): no flow onboards a device that is already
#:   in NetBox's inventory, which an observe device is; an onboarding that targets an observe
#:   device's address under another name is refused by `observe_at`.
MAY_HOLD = frozenset({
    "read", "capture", "rekey", "retire", "abandon",
    "start intent from saved config", "revert intent", "decline a profile section", "undo a decline",
    # Keep device (`nsot/keep.py`): intent from the device's own capture, in git, as Seed's.
    "keep device",
})

#: A host has no golden and no intent (it is not a network device), so of those only the
#: reads and Mercury's own lifecycle records remain. A host's session refuses `reload` as a
#: discovery driver's write (modules/discovery.py).
#: The deploy channel's own hold (`HOST_DEPLOY`, P6) is a host's too: its one held write.
#: The operation the deploy channel holds a host for (`modules/apps/channel.held_write`).
HOST_DEPLOY = "controller app deploy"
HOST_MAY_HOLD = frozenset({"read", "rekey", "retire", "onboard", "onboard (create)", "abandon",
                           "reload", HOST_DEPLOY})
#: Where a person sets the mark in Mercury (C2617).
SET_AT = "its page's NetBox tab, Set management…"
#: The refusal's last words for a reload of an observe device (C2626).
RELOAD_WORDS = (" A reload restarts it, which observe forbids as it forbids a change: to reload "
                "it through Mercury, set it to manage first in NetBox, on its record "
                f"({SET_AT}).")

#: What a host is excluded from, in the order the design names them (section 9a).
HOST_EXCLUDED = ("goldens", "deploys", "config drift", "heal", "features",
                 "the fabric view's switch rows", "interface monitoring")
#: Controller management's deploy channel: the host's one held write, P6's (C2673).
HOST_HELD_WRITE = ("controller management's deploy channel (an app's files and the "
                   "controller's restart, the SDN design's H)")
#: A host session's write other than the deploy channel's one command ({shown}, {command}).
HOST_WRITE_REFUSAL = ("REFUSED: {shown} is not a host's one held write, controller "
                      "management's deploy channel (P6, the SDN design's H), whose one command "
                      "is exactly {command}, no argument and nothing else on the line. Nothing "
                      "was sent.")


def _get(ctx, path):
    for part in path:
        if not isinstance(ctx, dict) or part not in ctx:
            return None
        ctx = ctx[part]
    return ctx


def mark(raw: dict) -> dict:
    """``{"mode", "from", "problem"}`` for one raw NetBox device record: the mode from its
    RENDERED ``config_context``, and where NetBox set it (its local config context data when
    that holds the same value, else a context NetBox assigns; never read from the local data
    alone). *problem* is "" or why the value was read as observe."""
    raw = raw if isinstance(raw, dict) else {}
    if not isinstance(raw.get("config_context"), dict):
        return {"mode": MANAGE, "from": FROM_UNRENDERED, "problem": ""}
    value = _get(raw["config_context"], KEY)
    if value is None:
        return {"mode": MANAGE, "from": FROM_DEFAULT, "problem": ""}
    local = _get(raw.get("local_context_data") or {}, KEY)
    where = FROM_LOCAL if local is not None and local == value else FROM_ASSIGNED
    word = str(value).strip().lower() if isinstance(value, str) else ""
    if word in MODES:
        return {"mode": word, "from": where, "problem": ""}
    return {"mode": OBSERVE, "from": where,
            "problem": (f"{KEY_WORDS} is {value!r}, which is neither observe nor manage, so it "
                        "is read as observe")}


def is_host(dev: dict) -> bool:
    """Is *dev* a host (its role's ``mercury_kind`` is ``host``)?"""
    return str((dev or {}).get("role") or "").strip().lower() == HOST


def is_observe(dev: dict) -> bool:
    """Is *dev* observe-only (its inventory row's mark, from NetBox's rendered context)?"""
    return (dev or {}).get("_management") == OBSERVE


def excluded_from_config(dev: dict) -> bool:
    """Is *dev* kept out of goldens, deploys, config drift, heal and features (a host), or
    out of every change (an observe device)? Reads are still its."""
    return is_host(dev) or is_observe(dev)


def state_words(dev: dict) -> str:
    """The device's management state as its page names it: ``observe (<where>)``, ``host``,
    or "" for a device Mercury manages."""
    if is_host(dev):
        return "host: a Linux host Mercury reads and manages services on, not a network device"
    if is_observe(dev):
        return f"observe ({dev.get('_management_from') or FROM_ASSIGNED})"
    return ""


def refusal(dev: dict, what: str = "a device-changing operation") -> str:
    """"" when *what* may change *dev*, else the refusal naming the comparison: the key and
    where NetBox set it (observe), or the kind (host)."""
    dev = dev or {}
    name = dev.get("hostname") or dev.get("ip") or "the device"
    if is_host(dev):
        return (f"REFUSED: {what} on {name}: its role's mercury_kind is host, a Linux host "
                f"Mercury manages services on, not a network device, so it is kept out of "
                f"{', '.join(HOST_EXCLUDED)}. Its one write is {HOST_HELD_WRITE}, P6's, held "
                f"as {HOST_DEPLOY!r}. Nothing was sent.")
    if is_observe(dev):
        where = dev.get("_management_from") or FROM_ASSIGNED
        problem = dev.get("_management_problem") or ""
        return (f"REFUSED: {what} on {name}: NetBox's config context sets {KEY_WORDS} to "
                f"observe ({where}{'; ' + problem if problem else ''}), so Mercury reads, "
                "captures and reports drift on it and changes nothing. Set it to manage in "
                f"NetBox ({SET_AT}) to allow changes. Nothing was sent.")
    return ""


def row_of(list_name: str, hostname: str) -> dict:
    """*hostname*'s row in *list_name*'s loaded inventory, or {} (absent, or a local list,
    whose rows carry no NetBox mark). No NetBox call: the inventory's cache."""
    if not list_name or not hostname:
        return {}
    try:
        from modules import inventory
        return inventory.cached_row(list_name, hostname) or {}
    except Exception as exc:                         # noqa: BLE001 - said, and judged absent
        log.warning("management: %s's row in %s could not be read: %s", hostname, list_name,
                    exc)
        return {}


def refusal_for(list_name: str, hostname: str, what: str = "a device-changing operation",
                dev: dict = None) -> str:
    """`refusal` for *hostname*, judged by *dev* when it carries the inventory's mark, else by
    its row in *list_name*'s loaded inventory."""
    if dev and ("_management" in dev or is_host(dev)):
        return refusal(dev, what)
    row = row_of(list_name, hostname)
    return refusal(row, what) if row else ""


def hold_refusal(list_name: str, hostname: str, operation: str) -> str:
    """Why *operation* may not hold *hostname* (`device_ops.acquire`): "" for an operation on
    `MAY_HOLD` (`HOST_MAY_HOLD` for a host), or for a device Mercury manages.

    Each device is judged by its own list (C2625: an operation on the host list was allowed
    before the device was read, so `onboard` and `reload` held an observe device too)."""
    dev = row_of(list_name, hostname)
    if not dev:
        return ""
    if operation in (HOST_MAY_HOLD if is_host(dev) else MAY_HOLD):
        return ""
    words = refusal(dev, what=operation or "an operation")
    if words and operation == "reload" and is_observe(dev):
        words = words.removesuffix(" Nothing was sent.") + RELOAD_WORDS + " Nothing was sent."
    return words


#: Where a NetBox device's management address is read from, in order (docs/NETBOX_PLANNING.md
#: 6.2 and its decision 1; C2564): a dedicated port's OOB IP first, else the primary IP of
#: either family. One reader (`address_of`), never a second.
ADDRESS_FIELDS = (("oob_ip", "its OOB IP"), ("primary_ip4", "its primary IPv4"),
                  ("primary_ip6", "its primary IPv6"))
#: What a device with none of them is skipped for.
NO_ADDRESS_FIELD = "management_ip"
NO_ADDRESS_WORDS = "no OOB IP and no primary IP (IPv4 or IPv6) set in NetBox"


def addr(value) -> str:
    """The address of a NetBox ``address`` (``192.0.2.5/24``, ``2001:db8::5/64``, or a dict
    holding one) or a bare one, normalised, or ``""`` when it is none."""
    import ipaddress
    text = str((value or {}).get("address") if isinstance(value, dict) else value or "")
    try:
        return str(ipaddress.ip_interface(text.strip()).ip) if text.strip() else ""
    except ValueError:
        return ""


def address_of(raw: dict) -> dict:
    """A NetBox device record's management address (C2564; the one reader of
    docs/NETBOX_PLANNING.md 6.2): ``{"address", "field", "words"}``, its OOB IP when set, else
    its primary IPv4, else its primary IPv6; ``address`` ``""`` (and ``field``
    `NO_ADDRESS_FIELD`) when it has none."""
    for field, words in ADDRESS_FIELDS:
        found = addr((raw or {}).get(field))
        if found:
            return {"address": found, "field": field, "words": words}
    return {"address": "", "field": NO_ADDRESS_FIELD, "words": NO_ADDRESS_WORDS}


def interface_reason(device: dict, iface: dict) -> str:
    """Why *iface* is *device*'s management interface, or ``""``: NetBox marks it
    ``mgmt_only``, or it holds the device's primary IP (IPv4 or IPv6), or its OOB IP
    (``oob_ip``, NetBox 4). Lifted from `openflow_values.management_reason` (its behaviour
    unchanged; docs/NETBOX_PLANNING.md 6.5), the one owner of which interface is
    management."""
    held = {addr(a) for a in iface.get("ip_addresses") or []} - {""}
    if iface.get("mgmt_only"):
        return "mgmt_only"
    for key, words in (("primary_ip4", "primary IP"), ("primary_ip6", "primary IP"),
                       ("oob_ip", "OOB IP")):
        if addr(device.get(key)) and addr(device.get(key)) in held:
            return words
    return ""


def _addresses(dev: dict) -> list:
    """*dev*'s management addresses (the one it is reached on, primary IPv4 and IPv6,
    out-of-band), normalised."""
    import ipaddress
    out = []
    for raw in ((dev or {}).get("ip"), (dev or {}).get("_ip4"), (dev or {}).get("_ip6"),
                (dev or {}).get("_oob_ip")):
        try:
            out.append(ipaddress.ip_address(str(raw or "").split("/")[0].strip()))
        except ValueError:
            continue
    return out


def observe_at(list_name: str, addresses, devices: list = None) -> str:
    """The refusal when any of *addresses* is a management address (primary IPv4 or IPv6, or
    out-of-band) of an observe-only device in *list_name*'s loaded inventory, naming the device,
    the address and the mark; "" otherwise (C2625: an onboarding under a new name, at an
    address an observe device answers on, would change that device). *devices* (tests)
    replaces the inventory."""
    import ipaddress
    wanted = []
    for raw in addresses or ():
        try:
            wanted.append(ipaddress.ip_address(str(raw or "").split("/")[0].strip()))
        except ValueError:
            continue
    if not wanted or not list_name:
        return ""
    if devices is None:
        try:
            from modules import inventory
            devices = inventory.cached_rows(list_name) or []
        except Exception as exc:                     # noqa: BLE001 - said, and judged absent
            log.warning("management: %s's inventory could not be read: %s", list_name, exc)
            return ""
    for dev in devices:
        if not is_observe(dev):
            continue
        hit = next((a for a in _addresses(dev) if a in wanted), None)
        if hit is not None:
            where = dev.get("_management_from") or FROM_ASSIGNED
            return (f"REFUSED: {hit} is a management address of {dev.get('hostname')}, which "
                    f"NetBox's config context marks {KEY_WORDS} observe ({where}): an "
                    "onboarding at it would change that device. Set it to manage in NetBox, "
                    "or onboard another address. Nothing was sent.")
    return ""
