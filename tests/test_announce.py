"""C58: a change the server makes AFTER a response, or on its own schedule,
is ANNOUNCED over the page's socket and dispatched by the same registry as a
response header (modules/invalidation.announce, static/js/nmas_invalidation.js).

Driven end to end: a reader job finishes, the app's own emitter sends the
event, a connected Socket.IO test client receives it, and the SHIPPED client,
executed in duktape, re-fetches the panel subscribed to the key."""

import re

import dukpy
import pytest

from modules import config
from modules import invalidation as I
from modules import reader_job as R
from tests.test_invalidation_map import CLIENT, HARNESS


def _run(body, prelude="", **kwargs):
    client = open(CLIENT, encoding="utf-8").read()
    script = (HARNESS + prelude + "(function () {\n" + client.replace(
        "})(typeof window !== 'undefined' ? window : this);",
        "})(window);") + "\n})();\nvar NMAS = window.NMAS;\n" + body)
    return dukpy.evaljs(script, **kwargs)


# A socket.io stand-in: records the handlers the client registers, so a test
# can fire 'connect', 'disconnect' and the announcement as the server would.
FAKE_IO = """
var handlers = {};
window.io = function () { return {on: function (ev, f) { handlers[ev] = f; }}; };
"""


class TestTheServerSide:
    def test_a_key_outside_the_vocabulary_is_refused(self):
        with pytest.raises(ValueError, match="outside the vocabulary"):
            I.announce(["no_such_key"], "test")
        with pytest.raises(ValueError, match="none given"):
            I.announce([], "test")

    def test_no_emitter_raises_rather_than_pretending_it_was_heard(self, monkeypatch):
        monkeypatch.setattr(I, "_emitter", None)
        with pytest.raises(RuntimeError, match="no emitter"):
            I.announce(["drift"], "test")

    def test_the_message_carries_key_names_and_who_never_data(self, monkeypatch):
        sent = []
        monkeypatch.setattr(I, "_emitter", lambda ev, msg: sent.append((ev, msg)))
        msg = I.announce(["drift", "approvals"], "reader:x", ok=False)
        assert sent == [(I.ANNOUNCE_EVENT, msg)]
        assert set(msg) == {"keys", "by", "ok", "at"}
        assert msg["keys"] == ["drift", "approvals"] and msg["ok"] is False


class TestARefusalThatRecorded:
    """C3040: a refused press that still recorded something (an AI call's row) told nothing
    (C656 skips every 4xx), so the AI chip and History showed it only at their next load. It
    now tells exactly what it recorded and History, never its route's own keys; a refusal
    that recorded nothing still tells nothing."""

    @pytest.fixture
    def app(self, monkeypatch):
        from flask import Flask

        from modules.ai import calls
        app = Flask("c3040")
        monkeypatch.setattr(I, "keys_for", lambda endpoint: ("sdn",))
        sent = []
        monkeypatch.setattr(I, "_emitter", lambda ev, msg: sent.append(msg["keys"]))
        monkeypatch.setattr("modules.records_migrate.store_append", lambda *a, **k: None)

        @app.route("/ask", methods=["POST"])
        def ask():
            calls.record({"id": "c1", "feature": "test"})
            return "refused: the answer did not validate", 409

        @app.route("/plain", methods=["POST"])
        def plain():
            return "refused", 409

        I.install(app)
        return app, sent

    def test_the_chip_and_history_hear_the_call_the_route_s_keys_never(self, app):
        app, sent = app
        r = app.test_client().post("/ask")
        assert r.status_code == 409
        assert r.headers.get("X-NMAS-Invalidates") == "ai_calls,history"
        assert sent == [["history"]], "every open History page is told"

    def test_a_refusal_that_recorded_nothing_tells_nothing(self, app):
        app, sent = app
        r = app.test_client().post("/plain")
        assert r.status_code == 409 and "X-NMAS-Invalidates" not in r.headers and sent == []


