"""A deleted network stays deleted: its Settings page says so with no actions, every write naming
it is refused, and no read makes its folder again (C1029, W2's B7; C1074).

W2 (2026-10-17, step 40, screenshot 39): after W2 walk's delete, `/v2/settings/network/W2%20walk`
drew every card with Save and Preview, and "Make W2 walk standalone…", while Default read
"0 networks inherit". Three seconds after the delete a READ (Needs attention's drift row,
`drift_check._state_file` → `network_store.own(create=True)` → `get_list_data_dir`) had made
`lists/w2_walk/` again, empty; `listref.exists` counts a folder on disk as a network, so every
guard asking it let the page draw, and a switch there wrote the folder's settings.

On the real app over a temporary store with four networks (tests/test_settings_v2's
`networks`), Branch deleted through the real preview and confirm.
"""

import json
import os
import re

import pytest

from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

GROUP = "grafana"


def _flat(r):
    return re.sub(r"\s+", " ", r.get_data(as_text=True))


def _main(html):
    m = re.search(r'<main id="main"[^>]*>(.*)</main>', html, re.S)
    assert m, "no main"
    return m.group(1)


@pytest.fixture
def gone(networks):  # noqa: F811
    """Branch, deleted through the real preview and confirm."""
    c = networks["client"]
    pv = _flat(c.post("/v2/settings/network/Branch/delete/preview",
                      headers={"HX-Request": "true"}))
    fp = re.search(r'name="fingerprint" value="([0-9a-f]+)"', pv).group(1)
    r = c.post("/v2/settings/network/Branch/delete",
               data={"typed": "Branch", "fingerprint": fp}, headers={"HX-Request": "true"})
    assert r.status_code == 200 and "Branch is deleted:" in _flat(r)
    networks["folder"] = networks["dir"] / "lists" / "branch"
    networks["moved"] = sorted((networks["dir"] / "lists_removed").glob("branch-*"))
    assert not networks["folder"].exists() and len(networks["moved"]) == 1
    return networks


def _left(n):
    """Every file and folder under lists/branch, which must not exist."""
    f = n["folder"]
    if not f.exists():
        return None
    return sorted(os.path.relpath(os.path.join(d, x), f)
                  for d, subs, files in os.walk(f) for x in subs + files) or ["(empty folder)"]


