"""The toolbar assistant's panel and its chat (card P7, stage 1; stage 2, docs/design/assistant.md;
PHASE8_PLAN 16.10; the chat, the operator's order of 2026-11-28; modules/ai/assistant.py): a
question answered from the manual's passages and the reads a person has of what is on screen,
drawn in the person's conversation in place; a question the manual does not cover is said and
recorded as a manual gap.

The panel's open state and width are the browser's (nmas_v2.js, nmas_assistant.js); its
conversations are Mercury's, kept per person (`assistant_threads`), so opening it, changing page
or refreshing draws the same exchanges and makes no call. The one call is a person's press of
Send, run as a job (`assistant_turns`): the press is answered at once with its turn, which the
panel re-reads on each announced step (`assistant`) until its answer is drawn."""
import logging

from flask import Blueprint, render_template, request

from modules import csp

log = logging.getLogger(__name__)

bp = Blueprint("assistant_v2", __name__, url_prefix="/v2/assistant")


def _strict(resp, code=200):
    from flask import make_response

    r = make_response(resp, code)
    r.headers["Content-Security-Policy"] = csp.STRICT_POLICY
    return r


def _place(path: str, nav: str = "") -> dict:
    """What the page at *path* is about (`assistant_context.resolve`), on the network the
    request names (the page's own, `routes/page_network`), else the installation's."""
    from modules.ai import assistant_context
    from modules.nsot import listref
    from routes.list_param import named_list

    return assistant_context.resolve(path, network=named_list(request) or listref.active_name(),
                                     nav=nav)


def _args():
    """The page's path and sidebar item, from the form a press sends or the query a read
    asks with."""
    src = request.form if request.method == "POST" else request.args
    return src.get("path", ""), src.get("nav", "")


def _panel(notice: str = "", code: int = 200):
    from modules import identity
    from modules.ai import assistant_threads

    path, nav = _args()
    place = _place(path, nav)
    actor = identity.request_actor()
    thread = assistant_threads.read(actor)
    thread = dict(thread, rows=[assistant_threads.as_drawn(r) for r in thread.get("rows") or []])
    models, chosen = _models(thread)
    return _strict(render_template(
        "v2/_assistant_panel.html", place=place, nav=nav, thread=thread,
        turns=assistant_threads.running(actor), past=assistant_threads.past(actor),
        keep=assistant_threads.KEEP, notice=notice, models=models, chosen=chosen), code)


def _models(thread: dict) -> tuple:
    """The box's model selector: the models the assistant offers (`profiles.choices`), and the
    one chosen, the model this conversation's newest answer to a Send ran on while it is still
    offered (so a choice follows the person across pages and reloads, kept nowhere but the
    answer), else the pin's. An answer asked again on another model (Ask another model…) is
    passed over: its model is that answer's alone, never the box's."""
    from modules.ai import assistant, profiles

    models = profiles.choices(assistant.FEATURE)
    offered = {m["model"] for m in models}
    chosen = profiles.task(assistant.FEATURE)["model"]
    for row in reversed(thread.get("rows") or []):
        if (row or {}).get("again"):
            continue
        ran = ((row or {}).get("got") or {}).get("model")
        if ran:
            if ran in offered:
                chosen = ran
            break
    return models, chosen


@bp.route("/panel", methods=["GET"])
def panel():
    """The panel's head, conversation and box, asked the first time a person opens it on a
    page (the top bar's Assistant), so a page carries only its shell and the AI control's state
    is the one at opening. *path* is the page's own path and query, resolved by the server into
    what the panel is looking at; *nav* is the page's sidebar item, the screen whose passages
    rank first when the path names none. The person's conversation is read, never asked
    again."""
    return _panel()


@bp.route("/place", methods=["GET"])
def place():
    """The head's Looking at chip for the page at *path* (the person moved within a page, its
    address changed): resolved by the server, as the panel's own is. A read."""
    path, nav = _args()
    return _strict(render_template("v2/_assistant_place.html", place=_place(path, nav)))


def _turn(state: dict, code: int = 200):
    return _strict(render_template("v2/_assistant_turn.html", t=state), code)


