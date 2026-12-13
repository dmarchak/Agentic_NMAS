"""The CLI grammar probe (C4382; the operator's decision of 2026-11-29: each platform's own `show ?`
tree, captured read-only per image): `modules/cli_grammar_probe.py`, its command line
`scripts/nmas-cli-grammar-probe`, and the grammar's reading in `modules/ai/cli_grammar.py`.

The probe MEASURES a device, so its tests hold its deciding, never a claim about a device: the
device is a stand-in at the session seam (`FakeIOS`) that keeps a line as IOS does, echoes what is
typed, answers ``?`` with the help for the line so far and redraws the line, and erases it on
Ctrl-U. **The help answers are NOT captures** (tests/fixtures holds no ``?`` listing: no capture
of one exists, tests/test_read_account_probe.py says the same of ``debug ?``); they are written in
IOS's help format (two spaces, the token, its description in a column; ``<cr>``, ``|``,
``<1-4094>``, ``A.B.C.D``, ``X:X:X:X::X``, ``WORD``). The probe's own run on a lab device is
what replaces them. What IS a capture: IOS-XE's refusal (`r3__show_foobar.txt`), both
platforms' ``show version`` lines and the fleet goldens' ``version`` lines.

IPv6 beside IPv4: the help offers ``A.B.C.D`` and ``X:X:X:X::X`` (and their prefixes), each
read as its own slot and each walked with its own documentation sample.
"""

import calendar
import contextlib
import importlib.util
import json
import os
import re
import types
from importlib.machinery import SourceFileLoader

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures")
SCRIPT = os.path.join(ROOT, "scripts", "nmas-cli-grammar-probe")
HOST, NET = "edge1", "net"
PROMPT = HOST + "#"
GOLDEN_IFACES = ["GigabitEthernet1", "GigabitEthernet2", "Loopback0"]


def _fix(*parts):
    with open(os.path.join(FIX, *parts), encoding="utf-8") as fh:
        return fh.read()


def _probe():
    import modules.cli_grammar_probe as P
    return P


def _grammar():
    import modules.ai.cli_grammar as G
    return G


def _help(*rows):
    """Help lines in IOS's format: two spaces, the token, two or more spaces, the words."""
    return "\r\n".join(f"  {tok}{' ' * max(2, 24 - len(tok))}{words}".rstrip()
                       for tok, words in rows)


CR, PIPE = ("<cr>", "<cr>"), ("|", "Output modifiers")
#: The stand-in's help, by the line typed. NOT captures (the module docstring says why).
HELPS = {
    "show ?": _help(("bgp", "BGP information"),
                    ("interfaces", "Interface status and configuration"),
                    ("ip", "IP information"), ("ipv6", "IPv6 information"),
                    ("memory", "Memory statistics"),
                    ("running-config", "Current operating configuration"),
                    ("tech-support", "Show system information for Tech-Support"),
                    ("flash:", "display information about flash: file system"),
                    ("version", "System hardware and software status"),
                    ("vlan", "VTP VLAN status")),
    "show bgp ?": _help(("ipv4", "Address family"), ("ipv6", "Address family"), CR),
    "show interfaces ?": _help(("GigabitEthernet", "GigabitEthernet IEEE 802.3z"),
                               ("Loopback", "Loopback interface"),
                               ("Tunnel", "Tunnel interface"),
                               ("counters", "Show interface counters"),
                               ("description", "Show interface description"), PIPE, CR),
    "show interfaces GigabitEthernet ?": _help(("<1-3>", "GigabitEthernet interface number")),
    "show interfaces Loopback ?": _help(("<0-2147483647>", "Loopback interface number")),
    "show interfaces GigabitEthernet1 ?": _help(
        ("accounting", "Show interface accounting"), ("counters", "Show interface counters"),
        ("description", "Show interface description"), PIPE, CR),
    "show interfaces GigabitEthernet1 description ?": _help(PIPE, CR),
    "show ip ?": _help(("route", "IP routing table"), ("dhcp", "Show items in the DHCP database")),
    "show ip route ?": _help(("Hostname or A.B.C.D", "Network to display information about or "
                                                     "hostname"),
                             ("connected", "Connected networks"),
                             ("vrf", "Display routing table for a VPN Routing/Forwarding "
                                     "instance"), PIPE, CR),
    "show ip route 192.0.2.1 ?": _help(("A.B.C.D", "Network mask"),
                                       ("longer-prefixes", "Show route matching the specified "
                                                           "Network/Mask pair only"), PIPE, CR),
    "show ip route vrf ?": _help(("WORD", "VPN Routing/Forwarding instance name")),
    "show ipv6 ?": _help(("route", "Show IPv6 route table entries")),
    "show ipv6 route ?": _help(("X:X:X:X::X", "IPv6 Address"),
                               ("X:X:X:X::X/<0-128>", "IPv6 prefix"),
                               ("connected", "Show only connected routes"), PIPE, CR),
    "show vlan ?": _help(("brief", "VTP all VLAN status in brief"),
                         ("id", "VTP VLAN status by VLAN id"), PIPE, CR),
    "show vlan id ?": _help(("<1-4094>", "ID number of the VLAN shown")),
}
#: Every other line's help: a leaf, so the walk ends.
LEAF = _help(PIPE, CR)


class FakeIOS:
    """A device at the session seam keeping one line as IOS does: what is typed is echoed and
    kept; ``?`` echoes, prints the help for the line so far and redraws the prompt and the
    line; Ctrl-U erases the line (*erase*: ``bs`` backspace, space, backspace per character;
    ``redraw`` a carriage return, the prompt, spaces, a carriage return and the prompt;
    ``none`` nothing, as a device that ignored it); Enter runs the line (recorded: the probe
    must never press it)."""

    base_prompt = HOST

    def __init__(self, helps=None, erase="bs", log=None, version=""):
        self.helps = dict(HELPS if helps is None else helps)
        self.erase, self.line, self.out = erase, "", ""
        self.log = [] if log is None else log
        self.version = version
        self.ran = []

    def write_channel(self, text):
        self.log.append(("type", text))
        for ch in text:
            if ch == "\x15":
                if self.erase == "bs":
                    self.out += "\x08 \x08" * len(self.line)
                elif self.erase == "redraw":
                    self.out += "\r" + PROMPT + " " * len(self.line) + "\r" + PROMPT
                if self.erase != "none":
                    self.line = ""
            elif ch == "?":
                key = self.line + "?"
                self.out += "?\r\n" + self.helps.get(key, LEAF) + "\r\n\r\n" + PROMPT + self.line
            elif ch in "\r\n":
                self.ran.append(self.line)
                self.out += "\r\n" + PROMPT
                self.line = ""
            else:
                self.line += ch
                self.out += ch

    def read_channel(self):
        out, self.out = self.out, ""
        return out

    def send_command(self, cmd, **kw):
        self.log.append(("read", cmd))
        return self.version

    def enable(self):
        self.log.append(("enable", ""))

    def cleanup(self, command="exit"):
        """Netmiko's own: Enter and ``exit`` typed before the close."""
        self.write_channel("\n")
        self.write_channel(command + "\n")

    def disconnect(self):
        self.cleanup()
        self.log.append(("disconnect", ""))


