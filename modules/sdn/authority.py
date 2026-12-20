"""Management authority per device (PHASE8_PLAN 17.1 S12): ``direct`` (Mercury configures it)
or ``controller`` (only through its SDN controller). Every route that configures a device
directly refuses a controller-managed one, naming its controller, before the route runs
(`route_gates.enforce` calls `check_request` after the identity gate). Deterministic.

**Which devices are controller-managed.** A device whose inventory record names an OpenFlow
platform: its ``platform`` (or ``device_type``) begins with ``openflow``, as 17.1's
integration writes it, ``openflow via <controller>``. Its controller is the name after
``via``; with none named, the network's one controller connection, or, with several,
"its controller" said as not named. Every other device is direct, and so is every device of a
network with no controller connection (nothing there could manage a device but Mercury, so
the check reads no inventory there).

**Which routes configure a device directly** (`DIRECT`): each endpoint, and where its request
names the device or devices:
- ``("view", key)``: the address's argument (`/v2/device/<name>/...`);
- ``("form", key)``: a form field, one device; ``("form_list", key)``: every value of it;
- ``("json_keys", key)``: the keys of a form field holding a JSON mapping by device (a batch's
  confirmations).
Every other confirm- or approve-gated route is in `NOT_DIRECT`, with why it configures no
inventory device (tests/test_sdn_authority.py holds the two to the gate table exactly).
"""

import json
import logging

log = logging.getLogger(__name__)

DIRECT = {
    # Sends to the device, from its page.
    "device_v2.deploy_confirm": ("view", "name"),
    "device_v2.restore_confirm": ("view", "name"),
    "device_v2.rotate_confirm": ("view", "name"),
    "device_v2.persist_confirm": ("view", "name"),
    "device_v2.reload_confirm": ("view", "name"),
    "device_v2.rekey_confirm": ("view", "name"),
    # C4469's slice 3: Restore intent replaces the device's whole running configuration.
    "device_v2.restore_intent_confirm": ("view", "name"),
    "privileged_v2.confirm": ("view", "name"),
    # C2838: a telemetry re-subscribe, and its Re-add the receiver, send configuration lines
    # to the device their address names (from its Needs attention row).
    "resubscribe_v2.confirm": ("view", "name"),
    "resubscribe_v2.readd": ("view", "name"),
    # C3078: the re-subscribe with the collector step, the same device sends.
    "resubscribe_v2.close_confirm": ("view", "name"),
    "onboard_v2.verify": ("view", "name"),
    # Records what the device holds, or what Mercury will send it (its golden and intent).
    "device_v2.capture_confirm": ("view", "name"),
    "device_v2.seed_confirm": ("view", "name"),
    # C4375: Keep device commits intent from what the device runs.
    "device_v2.keep_confirm": ("view", "name"),
    "device_v2.revert_confirm": ("view", "name"),
    "device_v2.retry_confirm": ("view", "name"),
    "intent_v2.commit": ("view", "name"),
    "intent_v2.words_commit": ("view", "name"),
    "intent_v2.secrets_set": ("view", "name"),
    "v2.decline_confirm": ("form", "device"),
    # P6 (C2677): a controller app deploy writes to the controller HOST itself (its app folder,
    # its drop-in, a restart, over the deploy account's session), named by the form's
    # `controller`, which is the host's name (the deploy holds it by that name). The host is a
    # Linux host and never controller-managed; naming a switch the controller manages is
    # refused here like any direct route.
    "sdn_v2.apps_confirm": ("form", "controller"),
    # Batches over named devices.
    "v2.save_confirm": ("form_list", "device"),
    "v2.profile_apply_confirm": ("json_keys", "confirmations"),
    "v2.pair_apply_confirm": ("json_keys", "confirmations"),
    "v2.history_reapply_confirm": ("json_keys", "confirmations"),
    # Board R: the read-only account's rollout deploys each device the form names.
    "credential_profiles_v2.read_account_rollout_confirm": ("form_list", "device"),
    # Gate 1b: a saved action run on one interface of the device its address names, through
    # the command-plan runner.
    "saved_plans_v2.device_run": ("view", "device"),
}

