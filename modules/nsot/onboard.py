"""onboard.py — the plan for bringing a device that does not exist yet.

Stage 4C.1. **The plan object only.** Nothing here writes to NetBox, to git,
to the credential store or to a device; `build_plan()` is pure computation
over what the stores already say, and every refusal is visible before anything
is created.

Modelled on :mod:`modules.nsot.render_artifact`, deliberately and closely,
because the lesson it encodes applies here unchanged:

**`onboardable` is a computed property on a frozen dataclass.** There is no
field to set and no argument to pass. A caller that forgot to check cannot
produce a plan that claims to be safe, which is the whole reason
`build_artifact()` is the only constructor of a `RenderArtifact` — and the
reason `template_approved` defaulting to `False` was able to produce a
confident, wrong sentence about an approval store nobody had consulted.

**Every refusal is collected, not the first.** An operator who fixes one
blocker and is handed the next has to run the wizard once per problem. The
wizard is the least-used path in the program by definition — it runs once per
device — so the run that surfaces three problems at once is worth more than
three runs that surface one each.
"""

from __future__ import annotations

import logging

from modules import words as W
import re
import time
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

#: Platforms whose onboarding is blocked pending a measurement: {platform: why}.
#:
#: EMPTY since stage D ran (C712, 2026-10-12, `docs/bootstrap-probe/README.md`). `cisco_ios`
#: was here because its bootstrap generated an SSH key inside a console replay, BEFORE
#: `ip ssh version 2` and the whole vty block, so a stalled replay would have left a switch
#: reachable by ping and not by SSH, and nobody had measured whether it stalls. Measured on
#: a throwaway vIOS-L2 with this generator's own render: the replay waited 39.5 s on the
#: key and carried on, every line after it landed, SSH answered; a control cut before the
#: vty block answered no SSH. The key line is now last (bootstrap_config), so a stall could
#: cost only `ip ssh version 2`. A future platform blocked here names its measurement.
BLOCKED_PENDING_MEASUREMENT = {}

#: A hostname a device can actually carry, and a filename the repo can hold.
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9._-]{0,62}$")


def _ztp_sources() -> tuple:
    """The address sources whose device fetches a bootstrap Mercury reserves and serves (their
    one home: `ztp.ZTP_SOURCES`): ``ztp`` and out-of-band ZTP's static ``ztp_console``."""
    from modules.nsot.ztp import ZTP_SOURCES
    return ZTP_SOURCES


def _ztp_console() -> str:
    """Out-of-band ZTP's static address source (`ztp.ZTP_CONSOLE`, C1592)."""
    from modules.nsot.ztp import ZTP_CONSOLE
    return ZTP_CONSOLE


@dataclass(frozen=True)
class OnboardPlan:
    """Everything the wizard would create, and every reason it may not.

    Frozen, and `onboardable` is computed. :func:`build_plan` is the only
    constructor and always validates.
    """

    hostname: str
    platform: str
    list_name: str
    #: ``local`` or ``netbox``. Two quite different flows, and the difference
    #: is carried rather than smoothed over: on a NetBox-sourced list identity
    #: is read-only and the device arrives on the next refresh, so the wizard
    #: must not pretend it wrote one.
    source_kind: str = "local"

    #: The address the MANAGER reaches this device on, and where it goes.
    #:
    #: **Not the platform's own management interface** -- see the two-namespace
    #: note in `bootstrap_config`. `mgmt_ip` was collected and displayed long
    #: before anything emitted it into a config: the refusal below ("no
    #: management address -- the device would be created and unreachable")
    #: has been correct since 4C.1, while the generator produced a config
    #: that could not use the value. **The refusal existed; the fulfilment
    #: did not.**
    mgmt_ip: str = ""
    mgmt_mask: str = ""

    #: Where the management address COMES FROM: ``static`` or ``dhcp``.
    #:
    #: **A source, never an "address optional" flag.** `render_bootstrap()`
    #: refuses an empty address because the failure it prevents is silent --
    #: the device boots, reports healthy, answers its console, and is
    #: onboardable by nothing. A checkbox turns that refusal into something a
    #: person switches off, after which "I meant DHCP" and "I forgot the
    #: address" look identical from the wizard. Naming the source keeps them
    #: distinct and lets each carry its own preconditions.
    address_source: str = "static"
    #: DHCP only. The reservation is checked against Kea **at plan time**.
    mgmt_mac: str = ""
    #: The device's ROLE (C225), asked: router, switch or firewall. It was
    #: `"router"` for every device, a switch included. `role_problem` is why
    #: it cannot be recorded, computed at plan time with the network's own
    #: suggestion, and a blocking reason.
    role: str = ""
    role_problem: str = ""
    #: C2625: why the target's address is an observe-only device's (its primary IPv4 or IPv6,
    #: or out-of-band address), naming the device and the mark; "" when it is no observe
    #: device's. Judged by the address, never by the name: an observe device renamed in NetBox
    #: is still the device at that address.
    observe_problem: str = ""
    #: What Kea said: ``reserved`` / ``not_reserved`` / ``unknown``.
    reservation_state: str = ""
    reservation_address: str = ""
    reservation_source: str = ""
    reservation_error: str = ""
    #: ZTP only (P.6). What `ztp.plan_check()` found at plan time: the
    #: config server (D3, derived), the subnet the reservation will land in,
    #: and every reason not to write it (D4, conflicts, not configured).
    ztp_server: str = ""
    ztp_subnet_id: object = None
    ztp_reasons: tuple = field(default_factory=tuple)
    ztp_dns_measured_at: float = 0.0
    #: C1346: the relay a device behind one is reached through (``"<device> <iface>
    #: (<address>)"``, from committed intent), empty on the subnet this host is on; and option
    #: 3 as the reservation will carry it (the relay's own address, only when the person chose
    #: to offer it, D4 restated), empty by default. Both are in the summary, so in the hash.
    ztp_relay: str = ""
    ztp_router: str = ""
    #: C1460: the relayed ZTP subnet this Create ADDS for the device's link, when no Kea subnet
    #: holds its address (`ztp.plan_check`'s ``subnet_to_add``: prefix, pool, relay, id, the
    #: writer's values and hash); empty when the subnet exists. Stated in the summary, so in
    #: the hash; applied by the reserve step before the reservation.
    ztp_subnet_add: dict = field(default_factory=dict)
    #: Chosen, never defaulted -- the first interface may be the environment's own.
    manager_interface: str = ""
    #: Omitted unless the manager is on another subnet. See
    #: `manager_interface_lines()` for why that is a conditional and not a
    #: property of bootstrap configs.
    manager_gateway: str = ""
    #: C1439: Gateway was left blank behind a relay, so it is the relay's own address, derived
    #: from the subnet's relay; the review says so.
    manager_gateway_derived: bool = False

    #: The DNS domain the bootstrap config sets. A `build_plan()` argument
    #: the plan did not carry — which made the artefact un-re-renderable,
    #: because a re-render defaulting to a domain would produce a different
    #: config from the one the node booted whenever a caller passed anything
    #: else. Carried now, and committed with the other bootstrap parameters.
    domain: str = ""

    #: The startup config the new node boots from. Rendered here so the
    #: review step shows what will be created, not a description of it.
    bootstrap_config: str = ""

    #: Where the credential came from, per the existing resolution order.
    #: Displayed, because `_cred_source` exists so the origin is visible.
    cred_source: str = ""

    #: What would be created in NetBox. **Phase 1 creates nothing there**,
    #: so this is only ever the empty tuple on this path; it is kept because
    #: `unmet_preconditions()` still reads it to decide whether the write
    #: gate is relevant, and a caller that does plan NetBox objects can pass
    #: one. The review screen no longer shows a count derived from it — it
    #: showed 0 while three objects were created.
    netbox_plan: tuple = field(default_factory=tuple)

    #: The device's initial committed intent.
    host_vars: dict = field(default_factory=dict)

    template: str = ""
    template_approved: bool = False

    #: Collisions, as found. Each is fatal; both are reported. A name NetBox holds as a
    #: PLANNED record is not a collision (C676): that record is the device's.
    name_taken_in_manifest: bool = False
    name_taken_in_netbox: bool = False

    #: NetBox's record of this name, as the environment read found it (C676,
    #: `device_environment._record`), and the platform slug the form chose, compared with it.
    netbox_record: dict = field(default_factory=dict)
    platform_slug: str = ""

    #: Lines of `bootstrap_config` an IOS CLI cannot accept.
    unsendable: tuple = field(default_factory=tuple)

    #: The render refused outright. **Kept apart from `unsendable`**, which
    #: it used to be folded into: "3 lines contain characters an IOS CLI
    #: cannot accept" is a precise, checkable claim, and reporting a missing
    #: netmask under it told the operator to go looking for an em dash.
    #: Found by reading the refusals this step's own change produced.
    render_error: str = ""

    #: The platform's own management port the render was given (the form's Platform
    #: management port), and what the device's environment owned when it rendered
    #: (`device_environment`, C663 step 3): both recorded with the bootstrap parameters, so
    #: a re-render is byte-identical. A device NetBox holds as Planned brings its environment
    #: (C676); one NetBox does not hold has none, said by its source.
    platform_mgmt_interface: str = ""
    environment: dict = field(default_factory=dict)

    #: Why the syslog block (NSOT_PLAN P.1) could not be built. Onboarding
    #: gives every device the whole block as part of its baseline intent, so a
    #: device that would arrive without it is refused rather than onboarded
    #: silent -- which is how r6 came to have no logging at all.
    syslog_error: str = ""

    #: Set when the stores could not be consulted. **Not** the same as "no
    #: collision": a check that could not run has not passed.
    unchecked: tuple = field(default_factory=tuple)

    #: Preconditions the RUN needs and the plan can already see are missing.
    #:
    #: **Found at plan time, never mid-run.** The review screen promises
    #: *"nothing has been created yet"*; discovering that NetBox writes are
    #: disabled after the credential has been bound breaks that promise, and
    #: a run that stops halfway is a partial state the operator did not
    #: agree to. Anything the run requires is checked before anything is
    #: offered.
    unmet_preconditions: tuple = field(default_factory=tuple)

    # ── the gate ────────────────────────────────────────────────────────────

    @property
    def blocking_reasons(self) -> list:
        """Why this device may not be onboarded. Empty means it may.

        Every reason, every time. The wizard runs once per device, so a run
        that surfaces three problems is worth three runs that surface one.
        """
        reasons = []

        if self.role_problem:
            reasons.append(self.role_problem)
        if self.observe_problem:
            reasons.append(self.observe_problem)

        if not _NAME.match(self.hostname or ""):
            reasons.append(
                f"{self.hostname!r} is not a usable device name — it must "
                "start with a letter and contain only letters, digits, dot, "
                "dash or underscore")

        # The lookup is on a DIALECT. A slug reaching here would miss and
        # return None, which in a gate reads as "allowed" -- measured once,
        # in `/onboard/platforms`. `build_plan` asserts the namespace at the
        # boundary so it cannot happen silently again.
        blocked = BLOCKED_PENDING_MEASUREMENT.get(self.platform)
        if blocked:
            reasons.append(f"platform '{self.platform}' cannot be onboarded: "
                           + blocked)
        elif not self.platform:
            reasons.append("no platform selected — the bootstrap config, the "
                           "template and the transport all depend on it")

        # Both, not the first. A name free in NetBox and taken in the manifest
        # is a different problem from the reverse, and an operator who is told
        # only one of them fixes one and runs again.
        if self.name_taken_in_manifest:
            reasons.append(f"'{self.hostname}' already has an identity in this "
                           "list's manifest")
        reasons.extend(self.netbox_problems)

        if self.address_source == _ztp_console():
            # OUT-OF-BAND (CONSOLE), STATIC (C1592; the operator, 2026-10-23): no Kea at all.
            # The console kick-start types the address, mask and gateway, and copies the
            # bootstrap from the config server the plan derives (`ztp_reasons` says why not).
            if not self.mgmt_ip:
                reasons.append("no management address: an out-of-band (console) onboarding "
                               "types the planned STATIC address")
            if not self.mgmt_mask:
                reasons.append(
                    f"no network mask for {self.mgmt_ip or 'the address'}: an out-of-band "
                    "(console) onboarding types the STATIC address and mask, and a "
                    "/24 assumption is how a tool works in exactly one lab")
            if not self.manager_gateway:
                reasons.append(
                    "no gateway: an out-of-band (console) onboarding types `ip default-gateway` "
                    "with the static address, so the gateway (the relay's own address "
                    "on the device's link) is part of the plan")
            reasons.extend(self.ztp_reasons)
        elif self.address_source == "ztp":
            # P.6. The tool WRITES this reservation, so the MAC and the
            # address are the operator's to state, and every reason the write
            # would refuse is found here, before anything is created.
            if not self.mgmt_mac:
                reasons.append(
                    "no MAC address — a ZTP device is reserved by its MAC, and "
                    "the MAC must be known before its first boot")
            if not self.reservation_address:
                reasons.append(
                    "no address to reserve — a ZTP device fetches its config "
                    "from the address the tool reserves for it")
            reasons.extend(self.ztp_reasons)
        elif self.address_source == "dhcp":
            # A PRECONDITION, not an acceptance item. A dynamic lease is
            # correct on the day it is recorded and wrong at some renewal
            # nothing is watching: the manifest, the CSV and NetBox would all
            # agree with each other and all disagree with the device. That is
            # the two-stores-disagreeing shape with a clock attached, and the
            # tool has no watcher for it.
            if not self.mgmt_mac:
                reasons.append(
                    "no MAC address — a DHCP device is identified to Kea by "
                    "its MAC, and without one the reservation cannot be "
                    "checked")
            elif self.reservation_state == "not_reserved":
                reasons.append(
                    f"Kea has no host reservation for {self.mgmt_mac}. A "
                    "dynamic lease would move at a renewal and the record "
                    "here would not — add a reservation and re-plan")
            elif self.reservation_state != "reserved":
                # A check that did not run has not passed.
                reasons.append(
                    "Kea could not be asked whether "
                    f"{self.mgmt_mac} has a reservation"
                    + (f" ({self.reservation_error})" if self.reservation_error
                       else "")
                    + " — refusing rather than assuming, because an unchecked "
                      "precondition and a met one look the same afterwards")
        elif self.address_source != "static":
            reasons.append(f"address source {self.address_source!r} is not one "
                           f"of static, dhcp, ztp or {_ztp_console()}")
        elif not self.mgmt_ip:
            reasons.append("no management address — the device would be "
                           "created and unreachable")
        elif not self.mgmt_mask:
            reasons.append(f"no network mask for {self.mgmt_ip} — a /24 "
                           "assumption is how a tool works in exactly one lab")

        # Never defaulted, and refused separately from the address so the
        # operator is told which half is missing. The first interface may be
        # one the device's environment owns, and a management address landing
        # there is the failure 4C.8 exists to prevent.
        if (self.mgmt_ip or self.address_source in ("dhcp",) + _ztp_sources()) \
                and not self.manager_interface:
            reasons.append(
                "no interface chosen for the management address — it cannot "
                "be defaulted, because the device's environment may own the "
                "first interface and a guess is a silent one")

        if not (self.domain or "").strip():
            # C979: no default domain (it was the lab's own); the form requires one, and SSH
            # keys need it, so a plan without one is refused by name, never given one.
            reasons.append("no DNS domain was given: the bootstrap config names one, and "
                           "the device's SSH keys need it")

        if self.render_error:
            reasons.append("the bootstrap config could not be rendered: "
                           + self.render_error)

        if self.syslog_error:
            reasons.append("the syslog block cannot be built: "
                           + self.syslog_error)

        if self.unsendable:
            reasons.append(
                f"{W.counted(len(self.unsendable), 'line')} of the bootstrap config "
                "contain characters an IOS CLI cannot accept: "
                + "; ".join(self.unsendable[:2])
                + ("…" if len(self.unsendable) > 2 else ""))

        # Preconditions, named individually. "The run would fail" is not
        # actionable; "NetBox writes are disabled" is.
        reasons.extend(self.unmet_preconditions)

        # A check that could not run has not passed. Reported as its own
        # refusal rather than folded into the collision flags, because
        # "NetBox says no such device" and "NetBox could not be reached" are
        # different facts and only one of them is evidence.
        for what in self.unchecked:
            reasons.append(f"could not verify {what} — a check that did not "
                           "run has not passed")

        return reasons

    @property
    def planned_record(self) -> bool:
        """NetBox holds this name as a Planned record: onboarding reads it (C676)."""
        return self.netbox_record.get("status") == "planned"

    @property
    def planned_netbox_id(self):
        """The id of the Planned record this plan read, or None (C1598): kept in the plan, so in
        its fingerprint, and in the manifest entry Create writes, so Abandon, Retire and Verify
        find the record by its id, never by its name (C1342)."""
        got = self.netbox_record.get("id") if self.planned_record else None
        return got if isinstance(got, int) and not isinstance(got, bool) and got > 0 else None

    @property
    def netbox_note(self) -> str:
        """What phase 1 and phase 2 do in NetBox, for the review screen."""
        rec = self.netbox_record
        if not self.planned_record:
            # NOT a count of what phase 1 creates: phase 1 creates nothing in NetBox.
            return ("nothing — the NetBox record is created in phase 2, from the device's "
                    "first capture")
        tags = ", ".join(rec.get("tags") or []) or "none"
        context = ("its config context gives the environment's own lines"
                   if self.environment.get("injects_user") or self.environment.get("owns_ssh")
                   else "no environment-owned lines in its config context")
        mgmt = ", ".join(self.environment.get("management_interfaces") or []) or "none"
        return (f"reads NetBox's Planned record {self.hostname} (id {rec.get('id')}, site "
                f"{rec.get('site') or 'none'}, role {rec.get('role_name') or 'none'}, platform "
                f"{rec.get('platform') or 'none'}, tags {tags}; {context}; management-only "
                f"interfaces {mgmt}). Nothing is written in phase 1; phase 2 updates this record "
                "from the device's first capture, never its status, role, platform or tags")

    @property
    def netbox_problems(self) -> list:
        """Why NetBox's record of this name refuses the plan (C676, the operator, 2026-10-11).

        A Planned record is the device's: onboarding reads it, its tags, platform, role and
        config context with it. Any other status is refused, naming it and where to change
        it. A Planned record that names a platform, or a role whose `mercury_kind` is set,
        must agree with the form, both named: NetBox owns them, and phase 2 never writes them.
        """
        rec, h = self.netbox_record, self.hostname
        if not rec:
            # The name check found something the environment read did not (a device holding
            # this name as its address, say): the old refusal stands.
            return [f"'{h}' already exists in NetBox"] if self.name_taken_in_netbox else []
        if not self.planned_record:
            return [f"'{h}' already exists in NetBox with status {rec.get('status_label')} "
                    f"(id {rec.get('id')}): only a Planned record is onboarded. Set its status "
                    f"to Planned in NetBox (the device's Edit, Status: {rec.get('url')}), or "
                    "choose another name"]
        out = []
        if rec.get("platform") and self.platform_slug and rec["platform"] != self.platform_slug:
            out.append(f"NetBox's Planned record of '{h}' names platform {rec['platform']}; "
                       f"the form chose {self.platform_slug}: NetBox owns the platform, so "
                       "choose its platform here or change it in NetBox")
        if rec.get("role_kind") and self.role and rec["role_kind"] != self.role:
            out.append(f"NetBox's Planned record of '{h}' has role {rec.get('role_name')}, a "
                       f"{rec['role_kind']}; the form chose {self.role}: NetBox owns the role, "
                       "so choose its kind here or change the role in NetBox")
        return out

    @property
    def advisories(self) -> list:
        """True, useful, and **not** reasons to refuse.

        Template state used to be two blocking reasons here, and it was
        keyed on the wrong property. The artefact this path emits is
        `render_bootstrap()`'s output; `templates/` has no part in producing
        it, and no step in `run_onboarding` reads `self.template` at all.
        That is the Phase 3c rule generalised -- gate on what the artefact
        actually depends on.

        **Measured: the gate could not be satisfied by any first device.**
        `approval.approve()` refuses an empty device set ("nothing to
        validate it against", correctly -- that is the assertion-over-an-
        empty-set failure). So a fresh list cannot approve a template,
        cannot therefore onboard, and cannot therefore acquire the device
        the approval needs. **The onboarding wizard could not onboard the
        first device of a network.**

        What the old gate protected is already checked where it belongs: the
        deploy path validates approval on every plan, per device, with the
        offending lines named. Checking it here was early, duplicated, and
        blocking on something the operator can fix afterwards.

        So it is said rather than enforced -- and said as a **next step**,
        naming what to do and why it cannot be done yet. A warning about
        nothing trains the reader to skip warnings.
        """
        notes = []
        rec = self.netbox_record
        if self.planned_record and not rec.get("platform"):
            notes.append(f"NetBox's Planned record of '{self.hostname}' names no platform: "
                         f"the form's {self.platform_slug or self.platform} is rendered, and "
                         "NetBox keeps none until a person sets it there (onboarding never "
                         "writes a record's platform).")
        if self.planned_record and rec.get("role_name") and not rec.get("role_kind"):
            notes.append(f"NetBox's role {rec['role_name']} has no mercury_kind, so the form's "
                         f"{self.role or 'role'} stands: set the role's kind in NetBox so "
                         "they are compared.")
        if not self.platform:
            return notes

        if not self.template:
            notes.append(
                f"No template is bound for platform '{self.platform}' in "
                f"list '{self.list_name}'. Onboarding is unaffected — the "
                f"startup config below comes from the bootstrap generator, "
                f"not from a template — but you will not be able to deploy "
                f"to this device until one is bound and approved.")
        elif not self.template_approved:
            notes.append(
                f"You cannot deploy to this device until "
                f"'{self.template}' is approved for list "
                f"'{self.list_name}', which needs a captured device to "
                f"validate against. Onboard this device, capture its "
                f"config, then approve the template on the Templates tab. "
                f"Approval does not carry between lists: it is keyed on the "
                f"template hash plus the bound device set in this repo.")
        return notes

    @property
    def onboardable(self) -> bool:
        """Computed. There is no field to set and no way to override."""
        return not self.blocking_reasons

    @property
    def writes_devices_csv(self) -> bool:
        """**False. Onboarding never writes the inventory row.**

        It used to return ``source_kind == "local"`` and the review screen
        showed *"Writes devices.csv: yes"* — while **no step wrote one**. A
        successful run produced a device committed to git, created in
        NetBox, and absent from every inventory.

        The row is written by `promote_device()`, when the tool has reached
        the device. That is not a smaller claim, it is the model: a device
        in the inventory is one the program will poll, back up, drift-check
        and offer in bulk ops, and one that has never answered would read as
        unreachable in nine places and mean nothing in any of them.

        Kept as a property rather than deleted because the review screen has
        to say something here, and *"after it answers"* is the sentence that
        is true.
        """
        return False

    @property
    def inventory_note(self) -> str:
        """What the review step says where the CSV claim used to be."""
        if self.source_kind != "local":
            return ("identity is read-only on a NetBox list — the device "
                    "arrives on the next refresh")
        return "after it answers — promotion adds the row, not onboarding"

    @property
    def address_claim(self) -> str:
        """The address line for the review screen, as a **checkable** claim."""
        if self.address_source == _ztp_console():
            iface = self.manager_interface or "(no interface)"
            return (f"Out-of-band (console), STATIC: {self.mgmt_ip or '(no address)'} "
                    f"{self.mgmt_mask or '(no mask)'} on {iface}, default gateway "
                    f"{self.manager_gateway or '(none)'}"
                    + (f" (the relay {self.ztp_relay})" if self.ztp_relay else "")
                    + ". No Kea subnet or reservation: the console kick-start types the "
                    f"address and copies {self.hostname}.cfg from the responder at "
                    f"{self.ztp_server or '(no server)'}, which serves it to that address "
                    "only while the kick-start holds the device; the device never asks DHCP"
                    + (" (the reasons it cannot be onboarded yet are above)"
                       if self.ztp_reasons or not self.ztp_server else ""))
        if self.address_source == "ztp":
            if self.ztp_reasons or not self.ztp_server:
                return (f"ZTP: a Kea reservation {self.mgmt_mac or '(no MAC)'} → "
                        f"{self.reservation_address or '(no address)'} would be "
                        "written, and it cannot be yet (the reasons are above)")
            if self.ztp_relay:
                add = self.ztp_subnet_add or {}
                adds = (f"ADDS Kea subnet {add.get('id')} ({add.get('prefix')}) for the "
                        f"device's link, relayed by {add.get('relay')}, with no pool (its "
                        "reservation its only address), declared for ZTP with no "
                        "gateway or DNS option (the "
                        "link derived from committed intent; Retire removes it with this device "
                        "once nothing else is in it), then " if add else "")
                return (f"ZTP behind the relay {self.ztp_relay}: this onboarding {adds}WRITES "
                        f"Kea reservation {self.mgmt_mac} → {self.reservation_address} in the "
                        f"relayed subnet {self.ztp_subnet_id}"
                        + (f", offering option 3 (routers) {self.ztp_router}, the relay's own "
                           "address" if self.ztp_router else ", with no option 3")
                        + (f"; its bootstrap config routes back through {self.manager_gateway}"
                           + (" (Gateway left blank: the relay's own address)"
                              if self.manager_gateway_derived else "")
                           if self.manager_gateway else "")
                        + f", and the device fetches {self.hostname}.cfg by TFTP from "
                        f"{self.ztp_server}, the relay's helper target. Checked a moment ago: "
                        "no resolver option reaches it, this host routes back to it, and "
                        "nothing the relay forwards DNS to answered (D4)")
            return (f"ZTP: this onboarding WRITES Kea reservation {self.mgmt_mac} → "
                    f"{self.reservation_address} in subnet {self.ztp_subnet_id}, "
                    f"and the device fetches {self.hostname}.cfg by TFTP from "
                    f"{self.ztp_server}. Checked a moment ago: no route or "
                    "resolver option reaches it, and nothing on the segment "
                    "answered DNS (D4)")
        if self.address_source != "dhcp":
            return (f"{self.mgmt_ip} {self.mgmt_mask}".strip()
                    or "no address given")
        if self.reservation_state == "reserved":
            where = (f" (from Kea's {self.reservation_source})"
                     if self.reservation_source else "")
            address = self.reservation_address or "an address Kea did not name"
            return (f"assigned by Kea reservation {self.mgmt_mac} → "
                    f"{address}{where}")
        if self.reservation_state == "not_reserved":
            return (f"DHCP, and Kea has NO reservation for {self.mgmt_mac} — "
                    "a dynamic lease moves and this record would not")
        return (f"DHCP, and Kea could not be asked about {self.mgmt_mac}"
                + (f" ({self.reservation_error})" if self.reservation_error
                   else "")
                + " — unchecked, not confirmed")

    @property
    def summary(self) -> dict:
        """What the review step shows. No secrets, by construction."""
        return {
            "hostname":       self.hostname,
            "platform":       self.platform,
            "list":           self.list_name,
            "source_kind":    self.source_kind,
            "mgmt_ip":        self.mgmt_ip,
            # Shown alongside the address, because an address on its own
            # and an address with a mask and an interface are different
            # claims -- and only the second is a config a device can boot.
            "mgmt_mask":         self.mgmt_mask,
            "address_source":    self.address_source,
            "mgmt_mac":          self.mgmt_mac,
            "reservation_state": self.reservation_state,
            # WHAT THE REVIEW SCREEN SAYS WHERE THE ADDRESS WOULD BE.
            #
            # "assigned by DHCP" is a claim this tool cannot check -- it is a
            # statement about what will happen later, and nothing here would
            # notice if it did not. "assigned by Kea reservation <mac> ->
            # <address>" is a claim it checked a moment ago against Kea, and
            # the address is the one the device will actually get.
            #
            # The honest version is the checkable one, and when the check
            # could not run the screen says THAT rather than falling back to
            # the unfalsifiable sentence.
            "address_claim":     self.address_claim,
            "manager_interface": self.manager_interface,
            "manager_gateway":   self.manager_gateway,
            "role":              self.role,
            "reservation_address": self.reservation_address,
            "ztp_server":        self.ztp_server,
            "ztp_subnet_id":     self.ztp_subnet_id,
            "ztp_relay":         self.ztp_relay,
            "ztp_router":        self.ztp_router,
            "cred_source":    self.cred_source,
            "template":       self.template,
            # NOT a count of what phase 1 creates: phase 1 creates nothing
            # in NetBox. `netbox_plan` was a tuple the route never filled, so
            # this always read 0 — displayed on a review screen, next to
            # three objects that had in fact been created. The `next_ts`
            # shape, on the panel whose job is to say what will happen.
            "netbox_note": self.netbox_note,
            # C1598: the Planned record's id, in the summary so in the fingerprint Create is
            # bound to, and written to the manifest entry by the commit step.
            "netbox_id":      self.planned_netbox_id,
            "writes_csv":     self.writes_devices_csv,
            "inventory_note": self.inventory_note,
            "onboardable":    self.onboardable,
            "blocking_reasons": self.blocking_reasons,
            # Separate key, never merged into the list above: a renderer that
            # concatenated them would make an advisory look like a refusal,
            # and one day make a refusal look like an advisory.
            "advisories":     self.advisories,
        }


