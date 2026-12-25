"""nsot/roundtrip.py

Round-trip validation: render(template, host_vars) vs. the real config.

**Comparison model.** Top level is compared as a *set* of section headers,
because IOS canonicalises top-level ordering itself — the order you type
commands in is not the order the device reports them, so top-level order is not
semantic. Within a section, children are compared **in order by default**.

That default matters: a reordered ACL is a different ACL. A reordered
``prefix-list`` or ``route-map`` sequence changes what matches first. Passing
those as equivalent would report success for a silent traffic-behaviour change.

The unordered allowlist is deliberately short, and each entry has a reason:

* BGP neighbors, OSPF/RIP ``network`` statements, ``snmp-server host``,
  ``ntp server``, ``logging host`` — the device treats these as a set.
* interface bodies — IOS reorders interface sub-commands itself, so the order
  in ``show running-config`` is the device's, not the operator's.

**Coverage.** Reported honestly, per the agreed formula:

``modeled_coverage = matched / (matched + missing_from_render + unmodeled)``

``unmodeled`` counts *against* modelled coverage: a line parked in a raw
pass-through block round-trips but is not modelled. ``round_trip_fidelity``
is reported separately — it answers "does the config reproduce", which is a
different question from "do we understand it".
"""

import collections
import logging
import os
import re
import threading

from modules.nsot import ifnames, normalize
from modules.nsot.parsers.base import split_blocks

log = logging.getLogger(__name__)

TEMPLATE_ROOT = os.path.join(os.path.dirname(__file__), "templates")

#: Sections whose children the device treats as a set. Everything else is
#: compared in order.
UNORDERED_SECTIONS = (
    re.compile(r"^router bgp\b"),
    re.compile(r"^router ospf\b"),
    re.compile(r"^router rip\b"),
    re.compile(r"^ipv6 router\b"),
    re.compile(r"^interface\b"),        # IOS reorders interface sub-commands
    re.compile(r"^vrf definition\b"),
    re.compile(r"^line\b"),
    # A DHCP pool's lines each set one parameter of the pool (Cisco's DHCP server guide: the
    # pool's commands are its settings, entered in any order), and IOS prints them in its own
    # order, which no capture in the lab yet shows (docs/FEATURE_PACKS.md, "DHCP server").
    re.compile(r"^ip dhcp pool\b"),
)

#: Sections whose child order is semantic. Listed explicitly so the intent is
#: recorded even though "ordered" is already the default.
ORDER_SIGNIFICANT_SECTIONS = (
    re.compile(r"^ip access-list\b"),
    re.compile(r"^ipv6 access-list\b"),
    re.compile(r"^ip prefix-list\b"),
    re.compile(r"^route-map\b"),
    re.compile(r"^class-map\b"),
    re.compile(r"^policy-map\b"),
    re.compile(r"^ip sla\b"),
)


def section_is_unordered(header: str) -> bool:
    """Is child order insignificant for the container at this **path**?

    *header* is a path now (``router bgp 65002 > address-family ipv4``), so
    every component is tested rather than letting ``^router bgp`` happen to
    match the joined string. **Order-significant anywhere in the path wins**:
    a route-map nested inside an otherwise unordered block is still a
    route-map, and the stricter answer is the safe one when the two rules
    disagree.
    """
    from modules.nsot.sections import PATH_SEPARATOR

    if not header.strip():
        # The top level is a scope, not a section. A template emits globals in
        # its own order and the device renders them in its own; neither is a
        # configuration difference. The flat comparison never checked global
        # ordering either — each top-level line was its own key, and keys are
        # compared as a set — so treating it as ordered would be a NEW rule
        # smuggled in by a change that was only meant to add depth.
        return True

    parts = [p.strip() for p in header.split(PATH_SEPARATOR) if p.strip()]
    if any(rule.match(part) for part in parts for rule in ORDER_SIGNIFICANT_SECTIONS):
        return False
    return any(rule.match(part) for part in parts for rule in UNORDERED_SECTIONS)


def _norm(line: str) -> str:
    """Canonicalise a line for comparison: interface names, whitespace."""
    return re.sub(r"\s+", " ", ifnames.canonicalise_line(line.strip())).strip()


def _leaf_of(path: str) -> str:
    """The config line a container path names, without its ancestors."""
    from modules.nsot.sections import PATH_SEPARATOR
    return path.split(PATH_SEPARATOR)[-1] if path else ""