NOT_DIRECT = {
    "device_v2.retire_confirm": "retirement removes Mercury's records of the device; a "
                                "controller-managed switch is retired the same way",
    "onboard_v2.create": "a device being created has no inventory record yet",
    # Board FC (C2283): a layer change's devices are the layer's group, read in its job, never
    # named by the request; the plan refuses each controller-managed one by `of`
    # (`fleet_change.plan_layer`), and the run sends only the plan's devices.
    "intent_layers_v2.change_approve": "the devices are the layer's group, read in the job; "
                                       "the plan refuses each controller-managed one by its "
                                       "authority, and the run sends only the plan's devices",
    "intent_layers_v2.change_go_on": "runs only the paused run's planned devices, each "
                                     "controller-managed one already refused in its plan",
    "onboard_v2.abandon": "abandoning removes a pending device's records; nothing is sent",
    # Board H, H9 (C2448): the request names a recorded proposal, never a device; its device
    # is the proposal's own, one drift_check read and compared with its intent. Whether the
    # heal's run should ask this module itself is C2477.
    "heal_proposal_v2.approve": "the request names a recorded proposal, not a device; its "
                                "device is the proposal's own, read from its record, one "
                                "the drift check read and compared with its intent",
    # C3957: a saved fix's press on an incident (b001bb46). The runner it starts refuses a
    # controller-managed switch by `of` at its approve step, naming the controller (b2aac483,
    # kept by the operator's ruling 1, 2026-11-18), the one home of that check for every path
    # to the runner.
    "fixit_v2.fix_with_script": "the request names an incident, not a device; its device is "
                                "the incident's own, and the runner the press starts refuses "
                                "a controller-managed one by its authority, naming the "
                                "controller, before anything is sent",
    # Gate 1b: saving and promoting record a network's scripts, actions and line shapes; none
    # configures a device (a saved action's own run is DIRECT above, `device_run`; a promoted
    # script's runs are self-healing's, as a proposal's are, C2477).
    "saved_plans_v2.save_script": "records a self-heal script; configures no device itself "
                                  "(an Automatic one starts self-healing's retry on the open "
                                  "incidents its line named, C4050, whose runs are "
                                  "self-healing's)",
    "saved_plans_v2.save_action": "records a reusable action in the catalog; configures no "
                                  "device",
    "saved_plans_v2.promote": "changes a saved script's mode and binds its plan's digest; "
                              "configures no device itself (it starts self-healing's retry "
                              "on the open incidents its line named, C4261, whose runs are "
                              "self-healing's)",
    "saved_plans_v2.approve_shape": "approves a line shape into Mercury's rule for raw lines; "
                                    "configures no device",
    # Troubleshooting › Fixes (the Fixes page as one list, the operator 2026-11-16): a saved
    # fix's own record, written by `saved_plans.new_fix`, `edit_fix` and `retire`, which write
    # the fix store alone; Set Automatic… is `saved_plans_v2.promote`'s own path
    # (`saved_plans.promote`, then the retry pass of its open matches, `heal.retry.run_soon`).
    "fixes_v2.new_save": "records a new saved fix, Manual only; configures no device",
    "fixes_v2.edit_save": "changes a saved fix's record (a new version for a changed line); "
                          "configures no device",
    "fixes_v2.delete": "marks a saved fix deleted, its record kept; configures no device",
    "fixes_v2.restore": "clears a saved fix's deletion; configures no device",
    "fixes_v2.mode": "sets a saved fix to Dry run or Manual only; configures no device",
    "fixes_v2.share": "lets every network's people run a saved fix, or its own again; "
                      "configures no device",
    "fixes_v2.automatic": "changes a saved fix's mode and binds its plan's digest; configures "
                          "no device itself (saved_plans_v2.promote's own path: it starts "
                          "self-healing's retry on the open incidents its line named, C4261)",
    "adopt_v2.confirm": "adoption names an address, not an inventory device",
    "oob_onboard_v2.confirm": "out-of-band onboarding names a console port, not an inventory "
                              "device",
    "console_ztp_v2.survey_confirm": "a console survey names a NetBox device id on a console "
                                     "port, before it is in the inventory",
    "console_ztp_v2.kickstart_confirm": "a kick-start names a NetBox device id on a console "
                                        "port, before it is in the inventory",
    "console_servers_v2.rekey_confirm": "a console server is not an inventory device",
    "credential_profiles_v2.rotate_due_confirm": "the due list is computed from the "
                                                 "inventory's credentials; a controller-managed "
                                                 "switch has no login credential to rotate",
    # Board R: Add commits intent only (sends nothing); the rollout's confirm, DIRECT above,
    # refuses a controller-managed device before anything is sent; Go on runs only the paused
    # run's devices, each passed by that confirm; a probe signs in and reads, configuring
    # nothing.
    "credential_profiles_v2.read_account_add": "commits intent only and sends nothing; the "
                                               "rollout's confirm refuses a controller-managed "
                                               "device before anything is sent",
    "credential_profiles_v2.read_account_rollout_go_on": "runs only the paused run's devices, "
                                                         "each passed by the rollout's confirm",
    "credential_profiles_v2.read_account_probe_confirm": "signs in as the read-only account "
                                                         "and reads; configures nothing",
    # C3427: the request names no device (they are the devices holding the account), so its
    # plan refuses a controller-managed one itself (`device_refusal`) before anything is sent.
    "credential_profiles_v2.read_account_carry_confirm": "names no device: it rotates the "
                                                         "devices holding the account, and its "
                                                         "plan refuses a controller-managed one "
                                                         "before anything is sent",
    "dhcp_v2.exclusion_confirm": "changes Kea, not a device",
    "dhcp_v2.lease_confirm": "changes Kea, not a device",
    "dhcp_v2.reservation_confirm": "changes Kea, not a device",
    # The plan engine: its steps change Kea, committed intent (never sent to a device: a deploy
    # is its own approval) and a device being created with no inventory record yet.
    # An incident's plan (C3694, routes/fixit_v2.approve): each step a catalog operation on the
    # incident's own device, never named by its request; a device Mercury does not manage (an
    # observe-only device, a host) is refused by each step's own preflight
    # (`fixit.validate.check`, `management.refusal_for`).
    "fixit_v2.approve": "an incident's plan of catalog operations on the incident's own device, "
                        "named by no request field; each step's preflight refuses a device "
                        "Mercury does not manage (fixit.validate.check)",
    "plans_v2.approve": "a plan changes Kea, committed intent and a device not yet in the "
                        "inventory, never a device's configuration; its intent step refuses a "
                        "controller-managed device itself (`refusal`, in "
                        "plan_engine._description_preview), its devices named in its JSON",
    "dhcp_v2.subnet_confirm": "changes Kea, not a device",
    "update.apply": "updates the app, not a device",
    "update.return_to": "returns the app to its release before, not a device",
    "update.step_done": "records a host step, not a device",
    "update.step_decline": "records a host step declined, not a device",
    "netbox_v2.confirm": "writes NetBox's records, not a device",
    "sdn_hosts_v2.confirm": "writes NetBox's records of end hosts, not a device",
    "templates_v2.approve": "changes a template's approval, not a device",
    "templates_v2.revoke": "changes a template's approval, not a device",
    "templates_v2.seed": "changes the template library, not a device",
    "templates_v2.bindings_apply": "changes which template renders which device; nothing is "
                                   "configured until a deploy, which is refused",
    "templates_v2.edit_commit": "changes a template, not a device",
    "templates_v2.bring": "changes a template, not a device",
    "v2.profile_propose_commit": "changes the network's monitoring profile, not a device",
    "v2.ip_sla_policy_set": "changes the network's IP SLA policy, not a device",
    "v2.ip_sla_commit": "commits suggested probes for the devices the suggestion names, each a "
                        "Cisco device the profile chose; nothing is sent",
    # Mercury's own SDN operations go THROUGH the controller: they are the authority's path.
    "sdn_v2.flow_confirm": "changes flows through the switch's controller, the authority's "
                           "own path",
    "sdn_v2.response_confirm": "answers a threat through the switch's controller, the "
                               "authority's own path",
    "sdn_v2.reapply_confirm": "puts a lost response back through the switch's controller, the "
                              "authority's own path (C2018)",
    # C2904: DHCP steering goes through the controller, by the same flow-operation core.
    "sdn_dhcp_v2.confirm": "steers DHCP through the switches' controller, the authority's own "
                           "path (C2904)",
    "sdn_dhcp_v2.remove_confirm": "removes DHCP steering through the switches' controller, the "
                                  "authority's own path (C2904)",
    "sdn_policies_v2.confirm": "applies a checked policy's flows through the switch's "
                               "controller (the flow-operation core), the authority's own path "
                               "(Lab 9 B2)",
    "sdn_policies_v2.committed_confirm": "withdraws or puts back a committed policy's flows "
                                         "through the switch's controller, the authority's "
                                         "own path (C1913)",
    "sdn_v2.watch_propose": "makes a watched stream a response awaiting a person (C2313) and "
                            "sends nothing; the response is sent by sdn_v2.response_confirm, "
                            "through the switch's controller",
    # Decision 8's export writer (C2777): it commits a record, never a device's configuration.
    "sdn_v2.export_confirm": "commits the network's NSOT export (read from NetBox) to its "
                             "configuration repository; no device is configured",
    # Lab 9 Objective 2 (C2902; board lab9-sdn A's split authority: a switch's management
    # stays direct, its flows are the controller's).
    "sdn_switches_v2.template_confirm": "commits an OpenFlow template's confirmation against a "
                                        "saved capture (openflow_confirmations/<template>.yml); "
                                        "no device is configured",
    "sdn_switches_v2.configure_confirm": "configures each switch's OpenFlow agent (its "
                                         "controller, version and bound ports: the management "
                                         "plane) through the OpenFlow configuration operation, "
                                         "which holds the switch and sends only its confirmed "
                                         "template's line shapes, never a flow; this check, "
                                         "which refuses a controller-managed device's direct "
                                         "configuration, would refuse every switch the "
                                         "operation exists to connect to its controller",
    # The operator's decision of 2026-11-10: a new app folder committed to the code repository.
    "sdn_v2.apps_draft_confirm": "adds a new app folder to the network's code repository as a "
                                 "Draft (one fast-forward commit, recorded and fetched); no "
                                 "device or controller is configured",
    # C2854's Publish: it keeps a review with an app version's record, never a device's change.
    "sdn_v2.apps_publish_confirm": "publishes an app version (its review kept with the "
                                   "version's record in Mercury's copy of the code repository); "
                                   "no device or controller is configured",
}


