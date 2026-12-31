"""Every action a person takes in Mercury, declared: does Mercury also do it by itself, and if
not, why a person (the operator, 2026-11-14, C3585; docs/MANUAL_STEPS.md's rule, "Mercury
automates labour; people make decisions").

The question a manual step must answer is "why is this not automatic?", and until this table
nothing asked it: a new button shipped with its gate (`route_gates`) and its stages
(`operation_stages`) declared, and no word on why a person presses it.

**The population** is two things, and `tests/test_action_registry.py` holds the table to both
exactly, so an action added without a declaration fails there:
- every endpoint `route_gates.GATES` gates (its kind is not ``not_device``; a preview, a read or
  a layout changes nothing and is said there);
- every script of ours and ``systemctl`` command a string in the product names (`COMMANDS`),
  since a row that says "run this" is an action too.

**What each is declared as, one of four:**
- `automated`: Mercury does it by itself, and the control is a person's way to do it now. It
  names the code that does it without a person, and the test resolves the name.
- `manual`: a person's, for one of the operator's fixed `REASONS`. Nothing else is a reason:
  "not built yet" is not one.
- `labour`: a person does it today and no listed reason says they should. It names the register
  row that removes it, and the test holds that row OPEN: once the row closes, the action is
  declared again as what it became.
- `own`: no step of Mercury's work at all. A person's own question, view, note or word about
  themselves, which nothing waits on. This one isn't on the operator's list, since the list
  says why a STEP needs a person, and these are not steps.
"""

from dataclasses import dataclass

#: The operator's fixed list, 2026-11-14. Adding to it is the operator's.
REASONS = {
    "approve": "approving a change plan",
    "secret": "entering a secret",
    "judgment": "a judgment or risk decision: credentials or AAA, something irreversible, "
                "adopting into intent",
    "spend": "paid spend beyond the caps",
}

KINDS = ("automated", "manual", "labour", "own")


@dataclass(frozen=True)
class Action:
    kind: str
    why: str
    #: `manual`: a key of `REASONS`.
    reason: str = ""
    #: `automated`: ``module.attribute``, or a script under static/js the page runs itself.
    by: str = ""
    #: `labour`: the open register row that removes it.
    finding: str = ""


ACTIONS: dict = {}
COMMANDS: dict = {}


def _put(table: dict, names: tuple, action: Action) -> None:
    for name in names:
        if name in table:
            raise ValueError(f"{name} is declared twice in modules/action_registry.py")
        table[name] = action


def _manual(reason: str, why: str, *names, table=ACTIONS) -> None:
    if reason not in REASONS:
        raise ValueError(f"{reason!r} is not one of the operator's reasons: {sorted(REASONS)}")
    _put(table, names, Action("manual", why, reason=reason))


def _automated(by: str, why: str, *names, table=ACTIONS) -> None:
    _put(table, names, Action("automated", why, by=by))


def _labour(finding: str, why: str, *names, table=ACTIONS) -> None:
    _put(table, names, Action("labour", why, finding=finding))


def _own(why: str, *names, table=ACTIONS) -> None:
    _put(table, names, Action("own", why))


# ── Mercury does it by itself; the control does it now ─────────────────────────────────────

_automated("modules.pipeline._stage_save_startup",
           "a verified deploy saves startup itself; the control saves a change made elsewhere, "
           "or one whose verify could not tell",
           "v2.save_confirm", "device_v2.persist_confirm")
_automated("modules.nsot.scheduled_rotation.tick",
           "a profile's rotation policy rotates its devices on schedule, in their window",
           "credential_profiles_v2.rotate_due_confirm", "device_v2.rotate_confirm")
_automated("modules.nsot.remote.auto_push_decision",
           "with automatic publishing on, every commit is published as it is made",
           "remote.push")
_automated("modules.heal.act.start_decided",
           "in Auto, self-healing starts the fix it decided without an approval",
           "heal_proposal_v2.approve")
_automated("modules.heal.act.act_one",
           "in Auto, self-healing brings a lost telemetry stream back itself",
           "resubscribe_v2.confirm", "resubscribe_v2.readd", "resubscribe_v2.close_confirm")
