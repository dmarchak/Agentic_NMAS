"""Reveal one golden version on v2 (decided 2026-10-05: revealing stays in the GUI, a person,
recorded; built 2026-10-10), on test_capture's lab (r2's REAL configuration committed as its
golden, `golden/r2/...` tagged).

- a golden row on the device's History offers Reveal r2's version…, posting the row's commit;
- a person sees the version unmasked, and the reveal is recorded BEFORE the text is drawn;
- a request that is no person draws nothing, and records nothing;
- a commit that is no hex, or one with no golden for the device, is refused naming it.
"""

import re
import subprocess

import pytest

from tests.test_device_capture_v2 import lab  # noqa: F401 (the fixture)


def _head(repo):
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


def test_a_person_sees_the_version_and_it_is_recorded_first(lab, monkeypatch):  # noqa: F811
    from modules import reveal_audit
    from modules.redact import redact_text

    seen = []
    real = reveal_audit.record
    monkeypatch.setattr(reveal_audit, "record", lambda **k: seen.append(k) or real(**k))
    sha = _head(lab["repo"])
    r = lab["client"].post("/v2/device/r2/golden/reveal", data={"ref": sha, "reason": "check the SNMP community before the change"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200, html[:300]
    assert seen and seen[0]["what"] == "golden_config" and seen[0]["target"] == "r2"
    assert seen[0]["detail"] == sha
    # Board E2a: who it was revealed to, by display name (the part before the "@").
    assert "unmasked: revealed to test-person and recorded" in html
    masked = redact_text(lab["captured"])
    assert masked != lab["captured"], "the fixture holds no secret, so this proves nothing"
    secret_line = next(l for l, m in zip(lab["captured"].splitlines(), masked.splitlines())
                       if l != m)
    import html as H
    assert secret_line.strip() in H.unescape(html), "the reveal drew the masked text"


@pytest.mark.real_identity
def test_no_person_draws_nothing_and_records_nothing(lab, monkeypatch):  # noqa: F811
    from modules import reveal_audit
    monkeypatch.setattr(reveal_audit, "record", lambda **k: pytest.fail("recorded"))
    r = lab["client"].post("/v2/device/r2/golden/reveal", data={"ref": _head(lab["repo"]), "reason": "check the SNMP community before the change"})
    assert r.status_code in (401, 403)
    assert "<pre" not in r.get_data(as_text=True)


@pytest.mark.parametrize("ref,code,words", [("not-a-sha", 400, "is not a commit"),
                                            ("0" * 40, 404, "has no saved config at")])
def test_a_bad_commit_is_refused_naming_it(lab, ref, code, words, monkeypatch):  # noqa: F811
    from modules import reveal_audit
    # C2363: refused, and no reveal recorded, as a request from no person records none.
    monkeypatch.setattr(reveal_audit, "record", lambda **k: pytest.fail("a refusal recorded"))
    r = lab["client"].post("/v2/device/r2/golden/reveal", data={"ref": ref, "reason": "check the SNMP community before the change"})
    assert r.status_code == code and words in r.get_data(as_text=True)


def test_a_golden_row_offers_the_reveal(lab):  # noqa: F811
    from tests.test_committed_before_p1 import _left
    kept = _left(lab)
    html = lab["client"].get("/v2/device/r2/history").get_data(as_text=True)
    assert _left(lab) == kept, "drawing History committed, wrote the tree or started"
    # C900: the row's Reveal… opens a form asking why, carrying the version's commit.
    m = re.search(r'hx-post="/v2/device/r2/golden/reveal[^"]*"[^>]*>'
                  r'<input type="hidden" name="ref" value="([0-9a-f]{40})">'
                  r'<label[^>]*><span>Why do you need to see it\?[^<]*</span>'
                  r'<input [^>]*name="reason" required minlength="8"', html)
    assert m, "no golden row offers Reveal with a reason"
    assert "Reveal r2&#39;s version…" in html or "Reveal r2's version…" in html


def test_c900_a_reveal_without_a_reason_shows_nothing_and_records_nothing(lab, monkeypatch):  # noqa: F811
    from modules import reveal_audit
    monkeypatch.setattr(reveal_audit, "record", lambda **k: pytest.fail("recorded"))
    for why in ("", "too short"):
        r = lab["client"].post("/v2/device/r2/golden/reveal",
                               data={"ref": _head(lab["repo"]), "reason": why})
        html = r.get_data(as_text=True)
        assert r.status_code == 400 and "<pre" not in html
        assert "a reveal needs a reason" in html, html[:300]


def test_c900_the_reason_is_recorded_masked_with_the_reveal(lab, monkeypatch):  # noqa: F811
    from modules import reveal_audit
    seen = []
    real = reveal_audit.record
    monkeypatch.setattr(reveal_audit, "record", lambda **k: seen.append(k) or real(**k))
    why = "compare snmp-server community s3cr3tvalue RO before the change"
    r = lab["client"].post("/v2/device/r2/golden/reveal",
                           data={"ref": _head(lab["repo"]), "reason": why})
    assert r.status_code == 200
    from modules.redact import redact_text
    assert seen[0]["extra"]["reason"] == redact_text(why) != why, seen[0]["extra"]
