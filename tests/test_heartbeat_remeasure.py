"""Re-measuring the heartbeat windows from the app (NSOT_PLAN P.7; the operator,
2026-10-01: "the fix is a console command with a placeholder; re-measuring a
window must be an action in the app"). On s3's REAL arrivals and sysUpTime
around its reboot (`tests/fixtures/heartbeat/s3_reboot.json`), through the
script's OWN measurement (`scripts/nmas-heartbeat-rules`, loaded): the preview
draws each device's installed and new window with what it is measured from and
the check's verdict, writes nothing, and names its datasource from the
installed rules (never a placeholder); the confirm measures again, refuses a
moved measurement, writes the file and records who; the page then names the
ONE host step with every value filled in, until the installed file is the one
written. The heartbeat check's Needs attention action opens the page."""

import json
import os
import re
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: The page draws the heartbeat-plan reader's held plan (C3166), so a page test runs the REAL
#: reader first, as its schedule would, into the test's own store.
pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")


def _held() -> dict:
    """Run the heartbeat-plan reader once, as its schedule would, and return its document."""
    from modules import reader_job
    from modules.readers import heartbeat_plan as HP
    return reader_job.run_once(HP.READER, announce=None)


def heartbeat_world(monkeypatch, tmp_path):
    """The page's world: s3's captured arrivals and restart, an installed rule for s3 only,
    s9 told to heartbeat with none, Loki and Prometheus answered from the capture."""
    from modules import heartbeat_windows as HW
    with open(os.path.join(ROOT, "tests", "fixtures", "heartbeat", "s3_reboot.json"),
              encoding="utf-8") as fh:
        s3 = json.load(fh)
    H = HW._script()
    restarts = []
    for series in s3["sysUpTime"]:
        restarts.extend(H.restart_windows([tuple(v) for v in series["values"]]))
    written = tmp_path / "written" / "nmas-heartbeat.yaml"
    installed = tmp_path / "etc" / "nmas-heartbeat.yaml"
    installed.parent.mkdir()
    from tests.conftest import CAPTURED_SYSLOG_JOB
    doc = H.build({"s3": {"basis": "measured", "window": 1337, "lo": 515.1, "hi": 575.5,
                          "n": 40, "rate": 0.55}}, "lokiuid1", 300,
                  f'job="{CAPTURED_SYSLOG_JOB}"')
    installed.write_text(H.render(doc), encoding="utf-8")
    monkeypatch.setattr(H, "OUT", str(written))
    monkeypatch.setattr(H, "_loki_url", lambda arg: "http://loki.invalid")
    monkeypatch.setattr(H, "expected_devices", lambda: ({"s3", "s9"}, []))
    state = {"arrivals": list(s3["arrivals"]), "queries": []}

    def arrivals(url, h, hours=6, query=""):
        state["queries"].append(query)
        return [] if H.CONFIG_EVENT in query or h != "s3" else list(state["arrivals"])
    monkeypatch.setattr(H, "loki_arrivals", arrivals)
    monkeypatch.setattr(H, "prometheus_restarts", lambda hosts, hours=6: ({"s3": restarts}, ""))
    monkeypatch.setattr(HW, "_script", lambda: H)
    monkeypatch.setattr(HW, "INSTALLED", str(installed))
    monkeypatch.setattr("modules.settings_schema.get_setting",
                        lambda key, default=None: 300 if key == "syslog_heartbeat_seconds" else default)
    return {"H": H, "HW": HW, "written": written, "installed": installed, "state": state}


@pytest.fixture
def lab(monkeypatch, tmp_path):
    return heartbeat_world(monkeypatch, tmp_path)


def _untouched(lab):
    """What drawing the page must leave as it was: the rules written (`written`, absent until
    a confirm), the installed rules by their bytes, and what Loki was asked (`queries`)."""
    return (lab["written"].exists(), lab["installed"].read_bytes(),
            list(lab["state"]["queries"]))


def _plan(lab):
    return lab["HW"].plan(lab["H"], str(lab["installed"]))