_automated("modules.heal_notice.run_fixit",
           "at Automatic, an incident self-healing could not fix is investigated as it happens",
           "fixit_v2.start")
_automated("modules.sdn.loop.run_pass",
           "in an AUTO window, the loop classifies and answers what a person approved it to",
           "sdn_v2.response_classify", "sdn_v2.response_confirm")
_automated("modules.sdn.link_failure.verify",
           "a failed link's reroute is verified as the loop sees it; the control verifies again",
           "sdn_v2.link_verify")
_automated("modules.sdn.loop.start",
           "the loop reads what each switch can do as it starts",
           "sdn_v2.capabilities_read")
_automated("modules.nsot.reload_op.run",
           "a reload verifies itself; the control verifies again once the device is back",
           "device_v2.reload_verify")
_automated("modules.evidence_pack.after_alerts_read",
           "an alert's evidence is built as it fires; the control builds one for an alert "
           "Mercury was not there for, or an older pack again",
           "v2.monitoring_alert_history_evidence", "v2.monitoring_alert_pack_rebuild")
_automated("modules.readers.integration_health.READER",
           "every service in use is checked on a schedule; the control checks one now, as it "
           "is being set up",
           "settings_v2.group_test", "settings_v2.install_test", "settings_v2.records_test")
_automated("modules.readers.sdn_controllers.READER",
           "every saved controller is read on a schedule; the control checks one now",
           "sdn_v2.controller_test", "settings_v2.sdn_saved_test", "settings_v2.sdn_test")
_automated("modules.readers.credential_health.READER",
           "every device's login is checked on a schedule; the control checks one profile now",
           "credential_profiles_v2.test")
_automated("static/js/nmas_credentials.js",
           "the page checks the file it downloaded and sends its word",
           "v2.credentials_intact")
_automated("static/js/nmas_v2.js",
           "the page records its own stall",
           "v2.stall_capture")

# ── A change plan a person approves, read in its preview and bound by its hash ──────────────

_manual("approve", "sends configuration, or puts an earlier one back, on devices",
        "device_v2.deploy_confirm", "device_v2.restore_confirm",
        "device_v2.restore_intent_confirm", "device_v2.revert_confirm",
        "v2.history_reapply_confirm", "v2.pair_apply_confirm", "v2.profile_apply_confirm",
        "intent_layers_v2.change_approve", "intent_layers_v2.change_go_on",
        "plans_v2.approve", "fixit_v2.approve", "fixit_v2.fix_with_script",
        "saved_plans_v2.device_run", "privileged_v2.confirm")
_manual("approve", "gives a device an account, or rolls one out",
        "adopt_v2.confirm", "credential_profiles_v2.read_account_rollout_confirm",
        "credential_profiles_v2.read_account_rollout_go_on",
        "credential_profiles_v2.read_account_probe_confirm",
        "credential_profiles_v2.read_account_carry_confirm")
_manual("approve", "types on a device's console, or brings one into the network through it",
        "console_ztp_v2.survey_confirm", "console_ztp_v2.kickstart_confirm",
        "oob_onboard_v2.confirm", "onboard_v2.create")
_manual("approve", "changes what DHCP serves",
        "dhcp_v2.subnet_confirm", "dhcp_v2.reservation_confirm", "dhcp_v2.exclusion_confirm",
        "dhcp_v2.lease_confirm")
_manual("approve", "writes to NetBox, the source of truth",
        "netbox_v2.confirm", "sdn_hosts_v2.confirm")
_manual("approve", "changes an SDN switch, its controller or the apps on it",
        "sdn_v2.flow_confirm", "sdn_v2.reapply_confirm", "sdn_v2.apps_confirm",
        "sdn_dhcp_v2.confirm", "sdn_dhcp_v2.remove_confirm", "sdn_policies_v2.confirm",
        "sdn_policies_v2.committed_confirm", "sdn_switches_v2.configure_confirm")
_manual("approve", "moves Mercury itself to another release",
        "update.apply", "update.return_to")
_manual("approve", "commits what Mercury worked out, before any device is sent it",
        "v2.ip_sla_commit", "v2.ip_sla_policy_set", "v2.profile_propose_commit",
        "credential_profiles_v2.read_account_add")
