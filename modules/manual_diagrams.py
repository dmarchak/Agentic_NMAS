"""The manual's diagrams, drawn from ONE key (NSOT_GUI_BRIEF 10b; the operator signed the
mockup off on 2026-10-02).

Every diagram in ``docs/manual/diagrams/`` is GENERATED here, never drawn by hand, so each
uses only the key's shapes and arrows (``KEY_CLASSES``) and follows the light or dark choice
through the stylesheet's ``dg-*`` rules. ``scripts/nmas-manual-diagrams`` writes the files;
``tests/test_manual.py`` holds each committed file equal to what this module draws, so a hand
edit is caught, and holds every How it works page to at least one diagram.

The key:
- a DEVICE (ports along its foot; dashed when not reached), INTENT (a green document), a
  GOLDEN (a gold document), any other document, the REPOSITORY (a cylinder), one of the
  tool's own RECORDS (a bar on its left), an INTEGRATION (a pill), a LAB INTEGRATION (dashed,
  tagged LAB), a PERSON confirming;
- arrows: SENT to a device (solid accent), READ from a device (dashed), copied into a RECORD
  (solid ink), a rollback's UNDO (dashed amber); a crossed circle marks "nothing is sent";
- numbered circles carry the step list's numbers.

Each diagram carries its description in words (``aria-label``), and the page's diagram line
says the same, so a reader without the picture loses nothing.
"""

import math
from html import escape as _e

#: Every class a diagram may use: the key, and nothing else.
KEY_CLASSES = frozenset((
    "dg-box", "dg-dev", "dg-devoff", "dg-intent", "dg-golden", "dg-repo", "dg-store", "dg-bar",
    "dg-svc", "dg-labf", "dg-labtag", "dg-labtx", "dg-band", "dg-lane", "dg-tx", "dg-tb",
    "dg-sm", "dg-hd", "dg-send", "dg-sendh", "dg-read", "dg-readh", "dg-rec", "dg-rech",
    "dg-undo", "dg-undoh", "dg-no", "dg-nol", "dg-num", "dg-numt", "dg-person", "dg-clock",
))
WIDTH = 400
MID = 212


def t(x, y, s, cls="tx", anchor="start"):
    return f'<text class="dg-{cls}" x="{x}" y="{y}" text-anchor="{anchor}">{_e(s)}</text>'


def _label(x, y, w, h, title, sub, anchor="middle"):
    cx = x + w / 2 if anchor == "middle" else x + 10
    if sub:
        return t(cx, y + h / 2 - 2, title, "tb", anchor) + t(cx, y + h / 2 + 12, sub, "sm", anchor)
    return t(cx, y + h / 2 + 4, title, "tb", anchor)


def _docpath(x, y, w, h, f=10):
    return f"M{x},{y} H{x + w - f} L{x + w},{y + f} V{y + h} H{x} Z"


def doc(kind, x, y, w, h, title, sub=""):
    """A document: ``intent``, ``golden`` or ``box`` (any other document)."""
    c = f"dg-{kind}"
    return (f'<path class="{c}" d="{_docpath(x, y, w, h)}"/>'
            f'<path class="{c}" d="M{x + w - 10},{y} V{y + 10} H{x + w}"/>'
            + _label(x, y, w, h, title, sub))


def device(x, y, w, h, title, sub="", off=False, top=False):
    c = "dg-devoff" if off else "dg-dev"
    ports = "".join(f'<rect class="{c}" x="{x + 12 + i * 14}" y="{y + h - 1}" width="8" height="5"/>'
                    for i in range(3))
    if top:
        lab = t(x + w / 2, y + 18, title, "tb", "middle") + (
            t(x + w / 2, y + 32, sub, "sm", "middle") if sub else "")
    else:
        lab = _label(x, y, w, h, title, sub)
    return f'<rect class="{c}" x="{x}" y="{y}" width="{w}" height="{h}" rx="5"/>' + ports + lab


def repo(x, y, w, h, title, sub=""):
    ry = 6
    return (f'<path class="dg-repo" d="M{x},{y + ry} V{y + h - ry} A{w / 2},{ry} 0 0 0 '
            f'{x + w},{y + h - ry} V{y + ry}"/>'
            f'<ellipse class="dg-repo" cx="{x + w / 2}" cy="{y + ry}" rx="{w / 2}" ry="{ry}"/>'
            + _label(x, y + 7, w, h, title, sub))


def store(x, y, w, h, title, sub=""):
    return (f'<rect class="dg-store" x="{x}" y="{y}" width="{w}" height="{h}" rx="3"/>'
            f'<rect class="dg-bar" x="{x}" y="{y}" width="4" height="{h}" rx="1"/>'
            + _label(x + 2, y, w, h, title, sub))


def svc(x, y, w, h, title, sub=""):
    return (f'<rect class="dg-svc" x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}"/>'
            + _label(x, y, w, h, title, sub))


def num(x, y, n):
    return f'<circle class="dg-num" cx="{x}" cy="{y}" r="9"/>' + t(x, y + 3.6, str(n), "numt", "middle")


def _head(kind, x, y, ang):
    ln, wd = 8, 4.5
    pts = [(x, y),
           (x - ln * math.cos(ang) + wd * math.sin(ang), y - ln * math.sin(ang) - wd * math.cos(ang)),
           (x - ln * math.cos(ang) - wd * math.sin(ang), y - ln * math.sin(ang) + wd * math.cos(ang))]
    p = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
    return f'<polygon class="dg-{kind}h" points="{p}"/>'


def arrow(kind, x1, y1, x2, y2, via=None):
    """``send`` (to a device), ``read`` (from one), ``rec`` (into a record), ``undo``."""
    if via:
        cx, cy = via
        ang = math.atan2(y2 - cy, x2 - cx)
    else:
        ang = math.atan2(y2 - y1, x2 - x1)
    sx, sy = x2 - 6 * math.cos(ang), y2 - 6 * math.sin(ang)
    d = (f"M{x1},{y1} Q{via[0]},{via[1]} {sx:.1f},{sy:.1f}" if via
         else f"M{x1},{y1} L{sx:.1f},{sy:.1f}")
    return f'<path class="dg-{kind}" d="{d}"/>' + _head(kind, x2, y2, ang)


def nosend(x, y, words=()):
    s = (f'<circle class="dg-no" cx="{x}" cy="{y}" r="11"/>'
         f'<line class="dg-nol" x1="{x - 7.5}" y1="{y + 7.5}" x2="{x + 7.5}" y2="{y - 7.5}"/>')
    for i, w in enumerate(words):
        s += t(x, y + 26 + i * 13, w, "sm", "middle")
    return s


def person(x, y, w, h, words):
    return (f'<rect class="dg-person" x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}"/>'
            f'<circle class="dg-person" cx="{x + 16}" cy="{y + h / 2 - 3}" r="4"/>'
            f'<path class="dg-person" d="M{x + 9},{y + h / 2 + 8} Q{x + 16},{y + h / 2 - 1} '
            f'{x + 23},{y + h / 2 + 8}"/>' + t(x + 32, y + h / 2 + 4, words))


def clock(x, y):
    return (f'<circle class="dg-clock" cx="{x}" cy="{y}" r="8"/>'
            f'<path class="dg-clock" d="M{x},{y - 5} V{y} L{x + 4},{y + 2}"/>')


def band(y, h, title, w=WIDTH):
    return (f'<rect class="dg-band" x="0" y="{y}" width="{w}" height="{h}" rx="6"/>'
            + t(30, y + 16, title.upper(), "hd"))


def lanes(y1, y2, left="IN THE TOOL", right="THE DEVICE", mid=MID):
    return (f'<line class="dg-lane" x1="{mid}" y1="{y1}" x2="{mid}" y2="{y2}"/>'
            + t(mid / 2, 12, left, "hd", "middle") + t(mid + (WIDTH - mid) / 2, 12, right, "hd", "middle"))


def rows(spec, dev_x=262):
    """Numbered rows in the tool's lane, each with its arrow to or from the device."""
    out = []
    for y, kind, n, title, sub in spec:
        if n is not None:
            out.append(num(22, y - 4, n))
        out.append(t(36, y, title, "tb"))
        if sub:
            out.append(t(36, y + 12, sub, "sm"))
        if kind in ("send", "undo"):
            out.append(arrow(kind, 202, y - 4, dev_x - 2, y - 4))
        elif kind == "read":
            out.append(arrow("read", dev_x - 2, y - 4, 202, y - 4))
        elif kind == "clock":
            out.append(clock(214, y - 4))
    return out


def svg(height, words, parts, width=WIDTH):
    """A standalone SVG file's text: the key's classes, its description in words."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{_e(words)}">' + "".join(parts) + "</svg>\n")


# ------------------------------------------------------------------ the diagrams

def deploy():
    return svg(600, (
        "A deploy. The plan sends nothing: committed intent is rendered through the approved "
        "template and compared with the device's saved config, giving the program, the lines intent "
        "has and the saved config lacks; you confirm its hash. The run holds the device: it checks "
        "the dangerous lines before any session, reads the device, sends the program "
        "merge-only, reads it again on a new session and verifies within each protocol's "
        "settle window. If verify fails it undoes what landed and reads it back. The saved config is "
        "recorded as you, and a receipt whatever happened."), [
        lanes(20, 594),
        band(20, 212, "Before · the plan · nothing sent"),
        doc("intent", 14, 42, 58, 44, "Intent", "committed"),
        doc("box", 78, 42, 58, 44, "Template", "approved"),
        doc("golden", 142, 42, 58, 44, "Saved config", "captured"),
        arrow("rec", 43, 87, 78, 124), arrow("rec", 107, 87, 107, 124), arrow("rec", 171, 87, 136, 124),
        '<rect class="dg-box" x="14" y="126" width="186" height="42" rx="4"/>',
        t(107, 144, "Program", "tb", "middle"), t(107, 158, "what intent has, the saved config lacks", "sm", "middle"),
        person(14, 182, 186, 32, "You confirm its hash"),
        device(240, 56, 140, 48, "The device", "not contacted", off=True),
        nosend(310, 150, ("nothing is sent:", "stored records only")),
        band(238, 356, "The run · holding the device"),
        device(262, 262, 118, 222, "The device", "", top=True),
        *rows([
            (276, None, 3, "Dangerous lines", "checked before any session"),
            (310, "read", 4, "Read before", "config, neighbours, routes"),
            (342, "send", 6, "Send the program", "merge-only, as confirmed"),
            (374, "read", 7, "Read after", "on a new session"),
            (406, "clock", 8, "Verify", "OSPF 45 s, BGP 60 s, RIP 90 s"),
            (446, "undo", None, "If verify fails: undo", "what landed, then read back"),
        ]),
        doc("golden", 14, 506, 110, 42, "Saved config", "recorded as you"), num(14, 506, 9),
        store(134, 506, 120, 42, "Receipt", "whatever happened"), num(134, 506, 10),
        t(14, 576, "Stages 1, 2 and 5 read records only and send nothing.", "sm"),
    ])


def onboard():
    return svg(612, (
        "Onboarding in two phases. Phase one, Create, sends nothing: it stages a bootstrap "
        "credential, commits the device as pending with its bootstrap intent, writes a Kea "
        "reservation for ZTP, and renders the bootstrap config. The device boots on that "
        "config. Phase two, Verify, holds the device: it signs in and reads its configuration, "
        "sends a new credential, the RW community's removal, the monitoring profile and a save, "
        "reads it again for its first saved config, records it in NetBox and adds it to the inventory "
        "last."), [
        lanes(20, 606),
        band(20, 232, "Phase one · Create · nothing sent"),
        store(14, 46, 186, 34, "Credential store", "bootstrap credential, staged"), num(14, 46, 1),
        repo(14, 90, 186, 46, "Repository", "bootstrap intent · pending"), num(14, 96, 2),
        svc(14, 146, 186, 32, "Kea  (ZTP only)", "the reservation, tested first"), num(14, 146, 3),
        doc("box", 14, 188, 186, 40, "Bootstrap config", "rendered, with the credential"), num(14, 188, 4),
        device(240, 64, 140, 48, "The device", "not booted yet", off=True),
        nosend(310, 158, ("nothing is sent", "in phase one")),
        band(258, 74, "Between · the device boots"),
        arrow("rec", 200, 214, 240, 292, via=(226, 214)),
        device(240, 272, 140, 48, "The device", "boots on the bootstrap"),
        t(14, 290, "Static, DHCP: a person applies the file.", "sm"),
        t(14, 303, "ZTP: the tool's TFTP responder serves it.", "sm"),
        t(14, 320, "Pending: in git, not in the inventory.", "sm"),
        band(338, 268, "Phase two · Verify · holding the device"),
        device(262, 360, 118, 172, "The device", "one session", top=True),
        *rows([
            (380, "read", 1, "Sign in", "with the staged credential"),
            (408, "read", 2, "Save running config", "held in memory, not recorded"),
            (436, "send", 3, "Rotate", "a credential the device hashes"),
            (462, "send", 4, "Remove RW community", ""),
            (484, "send", 5, "Monitoring profile", ""),
            (506, "send", 6, "Save", "then read startup back"),
            (534, "read", 7, "Read again", ""),
        ]),
        doc("golden", 14, 552, 88, 40, "Saved config", "the first one"),
        svc(110, 555, 84, 34, "NetBox", ""), num(110, 555, 8),
        store(204, 552, 130, 40, "Inventory", "promoted, last"), num(204, 552, 9),
    ])


def _down(x, y1, y2):
    """A record arrow straight down the tool's lane."""
    return arrow("rec", x, y1, x, y2)


def revert_retry():
    return svg(560, (
        "The two ways out of a rollback. The rollback left a block against the device's "
        "intent, and the device unchanged. Revert says the change was wrong: it reads the "
        "intent history, computes intent with that one commit undone, you confirm its hash, it "
        "commits as you, then measures the block and lifts it only if the failed lines are "
        "gone. Retry says the change was right: you state a reason, it is recorded in the retry "
        "log, and the block is lifted. Neither sends anything; the next deploy does."), [
        lanes(20, 554),
        band(20, 96, "The rollback left"),
        doc("intent", 14, 46, 90, 40, "Intent", "at HEAD"),
        store(112, 46, 88, 40, "Block", "on the plan"),
        device(240, 44, 140, 44, "The device", "unchanged", off=True),
        band(122, 238, "Revert · the change was wrong"),
        repo(14, 148, 186, 44, "Intent history", "the commit to undo"), num(14, 154, 1),
        _down(107, 194, 214),
        doc("intent", 14, 216, 186, 40, "Intent after the revert", "later commits kept"), num(14, 216, 2),
        person(14, 266, 186, 30, "You confirm its hash"), num(14, 266, 3),
        _down(107, 298, 316),
        store(14, 318, 186, 34, "Commit, Source: revert", "block lifted only if gone"), num(14, 318, 4),
        nosend(310, 236, ("nothing is sent:", "intent only")),
        band(366, 160, "Retry · the change was right"),
        person(14, 392, 186, 30, "You state a reason"), num(14, 392, 1),
        _down(107, 424, 444),
        store(14, 446, 186, 36, "Retry log", "who, why, when"), num(14, 446, 2),
        t(14, 504, "The block is lifted; the program is unchanged.", "sm"),
        nosend(310, 440, ("nothing is sent:", "a record only")),
        t(14, 548, "Then plan and deploy: the device changes only there.", "sm"),
    ])


def fleet_change():
    return svg(470, (
        "Planning a shared settings change sends nothing and writes nothing. You name the shared settings and each "
        "setting's path, its value now and after; the shared settings as committed must hold the before. "
        "The devices the shared settings reach come from the inventory. Each is planned twice through "
        "the deploy's own plan, as committed and with the change in memory, and the lines its "
        "program gains are its change; devices with the same change form one group, a device "
        "whose own value wins is unchanged, and one hash binds the plan. Approving and running "
        "it comes later."), [
        lanes(20, 464, mid=284, right="DEVICES"),
        band(20, 64, "The change"),
        doc("box", 14, 40, 256, 38, "Shared settings", "path · holds now · becomes"),
        num(14, 40, 1),
        band(90, 150, "The plan · a job, per device"),
        repo(14, 112, 120, 40, "Repository", "the shared settings at HEAD"),
        arrow("rec", 136, 132, 160, 132),
        doc("intent", 162, 112, 108, 40, "Its devices", "from the inventory now"),
        num(162, 112, 2),
        t(14, 178, "Each device planned as committed and", "sm"),
        t(14, 191, "with the change in memory, through the", "sm"),
        t(14, 204, "deploy's own plan: the lines its program", "sm"),
        t(14, 217, "gains are its change.", "sm"),
        band(246, 210, "The plan"),
        doc("box", 14, 270, 256, 40, "Groups · unchanged · refused", "one hash over them all"),
        num(14, 270, 3),
        t(14, 336, "A device whose own value wins is", "sm"),
        t(14, 349, "unchanged, and says who holds it. A", "sm"),
        t(14, 362, "device the deploy refuses carries its", "sm"),
        t(14, 375, "reasons. Nothing is committed.", "sm"),
        t(14, 410, "Approving and running the plan,", "sm"),
        t(14, 423, "a canary first, comes later.", "sm"),
        nosend(342, 250, ("nothing is", "sent")),
    ])


def drift():
    return svg(430, (
        "Three things the tool compares. Intent is what the device should run, committed by a "
        "person. The saved config is what the device did run, recorded at its last capture. The "
        "device is what it runs now. The device differing from its saved config is drift. The saved config "
        "differing from intent is a departure from intent. Saving the running config moves the saved config to the "
        "device, saying the device is right; a restore or a deploy moves the device back, "
        "saying the record is right."), [
        lanes(20, 424, left="THE RECORD", right="THE NETWORK"),
        doc("intent", 14, 40, 186, 46, "Intent", "what it should run"),
        doc("golden", 14, 180, 186, 46, "Saved config", "what it ran, last capture"),
        device(240, 180, 140, 46, "The device", "what it runs now"),
        t(107, 122, "differ: a departure from intent", "sm", "middle"),
        '<line class="dg-lane" x1="107" y1="88" x2="107" y2="176"/>',
        t(310, 160, "differ: drift", "tb", "middle"),
        '<line class="dg-lane" x1="202" y1="203" x2="238" y2="203"/>',
        band(250, 174, "Resolving drift: two answers, opposite claims"),
        device(262, 274, 118, 90, "The device", "", top=True),
        *rows([
            (298, "read", 1, "Save running config", "the device is right: a new saved config"),
            (342, "send", 2, "Restore", "the record is right: sent, verified"),
        ]),
        t(14, 392, "A regenerated self-signed certificate is not drift;", "sm"),
        t(14, 405, "a CA-signed trustpoint that changes is.", "sm"),
    ])


def drift_check():
    return svg(470, (
        "The drift check. It reads the inventory, never the saved config store, so every device lands "
        "in exactly one bucket: checked, no saved config, stale, or not read. For each device it "
        "reads the running configuration and compares it with its committed saved config, ignoring "
        "what is volatile and a regenerated self-signed certificate. It sends nothing. It "
        "records the run, with its coverage, and queues one item for each drifted device, "
        "which a person approves into a capture."), [
        lanes(20, 464),
        band(20, 118, "Population"),
        store(14, 44, 186, 34, "Inventory", "every device, not the store"), num(14, 44, 1),
        t(14, 100, "checked · no saved config · stale · not read:", "sm"),
        t(14, 113, "every device in exactly one bucket.", "sm"),
        device(240, 44, 140, 44, "The device", "read, never changed"),
        band(144, 170, "Each device"),
        device(262, 168, 118, 126, "The device", "", top=True),
        *rows([
            (190, "read", 2, "Read running config", "one session, bounded"),
            (228, None, 3, "Compare with saved config", "committed, volatile stripped"),
            (262, None, 4, "Bucket the result", "clean, drifted, or why not"),
        ]),
        t(14, 298, "Nothing is sent to any device.", "sm"),
        band(320, 138, "Recorded"),
        store(14, 344, 186, 36, "The run", "checked N of M, named"), num(14, 344, 5),
        store(14, 392, 186, 36, "One queue item", "per drifted device"), num(14, 392, 6),
        t(214, 366, "Needs attention reads it;", "sm"), t(214, 379, "the device page too.", "sm"),
    ])


