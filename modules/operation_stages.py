"""What each confirm- or approve-gated route does at each stage of the device-changing
operation's lifecycle: preview, a hash binding the confirm to what was previewed, verify,
rollback, record (the operator, 2026-10-02; rules_audit check 3, the standing rule "every
device-changing operation: preview, confirm by hash, verify, rollback, record").

`tests/test_operation_stages.py` holds the population to `route_gates.GATES`' confirm and
approve endpoints EXACTLY, and resolves every reference:
- `preview`: an endpoint in the app's url_map;
- `hash`: a request field the view reads (`field`, or `field in module.function` when a helper
  reads it);
- `verify`, `rollback`, `record`: an importable `module.attribute`.
Any stage may instead be `n/a: <why>` (the stage does not apply, said in words) or
`MISSING: <why>` (a gap, named; the gaps are counted and only shrink). Most of the gaps are
today's onboarding and editor routes 7.8 removes, and the NetBox writes, which nothing reads
back.
"""

from collections import namedtuple

Stages = namedtuple("Stages", "preview hash verify rollback record")

NO_DEVICE = "n/a: changes no device"
FORWARD = "n/a: a commit, corrected by a forward commit"

STAGES = {
    # ---- Device changes through the deploy pipeline
    # Today's deploy wizard (deploy.apply, its preview deploy.plan) left at 7.8 (2026-10-17,
    # P7-25): device_v2.deploy_confirm and v2.profile_apply_confirm (the batch Apply) run THE
    # plan and apply.
    # Today's re-apply (golden.restore_apply, its preview golden.restore_preview) left at 7.8
    # (2026-10-17, P7-21): device_v2.restore_confirm below and v2.history_reapply_confirm.
    "v2.profile_apply_confirm": Stages(
        "v2.profile_apply_preview", "command_hashes", "modules.pipeline._stage_verify",
        "modules.pipeline._stage_rollback", "routes.deploy._write_receipts"),
    # The paired deploy (C1908, C1909; board F7-Q): both ends of a link through the batch plan
    # and apply as one change; verify is the link's own, after each end's pipeline verified
    # itself, and the rollback rolls back both ends with the pipeline's own rollback.
    "v2.pair_apply_confirm": Stages(
        "v2.profile_apply_preview", "command_hashes", "modules.nsot.paired_deploy.verify_link",
        "modules.pipeline.roll_back_after", "routes.deploy._write_receipts"),
    # Board FC's fleet change (PHASE8_PLAN 22.2 (d), C2283): a layer's plan approved by its hash,
    # the layer committed once, then the canary and the batches through THE apply
    # (`fleet_change.run_batches` over `routes.deploy.apply_batch`), each device verified and
    # rolled back by the pipeline, its receipt written by the batch.
    "intent_layers_v2.change_approve": Stages(
        "intent_layers_v2.change_plan", "hash", "modules.pipeline._stage_verify",
        "modules.pipeline._stage_rollback", "routes.deploy._write_receipts"),
    # Go on: the rest of a run paused after its canary, from the run's own record; each device's
    # program checked again against the approved one before it is sent.
    "intent_layers_v2.change_go_on": Stages(
        "intent_layers_v2.change_run", "job", "modules.pipeline._stage_verify",
        "modules.pipeline._stage_rollback", "routes.deploy._write_receipts"),
    # Board R (provisional, operator review pending): the read-only account's rollout, the
    # committed intent of the chosen devices through the batch deploy's plan and THE apply
    # (`fleet_change.run_waves`, THE engine, over `routes.deploy.apply_batch`): one confirm, the
    # canary and every wave by themselves; each device verified, probed signed in as the
    # account (`read_account.probe_after_verify`, THE apply's check after verify), saved, and
    # rolled back on a failed verify or probe.
    "credential_profiles_v2.read_account_rollout_confirm": Stages(
        "credential_profiles_v2.read_account_rollout_plan", "hash",
        "modules.pipeline._stage_verify", "modules.pipeline._stage_rollback",
        "routes.deploy._write_receipts"),
    "credential_profiles_v2.read_account_rollout_go_on": Stages(
        "credential_profiles_v2.read_account_rollout_run", "job",
        "modules.pipeline._stage_verify", "modules.pipeline._stage_rollback",
        "routes.deploy._write_receipts"),
    # Board R's R8: the read-only account probe, its own program previewed and bound by its
    # hash; it configures nothing, so there is nothing to roll back; its verdict is its verify,
    # its record kept under the device's identity.
    "credential_profiles_v2.read_account_probe_confirm": Stages(
        "credential_profiles_v2.read_account_probe_preview", "hash",
        "modules.read_account_probe.verdict",
        "n/a: it configures nothing (a configuration prompt is answered end at once and is its "
        "FAIL)", "modules.read_account_probe.write_record"),
    # Board R's Add: each ticked device's intent through the intent editor's one commit path,
    # bound to the preview's hash (each device's base and the document committed).
    "credential_profiles_v2.read_account_add": Stages(
        "credential_profiles_v2.read_account_add_preview", "hash", NO_DEVICE, FORWARD,
        "modules.nsot.intent_edit.commit_many"),
    # The v2 device page's Deploy, with Mode B (7.3): the same plan and apply, as a job.
    "device_v2.deploy_confirm": Stages(
        "device_v2.deploy", "command_hash", "modules.pipeline._stage_verify",
        "modules.pipeline._stage_rollback", "routes.deploy._write_receipts"),
    # The v2 device page's Restore (7.3, boards 9 and 10): THE restore plan and apply, as a job.
    "device_v2.restore_confirm": Stages(
        "device_v2.restore_preview", "command_hash", "modules.pipeline._stage_verify",
        "modules.pipeline._stage_rollback", "routes.deploy._write_receipts"),
    # ---- Device operations of their own
    # Today's persist, rotate and retire routes (persist.apply, rotate.apply, retire.apply) and
    # templatize's seed, revert and retry applies left at 7.8 (2026-10-17, P7-24): the v2 device
    # page's confirms below, each over the same operation.
    # The v2 device page's Persist (7.3): persist_op's plan and apply, drawn as a card.
    # Tier 2, "Run a privileged command…" (boards T2-A to T2-D; NSOT_TIER2_PRIVILEGED): one
    # recoverable command on one device, its before-state read and kept, verified by the
    # measured rule.
    "privileged_v2.confirm": Stages(
        "privileged_v2.preview", "hash", "modules.nsot.privileged.verify",
        "n/a: what Tier 2 clears cannot be put back; the device rebuilds it (counters, ARP, "
        "the log buffer), and the preview says so", "modules.nsot.privileged.record"),
    # C2838: re-subscribe a lost telemetry stream (modules/heal/resubscribe.py), from its Needs
    # attention row: the preview is the card's plan from committed intent; the confirm is bound
    # to ``program``, the selection's hash (the whole program in the order it is sent and the
    # subscriptions chosen), which its button carries, each subscription's own hash going with
    # it from the form (``hash::<id>``); the Re-add the receiver to ``hash``, its one
    # subscription's one send. Verify the three checks; rollback the re-add sent once more
    # and, still not landed, the removed state with Re-add the receiver; the record the
    # operations' record History reads.
    "resubscribe_v2.confirm": Stages(
        "resubscribe_v2.preview", "program",
        "modules.heal.resubscribe.verify_each", "modules.heal.resubscribe.put_back",
        "modules.heal.resubscribe._record"),
    "resubscribe_v2.readd": Stages(
        "resubscribe_v2.preview", "hash",
        "modules.heal.resubscribe.verify_each", "modules.heal.resubscribe.put_back",
        "modules.heal.resubscribe._record"),
    # C3078: the re-subscribe with the collector step. The preview is the same card drawn with
    # the step on: the close helper's dry run names the one session it would close, beside the
    # program; the confirm is bound to ``program``, the selection's hash with that session's
    # two ends in it (`resubscribe.close_id`). Apply holds the device: the close (read back
    # gone by the helper), the device's connection read until it goes, then the re-subscribe;
    # verify, rollback and record as Re-subscribe's, the helper's receipt in the record.
    # The plan engine (modules/plan_engine.py): previewed as one, every step by its own
    # operation, approved once by the plan's hash (``hash``); each step's own verify (the
    # reservation's read-back from Kea, intent read back holding the change, Add device's
    # Create passing only when every one of its steps ran); the first step that does not pass
    # stops the plan; the plan's record beside each step's own.
    # An incident's plan of catalog operations (C3694, routes/fixit_v2.py): preflighted and drawn
    # on the incident's page, approved once by the plan's hash (``hash``); each step is
    # Re-subscribe's own apply, so its verify, its put-back and its record are Re-subscribe's,
    # the plan's own record beside them.
    "fixit_v2.fix_with_script": Stages(
        "incident_v2.incident", "hash", "modules.nsot.command_plan_run.plan_verify",
        "modules.nsot.command_plan_run.net_zero", "modules.nsot.command_plan_run.run"),
    # The view times `_approve`, which reads the hash (5a808325).
    "fixit_v2.approve": Stages(
        "incident_v2.incident", "hash in routes.fixit_v2._approve",
        "modules.heal.resubscribe.verify_each",
        "modules.heal.resubscribe.put_back", "modules.plan_engine._record"),
    "plans_v2.approve": Stages(
        "plans_v2.preview", "hash", "modules.plan_engine.run",
        "n/a: a plan changes no device; the first step that does not pass stops it, each step "
        "putting itself back as its own operation does (the reservation restored and Kea "
        "reloaded; intent corrected by a forward commit; Add device's Create, which commits "
        "the device's identity and intent and mints its stored one-time credential, has no "
        "rollback: Abandon is its undo), and nothing is retried",
        "modules.plan_engine._record"),
    # Gate 1b (C3696, C3763): a verified run saved as a self-heal script (Dry run first) or a
    # reusable action, a script promoted, a shape approved; each a record a later run acts on.
    "saved_plans_v2.save_script": Stages(
        "saved_plans_v2.card", "n/a: saved from the verified run the card names, read again",
        NO_DEVICE, "n/a: a saved script starts in Dry run and runs nothing until promoted",
        "modules.nsot.saved_plans.save_script"),
    # A saved action run on one interface from its device's page (board saved-plans D): the
    # runner's own preview, Run bound to its hash, the runner's verify and its net-zero check
    # (any difference rolled back), its record the operations' record.
    "saved_plans_v2.device_run": Stages(
        "saved_plans_v2.device_actions", "hash", "modules.nsot.command_plan_run.plan_verify",
        "modules.nsot.command_plan_run.net_zero", "modules.nsot.command_plan_run.run"),
    "saved_plans_v2.save_action": Stages(
        "saved_plans_v2.card", "n/a: saved from the verified run the card names, read again",
        NO_DEVICE, "n/a: an action runs only as a step a person approves by its hash",
        "modules.nsot.saved_plans.save_action"),
    "saved_plans_v2.promote": Stages(
        "saved_plans_v2.card", "n/a: the promotion binds the plan's digest",
        NO_DEVICE, "n/a: each run it makes rolls itself back on a failed verify (the runner)",
        "modules.nsot.saved_plans.promote"),
    "saved_plans_v2.approve_shape": Stages(
        "saved_plans_v2.card", "n/a: the shape is the one proposed, named whole",
        NO_DEVICE, "n/a: its first approved run measures it",
        "modules.nsot.command_policy.approve_as"),
    # Delete… and Restore… on a fix's own page (the operator, 2026-11-16): the entry kept, its
    # ``retired`` set or cleared with a reason, each kept on its ``retirements``.
    "fixes_v2.delete": Stages(
        "fixes_v2.fix", "n/a: the fix the page names, read again under the store's lock",
        NO_DEVICE, "n/a: Restore… undoes it, with its own reason, both kept",
        "modules.nsot.saved_plans.retire"),
    "fixes_v2.restore": Stages(
        "fixes_v2.fix", "n/a: the fix the page names, read again under the store's lock",
        NO_DEVICE, "n/a: Delete… undoes it, with its own reason, both kept",
        "modules.nsot.saved_plans.retire"),
    # A fix's manual controls (board fix-manual-controls, the operator, 2026-11-16): each a
    # record a later person's run (or, Automatic, its fire) acts on; none sends anything.
    "fixes_v2.new_save": Stages(
        "fixes_v2.new", "n/a: the draft the form sends, built again at Save",
        NO_DEVICE, "n/a: a new fix starts Manual only and runs nothing until a person runs it",
        "modules.nsot.saved_plans.new_fix"),
    "fixes_v2.edit_save": Stages(
        "fixes_v2.edit", "n/a: the version the form opened, refused if it moved",
        NO_DEVICE, "n/a: every version is kept; an Automatic fix is held Manual only",
        "modules.nsot.saved_plans.edit_fix"),
    "fixes_v2.automatic": Stages(
        "fixes_v2.fix", "n/a: the promotion binds the plan's digest",
        NO_DEVICE, "n/a: each run it makes rolls itself back on a failed verify (the runner)",
        "modules.nsot.saved_plans.promote"),
    # C4385: Dry run or Manual only, one press (the operator, 2026-11-29).
    "fixes_v2.mode": Stages(
        "fixes_v2.fix", "n/a: the mode the press names, the fix read again under the store's "
        "lock", NO_DEVICE, "n/a: another press sets it back; Automatic again only by Set "
        "Automatic…, its risk stated again", "modules.nsot.saved_plans.lower"),
    # C3849: shared with every network, or its own again, one press each way.
    "fixes_v2.share": Stages(
        "fixes_v2.fix", "n/a: which of the two the press names, the fix read again under the "
        "store's lock", NO_DEVICE, "n/a: the other press undoes it; a run elsewhere is its own "
        "press there", "modules.nsot.saved_plans.share"),
    "resubscribe_v2.close_confirm": Stages(
        "resubscribe_v2.preview", "program",
        "modules.heal.resubscribe.verify_each", "modules.heal.resubscribe.put_back",
        "modules.heal.resubscribe._record"),
    # Heal to intent's Tier 2 (board H, parts H5 and H9, artboard E; routes/heal_proposal_v2):
    # a self-healing proposal approved by its hash on its Needs attention card. The preview is
    # the card's read of the proposal; verify the pipeline's, then the reset's measured rule;
    # rollback the pipeline's after verify (`roll_back_after`, the change put back when the
    # reset was not made); the record the step log's act row, beside the receipt and the
    # reset's Tier 2 record.
    "heal_proposal_v2.approve": Stages(
        "heal_proposal_v2.proposal", "hash", "modules.nsot.privileged.reset_verify",
        "modules.pipeline.roll_back_after", "modules.heal.steplog.record_act"),
    "device_v2.persist_confirm": Stages(
        "device_v2.persist", "hash", "modules.nsot.onboard.persist_on_device",
        "n/a: a save cannot be undone; the preview says it carries the running config as it is",
        "modules.nsot.persist_op.apply"),
    # Out-of-band ZTP (O6b; modules/nsot/console_ztp.STAGES reads these two): the console
    # survey, read-only, and the kick-start's lines on a device its survey found factory-blank.
    "console_ztp_v2.survey_confirm": Stages(
        "console_ztp_v2.survey_preview", "hash", "modules.nsot.console_ztp.verify_survey",
        "n/a: the survey types no configuration and saves nothing; the pager setting and the "
        "privileged prompt end with the console session",
        "modules.nsot.console_ztp.record"),
    "console_ztp_v2.kickstart_confirm": Stages(
        "console_ztp_v2.kickstart_preview", "hash", "modules.nsot.console_ztp.verify_kickstart",
        "n/a: the kick-start saves nothing (no write memory), so a reload returns the device "
        "to its factory state; the preview says so",
        "modules.nsot.console_ztp.record"),
    # The one-decision out-of-band onboarding (routes/oob_onboard_v2.py): verify is the
    # read-back of every typed line and the copy's verdict (then SSH answering); the rollback
    # undoes what its Create made (the device keeps what was typed, unsaved: a reload returns
    # it to its factory state, which the review says).
    "oob_onboard_v2.confirm": Stages(
        "oob_onboard_v2.preview_view", "hash", "modules.nsot.oob_steps.readback_verdict",
        "modules.nsot.oob_onboard.undo_created", "modules.nsot.console_ztp.record"),
    # C1560: a console server's SSH host key, kept in place of the held one, from Settings ›
    # Installation › Console servers; the device page's re-key's code, keyed by the host.
    "console_servers_v2.rekey_confirm": Stages(
        "console_servers_v2.rekey_preview", "hash", "modules.nsot.rekey_op.verify",
        "n/a: nothing is sent to the console server; the old key stays in the record's "
        "history, and a person re-keys back to it the same way", "modules.host_keys.replace"),
    # Re-key (C906): the SSH host key a device answers with now, kept in place of the held one.
    # It changes no device; its record is Mercury's trust in what answers at the address.
    "device_v2.rekey_confirm": Stages(
        "device_v2.rekey", "hash", "modules.nsot.rekey_op.verify",
        "n/a: nothing is sent to the device; the old key stays in the record's history, and a "
        "person re-keys back to it the same way", "modules.host_keys.replace"),
    # Devices › Save (C593): persist's save and read-back on each device, then the capture's
    # record, one commit; a device whose read-back did not match is not recorded.
    "v2.save_confirm": Stages(
        "v2.save", "hash", "modules.nsot.onboard.persist_on_device",
        "n/a: a save cannot be undone; the plan says it carries each running config as it is",
        "modules.nsot.save_op.run"),
    # The v2 device page's Rotate (7.3): rotate_op's confirm, plan and job, drawn as a card.
    "device_v2.rotate_confirm": Stages(
        "device_v2.rotate_preview", "fingerprint",
        "modules.nsot.credential_rotation.verify_new_credential",
        "modules.nsot.credential_rotation.revert_commands",
        "modules.nsot.credential_rotation.record_outcome"),
    # Credentials › Profiles' Rotate due devices now (C724): the due list previewed and bound by
    # its hash; each device then runs the device page's rotation (its own plan's fingerprint,
    # verify, revert and record), and the run is recorded.
    # C3427: a read-only account's new password carried to every device holding it, each by
    # the device page's rotation (its own plan's fingerprint, verify, revert and record),
    # bound to the preview's fingerprint over all of them.
    "credential_profiles_v2.read_account_carry_confirm": Stages(
        "credential_profiles_v2.read_account_carry_preview", "hash",
        "modules.nsot.credential_rotation.verify_new_credential",
        "modules.nsot.credential_rotation.revert_commands",
        "modules.nsot.credential_rotation.record_outcome"),
    "credential_profiles_v2.rotate_due_confirm": Stages(
        "credential_profiles_v2.rotate_due_preview", "hash",
        "modules.nsot.credential_rotation.verify_new_credential",
        "modules.nsot.credential_rotation.revert_commands",
        "modules.nsot.credential_rotation.record_outcome"),
    # Today's onboarding (onboard.verify, onboard.create, onboard.abandon, with their previews
    # onboard.verify_preview and onboard.plan) left at 7.8 (2026-10-17, P7-25), and with it
    # three MISSING gaps (Create's hash, Abandon's preview and hash): onboard_v2's below.
    # History › Baselines › Re-apply (2026-10-10): THE restore plan and job, every device a
    # baseline holds, as one batch.
    "v2.history_reapply_confirm": Stages(
        "v2.history_reapply", "command_hashes", "modules.pipeline._stage_verify",
        "modules.pipeline._stage_rollback", "routes.deploy._write_receipts"),
    # Reload (P.14, cutover blocker 6): the preview reads the device and judges its gates (P.14 six, the host key); the
    # run reads again and compares the fingerprint, declares the window, reloads, waits, and
    # verifies that it runs what it ran. A reload cannot be undone.
    "device_v2.reload_confirm": Stages(
        "device_v2.reload_start", "fingerprint", "modules.nsot.reload_op.run",
        "n/a: a reload cannot be undone; the preview says so and names the emergency access backup "
        "and the console as the way in if it does not come back",
        "modules.nsot.reload_op.record"),
    # Restore intent (board restore-or-keep E and G; C4469's slice 3): the preview reads the
    # device and judges its checks; the run reads again and compares the fingerprint, writes
    # the rollback file, fetches the file, replaces, verifies on a new session, and rolls back
    # inside `apply` by replacing the rollback file (read back against the configuration
    # before), then records the receipt and, at intent, a new saved config.
    "device_v2.restore_intent_confirm": Stages(
        "device_v2.restore_intent_start", "fingerprint", "modules.nsot.restore_intent._verify",
        "modules.nsot.restore_intent.apply", "modules.nsot.restore_intent._record"),
    # Adopt (board G): the preview reads the device over the supplied login and sends nothing;
    # the apply reads again and compares the fingerprint, adds the tool's account and proves it
    # on a fresh login, and removes it again (read back gone) when the proof fails.
    "adopt_v2.confirm": Stages(
        "adopt_v2.preview", "fingerprint",
        "modules.nsot.adopt._add_tool_account", "modules.nsot.adopt._remove_added",
        "modules.nsot.onboard.record_run"),
    # Onboarding on v2 (cutover blocker 3): today's cores, each confirm bound to its preview.
    "onboard_v2.verify": Stages(
        "onboard_v2.verify_preview", "fingerprint in routes.onboard.verify_run",
        "modules.nsot.onboard.verify_device",
        "n/a: a failed step stops the phase with the device pending and nothing promoted; the "
        "rotation reverts on its held session", "modules.nsot.onboard.record_run"),
    "onboard_v2.create": Stages(
        "onboard_v2.preview", "fingerprint in routes.onboard.create_run",
        "n/a: phase 1 reaches no device", "modules.nsot.onboard.abandon_onboarding",
        # C1178: recorded as a run, done or stopped, beside Verify's and Abandon's.
        "routes.onboard._record_create"),
    "onboard_v2.abandon": Stages(
        "onboard_v2.abandon_preview", "fingerprint", "n/a: nothing reached the device",
        "n/a: abandon is itself the undo of Create", "modules.nsot.onboard.record_run"),
    # DHCP › Reservations (C529 step 2, board B): the preview plans against Kea and Mercury's
    # file; the apply plans again under the file's lock and compares the hash, tests the
    # candidate with Kea's own check, reloads, reads every reservation back, and restores the
    # previous file when the read-back disagrees.
    "dhcp_v2.reservation_confirm": Stages(
        "dhcp_v2.reservation_preview", "hash",
        "modules.dhcp_reservations.every_reservation", "modules.nsot.ztp._replace",
        "modules.dhcp_reservations.record_commit"),
    # DHCP › Subnets (C529 step 3, board C): the same shape over Mercury's subnet file; the
    # read-back is refused unless exactly the changed subnet moved.
    "dhcp_v2.subnet_confirm": Stages(
        "dhcp_v2.subnet_preview", "hash",
        "modules.dhcp_subnets._moved", "modules.nsot.ztp._replace",
        "modules.dhcp_subnets.record_commit"),
    # DHCP › Exclusions (C529 step 3, board D): the subnet's write path, its own record.
    "dhcp_v2.exclusion_confirm": Stages(
        "dhcp_v2.exclusion_preview", "hash",
        "modules.dhcp_subnets._moved", "modules.nsot.ztp._replace",
        "modules.dhcp_exclusions.record_commit"),
    # DHCP › Leases, Release lease… (C1403): the preview reads Kea's leases and names the one;
    # the apply reads them again and compares the hash, sends lease4-del or lease6-del for
    # that address alone, and reads the leases back. A deleted lease cannot be put back (Kea
    # keeps no copy), and the preview says so.
    "dhcp_v2.lease_confirm": Stages(
        "dhcp_v2.lease_preview", "hash", "modules.dhcp_leases.release",
        "n/a: a lease Kea deleted cannot be put back (Kea keeps no copy of it); the client is "
        "answered afresh at its next request, and the preview says so",
        "modules.dhcp_leases.record"),
    # SDN (PHASE8_PLAN 17.1 S8 and S16, C1912): the flow-operation core, one path for a
    # person's flow change and a response. The apply plans again and compares the hash, sends
    # each request holding the switch, reads the table back, rolls back what landed on a
    # failure, and records the run in the network's flow intent.
    "sdn_v2.flow_confirm": Stages(
        "sdn_v2.flow_preview", "hash", "modules.sdn.flow_ops.verify_installed",
        "modules.sdn.flow_ops._rollback", "modules.sdn.flow_intent.record_operation"),
    "sdn_v2.response_confirm": Stages(
        "sdn_v2.response_preview", "hash", "modules.sdn.flow_ops.verify_installed",
        "modules.sdn.flow_ops._rollback", "modules.sdn.flow_intent.record_operation"),
    # DHCP steering (C2904; board lab9-sdn B): the preview made again from the export, the
    # tables and the carried cookies and its hash compared; then one plan per switch through
    # the same core, holding each switch, verified by reading its table back, rolled back on
    # failure (and the switches already changed put back by `dhcp_steer._inverse`), recorded.
    "sdn_dhcp_v2.confirm": Stages(
        "sdn_dhcp_v2.preview", "hash", "modules.sdn.flow_ops.verify_installed",
        "modules.sdn.dhcp_steer._inverse", "modules.sdn.flow_intent.record_operation"),
    "sdn_dhcp_v2.remove_confirm": Stages(
        "sdn_dhcp_v2.remove_preview", "hash", "modules.sdn.flow_ops.verify_installed",
        "modules.sdn.dhcp_steer._inverse", "modules.sdn.flow_intent.record_operation"),
    # Lab 9 B2 (board lab9-sdn E): a policy through the same core; its confirm checks the
    # carried policy again and compiles the same requests before the core's hash compare.
    "sdn_policies_v2.confirm": Stages(
        "sdn_policies_v2.preview", "hash", "modules.sdn.flow_ops.verify_installed",
        "modules.sdn.flow_ops._rollback", "modules.sdn.flow_intent.record_operation"),
    # A committed policy withdrawn whole, or put back (C1913, modules/sdn/policy_standing.py).
    "sdn_policies_v2.committed_confirm": Stages(
        "sdn_policies_v2.committed_preview", "hash", "modules.sdn.flow_ops.verify_installed",
        "modules.sdn.flow_ops._rollback", "modules.sdn.flow_intent.record_operation"),
    # A lost response put back (C2018): the same core, its ask held to the records again.
    "sdn_v2.reapply_confirm": Stages(
        "sdn_v2.reapply_preview", "hash", "modules.sdn.flow_ops.verify_installed",
        "modules.sdn.flow_ops._rollback", "modules.sdn.flow_intent.record_operation"),
    # P6 (C2677; board controller-app-deploy): the controller app deploy. The preview is
    # `channel.plan` for the chosen set; the confirm binds its hash, made again holding the
    # controller (`deploy_op._held`); verify is the post-check of every expected switch, link
    # and app's /health; rollback the plan's own target (the request before, or the put-back of
    # the drop-in before); the record the receipt, kept with the other receipts.
    "sdn_v2.apps_confirm": Stages(
        "sdn_v2.apps_preview", "hash", "modules.apps.post_check.wait",
        "modules.apps.post_check._roll_back", "modules.controller_deploy_receipts.write"),
    # C2313's condition: a person's decision, a watched large-packet stream made a response
    # awaiting a person; it sends nothing. The response then has the five stages above
    # (sdn_v2.response_preview, its hash, Verify, rollback, the record), unchanged.
    "sdn_v2.watch_propose": Stages(
        "n/a: it makes a response awaiting a person and sends nothing; that response's preview "
        "is sdn_v2.response_preview",
        "n/a: nothing is sent; the response's confirm is bound to its previewed requests' hash "
        "(sdn_v2.response_confirm)",
        NO_DEVICE,
        "n/a: nothing is sent; the response it makes is dismissed with a reason",
        "modules.sdn.loop.propose_from_watch"),
    "update.apply": Stages(
        "v2.update", "hash",
        "n/a: the root-owned updater (deploy/update/nmas-update) confirms the new version by identity",
        "n/a: the root-owned updater rolls back a version not up in 120 s",
        "modules.update_op._audit"),
    "update.return_to": Stages(
        "update.return_preview", "hash",
        "n/a: the root-owned updater (deploy/update/nmas-update) confirms the release by identity",
        "n/a: the root-owned updater puts back the release it left when this one is not up in "
        "120 s",
        "modules.update_op._audit"),
    "update.step_done": Stages(
        "n/a: a person records that a host step is done", "n/a: nothing is previewed",
        "n/a: a step nothing can check is said done by a person", "n/a: a record only",
        "modules.host_steps.record_done"),
    "update.step_decline": Stages(
        "n/a: a person records that a host step is declined, with a reason",
        "n/a: nothing is previewed",
        "n/a: nothing is done on the host: the step is recorded as declined",
        "n/a: a record only", "modules.host_steps.record_decline"),
    # ---- The record: goldens and intent (no device changes)
    # The v2 device page's Capture (7.3), one device. Today's capture (golden.capture_apply,
    # its preview golden.capture_preview) and profile proposal (templatize.profile_propose_apply,
    # its preview templatize.profile_propose_preview; v2.profile_propose_commit below is its
    # home) left at 7.8 (2026-10-17, P7-27) with today's index.
    "device_v2.capture_confirm": Stages(
        "device_v2.capture_start", "hash",
        "n/a: records what the device holds; the apply re-reads it and refuses a moved capture",
        FORWARD, "modules.nsot.repo.save_golden"),
    # Today's intent editor (templatize.edit_committed, its preview
    # templatize.preview_committed_edit) left at 7.8 (2026-10-17, P7-23) with its hash gap: the
    # Intent tab's commit below binds the base.
    "intent_v2.commit": Stages(
        "intent_v2.check",
        "base",   # the blob the editor opened; a moved intent is refused naming both
        NO_DEVICE, FORWARD, "modules.nsot.repo.save_host_vars"),
    # Feature 7's part 2: the draft's digest (device, patch, base) is on its call's use row,
    # and a commit handed anything else is refused before it writes.
    "intent_v2.words_commit": Stages(
        "intent_v2.words", "patch", NO_DEVICE, FORWARD, "modules.nsot.repo.save_host_vars"),
    # Board H-S (C235): a value typed for a secret reference; the deploy that later sends it
    # has the five stages itself.
    "intent_v2.secrets_set": Stages(
        "n/a: no program: the value is stored for a later deploy, whose own preview shows the "
        "line it sends, masked; the form draws its checks",
        "n/a: nothing previewed to bind; the value is checked in the same request",
        NO_DEVICE, "n/a: setting the value again replaces it; the record is one commit",
        "modules.nsot.secret_refs.record"),
    # The v2 device page's Revert and Retry (7.3, board 11): intent_ops' applies, the list carried.
    "device_v2.revert_confirm": Stages(
        "device_v2.revert", "hash", NO_DEVICE, FORWARD, "modules.nsot.intent_ops.revert_apply"),
    # Keep device (board restore-or-keep B to D): intent from the saved config, one commit.
    "device_v2.keep_confirm": Stages(
        "device_v2.keep_card", "hash", NO_DEVICE, FORWARD, "modules.nsot.keep.commit"),
    "device_v2.retire_confirm": Stages(
        "device_v2.retire", "hash",
        "n/a: retirement changes no device; the NetBox mask and its record's Decommissioning "
        "are read back inside the apply, and each Kea removal reads Kea back",
        "n/a: one commit; a failed commit restores the tree", "modules.nsot.repo.commit"),
    "device_v2.seed_confirm": Stages(
        "device_v2.seed", "hash", NO_DEVICE,
        "n/a: a failed commit puts the file back; a seeded intent is corrected forward",
        "modules.nsot.seed.apply"),
    "device_v2.retry_confirm": Stages(
        "device_v2.retry", "hash", NO_DEVICE,
        "n/a: a retry is a recorded decision; a new rollback re-records the block",
        "modules.nsot.intent_ops.retry_apply"),
    "v2.ip_sla_commit": Stages(
        "v2.ip_sla", "fingerprint", NO_DEVICE, FORWARD, "modules.nsot.ip_sla_policy.apply"),
    # Board nsot-export (C2777): a network's NSOT export from NetBox, previewed with its hash
    # and what it changes, confirmed by that hash (and the committed file's), committed; the
    # commit is the record, and the next export corrects a wrong one.
    "sdn_v2.export_confirm": Stages(
        "sdn_v2.export_preview", "hash", NO_DEVICE, FORWARD, "modules.nsot.export.write"),
    # Lab 9 Objective 2 (C2902; board lab9-sdn artboard A): the OpenFlow configuration, each
    # switch planned again and its hash compared; verified on the switch and in the
    # controller's switch list; its undo sent and the switch read again on failure; recorded in
    # the network's SDN operation record. A template's confirmation is a commit.
    "sdn_switches_v2.configure_confirm": Stages(
        "sdn_switches_v2.configure_preview", "hash", "modules.sdn.openflow_config.seen_by_controller",
        "modules.sdn.openflow_config.roll_back_read", "modules.sdn.openflow_config.record"),
    "sdn_switches_v2.template_confirm": Stages(
        "sdn_switches_v2.template_preview", "template_sha256", NO_DEVICE, FORWARD,
        "modules.sdn.openflow_templates.confirm"),
    # C2854 (board app-publish): a version published, bound to its folder's hash, its test run
    # and the review policy; kept with the version's record, corrected forward by a new version.
    "sdn_v2.apps_publish_confirm": Stages(
        "sdn_v2.apps_publish_preview", "hash", NO_DEVICE, FORWARD, "modules.coderepo.publish"),
    # The operator's decision of 2026-11-10 (board authoring-from-words D, F and G): a new app
    # folder, or a new version of a registered app (C2905), added to the code repository as a
    # Draft, bound to the previewed commit's hash; verified by the fetch that registers it; the
    # write kept in the code repository's record.
    "sdn_v2.apps_draft_confirm": Stages(
        "sdn_v2.apps_draft_preview", "hash", "modules.apps.draft_write._register",
        "n/a: none: a new folder, or a new version whose earlier versions stay at their own "
        "commits; the push is fast-forward only; nothing to undo on a refusal",
        "modules.apps.draft_write._record"),
    # C718: Decline… and Undo decline…, one device's intent only.
    "v2.decline_confirm": Stages(
        "v2.decline_card", "hash", NO_DEVICE,
        "n/a: a failed commit puts the file back; a decline is undone by Undo decline…",
        "modules.nsot.decline.apply"),
    "v2.ip_sla_policy_set": Stages(
        "v2.ip_sla", "profile_hash", NO_DEVICE, FORWARD, "modules.nsot.ip_sla_policy.set_policy"),
    # ---- Templates
    # Today's Approve and template save (templates.approve, its preview templates.validate, and
    # templates.write_template) left at 7.8 (2026-10-17, P7-23) with their three gaps.
    # The v2 Templates page (7.6, boards A to C): the check is the preview, and the confirm is
    # bound to the fingerprint it showed AND the check's outcome as read (`seen`).
    "templates_v2.approve": Stages(
        "templates_v2.check", "seen in modules.nsot.approve_op.approve", NO_DEVICE,
        "modules.nsot.approval.revoke", "modules.nsot.approve_op.approve"),
    "templates_v2.revoke": Stages(
        "n/a: a withdrawal, recorded with its reason", "n/a: nothing is previewed", NO_DEVICE,
        "n/a: approve it again", "modules.nsot.approve_op.revoke"),
    # C566, board B: the diff and every bound device's measured change are the preview; the
    # confirm is bound to both blobs it showed (the network's copy and the shipped file).
    # C566, board A: Propose on v2, the preview card bound by the proposal's hash.
    "v2.profile_propose_commit": Stages(
        "v2.profile_propose_form", "hash", NO_DEVICE, FORWARD,
        "modules.nsot.profile_propose.apply"),
    "templates_v2.bring": Stages(
        "templates_v2.bring_form", "copy_blob",
        NO_DEVICE, FORWARD, "modules.nsot.template_write.commit"),
    # The template editor on v2 (cutover blocker 5): the check as typed is the preview (each
    # governed device's render against its golden, and what the commit revokes); the commit
    # is bound to the blob opened.
    "templates_v2.edit_commit": Stages(
        "templates_v2.edit_form", "base", NO_DEVICE, FORWARD,
        "modules.nsot.template_write.commit"),
    # Bindings on v2 (cutover blocker 5): the devices a change moves are the preview; the
    # commit is bound to the file committed then and to the change previewed.
    "templates_v2.bindings_apply": Stages(
        "templates_v2.bindings_preview", "fingerprint", NO_DEVICE, FORWARD,
        "modules.nsot.repo.save_templates"),
    # Seed the library on v2 (cutover blocker 5): the shipped files it adds are the preview,
    # the commit bound to the shipped library's signature; it never overwrites a file.
    "templates_v2.seed": Stages(
        "templates_v2.seed_form", "signature", NO_DEVICE, FORWARD,
        "modules.nsot.repo.save_templates"),
    # ---- NetBox
    # v2's NetBox page (cutover blocker 2), its preview a job, over `modules/netbox_ops.py`
    # (today's NetBox tab's three apply routes, the same core, left at 7.8, 2026-10-17).
    # Its Stop tracking (C954) is bound by the same token (`netbox_ops.forget` calls
    # `authorize`, the master switch aside), and recorded by `netbox_guard.record_removal`.
    # C2973 (board "Hosts found"): the hosts found, added to NetBox, or a moved host's cable.
    "sdn_hosts_v2.confirm": Stages(
        "sdn_hosts_v2.preview", "hash in modules.nsot.hosts_op.start_confirm",
        "n/a: each write's answer is NetBox's own object, and each host is judged by its every "
        "write (modules.nsot.hosts_op.write)",
        "modules.nsot.hosts_op._undo", "modules.netbox_jobs._write"),
    "netbox_v2.confirm": Stages(
        "netbox_v2.preview", "token in modules.netbox_ops.authorize",
        "MISSING: NetBox is not read back after an import; write failures are counted (C8)",
        "n/a: NetBox writes are not transactional; recovery is the tested backup (P.2)",
        # C1002: an import's update is recorded by `record_modified`, a removal and a Stop
        # tracking by `record_removal` (`netbox_jobs`); the route's record names both.
        "modules.netbox_guard.record_modified, modules.netbox_guard.record_removal"),
}

