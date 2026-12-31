"""C724: scheduled credential rotation (modules/nsot/scheduled_rotation.py), on a data folder,
settings file and credential store of this test's own, through the real selection, the real
run (its lock, its record, its checks: device holds, planned restarts), the real Needs
attention source, History's sources and the real routes. The rotation itself is a stand-in
for `rotate_op.run` that records how it was called: the run hands every device to that one
path, so what is held here is WHICH devices reach it, in what order, as whom, and what stops
the run.

- the timer picks exactly the due devices: older than the policy, or never rotated by
  Mercury; not a device whose profile's policy is off, nor one no profile covers;
- the preferred window, the per-run limit (oldest first), and once in any 24 hours;
- never in a no-change window the installation set (C1317: none by default, and then none
  applies; one set holds a run exactly as the lab's backup window did), and a run that
  reaches one stops;
- a held device, one mid-restart (a planned window) and one off its intent are skipped with
  the reason, and the rest still run;
- the first failure stops the run, raises the CRITICAL row naming the device and the stage,
  and the timer starts nothing until a person's run finishes clean, which clears it;
- never two runs at once (the lock), and a second is refused naming the first;
- a policy is set only by a verified person, and is recorded; History draws it, and a
  scheduled rotation's rows say "scheduled rotation (policy set by <person>)".
"""

import calendar
import json
import os
import re
import threading
import time

import pytest

from modules.nsot import scheduled_rotation as SR
from tests.fake_clock import patch_clock

SETTER = "alice@example.invalid"


def _at(text: str) -> float:
    return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))


NOW = _at("2026-10-12T14:00:00Z")      # inside no backup window
DAY = 86400


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    monkeypatch.setattr("modules.config.USER_SETTINGS_FILE", str(tmp_path / "user_settings.json"))
    monkeypatch.setattr("modules.credentials._FILE", str(tmp_path / "credential_profiles.json"))
    return tmp_path


def _policy(days=30, start=0, end=24, most=5, state="on", by=SETTER):
    return {"state": state, "days": days, "window_start": start, "window_end": end,
            "max_per_run": most, "set_by": by, "set_at": "2026-10-01T00:00:00Z",
            "verified": "access"}


DEVICES = [{"hostname": "r1", "role": "router"}, {"hostname": "r2", "role": "router"},
           {"hostname": "r3", "role": "router"}, {"hostname": "s1", "role": "switch"},
           {"hostname": "x9", "role": "firewall"}]


def _states(now=NOW, pols=None, rotations=None, names=("role:router", "role:switch")):
    return SR.device_states(
        now, lists=["Lab"], devices_of=lambda _l: DEVICES,
        rotations=rotations if rotations is not None else {
            "r1": (now - 40 * DAY, SR._iso(now - 40 * DAY)),
            "r2": (now - 5 * DAY, SR._iso(now - 5 * DAY)),
            "s1": (now - 90 * DAY, SR._iso(now - 90 * DAY))},
        pols=pols if pols is not None else {"role:router": _policy(),
                                             "role:switch": _policy(state="off")},
        profile_names=set(names))


class Rotations:
    """`rotate_op.run`'s stand-in: each call recorded; *fail* names a device whose rotation
    is reverted at the fresh login."""

    def __init__(self, fail=()):
        self.calls, self.fail = [], set(fail)

    def __call__(self, list_name, host, **kw):
        from modules.nsot import credential_rotation as cr
        self.calls.append(dict(kw, list=list_name, device=host))
        if host in self.fail:
            return {"device": host, "state": cr.REVERTED, "steps": [
                {"name": "push", "ok": True},
                {"name": "verify_new_credential", "ok": False, "detail": "refused"}]}
        return {"device": host, "state": cr.ROTATED_PERSISTED, "steps": [{"name": "commit",
                                                                         "ok": True}]}


def _plan(_l, host):
    return {"ok": True, "fingerprint": f"fp-{host}"}


CLEAN = {"off_intent": lambda _l, _h: ""}


def _run(monkeypatch, states, **kw):
    monkeypatch.setattr(SR, "device_states", lambda now=None, **_k: states)
    kw.setdefault("plan", _plan)
    kw.setdefault("checks", CLEAN)
    kw.setdefault("now", NOW)
    return SR.run(**kw)


# ---------------------------------------------------------------------------- selection

def test_exactly_the_due_devices():
    states = {s["device"]: s for s in _states()}
    assert {d for d, s in states.items() if s["due"]} == {"r1", "r3"}
    assert states["r3"]["never"] and "never rotated by Mercury" in states["r3"]["words"]
    assert states["r3"]["age_words"] == "never rotated by Mercury"
    assert states["r1"]["age_words"] == "rotated 40 days ago"
    assert not states["r2"]["due"] and states["r2"]["due_at"] == SR._iso(NOW + 25 * DAY)
    # s1 is 90 days old, but its profile's policy is off; x9 has no profile at all.
    assert not states["s1"]["due"] and "policy is off" in states["s1"]["words"]
    assert not states["x9"]["due"] and states["x9"]["profile"] == ""


def test_one_device_s_state_is_its_entry_among_all(monkeypatch):
    """C855: the device page asks for ONE device's state from the row it found, and gets
    exactly that device's entry among every device's, by the same rules: the policy, the
    record's and the repository's rotations, on or off, outside a pilot set, due or not. The
    network's inventory is NOT read (the page judged every device of it to draw one)."""
    rot = {"r1": (NOW - 40 * DAY, SR._iso(NOW - 40 * DAY)),
           "r2": (NOW - 5 * DAY, SR._iso(NOW - 5 * DAY))}
    pols = {"role:router": _policy(), "role:switch": _policy(state="off")}
    pols["role:router"]["devices"] = ["r1", "r3"]                    # r2 is outside the pilot
    monkeypatch.setattr(SR, "policies", lambda: pols)
    monkeypatch.setattr(SR, "last_rotations", lambda: rot)
    monkeypatch.setattr(SR, "committed_rotations",
                        lambda _l: {"r3": (NOW - 60 * DAY, SR._iso(NOW - 60 * DAY))})
    monkeypatch.setattr("modules.credentials.list_profiles",
                        lambda: [{"name": "role:router"}, {"name": "role:switch"}])

    def no_inventory(*_a, **_k):
        raise AssertionError("one device's state read the network's inventory")
    monkeypatch.setattr("modules.device.load_saved_devices", no_inventory)
    every = {s["device"]: s for s in SR.device_states(NOW, lists=["Lab"],
                                                     devices_of=lambda _l: DEVICES)}
    assert {s["outside"] for s in every.values()} == {True, False}
    assert {s["due"] for s in every.values()} == {True, False}
    for dev in DEVICES:
        assert SR.device_state("Lab", dict(dev), now=NOW) == every[dev["hostname"]], dev
    assert SR.device_state("Lab", {"hostname": "", "role": "router"}, now=NOW) is None


def test_a_one_day_policy_makes_a_day_old_credential_due():
    rot = {"r1": (NOW - DAY - 60, ""), "r2": (NOW - 3600, ""), "r3": (NOW - 3600, "")}
    states = _states(pols={"role:router": _policy(days=1)}, rotations=rot)
    assert {s["device"] for s in states if s["due"]} == {"r1"}


def test_the_most_specific_existing_profile_governs():
    assert SR.governing_profile({"role": "router", "site": "hq"},
                                {"default", "site:hq", "role:router"}) == "role:router"
    assert SR.governing_profile({"role": "router", "site": "hq"}, {"default", "site:hq"}) \
        == "site:hq"
    assert SR.governing_profile({"role": "router"}, {"default"}) == "default"
    assert SR.governing_profile({"role": "router"}, set()) == ""


def test_the_preferred_window_and_once_a_day():
    states = _states(pols={"role:router": _policy(start=10, end=12)})
    inside, outside = _at("2026-10-12T11:00:00Z"), _at("2026-10-12T12:00:00Z")
    chosen, waiting = SR.select(states, inside, scheduled=True)
    assert [s["device"] for s in chosen] == ["r3", "r1"]
    chosen, waiting = SR.select(states, outside, scheduled=True)
    assert chosen == [] and all("outside role:router's preferred window" in w["why"]
                                for w in waiting)
    # A person's run takes them outside the window too.
    assert len(SR.select(states, outside, scheduled=False)[0]) == 2
    # Once a UTC day for a scheduled run.
    chosen, waiting = SR.select(states, inside, scheduled=True, ran_today={"role:router"})
    assert chosen == [] and "ran in the last 24 hours" in waiting[0]["why"]


def test_a_window_past_midnight_wraps():
    p = {"window_start": 22, "window_end": 2}
    assert SR.in_window(p, _at("2026-10-12T23:00:00Z"))
    assert SR.in_window(p, _at("2026-10-12T01:00:00Z"))
    assert not SR.in_window(p, _at("2026-10-12T12:00:00Z"))


def test_the_per_run_limit_takes_the_oldest_first():
    rot = {"r1": (NOW - 40 * DAY, SR._iso(NOW - 40 * DAY)),
           "r2": (NOW - 60 * DAY, SR._iso(NOW - 60 * DAY))}
    states = _states(pols={"role:router": _policy(most=2)}, rotations=rot)
    chosen, waiting = SR.select(states, NOW, scheduled=True)
    # r3 was never rotated (first), then the older of r1 and r2.
    assert [s["device"] for s in chosen] == ["r3", "r2"]
    assert [w["device"] for w in waiting] == ["r1"] and "limit of 2" in waiting[0]["why"]


