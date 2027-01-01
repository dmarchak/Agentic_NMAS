"""settings_schema.py

Schema, defaults, and forward-migration for ``data/user_settings.json``.

Every setting added by the NSoT integrations work is declared here with a
default that reproduces the behaviour the app had before the setting existed.
A user who never opens the Integrations panel sees no change.

Validation uses ``jsonschema`` rather than ``pydantic``: settings are plain
dicts round-tripped through ``config.load_user_settings`` /
``config.save_user_settings``, so a declarative schema layers onto the existing
code without rewriting every settings access as a typed model.

Secret-bearing keys are declared in :mod:`modules.secrets_store` and stored
encrypted; the defaults here are always "" (unset).
"""

import json
import logging
import os
import re
import threading

from modules.config import load_user_settings, save_user_settings, settings_lock

log = logging.getLogger(__name__)

# Bumped whenever a migration step is added below.
SCHEMA_VERSION = 1

#: **What each version bump seeds into the file, declared positively.**
#:
#: The default is *nothing*. A bump seeds the keys named here and no others,
#: so a key added to :data:`DEFAULTS` between releases is read through the
#: default and **left absent from the file** until some version deliberately
#: claims it.
#:
#: This is a whitelist rather than "everything except a list of protected
#: keys", for the reason `KNOWN_UNREACHABLE` has to stay empty: a denylist
#: protects the keys somebody thought of, and the next security-relevant
#: setting is unprotected until someone remembers it exists.
#:
#: What it prevents, measured: the previous version seeded every absent key
#: whenever ``current < SCHEMA_VERSION``, so a bump to v2 would have written
#: **98 keys on a v1 install, including all eight identity gates** --
#: silently converting every "defaulted" into "set explicitly" across every
#: install, in a release that would look like an unrelated chore. The origin
#: distinction `/identity/posture` exists to show would have been gone in one
#: step.
#:
#: **Absence is information.** ``origin: default`` says nobody has considered
#: this setting; writing the value destroys that and cannot be undone. A
#: default is also a live link to the project's judgement -- an explicit value
#: wins for ever, so a seeded install silently stops receiving a considered
#: change to a default. Recording a decision is
#: :func:`ratify`, which has an actor.
#:
#: **A key removed from DEFAULTS is not removed from any file.**
#: `additionalProperties` is True and `migrate()` never deletes, so a value
#: written by an older build stays readable and stays put — constraint 1. What
#: removal means is that nothing reads it any more, which is a statement about
#: the code and not about the install. `oxidized_reload_command` went that way
#: in 3.2e: declared twice, read nowhere, for as long as it existed.
#:
#: v1 is the original migration and seeded everything that existed at the
#: time; it is recorded as ``"*"`` rather than rewritten, because changing
#: what a released migration did is a lie about history. Every version after
#: it must name its keys.
SEEDS_BY_VERSION: dict = {
    1: "*",
}


def _seeds_for(version: int):
    """Keys version *version* seeds. ``"*"`` means every key in DEFAULTS."""
    declared = SEEDS_BY_VERSION.get(version, ())
    return tuple(DEFAULTS) if declared == "*" else tuple(declared)

_IS_WINDOWS = os.name == "nt"


def _default_tftp_root() -> str:
    """OS-appropriate TFTP root.

    The historical default was the Windows path ``C:/TFTP-Root``, which on Linux
    caused config.py to create a literal directory named ``C:`` in the repo root.
    """
    return "C:/TFTP-Root" if _IS_WINDOWS else "/srv/tftp"


# ---------------------------------------------------------------------------
# Defaults — each reproduces pre-existing behaviour
# ---------------------------------------------------------------------------

