"""THE deploy plan and apply — Phase 3c. **No blueprint** since 7.8.

Flow: **plan** (`plan_devices`: per-device diff and deployability, read-only) → a person
confirms → **apply** (`apply_batch`, `run_targets`: fresh capture, drift check, push, verify,
golden save). Nothing is pushed without a confirmation bound to what the person saw.

Today's deploy wizard and its two routes (POST /deploy/plan, POST /deploy/apply) left at 7.8 on
2026-10-17 (P7-25; restore point tag `pre-remove/v1-onboarding`). Every caller is v2's or a
job's: the device page's Deploy… (`routes/device_v2.py`); the batch Apply's page, which applies
the monitoring profile too (`routes/v2.py`); `modules/deploy_job.py`, the job each confirm
runs; the restore plan, Re-apply… included (`routes/golden.py`, `modules/nsot/restore.py`);
and the intent core (`routes/templatize.py`).
"""

import hashlib
import logging

from modules import words as W
import os
import threading

from flask import request

from modules.identity import request_actor

log = logging.getLogger(__name__)


def _repo_for(list_name: str) -> str:
    from modules.config import get_list_data_dir
    return os.path.join(get_list_data_dir(list_name), "config_repo")


def _capture_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]


def _captured_config(repo: str, hostname: str) -> str:
    """The device's captured golden config, resolved through the manifest.

    Manifest first, legacy listing second. The previous version discovered the
    device by scanning ``golden_configs/`` for a matching hostname and then fed
    that IP to ``_load_golden_config_file()``. So identity came from the
    deprecated store even though content came from the repo — and emptying
    ``golden_configs/``, which the migration explicitly permits, would have
    reported "no golden config for this device" for every device that has one.
    """
    return _captured_record(repo, hostname)["text"] or ""


def _captured_record(repo: str, hostname: str) -> dict:
    """The device's golden AS COMMITTED (C104), with why not: ``text`` None
    and ``refused`` naming the path when a golden exists and is refused. The
    deploy plan diffs against this and binds its capture hash to it, so it
    read the working file until the second pass of C104's fix."""
    from modules.nsot import manifest as _m
    from modules.nsot.repo import committed_golden_for

    entry = _m.find_by_name(repo, hostname)[1]
    record = committed_golden_for(repo, entry)
    if record["text"] is not None or record["refused"]:
        return record

    import os as _os

    from modules.goldens import _golden_record, _list_golden_configs, _nsot_repo_dir
    # The legacy `golden_configs/` store is the ACTIVE list's: never the answer for another
    # list's repository (C498: it read another network's golden as this one's).
    if _os.path.abspath(repo) != _os.path.abspath(_nsot_repo_dir()):
        return record
    legacy = next((e for e in _list_golden_configs()
                   if e.get("hostname") == hostname), None)
    if legacy is None:
        return record
    return _golden_record(legacy["device_ip"])


#: `build_artifact`'s answers, reused for the same inputs (the speed pass, round 2: a heal's
#: apply rendered again, 3.3 to 4.5 s, the artifact its plan had rendered a second before).
#: Keyed by a digest of EVERY input the render reads (`_render_digest`): the capture, the
#: platform, the template's name and approval, the hydrated intent, the bootstrap facts, the
#: rolled-back note, and each file of the template tree with its content. Every input is still
#: gathered again at apply (git, inventory, profile, secrets), so a changed input is a new
#: digest and renders again; the apply's recompute and hash check run on the artifact as
#: before. In memory only, bounded by age and count; the digest is a hash, and the artifact
#: is the frozen `RenderArtifact` the render returns.
_RENDERED_S = 300
_RENDERED_MAX = 32
_rendered: dict = {}
_rendered_lock = threading.Lock()


def _tree_digest(root: str, h) -> None:
    """Each file under *root*, by its relative path and content, into *h* (the template
    library: an include or a pack read from it is a render input too)."""
    if not root or not os.path.isdir(root):
        h.update(b"\0no-tree\0" + str(root or "").encode())
        return
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in sorted(files):
            path = os.path.join(base, name)
            h.update(os.path.relpath(path, root).encode("utf-8", "replace") + b"\0")
            with open(path, "rb") as fh:
                h.update(hashlib.sha256(fh.read()).digest())


def _render_digest(hostname: str, captured: str, platform: str, kw: dict) -> str:
    """A digest of everything `build_artifact` reads for one device (`_rendered`)."""
    import json

    h = hashlib.sha256()
    h.update(json.dumps([hostname, platform, captured,
                         {k: v for k, v in sorted(kw.items()) if k != "template_root"}],
                        sort_keys=True, default=repr).encode("utf-8", "replace"))
    root = kw.get("template_root") or ""
    h.update(b"\0root\0" + str(root).encode())
    from modules.nsot import roundtrip
    _tree_digest(root or roundtrip.TEMPLATE_ROOT, h)
    return h.hexdigest()


def _build_once(hostname: str, captured: str, platform: str, **kw):
    """`build_artifact`, or the artifact it built for the same inputs within `_RENDERED_S`."""
    import time as _time

    from modules.nsot.render_artifact import build_artifact

    try:
        key = _render_digest(hostname, captured, platform, kw)
    except Exception as exc:                       # noqa: BLE001 (no digest: render, said)
        log.info("deploy: %s's render inputs could not be digested (%s); rendering", hostname,
                 exc)
        return build_artifact(hostname, captured, platform, **kw)
    now = _time.time()
    with _rendered_lock:
        held = _rendered.get(key)
        if held and now - held[0] < _RENDERED_S:
            return held[1]
    artifact = build_artifact(hostname, captured, platform, **kw)
    with _rendered_lock:
        for k in [k for k, v in _rendered.items() if now - v[0] >= _RENDERED_S]:
            _rendered.pop(k, None)
        while len(_rendered) >= _RENDERED_MAX:
            _rendered.pop(min(_rendered, key=lambda k: _rendered[k][0]), None)
        _rendered[key] = (now, artifact)
    return artifact


def _artifact_for(list_name: str, hostname: str):
    """Build the render artifact for one device.

    **Intent comes from committed host_vars, and from nowhere else.** Deriving
    it by parsing the device's own capture makes intent a function of current
    state, which guarantees an empty diff by construction — both sides of the
    comparison come from one source, so it cannot say anything. A device with
    no committed intent is marked ``bootstrap`` and refused, because treating
    its status quo as its goal is how a tool confidently pushes nothing and
    reports success.

    Template approval is a statement about the TEMPLATE (scheme 3, P.5): its
    closure hash. Whether this device is reproduced faithfully is this plan's
    own ``template_report``, which gates here, per device, with the lines
    named; editing one device's intent cannot revoke the template.
    """
    from modules.nsot import approval, hostvars, templates_repo

    repo = _repo_for(list_name)
    record = _captured_record(repo, hostname)
    captured = record["text"] or ""
    if not captured:
        # A refused golden is not "no golden": saying so would send the
        # reader to save one that is already there.
        return None, (f"golden refused: {record['refused']}" if record["refused"]
                      else "no golden config for this device")

    # The row comes from THIS list's inventory (C215): it came from the ACTIVE
    # list's, so a plan for list B read list A's row, and a device with no row
    # there took `platform_for_device({})`, measured as `cisco_ios`: the plan
    # chose the IOS template for an IOS-XE device. A device the list does not
    # hold is refused by name; a lookup that misses never picks a default.
    from modules.nsot.restore import _devices_of
    device = next((d for d in _devices_of(list_name) if d.get("hostname") == hostname), None)
    if device is None:
        return None, (f"{hostname} is not in {list_name}'s inventory, so its platform, and "
                      "the template to render it with, are unknown")
    from modules.nsot.platform import platform_for_device
    platform = platform_for_device(device)

    # The one resolver (C239): the bound template in the network's library.
    source = templates_repo.render_source(repo, hostname, platform)
    template = source["template"]

    committed = hostvars.read_committed(repo, hostname)
    # A committed intent that is only onboarding's bootstrap is bootstrap too,
    # refused with its reason, never rendered (C154: it raised in the template).
    seed_only = committed is not None and hostvars.is_bootstrap_only(committed)
    bootstrap = committed is None or seed_only
    # THE NETWORK'S MONITORING PROFILE (P.9), inherited through the one
    # merge. A profile that cannot be read refuses the plan by name: rendering
    # without it would plan to leave the device without what every device
    # inherits, and look like a clean plan.
    from modules.nsot import profile as _profile
    try:
        effective = (None if bootstrap else
                     _profile.effective_for(repo, list_name, hostname, committed, platform,
                                            role=(device.get("role") or "").strip()))
    except _profile.ProfileRefused as exc:
        # A layer that cannot merge is the shared settings' refusal, in its own words (C4660:
        # it was said as the monitoring profile's); the profile's own keeps the profile's.
        from modules.nsot.intent_layers import LayersRefused
        if isinstance(exc, LayersRefused):
            return None, str(exc)
        return None, f"the network's monitoring profile cannot be used: {exc}"
    # Names become values here and only here, in memory, as late as possible.
    intent = (None if bootstrap else
              hostvars.hydrate_secrets(effective, hostname, list_name))

    # Scheme 3 (P.5): approval is the template's closure hash alone, so no
    # bound device's host_vars are needed here. Building them was a full
    # render of EVERY device bound to the template on every plan, for a
    # fingerprint that no longer reads them.
    approved = approval.is_approved(repo, template)

    common = dict(template=template, template_approved=approved,
                  host_vars=intent, bootstrap=bootstrap,
                  bootstrap_reason=hostvars.BOOTSTRAP_ONLY_REASON if seed_only else "",
                  template_root=source["root"])
    artifact = _build_once(hostname, captured, platform, **common)

    # A standing rolled-back note blocks only while the program a fresh plan
    # would send is the one that failed. Computing it needs a rendered
    # artifact, so the artifact is built once to get the program and rebuilt
    # carrying the note — a second render on the plan path, which is not hot,
    # in exchange for a block that cannot be lifted by an unrelated edit.
    if hostvars.rolled_back_note(repo, hostname) is not None:
        note = hostvars.rolled_back_note(
            repo, hostname, _current_program(artifact, captured))
        if note is not None:
            artifact = _build_once(hostname, captured, platform,
                                   rolled_back=note, **common)
    return (artifact, captured, device), ""


def _current_program(artifact, captured: str) -> list:
    """What a fresh plan would send, or ``[]`` if it cannot be computed."""
    from modules.nsot.deploy import render_for_deploy

    try:
        rendered = render_for_deploy(
            artifact.host_vars, artifact.platform,
            template_root=getattr(artifact, "template_root", "") or None,
            template_name=(artifact.template or "base.j2").split("/")[-1])
        # The program a plan sends, re-creates included (with no removal
        # selected): a rolled-back re-create is recorded as its program, and
        # merge_commands alone would never contain it, lifting its own block.
        full = _program(rendered, captured, [], None, getattr(artifact, "platform", ""))
        return list(full["commands"])
    except Exception as exc:                  # noqa: BLE001
        # Cannot tell whether this is the failed program. Keep the block:
        # an unreadable answer is not a clean bill of health.
        log.warning("deploy: could not recompute %s's program to test the "
                    "rolled-back note (%s) — keeping the block", artifact.device, exc)
        return list((artifact.rolled_back or {}).get("commands") or [])


#: How many of the device's captures back a pending line's departure is looked for (C1820).
DEPARTURE_GOLDENS = 5


def _attribute_additions(repo: str, hostname: str, artifact, captured: str,
                         to_add: list) -> dict:
    """The plan's attribution (`_attribution_parts`), with the pending lines the device had
    and lost told apart as departures (`_split_departures`, C1820)."""
    return _split_departures(repo, hostname, artifact, captured,
                             _attribution_parts(repo, hostname, artifact, captured, to_add))


def _split_departures(repo: str, hostname: str, artifact, captured: str, result: dict) -> dict:
    """C1820 (the operator's Walk 3: a deploy restoring a description a person had changed
    on the device listed it as "already pending before it", tied to an earlier commit): a
    pending line the device HAD at one of its recent captures, measured by the same merge
    against each kept golden, newest first, is a departure, not a line waiting on an older
    edit. ``departures`` is ``[{"at", "source", "lines"}]``: when the capture that first
    lacked it was committed and its recorded source ("" for today's read, not yet
    committed); those lines leave ``pre_existing``. Unreadable history leaves the
    attribution as it was and says so in its note."""
    from modules.nsot import repo as _repo
    from modules.nsot.deploy import merge_diff, render_for_deploy

    result["departures"] = []
    pending = list(result.get("pre_existing") or [])
    if not pending:
        return result
    try:
        rendered = render_for_deploy(
            artifact.host_vars, artifact.platform,
            template_root=getattr(artifact, "template_root", "") or None,
            template_name=(artifact.template or "base.j2").split("/")[-1])
        history = _repo.golden_history(repo, hostname, limit=DEPARTURE_GOLDENS)
        # The capture each pending line was missing from, newer to older: today's read first.
        lacked = {l: {"at": "", "source": ""} for l in pending}
        found = {}
        for g in history:
            text = _repo.golden_at(repo, hostname, g["sha"])
            if text is None:
                break
            still = set(merge_diff(rendered, text)["to_add"])
            for l in list(lacked):
                if l not in still:
                    found[l] = lacked.pop(l)
            for l in lacked:
                lacked[l] = {"at": g["timestamp"], "source": g["source"]}
            if not lacked:
                break
    except Exception as exc:                  # noqa: BLE001
        log.warning("deploy: the departures could not be told apart for %s: %s", hostname, exc)
        result["note"] = ((result.get("note") + "; ") if result.get("note") else "") + \
            f"whether a pending line is a departure could not be read: {exc}"
        return result
    groups = {}
    for l in pending:
        if l in found:
            key = (found[l]["at"], found[l]["source"])
            groups.setdefault(key, []).append(l)
    result["departures"] = [{"at": at, "source": src, "lines": lines}
                            for (at, src), lines in groups.items()]
    result["pre_existing"] = [l for l in pending if l not in found]
    return result