def _name_in_manifest(repo: str, hostname: str):
    """``(taken, checked)``. A lookup that raised has not answered."""
    try:
        from modules.nsot import manifest as _m

        return bool(_m.find_by_name(repo, hostname)[1]), True
    except Exception as exc:                   # noqa: BLE001
        log.error("onboard: manifest lookup failed for %r: %s", hostname, exc)
        return False, False


def _name_in_netbox(hostname: str):
    """``(taken, checked)``. Same contract, and the same reason for it."""
    from modules.integrations import get_integration

    try:
        client = get_integration("netbox")
        if client is None or not client.is_configured():
            # Not configured is a decision, not a failure: a local list can
            # be onboarded without NetBox at all. Reported as checked, since
            # there is no NetBox for the name to collide in.
            return False, True
    except Exception as exc:                   # noqa: BLE001
        log.error("onboard: could not reach the NetBox client: %s", exc)
        return False, False

    try:
        from modules.netbox_client import netbox_get_device

        # `netbox_get_device` returns `{"ok": False, "error": …}` for both
        # "no such device" and "NetBox is unreachable". They are different
        # facts and only one of them is evidence, so the error text decides:
        # anything that is not a clean not-found leaves the check UNRUN.
        hit = netbox_get_device(hostname) or {}
        if hit.get("ok"):
            return True, True
        error = (hit.get("error") or "").lower()
        if "not found" in error or "no device" in error:
            return False, True
        log.error("onboard: NetBox name check for %r did not answer: %s",
                  hostname, hit.get("error", "no error given"))
        return False, False
    except Exception as exc:                   # noqa: BLE001
        log.error("onboard: NetBox name check failed for %r: %s", hostname, exc)
        return False, False


def _reservation(mac: str, kea=None) -> dict:
    """Ask Kea whether *mac* has a host reservation. **Never raises.**

    An exception, an unconfigured client and an unreachable one all come back
    as `unknown`, which `blocking_reasons` treats as a refusal -- *a check
    that did not run has not passed*, and the alternative is a device
    onboarded against a lease that moves.
    """
    try:
        if kea is None:
            from modules.integrations.kea import KeaIntegration

            kea = KeaIntegration()
        return kea.reservation_for(mac)
    except Exception as exc:                   # noqa: BLE001
        log.warning("onboard: reservation lookup failed for %s: %s", mac, exc)
        return {"state": "unknown", "address": "", "source": "",
                "error": f"{type(exc).__name__}: {exc}"}


def _ztp_check(mac: str, address: str, kea, check=None, list_name: str = "",
               hostname: str = "") -> dict:
    """`ztp.plan_check()`, **never raising**: an exception is a reason, and a
    check that did not run has not passed. Asked of *list_name*'s Kea owner, the Kea
    the reserve step writes (C1235). *hostname* (C1460) lets the check plan the link's subnet
    Add device would add when no Kea subnet holds *address*; given to a check that takes it."""
    import inspect

    try:
        if check is None:
            from modules.nsot.ztp import plan_check as check
        params = inspect.signature(check).parameters
        named = "hostname" in params or any(p.kind == p.VAR_KEYWORD for p in params.values())
        return check(mac, address, kea=kea, list_name=list_name,
                     **({"hostname": hostname} if hostname and named else {}))
    except Exception as exc:                   # noqa: BLE001
        log.warning("onboard: the ZTP check failed for %s: %s", mac, exc)
        return {"ok": False, "reasons": [f"the ZTP check could not run: "
                                         f"{type(exc).__name__}: {exc}"],
                "server": "", "subnet_id": None, "dns": {}}


def gateway_route(source: str, role: str) -> bool:
    """Whether a bootstrap with a gateway also routes ``0.0.0.0/0`` to it (C1349's
    ``ip route``), or carries ``ip default-gateway`` alone. Always routes: the out-of-band
    STATIC path's switch carried the default gateway alone (the operator, 2026-10-23) until a
    blank vIOS-L2 was measured routing (2026-10-23, C1606: "Gateway of last resort is not
    set"), which ignores its default gateway; the operator then chose both lines, C1349's
    switch rule, whatever the switch runs. Recorded with the bootstrap parameters, so a
    re-render is the same: a record made before carries ``False`` and re-renders as it was.
    `commit_step` records no ``True`` (its absence routes) and routes the out-of-band intent
    unconditionally (C1644): an answer of ``False`` again needs both back."""
    del source, role
    return True


def _console_check(address: str, gateway: str, check=None) -> dict:
    """`ztp_relayed.console_plan()` for an out-of-band (console) plan, **never raising**: an
    exception is a reason, and a check that did not run has not passed. *check* stands in for it
    (a test's)."""
    try:
        if check is None:
            from modules.nsot.ztp_relayed import console_plan as check
        return check(address, gateway)
    except Exception as exc:                   # noqa: BLE001
        log.warning("onboard: the out-of-band check failed for %s: %s", address, exc)
        return {"relay": {}, "server": "", "reasons": [
            f"the out-of-band check could not run: {type(exc).__name__}: {exc}"]}


#: The ZTP card's option-3 choice (C1346, D4 restated 2026-10-19): "" offers no option 3 (D4 as
#: decided, the default until the relayed proof measures that AutoInstall needs it); "relay"
#: offers the relay's own address, on a relayed ZTP subnet only.
ZTP_ROUTER_CHOICES = ("", "relay")


def ztp_relayed_choice(check: dict, choice: str, gateway: str) -> dict:
    """What a ZTP plan's relay means for it: ``{"relay": words, "router": option 3 or "",
    "reasons": [...]}``. On a relayed ZTP subnet (``check["relayed"]``):

    - option 3 is the relay's own address when *choice* is ``relay``, and absent otherwise;
    - the bootstrap config's gateway must be the relay's own address: this host is not on the
      device's subnet, and the relay is the device's one neighbour toward it, so a config with
      no route back (or another next hop) boots a device this host cannot reach. Left blank,
      it is the relay's own address (``"gateway"``), derived, never asked twice (C1439);
      another address is refused.

    On the subnet this host is on, *choice* ``relay`` is refused (D4 as decided: no option 3).
    Every refusal names what was asked and what it may be."""
    out = {"relay": "", "router": "", "reasons": [], "gateway": ""}
    choice = (choice or "").strip().lower()
    if choice not in ZTP_ROUTER_CHOICES:
        out["reasons"].append(f"option 3 choice {choice!r} is not one of: none, relay")
        return out
    relay = (check or {}).get("relay") or {}
    if not (check or {}).get("relayed"):
        unchecked = (check or {}).get("unchecked")
        if choice == "relay" and unchecked:
            # C1589: the subnet was never read; its relay is not known either way.
            out["reasons"].append(
                f"option 3 (routers) is not checked until {unchecked} is known: whether the "
                "device's subnet is relayed is read from it"
                + (" (an out-of-band onboarding's console survey reads the MAC)"
                   if unchecked == "the MAC" else ""))
        elif choice == "relay" and (check or {}).get("subnet_id") is None:
            out["reasons"].append(
                "option 3 (routers) is offered only on a relayed ZTP subnet, and no Kea subnet "
                "was found holding the address, so whether it is relayed is not known: "
                + "; ".join((check or {}).get("reasons") or ["the check gave no reason"]))
        elif choice == "relay":
            out["reasons"].append(
                "option 3 (routers) is offered only on a relayed ZTP subnet, as the relay's own "
                f"address; subnet {(check or {}).get('subnet_id')} is one this host is on, "
                "where a ZTP reservation carries no route option (D4)")
        return out
    if not relay.get("address"):
        return out                         # the check's own reasons say why there is no relay
    out["relay"] = f"{relay.get('device')} {relay.get('iface')} ({relay['address']})"
    if choice == "relay":
        out["router"] = relay["address"]
    given = (gateway or "").strip()
    if not given:
        out["gateway"] = relay["address"]
    elif given != relay["address"]:
        out["reasons"].append(
            f"the gateway {given} is not the relay's own address {relay['address']} "
            f"({out['relay']}): the relay is the device's one neighbour toward this host")
    return out


def plan_shown(plan: OnboardPlan) -> str:
    """What a Create's preview showed, canonically: the plan's summary and its intent (the
    secret reaches neither, so the placeholder preview and the real build agree)."""
    import json

    return json.dumps({"summary": plan.summary, "host_vars": plan.host_vars},
                      sort_keys=True, default=str)


def plan_fingerprint(shown: str) -> str:
    import hashlib

    return hashlib.sha256(shown.encode()).hexdigest()


def plan_moved(previewed: str, fingerprint: str, plan: OnboardPlan) -> str:
    """Why a Create bound to *fingerprint* may not run on *plan*, rebuilt now, or ``""``.

    The preview's canonical text rides back beside its fingerprint so a refusal can NAME what
    moved; the fingerprint is the binding, so text that does not hash to it is refused."""
    import json

    if not fingerprint:
        return ("Create confirms what its preview showed, and no preview fingerprint was "
                "sent: preview first")
    if plan_fingerprint(previewed or "") != fingerprint:
        return (f"the preview sent back does not hash to its fingerprint ({fingerprint[:12]}): "
                f"preview again")
    now = plan_shown(plan)
    if now == previewed:
        return ""
    was, got = json.loads(previewed), json.loads(now)
    moved = []
    for part in ("summary", "host_vars"):
        a, b = was.get(part) or {}, got.get(part) or {}
        for k in sorted(set(a) | set(b)):
            if a.get(k) != b.get(k):
                moved.append(f"{part}.{k}: previewed {a.get(k)!r}, now {b.get(k)!r}"
                             if part == "summary" else f"intent {k}")
    return ("the plan moved since your preview (previewed " + fingerprint[:12] + ", now "
            + plan_fingerprint(now)[:12] + "): " + "; ".join(moved) + ". Preview again")


def build_plan(hostname: str, platform: str, list_name: str, *,
               mgmt_ip: str = "", source_kind: str = "local",
               secret: str = "", domain: str = "",
               mgmt_interface: str = "", host_vars: dict = None,
               netbox_plan=(), cred_source: str = "",
               mgmt_mask: str = "", manager_interface: str = "",
               manager_gateway: str = "", address_source: str = "static",
               mgmt_mac: str = "", kea=None, ztp_check=None,
               role: str = "", platform_slug: str = "",
               ztp_router: str = "", console_check=None) -> OnboardPlan:
    """The only constructor. Always validates; never writes anything.

    *secret* is the one-time bootstrap credential (4C.2). It reaches the
    rendered config and nothing else here — this function does not store it,
    and `OnboardPlan` does not carry it, so a plan can be logged or returned
    over HTTP without a redaction step having to remember.
    """
    import os

    from modules.config import get_list_data_dir

    # VALIDATE BEFORE TOUCHING THE FILESYSTEM. A dialect, not a slug and not
    # a Netmiko driver -- refused loudly rather than missing a table lookup
    # and defaulting to "allowed".
    #
    # First, and deliberately: `get_list_data_dir()` calls `os.makedirs()`,
    # so merely resolving the repo path creates a list directory. A refused
    # plan that had already created one would leave a directory for a device
    # that was never onboarded, named after a list that may not exist.
    if platform:
        from modules.nsot.platform import assert_dialect

        assert_dialect(platform, where="build_plan(platform=…)")

    # A DHCP PLAN CARRIES NO STATIC ADDRESS. Not merely unused -- actively
    # harmful, and this is the wrong-device path rather than the cosmetic one.
    #
    # `commit_step` records `plan.mgmt_ip` on the manifest, and
    # `verify_device` starts with `mgmt_ip or entry["mgmt_ip"]` -- so a DHCP
    # plan carrying a stray typed address writes it to the manifest, and
    # verification then finds it, **skips the lease discovery entirely**, and
    # tries to reach that address. Measured: a form showing "DHCP" while still
    # displaying a pre-filled Management IP produced exactly that plan.
    #
    # Dropped here rather than in the route, because `build_plan` is the only
    # constructor and this must hold however the arguments arrive.
    # A ZTP PLAN CARRIES NO STATIC ADDRESS EITHER, for the same reason: the
    # address the operator typed is the one the tool will RESERVE, and it is
    # carried as the reservation, while `mgmt_ip` stays empty until phase 2
    # discovers the lease. The device gets it from Kea like a DHCP device.
    #
    # AN OUT-OF-BAND (CONSOLE) PLAN KEEPS ITS ADDRESS (C1592): the console kick-start types it
    # statically, so it IS the address Verify reaches. It reserves nothing: the static path
    # touches no Kea (the operator, 2026-10-23).
    requested = mgmt_ip if address_source == "ztp" else ""
    if address_source in ("dhcp", "ztp"):
        mgmt_ip, mgmt_mask = "", ""

    repo = os.path.join(get_list_data_dir(list_name), "config_repo")

    in_manifest, manifest_ok = _name_in_manifest(repo, hostname)
    in_netbox, netbox_ok = _name_in_netbox(hostname)

    unchecked = []
    if not manifest_ok:
        unchecked.append("the repository manifest")
    if not netbox_ok:
        unchecked.append("NetBox")

    template, approved = _template_for(repo, hostname, platform)

    # THE RESERVATION IS CHECKED HERE, at plan time, so the refusal reaches
    # the review screen rather than a device that has already been created.
    reservation = {"state": "", "address": "", "source": "", "error": ""}
    if address_source == "dhcp" and mgmt_mac:
        reservation = _reservation(mgmt_mac, kea)
    ztp = {"ok": False, "reasons": [], "server": "", "subnet_id": None, "dns": {}}
    relayed = {"relay": "", "router": "", "reasons": []}
    gateway_derived = False
    if address_source == _ztp_console():
        console = _console_check(mgmt_ip, manager_gateway, console_check)
        ztp = dict(ztp, server=console["server"], reasons=list(console["reasons"]))
        relay = console["relay"]
        relayed["relay"] = (f"{relay.get('device')} {relay.get('iface')} ({relay['address']})"
                            if relay.get("address") else "")
    if address_source == "ztp":
        ztp = _ztp_check(mgmt_mac, requested, kea, ztp_check, list_name, hostname=hostname)
        relayed = ztp_relayed_choice(ztp, ztp_router, manager_gateway)
        if relayed.get("gateway"):
            # C1439: a blank Gateway behind a relay is the relay's own address, derived from
            # the subnet's relay; the summary carries it, so Create's recomputed hash agrees.
            manager_gateway, gateway_derived = relayed["gateway"], True
        ztp = dict(ztp, reasons=list(ztp.get("reasons") or []) + relayed["reasons"])
        reservation = {"state": "to_write" if ztp["ok"] and not relayed["reasons"]
                       else "refused",
                       "address": requested, "source": "this onboarding",
                       "error": ""}

    # THE DEVICE'S ENVIRONMENT, from NetBox (C663 step 3): the interfaces its environment
    # owns and whether that environment injects an account or brings SSH up. Never keyed on
    # the platform. Could not read is a refusal, never "nothing there".
    from modules.nsot.device_environment import NONE, EnvironmentUnreadable
    from modules.nsot.device_environment import read as read_environment
    try:
        environment, environment_error = read_environment(hostname), ""
    except EnvironmentUnreadable as exc:
        environment, environment_error = NONE, str(exc)

    # DHCP emits `ip address dhcp`, so the generator is given no address --
    # and its refusal for a MISSING one still stands for `static`.
    config, unsendable, render_error = _render(
        platform, hostname, secret, domain,
        mgmt_interface, manager_interface=manager_interface,
        # An out-of-band (console) plan renders STATIC (C1592): vIOS-L2 refuses `ip address
        # dhcp` on an SVI, and the copied bootstrap must hold what the kick-start typed.
        manager_address=("dhcp" if address_source in ("dhcp", "ztp") else mgmt_ip),
        manager_mask=("dhcp" if address_source in ("dhcp", "ztp") else mgmt_mask),
        manager_gateway=manager_gateway,
        # A ZTP device boots with no day-0 config from anywhere else, so
        # nothing else generates its SSH key (M4). The re-render in
        # `bootstrap_artifact` applies the same rule, so they stay identical.
        generate_ssh_key=(address_source in _ztp_sources()),
        # Nothing injects a user ahead of a ZTP device's config (C52).
        injects_user=(False if address_source in _ztp_sources() else None),
        environment=environment,
        gateway_route=gateway_route(address_source, role))
    if environment_error:
        config, render_error = "", ("the device's environment could not be read from "
                                    "NetBox: " + environment_error)

    # THE SYSLOG BLOCK IS PART OF THE BASELINE (NSOT_PLAN P.1). Merged into
    # the initial intent, never over an author's own block: a caller that
    # supplied one has decided, and the commit's whole-or-absent rule still
    # judges it.
    host_vars = dict(host_vars or {})
    syslog_block, syslog_error = syslog_baseline(list_name)
    logging_ = dict(host_vars.get("logging") or {})
    if not logging_.get("syslog") and syslog_block:
        logging_.setdefault("settings", [])
        logging_.setdefault("hosts", [])
        logging_["syslog"] = syslog_block
        host_vars["logging"] = logging_
    elif logging_.get("syslog"):
        syslog_error = ""

    return OnboardPlan(
        unmet_preconditions=tuple(unmet_preconditions(netbox_plan)),
        hostname=hostname, platform=platform, list_name=list_name,
        role=(role or "").strip().lower(),
        role_problem=_role_problem(role, list_name, platform),
        observe_problem=_observe_problem(list_name, mgmt_ip, reservation.get("address", "")),
        source_kind=source_kind, mgmt_ip=mgmt_ip, mgmt_mask=mgmt_mask,
        address_source=address_source, mgmt_mac=mgmt_mac,
        reservation_state=reservation["state"],
        reservation_address=reservation["address"],
        reservation_source=reservation["source"],
        reservation_error=reservation["error"],
        ztp_server=ztp["server"], ztp_subnet_id=ztp["subnet_id"],
        ztp_reasons=tuple(ztp["reasons"]),
        ztp_dns_measured_at=float((ztp.get("dns") or {}).get("measured_at") or 0),
        ztp_relay=relayed["relay"], ztp_router=relayed["router"],
        ztp_subnet_add=dict(ztp.get("subnet_to_add") or {}),
        manager_interface=manager_interface, manager_gateway=manager_gateway,
        manager_gateway_derived=gateway_derived,
        domain=domain,
        bootstrap_config=config, cred_source=cred_source,
        netbox_plan=tuple(netbox_plan), host_vars=host_vars,
        syslog_error=syslog_error,
        template=template, template_approved=approved,
        name_taken_in_manifest=in_manifest, name_taken_in_netbox=in_netbox,
        netbox_record=dict(environment.netbox),
        platform_slug=(platform_slug or "").strip(),
        unsendable=tuple(unsendable), unchecked=tuple(unchecked),
        render_error=render_error,
        platform_mgmt_interface=(mgmt_interface or "").strip(),
        environment=environment.record(),
    )


def _observe_problem(list_name: str, *addresses) -> str:
    """C2625: the refusal when the onboarding's management address (static, or the DHCP
    reservation's) is an observe-only device's in *list_name*, by address, never by name."""
    from modules.inventory import management
    return management.observe_at(list_name, [a for a in addresses if a])


def _role_problem(role: str, list_name: str, platform: str) -> str:
    from modules.inventory_edit import role_problem

    return role_problem(role, list_name, platform)


def syslog_baseline(list_name: str) -> tuple:
    """``(block, error)``: the syslog block every onboarded device is given.

    From the network *list_name*'s settings (P.8), through `list_settings.value` so an unset key
    is its default rather than nothing. The block is whole or not at all --
    `hostvars.syslog_block_problems()` is the arbiter, so this cannot build a
    block the commit would then refuse.
    """
    from modules.nsot import hostvars
    from modules.list_settings import value as list_value

    def get(key):
        return list_value(list_name, key)

    host = (get("syslog_host") or "").strip()
    if not host:
        return None, ("syslog_host is not configured -- every onboarded "
                      "device is given the syslog block, and a block with no "
                      "host is silence nobody receives")
    block = {
        "trap": get("syslog_trap_level"),
        "origin_id": get("syslog_origin_id"),
        "source_interface": get("syslog_source_interface"),
        "hosts": [host],
        "heartbeat": int(get("syslog_heartbeat_seconds") or 0),
    }
    problems = hostvars.syslog_block_problems(
        {"logging": {"syslog": block}})
    if problems:
        return None, "; ".join(problems)
    return block, ""


def unmet_preconditions(netbox_plan=()) -> list:
    """What the RUN needs and does not have, checked before anything is offered.

    **The master switch is never flipped as a side effect.** An operation
    that enables NetBox writes because the operator confirmed something else
    is the same defect as a push exceeding its preview: the operator agreed
    to one thing and a second thing happened. `netbox_allow_writes` is a
    persistent decision and stays one — so the wizard *reports* it as a
    blocking reason and the operator turns it on deliberately.

    Checked only when the plan would actually write to NetBox. A local list
    on an installation with no NetBox needs no switch, and a precondition
    that fires when it does not apply is a refusal people learn to ignore.
    """
    unmet = []

    if netbox_plan:
        try:
            from modules.netbox_guard import writes_allowed

            if not writes_allowed():
                unmet.append(
                    "NetBox writes are off for every network (Writes allowed, "
                    "on Settings › Installation › Connections, NetBox "
                    f"connection), and this run would create "
                    f"{W.counted(len(netbox_plan), 'object')}. Turn them on first by confirming an authorised "
                    "NetBox write with writes permitted (Source of truth › NetBox, "
                    "Import into NetBox…, whose confirm can permit them). The wizard will not turn "
                    "them on for you, because a switch flipped as a side effect "
                    "of confirming something else is not a decision anybody "
                    "made.")
        except Exception as exc:               # noqa: BLE001
            log.error("onboard: could not read the NetBox write gate: %s", exc)
            unmet.append("could not read the NetBox write gate — a check that "
                         "did not run has not passed")

    return unmet


def _template_for(repo: str, hostname: str, platform: str):
    """``(template, approved)`` for a platform with no device bound yet.

    Approval is a claim about the **template** (scheme 3, P.5): its closure
    hash and who approved it. So the question is whether the template is
    approved as it stands, which is what `is_approved()` answers. Onboarding
    no longer moves it, because no device is part of the fingerprint.
    """
    if not platform:
        return "", False
    try:
        from modules.nsot import approval, templates_repo

        # `template_for_device` takes a device name and falls back to the
        # platform binding when there is no override — which is exactly this
        # case, since the device does not exist and can have no override. Read
        # rather than assumed: there is no `template_for_platform`.
        template = templates_repo.template_for_device(repo, hostname, platform)
        if not template:
            return "", False
        return template, bool(approval.is_approved(repo, template))
    except Exception as exc:                   # noqa: BLE001
        log.error("onboard: template lookup failed for %r: %s", platform, exc)
        return "", False


