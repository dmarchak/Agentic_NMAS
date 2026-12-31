"""P.6 step 2: the ZTP config responder (D2, D5, D6).

A node that booted with no configuration asks for one by TFTP (M3: `RRQ
"<hostname>.cfg" octet`, 21 bytes, no options, to port 69). This answers it
with the device's bootstrap config, RENDERED AT THE MOMENT OF THE REQUEST
from committed intent and the staged credential (`bootstrap_artifact()`),
and writes nothing but the audit row.

**What it will serve, decided per request, never cached:**
  - only to an address the tool itself reserved (a reservation in the
    fragment the writer owns). The reservation is what makes the requesting
    address mean something: a device-facing path has no person to ask;
  - only the file that reservation names in option 67. A different name is
    refused with both names, because a device asking for a file it was not
    told about is not in the state the tool thinks it is;
  - only for a device that is PENDING and onboarded as `ztp`, found in the
    manifest at request time, so promoting or abandoning it stops the
    serving at once;
  - only after the fetch's reveal row is written. The config carries the
    one-time credential, and nobody is watching this path.

Everything else is refused, and every refusal is recorded too.

**Read requests only (D6).** There is no write path to guard because none
exists: a write request gets a TFTP error and a recorded refusal. Octet mode
only, no TFTP options (RFC 2347 lets a server ignore them; the node asked
for none), 512-byte blocks, retransmission on timeout.

**The port (D5).** systemd binds udp/69 on the ZTP interface and hands the
socket over (`deploy/systemd/nmas-ztp-responder.socket`), so this process
holds no capability at all.
"""

import hashlib
import logging
from modules import words as W
import os
import socket
import struct
import threading

log = logging.getLogger(__name__)

OP_RRQ, OP_WRQ, OP_DATA, OP_ACK, OP_ERROR = 1, 2, 3, 4, 5
BLOCK = 512
ERR_NOT_FOUND, ERR_ACCESS, ERR_ILLEGAL = 1, 2, 4

#: What the device is told on a refusal. Deliberately the same short text
#: for every reason: the reason goes to the audit row, where a person reads
#: it, not to whatever is asking.
REFUSAL_TEXT = "refused; this request is recorded"


class BadRequest(Exception):
    pass


def parse_request(data: bytes) -> tuple:
    """``(opcode, filename, mode)`` of an RRQ or WRQ. Raises BadRequest."""
    if len(data) < 4:
        raise BadRequest("shorter than any TFTP request")
    (op,) = struct.unpack(">H", data[:2])
    if op not in (OP_RRQ, OP_WRQ):
        raise BadRequest(f"opcode {op} is not a request")
    parts = data[2:].split(b"\0")
    if len(parts) < 3:
        raise BadRequest("the filename or mode is not NUL-terminated")
    try:
        filename, mode = parts[0].decode("ascii"), parts[1].decode("ascii").lower()
    except UnicodeDecodeError:
        raise BadRequest("the filename or mode is not ASCII")
    if not filename:
        raise BadRequest("empty filename")
    return op, filename, mode


def error_packet(code: int, text: str) -> bytes:
    return struct.pack(">HH", OP_ERROR, code) + text.encode("ascii") + b"\0"


# ── the decision ───────────────────────────────────────────────────────────

def _fragment_paths(errors=None) -> dict:
    """``{fragment path: [networks]}``: every network's ZTP fragment, each path once, with the
    networks whose Kea owner writes there (`ztp.kea_home`, C1235). C1252: this read only
    Default's, so a device onboarded into a network with a Kea of its own was refused its file.
    A network whose Kea owner cannot be read is skipped and logged; another network's fragment
    still serves.

    C1346: each relayed ZTP subnet's own reservations file too (`ztp.fragments`, read from
    Mercury's subnet file, never by asking Kea), so a device behind a relay is served at the
    reserved address its routed request comes from. A subnet file that cannot be read is
    appended to *errors*, so a refusal can say which reservations were not looked at."""
    from modules.device import get_device_lists
    from modules.list_settings import DEFAULT_LIST, default_layer
    from modules.nsot import ztp

    out = {}
    for item in get_device_lists():
        try:
            home = ztp.kea_home(item["name"])
            path = home["fragment"]
        except Exception as exc:                  # noqa: BLE001
            log.error("ztp responder: %s's Kea owner could not be read (%s); its "
                      "reservations are not served", item["name"], exc)
            continue
        if not path:
            continue
        every, error = ztp.fragments(path, home.get("main_config", ""))
        if error and errors is not None:
            errors.append(f"the relayed ZTP subnets of {item['name']}: {error}")
        for _sid, each in every:
            out.setdefault(each, [])
            if item["name"] not in out[each]:
                out[each].append(item["name"])
    if not out:
        path = default_layer("kea_ztp_fragment", "")
        if path:
            out[path] = [DEFAULT_LIST]
    return out