def _sections(config: str, entries_unnumbered: bool = False) -> dict:
    """``{container path: [normalised lines directly under it]}``.

    **Depth-aware.** The key is a line's full ancestor path
    (``router bgp 65002 > address-family ipv4``), so a line carries the
    container it belongs to rather than only the top-level block it is
    somewhere inside.

    The previous version built on ``split_blocks()``, which appends every
    indented line to one flat ``children`` list regardless of depth. That made
    a two-level block compare as one level: a render that hoisted BGP networks
    and neighbor activations out of their address-families to the top of
    ``router bgp`` had all the same lines, so it scored **100%** — on the three
    devices whose configs the comparison least understood. The corpus had the
    right shape; the comparison could not see it.

    Repeated containers (``ip sla 1`` twice) are merged; that is what the
    device does too. A line that opens a container appears both as a child of
    its parent and as a key of its own, so a missing container and a missing
    line inside one are different findings.
    """
    from modules.nsot import sections as _sec

    entries = [(line, chain) for line, chain in
               _sec.chains(config.splitlines(), norm=_norm) if line]

    # A line is a container if it appears in something else's ancestry.
    containers = {chain[:depth + 1]
                  for _line, chain in entries
                  for depth in range(len(chain))}

    out = {}
    for line, chain in entries:
        own = chain + (line,)
        if own in containers:
            # Containers are keys, never also children of their parent: the
            # header is already counted once when its key matches, and listing
            # it again under the parent counted it twice.
            #
            # An EMPTY container still gets a key, so `address-family ipv6`
            # whose networks were hoisted away shows as present-but-empty
            # rather than vanishing and taking the difference with it.
            out.setdefault(_sec.path_of(own), [])
        else:
            # *entries_unnumbered*: an access list's entry by the one rule the deploy and its
            # verify use (`deploy.acl_entry_form`, C4429), for the comparisons that keep a
            # section's order (`compare`, `canonical_lines`). `configs_equivalent` compares by
            # membership, where the number is the entry's only record of its place: it keeps
            # it, so a reordered list still differs (the independent review of 2026-12-02).
            if entries_unnumbered:
                from modules.nsot.deploy import acl_entry_form
                line = acl_entry_form(chain, line)
            out.setdefault(_sec.path_of(chain), []).append(line)
    return out


#: How many compiled templates `_COMPILED` keeps, newest last (a library is two or three
#: templates; a test suite's temporary repositories pass through and are dropped oldest
#: first, so a process's memory stays flat).
COMPILED_KEPT = 256


class _Compiled:
    """Jinja's bytecode cache, in this process's memory (`jinja2.BytecodeCache`'s two
    methods): a template's compiled code by Jinja's own key (its name and file) and checked by
    Jinja against the sha1 of the text it is about to compile, so a template whose text
    changed compiles again and one whose text did not is never compiled twice. Compiling took
    about 0.13 s of each render's 0.14 s (the week plan's Stage 2, C4184, profiled 2026-11-24),
    and every preview, deploy and check renders. Only the compile step is kept: each render
    still has its own environment, globals and filters. **Only `render`'s one environment
    shape may use it** (its loader, `trim_blocks`, `lstrip_blocks`, `keep_trailing_newline`):
    Jinja's key holds no environment settings, and code compiled under other settings would
    render differently; a second shape needs its own instance. **A filter or test `render`
    adds that reads per-render state must be `pass_context`**, as `resolve_secrets` is:
    Jinja folds a plain one over constant arguments into the kept code."""

    def __init__(self):
        self._kept = collections.OrderedDict()
        self._lock = threading.Lock()

    def __call__(self):
        from jinja2 import BytecodeCache

        outer = self

        class Cache(BytecodeCache):
            def load_bytecode(self, bucket):
                with outer._lock:
                    code = outer._kept.get(bucket.key)
                    if code is not None:
                        outer._kept.move_to_end(bucket.key)
                if code is not None:
                    bucket.bytecode_from_string(code)

            def dump_bytecode(self, bucket):
                code = bucket.bytecode_to_string()
                with outer._lock:
                    outer._kept[bucket.key] = code
                    outer._kept.move_to_end(bucket.key)
                    while len(outer._kept) > COMPILED_KEPT:
                        outer._kept.popitem(last=False)

            def clear(self):
                with outer._lock:
                    outer._kept.clear()
        return Cache()


_COMPILED = _Compiled()()