def _render(platform: str, hostname: str, secret: str, domain: str,
            mgmt_interface: str, *, manager_interface: str = "",
            manager_address: str = "", manager_mask: str = "",
            manager_gateway: str = "", generate_ssh_key: bool = False,
            injects_user: bool = None, environment=None, gateway_route: bool = True):
    """``(config, unsendable)``. A render that cannot be sent is a refusal.

    **The ASCII guard is the generator's own**, not a second copy here.
    `render_bootstrap()` ends with `assert_sendable()` over the whole
    artefact — comments included, because the line that hung a vIOS boot
    began with `!` — and raises with the command number, the offending
    codepoint and the column. A scanner here would be a worse message for the
    same property, and two producers of the same answer is how they come to
    disagree.

    What this adds is that the failure becomes a **blocking reason** rather
    than an exception reaching the wizard. The bootstrap config is the one
    artefact that reaches a device without a deploy at all — it is typed into
    a console at boot — so it matters that the refusal is visible in the
    review step rather than as a stack trace.
    """
    if not platform or platform in BLOCKED_PENDING_MEASUREMENT:
        return "", (), ""
    try:
        from modules.nsot.bootstrap_config import render_bootstrap
        from modules.nsot.deploy import UnsendableCommand

        config = render_bootstrap(platform, hostname=hostname,
                                  username="admin", secret=secret or "unset",
                                  domain=domain,
                                  mgmt_interface=mgmt_interface,
                                  manager_interface=manager_interface,
                                  manager_address=manager_address,
                                  manager_mask=manager_mask,
                                  manager_gateway=manager_gateway,
                                  generate_ssh_key=generate_ssh_key,
                                  injects_user=injects_user,
                                  environment=environment,
                                  gateway_route=gateway_route)
    except UnsendableCommand as exc:
        # The ONE failure that belongs in `unsendable`, keyed on the type
        # rather than on "the render raised". `assert_sendable` names the
        # command number, the codepoint and the column, and that message is
        # carried through rather than re-implemented.
        log.error("onboard: bootstrap config is unsendable for %r: %s",
                  hostname, exc)
        return "", (str(exc),), ""
    except Exception as exc:                   # noqa: BLE001
        # Everything else. Split out because a missing netmask was being
        # announced as "lines contain characters an IOS CLI cannot accept",
        # which sent the reader looking for an em dash -- and the first
        # version of that split was too coarse the other way, folding the
        # genuine unsendable finding in here too. The exception type is the
        # thing that actually distinguishes them.
        log.error("onboard: bootstrap render failed for %r: %s", hostname, exc)
        return "", (), str(exc)

    return config, (), ""


# ---------------------------------------------------------------------------
# The one-time bootstrap credential
# ---------------------------------------------------------------------------

#: Long enough that guessing is not the attack, short enough to type at a
#: console if the wizard dies and somebody has to. `secrets` rather than
#: `random`: this is the only credential the device has for part of its life.
BOOTSTRAP_LENGTH = 24

#: No shell metacharacters, no quotes, no colon. The value reaches a config
#: file, a console and possibly `router.db` (colon-delimited), and a
#: credential that breaks the file it lives in is not a credential.
_BOOTSTRAP_ALPHABET = ("ABCDEFGHJKLMNPQRSTUVWXYZ"
                       "abcdefghijkmnopqrstuvwxyz"
                       "23456789")


def mint_bootstrap_credential() -> str:
    """A fresh random password for one onboarding run.

    It exists to reach the device once, for its first capture, and is replaced
    by a device-generated type-9 secret before the run finishes. It is never a
    durable credential and is never written to ``devices.csv`` or the
    credential store.

    The alphabet excludes look-alikes (`0O1lI`) because the one time anybody
    reads this value is when something has gone wrong and they are typing it
    into a console.
    """
    import secrets

    return "".join(secrets.choice(_BOOTSTRAP_ALPHABET)
                   for _ in range(BOOTSTRAP_LENGTH))


def stage_bootstrap_credential(repo: str, hostname: str, password: str) -> str:
    """Park the bootstrap credential across the crash window, encrypted.

    **Between the device booting with this value and the rotation replacing
    it, it is the only way in.** If it existed only in memory, a wizard crash
    in that interval would leave a reachable device nobody can log into —
    tolerable for a probe, not for r6.

    That is the *same* window `credential_rotation` already covers, between
    the device accepting a password and the credential store being written.
    So this uses **its** staging rather than a second mechanism: same
    directory, same encryption, same 0700/0600, same recovery path. Two
    mechanisms for one window is how one of them stops being maintained.
    """
    from modules.nsot.credential_rotation import stage_plaintext

    return stage_plaintext(repo, hostname, password)


def staged_bootstrap_credential(repo: str, hostname: str):
    """Recover the bootstrap credential after a crash, or ``None``."""
    from modules.nsot.credential_rotation import staged_plaintext

    return staged_plaintext(repo, hostname)


def clear_bootstrap_credential(repo: str, hostname: str) -> None:
    """Drop it — **only** once rotation has succeeded.

    Clearing it on failure would close the crash window by throwing away the
    thing that makes it survivable.
    """
    from modules.nsot.credential_rotation import clear_staged

    clear_staged(repo, hostname)


def pending_bootstrap_staged(repo: str, hostname: str):
    """Is *hostname*'s staged credential its PENDING onboarding's bootstrap one (C1159)?

    ``{"onboarded_at", "key"}`` when it is, else ``None``. Both are measured from what
    is recorded, never guessed from the file: the manifest has the device pending
    (`onboarded_at` set, `verified_at` not), and the staged value is the one the
    store holds as its device override (`bind_credentials_step` stages and records the
    same value at Create). Verify's rotation stages its NEW password over it before the
    push, so a Verify that died between the push and the record leaves a staged value
    the override is not, and that one is a rotation not recorded (``None``). Never
    raises and never returns a value: an unreadable store answers ``None``, the loud
    reading. The comparison is constant-time, in memory."""
    import hmac

    try:
        from modules import credentials
        from modules.nsot import manifest as _m

        _identity, entry = _m.find_by_name(repo, hostname)
        if not entry or not entry.get("onboarded_at") or entry.get("verified_at"):
            return None
        staged = staged_bootstrap_credential(repo, hostname)
        if not staged:
            return None
        for key in dict.fromkeys([entry.get("mgmt_ip", ""), entry.get("reserved_address", "")]):
            if not key:
                continue
            held = credentials.resolve(key)
            if (held.get("source") == "device-override"
                    and hmac.compare_digest(str(held.get("password") or ""), str(staged))):
                return {"onboarded_at": entry["onboarded_at"], "key": key}
    except Exception as exc:                  # noqa: BLE001
        log.warning("onboard: whether %s's staged credential is its onboarding's could not "
                    "be read (%s); it is read as a rotation's", hostname, type(exc).__name__)
    return None


def finish_bootstrap(repo: str, hostname: str, list_name: str, *,
                     confirmed_fingerprint: str, actor: str = "",
                     actor_kind: str = "", rotate=None,
                     device: dict = None, capture: str = "",
                     record: str = "override") -> dict:
    """Replace the bootstrap credential with a device-generated secret.

    Returns ``{"rotated", "state", "reason", "recoverable"}``.

    **A run whose rotation failed does not report success.** It reports the
    device onboarded and **not rotated**, names why, and says the bootstrap
    credential is still staged and still the way in. That is the `mark_done()`
    rule: an item closed on a failed push is the queue claiming work that did
    not happen, and an operator told "onboarded" walks away from a device
    still holding a throwaway password.

    `confirmed_fingerprint` is passed through rather than invented here: the
    rotation is a device change and its confirm is the wizard's, not this
    function's. A default would be this layer confirming on the operator's
    behalf.

    **`rotation_succeeded()` decides, not a truthiness check.** The rotation
    has five states and two of them mean "the device is rotated and the
    bookkeeping is not finished" — which is a success for the credential and
    a finding for the operator. Reading `result["ok"]` would collapse that,
    and there is no such key.

    The staged value is cleared **only** on success.
    """
    from modules.nsot.credential_rotation import (NOT_STARTED,
                                                  rotation_succeeded)

    if rotate is None:
        from modules.nsot.credential_rotation import rotate

    try:
        # `device`, `capture` and `record` carried through rather than
        # re-derived: this device has no inventory row (promotion writes it,
        # last) and no golden yet (the capture is in hand and is not written
        # until the RW community has been removed from it). `record` defaults
        # to "override" here because every caller of THIS function is
        # onboarding a pending device — the inventory default belongs to
        # `rotate`, whose other callers are rotating inventory devices.
        result = rotate(list_name, hostname,
                        confirmed_fingerprint=confirmed_fingerprint,
                        actor=actor, actor_kind=actor_kind,
                        device=device, capture=capture, record=record,
                        via="onboarding phase 2") or {}
    except Exception as exc:                   # noqa: BLE001
        log.error("onboard: rotation raised for %s: %s", hostname, exc)
        result = {"state": NOT_STARTED, "error": f"rotation raised: {exc}"}

    state = result.get("state", NOT_STARTED)
    if not rotation_succeeded(result):
        # ROTATE'S OWN REASON FIRST. This preferred `error`, a key `rotate()`
        # never sets, and fell through to a sentence naming only the state —
        # so "the confirmation does not match this device's current state"
        # was computed, returned, and thrown away one frame later.
        reason = (result.get("reason") or result.get("error")
                  or f"rotation ended in state {state!r}")
        log.error("onboard: rotation did not succeed for %s: %s",
                  hostname, reason)
        return {"rotated": False, "state": state, "reason": reason,
                # Carried so the caller can name the exit, not only the state.
                "steps": result.get("steps") or [],
                "preflight_checks": result.get("preflight_checks") or [],
                "recoverable": staged_bootstrap_credential(repo, hostname)
                is not None}

    clear_bootstrap_credential(repo, hostname)
    return {"rotated": True, "state": state, "reason": "", "recoverable": False}


# ---------------------------------------------------------------------------
# Running it: the order, and what a failure at each step leaves behind
# ---------------------------------------------------------------------------

#: The order, and why it is this one. Chosen by **what is recoverable**, per
#: `docs/NSOT_PHASE4_ONBOARDING.md` §3, with one clarification 4C.3 adds:
#:
#: **The commit is genuinely last among the things that can fail.** Anything
#: fallible after it is a partial state the repository already records, and a
#: repository is not a place where partial states can be quietly tidied: a
#: commit followed by a reset leaves a clean tree, an object still present in
#: `.git`, a reflog entry, and — if the post-commit hook fired in between —
#: a commit on a remote, where nothing local can retract it.
#:
#: That conflicts with §4's step order, which renders *after* committing so
#: nothing downloadable was built from unrecorded intent. Both hold, because
#: there are two renders: `build_plan()` validates the render **before**
#: anything is created, and the downloadable artefact is produced **after**
#: the commit, from committed intent. A render that cannot succeed therefore
#: blocks at the plan, not halfway through a run.
#: Phase 1. **Three steps, and NetBox is not one of them.**
#:
#: A NetBox device record is a claim that the device EXISTS, written into the
#: source of truth about something nobody has seen. That is the claim
#: `pending` was built not to make, so making it here contradicted the model
#: the two-phase split established.
#:
#: The name-reservation argument for keeping it does not hold: the manifest
#: already reserves the name and `build_plan()` already checks NetBox for a
#: collision. An object whose only content is "do not use this name"
#: duplicates the manifest, and two reservations in two stores is how they
#: come to disagree.
#:
#: **The ordering rationale, re-derived for three.** 4C.3 ordered these by
#: what a failure leaves behind, commit last because it is the only step that
#: publishes. With NetBox gone the whole of phase 1 is LOCAL, and the order
#: now reads:
#:
#:   credentials -- a store write and a staging file, both removable, and
#:                  staged before the override so a crash between them is
#:                  survivable;
#:   commit      -- the only step that creates something durable, and still
#:                  last among the fallible;
#:   render      -- pure, cannot fail in a way that leaves state, and runs
#:                  after the commit so no artefact exists for a device the
#:                  NSoT has no record of.
#:
#: The 4C.3 property survives unchanged and is now cheaper to hold: a failure
#: at any step leaves **nothing external at all**, so abandoning a failed
#: onboarding is a commit plus a staged credential and never touches NetBox.
STEPS = ("credentials", "commit", "render")

#: A pending device's lifecycle on the one stepper (board M's five steps, 2026-10-11): a
#: pending device has its identity, its first-boot config and its confirm behind it, and
#: waits for the device itself; Verify… is its arrival. ``(key, words)``.
LIFECYCLE = (("identity", "Identity"), ("first_boot", "First-boot config"),
             ("confirmed", "Confirmed"), ("waiting", "Waiting for it"), ("arrival", "Arrival"))
#: The step a pending device is on: every pending device has been confirmed and not reached.
LIFECYCLE_NOW = 3

#: P.6: a ZTP device's phase 1. **The reservation is the one step that
#: reaches outside this host's own stores**, so it follows the commit and is
#: last among the fallible: a failure before it has written nothing to Kea,
#: and a failure AT it leaves a committed, pending device that `abandon`
#: removes, together with any reservation the tool wrote. `STEPS` is
#: unchanged for every other source.
ZTP_STEPS = ("credentials", "commit", "reserve", "render")


def run_onboarding(plan, *, bind_credentials, commit, render, reserve=None,
                   repo: str = "") -> dict:
    """Execute an onboarding run. Every step is injected, and that is the point.

    The order is :data:`STEPS`, and each callable is passed in rather than
    reached for, so the ordering and the failure behaviour can be tested
    without NetBox, git or a device. A test that has to mock a module's
    internals to check an ordering ends up asserting the mocks.

    Returns ``{"ok", "completed", "failed_at", "reason", "commit",
    "cleanup_offered"}``.

    **Nothing is retried and nothing is rolled back.** A failure stops the run
    and reports what exists, because the stores are not atomic with each other
    and pretending otherwise is how a half-created device becomes invisible.
    What the run *does* offer is the existing provenance-based Remove when
    NetBox objects were created and the run then failed — rather than leaving
    the operator to find it.
    """
    result = {"ok": False, "completed": [], "failed_at": "", "reason": "",
              "commit": "", "cleanup_offered": False}

    if not plan.onboardable:
        result["failed_at"] = "plan"
        result["reason"] = "; ".join(plan.blocking_reasons)
        return result

    def _fail(step, exc):
        result["failed_at"] = step
        result["reason"] = str(exc)
        # NOTHING EXTERNAL IS LEFT BY A PHASE-1 FAILURE. NetBox creation
        # moved to phase 2, so the only artefacts are a credential override,
        # a staged credential and — if it got that far — a commit. All three
        # are removable by `abandon_onboarding()` without touching NetBox,
        # which is the point of moving it: the failure path is the one that
        # has never worked, and it is now almost trivial.
        result["cleanup_offered"] = False
        log.error("onboard: run failed at %s for %s: %s",
                  step, plan.hostname, exc)
        return result

    try:
        bind_credentials(plan)
    except Exception as exc:                   # noqa: BLE001
        return _fail("credentials", exc)
    result["completed"].append("credentials")

    # ── the commit, last among the fallible ─────────────────────────────────
    # One call, one commit: identity, host_vars and the site's group_vars
    # together. A failure here has created no commit at all — not a commit
    # that was later undone.
    try:
        sha = commit(plan)
    except Exception as exc:                   # noqa: BLE001
        return _fail("commit", exc)
    result["commit"] = sha or ""
    result["completed"].append("commit")

    # ── ZTP: the reservation, last among the fallible (P.6) ────────────────
    if getattr(plan, "address_source", "static") == "ztp":
        if reserve is None:
            # A ZTP run that could complete without its reservation is a
            # device waiting for an address nothing will give it, reported
            # as onboarded.
            result["failed_at"] = "reserve"
            result["reason"] = "no reservation step was supplied for a ztp plan"
            result["cleanup_offered"] = True
            return result
        try:
            reserved = reserve(plan)
        except Exception as exc:               # noqa: BLE001
            result["failed_at"] = "reserve"
            result["reason"] = (f"the device is committed and pending, and its Kea "
                                f"reservation was NOT written: {exc}. Abandon "
                                f"removes the commit, the staged credential and "
                                f"any reservation the tool wrote.")
            result["cleanup_offered"] = True
            log.error("onboard: reservation failed for %s: %s", plan.hostname, exc)
            return result
        result["completed"].append("reserve")
        # ITS RECORD (C1243): the commit in the Kea owner's repository. One that failed leaves
        # the reservation in Kea and the run partial, said by the result (`reserve_record`),
        # never silent; nothing is undone.
        kept = (reserved or {}).get("record") if isinstance(reserved, dict) else None
        if kept is not None:
            result["reserve_record"] = kept

    # Pure computation over what is now committed. It cannot fail in a way
    # that leaves a partial state, because the state is already recorded --
    # and `build_plan()` has already proved the render succeeds.
    try:
        render(plan)
    except Exception as exc:                   # noqa: BLE001
        # Reported, not hidden: the device IS onboarded and the artefact is
        # not available. Two facts, and the operator needs both.
        result["ok"] = True
        result["failed_at"] = "render"
        result["reason"] = (f"the device is onboarded and committed; the "
                            f"downloadable config could not be rendered: {exc}")
        return result
    result["completed"].append("render")

    result["ok"] = True
    return result


# ---------------------------------------------------------------------------
# 4C.5 — the read-write community a new node may arrive with
# ---------------------------------------------------------------------------

#: `snmp-server community <name> RW [<acl>]`, and nothing else.
#:
#: **Deliberately narrow.** The nine reference devices each carry
#: `snmp-server community public RO`, acknowledged and kept, and the history
#: scan treated them as read-only communities that are part of the network.
#: Anything **RW** arriving with a new node is a different matter and is
#: removed as part of onboarding.
#:
#: Over-broadening this is the version that costs monitoring: a pattern
#: matching any `snmp-server community` would propose removing all nine and
#: take Prometheus, the SNMP collector and the trap receiver with them. The
#: access mode is what distinguishes them, so the access mode is what the
#: pattern requires — **`RW` is mandatory in the match, not optional**.
_RW_COMMUNITY = re.compile(
    r"^\s*snmp-server\s+community\s+(?P<name>\S+)\s+RW\b", re.IGNORECASE)


def rw_communities(config_text: str) -> list:
    """Every read-write community line in *config_text*, verbatim.

    Verbatim, because the removal is `no <the line exactly as it appears>`.
    A reconstructed line can differ from the device's own in the ACL, the
    view or the spacing, and `no snmp-server community public RW` against a
    device whose line reads `… RW 99` is a command that does not match.
    """
    return [line.rstrip() for line in (config_text or "").splitlines()
            if _RW_COMMUNITY.match(line)]


def ro_communities(config_text: str) -> list:
    """Read-only communities — reported so the confirm can say what is KEPT.

    Shown next to what is removed, because an operator reading "1 community
    removed" on a device with two of them needs to know which."""
    return [line.rstrip() for line in (config_text or "").splitlines()
            if re.match(r"^\s*snmp-server\s+community\s+\S+\s+RO\b",
                        line, re.IGNORECASE)]


def rw_removal_plan(config_text: str) -> dict:
    """``{"remove": [...], "keep": [...]}`` for the confirm dialog.

    Both halves, always. "What will be removed" without "what will be kept"
    is the half that makes an operator hesitate over a correct change, and
    the half that would have hidden an over-broad match.
    """
    remove = rw_communities(config_text)
    return {"remove": [f"no {line.strip()}" for line in remove],
            "removing": remove,
            "keep": ro_communities(config_text)}


# ---------------------------------------------------------------------------
# 4C.7 — the real steps
# ---------------------------------------------------------------------------
#
# `run_onboarding()` takes its steps as arguments so the ORDERING and the
# failure behaviour can be tested without NetBox, git or a device. These are
# the steps it takes in production, and `real_steps()` is the one place they
# are assembled.
#
# **They are tested through `run_onboarding` itself**, with their
# dependencies faked rather than the steps replaced. Testing the contract
# against stand-ins proves the contract; it does not prove these satisfy it,
# and "the unit was right and the wiring was absent" is the shape this stage
# has already produced twice.


def bind_credentials_step(plan, *, repo: str) -> str:
    """Mint the one-time credential, stage it, and record the override.

    Staged **before** the override is written: the staging file is what makes
    the crash window survivable, and a crash between the two would otherwise
    leave a credential in the store and nothing able to recover it.
    """
    from modules import credentials

    secret = mint_bootstrap_credential()
    stage_bootstrap_credential(repo, plan.hostname, secret)

    # KEYED ON THE MANAGEMENT IP, positionally, because that is what
    # `set_device_override(device_key, username, password, secret)` takes and
    # what `resolve()` looks the override up by --
    # `data["device_overrides"].get(mgmt_ip)`.
    #
    # This call was written as `(plan.list_name, plan.hostname, {…})`: a list
    # name where the key belongs, a hostname where the username belongs, and
    # a dict where a string belongs. `encrypt_value(dict)` raises
    # AttributeError, so `/onboard/create` failed at its first step every
    # time it was called. Fourth inferred-signature finding of this stage,
    # and the first in shipped code rather than in a draft.
    # THE RESERVED ADDRESS FOR A DHCP DEVICE, because the override is keyed on
    # the management IP and a DHCP device has none at plan time -- so this was
    # keying the credential under the empty string, and `resolve()` at verify
    # would look under the discovered address and find nothing.
    #
    # The reservation is the right key precisely because it is the address the
    # device is guaranteed to get: that guarantee is why a reservation is a
    # precondition. And if the lease ever disagrees with it,
    # `discover_dhcp_address()` refuses before anything asks for a credential,
    # so a wrong key can never be silently used.
    key = plan.mgmt_ip or plan.reservation_address
    # The login credential once, not twice (B14): no enable secret exists, and
    # the connection falls back to the password.
    credentials.set_device_override(key, "admin", secret, "")
    return secret


def create_netbox_record(repo: str, hostname: str, list_name: str, *,
                         sync=None, actor: str = "", authority: str = "") -> dict:
    """Create this device's NetBox objects. **Phase 2, after a capture.**

    It was step 2 of phase 1 and could not work there. `sync_list_to_netbox`
    is an IMPORTER: it builds every object from the device's golden config
    (`_scan_device_from_golden`), and a device being onboarded has no golden
    by definition. So the device landed in the sync's `failed` list, the
    `for result in scanned:` loop skipped it, and **no device, interface or
    IP was ever created** — while the region, site and list-level VRF, built
    unconditionally before that loop, were.

    Measured on the live NetBox: 3 objects tagged `nmas-managed` — a region,
    a site and a VRF, all named after the list — and no device. The run
    reported *"Device onboarded."*

    **It runs after promotion**, because that is the first moment a capture
    can exist. Without one it does not guess: it reports `deferred` with the
    reason, rather than creating the list scaffolding for a device that is
    not going to be created in this call.

    Returns ``{"ok", "deferred", "created", "failed", "reason"}``.
    """
    import os

    out = {"ok": False, "deferred": False, "created": [], "failed": [],
           "reason": ""}

    # NO CAPTURE, NO IMPORT. The importer reads the golden config; calling it
    # without one creates the scaffolding and nothing else, which is exactly
    # the state this function exists to stop producing.
    try:
        from modules.goldens import _load_golden_config_file
        from modules.nsot import manifest as _m

        _identity, entry = _m.find_by_name(repo, hostname)
        mgmt_ip = (entry or {}).get("mgmt_ip", "")
        # Its OWN list's golden (C498: the active list's was read).
        if not mgmt_ip or not _load_golden_config_file(mgmt_ip, list_name):
            out["deferred"] = True
            out["reason"] = (
                f"'{hostname}' has no captured config yet, and the NetBox "
                f"import builds every object from one. Deferred until the "
                f"first capture — nothing was created.")
            return out
    except Exception as exc:                   # noqa: BLE001
        out["reason"] = f"could not check for a capture: {exc}"
        return out

    if sync is None:
        from modules.netbox_client import sync_list_to_netbox as sync

    # THE LEASED ADDRESS, and it reached here because verification discovered
    # it. `mgmt_ip` is the caller's, and the caller is phase 2, which took it
    # from `verify_device`'s result rather than from the manifest -- the
    # manifest had none to give.
    device = {"hostname": hostname, "ip": mgmt_ip,
              # The subnet the address is really on, when it is known. For a
              # DHCP device the lease carries it and the manifest recorded it
              # at verification; absent, NetBox keeps its host-route last
              # resort, which is honest about not knowing.
              "prefix_len": (entry or {}).get("mgmt_prefix_len") or 0,
              "platform": (entry or {}).get("platform", ""),
              # The chosen role (C225). A device recorded before the role was
              # asked has none, and NetBox takes the importer's own default;
              # the role edit corrects the inventory, and the next import NetBox.
              "role": (entry or {}).get("role", "")}
    # A PLANNED RECORD IS UPDATED, NEVER DUPLICATED (C676). Onboarding read it in phase 1 and
    # recorded its id with the bootstrap parameters; matching by name and the list's site
    # would miss a record a person made in another site, and make a second.
    try:
        from modules.nsot import hostvars

        env = ((hostvars.read_committed(repo, hostname) or {}).get("bootstrap") or {}) \
            .get("environment") or {}
    except Exception as exc:                   # noqa: BLE001
        out["reason"] = f"could not read the committed bootstrap parameters: {exc}"
        return out
    if env.get("netbox_id"):
        device["netbox_id"] = env["netbox_id"]
    result = sync(list_name, [device], actor=actor, authority=authority) or {}

    if result.get("blocked"):
        out["reason"] = result.get("error") or "NetBox writes are disabled"
        return out

    # `ok` MEANS "THE SYNC RAN", NOT "THE DEVICES LANDED".
    #
    # `_sync_list_to_netbox_impl` returns `{"ok": True, ..., "failed": [...]}`
    # with every device in `failed`, and the previous caller checked only
    # `ok`. So a sync in which nothing was created reported success, and the
    # onboarding run said "Device onboarded" for a device NetBox has no
    # record of. Third instance of `success` meaning *no exception reached
    # the top*, after the background agent's 27 runs and
    # `bind_credentials_step`.
    failed = list(result.get("failed") or [])
    out["failed"] = failed
    if failed:
        out["reason"] = ("NetBox reported "
                         + "; ".join(f"{f.get('hostname', '?')}: "
                                     f"{f.get('error', 'no reason given')}"
                                     for f in failed[:3]))
        return out
    if not result.get("ok", False):
        out["reason"] = result.get("error") or "the sync did not report success"
        return out

    # WRITES THAT DID NOT LAND for this device (register C8). The record
    # exists, so this is not a failure of the step; but "recorded" alone
    # would claim a whole record where, say, the primary IP was never set.
    # The step says which writes are missing, and phase 2 carries it.
    mine = [w for w in (result.get("write_failures") or [])
            if w.get("device") in ("", hostname)]
    out["write_failures"] = mine
    if mine:
        out["reason"] = (f"recorded, but {W.counted(len(mine), 'write')} did not land: "
                         + "; ".join(f"{w['write']} ({w['error']})" for w in mine[:3]))

    # A PLANNED RECORD BECOMES ACTIVE (C1421). The sync never writes `status` (a ping must not
    # write liveness into NetBox), so a record a person planned stayed Planned after the device
    # was onboarded. Onboarding is the lifecycle claim a create already makes: the record Create
    # took over (its id, recorded with the bootstrap parameters) is set Active, through the write
    # gate, and read back. A record not Planned is left as it is; a failure is a write that did
    # not land, said, never a failed step (the record exists).
    if env.get("netbox_id"):
        got = activate_planned(list_name, hostname, env["netbox_id"], actor=actor,
                               authority=authority)
        out["activated"] = got
        if got.get("error"):
            out["write_failures"] = mine = mine + [
                {"device": hostname, "write": "status Planned to Active", "error": got["error"]}]
            out["reason"] = (f"recorded, but {W.counted(len(mine), 'write')} did not land: "
                             + "; ".join(f"{w['write']} ({w['error']})" for w in mine[:3]))

    from modules.netbox_guard import get_created

    created = get_created(list_name) or {}
    out["created"] = [f"{endpoint}:{obj_id}"
                      for endpoint, objects in created.items()
                      for obj_id in (objects or {})]
    out["device_id"] = _device_id_from(created, hostname) or env.get("netbox_id")
    out["ok"] = True
    return out


