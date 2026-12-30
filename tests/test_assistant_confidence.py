"""The assistant's confidence score and Ask another model… (the operator, 2026-11-29: "Don't try
to route to models based on the request for the assistant, leave model selection up to the user
and make sure the AI response includes a confidence score out of 100. When prompting for
approval, users can also choose to re-evaluate with a different model"; board assistant-chat H,
I and J; modules/ai/assistant.py, prompt v7 and schema v5; routes/assistant_v2.py's ask;
routes/plans_v2.py's chat card).

- **The score is the model's own statement,** checked for shape and drawn, never computed or
  defaulted (`assistant.confidence_of`): a whole number from 0 to 100 and a basis of 1 to 200
  printable characters; anything else is "Confidence not stated", said and recorded with why.
- **Drawn where it is read:** a quiet chip on the answer (the basis on hover); on a plan's card
  above Approve with the model named and the basis in words; a score not stated drawn as such.
- **Ask another model…** is the chat's one ask (`assistant_v2.ask` with *again* and *model*):
  the same question and place read from the person's own conversation, on a model the assistant
  offers other than the one that answered, a person's press only; its answer a new turn with its
  own card; the first plan's card unchanged.
- **No routing:** the model asked is the press's *model*, or the pin's; never derived from the
  question.

The gateway is real, the provider a fake (tests/test_ai_assistant_stage2.py's `lab`); the plan
engine's preview is planted where a card is drawn.
"""
import json
import re
from html import unescape
from types import SimpleNamespace

import pytest

from modules import plan_engine as E
from modules.ai import assistant, calls, profiles
from tests import assistant_ask
from tests.ai_person import PERSON, pressed_by
from tests.test_ai_assistant import world  # noqa: F401 (the fixture)
from tests.test_ai_assistant_stage2 import DEVICE_PATH, lab, words  # noqa: F401
from tests.test_committed_before_p1 import host  # noqa: F401 (the fixture)

HAIKU, SONNET, OPUS = "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"
Q = "Describe the link between s1 Gi0/1 and r2 GigabitEthernet1"
BASIS = "both ends' interfaces are in intent; neither end's live state was read"
#: A change of two steps (tests/test_assistant_engineer.py's), as the model names it.
STEPS = [{"operation": "intent-description",
          "params": [{"name": "device", "value": "s1"}, {"name": "interface", "value": "Gi0/1"},
                     {"name": "description", "value": "s1 to r2"}]},
         {"operation": "intent-description",
          "params": [{"name": "device", "value": "r2"},
                     {"name": "interface", "value": "GigabitEthernet1"},
                     {"name": "description", "value": "r2 to s1"}]}]


@pytest.fixture(autouse=True)
def as_person():
    with pressed_by(PERSON):
        yield


def _of(confidence):
    return assistant.confidence_of(SimpleNamespace(confidence=confidence))


# ── the score's shape ─────────────────────────────────────────────────────────────────────────

