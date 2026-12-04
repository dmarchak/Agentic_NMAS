"""Monitoring › Overview's charts (the UX fork's step 10, slice 10a; board monitoring-overview,
docs/boards/monitoring-overview.html): the fleet's top CPU, interface errors and traffic over
each range the Overview offers, held so the page draws at once (CLAUDE.md, "No page load or
badge poll waits on Grafana", C3166).

**Nothing new is asked:** each chart is one of the Explore builder's own Start-from questions
(`history_promq.PRESETS`), asked through the builder's own path (`history_promq.view` with
``ask=1``: the same discovery, refusals and answer a person's Ask gets), so the Overview and
Explore never disagree, and "Open in Explore" opens the very question the chart drew
(`history_promq.qs`). The value is each range's answers, each its payload in
`panels.render_payload`'s shape, which nmas_panels.js draws (``data-panel-json``).

**One read per metrics store** (`per_group`, P.8 step 5): networks that share a Prometheus
share its answers, as the builder's questions are of the store, not of a network's devices.

**Kept apart:** a question Prometheus refuses, or one whose metric it does not hold, is held
as that refusal in words; the rest are kept. Every question failing is the reader's own
failure (its job-health row), and the last good value stays on the page with its age.
"""

import logging
import time

from modules import reader_job

log = logging.getLogger(__name__)

NAME = "fleet-charts"
#: The Overview's charts: (key, title, the Start-from question's key, choices over it).
#: CPU asks the builder's per-device CPU for its five busiest (the proposal's "top CPU").
CHARTS = (("cpu", "Top CPU", "cpu", {"top": "5"}),
          ("errors", "Interface errors", "errors", {}),
          ("traffic", "Traffic in", "bytes", {}))
#: The Overview's ranges, each a range the builder offers (`history_promq.RANGES`).
RANGES = ("1h", "24h", "7d")
#: Every 5 minutes: a 1 h chart's step is 15 s (`panels.step_for`), but its last point moves
#: only with the 60 s SNMP scrape and a 5 m rate; five minutes keeps a 1 h chart's newest
#: twelfth current without asking Prometheus nine questions a minute, each with the builder's
#: discovery around it (its limits and metadata it remembers, `history_promq._CACHE`).
INTERVAL_SECONDS = 300


def question(chart: tuple, rng: str) -> dict:
    """The builder's address values for *chart* over *rng*: its Start-from question's choices,
    every other choice at its default, asked (`history_promq.preset_over`)."""
    from modules import history_promq as HP

    _key, _title, preset, over = chart
    params = next(p for k, _t, _a, p in HP.PRESETS if k == preset)
    return HP.preset_over(dict(params, **over, range=rng))


def words(chart: tuple, out: dict) -> str:
    """The chart's legend: the builder's own title for the answer, or, where the builder has
    only the metric's name (a Start-from question with a choice changed, as CPU's top five),
    that question's own words and the choice."""
    from modules import history_promq as HP

    _key, _title, preset, over = chart
    title = out.get("answer_what") or ""
    if title and title != (out.get("s") or {}).get("m"):
        return title
    said = next(a for k, _t, a, _p in HP.PRESETS if k == preset)
    return said + (f", the {over['top']} highest at each point" if over.get("top") else "")


def _held(out: dict) -> dict:
    """One answer of the builder's view, as the page draws it: its state, its payload or its
    refusal in words, and how many series it found."""
    ans = out.get("answer") or {}
    state = ans.get("state") or out.get("state") or "error"
    held = {"state": state, "title": out.get("answer_what") or "",
            "payload": ans.get("payload") if state == "ok" else None,
            "series_total": ans.get("series_total") or 0, "error": ""}
    if state == "refused":
        held["error"] = "; ".join(r[0] for r in ans.get("refusals") or [])
    elif state not in ("ok", "empty"):
        held["error"] = ans.get("error") or out.get("error") or "no answer"
    return held


def read(list_name: str = "", now: float = None, client=None) -> dict:
    """``{"configured", "read_at", "ranges": {range: {chart key: held}}}`` for the metrics
    store *list_name* uses (empty: Default's). Raises when every question failed."""
    from modules import history_promq as HP

    now = time.time() if now is None else now
    client = client or HP._client(list_name or "Default")
    value = {"configured": client.is_configured(), "read_at": now, "ranges": {}}
    if not value["configured"]:
        return value
    failed, asked = [], 0
    for rng in RANGES:
        value["ranges"][rng] = {}
        for chart in CHARTS:
            values = question(chart, rng)
            try:
                out = HP.view(list_name or "Default", values, now=now, client=client)
                held = dict(_held(out), title=words(chart, out))
            except Exception as exc:                      # noqa: BLE001 (held, said)
                log.warning("fleet charts: %s over %s could not be asked: %s", chart[0], rng,
                            exc)
                held = {"state": "error", "title": chart[1], "payload": None,
                        "series_total": 0, "error": f"{type(exc).__name__}: {exc}"}
            asked += 1
            if held["state"] == "error":
                failed.append(f"{chart[0]} {rng}: {held['error']}")
            value["ranges"][rng][chart[0]] = held
    if asked and len(failed) == asked:
        raise RuntimeError("no chart could be asked: " + failed[0])
    return value


READER = reader_job.register(reader_job.Reader(
    name=NAME,
    what="the fleet's top CPU, interface errors and traffic over 1 h, 24 h and 7 d, the "
         "Explore builder's Start-from questions, for Monitoring › Overview's charts",
    endpoints=("Prometheus: GET /api/v1/query_range, one per chart and range (nine)",
               "Prometheus: GET /api/v1/status/flags, /api/v1/status/config, "
               "/api/v1/label/__name__/values, /api/v1/metadata, /api/v1/labels and "
               "/api/v1/query (two counts), the builder's discovery and refusals for each"),
    interval_seconds=INTERVAL_SECONDS,
    interval_basis=("the 60 s SNMP scrape under a 5-minute rate: a chart's newest point moves "
                    "at most once a scrape, and five minutes keeps the 1 h range's last "
                    "twelfth current"),
    read=read,
    invalidates=("fleet_charts",),
    remedy="Read the error above: it names the question Prometheus refused or did not answer",
    window="the last 1 h, 24 h and 7 d of each question",
    per_group=("prometheus",),
    read_for=lambda list_name: read(list_name=list_name),
))