def activate_planned(list_name: str, hostname: str, nb_id, *, actor: str = "",
                     authority: str = "") -> dict:
    """Set NetBox device *nb_id* from Planned to Active (C1421), as Retire sets Decommissioning
    (`retire._retire_netbox_record`): through the write gate (writes allowed, the before
    recorded), then read back. ``{"state", "id", "before", "error"}``; *state* is
    ``activated``, ``not_planned`` (left as it is: its status named), or ``failed``."""
    from modules import netbox_guard
    from modules.netbox_client import _nb_get_by_id, _nb_patch, _nb_ready, _status_value

    try:
        ok, err, session, base = _nb_ready()
        if not ok:
            return {"state": "failed", "id": nb_id, "error": f"NetBox is not reachable: {err}"}
        before = _status_value(_nb_get_by_id(session, base, "dcim/devices", nb_id) or {})
        if before != "planned":
            return {"state": "not_planned", "id": nb_id, "before": before, "error": ""}
        with netbox_guard.list_writer(list_name, f"onboarding {hostname}: Planned to Active",
                                      actor), \
                netbox_guard.for_list(list_name, actor=actor, authority=authority):
            _nb_patch(session, base, f"dcim/devices/{nb_id}/", {"status": "active"})
        after = _status_value(_nb_get_by_id(session, base, "dcim/devices", nb_id) or {})
    except Exception as exc:                   # noqa: BLE001 - said as a write that did not land
        return {"state": "failed", "id": nb_id, "error": f"{type(exc).__name__}: {exc}"}
    if after != "active":
        return {"state": "failed", "id": nb_id, "before": before,
                "error": f"NetBox device {nb_id} read back as status {after!r}, not active"}
    return {"state": "activated", "id": nb_id, "before": before, "error": ""}


def _device_id_from(created: dict, hostname: str):
    """The NetBox id of the device just created, or ``None``.

    Pulled out because it is what `netbox_id` was declared for and never
    given: `create_netbox_step` collected every created id, returned them as
    strings, and `commit_step` never received them — so the manifest field
    existed and nothing could write it. The `next_ts` shape, in the identity
    map.
    """
    from modules.netbox_guard import live_created

    # Never a retired device's entry (C1342): a device of the same name that was retired kept
    # its record, and its id must not be written into the new device's manifest.
    for entry in live_created(created.get("dcim/devices") or []):
        if (entry.get("name") or "").lower() == hostname.lower():
            return entry.get("id")
    return None


def commit_step(plan, *, actor: str) -> str:
    """One call, one commit: the identity and the device's initial intent.

    `save_host_vars` is the existing path and carries the trailers. The
    identity is minted here and only here, through `adopt_identity` — the
    wizard is one of the two callers the decision permits.
    """
    import os

    from modules.config import get_list_data_dir
    from modules.nsot import hostvars, manifest
    from modules.nsot.repo import adopt_identity, save_host_vars

    repo = os.path.join(get_list_data_dir(plan.list_name), "config_repo")

    # MINTED AND THEN RECORDED. `adopt_identity()` returns a string and
    # persists nothing -- its whole job is to be the one place a new identity
    # is created, separate from `resolve_identity()`. Writing it to the
    # manifest is `upsert_device()` and was missing, so the return value was
    # assigned to nothing and the device was committed to git with no entry
    # in the identity map at all.
    #
    # Measured: after a successful `commit_step`, `manifest.load(repo)
    # ["devices"]` was `{}` and `find_by_name()` returned `(None, None)`.
    # This docstring said "the identity is minted here and only here"; it was
    # minted into a local and discarded. Fourth docstring this stage to teach
    # something the code did not do.
    identity = adopt_identity(hostname=plan.hostname, mgmt_ip=plan.mgmt_ip)
    # PENDING. The device is in the manifest, in NetBox and in git, and
    # deliberately **not** in the inventory: a device in the inventory is one
    # the tool will poll, back up, drift-check, pool a connection for and
    # offer in bulk ops, and one that has never answered would read as
    # unreachable in nine places and mean nothing in any of them. That is
    # why stale devices were made inert rather than removed, and this is the
    # same animal arriving from the other direction.
    #
    # `promote_device()` is the exit, and it existed before this flag did.
    manifest.upsert_device(repo, identity, plan.hostname,
                           mgmt_ip=plan.mgmt_ip, platform=plan.platform,
                           # C1598: the Planned record the review read, by its id.
                           netbox_id=getattr(plan, "planned_netbox_id", None),
                           pending=True,
                           address_source=plan.address_source,
                           mgmt_mac=plan.mgmt_mac,
                           reserved_address=plan.reservation_address,
                           role=plan.role,
                           # C1297: what this Create confirmed, which its pending page names:
                           # who, the preview's fingerprint (the hash the confirm was bound
                           # to; no secret reaches it) and the first-boot config's lines.
                           created={"by": actor,
                                    "fingerprint": plan_fingerprint(plan_shown(plan)),
                                    "lines": len((plan.bootstrap_config or "").splitlines())})
    # THE BOOTSTRAP PARAMETERS ARE COMMITTED AS INTENT.
    #
    # Phase 1's entire product is a config the operator boots the node with,
    # and it was rendered, validated and **thrown away**: `render(plan)`'s
    # return value was discarded, the result carried no config, and the
    # artefact existed only on the review screen BEFORE Create. After the
    # toast cleared there was no way to get it back except abandoning and
    # re-creating -- which mints a new credential, so the staged one on disk
    # would no longer match what was booted.
    #
    # **The durable half and the usable half must have the same lifetime.**
    # The credential is durable and encrypted; the config carrying it was
    # ephemeral, which left the recoverable half the one you cannot use.
    #
    # So the config is not stored -- it is made RE-DERIVABLE. Everything
    # `render_bootstrap()` needs except the secret is ordinary intent and
    # goes in committed host_vars; the secret comes from the staging file.
    # The artefact is then available exactly while the credential is staged,
    # which is exactly the window in which it is useful: after rotation the
    # device has a different credential and the old config would not log in.
    # Same lifetime by construction rather than by two stores agreeing.
    bootstrap_intent = {
        "address":   plan.mgmt_ip,
        "mask":      plan.mgmt_mask,
        "interface": plan.manager_interface,
        "gateway":   plan.manager_gateway,
        "domain":    plan.domain,
        "platform":  plan.platform,
        # WHAT MAKES THE SET COMPLETE, recorded with it. A DHCP device has no
        # address and no mask by construction, so completeness cannot be
        # judged against the static shape -- `bootstrap_artifact()` read
        # `address` alone and reported a device created two minutes ago as one
        # "onboarded before these were recorded", whose remedy is to abandon
        # and re-create. That would have destroyed a correct device and
        # produced the identical result the second time.
        "source":    plan.address_source,
        "mac":       plan.mgmt_mac,
        # What else the render was given (C663 step 3), so the re-render below is the same.
        "platform_mgmt_interface": plan.platform_mgmt_interface,
        "environment": plan.environment,
    }
    # No `gateway_route` key: every new bootstrap routes (`gateway_route` always does, C1606), and
    # a record without the key re-renders routing; only a record made before carries `False`.
    extra = {}
    if plan.address_source == _ztp_console():
        # OUT-OF-BAND (CONSOLE), STATIC (C1592): `address`, `mask` and `gateway` above are the
        # plan's static ones (never `dhcp`), and two more facts the console kick-start reads
        # from here: the config server its copy fetches from (the plan's, D3's derived one,
        # in the plan's hash), and the default gateway in the parsers' own key (the template
        # renders it as `ip default-gateway`), so this intent says what the device will run;
        # with the route the kick-start typed beside it (a blank vIOS-L2 routes, C1606), in the
        # parsers' shape.
        bootstrap_intent["server"] = plan.ztp_server
        extra["default_gateway"] = plan.manager_gateway
        route = {"family": "ipv4", "spec": f"0.0.0.0 0.0.0.0 {plan.manager_gateway}"}
        routes = list((plan.host_vars or {}).get("static_routes") or [])
        extra["static_routes"] = routes + ([route] if route not in routes else [])
    hostvars.write_committed(repo, dict(plan.host_vars or {},
                                        hostname=plan.hostname,
                                        bootstrap=bootstrap_intent, **extra))
    # The pending entry written above is this commit's too (C1468): staged with the intent, so
    # Create leaves the repository clean. Left out, it rode into whichever commit came next
    # (the device's own rotation at Verify, Lab 8 2026-10-20) or, when that was Retire,
    # refused it.
    from modules.nsot.hostvars import committed_rel
    result = save_host_vars(plan.list_name, [plan.hostname], actor=actor,
                            message=f"onboarding: {plan.hostname}",
                            source="onboarding",
                            paths=[committed_rel(plan.hostname),
                                   os.path.relpath(manifest.manifest_path(repo), repo)])
    if not result.get("ok"):
        raise RuntimeError(result.get("error") or "the commit did not succeed")
    return result.get("commit", "")


def render_step(plan) -> str:
    """The downloadable artefact. **Last, deliberately — see below.**

    It returns `render_bootstrap()`'s output, built from the hostname, the
    one-time secret, the domain and the management address. It is **not**
    derived from the committed host_vars, and no template renders it.

    An earlier version of this docstring said "from **committed** intent",
    which described the ORDERING as though it were the DERIVATION. The
    ordering is real and worth keeping: running last means an operator can
    never download an artefact for a device the NSoT has no record of. The
    derivation claim was simply false.

    Third docstring in this stage to teach something the code does not do,
    after `manifest.py`'s slug example and `render_bootstrap`'s "what
    remains is what makes the device reachable". All three were load-bearing
    prose next to correct code, which is the combination that survives
    review.

    `build_plan`
    has already proved the render succeeds, so a failure here is a surprise
    rather than a foreseeable refusal — and it leaves a device that is
    onboarded and an artefact that is missing, which `run_onboarding` reports
    as two facts.
    """
    return plan.bootstrap_config


def reserve_step(plan, *, actor: str = "", kea=None, check=None, write=None) -> dict:
    """Write the ZTP reservation (P.6 D1). D4 and the conflicts are checked
    AGAIN here, at write time: the plan may be minutes old, and a property
    held by absence can change between the review and the confirm.

    Both ask, and the write goes to, the Kea that owns the plan's network (C1235), and the
    writer commits its record in that owner's repository as *actor* (C1243): the result's
    `record`, which :func:`run_onboarding` carries as the run's `reserve_record`."""
    from modules.nsot import ztp

    check = check or ztp.plan_check
    # C1460: the link's subnet first, when the plan adds one, so the reservation lands in it.
    added = _add_link_subnet(plan, actor=actor, kea=kea)
    try:
        return _reserve(plan, actor=actor, kea=kea, check=check, write=write, added=added)
    except Exception as exc:
        left = _remove_link_subnet(plan, added, actor=actor, kea=kea) if added else TAKEN_OUT
        if left != TAKEN_OUT:                  # said to the person, never to the log alone
            raise RuntimeError(f"{exc}. The link's ZTP subnet {added.get('prefix')} was added "
                               f"first: {left}") from exc
        raise


#: What `_remove_link_subnet` answers for a subnet Kea no longer holds.
TAKEN_OUT = "it is taken out again"


def _add_link_subnet(plan, *, actor: str, kea=None) -> dict:
    """C1460: the relayed ZTP subnet the plan states it ADDS for the device's link, applied
    through the one subnet writer bound by the hash the writer gives it NOW, after checking the
    writer's plan still says what the preview said (prefix, pool, relay, id): Create's own
    `plan_moved` binds the claim, this binds the write. ``{}`` when the plan adds none;
    ``{"id", "prefix", "commit"}`` once added. Refused, naming what moved, otherwise."""
    add = getattr(plan, "ztp_subnet_add", None) or {}
    if not add:
        return {}
    from modules import dhcp_reservations, dhcp_subnets
    from modules.nsot import ztp_relayed

    facts = ztp_relayed.intent_everywhere()
    now = dhcp_subnets.plan(plan.list_name, add["values"], kea=kea, intent=facts,
                            created_by=add.get("created_by"))
    if not now.get("ok"):
        raise RuntimeError(f"the link's ZTP subnet {add.get('prefix')} cannot be added now: "
                           f"{now.get('refused')}")
    if now["id"] != add.get("id") or (now.get("after") or {}).get("subnet") != add.get("prefix"):
        raise RuntimeError(f"the link's ZTP subnet moved since the preview: it showed "
                           f"{add.get('prefix')} as Kea id {add.get('id')}, and the writer "
                           f"would now add {(now.get('after') or {}).get('subnet')} as id "
                           f"{now['id']}: preview again")
    got = dhcp_subnets.apply_edit(
        plan.list_name, add["values"], now["hash"], actor=actor or "unknown",
        reason=f"Add device {plan.hostname}: its link's ZTP subnet", kea=kea,
        intent=facts, created_by=add.get("created_by"))
    unread = dhcp_reservations.kea_unsure(got)
    if unread and got.get("unrestored"):
        # Out of Mercury's file again, and Kea's reload of that failed: nothing to remove.
        raise RuntimeError(f"the link's ZTP subnet {add.get('prefix')} may still be in Kea: "
                           f"{got.get('error')}; {got.get('rolled_back')}. Kea drops it at its "
                           "next reload")
    if not got.get("ok") and (got.get("outcome") == "added" or unread):
        # In Kea, or it may be: taken out, or a refused Create leaves it there (C4581).
        out = _remove_link_subnet(plan, {"id": now["id"], "prefix": add.get("prefix")},
                                  actor=actor, kea=kea)
        how = "whether Kea holds it could not be read" if unread else "its record was not kept"
        raise RuntimeError(f"the link's ZTP subnet {add.get('prefix')} was written to Kea and "
                           f"{how} ({got.get('error')}): {out}")
    if not got.get("ok"):
        raise RuntimeError(f"the link's ZTP subnet {add.get('prefix')} was not added: "
                           f"{got.get('error') or 'the subnet writer refused'}")
    return {"id": now["id"], "prefix": add.get("prefix"), "commit": got.get("commit", "")}


def _remove_link_subnet(plan, added: dict, *, actor: str, kea=None) -> str:
    """Undo `_add_link_subnet` when the reservation after it failed: the subnet this Create
    added, removed through the same writer, so a refused Create leaves no subnet behind. A
    removal that fails is logged, and the caller's error says it; it never hides the
    reservation's failure. Answers what became of it, in words, its record kept or not."""
    from modules import dhcp_subnets

    values = {"op": "remove", "family": "IPv4", "id": str(added.get("id"))}
    try:
        p = dhcp_subnets.plan(plan.list_name, values, kea=kea)
        if p.get("ok"):
            got = dhcp_subnets.apply_edit(
                plan.list_name, dict(values, ack="1"), p["hash"], actor=actor or "unknown",
                reason=f"Add device {plan.hostname} failed after adding its link's ZTP subnet: "
                       "taken out again", kea=kea)
            if got.get("ok"):
                return TAKEN_OUT
            gone = got.get("outcome") == "removed"
            unread = got.get("at") == "read_back" and not got.get("rolled_back")
            log.error("onboard: the link subnet %s added for %s %s: %s", added.get("prefix"),
                      plan.hostname, "was removed and its record was not kept" if gone
                      else "was taken out of Kea's file, unread" if unread
                      else "could not be removed", got.get("error"))
            if gone:
                return TAKEN_OUT
            if unread:
                return ("it is out of Mercury's subnet file again, and whether Kea dropped it "
                        "could not be read: DHCP › Subnets shows it once Kea answers")
        log.error("onboard: the link subnet %s added for %s could not be planned for removal: "
                  "%s", added.get("prefix"), plan.hostname, p.get("refused"))
    except Exception as exc:                   # noqa: BLE001
        log.error("onboard: removing the link subnet %s added for %s raised: %s",
                  added.get("prefix"), plan.hostname, exc)
    return ("it could not be taken out again, so press Remove… beside it on DHCP › Subnets")


def _reserve(plan, *, actor: str, kea, check, write, added: dict) -> dict:
    """The reservation itself, D4 and the conflicts checked again at write time."""
    from modules.nsot import ztp

    live = check(plan.mgmt_mac, plan.reservation_address, kea=kea, list_name=plan.list_name)
    if not live.get("ok"):
        raise RuntimeError("; ".join(live.get("reasons") or ["the ZTP check failed"]))
    # C1346: option 3 as the plan carried it (the relay's own address, chosen), checked
    # against the relay the write-time check reads now: a relay that moved refuses.
    router = getattr(plan, "ztp_router", "") or ""
    if router and router != ((live.get("relay") or {}).get("address") or ""):
        raise RuntimeError(f"the plan offers option 3 {router}, and the relay's own address "
                           f"is now {(live.get('relay') or {}).get('address') or '(no relay)'}: "
                           "preview again")
    entry = ztp.reservation_entry(plan.mgmt_mac, plan.reservation_address,
                                  plan.hostname, live["server"], router=router)
    out = (write or ztp.write_reservations)(
        [entry], kea=kea, list_name=plan.list_name, actor=actor or "unknown",
        message=(f"ztp: {plan.hostname} reserved {entry['hw-address']} -> "
                 f"{plan.reservation_address}\n\nCreate's reserve step, onboarding "
                 f"{plan.hostname} in {plan.list_name}."))
    outcome = (out.get("outcomes") or {}).get(entry["hw-address"], {})
    if not out.get("ok") or outcome.get("outcome") not in ("written", "unchanged"):
        raise RuntimeError(outcome.get("detail") or out.get("error")
                           or "the reservation was not written")
    return dict(out, subnet_added=added) if added else out


def real_steps(repo: str, actor: str) -> dict:
    """The production steps, assembled once.

    Two copies of this mapping would be two orderings, and the ordering is
    the thing `test_onboard_ordering.py` exists to pin.
    """
    return {
        "bind_credentials": lambda plan: bind_credentials_step(plan, repo=repo),
        "commit":           lambda plan: commit_step(plan, actor=actor),
        "reserve":          lambda plan: reserve_step(plan, actor=actor),
        "render":           render_step,
    }


# ---------------------------------------------------------------------------
# Abandon: the inverse of the wizard
# ---------------------------------------------------------------------------

#: Reverse of `STEPS`, minus `render` (which persists nothing).
#:
#: `identity` is last for the same reason `commit` is last in `STEPS`: it is
#: the step whose success is a claim about all the others. Releasing the name
#: first would leave the name free while a NetBox object and a commit still
#: named the device -- which is exactly the state this flow exists to end.
#:
#: `host_key` (C940) forgets the SSH host key Mercury kept for the device's
#: address (its preview's SSH login kept it), so the next machine there is a
#: first contact; before `identity`, because a released name cannot be
#: abandoned again to finish it.
ABANDON_STEPS = ("intent", "netbox", "credentials", "host_key", "identity")

#: P.6: a ZTP device's abandon. The reservation was written LAST, so it is
#: removed FIRST, and removing it is also what stops the responder serving
#: the device (it serves only an address the tool reserved). If it cannot be
#: removed the name is NOT released: a released name with a reservation still
#: holding its address is the "reclaimed while referenced" state this flow
#: exists to prevent, and Kea is a store `manifest.release()` cannot see.
#:
#: `leases` (C1403) follows it: every lease Kea holds for the device's MAC or its reserved
#: address is released (`dhcp_leases`), read back and recorded. Removing the reservation
#: leaves the lease, and the lease refuses the address to the next device asking with another
#: client-id until it ends (0d's run 2: a recreated VM was answered none of 238 requests).
#: Only a ZTP device's: a DHCP device's reservation is not Mercury's and stays, so its lease
#: is still its client's.
#:
#: `link_subnet` (C1527) follows both: the relayed ZTP subnet this Add device added for the
#: device's link (C1460) is removed by Retire's own step, so only when nothing else is in it.
ZTP_ABANDON_STEPS = ("reservation", "leases", "link_subnet") + ABANDON_STEPS


# ---------------------------------------------------------------------------
# The run record: every Verify and Abandon, read back (7.1)
# ---------------------------------------------------------------------------

#: One row per Verify (phase 2) and Abandon, beside the list's repository.
#: The pending row cannot hold these: a Verify that promotes the device and an
#: Abandon that releases it both take the row away, and those are the results
#: most worth reading again. Masked on the way in, like the modification
#: record: a reason is text from a device or a service, and nobody restores
#: anything from this file, so there is nothing a mask would break.
RUNS_FILE = "onboarding_runs.jsonl"
#: The runs record's store on the records database (K31: one file per network).
RUNS_STORE = "onboarding_runs"


def runs_path(repo: str) -> str:
    """The record's path, from the list's repository: derived, so resolving
    it can never create a list (C51)."""
    import os

    return os.path.join(os.path.dirname(os.path.abspath(repo)), RUNS_FILE)


def record_run(repo: str, kind: str, list_name: str, hostname: str, actor: str,
               result: dict) -> dict:
    """Append one Verify or Abandon: ``{"ok", "row", "error"}``. Never raises:
    the run happened whether or not its record could be written, and the
    result says which."""
    import os
    import time

    from modules.redact import redact_text

    def _t(v):
        return redact_text(str(v)) if v not in (None, "") else ""

    v = result.get("verify") or {}
    rec = v.get("recovery") or {}
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "kind": kind, "list": list_name, "device": hostname, "actor": actor,
           "ok": bool(result.get("ok")), "reason": _t(result.get("reason")),
           "error": _t(result.get("error")),
           "steps": [{"step": st.get("step", ""), "ok": bool(st.get("ok")),
                      "detail": _t(st.get("detail"))} for st in result.get("steps") or []],
           "remaining": [{"step": r.get("step", ""),
                          "detail": _t(r.get("detail") or r.get("why")),
                          "how_to_finish": _t(r.get("how_to_finish"))}
                         for r in result.get("remaining") or []],
           "released": result.get("released", ""), "mgmt_ip": result.get("mgmt_ip", ""),
           "promoted": bool(result.get("promoted")),
           "golden_commit": (result.get("golden") or {}).get("commit", ""),
           "verify": {"state": v.get("state", ""), "error": _t(v.get("error")),
                      "credential_source": v.get("credential_source", ""),
                      "causes": [{k: _t(c.get(k)) for k in ("cause", "why", "where", "command")}
                                 for c in v.get("causes") or []],
                      "recovery": {"available": bool(rec.get("available")),
                                   "note": _t(rec.get("note")),
                                   "command": _t(rec.get("command"))}} if v else {}}
    try:
        from modules import records_migrate
        # Its file, or the records database once moved (K31: kept per network).
        path = runs_path(repo)
        records_migrate.store_append(RUNS_STORE, path, row,
                                     network=os.path.basename(os.path.dirname(path)))
        return {"ok": True, "row": row, "error": ""}
    except Exception as exc:                  # noqa: BLE001
        log.error("onboard: run record NOT written for %s: %s", hostname, exc)
        return {"ok": False, "row": row, "error": str(exc)}


def run_id(row: dict) -> str:
    """The name of one recorded run, which records none: its row's digest
    (`reload_op.record_id`), the same for every reader (C3177: History's Open the card)."""
    from modules.nsot.reload_op import record_id

    return record_id(row, "onboard")


def find_run(repo: str, host: str, ident: str):
    """*host*'s recorded Verify named *ident* (`run_id`), or None. OSError when the record
    cannot be read. Only a Verify has a card of its own to open (C3177): an Abandon's device
    has left, and an adopt's result is not drawn by Verify's."""
    got = read_runs(repo)
    if got["state"] == "unreadable":
        raise OSError(got.get("error") or "the onboarding runs could not be read")
    return next((r for r in got["rows"] if r.get("device") == host
                 and r.get("kind") == "verify" and run_id(r) == ident), None)


