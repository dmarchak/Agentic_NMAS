"""nsot/restore.py

Restoring devices to a previous golden config.

Restore **never pushes directly**. It creates one approval-queue item per
device, so a human reviews each change. Stale devices — devices that have
disappeared from a NetBox-sourced list — are **skipped and named**, never
silently omitted: a partial restore the operator did not know about is worse
than a refused one.
"""

import logging
import os

from modules.nsot import repo as _repo
from modules import yaml_load

log = logging.getLogger(__name__)


def _repo_for(list_name: str) -> str:
    from modules.config import get_list_data_dir
    return os.path.join(get_list_data_dir(list_name), "config_repo")


def _devices_of(list_name: str) -> list:
    """The inventory of *list_name* — not of whichever list happens to be active.

    These functions took ``list_name``, used it for the repo, and then read the
    devices from ``get_current_device_list()``. The signature advertised a
    capability the body did not honour: pass a list that is not the active one
    and you get list A's stored configs matched against list B's device rows —
    B's management addresses, B's credentials, B's platform mapping.

    Latent, because every caller happened to pass the active list. It is the
    more dangerous of the two shapes the audit found, because nothing looks
    wrong at the call site.
    """
    from modules.config import get_list_data_dir
    from modules.device import load_saved_devices

    return load_saved_devices(os.path.join(get_list_data_dir(list_name),
                                           "devices.csv"))


class WithdrawnBaseline(Exception):
    """The ref is a baseline a person withdrew: it is never re-applied."""

    def __init__(self, record: dict):
        self.record = record
        super().__init__(f"{record['tag']} is withdrawn ({record['decided']}, "
                         f"{record['by']}): {record['why']}. It is not re-applied; "
                         "nothing was sent.")