def _fragment_entries() -> list:
    """Every reservation the tool wrote, across every network's fragment (C1252), each
    carrying the fragment it came from (``_fragment``) and the networks that fragment serves
    (``_networks``). A fragment that cannot be read is an entry of its own (``_unread``), so a
    refusal can say which reservations were not looked at."""
    from modules.nsot import ztp

    errors = []
    paths = _fragment_paths(errors)
    if not paths:
        raise LookupError("kea_ztp_fragment is not configured on any network, so no address "
                          "was reserved by the tool and none can be served")
    out = [{"_unread": e} for e in errors]
    for path, networks in paths.items():
        try:
            got = ztp._read_fragment(path)
        except Exception as exc:                  # noqa: BLE001
            out.append({"_unread": f"{path} ({', '.join(networks)}): {exc}"})
            continue
        out.extend(dict(e, _fragment=path, _networks=list(networks))
                   for e in got if isinstance(e, dict))
    return out


def _pending_ztp_devices() -> list:
    """``[(list_name, repo, entry)]`` for every pending ZTP device in every
    list (`ztp.ZTP_SOURCES`: ``ztp``, and out-of-band ZTP's static ``ztp_console``, whose
    console kick-start copies the bootstrap from here, C1594), read from each list's manifest
    NOW. Never creates a list directory."""
    from modules.config import list_data_path
    from modules.device import get_device_lists
    from modules.nsot import manifest, ztp

    out = []
    for item in get_device_lists():
        repo = os.path.join(list_data_path(item["name"]), "config_repo")
        if not os.path.isdir(repo):
            continue
        for entry in manifest.pending_devices(repo):
            if entry.get("address_source") in ztp.ZTP_SOURCES:
                out.append((item["name"], repo, entry))
    return out


def _artifact(repo: str, hostname: str) -> dict:
    from modules.nsot.onboard import bootstrap_artifact

    return bootstrap_artifact(repo, hostname)


def _holder(list_name: str, hostname: str):
    from modules.nsot import device_ops

    return device_ops.holder(list_name, hostname)


def _present(value):
    """*value* as stripped text, or None when it is absent or blank: an absent value never
    equals anything, not even another absent one (the operator, 2026-10-23, after mutation run
    #31 found a reservation with no MAC matching a pending entry with none)."""
    return str(value or "").strip() or None


def _mac(value):
    """A MAC as `_present` reads it, case-folded (Kea and the manifest may write one MAC in
    different case); None when absent."""
    text = _present(value)
    return text.lower() if text else None


