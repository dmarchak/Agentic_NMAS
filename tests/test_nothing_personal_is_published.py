"""Nothing personal or installation-specific is published (2026-09-29).

The repository is public, and the operator decided it stays public with its
history unrewritten, so this check is the only thing between a future commit
and the public record. The population is EVERY tracked text file: the docs,
CLAUDE.md and README, and the program, its scripts, deploy templates, tests
and fixtures (the operator: "so none of these can drift back").

The rules:

- **an email address**, except a documentation domain (`example.com`,
  `.example`, `.invalid`, `.test`);
- **a home directory** (`/home/<name>`, `C:/Users/<name>`), except a service
  account's (`/home/nmas`, the install example);
- **an address in the homelab's /24**;
- **a local denylist**, `data/publication_denylist.txt` (gitignored, so the
  terms are not themselves published): the name, the user name, the domain,
  the config repository's name and the redacted digests. Where the file is
  absent (CI, a fresh clone), that rule SKIPS and says so: an absent list
  checks nothing and must not read as clean.

vrnetlab's internal addresses share the homelab's /24 (the same inside every
container), so captured device output matches the address rule. That, and
every other excused line, is `tests/publication_exemptions.py`: ONE LINE per
entry, keyed on its content hash, with its reason and the rules it is excused
from. The pattern is never narrowed; an edited line is read again; an entry
whose line is gone fails (no ghosts).
"""

import hashlib
import os
import re
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DENYLIST = os.path.join(ROOT, "data", "publication_denylist.txt")
LAB_HOSTS = os.path.join(ROOT, "data", "lab_hosts.json")

EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})\b")
DOC_DOMAINS = re.compile(r"(^|\.)(example\.(com|org|net)|example|invalid|test)$", re.I)
HOME = re.compile(r"/home/(?!<)([A-Za-z_][\w.-]*)|[A-Za-z]:[\\/]+Users[\\/]+([^\\/<\s`'\"]+)")
SERVICE_HOMES = {"nmas"}
LAN = re.compile(r"\b10\.0\.0\.\d{1,3}(?:/\d{1,2})?\b")

#: The rule names an exemption can excuse.
RULES = ("email", "home", "address", "denylist")


def line_key(line: str) -> str:
    return hashlib.sha256(line.strip().encode("utf-8")).hexdigest()[:12]


def load_denylist(path: str = DENYLIST):
    """The terms, or None when the local file is absent."""
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return [t.strip() for t in fh if t.strip() and not t.lstrip().startswith("#")]


def _term_pattern(term: str):
    body = re.escape(term)
    if term[0].isalnum():
        body = r"(?<![A-Za-z0-9])" + body
    if term[-1].isalnum():
        body = body + r"(?![A-Za-z0-9])"
    return re.compile(body, re.I)


def _excused(exempt, path, line, rule):
    entry = exempt.get((path, line_key(line)))
    return entry is not None and rule in entry[1]


_TOKEN = []


def _token_pattern():
    """The stage guard's GITHUB_TOKEN, loaded once from the script itself."""
    if not _TOKEN:
        from importlib.machinery import SourceFileLoader
        guard = SourceFileLoader("stage_guard_for_tokens", os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "scripts", "nmas-stage-guard")).load_module()
        _TOKEN.append(guard.GITHUB_TOKEN)
    return _TOKEN[0]


