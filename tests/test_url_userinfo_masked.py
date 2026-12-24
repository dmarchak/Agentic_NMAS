"""C476: a URL's user part (`scheme://user:secret@host`) is masked wherever text is masked.

`redact.redact_text` left `https://<user>:<secret>@<host>` unchanged: its positional rules knew
configuration shapes, and its value rules catch only secrets this installation holds. Measured
on the host the same day (read-only): no stored setting, record, golden, log or git remote
carried such a URL, so nothing had leaked; the rule is for the next one.

One positional rule (`url_userinfo`) now masks the whole user part of any URL carrying a
secret, and the user alone of an http(s)/ftp URL, where a token is often sent as the user.
`ssh://git@host` keeps `git`.

"Every caller" is held two ways:
- every masking entry point in the code is asked to mask a planted URL, through its own call
  shape (text, a payload, a log record, a report, a NetBox context, a scrubbed result);
- the population: every function in app.py, modules/ and routes/ whose name says it masks,
  redacts or scrubs is in that list, or named here with why it never handles free text. A
  masking function added later fails until it is placed.
"""

import ast
import logging
import pathlib

import pytest

from modules import redact
from tests.source_index import track_all, tracked

PLANTED = "fatal: https://x-access-token:SeCrEt-Tok3n@example.invalid/o/r.git denied"
SECRET = "SeCrEt-Tok3n"


class TestTheRule:
    @pytest.mark.parametrize("text, kept", [
        ("https://admin:pw@192.0.2.5:3000/api", "@192.0.2.5:3000/api"),
        ("http://u:p@loki.example.invalid/x", "@loki.example.invalid/x"),
        ("smb://svc:hunter22@files.example.invalid/share", "@files.example.invalid/share"),
        ("https://ghp_ABCDEFGH1234@example.invalid/o/r", "@example.invalid/o/r"),
        ('{"loki_url": "https://u:p@loki.example.invalid"}', "@loki.example.invalid"),
    ])
    def test_the_user_part_is_masked(self, text, kept):
        out = redact.redact_positional(text)
        assert "<redacted:url_userinfo>" + kept in out, out
        assert redact.redact_positional(out) == out, "idempotent"

    @pytest.mark.parametrize("text", [
        "ssh://git@example.invalid/o/r",            # a name, no secret
        "git@example.invalid:o/r.git",              # no scheme: the SCP form, a name
        "https://example.invalid/a@b",         # an @ in the path
        "mailto:someone@example.invalid",      # no //
    ])
    def test_a_url_with_no_secret_is_left_alone(self, text):
        assert redact.redact_positional(text) == text


def _log_record_masked() -> str:
    rec = logging.LogRecord("x", logging.INFO, __file__, 1, PLANTED, None, None)
    redact.RedactingFilter().filter(rec)
    return rec.getMessage()


def _adopt_scrub() -> str:
    from modules.nsot.adopt import _scrub
    return repr(_scrub({"reason": PLANTED, "steps": [{"detail": PLANTED}]}, ["other"]))


def _adopt_scrub_plan() -> str:
    from modules.nsot.adopt import _scrub_plan
    out = {"gates": [{"detail": PLANTED, "state": "fail"}]}
    _scrub_plan(out, ["other"])
    return repr(out)


def _sdn_driver_scrub() -> str:
    """An SDN controller's answer as its driver returns it (S1): every string with the
    connection's credential values replaced, then masked as every service's words are."""
    import types

    from modules.sdn.drivers.base import ControllerDriver
    stand_in = types.SimpleNamespace(_credential_values=lambda: ["other-credential"])
    return repr(ControllerDriver._scrub(stand_in, {"error": PLANTED, "switches": [PLANTED]}))


#: Every masking entry point, called through its own shape, with the planted URL.
def _held_masked(text: str) -> dict:
    """`attention_store.read_masked` of a held value holding *text*, outside a test session's
    live read (its value held as the background holds it)."""
    from modules import attention_store as S
    was, S.COMPUTE_ON_READ = S.COMPUTE_ON_READ, False
    try:
        S._net("Masked-planted").value = {"ok": True, "rows": [{"what": text}], "badge": None}
        return S.read_masked("Masked-planted")
    finally:
        S.COMPUTE_ON_READ = was
        S._nets.pop("Masked-planted", None)
        S._masked.pop("Masked-planted", None)


