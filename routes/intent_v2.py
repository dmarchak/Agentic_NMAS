"""routes/intent_v2.py — the device page's Intent tab, edited in place (board H, signed off
2026-10-04; C444, C481).

Edit turns the read-only card into H's editor: the committed document in a text area, checked
as you type (the checks, the render of the edit against what is committed, what a deploy would
send, the lines the parser does not model and whether each is acknowledged), then one commit
with its reason, bound to the version opened. Every step is `modules/nsot/intent_edit.py`'s
(today's editor, which used it too, left at 7.8 on 2026-10-17, P7-23). The device's own list is carried on every call (a write
path carries its list), never the installation's active one. Nothing here contacts a device.
"""

import json
import logging

from flask import Blueprint, render_template, request

from routes.device_v2 import _device_or_404, _strict, carry_list

log = logging.getLogger(__name__)

bp = Blueprint("intent_v2", __name__, url_prefix="/v2/device")
bp.url_defaults(carry_list)       # the page's network on every URL it draws (C494)


def may_commit() -> dict:
    """Whether the viewer may commit intent (route_gates: approve), from the gate's own
    functions, so the screen cannot disagree with the commit."""
    from modules import preview_confirm

    return preview_confirm.confirm_part(request, "approve")


def editor_ctx(ref, dev, text: str = None, base: str = None, summary: str = "",
               refused: dict = None) -> dict:
    """What H's editing card draws: the document (the committed one unless *text* carries an
    edit in progress), the blob it was opened at, who last changed it, the reason typed."""
    from modules.nsot import hostvars, intent_edit

    host = dev.get("hostname", "")
    opened = {}
    if text is None:
        opened = intent_edit.open_doc(ref.name, host)
        if not opened.get("ok"):
            return {"state": "refused", "host": host, "list": ref.name,
                    "why": opened.get("error", "the committed intent could not be read")}
        text, base = opened["yaml"], opened["base"]
    last = hostvars.last_intent_commit(intent_edit._repo_for(ref.name), host) or {}
    return {"state": "editing", "host": host, "list": ref.name, "text": text, "base": base,
            "summary": summary, "last": last, "refused": refused or {},
            "confirm": may_commit()}


def _card(ctx: dict, code: int = 200):
    return _strict(render_template("v2/_intent_edit.html", c=ctx), code)


@bp.route("/<name>/intent/edit", methods=["GET"])
def edit(name):
    """H's editor in place of the read-only card."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _card(editor_ctx(ref, dev))


@bp.route("/<name>/intent/normalise", methods=["GET"])
def normalise(name):
    """Normalise the formatting… (C1693, board H-N): H's editor opened on the committed
    document in Mercury's own serialisation, at the blob it was read from. Writes nothing: the
    check proves it formatting only, and the commit is the editor's own, refused by the
    server unless the proof passes (`intent_edit.commit`)."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _card(normalise_ctx(ref, dev))


def normalise_ctx(ref, dev) -> dict:
    """H's editing card on the committed document in Mercury's own formatting, with how many
    of its lines changed formatting; the refusal when it cannot be normalised."""
    from modules.nsot import intent_normalise

    ctx = editor_ctx(ref, dev)
    if ctx["state"] != "editing":
        return ctx
    committed = ctx["text"]
    try:
        text = intent_normalise.normalised(committed, ctx["host"])
    except ValueError as exc:
        return {"state": "refused", "host": ctx["host"], "list": ref.name,
                "why": f"its formatting cannot be normalised: {exc}"}
    ctx.update(text=text, normalising={
        "changed": intent_normalise.changed_lines(committed, text),
        "total": len(text.splitlines())})
    return ctx


#: A preview's keys the intent editor's check partial draws (`_intent_check.html`), for a draft
#: in words as for an edit typed by hand.
_CHECK_DRAWN = ("blocking_reasons",
                "column", "deployable", "diffs", "document_changed", "error", "intent_note",
                "line", "masked_not_compared", "message", "ok", "rendered", "template",
                "unmodelled", "vlan_database")