def build_targets(list_name: str, ref: str, devices: list = None,
                  un_onboard: list = None, authorise: dict = None) -> tuple:
    """``(targets, skipped)`` for a re-apply of *ref*. Reads only.

    **Scope is declared, not remembered.** Every read goes through a
    ``RefSource`` constructed with ``golden/`` and ``host_vars/`` and nothing
    else, so asking for ``templates/``, ``bindings.yml`` or ``.approvals.json``
    raises rather than returning content. Templates are code; rolling them back
    to restore a *network* would silently revert template fixes, including this
    week's. The allowlist is a constructor argument precisely so a second
    restore path has to say what it needs at its own call site.

    **Device and intent are one unit per device.** A device is either restored
    with its intent from the same ref, or not restored at all — restoring the
    configuration while committed intent still describes something else leaves
    the device fighting the next plan.
    """
    import os as _os

    from modules.inventory import is_stale, stale_message
    from modules.nsot.deploy import RestoreTarget
    from modules.nsot.platform import platform_for_device
    from modules.nsot import authorisation as _authorisation

    repo = _repo_for(list_name)
    # A withdrawn baseline (record_exceptions, C70) is refused where the ref
    # is READ, so every screen that re-applies one meets the same refusal.
    withdrawn = _repo.withdrawn_ref(repo, ref)
    if withdrawn:
        raise WithdrawnBaseline(withdrawn)
    # Declared, not remembered: intent restore needs host_vars/ and says so.
    source = _repo.RefSource(repo, ref, allow=("golden/", "host_vars/"))
    at_ref = source.devices()
    if not at_ref:
        return [], [{"hostname": "", "reason": f"no saved configs at '{ref}'"}]

    wanted = set(devices) if devices else set(at_ref)
    rows = {d.get("hostname", ""): d for d in _devices_of(list_name)}

    targets, skipped = [], []

    # THE INVENTORY IS THE POPULATION (register C23). This lived in
    # `plan_restore()`, which no route called, while the preview the operator
    # confirms from iterated the REF: a device onboarded after the tag was
    # absent from it entirely, not skipped and not named, and the summary read
    # "9 of 9" over a ten-device fleet. It is here now because this is what
    # the preview and the apply both call; `plan_restore()` is gone, so there
    # is one computation rather than a correct one nobody reads.
    if not devices:                   # a whole-baseline restore
        for name in sorted(set(rows) - set(at_ref)):
            skipped.append({
                "hostname": name, "ip": rows[name].get("ip", ""),
                "reason": "not in this fleet snapshot",
                "detail": (f"'{ref}' predates this device, so it holds no "
                           "saved config for it. Restoring will leave it "
                           "exactly as it is, which is correct, and is why "
                           "this fleet snapshot is a PARTIAL restore point for the "
                           "current fleet."),
                "not_at_ref": True})
    else:                             # a scoped restore: name what was asked
        for name in sorted(set(devices) - set(at_ref)):
            skipped.append({
                "hostname": name, "ip": rows.get(name, {}).get("ip", ""),
                "reason": f"no saved config at {ref}",
                "detail": ("You asked for this device and the ref holds no "
                           "saved config for it, so nothing will be sent to "
                           "it."),
                "not_at_ref": True})

    for hostname in sorted(at_ref):
        if hostname not in wanted:
            continue
        row = rows.get(hostname)
        if not row:
            skipped.append({"hostname": hostname,
                            "reason": "not in the current device list"})
            continue
        mgmt_ip = row.get("ip", "")
        if is_stale(mgmt_ip, list_name):
            skipped.append({"hostname": hostname, "ip": mgmt_ip,
                            "reason": "no longer in NetBox for this list",
                            "detail": stale_message(mgmt_ip, list_name)})
            continue

        stored = source.golden(hostname)
        if stored is None:
            skipped.append({"hostname": hostname, "ip": mgmt_ip,
                            "reason": f"no saved config at {ref}"})
            continue

        platform = platform_for_device(row)
        ref_intent_text = source.read(f"host_vars/{hostname}.yml") or ""
        ref_intent = intent_at(source, hostname)

        if ref_intent is None:
            # Restoring the device while its committed intent still says
            # something else recreates the fight-itself loop; removing the
            # intent is an un-onboarding nobody asked for. Skipping changes
            # neither half and says so — consistent with a stale device.
            if hostname not in set(un_onboard or []):
                skipped.append({
                    "hostname": hostname, "ip": mgmt_ip,
                    "reason": f"no committed intent at {ref}",
                    "detail": ("This ref predates the device's onboarding. "
                               "Restoring its configuration while current "
                               "intent says something else would make the next "
                               "plan offer to undo the restore. Tick "
                               "'un-onboard' to remove the committed intent as "
                               "well — a forward commit, recoverable from git "
                               "history."),
                    "un_onboardable": True})
                continue

        gaps = []
        if ref_intent is not None:
            gaps = validate_restored_intent(repo, hostname, ref_intent,
                                            stored, platform, ref=ref)
        if gaps:
            skipped.append({"hostname": hostname, "ip": mgmt_ip,
                            "reason": "this ref's intent is not usable today",
                            "detail": "; ".join(gaps)})
            continue

        from routes.deploy import _captured_config
        captured = _captured_config(repo, hostname)
        targets.append(RestoreTarget(
            device=hostname, platform=platform,
            target_config=stored, captured=captured, ref=ref, device_row=row,
            ref_intent=ref_intent, ref_intent_text=ref_intent_text,
            un_onboard=(ref_intent is None),
            # Per device, and only authorisations whose reason has the shape
            # of one: the target's own check (C79) honours nothing else.
            authorised=tuple(_authorisation.valid_keys(
                (authorise or {}).get(hostname) or []))))

    return targets, skipped


def coverage(list_name: str, devices: list = None, skipped: list = None) -> dict:
    """The denominator a restore preview states, and whether the ref is partial.

    A whole-baseline restore is a claim about the FLEET, so its denominator is
    the inventory. A scoped restore is a claim about the devices selected, so
    the others are not "missing" from it.
    """
    inventory = _devices_of(list_name)
    if devices:
        return {"inventory_size": len(inventory), "partial": False,
                "denominator": len(set(devices)),
                "scope_words": "you selected"}
    return {"inventory_size": len(inventory),
            "partial": any(s.get("not_at_ref") for s in (skipped or [])),
            "denominator": len(inventory),
            "scope_words": "in this list"}


def intent_at(source, hostname: str):
    """The device's committed intent at the ref, or ``None`` if it had none."""
    from modules.nsot import hostvars

    raw = source.read(f"host_vars/{hostname}.yml")
    return hostvars.from_yaml(raw) if raw else None


def golden_user_lines(repo: str, ref: str, hostname: str):
    """Normalized ``username`` lines from this device's golden at *ref*.

    ``None`` when there is no golden there at all, which is a different answer
    from "no username lines" and must not be confused with it.
    """
    from modules.nsot.repo import git

    rc, text, _err = git(repo, "show", f"{ref}:golden/{hostname}.cfg")
    if rc != 0:
        return None
    return sorted(" ".join(line.split()) for line in text.splitlines()
                  if line.startswith("username "))


