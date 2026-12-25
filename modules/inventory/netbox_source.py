"""inventory/netbox_source.py

Adapter turning NetBox devices into the exact device dict the rest of NMAS
already consumes.

The contract is shape fidelity. ``load_saved_devices`` returns CSV rows whose
``password`` and ``secret`` are **still Fernet-encrypted** — callers decrypt at
use. This adapter therefore re-encrypts resolved credentials, so bulk ops, the
terminal, backups, drift, topology, the connection pool, and the AI tools cannot
tell a NetBox-sourced device from a local one.

A device that cannot be represented is **skipped with a per-device reason**,
never dropped silently and never fatal to the list: nine good devices out of ten
still load and work. Only two facts skip a device, because each says what Mercury cannot be
for it: no platform in the map (no driver to speak) and no management address (no address to
reach: its OOB IP, else its primary IP of either family, `inventory.management.address_of`,
C2564).
A device no login covers is NOT skipped (C2607): NetBox owns its existence, so it loads in
its "no login" state (``_login``), unreadable, never absent.
"""

import logging

from modules.settings_schema import get_setting

log = logging.getLogger(__name__)

#: Device dict keys the rest of the codebase relies on.
DEVICE_FIELDS = ("hostname", "device_type", "ip", "username", "password", "secret", "role")

VALID_ROLES = ("router", "switch", "firewall", "")


def _encrypt_for_shape(value: str) -> str:
    """Encrypt a credential so the dict matches a CSV-loaded one."""
    from modules.device import fernet
    return fernet.encrypt((value or "").encode()).decode()


def map_platform(platform_slug: str) -> tuple:
    """Resolve a NetBox platform slug to ``(netmiko_type, warning)``.

    Amendment 6: an unmapped platform is a skip, unless the operator has set
    ``platform_default_netmiko_type`` — then it is used with a per-device
    warning instead, trading a skip for an explicit guess.
    """
    platform_map = get_setting("platform_map", {}) or {}
    entry = platform_map.get(platform_slug)
    if entry and entry.get("netmiko_device_type"):
        return entry["netmiko_device_type"], ""

    fallback = (get_setting("platform_default_netmiko_type", "") or "").strip()
    if fallback:
        return fallback, (
            f"platform '{platform_slug or '(none)'}' is not in the platform map — "
            f"using the default type '{fallback}'"
        )
    return "", (
        f"platform '{platform_slug or '(none)'}' is not in the platform map — "
        "add it, or a default driver, on Settings › Installation › Platforms and roles"
    )


def kind_of(role_slug: str, kinds) -> tuple:
    """``(kind, warning)`` for a NetBox role slug, from NetBox's own classification (C665): the
    Device Role's `mercury_kind` custom field (`role_kind.read`, one read per load). A role
    with none is "not classified in NetBox", said with where to set it; never guessed from a
    hostname or a map."""
    from modules.inventory.role_kind import FIELD

    kind = ((kinds or {}).get("kinds") or {}).get(role_slug, "")
    if kind or not role_slug:
        return kind, ""
    if not (kinds or {}).get("field"):
        return "", (f"not classified in NetBox: NetBox has no `{FIELD}` field on device roles "
                    "yet (scripts/nmas-netbox-role-kind adds it), so its role "
                    f"'{role_slug}' says nothing of what it is")
    return "", (f"not classified in NetBox: its role '{role_slug}' has no Mercury kind; set "
                f"`{FIELD}` (router, switch, firewall or host) on the role in NetBox")


def _address_only(address: str) -> str:
    """'203.0.113.1/24' -> '203.0.113.1'."""
    return (address or "").split("/")[0].strip()


