"""nsot/deploy.py

The Phase 3c deploy contract.

Everything Phase 3b promised, enforced here at the boundary where a socket is
about to open:

* **Re-render from the template with real secrets in memory.** ``intended/`` is
  written masked and is therefore never a deploy source; this module never
  opens it.
* **``assert_no_mask()`` before the socket**, not after. A masked push that
  fails halfway is worse than one that never starts.
* **Refuse any artifact whose ``deployable`` is False.** That property is
  computed on a frozen dataclass, so there is nothing to override here either.

Deploys are **merge-only**. Lines present in the intended config and absent from
the device are pushed. Lines present on the device and absent from the intended
config are reported as **removal warnings** and never negated — no ``no``
command is generated anywhere in this module. ``configure replace`` is a
documented future option, not built.
"""

import logging
from modules import words as W
import re
import threading
from dataclasses import dataclass, field
from typing import NamedTuple

from modules.nsot import ifnames as _ifnames_module
from modules.nsot.render_artifact import assert_no_mask

log = logging.getLogger(__name__)


class DeployRefused(RuntimeError):
    """Raised when the 3b contract refuses an artifact before any connection."""


# ---------------------------------------------------------------------------
# The contract
# ---------------------------------------------------------------------------

def render_for_deploy(host_vars: dict, platform: str, template_root: str = None,
                      template_name: str = "base.j2") -> str:
    """Render with **real** secrets, resolved in memory.

    Deliberately not reading ``intended/``: that file is written masked for
    display, so using it as a deploy source would push ``••••••••`` to a device.
    """
    from modules.nsot import roundtrip

    def _resolve(name: str) -> str:
        from modules.credentials import get_template_secret
        stored = get_template_secret(name)
        if stored:
            return stored
        # Fall back to the value the extractor captured — for a hashed secret
        # that IS the value, and it can never be re-derived.
        return (host_vars.get("secrets") or {}).get(name, "")

    kwargs = {"secret_lookup": _resolve, "template_name": template_name}
    if template_root:
        kwargs["template_root"] = template_root
    return roundtrip.render(host_vars, platform, **kwargs)


def assert_deployable(artifact) -> None:
    """Refuse a non-deployable artifact. Called before anything connects."""
    if not artifact.deployable:
        raise DeployRefused(
            f"{artifact.device} is not deployable: "
            + "; ".join(artifact.blocking_reasons))


def assert_credentials_unchanged(rendered: str, artifact,
                                 operation: str = "deploy to") -> None:
    """A deploy may ADD an account; it may never CHANGE one.

    **The worst failure available on this path is a lockout dressed as a
    configuration change.** A type-9 secret carries a per-hash salt and cannot
    be regenerated, so if committed intent names a secret ref whose stored
    value is not byte-identical to the one the device already holds, the render
    is a *different* credential — and the deploy pushes it, successfully,
    while the tool keeps the old one. Every other guard passes: it is not a
    mask, it is printable ASCII, it is in the intended config, and it is not a
    dangerous command.

    Deliberate credential change has its own path (`credential_rotation`),
    which rotates and records atomically. **Nothing legitimate changes a
    credential through a deploy**, so this refuses rather than warns.

    Three cases, and only one refuses:

    * in the capture and in the render, **differing** -> refuse;
    * in the capture, absent from the render -> not this guard's business:
      merge-only never removes a line;
    * in the render, absent from the capture -> a new account. Additive, and
      it cannot lock anyone out of an account they already use.

    **The refusal names the form and never the value** -- a guard against a
    credential leaking a credential is the trail that copies the secret it
    records.

    *operation* only words the refusal, so a restore's refusal names a
    restore (a refusal on a shared helper names the CALLER's operation). It
    cannot loosen anything.
    """
    from modules.nsot.render_artifact import (CredentialWouldChange,
                                              credential_form,
                                              credential_lines)

    held = getattr(artifact, "capture_credentials", None) or {}
    proposed = credential_lines(rendered)
    changed = [key for key, line in held.items()
               if key in proposed and proposed[key] != line]
    if not changed:
        return
    def _one(key):
        have, send = credential_form(held[key]), credential_form(proposed[key])
        # The same form twice reads as "no difference". The difference is the
        # value, which is never printed, so say so.
        if have == send:
            return f"{key}: {have!r} on both sides, with a different value"
        return f"{key}: device has {have!r}, this would send {send!r}"

    detail = "; ".join(_one(key) for key in sorted(changed))
    raise CredentialWouldChange(
        f"refusing to {operation} {getattr(artifact, 'device', '?')}: it would "
        f"rewrite {W.counted(len(changed), 'credential')} the device already holds -- "
        f"{detail}. A type-9 secret cannot be regenerated, so this is a "
        "lockout, not a configuration change. Rotate credentials through "
        "the rotation path, which records what it changed.")


def prepare_device(artifact, template_root: str = None) -> dict:
    """Produce the deploy-ready config for one device.

    Order matters and is asserted by tests: refuse → render with real secrets →
    mask check → **credential check** → only then may a caller open a socket.
    """
    assert_deployable(artifact)

    template_name = (artifact.template or "base.j2").split("/")[-1]
    # The artifact's own tree wins. Validation and deployment must read the
    # same templates, or the gate measures something other than what ships.
    root = template_root or getattr(artifact, "template_root", "") or None
    config = render_for_deploy(artifact.host_vars, artifact.platform,
                               template_root=root,
                               template_name=template_name)

    # The backstop. If a secret failed to resolve, the renderer emits a
    # placeholder and this catches it before it reaches a device.
    assert_no_mask(config, context="deploy")

    # AFTER the mask check, because it compares real values: the masked render
    # differs from the capture by construction and would refuse everything.
    # BEFORE anything connects, and before a preview is shown -- the operator
    # must not be asked to confirm a program that would change a credential.
    assert_credentials_unchanged(config, artifact)

    return {"device": artifact.device, "platform": artifact.platform,
            "config": config, "template": artifact.template}


# ---------------------------------------------------------------------------
# Merge-only diff
# ---------------------------------------------------------------------------

def classify_diff(target_config: str, running_config: str, held_defaults: set = None) -> dict:
    """Split a diff into ``add`` / ``replace`` / ``residue``.

    *held_defaults*, when given, is filled with ``(chain, line)`` (as `config_leaves` gives
    them) for each target line the device already holds at a default it does not print
    (`platform_defaults`, C14, C1401): `merge_diff` leaves those out of the program, so the
    preview's ``add`` and what is sent are one answer.

    ``removal_warnings`` over-reported. A device holding
    ``description batch 4 baseline`` against a target of ``description old``
    had the device's line listed as "present on the device and not in the
    target" — technically true, and read as "will not be removed" when in fact
    pushing the target **replaces** it. On a restore that is the difference
    between an honest warning and a false one, and the false one is the demo
    case.

    Three categories, using the *same* setting classification
    :func:`rollback_commands` uses — precise key, plus the broad key only for
    free-form commands. Re-deriving it here is what produced the
    ``interface Loopback0`` and ``ip address`` bugs; there is one answer to
    "do these two lines set the same thing" and both directions consume it.

    * ``add``     — in the target, nothing on the device sets it
    * ``replace`` — in the target, the device sets it to something else
    * ``residue`` — on the device, the target does not mention it at all

    Only ``residue`` is untouched by the push, so only ``residue`` may be
    reported as "will not be removed".
    """
    from modules.nsot import ifnames, platform_defaults

    def _forms(verbatim):
        # Each line as an access list's entry compares (`acl_entry_form`, C4429): an entry the
        # device numbered, or printed without the number it was sent with, is the same entry.
        return {(c, acl_entry_form(c, l)) for c, l in verbatim}

    def _index(text):
        precise, broad, verbatim, negations, prefixes = {}, {}, set(), {}, {}
        instances = {}
        for leaf in config_leaves(text):
            canonical = ifnames.canonicalise_line(leaf.line)
            key_precise, key_broad = _command_keys(Leaf(canonical, leaf.chain))
            chain_key = tuple(ifnames.canonicalise_line(c) for c in leaf.chain)
            verbatim.add((chain_key, canonical))
            precise.setdefault((chain_key, key_precise), canonical)
            broad.setdefault((chain_key, key_broad), []).append(canonical)
            _add_negation_keys(negations, prefixes, chain_key, canonical)
            instance = _multi_instance(chain_key, canonical)
            if instance is not None:
                instances.setdefault((chain_key, instance), canonical)
        return (precise, broad, negations, prefixes, instances), verbatim

    target_index, target_verbatim = _index(target_config)
    run_index, run_verbatim = _index(running_config)
    target_forms, run_forms = _forms(target_verbatim), _forms(run_verbatim)

    def _counterpart(chain_key, canonical, index):
        precise_index, broad_index, negations, prefixes, instances = index
        instance = _multi_instance(chain_key, canonical)
        if instance is not None:
            # C1432: a command the device holds several of (`REPEATABLE_COMMANDS`, one per
            # instance: an NTP server, a helper address, an IPv6 address, a route to a next
            # hop) is matched by its instance, never by its words but the last. A second
            # `ntp server` is an add, and the one it does not name is left on the device
            # (residue), as IOS keeps both; the same instance with other options is still a
            # replace, and its `no` form still pairs.
            hit = instances.get((chain_key, instance))
            if hit is not None:
                return hit
            return _negation_pair(chain_key, canonical, negations, prefixes)
        key_precise, key_broad = _command_keys(Leaf(canonical, chain_key))
        hit = precise_index.get((chain_key, key_precise))
        if hit is not None:
            return hit
        hit = _negation_pair(chain_key, canonical, negations, prefixes)
        if hit is not None:
            return hit
        if key_broad not in FREE_FORM_COMMANDS:
            return None
        candidates = broad_index.get((chain_key, key_broad), [])
        return candidates[0] if len(candidates) == 1 else None

    # Every section the device holds, as a path of canonical headers: a default the device
    # does not print is held only where the section is (C1401). A new interface's
    # `no shutdown`, or a new `ip sla`'s frequency, is part of creating it.
    held_sections = set()
    for line, chain in _section_chains(running_config):
        path = tuple(ifnames.canonicalise_line(c) for c in chain) + (
            ifnames.canonicalise_line(line),)
        held_sections.update(path[:depth] for depth in range(1, len(path) + 1))

    add, replace, residue, residue_keyed = [], [], [], []
    for leaf in config_leaves(target_config):
        line = leaf.line
        canonical = ifnames.canonicalise_line(line)
        chain_key = tuple(ifnames.canonicalise_line(c) for c in leaf.chain)
        if (chain_key, canonical) in run_verbatim                 or (chain_key, acl_entry_form(chain_key, canonical)) in run_forms:
            continue
        current = _counterpart(chain_key, canonical, run_index)
        if current is None and chain_key in held_sections \
                and platform_defaults.hidden(leaf.chain, line):
            # At the device's default, which it does not print (C14): satisfied, never sent
            # again on every deploy. A counterpart printing another value is still a replace
            # (a shut interface's `shutdown` for intent's `no shutdown`, C1401).
            if held_defaults is not None:
                held_defaults.add((tuple(leaf.chain), line))
            continue
        if current is None:
            add.append(line)
        else:
            replace.append({"line": line, "old": current, "new": canonical})

    shares_key = []
    for leaf in config_leaves(running_config):
        line = leaf.line
        canonical = ifnames.canonicalise_line(line)
        chain_key = tuple(ifnames.canonicalise_line(c) for c in leaf.chain)
        if (chain_key, canonical) in target_verbatim                 or (chain_key, acl_entry_form(chain_key, canonical)) in target_forms:
            continue
        # Being replaced is not being left behind.
        mate = _counterpart(chain_key, canonical, target_index)
        if mate is not None:
            if (chain_key, mate) in run_verbatim:
                # NAMED, not hidden (C201, the operator's option (b)): the
                # target line this one shares a setting key with is ALREADY on
                # the device, so nothing replaces this line and it stays; yet
                # the key made it neither residue nor a replacement.
                # `ipv6 cef` beside `ipv6 unicast-routing` is the measured case.
                shares_key.append({"line": line, "with": mate, "chain": list(leaf.chain)})
            continue
        residue.append(line)
        residue_keyed.append((tuple(leaf.chain), line))

    # ``residue_keyed``: the same lines with the headers each sits under, as the running config
    # holds them (C1426): the text alone cannot say WHICH interface's `ip ospf cost 20` is left
    # when another interface's is kept.
    return {"add": add, "replace": replace, "residue": residue, "residue_keyed": residue_keyed,
            "shares_key": shares_key}


