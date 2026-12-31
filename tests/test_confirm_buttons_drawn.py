"""C1225: every v2 confirm control is drawn from its REAL preview, and is not pressable when that
preview is blocked (C1148's shape, held for the whole population at once).

C1148: v2's Add device… review never drew its Create button (the template read a key its
producer did not set), and no test saw it, because the test asserted the form's action, not the
button. The survey that found C1225 (Lab 7, cat4_buttons) found ten more confirms whose label no
test saw drawn from a real preview, and 26 with no test that the button is absent when the
preview is blocked. Rather than ten more tests one by one, this constrains the class:

THE POPULATION, by property, parsed from templates/v2/*.html (`population`): a `<button>` that
- carries `gate('confirm')` or `gate('approve')` (`preview_confirm.control_gate`); or
- carries `gate('configure')` inside a `<form>` that carries a preview's binding (a hidden
  `fingerprint` or `seen`); or
- posts from Alpine (`x-on:click`) inside an `x-data` element carrying a preview-bound body
  (`data-hash` or `data-body`).
Its floor is 51 sites (52 controls: `_netbox_job.html` draws Import and Remove at one site), and a
planted template it must find.

EACH SITE has a case in a class below (or is on EXCUSED, which only shrinks): the card is drawn
from its REAL producer through the REAL route with the test client, on the fixtures the per-card
tests use (imported into the class, so each class has its own `lab`), and the button's label is
asserted drawn on a button a person can press (not `disabled`); then the same card is drawn from a
BLOCKED preview, and the label is asserted not pressable. Each case says which block it draws:
`data` (the preview itself refuses: a reason not given, nothing to send, a gate failing) or
`viewer` (a verified service, not a person: `may` refuses, as `route_gates` would at confirm).
"""

import html as html_mod
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V2 = os.path.join(ROOT, "templates", "v2")

# ── the population ──────────────────────────────────────────────────────────

_TAG = r"(?:[^>{]|\{\{.*?\}\}|\{%.*?%\})*>"
_BUTTON = re.compile(r"<button\b" + _TAG, re.S)


def _open_at(text, pos, open_re, close):
    """The start of the innermost element matching *open_re* still open at *pos*."""
    stack = []
    for m in re.finditer(open_re + "|" + re.escape(close), text[:pos]):
        if m.group(0) == close:
            if stack:
                stack.pop()
        else:
            stack.append(m.start())
    return stack[-1] if stack else None


def _label_source(inner):
    """A button's label as its template writes it: the op-idle span's content up to its first
    `</span>`, else the button's text."""
    idle = re.search(r'<span class="op-idle">(.*?)</span>', inner, re.S)
    return re.sub(r"\s+", " ", (idle.group(1) if idle else re.sub(r"<[^>]+>", "", inner))).strip()


def controls(name, text):
    """``[(template, label source, kind)]``: the confirm controls of one template's *text*."""
    out = []
    for m in _BUTTON.finditer(text):
        tag = m.group(0)
        inner = text[m.end():text.index("</button>", m.end())]
        kind = None
        if "gate('confirm')" in tag or "gate('approve')" in tag:
            kind = "confirm"
        elif "gate('configure')" in tag:
            f = _open_at(text, m.start(), r"<form\b", "</form>")
            if f is not None and re.search(r'name="(fingerprint|seen)"',
                                           text[f:text.index("</form>", m.end())]):
                kind = "configure, bound to its preview"
        elif "x-on:click" in tag:
            owner = None
            for x in re.finditer(r"<\w+\b[^>]*?x-data=", text[:m.start()]):
                owner = x
            if owner is not None:
                start = re.match(r"<\w+\b" + _TAG, text[owner.start():], re.S).group(0)
                if "data-hash=" in start or "data-body=" in start:
                    kind = "Alpine, posting a preview-bound body"
        if kind:
            out.append((name, _label_source(inner), kind))
    return out


def population():
    out = []
    for name in sorted(os.listdir(V2)):
        if name.endswith(".html"):
            with open(os.path.join(V2, name), encoding="utf-8") as fh:
                out.extend(controls(name, fh.read()))
    return out


#: Sites (51) a floor below which the scan has lost its population, not shrunk it.
FLOOR = 51


# ── reading a drawn button ──────────────────────────────────────────────────

def _buttons(html):
    """``[(start tag, label text)]`` for every button in *html*, the busy words left out."""
    out = []
    for m in re.finditer(r"<button\b[^>]*>", html):
        end = html.find("</button>", m.end())
        inner = html[m.end():end]
        inner = re.sub(r'<span class="op-busy">.*?</span>', "", inner, flags=re.S)
        text = re.sub(r"\s+", " ", html_mod.unescape(re.sub(r"<[^>]+>", "", inner))).strip()
        out.append((m.group(0), text))
    return out


def pressable(html, label):
    """A button whose label is *label* (a regex, matched whole) that a person can press."""
    return any(re.fullmatch(label, text) and not re.search(r"\sdisabled[\s>=]", tag)
               for tag, text in _buttons(html))


def drawn(html, label):
    """A button whose label is *label*, pressable or not (an Alpine control is drawn disabled
    until its own fields enable it)."""
    return any(re.fullmatch(label, text) for _tag, text in _buttons(html))


def family(source):
    """Every label a control's template can draw, as a regex: its literal words kept, each
    `{{ … }}` any text (so a blocked card's "Save 0 devices" is the same control as "Save 1
    device"). None where the source chooses between labels (`{% … %}`) or keeps too few
    literal words to name the control alone; the case's own label is checked there."""
    if "{%" in source:
        return None
    text = re.sub(r"<[^>]+>", "", source)
    parts = re.split(r"(\{\{.*?\}\})", text)
    literal = "".join(p for p in parts if not p.startswith("{{"))
    if len(re.sub(r"\W", "", literal)) < 4:
        return None
    return "".join(".*?" if p.startswith("{{") else re.escape(p) for p in parts)


SERVICE = dict(actor="service:abc.access", kind="service", service_id="abc.access",
               verified=True, outcome="ok", peer="198.51.100.7", peer_trusted=True,
               header_present=True, verification="access")


def as_service(monkeypatch):
    """The viewer is a verified service, not a person: every `may` of a confirm refuses."""
    from modules import identity
    svc = identity.Identity(**SERVICE)
    monkeypatch.setattr(identity, "identify", lambda _r: svc)


def _text(r):
    return r.get_data(as_text=True)


def hosted(fixture, scope="function"):
    """*fixture* (a per-card test module's own) as a fixture of the class it is assigned in, so
    each class below has its own `lab` and the rest of that module's fixture graph, resolved in
    the class first. The fixture's own function is run (`__wrapped__`, set by functools as pytest
    wraps it), with the arguments it names; *scope* is the one its module gives it."""
    import inspect

    func = fixture.__wrapped__
    params = list(inspect.signature(func).parameters.values())
    if inspect.isgeneratorfunction(func):
        def method(self, **kw):
            yield from func(**kw)
    else:
        def method(self, **kw):
            return func(**kw)
    method.__signature__ = inspect.Signature(
        [inspect.Parameter("self", inspect.Parameter.POSITIONAL_OR_KEYWORD)] + params)
    method.__name__ = func.__name__
    return pytest.fixture(method, scope=scope)


# ── the scan ────────────────────────────────────────────────────────────────

class _Cards:
    """A class of cases. ``CASES``: ``{case: (template, label source, label regex, block)}``;
    ``drawn_<case>(request)`` returns the card drawn from the real preview, and
    ``blocked_<case>(request, monkeypatch)`` the card drawn from a blocked one (each asserts
    its own floor: the card it meant to draw is there)."""

    CASES: dict = {}
    #: ``drawn`` for an Alpine control drawn disabled until its own fields enable it.
    MATCH: dict = {}

    def test_its_confirm_is_drawn_from_its_real_preview(self, case, request):
        _tpl, _src, label, _block = self.CASES[case]
        html = getattr(self, f"drawn_{case}")(request)
        check = drawn if self.MATCH.get(case) == "drawn" else pressable
        assert check(html, label), (
            f"{case}: no button labelled {label!r} that a person can press; the buttons drawn: "
            f"{[t for _g, t in _buttons(html)]}")

    def test_no_confirm_when_its_preview_is_blocked(self, case, request, monkeypatch):
        _tpl, src, label, _block = self.CASES[case]
        html = getattr(self, f"blocked_{case}")(request, monkeypatch)
        check = drawn if self.MATCH.get(case) == "drawn" else pressable
        for want in filter(None, (label, family(src))):
            assert not check(html, want), f"{case}: a blocked preview still offers {want!r}"


def pytest_generate_tests(metafunc):
    if "case" in metafunc.fixturenames and metafunc.cls is not None:
        metafunc.parametrize("case", sorted(metafunc.cls.CASES))


# ── device cards on test_profile_apply's lab (r2's real capture and intent) ─

