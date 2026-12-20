"""A committed SDN policy as one thing on its switch (C1913; PHASE8_PLAN 17.1 S17): withdrawn
whole, or put back when its switch lost part of it.

**Committed** is `policy_intent.committed`: the flows Mercury recorded for a policy, not
withdrawn, their hard timeout not passed. A policy compiles to flows (and a meter, for a rate
limit) on one switch, its source's ingress.

**Withdraw** removes exactly the policy's recorded flows, each delete-strict, then its meter. A
flow the switch no longer holds is deleted all the same and its record closed
(`flow_ops`' ``gone``), so a policy a switch lost can be ended too.

**Put back** adds exactly what is missing, as recorded (`flow_ops`' ``reinstall``): a flow with a
hard timeout for the time its record has left, less the time a confirm may take
(`reapply.CONFIRM_WINDOW_S`); one with none, without one. Its records stand as they were.

**Not in force** (`not_in_force`) is read from the SDN reader's stored value alone, never a
controller: the policies whose recorded flows or meter the switch was read without.

Both are the flow-operation core's preview, confirm by hash, apply, verify, rollback and record.
The confirm builds the operation again from the records and the switch as they are then, and
refuses one that is not what was previewed.
"""

import json
import logging
import time

log = logging.getLogger(__name__)

WITHDRAW, PUT_BACK = "withdraw", "put_back"
#: What each does, for its card and its record (``response.kind``, `history_sources.SDN_KINDS`).
KINDS = {WITHDRAW: "policy_withdraw", PUT_BACK: "policy_put_back"}


class Refused(ValueError):
    """An operation on a committed policy refused before anything is sent, in words."""


def _is_policy(response) -> bool:
    return isinstance(response, dict) and response.get("kind") == "policy"


def _id(response: dict) -> str:
    return str((response.get("policy") or {}).get("id") or "?")


def not_in_force(value: dict, now: float = None) -> list:
    """The committed policies a stored SDN read (*value*, the reader's) found part of missing
    on its switch: ``[{"id", "words", "connection", "controller_state", "as_of", "dpid",
    "dpid_hex", "name", "cookies", "meters", "expires_at", "missing_words"}]``, *expires_at*
    None for a policy with no end. A part past its hard timeout is no part missing."""
    from modules.sdn.flow_intent import cookie_hex

    now = time.time() if now is None else now
    out = []
    for c in (value or {}).get("controllers") or []:
        for sw in c.get("switches") or []:
            found = {}
            for r, kind in ([(r, "cookies") for r in sw.get("records") or []]
                            + [(m, "meters") for m in sw.get("meter_records") or []]):
                exp = r.get("expires_at")
                if r.get("state") != "missing" or not _is_policy(r.get("response")) \
                        or (isinstance(exp, (int, float)) and now >= exp):
                    continue
                pol = r["response"].get("policy") or {}
                p = found.setdefault(_id(r["response"]), {
                    "words": pol.get("words") or "", "cookies": [], "meters": [],
                    "expires_at": exp})
                p[kind].append(r.get("meter_id") if kind == "meters"
                               else r.get("cookie_hex") or cookie_hex(r.get("cookie")))
            for pid, p in sorted(found.items()):
                out.append(dict(p, id=pid, connection=c.get("name"),
                                controller_state=c.get("state"),
                                as_of=c.get("last_good_at") or c.get("read_at"),
                                dpid=sw.get("dpid"), dpid_hex=sw.get("dpid_hex"),
                                name=sw.get("name") or "",
                                missing_words=_parts(len(p["cookies"]), p["meters"])))
    return out


def _parts(flows: int, meters) -> str:
    return " and ".join(([f"{flows} flow{'' if flows == 1 else 's'}"] if flows else [])
                        + ([f"meter {', '.join(str(m) for m in meters)}"] if meters else []))


