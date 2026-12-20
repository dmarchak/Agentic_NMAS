"""C397: what a device generates for itself is the device's own, never intent and never sent.

The parser modelled `crypto pki trustpoint TP-self-signed-<chassis>` into intent
(`pki_trustpoints`), while only the drift, round-trip and golden-diff comparisons stripped it.
Measured on r2's real config with the trustpoint renumbered, as a boot regenerates it: the
merge program added the old trustpoint and an `rsakeypair` the device no longer holds. The
device's own blocks (that trustpoint, every certificate body, the licence UDI) are now one
declared shape (`normalize._opens_device_owned`), removed by `strip_for_roundtrip`, which the
parser, every program and residue (`deploy._section_chains`) and every round trip go through;
`normalize.device_owned` names them for a screen (seed's card, board 8).

On the nine real fleet configs (`tests/fixtures/configs/fleet/`):
- no parse holds the self-signed trustpoint; a CA-signed one (SLA-TrustPoint) stays intent;
- the round trip is unchanged (fully reproduced, nothing unmodelled);
- against a device whose trustpoint regenerated, the program sends none of it, from today's
  intent AND from intent committed before the fix that still holds it;
- `device_owned` names the trustpoint, the certificate bodies and the UDI, and never a banner
  (operator text, excluded for another reason) or a CA-signed trustpoint.
"""

import json
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLEET = os.path.join(ROOT, "tests", "fixtures", "configs", "fleet")
NAMES = sorted(f[:-4] for f in os.listdir(FLEET) if f.endswith(".cfg"))
#: The C8000v configs: each carries its own self-signed trustpoint.
SELF_SIGNED = re.compile(r"^crypto pki trustpoint (TP-self-signed-\d+)$", re.M)


def _text(name):
    return open(os.path.join(FLEET, f"{name}.cfg"), encoding="utf-8").read()


def _platform(text):
    return "cisco_iosxe" if SELF_SIGNED.search(text) else "cisco_ios"


def _render(hv, platform):
    from modules.nsot.roundtrip import render
    return render(hv, platform, secret_lookup=lambda n: (hv.get("secrets") or {}).get(n, ""))


def _regenerated(text):
    """The device after a boot made it a new trustpoint (a new chassis-derived name)."""
    old = SELF_SIGNED.search(text).group(1)
    return text.replace(old, "TP-self-signed-1111111111")


def _pki(program):
    return [l for l in program if "pki" in l or "rsakeypair" in l or "self-signed" in l]


def test_the_population():
    with_tp = [n for n in NAMES if SELF_SIGNED.search(_text(n))]
    assert len(NAMES) == 9 and len(with_tp) == 5, (NAMES, with_tp)


@pytest.mark.parametrize("name", NAMES)
def test_no_parse_holds_it_and_the_round_trip_is_unchanged(name):
    from modules.nsot.parsers import get_parser
    from modules.nsot.roundtrip import validate_device
    text = _text(name)
    hv = get_parser(_platform(text)).parse(text)
    names = [t.get("name", "") for t in hv.get("pki_trustpoints") or []]
    assert not [n for n in names if n.startswith("TP-self-signed-")], names
    if SELF_SIGNED.search(text):
        assert names == ["SLA-TrustPoint"], "a CA trustpoint is configuration someone chose"
    r = validate_device(text, _platform(text))
    assert r.get("ok") and r.get("round_trip_fidelity") == 100.0, r.get("details")
    assert not hv.get("unmodeled")


@pytest.mark.parametrize("name", [n for n in NAMES if SELF_SIGNED.search(_text(n))])
def test_a_regenerated_trustpoint_is_never_sent(name):
    from modules.nsot.deploy import merge_commands, merge_diff
    from modules.nsot.parsers import get_parser
    text = _text(name)
    hv = get_parser("cisco_iosxe").parse(text)
    device = _regenerated(text)
    assert _pki(merge_commands(_render(hv, "cisco_iosxe"), device)) == []
    # Intent committed before the fix still holds the trustpoint, and renders it.
    old_tp = SELF_SIGNED.search(text).group(1)
    old = dict(hv, pki_trustpoints=[{"name": old_tp, "settings": [
        "enrollment selfsigned", "revocation-check none", f"rsakeypair {old_tp}"]}]
        + list(hv.get("pki_trustpoints") or []))
    rendered = _render(old, "cisco_iosxe")
    assert f"crypto pki trustpoint {old_tp}" in rendered
    assert _pki(merge_commands(rendered, device)) == []
    # Nor is the device's new one residue to remove.
    assert not [r for r in merge_diff(rendered, device)["residue"] if "self-signed" in str(r)]


