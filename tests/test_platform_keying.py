"""Every consumer of a platform key names which keying it expects.

**Three namespaces, and only one is stored.**

* **dialect** — `cisco_ios`, `cisco_iosxe`. The canonical form. The manifest
  records it, the parsers key on it, and so do the template directories and
  `bootstrap_config`.
* **NetBox slug** — `cisco-ios`, `cisco-ios-xe`. An input. `platform_map` is
  keyed on it and NetBox speaks it.
* **Netmiko driver** — `cisco_ios`, `cisco_xe`. A different input, and it
  overlaps the dialect namespace on `cisco_ios`, which is why conflating them
  once made "change device_type to cisco_xe" alter transport.

`platform.py` owns every translation. **There is no `PlatformRef`**, and the
reason is worth stating: `ListRef` exists because a list's name and its slug
are *both stored and compared to each other*. A platform has **one** stored
form and two input formats — a translation problem, not an identity one. The
failure this guards against is an input format reaching a table keyed on the
canonical one, which `assert_dialect()` refuses at the boundary.

Measured once, in `/onboard/platforms`: NetBox slugs looked up in a
dialect-keyed table missed, returned the default, and reported **every**
platform unblocked — including the one stage D blocks.
"""

import io
import os
import re

import pytest

from tests.source_index import tracked

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SLUGS = ("cisco-ios", "cisco-ios-xe")
DIALECTS = ("cisco_ios", "cisco_iosxe")
DRIVERS = ("cisco_xe", "cisco_xe_ssh", "cisco_ios_ssh")

#: Every file carrying a platform literal, and **which keying it means**.
#: A file that grows one and is not listed here fails the test below — the
#: point being that "which namespace is this?" is answered once, in writing,
#: rather than inferred from the value by each new reader.
KEYING = {
    "modules/nsot/platform.py":             "both",   # the translator itself
    "modules/nsot/parsers/__init__.py":     "both",   # a registry accepting any input
    "modules/settings_schema.py":           "both",   # platform_map: slug keys, driver values
    "modules/nsot/bootstrap_config.py":     "dialect",
    "modules/heal/diagnose.py":             "dialect",   # its reads' templates, by dialect
    # C3640: the connections read asked of IOS-XE alone (`CONNECTION_DIALECTS`), by dialect.
    "modules/heal/diagnose_stream.py":      "dialect",
    "modules/heal/bounce.py":               "dialect",   # the revert timer measured, by dialect
    # 17215a95: the telemetry stack restart's check that the device is IOS-XE, by dialect.
    "modules/heal/stream_checks.py":        "dialect",
    "modules/ai/router_reads.py":           "dialect",   # AI_READS' shapes, by dialect (H24)
    # MEASURED: the config dialects the read-only account's level lines were measured on
    # (`read_account_lines`, the operator, 2026-11-13), compared with platform_for_device().
    "modules/nsot/privilege_exec.py":       "dialect",
    "modules/nsot/templates_repo.py":       "dialect",
    "modules/nsot/parsers/base.py":         "dialect",
    "modules/nsot/parsers/cisco_ios.py":    "dialect",
    "modules/nsot/parsers/cisco_iosxe.py":  "dialect",
    # BOOT_SECONDS: each platform's measured boot, keyed as the inventory's `platform`.
    "modules/nsot/reload_op.py":            "dialect",
    # TELEMETRY_PLATFORMS: the dialect the telemetry section applies to.
    "modules/nsot/profile_propose.py":      "dialect",
    "modules/nsot/ip_sla_policy.py":        "dialect",
    # PRINTED: the lines an image prints at its default, each rule for the dialect it was
    # measured on, compared with the caller's dialect (Restore or keep's prerequisite).
    "modules/nsot/platform_defaults.py":    "dialect",
    "modules/nsot/manifest.py":             "dialect",
    # The OSPFv3 target file is IOS-XE only (vIOS does not implement
    # OSPFV3-MIB): compared with platform_for_device(), a dialect.
    "modules/prometheus_targets.py":        "dialect",
    # Coverage words per platform, compared with the manifest's platform
    # (platform_for_device()): the dialect.
    "modules/monitoring_coverage.py":       "dialect",
    # (modules/nsot/approve_op.py left 2026-11-27: its platform words are platform.FACT_WORDS,
    # C4275, so it holds no platform literal of its own.)
    # C1506: the old text guess's `ios` platform is corrected only for a device whose
    # dialect (platform_for_device()) is not IOS's.
    "modules/netbox_client.py":             "dialect",
    # Out-of-band ZTP's SESSION_LINES, keyed on a console profile's `platform`: the dialect.
    "modules/nsot/console_ztp.py":          "dialect",
    "scripts/netmiko_timing_probe.py":      "driver",
    "scripts/nsot_metric_diff.py":          "dialect",
    # The change-record cases' CAPTURE_BANNERS: a capture's banner to its parser's platform,
    # read from the capture, never from the device's name (2026-10-29).
    "modules/ai/cases.py":                  "dialect",
    # C3757: Mercury's rule for raw lines, its measured shapes per config dialect (`MEASURED`),
    # compared with a command plan's platform_for_device(); the plan's template check names
    # one dialect only to phrase a refusal its rule makes whatever the dialect.
    "modules/nsot/command_policy.py":       "dialect",
    "modules/nsot/command_plan.py":         "dialect",
}


