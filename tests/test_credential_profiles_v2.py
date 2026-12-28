"""Credentials › Profiles on v2 (CUTOVER's "Credential profiles", the board drawn 2026-10-10 under
the Phase 7 mode), on a credential store and change record in this test's own folder, through the
real routes, the real store (`credentials.save_profile`, `delete_profile`, `resolve`) and the
real History source.

- the tab says the resolver's order; with no store, that no profile is set;
- Add a profile saves a role profile as the verified person: the resolver gives it to a device
  with that role, the change is recorded (who, which, the fields) with no value, and no response
  carries the password;
- a profile under a name the resolver never reads says so on its row;
- Edit… keeps every field left empty, and records only what it set;
- a second profile of the same name, a new one without its password, and an edit that changes
  nothing are refused, nothing written;
- Delete… removes it and records it, and the device's login falls to the next source;
- an unreadable store is its own state, offering no Add;
- a request that is no person saves nothing;
- History's Credential profiles source draws each change.
"""

import json
import re

import pytest

PW, PW2, EN = "Prof-Pass-5531", "Prof-Pass-7720", "Prof-Enable-118"


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.credentials._FILE", str(tmp_path / "credential_profiles.json"))
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    # The page's top bar names the network it was opened from.
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    import app as A
    return {"client": A.app.test_client(), "dir": tmp_path}


def _changes(store):
    path = store["dir"] / "credential_changes.jsonl"
    return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []


def _add(store, **over):
    body = {"kind": "role", "value": "router", "username": "netops", "password": PW,
            "secret": ""}
    body.update(over)
    return store["client"].post("/v2/credentials/profiles", data=body)


def test_the_tab_says_the_order_and_that_none_is_set(store):
    html = store["client"].get("/v2/credentials/profiles?list=Lab").get_data(as_text=True)
    assert 'aria-current="page">Profiles</a>' in html
    assert ("then a profile for its <strong>platform</strong>, then for its <strong>kind</strong>"
            in html)
    assert "No profile is set (the store does not exist yet)" in html
    assert "Add a profile…" in html
    # C2363: none set is the store's state: a profile added through the tab's form is held,
    # and the tab no longer says none is set.
    assert _add(store).status_code == 200
    from modules import credentials
    assert [p["name"] for p in credentials.list_profiles()] == ["role:router"]
    html = store["client"].get("/v2/credentials/profiles?list=Lab").get_data(as_text=True)
    assert "No profile is set" not in html


def test_the_answer_leads_and_the_order_is_one_level_down(store):
    """Stage 5 step 6 (the answer within the first screen): the card led with a paragraph on
    the order a login comes from, and its answer ("No profile is set") came under it. The
    answer comes first; the order is a closed section after it, its words unchanged."""
    html = store["client"].get("/v2/credentials/profiles?list=Lab").get_data(as_text=True)
    card = html.split('aria-labelledby="cp-h"', 1)[1].split("</section>", 1)[0]
    order = re.search(r'<details class="evidence cp-order" data-keep="cp-order">(.*?)</details>',
                      card, re.S)
    assert order, "the order is a section of its own"
    assert "then a profile for its <strong>platform</strong>" in order.group(1)
    assert card.index("No profile is set") < order.start(), "the answer comes after the order"
    assert card.count("then a profile for its <strong>platform</strong>") == 1
    # The state the answer stands on: the store does not exist, as it says.
    assert not (store["dir"] / "credential_profiles.json").exists()


def test_add_saves_records_and_resolves_without_a_value_returned(store):
    from modules import credentials
    r = _add(store, secret=EN)
    html = r.get_data(as_text=True)
    assert r.status_code == 200, html[:400]
    assert "Saved role:router" in html and "username, password, secret set" in html
    assert PW not in html and EN not in html
    got = credentials.resolve("192.0.2.40", role="router")
    assert got["source"] == "profile:role:router" and got["password"] == PW
    (row,) = _changes(store)
    assert row["action"] == "saved" and row["profile"] == "role:router"
    assert row["fields"] == ["username", "password", "secret"]
    assert row["actor"] == "test-person@example.invalid"
    raw = (store["dir"] / "credential_changes.jsonl").read_text()
    assert PW not in raw and EN not in raw
    table = store["client"].get("/v2/credentials/profiles/region").get_data(as_text=True)
    assert "every router (its NetBox role has mercury_kind router)" in table and PW not in table