def _attribution_parts(repo: str, hostname: str, artifact, captured: str,
                       to_add: list) -> dict:
    """Split ``to_add`` into what this intent edit explains and what it does not.

    The deploy is **merge-only**, which means it pushes every line the render
    has and the device lacks — not only the line the operator changed. If
    anyone touched the device since the capture, or an earlier intent edit was
    never deployed, those lines ride along in the same push. Merge-only is the
    right safety property and this is its cost: the change you confirm is not
    necessarily the change you made.

    Attribution is measured, not guessed: render the **previous** committed
    intent against the same capture and diff the two addition sets. Lines
    present in both were already going to be pushed before this edit existed.
    """
    from modules.nsot import hostvars, roundtrip
    from modules.nsot.deploy import merge_diff

    change = hostvars.intent_change(repo, hostname)
    result = {"intent_commit": change.get("sha", ""),
              "intent_subject": change.get("subject", ""),
              "intent_diff": change.get("diff", ""),
              "from_this_edit": list(to_add),
              "pre_existing": [],
              "attributable": True}

    previous_sha = change.get("previous_sha") or ""
    if not previous_sha:
        # First intent commit for this device: there is no earlier render to
        # compare against, so nothing can be attributed. Say so rather than
        # claiming every line is the operator's.
        result["attributable"] = not to_add
        result["from_this_edit"] = []
        result["pre_existing"] = list(to_add)
        result["note"] = ("first committed intent for this device — no earlier "
                          "render to attribute against")
        return _split_profile(repo, hostname, artifact, captured, to_add, result)

    previous = hostvars.committed_at(repo, hostname, previous_sha)
    if previous is None:
        result["attributable"] = False
        result["note"] = f"could not read host_vars at {previous_sha[:8]}"
        return _split_profile(repo, hostname, artifact, captured, to_add, result)

    try:
        render_kwargs = {
            "template_name": (artifact.template or "base.j2").split("/")[-1]}
        if getattr(artifact, "template_root", ""):
            render_kwargs["template_root"] = artifact.template_root
        before = roundtrip.render(
            hostvars.hydrate_secrets(previous, hostname,
                                     hostvars.list_name_for_repo(repo)),
            artifact.platform, **render_kwargs)
    except Exception as exc:                  # noqa: BLE001
        log.warning("deploy: could not render previous intent for %s: %s",
                    hostname, exc)
        result["attributable"] = False
        result["note"] = f"previous intent did not render: {exc}"
        return _split_profile(repo, hostname, artifact, captured, to_add, result)

    already = set(merge_diff(before, captured)["to_add"])
    result["from_this_edit"] = [l for l in to_add if l not in already]
    result["pre_existing"] = [l for l in to_add if l in already]
    return _split_profile(repo, hostname, artifact, captured, to_add, result)


def _split_profile(repo: str, hostname: str, artifact, captured: str, to_add: list,
                   result: dict) -> dict:
    """The lines sent only because something under the device's own intent supplies them,
    measured as the lines its OWN intent, rendered alone, would not send, then told apart:
    ``from_layers`` (board FC, 22.1 (6); C2283), ``[{"label", "sha", "lines"}]`` in rank
    order, each line given to the first committed intent layer whose cumulative render (the
    layers up to it, the device's own on top) sends it; ``from_profile``, the rest, which only
    the network's monitoring profile (P.9) supplies. They leave the other two groups, so no
    inherited line is ever called "from this edit". No layer and no profile is ``[]`` each."""
    from modules.nsot import hostvars, intent_layers, profile as _profile, roundtrip
    from modules.nsot.deploy import merge_diff

    result["from_profile"], result["from_layers"] = [], []
    try:
        list_name = hostvars.list_name_for_repo(repo)
        doc = _profile.read_for(list_name, repo)["doc"]             # inherited where none (K11)
        own = hostvars.read_committed(repo, hostname)
        layers = intent_layers.read_layers(repo) if own is not None else []
        chosen = (sorted(intent_layers.applicable(layers, _profile._row_of(list_name, hostname)),
                         key=lambda c: intent_layers.RANKS.index(c[0])) if layers else [])
        if (not doc and not chosen) or own is None:
            return result
        if _profile.effective_for(repo, list_name, hostname, own, artifact.platform,
                                  doc=doc) == own:
            return result
        render_kwargs = {"template_name": (artifact.template or "base.j2").split("/")[-1]}
        if getattr(artifact, "template_root", ""):
            render_kwargs["template_root"] = artifact.template_root
        # The device's own intent alone, then each layer's lines: the first cumulative render
        # that sends them (a layer per render, a handful a device; the merge is the chain's
        # own, so what renders here is what the deploy rendered).
        intents = [own] + [intent_layers.merge(chosen[:k + 1], own)["doc"]
                           for k in range(len(chosen))]
        renders = [set(merge_diff(roundtrip.render(
                    hostvars.hydrate_secrets(i, hostname, list_name), artifact.platform,
                    **render_kwargs), captured)["to_add"]) for i in intents]
        own_add = renders[0]
        steps = [(label, s) for (_rank, label, _doc), s in zip(chosen, renders[1:])]
    except Exception as exc:                  # noqa: BLE001
        log.warning("deploy: the inherited lines could not be told apart for %s: %s",
                    hostname, exc)
        result["note"] = ((result.get("note") + "; ") if result.get("note") else "") + \
            f"the inherited lines could not be told apart: {exc}"
        return result
    inherited = [l for l in to_add if l not in own_add]
    given = set()
    for label, sent in steps:
        lines = [l for l in inherited if l in sent and l not in given]
        given.update(lines)
        if lines:
            rank, slug = next((r, s) for r, s, lab, _d in layers if lab == label)
            change = intent_layers.last_change(repo, intent_layers.layer_file(rank, slug), "HEAD")
            result["from_layers"].append({"label": label, "sha": change["sha"],
                                          "subject": change["subject"], "lines": lines})
    result["from_profile"] = [l for l in inherited if l not in given]
    result["from_this_edit"] = [l for l in result["from_this_edit"] if l not in inherited]
    result["pre_existing"] = [l for l in result["pre_existing"] if l not in inherited]
    return result


#: The deploy scopes: the device's whole intent (""), the monitoring
#: profile's lines (P.9 b), only its IP SLA probes (P.9 d4's add path), or
#: Coverage's combined deploy, both together (artboard A2).
SCOPES = ("", "profile", "ip_sla", "templates")

#: What each scoped action is, in the words of a refusal.
SCOPE_ACTION = {"profile": "applying the monitoring profile",
                "ip_sla": "sending the IP SLA probes",
                "templates": "deploying the missing monitoring templates"}
#: The batch golden commit's label, per scope.
SCOPE_DONE = {"profile": "after the monitoring profile was applied",
              "ip_sla": "after the IP SLA probes were sent",
              "templates": "after the missing monitoring templates were deployed"}


def _scoped(scope: str, list_name: str, hostname: str, artifact, intended: str, captured: str,
            device: dict) -> dict:
    """The intended config scoped by *scope*, with the groups a person reads.
    ONE dispatch for the plan, the apply's recompute and the path that
    connects."""
    from modules.nsot import ip_sla_policy, profile_apply
    if scope == ip_sla_policy.SCOPE:
        return ip_sla_policy.scoped(intended, captured, "the device's own intent (its IP SLA probes)")
    if scope == profile_apply.TEMPLATES:
        # The profile's lines and the device's own IP SLA probes, one program (A2).
        out = _profile_scope(list_name, hostname, artifact, intended, captured, device,
                             also=ip_sla_policy.is_ip_sla_line)
        sla = ip_sla_policy.scoped(intended, captured)
        out["by_section"]["ip_sla"] = sla["by_section"]["ip_sla"]
        out["sources"]["ip_sla"] = "the device's own intent (its IP SLA probes)"
        return out
    return _profile_scope(list_name, hostname, artifact, intended, captured, device)


#: How a state of the network's template reads in a "not sent" item.
_SEED_WORDS = {"stale": "an older shipped version, unedited: the shipped fix has not reached "
                        "this network",
               "edited_and_stale": "edited here, and the shipped file has moved since: a merge "
                                   "a person makes"}


def _unrendered(list_name: str, hostname: str, artifact, device: dict) -> list:
    """The profile's sections that apply to *hostname* and that its template renders NONE of
    (C565), each ``{"section", "text"}`` saying what is not sent and why. A committed section
    was inherited into effective intent and dropped by the network's template, and every plan
    said "nothing to send" while Propose said the device inherits it. ``[]`` when the profile
    cannot be read (the plan refuses that by name elsewhere) or the device has no intent."""
    from modules.nsot import hostvars, profile as _profile, profile_apply, templates_repo
    from modules.preview_confirm import PROFILE_SECTION_WORDS

    repo = _repo_for(list_name)
    try:
        doc = _profile.read_for(list_name, repo)["doc"]             # inherited where none (K11)
    except _profile.ProfileRefused:
        return []
    own = hostvars.read_committed(repo, hostname) if doc else None
    if not doc or own is None:
        return []
    role = ((device or {}).get("role") or "").strip()
    sections = _profile.sections_for(doc, artifact.platform, role, own)
    missing, _template = profile_apply.unrendered_for_device(
        list_name, repo, hostname, artifact.platform, role, own, sections)
    if not missing:
        return []
    behind = templates_repo.behind_shipped(repo)
    why = ("; ".join(f"templates/{b['path']} is {_SEED_WORDS.get(b['state'], b['state'])}"
                     for b in behind)
           or "the network's template library does not model these lines")
    return [{"section": s,
             "text": (f"Not sent: the profile's {PROFILE_SECTION_WORDS.get(s, s)} section. "
                      f"{hostname}'s template ({artifact.template}) renders none of it, so "
                      f"nothing of it reaches the program: {why}.")}
            for s in missing]


def _profile_scope(list_name: str, hostname: str, artifact, intended: str, captured: str,
                   device: dict, also=None) -> dict:
    """APPLY MONITORING PROFILE (P.9 step b): the intended config scoped to
    the network's profile, and the groups a person reads. Computed from the
    truthful renders at plan, at apply and on the path that connects; never
    from anything the browser sends. Raises `ScopeRefused` (or
    `ProfileRefused` for a profile that cannot be read), naming why."""
    from modules.nsot import hostvars, profile as _profile, profile_apply
    from modules.nsot.deploy import render_for_deploy

    repo = _repo_for(list_name)
    doc = _profile.read_for(list_name, repo)["doc"]                 # inherited where none (K11)
    if not doc:
        raise profile_apply.ScopeRefused(
            f"{list_name} has no committed monitoring profile, and inherits none from Default, "
            "so there is nothing to apply: propose the network's profile first")
    own = hostvars.read_committed(repo, hostname)
    if own is None:
        raise profile_apply.ScopeRefused(f"{hostname} has no committed intent")
    role = ((device or {}).get("role") or "").strip()
    sections = _profile.sections_for(doc, artifact.platform, role, own)
    if not sections:
        excluded = _profile.excluded(own)
        raise profile_apply.ScopeRefused(
            f"no section of {list_name}'s monitoring profile applies to {hostname} "
            f"(platform {artifact.platform}, role {role or 'none'}"
            + (f"; its intent excludes {', '.join(sorted(excluded))}" if excluded else "") + ")")
    root = getattr(artifact, "template_root", "") or None
    name = (artifact.template or "base.j2").split("/")[-1]

    def render(intent):
        return render_for_deploy(hostvars.hydrate_secrets(intent, hostname, list_name),
                                 artifact.platform, template_root=root, template_name=name)

    own_render = render(own)
    out = profile_apply.scoped(intended, own_render, captured, also=also)

    def render_with(secs):
        one = {"version": doc.get("version"),
               "sections": {k: doc["sections"][k] for k in secs}}
        return render(_profile.effective(own, one, artifact.platform, role))

    out["by_section"] = {k: [{"chain": list(c), "line": l} for c, l in rows]
                         for k, rows in profile_apply.by_section(sections, render_with,
                                                                 own_render).items()}
    out["sources"] = {k: (doc["sections"][k].get("source") or "") for k in sections}
    return out


def _committed_intents_of(list_name: str) -> tuple:
    """``({hostname: host_vars}, error)``: the network's committed intent, read once. A name no
    network has is an error, never a folder made for it (resolving a list's path creates it).
    `neighbours.committed_intents_of`, the one reader (C2751)."""
    from modules.neighbours import committed_intents_of

    return committed_intents_of(list_name)


def _expected_effects(list_name: str, hostname: str, commands, intents=None) -> dict:
    """The effects *commands* imply on *hostname* (`expected_effects.for_device`), from the
    network's committed intent: what the plan shows and verify uses (C506 phase 2). Intent that
    cannot be read derives the interfaces alone, and says so."""
    from modules.nsot import expected_effects

    if intents is None:
        intents, error = _committed_intents_of(list_name)
    else:
        error = ""
    out = expected_effects.for_device(intents or {}, hostname, commands)
    if error:
        out["unread"] = f"committed intent could not be read ({error}): adjacencies not derived"
    return out