def fetch_netbox_devices(filters: dict) -> dict:
    """Query NetBox for the devices matching *filters*. Raw records."""
    from modules.netbox_client import _nb_get, _nb_ready

    ok, err, session, base = _nb_ready()
    if not ok:
        return {"ok": False, "error": err, "devices": []}

    # The RENDERED config context (C2606): NetBox renders it only when asked (as
    # `nsot.context._fetch_full_device` asks), and the observe-only mark is read from it.
    params = {"limit": 500, "include": "config_context"}
    for key, nb_key in (("site", "site"), ("role", "role"),
                        ("tag", "tag"), ("status", "status")):
        value = (filters or {}).get(key, "")
        if value:
            params[nb_key] = value
    from modules.inventory.role_kind import KindUnreadable, read as read_kinds
    try:
        devices = _nb_get(session, base, "dcim/devices/", **params)
        # What each role IS (C665): NetBox's own classification, one read with the devices.
        kinds = read_kinds(session, base)
        return {"ok": True, "devices": devices, "kinds": kinds}
    except KindUnreadable as exc:
        log.warning("netbox_source: role classification query failed: %s", exc)
        return {"ok": False, "error": str(exc), "devices": []}
    except Exception as exc:                  # noqa: BLE001
        log.warning("netbox_source: device query failed: %s", exc)
        return {"ok": False, "error": str(exc), "devices": []}


def _retired_by_mercury(raw: dict) -> bool:
    """Whether NetBox record *raw* is one Mercury's retirement left: status Decommissioning
    and named ``<name>-retired-<its id>`` (`retire`'s rename)."""
    status = raw.get("status")
    status = status.get("value") if isinstance(status, dict) else status
    name, nb_id = str(raw.get("name") or ""), raw.get("id")
    return (str(status or "").lower() == "decommissioning" and nb_id is not None
            and name.endswith(f"-retired-{nb_id}"))