class Clock:
    """A clock the test moves: each read of it is *step* seconds after the last."""

    def __init__(self, step=0.01):
        self.t, self.step = 1000.0, step

    def __call__(self):
        self.t += self.step
        return self.t


def _walk(dev=None, **kw):
    dev = dev or FakeIOS()
    kw.setdefault("interfaces", GOLDEN_IFACES)
    kw.setdefault("roots", (("interfaces",), ("ip", "route"), ("ipv6", "route"), ("vlan",)))
    tree, stats = _probe().walk(dev, (PROMPT, HOST + ">"), clock=kw.pop("clock", Clock()),
                                sleep=lambda s: None, **kw)
    return dev, tree, stats


def _typed(dev):
    return [t for k, t in dev.log if k == "type"]


# ---------------------------------------------------------------------------- reading help

class TestReadingHelp:
    def test_a_help_answer_is_its_lines_between_the_echo_and_the_redraw(self):
        G = _grammar()
        text = ("show vlan ?\r\n" + HELPS["show vlan ?"]
                + "\r\n   continued words\r\n\r\n" + PROMPT + "show vlan ")
        entries, error = G.parse_help(text, "show vlan ?", (PROMPT,))
        assert error == ""
        assert [t for t, _w in entries] == ["brief", "id", "|", "<cr>"]
        assert entries[-1][1] == "<cr> continued words", "a wrapped description is joined"

    def test_a_refusal_is_the_devices_own_line_and_no_entries(self):
        refusal = _fix("operational", "r3__show_foobar.txt")   # a capture
        entries, error = _grammar().parse_help("show foobar ?\r\n" + refusal, "show foobar ?",
                                               (PROMPT,))
        assert entries == [] and error.startswith("% Invalid input detected")

    @pytest.mark.parametrize("token,kind", [
        ("<cr>", "cr"), ("|", "pipe"), ("description", "keyword"), ("ipv6", "keyword"),
        ("GigabitEthernet", "type"), ("Port-channel", "type"), ("BDI", "type"),
        ("A.B.C.D", "ipv4"), ("Hostname or A.B.C.D", "ipv4"), ("X:X:X:X::X", "ipv6"),
        ("A.B.C.D/nn", "prefix4"), ("X:X:X:X::X/<0-128>", "prefix6"), ("H.H.H", "mac"),
        ("WORD", "word"), ("LINE", "line"), ("<0-4294967295>", "range"),
        ("<a>", "unknown")])
    def test_each_token_is_read_as_its_kind_ipv6_beside_ipv4(self, token, kind):
        assert _grammar().kind_of(token)["kind"] == kind

    def test_a_range_keeps_its_numbers(self):
        assert _grammar().kind_of("<1-4094>") == {"kind": "range", "low": 1, "high": 4094}

    @pytest.mark.parametrize("capture,image,train", [
        ("r3__show_version_include_cisco_spaced_pipe_count.txt", "17.6.1a", "17.6"),
        ("s1__show_version_include_cisco_spaced_pipe_count.txt",
         "15.2(CML_NIGHTLY_20180619)FLO_DSGS7", "15.2")])
    def test_the_image_and_its_train_from_show_version_captures(self, capture, image, train):
        G = _grammar()
        got = G.image_of(_fix("operational", capture))
        assert got == image and G.train_of(got) == train

    @pytest.mark.parametrize("golden,train", [("r2.cfg", "17.6"), ("s1.cfg", "15.2")])
    def test_a_goldens_version_line_names_its_train(self, golden, train):
        assert _grammar().golden_train(_fix("configs", "fleet", golden)) == train

    def test_a_grammar_is_named_by_platform_and_train(self):
        assert _grammar().name_of("cisco_iosxe", "17.6") == "cisco_iosxe__17.6.json"


class TestTheTerminal:
    @pytest.mark.parametrize("erase", ["\x08 \x08" * 16,
                                       "\r" + PROMPT + " " * 16 + "\r" + PROMPT,
                                       "\x1b[16D\x1b[K"])
    def test_an_erased_line_leaves_the_prompt_alone(self, erase):
        before, after = _probe().screen_line(PROMPT + "show interfaces " + erase)
        assert before == PROMPT and after.strip() == ""

    def test_a_line_not_erased_is_not_the_prompt(self):
        before, _after = _probe().screen_line(PROMPT + "show interfaces ")
        assert before.rstrip() != PROMPT


# ---------------------------------------------------------------------------- the walk