#: The gaps, counted: the test pins this number, so it can only go down.
# 2 -> 1 2026-12-31, measured: Create's run is recorded (C1178, `routes.onboard._record_create`).
# 6 -> 2 2026-10-17, measured: today's onboarding took its four with it (7.8, P7-25: Create's hash and
# run record, Abandon's preview and hash); v2's Create keeps the shared run-record gap.
# 10 -> 6 2026-10-17, measured: today's template editor took its three gaps (Approve's hash, the
# save's preview and hash) and today's intent editor its hash gap with them (7.8, P7-23).
# 17 -> 10 2026-10-17, measured: today's /run_command took its four LEGACY gaps with it (7.8,
# P7-22), and the ceiling had not followed today's NetBox tab's three (14 measured before this).
# 21 -> 17 2026-10-15, measured: today's /bulk_execute took its four LEGACY gaps with it (7.8).
# 46 -> 21 2026-10-15, measured: today's /templates/bindings took its two gaps with it at 7.8,
# and the ceiling had not followed the 7.8 removals before it (23 measured before this one).
# +1 2026-10-10: v2's NetBox confirm shares today's import's missing read-back (C8); today's three
# NetBox entries leave at 7.8 and take theirs with them.
# +1 2026-10-10: v2's Create shares today's Create's missing run record (one core); v2's
# Create and Abandon bind their confirms, so today's two hash gaps and Abandon's preview gap
# leave with today's routes at 7.8.
MISSING_CEILING = 1