@dataclass(frozen=True)
class RestoreTarget:
    """A device's target config read from a ref, ready for the batch runner.

    Restore is a different **source**, not a different path. It cannot reuse
    ``RenderArtifact`` — there is no template, no intent and no approval to
    speak of — but everything below the intent layer transfers: the confirm
    hash, the ASCII guard, provenance, ``error_pattern``, failure capture, the
    circuit breaker, post-deploy staging and the single golden commit.

    Duck-types the three things ``plan_batch()`` reads, so the batch runner is
    untouched. Its blocking reasons are its **own short list**, stated here
    rather than borrowed from ``deployable`` and hoped to line up.
    """

    device: str
    platform: str
    target_config: str
    captured: str
    ref: str
    device_row: dict = field(default_factory=dict)
    reasons: tuple = field(default_factory=tuple)
    #: The device's committed intent at the ref. ``None`` means the ref
    #: predates its onboarding — see :attr:`un_onboard`.
    ref_intent: dict = None
    #: The ref's host_vars YAML **verbatim**. Restoring intent re-commits the
    #: ref's own bytes rather than a re-serialisation of the parsed dict: a
    #: round trip through the parser is a change the operator did not ask for,
    #: and it would land in a commit labelled "restore".
    ref_intent_text: str = ""
    #: True only when the operator explicitly asked to remove committed intent
    #: for a device the ref predates. Never a default: every host_vars commit
    #: is a human review, and dropping one silently is "undo the onboarding".
    un_onboard: bool = False
    #: The KEYS of this device's authorised lines whose reason has the shape
    #: of one (`authorisation.valid_keys`). Read by :attr:`checks`, which
    #: runs on every path that prepares a restore, so a secret line cannot be
    #: re-added where the confirm hash happens not to be compared.
    authorised: tuple = ()

    @property
    def reintroduced_secrets(self) -> list:
        """The program's lines in a secret position the device does not hold
        (C79), as authorisation keys (masked). A restore program sends only
        lines the device lacks in their section, so every such line is a
        secret being INTRODUCED: an account added back, or, after a
        rotation, the old community landing beside the new one. A line that
        rewrites an account the device HOLDS is C75's refusal, not this one,
        and is not counted twice."""
        from modules.nsot import authorisation
        from modules.nsot.render_artifact import credential_lines

        try:
            program = merge_commands(self.target_config, self.captured)
        except Exception:                      # noqa: BLE001
            return []
        held = self.capture_credentials
        out = []
        for line in program:
            s = str(line).strip()
            if not authorisation.secret_lines_in([s]):
                continue
            if any(k in held for k in credential_lines(s)):
                continue
            out.append(authorisation.key(s))
        return sorted(set(out))

    @property
    def checks(self) -> list:
        """The restore's own gates, by name: ``[(name, state, detail)]``.

        ONE computation, read twice: `blocking_reasons` states the failures
        as sentences, and the restore preview (Stage 7.1) draws every check
        as a gate. Two lists of one set of checks is how the screen and the
        refusal come to disagree. A state is ``pass``, ``fail`` or
        ``not_reached`` (a check that could not run is neither a pass nor a
        failure, and saying either would be a claim).
        """
        from modules.nsot.render_artifact import CredentialWouldChange

        out = [("refused", "fail", r) for r in self.reasons]
        if not self.target_config.strip():
            out.append(("saved config at this ref", "fail",
                        f"no saved config for this device at {self.ref}"))
            return out + [(n, "not_reached", "no stored config to check")
                          for n in ("printable ASCII", "credential unchanged",
                                    "no secret re-added")]
        out.append(("saved config at this ref", "pass", ""))

        # Sendability is a property of the PROGRAM, and `merge_commands()`
        # already decides it — so this consumes that answer rather than
        # applying the same filter a second time. Two call sites running the
        # same check is the two-template-roots shape: they agree until one
        # changes. It also over-blocked, because a line unsendable in the
        # stored config that the device already has identically is never sent.
        try:
            merge_commands(self.target_config, self.captured)
            out.append(("printable ASCII", "pass", ""))
        except UnsendableCommand as exc:
            out.append(("printable ASCII", "fail", str(exc)))
        except Exception:                      # noqa: BLE001
            # Other failures surface where the program is built.
            out.append(("printable ASCII", "not_reached",
                        "the program could not be built; the preview names why"))

        # A RESTORE MAY NOT CHANGE A CREDENTIAL EITHER (register C75). The
        # deploy's rule, "a deploy may ADD an account; it may never CHANGE
        # one", was never applied here: this target had no
        # `capture_credentials`, so the guard would have seen nothing even if
        # called, and nothing called it. Measured 2026-09-27: a stored config
        # holding the pre-rotation secret was deployable, and its program was
        # the old `username` line alone, a lockout of the tool from a device
        # it manages. The Baselines panel warned before the click and asked
        # for an acknowledgement; the acknowledgement let it through.
        try:
            assert_credentials_unchanged(self.target_config, self,
                                         operation=f"re-apply {self.ref} to")
            held = len(self.capture_credentials)
            out.append(("credential unchanged", "pass",
                        f"{W.counted(held, 'credential line')} on the device, none rewritten"
                        if held else "the capture holds no credential line"))
        except CredentialWouldChange as exc:
            out.append(("credential unchanged", "fail", str(exc)))

        # A RESTORE MAY NOT ADD A SECRET THE DEVICE DOES NOT HOLD (C79).
        # C75 guards a REWRITE of an account; a stored config from before a
        # rotation also carries lines the device no longer has at all (a
        # removed account, the old SNMP community), and those arrive as
        # ADDITIONS that every other guard passes. "Secret position" is the
        # positional redactor's definition, the one list there is.
        secrets = self.reintroduced_secrets
        unauthorised = [k for k in secrets if k not in set(self.authorised)]
        if not secrets:
            out.append(("no secret re-added", "pass",
                        "the program adds no line in a secret position"))
        elif unauthorised:
            out.append(("no secret re-added", "fail",
                        f"re-applying {self.ref} would ADD {W.counted(len(unauthorised), 'line')} in "
                        "a secret position the device does not hold: "
                        + ", ".join(repr(k) for k in unauthorised)
                        + ". A rotated-away secret is a different line, so it would land "
                        "beside the current one and nothing else refuses it. If re-adding "
                        "it is deliberate, authorise each exact line with your reason."))
        else:
            out.append(("no secret re-added", "pass",
                        f"{W.counted(len(secrets), 'secret-position line')} re-added, each authorised "
                        "with a stated reason"))
        return out

    @property
    def blocking_reasons(self) -> list:
        return [detail for _name, state, detail in self.checks if state == "fail"]

    @property
    def capture_credentials(self) -> dict:
        """The credential lines the device holds, from the capture the
        confirm is bound to (the apply re-reads the device and refuses one
        that moved, so this is the device's own)."""
        from modules.nsot.render_artifact import credential_lines

        return credential_lines(self.captured)

    @property
    def credential_would_change(self) -> bool:
        """Whether re-applying would rewrite a credential the device holds,
        read from the same checks the refusal is."""
        return any(name == "credential unchanged" and state == "fail"
                   for name, state, _detail in self.checks)

    @property
    def deployable(self) -> bool:
        return not self.blocking_reasons

    @property
    def template(self) -> str:
        return f"restore:{self.ref}"


def prepare_restore(target: RestoreTarget) -> dict:
    """Validate a stored config before anything connects.

    The restore counterpart of :func:`prepare_device`, and deliberately a
    different, shorter list. There is no render and no secret resolution — a
    golden config is the device's own text, already real — so what remains is
    the refusal, the sendability guard and the mask backstop. ``assert_no_mask``
    should never fire here; it runs because a golden that somehow contained a
    mask is exactly the thing that must not reach a device.
    """
    assert_deployable(target)
    # No sendability check here: merge_commands() runs it on the program, which
    # is the only text that reaches a device. Checking again on the stored
    # config would be the same filter at a second call site.
    assert_no_mask(target.target_config, context="restore")
    return {"device": target.device, "platform": target.platform,
            "config": target.target_config, "template": target.template}


def prepare_for_deploy(target) -> dict:
    """Dispatch to the right preparation for whatever produced this target."""
    if isinstance(target, RestoreTarget):
        return prepare_restore(target)
    return prepare_device(target)


def merge_diff(intended_config: str, running_config: str) -> dict:
    """Lines to add, and lines present only on the device.

    Returns ``{"to_add", "removal_warnings", "unchanged_count"}``. Nothing in
    here generates a ``no`` command: removals are reported for a human to act
    on, never performed.
    """
    #: Neither a command nor a removal. A blank line pushed as configuration is
    #: a no-op at best, and it made ``to_add`` non-empty for a device with
    #: nothing to deploy — so "is there anything to do here" answered yes for
    #: every device. ``!`` and ``end`` were already excluded from removals but
    #: not from additions; both sides are filtered now, symmetrically.
    _NOT_A_COMMAND = ("", "!", "end")

    # KEYED ON THE SECTION, never on the text alone (register C76). This was
    # `[l for l in intended if l not in set(running)]`: a child line counted
    # as present if the same text sat under ANY parent. Measured 2026-09-27
    # while building the restore preview's fixture: intent adding
    # ` ip ospf cost 10` to Gi4 on a device whose Gi3 already had it produced
    # an EMPTY program, reported as "the device already has every line", and
    # a new interface's ` shutdown` was dropped because Gi3 was shut.
    # `classify_diff()`, above, was chain-aware all along, so the preview's
    # "add" list named the line the program did not send: two answers to one
    # question in one function, and the one that reached the wire was wrong.
    # `removal_warnings` used to be every device line absent from the intended
    # config, which listed a line about to be REPLACED as one that would not be
    # removed. Batch 4's plan warned about ' description mgmt identity' while
    # pushing a new description straight over it. Only residue is untouched.
    # It also names the lines the device holds at a default it never prints
    # (C1401): an up interface's `no shutdown` was sent on every plan, because
    # the capture never shows it, so intent bringing an interface up never
    # converged. The program leaves them out, as the preview's `add` always did.
    held_defaults = set()
    classified = classify_diff(intended_config, running_config, held_defaults)

    intended = _section_chains(intended_config)
    running_keys = {(tuple(chain), line) for line, chain in
                    _section_chains(running_config)}
    # An access list's entry the device holds under its own number is held (C4549): the
    # program compares it as `classify_diff` does (`acl_entry_form`), so an entry intent sends
    # as `10 permit …` and the device prints bare (or `sequence 10 permit …` for a bare one) is
    # not sent again on every deploy.
    running_forms = {(chain, acl_entry_form(chain, line)) for chain, line in running_keys}
    to_add_keyed = [(tuple(chain), line) for line, chain in intended
                    if line.strip() not in _NOT_A_COMMAND
                    and (tuple(chain), line) not in running_keys
                    and (tuple(chain), acl_entry_form(tuple(chain), line)) not in running_forms
                    and (tuple(chain), line) not in held_defaults]
    to_add = [line for _chain, line in to_add_keyed]

    return {
        "to_add": to_add,
        # The same lines with the section each belongs to: what
        # `merge_commands()` builds the program from.
        "to_add_keyed": to_add_keyed,
        "add": classified["add"],
        "replace": classified["replace"],
        "removal_warnings": classified["residue"],
        "residue": classified["residue"],
        "residue_keyed": classified["residue_keyed"],
        "shares_key": classified["shares_key"],
        "unchanged_count": len([1 for line, _c in intended
                                if line.strip() not in _NOT_A_COMMAND]) - len(to_add),
    }


#: Mode control, not configuration. ``exit`` unwinds a sub-mode and cannot add
#: or remove a line, so it carries no provenance requirement. ``end`` is
#: deliberately **not** here and is never emitted: it drops out of config mode
#: entirely, and a command list that ends config mode part-way through is a
#: different program than the one the operator confirmed.
CONTROL_WORDS = ("exit",)
#: A program's lines that carry no configuration a person reads as a line re-applied: a
#: sub-mode's ``exit`` (`CONTROL_WORDS`), an ``exit-…`` (``exit-address-family``) and ``!``.
NOT_A_LINE = CONTROL_WORDS + ("!",)


def config_line_count(commands) -> int:
    """How many configuration lines *commands* (a program, in order) holds as a person reads
    them: every line but a blank one, a sub-mode's exit (``exit``, ``exit-address-family``)
    and ``!`` (`NOT_A_LINE`). THE count wherever a program's size is drawn (the operator's
    test of the incident page, 2026-11-13: "3 lines, not 4"; an applet's header, ``event``
    and ``action`` are 3, its program 4 with the ``exit``)."""
    return sum(1 for c in commands or [] for s in [str(c).strip()]
               if s and s not in NOT_A_LINE and not s.startswith("exit-"))


def residue_in_context(residue: list, running_config: str, keyed: list = None) -> list:
    """Residue lines WITH the section each lives in, as config reads.

    ``classify_diff`` reports residue as leaf lines, so a stanza the device
    carries and intent lacks came through as its children alone: "
    description retired uplink will NOT be removed", on a device with many
    interfaces, names no interface. Measured on the deploy preview's first
    real residue fixture (2026-09-27). Each residue line is preceded by its
    ancestor chain from the running config, once per contiguous group, the
    way `merge_commands` gives an added line its headers. Nothing here is
    sent; it is what a person reads.

    *keyed* (`classify_diff`'s ``residue_keyed``, C4550): each residue line with its own
    headers, so a line is placed only where it is left, never under another section holding the
    same text (intent dropping Gi2's `ip ospf cost 20` and keeping Gi3's named both).
    """
    wanted = {r.rstrip() for r in residue or []}
    if not wanted:
        return []
    from modules.nsot import ifnames

    wanted_canonical = {ifnames.canonicalise_line(r) for r in wanted} | wanted
    at = None if keyed is None else {(tuple(chain), line) for chain, line in keyed}
    out, open_chain = [], []
    for line, ancestors in _section_chains(running_config or ""):
        if line not in wanted_canonical:
            continue
        if at is not None and (tuple(ancestors), line) not in at:
            continue
        for depth, header in enumerate(ancestors):
            if len(open_chain) > depth and open_chain[depth] == header:
                continue
            open_chain = open_chain[:depth]
            out.append(header)
            open_chain.append(header)
        open_chain = open_chain[:len(ancestors)]
        out.append(line)
    found = {l for l in out}
    # A line that could not be placed is still reported, never dropped.
    out += [r for r in residue if r.rstrip() not in found
            and ifnames.canonicalise_line(r.rstrip()) not in found]
    return out


