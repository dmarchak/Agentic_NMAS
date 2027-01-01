"""`scripts/nmas-host`: the ONE choice between a host's LAN address and its
Cloudflare tunnel hostname (the operator, 2026-09-29).

The LAN check is a real TCP connect, driven against a loopback listener and a
closed loopback port. ssh itself is never run (the network guard refuses it):
a recording runner stands in, so what would be sent is asserted instead.
"""

import json
import os
import socket
import subprocess
from importlib.machinery import SourceFileLoader

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = SourceFileLoader("nmas_host", os.path.join(ROOT, "scripts", "nmas-host")).load_module()

# The real hosts are in a local, gitignored file; the tests use documentation
# addresses (RFC 5737) and example names in a file of their own.
FAKE_HOSTS = {"nmas": {"user": "op", "lan": "192.0.2.11", "tunnel": "ssh-nmas.example.net"},
              "clab": {"user": "op", "lan": "192.0.2.10", "tunnel": "ssh-clab.example.net"},
              "pve": {"user": "root", "lan": "192.0.2.80", "tunnel": "ssh-pve.example.net"}}


@pytest.fixture(autouse=True)
def _hosts_file(tmp_path, monkeypatch):
    path = tmp_path / "lab_hosts.json"
    path.write_text(json.dumps(FAKE_HOSTS))
    monkeypatch.setenv(H.HOSTS_FILE_ENV, str(path))
    return path


# The tunnel's own words when the Access token has expired (the operator's report).
EXPIRED = ("websocket: bad handshake\n"
           "Connection closed by UNKNOWN port 65535\n")


#: Sockets holding a port nothing listens on, kept for the process's life (C4728).
_HELD: list = []


def _free_port():
    """A port nothing listens on: bound and never listening, held for the process's life, so
    a connect is refused and no other worker's server can take it (C4728)."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    _HELD.append(s)
    return s.getsockname()[1]


class Runner:
    def __init__(self, rc=0, err=""):
        self.rc, self.err, self.calls = rc, err, []

    def __call__(self, argv):
        self.calls.append(argv)
        return self.rc, self.err


class TestTheLanCheckIsARealConnect:
    def test_a_listener_answers(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        try:
            assert H.lan_answers("127.0.0.1", srv.getsockname()[1], timeout=1)
        finally:
            srv.close()

    def test_a_closed_port_does_not(self):
        assert not H.lan_answers("127.0.0.1", _free_port(), timeout=1)

    def test_the_bound_is_the_operators_three_seconds(self):
        assert H.LAN_TIMEOUT_S == 3.0 and H.SSH_PORT == 22


class TestTheOneChoice:
    @pytest.mark.parametrize("name,lan,tunnel,user", [
        ("nmas", "192.0.2.11", "ssh-nmas.example.net", "op"),
        ("clab", "192.0.2.10", "ssh-clab.example.net", "op"),
        ("pve", "192.0.2.80", "ssh-pve.example.net", "root")])
    def test_lan_when_it_answers_and_the_tunnel_when_it_does_not(self, name, lan, tunnel, user):
        seen = []
        up = H.choose(name, probe=lambda a: seen.append(a) or True)
        down = H.choose(name, probe=lambda a: False)
        assert seen == [lan], "the probe asks the LAN address, never the tunnel"
        assert (up["path"], up["target"]) == ("LAN", f"{user}@{lan}")
        assert (down["path"], down["target"]) == ("tunnel", f"{user}@{tunnel}")

    def test_the_path_is_said_before_anything_runs(self, capsys):
        runner = Runner()
        assert H.main(["nmas", "--", "uptime"], probe=lambda a: False, runner=runner) == 0
        err = capsys.readouterr().err
        assert err.index("nmas: via tunnel") < err.index("nmas: running: uptime")

    def test_target_prints_the_chosen_address_for_scp(self, capsys):
        assert H.main(["pve", "--target"], probe=lambda a: True, runner=Runner()) == 0
        out = capsys.readouterr()
        assert out.out.strip() == "root@192.0.2.80" and "pve: via LAN" in out.err


class TestHostsOnlyNeverDevices:
    def test_every_session_clears_forwardings(self):
        runner = Runner()
        H.main(["clab", "--", "docker", "ps"], probe=lambda a: True, runner=runner)
        (argv,) = runner.calls
        assert "ClearAllForwardings=yes" in argv and "ForwardAgent=no" in argv
        assert not {"-L", "-R", "-D", "-J", "-W"} & set(argv)
        assert argv[-1] == "docker ps" and argv[-2] == "--"

    @pytest.mark.parametrize("argv", [["nmas", "-L", "1:192.0.2.1:22", "--", "true"],
                                      ["nmas", "-J", "x", "--", "true"],
                                      ["r1", "--", "show", "version"],
                                      ["nmas"],
                                      ["nmas", "--target", "--", "true"]])
    def test_anything_else_is_refused_before_a_connection(self, argv):
        runner, asked = Runner(), []
        with pytest.raises(SystemExit) as exc:
            H.main(argv, probe=lambda a: asked.append(a) or True, runner=runner)
        assert exc.value.code == 2 and runner.calls == [] and asked == []

    def test_a_flag_after_the_separator_is_the_remote_commands_own(self):
        runner = Runner()
        H.main(["nmas", "--", "ls", "-l", "--", "x"], probe=lambda a: True, runner=runner)
        assert runner.calls[0][-1] == "ls -l -- x"


class TestAUrlsUserinfoIsMasked:
    """C788 (2026-10-14): a survey read Loki's configuration through this helper with a keyword
    filter, and MinIO's `loki-writer` key, inline in the storage URL, went through. Every line
    relayed now has a URL's userinfo masked: `scheme://user:secret@` -> `scheme://***@`."""

    def test_the_exact_shape(self):
        line = b"  s3: s3://loki-writer:PLANTEDsecret9q@127.0.0.1:9000/loki\n"
        assert H.mask_userinfo(line) == b"  s3: s3://***@127.0.0.1:9000/loki\n"

    def test_a_token_alone_and_every_url_on_a_line(self):
        line = b"a https://PLANTEDtoken@x.example b http://u:p@y.example/z"
        assert H.mask_userinfo(line) == b"a https://***@x.example b http://***@y.example/z"

    def test_a_url_without_userinfo_and_an_address_are_untouched(self):
        for line in (b"http://127.0.0.1:3100/ready", b"user@host.example", b"no url here"):
            assert H.mask_userinfo(line) == line

    def test_a_real_child_is_relayed_masked_on_both_streams(self, capfd):
        import sys
        child = ("import sys; print('url: s3://k:PLANTEDsecret9q@h:9000/b'); "
                 "print('err: https://u:PLANTEDsecret9q@h', file=sys.stderr)")
        rc, err = H.run_ssh([sys.executable, "-c", child])
        out = capfd.readouterr()
        assert rc == 0
        assert "url: s3://***@h:9000/b" in out.out and "PLANTED" not in out.out
        assert "err: https://***@h" in out.err and "PLANTED" not in out.err + err


