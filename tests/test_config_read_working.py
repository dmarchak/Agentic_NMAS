"""C4739 (2027-01-01): `nmas-config-read --working` says which of a repository's working files
are not as committed, by git's status code and path alone, and with paths, each one's
difference from the revision as a unified diff of both sides' MASKED lines; it writes nothing.

Found staging the operator's confirms: the host's working intent files for two devices differed
from their commits, and nothing could say how, since the config-read hook refuses a raw `git
status` in the config store and the reader read only commits.
"""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
READER = os.path.join(ROOT, "scripts", "nmas-config-read")

#: A secret line, committed with one value and changed on disk to another: neither value may
#: ever be printed.
SECRET_BEFORE = "snmp-server community Commntp9x RO"
SECRET_AFTER = "snmp-server community Zq7vWorking RO"


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                   text=True, env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                                       GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t"))


@pytest.fixture
def repo(tmp_path):
    from cryptography.fernet import Fernet
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "key.key").write_bytes(Fernet.generate_key())
    r = tmp_path / "config_repo"
    (r / "golden").mkdir(parents=True)
    (r / "host_vars").mkdir()
    (r / "golden" / "s1.cfg").write_text(f"hostname s1\n{SECRET_BEFORE}\nntp server 192.0.2.1\n",
                                         "utf-8")
    (r / "host_vars" / "s1.yml").write_text("hostname: s1\nvrfs: []\n", "utf-8")
    _git(r, "init", "-q")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "seed")
    return tmp_path


def _read(root, *args):
    with open(READER, encoding="utf-8") as fh:
        return subprocess.run([sys.executable, "-", "--checkout", ROOT, "--repo",
                               str(root / "config_repo"), "--working", *args], stdin=fh,
                              capture_output=True, text=True,
                              env=dict(os.environ, NMAS_DATA_DIR=str(root / "data")))


def _snapshot(root):
    return sorted((str(p), p.stat().st_mtime_ns) for p in (root / "config_repo").rglob("*")
                  if ".git" not in p.parts)


def test_a_clean_repository_names_no_file(repo):
    r = _read(repo)
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines() == ["working: 0 file(s) not as committed (git's status "
                                     "against HEAD)"], r.stdout


def test_each_differing_file_is_named_by_its_status_and_path_never_a_line(repo):
    cr = repo / "config_repo"
    (cr / "host_vars" / "s1.yml").write_text("hostname: s1\nvrfs: [clab-mgmt]\n", "utf-8")
    (cr / "golden" / "s1.cfg").write_text(f"hostname s1\n{SECRET_AFTER}\nntp server 192.0.2.1\n",
                                          "utf-8")
    (cr / "notes.txt").write_text("x\n", "utf-8")
    before = _snapshot(repo)
    r = _read(repo)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert lines == ["working:  M golden/s1.cfg", "working:  M host_vars/s1.yml",
                     "working: ?? notes.txt",
                     "working: 3 file(s) not as committed (git's status against HEAD)"], lines
    assert "Commntp9x" not in r.stdout and "Zq7vWorking" not in r.stdout
    assert _snapshot(repo) == before, "the read changed a file"


def test_a_path_prints_its_masked_difference_and_no_secret_either_side(repo):
    cr = repo / "config_repo"
    (cr / "golden" / "s1.cfg").write_text(
        f"hostname s1\n{SECRET_AFTER}\nntp server 192.0.2.1\nntp server 192.0.2.2\n", "utf-8")
    (cr / "host_vars" / "s1.yml").write_text("hostname: s1\nvrfs: [clab-mgmt]\n", "utf-8")
    r = _read(repo, "golden/s1.cfg", "host_vars/s1.yml")
    assert r.returncode == 0, r.stderr
    out = r.stdout
    assert "Commntp9x" not in out and "Zq7vWorking" not in out, out
    assert "golden/s1.cfg: +ntp server 192.0.2.2" in out, out
    # The community changed value on disk, and both sides mask to the same line, so the
    # diff carries no line for it: a changed secret is never shown as either value.
    assert not any("snmp-server community" in line and line.split(": ", 1)[1][:1] in "+-"
                   for line in out.splitlines() if line.startswith("golden/s1.cfg: ")), out
    assert "host_vars/s1.yml: -vrfs: []" in out and "host_vars/s1.yml: +vrfs: [clab-mgmt]" in out


def test_a_path_in_neither_side_is_named_and_exits_one(repo):
    r = _read(repo, "golden/none.cfg")
    assert r.returncode == 1
    assert "golden/none.cfg is in neither HEAD nor the working tree" in r.stderr
