"""The action controls in the v2 templates, and the "How does this work?" link beside each
(NSOT_GUI_BRIEF 10b). Shared by tests/test_manual.py; not a test module.

The POPULATION is every control a person presses to start something: a button or link styled
as a button (class token ``btn``), a menu row (``role="menuitem"``), and a link whose words end
in an ellipsis (the convention for "opens an operation"). Each is either an OPERATION, marked
``data-op="<manual page>"`` and followed directly by ``{{ how('<that page>', ...) }}``, or a
named non-operation in ``NOT_AN_OPERATION`` with why. A new control is neither until declared,
so it fails the check rather than shipping without its link.
"""

import re

from tests.manual_controls import _ATTRS

#: An opening tag read whole by tests/manual_controls.py's `_ATTRS` (a quoted value whole), so
#: an Alpine ``() => x`` in an attribute never ends the tag at its ">" (C2146).
_OPEN = re.compile(r"<(button|a)\b" + _ATTRS + ">", re.S)
_JINJA = re.compile(r"\{[{%#].*?[}%#]\}", re.S)
_HOW = re.compile(r"\{\{\s*how\(\s*(?:'([a-z0-9-]+)'|([a-z_]+))")


def _attr(attrs: str, name: str) -> str:
    m = re.search(rf'\b{name}="([^"]*)"', attrs)
    return m.group(1) if m else ""


def controls(text: str) -> list:
    """``[{"tag", "label", "op", "after", "classes"}]`` for every control in the population.
    *after* is the template text right after the control's closing tag, *after_at* where it
    starts (past any space)."""
    out = []
    for m in _OPEN.finditer(text):
        tag, attrs = m.group(1), m.group(2)
        close = text.find(f"</{tag}>", m.end())
        if close < 0:
            continue
        inner = text[m.end():close]
        # A control busy on itself carries its idle and busy words (`op-idle`, `op-busy`): its
        # name is the idle one (C602: "Earlier" read "Earlier Moving…").
        inner = re.sub(r'<span class="op-busy">.*?</span>', " ", inner, flags=re.S)
        label = " ".join(re.sub(r"<[^>]+>", " ", _JINJA.sub(" ", inner)).split())
        classes = _attr(attrs, "class").split()
        member = ("btn" in classes or 'role="menuitem"' in attrs
                  or (tag == "a" and label.endswith("…")))
        if not member:
            continue
        tail = close + len(tag) + 3
        raw = text[tail:tail + 200]
        out.append({"tag": tag, "label": label or _attr(attrs, "aria-label") or " ".join(classes),
                    "op": _attr(attrs, "data-op"), "after": raw.lstrip(),
                    "classes": classes, "at": m.start(),
                    "after_at": tail + len(raw) - len(raw.lstrip())})
    return out


def how_calls(text: str) -> list:
    """Every ``how(...)`` call's literal page (a variable page is checked through its loop)."""
    return [m.group(1) for m in _HOW.finditer(text) if m.group(1)]


_HOW_LIST = re.compile(r"\{\{\s*how\(\s*\[([^\]]*)\]")


def how_pages(text: str) -> list:
    """Every literal page a ``how(...)`` call names: one page, or each of a card's list
    (C4738, "One per card": ``how(['deploy', 'persist'])``)."""
    listed = [p for m in _HOW_LIST.finditer(text)
              for p in re.findall(r"'([a-z0-9-]+)(?:#[a-z0-9-]+)?'", m.group(1))]
    return how_calls(text) + listed


#: The templates whose rows are named by their list's one head link, drawn from the rows
#: themselves (`data_ops` over the drawn list; board how-per-card's C): no row carries its own.
LIST_HEAD = {"_attention.html"}


#: Where a card opens: an op card's section or a card's element (never its `card-head`), or a
#: modal's body (`{% call modal(…) %}`: the page behind a modal is inert, so a modal is a card
#: of its own and keeps its link, C3547).
_CARD_OPEN = re.compile(r"<(?:section|div|article|details)\b[^>]*class=\"[^\"]*\b(?:card|op-card)"
                        r"(?![\w-])|\{%-?\s*call\s+modal\(")
_MACRO = re.compile(r"\{%-?\s*macro\b.*?\{%-?\s*endmacro\s*-?%\}", re.S)


def card_of(text: str, at: int) -> str:
    """The template text of the card holding position *at*: from the last card opening before
    it to the next one (or the file's ends)."""
    opens = [m.start() for m in _CARD_OPEN.finditer(text)]
    start = max((o for o in opens if o <= at), default=0)
    end = min((o for o in opens if o > at), default=len(text))
    return text[start:end]


def in_header(text: str, at: int) -> bool:
    """Whether position *at* is on a card's header line (its actions, where the card's one
    link follows its last control)."""
    start = text.rfind("\n", 0, at) + 1
    end = text.find("\n", at)
    return bool(_HEADER_LINE.search(text[start:end if end >= 0 else len(text)]))


_ANY_HOW = re.compile(r"\{\{\s*how\(")
_HEADER_LINE = re.compile(r"class=\"[^\"]*\b(?:op-hd-actions|card-head|ie-hd)\b")


_BLOCK_TAG = re.compile(r"\{%-?\s*(\w+)([^%]*?)-?%\}")
_OPENS = {"if", "for", "macro", "call", "filter", "with", "block", "raw"}
_CLOSES = {"endif", "endfor", "endmacro", "endcall", "endfilter", "endwith", "endblock",
           "endraw", "endset"}


def block_stack(text: str, at: int) -> tuple:
    """The Jinja blocks open at position *at*, outermost first, each as (where its block
    began, where its branch began: an ``elif`` or ``else`` is a new branch of the same block):
    a link is drawn whenever a control is when the link's stack is a prefix of the control's."""
    stack = []
    for m in _BLOCK_TAG.finditer(text, 0, at):
        word, rest = m.group(1), m.group(2)
        if word in _OPENS or (word == "set" and "=" not in rest):
            stack.append((m.start(), m.start()))
        elif word in _CLOSES:
            if stack:
                stack.pop()
        elif word in ("elif", "else"):
            if stack:
                stack[-1] = (stack[-1][0], m.start())
    return tuple(stack)


def exclusive(one: tuple, other: tuple) -> bool:
    """Whether two block stacks are never drawn together: they part in two branches of one
    block (an ``{% if %}``'s and its ``{% else %}``'s), not in two blocks side by side."""
    for a, b in zip(one, other):
        if a != b:
            return a[0] == b[0]
    return False


