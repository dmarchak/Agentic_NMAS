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


NETBOX_STEP = os.path.join(ROOT, "scripts", "host-steps", "c2513-netbox-phone-homes-off.sh")

#: NetBox's calls home and the value that stops each (NetBox's configuration reference: the
#: census, and ISOLATED_DEPLOYMENT, which also stops the plugin catalogue's fetch).
NETBOX_OFF = {"CENSUS_REPORTING_ENABLED": "false", "ISOLATED_DEPLOYMENT": "true"}


def test_c2513_netbox_s_lines_are_the_two_off_and_the_laptop_kit_sets_the_same(tmp_path):
    """The NetBox step appends exactly the two settings that stop its calls home, the same
    two the laptop kit's compose sets; its diff check expects those lines and nothing else."""
    lines = _render_from(NETBOX_STEP, "added", {}, tmp_path).splitlines()
    assert dict(line.split("=", 1) for line in lines) == NETBOX_OFF
    kit = yaml.safe_load(_read(os.path.join(ROOT, "lab", "sdn-laptop", "compose.yml")))
    envs = [s.get("environment") or {} for s in kit["services"].values()]
    netbox = next(e for e in envs if "CENSUS_REPORTING_ENABLED" in e)
    assert {k: str(netbox[k]) for k in NETBOX_OFF} == NETBOX_OFF
    text = _read(NETBOX_STEP)
    assert " | ".join(f"> {line}" for line in lines) in text, "the diff check expects them"


def test_c2513_netbox_s_folder_is_read_from_its_container_never_written_in_the_step():
    """The step finds netbox-docker's folder from the running container's compose label and
    names no home or host path; it prints the env file's added lines only, never the file."""
    text = _read(NETBOX_STEP)
    assert "com.docker.compose.project.working_dir" in text
    assert not re.search(r"/home/|~/", text)
    assert not re.search(r'\bcat "\$ENVF"|less "\$ENVF"|head "\$ENVF"', text)


def _render_from(step, function, env, tmp_path):
    """*function* of *step* run on its own (`_render`'s, for another step)."""
    body = re.search(rf"^{function}\(\) {{\n.*?^}}\n", _read(step), re.M | re.S).group(0)
    script = tmp_path / "render.sh"
    script.write_text(body + f"{function}\n", encoding="utf-8")
    return subprocess.run(["bash", str(script)], capture_output=True, text=True, timeout=20,
                          env=dict(os.environ, **env), check=True).stdout