def scan(path: str, text: str, *, exempt=None, denylist=None):
    """Findings in one file: (path, line number, rule, what). Pure.
    *exempt* maps (path, line hash) -> (reason, rules excused)."""
    exempt = {} if exempt is None else exempt
    terms = [(t, _term_pattern(t)) for t in (denylist or [])]
    found = []
    for n, line in enumerate(text.splitlines(), 1):
        if not _excused(exempt, path, line, "email"):
            for m in EMAIL.finditer(line):
                if not DOC_DOMAINS.search(m.group(1)):
                    found.append((path, n, "email", m.group(0)))
        if not _excused(exempt, path, line, "home"):
            for m in HOME.finditer(line):
                if (m.group(1) or m.group(2)) not in SERVICE_HOMES:
                    found.append((path, n, "home directory", m.group(0)))
        if LAN.search(line) and not _excused(exempt, path, line, "address"):
            found.append((path, n, "homelab address (no exemption for this line: "
                          f"{line_key(line)}; use a documentation address such as "
                          "192.0.2.x, or exempt the line with its reason)",
                          ", ".join(sorted(set(LAN.findall(line))))))
        if not _excused(exempt, path, line, "denylist"):
            for term, rx in terms:
                if rx.search(line):
                    found.append((path, n, "local denylist", term))
        # Never exemptable, and the token is never printed whole: the stage
        # guard's own pattern, one definition (2026-10-01, before the
        # operator's Actions-read token existed).
        for m in _token_pattern().finditer(line):
            found.append((path, n, "GitHub token", m.group(0)[:11] + "…"))
    return found


#: A tree id the publication checks read in place of the working tree (C3444): the pre-gate
#: runs these checks in the checkout, where the local-only denylist and lab hosts file are,
#: and names the staged tree it tests, so they judge that tree's own text.
TREE_ENV = "NMAS_PUBLISHED_TREE"


def tree_files(root: str, tree: str):
    """{path: text} of every blob in *tree* (a tree or commit id of the repository at *root*),
    read from git, never from the working tree; a blob that is not UTF-8 text is left out, as
    `published_files` leaves out a file that is not."""
    names = subprocess.run(["git", "-C", root, "ls-tree", "-r", "-z", "--name-only", tree],
                           capture_output=True, check=True).stdout.split(b"\0")
    names = [n for n in names if n]
    got = subprocess.run(["git", "-C", root, "cat-file", "--batch"],
                         input=b"".join(tree.encode() + b":" + n + b"\n" for n in names),
                         capture_output=True, check=True).stdout
    texts, at = {}, 0
    for n in names:
        end = got.index(b"\n", at)
        head = got[at:end].split()
        if len(head) < 3 or head[-1] == b"missing":
            at = end + 1
            continue
        size = int(head[2])
        body = got[end + 1:end + 1 + size]
        at = end + 1 + size + 1
        if head[1] != b"blob":
            continue
        try:
            texts[n.decode("utf-8")] = body.decode("utf-8")
        except UnicodeDecodeError:
            continue
    return texts


def published_files(root: str = ROOT, tree: str = None):
    """Every file that IS or WILL BE published: tracked, staged, and untracked
    but not ignored. "Tracked" alone stood in for "about to be published", and
    a file created in the commit being tested is exactly where they differ: CI
    run #199 failed on `publication_exemptions.py`, new in cdebad8, which the
    local suite never read because it ran before `git add` (2026-09-29).
    Given a tree (*tree*, or `TREE_ENV` set), that tree's files instead, read from
    git (C3444: the pre-gate's staged tree, judged in the checkout)."""
    tree = tree or os.environ.get(TREE_ENV, "")
    if tree:
        return tree_files(root, tree)
    out = subprocess.run(["git", "-C", root, "ls-files", "--cached", "--others",
                          "--exclude-standard"], capture_output=True, text=True,
                         check=True).stdout.split()
    texts = {}
    for rel in dict.fromkeys(out):
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                texts[rel] = fh.read()
        except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
            continue
    return texts


@pytest.fixture(scope="module")
def files():
    texts = published_files()
    # The floor: every tracked text file, over 700 on 2026-09-29, from every
    # tree the operator named. A scan of a subset passes what it did not read.
    assert len(texts) >= 600
    for must in ("CLAUDE.md", "docs/NSOT_WRITEUP.md", "tests/fixtures/configs/fleet/r1.cfg",
                 "deploy/systemd/nmas-startup-check.service", "scripts/nmas-host", "app.py"):
        assert must in texts, must
    return texts


@pytest.fixture(scope="module")
def exempt():
    from tests.publication_exemptions import EXEMPT, REASONS

    assert all(reason in REASONS and rules and set(rules) <= set(RULES)
               for reason, rules in EXEMPT.values()), "an entry with no reason or no rule"
    return EXEMPT


