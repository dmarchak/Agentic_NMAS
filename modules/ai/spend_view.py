"""What the top bar's AI chip and its spend panel draw (boards AI1, `AiChip`, and AI2,
`AiSpendPanel`, the mockups canvas's page "C1843: AI cost safety", signed off under the Phase 7
mode 2026-10-27; PHASE8_PLAN 18.3 rules 8 and 10a, 10b; CLAUDE.md, "AI spend is shown where
people work").

Every figure is `modules.ai.spend`'s, so what a screen says and what the gateway counts cannot
disagree; this module only shapes it into exactly what the two templates draw (every key it
returns is drawn: tests/test_v2_context_is_drawn.py).

**The chip** is asked on every v2 page (`base.html`'s top bar, by htmx after the page loads)
and again on `ai_calls` and `settings`: `spend.chip`, today's window of the record of AI calls
and the settings, never a provider request and never per device. **The panel** is asked only
when it is opened, and again on `ai_calls` while it is open: `spend.panel`, one window of at
most 31 days. Calls in flight (`modules/ai/reservations.py`) are not drawn: a reservation lives
for the seconds a call takes, and its cost is counted when the call is recorded.

**Who sees amounts** (board AI1's case 7, decision 6) is not built: every viewer sees the
amounts, which is decision 6's default (C1953; docs/STANDING_APPROVAL_LOG.md).
"""
import datetime
import logging

from modules import money as _money

log = logging.getLogger(__name__)

#: The month names the panel says its month by (never the host's locale).
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")
#: Where an admin turns a background feature on, changes its caps, or allows hosted AI.
SETTINGS_AI_HREF = "/v2/settings/installation?tab=ai"


def _pct(ratio):
    """A fraction as a whole percentage, or None."""
    return None if ratio is None else int(round(ratio * 100))


def _bar(ratio) -> int:
    """A fraction as a bar's width in percent, 0 to 100."""
    return 0 if ratio is None else max(0, min(100, int(round(ratio * 100))))


def _is_off() -> bool:
    """AI is off as the chip reads it (`spend.hosted_on`): hosted AI not allowed, or no key."""
    from modules.ai import spend

    return not spend.hosted_on()


def _why_off() -> str:
    """Why the chip says AI off: hosted AI not allowed, or no provider key."""
    from modules.ai import gateway

    allowed = gateway.hosted_allowed()
    if not allowed["allowed"]:
        return ("Hosted AI is off: an admin allows it on Settings › Installation › AI, "
                "the AI (hosted) card, with a recorded reason.")
    return ("Hosted AI is allowed, but no provider key is set: an admin enters one on Settings "
            "› Installation › AI, the AI (hosted) card.")


def _unavailable() -> str:
    """The provider's workspace usage limit while it is held (C2084), in the words every AI
    screen shares, as the panel's note above what was spent; "" when none is held."""
    from modules.ai import provider_limit

    hold = provider_limit.holding()
    # C3290: its moment an instant, drawn in the viewer's zone by the panel (`times`).
    return f"{provider_limit.said(hold)['screen']}." if hold else ""


def feature_words(name: str) -> str:
    """An AI feature in words: a background one's (`background.FEATURES`' *words*, as Settings ›
    AI lists it), else the control a person presses for it (`controls.CONTROLS`, "Ask in
    words"; two controls of one task both named), else its own name."""
    from modules.ai import background, controls

    own = (background.FEATURES.get(name) or {}).get("words")
    pressed = dict.fromkeys(c["words"] for c in controls.CONTROLS.values()
                            if c.get("task") == name)
    return own or " or ".join(pressed) or name


def background_on_words(pairs) -> str:
    """Which background features are on, by name and network (C2123): "The SDN loop
    classifies each detection with AI, on Lab", each joined by "; ", or "" with none on (the
    chip's own "0 background on" says that)."""
    return "; ".join(f"{feature_words(f)}, on {network_name(n)}" for n, f in pairs or [])