class TestTheDeletedNetwork_sPage:
    def test_it_says_when_by_whom_and_where_its_data_is(self, gone):
        from modules import csp

        r = gone["client"].get("/v2/settings/network/Branch")
        html = _flat(r)
        assert r.status_code == 410 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        main = _main(html)
        assert "<strong>Branch was deleted</strong>" in main, main[:800]
        assert f"lists_removed/{gone['moved'][0].name}" in main
        # When, by the one clock: the viewer's zone, its UTC instant on the hover.
        assert re.search(r'\(<time class="clock" datetime="20[0-9T:-]+Z" data-clock="date-seconds"'
                         r' title="\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC">[A-Z][a-z]{2} \d{1,2} '
                         r'\d\d:\d\d:\d\d( \S+)?</time>\)', main), main[:800]
        rec = [json.loads(l) for l in (gone["dir"] / "settings_record.jsonl")
               .read_text().splitlines()][-1]
        assert rec["kind"] == "network_delete" and rec["folder"] == \
            f"lists_removed/{gone['moved'][0].name}", "the delete's record names the folder"
        # Drawn by display name (board E2a), the record keeping the identity.
        assert rec["actor_label"] and f"by {rec['actor_label'].split('@')[0]}" in main
        assert f"by {rec['actor_label']}" not in main, "the identity is never the page's words"

    def test_it_offers_no_action(self, gone):
        """Only the scope bar's navigation: no card, no form, nothing that posts, no switch."""
        main = _main(_flat(gone["client"].get("/v2/settings/network/Branch")))
        page = main.split('id="network-deleted"', 1)
        assert len(page) == 2
        for absent in ("<form", "hx-post", 'method="post"', "set-card", "Save", "Preview",
                       "standalone", "Delete Branch", "Inventory source", 'class="tabs"'):
            assert absent not in main, absent
        assert "<b>Branch</b><small>deleted: it has left every page</small>" in main

    def test_c1113_the_shell_s_count_and_chips_answer_as_on_any_page(self, gone):
        """C1113 (the operator, W3 step 5): on a deleted network's page the Needs attention
        badge read "?" and the Integrations and Update chips were missing. The shell's
        requests on that page name no network (the deleted one is never written in), so each
        reads the installation's, as on any page: the count a number, the strip drawn, Update
        answered."""
        c = gone["client"]
        page = c.get("/v2/settings/network/Branch").get_data(as_text=True)
        asks = {}
        for slot in ("attention-count", "nmas-strip", "nmas-update"):
            tag = re.search(rf'<[^>]*\bid="{slot}"[^>]*>', page)
            assert tag, slot
            url = re.search(r'hx-get="([^"]+)"', tag.group(0)).group(1).replace("&amp;", "&")
            assert "Branch" not in url, (slot, url)
            asks[slot] = c.get(url, headers={"HX-Request": "true"})
        for slot, r in asks.items():
            assert r.status_code == 200, (slot, r.status_code, r.get_data(as_text=True)[:200])
        count = asks["attention-count"].get_data(as_text=True)
        assert "count-unreadable" not in count and not re.search(r">\s*\?\s*</span>", count)
        assert asks["nmas-strip"].get_data(as_text=True).strip(), "the strip draws its sources"

    def test_a_name_that_never_was_a_network_is_said_one_way(self, networks, monkeypatch):  # noqa: F811
        """Stage 5 step 6 (the survey's Settings line: "One statement (deleted, or never
        existed), not both"): a page whose network is no network and was never deleted says so
        in its subtitle, its notice and the strip alike, never "no longer" or "deleted"; it
        writes nothing."""
        from types import SimpleNamespace

        from modules import network_admin
        from modules.nsot import listref
        # A name in the address that is no network is refused before the page (list_param's
        # guard); the page meets one as the active network, which Settings opens on.
        monkeypatch.setattr(listref, "exists", lambda name: name != "Ghost")
        monkeypatch.setattr(listref, "active", lambda: SimpleNamespace(name="Ghost"))
        assert network_admin.deletion("Ghost") == {}
        before = sorted(p.name for p in (networks["dir"] / "lists").iterdir())
        r = networks["client"].get("/v2/settings")
        main = _main(_flat(r))
        assert "Ghost is not a network: it has no settings to show or change." in main, main
        assert "<strong>Ghost is not a network.</strong>" in main
        assert "<b>Ghost</b><small>not a network</small>" in main, main
        assert "no longer" not in main and "deleted: it has left every page" not in main
        assert sorted(p.name for p in (networks["dir"] / "lists").iterdir()) == before

    def test_another_network_s_query_still_draws_the_deleted_page(self, gone):
        """The picker reloaded the path with Default's name (W2): the path's network is the
        page's, and it is deleted."""
        r = gone["client"].get("/v2/settings/network/Branch?list=Default")
        assert r.status_code == 410 and "<strong>Branch was deleted</strong>" in _flat(r)

    def test_a_name_that_never_was_a_network_is_still_refused(self, gone):
        r = gone["client"].get("/v2/settings/network/Nowhere")
        assert r.status_code == 404 and r.get_json()["unknown_list"] == "Nowhere"


def _sidebar(html):
    m = re.search(r'<nav class="sidebar".*?</nav>', html, re.S)
    assert m, "no sidebar"
    return m.group(0)