# ---------------------------------------------------------------------------
# Operations that change a device with NO route (docs/HEAL_TO_INTENT.md section 11): a job the
# app starts itself, on a person's standing decision. The same five stages, each a reference
# that resolves (`hash` is a field the named function reads); tests/test_operation_stages.py
# holds every one.
# ---------------------------------------------------------------------------

JOBS = {
    # The automatic heal (board H, H4): the preview is the program from the heal's own read,
    # masked and recorded before anything is sent (`decide.program`, the decision's record);
    # the confirm is the network's policy, confirmed by its fingerprint as a verified person,
    # and each heal's program hash recomputed at apply and refused if it moved; verify is the
    # pipeline's and then the heal's (intent, a removed feature's symptom); rollback the
    # pipeline's, and after verify `roll_back_after`; the record the receipt, the decision's
    # outcome, the incident closed and the step log's act row (H6: its steps, the change record
    # and the NetBox journal entry).
    "heal_to_intent": Stages(
        # `apply_decision` releases its holds around `_apply_decision`, which recomputes and
        # compares the program's hash.
        "modules.heal.decide.program", "program_hash in modules.heal.act._apply_decision",
        "modules.pipeline._stage_verify", "modules.pipeline.roll_back_after",
        "modules.heal.steplog.record_act"),
    # C3829: the control strip's Self-healing switch turned on (`control_v2.heal`, gated
    # configure, so outside STAGES' confirm and approve population) runs the batch as a job
    # (`heal.batch.run`): the preview is the line beside the switch, its batch and hash
    # (`batch.preview`); the press carries that hash and is refused when it moved, unless it is
    # the switch-on's own "the problems open at the press" (`batch.press`); each restore is THE
    # heal act, verified and rolled back by the pipeline, each saved script by its own run; the
    # batch's approval and outcome are its rows in the network's heal decisions
    # (`batch._record_row`).
    "heal_batch": Stages(
        "modules.heal.batch.preview", "hash in modules.heal.batch.press",
        "modules.pipeline._stage_verify", "modules.pipeline.roll_back_after",
        "modules.heal.batch._record_row"),
}


