"""Which verify a program gets: QUICK for a management-only change, FULL for
anything that can affect forwarding (the operator, 2026-10-01).

The vty standardisation sent five lines under `line vty 0 4` to r1 to r4,
and r3 and r4 each took three to four minutes: verify waits out BGP's hold
time after every push (C178, up to 180 s), because a session a change broke
reads Established until then. A change to the terminal lines cannot break a
BGP session, so that wait proved nothing about it.

**The rule.** A program is classified by the top-level section of every line
it sends. When EVERY section is one of the management families below, verify
is QUICK: the device answers on a new session (the post-change read is
always a fresh login, C272), the tool can still log in (that same login), and
each new line is read back from the device's configuration (a FULL verify reads
them back too since C732, 2026-10-13). BGP's hold-time watch is skipped. Every other check still runs once (neighbour, route and
interface counts, and a drop is still waited out), because a management
change that drops a neighbour is exactly what verify exists to catch.
Anything else, or anything not recognised, is FULL: interfaces, ACLs, route
maps, prefix lists, VRFs, routing processes, static routes, IP SLA (which a
`track` can tie to routing), and every section nobody has named here. A
family joins MANAGEMENT by a decision written here, never by resemblance.

One function for the preview and the pipeline, so the preview says the
verify that will run.
"""

import re

#: The management families: (what it is, its top-level line). A line under a
#: section (` length 0` under `line vty 0 4`) is the section's.
MANAGEMENT = (
    ("terminal lines", re.compile(r"^line (vty|con|aux) ")),
    ("logging", re.compile(r"^(no )?logging ")),
    ("SNMP", re.compile(r"^(no )?snmp-server ")),
    ("NTP", re.compile(r"^(no )?ntp ")),
    ("banners", re.compile(r"^(no )?banner ")),
    ("users", re.compile(r"^(no )?username ")),
    # Where TFTP and the SSH client leave from (the management profile, P1): what the device
    # sends from, never what it routes or how Mercury reaches it.
    ("management sources", re.compile(r"^(no )?ip (tftp|ssh) source-interface ")),
    # C3514 (decided 2026-12-24 under the standing approval): which commands a privilege level
    # may run (the read-only account's `privilege exec level 3 show ...`): who may type what at
    # the device's own prompt, never what it routes or forwards.
    ("command privileges", re.compile(r"^(no )?privilege exec ")),
)

QUICK, FULL = "quick", "full"
_TERMINATORS = {"exit", "end", "!"}


def _sections(commands: list) -> list:
    """The distinct top-level section of every line the program sends, in order."""
    from modules.nsot.deploy import program_structure

    out = []
    for e in program_structure(list(commands or [])):
        line = (e.get("line") or "").strip()
        if not line or line in _TERMINATORS:
            continue
        chain = list(e.get("chain") or [])
        top = (chain[0] if chain else line).strip()
        if top not in out:
            out.append(top)
    return out


def family(section: str) -> str:
    """The management family *section* belongs to, or ``""``."""
    return next((name for name, rx in MANAGEMENT if rx.match(section)), "")


def classify(commands: list) -> dict:
    """``{"scope": quick|full, "why", "sections", "forwarding"}`` for one
    device's program. An empty program is FULL with nothing to classify: it
    sends nothing, and no verify runs on a device that received nothing."""
    sections = _sections(commands)
    if not sections:
        return {"scope": FULL, "why": "nothing is sent, so there is nothing to classify",
                "sections": [], "forwarding": []}
    other = [s for s in sections if not family(s)]
    if other:
        named = ", ".join(f"`{s}`" for s in other[:3]) + (
            f" and {len(other) - 3} more" if len(other) > 3 else "")
        bgp = bgp_reach(commands)
        held = ("BGP is read again after its hold time" if bgp["reaches"] else
                f"BGP's hold time is not waited out ({bgp['why']})")
        return {"scope": FULL, "sections": sections, "forwarding": other, "bgp": bgp,
                "why": (f"it changes {named}, which can affect forwarding or is not a "
                        f"management section: neighbours, routes and interfaces are "
                        f"watched, {held}, and each new line is read back")}
    families = list(dict.fromkeys(family(s) for s in sections))
    return {"scope": QUICK, "sections": sections, "forwarding": [],
            "why": (f"every line is management ({', '.join(families)}): the device is read "
                    "on a new login and each new line is read back; BGP's hold time is not "
                    "waited out, because no line here can affect a session")}