#: A draft's preview keys the row draws: `_intent_words.html`'s and the check partial's, and no
#: others.
_DRAFT_DRAWN = _CHECK_DRAWN + ("changed", "changes", "device_keeps", "yaml",
                               "vs_intent_changed")
#: A typed edit's: the check partial's, with what only the editor's own commit acts on.
_TYPED_DRAWN = _CHECK_DRAWN + ("canonical", "path_dropped", "proof")
#: Of its `diffs`, what the check partial reads (`d.*`), with the golden's sha and time and each
#: pending line's words.
_DIFFS_DRAWN = ("edit_changes", "edit_rows", "from_edit", "from_edit_rows", "golden",
                "not_from", "not_removed", "replaces", "same", "sent")
_PENDING_DRAWN = ("at", "line", "section", "sha", "then", "words")


def _drawn(p: dict, keys: tuple = _DRAFT_DRAWN) -> dict:
    """A preview cut to what its card draws, *keys* (every carried field is drawn)."""
    out = {k: p[k] for k in keys if k in p}
    if "changes" in keys:
        out["changes"] = [{"summary": c.get("summary", "")} for c in p.get("changes") or []
                          if isinstance(c, dict)]
    d = p.get("diffs")
    if isinstance(d, dict):
        out["diffs"] = {k: d[k] for k in _DIFFS_DRAWN if k in d}
        if isinstance(d.get("golden"), dict):
            out["diffs"]["golden"] = {k: d["golden"][k] for k in ("sha", "timestamp")
                                      if k in d["golden"]}
        out["diffs"]["not_from"] = [{k: n[k] for k in _PENDING_DRAWN if k in n}
                                    for n in d.get("not_from") or [] if isinstance(n, dict)]
    return out


@bp.route("/<name>/intent/words", methods=["POST"])
def words(name):
    """Change it in words (PHASE8_PLAN feature 7, 15.16; board F7): one recorded, capped AI
    call as the person who asked, its draft a patch to THIS device's intent alone, previewed by
    the intent editor (`intent_words.change`). Writes nothing; nothing reaches the device."""
    from modules import identity
    from modules.ai import intent_words, profiles, triggers

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    host = dev.get("hostname", "")
    sentence = request.form.get("words", "")
    # The person's answer to Mercury's own question (part 1): which of the candidates a
    # reference or an unknown name means, "*" for every one; it continues the same draft.
    phrase, chosen = request.form.get("phrase", ""), request.form.getlist("pick")
    picks = {phrase: "*" if "*" in chosen else chosen} if phrase and chosen else None
    # The person's answer to Mercury's other questions (C1907: both ends, alternatives, an
    # area, a description's text): a button's value, or the field's text; the same draft
    # continues from the sentence as decided.
    kind = request.form.get("ask", "")
    value = request.form.get("answer", "") or request.form.get("answer_text", "")
    answer = {"kind": kind, "value": value} if kind else None
    actor = identity.request_actor()
    got = intent_words.change(ref.name, sentence, actor=actor, trigger=triggers.person(actor),
                              devices=[host], picks=picks, answer=answer)
    pin = profiles.TASKS.get(intent_words.FEATURE) or {}
    # C4562: the model's id; the row says it by name (`model_words`), the id on hover.
    model = pin.get("model", "")
    # What the row draws, and only that (every carried field is drawn): the answer in words,
    # how the names were read, Mercury's question or the unknown name with the device's
    # interfaces, and each preview as the editor's check partial reads it (the patch and its
    # base, which a commit will carry, are not drawn here).
    w = {k: got[k] for k in ("ok", "error", "detail", "clarify", "by", "cost_usd",
                             "resolutions", "resolution_said", "choose", "unknown", "call_id",
                             "decided", "typed_masked")
         if k in got}
    if got.get("question"):
        q = got["question"]
        w["question"] = {"kind": q["kind"], "question": q["question"],
                         "choices": [{"label": c["label"], "value": str(c["value"])}
                                     for c in q.get("choices") or []],
                         "field": q.get("field")}
    w["previews"] = [_drawn(p) for p in got.get("previews") or []]
    for drawn, p in zip(w["previews"], got.get("previews") or []):
        drawn["hostname"] = p.get("hostname", "")
        if p.get("draft"):
            # Part 2: what Commit this draft posts back, exactly as drafted (its digest is on
            # the call's use row, so a commit handed anything else is refused).
            drawn.update(draft=p["draft"], base=p.get("base", ""),
                         patch_json=json.dumps(p.get("patch"), sort_keys=True))
    if got.get("pair"):
        # C1908: one draft of both ends; Commit both devices' intent posts both patches back,
        # exactly as drafted (the pair's digest is on the call's use row).
        from modules.nsot import paired_deploy
        pr = got["pair"]
        w["pair"] = {"device": pr["device"], "port": pr["port"], "far": pr["far"],
                     "far_port": pr["far_port"], "facts": list(pr.get("facts") or []),
                     # The link the commit carries on to the paired deploy (C1909).
                     "link": paired_deploy.link_text(pr),
                     "existing": [{"said": e["said"], "bears": bool(e["bears"])}
                                  for e in pr.get("existing") or []],
                     "draft": pr.get("draft", ""), "pair_json": json.dumps(
                         [{"hostname": p.get("hostname"), "patch": p.get("patch"),
                           "base": p.get("base", "")} for p in got.get("previews") or []],
                         sort_keys=True) if pr.get("draft") else ""}
    shown = got.get("decided") or sentence
    if got.get("typed_masked"):
        # What was masked before sending (C1845) is drawn back masked too, in the box and in
        # the commit's one line that starts from it: the value is never in the page.
        from modules import redact
        shown = redact.redact_typed(shown)
    return _strict(render_template("v2/_intent_words.html", host=host,
                                   w=dict(w, sentence=shown, model=model)))