class TestThePreview:
    def test_each_device_installed_beside_measured_with_the_checks_verdict(self, lab):
        p = _plan(lab)
        rows = {r["device"]: r for r in p["rows"]}
        s3 = rows["s3"]
        assert s3["installed"] == {"window": 1337, "basis": "measured"}
        assert s3["new"]["basis"] == "measured" and s3["restarts"] == 1
        assert s3["check"].startswith("current    s3: window 1337 s")
        # A device told to heartbeat with no rule: MISSING, and it changes.
        assert rows["s9"]["installed"] is None and rows["s9"]["changes"]
        assert rows["s9"]["check"].startswith("MISSING    s9")
        assert "restarts excluded" in p["restarts"] and "s3 (1)" in p["restarts"]

    def test_the_datasource_comes_from_the_installed_rules_never_a_placeholder(self, lab):
        p = _plan(lab)
        assert p["uid"] == "lokiuid1" and "lokiuid1" in p["text"] and "<" not in p["uid"]

    def test_the_preview_writes_nothing(self, lab):
        _plan(lab)
        assert not lab["written"].exists()

    def test_no_loki_is_refused_by_name(self, lab, monkeypatch):
        # Premise corrected (Stage 5 step 6, the survey's Heartbeat line): the refusal is its
        # own kind (`NoLogStore`, a `Refused`), in words with no product's name, so the page
        # draws it as a setup step with its link.
        monkeypatch.setattr(lab["H"], "_loki_url", lambda arg: "")
        with pytest.raises(lab["HW"].NoLogStore,
                           match="no log store is connected to measure from") as got:
            _plan(lab)
        assert isinstance(got.value, lab["HW"].Refused) and "Loki" not in str(got.value)
        assert not lab["written"].exists()

    @pytest.mark.usefixtures("syslog_job_measured")
    def test_the_job_is_measured_from_loki_and_every_query_and_rule_takes_it(self, lab,
                                                                             monkeypatch):
        """C963: the preview asks Loki which job holds the devices' syslog, never a name."""
        from tests.test_heartbeat_rules import planted_loki
        planted_loki(monkeypatch, ["site_syslog"])
        p = _plan(lab)
        assert lab["state"]["queries"]
        assert all(q.startswith('{job="site_syslog"} ') for q in lab["state"]["queries"])
        assert '{job="site_syslog"} |= "NMAS-HEARTBEAT"' in p["text"]
        assert "network_syslog" not in p["text"]

    @pytest.mark.usefixtures("syslog_job_measured")
    def test_no_syslog_job_is_refused_by_name_and_nothing_measured(self, lab, monkeypatch):
        from tests.test_heartbeat_rules import planted_loki
        planted_loki(monkeypatch, [])
        with pytest.raises(lab["HW"].Refused,
                           match="the syslog job could not be measured from http://loki.invalid: "
                                 "no job in Loki holds a device's syslog line"):
            _plan(lab)
        assert lab["state"]["queries"] == []

    def test_an_unknown_datasource_is_refused_never_guessed(self, lab, monkeypatch):
        lab["installed"].unlink()
        monkeypatch.delenv("NMAS_GRAFANA_LOKI_UID", raising=False)
        with pytest.raises(lab["HW"].Refused, match="datasource's UID is not known"):
            _plan(lab)


class TestTheConfirm:
    def test_it_writes_the_file_records_who_and_names_the_host_step(self, lab):
        HW = lab["HW"]
        p = _plan(lab)
        out = HW.apply(p["fingerprint"], "op@example.com", lab["H"], str(lab["installed"]))
        assert out["outcome"] == "written" and lab["written"].read_text() == p["text"]
        # The one install step (C1419): the rules file and its delete file, Grafana restarted,
        # the deletes proved, the delete file removed.
        assert out["host_step"] == (f"bash {HW.INSTALL_STEP} heartbeat {lab['written']} "
                                    f"{lab['installed']}")
        assert HW.last_written()["actor"] == "op@example.com"
        assert HW.state(str(lab["written"]), str(lab["installed"]))["pending"] is True

    def test_installed_is_said_once_the_file_grafana_loads_is_the_written_one(self, lab):
        HW = lab["HW"]
        p = _plan(lab)
        HW.apply(p["fingerprint"], "op@example.com", lab["H"], str(lab["installed"]))
        lab["installed"].write_text(lab["written"].read_text())
        assert HW.state(str(lab["written"]), str(lab["installed"]))["pending"] is False

    def test_a_moved_measurement_writes_nothing(self, lab):
        HW = lab["HW"]
        p = _plan(lab)
        lab["state"]["arrivals"].append(lab["state"]["arrivals"][-1] + 530.0)
        with pytest.raises(HW.Refused, match="moved since the preview"):
            HW.apply(p["fingerprint"], "op@example.com", lab["H"], str(lab["installed"]))
        assert not lab["written"].exists()

    def test_no_actor_is_refused(self, lab):
        with pytest.raises(lab["HW"].Refused, match="who made it"):
            lab["HW"].apply("x", "", lab["H"], str(lab["installed"]))


