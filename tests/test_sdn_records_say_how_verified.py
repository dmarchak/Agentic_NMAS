"""C3023's rest: the SDN records a person's press makes outside History keep how that person
was verified, and say it where they are drawn, in History's one form (`history_sources._who`):
the name alone for a verified sign-in, else the name and how ("host login, not verified",
"not verified"), and "before verification was recorded" for a record kept before it was.

The records: a response dismissed or confirmed (`loop.resolve`), drawn in History › Export's
failure log; a link-failure card dismissed (`link_failure.close`); the planted issues' sheet
(`analyst.add_planted`, `set_why`, `edit_planted`, `remove_planted`), drawn in its Changes
table; the loop's start and stop lines (`loop.start`, `loop.stop`), drawn in its log. Each
route passes `identity.actor_verification` of its own request: pressed here through the real
app as the suite's verified person.
"""
import threading
import time

import pytest

from modules import history_export as X
from modules.sdn import analyst as AN
from modules.sdn import link_failure as LF
from modules.sdn import loop as LP
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture

NET = "Default"
WHO = "op@example.invalid"
#: How each verification is said beside the name (History's `VERIFIED_WORDS`).
SAID = {"access": WHO, "host-shell": f"{WHO} (host login, not verified)",
        "none": f"{WHO} (not verified)"}


def _day(back: int = 0) -> str:
    """The UTC day *back* days ago, as of the call: fixed at import, a run that crossed 00:00
    UTC asked for the days before its own rows (2026-12-20)."""
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() - 86400 * back))


def _detection(key, source):
    return {"key": key, "rule": "scan", "title": "SDN scan", "network": NET,
            "connection": "lab", "dpid": 1, "dpid_hex": "0000000000000001", "source": source,
            "targets": [], "words": f"{source} reached 25 ports",
            "subject": {"kind": "source", "value": source}}


def _press(path, **data):
    import app as APP

    return APP.app.test_client().post(path, data=dict(data, list=NET),
                                      headers={"HX-Request": "true"})


def test_a_dismissal_keeps_how_its_person_was_verified_and_the_failure_log_says_it(
        networks):  # noqa: F811
    now = time.time() - 60
    ids = {}
    for n, how in enumerate(SAID):
        r = LP.propose(NET, _detection(f"k{n}", f"192.0.2.{60 + n}"), "drop_source", "low",
                       why="HITL", now=now + 2 * n)
        LP.resolve(NET, r["id"], "dismissed", actor=WHO, why="a backup", now=now + 2 * n + 1,
                   actor_verified=how)
        ids[r["id"]] = how
    old = LP.propose(NET, _detection("k9", "2001:db8::9"), "drop_source", "low", why="HITL",
                     now=now + 10)
    # A dismissal kept before its verification was recorded: no such field on the row.
    LP._append(NET, LP.PENDING_FILE, {"kind": "dismissed", "id": old["id"],
                                      "at": LP._iso(now + 11), "actor": WHO,
                                      "why": "a backup", "operation": ""})
    kept = {r["id"]: r for r in LP.responses_record(NET)["rows"] if r["kind"] == "dismissed"}
    assert {i: kept[i]["actor_verified"] for i in ids} == ids
    rows = {r["outcome"]: r["who"] for r in X.failures(NET, _day(1), _day())["rows"]
            if r["kind"] == "dismissed"}
    assert {o.rsplit("(", 1)[-1].rstrip(")"): w for o, w in rows.items()} == dict(
        {i: SAID[h] for i, h in ids.items()},
        **{old["id"]: f"{WHO} (before verification was recorded)"})


def test_a_dismissed_link_failure_card_keeps_how_and_a_restored_one_names_no_person(
        networks):  # noqa: F811
    down = LF.open_down(NET, {"key": "link-k1"}, mode="hitl", why="HITL")
    LF.close(NET, down["id"], "dismissed", actor=WHO, why="planned", actor_verified="host-shell")
    up = LF.open_down(NET, {"key": "link-k2"}, mode="auto", why="AUTO")
    LF.close(NET, up["id"], "restored", actor="Mercury")
    closed = {r["id"]: r for r in LF._rows(NET)["rows"] if r["kind"] in LF.CLOSED}
    assert closed[down["id"]]["actor_verified"] == "host-shell"
    assert "actor_verified" not in closed[up["id"]], "the system's close is no person's"