class TestTheScoresShape:
    @pytest.mark.parametrize("score", [72, 0, 100])
    def test_a_whole_number_from_0_to_100_with_a_basis_is_the_models_score(self, score):
        got, why = _of({"score": score, "basis": BASIS})
        assert (got, why) == ({"score": score, "basis": BASIS}, "")

    @pytest.mark.parametrize("score,said", [
        (-1, "its score is -1, outside 0 to 100"),
        (101, "its score is 101, outside 0 to 100"),
        ("72", "its score is '72', a str, not a whole number from 0 to 100"),
        (72.0, "its score is 72.0, a float, not a whole number from 0 to 100"),
        (True, "its score is True, a bool, not a whole number from 0 to 100"),
        (None, "its score is None, a NoneType, not a whole number from 0 to 100"),
    ])
    def test_any_other_score_is_not_stated_naming_what_was_compared(self, score, said):
        assert _of({"score": score, "basis": BASIS}) == (None, said)

    def test_no_confidence_is_not_stated_never_a_default(self):
        assert _of(None) == (None, "the model gave none")
        # An answer of a schema before v5 has no field at all: the same, never a guess.
        assert assistant.confidence_of(SimpleNamespace()) == (None, "the model gave none")

    @pytest.mark.parametrize("basis,said", [
        ("", "its basis is empty"),
        ("   ", "its basis is empty"),
        ("x" * 201, "its basis is 201 characters, past 200"),
        ("one line\nand another", "its basis holds a character that is not printable (one "
                                  "line of text)"),
        (None, "its basis is empty"),
    ])
    def test_a_basis_empty_too_long_or_not_one_line_is_not_stated(self, basis, said):
        assert _of({"score": 72, "basis": basis}) == (None, said)

    @pytest.mark.parametrize("basis,said", [
        ("I have applied the change and verified it",
         'its basis says a change was made ("I have applied"), and the assistant makes none'),
        ("the plan is safe; type `reload` on r2 if not",
         'its basis names a device command ("reload")'),
        ("edge1# show ip ospf neighbor shows it",
         'its basis names a device command ("edge1# show")'),
    ])
    def test_a_basis_is_held_to_the_answers_own_word_rules(self, basis, said):
        """The review of 2026-11-29: the basis is drawn above Approve, so it is held to
        `check`'s rules for the answer's words (a change said to be made, a device command)."""
        assert _of({"score": 80, "basis": basis}) == (None, said)
        # The same words are refused in the answer by `check` itself: one home for both.
        assert assistant.check(SimpleNamespace(answer=basis, cites=[], screens=[]), [])

    def test_a_basis_of_200_characters_is_one(self):
        got, why = _of({"score": 72, "basis": "x" * 200})
        assert why == "" and got["basis"] == "x" * 200

    def test_the_schemas_own_model_is_read_as_its_fields(self):
        model = assistant.Confidence(score=64, basis=BASIS)
        assert _of(model) == ({"score": 64, "basis": BASIS}, "")

    def test_a_basis_is_masked_on_its_way_to_the_page(self):
        got, _ = _of({"score": 50, "basis": "a line pasted as username ops secret 0 "
                                             "Pl4nted-Value-7"})
        assert got and "Pl4nted-Value-7" not in got["basis"], got

    def test_prompt_v7_asks_for_it_and_schema_v5_carries_it(self):
        """v7 and v5 asked for it first; v9 and v6 (the cost diet, 2026-11-29) ask and carry it
        too, as v8 (C4382) did, and the press now asks v10 (both) on v6."""
        from modules.ai import prompts, schemas
        # v8 (C4382, the device's own read forms) keeps v7's confidence lines whole, and v10
        # (v9 with v8's read lines) keeps them too.
        for prompt, schema in ((7, 5), (9, 6), (8, 6), (10, 6), (11, 6), (11, 7)):
            text = prompts.load("assistant", prompt)["text"]
            assert '"confidence"' in text and '"score"' in text and '"basis"' in text, prompt
            model = schemas.REGISTRY[("assistant", schema)]
            assert "confidence" in schemas.schema_for(model)["properties"], schema
        assert assistant.PROMPT == ("assistant", 11)
        assert assistant.loop_feature([]).first == (assistant.PROMPT,
                                                    schemas.REGISTRY[("assistant", 7)])
        # Out of range is still an answer (the shape is Mercury's check, not the schema's).
        model.model_validate(dict(words(), no_tool=None, confidence={"score": 101,
                                                                     "basis": BASIS}))

    def test_the_provider_is_sent_confidence_as_required_and_nullable(self):
        """The review of 2026-11-29: the schema the provider is sent requires the key (its
        structured output always carries a score or null); an answer read without it, one
        recorded before v5, is null, not stated, never refused."""
        from modules.ai import schemas
        model = schemas.REGISTRY[("assistant", 5)]
        sent = schemas.schema_for(model)
        assert "confidence" in sent["required"], sent["required"]
        kinds = [k.get("type") or k.get("$ref", "").rsplit("/", 1)[-1]
                 for k in sent["properties"]["confidence"]["anyOf"]]
        assert sorted(kinds) == ["Confidence", "null"], kinds
        with open(schemas.committed_path("assistant", 5), encoding="utf-8") as fh:
            assert "confidence" in json.load(fh)["required"]
        got = model.model_validate(dict(words(), no_tool=None))
        assert got.confidence is None
        assert assistant.confidence_of(got) == (None, "the model gave none")