def netbox_import():
    return svg(600, (
        "Importing into NetBox, and removing. The import builds every object from committed "
        "saved configs, never from a live device. Its preview is a dry run against NetBox that writes "
        "nothing and issues a one-time confirmation bound to the plan's hash, valid five "
        "minutes. Confirming re-plans, refuses if NetBox moved, then writes, tagging what it "
        "creates and recording what it created and what it changed. Remove deletes only objects "
        "both tagged and recorded as created by the tool, and names what NetBox would take "
        "with them. Stop tracking, Remove's other choice, deletes nothing: the tool forgets "
        "the objects it created, which stay in NetBox, tagged, and Remove can never act on "
        "them again."), [
        lanes(20, 594, left="THE TOOL", right="NETBOX"),
        band(20, 134, "Preview · writes nothing"),
        repo(14, 44, 186, 44, "Saved configs", "committed, never a device"), num(14, 50, 1),
        _down(107, 90, 108),
        doc("box", 14, 110, 186, 36, "Plan", "and its hash"), num(14, 110, 2),
        svc(250, 70, 130, 36, "NetBox", "read: the dry run"),
        arrow("read", 248, 88, 202, 128),
        band(160, 210, "Confirm and write"),
        person(14, 184, 186, 30, "You confirm (one-time)"), num(14, 184, 3),
        t(14, 234, "Re-planned; refused if NetBox moved.", "sm"),
        t(14, 247, "The master switch must be on.", "sm"),
        svc(250, 256, 130, 36, "NetBox", "writes"),
        arrow("rec", 202, 270, 248, 274),
        store(14, 268, 186, 34, "Created", "tagged nmas-managed"), num(14, 268, 4),
        store(14, 312, 186, 34, "Modified", "with what it was before"), num(14, 312, 5),
        band(376, 210, "Remove"),
        doc("box", 14, 400, 186, 40, "Preview", "tagged AND recorded only"), num(14, 400, 6),
        t(14, 462, "Each delete names what NetBox takes", "sm"),
        t(14, 475, "with it; a person's objects are skipped.", "sm"),
        svc(250, 420, 130, 36, "NetBox", "deletes"),
        arrow("rec", 202, 438, 248, 438),
        store(14, 492, 186, 34, "Or Stop tracking", "the tool forgets, by hash"), num(14, 492, 7),
        t(214, 506, "NetBox keeps every object,", "sm"),
        t(214, 519, "tagged; nothing is sent.", "sm"),
        t(14, 566, "No device is contacted by any of them.", "sm"),
    ])


def baselines():
    return svg(470, (
        "How a fleet snapshot is earned. A Save all configs, a deploy of the whole fleet or a restore reads "
        "every device in the inventory. The fleet snapshot is earned only when every device was "
        "captured and each capture matches its committed intent: then the commit is tagged "
        "fleet snapshot with its time. Otherwise the commit records the denial and names the device "
        "and its lines, and no tag is made. A fleet snapshot that predates a credential rotation can "
        "no longer be re-applied without changing that credential."), [
        lanes(20, 464, left="THE RECORD", right="THE FLEET"),
        band(20, 196, "Every device in the inventory"),
        device(240, 46, 64, 40, "Router", ""), device(316, 46, 64, 40, "Switch", ""),
        device(240, 112, 140, 40, "… every one", "captured"),
        arrow("read", 238, 92, 202, 104),
        doc("golden", 14, 46, 186, 40, "Saved configs", "every capture, one commit"), num(14, 46, 1),
        doc("intent", 14, 104, 186, 40, "Intent", "committed, per device"), num(14, 104, 2),
        t(14, 168, "Each capture compared with its intent:", "sm"),
        t(14, 181, "the Intent-Match trailer.", "sm"),
        band(222, 120, "Earned"),
        repo(14, 246, 186, 46, "Tag baseline/<time>", "every device, every match"), num(14, 252, 3),
        t(214, 266, "A restore point you", "sm"), t(214, 279, "can re-apply.", "sm"),
        band(348, 116, "Denied"),
        store(14, 372, 186, 40, "The decision, recorded", "names the device and lines"), num(14, 372, 4),
        t(14, 438, "No tag. Resolve the departure, then save again.", "sm"),
    ])


def merge_and_mode_b():
    return svg(470, (
        "Merge-only, and removing lines. The tool compares intent with the device, section by section. A "
        "line intent has and the device lacks is sent, inside its section: that is all a "
        "deploy does. A line the device has and intent lacks is residue: merge-only leaves it, "
        "and names it. Remove lines removes residue only when a person chooses the unit and states a "
        "reason, and only in a shape measured on that platform to remove exactly itself; verify "
        "reads it gone, and the undo puts back the device's own line."), [
        lanes(20, 464, left="INTENT", right="THE DEVICE"),
        band(20, 150, "Merge-only · every deploy"),
        doc("intent", 14, 44, 186, 40, "A line intent has", "the device lacks"),
        device(240, 44, 140, 40, "Sent", "inside its section"),
        arrow("send", 202, 64, 238, 64), num(22, 112, 1),
        t(36, 116, "Added, never negated by default.", "tb"),
        t(36, 130, "A replaced value is sent; the device keeps", "sm"),
        t(36, 143, "the rest.", "sm"),
        band(176, 120, "Residue · named, left"),
        device(240, 200, 140, 40, "A line it has", "intent lacks"),
        t(14, 216, "Not in intent: left in place", "tb"),
        t(14, 230, "and named by the preview.", "sm"),
        t(14, 266, "No fleet snapshot while residue stands.", "sm"),
        band(302, 162, "Remove lines · a person chooses"),
        person(14, 326, 186, 30, "You choose it, with a reason"), num(14, 326, 2),
        t(14, 376, "Only a shape measured on the platform", "sm"),
        t(14, 389, "to remove exactly itself.", "sm"),
        device(262, 326, 118, 112, "The device", "", top=True),
        arrow("send", 202, 404, 260, 404), t(14, 408, "Its negation, verbatim", "tb"),
        arrow("read", 260, 428, 202, 428), t(14, 432, "Read back: gone", "tb"),
        t(14, 452, "The undo re-adds the device's own line.", "sm"),
    ])


def credentials_lifecycle():
    return svg(470, (
        "Every place a device's credential lives, and what keeps each current. The device runs "
        "it and boots from its startup configuration; the tool holds it, encrypted, in the "
        "inventory or its override store; a person keeps the emergency access backup on their own "
        "machine. A boot file built elsewhere holds it too, rebuilt on the golden-committed "
        "event. Rotate "
        "changes the device and the tool's copy together, proven by a fresh login. Persist "
        "saves it to startup and reads it back. A new break-glass export follows every "
        "rotation."), [
        lanes(20, 464, left="THE TOOL AND PEOPLE", right="THE DEVICE"),
        band(20, 216, "Rotate · one operation"),
        store(14, 46, 186, 40, "Inventory or override", "encrypted, the one copy"), num(14, 46, 1),
        device(240, 46, 140, 40, "Running config", "what it runs"),
        arrow("send", 202, 58, 238, 58), arrow("rec", 238, 76, 202, 76),
        t(14, 112, "A new credential, sent on a held session;", "sm"),
        t(14, 125, "a fresh login proves it; then recorded.", "sm"),
        store(14, 146, 186, 40, "Emergency access backup", "on a person's laptop"), num(14, 146, 2),
        t(14, 206, "Stale after a rotation: export again.", "sm"),
        band(242, 128, "Persist · the boot copy"),
        device(240, 266, 140, 40, "Startup config", "what it boots"),
        arrow("send", 202, 286, 238, 286),
        t(36, 282, "Save, then read the startup", "tb"), num(22, 278, 3),
        t(36, 296, "config back: every account line.", "sm"),
        t(14, 336, "The hourly startup check keeps asking.", "sm"),
        band(376, 88, "A boot file built elsewhere"),
        store(14, 404, 186, 40, "Saved config committed", "an event, naming the device"),
        t(214, 426, "A tool building the boot", "sm"), t(214, 439, "file follows the event.", "sm"),
    ])


def lanes3(y1, y2, a="IN THE TOOL", b="A PERSON", c="THE DEVICE", x1=150, x2=268):
    return (f'<line class="dg-lane" x1="{x1}" y1="{y1}" x2="{x1}" y2="{y2}"/>'
            f'<line class="dg-lane" x1="{x2}" y1="{y1}" x2="{x2}" y2="{y2}"/>'
            + t(x1 / 2, 12, a, "hd", "middle") + t((x1 + x2) / 2, 12, b, "hd", "middle")
            + t((x2 + WIDTH) / 2, 12, c, "hd", "middle"))


def intent_golden_device():
    return svg(330, (
        "The model. Intent is what a device should run, committed by a person. The saved config is "
        "what it did run, recorded at its last capture. The device is what it runs now. A "
        "deploy moves the device toward intent; a capture moves the saved config toward the device; "
        "seeding moves intent from the saved config, once, for a device that has none."), [
        lanes(20, 324, left="THE RECORD", right="THE NETWORK"),
        doc("intent", 14, 40, 186, 46, "Intent", "what it should run"),
        doc("golden", 14, 236, 186, 46, "Saved config", "what it ran, last capture"),
        device(240, 138, 140, 50, "The device", "what it runs now"),
        arrow("send", 202, 70, 300, 134, via=(290, 70)), t(248, 90, "deploy", "tb"),
        arrow("read", 300, 192, 202, 258, via=(290, 258)), t(248, 232, "capture", "tb"),
        arrow("rec", 60, 234, 60, 90), t(68, 166, "seed, once", "tb"),
        t(14, 312, "Every change is a commit; every commit names who.", "sm"),
    ])


def capture():
    return svg(560, (
        "A capture, and Save all configs its fleet form. The preview runs as a job: it reads every "
        "chosen device now, judges each read, compares it with the saved config and with committed "
        "intent, and shows whether a fleet snapshot would be earned; nothing is recorded. You "
        "confirm; the devices are held and read again, refused if anything moved; one commit "
        "records every changed saved config as you and decides the fleet snapshot. Nothing is sent to a "
        "device at any step."), [
        lanes(20, 554),
        band(20, 228, "The preview · a job, nothing recorded"),
        device(262, 44, 118, 160, "The device", "each one, at once", top=True),
        *rows([
            (64, "read", 2, "Read now", "one session each, bounded"),
            (100, None, 3, "Judge the read", "one config, not stitched"),
            (136, None, 4, "Compare twice", "with saved config, with intent"),
            (172, None, 5, "Fleet snapshot decision", "earned, or why not"),
        ]),
        band(254, 70, "Confirm"),
        person(14, 278, 186, 30, "You confirm its hash"),
        band(330, 224, "The apply · holding the devices"),
        device(262, 352, 118, 80, "The device", "", top=True),
        *rows([(380, "read", 2, "Read again", "moved since? refused")]),
        repo(14, 410, 186, 46, "One commit", "every changed saved config, as you"), num(14, 416, 3),
        store(14, 470, 186, 34, "Fleet snapshot decided", "tag, or the denial"), num(14, 470, 4),
        t(214, 470, "Published; queue and", "sm"), t(214, 483, "drift items closed.", "sm"),
        t(14, 534, "Nothing is sent to any device.", "sm"),
    ])


def restore():
    return svg(560, (
        "Restoring a moment. You choose the moment and which devices. The preview reads only "
        "the repository at that moment, saved config and intent, and computes each device's program "
        "against its stored golden: lines the moment has and the saved config lacks. A line that "
        "would change or re-add a credential is refused or needs a stated reason. You confirm "
        "the hash; the run is the deploy's ten stages, merge-only, verified; residue is left. "
        "The moment's intent is committed with the device's new saved config, in one commit."), [
        lanes(20, 554),
        band(20, 230, "The preview · nothing sent"),
        repo(14, 44, 186, 46, "The moment", "a fleet snapshot or a saved config tag"), num(14, 50, 1),
        _down(107, 92, 110),
        doc("golden", 14, 112, 90, 40, "Saved config", "then"), doc("intent", 110, 112, 90, 40, "Intent", "then"),
        _down(107, 154, 172),
        '<rect class="dg-box" x="14" y="174" width="186" height="40" rx="4"/>',
        t(107, 190, "Program", "tb", "middle"), t(107, 204, "against today's stored saved config", "sm", "middle"),
        num(14, 174, 5),
        device(240, 60, 140, 44, "The device", "not contacted", off=True),
        nosend(310, 150, ("credentials: refused", "or a stated reason")),
        band(256, 56, "Confirm"),
        person(14, 276, 186, 30, "You confirm its hash"),
        band(318, 236, "The run · the deploy's ten stages"),
        device(262, 340, 118, 120, "The device", "", top=True),
        *rows([
            (364, "read", None, "Read before", "the snapshot"),
            (396, "send", None, "Send the program", "merge-only; residue stays"),
            (428, "read", None, "Read after, verify", "settle windows"),
        ]),
        repo(14, 478, 186, 46, "One commit", "new saved config + the moment's intent"),
        t(214, 498, "A fleet snapshot only if every", "sm"), t(214, 511, "device equals the moment.", "sm"),
    ])


def removal():
    return svg(470, (
        "Removing lines. A line the device has and intent lacks is residue. You tick "
        "the unit and state a reason; only a shape measured on that platform to remove exactly "
        "itself is offered, and the management path, accounts and used objects are refused. "
        "The removal is the device's own line negated, at the end of the deploy's program, in "
        "its hash. Verify reads it gone; a rollback puts back the device's own line from the "
        "snapshot."), [
        lanes(20, 464),
        band(20, 168, "Choose · nothing sent"),
        device(240, 44, 140, 44, "A line it has", "intent lacks: residue"),
        person(14, 50, 186, 30, "You tick it, with a reason"), num(14, 50, 1),
        t(14, 104, "Offered only for a shape measured on", "sm"),
        t(14, 117, "the platform; the management path,", "sm"),
        t(14, 130, "accounts and used objects refused.", "sm"),
        t(14, 156, "In the program's hash with its reason.", "sm"),
        band(194, 196, "The run · the deploy's stages"),
        device(262, 216, 118, 150, "The device", "", top=True),
        *rows([
            (240, "send", 2, "The negation", "the device's own line, verbatim"),
            (284, "read", 3, "Verify: read it gone", "still there fails"),
            (330, "undo", None, "Rollback: put it back", "the snapshot's own line"),
        ]),
        band(396, 68, "Recorded"),
        store(14, 416, 186, 36, "Receipt", "each removal, its reason"),
        doc("golden", 214, 416, 166, 36, "Saved config", "without the line"),
    ])


def rotate():
    return svg(560, (
        "Rotating a device's credential. The preview reads the account's line on the device "
        "and shows the program with the password masked; you confirm its fingerprint. The "
        "apply generates a password and stages it before anything is sent, holds one session, "
        "sends the change, and proves it on a fresh login before trusting it, putting the old "
        "line back on the held session if the login fails. Then it records the new credential, "
        "clears the staged copy and persists: the device's own save, read back. The commit "
        "writes the golden-committed event, which a tool building a boot file elsewhere "
        "follows."), [
        lanes(20, 554),
        band(20, 110, "Preview"),
        device(262, 40, 118, 60, "The device", "", top=True),
        *rows([(70, "read", 1, "Read the account", "the line, live")]),
        person(14, 92, 186, 28, "You confirm it"),
        band(136, 300, "The apply · one held session"),
        store(14, 158, 186, 34, "Staged copy", "before anything is sent"), num(14, 158, 3),
        device(262, 206, 118, 210, "The device", "", top=True),
        *rows([
            (234, "send", 7, "Push", "the new secret"),
            (270, "read", 8, "Fresh login", "proves it works"),
            (306, "undo", None, "If it fails", "the old line, put back"),
            (346, None, 11, "Record", "the inventory or override"),
            (380, None, 12, "Clear the staged copy", ""),
            (414, "send", 13, "Persist", "save and read back"),
        ]),
        band(442, 112, "A boot file built elsewhere"),
        store(14, 466, 186, 40, "Saved config committed", "an event the commit writes"),
        t(14, 534, "A tool building the boot file follows it.", "sm"),
    ])


def persist():
    return svg(370, (
        "Persist. The device runs one configuration and boots from another. From the device "
        "page, persist saves the running configuration to startup on a held session, reads the "
        "startup configuration back and checks every account line is there verbatim, then "
        "records the outcome where job health reads it. A rotation's persistence is this same "
        "save and read-back."), [
        lanes(20, 364),
        band(20, 210, "From the device page"),
        device(262, 44, 118, 150, "The device", "", top=True),
        *rows([
            (80, "send", 1, "Save", "running to startup"),
            (124, "read", 2, "Read startup back", "every account line"),
        ]),
        store(14, 158, 186, 36, "Recorded", "where job health reads it"), num(14, 158, 3),
        band(236, 128, "After a rotation"),
        t(14, 270, "The same save and read-back is the", "sm"),
        t(14, 283, "rotation's whole persistence; the commit", "sm"),
        t(14, 296, "writes the golden-committed event, which", "sm"),
        t(14, 309, "a tool building a boot file elsewhere", "sm"),
        t(14, 322, "follows.", "sm"),
    ])


def save():
    return svg(470, (
        "Save, from Devices. The plan reads only the tool's own records: the inventory, the "
        "hourly startup check, reachability and the holds; nothing is sent. You confirm its "
        "hash. Then each device is held, saves its running configuration to startup and reads "
        "it back; a device whose startup lacks an account line is not recorded. The ones that "
        "matched are read for their running configuration and recorded as saved config in one "
        "commit, as you; the whole network saved together may earn a fleet snapshot."), [
        lanes(20, 464),
        band(20, 70, "The plan · stored records only"),
        t(14, 54, "Inventory, startup check, reachability,", "sm"),
        t(14, 67, "holds. Nothing is sent.", "sm"),
        band(96, 66, "Confirm"),
        person(14, 118, 186, 30, "You confirm its hash"),
        band(168, 296, "The run · a job, each device held"),
        device(262, 190, 118, 170, "The device", "six at once", top=True),
        *rows([
            (220, "send", 1, "Save", "running to startup"),
            (262, "read", 2, "Read startup back", "every account line"),
            (304, "read", 3, "Read running", "the capture's own read"),
        ]),
        store(14, 330, 186, 36, "Persist row each", "where job health reads it"),
        repo(14, 380, 186, 46, "One commit", "Source: save, as you"), num(14, 386, 4),
        t(14, 448, "Not matched on read-back: saved, not recorded.", "sm"),
    ])


def seed():
    return svg(330, (
        "Seeding a device's first full intent. The committed saved config is parsed into intent, "
        "shown beside the intent committed now, and offered only when that is absent or only "
        "onboarding's bootstrap. You confirm a hash of the document and the saved config; at apply "
        "the saved config is parsed again, its secrets stored, and exactly that device's intent file "
        "is committed as you. Nothing is sent."), [
        lanes(20, 324),
        doc("golden", 14, 40, 186, 40, "Saved config", "committed"), num(14, 40, 1),
        _down(107, 82, 102),
        doc("intent", 14, 104, 186, 40, "Intent, parsed", "beside intent now"), num(14, 104, 2),
        person(14, 160, 186, 30, "You confirm its hash"), num(14, 160, 4),
        _down(107, 192, 212),
        repo(14, 214, 186, 46, "One commit", "host_vars/<device>, as you"),
        store(14, 272, 186, 34, "Secrets stored", "the credential store"),
        device(240, 60, 140, 44, "The device", "not contacted", off=True),
        nosend(310, 160, ("nothing is sent", "intent only")),
    ])


def decline_section():
    return svg(330, (
        "Declining a monitoring section on one device, with a reason. The preview is the "
        "intent change: one profile_exclude entry with the section, your reason, you and the "
        "time. You confirm its hash; at apply the device is held, the change computed again and "
        "refused if it moved, and exactly that device's intent file is committed as you. "
        "Coverage and the IP SLA page then read it as declined, never as a gap. Nothing is "
        "sent; Undo decline is the same with the entry removed."), [
        lanes(20, 324),
        doc("intent", 14, 40, 186, 40, "Intent now", "the section not in it"), num(14, 40, 1),
        _down(107, 82, 102),
        doc("intent", 14, 104, 186, 40, "Intent, declined", "+ section, reason, by, at"),
        num(14, 104, 2),
        person(14, 160, 186, 30, "You confirm its hash"), num(14, 160, 3),
        _down(107, 192, 212),
        repo(14, 214, 186, 46, "One commit", "host_vars/<device>, as you"), num(14, 214, 4),
        store(14, 272, 186, 34, "Coverage, IP SLA", "read it as declined"),
        device(240, 60, 140, 44, "The device", "not contacted", off=True),
        nosend(310, 160, ("nothing is sent", "intent only")),
    ])


