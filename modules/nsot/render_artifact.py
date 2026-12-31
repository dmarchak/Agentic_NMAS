"""nsot/render_artifact.py

The deployability gate.

A render is always previewable. It is **deployable** only when the tool can
account for every line of the device's configuration and the template governing
it has been approved against that device.

This is a structural refusal, not a warning. :class:`RenderArtifact` is frozen
and ``deployable`` is computed from the validation report at access time — there
is no field to set, so no code path can hand Phase 3c a deployable artifact for
a device whose config the parser does not fully model. Warnings get clicked
through at 11pm before a demo; a computed property does not.

**Secrets and the deploy path.** Everything this module renders for preview or
for ``intended/`` is **masked**. Masked output is therefore *never* a deploy
source. Phase 3c must re-render from the template with real secrets resolved in
memory at deploy time and must never read ``intended/``. Deploying the literal
mask string to a device is the failure mode this guards against, so
:func:`assert_no_mask` exists to be called on anything about to reach a device.
"""

import hashlib
import json
import logging

from modules import words as W
import re
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

#: What a masked secret renders as. Distinctive on purpose: it must be
#: impossible to mistake for a credential and trivial to detect.
MASK = "•" * 8

#: Any of these appearing in text bound for a device means a masked artifact
#: leaked into the deploy path.
#: An unresolved `__secret__:<ref>` marker (C477): a template that did not resolve it (a
#: network's own older copy) would otherwise send the marker text to the device.
MASK_MARKERS = (MASK, "••••", "<masked>", "<missing-secret:", "__secret__:")


class MaskedContentError(RuntimeError):
    """Raised when masked content is found on a path that reaches a device."""


def contains_mask(text: str) -> bool:
    return any(marker in (text or "") for marker in MASK_MARKERS)


def assert_no_mask(text: str, context: str = "deploy") -> None:
    """Refuse masked content on a device-bound path.

    ``intended/`` is written masked, so it can never be a deploy source. Phase
    3c re-renders with real secrets; this is the backstop that catches it if
    someone wires 3c to the wrong input.
    """
    if contains_mask(text):
        raise MaskedContentError(refusal_words(text, context))


#: An unresolved reference's placeholder, as `roundtrip.render` writes it. A read-only
#: account's reference (``read-account:profile:<name>``, C2657) carries a dash and colons.
_MISSING_REF = re.compile(r"<missing-secret:([A-Za-z0-9_:-]+)>")


def refusal_words(text: str, context: str = "deploy") -> str:
    """What `assert_no_mask` tells a person: what Mercury found in the program it built, that
    nothing was sent, whose fault it is and what to do; the marker found named, never a value
    (C2285, 2026-11-01: the old words were written for a developer)."""
    missing = sorted(set(_MISSING_REF.findall(text or "")))
    from modules.nsot.hostvars import read_account_profile
    accounts = [m for m in missing if read_account_profile(m)]
    if accounts:
        names = ", ".join(accounts)
        return (f"Mercury stopped before the {context}: building the program to send, it found "
                f"no read-only account for {names}, so it would have sent a placeholder in its "
                "place. Nothing was sent. Set that profile's read-only account in Settings › "
                "Credentials, and leave the account's name out of its users entry (Mercury "
                "takes it from there), or name the account the profile holds (it found the "
                f"placeholder <missing-secret:{accounts[0]}>).")
    if missing:
        names = ", ".join(missing)
        return (f"Mercury stopped before the {context}: building the program to send, it found "
                f"no value for {names}, so it would have sent a placeholder in its place. "
                "Nothing was sent. Set a value on the device's Intent › Secret references "
                "(Set value…); if that card already shows one, this is a fault in Mercury, not "
                f"in your intent (it found the placeholder <missing-secret:{missing[0]}>).")
    unresolved = "__secret__:" in (text or "")
    found = "an unresolved __secret__: marker" if unresolved else "a masked value"
    return (f"Mercury stopped before the {context}: the program it built holds {found}, which "
            "only the preview copy carries (the preview hides secrets), so it would have sent "
            "that in place of the secret. Nothing was sent. This is a fault in Mercury, not in "
            "your intent: plan again, and report it if it recurs.")


# ---------------------------------------------------------------------------
# Unmodelled acknowledgement (the recorded escape hatch)
# ---------------------------------------------------------------------------

#: A credential-bearing top-level line, keyed by WHOSE credential it is.
#: `username <name>` and `enable secret|password` are the two that can lock
#: this tool out of a device it manages.
_CREDENTIAL_LINE = re.compile(
    r"^(?:username\s+(?P<user>\S+)\s+.*?\b(?:secret|password)\b"
    r"|enable\s+(?:secret|password)\b)")