class TestALinkNamingItLeadsToDefault:
    """C1190 (the operator, W4 step 69, 2026-10-17): after W4 walk's delete, every sidebar link
    the page had drawn still named it (`?list=W4 walk`), and Devices answered raw JSON ("There
    is no device list named 'W4 walk'"). A v2 page asked for a deleted network now goes to the
    same page for Default, which says the network was deleted, and every link it draws names
    Default; a name that never was a network keeps the refusal."""

    def test_devices_naming_it_redirects_to_default_s_devices_with_a_note(self, gone):
        c = gone["client"]
        r = c.get("/v2/devices?list=Branch")
        assert r.status_code == 302, (r.status_code, r.get_data(as_text=True)[:300])
        assert r.headers["Location"] == "/v2/devices?list=Default&deleted=Branch", \
            r.headers["Location"]
        page = c.get(r.headers["Location"])
        html = _flat(page)
        assert page.status_code == 200 and "<h1>Devices" in html
        assert "Branch was deleted" in html, "the page says why it shows Default"
        side = _sidebar(html)
        assert "list=Branch" not in side and "Branch" not in side, side[:600]
        assert 'href="/v2/devices?list=Default"' in side

    def test_a_device_page_of_it_leads_to_default_s_devices(self, gone):
        r = gone["client"].get("/v2/device/r1?list=Branch")
        assert r.status_code == 302
        assert r.headers["Location"] == "/v2/devices?list=Default&deleted=Branch"

    def test_the_note_is_said_only_for_a_network_that_was_deleted(self, gone):
        """A hand-typed `deleted=` naming a live or never-existing network says nothing."""
        for name in ("Default", "Nowhere"):
            html = _flat(gone["client"].get(f"/v2/devices?list=Default&deleted={name}"))
            assert f"{name} was deleted" not in html, name

    def test_an_htmx_part_naming_it_is_still_refused_in_place(self, gone):
        """A part swaps into the page that asked: a whole page redirected into it would be
        drawn inside a card, so a part keeps its refusal (drawn "Couldn't load" in place)."""
        r = gone["client"].get("/v2/devices/table?list=Branch", headers={"HX-Request": "true"})
        assert r.status_code == 404 and r.get_json()["unknown_list"] == "Branch"

    def test_a_name_that_never_was_a_network_keeps_today_s_refusal(self, gone):
        """The control: a mistyped network is not a deleted one."""
        r = gone["client"].get("/v2/devices?list=Nowhere")
        assert r.status_code == 404 and r.get_json()["unknown_list"] == "Nowhere"
        assert "There is no device list named 'Nowhere'" in r.get_json()["error"]


def _writes(app):
    """Every v2 write whose PATH names a network (`<list_name>`), filled: the population a
    page drawn before the delete can still send. Found from the app's routes, not listed."""
    out = []
    for rule in app.url_map.iter_rules():
        if "POST" not in rule.methods or not rule.rule.startswith("/v2/") or \
                "list_name" not in rule.arguments:
            continue
        url = rule.rule
        for arg in rule.arguments:
            url = re.sub(rf"<(?:[a-z_]+:)?{arg}>",
                         {"list_name": "Branch", "group": GROUP}.get(arg, "x"), url)
        out.append((rule.endpoint, url))
    return sorted(out)


class TestEveryWriteNamingItIsRefused:
    def test_the_population_is_every_settings_write(self, gone):
        import app as A

        got = dict(_writes(A.app))
        for endpoint in ("settings_v2.group_switch", "settings_v2.group_save",
                         "settings_v2.mode_switch", "settings_v2.network_source_apply",
                         "settings_v2.network_source_preview", "settings_v2.network_delete"):
            assert endpoint in got, endpoint
        assert len(got) >= 9, sorted(got)          # 9 measured 2026-10-17

    def test_each_is_refused_by_name_and_writes_nothing(self, gone):
        """A stale page's Save, switch, mode, source or delete: refused before its view, naming
        Branch and that it was deleted. Before C1029 a switch or mode with ANY fingerprint made
        `lists/branch/` again (`apply_group` and `apply_mode` make the folder before checking)."""
        import app as A

        c = gone["client"]
        form = {"to": "own", "fingerprint": "0" * 16, "loaded": "{}", "typed": "Branch",
                "source": "local", GROUP + "_url": "http://192.0.2.99:3000"}
        answered = {}
        for endpoint, url in _writes(A.app):
            r = c.post(url, data=form, headers={"HX-Request": "true"})
            answered[endpoint] = (r.status_code, (r.get_json(silent=True) or {}).get("error", ""))
            assert _left(gone) is None, f"{endpoint} made lists/branch: {_left(gone)}"
        wrong = {e: a for e, a in answered.items()
                 if a[0] != 404 or "'Branch' was deleted" not in a[1]
                 or "lists_removed/branch-" not in a[1]}
        assert wrong == {}, wrong