def console_gate(peer: str, filename: str, *, pending=_pending_ztp_devices,
                 holder=_holder) -> dict:
    """OUT-OF-BAND ZTP's static path (C1592, C1594; the operator, 2026-10-23, O5 narrowed): may
    *peer* have the bootstrap *filename* names? ``{"serve", "device", "list", "repo",
    "reason"}``, *reason* naming what was compared, with both sides, when not.

    Served ONLY when all hold, each read now: *peer* is IPv4 (C1245: IPv6 refused by name); it
    is the planned STATIC address (the manifest's ``mgmt_ip``, Create's) of exactly one PENDING
    device whose address source is ``ztp_console``; *filename* is that device's bootstrap
    (`ztp.boot_file`); and that device is HELD, across processes (`device_ops.holder`), by one
    of `console_ztp.FETCH_OPERATIONS` (its console run, whose copy is asking). No Kea is read:
    the static path writes no reservation. *device* is set once a device is planned at *peer*,
    so a refusal of that device is told from "nobody is planned here"."""
    from modules.nsot import console_ztp, device_ops, ztp

    out = {"serve": False, "device": "", "list": "", "repo": "", "reason": ""}
    if ":" in str(peer):
        out["reason"] = (f"{peer} is an IPv6 address: out-of-band ZTP serves IPv4 (DHCPv4) "
                         "addresses only")
        return out
    try:
        devices = [(ln, repo, e) for ln, repo, e in pending()
                   if e.get("address_source") == ztp.ZTP_CONSOLE
                   and _present(e.get("mgmt_ip")) == peer]
    except Exception as exc:                      # noqa: BLE001
        out["reason"] = f"the manifests could not be read: {exc}"
        return out
    if len(devices) != 1:
        out["reason"] = (f"no pending out-of-band (console) device is planned at {peer}"
                         if not devices else
                         f"{len(devices)} pending out-of-band devices are planned at {peer}")
        return out
    list_name, repo, entry = devices[0]
    name = entry.get("name", "")
    if not _present(name):
        out.update(list=list_name, repo=repo)
        out["reason"] = (f"the pending out-of-band device planned at {peer} has no name: no "
                         "bootstrap is served")
        return out
    out.update(device=name, list=list_name, repo=repo)
    want = ztp.boot_file(name)
    if filename != want:
        out["reason"] = f"{peer} asked for {filename!r}; {name}'s bootstrap is {want!r}"
        return out
    try:
        held = holder(list_name, name)
    except device_ops.HoldsUnreadable as exc:
        out["reason"] = f"whether {name} is held could not be read: {exc}"
        return out
    allowed = console_ztp.FETCH_OPERATIONS
    if not held:
        out["reason"] = (f"{name} is not held: its bootstrap is served to {peer} only while "
                         f"its console run holds it ({', '.join(allowed)})")
        return out
    if held.get("operation") not in allowed:
        out["reason"] = (f"{name} is held by {held.get('operation')!r}, not by its console run "
                         f"({', '.join(allowed)}): its bootstrap is not served")
        return out
    out["serve"] = True
    return out


def _restore_records() -> list:
    from modules.nsot import restore_intent
    return restore_intent.serving_records()


def _restore_render(list_name: str, hostname: str, forms=None) -> dict:
    from modules.nsot import restore_intent
    return restore_intent.render_for_serving(list_name, hostname, forms)