class TestTheExpiredTokenStops:
    def test_it_is_recognised_names_the_host_and_is_not_retried(self, capsys):
        runner = Runner(rc=255, err=EXPIRED)
        rc = H.main(["pve", "--", "pvesh", "get", "/version"], probe=lambda a: False,
                    runner=runner)
        assert rc == H.EXIT_TOKEN_EXPIRED == 75
        assert len(runner.calls) == 1, "one attempt, never a loop"
        err = capsys.readouterr().err
        assert "STOP" in err and "cloudflared access login https://ssh-pve.example.net" in err

    def test_another_ssh_failure_is_not_called_an_expired_token(self, capsys):
        runner = Runner(rc=255, err="ssh: connect to host x port 22: Connection refused\n")
        assert H.main(["nmas", "--", "true"], probe=lambda a: False, runner=runner) == 255
        assert "STOP" not in capsys.readouterr().err

    def test_the_lan_path_never_reads_as_a_token_failure(self):
        runner = Runner(rc=255, err=EXPIRED)
        assert H.main(["nmas", "--", "true"], probe=lambda a: True, runner=runner) == 255

    def test_the_marks_are_the_tunnels_own_words(self):
        assert H.token_expired(EXPIRED) and not H.token_expired("Permission denied (publickey).")


class TestTheHostsAreNotPublished:
    def test_the_script_carries_no_address_user_or_hostname(self):
        src = open(os.path.join(ROOT, "scripts", "nmas-host"), encoding="utf-8").read()
        import re
        assert not re.search(r"\b10\.0\.0\.\d+", src)
        assert "HOSTS = {" not in src, "the hosts come from the local file, never a literal"

    def test_a_missing_file_refuses_naming_it_and_runs_nothing(self, tmp_path, monkeypatch, capsys):
        missing = tmp_path / "absent.json"
        monkeypatch.setenv(H.HOSTS_FILE_ENV, str(missing))
        runner, asked = Runner(), []
        rc = H.main(["nmas", "--", "true"], probe=lambda a: asked.append(a) or True, runner=runner)
        assert rc == H.EXIT_NO_HOSTS == 78 and runner.calls == [] and asked == []
        err = capsys.readouterr().err
        assert str(missing) in err and "Nothing was run" in err

    def test_an_unreadable_file_refuses_too(self, tmp_path, monkeypatch):
        bad = tmp_path / "bad.json"
        bad.write_text("{not json")
        monkeypatch.setenv(H.HOSTS_FILE_ENV, str(bad))
        assert H.main(["nmas", "--", "true"], probe=lambda a: True, runner=Runner()) == 78

    def test_the_default_file_is_under_the_gitignored_data_directory(self):
        assert H.HOSTS_FILE == os.path.join(ROOT, "data", "lab_hosts.json")

    def test_a_field_is_read_without_asking_the_network(self, capsys):
        asked = []
        assert H.main(["clab", "--field", "lan"], probe=lambda a: asked.append(a) or True,
                      runner=Runner()) == 0
        assert capsys.readouterr().out.strip() == "192.0.2.10" and asked == []
        H.main(["clab", "--field", "user"], probe=lambda a: True, runner=Runner())
        assert capsys.readouterr().out.strip() == "op"

    def test_a_field_with_a_command_is_refused(self):
        with pytest.raises(SystemExit) as exc:
            H.main(["clab", "--field", "lan", "--", "true"], probe=lambda a: True,
                   runner=Runner())
        assert exc.value.code == 2