def render(host_vars: dict, platform: str, secret_lookup=None,
           template_root: str = TEMPLATE_ROOT, template_name: str = "base.j2") -> str:
    """Render host_vars through a platform template.

    *template_root* lets the caller point at a network's own template library
    in its repo instead of the built-in seeds; *template_name* selects a
    non-default template within the platform directory. Each render has its own
    environment, as always; only the compiled code of a template whose text it has compiled
    before is reused (`_COMPILED`).
    """
    from jinja2 import Environment, FileSystemLoader, StrictUndefined, pass_context
    from jinja2.exceptions import UndefinedError

    secrets = dict(host_vars.get("secrets") or {})

    def _secret(name):
        if secret_lookup is not None:
            value = secret_lookup(name)
            if value:
                return value
        # Hashes are emitted verbatim: a type-5/8/9 secret carries a per-hash
        # salt and cannot be regenerated, so this is the only correct behaviour.
        return secrets.get(name, f"<missing-secret:{name}>")

    env = Environment(
        loader=FileSystemLoader([os.path.join(template_root, platform), template_root]),
        undefined=_named_undefined(StrictUndefined), trim_blocks=True, lstrip_blocks=False,
        # `_COMPILED` serves this one environment shape alone (its docstring).
        keep_trailing_newline=True, bytecode_cache=_COMPILED,
    )
    # `pass_context`: a filter Jinja may call at compile time is folded into the compiled code
    # when its argument is constant (`{{ "__secret__:x" | resolve_secrets }}`), and compiled
    # code is kept across renders (`_COMPILED`), so one device's secret would be every later
    # device's. A context filter is never folded: it runs at each render, with its own lookup
    # (the device-write review of 2026-11-24, HIGH).
    @pass_context
    def _resolve_markers(_context, text):
        """Expand ``__secret__:ref`` markers inside an otherwise opaque string."""
        import re as _re
        # The reference's own characters only (C477): a marker inside a URL is followed by
        # `@host/…`, which `\S+` swallowed into the name, so the line rendered wrong.
        return _re.sub(r"__secret__:([A-Za-z0-9_]+)", lambda m: _secret(m.group(1)), str(text))

    env.globals["secret"] = _secret
    env.filters["resolve_secrets"] = _resolve_markers
    template = env.get_template(template_name)

    # ABSENT SCHEMA KEYS FILLED FIRST. `StrictUndefined` is right about a
    # key the template needs and cannot exist, and wrong about one a person
    # had no reason to write: a parser emits all thirty, so hand-authored
    # intent -- the whole point of an intent editor -- was the first document
    # ever to omit one. Nor one the schema gained after the intent was
    # committed (C568: `source_interfaces`, every intent on the host). Filling
    # changes no output, since `{% if x %}` emits nothing for a falsy value.
    from modules.nsot.hostvars import complete_schema, read_account_users
    from modules.nsot import features

    # The feature packs' fields completed the same way (K7): an absent field is its empty
    # value, an authored prefix is written out in the dialect's notation, and a field a pack
    # refuses stops the render naming it (`features.FeatureIntentInvalid`). A library from
    # before the packs, which reads none of their fields, is handed them as the lines the
    # shipped packs render, which it emits verbatim (`features.for_library`).
    # A read-only account's `users` entry (C2657) completed where hydration has not already:
    # its name from the store, its form by its value's (`hostvars.read_account_users`).
    prepared = features.for_library(
        features.prepare(complete_schema(read_account_users(host_vars, decide=False))),
        template_root, platform, template_name)
    # Each unmodelled block's children indented by their depth (C2700, the operator,
    # 2026-11-07): a child is a child by structure, so one typed with no leading space renders
    # nested, and one stored indented renders once (`hostvars.unmodelled_children`). Done here,
    # before the template, so every library renders it, a network's copy of `_common.j2` from
    # before this change included: its `unmodeled_block` emits each child as it is handed.
    from modules.nsot.hostvars import normalise_unmodelled
    if isinstance(prepared, dict) and prepared.get("unmodeled"):
        prepared = dict(prepared, unmodeled=normalise_unmodelled(prepared["unmodeled"]))
    try:
        return template.render(vars=prepared, secret=_secret)
    except UndefinedError as exc:
        raise UndefinedError(undefined_words(exc, prepared, template_root, platform)) from exc