@bp.route("/<name>/intent/words/commit", methods=["POST"])
def words_commit(name):
    """Commit this draft (feature 7's part 2): the drafted patch committed to THIS device's
    intent by the verified person, through the intent editor's write path, as ``Source:
    ai-draft`` with the call's ``AI-Call:`` (`intent_patch.commit_draft`): refused when the
    intent moved since the draft or the patch is not the one drafted. With ``plan``, the deploy
    preview opens next (the existing path: preview, confirm by hash, apply, verify, rollback),
    never confirmed for the person. Nothing reaches the device here."""
    from modules import identity
    from modules.nsot import intent_patch

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    host = dev.get("hostname", "")
    actor = identity.request_actor()
    call_id = request.form.get("call_id", "")
    if request.form.get("pair") == "1":
        # C1908: both ends of a link, one commit; no plan opens by itself: the answer offers the
        # paired deploy (C1909), the plan for both devices with the link carried. The pair's
        # patches travel in `patch`, the field the confirm is bound to (operation_stages), as
        # one device's does; the link the draft was made for in `link`.
        got = intent_patch.commit_pair(ref.name, call_id, request.form.get("patch", ""),
                                       request.form.get("summary", ""), actor,
                                       link_text=request.form.get("link", ""))
        w = {"committed": {k: got.get(k) for k in ("ok", "commit", "changed", "error", "stage",
                                                    "message", "hostnames", "deploy", "link",
                                                    "link_words")
                           if k in got},
             "call_id": call_id, "actor": actor, "sentence": request.form.get("words", ""),
             "list": ref.name}
        return _strict(render_template("v2/_intent_words.html", host=host, w=w),
                       200 if got.get("ok") else got.get("status", 400))
    got = intent_patch.commit_draft(ref.name, host, call_id, request.form.get("patch", ""),
                                    request.form.get("base", ""), request.form.get("summary", ""),
                                    actor)
    if got.get("ok") and got.get("commit") and request.form.get("plan") == "1":
        from flask import make_response, redirect, url_for
        plan = url_for("device_v2.device", name=host, tab="intent", op="deploy", list=ref.name)
        if request.headers.get("HX-Request"):
            resp = make_response("", 204)
            resp.headers["HX-Redirect"] = plan
            return resp
        return redirect(plan)
    # The row again, saying what happened: the commit (and Plan deploy… next), or why not.
    w = {"committed": {k: got.get(k) for k in ("ok", "commit", "changed", "error", "stage",
                                                "message") if k in got},
         "call_id": call_id, "actor": actor, "sentence": request.form.get("words", "")}
    return _strict(render_template("v2/_intent_words.html", host=host, w=w),
                   200 if got.get("ok") else got.get("status", 400))