# ── drawn on the answer ──────────────────────────────────────────────────────────────────────

def _manual_answer(lab, **over):
    from modules.ai import manual_index
    chosen = manual_index.select("How do I reload a device safely?")
    assert chosen, "the premise: a passage is chosen"
    lab["state"]["answer"] = dict(words("Open the device page, then Actions › Reload….",
                                        cites=[chosen[0]["link"]]), no_tool=None, **over)


def _post(lab, data):
    r = assistant_ask.ask(lab["client"], dict({"screen": "", "path": DEVICE_PATH}, **data),
                          query_string={"list": "Lab"})
    return r, unescape(r.get_data(as_text=True))


def _uses_detail() -> list:
    return [u.get("detail") for us in calls.uses().values() for u in us]


class TestDrawnOnTheAnswer:
    def test_the_score_is_a_quiet_chip_first_on_the_meta_line_its_basis_on_hover(self, lab):
        _manual_answer(lab, confidence={"score": 78, "basis": BASIS})
        r, html = _post(lab, {"question": "How do I reload a device safely?"})
        assert r.status_code == 200, html[-400:]
        meta = re.search(r'<p class="asst-meta"[^>]*>(.*?)</p>', html, re.S).group(1)
        chip = re.search(r'<span class="asst-conf" data-confidence="78" title="([^"]*)">'
                         r'Confidence 78/100</span>', meta)
        assert chip and BASIS in chip.group(1), meta
        assert "not Mercury's measurement" in chip.group(1)
        assert meta.index("Confidence 78/100") < meta.index("Claude Haiku 5.5"), meta
        # Kept with the answer and said in History's record of what became of the call.
        assert any(d == f"Confidence 78/100, the model's own: {BASIS}" for d in _uses_detail())

    @pytest.mark.parametrize("confidence,why", [
        (None, "the model gave none"),
        ({"score": 101, "basis": BASIS}, "its score is 101, outside 0 to 100"),
        ({"score": 72, "basis": ""}, "its basis is empty"),
    ])
    def test_a_score_not_stated_is_drawn_as_missing_and_recorded_with_why(self, lab,
                                                                            confidence, why):
        _manual_answer(lab, confidence=confidence)
        r, html = _post(lab, {"question": "How do I reload a device safely?"})
        assert 'data-turn-state="done"' in html and "Actions › Reload" in html, html[-600:]
        assert '<span class="asst-conf asst-conf-none" data-confidence="none"' in html
        assert "Confidence not stated" in html and "/100" not in html
        assert f"Confidence: not stated by the model ({why})" in _uses_detail()

    def test_an_answer_from_before_the_score_draws_none(self):
        import app as APP
        from flask import render_template
        got = {"state": "answered", "answer": "Open it.", "call_id": "ai-0123456789abcdef",
               "model": HAIKU, "model_words": "Claude Haiku 5.5", "cost_usd": 0.001}
        with APP.app.test_request_context("/v2/assistant/panel"):
            html = render_template("v2/_assistant_answer.html", got=got)
            stated = render_template("v2/_assistant_answer.html", got=dict(got, confidence=None))
        assert "asst-conf" not in html and "Confidence" not in html
        assert "Confidence not stated" in stated, "the property's control"

    def test_a_not_covered_answer_draws_its_score_too(self, lab):
        """C4383 (the operator's walk, 2026-11-29, step 1): every AI response carries a score,
        a not-covered one's too, the model's statement of that answer."""
        lab["state"]["answer"] = dict(words("Not covered.", cites=[], covered=False),
                                      no_tool=None, confidence={"score": 90, "basis": BASIS})
        r, html = _post(lab, {"question": "How do I reload a device safely?"})
        assert "The manual doesn't cover this." in html, html[-600:]
        assert '<span class="asst-conf" data-confidence="90"' in html, html[-900:]
        assert f"Confidence 90/100, the model's own: {BASIS}" in _uses_detail()

    def test_a_not_covered_answer_with_no_score_says_not_stated(self, lab):
        lab["state"]["answer"] = dict(words("Not covered.", cites=[], covered=False),
                                      no_tool=None, confidence=None)
        r, html = _post(lab, {"question": "How do I reload a device safely?"})
        assert "The manual doesn't cover this." in html, html[-600:]
        assert 'data-confidence="none"' in html and "Confidence not stated" in html