def _literals(path):
    text = io.open(os.path.join(ROOT, path), encoding="utf-8",
                   errors="replace").read()
    found = {"slug": False, "dialect": False, "driver": False}
    for value in SLUGS:
        if re.search(r'["\']' + re.escape(value) + r'["\']', text):
            found["slug"] = True
    for value in DIALECTS:
        if re.search(r'["\']' + re.escape(value) + r'["\']', text):
            found["dialect"] = True
    for value in DRIVERS:
        if re.search(r'["\']' + re.escape(value) + r'["\']', text):
            found["driver"] = True
    return found


def _files_with_platform_literals():
    out = []
    for path in tracked("modules", "routes", "scripts", suffix=".py"):
        if "__pycache__" in path:
            continue
        rel = os.path.relpath(path, ROOT)
        if any(_literals(rel).values()):
            out.append(rel.replace(os.sep, "/"))
    return sorted(out)


class TestEveryConsumerDeclaresItsKeying:

    def test_the_scan_finds_something(self):
        """The set-difference rule: `declared - found` is empty when `found`
        is empty, so the floor comes first."""
        assert len(_files_with_platform_literals()) >= 12

    def test_every_file_with_a_platform_literal_is_declared(self):
        undeclared = [f for f in _files_with_platform_literals()
                      if f not in KEYING]
        assert not undeclared, (
            "these carry a platform literal and do not say which keying they "
            "mean — three namespaces overlap on `cisco_ios`, so a reader "
            "cannot tell from the value: " + str(undeclared))

    def test_no_ghosts(self):
        """A declaration for a file that no longer has one is a decision
        about nothing, and hides the day the file grows one back."""
        live = set(_files_with_platform_literals())
        assert [f for f in KEYING if f not in live] == []

    @pytest.mark.parametrize("path,keying", sorted(KEYING.items()))
    def test_the_declaration_matches_what_is_there(self, path, keying):
        found = _literals(path)
        if keying == "dialect":
            assert found["dialect"], f"{path} declares dialect and has none"
            assert not found["slug"], (
                f"{path} declares dialect and contains a NetBox slug — "
                "translate with platform_for_device() instead")
        elif keying == "slug":
            assert found["slug"] and not found["dialect"], path