ENTRY_POINTS = {
    "modules/sdn/drivers/base.py:_scrub": _sdn_driver_scrub,
    # Lab 9 B2: SDN › Policies' words and refusals, masked as redact_text masks.
    "modules/sdn/policy_intent.py:_masked": lambda: (
        __import__("modules.sdn.policy_intent", fromlist=["_masked"])._masked(PLANTED)),
    # The plan engine's intent step: its refusals, change, diff and render words, masked as
    # redact_text masks (2026-11-15).
    "modules/plan_engine.py:_masked": lambda: (
        __import__("modules.plan_engine", fromlist=["_masked"])._masked(PLANTED)),
    # The toolbar assistant's thread, kept per person: the answer's words masked again at rest,
    # through lists and dicts as redact_text masks a string (Stage 4, 2026-11-24).
    "modules/ai/assistant_threads.py:_masked": lambda: __import__("json").dumps(
        __import__("modules.ai.assistant_threads", fromlist=["_masked"])._masked(
            {"answer": PLANTED, "cites": [PLANTED]})),
    # C1693's keyed-hash comparison masks each line as redact_text does, keeping the values.
    "modules/secret_compare.py:masked_values": lambda: (
        __import__("modules.secret_compare", fromlist=["masked_values"]).masked_values(PLANTED)[0]),
    "modules/secret_compare.py:_masked_lines": lambda: "\n".join(
        m for m, _digests, _n in __import__("modules.secret_compare", fromlist=["_masked_lines"])
        ._masked_lines(PLANTED, None, None)),
    "modules/redact.py:redact_positional": lambda: redact.redact_positional(PLANTED),
    # Board R's R8: a device's answer as the read-only account probe's record keeps it.
    "modules/read_account_probe.py:mask_answer": lambda: __import__(
        "modules.read_account_probe", fromlist=["mask_answer"]).mask_answer(PLANTED, {}),
    # C2821: a drift diff as the approval queue stores it, masked at rest.
    "modules/approval_queue.py:_masked": lambda: __import__(
        "modules.approval_queue", fromlist=["_masked"])._masked(PLANTED),
    # Fixed's proof (00c70e0f, C3840): each read a command plan run made, its answer masked as
    # redact_text masks, cut at OUTPUT_CHARS.
    "modules/fixit/proof.py:_masked": lambda: (
        __import__("modules.fixit.proof", fromlist=["_masked"])._masked(PLANTED)[0]),
    # A heal unit as its decision record keeps it, each line masked (board H, H3).
    "modules/heal/kinds.py:masked_unit": lambda: "\n".join(
        __import__("modules.heal.kinds", fromlist=["masked_unit"]).masked_unit(
            {"op": "add", "chain": [], "lines": [], "add": [(None, PLANTED)],
             "remove": [(None, PLANTED)]})["add"]),
    # The read loop's send log, masked at rest (board H, H26): a row's strings through
    # `redact.redact_payload`, its digests kept only when they are hex.
    "modules/ai/read_log.py:_masked": lambda: __import__("json").dumps(
        __import__("modules.ai.read_log", fromlist=["_masked"])._masked(
            {"incident": "i-1", "note": PLANTED,
             "reads": [{"command": "show version", "error": PLANTED}]})),
    # An app's test run's output and errors, masked before the answer keeps them (C2854).
    "modules/apps/test_run.py:_mask": lambda: __import__(
        "modules.apps.test_run", fromlist=["_mask"])._mask(PLANTED),
    # A controller app deploy's receipt, every string masked on the way in (P6, C2677).
    "modules/controller_deploy_receipts.py:masked": lambda: __import__("json").dumps(
        __import__("modules.controller_deploy_receipts", fromlist=["masked"]).masked(
            {"outcome": "deployed", "words": PLANTED, "steps": [{"detail": PLANTED}]})),
    # A heal's facts on its receipt row, every string masked (board H, H4).
    "modules/nsot/receipts.py:_masked": lambda: "\n".join(
        __import__("modules.nsot.receipts", fromlist=["_masked"])._masked(
            {"words": [PLANTED]})["words"]),
    # A port bounce's answers, masked into its record (board H, H20; the revert probe's too).
    "modules/heal/bounce.py:mask": lambda: __import__(
        "modules.heal.bounce", fromlist=["Session"]).Session(
            "Default", {"hostname": "edge1"}, "Gi4", "op", {}, operation="probe", detail="",
            label="test").mask(PLANTED),
    # A telemetry re-subscribe's words and answers, masked into its record (C2838).
    "modules/heal/resubscribe.py:mask": lambda: __import__(
        "modules.heal.resubscribe", fromlist=["_Run"])._Run("Default", {}, None, {}).mask(
            PLANTED),
    # The re-subscribe card's plan, every line masked before the template draws it (C2838).
    "routes/resubscribe_v2.py:_masked": lambda: "\n".join(__import__(
        "routes.resubscribe_v2", fromlist=["_masked"])._masked(
            {"ok": False, "refusals": [PLANTED], "dialect": "", "units": []})["refusals"]),
    # Every string a heal's step log row keeps, masked before it is stored (board H, H6).
    "modules/heal/steplog.py:masked": lambda: "\n".join(
        __import__("modules.heal.steplog", fromlist=["masked"]).masked(
            {"steps": [{"words": PLANTED}]})["steps"][0]["words"].splitlines()),
    # The notifier's egress mask on every message it sends (board H, H7).
    "modules/notify/message.py:mask": lambda: (
        __import__("modules.notify.message", fromlist=["mask"]).mask(PLANTED)),
    # A commit message in a list's repository, masked before git sees it (C2059).
    "modules/nsot/repo.py:masked_message": lambda: (
        __import__("modules.nsot.repo", fromlist=["masked_message"]).masked_message(PLANTED)),
    # The same mask without its log line, which the Intent tab draws the subject by (C2202).
    "modules/nsot/repo.py:mask_message": lambda: (
        __import__("modules.nsot.repo", fromlist=["mask_message"]).mask_message(PLANTED)),
    # The config check's every printed line (C725): positional without the store, both with.
    "modules/nsot/config_check.py:mask": lambda: (
        __import__("modules.nsot.config_check", fromlist=["_Run"])._Run(".", False).mask(PLANTED)),
    "modules/redact.py:redact_text": lambda: redact.redact_text(PLANTED, values={}),
    # A discovery driver's answer leaving the reads engine (docs/LAB9_DISCOVERY.md):
    # redact_text, then the rest of each credential line.
    "modules/discovery.py:masked": lambda: __import__(
        "modules.discovery", fromlist=["masked"]).masked(PLANTED, {}, "arista_eos"),
    # Its line step, on what it is only ever given: text redact_text has masked.
    "modules/discovery.py:mask_lines": lambda: __import__(
        "modules.discovery", fromlist=["mask_lines"]).mask_lines(
            redact.redact_text(PLANTED, values={})),
    # What leaves the host through Phase 8's gateway (C1654): redact_text, then the egress
    # shapes.
    "modules/redact.py:redact_egress": lambda: redact.redact_egress(PLANTED, values={}),
    # What a person types (C2340): redact_egress, then each secret word's clause by its shape.
    "modules/redact.py:redact_typed": lambda: redact.redact_typed(PLANTED, values={}),
    # Its clause step, on what it is only ever given: text `redact_egress` has masked.
    "modules/redact.py:_mask_clause": lambda: redact._mask_clause(
        redact.redact_egress(PLANTED, values={})),
    # A person's typed words on their way to a model (C1845): the typed part as sent.
    "modules/ai/gateway.py:mask_typed": lambda: __import__(
        "modules.ai.gateway", fromlist=["x"]).mask_typed(
            {"question": PLANTED}, ["question"], {})["parts"]["question"],
    # A golden's archive copy (C730): the bytes the bucket receives.
    "modules/integrations/s3_archive.py:masked_golden": lambda: __import__(
        "modules.integrations.s3_archive", fromlist=["x"]).masked_golden(
            PLANTED.encode("utf-8"), values={}).decode("utf-8"),
    "modules/redact.py:redact_payload": lambda: repr(redact.redact_payload(
        {"a": [PLANTED, (PLANTED,)]}, values={})),
    "modules/redact.py:RedactingFilter": _log_record_masked,
    "modules/outbound.py:mask_payload": lambda: repr(
        __import__("modules.outbound", fromlist=["x"]).mask_payload({"e": PLANTED})),
    # C3788: Needs attention's held value masked once per value, as mask_payload masks.
    "modules/attention_store.py:read_masked": lambda: repr(_held_masked(PLANTED)),
    "modules/reader_job.py:_redacted": lambda: __import__(
        "modules.reader_job", fromlist=["x"])._redacted(PLANTED),
    # Needs attention's record (C1192): what a row says, and an acknowledgement's why, at rest.
    "modules/attention_record.py:_masked": lambda: __import__(
        "modules.attention_record", fromlist=["x"])._masked(PLANTED),
    # History › Export's rows on the way out (Lab 9 B5): every text a call's or a failure's
    # row carries, the value and the whole row.
    "modules/history_export.py:_masked": lambda: __import__(
        "modules.history_export", fromlist=["x"])._masked(PLANTED),
    "modules/history_export.py:_masked_row": lambda: repr(__import__(
        "modules.history_export", fromlist=["x"])._masked_row({"detail": PLANTED, "n": 1})),
    "modules/netbox_guard.py:_redact": lambda: __import__(
        "modules.netbox_guard", fromlist=["x"])._redact(PLANTED),
    "modules/netbox_guard.py:_redact_leaves": lambda: repr(__import__(
        "modules.netbox_guard", fromlist=["x"])._redact_leaves({"k": [PLANTED]})),
    "modules/nsot/credential_rotation.py:_mask_line": lambda: __import__(
        "modules.nsot.credential_rotation", fromlist=["x"])._mask_line(PLANTED),
    "modules/netbox_client.py:masked_context": lambda: repr(__import__(
        "modules.netbox_client", fromlist=["x"]).masked_context({"running_config": PLANTED})),
    "modules/netbox_context_mask.py:masked": lambda: repr(__import__(
        "modules.netbox_context_mask", fromlist=["x"]).masked({"running_config": PLANTED})),
    "modules/netbox_client.py:_sanitise_config": lambda: __import__(
        "modules.netbox_client", fromlist=["x"])._sanitise_config(PLANTED),
    "modules/nsot/adopt.py:_masked": lambda: repr(__import__(
        "modules.nsot.adopt", fromlist=["x"])._masked([PLANTED])),
    # The intent editor's committed result: the lines only the device holds (C884).
    "modules/nsot/intent_edit.py:_masked_rows": lambda: repr(__import__(
        "modules.nsot.intent_edit", fromlist=["x"])._masked_rows(
            [{"kind": "keep", "text": PLANTED}])),
    "modules/nsot/adopt.py:_scrub": _adopt_scrub,
    "modules/nsot/adopt.py:_scrub_plan": _adopt_scrub_plan,
    "modules/breakglass_export.py:_scrub": lambda: __import__(
        "modules.breakglass_export", fromlist=["x"])._scrub(PLANTED, "a-passphrase"),
    # A log line's stream, as Reveal… carries it and its record keeps it (C818).
    "modules/log_reveal.py:_masked_labels": lambda: repr(__import__(
        "modules.log_reveal", fromlist=["x"])._masked_labels({"filename": PLANTED})),
    # Out-of-band ZTP's kick-start and survey programs, as previewed and recorded (O6a):
    # each step's text, in a flat list and in a mapping of lists.
    "modules/nsot/console_ztp.py:_masked_program": lambda: repr(__import__(
        "modules.nsot.console_ztp", fromlist=["x"])._masked_program(
            {"wake": [["idle", PLANTED]], "steps": {"one": [["priv_exec", PLANTED]]}})),
    # C3427: a read-only password's carry plan, as its preview job keeps and draws it (each
    # device's program and the plan's refusal).
    "modules/nsot/read_account_replace.py:_masked": lambda: repr(__import__(
        "modules.nsot.read_account_replace", fromlist=["x"])._masked(
            {"devices": [{"program": [PLANTED]}], "error": PLANTED})),
}

