"""Committing a network's NSOT export as one operation (C2777; the operator's decision 8 of
2026-11-08; board docs/boards/nsot-export.html; `modules/nsot/export_op.py`).

Cases, each planted on a network whose NetBox is the Lab 9 records served by a fake client:
- the preview reads NetBox, writes nothing, and draws the export's hash beside the committed
  one with what changes by kind; the hash it carries binds the export and the committed file;
- the confirm, as a verified person with that hash, reads NetBox again and commits
  ``nsot/export.json`` with Actor, Actor-Verified, Export-Sha256 and Source; the card at rest
  then reads that commit from the repository's history; every page hears ``nsot_export``;
- a preview whose export is the committed one offers no confirm, and its confirm commits
  nothing;
- NetBox moving after the preview, or another commit of the export, refuses the confirm naming
  both values, and nothing is committed; so does an unverified actor or a missing hash;
- `export.changes` names what was added, removed and changed by each object's natural key (an
  IPv6 prefix beside an IPv4 one);
- the routes: SDN › Apps draws the card (none committed, then committed), the preview and the
  confirm answer in the card's place, the confirm's response declares ``nsot_export``, and a
  network whose devices are not NetBox's has the control disabled, saying why."""

import copy
import json

import pytest

from modules.nsot import export as X
from modules.nsot import export_op as OP
from tests.test_openflow_golden import _records, fake_netbox
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture

NET = "Default"
ACTOR, VERIFIED = "op@example.invalid", "access-assertion"


@pytest.fixture
def lab(networks, monkeypatch):  # noqa: F811 - the fixture, used
    """Default read from NetBox (the Lab 9 records, served by a fake client that `state` can
    change), its configuration repository under the networks' tmp folder."""
    state = {"records": copy.deepcopy(_records()), "announced": []}
    monkeypatch.setattr("modules.inventory.source_config.load",
                        lambda name: {"source": "netbox", "filters": {"role": "openflow-switch"}})
    monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
    real = X.build

    def build(network, **kw):
        get, _calls = fake_netbox(state["records"])
        return real(network, get=get, version=lambda: state["records"]["netbox_version"])

    monkeypatch.setattr(X, "build", build)
    monkeypatch.setattr("modules.invalidation.announce",
                        lambda keys, by, ok=True: state["announced"].append((tuple(keys), by)))
    return state


def _rename_a_switch(state):
    for d in state["records"]["devices"]:
        if d["name"] == "ovs1":
            d["custom_fields"] = dict(d.get("custom_fields") or {}, os_version="3.3.9")
            return
    raise AssertionError("the fixture has no ovs1")


def _head():
    from modules.nsot import listref
    from modules.nsot.repo import git

    return git(listref.resolve(NET).repo_dir, "rev-parse", "HEAD")[1]


def _commit():
    p = OP.preview(NET)
    assert p["ok"] and p["state"] == "preview", p
    return p, OP.apply(NET, p["hash"], actor=ACTOR, actor_verified=VERIFIED)


# ── the operation ────────────────────────────────────────────────────────────────────────────

def test_the_first_preview_names_every_object_added_and_binds_no_committed_file(lab):
    p = OP.preview(NET)
    assert p["ok"] and p["state"] == "preview"
    assert p["committed"]["blob"] == "" and not p["committed"]["readable"]
    assert p["hash"] == OP.plan_hash(NET, p["sha256"], "")
    devices = next(k for k in p["changes"]["kinds"] if k["kind"] == "devices")
    assert devices["added_n"] == len(lab["records"]["devices"]) and devices["removed_n"] == 0
    assert p["changes"]["total"] >= devices["added_n"]


