"""routes/self_healing_v2.py — Incidents › Self-healing, one control panel (the UX fork's step
9c, board self-healing, docs/boards/self-healing.html; on the interface proposal the operator
approved 2026-12-03).

One read, ``GET /v2/self-healing``, for the page's network (``list``), its tab by ``tab``:

- ``overview``: the control strip's switches (`modules/control_strip.py`, the control the
  Incidents page draws above its tabs), then the last 30 days and the categories
  (`modules/incidents_board.py`, the Incidents page's own strip and tiles, through the list's
  model);
- ``guards``: the network's Self-healing panel whole (`templates/v2/_heal.html`, its model
  `routes/heal_v2.panel`, the same its own fragment route draws), moved here from Settings,
  whose old address opens this tab;
- ``fixes``: today's Fixes page (`/v2/fixes`), under the same tabs: this address sends it there;
- ``runs``: History's timeline of self-healing (`/v2/history?kind=heal`), its region loaded in
  place.

It writes nothing and reaches no device; every control it draws posts the route that already
answers it. Draws the viewer through `identity.viewer()` and carries the strict policy.
"""

import logging

from flask import Blueprint, redirect, render_template, request, url_for

from modules.nav import SELF_HEALING_TABS
from routes.device_v2 import _page_ref, _strict, _who

log = logging.getLogger(__name__)

bp = Blueprint("self_healing_v2", __name__, url_prefix="/v2/self-healing")

#: The page's tabs, in order: (key, words), the sidebar's table's (modules/nav.py).
TABS = SELF_HEALING_TABS


@bp.app_template_global("self_healing_tabs")
def self_healing_tabs() -> tuple:
    """`TABS`, for `_self_healing_tabs.html` wherever it is drawn (this page and Fixes)."""
    return TABS


@bp.route("", methods=["GET"])
def page():
    """The control panel's tab for the page's network; an unknown tab is the Overview."""
    from modules import server_timing

    ref = _page_ref()
    tab = request.args.get("tab") or "overview"
    if tab == "fixes":
        return redirect(url_for("fixes_v2.page", list=ref.name), code=302)
    if tab not in dict(TABS):
        tab = "overview"
    ctx = {}
    if tab == "overview":
        from modules import control_strip, incidents_list
        with server_timing.timed("control strip"):
            ctx["strip"] = control_strip.view(ref.name)
        # The list's model, as the Incidents page builds it, carrying only what the Overview
        # draws of it: its 30 days and categories, its network, and what could not be read.
        p = incidents_list.page(ref.name, "open", "", "")
        ctx["p"] = {k: p[k] for k in ("board", "network", "unreadable") if k in p}
    elif tab == "guards":
        from routes.heal_v2 import panel
        ctx["heal"] = panel(ref.name)
    with server_timing.timed("render"):
        html = render_template("v2/self_healing.html", who=_who(), active_nav="self_healing",
                               tab=tab, network=ref.name, **ctx)
    return _strict(html)