class TestProfileLabCards(_Cards):
    from tests import test_profile_apply as _pa, test_device_deploy_v2 as _dd
    from tests import test_device_restore_v2 as _dr, test_profile_apply_v2 as _pav
    from tests import test_coverage_deploy as _cd, test_coverage_grid as _cg
    from tests import test_coverage_reporting as _cr
    lab, deploy, history = hosted(_pa.lab), hosted(_dd.deploy), hosted(_dr.history)
    idle, ready = hosted(_pav.idle), hosted(_pav.ready)
    r6_probe_unsent, r2_snmp_down = hosted(_cd.r6_probe_unsent), hosted(_cg.r2_snmp_down)
    read = hosted(_cr.read)
    from tests import test_template_bring as _tbr, test_monitoring_profile_v2 as _mp
    from tests import test_profile_new_devices as _pn
    stale, prof, pending = hosted(_tbr.stale), hosted(_mp.prof), hosted(_pn.pending)

    @pytest.fixture
    def routed(self, pending, monkeypatch):
        """tests/test_profile_new_devices.py's `TestTheRoutes.routed`: r7 answers, its capture
        is the pending lab's own."""
        from tests.test_profile_new_devices import IP7
        monkeypatch.setattr("modules.nsot.onboard.verify_device", lambda *a, **k: {
            "answered": True, "state": "answered", "mgmt_ip": IP7})
        monkeypatch.setattr("modules.nsot.onboard.capture_config", lambda *a, **k: {
            "ok": True, "config": pending["before"], "error": ""})
        return pending

    CASES = {
        "deploy": ("_deploy.html", "Deploy {{ c.sent | length }} line{{ '' if c.sent | length == 1 else 's' }} to {{ c.host }}",
                   r"Deploy \d+ lines? to r2", "data: the dangerous line's reason not given"),
        "restore": ("_restore.html", "Re-apply {{ c.sent | length }} line{{ '' if c.sent | length == 1 else 's' }} to {{ c.host }}",
                    r"Re-apply \d+ lines? to r2",
                    "data: the dangerous line's reason not given"),
        "profile_apply": ("_apply_preview.html",
                          "{{ 'Deploy to' if scope == 'intent' else 'Apply to' }} "
                          "{{ ready | length }} device{{ '' if ready | length == 1 else 's' }}"
                          " in this order",
                          r"Apply to 2 devices in this order",
                          "data: no device has anything to send"),
        "coverage_deploy": ("_coverage_deploy_preview.html",
                            "Deploy to {{ ready | length }} device{{ 's' if ready | length != 1 "
                            "}}, in this order",
                            r"Deploy to 1 device, in this order", "viewer"),
        "bring": ("_template_op.html", "Commit the shipped {{ b.path }}",
                  r"Commit the shipped _common\.j2", "viewer"),
        "profile": ("_profile_op.html", "Commit the profile ({{ q.changes | length }} section"
                    "{{ '' if q.changes | length == 1 else 's' }} {{ 'changed' if q.changes | "
                    "selectattr('state', 'equalto', 'changed') | list else 'added' }})",
                    r"Commit the profile \(\d+ sections? (changed|added)\)",
                    "data: the connectors propose nothing new"),
        "verify": ("_onboard_pending.html", "Verify {{ name }}", r"Verify r7",
                   "data: r7 does not answer"),
    }

    def _verify(self, request):
        lab = request.getfixturevalue("routed")
        return _text(lab["client"].post("/v2/onboard/r7/verify/preview",
                                        data={"list_name": "Lab"}))

    def drawn_verify(self, request):
        return self._verify(request)

    def blocked_verify(self, request, monkeypatch):
        request.getfixturevalue("routed")
        monkeypatch.setattr("modules.nsot.onboard.verify_device", lambda *a, **k: {
            "answered": False, "state": "did_not_answer", "mgmt_ip": "",
            "error": "timed out", "causes": []})
        html = self._verify(request)
        assert "Not verified" in html, "floor: the refusal is drawn"
        return html

    def _bring(self, request):
        lab = request.getfixturevalue("stale")
        return _text(lab["client"].get("/v2/templates/bring?list=Lab&path=_common.j2"))

    def drawn_bring(self, request):
        return self._bring(request)

    def blocked_bring(self, request, monkeypatch):
        request.getfixturevalue("stale")
        as_service(monkeypatch)
        html = self._bring(request)
        assert "Bring in the shipped" in html and "Nothing can be committed from here" in html, \
            "floor: the bring preview is drawn, refusing"
        return html

    def _profile(self, request):
        # Propose's card alone: it draws no held counts, so no coverage read is needed (C4554).
        import html as html_mod
        r = request.getfixturevalue("prof")["client"].get("/v2/monitoring/profile/propose")
        return html_mod.unescape(r.get_data(as_text=True))

    def drawn_profile(self, request):
        return self._profile(request)

    def blocked_profile(self, request, monkeypatch):
        """Proposed and committed once, the same proposal again changes nothing."""
        from tests.test_monitoring_profile_v2 import _hidden
        prof = request.getfixturevalue("prof")
        first = self._profile(request)
        assert prof["client"].post("/v2/monitoring/profile/propose", data={
            "list": "Lab", "hash": _hidden(first, "hash")}).status_code == 200
        html = self._profile(request)
        assert "Propose the profile from the connectors" in html, "floor: the proposal is drawn"
        return html

    def drawn_deploy(self, request):
        lab = request.getfixturevalue("deploy")
        return _text(lab["client"].get("/v2/device/r2/deploy?back=overview"
                                       "&dz::0=the link is being retired"))

    def blocked_deploy(self, request, monkeypatch):
        lab = request.getfixturevalue("deploy")
        html = _text(lab["client"].get("/v2/device/r2/deploy?back=overview"))
        assert 'name="dz::0"' in html, "floor: the card waits on the reason"
        return html

    def drawn_restore(self, request):
        lab = request.getfixturevalue("history")
        return _text(lab["client"].get(f"/v2/device/r2/restore/preview?moment={lab['middle']}"
                                       "&dz::0=the port is unused"))

    def blocked_restore(self, request, monkeypatch):
        lab = request.getfixturevalue("history")
        html = _text(lab["client"].get(
            f"/v2/device/r2/restore/preview?moment={lab['middle']}"))
        assert 'name="dz::0"' in html, "floor: the card waits on the reason"
        return html

    def drawn_profile_apply(self, request):
        from tests import starting_slot  # noqa: PLC0415 (the file collects on its parent)
        lab = request.getfixturevalue("ready")
        # C3166: the page draws at once; its preview region plans once it has drawn.
        html = _text(lab["client"].get("/v2/monitoring/apply?list=Lab&device=r6&device=r2"))
        return starting_slot.drawn(lab["client"], html, starting_slot.APPLY)

    def blocked_profile_apply(self, request, monkeypatch):
        from tests import starting_slot  # noqa: PLC0415 (the file collects on its parent)
        lab = request.getfixturevalue("idle")
        html = _text(lab["client"].get("/v2/monitoring/apply?list=Lab&device=r2"))
        html = starting_slot.drawn(lab["client"], html, starting_slot.APPLY)
        assert 'id="apply-nothing"' in html, "floor: r2 is drawn with nothing to send"
        return html

    def _coverage(self, request, monkeypatch):
        from tests.test_coverage_deploy import _page
        lab = request.getfixturevalue("lab")
        request.getfixturevalue("r6_probe_unsent")
        report = request.getfixturevalue("r2_snmp_down")
        _r, html = _page(lab, monkeypatch, report)
        return html

    def drawn_coverage_deploy(self, request):
        return self._coverage(request, request.getfixturevalue("monkeypatch"))

    def blocked_coverage_deploy(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self._coverage(request, monkeypatch)
        assert 'id="apply-r6"' in html, "floor: r6's program is drawn"
        return html


# ── device cards on test_device_capture_v2's lab (r2 captured, read by a fake) ─

class TestCaptureLabCards(_Cards):
    from tests import test_device_capture_v2 as _dc
    lab = hosted(_dc.lab)

    CASES = {
        "capture": ("_capture.html", "Record {{ c.host }}'s saved config", r"Record r2's saved config",
                    "viewer"),
        "reload": ("_reload.html", "Reload {{ c.host }} (up to {{ (p.bound_s / 60) | "
                   "round(0, 'ceil') | int }} minutes out)",
                   r"Reload r2 \(up to \d+ minutes out\)",
                   "data: startup differs from running (unsaved changes)"),
        "reapply": ("_reapply_preview.html",
                    "Re-apply to {{ counts.ready }} device{{ '' if counts.ready == 1 else 's' }}",
                    r"Re-apply to 2 devices", "data: no device in the plan can go"),
        "adopt": ("_adopt.html", "Adopt {{ f.hostname }}", r"Adopt r9", "viewer"),
        "restore_intent": ("_restore_intent.html", "Restore {{ c.host }} to its intent",
                           r"Restore r2 to its intent", "data: r2 keeps no archive"),
    }

    def _adopt(self, request, monkeypatch):
        """test_adopt_v2's preview: `adopt.plan` answered as it answers (its `_plan`)."""
        from modules.nsot import adopt
        from tests.test_adopt_v2 import FORM, _plan
        lab = request.getfixturevalue("lab")
        monkeypatch.setattr(adopt, "plan", lambda *a, **k: _plan())
        return lab, FORM

    def drawn_adopt(self, request):
        lab, form = self._adopt(request, request.getfixturevalue("monkeypatch"))
        return _text(lab["client"].post("/v2/adopt/preview", data=form))

    def blocked_adopt(self, request, monkeypatch):
        lab, form = self._adopt(request, monkeypatch)
        as_service(monkeypatch)
        html = _text(lab["client"].post("/v2/adopt/preview", data=form))
        assert "Saving makes 1 running line" in html, "floor: the plan is drawn"
        return html

    def _moved(self, request):
        """test_device_capture_v2's preview: r2 runs a line its golden lacks."""
        from tests.test_intent_match import _broken
        lab = request.getfixturevalue("lab")
        lab["running"]["r2"] = _broken(lab["captured"])
        return lab

    def drawn_capture(self, request):
        from tests.test_device_capture_v2 import _preview_card
        return _preview_card(self._moved(request))

    def blocked_capture(self, request, monkeypatch):
        from tests.test_device_capture_v2 import _preview_card
        lab = self._moved(request)
        as_service(monkeypatch)
        html = _preview_card(lab)
        assert "Save r2's running config" in html, "floor: the preview is drawn"
        return html

    def _reload(self, request, monkeypatch, **reads):
        from modules.nsot import blast_radius, capture_job, reload_op
        from tests.test_reload_v2 import _reads
        lab = request.getfixturevalue("lab")
        monkeypatch.setattr(reload_op, "read_device", lambda d: _reads(lab, **reads))
        monkeypatch.setattr(blast_radius, "for_device", lambda repo, host: {
            "state": "known", "cut": ["s1", "s2"], "attached": [], "why": blast_radius.CAVEAT})
        html = _text(lab["client"].post("/v2/device/r2/reload/start", data={"list": "Lab"}))
        job = re.search(r"/reload/job/([0-9a-f]+)", html).group(1)
        assert capture_job.wait(job, 30)
        return _text(lab["client"].get(f"/v2/device/r2/reload/job/{job}"))

    def _restore_intent(self, request, monkeypatch, **reads):
        """test_restore_intent_v2's preview: r2's real capture holding one line its intent
        lacks, its reads the real captures test_restore_intent uses."""
        from modules.nsot import capture_job, restore_intent
        from tests.test_restore_intent import ARCHIVE_ON, BRIEF_XE, SERVER, _device, _reads
        from tests.test_restore_intent_v2 import _departs
        lab = request.getfixturevalue("lab")
        reads = {"archive": ARCHIVE_ON, **reads}
        monkeypatch.setattr(restore_intent, "_device", lambda list_name, host: _device(lab))
        monkeypatch.setattr(restore_intent, "server", lambda: (SERVER, ""))
        monkeypatch.setattr(restore_intent, "read_device", lambda device, address="": _reads(
            lab, running=_departs(lab), brief=BRIEF_XE, **reads))
        html = _text(lab["client"].post("/v2/device/r2/restore-intent/start",
                                        data={"list": "Lab"}))
        job = re.search(r"/restore-intent/job/([0-9a-f]+)", html).group(1)
        assert capture_job.wait(job, 30)
        return _text(lab["client"].get(f"/v2/device/r2/restore-intent/job/{job}"))

    def drawn_restore_intent(self, request):
        return self._restore_intent(request, request.getfixturevalue("monkeypatch"))

    def blocked_restore_intent(self, request, monkeypatch):
        from tests.test_restore_intent import ARCHIVE_OFF
        html = self._restore_intent(request, monkeypatch, archive=ARCHIVE_OFF)
        assert "Not available: Its own timer" in html, "floor: the timer's check fails"
        return html

    def drawn_reload(self, request):
        return self._reload(request, request.getfixturevalue("monkeypatch"))

    def blocked_reload(self, request, monkeypatch):
        lab = request.getfixturevalue("lab")
        html = self._reload(request, monkeypatch,
                            startup=lab["captured"].replace("hostname r2", "hostname r2-old"))
        assert "Persist" in html, "floor: the unsaved-changes gate fails, naming Persist"
        return html

    def _reapply(self, request, monkeypatch, plan):
        import json
        from tests.test_reapply_v2 import TAG
        lab = request.getfixturevalue("lab")
        monkeypatch.setattr("routes.golden.restore_plan",
                            lambda *a, **k: json.loads(json.dumps(plan)))
        from tests import starting_slot  # noqa: PLC0415 (the file collects on its parent)
        # C3166: the page draws at once; its preview region plans once it has drawn.
        html = _text(lab["client"].get(f"/v2/history/reapply?list=Lab&tag={TAG}"))
        return starting_slot.drawn(lab["client"], html, starting_slot.APPLY)

    def drawn_reapply(self, request):
        from tests.test_reapply_v2 import PLAN
        return self._reapply(request, request.getfixturevalue("monkeypatch"), PLAN)

    def blocked_reapply(self, request, monkeypatch):
        from tests.test_reapply_v2 import PLAN
        plan = dict(PLAN, devices=[d for d in PLAN["devices"]
                                   if d["device"] in ("r3", "r5")])
        html = self._reapply(request, monkeypatch, plan)
        assert "blocked: nothing is sent <strong>2</strong>" in html, "floor: both drawn blocked"
        return html


# ── device cards on test_persist_screen's lab (r2, its account and session faked) ─

class TestPersistLabCards(_Cards):
    from tests import test_persist_screen as _ps, test_rekey_v2 as _rk
    from tests import test_device_rotate_v2 as _rt
    lab, keys, world, rot = hosted(_ps.lab), hosted(_rk.keys), hosted(_rk.world), hosted(_rt.rot)

    CASES = {
        "persist": ("_persist.html", "{{ c.button or ('Save and read back ' ~ c.host) }}",
                    r"Save and read back r2", "viewer"),
        "rekey": ("_rekey.html", "{{ c.button or ('Keep the new key for ' ~ c.host) }}",
                  r"Keep the new key for r2", "viewer"),
        "rotate": ("_rotate.html", "{{ c.button or ('Rotate ' ~ c.host) }}", r"Rotate r2",
                   "viewer"),
    }

    def drawn_persist(self, request):
        from tests.test_device_persist_v2 import _card
        return _card(request.getfixturevalue("lab"))

    def blocked_persist(self, request, monkeypatch):
        from tests.test_device_persist_v2 import _card
        lab = request.getfixturevalue("lab")
        as_service(monkeypatch)
        html = _card(lab)
        assert "Persist r2" in html, "floor: the preview is drawn"
        return html

    def drawn_rekey(self, request):
        from tests.test_rekey_v2 import _card
        return _card(request.getfixturevalue("world"))

    def blocked_rekey(self, request, monkeypatch):
        from tests.test_rekey_v2 import _card
        world = request.getfixturevalue("world")
        as_service(monkeypatch)
        html = _card(world)
        assert "What will not happen" in html, "floor: the preview is drawn"
        return html

    def drawn_rotate(self, request):
        from tests.test_device_rotate_v2 import _preview
        return _preview(request.getfixturevalue("rot"))

    def blocked_rotate(self, request, monkeypatch):
        from tests.test_device_rotate_v2 import _preview
        rot = request.getfixturevalue("rot")
        as_service(monkeypatch)
        html = _preview(rot)
        assert "Rotate r2's credential" in html, "floor: the preview is drawn"
        return html


# ── Seed intent, on test_device_seed_v2's lab ───────────────────────────────

class TestSeedLabCards(_Cards):
    from tests import test_device_seed_v2 as _ds
    lab = hosted(_ds.lab)

    CASES = {
        "seed": ("_seed.html", "{{ c.button or ('Seed ' ~ c.host ~ \"'s intent\") }}",
                 r"Seed r2's intent", "data: r2 already has full intent"),
    }

    def drawn_seed(self, request):
        return _text(request.getfixturevalue("lab")["client"].get("/v2/device/r2/seed"))

    def blocked_seed(self, request, monkeypatch):
        from tests.test_device_seed_v2 import _vals
        lab = request.getfixturevalue("lab")
        card = _text(lab["client"].get("/v2/device/r2/seed"))
        assert lab["client"].post("/v2/device/r2/seed/confirm",
                                  data=_vals(card)).status_code == 200
        html = _text(lab["client"].get("/v2/device/r2/seed"))
        assert "Not available: no full intent to replace" in html, "floor: the refusal is drawn"
        return html


# ── Keep device, on test_keep_device's world (r2 and s1 as the host holds them) ──

class TestKeepCards(_Cards):
    from tests import test_committed_before_p1 as _cb
    host = hosted(_cb.host)

    CASES = {
        "keep_device": ("_keep_device.html",
                        "{% if p.at_device %}Keep {{ c.host }} as it runs{% else %}Keep "
                        "{{ c.host }} as it runs; a deploy would still send {{ p.deploy_sends }} "
                        "line{{ '' if p.deploy_sends == 1 else 's' }}{% endif %}",
                        r"Keep r2 as it runs; a deploy would still send 2 lines", "viewer"),
    }

    def _keep(self, request, monkeypatch):
        """test_keep_device_v2's card: r2's real saved config kept into its committed intent,
        a deploy still sending its profile's two lines; its own empty credential store."""
        tmp = request.getfixturevalue("tmp_path")
        monkeypatch.setattr("modules.credentials._FILE", str(tmp / "credential_profiles.json"))
        return _text(request.getfixturevalue("host")["client"].get(
            "/v2/device/r2/keep?back=overview"))

    def drawn_keep_device(self, request):
        return self._keep(request, request.getfixturevalue("monkeypatch"))

    def blocked_keep_device(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self._keep(request, monkeypatch)
        assert 'data-keep="keep-document"' in html, "floor: the preview is drawn"
        return html


# ── Retire, on test_retire_screen's world (r5 in the list 'Lab') ────────────

class TestRetireCards(_Cards):
    from tests import test_retire as _rt, test_retire_screen as _rs
    from tests import test_device_retire_v2 as _dr
    world, screen = hosted(_rt.world), hosted(_rs.screen)
    page, exported = hosted(_dr.page), hosted(_dr.exported)

    CASES = {
        "retire": ("_retire.html", "{{ c.button or ('Retire ' ~ c.host) }}", r"Retire r5",
                   "data: the emergency access backup does not hold r5 yet"),
    }

    def drawn_retire(self, request):
        from tests.test_device_retire_v2 import _card
        return _card(request.getfixturevalue("exported"))[1]

    def blocked_retire(self, request, monkeypatch):
        from tests.test_device_retire_v2 import _card
        html = _card(request.getfixturevalue("page"))[1]
        assert "Refused until the emergency access backup holds r5" in html, "floor: the refusal"
        return html


# ── Revert and Retry, on test_intent_ops's lab (r2 with a rolled-back change) ─

class TestRollbackCards(_Cards):
    from tests import test_intent_ops as _io, test_device_revert_retry_v2 as _rr
    lab, classify = hosted(_io.lab), hosted(_io.classify)
    page, blocked = hosted(_rr.page), hosted(_rr.blocked)

    CASES = {
        "revert": ("_revert.html", "{{ c.button or ('Revert ' ~ c.chosen ~ ' on ' ~ c.host) }}",
                   r"Revert \w+ on r2", "viewer"),
        "retry": ("_retry.html", "{{ c.button or ('Authorise the retry on ' ~ c.host) }}",
                  r"Authorise the retry on r2", "data: no reason given"),
    }

    def drawn_revert(self, request):
        return _text(request.getfixturevalue("blocked")["client"].get("/v2/device/r2/revert"))

    def blocked_revert(self, request, monkeypatch):
        lab = request.getfixturevalue("blocked")
        as_service(monkeypatch)
        html = _text(lab["client"].get("/v2/device/r2/revert"))
        assert "Revert a change to r2" in html, "floor: the preview is drawn"
        return html

    def drawn_retry(self, request):
        return _text(request.getfixturevalue("blocked")["client"].get(
            "/v2/device/r2/retry?reason=the link was down for maintenance"))

    def blocked_retry(self, request, monkeypatch):
        html = _text(request.getfixturevalue("blocked")["client"].get("/v2/device/r2/retry"))
        assert "waits on your reason" in html, "floor: the card waits on its reason"
        return html


# ── Run a privileged command, on test_privileged's t2 (r3's session faked) ──

class TestPrivilegedCards(_Cards):
    from tests import test_device_v2 as _dv, test_privileged as _pr
    lab, t2 = hosted(_dv.lab), hosted(_pr.t2)

    CASES = {
        "undebug_anyway": ("_privileged.html", "Run undebug all anyway (records it)",
                           r"Run undebug all anyway \(records it\)", "viewer"),
        "run": ("_privileged.html", "Run <span class=\"mono\">{{ p.command }}",
                r"Run clear counters GigabitEthernet2 on r3", "viewer"),
    }

    def _card(self, request, key, arg, viewer=None):
        """test_privileged's preview: the route's preview, its read job, then the card (drawn
        for a service, *viewer*'s monkeypatch given: a preview is a person's to start)."""
        from modules.nsot import capture_job
        from tests.test_privileged import COUNTERS_BEFORE, OPS, _cap
        t2 = request.getfixturevalue("t2")
        s = t2["session"]
        s.reads["show interfaces GigabitEthernet2"] = [COUNTERS_BEFORE, COUNTERS_BEFORE]
        s.reads["show debugging"] = _cap(OPS, "r2__show_debugging.txt")
        html = _text(t2["client"].post("/v2/device/r3/privileged/preview",
                                       data={"list": "Lab", "key": key, "arg": arg},
                                       headers={"HX-Request": "true"}))
        job = re.search(r"job=([0-9a-f]{32})", html)
        run = re.search(r"(?:run=|name=\"run\" value=\")([0-9TZ]+-[0-9a-f]{32})", html).group(1)
        if job:
            assert capture_job.wait(job.group(1), 30)
        if viewer is not None:
            as_service(viewer)
        return _text(t2["client"].get(f"/v2/device/r3/privileged?list=Lab&key={key}&arg={arg}"
                                      f"&run={run}"))

    def drawn_undebug_anyway(self, request):
        return self._card(request, "undebug-all", "")

    def blocked_undebug_anyway(self, request, monkeypatch):
        html = self._card(request, "undebug-all", "", viewer=monkeypatch)
        assert 'name="hash"' in html, "floor: the confirm form is drawn"
        return html

    def drawn_run(self, request):
        return self._card(request, "clear-counters", "GigabitEthernet2")

    def blocked_run(self, request, monkeypatch):
        html = self._card(request, "clear-counters", "GigabitEthernet2", viewer=monkeypatch)
        assert 'name="hash"' in html, "floor: the confirm form is drawn"
        return html


# ── Templates, on test_approvals_record's lab (s1, s2, s3 through cisco_ios/base.j2) ─

class TestTemplateCards(_Cards):
    from tests import test_approvals_record as _ar, test_templates_v2 as _tv
    from tests import test_template_bindings_v2 as _tb
    lab, tl, alt = hosted(_ar.lab), hosted(_tv.tl), hosted(_tb.alt)

    CASES = {
        "approve": ("_template_op.html", "Approve {{ c.template }}",
                    r"Approve cisco_ios/base\.j2", "data: s1's unmodelled line not acknowledged"),
        "revoke": ("_template_op.html", "Revoke the approval", r"Revoke the approval",
                   "viewer"),
        "edit": ("_template_edit.html", "Commit {{ c.path }}", r"Commit cisco_ios/base\.j2",
                 "viewer"),
        "bindings": ("_template_bindings.html", "Commit the bindings", r"Commit the bindings",
                     "viewer"),
    }

    def _approve_card(self, request):
        from tests.test_templates_v2 import _check
        return _check(request.getfixturevalue("tl"))[1]

    def drawn_approve(self, request):
        from tests.test_templates_v2 import _ack_s1
        _ack_s1(request.getfixturevalue("tl"))
        return self._approve_card(request)

    def blocked_approve(self, request, monkeypatch):
        html = self._approve_card(request)
        assert "quantum-tunnel profile ALPHA" in html and "Not available" in html, \
            "floor: the check names the line and refuses"
        return html

    def _approved(self, request):
        """tests/test_templates_v2.py's `TestRevoke._approved`: acknowledged, then approved
        through the route."""
        from tests.test_templates_v2 import REL, _ack_s1, _check, _hidden
        tl = request.getfixturevalue("tl")
        _ack_s1(tl)
        _r, card = _check(tl)
        assert tl["client"].post("/v2/templates/approve", data={
            "list": "Lab", "path": REL, "fingerprint": _hidden(card, "fingerprint"),
            "seen": _hidden(card, "seen")}).status_code == 200
        return tl

    def drawn_revoke(self, request):
        from tests.test_templates_v2 import REL
        tl = self._approved(request)
        return _text(tl["client"].get(f"/v2/templates/revoke?list=Lab&path={REL}"))

    def blocked_revoke(self, request, monkeypatch):
        from tests.test_templates_v2 import REL
        tl = self._approved(request)
        as_service(monkeypatch)
        html = _text(tl["client"].get(f"/v2/templates/revoke?list=Lab&path={REL}"))
        assert 'name="reason"' in html, "floor: the revoke card is drawn"
        return html

    def drawn_edit(self, request):
        from tests.test_template_edit_v2 import _open
        return _open(request.getfixturevalue("tl"))

    def blocked_edit(self, request, monkeypatch):
        from tests.test_template_edit_v2 import _open
        tl = request.getfixturevalue("tl")
        as_service(monkeypatch)
        html = _open(tl)
        assert 'id="te-text"' in html, "floor: the editor is drawn"
        return html

    def drawn_bindings(self, request):
        from tests.test_template_bindings_v2 import ALT, _preview
        return _text(_preview(request.getfixturevalue("alt"), add_device="s2", add_template=ALT))

    def blocked_bindings(self, request, monkeypatch):
        from tests.test_template_bindings_v2 import ALT, _preview
        alt = request.getfixturevalue("alt")
        as_service(monkeypatch)
        html = _text(_preview(alt, add_device="s2", add_template=ALT))
        assert 'name="fingerprint"' in html, "floor: the preview is drawn, bound"
        return html


class TestTemplateSeedCards(_Cards):
    from tests import test_template_seed_v2 as _ts
    bare = hosted(_ts.bare)

    CASES = {
        "seed_library": ("_template_op.html", "Seed the library", r"Seed the library",
                         "viewer"),
    }

    def drawn_seed_library(self, request):
        return _text(request.getfixturevalue("bare")["client"].get(
            "/v2/templates/seed?list=Lab"))

    def blocked_seed_library(self, request, monkeypatch):
        bare = request.getfixturevalue("bare")
        as_service(monkeypatch)
        html = _text(bare["client"].get("/v2/templates/seed?list=Lab"))
        assert "Nothing can be seeded from here" in html, "floor: the refusal is drawn"
        return html


class TestIntentEditCards(_Cards):
    from tests import test_intent_editor as _ie, test_intent_editor_v2 as _iv
    world, ed = hosted(_ie.world), hosted(_iv.ed)

    CASES = {
        "intent_edit": ("_intent_edit.html", "Commit to {{ host }}'s intent",
                        r"Commit to s4's intent", "viewer"),
        # The same Commit, drawn again by the check out of band (C1693): its formatting-only
        # label and its proof are tests/test_intent_normalise.py's, on r2's real intent.
        "intent_check": ("_intent_check.html", "{% if fmt %}Commit the formatting only{% else %}"
                                               "Commit to {{ host }}'s intent{% endif %}",
                         r"Commit to s4's intent", "viewer"),
    }

    def _check(self, request):
        ed = request.getfixturevalue("ed")
        from modules.nsot import intent_edit
        text = intent_edit.open_doc("lab", "s4")["yaml"].replace("uplink", "core uplink")
        return _text(ed["client"].post("/v2/device/s4/intent/check", data={"yaml": text}))

    def drawn_intent_check(self, request):
        return self._check(request)

    def blocked_intent_check(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self._check(request)
        assert "Checks" in html, "floor: the check is drawn"
        return html

    def drawn_intent_edit(self, request):
        return _text(request.getfixturevalue("ed")["client"].get("/v2/device/s4/intent/edit"))

    def blocked_intent_edit(self, request, monkeypatch):
        ed = request.getfixturevalue("ed")
        as_service(monkeypatch)
        html = _text(ed["client"].get("/v2/device/s4/intent/edit"))
        assert "Editing s4's intent" in html, "floor: the editor is drawn"
        return html


# ── Set value… (C235, board H-S), on the intent editor's world, s4 with an account `lab` ─

class TestIntentSecretsCards(_Cards):
    from tests import test_intent_editor as _ie, test_intent_secrets_v2 as _is
    world, sr = hosted(_ie.world), hosted(_is.sr)

    CASES = {
        "intent_secrets": ("_intent_secrets.html", "Store the value", r"Store the value",
                           "viewer"),
    }

    def _form(self, request):
        sr = request.getfixturevalue("sr")
        return _text(sr["client"].get("/v2/device/s4/intent/secrets?set=user_lab_secret"))

    def drawn_intent_secrets(self, request):
        return self._form(request)

    def blocked_intent_secrets(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self._form(request)
        assert "Set the value of" in html, "floor: the form is drawn"
        return html


# ── Change it in words (feature 7, part 2), on the host's real committed s1 ─

class TestIntentWordsCards(_Cards):
    from tests import test_ai_intent_change as _aw, test_committed_before_p1 as _cb
    host, world = hosted(_cb.host), hosted(_aw.world)

    CASES = {
        "words_commit": ("_intent_words.html", "Commit this draft", r"Commit this draft",
                         "data: the draft changes no configuration line, so it offers no commit"),
        "words_commit_plan": ("_intent_words.html", "Commit and plan deploy",
                              r"Commit and plan deploy",
                              "data: the draft changes no configuration line, so it offers no "
                              "commit"),
    }

    def _draft(self, request, op, interface, **fields):
        from tests.test_ai_intent_change import _answer, _op
        world, host = request.getfixturevalue("world"), request.getfixturevalue("host")
        world.answer = _answer(("s1", [_op(op, interface=interface, **fields)]))
        return _text(host["client"].post("/v2/device/s1/intent/words?list=Lab",
                                         data={"words": f"change {interface}"},
                                         headers={"HX-Request": "true"}))

    def drawn_words_commit(self, request):
        return self._draft(request, "set_description", "GigabitEthernet1/0",
                           description="drafted in words")

    def blocked_words_commit(self, request, monkeypatch):
        # Already so: a draft that changes no configuration line offers no commit (C1771).
        html = self._draft(request, "no_shutdown", "GigabitEthernet0/1")
        assert "Already so:" in html, "floor: the draft is drawn, changing nothing"
        return html

    drawn_words_commit_plan = drawn_words_commit
    blocked_words_commit_plan = blocked_words_commit


class TestIntentWordsPairCards(_Cards):
    """C1908: both ends of a link drafted as one change, on s1 and a committed s2 (tests/
    test_ai_intent_change.py's `pair`)."""
    from tests import test_ai_intent_change as _aw, test_committed_before_p1 as _cb
    host, world = hosted(_cb.host), hosted(_aw.world)
    reads, pair = hosted(_aw.reads), hosted(_aw.pair)

    CASES = {
        "words_commit_pair": ("_intent_words.html", "Commit both devices' intent",
                              r"Commit both devices' intent",
                              "data: one end already so, so there is no change to both ends to "
                              "commit"),
    }

    def _draft(self, request, s2_description):
        from tests.test_ai_intent_change import PAIR_WORDS, _answer, _op
        world, host = request.getfixturevalue("world"), request.getfixturevalue("host")
        request.getfixturevalue("pair")
        world.answer = _answer(
            ("s1", [_op("set_description", interface="GigabitEthernet0/3",
                        description="s1-s2 trunk - VRRP rides this")]),
            ("s2", [_op("set_description", interface="GigabitEthernet0/3",
                        description=s2_description)]))
        return _text(host["client"].post("/v2/device/s1/intent/words?list=Lab",
                                         data={"words": PAIR_WORDS},
                                         headers={"HX-Request": "true"}))

    def drawn_words_commit_pair(self, request):
        return self._draft(request, "s1-s2 trunk - VRRP rides this")

    def blocked_words_commit_pair(self, request, monkeypatch):
        html = self._draft(request, "trunk to s1 Gi0/3 - VRRP rides this")
        assert "One draft, both ends" in html and "Already so" in html, \
            "floor: the two-device draft is drawn, s2's end already so"
        return html


# ── A layer change (board FC4 and FC5), on the fleet change tests' lab (r2 tagged) ─────────

class TestFleetChangeCards(_Cards):
    from tests import (test_fleet_change_plan as _fc, test_fleet_change_run as _fr,
                       test_fleet_plan_v2 as _fp)
    lab, r2, page, sent = hosted(_fc.lab), hosted(_fc.r2), hosted(_fp.page), hosted(_fr.sent)

    CASES = {
        "fleet_approve": ("_fleet_plan.html", "Approve and run: canary first",
                          r"Approve and run: canary first", "viewer"),
        "fleet_go_on": ("_fleet_run.html", "Go on: the {{ r.left | length }} left",
                        r"Go on: the 2 left", "viewer"),
        "fleet_commit": ("_fleet_plan.html", "Approve and commit: nothing to send",
                         r"Approve and commit: nothing to send", "viewer"),
    }

    def _held(self, request):
        """The plan of a layer value r2's own document already holds: nothing to send."""
        from modules.nsot import hostvars
        from modules.nsot.repo import save_host_vars
        from tests.test_fleet_run_v2 import _planned
        from tests.test_monitoring_profile_plan import _intent
        page, r2 = request.getfixturevalue("page"), request.getfixturevalue("r2")
        intent = _intent(r2["repo"])
        intent["ntp_servers"] = ["192.0.2.123"]
        hostvars.write_committed(r2["repo"], intent)
        assert save_host_vars("Lab", ["r2"], actor="t", source="extraction")["ok"]
        return _planned(page)

    def drawn_fleet_commit(self, request):
        return self._held(request)

    def blocked_fleet_commit(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self._held(request)
        assert "data-fc-nothing-to-send" in html, "floor: the plan is drawn"
        return html

    def drawn_fleet_approve(self, request):
        from tests.test_fleet_run_v2 import _planned
        return _planned(request.getfixturevalue("page"))

    def blocked_fleet_approve(self, request, monkeypatch):
        from tests.test_fleet_run_v2 import _planned
        page = request.getfixturevalue("page")
        as_service(monkeypatch)
        html = _planned(page)
        assert "data-fc-headline" in html, "floor: the plan is drawn"
        return html

    def _paused(self, request, monkeypatch):
        from modules.nsot import capture_job, fleet_change
        from tests.test_fleet_change_run import _plan_of
        page = request.getfixturevalue("page")
        request.getfixturevalue("sent")
        plan = _plan_of(["r2", "r3", "r4"], monkeypatch)
        job = fleet_change.run_start("Lab", plan, "abc123", [["r2"], ["r3"], ["r4"]],
                                     after_canary="pause", actor="op", actor_kind="person")
        assert capture_job.wait(job, 10)
        return _text(page.get(f"/v2/intent/change/run/{job}?list=Lab&layer=tag-blind-lab"))

    def drawn_fleet_go_on(self, request):
        return self._paused(request, request.getfixturevalue("monkeypatch"))

    def blocked_fleet_go_on(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self._paused(request, monkeypatch)
        assert "data-fc-paused" in html, "floor: the paused run is drawn"
        return html


# ── Decline a section, on test_decline's lab (r2's IP SLA) ──────────────────

class TestDeclineCards(_Cards):
    from tests import test_decline as _de
    lab = hosted(_de.lab)

    CASES = {
        "decline": ("_decline.html", "{% if d.undo %}Remove the decline from {{ d.device }}'s "
                    "intent{% else %}Record the decline in {{ d.device }}'s intent{% endif %}",
                    r"Record the decline in r2's intent", "data: no reason given"),
    }

    def drawn_decline(self, request):
        from tests.test_decline import WHY, _card
        return _card(request.getfixturevalue("lab"), reason=WHY.replace(" ", "+").replace(
            ";", "%3B").replace("'", "%27"))

    def blocked_decline(self, request, monkeypatch):
        from tests.test_decline import _card
        html = _card(request.getfixturevalue("lab"))
        assert "Not ready to record" in html, "floor: the card waits on the reason"
        return html


# ── Save, on test_save_v2's lab (r2 saveable; r4 not answering; s9 no driver) ─

class TestSaveCards(_Cards):
    from tests import test_save_v2 as _sv
    lab = hosted(_sv.lab)

    CASES = {
        "save": ("_save.html", "Save {{ s.save | length }} device{{ 's' if s.save | length != 1 "
                 "}}", r"Save 1 device", "data: nothing in the selection can be saved"),
    }

    def drawn_save(self, request):
        from tests.test_save_v2 import _page
        return _page(request.getfixturevalue("lab"), "r2", "r4")

    def blocked_save(self, request, monkeypatch):
        from tests.test_save_v2 import _page
        html = _page(request.getfixturevalue("lab"), "r4", "s9")
        assert "Nothing in the selection can be saved now" in html, "floor: the refusal"
        return html


# ── Onboarding's Add device… and Abandon…, on test_onboard_v2's client ──────

class TestOnboardCards(_Cards):
    from tests import test_onboard_v2 as _ov, test_onboard_abandon as _oa
    client, person, repo = hosted(_ov.client), hosted(_ov.person), hosted(_oa.repo)

    CASES = {
        "create": ("_onboard_add.html", "Create {{ f.hostname }}", r"Create r6",
                   "data: the plan has a blocking reason"),
        "abandon": ("_onboard_pending.html", "Abandon {{ name }}", r"Abandon bp1", "viewer"),
    }

    def _create(self, request, monkeypatch, **plan):
        """test_onboard_v2's review: `build_plan` answered as it answers (its `_plan`)."""
        from modules.nsot import onboard as O
        from tests.test_onboard_v2 import FORM, _plan
        request.getfixturevalue("person")
        monkeypatch.setattr(O, "build_plan", lambda **k: _plan(**plan))
        return _text(request.getfixturevalue("client").post("/v2/onboard/preview", data=FORM))

    def drawn_create(self, request):
        return self._create(request, request.getfixturevalue("monkeypatch"))

    def blocked_create(self, request, monkeypatch):
        html = self._create(request, monkeypatch, blocking_reasons=["192.0.2.6 is in use"])
        assert "192.0.2.6 is in use" in html, "floor: the review names its blocking reason"
        return html

    def _abandon(self, request, monkeypatch):
        from tests.test_onboard_abandon import _onboard
        _onboard(request.getfixturevalue("repo"))
        monkeypatch.setattr("modules.netbox_client.remove_device_from_netbox",
                            lambda *a, **k: {"ok": True, "deleted": [], "skipped": [],
                                             "message": "dry"})
        return request.getfixturevalue("client")

    def drawn_abandon(self, request):
        client = self._abandon(request, request.getfixturevalue("monkeypatch"))
        return _text(client.post("/v2/onboard/bp1/abandon/preview",
                                 data={"list_name": "probe"}))

    def blocked_abandon(self, request, monkeypatch):
        client = self._abandon(request, monkeypatch)
        as_service(monkeypatch)
        html = _text(client.post("/v2/onboard/bp1/abandon/preview", data={"list_name": "probe"}))
        assert "intent: would remove host_vars/bp1.yml" in html, "floor: the dry run is drawn"
        return html


# ── DHCP's reservation, subnet and exclusion, on test_dhcp_v2's page and Kea as captured ─

class TestDhcpCards(_Cards):
    from tests import test_dhcp_v2 as _dv, test_dhcp_reservations as _dr
    from tests import test_dhcp_subnets as _ds
    web, kea_dir, board_b, moved = (hosted(_dv.web), hosted(_dr.kea_dir), hosted(_dv.board_b),
                                    hosted(_ds.moved))

    CASES = {
        "reservation": ("_dhcp_reserve.html", "{% if s.op == 'remove' %}Remove {{ name }}'s "
                        "reservation{% elif s.op == 'edit' %}Change {{ name }}'s reservation"
                        "{% else %}Reserve {{ s.address }} for {{ name }}{% endif %}",
                        r"Reserve 10\.10\.20\.150 for h5", "viewer"),
        "subnet": ("_dhcp_subnet.html", "{{ {'add': 'Add', 'remove': 'Remove'}.get(s.op, "
                   "'Change') }} {{ p.prefix }}", r"Change 10\.10\.10\.0/24",
                   "data: the pool is outside the subnet"),
        "exclusion": ("_dhcp_exclusion.html", "{{ 'Remove the exclusion' if s.op == 'remove' "
                      "else 'Exclude ' ~ s.range }}", r"Exclude 10\.10\.10\.120 - 10\.10\.10\.129",
                      "viewer"),
        # C1403: DHCP › Leases' Release lease…, on Kea's captured leases (C2090: the lease as
        # `dhcp_leases.shown` names it, a delegated prefix with its length).
        "lease": ("_dhcp_lease.html", "Release {{ p.shown }}", r"Release 10\.10\.10\.102",
                  "viewer"),
    }

    def drawn_reservation(self, request):
        from tests.test_dhcp_v2 import ADD, _card
        return _text(_card(request.getfixturevalue("board_b"), **ADD))

    def blocked_reservation(self, request, monkeypatch):
        from tests.test_dhcp_v2 import ADD, _card
        board_b = request.getfixturevalue("board_b")
        as_service(monkeypatch)
        html = _text(_card(board_b, **ADD))
        assert "Reserve an address on 10.10.20.0/24" in html, "floor: the preview is drawn"
        return html

    def _kea(self, request, monkeypatch):
        """test_dhcp_subnets' Kea after the subnet move, behind the page (as board_b puts Kea
        as captured behind it)."""
        from modules.nsot import ztp
        web = request.getfixturevalue("web")
        moved = request.getfixturevalue("moved")
        monkeypatch.setattr("modules.integrations.kea.KeaIntegration", lambda **kw: moved["kea"])
        monkeypatch.setattr(ztp, "_run_kea_test", lambda path, program="kea-dhcp4": (True, "ok"))
        return web

    def _get(self, request, monkeypatch, path, args):
        from urllib.parse import urlencode
        web = self._kea(request, monkeypatch)
        return _text(web["client"].get(f"/v2/dhcp/{path}?" + urlencode(dict(args, list="Lab"))))

    def drawn_subnet(self, request):
        from tests.test_dhcp_subnets import EDIT
        return self._get(request, request.getfixturevalue("monkeypatch"), "subnet", EDIT)

    def blocked_subnet(self, request, monkeypatch):
        from tests.test_dhcp_subnets import EDIT
        html = self._get(request, monkeypatch, "subnet",
                         dict(EDIT, pool="10.10.99.101 - 10.10.99.149"))
        assert "10.10.99.101" in html, "floor: the refused change is drawn"
        return html

    def drawn_exclusion(self, request):
        from tests.test_dhcp_exclusions import RIG
        return self._get(request, request.getfixturevalue("monkeypatch"), "exclusion", RIG)

    def blocked_exclusion(self, request, monkeypatch):
        from tests.test_dhcp_exclusions import RIG
        self._kea(request, monkeypatch)
        as_service(monkeypatch)
        html = self._get(request, monkeypatch, "exclusion", RIG)
        assert "10.10.10.120 - 10.10.10.129" in html, "floor: the preview is drawn"
        return html

    def drawn_lease(self, request):
        from tests.test_dhcp_leases import RIG
        return self._get(request, request.getfixturevalue("monkeypatch"), "lease", RIG)

    def blocked_lease(self, request, monkeypatch):
        from tests.test_dhcp_leases import RIG
        self._kea(request, monkeypatch)
        as_service(monkeypatch)
        html = self._get(request, monkeypatch, "lease", RIG)
        assert "lease 10.10.10.102 (IPv4, MAC aa:c1:ab:b0:85:65" in html, \
            "floor: the preview is drawn"
        return html


# ── Rotate due devices now…, on test_scheduled_rotation's store ─────────────

class TestRotateDueCards(_Cards):
    from tests import test_scheduled_rotation as _sr
    data, client = hosted(_sr.data), hosted(_sr.client)

    CASES = {
        "rotate_due": ("_credential_profiles.html", "Rotate {{ p.chosen | length }} device"
                       "{{ '' if p.chosen | length == 1 else 's' }}", r"Rotate 2 devices",
                       "data: inside a no-change window"),
    }

    def _card(self, request, monkeypatch, blocked):
        """test_scheduled_rotation's due devices (`_states`: r1 and r3 due under role:router's
        policy), the window declared as the test's run declares it."""
        import time
        from modules.nsot import scheduled_rotation as SR
        from tests.test_scheduled_rotation import _states
        client = request.getfixturevalue("client")
        states = _states(now=time.time())
        monkeypatch.setattr(SR, "device_states", lambda now=None, **_k: states)
        window = {"start": "22:00", "end": "23:00", "reason": "a freeze"} if blocked else None
        monkeypatch.setattr(SR, "in_no_change_window", lambda now=None: window)
        return _text(client.get("/v2/credentials/profiles/rotate-due"))

    def drawn_rotate_due(self, request):
        return self._card(request, request.getfixturevalue("monkeypatch"), False)

    def blocked_rotate_due(self, request, monkeypatch):
        html = self._card(request, monkeypatch, True)
        assert "r1" in html and "r3" in html, "floor: the due devices are drawn"
        return html


# ── Board R: the read-only account's Add, its rollout and its probe ──────────

class TestReadAccountCards(_Cards):
    """test_read_account_fleet's lab (r2's real capture and intent, a read-only account set) and
    its `planned` programs (the deploy's plan and THE apply replaced; nothing sent)."""
    from tests import test_read_account_fleet as _ra
    RA = "/v2/credentials/profiles/read-account"
    lab, planned = hosted(_ra.lab), hosted(_ra.planned)

    CASES = {
        "add": ("_read_account_op.html", "Add to {{ p.taking | length }} device{{ '' if "
                "p.taking | length == 1 else 's' }}' intent", r"Add to 1 device' intent",
                "data: no ticked device takes it"),
        "canary": ("_read_account_op.html", "Deploy the canary", r"Deploy the canary",
                   "data: Mercury's management path could not be measured"),
        "go_on": ("_read_account_op.html", "Continue the rollout", r"Continue the rollout",
                  "viewer"),
        "update": ("_read_account_op.html", "Update {{ p.taking | length }} device{{ '' if "
                   "p.taking | length == 1 else 's' }}' intent", r"Update 1 device' intent",
                   "data: no ticked device's lines change"),
    }

    def _update(self, request, six):
        """Update the read-only account's lines' preview (C3583), r2's intent in the six
        IOS-XE routers' shape when *six* (the telemetry line without ``all``)."""
        from modules.nsot import hostvars
        from modules.nsot.repo import save_host_vars
        from tests import test_read_account_update as U
        lab = request.getfixturevalue("lab")
        if six:
            doc = hostvars.read_committed(lab["repo"], "r2")
            doc, _change = hostvars.with_read_account(doc, "default", 3)
            doc["privilege_exec"] = [dict(e) for e in U.SIX]
            hostvars.write_committed(lab["repo"], doc)
            assert save_host_vars("Lab", ["r2"], actor="t", source="intent-edit")["ok"]
        lab["held"].pop("value", None)
        return _text(self._ra.through_job(lab["client"], self.RA + "/add/preview",
                                              data={"device": ["Lab/r2"], "reason": "why",
                                                    "mode": "update"}))

    def drawn_update(self, request):
        return self._update(request, True)

    def blocked_update(self, request, monkeypatch):
        html = self._update(request, False)
        assert "data-ra-update-summary" in html, "floor: the update's preview is drawn"
        return html

    def _add(self, request, device):
        lab = request.getfixturevalue("lab")
        return _text(self._ra.through_job(lab["client"], self.RA + "/add/preview",
                                              data={"device": [device], "reason": "why"}))

    def drawn_add(self, request):
        return self._add(request, "Lab/r2")

    def blocked_add(self, request, monkeypatch):
        html = self._add(request, "Lab/gone")
        assert "not in Lab" in html, "floor: the refused device is drawn"
        return html

    def _plan(self, request):
        from modules.nsot import capture_job
        request.getfixturevalue("planned")
        client = request.getfixturevalue("lab")["client"]
        base = "/v2/credentials/profiles/read-account/rollout"
        r = client.post(f"{base}/plan", data={"network": "Lab", "device": ["a", "b", "c"],
                                              "size": "4"})
        job = _text(r).split("/rollout/plan/", 1)[1].split("?", 1)[0]
        assert capture_job.wait(job, 10)
        return _text(client.get(f"{base}/plan/{job}?network=Lab&device=a&device=b&device=c"
                                "&size=4"))

    def drawn_canary(self, request):
        return self._plan(request)

    def blocked_canary(self, request, monkeypatch):
        from modules.nsot import read_account as RA
        request.getfixturevalue("planned")
        monkeypatch.setattr(RA, "management_carriers", lambda network, hosts: {
            "carries": {}, "why": "the Topology read could not be used"})
        html = self._plan(request)
        assert "data-ra-blocked" in html, "floor: the blocked plan is drawn"
        return html

    def _paused(self, request):
        from modules.nsot import capture_job
        from modules.nsot import read_account as RA
        request.getfixturevalue("planned")
        client = request.getfixturevalue("lab")["client"]
        p = RA.rollout_plan("Lab", ["a", "b"], "", 4, options={"pause_after_canary": "1"})
        job = RA.rollout_start("Lab", ["a", "b"], "", 4, p["hash"], actor="op",
                               actor_kind="person", options={"pause_after_canary": "1"})
        assert capture_job.wait(job, 10)
        return _text(client.get(
            f"/v2/credentials/profiles/read-account/rollout/run/{job}?network=Lab"))

    def drawn_go_on(self, request):
        return self._paused(request)

    def blocked_go_on(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self._paused(request)
        assert "data-ra-wave" in html, "floor: the paused run is drawn"
        return html


class TestReadAccountProbeCards(_Cards):
    """test_read_account_probe's lab (its stand-in device at the session seam; nothing opened
    by a preview)."""
    from tests import test_read_account_probe as _rp, test_read_account_probe_op as _rpo
    lab, op = hosted(_rp.lab), hosted(_rpo.op)

    CASES = {
        "probe": ("_read_account_op.html", "Probe {{ p.device }}", r"Probe edge1",
                  "data: inside one of the installation's no-change windows"),
    }

    def _preview(self, request):
        import app as A
        request.getfixturevalue("op")
        return _text(A.app.test_client().get(
            "/v2/credentials/profiles/read-account/probe?network=net&device=edge1"))

    def drawn_probe(self, request):
        return self._preview(request)

    def blocked_probe(self, request, monkeypatch):
        from tests.test_read_account_probe_op import NO_CHANGE_NOW, WINDOWS
        op = request.getfixturevalue("op")
        monkeypatch.setattr("modules.change_windows.windows", lambda: list(WINDOWS))
        monkeypatch.setattr(op["P"], "no_change_now", NO_CHANGE_NOW)
        html = self._preview(request)
        assert "data-ra-probe-now" in html, "floor: the refusal now is drawn"
        return html


class TestReadAccountCarryCards(_Cards):
    """test_read_account_replace's world (two devices holding the read-only account, a new
    password waiting; each device's rotation and its intent stand-ins, nothing sent)."""
    from tests import test_read_account_replace as _rr
    world, client = hosted(_rr.world), hosted(_rr.client)

    CASES = {
        "carry": ("_read_account_op.html", "{% if p.devices %}Carry it to {{ p.devices | "
                  "length }} device{{ '' if p.devices | length == 1 else 's' }}{% else %}Make "
                  "it current{% endif %}", r"Carry it to 2 devices",
                  "data: a device's line cannot be read"),
    }

    def _preview(self, request):
        client = request.getfixturevalue("client")
        self._rr._pend()
        _job, r = self._rr._through(client, f"{self._rr.BASE}/carry/preview",
                                    {"name": "default"})
        return _text(r)

    def drawn_carry(self, request):
        return self._preview(request)

    def blocked_carry(self, request, monkeypatch):
        world = request.getfixturevalue("world")
        world["plans"]["edge2"] = {"ok": False, "error": "no 'username mercury-ro' line in the "
                                                        "capture"}
        html = self._preview(request)
        assert "edge2 (Default): no 'username mercury-ro' line" in html_mod.unescape(html), (
            "floor: the refused plan is drawn")
        return html


# ── NetBox's Import, Remove and Stop tracking, on test_netbox_v2's networks ─

class TestNetBoxCards(_Cards):
    from tests import test_settings_v2 as _st, test_netbox_v2 as _nv
    from tests import test_free_held_address as _fh
    from tests import test_netbox_status as _ns
    from tests import test_netbox_management as _nm
    from tests import test_plan_an_address as _pa
    from tests import test_plan_a_device as _pd
    networks, nb, tracked = hosted(_st.networks), hosted(_nv.nb), hosted(_nv.tracked)
    retired_v4 = hosted(_fh.retired_v4)
    rec = hosted(_ns.rec)
    marked = hosted(_nm.rec)
    planned = hosted(_pa.plan)
    unplanned = hosted(_pd.world)

    CASES = {
        # C1504: Free <address> from <record>…'s own preview, its confirm Free <address>.
        "free": ("_netbox_job.html", "Free {{ job.address }}", r"Free 192\.0\.2\.9", "viewer"),
        # C4422: Set status…'s own preview, its confirm Set status.
        "status": ("_netbox_job.html", "Set status", r"Set status", "viewer"),
        # C2617: Set management…'s own preview, its confirm Set management.
        "management": ("_netbox_job.html", "Set management", r"Set management", "viewer"),
        # C1634: Plan this address…'s own preview, its confirm Plan this address.
        "address": ("_netbox_job.html", "Plan this address", r"Plan this address", "viewer"),
        # C2527: Preview this device…'s own preview, its confirm Plan <device>.
        "device": ("_netbox_job.html", "Plan {{ job.device }}", r"Plan edge9", "viewer"),
        "import": ("_netbox_job.html", "{{ 'Remove' if op == 'remove' else 'Import' }}",
                   r"Import", "viewer"),
        "remove": ("_netbox_job.html", "{{ 'Remove' if op == 'remove' else 'Import' }}",
                   r"Remove", "data: what a prefix's delete takes is not established"),
        "stop_tracking": ("_netbox_job.html", "Stop tracking", r"Stop tracking",
                          "data: Mercury's record holds nothing to forget"),
    }

    def _import(self, request):
        from tests.test_netbox_v2 import _job, _post
        networks = request.getfixturevalue("networks")
        request.getfixturevalue("nb")
        _r, card = _post(networks, "/v2/netbox/preview", {"operation": "import",
                                                          "list": "Branch"})
        return networks, _job(card)

    def drawn_import(self, request):
        networks, job = self._import(request)
        return _text(networks["client"].get(f"/v2/netbox/job/{job}"))

    def drawn_free(self, request):
        from tests.test_free_held_address import _free_card
        retired = request.getfixturevalue("retired_v4")
        return _free_card(request.getfixturevalue("networks"), retired)[2]

    def drawn_status(self, request):
        from tests.test_netbox_status import _status_card
        request.getfixturevalue("rec")
        return _status_card(request.getfixturevalue("networks"))[2]

    def drawn_management(self, request):
        from tests.test_netbox_management import _card
        request.getfixturevalue("marked")
        return _card(request.getfixturevalue("networks"))[2]

    def drawn_address(self, request):
        from tests.test_plan_an_address import _asked, _card
        request.getfixturevalue("planned")
        return _card(request.getfixturevalue("networks"), _asked())[2]

    def drawn_device(self, request):
        from tests.test_plan_a_device import ASKED, _job
        request.getfixturevalue("unplanned")
        return _job(request.getfixturevalue("networks"), ASKED)[2]

    def blocked_device(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self.drawn_device(request)
        assert "create dcim/devices: edge9" in html, "floor: the device preview is drawn"
        return html

    def blocked_address(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self.drawn_address(request)
        assert "none -&gt; 192.0.2.14/30" in html, "floor: the address preview is drawn"
        return html

    def blocked_management(self, request, monkeypatch):
        from tests.test_netbox_management import _card
        request.getfixturevalue("marked")
        as_service(monkeypatch)
        html = _card(request.getfixturevalue("networks"))[2]
        assert "manage -&gt; observe" in html, "floor: the management preview is drawn"
        return html

    def blocked_status(self, request, monkeypatch):
        from tests.test_netbox_status import _status_card
        request.getfixturevalue("rec")
        as_service(monkeypatch)
        html = _status_card(request.getfixturevalue("networks"))[2]
        assert "status active -&gt; offline" in html, "floor: the status preview is drawn"
        return html

    def blocked_free(self, request, monkeypatch):
        from tests.test_free_held_address import _free_card
        retired = request.getfixturevalue("retired_v4")
        as_service(monkeypatch)
        html = _free_card(request.getfixturevalue("networks"), retired)[2]
        assert "clears primary_ip4, primary_ip6" in html, "floor: the free's preview is drawn"
        return html

    def blocked_import(self, request, monkeypatch):
        networks, job = self._import(request)
        as_service(monkeypatch)
        html = _text(networks["client"].get(f"/v2/netbox/job/{job}"))
        assert "create dcim/devices r9" in html, "floor: the import's preview is drawn"
        return html

    def drawn_remove(self, request):
        from tests.test_netbox_v2 import _remove_card
        request.getfixturevalue("tracked")
        return _remove_card(request.getfixturevalue("networks"))[1]

    def blocked_remove(self, request, monkeypatch):
        from modules import netbox_guard as guard
        from tests.test_netbox_v2 import _remove_card
        tracked = request.getfixturevalue("tracked")
        tag = [{"slug": guard.MANAGED_TAG_SLUG, "name": guard.MANAGED_TAG}]
        pfx = tracked["fake"].seed("ipam/prefixes", {"prefix": "192.0.2.0/24",
                                                     "name": "192.0.2.0/24", "tags": tag})
        guard.record_created("Branch", "ipam/prefixes", pfx["id"], "192.0.2.0/24")
        html = _remove_card(request.getfixturevalue("networks"))[1]
        assert "Remove is not offered" in html, "floor: the refusal names its comparison"
        return html

    def drawn_stop_tracking(self, request):
        from tests.test_netbox_v2 import _forget_card
        request.getfixturevalue("tracked")
        return _forget_card(request.getfixturevalue("networks"))[1]

    def blocked_stop_tracking(self, request, monkeypatch):
        from modules import netbox_guard as guard
        from tests.test_netbox_v2 import _forget_card
        request.getfixturevalue("tracked")
        guard.forget_created("Branch")
        html = _forget_card(request.getfixturevalue("networks"))[1]
        assert "there is nothing to forget" in html, "floor: the empty record is said"
        return html


# ── Update and Stop waiting, on test_update_when_ci_passes' store ───────────

class TestUpdateCards(_Cards):
    from tests import test_update_when_ci_passes as _uw
    store = hosted(_uw.store)

    CASES = {
        "update": ("_update.html", "Update to {{ f.target[:10] or '?' }}{{ ' when CI passes' if "
                   "p.waitable else '' }}", r"Update to b{10}",
                   "data: the checkout has local changes"),
        "stop_waiting": ("_update.html", "Stop waiting", r"Stop waiting", "viewer"),
    }

    def _panel(self, request, monkeypatch, **kw):
        """The panel with `update_op.plan` given test_update_when_ci_passes' values (`_kw`)."""
        import app as A
        from modules import update_op
        from tests.test_update_when_ci_passes import VERIFIED, _kw
        request.getfixturevalue("store")
        real = update_op.plan
        monkeypatch.setattr(update_op, "plan", lambda **_k: real(**_kw(ci=VERIFIED, **kw)))
        return _text(A.app.test_client().get("/v2/update/panel"))

    def drawn_update(self, request):
        return self._panel(request, request.getfixturevalue("monkeypatch"))

    def blocked_update(self, request, monkeypatch):
        html = self._panel(request, monkeypatch, checkout_changes=["M app.py"])
        assert 'id="update-why-not"' in html, "floor: the reason it cannot update is drawn"
        return html

    def drawn_stop_waiting(self, request):
        return self._panel(request, request.getfixturevalue("monkeypatch"))

    def blocked_stop_waiting(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self._panel(request, monkeypatch)
        assert 'id="update-stop-waiting"' in html, "floor: the control is drawn (disabled)"
        return html


class TestUpdateReturnCards(_Cards):
    """Return to the release before (C2523), on test_update_return's two releases."""
    from tests import test_update_return as _ur
    released, page = hosted(_ur.released), hosted(_ur.page)

    CASES = {"update_return": ("_update_return.html", "Return to {{ f.target[:10] or '?' }}",
                               r"Return to [0-9a-f]{10}", "data: the checkout has local changes")}

    def _card(self, request):
        request.getfixturevalue("reader_stores_in_tmp")
        html = _text(request.getfixturevalue("page")["client"].get("/update/return"))
        assert 'id="update-return-confirm"' in html, "floor: the card is the preview"
        return html

    def drawn_update_return(self, request):
        return self._card(request)

    def blocked_update_return(self, request, monkeypatch):
        work = request.getfixturevalue("released")["work"]
        (work / "modules" / "settings_schema.py").write_text("SCHEMA_VERSION = 1\n# edited\n")
        html = self._card(request)
        assert 'id="update-return-why-not"' in html, "floor: the reason it cannot is drawn"
        return html


# ── It is done, on test_host_steps' record ──────────────────────────────────

class TestHostStepCards(_Cards):
    from tests import test_host_steps as _hs
    store = hosted(_hs.store)

    CASES = {
        "step_done": ("_update.html", "It is done", r"It is done",
                      "data: the step is one the tool checks itself"),
        # A host step declined with a reason (the operator, 2026-11-11): offered on every owed
        # step, so its block is the viewer's.
        "step_decline": ("_update.html", "Decline the step", r"Decline the step",
                         "viewer: a verified service, not a person"),
    }

    def _panel(self, request, monkeypatch, body):
        """test_host_steps' running release (`_log`), its After step owed."""
        import app as A
        from modules import host_steps
        from routes import health
        from tests.test_host_steps import _log
        request.getfixturevalue("store")
        text = _log(("b" * 40, body))
        monkeypatch.setattr(host_steps, "_log", lambda root, rng, limit, run=None: text)
        monkeypatch.setattr(health, "_COMMIT", "b" * 40)
        return _text(A.app.test_client().get("/v2/update/panel"))

    def drawn_step_done(self, request):
        return self._panel(request, request.getfixturevalue("monkeypatch"),
                           "x\n\nHost-Step-After: tell the team\n")

    def blocked_step_done(self, request, monkeypatch):
        from modules import host_steps
        monkeypatch.setitem(host_steps.CHECKS, "topology-renderer",
                            lambda root: {"state": "not_done", "detail": "absent"})
        html = self._panel(request, monkeypatch, "x\n\nHost-Step-After: [topology-renderer] "
                           "install the renderer as a symlink and restart it\n")
        assert 'id="update-owed-steps"' in html and "checked: absent" in html, \
            "floor: the owed step is drawn with its check's answer"
        return html

    def drawn_step_decline(self, request):
        return self.drawn_step_done(request)

    def blocked_step_decline(self, request, monkeypatch):
        as_service(monkeypatch)
        html = self._panel(request, monkeypatch, "x\n\nHost-Step-After: tell the team\n")
        assert 'id="update-owed-steps"' in html and "Decline this step…" in html, \
            "floor: the owed step and its decline are drawn (disabled)"
        return html


# ── Settings: a group's and a network's switch, networks, the source, platforms ─

class TestSettingsCards(_Cards):
    from tests import test_settings_v2 as _st, test_network_source_v2 as _ns
    from tests import test_installation_settings as _is
    networks, netbox = hosted(_st.networks), hosted(_ns.netbox)
    netbox_branch = hosted(_is.netbox_branch)

    CASES = {
        "group_switch": ("_settings_switch.html", "{% if p.to == 'inherit' %}Inherit Default's "
                         "{{ p.label }} for {{ list_name }}{% if p.removed %} and remove its own "
                         "{{ p.removed | length }}{% endif %}{% elif p.to == 'own' %}Save "
                         "{{ p.label }} for {{ list_name }}{% else %}Declare {{ p.label }} not "
                         "applicable{% if p.removed %} and remove its {{ p.removed | length }} "
                         "value{{ '' if p.removed | length == 1 else 's' }}{% endif %}{% endif %}",
                         r"Inherit Default's Grafana for Branch and remove its own \d+",
                         "viewer"),
        "mode_switch": ("_settings_mode.html", "{% if p.to == 'standalone' %}Make {{ list_name }} "
                        "standalone{% if p.unconfigured %}: {{ p.unconfigured | length }} group"
                        "{{ '' if p.unconfigured | length == 1 else 's' }} become{{ 's' if "
                        "p.unconfigured | length == 1 }} not configured{% endif %}{% else %}"
                        "Inherit from Default{% if p.picked %}: picks up {{ p.picked | length }} "
                        "group{{ '' if p.picked | length == 1 else 's' }}{% endif %}{% endif %}",
                        r"Make Lab-3 standalone: 2 groups become not configured", "viewer"),
        "network_create": ("_network_create.html", "Create {{ pv.name }}", r"Create Site East",
                           "data: the name is taken"),
        "network_delete": ("_network_delete.html", "Delete {{ pv.name }}", r"Delete Branch",
                           "viewer"),
        "network_source": ("_network_source.html", "Save the source", r"Save the source",
                           "viewer"),
        "platforms": ("_install_platforms_preview.html", "Save{% if e.changes %} and refresh the "
                      "NetBox lists{% endif %}", r"Save and refresh the NetBox lists", "viewer"),
    }

    def _get(self, request, path):
        return _text(request.getfixturevalue("networks")["client"].get(path))

    def _post(self, request, path, data=None):
        return _text(request.getfixturevalue("networks")["client"].post(
            path, data=data or {}, headers={"HX-Request": "true"}))

    def drawn_group_switch(self, request):
        return self._get(request, "/v2/settings/network/Branch/group/grafana/switch?to=inherit")

    def blocked_group_switch(self, request, monkeypatch):
        request.getfixturevalue("networks")
        as_service(monkeypatch)
        html = self._get(request, "/v2/settings/network/Branch/group/grafana/switch?to=inherit")
        assert "It would pick up" in html, "floor: the preview is drawn"
        return html

    def drawn_mode_switch(self, request):
        return self._get(request, "/v2/settings/network/Lab-3/mode?to=standalone")

    def blocked_mode_switch(self, request, monkeypatch):
        request.getfixturevalue("networks")
        as_service(monkeypatch)
        html = self._get(request, "/v2/settings/network/Lab-3/mode?to=standalone")
        assert 'id="settings-mode-op"' in html and "requires a person" in html, \
            "floor: the preview is drawn, refusing the viewer"
        return html

    def drawn_network_create(self, request):
        return self._post(request, "/v2/settings/networks/new/preview", {"name": "Site East"})

    def blocked_network_create(self, request, monkeypatch):
        html = self._post(request, "/v2/settings/networks/new/preview", {"name": "Branch"})
        assert "Branch" in html and 'name="fingerprint"' not in html, \
            "floor: the taken name's preview is drawn, unbound"
        return html

    def drawn_network_delete(self, request):
        return self._post(request, "/v2/settings/network/Branch/delete/preview")

    def blocked_network_delete(self, request, monkeypatch):
        request.getfixturevalue("networks")
        as_service(monkeypatch)
        html = self._post(request, "/v2/settings/network/Branch/delete/preview")
        assert 'name="fingerprint"' in html, "floor: the preview is drawn, bound"
        return html

    def drawn_network_source(self, request):
        from tests.test_network_source_v2 import TO_NETBOX
        request.getfixturevalue("netbox")
        return self._post(request, "/v2/settings/network/Branch/source/preview", TO_NETBOX)

    def blocked_network_source(self, request, monkeypatch):
        from tests.test_network_source_v2 import TO_NETBOX
        request.getfixturevalue("netbox")
        as_service(monkeypatch)
        html = self._post(request, "/v2/settings/network/Branch/source/preview", TO_NETBOX)
        assert 'name="fingerprint"' in html, "floor: the preview is drawn, bound"
        return html

    def drawn_platforms(self, request):
        from tests.test_installation_settings import _platform_form
        request.getfixturevalue("netbox_branch")
        return self._post(request, "/v2/settings/installation/platforms/preview",
                          _platform_form(driver=["cisco_ios", "cisco_ios"]))

    def blocked_platforms(self, request, monkeypatch):
        from tests.test_installation_settings import _platform_form
        request.getfixturevalue("netbox_branch")
        as_service(monkeypatch)
        html = self._post(request, "/v2/settings/installation/platforms/preview",
                          _platform_form(driver=["cisco_ios", "cisco_ios"]))
        assert "requires a person" in html, "floor: the preview is refused to a service"
        return html


# ── Records stores, on test_records_receipts' real records database ─────────

@pytest.mark.real_receipts_path   # as tests/test_records_receipts.py: the move reads every
class TestRecordsStoreCards(_Cards):   # network's file where receipts keep it, not the redirect
    from tests import test_settings_v2 as _st, test_records_receipts as _rr
    networks, pg, app_db = hosted(_st.networks), hosted(_rr.pg, "class"), hosted(_rr.app_db)

    CASES = {
        "records_stores": ("_records_stores.html", "{% if back %}Move back{% elif total %}Move "
                           "{{ total }} {{ pv.unit or 'line' }}{{ '' if total == 1 else 's' }}"
                           "{% else %}Switch to the database (no {{ pv.unit or 'line' }}s to "
                           "copy){% endif %}", r"Move 6 lines", "viewer"),
    }

    def _preview(self, request):
        n = request.getfixturevalue("app_db")
        return _text(n["client"].post("/v2/settings/installation/records/stores/move/preview",
                                      headers={"HX-Request": "true"}))

    def drawn_records_stores(self, request):
        return self._preview(request)

    def blocked_records_stores(self, request, monkeypatch):
        request.getfixturevalue("app_db")
        as_service(monkeypatch)
        html = self._preview(request)
        assert "Move deploy receipts to the records database" in html, "floor: the preview"
        return html


# ── The Alpine confirms: the break-glass export, IP SLA's two, the heartbeat's ─

class TestBreakglassCards(_Cards):
    from tests import test_breakglass_export as _be, test_credentials_v2 as _cv
    lab, page = hosted(_be.lab), hosted(_cv.page)

    CASES = {
        "export": ("_breakglass_export.html", "The passphrase needs 12 characters or more",
                   r"The passphrase needs 12 characters or more", "viewer"),
    }
    #: Drawn disabled until its passphrase fields enable it (Alpine): drawn is the property.
    MATCH = {"export": "drawn"}

    def _card(self, request):
        from tests.test_breakglass_export import LIST
        return _text(request.getfixturevalue("page")["client"].get(
            f"/v2/credentials?list={LIST}&open=export"))

    def drawn_export(self, request):
        return self._card(request)

    def blocked_export(self, request, monkeypatch):
        request.getfixturevalue("page")
        as_service(monkeypatch)
        html = self._card(request)
        assert 'id="bg-export"' in html and "Not available:" in html, "floor: the refusal"
        return html


class TestIpSlaCards(_Cards):
    from tests import test_ip_sla_policy as _ip
    lab = hosted(_ip.lab)

    CASES = {
        "policy": ("ip_sla.html", "{{ 'Change the policy' if policy.words else "
                   "'Set the policy' }}", r"Set the policy",
                   "data: the network has no monitoring profile"),
        "probes": ("ip_sla.html", "Commit the ticked probes to intent, then preview sending them",
                   r"Commit the ticked probes to intent, then preview sending them",
                   "data: no policy chosen, so nothing is suggested"),
        "retunes": ("ip_sla.html", "Commit the ticked frequencies to intent, then preview "
                    "sending them",
                    r"Commit the ticked frequencies to intent, then preview sending them",
                    "data: no policy chosen, so no probe is off its frequency"),
    }

    def drawn_retunes(self, request):
        """C1491: the lab's r2 runs `ip sla 1` every 10 s; with the policy at 60 s it is
        proposed back."""
        from tests.test_ip_sla_policy import _page, _policy
        lab = request.getfixturevalue("lab")
        assert _policy(lab).status_code == 200
        return _page(lab)[1]

    def blocked_retunes(self, request, monkeypatch):
        from tests.test_ip_sla_policy import _page
        html = _page(request.getfixturevalue("lab"))[1]
        assert "Choose a policy above" in html, "floor: no policy, so nothing is proposed"
        return html

    def drawn_policy(self, request):
        from tests.test_ip_sla_policy import _page
        return _page(request.getfixturevalue("lab"))[1]

    def blocked_policy(self, request, monkeypatch):
        """The profile removed in a commit, as a network that never proposed one holds none."""
        import subprocess
        from modules.nsot.profile import PROFILE_REL
        from tests.test_ip_sla_policy import _page
        lab = request.getfixturevalue("lab")
        for args in (["rm", "-q", PROFILE_REL],
                     ["-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-q",
                      "-m", "profile: removed for the test"]):
            assert subprocess.run(["git", "-C", lab["repo"], *args],
                                  capture_output=True).returncode == 0
        html = _page(lab)[1]
        assert "has no monitoring profile yet" in html, "floor: the page says so"
        return html

    def drawn_probes(self, request):
        from tests.test_ip_sla_policy import _page, _policy
        lab = request.getfixturevalue("lab")
        assert _policy(lab).status_code == 200
        return _page(lab)[1]

    def blocked_probes(self, request, monkeypatch):
        from tests.test_ip_sla_policy import _page
        html = _page(request.getfixturevalue("lab"))[1]
        assert "Choose a policy above" in html, "floor: the page asks for a policy"
        return html


class TestHeartbeatCards(_Cards):
    from tests import test_heartbeat_remeasure as _hb
    lab = hosted(_hb.lab)

    CASES = {
        "heartbeat": ("heartbeat.html", "Write the ticked windows",
                      r"Write the ticked windows", "data: every window is current"),
    }

    def _page(self, request):
        """The page as the heartbeat-plan reader's held plan draws it (C3166): the real reader
        runs first, into the test's own store, as its schedule would."""
        import app as A
        request.getfixturevalue("reader_stores_in_tmp")
        self._hb._held()
        return _text(A.app.test_client().get("/v2/monitoring/heartbeat"))

    def drawn_heartbeat(self, request):
        request.getfixturevalue("lab")
        return self._page(request)

    def blocked_heartbeat(self, request, monkeypatch):
        lab = request.getfixturevalue("lab")
        monkeypatch.setattr(lab["H"], "expected_devices", lambda: ({"s3"}, []))
        html = self._page(request)
        assert "nothing needs writing" in html, "floor: the page says nothing needs writing"
        return html


# ── out-of-band ZTP (O6b) on test_console_ztp_v2's world, and a console server's re-key (C1560)

class TestConsoleCards(_Cards):
    from tests import test_console_servers_v2 as _cs, test_console_ztp_v2 as _cz
    world, cs_lab = hosted(_cz.world), hosted(_cs.lab)

    CASES = {
        "survey": ("_console_ztp.html", "{{ ('Survey ' ~ (p.device or who) ~ \"'s console\") "
                   "if survey else ('Kick-start ' ~ (p.device or who)) }}",
                   r"Survey edge1's console", "viewer"),
        "kickstart": ("_console_ztp.html", "{{ ('Survey ' ~ (p.device or who) ~ \"'s console\") "
                      "if survey else ('Kick-start ' ~ (p.device or who)) }}",
                      r"Kick-start edge1", "viewer"),
        "rekey_console": ("_console_server_op.html", "Keep the new key for {{ p.host }}",
                          r"Keep the new key for 127\.0\.0\.1", "data: the host answers with "
                                                                 "the key Mercury holds"),
    }

    @staticmethod
    def _client():
        import app as A
        return A.app.test_client()

    def _survey(self, request):
        w = request.getfixturevalue("world")
        html = _text(self._client().post(
            f"/v2/onboard/console/{w.dev['id']}/survey/preview",
            data={"list_name": self._cz.LIST, "step": "survey", "profile": "cisco_ios_switch"}))
        assert 'name="hash"' in html, "floor: the survey's confirm form is drawn"
        return html

    def drawn_survey(self, request):
        return self._survey(request)

    def blocked_survey(self, request, monkeypatch):
        as_service(monkeypatch)
        return self._survey(request)

    def _kick(self, request, monkeypatch):
        from tests.test_console_session import PNP
        from tests.test_console_ztp import blank_answers
        w = request.getfixturevalue("world")
        w.survey(greeting=PNP, answers=blank_answers())
        monkeypatch.setattr("routes.console_ztp_v2._onboarded", lambda l, h: "")
        html = _text(self._client().post(
            f"/v2/onboard/console/{w.dev['id']}/kickstart/preview",
            data={"list_name": self._cz.LIST, "step": "kickstart",
                  "param_interface": "GigabitEthernet0/1", "param_vlan": "10"}))
        assert 'name="hash"' in html, "floor: the kick-start's confirm form is drawn"
        return html

    def drawn_kickstart(self, request):
        mp = pytest.MonkeyPatch()
        try:
            return self._kick(request, mp)
        finally:
            mp.undo()

    def blocked_kickstart(self, request, monkeypatch):
        as_service(monkeypatch)
        return self._kick(request, monkeypatch)

    def _rekey(self, request, monkeypatch, same: bool):
        import paramiko

        from modules import host_keys
        from modules.nsot import console_servers
        lab = request.getfixturevalue("cs_lab")
        pid = lab.ports[0]["id"]
        assert console_servers.set_port(pid, {
            "driver": "command_bridge", "host": "127.0.0.1", "ssh_port": 2222,
            "container": "edge-a", "credential_ref": "console-bridge"}, actor="t")["ok"]
        held, now = (paramiko.RSAKey.generate(1024) for _ in range(2))
        host_keys.check("127.0.0.1", held, owner="t", port=2222)
        presented = host_keys.offered(held if same else now)
        monkeypatch.setattr("modules.connection.read_host_key",
                            lambda h, port=22, owner="", timeout=None: dict(presented))
        return _text(self._client().post(
            f"/v2/settings/installation/console-servers/port/{pid}/rekey/preview"))

    def drawn_rekey_console(self, request):
        mp = pytest.MonkeyPatch()
        try:
            return self._rekey(request, mp, same=False)
        finally:
            mp.undo()

    def blocked_rekey_console(self, request, monkeypatch):
        html = self._rekey(request, monkeypatch, same=True)
        assert "answers with the key Mercury holds" in html, "floor: the preview refuses"
        return html


class TestOobOnboardCard(_Cards):
    """The one-decision out-of-band onboarding's ONE button, on test_oob_onboard_v2's world."""
    from tests import test_oob_onboard_v2 as _ov
    world = hosted(_ov.world)

    CASES = {
        "oob": ("_oob_onboard.html", "Onboard {{ who }} through its console",
                r"Onboard edge1 through its console", "viewer"),
    }

    def _review(self, request):
        import app as A
        request.getfixturevalue("world")
        html = _text(A.app.test_client().post("/v2/onboard/preview", data=self._ov.ADD))
        assert 'name="hash"' in html, "floor: the review's confirm form is drawn"
        return html

    def drawn_oob(self, request):
        return self._review(request)

    def blocked_oob(self, request, monkeypatch):
        as_service(monkeypatch)
        return self._review(request)


# ── every site of the population has its cases ──────────────────────────────

#: Sites no case above can draw from a real preview, each with why. Only shrinks (C1225:
#: empty when written; every one of the 51 sites, 52 controls, is drawn above).
# ── SDN (PHASE8_PLAN 17.1 S8 to S10, S16): Flows' editor openers, on test_sdn_v2's lab ───────

class TestSdnFlowsCards(_Cards):
    """SDN › Flows on tests/test_sdn_v2.py's lab (Ryu 4.34's captured table through the real
    driver and the SDN reader, Mercury's meter flow recorded): Add flow… on the switch, Edit…
    on Mercury's flow and Remove… on each flow, each opening the editor (a confirm-gated
    control); blocked: a verified service, whom `may` refuses, draws each disabled."""
    from tests import test_sdn_connections as _sc, test_sdn_v2 as _sv
    networks, lab = hosted(_sc.networks), hosted(_sv.lab)

    CASES = {
        "add": ("_sdn_view.html", "Add flow…", r"Add flow…", "viewer"),
        "edit": ("_sdn_view.html", "Edit…", r"Edit…", "viewer"),
        "remove": ("_sdn_view.html", "Remove…", r"Remove…", "viewer"),
        # C2018: a response the switch lost before its hard timeout, put back by a person.
        "reapply": ("_sdn_view.html", "Re-apply…", r"Re-apply…", "viewer"),
    }

    def _flows(self, request):
        from tests.test_sdn_v2 import store_read
        lab = request.getfixturevalue("lab")
        store_read()
        html = _text(lab["client"].get("/v2/sdn/flows?list=Default&own=show"))
        assert "0000000000000001" in html and "installed as expected" in html, \
            "floor: the switch and Mercury's flow are drawn"
        return html

    def drawn_add(self, request):
        return self._flows(request)

    def blocked_add(self, request, monkeypatch):
        as_service(monkeypatch)
        return self._flows(request)

    drawn_edit = drawn_remove = drawn_add
    blocked_edit = blocked_remove = blocked_add

    def _lost(self, request):
        """The board shot's lost response (tests/test_board_shots.py, sdn-flows-lost): a drop
        of 192.0.2.1 recorded two minutes ago for 600 s and absent from the captured table, as
        after the switch's restart, read again by the SDN reader."""
        import time

        from modules.sdn import flow_intent as F
        from tests.test_sdn_v2 import store_read
        lab = request.getfixturevalue("lab")
        F.record_installed("Default", connection="lab-controller", flow={
            "dpid": 1, "table_id": 0, "priority": 300, "cookie": F.mercury_cookie(0x77),
            "idle_timeout": 0, "hard_timeout": 600, "actions": [],
            "match": {"eth_type": 0x0800, "ipv4_src": "192.0.2.1"}}, actor="op@example.com",
            response={"kind": "response", "action": "drop_source", "risk": "low",
                      "operation": "sdnop-cb", "detection": {"source": "192.0.2.1"}},
            at=time.time() - 120)
        store_read()
        html = _text(lab["client"].get("/v2/sdn/flows?list=Default&own=show"))
        assert "Not in force" in html, "floor: the lost response is drawn"
        return html

    def drawn_reapply(self, request):
        return self._lost(request)

    def blocked_reapply(self, request, monkeypatch):
        as_service(monkeypatch)
        return self._lost(request)


# ── SDN › Switches (Lab 9 Objective 2, C2902; board lab9-sdn artboard A) ──────────────────────

class TestSdnSwitchesCards(_Cards):
    """SDN › Switches on tests/test_sdn_switches_v2.py's lab (the lab's NSOT export committed,
    the Arista answered by its masked capture through the real session guard): Configure from
    NetBox…'s preview of a switch on a confirmed template, and Confirm against a capture…'s
    preview; blocked: a verified service, whom `may` refuses, draws each disabled, and a switch on
    a draft template is previewed as not sent, with no Configure."""
    from tests import test_openflow_vendor as _ov, test_sdn_switches_v2 as _sw
    netmiko_fake, net, tab = hosted(_ov.netmiko_fake), hosted(_ov.net), hosted(_sw.tab)

    CASES = {
        "configure": ("_sdn_of_config.html",
                      "Configure {{ d.plans | length }} switch{{ 'es' if d.plans | length != 1 }}",
                      r"Configure 1 switch", "viewer"),
        "template": ("_sdn_of_template.html", "Confirm {{ d.template }}", r"Confirm arista_eos",
                     "viewer"),
    }

    def _configure(self, request, confirmed=True):
        from tests import test_openflow_vendor as ov
        tab = request.getfixturevalue("tab")
        if confirmed:
            ov._confirm(request.getfixturevalue("monkeypatch"), "arista-sw1", "arista_eos")
        ov.SwitchConn.at["192.0.2.2"] = ov.Switch("arista-sw1.txt", running="hostname x\n")
        from tests.test_sdn_switches_v2 import _through
        html = _text(_through(tab["client"], "/v2/sdn/switches/configure/preview",
                              data={"list": ov.LIST, "device": "arista-sw1"}))
        assert "arista-sw1 · Arista EOS" in html or "Not sent" in html, "floor: the preview"
        return html

    def drawn_configure(self, request):
        return self._configure(request)

    def blocked_configure(self, request, monkeypatch):
        html = self._configure(request, confirmed=False)
        assert "is a draft" in html, "floor: the switch on a draft template, not sent"
        return html

    def _template(self, request):
        from tests import test_openflow_vendor as ov
        from tests.test_sdn_switches_v2 import TestTheTemplatesCard
        tab = request.getfixturevalue("tab")
        name = TestTheTemplatesCard()._capture(request.getfixturevalue("monkeypatch"))
        html = _text(tab["client"].post("/v2/sdn/switches/template/preview", data={
            "list": ov.LIST, "template": "arista_eos", "capture": name}))
        assert "Confirm arista_eos against a capture" in html, "floor: the template's preview"
        return html

    def drawn_template(self, request):
        return self._template(request)

    def blocked_template(self, request, monkeypatch):
        as_service(monkeypatch)
        return self._template(request)


# ── Board H's Self-healing tab (H9): resuming the kill switch ─────────────────────────────────

class TestHealCards(_Cards):
    """Settings · <network> › Self-healing on tests/test_heal_tab_v2.py's store: self-healing
    stopped everywhere, Resume self-healing… previewed (each network's mode once resumed), its
    confirm Resume self-healing everywhere; blocked: a verified service, whom `may` refuses,
    draws it disabled."""
    from tests import test_heal_tab_v2 as _ht
    networks = hosted(_ht.networks)

    CASES = {"resume": ("_heal_resume.html", "Resume self-healing everywhere",
                        r"Resume self-healing everywhere", "viewer")}

    def _resume(self, request):
        from modules.heal import policy as H
        n = request.getfixturevalue("networks")
        H.stop(actor="op@example.com", actor_verified="access", why="a drill")
        html = _text(n["client"].post("/v2/settings/installation/heal/resume/preview"
                                      "?list_name=Default", headers={"HX-Request": "true"}))
        assert "Each network, as it will be once resumed" in html, "floor: the resume card"
        return html

    def drawn_resume(self, request):
        return self._resume(request)

    def blocked_resume(self, request, monkeypatch):
        as_service(monkeypatch)
        return self._resume(request)


# ── Board H's artboard E (H9): a self-healing proposal's card on Needs attention ──────────────

class TestHealProposalCards(_Cards):
    """On tests/test_heal_propose.py's lab: a real proposal on edge-b made by the real decision
    (R8's changed router-id), its card read by the real route; its reset measured by the test
    record, Approve and run on edge-b is pressable. Blocked: on the shipped record with its
    IOS-XE reset taken back out no reset is measured, so the proposal itself refuses and Approve
    is drawn disabled saying why."""
    from tests import test_heal_decide as _hd, test_heal_propose as _hp
    from tests import test_sdn_connections as _sc
    networks, lab, measured = hosted(_sc.networks), hosted(_hd.lab), hosted(_hp.measured)
    unmeasured = hosted(_hp.unmeasured)

    CASES = {"approve": ("_heal_proposal.html", "Approve and run on {{ host }}",
                         r"Approve and run on edge-b",
                         "data: the reset is not measured, so the proposal refuses")}

    def _card(self, request, monkeypatch):
        import app as A
        from tests.test_heal_propose import R8, FakeApproved, proposed
        request.getfixturevalue("lab")
        monkeypatch.setattr("modules.heal.propose.Sources", lambda net: FakeApproved(R8))
        d = proposed()
        html = _text(A.app.test_client().get(f"/v2/network/Default/heal/proposal/{d['id']}",
                                             headers={"HX-Request": "true"}))
        assert 'name="hash"' in html, "floor: the proposal's card is drawn"
        return html

    def drawn_approve(self, request):
        request.getfixturevalue("measured")
        return self._card(request, request.getfixturevalue("monkeypatch"))

    def blocked_approve(self, request, monkeypatch):
        request.getfixturevalue("unmeasured")
        html = self._card(request, monkeypatch)
        assert "is not measured" in html, "floor: the unmeasured reset's refusal"
        return html


# ── SDN: the editor's Preview, the operation card's Send, a response's Preview ────────────────

class TestSdnOperationCards(_Cards):
    """On tests/test_sdn_ops_v2.py's lab (the real connection and Ryu driver over
    `tests.sdn_fakes.FakeRyu` seeded with Ryu's captured table): the editor's form (Preview the
    flow), the operation card drawn from the real plan (Send 1 request to lab-controller), and a
    response awaiting a person on Responses (Preview the drop traffic from the source…).
    Blocked: the form and the response by a verified service (`may` refuses); the card by its
    own preview refusing (a match without the field it needs draws the refusal, no Send)."""
    from tests import test_sdn_connections as _sc, test_sdn_ops_v2 as _so
    networks, lab = hosted(_sc.networks), hosted(_so.lab)

    CASES = {
        "form": ("_sdn_flow_form.html", "Preview the {{ 'removal' if f.do in ('remove', "
                 "'remove_meter') else ('change' if f.do == 'edit' else 'flow') }}",
                 r"Preview the flow", "viewer"),
        "send": ("_sdn_op.html", "Send {{ d.count }} request{{ 's' if d.count != 1 }} to "
                 "{{ d.connection }}", r"Send 1 request to lab-controller",
                 "data: the match lacks the field its prerequisite needs (tcp_dst without "
                 "ip_proto 6)"),
        "response": ("_sdn_responses.html", "Preview the {{ r.label | lower }}…",
                     r"Preview the drop traffic from the source…", "viewer"),
        # C2313's condition: a watched large-packet stream's Rate-limit this source…, drawn
        # from the real watching row; blocked by the network's response policy forbidding the
        # flood rule's rate limit (the rule the stream is checked as).
        "watch_propose": ("_sdn_responses.html", "Rate-limit this source…",
                          r"Rate-limit this source…",
                          "data: the network's response policy allows the flood rule no rate "
                          "limit"),
        # Lab 9 A: Watch its ports… on a watched High packet rate (and on a flood incident of
        # one source, the same control), drawn from the real watching row; blocked by a row
        # naming no one source address.
        "tripwire": ("_sdn_responses.html", "Watch its ports…", r"Watch its ports…",
                     "data: the watched row names no one source address"),
        # The policy's other action for the rule (the operator, 2026-11-20): the scan's drop
        # proposed, its rate limit beside it; blocked by a verified service, as the
        # proposal's own Preview is.
        "choice": ("_sdn_responses.html", "Preview the {{ c.label | lower }} instead…",
                   r"Preview the rate-limit the source instead…", "viewer"),
    }
    FORM = "/v2/sdn/flow/form?list=Default&do=add&connection=lab-controller&dpid=0000000000000001"
    ADD = {"list": "Default", "do": "add", "connection": "lab-controller",
           "dpid": "0000000000000001", "priority": "250", "hard_timeout": "60",
           "match": "eth_type=0x0800, ipv4_src=198.51.100.9", "actions": "drop"}

    def drawn_form(self, request):
        html = _text(request.getfixturevalue("lab")["client"].get(self.FORM))
        assert "Add a flow" in html, "floor: the editor is drawn"
        return html

    def blocked_form(self, request, monkeypatch):
        as_service(monkeypatch)
        return self.drawn_form(request)

    def drawn_send(self, request):
        r = request.getfixturevalue("lab")["client"].post("/v2/sdn/flow/preview", data=self.ADD)
        assert r.status_code == 200, "floor: the plan was made"
        return _text(r)

    def blocked_send(self, request, monkeypatch):
        html = _text(request.getfixturevalue("lab")["client"].post(
            "/v2/sdn/flow/preview", data=dict(self.ADD, match="eth_type=0x0800, tcp_dst=22")))
        assert "tcp_dst needs ip_proto 6" in html_mod.unescape(html), \
            "floor: the refusal is drawn"
        return html

    def _responses(self, request):
        from modules.sdn import loop as LP
        lab = request.getfixturevalue("lab")
        LP.propose("Default", {
            "key": "k-cb", "rule": "scan", "title": "SDN scan", "network": "Default",
            "connection": "lab-controller", "dpid": 1, "dpid_hex": "0000000000000001",
            "source": "192.0.2.1", "targets": ["192.0.2.2"], "confidence": "high",
            "words": "192.0.2.1 reached 25 distinct destination ports"}, "drop_source", "low",
            why="HITL")
        html = _text(lab["client"].get("/v2/sdn/responses?list=Default"))
        assert "1 awaiting approval" in html, "floor: the response awaiting a person is drawn"
        return html

    def drawn_response(self, request):
        return self._responses(request)

    def blocked_response(self, request, monkeypatch):
        as_service(monkeypatch)
        return self._responses(request)

    def _watching(self, request):
        """The Lab 8 walk's first flood on s1 port 2, a large-packet stream under C2313's rule
        (tests/test_sdn_source_from_topology.py's `walk_flood`), watched on Default."""
        from modules.sdn import loop as LP
        from tests.test_sdn_source_from_topology import stored, walk_flood
        lab = request.getfixturevalue("lab")
        d, _c, _s = walk_flood("walk-flood-1-s1", stored())
        assert d["basis"] == "large_packets", "floor: a large-packet stream"
        LP.watch("Default", dict(d, network="Default", connection="lab-controller"),
                 {"key": "high_rate|192.0.2.2", "rule": "high_rate", "source": "192.0.2.2",
                  "window_s": 30, "window_setting": "sdn_flood_window_seconds",
                  "window_words": "within 30 s", "seen_also": []})
        html = _text(lab["client"].get("/v2/sdn/responses?list=Default"))
        assert "1 watching" in html, "floor: the watching row is drawn"
        return html

    def drawn_watch_propose(self, request):
        return self._watching(request)

    def blocked_watch_propose(self, request, monkeypatch):
        from modules.sdn import closed_loop as CL
        request.getfixturevalue("lab")
        CL.save_policy("Default", {"scan": ["drop_source"], "flood": ["drop_source"],
                                   "unauthorised_flow": ["remove_flow"]},
                       actor="op@example.com", actor_verified="access")
        html = self._watching(request)
        assert "outside Default&#39;s response policy for flood" in html, \
            "floor: the refusal is drawn"
        return html

    def _rate(self, request, source):
        """The Lab 8 walk's High packet rate walk-fp-6 (a rate on s1 port 2, the scan rule's
        fallback), its source edited to *source*, watched on Default."""
        from modules.sdn import loop as LP
        from tests.test_sdn_high_rate import walk
        lab = request.getfixturevalue("lab")
        d = walk("walk-fp-6")
        assert (d["rule"], d["basis"]) == ("high_rate", "rate"), "floor: a rate"
        LP.watch("Default", dict(d, network="Default", connection="lab-controller",
                                 source=source),
                 {"key": f"high_rate|{source}", "rule": "high_rate", "source": source or "",
                  "window_s": 30, "window_setting": "sdn_flood_window_seconds",
                  "window_words": "within 30 s", "seen_also": []})
        html = _text(lab["client"].get("/v2/sdn/responses?list=Default"))
        assert "1 watching" in html, "floor: the watching row is drawn"
        return html

    def drawn_choice(self, request):
        return self._responses(request)

    def blocked_choice(self, request, monkeypatch):
        as_service(monkeypatch)
        return self._responses(request)

    def drawn_tripwire(self, request):
        return self._rate(request, "198.51.100.11")

    def blocked_tripwire(self, request, monkeypatch):
        html = self._rate(request, None)
        assert "the row names no one source address to watch" in html, \
            "floor: the refusal is drawn"
        return html


class TestCommittedPolicyCards(_Cards):
    """SDN › Policies' Committed policies (C1913) on tests/test_sdn_policies_v2.py's world: one
    policy committed through the routes, its switch read without one of its flows: Put back…
    and Withdraw…. Both blocked for a verified service (`may` refuses)."""
    from tests import (test_sdn_connections as _sc, test_sdn_policies_v2 as _pv,
                       test_sdn_policy_intent as _pi)
    networks, lab, ui = hosted(_sc.networks), hosted(_pi.lab), hosted(_pv.ui)

    CASES = {
        "put_back": ("_sdn_policies.html", "Put back…", r"Put back…", "viewer"),
        "withdraw": ("_sdn_policies.html", "Withdraw…", r"Withdraw…", "viewer"),
    }

    def _tab(self, request, as_viewer=None):
        from tests import test_sdn_policy_standing as PS
        ui, mp = request.getfixturevalue("ui"), request.getfixturevalue("monkeypatch")
        pol = PS.commit(ui, "allow", "h1", "web-1", "tcp", 80)
        PS.stored(mp, PS.missing(pol))
        if as_viewer:
            as_viewer(mp)
        html = _text(ui.client.get(f"/v2/sdn/policies?list={PS.NET}"))
        assert "Not in force" in html, "floor: the policy is drawn with what is missing"
        return html

    def drawn_put_back(self, request):
        return self._tab(request)

    def blocked_put_back(self, request, monkeypatch):
        return self._tab(request, as_service)

    def drawn_withdraw(self, request):
        return self._tab(request)

    def blocked_withdraw(self, request, monkeypatch):
        return self._tab(request, as_service)


class TestControllerAppDeployCards(_Cards):
    """SDN › Apps (P6, C2677; board controller-app-deploy) on tests/test_sdn_apps_v2.py's world
    (the real routes, plan, post-check and receipt store; `deploy_op.Sources` faked at its seam):
    the plan's confirm drawn from the real preview. Blocked: the plan refused (the controller's
    reads unreadable) draws no confirm. The tab's preview controls (Preview deploying…, the
    redeploy's preview, Preview a rollback…) post to the preview, a reveal since it reads the
    controller host as the person (C2765), so they are not confirm controls."""
    from tests import test_sdn_apps_v2 as _sa, test_sdn_connections as _sc
    networks, apps = hosted(_sc.networks), hosted(_sa.apps)

    CASES = {
        "deploy": ("_sdn_app_deploy.html",
                   "{% if d.cw.redeploy %}Redeploy the same set{% else %}Deploy {{ d.cw.what }}"
                   "{% endif %} and restart {{ d.controller }}{{ d.cw.tail }}",
                   r"Deploy of_versions 1\.0\.0 and restart ctl, with no rollback, expecting "
                   r"sw-b \(2\) to reconnect",
                   "data: the controller's unit and app folder cannot be read, so the plan is "
                   "refused"),
    }

    def drawn_deploy(self, request):
        from tests.test_sdn_apps_v2 import preview
        html = _text(preview(request.getfixturevalue("apps")["client"]))
        assert "The set, in load order" in html, "floor: the plan is drawn"
        return html

    def blocked_deploy(self, request, monkeypatch):
        from tests.test_sdn_apps_v2 import preview
        a = request.getfixturevalue("apps")
        a["src"].host_reads = lambda n, c: {"state": "ok", "show": "User=root\n", "ls": "",
                                            "cat": "", "at": "2026-11-08T05:00:00Z",
                                            "error": ""}
        html = _text(preview(a["client"]))
        assert "refused before anything was staged" in html, "floor: the refusal is drawn"
        return html


class TestAppPublishCards(_Cards):
    """SDN › Apps › an app's Review and publish… (C2854; board app-publish) on
    tests/test_app_publish.py's world (the real registry and routes; the harness's test run
    faked at its seam): the confirm drawn from the real preview after a passing run. Blocked:
    no test run at the version's hash, so the confirm is drawn disabled with its reason."""
    from tests import test_app_publish as _ap, test_coderepo as _cr
    lab, code, world = hosted(_cr.lab), hosted(_cr.code), hosted(_ap.world)

    CASES = {
        "publish": ("_sdn_app_publish.html", "Publish {{ p.version }}", r"Publish 1\.0\.0",
                    "data: its tests have not been run at this hash"),
    }

    @staticmethod
    def _preview():
        import app as A
        from tests.test_app_publish import _form
        return _text(A.app.test_client().post("/v2/sdn/apps/version/publish/preview",
                                              data=_form()))

    def drawn_publish(self, request):
        from tests.test_app_publish import _tested
        request.getfixturevalue("world")
        _tested()
        html = self._preview()
        assert "Publish of_versions 1.0.0" in html, "floor: the preview is drawn"
        return html

    def blocked_publish(self, request, monkeypatch):
        request.getfixturevalue("world")
        html = self._preview()
        assert "its tests have not been run at this hash" in html, "floor: the reason is drawn"
        return html


class TestAppDraftCards(_Cards):
    """SDN › Apps, Add an app as a Draft… (the operator's decision of 2026-11-10; board
    authoring-from-words F) on tests/test_draft_write.py's world (a real bare code repository
    and the real routes): the confirm drawn from the real preview of an uploaded folder.
    Blocked: the folder is already in the repository, so the preview is a refusal with no
    confirm."""
    from tests import test_coderepo as _cr, test_draft_write as _dw
    lab, code, bare, world = hosted(_cr.lab), hosted(_cr.code), hosted(_dw.bare), \
        hosted(_dw.world)

    CASES = {
        "add": ("_sdn_app_draft.html", "Add {{ d.name }} as a Draft", r"Add dhcp_watch as a Draft",
                "data: apps/of_versions/ is already in the code repository"),
    }

    @staticmethod
    def _preview(files=None, top="dhcp_watch"):
        import app as A
        from tests.test_draft_write import upload
        return _text(upload(A.app.test_client(), files, top))

    def drawn_add(self, request):
        request.getfixturevalue("world")
        html = self._preview()
        assert "Add dhcp_watch 0.1.0 as a Draft" in html, "floor: the preview is drawn"
        return html

    def blocked_add(self, request, monkeypatch):
        from tests.test_draft_write import draft
        request.getfixturevalue("world")
        html = self._preview(draft("of_versions", "2.0.0"), "of_versions")
        assert "apps/of_versions/ already exists" in html, "floor: the refusal is drawn"
        return html


class TestDhcpSteeringCards(_Cards):
    """SDN › Apps' DHCP steering card (C2904; board lab9-sdn B) on tests/test_dhcp_steer_v2.py's
    world (the Lab 9 export with its router and hosts, five switches on a fake Ryu through a
    saved connection, the real routes): each confirm drawn from its real preview. Blocked: the
    export holds no Service ``dhcp`` (steer); nothing is recorded (remove)."""
    from tests import test_dhcp_steer as _ds, test_dhcp_steer_v2 as _dv
    from tests import test_sdn_connections as _sc
    networks, netbox_list = hosted(_sc.networks), hosted(_ds.netbox_list)
    lab, ui = hosted(_ds.lab), hosted(_dv.ui)

    CASES = {
        "steer": ("_sdn_dhcp.html", "Steer DHCP on {{ n_sw | counted('switch', 'switches') }}",
                  r"Steer DHCP on 5 switches", "data: the export holds no Service dhcp"),
        "remove": ("_sdn_dhcp.html", "Remove {{ s.flows | counted('steering flow') }}"
                   "{% if s.closing %} and close {{ s.closing | length }} record{{ 's' if "
                   "s.closing | length != 1 }}{% endif %}",
                   r"Remove 9 steering flows", "data: no steering flow is recorded"),
    }

    @staticmethod
    def _steer(ui):
        from tests.test_dhcp_steer_v2 import confirm_form
        html = _text(ui.client.post("/v2/sdn/dhcp/preview", data={"list": "Default",
                                                                  "scope": "all"}))
        return html, confirm_form

    def drawn_steer(self, request):
        html, _form = self._steer(request.getfixturevalue("ui"))
        assert "Steer DHCP on 5 switches: 9 requests" in html, "floor: the preview is drawn"
        return html

    def blocked_steer(self, request, monkeypatch):
        from tests.test_dhcp_steer import export_of, lab9_dhcp_records
        ui = request.getfixturevalue("ui")
        records = lab9_dhcp_records()
        records["services"] = [s for s in records["services"] if s["name"] != "dhcp"]
        ui.held["doc"] = export_of(records)
        html, _form = self._steer(ui)
        assert "holds no NetBox Service named" in html, "floor: the refusal is drawn"
        return html

    def drawn_remove(self, request):
        ui = request.getfixturevalue("ui")
        html, form = self._steer(ui)
        assert ui.client.post("/v2/sdn/dhcp/confirm", data=form(html)).status_code == 200
        html = _text(ui.client.post("/v2/sdn/dhcp/remove/preview", data={"list": "Default"}))
        assert "Remove DHCP steering: 9 flows on 5 switches" in html, "floor: the preview"
        return html

    def blocked_remove(self, request, monkeypatch):
        ui = request.getfixturevalue("ui")
        html = _text(ui.client.post("/v2/sdn/dhcp/remove/preview", data={"list": "Default"}))
        assert "no DHCP steering flow recorded" in html, "floor: the refusal is drawn"
        return html


class TestNsotExportCards(_Cards):
    """SDN › Apps' NSOT export card (C2777; board nsot-export) on tests/test_nsot_export_op.py's
    world (the real routes and operation; NetBox's GETs served by a fake client): the preview's
    confirm drawn from the real preview. Blocked: NetBox reads as the committed export, so the
    preview changes nothing and draws no confirm."""
    from tests import test_nsot_export_op as _eo, test_sdn_connections as _sc
    networks, lab = hosted(_sc.networks), hosted(_eo.lab)

    CASES = {
        "commit": ("_sdn_export.html", "Commit the export", r"Commit the export",
                   "data: NetBox reads as the committed export, so its preview changes nothing"),
    }

    @staticmethod
    def _preview():
        import app as A
        from tests.test_nsot_export_op import _answer
        # C2860: the preview answers busy at once; its card is read by its job's id.
        return _text(_answer(A.app.test_client(), "/v2/sdn/export/preview",
                             {"list": "Default"}))

    def drawn_commit(self, request):
        request.getfixturevalue("lab")
        html = self._preview()
        assert "Commit Default's NSOT export from NetBox" in html, "floor: the preview is drawn"
        return html

    def blocked_commit(self, request, monkeypatch):
        from modules.nsot import export_op
        request.getfixturevalue("lab")
        p = export_op.preview("Default")
        export_op.apply("Default", p["hash"], actor="op@example.invalid",
                        actor_verified="access-assertion")
        html = self._preview()
        assert "nothing to commit" in html, "floor: the preview that changes nothing is drawn"
        return html


class TestHostsFoundCards(_Cards):
    """SDN › Apps' Hosts found card (C2973) on tests/test_hosts_op.py's world (a fake NetBox, one
    host seen, or one that moved), each confirm drawn from the real preview. Blocked: the host's
    address is another device's in NetBox, so none is offered; the moved host is back where
    NetBox has it, so there is no cable to move."""
    from tests import test_hosts_op as _ho, test_sdn_connections as _sc
    networks, world = hosted(_sc.networks), hosted(_ho.world)

    CASES = {
        "add": ("_sdn_hosts.html", "{% if h.move %}Update its cable{% else %}Add "
                "{{ many(h.chosen, 'host') }} to NetBox{% endif %}", r"Add 1 host to NetBox",
                "data: the host's address is another device's in NetBox, so none is offered"),
        "move": ("_sdn_hosts.html", "{% if h.move %}Update its cable{% else %}Add "
                 "{{ many(h.chosen, 'host') }} to NetBox{% endif %}", r"Update its cable",
                 "data: the host is seen on the port NetBox has, so no cable moves"),
    }

    @staticmethod
    def _preview(mac=""):
        import app as A
        # The world runs the job's thread in the press, so its answer is the landed card.
        return _text(A.app.test_client().post("/v2/sdn/hosts/preview",
                                              data={"list": "Default", "mac": mac}))

    def _known(self, request):
        """The one host seen, added to NetBox."""
        w = request.getfixturevalue("world")
        self._ho.confirm(self._ho.preview()[0])
        return w

    def drawn_add(self, request):
        request.getfixturevalue("world")
        html = self._preview()
        assert "host-020000000009" in html, "floor: the preview is drawn"
        return html

    def blocked_add(self, request, monkeypatch):
        nb = request.getfixturevalue("world")["nb"]
        nb.seed("ipam/ip-addresses", {
            "id": 70, "address": "192.0.2.50/24", "assigned_object_type": "dcim.interface",
            "assigned_object_id": 104, "assigned_object": {
                "id": 104, "name": "GigabitEthernet1/0/4", "device": {"name": "edge1"}}})
        html = self._preview()
        assert "No host is left to add" in html, "floor: the preview that offers none"
        return html

    def drawn_move(self, request):
        self._known(request)["endpoints"] = [self._ho.seen(port="GigabitEthernet1/0/5")]
        html = self._preview(self._ho.MAC)
        assert "cable moves from" in html, "floor: the moved host's preview"
        return html

    def blocked_move(self, request, monkeypatch):
        self._known(request)
        html = self._preview(self._ho.MAC)
        assert "not on another port" in html, "floor: the refusal is drawn"
        return html


# ── Needs attention: a lost telemetry stream's Re-subscribe card (C2838) ──────────────────────

class TestResubscribeCards(_Cards):
    """On tests/test_heal_resubscribe.py's lab (r2's real configuration on a box, its real
    intent), the card read by the real route from the real plan. Re-subscribe r2's telemetry
    (101, 102) is pressable; blocked: a subscription intent does not declare, so the plan
    refuses and the card draws no button. Re-add the receiver for 101 is drawn once a real run,
    pressed through the real confirm route, left the receiver removed; blocked: intent no
    longer holds that subscription's receiver, so the re-add's plan refuses and the card says
    why where the button was."""
    from tests import test_heal_resubscribe as _hr, test_sdn_connections as _sc
    # The operation these cases draw, whose sources `_world` replaces.
    import modules.heal.resubscribe as _op  # noqa: F401
    networks, lab = hosted(_sc.networks), hosted(_hr.lab)

    CASES = {
        "resubscribe": ("_resubscribe.html",
                        "Re-subscribe {{ c.host }}'s telemetry ({{ names }})",
                        r"Re-subscribe r2's telemetry \(101, 102\)",
                        "data: intent declares no such subscription, so the plan refuses"),
        "readd": ("_resubscribe.html", "Re-add the receiver for {{ x.sub }}",
                  r"Re-add the receiver for 101",
                  "data: intent no longer holds the receiver, so the re-add's plan refuses"),
        # C3078: the collector step's confirm, from the real plan with the REAL close helper's
        # dry run over its real `ss` captures; blocked: the collector holds no session.
        "collector": ("_resubscribe.html",
                      "Close the collector's stale session for {{ c.host }}, then re-subscribe "
                      "({{ names }})",
                      r"Close the collector's stale session for r2, then re-subscribe "
                      r"\(101, 102\)",
                      "data: the collector holds no session from r2, so the step's plan "
                      "refuses"),
    }
    BASE = "/v2/device/r2/resubscribe"
    HX = {"HX-Request": "true"}

    def _world(self, request, src):
        """The real app's client on the lab, the operation's sources *src*, a started run made
        in the request's thread."""
        import app as A
        request.getfixturevalue("lab")
        mp = request.getfixturevalue("monkeypatch")
        state = {"src": src}
        mp.setattr("modules.heal.resubscribe.Sources", lambda net, **kw: state["src"])
        mp.setattr("modules.nsot.capture_job.start",
                   lambda lst, label, actor, work, **kw: (work("j-1"), "j-1")[1])
        return A.app.test_client(), state

    def _card(self, client, subs):
        return _text(client.get(f"{self.BASE}?list=Default&subs={subs}", headers=self.HX))

    def _left_removed(self, request):
        """A run whose re-add never lands (the box drops both attempts), pressed through the
        real confirm route: subscription 101's receiver is left removed."""
        from tests.test_heal_resubscribe import REASON, Box, Src
        box = Box(readd_fails=2)
        client, state = self._world(request, Src(box=box))
        card = self._card(client, "101")
        h = re.search(r'name="hash::101" value="([0-9a-f]+)"', card)
        program = re.search(r'hx-vals=\'\{"program": "([0-9a-f]+)"\}\'', card)
        assert h and program, "floor: the card carries 101's hash and the selection's"
        out = _text(client.post(f"{self.BASE}/confirm?list=Default", headers=self.HX, data={
            "sub": "101", "reason": REASON, "subs": "101", "picked": "1",
            "program": program.group(1), "previewed": "101", "hash::101": h.group(1)}))
        assert "receiver for 101 is removed" in html_mod.unescape(out), "floor: left removed"
        return client, state, box

    def drawn_resubscribe(self, request):
        from tests.test_heal_resubscribe import Src
        client, _state = self._world(request, Src())
        html = self._card(client, "101,102")
        assert "Afterwards:" in html, "floor: the plan's card is drawn"
        return html

    def blocked_resubscribe(self, request, monkeypatch):
        from tests.test_heal_resubscribe import Src
        client, _state = self._world(request, Src())
        html = self._card(client, "103")
        assert "Re-subscribe is not offered:" in html, "floor: the refused plan is drawn"
        return html

    def _collector_card(self, request, **src):
        from tests.test_heal_resubscribe import CloseSrc, helper_world
        _m, close = helper_world(request.getfixturevalue("tmp_path"))
        client, _state = self._world(request, CloseSrc(close, **src))
        return _text(client.get(f"{self.BASE}?list=Default&subs=101,102&collector=1",
                                headers=self.HX))

    def drawn_collector(self, request):
        html = self._collector_card(request)
        assert "First:" in html and "dry run: would close" in html, (
            "floor: the step's plan is drawn with the session its dry run named")
        return html

    def blocked_collector(self, request, monkeypatch):
        html = self._collector_card(request, before=None)
        assert "The collector step is not offered:" in html, (
            "floor: the step's refused plan is drawn")
        return html

    def drawn_readd(self, request):
        client, _state, _box = self._left_removed(request)
        html = self._card(client, "101")
        assert "r2's receiver for 101 is removed." in html_mod.unescape(html), (
            "floor: the removed receiver leads the card")
        return html

    def blocked_readd(self, request, monkeypatch):
        from tests.test_heal_resubscribe import Src
        client, state, box = self._left_removed(request)

        def no_receiver(intents):
            for s in intents["r2"]["telemetry"]:
                s["settings"] = [x for x in s["settings"] if not x.startswith("receiver ")]
        state["src"] = Src(box=box, intent_edit=no_receiver)
        html = self._card(client, "101")
        assert "Re-add the receiver is not offered:" in html, (
            "floor: the re-add's refused plan is drawn")
        return html


class TestPlanCards(_Cards):
    """The plan engine's card (routes/plans_v2.py), on tests/test_plan_engine.py's Kea (the
    lab's real Kea answers, tests/fixtures/kea/): the reservation plan's real preview, the
    reservation's own, draws Approve the plan on Default: <title>; blocked: the network uses
    another network's Kea, so the reservation's own owner check refuses the plan and the card
    draws why and no button."""
    from tests import test_dhcp_reservations as _dr, test_plan_engine as _pe
    from tests import test_sdn_connections as _sc
    networks, kea_dir, kea = hosted(_sc.networks), hosted(_dr.kea_dir), hosted(_pe.kea)

    CASES = {
        "plan": ("_plan_card.html", "Approve the plan on {{ c.list }}: {{ P.title }}",
                 r"Approve the plan on Default: Reserve 10\.10\.20\.150 for h5 "
                 r"\(aa:c1:ab:5d:20:9e\)",
                 "data: the network uses another network's Kea, so the plan refuses"),
    }

    def _card(self, request):
        import json as _json

        import app as A
        from tests.test_plan_engine import RES
        request.getfixturevalue("kea")
        return _text(A.app.test_client().get("/v2/plans/preview", query_string={
            "list": "Default", "plan": "dhcp-reservation", "params": _json.dumps(RES)},
            headers={"HX-Request": "true"}))

    def drawn_plan(self, request):
        html = self._card(request)
        assert "The plan is bound to" in html, "floor: the plan's real preview is drawn"
        return html

    def blocked_plan(self, request, monkeypatch):
        request.getfixturevalue("kea")
        monkeypatch.setattr("modules.list_settings.kea_owner", lambda ln: ("Core", "set"))
        html = self._card(request)
        # C4386: the refused card leads with its plain reason when it has one, "This plan is
        # not offered" otherwise; both carry the card's refused mark.
        assert "data-plan-refused" in html, "floor: the refused plan is drawn"
        return html


class TestSavedPlansCards(_Cards):
    """Gate 1b's saved plans on an incident's card (routes/saved_plans_v2.py), on
    tests/test_saved_plans_v2.py's incident: a recovery that passed its own verify draws both
    saves; a saved script this problem matches, Promote; a waiting shape, Approve. Blocked: a
    viewer without the right sees each drawn disabled with why (a save), or no script and no
    shape is waiting (Promote, Approve)."""
    from tests import test_saved_plans as _sp, test_saved_plans_v2 as _spv
    store, card = hosted(_sp.store), hosted(_spv.card)
    SHAPE = "interface {interface} > description {description}"

    CASES = {
        # Board R5's simple card (approved 2026-11-15): the offer's one Save (Automatic:
        # saving a verified fix is the approval, 6b91dc45).
        "script": ("_saved_plans_saves.html", "Save", r"Save",
                   "data: the viewer lacks self-healing rights"),
        "action": ("_saved_plans_saves.html", "Save as a reusable action",
                   r"Save as a reusable action", "data: the viewer is no admin"),
        # The scripts list's Promote is gone from this card (C4301 to C4304, the operator,
        # 2026-11-27: "Merge the 'Saved fixes for this problem' box into this list ... Promote
        # moves into its row"): its Make this fix automatic? is the incident card's row's,
        # pressed through the section's `press` (tests/test_fix_choice.py,
        # `TestMakeThisFixAutomatic`).
        # Board R5's screen 5b: once this incident's fix is saved in Dry run (Customize's
        # choice), the card's one line opens Promote in place.
        "promote_saved": ("_saved_plans_saves.html", "Promote {{ SV.script.name }}",
                          r"Promote BPDU guard recovery",
                          "data: the viewer lacks self-healing rights"),
        "shape": ("_line_shapes.html", "Approve the shape", r"Approve the shape",
                  "data: no shape waits on an admin"),
        "run": ("_saved_actions_device.html", "Run {{ p.title }}",
                r"Run Bounce r2 GigabitEthernet0/2", "data: the AI's identity is acting"),
    }
    device = hosted(_spv.device)

    def _device(self, request):
        c = request.getfixturevalue("device")
        return _text(c["client"].get(
            "/v2/saved-plans/device/r2/actions?list=Lab&key=action-bounce-interface"
            "&interface=GigabitEthernet0/2"))

    def drawn_run(self, request):
        html = self._device(request)
        assert "Bound to h-bounce" in html, "floor: the runner's preview is drawn"
        return html

    def blocked_run(self, request, monkeypatch):
        from modules import identity
        with identity.as_ai("assistant"):
            html = self._device(request)
        assert 'data-refused="run"' in html, "floor: the refusal is drawn beside it"
        return html

    def _get(self, request):
        c = request.getfixturevalue("card")
        return c, _text(c["client"].get(f"/v2/saved-plans/{self._spv.INC}/card?list=Lab"))

    def drawn_script(self, request):
        html = self._get(request)[1]
        assert "ran and passed its own verify" in html, "floor: the verified run is drawn"
        return html

    def blocked_script(self, request, monkeypatch):
        c = request.getfixturevalue("card")
        c["rights"]["self_healing"] = ["other@example.invalid"]
        html = self._get(request)[1]
        assert 'data-refused="script"' in html, "floor: the refusal is drawn beside it"
        return html

    def drawn_action(self, request):
        return self.drawn_script(request)

    def blocked_action(self, request, monkeypatch):
        c = request.getfixturevalue("card")
        c["rights"]["admin"] = ["other@example.invalid"]
        html = self._get(request)[1]
        assert 'data-refused="action"' in html, "floor: the refusal is drawn beside it"
        return html

    def blocked_promote(self, request, monkeypatch):
        html = self._get(request)[1]
        assert "ran and passed its own verify" in html, "floor: the card is drawn"
        return html

    def drawn_shape(self, request):
        from modules.nsot import command_policy
        request.getfixturevalue("card")
        assert command_policy.propose("Lab", "cisco_ios", self.SHAPE, by="ai:fixit",
                                      why="a clumsy fix")["ok"]
        html = self._get(request)[1]
        assert "Line shapes waiting on an admin" in html, "floor: the shape is drawn"
        return html

    def blocked_shape(self, request, monkeypatch):
        return self.blocked_promote(request, monkeypatch)

    def _saved_dry_run(self, request):
        """The card after its own Save, in Dry run (Customize's choice: a plain Save is
        Automatic, with no Promote, 6b91dc45), pressed as the card's form sends it."""
        c, html = self._get(request)
        # Its port role kept (C4306: a match on any port is never promoted, so draws no
        # Promote…).
        r = c["client"].post(f"/v2/saved-plans/{self._spv.INC}/save-script?list=Lab",
                             data={"name": "BPDU guard recovery", "keep_cause": "1",
                                   "keep_port_role": "1",
                                   "dry_run": "1", "drawn": self._spv.drawn_of(html),
                                   "runs_on": self._spv.runs_on_of(
                                       c["client"], self._spv.INC, "Lab", keep_cause="1",
                                       keep_port_role="1", dry_run="1")},
                             headers={"HX-Request": "true"})
        assert r.status_code == 200, "floor: the save in Dry run is kept"
        return c

    def drawn_promote_saved(self, request):
        self._saved_dry_run(request)
        html = self._get(request)[1]
        assert 'data-saved="script"' in html, "floor: the saved line is drawn"
        # The saved line's own Promote, not the scripts list's (`promote`'s case), whose button
        # draws the same words on the same card.
        line = re.search(r'<div class="menu simple-promote".*?</div>', html, re.S)
        assert line, "floor: the saved line's Promote… is drawn"
        return line.group(0)

    def blocked_promote_saved(self, request, monkeypatch):
        c = self._saved_dry_run(request)
        c["rights"]["self_healing"] = ["other@example.invalid"]
        html = self._get(request)[1]
        assert 'data-saved="script"' in html and 'data-refused="script"' in html, \
            "floor: the saved line is drawn, the refusal beside Promote"
        return html


class TestFixPageCards(_Cards):
    """A saved fix's own page (C3849 pieces 3 and 4, routes/fixes_v2.py), on
    tests/test_saved_plans_v2.py's incident: its verified recovery on s1 saved in Dry run as
    the incident card saves it (`saved_plans.save_script`), s1's committed intent the host's
    own (tests/fixtures/committed/s1.yml), the runner's preview stood in at its seam as that
    module's `device` fixture stands it in. Its How it runs draws Set Automatic (its version's
    verified run, the save's own) and Delete…; Run… on a chosen port draws Run on <port>;
    Edit… draws Save. Blocked: a viewer without the right each takes sees each disabled."""
    from tests import test_saved_plans as _sp, test_saved_plans_v2 as _spv
    store, card = hosted(_sp.store), hosted(_spv.card)
    KEY = "fix-bpdu-guard-recovery"

    CASES = {
        "automatic": ("_fix_how.html", "Set Automatic", r"Set Automatic",
                      "data: the viewer lacks self-healing rights"),
        "delete": ("_fix_how.html",
                   "{{ 'Restore this fix' if restoring else 'Delete this fix' }}",
                   r"Delete this fix", "data: the viewer lacks self-healing rights"),
        # C4385: Set Dry run and Set Manual only, one press each; the fix here is in Dry run,
        # so Manual only is the one offered.
        "mode": ("_fix_how.html", "Set {{ m.words }}", r"Set Manual only",
                 "data: the viewer lacks self-healing rights"),
        # C3849: the fix is its own network's, so sharing it is the one offered.
        "share": ("_fix_how.html",
                  "{% if share.shared %}Stop sharing{% else %}Share with every network{% endif %}",
                  r"Share with every network", "data: the viewer lacks admin rights"),
        "run": ("_fix_run.html", "Run on {{ where }}", r"Run on s1 Gi1/0",
                "data: the AI's identity is acting"),
        "save": ("_fix_form.html", "{{ c.save }}", r"Save",
                 "data: the viewer lacks self-healing rights"),
    }

    def _fix(self, request, monkeypatch):
        import yaml

        from modules.nsot import command_plan as CP
        from modules.nsot import saved_plans as S
        c = request.getfixturevalue("card")
        with open(os.path.join(ROOT, "tests", "fixtures", "committed", "s1.yml"),
                  encoding="utf-8") as fh:
            s1 = yaml.safe_load(fh)
        monkeypatch.setattr("modules.neighbours.committed_intents_of",
                            lambda name: ({"s1": s1}, ""))
        monkeypatch.setattr(CP, "preview", lambda network, key, values, **kw: {
            "ok": True, "hash": "h-recover", "title": f"Recover s1 {values.get('interface')}",
            "refusals": [], "drawn": {"program": [f"interface {values.get('interface')}",
                                                  " shutdown", " no shutdown"],
                                      "preconditions": [], "verify": [
                                          {"name": "The port reads connected"}]}})
        S.save_script("Lab", run_id=c["run"](), name="BPDU guard recovery",
                      match=self._sp.MATCH, fills=self._sp.FILLS, dry_run=True, **self._sp.WHO)
        return c

    def _page(self, c):
        return _text(c["client"].get(f"/v2/fixes/{self.KEY}?list=Lab"))

    def drawn_automatic(self, request):
        c = self._fix(request, request.getfixturevalue("monkeypatch"))
        html = self._page(c)
        assert "Version 1 verified on run" in html, "floor: its version's verified run"
        return html

    def blocked_automatic(self, request, monkeypatch):
        c = self._fix(request, monkeypatch)
        c["rights"]["self_healing"] = ["other@example.invalid"]
        html = self._page(c)
        assert 'data-refused="automatic"' in html, "floor: the refusal is drawn beside it"
        return html

    def drawn_delete(self, request):
        return self.drawn_automatic(request)

    def drawn_mode(self, request):
        html = self.drawn_automatic(request)
        assert 'data-mode-to="manual"' in html and 'data-mode-to="dry_run"' not in html, \
            "floor: the fix is in Dry run, so Manual only is the mode offered"
        return html

    def blocked_mode(self, request, monkeypatch):
        c = self._fix(request, monkeypatch)
        c["rights"]["self_healing"] = ["other@example.invalid"]
        html = self._page(c)
        assert 'data-refused="mode"' in html, "floor: the refusal is drawn beside it"
        return html

    def drawn_share(self, request):
        html = self.drawn_automatic(request)
        assert 'data-share="own"' in html, "floor: the fix is Lab's own, not shared"
        return html

    def blocked_share(self, request, monkeypatch):
        c = self._fix(request, monkeypatch)
        c["rights"]["admin"] = ["other@example.invalid"]
        html = self._page(c)
        assert 'data-refused="share"' in html, "floor: the refusal is drawn beside it"
        return html

    def blocked_delete(self, request, monkeypatch):
        c = self._fix(request, monkeypatch)
        c["rights"]["self_healing"] = ["other@example.invalid"]
        html = self._page(c)
        assert 'data-refused="delete"' in html, "floor: the refusal is drawn beside it"
        return html

    def _run(self, c):
        return _text(c["client"].get(f"/v2/fixes/{self.KEY}/run?list=Lab&port=1",
                                      headers={"HX-Request": "true"}))

    def drawn_run(self, request):
        c = self._fix(request, request.getfixturevalue("monkeypatch"))
        html = self._run(c)
        assert 'data-run-state="choose"' in html, "floor: the runner's preview is drawn"
        return html

    def blocked_run(self, request, monkeypatch):
        # Running a plan is every verified person's (`identity.LISTED_RIGHTS` cannot narrow
        # it); the AI's identity acting is refused it, as the device's saved action's Run is.
        from modules import identity
        c = self._fix(request, monkeypatch)
        with identity.as_ai("assistant"):
            html = self._run(c)
        assert 'data-refused="run"' in html, "floor: the refusal is drawn beside it"
        return html

    @staticmethod
    def _run_button(html):
        found = re.findall(r'<button[^>]*data-op="plans"[^>]*>', html)
        assert len(found) == 1, ("floor: one Run button is drawn", found)
        return found[0]

    def test_c4092_the_ai_s_run_is_refused_by_its_own_right_alone(self, request, monkeypatch):
        """C4092: Run on <port> is refused for the AI by its own right (`_right`, run_plan) and
        by `gate('confirm')` at once; with the gate passing everyone, the right alone still
        disables it and says why beside it."""
        from modules import identity
        c = self._fix(request, monkeypatch)
        monkeypatch.setitem(c["client"].application.jinja_env.globals, "gate",
                            lambda kind: "")
        with identity.as_ai("assistant"):
            html = self._run(c)
        btn = self._run_button(html)
        assert " disabled" in btn and "aria-disabled" not in btn, btn
        assert 'data-refused="run"' in html and "proposes and never approves" in html, html

    def test_c4092_the_ai_s_run_is_refused_by_the_confirm_gate_alone(self, request,
                                                                     monkeypatch):
        """C4092: with the run right passing (`_right` answering ""), `gate('confirm')` alone
        still disables Run on <port> for the AI, its reason drawn on the button."""
        from modules import identity
        c = self._fix(request, monkeypatch)
        monkeypatch.setattr("routes.fixes_v2._right", lambda: "")
        with identity.as_ai("assistant"):
            html = self._run(c)
        btn = self._run_button(html)
        assert 'disabled aria-disabled="true" data-refused="Not available to you' in btn, btn
        assert 'data-refused="run"' not in html, "the right's own refusal is not drawn"

    def _edit(self, c):
        return _text(c["client"].get(f"/v2/fixes/{self.KEY}/edit?list=Lab",
                                      headers={"HX-Request": "true"}))

    def drawn_save(self, request):
        c = self._fix(request, request.getfixturevalue("monkeypatch"))
        html = self._edit(c)
        assert 'id="fix-form-edit"' in html, "floor: the edit form is drawn"
        return html

    def blocked_save(self, request, monkeypatch):
        c = self._fix(request, monkeypatch)
        c["rights"]["self_healing"] = ["other@example.invalid"]
        html = self._edit(c)
        assert 'data-refused="save"' in html, "floor: the refusal is drawn beside it"
        return html


class TestFixitPlanCards(_Cards):
    """An incident's proposal as a plan (C3694; routes/fixit_v2.py's approve), on
    tests/test_fixit_section_v2.py's world (r2's real configuration and intent, a lost-stream
    incident from the incidents store's own writer): a proposal re-subscribing r2's telemetry
    (101, 102), its plan preflighted by the real catalog step, draws Approve on the incident's
    page. Blocked: r2 is held by another operation, so the step's own check refuses at preflight
    and the page says Approve isn't offered, with no button."""
    from tests import test_fixit_section_v2 as _fs, test_heal_resubscribe as _hr
    from tests import test_sdn_connections as _sc
    networks, lab, web = hosted(_sc.networks), hosted(_hr.lab), hosted(_fs.web)

    CASES = {"approve": ("_fixit_section.html", "Approve", r"Approve",
                         "data: r2 is held by another operation, so the step's preflight "
                         "refuses"),
             # C4572: the AI's shorter route beside the plan, its own Approve by its own hash.
             "shorter": ("_fixit_section.html", "Approve the shorter route",
                         r"Approve the shorter route",
                         "data: r2 is held by another operation, so the route's step refuses "
                         "at its preflight")}

    def _card(self, request, shorter=False):
        import app as A
        from modules.fixit import incident as F
        from tests.test_fixit_section_v2 import incident, page, plant
        request.getfixturevalue("web")
        iid = plant()
        plan = F.record_proposal(incident(iid), "person", steps=[
            {"operation": "telemetry-resubscribe", "params": {"subs": ["101", "102"]}}])
        if shorter:
            F.record_proposal(incident(iid), "ai", calls=["call-1"], steps=[
                {"operation": "telemetry-resubscribe", "params": {"subs": ["101"]}}],
                shown={"alternative_of": plan["proposal"],
                       "improvement": {"what": "re-subscribe 101 alone", "saves": "one stream"}})
        r, html = page(A.app.test_client(), iid)
        assert r.status_code == 200 and 'id="inc-fixit"' in html, "floor: the section is drawn"
        return html

    def drawn_shorter(self, request):
        html = self._card(request, shorter=True)
        assert "data-shorter-route" in html, "floor: the route is drawn beside the plan"
        return html

    def blocked_shorter(self, request, monkeypatch):
        request.getfixturevalue("web")
        monkeypatch.setattr("modules.nsot.device_ops.holder",
                            lambda network, device: {"operation": "a deploy",
                                                     "actor": "someone"})
        html = self._card(request, shorter=True)
        assert 'data-refused="shorter"' in html, "floor: the refused route is drawn"
        return html

    def drawn_approve(self, request):
        html = self._card(request)
        assert 'name="hash"' in html, "floor: the plan's hash is carried"
        return html

    def blocked_approve(self, request, monkeypatch):
        request.getfixturevalue("web")
        monkeypatch.setattr("modules.nsot.device_ops.holder",
                            lambda network, device: {"operation": "a deploy",
                                                     "actor": "someone"})
        html = self._card(request)
        assert "Approve isn't offered" in html, "floor: the refused plan is drawn"
        return html


EXCUSED: dict = {}
EXCUSED_CEILING = 0


def _cases():
    """``{(template, label source): [Class.case, ...]}`` from every class of cases."""
    out: dict = {}
    for cls in [v for v in globals().values()
                if isinstance(v, type) and issubclass(v, _Cards) and v is not _Cards]:
        for case, (tpl, src, _label, block) in cls.CASES.items():
            assert block.startswith(("data: ", "viewer")), (cls.__name__, case, block)
            assert callable(getattr(cls, f"drawn_{case}", None)), (cls.__name__, case)
            assert callable(getattr(cls, f"blocked_{case}", None)), (cls.__name__, case)
            out.setdefault((tpl, src), []).append(f"{cls.__name__}.{case}")
    return out


class TestThePopulation:
    def test_the_floor_holds(self):
        sites = population()
        assert len(sites) >= FLOOR, (f"{len(sites)} confirm controls found, the floor is "
                                     f"{FLOOR}: the parse lost its population")

    def test_every_site_has_its_cases_and_every_case_a_site(self):
        sites = {(tpl, src) for tpl, src, _kind in population()}
        cases = _cases()
        missing = sorted(sites - set(cases) - set(EXCUSED))
        assert not missing, ("a confirm control with no case drawing it from a real preview "
                             "(add one to a class above): " + "; ".join(
                                 f"{t}: {s!r}" for t, s in missing))
        stale = sorted(set(cases) - sites)
        assert not stale, ("a case naming a control no template draws (its label or its "
                           "template moved): " + "; ".join(f"{t}: {s!r}" for t, s in stale))
        assert not set(EXCUSED) & set(cases), "an excused site now has a case: remove it"

    def test_the_excused_list_only_shrinks(self):
        assert len(EXCUSED) <= EXCUSED_CEILING
        for key, why in EXCUSED.items():
            assert why and len(why) > 20, (key, "an excuse says why")

    def test_netbox_jobs_one_site_is_two_controls(self):
        """`_netbox_job.html` draws Import and Remove at one site, two previews, and
        `_console_ztp.html` the survey's and the kick-start's at one: 58 controls (52 until
        C1403's Release lease… joined, 53 until C1491's IP SLA frequency commit, 54 until
        C1504's Free <address> on NetBox's job card, 55 until out-of-band ZTP's survey,
        kick-start and a console server's re-key, 2026-10-22; 58 until the one-decision
        out-of-band onboarding's button, 2026-10-23; 59 until feature 7's Commit this draft and
        Commit and plan deploy, 2026-10-26; 61 until SDN's six, 2026-10-27: Flows' Add flow…,
        Edit… and Remove…, the editor's Preview, the operation card's Send and a response's
        Preview; 67 until the intent editor's Commit drawn again by its check, C1693,
        2026-10-27; 68 until feature 7's Commit both devices' intent, C1908,
        2026-10-27; 69 until Flows' Re-apply… on a lost response, C2018, 2026-10-28; 70 until
        the Intent tab's Store the value, C235, 2026-11-01; 71 until board FC's Approve and run
        and Go on, C2283, 2026-11-02; 73 until its Approve and commit: nothing to send, the
        same day; 74 until Bulk intent's own screen, and its Commit the change to N devices'
        intent, retired for Change across the N ticked…, FC phase 2 (f3), C2307; 73 until a
        watched large-packet stream's Rate-limit this source…, C2313, 2026-11-03; 74 until board
        H's Resume self-healing everywhere, H9, the same day; 75 until board H's Approve and run
        on <device>, artboard E, H9, 2026-11-04; 76 until SDN › Apps' four, P6, C2677,
        2026-11-08: an app's Preview deploying <version>…, the plan's Deploy … and restart
        <controller>, the Redeploy the same set and restart <controller>… of a plan that
        changes nothing, and an unknown result's Preview a rollback…; 80 until three of those
        four, the previews, became reveals, C2765, 2026-11-08: they read the controller host as
        the person; 77 until SDN › Apps' Commit the export, C2777, 2026-11-08; 78 until an app
        version's Publish <version>, C2854, 2026-11-09; 79 until SDN › Apps' Add <name> as a
        Draft, the operator's decision of 2026-11-10; 80 until SDN › Switches' Configure N
        switches and Confirm <template>, Lab 9 Objective 2, C2902, 2026-11-10; 82 until SDN ›
        Apps' DHCP steering, its Steer DHCP on N switches and Remove N steering flows, C2904;
        84 until a lost telemetry stream's Re-subscribe <device>'s telemetry (<ids>) and Re-add
        the receiver for <id>, C2838, 2026-11-10; 86 until the Update page's Decline the step on
        an owed host step, the operator, 2026-11-11; 87 until board R's four, 2026-11-13: Add to
        N devices' intent, Deploy the canary, the rollout's Continue the rollout (its Go on and
        a carrier's own confirm until the rollout engine, 2026-11-14) and Probe <device>; 91
        until board R's Update N devices' intent, C3583, 2026-11-14; 92 until the collector
        step's Close the collector's stale session for <device>, then re-subscribe (<ids>), C3078,
        2026-11-14; 93 until the plan engine's Approve the plan on <network>: <title>, 2026-11-14;
        94 until an incident's plan's Approve, C3694, 2026-11-14; 95 until Gate 1b's saved
        plans' four on an incident's card, Save as a self-heal script, Save as a reusable
        action, Promote <script> and Approve the shape, 2026-11-15; 99 until a saved action's
        Run <title> on a device's Overview, 2026-11-15; 100 until G6's Turn on self-healing and
        fix all on guard 6's batch card, 2026-11-15; 101 until that control's route was removed,
        the operator's decision 9, 2026-11-18, C3959; 100 until a fix's page's four, Set
        Automatic, Delete this fix, Run on <port> and Edit's Save, drawn from their previews by
        the fast-lane catch-up, 2026-11-18; 104 until R5's saved line's Promote <script>, the
        same day; 105 until Lab 9 A's Watch its ports…, on a watched High packet rate and a
        flood incident, one site, 2026-11-20, and a response's other actions, each Preview the
        <action> instead…, the same day; both joined here when the Lab 9 kit's hotfix branch
        merged forward onto overnight/gui); 107 until the saved-plans card's scripts list and
        its Promote <script> moved onto the incident card's Fixes for this problem as each
        row's Make this fix automatic? (C4301 to C4304, the operator, 2026-11-27), pressed
        through the section's `press`, outside this population); 106 until a fix's How it
        runs' Set Dry run and Set Manual only, one site, C4385, 2026-11-29; 107 until NetBox's
        job card's Set status, C4422, 2026-12-01; 108 until Restore intent's Restore <device> to
        its intent, C4469's slice 3, 2026-12-06; 109 until Keep device's Keep <device> as it
        runs, C4375, 2026-12-07; 110 until an incident's Approve the shorter route, C4572,
        2026-12-19; 111 until NetBox's job card's Set management, C2617, the same day;
        112 until the Update page's Return to <release>, C2523, the same day; 113 until
        NetBox's job card's Plan this address, C1634, the same day; 114 until its
        Plan <device>, C2527, the same day); 115 until a committed policy's Put back… and
        Withdraw…, C1913, 2026-12-20; 117 until SDN › Apps' Add <N hosts> to NetBox and Update
        its cable, C2973, the same day; 119 until a fix's How it runs' Share with every
        network, C3849, the same day; 120 until the read-only account's Carry it to <N>
        devices, C3427, the same day)."""
        cases = _cases()
        assert sum(len(v) for v in cases.values()) == 121, sum(len(v) for v in cases.values())

    def test_a_planted_control_of_each_kind_is_found_and_a_plain_one_is_not(self):
        planted = """
<form><input type="hidden" name="list" value="x">
<button type="submit"{{ gate('confirm') }}><span class="op-idle">Planted confirm</span></button>
</form>
<form><input type="hidden" name="fingerprint" value="{{ pv.fp }}">
<button type="submit"{{ gate('configure') }}><span class="op-idle">Planted bound</span></button>
</form>
<form><button type="submit"{{ gate('configure') }}><span class="op-idle">Unbound</span></button>
</form>
<div x-data="ipslaPost" data-url="/x"
     data-body='{{ {"fingerprint": p.fp} | tojson }}'>
  <button type="button" x-on:click="post" x-text="label">Planted Alpine</button>
</div>
<div x-data="other"><button type="button" x-on:click="go">Plain Alpine</button></div>
<button type="button" hx-get="/x">Opener…</button>
"""
        found = {src: kind for _t, src, kind in controls("planted.html", planted)}
        assert found == {"Planted confirm": "confirm",
                         "Planted bound": "configure, bound to its preview",
                         "Planted Alpine": "Alpine, posting a preview-bound body"}, found

    def test_the_label_readers_see_a_disabled_button_as_not_pressable(self):
        on = '<button type="submit" class="btn" hx-disabled-elt="this"><span class="op-idle">Go' \
             '</span><span class="op-busy">Going…</span></button>'
        off = on.replace('hx-disabled-elt="this"', 'hx-disabled-elt="this" disabled '
                         'aria-disabled="true" data-refused="Not available to you: x"')
        assert pressable(on, "Go") and not pressable(off, "Go") and drawn(off, "Go")
        assert not pressable(on, "Going…"), "the busy words are not the label"

    def test_a_family_is_every_label_its_source_can_draw(self):
        fam = family("Save {{ s.save | length }} device{{ 's' if s.save | length != 1 }}")
        assert re.fullmatch(fam, "Save 0 devices") and re.fullmatch(fam, "Save 1 device")
        assert not re.fullmatch(fam, "Save the source")
        assert family("{% if a %}Move back{% else %}Move {{ n }} lines{% endif %}") is None
        assert family("{{ c.button or ('Rotate ' ~ c.host) }}") is None
