"""The census: identity per type, tagged counted separately, and it can say no.

Stage 4C.0, built so the 4C probe's **teardown is measured rather than
eyeballed**. The provenance-based Remove has existed since Phase 0 and has
never been exercised against objects it created itself.

Two properties the obvious version would not have had:

**Identity, not counts.** Counts can match while the contents differ: Remove
deletes the probe's prefix, something else creates one during the run, the
total returns to baseline, and the probe's object is gone-but-replaced. *"The
same objects"* is the claim; *"the same number"* is a proxy for it.

**Tagged counted separately from the total.** The real NetBox already holds
`nmas-managed` objects from the Lab 1 import, and the population Remove may
touch is the tagged one — so the tagged before/after is the number that
actually tests the provenance gate. A total that matched while the tagged set
drifted would be a pass hiding a failure.
"""

import json
import importlib.util
import os

import pytest

from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store, C2451)

ROOT =os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def census():
    from importlib.machinery import SourceFileLoader

    path = os.path.join(ROOT, "scripts", "nmas-netbox-census")
    spec = importlib.util.spec_from_file_location(
        "census", path, loader=SourceFileLoader("census", path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def records(tmp_path, monkeypatch):
    """Each test's own NetBox provenance records (tests/test_device_netbox's pattern): the
    census reports what NMAS modified from `netbox_modified.json`, and the suite's shared data
    folder holds whatever an earlier test's NetBox sync wrote there (2026-10-10: six tests
    failed on another test's entry once the shards were rebalanced)."""
    from modules import netbox_guard
    for name in ("_CREATED_IDS_FILE", "_MODIFIED_FILE", "_ADOPTED_FILE"):
        monkeypatch.setattr(netbox_guard, name, str(tmp_path / f"{name.strip('_').lower()}.json"))


def _snapshot(*journal, **types):
    """``{name: (objects, tagged_objects)}`` → a census-shaped dict; *journal* its journal
    entries as the census keeps them (`_entry`), none by default."""
    return {"tag": "nmas-managed",
            "types": {name: {"total": len(objs), "objects": sorted(objs),
                             "tagged": len(tag), "tagged_objects": sorted(tag)}
                      for name, (objs, tag) in types.items()},
            "journal": {"total": len(journal), "entries": list(journal)}}


HEAL = "hd-0123456789ab"


def _entry(id=77, object_id=41, heal=HEAL, object_type="dcim.device"):
    """One journal entry as the census keeps it (`journal_entry`'s shape)."""
    return {"id": id, "object_type": object_type, "object_id": object_id, "heal": heal}


def _step(step="hs-1", device_id=41, heal=HEAL, entry=77, at="2026-01-04T10:00:00Z"):
    """One heal step that wrote the journal, as `read_heal_steps` keeps it."""
    return {"step": step, "network": "Default", "device": "edge-b", "heal": heal, "at": at,
            "entry": entry, "device_id": device_id}


def _heal(*steps, state="ok", error="", networks=1):
    return {"state": state, "steps": list(steps), "networks": networks, "error": error}


class TestItCanSayNo:
    """The only way to know a comparison works is to see it refuse."""

    def test_an_identical_census_passes(self, census):
        snap = _snapshot(devices=(["1:r1", "2:r2"], ["2:r2"]))
        assert census.compare(snap, snap) == []

    def test_an_object_left_behind_is_a_finding(self, census):
        """The probe's own negative control: leave one tagged object."""
        before = _snapshot(devices=(["1:r1"], []))
        after = _snapshot(devices=(["1:r1", "9:bp-onboard-c"], ["9:bp-onboard-c"]))
        findings = census.compare(before, after)
        assert findings
        assert any("LEFT BEHIND" in f and "bp-onboard-c" in f for f in findings)

    def test_it_is_reported_as_tagged_as_well(self, census):
        """Tagged is the population Remove may touch, so it gets its own
        line — not folded into the total."""
        before = _snapshot(devices=(["1:r1"], []))
        after = _snapshot(devices=(["1:r1", "9:bp"], ["9:bp"]))
        findings = census.compare(before, after)
        assert any("nmas-managed object(s) LEFT BEHIND" in f for f in findings)

    def test_an_object_removed_that_should_not_have_been(self, census):
        """Remove deleting somebody else's object is the worse failure."""
        before = _snapshot(sites=(["1:hq", "2:branch"], ["2:branch"]))
        after = _snapshot(sites=(["2:branch"], ["2:branch"]))
        findings = census.compare(before, after)
        assert any("REMOVED" in f and "1:hq" in f for f in findings)


class TestCountsAreNotTheClaim:
    """The property the whole script exists for."""

    def test_a_matching_count_with_different_objects_fails(self, census):
        before = _snapshot(prefixes=(["1:10.0.0.0/24"], []))
        after = _snapshot(prefixes=(["7:10.9.9.0/24"], []))
        findings = census.compare(before, after)
        assert findings, "the count matched and the object changed"

    def test_and_it_says_so_in_those_words(self, census):
        """A reader who sees only 'removed' and 'left behind' might think two
        unrelated things happened. They did not."""
        before = _snapshot(prefixes=(["1:a"], []))
        after = _snapshot(prefixes=(["7:b"], []))
        findings = census.compare(before, after)
        assert any("COUNT matches" in f for f in findings)

    def test_the_tagged_set_drifting_under_a_matching_total_fails(self, census):
        """A pass hiding a failure: the total is identical, and an object
        that was NMAS's no longer is."""
        before = _snapshot(devices=(["1:a", "2:b"], ["1:a"]))
        after = _snapshot(devices=(["1:a", "2:b"], ["2:b"]))
        findings = census.compare(before, after)
        assert findings
        assert all("nmas-managed" in f for f in findings)


class TestTheEdgeOfTheClaimIsStated:
    """A type absent from the census is not reported as unchanged — it is not
    reported at all. The same rule as `nmas-check-secret-storage`."""

    def test_it_names_what_it_does_not_count(self, census):
        assert census.NOT_COUNTED
        assert "core/object-changes" in census.NOT_COUNTED

    def test_it_covers_every_type_the_service_account_is_given_view_on(self, census):
        """C467: SERVICE_ACCOUNTS 1.6 reads a census PASS as "every view still works". Every
        type in `netbox_client.READ_PROBES` (the types the tool reads, held equal to 1.3's
        `nmas-view`) is either counted or read."""
        from modules.netbox_client import READ_PROBES

        walked = {p for _n, p in census.ENDPOINTS} | {p for _n, p in census.READ_ONLY} \
            | {census.JOURNAL[1]}
        missing = sorted(p for p, _label in READ_PROBES if p not in walked)
        assert missing == [], f"the tool reads these and the census does not: {missing}"

    def test_a_refused_read_is_UNPROVEN_naming_the_type(self, census, monkeypatch, capsys):
        """C467: a 403 on one type raised, and the traceback exited 1, "a type differs"."""
        import requests

        class _Resp:
            status_code = 403

            def json(self):
                return {"detail": "You do not have permission to perform this action."}

        def refuse(session, base, path, **params):
            if path == "extras/tags/":
                raise requests.HTTPError(response=_Resp())
            return []

        class _Ok:
            def get(self, *a, **k):
                return type("R", (), {"raise_for_status": lambda self: None})()

        monkeypatch.setattr("modules.netbox_client._nb_ready",
                            lambda: (True, "", _Ok(), "http://nb.invalid"))
        monkeypatch.setattr("modules.netbox_client._nb_get", refuse)
        monkeypatch.setattr(census.sys, "argv", ["nmas-netbox-census"])
        assert census.main() == census.EXIT_UNPROVEN
        out = capsys.readouterr().out
        assert "UNPROVEN - extras/tags/ could not be read (HTTP 403" in out, out

    def test_every_type_the_sync_creates_is_counted(self, census):
        """The list must not fall behind the thing it audits."""
        import io
        import re

        src = io.open(os.path.join(ROOT, "modules", "netbox_client.py"),
                      encoding="utf-8").read()
        used = set(re.findall(r'"((?:dcim|ipam|extras|vpn)/[a-z-]+/)"', src))
        counted = {path for _n, path in census.ENDPOINTS} | {census.JOURNAL[1]}
        known = counted | {f"{k}/" for k in census.NOT_COUNTED}
        # Not vacuous: 15 endpoints, measured. A regex that matched nothing
        # would make this assertion true and meaningless -- five can't-fail
        # controls have been found in this project already.
        assert len(used) >= 12, f"the endpoint scan found only {len(used)}"
        missing = sorted(used - known)
        assert not missing, (
            "netbox_client touches these and the census neither counts them "
            "nor records why: " + str(missing))

    def test_a_type_in_only_one_census_is_a_finding(self, census):
        """Two snapshots taken by different versions of this script must not
        compare clean."""
        before = _snapshot(devices=(["1:a"], []))
        after = _snapshot(devices=(["1:a"], []), vlans=([], []))
        assert any("only one census" in f
                   for f in census.compare(before, after))


class TestIdentityIsReadable:

    def test_it_carries_the_id(self, census):
        assert census._identity({"id": 7, "name": "r6"}).startswith("7:")

    def test_an_address_has_no_name_and_still_identifies(self, census):
        """An IP, a prefix and a cable have no `name`; falling back to the id
        alone makes a diff unreadable exactly when somebody needs to read it."""
        assert "10.0.0.1/24" in census._identity(
            {"id": 3, "address": "10.0.0.1/24"})

    def test_tagging_is_read_from_the_slug(self, census):
        obj = {"id": 1, "tags": [{"slug": "nmas-managed"}]}
        assert census._is_tagged(obj, "nmas-managed") is True
        assert census._is_tagged({"id": 2, "tags": []}, "nmas-managed") is False

    def test_the_tag_slug_comes_from_the_guard(self, census):
        """Not a second copy of the string — the provenance gate owns it."""
        import io

        src = io.open(os.path.join(ROOT, "scripts", "nmas-netbox-census"),
                      encoding="utf-8").read()
        assert "from modules.netbox_guard import MANAGED_TAG_SLUG" in src


class TestItRefusesToWriteACensusItCouldNotTake:
    """A file that looks like a snapshot and is not one would be compared
    against later, and would pass."""

    def test_an_unreachable_netbox_raises(self, census, monkeypatch):
        monkeypatch.setattr("modules.netbox_client._nb_ready",
                            lambda: (False, "connection refused", None, ""))
        with pytest.raises(SystemExit) as excinfo:
            census.take()
        assert "not reachable" in str(excinfo.value)


class TestATeardownThatCannotBeMeasuredHasNotPassed:
    """**Three exit codes, because two cannot say "unproven".**

    Found by running the probe: step 2's baseline was never taken, because
    creating the list through the GUI does not prompt for one and the
    `--out` command was lost when the method moved to the UI. So this run's
    teardown -- the thing the probe exists to prove -- could not be
    evaluated at all.

    The script's answer to that was `FileNotFoundError`, exiting **1**, and
    1 is what *"the teardown left objects behind"* exits with. The two most
    different outcomes the probe can have shared a code. Same distinction as
    `inconclusive` to `failed`, `"checked 7 of 9"` to a number that reads as
    complete, and `did_not_answer` to a device verdict.

    **It is not recoverable after the fact**, which is why it must refuse
    rather than offer: a baseline taken once the probe has begun writing
    contains the probe's own objects, so the teardown would measure clean
    while leaving them behind -- worse than having none.
    """

    def _main(self, census, monkeypatch, argv, taken=None, heal=None):
        monkeypatch.setattr(census, "take",
                            lambda *a, **k: taken if taken is not None
                            else pytest.fail("a census was taken before the "
                                             "baseline was validated"))
        # The heal step log is planted, never the suite's shared data folder's.
        monkeypatch.setattr(census, "read_heal_steps",
                            lambda: heal if heal is not None else _heal())
        monkeypatch.setattr(census.sys, "argv", ["nmas-netbox-census"] + argv)
        return census.main()

    def test_a_missing_baseline_is_UNPROVEN_not_a_difference(
            self, census, monkeypatch, tmp_path, capsys):
        code = self._main(census, monkeypatch,
                          ["--compare", str(tmp_path / "never-taken.json")])

        assert code == census.EXIT_UNPROVEN
        assert code != census.EXIT_DIFFERS, "unproven read as a failed teardown"
        assert code != census.EXIT_PASS
        out = capsys.readouterr().out
        assert "UNPROVEN" in out
        assert "cannot be measured" in out
        assert "NOT a pass" in out

    def test_it_does_not_take_a_census_first(
            self, census, monkeypatch, tmp_path):
        """The validation runs BEFORE the live read. The old order spent a
        full pass over NetBox and then raised on the `open()`."""
        self._main(census, monkeypatch,
                   ["--compare", str(tmp_path / "never-taken.json")])
        # The stubbed `take` fails the test if it is called at all.

    def test_JSON_that_is_not_a_census_is_UNPROVEN_too(
            self, census, monkeypatch, tmp_path, capsys):
        p = tmp_path / "wrong.json"
        p.write_text('{"devices": []}', encoding="utf-8")

        assert self._main(census, monkeypatch, ["--compare", str(p)]) \
            == census.EXIT_UNPROVEN
        assert "not a census" in capsys.readouterr().out

    def test_an_EMPTY_baseline_is_UNPROVEN_rather_than_a_pass(
            self, census, monkeypatch, tmp_path, capsys):
        """The vacuous-pass failure, in the file rather than the assertion:
        every comparison against a baseline that counted nothing passes."""
        p = tmp_path / "empty.json"
        p.write_text('{"types": {}}', encoding="utf-8")

        assert self._main(census, monkeypatch, ["--compare", str(p)]) \
            == census.EXIT_UNPROVEN
        assert "vacuously" in capsys.readouterr().out

    def test_unreadable_JSON_names_itself_rather_than_raising(
            self, census, tmp_path):
        p = tmp_path / "half.json"
        p.write_text('{"types": {"sites"', encoding="utf-8")
        data, reason = census.read_baseline(str(p))

        assert data is None
        assert "not readable JSON" in reason

    def test_a_REAL_baseline_still_compares_and_can_pass(
            self, census, monkeypatch, tmp_path, capsys):
        """**The floor.** Every assertion above is about refusing; a
        function that refused everything would satisfy all of them and the
        probe would have no acceptance at all."""
        snap = _snapshot(sites=(["a"], ["a"]))
        p = tmp_path / "before.json"
        p.write_text(json.dumps(snap), encoding="utf-8")

        code = self._main(census, monkeypatch, ["--compare", str(p)],
                          taken=snap)
        assert code == census.EXIT_PASS
        assert "PASS" in capsys.readouterr().out

    def test_and_a_real_difference_is_still_a_DIFFERENCE(
            self, census, monkeypatch, tmp_path, capsys):
        """The other floor: unproven must not have swallowed the failure."""
        before = _snapshot(sites=(["a"], ["a"]))
        after = _snapshot(sites=(["a", "probe"], ["a", "probe"]))
        p = tmp_path / "before.json"
        p.write_text(json.dumps(before), encoding="utf-8")

        code = self._main(census, monkeypatch, ["--compare", str(p)],
                          taken=after)
        assert code == census.EXIT_DIFFERS
        assert "difference(s)" in capsys.readouterr().out

    def test_a_snapshot_records_WHEN_it_was_taken(self, census, monkeypatch,
                                                  tmp_path, capsys):
        """A baseline taken after the probe began writing contains the
        probe's own objects. The file is the only place that ordering can
        be checked from, so the time travels with it."""
        out = tmp_path / "before.json"
        self._main(census, monkeypatch, ["--out", str(out)],
                   taken=_snapshot(sites=(["a"], [])))

        written = json.loads(out.read_text(encoding="utf-8"))
        assert written["taken_at"].endswith("Z")
        assert written["taken_at"][:2] == "20"

    def test_the_time_is_stamped_BEFORE_the_census_is_read(
            self, census, monkeypatch, tmp_path):
        """A modification made while the census is being read must fall
        INSIDE a later --compare's window. Stamped after the read (as it was
        until R1, 2026-09-28), such a write could fall outside it: the
        direction that misses."""
        import datetime as real
        order = []

        class Clock(real.datetime):
            ticks = iter(["2026-09-28T06:45:43Z", "2026-09-28T06:45:50Z"])

            @classmethod
            def now(cls, tz=None):
                v = next(cls.ticks)
                order.append(("now", v))
                return real.datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ")

        monkeypatch.setattr(census, "datetime", type("M", (), {
            "datetime": Clock, "timezone": real.timezone}))
        snap = _snapshot(sites=(["a"], []))
        monkeypatch.setattr(census, "take",
                            lambda *a, **k: order.append(("take", None)) or snap)
        monkeypatch.setattr(census.sys, "argv",
                            ["nmas-netbox-census", "--out", str(tmp_path / "b.json")])
        census.main()

        written = json.loads((tmp_path / "b.json").read_text(encoding="utf-8"))
        assert order[0] == ("now", "2026-09-28T06:45:43Z") and order[1][0] == "take", order
        assert written["taken_at"] == "2026-09-28T06:45:43Z"

    def test_a_run_TAKING_the_baseline_says_so_and_never_blames_the_snapshot(
            self, census, monkeypatch, tmp_path, capsys):
        """The operator read "the baseline carries no taken_at" on the run
        that wrote /tmp/census-before-r1.json, which carried one. A run that
        takes a baseline has no baseline to scope by; the message says that,
        and names the time a later --compare will count from."""
        from modules import netbox_guard
        monkeypatch.setattr(netbox_guard, "modified_since", lambda since="", **k: {
            "ok": True, "exists": True, "scope": "since" if since else "all",
            "count": 57, "total_recorded": 57, "unknown_before": 0, "entries": []})
        out = tmp_path / "b.json"
        self._main(census, monkeypatch, ["--out", str(out)],
                   taken=_snapshot(sites=(["a"], [])))

        text = capsys.readouterr().out
        written = json.loads(out.read_text(encoding="utf-8"))
        assert "TAKING the baseline" in text and written["taken_at"] in text, text
        assert "carries no taken_at" not in text

        # The control: a --compare against a baseline that really lacks the
        # field still says exactly that.
        old = tmp_path / "old.json"
        old.write_text(json.dumps(_snapshot(sites=(["a"], ["a"]))), encoding="utf-8")
        self._main(census, monkeypatch, ["--compare", str(old)],
                   taken=_snapshot(sites=(["a"], ["a"])))
        assert "carries no taken_at" in capsys.readouterr().out

    def test_each_modification_is_placed_against_the_baseline(
            self, census, monkeypatch, tmp_path, capsys):
        """R2b's question, "did anything a person built move?", measured
        rather than read (the operator, 2026-09-28): a modification of an
        object that EXISTED at the baseline is listed first and never cut by
        the display limit; one created since is the run's own; a type the
        census does not count cannot be placed and says so."""
        from modules import netbox_guard

        def row(endpoint, i):
            return {"at": "2026-09-28T07:00:00Z", "endpoint": endpoint, "id": i,
                    "name": f"o{i}", "actor": "p", "fields": {"x": {"before": 1, "after": 2}}}
        entries = ([row("dcim/devices", 99 + n) for n in range(14)]
                   + [row("extras/tags", 3), row("dcim/devices", 7)])
        monkeypatch.setattr(netbox_guard, "modified_since", lambda since="", **k: {
            "ok": True, "exists": True, "scope": "since", "count": len(entries),
            "total_recorded": 60, "unknown_before": 0, "entries": entries})
        snap = _snapshot(devices=(["7:r3", "11:r6"], ["11:r6"]))
        snap["taken_at"] = "2026-09-28T06:45:43Z"
        p = tmp_path / "before.json"
        p.write_text(json.dumps(snap), encoding="utf-8")
        self._main(census, monkeypatch, ["--compare", str(p)], taken=snap)

        out = capsys.readouterr().out
        assert "1 on objects that EXISTED at it" in out, out
        assert "14 on objects created since" in out and "1 on types this census does not count" in out
        listed = [l for l in out.splitlines() if "dcim/devices/" in l or "extras/tags/" in l]
        assert "EXISTED" in listed[0] and "dcim/devices/7 " in listed[0], listed[:2]

    def test_c641_a_field_that_is_not_a_before_and_after_pair_is_said_unreadable(
            self, census, monkeypatch, tmp_path, capsys):
        """A modification entry whose field is not ``{before, after}`` is drawn as unreadable
        beside the readable ones, and the census completes, never `KeyError: 'before'`."""
        from modules import netbox_guard

        entries = [{"at": "2026-09-28T07:00:00Z", "endpoint": "dcim/devices", "id": 7,
                    "name": "o7", "actor": "p",
                    "fields": {"x": {"before": 1, "after": 2}, "y": "3"}}]
        monkeypatch.setattr(netbox_guard, "modified_since", lambda since="", **k: {
            "ok": True, "exists": True, "scope": "since", "count": 1,
            "total_recorded": 1, "unknown_before": 0, "entries": entries})
        snap = _snapshot(devices=(["7:r3"], ["7:r3"]))
        snap["taken_at"] = "2026-09-28T06:45:43Z"
        p = tmp_path / "before.json"
        p.write_text(json.dumps(snap), encoding="utf-8")
        self._main(census, monkeypatch, ["--compare", str(p)], taken=snap)
        (line,) = [l for l in capsys.readouterr().out.splitlines() if "dcim/devices/7 " in l]
        assert "x: 1 → 2, y: unreadable (not a before and after pair)" in line, line

    def test_a_modification_in_the_SAME_second_as_the_baseline_is_counted(
            self, monkeypatch):
        """Both sides are whole seconds. `<=` dropped a write made in the
        second the baseline was stamped; a scope may over-report, never miss.
        The row a second earlier stays outside (the floor)."""
        from modules import netbox_guard
        rows = [{"at": "2026-09-28T06:45:42Z", "fields": {}},
                {"at": "2026-09-28T06:45:43Z", "fields": {}},
                {"at": "2026-09-28T06:45:44Z", "fields": {}}]
        monkeypatch.setattr(netbox_guard, "read_modified",
                            lambda *a, **k: ({"lab": {"dcim/devices": rows}}, ""))
        got = netbox_guard.modified_since(since="2026-09-28T06:45:43Z")
        assert [e["at"] for e in got["entries"]] == [
            "2026-09-28T06:45:43Z", "2026-09-28T06:45:44Z"]

    def test_the_comparison_reports_that_time(self, census, monkeypatch,
                                              tmp_path, capsys):
        snap = _snapshot(sites=(["a"], ["a"]))
        snap["taken_at"] = "2026-09-24T01:00:00Z"
        p = tmp_path / "before.json"
        p.write_text(json.dumps(snap), encoding="utf-8")

        self._main(census, monkeypatch, ["--compare", str(p)], taken=snap)
        assert "baseline taken: 2026-09-24T01:00:00Z" in capsys.readouterr().out

    def test_an_OLD_baseline_without_the_field_still_compares(
            self, census, monkeypatch, tmp_path, capsys):
        """The field was added after the first probe run took its baseline.
        Refusing one that predates it would retire the only baseline that
        exists."""
        snap = _snapshot(sites=(["a"], ["a"]))
        p = tmp_path / "before.json"
        p.write_text(json.dumps(snap), encoding="utf-8")

        assert self._main(census, monkeypatch, ["--compare", str(p)],
                          taken=snap) == census.EXIT_PASS
        assert "baseline taken: unrecorded" in capsys.readouterr().out


class TestTheJournalIsReconciled:
    """**The journal is reconciled with the heal step log, never excluded** (board H, H6; the
    operator, 2026-11-04): every journal entry added between two snapshots matches a heal step
    record (same NetBox device, same heal), and every heal step in the window that wrote the
    journal has its entry. An unmatched entry or a missing entry fails, naming both operands;
    a step log that cannot be read is unproven, never a pass.

    IPv6 is irrelevant here: an entry and a step are matched by a NetBox device id and a heal
    id, and no address is parsed, formatted, compared or connected to."""

    BEFORE = "2026-01-04T09:00:00Z"
    UNTIL = "2026-01-04T11:00:00Z"

    def _rec(self, census, before_entries=(), after_entries=(), steps=(), heal=None):
        before = _snapshot(*before_entries, sites=(["a"], []))
        before["taken_at"] = self.BEFORE
        after = _snapshot(*after_entries, sites=(["a"], []))
        return census.reconcile_journal(before, after, heal or _heal(*steps), until=self.UNTIL)

    def test_c2450_an_entry_of_a_heal_still_acting_is_unproven_never_a_failure(self, census):
        """C2450: a heal writes its journal entry during its act, and the act row recording it
        lands when the act ends; a census between the two reads the entry with no step. Its
        heal still acting, the entry is not yet reconcilable: UNPROVEN, naming it, and a run
        after the act settles it."""
        heal = dict(_heal(), acting=[HEAL])
        findings, unproven, lines = self._rec(census, after_entries=[_entry()], heal=heal)
        assert findings == [], findings
        assert "1 entr(ies) added (journal entry 77 (on NetBox device 41" in unproven, unproven
        assert f"belong to a heal still acting ({HEAL})" in unproven
        assert "run the census again once it has" in unproven
        assert any(line.startswith("journal entries not yet reconcilable") for line in lines)

    def test_c2450_a_heal_not_acting_still_fails_and_another_heals_entry_too(self, census):
        """The bound: only an entry of a heal still acting waits; one of no acting heal, or
        one a finished step names on another device, fails as before."""
        heal = dict(_heal(), acting=["hd-ffffffffffff"])
        (f,) = self._rec(census, after_entries=[_entry()], heal=heal)[0]
        assert "no heal step record matches it" in f, f
        heal = dict(_heal(_step(device_id=52)), acting=[HEAL])
        findings, _, _ = self._rec(census, after_entries=[_entry()], heal=heal)
        assert any("the step that names it is another device or heal" in x for x in findings)
        assert self._rec(census, after_entries=[_entry(heal="")],
                         heal=dict(_heal(), acting=[""]))[0], "a person's entry waits on none"

    def test_c2450_the_command_says_unproven_while_the_heal_acts(self, census, monkeypatch,
                                                                tmp_path, capsys):
        code = self._compare(census, monkeypatch, tmp_path, [_entry()],
                             dict(_heal(), acting=[HEAL]))
        assert code == census.EXIT_UNPROVEN
        out = capsys.readouterr().out
        assert "UNPROVEN - the journal cannot be reconciled" in out and "still acting" in out

    def test_c2450_the_step_log_read_names_the_heals_still_acting(self, census, monkeypatch):
        from modules.heal import steplog

        rows = [{"row": "started", "id": "hs-1", "decision": "hd-a"},
                {"row": "started", "id": "hs-2", "decision": "hd-b"},
                {"row": "act", "id": "hs-3", "decision": "hd-b", "records": {}},
                {"row": "started", "id": "hs-4", "decision": "hd-c"},
                {"row": "interrupted", "id": "hs-5", "decision": "hd-c"},
                {"row": "decision", "id": "hs-6", "decision": "hd-d"}]
        monkeypatch.setattr("modules.nsot.listref.names", lambda: ["Default"])
        monkeypatch.setattr(steplog, "read", lambda net: {"state": "ok", "rows": rows,
                                                          "error": ""})
        assert census.read_heal_steps()["acting"] == ["hd-a"]

    def test_c2451_a_deleted_networks_heal_is_still_read(self, census, networks):
        """C2451: a heal's journal entry stays in NetBox when its network is deleted (C2438),
        and the census read registered networks' step logs alone, so that entry, added in the
        window, failed as unmatched. The delete moves the log aside; the census reads it
        there, through the real writer, the real delete and the real reader."""
        from modules import device
        from modules.heal import steplog

        steplog.append("Branch", {"row": "act", "decision": HEAL, "device": "edge1",
                                  "records": {"journal": {"state": "written", "id": 77,
                                                          "device_id": 41}}})
        got = census.read_heal_steps()
        assert [s["network"] for s in got["steps"]] == ["Branch"], got
        ok, msg = device.delete_device_list("Branch")
        assert ok, msg
        got = census.read_heal_steps()
        assert got["state"] == "ok" and got["networks"] == 4, got
        assert [(s["network"], s["heal"], s["entry"], s["device_id"]) for s in got["steps"]] \
            == [("Branch (deleted)", HEAL, 77, 41)], got
        findings, unproven, _ = self._rec(census, after_entries=[_entry()], heal=got)
        assert (findings, unproven) == ([], ""), findings

    def test_c2451_a_deleted_network_with_no_folder_has_nothing_to_read(self, census,
                                                                          networks):
        import shutil

        from modules import config, device
        shutil.rmtree(os.path.join(config.LISTS_DIR, "remote"))
        ok, msg = device.delete_device_list("Remote")
        assert ok and "it had no folder" in msg, msg
        got = census.read_heal_steps()
        assert got["state"] == "ok" and got["steps"] == [] and got["networks"] == 3, got

    def test_the_exclusion_is_gone(self, census):
        assert "extras/journal-entries" not in census.NOT_COUNTED
        assert census.JOURNAL[1] == "extras/journal-entries/"

    def test_a_matched_pair_passes(self, census):
        """The floor: a reconciliation that refused everything would satisfy every test
        below."""
        findings, unproven, lines = self._rec(census, after_entries=[_entry()],
                                              steps=[_step()])
        assert (findings, unproven) == ([], ""), findings
        assert "1 added since the baseline" in lines[0] and "1 of them in the window" in lines[0]

    def test_a_step_that_did_not_name_its_entry_matches_by_device_and_heal(self, census):
        findings, unproven, _ = self._rec(census, after_entries=[_entry()],
                                          steps=[_step(entry=None)])
        assert (findings, unproven) == ([], "")

    def test_a_planted_extra_entry_fails_naming_both_operands(self, census):
        findings, unproven, _ = self._rec(
            census, after_entries=[_entry(), _entry(id=78, object_id=52, heal="")],
            steps=[_step()])
        assert unproven == ""
        (f,) = findings
        assert "journal entry 78 (on NetBox device 52, heal none named) was ADDED" in f, f
        assert "no heal step record matches it" in f and "none of the 1 step(s)" in f

    def test_a_planted_heal_with_no_entry_fails_naming_both_operands(self, census):
        findings, unproven, _ = self._rec(census, after_entries=[], steps=[_step()])
        assert unproven == ""
        (f,) = findings
        assert f"heal step hs-1 (Default, edge-b, heal {HEAL}" in f, f
        assert "wrote entry 77 on NetBox device 41" in f
        assert "0 journal entr(ies) hold none on that device for that heal" in f
        assert "entry 77 is not among them" in f

    def test_an_entry_on_another_device_than_its_step_fails_both_ways(self, census):
        findings, _, _ = self._rec(census, after_entries=[_entry(object_id=52)],
                                   steps=[_step()])
        assert len(findings) == 2, findings
        assert "the step that names it is another device or heal" in findings[0]
        assert "entry 77 is journal entry 77 (on NetBox device 52" in findings[1]

    def test_an_entry_for_another_heal_fails(self, census):
        findings, _, _ = self._rec(census, after_entries=[_entry(heal="hd-ffffffffffff")],
                                   steps=[_step()])
        assert findings and "heal hd-ffffffffffff" in findings[0], findings

    def test_two_entries_for_one_heal_fail(self, census):
        """One entry per step: a second entry naming the same heal on the same device is
        unmatched."""
        findings, _, _ = self._rec(census, after_entries=[_entry(), _entry(id=78)],
                                   steps=[_step(entry=None)])
        (f,) = findings
        assert "journal entry 78" in f and "no heal step record matches it" in f, f

    def test_an_entry_held_at_the_baseline_needs_no_step(self, census):
        findings, unproven, _ = self._rec(census, before_entries=[_entry(heal="")],
                                          after_entries=[_entry(heal="")])
        assert (findings, unproven) == ([], "")

    def test_a_step_outside_the_window_needs_no_new_entry_and_one_inside_does(self, census):
        early = _step(step="hs-0", at="2026-01-04T08:59:59Z")
        late = _step(step="hs-9", at="2026-01-04T11:00:01Z")
        assert self._rec(census, steps=[early, late])[0] == []
        edge = _step(step="hs-5", at=self.BEFORE)
        (f,) = self._rec(census, steps=[edge])[0]
        assert "heal step hs-5" in f, "a step in the baseline's own second is in the window"

    def test_an_unreadable_step_log_is_unproven_never_a_pass(self, census):
        findings, unproven, _ = self._rec(
            census, after_entries=[_entry()],
            heal=_heal(state="unreadable", error="Default's heal step log could not be read "
                                                 "(OSError: denied)"))
        assert findings == []
        assert "the heal step log is unreadable: Default's heal step log" in unproven

    def test_a_baseline_without_the_journal_is_unproven(self, census):
        before = {"tag": "nmas-managed", "types": {"sites": {
            "total": 1, "objects": ["a"], "tagged": 0, "tagged_objects": []}}}
        findings, unproven, _ = census.reconcile_journal(before, _snapshot(), _heal())
        assert findings == [] and "baseline holds no journal entries" in unproven

    # ── The command: exit codes ─────────────────────────────────────────────────────────────

    def _compare(self, census, monkeypatch, tmp_path, after_entries, heal):
        before = _snapshot(sites=(["a"], []))
        before["taken_at"] = self.BEFORE
        p = tmp_path / "before.json"
        p.write_text(json.dumps(before), encoding="utf-8")
        return TestATeardownThatCannotBeMeasuredHasNotPassed()._main(
            census, monkeypatch, ["--compare", str(p)],
            taken=_snapshot(*after_entries, sites=(["a"], [])), heal=heal)

    def test_the_command_passes_a_matched_pair(self, census, monkeypatch, tmp_path, capsys):
        assert self._compare(census, monkeypatch, tmp_path, [_entry()],
                             _heal(_step())) == census.EXIT_PASS
        assert "journal entries: 1 held, 1 added" in capsys.readouterr().out

    def test_the_command_fails_a_planted_extra(self, census, monkeypatch, tmp_path, capsys):
        assert self._compare(census, monkeypatch, tmp_path, [_entry(), _entry(id=78)],
                             _heal(_step())) == census.EXIT_DIFFERS
        assert "journal entry 78" in capsys.readouterr().out

    def test_the_command_fails_a_heal_with_no_entry(self, census, monkeypatch, tmp_path,
                                                    capsys):
        assert self._compare(census, monkeypatch, tmp_path, [],
                             _heal(_step())) == census.EXIT_DIFFERS
        assert "heal step hs-1" in capsys.readouterr().out

    def test_the_command_is_unproven_on_an_unreadable_step_log(self, census, monkeypatch,
                                                               tmp_path, capsys):
        code = self._compare(census, monkeypatch, tmp_path, [_entry()],
                             _heal(state="unreadable", error="the records database: down"))
        assert code == census.EXIT_UNPROVEN
        out = capsys.readouterr().out
        assert "UNPROVEN - the journal cannot be reconciled" in out and "PASS" not in out

    # ── The reads ────────────────────────────────────────────────────────────────────────────

    def test_the_census_reads_every_entry_and_its_heal_from_the_written_text(
            self, census, monkeypatch):
        """The writer's text, read back: the heal id the census keeps is the one
        `journal.comments` wrote on the first line; a person's entry names none."""
        from modules.heal import journal

        text = journal.comments("Default", "edge-b", {"id": HEAL, "incident": "hi-1"},
                                "healed", link="http://mercury.invalid/h")
        rows = [{"id": 77, "assigned_object_type": "dcim.device", "assigned_object_id": 41,
                 "comments": text},
                {"id": 3, "assigned_object_type": "dcim.device", "assigned_object_id": 41,
                 "comments": "A person's note: replaced the PSU."}]

        def get(session, base, path, **params):
            return rows if path == census.JOURNAL[1] else []

        monkeypatch.setattr("modules.netbox_client._nb_ready",
                            lambda: (True, "", type("S", (), {"get": lambda *a, **k: type(
                                "R", (), {"raise_for_status": lambda self: None})()})(),
                                     "http://nb.invalid"))
        monkeypatch.setattr("modules.netbox_client._nb_get", get)
        got = census.take()["journal"]
        assert got["total"] == 2
        assert {e["id"]: e["heal"] for e in got["entries"]} == {3: "", 77: HEAL}
        assert all("comments" not in e for e in got["entries"]), "never the text"

    def test_a_refused_journal_read_is_unproven_naming_it(self, census, monkeypatch, capsys):
        import requests

        class _Resp:
            status_code = 403

            def json(self):
                return {"detail": "You do not have permission to perform this action."}

        def get(session, base, path, **params):
            if path == census.JOURNAL[1]:
                raise requests.HTTPError(response=_Resp())
            return []

        monkeypatch.setattr("modules.netbox_client._nb_ready",
                            lambda: (True, "", type("S", (), {"get": lambda *a, **k: type(
                                "R", (), {"raise_for_status": lambda self: None})()})(),
                                     "http://nb.invalid"))
        monkeypatch.setattr("modules.netbox_client._nb_get", get)
        monkeypatch.setattr(census.sys, "argv", ["nmas-netbox-census"])
        assert census.main() == census.EXIT_UNPROVEN
        assert "extras/journal-entries/ could not be read (HTTP 403" in capsys.readouterr().out

    def test_the_heal_line_round_trips_and_nothing_else_parses(self):
        from modules.heal import journal

        text = journal.comments("Default", "edge-b", {"id": HEAL}, "healed", link="x")
        assert text.splitlines()[0] == f"Mercury heal {HEAL}"
        assert journal.heal_id(text) == HEAL
        assert journal.heal_id(f"Mercury heal {HEAL}\r\nmore") == HEAL
        for other in ("", None, f"Mercury heal {HEAL} and more", f"A note. Mercury heal {HEAL}",
                      f"note\nMercury heal {HEAL}"):
            assert journal.heal_id(other) == "", other

    def test_the_step_log_s_written_rows_are_read_from_every_network(self, census, monkeypatch):
        from modules.heal import steplog

        written = {"state": "written", "id": 77, "device_id": 41, "heal": HEAL, "words": "w"}
        rows = {"Default": [
            {"row": "act", "id": "hs-1", "decision": HEAL, "device": "edge-b",
             "at": "2026-01-04T10:00:00Z", "records": {"journal": written}},
            {"row": "act", "id": "hs-2", "decision": "hd-2", "device": "edge-b",
             "records": {"journal": {"state": "not_written", "id": None}}},
            {"row": "started", "id": "hs-3", "decision": HEAL, "device": "edge-b"}],
            "Lab": []}
        monkeypatch.setattr("modules.nsot.listref.names", lambda: sorted(rows))
        monkeypatch.setattr(steplog, "read", lambda net: {
            "state": "ok" if rows[net] else "absent", "rows": rows[net], "error": ""})
        got = census.read_heal_steps()
        assert got["state"] == "ok" and got["networks"] == 2
        assert got["steps"] == [_step()], got["steps"]

    def test_an_unreadable_network_or_registry_makes_the_read_unreadable(self, census,
                                                                       monkeypatch):
        from modules.heal import steplog

        monkeypatch.setattr("modules.nsot.listref.names", lambda: ["Default", "Lab"])
        monkeypatch.setattr(steplog, "read", lambda net: (
            {"state": "unreadable", "rows": [], "error": "OSError: denied"} if net == "Lab"
            else {"state": "ok", "rows": [], "error": ""}))
        got = census.read_heal_steps()
        assert got["state"] == "unreadable" and "Lab's heal step log could not be read" in \
            got["error"] and "OSError: denied" in got["error"]

        def broken():
            raise OSError("the registry is unreadable")
        monkeypatch.setattr("modules.nsot.listref.names", broken)
        got = census.read_heal_steps()
        assert got["state"] == "unreadable" and "network registry" in got["error"]