class TestTheWalk:
    def test_it_types_only_show_lines_ending_in_a_question_mark_each_then_cleared(self):
        dev, _tree, stats = _walk()
        typed = _typed(dev)
        assert typed and len(typed) % 2 == 0
        for line, clear in zip(typed[::2], typed[1::2]):
            assert line.startswith("show ") and line.endswith(" ?"), line
            assert "\r" not in line and "\n" not in line, "never Enter"
            assert clear == "\x15", f"{line} not followed by Ctrl-U"
        assert dev.ran == [], "nothing ever ran: no Enter"
        assert stats["helps"] == len(typed) // 2 and stats["stopped"] == ""

    def test_the_tree_holds_keywords_interfaces_and_typed_slots(self):
        _dev, tree, _stats = _walk()
        assert tree["walked"] and not tree["cr"]
        iface = tree["keywords"]["interfaces"]["node"]
        assert iface["cr"] and iface["pipe"] and set(iface["keywords"]) == {"counters",
                                                                           "description"}
        # Each type is kept; only the types the golden holds an interface of are asked their
        # number; what follows a whole interface is asked with the golden's first of the type.
        assert iface["types"]["GigabitEthernet"]["number"] == "<1-3>"
        assert iface["types"]["Loopback"]["number"] == "<0-2147483647>"
        assert "number" not in iface["types"]["Tunnel"]
        after = iface["after_interface"]
        assert set(after["keywords"]) == {"accounting", "counters", "description"}
        assert after["keywords"]["description"]["node"]["cr"]

    def test_an_address_slot_is_walked_with_its_documentation_sample_ipv6_beside_ipv4(self):
        dev, tree, _stats = _walk()
        route = tree["keywords"]["ip"]["node"]["keywords"]["route"]["node"]
        (v4,) = [s for s in route["slots"] if s["kind"] == "ipv4"]
        assert v4["text"] == "Hostname or A.B.C.D"
        assert [s["kind"] for s in v4["node"]["slots"]] == ["ipv4"], "the mask after it"
        assert "longer-prefixes" in v4["node"]["keywords"]
        route6 = tree["keywords"]["ipv6"]["node"]["keywords"]["route"]["node"]
        assert [s["kind"] for s in route6["slots"]] == ["ipv6", "prefix6"]
        typed = _typed(dev)
        assert "show ip route 192.0.2.1 ?" in typed
        assert "show ipv6 route 2001:db8::1 ?" in typed
        assert "show ipv6 route 2001:db8::/32 ?" in typed

    def test_a_range_is_walked_with_its_lowest_number_and_a_word_with_x(self):
        dev, tree, _stats = _walk()
        vid = tree["keywords"]["vlan"]["node"]["keywords"]["id"]["node"]
        (slot,) = vid["slots"]
        assert (slot["kind"], slot["low"], slot["high"]) == ("range", 1, 4094)
        assert slot["node"]["cr"]
        assert "show vlan id 1 ?" in _typed(dev)
        assert "show ip route vrf x ?" in _typed(dev)

    def test_what_the_ai_never_reads_is_never_asked_and_says_why(self):
        dev, tree, stats = _walk()
        top = tree["keywords"]
        assert "left out" in top["tech-support"]["node"]["why"]
        assert "memory pools" in top["memory"]["node"]["why"]
        assert "show_config's" in top["running-config"]["node"]["why"]
        assert "file system" in top["flash:"]["node"]["why"]
        typed = _typed(dev)
        for word in ("tech-support", "memory", "running-config", "flash:"):
            assert f"show {word} ?" not in typed
        assert sum(stats["not_asked"].values()) >= 4

    def test_configuration_the_check_never_takes_from_a_grammar_is_never_asked(self):
        """The second review of 2026-11-29 (HIGH-1): a keyword whose help names configuration
        or a secret's position, where no family takes it, or one of the words a grammar form
        never holds at any depth, is not walked, so a capture never carries it. A family's own
        word stays (`interfaces`, "Interface status and configuration"), and `history` directly
        after an interface (its rate history). IPv6 beside IPv4."""
        neighbor = _help(("policy", "Display neighbor polices per address-family"),
                         ("routes", "Display routes learned from neighbor"), CR)
        helps = dict(HELPS, **{
            "show ip ?": _help(("bgp", "BGP information"), ("route", "IP routing table")),
            "show ip bgp ?": _help(("template", "Display peer-policy/peer-session templates"),
                                   ("neighbors", "Detailed information on TCP and BGP neighbor "
                                                 "connections"),
                                   ("summary", "Summary of BGP neighbor status"), CR),
            "show ip bgp neighbors ?": _help(("A.B.C.D", "Neighbor to display information about"),
                                             ("X:X:X:X::X", "Neighbor to display information "
                                                            "about")),
            "show ip bgp neighbors 192.0.2.1 ?": neighbor,
            "show ip bgp neighbors 2001:db8::1 ?": neighbor,
            "show vlan ?": _help(("access-map", "Vlan access-map"),
                                 ("filter", "VLAN filter information"),
                                 ("brief", "VTP all VLAN status in brief"), CR),
            "show interfaces ?": _help(("GigabitEthernet", "GigabitEthernet IEEE 802.3z"),
                                       ("history", "Show interface history"),
                                       ("description", "Show interface description"), CR),
            "show interfaces GigabitEthernet ?": _help(("<1-3>", "GigabitEthernet interface "
                                                                 "number")),
            "show interfaces GigabitEthernet1 ?": _help(
                ("history", "Show interface history"), ("users", "Show interface users"),
                ("controller", "Show interface status, configuration and controller status"),
                ("description", "Show interface description"), CR)})
        dev, tree, _stats = _walk(FakeIOS(helps=helps), roots=(
            ("interfaces",), ("ip", "bgp"), ("vlan",)))
        typed = _typed(dev)
        for asked in ("show interfaces ?", "show interfaces GigabitEthernet1 history ?",
                      "show ip bgp summary ?", "show ip bgp neighbors 192.0.2.1 routes ?",
                      "show ip bgp neighbors 2001:db8::1 routes ?", "show vlan brief ?"):
            assert asked in typed, asked
        for never in ("show ip bgp template ?", "show ip bgp neighbors 192.0.2.1 policy ?",
                      "show ip bgp neighbors 2001:db8::1 policy ?", "show vlan access-map ?",
                      "show vlan filter ?", "show interfaces history ?",
                      "show interfaces GigabitEthernet1 users ?",
                      "show interfaces GigabitEthernet1 controller ?"):
            assert never not in typed, never
        bgp = tree["keywords"]["ip"]["node"]["keywords"]["bgp"]["node"]["keywords"]
        assert "never read through a grammar" in bgp["template"]["node"]["why"]

    def test_every_top_keyword_is_asked_but_only_the_roots_below_it(self):
        dev, tree, _stats = _walk()
        bgp = tree["keywords"]["bgp"]["node"]
        assert bgp["walked"] and set(bgp["keywords"]) == {"ipv4", "ipv6"}
        assert bgp["keywords"]["ipv4"]["node"] == {"walked": False,
                                                   "why": "outside the walk's roots"}
        dhcp = tree["keywords"]["ip"]["node"]["keywords"]["dhcp"]["node"]
        assert dhcp["why"] == "outside the walk's roots"
        assert "show bgp ipv4 ?" not in _typed(dev)

    def test_all_walks_every_place(self):
        dev, tree, _stats = _walk(roots="all")
        assert tree["keywords"]["bgp"]["node"]["keywords"]["ipv4"]["node"]["walked"]
        assert "show ip dhcp ?" in _typed(dev)

    def test_the_depth_bound_is_said_where_it_stops(self):
        dev, tree, _stats = _walk(depth=1)
        iface = tree["keywords"]["interfaces"]["node"]
        assert iface["walked"]
        assert iface["keywords"]["counters"]["node"]["why"] == "past the depth bound"
        assert all(len(t.split()) <= 3 for t in _typed(dev)[::2])

    def test_the_node_bound_stops_the_walk_and_marks_what_was_left(self):
        dev, tree, stats = _walk(nodes=3)
        assert stats["helps"] == 3 and stats["stopped"] == "stopped at the node bound"
        assert len(_typed(dev)) == 6
        left = [e["node"] for e in tree["keywords"].values()
                if e["node"].get("why") == "stopped at the node bound"]
        assert left, "the places still queued say why they were not asked"

    def test_the_wall_clock_bound_stops_the_walk(self):
        _dev, _tree, stats = _walk(wall_s=1.0, clock=Clock(step=0.2))
        assert stats["stopped"] == "stopped at the wall-clock bound"
        assert 0 < stats["helps"] < 10

    def test_a_stop_asked_between_helps_types_nothing_more(self):
        calls = []

        def stop():
            calls.append(1)
            return "the nightly backup window" if len(calls) > 2 else ""

        dev, _tree, stats = _walk(stop_if=stop)
        assert stats["stopped"] == "stopped at the nightly backup window"
        assert len(_typed(dev)) == 4

    def test_a_line_not_confirmed_empty_stops_the_walk_with_nothing_more_typed(self):
        dev = FakeIOS(erase="none")
        _dev, tree, stats = _walk(dev)
        assert _typed(dev) == ["show ?", "\x15"], "nothing typed after the unconfirmed clear"
        assert "not confirmed empty" in stats["stopped"]
        assert tree["walked"] is False and "not confirmed empty" in tree["why"]
        assert dev.ran == []

    def test_a_device_that_redraws_the_line_to_erase_it_is_confirmed_too(self):
        dev = FakeIOS(erase="redraw")
        _dev, tree, stats = _walk(dev)
        assert stats["stopped"] == "" and tree["keywords"]["interfaces"]["node"]["walked"]

    def test_a_help_never_redrawn_stops_the_walk(self):
        class Mute(FakeIOS):
            def read_channel(self):
                self.out = ""
                return ""

        dev = Mute()
        _dev, _tree, stats = _walk(dev, wait_s=0.5, clock=Clock(step=0.1))
        assert "was not redrawn" in stats["stopped"] and _typed(dev) == ["show ?"]

    def test_a_stop_keeps_what_the_device_sent_masked(self):
        """C4390: the walk's record keeps the last of what the device sent at its stop, masked,
        so the reply shape it missed can be told: here a pager prompt, and a planted secret
        in the help never kept."""
        class Paged(FakeIOS):
            def read_channel(self):
                self.out = ""
                return ("  snmp-server community Pl4nted-Value-7 RO\n"
                        "  summary   Summary of the table\n --More-- ")

        dev = Paged()
        _dev, _tree, stats = _walk(dev, wait_s=0.5, clock=Clock(step=0.1),
                                   values={"Pl4nted-Value-7": "community"})
        assert "--More--" in stats["stopped_read"], stats
        assert "Pl4nted-Value-7" not in stats["stopped_read"], stats["stopped_read"]
        assert len(stats["stopped_read"]) <= 400