#: AutoInstall's client-id as tw-ztp-a holds it (2026-10-05): the SHORT name of its interface.
AUTOINSTALL = " ip dhcp client client-id ascii cisco-aabb.cc00.0260-Gi2"


def _with_autoinstall(line=AUTOINSTALL, interface="interface GigabitEthernet2\n"):
    """r2's real capture, one line added inside the interface AutoInstall leased on."""
    return _text("r2").replace(interface, interface + line.rstrip("\n") + "\n", 1)


class TestAutoInstallsClientId:
    """C485 (the operator, 2026-10-05): AutoInstall writes `ip dhcp client client-id ascii
    cisco-<dotted MAC>-<the interface's SHORT name>` inside the interface it took its lease
    on. It is the device's own, like the licence UDI: never intent, never sent, never
    residue, never blocking. Only that exact form, matched against the interface as IOS
    writes it; a client-id a person chose stays configuration."""

    def test_it_is_in_no_parse_and_the_round_trip_is_whole(self):
        from modules.nsot.parsers import get_parser
        from modules.nsot.roundtrip import validate_device
        text = _with_autoinstall()
        hv = get_parser("cisco_iosxe").parse(text)
        held = [l for i in hv.get("interfaces") or [] for l in i.get("unmodeled") or []]
        assert not [l for l in held if "client-id" in l], held
        r = validate_device(text, "cisco_iosxe")
        assert r.get("ok") and r.get("round_trip_fidelity") == 100.0, r.get("details")

    def test_device_owned_names_it_with_its_interface(self):
        from modules.nsot import normalize
        assert ("interface GigabitEthernet2: ip dhcp client client-id ascii "
                "cisco-aabb.cc00.0260-Gi2") in normalize.device_owned(_with_autoinstall())

    def test_it_is_never_sent_and_never_residue(self):
        from modules.nsot.deploy import merge_commands, merge_diff
        from modules.nsot.parsers import get_parser
        device = _with_autoinstall()
        rendered = _render(get_parser("cisco_iosxe").parse(_text("r2")), "cisco_iosxe")
        assert not [l for l in merge_commands(rendered, device) if "client-id" in l]
        assert not [r for r in merge_diff(rendered, device)["residue"] if "client-id" in str(r)]

    @pytest.mark.parametrize("line,interface", [
        # The long name, as the seed wrongly wrote it: not what the device writes.
        (" ip dhcp client client-id ascii cisco-aabb.cc00.0260-GigabitEthernet2",
         "interface GigabitEthernet2\n"),
        # Another interface's name inside this one: not AutoInstall's.
        (" ip dhcp client client-id ascii cisco-aabb.cc00.0260-Gi3", "interface GigabitEthernet2\n"),
        # A client-id a person chose.
        (" ip dhcp client client-id ascii site-12-uplink", "interface GigabitEthernet2\n"),
        (" ip dhcp client client-id GigabitEthernet2", "interface GigabitEthernet2\n"),
    ])
    def test_any_other_client_id_stays_configuration(self, line, interface):
        from modules.nsot import normalize
        text = _with_autoinstall(line, interface)
        assert not [h for h in normalize.device_owned(text) if "client-id" in h]
        assert line.rstrip() in normalize.strip_for_roundtrip(text)


def _serial(name):
    """The serial r2's real capture's licence UDI line names: the identity the second DHCP
    client sends."""
    return re.search(r"^license udi pid \S+ sn (\S+)\s*$", _text(name), re.M).group(1)