def credential_lines(config_text: str) -> dict:
    """``{key: the exact line}`` for every credential-bearing top-level line.

    Keyed on the **account**, not the position, so a reordered config compares
    correctly and a line for a different user is never mistaken for a change
    to this one.
    """
    found = {}
    for line in (config_text or "").splitlines():
        if line[:1].isspace():
            continue
        match = _CREDENTIAL_LINE.match(line)
        if not match:
            continue
        user = match.group("user")
        found[f"username:{user}" if user else "enable"] = line.rstrip()
    return found


def credential_form(line: str) -> str:
    """The line with its VALUE dropped — safe to print in a refusal.

    A guard against a credential change must not quote the credential. The
    keyword is the diagnostic anyway: `secret 9` becoming `secret 0` is the
    whole finding, and the digits after it are not.
    """
    parts = (line or "").split()
    for index, word in enumerate(parts):
        if word in ("secret", "password") and index + 1 < len(parts):
            # `secret 9 $9$...` -> keep the type digit, drop the hash.
            keep = parts[:index + 2]
            if len(keep) > index + 1 and not keep[index + 1].isdigit():
                keep = parts[:index + 1]
            return " ".join(keep) + " <value>"
    return " ".join(parts[:3]) + " …"


class CredentialWouldChange(RuntimeError):
    """A deploy would rewrite a credential the device already holds."""


def unmodeled_lines(host_vars: dict) -> list:
    """Every line the parser did not model, device-wide, in a stable order. A block's children
    in their one shape (`hostvars.unmodelled_children`, C2700), the lines the render sends, so
    an acknowledgement names the line as it is deployed whether it was typed flat or not."""
    from modules.nsot.hostvars import unmodelled_children

    lines = []
    for entry in (host_vars or {}).get("unmodeled", []):
        lines.append(entry["line"].rstrip())
        lines.extend(c.rstrip() for c in unmodelled_children(entry.get("children", [])))
    for iface in (host_vars or {}).get("interfaces", []):
        lines.extend(l.rstrip() for l in iface.get("unmodeled", []))
    return sorted(lines)


def acknowledged_lines(host_vars: dict) -> list:
    """Lines an operator has explicitly acknowledged as unmodelled."""
    ack = (host_vars or {}).get("unmodeled_ack") or {}
    return sorted(l.rstrip() for l in (ack.get("lines") or []))


#: An unmodelled secret's reference in a line, its name's digest apart (C2109): the parsers
#: name it `unmodeled_<label>_<10 hex>`, a hash of where it stands, never of its value.
_UNMODELED_REF = re.compile(r"(__secret__:unmodeled_[a-z0-9_]+?)_[0-9a-f]{10}")


def ack_form(line: str) -> str:
    """*line* as an acknowledgement compares it: each unmodelled secret's reference read by its
    label alone (C2109's expand, 2026-10-29). A reference named before C2109 hashed the value
    with a header line, so an acknowledgement committed then names a digest a re-extraction no
    longer makes, and a key rotated renamed it; the line around the reference is compared
    exactly, so a new or changed line is still unacknowledged."""
    return _UNMODELED_REF.sub(r"\1", (line or "").rstrip())


def acknowledgement_is_complete(host_vars: dict) -> bool:
    """True when the acknowledged set matches the unmodelled set **exactly**.

    Exact equality, not a superset: a newly appearing unmodelled line makes the
    sets differ and the block returns. Acknowledgement is content-bound and
    committed to git, so it is reviewable rather than click-through dismissible.
    A secret reference's digest is not part of the content (`ack_form`, C2109). A SET, as
    the gap below and the intent editor's acknowledgement (one entry a line) read it: a line
    the device holds on two ports is acknowledged once (C3828: the lists compared with their
    counts refused a switch naming no line, and the editor could not write a line twice).
    """
    unmodeled = unmodeled_lines(host_vars)
    if not unmodeled:
        return True
    return ({ack_form(l) for l in acknowledged_lines(host_vars)}
            == {ack_form(l) for l in unmodeled})