def _connections(network: str) -> list:
    try:
        from modules.sdn import connections

        got = connections.connections(network)
        return got.get("connections") or [] if got.get("ok") else []
    except Exception:                                 # noqa: BLE001 (a name only)
        return []


def of(device: dict, network: str = "", conns=None) -> dict:
    """*device*'s management authority: ``{"kind": "direct"|"controller", "controller",
    "words"}``."""
    text = " ".join(str((device or {}).get(k) or "") for k in ("platform", "device_type"))
    first = next((str((device or {}).get(k) or "").strip() for k in ("platform", "device_type")
                  if str((device or {}).get(k) or "").strip().lower().startswith("openflow")),
                 "")
    if not first:
        return {"kind": "direct", "controller": "", "words": "Mercury configures it directly"}
    _, via, named = first.partition(" via ")
    controller = named.strip() if via else ""
    if not controller:
        found = conns if conns is not None else _connections(network)
        controller = found[0].get("name", "") if len(found) == 1 else ""
    name = (device or {}).get("hostname") or "the device"
    said = controller or "its controller (none is named on its record)"
    return {"kind": "controller", "controller": controller, "platform": text.strip(),
            "words": (f"Refused: {name} is managed by its controller, {said}; Mercury does not "
                      "configure it directly. Its flows are changed through the controller "
                      "(SDN › Flows and SDN › Responses).")}


