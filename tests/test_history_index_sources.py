"""History's held reads over the real sources (C3166, the timeline index,
modules/history_index.py), on tests/test_history_one_timeline.py's planted lab (records of
every kind across three devices): the page drawn from held reads is the page read now, and the
sources the index re-reads when the repository's refs move are exactly those that read git.
The rest of the index (its fake stores, its requests, when it reads) is
tests/test_history_index.py's.
"""

from modules import history_sources as HS
from tests.test_device_v2 import lab  # noqa: F401 (the fixture)
from tests.test_history_index import HI, same_page
from tests.test_history_one_timeline import DEVICES, planted  # noqa: F401 (the fixture)


def test_the_real_sources_draw_the_page_read_now(planted):  # noqa: F811
    held = HS.full_reads(planted, DEVICES)
    assert sum(1 for r in held.values() if r["events"]) >= 8, "the population's floor"
    for kw in ({}, {"kinds": ["golden"]}, {"since_days": "7"}, {"limit": 3}):
        got = HS.timeline(planted, members=DEVICES, held=held, **kw)
        same_page(got, HS.timeline(planted, members=DEVICES, **kw))
        assert got["events"], kw


def test_each_device_s_tab_held_is_the_tab_read_now(planted):  # noqa: F811
    """A device's own view, as its tab reads it (no members): for each planted device."""
    drawn = 0
    for device in DEVICES:
        held = HS.full_reads(planted, None, device=device)
        for kw in ({}, {"kinds": ["golden"]}, {"limit": 3}):
            got = HS.timeline(planted, device=device, held=held, **kw)
            same_page(got, HS.timeline(planted, device=device, **kw))
            drawn += len(got["events"])
    assert drawn >= 3 * len(DEVICES), "the population's floor: rows drawn for every device"


def test_on_refs_is_every_source_that_reads_the_repository_s_commits(planted,
                                                                     monkeypatch):  # noqa: F811
    current, read_git = [""], set()
    real = HS._git

    def git(ctx, *args):
        read_git.add(current[0])
        return real(ctx, *args)
    monkeypatch.setattr(HS, "_git", git)
    for name, source in HS.SOURCES.items():
        current[0] = name
        HS._read(name, source, {"ref": planted, "device": "", "limit": 50, "since": None,
                                "until": None, "members": set(DEVICES), "call": "",
                                "inventory": set(DEVICES), "commit": "", "refs": ""})
    assert read_git == set(HI.ON_REFS), sorted(read_git)