DEFAULTS: dict = {
    "settings_schema_version": SCHEMA_VERSION,

    # ── Server / portability ────────────────────────────────────────────────
    "flask_host":        "0.0.0.0",
    "flask_port":        5000,
    # RETIRING (C815, 2026-10-15; settings_scope): read by nothing; the environment decides
    # (NMAS_AUTO_OPEN_BROWSER, NMAS_HEADLESS). Declared one release so a rollback finds it.
    "auto_open_browser": True,

    # ── File transfer ───────────────────────────────────────────────────────
    # RETIRING (settings_scope; restore point pre-remove/tftp-root): nothing reads it since the
    # file routes left (D16); declared one release so a rollback finds it.
    "tftp_root":      _default_tftp_root(),

    # ── Keys the Settings form has always written, now declared ────────────
    # RETIRING since the AI family's removal (D15, 2026-10-14): read by nothing, declared for
    # one release so a rollback finds them (modules/settings_scope.py).
    # `/settings` wrote these straight through `save_user_settings()`, so they
    # lived in the same file as everything else while the schema -- which is
    # where types, validation and encryption-at-rest are declared -- had never
    # heard of them. A settings system that does not know about a setting
    # cannot validate it, cannot migrate it, and cannot report it.
    #
    # Declaring them changes nothing on any install: they are absent from
    # `SEEDS_BY_VERSION`, so no file gains a key, and an existing value still
    # wins. What changes is that they are now describable.
    #
    # Every default here reproduces the value the code fell back to before --
    # `_WF_DEFAULTS` in app.py and the `.get(key, True)` reads around it --
    # per the standing rule that a new default reproduces the behaviour that
    # predates the setting.
    "ai_enabled":               True,
    # The one deliberate exception (C497, 2026-10-07): the background agent is OFF until Stage
    # 8 (MERCURY_CHARTER: the agent proposes, never confirms), as ARCHITECTURE.md and CLAUDE.md
    # always said, where it once defaulted on for a fresh install. An install that set it keeps
    # its value; the host's is already False.
    "background_agent_enabled": False,
    # Phase 8's gateway (modules/ai/gateway.py; PHASE8_PLAN 13.1, 15.8, 15.12). The key is a
    # secret, typed by a person, empty until then. Hosted AI is OFF until an admin allows it
    # with a recorded reason (`{"by", "at", "reason"}`, the settings_not_applicable pattern):
    # no measurement can decide that, it is a person's decision about data leaving the host.
    # The caps: a call's worst case, and a day's spend (PHASE8_PLAN 7 caps a month at $50;
    # a day's $1.50 stays under it), each a person's to change, with no program ceiling
    # (the operator, 2026-10-27); null is "no cap", chosen explicitly.
    "anthropic_api_key":        "",
    # The key a person's label in an AI request is an HMAC under (C3426, display_names.label):
    # generated at install, when Mercury starts (display_names.install_label_key, C3458),
    # sealed (secrets_store.SECRET_KEYS), never sent or shown. Empty until then, which is no
    # label key yet, never a key of "": a request naming a person is then refused.
    "person_label_key":         "",
    "ai_hosted":                {},
    # Retiring (2026-10-25): each task's per-call cap is derived from its pin
    # (modules/ai/profiles.py); declared one more release, read by nothing (expand, contract).
    "ai_cap_usd_per_call":      0.05,
    "ai_cap_usd_per_day":       1.50,
    # The day the day cap counts begins at midnight here: UTC (the gateway's day until it was
    # stated, 2026-10-26), or a time zone's name; modules/ai/calls.py owns the day.
    "ai_cap_day_boundary":      "UTC",
    # Background AI features, per network, OFF by default (PHASE8_PLAN 18.3 rules 2 to 4;
    # modules/ai/background.py): `{network: {feature: {"on", "by", "at", "estimate",
    # "day_cap_usd", "month_cap_usd", ...}}}`, keyed by network inside one installation value
    # so no network inherits another's switch. Empty reproduces every release before it: no
    # background AI call runs. Turning one on is an admin's decision after its estimate, which
    # no measurement can make; its caps are theirs too (Mercury never raises a cap).
    "ai_background":            {},
    # AI troubleshooting on an incident's page (the operator's order of 2026-11-12, overnight
    # item 6: "Settings › Background processes, AI mode Manual by default";
    # `modules/fixit/policy.py`). The mode: ``manual``, the default, in which an AI troubleshoot
    # runs only on a verified person's press (as a job; the model is never called on its own),
    # or ``off``, in which none is offered and Mercury's own proposer still is. No automatic
    # mode is declared: a model called on its own is a background AI feature, which only
    # Settings › AI turns on, per network, after its estimate (CLAUDE.md, "AI cost safety";
    # `background.FEATURES`). Manual reproduces every release before it: nothing calls the
    # model for an incident without a person. The per-incident cap is the operator's figure
    # ($1.00): what the incident's AI calls cost so far plus what the next attempt's least
    # call costs (no worst case, the operator, 2026-11-16), against it; a positive amount, never "no cap". An admin's to change; Mercury never raises
    # it. Neither is drawn yet (the incident page's AI troubleshooting section draws them).
    "ai_troubleshoot_mode":     "manual",
    "ai_cap_usd_per_incident":  1.00,
    # "Let the read-only account ping and traceroute" (the operator, 2026-11-13;
    # `router_reads.PING_CHOICE`). OFF by default, which is today's behaviour on a device (no
    # `privilege exec` line for ping or traceroute is written): the lines that open their
    # options to the read-only account's level take ping and traceroute away from every
    # account below that level, so it is a person's decision about their devices' other
    # accounts, and no measurement can make it. While it is off the AI's ping is the plain
    # form and its sourced ping and its traceroute are refused by name. Not drawn on a
    # Settings card yet (a new control needs its board): set in the settings file.
    "ai_read_account_ping_traceroute": False,
    # "AI device reads sign in as" (the operator's change of approach, 2026-11-14, C3661;
    # `reads.AI_READS_AS_KEY`): ``mercury``, the default, signs the AI's device reads in as
    # Show commands does (the inventory's login); ``read_only`` (hardened) as the device's
    # read-only account, saved only while every device holds it and its probe passed
    # (`read_account.reads_as_refusal`). A person's decision about the AI's privilege on the
    # devices, which no measurement makes. Settings › Installation › AI, the AI
    # troubleshooting card.
    "ai_device_reads_as":       "mercury",
    # "Assistant" on or off (the operator, 2026-11-16: "hide it via a setting (Settings > AI,
    # "Assistant" on/off, default off for now)"; `installation_settings.ASSISTANT_KEY`). OFF by
    # default by the operator's explicit order, which does NOT reproduce the release before
    # (that one drew the toolbar's Assistant on every page): while off, no page draws the
    # Assistant button or its panel, and the assistant's routes refuse, naming this setting.
    # Settings › Installation › AI, the Assistant card.
    "ai_assistant_on":          False,
    # The AI features a person presses, each on or off for the installation (PHASE8_PLAN 18.3
    # rule 3; `modules/ai/pressed.py`; C1953). On by default, as before they existed: each waits
    # for a person's press already. Off is an admin's decision about spend and about what may
    # leave the host, which no measurement makes. Settings › Installation › AI.
    "ai_press_ask_in_words":     True,
    "ai_press_explain":          True,
    "ai_press_intent_words":     True,
    "ai_press_change_record":    True,
    "ai_press_sdn_classify":     True,
    "ai_press_sdn_analyse":      True,
    "ai_press_sdn_policy":       True,
    "wf_read_first":            True,
    "wf_auto_backup":           True,
    "wf_run_jenkins":           True,
    "wf_save_golden":           True,
    "wf_update_vars":           True,
    "wf_require_approval":      False,
    "tftp_server_ip": "",

    # ── NetBox ──────────────────────────────────────────────────────────────
    "netbox_url":         "",
    "netbox_token":       "",      # encrypted at rest
    "netbox_auth_scheme": "Bearer",
    "netbox_verify_tls":  True,
    # Fail-closed write gate. Off means no NetBox write can be issued at all.
    "netbox_allow_writes": False,
    # Whether deleting a device list also removes its objects from NetBox.
    # Historically this cascade ran silently and unconditionally.
    "netbox_remove_on_list_delete": False,

    # ── Prometheus / Thanos ─────────────────────────────────────────────────
    "prometheus_url":          "",
    "prometheus_auth_mode":    "none",   # none | basic | bearer
    "prometheus_username":     "",
    "prometheus_password":     "",
    "prometheus_bearer_token": "",
    "prometheus_verify_tls":   True,
    # Where the NMAS writes the generated SNMP targets (C232). Empty: the app
    # writes nothing (the behaviour before the setting); the install names it.
    "prometheus_targets_dir":  "",

    # ── Grafana ─────────────────────────────────────────────────────────────
    "grafana_url":            "",
    "grafana_token":          "",
    #: The token's expiry, DECLARED by the person who entered it (P.21, signed off 2026-10-03:
    #: Grafana does not let a Viewer token read its own expiry). YYYY-MM-DD, or "never"; on
    #: Settings > Integrations, a recorded exception to the no-new-v1 rule. A wrong or missing
    #: date is caught by refusal detection.
    "grafana_token_expires":  "",
    "grafana_embed_mode":     "link",    # link | iframe
    # `grafana_device_dashboard_url` was removed (C705, 2026-10-16): read by nothing since the
    # monitoring stack panel left at 7.8; the device page draws its dashboard by UID below. A
    # value an older build stored stays in the file, read by nothing (SEEDS_BY_VERSION: a key
    # removed from DEFAULTS is not removed from any file), and a write naming it is refused.
    "grafana_verify_tls":     True,
    #: The device page's dashboard (NSOT_GUI_BRIEF 14.2, the operator,
    #: 2026-09-30), by UID, never by title: a dashboard with a template
    #: variable naming one device. Empty means none is set, and the device
    #: page says so rather than guessing. Per network after P.8.
    "grafana_device_dashboard_uid": "",
    #: The Monitoring page's FLEET dashboard (NSOT_GUI_BRIEF 14.2; the operator,
    #: 2026-10-01: "Monitoring opens on the fleet Grafana dashboard"), by UID.
    #: Empty means none is set, and the page says so and offers every
    #: dashboard Grafana holds. Per network after P.8.
    "grafana_fleet_dashboard_uid": "",
    #: History past the live store's retention (C406; NSOT_STAGE7_PLAN 14.2): the Grafana
    #: datasource, by UID, whose PromQL endpoint keeps metrics longer than the dashboard's own
    #: (Thanos Query, Mimir, ...). Empty means none, and a panel range past the live store's
    #: retention is refused naming it, as before. Per network after P.8.
    "grafana_history_datasource_uid": "",
    #: How long the LIVE PromQL store (the dashboards' own datasource) keeps metrics, in days:
    #: a panel range longer than this reads the history datasource. 90 is the value measured
    #: on the host 2026-09-30 (panels.LIMITS before C406).
    "metrics_live_retention_days": 90,
    #: The template variable the app sets to the device.
    "grafana_device_variable": "device",
    #: What the variable's value is: the device's hostname, or its management
    #: address (a dashboard selecting on `instance` wants the address, C232).
    "grafana_device_variable_value": "hostname",   # hostname | address

    # ── Loki ────────────────────────────────────────────────────────────────
    "loki_url":              "",
    "loki_auth_mode":        "none",
    "loki_username":         "",
    "loki_password":         "",
    "loki_bearer_token":     "",
    "loki_verify_tls":       True,
    # `loki_selector_template` was removed (C967, 2026-12-25): read by nothing since logs are
    # found by hostname; removed as C705's key was (a stored value stays in the file, read by
    # nothing, and a write naming it is refused).
    #: How long this network's Loki keeps logs, in days: what the Logs view says its range can
    #: hold (C652; NSOT_STAGE7_PLAN 14.15). 90 is Loki's value before 14.15's host step; a store
    #: kept longer is said here. It describes the store, so it changes when the store does.
    "logs_retention_days": 90,

    # ── Oxidized ────────────────────────────────────────────────────────────
    # Read by nothing since Phase 3 retired Oxidized (P3-3): kept declared for one
    # release so a rollback finds them, then removed with a version bump.
    "oxidized_url":           "",
    "oxidized_username":      "",
    "oxidized_password":      "",
    "oxidized_node_identity": "hostname",   # hostname | ip
    "oxidized_verify_tls":    True,

    # ── Kea Control Agent ───────────────────────────────────────────────────
    "kea_url":        "",
    "kea_username":   "",
    "kea_password":   "",
    "kea_services":   ["dhcp4"],
    "kea_verify_tls": True,

    # ── Proxmox VE (read-only: watching the nightly VM images, B6) ──
    # All empty: an install that has not set these is reported by job_health
    # as "not configured", never as ok -- a job NMAS depends on and cannot
    # see is the failure it exists to catch.
    "proxmox_url":            "",
    "proxmox_node":           "",
    "proxmox_token_id":       "",
    "proxmox_token_secret":   "",
    #: The Proxmox token's expiry, DECLARED (C380, 2026-10-03: a PVEAuditor token cannot read
    #: its own record, and it is not widened). YYYY-MM-DD, or "never"; as Grafana's.
    "proxmox_token_expires":  "",
    "proxmox_backup_storage": "",
    "proxmox_backup_vmids":   "",     # text, "100,102", so the card can carry it
    "proxmox_verify_tls":     True,

    # ── External topology service ───────────────────────────────────────────
    # Read by nothing since 7.8 retired the service (2026-10-12): kept declared for one
    # release so a rollback finds them, then removed with a version bump (Oxidized's way).
    "topology_service_url":   "",
    "topology_service_type":  "json",    # json | svg | iframe
    "topology_service_token": "",
    "topology_service_verify_tls": True,

    # ── NSoT git repo ───────────────────────────────────────────────────────
    "nsot_git_repo_path":    "",         # blank = per-list data/lists/{slug}/config_repo
    "nsot_git_remote_url":   "",
    "nsot_git_branch":       "main",
    "nsot_git_author_name":  "NMAS",     # config_git.py's historical hardcoded values
    "nsot_git_author_email": "nmas@localhost",
    "nsot_git_auto_push":    False,
    "nsot_git_auth_mode":    "ssh_key",  # ssh_key | token
    "nsot_git_token":        "",

    # ── Identity: Cloudflare Access ─────────────────────────────────────────
    # The app has no auth layer of its own; identity comes from the tunnel in
    # front of it. The EMAIL HEADER IS NOT EVIDENCE — anything that can reach
    # the port can set it. What is verified is the signed assertion:
    # `Cf-Access-Jwt-Assertion`, RS256, against the team's certs endpoint, with
    # `aud` and `iss` checked. The email is then read from the verified claims.
    "cf_access_team_domain": "",         # <team>.cloudflareaccess.com
    "cf_access_aud":         "",         # Application Audience tag
    #: Raw socket peers allowed to present an identity. The SECOND, independent
    #: condition: a valid JWT replayed from elsewhere on the LAN still fails.
    #: It is also the layer that survives a firewall rule being edited later.
    "cf_access_trusted_peers": "",       # comma-separated; blank refuses each request that (C1012)
    #: needs a verified person: the identity is not configured (`identity.is_configured`).
    "cf_access_jwks_ttl":    3600,       # key-cache seconds; survives a short outage
    #: The Host names a request may name, comma-separated; blank (the default) checks none
    #: (modules/request_origin.py, the operator 2026-11-05: DNS rebinding on an install with
    #: no access proxy in front). Off by default: the prior behaviour.
    "allowed_host_names":    "",
    #: A write must show it came from Mercury's own pages (Sec-Fetch-Site, Origin or Referer),
    #: and one carrying none of them is refused (modules/request_origin.py). Off by default,
    #: the prior behaviour, until the callers that write without them are reported (C248).
    "require_same_origin_writes": False,
    #: The installation's one local account may sign in (modules/local_account.py; C2520's
    #: first step, the operator 2026-11-10). Off by default, the prior behaviour: identity is
    #: the access proxy's alone. On, it still signs nobody in unless Mercury listens on
    #: loopback only and an account is set (scripts/nmas-local-account).
    "local_account_enabled": False,
    #: What kind of installation this is (C2521; docs/LAB9_SDN_GAP.md 2.3): ``host``, the NMAS
    #: host's install, the default and every release before it; ``laptop_kit``, the final SDN
    #: lab's laptop kit, on which Needs attention marks the server-only checks "not applicable
    #: on a laptop kit" (`modules/installation_kind.py`). Written by the kit's `init`, never by
    #: a screen.
    "installation_kind": "host",
    #: ``{client-id: friendly name}`` for service tokens, so an audit row reads
    #: "nmas-automation" rather than 32 hex characters. A LABEL ONLY — never a
    #: grant. Identity still comes from the verified assertion; an unlabelled
    #: token authenticates exactly as well, it just reads worse.
    "cf_access_service_labels": {},
    #: C724: ``{profile name: policy}``, the scheduled credential rotation each credential
    #: profile's devices follow (`modules/nsot/scheduled_rotation.py`), set on Credentials ›
    #: Profiles by a verified person and recorded. Empty: no policy, nothing rotates on a
    #: schedule (the behaviour before it existed).
    "credential_rotation_policies": {},
    #: C1317 (the operator, 2026-10-18): the installation's no-change windows, daily spans in
    #: UTC, ``[{"start": "HH:MM", "end": "HH:MM", "reason": "..."}]``, in which no scheduled
    #: change starts (`modules/change_windows.py`). None by default: nothing is held. What an
    #: installation sets is its own; nothing in the product names one.
    "no_change_windows": [],
    #: C1496: the credentials this installation relies on and Mercury does not hold, each a name
    #: and the day it expires, never a value, as one line (`modules/other_credentials.py`).
    #: None by default: nothing is warned of, as every release before it.
    "other_credentials": "",
    #: C2512: whether Mercury asks GitHub whether a newer release was pushed and what its
    #: checks said (`reader_job.outside_off`). On, as every release before it.
    "ask_github": True,
    # Heal to intent's kill switch (board H, guard 1; IBN_DESIGN section 3's global kill
    # switch): self-healing stopped everywhere. Off, as every release before it (nothing
    # healed). Written only by `modules/heal/policy.py` (`stop`, one press, no confirm;
    # `resume`, previewed and confirmed by hash as a verified person), each recorded with who,
    # when and why in the installation's settings record. An unreadable value is stopped.
    "heal_stopped": False,
    #: All three default ON. Reveal exposes a secret; approve and confirm are
    #: the two actions that put configuration **on a device**. An audit entry
    #: for any of them is worthless without a name attached to it, and the two
    #: device-pushing actions are the ones whose consequences are physical.
    #:
    #: There is deliberately **no localhost exemption**. An exemption for
    #: "requests from the box itself" is an exemption for anything that has
    #: reached the box, which is precisely the situation where the audit trail
    #: matters most. Automation authenticates the same way everyone does — a
    #: Cloudflare Access **service token** through the tunnel, verified as a
    #: normal assertion and recorded as the service.
    "require_identity_for_reveal":  True,
    "require_identity_for_approve": True,
    "require_identity_for_confirm": True,
    # Publishing a network's history — including its credentials — to a
    # remote. Its own kind so the audit says "published", and so a service
    # grant written for one operation cannot reach this one.
    "require_identity_for_publish_remote": True,
    # P.3 (2026-09-26): the gate table's two new kinds. `configure` is the
    # tool's own settings, gates, inventory and records; `break_glass` is the
    # terminal. Not seeded (SEEDS_BY_VERSION is a whitelist), so they read
    # through these defaults until somebody ratifies them.
    "require_identity_for_configure": True,
    "require_identity_for_break_glass": True,
    #: A verified SERVICE is still not a person. Approve and confirm are the
    #: points where a human is supposed to have looked at an exact command list
    #: before it reaches a device; the confirm hash is only worth something
    #: because somebody read what it covers.
    #:
    #: Reveal is included because the service credential lives in a file on a
    #: workstation, and if it leaks, reveal is the largest blast radius it has.
    #: Nothing planned needs it: Part 2's rotation runs in-process and never
    #: calls the HTTP reveal route. Services authenticate, plan and queue;
    #: anything that exposes a secret or changes a device has a person behind
    #: it.
    "require_person_for_reveal":  True,
    "require_person_for_approve": True,
    "require_person_for_confirm": True,
    "require_person_for_publish_remote": True,
    "require_person_for_configure": True,
    "require_person_for_break_glass": True,
    #: The narrow exception: operation kinds a *service* may approve/confirm
    #: despite the two settings above. **Starts empty**, so the exception grants
    #: nothing until somebody names something. Part 2 adds
    #: `credential_rotation` by name — one kind, chosen deliberately, rather
    #: than a flag that opens all of them at once.
    "service_allowed_operations": [],
    #: C3597 (the operator, 2026-11-14): the identities that act as the agent (a person's
    #: verified identity or a service token's id), and the one network the agent changes
    #: (`modules/agent_role.py`). Empty, nobody is the agent: the behaviour before the role.
    #: Set in the settings file, as every gate setting is; no measurement can say who the
    #: agent is, so it is declared.
    "agent_identities": [],
    "agent_network": "",
    #: Who holds each approval right beyond running a plan (the operator, 2026-11-15, Gate
    #: 1b): ``{"self_healing": [actors], "admin": [actors]}``. A right with no list set (the
    #: default) is every verified person's, the behaviour before rights existed
    #: (NSOT_AUTHORIZATION's any_person); once its list names anyone, only they hold it. The
    #: AI holds none, whatever is listed (`identity.right_refusal`).
    "access_rights": {},

    #: VRFs whose addresses and prefixes the NetBox import does NOT model: a
    #: management VRF whose addresses repeat on every device (an emulator's,
    #: where every node answers on the same internal address, so NetBox's
    #: global uniqueness refuses all but one, measured 2026-09-24) describes
    #: the platform, not the network. The VRF object is still modelled; the
    #: addresses inside it are not.
    #:
    #: EMPTY by default (C663, 2026-10-11: the product names no lab): a
    #: network that has such a VRF names it here. Until C663 this defaulted
    #: to one lab's VRF name; the host's value was written explicitly before
    #: the default changed, so nothing there moved.
    "netbox_excluded_vrfs": [],

    # ── The syslog block every onboarded device is given (NSOT_PLAN P.1) ────
    #: Where device syslog goes. EMPTY by default and a refusal while empty:
    #: onboarding gives every device the block, and a block with no host is
    #: silence nobody receives. The third deliberate exception to "a new
    #: default reproduces prior behaviour" -- prior onboarding gave no
    #: logging at all, which is the coverage gap r6 was found in.
    #: Guard-gating settings DECLARED not applicable on this host, with who,
    #: when and why (register C31). An empty guard setting and "there is
    #: nothing here to set" used to report identically, as `unset_guard`.
    #: Written only by `declare_not_applicable()` (`nmas-setting-not-applicable`).
    "settings_not_applicable": {},
    #: P.6 D1: the reservation fragment the tool owns, included into one Kea
    #: subnet by `<?include?>`. EMPTY BY DEFAULT and ZTP refuses while it is:
    #: a reservation written anywhere else lives in Kea's memory until the
    #: next restart (register C49, demonstrated by M5).
    "kea_ztp_fragment": "",
    #: The kea-dhcp4 config that includes the fragment. The writer tests a
    #: candidate against a copy of it before the fragment is replaced.
    "kea_dhcp4_config": "/etc/kea/kea-dhcp4.conf",
    #: C529 step 2: the kea-dhcp6 config whose subnets take their reservations from Mercury's
    #: files; DHCP's IPv6 reservation writer tests a candidate against a copy of it. A setting,
    #: because Kea's `config-get` does not name the file it was started with (measured
    #: 2026-10-11: its arguments are the configuration and its hash); the default is Kea's own.
    "kea_dhcp6_config": "/etc/kea/kea-dhcp6.conf",
    "syslog_host": "",
    "syslog_trap_level": "notifications",
    #: Puts the hostname in every line; the Grafana heartbeat rules key on it.
    #: A Loopback0-sourced line otherwise carries only an address, and mapping
    #: an address back to a NetBox name is a lookup that can go stale -- the
    #: hostname in the line is the device asserting its own identity.
    "syslog_origin_id": "hostname",
    "syslog_source_interface": "Loopback0",
    #: The EEM watchdog interval. Alerting fires after two missed.
    "syslog_heartbeat_seconds": 300,
    # ── The monitoring profile's connectors (NSOT_PLAN P.9, decision 4) ──────
    #: The profile is DERIVED from these, never from what the fleet happens to
    #: agree on (the operator, 2026-09-30). Each empty value leaves its section
    #: to the fleet cross-check, said so in the preview. Empty by default: the
    #: proposal did not read them before, so nothing it proposed changes.
    #: The NTP servers every device uses.
    "ntp_servers": [],
    #: The Telegraf model-driven telemetry listener, "<address>:<port>".
    "telemetry_receiver": "",
    #: Where devices send SNMP traps (the NMAS's trap receiver address).
    "snmp_trap_host": "",
    #: snmp_exporter's config file and the auth module Prometheus polls with:
    #: the community the profile carries is read from it, in memory, never shown.
    "snmp_exporter_config": "",
    "snmp_exporter_auth": "public_v2",

    # ── Config persistence (Oxidized's, retired in Phase 3) ──────────────────
    # The pipeline lives outside this repo; see docs/ARCHITECTURE.md. These are
    # settings rather than constants because they are deployment facts, and
    # because modules/nsot/ may not contain IP literals — a rule that caught
    # them here.
    "oxidized_rest_url":    "",          # e.g. http://127.0.0.1:8888
    "oxidized_router_db":   "/opt/oxidized/router.db",
    # DEPRECATED, and deliberately empty. An earlier version defaulted this
    # to `docker restart oxidized`, on the mistaken conclusion that GET
    # /reload could not refresh a credential. Measured afterwards: it can.
    # The key is kept because settings keys are never deleted, and it is no
    # longer consulted — a container restart from the app would mean the web
    # process exercising docker-group access, which is root-equivalent.
    # A credential consumer this tool cannot update: it holds a literal.
    # Configured so the confirm screen can say whether THIS device is the one
    # it will stop being able to reach, instead of warning generically.
    "yang_push_script":     "",

    # ── S3-compatible archive ───────────────────────────────────────────────
    "s3_endpoint":   "",
    "s3_bucket":     "",
    "s3_access_key": "",
    "s3_secret_key": "",
    "s3_region":     "",
    "s3_prefix":     "",
    "s3_verify_tls": True,

    # ── Notifications' email relay (board H, H7; docs/HEAL_TO_INTENT.md section 10) ──
    # The installation's one relay. Host empty: no email is sent, today's behaviour. TLS is
    # required (STARTTLS or implicit); plain only to a relay on this host's loopback. The
    # password is the credential store's (`credentials.set_notify_secret("relay", …)`), never a
    # setting. No measurement can find a relay, its sender address or the address people
    # reach Mercury by (the access proxy's, not the host's), so each is said here.
    "notify_smtp_host":     "",
    "notify_smtp_port":     587,
    "notify_smtp_tls":      "starttls",
    "notify_smtp_username": "",
    "notify_smtp_from":     "",
    # The address a message's link starts with (https://mercury.example); empty: the link is
    # the page's path alone, and the message says so.
    "notify_link_base":     "",

    # ── Mercury's records database (Phase 4, P4-1, P4-2: the installation's) ──
    # Host empty: every store stays on files, today's behaviour. The name, role and port are
    # the ones host step 6a makes (PG-1: 5433 on loopback); the address and the password are
    # settings because no measurement can find them.
    "records_db_host":     "",
    "records_db_port":     5433,
    "records_db_name":     "mercury",
    "records_db_user":     "mercury",
    "records_db_password": "",
    # Where each store keeps its records (P4-2, store by store): "file" until a person moves
    # it on the Records database card, which copies, switches and checks (records_migrate).
    "records_store_receipts": "file",
    "records_store_acknowledgements": "file",
    "records_store_restarts": "file",
    "records_store_restart_windows": "file",
    "records_store_restart_window_ends": "file",
    "records_store_rotations": "file",
    "records_store_breakglass_exports": "file",
    "records_store_breakglass_intact": "file",
    "records_store_breakglass_checks": "file",
    "records_store_breakglass_drills": "file",
    "records_store_reveals": "file",
    "records_store_host_steps_done": "file",
    "records_store_heartbeat_rules": "file",
    "records_store_netbox_removals": "file",
    "records_store_network_settings_record": "file",
    "records_store_onboarding_runs": "file",
    "records_store_inventory_edits": "file",
    "records_store_approval_queue": "file",
    "records_store_rollback_blocks": "file",
    "records_store_retry_log": "file",
    "records_store_netbox_created": "file",
    "records_store_netbox_modified": "file",
    "records_store_netbox_adopted": "file",
    "records_store_interrupted_holds": "file",
    "records_store_reader_values": "file",
    "records_store_ai_calls": "file",
    "records_store_evidence_packs": "file",
    "records_store_alert_history": "file",
    "records_store_flow_intent": "file",
    "records_store_explain_answers": "file",
    "records_store_alert_rule_changes": "file",
    "records_store_ai_feedback": "file",
    "records_store_heal_steps": "file",
    "records_store_endpoint_history": "file",

    # ── Platform map (NetBox platform slug → how NMAS treats the device) ────
    # This map is what makes multi-vendor support a configuration change rather
    # than a code change. Seeded for the two reference platforms; the operator
    # edits it in Settings.
    "platform_map": {
        "cisco-ios-xe": {
            "netmiko_device_type": "cisco_xe",
            "template_dir":        "cisco-ios-xe",
            "deploy_transport":    "ssh",
            "supports_netconf":    True,
            "prometheus_cpu_query": "",
        },
        "cisco-ios": {
            "netmiko_device_type": "cisco_ios",
            "template_dir":        "cisco-ios",
            "deploy_transport":    "ssh",
            "supports_netconf":    False,
            "prometheus_cpu_query": "",
        },
    },
    # Fallback netmiko type for a platform absent from the map. Empty means
    # "skip the device with a warning"; setting it trades a skip for a guess.
    "platform_default_netmiko_type": "",

    # ── Roles: NetBox's (C665, 2026-10-11) ──────────────────────────────────
    # A device's kind (router, switch, firewall) is its NetBox Device Role's
    # `mercury_kind` custom field (`inventory.role_kind`). The role map that
    # stood here is gone; a host that stored one keeps it in its file, read by
    # nothing but `scripts/nmas-netbox-role-kind`'s migration.

    # ── Deploy verification ─────────────────────────────────────────────────
    # Per-check settle windows, in seconds. Verifying immediately after a
    # change produces spurious failures: RIP updates every 30s, so its window
    # spans more than two update cycles. OSPF settles in seconds.
    "verify_settle_windows": {
        "ospf":       {"initial_wait": 5,  "timeout": 45, "interval": 5},
        "rip":        {"initial_wait": 15, "timeout": 90, "interval": 15},
        "bgp":        {"initial_wait": 10, "timeout": 60, "interval": 10},
        "interfaces": {"initial_wait": 2,  "timeout": 20, "interval": 4},
    },

    # ── Deploy concurrency and safety ───────────────────────────────────────
    # Sequential by default. vIOS-L2 has limited vty lines, and Oxidized, the
    # drift checker, the ping worker and a nine-device batch can all want the
    # same device at once.
    "deploy_max_workers": 1,
    # No batch reads it since a restore joined the rollout engine (C3600, 2026-12-19): every
    # batch stops at its first failed device. Kept declared for one release so a rollback
    # finds it, then removed with a version bump (Oxidized's way).
    "deploy_verify_failure_limit": 2,

    # ── NSoT repo tag retention ─────────────────────────────────────────────
    # baseline/* tags are always kept — they are the network-wide restore points.
    # Per-device golden/<device>/* tags are pruned beyond the last N.
    # 0 = keep all. Commits retain full history regardless of tag pruning.
    "nsot_device_tag_retention": 50,
    # Seconds to wait for a full `show running-config` when reading a device
    # back after a failed deploy. Generous on purpose: this read happens
    # moments after `write memory`, and on an emulated device NVRAM writes
    # leave it slow for tens of seconds. Measured on an emulated vIOS-L2 —
    # 5.5s idle, >16s immediately after a save. A number that happens to work
    # on one lab is the kind of assumption this project keeps out of the code,
    # so it is a setting with a wide default rather than a constant.
    "nsot_config_read_timeout": 120,
    # The reads engine (modules/nsot/reads.py, C547/C548), each default its measurement:
    # an answer kept up to 32 KiB (about 3x the largest measured, a 9,972-byte running
    # config); six devices read at once (the drift check's measured load: nine full configs
    # in 47-55 s, s3 included); answers kept 30 days, then moved to the S3/MinIO archive (R2).
    "reads_answer_cap_kib": 32,
    "reads_max_workers": 6,
    "reads_retention_days": 30,
    # The alert history (modules/alert_history.py; the operator, 2026-10-26): transitions kept
    # 90 days, as Loki keeps logs by default, then moved to the network's S3/MinIO archive.
    "alert_history_retention_days": 90,
    # The topology class (PHASE8_PLAN 15.11, the operator's egress ruling of 2026-10-25): a
    # network's model slice (devices, links, subnets, adjacencies; no configuration line, no
    # secret) may go with a hosted AI call about it. ON by default, as ruled; an admin turns
    # it off per network (modules/ai/egress_classes.py). No measurement can decide it: it is
    # a person's decision about what leaves the host.
    "ai_topology_class": True,
    # C1953 part 3 (PHASE8_PLAN 18.3 rule 10d, boards AI1 to AI3 decision 6): whether only
    # the admin right's holders see what this network's AI costs (modules/ai/amounts.py).
    # Off, everyone who can make AI calls sees them, as ruled and as before it; no
    # measurement can decide it: it is a person's decision about who reads the spend.
    "ai_amounts_admins_only": False,
    # The device state class (the operator, N20; board H, H28): the answers to the AI read
    # set's show commands may go with a hosted AI call about the network. OFF by default on
    # every network, each network's own; an admin turns it on with a reason, and who, how
    # verified, when and why is kept beside it (empty: nobody, so it is not in force). No
    # measurement can decide it: it is a person's decision about what leaves the host.
    "ai_device_state_class": False,
    "ai_device_state_on": {},
    # The configuration class (C4431): off on every network until an admin turns it on with a
    # reason, as device state is.
    "ai_configuration_class": False,
    "ai_configuration_on": {},
    # The endpoint layer (C1772; the operator's rulings of 2026-10-26), per network:
    # - how often each device's MAC table, ARP and IPv6 neighbours are read: 15 minutes, the
    #   reader's first schedule (three show commands a device, every device); the network's
    #   own, since Mercury cannot know which devices a read loads or when (no backup-window
    #   awareness, as ruled);
    # - when an endpoint's kept last location is said to be stale: 24 hours, a working day
    #   and its night, past which "last seen there" is a history, not a location. Its last
    #   location and last-seen are kept either way (C1779's ruling). No measurement can say
    #   how old a location may be and still be trusted on a given network.
    # - how many days a change of where an endpoint is attached is kept before it moves to the
    #   network's S3/MinIO archive (C1793; the operator, 2026-10-26: a per-network setting):
    #   90, as the alert history and Loki's logs.
    "endpoint_read_interval_minutes": 15,
    "endpoint_stale_after_hours": 24,
    "endpoint_history_retention_days": 90,
    # C1809 (the operator's (a), 2026-10-26: "the interval a per-network setting, as
    # endpoint_read_interval_minutes is"): how often the drift check reads this network's
    # devices, in minutes. 0 takes the installation's schedule (Installation Diagnostics), so
    # a network nobody set runs as before; Mercury cannot know which devices a read loads or
    # when, so the network's operator sets it.
    "drift_check_interval_minutes": 0,
    # SDN controller connections (PHASE8_PLAN 17.1 S2), per network and never inherited
    # (C1841): none by default, so a network with none set reads no controller, as before the
    # setting existed. Written only by `modules/sdn/connections.py`, from its Settings card
    # (board SdnSettings). The schema refuses a field it does not name, so no credential can be stored
    # here: they are the credential store's, encrypted (`credentials.set_controller_credential`).
    "sdn_controllers": [],
    # A network's stage (C2009; PHASE8_PLAN 17.7's guard): lab, pilot or production, empty
    # meaning not marked; each network's own, never inherited from Default (`OWN_ONLY`).
    # Until the AUTO production-readiness gate is complete, SDN responses' AUTO is turned on
    # only on a network marked lab (`modules/sdn/modes.py`). **This default deliberately does
    # NOT reproduce prior behaviour** (AUTO could be turned on for any network): not marked is
    # read as not lab, so AUTO stays off until a person marks the network lab, which is the
    # guard's purpose. No measurement can say whether a network is a lab: it is a person's
    # declaration. Written only by `modes.set_stage`, from the network's SDN controllers card.
    "network_stage": "",
    # A network's code repository (the SDN platform design revision 7, 11c.2; the operator's
    # decision 8 of 2026-11-08): where its jobs and apps live, apart from its configuration
    # repository, a local path or an https:// URL, and the branch to fetch (empty: its default
    # branch). Empty by default: a network with none set has no code, as before the setting
    # existed. Each network's own, never inherited from Default (`OWN_ONLY`). No measurement
    # can answer it: where a network's code lives is a decision about the network, and nothing
    # in the network can be read to find it. Written only by `modules/coderepo.py`
    # (`set_location`), from the network's Code repository card.
    "code_repository": "",
    "code_repository_branch": "",
    # Who may publish one of the network's versions (C2854): "another_person", the default and
    # the behaviour before, or "self_recorded", its author too, recorded as self-review. A
    # network says it, since Mercury resolves no roles to count its reviewers (9.I). Written
    # only by `modules/coderepo.py` (`set_review`), from the Code repository card.
    "code_review": "another_person",
    # SDN detection thresholds (PHASE8_PLAN 17.1 S6, `modules/sdn/detect.py`), per network, the
    # slice's defaults as S6 was asked for (2026-10-26): a scan is 20 distinct destination ports
    # from one source in 60 s (where flows are L4); a flood, a port receiving 5x its baseline
    # for 30 s. The fallback where flows cannot show ports (L2, L3) is a port receiving 100
    # packets a second or more, marked lower confidence: NOT measured, a placeholder until the
    # operator's first run of the slice measures a scan and normal traffic (C1837).
    # No measurement can replace the scan and flood thresholds: what counts as an attack on a
    # network is its operator's decision.
    "sdn_scan_ports": 20,
    "sdn_scan_window_seconds": 60,
    "sdn_scan_fallback_pps": 100,
    "sdn_flood_factor": 5,
    "sdn_flood_window_seconds": 30,
    # A flood is a high packet rate of small packets (C2313, the operator's decision of
    # 2026-11-03): a held candidate whose packets average more than this many bytes is one
    # large-packet stream, watched, unless several sources send to one host. The operator's
    # line, between the measured floods (42 B) and the benign streams (1,512 B).
    "sdn_flood_max_mean_bytes": 200,
    # SDN responses (PHASE8_PLAN 17.1 S8, `modules/sdn/flow_ops.py`), per network: every flow a
    # response installs carries a hard timeout, 600 s unless the person sets another in the
    # preview, at most 3600 s, so a mistaken response expires by itself (the board's figures,
    # SdnResponse and SdnResponses, signed off 2026-10-27). Not measured: how long a response
    # should hold is the operator's decision about the network, which no measurement makes.
    "sdn_response_hard_timeout_seconds": 600,
    "sdn_response_max_seconds": 3600,
    # SDN escalation (C1999, the operator's order of 2026-10-28), per network: an SDN incident
    # left awaiting a person this many minutes is escalated on Needs attention (its row raised
    # to danger whatever its classification, saying how long it has gone unanswered;
    # `attention.sdn_responses_source`). 15 minutes, the operator's figure. Neither a
    # measurement nor an inherited default can answer it: how long a threat on a network may
    # wait for a person is the operator's decision about that network's risk and staffing (a
    # lab may wait an hour, a production fabric not five minutes), and no reading of the
    # network says it. Every release before it drew no escalation; this default changes that
    # deliberately, since an incident nobody answers was the gap C1999 names.
    "sdn_escalate_after_minutes": 15,
    # The SDN response policy (the Lab 8 walk's objective 3.1, the operator's order of
    # 2026-10-27; `modules/sdn/closed_loop.py`, `policy`), per network: for each detection rule,
    # the catalogue actions a response to it may take, the FIRST the rule's default. A
    # classification proposing another is refused and the default awaits a person; a person's
    # preview or confirm of another is refused. The default reproduces every release before it:
    # every catalogue action that answers the rule, a scan's default a drop, a flood's a
    # rate-limit, an unauthorised flow's its removal. Not measured: which responses a network
    # allows is its operator's decision. Written only from SDN › Responses' rules
    # (`closed_loop.save_policy`), which checks every action against the rule it answers.
    "sdn_response_policy": {"scan": ["drop_source", "rate_limit_source"],
                            "flood": ["rate_limit_source", "drop_source"],
                            "unauthorised_flow": ["remove_flow"]},
    # Heal to intent (board H, part H1; docs/HEAL_TO_INTENT.md sections 6, 7 and 18), per
    # network and each network's own, never inherited from Default (`settings_scope.OWN_ONLY`):
    # enabling healing on Default must not enable it on every network that inherits. Written
    # only by `modules/heal/policy.py` (a change previewed and confirmed by hash as a verified
    # person with a reason; the one-click Turn off), so no generic card draws them (`CARDLESS`).
    # **The defaults reproduce every release before them: healing off everywhere, never AUTO.**
    # The mode: off, dry run or AUTO; AUTO's expiry (UTC, at most 7 days away, N8; empty when
    # not AUTO); who confirmed the values in force (by, how verified, when, the reason, the
    # values' fingerprint and the expiry; empty: nobody, so nothing is in force).
    "heal_mode": "off",
    "heal_mode_until": "",
    "heal_policy_confirmed": {},
    # The tier (section 5, guard 13): no Tier 1 kind AUTO; every Tier 2 kind proposed.
    "heal_kinds_auto": [],
    "heal_kinds_propose": ["process_reset", "qos_policy", "secret_added_back"],
    # The hard stops (section 6), each the operator's figure; no measurement can say how much
    # change a network tolerates unattended. The grace period (N1: 900 s; 120 s on a network
    # marked lab) and the topology hold (N3: 4 hours, the risk register's figure; 60 minutes on
    # a network marked lab) hold their production values here; the lab values are
    # `heal.policy.LAB_DEFAULTS`, read where the network sets none and is marked lab. The rails
    # are PHASE8_PLAN section 7's (N6). A heal is one removal unit and one section at most
    # (guard 12; N13: a unit is one feature on one interface), a ceiling the schema holds.
    "heal_topology_hold_minutes": 240,
    "heal_max_devices_drifting": 3,
    "heal_person_working_changes": 3,
    "heal_person_working_minutes": 10,
    "heal_grace_seconds": 900,
    "heal_max_per_device_hour": 1,
    "heal_max_per_network_hour": 6,
    "heal_repeat_halts_hours": 24,
    "heal_max_removed_units": 1,
    "heal_max_units": 1,
    # The action guards (board H's amendment, 19.4; H19), the operator's figures, N18: a flap is
    # 3 UPDOWN transitions of one interface in 10 minutes (the stability window is the same 10
    # minutes), revisited from the lab's recorded flaps; a port is bounced at most once an hour
    # (13d, the lecture's "once"; the schema's ceiling), a second need within the repeat window
    # being the dampening proposal. The flap record keeps an hour, so the window is at most 60.
    "heal_flap_transitions": 3,
    "heal_flap_minutes": 10,
    "heal_bounce_per_port_hour": 1,
    # C2839's per-network question (the operator, 2026-11-09): "may Mercury revert a one-sided
    # security change that broke an adjacency?", default no. No measurement can answer it: it is
    # the network's tolerance for Mercury undoing a security change mid-rollout (one end
    # configured before the other), a policy decision, so it is a setting, each network's own,
    # confirmed by hash with the rest of its heal policy. No reproduces every release before it:
    # such a change is Tier 2, proposed. Yes makes it `security_revert`, Tier 1, still allowed
    # AUTO only by name in `heal_kinds_auto`. Its fingerprint counts it only once it is not its
    # default (`heal.policy.LATER_KEYS`), so a policy confirmed before it keeps its fingerprint.
    "heal_security_revert_adjacency": False,
    # The findings that replace self-healing's time-based limits (the operator, 2026-11-16;
    # modules/heal/findings.py): a recurrence is the same problem 3 times in 24 hours, a fight
    # the same fix undone (the problem back within 10 minutes) 3 times; neither stops a fix,
    # but a fight does when heal_fight_stop is on (off: the operator's "keep fixing unless I
    # set a stop"). Their fingerprint counts each only once not its default (`LATER_KEYS`).
    "heal_recurrence_count": 3,
    "heal_recurrence_hours": 24,
    "heal_fight_count": 3,
    "heal_fight_minutes": 10,
    "heal_fight_stop": False,
    # C3749 (the operator, 2026-11-15): how many hours a one-press Auto lasts (the control
    # strip's Self-healing toggle, G6's Turn on self-healing and fix all), per network: 1 hour
    # (the default) or 8 hours. Not part of the heal policy (no fingerprint counts it): N8's
    # 7 days still bound every Auto, and "until turned off" is C3750's, not offered yet. The
    # Self-healing tab's own quick choices are unchanged. No release before it turned Auto on
    # in one press, so its default changes nothing earlier.
    "heal_auto_default_hours": 1,
    # Who is told about a network's self-healing (board H, artboard A's "Who is told";
    # docs/HEAL_TO_INTENT.md section 10's `heal_notify_*`): the team (its id in the teams store,
    # modules/notify/teams.py) and the events that notify it. Each network's own, never
    # inherited (`OWN_ONLY`). No team, the default: nothing is told, as every release before it.
    # Every event on by default, so naming a team tells it all section 10 lists. Written only by
    # `modules/heal_notify.py` from the Self-healing tab (`CARDLESS`).
    "heal_notify_team": "",
    "heal_notify_events": ["cant_fix", "proposal", "halted", "held", "healed", "cleared"],

    # ── Jenkins ─────────────────────────────────────────────────────────────
    # Every generated pipeline emitted Windows `bat` steps; that stays the
    # default so existing pipelines regenerate byte-identically.
    "jenkins_step_shell": "bat",         # bat | sh

    # ── Built-in collectors ─────────────────────────────────────────────────
    # RETIRING (form_only): the collectors they switched left with the AI family (D15).
    "collector_trap_enabled":    True,
    "collector_netflow_enabled": True,
    "collector_syslog_enabled":  True,

    # ── Monitoring identity mapping ─────────────────────────────────────────
    "monitoring_identity_mode":   "ip",   # ip | hostname | netbox_custom_field
    "monitoring_identity_field":  "",
    "monitoring_prom_label":      "instance",
    "monitoring_strip_port":      True,

    # ── PromQL query templates (settings, not code) ─────────────────────────
    "promql_device_up":     'up{{{label}="{target}"}}',
    "promql_cpu":           "",
    "promql_interface_oper": "",
}