@bp.route("/ask", methods=["POST"])
def ask():
    """A person's question: refused at once when it is empty or too long (never kept), else
    its turn kept and its job started (`assistant_turns.start`: one recorded, capped AI call a
    pass as the person who asked, and the reads it asks for of the device or incident in view,
    each recorded), and the turn drawn working (which puts Stop in the box's place).

    **Ask another model…** (a plan's card, the operator 2026-11-29: "users can also choose to
    re-evaluate with a different model") is this same press: *again* names the answer asked
    again (its call's id), and the question, the page and its sidebar item are that exchange's
    own, read from the person's own conversation (`_asked_again`), never from the form; *model*
    is the person's choice, refused when it is the model that answered, not one the assistant
    offers, or the press is not a person's. Its answer is a new turn, its plan its own card;
    nothing of the first is approved, discarded or changed. The model is only ever the press's
    *model* or the pin's: nothing chooses it from the question."""
    from modules import identity
    from modules.ai import assistant, assistant_threads, assistant_turns

    question = request.form.get("question", "")
    path, nav = request.form.get("path", ""), request.form.get("nav", "")
    actor = identity.request_actor()
    model = request.form.get("model", "")
    again = None
    if request.form.get("again"):
        asked = _asked_again(actor, request.form.get("again", ""), model)
        if asked.get("refused"):
            got = assistant_turns.drawn_of(asked["refused"], asked.get("question", ""), {})
            return _turn({"state": "done", "row": {"question": got["question"], "got": got,
                                                   "looking_at": ""}})
        question, path, nav, again = (asked["question"], asked["page"], asked["nav"],
                                      asked["again"])
    place_ = _place(path, nav)
    screen = place_.get("screen") or request.form.get("screen", "")
    refused = (assistant.refusal(question) or _not_a_person()
               or _model_refusal(model))
    if refused:
        # A question refused before any call (empty, too long) is said, never kept.
        got = assistant_turns.drawn_of(refused, question, place_)
        return _turn({"state": "done", "row": {"question": got["question"], "got": got,
                                               "looking_at": got["looking_at"]}})
    begun = assistant_threads.begin(actor, question, place_.get("label") or "",
                                    place_.get("asked") or "", nav=nav, again=again)
    if not begun["ok"]:
        return _turn({"state": "refused", "why": begun["error"]}, 409)
    assistant_turns.start(actor, begun["turn"], question, screen, place_, model=model or None)
    # *fresh*: the turn as the press first draws it reads itself once more as soon as it is
    # drawn (`_assistant_turn.html`), so a job that announced its steps or its end before this
    # answer reached the page (a fast answer: the browser had no turn to re-read yet) is never
    # left drawn working (measured 2026-11-29: 1 press in 40 in a real browser).
    return _turn(assistant_threads.turn_of(actor, begun["turn"])
                 | {"turn": begun["turn"], "fresh": True})


def _again_refused(why: str) -> dict:
    return {"ok": False, "state": "refused", "error": "ask_again",
            "detail": f"another model was not asked: {why}", "gap": False}


def _asked_again(actor: str, call_id: str, model: str) -> dict:
    """What Ask another model… asks: ``{"question", "page", "nav", "again"}``, the exchange
    whose answer is the call *call_id* as the person's own conversation keeps it (the question
    as it left, masked; the page and sidebar item it was asked on), and *again* what the new
    turn keeps of it (`assistant_threads._again`); or ``{"refused": <answer>}``: the press is
    not a person's, no model is chosen, no answer of theirs is that call, or *model* is the one
    that answered it (each refusal names what it compared). Whether *model* is one the
    assistant offers is the ask's own check (`_model_refusal`), as for Send."""
    from modules import identity
    from modules.ai import assistant_threads, profiles

    call_id = str(call_id or "")[:64]
    if not identity.pressing()["person"]:
        return {"refused": _again_refused(
            "asking another model is a person's press, and this request's verified identity "
            "is not a person's")}
    if not model:
        return {"refused": _again_refused("no model was chosen to ask")}
    row = assistant_threads.answered(actor, call_id)
    if row is None:
        return {"refused": _again_refused(
            f"no answer of yours in this conversation is the call {call_id}")}
    answered_on = (row.get("got") or {}).get("model") or ""
    if model == answered_on:
        return {"refused": _again_refused(
            f"the model chosen, {model}, is the one that answered it, {answered_on}; choose "
            "another"),
            "question": row.get("question") or ""}
    words = profiles.profile(model)["words"] if model in profiles.MODELS else model
    again = {"of": call_id, "model": model, "words": words}
    if not row.get("nav"):
        # C4373: the exchange kept no sidebar item (every exchange kept before 2026-11-29, or
        # one asked where none was chosen), so its place is read from its page alone, and the
        # answer says so: where a sidebar item chose the screen, the passages may differ.
        again["place"] = "page"
    return {"question": row.get("question") or "", "page": row.get("page") or "",
            "nav": row.get("nav") or "", "again": again}