class TestThePage:
    def test_the_page_draws_rows_and_the_confirm_under_the_strict_policy(self, lab):
        import app as A
        _held()
        kept = _untouched(lab)
        r = A.app.test_client().get("/v2/monitoring/heartbeat")
        page = r.get_data(as_text=True)
        assert _untouched(lab) == kept, "drawing the page wrote the rules or asked Loki"
        assert r.status_code == 200 and "Content-Security-Policy" in r.headers
        assert 'id="hb-s3"' in page and 'id="hb-s9"' in page and "1337 s" in page
        assert 'id="hb-confirm"' in page
        # Monitoring's Heartbeat tab (C1528, board heartbeat-tab): reached from the tab with
        # nothing failing, and from the heartbeat check's row, drawn under Monitoring.
        assert re.search(r'<a class="tab on" href="/v2/monitoring/heartbeat\?list=Default" '
                         r'aria-current="page">Heartbeat</a>', page), "its own tab, lit"
        assert re.search(r'<a class="nav-item open" href="/v2/monitoring/overview\?list=Default">'
                         r'<svg[^>]*>.*?</svg><span>Monitoring</span>', page), \
            "drawn under Monitoring, where its tab is"
        # C901: the count agrees with the devices that need a window, and the restarts line
        # (the script's own clause) begins its sentence.
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", page))
        assert "1 of 2 devices needs a new window: the hourly check fails for it. Restarts " \
               "excluded (the gap across each is the boot, not the interval): s3 (1)." in said, said

    def test_under_another_network_the_page_says_its_rows_are_every_networks(self, lab, tmp_path,
                                                                            monkeypatch):
        """C1993: opened as ?list=Branch, the page draws the installation's windows (every
        network's devices told to heartbeat, Default's log store, one rules file) and says so,
        naming Branch, never as if the rows were Branch's; under Default it names none."""
        import app as A
        from tests.test_sdn_connections import make_networks
        make_networks(tmp_path, monkeypatch)
        client = A.app.test_client()
        _held()
        page = client.get("/v2/monitoring/heartbeat?list=Branch").get_data(as_text=True)
        line = re.search(r"<p class=\"muted\" data-installation-wide>(.*?)</p>", page, re.S)
        assert line, page[:2000]
        assert "every network's devices" in line.group(1) and "not only Branch's" in line.group(1)
        assert "Default's log store" in line.group(1)
        assert 'id="hb-s3"' in page, "the rows are drawn, named as the installation's"
        # Pressed from Branch's page, Write writes the installation's one rules file, as said.
        body = json.loads(re.search(r"data-body='([^']*)'", page).group(1).replace("&#34;", '"'))
        r = client.post("/v2/monitoring/heartbeat/apply?list=Branch", json=dict(body,
                                                                               picked=["s9"]))
        assert r.status_code == 200, r.get_json()
        assert set(TestATickedWrite._rules(lab["written"].read_text())) == {"s3", "s9"}
        _held()
        home = client.get("/v2/monitoring/heartbeat?list=Default").get_data(as_text=True)
        line = re.search(r"<p class=\"muted\" data-installation-wide>(.*?)</p>", home, re.S)
        assert line and "not only" not in line.group(1), line

    def test_no_log_store_is_a_setup_step_with_its_link_not_a_red_failure(self, lab,
                                                                          monkeypatch):
        """Stage 5 step 6 (the survey's Heartbeat line: "Lead with 'Not measured: no log store
        is connected', with a link"): with no log store the page says so as a warning, in
        words, linking Default's Integrations, never the red "Nothing was measured: no Loki"."""
        import app as A
        monkeypatch.setattr(lab["H"], "_loki_url", lambda arg: "")
        _held()
        page = A.app.test_client().get("/v2/monitoring/heartbeat").get_data(as_text=True)
        note = re.search(r'<div class="notice notice-warn" data-no-store>(.*?)</div>', page, re.S)
        assert note, page[:2000]
        assert "Not measured:" in note.group(1) and "no log store is connected" in note.group(1)
        assert "/v2/settings/network/Default" in note.group(1) and "tab=integrations" in \
            note.group(1), note.group(1)
        assert "Loki" not in note.group(1) and "notice-danger" not in page.split(
            'id="hb-windows"', 1)[1].split("</section>", 1)[0]
        assert not lab["written"].exists(), "drawing it wrote nothing"

    def test_after_the_confirm_the_page_names_the_host_step_with_real_values(self, lab):
        import app as A
        c = A.app.test_client()
        _held()
        page = c.get("/v2/monitoring/heartbeat").get_data(as_text=True)
        fp = json.loads(re.search(r"data-body='([^']*)'", page).group(1).replace("&#34;", '"'))
        r = c.post("/v2/monitoring/heartbeat/apply", json=fp)
        assert r.status_code == 200, r.get_json()
        _held()
        page = c.get("/v2/monitoring/heartbeat").get_data(as_text=True)
        step = re.search(r'<p class="cmd"><code>([^<]*)</code>', page)
        assert step and str(lab["written"]) in step.group(1) \
            and "c1419-install-alert-rules.sh heartbeat" in step.group(1)
        assert "NOT YET INSTALLED" in page

    def test_the_heartbeat_checks_action_opens_the_page_with_no_placeholder(self):
        from modules import job_health as J
        job = next(j for j in J.JOBS if j["unit"] == "nmas-heartbeat-check")
        assert job["remedy"]["href"] == "/v2/monitoring/heartbeat"
        assert "command" not in job["remedy"] and "<" not in json.dumps(job["remedy"])