def _held(network: str, pid: str, now: float) -> tuple:
    """The policy *pid* as committed and its meters' records; raises Refused when the intent
    cannot be read, holds no such policy, or holds it on more than one switch."""
    from modules.sdn import flow_intent, policy_intent

    got, meters = policy_intent.committed(network, now), flow_intent.meters(network)
    if got["state"] != "ok" or meters["state"] != "ok":
        raise Refused(f"{network}'s flow intent could not be read "
                      f"({got.get('error') or meters.get('error')}), so no committed policy "
                      "can be found")
    policy = next((p for p in got["policies"] if p["id"] == pid), None)
    if policy is None:
        raise Refused(f"no policy {pid} is committed on {network}: it was withdrawn, or its "
                      "duration ended")
    places = {(f.get("connection"), f.get("dpid")) for f in policy["flows"]}
    if len(places) != 1:
        raise Refused(f"policy {pid}'s flows are recorded on {len(places)} switches, and one "
                      "operation changes one switch")
    return policy, [m for m in meters["meters"] if _is_policy(m.get("response"))
                    and _id(m["response"]) == pid]


def build(network: str, pid: str, what: str, *, driver=None, now: float = None,
          hard: dict = None) -> dict:
    """The operation *what* (`WITHDRAW` or `PUT_BACK`) on committed policy *pid*, its switch
    read now: ``{"ok", "error", "ask", "policy", "words"}``. *hard* is a previewed put-back's
    own hard timeouts by cookie, taken while no flow would outlive its record."""
    from modules.sdn import flow_ops
    from modules.sdn.flow_intent import cookie_hex
    from modules.sdn.reapply import CONFIRM_WINDOW_S, left_words

    now = time.time() if now is None else now
    out = {"ok": False, "error": "", "ask": None, "policy": {}, "words": ""}
    try:
        if what not in KINDS:
            raise Refused(f"a committed policy is withdrawn or put back, not {what!r}")
        policy, meters = _held(network, pid, now)
        out["policy"] = {k: policy[k] for k in ("id", "words", "rules")}
        connection, dpid = policy["flows"][0].get("connection"), policy["flows"][0].get("dpid")
        made = flow_ops._driver(network, connection, driver)
        if not made.get("ok"):
            raise Refused(made.get("error") or f"no driver for {connection!r}")
        read = flow_ops._read_switch(made["driver"], dpid, bool(meters))
        if not read["ok"]:
            raise Refused(read["error"])
        on_switch = {f.get("cookie"): f for f in read["flows"]}
        held_meters = {m.get("meter_id") for m in read["meters"]}
        gone = [r for r in policy["flows"] if r.get("cookie") not in on_switch]
        gone_meters = [m for m in meters if m.get("meter_id") not in held_meters]
        changes, ends = [], []
        if what == WITHDRAW:
            for r in policy["flows"]:
                at = on_switch.get(r.get("cookie")) or r
                changes.append(dict({"do": "remove_flow", "target": {
                    k: at.get(k) for k in ("table_id", "priority", "cookie", "match")}},
                    **({"gone": True} if r in gone else {})))
            changes += [dict({"do": "remove_meter", "meter_id": m.get("meter_id")},
                             **({"gone": True} if m in gone_meters else {})) for m in meters]
            out["words"] = (f"Ends the policy: {_parts(len(policy['flows']), _ids(meters))} "
                            "removed" + (f", {_parts(len(gone), _ids(gone_meters))} of it "
                                         "already gone from the switch"
                                         if gone or gone_meters else ""))
        else:
            if not gone and not gone_meters:
                raise Refused(f"nothing of policy {pid} is missing on switch {dpid} as read "
                              "now: nothing to put back")
            for m in gone_meters:
                changes.append({"do": "add_meter", "reinstall": True, "meter": {
                    "meter_id": m.get("meter_id"), "flags": list(m.get("flags") or []),
                    "bands": [dict(b) for b in m.get("bands") or []]}})
            for r in gone:
                whole, left = r.get("hard_timeout") or 0, 0
                if whole:
                    end = (r.get("installed_at") or 0) + whole
                    left = (hard or {}).get(r.get("cookie")) or int(end - now) - CONFIRM_WINDOW_S
                    if left < 1 or left > int(end - now):
                        raise Refused(
                            f"flow {cookie_hex(r.get('cookie'))}'s hard timeout ends in "
                            f"{left_words(end - now)}, and putting it back for {left} s "
                            + ("leaves no time for a confirm" if left < 1 else "would outlive "
                               "it: the preview is too old, preview again"))
                    ends.append(end)
                changes.append({"do": "add_flow", "reinstall": True, "flow": {
                    "table_id": r.get("table_id", 0), "priority": r.get("priority"),
                    "cookie": r.get("cookie"), "match": r.get("match") or {},
                    "actions": r.get("actions") or [],
                    "idle_timeout": r.get("idle_timeout") or 0, "hard_timeout": left}})
            out["words"] = (f"Puts back {_parts(len(gone), _ids(gone_meters))} missing, as "
                            "recorded" + (f", until {flow_ops._iso(max(ends))}" if ends else
                                          ", with no end, as the policy has none"))
        out["ask"] = {"connection": connection, "dpid": dpid, "changes": changes,
                      "action": KINDS[what], "committed": {"policy": pid, "what": what}}
        out["ok"] = True
    except (Refused, flow_ops.Refused) as exc:
        out["error"] = str(exc)
    except Exception as exc:                          # noqa: BLE001 (said, never raised)
        log.error("sdn policy_standing: %s could not be built (%s)", what, type(exc).__name__)
        out["error"] = f"the operation could not be built: {type(exc).__name__}: {exc}"
    return out