def test_the_confirm_commits_as_the_person_and_the_card_reads_it_back(lab):
    p, done = _commit()
    assert done["outcome"] == "committed" and done["sha256"] == p["sha256"], done
    from modules.nsot import listref
    from modules.nsot.repo import git
    _rc, body, _ = git(listref.resolve(NET).repo_dir, "log", "-1", "--format=%B")
    assert f"Actor: {ACTOR}" in body and f"Actor-Verified: {VERIFIED}" in body
    assert f"Export-Sha256: {p['sha256']}" in body and "Source: nsot_export" in body
    rest = OP.last(NET)
    assert rest["state"] == "ok" and rest["sha256"] == p["sha256"]
    assert rest["commit"] == done["commit"] and rest["actor"] == ACTOR
    assert rest["counts"]["devices"] == len(lab["records"]["devices"])
    assert lab["announced"] == [(OP.ANNOUNCE_KEYS, OP.ANNOUNCER)]


def test_a_preview_that_changes_nothing_offers_no_confirm_and_its_confirm_commits_nothing(lab):
    _commit()
    head = _head()
    p = OP.preview(NET)
    assert p["state"] == "nothing" and p["committed"]["sha256"] == p["sha256"]
    done = OP.apply(NET, p["hash"], actor=ACTOR, actor_verified=VERIFIED)
    assert done["outcome"] == "unchanged" and _head() == head


def test_a_preview_writes_nothing(lab):
    _commit()
    head = _head()
    _rename_a_switch(lab)
    p = OP.preview(NET)
    assert p["state"] == "preview" and _head() == head
    changed = next(k for k in p["changes"]["kinds"] if k["kind"] == "devices")["changed"]
    assert changed == ["ovs1"]


def test_netbox_moving_after_the_preview_commits_nothing_naming_both_hashes(lab):
    p = OP.preview(NET)
    _rename_a_switch(lab)
    done = OP.apply(NET, p["hash"], actor=ACTOR, actor_verified=VERIFIED,
                    then_sha=p["sha256"], then_blob=p["base_blob"])
    assert done["outcome"] == "refused" and done["moved"]
    assert f"the preview showed sha256:{p['sha256'][:12]}" in done["error"]
    assert "now hashes sha256:" in done["error"] and "nothing was committed" in done["error"]
    assert OP.last(NET)["state"] == "none"


def test_another_commit_of_the_export_since_the_preview_is_refused_naming_both(lab):
    _commit()
    _rename_a_switch(lab)
    mine = OP.preview(NET)
    lab["records"]["devices"][0]["custom_fields"] = dict(
        lab["records"]["devices"][0].get("custom_fields") or {}, note="another person's")
    theirs = OP.preview(NET)
    OP.apply(NET, theirs["hash"], actor="other@example.invalid", actor_verified=VERIFIED)
    head = _head()
    lab["records"]["devices"][0]["custom_fields"].pop("note")
    done = OP.apply(NET, mine["hash"], actor=ACTOR, actor_verified=VERIFIED,
                    then_sha=mine["sha256"], then_blob=mine["base_blob"])
    assert done["outcome"] == "refused" and _head() == head
    assert "the committed export moved since the preview" in done["error"]
    assert f"previewed blob {mine['base_blob'][:4]}" in done["error"]


def test_the_write_checks_the_committed_file_inside_the_lock(lab):
    _commit()
    built = X.build(NET)
    got = X.write(NET, ACTOR, VERIFIED, data=built["bytes"], base_blob="0" * 40)
    assert not got["ok"] and got["moved"]
    assert "previewed blob 0000…0000" in got["error"] and "nothing was committed" in got["error"]


@pytest.mark.parametrize("actor, verified, hash_, words", [
    ("", VERIFIED, "a" * 64, "verified person"),
    (ACTOR, "none", "a" * 64, "verified person"),
    (ACTOR, VERIFIED, "", "carries no preview hash"),
])
def test_an_unverified_actor_or_no_hash_is_refused(lab, actor, verified, hash_, words):
    done = OP.apply(NET, hash_, actor=actor, actor_verified=verified)
    assert done["outcome"] == "refused" and words in done["error"]
    assert OP.last(NET)["state"] == "none"