class TestThroughTheAppsSocket:
    """The seam: the app hands its socket's emit to the invalidation module,
    and a reader's run reaches a CONNECTED client."""

    @pytest.fixture
    def sock(self, tmp_path, monkeypatch):
        import app as A
        monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
        client = A.socketio.test_client(A.app)
        assert client.is_connected()
        client.get_received()
        yield client
        client.disconnect()
        R.unregister("t-announce")

    def test_a_reader_finishing_reaches_a_connected_page(self, sock):
        r = R.register(R.Reader(
            name="t-announce", what="a test reader", endpoints=("api/test",),
            interval_seconds=60, interval_basis="test", read=lambda: {"n": 1},
            invalidates=("drift",)))
        R.run_once(r, announce=R.announce_via_page)
        got = [m for m in sock.get_received() if m["name"] == I.ANNOUNCE_EVENT]
        assert len(got) == 1
        msg = got[0]["args"][0]
        assert msg["keys"] == ["drift"] and msg["by"] == "reader:t-announce" and msg["ok"] is True

    def test_a_failed_read_is_announced_too(self, sock):
        def boom():
            raise ConnectionError("down")
        r = R.register(R.Reader(
            name="t-announce", what="a test reader", endpoints=("api/test",),
            interval_seconds=60, interval_basis="test", read=boom, invalidates=("drift",)))
        R.run_once(r, announce=R.announce_via_page)
        got = [m["args"][0] for m in sock.get_received() if m["name"] == I.ANNOUNCE_EVENT]
        assert got and got[0]["ok"] is False


class TestTheShippedClient:
    def test_it_listens_for_the_event_the_server_sends(self):
        src = open(CLIENT, encoding="utf-8").read()
        assert re.findall(r"sock\.on\('([a-z_]+)', onAnnounce\)", src) == [I.ANNOUNCE_EVENT]

    def test_an_announcement_re_fetches_the_subscribed_panel_only(self):
        out = _run("""
          var calls = 0;
          NMAS.subscribe('drift', 'badge', function () { calls++; return true; });
          NMAS.subscribe('topology', 'layout', function () { calls += 100; return true; });
          handlers['connect']();
          var names = handlers['nmas_invalidate']({keys: ['drift'], by: 'reader:x', ok: true});
          var last = NMAS.log()[NMAS.log().length - 1];
          [calls, names, last.event, last.by];
        """, prelude=FAKE_IO)
        assert out == [1, ["badge"], "announced", "reader:x"]

    def test_the_page_says_when_announcements_cannot_reach_it(self):
        out = _run("""
          var before = NMAS.liveNoteHtml();
          handlers['connect']();
          var up = NMAS.liveNoteHtml();
          handlers['disconnect']();
          [before, up, NMAS.liveNoteHtml(), NMAS.live().state];
        """, prelude=FAKE_IO)
        before, up, down, state = out
        assert "not connected" in before
        assert up == "", "a connected page draws nothing"
        assert "Live updates stopped at" in down and state == "disconnected"

    def test_the_note_is_drawn_in_the_one_place_every_page_has(self):
        out = _run("""
          var el = panel('nmasLiveNote');
          var loaded = el.innerHTML;
          handlers['connect']();
          var up = el.innerHTML;
          handlers['connect_error']();
          var failed = el.innerHTML;
          handlers['disconnect']();
          [loaded === undefined, up, failed, el.innerHTML];
        """, prelude=FAKE_IO)
        loaded_empty, up, failed, down = out
        assert loaded_empty, "nothing is drawn before the first connect"
        assert up == ""
        assert "could not connect" in failed
        assert "Live updates stopped at" in down

    def test_base_html_has_the_element_and_loads_the_client_before_the_registry(self):
        """v2's base: the top bar's live indicator (`#nmas-live`, kept by nmas_v2.js), and the
        socket client loaded before the registry. Today's base and its `#nmasLiveNote` left
        with today's index at 7.8 (2026-10-17, P7-27)."""
        import os
        base = open(os.path.join(os.path.dirname(CLIENT), "..", "..", "templates", "v2",
                                 "base.html"), encoding="utf-8").read()
        assert 'id="nmas-live"' in base
        # Anchored on the tag's own form: the comment above the tag names the
        # registry file too (a pattern that can appear in English).
        assert (base.index("filename='js/vendor/socket.io-client/socket.io.min.js'")
                < base.index("filename='js/nmas_invalidation.js'"))

    def test_with_no_socket_client_the_registry_still_works(self):
        """The header path must not depend on the socket (the duktape
        harness has no `io`, like a page whose vendored client failed)."""
        out = _run("""
          var calls = 0;
          NMAS.subscribe('drift', 'badge', function () { calls++; return true; });
          NMAS.onAnnounce({keys: ['drift'], by: 'x', ok: true});
          [calls, NMAS.live().state];
        """)
        assert out == [1, "not_connected"]