@bp.route("/<name>/intent/check", methods=["POST"])
def check(name):
    """The edit, checked as typed: `intent_edit.preview`. Writes nothing."""
    from modules.nsot import intent_edit

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    text = request.form.get("yaml", "")
    p = _drawn(intent_edit.preview(ref.name, dev.get("hostname", ""), text), _TYPED_DRAWN)
    # The editor's Commit, drawn again beside the answer (out of band): for a formatting-only
    # edit it names it and waits on the proof (C1693, board H-N).
    return _strict(render_template("v2/_intent_check.html", p=p, host=dev.get("hostname", ""),
                                   text=text, list_name=ref.name,
                                   commit_oob=may_commit().get("may")))


@bp.route("/<name>/intent/acknowledge", methods=["POST"])
def acknowledge(name):
    """The editor again, its document's ``unmodeled_ack`` set to the lines ticked (C481).
    Writes nothing: the acknowledgement is committed with the edit, in git, with its reason."""
    from modules.nsot import intent_edit

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    text = intent_edit.acknowledge(request.form.get("yaml", ""), request.form.getlist("ack"))
    return _card(editor_ctx(ref, dev, text=text, base=request.form.get("base", ""),
                            summary=request.form.get("summary", "")))


@bp.route("/<name>/intent/commit", methods=["POST"])
def commit(name):
    """Commit the edit as the verified person, bound to the version opened: the result in
    place, or the refusal when intent moved (both changes; the edit placed on theirs when
    they touch different lines), or the editor again with its error."""
    from modules import identity
    from modules.nsot import intent_edit

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    host = dev.get("hostname", "")
    text, base = request.form.get("yaml", ""), request.form.get("base", "")
    summary = request.form.get("summary", "")
    got = intent_edit.commit(ref.name, host, text, summary, base, identity.request_actor(),
                             path_ack=request.form.get("path_ack", ""))
    if got.get("stage") == "moved":
        return _card({"state": "moved", "host": host, "list": ref.name, "m": got,
                      "text": text, "summary": summary}, 409)
    if not got.get("ok"):
        # What the refusal draws, and only that (every carried field is drawn): its words, the
        # line and column it names, and a formatting-only commit's proof (C1693).
        refused = {k: got[k] for k in ("error", "line", "column", "proof") if k in got}
        return _card(editor_ctx(ref, dev, text=text, base=base, summary=summary,
                                refused=refused), got.get("status", 400))
    p = intent_edit.preview(ref.name, host, text)
    offer = deploy_offer_ctx(ref, dev)
    # C2202: the subject as committed (`repo.mask_message`, the commit's own mask), so a line
    # that held a secret shape is drawn masked and said, never as typed.
    from modules.nsot import repo as _repo
    typed = f"host_vars: {host} {summary}"
    subject = _repo.mask_message(typed)
    # C2331 (the operator's walk, 2026-11-03): the offer's Set value… opens the Secret
    # references card's form, and the commit's result replaced the section that held the card,
    # so its press had no target. The result draws the card while a reference has no value.
    return _card({"state": "done", "host": host, "list": ref.name, "r": got, "p": p,
                  "subject": subject, "masked": subject != typed,
                  "actor": identity.request_actor(), "offer": offer,
                  "secrets": secrets_ctx(ref, dev) if offer.get("missing") else None})


def deploy_offer_ctx(ref, dev) -> dict:
    """What the commit result's deploy offer draws (C2288): each reference the committed intent
    names that holds no value, with Set value… where it may be set, and whether Plan a deploy…
    is offered (only when none is missing: its deploy would be refused). Never a value. A
    listing that cannot be read is said, and Plan a deploy… stays offered (its own plan then
    names what is missing)."""
    from modules.nsot import secret_refs

    host = dev.get("hostname", "")
    try:
        sr, error = secret_refs.listing(ref.name, host,
                                        signs_in_as=dev.get("username") or ""), ""
    except Exception as exc:                          # noqa: BLE001 (said on the result)
        sr, error = {"refs": []}, type(exc).__name__
    missing = [{"ref": r["ref"], "for": r["for"], "settable": r["settable"]}
               for r in sr["refs"] if r["state"] == "none"]
    return {"host": host, "missing": missing, "error": error,
            "may": bool(may_commit().get("may"))}


