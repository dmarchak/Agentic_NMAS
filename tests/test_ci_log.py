"""`scripts/nmas-ci-log` reads CI with the operator's Actions-read token
(2026-10-01) and never lets the token go anywhere but GitHub's API.

No network: every request goes to a recording opener. The token is planted
built by concatenation, so no file here holds one.
"""
import datetime
import io
import os
import urllib.error
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CL = SourceFileLoader("ci_log", str(ROOT / "scripts" / "nmas-ci-log")).load_module()
TOKEN = "github" + "_pat_" + "11AAAAAAA0" + "t" * 72


@pytest.fixture
def token_file(tmp_path, monkeypatch):
    d = tmp_path / "nmas"
    d.mkdir(mode=0o700)
    f = d / "github-actions-read.token"
    f.write_text(TOKEN + "\n")
    f.chmod(0o600)
    monkeypatch.setenv("NMAS_CI_TOKEN_FILE", str(f))
    return f


class TestTheTokenFile:
    def test_owner_only_is_read(self, token_file):
        assert CL.read_token() == TOKEN

    def test_a_file_others_can_read_is_refused(self, token_file):
        token_file.chmod(0o644)
        with pytest.raises(CL.TokenRefused, match="mode 0644"):
            CL.read_token()

    def test_a_directory_others_can_enter_is_refused(self, token_file):
        token_file.parent.chmod(0o755)
        try:
            with pytest.raises(CL.TokenRefused, match="directory is mode 0755"):
                CL.read_token()
        finally:
            token_file.parent.chmod(0o700)

    def test_a_symlink_or_an_absent_file_is_refused(self, token_file, tmp_path, monkeypatch):
        link = token_file.parent / "link.token"
        link.symlink_to(token_file)
        monkeypatch.setenv("NMAS_CI_TOKEN_FILE", str(link))
        with pytest.raises(CL.TokenRefused, match="not a regular file"):
            CL.read_token()
        monkeypatch.setenv("NMAS_CI_TOKEN_FILE", str(tmp_path / "none"))
        with pytest.raises(CL.TokenRefused, match="no token file"):
            CL.read_token()


class _Resp:
    def __init__(self, body=b"{}", headers=None, status=200):
        self.status, self._body, self.headers = status, body, headers or {}

    def read(self):
        return self._body


class _Opener:
    """Records every request; answers from a script of responses."""

    def __init__(self, *answers):
        self.answers, self.seen = list(answers), []

    def open(self, req, timeout=None):
        self.seen.append((req.full_url, dict(req.header_items())))
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a


def _redirect(to):
    return urllib.error.HTTPError("https://api.github.com/x", 302, "Found",
                                  {"Location": to}, io.BytesIO(b""))


class TestTheTokenGoesOnlyToTheApi:
    def test_the_api_request_carries_it_in_the_header(self):
        op = _Opener(_Resp(b'{"workflow_runs": []}'))
        CL.get("/repos/x/actions/runs", TOKEN, opener=op)
        (url, headers), = op.seen
        assert url.startswith("https://api.github.com/")
        assert headers["Authorization"] == f"Bearer {TOKEN}"
        assert TOKEN not in url

    def test_a_redirect_to_the_log_store_is_asked_WITHOUT_it(self):
        """Python's redirect handler forwards Authorization; the script's does not."""
        op = _Opener(_redirect("https://logs.example.invalid/blob?sig=1"), _Resp(b"log text"))
        got = CL.get("/repos/x/actions/jobs/1/logs", TOKEN, opener=op)
        assert got.body == b"log text"
        (_u1, h1), (u2, h2) = op.seen
        assert "Authorization" in h1 and u2.startswith("https://logs.example.invalid/")
        assert "Authorization" not in h2 and TOKEN not in str(h2)

    def test_a_redirect_off_https_is_refused(self):
        op = _Opener(_redirect("http://logs.example.invalid/blob"))
        with pytest.raises(RuntimeError, match="non-https"):
            CL.get("/x", TOKEN, opener=op)
        assert len(op.seen) == 1

    def test_an_error_never_carries_the_token(self):
        err = urllib.error.HTTPError("https://api.github.com/x", 401, "Bad credentials",
                                     {}, io.BytesIO(b""))
        with pytest.raises(RuntimeError) as exc:
            CL.get("/x", TOKEN, opener=_Opener(err))
        assert "401" in str(exc.value) and TOKEN not in str(exc.value)

    def test_the_default_opener_does_not_follow_redirects(self):
        handlers = [type(h).__name__ for h in CL._opener().handlers]
        assert "_NoRedirect" in handlers and "HTTPRedirectHandler" not in handlers


