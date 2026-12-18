"""No screen names an AI model by its id (C4562; C2914's shots; MERCURY_CHARTER, "Human-facing
means human-readable").

- **The property:** the text a person reads in every HTML response the v2 walk reads (every
  page, fragment and provider on test_device_v2's lab, `tests/v2_context.measure`) holds no AI
  model id, a key of `modules.ai.profiles.MODELS` ("claude-haiku-5-5"); a model is said by the
  name people use, its profile's words ("Claude Haiku 5.5", the `model_words` filter of
  routes/v2.py, and `profiles.words_of` in the words Python builds), the id on hover. The text
  read is the UTC scan's (`v2_context._unquoted`): a hover, a script or a comment is not read,
  nor an element quoting a source's own text (`data-verbatim`, a drafted case's JSON).
- **The floor:** the walk reaches screens that name a model at all, so a walk that stopped
  drawing any AI answer or estimate would fail here before its silence was believed; and a
  planted response drawing an id is found through the walk's own recorder, one with the id on
  hover only is not.

Measured 2026-12-18 before the fix: the Analyse region's four places (C2914) and ten other
templates' (C4562's survey, by grep).
"""

from flask import Flask

from tests import v2_context as V2


def test_the_walk_names_models_and_the_scan_finds_a_planted_id():
    walked = V2.measure()
    assert walked["bodies"] >= 1500, walked["bodies"]
    # Responses that name a model by its words: a walk that drew no AI estimate, answer or
    # setting would fall to none.
    assert walked["named"] >= 5, walked["named"]
    app = Flask(__name__)
    app.add_url_rule("/planted", "planted", lambda: "<p>answered by claude-haiku-5-5</p>")
    app.add_url_rule("/hover", "hover", lambda: (
        '<p><span title="claude-haiku-5-5">Claude Haiku 5.5</span></p>'))
    # A source's own text quoted as written (a drafted case's JSON) keeps its id.
    app.add_url_rule("/quoted", "quoted", lambda: (
        '<pre data-verbatim="the drafted case">{"model": "claude-haiku-5-5"}</pre>'))
    recorder = V2._Recorder(app)
    with app.test_client() as client:
        for path in ("/planted", "/hover", "/quoted"):
            recorder._people(client.get(path))
    assert recorder.bodies == 3 and recorder.named == 1, (recorder.bodies, recorder.named)
    assert len(recorder.models) == 1, recorder.models
    assert all("/planted" in route for (route, _t) in recorder.models), recorder.models


def test_no_screen_names_a_model_by_its_id():
    walked = V2.measure()
    found = sorted(f"{route} [{templates}]: “{words}”"
                   for (route, templates), hits in walked["models"].items()
                   for words in hits)
    assert found == [], (
        f"{len(found)} place(s) show a person an AI model's id. Say it by name through "
        "`model_words`, the id on hover:\n" + "\n".join(found))