def _section_chains(config_text: str) -> list:
    """``[(line, [ancestors, outermost first]), …]`` for a config.

    IOS nests by indentation, so a line's ancestors are the nearest preceding
    lines at each smaller indent. A partial chain is worse than none: sending
    ``neighbor … activate`` after only ``router bgp 65001`` applies it to the
    wrong address family, silently and successfully.
    """
    from modules.nsot import ifnames, normalize

    out, stack = [], []
    for raw in normalize.strip_for_roundtrip(config_text):
        line = raw.rstrip()
        if not line.strip() or line.strip() in ("!", "end"):
            continue
        indent = len(line) - len(line.lstrip())
        while stack and stack[-1][0] >= indent:
            stack.pop()
        canonical = ifnames.canonicalise_line(line)
        out.append((canonical, [entry[1] for entry in stack]))
        stack.append((indent, canonical))
    return out


def merge_commands(intended_config: str, running_config: str) -> list:
    """The exact command list to send: the merge diff, in sendable form.

    ``merge_diff()`` answers *what differs*. That is not a program: a line like
    ``` description NSoT-managed``` is an interface sub-command, and sending it
    on its own applies it in global configuration mode. This answers *what to
    send* — each added line preceded by its full ancestor chain, in order, with
    each contiguous group unwound afterwards.

    One ``exit`` per open level, deepest first. Requirement is "an ``exit`` at
    the end of each contiguous group"; for the one-level case that is exactly
    one, and for ``router bgp`` → ``address-family`` it has to be two or the
    next group starts inside the address family. A group whose chain is empty
    emits none — an ``exit`` from global configuration mode leaves config mode
    altogether.
    """
    diff = merge_diff(intended_config, running_config)
    wanted = list(diff["to_add_keyed"])
    if not wanted:
        return []

    # Keyed on (section, line), never the text alone (C76): two new
    # interfaces both needing ` shutdown` are two lines to send, and a text
    # key de-duplicated them into one.
    remaining = dict.fromkeys(wanted)          # preserves order
    commands, open_chain = [], []
    entries = _section_chains(intended_config)

    # A LINE THAT IS ALSO A CONTAINER OPENS THE LEVEL IT NAMES.
    #
    # Without this, a header that is itself being added was emitted twice --
    # once as its own line from `to_add`, and again as the ancestor chain of
    # its first child, because `open_chain` was still empty when that child
    # was reached. Measured on r6's branch site: `interface Loopback0`,
    # `interface Loopback0`, ` description ...`.
    #
    # It fired for EVERY brand-new stanza, not just an interface, and a
    # two-level one also exited and re-entered its parent. Harmless forward --
    # IOS re-entering a stanza is idempotent -- which is why nothing noticed,
    # and a line nobody authored in a program whose whole claim is that it is
    # exactly what was confirmed.
    # A container is a PATH, not a text: `exit-address-family` aside, the same
    # header text can open different levels in different places.
    containers = {tuple(chain[:depth + 1]) for _line, chain in entries
                  for depth in range(len(chain))}

    def _close():
        for _level in reversed(open_chain):
            commands.append("exit")
        open_chain.clear()

    for line, chain in entries:
        key = (tuple(chain), line)
        if key not in remaining:
            continue
        if chain != open_chain:
            _close()
            commands.extend(chain)
            open_chain = list(chain)
        commands.append(line)
        del remaining[key]
        if tuple(chain) + (line,) in containers:
            open_chain = list(chain) + [line]

    _close()

    # The forward path's own notion of "the lines I am adding" must equal what
    # program_structure() calls a leaf. Asserting it here is what keeps the two
    # from drifting apart again: change either and this fails loudly, instead
    # of the rollback quietly disagreeing later.
    # RESTATED, NOT RELAXED. It used to assert that the program's leaves are
    # exactly the lines we set out to add -- an equivalence that is FALSE
    # whenever a container is itself new, because `interface Loopback0` is
    # both a line being added and the ancestry of two others. The duplicate
    # above was what made it hold, so removing the duplicate made it fire
    # correctly about something it had been phrased too narrowly to express.
    #
    # The two directions it was really guarding, separated:
    #   * nothing we meant to add was dropped from the program;
    #   * no LEAF of the program is configuration nobody asked for -- which is
    #     the half that stops a synthesised line reaching a device.
    # Keyed on the section too (C76): compared as text, a line dropped from
    # one interface was "carried" by the same text under another, and the
    # assertion could not see the defect it exists to catch.
    from modules.nsot import ifnames as _ifnames

    def _key(chain, line):
        return (tuple(_ifnames.canonicalise_line(c) for c in chain),
                _ifnames.canonicalise_line(line))

    # EVERY wanted line, not only those the loop reached: one left in
    # `remaining` is one the program does not send.
    expected = {_key(chain, l) for chain, l in wanted}
    carried = {_key(e["chain"], e["line"]) for e in program_structure(commands)}
    leaves = {_key(e.chain, e.line) for e in program_leaves(commands)}
    dropped = expected - carried
    invented = leaves - expected
    if dropped or invented:
        raise RuntimeError(
            "merge_commands and program_structure disagree about the program: "
            f"dropped={sorted(dropped)} invented={sorted(invented)}")

    # Before anything connects. A command list that cannot be sent is a defect
    # in the intent, not a transport problem, and it should never become
    # something an operator confirms.
    assert_sendable(commands)

    if remaining:
        log.warning("deploy: %d diff line(s) had no place in the intended "
                    "config and were not sent: %s", len(remaining),
                    ", ".join(repr(l) for l in list(remaining)[:5]))
    return commands


#: Commands whose value is *everything* after the first token, so the first
#: token alone identifies the setting. Every other command encodes part of its
#: identity in later tokens — ``ip mtu`` and ``ip address`` are different
#: settings that share a first word, and matching them on ``ip`` put a
#: management address into a rollback for an MTU line.
#:
#: This is a structural distinction, not a positional one. A second-word rule
#: would separate those two by accident and pick wrong on the third shape it
#: met. When the precise key misses, there is no prior value and the answer is
#: to negate — searching harder is what produced both this bug and the header
#: bug.
#: Imported, not redeclared: `ifnames.canonicalise_line()` needs the same
#: list to know whose argument it must NOT rewrite, and two copies of a rule
#: that has already been wrong in both directions would drift.
FREE_FORM_COMMANDS = _ifnames_module.FREE_FORM_COMMANDS


class Leaf(NamedTuple):
    """A configuration-bearing line and the headers it sits under.

    The **only** thing :func:`_command_keys` accepts. Passing a raw string is a
    TypeError, so a section header cannot reach a setting-key function by
    accident — which it did three times: ``interface Loopback0`` "restored" to
    ``interface Loopback1`` in a rollback, ``ip mtu`` matched against ``ip
    address``, and ``interface Loopback0`` vs ``Loopback1`` reported as a
    *replace* between two interfaces.

    The rule was documented twice and recurred anyway, because "compare these
    two config lines" reads as a whole-line operation right up until a header
    is one of them. Same move as ``resolve_identity`` losing the ability to
    mint: stop relying on the caller remembering.

    Produced only by :func:`program_leaves` and :func:`config_leaves`, both of
    which exclude headers by construction.
    """

    line: str
    chain: tuple


#: The VLANs a switch holds without printing them, and which IOS refuses to delete.
DEFAULT_VLANS = frozenset({1, 1002, 1003, 1004, 1005})


def vlan_list(word: str):
    """The VLAN numbers a list ``2-4,10`` names, or None when *word* is not one. The one
    reader of a VLAN list (a global ``vlan`` line here, a port's lines in `removal`)."""
    if not re.fullmatch(r"\d+(-\d+)?(,\d+(-\d+)?)*", word or ""):
        return None
    out = set()
    for part in word.split(","):
        lo, _, hi = part.partition("-")
        out.update(range(int(lo), int(hi or lo) + 1))
    return out


def vlan_ids(line: str):
    """The VLAN numbers a global ``vlan 10``, ``vlan 2-4,10`` line names, or None for any
    other line (``vlan internal allocation ...``, ``vlan configuration ...``)."""
    words = line.strip().split()
    if len(words) != 2 or words[0] != "vlan":
        return None
    return vlan_list(words[1])


def vlans_in_configuration(config) -> bool:
    """Does *config* (a configuration's text or lines) keep its VLANs as configuration: VTP
    transparent or off, read by `differs.vtp_mode` (its capture header, else its ``vtp mode``
    line). Under VTP server or client a switch keeps them in vlan.dat and prints none, and a
    ``no vlan N`` reaches every switch in the VTP domain; a configuration naming no mode
    (a router, or a switch printing none) cannot say, and is answered no."""
    from modules.nsot.differs import vtp_mode
    return vtp_mode(config) in ("transparent", "off")


def held_vlans(pre_config: str):
    """The VLANs *pre_config* shows the device held: its global ``vlan`` lines (bare, a list
    or a stanza's header) and `DEFAULT_VLANS`; or None when its configuration cannot say
    (`vlans_in_configuration`; C4488: a VTP server prints no VLAN, so every pushed VLAN looked
    new and a rollback removed the switch's management VLAN domain-wide)."""
    held = set(DEFAULT_VLANS)
    for line, chain in _section_chains(pre_config or ""):
        if not chain:
            held |= vlan_ids(line) or set()
    return held if vlans_in_configuration(pre_config or "") else None


#: Why a rollback left a VLAN line, as its *unsure* entry's ``held`` says (C4489: the read-back
#: names each, never "nothing of the push remains").
VLANS_OUTSIDE_CONFIGURATION = "VLANs this switch keeps outside its configuration (VTP)"
VLANS_HELD_BEFORE = "VLANs the device held before the push"


def vlan_kept(line: str, held) -> bool:
    """Is *line* a global VLAN line a rollback never removes: one naming a VLAN the device
    held, or any where what it held is unknown (*held* None, `held_vlans`)."""
    ids = vlan_ids(line)
    return ids is not None and (held is None or bool(ids & held))


def _command_keys(leaf) -> tuple:
    """``(precise, broad)`` keys identifying *which setting* a line sets.

    Two keys, because one cannot cover both shapes:

    * ``switchport access vlan 10`` — the value is the last token, so the
      precise key ``switchport access vlan`` matches a line setting the same
      thing to a different value.
    * ``description some free text`` — the value is *everything* after the
      first word, so the precise key would be ``description some free`` and
      would never match ``description other text``. The broad key
      ``description`` does.

    The broad key is used only when a section contains exactly one line
    starting with that word; otherwise it is ambiguous (``ip address`` primary
    and secondary, several ``switchport`` lines) and the precise key decides.
    """
    if not isinstance(leaf, Leaf):
        raise TypeError(
            "_command_keys takes a Leaf, not a line. A section header is "
            "context, not a setting, and passing one here has produced three "
            f"separate defects. Got: {leaf!r}")

    words = leaf.line.strip().split()
    if not words:
        return "", ""
    if words[0] == "no":
        words = words[1:]
        if not words:
            return "", ""
        # A `no` form takes no value: IOS reads it as naming the setting by
        # its words, so its key is ALL of them (C193). Dropping its last word
        # as a "value" reduced `no logging buffered` and `no logging console`
        # to one key, `logging`: Mode B could not offer the first as residue
        # beside the second, the previews omitted it from "will NOT be
        # removed", and a rollback could re-send the sibling. A `no` line
        # pairs with a positive one by PREFIX, `_negation_pair()`.
        return " ".join(words), words[0]
    if not leaf.chain and vlan_ids(leaf.line) is not None:
        # A VLAN (or a list of them) with no line under it is an INSTANCE, not the setting
        # `vlan` at a value (C4486): keyed as `vlan`, every bare VLAN was one setting, so one
        # in intent hid another on the device from Mode B, a new one previewed as replacing a
        # held one, and its rollback re-sent the held one instead of removing it. A rollback
        # reads VLANs by number (`rollback_commands`), never by this key alone.
        return " ".join(words), " ".join(words)
    if _line_timeout(leaf.chain, words):
        # The value is every word after the command (C4548): keyed by all but the last,
        # `exec-timeout 15 0` and a held `exec-timeout 0 0` were two settings, so the plan named
        # the held one left on the device, and Mode B could offer to remove a line the deploy
        # replaces.
        return words[0], words[0]
    if _directional(leaf.chain, words):
        # The list's name is the value and the direction the setting (C4516): keyed by every
        # word but the direction, `ip access-group B in` and a held `ip access-group A in`
        # were two settings, so a rollback negated B and never re-sent A, leaving the
        # interface with no inbound filter.
        return " ".join(words[:2] + words[3:]), words[0]
    precise = words[0] if len(words) == 1 else " ".join(words[:-1])
    return precise, words[0]