def baseline_credential_gaps(repo: str, ref: str, list_name: str,
                             hosts: list) -> dict:
    """Which devices' credentials does *ref* predate? MEASURED, not inferred.

    The first version asked whether the secret_ref NAME in the ref's intent
    still existed in the credential store. That is a proxy, and it failed on
    the case it most needed to catch.

    The routers' rotation renamed the ref (``user_admin_password`` ->
    ``user_admin_secret``), so the name disappeared and the check fired. The
    switches' rotation kept ``user_admin_secret`` and changed only the VALUE,
    so the name was still there and the check reported "credentials current"
    for four baselines that predate all four switch rotations.

    That is the dangerous direction. On these switches a secret replaces a
    secret cleanly — measured — so re-applying such a baseline would push the
    old ``secret 5`` line, every switch would accept it, and this tool, which
    holds the new password, would lose SSH to all four. No device refusal, and
    the intent-side guard silent because the name matched. Every future
    rotation would have been invisible too, the routers now being on
    ``user_admin_secret`` as well.

    So compare the thing itself: the device's ``username`` lines as this ref
    stored them against as HEAD stores them. A difference means re-applying
    would change the credential, whatever the refs are called.

    Returns::

        {"stale":     {host: {"at_ref": "...", "at_head": "..."}},
         "refused":   [hosts],   # the intent guard WOULD stop these
         "guarded":   [hosts],   # the credential guard WOULD stop these
         "silent":    [hosts],   # stale AND nothing would stop it
         "no_golden": [hosts],
         "checked":   n}

    ``silent`` is the set that matters. A stale device the restore already
    refuses is a nuisance; a stale device it does not refuse is a lockout.
    ``guarded`` is the stale devices the restore's own guards refuse, asked
    of a real ``RestoreTarget``: a rewritten account (C75) or one ADDED back
    (C79, unless its line is authorised with a stated reason). With both in
    place ``silent`` is empty, and tests assert it on real fleet configs.
    """

    from modules.nsot.repo import git

    def kind(lines):
        if not lines:
            return "none"
        parts = lines[0].split()
        for keyword in ("secret", "password"):
            if keyword in parts:
                return f"{keyword} {parts[parts.index(keyword) + 1]}"
        return "?"

    stale, refused, no_golden = {}, [], []
    for host in hosts:
        at_ref = golden_user_lines(repo, ref, host)
        at_head = golden_user_lines(repo, "HEAD", host)
        if at_ref is None or at_head is None:
            no_golden.append(host)
            continue
        if at_ref != at_head:
            stale[host] = {"at_ref": kind(at_ref), "at_head": kind(at_head)}

        # Separately: would validate_restored_intent() refuse this device?
        # That is the existing intent-side guard, and knowing whether it
        # covers a stale device is the difference between a nuisance and a
        # lockout.
        rc, text, _err = git(repo, "show", f"{ref}:host_vars/{host}.yml")
        if rc != 0 or not (text or "").strip():
            continue
        try:
            intent = yaml_load.safe_load(text) or {}
        except Exception:                      # noqa: BLE001
            continue
        from modules.nsot.hostvars import named_refs, stored_value
        # THE resolution hydration uses (`hostvars.stored_value`), so this asks exactly what
        # `validate_restored_intent` asks (C2657: a read-only account's reference resolves from
        # its own store).
        missing = [r for r in named_refs(intent) if not stored_value(list_name, host, r)]
        if missing:
            refused.append(host)

    # Would the restore's own credential guard refuse it (C75)? Asked of the
    # REAL target the restore builds, never assumed from the guard existing:
    # remove the guard and `silent` comes back, which is the point.
    guarded = []
    for host in stale:
        from modules.nsot.deploy import RestoreTarget

        _rc1, at_ref_text, _e1 = git(repo, "show", f"{ref}:golden/{host}.cfg")
        _rc2, at_head_text, _e2 = git(repo, "show", f"HEAD:golden/{host}.cfg")
        target = RestoreTarget(device=host, platform="", target_config=at_ref_text,
                               captured=at_head_text, ref=ref)
        # C75 refuses a rewritten account; C79 refuses one ADDED back (the
        # shape `silent` named before C79 was built). Both asked of the target.
        if target.credential_would_change or target.reintroduced_secrets:
            guarded.append(host)

    return {"stale": stale, "refused": sorted(refused),
            "guarded": sorted(guarded),
            "silent": sorted(set(stale) - set(refused) - set(guarded)),
            "no_golden": sorted(no_golden), "checked": len(hosts)}