def _effects_and_declared(list_name: str, hostname: str, commands, raw, intents=None) -> tuple:
    """``(effects, declared, problems)`` for *hostname*'s program: the derived effects, what a
    person may declare on them (``effects["offers"]``), and *raw* checked against those offers
    (C506 phase 3). ONE computation for the plan, the apply's recompute and the pipeline's
    expectations, so what verify expects is what was confirmed. *intents*: the network's
    ``(intents, error)``, read once per plan when given."""
    from modules.nsot import expected_effects

    if intents is None:
        intents = _committed_intents_of(list_name)
    effects = _expected_effects(list_name, hostname, commands, intents=intents[0])
    if intents[1]:
        effects["unread"] = (f"committed intent could not be read ({intents[1]}): adjacencies "
                             "not derived")
    effects["offers"] = expected_effects.offers(intents[0] or {}, hostname, effects)
    declared, problems = expected_effects.declared_from(raw, effects["offers"])
    effects["declared"] = declared
    return effects, declared, problems


def _capture_source(capture: dict, scope: str) -> dict:
    """*capture* checked (board H, H4): ``{hostname: {"text", "intended"}}``, the read a program
    is computed against in place of the stored capture, and the configuration it merges from in
    place of the rendered intent. A heal's program is the golden's own lines for the units it
    heals, so it is never scoped; a scope with a capture source is refused, never combined."""
    capture = capture or {}
    if capture and scope:
        raise ValueError(f"a capture source is the heal's, and a scoped plan ({scope}) is not "
                         "one: the two are never combined")
    for host, source in capture.items():
        if not (source or {}).get("text") or "intended" not in (source or {}):
            raise ValueError(f"{host}'s capture source holds no read or nothing to merge from")
    return capture


def plan_devices(list_name: str, hostnames: list, *, authorise: dict = None,
                 remove: dict = None, scope: str = "", declare: dict = None,
                 capture: dict = None, laps: list = None, purpose: str = "") -> list:
    """Every device's plan entry: its exact program, hashes, gates and what it
    holds back. THE plan, for the device page's Deploy… and the v2 batch preview (P.9
    d2) alike. Reads captured configs only; contacts no device.

    *capture* (board H, H4; `_capture_source`): a device the heal plans is planned against the
    heal's OWN read, not its stored capture (a drifted device has moved since its capture by
    definition, C78), and its program merges the golden's lines for the units healed, not the
    whole rendered intent, which is still prepared, so every refusal it carries still applies,
    and is still what the merge-only check holds the program to at apply.

    *laps* (a heal's timing record, `pipeline.lap`): each piece of the plan's work appended as
    it ends, ``plan: <piece>``; timing only, nothing reads it to decide (the speed pass,
    2026-11-16: 39 s between a heal's authorise and its apply that no lap named).

    *purpose* ``"heal"`` (the heal's act, `modules.heal.act`), with a *capture* source: the
    entry leaves out the two parts only a person's preview draws, ``unrendered`` (the
    profile's sections the template renders none of, `_unrendered`) and ``attribution`` (which
    pushed lines this intent edit explains, `_attribute_additions`); both are words of
    `preview_confirm` and the deploy screen, and neither reaches the program, its hash, a gate
    or deployable. Nothing a heal sends or checks reads them (the speed pass, round 2: up to
    10.2 s and 4.1 s of a heal's plan)."""
    from modules.pipeline import lap as _lap
    from modules.nsot.deploy import (DeployRefused, NotAuthorised,
                                     assert_authorised, command_fingerprint,
                                     dangerous_in, merge_diff,
                                     prepare_device, residue_in_context)
    from modules.nsot import profile as _profile, profile_apply

    authorise = authorise or {}
    remove = remove or {}
    capture = _capture_source(capture, scope)
    devices = []
    intents_once = None
    # C2621: a device Mercury may not change (NetBox's mercury.management observe, or a host)
    # is planned as refused, naming the mark, so no preview lists it as a target its apply
    # would then refuse. The rows are read once (the inventory's cache, no NetBox call), not
    # once a device.
    from modules import inventory as _inventory
    from modules.inventory import management as _management
    try:
        marks = {d.get("hostname"): d for d in _inventory.cached_rows(list_name)}
    except Exception as exc:                         # noqa: BLE001 - said; the holds still refuse
        log.warning("plan_devices: %s's inventory rows could not be read: %s", list_name, exc)
        marks = {}
    _lap(laps, "plan: inventory rows")
    for hostname in hostnames:
        refused = _management.refusal(marks.get(hostname), what="a deploy") \
            if hostname in marks else ""
        if refused:
            devices.append({"device": hostname, "deployable": False,
                            "blocking_reasons": [refused], "to_add": [],
                            "removal_warnings": [], "management_refused": True})
            continue
        built, error = _artifact_for(list_name, hostname)
        _lap(laps, "plan: render artifact (golden, inventory, template)")
        if built is None:
            devices.append({"device": hostname, "deployable": False,
                            "blocking_reasons": [error], "to_add": [],
                            "removal_warnings": []})
            continue

        artifact, captured, _device = built
        source = capture.get(hostname)
        if source is not None:
            captured = source["text"]
        entry = {**artifact.summary(),
                 "capture_hash": _capture_hash(captured)}
        # A profile section this device's template cannot render (C565): named, never
        # "nothing to send" in its place. Carried only when there is one, as `recreates` is.
        # A heal's plan draws no preview (*purpose*): the words are left out, never the plan.
        for_heal = purpose == "heal" and source is not None
        unrendered = [] if for_heal else _unrendered(list_name, hostname, artifact, _device)
        if unrendered:
            entry["unrendered"] = unrendered
        selected = remove.get(hostname) or []
        _lap(laps, "plan: summary and unrendered sections")

        try:
            prepared = prepare_device(artifact)
            _lap(laps, "plan: prepare device")
            diff = merge_diff(prepared["config"], captured)
            entry["to_add"] = diff["to_add"]
            entry["removal_warnings"] = diff["removal_warnings"]
            # The same residue as a person reads it: each line under its
            # section, since a leaf alone names no interface.
            entry["residue_in_context"] = residue_in_context(
                diff["removal_warnings"], captured, keyed=diff["residue_keyed"])
            entry["unchanged_count"] = diff["unchanged_count"]
            # Lines left on the device that a shared setting key hides from the
            # residue (C201): named, never offered for removal.
            entry["shares_key"] = diff["shares_key"]
            _lap(laps, "plan: merge diff and residue")
            # Scoped to the profile, the program is built from the scoped
            # intended config: the profile's missing lines and nothing else.
            intended = prepared["config"] if source is None else source["intended"]
            if scope:
                sc = _scoped(scope, list_name, hostname, artifact, intended, captured, _device)
                intended = sc.pop("config")
                entry["scope"] = scope
                entry["profile_scope"] = sc
            # The exact program, not a description of it. What the operator
            # confirms is this list, byte for byte.
            full = _program(intended, captured, selected, _device,
                            entry.get("platform", ""))
            commands = full["commands"]
            entry["commands"] = commands
            _lap(laps, "plan: program")
            # What the program is meant to do (C506 phase 2): shown at the confirm, and what
            # verify then expects. Committed intent read once per plan, never per device.
            if intents_once is None:
                intents_once = _committed_intents_of(list_name)
                _lap(laps, "plan: committed intents read")
            # And what the person declares on them (C506 phase 3), each with its reason: in the
            # hash below and the record. One that names nothing this plan offers refuses it.
            entry["expected_effects"], declared, declare_problems = _effects_and_declared(
                list_name, hostname, commands, (declare or {}).get(hostname),
                intents=intents_once)
            entry["declared"] = declared
            # C2800: the planned window the apply declares before its push (C2751), derived as
            # the apply derives it (`pipeline.link_window`) from the same committed intent, so
            # the preview names its far ends. Said, not hashed: the apply derives it again.
            from modules.pipeline import cut_off as _cut_off, link_window as _link_window
            lw = _link_window(list_name, hostname, commands, intents_once)
            entry["expected_effects"]["window"] = dict(
                {k: lw.get(k) for k in ("interfaces", "far_ends", "error")},
                # C2274: the devices the program cuts off, which the window holds as expected.
                unreachable=_cut_off(entry["expected_effects"].get("reach_lost"), hostname),
            ) if lw else {}
            _lap(laps, "plan: expected effects")
            # What verify will check, each check naming its object (C506 phase 4, the board's
            # "What verify checks"), from the same effects, windows and captured config.
            from modules.nsot import expected_effects as _fx
            entry["expected_effects"]["checks"] = _fx.verify_checks(
                entry["expected_effects"], commands=commands, list_name=list_name,
                captured=captured)
            _lap(laps, "plan: verify checks")
            # C4356: a program taking down the interface Mercury manages the device on is
            # refused here, before any confirm, by the one guard the apply and the restore ask
            # too. A cut of another device's path stays Expected effects' words (C2243).
            from modules.nsot import blast_radius as _br
            found = _br.management_path_findings(
                hostname, (_device or {}).get("ip", ""), captured, commands)
            if found:
                entry["deployable"] = False
                entry["blocking_reasons"] = list(entry.get("blocking_reasons") or []) + [
                    f["words"] for f in found]
                # C4386: each in a person's words, for a plan card to lead with.
                entry["blocking_said"] = [f["plain"] for f in found]
            if declare_problems:
                entry["deployable"] = False
                entry["blocking_reasons"] = list(entry.get("blocking_reasons") or []) + [
                    f"a declared effect is refused: {p}" for p in declare_problems]
            entry["removals"] = {k: full[k] for k in
                                 ("removed", "refused", "secret_position",
                                  "removal_commands", "keys", "ids")}
            # Every line the device has and intent lacks, each with its ID and
            # (where it cannot be removed) why: what the screen ticks, by ID.
            from modules.nsot.removal import removable
            entry["removable"] = removable(
                prepared["config"], captured, mgmt_ip=(_device or {}).get("ip", ""),
                dialect=entry.get("platform", ""))
            _lap(laps, "plan: removable lines")
            if scope == profile_apply.SCOPE:
                # The device's lines of the same measured kind as the
                # profile's: superseded, offered for removal, never removed
                # unless ticked (MONITORING_PROFILE.md 5).
                sc = entry["profile_scope"]
                sc["superseded"] = profile_apply.superseded(
                    sc["to_send"] + sc["in_place"], entry["removable"])
            # A running IP SLA operation intent changes: re-created (deleted,
            # defined from intent, rescheduled), drawn with what it replaces,
            # or refused with why; a refused one blocks the device, since the
            # in-place edit is what the device refuses.
            from modules.nsot import recreate as _recreate
            if full["recreate"]["units"]:
                entry["recreates"] = [_recreate.describe(u) for u in full["recreate"]["units"]]
            if full["recreate"]["refused"]:
                entry["deployable"] = False
                entry["blocking_reasons"] = list(entry.get("blocking_reasons") or []) + [
                    r["reason"] for r in full["recreate"]["refused"]]
            if full["refused"]:
                # A removal the person asked for and will not get: the device is
                # not confirmable with it, and the reason says which and why.
                entry["deployable"] = False
                entry["blocking_reasons"] = list(entry.get("blocking_reasons") or []) + [
                    f"a removal you selected is refused: {' > '.join(r['chain'] + [r['line'].strip()])}"
                    f": {r['reason']}" for r in full["refused"]]
            # Flagged HERE, so the operator sees them while deciding, rather
            # than the CI gate discovering them at stage 3 with no reachable
            # way to authorise them.
            entry["dangerous"] = dangerous_in(commands)
            # Each authorisation is {line, reason} (C140): the person's
            # stated reason travels with the line into the hash and the receipt.
            from modules.nsot import authorisation as _auth
            authorised = _auth.normalise(authorise.get(hostname))
            entry["authorised"] = authorised
            entry["command_hash"] = command_fingerprint(commands, authorised, full["ids"],
                                                        declared)
            # The history of each line needing a reason, removals included: a
            # removal rolled back before shows when and why beside its box (the
            # operator: unblocked, but the person sees what happened last time).
            _lap(laps, "plan: dangerous lines and command hash")
            entry["prior_authorised"] = _prior_authorised(
                list_name, hostname, _auth.flagged(commands, full["keys"]))
            _lap(laps, "plan: prior authorisations")
            if entry["dangerous"] or authorised or full["keys"]:
                try:
                    assert_authorised(commands, authorised, full["keys"])
                    entry["authorisation_ok"] = True
                except NotAuthorised as exc:
                    entry["authorisation_ok"] = False
                    entry["authorisation_error"] = str(exc)
            # Every pushed line, attributed — before anyone confirms. A
            # profile-scoped plan's lines are the profile's by construction,
            # and its groups say so (`profile_scope`).
            if not scope and for_heal:
                # Drawn by a person's preview alone (*purpose*); a heal shows none.
                _lap(laps, "plan: attribution (not made: a heal's plan draws no preview)")
            elif not scope:
                entry["attribution"] = _attribute_additions(
                    _repo_for(list_name), hostname, artifact, captured,
                    diff["to_add"])
                _lap(laps, "plan: attribution")
            else:
                # A scoped plan attributes nothing (its lines are the
                # profile's), and still names BOTH commits it renders from:
                # the operands read "intent commit: none" beside a gate passing
                # committed intent (the operator, 2026-09-30, r6's apply).
                from modules.nsot import hostvars as _hv
                from modules.nsot import repo as _R
                entry["intent_commit"] = _hv.intent_change(_repo_for(list_name),
                                                           hostname).get("sha", "")
                rc, out, _e = _R.git(_repo_for(list_name), "log", "-1", "--format=%H", "--",
                                     _profile.PROFILE_REL)
                entry["profile_commit"] = out.strip() if rc == 0 else ""
        except (DeployRefused, profile_apply.ScopeRefused, _profile.ProfileRefused) as exc:
            entry["to_add"] = []
            entry["removal_warnings"] = []
            entry["refused"] = str(exc)
            _refused_operands(entry, list_name, hostname)
        except Exception as exc:              # noqa: BLE001
            log.exception("deploy: plan failed for %s", hostname)
            entry["to_add"] = []
            entry["removal_warnings"] = []
            entry["error"] = str(exc)
            _refused_operands(entry, list_name, hostname)

        from modules.nsot.device_ops import busy_text
        entry["busy"] = busy_text(list_name, hostname)       # C99
        _lap(laps, "plan: busy read")
        devices.append(entry)
    return devices