class TestThePublishedFiles:
    def test_no_email_home_or_homelab_address(self, files, exempt):
        found = [f for p, t in files.items() for f in scan(p, t, exempt=exempt)]
        assert not found, "\n".join(f"{p}:{n}: {rule}: {what}" for p, n, rule, what in found)

    def test_no_term_on_the_local_denylist(self, files, exempt):
        terms = load_denylist()
        if terms is None:
            pytest.skip(f"{DENYLIST} is absent on this machine (it is local by design), "
                        "so the denylist rule checked NOTHING here; the other rules ran")
        assert len(terms) >= 5, "a denylist this short is not the one written 2026-09-29"
        found = [f for p, t in files.items() for f in scan(p, t, exempt=exempt, denylist=terms)
                 if f[2] == "local denylist"]
        assert not found, "\n".join(f"{p}:{n}: denylisted term {w!r}" for p, n, _, w in found)

    def test_every_exemption_names_a_line_that_exists(self, files, exempt):
        present = {(p, line_key(l)) for p, t in files.items() for l in t.splitlines()}
        ghosts = sorted(set(exempt) - present)
        assert not ghosts, f"exemptions whose line is gone or was edited (re-read it): {ghosts}"

    def test_the_local_files_are_not_tracked(self):
        for path in (DENYLIST, LAB_HOSTS, os.path.join(ROOT, ".claude", "settings.local.json")):
            rc = subprocess.run(["git", "-C", ROOT, "check-ignore", "-q", path]).returncode
            assert rc == 0, f"{path} is not gitignored: committing it would publish it"

    def test_no_real_host_address_is_exempted(self, files, exempt):
        """An exemption is for what is NOT the homelab; the hosts' real
        addresses, when the local file names them, are never excused."""
        import json
        if not os.path.exists(LAB_HOSTS):
            pytest.skip(f"{LAB_HOSTS} is absent on this machine; nothing to compare")
        with open(LAB_HOSTS, encoding="utf-8") as fh:
            real = {e["lan"] for k, e in json.load(fh).items() if not k.startswith("_")}
        excused = [(p, n) for p, t in files.items()
                   for n, l in enumerate(t.splitlines(), 1)
                   if (p, line_key(l)) in exempt
                   and any(re.search(rf"\b{re.escape(a)}\b", l) for a in real)]
        assert not excused, excused


