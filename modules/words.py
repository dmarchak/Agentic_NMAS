"""Words a page says, shared: one home for joining names into a sentence (Stage 5's sentences,
2026-11-25: Settings, Needs attention, the device page and Devices each said "a, b and c" with
a helper of its own).
"""


def capital(text) -> str:
    """*text* as a sentence's start: its first word capitalised when it is a plain lowercase
    word ("its reader has not run yet" → "Its reader has not run yet"), else unchanged, so a
    file name, a key or a command a reason begins with is never altered ("user_settings.json:
    torn" stays). A reason drawn after a full stop goes through this (Stage 5 step 6)."""
    import re

    text = "" if text is None else str(text)
    # A whole sentence in capitals (two words or more: "THE RECEIVER IS REMOVED", an outcome's
    # stored words) reads in sentence case, as Jinja's capitalize drew it; one word in
    # capitals is an acronym and stays.
    if sum(1 for w in text.split() if w.strip(".,;:!?").isalpha()) > 1 and text == text.upper():
        return text[:1] + text[1:].lower()
    m = re.match(r"[a-z]+(?:-[a-z]+)*(?=[\s,;:!?)'’]|$)", text)
    return text[:1].upper() + text[1:] if m else text


def lower_start(text) -> str:
    """*text* continuing a sentence after a colon: its first word lowercased when it is a plain
    capitalised word ("Tried to ..." → "tried to ..."), never the product's own name
    (`brand.PRODUCT_SHORT`, "Mercury cannot fix this yet" stays) nor a word with more than its
    first letter upper case (an acronym, a mixed-case name). The inverse of `capital`."""
    import re

    from modules.brand import PRODUCT_SHORT

    text = "" if text is None else str(text)
    m = re.match(r"([A-Z][a-z]+(?:-[a-z]+)*)(?=[\s,;:!?)]|$)", text)
    if not m or m.group(1) == PRODUCT_SHORT:
        return text
    return text[:1].lower() + text[1:]


def series(names, most: int = None) -> str:
    """"a", "a and b", "a, b and c". With *most*, past it the first *most* and "and N more",
    never "and 1 more": one more is named. An empty list is ""."""
    names = [str(n) for n in names]
    if not names:
        return ""
    if most is not None and len(names) > most + 1:
        return ", ".join(names[:most]) + f" and {len(names) - most} more"
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def plural(n, one: str, many: str = "") -> str:
    """*one* when *n* is 1, else *many* (by default *one* with an "s"): "line" or "lines", never
    "line(s)" (C901, W1's copy notes). A count that is not a number is said in the plural."""
    try:
        single = int(n) == 1
    except (TypeError, ValueError):
        single = False
    return one if single else (many or one + "s")


def counted(n, one: str, many: str = "") -> str:
    """*n* and its noun agreeing with it: "1 line", "3 lines", "0 lines" (`plural`)."""
    return f"{n} {plural(n, one, many)}"


def resolved(text, n) -> str:
    """*text* with each "(s)", "(es)" and "(ies)" marker settled by *n*: "line(s) sent" is
    "line sent" for 1 and "lines sent" otherwise, "entr(ies)" "entry" or "entries" (C901: a
    preview's unit, drawn beside its count, is written once with its marker)."""
    import re

    try:
        single = int(n) == 1
    except (TypeError, ValueError):
        single = False

    def settle(m):
        stem, suffix = m.group(1), m.group(2)
        if suffix == "ies":
            return stem + ("y" if single else "ies")
        return stem if single else stem + suffix

    return re.sub(r"([A-Za-z]+)\((s|es|ies)\)", settle, "" if text is None else str(text))