class TestAutoInstallsSerialClientId:
    """C1479 (measured 2026-10-21 from R6's and R7's captures): a configless C8000v's second DHCP
    client sends its SERIAL NUMBER, and AutoInstall writes whichever client-id was answered, so
    R7's seed held `ip dhcp client client-id ascii <its serial>` and blocked its deploys where
    R6's MAC form did not. The serial form is the device's own when it is exactly the serial its
    licence UDI names; any other text stays configuration."""

    def test_its_own_serial_is_device_owned_never_parsed_never_sent(self):
        from modules.nsot import normalize
        from modules.nsot.deploy import merge_commands, merge_diff
        from modules.nsot.parsers import get_parser
        from modules.nsot.roundtrip import validate_device
        line = f" ip dhcp client client-id ascii {_serial('r2')}"
        text = _with_autoinstall(line)
        assert f"interface GigabitEthernet2: {line.strip()}" in normalize.device_owned(text)
        hv = get_parser("cisco_iosxe").parse(text)
        held = [l for i in hv.get("interfaces") or [] for l in i.get("unmodeled") or []]
        assert not [l for l in held if "client-id" in l], held
        r = validate_device(text, "cisco_iosxe")
        assert r.get("ok") and r.get("round_trip_fidelity") == 100.0, r.get("details")
        rendered = _render(get_parser("cisco_iosxe").parse(_text("r2")), "cisco_iosxe")
        assert not [l for l in merge_commands(rendered, text) if "client-id" in l]
        assert not [x for x in merge_diff(rendered, text)["residue"] if "client-id" in str(x)]

    def test_another_serial_or_none_stays_configuration(self):
        from modules.nsot import normalize
        line = " ip dhcp client client-id ascii " + _serial("r2") + "7"
        text = _with_autoinstall(line)
        assert not [h for h in normalize.device_owned(text) if "client-id" in h]
        assert line.rstrip() in normalize.strip_for_roundtrip(text)
        # A configuration naming no serial judges the serial form as configuration.
        own = f" ip dhcp client client-id ascii {_serial('r2')}"
        bare = re.sub(r"^license udi pid .*$\n", "", _with_autoinstall(own), flags=re.M)
        assert own.rstrip() in normalize.strip_for_roundtrip(bare)


#: The fleet's IOS-XE captures that run BGP (measured 2026-10-17: r3, r4 and r5 of the five).
BGP_XE = [n for n in NAMES if SELF_SIGNED.search(_text(n)) and "\nrouter bgp " in _text(n)]
LOG_CHANGES = " bgp log-neighbor-changes"


def _intent_without_it(name):
    """The device's real capture parsed as intent, with `bgp log-neighbor-changes` left out of
    its BGP settings: the intent W4's person wrote (step 48), which never sent the line."""
    from modules.nsot.parsers import get_parser
    hv = get_parser("cisco_iosxe").parse(_text(name))
    bgp = dict(hv["routing"]["bgp"])
    bgp["settings"] = [s for s in bgp.get("settings") or [] if s != LOG_CHANGES.strip()]
    return dict(hv, routing=dict(hv["routing"], bgp=bgp))