def adopt():
    return svg(540, (
        "Adopting a device the tool did not build. The preview reads the device with the "
        "supplied login, which is held in memory and never written, and shows every refusal, "
        "what a save would make permanent and what NetBox would import. The apply holds the "
        "device: it adds the tool's own account and proves it on a fresh login, sends the "
        "monitoring profile, saves, commits the first saved config, records what already existed in "
        "NetBox as adopted, and adds the device to the inventory last. No screen starts it "
        "yet."), [
        lanes(20, 534),
        band(20, 150, "Preview · the supplied login, in memory"),
        device(262, 44, 118, 116, "The device", "", top=True),
        *rows([
            (76, "read", 2, "Read the device", "supplied login"),
            (116, None, None, "Refusals, all at once", "accounts, AAA, names"),
        ]),
        t(14, 152, "The supplied credential is never written.", "sm"),
        band(176, 294, "The apply · holding the device"),
        device(262, 198, 118, 150, "The device", "", top=True),
        *rows([
            (222, "send", 2, "The tool's account", "proven on a fresh login"),
            (262, "send", 4, "Monitoring profile", "read back"),
            (302, "send", 5, "Save", "startup read back"),
        ]),
        doc("golden", 14, 360, 120, 40, "First saved config", "Source: adopt"), num(14, 360, 6),
        svc(142, 362, 110, 36, "NetBox", "adopted"), num(142, 362, 7),
        store(260, 362, 120, 36, "Inventory", "last"), num(260, 362, 8),
        t(14, 430, "A stopped run resumes on the tool's own", "sm"),
        t(14, 443, "record; no second account.", "sm"),
        band(476, 58, "Today"),
        t(14, 506, "No screen or route starts it yet; onboard instead.", "sm"),
    ])


def retire():
    return svg(640, (
        "Retiring a device: the whole exit, sending nothing to it, and leaving nothing a new "
        "device of the same name inherits. The preview checks the break-glass export holds its "
        "current credential. The apply masks credentials NetBox holds in its context where the "
        "tool wrote them, clears the credential overrides and the staged credential, removes "
        "its Kea reservations, commits the exit as you (intent, saved config and template override), "
        "archives its saved config tags and rollback block, withdraws its queued items, policy "
        "memberships and Topology entries, removes its heartbeat rule, removes its legacy file "
        "only if its content survives, forgets the SSH host key kept for its address, sets its "
        "NetBox record to Decommissioning and renames it, and deletes its inventory "
        "row last. NetBox keeps the record and history is kept."), [
        lanes(20, 634),
        band(20, 70, "Preview"),
        store(14, 40, 186, 36, "Break-glass export", "holds the current credential?"),
        device(240, 36, 140, 40, "The device", "never contacted", off=True),
        band(96, 472, "The apply · in order"),
        svc(14, 118, 186, 34, "NetBox context", "credentials masked"), num(14, 118, 1),
        store(14, 162, 186, 34, "Credentials", "overrides, staged: cleared"), num(14, 162, 2),
        svc(14, 206, 186, 34, "Kea reservations", "removed, recorded"), num(14, 206, 3),
        repo(14, 250, 186, 44, "One commit", "the exit, as you"), num(14, 256, 4),
        store(14, 304, 186, 34, "Saved config tags, block", "archived, kept"), num(14, 304, 5),
        store(14, 348, 186, 34, "Queue, policies, map", "withdrawn, recorded"), num(14, 348, 6),
        store(14, 392, 186, 34, "Heartbeat rule", "removed; host step installs"),
        num(14, 392, 7),
        store(14, 436, 186, 34, "Legacy file, SSH key", "removed, forgotten"), num(14, 436, 8),
        svc(14, 480, 186, 34, "NetBox record", "Decommissioning, renamed"), num(14, 480, 9),
        store(14, 524, 186, 34, "Inventory row", "deleted last"), num(14, 524, 10),
        nosend(310, 330, ("nothing is sent", "to the device")),
        band(574, 60, "Kept, by design"),
        t(14, 604, "NetBox's record, history,", "sm"),
        t(14, 617, "archived tags: each named in the commit.", "sm"),
    ])


def monitoring_templates():
    return svg(520, (
        "Applying the network's monitoring profile. Coverage reads each device's committed "
        "saved config and marks what it is configured for. You tick devices; the preview plans each "
        "from its stored saved config and the profile, sending only the profile's lines, and you "
        "set the rollout order and confirm. The apply runs one device after another in that "
        "order, each through the deploy's ten stages, and records the saved configs in one commit and "
        "a receipt per device."), [
        lanes(20, 514),
        band(20, 130, "Coverage · stored records only"),
        doc("box", 14, 44, 90, 40, "Profile", "committed"),
        doc("golden", 110, 44, 90, 40, "Saved configs", "committed"),
        t(14, 112, "Each cell: configured, not, or not", "sm"),
        t(14, 125, "reporting.", "sm"),
        device(240, 50, 140, 40, "Devices", "not contacted", off=True),
        band(156, 120, "Preview and confirm"),
        doc("box", 14, 178, 186, 40, "Program per device", "the profile's lines only"), num(14, 178, 1),
        person(14, 228, 186, 30, "You set the order, confirm"), num(14, 228, 2),
        nosend(310, 216, ()),
        band(282, 182, "The run · one device after another"),
        device(262, 304, 118, 140, "The device", "each, in order", top=True),
        *rows([
            (336, "read", 3, "Read before", "the snapshot"),
            (372, "send", 4, "Send the profile lines", "merge-only"),
            (408, "read", 5, "Read after, verify", "quick or full"),
        ]),
        store(14, 474, 186, 34, "Saved configs and receipts", "one commit, a receipt each"),
        t(214, 494, "A failing device stops the batch.", "sm"),
    ])


def update():
    return svg(540, (
        "Updating the app. The preview is the stored comparison with the pushed tip: the "
        "commits between, CI's verdict and the host steps. You confirm; the app writes a "
        "request file and nothing else. A root-owned updater, started by a systemd path unit, "
        "validates it, re-checks CI itself, moves the checkout as the service user, restarts "
        "the app and waits for the new commit to answer; if it does not within 120 seconds it "
        "rolls back. No device is involved."), [
        lanes(20, 534, left="THE APP", right="THE HOST, AS ROOT"),
        band(20, 120, "Preview and confirm"),
        doc("box", 14, 44, 186, 40, "Stored comparison", "commits, CI, host steps"),
        person(14, 96, 186, 30, "You confirm its hash"),
        band(146, 72, "The request"),
        store(14, 166, 186, 36, "Request file", "the app writes only this"), num(14, 166, 1),
        svc(240, 166, 140, 36, "Path unit", "starts the updater"), num(240, 166, 2),
        arrow("rec", 202, 184, 238, 184),
        band(224, 250, "The updater"),
        *[x for i, (y, w1, w2) in enumerate([
            (250, "Checkout clean, fetch", "as the service user"),
            (290, "CI, again", "its own copy of the gate"),
            (330, "Move and restart", "systemctl, as root"),
            (370, "Wait: the new commit", "/health, 120 s"),
            (410, "Running, or rolled back", "recorded"),
        ]) for x in (num(232, y - 4, i + 3), t(246, y, w1, "tb"), t(246, y + 12, w2, "sm"))],
        t(14, 290, "The page waits on /health,", "sm"), t(14, 303, "never on a timer.", "sm"),
        band(480, 54, "Never"),
        t(14, 508, "No device is contacted by an update.", "sm"),
    ])


def edit_intent():
    return svg(440, (
        "Editing a device's intent. The editor opens the document committed at HEAD and the "
        "blob it was read from. As you type, the document is checked (its line and column on "
        "an error) and rendered through the device's template beside what is committed and the "
        "device's saved config, naming each line the parser does not model and whether it is "
        "acknowledged. You commit with a reason; the commit is refused, naming both versions, "
        "if the intent moved since you opened it. Nothing is sent to the device: a deploy does "
        "that."), [
        lanes(20, 434),
        repo(14, 40, 186, 40, "Intent at HEAD", "the blob you opened"), num(14, 40, 1),
        _down(107, 82, 102),
        doc("intent", 14, 104, 186, 40, "Your edit", "checked as you type"), num(14, 104, 2),
        doc("box", 14, 156, 186, 40, "Both diffs", "the render, what a deploy sends"),
        doc("box", 14, 208, 186, 34, "Unmodelled lines", "ticked: acknowledged"), num(14, 208, 3),
        person(14, 256, 186, 30, "You commit, with a reason"), num(14, 256, 4),
        _down(107, 288, 308),
        repo(14, 310, 186, 40, "One commit", "host_vars/<device>, as you"),
        t(14, 372, "Intent moved since you opened it: nothing", "sm"), num(14, 362, 5),
        t(14, 385, "is written; both changes are shown.", "sm"),
        device(240, 60, 140, 44, "The device", "not contacted", off=True),
        nosend(310, 200, ("nothing is sent", "a deploy does that")),
    ])


def approve_template():
    return svg(440, (
        "Approving a template. Every bound device's captured configuration is parsed, rendered "
        "back through the template and compared line by line, and the lines the parser does "
        "not model are judged against the acknowledgement in the device's committed intent. "
        "At least one device must reproduce exactly. You confirm, bound to the template's "
        "fingerprint and the check you read; the approval is recorded as you with each device's "
        "result, and committed. A revocation records its reason the same way. No device is "
        "contacted."), [
        lanes(20, 434),
        repo(14, 40, 186, 40, "Each bound device", "its saved config, its intent"), num(14, 40, 1),
        _down(107, 82, 102),
        doc("box", 14, 104, 186, 40, "Parsed, rendered back", "compared line by line"),
        doc("box", 14, 156, 186, 34, "Every failing line", "and each acknowledgement"),
        person(14, 204, 186, 30, "You approve, as you"), num(14, 204, 2),
        _down(107, 236, 256),
        repo(14, 258, 186, 40, "One commit", "the approvals record"), num(14, 258, 3),
        t(14, 322, "Revoke…: your reason, recorded", "sm"), num(14, 312, 4),
        t(14, 335, "and committed the same way.", "sm"),
        device(240, 60, 140, 44, "The devices", "not contacted", off=True),
        nosend(310, 200, ("nothing is sent", "a deploy does that")),
    ])


def bring_template():
    return svg(440, (
        "Bringing in a shipped template. The network's copy is compared with the shipped file, "
        "and offered only when it is an older shipped version, unedited, so nothing local is "
        "lost. Every device bound to a template that imports it is rendered through the library "
        "as it is and with the shipped file in its place, and what each device's render gains "
        "and loses is shown. You confirm, bound to both files; the shipped file is written, "
        "every approval over it is revoked, and both are committed as you. Approve each "
        "template again before a deploy renders through it. No device is contacted."), [
        lanes(20, 434),
        repo(14, 40, 186, 40, "The network's copy", "against the shipped file"), num(14, 40, 1),
        _down(107, 82, 102),
        doc("box", 14, 104, 186, 40, "Every bound device", "rendered both ways"), num(14, 104, 2),
        person(14, 160, 186, 30, "You confirm, as you"), num(14, 160, 3),
        _down(107, 192, 212),
        repo(14, 214, 186, 40, "One commit", "the file, approvals revoked"), num(14, 214, 4),
        t(14, 284, "Approve… on each template's row,", "sm"),
        t(14, 297, "then Coverage and Apply send it.", "sm"),
        device(240, 60, 140, 44, "The devices", "not contacted", off=True),
        nosend(310, 200, ("nothing is sent", "Apply does that")),
    ])


def edit_template():
    return svg(440, (
        "Editing a template. The editor opens the template committed at HEAD and the blob it was "
        "read from. As you type it is checked: its syntax, then your edit rendered for every "
        "device it governs, in a copy of the library outside the repository, against that "
        "device's committed saved config, each failing line named. You commit with a reason, as you; "
        "a template moved since you opened it is refused naming both versions. The commit "
        "revokes every approval over the template, said before you commit. No device is "
        "contacted."), [
        lanes(20, 434),
        repo(14, 40, 186, 40, "The committed template", "and its blob"), num(14, 40, 1),
        _down(107, 82, 102),
        doc("box", 14, 104, 186, 40, "Your edit, checked", "each device's saved config"), num(14, 104, 2),
        person(14, 160, 186, 30, "You commit, as you"), num(14, 160, 3),
        _down(107, 192, 212),
        repo(14, 214, 186, 40, "One commit", "the template, approvals revoked"), num(14, 214, 4),
        t(14, 284, "Moved since you opened it:", "sm"),
        t(14, 297, "refused, both versions named.", "sm"),
        device(240, 60, 140, 44, "The devices", "not contacted", off=True),
        nosend(310, 200, ("nothing is sent", "a deploy does that")),
    ])


def reload():
    return svg(470, (
        "Reloading a device. The preview reads it (running and startup configurations, its "
        "image and boot variable), shows what else Mercury loses reach to, and judges five "
        "gates: it boots what it runs, its saved config and intent, startup carries Mercury's "
        "credential, the image exists, nothing holds it. You confirm with a reason. The run reads it again "
        "and sends nothing if it moved, declares the planned-restart window before anything "
        "is sent, reloads, waits for SSH within the bound, verifies it runs what it ran, and "
        "records the run. A reload cannot be undone."), [
        lanes(20, 464),
        doc("box", 14, 40, 186, 40, "The preview reads it", "five gates, by name"), num(14, 40, 1),
        person(14, 96, 186, 30, "You confirm, with a reason"), num(14, 96, 2),
        _down(107, 128, 148),
        band(150, 300, "The run · a job, the device held"),
        device(262, 172, 118, 150, "The device", "restarts", top=True),
        *rows([
            (174, "read", 3, "Read again", "moved: nothing sent"),
            (210, None, 4, "Window declared", "before anything is sent"),
            (246, "send", 5, "Reload", "the session drops"),
            (282, "read", 6, "Back, verified", "runs what it ran"),
        ]),
        repo(14, 330, 186, 40, "The reload's record", "and its restart, in History"),
        num(14, 330, 7),
        t(14, 400, "Not back within the bound:", "sm"),
        t(14, 413, "its emergency access backup, the console.", "sm"),
    ])


def restore_intent():
    return svg(470, (
        "Restoring a device to its intent. The preview reads it (its running configuration, "
        "file systems, archive and live addresses), renders its intent's file and shows what "
        "the replace removes and gives, with its checks. You confirm with a reason. The run "
        "holds the device, reads it again and sends nothing if it moved, writes the rollback "
        "file on the device, has the device fetch the file from Mercury, replaces its "
        "configuration on its own timer, reads it on a new session and confirms at intent, "
        "or rolls back by replacing the rollback file, then records the receipt and a new "
        "saved config."), [
        lanes(20, 464),
        doc("box", 14, 40, 186, 40, "The preview reads it", "the difference, the checks"),
        num(14, 40, 1),
        person(14, 96, 186, 30, "You confirm, with a reason"), num(14, 96, 2),
        _down(107, 128, 148),
        band(150, 300, "The run · a job, the device held"),
        device(262, 172, 118, 150, "The device", "replaced", top=True),
        *rows([
            (174, "send", 3, "Rollback file", "running, copied on it"),
            (210, "read", 4, "Fetch the file", "from Mercury, its size checked"),
            (246, "send", 5, "Replace", "on its own timer"),
            (282, "read", 6, "Verify", "a new session: at intent"),
        ]),
        repo(14, 330, 186, 40, "The receipt", "and a new saved config"),
        num(14, 330, 7),
        t(14, 400, "Not at intent: the rollback file", "sm"),
        t(14, 413, "replaced back, read against before.", "sm"),
    ])


def keep_device():
    return svg(440, (
        "Keeping a device as it runs. The preview parses its saved config through its "
        "platform's parser and merges it into its committed intent, keeping what a saved "
        "configuration cannot show and what the parser does not model, and leaving what it "
        "inherits inherited; each secret is compared in memory with the value Mercury holds. "
        "It shows the Intent editor's two diffs and its checks. You confirm with a reason; the "
        "device is held, the merge is made again, and nothing is written if anything moved. "
        "One commit records it as you. Nothing is sent to the device."), [
        lanes(20, 434),
        repo(14, 40, 186, 40, "Its saved config", "parsed by its platform's parser"),
        num(14, 40, 1),
        _down(107, 82, 102),
        doc("intent", 14, 104, 186, 40, "Merged into intent", "kept: what it cannot show"),
        num(14, 104, 2),
        doc("box", 14, 156, 186, 40, "Both diffs, the checks", "secrets compared in memory"),
        person(14, 210, 186, 30, "You confirm, with a reason"), num(14, 210, 3),
        _down(107, 242, 262),
        repo(14, 264, 186, 40, "One commit", "host_vars/<device>, as you"), num(14, 264, 4),
        t(14, 326, "Moved since the preview: nothing", "sm"), num(14, 316, 5),
        t(14, 339, "is written; the part that moved is named.", "sm"),
        device(240, 60, 140, 44, "The device", "not contacted", off=True),
        nosend(310, 200, ("nothing is sent", "intent follows it")),
    ])


def rekey():
    return svg(470, (
        "Accepting a device's new host key. Every session compares the SSH host key the device presents with "
        "the one Mercury holds, before any credential is sent: the first contact keeps it, a "
        "different key is refused naming both. The preview reads the key the device "
        "presents now with no credential and shows it beside the held one, with any restart "
        "recorded since. You confirm both keys. The apply holds the device, reads the key "
        "again and keeps nothing if it moved, replaces the held key, reads the record back, "
        "and keeps the old key in the record's history."), [
        lanes(20, 464),
        band(20, 116, "Every session"),
        device(262, 40, 118, 80, "The device", "presents its key", top=True),
        *rows([(76, "read", None, "Its key, compared", "before any credential")]),
        t(36, 108, "Different: refused, nothing sent", "sm"),
        doc("box", 14, 150, 186, 40, "The preview reads it", "the key now, no credential"),
        num(14, 150, 1),
        person(14, 204, 186, 30, "You confirm both keys"), num(14, 204, 2),
        _down(107, 236, 256),
        band(258, 200, "The apply · the device held"),
        device(262, 280, 118, 60, "The device", "", top=True),
        *rows([(314, "read", 3, "Read again", "moved: nothing kept")]),
        store(14, 344, 186, 40, "The held key replaced", "if it is still the one shown"),
        num(14, 344, 4),
        store(14, 398, 186, 40, "Read back, recorded", "the old key in its history"),
        num(14, 398, 5),
    ])


def fault_drill():
    return svg(470, (
        "Declaring a fault drill. Before you inject a fault, you declare it on one device: the "
        "fault in words, at most 15 minutes, as you. It is refused when the device already has "
        "an incident open or a drill open, and nothing is sent, silenced or held. An incident "
        "that opens on the device before the drill ends is tagged a fault drill in the write "
        "that opens it. Self-healing then treats it as a real fault: every guard, the verify "
        "and the rollback, except the per-device rate and the same change healed twice; its "
        "heal is counted as a drill's, never in the real figures."), [
        lanes(20, 464),
        band(20, 196, "Before the fault · nothing sent"),
        person(14, 44, 186, 30, "You declare it, before"), num(14, 44, 1),
        doc("box", 14, 88, 186, 40, "Checked", "an open incident or drill: refused"),
        num(14, 88, 2),
        store(14, 142, 186, 40, "The declaration", "recorded, at most 15 min"), num(14, 142, 3),
        device(240, 60, 140, 48, "The device", "not contacted", off=True),
        nosend(310, 150, ("nothing is sent,", "silenced or held")),
        band(226, 238, "The fault · inside the drill"),
        device(262, 250, 118, 60, "The device", "you inject the fault", top=True),
        *rows([(284, "read", None, "The incident opens", "tagged a drill, same write")]),
        doc("box", 14, 320, 186, 46, "Every guard but 9 and 11", "the verify, the rollback"),
        _down(107, 296, 318),
        store(14, 382, 186, 40, "The heal, recorded", "counted as a drill's"),
        _down(107, 366, 380),
        t(14, 444, "After the drill ends, an incident is real.", "sm"),
    ])


def planned_restart():
    return svg(400, (
        "Declaring a planned restart. Before a restart Mercury does not make, you declare a "
        "window on one device: how long, why, and whether it comes back with new SSH host "
        "keys. Mercury finds the far end of each of its links from committed intent, refuses a "
        "far end tagged hands-off and a window over a restart already seen, sets a Grafana "
        "silence and records the window. Nothing is sent to the device. Inside the window its "
        "restart, its lost reads and its alerts read as planned; ending it early stops that."), [
        lanes(20, 394),
        band(20, 196, "Before the restart · nothing sent"),
        person(14, 44, 186, 30, "You declare it, before"), num(14, 44, 1),
        doc("box", 14, 88, 186, 40, "Its links' far ends", "from committed intent"),
        num(14, 88, 2),
        doc("box", 14, 142, 186, 40, "Checked", "hands-off, a restart seen: refused"),
        num(14, 142, 3),
        device(240, 60, 140, 48, "The device", "not contacted", off=True),
        nosend(310, 150, ("nothing is sent", "to the device")),
        band(226, 238, "The window"),
        store(14, 250, 186, 40, "The window, recorded", "with its Grafana silence"),
        num(14, 250, 4),
        device(262, 250, 118, 60, "The device", "you restart it", top=True),
        doc("box", 14, 310, 186, 40, "Read as planned", "its restart, reads, alerts"),
        _down(107, 290, 308),
        t(14, 372, "Ended early, it covers no later restart.", "sm"),
    ])