_manual("approve", "moves stored data, as its preview listed",
        "settings_v2.records_store_apply", "settings_v2.platforms_apply",
        "settings_v2.platforms_preview")

# ── A secret a person types or takes away ───────────────────────────────────────────────────

_manual("secret", "the value is typed by the person who holds it",
        "intent_v2.secrets_set", "credential_profiles_v2.save",
        "credential_profiles_v2.read_account_save", "notify_v2.relay_password",
        "notify_v2.webhook_add", "notify_v2.webhook_edit", "settings_v2.install_replace",
        "settings_v2.records_replace", "settings_v2.sdn_save", "settings_v2.group_save",
        "console_servers_v2.port_save")
_manual("secret", "Mercury never holds the break-glass passphrase",
        "breakglass.export", "v2.credentials_check", "v2.credentials_drill")
_manual("secret", "shows one person a value Mercury keeps masked, on their word",
        "device_v2.golden_reveal", "onboard_v2.bootstrap", "v2.history_ask_logs_reveal")

# ── A judgment or a risk decision ───────────────────────────────────────────────────────────

_manual("judgment", "adopts something into intent, or says what approved intent is",
        "intent_v2.commit", "intent_v2.words_commit", "device_v2.capture_confirm",
        "device_v2.keep_confirm", "device_v2.seed_confirm", "v2.decline_confirm")
_manual("judgment", "approves how a device's configuration is rendered",
        "templates_v2.approve", "templates_v2.revoke", "templates_v2.edit_commit",
        "templates_v2.bindings_apply", "templates_v2.bring", "templates_v2.seed",
        "sdn_switches_v2.template_confirm")
_manual("judgment", "what joins or leaves the network",
        "device_v2.retire_confirm", "onboard_v2.abandon", "settings_v2.network_create",
        "settings_v2.network_delete", "settings_v2.network_source_apply")
_manual("judgment", "takes a device down, or declares that it may go down",
        "device_v2.reload_confirm", "restarts.planned", "device_v2.fault_drill_declare",
        "device_v2.fault_drill_end", "device_v2.planned_restart_declare",
        "device_v2.planned_restart_end")
_manual("judgment", "trusts a key a device answers with, or a credential's use",
        "device_v2.rekey_confirm", "console_servers_v2.rekey_confirm",
        "console_servers_v2.key_generate", "console_servers_v2.port_remove",
        "credential_profiles_v2.delete", "credential_profiles_v2.policy_save",
        "credential_profiles_v2.read_account_drop")
_manual("judgment", "says a blocked or stopped change may go again",
        "device_v2.retry_confirm", "heal_proposal_v2.lift")
_manual("judgment", "how far Mercury may act with no one present",
        "control_v2.heal", "heal_v2.policy_confirm", "heal_v2.resume",
        "heal_v2.stop_everywhere", "heal_v2.turn_off", "heal_v2.notify_save",
        "saved_plans_v2.promote", "fixes_v2.automatic", "fixes_v2.mode",
        "sdn_v2.mode_set", "sdn_v2.policy_set", "sdn_v2.loop_set", "settings_v2.sdn_stage",
        "settings_v2.diag_drift_interval", "settings_v2.diag_drift_switch")
_manual("judgment", "whether a proposed fix is the right one",
        "heal_proposal_v2.decline", "heal_proposal_v2.mark", "fixit_v2.deny",
        "fixit_v2.modify", "fixit_v2.handover", "fixit_v2.handover_send",
        "sdn_v2.response_dismiss", "sdn_v2.link_dismiss", "sdn_v2.watch_propose")
_manual("judgment", "whether a fix is kept for next time, and for which networks",
        "saved_plans_v2.save_action", "saved_plans_v2.save_script",
        "saved_plans_v2.approve_shape", "saved_plans_v2.not_now", "fixes_v2.new_save",
        "fixes_v2.edit_save", "fixes_v2.share", "fixes_v2.delete", "fixes_v2.restore")
_manual("judgment", "says a warning is understood, expected or noise",
        "attention.acknowledge", "v2.attention_withdraw", "incident_v2.known_noise",
        "topology_v2.expected_declare", "topology_v2.expected_withdraw",
        "sdn_v2.declared_add", "sdn_v2.declared_end", "reads_v2.show_commands_ignore")