def test_a_network_not_netboxs_is_refused_and_its_card_says_why(lab, monkeypatch):
    # The fake client stands in for NetBox's GETs only: `collect` still asks the source first.
    monkeypatch.setattr("modules.inventory.source_config.load",
                        lambda name: {"source": "local"})
    p = OP.preview(NET)
    assert not p["ok"] and "not NetBox" in p["error"]
    rest = OP.last(NET)
    assert rest["state"] == "none" and not rest["netbox"]
    assert "not NetBox" in rest["source_words"]


def test_a_committed_export_that_does_not_read_is_unreadable_never_none(lab):
    _commit()
    import os

    from modules.nsot import listref
    from modules.nsot.repo import commit, git, repo_lock
    repo = listref.resolve(NET).repo_dir
    path = os.path.join(repo, X.PATH)
    with open(path, encoding="utf-8") as fh:
        doc = json.loads(fh.read())
    doc["network"] = "edited"
    with repo_lock(repo):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(doc))
        git(repo, "add", X.PATH)
        commit(repo, "edit the export by hand\n\nSource: test\n", publish_now=False)
    rest = OP.last(NET)
    assert rest["state"] == "unreadable" and "edited after it was built" in rest["error"]


# ── what changed ─────────────────────────────────────────────────────────────────────────────

def _doc(prefixes, devices=()):
    return {"netbox_version": "4.2.9", "body": {
        "devices": [{"name": n, "status": "active"} for n in devices], "interfaces": [],
        "vlans": [], "services": [], "cables": [],
        "prefixes": [{"prefix": p, "site": "lab"} for p in prefixes]}}


def test_changes_are_named_by_natural_key_ipv6_beside_ipv4():
    old = _doc(["192.0.2.0/24", "2001:db8::/64"], devices=["sw1", "sw2"])
    new = _doc(["192.0.2.0/24", "2001:db8:1::/64", "198.51.100.0/24"], devices=["sw1"])
    new["body"]["devices"][0]["status"] = "planned"
    ch = X.changes(old, new)
    by = {k["kind"]: k for k in ch["kinds"]}
    assert by["prefixes"]["added"] == ["198.51.100.0/24 (lab)", "2001:db8:1::/64 (lab)"]
    assert by["prefixes"]["removed"] == ["2001:db8::/64 (lab)"]
    assert by["devices"]["removed"] == ["sw2"] and by["devices"]["changed"] == ["sw1"]
    assert ch["total"] == 5


def test_a_cable_is_named_by_its_two_ends():
    old = _doc([])
    new = _doc([])
    new["body"]["cables"] = [{"a": [["sw1", "Ethernet3"]], "b": [["sw3", "Ethernet1"]],
                              "status": "connected", "label": ""}]
    by = {k["kind"]: k for k in X.changes(old, new)["kinds"]}
    assert by["cables"]["added"] == ["sw1:Ethernet3 to sw3:Ethernet1"]


# ── the routes ───────────────────────────────────────────────────────────────────────────────

def _client():
    import app as A
    return A.app.test_client()


def _data_announced(state) -> list:
    """What an export run announced but its job's own start and end (C2860: `in_progress`,
    which the card follows): the data keys a commit announces, none for a preview."""
    return [a for a in state["announced"] if a != (("in_progress",), "in-progress")]


def _answer(c, path, data):
    """Press *path* (C2860: the preview and the confirm each answer at once, busy, their job
    running), wait for its job, and read its card as the card's own follow-up reads it: the
    response."""
    import re
    from html import unescape

    from modules.nsot import capture_job

    r = c.post(path, data=data)
    html = r.get_data(as_text=True)
    assert r.status_code == 202 and 'aria-busy="true"' in html, (r.status_code, html)
    url = unescape(re.search(r'id="nsot-export"[^>]*hx-get="([^"]+)"', html).group(1))
    job = re.search(r"[?&]job=([0-9a-f]{32})", url).group(1)
    assert capture_job.wait(job, 30), "the export's job did not end in 30 s"
    got = c.get(url)
    got.posted = r
    return got