def set_secret_value():
    return svg(400, (
        "Setting a secret reference's value, write-only. You type the value twice with a "
        "reason. It is checked: the two match, one token a device's CLI accepts, the reference "
        "named in the device's committed intent and not the account Mercury signs in with; "
        "any failure stores nothing. The value is stored encrypted for this device, never "
        "shown again, and the set is committed with who, when and the reason, never the value. "
        "Nothing is sent to the device now: the next deploy sends it, and once that deploy "
        "verifies, the device's own form of the value replaces what you typed."), [
        lanes(20, 394),
        person(14, 40, 186, 30, "You type it twice, a reason"), num(14, 40, 1),
        doc("box", 14, 86, 186, 40, "The checks, by name", "a failure: nothing stored"),
        num(14, 86, 2),
        store(14, 142, 186, 40, "Stored, encrypted", "this device and reference"), num(14, 142, 3),
        repo(14, 198, 186, 46, "One commit", "who, when, why; never the value"), num(14, 198, 4),
        t(262, 60, "Nothing sent now", "sm"),
        band(264, 120, "Later · the next deploy"),
        device(262, 286, 118, 80, "The device", "stores its own form", top=True),
        *rows([(318, "send", 5, "The deploy sends it", "verified")]),
        store(14, 330, 186, 40, "Its own form kept", "in place of what you typed"), num(14, 330, 6),
    ])


def dhcp_reservation():
    return svg(470, (
        "Reserving an address. The preview asks Kea for its configuration and leases and reads "
        "Mercury's file for the subnet, and checks the address is inside the subnet, that no "
        "other reservation names the client or the address, and that no other client holds it. "
        "You confirm with a reason. The apply plans again and writes nothing if anything "
        "moved, tests the candidate file with Kea's own check, writes it, reloads Kea through "
        "its API, and reads every reservation back: exactly the change, or the previous file "
        "is put back. Then the change is committed with your reason."), [
        lanes(20, 464, right="KEA"),
        doc("box", 14, 40, 186, 40, "The preview asks Kea", "the checks, by name"), num(14, 40, 1),
        person(14, 96, 186, 30, "You confirm, with a reason"), num(14, 96, 2),
        _down(107, 128, 148),
        band(150, 300, "The apply · the subnet's file held"),
        store(262, 172, 118, 150, "Kea", "its subnet's file"),
        *rows([
            (174, "read", 3, "Plan again", "moved: nothing written"),
            (210, None, 4, "Kea's own check", "on a candidate copy"),
            (246, "send", 5, "Write, reload", "a failure: file put back"),
            (282, "read", 6, "Read back", "else the file put back"),
        ]),
        repo(14, 330, 186, 40, "One commit", "dhcp/reservations.yml, your reason"),
        num(14, 330, 7),
        t(14, 400, "A client keeps a lease it holds", "sm"),
        t(14, 413, "until it asks again.", "sm"),
    ])


def dhcp_subnet():
    return svg(470, (
        "Changing a subnet. The preview reads Mercury's subnet file and asks Kea for its "
        "configuration and leases, and checks the pool lies inside the subnet and overlaps no "
        "other subnet's pool, the gateway against intent's first-hop address, and which leases "
        "held now the change affects. You confirm with a reason. The apply plans again and "
        "writes nothing if anything moved, tests the candidate file with Kea's own check, "
        "writes it, reloads Kea through its API, and reads Kea's configuration back: exactly "
        "this subnet changed, or the previous file is put back. Then the change is committed "
        "with your reason."), [
        lanes(20, 464, right="KEA"),
        doc("box", 14, 40, 186, 40, "The preview asks Kea", "leases affected, the checks"),
        num(14, 40, 1),
        person(14, 96, 186, 30, "You confirm, with a reason"), num(14, 96, 2),
        _down(107, 128, 148),
        band(150, 300, "The apply · the subnet file held"),
        store(262, 172, 118, 150, "Kea", "Mercury's subnet file"),
        *rows([
            (174, "read", 3, "Plan again", "moved: nothing written"),
            (210, None, 4, "Kea's own check", "on a candidate copy"),
            (246, "send", 5, "Write, reload", "a failure: file put back"),
            (282, "read", 6, "Read back", "only this subnet moved"),
        ]),
        repo(14, 330, 186, 40, "One commit", "dhcp/subnets.yml, your reason"),
        num(14, 330, 7),
        t(14, 400, "A client left outside the pool keeps", "sm"),
        t(14, 413, "its address until its lease ends.", "sm"),
        t(14, 433, "A removal then releases the subnet's leases.", "sm"),
    ])


def dhcp_exclusion():
    return svg(470, (
        "Excluding addresses from a pool. The preview reads the committed record of the pool as "
        "set and its exclusions, asks Kea for its configuration and leases, and computes the "
        "pieces Kea is given. You confirm with a reason. The apply is the subnet's write: plan "
        "again, Kea's own check on a candidate, write, reload Kea, read back exactly this "
        "subnet's pools, or put the previous file back. Then the exclusions and the subnets "
        "are committed with your reason."), [
        lanes(20, 464, right="KEA"),
        doc("box", 14, 40, 186, 40, "The preview: the pieces", "leases on them, the checks"),
        num(14, 40, 1),
        person(14, 96, 186, 30, "You confirm, with a reason"), num(14, 96, 2),
        _down(107, 128, 148),
        band(150, 300, "The subnet's write · its file held"),
        store(262, 172, 118, 150, "Kea", "Mercury's subnet file"),
        *rows([
            (174, "read", 3, "Plan again", "moved: nothing written"),
            (210, None, 4, "Kea's own check", "on a candidate copy"),
            (246, "send", 5, "Write, reload", "a failure: file put back"),
            (282, "read", 6, "Read back", "only this subnet's pools"),
        ]),
        repo(14, 330, 186, 40, "One commit", "dhcp/exclusions.yml, your reason"),
        num(14, 330, 7),
        t(14, 400, "Kea is given the pieces of the range;", "sm"),
        t(14, 413, "you edit the range and the reason.", "sm"),
    ])


def dhcp_lease_release():
    return svg(470, (
        "Releasing one Kea lease. The preview asks Kea for its leases and its "
        "configuration and names the lease, its client and whether the address is reserved. You "
        "confirm with a reason. The apply reads Kea's leases again and compares the hash, sends "
        "lease4-del or lease6-del for that address alone through Kea's control agent, and reads "
        "the leases back. Then the release is committed with your reason. Retire and Abandon run "
        "the same release for the leases a device leaves."), [
        lanes(20, 464, right="KEA"),
        doc("box", 14, 40, 186, 40, "The preview: the lease", "its client, reserved or not"),
        num(14, 40, 1),
        person(14, 96, 186, 30, "You confirm, with a reason"), num(14, 96, 2),
        _down(107, 128, 148),
        band(150, 300, "The release · this address alone"),
        store(262, 172, 118, 150, "Kea", "its leases"),
        *rows([
            (174, "read", 3, "Plan again", "moved: nothing released"),
            (228, "send", 4, "Release", "lease4-del or lease6-del"),
            (282, "read", 5, "Read back", "no lease for this client"),
        ]),
        repo(14, 330, 186, 40, "One commit", "dhcp/released-leases.yml"),
        num(14, 330, 6),
        t(14, 400, "Kea keeps no copy of a deleted lease;", "sm"),
        t(14, 413, "the record is the commit.", "sm"),
    ])


def show_commands():
    return svg(470, (
        "Show commands, and Ask the device its one-device form. Every command is checked "
        "against Tier 1 of the command policy before any device is asked; a refused run asks "
        "none and is recorded. Then each device is read on its own session, several at once up to the "
        "network's limit; a read takes no hold, so a device an operation holds is read beside it. Each answer "
        "is masked, as a saved config is, and kept up to the network's cap, saying when it was cut. "
        "The run is recorded: who, when, the commands, each device's outcome. No device's "
        "configuration is changed."), [
        lanes(20, 464),
        doc("box", 14, 40, 186, 36, "Tier 1's allowlist", "every command, whole"), num(14, 40, 1),
        t(14, 92, "refused: no device asked,", "sm"), t(14, 105, "the refusal recorded", "sm"),
        band(120, 190, "The run · a job, no device held"),
        device(262, 144, 118, 150, "The device", "several at once", top=True),
        *rows([
            (164, "read", 2, "Read, never held", "held elsewhere: read beside"),
            (200, None, 3, "Masked", "as a saved config is"),
            (236, None, 4, "Capped", "a cut answer says so"),
        ]),
        store(14, 330, 186, 40, "The run's record", "who, when, each outcome"), num(14, 330, 5),
        t(14, 394, "History shows it; answers move to", "sm"),
        t(14, 407, "the archive after the retention.", "sm"),
        t(14, 444, "No device's configuration is changed.", "sm"),
    ])


def logging_path():
    return svg(470, (
        "Test the logging path: the line is checked against Tier 1 of the command policy and a "
        "test is refused when Loki is not configured, before any device is asked; each "
        "device's logging trap level is read from its saved config, and each device is held and sent "
        "one line at the most severe level they all forward, send log <level> MERCURY-LOGTEST "
        "and the run's id, through the reads engine; Loki is asked every 2 seconds, once for the whole run, until each "
        "device's line arrives or 30 seconds pass after its send; the result is recorded with "
        "the run, and History shows it."), [
        lanes(20, 464),
        doc("box", 14, 40, 186, 36, "Tier 1, and Loki set", "checked first"), num(14, 40, 1),
        t(14, 92, "refused: no device asked", "sm"),
        band(110, 90, "The run · a job, devices held while sent"),
        device(262, 128, 118, 70, "The device", "one log line", top=True),
        *rows([(140, "read", 2, "Held, then sent", "at the level its trap forwards")]),
        store(14, 222, 186, 40, "Loki, every 2 s", "one question for the run"), num(14, 222, 3),
        t(14, 284, "received after N s, or", "sm"), t(14, 297, "not received within 30 s", "sm"),
        store(14, 330, 186, 40, "The run's record", "each device's result"), num(14, 330, 4),
        t(14, 394, "History shows it.", "sm"),
        t(14, 444, "No device's configuration is changed.", "sm"),
    ])


def reveal_log_line():
    return svg(450, (
        "Revealing a log line: a verified person gives a reason; the line is named by its Loki "
        "stream, its time and a digest of the masked line shown; it is read from Loki again, "
        "now; the reveal is recorded with who, when, which line and the reason, never the "
        "value; then the line is drawn unmasked under its row to that person, and History "
        "lists the record."), [
        lanes(20, 444, right="LOKI"),
        person(14, 34, 186, 28, "A verified person"), num(14, 34, 1),
        doc("box", 14, 74, 186, 36, "A reason", "three words or more"), num(14, 74, 2),
        doc("box", 14, 122, 186, 36, "The line named", "stream, time, digest shown"),
        num(14, 122, 3),
        svc(250, 170, 130, 36, "Loki", "asked now"),
        *rows([(194, "read", 4, "Read again", "the one line shown")], dev_x=250),
        store(14, 230, 186, 40, "The reveal record", "who, when, which, why"), num(14, 230, 5),
        t(14, 288, "never the line or its value;", "sm"),
        t(14, 301, "unrecorded, nothing is shown", "sm"),
        doc("box", 14, 320, 186, 40, "Your page", "the line unmasked, in place"),
        num(14, 320, 6),
        t(14, 384, "History's Timeline lists the record.", "sm"),
        t(14, 428, "No device is asked or changed.", "sm"),
    ])


def alert_evidence():
    return svg(470, (
        "An alert's evidence pack: the Grafana alerts reader stores an alert as firing; after "
        "that read, a pack is built once for each firing alert that has none; its device is "
        "resolved as Needs attention resolves it; History, the Intent check's state, the "
        "neighbours, the observed network around it, the health of every device within two "
        "hops, the log lines around the onset and what its one-hop neighbours logged and "
        "recorded then are read as of the alert's time, each "
        "section naming its source, when it was read and whether it could be; every string "
        "is masked, every "
        "section and piece given its own reference, and the pack hashed; it is kept in the "
        "evidence pack record, and Monitoring's Alerts tab draws it."), [
        lanes(20, 464, right="THE SOURCES"),
        svc(250, 36, 130, 36, "Grafana", "via its reader"),
        arrow("read", 248, 56, 202, 56),
        doc("box", 14, 40, 186, 36, "Firing, no pack yet", "after the alerts' read"),
        num(14, 40, 1),
        doc("box", 14, 92, 186, 36, "Its device", "as Needs attention finds it"),
        num(14, 92, 2),
        band(146, 120, "Each section · its source, its time"),
        svc(250, 168, 130, 30, "History, intent", "the repository"),
        svc(250, 214, 130, 30, "Prometheus, Loki", "as of the alert"),
        *rows([(186, "read", 3, "History, Intent state", "never a configuration line"),
               (232, "read", None, "Neighbours, network, health", "logs, neighbours' lines")],
              dev_x=250),
        doc("box", 14, 284, 186, 40, "Masked and hashed", "a reference for each piece"),
        num(14, 284, 4),
        store(14, 340, 186, 40, "The evidence pack record", "one per firing alert"),
        num(14, 340, 5),
        t(14, 402, "Monitoring › Alerts draws it.", "sm"),
        t(14, 444, "No device is asked or changed.", "sm"),
    ])


def alert_history():
    return svg(470, (
        "The alert history: after each read of Grafana's alerts, every transition it shows "
        "(pending, firing, resolved, no data, error), timed by Grafana, is recorded once in the "
        "alert history; Grafana's own state history is read in once by the backfill, the same "
        "transition never recorded twice; History groups them into past alerts by rule; Build "
        "evidence rebuilds a past alert's pack as of its time, each section marked captured, "
        "rebuilt or cannot be rebuilt, and keeps it frozen for Explain; past its network's "
        "retention a transition moves to the data lake."), [
        lanes(20, 464, right="THE SOURCES"),
        svc(250, 36, 130, 36, "Grafana", "its alerts, each read"),
        arrow("read", 248, 56, 202, 56),
        doc("box", 14, 40, 186, 36, "Each transition", "Grafana's time, once"),
        num(14, 40, 1),
        svc(250, 96, 130, 36, "State history", "read in once"),
        arrow("read", 248, 116, 202, 116),
        store(14, 100, 186, 36, "The alert history", "one line a transition"),
        num(14, 100, 2),
        doc("box", 14, 160, 186, 36, "History", "past alerts, by rule"),
        num(14, 160, 3),
        band(214, 110, "Build evidence · as of the alert's time"),
        svc(250, 242, 130, 30, "Repository", "at the commit then"),
        svc(250, 284, 130, 30, "Prometheus, Loki", "over its window"),
        *rows([(256, "read", 4, "Rebuilt, each marked", "or said it cannot be")],
              dev_x=250),
        store(14, 340, 186, 40, "The evidence pack record", "frozen for Explain"),
        num(14, 340, 5),
        t(14, 402, "Past its retention: the data lake.", "sm"),
        t(14, 444, "No device is asked or changed.", "sm"),
    ])


def ask_in_words():
    return svg(470, (
        "Ask in words: the question's words choose the metrics to offer, never the whole "
        "catalogue, and a question matching none stops there with nothing sent; one recorded, "
        "capped call through the AI gateway, the builder's vocabulary as its cached prefix and "
        "the question and the offered metrics as data, answers with the builder's choices; the "
        "builder reads them back as it reads a person's, a metric not offered refused and a "
        "device the network lacks left out; one time-limited count of the query's series tests "
        "it; the builder is drawn filled, and nothing runs until the person presses Ask."), [
        lanes(20, 464, right="THE SERVICES"),
        svc(250, 36, 130, 36, "Prometheus", "its metric names"),
        arrow("read", 248, 56, 202, 56),
        doc("box", 14, 40, 186, 36, "The metrics offered", "sharing the question's words"),
        num(14, 40, 1),
        t(14, 92, "none matched: nothing sent", "sm"),
        svc(250, 118, 130, 36, "The AI gateway", "capped, recorded"),
        arrow("send", 202, 136, 248, 136),
        doc("box", 14, 118, 186, 36, "The builder's choices", "a strict schema"),
        num(14, 118, 2),
        doc("box", 14, 186, 186, 40, "Read back", "by the builder's own checks"),
        num(14, 186, 3),
        t(14, 240, "a metric not offered: refused", "sm"),
        svc(250, 262, 130, 30, "Prometheus", "count, 10 s at most"),
        arrow("send", 202, 280, 248, 280),
        doc("box", 14, 262, 186, 36, "The test run", "how many series now"),
        num(14, 262, 4),
        doc("box", 14, 330, 186, 40, "The builder, filled", "the query shown"),
        num(14, 330, 5),
        t(14, 392, "You press Ask: then it runs.", "sm"),
        t(14, 444, "No device is asked or changed.", "sm"),
    ])


def intent_in_words():
    return svg(470, (
        "Change it in words: quoted text is held back as placeholders, and the device and the "
        "interfaces, VLANs and networks the sentence names are read by code, a sentence naming "
        "none or leaving a quote open stopping there with nothing sent; the names as people say "
        "them (G1/0, the host port, the uplink to edge1) are resolved by code against the "
        "device's intent and neighbours, several matches and alternatives asked about with "
        "controls that continue the draft, both ends of a link made one draft of both devices, "
        "and a change no operation makes refused, before any call; one recorded, "
        "capped call through the AI gateway carries only the resolved parts' current values and "
        "the keys a change may set, and answers with a patch; the patch is refused before any "
        "preview if it changes what the sentence did not name or misuses a placeholder, and the "
        "quoted text is put back; the intent editor previews it, its diff and what a deploy "
        "would send; nothing is written and no device is asked."),
        [
        lanes(20, 464, right="THE SERVICES"),
        doc("box", 14, 40, 186, 36, "The named parts", "quotes held, names read"),
        num(14, 40, 1),
        t(14, 92, "none named, a quote open: nothing sent", "sm"),
        doc("box", 14, 104, 186, 36, "Names resolved", "the host port: Gi1/0"),
        num(14, 104, 2),
        t(14, 156, "several, 40 or 41: asked, then on", "sm"),
        svc(250, 182, 130, 36, "The AI gateway", "capped, recorded"),
        arrow("send", 202, 200, 248, 200),
        doc("box", 14, 182, 186, 36, "A patch", "a strict schema"),
        num(14, 182, 3),
        doc("box", 14, 246, 186, 40, "Checked", "only what was named"),
        num(14, 246, 4),
        t(14, 300, "anything else: refused; quotes put back", "sm"),
        doc("box", 14, 318, 186, 40, "The editor's preview", "what a deploy would send"),
        num(14, 318, 5),
        t(14, 386, "Nothing is written.", "sm"),
        t(14, 444, "No device is asked or changed.", "sm"),
    ])


def path_trace():
    return svg(470, (
        "A path trace: From and To are checked before any device is asked; the first device is "
        "asked show ip cef for the destination through the reads engine, held while read and "
        "recorded; each next hop its answer names is followed to the device holding that "
        "address, which is read next, equal-cost next hops branching; a branch stops when the "
        "packet is delivered, dropped, not readable, in a loop, leaves the network, or reaches a "
        "bound; the trace is recorded with each read, and Topology draws it."), [
        lanes(20, 464),
        doc("box", 14, 40, 186, 36, "From and To", "checked first"), num(14, 40, 1),
        t(14, 92, "refused: no device asked", "sm"),
        band(110, 150, "The trace · a job, hop by hop"),
        device(262, 128, 118, 110, "Each hop", "show ip cef", top=True),
        *rows([(146, "read", 2, "Held, then read", "a step's devices together"),
               (196, None, 3, "Its next hops followed", "to the device holding each")]),
        doc("box", 14, 276, 186, 40, "Each branch ends", "delivered, dropped, not read"),
        num(14, 276, 4),
        t(14, 334, "a loop, leaves, or a bound", "sm"),
        store(14, 352, 186, 40, "The trace's record", "with each read"), num(14, 352, 5),
        t(14, 414, "Topology draws it; History shows the reads.", "sm"),
        t(14, 444, "No device's configuration is changed.", "sm"),
    ])