# ---------------------------------------------------------------------------
# JSON Schema
# ---------------------------------------------------------------------------

#: **Settings a GUARD REFUSES WITHOUT, whose default is empty.**
#:
#: Enumerated because of a measured loss. The settings file erased itself
#: on 2026-09-23 and a version-0 reseed wrote 107 defaults; keys with
#: plausible non-empty defaults survived **looking** correct, while the
#: keys below went blank leaving no trace. (The lab's two keys that began
#: this list left the product with C663, 2026-10-11.)
#:
#: **`scripts/nmas-settings-diff` cannot find these**, by construction:
#: it lists what differs from the default, and a reset key is equal to
#: it. The loss is recoverable from knowledge, not from measurement,
#: which is why the list is written down rather than derived.
#:
#: Each one turns a guard into a refusal that fails closed -- safe, and
#: indistinguishable from a guard that ran, unless somebody reads the
#: reason.
GUARD_GATING_EMPTY_DEFAULTS = (
    "yang_push_script",   # the rotation's consumer warning
    # THE FOURTH, AND WHAT MADE THIS A PATTERN RATHER THAN A LIST, was
    # `oxidized_rest_url`, then `oxidized_url` when the two keys collapsed. Both
    # are gone from here: Oxidized is retired (Phase 3) and its keys gate
    # nothing, and a list that keeps ghosts stops meaning what it says.
    "syslog_host",        # onboard.syslog_baseline -> build_plan's refusal
    "kea_ztp_fragment",   # ztp.write_reservations, ztp.posture -> a ztp plan
    "snmp_exporter_config",  # profile_propose.exporter_community -> the profile's SNMP
)