def adapt_devices(raw_devices: list, credential_list: str = "", kinds: dict = None) -> tuple:
    """Map raw NetBox records to device dicts. *kinds* is NetBox's role classification
    (`role_kind.read`, which `fetch_netbox_devices` returns as ``kinds``); without it every
    role is not classified.

    Returns ``(devices, skipped, warnings)``:

    * ``devices``  — dicts matching :data:`DEVICE_FIELDS`, credentials encrypted
    * ``skipped``  — per-device dicts with ``name``, ``reason``, ``field``, ``netbox_id``
    * ``warnings`` — per-device dicts for devices that loaded with a caveat
    """
    from modules.credentials import resolve as resolve_credentials
    from modules.inventory.management import address_of as management_address
    from modules.inventory.management import mark as management_mark
    from modules.nsot.export import HOST_TAG

    devices, skipped, warnings = [], [], []

    for raw in raw_devices or []:
        name = raw.get("name") or raw.get("display") or f"device-{raw.get('id')}"
        nb_id = raw.get("id")
        # An end host (C2973) is a record of what is plugged in, never a device: left out by
        # its tag, so an address or a platform given it in NetBox later cannot make it one.
        if HOST_TAG in {t.get("slug") for t in raw.get("tags") or [] if isinstance(t, dict)}:
            continue
        # C1894: a device Mercury retired (its record set to Decommissioning and renamed
        # `<name>-retired-<id>`, its addresses freed) is left out by that mark whatever the
        # network's filter, as a network filtered by status leaves it out: never listed again
        # as "skipped: no primary IPv4". A record a person set to Decommissioning, not renamed
        # by a retirement, is read as before.
        if _retired_by_mercury(raw):
            continue

        # ── management IP ────────────────────────────────────────────────────
        # The one reader (C2564; docs/NETBOX_PLANNING.md 6.2): its OOB IP, else its primary
        # IP of either family, so a dedicated-port or IPv6-only device is not skipped.
        where = management_address(raw)
        mgmt_ip = where["address"]
        if not mgmt_ip:
            skipped.append({"name": name, "netbox_id": nb_id, "field": where["field"],
                            "reason": where["words"]})
            continue

        # ── platform → netmiko device type ───────────────────────────────────
        platform_slug = (raw.get("platform") or {}).get("slug", "")
        device_type, platform_warning = map_platform(platform_slug)
        if not device_type:
            skipped.append({"name": name, "netbox_id": nb_id, "field": "platform",
                            "reason": platform_warning})
            continue
        if platform_warning:
            warnings.append({"name": name, "netbox_id": nb_id, "field": "platform",
                             "reason": platform_warning})

        # ── role ─────────────────────────────────────────────────────────────
        role_slug = (raw.get("role") or raw.get("device_role") or {}).get("slug", "")
        role, role_warning = kind_of(role_slug, kinds)
        if role_warning:
            warnings.append({"name": name, "netbox_id": nb_id, "field": "role",
                             "reason": role_warning})

        # ── credentials ──────────────────────────────────────────────────────
        site_slug = (raw.get("site") or {}).get("slug", "")
        creds = resolve_credentials(mgmt_ip, role=role, site=site_slug,
                                    credential_list=credential_list, platform=platform_slug)
        login = ""
        if not creds["ok"]:
            # C2607 (decision 4): a device NetBox lists and no login covers is UNREADABLE,
            # not absent: it loads in its "no login" state, its session reads refused naming
            # it (`connection.connection_params`), and Needs attention counts it per network.
            login = no_login_words(platform_slug, role, site_slug)
            creds = {"username": "", "password": "", "secret": "", "source": ""}
            warnings.append({"name": name, "netbox_id": nb_id, "field": "credentials",
                             "reason": login})

        # ── observe-only (C2606) ─────────────────────────────────────────────
        managed = management_mark(raw)
        if managed["problem"]:
            warnings.append({"name": name, "netbox_id": nb_id, "field": "config_context",
                             "reason": managed["problem"]})

        devices.append({
            "hostname":    name,
            "device_type": device_type,
            "ip":          mgmt_ip,
            "username":    creds["username"],
            # Encrypted, matching what load_saved_devices returns for a CSV list.
            "password":    _encrypt_for_shape(creds["password"]),
            "secret":      _encrypt_for_shape(creds["secret"]),
            "role":        role,
            # Presentation-only metadata. Stripped before the dict reaches
            # netmiko — see modules/inventory/__init__.py::strip_metadata.
            "_source":      "netbox",
            "_netbox_id":   nb_id,
            "_cred_source": creds["source"],
            "_platform":    platform_slug,
            # The NetBox role slug, so a role map change can say which devices it moves
            # (board F4, Platforms and roles); like _platform, never sent to a device.
            "_role_slug":   role_slug,
            "_site":        site_slug,
            # NetBox's own names for the platform and the site, read with the inventory
            # (C2984): what a person recognises, drawn beside the slug where one is chosen
            # (Credentials › Profiles); never sent to a device, and matched by nothing.
            "_platform_name": str((raw.get("platform") or {}).get("name") or ""),
            "_site_name":     str((raw.get("site") or {}).get("name") or ""),
            # Each of its management addresses, NetBox's primary IPv4 and IPv6 and its
            # out-of-band address, whichever `ip` is (C2564) (C2625: an onboarding refuses an
            # address any observe device answers on); never sent to a device.
            "_ip4":         _address_only((raw.get("primary_ip4") or {}).get("address", "")),
            "_ip6":         _address_only((raw.get("primary_ip6") or {}).get("address", "")),
            "_oob_ip":      _address_only((raw.get("oob_ip") or {}).get("address", "")),
            # Its NetBox tags' slugs: the tag layers it takes (board FC, intent_layers);
            # never sent to a device.
            "_tags":        sorted({str(t.get("slug")) for t in raw.get("tags") or []
                                    if isinstance(t, dict) and t.get("slug")}),
            # The device type as NetBox names it (its model), which Mercury's platform table
            # declares capabilities by (`vlan_capability`, C1692); never sent to a device.
            "_model":       str(((raw.get("device_type") or {}).get("model")) or "").strip(),
            # C2607: "" when a login resolved, else the "no login" state's words.
            "_login":       login,
            # C2606: observe or manage, from NetBox's rendered config context, and where
            # NetBox set it (`inventory.management.mark`); never sent to a device.
            "_management":  managed["mode"],
            "_management_from": managed["from"],
            "_management_problem": managed["problem"],
        })

    return devices, skipped, warnings


def no_login_words(platform: str, kind: str, site: str) -> str:
    """The "no login" state (C2607), naming the scopes a profile could cover the device by,
    in the resolver's order (`credentials.PROFILE_SCOPES`)."""
    scopes = ", ".join(f"{scope} {value}" for scope, value in
                       (("platform", platform), ("kind", kind), ("site", site)) if value)
    return (f"no login: no credential profile covers {scopes or 'it'} (and no device login, "
            "network credential list or default profile does): add one on Credentials › "
            "Profiles")