def sdn_trace():
    return svg(500, (
        "A flow-table trace: NetBox's names are read once from the network's committed NSOT "
        "export, for the hosts From offers and for an end given by name; the SDN reader's "
        "stored read is read once; each end is found among the hosts the controller lists, by "
        "address, by MAC or by its NetBox interface's MAC, or refused with nothing asked, and "
        "a destination that is only an address is followed too; the packet is built, ICMP "
        "echo or TCP or UDP to a port, in the addresses' family; it is walked through each "
        "switch's flow tables by OpenFlow 1.3.5's rules, switch to switch along the links "
        "the controller reports; each branch ends in one named outcome, and Topology draws "
        "the switches with their DPIDs and ports. "
        "Nothing is asked of the controller or any switch."), [
        lanes(20, 494, right="THE STORED READ"),
        doc("box", 14, 40, 186, 36, "NetBox's names", "the committed NSOT export"),
        num(14, 40, 1),
        t(14, 92, "the hosts to choose from", "sm"),
        store(262, 110, 118, 60, "The SDN reader", "tables, links, hosts"),
        *rows([(130, "read", 2, "Read once", "the stored value")]),
        doc("box", 14, 170, 186, 36, "Each end found", "the controller's hosts"), num(14, 170, 3),
        t(14, 222, "or an address only, followed", "sm"),
        doc("box", 14, 240, 186, 36, "The packet built", "ICMP, TCP or UDP"), num(14, 240, 4),
        band(292, 92, "The walk · OpenFlow 1.3.5"),
        *rows([(330, None, 5, "Switch by switch", "each table's flows, in order"),
               (360, None, None, "along the links", "the controller reports")]),
        doc("box", 14, 398, 186, 40, "Each branch ends", "delivered, dropped, cannot tell"),
        num(14, 398, 6),
        t(14, 456, "Topology draws each DPID and its ports.", "sm"),
        t(14, 484, "Nothing is asked of the controller or a switch.", "sm"),
    ])


def sdn_analyse():
    return svg(520, (
        "Analyse this network: Collect now runs a read job, never a page view, that reads every "
        "switch's flows, its port counters twice and its port descriptions, and the "
        "controller's links, through the controller's driver; the collection is kept as a "
        "snapshot under its own id, each fact with its evidence id, masked and sealed; Analyse "
        "sends that snapshot's facts and nothing else in one recorded, capped call through the "
        "AI gateway, while the topology and device state classes are allowed; the answer is "
        "parsed strictly and "
        "each finding's evidence held to the snapshot, a finding citing nothing it holds "
        "dropped and counted; each planted issue is marked found or missed by the evidence its "
        "findings cite. Nothing is sent to a switch."), [
        lanes(20, 514, right="THE CONTROLLER"),
        person(14, 40, 186, 30, "You press Collect now"), num(14, 40, 1),
        svc(250, 84, 130, 50, "Its REST API", "flows, ports, links"),
        *rows([(100, "read", None, "A read job", "the counters twice, 5 s apart"),
               (130, None, None, "one at a time", "bounded, announced")]),
        store(14, 160, 186, 40, "The snapshot", "its own id, masked, sealed"), num(14, 160, 2),
        t(14, 216, "kept, so it can be analysed again", "sm"),
        band(232, 128, "The call · a person's press"),
        svc(250, 262, 130, 36, "The AI gateway", "capped, recorded"),
        arrow("send", 202, 280, 248, 280),
        doc("box", 14, 262, 186, 36, "The snapshot's facts", "each with its evidence id"),
        num(14, 262, 3),
        t(14, 316, "no planted issue is sent", "sm"),
        t(14, 340, "either class off: nothing sent", "sm"),
        doc("box", 14, 376, 186, 40, "Checked in code", "every id held to the snapshot"),
        num(14, 376, 4),
        t(14, 432, "citing nothing it holds: dropped, counted", "sm"),
        doc("box", 14, 446, 186, 36, "Found or missed", "each planted issue"), num(14, 446, 5),
        t(14, 506, "Nothing is sent to a switch.", "sm"),
    ])


def history_export():
    return svg(510, (
        "History's Export: a person chooses the network and the whole days, in their own zone, "
        "at most 31, and "
        "a longer range is refused with nothing read; the call and cost log reads every AI "
        "call the ledger recorded in the range, one row each, with a total per day and per "
        "feature, the dollars the ledger's summed by day; the false-positive and failure log "
        "reads each network's SDN responses and flow operations, every analysis's planted-issue "
        "sheet, its record of evaluation runs (the false-positive runs, the analyst evaluations "
        "and the classification case recordings), the ledger's evaluation calls and the answers "
        "said wrong; every text is "
        "masked on the way out, and the file, CSV or JSON, opens with its range, network, when "
        "and who. Nothing is written."), [
        lanes(20, 504, right="THE RECORDS"),
        person(14, 40, 186, 30, "You choose network and days"), num(14, 40, 1),
        t(14, 88, "past 31 days: refused, nothing read", "sm"),
        store(250, 40, 130, 40, "The AI call ledger", "every call, its cost"),
        store(250, 150, 130, 40, "SDN records", "responses, operations"),
        store(250, 206, 130, 40, "The planted sheets", "every analysis"),
        store(250, 262, 130, 40, "Answers said wrong", "and each review"),
        store(250, 318, 130, 40, "Evaluation runs", "false positives, misses"),
        band(104, 70, "The call and cost log"),
        doc("box", 14, 128, 186, 36, "A row per call", "totals by day, feature"),
        num(14, 128, 2),
        arrow("read", 248, 60, 202, 146, via=(224, 120)),
        band(184, 180, "The failure log"),
        doc("box", 14, 208, 186, 40, "A row per failure", "with its record's link"),
        num(14, 208, 3),
        arrow("read", 248, 170, 202, 222),
        arrow("read", 248, 226, 202, 230),
        arrow("read", 248, 282, 202, 238),
        arrow("read", 248, 338, 202, 244, via=(224, 300)),
        t(14, 266, "dismissed, refused, rolled back,", "sm"),
        t(14, 280, "missed, said wrong", "sm"),
        doc("box", 14, 380, 186, 36, "Masked on the way out", "as History masks"),
        num(14, 380, 4),
        doc("box", 14, 432, 186, 40, "CSV or JSON", "range, network, when, who"),
        num(14, 432, 5),
        t(14, 496, "Nothing is written.", "sm"),
    ])


def sdn_analyse_tools():
    return svg(520, (
        "Analyse with the trace tool: the same kept snapshot as Analyse this network, its seal "
        "checked; a first recorded, capped call through the AI gateway with the snapshot's "
        "facts and the hosts a trace can take, which answers or asks for up to three reads; "
        "Mercury checks each read against the closed set and what the snapshot holds, and "
        "answers the allowed ones from the snapshot alone, the trace walking its flow tables, "
        "never a live read, each answer masked, cut and logged first; a second call with the "
        "reads, which cannot ask again, within the loop's total token cap; the final answer "
        "checked as the first analyst's; then compared with it on the same snapshot. Nothing "
        "is sent to a switch."), [
        lanes(20, 514, right="THE AI GATEWAY"),
        store(14, 40, 186, 40, "The kept snapshot", "its seal checked"), num(14, 40, 1),
        doc("box", 14, 100, 186, 36, "Pass 1", "the facts and the hosts"), num(14, 100, 2),
        svc(250, 100, 130, 36, "The AI gateway", "capped, recorded"),
        arrow("send", 202, 118, 248, 118),
        t(14, 152, "it answers, or asks for up to 3 reads", "sm"),
        doc("box", 14, 168, 186, 40, "Each read checked", "the closed set, the snapshot"),
        num(14, 168, 3),
        t(14, 224, "anything else refused, naming why", "sm"),
        doc("box", 14, 240, 186, 40, "Answered from the seal", "the trace walks its flows"),
        num(14, 240, 4),
        t(14, 296, "never a live read; masked, cut, logged", "sm"),
        band(312, 96, "Pass 2 · within the loop's total cap"),
        doc("box", 14, 340, 186, 36, "Pass 2", "the reads; it cannot ask again"), num(14, 340, 5),
        svc(250, 340, 130, 36, "The AI gateway", "capped, recorded"),
        arrow("send", 202, 358, 248, 358),
        doc("box", 14, 420, 186, 36, "Checked as the first", "every id held"), num(14, 420, 6),
        doc("box", 14, 466, 186, 36, "Compared", "found, missed, false positives"),
        num(14, 466, 7),
        t(14, 512, "Nothing is sent to a switch.", "sm"),
    ])


def diagnose():
    return svg(500, (
        "Diagnose: a person picks the runbook and its target from intent, and the card lists "
        "every read on each device before anything is asked; the plan is made again at the "
        "press and refused if it moved; each device is held for the diagnosis, one at a time "
        "per device, and read through the reads engine, read-only, its counters read twice; "
        "the logs of the last hour are read from Loki; what was read is compared with intent "
        "by the rule table, and the hypotheses are ranked; the diagnosis is recorded, and the "
        "card draws it. Nothing is changed on any device."), [
        lanes(20, 494),
        person(14, 40, 186, 30, "You pick the runbook and target"), num(14, 40, 1),
        doc("intent", 14, 84, 186, 36, "The plan, from intent", "every read, the worst case"),
        num(14, 84, 2),
        t(14, 136, "refused: nothing read", "sm"),
        band(150, 160, "The run · a job, each device held"),
        device(262, 170, 118, 124, "Each device", "reads only", top=True),
        *rows([(190, "read", 3, "Read, then read again", "10 s apart, its counters"),
               (240, None, 4, "Logs of the last hour", "Loki, configuration lines")]),
        t(14, 290, "a device another holds: skipped, named", "sm"),
        doc("box", 14, 326, 186, 40, "Compare with intent", "the rule table, ranked"),
        num(14, 326, 5),
        store(14, 384, 186, 40, "The diagnosis's record", "with each read"), num(14, 384, 6),
        t(14, 446, "The card draws it; its reads are its own.", "sm"),
        t(14, 474, "No device's configuration is changed.", "sm"),
    ])


def privileged():
    return svg(520, (
        "Run a privileged command: the plan refuses a command that is not offered or not yet "
        "measured, an interface the device's committed saved config does not hold, or the one "
        "carrying the address Mercury reaches it on, before anything is read; the preview reads "
        "the before-state through the reads engine, recorded; you confirm with a reason, bound "
        "to the plan; holding the device, the before-state is read again and kept, the command "
        "is sent once and only its measured prompt is answered; the after-state is read back "
        "and judged; the run is recorded, and History shows it. Rollback does not apply."), [
        lanes(20, 514),
        doc("box", 14, 40, 186, 36, "The plan", "offered, measured, its own"), num(14, 40, 1),
        t(14, 92, "refused: nothing read or sent", "sm"),
        doc("box", 14, 110, 186, 36, "The preview", "the before-state, read"), num(14, 110, 2),
        person(14, 160, 186, 30, "You confirm, with a reason"), num(14, 160, 3),
        band(206, 150, "The run · a job, the device held"),
        device(262, 226, 118, 120, "The device", "one command", top=True),
        *rows([
            (240, None, 4, "Before kept, then sent", "only its prompt answered"),
            (290, "read", 5, "Verified", "the measured rule"),
        ]),
        store(14, 380, 186, 40, "The run's record", "who, why, before, verdict"), num(14, 380, 6),
        t(14, 444, "History shows it.", "sm"),
        t(14, 470, "Rollback does not apply: what is cleared", "sm"),
        t(14, 483, "cannot be put back.", "sm"),
    ])


def telemetry_resubscribe():
    return svg(560, (
        "Re-subscribe a lost telemetry stream: the plan reads each subscription's receiver from "
        "the device's committed intent and refuses one whose removal is not measured; you tick "
        "the subscriptions and confirm with a reason, each bound to its hash and the selection "
        "to its own; holding the device, the run is recorded before anything is sent, then "
        "each receiver's state, the collector's sessions and the configuration are read; "
        "every ticked receiver is removed, one after the other, the read-back after each "
        "showing exactly the lines removed so far gone; ten seconds pass, once; each is added "
        "back, once more if it did not land, and the configuration must read as before; then "
        "for each subscription the device's receiver on a new connection, the stream's data "
        "in Prometheus and a new session on the collector are read for up to 290 seconds; a "
        "receiver that did not come back is said, with Re-add the receiver; the run is "
        "recorded with each subscription's own outcome, and History shows it. Nothing is "
        "saved to startup."), [
        lanes(20, 554),
        doc("box", 14, 40, 186, 36, "The plan", "intent's receiver, measured"), num(14, 40, 1),
        t(14, 92, "refused: nothing read or sent", "sm"),
        person(14, 104, 186, 30, "You tick and confirm, a reason"), num(14, 104, 2),
        band(150, 330, "The run · a job, the device held"),
        device(262, 170, 118, 300, "The device", "never saved", top=True),
        *rows([
            (176, None, 3, "Recorded first", "its own change is Mercury's"),
            (212, "read", 4, "Read before", "state, sessions, config"),
            (248, "send", 5, "Remove every ticked receiver", "each read back as gone"),
            (284, "clock", 6, "Wait 10 s, once", ""),
            (320, "send", 7, "Add each back", "once more if not landed"),
            (356, "read", 8, "Verify each, up to 290 s", "device, stream, collector"),
        ]),
        t(36, 396, "Not back: that receiver is removed,", "sm"),
        t(36, 409, "said, with Re-add the receiver.", "sm"),
        store(14, 490, 186, 40, "The run's record", "who, why, each check"), num(14, 490, 9),
        t(14, 546, "History shows it.", "sm"),
    ])


def errdisable_recover():
    return svg(560, (
        "Recover an err-disabled interface, a built-in command plan run on the deploy "
        "pipeline's engine: its parameters are validated against Mercury's model (the port in "
        "committed intent, an access port, never the management path) and its lines held to "
        "Mercury's rule for raw lines; you approve by the plan's hash; holding the device, the "
        "running configuration is read, then each precondition through the read engine (the "
        "port err-disabled by the cause now, no errdisable recovery for the cause, the cause "
        "cleared), else nothing is sent; then interface, shutdown and no shutdown, never "
        "saved; verify reads the port every 3 seconds until connected, up to 55, and no new "
        "err-disable 10 seconds later, then the port's configuration must equal the one "
        "before, line for line (the whole running configuration where the check cannot be "
        "scoped to the port); anything else is rolled back by the pipeline; the receipt and "
        "the run are recorded and the engineer told the offending MAC, the port, the time and "
        "the cause."), [
        lanes(20, 554),
        doc("box", 14, 40, 186, 36, "The plan", "model, rule for raw lines"), num(14, 40, 1),
        t(14, 92, "a shape not measured: refused", "sm"),
        person(14, 104, 186, 30, "You approve by its hash"), num(14, 104, 2),
        band(150, 330, "The run · the pipeline, the device held"),
        device(262, 170, 118, 300, "The switch", "never saved", top=True),
        *rows([
            (176, "read", 3, "Read before", "running configuration"),
            (212, "read", 4, "Preconditions", "err-disabled; cleared"),
            (248, "send", 5, "shutdown, no shutdown", "config mode, one port"),
            (284, "read", 6, "Connected within 55 s", "read every 3 s"),
            (320, "clock", 7, "Net zero", "the port's lines, unchanged"),
            (356, None, 8, "Roll back if not", "the pipeline's rollback"),
        ]),
        t(36, 396, "Not cleared: the port stays down,", "sm"),
        t(36, 409, "said and notified; nothing sent.", "sm"),
        store(14, 490, 186, 40, "The receipt and run", "MAC, port, time, cause"),
        num(14, 490, 9),
        t(14, 546, "History shows it; the engineer is told.", "sm"),
    ])


def telemetry_collector_close():
    """C3078: the re-subscribe with the collector step, the steps it adds before the removals."""
    return svg(470, (
        "Close the collector's stale session, then re-subscribe: Mercury's diagnosis has read "
        "both ends, the device's telemetry connection Disconnecting and the collector's session "
        "from it established and idle; the plan reads the collector's sessions on Mercury's "
        "host and the close helper's dry run names the one session it would close, closing "
        "nothing; you confirm by the selection's hash, which holds that session's two ends; "
        "holding the device, the run reads before, then the helper closes the session and "
        "reads it back gone, its code, exit code and words kept as the receipt; a close that "
        "did not happen stops the run with nothing sent to the device; the device's "
        "connections are read until the one that read Disconnecting is gone; then each "
        "receiver is removed and added back and the stream verified, as Re-subscribe does, "
        "and the run is recorded."), [
        lanes(20, 454, right="THE COLLECTOR · THE DEVICE"),
        doc("box", 14, 40, 186, 36, "The plan", "the dry run names one"), num(14, 40, 1),
        t(14, 92, "closes nothing; refused: none sent", "sm"),
        person(14, 104, 186, 30, "You confirm, by its hash"), num(14, 104, 2),
        band(150, 230, "The run · a job, the device held"),
        device(262, 170, 118, 200, "Collector, device", "the session closed", top=True),
        *rows([
            (182, "read", 3, "Read before", "connections, sessions"),
            (222, "send", 4, "Close the one session", "the helper reads it gone"),
            (262, "read", 5, "Until the connection goes", "every 5 s, at most 60 s"),
            (302, "send", 6, "Re-subscribe", "remove, wait, re-add"),
            (342, "read", 7, "Verify each, up to 290 s", "device, stream, collector"),
        ]),
        t(36, 396, "Not closed: the run stops,", "sm"),
        t(36, 409, "nothing sent to the device.", "sm"),
        store(14, 420, 186, 34, "The run's record", "the helper's receipt"), num(14, 420, 8),
    ])


def plans():
    """A plan of Mercury's operations, approved once (modules/plan_engine.py)."""
    return svg(430, (
        "A plan of operations, approved once: the toolbar assistant may propose one of "
        "Mercury's plans with its parameters, which Mercury holds to the plan's schema; the "
        "preview shows every step previewed by its own operation, and one hash for the whole "
        "plan; you approve it with a reason; Mercury previews it again and refuses a moved "
        "hash, then runs each step in order through its own apply, verify and record; the "
        "first step that does not pass stops the plan, the steps after it do not run, and "
        "nothing is retried; the plan's outcome is recorded beside each step's own."), [
        lanes(20, 414, right="EACH STEP'S OWN OPERATION"),
        doc("box", 14, 40, 186, 36, "The proposal", "a plan and its values"), num(14, 40, 1),
        t(14, 92, "held to the plan's schema", "sm"),
        doc("box", 14, 104, 186, 36, "The preview", "each step's own, one hash"), num(14, 104, 2),
        person(14, 156, 186, 30, "You approve, once, a reason"), num(14, 156, 3),
        band(200, 170, "The run · a job, as you"),
        device(262, 220, 118, 140, "Step 1, step 2…", "in order", top=True),
        *rows([
            (232, "read", 4, "Preview again", "a moved hash runs nothing"),
            (272, "send", 5, "Each step's own apply", "then its own verify"),
            (312, None, 6, "First failure stops", "later steps do not run"),
        ]),
        t(36, 350, "Nothing is retried.", "sm"),
        store(14, 380, 186, 34, "The plan's record", "each step's own"), num(14, 380, 7),
    ])


def heal_proposal():
    return svg(540, (
        "Approve a self-healing proposal: self-healing found a fix that needs a person and "
        "recorded it with its program and hash, sending nothing; its card on Needs attention "
        "says what happened, whether it needs you, the fix, what it affects, how Mercury checks "
        "it worked and what happens if you don't, the program one press away; you approve by "
        "the proposal's hash, a reason optional unless a line needs one, or decline with a "
        "reason, which sends nothing; approved, a job takes the proposal once and, holding "
        "the device as you, reads it again, recomputes the program and refuses if its hash moved, applies "
        "it through the deploy pipeline, then sends the measured reset and reads the "
        "adjacencies back; a failure before the reset puts the change back; the outcome is "
        "recorded and History shows it."), [
        lanes(20, 534),
        doc("box", 14, 40, 186, 36, "The proposal", "its program and hash"), num(14, 40, 1),
        t(14, 92, "recorded; nothing sent", "sm"),
        doc("box", 14, 110, 186, 36, "Its card", "what happened, the fix"), num(14, 110, 2),
        person(14, 160, 186, 30, "You approve, by its hash"), num(14, 160, 3),
        t(14, 206, "or decline: nothing is sent", "sm"),
        band(222, 150, "The heal · a job, as you, the device held"),
        device(262, 300, 118, 120, "The device", "the fix", top=True),
        *rows([
            (262, "read", 4, "Read again, hash compared", "a moved hash sends nothing"),
            (312, None, 5, "Applied as you", "the deploy's nine stages"),
            (352, None, 6, "The measured reset", "only its prompt answered"),
        ]),
        store(14, 400, 186, 40, "The outcome's record", "who, why, each step"), num(14, 400, 7),
        t(14, 464, "History shows it.", "sm"),
        t(14, 490, "Rollback: the change put back if a step", "sm"),
        t(14, 503, "fails before the reset; a reset", "sm"),
        t(14, 516, "cannot be undone.", "sm"),
    ])