def drawn_with_another(text: str, at: int) -> bool:
    """Whether the how() call at *at* shares its card with another call that can be drawn with
    it (C4738, one per card: a card whose states are branches draws one link in each)."""
    opens = [m.start() for m in _CARD_OPEN.finditer(text)]
    start = max((o for o in opens if o <= at), default=0)
    end = min((o for o in opens if o > at), default=len(text))
    mine = block_stack(text, at)
    return any(m.start() != at and not exclusive(mine, block_stack(text, m.start()))
               for m in _ANY_HOW.finditer(text, start, end))


def named_when_drawn(text: str, at: int, op: str) -> bool:
    """Whether a how() link in the card holding position *at* names *op* and is drawn whenever
    the control at *at* is (C4738: a card's one link kept in one branch of an ``{% if %}``
    leaves the other branch's control unnamed)."""
    opens = [m.start() for m in _CARD_OPEN.finditer(text)]
    start = max((o for o in opens if o <= at), default=0)
    end = min((o for o in opens if o > at), default=len(text))
    mine = block_stack(text, at)
    stacks = set()
    for m in _ANY_HOW.finditer(text, start, end):
        call = text[m.start():text.find("}}", m.start()) + 2]
        if op not in how_pages(call):
            continue
        theirs = block_stack(text, m.start())
        if mine[:len(theirs)] == theirs:
            return True
        stacks.add(theirs)
    # A link in every branch of one block that has an ``{% else %}`` (a card's header drawn
    # one way folded and another way open) is drawn whenever anything beside the block is.
    for theirs in stacks:
        outer, (root, _branch) = theirs[:-1], theirs[-1]
        if mine[:len(outer)] != outer:
            continue
        starts, has_else = _branches(text, root)
        if has_else and all(outer + ((root, b),) in stacks for b in starts):
            return True
    return False


def _branches(text: str, root: int) -> tuple:
    """The branch starts of the block opened at *root* (its opening, each ``elif`` and
    ``else`` at its own depth), and whether it has an ``else``."""
    starts, depth, has_else = [root], 0, False
    for m in _BLOCK_TAG.finditer(text, root):
        word, rest = m.group(1), m.group(2)
        if word in _OPENS or (word == "set" and "=" not in rest):
            depth += 1
        elif word in _CLOSES:
            depth -= 1
            if depth == 0:
                break
        elif word in ("elif", "else") and depth == 1:
            starts.append(m.start())
            has_else = has_else or word == "else"
    return starts, has_else


def in_macro(text: str, at: int) -> bool:
    """Whether position *at* is inside a ``{% macro %}`` definition."""
    return any(m.start() <= at < m.end() for m in _MACRO.finditer(text))


#: The templates drawn "One per card" (the operator, 2027-01-01; C4738; board how-per-card):
#: no "How does this work?" beside a control; the card's one link, in its header, names every
#: operation its controls start. The rest still link each control, until each is converted.
PER_CARD = {
    "_ai_spend.html", "_oob_onboard.html",
    "_adopt.html", "_console_offer.html", "_drift_detail.html", "_history_remote.html",
    "_install_platforms_preview.html", "_intent_layers.html", "_interface_form.html",
    "_local_account.html", "_network_create.html", "_network_delete.html", "_network_source.html",
    "_onboard_add.html", "_records_stores.html", "_remote_setup.html", "_sdn_analyse.html",
    "_sdn_app_deploy.html", "_sdn_app_draft.html", "_sdn_policies.html", "_sdn_policy_answer.html",
    "_sdn_switches.html", "_sdn_view.html",
    "_apply_job.html", "_reapply_preview.html", "_approval_rights.html", "_netbox.html",
    "_save.html", "_fix_how.html", "_settings_ai_bg.html", "_coverage.html", "ip_sla.html",
    "_credential_profiles.html", "_onboard_pending.html", "_dhcp_view.html", "_netbox_job.html",
    "_sdn_responses.html", "_settings_card.html",
    # One link a card as they stood (checked by the same rule, 2027-01-01):
    "_ack_withdraw.html", "_ai_feedback_review.html", "_alert_backfill.html",
    "_alert_history.html", "_apply_preview.html", "_ask_check.html", "_assistant_panel.html",
    "_assistant_place.html", "_attention_ack.html", "_attention_recheck.html",
    "_change_record.html", "_console_kick.html", "_console_server_op.html",
    "_coverage_deploy_preview.html", "_device_accounts.html", "_diag_inflight.html",
    "_diag_log.html", "_diag_redaction.html", "_explain_ask.html", "_fix_form.html",
    "_fix_run.html", "_heal_halt.html", "_heal_preview.html", "_heal_resume.html",
    "_heal_run.html", "_history_ask_logs.html", "_history_ask_words.html",
    "_history_export.html", "_in_progress.html", "_in_progress_panel.html",
    "_install_access.html", "_install_card_replace.html", "_installation.html",
    "_intent_check.html", "_line_shapes.html", "_lp_card.html", "_monitored_by.html",
    "_onboard_discovered.html", "_onboard_run.html", "_prerequisite_offer.html",
    "_read_account_fleet.html", "_records_db_replace.html", "_sc_pick.html", "_sc_result.html",
    "_sc_run.html", "_sdn_hosts.html", "_sdn_of_config.html", "_sdn_of_template.html",
    "_settings_ai_audit.html", "_settings_ai_caps.html", "_settings_ai_on.html",
    "_settings_mode.html", "_settings_switch.html", "_template_check.html",
    "_template_coverage.html", "_template_edit.html", "_time_zone.html", "_timeline.html",
    "_update_return.html", "device.html", "fix.html", "fixes.html", "heartbeat.html",
    "oob_run.html", "retired.html", "templates.html", "update.html",
    "_deploy.html", "_capture.html", "_actions_menu.html", "_reload.html", "_restore.html",
    "_template_op.html", "_restore_intent.html", "_ai_classes.html", "_breakglass_check.html",
    "_breakglass_done.html", "_breakglass_drill.html", "_breakglass_export.html",
    "_breakglass_record.html", "_code_repo.html", "_console_ztp.html",
    "_credential_read_account.html", "_declare_drill.html", "_decline.html",
    "_dhcp_exclusion.html", "_dhcp_lease.html", "_dhcp_reserve.html", "_dhcp_subnet.html",
    "_diagnose.html", "_drift_check.html", "_fleet_plan.html", "_history_body.html",
    "_intent_edit.html", "_interfaces.html", "_persist.html", "_planned_restart.html",
    "_privileged.html", "_profile_op.html", "_rekey.html", "_retire.html", "_retry.html",
    "_revert.html", "_rotate.html", "_saved_actions_device.html", "_sdn_settings.html",
    "_seed.html", "_template_bindings.html", "_ai_feedback_detail.html", "_ai_feedback.html",
    "_assistant_act.html", "_console_servers.html", "_control_strip.html", "_devices.html",
    "devices.html", "_diag_drift.html", "_display_names.html", "_evidence_pack.html",
    "_heal_mark.html", "_heal_proposal.html", "_inc_noise.html", "_install_card.html",
    "_install_platforms.html", "_intent_secrets.html", "_intent_words.html", "netbox.html",
    "_notify.html", "_notify_relay.html", "_overview.html", "_plan_card.html",
    "_profile_table.html", "_read_account_coverage.html", "_records_db_card.html",
    "_sdn_analyse_tools.html", "_sdn_app_publish.html", "_sdn_apps.html", "_sdn_flow_form.html",
    "_sdn_op.html", "_sdn_snapshots.html", "_settings_ai_troubleshoot.html",
    "_templates_table.html", "_update.html",
}


