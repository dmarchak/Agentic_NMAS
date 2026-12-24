"""C1224 and C1247: the NetBox session and the integrations' shared session retry a request
that reached its server only when sending it twice changes nothing. A POST answered 5xx may
follow a create that landed (NetBox: a second object, tagged and never recorded; Kea: a
command run twice), so it arrives once; a GET answered 5xx is retried, as before.

Measured against a real HTTP server on loopback, counting what arrives: the property is the
arrivals, never the session's settings."""
import http.server
import threading

import pytest


class _Always503(http.server.BaseHTTPRequestHandler):
    arrivals: list = []

    def _answer(self):
        _Always503.arrivals.append(self.command)
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        self.send_response(503)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST = do_PATCH = _answer

    def log_message(self, *_a):
        pass


@pytest.fixture
def server():
    _Always503.arrivals = []
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Always503)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def _send(session, method, url):
    import requests
    try:
        return session.request(method, url, json={"x": 1}, timeout=10).status_code
    except requests.exceptions.RetryError:
        return "retried out"


@pytest.mark.parametrize("method, arrives", [("POST", 1), ("PATCH", 1), ("GET", 4)])
def test_c1224_netbox_retries_only_what_is_safe_to_send_twice(server, monkeypatch, method,
                                                               arrives):
    from modules.netbox_client import _build_session
    monkeypatch.setattr("urllib3.util.retry.Retry.get_backoff_time", lambda self: 0)
    _send(_build_session("not-a-token", False), method, f"{server}/api/dcim/devices/")
    assert _Always503.arrivals == [method] * arrives


@pytest.mark.parametrize("method, arrives", [("POST", 1), ("GET", 3)])
def test_c1247_the_integrations_retry_only_a_get(server, monkeypatch, method, arrives):
    from modules.integrations.base import IntegrationClient

    class Probe(IntegrationClient):
        name, label, url_key = "probe", "Probe", "probe_url"
    monkeypatch.setattr("urllib3.util.retry.Retry.get_backoff_time", lambda self: 0)
    _send(Probe().session(), method, f"{server}/command")
    assert _Always503.arrivals == [method] * arrives