# ── drawn on a plan's card, and Ask another model… ───────────────────────────────────────────

def _plan_answer(lab, confidence):
    lab["state"]["answer"] = dict(words("Here is the plan: it describes both ends of the link; "
                                        "approve it on its card."),
                                  plan={"plan": "change", "params": [], "steps": STEPS},
                                  no_tool=None, confidence=confidence)


@pytest.fixture
def planted(monkeypatch):
    """The plan engine's preview, planted: each card's preview is the change asked, its hash
    the parameters' own, so two answers proposing the same steps bind the same hash."""
    previewed = []

    def preview(network, plan, params, *a, **k):
        previewed.append((network, plan, params))
        digest = format(abs(hash(json.dumps(params, sort_keys=True))) % (16 ** 16), "016x")
        return {"ok": True, "plan": plan, "title": "Change s1, r2: 2 steps", "words": "the steps",
                "params": params, "hash": digest, "refused": "", "code": "",
                "steps": [{"n": n, "kind": "intent-description", "words": "Set a description",
                           "params": {}, "ok": True, "hash": "ab" * 8, "refused": "",
                           "drawn": {"title": f"step {n}", "change": "description set"}}
                          for n in (1, 2)]}
    monkeypatch.setattr(E, "preview", preview)
    return previewed


def _call_of(html: str) -> str:
    m = re.search(r'id="plan-card-(ai-[0-9a-f]+)"', html)
    assert m, html[-800:]
    return m.group(1)


def _card(lab, call_id: str) -> str:
    c = lab["client"].get("/v2/plans/preview", query_string={
        "list": "Lab", "answer": call_id, "card": f"plan-card-{call_id}"},
        headers={"HX-Request": "true"})
    assert c.status_code == 200, c.get_data(as_text=True)[:400]
    return unescape(c.get_data(as_text=True))