def _refused_operands(entry: dict, list_name: str, hostname: str) -> None:
    """A plan refused while its program was built still names the intent it was built from,
    and says why it has no command hash (C2286, 2026-11-01: "intent
    commit none" and "command hash none" read as if nothing had changed)."""
    from modules.nsot import hostvars as _hv

    try:
        entry.setdefault("intent_commit",
                         _hv.intent_change(_repo_for(list_name), hostname).get("sha", ""))
    except Exception:                         # noqa: BLE001 (the operand then reads none)
        log.warning("deploy: the refused plan's intent commit could not be read for %s",
                    hostname)
    entry["command_hash_why"] = "not computed: the program was not built"


def apply_batch(list_name: str, confirmations: dict, command_hashes: dict, *,
                authorise: dict = None, remove: dict = None, scope: str = "",
                actor: str, actor_kind: str, on_device=None,
                declare: dict = None, pair: dict = None, stop_at_first: bool = False,
                capture: dict = None, after_verify=None, heal: dict = None,
                hold_detail: str = "", tail=None, laps: list = None,
                plan: dict = None) -> dict:
    """Deploy the confirmed devices, in the ORDER of *confirmations* (the
    rollout order: sequential, the circuit breaker stopping after repeated
    failed devices). THE apply, for the device page's Deploy… and the v2 batch
    confirm (P.9 d2), each run as a job: the actor and how it was verified come
    in as arguments, since a job's thread has no request to read them from.

    **The heal's apply** (board H, H4; `modules/heal/act.py`), the same apply with four
    arguments: *capture* (`_capture_source`) plans each device against the heal's own read, so
    stage 4 compares the device with THAT read (C78: a device changed again since is refused
    with nothing sent); *after_verify* (``(host, result, ctx) -> {"rollback", "record"}``) runs
    once a device's pipeline verified, with its save to startup held, as the paired deploy's
    link verify does: a ``rollback`` reason rolls the device back by the pipeline's own
    rollback (`pipeline.roll_back_after`, which re-adds removed lines from the pre-change read),
    and otherwise the held save runs; *heal* (``{host: facts}``) rides on each device's result
    into its receipt (``heal``, masked), with *after_verify*'s ``record``; *hold_detail* names
    the operation on the device's hold.

    *pair* (``{"device", "port", "far", "far_port"}``; C1908, C1909): the two devices are both
    ends of one link, deployed as ONE change (`modules.nsot.paired_deploy`): both or neither
    start, the second is sent only when the first deployed, the link is verified once both
    applied, and either end failing, or the link, rolls both back.

    *plan* (C3698, `plan_engine.plan_step`'s): the approved plan this deploy is a step of, kept
    on each device's receipt, so it says whose proposal it was beside who approved it.

    *stop_at_first* (board FC's one stop rule, PHASE8_PLAN 22.2 (4)): the first failed device
    stops the batch, the rest unattempted, as Coverage's combined deploy does.

    *tail* (the heal's, with *after_verify*; the operator's decisions (a) and (b), 2026-11-16):
    each device's outcome rests on its verify and *after_verify*, its read after the push the
    healed sections alone where its program sits in them, on the push's session; then its save,
    the full read and the golden capture run as its tail (`pipeline.run_tail`), *tail* (when
    callable, ``tail(step, state, words)``) hearing each step, before the batch's golden
    commit. A capture source's ``read`` (the heal's read at apply, made holding the device) is
    stage 4's configuration before: one read (`PipelineContext.pre_read`).

    *laps* (the heal's timing record, with *tail*): each piece before the pipeline appended as
    it ends, ``apply: <piece>``, and the pipeline's own laps then go on the same list; timing
    only, nothing reads it to decide."""
    from modules.pipeline import lap as _lap
    from modules.nsot import profile as _profile, profile_apply
    from modules.nsot.deploy import (CircuitBreaker, NotAuthorised,
                                     assert_authorised, command_fingerprint,
                                     plan_batch, prepare_device, run_batch)

    authorise = authorise or {}
    remove = remove or {}
    capture = _capture_source(capture, scope)
    if after_verify is not None and pair:
        raise ValueError("a check after verify is the heal's, and a paired deploy has its "
                         "link's: the two are never combined")
    if tail is not None and after_verify is None:
        raise ValueError("a tail follows a check after verify (the heal's), and none was given")
    artifacts, fresh_captures, device_rows = [], {}, {}
    refused, templates_sent = [], {}
    # The pair's programs as recomputed here (the confirmed ones): what verify's link checks are
    # read from, and what an end never sent is marked rolled back with.
    programs = {}
    for hostname in confirmations:
        built, error = _artifact_for(list_name, hostname)
        _lap(laps, "apply: render artifact again (golden, inventory, template)")
        if built is None:
            # Register C24: this was `log.warning(); continue`, so a confirmed
            # device that could not be built vanished from the report, and the
            # result screen said "every device in a batch appears here" over a
            # batch missing one. It is a refusal, and it is named.
            log.warning("deploy: %s unavailable: %s", hostname, error)
            refused.append({"device": hostname, "outcome": "refused",
                            "reason": (f"could not be built at apply: {error}. "
                                       "Nothing was sent.")})
            continue
        artifact, captured, device = built
        source = capture.get(hostname)
        if source is not None:
            captured = source["text"]

        expected = command_hashes.get(hostname)
        if expected is not None:
            try:
                intended = prepare_device(artifact)["config"]
                if source is not None:
                    intended = source["intended"]
                if scope:
                    sc = _scoped(scope, list_name, hostname, artifact, intended,
                                 captured, device)
                    intended = sc["config"]
                    if scope == profile_apply.TEMPLATES:
                        # What the combined deploy's arrival watch waits for, per device.
                        from modules.monitoring_coverage import sent_columns
                        templates_sent[hostname] = sent_columns(sc)
                full = _program(intended, captured,
                                remove.get(hostname) or [], device,
                                getattr(artifact, "platform", ""))
                if full["refused"]:
                    raise NotAuthorised("a selected removal is refused: " + "; ".join(
                        f"{r['line'].strip()}: {r['reason']}" for r in full["refused"]))
                if full["recreate"]["refused"]:
                    raise NotAuthorised("; ".join(r["reason"] for r in full["recreate"]["refused"]))
                recomputed = full["commands"]
                device_auth = authorise.get(hostname) or []
                assert_authorised(recomputed, device_auth, full["keys"])
                # What was declared, checked again against THIS program (C506 phase 3): a
                # declaration the recomputed plan no longer offers refuses, naming it.
                _fx, declared, problems = _effects_and_declared(
                    list_name, hostname, recomputed, (declare or {}).get(hostname))
                if problems:
                    raise NotAuthorised("a declared effect no longer fits the program: "
                                        + "; ".join(problems))
                # C4356: the plan's management-path guard, asked again of THIS program (a
                # confirm that never saw the refused preview is refused here, nothing sent).
                from modules.nsot import blast_radius as _br
                cuts = _br.management_path_refusals(
                    hostname, (device or {}).get("ip", ""), captured, recomputed)
                if cuts:
                    raise NotAuthorised("; ".join(cuts) + ". Nothing was sent.")
                now = command_fingerprint(recomputed, device_auth, full["ids"], declared)
                programs[hostname] = list(recomputed)
                _lap(laps, "apply: program recomputed and its hash")
            except (NotAuthorised, profile_apply.ScopeRefused, _profile.ProfileRefused) as exc:
                refused.append({"device": hostname, "outcome": "refused",
                                "reason": str(exc)})
                continue
            except Exception as exc:          # noqa: BLE001
                refused.append({"device": hostname, "outcome": "refused",
                                "reason": f"could not recompute commands: {exc}"})
                continue
            if now != expected:
                # WHICH SIDE MOVED, not just that something did.
                #
                # The capture hash is already in hand — it is what
                # `confirmations` carries — so comparing it separates the two
                # causes at no cost. "The device or intent changed" makes the
                # reader check both; naming the one that moved makes it one
                # place to look.
                #
                # This refusal is also NEW BEHAVIOUR on a path that used to
                # succeed: the wizard never sent `command_hashes`, so the
                # recompute never ran and a plan left open while the device
                # moved was applied against a program nobody had seen. The
                # message says so, because the first time somebody meets a
                # guard that was not there yesterday it reads as a
                # malfunction.
                capture_now = _capture_hash(captured)
                capture_confirmed = confirmations.get(hostname)
                if capture_confirmed and capture_now != capture_confirmed:
                    moved = ("the device's captured config has changed since "
                             f"you planned ({capture_confirmed} -> "
                             f"{capture_now})")
                else:
                    moved = ("the device's captured config is unchanged, so "
                             "the difference is in the intent or the template "
                             "— a host_vars commit or a template edit landed "
                             "between your plan and this apply")
                log.warning("deploy: %s refused — commands changed since "
                            "confirmation (%s -> %s)", hostname, expected, now)
                refused.append({
                    "device": hostname, "outcome": "refused",
                    "reason": (
                        f"the exact command list changed since you confirmed "
                        f"it ({expected} -> {now}): {moved}. Nothing was sent. "
                        "Re-run the preview and confirm the new list — what "
                        "you confirm is what is sent, so a list you have not "
                        "read is never deployed."),
                    "confirmed_hash": expected,
                    "current_hash": now,
                    "capture_confirmed": capture_confirmed,
                    "capture_current": capture_now,
                    "moved": ("capture" if capture_confirmed
                              and capture_now != capture_confirmed
                              else "intent_or_template")})
                continue

        if expected is None:
            # What is confirmed is what is sent (CONCURRENCY_AUDIT R16): with no command hash
            # only the capture was compared, so an intent or template change between plan
            # and apply was pushed unseen, the bypass-by-omission shape. Every apply now
            # carries the program's hash, scoped or not.
            refused.append({"device": hostname, "outcome": "refused",
                            "reason": (f"{SCOPE_ACTION.get(scope, 'a deploy')} needs the "
                                       "command hash the preview showed (what is confirmed "
                                       "is what is sent). Nothing was sent.")})
            continue
        artifacts.append(artifact)
        device_rows[hostname] = device
        # Phase 3c reads a FRESH capture inside the pipeline (stage 4). Here the
        # comparison is against the same captured artifact the plan used, so a
        # change committed between plan and apply is caught before connecting.
        fresh_captures[hostname] = captured

    # One operation per device (C98): each device is held from here to its
    # commit and receipt. A device another operation holds is refused alone,
    # by name, and the rest proceed.
    from modules.nsot import device_ops
    from modules.nsot import paired_deploy
    from modules.nsot.receipts import operation
    order = list(confirmations)
    if pair and not refused:
        # The order (`paired_deploy`, order; C1965), judged again here with the programs just
        # recomputed: a refusal, or an order other than the one confirmed, refuses both.
        decided = paired_deploy.order_for(pair, paired_deploy.topology(list_name), programs)
        why = decided["refused"] or (
            "" if decided["order"] == order else
            f"the confirmed order ({', '.join(order)}) is not the order Mercury's management "
            f"path gives now ({decided['words']})")
        if why:
            refused, artifacts = paired_deploy.refused_order(pair, why), []
    if pair and refused:
        # Both or neither (`paired_deploy`, both_or_neither): one end refused before anything
        # was sent refuses the other, and neither is held.
        refused = paired_deploy.refused_both(pair, refused)
        artifacts = []
    # Held as what it is (C364): a scoped batch is its scope's operation, never "deploy".
    held, busy = device_ops.acquire_many(
        list_name, [a.device for a in artifacts], operation(scope), actor,
        **({"detail": hold_detail} if hold_detail else {}))
    if pair and busy:
        device_ops.release_many(list_name, held)
        held, busy, artifacts = [], paired_deploy.refused_both(pair, refused + busy), []
        refused = []
    artifacts = [a for a in artifacts if a.device in held]
    refused += busy
    _lap(laps, "apply: devices held")
    try:
        batch = plan_batch(artifacts, confirmations, fresh_captures)
        _lap(laps, "apply: batch planned")
        if pair and batch["skipped"]:
            # An end whose capture moved since the preview (or not deployable) is skipped by the
            # plan, which a batch carries on past: a pair does not.
            refused += paired_deploy.refused_both(pair, batch["skipped"])
            refused = list({r["device"]: r for r in refused}.values())
            batch = {"to_deploy": [], "skipped": []}

        extra = {**({"remove": remove} if remove else {}), **({"scope": scope} if scope else {}),
                 **({"declare": declare} if declare else {}),
                 **({"capture": capture} if capture else {})}
        # A device whose check after verify is still to run keeps its run's context, its save
        # held, as a pair's end does (`_settle_after_verify`); its receipt row waits for it.
        kept = bool(pair) or after_verify is not None
        record, pending = _pending_receipts(list_name, "deploy", confirmations, command_hashes,
                                            actor=actor, actor_kind=actor_kind, scope=scope)
        _lap(laps, "apply: pending receipts written")
        contexts, ran = {}, []
        if pair:
            # The pair's link checks, from the programs and the committed intent they render,
            # and the link's state read before anything is sent (what its verify compares).
            intents, _err = _committed_intents_of(list_name)
            checks = paired_deploy.link_checks(pair, programs, intents)
            before = (paired_deploy.read_state(pair, device_rows)
                      if batch["to_deploy"] else {})

        def _one(entry):
            # *on_device* (a job, P.9 d2) hears each device start and finish,
            # in the rollout order, so its page can draw where the batch is.
            name = entry["artifact"].device
            ran.append(name)
            if on_device:
                on_device("start", name, None)
            # The link as this end's own verify leaves it to the link's (C1964): the first
            # end's line protocol and adjacency there, the second end's adjacency there.
            transient = (paired_deploy.transient_for(pair, name, intents, checks,
                                                     first=bool(order) and name == order[0])
                         if pair else None)
            result = _deploy_one(entry, list_name, device_rows, authorise, **extra,
                                 **({"keep": contexts} if kept else {}),
                                 **({"transient": transient} if transient else {}),
                                 **({"tail": True} if tail is not None else {}),
                                 **({"laps": laps} if laps is not None else {}))
            if heal and name in heal:
                result["heal"] = dict(heal[name])
            if plan:
                result["plan"] = dict(plan)
            # A pair's receipt rows are written once the pair has settled (each end may yet be
            # rolled back for the other): a pending row records its outcome as final. A heal's
            # once its check after verify has run, for the same reason.
            result = result if kept else record(result)
            if on_device:
                on_device("done", name, result)
            return result

        # Coverage's combined deploy stops at its FIRST failure of any kind, one device at a
        # time (artboard A2); every other scope keeps the setting's limit on failed devices.
        templates = scope == profile_apply.TEMPLATES
        # One reading of the protected set for every device's stage 5 (C2782).
        from modules import protected
        with protected.read_once(list_name):
            report = run_batch(batch, _one,
                               paired_deploy.breaker() if pair
                               else CircuitBreaker(limit=1) if templates or stop_at_first
                               else CircuitBreaker(list_name=list_name),
                               sequential=templates or bool(pair), list_name=list_name)
        if refused:
            _merge_refusals(report, refused)
        if pair:
            paired_deploy.settle(report, pair, order, contexts=contexts,
                                 devices=device_rows, programs=programs, checks=checks,
                                 before=before, list_name=list_name,
                                 run_id=pending.get("run_id", ""))
            for r in report.get("results") or []:
                # Each end its pipeline ran, as a batch records it (a refused or unattempted
                # end gets its whole row with the batch's, as in any batch).
                if r.get("device") in ran:
                    record(r)
                    if on_device:
                        on_device("done", r["device"], r)
        if after_verify is not None:
            _settle_after_verify(report, contexts, after_verify, list_name, tail=tail)
            for r in report.get("results") or []:
                if r.get("device") in ran:
                    record(r)
        if templates:
            report["templates_sent"] = templates_sent

        report["golden"] = _commit_batch_golden(
            list_name, report, actor=actor or "",
            **({"label": SCOPE_DONE.get(scope, "after a scoped deploy")} if scope else {}),
            # A heal's golden commit names its workflow (board H, H6; section 8): `Source:
            # heal_to_intent`, its actor the policy's setter, `Actor-Verified: policy`.
            **({"source": HEAL_SOURCE} if heal else {}))
        report["receipts"] = _write_receipts(list_name, report, "deploy", confirmations,
                                             command_hashes, actor=actor,
                                             actor_kind=actor_kind, pending=pending, scope=scope)
    finally:
        device_ops.release_many(list_name, held)
    return report