class TestTheExpiryIsSaidBeforeItLapses:
    NOW = datetime.datetime(2026, 10, 1, tzinfo=datetime.timezone.utc)
    H = "github-authentication-token-expiration"

    def test_fewer_than_two_weeks_left_warns(self):
        w = CL.expiry_warning({self.H: "2026-10-10 00:00:00 UTC"}, now=self.NOW)
        assert "expires 2026-10-10 (9 day(s) left)" in w and "new one" in w

    def test_more_left_says_nothing(self):
        assert CL.expiry_warning({self.H: "2026-12-30 00:00:00 UTC"}, now=self.NOW) == ""

    def test_an_unparseable_expiry_is_said(self):
        assert "cannot parse" in CL.expiry_warning({self.H: "soon"}, now=self.NOW)


class TestTheCommandNeverPrintsIt:
    def test_runs_and_a_failure_print_no_token(self, token_file, monkeypatch, capsys):
        body = (b'{"workflow_runs": [{"id": 7, "run_number": 245, "head_sha": "9fd781b0",'
                b' "status": "completed", "conclusion": "failure", "created_at": "t"}]}')
        monkeypatch.setattr(CL, "_opener", lambda: _Opener(_Resp(body, {
            "github-authentication-token-expiration": "2026-10-05 00:00:00 UTC"})))
        assert CL.main(["runs"]) == 0
        out = capsys.readouterr()
        assert "#245 9fd781b" in out.out and "WARNING" in out.err
        assert TOKEN not in out.out + out.err

    def test_a_refused_file_exits_1_naming_why(self, token_file, capsys):
        token_file.chmod(0o640)
        assert CL.main(["runs"]) == CL.EXIT_TOKEN
        err = capsys.readouterr().err
        assert "mode 0640" in err and TOKEN not in err


class TestTimes:
    """`times` (C614, the operator, 2026-10-09): each completed run's job minutes and each job's
    slowest run, a job past TRIGGER_MINUTES said."""

    @staticmethod
    def _job(name, start, end):
        return (f'{{"name": "{name}", "started_at": "2026-10-09T19:{start}Z",'
                f' "completed_at": "2026-10-09T19:{end}Z"}}')

    def test_minutes_are_completed_less_started_and_unknown_is_none(self):
        assert CL.job_minutes({"started_at": "2026-10-09T19:00:00Z",
                               "completed_at": "2026-10-09T19:10:30Z"}) == 10.5
        assert CL.job_minutes({"started_at": "2026-10-09T19:00:00Z",
                               "completed_at": None}) is None

    def test_the_slowest_run_of_each_job_and_the_trigger(self, token_file, monkeypatch, capsys):
        runs = (b'{"workflow_runs": ['
                b'{"id": 2, "run_number": 562, "head_sha": "aaaaaaa1", "status": "completed",'
                b' "created_at": "t2"},'
                b'{"id": 1, "run_number": 561, "head_sha": "bbbbbbb2", "status": "completed",'
                b' "created_at": "t1"},'
                b'{"id": 3, "run_number": 563, "head_sha": "ccccccc3", "status": "in_progress",'
                b' "created_at": "t3"}]}')
        second = ('{"jobs": [' + self._job("tests (browser)", "00:00", "10:30") + ", "
                  + self._job("tests (a)", "00:00", "05:00") + "]}").encode()
        first = ('{"jobs": [' + self._job("tests (browser)", "00:00", "08:00") + ", "
                 + self._job("tests (a)", "00:00", "06:00") + "]}").encode()
        op = _Opener(_Resp(runs), _Resp(second), _Resp(first))
        monkeypatch.setattr(CL, "_opener", lambda: op)
        assert CL.main(["times"]) == 0
        out = capsys.readouterr().out
        assert "#562 aaaaaaa t2: tests (browser) 10.5; tests (a) 5.0" in out
        assert "slowest of 2 completed runs" in out           # the run in progress left out
        assert "  tests (browser): 10.5 in #562  PAST THE TRIGGER" in out
        assert "  tests (a): 6.0 in #561\n" in out
        assert len(op.seen) == 3


