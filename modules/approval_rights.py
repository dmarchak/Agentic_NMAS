"""Settings › Installation › Access and identity's Approval rights card (C3776): who holds the
self-healing and admin rights, read and changed one person at a time.

The rights themselves are `modules/identity.py`'s (`LISTED_RIGHTS`, `right_refusal`, `holds`):
this module only draws the setting that names their holders (`access_rights`) and writes it
(`settings_schema.write_settings`, under the settings lock), recorded in the installation's
settings record. A right that names nobody is every verified person's.

**Who may change it:** a verified person who holds the admin right (`identity.right_refusal`,
the one chokepoint); while that right names nobody, any verified person.

**Nothing is typed:** the people offered are those Mercury has met (`people_met`: a person's
first visit keeps their time zone), so a right is never given to a misspelled identity that
no sign-in will ever match.

**Refused, with nothing changed:** a change drawn before somebody else's; naming the admin
right's first holder as anyone but yourself, and removing yourself from it while others hold
it (either would take the right to undo it from the person pressing); settings that cannot be
written.
"""

import hashlib
import json
import logging

log = logging.getLogger(__name__)

SETTING = "access_rights"

#: Each right as the card names it: its name, and what a person who holds it may do.
WORDS = {
    "self_healing": ("Self-healing", "save a fix from a run, and set one Automatic"),
    "admin": ("Admin", "save a reusable action, add a shape to the rule for raw lines, and "
                       "change this card"),
}


class Refused(ValueError):
    """A change not made; the message says why, both sides named."""


def people_met(*also) -> list:
    """Every person Mercury has met, by identity: those whose time zone it keeps (a first visit
    keeps it), those who set a display name, every holder named now, and *also*. A READ."""
    from modules import display_names, identity, time_zones

    met = set(time_zones.known()) | set(display_names.known()) | set(a for a in also if a)
    for right in identity.LISTED_RIGHTS:
        met |= set(identity.holders(right))
    return sorted(a for a in met if not identity.is_ai(a))


def drawn_of(holders) -> str:
    """What a right's form carries of the holders it was drawn with: a digest, never their
    identities."""
    return hashlib.sha256(json.dumps(sorted(holders)).encode("utf-8")).hexdigest()[:16]


def _automatic() -> dict:
    """The fixes set Automatic, by who set each: ``{"readable", "by": [(shown, count,
    holds)]}``. One runs by itself only while that person *holds* the self-healing right."""
    from modules import display_names, identity
    from modules.nsot import saved_plans

    try:
        counted = saved_plans.automatic_by()
    except Exception as exc:                                    # noqa: BLE001 (said on the card)
        log.warning("approval rights: the saved fixes could not be read (%s)",
                    type(exc).__name__)
        return {"readable": False, "by": []}
    return {"readable": True,
            "by": [(display_names.shown(who), n, identity.holds("self_healing", who))
                   for who, n in sorted(counted.items())]}


def view(viewer: str, refusal: str = "") -> dict:
    """What the card draws for *viewer* (a verified person's actor, or ""); *refusal* is why
    they may not change it, or "". ``{"rights": [...], "refusal", "automatic"}``; a person is
    drawn by display name and named on a form by a key. A READ."""
    from modules import display_names, identity

    met = people_met(viewer)

    def person(actor):
        return {"key": display_names.person_key(actor), "shown": display_names.shown(actor),
                "identity": actor, "you": actor == viewer}

    rights = []
    for right in identity.LISTED_RIGHTS:
        held = identity.holders(right)
        name, may = WORDS[right]
        # The admin right's first holder is the person pressing (`change` refuses another).
        offered = [a for a in met if a not in held
                   and (right != "admin" or held or a == viewer)]
        rights.append({"right": right, "name": name, "may": may, "everyone": not held,
                       "drawn": drawn_of(held), "offered": [person(a) for a in offered],
                       "holders": [dict(person(a), last=len(held) == 1,
                                        kept=right == "admin" and a == viewer and len(held) > 1)
                                   for a in sorted(held)]})
    return {"rights": rights, "refusal": refusal, "automatic": _automatic()}


def change(right: str, key: str, *, add: bool, drawn: str, actor: str, actor_verified: str,
           person: bool) -> dict:
    """Give *right* to (or, not *add*, take it from) the person *key* names, as *actor*:
    ``{"right", "shown", "you", "added", "everyone", "recorded", "record_error"}``. Raises
    `Refused`. The holders are compared with *drawn* (`drawn_of`) and written under one hold of
    the settings lock."""
    from modules import display_names, identity
    from modules.config import settings_lock
    from modules.installation_settings import _record
    from modules.settings_schema import get_setting, write_settings

    if right not in WORDS:
        raise Refused(f"{right or 'no right'} is none of the rights this card sets "
                      f"({', '.join(WORDS)})")
    name = WORDS[right][0]
    with settings_lock():
        why = identity.right_refusal("admin", actor=actor, actor_verified=actor_verified,
                                     person=person)
        if why:
            raise Refused(why.removeprefix("Refused: "))
        held = identity.holders(right)
        if drawn != drawn_of(held):
            raise Refused(f"the {name} right's holders changed since this card was drawn; it is "
                          "drawn again here")
        who = next((a for a in (people_met(actor) if add else held)
                    if display_names.person_key(a) == key), "")
        if not who:
            raise Refused("the person chosen is nobody "
                          + ("Mercury has met" if add else f"who holds the {name} right"))
        if add and who in held:
            raise Refused(f"{display_names.shown(who)} already holds the {name} right")
        if right == "admin" and add and not held and who != actor:
            raise Refused(f"naming {display_names.shown(who)} first would take the Admin right "
                          "from you, and only they could give it back: name yourself first")
        if right == "admin" and not add and who == actor and len(held) > 1:
            raise Refused("another holder of the Admin right removes you, not you: you could "
                          "not undo it")
        new = sorted(held + [who]) if add else [a for a in held if a != who]
        table = {k: list(v) for k, v in (get_setting("access_rights", {}) or {}).items() if v}
        table.pop(right, None)
        if new:
            table[right] = new
        out = write_settings({SETTING: table}, actor=actor)
    if not out.get("ok"):
        raise Refused(str(out.get("error") or "the settings file could not be written"))
    kept = _record({"kind": "approval_right", "right": right, "actor": actor,
                    "actor_verified": actor_verified, "person": who,
                    "change": "given" if add else "taken", "holders": new,
                    "fields": [SETTING]})
    return {"right": name, "shown": display_names.shown(who), "you": who == actor, "added": add,
            "everyone": not new, "first": add and not held, "recorded": kept["recorded"],
            "record_error": kept.get("record_error", "")}