def acknowledgement_gap(host_vars: dict) -> dict:
    """What is missing from, or stale in, an acknowledgement (each line compared by
    `ack_form`)."""
    unmodeled = set(unmodeled_lines(host_vars))
    acked = set(acknowledged_lines(host_vars))
    unmodeled_forms = {ack_form(l) for l in unmodeled}
    acked_forms = {ack_form(l) for l in acked}
    return {
        "unacknowledged": sorted(l for l in unmodeled if ack_form(l) not in acked_forms),
        "stale": sorted(l for l in acked if ack_form(l) not in unmodeled_forms),
        "complete": acknowledgement_is_complete(host_vars),
    }


# ---------------------------------------------------------------------------
# The artifact
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RenderArtifact:
    """A rendered config plus everything needed to decide if it may be deployed.

    Construct only through :func:`build_artifact`, which always runs the
    validator. ``deployable`` is a computed property with no backing field.
    """

    device: str
    platform: str
    template: str
    rendered_masked: str
    report: dict
    host_vars: dict
    template_approved: bool = False
    masked_refs: tuple = field(default_factory=tuple)
    #: True when no committed intent exists and host_vars were derived from the
    #: device's own capture. Always blocking: a device whose intent is its
    #: current state has nothing to deploy toward.
    bootstrap: bool = False
    #: WHY it is bootstrap, when the plain reason ("no committed intent") is not
    #: true: a committed intent that is only onboarding's bootstrap (C154).
    bootstrap_reason: str = ""
    #: Template fidelity, measured from the capture's own parse. ``report`` is
    #: measured from committed intent and therefore moves when intent changes;
    #: this one does not, so it is the half that can gate.
    template_report: dict = field(default_factory=dict)
    #: The template tree this artifact was rendered from. Empty means the
    #: built-in seeds. Carried on the artifact so ``prepare_device()`` cannot
    #: deploy from a different tree than the one that was validated.
    template_root: str = ""
    #: Set when deploying this device's *current* intent was rolled back.
    #: Blocking: rollback restores the device and says nothing about the
    #: intent, which still asserts the change should be there.
    rolled_back: dict = None
    #: Lines of the truthful render carrying bytes an IOS CLI cannot accept.
    #: Measured here so ``deployable`` subsumes sendability — one answer to
    #: "can this go out", not two that disagree.
    unsendable: tuple = field(default_factory=tuple)

    #: ``{key: line}`` for every credential-bearing line in the **capture**.
    #: Carried on the artifact rather than passed to `prepare_device()`,
    #: because an optional argument is how a caller bypasses a guard by
    #: omission -- measured twice in this project already. `build_artifact()`
    #: already receives the capture, so there is no call that can lack it.
    capture_credentials: dict = field(default_factory=dict)

    # ── the gate ────────────────────────────────────────────────────────────

    @property
    def blocking_reasons(self) -> list:
        """Why this artifact may not be deployed. Empty means it may.

        Fidelity is judged on :attr:`template_report` — the template rendered
        from the capture's own parse — not on :attr:`report`, which is rendered
        from committed intent. The distinction is what makes an intended change
        possible at all: once intent may differ from the device, a difference
        between the intent render and the capture is *the change being
        deployed*, not a template defect. Judging deployability on that would
        make every non-empty diff self-blocking.
        """
        reasons = []
        if self.bootstrap:
            reasons.append(
                self.bootstrap_reason or
                "no committed intent for this device — review and commit "
                "extracted host_vars first")
        report = self.template_report or self.report or {}

        gap = acknowledgement_gap(self.host_vars)
        if not gap["complete"]:
            count = len(gap["unacknowledged"])
            if count:
                reasons.append(
                    f"{W.counted(count, 'unmodelled line')} not acknowledged: "
                    + ", ".join(repr(l) for l in gap["unacknowledged"][:3])
                    + ("…" if count > 3 else ""))
            if gap["stale"]:
                reasons.append(
                    f"{W.counted(len(gap['stale']), 'acknowledged line')} no longer present "
                    "— the acknowledgement is stale and must be re-made")

        if report.get("missing_from_render"):
            reasons.append(f"{W.counted(report['missing_from_render'], 'line')} the template "
                           "does not reproduce")
        if report.get("extra_in_render"):
            reasons.append(f"{W.counted(report['extra_in_render'], 'line')} the template "
                           "invents")
        if report.get("reordered_sections"):
            reasons.append(f"{W.counted(report['reordered_sections'], 'section')} reordered — "
                           "order is significant here")
        if not self.template_approved:
            reasons.append(f"template '{self.template}' is not approved for this device")
        if self.rolled_back and self.rolled_back.get("unreadable"):
            # C158: the record of what was rolled back could not be read, so
            # whether THIS program is the one that failed is unknown. Blocked,
            # and the reason names the record, never a rollback nobody saw.
            reasons.append(self.rolled_back["reason"])
        elif self.rolled_back:
            reasons.append(
                "deploying this intent was rolled back at "
                f"{self.rolled_back.get('at', 'an earlier time')}"
                + (f" ({self.rolled_back['reason']})"
                   if self.rolled_back.get("reason") else "")
                + " — revert the intent, or edit it so what is sent is not what "
                  "failed")
        if self.unsendable:
            reasons.append(
                f"{W.counted(len(self.unsendable), 'line')} {W.plural(len(self.unsendable), 'contains', 'contain')} characters an IOS CLI "
                "cannot accept: " + "; ".join(self.unsendable[:2])
                + ("…" if len(self.unsendable) > 2 else ""))
        return reasons

    @property
    def deployable(self) -> bool:
        """Computed. There is no field to set and no way to override."""
        return not self.blocking_reasons

    @property
    def complete(self) -> bool:
        """Every line accounted for, regardless of template approval."""
        report = self.template_report or self.report or {}
        return acknowledgement_is_complete(self.host_vars) and not (
            report.get("missing_from_render")
            or report.get("extra_in_render")
            or report.get("reordered_sections")
        )

    @property
    def intent_drift(self) -> dict:
        """How committed intent differs from what the device actually has.

        Not a failure. This is the three-way relationship the plan wanted made
        visible: template, committed intent, captured reality. A non-empty drift
        is work to do; the deploy diff is how it gets closed.
        """
        report = self.report or {}
        return {
            "adds": report.get("extra_in_render", 0),
            "removes": report.get("missing_from_render", 0),
            "reordered": report.get("reordered_sections", 0),
            "differs": bool(report.get("extra_in_render")
                            or report.get("missing_from_render")
                            or report.get("reordered_sections")),
        }

    def summary(self) -> dict:
        """UI payload. Never contains a secret value — the render is masked."""
        gap = acknowledgement_gap(self.host_vars)
        return {
            "device": self.device,
            "platform": self.platform,
            "template": self.template,
            "deployable": self.deployable,
            "complete": self.complete,
            "template_approved": self.template_approved,
            "blocking_reasons": self.blocking_reasons,
            "unmodeled": unmodeled_lines(self.host_vars),
            "unacknowledged": gap["unacknowledged"],
            "stale_acknowledgements": gap["stale"],
            "masked_refs": list(self.masked_refs),
            "modeled_coverage": self.report.get("modeled_coverage", 0.0),
            "excluded_unrenderable": list(
                self.report.get("excluded_unrenderable", [])),
            "round_trip_fidelity": (self.template_report or self.report).get(
                "round_trip_fidelity", 0.0),
            # What `complete` and the fidelity figure summarise, as counts:
            # a rounded percentage can read 100.0 with a line missing.
            "template_gaps": {
                "missing": (self.template_report or self.report or {}).get("missing_from_render", 0),
                "extra": (self.template_report or self.report or {}).get("extra_in_render", 0),
                "reordered": (self.template_report or self.report or {}).get("reordered_sections", 0)},
            "bootstrap": self.bootstrap,
            "intent_drift": self.intent_drift,
            "unsendable": list(self.unsendable),
            "rolled_back": self.rolled_back,
        }