class TestAnEarlierDeviceOfTheNameIsNotMeasured:
    """C1476 (the operator, 2026-10-21): the re-measure read a new r6's window from Loki's
    arrivals by NAME over 7 days, 1,723 gaps and 4 restarts of the RETIRED r6. Each device is
    measured from its own life: its heartbeats, configuration changes and restarts after its
    name's cut (`retire.name_cuts_everywhere`), planted here as a real retire commit of s3 in
    the network's repository."""

    @pytest.fixture(autouse=True)
    def _lists(self, monkeypatch, tmp_path):
        """The network's repository in this test's own folder, never the store's."""
        monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path / "lists"))

    def _cut(self, at):
        from modules.config import list_data_path
        from tests.test_retire_leaves_nothing import plant_name_history

        plant_name_history(os.path.join(list_data_path("Default"), "config_repo"),
                           retired=[("s3", at)])

    def test_the_window_is_measured_from_the_names_cut_only(self, lab):
        H = lab["H"]
        whole = {r["device"]: r for r in _plan(lab)["rows"]}["s3"]
        boot = max(w[1] for w in H.prometheus_restarts(["s3"])[0]["s3"])
        cut = int(boot) + 1                     # the device of the name since its reboot
        self._cut(cut)
        s3 = {r["device"]: r for r in _plan(lab)["rows"]}["s3"]
        own = [t for t in lab["state"]["arrivals"] if t > cut]
        assert own and len(own) < len(lab["state"]["arrivals"]), "floor: the cut divides them"
        assert s3["new"]["n"] == len(H.gaps_from(own)) < whole["new"]["n"], (s3, whole)
        assert (whole["restarts"], s3["restarts"]) == (1, 0), \
            "the reboot before the cut was counted as the device's"

    def test_a_name_reused_since_its_history_is_provisional_and_reads_only_since(self, lab,
                                                                                 monkeypatch):
        """A new device of the name two hours old: none of the week's arrivals are its own, so
        its window is PROVISIONAL (the script's rule for a new device), and Loki is asked for
        the two hours since its cut, never the week."""
        H = lab["H"]
        asked = []
        real = H.loki_arrivals

        def arrivals(url, h, hours=6, query=""):
            asked.append(hours)
            return real(url, h, hours=hours, query=query)
        monkeypatch.setattr(H, "loki_arrivals", arrivals)
        self._cut(time.time() - 2 * 3600)
        s3 = {r["device"]: r for r in _plan(lab)["rows"]}["s3"]
        assert s3["new"]["basis"] == "provisional" and s3["new"]["n"] == 0, s3
        assert s3["restarts"] == 0
        short = {h for h in asked if h != H.LOOKBACK_HOURS}
        assert short and short <= {2, 3} and H.LOOKBACK_HOURS in asked, \
            f"s3 read for its two hours (rounded up); s9, uncut, for the lookback: {asked}"