# ---------------------------------------------------------------------------- no-change windows

#: A window as an installation sets one (C1317), through the settings' own write path. The
#: tests that follow held the lab's backup window before it left the product; the same span,
#: configured as a backup's, shows a configured window holds a run exactly as that constant
#: did, so they keep their names.
WINDOW = {"start": "08:30", "end": "09:10", "reason": "a nightly backup"}
#: The window by its span's instants (C3290: a screen draws them in its viewer's zone), on the day
#: the run's own clock is in.
SAID = (r"the daily no-change window \d{4}-\d\d-\d\dT08:30:00Z to \d{4}-\d\d-\d\dT09:10:00Z "
        r"\(a nightly backup\)")


def _set_window(*windows):
    from modules.settings_schema import write_settings
    assert write_settings({"no_change_windows": list(windows)})["ok"]


@pytest.mark.parametrize("at,inside", [("08:29:59", False), ("08:30:00", True),
                                       ("09:09:59", True), ("09:10:00", False)])
def test_the_backup_window_bounds(data, at, inside):
    _set_window(WINDOW)
    assert (SR.in_no_change_window(_at(f"2026-10-12T{at}Z")) == WINDOW) is inside


@pytest.mark.parametrize("at", ["08:29:59", "08:30:00", "08:45:00", "09:09:59", "12:00:00"])
def test_with_no_window_set_none_applies(data, at):
    from modules.settings_schema import get_setting
    assert get_setting("no_change_windows") == [], "floor: the default is none"
    assert SR.in_no_change_window(_at(f"2026-10-12T{at}Z")) is None


def test_with_no_window_set_a_run_at_0845_runs(data, monkeypatch):
    """The span the lab's constant held is nothing to an installation that set none."""
    rot = Rotations()
    got = _run(monkeypatch, _states(), trigger="scheduled", rotate=rot,
               now=_at("2026-10-12T08:45:00Z"))
    assert got["state"] == "done", got
    assert [c["device"] for c in rot.calls] == ["r3", "r1"]


def test_no_run_starts_in_the_backup_window(data, monkeypatch):
    _set_window(WINDOW)
    rot = Rotations()
    got = _run(monkeypatch, _states(), trigger="scheduled", rotate=rot,
               now=_at("2026-10-12T08:45:00Z"))
    assert got["state"] == "refused" and re.search(f"inside {SAID}: no run starts then",
                                                   got["error"])
    assert rot.calls == []
    assert SR.runs()["rows"][-1]["state"] == "refused"


def test_a_run_that_reaches_the_backup_window_stops_there(data, monkeypatch):
    _set_window(WINDOW)
    rot = Rotations()
    times = iter([_at("2026-10-12T08:29:00Z")] * 4 + [_at("2026-10-12T08:31:00Z")] * 20)
    got = _run(monkeypatch, _states(), trigger="request", actor=SETTER, rotate=rot,
               clock=lambda: next(times))
    assert [c["device"] for c in rot.calls] == ["r3"]
    assert [n["device"] for n in got["not_reached"]] == ["r1"]
    assert re.search(f"stopped at {SAID}", got["error"]), got["error"]


def test_the_run_s_own_clock_moves_and_stops_at_the_backup_window(data, monkeypatch):
    """C727: the run's clock was frozen at the tick that started it (the host, 2026-10-13: the
    run's finish read its start), so with no clock passed in, a run reaching 08:30 UTC would
    not stop. Here the wall clock moves two minutes a rotation, from 08:28:30."""
    _set_window(WINDOW)
    wall = {"t": 1_000_000.0}
    patch_clock(monkeypatch, SR, now=lambda: wall["t"])

    class Slow(Rotations):
        def __call__(self, list_name, host, **kw):
            wall["t"] += 120
            return super().__call__(list_name, host, **kw)

    rot = Slow()
    start = _at("2026-10-12T08:28:30Z")
    states = _states()
    monkeypatch.setattr(SR, "device_states", lambda now=None, **_k: states)
    got = SR.run(trigger="request", actor=SETTER, now=start, rotate=rot, plan=_plan,
                 checks=CLEAN)
    assert [c["device"] for c in rot.calls] == ["r3"]
    assert [n["device"] for n in got["not_reached"]] == ["r1"]
    assert re.search(f"stopped at {SAID}", got["error"]), got["error"]
    assert got["finished"] != got["started"], "the run's finish is its own time"


# ---------------------------------------------------------------------------- checks before each

def test_a_held_device_is_skipped_and_the_rest_run(data, monkeypatch):
    """A hold another operation takes AFTER the timer's run started (here, on r1 while r3
    rotates) skips that device alone, at its turn. A hold already there when the run would
    start refuses the timer's run (C2030, below); a person's run skips it alone (below)."""
    from modules.nsot import device_ops
    taken, done = threading.Event(), threading.Event()

    def other():
        with device_ops.hold("Lab", "r1", "deploy", "bob@example.invalid"):
            taken.set()
            done.wait(10)

    class HoldsR1WhileR3Rotates(Rotations):
        def __call__(self, list_name, host, **kw):
            if host == "r3":
                threading.Thread(target=other, daemon=True).start()
                assert taken.wait(5)
            return super().__call__(list_name, host, **kw)

    rot = HoldsR1WhileR3Rotates()
    try:
        got = _run(monkeypatch, _states(), trigger="scheduled", rotate=rot)
    finally:
        done.set()
    assert [c["device"] for c in rot.calls] == ["r3"]
    (skip,) = got["skipped"]
    assert skip["device"] == "r1" and "held by another operation" in skip["why"]
    assert got["state"] == "done"


def _held_by_another_process(data, host, operation="save",
                             actor="person@example.invalid",
                             detail="write memory, then the saved config"):
    """A CHILD PROCESS holding *host* in Lab (a person's Save All in another worker, or the
    host shell), in the data folder *data*; kill it to release."""
    import subprocess
    import sys

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = ("import sys, time\n"
            f"sys.path.insert(0, {root!r})\n"
            "from modules import config\n"
            f"config.DATA_DIR = {str(data)!r}\n"
            "from modules.nsot import device_ops as D\n"
            f"D.acquire('Lab', {host!r}, {operation!r}, {actor!r}, detail={detail!r})\n"
            "print('held', flush=True)\n"
            "time.sleep(60)\n")
    child = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True,
                             env=dict(os.environ))
    assert child.stdout.readline().strip() == "held"
    return child


def test_the_timer_starts_no_run_while_another_operation_holds_a_device_it_would_rotate(
        data, monkeypatch):
    """C2030 (2): 2026-10-28's race began with the timer's run starting while a person's
    Save All was working through the fleet. A device the run would rotate held by another
    operation, in ANOTHER PROCESS, when the timer's run would start: the run is refused,
    naming the device and its holder, nothing is rotated, and the refusal decides nothing (the
    next tick tries again); with the hold gone, the next run rotates."""
    pytest.importorskip("fcntl")
    rot = Rotations()
    child = _held_by_another_process(data, "r1")
    try:
        got = _run(monkeypatch, _states(), trigger="scheduled", rotate=rot)
    finally:
        child.kill()
        child.wait(5)
    assert rot.calls == [] and got["state"] == "refused" and not got["ok"]
    assert got["error"].startswith(
        "held by another operation: r1 is being saved (write memory) by "
        "person@example.invalid"), got["error"]
    assert ("the timer starts no run while another operation holds a device it would "
            "rotate (2 due); the next tick, in 5 min, tries again. Nothing was sent") \
        in got["error"]
    row = SR.runs()["rows"][-1]
    assert row["state"] == "refused" and SR.last_decisive() is None and SR.halted() is None
    again = _run(monkeypatch, _states(), trigger="scheduled", rotate=rot)
    assert again["state"] == "done" and [c["device"] for c in rot.calls] == ["r3", "r1"]


def test_a_persons_run_still_skips_a_held_device_alone(data, monkeypatch):
    """A person's Rotate due devices now is not the timer: a device held when it starts is
    skipped at its turn, named, and the rest run."""
    from modules.nsot import device_ops
    rot = Rotations()
    with device_ops.hold("Lab", "r3", "deploy", "bob@example.invalid"):
        got = _run(monkeypatch, _states(), trigger="request", actor=SETTER, rotate=rot)
    assert [c["device"] for c in rot.calls] == ["r1"]
    (skip,) = got["skipped"]
    assert skip["device"] == "r3" and "held by another operation" in skip["why"]
    assert got["state"] == "done"


def test_a_device_mid_restart_is_skipped(data, monkeypatch):
    from modules import restarts
    now = time.time()
    # The planned window is real time (restarts reads the clock); the test's store sets no
    # no-change window, so none applies at any hour (C982, C1317).
    assert restarts.record_planned(["r1"], now - 60, now + 600, by=SETTER,
                                   why="a planned reload for this test", via="test",
                                   list_name="Lab")["ok"]
    rot = Rotations()
    got = _run(monkeypatch, _states(now=now), trigger="request", actor=SETTER, rotate=rot,
               now=now)
    assert [c["device"] for c in rot.calls] == ["r3"]
    (skip,) = got["skipped"]
    assert skip["device"] == "r1" and "planned restart window covers it" in skip["why"]