# ── What a program can reach: the cosmetic lines (R3, the operator, 2026-11-14) ─────────────
#
# R3: "Cosmetic changes (description, banner, snmp location/contact, alias) are a read-back
# only. Anything unclassified gets the current full wait (safe by default)." A cosmetic line
# changes what the device says about itself and nothing it forwards, routes or keeps a session
# on, so no line here can break a BGP session (the hold watch, C178, exists for a session a
# change broke without resetting TCP) or clear or cause a symptom a heal reads again
# (`modules/heal/act.py`). A line joins COSMETIC by a decision written here, never by
# resemblance; a line under any other section, or of any other shape, is not cosmetic.

#: (what it is, the section it sits under (None: a top-level line), the line's shape).
COSMETIC = (
    ("descriptions", re.compile(r"^interface \S"), re.compile(r"^\s*(no )?description(\s|$)")),
    ("banners", None, re.compile(r"^(no )?banner ")),
    ("SNMP location", None, re.compile(r"^(no )?snmp-server location(\s|$)")),
    ("SNMP contact", None, re.compile(r"^(no )?snmp-server contact(\s|$)")),
    ("aliases", None, re.compile(r"^(no )?alias ")),
    # Not in R3's quoted list; kept because it sizes and levels the device's own in-memory log
    # and nothing else: every symptom a heal reads again comes from Loki (what `logging host`
    # and `logging trap` send), Grafana's alerts or the routing and heartbeat readers
    # (`modules/heal/act.py` `judge`), none of which reads that buffer, and it carries no
    # session, route or forwarding. (On IOS a size change empties the buffer; no symptom reads
    # it.)
    ("the logging buffer", None, re.compile(r"^(no )?logging buffered(\s|$)")),
)


def cosmetic(chain, line: str) -> str:
    """What *line* (under the sections *chain*, outermost first) is, when it is one of the
    COSMETIC lines, or ``""``. A section header is never cosmetic by itself: a bare
    ``interface Loopback9`` creates an interface. A ``description`` under it is, even when the
    interface is new: an interface created carrying only a description has no address, so no
    routing process, BGP session or route can run over it or be sourced from it, and nothing a
    heal reads again is about it. (A heal never sends one: a missing interface departs as a
    stanza unit whose header is its own line, `kinds.units_of`, so `readback_only` refuses it;
    a deploy's program may, and its hold is then skipped on this reasoning.)"""
    chain = tuple(c.strip() for c in chain or ())
    for what, section, shape in COSMETIC:
        if section is None:
            if not chain and shape.match(line.strip()):
                return what
        elif chain and len(chain) == 1 and section.match(chain[0]) and shape.match(line):
            return what
    return ""


def cosmetic_only(lines) -> list:
    """The cosmetic families of *lines* (``[(chain, line)]``, a heal unit's), in order, when
    EVERY line is cosmetic; ``[]`` when any one is not, or there are none."""
    out = []
    for chain, line in lines or []:
        what = cosmetic(chain, line)
        if not what:
            return []
        if what not in out:
            out.append(what)
    return out


def bgp_reach(commands: list) -> dict:
    """``{"reaches", "why", "lines"}``: whether *commands* (one device's program) can reach a
    BGP session. It cannot when every line it configures is a management family's (`family`,
    by its top-level section) or COSMETIC; anything else, an empty program, or a line nobody
    named here, can (``reaches`` True: the hold watch's full wait, safe by default). *lines*
    names the families found when it cannot."""
    from modules.nsot.deploy import program_leaves

    leaves = program_leaves(list(commands or []))
    if not leaves:
        return {"reaches": True, "lines": [],
                "why": "nothing is sent, so nothing is classified: the full wait"}
    found = []
    for leaf in leaves:
        chain = tuple(leaf.chain or ())
        top = (chain[0] if chain else leaf.line).strip()
        what = family(top) or cosmetic(chain, leaf.line)
        if not what:
            shown = " > ".join(list(chain) + [leaf.line.strip()])
            return {"reaches": True, "lines": [],
                    "why": f"`{shown}` is not a management or cosmetic line, so it may reach "
                           "a BGP session: its hold time is waited out"}
        if what not in found:
            found.append(what)
    return {"reaches": False, "lines": found,
            "why": f"every line is {', '.join(found)}: no line here can reach a BGP session"}