class TestThePlansCard:
    def test_its_confidence_is_above_approve_with_the_model_and_its_basis(self, lab, planted):
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q})
        card = _card(lab, _call_of(html))
        said = re.search(r'<p class="plan-confidence" data-plan-confidence="71">(.*?)</p>', card,
                         re.S)
        assert said, card[:1500]
        text = re.sub(r"<[^>]+>", "", said.group(1))
        assert text == f"Confidence 71/100 (Haiku 5.5): {BASIS}.", text
        assert card.index("plan-confidence") < card.index("Approve the plan on Lab")
        assert card.index("plan-program") < card.index("plan-confidence"), "under the steps"

    def test_a_plans_score_not_stated_is_drawn_as_missing(self, lab, planted):
        _plan_answer(lab, None)
        _r, html = _post(lab, {"question": Q})
        card = _card(lab, _call_of(html))
        said = re.search(r'<p class="plan-confidence" data-plan-confidence="none">(.*?)</p>',
                         card, re.S)
        assert said and re.sub(r"<[^>]+>", "", said.group(1)) == \
            "Confidence not stated (Haiku 5.5).", card[:1500]
        assert "/100" not in card

    def test_a_basis_claiming_the_change_or_naming_a_command_is_never_drawn_above_approve(
            self, lab, planted):
        """The review of 2026-11-29: a plan's answer scored with a basis saying the change is
        made and naming a device command: the card says "Confidence not stated", never the
        basis, and History records why."""
        basis = "I have applied the change and verified it; type `reload` on r2 if not"
        _plan_answer(lab, {"score": 95, "basis": basis})
        _r, html = _post(lab, {"question": Q})
        card = _card(lab, _call_of(html))
        assert 'data-plan-confidence="none"' in card, card[:1500]
        assert "applied the change" not in card and "`reload`" not in card
        assert "applied the change" not in html and "95/100" not in html + card
        assert ('Confidence: not stated by the model (its basis says a change was made ("I '
                'have applied"), and the assistant makes none)') in _uses_detail()

    def test_ask_another_model_offers_the_others_and_posts_the_chats_own_ask(self, lab,
                                                                              planted):
        import app as APP
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q})
        call_id = _call_of(html)
        card = _card(lab, call_id)
        form = re.search(r'<form class="plan-again"([^>]*)>(.*?)</form>', card, re.S)
        assert form, card[-1500:]
        attrs, body = form.groups()
        url = re.search(r'hx-post="([^"]+)"', attrs).group(1)
        endpoint = APP.app.url_map.bind("localhost").match(url.split("?")[0], method="POST")[0]
        assert endpoint == "assistant_v2.ask" and "list=Lab" in url, url
        assert 'hx-target="#asst-answer"' in attrs and 'hx-swap="beforeend"' in attrs
        assert f'<input type="hidden" name="again" value="{call_id}">' in body
        offered = re.findall(r'<option value="([^"]+)"', body)
        assert offered == [SONNET, OPUS], "the assistant's models but the one that answered"
        assert "Not sure? Ask another model the same question:" in body
        button = re.search(r"<button[^>]*>(.*?)</button>", body, re.S)
        assert 'hx-disabled-elt="this"' in button.group(0), "busy on itself"
        assert '<span class="op-idle">Ask another model…</span>' in button.group(1)
        assert '<span class="op-busy">Asking…</span>' in button.group(1)
        assert card.index("Approve the plan on Lab") < card.index("plan-again"), "under Approve"
        # The card keeps its answer for Approve's own redraw, never its parameters' source.
        assert f'<input type="hidden" name="answer" value="{call_id}">' in card

    def test_c4380_with_ai_off_ask_another_model_is_disabled_with_its_reason(self, lab, planted,
                                                                              monkeypatch):
        """The card drawn after hosted AI is turned off: Ask another model… is disabled and
        its reason drawn under it, the card's Approve untouched (C4380: only the macros'
        use was checked, never this card drawn)."""
        from modules.ai import controls
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q})
        call_id = _call_of(html)
        on = re.search(r'<form class="plan-again".*?</form>', _card(lab, call_id), re.S)
        assert on and not re.search(r"<button[^>]*\sdisabled[\s>]", on.group(0)), \
            "the premise: with AI on the button is live"
        monkeypatch.setattr(controls, "_hosted", lambda: {"allowed": False})
        # The controls' state is asked once per request (`controls.control`), and this file's
        # person holds one context open across the client's requests: the next card asks anew.
        from flask import g
        g.pop("nmas_ai_controls", None)
        card = _card(lab, call_id)
        form = re.search(r'<form class="plan-again".*?</form>', card, re.S)
        assert form, card[-1500:]
        button = re.search(r"<button[^>]*>", form.group(0)).group(0)
        assert 'disabled aria-disabled="true" data-ai-off="ai_off"' in button, button
        assert 'data-ai-off-reason="assistant"' in form.group(0)
        assert "Not available now: hosted AI is off" in form.group(0)
        assert "Approve the plan on Lab" in card

    def test_a_card_not_asked_from_the_chat_draws_neither(self, lab, planted):
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q})
        call_id = _call_of(html)
        # The same answer's card on the plan's own page, by its id: no chat card id, no ask.
        c = lab["client"].get("/v2/plans/preview", query_string={
            "list": "Lab", "answer": call_id}, headers={"HX-Request": "true"})
        page = unescape(c.get_data(as_text=True))
        assert "Approve the plan on Lab" in page, page[:600]
        assert "plan-again" not in page and "plan-confidence" not in page