def _settle_after_verify(report: dict, contexts: dict, after_verify, list_name: str,
                         tail=None) -> dict:
    """Each device whose pipeline verified, checked once more by *after_verify* (the heal's
    symptom and intent, board H, H4) while it is still held and its save to startup held: a
    ``rollback`` reason rolls it back by the pipeline's own rollback, as a paired deploy rolls
    an end back for its link (`paired_deploy.roll_back_end`), its stage ``after_verify``; no
    reason, and the held save runs. Either way ``record`` rides on the result's ``heal``. A
    check that raises rolls back, naming why: an unanswered check never passes. Mutates and
    returns *report*, its totals derived again from its rows."""
    from modules import pipeline
    from modules.nsot import paired_deploy
    from modules.nsot.deploy import DEPLOYED

    for r in report.get("results") or []:
        host = r.get("device", "")
        ctx = contexts.get(host)
        if r.get("outcome") != DEPLOYED or ctx is None:
            continue
        try:
            verdict = after_verify(host, r, ctx) or {}
        except Exception as exc:                  # said, and rolled back
            log.exception("deploy: the check after verify raised for %s", host)
            verdict = {"rollback": (f"the check after verify could not be made "
                                    f"({type(exc).__name__}: {exc}), and a check that cannot be "
                                    "made never passes")}
        if verdict.get("record"):
            r["heal"] = {**(r.get("heal") or {}), **verdict["record"]}
        if verdict.get("rollback"):
            paired_deploy.roll_back_end(list_name, host, r, ctx, verdict["rollback"],
                                        stage="after_verify")
            continue
        try:
            if getattr(ctx, "tail", False):
                # The heal's tail (`pipeline.run_tail`): the save, the full read and the golden
                # capture, after its verified outcome; the capture goes to the batch's commit.
                try:
                    tailed = pipeline.run_tail(ctx, on_step=tail if callable(tail) else None,
                                               check=getattr(tail, "check", None))
                except Exception as exc:          # noqa: BLE001 (a flag; the receipt still runs)
                    # After Fixed: whatever the tail raised is its flag, never a lost receipt
                    # or commit (the review, finding 4).
                    log.exception("deploy: %s's tail raised", host)
                    why = f"the tail raised ({type(exc).__name__}: {exc})"
                    tailed = {"saved": dict(ctx.saved_startup or {}),
                              "golden_pending": list(ctx.golden_pending or []),
                              "full_read": {"state": "failed", "words": why},
                              "golden_why": why}
                saved = tailed["saved"]
                r["golden_pending"] = [{**p, "target_config": r.get("tail_target", "")}
                                       for p in tailed["golden_pending"]]
                r["tail"] = {"full_read": tailed["full_read"],
                             "golden_why": tailed.get("golden_why") or "",
                             "healed_gone": tailed.get("healed_gone") or ""}
            else:
                saved = pipeline.save_held(ctx)
        finally:
            paired_deploy.close_kept(ctx)
        ip = (ctx.selected_devices[0] or {}).get("ip", "") if ctx.selected_devices else ""
        r["saved_startup"] = dict(saved.get(ip) or {})
        r["warnings"] = list(ctx.warnings)
    return paired_deploy.refold(report)


# Today's deploy wizard's two routes, POST /deploy/plan and POST /deploy/apply, left at 7.8 on
# 2026-10-17 (P7-25; restore point tag `pre-remove/v1-onboarding`), and GET /deploy/receipts
# with today's device page (P7-22). Their homes: the device page's Deploy… and the batch
# Apply's page (`/v2/monitoring/apply`, scope `intent`), over `plan_devices` and `apply_batch`
# above, the one plan and the one apply; a device's receipts are its History tab's rows
# (`history_sources.receipts`).


def _prior_authorised(list_name: str, hostname: str, lines) -> dict:
    """How often each line needing an authorisation in this program was
    authorised on this device before (C140's aggregate), for the preview."""
    from modules.nsot.receipts import prior_authorisations

    try:
        return prior_authorisations(list_name, hostname, lines)
    except Exception as exc:                  # noqa: BLE001
        return {"state": "unreadable", "lines": {}, "error": str(exc)}


def _pending_receipts(list_name: str, action: str, confirmations: dict, command_hashes: dict,
                      source_ref: str = "", *, actor: str, actor_kind: str, scope: str = ""):
    """``(record, pending)``: *record(result)* writes ONE device's receipt row the moment
    that device finishes, marked commit pending (CONCURRENCY_AUDIT R5), and returns the
    result unchanged; *pending* is the run's id and, by device, each row so recorded, for
    `_write_receipts` to complete after the batch's commit. The batch's golden commit
    comes after every device, so a process that ended in between used to leave devices
    already pushed with no receipt at all. A row that could not be written is not in
    *pending*: the device's whole row is written at the end instead, as before."""
    from modules.nsot import receipts

    run_id = os.urandom(8).hex()
    pending = {"run_id": run_id, "ids": {}}

    def record(result: dict) -> dict:
        row = receipts.pending_row(result, list_name=list_name, action=action, actor=actor,
                                   actor_kind=actor_kind or "", confirmations=confirmations,
                                   command_hashes=command_hashes, source_ref=source_ref,
                                   run_id=run_id, scope=scope)
        if receipts.write(list_name, [row])["ok"]:
            pending["ids"][row["device"]] = row["id"]
        return result

    return record, pending


def _write_receipts(list_name: str, report: dict, action: str, confirmations: dict,
                    command_hashes: dict, source_ref: str = "", *, actor: str = None,
                    actor_kind: str = None, pending: dict = None, scope: str = "") -> dict:
    """Record what was sent, after the commit it names (C60). A failure is
    loud in the response and the log, and never turns a deploy that happened
    into one that reads as failed. A device whose row was written as it
    finished (*pending*, from `_pending_receipts`) gets a completion line
    naming that row and filling in the commit; every other device (refused
    before it started, left unattempted by the breaker) gets its whole row.

    It also draws the RESULT (7.1 step 2) into ``report["result"]``, from the
    SAME rows it writes: the screen and the record are one computation, so
    the result cannot claim something the receipt does not."""
    from modules import identity
    from modules.nsot import receipts
    from modules.preview_confirm import operation_result

    if actor is None:                     # inside the request: ask it
        actor = identity.request_actor()
        actor_kind = getattr(identity.identify(request), "kind", "")
    rows = receipts.rows_for(report, list_name=list_name, action=action,
                             actor=actor, actor_kind=actor_kind or "",
                             confirmations=confirmations,
                             command_hashes=command_hashes, source_ref=source_ref,
                             scope=scope)
    pending = pending or {}
    lines = []
    for row in rows:
        # One run id on every row of the run, so a history groups a batch that committed
        # nothing (no batch id) as one batch, its refusals with its finished devices.
        if pending.get("run_id"):
            row["run_id"] = pending["run_id"]
        pid = (pending.get("ids") or {}).get(row["device"])
        if pid:
            row["id"] = pid
            lines.append(receipts.completion(row, pid))
        else:
            lines.append(row)
    status = receipts.write(list_name, lines)
    report["result"] = operation_result(rows, report, status,
                                        "deploy" if action == "deploy" else "restore")
    return status


def _merge_refusals(report: dict, refused: list) -> None:
    """Fold pre-batch refusals into the report, **and re-derive its totals**.

    A device refused before `plan_batch()` never entered the batch, so
    `run_batch()` could not count it. Extending `results` alone left `total`
    at the batch's own figure while the table showed more rows — measured:
    one refusal rendered as *"0 device(s) accounted for. Every device in a
    batch appears here."* beside a row for that device.

    **A count that contradicts the rows beneath it, in a sentence claiming
    completeness**, is the exact shape this project treats as serious: not a
    stale number, a false statement of coverage. `by_outcome` needs the same
    treatment or the summary badge disagrees with the table too.
    """
    report.setdefault("results", []).extend(refused)
    report["refused"] = refused
    report["results"].sort(key=lambda r: r.get("device", ""))

    by_outcome = {}
    for result in report["results"]:
        by_outcome.setdefault(result["outcome"], []).append(result["device"])
    report["by_outcome"] = by_outcome
    report["deployed"] = by_outcome.get("deployed", [])
    report["total"] = len(report["results"])