def test_off_intent_and_unreachable_are_skipped_with_the_reason(data, monkeypatch):
    rot = Rotations()
    got = _run(monkeypatch, _states(), trigger="scheduled", rotate=rot,
               checks={"off_intent": lambda _l, h: "off its intent: 2 lines" if h == "r3"
                       else ""},
               plan=lambda _l, h: {"ok": False, "error": "timed out"} if h == "r1"
               else _plan(_l, h))
    assert rot.calls == []
    why = {s["device"]: s["why"] for s in got["skipped"]}
    assert why["r3"] == "off its intent: 2 lines"
    assert "unreachable" in why["r1"] and "timed out" in why["r1"]
    assert SR.runs()["rows"][-1]["skipped"] == got["skipped"]


# ---------------------------------------------------------------------------- what the rotation is told

def test_each_rotation_is_the_device_page_path_named_as_scheduled(data, monkeypatch):
    rot = Rotations()
    got = _run(monkeypatch, _states(), trigger="scheduled", rotate=rot)
    assert got["state"] == "done" and [r["device"] for r in got["rotated"]] == ["r3", "r1"]
    for c in rot.calls:
        assert c["actor"] == SETTER and c["source"] == "scheduled_rotation"
        assert c["via"] == f"scheduled rotation (policy set by {SETTER})"
        assert c["fingerprint"] == f"fp-{c['device']}" and c["actor_kind"] == "policy"
    rot2 = Rotations()
    _run(monkeypatch, _states(), trigger="request", actor="carol@example.invalid", rotate=rot2)
    assert all(c["actor"] == "carol@example.invalid" and c["actor_kind"] == "person"
               and c["via"].endswith("run now by carol@example.invalid") for c in rot2.calls)


def test_rotate_op_run_passes_the_words_to_the_record_and_the_commit(monkeypatch):
    """`rotate_op.run` hands *via*, *actor_kind* and *source* to `credential_rotation`, so the
    record and the commit carry them; a manual rotation's are unchanged."""
    from modules.nsot import credential_rotation as cr
    from modules.nsot import rotate_op
    seen = []
    monkeypatch.setattr(cr, "rotate", lambda l, h, **kw: seen.append(kw) or
                        {"state": cr.REVERTED})
    rotate_op.run("Lab", "r1", actor=SETTER, fingerprint="fp", via="scheduled rotation (x)",
                  actor_kind="policy", source="scheduled_rotation")
    rotate_op.run("Lab", "r1", actor=SETTER, fingerprint="fp")
    assert (seen[0]["via"], seen[0]["actor_kind"], seen[0]["source"]) == \
        ("scheduled rotation (x)", "policy", "scheduled_rotation")
    assert (seen[1]["via"], seen[1]["actor_kind"], seen[1]["source"]) == \
        ("device page", "person", "rotation")


# ---------------------------------------------------------------------------- the first failure

def test_the_first_failure_stops_the_run_and_raises_the_row(data, monkeypatch):
    from modules import attention as A
    rot = Rotations(fail={"r3"})
    got = _run(monkeypatch, _states(), trigger="scheduled", rotate=rot)
    assert [c["device"] for c in rot.calls] == ["r3"]            # r1 never reached
    assert got["state"] == "stopped"
    assert got["failed"]["device"] == "r3" and got["failed"]["stage"] == "verify_new_credential"
    assert [n["device"] for n in got["not_reached"]] == ["r1"]

    res = A.scheduled_rotation_source()
    (row,) = res["rows"]
    assert row["level"] == "danger" and row["devices"] == ["r3"]
    assert "r3 failed at verify_new_credential" in row["what"]

    # The timer starts nothing while it stands...
    rot2 = Rotations()
    got2 = _run(monkeypatch, _states(), trigger="scheduled", rotate=rot2)
    assert got2["state"] == "refused" and "the timer starts no run" in got2["error"]
    assert rot2.calls == []
    assert A.scheduled_rotation_source()["rows"]                   # a refusal clears nothing
    # ...and a person's run that finishes clean clears it.
    got3 = _run(monkeypatch, _states(), trigger="request", actor=SETTER, rotate=Rotations())
    assert got3["state"] == "done"
    assert A.scheduled_rotation_source()["rows"] == []


def test_the_row_is_declared_with_how_it_clears():
    from modules import attention as A
    assert ("scheduled_rotation", "stopped") in A.ROW_KINDS
    assert A.CLEARS[("scheduled_rotation", "stopped")][0] == ("resolves",)
    assert A.scheduled_rotation_source in A.SOURCES


# ---------------------------------------------------------------------------- one at a time

def test_never_two_runs_at_once(data, monkeypatch):
    rot = Rotations()
    with SR.RunLock("bob@example.invalid", "request"):
        got = _run(monkeypatch, _states(), trigger="scheduled", rotate=rot)
    assert got["state"] == "refused" and rot.calls == []
    assert "another scheduled rotation run is going" in got["error"]
    assert "bob@example.invalid" in got["error"]
    # Released, the next run goes.
    assert _run(monkeypatch, _states(), trigger="scheduled", rotate=rot)["state"] == "done"


# ------------------------------------------- every due device, one after another (2026-10-13)

def _three_due():
    """r3 never rotated, r1 40 days, r2 5 days: all due under a 1-day policy with no cap, the
    queue oldest password first."""
    return _states(pols={"role:router": _policy(days=1, most=None)})


class Pushes:
    """The post-commit hooks' one spy: what was PUSHED (a held repository fires once, at the
    run's end)."""

    def __init__(self, monkeypatch):
        from modules.nsot import hooks
        self.seen, self.done = [], threading.Event()
        monkeypatch.setattr(hooks, "ensure_default_hooks", lambda: None)
        monkeypatch.setattr(hooks, "_hooks", [{"name": "spy", "timeout": 5,
                                                "func": self._spy}])

    def _spy(self, ctx):
        self.seen.append(ctx)
        self.done.set()
        return {"ok": True}

    def wait(self):
        self.done.wait(5)                     # the hooks fire on a thread: bounded, 5 s
        return self.seen


class CommittingRotations(Rotations):
    """Rotations that also COMMIT as the rotation's own commit publishes: one context a
    device into the list's repository, its golden tag beside it."""

    def __call__(self, list_name, host, **kw):
        from modules.config import list_data_path
        from modules.nsot import credential_rotation as cr, hooks
        out = super().__call__(list_name, host, **kw)
        if out["state"] == cr.ROTATED_PERSISTED:
            hooks.run_post_commit({"repo": os.path.join(list_data_path(list_name), "config_repo"),
                                   "sha": f"sha-{host}", "tags": [f"golden/{host}/t"],
                                   "devices": [host], "list_name": list_name})
        return out


def test_three_due_and_the_second_fails(data, monkeypatch):
    """First recorded, second reverted (as today), third not started, the halt raised, and
    the first's commit pushed at the stop."""
    pushes = Pushes(monkeypatch)
    rot = CommittingRotations(fail={"r1"})
    got = _run(monkeypatch, _three_due(), trigger="request", actor=SETTER, rotate=rot)
    assert [c["device"] for c in rot.calls] == ["r3", "r1"]
    assert [r["device"] for r in got["rotated"]] == ["r3"]
    assert got["state"] == "stopped" and got["failed"]["device"] == "r1"
    assert [n["device"] for n in got["not_reached"]] == ["r2"]
    assert SR.halted(SR.runs()["rows"]) is not None
    (pushed,) = pushes.wait()
    assert pushed["devices"] == ["r3"] and pushed["tags"] == ["golden/r3/t"]


def test_all_due_rotated_one_after_another_and_pushed_once(data, monkeypatch):
    pushes = Pushes(monkeypatch)
    rot = CommittingRotations()
    got = _run(monkeypatch, _three_due(), trigger="request", actor=SETTER, rotate=rot)
    assert got["state"] == "done"
    assert [r["device"] for r in got["rotated"]] == ["r3", "r1", "r2"]   # oldest first
    (pushed,) = pushes.wait()                                            # ONE push
    assert pushed["devices"] == ["r1", "r2", "r3"] and pushed["sha"] == "sha-r2"
    assert pushed["tags"] == ["golden/r3/t", "golden/r1/t", "golden/r2/t"]


def test_a_cap_of_two_with_three_due_leaves_the_third_due(data, monkeypatch):
    states = _states(pols={"role:router": _policy(days=1, most=2)})
    rot = Rotations()
    got = _run(monkeypatch, states, trigger="request", actor=SETTER, rotate=rot)
    assert [r["device"] for r in got["rotated"]] == ["r3", "r1"]
    assert [w["device"] for w in got["waiting"]] == ["r2"]
    assert "limit of 2 a run" in got["waiting"][0]["why"]


def test_a_person_s_run_while_the_timer_holds_the_policy_is_refused(data, monkeypatch):
    rot = Rotations()
    with SR.RunLock("the timer", "scheduled"):
        got = _run(monkeypatch, _three_due(), trigger="request", actor=SETTER, rotate=rot)
    assert got["state"] == "refused" and rot.calls == []
    assert "the timer" in got["error"], got["error"]


def test_a_blank_cap_is_no_cap_and_says_so(data):
    _profile()
    got = SR.set_policy("role:router", {"state": "on", "days": "1", "max_per_run": ""},
                        actor=SETTER, verified="access", person=True)
    assert got["ok"] and "max_per_run" not in got["policy"], got
    assert "every due device a run" in got["words"]