def run_heading(row: dict) -> dict:
    """When, what and by whom, from a RECORDED run: ``{"at", "kind", "by"}``.
    The person recorded at the time, read back, never one from a request."""
    return {"at": row.get("at", ""), "kind": row.get("kind", ""), "by": row.get("actor", "")}


def read_runs(repo: str) -> dict:
    """``{"state": "ok"|"absent"|"unreadable", "rows": [...newest first],
    "error"}``. Absent and unreadable are different facts."""
    import os

    from modules import records_migrate

    path = runs_path(repo)
    got = records_migrate.store_rows(RUNS_STORE, path,
                                     network=os.path.basename(os.path.dirname(path)))
    return dict(got, rows=list(reversed(got["rows"])))


def _abandon_leases(_step, entry, hostname: str, list_name: str, *, actor: str,
                    dry_run: bool, read_leases=None, release_leases=None):
    """Abandon's ``leases`` step (C1403): the leases Kea holds for a ZTP device's MAC or the
    address reserved for it, read (*read_leases*, `dhcp_leases.for_device`), named, and released
    (*release_leases*, `dhcp_leases.release_for_device`). Each a seam for a test. Returns the
    leases it released (or would), None when one may still be held."""
    from modules import dhcp_leases

    read_leases = read_leases or dhcp_leases.for_device
    release_leases = release_leases or dhcp_leases.release_for_device
    mac = (entry or {}).get("mgmt_mac", "")
    addresses = [a for a in dict.fromkeys([(entry or {}).get("reserved_address", ""),
                                           (entry or {}).get("mgmt_ip", "")]) if a]
    finish = ("release each on DHCP › Leases with Release lease…, or run abandon again "
              "before the name is released")
    try:
        got = read_leases(list_name, macs=[mac] if mac else [], addresses=addresses)
    except Exception as exc:                   # noqa: BLE001
        log.exception("abandon: leases step could not read Kea for %r", hostname)
        got = {"ok": False, "error": str(exc)}
    if not got.get("ok"):
        _step("leases", False, f"Kea's leases could not be read ({got.get('error')}), so "
              f"whether one is held for {hostname} cannot be told", finish)
        return None
    if not got.get("configured", True):
        _step("leases", True, "no Kea lease to release (Kea is not configured for this "
                              "network)")
        return []
    leases = got.get("leases") or []
    named = "; ".join(dhcp_leases.words(r, times=False) for r in leases)
    if not leases:
        _step("leases", True, "no Kea lease is held for "
              + " or ".join(([mac] if mac else []) + addresses or ["it"]))
        return []
    if dry_run:
        _step("leases", True, f"would release from Kea {named}")
        return leases
    try:
        rel = release_leases(list_name, leases, actor=actor or "unknown",
                             reason=f"{hostname}'s onboarding abandoned",
                             source=f"abandon of {hostname}", device=hostname)
    except Exception as exc:                   # noqa: BLE001
        log.exception("abandon: leases step failed for %r", hostname)
        rel = {"ok": False, "outcomes": [], "error": str(exc)}
    said = dhcp_leases.summary(rel.get("outcomes") or [])
    if rel.get("ok"):
        _step("leases", True, said + (f"; recorded ({rel['commit'][:8]})"
                                      if rel.get("commit") else ""))
        return leases
    gone = bool(rel.get("gone"))
    _step("leases", False, f"{said}: {rel.get('error') or 'not released'}",
          "nothing is left to release: only its line in the DHCP history is missing" if gone
          else finish)
    return leases if gone else None


def _abandon_link_subnet(_step, entry, hostname: str, list_name: str, *, actor: str,
                         dry_run: bool, reservation_gone: bool, leases) -> None:
    """Abandon's ``link_subnet`` step (C1527): the relayed ZTP subnet this Add device added for
    the device's link, by Retire's own facts and removal (`retire._ztp_subnet_facts`,
    `retire._remove_link_subnets`). *leases* are the ones the step before released (or would),
    None when one may still be held: then, or with the reservation still there, the subnet is
    still in use and stays. Not removed is no reason to keep the name: DHCP › Subnets removes
    it."""
    from modules.nsot import retire

    finish = "press Remove… beside it on DHCP › Subnets once nothing is in it"
    try:
        facts = retire._ztp_subnet_facts(list_name, hostname, entry, [],   # noqa: SLF001
                                         leases or [], by_name=False)
        if facts.get("refuse"):
            _step("link_subnet", False, facts["refuse"], finish)
            return
        work = facts.get("work") or []
        said = "; ".join([facts["step"]] + list(facts.get("not_doing") or []))
        if not work:
            _step("link_subnet", True, said)
        elif leases is None or not (reservation_gone or dry_run):
            _step("link_subnet", False, "its link's Kea subnet stays: its reservation or a "
                  "lease in it was not removed", finish)
        elif dry_run:
            _step("link_subnet", True, f"would {said}")
        else:
            retire._remove_link_subnets(                                   # noqa: SLF001
                list_name, hostname, work, actor=actor or "unknown",
                reason="its onboarding was abandoned", by="abandon")
            _step("link_subnet", True, "removed Kea subnet " + ", ".join(
                f"{w['id']} ({w['prefix']})" for w in work)
                + ", which its Add device added for its link")
    except retire.SubnetRemovedNotRecorded as exc:
        _step("link_subnet", False, str(exc), "nothing is left to remove: only the change's "
              "line in the DHCP history is missing")
    except retire.SubnetRemovalUnread as exc:
        _step("link_subnet", False, str(exc), "look at DHCP › Subnets once Kea answers: "
              "Mercury's file no longer holds it, so Kea drops it at its next reload")
    except Exception as exc:                   # noqa: BLE001
        log.exception("abandon: link subnet step failed for %r", hostname)
        _step("link_subnet", False, str(exc), finish)


def _planned_record_id(repo: str, entry: dict, hostname: str) -> tuple:
    """``(id, "")`` when this onboarding's manifest entry names the Planned NetBox record its
    Create read (C1597, C1613), ``(None, "")`` when it names none, ``(None, why)`` when that
    could not be read.

    The entry's id alone is not the proof: Verify writes the id of a record it MADE to the same
    field, and that record is Abandon's to remove. The proof is the entry's id equal to the
    Planned record the committed bootstrap parameters recorded at Create
    (`device_environment.Environment.record`: its id and status Planned)."""
    nb_id = (entry or {}).get("netbox_id")
    if nb_id in (None, ""):
        return None, ""
    from modules.nsot import hostvars

    name = (entry or {}).get("name", hostname)
    try:
        env = ((hostvars.read_committed(repo, name) or {}).get("bootstrap") or {}) \
            .get("environment") or {}
    except Exception as exc:                   # noqa: BLE001 - said as a failed step
        return None, (f"whether NetBox device {nb_id} is the Planned record {name}'s Create read "
                      f"could not be checked: its committed bootstrap parameters could not be "
                      f"read ({exc}); nothing in NetBox was kept or removed")
    if env.get("netbox_status") == "planned" and env.get("netbox_id") == nb_id:
        return nb_id, ""
    return None, ""


def _nothing_created_in_netbox(name: str) -> dict:
    """Abandon's NetBox step for an onboarding that recorded no NetBox id (C1597): it made
    nothing in NetBox, so nothing is removed, and a device record by *name* (Mercury's or not)
    is read, by its exact name, only to be named as kept. A read that fails is said, and
    removes nothing either. ``{"detail", "kept": [ids]}``."""
    from modules.netbox_client import _nb_first, _nb_ready

    head = ("nothing removed: this onboarding recorded no NetBox record (Verify's NetBox step, "
            "the only creator before promotion, did not run), so it made nothing in NetBox")
    try:
        ok, err, session, base = _nb_ready()
        if not ok:
            return {"detail": f"{head}; NetBox was not read: {err}", "kept": []}
        found = _nb_first(session, base, "dcim/devices/", name=name)
    except Exception as exc:                   # noqa: BLE001 - said, and nothing is removed
        return {"detail": (f"{head}; whether NetBox holds a device named {name} could not be "
                           f"read ({type(exc).__name__}: {exc})"), "kept": []}
    if found is None:
        return {"detail": f"{head}; NetBox holds no device named {name}", "kept": []}
    return {"detail": (f"{head}; kept: NetBox device {name} (id {found.get('id')}), not this "
                       "onboarding's"), "kept": [found.get("id")]}


def _keep_planned_record(nb_id, name: str) -> dict:
    """Abandon's NetBox step for a Planned record Create read: kept, never deleted, while it is
    still Planned (Create made nothing in NetBox). Read by its id; a status Verify changed, a
    record renamed, or a read that failed is a failed step, never a kept one. ``{"ok",
    "detail", "how"}``."""
    from modules.netbox_client import _nb_read_by_id, _nb_ready, _status_value

    try:
        ok, err, session, base = _nb_ready()
        state, dev = (_nb_read_by_id(session, base, "dcim/devices", int(nb_id)) if ok
                      else ("unreadable", err))
    except Exception as exc:                   # noqa: BLE001 - said as a failed step
        state, dev = "unreadable", f"{type(exc).__name__}: {exc}"
    if state == "gone":
        return {"ok": True, "detail": (f"nothing to keep: the Planned record {name} (id "
                                       f"{nb_id}) is no longer in NetBox; Create made nothing "
                                       "in NetBox")}
    if state != "ok":
        return {"ok": False,
                "detail": (f"the Planned record {name} (id {nb_id}) could not be read ({dev}): "
                           "whether it is still Planned is unknown, so nothing was kept or "
                           "removed"),
                "how": "run abandon again once NetBox answers"}
    if dev.get("name") != name:
        return {"ok": False,
                "detail": (f"NetBox device {nb_id} is named {dev.get('name')!r}, not {name!r}: "
                           "it is not the Planned record Create read, so nothing was kept or "
                           "removed"),
                "how": f"find {name}'s record in NetBox, then run abandon again"}
    status = _status_value(dev)
    if status != "planned":
        label = ((dev.get("status") or {}).get("label") if isinstance(dev.get("status"), dict)
                 else "") or status or "no status"
        return {"ok": False,
                "detail": (f"the Planned record {name} (id {nb_id}) is now {label}, not Planned: "
                           "Verify changed it, so it is no longer the record Create read and "
                           "Abandon cannot keep it as done"),
                "how": (f"set {name}'s status back to Planned in NetBox and run abandon again, "
                        f"or Retire {name}")}
    return {"ok": True, "detail": (f"kept: the Planned record {name} (id {nb_id}) existed "
                                   "before Add device; Create made nothing in NetBox")}


def abandon_fingerprint(dry: dict) -> str:
    """What an Abandon's preview showed, as the one value its confirm sends back: each step of
    the dry run in order with its words, and whether it would finish."""
    import hashlib
    import json

    shown = [[s.get("step", ""), bool(s.get("ok")), s.get("detail", "")]
             for s in dry.get("steps") or []]
    return hashlib.sha256(json.dumps([shown, bool(dry.get("ok")), dry.get("error", "")])
                          .encode()).hexdigest()


def abandon_onboarding(repo: str, hostname: str, list_name: str, *,
                       actor: str = "", dry_run: bool = False,
                       remove_netbox=None, remove_reservation=None,
                       confirmed: str = "", read_leases=None, release_leases=None) -> dict:
    """Undo an onboarding, holding the device for the whole run (CONCURRENCY_AUDIT R23).

    Abandon took no hold and refused only when `verified_at` was set, which phase two sets
    LAST, so an Abandon during phase two removed the manifest entry, the staged credential,
    NetBox objects and the reservation under a running onboarding. Now another operation's
    hold (phase two holds the device) refuses it by name and nothing is removed. A dry run
    reads only and takes no hold. The steps are :func:`_abandon_onboarding`'s.

    *confirmed* binds the run to the dry run a person was shown (v2's Abandon, cutover blocker
    3): under the hold the dry run is taken again, and a different one (the reservation gone,
    NetBox moved, the intent already removed) is refused naming both, with nothing removed."""
    kwargs = dict(actor=actor, dry_run=dry_run, remove_netbox=remove_netbox,
                  remove_reservation=remove_reservation, read_leases=read_leases,
                  release_leases=release_leases)
    if dry_run:
        return _abandon_onboarding(repo, hostname, list_name, **kwargs)
    from modules.nsot import device_ops

    try:
        with device_ops.hold(list_name, hostname, "abandon", actor or "unknown"):
            if confirmed:
                now = _abandon_onboarding(repo, hostname, list_name,
                                          **dict(kwargs, dry_run=True))
                got = abandon_fingerprint(now)
                if got != confirmed:
                    steps = "; ".join(f"{s['step']}: {s['detail']}" for s in now["steps"])
                    return {"ok": False, "device": hostname, "list": list_name,
                            "dry_run": False, "steps": [], "remaining": [], "released": "",
                            "moved": True,
                            "error": (f"Not abandoned: what Abandon would do moved since your "
                                      f"preview (previewed {confirmed[:12]}, now {got[:12]}). "
                                      f"Now it would: {steps or now.get('error') or 'nothing'}. "
                                      f"Preview again. Nothing was removed.")}
            return _abandon_onboarding(repo, hostname, list_name, **kwargs)
    except device_ops.DeviceBusy as exc:
        return {"ok": False, "device": hostname, "list": list_name, "dry_run": False,
                "steps": [], "remaining": [], "released": "",
                "error": f"Not abandoned: {exc}. Nothing was removed."}


def _abandon_onboarding(repo: str, hostname: str, list_name: str, *,
                        actor: str = "", dry_run: bool = False,
                        remove_netbox=None, remove_reservation=None, read_leases=None,
                        release_leases=None) -> dict:
    """Undo an onboarding, in the reverse of the order that created it.

    **Why this exists rather than `manifest.release()` alone.** Release
    correctly refuses while artefacts reference the device -- and the
    artefacts of a failed onboarding are a commit, a NetBox object and a
    credential override, cleared through three separate mechanisms, one of
    them the provenance-based Remove. A refusal naming three manual steps is
    a dead end with better signposting. The purpose is to make a failed
    onboarding **annoying rather than unrecoverable**, and only running the
    sequence achieves that.

    **The NetBox step exercises the unproven mechanism deliberately.**
    Provenance-based removal has never deleted an object it created. Abandon
    runs it per device, on a device this tool made, which rehearses the
    teardown on something disposable before it is needed on a real one.

    **Partial failure reports what remains.** Each step is recorded as
    `removed` or `refused` with a reason, `ok` is true only when every step
    succeeded **and** the identity was released, and `remaining` names what
    is left with how to finish it. An abandon that half-ran and reported
    success is the defect this whole flow is a response to.

    THE WRONG-AND-LOOKS-RIGHT STATE, and what makes it visible: reporting a
    name reclaimed while a NetBox object or a commit still references it.
    That cannot happen here by construction, because the reclaim is
    `manifest.release()` and release **re-derives the references itself**
    rather than trusting the steps that ran before it. If any step silently
    did nothing, release refuses and `ok` is false with the artefact named.
    The check and the work are deliberately not the same code.
    """
    import os

    from modules.nsot import manifest as _m

    result = {"ok": False, "device": hostname, "list": list_name,
              "dry_run": dry_run, "steps": [], "remaining": [],
              "released": "", "error": ""}

    identity, entry = _m.find_by_name(repo, hostname)
    if not identity:
        result["error"] = (f"'{hostname}' has no identity in this list's "
                           f"manifest — nothing to abandon")
        return result

    # ABANDON IS FOR AN UNFINISHED ONBOARDING, AND A PROMOTED DEVICE IS NOT
    # ONE. It is in the inventory, which is a different claim — that the
    # device is finished and belongs there — and removing it is the existing
    # delete path, not an onboarding undo.
    #
    # Refused rather than handled: `promoted and unfinished` was reachable
    # only while promotion ran second of three, and with it last that state
    # cannot occur. Teaching abandon about it would be building for a case
    # the ordering has removed — and `references()` does not check the
    # inventory row, so abandoning a promoted device would hand the name
    # back while the row remained.
    if (entry or {}).get("verified_at"):
        result["error"] = (
            f"'{hostname}' is promoted — it is in the inventory and phase 2 "
            f"has run for it, so this is not an unfinished onboarding. "
            f"Remove it through the device list rather than by abandoning "
            f"an onboarding that finished.")
        return result

    # WHAT THIS RUN'S OWN STEPS WOULD REMOVE (C1165): a dry run's identity step
    # counts the references left after them, as `manifest.references` words each
    # ((kind, what)). Counting against the store as it stands said every device with
    # intent "would refuse: 1 reference(s) remain", the reference being the intent
    # its own step above said it would remove, while the real run released the name.
    # Only a step that WOULD remove a reference adds it; a reference no step removes
    # (a golden, a NetBox device the remover leaves) still refuses.
    would_remove = set()

    def _step(name, ok, detail, how=""):
        result["steps"].append({"step": name, "ok": bool(ok),
                                "detail": detail})
        if not ok:
            result["remaining"].append({"step": name, "detail": detail,
                                        "how_to_finish": how})

    # THE PLANNED RECORD CREATE READ (C1597, C1613): read here, before the intent step removes
    # the committed bootstrap parameters that recorded it. Set only when the manifest entry's id
    # is the Planned record those parameters name; an id Verify wrote for a record it made is
    # not one, and keeps the remover below.
    planned_id, planned_unread = _planned_record_id(repo, entry, hostname)
    # Reference KINDS this run keeps and says it keeps (`manifest.release`'s *retained*).
    retained = ()

    # 0. THE RESERVATION (ztp only), first: see ZTP_ABANDON_STEPS. Removed from the Kea that
    #    owns this network, and the removal recorded in that owner's repository (C1243, C1235).
    ztp_device = (entry or {}).get("address_source") == "ztp"
    # Whether the reservation is GONE from Kea, which is what releasing the name needs; a
    # removal whose record failed is gone and its step is not done.
    reservation_gone = not ztp_device
    if ztp_device:
        mac = (entry or {}).get("mgmt_mac", "")
        how = ("remove it from the kea_ztp_fragment file, reload Kea, then run "
               "abandon again")
        if not mac:
            _step("reservation", False, "a ztp device with no recorded MAC: the "
                  "reservation cannot be found to remove", how)
        elif dry_run:
            _step("reservation", True, f"would remove the Kea reservation for {mac}")
        else:
            try:
                if remove_reservation is None:
                    from modules.nsot.ztp import write_reservations

                    def remove_reservation(m):
                        return write_reservations(
                            removes=[m], list_name=list_name, actor=actor or "unknown",
                            message=(f"ztp: {hostname}'s reservation removed ({m})\n\n"
                                     f"Abandon of {hostname}'s onboarding in {list_name}."))
                out = remove_reservation(mac) or {}
                o = (out.get("outcomes") or {}).get(mac.strip().lower(), {})
                kept = out.get("record")
                if out.get("ok") and o.get("outcome") in ("removed", "absent"):
                    reservation_gone = True
                    done = f"{o['outcome']}: {o.get('detail', '')}"
                    owner = (kept or {}).get("owner") or "the Kea owner"
                    if kept is not None and not kept.get("ok"):
                        _step("reservation", False,
                              f"{done}; its record was NOT committed in {owner}'s repository: "
                              f"{kept.get('error') or 'no reason'}",
                              "nothing to remove: the next ZTP reservation change on that "
                              "Kea commits the whole fragment as its record")
                    else:
                        _step("reservation", True, done + (
                            f"; recorded in {owner}'s repository ({kept['commit'][:8]})"
                            if (kept or {}).get("commit") else ""))
                else:
                    _step("reservation", False,
                          o.get("detail") or out.get("error") or "not removed", how)
            except Exception as exc:           # noqa: BLE001
                log.exception("abandon: reservation step failed for %r", hostname)
                _step("reservation", False, str(exc), how)

    # 0b. THE LEASES (ztp only, C1403; see ZTP_ABANDON_STEPS): every lease Kea holds for its
    #     MAC or its reserved address, both families, named in the dry run (so the confirm is
    #     bound to them) and released through the one release, read back and recorded. Not
    #     released is not a reason to keep the name: DHCP › Leases' Release lease… finishes it.
    if ztp_device:
        freed = _abandon_leases(_step, entry, hostname, list_name, actor=actor,
                                dry_run=dry_run, read_leases=read_leases,
                                release_leases=release_leases)
        # 0c. ITS LINK'S SUBNET (C1527), once its own reservation and lease are out of it.
        _abandon_link_subnet(_step, entry, hostname, list_name, actor=actor, dry_run=dry_run,
                             reservation_gone=reservation_gone, leases=freed)

    # 1. INTENT. Staged first because it is the only step that needs the
    #    repo lock, and the only one whose failure is purely local.
    rel = os.path.join("host_vars", f"{entry.get('name', hostname)}.yml")
    path = os.path.join(repo, rel)
    if not os.path.exists(path):
        _step("intent", True, f"{rel} was not present")
    elif dry_run:
        _step("intent", True, f"would remove {rel}")
        would_remove.add(("intent", rel))
    else:
        try:
            from modules.nsot import repo as _repo

            # `git()` RETURNS (rc, stdout, stderr) and never raises -- 127
            # when git is missing, 124 on timeout. Discarding it would have
            # this step report success on a commit that never happened,
            # which is precisely the failure this whole flow exists to
            # prevent. Found by auditing the four steps for discarded
            # return values after `adopt_identity` turned out to be one.
            # The ONE path this step removed. `add -A` staged the whole
            # repository, so anything else left in the working tree (a golden
            # a failed save had written) was committed as "abandon" (C104).
            # Staged and committed under the repository lock, across processes (R1).
            with _repo.repo_lock(repo):
                os.remove(path)
                rc, _out, err = _repo.git(repo, "add", "-A", "--", rel)
                if rc == 0:
                    # Through the ONE commit, which publishes (C223): this commit
                    # called git directly and never reached the push hook, so it
                    # stayed on the host while onboarding's commit went out.
                    rc, _out, err = _repo.commit(
                        repo, f"abandon: {hostname} - onboarding withdrawn\n\n"
                              f"Source: onboarding\nActor: {actor or 'unknown'}\n",
                        list_name=list_name, paths=(rel,),
                        git_config=("user.email=nmas@local", "user.name=NMAS"),
                        source="onboarding", actor=actor or "unknown")
                    if rc != 0:
                        _repo.git(repo, "reset", "-q", "--", rel)
            if rc != 0:
                raise RuntimeError(err or f"git exited {rc}")
            _step("intent", True, f"removed {rel} and committed the removal")
        except Exception as exc:               # noqa: BLE001
            log.exception("abandon: intent step failed for %r", hostname)
            _step("intent", False, f"could not remove {rel}: {exc}",
                  "remove the file and commit the deletion by hand")

    # 2. NETBOX, through the provenance gate, scoped to this device.
    #    A Planned record Create read existed before Add device, and Create writes nothing in
    #    NetBox: it is KEPT, with its console port and cable, and the remover is never called
    #    (C1597), in the dry run and the real run alike.
    remover = remove_netbox
    if remover is None:
        from modules.netbox_client import remove_device_from_netbox as remover
    if planned_unread:
        _step("netbox", False, planned_unread,
              "repair what is named above, then run abandon again")
    elif planned_id is not None:
        kept = _keep_planned_record(planned_id, entry.get("name", hostname))
        _step("netbox", kept["ok"], kept["detail"], kept.get("how", ""))
        result["netbox"] = {"ok": kept["ok"], "kept": [planned_id] if kept["ok"] else [],
                            "deleted": [], "skipped": []}
        if kept["ok"]:
            retained = ("netbox",)
    elif not entry.get("netbox_id"):
        # SCOPED TO THIS ONBOARDING (C1597): it recorded no NetBox id, so Verify's NetBox step,
        # the only creator before promotion, never ran, and this onboarding made nothing there.
        # The remover is never called: a record by the name, Mercury's or anyone's, is not this
        # onboarding's to delete, and is named as kept. The entry is the one found by the name
        # (an identity always has its entry, and its name), so neither needs a default.
        kept = _nothing_created_in_netbox(entry["name"])
        _step("netbox", True, kept["detail"])
        result["netbox"] = {"ok": True, "kept": kept["kept"], "deleted": [], "skipped": []}
        retained = ("netbox",)
    else:
        try:
            # By the id onboarding recorded (C1342): the remover never deletes by name.
            extra = ({"netbox_id": entry["netbox_id"]}
                     if (entry or {}).get("netbox_id") not in (None, "") else {})
            nb = remover(list_name, hostname, dry_run=dry_run, actor=actor,
                         authority=f"Abandon by {actor or 'unknown'}", **extra) or {}
            if nb.get("ok"):
                # The remover's own sentence rides along: "0 removed, 0 left
                # alone" alone could not say WHY there was nothing (R1's
                # probe-r1b: no device of that name in NetBox, because it never
                # reached phase 2), and the operator could not tell it from a
                # step that did not run. It could not have been that (every
                # refusal and failed read is `ok: False`); now it says so.
                _step("netbox", True,
                      f"{W.counted(len(nb.get('deleted') or []), 'object')} removed, "
                      f"{len(nb.get('skipped') or [])} left alone"
                      + (f": {nb['message']}" if nb.get("message") else ""))
                result["netbox"] = nb
                would_remove.update(("netbox", f"dcim/devices id {d.get('id')}")
                                    for d in nb.get("deleted") or []
                                    if d.get("endpoint") == "dcim/devices")
            else:
                _step("netbox", False, nb.get("error", "removal refused"),
                      "resolve the reason above, then run abandon again")
                result["netbox"] = nb
        except Exception as exc:               # noqa: BLE001
            log.exception("abandon: netbox step failed for %r", hostname)
            _step("netbox", False, str(exc), "run abandon again once NetBox is "
                                             "reachable")

    # 3. CREDENTIALS. Local and reversible, so it runs after the two that
    #    are not -- a failure here never blocks the expensive steps.
    try:
        from modules import credentials

        # EVERY KEY THAT COULD HOLD THIS DEVICE'S CREDENTIAL, not just
        # `mgmt_ip`.
        #
        # This read `mgmt_ip` alone, guarded by `if mgmt_ip` -- and a pending
        # DHCP device has none until verification discovers it, so the override
        # keyed on the RESERVED address survived abandon untouched. Measured on
        # the live store: an `''` key left behind by a device created before
        # the key was corrected, still there after that device was abandoned.
        #
        # A staged credential outliving the device it was staged for is a
        # secret with no owner, in the one file where a device-specific
        # credential lives. Both keys are cleared, and the pair is listed so
        # the report says which.
        cleared = []
        for key in dict.fromkeys([(entry or {}).get("mgmt_ip", ""),
                                  (entry or {}).get("reserved_address", "")]):
            if key and credentials.has_device_override(key):
                if not dry_run:
                    credentials.clear_device_override(key)
                cleared.append(f"override {key}")
                would_remove.add(("credential", f"device override {key}"))
        if staged_bootstrap_credential(repo, hostname):
            if not dry_run:
                clear_bootstrap_credential(repo, hostname)
            cleared.append("staged bootstrap credential")
            # C1195: the only copy of the first-boot login; a device that booted its bootstrap
            # config holds it, and Adopt then signs in with it. The preview warns and offers
            # the reveal first.
            result["clears_first_boot_login"] = True
        _step("credentials", True,
              ", ".join(cleared) if cleared else "nothing to clear")
    except Exception as exc:                   # noqa: BLE001
        log.exception("abandon: credential step failed for %r", hostname)
        _step("credentials", False, str(exc),
              "clear the device override in Settings -> Credentials")

    # 3b. THE SSH HOST KEY (C940). The preview's SSH login kept the key the
    #     device answered with at its address; kept after the device left, it
    #     refused the next machine at that address as a changed key, and a
    #     pending device has no page to re-key from. Forgotten through the one
    #     write path (`host_keys.forget`), the key kept in the record's history
    #     with who, when and why; KEPT, and said, while another device in any
    #     network has the address. Every address the device could have been
    #     met at, as the credential step clears every key.
    try:
        from modules import host_keys

        said, failed = [], []
        addresses = [a for a in dict.fromkeys([(entry or {}).get("mgmt_ip", ""),
                                               (entry or {}).get("reserved_address", "")])
                     if a]
        for addr in addresses:
            f = host_keys.forget_plan(addr, network=list_name, device=hostname)
            if f["state"] == "unreadable":
                failed.append(f["words"])
            elif dry_run or f["state"] != "held":
                said.append(("would " if f["state"] == "held" else "") + f["words"])
            else:
                got = host_keys.forget(
                    addr, network=list_name, device=hostname, by=actor or "unknown",
                    why=f"{hostname}'s onboarding abandoned by {actor or 'unknown'}",
                    expected=f["fingerprint"])
                if got["ok"]:
                    said.append(f"forgot the SSH host key Mercury kept for {addr} "
                                f"({f['fingerprint']}): the next machine there is a "
                                "first contact")
                else:
                    failed.append(got["error"])
        if failed:
            _step("host_key", False, "; ".join(failed + said),
                  "repair what is named above, then run abandon again")
        else:
            _step("host_key", True, "; ".join(said) or
                  "no address recorded: no SSH host key to forget")
    except Exception as exc:                   # noqa: BLE001
        log.exception("abandon: host key step failed for %r", hostname)
        _step("host_key", False, str(exc), "run abandon again")

    # 4. IDENTITY, last, and it re-derives the references itself.
    if dry_run:
        outstanding = [r for r in _m.references(repo, identity, list_name)
                       if (r["kind"], r["what"]) not in would_remove
                       and r["kind"] not in retained]
        _step("identity", not outstanding,
              "would release" if not outstanding
              else (f"would refuse: {W.counted(len(outstanding), 'reference')} {W.plural(len(outstanding), 'remains', 'remain')}: "
                    + ", ".join(f"{r['kind']} ({r['what']})" for r in outstanding)),
              "clear the artefacts named above, then run abandon again")
        result["ok"] = not outstanding and all(s["ok"] for s in result["steps"])
        return result

    if not reservation_gone:
        _step("identity", False,
              "not released: the device's Kea reservation remains, and releasing "
              "the name would leave an address reserved for a device nobody "
              "knows", "remove the reservation, then run abandon again")
        result["ok"] = False
        result["error"] = ("abandon did not finish; %d step(s) remain"
                           % len(result["remaining"]))
        return result

    if not all(st["ok"] for st in result["steps"] if st["step"] == "host_key"):
        # A released name cannot be abandoned again, and a key left kept at its
        # address refuses the next machine there with no remedy (C940).
        _step("identity", False,
              "not released: the SSH host key Mercury kept for its address could "
              "not be forgotten, and a released name cannot be abandoned again to "
              "forget it", "repair what the host key step above names, then run abandon "
                           "again")
        result["ok"] = False
        result["error"] = ("abandon did not finish; %d step(s) remain"
                           % len(result["remaining"]))
        return result

    if (planned_id is not None or planned_unread) and not retained:
        # A Planned record that could not be kept as Create found it (C1597): releasing the name
        # would leave NetBox's record of it in a state no step accounted for.
        _step("identity", False,
              "not released: the NetBox step did not keep the Planned record as Create found "
              "it", "finish what the NetBox step above names, then run abandon again")
        result["ok"] = False
        result["error"] = ("abandon did not finish; %d step(s) remain"
                           % len(result["remaining"]))
        return result

    released = _m.release(repo, identity, list_name=list_name, actor=actor,
                          retained=retained)
    if released.get("ok"):
        # The release is the manifest's last write, after the intent's commit, so it is
        # committed here, as the person who abandoned (C1468): once Create commits its pending
        # entry, an uncommitted release left the repository dirty and Retire refused. Nothing
        # is committed when the manifest did not change.
        from modules.nsot import repo as _repo_mod

        rec = _repo_mod.save_manifest(list_name, f"abandon: {hostname} - identity released",
                                      actor=actor or "unknown", source="onboarding",
                                      devices=[hostname])
        if rec.get("ok"):
            _step("identity", True, f"released '{released.get('released')}'"
                  + (f" and committed the release ({rec['commit'][:10]})"
                     if rec.get("commit") else ""))
        else:
            _step("identity", False, f"released '{released.get('released')}', and the "
                  f"release could not be committed: {rec.get('error')}",
                  "commit the network's .nsot/manifest.json through Mercury before the next "
                  "operation")
        result["released"] = released.get("released", "")
    else:
        _step("identity", False, released.get("error", "release refused"),
              "clear the artefacts named above, then run abandon again")
        result["remaining"].extend(
            {"step": "identity", "detail": f"{r['kind']}: {r['what']}",
             "how_to_finish": r["how_to_clear"]}
            for r in released.get("references") or [])

    result["ok"] = all(s["ok"] for s in result["steps"])
    if not result["ok"]:
        result["error"] = ("abandon did not finish; %d step(s) remain"
                           % len(result["remaining"]))
    return result


