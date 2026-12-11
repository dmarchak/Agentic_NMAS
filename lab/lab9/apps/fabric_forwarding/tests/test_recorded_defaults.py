"""0.3.3's one exception to "never take over", over plain data (the operator's decision,
2026-11-17, C3931): a cookie-0 flow EXACTLY equal to a factory flow recorded for the switch's
own identity (factory_defaults.RECORDED: the HP 3500yl class on train K.16.02, measured
2026-11-17 21:11 UTC) may be replaced by the app's flow; anything else stays protected as in
0.3.2 (in place by effect, otherwise a conflict). Python 3.5 and Mercury's alike. The cases
are loops, not pytest parameters: the app allowlist lets a test take only `raises` from pytest.
"""

import fabric_logic as L

#: The switches' own descriptions, as Ryu's REST read them on 2026-11-17 (/stats/desc).
HP = ("HP", "Switch 3500yl-24G", "K.16.02.0020")
ARISTA = ("Arista Networks", "DCS-7050Q-16 (16 QSFP+ +8 SFP 40Gb 1RU)",
          "4.17.0F (Indigo-2 OpenFlow)")
OVS = ("Nicira, Inc.", "Open vSwitch", "3.3.4")

MISS_KEY = (200, L.PRIORITY[L.MISS], ())
DESIRED = {MISS_KEY: ((L.CONTROLLER,), L.cookie(L.MISS))}
FACTORY_DROP = MISS_KEY + ((), 0x0)
CONFLICT = "table 200 priority 0 match {} is held by cookie 0x0, another owner's: not overwritten"


def test_the_recorded_drop_on_a_k_16_02_hp_is_replaced_and_named():
    diff = L.difference(DESIRED, [FACTORY_DROP], L.recorded_defaults(HP))
    assert diff["add"] == [(MISS_KEY,) + DESIRED[MISS_KEY]]
    assert diff["conflicts"] == [] and diff["in_place"] == []
    assert [k for k, _ in diff["replaced"]] == [MISS_KEY]
    words = diff["replaced"][0][1]
    assert words.startswith("table 200 priority 0 match {} was the switch's recorded factory "
                            "default (cookie 0x0, no actions (a drop)): replaced by this app's "
                            "flow; the record: Ryu's REST")
    assert "2026-11-17 21:11 UTC" in words


def test_every_recorded_hp_flow_is_the_measured_one():
    # Premise corrected (0.3.4, C3931's correction): by the 21:11 read's install times, table
    # 100 priority 0 was installed by the team's switch_quirks at 2026-11-17 20:16:11 UTC, not
    # at the switch's start, so it is not the switch's own and is not recorded.
    got = L.recorded_defaults(HP)
    assert dict((k, a) for k, (a, _source) in got.items()) == {
        (0, 0, ()): (("GOTO", 100),),
        (200, 0, ()): ()}
    assert all("installed at the switch's start, 2026-11-06 02:30:57 UTC" in source
               for _a, source in got.values())


def test_a_flow_one_field_from_the_record_is_never_replaced():
    for field, held in (("actions", MISS_KEY + ((("OUTPUT", 9),), 0x0)),
                        ("cookie", MISS_KEY + ((), 0x5))):
        diff = L.difference(DESIRED, [held], L.recorded_defaults(HP))
        assert diff["add"] == [] and diff["replaced"] == [], field
        assert len(diff["conflicts"]) == 1 and "not overwritten" in diff["conflicts"][0], field


def test_a_flow_on_another_key_is_left_alone_and_never_removed():
    for field, held in (("priority", (200, 1, (), (), 0x0)),
                        ("table", (100, 0, (), (), 0x0)),
                        ("match", (200, 0, (("in_port", 1),), (), 0x0))):
        diff = L.difference(DESIRED, [held], L.recorded_defaults(HP))
        assert diff["replaced"] == [] and diff["conflicts"] == [], field
        assert diff["delete"] == [], field
        assert diff["add"] == [(MISS_KEY,) + DESIRED[MISS_KEY]], field   # its own key, free


def test_no_exception_on_another_identity_or_an_unread_description():
    for desc in (("HP", "Switch 3500yl-24G", "KB.16.02.0020"),
                 ("HP", "Switch 3500yl-24G", "WB.16.02.0020"),
                 ("HP", "Switch 3500yl-24G", "K.16.03.0005"),
                 ("HP", "Switch 3500yl-24G", "K.16.020.0001"),
                 ("HP", "Switch 5406zl", "K.16.02.0020"),
                 ("Hewlett Packard", "Switch 3500yl-24G", "K.16.02.0020"),
                 None):                                      # the description not read
        assert L.recorded_defaults(desc) == {}, desc
        diff = L.difference(DESIRED, [FACTORY_DROP], L.recorded_defaults(desc))
        assert diff["add"] == [] and diff["replaced"] == [], desc
        assert diff["conflicts"] == [CONFLICT], desc


def test_no_exception_where_the_record_holds_no_default_for_the_key():
    record = ({"identity": {"mfr_desc": "HP", "hw_desc_prefix": "Switch 3500yl-",
                            "sw_train": "K.16.02"},
               "source": "a record without table 200", "flows": ((0, 0, (), (("GOTO", 100),)),)},)
    diff = L.difference(DESIRED, [FACTORY_DROP], L.recorded_defaults(HP, record))
    assert diff["add"] == [] and diff["replaced"] == [] and diff["conflicts"] == [CONFLICT]


def test_the_aristas_and_ovs_are_unchanged():
    desired = {(0, 0, ()): ((L.CONTROLLER,), L.cookie(L.MISS))}
    lldp = (0, 65535, (("eth_dst", "01:80:c2:00:00:0e"), ("eth_type", L.ETH_LLDP)),
            (L.CONTROLLER,), 0x0)
    for desc in (ARISTA, OVS):
        assert L.recorded_defaults(desc) == {}, desc
        for current in ([lldp], [lldp, (0, 0, (), (("OUTPUT", 3),), 0x0)]):
            assert L.difference(desired, current, L.recorded_defaults(desc)) == \
                L.difference(desired, current), desc


def test_ryus_bytes_are_read_as_text():
    assert L.desc_text(b"K.16.02.0020") == "K.16.02.0020"
    assert L.desc_text(None) == ""