# ---------------------------------------------------------------------------
# Where each operation's record is READ LATER (C359, the operator, 2026-10-03: a persist was
# readable now, on its result, and not later, in the device's History). Every gated route
# that can change a device or its record (confirm, approve, configure) names the
# `history_sources.SOURCES` that read its per-device record into the History tab, or says
# `n/a: <why>` (no device's record), or `MISSING: <why>` (a record nothing keeps; counted,
# only shrinking). tests/test_history_declared.py holds the population to the gate table and
# every named source to the registry History draws, so a new operation with no reader fails.
# ---------------------------------------------------------------------------

NOT_A_DEVICE = "n/a: changes the app, a list or its settings, never one device's record"
TEMPLATE = "n/a: changes a template or its approval, never one device's record"
PROFILE = "n/a: changes the network's monitoring profile, which no device's record holds"
SAVED = ("n/a: a saved plan, never one device's record; the installation's saved plans keep it "
         "(modules/nsot/saved_plans.py), each script's fires on its own track")

HISTORY = {
    # ---- confirm: sends to a device
    "v2.profile_apply_confirm": ("receipts", "golden"),
    "intent_layers_v2.change_approve": ("receipts", "golden"),
    "intent_layers_v2.change_go_on": ("receipts", "golden"),
    # Board R: the read-only account's rollout, each device's receipt and golden.
    "credential_profiles_v2.read_account_rollout_confirm": ("receipts", "golden"),
    "credential_profiles_v2.read_account_rollout_go_on": ("receipts", "golden"),
    "credential_profiles_v2.read_account_add": ("intent",),
    "credential_profiles_v2.read_account_probe_confirm": ("read_account_probes",),
    "v2.pair_apply_confirm": ("receipts", "golden"),
    "device_v2.deploy_confirm": ("receipts", "golden"),
    "device_v2.restore_confirm": ("receipts", "golden"),
    "device_v2.persist_confirm": ("rotation",),
    "device_v2.rekey_confirm": ("host_keys",),
    "console_servers_v2.rekey_confirm": ("host_keys",),
    "console_ztp_v2.survey_confirm": ("console_ztp",),
    "console_ztp_v2.kickstart_confirm": ("console_ztp",),
    "oob_onboard_v2.confirm": ("console_ztp", "onboarding"),
    "v2.save_confirm": ("rotation", "golden"),
    "device_v2.rotate_confirm": ("rotation", "golden", "intent"),
    "credential_profiles_v2.rotate_due_confirm": ("rotation", "golden", "intent"),
    "credential_profiles_v2.read_account_carry_confirm": ("rotation", "golden"),
    "onboard_v2.verify": ("onboarding", "golden"),
    "adopt_v2.confirm": ("onboarding", "golden"),
    "device_v2.reload_confirm": ("reloads", "restart_windows", "restarts"),
    "device_v2.restore_intent_confirm": ("receipts", "golden"),
    "device_v2.reload_verify": ("reloads",),
    "v2.history_reapply_confirm": ("receipts", "golden"),
    "onboard_v2.abandon": ("onboarding",),
    "update.apply": NOT_A_DEVICE,
    "dhcp_v2.reservation_confirm": ("n/a: changes a Kea reservation, never one device's record; "
                                    "the network's repository keeps it (dhcp/reservations.yml)"),
    "dhcp_v2.subnet_confirm": ("n/a: changes a Kea subnet, never one device's record; the "
                               "network's repository keeps it (dhcp/subnets.yml)"),
    "dhcp_v2.lease_confirm": ("n/a: releases a Kea lease, never one device's record; the "
                              "network's repository keeps it (dhcp/released-leases.yml)"),
    "dhcp_v2.exclusion_confirm": ("n/a: changes a Kea subnet's pools, never one device's "
                                  "record; the network's repository keeps it "
                                  "(dhcp/exclusions.yml)"),
    "update.return_to": NOT_A_DEVICE,
    "update.step_done": NOT_A_DEVICE,
    "update.step_decline": NOT_A_DEVICE,
    # ---- approve: a decision a later device change acts on
    "device_v2.capture_confirm": ("golden", "measured"),
    "onboard_v2.create": ("intent",),
    "intent_v2.commit": ("intent",),
    "intent_v2.words_commit": ("intent", "ai_calls"),
    "intent_v2.secrets_set": ("secret_values",),
    "device_v2.revert_confirm": ("intent",),
    "device_v2.keep_confirm": ("intent",),
    "device_v2.retry_confirm": ("retries",),
    "device_v2.seed_confirm": ("intent",),
    "device_v2.retire_confirm": ("n/a: a retired device has no History tab; its address shows its retired record, read from the retire commit (C185)"),
    "v2.ip_sla_commit": ("intent",),
    "v2.decline_confirm": ("intent",),
    # B8: the network's own record of each removal (the removal record), and of each import,
    # Remove and Stop tracking confirmed on v2's NetBox page (its job record), on History.
    "netbox_v2.confirm": ("netbox",),
    # C2973: each confirmed write of the hosts found, from its own job record.
    "sdn_hosts_v2.confirm": ("netbox",),
    "v2.ip_sla_policy_set": PROFILE,
    "templates_v2.approve": TEMPLATE,
    "templates_v2.revoke": TEMPLATE,
    "templates_v2.bring": TEMPLATE,
    "templates_v2.edit_commit": TEMPLATE,
    "templates_v2.bindings_apply": TEMPLATE,
    "templates_v2.seed": TEMPLATE,
    "v2.profile_propose_commit": PROFILE,
    # ---- configure
    # A saved command set (C548, R3): a commit as the person, read as one of the fleet's commits.
    "reads_v2.show_commands_save_set": ("commits",),
    # The columns ignored when grouping a run (C580): recorded on that run, drawn on its row.
    "reads_v2.show_commands_ignore": ("show_commands",),
    "privileged_v2.confirm": ("privileged",),
    # C2838: a re-subscribe and a re-add, each in the operations' record (History's privileged
    # source, `history_sources.privileged`).
    "resubscribe_v2.confirm": ("privileged",),
    "resubscribe_v2.readd": ("privileged",),
    "resubscribe_v2.close_confirm": ("privileged",),
    "plans_v2.approve": ("privileged",),
    "saved_plans_v2.save_script": SAVED,
    "saved_plans_v2.device_run": ("privileged",),
    "saved_plans_v2.save_action": SAVED,
    "saved_plans_v2.promote": SAVED,
    "fixes_v2.delete": ("saved_fixes",),
    "fixes_v2.restore": ("saved_fixes",),
    "fixes_v2.new_save": ("saved_fixes",),
    "fixes_v2.edit_save": ("saved_fixes",),
    "fixes_v2.automatic": ("saved_fixes",),
    "fixes_v2.mode": ("saved_fixes",),
    "fixes_v2.share": ("saved_fixes",),
    "saved_plans_v2.not_now": ("n/a: a person's choice not to save a verified fix, kept as a "
                               "line of the incident's troubleshooting record; no device"),
    "saved_plans_v2.approve_shape": ("n/a: a shape of Mercury's rule for raw lines, never one "
                                     "device's record; the network's shape store keeps it"),
    # A self-healing proposal (board H, H5 and H9): approved, its step log, receipt, golden and
    # the reset's Tier 2 record; declined, its step log alone.
    "heal_proposal_v2.approve": ("heal", "receipts", "golden", "privileged"),
    "heal_proposal_v2.decline": ("heal",),
    # Lift the halt (board H artboard E, C2471): kept in the network's heal decisions with who,
    # when and why; a network's halt, never one device's record, drawn on History (C2498).
    "heal_proposal_v2.lift": ("heal_halts",),
    # Right / Wrong on a dry-run record (board H artboard C, C2399): kept in the network's heal
    # decisions, and drawn on the dry-run record's own History row.
    "heal_proposal_v2.mark": ("n/a: a mark is kept in the network's heal decisions "
                              "(modules/heal/decisions.py) with who, when and why, and drawn "
                              "on the dry-run record's own History row (kind heal)"),
    # Known noise… (C534): a classification is an acknowledgement of its own kind, kept in the
    # acknowledgement record with who, when and why, drawn in History and withdrawn there.
    "incident_v2.known_noise": ("n/a: a classification is kept in the acknowledgement "
                                "record (modules/acknowledgements.py, modules/known_noise.py) "
                                "with who, when and why, drawn in History; it sends nothing "
                                "to a device"),
    # The incident page's AI troubleshooting section (board recurring-fixes v2): each choice
    # and proposal is a line of the incident's own troubleshooting record, drawn on its page.
    # The plan's steps' runs are each its device's run records, read by History's privileged
    # source; the plan's own record beside them.
    "fixit_v2.approve": ("privileged",),
    "fixit_v2.fix_with_script": ("privileged",),
    "fixit_v2.deny": ("n/a: a denial is one line of the incident's troubleshooting record "
                      "(modules/fixit/incident.py), drawn on the incident's page, never one "
                      "device's record"),
    "fixit_v2.modify": ("n/a: at most two AI calls kept in the fleet's ai_calls record, and one "
                        "proposal line of the incident's troubleshooting record, drawn on the "
                        "incident's page; the plan it proposes runs only on Approve"),
    "fixit_v2.ask_again": ("n/a: at most two AI calls kept in the fleet's ai_calls record, and "
                           "one proposal line of the incident's troubleshooting record, drawn "
                           "on the incident's page; the plan it proposes runs only on Approve"),
    "fixit_v2.start": ("n/a: one start line and at most two AI calls kept in the fleet's "
                       "ai_calls record, and one proposal line of the incident's "
                       "troubleshooting record, drawn on the incident's page; the plan it "
                       "proposes runs only on Approve"),
    "fixit_v2.handover": ("n/a: a hand-over is one line of the incident's troubleshooting "
                          "record and a kept write-up, linked from the incident's page; its send "
                          "is in the notifications' delivery log, never one device's record"),
    "fixit_v2.handover_send": ("n/a: a send again is in the notifications' delivery log; the "
                               "write-up it sends is the one already kept, never one device's "
                               "record"),
    "attention.acknowledge": ("acknowledgements", "restarts"),
    # C2971: a withdrawal is a line of the acknowledgement record, drawn as its own row, and a
    # restart's acknowledgement withdrawn reads unacknowledged again.
    "v2.attention_withdraw": ("acknowledgements", "restarts"),
    # C2003: a page's own stall, kept as a local record and drawn on History › Page stalls.
    "v2.stall_capture": ("page_stalls",),
    "restarts.planned": ("restart_windows",),
    # C1361: the device page's card declares and ends windows through the same records.
    "device_v2.planned_restart_declare": ("restart_windows",),
    "device_v2.planned_restart_end": ("restart_windows",),
    "device_v2.fault_drill_declare": ("fault_drills",),
    "device_v2.fault_drill_end": ("fault_drills",),
    "v2.history_view_save": ("saved_views",),
    "v2.history_view_pin": ("saved_views",),
    "v2.history_view_remove": ("saved_views",),
    "topology_v2.expected_declare": ("topology_expected",),
    "topology_v2.expected_withdraw": ("topology_expected",),
    "topology_v2.positions_save": ("topology_layout",),
    "topology_v2.positions_reset": ("topology_layout",),
    "credential_profiles_v2.save": ("credential_profiles",),
    "credential_profiles_v2.delete": ("credential_profiles",),
    "credential_profiles_v2.test": "n/a: a sign-in to one device with a profile's login, "
                                   "read-only; its answer is drawn on the profile's row and "
                                   "nothing is kept",
    "credential_profiles_v2.policy_save": ("credential_profiles",),
    "credential_profiles_v2.read_account_save": ("credential_profiles",),
    "credential_profiles_v2.read_account_drop": ("credential_profiles",),
    "v2.credentials_intact": ("breakglass",),
    "v2.credentials_check": ("breakglass",),
    "v2.credentials_drill": ("breakglass",),
    "v2.heartbeat_apply": ("heartbeat_windows",),
    "console_servers_v2.port_save": ("n/a: changes Mercury's console-server store, never one "
                                     "device's record; the store logs every write with who "
                                     "and when, drawn on Settings › Installation › Console "
                                     "servers"),
    "console_servers_v2.port_remove": ("n/a: changes Mercury's console-server store, never "
                                       "one device's record; the store logs the removal with "
                                       "who and when, drawn on the Console servers tab"),
    "console_servers_v2.key_generate": ("n/a: stores a console server's key in the credential "
                                        "store, never one device's record; the key's user, "
                                        "fingerprint and time are drawn on the Console "
                                        "servers tab"),
    # C2404: each kept in the network's settings record (`list_settings.changes`), which
    # History draws as a network's row with who, why and what moved; never one device's.
    "settings_v2.group_switch": ("network_settings",),
    "settings_v2.mode_switch": ("network_settings",),
    "settings_v2.group_save": ("network_settings",),
    "settings_v2.group_test": NOT_A_DEVICE,
    # SDN's controller connections (PHASE8_PLAN 17.1 S2, S11): a network's settings and a
    # Test that reads a controller, no device's.
    "settings_v2.sdn_save": NOT_A_DEVICE,
    "settings_v2.sdn_remove": NOT_A_DEVICE,
    # 16.11 item 1: a person's verdict on an AI answer, and its review, kept in ai_feedback.
    "ai_feedback_v2.say": NOT_A_DEVICE,
    "ai_feedback_v2.review": NOT_A_DEVICE,
    # C2009: a network's stage, kept in its settings record with who, before, after and why.
    "settings_v2.sdn_stage": ("network_settings",),
    # A network's code repository (board code-repository): its setting and a fetch, each kept
    # in the network's records (the settings record, the copy's record of fetches), never one
    # device's.
    "settings_v2.code_repo_save": ("network_settings",),
    "settings_v2.code_repo_fetch": NOT_A_DEVICE,
    "settings_v2.code_review_save": ("network_settings",),
    # Board E2a: a person's display name, kept in the installation's display names store with
    # who set it and when (its card on Settings › Installation draws that), never a device's.
    "settings_v2.display_name": NOT_A_DEVICE,
    # A person's own time zone, kept in the installation's time zones store with who set it,
    # when and where from (its card on Settings › Installation draws that), never a device's.
    "settings_v2.time_zone": NOT_A_DEVICE,
    # C3776: who holds an approval right, kept in the installation's settings record.
    "settings_v2.approval_right": NOT_A_DEVICE,
    # C2777: the network's NSOT export, one commit in its repository (History › Commits), never
    # one device's record.
    "sdn_v2.export_confirm": NOT_A_DEVICE,
    # C2854: a version's test run and its publication, kept with its record in the copy's record.
    "sdn_v2.apps_version_test": NOT_A_DEVICE,
    "sdn_v2.apps_publish_confirm": NOT_A_DEVICE,
    # The operator's decision of 2026-11-10: a Draft added, kept in the code repository's
    # record (who, when, the base, the commit, each file's hash), never one device's.
    "sdn_v2.apps_draft_confirm": NOT_A_DEVICE,
    # Heal to intent's policy (board H, H1 and H9): each kept in a settings record with who,
    # when and why (the network's, or the installation's for the kill switch); none is one
    # device's record.
    "heal_v2.policy_confirm": ("network_settings",),
    "heal_v2.turn_off": ("network_settings",),
    # The control strip's Self-healing toggle (C3748): the network's settings record; turned
    # on with its line's hash (C3823), G6's batch: each device's heal, as an approved heal.
    "control_v2.heal": ("heal", "receipts", "golden", "network_settings"),
    "ai_classes_v2.device_state_on": NOT_A_DEVICE,
    "ai_classes_v2.device_state_off": NOT_A_DEVICE,
    "ai_classes_v2.configuration_on": NOT_A_DEVICE,
    "ai_classes_v2.configuration_off": NOT_A_DEVICE,
    "heal_v2.notify_save": ("network_settings",),
    "heal_v2.stop_everywhere": NOT_A_DEVICE,
    "heal_v2.resume": NOT_A_DEVICE,
    # Notifications (board H, artboard B; H9): the installation's teams store and delivery log,
    # never one device's record (a send's row is History's notifications source).
    **{f"notify_v2.{e}": NOT_A_DEVICE for e in (
        "relay_password", "relay_test", "team_add", "email_add", "code_send", "code_verify",
        "dest_enabled", "dest_test", "dest_remove", "webhook_add", "webhook_edit")},
    "settings_v2.sdn_test": NOT_A_DEVICE,
    "settings_v2.sdn_saved_test": NOT_A_DEVICE,
    "sdn_v2.controller_test": NOT_A_DEVICE,
    "sdn_v2.flow_confirm": ("sdn_operations",),
    # Lab 9 Objective 2 (C2902): each switch's OpenFlow configuration, one SDN operation record;
    # a template's confirmation a commit, History's commits.
    "sdn_switches_v2.configure_confirm": ("sdn_operations",),
    "sdn_switches_v2.template_confirm": TEMPLATE,
    # Lab 9 B1 (C2903): Analyse this network changes no device; its collection reads, its
    # answer is an AI call, its planted issues are the network's evaluation sheet.
    # C3001: each collection is a row of the network's own History (who, how verified, the
    # snapshot it kept and what that holds), read from the analyst's record of collections.
    "sdn_analyse_v2.collect": ("sdn_collections",),
    "sdn_analyse_v2.ask": "n/a: one AI call, kept in the fleet's ai_calls record with its "
                          "findings in the network's analyst record; no device changes",
    "sdn_analyse_v2.ask_tools": "n/a: up to two AI calls kept in the fleet's ai_calls record, "
                                "their reads (answered from the kept snapshot) in the send "
                                "log, the findings in the network's analyst record; no device "
                                "changes (Lab 9 B4)",
    "sdn_analyse_v2.recheck": "n/a: no AI call and no device: a recorded answer checked again "
                              "against its kept snapshot, the result in the network's analyst "
                              "record beside the first check and a row of the call's record of "
                              "use",
    "sdn_analyse_v2.planted_add": "n/a: a planted issue is kept on the network's evaluation "
                                  "sheet (modules/sdn/analyst.py), never a device's record",
    "sdn_analyse_v2.planted_why": "n/a: a person's note on the network's evaluation sheet, "
                                  "never a device's record",
    # C2913: a planted issue corrected or removed, each change in the sheet's own history.
    "sdn_analyse_v2.planted_edit": "n/a: a planted issue corrected on the network's evaluation "
                                   "sheet, its before and after in the sheet's history, never "
                                   "a device's record",
    "sdn_analyse_v2.planted_remove": "n/a: a planted issue taken off the network's evaluation "
                                     "sheet, kept marked removed with its history, never a "
                                     "device's record",
    # P6: the controller host's deploys, one receipt each (modules/controller_deploy_receipts.py).
    "sdn_v2.apps_confirm": ("controller_deploys",),
    "sdn_v2.response_confirm": ("sdn_operations",),
    "sdn_v2.reapply_confirm": ("sdn_operations",),
    # C2904: each switch's operation of a steering or its removal, as every flow operation's.
    "sdn_dhcp_v2.confirm": ("sdn_operations",),
    "sdn_dhcp_v2.remove_confirm": ("sdn_operations",),
    # Lab 9 B2: a policy's flows are one SDN operation's record; its draft is one AI call.
    "sdn_policies_v2.confirm": ("sdn_operations",),
    "sdn_policies_v2.committed_confirm": ("sdn_operations",),
    "sdn_policies_v2.draft": "n/a: one AI call, kept in the fleet's ai_calls record (its "
                             "subject the network); its draft sends nothing, and its confirm "
                             "is recorded by sdn_policies_v2.confirm",
    "v2.seen_run": "n/a: which runs a person has opened or dismissed is kept per person "
                       "(modules/seen_runs.py), never a device's record; the run and its "
                       "record are untouched",
    "control_v2.run_seen": "n/a: a finished batch run's line dismissed from the control strip "
                           "is kept per person (modules/seen_runs.py), never a device's "
                           "record; the run and its record are untouched",
    "sdn_v2.response_dismiss": "n/a: a dismissal is kept with the network's SDN responses "
                               "(modules/sdn/loop.py), never a device's record",
    "sdn_v2.link_verify": "n/a: a reroute's verify is kept on the network's link-failure card "
                          "(modules/sdn/link_failure.py) and sends nothing to a device",
    "sdn_v2.link_dismiss": "n/a: a dismissal is kept on the network's link-failure card "
                           "(modules/sdn/link_failure.py), never a device's record",
    "sdn_v2.capabilities_read": "n/a: the capability matrix is the network's own store "
                                "(modules/sdn/capability.py), read only from the switches",
    "sdn_v2.watch_propose": "n/a: a person's proposal is kept with the network's SDN responses "
                            "(modules/sdn/loop.py), never a device's record; the response's "
                            "confirm is recorded by sdn_v2.response_confirm",
    "sdn_v2.policy_set": NOT_A_DEVICE,
    "sdn_v2.mode_set": ("sdn_modes",),
    "sdn_v2.declared_add": ("sdn_modes",),
    "sdn_v2.declared_end": ("sdn_modes",),
    "sdn_v2.loop_set": "n/a: the loop's start and stop are kept in its log (modules/sdn/loop.py), "
                       "never a device's record",
    "sdn_v2.response_classify": "n/a: one AI call, kept in the fleet's ai_calls record (its "
                                "subject the detection); its proposal changes nothing until "
                                "sdn_v2.response_confirm sends it",
    "settings_v2.records_save": NOT_A_DEVICE,
    "settings_v2.records_test": NOT_A_DEVICE,
    "settings_v2.records_replace": NOT_A_DEVICE,
    "settings_v2.records_store_apply": NOT_A_DEVICE,
    "network_v2.choose": NOT_A_DEVICE,
    "settings_v2.network_create": NOT_A_DEVICE,
    "settings_v2.network_source_apply": NOT_A_DEVICE,
    "settings_v2.network_delete": NOT_A_DEVICE,
    # The installation's settings record, drawn on History (the operator, 2026-10-27).
    "settings_v2.install_save": ("installation_settings",),
    "settings_v2.install_test": NOT_A_DEVICE,
    "v2.monitoring_alert_explain": "n/a: one AI call, kept in the fleet's ai_calls record, "
                                   "and its answer kept with its pack in explain_answers "
                                   "(C1853), never one device's record",
    "v2.monitoring_alert_history_evidence": "n/a: a past alert's evidence pack, rebuilt and "
                                            "kept in the evidence pack record; reaches no "
                                            "device",
    "v2.monitoring_alerts_history_backfill_start": "n/a: Grafana's past alert transitions "
                                                   "read into the installation's alert "
                                                   "history as a job; reaches no device",
    "v2.monitoring_alert_pack_rebuild": "n/a: a past alert's evidence pack built again and "
                                        "kept beside the one it replaces in the evidence pack "
                                        "record; reaches no device",
    "v2.history_ask_metrics_words": "n/a: one AI call, kept in the fleet's ai_calls record, "
                                    "never one device's record",
    "assistant_v2.ask": "n/a: one AI call (or none: a manual gap), kept in the fleet's ai_calls "
                        "record, the gap in the manual's gaps record; reaches no device",
    # The chat (2026-11-28): the person's own conversation files, and a stopped call's use.
    "assistant_v2.stop": "n/a: marks the person's own turn stopped (its call's use kept in the "
                         "fleet's ai_calls record); reaches no device",
    "assistant_v2.new": "n/a: the person's own conversation put aside in their past "
                        "conversations; reaches no device",
    "assistant_v2.reopen": "n/a: a past conversation of the person's made current again; "
                           "reaches no device",
    "v2.history_ask_logs_words": "n/a: one AI call, kept in the fleet's ai_calls record, "
                                 "never one device's record",
    # PHASE8_PLAN 16.11 item 3: the call's subject is the device, so its History draws it.
    "device_v2.deploy_change_record": ("ai_calls",),
    "intent_v2.words": "n/a: one AI call, kept in the fleet's ai_calls record (its subject the "
                       "device); its draft writes nothing, and its commit is intent_v2.commit's",
    "settings_v2.install_replace": ("installation_settings",),
    "settings_v2.install_writes_off": ("installation_settings",),
    "settings_v2.install_ai_allow": ("installation_settings",),
    "settings_v2.install_ai_off": ("installation_settings",),
    # Settings › AI's background features (C1843): each change in the installation's settings
    # record (`background._record`), drawn on History.
    # C3732: the catch-up's choice is in the same record; each start in its incident's.
    "settings_v2.ai_on": ("installation_settings",),
    "settings_v2.ai_off": ("installation_settings",),
    "settings_v2.ai_caps": ("installation_settings",),
    # Gate 2 (C3769): a network's AI troubleshooting, in the same record; each start Automatic
    # makes in its incident's.
    "settings_v2.ai_ts_level": ("installation_settings",),
    "settings_v2.ai_ts_limits": ("installation_settings",),
    "settings_v2.install_ratify": NOT_A_DEVICE,
    "settings_v2.install_own_pages": NOT_A_DEVICE,
    "settings_v2.platforms_preview": NOT_A_DEVICE,
    "settings_v2.platforms_apply": NOT_A_DEVICE,
    "settings_v2.diag_drift_interval": NOT_A_DEVICE,
    "settings_v2.diag_drift_switch": NOT_A_DEVICE,
}