def _named_undefined(base):
    """*base* (StrictUndefined), whose failure carries what was read and from which object,
    so the refusal names the path and what the data holds there (C568: the words were a
    guess about interface keys and routing, for a top-level key the schema had gained)."""
    from jinja2.runtime import Undefined

    def fail(self, *args, **kwargs):
        try:
            return Undefined._fail_with_undefined_error(self, *args, **kwargs)
        except Exception as exc:          # noqa: BLE001 (re-raised, annotated)
            exc.nmas_missing = (self._undefined_obj, self._undefined_name)
            raise

    named = type("NamedUndefined", (base,), {"__slots__": ()})
    # Every operation the base fails on fails through `fail`: they are bound to the base's
    # function by value at class creation, so each is rebound by name.
    for cls in (Undefined, base):
        for attr, value in vars(cls).items():
            if value is Undefined._fail_with_undefined_error:
                setattr(named, attr, fail)
    return named


def _path_to(root, target, path="the intent's top level"):
    """Where *target* sits inside *root*, by identity, in words; ``""`` when it is not there."""
    if root is target:
        return path
    if isinstance(root, dict):
        for k, v in root.items():
            if isinstance(v, (dict, list)):
                inner = k if path == "the intent's top level" else f"{path}.{k}"
                got = _path_to(v, target, inner)
                if got:
                    return got
    elif isinstance(root, list):
        for i, v in enumerate(root):
            if isinstance(v, (dict, list)):
                name = v.get("name") if isinstance(v, dict) else None
                got = _path_to(v, target, f"{path}[{i}]" + (f" ({name})" if name else ""))
                if got:
                    return got
    return ""


def _template_line(exc, template_root: str, platform: str) -> str:
    """``<file> line <n>: <the line>``, the innermost template frame the failure passed
    through; ``""`` when none did."""
    tb, where = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_filename
        if name.endswith(".j2"):
            where = (name, tb.tb_lineno)
        tb = tb.tb_next
    if not where:
        return ""
    name, n = where
    rel = os.path.relpath(name, template_root) if template_root else os.path.basename(name)
    try:
        with open(name, encoding="utf-8") as fh:
            text = fh.read().splitlines()[n - 1].strip()
    except (OSError, IndexError):
        text = ""
    return f"templates/{rel} line {n}" + (f": {text}" if text else "")


def undefined_words(exc, prepared: dict, template_root: str = TEMPLATE_ROOT,
                    platform: str = "") -> str:
    """A render's refusal for a value the template reads and the intent does not hold: the
    template line, the exact path read, and what the intent holds at that place, measured
    (C568). Never a guess at the cause: the comparison and both operands."""
    obj, name = getattr(exc, "nmas_missing", (None, None))
    at = _template_line(exc, template_root, platform)
    reads = f"The template ({at}) reads" if at else "The template reads"
    if name is None:
        return f"{reads} a value the intent does not hold ({exc})."
    if obj is None:
        return f"{reads} `{name}`, a name the render does not define ({exc})."
    where = _path_to(prepared, obj)
    if isinstance(obj, dict):
        keys = sorted(str(k) for k in obj)
        holds = (f"it holds {len(keys)} key{'s' if len(keys) != 1 else ''}: {', '.join(keys)}"
                 if keys else "it holds no keys")
    else:
        holds = f"it is a {type(obj).__name__}, not a mapping"
    path = f"{where}.{name}" if where and where != "the intent's top level" else name
    return (f"{reads} `{path}`, and the intent does not hold it: at "
            f"{where or 'the value read'}, {holds}.")


def configs_equivalent(left: str, right: str) -> dict:
    """Are two **complete** configs the same network state?

    ``{"equal": bool, "only_left": [...], "only_right": [...]}``.

    Section-aware and volatile-line aware: headers with their children, over
    :func:`normalize.strip_for_diff` output. A flat list comparison decides on
    bare ``!`` lines and on ordering, neither of which is a difference in
    configuration — and a baseline tag that turns on those is a tag that is
    wrong for reasons nobody can act on.

    For **complete** configs only. A rendered template is a statement of
    intent, not a whole config, so comparing one against a device here would
    report every unmodelled construct as a difference. That question is
    ``compare()``, and it is a different question.
    """
    # SELF-SIGNED CERTIFICATES OUT, on both sides. The device regenerates
    # its own at boot with a new body and a new `TP-self-signed-<chassis>`
    # name, so keeping them makes every C8000v permanently non-equivalent to
    # its own golden -- measured: three `only_left` and three `only_right`
    # lines, with nothing in the config changed by anyone.
    #
    # Nobody saw it because the drift checker has been off since 2026-08-30,
    # switched off three minutes after a run that flagged all nine devices.
    # Re-enabling it without this flags every C8000v for something correct,
    # which is the condition that silenced it.
    #
    # Narrow: a CA-signed trustpoint is configuration somebody chose, and a
    # change to it is real drift.
    left_sections = _sections("\n".join(normalize.strip_self_signed_certs(
        normalize.strip_for_diff(left or ""))))
    right_sections = _sections("\n".join(normalize.strip_self_signed_certs(
        normalize.strip_for_diff(right or ""))))

    only_left, only_right = [], []
    for header in sorted(set(left_sections) | set(right_sections)):
        a = left_sections.get(header)
        b = right_sections.get(header)
        if a is None:
            only_right.append(header)
            continue
        if b is None:
            only_left.append(header)
            continue
        for child in a:
            if child not in b:
                only_left.append(f"{header} :: {child}")
        for child in b:
            if child not in a:
                only_right.append(f"{header} :: {child}")

    return {"equal": not only_left and not only_right,
            "only_left": only_left, "only_right": only_right}