def heal():
    return svg(600, (
        "Self-healing, one incident: a trigger (a log line, an alert, an adjacency, a drift "
        "record) opens an incident on a device; the detect pass reads the device, the same read "
        "as Check drift now, and one read settles it, with no grace period; the decision finds "
        "the approved state, the saved config where it matches intent, else committed intent, checks "
        "the guards in order and compares the device with it, classing each unit and its "
        "tier: in dry run it records what it would "
        "have done for a person to mark right or wrong; in Auto a Tier 1 fix is applied as the "
        "policy, holding the device, through the deploy's nine stages, verified and rolled back "
        "on failure; a Tier 2 fix waits for a person; anything else is can't fix. Every step is "
        "recorded in the step log and History, a healed device's saved config committed and read "
        "again, and the network's team is told."), [
        lanes(20, 594),
        doc("box", 14, 40, 186, 36, "A trigger", "a log line, an alert, a drift"),
        num(14, 40, 1),
        clock(186, 104), t(14, 108, "one read settles it: no grace period", "sm"),
        band(122, 120, "Detect · the device read, nothing sent"),
        device(262, 150, 118, 330, "The device", "what it runs", top=True),
        *rows([(166, "read", 2, "Read once, settled", "Check drift now's read")]),
        band(250, 112, "Decide · the guards in order"),
        doc("golden", 14, 278, 186, 36, "The approved state", "saved config at intent, else intent"),
        num(14, 278, 3),
        t(14, 336, "each unit classed, its tier; the program", "sm"),
        t(14, 349, "and its hash; a guard that applies stops it", "sm"),
        band(370, 120, "Act · Auto, Tier 1, as the policy"),
        *rows([(400, "send", 4, "Applied, the device held", "the deploy's nine stages"),
               (446, "read", 5, "Verified, symptom read again", "rolled back on failure")]),
        t(14, 476, "dry run: nothing sent; Tier 2: a person", "sm"),
        store(14, 502, 186, 40, "The step log", "each step, History"), num(14, 502, 6),
        doc("golden", 262, 502, 118, 40, "Its saved config", "committed, re-read"),
        arrow("rec", 202, 522, 260, 522),
        t(14, 566, "Then the network's team is told.", "sm"),
        t(14, 580, "Marked right or wrong in dry run.", "sm"),
    ])


def incident_timeline():
    return svg(424, (
        "An incident's timeline, each time from a record Mercury wrote while it happened: "
        "detected is the event's receive time, the incident's first trigger (a log line's "
        "receive time, an alert's start, an adjacency's loss, a drift check's run); decided is "
        "the heal decision's time, or the time a person approved the proposed fix; applied is "
        "the act's check of each unit at intent, the first step after its program was sent; "
        "verified is the act's record step, when its outcome is a passed verify. Time to "
        "repair is verified minus detected, in whole seconds, drawn only from a passed verify: "
        "an attempt whose verify failed reads applied, verify failed, and the incident needs a "
        "person. No time is read from a device's clock."), [
        lanes(20, 418),
        device(262, 40, 118, 250, "The device", "its clock never read", top=True),
        doc("box", 14, 40, 186, 36, "A trigger", "the event's receive time"), num(14, 40, 1),
        *rows([(104, "read", None, "Detected", "the first trigger's time")]),
        store(14, 126, 186, 36, "The decision", "its time, or the approval's"),
        num(14, 126, 2),
        *rows([(194, "send", 3, "Applied", "the intent check's step"),
               (238, "read", 4, "Verified", "the record step, verify passed")]),
        clock(22, 280), t(36, 284, "Time to repair", "tb"),
        t(36, 296, "verified − detected, in seconds", "sm"),
        t(14, 326, "A failed verify: applied, verify failed.", "sm"),
        t(14, 339, "Never fixed: the incident needs a person.", "sm"),
        store(14, 358, 186, 40, "The step log", "each step's own time"), num(14, 358, 5),
    ])


def fixit_troubleshoot():
    return svg(440, (
        "AI troubleshooting on an incident's page: an attempt is a catalogue operation's run "
        "on the incident's device, read from the operation's own record; a failed attempt "
        "stops the section, and nothing more runs until a person chooses. Troubleshoot with AI, "
        "or Retry with more information, asks the per-incident cap again at the press; then "
        "either Mercury's own diagnosis, with no AI, or one AI investigation the person's press "
        "asked for (at most two calls, its answer checked against what was sent) names a fix "
        "as one catalogue operation, checked against the incident, the heal guards and "
        "committed intent, and kept as one proposal line with the person's note; a proposal "
        "that repeats a failed attempt is flagged. The fix runs only through its operation's "
        "own card, previewed and confirmed by hash, and its run's record names the incident, "
        "the attempt and the proposal. Cancel and Hand over each record one line, and Hand "
        "over keeps a write-up and sends its link to the teams chosen. Nothing in the section "
        "reaches the device but the operation a person confirmed."), [
        lanes(20, 434),
        device(262, 40, 118, 250, "The device", "only through its operation", top=True),
        doc("box", 14, 40, 186, 36, "An attempt failed", "the run's own record"),
        num(14, 40, 1),
        t(14, 96, "Stopped: nothing more runs", "sm"),
        person(14, 108, 186, 30, "Retry with more information"), num(14, 108, 2),
        t(14, 156, "the cap asked again at the press", "sm"),
        store(14, 166, 186, 36, "Mercury's diagnosis or the AI", "names one catalogue operation"),
        num(14, 166, 3),
        t(14, 220, "checked: incident, guards, intent", "sm"),
        store(14, 230, 186, 36, "The incident's record", "one proposal line, flagged"),
        num(14, 230, 4),
        *rows([(296, "send", 5, "Its card, confirmed", "by hash, by a person")]),
        t(36, 322, "its run names the incident", "sm"),
        store(14, 340, 186, 36, "Cancel, Hand over", "one line each; nothing runs"),
        num(14, 340, 6),
        nosend(320, 340, ("no AI call, no run", "without a person's press")),
    ])


def notifications():
    return svg(470, (
        "A notification of a can't-fix: the notifier finds each new can't-fix recorded in the "
        "last ten minutes and not yet told, and takes it once under the store's lock; if the "
        "network's AI analysis is on it starts it as a background call and waits for it at "
        "most 60 seconds; it then sends the bottom line and the link first (the problem, its "
        "impact and the incident's own next action), then Mercury's facts, "
        "then the analysis or its state (pending, not run, couldn't analyse), to the network's "
        "team: an email through "
        "the relay and each webhook, signed; each attempt is a row in the delivery log, a "
        "failure tried three times and then raised under Needs attention; a pending analysis "
        "that arrives later is sent on the same thread. Nothing reaches a device."), [
        lanes(20, 464, right="THE TEAM"),
        store(14, 40, 186, 40, "A can't-fix", "recorded, not yet told"), num(14, 40, 1),
        t(14, 98, "taken once, under the store's lock", "sm"),
        doc("box", 14, 116, 186, 36, "The AI analysis", "a background call, if on"),
        num(14, 116, 2),
        clock(186, 170), t(14, 174, "waited for at most 60 s", "sm"),
        band(190, 130, "Send · the outcome first"),
        svc(262, 222, 118, 30, "Email", "through the relay"),
        svc(262, 272, 118, 30, "Webhook", "signed, HMAC-SHA256"),
        t(36, 232, "The outcome and the link,", "tb"),
        t(36, 246, "then Mercury's facts", "sm"),
        num(22, 228, 3),
        t(36, 300, "then the analysis or its state", "sm"),
        store(14, 336, 186, 40, "The delivery log", "each attempt, History"), num(14, 336, 4),
        t(14, 394, "a failure tried three times, then", "sm"),
        t(14, 407, "a Needs attention item", "sm"),
        t(14, 432, "A pending analysis follows", "sm"),
        t(14, 445, "on the same thread.", "sm"),
        nosend(320, 380, ("nothing reaches", "a device")),
    ])


def sdn_flows():
    return svg(520, (
        "A change to an SDN switch's flows, a person's or a response's: the plan reads the "
        "switch's flow table through its controller, checks OpenFlow 1.3's match "
        "prerequisites and refuses before any request exists, and renders the exact REST "
        "requests and the undo of each; you confirm, bound to their hash; holding the switch, "
        "the plan is made again and a moved hash sends nothing; each request is sent through "
        "the controller; Verify reads the table back, a meter's counters twice; a failed "
        "request or check rolls back what landed, newest first, and reads the table back; the "
        "run is recorded in the network's flow intent, and History shows it."), [
        lanes(20, 514, right="THE CONTROLLER"),
        doc("box", 14, 40, 186, 36, "The plan", "the table read; prerequisites"), num(14, 40, 1),
        t(14, 92, "refused: nothing sent", "sm"),
        doc("box", 14, 110, 186, 36, "Exactly these requests", "each with its undo"),
        num(14, 110, 2),
        person(14, 160, 186, 30, "You confirm, bound to their hash"), num(14, 160, 3),
        band(206, 150, "The apply · the switch held"),
        device(262, 226, 118, 140, "The controller", "and its switch", top=True),
        *rows([
            (240, None, 4, "Planned again", "a moved hash sends nothing"),
            (282, None, 5, "Each request sent", "exactly the rendered body"),
            (324, "read", 6, "Verified", "the table read back"),
        ]),
        t(14, 372, "A failure rolls back what landed.", "sm"),
        store(14, 390, 186, 40, "The flow intent", "the flows, the run"), num(14, 390, 7),
        t(14, 454, "History shows it.", "sm"),
        t(14, 480, "Traffic between hosts is yours to test.", "sm"),
    ])


def dhcp_steering():
    return svg(560, (
        "DHCP steering: the flows are compiled from the committed NSOT export alone (the DHCP "
        "server from its NetBox Service dhcp, its MAC and switch port; each end host's edge "
        "port; the paths between switches from the cables); each switch's table is read "
        "through the controller and one plan per switch renders every request and its REST "
        "body; you confirm, bound to their hash; the preview is made again and a moved hash "
        "sends nothing; each switch, the server's first, is held, sent its requests and read "
        "back; a failure rolls that switch back and puts back the switches already changed; "
        "each flow is recorded with its owner, feature:dhcp-unicast. DHCPv6 is not steered."), [
        lanes(20, 554, right="THE CONTROLLER"),
        repo(14, 40, 186, 40, "The NSOT export", "server, hosts, cables"), num(14, 40, 1),
        doc("box", 14, 92, 186, 36, "The compiled flows", "per edge port, per path"),
        num(14, 92, 2),
        device(262, 92, 118, 60, "Each switch", "its table read", top=True),
        arrow("read", 260, 118, 204, 118),
        doc("box", 14, 140, 186, 36, "One plan per switch", "every REST body; the hash"),
        num(14, 140, 3),
        person(14, 190, 186, 30, "You confirm, bound to their hash"), num(14, 190, 4),
        band(236, 170, "The apply · each switch held"),
        device(262, 256, 118, 140, "The controller", "and its switches", top=True),
        *rows([
            (270, None, 5, "Made again", "a moved hash sends nothing"),
            (312, None, 6, "Sent, server's switch first", "exactly the rendered body"),
            (354, "read", 7, "Verified", "each table read back"),
        ]),
        t(14, 402, "A failure puts back what landed.", "sm"),
        store(14, 420, 186, 40, "The flow intent", "each flow's owner, the run"),
        num(14, 420, 8),
        t(14, 484, "DHCPv6 is not steered: it floods.", "sm"),
        t(14, 508, "A lease from a host is yours to test.", "sm"),
    ])


def sdn_policy():
    return svg(560, (
        "A policy in words on SDN › Policies: quoted text is held back; every name is resolved "
        "in code against the committed NSOT export and the controller's learned hosts, a word "
        "naming several hosts asked back and an unknown one refused, with no call; one "
        "recorded, capped AI call returns a structured policy only; code checks it (names, "
        "impossible, contradictory within the request and against committed policies, the "
        "installed flows, the protected flows) before any flow is shown; it is compiled on the "
        "source's ingress switch and previewed by the flow-operation core; you confirm, bound "
        "to the requests' hash; every check runs again, the switch is held, each request is "
        "sent through the controller and the table read back, a failure rolled back; each flow "
        "is recorded as the policy, and later requests are checked against it."), [
        lanes(20, 554, right="THE CONTROLLER"),
        doc("box", 14, 40, 186, 36, "Names, in code", "NetBox and the controller"),
        num(14, 40, 1),
        t(14, 92, "asked or refused: no call", "sm"),
        doc("box", 14, 110, 186, 36, "One AI call", "a structured policy only"), num(14, 110, 2),
        doc("box", 14, 160, 186, 36, "Every check, in code", "before any flow is shown"),
        num(14, 160, 3),
        doc("box", 14, 210, 186, 36, "Compiled and previewed", "the requests and their hash"),
        num(14, 210, 4),
        person(14, 260, 186, 30, "You confirm, bound to the hash"), num(14, 260, 5),
        band(306, 150, "The apply · the switch held"),
        device(262, 382, 118, 140, "The controller", "and its switch", top=True),
        *rows([
            (330, None, 6, "Checked again", "the same requests compiled"),
            (372, None, 7, "Each request sent", "exactly the rendered body"),
            (414, "read", 8, "Verified", "the table read back"),
        ]),
        t(14, 470, "A failure rolls back what landed.", "sm"),
        store(14, 486, 186, 40, "The flow intent", "each flow, as the policy"), num(14, 486, 9),
        t(14, 546, "Later requests are checked against it.", "sm"),
    ])


def controller_app_deploy():
    return svg(560, (
        "A controller app deploy: the plan reads the controller host's unit, its app folder "
        "and its drop-in, stages each chosen version from git's blobs at its pin and checks "
        "its hash, checks conformance for every expected switch and renders the drop-in; a "
        "refusal sends nothing. You confirm, bound to the plan's hash; holding the "
        "controller, the plan is made again and a moved hash sends nothing; the planned-restart "
        "window is declared; the files and the request are staged over SFTP; the one command "
        "writes the drop-in and restarts the controller; the post-check waits for every "
        "expected switch, link and app's /health; a miss applies the request before (or puts "
        "the drop-in before back) and post-checks again; the receipt records it, and History "
        "shows it."), [
        lanes(20, 554, right="THE CONTROLLER HOST"),
        doc("box", 14, 40, 186, 36, "The plan", "the host read; files and hashes"),
        num(14, 40, 1),
        t(14, 92, "refused: nothing sent", "sm"),
        person(14, 110, 186, 30, "You confirm, bound to its hash"), num(14, 110, 2),
        band(156, 190, "The deploy · the controller held"),
        device(262, 226, 118, 160, "The controller", "and its switches", top=True),
        *rows([
            (180, None, 3, "Planned again", "a moved hash sends nothing"),
            (222, None, 4, "The window declared", "its switches expected to drop"),
            (264, "send", 5, "Staged, the request last", "SFTP as the deploy account"),
            (306, "send", 6, "The one command", "the drop-in, a restart"),
            (348, "read", 7, "Post-checked", "switches, links, /health"),
        ]),
        t(14, 396, "A miss applies the request before,", "sm"),
        t(14, 412, "and post-checks again.", "sm"),
        store(14, 430, 186, 40, "The receipt", "kept with the receipts"), num(14, 430, 8),
        t(14, 494, "History shows it.", "sm"),
        t(14, 520, "Nothing is sent to a switch.", "sm"),
    ])


def nsot_export():
    return svg(470, (
        "Committing a network's NSOT export: Export from NetBox reads the network's records from "
        "NetBox, read only, builds the export and compares it with the committed one by kind, "
        "and shows its hash; you confirm, bound to that hash and the committed file's; NetBox "
        "is read again and a moved export, or a commit made since, commits nothing and says "
        "both; the export is committed to the network's configuration repository as you, the "
        "commit is the record, and every page reading the export reads it again. No device is "
        "contacted and nothing is written to NetBox."), [
        lanes(20, 464, left="IN THE TOOL", right="NETBOX"),
        store(232, 44, 156, 40, "NetBox", "read only, whole lists"),
        doc("box", 14, 44, 186, 36, "The export, read now", "its hash; by kind"), num(14, 44, 1),
        arrow("read", 230, 62, 204, 62),
        repo(14, 96, 186, 40, "The committed export", "its hash, its commit"), num(14, 96, 2),
        person(14, 152, 186, 30, "You confirm, bound to its hash"), num(14, 152, 3),
        band(198, 126, "The confirm"),
        doc("box", 14, 222, 186, 34, "Read again", "a moved hash commits nothing"),
        num(14, 222, 4),
        repo(14, 266, 186, 40, "nsot/export.json", "one commit, as you"), num(14, 266, 5),
        t(14, 344, "Every page reading it reads it again.", "sm"), num(14, 330, 6),
        nosend(310, 420, ("no device", "nothing to NetBox")),
    ])


def hosts_found():
    return svg(430, (
        "Adding the hosts found to NetBox: Mercury reads NetBox's records and where each host "
        "is seen; it plans each new host by its MAC, and you tick and name them; you confirm, "
        "bound to the hash of exactly that; both sides are read again, and a host that moved "
        "since stops the write and is named; each host is then written to NetBox in turn, and a "
        "host that fails part-way is removed again; the run is recorded on History. Nothing is "
        "sent to a switch, a controller or a host."), [
        lanes(20, 424, left="IN THE TOOL", right="NETBOX"),
        store(14, 44, 186, 40, "Where each host is seen", "the endpoint layer"),
        num(14, 44, 1),
        store(232, 44, 156, 40, "NetBox", "read only"), arrow("read", 230, 64, 204, 64),
        doc("box", 14, 100, 186, 36, "Each new host, planned", "you tick and name them"),
        num(14, 100, 2),
        person(14, 152, 186, 30, "You confirm, bound to its hash"), num(14, 152, 3),
        band(198, 132, "The confirm"),
        doc("box", 14, 222, 186, 34, "Both sides read again", "a moved host stops it"),
        arrow("send", 202, 290, 230, 290),
        doc("box", 14, 272, 186, 36, "Each host in turn", "a failed one removed again"),
        num(14, 272, 4),
        store(232, 270, 156, 40, "NetBox", "device, MAC, cable"),
        store(14, 342, 186, 40, "The run, on History", "who, when, each host"), num(14, 342, 5),
        nosend(310, 372, ("no switch", "no host")),
    ])


def openflow_config():
    return svg(520, (
        "Configuring a switch's OpenFlow from NetBox: the values are read from the network's "
        "committed NSOT export; the switch's version and running configuration are read, "
        "parsed, and the template rendered against them, with the undo that puts back exactly "
        "what the program changes and the hash over both and the export's; you confirm by that "
        "hash; refused unless the template is confirmed, planned again and the hash compared, "
        "the switch held while its lines are sent; verified on the switch and in the "
        "controller's switch list; the undo sent on a failure; recorded. Nothing is saved to "
        "the startup configuration."), [
        lanes(20, 514, left="IN THE TOOL", right="THE SWITCH AND ITS CONTROLLER"),
        repo(14, 44, 186, 40, "The NSOT export", "committed; its hash"), num(14, 44, 1),
        device(232, 44, 156, 40, "The switch", "show version, running"),
        doc("box", 14, 96, 186, 36, "Read before", "parsed, never kept as text"),
        num(14, 96, 2), arrow("read", 230, 66, 202, 112),
        doc("box", 14, 144, 186, 36, "Render, and its undo", "checked by parsing"),
        num(14, 144, 3),
        doc("box", 14, 192, 186, 30, "The hash", "program, undo, export"), num(14, 192, 5),
        person(14, 236, 186, 30, "You confirm, bound to it"),
        band(226, 128, "The confirm"),
        doc("box", 14, 276, 186, 34, "Planned again, held", "a moved hash sends nothing"),
        num(14, 276, 6), arrow("send", 202, 300, 230, 300),
        device(232, 280, 156, 40, "The switch", "its OpenFlow lines"),
        svc(232, 334, 156, 34, "The controller", "its switch list"),
        doc("box", 14, 330, 186, 34, "Verify", "read back; in the list"), num(14, 330, 8),
        arrow("read", 230, 350, 202, 348),
        arrow("undo", 202, 384, 230, 310, via=(220, 380)),
        t(14, 392, "On a failure: the undo sent, read again.", "sm"), num(14, 378, 9),
        store(14, 410, 186, 36, "The SDN operation record", "History reads it"),
        num(14, 410, 10),
        nosend(310, 460, ("no save", "to startup")),
    ])


