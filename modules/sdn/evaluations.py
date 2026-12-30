"""A network's record of its SDN evaluation runs (Lab 9 B3 and B4; C2946, C2943): where each
run found Mercury wrong, kept in the network's own folder so History › Export's false-positive
and failure log can list it (modules/history_export.py), beside each script's ``--out`` files,
which stay as they are.

**The store** (``sdn_evaluations.jsonl`` in the network's folder, `config.list_data_path`):
append-only, one JSON object a line, written under the file's lock (`filestore.PathLock`) and
owner-only (`config.open_secure`), as the SDN loop's own logs are (modules/sdn/loop.py). A run's
rows are appended in one write under one lock, so a reader sees a run whole. Each row names its
``script``:

- ``nmas-sdn-false-positives`` (B3, modules/sdn/false_positives.py `keep`): a ``run`` row (its
  id, its label, passes, detections fired, false positives by rule and per pass) and one
  ``false_positive`` row per detection that fired on traffic a person declared normal, with
  its rule, evidence, measurement and what Mercury does with it;
- ``nmas-sdn-b4-eval`` (B4, modules/sdn/b4_eval.py `run`): a ``case_run`` row for each run of
  each case and technique that missed the case's planted issue, kept a false-positive finding,
  or answered a benign case as a threat;
- ``nmas-sdn-cases`` (classify_threat's case recordings, C2954; the script's `keep`): a
  ``case_missed`` row for each run of each case the judge (`cases.sdn_classify_misses`) found a
  miss in, with the case file's expectation, what was got, the judge's misses and the call, all
  of one recording under its run's id;
- ``nmas-intent-cases``, ``nmas-heal-cases``, ``nmas-nl-cases`` and ``nmas-assistant-cases``
  (the other AI tasks' case recordings, C2954): the same ``case_missed`` row for each missed
  run, its ``got`` what the run got in words, kept in the network the recording asked on.

Every ``case_missed`` row is written by `keep_missed`, the one path for each script.

Nothing here is masked at rest, as the network's other SDN records are not; the export masks
every text on the way out.
"""

import json
import os
import time
import uuid
from modules.cut import cut as cut_text
from modules import filestore

#: The store's file, in the network's folder.
FILE = "sdn_evaluations.jsonl"
#: The scripts whose runs are kept here, each the ``script`` its rows name.
FALSE_POSITIVES = "nmas-sdn-false-positives"
B4_EVAL = "nmas-sdn-b4-eval"
SDN_CASES = "nmas-sdn-cases"
INTENT_CASES = "nmas-intent-cases"
HEAL_CASES = "nmas-heal-cases"
NL_CASES = "nmas-nl-cases"
ASSISTANT_CASES = "nmas-assistant-cases"
#: The case recordings other than classify_threat's, whose missed runs History › Export lists
#: in one kind (`history_export._ai_case_row`).
AI_CASES = (INTENT_CASES, HEAL_CASES, NL_CASES, ASSISTANT_CASES)
#: Each case script's run id prefix.
RUN_PREFIX = {SDN_CASES: "sc-", INTENT_CASES: "ic-", HEAL_CASES: "hc-", NL_CASES: "nc-",
              ASSISTANT_CASES: "ac-"}


def _path(network: str) -> str:
    from modules.config import list_data_path

    return os.path.join(list_data_path(network), FILE)


def keep(network: str, rows: list) -> None:
    """Append *rows* to *network*'s record, in one write under the file's lock."""
    from modules.config import open_secure
    from modules.filestore import PathLock

    if not rows:
        return
    path = _path(network)
    filestore.make_dirs(os.path.dirname(path))
    text = "".join(json.dumps(r, sort_keys=True, default=str) + "\n" for r in rows)
    with PathLock(path):
        with open_secure(path, "a", encoding="utf-8") as fh:
            fh.write(text)


def new_run_id(script: str) -> str:
    """A recording's run id for *script*'s record rows (`keep_missed`)."""
    return RUN_PREFIX[script] + uuid.uuid4().hex[:16]


def keep_missed(network: str, script: str, actor: str, missed: list, *, now: float = None,
                run_id: str = "", **about) -> dict:
    """A case recording's missed runs kept in *network*'s record, in one write (C2954): one
    ``case_missed`` row for each entry of *missed* (each naming its ``case``, its run ``n`` and
    its ``misses``, with what else the script keeps of it), every row carrying the recording's
    run id, who ran it, when, and *about* (its case file, model, prompt, batch). Nothing is
    written when *missed* is empty. *run_id* a recording that keeps each miss as it is judged
    gives on every call (`new_run_id`, C2964), else a new one. ``{"run_id", "missed"}``."""
    now = time.time() if now is None else now
    run_id = run_id or new_run_id(script)
    base = {"script": script, "kind": "case_missed", "run_id": run_id,
            "run": actor.split(":", 1)[1] if ":" in actor else actor, "actor": actor,
            "network": network, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
            **about}
    rows = [dict(base, **m) for m in missed]
    keep(network, rows)
    return {"run_id": run_id, "missed": len(rows)}


def kept_words(network: str, kept: dict) -> str:
    """The line a case script prints of what `keep_missed` kept."""
    return (f"{kept['missed']} missed run(s) kept in {network}'s record of evaluation runs"
            + (f" as {kept['run_id']}" if kept["missed"] else ""))


def case_name(case: dict) -> str:
    """A case's name in its row: its key, else its name, else its number."""
    return str(case.get("key") or case.get("name") or f"case {case.get('n')}")


def got_words(value, cut: int = 400) -> str:
    """What a run got, in one line of at most *cut* characters: text as it is, anything else
    as compact JSON; a longer one ends in an ellipsis, so its cut is visible."""
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)
    return cut_text(text, cut)


def read(network: str) -> dict:
    """Every row of *network*'s record, oldest first: ``{"state": "ok"|"absent"|"unreadable",
    "rows", "error"}``. A line that does not parse makes the record unreadable, said, never a
    shorter record said whole."""
    path = _path(network)
    if not os.path.exists(path):
        return {"state": "absent", "rows": [], "error": ""}
    try:
        with open(path, encoding="utf-8") as fh:
            return {"state": "ok", "error": "",
                    "rows": [json.loads(line) for line in fh if line.strip()]}
    except (OSError, ValueError) as exc:
        return {"state": "unreadable", "rows": [], "error": f"{FILE}: {exc}"}