def test_a_network_with_its_own_list_says_why_once_in_settings_words(lab, monkeypatch):
    """Stage 5 step 6 (each fact once, plain words): on a network whose devices are its own
    list, the card's notice says why no export can be made, in Settings' words ("its own
    list"), never the source's key, and no disabled Export from NetBox… says it again."""
    import re
    from html import unescape

    monkeypatch.setattr("modules.inventory.source_config.load",
                        lambda name: {"source": "local"})
    rest = OP.last(NET)
    assert rest["netbox"] is False and rest["state"] == "none", rest
    assert rest["source_words"] == (f"{NET}'s devices come from its own list, not NetBox: an "
                                    "NSOT export is NetBox's view of a network"), rest
    html = _client().get(f"/v2/sdn/apps?list={NET}").get_data(as_text=True)
    card = html.split('id="nsot-export"', 1)[1].split("</section>", 1)[0]
    text = unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", card)))
    assert text.count("an NSOT export is NetBox's view of a network") == 1, text
    assert "'local'" not in unescape(card) and 'data-op="nsot-export"' not in card, card
    # Drawing it changed nothing: still none committed, nothing announced.
    assert OP.last(NET)["state"] == "none" and lab["announced"] == []


def test_sdn_apps_draws_the_card_none_committed_and_its_preview_commits_nothing(lab):
    c = _client()
    html = c.get(f"/v2/sdn/apps?list={NET}").get_data(as_text=True)
    assert 'id="nsot-export"' in html and "none committed" in html
    assert f"{NET} has no committed NSOT export" in html
    assert 'data-op="nsot-export"' in html and "Export from NetBox…" in html
    # Pressed: the preview draws, and nothing is committed.
    assert _answer(c, "/v2/sdn/export/preview", {"list": NET}).status_code == 200
    assert OP.last(NET)["state"] == "none" and _data_announced(lab) == []


def test_the_apps_region_redraws_on_the_export_and_draws_the_new_commit(lab):
    """Every screen reading the export shows the new state: the Apps region listens for both
    keys a commit and a fetch announce, and its redraw after a commit draws the commit."""
    import re

    c = _client()
    p = OP.preview(NET)
    assert _answer(c, "/v2/sdn/export/confirm", {"list": NET, "hash": p["hash"],
                                                 "sha256": p["sha256"],
                                                 "base_blob": ""}).status_code == 200
    html = c.get(f"/v2/sdn/view?list={NET}&tab=apps").get_data(as_text=True)
    trigger = re.search(r'<div id="sdn"[^>]*hx-trigger="([^"]*)"', html).group(1)
    assert "nmas:nsot_export from:body" in trigger and "nmas:code_repo from:body" in trigger
    assert f"sha256:{p['sha256'][:4]}…{p['sha256'][-4:]}" in html and ">committed<" in html


def test_the_preview_and_confirm_answer_in_the_cards_place_and_declare_what_moved(lab):
    c = _client()
    r = _answer(c, "/v2/sdn/export/preview", {"list": NET})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Commit the export" in html and "data-holds-live" in html
    p = OP.preview(NET)
    assert f'name="hash" value="{p["hash"]}"' in html
    assert f'name="sha256" value="{p["sha256"]}"' in html
    assert "none: this is Default's first export" in html
    r = _answer(c, "/v2/sdn/export/confirm", {"list": NET, "hash": p["hash"],
                                              "sha256": p["sha256"], "base_blob": ""})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Committed Default's NSOT export" in html, html
    assert "nsot_export" in r.posted.headers.get("X-NMAS-Invalidates", "")
    assert OP.last(NET)["state"] == "ok"
    rest = c.get(f"/v2/sdn/apps?list={NET}").get_data(as_text=True)
    assert f"sha256:{p['sha256'][:4]}…{p['sha256'][-4:]}" in rest and ">committed<" in rest


