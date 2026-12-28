"""C88 (c): a Content-Security-Policy on every HTML page, the belt to
escaping's braces (the operator, 2026-09-27). It bounds where injected script
can send data and what it can load; it cannot stop inline script running
while the pages carry ~300 inline handlers, and `modules/csp.py` says so.

The two ways a CSP goes wrong here are breaking a page (a script the page
loads that the policy refuses) and quietly admitting too much (a whole CDN
host rather than the one file). Both are checked, both ways.
"""

import os
import re

from modules import csp
from tests import source_index

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _external_loads(root=ROOT):
    """(kind, url) for every external script src and stylesheet href in the
    templates."""
    out = []
    for path in source_index.tracked("templates", suffix=".html", root=root):
        text = open(path, encoding="utf-8").read()
        out += [("script", u) for u in re.findall(
            r"<script[^>]*\bsrc=[\"'](https?://[^\"']+)", text)]
        out += [("style", u) for u in re.findall(
            r"<link[^>]*\bhref=[\"'](https?://[^\"']+)", text)]
    return out


class TestThePolicy:
    def test_it_bounds_where_data_can_go_and_what_can_load(self):
        for directive in ("connect-src 'self'", "object-src 'none'", "base-uri 'self'",
                          "form-action 'self'", "frame-ancestors 'none'", "default-src 'self'"):
            assert directive in csp.POLICY, directive

    def test_it_says_what_it_cannot_do(self):
        """'unsafe-inline' is there, and the module states why, so nobody
        reads the header as having closed C88."""
        assert "'unsafe-inline'" in csp.POLICY
        doc = csp.__doc__
        assert "cannot" in doc.lower() and "RUNNING" in doc and "not the braces" in doc



class TestNothingLoadsFromOffTheHost:
    """C123 (closed 2026-09-28): four libraries loaded from public CDNs, two
    UNPINNED, which made the plan's constraint 8 (vendored, so the tool works
    air-gapped) false and put four external origins' script in a page that
    manages network devices. They are vendored from registry-verified
    tarballs; nothing a template loads may come from off the host."""

    def test_no_template_loads_anything_external(self):
        assert _external_loads() == []
        assert csp.CDN_SCRIPTS == () and csp.CDN_STYLES == ()
        assert "http" not in csp.POLICY

    def test_the_scan_sees_one(self, tmp_path):
        (tmp_path / "templates").mkdir()
        (tmp_path / "templates" / "x.html").write_text(
            '<script src="https://cdn.example.invalid/lib.js"></script>'
            '<link rel="stylesheet" href="https://cdn.example.invalid/a.css">')
        assert [k for k, _u in _external_loads(source_index.track_all(tmp_path))] == \
            ["script", "style"]

    def test_every_vendored_file_is_what_the_manifest_says(self):
        import hashlib
        import json

        vendor = os.path.join(ROOT, "static", "js", "vendor")
        manifest = json.load(open(os.path.join(vendor, "MANIFEST.json")))
        assert len(manifest) >= 8, manifest.keys()
        for rel, entry in manifest.items():
            data = open(os.path.join(vendor, rel), "rb").read()
            assert hashlib.sha256(data).hexdigest() == entry["sha256"], rel
            assert entry["integrity"].startswith("sha512-") and entry["version"], rel

    def test_every_vendored_library_is_loaded_by_a_page(self):
        import json

        manifest = json.load(open(os.path.join(ROOT, "static", "js", "vendor", "MANIFEST.json")))
        # The pages as served (tests/interface_pages.py: v2's, and today's while they exist),
        # since P7-19 (2026-10-15); until then the source of today's base, index and device
        # page and v2's base, named, so removing today's pages would have failed the read.
        # A library only today's pages load must leave with them (Bootstrap, CodeMirror).
        from tests import interface_pages

        pages = interface_pages.corpus()
        code = [rel for rel in manifest if rel.endswith((".js", ".css"))]
        assert code and not [rel for rel in code if f"js/vendor/{rel}" not in pages], code


class TestTheHeader:
    def test_the_page_carries_it_and_json_does_not(self):
        """Read on Needs attention since P7-19 (2026-10-15), which carries v2's strict
        policy; today's index, read until then, carried `POLICY`, the default `install` sets
        on an HTML response with none of its own (the throwaway app below drives that)."""
        import app as A

        from tests.test_invalidation_map import _wrote
        c = A.app.test_client()
        kept = _wrote()
        page = c.get("/v2/")
        assert _wrote() == kept, "drawing Needs attention wrote the store or started a job"
        assert page.status_code == 200 and page.mimetype == "text/html"
        assert page.headers.get("Content-Security-Policy") == csp.STRICT_POLICY
        js = c.get("/identity/status")
        assert "Content-Security-Policy" not in js.headers

    def test_a_response_with_its_own_policy_keeps_it(self):
        """The topology SVG sets a stricter one (`default-src 'none'`). On a
        throwaway app: the real one cannot take a route after its first
        request."""
        from flask import Flask, Response

        app = Flask("csp_probe")
        csp.install(app)

        @app.route("/own")
        def own():
            r = Response("<p>x</p>", mimetype="text/html")
            r.headers["Content-Security-Policy"] = "default-src 'none'"
            return r

        @app.route("/plain")
        def plain():
            return Response("<p>x</p>", mimetype="text/html")
        c = app.test_client()
        assert c.get("/own").headers["Content-Security-Policy"] == "default-src 'none'"
        assert c.get("/plain").headers["Content-Security-Policy"] == csp.POLICY