class TestNoReadMakesItsFolder:
    """C1074: a read never creates a network's folder; and the one accessor that creates
    (`config.get_list_data_dir`) never makes a deleted network's, whoever asks."""

    def test_the_drift_record_s_reads_create_nothing(self, gone):
        from modules import drift_check as D

        assert D._load_state("Branch") == {}
        assert D._is_disabled("Branch") is False
        assert _left(gone) is None, f"the drift reads made lists/branch: {_left(gone)}"

    def test_needs_attention_s_drift_row_creates_nothing(self, gone):
        """The read W2 saw: Needs attention's drift source, for the deleted network."""
        from modules import attention
        from modules import drift_check as D

        # A checker of its own (its constructor starts nothing), asked as the page asks it.
        got = attention.drift_source(status=lambda: D.DriftChecker().status("Branch"))
        assert got is not None
        assert _left(gone) is None, f"the drift row made lists/branch: {_left(gone)}"

    def test_the_inventory_source_s_read_creates_nothing(self, gone):
        """`source_config.load` runs under every read of a network's inventory: it reads, and
        only `save` makes the folder, for a deleted network and for a name no network has."""
        from modules.inventory import source_config

        assert source_config.load("Branch")["source"] == "local"
        assert _left(gone) is None, f"source_config.load made lists/branch: {_left(gone)}"
        assert source_config.get_source("Nowhere") == "local"
        assert not (gone["dir"] / "lists" / "nowhere").exists(), \
            "source_config.load made a folder for a name no network has"

    @pytest.mark.parametrize("ask", ["accessor", "own_create", "resolve"])
    def test_the_accessor_never_makes_a_deleted_network_s_folder(self, gone, ask):
        """The shape: whoever asks the one accessor that creates, read or write, a deleted
        network's folder is not made. (A writer that makes its own folder, `write_atomic` or
        `os.makedirs`, does not ask it: v2's writes naming the network are refused before their
        view, `TestEveryWriteNamingItIsRefused`.)"""
        from modules import config, network_store
        from modules.nsot import listref

        asked = {"accessor": lambda: config.get_list_data_dir("Branch"),
                 "own_create": lambda: network_store.own("Branch", "x.json", create=True),
                 "resolve": lambda: listref.resolve("Branch")}[ask]
        if ask == "own_create":
            # C1092: a writer is refused outright, so it is never handed the path to write in.
            with pytest.raises(network_store.NetworkDeleted, match="'Branch' was deleted"):
                asked()
        else:
            asked()
        assert _left(gone) is None, f"{ask} made lists/branch: {_left(gone)}"

    def test_a_network_never_deleted_still_gets_its_folder(self, gone):
        from modules import config

        assert os.path.isdir(config.get_list_data_dir("Lab-3"))
        assert os.path.isdir(config.get_list_data_dir("Brand New"))

    def test_c1092_its_repository_lock_is_refused_and_its_folder_never_made(self, gone):
        """C1092: every repository writer (goldens, intent, the DHCP records) takes the lock
        first, and the lock file beside the repository made the deleted network's folder
        again; the lock is refused now, naming it, and a live network's is taken as before."""
        from modules import config, network_store
        from modules.nsot import repo as R

        with pytest.raises(network_store.NetworkDeleted, match="'branch' was deleted"):
            with R.repo_lock(str(gone["folder"] / "config_repo")):
                pass
        assert _left(gone) is None, f"the lock made lists/branch: {_left(gone)}"
        live = os.path.join(config.get_list_data_dir("Lab-3"), "config_repo")
        with R.repo_lock(live):
            assert os.path.exists(live + ".lock.holder")

    def test_c1092_no_store_write_or_lock_makes_its_folder_again(self, gone):
        """C1092: a per-network store makes its folder through `filestore`'s lock or atomic
        write (the reads engine's records, the SDN analyst's, privileged runs' and others), and
        either made the deleted network's folder again; both refuse now, naming it, a real
        writer (a read run's record) is refused, and a live network's are made as before."""
        from modules import config, filestore, network_store
        from modules.nsot import reads

        target = str(gone["folder"] / "store" / "x.json")
        with pytest.raises(network_store.NetworkDeleted, match="'branch' was deleted"):
            filestore.write_atomic(target, "{}")
        with pytest.raises(network_store.NetworkDeleted, match="'branch' was deleted"):
            with filestore.PathLock(target):
                pass
        with pytest.raises(network_store.NetworkDeleted, match="'branch' was deleted"):
            reads.begin("Branch", "20261226T000000000000Z-" + "0" * 32, ["192.0.2.1"],
                        ["show version"], "op@example.invalid")
        assert _left(gone) is None, f"a store write made lists/branch: {_left(gone)}"
        live = os.path.join(config.list_data_path("Lab-3"), "store", "x.json")
        with filestore.PathLock(live):
            filestore.write_atomic(live, "{}")
        assert os.path.isfile(live)

    def test_c1092_a_mode_is_kept_and_a_deleted_network_s_folder_refused(self, gone, tmp_path):
        from modules import filestore, network_store

        with pytest.raises(network_store.NetworkDeleted, match="'branch' was deleted"):
            filestore.make_dirs(str(gone["folder"] / "probes" / "x"), mode=0o700)
        assert _left(gone) is None
        made = tmp_path / "own" / "folder"
        filestore.make_dirs(str(made), mode=0o700)
        assert made.is_dir() and (made.stat().st_mode & 0o777) == 0o700