class TestOnlyWhatNeedsIt:
    """Measured on the host (2026-10-01): 7 of 9 windows would move by a few
    seconds while all 9 were current. A write costs a Grafana restart, so it
    is offered, and done, only where the hourly check fails."""

    def test_a_current_device_needs_nothing_and_a_missing_one_does(self, lab):
        rows = {r["device"]: r for r in _plan(lab)["rows"]}
        assert rows["s3"]["needs"] is False and rows["s9"]["needs"] is True

    def test_c970_a_rule_reading_a_job_the_syslog_left_needs_a_window(self, lab):
        """C970: a current window on a rule whose query reads another job counts nothing and
        fires on a live device; Remeasure's check names it and offers the write, whose rule
        reads the job measured now."""
        from tests.conftest import CAPTURED_SYSLOG_JOB
        text = lab["installed"].read_text(encoding="utf-8")
        lab["installed"].write_text(text.replace(f'job="{CAPTURED_SYSLOG_JOB}"',
                                                 'job="renamed_syslog"'), encoding="utf-8")
        p = _plan(lab)
        rows = {r["device"]: r for r in p["rows"]}
        assert rows["s3"]["needs"] is True, rows["s3"]
        assert rows["s3"]["check"].startswith("WRONG JOB  s3: its rule reads "
                                              '{job="renamed_syslog"}'), rows["s3"]["check"]
        assert f'job="{CAPTURED_SYSLOG_JOB}"' in p["text"] and "renamed_syslog" not in p["text"]

    def test_with_every_window_current_there_is_no_confirm_and_apply_refuses(self, lab, monkeypatch):
        import app as A
        monkeypatch.setattr(lab["H"], "expected_devices", lambda: ({"s3"}, []))
        p = _plan(lab)
        assert p["needs"] == 0
        _held()
        page = A.app.test_client().get("/v2/monitoring/heartbeat").get_data(as_text=True)
        assert 'id="hb-confirm"' not in page and "nothing needs writing" in page
        with pytest.raises(lab["HW"].Refused, match="nothing was written"):
            lab["HW"].apply(p["fingerprint"], "op@example.com", lab["H"], str(lab["installed"]))
        assert not lab["written"].exists()