class TestThePopulationIsWhatWillBePublished:
    """The control for the population itself, in a repository of its own."""

    def test_an_untracked_file_is_read_and_an_ignored_one_is_not(self, tmp_path):
        repo = str(tmp_path)
        run = lambda *a: subprocess.run(["git", "-C", repo, *a], check=True,  # noqa: E731
                                        capture_output=True)
        run("init", "-q")
        (tmp_path / "clean.md").write_text("nothing personal\n")
        (tmp_path / ".gitignore").write_text("local.txt\n")
        run("add", "clean.md", ".gitignore")
        planted = "Actor: " + "someone.real" + "@mail-provider.net\n"
        (tmp_path / "new_in_this_commit.md").write_text(planted)     # untracked
        (tmp_path / "staged.md").write_text(planted)
        run("add", "staged.md")                                         # staged, uncommitted
        (tmp_path / "local.txt").write_text(planted)                   # ignored: never published
        texts = published_files(repo)
        assert {"clean.md", "new_in_this_commit.md", "staged.md"} <= set(texts)
        assert "local.txt" not in texts
        found = {p for p, t in texts.items() for f in scan(p, t) if f[2] == "email"}
        assert found == {"new_in_this_commit.md", "staged.md"}

    def test_the_tier_records_a_ci_run_writes_beside_the_suite_are_not_published(self,
                                                                                 tmp_path):
        """C777 (CI #775): CI's tests step writes each test's tier into tiers-<shard>/ in the
        checkout while the suite runs, and a test id holding a planted home path failed this
        scan whenever the scan ran after it. The checkout's own .gitignore keeps them out."""
        repo = str(tmp_path)
        run = lambda *a: subprocess.run(["git", "-C", repo, *a], check=True,  # noqa: E731
                                        capture_output=True)
        run("init", "-q")
        with open(os.path.join(ROOT, ".gitignore"), encoding="utf-8") as fh:
            (tmp_path / ".gitignore").write_text(fh.read())
        record = '{"test": "tests/test_x.py::test_y[<home>/x]", "tier": "unit"}\n'
        for folder in ("tiers-a", "tiers"):
            (tmp_path / folder).mkdir()
            (tmp_path / folder / "tiers-gw0-1.jsonl").write_text(record)
        (tmp_path / "control.jsonl").write_text(record)                # the same, not ignored
        texts = published_files(repo)
        assert "control.jsonl" in texts
        assert not [p for p in texts if p.startswith(("tiers-a/", "tiers/"))], sorted(texts)

    @pytest.mark.parametrize("by_env", [False, True], ids=["argument", "environment"])
    def test_c3444_a_named_tree_is_read_from_git_never_the_working_tree(self, tmp_path,
                                                                         monkeypatch, by_env):
        """C3444: given a tree (the pre-gate's staged tree, by `TREE_ENV`), the checks read its
        blobs: a term staged in it is found though the working tree has since dropped it; a
        term only in the working tree, or in an untracked file, is not the tree's."""
        repo = str(tmp_path)
        run = lambda *a: subprocess.run(["git", "-C", repo, *a], check=True,  # noqa: E731
                                        capture_output=True, text=True).stdout.strip()
        run("init", "-q")
        planted = "Actor: " + "someone.real" + "@mail-provider.net\n"
        (tmp_path / "dir").mkdir()
        (tmp_path / "dir" / "staged.md").write_text(planted)
        (tmp_path / "clean.md").write_text("nothing personal\n")
        (tmp_path / "bytes.bin").write_bytes(b"\xff\xfe\x00")
        run("add", "dir/staged.md", "clean.md", "bytes.bin")
        tree = run("write-tree")
        (tmp_path / "dir" / "staged.md").write_text("dropped since\n")   # working tree only
        (tmp_path / "clean.md").write_text(planted)
        (tmp_path / "untracked.md").write_text(planted)
        if by_env:
            monkeypatch.setenv(TREE_ENV, tree)
            texts = published_files(repo)
        else:
            texts = published_files(repo, tree=tree)
        assert texts == {"dir/staged.md": planted, "clean.md": "nothing personal\n"}, texts
        found = {p for p, t in texts.items() for f in scan(p, t) if f[2] == "email"}
        assert found == {"dir/staged.md"}


