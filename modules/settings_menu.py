"""Settings' side menu (the UX fork's step 11a, board settings-menu): every Settings page in two
groups, "This network" (the network the pages are for, with board H's picker to choose another,
Default among them) and "Mercury" (the installation's pages), each item a page at its own
address, the one shown marked. Built from the tables that already name the pages
(`settings_page.TABS`, `installation_settings.TABS`) and the picker's own model
(`settings_page.scope_bar`), so the menu, the pages and the picker cannot disagree. Drawn by
base.html beside every Settings page, and alone by `settings_v2.scope` when a network is
created or deleted."""

#: This network's pages beyond its settings tabs, in the menu's order: (key, words, endpoint).
NETWORK_PAGES = (("credentials", "Credentials", "v2.credentials"),
                 ("netbox", "NetBox", "netbox_v2.page"))
#: Mercury's pages beyond the installation's tabs.
MERCURY_PAGES = (("system_health", "System health", "v2.system_health"),)
#: The page an endpoint is, for the pages that are not a tab of a settings page.
_PAGE_OF = {ep: key for key, _w, ep in NETWORK_PAGES + MERCURY_PAGES}


def here(endpoint: str, tab: str = "") -> str:
    """The menu's key for the page at *endpoint* with its ``tab`` argument: a network's tab by
    its name (its first when none is asked), an installation tab as ``installation:<tab>``,
    another Settings page by its key; empty for a page the menu does not list."""
    from modules import installation_settings as I
    from modules import settings_page as S

    if endpoint in ("settings_v2.network", "settings_v2.index"):
        return tab if tab in dict(S.TABS) else S.TABS[0][0]
    if endpoint == "settings_v2.installation":
        return "installation:" + (tab if tab in dict(I.TABS) else I.TABS[0][0])
    return _PAGE_OF.get(endpoint, "")


def for_request() -> dict:
    """The menu for the page being drawn: its network the page's own (its address's, or its
    ``list`` argument), else the viewer's; its item from the endpoint and ``tab``."""
    from flask import request

    from modules.nsot import listref

    network = ((request.view_args or {}).get("list_name") or request.args.get("list") or
               listref.active().name)
    return view(network, here(request.endpoint or "", request.args.get("tab", "")))


def gone(network: str) -> str:
    """Why *network* has no pages, said beside its name, or empty for a network: deleted (a
    deletion is held, the page's own rule, Stage 5 step 6) or never a network."""
    from modules.nsot import listref

    if listref.exists(network):
        return ""
    from modules import network_admin
    return ("deleted: it has left every page" if network_admin.deletion(network) else
            "not a network")


def view(network: str, on: str) -> dict:
    """The menu for *network*'s pages with the item *on* marked: ``{"network", "gone" (why it
    has no pages, or empty), "marked" (*on*), "is_base" (it is Default), "scope" (the
    picker's model), "network_items",
    "mercury_items"}``, each item ``(key, words, href)``. A network that is none offers no
    pages of its own: nothing of it is read but its name."""
    from flask import url_for

    from modules import installation_settings as I
    from modules import settings_page as S

    why = gone(network)
    net = [] if why else [(t, w, url_for("settings_v2.network", list_name=network, tab=t))
                          for t, w in S.TABS if t not in S.OWN_TABS]
    net += [] if why else [(k, w, url_for(ep, list=network)) for k, w, ep in NETWORK_PAGES]
    mer = [(f"installation:{t}", w, url_for("settings_v2.installation", tab=t))
           for t, w in I.TABS]
    # Mercury's own pages name the menu's network too when it is one, so the menu drawn with
    # its page and the menu read again alone (another viewer's network active) are one menu.
    mer += [(k, w, url_for(ep, **({} if why else {"list": network})))
            for k, w, ep in MERCURY_PAGES]
    bar = S.scope_bar(network)
    return {"network": network, "gone": why, "marked": on, "is_base": bar["is_default"],
            "scope": {k: bar[k] for k in PICKER_KEYS},
            "network_items": net, "mercury_items": mer}


#: The keys of board H's model (`settings_page.scope_bar`) the menu's picker draws.
PICKER_KEYS = ("inheriting", "standalone", "differs", "inherits", "unreadable")