#: The refusal these guards write, as a **shape** rather than a list.
#: `"<key> is not configured"` at the start of a message string, which is what
#: every one of them says. Anchored at position 0 because a pattern that can
#: appear in English needs an anchor, and this one appears in prose about
#: itself three paragraphs above.
_NOT_CONFIGURED = re.compile(r"^([a-z][a-z0-9_]*) is not configured\b")

#: Where to look. Not `tests/`: a test naming the message is a mention.
_GUARD_SCAN_DIRS = ("modules", "routes", "scripts")


def discover_empty_default_guards(root: str = "") -> dict:
    """Derive the list above from the code. ``{key: [where, ...]}``.

    **A hand-maintained list of this is the wrong shape**, and
    `oxidized_rest_url` is the proof: it was written with the same refusal as
    the other three, defaulted to empty like the other three, and sat outside
    the tuple for as long as it existed because nobody thought to add it.

    The pattern, stated once: **a guard whose enabling setting defaults to
    empty is indistinguishable, from its output, from a guard that ran.** It
    refuses, which is safe; it says "not configured", which is true; and
    nothing downstream can tell that apart from a check that executed and
    passed. `scripts/nmas-settings-diff` cannot find these either, because a
    reset key equals its default by construction.

    **This is a lower bound, deliberately.** It reads string constants, so it
    finds a guard that names its key in its own refusal and misses one that
    does not -- `yang_push_script` names its key in an advisory rather than a
    refusal, and stays recorded by hand. So the contract the tests enforce is
    one-directional: **everything discovered must be recorded**, which is what
    would have caught the fourth. Docstrings are excluded, because a docstring
    quoting a refusal is a mention.
    """
    import ast
    import os

    root = root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    found: dict = {}

    def _docstrings(tree):
        out = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                                 ast.AsyncFunctionDef)):
                body = getattr(node, "body", None) or []
                if (body and isinstance(body[0], ast.Expr)
                        and isinstance(body[0].value, ast.Constant)
                        and isinstance(body[0].value.value, str)):
                    out.add(id(body[0].value))
        return out

    for directory in _GUARD_SCAN_DIRS:
        base = os.path.join(root, directory)
        for dirpath, _dirs, files in os.walk(base):
            for name in files:
                path = os.path.join(dirpath, name)
                if not (name.endswith(".py") or "." not in name):
                    continue
                try:
                    with open(path, encoding="utf-8") as fh:
                        tree = ast.parse(fh.read())
                except (OSError, SyntaxError, ValueError):
                    continue
                skip = _docstrings(tree)
                for node in ast.walk(tree):
                    if not (isinstance(node, ast.Constant)
                            and isinstance(node.value, str)
                            and id(node) not in skip):
                        continue
                    match = _NOT_CONFIGURED.match(node.value)
                    if not match:
                        continue
                    key = match.group(1)
                    if DEFAULTS.get(key, None) != "":
                        continue
                    found.setdefault(key, []).append(
                        f"{os.path.relpath(path, root)}:{node.lineno}")
    return found


_STR = {"type": "string"}
_BOOL = {"type": "boolean"}
#: A rule's response actions in the SDN response policy: one or more of the catalogue's actions
#: (`closed_loop.CATALOGUE`'s keys; tests/test_sdn_policy.py holds them equal), none twice.
#: Which action answers which rule is `closed_loop.policy_problems`' check, naming both.
_SDN_ACTIONS = {"type": "array", "minItems": 1, "uniqueItems": True,
                "items": {"type": "string",
                          "enum": ["drop_source", "rate_limit_source", "remove_flow"]}}