def later_saves_words(later: dict) -> str:
    """What re-applying a moment takes back, from `repo.later_saves`' row for one device
    (C1455, C1456): how many later saves of its config, the newest by its time (an ISO
    instant the page's `times` filter draws in the viewer's zone) and commit; "" with none."""
    n = (later or {}).get("count") or 0
    if not n:
        return ""
    newest = later.get("newest") or {}
    return (f"Takes back {n} later save{'s' if n != 1 else ''} of its saved config"
            + (f", the newest {newest['when']} ({newest['sha']})" if newest.get("sha") else "")
            + ": what they changed returns to this moment's; lines they only added stay "
              "(merge-only)")


def bootstrap_moment_words(hostname: str) -> str:
    """Why a moment whose committed intent is only onboarding's bootstrap cannot be restored
    from, for a person (C484): the chooser's greyed moment and the plan's refusal say it."""
    return (f"this moment is before {hostname}'s intent was seeded: its committed intent was "
            "only the bootstrap onboarding wrote, so there is nothing to restore from")


def bootstrap_at(repo: str, ref: str, hostname: str) -> bool:
    """Whether *hostname*'s committed intent at *ref* is only onboarding's bootstrap
    (`hostvars.is_bootstrap_only`); False when it had none (the un-onboard case) or the read
    fails, which the plan then judges as before. One `git show`."""
    from modules.nsot import hostvars
    from modules.nsot.repo import git

    rc, out, _err = git(repo, "show", f"{ref}:host_vars/{hostname}.yml")
    if rc != 0 or not out.strip():
        return False
    try:
        return hostvars.is_bootstrap_only(hostvars.from_yaml(out))
    except Exception:                                 # noqa: BLE001 (the plan judges it)
        return False


def validate_restored_intent(repo: str, hostname: str, intent: dict,
                             stored_golden: str, platform: str, ref: str = "") -> list:
    """Plan-time gaps between old intent and the CURRENT tooling.

    Two ways a ref's intent can be unusable today, both refused here rather
    than discovered mid-batch:

    * **It no longer round-trips.** The schema and the templates have moved
      since older refs. Rendering the ref's intent through *today's* template
      must reproduce the ref's golden — otherwise restoring that intent
      immediately produces a plan proposing changes nobody asked for.
    * **A secret it names is gone.** The credential store is unversioned, so a
      ref can reference a secret since rotated away or never present on this
      installation. The render emits ``<missing-secret:…>``, which
      ``assert_no_mask`` catches at deploy — naming the device and the ref at
      plan time is the difference between a refusal and a failed batch.
    """
    from modules.nsot import hostvars, profile as _profile, roundtrip

    if hostvars.is_bootstrap_only(intent):
        # C484: refused in Jinja's words ("'dict object' has no attribute 'services'") where
        # the moment is simply from before the device's intent was seeded.
        return [bootstrap_moment_words(hostname)]
    gaps = []
    list_name = hostvars.list_name_for_repo(repo)

    # The ref's intent with the profile AS IT WAS AT THE REF (P.9): the ref's
    # golden was produced by both, and today's profile would add or change
    # what that moment inherited.
    try:
        intent = _profile.effective_for(repo, list_name, hostname, intent, platform,
                                        ref=ref or "HEAD")
    except _profile.ProfileRefused as exc:
        gaps.append(f"the monitoring profile at this ref cannot be used: {exc}")
        return gaps

    for ref_name in hostvars.named_refs(intent):
        # THE resolution hydration uses (C2657: a read-only account's reference included).
        if not hostvars.stored_value(list_name, hostname, ref_name):
            gaps.append(f"secret '{ref_name}' is named by this ref's intent but "
                        "is not in the credential store for this list")

    try:
        live = hostvars.hydrate_secrets(intent, hostname, list_name)
        # Through the device's BOUND template in the network's library, as
        # the deploy renders it (C239): this rendered the built-in base.j2
        # whatever the device was bound to.
        from modules.nsot import templates_repo
        src = templates_repo.render_source(repo, hostname, live.get("platform", platform))
        rendered = roundtrip.render(live, live.get("platform", platform),
                                    template_root=src["root"], template_name=src["name"])
    except Exception as exc:                  # noqa: BLE001
        gaps.append(f"this ref's intent does not render through the current "
                    f"template: {exc}")
        return gaps

    report = roundtrip.compare(stored_golden, rendered, live)
    if report["missing_from_render"] or report["extra_in_render"]:
        sample = [m["line"] for m in report["details"]["missing"][:2]] + \
                 [e["line"] for e in report["details"]["extra"][:2]]
        gaps.append(
            f"this ref's intent no longer reproduces its own saved config through "
            f"the current template ({report['missing_from_render']} missing, "
            f"{report['extra_in_render']} invented): " + "; ".join(sample))
    return gaps