def test_each_change_to_the_planted_sheet_keeps_how_and_its_changes_table_says_it(
        networks):  # noqa: F811
    add = AN.add_planted(NET, "A stale drop", "drop:ctl-1:0000000000000003:*", actor=WHO,
                         actor_verified="host-shell")
    pid = add["issue"]["id"]
    assert AN.set_why(NET, pid, "found by its drop", actor=WHO, actor_verified="none")["ok"]
    issue = AN.planted(NET)["issues"][0]
    assert AN.edit_planted(NET, pid, "A stale drop on OVS 3", "drop:ctl-1:0000000000000003:9",
                           actor=WHO, drawn=AN.rev(issue), actor_verified="access")["ok"]
    issue = AN.planted(NET)["issues"][0]
    assert AN.remove_planted(NET, pid, actor=WHO, drawn=AN.rev(issue),
                             actor_verified="host-shell")["ok"]
    got = AN.planted(NET)
    assert [(e["action"], e["by"], e["by_verified"]) for e in got["history"]] == [
        ("add", WHO, "host-shell"), ("why", WHO, "none"), ("edit", WHO, "access"),
        ("remove", WHO, "host-shell")]
    drawn = [(c["action"], c["by"]) for c in AN.changes(got["history"])]
    assert drawn == [("remove", SAID["host-shell"]), ("edit", SAID["access"]),
                     ("why", SAID["none"]), ("add", SAID["host-shell"])]
    # An entry kept before its verification was recorded says so.
    assert AN.changes([{"at": "2026-11-06T21:20:00Z", "by": WHO, "action": "add",
                        "name": "x", "before": None, "after": {"name": "x"}}])[0]["by"] == (
        f"{WHO} (before verification was recorded)")


def test_the_loops_start_and_stop_lines_say_how_their_person_was_verified(
        networks, monkeypatch):  # noqa: F811
    from modules.sdn import capability

    monkeypatch.setattr(capability, "read", lambda network, **kw: {
        "ok": True, "error": "", "controllers": []})
    stopping = threading.Event()

    def schedule(network, interval, stop_event, one_pass, **kw):
        stopping.set()
        stop_event.wait(10)
        return "stop"
    monkeypatch.setattr(LP, "schedule", schedule)
    LP.start(NET, actor=WHO, interval=10, run_for=300, actor_verified="host-shell")
    assert stopping.wait(10)
    LP.stop(NET, actor=WHO, actor_verified="none")
    LP._jobs[NET]["thread"].join(10)
    rows = [r for r in LP.log_lines(NET)["rows"] if r["step"] in ("start", "stop")]
    start, stop = rows[0], rows[-1]
    assert start["words"].startswith(f"started by {SAID['host-shell']}, every 10 s")
    assert stop["words"] == f"stopped by {SAID['none']}"
    assert LP.person_words(WHO, "access") == WHO, "a verified sign-in is the name alone"


@pytest.mark.parametrize("path,kind", [("dismiss", "response"), ("planted", "planted")])
def test_a_press_through_the_route_keeps_its_requests_verification(networks, path,
                                                                   kind):  # noqa: F811
    """The route's own press: the suite's person is a verified sign-in, so its record keeps
    ``access`` (never the module's ``none`` for a caller that does not say)."""
    if kind == "response":
        r = LP.propose(NET, _detection("k1", "192.0.2.61"), "drop_source", "low", why="HITL")
        got = _press(f"/v2/sdn/response/{r['id']}/dismiss", reason="a backup")
        assert got.status_code == 200
        (row,) = [x for x in LP.responses_record(NET)["rows"] if x["kind"] == "dismissed"]
        assert row["actor_verified"] == "access"
    else:
        got = _press("/v2/sdn/analyse/planted", name="A stale drop",
                     evidence="drop:ctl-1:0000000000000003:*")
        assert got.status_code == 200
        (entry,) = AN.planted(NET)["history"]
        assert entry["by_verified"] == "access"