SCHEMA: dict = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    # Unknown keys are allowed on purpose: user_settings.json also holds keys
    # owned by older features, and constraint 1 says keep them readable.
    "additionalProperties": True,
    "properties": {
        "settings_schema_version": {"type": "integer", "minimum": 1},

        "flask_host": _STR,
        "flask_port": {"type": "integer", "minimum": 1, "maximum": 65535},
        "auto_open_browser": _BOOL,

        "tftp_root": _STR,

        "ai_enabled": _BOOL,
        "background_agent_enabled": _BOOL,
        "anthropic_api_key": _STR,
        "person_label_key": _STR,
        "ai_hosted": {"type": "object", "additionalProperties": False,
                      "properties": {"by": _STR, "at": _STR, "reason": _STR}},
        # Spend limits are the customer's, never the program's (the operator, 2026-10-27): no
        # maximum. The day cap is a positive amount, or null for "no cap", an admin's explicit
        # choice behind a typed confirmation (installation_settings, NO_CAP_TYPED). The
        # retiring per-call cap is read by nothing and keeps `minimum: 0`, so a 0 an older
        # release stored stays readable (the whole file is validated on every write, and no
        # card draws this key to correct it).
        "ai_cap_usd_per_call": {"type": "number", "minimum": 0},
        "ai_cap_usd_per_day": {"type": ["number", "null"], "exclusiveMinimum": 0},
        "ai_cap_day_boundary": {"type": "string", "minLength": 1, "maxLength": 64},
        # {network: {feature: switch}}; each switch an object `background` writes (its own
        # checks: positive caps within the day cap, the estimate's digest), kept open here so a
        # field a later release adds stays readable by this one (expand, then contract).
        "ai_background": {"type": "object", "additionalProperties": {
            "type": "object", "additionalProperties": {
                "type": "object", "required": ["on"],
                "properties": {"on": _BOOL, "by": _STR, "at": _STR,
                               "day_cap_usd": {"type": "number", "exclusiveMinimum": 0},
                               "month_cap_usd": {"type": "number", "exclusiveMinimum": 0}}}}},
        # AI troubleshooting (`modules/fixit/policy.py`): the mode, and the per-incident cap, a
        # positive amount with no maximum (limits are the customer's) and no null: this cap has
        # no "no cap" (the fix-it plan's decision 1).
        "ai_troubleshoot_mode": {"enum": ["manual", "off"]},
        "ai_cap_usd_per_incident": {"type": "number", "exclusiveMinimum": 0},
        "ai_read_account_ping_traceroute": _BOOL,
        "ai_device_reads_as": {"enum": ["mercury", "read_only"]},
        "ai_assistant_on": _BOOL,
        "ai_press_ask_in_words": _BOOL,
        "ai_press_explain": _BOOL,
        "ai_press_intent_words": _BOOL,
        "ai_press_change_record": _BOOL,
        "ai_press_sdn_classify": _BOOL,
        "ai_press_sdn_analyse": _BOOL,
        "ai_press_sdn_policy": _BOOL,
        "ask_github": _BOOL,
        "wf_read_first": _BOOL,
        "wf_auto_backup": _BOOL,
        "wf_run_jenkins": _BOOL,
        "wf_save_golden": _BOOL,
        "wf_update_vars": _BOOL,
        "wf_require_approval": _BOOL,
        "tftp_server_ip": _STR,

        "netbox_url": _STR,
        "netbox_token": _STR,
        "netbox_auth_scheme": {"enum": ["Bearer", "Token"]},
        "netbox_verify_tls": _BOOL,
        "netbox_allow_writes": _BOOL,
        "netbox_remove_on_list_delete": _BOOL,

        "prometheus_url": _STR,
        "prometheus_auth_mode": {"enum": ["none", "basic", "bearer"]},
        "prometheus_verify_tls": _BOOL,
        "prometheus_targets_dir": _STR,

        "grafana_url": _STR,
        "grafana_token_expires": _STR,
        "grafana_embed_mode": {"enum": ["link", "iframe"]},
        "grafana_verify_tls": _BOOL,
        "grafana_device_dashboard_uid": _STR,
        "grafana_fleet_dashboard_uid": _STR,
        "grafana_history_datasource_uid": _STR,
        "metrics_live_retention_days": {"type": "integer", "minimum": 1},
        "grafana_device_variable": _STR,
        "grafana_device_variable_value": {"enum": ["hostname", "address"]},

        "loki_url": _STR,
        "loki_auth_mode": {"enum": ["none", "basic", "bearer"]},
        "loki_verify_tls": _BOOL,
        "logs_retention_days": {"type": "integer", "minimum": 1},

        "oxidized_url": _STR,
        "oxidized_node_identity": {"enum": ["hostname", "ip"]},
        "oxidized_verify_tls": _BOOL,

        "kea_url": _STR,
        "kea_services": {"type": "array", "items": {"enum": ["dhcp4", "dhcp6"]}},
        "kea_verify_tls": _BOOL,
        "proxmox_url": _STR,
        "proxmox_node": _STR,
        "proxmox_token_id": _STR,
        "proxmox_token_expires": _STR,
        "proxmox_backup_storage": _STR,
        "proxmox_backup_vmids": {"type": "string", "pattern": r"^[0-9, ]*$"},
        "proxmox_verify_tls": _BOOL,

        "topology_service_url": _STR,
        "topology_service_type": {"enum": ["json", "svg", "iframe"]},
        "topology_service_verify_tls": _BOOL,

        "nsot_git_repo_path": _STR,
        "nsot_git_remote_url": _STR,
        "nsot_git_branch": _STR,
        "nsot_git_author_name": _STR,
        "nsot_git_author_email": _STR,
        "nsot_git_auto_push": _BOOL,
        "nsot_git_auth_mode": {"enum": ["ssh_key", "token"]},

        "cf_access_team_domain": _STR,
        "cf_access_aud": _STR,
        "cf_access_trusted_peers": _STR,
        "allowed_host_names": _STR,
        "require_same_origin_writes": _BOOL,
        "local_account_enabled": _BOOL,
        "installation_kind": {"enum": ["host", "laptop_kit"]},
        # C621: 300 s to a day, never 0 ("keep for ever"): a key Cloudflare retires must stop
        # being trusted (identity.JWKS_TTL_MIN and JWKS_TTL_MAX, the reason beside them).
        "cf_access_jwks_ttl": {"type": "integer", "minimum": 300, "maximum": 86400},
        "cf_access_service_labels": {"type": "object"},
        "credential_rotation_policies": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                # max_per_run optional: absent, a run takes every due device, one after
                # another (the operator, 2026-10-13); devices: a pilot set, absent = all.
                "required": ["state", "days", "window_start", "window_end", "set_by", "set_at"],
                "properties": {
                    "state": {"enum": ["on", "off"]},
                    # How often and how many are the customer's (the operator, 2026-10-27): no
                    # maximum; the hours are a clock's, bounded by it.
                    "days": {"type": "integer", "minimum": 1},
                    "window_start": {"type": "integer", "minimum": 0, "maximum": 23},
                    "window_end": {"type": "integer", "minimum": 0, "maximum": 24},
                    "max_per_run": {"type": "integer", "minimum": 1},
                    # C2032 (a): its rotation day, Monday 0 to Sunday 6; absent = any day.
                    "day": {"type": "integer", "minimum": 0, "maximum": 6},
                    "devices": {"type": "array", "items": _STR},
                    # C1665: devices a person rotates, never the timer; absent = none.
                    "attended": {"type": "array", "items": _STR},
                    "set_by": _STR, "set_at": _STR, "verified": _STR,
                },
            },
        },
        "no_change_windows": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["start", "end"],
                "additionalProperties": False,
                "properties": {
                    # change_windows.HHMM: 00:00 to 23:59, UTC.
                    "start": {"type": "string", "pattern": r"^([01][0-9]|2[0-3]):[0-5][0-9]$"},
                    "end": {"type": "string", "pattern": r"^([01][0-9]|2[0-3]):[0-5][0-9]$"},
                    "reason": _STR,
                    # C2614: the IANA zone the times are in (UTC when absent), as
                    # ``America/Denver``; read by change_windows, written by no screen yet
                    # (expand, then contract: the release before it refused the key).
                    "zone": {"type": "string",
                             "pattern": r"^[A-Za-z][A-Za-z0-9_+-]*(/[A-Za-z0-9_+-]+)*$"},
                },
            },
        },
        "other_credentials": _STR,
        "require_identity_for_reveal": _BOOL,
        "require_identity_for_approve": _BOOL,
        "require_identity_for_confirm": _BOOL,
        "require_identity_for_publish_remote": _BOOL,
        "require_identity_for_configure": _BOOL,
        "require_identity_for_break_glass": _BOOL,
        "require_person_for_reveal": _BOOL,
        "require_person_for_approve": _BOOL,
        "require_person_for_confirm": _BOOL,
        "require_person_for_publish_remote": _BOOL,
        "require_person_for_configure": _BOOL,
        "require_person_for_break_glass": _BOOL,
        "service_allowed_operations": {"type": "array", "items": _STR},
        "agent_identities": {"type": "array", "items": _STR},
        "agent_network": _STR,
        "access_rights": {"type": "object", "additionalProperties": False,
                          "properties": {"self_healing": {"type": "array", "items": _STR},
                                         "admin": {"type": "array", "items": _STR}}},
        "netbox_excluded_vrfs": {"type": "array", "items": _STR},
        "settings_not_applicable": {
            "type": "object",
            "additionalProperties": {
                "type": "object", "required": ["by", "at", "reason"],
                "properties": {"by": _STR, "at": _STR, "reason": _STR}}},
        "kea_ztp_fragment": _STR,
        "kea_dhcp4_config": _STR,
        "kea_dhcp6_config": _STR,
        "syslog_host": _STR,
        "syslog_trap_level": {"enum": ["emergencies", "alerts", "critical",
                                       "errors", "warnings", "notifications",
                                       "informational", "debugging"]},
        "syslog_origin_id": _STR,
        "syslog_source_interface": _STR,
        "syslog_heartbeat_seconds": {"type": "integer", "minimum": 60},
        "ntp_servers": {"type": "array", "items": _STR},
        "telemetry_receiver": {"type": "string", "pattern": r"^$|^[^\s:]+:[0-9]{1,5}$"},
        "snmp_trap_host": _STR,
        "snmp_exporter_config": _STR,
        "snmp_exporter_auth": _STR,

        "oxidized_rest_url": _STR,
        "oxidized_router_db": _STR,
        "yang_push_script": _STR,

        "s3_endpoint": _STR,
        "s3_bucket": _STR,
        "s3_region": _STR,
        "s3_prefix": _STR,
        "s3_verify_tls": _BOOL,

        "notify_smtp_host": _STR,
        "notify_smtp_port": {"type": "integer", "minimum": 1, "maximum": 65535},
        "notify_smtp_tls": {"type": "string", "enum": ["starttls", "implicit", "none"]},
        "notify_smtp_username": _STR,
        "notify_smtp_from": _STR,
        "notify_link_base": {"type": "string", "pattern": r"^$|^https?://[^\s/?#]+/?$"},

        "records_db_host": _STR,
        "records_db_port": {"type": "integer", "minimum": 1, "maximum": 65535},
        "records_db_name": _STR,
        "records_db_user": _STR,
        "records_store_receipts": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_acknowledgements": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_restarts": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_restart_windows": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_restart_window_ends": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_rotations": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_breakglass_exports": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_breakglass_intact": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_breakglass_checks": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_breakglass_drills": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_reveals": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_host_steps_done": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_heartbeat_rules": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_netbox_removals": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_network_settings_record": {"type": "string",
                                                  "enum": ["file", "postgres"]},
        "records_store_onboarding_runs": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_inventory_edits": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_approval_queue": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_rollback_blocks": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_retry_log": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_netbox_created": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_netbox_modified": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_netbox_adopted": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_interrupted_holds": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_reader_values": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_ai_calls": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_evidence_packs": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_alert_history": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_flow_intent": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_explain_answers": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_alert_rule_changes": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_ai_feedback": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_heal_steps": {"type": "string", "enum": ["file", "postgres"]},
        "records_store_endpoint_history": {"type": "string", "enum": ["file", "postgres"]},

        "platform_map": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "properties": {
                    "netmiko_device_type":  {"type": "string"},
                    "template_dir":         {"type": "string"},
                    "deploy_transport":     {"enum": ["ssh", "netconf"]},
                    "supports_netconf":     {"type": "boolean"},
                    "prometheus_cpu_query": {"type": "string"},
                },
                "required": ["netmiko_device_type"],
            },
        },
        "platform_default_netmiko_type": _STR,

        "nsot_device_tag_retention": {"type": "integer", "minimum": 0},
        "nsot_config_read_timeout": {"type": "integer", "minimum": 5},
        "reads_answer_cap_kib": {"type": "integer", "minimum": 1, "maximum": 4096},
        "reads_max_workers": {"type": "integer", "minimum": 1, "maximum": 16},
        "reads_retention_days": {"type": "integer", "minimum": 1},
        "alert_history_retention_days": {"type": "integer", "minimum": 1},
        "ai_topology_class": _BOOL,
        "ai_amounts_admins_only": _BOOL,
        "ai_device_state_class": _BOOL,
        "ai_configuration_class": _BOOL,
        "ai_configuration_on": {
            "type": "object", "additionalProperties": False,
            "properties": {"by": _STR, "actor_verified": _STR, "at": _STR, "reason": _STR},
        },
        "ai_device_state_on": {
            "type": "object", "additionalProperties": False,
            "properties": {"by": _STR, "actor_verified": _STR, "at": _STR, "reason": _STR},
        },
        "endpoint_read_interval_minutes": {"type": "integer", "minimum": 5, "maximum": 1440},
        "drift_check_interval_minutes": {"type": "integer", "minimum": 0, "maximum": 1440},
        "endpoint_stale_after_hours": {"type": "integer", "minimum": 1},
        "endpoint_history_retention_days": {"type": "integer", "minimum": 1},
        "sdn_controllers": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name", "kind", "url"],
                "properties": {
                    "name": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$"},
                    "kind": {"type": "string", "minLength": 1},
                    "url": {"type": "string", "minLength": 1},
                    "verify_tls": _BOOL,
                    "timeout": {"type": "number", "exclusiveMinimum": 0, "maximum": 120},
                    "southbound": _STR,
                    "own_cookies": {"type": "array", "items": {
                        "type": "integer", "minimum": 0, "maximum": 2 ** 64 - 1}},
                },
            },
        },
        "network_stage": {"enum": ["", "lab", "pilot", "production"]},
        "code_repository": {"type": "string", "maxLength": 500},
        "code_repository_branch": {"type": "string", "maxLength": 100},
        "code_review": {"enum": ["another_person", "self_recorded"]},
        "sdn_scan_ports": {"type": "integer", "minimum": 2, "maximum": 65535},
        "sdn_scan_window_seconds": {"type": "integer", "minimum": 1, "maximum": 3600},
        "sdn_scan_fallback_pps": {"type": "number", "exclusiveMinimum": 0},
        "sdn_flood_factor": {"type": "number", "minimum": 1.5, "maximum": 1000},
        "sdn_flood_window_seconds": {"type": "integer", "minimum": 0, "maximum": 3600},
        "sdn_flood_max_mean_bytes": {"type": "number", "minimum": 40, "maximum": 65535},
        "sdn_response_hard_timeout_seconds": {"type": "integer", "minimum": 1,
                                              "maximum": 65535},
        "sdn_response_max_seconds": {"type": "integer", "minimum": 1, "maximum": 65535},
        "sdn_escalate_after_minutes": {"type": "integer", "minimum": 1, "maximum": 1440},
        "sdn_response_policy": {
            "type": "object", "additionalProperties": False,
            "required": ["scan", "flood", "unauthorised_flow"],
            "properties": {"scan": _SDN_ACTIONS, "flood": _SDN_ACTIONS,
                           "unauthorised_flow": _SDN_ACTIONS},
        },
        # Heal to intent (board H, H1): `modules/heal/policy.py` holds the kinds' tiers
        # (TIER1_KINDS, TIER2_KINDS; tests/test_heal_policy.py holds them equal to these).
        "heal_mode": {"enum": ["off", "dry_run", "auto"]},
        "heal_mode_until": {"type": "string",
                            "pattern": r"^(|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)$"},
        "heal_policy_confirmed": {
            "type": "object", "additionalProperties": False,
            "properties": {"by": _STR, "actor_verified": _STR, "at": _STR, "reason": _STR,
                           "fingerprint": _STR, "until": _STR},
        },
        "heal_kinds_auto": {"type": "array", "uniqueItems": True, "items": {
            "enum": ["missing_line", "changed_line", "added_line", "admin_down",
                     "port_bounce", "ospf_reset", "session_clear", "security_revert"]}},
        "heal_kinds_propose": {"type": "array", "uniqueItems": True, "items": {
            "enum": ["process_reset", "qos_policy", "secret_added_back", "session_clear",
                     "dampening_proposal"]}},
        "heal_topology_hold_minutes": {"type": "integer", "minimum": 0, "maximum": 10080},
        "heal_max_devices_drifting": {"type": "integer", "minimum": 1},
        "heal_person_working_changes": {"type": "integer", "minimum": 1},
        "heal_person_working_minutes": {"type": "integer", "minimum": 1, "maximum": 1440},
        "heal_grace_seconds": {"type": "integer", "minimum": 60, "maximum": 86400},
        "heal_max_per_device_hour": {"type": "integer", "minimum": 0},
        "heal_max_per_network_hour": {"type": "integer", "minimum": 0},
        "heal_repeat_halts_hours": {"type": "integer", "minimum": 1, "maximum": 720},
        "heal_max_removed_units": {"type": "integer", "minimum": 0, "maximum": 1},
        "heal_max_units": {"type": "integer", "minimum": 0, "maximum": 1},
        "heal_flap_transitions": {"type": "integer", "minimum": 2, "maximum": 100},
        "heal_flap_minutes": {"type": "integer", "minimum": 1, "maximum": 60},
        "heal_bounce_per_port_hour": {"type": "integer", "minimum": 0, "maximum": 1},
        "heal_security_revert_adjacency": _BOOL,
        "heal_recurrence_count": {"type": "integer", "minimum": 2, "maximum": 100},
        "heal_recurrence_hours": {"type": "integer", "minimum": 1, "maximum": 720},
        "heal_fight_count": {"type": "integer", "minimum": 2, "maximum": 100},
        "heal_fight_minutes": {"type": "integer", "minimum": 1, "maximum": 1440},
        "heal_fight_stop": _BOOL,
        "heal_auto_default_hours": {"type": "integer", "enum": [1, 8]},
        "heal_stopped": _BOOL,
        "heal_notify_team": {"type": "string", "pattern": r"^(|[0-9a-f]{12})$"},
        "heal_notify_events": {"type": "array", "uniqueItems": True, "items": {
            "enum": ["cant_fix", "proposal", "halted", "held", "healed", "cleared"]}},
        "deploy_max_workers": {"type": "integer", "minimum": 1, "maximum": 16},
        "deploy_verify_failure_limit": {"type": "integer", "minimum": 1},
        "verify_settle_windows": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "properties": {
                    "initial_wait": {"type": "integer", "minimum": 0},
                    "timeout":      {"type": "integer", "minimum": 0},
                    "interval":     {"type": "integer", "minimum": 1},
                },
            },
        },

        "jenkins_step_shell": {"enum": ["bat", "sh"]},

        "collector_trap_enabled": _BOOL,
        "collector_netflow_enabled": _BOOL,
        "collector_syslog_enabled": _BOOL,

        "monitoring_identity_mode": {"enum": ["ip", "hostname", "netbox_custom_field"]},
        "monitoring_identity_field": _STR,
        "monitoring_prom_label": _STR,
        "monitoring_strip_port": _BOOL,

        "promql_device_up": _STR,
        "promql_cpu": _STR,
        "promql_interface_oper": _STR,
    },
}