class TestATickedWrite:
    """C1482 (the operator, 2026-10-21, Lab 8): with ten devices at 300 s a heartbeat arrives
    about every 30 s and a measure takes 10 to 15 s, so a confirm bound to the whole file
    (every rule's description carries its gap count) was refused three times running, and s3's
    window moved between previews. A ticked write binds each ticked device to the window the
    preview showed, and every other device keeps the rule Grafana runs now."""

    @staticmethod
    def _rules(text):
        import yaml
        doc = yaml.safe_load(text) or {}
        return {r["labels"]["device"]: r for g in doc["groups"] for r in g["rules"]}

    def test_a_ticked_write_keeps_the_others_installed_rule_while_their_measure_moves(self, lab):
        HW = lab["HW"]
        p = _plan(lab)
        lab["state"]["arrivals"].append(lab["state"]["arrivals"][-1] + 530.0)
        # The whole-file confirm races the heartbeat that just arrived...
        with pytest.raises(HW.Refused, match="moved since the preview"):
            HW.apply(p["fingerprint"], "op@example.com", lab["H"], str(lab["installed"]))
        # ...and the ticked one writes s9 alone, s3 as Grafana runs it.
        out = HW.apply(p["fingerprint"], "op@example.com", lab["H"], str(lab["installed"]),
                       picked=["s9"], bound=p["bound"])
        assert out["outcome"] == "written"
        written = self._rules(lab["written"].read_text())
        installed = self._rules(lab["installed"].read_text())
        assert written["s3"] == installed["s3"]
        assert written["s9"]["labels"]["window_basis"] == "provisional"
        assert HW.last_written()["picked"] == ["s9"]
        assert set(HW.last_written()["windows"]) == {"s9"}

    def test_a_ticked_window_that_moved_is_refused_naming_both(self, lab):
        HW = lab["HW"]
        p = _plan(lab)
        with pytest.raises(HW.Refused, match=r"s9's window moved since the preview: previewed "
                                             r"1 s provisional, measured now " +
                                             re.escape(p["bound"]["s9"])):
            HW.apply(p["fingerprint"], "op@example.com", lab["H"], str(lab["installed"]),
                     picked=["s9"], bound={"s9": "1 s provisional"})
        assert not lab["written"].exists()

    def test_nothing_ticked_writes_nothing(self, lab):
        HW = lab["HW"]
        p = _plan(lab)
        with pytest.raises(HW.Refused, match="no device was ticked"):
            HW.apply(p["fingerprint"], "op@example.com", lab["H"], str(lab["installed"]),
                     picked=[], bound=p["bound"])
        assert not lab["written"].exists()

    def test_an_inseparable_device_is_never_ticked_by_default(self, lab, monkeypatch):
        """C1489 (the operator, 2026-10-21 04:16 UTC): s3 drew ticked at 1568 s right after a
        write, where the check calls it INSEPARABLE: no window tells one miss from two. A
        device that needs a window no window can satisfy is not ticked; the row says why, and
        its tick stays for a person who chooses it."""
        import app as A
        HW, real = lab["HW"], lab["HW"].plan

        def plan(*a, **k):
            p = real(*a, **k)
            for r in p["rows"]:
                if r["device"] == "s3":
                    r["needs"], r["new"] = True, dict(r["new"], basis="inseparable")
            return p
        monkeypatch.setattr(HW, "plan", plan)
        _held()
        kept = _untouched(lab)
        page = A.app.test_client().get("/v2/monitoring/heartbeat").get_data(as_text=True)
        assert _untouched(lab) == kept, "drawing the page wrote the rules or asked Loki"
        s3 = re.search(r'<input[^>]*id="hb-pick-s3"[^>]*>', page).group(0)
        s9 = re.search(r'<input[^>]*id="hb-pick-s9"[^>]*>', page).group(0)
        assert "checked" not in s3 and "checked" in s9, (s3, s9)
        assert "no window is right; the cause is the device's clock</span>" in page

    def test_the_page_ticks_what_needs_a_window_and_posts_the_ticks(self, lab):
        import app as A
        c = A.app.test_client()
        _held()
        page = c.get("/v2/monitoring/heartbeat").get_data(as_text=True)
        s9 = re.search(r'<input[^>]*id="hb-pick-s9"[^>]*>', page).group(0)
        s3 = re.search(r'<input[^>]*id="hb-pick-s3"[^>]*>', page).group(0)
        assert 'name="pick"' in s9 and "checked" in s9 and "checked" not in s3
        body = json.loads(re.search(r"data-body='([^']*)'", page).group(1).replace("&#34;", '"'))
        assert set(body["bound"]) == {"s3", "s9"}
        r = c.post("/v2/monitoring/heartbeat/apply", json=dict(body, picked=["s9"]))
        assert r.status_code == 200, r.get_json()
        assert set(self._rules(lab["written"].read_text())) == {"s3", "s9"}


class TestTheHeldPlan:
    """C3166: the page measured the plan on every load (13.7 s and 13.9 s for Default's 12
    devices on the NMAS host, 2026-12-17). The heartbeat-plan reader holds it; the page draws
    what it holds with its age and measures nothing. Counted, never timed: `plan`'s calls."""

    @staticmethod
    def _count(lab, monkeypatch):
        calls, real = [], lab["HW"].plan

        def plan(*a, **k):
            calls.append(1)
            return real(*a, **k)
        monkeypatch.setattr(lab["HW"], "plan", plan)
        return calls

    def test_a_load_and_a_redraw_measure_nothing(self, lab, monkeypatch):
        import app as A
        calls = self._count(lab, monkeypatch)
        doc = _held()
        assert doc["last_attempt"]["ok"] and len(calls) == 1, (doc["last_attempt"], calls)
        c = A.app.test_client()
        for _ in range(3):
            page = c.get("/v2/monitoring/heartbeat").get_data(as_text=True)
        assert len(calls) == 1, "a page load measured the plan"
        assert 'id="hb-s3"' in page and 'id="hb-held"' in page and "Measured <time" in page
        assert 'hx-trigger="nmas:heartbeat_plan from:body"' in page, "it redraws when it moves"

    def test_before_the_first_read_the_page_says_so_and_measures_nothing(self, lab, monkeypatch):
        import app as A
        calls = self._count(lab, monkeypatch)
        page = A.app.test_client().get("/v2/monitoring/heartbeat").get_data(as_text=True)
        assert calls == [] and 'id="hb-s3"' not in page
        assert "The heartbeat windows have not been read yet" in page, page[:3000]
        assert 'id="hb-confirm"' not in page

    def test_a_refusal_keeps_the_last_plan_and_says_why(self, lab, monkeypatch):
        import app as A
        _held()
        monkeypatch.setattr(lab["H"], "_loki_url", lambda arg: "")
        doc = _held()
        page = A.app.test_client().get("/v2/monitoring/heartbeat").get_data(as_text=True)
        assert 'id="hb-s3"' in page, "the last good plan is drawn"
        assert "This is the last good measurement: no log store is connected" in page
        assert doc["last_attempt"]["ok"], "a refusal is the plan's answer, not a failed read"
        held = lab["HW"].held()
        assert held["plan"] and held["no_store"] and held["error"], \
            "the reader kept the last plan beside the refusal and its reason"

    def test_intent_inventory_and_settings_wake_it(self):
        from modules import reader_wakes
        assert reader_wakes.WOKEN_BY["heartbeat-plan"] == ("intent", "inventory", "settings")