class Stalls(FakeIOS):
    """A device whose help for the lines in *stall* does not come back: ``?`` is taken and
    nothing more is sent until the next Ctrl-U. Then, by *mode*: ``erase`` the line erased
    alone; ``late`` the help and the redrawn line first, in pieces with the prompt alone on the
    screen between them, then the erase (the device takes its input in order); ``mute``
    nothing at all."""

    def __init__(self, stall, mode="erase", **kw):
        super().__init__(**kw)
        self.stall, self.mode, self.held, self.chunks = set(stall), mode, None, []

    def write_channel(self, text):
        if text in self.stall:
            self.log.append(("type", text))
            self.line, self.held = text[:-1], text
            self.out += text[:-1]
            return
        if text == "\x15" and self.held:
            key, self.held = self.held, None
            self.log.append(("type", text))
            if self.mode == "mute":
                return
            if self.mode == "late":
                self.chunks += ["?\r\n" + self.helps.get(key, LEAF) + "\r\n\r\n" + PROMPT,
                                self.line]
            self.chunks.append("\x08 \x08" * len(self.line))
            self.line = ""
            return
        super().write_channel(text)

    def read_channel(self):
        if self.chunks:
            return self.chunks.pop(0)
        return super().read_channel()


class SlowClear(FakeIOS):
    """A device whose help for the lines in *slow* answers at once but whose Ctrl-U after one
    is applied only after *held_reads* reads (its erase sent then; never, for a huge number)."""

    def __init__(self, slow, held_reads, **kw):
        super().__init__(**kw)
        self.slow, self.held_reads, self.pending, self.last = set(slow), held_reads, None, ""

    def write_channel(self, text):
        if text == "\x15" and self.last in self.slow:
            self.log.append(("type", text))
            self.pending = [self.held_reads, "\x08 \x08" * len(self.line)]
            self.line, self.last = "", ""
            return
        self.last = text
        super().write_channel(text)

    def read_channel(self):
        got = super().read_channel()
        if self.pending:
            if self.pending[0] > 0:
                self.pending[0] -= 1
                return got
            got, self.pending = got + self.pending[1], None
        return got


class Drops(FakeIOS):
    """A device that closes the session when a line in *drop* is typed: that line is taken,
    then every read or write raises `OSError`, as paramiko's closed channel does."""

    def __init__(self, drop, **kw):
        super().__init__(**kw)
        self.drop, self.closed = set(drop), False

    def write_channel(self, text):
        if self.closed:
            raise OSError("Socket is closed")
        if text in self.drop:
            self.log.append(("type", text))
            self.line, self.closed = text, True
            return
        super().write_channel(text)

    def read_channel(self):
        if self.closed:
            raise OSError("Socket is closed")
        return super().read_channel()


class _Transport:
    def __init__(self):
        self.active = True

    def is_active(self):
        return self.active


class _Channel:
    """paramiko's `Channel` as `_gone` reads it: `closed`, and its `transport`."""

    def __init__(self):
        self.closed, self.transport = False, _Transport()


class QuietlyDrops(FakeIOS):
    """A device that answers a line in *drop*, takes the probe's Ctrl-U after it and closes the
    session, as a reset between writes leaves paramiko's (a router, 2026-12-07 23:08 UTC,
    C4491: its help answered, the Ctrl-U written, then nothing): every read returns nothing,
    as paramiko's does, and a write raises. *how*: the channel reads closed, or only its
    transport inactive."""

    def __init__(self, drop, how="channel", **kw):
        super().__init__(**kw)
        self.drop, self.how, self.remote_conn = set(drop), how, _Channel()
        self.reads_after = 0          # reads made of the closed session

    def _down(self):
        return self.remote_conn.closed or not self.remote_conn.transport.active

    def write_channel(self, text):
        if self._down():
            raise OSError("Socket is closed")
        if text == "\x15" and self.line + "?" in self.drop:
            self.log.append(("type", text))
            if self.how == "channel":
                self.remote_conn.closed = True
            else:
                self.remote_conn.transport.active = False
            return
        super().write_channel(text)

    def read_channel(self):
        if self._down():
            self.reads_after += 1
            return ""
        return super().read_channel()


class StallsThenDrops(Stalls):
    """A help in *stall* that does not come back, then the session closed as the probe's Ctrl-U
    after it is taken (C4491, inside `recover`): reads return nothing, a write raises."""

    def __init__(self, stall, **kw):
        super().__init__(stall, mode="mute", **kw)
        self.remote_conn = _Channel()

    def write_channel(self, text):
        if self.remote_conn.closed:
            raise OSError("Socket is closed")
        closing = text == "\x15" and self.held
        super().write_channel(text)
        if closing:
            self.remote_conn.closed = True

    def read_channel(self):
        return "" if self.remote_conn.closed else super().read_channel()


class TestASessionClosedBetweenWrites:
    """C4491: a router reset the session 174 s into a walk (2026-12-07 23:08 UTC, `Socket
    exception: Connection reset by peer`) between the probe's writes, so nothing raised:
    paramiko's read returned nothing, and the walk waited 30 s, then 30 s more, and stopped as
    a clear never applied. A read that returns nothing from a session the device has closed is
    now a lost session, at once, read from the session's own state, typing nothing."""

    @pytest.mark.parametrize("how", ["channel", "transport"])
    def test_it_is_a_lost_session_and_the_walk_goes_on(self, how):
        dev, sessions = QuietlyDrops({"show ip ?"}, how=how), []

        def reopen():
            sessions.append(FakeIOS(log=dev.log))
            return sessions[-1]

        _dev, tree, stats = _walk(dev, wait_s=30, reopen=reopen)
        assert stats["stopped"] == "", stats["stopped"]
        assert stats["lost_sessions"] == [{"line": "show ip ?"}] and len(sessions) == 1
        assert stats["skipped"] == [] and stats["slow_clears"] == [], \
            "a closed session is not a stall"
        assert "the device closed the session" in tree["keywords"]["ip"]["node"]["why"]
        assert tree["keywords"]["ipv6"]["node"]["keywords"]["route"]["node"]["walked"]
        assert dev.reads_after == 1, \
            f"learnt at the first empty read, never waited out: {dev.reads_after} reads"

    def test_a_session_closed_while_a_stalled_help_is_cleared_is_lost_too(self):
        dev, sessions = StallsThenDrops({"show ip ?"}), []

        def reopen():
            sessions.append(FakeIOS(log=dev.log))
            return sessions[-1]

        _dev, _tree, stats = _walk(dev, wait_s=30, reopen=reopen)
        assert stats["stopped"] == "", stats["stopped"]
        assert stats["lost_sessions"] == [{"line": "show ip ?"}] and len(sessions) == 1
        assert stats["skipped"] == [], "a closed session is not a stall"

    def test_nothing_is_typed_to_learn_it(self):
        dev = QuietlyDrops({"show ip ?"})
        _dev, _tree, stats = _walk(dev, wait_s=30)
        assert stats["stopped"].startswith(
            "stopped: the device closed the session at `show ip ?` (EOFError: "), stats["stopped"]
        assert _typed(dev)[-2:] == ["show ip ?", "\x15"], \
            f"nothing after the Ctrl-U it closed on: {_typed(dev)[-3:]}"

    def test_a_quiet_session_still_open_is_a_stall_as_before(self):
        assert not _probe()._gone(FakeIOS())
        channel = _Channel()
        assert not _probe()._gone(type("Conn", (), {"remote_conn": channel})())
        channel.transport.active = False
        assert _probe()._gone(type("Conn", (), {"remote_conn": channel})())