def chip(now=None, amounts=True) -> dict:
    """The chip, as drawn: ``{"state", "level", "text", "short", "label", "title", "no_cap"}``.
    *text* follows the chip's "AI" mark ("$0.42 today · 0 background on", "AI off",
    "unavailable until 1 Nov 00:00 UTC" (C2084), "AI spend unknown"); *short* is its
    phone-width form ("$0.42", "off", "unavailable", "unknown"), which moves the
    background count into the panel; *label* is `spend.chip`'s words whole; *title* the
    figure's provenance, on hover. Never blank: a read that raises is drawn as unknown.
    With a background feature on, *title* and *label* end naming each, with its network
    (C2123); the bar has no room for the names (test_v2_layout_in_a_browser measures it at
    its widest), so the text keeps the count. With *amounts* false (a viewer the network shows
    no amounts to, `modules.ai.amounts.request_seen`) an "on" chip reads "on · N background on"
    and its colour, never a figure, and its hover says why (C1953 part 3)."""
    out = _chip(now)
    pairs = out.pop("background", None) or []
    if not amounts and out["state"] == "on":
        # C1953 part 3: a viewer this network shows no amounts to reads AI on and the colour,
        # never a figure, and why (`modules.ai.amounts`).
        out.update(text=f"on · {len(pairs)} background on", short="on",
                   label=f"AI on · {len(pairs)} background on; amounts are shown to admins only",
                   title=AMOUNTS_HIDDEN)
    named = background_on_words(pairs)
    if named:
        out["title"] = f"{out['title']} {len(pairs)} background on: {named}."
        out["label"] = f"{out['label']}; background on: {named}"
    return out


#: The chip's hover for a viewer who sees no amounts (C1953 part 3).
AMOUNTS_HIDDEN = ("This network shows what AI costs to its admins only (its Settings card "
                  "AI: who sees amounts). The colour still says how near today's spend is to "
                  "the day cap: amber from half of it, red from 80%.")


def _chip(now=None) -> dict:
    from modules.ai import calls, profiles, spend

    now = now or datetime.datetime.now(datetime.timezone.utc)
    try:
        c = spend.chip(now)
    except Exception as exc:                                    # noqa: BLE001 (said, in red)
        log.exception("ai spend: the chip could not be read")
        c = {"state": "unreadable", "level": "red", "error": f"{type(exc).__name__}: {exc}",
             "words": "AI spend unknown: the record of AI calls cannot be read",
             "no_cap": False}
    out = {"state": c["state"], "level": c["level"], "label": c["words"],
           "no_cap": bool(c.get("no_cap")) and c["state"] == "on",
           "background": c.get("background") or []}
    if c["state"] == "off":
        return dict(out, text="AI off", short="off",
                    title=_why_off() + " Nothing is sent to a model.")
    if c["state"] == "unavailable":
        # The provider's workspace usage limit (C2084): its words, the provider's own, and
        # what lifts it, on hover.
        u = c["unavailable"]
        return dict(out, text=c["words"][len("AI "):], short="unavailable", title=(
            f"{u['screen']}. The provider refused a call: “{u['provider']}”. Until then "
            "Mercury refuses every AI call itself, without asking the provider; the AI "
            "(hosted) card's Test still asks, and any answer clears it."))
    if c["state"] == "unreadable":
        return dict(out, text="AI spend unknown", short="unknown", title=(
            f"The record of AI calls could not be read ({c.get('error') or 'no reason given'}), "
            "so today's spend is unknown, and every AI call is refused until it can be read. "
            "It is never drawn as $0."))
    usd, cap, zone = c["usd_today"], c["day_cap"], calls.boundary()
    of_cap = (f"of the day cap {_money.usd(cap)} ({_pct(spend._ratio(usd, cap))}%)" if cap is not None
              else "with no day cap set (an admin chose no cap)")
    n = c.get("calls_today", 0)
    title = (f"{_money.usd(usd)} in {n} call{'' if n == 1 else 's'} since midnight {zone} (the day "
             f"cap's boundary), {of_cap}. Read from the record of AI calls at "
             # C3290: the instant; the chip draws its hover in the viewer's zone.
             f"{now.astimezone(datetime.timezone.utc):%Y-%m-%dT%H:%M:%SZ}, priced from "
             f"Mercury's table as of "
             f"{profiles.PRICES_AS_OF}; the provider bills what is spent.")
    return dict(out, text=c["words"][len("AI "):], short=f"{_money.usd(usd)}", title=title)