def app_publish():
    return svg(470, (
        "Publishing an app version: Run its tests stages the version from Mercury's copy at its "
        "commit and runs its own tests in the container harness on the network's controller "
        "Python, keeping the run with the version by its hash; Review and publish shows its "
        "pin, author, test run and who may publish under the network's policy, bound to a "
        "hash; you confirm with a reason; the folder is read again from its blobs and the "
        "test run checked at that hash; the publication is kept with the version's record, "
        "and the version can then be deployed. No device and no controller is contacted."), [
        lanes(20, 464, left="IN THE TOOL", right="THE CONTAINER HARNESS"),
        person(14, 44, 186, 30, "You press Run its tests"), num(14, 44, 1),
        repo(14, 86, 186, 40, "Mercury's copy", "its blobs at the commit"),
        store(232, 86, 156, 40, "Its own tests", "the controller's Python"),
        arrow("read", 202, 106, 228, 106),
        store(14, 140, 186, 36, "The version's record", "the run, by its hash"), num(14, 140, 2),
        person(14, 190, 186, 30, "Review and publish…"), num(14, 190, 3),
        band(198, 166, "The confirm"),
        doc("box", 14, 260, 186, 34, "Read again", "its hash and its test run"),
        num(14, 260, 4),
        store(14, 304, 186, 36, "The version's record", "Published, by you"), num(14, 304, 5),
        t(14, 372, "SDN › Apps can deploy it now.", "sm"),
        nosend(310, 420, ("no device", "no controller")),
    ])


def code_repository():
    return svg(470, (
        "A network's code repository: you set where its jobs and apps live, a local path or an "
        "https URL and a branch; Fetch now fetches that branch into Mercury's own read-only "
        "copy, with only git's file and https transports, no prompt and no hooks, bounded; "
        "each apps folder at the fetched commit is registered as a Draft, pinned by the "
        "location, the commit and its content hash, read from git's blobs and never a working "
        "tree; the fetch is recorded, a failed one with why, and SDN › Apps lists what is "
        "registered. Nothing is written to the repository, and the configuration repository is "
        "never read."), [
        lanes(20, 464, left="IN THE TOOL", right="THE CODE REPOSITORY"),
        person(14, 44, 186, 30, "You set its location"), num(14, 44, 1),
        store(14, 84, 186, 34, "The network's settings", "location and branch"),
        person(14, 132, 186, 30, "You press Fetch now"), num(14, 132, 2),
        repo(232, 132, 156, 44, "Its repository", "read, never written"),
        arrow("read", 230, 150, 204, 150),
        repo(14, 176, 186, 40, "Mercury's copy", "git's objects, no files"), num(14, 176, 3),
        doc("box", 14, 230, 186, 36, "Each apps/ folder", "a Draft: commit and hash"),
        num(14, 230, 4),
        store(14, 280, 186, 36, "The copy's record", "who, when, what, why"), num(14, 280, 5),
        t(14, 344, "SDN › Apps lists what is registered.", "sm"),
        nosend(310, 420, ("nothing written", "to the repository")),
    ])


def draft_write():
    return svg(470, (
        "Adding an app as a Draft: you choose the app's folder; the preview checks every file "
        "and reads the branch's commit from the code repository now, into a throwaway "
        "repository removed again, and shows the exact commit and its hash; you confirm, bound "
        "to that hash; the program is made again and refused if the base commit or the files "
        "moved; the commit is built in a throwaway repository and pushed fast-forward only; the "
        "write is recorded, then the repository is fetched so the new folder or version "
        "registers as a Draft. A new version replaces only its folder's files, and only when "
        "that folder is a version the tool registered; every registered version stays at its "
        "own commit, and no device or controller is contacted."), [
        lanes(20, 464, left="IN THE TOOL", right="THE CODE REPOSITORY"),
        person(14, 44, 186, 30, "You choose the app's folder"), num(14, 44, 1),
        doc("box", 14, 84, 186, 36, "The preview", "the commit and its hash"), num(14, 84, 2),
        repo(232, 84, 156, 44, "Its branch", "read now, fast-forward only"),
        arrow("read", 230, 102, 204, 102),
        person(14, 132, 186, 30, "You confirm, bound to its hash"), num(14, 132, 3),
        band(198, 166, "The confirm"),
        doc("box", 14, 178, 186, 34, "Made again", "a moved base or files: refused"),
        num(14, 178, 4),
        repo(14, 222, 186, 40, "A throwaway repository", "one commit; removed after"),
        num(14, 222, 5),
        arrow("rec", 202, 242, 228, 242),
        repo(232, 222, 156, 44, "apps/<name>/", "a new app or version"),
        store(14, 276, 186, 36, "The code repository's record", "who, when, the commit"),
        num(14, 276, 6),
        doc("box", 14, 322, 186, 34, "Fetched", "registered as a Draft"), num(14, 322, 7),
        t(14, 380, "Publish stays a review and a passing run.", "sm"),
        nosend(310, 420, ("no device", "no controller")),
    ])


def settings_switch():
    return svg(470, (
        "Switching a network's settings: making it standalone or inheriting again, or one "
        "group inherit, its own or not applicable. The preview reads the network's settings "
        "and Default's and shows each group or setting today and after, a secret only as set. "
        "You confirm against the preview's fingerprint; the switch reads both again and "
        "refuses, naming what moved, if either changed; then it writes the network's own "
        "settings file and appends who, when and what changed to its settings record, which "
        "keeps any value removed. No device is contacted."), [
        lanes(20, 464, left="IN THE TOOL", right="THE DEVICES"),
        band(20, 150, "Preview · nothing is written"),
        store(14, 44, 186, 36, "The network's settings", "its mode, its groups"),
        store(14, 90, 186, 36, "Default's settings", "the base it may inherit"),
        doc("box", 14, 134, 186, 30, "Today and after", "a secret as set"), num(14, 134, 1),
        band(176, 230, "The switch"),
        person(14, 198, 186, 30, "You confirm its fingerprint"), num(14, 198, 2),
        doc("box", 14, 240, 186, 34, "Both read again", "moved: refused, named"), num(14, 240, 3),
        _down(107, 276, 296),
        store(14, 298, 186, 36, "The network's own file", "owner-only, a secret encrypted"),
        num(14, 298, 4),
        _down(107, 336, 356),
        repo(14, 358, 186, 40, "Its settings record", "who, when, what; removed kept"),
        num(14, 358, 5),
        device(240, 60, 140, 44, "Every device", "not contacted", off=True),
        nosend(310, 240, ("nothing is sent", "settings only")),
        band(412, 52, "After"),
        t(14, 436, "Readers and pages use the new settings at their next read.", "sm"),
    ])


def records_database():
    return svg(470, (
        "The records database card. Save checks the host, port, database and role, writes them "
        "to the installation's settings and appends who, when and which fields to the "
        "installation's settings record; it never opens the database, so it works with the "
        "database down. Test asks the database six things in order and names the first that "
        "fails, and its answer is kept. Replace stores the new password as a secret, records "
        "it and tests it, after the role's password was changed on the server by the host "
        "step postgres-rotate.sh. No device is contacted."), [
        lanes(20, 464, left="IN THE TOOL", right="THE DATABASE"),
        band(20, 160, "Save · the database is not opened"),
        person(14, 44, 186, 30, "You save the card"), num(14, 44, 1),
        store(14, 84, 186, 34, "The installation's settings", "every network"), num(14, 84, 2),
        repo(14, 128, 186, 40, "Its settings record", "who, when, fields"), num(14, 128, 3),
        band(188, 112, "Test · six checks"),
        doc("box", 14, 212, 186, 34, "Signs in, PostgreSQL 18", "owner, not superuser"),
        doc("box", 14, 254, 186, 34, "Loopback, a temporary row", "rolled back, kept: none"),
        store(232, 212, 156, 44, "mercury-postgres", "127.0.0.1:5433"),
        band(308, 150, "Replace · the server first"),
        person(232, 332, 156, 34, "postgres-rotate.sh"),
        num(232, 332, 1),
        store(14, 332, 186, 36, "The secrets store", "the same password"), num(14, 332, 2),
        _down(107, 370, 388),
        doc("box", 14, 390, 186, 30, "Recorded, then the Test", "both sides agree"),
        num(14, 390, 3),
        nosend(310, 420, ("no device", "is contacted")),
    ])


def installation_settings():
    return svg(470, (
        "An Installation card. Save checks each field, writes the ones that changed to the "
        "installation's settings for every network, and appends who, when and which fields to "
        "the installation's settings record. Test asks the service now with what is saved. "
        "Replace stores a new token as a secret, records it and tests it. Turn off writes "
        "NetBox's master switch off and records it; turning it on is the confirm of an "
        "authorised NetBox write. No device is contacted."), [
        lanes(20, 464, left="IN THE TOOL", right="THE SERVICE"),
        band(20, 160, "Save"),
        person(14, 44, 186, 30, "You save a card"), num(14, 44, 1),
        store(14, 84, 186, 34, "The installation's settings", "every network"), num(14, 84, 2),
        repo(14, 128, 186, 40, "Its settings record", "who, when, fields"), num(14, 128, 3),
        band(188, 112, "Test · Replace a token"),
        store(14, 212, 186, 34, "The secrets store", "a replaced token"),
        doc("box", 14, 254, 186, 34, "Recorded, then the Test", "with what is saved"),
        store(232, 212, 156, 44, "NetBox · Proxmox", "asked now"),
        band(308, 150, "Turn off · NetBox writes"),
        store(14, 332, 186, 36, "Writes allowed: off", "every network"), num(14, 332, 1),
        _down(107, 370, 388),
        doc("box", 14, 390, 186, 30, "Recorded", "who and when"), num(14, 390, 2),
        person(232, 332, 156, 34, "An authorised write's confirm"),
        nosend(310, 420, ("no device", "is contacted")),
    ])


def ai_background():
    return svg(470, (
        "Turning a background AI feature on for one network. Turn on shows the estimate, labelled "
        "as one, with its digest; you type the day and month caps and accept it. Mercury checks "
        "you are a verified person and the caps are within the installation's day cap, measures "
        "the estimate again and refuses if it moved, then writes the switch with who, when, the "
        "estimate and the caps, and records the decision. The gateway reads the switch at every "
        "call; Turn off removes it and the next call is refused. No provider call is made."), [
        lanes(20, 464, left="IN THE TOOL", right="THE GATEWAY"),
        band(20, 236, "Turn on"),
        doc("box", 14, 44, 186, 34, "The estimate, shown", "calls, dollars, its digest"),
        num(14, 44, 1),
        person(14, 88, 186, 30, "You type caps and accept"), num(14, 88, 2),
        store(14, 128, 186, 34, "The estimate, measured again", "same digest, or refused"),
        num(14, 128, 3),
        store(14, 172, 186, 34, "The switch, this network", "who, when, estimate, caps"),
        num(14, 172, 4),
        repo(14, 214, 186, 36, "The settings record", "History draws it"), num(14, 214, 5),
        svc(232, 160, 156, 40, "Each background call", "reads the switch"),
        arrow("read", 230, 189, 202, 189),
        band(276, 180, "Turn off · Change caps"),
        person(14, 300, 186, 30, "You press Turn off"),
        store(14, 340, 186, 34, "The switch removed", "the next call refused"),
        person(14, 386, 186, 30, "You change the caps"),
        doc("box", 14, 424, 186, 30, "Recorded", "old and new caps"),
        nosend(310, 420, ("no provider", "call is made")),
    ])


def testing():
    return svg(424, (
        "Running the tests and their coverage. scripts/nmas-test runs pytest in CI's Python "
        "inside a network namespace that holds loopback alone, with a temporary data folder, "
        "so no test reaches a device, a network or a real store. Each test's tier (unit, "
        "spawns or browser) is recorded, and coverage.py records the lines each tier ran. "
        "scripts/nmas-coverage report reads both: the functions a unit test reached, module by "
        "module, the lines, and the ratchet against the committed baseline, written as HTML "
        "and JSON where you name them. The baseline moves only when a person runs "
        "nmas-coverage baseline. scripts/nmas-gate runs the suite as CI runs it, then the "
        "ratchet, before it commits."), [
        band(8, 150, "A loopback-only namespace"),
        store(14, 32, 186, 38, "scripts/nmas-test", "CI's Python, -n by memory"), num(14, 32, 1),
        svc(14, 84, 186, 34, "pytest", "a temporary data folder"),
        arrow("rec", 107, 70, 107, 84),
        device(262, 36, 118, 56, "A device", "never reached", off=True),
        nosend(232, 101),
        t(262, 122, "No network:", "sm"), t(262, 135, "loopback only", "sm"),
        store(14, 172, 186, 38, "The tier record", "unit, spawns or browser"), num(14, 172, 2),
        store(214, 172, 172, 38, "coverage.py", "the lines each tier ran"), num(214, 172, 3),
        arrow("rec", 107, 118, 107, 172), arrow("rec", 160, 118, 300, 172),
        doc("box", 14, 236, 372, 40, "scripts/nmas-coverage report",
            "functions a unit test reached, lines, the ratchet"), num(14, 236, 4),
        arrow("rec", 107, 210, 107, 236), arrow("rec", 300, 210, 300, 236),
        store(14, 302, 186, 38, "coverage.html, .json", "where --html and --json say"),
        repo(214, 298, 172, 48, "The baseline", "moves only by a person"),
        arrow("rec", 107, 276, 107, 302), arrow("rec", 300, 298, 300, 276),
        store(14, 372, 372, 40, "scripts/nmas-gate",
              "the suite as CI runs it, the ratchet, then the commit"),
        num(14, 372, 5),
    ])


def ai_feedback():
    return svg(470, (
        "Was this right? under an AI answer. You press Yes, or No with what was wrong and a "
        "sentence. Mercury checks you are a verified person, reads the call from the record of "
        "AI calls, refuses a second answer from you on the same call, and keeps your verdict "
        "with the call's id and hashes, your words masked. A No waits on Settings, Answers said "
        "wrong, until a reviewer accepts it into a case draft or dismisses it with a reason. No "
        "model call is made."), [
        lanes(20, 464, left="IN THE TOOL", right="THE RECORDS"),
        band(20, 236, "Was this right?"),
        person(14, 44, 186, 30, "You press Yes, or No…"), num(14, 44, 1),
        store(232, 82, 156, 36, "The record of AI calls", "the call and its answer"),
        arrow("read", 230, 100, 202, 100), num(14, 88, 2),
        doc("box", 14, 84, 186, 34, "The call, read", "absent or no answer: refused"),
        store(14, 130, 186, 34, "Once per person", "a second answer refused"), num(14, 130, 3),
        store(14, 176, 186, 34, "Your verdict, kept", "call id, hashes, words masked"),
        num(14, 176, 4),
        band(276, 180, "The review"),
        person(14, 300, 186, 30, "A reviewer opens a No"), num(14, 300, 5),
        doc("box", 14, 340, 186, 34, "Accept into a case draft", "bound to the draft's hash"),
        doc("box", 14, 386, 186, 34, "Or Dismiss", "with a reason"),
        nosend(310, 420, ("no model", "call is made")),
    ])


def change_record():
    return svg(470, (
        "A change record drafted from the deploy preview. You press Draft a change record; "
        "Mercury plans the preview again from the card's own form and refuses if its program "
        "is not the one the card drew; it fills every fact code knows (the program and its "
        "hash, the stated reasons, Verify's scope and checks, the rollback's lines as the "
        "pipeline computes them, the risk's level by its rule); it sends one recorded, capped "
        "call through the AI gateway carrying the program's shape in keywords and Mercury's "
        "own words, never a configuration value; it refuses words naming an interface or device "
        "the change does not hold; and it draws the draft in the preview, each section marked "
        "Mercury or AI. Nothing is sent to the device, and Deploy is unchanged."), [
        lanes(20, 464, right="THE SERVICES"),
        person(14, 40, 186, 30, "You press Draft…"), num(14, 40, 1),
        doc("box", 14, 84, 186, 36, "The preview, planned again", "moved: refused, both hashes"),
        doc("box", 14, 134, 186, 40, "Mercury's facts", "program, checks, rollback"),
        num(14, 134, 2),
        doc("box", 14, 188, 186, 36, "The shape, in keywords", "no line, no value"),
        num(14, 188, 3),
        svc(250, 188, 130, 36, "The AI gateway", "capped, recorded"),
        arrow("send", 202, 206, 248, 206), num(14, 238, 4),
        doc("box", 14, 252, 186, 36, "Checked", "names only what it holds"),
        num(14, 300, 5),
        doc("box", 14, 314, 186, 40, "The draft, drawn", "Mercury and AI marked"),
        num(14, 366, 6),
        t(14, 392, "Deploy is unchanged by it.", "sm"),
        nosend(310, 420, ("nothing is sent", "to the device")),
    ])


def assistant():
    # Its steps are `assistant.STEPS` as built: place, choose, ask, read, check, draw (C3709).
    return svg(540, (
        "The toolbar assistant's answer. You ask on any page; Mercury notes what you are "
        "looking at from the page's path (the screen, the network, the device and the "
        "incident), chooses the manual's passages for the question by code (below the floor, "
        "the manual's gap, and no call), and sends one recorded, capped call through the AI "
        "gateway, your question masked. When the answer asks for reads, Mercury runs them on "
        "the device in view only, each judged by its read-only check and recorded, then makes "
        "one more recorded call with their answers. It checks that every citation is a passage "
        "it sent or a read that ran, and draws the answer with its sources, the model and the "
        "cost, offering a hand-off to the gated flow for a change, or says the manual does not "
        "cover it and records the gap. Only reads reach a device; nothing is changed."), [
        lanes(20, 534, right="THE SERVICES"),
        person(14, 40, 186, 30, "You ask, on a page"), num(14, 40, 1),
        doc("box", 14, 84, 186, 40, "What you are looking at", "from the page's path"),
        num(14, 84, 2),
        doc("box", 14, 138, 186, 40, "The passages, chosen", "by code; none: a gap"),
        num(14, 138, 3),
        doc("box", 14, 192, 186, 40, "Your question, masked", "secrets never leave"),
        num(14, 192, 4),
        svc(250, 194, 130, 36, "The AI gateway", "capped, recorded"),
        arrow("send", 202, 212, 248, 212),
        doc("box", 14, 246, 186, 40, "Reads it asks for", "the device in view, checked"),
        num(14, 246, 5),
        svc(250, 248, 130, 36, "The device", "read-only commands"),
        arrow("send", 202, 266, 248, 266),
        t(14, 302, "then one more recorded call", "sm"),
        doc("box", 14, 316, 186, 40, "Checked", "cites only what it sent or read"),
        num(14, 316, 6),
        doc("box", 14, 370, 186, 40, "The answer, drawn", "sources, model, cost"),
        num(14, 370, 7),
        t(14, 428, "A change is handed to its gated flow;", "sm"),
        t(14, 442, "it never changes, deploys or saves.", "sm"),
        nosend(310, 480, ("no change is sent", "to a device")),
    ])


def publish_remote():
    return svg(500, (
        "Publishing the record to the remote. Every commit hands itself to the push hook, which "
        "holds a push carrying a new secret value or kind until a person acknowledges it; "
        "otherwise it pushes the branch and the tags it was told about, records the push and "
        "asks the remote again. Push now does the same on request. Verify the remote reads it "
        "with the key: readable, private, the right repository. The remote is never "
        "force-pushed."), [
        lanes(20, 494, left="THE TOOL", right="THE REMOTE"),
        band(20, 230, "Every commit"),
        repo(14, 44, 186, 44, "A commit", "handed to the push hook"), num(14, 50, 1),
        store(14, 100, 186, 36, "Publication gate", "new secret value or kind?"), num(14, 100, 2),
        t(14, 156, "Held: acknowledge, then Push now.", "sm"),
        svc(240, 170, 140, 36, "The remote", "branch and tags"),
        arrow("rec", 202, 188, 238, 188), num(220, 178, 3),
        store(14, 206, 186, 36, "Push recorded", "the remote asked again"), num(14, 206, 5),
        band(256, 120, "Push now · Verify"),
        person(14, 280, 186, 30, "You press Push now"),
        arrow("rec", 202, 296, 238, 296), svc(240, 280, 140, 34, "The remote", ""),
        arrow("read", 238, 346, 202, 346), t(14, 350, "Verify: read and private", "tb"),
        band(382, 112, "Never"),
        t(14, 408, "Never force-pushed, never unpublished.", "sm"),
        t(14, 421, "Whether history is on the remote is read", "sm"),
        t(14, 434, "from the remote's own branch.", "sm"),
    ])


