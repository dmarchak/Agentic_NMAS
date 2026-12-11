"""The switches' own factory flows, as measured: the one proof by which fabric_forwarding
(0.3.3) may replace a cookie-0 flow (the operator's decision, 2026-11-17, register C3931,
option 2: a proof kept with the app, since Mercury's platform profiles record no flow yet).

Each entry names the switch identity it applies to, read from the switch's own OFPDescStats
reply: `mfr_desc` exactly, `hw_desc` beginning with the class's prefix, and `sw_desc` in the
train (the train, then a dot: "K.16.02." is not "KB.16.02."). It also records where the
measurement came from and the flows, in fabric_logic's terms: `(table, priority, match,
actions)`, every one cookie 0, `()` for no actions (a drop). Plain data, so Python 3.5 and the
app allowlist take it as it is.

0.3.4 (register C3931's correction of 2026-11-17 ~21:50 UTC): a flow is recorded only when its
install time is the switch's start. By the 21:11 read's `duration_sec`, table 0 priority 0 and
table 200 priority 0 were installed at 2026-11-06 02:30:57 UTC, the switch's start; table 100
priority 0 (goto 200) at 2026-11-17 20:16:11 UTC, by the team's switch_quirks (C3937), so it is
not the switch's own and 0.3.3's record of it is removed.
"""

RECORDED = (
    {"identity": {"mfr_desc": "HP", "hw_desc_prefix": "Switch 3500yl-",
                  "sw_train": "K.16.02"},
     "measured": "HPSW, dpid 56295116374350528: HP, Switch 3500yl-24G, K.16.02.0020",
     "source": "Ryu's REST, GET /stats/flow/56295116374350528 and /stats/desc/"
               "56295116374350528, 2026-11-17 21:11 UTC (the Lab 9 hardware session); each "
               "flow installed at the switch's start, 2026-11-06 02:30:57 UTC",
     "flows": (
         (0, 0, (), (("GOTO", 100),)),
         (200, 0, (), ()),
     )},
)