class TestBgpLogNeighborChanges:
    """C1182 (the operator, W4 after step 50, 2026-10-17): after s5's first deploy its intent
    departed by "- bgp log-neighbor-changes". IOS-XE writes the line under `router bgp` on its
    own: every IOS-XE capture that runs BGP holds it, and s5's intent never sent it. It is the
    device's own, as AutoInstall's client-id is: never intent, never sent, never residue,
    never a departure. Only that exact line directly under `router bgp`; its negation, a
    person's choice, stays configuration."""

    def test_every_ios_xe_bgp_capture_holds_it(self):
        """The measurement the declaration stands on, kept as a floor."""
        assert BGP_XE == ["r3", "r4", "r5"], BGP_XE
        for n in BGP_XE:
            assert f"\n{LOG_CHANGES}\n" in _text(n), n

    @pytest.mark.parametrize("name", BGP_XE)
    def test_intent_without_it_matches_the_device_that_added_it(self, name):
        from modules.nsot.render_artifact import build_artifact
        hv = _intent_without_it(name)
        assert LOG_CHANGES.strip() not in _render(hv, "cisco_iosxe")
        a = build_artifact(name, _text(name), "cisco_iosxe", host_vars=hv)
        missing = (a.report or {}).get("details", {}).get("missing") or []
        assert not [m for m in missing if "log-neighbor" in m.get("line", "")], missing
        assert not a.intent_drift["differs"], a.report.get("details")

    @pytest.mark.parametrize("name", BGP_XE)
    def test_it_is_in_no_parse_never_sent_and_never_residue(self, name):
        from modules.nsot import normalize
        from modules.nsot.deploy import merge_commands, merge_diff
        from modules.nsot.parsers import get_parser
        hv = get_parser("cisco_iosxe").parse(_text(name))
        assert LOG_CHANGES.strip() not in (hv["routing"]["bgp"].get("settings") or [])
        # Intent committed before this, seeded with the line, still renders it: not sent.
        old = dict(hv, routing=dict(hv["routing"], bgp=dict(
            hv["routing"]["bgp"], settings=[LOG_CHANGES.strip()]
            + list(hv["routing"]["bgp"].get("settings") or []))))
        for intent in (old, _intent_without_it(name)):
            rendered = _render(intent, "cisco_iosxe")
            assert not [l for l in merge_commands(rendered, _text(name)) if "log-neighbor" in l]
            assert not [r for r in merge_diff(rendered, _text(name))["residue"]
                        if "log-neighbor" in str(r)]
        asn = re.search(r"^router bgp (\d+)$", _text(name), re.M).group(1)
        assert f"router bgp {asn}: bgp log-neighbor-changes" in \
            normalize.device_owned(_text(name))

    def test_classic_ios_prints_nothing_of_it_under_a_new_process(self):
        """C1230, measured on IOS 15.2: the header came back alone."""
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures",
                            "operational", "platform_defaults", "observe_2026-12-20T0500Z",
                            "s1__removal_probe_observe.json")
        with open(path, encoding="utf-8") as fh:
            (step,) = json.load(fh)["observed"]["print.router-bgp"]["steps"]
        assert step["sent"] == step["appeared"] == ["router bgp 64999"] and not step["error"]

    @pytest.mark.parametrize("line", [" no bgp log-neighbor-changes",
                                      "  bgp log-neighbor-changes"])
    def test_its_negation_and_any_other_depth_stay_configuration(self, line):
        from modules.nsot import normalize
        text = _text("r3").replace(f"\n{LOG_CHANGES}\n", f"\n{line}\n", 1)
        assert line in normalize.strip_for_roundtrip(text)
        assert not [h for h in normalize.device_owned(text) if "log-neighbor" in h]

    def test_outside_router_bgp_it_stays_configuration(self):
        from modules.nsot import normalize
        text = _text("r3").replace("\nrouter bgp ", "\nrouter ospf 9\n" + LOG_CHANGES
                                   + "\n!\nrouter bgp ", 1)
        kept = normalize.strip_for_roundtrip(text)
        assert kept[kept.index("router ospf 9") + 1] == LOG_CHANGES, kept


def test_device_owned_names_the_devices_own_blocks_and_nothing_else():
    from modules.nsot import normalize
    text = _text("r2").replace("\nend", "\nbanner motd ^C\nAuthorised use only\n^C\nend", 1)
    owned = normalize.device_owned(text)
    assert owned == ["crypto pki trustpoint TP-self-signed-2968666059",
                     "crypto pki certificate chain TP-self-signed-2968666059",
                     "crypto pki certificate chain SLA-TrustPoint",
                     "license udi pid C8000V sn 9XXXXXXXXXX"]
    assert any(h.startswith("banner motd") for h in normalize.excluded_unrenderable(text)), \
        "a banner is excluded for another reason, and is not the device's own"
    assert normalize.device_owned("crypto pki trustpoint MY-CA\n enrollment terminal\n") == []
    assert normalize.device_owned(" crypto pki trustpoint TP-self-signed-1\n") == [], \
        "only a top-level block opens one"