def _not_a_person():
    """The question's refusal, said at once and never kept, when the press is not a verified
    person's (C4374): a question's calls are recorded with the trigger ``person``, which a
    service actor passing the configure gate must never be; None when it is a person's."""
    from modules import identity

    if identity.pressing()["person"]:
        return None
    return {"ok": False, "state": "refused", "error": "not_a_person",
            "detail": ("Couldn't answer: a question to the assistant is a person's press, and "
                       "this request's verified identity is not a person's."), "gap": False}


def _model_refusal(model: str):
    """The question's refusal, said at once and never kept, when *model* (the box's selector;
    "" for the pin's) is not one the assistant offers (`profiles.choice_refusal`, which the
    gateway asks again at the call); None when it is."""
    from modules.ai import assistant, profiles

    if not model:
        return None
    why = profiles.choice_refusal(assistant.FEATURE, model, person=True)
    if not why:
        return None
    return {"ok": False, "state": "refused", "error": "model_choice",
            "detail": f"Couldn't answer: {why}", "gap": False}


@bp.route("/turn/<turn>", methods=["GET"])
def turn(turn):
    """One question of the person's, as it is now: working with its step, stopping, its
    answer once kept, or lost (its job showed no sign of life: said; the person's next press
    keeps it in the conversation as lost, `assistant_threads.settle_lost`). A read. *turn*
    is the press's id, shaped `assistant_threads.TURN_ID`."""
    from modules import identity
    from modules.ai import assistant_threads

    actor = identity.request_actor()
    return _turn(dict(assistant_threads.turn_of(actor, turn), turn=turn))


@bp.route("/stop", methods=["POST"])
def stop():
    """Stop on the person's question being answered (one at a time per person, so it is the
    one): its turn marked stopped (`assistant_threads.stop`), read by its job; the turn drawn
    stopping, in its place, until its job ends. With none being answered, said."""
    from modules import identity
    from modules.ai import assistant_threads

    actor = identity.request_actor()
    working = [t for t in assistant_threads.running(actor) if t["state"] in ("working",
                                                                             "stopping")]
    if not working:
        return _turn({"state": "refused", "why": "no question of yours is being answered now"},
                     409)
    turn = working[-1]["turn"]
    assistant_threads.stop(actor, turn)
    return _turn(dict(assistant_threads.turn_of(actor, turn), turn=turn))


@bp.route("/new", methods=["POST"])
def new():
    """New conversation: the current one kept in the person's past conversations, as it is;
    the panel drawn again, empty."""
    from modules import identity
    from modules.ai import assistant_threads

    got = assistant_threads.new(identity.request_actor())
    return _panel("" if got["ok"] else f"Not started: {got['error']}.", 200 if got["ok"] else 409)


@bp.route("/reopen", methods=["POST"])
def reopen():
    """A past conversation made the current one again, the current one kept in its place;
    the panel drawn again with it."""
    from modules import identity
    from modules.ai import assistant_threads

    got = assistant_threads.reopen(identity.request_actor(), request.form.get("conversation", ""))
    return _panel("" if got["ok"] else f"Not reopened: {got['error']}.", 200 if got["ok"] else 409)