#: The folders the product makes with `os.makedirs` itself, each with why (C1092): config's
#: accessor, whose own guard is C1074's; `make_dirs`, the one maker; creating a network, the one
#: act that may make a deleted network's folder again; and an app's file tree laid out in a
#: folder that must not exist yet (the call's refusal of an existing one is its point).
OWN_MAKERS = {
    "modules/config.py": "the folder accessor itself (`get_list_data_dir`, C1074's guard), "
                         "and the data folder's own setup",
    "modules/filestore.py:make_dirs": "the one maker every other folder goes through",
    "modules/device.py:create_device_list": "creating a network: a deleted network's name is "
                                            "made again here, and its tombstone goes with it",
    "modules/apps/channel.py:stage": "a fresh folder an app's tree is laid out in: an "
                                     "existing one is refused, by design",
    "modules/apps/channel.py:stage_sdk": "a fresh folder the SDK is laid out in: an existing "
                                          "one is refused, by design",
}


def _own_makers(source: str, path: str) -> list:
    """``["<path>:<function>", ...]``: each `os.makedirs` call *source* makes, by its function."""
    import ast

    out = []

    def walk(node, where):
        for child in ast.iter_child_nodes(node):
            name = where
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = child.name
            if (isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute)
                    and child.func.attr == "makedirs" and isinstance(child.func.value, ast.Name)
                    and child.func.value.id == "os"):
                out.append(f"{path}:{where}")
            walk(child, name)
    walk(ast.parse(source), "<module>")
    return out


def test_c1092_every_folder_the_product_makes_is_made_here():
    """C1092: every folder the product (modules/, routes/) makes goes through
    `filestore.make_dirs`, which refuses a deleted network's folder, but those `OWN_MAKERS`
    names with why. Parsed, never matched as text; a planted call is found, and the scan reads
    every product file."""
    import subprocess

    planted = _own_makers("def f(p):\n    os.makedirs(p, exist_ok=True)\n", "planted.py")
    assert planted == ["planted.py:f"]
    files = subprocess.run(["git", "ls-files", "modules", "routes"], capture_output=True,
                           text=True, check=True).stdout.split()
    files = [f for f in files if f.endswith(".py")]
    assert len(files) > 400, len(files)
    found = []
    for path in files:
        with open(path, encoding="utf-8") as fh:
            found += _own_makers(fh.read(), path)
    stray = [f for f in found if f not in OWN_MAKERS and f.split(":")[0] not in OWN_MAKERS]
    assert not stray, f"made with os.makedirs, not filestore.make_dirs: {stray}"
    assert {f for f in found if f.startswith("modules/apps/channel.py")} == {
        k for k in OWN_MAKERS if k.startswith("modules/apps/channel.py")}, found