def test_a_name_the_resolver_never_reads_says_so(store):
    from modules import credentials
    credentials.save_profile("lab-admins", username="x", password=PW)
    from tests.test_invalidation_map import _wrote
    kept = _wrote()
    html = store["client"].get("/v2/credentials/profiles/region").get_data(as_text=True)
    assert _wrote() == kept, "drawing the profiles wrote the store or started a job"
    row = re.search(r'<th scope="row" class="mono">lab-admins</th>.*?</tr>', html, re.S).group(0)
    assert "read by nothing" in row


def test_edit_keeps_what_is_left_empty_and_records_only_what_it_set(store):
    from modules import credentials
    _add(store)
    r = store["client"].post("/v2/credentials/profiles",
                             data={"name": "role:router", "username": "netops2",
                                   "password": "", "secret": ""})
    assert r.status_code == 200 and "Saved role:router" in r.get_data(as_text=True)
    got = credentials.resolve("192.0.2.40", role="router")
    assert got["username"] == "netops2" and got["password"] == PW
    assert _changes(store)[-1]["fields"] == ["username"]


@pytest.mark.parametrize("case,body,words", [
    ("twice", {}, "a profile named role:router exists"),
    ("no password", {"value": "switch", "password": ""}, "needs its username and its password"),
    ("a spaced site", {"kind": "site", "value": "two words"}, "as one word"),
])
def test_refusals_write_nothing(store, case, body, words):
    if case == "twice":
        _add(store)
    before = (store["dir"] / "credential_profiles.json").read_text() \
        if (store["dir"] / "credential_profiles.json").exists() else None
    n = len(_changes(store))
    r = _add(store, **body)
    assert r.status_code == 400 and words in r.get_data(as_text=True)
    after = (store["dir"] / "credential_profiles.json").read_text() \
        if (store["dir"] / "credential_profiles.json").exists() else None
    assert after == before and len(_changes(store)) == n


def test_an_edit_that_changes_nothing_is_refused(store):
    _add(store)
    r = store["client"].post("/v2/credentials/profiles",
                             data={"name": "role:router", "username": "netops",
                                   "password": "", "secret": ""})
    assert r.status_code == 400 and "nothing was changed" in r.get_data(as_text=True)


def test_delete_records_and_the_login_falls_to_the_next_source(store):
    from modules import credentials
    _add(store)
    _add(store, kind="default", value="", username="fallback", password=PW2)
    form = store["client"].get("/v2/credentials/profiles/delete?name=role:router") \
        .get_data(as_text=True)
    assert "every router (its NetBox role has mercury_kind router)" in form and "next source" in form
    r = store["client"].post("/v2/credentials/profiles/delete", data={"name": "role:router"})
    assert r.status_code == 200 and "Deleted role:router" in r.get_data(as_text=True)
    got = credentials.resolve("192.0.2.40", role="router")
    assert got["source"] == "profile:default" and got["username"] == "fallback"
    assert _changes(store)[-1] == {**_changes(store)[-1], "action": "deleted",
                                   "profile": "role:router", "fields": []}


def test_an_unreadable_store_is_its_own_state(store):
    (store["dir"] / "credential_profiles.json").write_text("{not json")
    html = store["client"].get("/v2/credentials/profiles/region").get_data(as_text=True)
    assert "The profiles cannot be read" in html and "Add a profile…" not in html
    # C2363: unreadable is what the store does too: a save posted anyway is refused, and the
    # file is left as it was (an unreadable store refuses writes).
    r = _add(store)
    assert r.status_code != 200 or "Saved" not in r.get_data(as_text=True)
    assert (store["dir"] / "credential_profiles.json").read_text() == "{not json"


@pytest.mark.real_identity
def test_no_person_saves_nothing(store):
    r = _add(store)
    assert r.status_code in (401, 403)
    assert not (store["dir"] / "credential_profiles.json").exists() and not _changes(store)


def test_history_draws_each_change(store):
    from modules import history_sources as H
    _add(store)
    out = H.credential_profiles({"device": "", "since": None})
    (e,) = out["events"]
    assert e["kind"] == "credential" and e["what"].startswith("Credential profile role:router")
    assert "username, password set" in e["what"] and e["devices"] == []
    assert PW not in json.dumps(out)


# ── C2664: a profile's Test ──────────────────────────────────────────────────────────────────

def _row(host, source, ip="192.0.2.41"):
    return {"hostname": host, "ip": ip, "device_type": "cisco_ios", "_cred_source": source}