T0 = 1_767_200_000.0


class TestTheHeldMeasurement:
    """C4725: the reader asked Loki for every device's week of arrivals at each 15-minute read
    (24 seven-day queries for Default's 12 devices, measured on the host 2026-12-31). It now
    keeps the measurement while what it is measured from stands, for at most `HOLD_SECONDS`,
    and compares the installed rules at every read. Counted, never timed: Loki's queries."""

    def test_c4725_a_second_read_asks_loki_nothing_and_is_dated_by_its_measurement(self, lab):
        q = lab["state"]["queries"]
        _held()
        first, asked = lab["HW"].held(), len(q)
        assert asked and first["plan"], "the first read measured"
        _held()
        again = lab["HW"].held()
        assert len(q) == asked, f"the second read asked Loki {len(q) - asked} more time(s)"
        assert again["plan"]["fingerprint"] == first["plan"]["fingerprint"]
        assert again["at"] == first["at"], "a held measurement is dated by its own time"

    def test_c4725_the_installed_rules_are_read_at_every_read(self, lab):
        q = lab["state"]["queries"]
        _held()
        asked = len(q)
        from tests.conftest import CAPTURED_SYSLOG_JOB
        H = lab["H"]
        doc = H.build({"s3": {"basis": "measured", "window": 999, "lo": 515.1, "hi": 575.5,
                              "n": 40, "rate": 0.55}}, "lokiuid1", 300,
                      f'job="{CAPTURED_SYSLOG_JOB}"')
        lab["installed"].write_text(H.render(doc), encoding="utf-8")
        _held()
        row = next(r for r in lab["HW"].held()["plan"]["rows"] if r["device"] == "s3")
        assert row["installed"]["window"] == 999, row
        assert len(q) == asked, "comparing the installed rules asked Loki"

    def test_c4725_a_restart_measures_again(self, lab, monkeypatch):
        q = lab["state"]["queries"]
        _held()
        asked = len(q)
        H = lab["H"]
        real, last = H.prometheus_restarts, float(lab["state"]["arrivals"][-1])
        monkeypatch.setattr(H, "prometheus_restarts", lambda hosts, hours=6: (
            {"s3": real(hosts)[0]["s3"] + [(last + 30.0, last + 60.0)]}, ""))
        _held()
        assert len(q) > asked, "a device's new restart did not measure again"

    def test_c4725_the_hold_ends_at_its_bound(self, lab):
        HW, H, q = lab["HW"], lab["H"], lab["state"]["queries"]
        held = {}
        HW.plan(H, str(lab["installed"]), held=held, now=T0)
        asked = len(q)
        assert held["key"] and held["reused"] is False
        HW.plan(H, str(lab["installed"]), held=held, now=T0 + HW.HOLD_SECONDS - 1)
        assert len(q) == asked and held["reused"] is True
        HW.plan(H, str(lab["installed"]), held=held, now=T0 + HW.HOLD_SECONDS)
        assert len(q) > asked and held["reused"] is False and held["at"] == T0 + HW.HOLD_SECONDS

    def test_c4725_the_write_measures_live_whatever_the_reader_holds(self, lab):
        q = lab["state"]["queries"]
        _held()
        asked = len(q)
        p = lab["HW"].held()["plan"]
        out = lab["HW"].apply(p["fingerprint"], "op@example.com", lab["H"],
                              str(lab["installed"]))
        assert out["outcome"] == "written" and len(q) > asked, "the Write did not measure"