class TestTheUnitTemplates:
    """deploy/systemd holds TEMPLATES since 2026-09-29 (the repository is
    public); scripts/nmas-render-units fills them from the hosts file."""

    R = SourceFileLoader("render_units", os.path.join(ROOT, "scripts", "nmas-render-units")).load_module()
    UNITS = sorted(os.path.join(ROOT, "deploy", "systemd", f)
                   for f in os.listdir(os.path.join(ROOT, "deploy", "systemd")))

    def _hosts(self, tmp_path, monkeypatch, **nmas):
        doc = dict(FAKE_HOSTS)
        doc["nmas"] = {**FAKE_HOSTS["nmas"], **nmas}
        path = tmp_path / "hosts.json"
        path.write_text(json.dumps(doc))
        monkeypatch.setenv(H.HOSTS_FILE_ENV, str(path))

    def test_every_template_renders_with_nothing_left(self, tmp_path, monkeypatch):
        self._hosts(tmp_path, monkeypatch, home="/srv/op", checkout="/srv/op/nmas")
        out = tmp_path / "units"
        assert self.R.main(["--out", str(out), *self.UNITS]) == 0
        assert len(os.listdir(out)) == len(self.UNITS) >= 10
        text = (out / "nmas-ztp-responder.service").read_text()
        assert "User=op" in text and "ExecStart=/srv/op/nmas/scripts/nmas-ztp-responder" in text
        assert "nmas-backup@192.0.2.80" in (out / "netbox-backup.env.example").read_text()
        for f in out.iterdir():
            assert not self.R.PLACEHOLDER.search(f.read_text()), f.name

    def test_the_templates_carry_placeholders_not_a_host(self):
        joined = "".join(open(u, encoding="utf-8").read() for u in self.UNITS)
        assert "@NMAS_USER@" in joined and "@NMAS_CHECKOUT@" in joined

    def test_a_missing_hosts_file_refuses_and_writes_nothing(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setenv(H.HOSTS_FILE_ENV, str(tmp_path / "absent.json"))
        out = tmp_path / "units"
        with pytest.raises(SystemExit) as exc:
            self.R.main(["--out", str(out), *self.UNITS])
        assert exc.value.code == 78 and not out.exists()
        assert "absent.json does not exist" in capsys.readouterr().err

    def test_a_folder_that_already_holds_a_file_is_refused_and_untouched(self, tmp_path,
                                                                        monkeypatch, capsys):
        """The operator, 2026-10-01: the shared /tmp/nmas-units still held units
        rendered for the updater's install, and a glob over it would have
        reinstalled them. Only a fresh folder is rendered into."""
        self._hosts(tmp_path, monkeypatch, home="/srv/op", checkout="/srv/op/nmas")
        out = tmp_path / "units"
        out.mkdir()
        (out / "nmas-update.service").write_text("left from an earlier render\n")
        rc = self.R.main(["--out", str(out), *self.UNITS])
        assert rc == 78 and sorted(os.listdir(out)) == ["nmas-update.service"]
        assert (out / "nmas-update.service").read_text() == "left from an earlier render\n"
        err = capsys.readouterr().err
        assert "already holds 1 file(s) (nmas-update.service)" in err and "mktemp -d" in err
        assert "lab_hosts.json" not in err                 # not a hosts-file refusal
        rc = self.R.main(["--out", "", *self.UNITS])
        assert rc == 78 and "--out is empty" in capsys.readouterr().err
        fresh = tmp_path / "fresh"
        fresh.mkdir()                                      # mktemp -d's empty folder
        assert self.R.main(["--out", str(fresh), *self.UNITS]) == 0

    def test_a_value_it_cannot_establish_refuses_naming_the_placeholder(self, tmp_path, monkeypatch,
                                                                        capsys):
        self._hosts(tmp_path, monkeypatch, user="no-such-user-here")   # no home to find
        out = tmp_path / "units"
        rc = self.R.main(["--out", str(out), *self.UNITS])
        assert rc == 78 and not out.exists()
        assert "@NMAS_HOME@" in capsys.readouterr().err


class TestTheSanitiserReadsTheHostsFile:
    """The lab sync's host defaults, EXECUTED under bash: an unset CLAB is read through
    nmas-host, and a missing file refuses (exit 2, the script's could-not-run code) naming it.
    (It read NMAS_URL the same way until C663: the sync no longer tells the app anything.)"""

    def _block(self):
        src = open(os.path.join(ROOT, "lab", "clab-sync", "clab-startup-sync.sh"),
                   encoding="utf-8").read()
        start = src.index("lab_value() {")
        end = src.index('  LAB_VALUE="$out"\n}\n') + len('  LAB_VALUE="$out"\n}\n')
        return src[start:end]

    def _run(self, env):
        script = (f'SCRIPTS={os.path.join(ROOT, "scripts")!r}\nCLAB="${{CLAB:-}}"\n'
                  + self._block()
                  + 'if [ -z "$CLAB" ]; then\n'
                    '  lab_value clab user CLAB; u="$LAB_VALUE"\n'
                    '  lab_value clab lan CLAB; CLAB="$u@$LAB_VALUE"\nfi\n'
                    'echo "CLAB=$CLAB"\n')
        return subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                              env={**os.environ, **env}, timeout=30)

    def test_the_script_reads_the_lab_host_the_way_this_test_does(self):
        src = open(os.path.join(ROOT, "lab", "clab-sync", "clab-startup-sync.sh"),
                   encoding="utf-8").read()
        assert ('  lab_value clab user CLAB; clab_user="$LAB_VALUE"\n'
                '  lab_value clab lan CLAB; CLAB="$clab_user@$LAB_VALUE"\n') in src

    def test_an_unset_host_is_read_from_the_file(self, _hosts_file):
        out = self._run({H.HOSTS_FILE_ENV: str(_hosts_file)})
        assert out.returncode == 0 and "CLAB=op@192.0.2.10" in out.stdout, out

    def test_a_missing_file_refuses_naming_it(self, tmp_path):
        out = self._run({H.HOSTS_FILE_ENV: str(tmp_path / "absent.json")})
        assert out.returncode == 2 and "REFUSED - CLAB is not set" in out.stdout
        assert "absent.json does not exist" in out.stdout
        # Anchored: the refusal itself says "set CLAB=", so a bare search matches it.
        assert not [l for l in out.stdout.splitlines() if l.startswith("CLAB=")]

    def test_an_explicit_host_wins_and_reads_nothing(self, tmp_path):
        out = self._run({H.HOSTS_FILE_ENV: str(tmp_path / "absent.json"),
                         "CLAB": "op@192.0.2.99"})
        assert out.returncode == 0 and "CLAB=op@192.0.2.99" in out.stdout