_manual("judgment", "what leaves this host, and where it goes",
        "remote_v2.acknowledge", "remote_v2.auto_push", "remote_v2.connect",
        "remote_v2.write_probe", "settings_v2.code_repo_save")
_manual("judgment", "what the AI may be shown",
        "ai_classes_v2.configuration_on", "ai_classes_v2.configuration_off",
        "ai_classes_v2.device_state_on", "ai_classes_v2.device_state_off")
_manual("judgment", "who may do what, and how Mercury checks them",
        "settings_v2.approval_right", "settings_v2.code_review_save",
        "settings_v2.install_own_pages", "settings_v2.install_ratify",
        "settings_v2.install_writes_off")
_manual("judgment", "which service Mercury uses, and how a network is set up",
        "settings_v2.install_save", "settings_v2.records_save", "settings_v2.group_switch",
        "settings_v2.mode_switch", "settings_v2.sdn_remove")
_manual("judgment", "who is told, and proof that an address is theirs",
        "notify_v2.team_add", "notify_v2.email_add", "notify_v2.code_send",
        "notify_v2.code_verify", "notify_v2.dest_enabled", "notify_v2.dest_remove",
        "notify_v2.dest_test", "notify_v2.relay_test")
_manual("judgment", "writes or publishes code a controller will run",
        "sdn_v2.apps_draft_confirm", "sdn_v2.apps_publish_confirm", "sdn_policies_v2.draft")
_manual("judgment", "whether a host step the release owes is still needed",
        "update.step_decline")

# ── What the AI may spend ───────────────────────────────────────────────────────────────────

_manual("spend", "turns paid calls on or off, or moves what they may cost",
        "settings_v2.ai_on", "settings_v2.ai_off", "settings_v2.ai_caps",
        "settings_v2.ai_ts_level", "settings_v2.ai_ts_limits",
        "settings_v2.install_ai_allow", "settings_v2.install_ai_off")

# ── Done by a person today, and by no listed reason ─────────────────────────────────────────

_labour("C1464", "a device a person approved, which fetched its configuration, could be "
                 "verified as it answers",
        "onboard_v2.verify")
_labour("C1463", "the rules follow from committed intent, so the commit that changes them "
                 "could write them",
        "v2.heartbeat_apply")
_labour("C1462", "a person runs the host's script, then tells Mercury they did",
        "update.step_done")
_labour("C4596", "the outcome is already decided by a commit made elsewhere, so seeing that "
                 "commit could do it",
        "settings_v2.code_repo_fetch", "sdn_v2.export_confirm", "sdn_v2.apps_version_test")

# ── A person's own question, view or word ───────────────────────────────────────────────────

_own("asks the AI a question, inside the caps",
     "assistant_v2.ask", "assistant_v2.new", "assistant_v2.reopen", "assistant_v2.stop",
     "fixit_v2.ask_again", "intent_v2.words", "v2.history_ask_logs_words",
     "v2.history_ask_metrics_words", "v2.monitoring_alert_explain", "sdn_analyse_v2.ask",
     "sdn_analyse_v2.ask_tools", "sdn_analyse_v2.recheck", "device_v2.deploy_change_record")
_own("asks a device or the network a question; nothing is changed",
     "reads_v2.ask_run", "reads_v2.show_commands_run", "reads_v2.logging_path_run",
     "device_v2.diagnose_run", "topology_v2.path_run", "privileged_v2.preview",
     "sdn_v2.apps_preview", "settings_v2.platforms_test", "sdn_analyse_v2.collect",
     "v2.monitoring_alerts_history_backfill_start")
_own("keeps a view, a layout or a set of commands the way a person wants it",
     "v2.history_view_save", "v2.history_view_pin", "v2.history_view_remove",
     "topology_v2.positions_save", "topology_v2.positions_reset",
     "reads_v2.show_commands_save_set", "network_v2.choose", "settings_v2.time_zone",
     "settings_v2.display_name", "control_v2.run_seen", "v2.seen_run")