#: Every setting's one-line description (the week plan of 2026-11-23, Stage 5): what each
#: key in DEFAULTS does, in words a network engineer reads without knowing Mercury's code (no
#: key, module or function names; one line). The one source: every Settings screen draws it
#: under the setting it draws, through `templates/v2/_macros.html`'s ``setting_desc(key)``
#: (the ``setting_description`` global, `describe` below), so no template types its own.
#: Started from the usability review's inventory (design/review/SETTINGS.md, "What it
#: does"), each line read against the key's readers and corrected where the code does
#: something else. A key no screen draws yet still has its line, for the screen that draws
#: it later; a key nothing reads says so. A new setting adds its line here, in the same
#: commit (tests/test_settings_descriptions.py refuses a declared key without one).
DESCRIPTIONS: dict = {
    # ── The settings file and this host ───────────────────────────────────────────────────
    "settings_schema_version": "Version of the settings file's layout, used to upgrade it.",
    "flask_host": "Address the web server listens on; takes effect at the next restart.",
    "flask_port": "TCP port the web server listens on; takes effect at the next restart.",
    "auto_open_browser": "No longer used: whether starting the app opened a browser.",
    "tftp_root": "No longer used: the folder the old file-transfer pages served from.",
    "ai_enabled": "No longer used: the switch for the first AI assistant, since removed.",
    "background_agent_enabled": "No longer used: the switch for the old background AI agent.",
    # ── AI ────────────────────────────────────────────────────────────────────────────────
    "anthropic_api_key": "The AI provider's API key, typed by an admin and never shown again.",
    "person_label_key": "Secret Mercury makes at start to hide people's names before they reach "
                        "the AI.",
    "ai_hosted": "An admin's recorded permission (who, when and why) to use hosted AI at all; "
                 "without it every AI call is refused.",
    "ai_cap_usd_per_call": "No longer used: the old cap per AI call; each task has its own "
                           "now.",
    "ai_cap_usd_per_day": "The most this installation may spend on AI in one day, in US "
                          "dollars.",
    "ai_cap_day_boundary": "The time zone whose midnight starts a new day for the AI day cap.",
    "ai_background": "Per network: which background AI features are on, their spending caps "
                     "and who turned them on.",
    "ai_troubleshoot_mode": "Default AI troubleshooting mode for incidents: on a person's "
                            "press, or off.",
    "ai_cap_usd_per_incident": "Default most one incident's AI troubleshooting may spend, in "
                               "US dollars; a network may set its own.",
    "ai_read_account_ping_traceroute": "Let the read-only device account run ping and "
                                       "traceroute too.",
    "ai_device_reads_as": "Which device account the AI's show commands sign in as: Mercury's "
                          "or the read-only one.",
    "ai_assistant_on": "Show the Assistant button and its panel in every page's top bar.",
    "ai_press_ask_in_words": "Let people ask for metrics and logs in their own words, on "
                             "History › Query.",
    "ai_press_explain": "Let people ask AI to explain an alert, an SDN detection's included.",
    "ai_press_intent_words": "Let people describe a change to a device's intent and have "
                             "it drafted.",
    "ai_press_change_record": "Let people have a change record drafted from a deploy's "
                              "preview.",
    "ai_press_sdn_classify": "Let people ask AI what an SDN detection is. The SDN loop's "
                             "own switch is separate.",
    "ai_press_sdn_analyse": "Let people ask AI what is abnormal in an SDN network's flows.",
    "ai_press_sdn_policy": "Let people describe an SDN policy and have its flows drafted.",
    # ── The old assistant's workflow (removed) ────────────────────────────────────────────
    "wf_read_first": "No longer used: told the removed assistant to read before changing.",
    "wf_auto_backup": "No longer used: told the removed assistant to back up first.",
    "wf_run_jenkins": "No longer used: told the removed assistant to run Jenkins.",
    "wf_save_golden": "No longer used: told the removed assistant to save a golden config "
                      "after its checks.",
    "wf_update_vars": "No longer used: told the removed assistant to update variables.",
    "wf_require_approval": "No longer used: told the removed assistant to ask for approval.",
    "tftp_server_ip": "No longer used: the TFTP server address for the old file-transfer "
                      "pages.",
    # ── NetBox ────────────────────────────────────────────────────────────────────────────
    "netbox_url": "Address of the central NetBox, the source of truth for every network.",
    "netbox_token": "The NetBox API token Mercury signs in with.",
    "netbox_auth_scheme": "How the token is sent: Bearer for NetBox 4.x, Token for older "
                          "releases.",
    "netbox_verify_tls": "Check NetBox's TLS certificate.",
    "netbox_allow_writes": "Master switch: whether Mercury may write to NetBox at all.",
    "netbox_remove_on_list_delete": "No longer used: once deleted NetBox objects when a device "
                                    "list was deleted.",
    # ── Prometheus ────────────────────────────────────────────────────────────────────────
    "prometheus_url": "Address of the network's Prometheus.",
    "prometheus_auth_mode": "How Mercury signs in to Prometheus: none, a username and "
                            "password, or a bearer token.",
    "prometheus_username": "Username for Prometheus' basic sign-in.",
    "prometheus_password": "Password for Prometheus' basic sign-in.",
    "prometheus_bearer_token": "Bearer token Mercury sends to Prometheus.",
    "prometheus_verify_tls": "Check Prometheus' TLS certificate.",
    "prometheus_targets_dir": "Folder where Mercury writes Prometheus' scrape-target files.",
    # ── Grafana ───────────────────────────────────────────────────────────────────────────
    "grafana_url": "Address of the network's Grafana.",
    "grafana_token": "The Grafana API token Mercury signs in with.",
    "grafana_token_expires": "When the Grafana token expires, as declared: Grafana cannot "
                             "report it.",
    "grafana_embed_mode": "No longer used: whether Grafana was linked or embedded.",
    "grafana_verify_tls": "Check Grafana's TLS certificate.",
    "grafana_device_dashboard_uid": "Grafana dashboard drawn on every device page's "
                                    "Monitoring tab.",
    "grafana_fleet_dashboard_uid": "Grafana dashboard drawn on the fleet's Monitoring page.",
    "grafana_history_datasource_uid": "Grafana data source holding long-term metrics, for "
                                      "ranges the live store no longer keeps.",
    "metrics_live_retention_days": "Days the live metrics store keeps data, until Prometheus's "
                                   "own retention has been read; longer ranges use the "
                                   "long-term data source.",
    "grafana_device_variable": "Name of the device variable in the device dashboard.",
    "grafana_device_variable_value": "What fills that variable: the device's hostname or its "
                                     "address.",
    # ── Loki ──────────────────────────────────────────────────────────────────────────────
    "loki_url": "Address of the network's Loki, where device logs are kept.",
    "loki_auth_mode": "How Mercury signs in to Loki: none, a username and password, or a "
                      "bearer token.",
    "loki_username": "Username for Loki's basic sign-in.",
    "loki_password": "Password for Loki's basic sign-in.",
    "loki_bearer_token": "Bearer token Mercury sends to Loki.",
    "loki_verify_tls": "Check Loki's TLS certificate.",
    "logs_retention_days": "Days the network's Loki keeps logs; the Logs view uses it to "
                           "explain gaps.",
    # ── Oxidized (retired) ────────────────────────────────────────────────────────────────
    "oxidized_url": "No longer used: the address of Oxidized, since retired.",
    "oxidized_username": "No longer used: the sign-in name for Oxidized, since retired.",
    "oxidized_password": "No longer used: the password for Oxidized, since retired.",
    "oxidized_node_identity": "No longer used: how Oxidized named devices.",
    "oxidized_verify_tls": "No longer used: whether Oxidized's TLS certificate was checked.",
    # ── Kea DHCP ──────────────────────────────────────────────────────────────────────────
    "kea_url": "Address of the network's Kea DHCP Control Agent.",
    "kea_username": "Username for the Kea Control Agent.",
    "kea_password": "Password for the Kea Control Agent.",
    "kea_services": "Kea services the connection test asks; the DHCP pages always ask both "
                    "IPv4 and IPv6.",
    "kea_verify_tls": "Check the Kea Control Agent's TLS certificate.",
    # ── Proxmox ───────────────────────────────────────────────────────────────────────────
    "proxmox_url": "Address of the Proxmox hypervisor, for the nightly backup and storage "
                   "checks.",
    "proxmox_node": "Name of the Proxmox node Mercury checks.",
    "proxmox_token_id": "ID of the Proxmox API token, replaced together with its secret.",
    "proxmox_token_secret": "Secret of the Proxmox API token.",
    "proxmox_token_expires": "When the Proxmox token expires, as declared: the token cannot "
                             "read its own.",
    "proxmox_backup_storage": "Proxmox storage that holds the backups Mercury checks.",
    "proxmox_backup_vmids": "IDs of the virtual machines whose backups Mercury checks.",
    "proxmox_verify_tls": "Check Proxmox's TLS certificate.",
    # ── The topology service (retired) ────────────────────────────────────────────────────
    "topology_service_url": "No longer used: the address of the old topology service.",
    "topology_service_type": "No longer used: the old topology service's format.",
    "topology_service_token": "No longer used: the old topology service's token.",
    "topology_service_verify_tls": "No longer used: whether the old topology service's "
                                   "certificate was checked.",
    # ── The configuration repository ──────────────────────────────────────────────────────
    "nsot_git_repo_path": "No longer used: the old single configuration repository's folder; "
                          "each network has its own.",
    "nsot_git_remote_url": "No longer used: the old repository's remote; each network sets "
                           "its own under History.",
    "nsot_git_branch": "No longer used: the old repository's branch.",
    "nsot_git_author_name": "Author name on every commit Mercury makes.",
    "nsot_git_author_email": "Author email address on every commit Mercury makes.",
    "nsot_git_auto_push": "No longer used: the old switch to push every commit.",
    "nsot_git_auth_mode": "No longer used: how the old repository was pushed to.",
    "nsot_git_token": "No longer used: the old repository's push token.",
    # ── Sign-in and access ────────────────────────────────────────────────────────────────
    "cf_access_team_domain": "Cloudflare Access team domain whose sign-ins Mercury trusts.",
    "cf_access_aud": "Audience tag of Mercury's Cloudflare Access application.",
    "cf_access_trusted_peers": "Proxy addresses allowed to hand Mercury a sign-in; any other "
                               "peer is refused.",
    "cf_access_jwks_ttl": "How long, in seconds, Cloudflare's signing keys are kept before "
                          "they are read again.",
    "allowed_host_names": "Host names a request may be addressed to, against DNS rebinding; "
                          "empty checks none.",
    "require_same_origin_writes": "Refuse a change that does not come from Mercury's own "
                                  "pages.",
    "local_account_enabled": "Allow the one local account to sign in, on an installation "
                             "that listens on this machine only.",
    "installation_kind": "A server installation or a laptop kit; on a kit, server-only checks "
                         "are listed as not applicable.",
    "cf_access_service_labels": "Friendly names for Cloudflare service tokens, shown in "
                                "records; never a permission.",
    "credential_rotation_policies": "Per credential profile, the scheduled password rotation: "
                                    "how often, when and how many devices at once.",
    "ask_github": "Let Mercury ask GitHub whether a newer release was pushed and whether its "
                  "checks passed.",
    "no_change_windows": "Daily times when no scheduled change may start, such as a backup "
                         "window.",
    "other_credentials": "Credentials Mercury does not hold, each a name and the day it "
                         "expires, so Needs attention warns before that day. Never a value.",
    "heal_stopped": "Stop switch: when on, no network heals, whatever its own mode, and SDN AUTO "
                    "answers nothing.",
    "require_identity_for_reveal": "Require a verified sign-in to reveal a secret or a "
                                   "device's configuration.",
    "require_identity_for_approve": "Require a verified sign-in to approve a change.",
    "require_identity_for_confirm": "Require a verified sign-in to confirm a change.",
    "require_identity_for_publish_remote": "Require a verified sign-in to publish to a git "
                                           "remote.",
    "require_identity_for_configure": "Require a verified sign-in to change settings, "
                                      "inventory, credentials or Mercury's own records.",
    "require_identity_for_break_glass": "No longer asked: once required a verified sign-in "
                                        "for the removed terminal.",
    "require_person_for_reveal": "Require a person, not a service token, to reveal a secret "
                                 "or a device's configuration.",
    "require_person_for_approve": "Require a person, not a service token, to approve a "
                                  "change.",
    "require_person_for_confirm": "Require a person, not a service token, to confirm a "
                                  "change.",
    "require_person_for_publish_remote": "Require a person, not a service token, to publish "
                                         "to a git remote.",
    "require_person_for_configure": "Require a person, not a service token, to change "
                                    "settings, inventory, credentials or records.",
    "require_person_for_break_glass": "No longer asked: once required a person for the "
                                      "removed terminal.",
    "agent_identities": "The identities that act as the agent, which changes only its own "
                        "network; empty, nobody is the agent.",
    "agent_network": "The one network the agent may change; empty, it changes none.",
    "service_allowed_operations": "Actions a service token may still take where a person is "
                                  "otherwise required; empty allows none.",
    "access_rights": "Who holds the self-healing and admin approval rights; empty means every "
                     "verified person.",
    # ── Per network: inventory, DHCP and the monitoring profile ───────────────────────────
    "netbox_excluded_vrfs": "VRFs whose addresses are skipped when devices are read from "
                            "NetBox.",
    "settings_not_applicable": "Settings declared deliberately unused on this installation, "
                               "with who declared it and why.",
    "kea_ztp_fragment": "Path of the Kea reservations file Mercury owns for zero-touch "
                        "provisioning.",
    "kea_dhcp4_config": "Path of the Kea DHCPv4 configuration that includes Mercury's file.",
    "kea_dhcp6_config": "Path of the Kea DHCPv6 configuration used to check IPv6 "
                        "reservations.",
    "syslog_host": "Syslog collector every onboarded device sends to; onboarding refuses "
                   "while it is empty.",
    "syslog_trap_level": "Lowest syslog severity devices send.",
    "syslog_origin_id": "What devices stamp in each syslog line to say who sent it.",
    "syslog_source_interface": "Interface devices send syslog, traps, file transfers and SSH "
                               "from.",
    "syslog_heartbeat_seconds": "How often devices send the heartbeat message that proves "
                                "their logging works.",
    "ntp_servers": "NTP servers the monitoring profile gives devices.",
    "telemetry_receiver": "Telegraf listener devices stream model-driven telemetry to "
                          "(address:port).",
    "snmp_trap_host": "Where devices send SNMP traps.",
    "snmp_exporter_config": "Path of the SNMP exporter's configuration, which holds the SNMP "
                            "community.",
    "snmp_exporter_auth": "Which of the SNMP exporter's authentication modules to use.",
    "oxidized_rest_url": "No longer used: a second copy of Oxidized's address.",
    "oxidized_router_db": "No longer used: the path of Oxidized's device list.",
    "yang_push_script": "Path of a lab telemetry script that holds a fixed device password; "
                        "a password change that touches its device warns.",
    # ── The S3 archive ────────────────────────────────────────────────────────────────────
    "s3_endpoint": "Address of the S3 or MinIO archive: masked saved configs, old show-command "
                   "answers and old alert history go there.",
    "s3_bucket": "Name of the archive's S3 bucket.",
    "s3_access_key": "Access key for the S3 archive.",
    "s3_secret_key": "Secret key for the S3 archive.",
    "s3_region": "Region of the S3 archive.",
    "s3_prefix": "Folder prefix inside the bucket that Mercury writes under.",
    "s3_verify_tls": "Check the S3 archive's TLS certificate.",
    # ── Notifications ─────────────────────────────────────────────────────────────────────
    "notify_smtp_host": "Email relay notifications are sent through; empty sends no email.",
    "notify_smtp_port": "Port of the email relay.",
    "notify_smtp_tls": "How the relay connection is secured; none only to a relay on this "
                       "machine.",
    "notify_smtp_username": "Sign-in name at the relay; empty sends without signing in.",
    "notify_smtp_from": "Sender address on notification emails.",
    "notify_link_base": "Mercury's address as people open it: links in messages use it, and "
                        "same-origin writes accept it as Mercury's own.",
    # ── The records database ──────────────────────────────────────────────────────────────
    "records_db_host": "PostgreSQL host for Mercury's records; empty keeps every record in "
                       "files.",
    "records_db_port": "Port of the records database.",
    "records_db_name": "Name of the records database.",
    "records_db_user": "Database role Mercury signs in to the records database as.",
    "records_db_password": "Password of that database role.",
    "records_store_receipts": "Where deploy receipts are kept: files or the records database.",
    "records_store_acknowledgements": "Where Needs attention acknowledgements are kept: files "
                                      "or the records database.",
    "records_store_restarts": "Where the device restarts Mercury saw are kept: files or the "
                              "records database.",
    "records_store_restart_windows": "Where planned-restart windows are kept: files or the "
                                     "records database.",
    "records_store_restart_window_ends": "Where restart windows ended early are kept: files "
                                         "or the records database.",
    "records_store_rotations": "Where credential rotations and saves are kept: files or the "
                               "records database.",
    "records_store_breakglass_exports": "Where break-glass exports are kept: files or the "
                                        "records database.",
    "records_store_breakglass_intact": "Where whether each break-glass download arrived intact "
                                       "is kept: files or the records database.",
    "records_store_breakglass_checks": "Where break-glass checks are kept: files or the "
                                       "records database.",
    "records_store_breakglass_drills": "Where break-glass drills are kept: files or the "
                                       "records database.",
    "records_store_reveals": "Where the record of revealed secrets is kept: files or the "
                             "records database.",
    "records_store_host_steps_done": "Where host steps marked done are kept: files or the "
                                     "records database.",
    "records_store_heartbeat_rules": "Where heartbeat-window measurements are kept: files or "
                                     "the records database.",
    "records_store_netbox_removals": "Where NetBox removals are kept: files or the records "
                                     "database.",
    "records_store_network_settings_record": "Where each network's record of settings changes "
                                             "is kept: files or the records database.",
    "records_store_onboarding_runs": "Where onboarding runs are kept: files or the records "
                                     "database.",
    "records_store_inventory_edits": "Where inventory edits are kept: files or the records "
                                     "database.",
    "records_store_approval_queue": "Where each network's approval queue is kept: files or "
                                    "the records database.",
    "records_store_rollback_blocks": "Where rollback blocks are kept: files or the records "
                                     "database.",
    "records_store_retry_log": "Where authorised retries are kept: files or the records "
                               "database.",
    "records_store_netbox_created": "Where the NetBox objects Mercury created are listed: "
                                    "files or the records database.",
    "records_store_netbox_modified": "Where the NetBox objects Mercury changed are listed: "
                                     "files or the records database.",
    "records_store_netbox_adopted": "Where the NetBox objects Mercury adopted are listed: "
                                    "files or the records database.",
    "records_store_interrupted_holds": "Where operations interrupted while holding a device "
                                       "are kept: files or the records database.",
    "records_store_reader_values": "Where the background checks' latest values are kept: "
                                   "files or the records database.",
    "records_store_ai_calls": "Where the record of AI calls, which the day cap adds up, is "
                              "kept: files or the records database.",
    "records_store_evidence_packs": "Where alerts' evidence packs are kept: files or the "
                                    "records database.",
    "records_store_alert_history": "Where alert state changes are kept: files or the records "
                                   "database.",
    "records_store_flow_intent": "Where SDN flow intent is kept: files or the records "
                                 "database.",
    "records_store_explain_answers": "Where Explain's AI answers are kept: files or the "
                                     "records database.",
    "records_store_alert_rule_changes": "Where Grafana alert-rule changes are kept: files or "
                                        "the records database.",
    "records_store_ai_feedback": "Where \"Was this right?\" answers on AI results are kept: "
                                 "files or the records database.",
    "records_store_heal_steps": "Where the self-healing step log is kept: files or the "
                                "records database.",
    "records_store_endpoint_history": "Where the record of where each endpoint was attached "
                                      "is kept: files or the records database.",
    # ── Platforms ─────────────────────────────────────────────────────────────────────────
    "platform_map": "Per NetBox platform: the driver Mercury connects with, the config dialect "
                    "it renders and how it delivers.",
    "platform_default_netmiko_type": "Driver for a device whose platform is not in the map; "
                                     "empty skips the device instead of guessing.",
    # ── Per network: deploys, reads and retention ─────────────────────────────────────────
    "verify_settle_windows": "Per protocol, how long verify waits for the network to settle "
                             "after a change.",
    "deploy_max_workers": "How many devices a deploy changes at once.",
    "deploy_verify_failure_limit": "No longer used: every deploy and restore batch stops at its "
                                   "first failed device.",
    "nsot_device_tag_retention": "Saved config tags kept per device before the oldest are "
                                 "pruned.",
    "nsot_config_read_timeout": "Seconds to wait for a device's running configuration.",
    "reads_answer_cap_kib": "Largest show-command answer kept, in KiB; a longer one is cut.",
    "reads_max_workers": "How many devices Show commands reads at once.",
    "reads_retention_days": "Days show-command answers are kept before they move to the "
                            "archive.",
    "alert_history_retention_days": "Days alert state changes are kept before they move to "
                                    "the archive.",
    "ai_topology_class": "Whether AI calls about this network may include its topology: "
                         "devices and links.",
    "ai_amounts_admins_only": "Whether only the people who hold the admin right see what this "
                              "network's AI costs; off, everyone who can make AI calls sees it.",
    "ai_device_state_class": "Whether AI calls about this network may include show-command "
                             "answers.",
    "ai_device_state_on": "Who turned on sending show-command answers to AI, when and why.",
    "ai_configuration_class": "Whether AI calls about this network may include its devices' "
                              "configuration, masked.",
    "ai_configuration_on": "Who turned on sending configuration to AI, when and why.",
    "endpoint_read_interval_minutes": "How often the MAC, ARP and IPv6 neighbour tables are "
                                      "read, in minutes.",
    "drift_check_interval_minutes": "How often the drift check reads this network's running "
                                    "configurations, in minutes (5 to 1440); 0 uses the "
                                    "installation's schedule.",
    "endpoint_stale_after_hours": "Hours after which an endpoint's last seen location is "
                                  "called stale.",
    "endpoint_history_retention_days": "Days a change of where an endpoint is attached is kept "
                                       "before it moves to the archive.",
    # ── Per network: SDN ──────────────────────────────────────────────────────────────────
    "sdn_controllers": "The network's SDN controllers and how Mercury connects to each.",
    "network_stage": "Lab, pilot or production; only a lab allows automatic SDN responses "
                     "and BGP session clears that run on their own.",
    "code_repository": "Git repository holding the network's SDN apps and jobs.",
    "code_repository_branch": "Branch of that repository to fetch; empty takes its default "
                              "branch.",
    "code_review": "Who may publish an app version: another person, or its own author, "
                   "recorded.",
    "sdn_scan_ports": "Distinct ports tried by one source, or by several on one host, or hosts "
                      "tried on one port, that count as a scan.",
    "sdn_scan_window_seconds": "Seconds within which those ports or hosts must be reached.",
    "sdn_scan_fallback_pps": "Packets a second on one port that raise a watch-only high-rate "
                             "alert where flows carry no port numbers.",
    "sdn_flood_factor": "Times a port's normal rate that counts as a flood.",
    "sdn_flood_window_seconds": "Seconds the high rate must last to count as a flood.",
    "sdn_flood_max_mean_bytes": "Mean packet size at or below which a high rate counts as a "
                                "flood.",
    "sdn_response_hard_timeout_seconds": "Default lifetime of a flow installed in response "
                                         "to a threat.",
    "sdn_response_max_seconds": "Longest a response flow may live.",
    "sdn_escalate_after_minutes": "Minutes an SDN incident waits for a person before Needs "
                                  "attention escalates it.",
    "sdn_response_policy": "Per detection rule, which responses are allowed; the first is "
                           "the default.",
    # ── Per network: self-healing ─────────────────────────────────────────────────────────
    "heal_mode": "The network's self-healing mode: off, dry run, or automatic.",
    "heal_mode_until": "When automatic self-healing ends and the network returns to dry run.",
    "heal_policy_confirmed": "Who confirmed the self-healing policy in force, when and why.",
    "heal_kinds_auto": "Fix kinds automatic mode may apply without asking a person.",
    "heal_kinds_propose": "Fix kinds proposed for a person to approve.",
    # The "Not used today" keys below still count toward the policy's fingerprint, so a
    # change to one still asks for the policy to be confirmed again.
    "heal_topology_hold_minutes": "Not used today: a recent deploy, onboarding or link change "
                                  "no longer holds healing.",
    "heal_max_devices_drifting": "Not used today: many devices drifting at once no longer "
                                 "holds or escalates healing.",
    "heal_person_working_changes": "Outside changes on the far-end device that hold a port "
                                   "bounce or OSPF reset: someone seems to be working.",
    "heal_person_working_minutes": "Minutes within which those far-end changes are counted.",
    "heal_grace_seconds": "Not used today: no grace holds a fix; self-healing fixes on the "
                          "first read.",
    "heal_max_per_device_hour": "Not used today: there is no limit on heals per device per "
                                "hour.",
    "heal_max_per_network_hour": "Not used today: there is no limit on heals per network per "
                                 "hour.",
    "heal_repeat_halts_hours": "Repeat window: a second port-bounce need inside it becomes a "
                               "dampening proposal.",
    "heal_max_removed_units": "Not used today: the lines one fix removes are not limited by "
                              "this.",
    "heal_max_units": "Not used today: the configuration sections one fix touches are not "
                      "limited by this.",
    "heal_flap_transitions": "Up and down changes of one interface that make it flapping.",
    "heal_flap_minutes": "Minutes within which those changes count as a flap.",
    "heal_bounce_per_port_hour": "0 turns port bounces off; 1 allows one bounce per port, and "
                                 "a second need becomes a proposal.",
    "heal_security_revert_adjacency": "Whether a heal may undo a one-sided security change "
                                      "that broke an adjacency.",
    "heal_recurrence_count": "Times the same problem opens within the window before it is "
                             "flagged as recurring; it never stops a fix.",
    "heal_recurrence_hours": "Hours within which those returns are counted.",
    "heal_fight_count": "Times a fix is undone soon after that make it a fight; it raises an "
                        "alert only.",
    "heal_fight_minutes": "A fix undone within this many minutes counts toward a fight.",
    "heal_fight_stop": "Not used today: a fight never stops fixing; it only raises an alert.",
    "heal_auto_default_hours": ("No longer used: how long one press of Self-healing's Auto "
                                "lasted, in hours; Auto now lasts until someone turns it off."),
    "heal_notify_team": "Team told about this network's self-healing.",
    "heal_notify_events": ("Which self-healing events tell that team. Every automatic heal "
                           "includes a bounce or clear that worked and each SDN AUTO answer."),
    # ── Retired ───────────────────────────────────────────────────────────────────────────
    "jenkins_step_shell": "No longer used: the shell for the removed Jenkins step.",
    "collector_trap_enabled": "No longer used: the old trap receiver switch.",
    "collector_netflow_enabled": "No longer used: the old NetFlow collector switch.",
    "collector_syslog_enabled": "No longer used: the old syslog collector switch.",
    "monitoring_identity_mode": "No longer used: how monitoring once identified a device.",
    "monitoring_identity_field": "No longer used: the NetBox field for that identity.",
    "monitoring_prom_label": "No longer used: the Prometheus label once used for a device.",
    "monitoring_strip_port": "No longer used: whether the port was cut from monitoring "
                             "targets.",
    "promql_device_up": "No longer used: the Prometheus query for whether a device is up.",
    "promql_cpu": "No longer used: the Prometheus query for CPU.",
    "promql_interface_oper": "No longer used: the Prometheus query for interface state.",
}