def stored_is_device(stored: str, read: str) -> dict:
    """Is a STORED config (a golden, a capture) the state a device was READ in?

    :func:`configs_equivalent` over both sides with their provenance comments out, the one
    comparison for this question: the deploy asks it of the running config read at apply
    (C78), as the freshness check asked it of Oxidized's copy until Phase 3 removed it.
    ``only_left`` is the stored side's, ``only_right`` the device's. Each store stamps its own provenance comment (a
    golden's header, Oxidized's metadata), and `strip_for_diff` keeps every comment but
    NMAS's own, so without this the two sides differ on a comment on every device."""
    return configs_equivalent("\n".join(normalize.strip_provenance_comments(stored or "")),
                              "\n".join(normalize.strip_provenance_comments(read or "")))


def startup_is_running(startup: str, running: str, nvram_dir: str = "") -> dict:
    """Does a device boot what it runs? *startup* and *running* as read from it, *nvram_dir*
    its `dir nvram:` read.

    :func:`stored_is_device` over two things it cannot see past on its own (W1, 2026-10-16:
    every C8000v's Reload refused with "4 line(s) differ" after a successful Persist):
    `show startup-config`'s own header line (`normalize.STARTUP_HEADER`), and a certificate
    startup keeps as a file in nvram: where running prints it inline
    (`normalize.certificate_storage`), which is the same certificate stored two ways. A
    pointer whose file `dir nvram:` does not list is not the same: it is ``missing``, and
    ``equal`` is False. ``only_left``/``only_right`` are startup's and running's remaining
    lines, the certificate storage out of both; ``present`` and ``missing`` the pointers."""
    certs = normalize.certificate_storage(startup, running, nvram_dir)
    same = stored_is_device(normalize.strip_startup_header(startup), certs["running"])
    return dict(same, equal=bool(same.get("equal")) and not certs["missing"],
                present=certs["present"], missing=certs["missing"])


def canonical_lines(text: str) -> list:
    """A config as path-qualified lines, for a diff a PERSON reads.

    The Template preview diffed two normalised line lists with ``difflib``.
    That reports two things as differences that are not differences in
    configuration:

    * **order**, in sections where the device itself does not care. IOS
      reorders interface sub-commands on its own, so a render that emits them
      in template order shows a wall of moved lines;
    * **indentation**, which ``_norm`` already collapses but which survived
      because the preview normalised and then compared raw strings anyway.

    The machinery to answer both already existed and the preview was not
    using it. :func:`section_is_unordered` knows which containers care about
    order; :func:`_sections` knows what is inside each one.

    Children are sorted **only** where order is insignificant. An ACL, a
    prefix-list, a route-map or an ``ip sla`` keeps its sequence, because
    reordering those changes what the device does — and a diff that hid that
    would be worse than one that cries wolf.

    Not a config: it is a canonical rendering for comparison. Each line
    carries its container path, so a difference says where it is instead of
    leaving the reader to count indentation in a unified diff.
    """
    # BOTH filters, in this order, and they do different jobs.
    # `strip_for_roundtrip` removes what a template CANNOT render -- without
    # it, every unrenderable line in the capture reads as a difference from a
    # render that could never have contained it. `strip_for_diff` then
    # normalises for comparison and drops bare `!` separators.
    # Then the lines a device holds without printing at their default (C14,
    # `platform_defaults`): left out of both sides, so intent that states one is not "ahead".
    from modules.nsot import platform_defaults
    stripped = normalize.strip_for_diff(platform_defaults.strip(
        "\n".join(normalize.strip_for_roundtrip(text or ""))))
    sections = _sections("\n".join(stripped), entries_unnumbered=True)
    out = []
    for path in sorted(sections):
        children = sections[path]
        if section_is_unordered(path):
            children = sorted(children)
        out.append(path if path.strip() else "(global)")
        out.extend(f"    {child}" for child in children)
    return out


