"""P.7's second generator: telemetry rules, one per device and subscription,
each naming its device (the operator, 2026-10-01: four "gRPC telemetry stream
lost" alerts after the redeploy, and Needs attention said "the rule names no
device").

On the nine REAL fleet configs (the routers declare subscriptions 101 and 102,
the switches none) and the REAL hand-built rule from the ruler capture
(`tests/fixtures/grafana/ruler.json`): the population is the committed
configuration; every rule carries `device` and `subscription`, selects exactly
its stream, and alerts on NoData; the Grafana reader resolves its device from
the label, where the hand-built rule resolves none.
"""

import importlib.machinery
import importlib.util
import json
from types import SimpleNamespace

import pytest
import yaml


def _load():
    loader = importlib.machinery.SourceFileLoader("tel_rules_under_test",
                                                  "scripts/nmas-telemetry-rules")
    spec = importlib.util.spec_from_loader("tel_rules_under_test", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


T = _load()
FLEET = "tests/fixtures/configs/fleet"
HOSTS = ["r1", "r2", "r3", "r4", "r5", "s1", "s2", "s3", "s4"]


def _golden(h):
    return open(f"{FLEET}/{h}.cfg", encoding="utf-8").read()


def _expected(golden=None):
    ref = SimpleNamespace(name="Lab")
    return T.expected(population=lambda: [(ref, {"hostname": h}) for h in HOSTS],
                      golden=golden or (lambda r, h: _golden(h)))


class TestThePopulationIsTheCommittedConfiguration:
    def test_the_routers_stream_and_the_switches_do_not(self):
        want, quiet, errors = _expected()
        # Counted from the configs here, not by the code under test.
        for h in HOSTS:
            declared = [l.split()[-1] for l in _golden(h).splitlines()
                        if l.startswith("telemetry ietf subscription ")]
            assert want.get(h, []) == sorted(declared, key=int), h
        assert want["r2"] == ["101", "102"]
        assert quiet == ["r5", "s1", "s2", "s3", "s4"] and errors == []

    def test_an_unreadable_golden_is_an_error_never_a_quiet_device(self):
        def golden(r, h):
            if h == "r3":
                raise OSError("git show failed")
            return _golden(h)
        want, quiet, errors = _expected(golden)
        assert "r3" not in want and "r3" not in quiet
        assert errors == ["r3: its committed golden could not be read (git show failed)"]


class TestTheRuleNamesItsDevice:
    @pytest.fixture
    def doc(self):
        return T.build(_expected()[0], "prom-uid")

    def test_one_rule_per_device_and_subscription(self, doc):
        rules = doc["groups"][0]["rules"]
        pairs = {(r["labels"]["device"], r["labels"]["subscription"]) for r in rules}
        assert pairs == {(h, s) for h in ("r1", "r2", "r3", "r4") for s in ("101", "102")}

    def test_each_selects_exactly_its_stream_and_alerts_on_no_data(self, doc):
        for r in doc["groups"][0]["rules"]:
            d, s = r["labels"]["device"], r["labels"]["subscription"]
            assert r["data"][0]["model"]["expr"] == (
                f'count(last_over_time({{device="{d}", subscription="{s}"}}[90s]))')
            assert r["noDataState"] == "Alerting" and r["execErrState"] == "Alerting"
            assert r["data"][0]["datasourceUid"] == "prom-uid"
            assert d in r["title"] and d in r["annotations"]["summary"]

    def test_the_grafana_reader_resolves_the_device_from_the_label(self, doc):
        from modules.readers.grafana_alerts import _instance_device, device_source
        r = doc["groups"][0]["rules"][0]
        src = device_source(r["labels"], [r["data"][0]["model"]["expr"]])
        assert src["from"] == "label"
        assert _instance_device({"device": "r1", "subscription": "101"}, src) == {
            "device": "r1", "device_from": "label"}

    def test_the_hand_built_rule_resolved_no_device(self):
        # The seam's other side, from the REAL ruler capture: what the four
        # alerts said.
        from modules.readers.grafana_alerts import device_source
        ruler = json.load(open("tests/fixtures/grafana/ruler.json", encoding="utf-8"))
        old = next(r for groups in ruler.values() for g in groups for r in g["rules"]
                   if r["grafana_alert"]["title"] == "gRPC telemetry stream lost")
        exprs = [d["model"].get("expr", "") for d in old["grafana_alert"]["data"]]
        assert "count by (source)" in exprs[0]
        assert device_source(old.get("labels") or {}, exprs)["from"] == "address_or_none"

    def test_the_rendered_file_round_trips(self, doc):
        assert yaml.safe_load(T.render(doc)) == doc

    def test_every_rule_is_labelled_a_warning_in_the_file_grafana_loads(self, doc):
        """C2970 (the operator, 2026-11-10: "Fix it in the provisioned Grafana alert rule (its
        severity label)"): a lost stream is visibility lost while its device answers. The
        label is in the rendered file as the host step counts it, one per rule."""
        rules = doc["groups"][0]["rules"]
        assert T.SEVERITY == "warning"
        assert len(rules) == 8 and all(r["labels"].get("severity") == "warning" for r in rules)
        loaded = yaml.safe_load(T.render(doc))["groups"][0]["rules"]
        assert [r["labels"].get("severity") for r in loaded] == ["warning"] * 8
        import re
        assert len(re.findall(r"(?m)^ +severity: warning$", T.render(doc))) == 8


class TestRefusalsAndTheCheck:
    def test_an_empty_population_is_refused(self):
        with pytest.raises(ValueError, match="the population is empty"):
            T.build({}, "prom-uid")

    def test_no_datasource_is_refused(self):
        with pytest.raises(ValueError, match="no Prometheus datasource UID"):
            T.build({"r1": ["101"]}, "")

    def test_the_check_names_each_stream(self):
        code, lines = T.check({("r1", "101"), ("r9", "101")}, {"r1": ["101", "102"]})
        assert code == T.EXIT_STALE
        assert lines == ["current    r1 subscription 101",
                         "MISSING    r1 subscription 102: configured to stream, no rule",
                         "EXTRA      r9 subscription 101: a rule for a stream no committed "
                         "configuration declares"]

    def test_current_is_exit_zero(self):
        assert T.check({("r1", "101")}, {"r1": ["101"]})[0] == T.EXIT_OK

    def test_c3148_a_rule_without_the_severity_label_is_not_current(self):
        """C3148: an installed rule with no severity label, or another one, is named, never
        read as current; a rule carrying `SEVERITY` is."""
        doc = {"groups": [{"rules": [
            {"labels": {"device": "r1", "subscription": "101", "severity": T.SEVERITY}},
            {"labels": {"device": "r1", "subscription": "102"}},
            {"labels": {"device": "r2", "subscription": "101", "severity": "critical"}}]}]}
        code, lines = T.check(T.installed(doc), {"r1": ["101", "102"], "r2": ["101"]},
                              T.labels_off(doc))
        assert code == T.EXIT_STALE
        assert lines == [
            "current    r1 subscription 101",
            f"LABEL      r1 subscription 102: its rule has no severity label, not "
            f"{T.SEVERITY!r}",
            f"LABEL      r2 subscription 101: its rule has severity label 'critical', not "
            f"{T.SEVERITY!r}"]
        assert T.reported(lines)[0].startswith("FOUND: 2 of 3 stream(s)"), T.reported(lines)

    def test_main_writes_then_checks_current(self, monkeypatch, tmp_path, capsys):
        out = tmp_path / "nmas-telemetry.yaml"
        want = _expected()
        monkeypatch.setattr(T, "expected", lambda: want)
        assert T.main(["--datasource-uid", "prom-uid", "--out", str(out)]) == T.EXIT_OK
        said = capsys.readouterr().out
        assert "wrote 8 rule(s)" in said and "not streaming: s1" in said
        # The hand-built rule's line says what the grafana-alerts store holds (2026-11-03): here
        # the test's data folder holds no store, so whether the rule exists is not known.
        assert ('Whether the hand-built rule "gRPC telemetry stream lost" is still in Grafana is '
                'not known') in said
        assert T.main(["--check", "--out", str(out)]) == T.EXIT_OK
        assert "telemetry rules current for 8 stream(s)" in capsys.readouterr().out

    def test_a_check_that_found_something_ran_and_job_health_says_what(self, monkeypatch,
                                                                        tmp_path, capsys):
        """C1791: a stream with no rule ended the run 1, so the check read as failing. It ends
        ok, and its own printed lines, through the journal, are job health's finding."""
        from modules import attention, job_health
        from tests.test_job_health import LOADED, NOW, _line, _runner
        out, (want, quiet, errors) = tmp_path / "nmas-telemetry.yaml", _expected()
        monkeypatch.setattr(T, "expected", lambda: (want, quiet, errors))
        assert T.main(["--datasource-uid", "prom-uid", "--out", str(out)]) == T.EXIT_OK
        host = sorted(want)[0]
        more = dict(want, **{host: list(want[host]) + ["999"]})
        monkeypatch.setattr(T, "expected", lambda: (more, quiet, errors))
        capsys.readouterr()
        assert T.main(["--check", "--out", str(out)]) == T.EXIT_OK
        said = capsys.readouterr().out.splitlines()
        assert said[0] == "FOUND: 1 of 9 stream(s) need a person"
        unit = "nmas-telemetry-check"
        job = next(j for j in job_health.JOBS if j["unit"] == unit)
        journal = "\n".join([_line(NOW - 61, f"{unit}[7]: {l}") for l in said]
                            + [_line(NOW - 60, f"systemd[1]: {unit}.service: Deactivated "
                                               "successfully.")])
        s = job_health.job_status(job, NOW, _runner(LOADED, journal))
        assert s["state"] == "found" and s["action"]["label"].startswith("Regenerate the tele")
        assert attention.finding_event(s) == f"MISSING {host} subscription 999"

    def test_no_rules_file_at_all_is_a_failed_run(self, monkeypatch, tmp_path):
        want = _expected()
        monkeypatch.setattr(T, "expected", lambda: want)
        assert T.main(["--check", "--out", str(tmp_path / "none.yaml")]) == T.EXIT_STALE

    def test_main_with_an_unreadable_golden_writes_nothing(self, monkeypatch, tmp_path, capsys):
        out = tmp_path / "nmas-telemetry.yaml"
        monkeypatch.setattr(T, "expected", lambda: ({"r1": ["101"]}, [], ["r3: boom"]))
        assert T.main(["--datasource-uid", "prom-uid", "--out", str(out)]) == T.EXIT_UNPROVEN
        assert not out.exists() and "UNPROVEN: r3: boom" in capsys.readouterr().out

    def test_the_datasource_is_read_from_grafana_when_none_is_given(self, monkeypatch,
                                                                    tmp_path, capsys):
        """The operator, 2026-10-01: the host step said `--datasource-uid <...>`."""
        from types import SimpleNamespace
        out = tmp_path / "nmas-telemetry.yaml"
        want = _expected()
        monkeypatch.setattr(T, "expected", lambda: want)
        front = {"defaultDatasource": "Prometheus", "datasources": {
            "Prometheus": {"uid": "efwpn8hr7sfeob", "type": "prometheus"},
            "Loki": {"uid": "lokiuid", "type": "loki"}}}

        class G:
            def is_configured(self):
                return True

            def _get(self, path):
                assert path == "api/frontend/settings"
                return {"ok": True, "response": SimpleNamespace(json=lambda: front)}

        monkeypatch.setattr("modules.integrations.grafana.GrafanaIntegration", G)
        assert T.main(["--out", str(out)]) == T.EXIT_OK
        assert "datasource Prometheus (efwpn8hr7sfeob), read from Grafana" in capsys.readouterr().out
        assert "efwpn8hr7sfeob" in out.read_text()

    def test_two_prometheus_sources_and_no_default_is_refused_naming_them(self):
        from types import SimpleNamespace
        front = {"defaultDatasource": "Loki", "datasources": {
            "Prom A": {"uid": "a1", "type": "prometheus"},
            "Prom B": {"uid": "b2", "type": "prometheus"},
            "Loki": {"uid": "l", "type": "loki"}}}
        g = SimpleNamespace(is_configured=lambda: True, _get=lambda p: {
            "ok": True, "response": SimpleNamespace(json=lambda: front)})
        with pytest.raises(ValueError) as exc:
            T.grafana_datasource(client=g)
        assert "2 Prometheus datasources and none is the default (Prom A a1, Prom B b2)" \
            in str(exc.value)

    def test_the_hourly_check_reads_the_installed_file_and_job_health_watches_it(self):
        """C304's last part (2026-10-01): the check the heartbeat has. It reads
        the PROVISIONED copy, since the checkout's file can be current while
        Grafana runs an older one."""
        unit = open("deploy/systemd/nmas-telemetry-check.service", encoding="utf-8").read()
        assert ("scripts/nmas-telemetry-rules --check --out "
                "/etc/grafana/provisioning/alerting/nmas-telemetry.yaml") in unit
        assert "OnFailure=nmas-job-finished@%N.service" in unit
        timer = open("deploy/systemd/nmas-telemetry-check.timer", encoding="utf-8").read()
        assert "OnCalendar=hourly" in timer
        from modules import job_health as J
        job = next(j for j in J.JOBS if j["unit"] == "nmas-telemetry-check")
        assert job["max_age_minutes"] == 180 and job["remedy"]["label"].endswith(
            "then the host step that installs the heartbeat rules, which installs these too")

    def test_the_generated_file_is_never_committed(self):
        import subprocess
        r = subprocess.run(["git", "check-ignore", "-q",
                            "deploy/grafana/provisioning/alerting/nmas-telemetry.yaml"])
        assert r.returncode == 0


class TestTheRealDetectionTime:
    """C2323 (blind session 6's R3 and R8, 2026-11-03): r7's streams stayed in Prometheus about
    5 min into each outage, as the host's Telegraf exporter keeps a series for
    `expiration_interval = "300s"`, so the rule saw a stopped stream about 6.5 min after it
    stopped, not 90 s. The rule says so, read from Telegraf's own configuration."""

    def _conf(self, tmp_path, body, name="outputs.conf"):
        d = tmp_path / "telegraf.d"
        d.mkdir(exist_ok=True)
        (d / name).write_text(body)
        return (str(tmp_path / "telegraf.conf"), str(d))

    def test_the_expiration_is_read_from_its_prometheus_client_output(self, tmp_path):
        # The host's drop-in's shape (read by key, 2026-11-03): its listen line and the key.
        paths = self._conf(tmp_path, '[[inputs.cisco_telemetry_mdt]]\n  service_address = ":57000"\n'
                                     '[[outputs.prometheus_client]]\n  listen = ":9273"\n'
                                     '  expiration_interval = "300s"\n')
        assert T.exporter_expiration(paths)[0] == 300

    def test_a_commented_section_is_not_read_and_its_default_is_telegraf_s(self, tmp_path):
        paths = self._conf(tmp_path, '# [[outputs.prometheus_client]]\n#   expiration_interval = "5m"\n')
        assert T.exporter_expiration(paths)[0] is None
        paths = self._conf(tmp_path, '[[outputs.prometheus_client]]\n  listen = ":9273"\n',
                           name="z.conf")
        assert T.exporter_expiration(paths)[0] == T.TELEGRAF_DEFAULT_EXPIRATION
        assert T._seconds("5m") == 300 and T._seconds("1h") == 3600 and T._seconds("x") is None

    def test_the_rule_carries_it_and_says_it(self):
        rule = T.rule_for("r7", "101", "prom-uid", 300)
        assert rule["labels"]["detect_seconds"] == "390"
        assert "a stopped stream is seen about 390 s after it stops" in \
            rule["annotations"]["description"]
        unread = T.rule_for("r7", "101", "prom-uid")
        assert "detect_seconds" not in unread["labels"]
        assert "was not read" in unread["annotations"]["description"]

    def test_the_hand_built_rule_s_reminder_follows_grafana(self):
        """The operator, 2026-11-03: the reminder to delete the hand-built rule printed whether
        or not it existed. The titles and uids below are the host's grafana-alerts store as
        read that day (32 rules, read whole, the hand-built rule absent)."""
        def store(defs, complete=True, state="ok"):
            return {"state": state, "why": "the reader has not run", "doc": {"last_good": {
                "value_at": "2026-11-03T17:04:22Z",
                "value": {"rule_definitions": defs, "rule_definitions_complete": complete,
                          "rule_definitions_why": "" if complete else "a folder unread"}}}}
        ours = {"nmas-tel-r7-101": {"uid": "nmas-tel-r7-101", "folder": "NMAS",
                                    "title": "NMAS telemetry stream lost: r7 subscription 101"},
                "syslog": {"uid": "syslog", "folder": "Lab",
                           "title": "Critical syslog received"}}
        absent = T.hand_built_words(store(ours))
        assert "is not in Grafana" in absent and "nothing to delete" in absent
        assert "Then delete" not in absent
        there = T.hand_built_words(store(dict(ours, hb={
            "uid": "hb-uid", "folder": "Lab", "title": T.HAND_BUILT})))
        assert there.startswith('Then delete the hand-built rule "gRPC telemetry stream lost"')
        assert "uid hb-uid, folder Lab" in there
        partial = T.hand_built_words(store(ours, complete=False))
        assert "partial" in partial and "check Grafana" in partial
        unread = T.hand_built_words({"state": "never", "why": "the reader has not run"})
        assert "not known" in unread and "the reader has not run" in unread

    def test_needs_attention_s_words_say_it(self):
        from modules.readers.grafana_alerts import absence_words
        words = absence_words({"nmas": "telemetry", "subscription": "101",
                               "detect_seconds": "390"}, "r7", 90)
        assert words.startswith("no telemetry sample received on subscription 101 for 90 s "
                                "from r7; a stopped stream is seen about 390 s after it stops")
        assert "seen about" not in absence_words({"nmas": "telemetry"}, "r7", 90)