class TestASessionTheDeviceCloses:
    """A router, 2026-12-07: 30 s into `show interfaces etherchannel module ?` it reset the
    session (`Connection reset by peer`); the probe's Ctrl-U met a closed socket, and the run
    ended in a traceback with nothing written. A closed session now skips its place and the
    walk goes on in a new one; with none, it stops there keeping what it walked."""

    def _reopen(self, dev, sessions, fail=None):
        def reopen():
            if fail:
                raise fail
            sessions.append(FakeIOS(log=dev.log))
            return sessions[-1]
        return reopen

    def test_its_place_is_skipped_and_the_walk_goes_on_in_a_new_session(self):
        dev, sessions = Drops({"show ip ?"}), []
        _dev, tree, stats = _walk(dev, wait_s=0.5, reopen=self._reopen(dev, sessions))
        assert stats["stopped"] == "", stats["stopped"]
        assert stats["lost_sessions"] == [{"line": "show ip ?"}] and len(sessions) == 1
        ip = tree["keywords"]["ip"]["node"]
        assert ip["walked"] is False and "the device closed the session" in ip["why"], ip
        assert tree["keywords"]["ipv6"]["node"]["keywords"]["route"]["node"]["walked"]
        assert _typed(sessions[0])[0].startswith("show "), "the new session starts a place"
        assert dev.ran == [] and sessions[0].ran == []
        lines = _probe().summary_lines(
            {"stats": stats, "platform": "cisco_ios", "signed_in_as": "mercury"}, HOST, "a")
        assert any("skipped: show ip ? (the device closed the session" in ln
                   for ln in lines), lines

    def test_with_no_new_session_it_stops_there_keeping_what_it_walked(self):
        dev = Drops({"show ip ?"})
        _dev, tree, stats = _walk(dev, wait_s=0.5)
        assert stats["stopped"].startswith(
            "stopped: the device closed the session at `show ip ?` (OSError: Socket is closed)")
        assert tree["keywords"]["interfaces"]["node"]["walked"], "what was walked is kept"
        assert tree["keywords"]["ip"]["node"]["walked"] is False

    def test_a_new_session_that_does_not_open_stops_the_walk_naming_why(self):
        dev = Drops({"show ip ?"})
        _dev, _tree, stats = _walk(dev, wait_s=0.5, reopen=self._reopen(
            dev, [], fail=ConnectionRefusedError("refused")))
        assert stats["stopped"].endswith(
            "a new session did not open: ConnectionRefusedError: refused"), stats["stopped"]

    def test_lost_sessions_count_toward_the_stalls_bound(self, monkeypatch):
        monkeypatch.setattr(_probe(), "MOST_STALLS", 1)
        dev, sessions = Drops({"show ip ?"}), []

        def reopen():
            sessions.append(Drops({"show ipv6 ?"}, log=dev.log))
            return sessions[-1]

        _dev, _tree, stats = _walk(dev, wait_s=0.5, reopen=reopen)
        assert len(stats["lost_sessions"]) == 1 and "the stalls' bound" in stats["stopped"]
        assert len(sessions) == 1, "no session opened past the bound"