#: (template, the control's label) -> why it starts no operation.
NOT_AN_OPERATION = {
    ("_intent.html", "Discard"): "sets the changes tray's fields back to what committed intent "
                                 "holds, in the browser; nothing is sent or changed",
    ("_fleet.html", "Dashboard"): "chooses which dashboard to draw",
    ("_monitoring.html", "Dashboard"): "chooses which dashboard to draw",
    ("_macros.html", "Apply"): "applies a time range to the charts (range_controls)",
    # C4459 (board history-revise): Export is a button that opens Activity's Export page.
    ("_history_body.html", "Export"): "opens Activity's Export page, a read of the records "
                                      "Activity draws; nothing is written",
    ("_logs_tail.html", "Show"): "applies the live tail's filters to the stored window, a read",
    ("_alert_evidence.html", "Show"): "narrows Monitoring › Alerts' cards to a rule, device or "
                                      "label, a read of the stored alerts and packs",
    ("_alert_history.html", "Show"): "narrows Monitoring › Alerts › History to words, a rule, a "
                                     "device and a time, a read of the alert history",
    ("_alert_history.html", "Explain"): "drawn disabled beside Build evidence on a past alert "
                                        "with no pack (Explain reads a pack); the pack Build "
                                        "evidence draws carries the live one, linked",
    ("_evidence_pack.html", "Show it"): "opens the other kept pack of the same alert (the one "
                                        "built again, or the one it was built from) in the "
                                        "card, a read of the pack record (C1862)",
    ("devices.html", "Discovered devices"): "opens Onboard devices › Discovered, a page of its own",
    # Troubleshooting › Incidents (board T; provisional, operator review pending).
    ("incidents.html", "Show"): "narrows the incidents list to words and a device, a read of "
                                "the network's heal stores",
    ("_onboard_discovered.html", "Search"): "narrows the discovered devices to a MAC, client-id "
                                            "or hostname, a read of the reader's stored value",
    ("heartbeat.html", "Copy"): "copies the host step's command to the clipboard",
    ("_attention.html", "Copy"): "copies a row's command to the clipboard",
    ("_attention.html", "Open"): "navigates to the device page",
    ("_attention.html", "Open…"): "navigates to the screen the row names",
    ("_attention.html", "Open on GitHub"): "opens the CI run a row names, on GitHub, a read (C418)",
    ("_attention.html", "Open (likely cause)"): ("opens the device a can't-fix names as its "
                                                  "likeliest cause, labelled a hypothesis, a "
                                                  "read (C2817)"),
    # C3495: the row's Acknowledge… form, moved unchanged into its own file (the incident page
    # draws it too); its two controls' entries moved with it.
    ("_attention_ack.html", "Acknowledge…"): "opens the reason field; the Acknowledge beside it carries the link",
    ("_attention_ack.html", "Cancel"): "closes the reason field, recording nothing",
    # C3545: a proposal's and a re-subscribe's card, each in its modal.
    ("_attention.html", "Close"): "closes the card's modal; whatever its card answered stays "
                                  "recorded, and nothing else is sent",
    # The GUI review's item 10 (C3457): a group of alike rows opens to its members, each with
    # its own action and its own How does this work?.
    ("_attention.html", "Open the list"): "opens a group of alike items to its list, a read",
    ("_ai_classes.html", "Cancel"): "draws What AI may send again without the reason: device "
                                    "state stays off, nothing was written (H28)",
    ("_credential_read_account.html", "Cancel"): "draws the Read-only account card again "
                                                 "without the form: nothing was saved (H28)",
    # Board R: the read-only account on the devices (Credentials › Profiles).
    ("_read_account_coverage.html", "Search"): "narrows the coverage's groups to the devices "
                                               "matching the search and filters; reads only",
    # C4470 (board prerequisite-offer): the offer's, its plan's and its refusal's Cancel.
    ("_prerequisite_offer.html", "Cancel"): "closes the offer to configure what a refused "
                                            "command needs: nothing is written or sent",
    # C534 (known noise): the classification's modal.
    ("_inc_noise.html", "Cancel"): "closes the classification's reason: nothing is recorded",
    ("_read_account_op.html", "Cancel"): "closes Add's or the rollout's card: nothing was "
                                         "written or sent",
    ("_read_account_op.html", "Back"): "draws Add's ticks again; the preview wrote nothing",
    ("_read_account_op.html", "All not yet ( )"): "ticks every device that can take the "
                                                  "account; writes nothing",
    ("_read_account_op.html", "Every device of"): "ticks a network's devices that can take "
                                                  "the account; writes nothing",
    ("_read_account_op.html", "Every device"): "ticks a platform's devices that can take the "
                                               "account; writes nothing",
    ("_read_account_op.html", "Clear"): "unticks every device; writes nothing",
    ("_dhcp_reserve.html", "Cancel"): "puts the Reservations tab back, writing nothing",
    # C3455: AI troubleshooting's choices open modals (`_modal.html`); each closes by its own
    # button or Escape, the opener given the focus back.
    # The operator's R2 (2026-11-14): Cancel and Retry with more information are gone; Modify…
    # and Deny… open their modals as Hand over… does.
    ("_fixit_section.html", "Cancel"): "closes Modify's or Hand over's modal: nothing was "
                                       "asked, kept or sent, and what was typed stays for when "
                                       "it is opened again",
    ("_fixit_section.html", "Keep the plan"): "closes Deny's confirm: nothing was recorded",
    ("_sdn_settings.html", "Cancel"): "draws the SDN controllers card again (leaving Edit or "
                                      "Remove…), writing nothing",
    # Board H's Self-healing tab and Notifications (H9).
    ("_heal.html", "Cancel"): "closes Stop self-healing everywhere…'s modal (C3158): nothing "
                              "was stopped, and the why typed stays for when it is opened again",
    ("_heal_resume.html", "Cancel"): "closes Resume self-healing…'s modal (C3158): nothing was "
                                     "resumed",
    # C3158: each change is a modal (`_modal.html`), closed by its Cancel or Escape.
    ("_heal_change.html", "Cancel"): "closes the change's modal, the mode's dropdown back on "
                                     "the mode in force: nothing was saved, and what was "
                                     "chosen stays for when it is opened again",
    ("_notify_relay.html", "Cancel"): "draws the Email relay card again without the password's "
                                      "field or Test send to…: nothing was stored or sent",
    ("_notify.html", "Cancel"): "opens Notifications again without the form: nothing was added "
                                "or changed",
    ("_notify.html", "Keep it"): "opens Notifications again without the removal's question: "
                                 "nothing was removed",
    ("_sdn_view.html", "Edit connection"): "opens Settings › Integrations, where the "
                                           "connection is changed: a page of its own",
    ("_sdn_view.html", "Show"): "narrows SDN › Flows to words and the controller's own flows, "
                                "a read of the SDN reader's stored value",
    ("_sdn_responses.html", "Show"): "narrows SDN › Responses' incidents to words and a "
                                     "severity (C1999), a read of the response store",
    ("_sdn_view.html", "Reload"): "loads the SDN tab again (a link to its own page, Flows' "
                                  "filter kept), offered by the note that says the page is not "
                                  "current (C2003): a read",
    ("_sdn_responses.html", "Download JSON"): "saves what each switch shows as JSON, a read of "
                                              "the SDN reader's stored value (C1995)",
    ("_sdn_log.html", "Download log"): "saves one run of the loop's log as text, a read of the "
                                       "log the Responses tab draws (C1971)",
    ("_sdn_analyse.html", "Download the sheet"): "saves the planted-issue sheet as Markdown, a "
                                                 "read of the sheet SDN › Flows draws (Lab 9 B1)",
    # C3001: a snapshot's id is what Analyse and the evaluation are given.
    ("_sdn_analyse.html", "Copy"): "copies the latest snapshot's id to the clipboard",
    ("_sdn_snapshots.html", "Copy"): "copies a kept snapshot's id to the clipboard",
    # Lab 9 B5, History › Export (board lab9-sdn H): reads of the records History draws.
    ("_history_export.html", "Show"): "draws the two logs' counts for the network and days "
                                      "chosen, a read of the records History draws",
    ("_history_export.html", "Download CSV"): "saves one log for the range as CSV, a read of "
                                              "the records History draws; nothing is written",
    ("_history_export.html", "Download JSON"): "saves one log for the range as JSON, a read "
                                               "of the records History draws; nothing is "
                                               "written",
    # C2777, SDN › Apps' NSOT export card (board nsot-export): links that draw the card again.
    ("_sdn_export.html", "Close"): "draws the NSOT export card at rest again, a read of the "
                                   "committed export; nothing is committed",
    ("_sdn_export.html", "Cancel"): "leaves the preview by drawing the card at rest again; "
                                    "nothing is committed",
    # C2973, SDN › Apps' Hosts found card: links that draw the card again or navigate.
    ("_sdn_hosts.html", "btn"): ("Close or Cancel (one macro): draws the card at rest again, a "
                                 "read of the stored comparison; nothing is written"),
    ("_sdn_hosts.html", "Export from NetBox next"): (
        "opens SDN › Apps at the NSOT export card, whose own button reads NetBox; a read"),
    # C2904 (board lab9-sdn B), SDN › Apps' DHCP steering: links that draw the card again.
    ("_sdn_dhcp.html", "btn"): ("Close or Cancel (one macro): draws the card at rest again, a "
                                "read of the export and the flow intent; nothing is sent"),
    ("_sdn_dhcp.html", "Edit settings…"): ("draws the choice of edge switches in the card's "
                                           "place, a read; its Preview… is the operation"),
    # The operator's decision of 2026-11-10 (board authoring-from-words F), SDN › Apps' Add an
    # app as a Draft…: links that draw the card again or navigate.
    ("_sdn_app_draft.html", "btn"): ("Cancel or Close (one macro): draws the control at rest "
                                     "again, a read of the setting; nothing is added"),
    ("_sdn_app_draft.html", "Open 's page"): ("opens the new app's page on SDN › Apps, where "
                                              "its Draft row offers Run its tests, a read"),
    ("_sdn_app_draft.html", "Open the Code repository's card"): (
        "opens Settings › the network › Network at the Code repository card, where Fetch now "
        "is, a read"),
    # P6, SDN › Apps (board controller-app-deploy): links that navigate or save a record.
    ("_sdn_app_deploy.html", "Back to Apps"): "opens SDN › Apps again, a read; nothing is sent",
    # SDN › Switches (Lab 9 Objective 2, C2902; board lab9-sdn artboard A).
    ("_sdn_switches.html", "Reload"): "loads SDN › Switches again (a link to its own page, the "
                                      "stale note's), a read",
    # SDN › Policies (Lab 9 Objective B2; board lab9-sdn artboard E).
    ("_sdn_policies.html", "Reload"): "loads SDN › Policies again (a link to its own page, the "
                                      "stale note's), a read",
    ("_sdn_switches.html", "Search"): "narrows the switches to a name, DPID or address and the "
                                      "state and platform chosen, a read",
    ("_sdn_of_config.html", "btn btn-small"): "Cancel or Back to Switches: draws the card's slot "
                                              "empty again, a read; nothing is sent",
    ("_sdn_of_config.html", "Export from NetBox…"): "opens SDN › Apps' NSOT export card, where "
                                                    "the export operation has its own link",
    ("_fleet_run.html", "Open the record"): "opens History on the run's commit, a read",
    ("_sdn_of_config.html", "Open the record"): "opens History's SDN records, a read",
    ("_sdn_of_template.html", "btn"): "Cancel or Close: draws the templates card's slot empty "
                                      "again, a read; nothing is committed",
    ("_sdn_app_deploy.html", "Cancel"): "leaves the plan by opening SDN › Apps again; nothing "
                                        "is sent",
    ("_sdn_app_deploy.html", "Preview again"): "opens SDN › Apps, where a deploy is previewed "
                                               "again from its own control (which carries the "
                                               "link)",
    ("_sdn_app_deploy.html", "Open the receipt"): "opens the deploy's receipt on SDN › Apps, a "
                                                  "read of the receipt store",
    ("_sdn_app_deploy.html", "Open its Needs attention row"): "opens Needs attention, where the "
                                                              "deploy's row is, a read",
    ("_sdn_apps.html", "Download the receipt (JSON)"): "saves the receipt as JSON, a read of "
                                                       "the receipt store, masked",
    ("_sdn_apps.html", "Open the controller"): "opens SDN › Apps' controller card, a read",
    ("_intent_words.html", "Discard draft"): "reopens the Configuration tab without the draft, which "
                                             "lived on the page only; nothing was written",
    ("_intent_words.html", "btn btn-small iw-choice"):"answers Mercury's own question (which "
                                                       "interface a reference or a name means) "
                                                       "and continues the same draft; Draft the "
                                                       "change in the row carries the link",
    ("_intent_words.html", "Continue"): "answers Mercury's own question with the field's value "
                                        "(an area, a description's text, C1907) and continues "
                                        "the same draft; Draft the change in the row carries "
                                        "the link",
    ("_intent_words.html", "Cancel"): "reopens the Configuration tab without the question: nothing was "
                                      "drafted or sent",
    ("_intent_secrets.html", "Cancel"): "draws the Secret references card again without Set "
                                        "value…: nothing was stored",
    ("_dhcp_reserve.html", "Close"): "puts the Reservations tab back after a change, a read",
    # C2336: Check drift now's card.
    ("_drift_check.html", "Close"): "puts the tab back that the card replaced, a read",
    # Declare a fault drill…'s card (the operator's decision, 2026-11-11).
    ("_declare_drill.html", "Close"): "puts the tab back that the card replaced, a read",
    # Declare a planned restart…'s card (C1361).
    ("_planned_restart.html", "Close"): "puts the tab back that the card replaced, a read",
    # A held device's action drawn as the run that holds it (the operator, 2026-11-11).
    ("_attention.html", "Open the run"): "opens the held device's page, which draws the "
                                         "run's card: a read",
    ("_resubscribe.html", "Open the run"): "opens the held device's page, which draws the "
                                           "run's card: a read",
    # A run's card the device's page reopens (the operator, 2026-11-11: `heal.run_card`).
    ("_heal_run.html", "Close"): "puts the tab back that the heal's card replaced, a read",
    ("_resubscribe.html", "Close"): "puts the tab back that the run's card replaced, a read",
    # H16: Diagnose…'s card.
    ("_diagnose.html", "btn"): "Cancel or Close: puts back the tab the card replaced, a read",
    ("_dhcp_subnet.html", "Cancel"): "puts the Subnets tab back, writing nothing",
    ("_dhcp_subnet.html", "Close"): "puts the Subnets tab back after a change, a read",
    ("_dhcp_exclusion.html", "Cancel"): "puts the Exclusions tab back, writing nothing",
    ("_dhcp_exclusion.html", "Close"): "puts the Exclusions tab back after a change, a read",
    ("_dhcp_lease.html", "Cancel"): "puts the Leases tab back, releasing nothing",
    ("_dhcp_lease.html", "Close"): "puts the Leases tab back after a release, a read",
    ("_decline.html", "Cancel"): "closes the decline card, committing nothing",
    ("_decline.html", "Close"): "closes the decline card after its answer, a read",
    ("_macros.html", "btn btn-small"): "Check again: re-reads origin and CI now, a read",
    ("_apply_job.html", "Check now"): "re-reads the job's progress: a read",
    ("_breakglass_drill.html", "Copy"): "copies the drill's command to the clipboard",
    ("_breakglass_check.html", "Close"): "closes the check, opening nothing",
    ("_breakglass_done.html", "Close"): "puts back the record's card, recording nothing",
    ("_breakglass_export.html", "Cancel"): "closes the export, building nothing",
    ("_records_db_replace.html", "Cancel"): "puts the records database card back, replacing nothing",
    ("_settings_ai_on.html", "Cancel"): "draws Settings › AI's background features again, "
                                        "turning nothing on",
    ("_settings_ai_caps.html", "Cancel"): "draws Settings › AI's background features again, "
                                          "changing no cap",
    ("_install_card_replace.html", "Cancel"): "puts the Installation card back, replacing nothing",
    ("_install_card.html", "Cancel"): "puts the AI card back from the day cap's confirmation, "
                                      "saving nothing",
    ("_install_platforms_preview.html", "Cancel"): "puts the map cards back, saving nothing",
    ("_records_stores.html", "Cancel"): "puts the record stores back, moving nothing",
    ("_remote_setup.html", "Close"): "closes the remote set-up card, recording nothing",
    ("_netbox_job.html", "Add …"): "opens Add device for the device just planned (C2527), a "
                                   "page whose own controls carry their help",
    ("_netbox_job.html", "Close"): "returns to the NetBox page, a read; a job runs on",
    ("_netbox_removals.html", "Close"): "returns to the NetBox page, a read",
    ("_network_create.html", "Change the name"): "puts the name's form back, creating nothing",
    ("_template_edit.html", "Discard the edit"): "puts the Templates table back, a read; "
                                                 "nothing was written",
    ("_template_edit.html", "Open it again"): "opens the template again on what is committed "
                                              "now, a read",
    ("_template_edit.html", "Close"): "puts the Templates table back, a read",
    ("_reload.html", "btn"): "Cancel or Close: puts back the tab the card replaced, a read",
    ("_restore_intent.html", "btn"): "Cancel or Close: puts back the tab the card replaced, "
                                     "a read",
    ("_keep_device.html", "btn"): "Cancel or Close: puts back the tab the card replaced, a read",
    ("_console_server_op.html", "btn btn-small"): "Cancel or Close: reopens Settings › "
                                                  "Installation › Console servers, writing "
                                                  "nothing",
    ("_reload.html", "Its emergency access backup"): "opens Credentials, where the record is, a read",
    ("_template_bindings.html", "btn"): "Cancel or Close: puts the Templates table back, a read",
    ("_logs_view.html", "Copy the link"): "copies this view's address (the question it carries), "
                                          "a read",
    ("_logs_view.html", "Show"): "redraws the opened device's lines with the filters asked, a read",
    ("_history_metric.html", "Copy the link"): "copies this question's address (its device, "
                                               "interface and range), a read",
    ("_history_metric.html", "Show"): "asks the question again for the device and interface "
                                      "chosen, a read",
    ("_history_views.html", "Ask your own (PromQL or LogQL)…"): "opens Ask your own's metrics "
                                                                "builder (board E3; Code one "
                                                                "click away), a read",
    ("_history_views.html", "Pin"): "pins a saved view for everyone: a link to a read, in "
                                    "Mercury's own store, recorded; no device",
    ("_history_views.html", "Unpin"): "unpins a saved view for everyone, recorded; no device",
    ("_history_views.html", "Remove…"): "asks, in place, whether to remove a saved view; "
                                        "nothing written",
    ("_history_views.html", "Remove"): "removes a saved view: only the link goes, the history "
                                       "it asks is untouched, recorded; no device",
    ("_history_views.html", "Keep"): "keeps the saved view and redraws the list, a read",
    ("_history_save.html", "Save this view…"): "asks a title for the view the page shows, in "
                                               "a modal anchored to it; nothing written",
    ("_heal_mark.html", "Wrong…"): "opens why the dry-run record was wrong, in a modal anchored "
                                   "to it; nothing recorded",
    ("_heal_mark.html", "Cancel"): "closes Wrong…'s modal, marking nothing; the reason typed "
                                   "stays for when it is opened again",
    ("_history_save.html", "Cancel"): "closes the title's modal, saving nothing",
    ("_history_save.html", "Close"): "closes the modal after a save; the view stays saved",
    ("_history_save.html", "Save"): "saves the view the page shows for the network, with its "
                                    "title, recorded; no device",
    ("_history_metric.html", "Run"): "asks your own query (the question's PromQL edited, or Ask "
                                     "your own's PromQL or LogQL), its text in the address, a read",
    # Both Ask your own builders' shared pieces (boards E3 and F3, _history_ask_parts.html).
    ("_history_ask_parts.html", "Ask"): "asks Prometheus (metrics) or Loki (logs) the query the "
                                        "builder formed, a read; nothing is written and nothing "
                                        "reaches a device",
    ("_history_ask_logs.html", "Add"): "adds a device Loki holds lines from to the choices and "
                                       "redraws the query, asking nothing",
    ("_history_ask_logs.html", "Cancel"): "closes a line's Reveal… box, revealing nothing",
    ("_history_ask_parts.html", "Apply"): "applies From… to…'s range to the choices and redraws "
                                          "the query, asking nothing",
    ("_history_ask_parts.html", "Cancel"): "closes From… to…, changing nothing",
    ("_history_ask_parts.html", "Copy the link"): "copies the builder's address (every choice, "
                                                  "asked), a read",
    ("_history_ask_metrics.html", "Add"): "adds a device, an interface or a filter to the "
                                          "metrics builder's choices and redraws the query, "
                                          "asking nothing",
    ("_topology_map.html", "'s Neighbours"): "opens that end's Neighbours tab on its device "
                                             "page, a read",
    ("_credential_profiles.html", "Cancel"): "puts the profiles table back, writing nothing",
    ("_credential_profiles.html", "Close"): "puts the profiles table back after a scheduled "
                                            "rotation run, a read",
    ("_fleet_plan.html", "Add a setting"): "redraws the change's form with one more row, "
                                           "computing nothing",
    ("_adopt.html", "Close"):"returns to Devices, a read; nothing was sent",
    ("_adopt.html", "Open 's page"): "opens the adopted device's page, a read",
    ("_onboard_add.html", "Close"): "returns to Devices, a read; nothing was created",
    ("_onboard_add.html", "Open 's page"): "opens the new device's pending page, a read",
    ("_onboard_add.html", "Add another"): "puts an empty Add device form back, creating nothing",
    ("_onboard_planned.html", "Use"): "fills Add device's form with what NetBox holds of a "
                                      "Planned device, a read; nothing is created",
    ("_onboard_planned.html", "Search"): "narrows NetBox's Planned devices to words, a read of "
                                         "the reader's stored list",
    ("_onboard_add.html", "Change the fields"): "puts the fields back with their values, "
                                                 "creating nothing",
    ("_onboard_pending.html", "btn btn-small"): "Cancel or Close: puts the pending device's "
                                                "actions back at rest, a read",
    ("_onboard_pending.html", "btn btn-small btn-primary"): "opens the verified device's page or "
                                                            "Devices, a read",
    ("_network_create.html", "Open 's settings"): "opens the new network's Settings page, a read",
    ("_network_create.html", "Its devices"): "opens the new network's Devices, a read",
    ("_network_delete.html", "Cancel"): "puts the Delete card back, deleting nothing",
    ("_network_source.html", "Cancel"): "puts the Inventory source card back, changing nothing",
    ("_network_delete.html", "Default's settings"): "opens Default's Settings page, a read",
    ("_history_remote.html", "btn btn-small"): "Set up the remote… / Remote set-up…: opens the "
                                               "set-up card, a read; each act in it carries its link",
    ("_records_stores.html", "Close"): "puts the record stores back after a move's result, a read",
    ("_breakglass_export.html", "Preview it again"): "reads the export's preview again: a read",
    ("_coverage.html", "Clear"): "unticks every device in Coverage's selection, recording nothing",
    ("_apply_preview.html", "Earlier"): "moves a device earlier in the rollout order the confirm carries",
    ("_apply_preview.html", "Later"): "moves a device later in the rollout order the confirm carries",
    ("_apply_preview.html", "Leave out"): "leaves a device out of the rollout the confirm carries",
    ("_coverage_deploy_preview.html", "Earlier"): "moves a device earlier in the order the confirm carries",
    ("_coverage_deploy_preview.html", "Later"): "moves a device later in the order the confirm carries",
    ("_coverage_deploy_preview.html", "Leave out"): "leaves a device out of the deploy the confirm carries",
    ("_coverage_deploy_preview.html", "Back"): "returns to Coverage, sending nothing",
    ("_timeline.html", "Show the change"): "reads one commit's masked change",
    ("_timeline.html", "Show the prompt and the answer"): "reads one AI call's masked prompt "
                                                          "and its answer (15.14)",
    ("_timeline.html", "Load more"): "reads the timeline's next rows older than the last one "
                                     "shown and draws them under it (15.14 part B)",
    ("_history.html", "Go"): "starts a device's History tab at the end of the day chosen, a "
                             "read (15.14 part B)",
    ("_actions_menu.html", "More"): "opens the device's More menu; each row carries its own link",
    ("_devices.html", "Actions"): "opens the Devices selection's actions menu; each row carries "
                                  "its own link (C593, board A)",
    ("_devices.html", "Clear selection"): "unticks every device in the Devices selection, "
                                          "recording nothing",
    ("_save.html", "Back"): "returns to Devices, sending nothing",
    ("_sc_pick.html", "Remove"): "redraws the card without that command row; asks no device",
    ("_sc_pick.html", "Add a command"): "redraws the card with one more command row; asks no device",
    ("_sc_result.html", "Side by side"): ("draws two devices' answers side by side on the run's "
                                          "page, the pair the person chose; reads only the run's record"),
    ("_lp_result.html", "Open 's Logs"): ("opens the device's Logs tab, what Loki holds from it; a "
                                           "read"),
    ("_ask.html", "Compare with the last answer"): ("redraws the card with the lines that "
                                                    "changed since the device's last answer; "
                                                    "reads only the kept runs"),
    ("_capture.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_keep_device.html", "Edit intent…"): ("opens the device's Configuration tab editor on v2 "
                                            "(C2871), whose own actions carry their links"),
    ("_capture.html", "Edit intent…"): ("opens the device's Configuration tab editor on v2 (C569); "
                                        "editing intent has no How it works page of its own"),
    ("_persist.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_rekey.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_privileged.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_rotate.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_deploy.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_restore.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_restore.html", "Choose another moment"): "returns to the moments, a read",
    ("_revert.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_retry.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_seed.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_template_op.html", "btn"): "Cancel and Close: put back the templates table without the card, recording nothing",
    ("_profile_op.html", "btn"): "Cancel and Close: put back the profile table without the card, recording nothing",
    ("_profile_op.html", "the version held by"): (
        "Use (or Using) the version held by <devices> (C1269): previews the proposal again with "
        "that version of the section chosen, a read; the commit beside it, which carries the "
        "link, records the choice"),
    ("_seed.html", "Open the Configuration tab"): "opens the device's Configuration tab to read what was committed, a read",
    ("_seed.html", "Show what was committed"): (
        "opens the intent commit's masked change in place (C1157), by History's own commit "
        "window, a read"),
    ("_retire.html", "btn"): "Cancel and Close: put back the tab the card replaced, recording nothing",
    ("_onboard_run.html", "btn"): "Close: puts back the tab the kept card replaced, recording nothing",
    ("_retire.html", "Back to Devices"): "opens the Devices list, a read",
    ("retired.html", "Its history (the same timeline, filtered to )"): "opens the History page filtered to the device, a read",
    ("_settings_mode.html", "Cancel"): "puts back the network's mode banner, saving nothing",
    ("_settings_mode.html", "See its settings"): "opens the network's Settings page again, a read",
    ("_settings_switch.html", "Cancel"): "puts back the group's card, saving nothing",
    ("_settings_refused.html", "Read 's settings again"): "opens the network's Settings page again, a read",
    ("_settings_refused.html", "Read the installation's settings again"): "opens Settings › Installation again, a read",
    ("_intent_edit.html", "Discard the edit"): "puts back the read-only Intent card, writing nothing",
    ("_intent_edit.html", "Back to the intent"): "puts back the read-only Intent card, a read",
    ("_apply_job.html", "Started: its progress is below"): (
        "the batch confirm drawn again by its answer (C850, out of band), disabled: it starts "
        "nothing, and the confirm it replaces keeps its link beside it"),
    # C537: the In progress chip's rows open a device's page, which reopens the card (a read).
    ("_in_progress.html", "btn btn-small"): "Open its card, or Open <device>: opens the device's "
                                            "page, where a running operation's card reopens, a read",
    # Board R's 00 (a): a job a page started (the read-only account's rollout, its preview and
    # its probe) opens that page, where its card reopens on the job (a read).
    ("_in_progress.html", "Open its card"): "opens the page a page-level job was started on, "
                                            "where its card reopens on the job, a read",
    ("_in_progress.html", "Open the result"): "opens the device's page on the finished "
                                              "operation's result, kept as opened for the "
                                              "person looking (C3081); no device is touched",
    # C3081 (the operator, 2026-11-12: "add a "Dismiss" on each entry too"): the entry leaves
    # this person's list, kept; the run and its record are untouched.
    ("_in_progress.html", "Dismiss"): "takes a finished entry off the person's own list, kept "
                                      "as dismissed; no device or record is touched",
    # The one-decision out-of-band onboarding: a console run's row opens the run's own page
    # (its live stepper, a read), on the chip's list and on Devices' In progress list.
    ("_in_progress.html", "Open its stepper"): "opens a console run's own page, its live "
                                               "stepper, a read",
    ("_in_progress_panel.html", "Open its stepper"): "opens a console run's own page, its "
                                                     "live stepper, a read",
    ("_in_progress_panel.html", "btn btn-small"): "Open its card, or Open <device>: opens the "
                                                  "device's page, where a running operation's "
                                                  "card reopens, a read",
    ("_in_progress_panel.html", "Open its card"): "opens the page a page-level job was started "
                                                  "on, where its card reopens on the job, a read",
    # The control strip's finished run line (c4948c2c, C3844): the line leaves this person's
    # strip; the run's record stays on each incident and in History.
    ("_control_strip.html", "Dismiss"): "takes the finished run's line off the person's own "
                                        "strip; no device, incident or record is touched",
    # C3839: History's AI call view, the prompt and the answer each copied as they were.
    ("_history_ai_call.html", "Copy"): "copies the call's prompt, or its answer, to the "
                                       "clipboard",
    # Troubleshooting › Fixes and a fix's page (C3849; boards fixes-list, fix-bpdu-guard and
    # fix-manual-controls, approved by the operator 2026-11-16).
    ("fixes.html", "Show"): "narrows the Fixes list to words, a way it runs and saved, built-in "
                            "or deleted, a read of the saved plans and the run records",
    ("_fix_form.html", "Close"): "closes New fix's saved answer, a read; nothing more is saved",
    # Recently cleared (C1319, C2703; board recently-cleared): both forms are GETs of the page.
    ("_attention_cleared.html", "Show"): "narrows Recently cleared to a range, a level and "
                                         "words, or draws the rows open at a moment: a read of "
                                         "Needs attention's record",
    ("_fix_form.html", "Cancel"): "closes New fix's or Edit's form: nothing was saved",
    ("_fix_run.html", "btn btn-small"): "Cancel or Close (one macro): closes Run's card, a read; "
                                        "nothing is sent",
    ("_console_ztp.html", "Open this run's page – the run continues"): (
        "opens the run's own page while it runs (C1595), a read; the run goes on"),
    ("_oob_onboard.html", "Open this run's page – the run continues"): (
        "opens the run's own page while it runs (C1595), a read; the run goes on"),
    ("_oob_onboard.html", "Open 's page – the run continues"): (
        "opens the device's page once Create has made it (C1595), a read; the run goes on"),
    ("_oob_onboard.html", "Open 's page to Verify"): (
        "opens the onboarded device's page, where Verify is its own operation, a read"),
    ("_oob_onboard.html", "Open 's page"): "opens the pending device's page, a read",
    ("_oob_onboard.html", "Change the fields"): "puts back Add device's form with its fields, "
                                                "creating nothing",
    ("oob_run.html", "Open Devices"): "opens Devices, a read",
    ("_intent_check.html", "Write the ticked lines into the document"): (
        "rewrites the editor's document (its unmodeled_ack block); the commit beside it, which "
        "carries the link, writes it"),
    # PHASE8_PLAN 16.11 item 1 (board FB): Was this right? and the review of answers said wrong.
    ("_ai_feedback.html", "No…"): ("opens the short form in place (or, for a viewer who cannot "
                                   "record, is drawn disabled); its Record as wrong, which "
                                   "carries the link, records"),
    ("_ai_feedback_review.html", "Show"): "filters the review's rows by feature and words, a read",
    ("_ai_feedback_review.html", "Older…"): "draws the review's next page of rows, a read",
    ("_ai_feedback_detail.html", "Copy the draft"): ("copies the accepted case draft to the "
                                                     "clipboard, writing nothing"),
    # Board FC4 (PHASE8_PLAN 22.2 (c)): a layer change's plan card.
    ("_fleet_plan.html", "Cancel"): "returns to the layer, planning nothing, a read",
    ("_fleet_plan.html", "Back to shared settings"): "returns to Source of Truth › Intent, a read",
    ("_fleet_plan.html", "Back to"): "returns to the planned layer on Source of Truth › Intent, "
                                     "or to Devices for a selection, a read",
    ("_fleet_plan.html", "Add shared settings…"): "opens the new layer's form (FC2's Add a layer…), "
                                          "planning nothing, a read",
    ("_fleet_run.html", "Leave it paused"): "returns to the layer, sending nothing more, a read",
    ("_fleet_run.html", "Back to shared settings"): "returns to Source of Truth › Intent, a read",
    # Board H artboard E's second row (C2471): a halted network's two ways to read why.
    ("_heal_halt.html", "Edit 's intent…"): ("opens the halted heal's device on its Configuration tab, "
                                             "where its editor is, a read"),
    ("_heal_halt.html", "Open 's History"): ("opens the halted heal's device on its History "
                                             "tab, where the heal's steps are, a read"),
    # PHASE8_PLAN 16.11 item 3 (board CR): a drafted change record, as text.
    ("_change_record.html", "Copy as text"): ("copies the drafted change record to the "
                                              "clipboard, writing nothing"),
    ("_change_record.html", "Download (.md)"): ("saves the drafted change record as text, read "
                                                "from its call, a read"),
    # C2773 (board H, artboards C and K): a self-healing incident's change record, as text.
    ("_timeline.html", "Download the change record (.md)"): (
        "saves a self-healing incident's change record as text, masked, read from the step "
        "log, a read"),
    # C3172 (the operator, 2026-11-12: "Every operation row in History (device and fleet) has
    # "Open the card""): a link to the device's page, which draws the run's card from its
    # record.
    ("_timeline.html", "Open the card"): ("opens the run's card on its device's page, drawn "
                                          "from the run's own record, a read; no device is "
                                          "touched"),
    # C3087: an operation's row opens each step's newest stored read, the reads engine's run.
    ("_timeline.html", "Open the step's last read"): ("opens the read engine's run page of the "
                                                      "step's newest stored read, its masked "
                                                      "answer, a read; no device is touched"),
    # The GUI review's item 2 (C3450): the incident page's one primary button under What to
    # do, the incident's Needs attention item's own action. An action with a card of its own
    # (Review the fix…, Re-subscribe…) is a button that opens it as its modal (C3501), with its
    # how() link; these are the ones that open a page, as the same action does on the item's line.
    ("incident.html", "Close"): "closes the action card's modal (C3501), as Needs attention's "
                                "does; whatever its card answered stays recorded, and nothing "
                                "else is sent",
    ("incident.html", "Open"): "navigates to the device page, the item's own first action",
    ("incident.html", "Open…"): "navigates to the screen the incident's item names",
    ("incident.html", "Open (likely cause)"): ("opens the device a can't-fix names as its "
                                               "likeliest cause, a hypothesis, as its item's "
                                               "line does"),
    ("incident.html", "Open the run"): ("opens the held device's page, which draws the run "
                                        "holding it; the incident's action returns when the "
                                        "run ends"),
}