#: What a neutralised secret value reads as in a canonical diff.
#:
#: Deliberately not the mask itself. `render_artifact.MASK` is a run of
#: bullets, which in a diff looks like a value that differs from the real one;
#: this says the comparison did not happen.
MASKED_TOKEN = "<masked - not compared>"


def _masked_pair(rendered: str, captured: str):
    """Are these the same line differing ONLY inside the mask?

    A preview renders with secrets masked while the capture holds the real
    value, so a secret-bearing line differs on every comparison, for ever.
    That is not drift and reporting it as drift trains people to scroll past
    the section where real drift would appear.

    Matching on the prefix and suffix around the mask is what keeps the line
    itself under comparison: `snmp-server community ****** RO` and
    `snmp-server community ****** RW` do NOT pair, because only the *value*
    is unknowable, not the line.
    """
    from modules.nsot.render_artifact import MASK

    if MASK not in rendered:
        return None
    head, _, tail = rendered.partition(MASK)
    if not captured.startswith(head) or not captured.endswith(tail):
        return None
    # The mask must stand for at least something, or an empty value would
    # pair with any line sharing the prefix and suffix.
    if len(captured) < len(head) + len(tail):
        return None
    return head + MASKED_TOKEN + tail


def _neutralise(left: list, right: list):
    """Pair masked lines between the two sides. Returns (left, right, count).

    *right* is the rendered side (the one carrying masks); *left* is the
    capture. A masked line with no counterpart is left alone and shows as a
    difference, because then something other than the value changed.
    """
    left, right, masked = list(left), list(right), 0
    for index, rendered in enumerate(right):
        for other, captured in enumerate(left):
            paired = _masked_pair(rendered, captured)
            if paired is None:
                continue
            right[index] = paired
            left[other] = paired
            masked += 1
            break
    return left, right, masked


def _where(lines: list, index: int) -> tuple:
    """``(section, line)`` of canonical line *index*: a top-level line is its own section
    (line ""), an indented one is under the nearest line above it that is not indented
    (``(global)`` when none is)."""
    line = lines[index]
    if not line.startswith("    "):
        return line, ""
    for back in range(index - 1, -1, -1):
        if not lines[back].startswith("    "):
            return lines[back], line[4:]
    return "(global)", line[4:]


def _printed_left_out(left_lines: list, right_lines: list, device_platform: str) -> set:
    """The indexes of *left_lines* (what a DEVICE of *device_platform* prints) that are a
    default its image prints when nothing sets it (`platform_defaults.printed`), where the right
    side's section lacks the line: what neither diff of a device against a render reports."""
    if not device_platform:
        return set()
    from modules.nsot import platform_defaults
    held = {_where(right_lines, j) for j in range(len(right_lines))}
    out = set()
    for i in range(len(left_lines)):
        sec, line = _where(left_lines, i)
        if line and (sec, line) not in held and platform_defaults.printed(
                "" if sec == "(global)" else sec, line, device_platform):
            out.add(i)
    return out


def canonical_diff(left: str, right: str, *, fromfile: str = "left",
                   tofile: str = "right", report_masked: bool = False,
                   device_platform: str = ""):
    """Unified diff over :func:`canonical_lines`. Empty when equivalent.

    Masked lines are neutralised rather than reported: see :func:`_masked_pair`.
    With ``report_masked`` the return is ``(diff, masked_count)``, so a caller
    can say *how many* lines could not be compared instead of leaving the
    operator to infer it from silence.

    With ``device_platform`` the left side is what a device of that dialect prints, and a
    default its image prints that the right side's section lacks is left out, as
    :func:`change_rows` leaves it out (C4341: the Intent editor's device diff and intent
    normalising's listed a C8000v's printed defaults the Intent row did not).
    """
    import difflib

    left_lines, right_lines, masked = _neutralise(
        canonical_lines(left), canonical_lines(right))
    drop = _printed_left_out(left_lines, right_lines, device_platform)
    if drop:
        left_lines = [line for i, line in enumerate(left_lines) if i not in drop]
    diff = "\n".join(difflib.unified_diff(
        left_lines, right_lines, fromfile=fromfile, tofile=tofile, lineterm=""))
    return (diff, masked) if report_masked else diff