def driver_for_plan(entry: dict) -> tuple:
    """``(netmiko driver, "")`` for an onboarding plan's dialect (its `platform`), through
    `platform.netmiko_type_for_dialect`, the one mapping; ``("", why)`` when the plan names
    none, or one with no driver. Never another platform's driver (C453)."""
    from modules.nsot.platform import netmiko_type_for_dialect

    dialect = str((entry or {}).get("platform") or "").strip()
    if not dialect:
        return "", "its plan names no platform, so no session driver is known"
    try:
        return netmiko_type_for_dialect(dialect), ""
    except Exception as exc:                   # noqa: BLE001
        return "", f"its plan's platform {dialect!r} has no session driver ({exc})"


def promote_device(repo: str, hostname: str, list_name: str, *,
                   actor: str = "", device_type: str = "",
                   username: str = "", password: str = "",
                   secret: str = "") -> dict:
    """Phase 2's last step: the device answered, so it joins the inventory. (Its router.db row,
    `add_to_oxidized`, C512, went with Oxidized: Phase 3 step 2, 2026-10-08.)

    **The exit from pending, and it was built with the flag rather than
    after it.** A state an operator cannot clear is the trap that was just
    removed from the identity map wearing a different name.

    This is what makes *"adds to inventory: after it answers"* true of the
    code and not only of the screen. `writes_devices_csv` was reported as
    `yes` on the review step while **no step wrote a row**, so a successful
    onboarding produced a device that was committed to git, created in
    NetBox, and absent from every inventory — invisible to the connection
    pool, backups, the terminal, bulk ops, drift and the AI tools, because
    `load_saved_devices()` is the single dispatch point for all of them.

    **It does not decide that the device answered.** The caller establishes
    that by reaching it; this records the consequence. A function that both
    tested reachability and promoted on its own finding would be its own
    witness.

    Identity is read-only on a NetBox-sourced list, so there the row is not
    written and the device arrives on the next refresh — reported, not
    silently skipped.
    """
    from modules.nsot import manifest as _m

    result = {"ok": False, "device": hostname, "list": list_name,
              "csv_row": False, "verified": False, "error": ""}

    identity, entry = _m.find_by_name(repo, hostname)
    if not identity:
        result["error"] = (f"'{hostname}' has no identity in this list's "
                           f"manifest — it was never onboarded")
        return result
    if not (entry.get("onboarded_at") or entry.get("adopted_at")):
        result["error"] = (f"'{hostname}' is neither being onboarded nor adopted — "
                           f"nothing to promote")
        return result

    # THE BOOTSTRAP CREDENTIAL MUST NOT BE THE ONE THAT LANDS HERE.
    #
    # It exists to reach the device once and is replaced by a device-
    # generated secret before onboarding finishes; `mint_bootstrap_credential`
    # states it is "never written to devices.csv or the credential store".
    # Promotion is the first call that writes a durable row, so it is where
    # that sentence stops being a convention. Refused rather than warned:
    # a throwaway password stored as the device's durable credential is a
    # wrong thing that would look exactly like a working one.
    staged = staged_bootstrap_credential(repo, hostname)
    if password and staged and password == staged:
        result["error"] = (
            "refusing to store the one-time bootstrap credential as this "
            "device's durable password — rotate it first, then promote")
        return result
    if not device_type:
        device_type, why = driver_for_plan(entry)
        if not device_type:
            result["error"] = f"'{hostname}': no row is written: {why}"
            return result

    try:
        from modules.config import get_list_data_dir
        from modules.device import (DEVICE_CSV_FIELDS, load_saved_devices,
                                    write_devices_csv)
        from modules.inventory.source_config import is_netbox_sourced

        if is_netbox_sourced(list_name):
            result["csv_row"] = False
            result["note"] = ("identity is read-only on a NetBox-sourced "
                              "list; the device arrives on the next refresh")
        else:
            import os

            csv_path = os.path.join(get_list_data_dir(list_name), "devices.csv")
            from modules.device import devices_csv_lock
            # The existence check and the append under one lock (C160), or
            # a rotation or reorder in between is written over.
            with devices_csv_lock(csv_path):
                rows = load_saved_devices(csv_path) if os.path.exists(csv_path) else []
                if any((r.get("hostname") or "").lower() == hostname.lower()
                       for r in rows):
                    result["csv_row"] = False
                    result["note"] = "already in the inventory"
                else:
                    from modules.device import fernet

                    row = {f: "" for f in DEVICE_CSV_FIELDS}
                    row.update({
                        "hostname": hostname,
                        "ip": entry.get("mgmt_ip", ""),
                        "device_type": device_type,
                        "username": username or "admin",
                        # ALWAYS a token, even for an empty value (B14's rule: every
                        # reader decrypts these columns, and decrypting "" raises).
                        # An empty `secret` here made every pooled session to an
                        # onboarded device fail before connecting (C152, R1).
                        "password": fernet.encrypt((password or "").encode()).decode(),
                        "secret": fernet.encrypt((secret or "").encode()).decode(),
                        "device_uid": identity,
                        "platform": entry.get("platform", ""),
                        # The role chosen at onboarding or adopt (C225); empty
                        # for a device recorded before it was asked.
                        "role": entry.get("role", ""),
                    })
                    write_devices_csv(rows + [row], csv_path)
                    result["csv_row"] = True
    except Exception as exc:                   # noqa: BLE001
        log.exception("promote: inventory write failed for %r", hostname)
        result["error"] = f"could not add to the inventory: {exc}"
        return result

    marked = _m.mark_verified(repo, identity, actor=actor)
    if not marked.get("ok"):
        result["error"] = marked.get("error", "could not mark verified")
        return result
    result["verified"] = True
    result["verified_at"] = marked.get("verified_at", "")
    result["ok"] = True
    return result


# ---------------------------------------------------------------------------
# Phase 2: reach the device, and diagnose when you cannot
# ---------------------------------------------------------------------------

#: What a verification attempt established. **Three outcomes, not two.**
#:
#: `ANSWERED` is a fact about the device: it proves the management interface
#: was right, the node booted the generated config, and the address is the
#: one the tool was told.
#:
#: The other two prove nothing about WHY. A device that did not answer may
#: have a mistyped interface, may never have been booted with the config, or
#: may be at a different address — and the tool cannot tell which from the
#: outside. So the state records **what happened**, and the causes below are
#: offered as possibilities in the order they are worth checking. Recording
#: "wrong interface" on a timeout would be the classifier reading a
#: connection failure as a device verdict, which is the mistake the rotation
#: path already had to correct.
ANSWERED = "answered"
REFUSED_CREDENTIAL = "answered_but_refused_the_credential"
DID_NOT_ANSWER = "did_not_answer"


#: The only credential source that is correct during onboarding. An
#: ALLOWLIST of one, deliberately: a denylist of suspicious sources has to
#: anticipate every source `credentials.resolve()` might grow, and the one it
#: did not anticipate -- `profile:default` -- walked straight past it.
STAGED_CREDENTIAL_SOURCE = "device-override"


def _causes(state: str, mgmt_ip: str, interface: str, repo: str,
            hostname: str, cred_source: str = "") -> list:
    """Likely causes, most-worth-checking first, each with what settles it.

    Ordered by *what the operator cannot otherwise find out*. The management
    interface is first because it is the one thing the wizard could not
    validate at plan time -- a well-formed name for a port the model does
    not have renders, boots and goes unreachable, and nothing before this
    moment could have caught it.
    """
    console = ("On the node's console (a console server, its own port, or "
               "the console of whatever runs it), run:")
    if state == REFUSED_CREDENTIAL:
        causes = []
        # ANYTHING THAT IS NOT THE STAGED OVERRIDE IS A FINDING, and the
        # condition used to be a LIST of suspicious sources -- `none`,
        # `unresolved`, `caller` -- which is a denylist, so
        # `profile:default` walked past it. Measured 2026-09-24: the tool
        # reported `credential_source: "profile:default"`, knew perfectly well
        # it had fallen back to the list's default profile, and printed *"only
        # the credential is wrong"* with a console command.
        #
        # **A device mid-onboarding falling back to a profile is always
        # wrong**: the whole point of the staged bootstrap credential is that
        # the device has never had any other, so a profile cannot be right
        # even by accident. An allowlist of one says that; a denylist has to
        # anticipate every source `resolve()` might grow.
        if cred_source != STAGED_CREDENTIAL_SOURCE:
            # FIRST, because it is the one the tool can answer about itself.
            # Measured 2026-09-24: Netmiko with the staged password reached
            # the device on the first try while phase 2 reported
            # "Authentication to device failed" -- the credential was right
            # and never reached the connection. The diagnosis was correct
            # about the evidence ("something answered, so only the
            # credential is wrong") and wrong about the cause.
            fell_back = str(cred_source or "").startswith("profile:")
            causes.append({
                "cause": ("the tool fell back to a profile instead of the "
                          "staged bootstrap credential" if fell_back
                          else "the tool did not use the credential it holds"),
                "why": (f"the credential offered came from '{cred_source}' "
                        f"rather than the device override onboarding staged. "
                        + ("A device mid-onboarding has never held any "
                           "credential but the staged one, so a profile "
                           "cannot be right here even by accident: the "
                           "override is missing or is stored under a "
                           "different key than " + (mgmt_ip or "this address")
                           + ". "
                           if fell_back else "")
                        + f"Check that a credential resolves for {mgmt_ip}"),
                "command": "python scripts/nmas-check-credential "
                           f"--ip {mgmt_ip}",
                "where": "On the Mercury host:",
            })
        return causes + [{
            "cause": "the credential was rotated or never applied",
            "why": ("something answered SSH at this address, so the "
                    "interface and the address are right — only the "
                    "credential is wrong"),
            "command": "show running-config | include ^username",
            "where": console,
        }]

    return [
        {
            "cause": f"the management address is not on {interface or 'the chosen interface'}",
            "why": ("the interface name is checked for spelling and not "
                    "against the device, because the device did not exist "
                    "when the config was generated. A valid name for a port "
                    "this model does not have renders and boots and is "
                    "unreachable — this is the first thing to rule out"),
            "command": "show ip interface brief",
            "where": console,
        },
        {
            "cause": "the node did not boot the generated config",
            "why": ("an environment that injects its own user line ahead of "
                    "the startup config (an emulator, say) can leave the node "
                    "on the injected credential, healthy either way"),
            "command": "show running-config | include ^hostname|^username",
            "where": console,
        },
        {
            "cause": f"the address {mgmt_ip} is not the one it booted with",
            "why": "nothing has confirmed the address since it was typed",
            "command": f"ping {mgmt_ip}",
            "where": "From the Mercury host:",
        },
    ]


def _recovery(repo: str, hostname: str) -> dict:
    """How to get back in while the bootstrap credential is still staged.

    This is the reason 4C.2 stages it at all: between the device booting
    with the value and rotation replacing it, it is the only way in. The
    command is given with the **real repo path** rather than a placeholder,
    because an operator reading this is already having a bad day.
    """
    staged = staged_bootstrap_credential(repo, hostname)
    if not staged:
        return {"available": False,
                "note": ("no bootstrap credential is staged for this device "
                         "— either rotation completed and cleared it, or "
                         "onboarding never reached the credential step")}
    return {
        "available": True,
        "note": ("the one-time bootstrap credential is still staged. It is "
                 "what the node booted with, and the console accepts it."),
        "command": (
            'python -c "from modules.nsot.onboard import '
            'staged_bootstrap_credential; '
            f"print(staged_bootstrap_credential('{repo}', '{hostname}'))\""),
    }


def discover_dhcp_address(mac: str, reserved: str = "", kea=None) -> dict:
    """The address a DHCP device **actually holds**, from Kea's lease.

    ``{"ok", "address", "source", "reserved", "disagreement", "reason"}``

    **The lease, never the reservation.** A reservation is a statement of
    intent; a lease is a fact about the device. They are normally equal, which
    is the point of requiring one — and they can differ: a reservation edited
    after the device leased, or a device still holding an older lease.

    So when they disagree this **refuses and names both**. It is not a
    tiebreak: the tool cannot know which is right, and picking one would write
    an address into the inventory that something else disagrees with — two
    stores disagreeing, which is the shape the reservation precondition exists
    to prevent in the first place.

    And it never falls back to the reservation when there is no lease. *"What
    the device has"* has no answer then, and answering *"probably this"* is how
    an inventory acquires an address nobody verified.
    """
    try:
        if kea is None:
            from modules.integrations.kea import KeaIntegration

            kea = KeaIntegration()
        lease = kea.lease_for(mac)
    except Exception as exc:                   # noqa: BLE001
        log.warning("onboard: lease lookup failed for %s: %s", mac, exc)
        lease = {"state": "unknown", "address": "",
                 "error": f"{type(exc).__name__}: {exc}"}

    if lease["state"] == "unknown":
        return {"ok": False, "address": "", "source": "", "prefix_length": 0,
                "reserved": reserved,
                "disagreement": False, "reason": (
                    f"Kea could not be asked which address {mac} holds"
                    + (f" ({lease['error']})" if lease.get("error") else "")
                    + ". Refusing rather than using the reservation: that is "
                      "what the address was meant to be, not what the device "
                      "has.")}
    if lease["state"] != "found":
        return {"ok": False, "address": "", "source": "", "prefix_length": 0,
                "reserved": reserved,
                "disagreement": False, "reason": (
                    f"Kea holds no active lease for {mac}. The device has not "
                    "asked yet, or is not on the segment Kea answers on — "
                    "either way there is no address to verify against, and the "
                    "reservation is not a substitute for one.")}

    if reserved and lease["address"] != reserved:
        return {"ok": False, "address": lease["address"], "source": "lease",
                "prefix_length": lease.get("prefix_length") or 0,
                "reserved": reserved, "disagreement": True, "reason": (
                    f"the lease and the reservation disagree: Kea has {mac} on "
                    f"{lease['address']} and the reservation says {reserved}. "
                    "This is a finding, not a tiebreak — one of them is stale, "
                    "and writing either into the inventory would make two "
                    "stores disagree about the same device.")}

    return {"ok": True, "address": lease["address"], "source": "lease",
            # The subnet the lease belongs to. NetBox described the interface
            # as a /32 without it, which is a claim about the network rather
            # than about the address.
            "prefix_length": lease.get("prefix_length") or 0,
            "reserved": reserved, "disagreement": False, "reason": ""}


def verify_device(repo: str, hostname: str, list_name: str, *,
                  mgmt_ip: str = "", username: str = "admin",
                  password: str = "", secret: str = "",
                  device_type: str = "", interface: str = "",
                  online=None, reach=None, kea=None) -> dict:
    """Reach the device. **Reaching is the verification; failing is not.**

    Returns ``{"state", "answered", "prompt", "causes", "recovery",
    "error"}``.

    `online` and `reach` are injected so the whole diagnosis can be tested
    without a network, and so that this function does exactly one thing:
    turn two observations into an honest account of what is known.
    """
    from modules.nsot import manifest as _m

    identity, entry = _m.find_by_name(repo, hostname)
    if not identity:
        return {"state": DID_NOT_ANSWER, "answered": False, "causes": [],
                "recovery": {"available": False},
                "error": f"'{hostname}' is not in this list's manifest"}

    mgmt_ip = mgmt_ip or (entry or {}).get("mgmt_ip", "")

    # A DHCP DEVICE'S ADDRESS IS DISCOVERED, NOT READ FROM THE MANIFEST.
    #
    # The tool never wrote it, so `mgmt_ip` is empty here by construction, and
    # everything downstream -- the credential lookup, `online()`, `reach()` --
    # would have been handed "" and reported `did_not_answer` with a list of
    # causes every one of which is wrong.
    #
    # It comes from Kea's LEASE, not the reservation: the reservation is what
    # the address was meant to be and the lease is what the device has. A
    # disagreement refuses and names both rather than picking one.
    dhcp_note = ""
    dhcp_prefix = 0
    if not mgmt_ip and (entry or {}).get("address_source") in ("dhcp", "ztp"):
        found = discover_dhcp_address((entry or {}).get("mgmt_mac", ""),
                                      (entry or {}).get("reserved_address", ""),
                                      kea=kea)
        if not found["ok"]:
            return {"state": DID_NOT_ANSWER, "answered": False, "causes": [],
                    "recovery": {"available": False},
                    "error": found["reason"]}
        mgmt_ip = found["address"]
        dhcp_prefix = found.get("prefix_length") or 0
        dhcp_note = (f"address discovered from Kea's lease for "
                     f"{(entry or {}).get('mgmt_mac', '')}"
                     + (f", on a /{dhcp_prefix}" if dhcp_prefix else ""))

    # RESOLVE THE CREDENTIAL THE TOOL ALREADY HOLDS.
    #
    # The route took `password` from the request body and the banner sends
    # none -- correctly, since a browser must not carry a credential. So an
    # empty password reached Netmiko and the device refused it, and phase 2
    # reported "Authentication to device failed" while the right credential
    # sat in the store the whole time.
    #
    # `resolve()` is the reader, and the important part is WHICH store: the
    # device override is keyed on the management IP and written by
    # `bind_credentials_step`, so it is found **without touching the
    # inventory**. A pending device has no `devices.csv` row by design, so
    # anything resolving through `load_saved_devices()` cannot find it --
    # that would be the approval deadlock again, phase 2 needing the row
    # only phase 2 writes.
    cred_source = "caller"
    if not password:
        try:
            from modules import credentials

            found = credentials.resolve(mgmt_ip)
            if found.get("ok"):
                username = found.get("username") or username
                password = found.get("password") or ""
                secret = secret or found.get("secret") or ""
                cred_source = found.get("source", "resolver")
            else:
                cred_source = "none"
        except Exception as exc:               # noqa: BLE001
            log.error("verify: could not resolve a credential for %r: %s",
                      hostname, exc)
            cred_source = "unresolved"

    if online is None:
        from modules.connection import is_device_online as online
    if reach is None:
        from modules.connection import verify_device_connection as reach

    # The session driver: the caller's, else the plan's dialect through the ONE mapping (C453:
    # this defaulted to the C8000v's driver for every device). A dialect with no driver is
    # refused, naming it, rather than reached as another platform.
    if not device_type:
        driver, why = driver_for_plan(entry or {})
        if not driver:
            return {"state": DID_NOT_ANSWER, "answered": False, "causes": [],
                    "recovery": {"available": False}, "error": f"{hostname}: {why}"}
        device_type = driver

    prompt, state, error = "", DID_NOT_ANSWER, ""
    try:
        if online(mgmt_ip):
            try:
                prompt = reach(mgmt_ip, username, password, secret,
                               device_type)
                state = ANSWERED
            except Exception as exc:           # noqa: BLE001
                # Something is at the address and would not let us in. That
                # is a different fact from silence, and it rules out the two
                # causes an operator would otherwise start with.
                state = REFUSED_CREDENTIAL
                error = str(exc)
        else:
            error = f"no response from {mgmt_ip} on ICMP or TCP/22"
    except Exception as exc:                   # noqa: BLE001
        log.exception("verify: reachability check failed for %r", hostname)
        state = DID_NOT_ANSWER
        error = f"the reachability check itself failed: {exc}"

    return {
        "state": state,
        "answered": state == ANSWERED,
        "prompt": prompt,
        "mgmt_ip": mgmt_ip,
        # WHERE THE ADDRESS CAME FROM. For a DHCP device the tool never wrote
        # it, so "the address it verified" is a discovered fact and reporting
        # it as though it had been configured would hide which store to trust.
        "address_note": dhcp_note,
        # 0 means unknown, never 32. A host route for an address that is
        # really on a /24 is NetBox being wrong about the network.
        "prefix_length": dhcp_prefix,
        # WHICH credential was tried, never the value. "device-override"
        # means the one onboarding staged; "none" means the tool had none
        # and connected with an empty password, which is the failure this
        # field exists to make visible rather than diagnosable only by
        # reading code.
        "credential_source": cred_source,
        "interface": interface,
        "causes": [] if state == ANSWERED
                  else _causes(state, mgmt_ip, interface, repo, hostname,
                               cred_source),
        "recovery": {"available": False} if state == ANSWERED
                    else _recovery(repo, hostname),
        "error": error,
    }


