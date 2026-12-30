"""The live connection's transport (C189).

Under Flask-SocketIO's threading mode the server can serve a WebSocket only with
simple-websocket installed, and no lock installs it. engine.io, building each polling
handshake's list of upgrades, found no WebSocket server and logged "The WebSocket
transport is not available" as an ERROR (once a process, then at INFO), for behaviour
that was expected: the channel stays on long-polling. The handshake now offers no
upgrade, so the list is never built and nothing is logged.

Both tests go through a served app (tests/browser.Served), as the session guard's own
handshake test does: engine.io starts its client monitor on the thread that opens the
first session, and a served request's thread is a daemon, so nothing outlives the run.
"""

import json
import logging
import urllib.request


def _handshake(srv):
    body = urllib.request.urlopen(srv.url("/socket.io/?EIO=4&transport=polling"),
                                  timeout=5).read().decode()
    return json.loads(body[body.index("{"):])


def test_c189_the_handshake_offers_no_upgrade_and_a_session_opens_on_polling():
    """A session opens over long-polling, and its open packet offers no upgrade."""
    import app as A
    from tests import browser

    with browser.Served(A.app) as srv:
        open_packet = _handshake(srv)
        assert open_packet["sid"] in A.socketio.server.eio.sockets
    assert open_packet["upgrades"] == [], open_packet


def test_c189_a_handshake_logs_nothing_about_the_websocket_transport(caplog, monkeypatch):
    """engine.io logs the missing transport at ERROR only the first time in a process; the
    record of what it already logged is emptied first, so an earlier test's handshake in
    this worker cannot hide it."""
    import app as A
    from tests import browser

    monkeypatch.setattr(A.socketio.server.eio, "log_message_keys", set())
    with caplog.at_level(logging.DEBUG, logger="engineio.server"), \
            browser.Served(A.app) as srv:
        _handshake(srv)
    said = [rec.getMessage() for rec in caplog.records
            if "WebSocket transport is not available" in rec.getMessage()]
    assert said == [], said