#: The lines that can end an OSPF adjacency without resetting it, so it reads FULL until the
#: dead interval passes (C1958): what a hello must match (RFC 2328 section 10.5: the area and
#: its type, the authentication, the timers; the network type sets the timers) and what can
#: stop hellos being heard. ``(what it is, the section it sits under, the line's shape)``. A
#: line that resets the adjacency at once (a shut port, a passive interface, an address) or
#: that no hello carries (a cost, a priority) is not here: the first reads show it.
HELLOS = (
    ("OSPF's hello settings", re.compile(r"^interface \S"), re.compile(
        r"^(ip ospf|ipv6 ospf|ospfv3)\b(?!.*\b(cost|priority|bfd|mtu-ignore)\b)")),
    ("a filter on the interface", re.compile(r"^interface \S"), re.compile(
        r"^(ip access-group|ipv6 traffic-filter|ip verify unicast|service-policy|"
        r"zone-member|crypto map)\b")),
    ("the interface's VLAN or encapsulation", re.compile(r"^interface \S"), re.compile(
        r"^(switchport|encapsulation)\b")),
    ("an OSPF area's settings", re.compile(r"^(router ospf|router ospfv3|ipv6 router ospf)\b"),
     re.compile(r"^area \S+ (authentication|stub|nssa|virtual-link|sham-link|encryption)\b")),
    ("OSPF's keys", re.compile(r"^key chain \S"), re.compile(r"")),
    ("the control plane's policy", re.compile(r"^(control-plane|policy-map|class-map)\b"),
     re.compile(r"")),
)
_ACL = re.compile(r"^(?:ip access-list (?:standard |extended )?|ipv6 access-list |access-list )"
                  r"(\S+)")
_APPLIES = re.compile(r"^\s*(?:ip access-group|ipv6 traffic-filter|match access-group(?: name)?|"
                      r"match access-group ipv6)\s+(\S+)")


def ospf_reach(commands: list, config: str = "") -> dict:
    """``{"reaches", "why"}``: whether *commands* (one device's program) can end an OSPF
    adjacency with nothing resetting it, so it is read again once the dead interval has passed
    (`HELLOS`). An access list's own lines count when *config* (the device's, after the push)
    applies that list to an interface or a class map; one used for management only does not."""
    from modules.nsot.deploy import program_leaves

    applied = {m.group(1) for m in map(_APPLIES.match, (config or "").splitlines()) if m}
    for leaf in program_leaves(list(commands or [])):
        chain = tuple(c.strip() for c in leaf.chain or ())
        line = leaf.line.strip().removeprefix("no ").strip()
        top = chain[0] if chain else line
        acl = _ACL.match(top)
        what = (f"access list {acl.group(1)}, which an interface or a class applies"
                if acl and acl.group(1) in applied else
                next((w for w, section, shape in HELLOS
                      if section.match(top) and (shape.match(line) if chain else
                                                 not shape.pattern)), ""))
        if what:
            return {"reaches": True, "why": f"`{' > '.join(chain + (leaf.line.strip(),))}` "
                                            f"changes {what}"}
    return {"reaches": False, "why": "no line here can stop OSPF's hellos matching without "
                                     "ending the adjacency at once"}


def vlan_reads(commands: list) -> list:
    """The VLANs whose ``vlan <N>`` lines (bare, or heading a ``name``) *read_back* reads
    where the device keeps them (C1646): each id once, in the program's order."""
    from modules.nsot.deploy import program_leaves

    out = []
    for leaf in program_leaves(list(commands or [])):
        vlan = _vlan_judged(leaf)
        if vlan and vlan not in out:
            out.append(vlan)
    return out