_own("says whether an answer was right, or what it should have found",
     "ai_feedback_v2.say", "ai_feedback_v2.review", "sdn_analyse_v2.planted_add",
     "sdn_analyse_v2.planted_edit", "sdn_analyse_v2.planted_remove",
     "sdn_analyse_v2.planted_why")


# ── Commands the product's own words name ───────────────────────────────────────────────────

def _command(declare, first, why, *names):
    declare(first, why, *names, table=COMMANDS)


_command(_manual, "secret", "opens or makes the break-glass record, whose passphrase Mercury "
                            "never holds, or gives a login back when Mercury cannot sign in",
         "nmas-breakglass", "nmas-local-account", "nmas-retire",
         "nmas-check-credential")
_command(_manual, "judgment", "puts a credential right after an operation stopped partway, "
                              "when only a person can say which one the device holds",
         "nmas-adopt-recover", "nmas-rotation-recover", "nmas-credential-dedupe",
         "nmas-setting-not-applicable")
_command(_manual, "approve", "returns the host to an earlier release",
         "nmas-rollback", "nmas-deploy")
_command(_manual, "approve", "runs a measured probe on a device, its plan read first",
         "nmas-removal-probe", "nmas-tier2-probe", "nmas-telemetry-reset-probe")
_command(_manual, "approve", "corrects NetBox's schema or masks what it holds, its plan read "
                             "first",
         "nmas-netbox-mask-context", "nmas-netbox-role-kind")
_command(_automated, "modules.nsot.config_check.run",
         "every commit to a config repository is checked as it lands",
         "nmas-config-check")
_command(_automated, "modules.pipeline._stage_save_startup",
         "a verified deploy saves startup itself; the script is the path with Mercury down",
         "nmas-persist-native")
_command(_automated, "modules.job_health.health",
         "a timer of Mercury's own runs it, and its row says when it has not",
         "nmas-startup-check", "nmas-ztp-responder", "nmas-local-ci")
_command(_automated, "modules.readers.netbox_secrets.READER",
         "NetBox is searched for stored secrets on a schedule; the script searches now",
         "nmas-check-secret-storage")
_command(_labour, "C1329", "a device's role is edited only by this host command until Mercury "
                           "offers the edit as an operation of its own",
         "nmas-inventory-role")
_command(_labour, "C1462", "root's files on the host, so a person runs the script",
         "nmas-update-check", "nmas-render-units",
         "scripts/host-steps/c1346-ztp-relayed-firewall.sh",
         "scripts/host-steps/c1403-ztp-lease-identity.sh",
         "scripts/host-steps/c3078-collector-close-install.sh",
         "scripts/host-steps/c529-step2-reservation-files.sh",
         "scripts/host-steps/c529-step5-subnet-files.sh",
         "scripts/host-steps/ibn7-severity-trap-label.sh",
         "scripts/host-steps/venv-1-build.sh",
         "systemctl")
_command(_labour, "C1463", "the generator is not run by the commit that changes its input",
         "nmas-telemetry-rules", "nmas-heartbeat-rules")
_command(_labour, "C1517", "Mercury corrects only the NetBox objects it made, so a person finds "
                           "the others",
         "nmas-netbox-untagged")
_command(_own, "a tool of Mercury's development: named where a bound, a diagram or a record "
               "cites it, and nobody operating a network is told to run it",
         "nmas-alert-backfill", "nmas-assistant-cases", "nmas-ci-dispatch", "nmas-coverage",
         "nmas-fixit-cases", "nmas-gate", "nmas-harness", "nmas-heal-cases",
         "nmas-intent-cases", "nmas-netbox-backup", "nmas-netbox-restore-test", "nmas-nl-cases",
         "nmas-post-deploy-check", "nmas-pregate", "nmas-sdn-b4-eval", "nmas-sdn-cases",
         "nmas-sdn-false-positives", "nmas-test", "nmas-workers")


def summary() -> dict:
    """How many actions are declared as each kind, and each register row's labour."""
    out = {k: 0 for k in KINDS}
    labour: dict = {}
    for table in (ACTIONS, COMMANDS):
        for name, a in table.items():
            out[a.kind] += 1
            if a.finding:
                labour.setdefault(a.finding, []).append(name)
    return {"counts": out, "labour": {k: sorted(v) for k, v in sorted(labour.items())}}