def network_name(slug: str) -> str:
    from modules.nsot import listref

    try:
        return listref.display_name(slug)
    except Exception:                                           # noqa: BLE001 (named as stored)
        return slug


def _feature(f: dict) -> dict:
    """One background feature on, as the panel draws it (`spend.feature_summaries`' row)."""
    from modules.ai import background

    spec = background.FEATURES.get(f["feature"]) or {}
    caps, spent = f["caps"], f["spent"]
    est = (f.get("estimate") or {}).get("usd_per_day")
    stopped = "month" if f["stopped"]["month"] else "day" if f["stopped"]["day"] else ""
    # At a glance (C2123): what it is, where, its trigger, today against its day cap and its
    # estimate against actual. Its month, its caps' history and who turned it on are Settings
    # › AI's, one link away.
    return {
        "network": f["network"], "network_name": network_name(f["network"]),
        "name": f["feature"], "words": f["words"], "trigger_words": f["trigger_words"],
        "per_finding": int(spec.get("calls_per_finding") or 1),
        "day_usd": spent["day_usd"], "day_cap": caps["day"],
        "day_pct": _pct(f["fractions"]["day"]),
        "warning": f["warning"], "stopped": stopped,
        "stopped_at": f["stopped_at"][stopped] if stopped else None,
        "estimate_usd": est, "actual_usd": f["actual_usd_per_day"],
        "actual_days": f["actual_days"], "ratio_pct": _pct(f["ratio"]),
    }


def panel(viewer: str = "", now=None) -> dict:
    """The spend panel, as drawn (board AI2), from `spend.panel`: ``{"state", "hosted", ...}``.
    *state* "ok", or "unreadable" with *error* and the background features on (each with Turn
    off: turning a feature off needs no spend figure). *hosted* is "" while hosted AI is
    allowed, a key is set and the provider's workspace usage limit is not held, else why AI is
    off, or unavailable until when (C2084); the panel still draws what was spent."""
    from modules.ai import background, profiles, spend

    now = now or datetime.datetime.now(datetime.timezone.utc)
    hosted = _why_off() if _is_off() else _unavailable()
    base ={"hosted": hosted, "prices_as_of": profiles.PRICES_AS_OF,
            "settings_href": SETTINGS_AI_HREF}
    try:
        p = spend.panel(viewer, now=now)
    except Exception as exc:                                    # noqa: BLE001 (said in place)
        log.exception("ai spend: the panel could not be read")
        p = {"state": "unreadable", "error": f"{type(exc).__name__}: {exc}"}
    if p["state"] == "unreadable":
        on = [{"network": n, "network_name": network_name(n), "name": name,
               "words": (background.FEATURES.get(name) or {}).get("words", name)}
              for n, name, _e in background.enabled()]
        return dict(base, state="unreadable", error=p.get("error") or "no reason given",
                    features_on=on)
    cap, month = p["day_cap"], p["month"]
    usd = p["usd_today"]
    ratio = spend._ratio(usd, cap)
    kinds = p["by_kind_today"]
    runs_n = len(p["runs_today"])
    background_n = len({(f["network"], f["feature"]) for f in p["features"]})
    day = datetime.date.fromisoformat(p["today"])
    last = datetime.date(day.year, day.month, month["days"])
    m_ratio = spend._ratio(month["usd"], month["cap"])
    proj_ratio = spend._ratio(month["projection"], month["cap"])
    return dict(
        base, state="ok",
        today={"usd": usd, "calls": p["calls_today"], "cap": cap, "pct": _pct(ratio),
               "level": spend._level(ratio), "bar": _bar(ratio), "mine": p["mine_today"],
               "resets": p["resets"]},
        # One line each (C2123): an evaluation run is counted here and drawn in History, never
        # listed (176 runs on 2026-10-28 ran the panel past the screen).
        kinds=[{"words": "People's presses", "usd": kinds.get("person", 0.0)},
               {"words": (f"Background, {background_n} feature{'' if background_n == 1 else 's'}"
                          " on" if background_n else "Background, none on"),
                "usd": kinds.get("background", 0.0)}],
        evaluations={"words": f"Evaluations, {runs_n} run{'' if runs_n == 1 else 's'}",
                     "usd": kinds.get("evaluation", 0.0)},
        average={"week": p["average"][7], "month": p["average"][spend.WINDOW_DAYS]},
        month={"name": MONTHS[day.month - 1], "elapsed": month["elapsed_days"],
               "days": month["days"], "usd": month["usd"], "cap": month["cap"],
               "basis": month["cap_basis"], "projection": month["projection"],
               "last_day": f"{last.day} {MONTHS[last.month - 1]}",
               "bar": _bar(m_ratio), "bar_projected": max(0, _bar(proj_ratio) - _bar(m_ratio))},
        features=[_feature(f) for f in p["features"]])