# ---------------------------------------------------------------------------- the policy

def _files(data):
    """Every file of the temporary store by path and bytes (the profiles, the policies, the
    settings and the runs record): a form, a card or the page drawn writes none of them, and
    no run starts as it draws."""
    return {str(p): p.read_bytes() for p in sorted(data.rglob("*")) if p.is_file()}


def _profile(name="role:router"):
    from modules import credentials
    credentials.save_profile(name, username="netops", password="Prof-Pass-5531")


def test_a_policy_needs_a_verified_person(data):
    _profile()
    for person, verified in ((False, "access"), (True, "none")):
        got = SR.set_policy("role:router", {"state": "on", "days": "1"}, actor=SETTER,
                            verified=verified, person=person)
        assert not got["ok"] and "verified person" in got["error"]
    assert SR.policies() == {}
    got = SR.set_policy("role:router", {"state": "on", "days": "1", "window_start": "0",
                                        "window_end": "24", "max_per_run": "2"},
                        actor=SETTER, verified="access", person=True)
    assert got["ok"] and got["words"] == "every 1 day, any hour, at most 2 a run"
    assert SR.policies()["role:router"]["set_by"] == SETTER
    (rec,) = [json.loads(l) for l in (data / "credential_changes.jsonl").read_text().splitlines()]
    assert rec["action"] == "rotation_policy" and rec["actor"] == SETTER
    assert rec["policy"] == got["words"]


def test_a_policy_limited_to_named_devices_covers_only_those(data):
    """A pilot set (the walk, 2026-10-12: every lab device follows `default`, and s3 must never
    be rotated unattended): named devices only; the rest say so and are never due."""
    _profile()
    got = SR.set_policy("role:router", {"state": "on", "days": "1", "devices": "r2, r3"},
                        actor=SETTER, verified="access", person=True)
    assert got["ok"] and got["policy"]["devices"] == ["r2", "r3"]
    assert got["words"].endswith("every due device a run, only r2, r3")
    states = {s["device"]: s for s in _states(pols={"role:router": got["policy"]})}
    assert states["r3"]["due"] and not states["r1"]["due"]
    assert "names other devices (r2, r3), not this one" in states["r1"]["words"]
    bad = SR.set_policy("role:router", {"state": "on", "devices": "r2; rm"}, actor=SETTER,
                        verified="access", person=True)
    assert not bad["ok"] and "is not a device name" in bad["error"]


def test_a_policy_keeps_its_reason_in_its_words_and_its_record(data):
    """C1663 (the operator, 2026-10-24): a policy says why it is as it is, one line kept with
    the policy and in its words, the record History draws."""
    _profile()
    got = SR.set_policy("role:router", {"state": "on", "days": "7", "max_per_run": "5",
                                        "devices": "r1, r3, r2",
                                        "why": "  pilot set proven;\n s3 excluded  "},
                        actor=SETTER, verified="access", person=True)
    assert got["ok"], got
    assert got["policy"]["why"] == "pilot set proven; s3 excluded"
    assert got["words"] == ("every 7 days, any hour, at most 5 a run, only r1, r2, r3 "
                            "(why: pilot set proven; s3 excluded)")
    (rec,) = [json.loads(l) for l in (data / "credential_changes.jsonl").read_text().splitlines()]
    assert rec["policy"] == got["words"]
    one = SR.set_policy("role:router", {"state": "on", "days": "1", "why": "x" * 300},
                        actor=SETTER, verified="access", person=True)
    assert one["ok"] and one["words"].startswith("every 1 day, any hour"), one
    none = SR.set_policy("role:router", {"state": "on", "days": "1"}, actor=SETTER,
                         verified="access", person=True)
    assert none["ok"] and "why" not in none["policy"] and "(why" not in none["words"], none


@pytest.mark.parametrize("why", ["x" * 301, "bell\x07here"], ids=["too-long", "not-printable"])
def test_a_reason_of_the_wrong_shape_changes_nothing(data, why):
    _profile()
    got = SR.set_policy("role:router", {"state": "on", "why": why}, actor=SETTER,
                        verified="access", person=True)
    assert not got["ok"] and "one printable line of at most 300" in got["error"], got
    assert "nothing was changed" in got["error"] and SR.policies() == {}


def test_the_policy_cell_counts_its_scope_and_names_the_rest(data, monkeypatch):
    """The operator, 2026-10-13: the cell said "9 devices" where the scope named 8 (s3 left
    out). The devices in the scope are counted; the profile's others are counted apart."""
    pol = dict(_policy(days=1), devices=["r1", "r2"])
    states = _states(pols={"role:router": pol})
    monkeypatch.setattr(SR, "device_states", lambda now=None, **_k: states)
    monkeypatch.setattr(SR, "policies", lambda: {"role:router": pol})
    monkeypatch.setattr("modules.credentials.list_profiles",
                        lambda: [{"name": "role:router"}, {"name": "role:switch"}])
    p = SR.page_view(NOW)["profiles"]["role:router"]
    assert p["devices"] == 2 and p["outside"] == 1, p               # r1, r2 in; r3 outside
    # C1676: the left-out device is named, never a parenthesis read as one of the scope's.
    assert p["left_out"] == ["r3"] and p["left_out_words"] == "r3 left out by the policy", p
    assert SR.left_out_words(["r9", "r8", "r7"]) == "r7, r8, r9 left out by the policy"
    assert SR.left_out_words([f"r{n}" for n in range(5)]) == "5 devices left out by the policy"
    assert SR.left_out_words([]) == ""


def test_a_credential_s_age_reads_the_repository_s_rotation_commits(monkeypatch, tmp_path):
    """The rotation record began after the first rotations (on the host, 2026-10-12, it held
    s1's and r2's while the repository held every device's from 2026-09-21): the age is the
    newest of the record's and the repository's."""
    log_out = ("1790000000\t2026-09-21T18:35:49+00:00\tcredential: r3 rotated to a "
               "device-generated type-9 secret\n"
               "1780000000\t2026-05-28T00:00:00+00:00\tcredential: r3 rotated to a "
               "device-generated type-9 secret\n"
               "1790000500\t2026-09-21T18:44:09+00:00\tgolden: baseline 2 device(s)\n")
    monkeypatch.setattr("modules.nsot.repo.git", lambda repo, *a: (0, log_out, ""))
    (tmp_path / "config_repo" / ".git").mkdir(parents=True)
    monkeypatch.setattr("modules.config.list_data_path", lambda name: str(tmp_path))
    assert SR.committed_rotations("Lab") == {"r3": (1790000000, "2026-09-21T18:35:49+00:00")}
    monkeypatch.setattr("modules.config.list_data_path", lambda name: str(tmp_path / "none"))
    assert SR.committed_rotations("Absent") == {}, "an absent repository is read as none"
    assert not (tmp_path / "none").exists(), "a read created a list"
    monkeypatch.setattr("modules.config.list_data_path", lambda name: str(tmp_path))
    monkeypatch.setattr(SR, "last_rotations", lambda: {"r2": (1795000000, "x")})
    states = {s["device"]: s for s in SR.device_states(
        1795000000 + 3600, lists=["Lab"], devices_of=lambda _l: DEVICES,
        pols={"role:router": _policy(days=1)}, profile_names={"role:router"})}
    assert not states["r3"]["never"] and states["r3"]["rotated_at"].startswith("2026-09-21")
    assert states["r1"]["never"] and not states["r2"]["due"]


def test_a_bad_policy_is_refused_naming_the_field(data):
    _profile()
    got = SR.set_policy("role:router", {"state": "on", "days": "0"}, actor=SETTER,
                        verified="access", person=True)
    assert not got["ok"] and "days is 1 or more, not 0" in got["error"]
    got = SR.set_policy("role:router", {"state": "on", "max_per_run": "0"}, actor=SETTER,
                        verified="access", person=True)
    assert not got["ok"] and "max per run is 1 or more, not 0" in got["error"]
    got = SR.set_policy("role:nope", {"state": "on"}, actor=SETTER, verified="access",
                        person=True)
    assert not got["ok"] and "no profile is named" in got["error"]
    assert SR.policies() == {}


def test_how_often_and_how_many_have_no_program_maximum(data):
    """The operator, 2026-10-27: limits belong to the customer. Ten years and more between
    rotations, and more than a thousand devices a run, are set; the hours stay a clock's."""
    _profile()
    got = SR.set_policy("role:router", {"state": "on", "days": "36500", "max_per_run": "5000"},
                        actor=SETTER, verified="access", person=True)
    assert got["ok"], got
    pol = SR.policies()["role:router"]
    assert pol["days"] == 36500 and pol["max_per_run"] == 5000
    got = SR.set_policy("role:router", {"state": "on", "window_start": "24"}, actor=SETTER,
                        verified="access", person=True)
    assert not got["ok"] and "window start is between 0 and 23" in got["error"]


@pytest.fixture
def client(data, monkeypatch):
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    (data / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(data / "lab"))
    import app as A
    return A.app.test_client()


