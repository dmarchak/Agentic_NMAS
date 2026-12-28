"""C2513: the bundled stack's calls home turned off on the NMAS host (docs/GOVERNMENT_PROFILE.md
9.7, Table B) by scripts/host-steps/c2513-phone-homes-off.sh: Grafana's by the drop-in
deploy/grafana/no-phone-home.conf, Loki's by an `analytics` block in its file, Alloy's by
`--disable-reporting`. Held here: the drop-in sets each of Grafana's settings off, each with what
it stops; the step's two renders, run on sample files, change exactly what they say; the step
installs the drop-in by name and checks every check it plans."""
import os
import re
import subprocess

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DROPIN = os.path.join(ROOT, "deploy", "grafana", "no-phone-home.conf")
STEP = os.path.join(ROOT, "scripts", "host-steps", "c2513-phone-homes-off.sh")

#: Grafana's calls home and the value that stops each (Grafana 13's configuration reference).
GRAFANA_OFF = {"GF_ANALYTICS_REPORTING_ENABLED": "false",
               "GF_ANALYTICS_CHECK_FOR_UPDATES": "false",
               "GF_ANALYTICS_CHECK_FOR_PLUGIN_UPDATES": "false",
               "GF_ANALYTICS_FEEDBACK_LINKS_ENABLED": "false",
               "GF_NEWS_NEWS_FEED_ENABLED": "false",
               "GF_SECURITY_DISABLE_GRAVATAR": "true",
               "GF_SNAPSHOTS_EXTERNAL_ENABLED": "false",
               "GF_PLUGINS_PLUGIN_ADMIN_ENABLED": "false"}


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _render(function, env, tmp_path):
    """The step's *function* run on its own, `sudo` passing its command through, with *env*."""
    body = re.search(rf"^{function}\(\) {{\n.*?^}}\n", _read(STEP), re.M | re.S).group(0)
    script = tmp_path / "render.sh"
    script.write_text('sudo() { "$@"; }\n' + body + f"{function}\n", encoding="utf-8")
    got = subprocess.run(["bash", str(script)], capture_output=True, text=True, timeout=20,
                         env=dict(os.environ, **env), check=True)
    return got.stdout


def test_the_drop_in_turns_each_of_grafana_s_calls_home_off_saying_what_it_stops():
    lines = _read(DROPIN).splitlines()
    assert "[Service]" in lines
    found = {}
    for i, line in enumerate(lines):
        m = re.fullmatch(r"Environment=(GF_[A-Z_]+)=(\w+)", line)
        if m:
            found[m.group(1)] = m.group(2)
            assert lines[i - 1].startswith("# ["), f"{m.group(1)} says nothing of what it stops"
    assert found == GRAFANA_OFF


def test_loki_s_render_appends_the_analytics_block_and_moves_nothing_else(tmp_path):
    cfg = tmp_path / "local-config.yaml"
    cfg.write_text("auth_enabled: false\nserver:\n  http_listen_port: 3100\nlimits_config:\n"
                   "  discover_log_levels: false\n  retention_period: 744h\n", encoding="utf-8")
    out = _render("render_loki", {"LOKI_CFG": str(cfg)}, tmp_path)
    before, after = yaml.safe_load(cfg.read_text()), yaml.safe_load(out)
    assert after.pop("analytics") == {"reporting_enabled": False}
    assert after == before
    assert out.startswith(cfg.read_text())


def test_alloy_s_render_sets_disable_reporting_and_only_on_an_empty_custom_args(tmp_path):
    env_file = tmp_path / "alloy"
    env_file.write_text('## Path:\n## Description: Grafana Alloy settings\nCONFIG_FILE="/etc/alloy'
                        '/config.alloy"\nCUSTOM_ARGS=""\nRESTART_ON_UPGRADE=true\n',
                        encoding="utf-8")
    out = _render("render_alloy", {"ALLOY_ENV": str(env_file)}, tmp_path)
    assert out == env_file.read_text().replace('CUSTOM_ARGS=""',
                                               'CUSTOM_ARGS="--disable-reporting"')
    env_file.write_text('CUSTOM_ARGS="--stability.level=public-preview"\n', encoding="utf-8")
    out = _render("render_alloy", {"ALLOY_ENV": str(env_file)}, tmp_path)
    assert out == env_file.read_text(), "a CUSTOM_ARGS someone set was rewritten"


def test_the_step_installs_by_name_and_checks_what_it_plans():
    text = _read(STEP)
    assert 'sudo install -o root -g root -m 0644 "$DROPIN_SRC" "$DROPIN"' in text
    assert "DROPIN=\"$DROPIN_DIR/nmas-no-phone-home.conf\"" in text
    assert "*" not in "".join(re.findall(r"sudo install [^\n']*", text)), "a glob installed"
    planned = re.search(r'^plan ((?:"[^"]*"\s*\\?\s*)+)', text, re.M).group(1)
    planned = re.findall(r'"([^"]*)"', planned)
    checked = re.findall(r'^check "([^"]*)"', text, re.M)
    assert sorted(checked + ["run as the operator's own user, not root"]) == sorted(planned)