class TestTheScanCanFail:
    """Controls: each rule is shown finding a planted case, and not finding
    the forms it deliberately allows."""

    PLANTED_EMAIL = "someone.real" + "@mail-provider.net"
    PLANTED_ADDRESS = "10.0.0" + ".15"

    def test_a_planted_github_token_is_found_never_exempted_never_printed(self):
        token = "github" + "_pat_" + "11ABCDEFG0" + "x" * 72
        line = f"GH_TOKEN={token}"
        every_rule = {("docs/x.md", line_key(line)): ("VRNETLAB", RULES)}
        (f,) = scan("docs/x.md", line, exempt=every_rule)
        assert f[2] == "GitHub token" and token not in f[3]
        assert scan("docs/x.md", "tokens start ghp_ or github_pat_") == []

    def test_a_planted_email_is_found(self):
        (f,) = scan("docs/x.md", "Actor: " + self.PLANTED_EMAIL)
        assert f[2] == "email" and f[3] == self.PLANTED_EMAIL

    def test_a_documentation_email_is_not(self):
        assert scan("docs/x.md", "forged@example.com and a@b.invalid") == []

    def test_a_home_directory_is_found_and_a_placeholder_or_service_home_is_not(self):
        who = "ali" + "ce"
        assert [f[3] for f in scan("docs/x.md", f"cd /home/{who}/labs")] == [f"/home/{who}"]
        assert [f[2] for f in scan("docs/x.md", "C:\\Users\\" + who + "\\x")] == ["home directory"]
        assert scan("docs/x.md", "cd <home>/labs; /home/<user>; /home/nmas/app") == []

    def test_a_homelab_address_is_found_unless_its_line_is_exempt(self):
        line = f"ip address {self.PLANTED_ADDRESS} 255.255.255.0"
        assert [f[3] for f in scan("docs/x.md", line)] == [self.PLANTED_ADDRESS]
        ex = {("docs/x.md", line_key(line)): ("VRNETLAB", ("address",))}
        assert scan("docs/x.md", line, exempt=ex) == []

    def test_an_exemption_covers_one_line_in_one_file_only(self):
        line = f"ip address {self.PLANTED_ADDRESS} 255.255.255.0"
        ex = {("docs/x.md", line_key(line)): ("VRNETLAB", ("address",))}
        assert scan("docs/y.md", line, exempt=ex), "another file is not exempt"
        assert scan("docs/x.md", line + " edited", exempt=ex), "an edited line is read again"

    def test_a_new_line_beside_an_exempted_line_is_still_found(self):
        """An exemption pins one line of one file by that line's hash, never a pattern or a
        region (the operator, 2026-11-06): a line written beside an exempted vendor line,
        holding a denylisted term and an address, is found, and the exempted line itself,
        once it holds the term too, is read again."""
        path, term = "tests/fixtures/x.txt", "JaneRoe"
        vendor = "export@" + "cisco.com."
        ex = {(path, line_key(vendor)): ("VENDOR_TEXT", ("email",))}
        assert scan(path, vendor, exempt=ex, denylist=[term]) == [], "the exempted line"
        beside = "\n".join([vendor, f"login by {term} from {self.PLANTED_EMAIL}"])
        hits = scan(path, beside, exempt=ex, denylist=[term])
        assert sorted((n, rule) for _p, n, rule, _w in hits) == [
            (2, "email"), (2, "local denylist")]
        edited = scan(path, f"{vendor} {term}", exempt=ex, denylist=[term])
        assert [rule for _p, _n, rule, _w in edited] == ["email", "local denylist"]
        both = f"{vendor} {term}"  # one pinned line holding both: email excused, the term not
        ex_both = {(path, line_key(both)): ("VENDOR_TEXT", ("email",))}
        assert [rule for _p, _n, rule, _w in scan(path, both, exempt=ex_both, denylist=[term])
                ] == ["local denylist"]

    def test_every_vendor_text_entry_pins_one_line_and_the_email_rule_only(self):
        from tests.publication_exemptions import EXEMPT

        entries = {k: v for k, v in EXEMPT.items() if v[0] == "VENDOR_TEXT"}
        assert len(entries) >= 2, "the population: the Lab 9 captures' vendor lines"
        for (path, key), (_reason, rules) in entries.items():
            assert rules == ("email",), f"{path}: excused from {rules}"
            with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
                pinned = [ln for ln in fh.read().splitlines() if line_key(ln) == key]
            assert len(pinned) == 1, f"{path}: {len(pinned)} lines carry {key}, not one"

    def test_an_exemption_covers_only_the_rules_it_names(self):
        line = f"{self.PLANTED_ADDRESS} seen by {self.PLANTED_EMAIL}"
        ex = {("docs/x.md", line_key(line)): ("VRNETLAB", ("address",))}
        assert [f[2] for f in scan("docs/x.md", line, exempt=ex)] == ["email"]

    def test_a_denylisted_term_is_found_as_a_word(self, tmp_path):
        path = tmp_path / "deny.txt"
        path.write_text("# comment\nJaneRoe\nsecret-host.example\n")
        terms = load_denylist(str(path))
        assert terms == ["JaneRoe", "secret-host.example"]
        hits = scan("docs/x.md", "by janeroe on secret-host.example", denylist=terms)
        assert sorted(f[3] for f in hits) == ["JaneRoe", "secret-host.example"]
        assert scan("docs/x.md", "JaneRoesmith", denylist=terms) == [], "whole words only"

    def test_an_absent_denylist_is_none_never_empty(self, tmp_path):
        assert load_denylist(str(tmp_path / "absent.txt")) is None