class TestAJobThatNeverRan:
    def test_c480_a_job_no_runner_took_is_said_and_a_missing_log_never_crashes(
            self, token_file, monkeypatch, capsys):
        """`failed` on a run whose job GitHub cancelled in its queue (no runner, no steps)
        says it never ran and how long it queued, asking no log; a job whose log answers 404
        at its redirect is said as unreadable, and the command still ends 0."""
        jobs = (b'{"jobs": [{"id": 1, "name": "test (a)", "conclusion": "cancelled",'
                b' "runner_name": "", "steps": [], "created_at": "2026-10-05T10:00:00Z",'
                b' "completed_at": "2026-10-05T10:15:02Z"},'
                b' {"id": 2, "name": "test (b)", "conclusion": "failure",'
                b' "runner_name": "GitHub Actions 3", "steps": [{"name": "t"}]}]}')
        gone = urllib.error.HTTPError("https://blob.example.invalid/l", 404, "Not Found", {},
                                      io.BytesIO(b""))
        op = _Opener(_Resp(b'{"workflow_runs": []}'), _Resp(jobs),
                     _redirect("https://blob.example.invalid/l"), gone)
        monkeypatch.setattr(CL, "_opener", lambda: op)
        assert CL.main(["failed", "453"]) == 0
        out = capsys.readouterr().out
        assert "job 1 test (a): never ran: no runner was assigned (queued 902 s)" in out, out
        assert "job 2 test (b): failure" in out
        assert "its log could not be read: GitHub's redirect for " in out and "404" in out, out
        assert [u for u, _h in op.seen if "/jobs/1/" in u] == [], "no log asked of job 1"


class TestAJobsLog:
    """`run --log` prints one job's log; `--timestamps` keeps GitHub's time on each line (CI
    step 3 part 3, 2026-11-05: what fills a shard before its first test is read from them)."""

    LOG = (b"2026-11-04T23:39:10.1234567Z ##[group]Run scripts/nmas-test\n"
           b"2026-11-04T23:40:12.7654321Z bringing up nodes...\n")

    def _main(self, monkeypatch, *flags):
        run = (b'{"run_number": 1451, "head_sha": "8c059523", "conclusion": "success",'
               b' "html_url": "h"}')
        jobs = (b'{"jobs": [{"id": 9, "name": "test (a)", "conclusion": "success",'
                b' "html_url": "j", "started_at": null, "completed_at": null}]}')
        op = _Opener(_Resp(b'{"workflow_runs": []}'), _Resp(run), _Resp(jobs),
                     _Resp(b'{"artifacts": []}'), _Resp(self.LOG))
        monkeypatch.setattr(CL, "_opener", lambda: op)
        return CL.main(["run", "41935366642", "--log", "test (a)", *flags])

    def test_the_times_are_stripped_by_default(self, token_file, monkeypatch, capsys):
        assert self._main(monkeypatch) == 0
        out = capsys.readouterr().out
        assert "\n##[group]Run scripts/nmas-test\nbringing up nodes...\n" in out
        assert "2026-11-04T23:39" not in out

    def test_timestamps_keeps_them(self, token_file, monkeypatch, capsys):
        assert self._main(monkeypatch, "--timestamps") == 0
        out = capsys.readouterr().out
        assert "2026-11-04T23:39:10.1234567Z ##[group]Run scripts/nmas-test\n" in out
        assert "2026-11-04T23:40:12.7654321Z bringing up nodes...\n" in out

    def test_an_attempt_reads_that_attempt_s_jobs(self, token_file, monkeypatch):
        """C3020: a flake's job passes on its re-run, so its failed log is only in the
        attempt that failed; without --attempt the newest attempt's jobs are read."""
        asked = []
        real = CL.get
        monkeypatch.setattr(CL, "get", lambda path, *a, **k: (asked.append(path),
                                                               real(path, *a, **k))[1])
        assert self._main(monkeypatch, "--attempt", "1") == 0
        assert "/repos/" + CL.REPO + "/actions/runs/41935366642/attempts/1/jobs" in asked, asked
        asked.clear()
        assert self._main(monkeypatch) == 0
        assert "/repos/" + CL.REPO + "/actions/runs/41935366642/jobs" in asked, asked


def test_the_failing_lines_are_what_a_reader_needs():
    log = ("2026-10-01T02:57:39.2Z ............\n"
           "2026-10-01T02:57:39.2Z E       AssertionError: a different status\n"
           "2026-10-01T02:57:39.2Z FAILED tests/test_x.py::T::t - AssertionError\n"
           "2026-10-01T02:57:39.2Z all good here\n")
    got = CL.failing_lines(log)
    assert got == ["E       AssertionError: a different status",
                   "FAILED tests/test_x.py::T::t - AssertionError"]