def test_c4689_in_progress_counts_a_preview_and_a_commit_done_never_failed(lab):
    """C4689 (seen in C2858's shots: the top bar said "2 failed" after two previews): In
    progress reads each finished export job by its own payload (`in_flight.page_finished_row`).
    A preview drawn, a commit landed and a confirm refused are each drawn at their own level."""
    import re
    from html import unescape

    from modules import in_flight

    def row_of(got, kind):
        # The job's id as `_answer` reads it: from the busy card's follow-up address.
        url = unescape(re.search(r'id="nsot-export"[^>]*hx-get="([^"]+)"',
                                 got.posted.get_data(as_text=True)).group(1))
        job = re.search(r"[?&]job=([0-9a-f]{32})", url).group(1)
        return in_flight.page_finished_row({"job": job, "list": NET,
                                            "kind": kind, "page": "/v2/sdn/apps",
                                            "finished_at": 0}, "someone")
    c = _client()
    pressed = _answer(c, "/v2/sdn/export/preview", {"list": NET})
    row = row_of(pressed, OP.PREVIEW_KIND)
    total = OP.preview(NET)["changes"]["total"]
    assert (row["level"], row["outcome"]) == ("ok", "done"), row
    assert row["words"] == f"previewed: {total} changes, waits for your Commit", row
    p = OP.preview(NET)
    form = {"list": NET, "hash": p["hash"], "sha256": p["sha256"], "base_blob": ""}
    row = row_of(_answer(c, "/v2/sdn/export/confirm", form), OP.KIND)
    assert (row["level"], row["outcome"], row["words"]) == ("ok", "done", "committed"), row
    # The same confirm again: the committed file moved since its preview, so it is refused,
    # drawn failed with the reason.
    row = row_of(_answer(c, "/v2/sdn/export/confirm", form), OP.KIND)
    assert (row["level"], row["outcome"]) == ("danger", "failed"), row
    assert row["words"].startswith("not committed: "), row


def test_c4698_in_progress_names_an_export_job_in_its_own_case(lab):
    """C4698 (the row C4689's control printed): In progress named a finished export job
    "Nsot export preview", the kind with its first letter raised. Preview and Commit pressed:
    each finished row names its job "NSOT export preview" and "NSOT export", from the one
    table of names (`in_flight.OPERATION_NAMES`), as the running row does."""
    import re
    from html import unescape

    from modules import in_flight

    def row_of(got, kind):
        url = unescape(re.search(r'id="nsot-export"[^>]*hx-get="([^"]+)"',
                                 got.posted.get_data(as_text=True)).group(1))
        job = re.search(r"[?&]job=([0-9a-f]{32})", url).group(1)
        return in_flight.page_finished_row({"job": job, "list": NET,
                                            "kind": kind, "page": "/v2/sdn/apps",
                                            "finished_at": 0}, "someone")
    c = _client()
    row = row_of(_answer(c, "/v2/sdn/export/preview", {"list": NET}), OP.PREVIEW_KIND)
    assert row["device"] == "NSOT export preview", row
    p = OP.preview(NET)
    form = {"list": NET, "hash": p["hash"], "sha256": p["sha256"], "base_blob": ""}
    row = row_of(_answer(c, "/v2/sdn/export/confirm", form), OP.KIND)
    assert (row["device"], row["words"]) == ("NSOT export", "committed"), row
    running = in_flight.running_row({"page_url": "/v2/sdn/apps", "kind": OP.KIND,
                                     "net": NET, "started": ""}, "someone")
    assert running["name"] == "NSOT export", running


def test_c4697_the_preview_s_table_stacks_by_its_labels_at_phone_width(lab):
    """C4697 (seen in C2858's shot at 390: four squeezed columns, "Interface / s" broken): the
    preview's table is one of the tables drawn stacked at phone width (`stack-table`, its rule
    in static/css/nmas-v2.css), and every cell carries the label it is drawn with there."""
    import re

    # The first export: each kind the records hold added, end hosts in the quiet row.
    html = _answer(_client(), "/v2/sdn/export/preview", {"list": NET}).get_data(as_text=True)
    table = html[html.index('<table class="table export-changes'):]
    table = table[:table.index("</table>")]
    assert re.match(r'<table class="[^"]*\bstack-table\b', table), table[:120]
    body = table[table.index("<tbody"):]
    cells = re.findall(r"<td\b[^>]*>", body)
    assert cells and all("data-l=" in c for c in cells), [c for c in cells if "data-l=" not in c]


