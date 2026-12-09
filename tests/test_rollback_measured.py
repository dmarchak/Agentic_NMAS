"""A rollback never sends a negation the removal probe measured to do something else (C2763).

`rollback_commands` undoes a line a deploy added, which the device held nothing for, by its
`no` form. On IOS the probe measured `no logging buffered <n>` turning buffered logging OFF
and leaving `no logging buffered` behind (s4, 2026-09-29; `removal_measured.json`,
`global.logging-buffered`, `overrides_default`): a state neither the device nor intent had.
An intent can add that line (the parser keeps it in `logging.settings`, the template renders
it back), so a failed deploy's rollback would have sent it and read back "restored".

Now such a line is left on the device and said: the rollback is incomplete, naming the line
and the measurement. Only a MEASURED result other than `exact` leaves a line; with no dialect,
or on a platform with no measurement for the shape, the line is negated as before.

s1's real capture (IOS, no `logging buffered` line); the pipeline's own rollback stage runs
over test_rollback_repeatable's fake device.
"""

from modules.nsot.deploy import assert_rollback_provenance, rollback_commands
from tests.test_rollback_repeatable import IP, S1, _with, run  # noqa: F401 (run: a fixture)

ADDED = "logging buffered 16384"


def _undo(pushed, pre, dialect):
    kept = []
    out = rollback_commands(pushed, pre, dialect=dialect, kept=kept)
    assert_rollback_provenance(out, pushed, pre)
    return out, kept


def test_the_capture_holds_no_buffered_logging_line():
    """The case needs a device whose configuration holds none (IOS's default)."""
    assert not [line for line in S1.splitlines() if line.startswith("logging buffered")]


class TestTheRollbackProgram:
    def test_on_ios_the_added_line_is_left_and_said_with_its_measurement(self):
        out, kept = _undo([ADDED], S1, "cisco_ios")
        assert out == []
        assert [k["line"] for k in kept] == [ADDED]
        why = kept[0]["why"]
        assert why.startswith("its undo, `no logging buffered 16384`, was measured on ")
        assert "(s4, 2026-09-29T" in why and "leaves the device OFF its default" in why, why

    def test_with_no_dialect_it_is_negated_as_before(self):
        out, kept = _undo([ADDED], S1, "")
        assert out == [f"no {ADDED}"] and kept == []

    def test_on_a_platform_with_no_measurement_it_is_negated_as_before(self):
        """IOS-XE has no row for the shape: nothing measured, nothing left."""
        out, kept = _undo([ADDED], S1, "cisco_iosxe")
        assert out == [f"no {ADDED}"] and kept == []

    def test_a_held_value_is_restored_whatever_the_measurement(self):
        """The device held a value: the undo re-sends it, never a negation."""
        held = "logging buffered 8192"
        out, kept = _undo([ADDED], _with(S1, held), "cisco_ios")
        assert out == [held] and kept == []

    def test_a_line_measured_exact_is_negated(self):
        """`logging host` is measured `exact` on IOS: removed by its own `no` form."""
        out, kept = _undo(["logging host 192.0.2.50"], S1, "cisco_ios")
        assert out == ["no logging host 192.0.2.50"] and kept == []

    def test_an_ipv6_logging_host_measured_exact_is_negated(self):
        out, kept = _undo(["logging host ipv6 2001:db8::50"], S1, "cisco_ios")
        assert out == ["no logging host ipv6 2001:db8::50"] and kept == []


class TestABroaderRemovalOnlyWhereItTakesMore:
    """`no access-list 10 <entry>` removes the whole list on IOS (`broader`): it is the exact
    undo of a list the push created, and takes a held entry where the device had one."""

    ENTRY = "access-list 10 permit 192.0.2.1"

    def test_a_list_the_push_created_is_undone_whole(self):
        out, kept = _undo([self.ENTRY], S1, "cisco_ios")
        assert out == [f"no {self.ENTRY}"] and kept == []

    def test_beside_a_held_entry_of_the_list_it_is_left(self):
        held = "access-list 10 deny 192.0.2.9"
        out, kept = _undo([self.ENTRY], _with(S1, held), "cisco_ios")
        assert out == [], out
        assert [k["line"] for k in kept] == [self.ENTRY]
        assert "removes MORE than that line" in kept[0]["why"], kept

    def test_a_held_entry_of_another_list_takes_nothing(self):
        out, kept = _undo([self.ENTRY], _with(S1, "access-list 100 deny 192.0.2.9"),
                          "cisco_ios")
        assert out == [f"no {self.ENTRY}"] and kept == []