def describe(key: str) -> str:
    """The one-line description of setting *key*: ``""`` for a key with none, which
    tests/test_settings_descriptions.py refuses for every declared key and every drawn one."""
    return DESCRIPTIONS.get(key, "")


#: The validator for :data:`SCHEMA` and the schema it was built for, made once (C3866):
#: `jsonschema.validate` checks the schema itself on every call, 0.24 s of a validation's
#: 0.25 s on the NMAS host (cProfile, 2026-12-08), and turning self-healing on validates the
#: settings three times. Built again only for a different schema object.
_VALIDATOR: list = [None, None]


def _validator(jsonschema):
    schema, built = _VALIDATOR
    if built is None or schema is not SCHEMA:
        cls = jsonschema.validators.validator_for(SCHEMA)
        cls.check_schema(SCHEMA)
        built = cls(SCHEMA)
        _VALIDATOR[:] = [SCHEMA, built]
    return built


def validate(settings: dict) -> tuple:
    """Validate *settings* against :data:`SCHEMA`.

    Returns ``(ok, error)``: the error `jsonschema.validate` raises, its best match, from a
    validator built once (`_validator`). A missing jsonschema install degrades to "valid"
    with a warning rather than taking the settings page down.
    """
    try:
        import jsonschema
    except ImportError:
        log.warning("settings_schema: jsonschema not installed — skipping validation")
        return True, ""
    exc = jsonschema.exceptions.best_match(_validator(jsonschema).iter_errors(settings))
    if exc is None:
        return True, ""
    path = ".".join(str(p) for p in exc.absolute_path) or "(root)"
    return False, f"{path}: {exc.message}"