def problems(templates: dict) -> list:
    """Every control that is neither a linked operation nor a named non-operation, every
    operation whose link is missing or names another page, and every exemption naming a
    control that does not exist."""
    bad, seen = [], set()
    for name, text in templates.items():
        named = set(how_pages(text)) if name in PER_CARD else set()
        for c in controls(text):
            key = (name, c["label"])
            if c["op"] and name in LIST_HEAD:
                if _HOW.match(c["after"]) or _HOW_LIST.match(c["after"]):
                    bad.append(f"{name}: {c['label']!r} carries its own how() link: its list's "
                               "head names it (C4738)")
            elif c["op"] and name in PER_CARD:
                # A card's one link sits in its header, or beside its control where the card
                # holds no other (C503's pattern: beside its heading or its one button).
                if (_HOW.match(c["after"]) or _HOW_LIST.match(c["after"])) \
                        and not in_header(text, c["at"]) \
                        and drawn_with_another(text, c["after_at"]):
                    bad.append(f"{name}: {c['label']!r} carries its own how() link beside "
                               "another in its card: one per card (C4738)")
                # A loop's variable page is held by its loop's own test (the menu's); a
                # macro's button, drawn in the cards that call it, by the template's links.
                if "{{" in c["op"]:
                    continue
                if in_macro(text, c["at"]):
                    if c["op"] not in named:
                        bad.append(f"{name}: {c['label']!r} (data-op={c['op']}) is named by "
                                   "no how() link of the template")
                elif not named_when_drawn(text, c["at"], c["op"]):
                    bad.append(f"{name}: {c['label']!r} (data-op={c['op']}) is named by no "
                               "how() link of its card drawn whenever it is")
            elif c["op"]:
                after = _HOW.match(c["after"])
                page = (after.group(1) or after.group(2)) if after else ""
                if not after:
                    bad.append(f"{name}: {c['label']!r} (data-op={c['op']}) has no how() link right after it")
                elif after.group(1) and page != c["op"]:
                    bad.append(f"{name}: {c['label']!r} is marked {c['op']} and links {page}")
            elif key in NOT_AN_OPERATION:
                seen.add(key)
            else:
                bad.append(f"{name}: {c['label']!r} is neither an operation (data-op and its "
                           "link) nor a declared non-operation")
    for key in set(NOT_AN_OPERATION) - seen:
        if key[0] in templates:
            bad.append(f"{key[0]}: the exemption for {key[1]!r} names no control")
    return bad