#: Interface settings whose name comes before their last word, the direction they apply in
#: (C4516): an interface holds one access group and one IPv6 traffic filter in each
#: direction, and applying another in a direction replaces the one held (the IOS command
#: reference; measured by scripts/nmas-removal-probe's second example of each shape, its
#: `setup_added`). The setting is the command and its direction; the list's name is its
#: value.
DIRECTIONAL_SETTINGS = (("ip", "access-group"), ("ipv6", "traffic-filter"))

#: A terminal line's settings whose value is several words, each MEASURED to be replaced by a
#: second value (C4548): the measured members of `removal.LINE_ONE_SETTING`. `exec-timeout`:
#: merge-only deploys on 2026-10-22 sent `exec-timeout 15 0` under `line con 0` to two IOS-XE
#: routers whose saved configs held `exec-timeout 0 0`; verify passed and the saved configs
#: after held the new value alone (the deploy receipts and the goldens on either side). The
#: setting is the command under its `line` header; its words are its value.
LINE_TIMEOUTS = ("exec-timeout",)


def _line_timeout(chain: tuple, words: list) -> bool:
    """Whether *words* (a positive line's) set one of `LINE_TIMEOUTS` under a `line` header."""
    return (len(words) > 1 and words[0] in LINE_TIMEOUTS and bool(chain)
            and str(chain[-1]).strip().split()[:1] == ["line"])


def _directional(chain: tuple, words: list) -> bool:
    """Whether *words* (a positive line's) set one of `DIRECTIONAL_SETTINGS` in an interface:
    the command, one list name, and `in` or `out`, under an `interface` header."""
    return (len(words) == 4 and tuple(words[:2]) in DIRECTIONAL_SETTINGS
            and words[3] in ("in", "out") and bool(chain)
            and str(chain[-1]).strip().split()[:1] == ["interface"])


def _add_negation_keys(negations: dict, prefixes: dict, chain_key: tuple,
                       canonical: str) -> None:
    """Index *canonical* for `_negation_pair()`: a `no` line under its whole
    remainder, a positive line under every leading run of its words."""
    words = canonical.strip().split()
    if not words:
        return
    if words[0] == "no":
        if len(words) > 1:
            negations.setdefault((chain_key, " ".join(words[1:])), canonical)
        return
    for i in range(1, len(words) + 1):
        prefixes.setdefault((chain_key, " ".join(words[:i])), []).append(canonical)


def _negation_pair(chain_key: tuple, canonical: str, negations: dict,
                   prefixes: dict):
    """The line on the OTHER side of a negation that sets the same thing, or
    None (C193). ``no X`` and a positive line P are one setting when P's words
    begin with X's: ``no logging buffered`` and ``logging buffered 8192
    debugging``, ``no ip http server`` and ``ip http server``, ``no
    passive-interface Gi3`` and ``passive-interface Gi3``, but never ``no ip
    http server`` and ``ip http secure-server``. A `no` line pairs only with a
    UNIQUE positive (several, like two ``ip address`` lines, is ambiguous and
    pairs with none); a positive line takes its LONGEST matching negation."""
    words = canonical.strip().split()
    if not words:
        return None
    if words[0] == "no":
        found = prefixes.get((chain_key, " ".join(words[1:])), [])
        return found[0] if len(found) == 1 else None
    for i in range(len(words), 0, -1):
        hit = negations.get((chain_key, " ".join(words[:i])))
        if hit is not None:
            return hit
    return None


#: Commands IOS and IOS-XE keep SEVERAL of, one line per instance, each line's own `no`
#: form removing that instance alone (found 2026-10-29: a rollback of an ADDED `ntp server`
#: beside one the device held re-sent the held server and left the added one, because
#: `_command_keys` drops a line's last word as its "value" and two servers became one
#: setting at two values). Consumed by `rollback_commands`: a pushed
#: line whose setting key matched a held line is undone by its own `no` form when its
#: command is declared here AND no held line is the same instance; otherwise the held line
#: is re-sent, as before.
#:
#: Each row: (sections, leading words, identity words after them, exact word count or
#: None, blankets). *sections* names the line's immediate parent by its leading words, ""
#: for global configuration. The instance's IDENTITY is the leading words, any `vrf
#: <name>` or `ipv6` qualifier, and the next *identity* words: `ntp server [vrf V] ADDR`,
#: `ip route [vrf V] PREFIX MASK NEXTHOP`, `ipv6 route PREFIX NEXTHOP`. A held line of the
#: same identity is the same instance with other options (`... name before`), restored and
#: never negated, because `no` names the instance and would take the held one with it. A
#: held *blanket* (`passive-interface default`) makes the pushed line's state invisible,
#: so nothing is negated beside it. An exact word count declares a FLAG sharing its first
#: word with others (`ipv6 cef` beside `ipv6 unicast-routing`).
#:
#: Measured where the captures show it (two lines of one key in one section of a real
#: device: `tests/test_rollback_repeatable.py`, `TestTheDeclarationAgainstTheCaptures`);
#: the rest declared from the IOS command reference. A command not here is restored as
#: before, and the read-back names a pushed line still on the device beside it. Never a
#: `no` form whose reach is unknown: refusing by resemblance is safe, allowing is not.
_ROUTING = ("router", "ipv6 router", "address-family")
REPEATABLE_COMMANDS = (
    (("",), ("ntp", "server"), 1, None, ()),
    (("",), ("ntp", "peer"), 1, None, ()),
    (("",), ("logging", "host"), 1, None, ()),
    (("",), ("ip", "name-server"), 1, None, ()),
    (("",), ("ip", "route"), 3, None, ()),
    (("",), ("ipv6", "route"), 2, None, ()),
    (("",), ("snmp-server", "host"), 1, None, ()),
    (("",), ("snmp-server", "enable", "traps"), 1, None, ()),
    (("",), ("ip",), 1, 2, ()),
    (("",), ("ipv6",), 1, 2, ()),
    (("",), ("service",), 1, 2, ()),
    (("interface",), ("ip", "helper-address"), 1, None, ()),
    (("interface",), ("ipv6", "address"), 1, None, ()),
    (("interface",), ("ipv6", "dhcp", "relay", "destination"), 1, None, ()),
    (("interface",), ("ipv6", "nd"), 1, 3, ()),
    (_ROUTING, ("passive-interface",), 1, None, ("default",)),
    (_ROUTING, ("network",), 1, 2, ()),
    (_ROUTING, ("redistribute",), 1, None, ()),
)

#: Words naming WHERE an instance lives rather than which it is, with the number of
#: arguments each takes (`ip` and `ipv6`: the family a name is looked up in): part of the
#: identity, skipped when counting its words.
_QUALIFIERS = {"vrf": 1, "ip": 0, "ipv6": 0}

#: Options AFTER the instance that name another instance of a command, not a value of the same
#: one: a syslog host at another transport port is a second host, both kept, each with its own
#: `no` (measured by `nmas-removal-probe --observe reoption.logging-host`, C2215); a VRF after
#: the address names where, as one before it does.
_INSTANCE_OPTIONS = {("logging", "host"): ("vrf", "transport", "port")}

#: The routes, whose instance is also the next hop AFTER an interface: `... Gi1 192.0.2.1` and
#: `... Gi1 192.0.2.5` are two routes, both kept.
_ROUTES = (("ip", "route"), ("ipv6", "route"))

#: The commands whose held instance is REPLACED by the same instance with other options, and
#: restored by sending the held line again (measured the same way, C2215): `ntp server X
#: prefer` takes the place of `ntp server X`, and `no ntp server X prefer` then leaves neither.
#: A command not here is undone as before, and the read-back names a held line it lost.
REOPTION_REPLACES = (("ntp", "server"),) + _ROUTES


def _in_section(parent: str, sections: tuple) -> bool:
    words = parent.split()
    for section in sections:
        lead = section.split()
        if (not lead and not words) or (lead and words[:len(lead)] == lead):
            return True
    return False


def _repeatable_row(chain, line):
    """The `REPEATABLE_COMMANDS` row declaring *line*'s command in its section, or None.
    The longest declared leading words win."""
    words = (line or "").split()
    if not words or words[0] == "no":
        return None
    parent = chain[-1].strip() if chain else ""
    best = None
    for row in REPEATABLE_COMMANDS:
        sections, lead, _n, exact, _blankets = row
        if tuple(words[:len(lead)]) != lead or not _in_section(parent, sections):
            continue
        if exact is not None and len(words) != exact:
            continue
        if best is None or len(lead) > len(best[1]):
            best = row
    return best


def _multi_instance(chain, line):
    """The instance *line* configures when its command is one a section holds several of with
    a value each (a `REPEATABLE_COMMANDS` row with no fixed word count: an NTP server, a route,
    a helper address); None for any other line, a one-word flag (`ip cef`) among them, whose
    key stays its words but the last (C201's shared key)."""
    row = _repeatable_row(chain, line)
    if row is None or row[3] is not None:
        return None
    return _repeatable_identity(chain, line)


def _repeatable_identity(chain, line):
    """The instance *line* configures, as a tuple of words, when its command is declared
    in `REPEATABLE_COMMANDS`; None when it is not, or when the line names no instance."""
    row = _repeatable_row(chain, line)
    if row is None:
        return None
    _sections, lead, count, _exact, _blankets = row
    rest = line.split()[len(lead):]
    at = 0
    while at < len(rest) and rest[at] in _QUALIFIERS:
        at += 1 + _QUALIFIERS[rest[at]]
    ident = rest[at:at + count]
    if at > len(rest) or len(ident) < count:
        return None
    options, after = _INSTANCE_OPTIONS.get(lead, ()), rest[at + count:]
    named = [w for i, word in enumerate(after) if word in options for w in after[i:i + 2]]
    if lead in _ROUTES and after and ("." in after[0] or ":" in after[0]):
        named = after[:1]               # an address there is a next hop; a distance is a number
    return tuple(lead) + tuple(rest[:at]) + tuple(ident) + tuple(named)


def _reoptioned_instance(chain, line):
    """The instance *line* configures when its command is one whose held line the same
    instance with other options replaces (`REOPTION_REPLACES`); None for any other line."""
    row = _repeatable_row(chain, line)
    return _repeatable_identity(chain, line) if row and row[1] in REOPTION_REPLACES else None


def _negates_exactly(chain, line, held: list):
    """Is `no <line>` the undo of *line*, a pushed line whose setting key matched the
    *held* lines? Only for a declared repeatable command whose instance no held line is,
    and never beside a held blanket. (True or False, and the identity it judged.)"""
    identity = _repeatable_identity(chain, line)
    if identity is None:
        return False, None
    _sections, lead, _n, _exact, blankets = _repeatable_row(chain, line)
    for other in held:
        words = other.split()
        if tuple(words[:len(lead)]) == lead and len(words) == len(lead) + 1 \
                and words[-1] in blankets:
            return False, identity
        if _repeatable_identity(chain, other) == identity:
            return False, identity
    return True, identity


def landed_key(chain, line) -> tuple:
    """A configuration line as the device holds it: its header chain and its own text,
    canonicalised and unindented. THE identity `landed` compares by (C501)."""
    from modules.nsot import ifnames

    return (tuple(ifnames.canonicalise_line(c).strip() for c in chain),
            ifnames.canonicalise_line(line).strip())


def landed_between(pre_config: str, post_config: str) -> list:
    """``[(chain, line)]``: every line of *post_config* (headers and settings) that
    *pre_config* did not hold UNDER THE SAME HEADERS.

    C501, the rollback's first real run: `landed` was the whole-line TEXT new since the
    snapshot, so a pushed ` shutdown` under `interface Loopback1` was not "landed" because
    the device already printed ` shutdown` under another interface; the line was filed as
    rejected, never undone, and the card said nothing landed. A line is identified by its
    chain, as a program's are (`program_lines`)."""
    pre = {landed_key(chain, line) for line, chain in _section_chains(pre_config)}
    out, seen = [], set()
    for line, chain in _section_chains(post_config):
        key = landed_key(chain, line)
        if key not in pre and key not in seen:
            seen.add(key)
            out.append(key)
    return out


def _family(line: str) -> str:
    """The setting family a configuration line belongs to, for the read-back's lost lines
    (`lost_between`): its first word, and its second when that is a keyword (it starts with a
    letter), a `no` dropped. So `ip access-group A in` and `ip access-group B in` are one family,
    `exec-timeout 5 0` and `exec-timeout 10 0` one, and `ntp server …` and `ntp clock-period …`
    two. Wider than a setting's key on purpose: it only ever makes a read-back say "not back"."""
    words = line.strip().split()
    if words[:1] == ["no"]:
        words = words[1:]
    if not words:
        return ""
    return " ".join(words[:2]) if len(words) > 1 and words[1][:1].isalpha() else words[0]