class TestTheBoundaryRefusesTheWrongNamespace:
    """The failure was silent: a miss returned the default, and in a gate the
    default is "allowed"."""

    def test_a_slug_is_refused(self):
        from modules.nsot.platform import assert_dialect

        with pytest.raises(ValueError) as excinfo:
            assert_dialect("cisco-ios-xe")
        assert "platform_for_device()" in str(excinfo.value)

    def test_a_netmiko_driver_is_refused(self):
        from modules.nsot.platform import assert_dialect

        with pytest.raises(ValueError):
            assert_dialect("cisco_xe")

    def test_a_dialect_passes_through(self):
        from modules.nsot.platform import assert_dialect

        assert assert_dialect("cisco_iosxe") == "cisco_iosxe"

    def test_build_plan_refuses_a_slug(self):
        """The call site that silently opened a gate."""
        from modules.nsot.onboard import build_plan

        with pytest.raises(ValueError):
            build_plan(hostname="r6", platform="cisco-ios-xe",
                       list_name="probe")

    def test_the_route_translates_rather_than_copying_the_map(self):
        from tests.astcheck import calls_in

        from routes import onboard

        assert calls_in(onboard._dialect, "platform_for_device") == 1
        assert calls_in(onboard.platform_choices, "platform_for_device") == 1   # both pages

    def test_there_is_one_translation_table(self):
        """A second copy is how the two come to disagree about what
        `cisco-ios` means."""
        import io

        hits = []
        for path in tracked("modules", "routes", suffix=".py"):
            if "__pycache__" in path:
                continue
            text = io.open(path, encoding="utf-8",
                           errors="replace").read()
            if re.search(r'"cisco-ios-xe"\s*:\s*"cisco_iosxe"', text):
                hits.append(os.path.relpath(path, ROOT))
        assert hits == [os.path.join("modules", "nsot", "platform.py")], hits


def test_a_platform_is_named_in_words_by_one_table():
    """C4275 (one owner per piece of state): the platform's name in words ("IOS", "IOS-XE") is
    one table, `platform.FACT_WORDS`; the command policy's refusals, the template approval page
    and Monitoring › Coverage read it, so a platform added there is named in words on every
    screen, never by its key on some."""
    from modules import monitoring_coverage
    from modules.nsot import approve_op, command_policy, platform

    for name, table in (("command_policy.DIALECT_WORDS", command_policy.DIALECT_WORDS),
                        ("approve_op.PLATFORM_WORDS", approve_op.PLATFORM_WORDS),
                        ("monitoring_coverage._PLATFORM_WORDS",
                         monitoring_coverage._PLATFORM_WORDS)):
        assert table is platform.FACT_WORDS, name
    assert platform.FACT_WORDS == {"cisco_ios": "IOS", "cisco_iosxe": "IOS-XE"}


def test_c4248_a_platform_in_a_sentence_is_said_in_words():
    from modules.nsot import platform
    assert platform.platform_words("cisco_ios") == "IOS"
    assert platform.platform_words("cisco_iosxe") == "IOS-XE"
    assert platform.platform_words("arista_eos") == "arista_eos"      # no words held: its key
    assert platform.platform_words("") == "an unknown platform"
    assert platform.platform_words("", "this platform") == "this platform"


#: A sentence saying what was measured on a platform, with the platform's key put in whole
#: (C4248: eleven such sentences said "cisco_iosxe" where Mercury holds "IOS-XE").
MEASURED_ON_A_KEY = (r'measured on \{(dialect|platform|p\[.dialect.\])(\s+or\s+[^}]*)?\}'
                     r'|measured on cisco_ios')


def test_c4248_no_measurement_sentence_names_a_platform_by_its_key():
    import os
    import re

    from tests.source_index import tracked
    hand = re.compile(MEASURED_ON_A_KEY)
    read, found = 0, []
    for path in tracked("modules", "routes", suffix=".py"):
        read += 1
        with open(path, encoding="utf-8") as fh:
            found += [f"{os.path.basename(path)}:{i}" for i, line in enumerate(fh, 1)
                      if hand.search(line)]
    assert read > 300, f"the scan read {read} files"
    assert found == [], f"a platform named by its key; use platform.platform_words: {found}"
    assert hand.search("the revert timer is not measured on {dialect or 'an unknown platform'}")
    assert hand.search('"measured on cisco_ios (s4, 2026-09-29): `no logging buffered <n>`')
    assert hand.search("f\"; the removal measured on {p['dialect']}\")")
    assert not hand.search("not measured on {platform_words(dialect)}")
