"""routes/network_v2.py — the network picker in every v2 page's top bar (board N, approved
2026-10-05).

"Network <name>" opens a searchable list, the person's recent networks first, each with its mode
(Default the base, standalone, inheriting, differing from Default, or its settings unreadable).
Choosing one records it for that verified person only (`modules/network_choice.py`; with no
verified person it makes the installation's current network, C2559, and the note says so) and opens
the same kind of page for that network, its address carrying ``?list=``; a device page opens
that network's Devices. The list is read when the picker is opened, never on every page.
"""

import logging
from urllib.parse import quote, urlsplit

from flask import Blueprint, make_response, redirect, render_template, request

from routes.device_v2 import _strict

log = logging.getLogger(__name__)

bp = Blueprint("network_v2", __name__, url_prefix="/v2/network")

#: Pages that belong to one device: choosing another network opens that network's Devices.
_DEVICE_PAGES = ("/v2/device/", "/v2/pending/", "/v2/retired/")


def rows(viewer_actor: str, q: str = "") -> list:
    """``[{"name", "mode", "recent"}]``: the person's recent networks first (newest first),
    then every other one by name; filtered by *q* (any part of the name, any case)."""
    from modules import integration_groups as IG
    from modules import list_settings as L
    from modules import network_choice
    from modules import settings_page

    bar = settings_page.scope_bar("")
    words = {}
    for key, said in (("standalone", "standalone"), ("differs", "differs from Default"),
                      ("inherits", "inherits")):
        for r in bar[key]:
            words[r["name"]] = said
    for name in bar["unreadable"]:
        words[name] = "its settings cannot be read"
    # Only the networks the registry holds: the base among them as the base, never a "Default"
    # an installation does not have.
    from modules.nsot import listref

    modes = {n: ("the base" if L.is_default(n) else words.get(n, "inherits"))
             for n in IG.network_names() if listref.exists(n)}
    recent = [n for n in network_choice.of(viewer_actor)["recent"] if n in modes]
    ordered = recent + sorted((n for n in modes if n not in recent), key=str.lower)
    needle = (q or "").strip().lower()
    return [{"name": n, "mode": modes[n], "recent": n in recent}
            for n in ordered if needle in n.lower()]


#: A page whose PATH names its network: choosing another opens the chosen one's page, since the
#: same path with another network's ``?list=`` names two networks (W2, 2026-10-16: the picker on
#: ``/v2/settings/network/W2 walk`` reloaded it with ``?list=Default``, and the label kept
#: naming W2 walk while the picker had Default).
_NETWORK_PATH = "/v2/settings/network/"


def target(next_path: str, name: str) -> str:
    """Where a choice goes: the same v2 page for *name* (a device's page: its Devices; a
    network's settings: the chosen network's), only ever a path on this app."""
    path = urlsplit(next_path or "").path
    if not path.startswith("/v2/") or path.startswith("//"):
        path = "/v2/"
    if path.startswith(_DEVICE_PAGES):
        path = "/v2/devices"
    if path.startswith(_NETWORK_PATH):
        return f"{_NETWORK_PATH}{quote(name, safe='')}"
    return f"{path}?list={quote(name)}"


@bp.app_context_processor
def _page_network():
    """Every v2 page's top bar names its network: the page's own ``list_name`` when it passes
    one (an explicit value always wins over this), else the page's network (`listref.active`).
    Settings › Installation passed none, and its top bar drew an empty name."""
    from flask import has_request_context

    if not has_request_context() or not request.path.startswith("/v2/"):
        return {}
    try:
        from modules.nsot import listref

        return {"list_name": listref.active_name(), "deleted_network": _deleted_network()}
    except Exception:                                 # noqa: BLE001 (a page still draws)
        log.warning("network_v2: the page's network could not be read", exc_info=True)
        return {"list_name": "(unreadable)"}


def _deleted_network() -> str:
    """The network a page reached from a deleted network's address names (C1190,
    `list_param.DELETED_KEY`), when that network WAS deleted; else "". A name typed into the
    address that was never a network, or is one now, says nothing."""
    from modules import network_admin
    from routes.list_param import DELETED_KEY

    name = (request.args.get(DELETED_KEY) or "").strip()
    return name if name and network_admin.is_deleted(name) else ""


def _viewer_actor() -> str:
    from modules import identity

    ident = identity.viewer()
    return ident.actor if getattr(ident, "kind", "") == "person" else ""


@bp.route("/picker", methods=["GET"])
def picker():
    """The picker's body: a search box and the list, read now."""
    from modules import network_choice

    return _strict(render_template("v2/_network_picker.html",
                                   rows=rows(_viewer_actor(), request.args.get("q", "")),
                                   next=request.args.get("next", "/v2/"),
                                   current=_current(), own=network_choice.choice_is_own()))


@bp.route("/picker/items", methods=["GET"])
def picker_items():
    """The list alone, filtered by the search box."""
    return _strict(render_template("v2/_network_picker_items.html",
                                   rows=rows(_viewer_actor(), request.args.get("q", "")),
                                   next=request.args.get("next", "/v2/"),
                                   current=_current()))


@bp.route("/label", methods=["GET"])
def label():
    """The top bar's label alone, read again when a network is created or deleted (`lists`):
    *shown* is the network the page was drawn for. A network deleted since is said as deleted,
    never named as the one the page shows (W2, 2026-10-16: after W2 walk's delete the top bar
    still read "W2 walk")."""
    from modules.nsot import listref

    name = _current()
    return _strict(render_template("v2/_network_label.html", list_name=name,
                                   gone=not listref.exists(name)))


def _current() -> str:
    """The network the picker's PAGE shows, by name: the ``shown`` its top bar sends (the
    label's own value, so the picker marks what the label names, C874), else this request's
    (`listref.active_name`). Drawing it builds no ref, so it creates no folder."""
    from modules.nsot import listref

    return (request.args.get("shown") or "").strip() or listref.active_name()


@bp.route("/choose", methods=["POST"])
def choose():
    """Record the verified person's choice, then open the same kind of page for it."""
    from html import escape

    from modules import identity, network_choice
    from modules.nsot import listref

    name = (request.form.get("name") or "").strip()
    if not name or not listref.exists(name):
        return _strict(f'<p class="notice notice-danger">There is no network '
                       f'{escape(repr(name))}: nothing was chosen.</p>', 404)
    name = listref.resolve(name).name
    try:
        # A verified person's own choice; with no verified person, the installation's current
        # network, recorded (C2559, `network_choice.choose_for_request`).
        network_choice.choose_for_request(name)
    except (network_choice.Unreadable, ValueError) as exc:
        return _strict(f'<p class="notice notice-danger">Not chosen: {escape(str(exc))}.</p>',
                       409)
    where = target(request.form.get("next", ""), name)
    if request.headers.get("HX-Request"):
        resp = make_response("", 204)
        resp.headers["HX-Redirect"] = where
        return resp
    return redirect(where, code=303)