class TestItReadsTheSuitesStoreNotTheCheckouts:
    def test_the_data_directory_follows_nmas_data_dir(self, tmp_path, monkeypatch):
        monkeypatch.delenv(H.HOSTS_FILE_ENV, raising=False)
        monkeypatch.setenv("NMAS_DATA_DIR", str(tmp_path))
        assert H.hosts_path() == str(tmp_path / "lab_hosts.json")

    def test_without_either_it_is_the_checkouts_data_directory(self, monkeypatch):
        monkeypatch.delenv(H.HOSTS_FILE_ENV, raising=False)
        monkeypatch.delenv("NMAS_DATA_DIR", raising=False)
        assert H.hosts_path() == H.HOSTS_FILE

    def test_the_agents_scratch_store_reads_the_checkouts_hosts(self, tmp_path, monkeypatch):
        """C2612: the agent's processes run on a scratch store (`.claude/settings.json`),
        named in NMAS_AGENT_STORE too; it holds no hosts file, so the checkout's is read."""
        monkeypatch.delenv(H.HOSTS_FILE_ENV, raising=False)
        monkeypatch.setenv("NMAS_DATA_DIR", str(tmp_path))
        monkeypatch.setenv("NMAS_AGENT_STORE", str(tmp_path))
        assert H.hosts_path() == H.HOSTS_FILE

    def test_a_suites_store_beside_the_agents_is_still_the_suites(self, tmp_path, monkeypatch):
        monkeypatch.delenv(H.HOSTS_FILE_ENV, raising=False)
        monkeypatch.setenv("NMAS_DATA_DIR", str(tmp_path / "suite"))
        monkeypatch.setenv("NMAS_AGENT_STORE", str(tmp_path / "agent"))
        assert H.hosts_path() == str(tmp_path / "suite" / "lab_hosts.json")