#: The ranges the spend history offers, in whole days with today.
HISTORY_DAYS = (7, 30)
#: The most people, jobs or features one table names; the rest are counted.
HISTORY_ROWS = 20


def _who(row: dict) -> tuple:
    """Who or what a call is put down to in the spend history: ``(kind, name)``, a person by
    their identity, a background job by its feature, every evaluation run as one."""
    from modules.ai import spend

    trig = spend.trigger_of(row)
    kind = trig.get("kind") or ""
    if kind == "person":
        return kind, str(trig.get("by") or row.get("actor") or "")
    if kind == "background":
        return kind, str(trig.get("feature") or row.get("feature") or "")
    return (kind, "") if kind == "evaluation" else ("", "")


def history(network: str = "", days: int = 30, zone=None, now=None, rows=None) -> dict:
    """The spend history (board AI4, `AiSpendHistory`): what AI cost over the last *days* whole
    days, today included, by feature, by who or what asked, and by day, *zone*'s days (a
    tzinfo). *network* one network's calls, "" every network's. ``{"state": "ok" |
    "unreadable", "error", "days", "total", "features", "who", "by_day", "quiet_days"}``, each
    row with its calls, its dollars and its share of the largest; the days with no call are
    counted, never listed. The record of AI calls alone, its kept
    rows (`calls.kept_all`): no provider request. A call that joined another's answer cost
    nothing and is not counted, as the panel counts. Grouped from the rows as kept, never
    through the download's own (`history_export.calls`), which masks every field of every row
    (1.6 s for 1,391 calls on the host, 2026-12-20)."""
    from modules import history_export as E

    days = days if days in HISTORY_DAYS else HISTORY_DAYS[-1]
    out = {"state": "ok", "error": "", "days": days, "total": {"usd": 0.0, "calls": 0},
           "features": {"rows": [], "more": 0}, "who": {"rows": [], "more": 0}, "by_day": [],
           "quiet_days": days}
    got, counted = _counted_calls(network, days, zone, now, rows)
    if got["state"] == "unreadable":
        return dict(out, state="unreadable", error=got.get("error") or "no reason given")
    by = {"feature": {}, "who": {}, "day": {}}
    for r in got.get("rows") or []:
        if not counted(r):
            continue
        usd = float(r.get("cost_usd") or 0)
        out["total"]["usd"] += usd
        out["total"]["calls"] += 1
        for kind, key in (("feature", str(r.get("feature") or "")), ("who", _who(r)),
                          ("day", E._day(r.get("at"), zone))):
            cell = by[kind].setdefault(key, {"usd": 0.0, "calls": 0})
            cell["usd"] += usd
            cell["calls"] += 1

    def drawn(groups, key, name) -> dict:
        """One row of *groups*, its bar its share of the group's largest."""
        cell = groups[key]
        top = max((c["usd"] for c in groups.values()), default=0.0)
        return dict(name, usd=cell["usd"], calls=cell["calls"],
                    bar=_bar(cell["usd"] / top if top else None))

    def ranked(groups, name) -> dict:
        keys = sorted(groups, key=lambda k: (-groups[k]["usd"], str(k)))
        return {"rows": [drawn(groups, k, name(k)) for k in keys[:HISTORY_ROWS]],
                "more": max(0, len(keys) - HISTORY_ROWS)}

    out["by_day"] = [drawn(by["day"], d, {"day": d}) for d in sorted(by["day"], reverse=True)]
    out["quiet_days"] = days - len(out["by_day"])
    return dict(out, features=ranked(by["feature"], lambda k: {"feature": k}),
                who=ranked(by["who"], lambda k: {"kind": k[0], "name": k[1]}))