class TestTheChangeRecordSaysIt:
    def test_its_rollback_is_the_pipeline_s_and_names_the_kept_line(self):
        from modules.ai import change_record

        f = change_record.facts(
            host="s1", network="Lab", platform="cisco_ios", program_hash="a" * 64,
            lines=[ADDED], commands=[ADDED], captured=S1, effects={}, derived=[], checks=[],
            authorised=[], removals=0)
        assert f["rollback"] == []
        assert [k["line"] for k in f["rollback_kept"]] == [ADDED]
        text = change_record.view(f, {"summary": "s", "risk": "r"}, {})["text"]
        assert f"Left on the device by a rollback, not undone: `{ADDED}`, since its undo" in text


class TestThePipelineSaysTheDeviceIsNotBack:
    def test_the_confirmed_program_s_dialect_is_read_first(self, run):
        """The dialect the confirmed program was computed for wins over the device row's."""
        ctx, device = run([ADDED], pre=S1, hostname="s1", device_type="cisco_ios",
                          capture_dialect={IP: "cisco_iosxe"})
        assert device.sent == [f"no {ADDED}"]
        ctx, device = run([ADDED], pre=S1, capture_dialect={IP: "cisco_ios"})
        assert device.sent == []

    def test_beside_an_undo_still_needed_both_are_said(self, run):
        held = "boot system bootflash:packages.conf"
        ctx, device = run(["boot system bootflash:other.bin", ADDED], pre=_with(S1, held),
                          hostname="s1", device_type="cisco_ios")
        out = ctx.rollback_outcome[IP]
        assert out["state"] == "incomplete", out
        assert "`boot system bootflash:other.bin` is still on the device" in out["detail"]
        assert f"`{ADDED}` was left on the device" in out["detail"], out

    def test_a_line_printed_in_another_form_is_still_not_back(self, run, monkeypatch):
        """The read-back finds a kept line by its text; one the device prints otherwise would
        read "restored" there, so the stage's own kept list decides."""
        import modules.pipeline as P

        monkeypatch.setattr(P, "_rollback_readback", lambda *a, **k: {
            "state": "restored", "remaining": [], "detail": "read back: nothing remains"})
        ctx, device = run([ADDED], pre=S1, hostname="s1", device_type="cisco_ios")
        assert device.sent == []
        out = ctx.rollback_outcome[IP]
        assert out["state"] == "incomplete", out
        assert out["detail"].startswith(f"`{ADDED}` was left on the device"), out

    def test_nothing_is_sent_and_the_read_back_names_the_line(self, run):
        ctx, device = run([ADDED], pre=S1, hostname="s1", device_type="cisco_ios")
        out = ctx.rollback_outcome[IP]
        assert device.sent == [], "the measured negation reached the device"
        assert ADDED in device.running.splitlines()
        assert out["state"] == "incomplete", out
        assert out["remaining"] == [], "no undo is still needed: the line is left on purpose"
        assert out["detail"].startswith(f"`{ADDED}` was left on the device: its undo, "), out
        assert ctx.final_status == "rollback_failed"

    def test_beside_an_undone_line_the_rest_is_still_undone(self, run):
        ctx, device = run(["ntp server 192.0.2.10", ADDED], pre=S1, hostname="s1",
                          device_type="cisco_ios")
        assert device.sent == ["no ntp server 192.0.2.10"]
        out = ctx.rollback_outcome[IP]
        assert out["state"] == "incomplete" and out["remaining"] == [], out
        assert f"`{ADDED}` was left on the device" in out["detail"], out

    def test_the_control_an_iosxe_device_is_rolled_back_as_before(self, run):
        ctx, device = run([ADDED], pre=S1)
        assert device.sent == [f"no {ADDED}"]
        assert ctx.rollback_outcome[IP]["state"] == "restored", ctx.rollback_outcome[IP]