#: Functions whose names say mask, redact or scrub but never take free text, each with why.
NOT_FREE_TEXT = {
    "modules/ai/router_reads.py:_is_netmask": "tells an IPv4 netmask (or wildcard) from an "
        "address in an AI read's argument slot; it returns a bool and masks nothing (C3661)",
    "modules/ai/router_reads.py:_a_mask_slot": "tells whether a captured grammar's slot takes an "
        "IPv4 netmask, from its help; it returns a bool and masks nothing (C4382)",
    "modules/ai/change_record.py:_masked": "asks whether `redact.redact_egress` would change a "
        "program line, to leave that line out of the shape sent whole; it returns a bool and "
        "masks nothing itself (16.11 item 3)",
    "modules/ai/gateway.py:_new_masks": "compares a typed part before and after `mask_typed` "
        "to list the placeholders the mask added, so the person is told; it masks nothing "
        "(C1845)",
    "modules/nsot/intent_normalise.py:masked_render": "Normalise's proof renders a document "
        "through `templates.artifact_for` and takes its `rendered_masked`, the render path's "
        "own masking; it masks nothing itself (C1693)",
    "modules/nsot/intent_normalise.py:_masked_compared": "renders two documents' true configs "
        "and hands them to `secret_compare.compare`, whose masking is masked_values (an entry "
        "point above); only counts and masked lines leave (C1693)",
    "modules/sdn/connections.py:_invalidate_redaction": "drops redact's cached known values "
        "after an SDN credential is saved or removed, so the next masking reads them; it masks "
        "nothing (S2)",
    "routes/v2.py:masked_parts": "splits a line already masked by redact_text at its "
        "placeholders, to mark them where drawn; it masks nothing (C818)",
    "modules/attention.py:redaction_source": "reports redact.health()'s counts as a Needs "
        "attention row; it masks nothing (C624)",
    "modules/installation_diagnostics.py:redaction": "returns redact.health()'s measurement "
        "for the Diagnostics card; it masks nothing",
    "routes/settings_v2.py:diag_redaction": "draws the Diagnostics card's redaction "
        "measurement; it masks nothing",
    "modules/secrets_store.py:mask": "draws dots for a set field; it is given a setting's key",
    "modules/integrations/s3_archive.py:unmasked_members": "names the archive members that "
        "redact.redact_text would still change; it masks nothing, it asks the one masker (C743)",
    "modules/integrations/s3_archive.py:Unmaskable": "an exception `masked_golden` raises, "
        "naming why a saved config was not archived, never a value (C730)",
    "modules/nsot/credential_rotation.py:masked_commands": "builds the masked rotation "
        "commands from a username and a privilege",
    "modules/nsot/credential_rotation.py:masked_command": "the same, one command",
    "modules/nsot/adopt.py:masked_program": "builds the masked adoption program from a username",
    "modules/nsot/adopt.py:owner_program_masked": "builds the owner's masked program",
    "modules/nsot/render_artifact.py:contains_mask": "a test for a mask, it masks nothing",
    "modules/nsot/render_artifact.py:assert_no_mask": "refuses a mask, it masks nothing",
    "modules/nsot/roundtrip.py:_masked_pair": "compares two lines, it masks nothing",
    "modules/nsot/retire.py:_mask_facts": "says what retire does about NetBox's credentials",
    "modules/netbox_context_mask.py:mask_one": "writes NetBox through `masked`, tested above",
    "modules/nsot/profile_apply.py:_masked_rows": "a nested helper over redact_positional",
    "modules/nsot/console_ztp.py:mask": "the nested helper of `_masked_program`, tested above",
    "modules/redact.py:install_log_redaction": "attaches RedactingFilter, tested above",
    "modules/redact.py:redact_all_handlers": "attaches RedactingFilter to every handler",
    "routes/identity.py:_redaction_health": "reports the filter's health",
    "modules/nsot/render_artifact.py:MaskedContentError": "an exception a mask raises",
    "modules/nsot/parsers/base.py:_redact_secret_echoes": "turns captured secret values into "
        "references inside INTENT, not masking for display; intent's own gap is C477",
    "modules/nsot/parsers/base.py:_redact": "the same, its inner helper (C477)",
    "modules/config_git.py:_sanitise_hostname": "a hostname made safe for a file name",
    "modules/netbox_guard.py:sanitise_modified": "rewrites NetBox's record through "
        "`_redact_leaves`, tested above",
}


