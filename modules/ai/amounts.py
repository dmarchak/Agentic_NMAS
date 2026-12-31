"""Who sees AI amounts (C1953 part 3; PHASE8_PLAN 18.3 rule 10d; boards AI1 to AI3, decision 6).

A network says who sees what its AI costs: everyone who can make AI calls (its switch **AI:
amounts to admins only** off, the default, and the behaviour before it) or only the people who
hold the admin right (on; `identity.holds`, Settings › Installation › Access and identity,
Approval rights). The switch is the network's own, on its Settings card and named on Settings ›
AI (board AI3), read for the network the viewer is on (`list_settings.value`); a right that
names nobody is every verified person's, so the switch on with no admin named hides nothing.

**What a viewer without amounts sees:** the chip's colour and AI on or off, never a figure
(`spend_view.chip`'s ``amounts``); everywhere else each amount is replaced in place by
``(amount hidden)``, so the screen says that something is withheld and never draws a
different figure. The figures are hidden where they are DRAWN, never where they are kept: a
record and a refusal keep their amounts, so the switch decides what a person is shown, not who
may read the record. History's Download is made for a person as the screens are, so it
withholds them too (C4605, `history_export.amounts_seen`), saying so in the file.

**One place hides them** (`hide`, run on every v2 response by `install`'s after-request hook):
every amount a screen draws goes through `modules.money.usd`, whose shape is fixed ("$" and
digits, thousands grouped, a point and two or four places; the AI card's Test draws five), so
a response is matched on that shape, whether a template's `usd` filter wrote it or Python
built the words. A "$" not in that shape (a configuration's "$9$" hash form, a command's
"$interface") is no amount and is left.
"""

import logging
import re

log = logging.getLogger(__name__)

SETTING = "ai_amounts_admins_only"
HIDDEN = "(amount hidden)"

#: `money.usd`'s shape, widened to the one amount drawn without it (the AI card's Test, five
#: places): an optional sign, "$", digits grouped by thousands, a point and two to six places,
#: and no digit after, nor a point and a digit (a sentence's full stop after it is no part of
#: it).
AMOUNT = re.compile(r"-?\$\d{1,3}(?:,\d{3})*\.\d{2,6}(?!\d|\.\d)")


def admins_only(network: str) -> bool:
    """Whether *network* shows its AI amounts to admins only; a value it cannot read, or one
    not true or false, is on (hiding is the safe side of an unreadable choice), said in the
    log."""
    from modules import list_settings
    try:
        got = list_settings.value(network, SETTING, False)
    except Exception as exc:                          # noqa: BLE001 - said, and fails closed
        log.warning("ai amounts: %s's choice could not be read (%s): amounts hidden",
                    network, exc)
        return True
    return got is not False


def seen(network: str, viewer: str) -> bool:
    """Whether *viewer* sees *network*'s AI amounts: everyone does while its switch is off;
    while on, only a holder of the admin right (every verified person while it names nobody)."""
    if not admins_only(network):
        return True
    from modules import identity
    return bool(viewer) and identity.holds("admin", viewer)


def request_seen() -> bool:
    """`seen` for this request's viewer on the network they are on, asked once a request."""
    from flask import g

    if "nmas_amounts_seen" not in g:
        from modules import identity
        from modules.nsot import listref
        try:
            network = listref.active_name()
        except Exception:                             # noqa: BLE001 - no network: Default's
            network = "Default"
        g.nmas_amounts_seen = seen(network, identity.request_actor())
    return g.nmas_amounts_seen


def hide(text: str) -> tuple:
    """*text* with each amount replaced by `HIDDEN`, and how many were."""
    return AMOUNT.subn(HIDDEN, text)


def install(app) -> None:
    """Hide the amounts in every v2 page and fragment a viewer may not see them in: one
    after-request hook, after `routes.page_network`'s (its rewrite touches no amount)."""
    from flask import has_request_context, request

    @app.after_request
    def _amounts_only_to_those_who_see_them(response):
        if not has_request_context() or not request.path.startswith("/v2/"):
            return response
        if (response.mimetype != "text/html" or response.direct_passthrough
                or response.is_streamed):
            return response
        try:
            if request_seen():
                return response
        except Exception:                             # noqa: BLE001 - said, and fails closed
            log.warning("ai amounts: who sees them could not be read: hidden", exc_info=True)
        body = response.get_data(as_text=True)
        written, n = hide(body)
        if n:
            response.set_data(written)
        return response