#: The settings file as last parsed for `get_setting`, by the file's identity (C4618):
#: ``{"ident": (path, inode, size, mtime_ns), "data": dict}``. Every write replaces the file
#: (`config.save_user_settings`: a new inode), so a write in any process moves the identity.
_held = {"ident": None, "data": None}
_held_lock = threading.Lock()


def _read_settings() -> dict:
    """The settings as `load_user_settings` reads them, parsed again only when the file's
    identity moved (C4618: on the NMAS host at rest, reading and parsing the file on every
    `get_setting` was 34 of a py-spy record's 643 active samples, 2026-12-22). A loader other
    than the file's own (a test's) is asked every time; a file that cannot be read raises as
    before, and nothing is held for it. The held dict is never handed out: `get_setting`
    copies what it returns."""
    from modules import config

    if load_user_settings is not config.load_user_settings:
        return load_user_settings()
    path = config.USER_SETTINGS_FILE
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return load_user_settings()
    ident = (path, st.st_ino, st.st_size, st.st_mtime_ns)
    with _held_lock:
        if _held["ident"] == ident:
            return _held["data"]
    data = load_user_settings()
    with _held_lock:
        _held.update(ident=ident, data=data)
    return data


def get_setting(key: str, default=None):
    """Read a setting, falling back to the declared default. A list or dict is a copy, so a
    caller that changes it changes nothing held (`_read_settings`)."""
    import copy

    settings = _read_settings() or {}
    if key in settings:
        value = settings[key]
        return copy.deepcopy(value) if isinstance(value, (dict, list)) else value
    return DEFAULTS.get(key, default)


def has_setting(key: str) -> bool:
    """Whether *key* is recorded in the settings file (not inherited from its default), read
    as `get_setting` reads it (`_read_settings`, C4618): the readers that asked
    `key in load_user_settings()` parsed the whole file for each key."""
    return key in (_read_settings() or {})


def stored_keys() -> frozenset:
    """Every key recorded in the settings file, read as `get_setting` reads it."""
    return frozenset(_read_settings() or {})


def stored_setting(key: str, default=None):
    """*key*'s value as recorded in the file, *default* when it is not (never the declared
    default: that is `get_setting`); a list or dict is a copy."""
    import copy

    settings = _read_settings() or {}
    if key not in settings:
        return default
    value = settings[key]
    return copy.deepcopy(value) if isinstance(value, (dict, list)) else value


def migrate() -> dict:
    """Bring ``user_settings.json`` up to :data:`SCHEMA_VERSION`. Idempotent.

    Old keys are never deleted — constraint 1 requires they stay readable.
    Returns a summary describing what changed.
    """
    # A read-modify-write, and it runs on every GET of the general settings
    # panel, so it takes the lock like any other writer (C20).
    with settings_lock():
        return _migrate_unlocked()


def _migrate_unlocked() -> dict:
    settings = load_user_settings()
    current  = settings.get("settings_schema_version", 0)
    summary  = {"from_version": current, "to_version": SCHEMA_VERSION,
                "added_keys": [], "encrypted_keys": [], "changed": False}

    if current >= SCHEMA_VERSION:
        # Still upgrade any secret that predates the encrypted store.
        from modules.secrets_store import migrate_plaintext
        upgraded = migrate_plaintext()
        if upgraded:
            summary["encrypted_keys"] = upgraded
            summary["changed"] = True
        return summary

    # ── Seed only what each version bump DECLARES ───────────────────────────
    # Existing values always win, so behaviour for a configured install is
    # unchanged either way.
    for version in range(current + 1, SCHEMA_VERSION + 1):
        for key in _seeds_for(version):
            if key in DEFAULTS and key not in settings:
                settings[key] = DEFAULTS[key]
                summary["added_keys"].append(key)

    # Carry the legacy TFTP server IP forward if config.py had stored one.
    if not settings.get("tftp_server_ip"):
        settings["tftp_server_ip"] = load_user_settings().get("tftp_server_ip", "")

    settings["settings_schema_version"] = SCHEMA_VERSION
    save_user_settings(settings)

    # Encrypt secrets that were written in plaintext by earlier builds
    # (netbox_token is the one that existed before this work).
    from modules.secrets_store import migrate_plaintext
    summary["encrypted_keys"] = migrate_plaintext()
    summary["changed"] = True

    log.info("settings_schema: migrated v%d → v%d (%d key(s) seeded, %d secret(s) encrypted)",
             current, SCHEMA_VERSION, len(summary["added_keys"]),
             len(summary["encrypted_keys"]))
    return summary


# ---------------------------------------------------------------------------
# Writing — one path, and a key it has never heard of is refused
# ---------------------------------------------------------------------------

def moved_since(sent: dict, loaded, current: dict) -> dict:
    """CONCURRENCY_AUDIT R17: ``{key: (as loaded, now)}`` for every SENT key whose stored value
    moved after the form loaded it.

    A settings form sends only the fields the person changed, with the values it loaded. A sent
    key whose value moved since is another person's decision, refused rather than reverted:
    before this, a tab opened before someone turned NetBox writes off turned them back on when
    it saved an unrelated field. Only keys the form loaded and the server can state are
    compared; a secret is never loaded, so never compared."""
    loaded = loaded if isinstance(loaded, dict) else {}
    return {k: (loaded[k], current[k]) for k in sent
            if k in loaded and k in current and loaded[k] != current[k]}


#: A save whose form did not say what it loaded (R17): refused, since nothing then tells a field
#: the person changed from one another person moved since. A refusal's words, drawn after
#: "Not saved:" with the page's own full stop.
NOT_LOADED = ("this form did not say what it loaded, so a field nobody changed could revert "
              "another person's decision. Reopen Settings and save again")


def loaded_from(raw):
    """A form's ``loaded`` field (what it drew, as JSON) as a dict; None when absent or not
    one, which a save refuses with `NOT_LOADED`."""
    try:
        got = json.loads(raw) if isinstance(raw, str) else None
    except ValueError:
        return None
    return got if isinstance(got, dict) else None


def changed_since_loaded(sent: dict, loaded: dict, now: dict) -> tuple:
    """R17 for a form that sends every field (v2's settings cards): ``(changed, moved)``, each
    value as the form draws it. A field still as the form loaded it is one the person did not
    change: never written, so another person's change to it stands. A changed field whose
    value moved since the form loaded it is in ``moved`` (``{key: (as loaded, now)}``), which
    the save refuses, naming both (`moved_words`)."""
    changed = {k: v for k, v in sent.items() if k not in loaded or loaded[k] != v}
    return changed, moved_since(changed, loaded, now)


#: A network's field drawn from somewhere other than its own value (`list_settings.resolve`'s
#: origins), said as what it was: never "it was '30'" for a field that held nothing (C1049).
_DRAWN_FROM = {"inherited from Default": "unset here ({value} from Default)"}


def _as_drawn(value, origin: str) -> str:
    """*value* as the form drew it, with where it came from when it was not set there: a
    value set here as itself, an inherited one as Default's, any other unset one as its
    default (C1049: "unset (30 by default)")."""
    if not origin or origin == "set here":
        return repr(value)
    if origin in _DRAWN_FROM:
        return _DRAWN_FROM[origin].format(value=repr(value))
    return f"unset ({value!r} by default)" if value not in (None, "") else "unset"


def moved_words(moved: dict, origins=None) -> list:
    """One refusal per moved key, naming both values (a refusal names both operands).
    *origins* (``{key: (origin as drawn, origin now)}``, `list_settings.resolve`'s words), where
    the form said them, says an unset value as unset with its default, never as a value a
    person set (C1049)."""
    origins = origins or {}
    return [f"{key}: not saved, because it changed after you opened Settings: it was "
            f"{_as_drawn(was, (origins.get(key) or ('', ''))[0])} when you opened it and is "
            f"{_as_drawn(now, (origins.get(key) or ('', ''))[1])} now. Reopen Settings to see it"
            for key, (was, now) in sorted(moved.items())]


def write_settings(updates: dict, actor: str = "") -> dict:
    """Apply *updates* to ``user_settings.json``. **One write path.**

    Every write to that file went through `save_user_settings()` directly,
    from several places, each passing whatever dict it had built. A key with a
    typo, a key from an older build, or a key nobody ever declared was stored
    exactly like a real one — and then read back by nothing, for ever, while
    looking in the file like configuration.

    **A key not in :data:`DEFAULTS` is refused, not stored.** Silently keeping
    it is what makes an unread setting indistinguishable from a read one, and
    the whole of 3.2 is about that distinction. The refusal names the key, so
    a caller that meant something real finds out immediately rather than
    wondering why its setting does nothing.

    Values are validated against :data:`SCHEMA` before anything is written, so
    a rejected update leaves the file untouched rather than half-applied.

    Returns ``{"ok", "error", "written", "refused"}``.
    """
    if not isinstance(updates, dict):
        return {"ok": False, "error": "updates must be a mapping",
                "written": [], "refused": []}
    # Never the AI's (its engineer role, `identity.AI_NEVER`): a setting the AI's own identity
    # writes, as the actor named or the identity acting now, is refused naming each setting.
    from modules import identity
    why = identity.ai_refusal(
        ("the setting " if len(updates) == 1 else "the settings ")
        + ", ".join(sorted(map(str, updates))), actor=actor)
    if why:
        log.warning("settings: refused an AI write of %s", ",".join(sorted(map(str, updates))))
        return {"ok": False, "error": why, "written": [], "refused": sorted(map(str, updates))}

    refused = [k for k in updates if k not in DEFAULTS]
    if refused:
        return {"ok": False,
                "error": ("not a known setting: " + ", ".join(sorted(refused))
                          + ". Declare it in settings_schema.DEFAULTS first — "
                            "a setting the schema does not know cannot be "
                            "validated, migrated or reported."),
                "written": [], "refused": sorted(refused)}

    with settings_lock():       # read-modify-write (C20)
        settings = load_user_settings()
        merged = dict(settings)
        merged.update(updates)

        ok, why = validate(merged)
        if not ok:
            return {"ok": False, "error": f"invalid settings: {why}",
                    "written": [], "refused": []}

        save_user_settings(merged)
    if actor:
        # Names and keys, never values: this line goes to the app log.
        log.info("settings: %s wrote %s", actor, ",".join(sorted(updates)))
    return {"ok": True, "error": "", "written": sorted(updates), "refused": []}


def origin_of(key: str) -> str:
    """``"file"`` or ``"default"`` — whether *key* is recorded or inherited."""
    try:
        return "file" if has_setting(key) else "default"
    except Exception:                          # noqa: BLE001
        log.error("settings: could not read stored settings for '%s'", key)
        return "unknown"


def ratify(key: str, actor: str) -> dict:
    """Record the value already in force, as a decision, with an actor.

    **Ratify, never change.** It writes `get_setting(key)` — the value that is
    already applying — so the act cannot alter behaviour. That is what lets a
    read-only panel offer it: a browser session cannot use this to lower a
    gate, because the only value it can write is the one already in effect.

    It exists because `migrate()` deliberately does **not** seed defaults. An
    unwritten key means *nobody decided*, which is worth knowing and is
    destroyed by writing it. So writing has to mean something, and it means
    somebody looked at the effective value and said yes.

    Three states result, and they carry different information:

    * **defaulted** — absent from the file; nobody has considered it
    * **ratified** — present and equal to the default; somebody agreed
    * **chosen** — present and different from the default; somebody decided
      otherwise

    *actor* is required. A ratification with nobody behind it is a seeded
    default wearing a better name, which is the thing this avoids.
    """
    if not actor:
        return {"ok": False, "error": "ratifying a setting requires an actor"}
    if key not in DEFAULTS:
        return {"ok": False, "error": f"not a known setting: {key}"}
    if origin_of(key) == "file":
        return {"ok": True, "error": "", "already": True,
                "key": key, "origin": "file"}

    result = write_settings({key: get_setting(key)}, actor=actor)
    if not result["ok"]:
        return result
    return {"ok": True, "error": "", "already": False,
            "key": key, "origin": "file"}


def _is_empty(value) -> bool:
    return value in ("", None, [], {})


def not_applicable() -> dict:
    """``{key: {"by", "at", "reason"}}``: settings declared not applicable here."""
    return dict(get_setting("settings_not_applicable") or {})


def declare_not_applicable(key: str, actor: str, reason: str) -> dict:
    """Record that *key* has nothing to name on this host (register C31).

    `yang_push_script` was empty, and the script it names was dead: nothing
    ran it and its credential was one no device accepts. Setting the key would
    make job health read `ok` for a script that cannot work, and leaving it
    empty reported "somebody forgot", which was not true either. This is the
    third answer: *nothing to set*, with who decided and why.

    Refused:
    - with no actor or no reason: a declaration nobody made, or nobody can
      evaluate, is a silenced check;
    - for a key whose default is not empty: "nothing to set" means something
      only where empty is the unset state;
    - for a key that is SET now: a value and a declaration that it has none
      would contradict each other. Clear the value first.
    """
    reason = (reason or "").strip()
    if not actor:
        return {"ok": False, "error": "a declaration requires an actor"}
    if not reason:
        return {"ok": False, "error": ("a declaration requires a reason: the next "
                                       "reader has to be able to tell a decision "
                                       "from a stale one")}
    if key not in DEFAULTS or key == "settings_not_applicable":
        return {"ok": False, "error": f"not a known setting: {key}"}
    if not _is_empty(DEFAULTS[key]):
        return {"ok": False, "error": (f"{key} has a non-empty default, so it is "
                                       "never unset; there is nothing to declare")}
    import time
    with settings_lock():       # read-modify-write (C20)
        if not _is_empty(get_setting(key)):
            return {"ok": False, "error": (
                f"{key} is SET on this host. Clear it first: a value and a "
                "declaration that it has none would contradict each other")}
        current = not_applicable()
        current[key] = {"by": actor, "reason": reason,
                        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        result = write_settings({"settings_not_applicable": current}, actor=actor)
    return result if not result["ok"] else {"ok": True, "error": "", "key": key,
                                            "declared": current[key]}


def withdraw_not_applicable(key: str, actor: str) -> dict:
    """Remove a declaration: the setting is expected to be set again."""
    if not actor:
        return {"ok": False, "error": "withdrawing a declaration requires an actor"}
    with settings_lock():
        current = not_applicable()
        if key not in current:
            return {"ok": False, "error": f"{key} is not declared not applicable"}
        del current[key]
        result = write_settings({"settings_not_applicable": current}, actor=actor)
    return result if not result["ok"] else {"ok": True, "error": "", "key": key}