def lost_between(pre_config: str, post_config: str, pushed: list) -> list:
    """``[(chain, line)]``: each line *pre_config* held under the headers of a line the
    program *pushed* and in that line's family (`_family`) that *post_config* no longer holds,
    as *pre_config* prints them (C2216: a rollback's read-back saw only lines added since the
    snapshot, so a held value the push displaced, `ip access-group A in` under a pushed
    `ip access-group B in`, and the undo negated rather than put back read `restored`)."""
    touched = {}
    for leaf in program_leaves(pushed):
        chain, line = landed_key(leaf.chain, leaf.line)
        touched.setdefault(chain, set()).add(_family(line))
    if not touched:
        return []
    post = {landed_key(chain, line) for line, chain in _section_chains(post_config or "")}
    out = []
    for line, chain in _section_chains(pre_config or ""):
        key = landed_key(chain, line)
        if _family(key[1]) in touched.get(key[0], ()) and key not in post:
            out.append((tuple(chain), line))
    return out


def _landed_set(landed):
    """*landed* as a set of `landed_key`s, or None. Bare text is refused: a line without its
    chain is the C501 defect."""
    if landed is None:
        return None
    out = set()
    for item in landed:
        if isinstance(item, str):
            raise TypeError("landed is (chain, line) pairs from landed_between(), never bare "
                            f"text: {item!r} cannot say which section it is in")
        chain, line = item
        out.add(landed_key(chain, line))
    return out


def landed_leaves(pushed: list, landed) -> tuple:
    """Split a pushed program into ``(applied, rejected)`` leaves.

    *landed* is what the failure-state capture saw on the device that was not there before,
    as ``(chain, line)`` pairs (`landed_between`). ``None`` means the capture could not read
    the device, or the push completed with no line refused, in which case everything pushed
    is treated as applied — the conservative answer when you do not know.
    """
    leaves = program_leaves(pushed)
    seen = _landed_set(landed)
    if seen is None:
        return leaves, []
    applied = [e for e in leaves if landed_key(e.chain, e.line) in seen]
    rejected = [e for e in leaves if e not in applied]
    return applied, rejected


def landed_by_loss(pushed: list, landed, lost) -> list:
    """*landed* with the pushed lines that reached the device and print nothing there, known by
    the held line each took the place of being gone (C4595). A push refused part-way had
    ` no shutdown` filed as never applied, since a port that is up prints no such line, and the
    rollback left the port up. Only a `no X` whose held ``X ...`` is in *lost* (`landed_between`
    read the other way), or a line at a default the device does not print
    (`platform_defaults.hidden`) whose held value of the same setting is; nothing else is
    claimed. None stays None: everything is treated as applied then."""
    from modules.nsot import platform_defaults

    if landed is None:
        return None
    gone = {}
    for chain, line in lost or []:
        gone.setdefault(landed_key(chain, line)[0], []).append(landed_key(chain, line)[1].split())
    seen, out = _landed_set(landed), list(landed)
    for leaf in program_leaves(pushed):
        chain, line = landed_key(leaf.chain, leaf.line)
        words = line.split()
        if (chain, line) in seen or not words:
            continue
        if words[0] == "no":
            setting = words[1:]
        elif platform_defaults.hidden(leaf.chain, leaf.line):
            setting = words[:1]
        else:
            continue
        if any(held[:len(setting)] == setting for held in gone.get(chain, ())):
            out.append((chain, line))
    return out


#: A terminal-line stanza header: ``line vty 0 4``, ``line con 0``.
_LINE_RANGE = __import__("re").compile(r"^line\s+(\S+)\s+(\d+)(?:\s+(\d+))?\s*$")


def _line_range(header: str):
    """``(type, first, last)`` for a top-level ``line`` header, else None."""
    m = _LINE_RANGE.match((header or "").rstrip())
    if not m:
        return None
    lo = int(m.group(2))
    return m.group(1), lo, int(m.group(3)) if m.group(3) else lo


def _pre_line_stanzas(pre_config: str) -> list:
    """``[(header, (type, first, last), [children])]`` of the pre-change config."""
    out, current = [], None
    for raw in (pre_config or "").splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line[:1].isspace():
            if current is not None:
                current[2].append(line)
            continue
        rng = _line_range(line)
        current = (line, rng, []) if rng else None
        if current is not None:
            out.append(current)
    return out


def line_range_held(header: str, pre_config: str) -> bool:
    """Does the device already have every terminal line *header* names?

    **A terminal line is never created by configuring it** (C307, 2026-10-01):
    IOS has con 0, aux 0 and its vty lines whether or not the config names
    them, and prints one stanza per run of lines with the same settings. So
    ``line vty 0 4`` over a device showing ``line vty 0``, ``line vty 1`` and
    ``line vty 2 4`` is the same five lines regrouped, and undoing it as a
    creation sent ``no line vty 0 4`` -- the lines the tool manages through."""
    rng = _line_range(header)
    if rng is None or not (pre_config or "").strip():
        return False
    kind, lo, hi = rng
    held = set()
    for _h, (k, a, b), _c in _pre_line_stanzas(pre_config):
        if k == kind:
            held.update(range(a, b + 1))
    return all(n in held for n in range(lo, hi + 1))


def _overlapping_stanzas(header: str, pre_config: str) -> list:
    kind, lo, hi = _line_range(header)
    return [(h, c) for h, (k, a, b), c in _pre_line_stanzas(pre_config)
            if k == kind and a <= hi and b >= lo]


def _line_range_undo(header: str, children: list, pre_config: str) -> list:
    """``[(chain, command)]`` undoing *children* (the landed lines pushed under
    a held line range): each setting not every line in the range already
    carried is negated on the whole range, then each pre-change stanza the
    range overlaps is re-sent verbatim, putting back the per-line values the
    negation took. Nothing when every pushed setting was already on every
    line (the push changed nothing)."""
    kind, lo, hi = _line_range(header)
    stanzas = _pre_line_stanzas(pre_config)
    per_line = {n: set() for n in range(lo, hi + 1)}
    for _h, (k, a, b), c in stanzas:
        if k != kind:
            continue
        for n in range(max(a, lo), min(b, hi) + 1):
            per_line[n].update(x.strip() for x in c)
    negate = [c for c in children
              if not all(c.strip() in per_line[n] for n in per_line)]
    if not negate:
        return []
    out = [([header], f"{' ' * (len(c) - len(c.lstrip()))}no {c.strip()}") for c in negate]
    for h, c in _overlapping_stanzas(header, pre_config):
        out.extend(([h], child) for child in c)
    return out


def created_containers(pushed: list, pre_config: str) -> set:
    """``{(chain, line)}`` for every section this push BROUGHT INTO EXISTENCE.

    **One producer, consumed by the rollback builder and by the provenance
    guard**, for the reason `program_structure()` itself exists: the forward
    and rollback paths each having their own notion of ancestry is what sent
    ``interface Loopback0`` to a device once already.

    A container the device already had is context. A container that was not
    there is a thing this deploy created, and undoing a creation is removing
    it — not negating its children one at a time and leaving the empty shell
    behind.
    """
    from modules.nsot import ifnames

    # AN EMPTY SNAPSHOT IS NOT EVIDENCE THE DEVICE HAD NOTHING. Without this,
    # a capture that came back blank would make every section look created and
    # the rollback would be `no` on all of them -- turning a repair into the
    # worst push this tool could produce. Absent and empty are different facts;
    # collapsing them erased the settings file once already.
    if not (pre_config or "").strip():
        return set()

    present = set()
    for line, chain in _section_chains(pre_config):
        present.add((tuple(ifnames.canonicalise_line(c) for c in chain),
                     ifnames.canonicalise_line(line)))
    # A VLAN stanza naming a VLAN the device held, though its header is not printed alike (a
    # held `vlan 2-4`), or any where what it held is unknown (VTP server or client), was not
    # created by the push (C4486, C4488): its lines are undone one by one, the VLAN kept.
    vlans = held_vlans(pre_config)
    created = set()
    for entry in program_structure(pushed):
        if entry["leaf"]:
            continue
        key = (tuple(ifnames.canonicalise_line(c) for c in entry["chain"]),
               ifnames.canonicalise_line(entry["line"]))
        if key not in present and not (not entry["chain"]
                                       and (line_range_held(entry["line"], pre_config)
                                            or vlan_kept(entry["line"], vlans))):
            created.add(key)
    return created