def _zip(members: dict) -> bytes:
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in members.items():
            z.writestr(name, text)
    return buf.getvalue()


def test_an_artifact_is_unpacked_into_its_folder(tmp_path):
    """The mutation night's report.json, fetched to seed the debt list (2026-10-14)."""
    out = tmp_path / "report"
    names = CL.unzip_into(_zip({"mutation-out/report.json": "{}", "setup.cfg": "[x]"}), str(out))
    assert sorted(names) == ["mutation-out/report.json", "setup.cfg"]
    assert (out / "mutation-out" / "report.json").read_text() == "{}"


@pytest.mark.parametrize("member", ["../outside.txt", "/etc/planted", "a/../../outside.txt"])
def test_an_artifact_naming_a_path_outside_its_folder_is_refused_whole(tmp_path, member):
    out = tmp_path / "report"
    with pytest.raises(RuntimeError, match="outside"):
        CL.unzip_into(_zip({"fine.txt": "x", member: "planted"}), str(out))
    assert not out.exists(), "nothing of the archive is written"
    assert not (tmp_path / "outside.txt").exists()


def _runs(*runs):
    import json as _json
    return _Resp(_json.dumps({"workflow_runs": [
        dict({"run_number": r[0], "head_sha": f"{r[0]:040d}", "html_url": f"https://x/{r[0]}",
              "id": r[0]}, status=r[1], conclusion=r[2],
             head_branch=r[3] if len(r) > 3 else "main") for r in runs]}).encode())


class TestCisVerdictOnMain:
    """C791 (2026-10-15): the gate asks this before a push. CI's newest COMPLETED run on main
    decides; a run still going has no verdict yet, and a cancelled one carries none."""

    def test_it_asks_cis_workflow_on_main_only(self):
        """C1563: GitHub's `?branch=main` listing came back empty while the unfiltered one held
        the completed run, so the workflow's whole listing is read."""
        op = _Opener(_runs((9, "completed", "success")))
        CL.main_verdict(TOKEN, opener=op)
        (url, _h), = op.seen
        assert "/actions/workflows/ci.yml/runs?" in url and "branch=" not in url

    def test_c1563_a_run_is_main_s_by_its_own_head_branch(self):
        """A newer run on a ci/ branch or a pull request is never main's verdict, red or
        green; one naming no branch is not main's either."""
        op = _Opener(_runs((14, "completed", "failure", "ci/try"),
                           (13, "completed", "success", None),
                           (12, "completed", "success", "main")))
        v = CL.main_verdict(TOKEN, opener=op)
        assert v["state"] == "green" and v["run"]["run_number"] == 12
        op = _Opener(_runs((14, "completed", "success", "feature"),
                           (12, "completed", "failure", "main")))
        v = CL.main_verdict(TOKEN, opener=op)
        assert v["state"] == "red" and v["run"]["run_number"] == 12
        op = _Opener(_runs((14, "completed", "success", "ci/try")))
        assert CL.main_verdict(TOKEN, opener=op) == {"state": "none", "run": None}

    def test_the_newest_completed_run_decides(self):
        op = _Opener(_runs((12, "in_progress", None), (11, "completed", "cancelled"),
                           (10, "completed", "failure"), (9, "completed", "success")))
        v = CL.main_verdict(TOKEN, opener=op)
        assert v["state"] == "red" and v["run"]["run_number"] == 10
        assert v["run"]["html_url"] == "https://x/10"
        op = _Opener(_runs((12, "in_progress", None), (11, "completed", "success"),
                           (10, "completed", "failure")))
        assert CL.main_verdict(TOKEN, opener=op)["state"] == "green"

    def test_newest_is_by_run_number_never_the_listing_s_order(self):
        """C2248: GitHub lists by created_at, and #1348 on an older commit came first, red,
        though #1349 on main's head had passed."""
        op = _Opener(_runs((1348, "completed", "failure"), (1349, "completed", "success")))
        v = CL.main_verdict(TOKEN, opener=op)
        assert v["state"] == "green" and v["run"]["run_number"] == 1349
        op = _Opener(_runs((1348, "completed", "success"), (1349, "completed", "failure")))
        assert CL.main_verdict(TOKEN, opener=op)["run"]["run_number"] == 1349

    def test_no_completed_run_is_none_never_green(self):
        op = _Opener(_runs((3, "queued", None)))
        assert CL.main_verdict(TOKEN, opener=op) == {"state": "none", "run": None}