#: Masking functions that WITHHOLD what the mask changes rather than send it masked: a line (or
#: a structured answer's leaf) `redact.redact_egress` would change leaves as no text at all
#: (docs/HEAL_TO_INTENT.md 19.5: "a line with a secret's shape is dropped whole, not masked").
#: Each is handed the planted URL between two plain lines: neither the secret, the user nor the
#: URL may come out, and the plain lines must.
KEPT = "interface Gi4 up"


def _read_loop(name):
    return getattr(__import__("modules.ai.read_loop", fromlist=["x"]), name)


DROPS_WHOLE = {
    # The read loop's answer to a model (board H, H25): text by line, JSON by leaf.
    "modules/ai/read_loop.py:masked": lambda: _read_loop("masked")(
        f"{KEPT}\n{PLANTED}\npackets 9", values={})[0],
    "modules/ai/read_loop.py:_masked_text": lambda: _read_loop("_masked_text")(
        f"{KEPT}\n{PLANTED}\npackets 9", {})[0],
    "modules/ai/read_loop.py:_masked_leaves": lambda: repr(_read_loop("_masked_leaves")(
        {"a": [KEPT, PLANTED], "b": "packets 9"}, {}, [0])),
}


@pytest.mark.parametrize("name", sorted(ENTRY_POINTS))
def test_every_masking_entry_point_masks_a_url_s_user_part(name):
    out = ENTRY_POINTS[name]()
    assert SECRET not in out and "x-access-token" not in out, (name, out)
    assert "<redacted:url_userinfo>" in out, (name, out)