def _vlan_judged(leaf):
    """The VLAN id whose ``show vlan id`` read judges *leaf*, or None: a bare ``vlan <N>``
    (the VLAN exists) and the ``name`` under one (its name). Any other line under a ``vlan``
    stanza is read from the running configuration as before."""
    from modules.nsot.vlan_read import vlan_of

    line = leaf.line.strip()
    if not leaf.chain:
        return vlan_of(line)
    if len(leaf.chain) == 1 and line.split()[:1] == ["name"] and len(line.split()) == 2:
        return vlan_of(leaf.chain[0].strip())
    return None


def negated_still(chain, line: str, held: set, key) -> str:
    """For a program's ``no X`` under *chain*: "" when the running configuration (*held*, its
    leaves as *key* makes them) shows the absence (it prints ``no X`` itself, or nothing that
    ``X`` begins), else the line, or the stanza, that still stands (C1415). A match is by whole
    words: ``no logging host 192.0.2.1`` is not denied by ``logging host 192.0.2.10``."""
    own, words = key(chain, line)
    if (own, words) in held:
        return ""
    positive = words[3:]
    for got_chain, got in held:
        if got_chain == own and (got == positive or got.startswith(positive + " ")):
            return got
        if got_chain[:len(own)] == own and len(got_chain) > len(own) and (
                got_chain[len(own)] == positive
                or got_chain[len(own)].startswith(positive + " ")):
            return got_chain[len(own)]
    return ""


#: An account or enable line in a secret's position, as a program sends it: `username <name>`
#: with its optional privilege and algorithm, or `enable`, then `secret` or `password`, an
#: optional type, the value.
_ACCOUNT = re.compile(r"^(?:username\s+(?P<name>\S+)(?P<opts>(?:\s+(?:privilege\s+\d+|"
                      r"algorithm-type\s+\S+))*)|enable)\s+(?P<kind>secret|password)"
                      r"(?:\s+(?P<type>\d+))?\s+\S+")
#: The forms a device stores each kind in (a typed `secret` becomes type 5, 8 or 9; a
#: `password` stays 0 or becomes 7 under service password-encryption).
_STORED = {"secret": {"5", "8", "9"}, "password": {"0", "7"}}


def account_form(line: str):
    """``{"name", "privilege", "kind"}`` for a top-level account or enable line in a secret's
    position (*name* "" for `enable`), else None."""
    m = _ACCOUNT.match(line.strip())
    if not m:
        return None
    priv = re.search(r"privilege\s+(\d+)", m.group("opts") or "")
    return {"name": m.group("name") or "", "privilege": priv.group(1) if priv else "",
            "kind": m.group("kind")}


def account_held(line: str, running: str) -> str:
    """Why account *line* (a program's, `account_form`) does not read back in *running*, or ""
    when it does: the device prints the account (or enable) with the same privilege and a
    secret of the kind it makes from what was sent (C2291). Never names a value."""
    want = account_form(line)
    for printed in (running or "").splitlines():
        got = account_form(printed)
        if got is None or got["name"] != want["name"]:
            continue
        m = _ACCOUNT.match(printed.strip())
        stored = m.group("type") or ("0" if got["kind"] == "password" else "")
        who = f"account {want['name']}" if want["name"] else "the enable secret"
        if want["privilege"] and got["privilege"] != want["privilege"]:
            return (f"{who} is there with privilege {got['privilege'] or 'unset (1)'}, not "
                    f"{want['privilege']}")
        if got["kind"] != want["kind"] or stored not in _STORED[want["kind"]]:
            return (f"{who} is there with {got['kind']} type {stored or 'unknown'}, not a "
                    f"{want['kind']} the device makes (type "
                    f"{' or '.join(sorted(_STORED[want['kind']]))})")
        return ""
    return (f"the device prints no `username {want['name']}`" if want["name"]
            else "the device prints no enable secret")


def unsequenced(chain: tuple, line: str) -> str:
    """*line* as a read-back compares it: an access list's entry without its number
    (`deploy.acl_entry_form`, the one rule the plan and the Intent check share; C4426, C4429)."""
    from modules.nsot.deploy import acl_entry_form
    return acl_entry_form(chain, line)


