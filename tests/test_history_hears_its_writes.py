"""C2406: History's timeline reads again when a record lands in any of its sources, and never on
a reader's timer.

Lab 10's H9 build found the timeline listening for few of the keys its sources' writers
announce. The survey of 2026-12-08 found 21 of its 46 sources unheard. It also found that the
readers sending those keys announce every 30 to 300 s, so listening to the keys themselves
would redraw an open History page about every 15 s. Held here:
- every source declares the keys its writers announce (`history_sources.ANNOUNCED`), or that
  they announce nothing yet (`SILENT`); each key is one something sends;
- a write announced under one of them (a job's) carries `history` as well, and a reader's run
  never does;
- a route's write that meets them tells every open page, not only the one that posted;
- the timeline listens for `history` alone, debounced once across a burst, and for the
  history-newest reader's own rows (C3166: History as it opens draws what that reader holds),
  which it announces only when they move.
"""
import re
from pathlib import Path

import pytest
from flask import Flask

from modules import history_sources as HS
from modules import invalidation as I

TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "v2" / "_history_timeline.html"


@pytest.fixture
def sent(monkeypatch):
    out = []
    monkeypatch.setattr(I, "_emitter", lambda event, msg: out.append(msg))
    return out


class TestEverySourceDeclaresItsKeys:
    def test_every_source_is_announced_or_named_silent_never_both(self):
        assert set(HS.ANNOUNCED) | set(HS.SILENT) == set(HS.SOURCES)
        assert not set(HS.ANNOUNCED) & set(HS.SILENT)
        assert len(HS.SOURCES) >= 46, "a floor: the survey's 46 sources"

    def test_each_key_is_one_something_sends(self):
        in_use = I.keys_in_use()
        for source, keys in HS.ANNOUNCED.items():
            assert keys, source
            for k in keys:
                assert k in I.VOCABULARY and k in in_use, (source, k)
                assert k != I.HISTORY_KEY, source


#: The keys History's timeline listened for before C2406, each a write it redrew on.
HEARD_BEFORE = ("goldens", "heal_decisions", "deploy_job", "restarts", "fault_drills",
                "acknowledgements", "rotation", "device_state", "inventory", "reveals", "netbox",
                "ai_calls", "notifications")


class TestAWriteCarriesHistory:
    @pytest.mark.parametrize("key", HEARD_BEFORE)
    def test_every_write_it_heard_before_still_redraws_it(self, key):
        assert "history" in I.with_history([key], "a write"), key

    @pytest.mark.parametrize("keys, by, want", [
        (["deploy_job", "device_state"], "deploy-job", True),       # a job's write
        (["sdn"], "sdn-analyst", True),                              # a collection kept
        (["sdn"], "reader:sdn-controllers", False),                  # a reader's run
        (["alerts"], "reader:grafana-alerts", False),
        (["device_progress"], "run-progress", False),                # no History source's key
        (["history"], "restarts-record", True),
    ])
    def test_with_history(self, keys, by, want):
        got = I.with_history(keys, by)
        assert ("history" in got) is want, got
        assert got.count("history") <= 1 and got[:len(keys)] == keys

    def test_the_announcement_carries_it_to_every_page(self, sent):
        I.announce(["goldens", "remote"], by="save")
        I.announce(["remote"], by="reader:remote-publication")
        assert [m["keys"] for m in sent] == [["goldens", "remote", "history"], ["remote"]]


def _app(monkeypatch, declared):
    monkeypatch.setattr(I, "DECLARED", dict(I.DECLARED, **declared))
    app = Flask(__name__)
    I.install(app)

    @app.post("/landed", endpoint="probe_landed")
    def landed():
        return {"ok": True}

    @app.post("/refused", endpoint="probe_refused")
    def refused():
        return {"ok": False, "error": "refused"}, 409

    @app.post("/other", endpoint="probe_other")
    def other():
        return {"ok": True}
    return app


class TestARouteWriteIsToldToEveryPage:
    def test_a_write_meeting_history_s_keys_is_announced_once(self, monkeypatch, sent):
        app = _app(monkeypatch, {"probe_landed": ("saved_views",),
                                 "probe_refused": ("saved_views",),
                                 "probe_other": ("device_progress",)})
        c = app.test_client()
        r = c.post("/landed")
        assert r.headers[I.HEADER] == "saved_views", "the posting page's header is unchanged"
        # C58: every other page also hears the write's own keys; History is told once.
        assert [(m["keys"], m["by"]) for m in sent] == [
            (["saved_views"], "probe_landed"), (["history"], "probe_landed")]
        sent.clear()
        c.post("/refused")
        c.post("/other")
        assert [(m["keys"], m["by"]) for m in sent] == [
            (["device_progress"], "probe_other")], \
            "a refusal, or a write no History source holds, told History"


class TestTheTimelineListensForHistoryAlone:
    def test_its_trigger_is_history_debounced(self):
        text = TEMPLATE.read_text(encoding="utf-8")
        triggers = re.findall(r'<section class="card hist-timeline"[^>]*?hx-trigger="([^"]*)"',
                              text, re.S)
        assert triggers == ["nmas:history from:body delay:2s, nmas:history_newest from:body, "
                            "nmas:history_index from:body"]
        # C3166: the second is the rows the card draws, sent by their one reader only when they
        # move (`history_newest._moved`), never another reader's timer.
        from modules import reader_job
        from modules.readers import history_newest
        senders = [r for r in reader_job.readers() if "history_newest" in r.invalidates]
        assert [r.name for r in senders] == [history_newest.NAME]
        assert senders[0].announce_if is history_newest._moved
        # And the third: History's index, only when a read moved the rows any other view
        # draws (tests/test_history_index.py), declared as its announcer.
        from modules import invalidation
        assert invalidation.ANNOUNCERS["history-index"] == ("history_index",)