class TestAFolderLeftAtItsPath:
    """The host's state after C1074: `lists/w2_walk/` made again, empty. It must not bring the
    network back (the page drew live because `listref.exists` counted it)."""

    def test_it_is_not_a_network_and_its_page_says_deleted(self, gone):
        from modules.nsot import listref

        gone["folder"].mkdir()
        assert listref.exists("Branch") is False
        r = gone["client"].get("/v2/settings/network/Branch")
        assert r.status_code == 410 and "<strong>Branch was deleted</strong>" in _flat(r)
        r = gone["client"].post("/v2/settings/network/Branch/mode",
                                data={"to": "standalone", "fingerprint": "0" * 16},
                                headers={"HX-Request": "true"})
        assert r.status_code == 404 and "'Branch' was deleted" in r.get_json()["error"]
        assert _left(gone) == ["(empty folder)"], "the refused write wrote nothing there"


class TestTheNameCanBeMadeAgain:
    def test_a_new_network_of_the_deleted_name_is_live(self, gone):
        c = gone["client"]
        pv = _flat(c.post("/v2/settings/networks/new/preview", data={"name": "Branch"},
                          headers={"HX-Request": "true"}))
        fp = re.search(r'name="fingerprint" value="([0-9a-f]+)"', pv).group(1)
        r = c.post("/v2/settings/networks/new", data={"name": "Branch", "fingerprint": fp},
                   headers={"HX-Request": "true"})
        assert r.status_code == 200 and "Created Branch" in _flat(r), _flat(r)[:600]
        assert gone["folder"].is_dir()
        r = c.get("/v2/settings/network/Branch")
        assert r.status_code == 200 and 'id="card-' + GROUP + '"' in _flat(r)
        assert "was deleted" not in _main(_flat(r))


def test_c1842_its_controller_credentials_go_with_it_and_a_new_one_inherits_none(
        networks):  # noqa: F811
    """C1842: deleting a network clears its controller connections' credentials (its flow
    intent moves with its folder), so a new network of the same name inherits none; another
    network's credential stays, and the delete's record says how many were cleared."""
    from modules import credentials
    from modules.sdn import connections as SC

    SC._write("Branch", [{"name": "ctl", "kind": "odl", "url": "https://192.0.2.50:8181"}],
              "operator@example.invalid")
    mine = SC.credential_key(SC._owner("Branch"), "ctl")
    credentials.set_controller_credential(mine, username="u", password="branch-pw")
    credentials.set_controller_credential("default/ctl", username="u", password="default-pw")
    assert SC.credential_keys_of("Branch") == [mine]
    c = networks["client"]
    pv = _flat(c.post("/v2/settings/network/Branch/delete/preview",
                      headers={"HX-Request": "true"}))
    fp = re.search(r'name="fingerprint" value="([0-9a-f]+)"', pv).group(1)
    r = c.post("/v2/settings/network/Branch/delete",
               data={"typed": "Branch", "fingerprint": fp}, headers={"HX-Request": "true"})
    assert r.status_code == 200 and "Branch is deleted:" in _flat(r), _flat(r)[:600]
    assert credentials.controller_credential_info(mine)["set"] is False
    assert credentials.controller_credential_info("default/ctl")["set"] is True
    rec = [json.loads(l) for l in (networks["dir"] / "settings_record.jsonl")
           .read_text().splitlines()][-1]
    assert rec["kind"] == "network_delete" and rec["controller_credentials"] == 1, rec
    pv = _flat(c.post("/v2/settings/networks/new/preview", data={"name": "Branch"},
                      headers={"HX-Request": "true"}))
    fp = re.search(r'name="fingerprint" value="([0-9a-f]+)"', pv).group(1)
    r = c.post("/v2/settings/networks/new", data={"name": "Branch", "fingerprint": fp},
               headers={"HX-Request": "true"})
    assert r.status_code == 200 and "Created Branch" in _flat(r), _flat(r)[:600]
    assert SC.connections("Branch")["connections"] == []
    assert credentials.controller_credential_info(
        SC.credential_key(SC._owner("Branch"), "ctl"))["set"] is False