def rollback_commands(pushed: list, pre_config: str, landed=None, unsure: list = None, *,
                      dialect: str = "", kept: list = None) -> list:
    """The inverse of exactly what was pushed, and nothing else.

    A config-mode replay of the pre-change snapshot cannot undo a change. It is
    a **merge**: it re-applies lines and removes none. IOS omits ``no shutdown``
    from an up interface's running config, so a snapshot taken before a
    ``shutdown`` contains no line to re-apply — replay leaves the interface
    down, calls ``save_config()``, and reports success. Rollback would have
    demonstrated itself working on the one change it cannot reverse, then
    persisted it.

    For each pushed line, inside its own header chain:

    * the pre-change config had a line setting the same thing → re-send that
      line, which restores the old value
    * it did not → negate the pushed line

    **This is the one place the tool generates a ``no`` command**, and it is
    bounded: every negation corresponds to a line this deploy added, verified by
    :func:`assert_rollback_provenance`. It is not "remove what the template does
    not mention" — that remains a warning, never an action.

    *landed* is what the failure-state capture actually saw reach the device.
    Undoing what was **pushed** rather than what **landed** is the same
    derive-from-the-wrong-source error as taking intent from current state, one
    level down: on a partial push the two differ by definition, and with
    ``error_pattern`` live a rollback line answering a rejected push line now
    raises — so a rejected command could take the repair down with it. Rejected
    lines are reported as *not undone — never applied*; provenance stays total
    because every emitted line traces to something that reached the device.

    ``None`` means the capture could not read the device. Everything pushed is
    then treated as applied, which is the conservative answer when you do not
    know what happened.

    **A key match is not a replacement for a repeatable command** (2026-10-29): two
    `ntp server` lines share the key `ntp server`, and IOS keeps both, so re-sending the
    held one left the added one on the device. A pushed line whose command is declared in
    `REPEATABLE_COMMANDS`, and whose instance no held line is, is undone by its own `no`
    form, which names that instance alone (`_negates_exactly`). Any other key match is
    restored as before. **The same instance with other options** is restored by its held line
    even where their keys differ (C2215: `ntp server X prefer` over `ntp server X`), for the
    commands measured to replace it (`REOPTION_REPLACES`); when *unsure* is a list, each such pair whose command is not
    declared is appended to it (``{"chain", "line", "held"}``), so a read-back that still
    finds the pushed line can say why it is there.

    **A negation measured to do something else is not sent** (C2763): on *dialect*, a line
    the device held nothing for, whose `no` form the removal probe measured as other than
    `exact` (`removal.rollback_refusal`: `no logging buffered` turns IOS's buffered logging
    off), is left on the device and appended to *kept* (``{"chain", "line", "why"}``), so
    the rollback says it is not back rather than send a state neither the device nor intent
    had. No *dialect*, nothing measured: negated as before.
    """
    from modules.nsot import ifnames, removal as _removal

    precise_index, broad_index, negations, prefixes = {}, {}, {}, {}
    precise_all, instances = {}, {}
    for line, chain in _section_chains(pre_config):
        instance = _reoptioned_instance(tuple(chain), line)
        if instance:
            instances[(tuple(chain), instance)] = line
        precise, broad = _command_keys(Leaf(line, tuple(chain)))
        precise_index.setdefault((tuple(chain), precise), line)
        precise_all.setdefault((tuple(chain), precise), []).append(line)
        broad_index.setdefault((tuple(chain), broad), []).append(line)
        _add_negation_keys(negations, prefixes, tuple(chain), line)

    def _previous(chain, line):
        """``(the held line setting the same thing, the held lines its key matched)``;
        the second is empty for a negation pair, which names its setting exactly, and for a
        held line of the same instance, which the pushed one replaced."""
        held = instances.get((tuple(chain), _reoptioned_instance(tuple(chain), line)))
        if held is not None:
            return held, []
        precise, broad = _command_keys(Leaf(line, tuple(chain)))
        hit = precise_index.get((tuple(chain), precise))
        if hit is not None:
            return hit, precise_all[(tuple(chain), precise)]
        hit = _negation_pair(tuple(chain), line, negations, prefixes)
        if hit is not None:
            return hit, []
        if broad not in FREE_FORM_COMMANDS:
            return None, []      # no prior value: the answer is to negate
        candidates = broad_index.get((tuple(chain), broad), [])
        return (candidates[0], candidates) if len(candidates) == 1 else (None, [])

    # Recover each pushed line's chain from the pushed program itself: the
    # headers are in it, which is the point of merge_commands().
    # **Leaves only.** Ancestry is context, not a setting: undoing
    # `interface GigabitEthernet0/1` is meaningless, and treating it as a value
    # reduced it to the key `interface`, matched the first `interface` line in
    # the pre-change config, and sent `interface Loopback0` to a device. The
    # classification comes from program_structure(), the same one
    # merge_commands() asserts against, so the two cannot disagree again.
    commands, open_chain = [], []
    pending = []
    applied, _rejected = landed_leaves(pushed, landed)
    applied_ids = {(tuple(e.chain), e.line) for e in applied}

    # UNDOING A CREATION IS REMOVING IT, not negating its children one at a
    # time. `no interface Loopback0` restores a device that never had the
    # interface; negating ` description` and ` ip address` leaves the empty
    # shell behind, which is residue the device never carried.
    #
    # This was latent from the day the merge path was built and could only
    # surface during a rollback -- the one moment nobody is in a position to
    # notice, because they are already dealing with a failed push. The
    # duplicated header was masking it: `interface Loopback0` appeared twice,
    # so `program_structure` called the first copy a leaf, and the rollback
    # came out as `no interface Loopback0` FOLLOWED BY `interface Loopback0` --
    # self-cancelling. Removing the duplicate alone would have made it quieter
    # rather than right.
    created = created_containers(pushed, pre_config)

    # A CREATED CONTAINER IS UNDONE ONLY IF IT LANDED. `landed_leaves()` sees
    # leaves only, so a container needs its own check -- and without one, a
    # push rejected at its very first line would be "undone" by negating a
    # section that was never created. That is the same derive-from-the-wrong-
    # source error `landed` exists to prevent, one level up from the leaves it
    # already covers. `landed is None` means the capture could not be read, and
    # everything pushed is then treated as applied.
    landed_keys = _landed_set(landed)
    if landed_keys is None:
        landed_containers = set(created)
    else:
        landed_containers = {(chain, line) for chain, line in created
                             if landed_key(chain, line) in landed_keys}
    created = landed_containers
    # The VLANs the device held, or None where its configuration cannot say (`held_vlans`):
    # a held VLAN's stanza is already not a creation (`created_containers`), and a held or
    # unknowable VLAN's bare line is never negated below (C4486, C4488).
    vlans = held_vlans(pre_config)
    under_created = {chain + (line,) for chain, line in created}

    def _is_implied(chain) -> bool:
        canon_chain = tuple(ifnames.canonicalise_line(c) for c in chain)
        return any(canon_chain[:len(prefix)] == prefix
                   for prefix in under_created)

    # Terminal lines the device already had, regrouped by the push (C307):
    # undone per line, never as a creation and never per setting alone.
    held_ranges = {}
    landed_seen = landed_keys
    for entry in program_structure(pushed):
        if not entry["chain"] and not entry["leaf"] \
                and line_range_held(entry["line"], pre_config):
            held_ranges.setdefault(entry["line"].rstrip(), [])

    for entry in program_structure(pushed):
        line = entry["line"]
        chain = list(entry["chain"])
        indent = len(line) - len(line.lstrip())
        canonical = ifnames.canonicalise_line(line)
        key = (tuple(ifnames.canonicalise_line(c) for c in chain), canonical)

        if len(chain) == 1 and chain[0].rstrip() in held_ranges:
            # Landed is TEXT new since the snapshot, and every setting here may
            # already be text under the old stanzas: the range's own header is
            # the evidence. IOS prints `line vty 0 4` exactly when all its
            # lines now match, which is what the push did.
            if entry["leaf"] and (landed_seen is None
                                  or landed_key((), chain[0]) in landed_seen):
                held_ranges[chain[0].rstrip()].append(line)
            continue
        if _is_implied(chain):
            continue                      # removing the container removes it

        if not entry["leaf"]:
            if key in created:
                pending.append((chain, f"{' ' * indent}no {line.strip()}"))
            continue                      # pre-existing ancestry is context

        if vlans is None and vlan_ids(chain[0] if chain else canonical) is not None:
            # Where the configuration cannot say what VLANs were held (C4488: a VTP server
            # prints no VLAN), a VLAN's line and its stanza's lines are never undone:
            # `no vlan 99-100` would delete the management VLAN domain-wide, and `no name`
            # or `no remote-span` would reset what the VLAN held before, which no capture
            # shows. Nor can a capture show whether they landed, so this comes before that
            # check: each is left, said as unsure.
            if unsure is not None:
                unsure.append({"chain": list(chain), "line": line.strip(),
                               "held": VLANS_OUTSIDE_CONFIGURATION})
            continue

        if (tuple(entry["chain"]), line) not in applied_ids:
            continue                      # rejected: never applied, not undone

        if not chain and vlan_kept(canonical, vlans):
            # A VLAN the device held, alone, in a list, as a stanza or by default, is never
            # removed by a rollback (C4486's review): `no vlan 3` after a push of `vlan 3`
            # beside a held `vlan 2-4,10` would delete it with its ports. The held lines are
            # untouched by the push; VLANs it may have added are left, said as unsure.
            if unsure is not None and not vlan_ids(canonical) <= vlans:
                unsure.append({"chain": [], "line": line.strip(),
                               "held": VLANS_HELD_BEFORE})
            continue

        previous, matched = _previous(chain, canonical)
        if matched and previous != canonical:
            # A line the device held verbatim is its own instance: never negated.
            canon_chain = tuple(ifnames.canonicalise_line(c).strip() for c in chain)
            exact, identity = _negates_exactly(
                canon_chain, canonical.strip(), [m.strip() for m in matched])
            if exact:
                # One instance more, beside the held ones: removed by its own `no` form.
                pending.append((chain, f"{' ' * indent}no {line.strip()}"))
                continue
            if identity is None and unsure is not None:
                unsure.append({"chain": list(chain), "line": line.strip(),
                               "held": previous.strip()})
            pending.append((chain, previous))
        elif previous is not None and previous != canonical:
            pending.append((chain, previous))
        elif previous is None and line.strip().startswith("no "):
            # C200: the undo of a pushed `no X` the device held nothing for is
            # X, the setting back at its default; negating it sent `no no X`,
            # which IOS refuses. Only when the `no` line is KNOWN to have
            # landed: IOS never prints some `no` forms (`no shutdown` on an up
            # interface), so a landed one proves the push changed the state,
            # and with nothing read (landed None) re-sending X could shut an
            # interface that was up. Undecidable is left alone, and C112's
            # read-back, taken over a fresh capture, names what remains.
            if landed is not None:
                pending.append((chain, f"{' ' * indent}{line.strip()[3:].strip()}"))
        elif previous is None:
            why = _removal.rollback_refusal(
                tuple(ifnames.canonicalise_line(c).strip() for c in chain), canonical, dialect,
                pre_config)
            if why:
                if kept is not None:
                    kept.append({"chain": list(chain), "line": line.strip(), "why": why})
                continue
            pending.append((chain, f"{' ' * indent}no {line.strip()}"))
        # previous == canonical: the pushed line was already there, nothing to do

    for header, children in held_ranges.items():
        pending.extend(_line_range_undo(header, children, pre_config))

    def _close():
        for _level in reversed(open_chain):
            commands.append("exit")
        open_chain.clear()

    for line_chain, command in pending:
        if line_chain != open_chain:
            _close()
            commands.extend(line_chain)
            open_chain = list(line_chain)
        commands.append(command)
    _close()

    assert_sendable(commands)
    return commands


def program_structure(commands: list) -> list:
    """``[{line, chain, leaf}]`` for a command program.

    **The single classification of ancestry vs. leaf**, derived from the
    program's own indentation and consumed by every path that needs it.

    It exists because the forward and rollback paths each had their own notion
    and they disagreed. ``merge_commands()`` knew perfectly well that
    ``interface GigabitEthernet0/1`` was context — it emitted that line
    *because* a diff line sat under it — while ``rollback_commands()``
    re-derived the question from key shapes, reduced the header to the key
    ``interface``, matched it against ``interface Loopback0`` in the
    pre-change config, and "restored" it onto a device. A line is ancestry if
    something deeper follows it before its level closes; nothing about that
    needs a second opinion.
    """
    entries, stack = [], []
    for raw in commands:
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.strip() in CONTROL_WORDS:
            if stack:
                stack.pop()
            continue
        indent = len(line) - len(line.lstrip())
        while stack and (len(entries[stack[-1]]["line"])
                         - len(entries[stack[-1]]["line"].lstrip())) >= indent:
            stack.pop()
        entries.append({"line": line,
                        "chain": tuple(entries[i]["line"] for i in stack),
                        "leaf": True})
        for index in stack:
            entries[index]["leaf"] = False
        stack.append(len(entries) - 1)
    return entries


def program_leaves(commands: list) -> list:
    """The configuration-bearing lines of a program, as :class:`Leaf` values."""
    return [Leaf(e["line"], tuple(e["chain"]))
            for e in program_structure(commands) if e["leaf"]]


#: An access list's header: IPv4's (`ip access-list standard|extended <name>`) and IPv6's.
_ACL_HEADER = re.compile(r"^\s*(ip|ipv6) access-list\b")
#: An entry's number as a device prints it or a program sends it: IPv4's bare `10 permit ...`,
#: IPv6's `sequence 10 permit ...` (and IPv4's `sequence` form some releases take).
_ACL_NUMBER = re.compile(r"^(?:sequence\s+)?\d+\s+(?=(?:permit|deny|remark|evaluate)\b)")


def acl_entry_form(chain, line: str) -> str:
    """*line* as an access-list entry compares, under an ``ip``/``ipv6 access-list`` header
    (*chain*'s first): its number dropped, whether sent with one or printed with one; any
    other line as it is. The one rule the deploy's plan (`classify` above), its verify
    (`verify_scope.read_back`) and the Intent check (`roundtrip._sections`) share (C4426,
    C4429, 2026-12-01: a switch printed `permit ip <prefix> <wildcard> host <address>` for the
    sent `10 permit ...`, and a router printed `sequence 10 permit ipv6 ...` for the sent
    `permit ipv6 ...`; each verify failed and each Intent check said "differs"). An entry's
    place in the list is the device's to number; the entry is what intent asks for.

    A permit, deny or evaluate entry compares by its words, not its spacing (C4551): a router
    prints a standard list's `deny` padded to the width of `permit` (`5 deny   <prefix>
    <wildcard>`, read from a router's saved config, 2026-12-16), where intent renders one
    space, and the CLI reads both as one entry. A remark's text is kept as typed."""
    if chain and _ACL_HEADER.match(str(chain[0])):
        entry = _ACL_NUMBER.sub("", line.strip(), count=1)
        if entry.split()[:1] == ["remark"]:
            return entry
        return " ".join(entry.split())
    return line


def config_leaves(text: str) -> list:
    """The configuration-bearing lines of a *config*, as :class:`Leaf` values.

    A config has no explicit terminators, so ancestry is whatever appears in
    another line's chain.
    """
    entries = list(_section_chains(text))
    headers = set()
    for _line, chain in entries:
        for depth in range(len(chain)):
            headers.add(tuple(chain[:depth + 1]))
    return [Leaf(line, tuple(chain)) for line, chain in entries
            if tuple(chain) + (line,) not in headers]


def program_lines(commands: list) -> frozenset:
    """``{(header chain, line)}`` for every configuration line in a program.

    A program is a sequence with context — the same text means different things
    under different headers — so a line is identified by its chain, not on its
    own. Control words carry no configuration and are dropped.
    """
    from modules.nsot import ifnames

    chain, pairs = [], set()
    for raw in commands:
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.strip() in CONTROL_WORDS:
            if chain:
                chain.pop()
            continue
        indent = len(line) - len(line.lstrip())
        while chain and (len(chain[-1]) - len(chain[-1].lstrip())) >= indent:
            chain.pop()
        canonical = ifnames.canonicalise_line(line)
        pairs.add((tuple(ifnames.canonicalise_line(c) for c in chain), canonical))
        chain.append(line)
    return frozenset(pairs)


def program_contains(new_commands: list, failed_commands: list) -> bool:
    """True if *new_commands* still sends everything *failed_commands* did.

    **Containment, not equality.** Equality lifts the block whenever the
    program merely *grows*: an unrelated edit that adds its own sent line — a
    description on another interface — makes the program different, so an
    equality test says "new proposal" and the failed ``shutdown`` goes out
    again bundled with it.

    Order-insensitive, because the same set of lines under the same headers is
    the same change however ``merge_commands`` happens to sequence it.
    """
    if not failed_commands:
        return False
    return program_lines(failed_commands) <= program_lines(new_commands)


class RollbackNotInverse(RuntimeError):
    """A rollback negation does not correspond to anything this deploy pushed."""


