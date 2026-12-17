"""Run the device-overview reader once over a test's own world (C3166), as its schedule or a
wake would after the state the test set up: a device's Overview draws what that reader holds
(modules/readers/device_overview.py), never computing its records or Intent row on a load.

A test calls `hold` after it sets up (or changes) the repository and before the page load it
asserts on, exactly as the reader runs after a commit in the product. The caller's module uses
the `reader_stores_in_tmp` fixture, so the held value lands in the test's own folder."""


def hold(monkeypatch, ref, devices):
    """Hold *devices* (the inventory rows the page finds) of *ref*'s network: the network
    registered as every network a page serves is (a test world may build its folder without
    the registry's row), the reader run once, its document returned."""
    from modules import reader_job
    from modules.nsot import listref
    from modules.readers import device_overview as DO
    registry = listref._registry
    if not getattr(registry, "_holds_for_overview", False):
        original = registry

        def registered():
            return {**original(), **{r.name: r.slug for r in held_refs}}
        registered._holds_for_overview = True
        registered.held_refs = held_refs = []
        monkeypatch.setattr(listref, "_registry", registered)
        registry = listref._registry
    if all(r.name != ref.name for r in registry.held_refs):
        registry.held_refs.append(ref)
    rows = list(devices)
    monkeypatch.setattr(DO, "_lists", lambda: [ref.name])
    monkeypatch.setattr(DO, "_devices", lambda r: rows)
    return reader_job.run_once(DO.READER, announce=None)