@bp.route("/<name>/intent/deploy-offer", methods=["GET"])
def deploy_offer(name):
    """The commit result's deploy offer alone (C2288), re-read when a value is stored
    (`nmas:credentials`): Plan a deploy… once every reference holds a value. Reads only."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _strict(render_template("v2/_intent_deploy_offer.html",
                                   o=deploy_offer_ctx(ref, dev)))


@bp.route("/<name>/intent/reopen", methods=["POST"])
def reopen(name):
    """After intent moved: the editor opened at what is committed now, the person's edit
    placed on it (only when the two touched different lines). Nothing is committed for them."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _card(editor_ctx(ref, dev, text=request.form.get("yaml", ""),
                            base=request.form.get("base", ""),
                            summary=request.form.get("summary", "")))


def secrets_ctx(ref, dev, opened: str = "", refused: str = "", done: dict = None) -> dict:
    """What the Intent tab's Secret references card draws (board H-S, C235;
    `modules/nsot/secret_refs.py`): every reference the committed intent names with its state,
    never a value; Set value…'s form for *opened* (a reference the card lists and may set);
    a refusal's words; the set just made. A listing that cannot be read is said, never drawn
    as an empty card."""
    from modules.nsot import secret_refs

    host, signs_in_as = dev.get("hostname", ""), dev.get("username") or ""
    try:
        sr, error = secret_refs.listing(ref.name, host, signs_in_as=signs_in_as), ""
    except Exception as exc:                          # noqa: BLE001 (said on the card)
        log.error("intent secrets: %s's references could not be read: %s", host,
                  type(exc).__name__)
        sr, error = {"refs": [], "counts": {}}, type(exc).__name__
    settable = {r["ref"] for r in sr["refs"] if r["settable"]}
    return {"host": host, "list": ref.name, "sr": sr, "error": error,
            "opened": opened if opened in settable else "", "refused": refused,
            "done": done or {}, "may": may_commit(), "signs_in_as": signs_in_as}


def _secrets_card(ctx: dict, code: int = 200):
    return _strict(render_template("v2/_intent_secrets.html", c=ctx), code)


@bp.route("/<name>/intent/secrets", methods=["GET"])
def secrets(name):
    """The Secret references card alone; ``?set=<ref>`` opens Set value… for that reference.
    Reads the committed intent and the credential store's kinds; never a value."""
    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    return _secrets_card(secrets_ctx(ref, dev, opened=request.args.get("set", "").strip()))


@bp.route("/<name>/intent/secrets/set", methods=["POST"])
def secrets_set(name):
    """Store a typed value for one reference, as the verified person (`secret_refs.set_value`):
    the card again with the set made, or Set value… open with the checks that failed. The
    value is never drawn back, and nothing is sent to the device."""
    from modules import identity
    from modules.nsot import secret_refs

    found, refusal = _device_or_404(name)
    if refusal is not None:
        return refusal
    ref, dev = found
    which = request.form.get("ref", "").strip()
    actor = identity.request_actor()
    try:
        got = secret_refs.set_value(ref.name, dev.get("hostname", ""), which,
                                    request.form.get("value", ""),
                                    request.form.get("again", ""),
                                    request.form.get("reason", ""), actor=actor,
                                    signs_in_as=dev.get("username") or "")
    except secret_refs.Refused as exc:
        return _secrets_card(secrets_ctx(ref, dev, opened=which, refused=str(exc)), 400)
    rec = got.get("record") or {}
    return _secrets_card(secrets_ctx(ref, dev, done={
        "ref": which, "by": actor, "commit": rec.get("commit", ""),
        "record_error": rec.get("error") or rec.get("commit_error") or ""}))