def _counted_calls(network, days, zone, now, rows):
    """``(got, counted)``: the record of AI calls as kept (*rows*, or `calls.kept_all`), and
    whether one of its rows is a call the spend history counts: a call, not a use row, that
    joined no other's answer, made within the last *days* of *zone*'s days, today included,
    on *network* ("" every network's)."""
    from modules import history_export as E
    from modules.ai import calls

    got = rows if rows is not None else calls.kept_all(copies=False)
    now = now or datetime.datetime.now(datetime.timezone.utc)
    today = now.astimezone(zone).date()
    rng = E.parse_range((today - datetime.timedelta(days=days - 1)).isoformat(),
                        today.isoformat(), now.timestamp(), zone)
    slug = E._slug(network) if network else ""

    def counted(r) -> bool:
        return not ("use_of" in r or r.get("joined")
                    or not E._in(E._instant(r.get("at")), rng)
                    or (slug and E.call_network(r) != slug))
    return got, counted


#: The newest needs rounds `gaps` lists, each a link to its call; the rest are counted.
NEWEST_ROUNDS = 5


def gaps(network: str = "", days: int = 30, zone=None, now=None, rows=None) -> dict:
    """What the answers lacked (board ai-context-gaps; C1780, PHASE8_PLAN 15.15 item 3): the
    needs rounds (`needs.run`, each recorded as its call's use row "needs round") of the calls
    `history` counts over the same *days*, *zone* and *network*, by need kind: how many were
    asked, found and not found; the needs refused (a kind Mercury does not look up); and the
    newest `NEWEST_ROUNDS` rounds, each its call's id, time, feature and the kinds it lacked.
    ``{"state": "ok" | "unreadable", "error", "days", "rounds", "kinds", "refused", "newest",
    "more"}``. The record of AI calls alone: no provider request."""
    from modules.ai import needs

    days = days if days in HISTORY_DAYS else HISTORY_DAYS[-1]
    out = {"state": "ok", "error": "", "days": days, "rounds": 0, "kinds": [], "refused": 0,
           "newest": [], "more": 0}
    got, counted = _counted_calls(network, days, zone, now, rows)
    if got["state"] == "unreadable":
        return dict(out, state="unreadable", error=got.get("error") or "no reason given")
    kept = got.get("rows") or []
    calls_in = {r.get("id"): r for r in kept if counted(r)}
    by, rounds, refused = {}, [], 0
    for u in kept:
        call = calls_in.get(u.get("use_of")) if u.get("use") == "needs round" else None
        if call is None:
            continue
        lacked = {}
        for n in u.get("needs") or []:
            if not isinstance(n, dict):
                continue
            if "refused" in n:
                refused += 1
                continue
            kind = str(n.get("kind") or "")
            cell = by.setdefault(kind, {"asked": 0, "found": 0, "not_found": 0})
            cell["asked"] += 1
            cell["found" if n.get("state") == "fulfilled" else "not_found"] += 1
            lacked[kind] = lacked.get(kind, 0) + 1
        rounds.append({"call": call.get("id"), "at": call.get("at"),
                       "feature": str(call.get("feature") or ""),
                       "lacked": ", ".join(needs.kind_words(k).lower()
                                           + (f" ×{c}" if c > 1 else "")
                                           for k, c in lacked.items())})
    rounds.sort(key=lambda r: str(r["at"] or ""), reverse=True)
    kinds = sorted(by, key=lambda k: (-by[k]["asked"], k))
    return dict(out, rounds=len(rounds), refused=refused,
                kinds=[dict(by[k], kind=k, words=needs.kind_words(k)) for k in kinds],
                newest=rounds[:NEWEST_ROUNDS], more=max(0, len(rounds) - NEWEST_ROUNDS))