def assert_rollback_provenance(rollback: list, pushed: list,
                               pre_config: str = None) -> None:
    """Every rollback line must trace to the pushed program. No exceptions.

    Exactly three things may appear in a rollback:

    * an **inverse** — ``no X`` where ``X`` is a pushed leaf
    * a **restored prior value** — a line setting the same thing as a pushed
      leaf, in the same section
    * **ancestry** of one of those — a header that also headed a pushed line

    Anything else was synthesised, and synthesised configuration reaching a
    device is the failure this phase exists to prevent.

    The previous version examined only lines starting with ``no ``. A
    synthesised *non-negating* line passed free, which is how ``interface
    Loopback0`` reached a device: it is the inverse of nothing, so the check
    never looked at it. A guard that inspects one category and waves the rest
    through is the same family as a guard positioned where it cannot fail — it
    reads as a check, and the thing that went wrong was never in its scope.

    A fourth thing is permitted **only when *pre_config* is supplied**: the
    negation of a container this push *created*, which is how a creation is
    undone. *pre_config* is optional and that is not the
    bypassed-by-omission shape, because **omitting it can only make this
    stricter** — without it, ``no <section>`` is an orphan exactly as before.
    An optional argument that can only tighten is safe; one that can only
    loosen is the bypass.
    """
    from modules.nsot import ifnames

    created = (created_containers(pushed, pre_config)
               if pre_config is not None else set())
    pushed_leaves, pushed_ancestry = {}, set()
    for entry in program_structure(pushed):
        chain = tuple(ifnames.canonicalise_line(c) for c in entry["chain"])
        canonical = ifnames.canonicalise_line(entry["line"])
        if entry["leaf"]:
            precise, broad = _command_keys(Leaf(canonical, chain))
            keys = {canonical.strip(), f"key:{precise}"}
            instance = _reoptioned_instance(chain, canonical)
            if instance:
                keys.add(f"instance:{' '.join(instance)}")
            if broad in FREE_FORM_COMMANDS:
                keys.add(f"key:{broad}")
            # Across a negation (C193): a pushed `no X` is undone by the
            # positive line the device held whose words begin with X; a
            # pushed positive P by `no <a leading run of P's words>`.
            words = canonical.strip().split()
            if words and words[0] == "no":
                keys.add(f"negated:{' '.join(words[1:])}")
            else:
                keys.update(f"prefix:{' '.join(words[:i])}"
                            for i in range(1, len(words) + 1))
            pushed_leaves.setdefault(chain, set()).update(keys)
        else:
            pushed_ancestry.add((chain, canonical))

    # A fifth, also only with *pre_config* (C307): a pre-change terminal-line
    # stanza that a pushed, already-held line range overlaps, re-sent
    # verbatim, which is how the per-line values a range negation took are
    # put back. Its header and its own children only, read from pre_config.
    restored_stanzas = {}
    if pre_config is not None:
        for entry in program_structure(pushed):
            if not entry["chain"] and not entry["leaf"] \
                    and line_range_held(entry["line"], pre_config):
                for h, c in _overlapping_stanzas(entry["line"], pre_config):
                    restored_stanzas[h.rstrip()] = {x.rstrip() for x in c}

    # And with *pre_config*, a VLAN the device held, or any where its configuration cannot say
    # (C4488's review: a pushed `vlan 99-100` made `no vlan 99-100` read as its inverse on a
    # VTP server): never removed, and an unknowable VLAN's stanza never changed.
    vlans = held_vlans(pre_config) if pre_config is not None else set()

    orphans = []
    for entry in program_structure(rollback):
        chain = tuple(ifnames.canonicalise_line(c) for c in entry["chain"])
        canonical = ifnames.canonicalise_line(entry["line"])
        raw_chain = tuple(c.rstrip() for c in entry["chain"])

        if pre_config is not None and entry["leaf"]:
            negated = canonical.strip()[3:].strip() if canonical.strip().startswith("no ") \
                else None
            if not chain and negated is not None and vlan_kept(negated, vlans):
                orphans.append((entry["line"], "removes a VLAN the device held, or one its "
                                "configuration cannot show (VTP)"))
                continue
            if chain and vlans is None and vlan_ids(chain[0]) is not None:
                orphans.append((entry["line"], "changes a VLAN this switch keeps outside "
                                "its configuration (VTP)"))
                continue

        if not entry["leaf"] and entry["line"].rstrip() in restored_stanzas \
                and (chain, canonical) not in pushed_ancestry:
            continue
        if entry["leaf"] and len(raw_chain) == 1 and raw_chain[0] in restored_stanzas \
                and entry["line"].rstrip() in restored_stanzas[raw_chain[0]]:
            continue

        if not entry["leaf"]:
            if (chain, canonical) not in pushed_ancestry:
                orphans.append((entry["line"],
                                "is not a section this deploy entered"))
            continue

        known = pushed_leaves.get(chain, set())
        stripped = canonical.strip()
        precise, broad = _command_keys(Leaf(canonical, chain))
        broad_ok = broad in FREE_FORM_COMMANDS and f"key:{broad}" in known

        if stripped.startswith("no "):
            if stripped[3:].strip() in known:
                continue
            if (chain, ifnames.canonicalise_line(stripped[3:].strip())) in created:
                continue          # undoing a section this push created
            if f"key:{precise}" in known or broad_ok:
                continue
            if f"prefix:{stripped[3:].strip()}" in known:
                continue          # the negation of a setting this push made
            orphans.append((entry["line"], "negates nothing this deploy pushed"))
            continue

        if f"key:{precise}" in known or broad_ok:
            continue
        if f"instance:{' '.join(_reoptioned_instance(chain, canonical) or ())}" in known:
            continue              # the held line the pushed one took the place of
        words = stripped.split()
        if any(f"negated:{' '.join(words[:i])}" in known
               for i in range(1, len(words) + 1)):
            continue              # restores what a pushed `no` line removed
        orphans.append((entry["line"],
                        "restores a setting this deploy did not touch"))

    if orphans:
        raise RollbackNotInverse(
            "refusing to send %d rollback line(s) that do not trace to this "
            "deploy: %s" % (len(orphans),
                            "; ".join(f"{line!r} {why}"
                                      for line, why in orphans[:5])))


# ONE authorisation mechanism for every line that needs one, dangerous or a
# re-added secret, each with the person's stated reason (C140, C79):
# `modules/nsot/authorisation.py`. These names stay because every route
# imports them from here; they are the module's, not a second copy.
from modules.nsot.authorisation import NotAuthorised  # noqa: E402


def dangerous_in(commands: list) -> list:
    """Commands the CI gate treats as dangerous, as exact allow-list strings."""
    from modules.pipeline import dangerous_commands
    return dangerous_commands(commands)


def assert_authorised(commands: list, authorised, extra=()) -> None:
    """Every flagged line (dangerous, plus *extra*: a restore's re-added
    secret lines) authorised with a reason of the right shape, and every
    authorisation used. See `authorisation.problems`."""
    from modules.nsot import authorisation
    authorisation.assert_authorised(commands, authorised, extra)


def command_fingerprint(commands: list, authorised=None, selected=(), declared=()) -> str:
    """Stable hash of what was confirmed: the exact program **and** what was
    authorised within it, reasons included, **and** the IDs of the lines
    selected for removal (`authorisation.fingerprint`)."""
    from modules.nsot import authorisation
    return authorisation.fingerprint(commands, authorised, selected, declared)


class CommandsChanged(RuntimeError):
    """The recomputed command list differs from the one that was confirmed."""


class UnsendableCommand(RuntimeError):
    """A command contains a character an IOS CLI cannot accept."""


def assert_sendable(commands: list) -> None:
    """Refuse a command list the device's line parser cannot read.

    The second boundary, and the one that matters: every check built before
    this validated a command list's *provenance* and *identity* — where it came
    from, that it matched what was confirmed, that nothing was synthesised.
    None of them asked whether the bytes could be sent.

    An em dash reached a device as ``description NSoT-managed b``: three UTF-8
    bytes, the first consumed, the rest of the line lost. The push then failed
    on an echo mismatch, so the error named a timeout rather than the
    character. Refusing before connecting turns that into a message that says
    what is wrong.
    """
    from modules.nsot import normalize

    for index, command in enumerate(commands, 1):
        found = normalize.find_non_printable(command)
        if found:
            raise UnsendableCommand(
                f"command {index} of {len(commands)} cannot be sent — "
                f"{normalize.describe_non_printable(found)}. The IOS CLI "
                f"accepts printable ASCII only. Command: {command!r}")


class NegationSynthesised(RuntimeError):
    """Raised if a command to push did not come from the intended config."""


def assert_merge_only(to_push: list, intended_config: str) -> None:
    """Every pushed command must appear verbatim in the intended config.

    Merge-only does not mean "no ``no`` commands": an operator's template may
    legitimately contain ``no ip http server``, which is real configuration.
    It means this tool never *synthesises* one to remove something the template
    does not mention.

    Checking provenance rather than grepping for ``no`` is what makes that
    distinction enforceable — a synthesised negation is by definition absent
    from the intended config, whatever it looks like.
    """
    from modules.nsot import ifnames, normalize

    allowed = {ifnames.canonicalise_line(l.rstrip())
               for l in normalize.strip_for_roundtrip(intended_config)}
    invented = [c for c in to_push
                if c.strip() not in CONTROL_WORDS
                and ifnames.canonicalise_line(c.rstrip()) not in allowed]
    if invented:
        raise NegationSynthesised(
            "refusing to push %d command(s) that are not in the intended "
            "config: %s" % (len(invented), ", ".join(repr(c) for c in invented[:5])))


# ---------------------------------------------------------------------------
# Transport
# ---------------------------------------------------------------------------

def transport_for(platform_slug: str) -> str:
    """Resolve the deploy transport for a platform. Never guesses.

    The previous behaviour gated NETCONF on one **global** setting and fell back
    to SSH only *after* a failed attempt. On a nine-device batch containing
    vIOS-L2 — which has no NETCONF at all — that is nine socket timeouts before
    anything happens, and a deploy that looks hung.

    The platform map decides, per device. The global setting survives only as a
    master off-switch: it can disable NETCONF everywhere, never enable it on a
    platform that does not support it.
    """
    from modules.settings_schema import get_setting

    entry = (get_setting("platform_map", {}) or {}).get(platform_slug, {})
    if not entry.get("supports_netconf", False):
        return "ssh"
    if entry.get("deploy_transport", "ssh") != "netconf":
        return "ssh"
    try:
        from modules.config import get_user_setting
        if not get_user_setting("netconf_enabled", False):
            return "ssh"
    except Exception:                          # noqa: BLE001
        return "ssh"
    return "netconf"


# ---------------------------------------------------------------------------
# Batch control
# ---------------------------------------------------------------------------

class CircuitBreaker:
    """Stop attempting after N failed devices.

    Distinct from drift. One drifted device means someone touched a box, and
    the batch carries on without it (a drifted device is skipped before the
    batch runs, so it never reaches the breaker). Repeated failures mean
    something systemic — a bad template, a command the image rejects, a broken
    assumption — and continuing turns one mistake into nine.

    A failure is any device the batch attempted that did not end deployed with
    its verify passed (C10): a push the device rejected, a refusal on the path
    that connects, a verify that raised, and a verify that did not pass without
    raising (intent unmet, unreadable after the change, a sent line not read
    back). Counting only a verify that raised let a push rejected on every
    device be tried, and rolled back, on every device.
    """

    def __init__(self, limit: int = None, list_name: str = ""):
        """*limit* 1 stops the batch at its first failure, as every batch of more than one
        device does (THE rollout engine; a restore since C3600). Otherwise the list's
        `deploy_verify_failure_limit`, which only a run of one device still reaches."""
        if limit is None:
            from modules.list_settings import value as list_value   # the batch's network
            limit = list_value(list_name, "deploy_verify_failure_limit", 2)
        self.limit = max(1, int(limit))
        self.failures = 0
        self.tripped_after = None

    def counts(self, outcome: dict) -> bool:
        """Whether *outcome* (one device's result) is a failure this breaker counts. A
        device found drifted at apply (C78) is someone touching a box, with nothing sent."""
        return (outcome.get("outcome") not in (DEPLOYED, SKIPPED_DRIFTED)
                or (outcome.get("verify") or {}).get("ok") is False)

    def record_failure(self, device: str) -> bool:
        self.failures += 1
        if self.failures >= self.limit and self.tripped_after is None:
            self.tripped_after = device
            log.error("deploy: circuit breaker tripped after %d failed device(s) "
                      "(last: %s) — remaining devices will not be attempted",
                      self.failures, device)
        return self.is_tripped

    @property
    def is_tripped(self) -> bool:
        return self.tripped_after is not None

    def reason(self) -> str:
        if self.limit == 1:
            return (f"not attempted — the deploy stops at its first failure, which was on "
                    f"{self.tripped_after}")
        return (f"not attempted — stopped after {self.failures} failed devices "
                f"(the limit is {self.limit}), last on {self.tripped_after}")


def max_workers(list_name: str) -> int:
    """Deploy concurrency. Sequential by default.

    vIOS-L2 has limited vty lines, and Oxidized, the drift checker, the ping
    worker and a nine-device batch can all want the same device at once.
    """
    from modules.list_settings import value as list_value   # the batch's network
    try:
        return max(1, min(16, int(list_value(list_name, "deploy_max_workers", 1))))
    except (TypeError, ValueError):
        return 1


# ---------------------------------------------------------------------------
# Batch orchestration
# ---------------------------------------------------------------------------

#: Per-device outcomes. Every device in a batch ends as exactly one of these —
#: a device can never simply fail to appear in the report.
DEPLOYED = "deployed"
SKIPPED_DRIFTED = "skipped_drifted"
SKIPPED_NOT_SELECTED = "skipped_not_selected"
REFUSED = "refused"
FAILED = "failed"
UNATTEMPTED = "unattempted"


class DeviceMoved(Exception):
    """A device read at apply is not the capture its program was computed against (C78);
    the message is `device_moved_reason`'s."""


def device_moved_reason(capture: str, running: str) -> str:
    """Why a device read at apply is not the capture its program was computed against, or
    ``""`` when it is (C78). `device_against_capture` with no program: a device with nothing
    to send configures no interface, so no device-only line is accepted as new hardware."""
    return device_against_capture(capture, running)["reason"]