#: The record commit's words, per operation source (C1180).
_RECORD_SUBJECT = "{source}: {host} verified and recorded in NetBox"


def commit_record(list_name: str, hostname: str, actor: str, *, source: str) -> dict:
    """Commit what an operation's last steps wrote to the manifest: the NetBox id and the
    promotion's `verified_at`, both after the operation's golden commit (C1180). One
    commit carries both, as the person who ran the operation; nothing is committed when
    the manifest did not change. ``{"ok", "commit", "error"}``; a failure is the caller's
    to say in its result, and undoes nothing."""
    from modules.nsot import repo as R

    got = R.save_manifest(list_name, _RECORD_SUBJECT.format(source=source, host=hostname),
                          actor=actor, source=source, devices=[hostname])
    if not got.get("ok"):
        log.error("%s: %s's manifest change was NOT committed: %s", source, hostname,
                  got.get("error"))
    return got


def record_detail(kept: dict, base: str) -> str:
    """A finished step's detail, naming the record's commit when one was made."""
    if not kept.get("commit"):
        return base
    return "; ".join(p for p in (base, f"recorded in commit {kept['commit'][:8]}") if p)


def keep_stopped(list_name: str, hostname: str, actor: str, *, at: str, source: str) -> str:
    """Commit what a run that stopped at step *at* had written to the manifest (C1468: the
    leased address or the NetBox id a Verify found, the identity an adoption gave): left
    uncommitted, it refuses every operation that needs a clean repository, such as Retire.
    Nothing is committed when this device's entry is as it was committed: another run's change is
    not this person's to record. "", or the words for a commit that failed, to add to the run's
    reason."""
    import os

    from modules.config import get_list_data_dir
    from modules.nsot import manifest as _m
    from modules.nsot import repo as R
    from modules.nsot.leased_address import committed_manifest

    repo = os.path.join(get_list_data_dir(list_name), "config_repo")
    identity, now = _m.find_by_name(repo, hostname)
    was, unread = committed_manifest(repo)
    if not unread and (was.get("devices") or {}).get(identity) == now:
        return ""
    kept = R.save_manifest(list_name, f"{source}: {hostname} stopped at {at}, its facts kept",
                           actor=actor or "unknown", source=source, devices=[hostname])
    if kept.get("ok"):
        return ""
    log.error("%s: %s's manifest change was NOT committed: %s", source, hostname,
              kept.get("error"))
    return f". Its manifest change was NOT committed: {kept.get('error') or 'no reason'}"


def record_unkept(hostname: str, done: str, kept: dict) -> str:
    """Why a run that did everything still is not `ok`: its record is not committed."""
    return (f"{hostname} is {done} and in the inventory, and its manifest change (the NetBox "
            f"id and verified time) was NOT committed: {kept.get('error') or 'no reason'}. "
            "Nothing was undone. Until .nsot/manifest.json is committed, an operation that "
            "needs a clean repository, such as Retire, refuses")


def verify_and_promote(repo: str, hostname: str, list_name: str, *,
                       actor: str = "", **kw) -> dict:
    """Phase 2 end to end: reach the device, and promote it if it answered.

    **Reaching the device is what verifies the management interface.** There
    is no earlier moment at which that can be established, which is why the
    wizard says the interface is unverified until this runs rather than
    implying the field was checked.

    Promotion is a separate function and is only called on `ANSWERED`, so
    the thing that decides and the thing that records stay apart.
    """
    promote_kw = {k: kw.pop(k) for k in ("device_type", "username",
                                         "password", "secret") if k in kw}
    seen = verify_device(repo, hostname, list_name, **dict(kw, **promote_kw))
    out = {"verify": seen, "promoted": False, "ok": False}
    if not seen.get("answered"):
        out["error"] = seen.get("error") or "the device did not answer"
        return out

    promoted = promote_device(repo, hostname, list_name, actor=actor,
                              **promote_kw)
    out["promote"] = promoted
    out["promoted"] = bool(promoted.get("ok"))
    out["ok"] = out["promoted"]
    if not out["ok"]:
        out["error"] = promoted.get("error", "promotion failed")
        return out

    # NETBOX, LAST, AND NEVER FATAL TO THE PROMOTION.
    #
    # The device has answered and is in the inventory; those are facts about
    # the network and they are already recorded. A NetBox write that fails
    # afterwards is a synchronisation problem with an external system, and
    # failing the whole run for it would put the device back in a pending
    # state it has demonstrably left.
    #
    # Deferred rather than skipped when there is no capture yet, and the
    # distinction is reported: `deferred` says the import has not run and
    # why, where a bare skip would read as "nothing to do".
    out["netbox"] = create_netbox_record(repo, hostname, list_name, actor=actor,
                                         authority=f"Verify by {actor or 'unknown'}")
    if out["netbox"].get("device_id") is not None:
        from modules.nsot import manifest as _m

        identity, _entry = _m.find_by_name(repo, hostname)
        if identity:
            _m.upsert_device(repo, identity, hostname,
                             netbox_id=out["netbox"]["device_id"])
    # The promotion's `verified_at` and the NetBox id, committed (C1180); a failure is
    # said, and undoes nothing.
    out["record_commit"] = commit_record(list_name, hostname, actor, source="onboarding")
    if not out["record_commit"]["ok"]:
        out["error"] = record_unkept(hostname, "promoted", out["record_commit"])
    return out


def bootstrap_artifact(repo: str, hostname: str) -> dict:
    """Re-render the config a pending device was onboarded with.

    **Nothing stores the config, and that is deliberate.** It is derived
    from committed intent (address, mask, interface, gateway, domain,
    platform) plus the staged bootstrap credential — so it exists exactly
    while the credential does, which is exactly the window in which it is
    useful. After rotation the device holds a different credential and the
    old config would not log in; producing it then would be handing over
    something that looks usable and is not.

    **Why not `intended/`.** That directory is committed, so writing this
    there would put the bootstrap credential in git in the clear, on a repo
    that may have a remote. Masking it would make the file useless for its
    one purpose — a node cannot boot a masked password — so `intended/` is
    wrong in both directions, and neither is a matter of preference.

    Returns ``{"ok", "config", "reason"}``.
    """
    from modules.nsot import hostvars

    staged = staged_bootstrap_credential(repo, hostname)
    if not staged:
        return {"ok": False, "config": "", "reason": (
            f"no bootstrap credential is staged for '{hostname}'. Either "
            f"rotation completed and cleared it — in which case the device "
            f"has a different credential and this config would no longer "
            f"log in — or onboarding never reached the credential step.")}

    committed = hostvars.read_committed(repo, hostname) or {}
    params = committed.get("bootstrap") or {}

    # COMPLETENESS IS JUDGED PER SOURCE. A DHCP device's committed set is
    # source + interface + mac + domain, and it is complete without an
    # address; checking `address` alone made that state indistinguishable from
    # a device onboarded before any of these were recorded, and reported it
    # with the one explanation the check knew — *abandon and re-create* —
    # which would have destroyed a correct device and produced the identical
    # result the second time.
    #
    # A document with NO source key predates the field: `address` present then
    # means static and is complete, and `address` absent is the genuine legacy
    # state the message below was written for. So the legacy message survives,
    # and now only fires when it is true.
    source = (params.get("source") or ("static" if params.get("address")
                                       else "")).strip()
    if source in ("dhcp", "ztp"):
        if not params.get("interface"):
            return {"ok": False, "config": "", "reason": (
                f"'{hostname}' is a DHCP device with no committed interface. "
                "The address comes from Kea, but the interface it lands on is "
                "chosen and never defaulted, so the config cannot be "
                "re-derived without it.")}
    elif not params.get("address"):
        return {"ok": False, "config": "", "reason": (
            f"'{hostname}' has no committed bootstrap parameters, so the "
            f"config cannot be re-derived. Devices onboarded before these "
            f"were recorded are in this state; abandon and re-create.")}

    try:
        from modules.nsot.bootstrap_config import render_bootstrap
        from modules.nsot.device_environment import Environment

        # A record from before C663 step 3 carries no environment: rendered then, the
        # platform's own rules stood in for it, and that render is what this one reproduces
        # only where the device's environment matched them. Said in the reason when absent.
        config = render_bootstrap(
            params.get("platform", ""), hostname=hostname, username="admin",
            secret=staged, domain=params.get("domain", "example.net"),
            mgmt_interface=params.get("platform_mgmt_interface", ""),
            environment=Environment.from_record(params.get("environment") or {}),
            manager_interface=params.get("interface", ""),
            # The same explicit sentinel the plan uses, so a re-render is
            # byte-identical to what the node booted.
            manager_address=("dhcp" if source in ("dhcp", "ztp")
                             else params.get("address", "")),
            manager_mask=("dhcp" if source in ("dhcp", "ztp")
                          else params.get("mask", "")),
            manager_gateway=params.get("gateway", ""),
            generate_ssh_key=(source in _ztp_sources()),
            injects_user=(False if source in _ztp_sources() else None),
            gateway_route=params.get("gateway_route", True) is not False)
    except Exception as exc:                   # noqa: BLE001
        log.error("onboard: could not re-render bootstrap for %r: %s",
                  hostname, exc)
        return {"ok": False, "config": "", "reason": str(exc)}

    return {"ok": True, "config": config, "reason": ""}


# ---------------------------------------------------------------------------
# Phase 2, in full
# ---------------------------------------------------------------------------

#: The order, and **promotion is last because it is the claim**.
#:
#: 4C.3 ordered phase 1 by what a failure leaves behind and put the only
#: durable, publishing step last among the fallible. Phase 2 had promotion
#: SECOND of three, so the one step that changes what the operator sees ran
#: before the four that do the work — and a device could sit promoted with a
#: throwaway password, no golden, no NetBox record and the read-write
#: community still on it, reporting `ok: true`.
#:
#: Two independent arguments put promotion last, which is why it is not a
#: preference:
#:
#: 1. **4C.3's rule, unchanged.** The visible, durable change goes last.
#: 2. **Rotation forces it anyway.** The CSV row must carry the ROTATED
#:    credential, so it cannot be written before rotation without being
#:    wrong — which is exactly what happened.
#:
#: `promoted` is therefore not a state a partial run can reach. See
#: `test_onboard_phase_two.py`, whose control moves promotion earlier and
#: asserts the suite notices.
#: The monitoring profile is sent after the RW removal and before the save
#: and the first golden (P.9 step c), so the first golden records it.
#: Promotion is the last step, and the last that can leave the device pending. The `oxidized`
#: step that followed it (C512: its router.db row) went with Oxidized (Phase 3 step 2,
#: 2026-10-08): the onboarding's golden commit is the backup.
PHASE_TWO_STEPS = ("verify", "capture", "rotate", "remove_rw", "profile", "persist",
                   "golden", "netbox", "promote")
#: Each of PHASE_TWO_STEPS in a step's few words on THE stepper (Verify's result).
PHASE_TWO_WORDS = {"verify": "Reached, logged in", "capture": "Config read",
                   "rotate": "Credential rotated", "remove_rw": "RW community removed",
                   "profile": "Profile sent", "persist": "Saved to startup",
                   "golden": "First saved config", "netbox": "NetBox record", "promote": "Promoted"}

#: Verify drawn as its stages (C3163, `run_stepper.stages`): ``(key, name, its steps)``.
PHASE_TWO_STAGES = (("reached", "Reached", ("verify", "capture")),
                    ("secured", "Secured", ("rotate", "remove_rw")),
                    ("configuring", "Configuring", ("profile", "persist")),
                    ("done", "Done", ("golden", "netbox", "promote")))


def phase_two_run(host: str, out: dict):
    """Verify's result on THE stepper (`modules.run_stepper`; the one stepper, 2026-10-12),
    as its stages:
    each of PHASE_TWO_STEPS done with its detail, the step it stopped at (`stopped_at`)
    failed with its reason, the rest not reached. None when it recorded no steps (a refusal
    before phase two began)."""
    from modules import run_stepper as RS

    rows = {r.get("step"): r for r in (out or {}).get("steps") or []}
    if not rows:
        return None
    stopped, after = out.get("stopped_at"), False
    steps = []
    for k in PHASE_TWO_STEPS:
        r, words = rows.get(k) or {}, PHASE_TWO_WORDS.get(k, k)
        detail = r.get("detail", "")
        if after:
            steps.append(RS.step(k, words, "not_reached"))
        elif k == stopped:
            after = True
            why = out.get("reason") or "no reason recorded"
            steps.append(RS.step(k, words, "failed", note=(
                detail if detail and not r.get("ok") and detail != "did not run" else why)))
        else:
            steps.append(RS.step(k, words, "done" if r.get("ok") else "not_reached",
                                 note=detail))
    return RS.ended_stages(RS.card([RS.row(host, "done" if out.get("ok") else "failed", steps)],
                                   label="Verify", key="verify"), PHASE_TWO_STAGES)


def capture_config(mgmt_ip: str, username: str, password: str, secret: str,
                   device_type: str) -> dict:
    """Read the device's running config. Returns ``{"ok", "config", "error"}``.

    Held **in memory** by the caller until the RW community has been removed
    from the device — the golden is the approved record of what a device
    should look like, and its first version must not be a state we
    deliberately do not want, preserved in history where a remote may
    publish it.
    """
    from modules.connection import connection_params

    try:
        from modules.connection import open_ssh

        conn = open_ssh(connection_params(
            {"device_type": device_type, "ip": mgmt_ip, "username": username},
            password=password, secret=secret), owner="onboard:capture")
        try:
            conn.enable()
            config = conn.send_command("show running-config",
                                       read_timeout=_read_timeout())
        finally:
            conn.disconnect()
    except Exception as exc:                   # noqa: BLE001
        log.error("phase2: capture failed for %s: %s", mgmt_ip, exc)
        return {"ok": False, "config": "", "error": str(exc)}

    if len(config.splitlines()) < 10:
        # The same guard the rotation path applies: a short read is a failed
        # command, not a small config, and committing it would replace a
        # device's record with an error message.
        return {"ok": False, "config": config, "error": (
            f"the capture was {len(config.splitlines())} lines — that is a "
            f"failed read, not a configuration")}
    return {"ok": True, "config": config, "error": ""}


def _phase_two_fingerprint(config: str, profile: dict, rw_remove: list) -> str:
    """What Verify's confirm is bound to (P.9 step c): the capture the plan
    read, the profile's program computed from it, and the RW lines it
    removes. Recomputed from the capture phase 2 takes, so a device or a
    profile that moved since the preview sends nothing."""
    import hashlib

    h = hashlib.sha256()
    for part in (hashlib.sha256((config or "").encode()).hexdigest(),
                 (profile or {}).get("fingerprint") or "no-profile-program",
                 "\n".join(rw_remove or [])):
        h.update(part.encode())
        h.update(b"\0")
    return h.hexdigest()[:16]


def _profile_for(repo: str, list_name: str, hostname: str, entry: dict, config: str) -> dict:
    from modules.nsot import profile_apply

    return profile_apply.for_capture(list_name, hostname, entry.get("platform", ""),
                                     entry.get("role", ""), config, repo=repo)


#: C1400 (0d, 2026-10-19, measured once on an IOS-XE 17 C8000v): probe-zr4 fetched its
#: bootstrap at 21:41:13; Verify's preview at 21:41:45 (32 s after) met one SSH key and kept it
#: on first contact; its own capture at 21:42:02 (49 s after) met another, the device having
#: made its key anew while it applied the bootstrap, and was refused. Verify's first contact
#: with a ZTP device therefore waits until its last fetch is this far behind: about 2.5x the
#: 49 s measured (the bounds rule). Why the key changes after SSH first answers is unmeasured.
KEY_SETTLE_S = 120


def ztp_key_settling(entry: dict, list_name: str, *, hostname: str = "", now=None,
                     progress=None, held=None) -> str:
    """Why Verify must wait before it reaches a ZTP device, or "" (C1400). Only a ZTP device
    with no SSH key kept for its address yet: its first contact keeps the key it meets, and a
    key made anew moments later refuses every session after. Reaches nothing: the fetch time
    is the responder's own record (`ztp.progress`), the key the host-key store's."""
    if entry.get("address_source") != "ztp":
        return ""
    from modules import host_keys
    from modules.nsot import ztp

    ip = entry.get("reserved_address") or entry.get("mgmt_ip") or ""
    try:
        if ip and (held or host_keys.held)(ip):
            return ""                 # a key is kept: every session is compared with it
    except host_keys.HostKeyStoreUnreadable:
        return ""                     # the session's own policy refuses, naming the store
    fetch = ((progress or ztp.progress)(entry, list_name=list_name) or {}).get("fetch") or {}
    if fetch.get("state") != "fetched":
        return ""                     # Verify's own reach says what is wrong
    at = host_keys._epoch(fetch.get("at"))                                 # noqa: SLF001
    now = time.time() if now is None else now
    ready = at + KEY_SETTLE_S
    if not at or now >= ready:
        return ""
    return (f"'{hostname or entry.get('name', '')}' fetched its bootstrap at {fetch.get('at')} "
            f"({int(now - at)} s ago), and a ZTP'd device can make a new SSH key while it "
            "applies it (measured: 32 to 49 s after the fetch); Verify keeps the first key it "
            "meets, so it waits until "
            # C3290: the instants; the pending page draws the refusal through `times`.
            f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ready))} "
            f"({KEY_SETTLE_S} s after the fetch, {int(ready - now) + 1} s from now). "
            "Nothing was reached")


def phase_two_plan(repo: str, hostname: str, list_name: str, *, online=None, reach=None,
                   capture=None) -> dict:
    """VERIFY'S PREVIEW (P.9 step c; the operator's decision 1, 2026-09-30:
    "Verify becomes a preview and a confirm, because phase 2 now sends a
    program"). It READS the device, as Verify always has, and sends nothing:
    it reaches it, captures it with the staged credential, and computes what
    phase 2 would send, which is the RW removal and the network's monitoring
    profile (`profile_apply.for_capture`). The rotation's program is the
    rotation's own, its password never shown.

    ``{"ok", "reason", "verify", "mgmt_ip", "platform", "role", "rw",
    "profile", "fingerprint"}``. ``profile`` carries the masked program and
    never the truthful one; the fingerprint is what Verify's confirm sends
    back. One device, one capture: synchronous, like the persist preview."""
    from modules.netbox_guard import writes_allowed
    from modules.nsot import manifest as _m
    from modules.redact import redact_positional

    out = {"ok": False, "device": hostname, "list": list_name, "reason": ""}
    identity, entry = _m.find_by_name(repo, hostname)
    if not identity:
        out["reason"] = f"'{hostname}' is not in this list's manifest"
        return out
    if entry.get("verified_at"):
        out["reason"] = f"'{hostname}' is already promoted: phase 2 has run for it"
        return out
    if not entry.get("onboarded_at"):
        # Refused before anything is reached: Verify is onboarding's phase 2,
        # and a managed device is changed through the deploy path.
        out["reason"] = (f"'{hostname}' is not being onboarded: Verify is phase 2 of "
                         "onboarding, and nothing was reached")
        return out
    settling = ztp_key_settling(entry, list_name, hostname=hostname)
    if settling:
        out["reason"] = settling
        return out
    platform = entry.get("platform", "")
    try:
        from modules.nsot.platform import netmiko_type_for_dialect

        device_type = netmiko_type_for_dialect(platform)
    except Exception as exc:                   # noqa: BLE001
        out["reason"] = f"no Netmiko driver for '{platform}': {exc}"
        return out
    seen = verify_device(repo, hostname, list_name, mgmt_ip=entry.get("mgmt_ip", ""),
                         device_type=device_type, online=online, reach=reach)
    out["verify"] = seen
    if not seen.get("answered"):
        out["reason"] = seen.get("error") or "the device did not answer"
        return out
    mgmt_ip = seen.get("mgmt_ip") or entry.get("mgmt_ip", "")
    from modules import credentials

    found = credentials.resolve(mgmt_ip) or {}
    cap = (capture or capture_config)(mgmt_ip, found.get("username", "admin"),
                                      found.get("password", ""), found.get("secret", ""),
                                      device_type)
    if not cap.get("ok"):
        out["reason"] = cap.get("error") or "the capture failed"
        return out
    config = cap["config"]
    rw = rw_removal_plan(config)
    prof = _profile_for(repo, list_name, hostname, entry, config)
    out.update(ok=True, mgmt_ip=mgmt_ip, platform=platform, role=entry.get("role", ""),
               capture_lines=len(config.splitlines()), writes_allowed=writes_allowed(),
               rw={"remove": [redact_positional(l) for l in rw["remove"]],
                   "keep": len(rw["keep"])},
               profile={k: v for k, v in prof.items() if k != "commands"},
               fingerprint=_phase_two_fingerprint(config, prof, rw["remove"]))
    return out


def send_profile_program(mgmt_ip: str, username: str, password: str, secret: str,
                         device_type: str, commands: list) -> dict:
    """Send the confirmed profile program, once, on its own session. Its
    errors are read with the deploy's pattern, so a rejected line is a failed
    step, never a success. ``{"ok", "error"}``."""
    from modules.connection import connection_params
    from modules.pipeline import IOS_ERROR_PATTERN

    try:
        from modules.connection import open_ssh

        conn = open_ssh(connection_params(
            {"device_type": device_type, "ip": mgmt_ip, "username": username},
            password=password, secret=secret), owner="onboard:profile")
        try:
            conn.enable()
            conn.send_config_set(commands, read_timeout=_read_timeout(),
                                 error_pattern=IOS_ERROR_PATTERN)
        finally:
            conn.disconnect()
    except Exception as exc:                   # noqa: BLE001
        log.error("phase2: the profile program failed for %s: %s", mgmt_ip, exc)
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "error": ""}


def _credential_form(line: str) -> str:
    """A username line with its credential value replaced: the FORM, never
    the value (a guard against a credential must not become a second place
    it lives)."""
    return re.sub(r"((?:secret|password)\s+\d+\s+)\S+", r"\1<value>", line.strip())


def persist_on_device(mgmt_ip: str, username: str, password: str, secret: str,
                      device_type: str, *, connect=None) -> dict:
    """Save the running config ON THE DEVICE, then prove it: the startup
    config must carry every `username` line the running config holds,
    verbatim. ``{"ok", "state", "detail"}`` with state ``persisted |
    not_persisted | unknown``.

    P.6 M4: phase 2 rotated the credential, recorded it, committed intent,
    created NetBox, promoted and returned 200, while the device's startup
    config was "not present": the only copy of the working credential was in
    volatile memory, one reload from a configless node and an account NMAS
    held a credential for that no longer existed. Nothing on this path had
    ever saved a device (no `write memory` anywhere in rotation or
    onboarding). `rotate()` said so, in a state phase 2 did not read
    (`rotated_persistence_not_attempted`).

    Compared against the RUNNING config's line, never what was sent: a
    type-9 secret is salted, so the stored form cannot be recomputed. That is
    `verify_startup_carries_current()`'s question, asked of the device
    instead of a file.
    """
    from modules.connection import connection_params

    out = {"ok": False, "state": "unknown", "detail": ""}
    try:
        if connect is None:
            from modules.connection import open_ssh

            def connect(**params):
                return open_ssh(params, owner="onboard:startup_config")
        conn = connect(**connection_params(
            {"device_type": device_type, "ip": mgmt_ip, "username": username},
            password=password, secret=secret))
        try:
            from modules.nsot import device_ops

            conn.enable()
            conn.save_config()
            # The read-back begins: a stepper reading the hold's trail (Save's, C605) times the
            # save and the read-back apart. A thread holding nothing notes nothing.
            device_ops.note("read_back")
            startup = conn.send_command("show startup-config", read_timeout=_read_timeout())
            running = conn.send_command("show running-config | include ^username",
                                        read_timeout=_read_timeout())
        finally:
            conn.disconnect()
    except Exception as exc:                   # noqa: BLE001
        # The type always (C1488): a Save All failure raised with an empty message, and the
        # reason read "could not run: " with nothing after it.
        why = f"{type(exc).__name__}: {exc}" if str(exc) else f"{type(exc).__name__} (no message)"
        log.error("phase2: persisting on %s failed: %s", mgmt_ip, why)
        out["detail"] = f"the save or its read-back could not run: {why}"
        return out

    out.update(startup_carries(startup, running, after_save=True))
    return out


def startup_carries(startup: str, running: str, *, after_save: bool = False) -> dict:
    """PURE: does *startup* carry every `username` line *running* holds,
    verbatim? ``{"ok", "state", "detail"}``, state ``persisted |
    not_persisted | unknown``. The ONE judgement, used by the save path
    (`persist_on_device`) and by the read-only check (the hourly job), so the
    two cannot disagree about what "carries" means. Details name each line's
    FORM, never its value."""
    held = [l.rstrip() for l in (running or "").splitlines() if l.startswith("username ")]
    if not held:
        return {"ok": False, "state": "unknown",
                "detail": "the running config shows no username line, so what the "
                          "startup config should carry is unknown"}
    if "startup-config is not present" in (startup or "") or not (startup or "").strip():
        return {"ok": False, "state": "not_persisted",
                "detail": ("after write memory the device still has NO startup config"
                           if after_save else "the device has NO startup config: a reload "
                           "boots it with no credential Mercury holds")}
    stored = {l.rstrip() for l in startup.splitlines()}
    missing = [l for l in held if l not in stored]
    if missing:
        return {"ok": False, "state": "not_persisted",
                "detail": ("the startup config does not carry "
                           + "; ".join(_credential_form(l) for l in missing))}
    return {"ok": True, "state": "persisted",
            "detail": "the startup config carries " + "; ".join(_credential_form(l) for l in held)}


