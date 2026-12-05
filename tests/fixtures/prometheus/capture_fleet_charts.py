#!/usr/bin/env python3
"""Mask a Prometheus range answer for Monitoring › Overview's charts (the fleet-charts reader,
the UX fork's step 10a, C4452) into a fixture beside this file, READ-ONLY at the source.

The answer is read on the NMAS host with the query the reader asks over 24 h (the builder's own
query, `history_promq.build`), through the one helper every host read goes through:

    scripts/nmas-host nmas -- curl -sG --max-time 30 http://localhost:9090/api/v1/query_range \
        --data-urlencode 'query=<the query>' --data-urlencode start=<S> \
        --data-urlencode end=<E> --data-urlencode step=120 > <raw.json>
    python3 tests/fixtures/prometheus/capture_fleet_charts.py <raw.json> <name> '<the query>' \
        <S> <E> 120 <read_at>

Writes ``<name>.json`` beside it in the shape of ask_range_role.json (``query``, ``step``,
``start``, ``end``, ``read_at``, ``answer``). MASKED: only the labels the charts draw or group
by are kept (`device`, `ifName`, `ifDescr`, `ifIndex`, `job`, `role`); addresses (`instance`)
and descriptions (`ifAlias`) are dropped. The values are CPU percentages and error rates.
"""

import json
import os
import sys

KEEP = ("device", "ifName", "ifDescr", "ifIndex", "job", "role")


def main(raw, name, query, start, end, step, read_at):
    with open(raw) as f:
        got = json.load(f)
    if got.get("status") != "success":
        raise SystemExit(f"Prometheus refused: {got.get('error')}")
    for s in got["data"]["result"]:
        s["metric"] = {k: v for k, v in s["metric"].items() if k in KEEP}
    out = {"query": query, "step": int(step), "start": int(start), "end": int(end),
           "read_at": read_at, "answer": got}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{name}.json")
    with open(path, "w") as f:
        json.dump(out, f, sort_keys=True)
        f.write("\n")
    print(f"{path}: {len(got['data']['result'])} series")


if __name__ == "__main__":
    main(*sys.argv[1:8])