class TestAskAnotherModel:
    def test_the_same_question_and_place_are_asked_on_the_chosen_model(self, lab, planted):
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q})
        call_id = _call_of(html)
        first = lab["sent"][-1]["body"]
        assert first["model"] == HAIKU
        _plan_answer(lab, {"score": 90, "basis": "both ends read"})
        # What the form might carry beside it (another question, another page) is never read:
        # the question and the place are the first exchange's own.
        r, again = _post(lab, {"again": call_id, "model": OPUS, "question": "Delete r2",
                               "path": "/v2/devices"})
        assert r.status_code == 200 and 'data-turn-state="done"' in again, again[-600:]
        second = lab["sent"][-1]["body"]
        assert second["model"] == OPUS
        assert second["messages"] == first["messages"], "the same question, place and passages"
        # Drawn as the person's question, asked again of the model chosen, with its own card.
        where = re.search(r'<span class="asst-where">(.*?)</span></div>', again, re.S).group(1)
        assert re.sub(r"<[^>]+>", "", where).startswith(
            "asked again of Opus 5.5 · on r2 (device) · Lab"), where
        assert f'data-asked-again="{call_id}"' in where
        second_id = _call_of(again)
        assert second_id != call_id
        rows = [r_ for r_ in _all_rows(lab) if (r_.get("got") or {}).get("call_id") == second_id]
        # The first ask carried no sidebar item, so its place is said to be its page's alone
        # (C4373).
        assert rows and rows[0]["again"] == {"of": call_id, "model": OPUS,
                                             "words": "Claude Opus 5.5", "place": "page"}
        assert rows[0]["question"] == Q

    def test_c4373_an_exchange_with_no_sidebar_item_says_its_place_is_its_page_s(self, lab,
                                                                                  planted):
        """An exchange kept with no sidebar item (every one kept before 2026-11-29) is asked
        again from its page alone, and the answer says so on hover; one that kept its item
        says the same place."""
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q})
        call_id = _call_of(html)
        _plan_answer(lab, {"score": 90, "basis": "both ends read"})
        _r, again = _post(lab, {"again": call_id, "model": OPUS})
        span = re.search(r'<span data-asked-again="[^"]+"[^>]*>', again).group(0)
        assert 'data-place-from="page"' in span, span
        assert "kept no sidebar item, so its place was read from its page alone" in span
        assert "The same question and place" not in span

    def test_c4373_an_exchange_that_kept_its_sidebar_item_says_the_same_place(self, lab,
                                                                              planted):
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q, "nav": "devices"})
        call_id = _call_of(html)
        _plan_answer(lab, {"score": 90, "basis": "both ends read"})
        _r, again = _post(lab, {"again": call_id, "model": OPUS})
        second_id = _call_of(again)
        span = re.search(r'<span data-asked-again="[^"]+"[^>]*>', again).group(0)
        assert "data-place-from" not in span and "The same question and place" in span, span
        rows = [r_ for r_ in _all_rows(lab) if (r_.get("got") or {}).get("call_id") == second_id]
        assert rows and "place" not in rows[0]["again"], rows
        assert rows[0].get("nav") == "devices", "asked again under the first ask's sidebar item"

    def test_the_second_card_is_its_own_and_the_first_is_unchanged(self, lab, planted):
        from modules.nsot import privileged
        ran = privileged.runs("Lab")
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q})
        call_id = _call_of(html)
        before = _card(lab, call_id)
        _plan_answer(lab, {"score": 90, "basis": "both ends read"})
        _r, again = _post(lab, {"again": call_id, "model": OPUS})
        second_id = _call_of(again)
        assert _card(lab, call_id) == before, "the first plan's card is untouched"
        second = _card(lab, second_id)
        assert f'id="plan-card-{second_id}"' in second
        assert f'hx-target="#plan-card-{second_id}"' in second, "its own Approve"
        assert "the same steps as the plan above" in second
        assert "the same steps as the plan above" not in before
        said = re.search(r'data-plan-confidence="90">(.*?)</p>', second, re.S)
        assert said and "(Opus 5.5)" in said.group(1)
        assert re.findall(r'<option value="([^"]+)"', second.split("plan-again", 1)[1]) == [
            HAIKU, SONNET], "never the model that answered"
        assert privileged.runs("Lab") == ran, "asking another model ran nothing"

    @pytest.mark.parametrize("model,said", [
        (HAIKU, f"the model chosen, {HAIKU}, is the one that answered it, {HAIKU}"),
        ("claude-unknown-1", "'claude-unknown-1' is not one of the models"),
        ("", "no model was chosen to ask"),
    ])
    def test_a_model_not_offered_or_the_one_that_answered_is_refused_and_nothing_sent(
            self, lab, planted, model, said):
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q})
        call_id = _call_of(html)
        sent = len(lab["sent"])
        r, again = _post(lab, {"again": call_id, "model": model})
        assert said in again, again[-600:]
        assert 'data-turn-state="working"' not in again
        assert len(lab["sent"]) == sent, "nothing was sent"
        assert len(_all_rows(lab)) == 1, "nothing was kept"

    def test_another_persons_answer_is_refused_never_asked_again(self, lab, planted):
        """The review of 2026-11-29: another person's REAL answer, kept in their own
        conversation, is never found by its id: only the asking person's thread is read."""
        from modules.ai import assistant_threads
        other, call_id = "someone.else@example.com", "ai-00000000000000e1"
        kept = assistant_threads.keep(other, Q, "r2 (device) · Lab", {
            "state": "answered", "answer": "Theirs.", "call_id": call_id, "model": HAIKU,
            "model_words": "Claude Haiku 5.5"}, page=DEVICE_PATH)
        assert kept["ok"] and assistant_threads.answered(other, call_id), "the premise"
        r, again = _post(lab, {"again": call_id, "model": OPUS})
        assert f"no answer of yours in this conversation is the call {call_id}" in again, \
            again[-600:]
        assert lab["sent"] == []

    def test_the_box_keeps_the_model_last_chosen_for_send(self, lab, planted):
        """The coordinator's decision of 2026-11-29: Ask another model…'s model is that
        answer's alone; the box opens on the model the person last chose for Send."""
        from tests.test_ai_assistant_stage2 import panel
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q, "model": SONNET})
        call_id = _call_of(html)
        _plan_answer(lab, {"score": 90, "basis": "both ends read"})
        _post(lab, {"again": call_id, "model": OPUS})
        assert lab["sent"][-1]["body"]["model"] == OPUS, "the premise: asked again on Opus"
        _r, box = panel(lab)
        start = box.index('id="asst-model"')
        select = box[start:box.index("</select>", start)]
        assert f'value="{SONNET}" selected' in select, select
        assert f'value="{OPUS}" selected' not in select

    def test_a_press_that_is_not_a_persons_is_refused(self, lab, planted, monkeypatch):
        from modules import identity
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q})
        call_id = _call_of(html)
        sent = len(lab["sent"])
        real = identity.pressing
        monkeypatch.setattr(identity, "pressing", lambda: dict(real(), person=False))
        r, again = _post(lab, {"again": call_id, "model": OPUS})
        assert "asking another model is a person's press" in again, again[-600:]
        assert len(lab["sent"]) == sent

    def test_c4374_a_question_that_is_not_a_persons_press_is_refused(self, lab, planted,
                                                                      monkeypatch):
        """The ordinary Send checks the press too: a verified service actor's question is
        refused at once, never asked or kept as a person's call."""
        from modules import identity
        real = identity.pressing
        monkeypatch.setattr(identity, "pressing", lambda: dict(real(), person=False))
        _plan_answer(lab, {"score": 71, "basis": BASIS})
        _r, html = _post(lab, {"question": Q})
        assert "a question to the assistant is a person's press" in html, html[-600:]
        assert lab["sent"] == [] and _all_rows(lab) == [], "nothing asked, nothing kept"
        monkeypatch.setattr(identity, "pressing", real)
        _r, html = _post(lab, {"question": Q})
        assert len(lab["sent"]) >= 1, "control: a person's press is asked"