def names_in(request, how: tuple) -> list:
    """The device names a request carries, where *how* says (`DIRECT`'s values)."""
    where, key = how
    if where == "view":
        value = (request.view_args or {}).get(key)
        return [str(value)] if value else []
    if where == "form":
        value = (request.form.get(key) or "").strip()
        return [value] if value else []
    if where == "form_list":
        return [v.strip() for v in request.values.getlist(key) if v.strip()]
    if where == "json_keys":
        try:
            got = json.loads(request.form.get(key) or "{}")
        except ValueError:
            return []
        return [str(k) for k in got] if isinstance(got, dict) else []
    return []


def refusal(network: str, names: list, devices: list) -> dict:
    """The refusal for the first of *names* that is controller-managed in *devices* (the
    network's inventory rows), or None."""
    wanted = {n.lower() for n in names}
    for dev in devices or []:
        if (dev.get("hostname") or "").lower() not in wanted:
            continue
        auth = of(dev, network)
        if auth["kind"] == "controller":
            return {"ok": False, "outcome": "controller_managed", "error": auth["words"],
                    "device": dev.get("hostname"), "controller": auth["controller"]}
    return None


def device_refusal(network: str, device: str) -> str:
    """Why *device* of *network* is not configured directly, or "": a device only its SDN
    controller configures is refused, naming its controller, and an unreadable inventory
    refuses too. For a path whose devices are not named by its request (the Intent tab's, the
    read-only account's carry), which `check_request` cannot see. A network with no controller
    connection has nothing that could manage a device but Mercury, so, as `check_request`, its
    inventory is not read."""
    from modules.device import load_saved_devices
    from modules.nsot import listref
    if not _connections(network):
        return ""
    try:
        rows = load_saved_devices(listref.resolve(network).csv_path)
    except Exception as exc:                          # noqa: BLE001 (refused, said)
        return (f"{network}'s inventory could not be read ({type(exc).__name__}), so who "
                f"configures {device} is not known")
    managed = refusal(network, [device], rows)
    return managed["error"] if managed else ""


def check_request(request) -> dict:
    """`route_gates.enforce`'s check: for a `DIRECT` endpoint, the refusal naming the
    controller of the first controller-managed device the request names, else None. Reads the
    network's inventory once, only for those endpoints."""
    how = DIRECT.get(request.endpoint or "")
    if how is None:
        return None
    names = names_in(request, how)
    if not names:
        return None
    from modules.device import load_saved_devices
    from modules.nsot import listref
    from routes.list_param import named_list

    network = (request.form.get("list") or "").strip() or named_list(request)
    try:
        ref = listref.resolve(network) if network and listref.exists(network) else \
            listref.active()
        # A network with no controller connection has nothing that could manage a device but
        # Mercury: its inventory is not read (the cost of this check is then one settings
        # read).
        if not _connections(ref.name):
            return None
        devices = load_saved_devices(ref.csv_path)
    except Exception as exc:                          # noqa: BLE001 (the route decides)
        log.warning("sdn authority: the inventory could not be read (%s)", type(exc).__name__)
        return None
    return refusal(ref.name, names, devices)