#: Sources whose records no gated route above writes: a process that ended holding a device,
#: and the break-glass export's reveal route. Each says which.
WRITTEN_ELSEWHERE = {
    "interrupted": "a process that ended while it held the device (device_ops)",
    "reader_restarts": "each reader thread Mercury started again after it stopped, written by "
                       "the readers' supervisor in the app's own process "
                       "(`reader_job.supervise_once`, C3330); no route writes it",
    "heal": "the self-healing step log (modules/heal/steplog.py), written by the heal's "
            "decision and its act, jobs the app starts itself (JOBS' heal_to_intent), and by "
            "the record of a heal whose job ended first (modules/heal/interrupted.py); no "
            "route writes it (board H, H6)",
    "endpoint_moves": "each change of where an endpoint is attached (modules/"
                      "endpoint_history.py, C1793), written by the endpoint reader's after-store "
                      "step; no route writes it",
    "notifications": "each attempt to deliver a notification, written by the sender "
                     "(modules/notify/delivery.py) whoever asked: a heal's incident event, a "
                     "Test send or a verification code (board H, H7)",
    "grafana_writes": "every write Mercury sends to Grafana, recorded by the integration that "
                      "sends it (modules/integrations/grafana.py: a silence set, moved or "
                      "expired), whoever it was for",
    "alert_rule_changes": "a change to a Grafana alert rule made in Grafana, recorded by the "
                          "alerts reader's after-store step from the ruler (modules/"
                          "alert_rule_changes.py, C1886): no Mercury operation writes it",
    "breakglass": "the break-glass export, a reveal route (routes/breakglass.py)",
    "remote_verifies": "each Verify of a network's remote (`remote.verify`), from History's "
                       "Verify the remote (a read-only check) and the set-up card's write probe; "
                       "neither changes a device or its record",
    "ai_reads": "each read the heal analysis's loop sent, written by the send log "
                "(modules/ai/read_log.py) before pass 2 is asked, whoever's analysis it was; no "
                "route writes it (board H, H26)",
    "ai_missing": "each read or operation an AI investigation wanted that Mercury lacks, "
                  "written by the investigation's job after its check "
                  "(modules/ai/missing.py, C3663); no route writes it, and nothing acts on it",
    "diagnoses": "each diagnosis Diagnose… ran, written to the self-healing step log "
                 "(modules/heal/steplog.py) by its job, which a reveal route starts "
                 "(device_v2.diagnose_run; board H, H16), never a confirm",
    # The fleet's own records (C369, board D): about no one device, read by the one timeline.
    "commits": "a commit touching no device's golden or intent: the monitoring profile, the "
               "templates, a policy (every writer, through repo.commit())",
    "decisions": "a Save All's baseline decision, its commit's Baseline: trailer",
    "updates": "the app's updater (deploy/update), not a device",
    "host_steps": "a person's word on the Update page about a host step a release asked for, "
                  "said done (update.step_done) or declined with a reason "
                  "(update.step_decline): the installation's record, about no device",
    "inventory_edits": "a device's inventory row edited (its role) by the host script "
                       "`scripts/nmas-inventory-role` through `inventory_edit.apply` (C1329): "
                       "no route writes it",
    "approvals": "the drift check queues an item (modules/drift_check.py) and a capture of the "
                 "device closes it (device_v2.capture_confirm, routes.golden.apply_captures); "
                 "the approve and reject routes left with the AI family (D15)",
    "show_commands": "a Show commands run's record (modules/nsot/reads.py), written by the two "
                     "reveal routes that read devices, Ask the device and Show commands",
    "ai_calls": "the AI gateway's record (modules/ai/calls.py), one row per call, written by "
                "modules/ai/gateway.ask whoever calls it: the connection check "
                "(modules/ai/connection.py) and each Phase 8 feature",
    "reveals": "the reveal record (modules/reveal_audit.py), written by the reveal routes: a "
               "golden version (device_v2.golden_reveal), a bootstrap config "
               "(onboard_v2.bootstrap, onboard.bootstrap, the ZTP responder) and a log line "
               "(v2.history_ask_logs_reveal); today's golden version and diff (golden.version, "
               "golden.diff) left at 7.8 with today's index (P7-27)",
}

#: The history gaps, counted: only down (12 -> 9, 2026-10-12: the three credential profile JSON
#: routes removed at 7.8; 9 -> 7, 2026-10-13: Device files' upload and delete removed at 7.8;
#: 7 -> 5 the same day: Bulk file actions' upload and delete; 5 -> 3, 2026-10-14: the assistant's
#: chat and agent run, removed with the AI family, D15; 3 -> 2, 2026-10-15: today's bulk
#: commands, /bulk_execute, removed at 7.8; 2 -> 1, 2026-10-17: today's /run_command, removed
#: at 7.8 with today's device page, P7-22; 1 -> 0, 2026-10-19: the heartbeat windows'
#: re-measure has its History source, C360, K31).
HISTORY_MISSING_CEILING = 0