class TestAHelpThatDoesNotComeBack:
    """C4434: a walk of IOS-XE 17.6 ended at `show bfd neighbors interface nve ?` (no answer
    within 30 s), so every place still queued, `show bgp ipv6 unicast neighbors …` among them,
    went unwalked and the AI's reads past `neighbors` were refused. A help that does not come
    back now skips its place once the line is confirmed empty; the rest is walked."""

    def test_its_place_is_skipped_and_the_rest_is_walked(self):
        dev = Stalls({"show ip ?"})
        _dev, tree, stats = _walk(dev, wait_s=0.5)
        assert stats["stopped"] == "", stats["stopped"]
        ip = tree["keywords"]["ip"]["node"]
        assert ip["walked"] is False and ip["why"].startswith("skipped:"), ip
        assert [s["line"] for s in stats["skipped"]] == ["show ip ?"]
        # The places queued after it are walked: IPv6 beside IPv4's skipped place.
        assert tree["keywords"]["ipv6"]["node"]["keywords"]["route"]["node"]["walked"]
        assert tree["keywords"]["vlan"]["node"]["keywords"]["id"]["node"]["walked"]
        typed = _typed(dev)
        at = typed.index("show ip ?")
        assert typed[at + 1] == "\x15" and typed[at + 2].startswith("show ")
        assert dev.ran == [], "never Enter"
        lines = _probe().summary_lines(
            {"stats": stats, "platform": "cisco_ios", "signed_in_as": "mercury"}, HOST, "a")
        assert any("skipped: show ip ?" in ln for ln in lines), lines

    def test_a_late_help_in_pieces_is_waited_out_before_the_line_is_taken_as_clear(self):
        dev = Stalls({"show ip ?"}, mode="late")
        dev.write_channel("show ip ?")
        got = _probe().recover(dev, "show ip ?", PROMPT, dev.read_channel(), (PROMPT,),
                               wait_s=30.0, clock=Clock(), sleep=lambda s: None)
        assert got.endswith("\x08 \x08" * len("show ip ")), (
            "taken as clear while the prompt stood alone between the late help's pieces")
        _dev, tree, stats = _walk(Stalls({"show ip ?"}, mode="late"), wait_s=0.5)
        assert stats["stopped"] == ""
        assert set(tree["keywords"]["ipv6"]["node"]["keywords"]) == {"route"}

    def test_a_line_not_confirmed_empty_after_it_stops_the_walk_with_nothing_more_typed(self):
        dev = Stalls({"show ip ?"}, mode="mute")
        _dev, tree, stats = _walk(dev, wait_s=0.5)
        assert _typed(dev)[-2:] == ["show ip ?", "\x15"], "nothing typed after the Ctrl-U"
        assert "did not come back" in stats["stopped"], stats["stopped"]
        assert tree["keywords"]["ip"]["node"]["walked"] is False
        assert "show ip" in stats["stopped_read"]
        assert dev.ran == []

    def test_past_the_skips_bound_the_walk_stops(self, monkeypatch):
        monkeypatch.setattr(_probe(), "MOST_STALLS", 2)
        stall = {"show bgp ?", "show interfaces ?", "show ip ?", "show ipv6 ?"}
        dev = Stalls(stall)
        _dev, _tree, stats = _walk(dev, wait_s=0.5)
        assert len(stats["skipped"]) == 2 and "the stalls' bound" in stats["stopped"], stats
        typed = _typed(dev)
        # The third stall stops it: nothing typed after it, not even a Ctrl-U.
        assert [t for t in typed if t in stall] == ["show bgp ?", "show interfaces ?",
                                                    "show ip ?"], typed
        assert typed[-1] == "show ip ?", typed
        assert dev.ran == []

    def test_a_clear_not_applied_in_time_is_waited_out_typing_nothing_and_its_place_walked(
            self):
        """A router, 2026-12-07: `show ip bgp ipv6 ?` answered, its Ctrl-U not applied within
        30 s, and the walk stopped there (its kept read: the prompt and the line, nothing
        after). The Ctrl-U is already with the device: the walk waits once more, typing
        nothing, and the place's help, read already, is walked."""
        dev = SlowClear({"show ip ?"}, held_reads=70)
        _dev, tree, stats = _walk(dev, wait_s=0.5)
        assert stats["stopped"] == "", stats["stopped"]
        assert [s["line"] for s in stats["slow_clears"]] == ["show ip ?"]
        assert set(tree["keywords"]["ip"]["node"]["keywords"]) == {"route", "dhcp"}
        typed = _typed(dev)
        at = typed.index("show ip ?")
        assert typed[at + 1] == "\x15" and typed[at + 2] != "\x15", "no second Ctrl-U"
        assert dev.ran == []
        lines = _probe().summary_lines(
            {"stats": stats, "platform": "cisco_ios", "signed_in_as": "mercury"}, HOST, "a")
        assert any("waited out: show ip ?" in ln for ln in lines), lines

    def test_slow_clears_count_toward_the_stalls_bound(self, monkeypatch):
        monkeypatch.setattr(_probe(), "MOST_STALLS", 1)
        dev = SlowClear({"show bgp ?", "show interfaces ?"}, held_reads=70)
        _dev, _tree, stats = _walk(dev, wait_s=0.5)
        assert len(stats["slow_clears"]) == 1 and "the stalls' bound" in stats["stopped"], stats

    def test_a_clear_never_applied_stops_the_walk_typing_nothing_more(self):
        dev = SlowClear({"show ip ?"}, held_reads=10 ** 9)
        _dev, _tree, stats = _walk(dev, wait_s=0.5)
        assert "its Ctrl-U was not applied" in stats["stopped"], stats["stopped"]
        assert _typed(dev)[-2:] == ["show ip ?", "\x15"]
        assert dev.ran == []

    def test_what_is_kept_at_a_stall_names_no_device(self):
        """A grammar is kept by platform and names no device: the prompt in what the device
        sent at a stall is kept as `<device>`."""
        dev = SlowClear({"show ip ?"}, held_reads=10 ** 9)
        _dev, _tree, stats = _walk(dev, wait_s=0.5)
        assert HOST not in stats["stopped_read"], stats["stopped_read"]
        assert stats["stopped_read"].startswith("<device>#show ip"), stats["stopped_read"]

    def test_a_devices_refusal_is_kept_as_its_error(self):
        refusal = _fix("operational", "r3__show_foobar.txt")   # a capture
        helps = dict(HELPS, **{"show vlan ?": refusal})
        _dev, tree, _stats = _walk(FakeIOS(helps=helps))
        node = tree["keywords"]["vlan"]["node"]
        assert node["walked"] and node["error"].startswith("% Invalid input detected")

    def test_every_help_line_is_masked_before_it_is_read(self):
        planted = "Pl4nted-Value-7x"
        helps = dict(HELPS, **{"show vlan ?": _help(("brief", f"VLANs of {planted}"), CR)})
        _dev, tree, _stats = _walk(FakeIOS(helps=helps), values={planted: "a planted value"})
        assert planted not in json.dumps(tree)
        assert tree["keywords"]["vlan"]["node"]["keywords"]["brief"]["help"]


# ---------------------------------------------------------------------------- plan and run

def _scope(dialect="cisco_iosxe", interfaces=GOLDEN_IFACES):
    return {"network": NET, "devices": {HOST: {"dialect": dialect, "interfaces": interfaces,
                                               "image": "17.6"}}}


DEV = {"hostname": HOST, "ip": "192.0.2.21", "device_type": "cisco_xe", "username": "netops"}


class TestThePlan:
    def test_a_device_the_run_refuses_is_refused_before_anything(self):
        got = _probe().plan(NET, HOST, DEV, _scope(), refuse=("other", HOST))
        assert got["refused"].startswith(f"REFUSED: {HOST} is a device this run refuses")

    def test_a_device_whose_platform_is_not_known_is_refused(self):
        got = _probe().plan(NET, HOST, DEV, _scope(dialect=""))
        assert "platform is not known" in got["refused"]

    @pytest.mark.parametrize("name,value", [("depth", 9), ("nodes", 0), ("wall_s", 7201.0)])
    def test_a_bound_past_its_ceiling_is_refused(self, name, value):
        got = _probe().plan(NET, HOST, DEV, _scope(), **{name: value})
        assert got["refused"].startswith(f"REFUSED: --{name.replace('_', '-')}")

    def test_the_hash_binds_the_roots_the_bounds_and_the_samples(self):
        P = _probe()
        base = P.plan(NET, HOST, DEV, _scope())["hash"]
        assert P.plan(NET, HOST, DEV, _scope())["hash"] == base
        assert P.plan(NET, HOST, DEV, _scope(), roots="all")["hash"] != base
        assert P.plan(NET, HOST, DEV, _scope(), nodes=10)["hash"] != base
        assert P.plan(NET, HOST, DEV, _scope(interfaces=["Loopback0"]))["hash"] != base

    def test_the_preview_says_what_is_sent_and_the_hash(self):
        P = _probe()
        p = P.plan(NET, HOST, DEV, _scope())
        text = "\n".join(P.preview_lines(p))
        assert "nothing connects" in text and f"hash: {p['hash']}" in text
        assert "ending ` ?`" in text and "Ctrl-U" in text and "never Enter" in text
        assert "the roots: interfaces, port-security, ip interface, ipv6 interface" in text, \
            "the roots, the families a grammar fills (GRAMMAR_FAMILIES), in their order"
        assert "errdisable recovery" not in text and "platform" not in text, \
            "a family read whole is never walked"

    def test_the_preview_says_a_closed_session_is_signed_in_again(self):
        """C4490: the run signs in again when the device closes its session (C4487), so the
        preview names that second sign-in and what is typed in it, and the hash binds it."""
        P = _probe()
        text = "\n".join(P.preview_lines(P.plan(NET, HOST, DEV, _scope())))
        assert ("a session the device closes: its place skipped, and the walk goes on in a "
                "new session signed in as the first, nothing typed in the old one") in text


