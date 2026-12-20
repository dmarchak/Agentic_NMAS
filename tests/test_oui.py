"""Who made a network card, from IEEE's vendored registry (modules/nsot/oui.py, C2973).

Purpose: a found host is named after its maker when IEEE lists one, and never after a guess: a
made-up MAC, a group's and a block IEEE divides further have no maker of their own.

The assignments asserted are read from the file's own text here, not through the module."""

import os
import re

import pytest

from modules.nsot import hosts_found as H

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(HERE, "modules", "nsot", "ieee_oui.tsv")


def oui():
    from modules.nsot import oui as O
    return O


def listed() -> dict:
    with open(TABLE, encoding="utf-8") as fh:
        return dict(line.rstrip("\n").split("\t") for line in fh)


def test_the_registry_is_whole_and_holds_organisations_only():
    rows = listed()
    sizes = {n: sum(1 for d in rows if len(d) == n) for n in (6, 7, 9)}
    assert sum(sizes.values()) == len(rows) and sizes[6] > 30000 and sizes[9] > 5000, sizes
    assert all(re.fullmatch(r"[0-9A-F]+", d) for d in rows)
    # An organisation's postal address, a column of IEEE's file, is nobody's need here.
    assert max(len(n) for n in rows.values()) < 130


def test_a_mac_is_its_longest_assignments():
    rows = listed()
    small = next(d for d in rows if len(d) == 9 and rows[d].lower() != "private")
    mac = ":".join(re.findall("..", small + "001"))
    assert rows[small[:6]] == "IEEE Registration Authority", "the block it is cut from"
    assert oui().vendor(mac) == rows[small]
    assert oui().vendor(mac.upper().replace(":", "-")) == rows[small], "however it is written"


@pytest.mark.parametrize("mac, why", [
    ("f6:8e:38:00:00:03", "the locally administered bit: a phone made it up"),
    ("f5:8e:38:00:00:03", "a group's"), ("f4:8e:38", "not a whole MAC"), ("", "none"),
])
def test_a_mac_with_no_maker_has_none(mac, why):
    assert oui().vendor("f4:8e:38:00:00:03") == listed()["F48E38"] == "Dell Inc."
    assert oui().vendor(mac) == "", why


def test_a_block_ieee_divides_is_nobodys_until_the_part_is_listed():
    rows = listed()
    block = next(d for d in rows if rows[d] == "IEEE Registration Authority"
                 and not any(f"{d}F" in other for other in rows))
    assert oui().vendor(":".join(re.findall("..", block + "F00000"))) == ""


@pytest.mark.parametrize("mac, name", [
    ("f4:8e:38:00:00:03", "dell-f48e38000003"), ("02:00:00:00:00:09", "host-020000000009")])
def test_a_found_host_is_named_for_its_maker_or_plainly(mac, name):
    assert H.mac_name(mac) == name and H.NAME.match(name)


def test_every_makers_name_gives_a_host_name_or_none():
    O = oui()
    shorts = {O.short(n) for n in listed().values()}
    assert len(shorts) > 10000
    assert all(not s or H.NAME.match(f"{s}-f48e38000003") for s in shorts)


def test_the_table_is_made_from_ieees_three_files_the_longest_last(tmp_path):
    head = "Registry,Assignment,Organization Name,Organization Address\n"
    (tmp_path / "oui.csv").write_text(head + 'MA-L,AABBCC,"Example,  Inc.",1 Road\n')
    (tmp_path / "mam.csv").write_text(head + "MA-M,AABBCD1,Other,2 Road\n")
    (tmp_path / "oui36.csv").write_text(head + "MA-S,AABBCE123,Third,\nMA-S,AABBCE124,,\n")
    assert oui().rows(str(tmp_path)) == [("AABBCC", "Example, Inc."), ("AABBCD1", "Other"),
                                         ("AABBCE123", "Third")]