def change_rows(left: str, right: str, *, device_platform: str = "") -> dict:
    """What differs between two configs, as ROWS a person reads one line each (C500): only the
    changed lines, each under its section's line. ``{"rows": [{"kind": "head"|"del"|"add",
    "text", "section"}], "removed": [(section, line)], "added": [(section, line)],
    "masked": n}``. Over :func:`canonical_lines` as :func:`canonical_diff` is, masked values
    neutralised the same way; a whole section added or removed is its own row (``line`` "").

    With ``device_platform`` the left side is what a DEVICE of that dialect prints (a capture
    or a golden), and a line its image prints when nothing sets it (`platform_defaults.printed`)
    is left out of the removed lines where the right side's section lacks it, as :func:`compare`
    does (Restore or keep's prerequisite). Never for two renders: there a deleted default is the
    edit's own."""
    import difflib

    left_lines, right_lines, masked = _neutralise(
        canonical_lines(left), canonical_lines(right))
    drop = _printed_left_out(left_lines, right_lines, device_platform)

    removed, added = [], []
    matcher = difflib.SequenceMatcher(None, left_lines, right_lines, autojunk=False)
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            continue
        removed += [_where(left_lines, i) for i in range(i1, i2) if i not in drop]
        added += [_where(right_lines, j) for j in range(j1, j2)]
    rows, last = [], None
    order = []
    for section, line in removed + added:
        if section not in order:
            order.append(section)
    for section in order:
        for kind, items in (("del", removed), ("add", added)):
            for sec, line in items:
                if sec != section:
                    continue
                if not line:
                    rows.append({"kind": kind, "text": section, "section": section})
                    last = section
                    continue
                if last != section and section != "(global)":
                    rows.append({"kind": "head", "text": section, "section": section})
                last = section
                rows.append({"kind": kind, "text": line, "section": section})
    return {"rows": rows, "removed": removed, "added": added, "masked": masked}


def compare(running_config: str, rendered_config: str, host_vars: dict = None, *,
            platform: str = "") -> dict:
    """Compare a rendered config against the real one. Returns a coverage report."""
    # The lines a device holds without printing at their default (C14, `platform_defaults`)
    # are left out of both sides, as `canonical_lines` leaves them: intent bringing an
    # interface up renders `no shutdown`, which the device never prints, and Intent-Match
    # read the up interface as intent ahead of the device (C1401).
    from modules.nsot import platform_defaults
    running = _sections(platform_defaults.strip(
        "\n".join(normalize.strip_for_roundtrip(running_config))), entries_unnumbered=True)
    rendered = _sections(platform_defaults.strip(
        "\n".join(normalize.strip_for_roundtrip(rendered_config))), entries_unnumbered=True)
    # The lines an image prints when nothing sets them (`platform_defaults.PRINTED`, Restore or
    # keep's prerequisite): left out of the DEVICE's side only, where intent lacks the line, so
    # a first boot from a startup file reads at intent (C4300: 27 such lines on a C8000v). A
    # line intent declares is compared as before, and a changed value is no rule's line.
    # Only for the dialect *platform* names: Intent-Match passes it (`build_artifact`), while a
    # template-fidelity question (does the template reproduce the capture: approval, the
    # template report, restore's gap) passes none and compares every line.
    running = {header: [c for c in children
                        if not (platform_defaults.printed(header, c, platform)
                                and c not in rendered.get(header, ()))]
               for header, children in running.items()}

    matched, missing, extra, reordered = [], [], [], []

    for header, run_children in running.items():
        # "" is the global SCOPE, not a section. It has no config line of its
        # own, so it contributes no section-level entry — counting one would
        # add a match for a thing that does not exist, and it did: a wholly
        # unknown config scored 16.7% instead of 0.
        scope = not header
        if header not in rendered:
            if not scope:
                missing.append({"section": header, "line": _leaf_of(header),
                                "kind": "section"})
            missing.extend({"section": header, "line": c, "kind": "child"}
                           for c in run_children)
            continue

        if not scope:
            matched.append({"section": header, "line": _leaf_of(header),
                            "kind": "section"})
        ren_children = rendered[header]

        if section_is_unordered(header):
            run_set, ren_set = list(run_children), list(ren_children)
            for child in run_children:
                if child in ren_set:
                    ren_set.remove(child)
                    matched.append({"section": header, "line": child, "kind": "child"})
                else:
                    missing.append({"section": header, "line": child, "kind": "child"})
            extra.extend({"section": header, "line": c, "kind": "child"} for c in ren_set)
        else:
            if run_children == ren_children:
                matched.extend({"section": header, "line": c, "kind": "child"}
                               for c in run_children)
            elif sorted(run_children) == sorted(ren_children):
                # Same entries, different order. For an ACL or a route-map that
                # is a behaviour change, so it is a failure, reported distinctly
                # from missing/extra so it cannot be mistaken for one.
                reordered.append({"section": header,
                                  "running": run_children, "rendered": ren_children})
                matched.extend({"section": header, "line": c, "kind": "child"}
                               for c in run_children)
            else:
                ren_remaining = list(ren_children)
                for child in run_children:
                    if child in ren_remaining:
                        ren_remaining.remove(child)
                        matched.append({"section": header, "line": child, "kind": "child"})
                    else:
                        missing.append({"section": header, "line": child, "kind": "child"})
                extra.extend({"section": header, "line": c, "kind": "child"}
                             for c in ren_remaining)

    for header, ren_children in rendered.items():
        if header not in running:
            if header:
                extra.append({"section": header, "line": _leaf_of(header),
                              "kind": "section"})
            extra.extend({"section": header, "line": c, "kind": "child"}
                         for c in ren_children)

    unmodeled_lines = _count_unmodeled(host_vars or {})
    matched_count = len(matched)
    # Unmodeled lines round-trip (the template re-emits them) so they are inside
    # `matched`. Subtract them so they are not double-counted as modelled.
    modeled_matched = max(matched_count - unmodeled_lines, 0)
    denominator = modeled_matched + len(missing) + unmodeled_lines

    return {
        "matched": matched_count,
        "modeled_matched": modeled_matched,
        "missing_from_render": len(missing),
        "extra_in_render": len(extra),
        "unmodeled": unmodeled_lines,
        "reordered_sections": len(reordered),
        "modeled_coverage": round(100.0 * modeled_matched / denominator, 1) if denominator else 0.0,
        "round_trip_fidelity": round(
            100.0 * matched_count / (matched_count + len(missing)), 1
        ) if (matched_count + len(missing)) else 0.0,
        # Named, so "100%" never travels without what it did not examine.
        # Information, not a gate — template_report decides deployability.
        "excluded_unrenderable": normalize.excluded_unrenderable(running_config),
        "ok": not missing and not extra and not reordered,
        "details": {"missing": missing, "extra": extra, "reordered": reordered},
    }