def restore_gate(peer: str, filename: str, *, records=_restore_records, holder=_holder,
                 render=_restore_render) -> dict:
    """RESTORE INTENT's file (docs/RESTORE_OR_KEEP_DESIGN.md item 2, "Slice 2's serving rule";
    C4469): may *peer* have *filename*, a ``mercury-intent-<fingerprint>.cfg``? ``{"serve",
    "config", "device", "list", "reason", "what"}``, *reason* naming what was compared, with
    both sides, when not.

    Served ONLY when all hold, each read now: *peer* is IPv4 (C1245); exactly one serving record
    (`restore_intent.open_serving`, written by the apply) names the fingerprint, and lists
    *peer* among the device's interface addresses; that device is HELD, across processes, by
    Restore intent with that fingerprint (`restore_intent.hold_detail`); and the file rendered
    NOW hashes to the record's hash, the file the person confirmed. The text is rendered here,
    at the request, never read from a file."""
    from modules.nsot import device_ops, restore_intent

    out = {"serve": False, "config": b"", "device": "", "list": "", "reason": "",
           "what": "restore_file"}
    m = restore_intent.SERVED_FILE.fullmatch(filename or "")
    if not m:
        out["reason"] = f"{filename!r} is not a Restore intent file name"
        return out
    key = m.group(1)
    if ":" in str(peer):
        out["reason"] = (f"{peer} is an IPv6 address: Restore intent's file is fetched over "
                         "IPv4 only")
        return out
    try:
        found = records()
    except Exception as exc:                      # noqa: BLE001
        out["reason"] = f"the serving records could not be read: {exc}"
        return out
    mine = [r for r in found if isinstance(r, dict) and r.get("fingerprint") == key]
    if len(mine) != 1:
        unread = [r["_unread"] for r in found if isinstance(r, dict) and r.get("_unread")]
        out["reason"] = (f"no Restore intent is serving fingerprint {key}"
                         if not mine else f"{len(mine)} serving records name fingerprint {key}")
        if not mine and unread:
            out["reason"] += "; these records could not be read: " + "; ".join(unread)
        return out
    rec = mine[0]
    name, list_name = _present(rec.get("device")), _present(rec.get("list"))
    if not name or not list_name:
        out["reason"] = f"the serving record for fingerprint {key} names no device or no list"
        return out
    out.update(device=name, list=list_name)
    peers = [str(p) for p in rec.get("peers") or []]
    if peer not in peers:
        out["reason"] = (f"{peer} asked for {name}'s file; it is served only to {name}'s "
                         f"addresses as its running configuration held them: "
                         f"{', '.join(peers) or 'none'}")
        return out
    try:
        held = holder(list_name, name)
    except device_ops.HoldsUnreadable as exc:
        out["reason"] = f"whether {name} is held could not be read: {exc}"
        return out
    want = {"operation": restore_intent.KIND, "detail": restore_intent.hold_detail(key)}
    if not held or held.get("operation") != want["operation"] \
            or held.get("detail") != want["detail"]:
        out["reason"] = (f"{name} is held by {(held or {}).get('operation') or 'nothing'!r} "
                         f"({(held or {}).get('detail') or 'no detail'}); its file is served "
                         f"only while {want['operation']!r} holds it ({want['detail']})")
        return out
    # C4477: the device's forms the confirm bound; a record written before them carries its
    # version line alone (`restore_intent.as_forms`).
    rendered = render(list_name, name, rec.get("forms") or str(rec.get("version") or ""))
    text = rendered.get("text")
    if not text:
        out["reason"] = f"the file could not be rendered: {rendered.get('why') or 'no reason'}"
        return out
    got = restore_intent.file_hash(text)
    if got != rec.get("sha256"):
        out["reason"] = (f"{name}'s file rendered now hashes to {got[:16]}, and the file "
                         f"confirmed to {str(rec.get('sha256') or 'none')[:16]}: its intent "
                         "moved since the confirm")
        return out
    from modules.nsot.render_artifact import _unsendable_lines
    # C4477: a kept banner's delimiter is IOS's own byte (`restore_intent.BANNER_DELIMITER`);
    # the file is judged as the device prints it, as the preview judged it.
    unsendable = _unsendable_lines(restore_intent.printed(text))
    if unsendable:
        # The preview refuses it first (`restore_intent.judge`, "The file is whole"); refused
        # here too, never raised, as the bytes a device's CLI cannot take.
        out["reason"] = (f"{name}'s file holds what a device's CLI cannot take: "
                         + "; ".join(unsendable[:3]))
        return out
    out["config"] = text.encode("ascii")
    out["serve"] = True
    return out