def _canonical(line: str) -> str:
    """A config line as the capture comparison keys it: interface names canonical, whitespace
    collapsed (`roundtrip`'s own normalisation, through the same public helper)."""
    import re
    return re.sub(r"\s+", " ",
                  _ifnames_module.canonicalise_line((line or "").strip())).strip()


def _top_level_blocks(text: str, header: str) -> list:
    """Every top-level block of *text* opened by *header* (canonical), each its child lines
    as printed (trailing whitespace out), in order. A blank or unindented line ends a block."""
    blocks, current = [], None
    for raw in (text or "").splitlines():
        line = raw.rstrip()
        if line[:1].isspace() and current is not None:
            current.append(line)
            continue
        current = None
        if line and not line[:1].isspace() and _canonical(line) == header:
            current = []
            blocks.append(current)
    return blocks


def _new_hardware(capture: str, running: str, compared: dict, program, dialect: str):
    """The device-only lines accepted as NEW HARDWARE, ``[{"interface", "lines"}]``, or
    ``None`` when any condition fails (C1383, the operator's conditions of 2026-10-19; any one
    failing refuses):

    0. nothing is only in the capture, and every device-only line is in an ``interface``
       section (its section is what ``only_right`` names before " :: "). A section nested
       deeper is a path no top-level block matches, so condition 2 refuses it;
    1. that interface is ABSENT from the capture entirely: no top-level block opens it there
       (an interface the golden has, now at its defaults, is someone defaulting it: drift);
    2. its one top-level block on the device is *dialect*'s MEASURED default block for an
       unconfigured interface, exactly (`interface_defaults.unconfigured_interface_default`):
       one line more refuses, and an unmeasured platform refuses; and the device's running
       configuration names the release it was measured on (its ``version`` line,
       `interface_defaults.measured_version`, C1386): another release refuses;
    3. the confirmed *program* configures that same interface (opens its block): a default
       block on an interface the program does not touch refuses."""
    from modules.nsot import interface_defaults

    if compared["only_left"] or not compared["only_right"]:
        return None
    configured = {_canonical(c) for c in (program or []) if (c or "").strip()}
    sections = list(dict.fromkeys(entry.split(" :: ", 1)[0]
                                  for entry in compared["only_right"]))
    accepted = []
    for header in sections:
        if not header.startswith("interface "):
            log.info("deploy: a device-only line is in %r, not an interface: not new hardware",
                     header or "the global section")
            return None
        interface = header.removeprefix("interface ").strip()
        if _top_level_blocks(capture, header):
            log.info("deploy: %s is in the capture: not new hardware", interface)
            return None
        blocks = _top_level_blocks(running, header)
        if len(blocks) != 1 or not interface_defaults.unconfigured_interface_default(
                dialect, interface, blocks[0]):
            log.info("deploy: %s's block on the device is not %s's measured default for an "
                     "unconfigured interface (%d block(s) read): not new hardware",
                     interface, dialect or "an unknown platform", len(blocks))
            return None
        printed, measured_on = (interface_defaults.config_version(running),
                                interface_defaults.measured_version(dialect, interface))
        if not measured_on or printed != measured_on:
            log.info("deploy: the device's configuration is version %r and %s's default was "
                     "measured on version %r: not new hardware", printed or "(none)",
                     interface, measured_on or "(none)")
            return None
        if header not in configured:
            log.info("deploy: the program does not configure %s: not new hardware", interface)
            return None
        accepted.append({"interface": interface, "lines": [header] + list(blocks[0])})
    return accepted


def device_against_capture(capture: str, running: str, program=(), dialect: str = "") -> dict:
    """``{"reason", "new_hardware"}``: why a device read at apply is not the capture its
    program was computed against (``reason``, ``""`` when it is, C78), and the device-only
    lines accepted as new hardware (C1383).

    **The new-hardware exception, narrow** (the operator, 2026-10-19): a NIC added to the
    device prints its default block, and the capture, taken before the NIC existed, lacks the
    interface. Capturing would bake that drift into the golden. So the device-only lines are
    accepted, and the device goes on, only when every one is a whole interface absent from
    the capture, whose block is *dialect*'s measured default exactly, and which the confirmed
    *program* configures (`_new_hardware`, its conditions). Otherwise the reason is today's,
    word for word. ``new_hardware`` is ``[{"interface", "lines"}]`` (the lines as the device
    printed them, unmasked: the caller masks what it records), ``[]`` when none was accepted.
    """
    from modules.nsot import roundtrip

    result = roundtrip.stored_is_device(capture, running)
    if result["equal"]:
        return {"reason": "", "new_hardware": []}
    accepted = _new_hardware(capture, running, result, program, dialect)
    if accepted:
        return {"reason": "", "new_hardware": accepted}
    return {"reason": _moved_words(result), "new_hardware": []}


def _moved_words(result: dict) -> str:
    """Why a device read at apply is not the capture its program was computed against (C78).

    The apply's "fresh" capture is the STORED one the preview used, so its hash check
    catches a golden that moved and nothing else; a change made on the device since its
    capture would get a program computed against a stale capture (merge-only can omit a
    line the device has lost; a restore at HEAD sends nothing by construction). The
    running config the pipeline reads before anything is sent (stage 4), or the read of
    a device with nothing to send, is compared with it by `roundtrip.stored_is_device`.
    Both operands are named by the lines that differ,
    a few of each, masked: the raw texts' hashes would differ on volatile lines alone.
    *result* is that comparison's, not equal."""
    from modules.redact import redact_text

    def few(lines):
        # A top-level line is its section's child under an empty header (" :: line").
        shown = "; ".join(redact_text(line.removeprefix(" :: ")) for line in lines[:3])
        return f"{len(lines)} ({shown}{' …' if len(lines) > 3 else ''})" if lines else "0"
    return ("the device is not the capture this program was computed against: lines only "
            f"in the capture {few(result['only_left'])}, only on the device "
            f"{few(result['only_right'])}. Nothing was sent. Save its running config (its "
            "saved config becomes what it runs now), then preview again")


def plan_batch(artifacts: list, confirmed: dict, fresh_captures: dict) -> dict:
    """Decide what each device gets before anything connects.

    *confirmed* maps device → the capture hash the operator confirmed against.
    *fresh_captures* maps device → the config read at deploy time.

    A device whose fresh capture no longer matches what was confirmed is
    **skipped, not aborted**: aborting is not atomic either. Stopping at device
    four leaves three deployed and six untouched, which is exactly as mixed a
    state as skipping one — abort prevents further change, it restores nothing.
    """
    import hashlib

    plan = {"to_deploy": [], "skipped": []}
    for artifact in artifacts:
        device = artifact.device

        if device not in confirmed:
            plan["skipped"].append({"device": device, "outcome": SKIPPED_NOT_SELECTED,
                                    "reason": "not selected for this deploy"})
            continue

        if not artifact.deployable:
            plan["skipped"].append({
                "device": device, "outcome": REFUSED,
                "reason": "; ".join(artifact.blocking_reasons)})
            continue

        fresh = fresh_captures.get(device)
        if fresh is None:
            plan["skipped"].append({"device": device, "outcome": FAILED,
                                    "reason": "no fresh capture at deploy time"})
            continue

        fresh_hash = hashlib.sha256(fresh.encode("utf-8")).hexdigest()[:16]
        if fresh_hash != confirmed[device]:
            # BOTH OPERANDS, AND A REASON THAT STATES THE COMPARISON RATHER
            # THAN A CAUSE IT DID NOT ESTABLISH.
            #
            # This said "the device configuration changed since you confirmed".
            # That is one explanation for the mismatch and the check knows
            # nothing about which one holds: the capture may be identical and
            # the confirmed value simply not be its hash -- a client that sent
            # the wrong field, a copied value carrying whitespace, a stale
            # plan. Measured: a trailing newline on an otherwise correct hash
            # produces this outcome, and the entry carried the WHOLE config
            # and neither of the two sixteen-character strings it compared.
            #
            # Diagnosing one of these took four rounds and three wrong
            # hypotheses, every one of which would have been settled by
            # printing these two values. The `refused` entry a hundred lines
            # up already carries `confirmed_hash` and `current_hash`; this is
            # the same shape, arrived at late.
            #
            # And NOT the capture itself (register B1). It carried the whole
            # device config, secret lines included, on a JSON route, for a
            # "one-click re-preview" nothing was ever written to read. The
            # two hashes are the diagnostic; re-previewing reads the device
            # again, which is what a re-preview is for.
            plan["skipped"].append({
                "device": device, "outcome": SKIPPED_DRIFTED,
                "reason": ("the capture you confirmed against is not the "
                           f"capture being deployed: confirmed "
                           f"{confirmed[device]!r}, read {fresh_hash!r}. The "
                           "device may have changed, or the confirmed value "
                           "may not be this capture's hash — re-preview to "
                           "see what it looks like now"),
                "confirmed_hash": confirmed[device],
                "current_hash": fresh_hash})
            continue

        plan["to_deploy"].append({"artifact": artifact, "fresh": fresh})

    return plan


def run_batch(plan: dict, deploy_one, breaker: CircuitBreaker = None,
              sequential: bool = False, *, list_name: str = "") -> dict:
    """Deploy each planned device, honouring the circuit breaker.

    *deploy_one(entry)* performs one device and returns
    ``{"outcome", "verified", ...}``. It is injected so this function has no
    device dependency and can be tested without a network.

    Concurrency is capped — sequential by default — because vIOS-L2 has limited
    vty lines and Oxidized, the drift checker, the ping worker and a nine-device
    batch can all want the same device at once.
    """
    breaker = breaker or CircuitBreaker(list_name=list_name)
    results = list(plan.get("skipped", []))
    queue = list(plan.get("to_deploy", []))
    # *sequential*: one device at a time whatever the setting, so a failure leaves every other
    # device untouched (with workers, those running beside it finish).
    workers = 1 if sequential else max_workers(list_name)

    from modules.nsot import device_ops

    # EACH device's own state on the in-flight panel and its stepper (C446): waiting its
    # turn, its own steps while it runs (`working_on`), then done with its outcome. The
    # holds belong to this thread; a worker borrows its device's for its turn (`lent`).
    owner = threading.get_ident()
    for entry in queue:
        device_ops.note(device_ops.WAITING, device=entry["artifact"].device)

    def _one(entry):
        device = entry["artifact"].device
        # On a worker thread the device is lent to it for its turn (C2101): its session writes
        # need it held by the writing thread, and its progress is then this thread's own.
        with device_ops.lent(list_name, device, owner):
            with device_ops.working_on(device, threading.get_ident()
                                       if device_ops.held_here(list_name, device) else owner):
                return deploy_one(entry)

    def _record(entry, outcome):
        results.append(outcome)
        device_ops.note(f"done: {outcome.get('outcome', '?')}", device=outcome["device"])
        if breaker.counts(outcome):
            breaker.record_failure(outcome["device"])

    if workers <= 1:
        for entry in queue:
            device = entry["artifact"].device
            if breaker.is_tripped:
                results.append({"device": device, "outcome": UNATTEMPTED,
                                "reason": breaker.reason()})
                device_ops.note(f"not attempted: {breaker.reason()}", device=device)
                continue
            _record(entry, _one(entry))
    else:
        from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

        # A device is given to a worker only when one is free, so a failure stops every device
        # not yet begun; those running beside it finish (each verified, or rolled back).
        with ThreadPoolExecutor(max_workers=workers) as pool:
            waiting, futures = list(queue), {}
            while waiting or futures:
                while waiting and len(futures) < workers and not breaker.is_tripped:
                    entry = waiting.pop(0)
                    futures[pool.submit(_one, entry)] = entry
                if breaker.is_tripped:
                    for entry in waiting:
                        device = entry["artifact"].device
                        results.append({"device": device, "outcome": UNATTEMPTED,
                                        "reason": breaker.reason()})
                        device_ops.note(f"not attempted: {breaker.reason()}", device=device)
                    waiting = []
                if futures:
                    done, _running = wait(futures, return_when=FIRST_COMPLETED)
                    for future in done:
                        _record(futures.pop(future), future.result())

    accounted = {r["device"] for r in results}
    expected = ({e["artifact"].device for e in plan.get("to_deploy", [])}
                | {s["device"] for s in plan.get("skipped", [])})
    missing = expected - accounted
    if missing:
        # Should be unreachable. If it ever happens, say so loudly rather than
        # let a device vanish from the report.
        log.error("deploy: %d device(s) missing from the batch report: %s",
                  len(missing), sorted(missing))
        results.extend({"device": d, "outcome": UNATTEMPTED,
                        "reason": "not accounted for — this is a bug"}
                       for d in sorted(missing))

    by_outcome = {}
    for result in results:
        by_outcome.setdefault(result["outcome"], []).append(result["device"])

    return {
        "results": sorted(results, key=lambda r: r["device"]),
        "by_outcome": by_outcome,
        "deployed": by_outcome.get(DEPLOYED, []),
        "breaker_tripped": breaker.is_tripped,
        "breaker_reason": breaker.reason() if breaker.is_tripped else "",
        "total": len(results),
        "workers": workers,
    }