def run_targets(list_name: str, targets: list, data: dict,
                label: str = "", source_ref: str = "", skipped: list = None, *,
                actor: str = None, actor_kind: str = None) -> dict:
    """Run a batch of already-built targets. Shared by deploy and re-apply.

    Everything below the intent layer is the same operation whether the target
    came from rendering committed intent or from reading a stored config: the
    confirm hash, the authorisation, the circuit breaker, sequential
    execution, failure capture, rollback and the single golden commit. Only
    *what to send* differs, and that was decided before this is called.
    """
    from modules.nsot.deploy import (CircuitBreaker, NotAuthorised,
                                     assert_authorised, command_fingerprint,
                                     plan_batch, prepare_for_deploy, run_batch)

    confirmations = data.get("confirmations") or {}
    command_hashes = data.get("command_hashes") or {}
    authorise = data.get("authorise") or {}

    accepted, fresh_captures, device_rows, refused = [], {}, {}, []
    for target in targets:
        hostname = target.device
        if hostname not in confirmations:
            refused.append({"device": hostname, "outcome": "refused",
                            "reason": "not confirmed"})
            continue

        captured = getattr(target, "captured", "")
        expected = command_hashes.get(hostname)
        if expected is not None:
            try:
                # The deploy's own program (`_program`), as the preview built it:
                # a running IP SLA operation is re-created, or the device refused.
                full = _program(prepare_for_deploy(target)["config"], captured, [], None,
                                getattr(target, "platform", ""))
                if full["recreate"]["refused"]:
                    raise NotAuthorised("; ".join(r["reason"] for r in full["recreate"]["refused"]))
                recomputed = full["commands"]
                # C4356: the deploy's management-path guard, as the restore's preview asked it.
                from modules.nsot import blast_radius as _br
                cuts = _br.management_path_refusals(
                    hostname, (getattr(target, "device_row", None) or {}).get("ip", ""),
                    captured, recomputed)
                if cuts:
                    raise NotAuthorised("; ".join(cuts) + ". Nothing was sent.")
                device_auth = authorise.get(hostname) or []
                # A restore's re-added secret lines need an authorisation too
                # (C79), from the same mechanism as a dangerous line.
                assert_authorised(recomputed, device_auth,
                                  extra=getattr(target, "reintroduced_secrets", ()))
                now = command_fingerprint(recomputed, device_auth)
            except NotAuthorised as exc:
                refused.append({"device": hostname, "outcome": "refused",
                                "reason": str(exc)})
                continue
            except Exception as exc:          # noqa: BLE001
                refused.append({"device": hostname, "outcome": "refused",
                                "reason": f"could not recompute commands: {exc}"})
                continue
            if now != expected:
                refused.append({"device": hostname, "outcome": "refused",
                                "reason": ("the device changed since you "
                                           "confirmed — re-run the preview and "
                                           "confirm the new command list"),
                                "confirmed_hash": expected,
                                "current_hash": now})
                continue
        else:
            # The same rule as the deploy's (R16): a program without its hash is never sent.
            refused.append({"device": hostname, "outcome": "refused",
                            "reason": ("needs the command hash the preview showed (what is "
                                       "confirmed is what is sent). Nothing was sent.")})
            continue

        accepted.append(target)
        device_rows[hostname] = getattr(target, "device_row", {}) or {}
        fresh_captures[hostname] = captured

    # One operation per device (C98), held from here to the commit and the
    # receipt; a device another operation holds is refused alone, by name.
    from modules import identity
    from modules.nsot import device_ops
    # Carried in by a job (the v2 device page's restore: a job's thread has no request to
    # read them from), else this request's.
    if actor is None:
        actor = identity.request_actor()
        actor_kind = getattr(identity.identify(request), "kind", "")
    action = "restore" if source_ref else "reapply"
    held, busy = device_ops.acquire_many(
        list_name, [t.device for t in accepted], "restore", actor,
        detail=label or (f"re-apply {source_ref}" if source_ref else ""))
    accepted = [t for t in accepted if t.device in held]
    refused += busy
    try:
        batch = plan_batch(accepted, confirmations, fresh_captures)
        record, pending = _pending_receipts(list_name, action, confirmations, command_hashes,
                                            source_ref, actor=actor, actor_kind=actor_kind)
        from modules import protected
        with protected.read_once(list_name):      # one reading for the batch (C2782)
            report = run_batch(batch,
                               lambda entry: record(_deploy_one(entry, list_name, device_rows,
                                                                authorise, source_ref)),
                               CircuitBreaker(limit=1), list_name=list_name)
        if refused:
            # Same helper as the deploy path: the restore path merged refusals
            # the same way and had the same disagreement between its count
            # and its rows. Two copies of a fold is how they come to differ.
            _merge_refusals(report, refused)
        report["golden"] = _commit_batch_golden(list_name, report, label=label,
                                                source_ref=source_ref, actor=actor)
        # Before the result is drawn, so it names the devices the ref did not
        # touch (the restore's own skip list) as well as the ones it did.
        report["skipped"] = list(skipped or [])
        report["receipts"] = _write_receipts(
            list_name, report, action, confirmations, command_hashes, source_ref=source_ref,
            actor=actor, actor_kind=actor_kind, pending=pending)
    finally:
        device_ops.release_many(list_name, held)
    return report


def _measure_unchanged(list_name: str, device: dict, hostname: str,
                       target_config: str, capture: str = None) -> list:
    """Read a device that needs no changes, so its state is measured.

    Returns a ``golden_pending`` entry shaped exactly like the one stage 8.5
    produces, or ``[]`` if the read fails. A failed read is not a failed
    deploy — nothing was sent — but it does mean this device contributes no
    measurement, and :func:`_baseline_earned` then declines the tag rather than
    assuming.

    "No changes" was decided against *capture*, the stored one: a read that is not
    that capture raises `DeviceMoved` before anything is staged (C78), since a restore
    at HEAD of a device changed by hand otherwise sends nothing and reads as done.

    The capture is staged the same way stage 8.5 stages its own, so a crash
    between here and the batch commit does not lose it.
    """
    import os as _os

    from modules.config import get_list_data_dir
    from modules.connection import with_temp_connection
    from modules.nsot import manifest as _manifest
    from modules.nsot.repo import stage_post_deploy
    from modules.list_settings import value as list_value

    ip = device.get("ip", "")
    try:
        timeout = list_value(list_name, "nsot_config_read_timeout", 120)
        config = with_temp_connection(
            device, lambda c: c.send_command("show running-config",
                                             read_timeout=timeout))
    except Exception as exc:                    # noqa: BLE001
        log.warning("deploy: %s needed no changes but could not be read back "
                    "(%s) — it contributes no measurement", hostname, exc)
        return []
    if not config:
        return []
    if capture is not None:
        from modules.nsot.deploy import DeviceMoved, device_moved_reason
        moved = device_moved_reason(capture, config)
        if moved:
            raise DeviceMoved(moved)

    repo = _os.path.join(get_list_data_dir(list_name), "config_repo")
    netbox_id = device.get("_netbox_id")
    device_uid = device.get("device_uid", "")
    if not _manifest.identity_for(netbox_id, device_uid):
        existing, _entry = _manifest.find_by_ip(repo, ip)
        if not existing:
            existing, _entry = _manifest.find_by_name(repo, hostname)
        if existing and existing.startswith("uid:"):
            device_uid = existing.split(":", 1)[1]
        elif existing and existing.startswith("nb:"):
            netbox_id = existing.split(":", 1)[1]

    stage_post_deploy(repo, hostname, config)
    return [{"hostname": hostname, "config_text": config, "mgmt_ip": ip,
             "netbox_id": netbox_id, "device_uid": device_uid,
             "target_config": target_config, "sent_nothing": True}]


def _program(intended: str, captured: str, selected: list, device: dict,
             platform: str) -> dict:
    """The deploy program for one device: the merge additions, then the
    RE-CREATED running IP SLA operations, then the SELECTED removals. ONE
    computation for plan, apply and the pipeline's run.

    A running IP SLA operation intent changes is never part of the merge: the
    device refuses to modify it in place, so it is deleted, re-created from
    intent and rescheduled (`recreate.py`), and refused, naming why, where
    that delete is not measured for the platform."""
    from modules.nsot import recreate
    from modules.nsot.deploy import merge_commands
    from modules.nsot.removal import with_removals

    rc = recreate.plan(intended, captured, dialect=platform)
    # A refused operation is excluded too: its in-place edit is what the device
    # refuses, so no program, sent or drawn, ever holds it.
    merge = merge_commands(recreate.exclude(intended, rc["units"] + rc["refused"]), captured)
    full = with_removals(merge, captured, selected,
                         mgmt_ip=(device or {}).get("ip", ""), dialect=platform)
    return {**full, "commands": list(merge) + rc["commands"] + list(full["removal_commands"]),
            "recreate": rc}