def decide(peer: str, filename: str, *, fragment=_fragment_entries,
           pending=_pending_ztp_devices, artifact=_artifact, holder=_holder,
           restore=restore_gate) -> dict:
    """``{"serve", "config", "device", "list", "reason"}``. Every input is
    read at call time; nothing is remembered between requests. An address with no reservation
    the tool wrote is served only through out-of-band ZTP's gate (`console_gate`). A Restore
    intent file (`restore_intent.SERVED_FILE`) is decided by its own gate alone
    (`restore_gate`), never by a reservation."""
    from modules.nsot import restore_intent
    if restore_intent.SERVED_FILE.fullmatch(filename or ""):
        return restore(peer, filename)
    out = {"serve": False, "config": b"", "device": "", "list": "", "reason": ""}
    if ":" in str(peer):
        # docs/IPV6_PARITY.md, the standing rule: a capability that cannot serve IPv6 says so
        # by name. ZTP reserves through Kea's DHCPv4 (section 5 designs the IPv6 path).
        out["reason"] = (f"{peer} is an IPv6 address: ZTP reserves and serves IPv4 (DHCPv4) "
                         "addresses only")
        return out
    try:
        entries = fragment()
    except Exception as exc:                      # noqa: BLE001
        out["reason"] = f"the tool's reservations could not be read: {exc}"
        return out
    unread = [e["_unread"] for e in entries if isinstance(e, dict) and e.get("_unread")]
    mine = [e for e in entries if isinstance(e, dict) and _present(e.get("ip-address")) == peer]
    if not mine:
        gate = console_gate(peer, filename, pending=pending, holder=holder)
        if gate["device"]:
            out["device"], out["list"] = gate["device"], gate["list"]
            if not gate["serve"]:
                out["reason"] = gate["reason"]
                return out
            rendered = artifact(gate["repo"], gate["device"])
            if not rendered.get("ok"):
                out["reason"] = f"the config could not be rendered: {rendered.get('reason')}"
                return out
            out["config"] = rendered["config"].encode("ascii")
            out["serve"] = True
            return out
    if len(mine) != 1:
        out["reason"] = (f"{peer} holds no reservation the tool wrote"
                         if not mine else f"{peer} is reserved {len(mine)} times")
        if not mine and unread:
            out["reason"] += ("; these fragments could not be read, so it may be reserved "
                              "there: " + "; ".join(unread))
        return out
    reservation = mine[0]
    named = next((o.get("data") for o in reservation.get("option-data") or []
                  if o.get("name") == "boot-file-name"), None)
    if _present(named) is None:
        out["reason"] = f"{peer}'s reservation names no boot file, so it is served to no device"
        return out
    if filename != named:
        out["reason"] = (f"{peer} asked for {filename!r}; its reservation names "
                         f"{named!r}")
        return out
    mac = _mac(reservation.get("hw-address"))
    if mac is None:
        # Mutation run #31: a reservation with no MAC matched a pending entry with none
        # recorded (absent equal to absent); a reserved address is served only to its MAC.
        out["reason"] = f"{peer}'s reservation names no hw-address, so it is served to no device"
        return out
    try:
        devices = [(ln, repo, e) for ln, repo, e in pending()
                   if _present(e.get("reserved_address")) == peer
                   and _mac(e.get("mgmt_mac")) == mac]
    except Exception as exc:                      # noqa: BLE001
        out["reason"] = f"the manifests could not be read: {exc}"
        return out
    if len(devices) != 1:
        out["reason"] = (f"no pending ZTP device holds the reservation {mac} -> {peer} "
                         "(promoted, abandoned, or never onboarded as ztp)"
                         if not devices else
                         f"{len(devices)} pending ZTP devices claim {peer}")
        return out
    list_name, repo, entry = devices[0]
    out["device"], out["list"] = entry.get("name", ""), list_name
    if not _present(out["device"]):
        out["reason"] = (f"the pending ZTP device holding {mac} -> {peer} has no name: no "
                         "bootstrap is served")
        return out
    served = reservation.get("_networks")
    if served is not None and list_name not in served:
        # C1252: a reservation is served to the network whose Kea owns its fragment, never
        # to a pending device of another network that happens to match it.
        out["reason"] = (f"{peer}'s reservation is in {reservation.get('_fragment')}, the "
                         f"fragment of {', '.join(served) or 'no network'}; the pending device "
                         f"{out['device']} is in {list_name}")
        return out
    rendered = artifact(repo, out["device"])
    if not rendered.get("ok"):
        out["reason"] = f"the config could not be rendered: {rendered.get('reason')}"
        return out
    out["config"] = rendered["config"].encode("ascii")
    out["serve"] = True
    return out


def record(peer: str, filename: str, decision: dict, audit=None) -> dict:
    """The audit row: what was served (its HASH, never its text), or why not."""
    if audit is None:
        from modules import reveal_audit
        audit = reveal_audit.record
    extra = {"file": filename, "via": "tftp"}
    if decision.get("serve"):
        extra["sha256"] = hashlib.sha256(decision["config"]).hexdigest()
    what = decision.get("what") or "bootstrap_config"
    return audit(actor=f"ztp:{peer}", kind="device",
                 what=(what if decision.get("serve") else f"{what}_refused"),
                 target=decision.get("device") or "?",
                 detail=(f"list={decision.get('list')}" if decision.get("serve")
                         else decision.get("reason", "")),
                 peer=peer, extra=extra)


# ── the transfer ───────────────────────────────────────────────────────────

def transfer(sock, client, data: bytes, timeout: float = 2.0, retries: int = 5) -> tuple:
    """Send *data* to *client* in 512-byte DATA blocks, each ACKed. The
    final block is shorter than 512, empty when the length is an exact
    multiple. ``(ok, detail)``."""
    sock.settimeout(timeout)
    blocks = [data[i:i + BLOCK] for i in range(0, len(data), BLOCK)]
    if not blocks or len(blocks[-1]) == BLOCK:
        blocks.append(b"")
    for number, chunk in enumerate(blocks, start=1):
        packet = struct.pack(">HH", OP_DATA, number & 0xFFFF) + chunk
        for _attempt in range(retries):
            sock.sendto(packet, client)
            try:
                while True:
                    reply, source = sock.recvfrom(1024)
                    if source != client:
                        continue          # another host: not this transfer's TID
                    if len(reply) >= 4:
                        op, got = struct.unpack(">HH", reply[:4])
                        if op == OP_ACK and got == (number & 0xFFFF):
                            break
                        if op == OP_ERROR:
                            return False, f"the client aborted at block {number}"
                break
            except socket.timeout:
                continue
        else:
            return False, f"no ACK for block {number} after {retries} tries"
    return True, f"{W.counted(len(blocks), 'block')}, {len(data)} bytes"