def check_startup(mgmt_ip: str, username: str, password: str, secret: str,
                  device_type: str, *, connect=None) -> dict:
    """READ-ONLY: the same judgement as `persist_on_device`, with NO save. Two
    show commands. What the hourly job asks (C53)."""
    from modules.connection import connection_params

    try:
        if connect is None:
            from modules.connection import open_ssh

            def connect(**params):
                return open_ssh(params, owner="onboard:startup_config")
        conn = connect(**connection_params(
            {"device_type": device_type, "ip": mgmt_ip, "username": username},
            password=password, secret=secret))
        try:
            conn.enable()
            startup = conn.send_command("show startup-config", read_timeout=_read_timeout())
            running = conn.send_command("show running-config | include ^username",
                                        read_timeout=_read_timeout())
        finally:
            conn.disconnect()
    except Exception as exc:                   # noqa: BLE001
        return {"ok": False, "state": "unknown",
                "detail": f"could not ask: {type(exc).__name__}: {exc}"}
    return startup_carries(startup, running)


def _record_native_persist(hostname: str, pers: dict, actor: str, *, via: str,
                           list_name: str) -> None:
    """A row in the rotation record, so job health's rotation row reads what happened on
    the DEVICE: SAFE only when the startup read-back matched. Its state is the SAVE's own
    (`cr.SAVE_STATES`), never a rotation's: a save rotates nothing, and wrote
    `rotated_and_persisted` until C362 (History drew a rotation that never happened)."""
    from modules.nsot import credential_rotation as cr

    state = (cr.SAVE_PERSISTED if pers.get("ok") else
             cr.SAVE_NOT_PERSISTED if pers.get("state") == "not_persisted" else
             cr.SAVE_UNVERIFIED)
    cr.record_outcome("persist", {
        "device": hostname, "actor": actor, "via": via, "state": state,
        "pending": via == "onboarding phase 2",    # Verify again, not Persist… (C1214)
        "persistence": [{"name": "device_startup_config", "ok": bool(pers.get("ok")),
                         "detail": pers.get("detail", "")}]}, list_name=list_name)


def _read_timeout() -> int:
    # The Default network's: these device sessions hold no list (C462).
    from modules.list_settings import default_layer

    return int(default_layer("nsot_config_read_timeout", 120) or 120)


def remove_rw_communities(mgmt_ip: str, username: str, password: str,
                          secret: str, device_type: str,
                          config: str) -> dict:
    """Send the `no snmp-server community …` lines, verbatim.

    Wires `rw_removal_plan()`, which had no production caller. The lines are
    the device's own, verbatim: a rebuilt line drops the ACL, and
    `no snmp-server community public RW` against a device whose line reads
    `… RW 99` is a command that does not match.

    Returns ``{"ok", "removed", "kept", "error"}``. **Nothing to remove is a
    success** — an emulated node may arrive with an RW community, a real one
    may not, and refusing would make the common case an error.
    """
    plan = rw_removal_plan(config)
    out = {"ok": True, "removed": [], "kept": plan["keep"], "error": ""}
    if not plan["remove"]:
        return out

    from modules.connection import connection_params

    try:
        from modules.connection import open_ssh

        conn = open_ssh(connection_params(
            {"device_type": device_type, "ip": mgmt_ip, "username": username},
            password=password, secret=secret), owner="onboard:remove_rw")
        try:
            conn.enable()
            conn.send_config_set(plan["remove"], read_timeout=_read_timeout())
        finally:
            conn.disconnect()
    except Exception as exc:                   # noqa: BLE001
        log.error("phase2: RW removal failed for %s: %s", mgmt_ip, exc)
        return {"ok": False, "removed": [], "kept": plan["keep"],
                "error": str(exc)}

    out["removed"] = list(plan["remove"])
    return out


def _holds_the_device(func):
    """Phase two holds its device for the whole phase (C98): it reaches,
    rotates, removes a community and saves, so a deploy or a rotation from
    the host shell must not run beside it. Refused before any step, naming
    the holder, in phase two's own shape."""
    import functools

    @functools.wraps(func)
    def wrapper(repo, hostname, list_name, *args, actor="", **kw):
        from modules.nsot import device_ops

        try:
            with device_ops.hold(list_name, hostname, "onboard", actor or "unknown",
                                 detail="phase two"):
                return func(repo, hostname, list_name, *args, actor=actor, **kw)
        except device_ops.DeviceBusy as exc:
            reason = str(exc)
            log.warning("onboard: phase 2 for %s refused: %s", hostname, reason)
            return {"ok": False, "reason": reason,
                    "steps": [{"step": s, "ok": False, "detail": "did not run"}
                              for s in PHASE_TWO_STEPS],
                    "remaining": [{"step": s, "why": reason} for s in PHASE_TWO_STEPS]}
    return wrapper


@_holds_the_device
def run_phase_two(repo: str, hostname: str, list_name: str, *, actor: str = "",
                  actor_kind: str = "", online=None, reach=None,
                  capture=None, rotate=None, remove_rw=None, persist=None,
                  save=None, netbox=None, promote=None, confirmed: str = None,
                  send_profile=None, permit_writes: bool = False) -> dict:
    """Finish onboarding a pending device. **`ok` means all of it.**

    Returns ``{"ok", "steps", "remaining", "reason", ...}`` with one entry
    per :data:`PHASE_TWO_STEPS`. A step that did not run is reported as not
    run, with the reason the previous one gave — a phase that stops halfway
    and reports the steps that did succeed is the defect this replaces.

    **A partial run leaves the device PENDING.** Promotion is the last step
    and is the only thing that clears `verified_at` and writes the inventory
    row, so there is no path to "promoted" that does not pass through every
    step before it. That is not a convention; it is the order, and a control
    in the tests moves promotion earlier and asserts the suite notices.

    Every collaborator is injected for the same reason `run_onboarding`'s
    are: the ordering and the failure behaviour are the thing under test,
    and a test that has to reach a device to check them is not a test.
    """
    from modules.nsot import manifest as _m

    result = {"ok": False, "device": hostname, "list": list_name,
              "steps": [], "remaining": [], "reason": "", "promoted": False}

    from modules.nsot import device_ops

    def _step(name, ok, detail="", **extra):
        row = {"step": name, "ok": bool(ok), "detail": detail}
        row.update(extra)
        result["steps"].append(row)
        device_ops.note(name)          # progress on the held device (C98)
        return bool(ok)

    def _finish():
        """**The one place `ok` is decided, and it is decided FROM the steps.**

        `_stop` used to set `result["ok"] = False` itself, so the computation
        below was never the thing that decided anything — and a control that
        forced `ok = True` at the end passed the whole suite. A field named
        for the whole must be computed from the whole, or the next edit sets
        it beside them and nothing notices.
        """
        result["ok"] = bool(result["steps"]) and all(r["ok"]
                                                     for r in result["steps"])
        return result

    def _stop(name, reason):
        """Record why, and name every step that therefore did not run.

        LOGGED, because M4 found the reason carried only in a response body
        the browser then overwrote, while the app log held the status and
        nothing else."""
        log.warning("onboard: phase 2 for %s stopped at %s: %s", hostname, name, reason)
        result["reason"] = reason
        result["stopped_at"] = name    # THE stepper draws this step failed (phase_two_run)
        ran = {r["step"] for r in result["steps"]}
        for step in PHASE_TWO_STEPS:
            if step not in ran:
                result["steps"].append({"step": step, "ok": False,
                                        "detail": "did not run"})
                result["remaining"].append({"step": step, "why": reason})
        # Promoted, it was recorded, or the reason already says why it was not.
        if (not result.get("promoted")
                and any(r["step"] == "verify" and r["ok"] for r in result["steps"])):
            result["reason"] += keep_stopped(list_name, hostname, actor, at=name,
                                             source="onboarding")
        return _finish()

    identity, entry = _m.find_by_name(repo, hostname)
    if not identity:
        return _stop("verify", f"'{hostname}' is not in this list's manifest")
    if entry.get("verified_at"):
        return _stop("verify", f"'{hostname}' is already promoted — phase 2 "
                               f"has run for it")

    mgmt_ip = entry.get("mgmt_ip", "")
    platform = entry.get("platform", "")
    try:
        from modules.nsot.platform import netmiko_type_for_dialect

        device_type = netmiko_type_for_dialect(platform)
    except Exception as exc:                   # noqa: BLE001
        return _stop("verify", f"no Netmiko driver for '{platform}': {exc}")

    # ---- 1. verify ------------------------------------------------------
    seen = (verify_device if online is None and reach is None
            else verify_device)(repo, hostname, list_name, mgmt_ip=mgmt_ip,
                                device_type=device_type, online=online,
                                reach=reach)
    result["verify"] = seen
    if not _step("verify", seen.get("answered"), seen.get("state", ""),
                 credential_source=seen.get("credential_source", "")):
        return _stop("verify", seen.get("error") or "the device did not answer")

    # ADOPT THE ADDRESS VERIFICATION ACTUALLY USED.
    #
    # For a DHCP device the manifest had none and `verify_device` discovered it
    # from Kea's lease. Without this line every step below -- the credential
    # lookup, the capture, the RW removal, the golden, the CSV row -- would go
    # on using the empty string the manifest gave, and the six of them would
    # fail for a reason none of them could name.
    #
    # `verify_device` is the one place that resolves it, so this is adoption
    # rather than a second derivation.
    mgmt_ip = seen.get("mgmt_ip") or mgmt_ip
    mgmt_prefix = seen.get("prefix_length") or 0
    result["mgmt_ip"] = mgmt_ip
    if seen.get("address_note"):
        result["address_note"] = seen["address_note"]
        # Recorded on the manifest so the pending banner, the inventory and
        # NetBox all name one address afterwards -- the device holds it now,
        # and until this point nothing in the tool did.
        try:
            from modules.nsot import manifest as _mm

            identity = _mm.find_by_name(repo, hostname)[0]
            if identity:
                _mm.upsert_device(repo, identity, hostname, mgmt_ip=mgmt_ip,
                                  mgmt_prefix_len=mgmt_prefix)
        except Exception as exc:               # noqa: BLE001
            log.warning("onboard: could not record %s's leased address: %s",
                        hostname, exc)

    # NO STEP PASSES A CREDENTIAL TO ANOTHER STEP. Each reads it from the
    # override, which is where phase 1 put it and where rotation replaces
    # it — so none of them can pass an empty one, which is how the CSV row
    # came to hold nothing.
    def _cred():
        from modules import credentials

        found = credentials.resolve(mgmt_ip) or {}
        return (found.get("username", "admin"), found.get("password", ""),
                found.get("secret", ""))

    user, pw, sec = _cred()

    # ---- 2. capture, held in memory -------------------------------------
    cap = (capture or capture_config)(mgmt_ip, user, pw, sec, device_type)
    if not _step("capture", cap.get("ok"),
                 f"{len(cap.get('config', '').splitlines())} lines"):
        return _stop("capture", cap.get("error") or "the capture failed")
    config = cap["config"]

    # WHAT WAS CONFIRMED (P.9 step c): the preview's fingerprint, recomputed
    # from THIS capture. A device or a profile that moved since the preview
    # sends nothing at all, not even the rotation. With no confirmation (a
    # caller that never previewed) the profile is not sent, and says so.
    profile = _profile_for(repo, list_name, hostname, entry, config)
    result["profile_plan"] = {k: v for k, v in profile.items() if k != "commands"}
    if confirmed is not None:
        now = _phase_two_fingerprint(config, profile, rw_removal_plan(config)["remove"])
        if now != confirmed:
            return _stop("rotate", (
                f"the device or the monitoring profile changed since the preview "
                f"(confirmed {confirmed}, now {now}): nothing was sent. Preview "
                f"Verify again"))
    # NETBOX WRITES, ASKED BEFORE ANYTHING IS SENT (C2548): step 6 records the device there, and
    # with the switch off this run rotated the device's credential and then stopped. The
    # confirm's box (*permit_writes*) turns the switch on here, what was previewed holding.
    if netbox is None:
        from modules import netbox_ops

        refused = netbox_ops.permitted(permit_writes, actor, f"Verify of {hostname}")
        if refused:
            return _stop("rotate", f"{refused}. Nothing was sent")

    # ---- 3. rotate, and record in the same act ---------------------------
    # A DEVICE DICT CARRIES ITS CREDENTIALS FERNET-ENCRYPTED, like a CSV row.
    #
    # The first version omitted them entirely, and `preflight` refused with
    # `failed_before_any_change` — the lockout defence working, and the
    # result said only that. The check that failed was
    # `live_user_line_read`: `live_user_line()` does
    # `decrypt_field(device.get("password", ""))` and opens a session,
    # because the program depends on whether the account holds a `secret` or
    # a `password` **on the device now**, not in a stored capture. With no
    # password key it connected with "" and the device refused it.
    #
    # The deadlock reappearing at a check the parameterisation did not
    # reach: `device`, `capture` and `record` covered where the device comes
    # from and where the credential is written, and not the credential the
    # device dict itself carries. Encrypted rather than plaintext because
    # that is the established shape — the inventory adapter returns
    # credentials still encrypted "because callers decrypt at use", and
    # `decrypt_field` is what this one calls.
    from modules.device import fernet

    device_row = {"hostname": hostname, "ip": mgmt_ip, "username": user,
                  "device_type": device_type, "platform": platform,
                  "password": fernet.encrypt(pw.encode()).decode() if pw else "",
                  "secret": fernet.encrypt(sec.encode()).decode() if sec else ""}
    rot = (rotate or finish_bootstrap)(
        repo, hostname, list_name,
        confirmed_fingerprint=_phase_two_confirmation(),
        actor=actor, actor_kind=actor_kind,
        device=device_row, capture=config, record="override")
    result["rotate"] = rot
    # THE STATE IS NOT THE REASON, and the reason is not only in the checks.
    #
    # The first version read `preflight_checks` alone, so a refusal from any
    # of rotate's OTHER exits — the confirmation mismatch, an entry-kind
    # recheck, a rejected push — reported `failed_checks: []` beside
    # `failed_before_any_change`: *something stopped me and nothing failed*,
    # which is worse than the state before it, because that one at least did
    # not claim to know.
    #
    # `rotate()` calls `_step(name, False, detail)` on **every** refusal, so
    # its `steps` cover every exit by construction where a hand-maintained
    # list of fields cannot. Checks are still carried, for the detail they
    # add when it IS a preflight refusal.
    refused = _rotation_refusals(rot)
    # The rotation's own state names what IT did not do. On this path
    # persistence is the persist step below, so drawing the raw
    # `rotated_persistence_not_attempted` beside "done" read as a danger
    # nothing covered (the operator, R1, 2026-09-28).
    rot_detail = rot.get("state", "")
    if rot.get("rotated") and rot_detail == "rotated_persistence_not_attempted":
        rot_detail = ("rotated and recorded; saving it on the device is the "
                      "persist step below")
    if not _step("rotate", rot.get("rotated"), rot_detail,
                 failed_checks=[c for c in (rot.get("preflight_checks") or [])
                                if not c["ok"]],
                 failed_steps=refused):
        base = rot.get("reason") or "the credential was not rotated"
        # Only what the reason does not already say. `_rotation_refusals()`
        # falls back to the reason when the steps name nothing, and appending
        # it to itself produced "the device refused — the device refused".
        extra = "; ".join(r for r in refused if r not in base)
        return _stop("rotate", base + (f" — {extra}" if extra else ""))

    # The credential changed, so everything after this reads it again.
    user, pw, sec = _cred()

    # ---- 4. remove the RW community --------------------------------------
    rw = (remove_rw or remove_rw_communities)(mgmt_ip, user, pw, sec,
                                              device_type, config)
    result["remove_rw"] = rw
    if not _step("remove_rw", rw.get("ok"),
                 f"{len(rw.get('removed') or [])} removed, "
                 f"{len(rw.get('kept') or [])} kept"):
        return _stop("remove_rw", rw.get("error") or "the removal failed")

    # ---- 4a. the network's monitoring profile (P.9 step c) ------------------
    # Sent here, after the RW removal and before the save and the first
    # golden, so the device is monitored at promotion and its first golden
    # records it. Read back: a line that did not land fails the step.
    if confirmed is None:
        _step("profile", True, "not sent: Verify was not previewed, so no profile program "
                               "was confirmed. Apply it from the device's page")
    elif not profile.get("applies"):
        _step("profile", True, "not sent: " + (profile.get("why") or "it does not apply"))
    elif not profile.get("commands"):
        _step("profile", True, profile.get("why") or "already holds every profile line")
    else:
        sent = (send_profile or send_profile_program)(mgmt_ip, user, pw, sec, device_type,
                                                      profile["commands"])
        result["profile"] = {"sent": len(profile["commands"]), "error": sent.get("error", "")}
        if not sent.get("ok"):
            _step("profile", False, sent.get("error") or "the profile program failed")
            return _stop("profile", (
                f"the monitoring profile was not applied ({sent.get('error') or 'no reason'}). "
                "The credential is rotated and recorded, and the device is still pending: "
                "Verify again re-plans and sends what is missing"))
        back = (capture or capture_config)(mgmt_ip, user, pw, sec, device_type)
        left = (_profile_for(repo, list_name, hostname, entry, back["config"]).get("masked")
                if back.get("ok") else None)
        if left is None:
            _step("profile", False, "sent, and the device could not be read back: "
                                    + (back.get("error") or "no reason"))
            return _stop("profile", "the profile's lines could not be read back, so whether "
                                    "they landed is unknown: Verify again re-plans")
        left = [l for l in left if l.strip() != "exit"]
        if left:
            _step("profile", False, "not every line landed: " + "; ".join(left[:3]))
            return _stop("profile", "the device does not hold every profile line it was sent: "
                                    + "; ".join(left[:3]))
        _step("profile", True, f"{W.counted(len(profile['commands']), 'line')} sent and read back")

    # ---- 4b. persist ON THE DEVICE, after both changes phase 2 makes -----
    # PROMOTION MUST NOT REPORT SUCCESS UNTIL THE DEVICE'S OWN STARTUP CONFIG
    # CARRIES THE ROTATED CREDENTIAL (the operator's acceptance, P.6 M4).
    pers = (persist or persist_on_device)(mgmt_ip, user, pw, sec, device_type)
    result["persist"] = pers
    _record_native_persist(hostname, pers, actor, via="onboarding phase 2", list_name=list_name)
    if not _step("persist", pers.get("ok"), pers.get("detail", "")):
        return _stop("persist", (
            f"{pers.get('detail') or 'the save could not be confirmed'}. The "
            "device's RUNNING config holds the only working credential: do not "
            "reload it. Save it on the device and run Verify again"))

    # ---- 5. the golden, captured AFTER the removal ------------------------
    # Re-read rather than edited: the golden must be what the device
    # actually holds, and a config with the RW lines filtered out of it is a
    # claim about the device rather than a record of it.
    post = (capture or capture_config)(mgmt_ip, user, pw, sec, device_type)
    if not _step("golden", post.get("ok"), "re-read after the removal"):
        return _stop("golden", post.get("error")
                     or "the device could not be re-read")
    saved = (save or _save_first_golden)(list_name, hostname, mgmt_ip,
                                         platform, post["config"], actor)
    result["golden"] = saved
    if not saved.get("ok"):
        result["steps"][-1]["ok"] = False
        result["steps"][-1]["detail"] = saved.get("error", "")
        return _stop("golden", saved.get("error") or "the saved config was not saved")

    # ---- 6. NetBox, now that there is something to import ----------------
    nb = (netbox or create_netbox_record)(repo, hostname, list_name, actor=actor,
                                          authority=f"Verify by {actor or 'unknown'}")
    result["netbox"] = nb
    if not _step("netbox", nb.get("ok"),
                 nb.get("reason") or f"{W.counted(len(nb.get('created') or []), 'object')}"):
        return _stop("netbox", nb.get("reason") or "the NetBox record failed")
    if nb.get("device_id") is not None:
        _m.upsert_device(repo, identity, hostname, netbox_id=nb["device_id"])

    # ---- 7. promote, LAST ------------------------------------------------
    user, pw, sec = _cred()
    prom = (promote or promote_device)(repo, hostname, list_name, actor=actor,
                                       device_type=device_type, username=user,
                                       password=pw, secret=sec)
    result["promote"] = prom
    # The NetBox id and the promotion's `verified_at` are the manifest's last writes, after
    # the golden's commit: committed here, as the person who ran Verify, or the repository
    # is left dirty and the next operation needing a clean one refuses (C1180).
    kept = (commit_record(list_name, hostname, actor, source="onboarding")
            if prom.get("ok") else {"ok": True, "commit": "", "error": ""})
    result["record_commit"] = kept
    if not _step("promote", prom.get("ok") and kept["ok"],
                 prom.get("error", "") or record_detail(kept, "")):
        if prom.get("ok"):
            result["promoted"] = True
            return _stop("promote", record_unkept(hostname, "promoted", kept))
        return _stop("promote", prom.get("error") or "promotion failed")

    result["promoted"] = True
    return _finish()


def _rotation_refusals(rot: dict) -> list:
    """Why a rotation refused, from every exit it has. **Never empty.**

    `rotate()` names each refusal with `_step(name, False, detail)`, and
    those cover its exits by construction — preflight, the confirmation
    fingerprint, the entry-kind recheck, the push, the verify. Reading one
    field instead (`preflight_checks`) described one exit and reported
    silence for the rest.

    A **successful** rotation returns `[]` — the rule below is about
    refusals, and applying it to every result made a success report a
    defect in its own reporting.

    **An empty list beside a failure state is impossible here, not merely
    unlikely**: if the steps name nothing, this falls back to the reason,
    then to the state, and finally says plainly that the refusal was
    unattributed — which is a defect report rather than a blank. A result
    claiming "something stopped me and nothing failed" is worse than one
    that admits it does not know.
    """
    # A rotation that WORKED refuses nothing, and must say so. The
    # never-empty rule below is about refusals; without this guard it
    # applied to every result, so a success reported "named no step — that
    # is a defect", which is the invariant eating the distinction it was
    # built to protect. Caught by the control, not by the three tests
    # asserting a refusal is always named: a function that always returns
    # something satisfies all of them.
    if rot.get("rotated"):
        return []
    refused = [f"{st.get('name')}: {st.get('detail')}".rstrip(": ")
               for st in (rot.get("steps") or []) if not st.get("ok")]
    # BOTH SOURCES, not whichever one happens to be populated. A preflight
    # refusal names the failing check in `preflight_checks` and summarises
    # it in a step; another exit names only a step. Reading one described
    # one exit and reported silence for the rest, which is the defect this
    # function replaced — reading both cannot miss, and merging rather than
    # choosing means neither has to be the canonical one.
    for check in (rot.get("preflight_checks") or []):
        if check.get("ok"):
            continue
        named = f"{check.get('name')}: {check.get('detail')}".rstrip(": ")
        if not any(check.get("name") in r for r in refused):
            refused.append(named)
    if refused:
        return refused
    if rot.get("reason"):
        return [rot["reason"]]
    state = rot.get("state") or "unknown"
    return [f"the rotation refused in state {state!r} and named no step — "
            f"that is a defect in the rotation's own reporting"]


def _phase_two_confirmation() -> str:
    """**`SELF_CONFIRMED`, and why phase 2 is entitled to it.**

    The fingerprint check refuses when the device or the plan moved between
    a `plan()` and a `rotate()`. Phase 2 is one click running seven steps
    atomically — no plan step, so no window, and nothing to protect.
    `rotate()` records the skip as a step rather than passing silently.

    Two wrong versions preceded this, and both are worth keeping:

    1. It invented `sha256("onboard-confirmation|host|ip")`, which could
       never equal `fingerprint_for(pre)` — **verbatim the defect that
       function's docstring describes**, whose closing line is the rule it
       broke: *"Two callers computing the same hash from the same data is a
       rule that can be broken. One function is a rule that cannot."* Every
       confirmation was refused, safely and permanently, reporting only
       `failed_before_any_change`.
    2. It called `preflight()` here and hashed it with `fingerprint_for()`.
       Correct about the function — and it put a **live SSH session** inside
       a function whose collaborators are otherwise all injected. Measured:
       ten seconds of connect timeout per call, 221 seconds across the
       suite, traced to `preflight -> live_user_line -> ConnectHandler`.

    Not doing the comparison is right for this caller. Doing it twice was a
    worse way to be wrong than not doing it at all.
    """
    from modules.nsot.credential_rotation import SELF_CONFIRMED

    return SELF_CONFIRMED


def _save_first_golden(list_name: str, hostname: str, mgmt_ip: str,
                       platform: str, config: str, actor: str) -> dict:
    """The device's first golden. **One commit, one true record.**

    Written only after the RW community has been removed and the bootstrap
    credential rotated, so the repository's first record of this device
    contains neither. A golden written earlier and corrected later leaves the
    state we deliberately do not want in history, where a remote may publish
    it.
    """
    from modules.nsot.repo import GoldenItem, save_golden

    try:
        return save_golden(
            list_name,
            [GoldenItem(hostname, config, mgmt_ip=mgmt_ip, platform=platform)],
            source="onboarding", actor=actor or "nmas", allow_new=False,
            message=f"onboarding: {hostname} first capture")
    except Exception as exc:                   # noqa: BLE001
        log.exception("phase2: could not save the first saved config for %r",
                      hostname)
        return {"ok": False, "error": str(exc)}
