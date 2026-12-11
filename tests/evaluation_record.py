"""The network's record of evaluation runs (modules/sdn/evaluations.py) in a test's own folder.

A case script's recording keeps each missed run there (C2954), so every test that records
through one of the scripts gets its own record: imported by the scripts' test files, the
fixture is autouse in each, and nothing is written to the test store's networks."""
import os

import pytest


@pytest.fixture(autouse=True)
def evaluation_record(monkeypatch, tmp_path):
    """Each network's record of evaluation runs under this test's folder."""
    from modules.sdn import evaluations

    monkeypatch.setattr(evaluations, "_path", lambda network: os.path.join(
        str(tmp_path), "evaluation-records", network, evaluations.FILE))