def normalise_peer(peer: tuple) -> tuple:
    """``(host, reply_address, family)`` for a `recvfrom` peer.

    systemd's `ListenDatagram=69` is a DUAL-STACK IPv6 socket (measured on the
    host: `Listen=[::]:69`), so an IPv4 device arrives as the 4-tuple
    ``("::ffff:192.0.2.50", port, flowinfo, scope_id)``. M4 found both halves
    of what that breaks: the v4-mapped host matched no reservation (so the
    device was refused as ``?``), and the 4-tuple could not be handed to an
    AF_INET socket (so the refusal itself crashed, and the device heard
    silence). One normalisation, used for BOTH the identity and the reply.
    """
    import ipaddress

    host, port = peer[0], peer[1]
    try:
        ip = ipaddress.ip_address(str(host).split("%", 1)[0])
    except ValueError:
        return str(host), (host, port), socket.AF_INET
    if ip.version == 6 and ip.ipv4_mapped is not None:
        v4 = str(ip.ipv4_mapped)
        return v4, (v4, port), socket.AF_INET
    if ip.version == 6:
        return str(host), (host, port, 0, peer[3] if len(peer) > 3 else 0), socket.AF_INET6
    return str(host), (str(host), port), socket.AF_INET


def handle(packet: bytes, peer: tuple, **kw) -> dict:
    """One request, start to finish, and it NEVER dies silently.

    M4: a handler that raised on its own thread printed a traceback and the
    device heard nothing, and a ZTP device does not retry for ever (IOS-XE
    17.6 gave up after about 2.5 minutes and nine requests, "AUTOINSTALL:
    script execution not successful"). So a failure is logged as
    `handler FAILED`, the line job health counts, rather than left to the
    thread's default hook."""
    try:
        return _handle(packet, peer, **kw)
    except Exception as exc:                      # noqa: BLE001
        log.error("ztp responder: handler FAILED for %s: %s: %s",
                  (peer or ("?",))[0], type(exc).__name__, exc, exc_info=True)
        return {"served": False, "reason": f"handler failed: {type(exc).__name__}: {exc}"}


def _handle(packet: bytes, peer: tuple, *, transfer_socket=None, decide_fn=decide,
            audit=None, asked: str = "") -> dict:
    host, peer, family = normalise_peer(peer)
    make = transfer_socket or (lambda: socket.socket(family, socket.SOCK_DGRAM))
    sock = make()
    try:
        # FROM THE ADDRESS THE DEVICE ASKED (C563): bound to ("", 0) the kernel chose the
        # source by route, and a client that asked another of the host's addresses ignored
        # every reply (M1, 2026-10-07: r2 asked the logging address, heard the lab-facing one).
        sock.bind((reply_address(asked, family), 0))
        try:
            op, filename, mode = parse_request(packet)
        # Every refusal is RECORDED, THEN SENT (C169): the serve path writes its
        # reveal row before it serves, and a refusal sent first was a claim
        # ("every refusal is recorded") that held only if the process
        # survived the gap between the two lines.
        except BadRequest as exc:
            record(host, "", {"reason": f"malformed request: {exc}"}, audit)
            sock.sendto(error_packet(ERR_ILLEGAL, REFUSAL_TEXT), peer)
            return {"served": False, "reason": str(exc)}
        if op == OP_WRQ:
            record(host, filename, {"reason": "a write request; this server has no write path"}, audit)
            sock.sendto(error_packet(ERR_ACCESS, REFUSAL_TEXT), peer)
            return {"served": False, "reason": "write request"}
        if mode != "octet":
            record(host, filename, {"reason": f"mode {mode!r}; only octet is served"}, audit)
            sock.sendto(error_packet(ERR_ILLEGAL, REFUSAL_TEXT), peer)
            return {"served": False, "reason": f"mode {mode}"}
        decision = decide_fn(host, filename)
        row = record(host, filename, decision, audit)
        if not decision["serve"]:
            sock.sendto(error_packet(ERR_ACCESS, REFUSAL_TEXT), peer)
            return {"served": False, "reason": decision["reason"]}
        if not row.get("recorded"):
            # SERVE ONLY WHAT IS RECORDED. The config carries the one-time
            # credential, and no person is watching this path.
            sock.sendto(error_packet(ERR_ACCESS, REFUSAL_TEXT), peer)
            log.error("ztp responder: NOT serving %s to %s: the audit row could not be written",
                      decision["device"], host)
            return {"served": False, "reason": "the audit row could not be written"}
        ok, detail = transfer(sock, peer, decision["config"])
        log.info("ztp responder: %s %s to %s: %s", "served" if ok else "FAILED to serve",
                 decision["device"], host, detail)
        return {"served": ok, "reason": detail, "device": decision["device"]}
    finally:
        sock.close()