def test_the_route_sets_it_and_the_tab_draws_it(client, data):
    _profile()
    r = client.post("/v2/credentials/profiles/policy",
                    data={"name": "role:router", "state": "on", "days": "1",
                          "window_start": "0", "window_end": "24", "max_per_run": "3"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200, html[:400]
    assert "rotation policy: every 1 day, any hour, at most 3 a run" in html
    assert "Rotate due devices now…" in html and "Scheduled rotation" in html
    from modules import history_sources as H
    (e,) = H.credential_profiles({"device": "", "since": None})["events"]
    assert "rotation policy set: every 1 day" in e["what"]


@pytest.mark.real_identity
def test_the_route_refuses_anyone_but_a_person(client, data):
    _profile()
    r = client.post("/v2/credentials/profiles/policy",
                    data={"name": "role:router", "state": "on", "days": "1"})
    assert r.status_code in (401, 403)
    assert SR.policies() == {}


def test_the_timer_runs_only_when_a_policy_is_due_in_its_window(data, monkeypatch):
    ran = []
    monkeypatch.setattr(SR, "run", lambda **kw: ran.append(kw) or {"state": "done"})
    states = _states()
    monkeypatch.setattr(SR, "device_states", lambda now=None, **_k: states)
    monkeypatch.setattr(SR, "policies", lambda: {})
    assert SR.tick(NOW)["state"] == "idle" and ran == []          # no policy: nothing
    monkeypatch.setattr(SR, "policies", lambda: {"role:router": _policy(start=13, end=15)})
    _set_window({"start": "13:30", "end": "13:50"})
    assert SR.tick(_at("2026-10-12T13:40:00Z"))["state"] == "idle"  # a no-change window
    assert SR.tick(_at("2026-10-12T16:00:00Z"))["state"] == "idle"  # outside its window
    assert ran == []
    SR.tick(NOW)
    assert ran == [{"trigger": "scheduled", "now": NOW}]


def test_the_commit_s_source_is_a_workflow_name_the_repository_accepts():
    """The host, 2026-10-12 23:56 UTC: s1 was rotated on the device and its commit refused,
    "source 'scheduled-rotation' is not a workflow name", because every test stubbed the
    commit. The slug is held to the repository's own rule, and the words for it exist."""
    from modules import device_list
    from modules.nsot import repo
    assert repo.SOURCE_SLUG.match(SR.SOURCE), SR.SOURCE
    assert device_list.SOURCE_WORDS[SR.SOURCE] == "a scheduled rotation"


def test_a_halt_clears_once_the_failed_device_s_rotation_is_committed(monkeypatch):
    """The host, 2026-10-13: s1's credential was recovered into the store (no commit), so the
    halt stood; it clears when s1's rotation is COMMITTED after the stop, never on the store
    alone, and a later clean run still clears it as before."""
    stop = {"run": "1", "trigger": "scheduled", "state": "stopped",
            "finished": "2026-10-12T23:56:40Z",
            "failed": {"device": "s1", "list": "Lab", "stage": "commit"}}
    commits = {}
    monkeypatch.setattr(SR, "committed_rotations", lambda name: commits)
    assert SR.halted([stop]) is stop                                   # nothing committed
    commits["s1"] = (SR._epoch("2026-10-12T20:00:00Z"), "")
    assert SR.halted([stop]) is stop                                   # committed BEFORE it
    assert SR.halted([stop, {"run": "2", "state": "refused"}]) is stop   # refused is no run
    commits["s1"] = (SR._epoch("2026-10-13T01:00:06Z"), "")
    assert SR.halted([stop]) is None                                   # settled after it
    commits.clear()
    assert SR.halted([stop, {"run": "2", "state": "done", "rotated": ["r2"]}]) is None  # clean


class TestTheSecondStrike:
    """C1168, the operator's decision (2026-10-18 UTC): a stop clears automatically once its
    failed device's rotation is committed (the first strike); but if the TIMER halts again with
    no clean run between, automatic clearing is off, and only a clean run clears it until one
    happens. The timer starts no run while halted, so a timer stop whose previous decisive run
    is also a stop is one that followed an automatic clear."""

    @staticmethod
    def _stop(run, device, finished, trigger="scheduled"):
        return {"run": run, "trigger": trigger, "state": "stopped", "finished": finished,
                "failed": {"device": device, "list": "Lab", "stage": "persist"}}

    def test_a_second_timer_stop_stands_though_its_device_is_settled(self, monkeypatch):
        first = self._stop("1", "s1", "2026-10-12T23:56:40Z")
        second = self._stop("2", "r2", "2026-10-13T23:56:40Z")
        commits = {"s1": (SR._epoch("2026-10-13T01:00:06Z"), ""),
                   "r2": (SR._epoch("2026-10-14T01:00:00Z"), "")}
        monkeypatch.setattr(SR, "committed_rotations", lambda name: commits)
        assert SR.halted([first]) is None                                  # strike one clears
        assert SR.halted([first, second]) is second, "the second strike cleared itself"
        assert SR.halted([first, {"run": "x", "state": "refused"}, second]) is second

    def test_a_clean_run_between_resets_the_count(self, monkeypatch):
        first = self._stop("1", "s1", "2026-10-12T23:56:40Z")
        second = self._stop("3", "r2", "2026-10-14T23:56:40Z")
        commits = {"r2": (SR._epoch("2026-10-15T01:00:00Z"), "")}
        monkeypatch.setattr(SR, "committed_rotations", lambda name: commits)
        clean = {"run": "2", "trigger": "scheduled", "state": "done", "rotated": ["r1"],
                 "finished": "2026-10-13T23:56:40Z"}
        assert SR.halted([first, clean, second]) is None               # a first strike again
        # The operator, 2026-10-18 UTC: a clean run rotates at least one device; a run that
        # found nothing due is not one, so it does not reset the count either.
        nothing = {"run": "2", "trigger": "scheduled", "state": "nothing_due",
                   "finished": "2026-10-13T23:56:40Z"}
        assert SR.halted([first, nothing, second]) is second

    def test_a_run_that_found_nothing_due_does_not_clear_a_halt(self, monkeypatch):
        """C1168 (b), the operator's decision 2026-10-18 UTC: a clean run must rotate at least
        one device and finish without failure; a nothing-due run, or a done run that rotated
        none, leaves the halt standing (it still counts for the 24-hour rule)."""
        stop = self._stop("1", "s1", "2026-10-12T23:56:40Z")
        monkeypatch.setattr(SR, "committed_rotations", lambda name: {})
        nothing = {"run": "2", "trigger": "request", "state": "nothing_due",
                   "finished": "2026-10-13T10:00:00Z"}
        empty = {"run": "3", "trigger": "request", "state": "done", "rotated": [],
                 "finished": "2026-10-13T11:00:00Z"}
        rotated = {"run": "4", "trigger": "request", "state": "done", "rotated": ["r2"],
                   "finished": "2026-10-13T12:00:00Z"}
        assert SR.halted([stop, nothing]) is stop, "a nothing-due run cleared the halt"
        assert SR.halted([stop, empty]) is stop, "a run that rotated none cleared the halt"
        assert SR.halted([stop, nothing, rotated]) is None              # the control
        assert SR.last_decisive([stop, nothing]) is nothing             # the 24-hour rule's

    def test_a_halt_standing_after_a_nothing_due_run_keeps_its_row(self, monkeypatch):
        """The halt that still stands after a nothing-due run is still a Needs attention row,
        about the stop: never a halt with no row."""
        from modules import attention
        stop = self._stop("1", "s1", "2026-10-12T23:56:40Z")
        monkeypatch.setattr(SR, "committed_rotations", lambda name: {})
        nothing = {"run": "2", "trigger": "request", "state": "nothing_due",
                   "finished": "2026-10-13T10:00:00Z"}
        got = attention.scheduled_rotation_source(found={"state": "ok",
                                                         "rows": [stop, nothing]})
        assert len(got["rows"]) == 1, "the halt stands with no row"
        assert got["rows"][0]["id"].endswith("run:1") and "s1" in got["rows"][0]["what"]

    def test_a_halt_on_a_device_that_left_management_links_history_not_its_name(
            self, monkeypatch):
        """C1476's member (4), the operator's question c1476-halt-retired, recommended (a):
        the halt still stands (C1168's rules unchanged), but a device retired after the stop
        cannot be settled, so the row says so, names no device (a new device of the name
        inherits nothing) and links the run on History."""
        from modules import attention
        from modules.nsot import retire
        stop = self._stop("1", "s1", "2026-10-12T23:56:40Z")
        monkeypatch.setattr(SR, "committed_rotations", lambda name: {})

        def rows(cut_at):
            monkeypatch.setattr(retire, "name_cuts", lambda l: {"s1": {
                "name": "s1", "at": cut_at, "epoch": SR._epoch(cut_at), "why": "retired"}}
                if l == "Lab" else {})
            (r,) = attention.scheduled_rotation_source(found={"state": "ok",
                                                              "rows": [stop]})["rows"]
            return r
        before = rows("2026-10-01T00:00:00Z")
        assert before["action"]["href"] == "/v2/device/s1", "the control: retired before it"
        got = rows("2026-10-13T08:00:00Z")
        assert "has since left management" in got["what"] and got["devices"] == []
        assert got["action"]["href"] == "/v2/history?kind=rotation"
        assert "only a clean run clears this" in got["cause"]
        assert SR.halted([stop]) is stop, "the halt itself is unchanged"

    def test_a_person_s_run_that_stops_is_not_the_timer_halting_again(self, monkeypatch):
        """The rule names the timer: a person's Rotate due devices now that stops after a stop
        is a stop of its own, cleared by its device's commit as the first was."""
        first = self._stop("1", "s1", "2026-10-12T23:56:40Z")
        theirs = self._stop("2", "r2", "2026-10-13T10:00:00Z", trigger="request")
        commits = {"r2": (SR._epoch("2026-10-13T11:00:00Z"), "")}
        monkeypatch.setattr(SR, "committed_rotations", lambda name: commits)
        assert SR.halted([first, theirs]) is None

    def test_the_second_strike_s_row_says_only_a_clean_run_clears_it(self, monkeypatch):
        from modules import attention
        first = self._stop("1", "s1", "2026-10-12T23:56:40Z")
        second = self._stop("2", "r2", "2026-10-13T23:56:40Z")
        commits = {"s1": (SR._epoch("2026-10-13T01:00:06Z"), ""),
                   "r2": (SR._epoch("2026-10-14T01:00:00Z"), "")}
        monkeypatch.setattr(SR, "committed_rotations", lambda name: commits)
        got = attention.scheduled_rotation_source(found={"state": "ok",
                                                         "rows": [first, second]})
        assert len(got["rows"]) == 1, "the second strike raised no row"
        (r,) = got["rows"]
        assert r["id"].endswith("run:2"), r["id"]           # each halt its own row
        assert "second" in r["cause"] and "only a clean run" in r["cause"], r["cause"]


def test_a_scheduled_run_after_midnight_does_not_take_a_second_device(data, monkeypatch):
    """The host, 2026-10-12: the timer took s1 at 23:56 UTC; under "once a UTC day" its tick
    after 00:00 would have taken r2 too. One scheduled run per policy in any 24 hours."""
    ran = []
    monkeypatch.setattr(SR, "run", lambda **kw: ran.append(kw) or {"state": "done"})
    states = _states()
    monkeypatch.setattr(SR, "device_states", lambda now=None, **_k: states)
    monkeypatch.setattr(SR, "policies", lambda: {"role:router": _policy()})
    monkeypatch.setattr(SR, "runs", lambda: {"rows": [{
        "trigger": "scheduled", "started": "2026-10-12T23:56:17Z", "state": "done",
        "policies": ["role:router"]}]})
    assert SR.tick(_at("2026-10-13T00:05:41Z"))["state"] == "idle" and ran == []
    assert SR.tick(_at("2026-10-13T23:50:00Z"))["state"] == "idle" and ran == []
    SR.tick(_at("2026-10-13T23:57:00Z"))
    assert len(ran) == 1, "24 hours after the last, the next scheduled run"


def test_rotate_due_now_runs_as_a_job_through_rotate_op(data, monkeypatch):
    """`start_now` runs the run as a job whose rotations are `rotate_op.run`'s, as the
    person; the card reads it back."""
    from modules.nsot import capture_job, rotate_op
    rot = Rotations()
    monkeypatch.setattr(rotate_op, "run", rot)
    monkeypatch.setattr(rotate_op, "plan", _plan)
    monkeypatch.setattr(SR, "off_intent", lambda _l, _h: "")
    states = _states(now=time.time())
    monkeypatch.setattr(SR, "device_states", lambda now=None, **_k: states)
    # The run reads the real clock; the test's store sets no no-change window, so it never
    # skips at any hour (and the coverage it gives never falls then: C982, C1317).
    job, run_id = SR.start_now(actor=SETTER, confirmed="")
    assert capture_job.wait(job, 20)
    assert capture_job.get(job)["payload"]["result"]["state"] == "done"
    assert [c["device"] for c in rot.calls] == ["r3", "r1"]
    assert {r["name"]: r["group"] for r in SR.run_card(run_id)["card"]["rows"]} == \
        {"r3": "done", "r1": "done"}


@pytest.mark.parametrize("fail,off,level,words", [
    ((), "", "ok", "2 rotated and persisted"),
    (("r1",), "", "danger", "stopped: r1 failed at "),
    ((), "r3", "warn", "1 rotated, 1 skipped"),
])
def test_a_run_is_listed_by_in_progress_and_its_tab_reopens_it(client, data, monkeypatch,
                                                               fail, off, level, words):
    """C3601's scheduled rotation: a Rotate due devices run started and left is listed by In
    progress once it ends, with Credentials › Profiles opened on the run as its link, which
    draws the run's card on the one stepper; a run that stopped on a failure is red and one
    that skipped a device amber, as its card is, never green (its job's answer said `ok`
    whatever the run did)."""
    from modules import in_flight
    from modules.nsot import capture_job, rotate_op
    monkeypatch.setattr("modules.nsot.device_ops.in_flight", lambda name, now: [])
    monkeypatch.setattr("modules.seen_runs.is_seen", lambda viewer, job: False)
    monkeypatch.setattr(rotate_op, "run", Rotations(fail=set(fail)))
    monkeypatch.setattr(rotate_op, "plan", _plan)
    monkeypatch.setattr(SR, "off_intent",
                        lambda _l, h: "off its intent: 1 line" if h == off else "")
    states = _states(now=time.time())
    monkeypatch.setattr(SR, "device_states", lambda now=None, **_k: states)
    # Rotate due devices now… pressed, then its Rotate confirmed by the previewed hash.
    preview = client.get("/v2/credentials/profiles/rotate-due").get_data(as_text=True)
    digest = re.search(r'name="hash" value="([0-9a-f]+)"', preview).group(1)
    r = client.post("/v2/credentials/profiles/rotate-due", data={"hash": digest})
    assert r.status_code == 202, r.get_data(as_text=True)
    job, run_id = re.search(r"/rotate-due/job/([0-9a-f]+)\?run=([0-9-]+)",
                            r.get_data(as_text=True)).groups()
    assert capture_job.wait(job, 20)
    href = f"/v2/credentials/profiles?rot_job={job}&rot_run={run_id}"
    (done,) = [f for f in in_flight.chip([], SETTER)["finished"] if f.get("href") == href]
    assert done["level"] == level and done["words"].startswith(words), done
    html = client.get(href).get_data(as_text=True)
    assert "Rotate due devices</h2>" in html and "data-run-stepper" in html, html
    assert 'data-row="r1"' in html
    assert ('data-row="r3"' in html) == (off != "r3"), "a skipped device is beside the stepper"


def test_the_forms_and_cards_draw(client, data):
    """The policy form, the preview with nothing due, and a run this server has no record
    of each draw their words in place."""
    _profile()
    kept = _files(data)
    html = client.get("/v2/credentials/profiles/policy?name=role:router").get_data(as_text=True)
    assert "Rotation policy for role:router" in html and 'name="days"' in html
    html = client.get("/v2/credentials/profiles/rotate-due").get_data(as_text=True)
    assert "Nothing is due now" in html
    html = client.get("/v2/credentials/profiles/rotate-due/job/nope?run=nope").get_data(
        as_text=True)
    assert _files(data) == kept, "the forms and cards write nothing and start no run"
    assert "no record of that run" in html
    html = client.get("/v2/credentials/profiles?list=Lab").get_data(as_text=True)
    assert "Scheduled rotation" in html and "Rotation policy…" in html


def test_c1676_the_policy_cell_names_the_device_it_leaves_out(client, data, monkeypatch):
    """The cell says "r3 left out by the policy" after the scope's count, the names on hover;
    never "(1 outside its scope)", which read as one of the scope's devices."""
    _profile()
    pol = dict(_policy(days=1), devices=["r1", "r2"])
    states = _states(pols={"role:router": pol})
    monkeypatch.setattr(SR, "device_states", lambda now=None, **_k: states)
    monkeypatch.setattr(SR, "policies", lambda: {"role:router": pol})
    html = client.get("/v2/credentials/profiles?list=Lab").get_data(as_text=True)
    cell = re.search(r'<td[^>]* data-rotation-policy="role:router"[^>]*>.*?</td>', html, re.S)
    assert cell, "floor: the policy cell is drawn"
    assert "2 devices" in cell.group(0) and "outside its scope" not in cell.group(0)
    assert ('<span data-left-out="1" title="r3">r3 left out by the policy</span>'
            in cell.group(0)), cell.group(0)
    # The name drawn is the one the device states hold outside the policy's scope.
    outside = [s["device"] for s in states if s.get("outside")]
    assert outside == ["r3"], outside


def test_the_profiles_page_names_each_window_set(client, data):
    """C1317: the summary says which window holds runs, and says none when none is set."""
    _profile()
    kept = _files(data)
    html = client.get("/v2/credentials/profiles?list=Lab").get_data(as_text=True)
    assert _files(data) == kept, "drawing the page writes nothing"
    assert "Scheduled rotation" in html, "floor: the rotation part is drawn"
    assert "No run starts inside" not in html
    _set_window(WINDOW)
    kept = _files(data)
    html = client.get("/v2/credentials/profiles?list=Lab").get_data(as_text=True)
    assert _files(data) == kept, "drawing the page with a window writes nothing"
    # Drawn by the clock in the viewer's zone, each instant's UTC on its hover (C3290).
    assert re.search(r"No run starts inside the daily no-change window <time [^>]*datetime=\""
                     r"[^\"]*T08:30:00Z\"[^>]*>[^<]+</time> to <time [^>]*datetime=\"[^\"]*"
                     r"T09:10:00Z\"[^>]*>[^<]+</time> \(a nightly backup\)\.", html), html


def test_an_unreadable_run_record_is_said_on_the_page_never_no_run(client, data):
    """An unreadable runs record is never drawn as "No run is recorded yet": the card says
    the record could not be read, naming the file (carried since C1317, drawn with C2032 (a))."""
    _profile()
    html = client.get("/v2/credentials/profiles?list=Lab").get_data(as_text=True)
    assert "No run is recorded yet" in html, "floor: an absent record says so"
    with open(os.path.join(data, SR.RUNS_LOG), "w", encoding="utf-8") as fh:
        fh.write("{not json\n")
    html = client.get("/v2/credentials/profiles?list=Lab").get_data(as_text=True)
    assert "The run record could not be read" in html and SR.RUNS_LOG in html, html
    assert "No run is recorded yet" not in html
    # The page's read leaves the record as it found it: unreadable, never replaced.
    assert SR.runs()["state"] == "unreadable"
    assert (data / SR.RUNS_LOG).read_text(encoding="utf-8") == "{not json\n"


def test_inside_a_window_the_confirm_is_refused_naming_it(client, data, monkeypatch):
    started = []
    said = ("the daily no-change window 2026-10-12T08:30:00Z to 2026-10-12T09:10:00Z "
            "(a nightly backup)")
    assert re.fullmatch(SAID, said)
    monkeypatch.setattr(SR, "start_now", lambda **kw: started.append(kw) or ("j", "r"))
    monkeypatch.setattr(SR, "preview", lambda now=None: {
        "chosen": [{"list": "Lab", "device": "r1", "profile": "role:router",
                    "age_words": "never rotated by Mercury"}], "waiting": [],
        "hash": "abc", "no_change": said, "covered": 1, "total": 1})
    r = client.post("/v2/credentials/profiles/rotate-due", data={"hash": "abc"})
    assert r.status_code == 409 and started == []
    body = r.get_data(as_text=True)
    assert re.search(r"inside the daily no-change window <time [^>]*datetime=\"2026-10-12T08:30:00Z"
                     r"\"[^>]*>[^<]+</time> to <time [^>]*>[^<]+</time> \(a nightly backup\): "
                     r"no run starts then", body), body


def test_the_confirm_is_bound_to_the_previewed_list(client, data, monkeypatch):
    started = []
    monkeypatch.setattr(SR, "start_now", lambda **kw: started.append(kw) or ("j", "r"))
    monkeypatch.setattr(SR, "preview", lambda now=None: {
        "chosen": [{"list": "Lab", "device": "r1", "profile": "role:router",
                    "age_words": "never rotated by Mercury"}], "waiting": [],
        "hash": "abc", "no_change": "", "covered": 1, "total": 1})
    r = client.post("/v2/credentials/profiles/rotate-due", data={"hash": "stale"})
    assert r.status_code == 409 and "(stale -&gt; abc)" in r.get_data(as_text=True)
    assert started == []
    r = client.post("/v2/credentials/profiles/rotate-due", data={"hash": "abc"})
    assert r.status_code == 202 and started[0]["confirmed"] == "abc"
    assert started[0]["actor"] == "test-person@example.invalid"


# ---------------------------------------------------------------------------- History

def test_history_names_a_scheduled_rotation(data, monkeypatch):
    from modules import history_sources as H
    from modules.nsot import credential_rotation as cr
    cr.record_outcome("rotate", {"device": "r1", "state": cr.ROTATED_PENDING_PERSIST,
                                 "actor": SETTER, "steps": [{"name": "commit", "ok": True}],
                                 "via": f"scheduled rotation (policy set by {SETTER})"}, list_name="Lab")

    class Ref:
        name = "Lab"
    # r1 is the network's own device: the rotation record names no network, so History keeps
    # its row only for the network's own devices (C1028).
    (e,) = H.rotation({"ref": Ref, "limit": 50, "device": "", "members": ["r1"]})["events"]
    assert e["what"].startswith(f"Scheduled rotation (policy set by {SETTER}): rotation:")
    # The credential age reads the same record.
    assert "r1" in SR.last_rotations()


# ---------------------------------------------------------------------------- break-glass

def test_after_a_rotation_the_break_glass_row_says_since_when(data, monkeypatch):
    """Reused, not duplicated: job health's one `breakglass_stale` row per device (C182)
    names the rotation's time from the same record the credential age reads."""
    import modules.breakglass as bg
    from modules.job_health import breakglass_rows
    from modules.nsot import credential_rotation as cr
    cr.record_outcome("rotate", {"device": "s1", "state": cr.ROTATED_PENDING_PERSIST,
                                 "steps": [], "via": "scheduled rotation (policy set by x)"}, list_name="Lab")
    at, when = SR.last_rotations()["s1"]
    old = {"s1": bg.currency_digest("s1", "admin", "old-s1-pass-1234")}
    new = {"s1": bg.currency_digest("s1", "admin", "new-s1-pass-5678")}
    # Read after the rotation's day (C2032: inside it the record is behind, a warning); this
    # test's `now` was a fixed instant before the rotation it records, which the deadline
    # now reads.
    rows = breakglass_rows(exports={"state": "ok", "by_list": {"default": {
        "at": 1_790_000_000.0, "list": "default", "path": "/media/x.bg", "devices": old}}},
        current={"default": new}, intact={}, drills={"rows": []}, all_exports={"rows": []},
        now=at + 2 * 86400)
    (row,) = [r for r in rows if r["state"] == "breakglass_stale"]
    from modules.job_health import _iso, _iso_epoch
    assert row["headline"] == ("The emergency access backup is out of date: 1 device rotated since "
                               f"the last export (s1), since {when}, past its "
                               f"{_iso(_iso_epoch(when) + 86400)} deadline")
    assert row["action"]["open"] == "breakglass_export"


# ---------------------------------------------------------------------------- the run's card

def test_the_run_is_drawn_on_the_one_stepper_in_place(client, data, monkeypatch):
    """A run's card: a row per device it took (done, failed, not reached), the skipped ones
    beside it with why, and the result line, drawn by the job route."""
    rot = Rotations(fail={"r1"})
    states = _states(rotations={"r2": (NOW - 70 * DAY, SR._iso(NOW - 70 * DAY)),
                                "r1": (NOW - 60 * DAY, SR._iso(NOW - 60 * DAY))})
    _run(monkeypatch, states, trigger="request", actor=SETTER, rotate=rot, run_id="t1",
         checks={"off_intent": lambda _l, h: "off its intent: 1 line" if h == "r3" else ""})
    card = SR.run_card("t1")
    groups = {r["name"]: r["group"] for r in card["card"]["rows"]}
    assert groups == {"r2": "done", "r1": "failed"}
    assert card["skipped"] == [{"device": "r3", "why": "skipped: off its intent: 1 line"}]
    from modules.nsot import capture_job
    monkeypatch.setattr(capture_job, "get", lambda job: {
        "state": "done", "payload": {"result": SR.runs()["rows"][-1]}})
    kept = _files(data)
    html = client.get("/v2/credentials/profiles/rotate-due/job/j1?run=t1").get_data(as_text=True)
    assert _files(data) == kept, "drawing a run's card records nothing again"
    assert "data-run-stepper" in html and 'data-row="r2"' in html and 'data-row="r1"' in html
    assert "1 rotated, 1 skipped; r1 failed at verify_new_credential" in html
    assert "off its intent: 1 line" in html


class TestAttendedOnly:
    """C1665 (the operator, 2026-10-25, with C1663's second ruling): a device a person rotates,
    its console proven first (s3, the management path), is declared on its policy with the
    policy's reason; the timer never takes it, and it is due for a person's rotation once its
    credential is older than the policy's period; never forgotten in silence."""

    def _set(self, **form):
        return SR.set_policy("role:router", dict({"state": "on", "days": "7"}, **form),
                             actor=SETTER, verified="access", person=True)

    def test_it_is_declared_with_a_reason_and_in_one_list_only(self, data):
        _profile()
        no_why = self._set(attended="r3")
        assert not no_why["ok"] and "gives no reason" in no_why["error"], no_why
        both = self._set(attended="r3", devices="r2, r3", why="x")
        assert not both["ok"] and "r3 is named both in Only these devices" in both["error"]
        bad = self._set(attended="r3; reload", why="x")
        assert not bad["ok"] and "is not a device name" in bad["error"]
        assert SR.policies() == {}, "each refusal changes nothing"
        got = self._set(attended="r3, r1", why="management path")
        assert got["ok"] and got["policy"]["attended"] == ["r1", "r3"], got
        assert got["words"] == ("every 7 days, any hour, every due device a run, r1, r3 by a "
                                "person only (why: management path)")
        assert SR.policies()["role:router"]["attended"] == ["r1", "r3"]

    def test_the_timer_never_takes_it_and_its_period_still_judges_it(self):
        pol = dict(_policy(days=30), attended=["r1", "r3"], why="management path")
        states = {s["device"]: s for s in _states(pols={"role:router": pol,
                                                        "role:switch": _policy(state="off")})}
        r1, r3 = states["r1"], states["r3"]                       # 40 days old; never
        assert r1["attended"] and not r1["due"] and not r1["on"]
        assert r1["attended_due"] and "past role:router's 30-day period" in r1["words"]
        assert r3["attended_due"] and "never by Mercury" in r3["words"]
        assert not states["r2"]["attended"] and not states["r2"]["due"], "r2 the timer's"
        chosen, _waiting = SR.select(list(states.values()), NOW, scheduled=False)
        assert [s["device"] for s in chosen] == [], "the timer takes neither"
        young = {s["device"]: s for s in _states(
            pols={"role:router": dict(pol, attended=["r2"])})}["r2"]
        assert not young["attended_due"] and young["due_at"] == SR._iso(NOW + 25 * DAY)
        assert young["words"].startswith("rotated by a person only: next due")
        off = {s["device"]: s for s in _states(
            pols={"role:router": dict(pol, state="off")})}["r1"]
        assert off["attended_due"], "on or off, the period judges it"

    def test_the_page_groups_it_apart_and_says_the_timer_never_rotates_it(self, data):
        pol = dict(_policy(days=30), attended=["r1"], why="management path")
        states = _states(pols={"role:router": pol, "role:switch": _policy(state="off")})
        groups = {g["key"]: [s["device"] for s in g["rows"]]
                  for g in SR.page_view(NOW, states=states)["groups"]}
        assert groups["attended"] == ["r1"]
        assert "r1" not in groups["off"] and "r1" not in groups["due"]
        (r1,) = [s for s in SR.expected(states, NOW, rows=[], windows=[]) if s["device"] == "r1"]
        assert r1["expected_words"] == "never: a person rotates it (attended only)"

    def test_a_retirement_takes_its_name_and_leaves_the_policy_on(self, data, monkeypatch):
        pol = dict(_policy(), attended=["r1", "r3"], devices=["r2"], why="x")
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: {"role:router": dict(pol)}
                            if key == SR.SETTING else default)
        assert SR.policies_naming("r1") == {"role:router": ["r2"]}
        written = {}
        monkeypatch.setattr("modules.settings_schema.write_settings",
                            lambda values, actor: written.update(values) or {"ok": True})
        got = SR.drop_device("r1", actor=SETTER, why="retired")
        assert got["ok"] and got["changed"] == ["role:router"] and got["off"] == []
        new = written[SR.SETTING]["role:router"]
        assert new["attended"] == ["r3"] and new["devices"] == ["r2"] and new["state"] == "on"

    def test_the_form_sends_it_and_the_tab_draws_it(self, client, data):
        _profile()
        form = client.get("/v2/credentials/profiles/policy?name=role:router").get_data(
            as_text=True)
        assert 'name="attended"' in form and "Attended only" in form
        r = client.post("/v2/credentials/profiles/policy",
                        data={"name": "role:router", "state": "on", "days": "7",
                              "attended": "r1", "why": "management path"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "r1 by a person only" in html, html[:400]
        assert SR.policies()["role:router"]["attended"] == ["r1"], "the press's effect: kept"
        assert SR.policies()["role:router"]["why"] == "management path"


class TestARotationDay:
    """C2032 (a) (the operator, 2026-10-28): devices fell due on their own anniversaries, so a
    fleet's rotations spread across the week and each needed its own export of the emergency
    access backup. A policy may name its day: the timer rotates its due devices only in that
    day's window, together, so one export follows them all; no day is any day, as before."""

    SUNDAY_3 = _at("2026-10-18T03:00:00Z")

    def test_a_day_is_set_kept_and_said(self, data):
        _profile()
        got = SR.set_policy("role:router", {"state": "on", "days": "7", "day": "6",
                                            "window_start": "2", "window_end": "4"},
                            actor=SETTER, verified="access", person=True)
        assert got["ok"] and got["policy"]["day"] == 6, got
        assert got["words"] == "every 7 days, Sundays, 02:00 to 04:00 UTC, every due device a run"
        bad = SR.set_policy("role:router", {"state": "on", "day": "7"}, actor=SETTER,
                            verified="access", person=True)
        assert not bad["ok"] and "day is between 0 and 6, not 7" in bad["error"], bad
        assert SR.policies()["role:router"]["day"] == 6, "the refusal changed nothing"
        none = SR.set_policy("role:router", {"state": "on", "days": "7", "day": ""},
                             actor=SETTER, verified="access", person=True)
        assert none["ok"] and "day" not in none["policy"] and "Sundays" not in none["words"]

    def test_only_its_day_s_window_and_a_window_past_midnight_belongs_to_its_start(self):
        pol = dict(_policy(start=2, end=4), day=6)
        assert SR.in_window(pol, self.SUNDAY_3)
        assert not SR.in_window(pol, self.SUNDAY_3 + DAY), "Monday, the same hour"
        assert not SR.in_window(pol, self.SUNDAY_3 + 2 * 3600), "Sunday, past the window"
        late = dict(_policy(start=22, end=2), day=6)
        assert SR.in_window(late, _at("2026-10-18T23:00:00Z")), "Sunday night"
        assert SR.in_window(late, _at("2026-10-19T01:00:00Z")), "its Monday hours are Sunday's"
        assert not SR.in_window(late, _at("2026-10-18T01:00:00Z")), "Saturday night's hours"
        assert SR.in_window(dict(_policy(), day=6), self.SUNDAY_3 + 12 * 3600), "any hour"

    def test_the_timer_waits_for_the_day_and_says_so(self):
        pol = dict(_policy(start=2, end=4), day=6)
        states = _states(now=_at("2026-10-14T02:30:00Z"),                 # a Wednesday
                         pols={"role:router": pol, "role:switch": _policy(state="off")})
        chosen, waiting = SR.select(states, _at("2026-10-14T02:30:00Z"), scheduled=True)
        assert chosen == [] and {w["device"] for w in waiting} == {"r1", "r3"}
        assert all("Sundays, 02:00 to 04:00 UTC" in w["why"] for w in waiting)
        chosen, _w = SR.select(states, self.SUNDAY_3, scheduled=True)
        assert {s["device"] for s in chosen} == {"r1", "r3"}, "both together on its day"
        assert SR.next_start(pol, _at("2026-10-14T02:30:00Z")) == _at("2026-10-18T02:00:00Z")

    def test_the_form_offers_the_days_and_a_refusal_keeps_what_was_typed(self, client, data):
        _profile()
        form = client.get("/v2/credentials/profiles/policy?name=role:router").get_data(
            as_text=True)
        assert 'name="day"' in form and '<option value="6">Sundays</option>' in form
        assert '<option value="" selected>any day</option>' in form
        r = client.post("/v2/credentials/profiles/policy",
                        data={"name": "role:router", "state": "on", "days": "0", "day": "6",
                              "devices": "r2, r3", "attended": "s3", "why": "x"})
        html = r.get_data(as_text=True)
        assert r.status_code == 400 and "Not set:" in html
        assert '<option value="6" selected>Sundays</option>' in html
        assert 'value="r2, r3"' in html and 'value="s3"' in html, "typed, never letter by letter"
        assert SR.policies() == {}, "refused: nothing written"
        ok = client.post("/v2/credentials/profiles/policy",
                         data={"name": "role:router", "state": "on", "days": "7", "day": "6"})
        assert ok.status_code == 200 and SR.policies()["role:router"]["day"] == 6


# ----------------------------------------------------------- who the timer's commits name

class HowVerified(Rotations):
    """`Rotations`, each call also recording how a commit naming its actor would be verified
    at that moment (`identity.actor_verification`, what `repo.with_actor_verification`
    writes as `Actor-Verified:`)."""

    def __call__(self, list_name, host, **kw):
        from modules import identity
        self.calls.append({"device": host, "verified": identity.actor_verification(kw["actor"])})
        return super().__call__(list_name, host, **kw)


@pytest.mark.parametrize("setter_verified,want", [("access", "policy"), ("local-account", "policy"),
                                                  ("none", "none"), ("host-shell", "none")])
def test_the_timer_s_commits_read_the_policy_a_verified_person_set(data, monkeypatch,
                                                                   setter_verified, want):
    """C901: a timer's rotation committed as the policy's setter read `Actor-Verified: none`,
    so its golden said "By <setter> (not verified)": true of the timer's thread, wrong about
    the authority. It now reads `policy` when a verified person set the policy, and `none`
    (still true) when they did not."""
    from modules import route_gates
    monkeypatch.setattr(route_gates, "installed", lambda: True)
    pol = dict(_policy(), verified=setter_verified)
    rot = HowVerified()
    got = _run(monkeypatch, _states(pols={"role:router": pol, "role:switch": _policy(state="off")}),
               trigger="scheduled", rotate=rot)
    assert got["state"] == "done", got
    said = [c for c in rot.calls if "verified" in c]
    assert [c["device"] for c in said] == ["r3", "r1"]
    assert {c["verified"] for c in said} == {want}, said


def test_a_person_s_run_now_never_carries_the_policy(data, monkeypatch):
    """"Rotate due devices now" commits as the person who pressed it (the job carries them);
    the policy's authority is the timer's alone, so outside that job nothing reads `policy`."""
    from modules import route_gates
    monkeypatch.setattr(route_gates, "installed", lambda: True)
    rot = HowVerified()
    got = _run(monkeypatch, _states(), trigger="request", actor=SETTER, rotate=rot)
    assert got["state"] == "done", got
    assert {c["verified"] for c in rot.calls if "verified" in c} == {"none"}
    assert SR.policy_authority(_policy(), "request") == ("", "")
    setter, digest = SR.policy_authority(_policy(), "scheduled")
    assert setter == SETTER and len(digest) == 64
