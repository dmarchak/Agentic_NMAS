"""The sidebar's shape: Mercury's nine destinations, each named for the job it does, and the
pages each holds as its sub-items (docs/UX_FORK.md, "The nine destinations"; C4452).

One home for the sidebar: base.html draws these tables and nothing else, and a page says where
it sits only by the `active_nav` it already passes. A page moves in the navigation, never in
the URL space, so every address keeps working.

`NAV_TABS` are the destinations drawn at the top of the sidebar, `FOOT_TABS` the two at its
foot, `SUB_TABS` the pages a destination holds, drawn beneath it while it is the active one.
Each row is ``(key, label, icon, endpoint, url_args)``; a sub-item adds the destination it
belongs to and the `active_nav` values it answers for. tests/manual_controls.py reads every
label here as a navigation word (a module-level ``*TABS`` table).
"""

#: The destinations, in the sidebar's order.
NAV_TABS = (
    ("home", "Home", "home", "v2.landing", {}),
    ("devices", "Devices", "devices", "v2.devices", {}),
    ("map", "Map", "topology", "topology_v2.page", {}),
    ("incidents", "Incidents", "incidents", "incidents_v2.page", {}),
    ("monitoring", "Monitoring", "monitoring", "v2.monitoring_overview", {}),
    ("configuration", "Configuration", "intent", "intent_layers_v2.page", {}),
    ("activity", "Activity", "history", "v2.history_page", {}),
    ("services", "Services", "services", "dhcp_v2.page", {}),
)

#: The foot of the sidebar.
FOOT_TABS = (
    ("help", "Help", "help", "v2.help_page", {"slug": "getting-started"}),
    ("settings", "Settings", "settings", "settings_v2.index", {}),
)

#: The pages a destination holds: (key, label, icon, endpoint, url_args, destination,
#: the active_nav values it answers for). A destination with one page draws no sub-items.
SUB_TABS = (
    ("devices", "All devices", "devices", "v2.devices", {}, "devices", ("devices",)),
    ("show_commands", "Run commands", "show", "reads_v2.show_commands", {}, "devices",
     ("show_commands",)),
    ("incidents", "Incidents", "incidents", "incidents_v2.page", {}, "incidents", ("incidents",)),
    # The fork's step 9c (board self-healing): one control panel, its Fixes tab the Fixes page.
    ("self_healing", "Self-healing", "heal", "self_healing_v2.page", {}, "incidents",
     ("self_healing", "fixes")),
    # The fork's step 10a (board monitoring-overview): the page opens on its Overview, and
    # every Monitoring tab (Overview, Dashboards, Alerts, Coverage, Profile) answers here.
    ("monitoring", "Monitoring", "monitoring", "v2.monitoring_overview", {}, "monitoring",
     ("monitoring",)),
    # 10b (board monitoring-explore): Explore opens the metrics builder, its question a
    # sentence; History › Query's questions, still at their address, answer here too.
    ("query", "Explore", "search", "v2.history_ask_metrics", {}, "monitoring", ()),
    ("logs", "Logs", "logs", "logs_v2.page", {}, "monitoring", ("logs",)),
    ("intent", "Intent", "intent", "intent_layers_v2.page", {}, "configuration", ("intent",)),
    ("templates", "Templates", "templates", "templates_v2.page", {}, "configuration",
     ("templates",)),
    ("baselines", "Fleet snapshots", "history", "v2.history_page", {"tab": "baselines"},
     "configuration", ()),
    ("dhcp", "DHCP", "dhcp", "dhcp_v2.page", {}, "services", ("dhcp",)),
    ("sdn", "SDN", "sdn", "sdn_v2.page", {}, "services", ("sdn",)),
    ("settings", "General", "settings", "settings_v2.index", {}, "settings", ("settings",)),
    ("credentials", "Credentials", "credentials", "v2.credentials", {}, "settings",
     ("credentials",)),
    ("netbox", "NetBox", "netbox", "netbox_v2.page", {}, "settings", ("netbox",)),
    ("system_health", "System health", "heal", "v2.system_health", {}, "settings",
     ("system_health",)),
)

#: Incidents › Self-healing's tabs, in order: (key, words) (the fork's step 9c, board
#: self-healing). Fixes is its own page, drawn under the same tabs; the settings index names
#: the Guards tab by these words.
SELF_HEALING_TABS = (("overview", "Overview"), ("fixes", "Fixes"), ("guards", "Guards"),
                     ("runs", "Runs"))

#: An `active_nav` that names a destination outright (its page is the destination's only one).
_DESTINATION_OF = {"attention": "home", "topology": "map", "history": "activity",
                   "help": "help"}


def where(active_nav: str, path: str = "", tab: str = "") -> tuple:
    """``(destination, sub_item)`` for a page: its `active_nav`, its path and its ``tab``
    argument. History's Query and Baselines tabs are Monitoring's Explore and Configuration's
    Baselines; the rest of History is Activity. An unknown `active_nav` marks nothing."""
    if active_nav == "history":
        if tab == "query" or path.startswith("/v2/history/query"):
            return "monitoring", "query"
        if tab == "baselines":
            return "configuration", "baselines"
        return "activity", ""
    for key, _label, _icon, _ep, _args, dest, navs in SUB_TABS:
        if active_nav in navs:
            return dest, key
    return _DESTINATION_OF.get(active_nav, ""), ""


def subs(destination: str) -> list:
    """The sub-items a destination draws beneath it, in order; none for a one-page one."""
    rows = [r for r in SUB_TABS if r[5] == destination]
    return rows if len(rows) > 1 else []