@pytest.mark.parametrize("name", sorted(DROPS_WHOLE))
def test_every_withholding_entry_point_drops_the_url_s_line_whole(name):
    out = DROPS_WHOLE[name]()
    assert SECRET not in out and "x-access-token" not in out, (name, out)
    assert "example.invalid/o/r.git" not in out and "url_userinfo" not in out, (name, out)
    assert KEPT in out and "packets 9" in out, (name, out)


def _masking_functions() -> set:
    import os

    # Relative to the working directory (the checkout), as the names below are.
    files = [pathlib.Path(os.path.relpath(p))
             for p in tracked("app.py", "modules", "routes", suffix=".py", root=".")]
    out = set()
    for p in files:
        if "__pycache__" in p.parts:
            continue
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and any(
                    w in n.name.lower() for w in ("mask", "redact", "scrub", "saniti")) and (
                    # mutmut's own renamed copies of a function (`x_<name>__mutmut_<n>`,
                    # `…__mutmut_orig`) exist only in mutmut's copy of the program, never
                    # in the checkout (C4354: the night could not run this test).
                    "__mutmut_" not in n.name):
                out.add(f"{p.as_posix()}:{n.name}")
    return out


def test_every_masking_function_is_tested_or_says_why_not():
    found = _masking_functions()
    assert len(found) >= 30, f"the population shrank: {len(found)}"
    unplaced = sorted(found - set(ENTRY_POINTS) - set(DROPS_WHOLE) - set(NOT_FREE_TEXT))
    assert unplaced == [], ("a function that masks, redacts or scrubs: add it to ENTRY_POINTS "
                            "with a planted URL (or DROPS_WHOLE, when it withholds what the "
                            "mask changes), or to NOT_FREE_TEXT saying why: " + str(unplaced))
    assert not set(DROPS_WHOLE) & (set(ENTRY_POINTS) | set(NOT_FREE_TEXT)), "placed twice"
    gone = sorted((set(ENTRY_POINTS) | set(DROPS_WHOLE) | set(NOT_FREE_TEXT)) - found)
    assert gone == [], f"named here and no longer defined: {gone}"


def test_a_planted_masking_function_is_found(tmp_path, monkeypatch):
    (tmp_path / "modules").mkdir()
    (tmp_path / "routes").mkdir()
    (tmp_path / "app.py").write_text("def scrub_errors(t):\n    return t\n", encoding="utf-8")
    track_all(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert _masking_functions() == {"app.py:scrub_errors"}


def test_mutmuts_own_copies_of_a_masking_function_are_not_masking_functions(tmp_path,
                                                                               monkeypatch):
    """C4354: in mutmut's copy of the program each mutated function also exists under its
    mutants' names; the scan reads the function, never its copies, so the night can run it."""
    (tmp_path / "modules").mkdir()
    (tmp_path / "routes").mkdir()
    (tmp_path / "app.py").write_text(
        "def scrub_errors(t):\n    return t\n\n"
        "def x_scrub_errors__mutmut_orig(t):\n    return t\n\n"
        "def x_scrub_errors__mutmut_1(t):\n    return None\n", encoding="utf-8")
    track_all(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert _masking_functions() == {"app.py:scrub_errors"}