@pytest.fixture
def held(monkeypatch):
    log = []

    @contextlib.contextmanager
    def hold(list_name, hostname, operation, actor, detail="", ip=""):
        log.append(("hold", f"{list_name}/{hostname} {operation} {actor} {detail}"))
        try:
            yield
        finally:
            log.append(("release", hostname))

    monkeypatch.setattr("modules.nsot.device_ops.hold", hold)
    monkeypatch.setattr("modules.connection.stored_connection_params",
                        lambda dev: {"ip": dev["ip"], "username": dev["username"],
                                     "device_type": dev["device_type"]})
    return log


class TestTheRun:
    def _run(self, log, **kw):
        P = _probe()
        version = _fix("operational", "r3__show_version_include_cisco_spaced_pipe_count.txt")
        dev = FakeIOS(log=log, version=version)
        opened = []

        def opener(params, plain):
            log.append(("open", f"{params['username']} plain={plain}"))
            opened.append(params)
            return dev

        p = P.plan(NET, HOST, DEV, _scope(), **kw)
        doc = P.run(p, DEV, "op@example.com", {}, 32 * 1024, opener=opener,
                    clock=Clock(), sleep=lambda s: None)
        return p, doc, dev

    def test_it_holds_the_device_signs_in_as_mercury_and_closes_typing_nothing(self, held):
        _p, doc, dev = self._run(held)
        kinds = [k for k, _v in held]
        assert kinds[0] == "hold" and kinds[-1] == "release"
        assert kinds.index("open") < kinds.index("enable") < kinds.index("read")
        assert ("open", "netops plain=False") in held
        assert ("read", "show version") in held
        assert kinds.index("disconnect") < kinds.index("release")
        typed = _typed(dev)
        assert "\n" not in typed and "exit\n" not in typed, "the close typed nothing"
        assert dev.ran == []
        assert doc["complete"] and doc["stats"]["stopped"] == ""

    def test_a_closed_session_is_reopened_as_the_first_and_each_closed_typing_nothing(
            self, held):
        P = _probe()
        version = _fix("operational", "r3__show_version_include_cisco_spaced_pipe_count.txt")
        first = Drops({"show ip ?"}, log=held, version=version)
        sessions = [first, FakeIOS(log=held, version=version)]
        opened = []

        def opener(params, plain):
            held.append(("open", f"{params['username']} plain={plain}"))
            opened.append(params)
            return sessions[len(opened) - 1]

        p = P.plan(NET, HOST, DEV, _scope())
        doc = P.run(p, DEV, "op@example.com", {}, 32 * 1024, opener=opener, clock=Clock(),
                    sleep=lambda s: None)
        assert doc["stats"]["lost_sessions"] == [{"line": "show ip ?"}], doc["stats"]
        assert opened == [opened[0], opened[0]], "signed in as the first"
        kinds = [k for k, _v in held]
        assert kinds.count("open") == 2 and kinds.count("enable") == 2
        assert kinds.count("disconnect") == 2 and kinds[-1] == "release"
        for dev in sessions:
            assert "\n" not in _typed(dev) and dev.ran == [], "a close typed nothing"

    def test_the_grammar_is_keyed_by_platform_and_train_and_names_no_device(self, held):
        p, doc, _dev = self._run(held)
        assert (doc["platform"], doc["image"], doc["train"]) == ("cisco_iosxe", "17.6.1a",
                                                                 "17.6")
        assert doc["format"] == _grammar().FORMAT and doc["hash"] == p["hash"]
        assert doc["signed_in_as"] == "mercury"
        text = json.dumps(doc)
        for private in (HOST, DEV["ip"], "op@example.com", "netops"):
            assert private not in text, private
        assert doc["tree"]["keywords"]["interfaces"]["node"]["walked"]

    def test_it_is_written_under_out_never_the_data_folder_or_the_products_grammars(
            self, held, tmp_path, monkeypatch):
        P, G = _probe(), _grammar()
        _p, doc, _dev = self._run(held)
        path = P.write_grammar(doc, str(tmp_path / "out"))
        assert os.path.basename(path) == "cisco_iosxe__17.6.json"
        with open(path, encoding="utf-8") as fh:
            assert json.load(fh)["train"] == "17.6"
        monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path / "data"))
        with pytest.raises(ValueError, match="data folder"):
            P.write_grammar(doc, str(tmp_path / "data" / "grammars"))
        with pytest.raises(ValueError, match="product's own grammars"):
            P.write_grammar(doc, G.DIR)

    def test_the_file_keeps_the_devices_own_order_of_keywords(self, held, tmp_path):
        """A refusal names what the device offers in its own order (`router_reads._offered`),
        so the file is never sorted: `show ?`'s keywords as the stand-in listed them."""
        P = _probe()
        _p, doc, _dev = self._run(held)
        with open(P.write_grammar(doc, str(tmp_path)), encoding="utf-8") as fh:
            kept = json.load(fh)
        listed = [tok for tok, _w in (ln.strip().split(None, 1) for ln in
                                      HELPS["show ?"].split("\r\n"))]
        assert list(kept["tree"]["keywords"]) == listed
        after = kept["tree"]["keywords"]["interfaces"]["node"]["after_interface"]
        assert list(after["keywords"]) == ["accounting", "counters", "description"]
        assert listed != sorted(listed), "the stand-in's order is not the sorted one"

    def test_a_sign_in_that_fails_is_said_and_nothing_is_walked(self, held):
        P = _probe()

        def opener(params, plain):
            raise OSError("connection refused\nmore")

        p = P.plan(NET, HOST, DEV, _scope())
        doc = P.run(p, DEV, "op@example.com", {}, 1024, opener=opener)
        assert doc["error"] == "could not sign in: OSError: connection refused"
        assert "tree" not in doc and [k for k, _v in held] == ["hold", "release"]


# ---------------------------------------------------------------------------- the command line