def test_the_test_signs_in_to_the_first_device_the_profile_covers():
    """The design's 16b ("the profile passes its Test"): the device is one whose login the
    resolver takes from the profile now, by network and then name; a device whose own login
    or network list comes first is never it; none covered is said."""
    from modules import credential_profiles_page as P
    lists = [("Lab", [_row("s2", "profile:role:switch"), _row("r2", "device-override"),
                      _row("r9", "profile:role:router"), _row("r1", "profile:role:router")]),
             ("Default", [_row("r5", "local-list:Lab")])]
    got = P.test_target("role:router", lists=lists)
    assert (got["network"], got["device"], got["covered"]) == ("Lab", "r1", 2), got
    none = P.test_target("site:nowhere", lists=lists)
    assert "no device takes its login from site:nowhere now" in none["refused"], none


def _tested(store, monkeypatch, ok=True, kind=""):
    from modules import credential_profiles_page as P
    from modules.nsot import capture_job

    _add(store)
    signed = []
    monkeypatch.setattr(P, "test_target", lambda name, lists=None: {
        "network": "Lab", "device": "r1", "row": _row("r1", "profile:" + name), "covered": 3})
    monkeypatch.setattr(
        "modules.nsot.credential_rotation.verify_new_credential",
        lambda device, username, password, secret=None: (
            signed.append((device["hostname"], username, password)),
            {"ok": True, "attempted": True, "config": "username netops secret 9 $9$x",
             "stage": "after_login"} if ok else
            {"ok": False, "attempted": True, "kind": kind, "stage": "connect",
             "error": "NetmikoAuthenticationException: Authentication failed."})[1])
    r = store["client"].post("/v2/credentials/profiles/test", data={"name": "role:router"})
    assert r.status_code == 202, r.status_code
    html = r.get_data(as_text=True)
    job = re.search(r"/v2/credentials/profiles/test/job/([^?\"]+)", html).group(1)
    assert 'hx-trigger="nmas:profile_test from:body"' in html, html
    assert capture_job.wait(job, 10)
    done = store["client"].get(f"/v2/credentials/profiles/test/job/{job}?name=role:router")
    return signed, done.get_data(as_text=True)


def test_a_test_says_which_device_it_signed_in_to_and_keeps_nothing(store, monkeypatch):
    signed, html = _tested(store, monkeypatch)
    assert signed == [("r1", "netops", PW)], "the profile's own login, from scratch"
    assert "Signed in to r1</strong> (Lab) as netops, read-only" in html, html
    assert "role:router gives its login to 3 devices now" in html
    assert PW not in html and "$9$x" not in html, "no value and no line it read is drawn"
    assert _changes(store)[-1]["action"] != "tested", "a Test is recorded nowhere"


def test_a_refused_login_is_said_as_the_device_s(store, monkeypatch):
    _signed, html = _tested(store, monkeypatch, ok=False, kind="refused")
    assert "Did not sign in to r1</strong> (Lab) as netops: the device refused the login" in html


def test_the_row_offers_test_only_for_a_profile_the_resolver_reads(store):
    _add(store)
    from modules import credentials
    credentials.save_profile("legacy-name", "old", PW2)
    html = store["client"].get("/v2/credentials/profiles/region").get_data(as_text=True)
    tests = re.findall(r'name="name" value="([^"]+)"><span class="op-act"><button[^>]*>'
                       r'<span class="op-idle">Test<', html)
    assert tests == ["role:router"], tests


def test_c3513_what_the_read_account_runs_is_said_from_its_lines():
    """C3513: the Read-only account card's "What it may run" says the level and the measured
    platforms the account's own lines use (`privilege_exec`), and that ping and traceroute
    wait on the installation's switch; never "measured before any device holds it"."""
    from modules import credential_profiles_page as CP
    from modules.nsot import privilege_exec as PE
    from modules.nsot.platform import FACT_WORDS
    assert f"privilege level {PE.READ_ACCOUNT_LEVEL}," in CP.READ_RUNS
    for dialect in PE.MEASURED:
        assert f"measured on {FACT_WORDS[dialect]}" in CP.READ_RUNS, dialect
    assert len(PE.MEASURED) == 1, "the words name one measured platform"
    assert "only when Settings › Installation › AI, the Read-only account card" in CP.READ_RUNS
    assert "before any device holds it" not in CP.READ_RUNS