def _ids(meters: list) -> list:
    return [m.get("meter_id") for m in meters]


def preview(network: str, pid: str, what: str, *, driver=None, now: float = None) -> dict:
    """The PREVIEW, writing nothing: `build`'s answer with ``plan``, `flow_ops.plan`'s exact
    requests and their hash."""
    from modules.sdn import flow_ops, policy_intent

    built = build(network, pid, what, driver=driver, now=now)
    if not built["ok"]:
        return dict(built, plan=None)
    p = flow_ops.plan(network, built["ask"], driver=driver,
                      writer=policy_intent.writer(built["policy"]))
    return dict(built, plan=p, ok=p["ok"], error=p["error"])


def confirm(network: str, ask: dict, confirmed_hash: str, *, actor: str,
            actor_verified: str = "", driver=None, now=time.time, **apply_kwargs) -> dict:
    """The APPLY of a previewed *ask*, as *actor*: the operation built again from the records
    and the switch now, refused unless it is exactly the one previewed, then `flow_ops.apply`
    (the hash compared, the switch held, Verify, rollback, record)."""
    from modules.sdn import flow_ops, policy_intent

    refused = {"ok": False, "outcome": "refused", "id": "", "plan": None}
    said = (ask or {}).get("committed") if isinstance(ask, dict) else None
    if not isinstance(said, dict) or not isinstance(ask.get("changes"), list):
        return dict(refused, error="the confirm's preview names no committed policy: nothing "
                                   "was sent")
    hard = {(c.get("flow") or {}).get("cookie"): (c.get("flow") or {}).get("hard_timeout")
            for c in ask["changes"] if isinstance(c, dict)}
    built = build(network, str(said.get("policy") or ""), said.get("what"), driver=driver,
                  now=now(), hard=hard)
    if not built["ok"]:
        return dict(refused, error=f"{built['error']}: nothing was sent")
    if json.dumps(built["ask"], sort_keys=True) != json.dumps(ask, sort_keys=True):
        return dict(refused, error=("the confirm's requests are not what this policy needs now "
                                    "(its records or the switch's table moved since the "
                                    "preview): nothing was sent; preview again"))
    kind = KINDS[said["what"]]
    return flow_ops.apply(network, built["ask"], confirmed_hash, actor=actor,
                          actor_verified=actor_verified, driver=driver, now=now,
                          response={"kind": kind, "policy": built["policy"],
                                    "action": f"{kind} {built['policy']['id']}"},
                          writer=policy_intent.writer(built["policy"]), **apply_kwargs)