class TestItsTombstoneOutlivesItsFolder:
    """C1185: a deleted network's tombstone was its moved-aside folder alone, so tidying
    `lists_removed/` away (as the operator asked for W2 to W4's) would let a stale tab or a read
    naming the network make it again. The delete is recorded in the registry itself now
    (`device.deleted_networks`), read raw, so the folder accessor can ask it before the registry
    exists."""

    @staticmethod
    def _tidied(gone):
        import shutil

        shutil.rmtree(gone["moved"][0])
        assert not gone["moved"][0].exists()
        return gone

    def test_the_delete_is_recorded_in_the_registry(self, gone):
        reg = json.loads((gone["dir"] / "device_lists.json").read_text())
        stone = reg["deleted"]["Branch"]
        assert "Branch" not in reg["lists"]
        assert stone["slug"] == "branch"
        assert stone["archive"] == f"lists_removed/{gone['moved'][0].name}"
        assert re.fullmatch(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ", stone["at"]), stone

    def test_its_folder_tidied_away_it_stays_deleted_and_nothing_makes_it(self, gone):
        from modules import config, network_admin, network_store
        from modules.nsot import listref

        self._tidied(gone)
        assert network_admin.is_deleted("Branch")
        assert network_admin.folder_deleted(str(gone["folder"]))
        config.get_list_data_dir("Branch")
        listref.resolve("Branch")
        with pytest.raises(network_store.NetworkDeleted, match="'Branch' was deleted"):
            network_store.own("Branch", "x.json", create=True)
        assert _left(gone) is None, f"lists/branch was made again: {_left(gone)}"

    def test_its_page_says_where_its_data_went_and_that_it_is_gone(self, gone):
        self._tidied(gone)
        r = gone["client"].get("/v2/settings/network/Branch")
        main = _main(_flat(r))
        assert r.status_code == 410, r.status_code
        assert "<strong>Branch was deleted</strong>" in main, main[:800]
        assert (f"Its data was moved to <code>lists_removed/{gone['moved'][0].name}</code>, and "
                "that folder has been removed since.") in main, main[:800]
        assert "kept, never erased" not in main
        # Who is still the delete's record's, matched by the folder the tombstone names.
        assert "names no delete of it" not in main, main[:800]

    def test_made_again_its_tombstone_goes(self, gone):
        from modules import device, network_admin

        c = gone["client"]
        pv = _flat(c.post("/v2/settings/networks/new/preview", data={"name": "Branch"},
                          headers={"HX-Request": "true"}))
        fp = re.search(r'name="fingerprint" value="([0-9a-f]+)"', pv).group(1)
        r = c.post("/v2/settings/networks/new", data={"name": "Branch", "fingerprint": fp},
                   headers={"HX-Request": "true"})
        assert r.status_code == 200 and "Created Branch" in _flat(r), _flat(r)[:600]
        assert "Branch" not in device.deleted_networks()
        assert not network_admin.is_deleted("Branch")

    def test_no_registry_yet_is_no_tombstone_and_creates_nothing(self, tmp_path, monkeypatch):
        """The folder accessor asks `is_deleted` on a fresh install, where the registry's
        reader is what makes Default's folder through that accessor: the tombstones are read
        from the file raw, so an absent or unreadable one is none, never a recursion."""
        from modules import device

        missing = tmp_path / "device_lists.json"
        monkeypatch.setattr(device, "DEVICE_LISTS_CONFIG", str(missing))
        assert device.deleted_networks() == {}
        assert not missing.exists()
        missing.write_text("[not a registry")
        assert device.deleted_networks() == {}
        missing.write_text(json.dumps({"lists": {}, "deleted": {"Old": {"slug": "old"},
                                                               "Bad": "not a record"}}))
        assert device.deleted_networks() == {"Old": {"slug": "old"}}
