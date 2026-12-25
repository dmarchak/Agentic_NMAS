"""Round-trip validation against real sanitized configs.

Built against `tests/fixtures/configs/`, not only synthetic snippets: a parser
that handles configs I wrote is not evidence of much.

Central properties:

* **Fidelity** — render(extract(config)) reproduces the config.
* **Fixed point** — extract → render → extract again produces byte-identical
  YAML. This catches parser/template asymmetries that comparison normalisation
  would otherwise hide, e.g. a parser that accepts two spellings and a template
  that only emits one.
* **Ordering policy** — a reordered ACL fails; reordered BGP neighbors pass.
"""

import os

import pytest

from modules.nsot import hostvars, normalize, roundtrip
from modules.nsot.parsers import get_parser

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "configs")

DEVICES = [
    ("s1_vios_l2.cfg", "cisco_ios", "s1"),
    ("r1_c8000v.cfg", "cisco_xe", "r1"),
]


def _config(filename):
    with open(os.path.join(FIXTURES, filename), encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture(params=DEVICES, ids=[d[2] for d in DEVICES])
def device(request):
    filename, platform, hostname = request.param
    return {"config": _config(filename), "platform": platform, "hostname": hostname}


class TestRoundTripFidelity:
    def test_renders_without_error(self, device):
        report = roundtrip.validate_device(device["config"], device["platform"])
        assert not report.get("error"), report.get("error")

    def test_nothing_missing_from_render(self, device):
        report = roundtrip.validate_device(device["config"], device["platform"])
        missing = report["details"]["missing"]
        assert missing == [], f"{len(missing)} line(s) not reproduced: " + \
            "; ".join(m["line"][:60] for m in missing[:5])

    def test_nothing_extra_in_render(self, device):
        report = roundtrip.validate_device(device["config"], device["platform"])
        extra = report["details"]["extra"]
        assert extra == [], f"{len(extra)} invented line(s): " + \
            "; ".join(e["line"][:60] for e in extra[:5])

    def test_full_fidelity(self, device):
        report = roundtrip.validate_device(device["config"], device["platform"])
        assert report["round_trip_fidelity"] == 100.0
        assert report["ok"] is True

    def test_modeled_coverage_meets_threshold(self, device):
        """The agreed bar: under 80% means extend 3a rather than narrow 3b."""
        report = roundtrip.validate_device(device["config"], device["platform"])
        assert report["modeled_coverage"] >= 80.0, (
            f"{device['hostname']} modelled only {report['modeled_coverage']}%")

    def test_hostname_extracted(self, device):
        report = roundtrip.validate_device(device["config"], device["platform"])
        assert report["hostname"] == device["hostname"]


class TestFixedPoint:
    """extract → render → extract again must be byte-identical."""

    def test_yaml_is_a_fixed_point(self, device):
        parser = get_parser(device["platform"])

        first = parser.parse(device["config"])
        rendered = roundtrip.render(first, first["platform"])
        second = parser.parse(rendered)

        yaml_one = hostvars.to_yaml(first)
        yaml_two = hostvars.to_yaml(second)
        assert yaml_one == yaml_two, (
            "extract→render→extract changed the YAML — the parser and template "
            "disagree about some construct")

    def test_to_yaml_is_a_fixed_point_at_its_own_boundary(self, device):
        """The serialiser, tested where the stores actually cross it.

        The test above feeds the **parser's** output in twice, and the parser
        always produces a ``secrets`` key — so ``to_yaml`` was only ever
        exercised on input it had not itself produced. Both host_vars stores
        round-trip through ``from_yaml``/``to_yaml``, and on that path the key
        is gone, which is where it silently emptied ``secret_refs``.

        Any serialiser two stores round-trip through needs this asserted
        directly, not inferred from a test of the thing that feeds it.
        """
        parser = get_parser(device["platform"])
        once = hostvars.to_yaml(parser.parse(device["config"]))
        twice = hostvars.to_yaml(hostvars.from_yaml(once))
        assert twice == once, (
            f"{device['hostname']}: to_yaml(from_yaml(to_yaml(x))) != to_yaml(x) "
            "— the serialiser loses information about its own output")

    def test_to_yaml_is_stable_under_repeated_passes(self, device):
        parser = get_parser(device["platform"])
        text = hostvars.to_yaml(parser.parse(device["config"]))
        for _ in range(3):
            text = hostvars.to_yaml(hostvars.from_yaml(text))
        assert text == hostvars.to_yaml(
            hostvars.from_yaml(hostvars.to_yaml(parser.parse(device["config"]))))

    def test_secret_refs_survive_the_serialiser_boundary(self, device):
        """Named separately because this is the field that was lost."""
        parser = get_parser(device["platform"])
        parsed = parser.parse(device["config"])
        expected = sorted((parsed.get("secrets") or {}).keys())

        twice = hostvars.from_yaml(
            hostvars.to_yaml(hostvars.from_yaml(hostvars.to_yaml(parsed))))
        assert twice["secret_refs"] == expected, (
            f"{device['hostname']}: expected {expected}, "
            f"got {twice['secret_refs']}")

    def test_second_render_is_identical(self, device):
        parser = get_parser(device["platform"])
        first = parser.parse(device["config"])
        render_one = roundtrip.render(first, first["platform"])
        render_two = roundtrip.render(parser.parse(render_one), first["platform"])
        assert render_one == render_two

    def test_secrets_survive_the_round_trip(self, device):
        """A hash must come back byte-identical: it cannot be regenerated."""
        parser = get_parser(device["platform"])
        first = parser.parse(device["config"])
        rendered = roundtrip.render(first, first["platform"])
        second = parser.parse(rendered)
        assert first["secrets"] == second["secrets"]
        for value in first["secrets"].values():
            assert value in rendered, f"secret {value[:12]}… not emitted verbatim"


class TestOrderingPolicy:
    """Ordered by default; unordered only where the device treats it as a set."""

    ACL_CONFIG = """hostname R9
ip access-list standard BLOCKLIST
 10 permit 203.0.113.1
 20 deny   203.0.113.2
 30 permit any
"""

    BGP_CONFIG = """hostname R9
router bgp 65001
 neighbor 203.0.113.1 remote-as 65002
 neighbor 203.0.113.2 remote-as 65003
 neighbor 203.0.113.3 remote-as 65004
"""

    def test_acl_is_order_significant(self):
        assert not roundtrip.section_is_unordered("ip access-list standard BLOCKLIST")

    def test_reordered_acl_is_reported(self):
        """A reordered ACL is a traffic-behaviour change, not an equivalence."""
        reordered = self.ACL_CONFIG.replace(
            " 10 permit 203.0.113.1\n 20 deny   203.0.113.2\n",
            " 20 deny   203.0.113.2\n 10 permit 203.0.113.1\n")
        report = roundtrip.compare(self.ACL_CONFIG, reordered)
        assert report["reordered_sections"] == 1
        assert report["ok"] is False

    def test_bgp_neighbors_are_order_insensitive(self):
        assert roundtrip.section_is_unordered("router bgp 65001")

    def test_reordered_bgp_neighbors_pass(self):
        reordered = self.BGP_CONFIG.replace(
            " neighbor 203.0.113.1 remote-as 65002\n neighbor 203.0.113.2 remote-as 65003\n",
            " neighbor 203.0.113.2 remote-as 65003\n neighbor 203.0.113.1 remote-as 65002\n")
        report = roundtrip.compare(self.BGP_CONFIG, reordered)
        assert report["ok"] is True
        assert report["reordered_sections"] == 0

    def test_prefix_lists_and_route_maps_are_ordered(self):
        for section in ("ip prefix-list PL-IN", "route-map RM-OUT permit 10",
                        "policy-map PM", "class-map CM", "ip sla 1"):
            assert not roundtrip.section_is_unordered(section), section

    def test_interface_bodies_are_unordered(self):
        """IOS reorders interface sub-commands itself, so their order is not ours."""
        assert roundtrip.section_is_unordered("interface GigabitEthernet0/1")

    def test_missing_acl_entry_is_not_hidden_by_reorder_logic(self):
        shorter = self.ACL_CONFIG.replace(" 20 deny   203.0.113.2\n", "")
        report = roundtrip.compare(self.ACL_CONFIG, shorter)
        assert report["missing_from_render"] == 1
        assert report["reordered_sections"] == 0


class TestCoverageAccounting:
    def test_unmodeled_counts_against_modeled_coverage(self):
        """A line parked in a pass-through block round-trips but is not modelled."""
        report = roundtrip.compare(
            "hostname R9\nfoo bar\n", "hostname R9\nfoo bar\n",
            host_vars={"unmodeled": [{"line": "foo bar", "children": []}],
                       "interfaces": []})
        assert report["unmodeled"] == 1
        assert report["round_trip_fidelity"] == 100.0
        assert report["modeled_coverage"] < 100.0

    def test_fidelity_and_coverage_answer_different_questions(self, device):
        report = roundtrip.validate_device(device["config"], device["platform"])
        assert report["round_trip_fidelity"] >= report["modeled_coverage"]

    def test_ranked_unmodeled_lists_devices(self):
        reports = [roundtrip.validate_device(_config(f), p) for f, p, _ in DEVICES]
        ranked = roundtrip.rank_unmodeled(reports)
        assert all("construct" in r and "devices" in r for r in ranked)
        assert ranked == sorted(ranked, key=lambda r: -r["occurrences"])


class TestInterfaceNameNormalisation:
    def test_abbreviated_and_full_names_compare_equal(self):
        short = "interface Gi0/1\n description uplink\n"
        long = "interface GigabitEthernet0/1\n description uplink\n"
        assert roundtrip.compare(short, long)["ok"] is True

    def test_references_inside_lines_are_normalised(self):
        a = "router rip\n passive-interface Gi0/2\n"
        b = "router rip\n passive-interface GigabitEthernet0/2\n"
        assert roundtrip.compare(a, b)["ok"] is True


class TestRealNmasGoldenShape:
    """A golden file as NMAS actually writes it, not as the device prints it.

    Every fixture in this repo was built from raw device output. A golden file
    on a real NMAS has three extra header lines NMAS adds itself, plus the two
    lines IOS prints above `show running-config`:

        ! Golden config — s4 (203.0.113.24)
        ! Saved: 2026-09-15 22:36:40
        ! Source: show startup-config
        Building configuration...
        Current configuration : 4240 bytes

    None of those can be rendered from a template, and `strip_for_roundtrip`
    was not removing them — so the first run against the real fleet reported
    exactly five unreproducible lines on all nine devices. The fixtures could
    not have caught it, because the fixtures were the wrong shape.
    """

    NMAS_HEADER = (
        "! Golden config — s4 (203.0.113.24)\n"
        "! Saved: 2026-09-15 22:36:40\n"
        "! Source: show startup-config\n"
        "!\n"
        "Building configuration...\n"
        "\n"
        "Current configuration : 4240 bytes\n"
    )

    def _as_nmas_golden(self, raw: str) -> str:
        """Wrap raw device output the way NMAS stores it."""
        return self.NMAS_HEADER + raw

    @pytest.mark.parametrize("filename,platform,hostname", DEVICES,
                             ids=[d[2] for d in DEVICES])
    def test_round_trips_with_the_nmas_header(self, filename, platform, hostname):
        wrapped = self._as_nmas_golden(_config(filename))
        report = roundtrip.validate_device(wrapped, platform)
        assert report["missing_from_render"] == 0, (
            "lines NMAS adds to a golden file were treated as config: "
            + "; ".join(m["line"] for m in report["details"]["missing"][:5]))
        assert report["extra_in_render"] == 0

    @pytest.mark.parametrize("filename,platform,hostname", DEVICES,
                             ids=[d[2] for d in DEVICES])
    def test_header_does_not_change_the_verdict(self, filename, platform, hostname):
        """Wrapping a config must not alter what the validator concludes."""
        raw = _config(filename)
        bare = roundtrip.validate_device(raw, platform)
        wrapped = roundtrip.validate_device(self._as_nmas_golden(raw), platform)
        assert wrapped["round_trip_fidelity"] == bare["round_trip_fidelity"]
        assert wrapped["modeled_coverage"] == bare["modeled_coverage"]

    def test_each_header_line_is_stripped(self):
        from modules.nsot.normalize import strip_for_roundtrip

        out = strip_for_roundtrip(self._as_nmas_golden("hostname s4\n"))
        joined = "\n".join(out)
        for line in ("! Golden config", "! Saved:", "! Source:",
                     "Building configuration", "Current configuration"):
            assert line not in joined, f"{line!r} survived stripping"
        assert "hostname s4" in joined

    def test_byte_count_line_is_not_mistaken_for_config(self):
        """`Current configuration : N bytes` varies with the config itself."""
        from modules.nsot.normalize import strip_for_roundtrip

        for size in (4240, 8905, 1):
            out = strip_for_roundtrip(f"Current configuration : {size} bytes\nhostname x\n")
            assert out == ["hostname x"]


class TestExcludedUnrenderableTravelsWithCoverage:
    """100% coverage with `unmodeled: []` read as "everything is modelled".

    ``strip_for_roundtrip()`` removes certificate chains and banners from
    **both** sides before comparing. The exclusion is right — a certificate
    body cannot be reproduced from intent, the same argument as a ``$9$`` hash
    — but it happens silently, so the figure beside it claimed more than it had
    examined. On r2 that hid two ``crypto pki certificate chain`` blocks: not
    modelled, not unmodelled, not counted.

    Named rather than counted, because "2 blocks excluded" is no more
    answerable than "100%". Information only: ``template_report`` remains the
    gate.
    """

    WITH_CERT = (
        "hostname r2\n"
        "crypto pki trustpoint TP-self-signed-2968666059\n"
        " enrollment selfsigned\n"
        "crypto pki certificate chain TP-self-signed-2968666059\n"
        " certificate self-signed 01\n"
        "  30820330 30820218 A0030201 02020101 300D0609\n"
        "  2A864886 F70D0101 05050030 31312F30 2D060355\n"
        "  quit\n"
        "crypto pki certificate chain SLA-TrustPoint\n"
        " certificate ca 01\n"
        "  30820245 308201AE A0030201 02020102\n"
        "  quit\n"
        "ip routing\n"
    )
    WITHOUT_CERT = "hostname s3\nip routing\n"

    def test_a_config_with_a_certificate_chain_reports_it(self):
        found = normalize.excluded_unrenderable(self.WITH_CERT)
        assert found == [
            "crypto pki trustpoint TP-self-signed-2968666059",   # the device's own (C397)
            "crypto pki certificate chain TP-self-signed-2968666059",
            "crypto pki certificate chain SLA-TrustPoint",
        ]

    def test_a_config_without_one_reports_zero(self):
        assert normalize.excluded_unrenderable(self.WITHOUT_CERT) == []

    def test_coverage_is_still_100_and_the_exclusion_is_non_zero(self):
        """Both halves of the point, in one assertion pair."""
        report = roundtrip.compare(self.WITH_CERT, self.WITH_CERT)
        assert report["modeled_coverage"] == 100.0
        assert report["unmodeled"] == 0
        assert len(report["excluded_unrenderable"]) == 3      # the trustpoint too (C397)

    def test_a_clean_config_reports_an_empty_exclusion_list(self):
        report = roundtrip.compare(self.WITHOUT_CERT, self.WITHOUT_CERT)
        assert report["excluded_unrenderable"] == []

    def test_banners_are_named_too(self):
        text = "hostname r2\nbanner motd ^C\nUnauthorised use prohibited\n^C\nip routing\n"
        assert normalize.excluded_unrenderable(text) == ["banner motd ^C"]

    @pytest.mark.parametrize("fn", ["strip_for_roundtrip", "excluded_unrenderable"])
    def test_c4479_a_bare_bang_inside_a_banner_is_its_text(self, fn):
        """A banner ends at its `^C`; a bare `!` line before it is banner text, never the end
        (ended there, `^C` and the text after it were read as configuration). One whose `^C`
        never comes still ends at its first bare `!`, never swallowing the rest."""
        text = ("hostname r2\nbanner login ^C\nAuthorised use only\n!\nlogin interface vlan 1\n"
                "^C\nip routing\n")
        unclosed = "hostname r2\nbanner motd #\nAuthorised use only\n!\nip routing\n"
        got = getattr(normalize, fn)(text), getattr(normalize, fn)(unclosed)
        if fn == "strip_for_roundtrip":
            assert got == (["hostname r2", "ip routing"], ["hostname r2", "ip routing"])
            assert roundtrip.compare(text, "hostname r2\nip routing\n")["ok"] is True
        else:
            assert got == (["banner login ^C"], ["banner motd #"])

    def test_the_certificate_body_is_still_stripped_from_the_comparison(self):
        """The exclusion itself is unchanged — only the reporting is new."""
        stripped = normalize.strip_for_roundtrip(self.WITH_CERT)
        assert not any("30820330" in line for line in stripped)
        assert not any("certificate chain" in line for line in stripped)
        assert "hostname r2" in stripped

    def test_it_gates_nothing(self):
        """Non-zero exclusions must not make a report not-ok."""
        report = roundtrip.compare(self.WITH_CERT, self.WITH_CERT)
        assert report["excluded_unrenderable"]
        assert report["ok"] is True


class TestComparisonSeesNestingDepth:
    """The flat comparison could not tell these configs apart.

    ``split_blocks()`` appends every indented line to one ``children`` list
    regardless of depth, so ``roundtrip._sections()`` compared a two-level
    block as one level. Every line was present, so a render that hoisted BGP
    networks and neighbor activations out of their address-families scored
    **100%** — on precisely the three devices whose configs the comparison
    least understood.

    The corpus was never the problem: the fleet fixtures carried BGP
    address-families from the start. Parse and render flattened *symmetrically*,
    so the two sides agreed with each other while both disagreed with the
    device.

    What makes this worth a permanent test is where it sat. ``deploy``'s
    ``_section_chains()`` was depth-aware all along, and its docstring names
    this exact hazard — "sending ``neighbor … activate`` after only
    ``router bgp 65001`` applies it to the wrong address family, silently and
    successfully". The tool could compute the right answer and simultaneously
    report there was nothing to compute.
    """

    AT_REF = """hostname r9
!
router bgp 65002
 bgp router-id 10.255.1.15
 neighbor 198.51.100.0 remote-as 65001
 !
 address-family ipv4
  network 8.8.8.8 mask 255.255.255.255
  neighbor 198.51.100.0 activate
 exit-address-family
 !
 address-family ipv6
  network 2001:DB8:1::15/128
 exit-address-family
!
"""

    SWAPPED = AT_REF.replace(
        "  network 8.8.8.8 mask 255.255.255.255\n  neighbor 198.51.100.0 activate",
        "  network 2001:DB8:1::15/128\n  neighbor 198.51.100.0 activate").replace(
        "  network 2001:DB8:1::15/128\n exit-address-family\n!\n",
        "  network 8.8.8.8 mask 255.255.255.255\n exit-address-family\n!\n")

    HOISTED = """hostname r9
!
router bgp 65002
 bgp router-id 10.255.1.15
 neighbor 198.51.100.0 remote-as 65001
 !
 address-family ipv4
 exit-address-family
 !
 address-family ipv6
 exit-address-family
 network 8.8.8.8 mask 255.255.255.255
 neighbor 198.51.100.0 activate
 network 2001:DB8:1::15/128
!
"""

    def test_swapping_address_families_is_not_equivalent(self):
        """Same lines, wrong families. `configs_equivalent` said True."""
        out = roundtrip.configs_equivalent(self.AT_REF, self.SWAPPED)
        assert out["equal"] is False, (
            "two configs advertising different prefixes in different address "
            "families are not the same network state")
        assert out["only_left"] or out["only_right"]

    def test_hoisting_out_of_address_families_is_not_equivalent(self):
        """The r3/r4/r5 render shape, asserted directly."""
        out = roundtrip.configs_equivalent(self.AT_REF, self.HOISTED)
        assert out["equal"] is False
        moved = " ".join(out["only_left"] + out["only_right"])
        assert "address-family" in moved, (
            "the difference must name the container the lines left")

    def test_the_difference_names_the_full_path(self):
        out = roundtrip.configs_equivalent(self.AT_REF, self.HOISTED)
        assert any("router bgp 65002 > address-family" in entry
                   for entry in out["only_left"]), out["only_left"]

    def test_a_config_is_still_equivalent_to_itself(self):
        """Depth-awareness must not make everything differ from everything."""
        assert roundtrip.configs_equivalent(self.AT_REF, self.AT_REF)["equal"]
        assert roundtrip.configs_equivalent(self.HOISTED, self.HOISTED)["equal"]

    def test_reordering_within_a_family_is_still_not_a_difference(self):
        """Depth is the new rule; set-vs-order semantics are unchanged."""
        reordered = self.AT_REF.replace(
            "  network 8.8.8.8 mask 255.255.255.255\n  neighbor 198.51.100.0 activate",
            "  neighbor 198.51.100.0 activate\n  network 8.8.8.8 mask 255.255.255.255")
        assert roundtrip.configs_equivalent(self.AT_REF, reordered)["equal"]

    def test_bare_bangs_still_do_not_decide_it(self):
        assert roundtrip.configs_equivalent(
            self.AT_REF, self.AT_REF.replace("\n!\n", "\n"))["equal"]

    def test_compare_reports_the_hoisted_lines_against_their_container(self):
        report = roundtrip.compare(self.AT_REF, self.HOISTED)
        assert report["missing_from_render"] > 0
        sections = {row["section"] for row in report["details"]["missing"]}
        assert any("address-family" in s for s in sections), sections

    def test_the_global_scope_is_not_treated_as_an_ordered_section(self):
        """A template emits globals in its own order; that is not a difference.

        The flat comparison made every top-level line its own key, and keys are
        compared as a set — so it never checked global ordering either.
        Treating the new global bucket as ordered would smuggle in a rule the
        change was not meant to add, and it did: every device reported one
        reordered section named "".
        """
        shuffled = "\n".join(["!", "router bgp 65002", " bgp router-id 10.255.1.15",
                              " neighbor 198.51.100.0 remote-as 65001", " !",
                              " address-family ipv4",
                              "  network 8.8.8.8 mask 255.255.255.255",
                              "  neighbor 198.51.100.0 activate",
                              " exit-address-family", " !", " address-family ipv6",
                              "  network 2001:DB8:1::15/128",
                              " exit-address-family", "!", "hostname r9", ""])
        out = roundtrip.configs_equivalent(self.AT_REF, shuffled)
        assert out["equal"] is True, (out["only_left"], out["only_right"])
        assert roundtrip.compare(self.AT_REF, shuffled)["reordered_sections"] == 0


class TestAMissingVariableIsRefused:
    """Template from YAML (Lab 7's "template from YAML"): intent rendered through the real
    platform template is held to the golden by `TestRoundTripFidelity` above; this is the
    other half. A value the template reads and the intent lacks must REFUSE the render, naming
    the value (StrictUndefined, C568), never render an empty `hostname` line onto a device."""

    def test_the_render_refuses_and_names_what_is_missing(self, device):
        from jinja2 import UndefinedError
        hv = get_parser(device["platform"]).parse(device["config"])
        platform = hv.get("platform", device["platform"])
        rendered = roundtrip.render(dict(hv), platform)
        assert f"hostname {hv['hostname']}" in rendered.splitlines(), "the whole intent renders"
        missing = {k: v for k, v in hv.items() if k != "hostname"}
        with pytest.raises(UndefinedError) as exc:
            roundtrip.render(missing, platform)
        words = roundtrip.undefined_words(exc.value, missing, platform=platform)
        assert "`hostname`" in words and "the intent does not hold it" in words, words


class TestTheCompiledCodeIsKept:
    """`roundtrip._COMPILED` (C4184, the week plan's Stage 2): a template's compiled code is
    kept across renders, so nothing compiled may carry one render's values into another's,
    and a template whose text changed compiles again."""

    def test_clearing_the_cache_forgets_every_compiled_template(self):
        """Jinja's `BytecodeCache.clear` (its interface's third call): what was kept is gone,
        and the next load compiles again (nothing is read back)."""
        from jinja2 import DictLoader, Environment
        from modules.nsot import roundtrip
        store = roundtrip._Compiled()
        cache = store()
        env = Environment(loader=DictLoader({"t": "hostname {{ h }}"}), bytecode_cache=cache)
        assert env.get_template("t").render(h="r1") == "hostname r1"
        assert len(store._kept) == 1, "the compiled code was kept"
        cache.clear()
        assert not store._kept, store._kept

    @staticmethod
    def _library(tmp_path, text):
        root = tmp_path / "library"
        (root / "cisco_ios").mkdir(parents=True, exist_ok=True)
        (root / "cisco_ios" / "base.j2").write_text(text, encoding="utf-8")
        return str(root)

    def test_a_constant_secret_line_resolves_each_devices_own_value(self, tmp_path):
        """The device-write review of 2026-11-24, HIGH: Jinja folds a filter over a constant
        at compile time, so a kept compile of `"__secret__:enable" | resolve_secrets` held
        the first device's value for every later one. Each render resolves its own."""
        root = self._library(tmp_path, 'enable secret {{ "__secret__:enable" | resolve_secrets }}\n')
        first, second = (roundtrip.render({"hostname": h, "secrets": {"enable": v}},
                                          "cisco_ios", template_root=root)
                         for h, v in (("r1", "S1-ONE"), ("r2", "S2-TWO")))
        assert (first, second) == ("enable secret S1-ONE\n", "enable secret S2-TWO\n"), (
            first, second)

    def test_a_template_edited_in_place_renders_its_new_text(self, tmp_path):
        """A rewrite that keeps the file's mtime (two saves inside one tick of the clock)
        compiles again: the kept code is checked against the text, never the time."""
        root = self._library(tmp_path, "one {{ vars.hostname }}\n")
        path = os.path.join(root, "cisco_ios", "base.j2")
        mtime = os.stat(path).st_mtime_ns
        assert roundtrip.render({"hostname": "r1"}, "cisco_ios", template_root=root) == "one r1\n"
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("two {{ vars.hostname }}\n")
        os.utime(path, ns=(mtime, mtime))
        assert os.stat(path).st_mtime_ns == mtime, "the premise: the same mtime"
        assert roundtrip.render({"hostname": "r1"}, "cisco_ios", template_root=root) == "two r1\n"


# ── An access list's order, device against device (the review of 2026-12-02) ─────────────────

V6_ACL = ("hostname edge1\n"
          "ipv6 access-list V6-EDGE\n"
          " sequence 10 deny ipv6 host 2001:DB8::6 any\n"
          " sequence 20 permit ipv6 any any\n")
V6_SWAPPED = ("hostname edge1\n"
              "ipv6 access-list V6-EDGE\n"
              " sequence 10 permit ipv6 any any\n"
              " sequence 20 deny ipv6 host 2001:DB8::6 any\n")
V4_ACL = ("hostname edge1\n"
          "ip access-list extended EDGE-IN\n"
          " 10 deny ip host 192.0.2.6 any\n"
          " 20 permit ip any any\n")
V4_SWAPPED = ("hostname edge1\n"
              "ip access-list extended EDGE-IN\n"
              " 10 permit ip any any\n"
              " 20 deny ip host 192.0.2.6 any\n")


@pytest.mark.parametrize("left,right", [(V6_ACL, V6_SWAPPED), (V4_ACL, V4_SWAPPED)])
def test_a_reordered_access_list_is_never_equivalent_device_against_device(left, right):
    """The independent review of 2026-12-02 (C4443): C4429 dropped an entry's number inside
    the shared `_sections`, and `configs_equivalent` (the drift checks: the deploy's "device
    moved since its capture", Reload's drift gate, a heal's nothing-else-changed, Restore's
    residual) compares a section by membership, where the number is the entry's only record of
    its place: two devices whose entries swapped compared equal. IPv6 beside IPv4."""
    assert not roundtrip.configs_equivalent(left, right)["equal"]
    assert not roundtrip.stored_is_device(left, right)["equal"]
    assert roundtrip.configs_equivalent(left, left)["equal"], "the control: same is same"


def test_the_intent_check_still_reads_a_renumbered_entry_as_the_same():
    """C4429 kept where it belongs: the Intent check (`compare`, order-aware) and
    `canonical_lines` read an entry without its number, so a device's own numbering is never a
    difference from intent."""
    sent = "ipv6 access-list V6-EDGE\n permit ipv6 any any\n"
    printed = "ipv6 access-list V6-EDGE\n sequence 20 permit ipv6 any any\n"
    assert roundtrip.canonical_lines(sent) == roundtrip.canonical_lines(printed)