def breakglass_export():
    return svg(470, (
        "Exporting the emergency access backup. The preview names every device and the key the "
        "record would hold and reveals nothing. You type a passphrase twice; the record is "
        "built, sealed and verified in memory, opened with the passphrase and every device and "
        "the escrowed key checked, before anything is sent. A reveal row is written first; "
        "then it downloads to your browser and the export log records who and its hash. It "
        "never touches the host's disk."), [
        lanes(20, 464, left="THE HOST", right="YOUR BROWSER"),
        band(20, 100, "Preview"),
        doc("box", 14, 44, 186, 40, "What it would hold", "devices and the key, no value"),
        person(14, 90, 186, 26, "A passphrase, twice"),
        band(126, 210, "Built in memory"),
        store(14, 150, 186, 34, "Sealed record", "never on the host's disk"), num(14, 150, 3),
        store(14, 194, 186, 34, "Verified", "opened, every device checked"), num(14, 194, 4),
        store(14, 238, 186, 34, "Reveal row", "before anything leaves"), num(14, 238, 5),
        arrow("rec", 202, 296, 238, 296), doc("box", 240, 276, 140, 40, "The file", "on your laptop"),
        store(14, 290, 186, 34, "Export log", "who, when, its hash"), num(14, 290, 6),
        band(342, 122, "Afterwards"),
        t(14, 374, "A rotation makes it stale: job health", "sm"),
        t(14, 387, "names the device until you export again.", "sm"),
        t(14, 413, "Keep the file and the passphrase apart.", "sm"),
    ])


def onboard_static():
    return svg(360, (
        "Static address: a person applies the bootstrap configuration. The tool renders it on "
        "request, as a recorded reveal, carrying the one-time bootstrap credential in the clear. "
        "You download it and paste it at the device's console, or place it as its startup "
        "configuration. The device boots on its static address; Verify then reaches it over "
        "SSH. The tool sends nothing to the device until Verify."), [
        lanes3(20, 354),
        band(20, 140, "Get the file"),
        doc("box", 8, 44, 136, 40, "Bootstrap config", "rendered now"), num(8, 44, 1),
        store(8, 96, 136, 34, "Reveal row", "who, when"),
        arrow("rec", 146, 64, 156, 64), person(158, 50, 104, 28, "You"),
        band(166, 110, "Apply it"),
        arrow("send", 262, 200, 274, 200),
        device(276, 184, 118, 44, "The device", "console paste"), num(276, 184, 2),
        t(158, 246, "Paste, or place as", "sm"), t(158, 259, "its startup config.", "sm"),
        band(282, 72, "Then Verify"),
        arrow("read", 274, 326, 146, 326), t(8, 322, "Verify reaches it", "tb"), t(8, 336, "over SSH", "sm"),
        nosend(335, 96, ("nothing sent", "by the tool")),
    ])


def onboard_dhcp():
    return svg(380, (
        "DHCP reservation: Kea gives the device an address, not a configuration. A person "
        "writes the reservation in Kea for the device's MAC before the plan; the tool only "
        "reads it, at the plan and again at Verify to find the lease. The configuration still "
        "arrives as on the static path: a person applies the file the tool renders."), [
        lanes3(20, 374, b="A PERSON · KEA"),
        band(20, 110, "Before the plan"),
        person(158, 44, 104, 28, "You"), arrow("rec", 210, 74, 210, 92),
        svc(158, 94, 104, 30, "Kea", "reservation"),
        arrow("read", 156, 108, 146, 108), t(8, 104, "Plan reads it", "tb"), t(8, 118, "reserved?", "sm"),
        band(136, 120, "Boot"),
        svc(158, 160, 104, 30, "Kea", "address only"),
        arrow("send", 262, 176, 274, 176),
        device(276, 160, 118, 44, "The device", "leases its address"),
        t(158, 216, "No file, no server", "sm"), t(158, 229, "option on this path.", "sm"),
        band(262, 112, "The configuration"),
        person(158, 282, 104, 28, "You paste it"), arrow("send", 262, 296, 274, 296),
        device(276, 280, 118, 40, "The device", ""),
        t(8, 300, "Rendered as static", "tb"), t(8, 314, "a recorded reveal", "sm"),
        t(8, 352, "Verify reads the lease, then SSH.", "sm"),
    ])


def onboard_ztp_iosxe():
    return svg(520, (
        "ZTP on IOS-XE: the tool delivers the configuration. At Create it writes the device's "
        "Kea reservation with options 12 (hostname), 66 (the tool's address) and 67 (the file "
        "name), and never a route or resolver. The configless device asks DHCP, gets them, and "
        "asks the tool's read-only TFTP responder for that one file. The responder serves it "
        "only to the reserved address, only while the device is pending, renders it per "
        "request and writes a reveal row first. TFTP is cleartext: the bootstrap credential is "
        "one-time, replaced at Verify. AutoInstall gives up after about 2.5 minutes."), [
        lanes(20, 514),
        band(20, 110, "Create"),
        svc(14, 44, 186, 34, "Kea reservation", "12 · 66 · 67, never 3, 6, 33, 121"), num(14, 44, 3),
        t(14, 100, "Written by the tool, tested first.", "sm"),
        device(240, 44, 140, 44, "The device", "configless, not booted", off=True),
        band(136, 100, "Boot"),
        device(262, 156, 118, 64, "The device", "", top=True),
        *rows([(192, "send", None, "Kea answers", "address and options")]),
        band(242, 196, "Fetch · TFTP"),
        device(262, 262, 118, 150, "The device", "", top=True),
        *rows([
            (290, "read", None, "Asks for <device>.cfg", "from option 66's address"),
            (330, None, None, "Responder checks", "reserved, named, pending"),
            (366, None, None, "Reveal row written", "its hash, never the text"),
            (402, "send", None, "Serves the file", "rendered now, cleartext"),
        ]),
        clock(214, 438), t(230, 442, "gives up after about 2.5 min", "sm"),
        band(444, 70, "Then Verify"),
        t(14, 478, "The tool reads Kea's lease, reaches it", "sm"),
        t(14, 491, "over SSH, rotates the bootstrap credential.", "sm"),
    ])


def onboard_oob():
    # C1573: out-of-band onboarding through the console (Onboard a device, #out-of-band-ztp).
    return svg(620, (
        "Out-of-band onboarding through the console: for a device that cannot ask for its "
        "configuration by itself. The review reads NetBox's Planned record (its console path and "
        "its address) and committed intent (the relay's link), touches no device, and shows the "
        "exact console program under one hash, which you confirm once. The run holds the device "
        "and its console-server port, wakes the console, checks the device is factory-blank, "
        "creates the pending device, types only the kick-start lines (its static address, its "
        "way back through the relay), reads each one back with the MAC, and has the device copy "
        "its bootstrap from the tool's TFTP responder, which serves it only while the run holds "
        "the device. Nothing is saved on the device, and no credential is typed on the console. "
        "After the SSH key's measured settle, the tool asks SSH at the static address; the run "
        "is recorded, masked, on History, and Verify stays its own decision."), [
        lanes(20, 614, right="THE DEVICE · CONSOLE"),
        band(20, 130, "The review · nothing sent"),
        svc(14, 42, 92, 34, "NetBox", "Planned record"),
        doc("intent", 112, 42, 90, 34, "Intent", "the relay's link"),
        person(14, 100, 188, 32, "You confirm once, by hash"), num(14, 100, 1),
        device(240, 50, 140, 48, "The device", "factory-blank", off=True),
        band(156, 250, "The run · over the console"),
        device(262, 176, 118, 214, "The device", "its console", top=True),
        *rows([
            (204, None, 2, "Hold", "device and console port"),
            (240, "read", 3, "Wake, blank check", "no saved configuration"),
            (276, None, 4, "Create", "bootstrap, pending intent"),
            (312, "send", 5, "Kick-start lines", "address, the way back"),
            (348, "read", 6, "Read back", "each line, and the MAC"),
            (384, "send", 7, "Copy the bootstrap", "from the TFTP responder"),
        ]),
        band(412, 120, "Then · over SSH"),
        device(262, 430, 118, 80, "The device", "its static address", top=True),
        *rows([
            (440, "clock", 8, "Key settle", "120 s, measured"),
            (476, "read", 9, "Answering", "SSH at the static address"),
        ]),
        store(14, 494, 188, 30, "The run's record", "masked, on History"),
        band(538, 76, "Then"),
        t(14, 572, "Verify is its own decision,", "sm"),
        t(14, 585, "on the device's page.", "sm"),
        nosend(321, 560, ("nothing saved, no", "credential typed")),
    ])


def read_account_rollout():
    return svg(520, (
        "The read-only account's rollout (board R). Add the read-only account committed it to "
        "each device's intent; the rollout deploys that intent through the batch deploy's "
        "engine. The preview sends nothing: each chosen device's program comes from the "
        "deploy's own plan, masked, in one order (the canary alone, then waves, then each "
        "device carrying Mercury's management path last, after every device reached through "
        "it) with its options, under one hash, which you confirm once. Then the run goes by "
        "itself: each device held, sent, verified, probed signed in as the read-only account, "
        "and saved to startup; the settle waited between waves; a pause after the canary only "
        "when you chose one. The first failure, a failed probe included, is rolled back, stops "
        "the rest and tells the team. Each device's receipt and saved config are recorded."), [
        lanes(20, 514),
        band(20, 150, "The preview · nothing sent"),
        doc("intent", 14, 42, 90, 42, "Intent", "the account added"),
        arrow("rec", 104, 63, 120, 63),
        doc("box", 122, 42, 80, 42, "Programs", "the deploy's plan"),
        num(14, 42, 1),
        t(14, 104, "canary · waves · management path last", "sm"),
        person(14, 118, 188, 32, "You confirm once, by hash"), num(14, 118, 2),
        device(240, 50, 140, 48, "The devices", "not contacted", off=True),
        nosend(310, 130, ("nothing is sent", "until you confirm")),
        band(176, 270, "The run · by itself, wave by wave"),
        device(262, 200, 118, 196, "Each device", "held", top=True),
        *rows([
            (220, "send", 3, "Canary", "probed, saved; pause if chosen"),
            (262, "send", 4, "Waves", "by themselves, the settle between"),
            (304, "send", 5, "Management path", "last, after all it reaches"),
            (346, "undo", 6, "Verify or probe fails: undo", "stop, tell the team"),
        ]),
        store(14, 460, 120, 42, "Receipts", "one per device"), num(14, 460, 7),
        doc("golden", 144, 460, 110, 42, "Saved config", "after its save"),
    ])


def read_account_carry():
    return svg(500, (
        "Carrying a read-only account's new password (C3427). Replace its password on an "
        "account a device holds keeps the new one waiting; the current one is still used. The "
        "preview sends nothing: each device holding the account has its rotation planned from "
        "the line it holds now, masked, and a device that took it in an earlier run is passed "
        "over, all under one fingerprint, which you confirm. The run takes each device in "
        "order, the first alone: held, the line sent over the deploy login's session, a fresh "
        "login as the account with the new password, the line put back if that fails, the "
        "device's own form recorded under the account's reference, and saved. The first device "
        "that does not take it stops the run, the new password still waiting; once every "
        "device holds it, it becomes the current one, recorded."), [
        lanes(20, 494),
        band(20, 150, "The preview · nothing sent"),
        store(14, 42, 188, 42, "New password waiting", "the current one still used"),
        num(14, 42, 1),
        t(14, 104, "each device's rotation, masked", "sm"),
        person(14, 118, 188, 32, "You confirm its fingerprint"), num(14, 118, 2),
        device(240, 50, 140, 48, "The devices", "each line read", off=True),
        band(176, 250, "The run · one device at a time"),
        device(262, 200, 118, 176, "Each device", "held", top=True),
        *rows([
            (220, "send", 3, "Send the line", "the deploy login's session"),
            (262, "read", 4, "Fresh login", "as the account, new password"),
            (304, "undo", 5, "If it fails", "the old line, put back; stop"),
            (346, "send", 6, "Record and save", "its own form, its reference"),
        ]),
        store(14, 440, 188, 42, "Made current", "once every device holds it"), num(14, 440, 7),
    ])


def read_account_probe():
    return svg(430, (
        "Probing the read-only account (board R's R8). The preview sends nothing: the probe's "
        "own plan names the account it signs in as, every command in the order it is sent and "
        "what each is expected to answer, under one hash, which you confirm. The run holds the "
        "device and signs in as the read-only account, never escalating: it sends each AI read, "
        "expected answered, then show running-config, configure terminal, clear counters, debug "
        "? and enable, each expected refused, answering nothing but end or n. Its verdict comes "
        "from the device's own answers, and its masked record is kept under the device's "
        "identity, read on History and in the coverage."), [
        lanes(20, 424),
        band(20, 130, "The preview · nothing sent"),
        doc("box", 14, 42, 188, 42, "The probe's program", "every command, in order"),
        num(14, 42, 1),
        person(14, 98, 188, 32, "You confirm its hash"), num(14, 98, 2),
        device(240, 50, 140, 48, "The device", "not contacted", off=True),
        band(156, 210, "The run · holding the device"),
        device(262, 180, 118, 170, "The device", "as the read-only account", top=True),
        *rows([
            (204, "send", 3, "Hold, sign in", "as the read-only account"),
            (246, "read", 4, "Each AI read", "expected answered"),
            (288, "read", 5, "Five commands", "expected refused"),
            (330, None, 6, "The verdict", "from the device's answers"),
        ]),
        store(14, 378, 188, 40, "The record", "by the device's identity"), num(14, 378, 7),
    ])


def heal_batch():
    return svg(540, (
        "Turning the control strip's Self-healing switch on fixes the problems already open: "
        "each open problem Mercury can fix keeps what its fix would send; the line beside the "
        "switch says how many it also fixes before you press; you turn it on once, as a "
        "verified person who may change self-healing, bound to that line's hash; it starts no "
        "AI, which only the Automatic AI switch starts; a job turns on Auto until someone "
        "turns it off and records the approval, then fixes every device at once, each held, "
        "checked, verified and rolled back on its own, a failure stopping no other; the "
        "outcome is recorded and the strip shows each step."), [
        lanes(20, 534),
        doc("box", 14, 40, 186, 36, "Problems already open", "each fix kept, nothing sent"),
        num(14, 40, 1),
        doc("box", 14, 96, 186, 36, "The switch's line", "also fixes N open problems"),
        num(14, 96, 2),
        person(14, 148, 186, 30, "You turn it on, by its hash"), num(14, 148, 3),
        t(14, 196, "No AI: its own switch starts it", "sm"),
        band(214, 170, "The batch · a job, as the policy you turned on"),
        device(262, 290, 118, 130, "Each device", "its fix", top=True),
        *rows([
            (254, None, 4, "Auto on, approval kept", "until turned off"),
            (304, "read", 5, "Every device at once", "held, verified"),
            (354, None, 6, "Each on its own", "a failure stops no other"),
        ]),
        store(14, 420, 186, 40, "The batch's record", "who, the hash, each device"),
        num(14, 420, 7),
        t(14, 482, "No device waits on another's result.", "sm"),
        t(14, 500, "Rollback: each device's own, the", "sm"),
        t(14, 513, "heal's pipeline undoing what landed.", "sm"),
    ])


def background_checks():
    return svg(430, (
        "Background checks: each source has a reader on its own schedule, about every 20 seconds "
        "while a page of its network is open or it has a row and about every 2 minutes "
        "otherwise; it reads the service and keeps the value with its age; an operation that can "
        "move a row has the readers its change touches read again about 2 seconds after it, once "
        "however many steps it announces; a service not answering is tried again after 15 "
        "seconds, doubling to 5 minutes, and within its start grace is drawn as waiting; pages "
        "draw the held value at once and update themselves as reads land; Run the check again "
        "runs one check now, as its schedule runs it; the heal, deploys and checks before acting "
        "read live."), [
        lanes(20, 300, right="THE SOURCES"),
        doc("box", 14, 36, 186, 36, "Each source's reader", "20 s viewed · 2 min idle"),
        num(14, 36, 1),
        clock(214, 54),
        svc(250, 36, 130, 36, "NetBox, Grafana, Loki", "and the rest, each read"),
        arrow("read", 248, 62, 202, 62),
        store(14, 96, 186, 36, "The held value", "with when it was read"),
        num(14, 96, 2),
        doc("box", 14, 156, 186, 36, "An operation's change", "its checks again in ~2 s"),
        num(14, 156, 3),
        svc(250, 156, 130, 36, "Not answering", "15 s doubling to 5 min"),
        arrow("read", 248, 176, 202, 116),
        t(250, 210, "Starting: waiting, within", "sm"),
        t(250, 222, "its start grace", "sm"),
        doc("box", 14, 216, 186, 36, "Pages", "drawn at once, with its age"),
        num(14, 216, 4),
        t(14, 276, "Run the check again: one run, now.", "sm"),
        t(14, 330, "The heal, deploys and checks before", "sm"),
        t(14, 344, "acting read live, never the held value.", "sm"),
        t(14, 400, "No device or setting is changed.", "sm"),
    ])


#: name -> function drawing it. The file is ``docs/manual/diagrams/<name>.svg``.
DIAGRAMS = {
    "read-account-rollout": read_account_rollout,
    "read-account-probe": read_account_probe,
    "read-account-carry": read_account_carry,
    "deploy": deploy,
    "onboard": onboard,
    "revert-retry": revert_retry,
    "fleet-change": fleet_change,
    "drift": drift,
    "drift-check": drift_check,
    "fault-drill": fault_drill,
    "planned-restart": planned_restart,
    "netbox-import": netbox_import,
    "baselines": baselines,
    "merge-and-mode-b": merge_and_mode_b,
    "credentials-lifecycle": credentials_lifecycle,
    "intent-golden-device": intent_golden_device,
    "capture": capture,
    "restore": restore,
    "removal": removal,
    "rotate": rotate,
    "persist": persist,
    "save": save,
    "seed": seed,
    "decline-section": decline_section,
    "adopt": adopt,
    "retire": retire,
    "monitoring-templates": monitoring_templates,
    "update": update,
    "settings-switch": settings_switch,
    "records-database": records_database,
    "installation-settings": installation_settings,
    "ai-background": ai_background,
    "ai-feedback": ai_feedback,
    "testing": testing,
    "change-record": change_record,
    "assistant": assistant,
    "edit-intent": edit_intent,
    "approve-template": approve_template,
    "bring-template": bring_template,
    "edit-template": edit_template,
    "reload": reload,
    "restore-intent": restore_intent,
    "keep-device": keep_device,
    "rekey": rekey,
    "set-secret-value": set_secret_value,
    "dhcp-reservation": dhcp_reservation,
    "dhcp-subnet": dhcp_subnet,
    "dhcp-exclusion": dhcp_exclusion,
    "dhcp-lease-release": dhcp_lease_release,
    "show-commands": show_commands,
    "logging-path": logging_path,
    "reveal-log-line": reveal_log_line,
    "alert-evidence": alert_evidence,
    "alert-history": alert_history,
    "ask-in-words": ask_in_words,
    "intent-in-words": intent_in_words,
    "path-trace": path_trace,
    "sdn-trace": sdn_trace,
    "sdn-analyse": sdn_analyse,
    "history-export": history_export,
    "incident-timeline": incident_timeline,
    "fixit-troubleshoot": fixit_troubleshoot,
    "sdn-analyse-tools": sdn_analyse_tools,
    "diagnose": diagnose,
    "privileged": privileged,
    "telemetry-resubscribe": telemetry_resubscribe,
    # G7 (C3712): Recover an err-disabled interface.
    "errdisable-recover": errdisable_recover,
    "telemetry-collector-close": telemetry_collector_close,
    "plans": plans,
    "heal-proposal": heal_proposal,
    "heal-batch": heal_batch,
    "heal": heal,
    "notifications": notifications,
    "sdn-flows": sdn_flows,
    "dhcp-steering": dhcp_steering,
    "sdn-policy": sdn_policy,
    "controller-app-deploy": controller_app_deploy,
    "nsot-export": nsot_export,
    "hosts-found": hosts_found,
    "openflow-config": openflow_config,
    "app-publish": app_publish,
    "code-repository": code_repository,
    "draft-write": draft_write,
    "publish-remote": publish_remote,
    "breakglass-export": breakglass_export,
    "onboard-static": onboard_static,
    "onboard-dhcp": onboard_dhcp,
    "onboard-ztp-iosxe": onboard_ztp_iosxe,
    "onboard-oob": onboard_oob,
    "background-checks": background_checks,
}


def draw(name: str) -> str:
    return DIAGRAMS[name]()