def _unsendable_lines(rendered: str) -> tuple:
    """Lines of a render carrying bytes an IOS CLI cannot accept.

    The em dash on the first real deploy reached the device as
    ``description NSoT-managed b`` — three UTF-8 bytes, the first consumed, the
    rest of the line lost. ``merge_commands()`` refuses it before connecting,
    but only *after* an artifact has already reported ``deployable: True``. Two
    answers to "can this go out" that disagree is worse than either answer:
    the operator reads the first and the second only fires later.
    """
    from modules.nsot import normalize

    flagged = []
    for number, line in enumerate(rendered.splitlines(), 1):
        found = normalize.find_non_printable(line)
        if found:
            flagged.append(f"line {number}: "
                           f"{normalize.describe_non_printable(found)}")
    return tuple(flagged)


def build_artifact(device: str, running_config: str, platform: str,
                   template: str = "", template_approved: bool = False,
                   host_vars: dict = None, bootstrap: bool = False,
                   template_root: str = "", rolled_back: dict = None,
                   bootstrap_reason: str = "") -> RenderArtifact:
    """The only constructor. Always validates; always renders masked.

    *running_config* is a **captured** config — a golden file or a stored
    backup. Nothing here opens a session to a device.

    *host_vars* is **committed intent** when the caller has it. Two reports come
    out of that:

    * :attr:`RenderArtifact.report` compares the capture against the render
      **from intent**. Once intent may differ from the device, this measures
      drift, and a difference is the change waiting to be deployed.
    * :attr:`RenderArtifact.template_report` compares the capture against the
      render from the capture's own parse. That measures the *template*, is
      unaffected by an intent edit, and is therefore the half that can gate.

    When no intent is supplied the two are the same object and nothing changes
    from the pre-intent behaviour.
    """
    from modules.nsot import roundtrip
    from modules.nsot.parsers import get_parser

    parser = get_parser(platform)
    from_capture = parser.parse(running_config)
    parsed = host_vars if host_vars is not None else from_capture
    resolved_platform = parsed.get("platform", platform)

    # Every reference the document names (`hostvars.named_refs`): `secret_refs` alone left out
    # an account added under `users`, so the operands' list lacked the very reference that
    # failed (C2284, 2026-11-01).
    from modules.nsot.hostvars import named_refs
    masked_refs = tuple(sorted(set((parsed.get("secrets") or {}).keys())
                               | set(named_refs(parsed))))

    # Validate against the TRUE render. Masking replaces every secret with a
    # placeholder, so comparing a masked render against the real config would
    # report each secret line as both missing and invented — a validation
    # result that says nothing about the template.
    #
    # The unmasked render is a local only: it is never stored on the artifact,
    # never returned, and never written to disk. `intended/` and the preview
    # both get the masked one.
    # Every render in this function goes through the SAME tree. The previous
    # version always used the built-in seeds while approval validated the
    # repo's own library, so an edited template was approved and a different
    # one deployed — a gate measuring something other than what ships.
    render_kwargs = {"template_name": (template or "base.j2").split("/")[-1]}
    if template_root:
        render_kwargs["template_root"] = template_root

    truthful = roundtrip.render(parsed, resolved_platform, **render_kwargs)
    report = roundtrip.compare(running_config, truthful, parsed, platform=resolved_platform)
    # With no intent the template report is this same render, but its question is whether the
    # template reproduces the capture, every line of it: the printed defaults `report` leaves
    # out for its platform (Intent-Match's question) are compared there, so a template dropping
    # one never passes (the review of Restore or keep's first slice).
    from modules.nsot import platform_defaults
    every_line = (roundtrip.compare(running_config, truthful, parsed)
                  if host_vars is None and any(rule[0] == resolved_platform
                                               for rule in platform_defaults.PRINTED)
                  else None)
    # Measured on the TRUTHFUL render, never the masked one: the mask is U+2022,
    # so a masked render is non-ASCII by construction and would report every
    # secret line as unsendable.
    unsendable = _unsendable_lines(truthful)
    # The references with no value, as the truthful render placed them (C2332, the operator's
    # walk: the preview drew `secret ••••••••` for a reference with no value, as if one
    # were stored). The masked render masks only those that resolved.
    no_value = set(_MISSING_REF.findall(truthful))
    del truthful

    if host_vars is None:
        template_report = every_line or report
    else:
        capture_platform = from_capture.get("platform", platform)
        capture_render = roundtrip.render(from_capture, capture_platform,
                                          **render_kwargs)
        template_report = roundtrip.compare(running_config, capture_render,
                                            from_capture)
        del capture_render

    # A reference with no value renders as its placeholder (`roundtrip.render`'s
    # `<missing-secret:<name>>`), never as the mask a stored value gets.
    rendered = roundtrip.render(parsed, resolved_platform,
                                secret_lookup=lambda name: None if name in no_value else MASK,
                                **render_kwargs)

    return RenderArtifact(
        device=device or parsed.get("hostname", ""),
        platform=resolved_platform,
        template=template or f"{resolved_platform}/base.j2",
        rendered_masked=rendered,
        report=report,
        host_vars=parsed,
        template_approved=bool(template_approved),
        masked_refs=masked_refs,
        bootstrap=bool(bootstrap),
        bootstrap_reason=bootstrap_reason or "",
        template_report=template_report,
        template_root=template_root or "",
        unsendable=unsendable,
        rolled_back=rolled_back,
        capture_credentials=credential_lines(running_config),
    )


def host_vars_fingerprint(host_vars: dict) -> str:
    """Stable hash of a device's host_vars, for the approval binding fingerprint."""
    from modules.nsot.hostvars import to_yaml
    return hashlib.sha256(to_yaml(host_vars).encode("utf-8")).hexdigest()[:16]
