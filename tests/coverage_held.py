"""Monitoring › Coverage draws the coverage-fleet reader's held grid, never one computed in its
request (C3166), and no reader is woken in a test. So a test asserting what the grid holds runs
the REAL reader once with `read(monkeypatch, "Lab")`, after it has set up the state the grid
reads and before it draws the page, as the reader's schedule and its after-commit wake would.

The test's module uses `reader_stores_in_tmp` (its `pytestmark`), so the read lands in the
test's own store; the session's store guard fails a test that leaves one behind (C1522)."""


def registered(monkeypatch, *names):
    """Each of *names* keyed as an installation's network is: the reader reads each network
    `listref.exists` answers to, and keys what it holds by `listref.network_id`, which raises
    for a name no network answers to (C1903). A test lab's network is only derived (its folder
    outside the lists folder, nothing registered), so its id is answered for here, its slug,
    as `network_id` answers a registered one. `exists` is left alone on the page's path:
    answering it there draws `?list=` on every link the page has, which the page's other tests
    assert without. Returns the derived names, for `read` to let the reader read them."""
    from modules.config import list_slug
    from modules.nsot import listref

    missing = {n for n in names if not listref.exists(n)}
    if missing:
        real = listref.network_id
        monkeypatch.setattr(listref, "network_id", lambda name: (
            list_slug(name) if isinstance(name, str) and name in missing else real(name)))
    return missing


def read(monkeypatch, *names):
    """Run the coverage-fleet reader once over the named networks (every network the reader
    finds when none is named) and return its stored document; a failed read fails the test."""
    from modules import reader_job
    from modules.readers import coverage_fleet as CF

    from modules.nsot import listref

    derived = registered(monkeypatch, *names)
    if names:
        monkeypatch.setattr(CF, "_lists", lambda: list(names))
    with monkeypatch.context() as m:
        real = listref.exists
        m.setattr(listref, "exists", lambda name: name in derived or real(name))
        doc = reader_job.run_once(CF.READER, announce=None)
    assert doc["last_attempt"]["ok"], doc["last_attempt"]
    return doc