class TestOtherPagesHearAWrite:
    """C58's last member: a route's keys reached only the page that posted (its answer's
    header), so a second browser's page went on showing the data as it was. Every other open
    page now hears a successful write's keys over the socket, the posting page (named by its
    `X-NMAS-Socket` header) left out; a key a reader the write wakes announces itself is left
    to that reader, and History's to `announce_history`."""

    @pytest.fixture
    def app(self, monkeypatch):
        from flask import Flask

        from modules import reader_wakes
        app = Flask("c58")
        keys = {"now": ("drift", "dhcp")}
        monkeypatch.setattr(I, "keys_for", lambda endpoint: keys["now"])
        monkeypatch.setattr(I, "_changed", lambda *a, **k: None)
        monkeypatch.setattr(reader_wakes, "wake", lambda *a, **k: None)
        monkeypatch.setattr(reader_wakes, "readers_for", lambda k: [])
        sent = []
        monkeypatch.setattr(I, "_emitter",
                            lambda ev, msg, **kw: sent.append((msg["keys"], kw)))

        @app.route("/write", methods=["POST"])
        def write():
            return "ok"

        @app.route("/refuse", methods=["POST"])
        def refuse():
            return "refused", 409

        @app.route("/announces", methods=["POST"])
        def announces():
            I.announce(["dhcp"], "commit")
            return "ok"

        I.install(app)
        return app, sent, keys

    def test_the_posting_page_named_by_its_socket_is_left_out(self, app):
        app, sent, _ = app
        r = app.test_client().post("/write", headers={I.SOCKET_HEADER: "Ab_9-xY"})
        assert r.headers.get(I.HEADER) == "drift,dhcp"
        assert sent == [(["drift", "dhcp"], {"skip_sid": "Ab_9-xY"})]

    def test_a_write_naming_no_socket_tells_every_page(self, app):
        app, sent, _ = app
        app.test_client().post("/write")
        assert sent == [(["drift", "dhcp"], {})]

    def test_a_header_that_is_no_socket_s_id_is_ignored(self, app):
        app, sent, _ = app
        app.test_client().post("/write", headers={I.SOCKET_HEADER: "a b;c"})
        app.test_client().post("/write", headers={I.SOCKET_HEADER: "x" * 65})
        assert sent == [(["drift", "dhcp"], {}), (["drift", "dhcp"], {})]

    def test_a_refusal_tells_no_other_page(self, app):
        app, sent, _ = app
        app.test_client().post("/refuse", headers={I.SOCKET_HEADER: "Ab_9"})
        assert sent == []

    def test_a_key_a_woken_reader_announces_is_left_to_it(self, app, monkeypatch):
        from modules import reader_job, reader_wakes
        app, sent, keys = app
        monkeypatch.setattr(reader_wakes, "readers_for", lambda k: ["t-woken"])
        monkeypatch.setattr(reader_job, "readers", lambda: [
            type("R", (), {"name": "t-woken", "invalidates": ("drift",)})(),
            type("R", (), {"name": "t-asleep", "invalidates": ("dhcp",)})()])
        app.test_client().post("/write")
        keys["now"] = ("drift",)
        app.test_client().post("/write")
        assert sent == [(["dhcp"], {})], "the woken reader's key, and only it, is left"

    def test_history_s_key_is_told_once_per_write(self, app, monkeypatch):
        app, sent, keys = app
        keys["now"] = ("drift", I.HISTORY_KEY)
        app.test_client().post("/write")
        assert sent == [(["drift"], {}), ([I.HISTORY_KEY], {})]

    def test_a_key_the_request_already_told_every_page_is_not_told_again(self, app):
        app, sent, _ = app
        app.test_client().post("/announces", headers={I.SOCKET_HEADER: "Ab_9"})
        assert sent == [(["dhcp"], {}), (["drift"], {"skip_sid": "Ab_9"})]

    def test_through_the_app_s_socket_the_posting_page_hears_nothing_and_another_does(
            self, tmp_path, monkeypatch):
        import app as A
        from modules import reader_wakes
        monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
        monkeypatch.setattr(reader_wakes, "readers_for", lambda k: [])
        poster = A.socketio.test_client(A.app)
        other = A.socketio.test_client(A.app)
        try:
            poster.get_received()
            other.get_received()
            sid = A.socketio.server.manager.sid_from_eio_sid(poster.eio_sid, "/")
            with A.app.test_request_context():
                assert I._tell_other_pages(["dhcp"], "test.write", sid) == ["dhcp"]
            heard = [m["args"][0]["keys"] for m in other.get_received()
                     if m["name"] == I.ANNOUNCE_EVENT]
            own = [m for m in poster.get_received() if m["name"] == I.ANNOUNCE_EVENT]
            assert heard == [["dhcp"]] and own == []
        finally:
            poster.disconnect()
            other.disconnect()