def test_c4690_the_card_names_one_of_a_kind_in_the_singular(lab):
    """C4690 (seen in C2858's shot of the committed card: "1 services"): the card at rest
    counts what the export holds, one of a kind in the singular, more in the plural."""
    _p, done = _commit()
    assert done["outcome"] == "committed", done
    html = _client().get(f"/v2/sdn/apps?list={NET}").get_data(as_text=True)
    holds = html[html.index("<dt>Holds</dt>"):]
    holds = holds[:holds.index("</dd>")]
    assert len(lab["records"]["services"]) == 1, "the fixture holds one service"
    assert "1 service," in holds and "1 services" not in holds, holds
    assert f"{len(lab['records']['devices'])} devices," in holds, holds


def test_the_preview_draws_the_end_hosts_kind_by_name(lab):
    """C2776: the export's end hosts are drawn as their own kind, never among the devices."""
    from tests.test_nsot_export import _with_hosts

    lab["records"] = _with_hosts(lab["records"])
    html = _answer(_client(), "/v2/sdn/export/preview", {"list": NET}).get_data(as_text=True)
    row = html[html.index('data-l="Kind">End hosts'):]
    row = row[:row.index("</tr>")]
    assert "(2 now)" in row and "h1" in row and "h2" in row
    devices = html[html.index('data-l="Kind">Devices'):]
    assert "h1" not in devices[:devices.index("</tr>")]
    # The effect of the press: a preview commits nothing and announces nothing.
    assert OP.last(NET)["state"] == "none" and _data_announced(lab) == []


def test_a_confirm_whose_hash_moved_answers_409_and_commits_nothing(lab):
    c = _client()
    p = OP.preview(NET)
    _rename_a_switch(lab)
    r = _answer(c, "/v2/sdn/export/confirm", {"list": NET, "hash": p["hash"],
                                              "sha256": p["sha256"], "base_blob": ""})
    html = r.get_data(as_text=True)
    assert r.status_code == 409 and "the export moved since the preview" in html
    assert "Preview again" in html and OP.last(NET)["state"] == "none"


def test_a_preview_naming_no_network_is_refused(lab):
    from modules.nsot import listref

    r = _client().post("/v2/sdn/export/preview", data={"list": "nowhere"})
    assert r.status_code == 400 and "there is no network named" in r.get_data(as_text=True)
    assert not listref.exists("nowhere") and OP.last(NET)["state"] == "none"


# ── C2860: NetBox is read in a job, never in the request ───────────────────────────────────────

@pytest.fixture
def held(lab, monkeypatch):
    """NetBox held: every read of it waits until the test lets it go (``state["go"]``), so a
    request that read NetBox could not answer while it is held."""
    import threading

    go = threading.Event()
    real = X.build

    def build(network, **kw):
        assert go.wait(30), "the test never let NetBox answer"
        return real(network, **kw)

    monkeypatch.setattr(X, "build", build)
    lab["go"] = go
    yield lab
    go.set()


def _follow(html):
    """The busy card's follow-up: its URL, its job's id and what it is triggered by."""
    import re
    from html import unescape

    m = re.search(r'id="nsot-export"[^>]*hx-get="([^"]+)" hx-trigger="([^"]+)"', html)
    assert m, html
    url = unescape(m.group(1))
    return url, re.search(r"[?&]job=([0-9a-f]{32})", url).group(1), m.group(2)