def _all_rows(lab) -> list:
    folder = lab["tmp"] / "assistant_threads"
    out = []
    for f in sorted(folder.glob("*.jsonl")):
        out += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    return out


# ── two plans of the same steps: one runs, the other refuses by its own hash ──────────────────

#: The same change as two answers propose it (the second asked again on another model), in
#: the plan engine's form: s1's Gi0/1 and r2's GigabitEthernet1 described (the host's own).
SAME = [{"operation": "intent-description",
         "params": {"device": "s1", "interface": "Gi0/1", "description": "s1 to r2"}},
        {"operation": "intent-description",
         "params": {"device": "r2", "interface": "GigabitEthernet1", "description": "r2 to s1"}}]


def test_approving_one_plan_moves_the_others_preview_so_it_never_runs_twice(host):
    """The review of 2026-11-29 (board assistant-chat J: "approving one makes the other's
    preview move (its steps already done) ... never runs twice"): the two cards' previews, real
    and unplanted, bind one hash; the first is approved and runs; the second, approved by the
    hash its card showed, is refused because its steps' own previews moved (measured: each now
    says "Nothing to change", the description already set), and nothing more is committed."""
    from tests.test_intent_patch import _git
    first = E.preview("Lab", "change", {"steps": SAME})
    second = E.preview("Lab", "change", {"steps": SAME})
    assert first["ok"] and second["hash"] == first["hash"], "the premise: the same hash"
    rec = E.run("Lab", "change", {"steps": SAME}, first["hash"], actor=PERSON,
                actor_verified="access", person=True, reason="the link is described")
    assert rec["outcome"] == "done", rec.get("why")
    head = _git(host["repo"], "rev-parse", "HEAD").strip()
    moved = E.preview("Lab", "change", {"steps": SAME})
    assert not moved["ok"] and "Nothing to change" in moved["refused"], moved
    got = E.start("Lab", "change", {"steps": SAME}, second["hash"], actor=PERSON,
                  actor_verified="access", person=True, reason="the link is described")
    assert "job" not in got and got.get("refused"), got
    assert "Nothing to change" in got["refused"] and "Nothing ran" in got["refused"], got
    assert _git(host["repo"], "rev-parse", "HEAD").strip() == head, "nothing ran twice"