def read_back(commands: list, running: str, vlans: dict = None) -> dict:
    """Each new line of a program, quick or full (C732), looked for in *running*
    under its section. ``{"missing": [...], "skipped": [{line, why}], "checked": n,
    "unread": [{line, vlan, why}]}``.

    **A VLAN where the device keeps it (C1646).** A switch in VTP server or client mode keeps
    its VLANs in the VLAN database and does not print them in its running configuration, so a
    bare ``vlan <N>`` and the ``name`` under one are judged by *vlans*, ``{id: the answer to
    `show vlan id <id>`}`` (`vlan_reads` names the ids, `vlan_read.parse` reads each): the VLAN
    must be in the database, and named as the program names it. A VLAN the read shows absent,
    or under another name, is missing, naming what the read showed; a read not made or not
    understood is ``unread``, which neither passes nor fails.

    **A `no` line is read as the absence it claims (C1415):** held when the device prints the
    `no` form itself or nothing the negated line begins under the same parents
    (`negated_still`); a ` no shutdown` meeting ` shutdown`, or a Mode B `no ip route …` whose
    route stays, is missing, naming what stays.

    Skipped, each with its reason: a `no` line under a terminal-line range, or under a VLAN
    (the VLAN database's); a line in a secret's position (the device stores it transformed,
    `secret 0` as `secret 9`); a banner (the device prints its own delimiter).

    **Terminal lines by member (C1541).** A device prints a `line` range as it
    pleases: a router sent `line vty 0 4` prints `line vty 0`, `line vty 1` and
    `line vty 2 4` (2026-10-22). A line under a `line <type> <a> [<b>]` stanza is read back
    for each member a..b, in whichever printed stanza covers that member, and is
    held only when EVERY member holds it; the miss names the members that lack
    it and the members no printed stanza covers. A stanza the device prints
    exactly as the program wrote it is matched there, its miss unchanged; the
    device printing one range over members the program sent one by one
    (`line vty 1` against `line vty 0 4`) is the same rule. Every other section
    is matched on its exact stanza chain, as before."""
    from modules.nsot import ifnames, platform_defaults
    # One parser of a terminal-line range, deploy's (C307's rollback reads the same headers).
    from modules.nsot.deploy import (_line_range, _pre_line_stanzas, config_leaves,
                                     program_leaves)
    from modules.redact import redact_positional

    def key(chain, line):
        canon = tuple(ifnames.canonicalise_line(c).strip() for c in chain)
        return canon, unsequenced(canon, " ".join(ifnames.canonicalise_line(line).split()))

    leaves = config_leaves(running or "")
    held = {key(l.chain, l.line) for l in leaves}
    # Every printed terminal-line stanza, by its range, and what each holds (the rest of
    # the chain below the stanza, and the line). A stanza printed with nothing under it
    # still covers its members (and holds nothing).
    stanzas = {rng: set() for _h, rng, _c in _pre_line_stanzas(running or "")}
    for l in leaves:
        rng = _line_range(l.chain[0].strip()) if l.chain else None
        if rng:
            # Indexed, never defaulted: every printed `line` stanza is a key (the operator,
            # 2026-10-24; each fleet capture's stanzas read back, test_verify_scope).
            stanzas[rng].add(key(l.chain[1:], l.line))

    def problems(chain, line) -> list:
        """What keeps *line* under *chain* from reading back: [] when it is held."""
        rng = _line_range(chain[0].strip()) if chain else None
        if rng is None:
            return [] if key(chain, line) in held else [""]
        kind, first, last = rng
        want = key(chain[1:], line)
        if rng in stanzas:
            # The device prints the stanza as the program wrote it (`line con 0`, an
            # unsplit `line vty 0 4`): matched there, and a miss reads as it always has.
            return [] if want in stanzas[rng] else [""]
        lacking, uncovered = [], []
        for member in range(first, last + 1):
            covering = [held_here for (k, a, b), held_here in stanzas.items()
                        if k == kind and a <= member <= b]
            if not covering:
                uncovered.append(str(member))
            elif not any(want in held_here for held_here in covering):
                lacking.append(str(member))
        out = []
        if lacking:
            out.append(f"missing on {kind} {', '.join(lacking)}")
        if uncovered:
            out.append(f"no printed stanza covers {kind} {', '.join(uncovered)}")
        return out

    from modules.nsot.vlan_read import command as vlan_command
    from modules.nsot.vlan_read import parse as vlan_parse
    from modules.nsot.vlan_read import vlan_of

    missing, skipped, checked, unread = [], [], 0, []
    absences = {"checked": 0, "missing": 0}
    vlans = vlans or {}
    for leaf in program_leaves(list(commands or [])):
        line = leaf.line.strip()
        top = (leaf.chain[0] if leaf.chain else line).strip()
        shown = " > ".join(list(leaf.chain) + [line])
        # A `no` line is never one `_vlan_judged` judges (`no vlan 10` is not one VLAN's line,
        # `no name` not a `name`), so a negation reaches the rules below.
        vlan = _vlan_judged(leaf)
        if vlan:
            read = vlan_command(vlan)
            got = vlan_parse(vlan, vlans[vlan]) if vlan in vlans else \
                {"state": "unreadable", "why": "it was not read"}
            if got["state"] == "unreadable":
                unread.append({"line": shown, "vlan": vlan, "why": f"`{read}`: {got['why']}"})
                continue
            checked += 1
            want = line.split()[1] if leaf.chain else ""
            if got["state"] == "absent":
                missing.append(f"{shown} (`{read}`: {got['why']})")
            elif want and got["name"] != want:
                missing.append(f"{shown} (`{read}` names VLAN {vlan} {got['name']!r}, the "
                               f"program {want!r})")
            continue
        if line.startswith("no ") and _line_range(top) is not None:
            skipped.append({"line": shown, "why": "a `no` line under a terminal-line range "
                                                  "is not read back"})
        elif line.startswith("no ") and leaf.chain and vlan_of(top):
            # A VLAN's own lines are the VLAN database's (C1646), which is read for the VLAN
            # and its name only.
            skipped.append({"line": shown, "why": "a `no` line under a VLAN is the VLAN "
                                                  "database's, not read back"})
        elif line.startswith("no "):
            # C1415: read as the absence it claims. Held when the device prints the `no` form
            # itself (IOS prints `no switchport`, `no ip address`, `no passive-interface Gi3`),
            # or when no line `X`, nor `X` followed by more words, nor a stanza `X`, stays
            # under the same parents; the line that stays is named.
            still = negated_still(leaf.chain, line, held, key)
            checked += 1
            absences["checked"] += 1
            if still:
                missing.append(f"{shown} (the device still prints `{still}`)")
                absences["missing"] += 1
        elif not leaf.chain and account_form(line) is not None:
            # A secret-bearing account line (C2291: the lab account's four deploys verified
            # "0 of 1"): its value is stored in another form, but what CAN be read is checked,
            # the account there with its privilege and a secret of the kind the device makes.
            checked += 1
            why = account_held(line, running or "")
            if why:
                missing.append(f"{redact_positional(shown)} ({why})")
        elif redact_positional(line) != line:
            skipped.append({"line": redact_positional(shown),
                            "why": "a secret the device stores in another form"})
        elif family(top) == "banners":
            skipped.append({"line": shown, "why": "a banner reads back in the device's "
                                                  "own delimiter"})
        elif platform_defaults.hidden(leaf.chain, line) and \
                problems(leaf.chain, leaf.line):
            # Printed only when not at its default (C14): absent is its default, not a miss.
            skipped.append({"line": shown, "why": platform_defaults.hidden(leaf.chain, line)})
        else:
            checked += 1
            found = problems(leaf.chain, leaf.line)
            why = [p for p in found if p]
            if found:
                missing.append(f"{shown} ({'; '.join(why)})" if why else shown)
    out = {"missing": missing, "skipped": skipped, "checked": checked, "unread": unread}
    if absences["checked"]:
        # C1848: of *checked*, the `no` lines read as the absence they claim, and of
        # *missing*, those the device still prints, so the words say "removed … confirmed
        # absent" apart from the new lines read back. Absent when none (a receipt before it).
        out["absences"] = absences
    return out