def _script():
    spec = importlib.util.spec_from_file_location(
        "cligrammarprobe", SCRIPT, loader=SourceFileLoader("cligrammarprobe", SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _args(**kw):
    base = {"network": NET, "device": HOST, "confirm": "", "actor": "", "out": "",
            "refuse": []}
    return types.SimpleNamespace(**dict(base, **kw))


class TestTheCommandLine:
    INSIDE = calendar.timegm((2026, 11, 13, 9, 45, 0, 0, 0, 0))     # 02:45 MST
    OUTSIDE = calendar.timegm((2026, 11, 13, 10, 31, 0, 0, 0, 0))   # 03:31 MST

    def test_a_run_inside_the_backup_window_is_refused_and_the_walk_stops_when_it_opens(
            self, tmp_path, monkeypatch):
        monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
        s = _script()
        run = _args(confirm="abc", actor="op@example.com", out=str(tmp_path))
        why = s.refusal(run, now=self.INSIDE)
        assert "02:30 to 03:30 America/Denver (09:30 to 10:30 UTC on 2026-11-13)" in why
        assert s.refusal(run, now=self.OUTSIDE) == ""
        assert s.refusal(_args(), now=self.INSIDE) == "", "a preview connects nothing"
        assert "backup window" in s.window_open(self.INSIDE)
        assert s.window_open(self.OUTSIDE) == ""

    def test_the_refuse_list_and_a_confirm_without_out_are_refused(self, tmp_path,
                                                                   monkeypatch):
        monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
        P = _probe()
        assert P.refusal(_args(refuse=[HOST])).startswith(f"REFUSED: {HOST} is a device")
        assert "needs --out" in P.refusal(_args(confirm="abc", actor="op@example.com"))
        assert "needs --actor" in P.refusal(_args(confirm="abc", out=str(tmp_path)))

    def test_the_preview_connects_nothing_and_a_moved_hash_is_refused(
            self, tmp_path, monkeypatch, capsys, held):
        monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
        monkeypatch.setattr("modules.read_account_probe._inventory", lambda net: {HOST: DEV})
        monkeypatch.setattr("modules.ai.router_reads.scope_for",
                            lambda net, hosts, reads_as=None: _scope())
        monkeypatch.setattr("modules.nsot.reads.ai_reads_as", lambda: "mercury")
        P = _probe()
        assert P.main(["--network", NET, "--device", HOST], refuse=lambda a: "") == 0
        out = capsys.readouterr().out
        assert "PREVIEW: nothing connects" in out and held == []
        argv = ["--network", NET, "--device", HOST, "--confirm", "0" * 16, "--actor",
                "op@example.com", "--out", str(tmp_path / "out")]
        assert P.main(argv, refuse=lambda a: "") == 1
        assert "differ" in capsys.readouterr().out and held == []


def _reach(network=NET, **states):
    """The reachability reader's held answer (`reader_job.read_cached`'s shape): each named
    device of *network* answering or not, and one device of another network not answering."""
    devices = {f"192.0.2.{i}": {"hostname": h, "list": network, "answering": ok}
               for i, (h, ok) in enumerate(states.items(), 1)}
    devices["2001:db8::99"] = {"hostname": "other9", "list": "elsewhere", "answering": False}
    return {"doc": {"last_good": {"value": {"devices": devices}}}}


class TestTheNetworkWatch:
    """C4504: a 2,000-help walk of a router tripped the network's fragile management switch
    (2026-12-13: four routers lost OSPF to it in one second, every device missed Mercury's
    probes). The walk now stops once a device that answered Mercury when it began stops
    answering, by the reachability reader's own threshold."""

    def test_it_stops_once_a_device_answering_at_the_start_stops_answering(self):
        P = _probe()
        held = {"now": _reach(edge1=True, edge2=True, core1=False)}
        clock = Clock()
        stop, watched = P.network_watch(NET, read=lambda name: held["now"], clock=clock)
        # The device already not answering is not watched; another network's never is.
        assert watched == ["edge1", "edge2"]
        clock.t += P.WATCH_EVERY_S
        assert stop() == ""
        held["now"] = _reach(edge1=True, edge2=False, core1=False)
        assert stop() == "", "read again only once WATCH_EVERY_S has passed"
        clock.t += P.WATCH_EVERY_S
        said = stop()
        assert said == ("the network's answer: edge2 stopped answering Mercury after the walk "
                        "began (the reachability reader)"), said
        # Said once, kept: the walk's stop does not come back.
        held["now"] = _reach(edge1=True, edge2=True, core1=False)
        clock.t += P.WATCH_EVERY_S
        assert stop() == said

    def test_a_device_down_at_the_start_or_on_another_network_never_stops_it(self):
        P = _probe()
        clock = Clock()
        stop, _watched = P.network_watch(
            NET, read=lambda name: _reach(edge1=True, core1=False), clock=clock)
        for _ in range(3):
            clock.t += P.WATCH_EVERY_S
            assert stop() == ""

    def test_with_no_answer_held_the_walk_is_unwatched_and_says_so(self, capsys):
        P = _probe()
        stop, watched = P.network_watch(NET, read=lambda name: {}, clock=Clock())
        assert watched == [] and stop() == ""
        assert P.answering(NET, read=lambda name: {"doc": {}}) == {}

    def test_the_walk_stops_there_typing_nothing_more(self):
        P = _probe()
        held = {"now": _reach(edge1=True)}
        clock = Clock(step=P.WATCH_EVERY_S)
        stop, _w = P.network_watch(NET, read=lambda name: held["now"], clock=clock)
        calls = []

        def stop_after_two():
            calls.append(1)
            if len(calls) == 3:
                held["now"] = _reach(edge1=False)
            return stop()

        dev, _tree, stats = _walk(stop_if=stop_after_two)
        assert stats["stopped"] == ("stopped at the network's answer: edge1 stopped answering "
                                    "Mercury after the walk began (the reachability reader)")
        assert len(_typed(dev)) == 4

    WATCHED = ("  watched: 2 device(s) of net answering Mercury now; the walk stops if one "
               "stops answering")
    UNWATCHED = ("  UNWATCHED: the reachability reader holds no answer for net, so the walk "
                 "cannot stop when the network stops answering")
    GONE = ("stopped at the network's answer: edge1 stopped answering Mercury after the walk "
            "began (the reachability reader)")

    @pytest.mark.parametrize("reach,caller,said,stopped,code", [
        (_reach(edge1=True, edge2=True), "", WATCHED, GONE, 3),
        # The caller's stop (the backup window) is asked before the watch.
        (_reach(edge1=True, edge2=True), "the caller's stop", WATCHED,
         "stopped at the caller's stop", 3),
        ({}, "", UNWATCHED, "the walk finished", 0)])
    def test_the_command_line_says_what_it_watches_and_the_walk_stops_on_it(
            self, tmp_path, monkeypatch, capsys, held, reach, caller, said, stopped, code):
        monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path / "data"))
        monkeypatch.setattr("modules.read_account_probe._inventory", lambda net: {HOST: DEV})
        monkeypatch.setattr("modules.ai.router_reads.scope_for",
                            lambda net, hosts, reads_as=None: _scope())
        monkeypatch.setattr("modules.ai.router_reads._committed", lambda net, hosts: ({}, {}))
        monkeypatch.setattr("modules.nsot.reads.ai_reads_as", lambda: "mercury")
        reached = {"now": reach}
        monkeypatch.setattr("modules.reader_job.read_cached", lambda name: reached["now"])
        P = _probe()
        assert P.main(["--network", NET, "--device", HOST], refuse=lambda a: "") == 0
        digest = re.search(r"hash: ([0-9a-f]{16})", capsys.readouterr().out).group(1)
        version = _fix("operational", "r3__show_version_include_cisco_spaced_pipe_count.txt")
        dev = FakeIOS(log=held, version=version)

        def opener(params, plain):
            # The network stops answering once the walk has signed in.
            reached["now"] = _reach(edge1=False, edge2=True) if reach else {}
            return dev

        argv = ["--network", NET, "--device", HOST, "--confirm", digest, "--actor",
                "op@example.com", "--out", str(tmp_path / "out")]
        assert P.main(argv, refuse=lambda a: "", stop_if=lambda: caller, opener=opener,
                      clock=Clock(step=P.WATCH_EVERY_S), sleep=lambda s: None) == code
        out = capsys.readouterr().out
        assert said in out.splitlines()
        assert stopped in out
        if code == 3:
            assert _typed(dev) == [], "the walk typed nothing once stopped"