def test_the_preview_answers_busy_while_netbox_is_still_being_read(held):
    """C2860: Export from NetBox… answers before NetBox has (a 900-device network's reads
    take minutes, past the proxy's 100 s): the card at rest, its control busy on itself and
    the live redraw held, following its job on `in_progress` until the preview replaces it."""
    from modules.nsot import capture_job

    c = _client()
    r = c.post("/v2/sdn/export/preview", data={"list": NET})
    html = r.get_data(as_text=True)
    assert r.status_code == 202 and "Reading NetBox…" in html and 'aria-busy="true"' in html
    assert "data-holds-live" in html and "Export from NetBox…" not in html
    url, job, trigger = _follow(html)
    assert trigger == "nmas:in_progress from:body"
    assert capture_job.get(job)["state"] == "running"
    # Read again while NetBox is still held: still busy, never an empty preview.
    again = c.get(url)
    assert again.status_code == 200 and "Reading NetBox…" in again.get_data(as_text=True)
    held["go"].set()
    assert capture_job.wait(job, 30)
    done = c.get(url).get_data(as_text=True)
    assert "Commit the export" in done and f'name="preview_job" value="{job}"' in done
    assert 'aria-busy="true"' not in done
    assert OP.last(NET)["state"] == "none" and _data_announced(held) == []
    # What the card follows: the job's start and its end, each announced on `in_progress`.
    assert held["announced"].count((("in_progress",), "in-progress")) >= 2


def test_the_commit_answers_busy_on_its_preview_and_draws_its_result(held):
    """The confirm reads NetBox again (its check), so it runs as a job too: the preview it
    was confirmed from is drawn with Commit busy on itself and no Cancel (a commit under way
    cannot be cancelled), then the result replaces it."""
    from modules.nsot import capture_job

    c = _client()
    held["go"].set()
    first = _answer(c, "/v2/sdn/export/preview", {"list": NET})
    _, preview_job, _ = _follow(first.posted.get_data(as_text=True))
    p = OP.preview(NET)
    held["go"].clear()
    r = c.post("/v2/sdn/export/confirm", data={"list": NET, "hash": p["hash"],
                                               "sha256": p["sha256"], "base_blob": "",
                                               "preview_job": preview_job})
    html = r.get_data(as_text=True)
    assert r.status_code == 202 and "Committing…" in html and 'aria-busy="true"' in html
    assert "Commit the export" not in html and ">Cancel<" not in html
    assert "none: this is Default's first export" in html
    url, job, _ = _follow(html)
    assert f"preview_job={preview_job}" in url and OP.last(NET)["state"] == "none"
    held["go"].set()
    assert capture_job.wait(job, 30)
    done = c.get(url)
    assert done.status_code == 200
    assert "Committed Default's NSOT export" in done.get_data(as_text=True)
    assert OP.last(NET)["state"] == "ok"


def test_a_run_this_server_holds_no_record_of_is_refused_and_says_where_to_look(lab):
    """A job lost to a restart, or past its keep, or another network's, is never drawn as an
    empty preview or a result: refused, naming where a commit would be recorded."""
    from html import unescape

    from modules.nsot import capture_job

    c = _client()
    r = c.get(f"/v2/sdn/export?list={NET}&job={'a' * 32}")
    html = unescape(r.get_data(as_text=True))
    assert r.status_code == 409 and "holds no record of Default's export run aaaaaaaa" in html
    assert "History › Commits" in html
    # Another network's run is not this one's.
    job = capture_job.start("Elsewhere", "x", ACTOR, lambda _j: {"ok": True}, kind=OP.PREVIEW_KIND)
    assert capture_job.wait(job, 30)
    r = c.get(f"/v2/sdn/export?list={NET}&job={job}")
    assert r.status_code == 409 and "holds no record" in r.get_data(as_text=True)


def test_in_progress_lists_the_run_and_its_link_reopens_its_card(lab):
    """C3082's class: a job says where it reopens. The export's run is listed by In progress,
    its link SDN › Apps with the run's card in the export card's place."""
    from modules.nsot import capture_job

    c = _client()
    done = _answer(c, "/v2/sdn/export/preview", {"list": NET})
    _, job, _ = _follow(done.posted.get_data(as_text=True))
    (row,) = [r for r in capture_job.card_jobs() if r["job"] == job]
    assert row["page"] == f"/v2/sdn/apps?list={NET}&export_job={job}", row
    html = c.get(row["page"]).get_data(as_text=True)
    assert "Commit the export" in html and f'name="preview_job" value="{job}"' in html
    # Without the job, the card at rest.
    assert "Commit the export" not in c.get(f"/v2/sdn/apps?list={NET}").get_data(as_text=True)
