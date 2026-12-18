"""Every heading a screen draws is a summary of at most 70 characters (C3543; docs/UI_RULES.md,
"A title is a summary of at most 70 characters"; the GUI review's items 5 and 6).

- **The property:** every h1, h2 and h3 in every HTML response the v2 walk reads (every page,
  fragment and provider on test_device_v2's lab, `tests/v2_context.measure`) is at most
  `said.TITLE_MAX` characters, its words as a person reads them (tags out, entities read,
  spaces collapsed). What a long heading held goes on the line under it or beside it: a heal
  row's outcome is its cause, a trace's answer the bold line under its heading, a policy's id
  and switch the line beside it.
- **The floor:** the walk reads headings at all (a walk that drew none would pass here), and a
  planted response with a long heading is found through the walk's own recorder, one whose
  long words sit under its heading is not.

Measured 2026-12-18: 29 headings over 70 on the walk before C3543's four commits, 0 after.
"""

from flask import Flask

from tests import v2_context as V2


def test_the_walk_reads_headings_and_the_scan_finds_a_planted_long_one():
    walked = V2.measure()
    assert walked["bodies"] >= 1500, walked["bodies"]
    # Headings read across the walk: 1,000 or more when this was written; a walk that drew
    # none would read none and pass the property.
    assert walked["headings"] >= 1000, walked["headings"]
    long = "A" + " heading" * 10                                  # 81 characters
    app = Flask(__name__)
    app.add_url_rule("/planted", "planted", lambda: f"<h2 class=\"x\">{long}</h2>")
    app.add_url_rule("/under", "under", lambda: f"<h2>A heading</h2><p>{long}</p>")
    app.add_url_rule("/marked", "marked", lambda: (
        "<h3>Path: <span class=\"mono\">r1</span> to r2 &amp; back</h3>"))
    recorder = V2._Recorder(app)
    with app.test_client() as client:
        for path in ("/planted", "/under", "/marked"):
            recorder._people(client.get(path))
    assert recorder.bodies == 3 and recorder.headings == 3, (recorder.bodies,
                                                            recorder.headings)
    assert [w for hits in recorder.long.values() for w in hits] == [long], recorder.long
    assert all("/planted" in route for (route, _t) in recorder.long), recorder.long


def test_no_screen_draws_a_heading_past_70():
    walked = V2.measure()
    found = sorted(f"{route} [{templates}]: {len(words)} “{words}”"
                   for (route, templates), hits in walked["long"].items()
                   for words in hits)
    assert found == [], (
        f"{len(found)} heading(s) run past {V2.HEADING_MAX} characters. A heading is a "
        "summary: put the rest on the line under or beside it:\n" + "\n".join(found))