def _count_unmodeled(host_vars: dict) -> int:
    """Lines carried verbatim in `unmodeled` blocks, device-wide."""
    total = 0
    for entry in host_vars.get("unmodeled", []):
        total += 1 + len(entry.get("children", []))
    for iface in host_vars.get("interfaces", []):
        total += len(iface.get("unmodeled", []))
    return total


def validate_device(running_config: str, platform: str,
                    secret_lookup=None, template_root: str = TEMPLATE_ROOT,
                    template_name: str = "base.j2") -> dict:
    """Extract → render → compare, in one call. The 3a deliverable.

    *template_root* and *template_name* are the device's, from
    `templates_repo.render_source()` (C239); every caller in the program
    passes them."""
    from modules.nsot.parsers import get_parser

    host_vars = get_parser(platform).parse(running_config)
    parser_platform = host_vars.get("platform", platform)
    try:
        rendered = render(host_vars, parser_platform, secret_lookup,
                          template_root=template_root, template_name=template_name)
    except Exception as exc:                  # noqa: BLE001
        log.exception("roundtrip: render failed for %s", host_vars.get("hostname"))
        return {"ok": False, "error": f"render failed: {exc}",
                "hostname": host_vars.get("hostname", ""), "host_vars": host_vars}

    report = compare(running_config, rendered, host_vars)
    report["hostname"] = host_vars.get("hostname", "")
    report["platform"] = parser_platform
    report["host_vars"] = host_vars
    report["rendered"] = rendered
    return report


def rank_unmodeled(reports: list) -> list:
    """Rank unmodeled constructs across devices — the 'what to model next' list."""
    from collections import Counter

    counter = Counter()
    devices = {}
    for report in reports:
        host_vars = report.get("host_vars") or {}
        hostname = report.get("hostname", "?")
        for entry in host_vars.get("unmodeled", []):
            key = " ".join(entry["line"].strip().split()[:2])
            counter[key] += 1
            devices.setdefault(key, set()).add(hostname)
        for iface in host_vars.get("interfaces", []):
            for line in iface.get("unmodeled", []):
                key = " ".join(line.split()[:2])
                counter[key] += 1
                devices.setdefault(key, set()).add(hostname)

    return [{"construct": key, "occurrences": count,
             "devices": sorted(devices.get(key, [])),
             "device_count": len(devices.get(key, []))}
            for key, count in counter.most_common()]