def ask_for_destination(listener) -> None:
    """Have *listener* report, with each datagram, which of this host's addresses it was sent
    to (C563). Both options are set where the socket takes them: systemd's socket is dual-stack
    IPv6, so an IPv4 device arrives v4-mapped, and Linux reports its destination either way."""
    options = ((socket.IPPROTO_IP, getattr(socket, "IP_PKTINFO", None)),
               (socket.IPPROTO_IPV6, getattr(socket, "IPV6_RECVPKTINFO", None)))
    for level, option in options:
        if option is None:
            continue
        try:
            listener.setsockopt(level, option, 1)
        except OSError:
            pass                                   # not this socket's family


def asked_address(ancdata) -> str:
    """The destination address a datagram carried, from `recvmsg`'s ancillary data, or "".
    ``in_pktinfo``: ifindex (4), spec_dst (4), addr (4), the header's destination last;
    ``in6_pktinfo``: addr (16) first. A v4-mapped IPv6 address is returned as IPv4."""
    import ipaddress

    for level, kind, data in ancdata or ():
        try:
            if kind == getattr(socket, "IP_PKTINFO", -1) and len(data) >= 12:
                return socket.inet_ntop(socket.AF_INET, data[8:12])
            if kind == getattr(socket, "IPV6_PKTINFO", -1) and len(data) >= 16:
                ip = ipaddress.ip_address(data[:16])
                return str(ip.ipv4_mapped or ip)
        except (OSError, ValueError):
            continue
    return ""


def reply_address(asked: str, family: int) -> str:
    """The local address a reply is sent FROM: the one the request was sent to, when known and
    of the reply's family; otherwise "" (the kernel's routed choice, as before C563)."""
    if not asked:
        return ""
    is_v6 = ":" in asked
    return asked if (family == socket.AF_INET6) == is_v6 else ""


def receive(listener, size: int = 1024) -> tuple:
    """``(packet, peer, asked)`` for one datagram; *asked* is "" when the socket cannot say."""
    try:
        packet, ancdata, _flags, peer = listener.recvmsg(size, socket.CMSG_SPACE(64))
        return packet, peer, asked_address(ancdata)
    except (AttributeError, OSError) as exc:
        if isinstance(exc, socket.timeout):
            raise
        packet, peer = listener.recvfrom(size)
        return packet, peer, ""


def serve(listener, *, stop=None, handle_fn=handle, threads=True):
    """Answer requests on *listener* until *stop* is set. Each request is
    handled on its own thread and its own socket (its TFTP transfer ID), sending
    from the address the request was sent to (C563)."""
    stop = stop or threading.Event()
    ask_for_destination(listener)
    listener.settimeout(0.5)
    while not stop.is_set():
        try:
            packet, peer, asked = receive(listener)
        except socket.timeout:
            continue
        if threads:
            threading.Thread(target=handle_fn, args=(packet, peer), kwargs={"asked": asked},
                             daemon=True).start()
        else:
            handle_fn(packet, peer, asked=asked)


def systemd_socket():
    """The socket systemd bound for us (fd 3), or None when not activated."""
    if os.environ.get("LISTEN_PID") != str(os.getpid()):
        return None
    if int(os.environ.get("LISTEN_FDS", "0")) < 1:
        return None
    return socket.socket(fileno=3)