def _deploy_one(entry, list_name: str, device_rows: dict,
                authorise: dict = None, source_ref: str = "", remove: dict = None,
                scope: str = "", declare: dict = None, keep: dict = None,
                transient: dict = None, capture: dict = None, tail: bool = False,
                laps: list = None) -> dict:
    """Run the pipeline for a single device. The only path that connects. *keep* (the paired
    deploy, `modules.nsot.paired_deploy`): the run's context is kept there by hostname, its save
    to startup held (`PipelineContext.hold_save`) until the link verifies, so a device whose own
    run passed can still be rolled back when its far end or the link fails. *transient* (the
    paired deploy, C1964; `paired_deploy.transient_for`): what of the link this end's own
    verify leaves to the link's verify after both ends (`PipelineContext.pair_transient`).
    *capture* (board H, H4; `_capture_source`): the program merges the heal's lines, against
    the heal's read (``entry["fresh"]``), and is still held merge-only to the rendered intent."""
    import threading

    from modules.nsot.deploy import (DEPLOYED, FAILED, SKIPPED_DRIFTED, DeviceMoved,
                                     assert_merge_only, merge_commands, prepare_for_deploy)
    from modules.pipeline import PipelineContext, PipelineRunner

    artifact = entry["artifact"]
    hostname = artifact.device
    device = device_rows.get(hostname, {})

    try:
        prepared = prepare_for_deploy(artifact)  # refuse → resolve → mask check
    except Exception as exc:                    # noqa: BLE001
        return {"device": hostname, "outcome": FAILED, "stage": "prepare",
                "reason": str(exc)}
    from modules.pipeline import lap as _lap
    _lap(laps, "apply: prepared for deploy (secrets resolved, mask check)")

    # The merge diff in sendable form — NOT the whole rendered config. Pushing
    # the full render made assert_merge_only() vacuous (to_push was the
    # intended config, so it could not fail) and meant the operator confirmed
    # one line while 83 were sent.
    captured = entry.get("fresh") or ""
    from modules.nsot import authorisation as _auth
    intended = prepared["config"]
    source = (capture or {}).get(hostname)
    if source is not None:
        intended = source["intended"]
    if scope:
        # The profile's lines only, computed AGAIN here: this is the path that
        # connects, and it holds the truthful renders (P.9 step b).
        try:
            intended = _scoped(scope, list_name, hostname, artifact, intended, captured,
                               device)["config"]
        except Exception as exc:                # noqa: BLE001
            return {"device": hostname, "outcome": FAILED, "stage": "scope",
                    "reason": (f"{SCOPE_ACTION.get(scope, 'a scoped deploy')}: the program "
                               f"could not be scoped: {exc}")}
    full = _program(intended, captured, (remove or {}).get(hostname) or [],
                    device, getattr(artifact, "platform", ""))
    if full["recreate"]["refused"]:
        return {"device": hostname, "outcome": FAILED, "stage": "recreate",
                "reason": "; ".join(r["reason"] for r in full["recreate"]["refused"])}
    if full["refused"]:
        return {"device": hostname, "outcome": FAILED, "stage": "removal",
                "reason": "a selected removal is refused: " + "; ".join(
                    f"{r['line'].strip()}: {r['reason']}" for r in full["refused"])}
    # Every removal carries a stated reason, checked HERE too: this is the path
    # that connects, and it runs whether or not the confirm hash was compared.
    authorised_now = _auth.normalise((authorise or {}).get(hostname))
    unreasoned = [k for k in full["keys"] if k not in _auth.valid_keys(authorised_now)]
    if unreasoned:
        return {"device": hostname, "outcome": FAILED, "stage": "authorisation",
                "reason": ("every removal needs a stated reason; none of the right shape for: "
                           + "; ".join(unreasoned))}
    commands = full["commands"]
    if not commands:
        # Nothing to send — but "nothing to send" was decided against a STORED
        # capture, which is a record of the device at some earlier moment. A
        # baseline tag is a claim about the device now, so the device is read
        # once here and the capture handed to the batch like any other. Without
        # it this device is *inferred* to match and contributes no measurement,
        # which is the distinction the tag rule turns on. A read that is not that
        # capture is the device changed by hand since (C78): skipped as drifted.
        try:
            measured = _measure_unchanged(list_name, device, hostname, prepared["config"],
                                          capture=captured)
        except DeviceMoved as moved:
            return {"device": hostname, "outcome": SKIPPED_DRIFTED, "stage": "read",
                    "reason": str(moved)}
        return {"device": hostname, "outcome": DEPLOYED, "stage": "",
                "reason": "nothing to change", "commands": [],
                "ref_intent": getattr(artifact, "ref_intent", None),
                "ref_intent_text": getattr(artifact, "ref_intent_text", ""),
                "un_onboard": getattr(artifact, "un_onboard", False),
                "device_changed": False,
                "golden_pending": measured}
    try:
        # The ADDITIONS are merge-only against intent; the removals are held to
        # their own provenance (each is a selected unit on the capture, measured
        # for its platform, with a reason), never to intent, which lacks them.
        assert_merge_only(full["merge"], prepared["config"])
    except Exception as exc:                    # noqa: BLE001
        return {"device": hostname, "outcome": FAILED, "stage": "merge-only",
                "reason": str(exc)}
    _lap(laps, "apply: program built again and held merge-only")

    ctx = PipelineContext(
        config_type="template",
        device_ips=[device.get("ip", "")],
        # The route check RUNS (C115, the operator's decision 2026-09-27). It
        # was skipped here for every deploy and restore while the result drew
        # "routes 22 -> 22" as though compared.
        params={},
        ip_params_map={},
        selected_devices=[device],
        connections_pool={},
        pool_lock=threading.Lock(),
        config_id=f"tpl-{hostname}",
        # Carried, never re-derived. The pipeline must not ask a global which
        # network it is writing to: a list switch during a 45-90s convergence
        # window would land this device's golden in another list's repository.
        list_name=list_name,
    )
    # Scoped to THIS device. The batch's other devices get their own list.
    from modules.nsot import authorisation as _auth
    # Each {line, reason}, for the receipt. The pipeline's own gate runs on
    # every path, so it honours only an authorisation whose reason has the
    # shape of one (C140): where the confirm hash is not compared, a
    # reason-less authorisation still cannot pass.
    authorised = _auth.normalise((authorise or {}).get(hostname))
    ctx.params["allowed_dangerous"] = _auth.valid_keys(authorised)
    # Confirmed, not merely pre-populated: rendered_commands derives from this,
    # so stage 2 cannot overwrite it and an attempt to do so raises.
    ctx.confirmed_commands = {device.get("ip", ""): commands}
    # The removal half, so rollback undoes it by re-adding the device's own
    # lines and verify reads back that each is gone.
    # And the re-created IP SLA operations, the block before the removals:
    # verify reads each back as intent defines it, and rollback restores
    # each old definition from the pre-change snapshot.
    ctx.removals = {device.get("ip", ""): {"units": full["removed"],
                                           "commands": full["removal_commands"],
                                           "recreates": full["recreate"]["units"],
                                           "recreate_commands": full["recreate"]["commands"]}}
    # The batch commits; this device hands its capture back.
    ctx.defer_golden = True
    # Coverage's combined deploy reads every sent line back and rolls the program back as
    # one when any did not land (artboard A2).
    from modules.nsot.profile_apply import TEMPLATES
    ctx.read_back_all = scope == TEMPLATES
    # C713: a scope that sends IP SLA lines leaves the device's IP SLA operations equal to its
    # rendered intent's (the whole render, before scoping), verified both ways.
    from modules.nsot import ip_sla_policy
    if scope in (ip_sla_policy.SCOPE, TEMPLATES) and any(
            ip_sla_policy.is_ip_sla_line((), c) for c in commands or []):
        ctx.expect_ip_sla = {device.get("ip", ""): prepared["config"]}
    # What the TARGET intent declares, so verify checks the protocol this
    # operation may exist to bring back (it read the device's before-state
    # alone). A restore's target is the ref's intent (None: the ref predates
    # the device's onboarding, so unknown); a deploy's, its committed intent.
    from modules.nsot.golden_state import declared_protocols
    if hasattr(artifact, "ref_intent"):
        target_intent = artifact.ref_intent
    else:
        target_intent = getattr(artifact, "host_vars", None)
    ctx.declared_protocols = {device.get("ip", ""): (
        declared_protocols(target_intent) if target_intent is not None else None)}
    # The program's derived effects (C506 phase 2) and what was declared on them (phase 3), by
    # the computation the plan drew them with; a declaration this program no longer offers
    # stops the device here too, since this path runs whether or not a hash was compared.
    intents = _committed_intents_of(list_name)
    _lap(laps, "apply: committed intents read again")
    effects, declared, declare_problems = _effects_and_declared(
        list_name, hostname, commands, (declare or {}).get(hostname), intents=intents)
    _lap(laps, "apply: expected effects again")
    if declare_problems:
        return {"device": hostname, "outcome": FAILED, "stage": "declared",
                "reason": "a declared effect no longer fits the program: "
                          + "; ".join(declare_problems)}
    ctx.expected_effects = {device.get("ip", ""): effects}
    # The links the program touches, and the far end of each, for the planned window the
    # pipeline records before its push (C2751): from the same committed intent, read once.
    from modules.pipeline import link_window
    ctx.link_window = {device.get("ip", ""): link_window(list_name, hostname, commands,
                                                         intents)}
    # The capture the program was computed against, for stage 4 to compare the device
    # with before anything is sent (C78), and the dialect the program was computed for, which
    # answers whether a device-only interface block is its measured default (C1383).
    ctx.confirmed_capture = {device.get("ip", ""): captured}
    ctx.capture_dialect = {device.get("ip", ""): getattr(artifact, "platform", "")}
    if keep is not None:
        ctx.hold_save = True
        keep[hostname] = ctx
    if transient:
        ctx.pair_transient = {device.get("ip", ""): dict(transient)}
    if tail and keep is not None:
        # The heal's tail (`apply_batch`'s *tail*): one session through the run, stage 7 on the
        # push's; the save, the full read and the golden after its verified outcome; and the
        # heal's own read at apply, made holding the device, as stage 4's before.
        ctx.tail = True
        ctx.keep_session = True
        if (source or {}).get("read"):
            ctx.pre_read = {device.get("ip", ""): source["read"]}
        # Where each second goes (round 2, item 4: about 30 s of a router's 64 s were not accounted
        # for): each stage's and each read's lap, kept in the heal's record.
        import time as _time
        if laps is not None:
            # The heal's own record (`apply_batch`'s *laps*): from its authorise on, so the
            # pipeline's laps follow the plan's and the apply's on one list.
            laps.append(("apply: the pipeline's context built", _time.time()))
            ctx.laps = laps
        else:
            ctx.laps = [("start", _time.time())]

    from modules.nsot import receipts
    began = receipts.started()
    try:
        result = PipelineRunner(ctx).run()
    except Exception as exc:                    # noqa: BLE001
        log.exception("deploy: pipeline raised for %s", hostname)
        return {"device": hostname, "outcome": FAILED, "stage": "pipeline",
                "reason": str(exc)}
    finally:
        # The run's pool is this run's, and nothing else will ever close it:
        # each deploy and restore left one session open until the device's
        # ten-minute timeout, and five of them locked the tool out of a router (C97). A heal's
        # run that passed keeps it for its tail, whose settle closes it (`close_kept`).
        if not (ctx.tail and ctx.final_status == "success"):
            from modules.connection import close_persistent_connection
            for ip in list(ctx.connections_pool):
                close_persistent_connection(ip, ctx.connections_pool, ctx.pool_lock)

    from modules.nsot.deploy import command_fingerprint

    drifted = (result.drifted or {}).get(device.get("ip", ""))
    if drifted:
        # Stopped at stage 4, before any session sent anything: someone touched the box.
        return {"device": hostname, "outcome": SKIPPED_DRIFTED, "stage": "pre_snapshot",
                "reason": drifted}

    failed_stage = result.stages_failed[-1] if result.stages_failed else ""
    # What actually landed. A failed push does not mean an unchanged device.
    failure_state = list((result.failure_state or {}).values())
    outcome = DEPLOYED if result.final_status == "success" else FAILED
    return {
        "device": hostname,
        "started_at": began,
        # C1481: when its send began and when its verify passed (the pipeline's own times).
        "applied_at": result.applied_at, "verified_at": result.verified_at,
        "outcome": outcome,
        "commands": commands,
        "failure_state": failure_state,
        "authorised": authorised,
        # Carried so the batch commit knows whether this device's intent is
        # part of this event, and whether the operator asked to un-onboard it.
        "ref_intent": getattr(artifact, "ref_intent", None),
        "ref_intent_text": getattr(artifact, "ref_intent_text", ""),
        "un_onboard": getattr(artifact, "un_onboard", False),
        # The target text, so the batch can MEASURE whether the post-deploy
        # capture equals what was pushed — which is what earns baseline/<ts>.
        "golden_pending": [{**p, "target_config": prepared["config"]}
                           for p in (result.golden_pending or [])],
        # The target a heal's tail measures its capture against (`_settle_after_verify`), and
        # its run's laps (a list the tail goes on adding to).
        **({"tail_target": prepared["config"], "laps": ctx.laps} if ctx.tail else {}),
        "rollback_commands": list(
            (result.rollback_commands or {}).get(device.get("ip", ""), [])),
        "rollback_failures": dict(result.rollback_failures or {}),
        # What the rollback ACHIEVED on this device (C112), not whether one ran.
        "rollback_outcome": dict((result.rollback_outcome or {}).get(device.get("ip", ""), {})),
        "rollback_not_undone": list(
            (result.rollback_not_undone or {}).get(device.get("ip", ""), [])),
        # The save to startup after verify (C501), per device, or {} when it did not run (C511).
        "saved_startup": dict((result.saved_startup or {}).get(device.get("ip", ""), {})),
        "rollback_dangerous_exempt": list(
            (result.rollback_dangerous or {}).get(device.get("ip", ""), [])),
        "device_changed": any(e.get("device_changed") for e in failure_state),
        "stage": failed_stage,
        "reason": result.error or "",
        "rolled_back": result.rollback_performed,
        "pending_convergence": list(result.pending_convergence),
        "golden_commit": (result.golden_result or {}).get("commit", ""),
        "golden_skipped": list(result.golden_skipped),
        "warnings": list(result.warnings),
        # The receipt's two load-bearing facts (C60): what verify compared on
        # this device, and the hash of the program as SENT (the lines the
        # pipeline was given, with the authorisation folded in, exactly as the
        # confirm hash is computed).
        "verify": dict((result.verify_result or {}).get(device.get("ip", ""), {})),
        "program_hash": command_fingerprint(commands, authorised, full["ids"], declared),
        # What the person declared, each with its reason (C506 phase 3): in the hash above, so
        # the receipt keeps what verify was told to expect.
        "declared": declared,
        # What was selected for removal, by ID, with the line as the capture
        # held it: the receipt ties the selection to what was sent (Mode B).
        "removals": [{"id": i, "chain": list(u["chain"]), "line": u["line"]}
                     for i, u in zip(full["ids"], full["removed"])],
        # The device-only lines stage 4 accepted as new hardware (C1383): an interface the
        # capture lacks, at its platform's measured default, that this program configures.
        "new_hardware": list((result.new_hardware or {}).get(device.get("ip", ""), [])),
        # The devices this program cut Mercury's path to (C2243's computation), for the
        # batch's baseline judgement (C2270): a device cut off stands only by its record.
        "reach_lost": effects.get("reach_lost"),
        # The planned window for the links the program touched (C2751): its record, or why
        # none was needed; {} when the program touched no interface.
        "link_window": dict((result.link_window_record or {}).get(device.get("ip", ""), {})),
    }


def _write_restored_intent(list_name: str, report: dict,
                           source_ref: str) -> dict:
    """Put the ref's committed intent back, for devices that succeeded.

    **A forward commit, not a rewind.** The ref's ``host_vars`` are written
    into the working tree as today's intent and committed with the batch; the
    history in between is untouched and the previous intent stays reachable by
    ``git log`` on the file. Nothing is reset, reverted or force-pushed.

    **Device and intent move together or not at all.** Only devices whose
    restore succeeded get their intent written, because a device still at its
    drifted state with the ref's intent committed is the same fight-itself
    state in the other direction.

    **Un-onboarding is opt-in and still a forward commit.** A device the ref
    predates has no intent to restore; removing today's is a deletion of
    reviewed work, so it happens only when the operator ticked it, and the
    file is removed by a commit rather than by rewriting history — recoverable
    from git history.

    Returns ``{"restored": [...], "un_onboarded": [...], "skipped": [...]}``.
    """
    import os as _os

    from modules.config import get_list_data_dir
    from modules.nsot import hostvars
    from modules.nsot.deploy import DEPLOYED
    from modules.nsot.repo import stage_restored_intent

    repo = _os.path.join(get_list_data_dir(list_name), "config_repo")
    restored, un_onboarded, skipped = [], [], []

    for entry in report.get("results") or []:
        device = entry.get("device", "")
        text = entry.get("ref_intent_text") or ""
        if entry.get("outcome") != DEPLOYED:
            if text or entry.get("un_onboard"):
                skipped.append({"device": device,
                                "reason": "the device did not reach the ref, "
                                          "so its intent is left alone"})
            continue

        if entry.get("un_onboard"):
            path = hostvars.committed_path(repo, device)
            if _os.path.exists(path):
                _os.remove(path)
                un_onboarded.append(device)
            continue

        if not text:
            continue
        # Staged first: between here and the batch commit the device is at the
        # ref and the committed intent is not, and a crash in that window is
        # exactly the state this pairing exists to prevent.
        stage_restored_intent(repo, device, text)
        hostvars.write_committed_text(repo, device, text, judge_descriptions=False)  # a record
        restored.append(device)

    if restored or un_onboarded:
        log.info("restore: intent restored for %s%s", sorted(restored),
                 f", un-onboarded {sorted(un_onboarded)}" if un_onboarded else "")
    return {"restored": sorted(restored), "un_onboarded": sorted(un_onboarded),
            "skipped": skipped, "ref": source_ref}


#: The `Source:` of a heal's golden commit (board H, H6; docs/HEAL_TO_INTENT.md section 8): the
#: workflow is self-healing, the mechanism the deploy's.
HEAL_SOURCE = "heal_to_intent"