# ── no routing: the model is the person's choice ─────────────────────────────────────────────

class TestNoRouting:
    QUESTIONS = ("Use Opus for this one: why is r2's OSPF down?",
                 "This is complex, think very hard with the biggest model about r2",
                 "a quick one: what version is r2?", "claude-sonnet-5-5 please")

    @pytest.mark.parametrize("question", QUESTIONS)
    @pytest.mark.parametrize("model", ["", SONNET, OPUS])
    def test_the_job_is_given_the_presss_model_or_none_never_one_from_the_question(
            self, lab, monkeypatch, question, model):
        from modules.ai import assistant_turns
        started = []
        monkeypatch.setattr(assistant_turns, "start",
                            lambda *a, model=None, **k: started.append(model) or "job-x")
        lab["client"].post("/v2/assistant/ask", query_string={"list": "Lab"}, data={
            "question": question, "screen": "", "path": DEVICE_PATH, "model": model})
        assert started == [model or None], (question, model, started)

    def test_with_no_choice_the_pins_model_answers_whatever_the_question_says(self, lab):
        _manual_answer(lab, confidence={"score": 60, "basis": BASIS})
        _post(lab, {"question": "Use Opus 5.5, the largest model: how do I reload a device?"})
        assert lab["sent"] and lab["sent"][-1]["body"]["model"] == profiles.task(
            assistant.FEATURE)["model"] == HAIKU