# A socket.io stand-in whose socket has an id, as a connected one does.
FAKE_IO_WITH_ID = """
var handlers = {};
window.io = function () { return {id: 'sock_1', on: function (ev, f) { handlers[ev] = f; }}; };
"""


class TestThePageNamesItsSocketOnItsWrites:
    def test_htmx_writes_name_the_socket_once_connected_and_reads_never(self):
        out = _run("""
          function cfg(verb) { var e = {detail: {verb: verb, headers: {}}};
                               NMAS.onHtmxConfig(e); return e.detail.headers['X-NMAS-Socket']; }
          var before = cfg('post');
          handlers['connect']();
          var post = cfg('post'), get = cfg('get'), del = cfg('delete');
          handlers['disconnect']();
          [before === undefined, post, get === undefined, del, cfg('post') === undefined];
        """, prelude=FAKE_IO_WITH_ID)
        assert out == [True, "sock_1", True, "sock_1", True]

    def test_fetch_writes_to_this_server_name_it_and_nothing_else_does(self):
        out = _run("""
          handlers['connect']();
          function h(input, init) { var o = NMAS.withSocket(input, init);
                                    return o && o.headers ? o.headers['X-NMAS-Socket'] || '' : ''; }
          var plain = h('/v2/x', {method: 'POST'});
          var kept = NMAS.withSocket('/v2/x', {method: 'POST', body: 'b',
                                               headers: {'Content-Type': 'application/json'}});
          var pairs = NMAS.withSocket('/v2/x', {method: 'PUT', headers: [['A', '1']]});
          var init = {method: 'POST', headers: {'A': '1'}};
          NMAS.withSocket('/v2/x', init);
          [plain, kept.body, kept.headers['Content-Type'], kept.headers['X-NMAS-Socket'],
           pairs.headers['A'], pairs.headers['X-NMAS-Socket'],
           init.headers['X-NMAS-Socket'] === undefined,
           h('/v2/x', {}), h('/v2/x', {method: 'GET'}), h('//elsewhere/x', {method: 'POST'}),
           h('https://elsewhere/x', {method: 'POST'})];
        """, prelude=FAKE_IO_WITH_ID)
        assert out == ["sock_1", "b", "application/json", "sock_1", "1", "sock_1", True,
                       "", "", "", ""]

    def test_with_no_socket_a_write_is_sent_as_it_was(self):
        out = _run("""
          var init = {method: 'POST'};
          [NMAS.withSocket('/v2/x', init) === init];
        """)
        assert out == [True]