def _commit_batch_golden(list_name: str, report: dict, label: str = "",
                         source_ref: str = "", actor: str = "", source: str = "") -> dict:
    """One commit for the batch, naming exactly the devices that succeeded.

    *source* names the workflow when it is not a deploy's or a restore's (`HEAL_SOURCE`, a
    heal's apply); each healed device's decision rides as a ``Heal-Decision:`` trailer, the
    link from the commit to the step log.

    A batch is an event, and the record should say so. Three per-device commits
    are not wrong — each is truthful — but they leave no single reference for
    "the network after this batch", because ``baseline/<ts>`` only appeared
    when one call changed more than one device. Collecting here means the
    baseline exists for any completed batch, including a single-device one. A
    heal's batch is the exception (the operator, 2026-11-12, C3165 and C3167;
    `repo.decides_for_network`): it decides nothing for the network, so its
    commit records the measurement and no `Baseline:` trailer, unless its
    program cut Mercury's path to a device, which is recorded as any deploy's is.

    The subject and trailers name the **successful subset** and the failures
    alongside it, so a partial batch is legible from the commit rather than
    only from a report someone has to still be holding.
    """
    import os as _os
    import re

    from modules.config import get_list_data_dir
    from modules.nsot.deploy import DEPLOYED
    from modules.nsot.repo import (GoldenItem, clear_post_deploy_staging,
                                   clear_restored_intent_staging, decides_for_network,
                                   no_decision_words, save_golden)

    results = report.get("results") or []
    pending, succeeded, failed = [], [], []
    for entry in results:
        device = entry.get("device", "")
        if entry.get("outcome") == DEPLOYED:
            succeeded.append(device)
            pending.extend(entry.pop("golden_pending", []) or [])
        else:
            failed.append(device)
            entry.pop("golden_pending", None)

    if not pending:
        # Every device failed, or none had a capture. No empty commit, and no
        # baseline tag — there is no post-batch state worth pointing at.
        log.info("deploy: no successful captures to record for this batch")
        return {"ok": True, "commit": "", "devices": [], "skipped": failed,
                "reason": "no device completed successfully"}

    batch_id = f"batch-{report.get('batch_id') or _os.urandom(3).hex()}"
    # `Source:` names the WORKFLOW (repo.ACTOR_CONVENTION). A restore was
    # recorded `pipeline`, the mechanism both paths share, so C70's premise
    # ("no commit carries Source: restore") held whether or not a restore
    # had ever run: a lookup that could not miss.
    workflow = source or ("restore" if source_ref else "pipeline")
    # The operator, 2026-11-12 (C3167): "only heals exempt. Keep C1454 (2) and C2270 for a
    # person's one-device deploy. A heal makes no network baseline decision (no earned
    # baseline and no coverage denial), but a management-path cut by a heal still records its
    # C2270 denial: safety records are never skipped." Asked of `repo.decides_for_network`,
    # the rule's one home, before the batch is judged: a heal's batch is not measured for a
    # baseline (no standing read) and its result says why, but the path its program cut
    # (`_reach_cut`) is its commit's denial, as it is any deploy's.
    inventory = _inventory_names(list_name)
    size = len(inventory) if inventory is not None else 0
    if decides_for_network(workflow):
        earned = _baseline_earned(report, pending, failed, source_ref=source_ref,
                                  list_name=list_name, inventory=inventory)
    else:
        in_commit = sorted({p["hostname"] for p in pending})
        cut = _reach_cut(report)
        earned = {"baseline": False, "decided": bool(cut), "measured": in_commit,
                  "standing": {},
                  "baseline_reasons": cut or [no_decision_words(len(in_commit), size)]}
    what = label or f"via pipeline {batch_id}"
    # No "baseline" in the subject (C83): the tag is the claim, and it is
    # decided by save_golden after this commit and may be denied.
    subject = f"golden: {W.counted(len(pending), 'device')} {what}"
    trailers = [f"Failed-Devices: {','.join(sorted(failed))}"] if failed else []
    standing = earned.get("standing") or {}
    if standing:
        import time
        # C1454 (2): how the devices outside the batch were judged, readable later beside the
        # baseline decision that rests on it.
        trailers.append("Judged-Outside: " + ", ".join(
            f"{h} (golden {j['golden'][:10]}, drift run "
            + (time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(j["drift_at"]))
               if j.get("drift_at") else "none") + ")"
            for h, j in sorted(standing["devices"].items())))
    # The program each device was SENT, by hash (C60): the commit is the
    # capture after the push, and this names what produced it. The full
    # receipt, program included, is in deploy_receipts.jsonl.
    for entry in results:
        if entry.get("program_hash") and entry.get("device") in succeeded:
            trailers.append(f"Program-Hash: {entry['device']}={entry['program_hash']}")
    for entry in results:
        decision = str((entry.get("heal") or {}).get("decision") or "")
        if source == HEAL_SOURCE and entry.get("device") in succeeded and \
                re.fullmatch(r"hd-[0-9a-f]{12}", decision):
            trailers.append(f"Heal-Decision: {entry['device']}={decision}")

    # Device and intent are ONE UNIT per device, so the restored intent is part
    # of this commit, not a second one after it. A restore path names
    # ``host_vars`` explicitly; a template deploy does not, and so can never
    # carry intent into a commit by accident.
    intent, extra_paths = {}, None
    if source_ref:
        intent = _write_restored_intent(list_name, report, source_ref)
        if intent["restored"] or intent["un_onboarded"]:
            # Exactly the restored devices' files, never the tree (C175).
            from modules.nsot.hostvars import committed_rel
            extra_paths = [committed_rel(h)
                           for h in intent["restored"] + intent["un_onboarded"]]
            trailers.append(f"Restored-Intent: {','.join(intent['restored'])}")
            if intent["un_onboarded"]:
                trailers.append(
                    f"Un-Onboarded: {','.join(intent['un_onboarded'])}")

    items = [GoldenItem(p["hostname"], p["config_text"], p["mgmt_ip"],
                        netbox_id=p["netbox_id"], device_uid=p["device_uid"])
             for p in pending]
    result = save_golden(list_name, items, source=workflow,
                         # The person carried in by a job (deploy_job): outside a
                         # request `request_actor()` reads `unauthenticated`, and
                         # the commit would record nobody behind the deploy.
                         actor=actor or request_actor(),
                         message=subject, pipeline_id=batch_id,
                         # The inventory's size, stated (C2105): the save checks coverage
                         # when every capture equals its golden, and names the count.
                         inventory_size=size,
                         baseline=earned["baseline"], allow_new=False,
                         baseline_reasons=(None if earned["baseline"]
                                           else earned.get("baseline_reasons")),
                         standing=standing or None,
                         extra_trailers=trailers, extra_paths=extra_paths)

    repo = _os.path.join(get_list_data_dir(list_name), "config_repo")
    if result.get("ok"):
        clear_post_deploy_staging(repo, [p["hostname"] for p in pending])
        if intent:
            clear_restored_intent_staging(
                repo, intent["restored"] + intent["un_onboarded"])
    else:
        log.error("deploy: batch golden commit failed: %s — captures remain in "
                  ".nsot/staging/post_deploy/%s", result.get("error"),
                  " and restored intent in .nsot/staging/restored_intent/"
                  if intent else "")
    # `intent` here is the restored intent this commit carries; the save's own `intent`, each
    # capture judged against committed intent, is kept as `intent_match` (C3586), so the result
    # can name a device whose saved config departs from its intent.
    return {**result, "batch_id": batch_id, "devices": succeeded,
            "failed_devices": failed, "intent": intent,
            "intent_match": dict(result.get("intent") or {}), **earned}


def _reach_cut(report: dict) -> list:
    """Why this batch earns no baseline because a program it sent cut Mercury's path to a
    device, or ``[]`` (C2270; R5, 2026-10-30: a router's link shut cut Mercury's only path to
    a switch, and the deploy earned baseline/20261030T000810Z with the switch judged by its
    record; the operator, 2026-11-01: such a deploy earns none). A device Mercury cannot reach is not shown at its
    intent at this moment, whatever its record says. A program that shut an interface where
    the cut could not be computed earns none either, naming why: unproven is not shown."""
    from modules.nsot.deploy import DEPLOYED

    out = []
    for entry in report.get("results") or []:
        lost = entry.get("reach_lost")
        if entry.get("outcome") != DEPLOYED or not lost:
            continue
        device = entry.get("device", "?")
        if lost.get("state") == "known":
            if lost.get("cut"):
                out.append(f"{device}'s program cut Mercury's path to "
                           f"{', '.join(lost['cut'])}, so the network is not shown at its "
                           "intent: repair the path, then Save All")
        else:
            out.append(f"whether {device}'s program cut Mercury's path to a device is not "
                       f"known ({lost.get('why') or 'no reason was given'}), so the network "
                       "is not shown at its intent: Save All")
    return out


def _inventory_names(list_name: str):
    """The device names of the batch's own list (C215, never the active one), or ``None``
    when the inventory cannot be read."""
    from modules.nsot.restore import _devices_of

    try:
        return {d.get("hostname", "") for d in _devices_of(list_name)}
    except Exception as exc:                  # noqa: BLE001
        log.warning("deploy: could not read the inventory to judge baseline "
                    "eligibility (%s)", exc)
        return None


def _baseline_earned(report: dict, pending: list, failed: list,
                     source_ref: str = "", *, list_name: str, inventory=None) -> dict:
    """Whether this batch produced a state worth calling a baseline. Asked of every batch
    but a heal's, whose commit makes no network decision (`repo.decides_for_network`, asked
    by `_commit_batch_golden`); *inventory* is the list's device names when the caller read
    them.

    **Each path's baseline is keyed on the claim its tag makes**, which are not
    the same claim:

    * A **deploy** baseline says *this commit's goldens are the network*. The
      goldens in that commit ARE the post-deploy captures, so for devices that
      succeeded it is true by construction. What remains is coverage: every
      targeted device succeeded, and the whole inventory was targeted.
    * A **restore** baseline says *the network is back to the ref's state*.
      That is a claim about content, so it is measured: **every inventory
      device measured equivalent to the ref, whatever path got it there.**
      Pushed, already matching, or needing one line — the tag does not care
      how a device arrived, only that this batch read it back and compared it.

    A device is *measured* only if this batch produced a live capture for it.
    That is why a device with nothing to send is still read (see
    :func:`_measure_unchanged`): "no commands" was decided against a stored
    capture, and a stored capture is a record of an earlier moment, not
    evidence about now. A device skipped at plan time — stale, unconfirmed, no
    golden or no usable intent at the ref — produced no measurement, so it
    blocks the tag rather than being assumed fine.

    Note that residue keeps a restore from earning ``baseline/``, and should:
    merge-only cannot remove it, so the network is demonstrably *not* back to
    the ref. That is the whole point of measuring instead of asserting.

    An earlier version measured content on both paths and compared a *rendered
    template* against a device. A render is a statement of intent, not a whole
    config, so every unmodelled construct read as a difference and a whole-fleet
    template deploy would have been denied a baseline it had earned. Substituting
    ``template_report`` would have been the adjacent-question mistake in the
    other direction: it answers whether the template reproduces the device, not
    whether the commit is the network.
    """
    reasons = []
    if failed:
        reasons.append(f"{W.counted(len(failed), 'device')} did not succeed: {sorted(failed)}")
    reasons += _reach_cut(report)

    if inventory is None:
        from modules.nsot.restore import _devices_of

        try:
            # The batch's own list (C215), never the active one.
            inventory = {d.get("hostname", "") for d in _devices_of(list_name)}
        except Exception as exc:                  # noqa: BLE001
            log.warning("deploy: could not read the inventory to judge baseline "
                        "eligibility (%s)", exc)
            return {"baseline": False, "baseline_reasons": ["inventory unreadable"]}

    measured = {p["hostname"] for p in pending}
    targeted = measured | set(failed)
    missing = sorted(inventory - targeted)
    standing = {}
    if missing and not source_ref:
        # C1454 (2): a device outside the deploy is judged by its record, not refused for
        # being outside it: its committed golden at its committed intent and the last drift
        # run (`startup_source.standing`). The commit re-checks under its lock that nothing
        # judged moved since (`repo._standing_moved`).
        from modules.nsot.startup_source import standing as _standing
        try:
            judged = _standing(list_name, missing)
        except Exception as exc:              # noqa: BLE001
            log.warning("deploy: the standing of the devices outside the batch could not "
                        "be read (%s)", exc)
            judged = {"head": "", "devices": {h: {"ok": False, "why": (
                f"its standing could not be read: {type(exc).__name__}")} for h in missing}}
        off = [h for h in missing if not (judged["devices"].get(h) or {}).get("ok")]
        if off:
            # The count first, as a coverage reason reads (`repo.not_targeted_only`, C885).
            reasons.append(f"{W.counted(len(off), 'device')} not targeted: {off}, not shown at intent ("
                           + ", ".join(f"{h}: {judged['devices'].get(h, {}).get('why') or '?'}"
                                       for h in off) + ")")
        elif judged["head"]:
            standing = {"head": judged["head"],
                        "devices": {h: judged["devices"][h] for h in missing}}
        else:
            reasons.append(f"{W.counted(len(missing), 'device')} not targeted: {missing}, not shown at "
                           "intent (the repository's head could not be read)")
    elif missing:
        reasons.append(f"{W.counted(len(missing), 'device')} not targeted: {missing}")

    if not source_ref:
        return {"baseline": not reasons, "measured": sorted(measured),
                "standing": standing,
                "baseline_reasons": reasons or [
                    "every inventory device is in this commit" + (
                        ", or outside it and shown at its committed intent by its golden and "
                        "the last drift run: " + ", ".join(sorted(standing["devices"]))
                        if standing else "")]}

    # Restore only: the tag claims the network matches the ref, so every
    # inventory device has to have been read back and compared.
    from modules.nsot import roundtrip

    unmeasured = sorted(inventory - measured)
    if unmeasured:
        reasons.append(f"{W.counted(len(unmeasured), 'device')} {W.plural(len(unmeasured), 'was', 'were')} not measured against "
                       f"{source_ref}: {unmeasured}")

    residual = []
    for item in pending:
        target = item.get("target_config")
        if target is None:
            # No target to compare against is not a pass. It is the absence of
            # the measurement the tag is named for.
            residual.append({"device": item["hostname"],
                             "still_differs": ["no reference config to "
                                               "compare against"]})
            continue
        outcome = roundtrip.configs_equivalent(item["config_text"], target)
        if not outcome["equal"]:
            residual.append({
                "device": item["hostname"],
                "still_differs": (outcome["only_left"][:3]
                                  + outcome["only_right"][:3]),
            })
    if residual:
        reasons.append(f"{W.counted(len(residual), 'device')} {W.plural(len(residual), 'does', 'do')} not match {source_ref}: "
                       + ", ".join(r["device"] for r in residual))

    return {"baseline": not reasons, "measured": sorted(measured),
            "residual": residual,
            "baseline_reasons": reasons or [
                f"every inventory device measured equivalent to {source_ref}"]}
