"""C495 (the operator, 2026-10-05, blocking the throwaway session): editing tw-ztp-a's intent
on v2 (`?list=throwaway`) was refused "the tool does not know its platform … Its inventory
row says no platform and no device_type", while its row in throwaway holds `cisco_iosxe` and
`cisco_xe` (measured on the host). The editor's preview took the platform from
`modules.nsot.template_inputs._platform_for`, whose `_row_for` read the ACTIVE list (Default, no
tw-ztp-a), and the refusal described a row that was never found. Bulk intent's render did the
same.

On test_device_page_network's two real networks (Default active and empty; Twin holds tw-a):

- the platform is read from the list given, and the active list's absence of the device
  changes nothing;
- a list without the row is said as such, naming the list, never as a row that names no
  platform;
- the editor's preview and bulk intent's render pass their list (one call each, by AST).
"""

from tests.test_device_page_network import twin  # noqa: F401 (the fixture)


def test_the_platform_is_read_from_the_list_given(twin):  # noqa: F811
    import pytest

    from modules.nsot.template_inputs import _platform_for
    assert _platform_for("tw-a", "Twin") == "cisco_iosxe"
    # C1140: no network named is refused, naming it, never read from the active list (Default,
    # which holds no tw-a: it answered "" for a device that is in another network).
    for none in ("", "  "):
        with pytest.raises(ValueError, match="no network was named"):
            _platform_for("tw-a", none)


def test_a_list_without_the_row_says_so_naming_it(twin):  # noqa: F811
    from modules.nsot.template_inputs import unknown_platform_words
    words = unknown_platform_words("tw-a", "Default")
    assert "no row in Default's inventory" in words
    assert "says no platform" not in words


def test_a_row_that_names_no_platform_is_still_said_as_such(twin, monkeypatch):  # noqa: F811
    from modules.nsot import template_inputs as templates
    monkeypatch.setattr(templates, "_row_for", lambda h, l="": {"hostname": h})
    assert "says no platform and no device_type" in templates.unknown_platform_words("tw-a",
                                                                                     "Twin")


def test_the_editor_and_bulk_intent_pass_their_list():
    import ast
    import inspect
    import textwrap

    from modules.nsot import intent_edit
    from routes import templatize

    def platform_calls(fn):
        tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
        return [c for c in ast.walk(tree) if isinstance(c, ast.Call)
                and getattr(c.func, "id", "") == "_platform_of_host"]

    # The editor reads its platform in `render_context` (C1693: shared by the preview and
    # Normalise's proof), with the list it was given.
    for fn in (intent_edit.render_context, templatize._bulk_render_and_eligible):
        calls = platform_calls(fn)
        assert calls, fn.__name__
        assert all(len(c.args) == 2 and getattr(c.args[1], "id", "") == "list_name"
                   for c in calls), fn.__name__


def test_c1144_the_helpers_live_in_the_nsot_core_and_name_their_network():
    """C1144: the render's inputs lived in `routes/templates.py`, a route file with no blueprint
    that product modules imported; they are `modules/nsot/template_inputs.py` now and the route
    file is gone. C1140: none of its reads falls back to the active network: each refuses an
    empty name, naming what was missing, before it reads anything."""
    import importlib
    import importlib.util

    import pytest

    assert importlib.util.find_spec("routes.templates") is None
    T = importlib.import_module("modules.nsot.template_inputs")
    assert not any(type(v).__name__ == "Blueprint" for v in vars(T).values())
    for read in (lambda: T._captured_golden("tw-a", ""), lambda: T._row_for("tw-a", ""),
                 lambda: T.unknown_platform_words("tw-a", " "), lambda: T._repo_for("")):
        with pytest.raises(ValueError, match="no network was named"):
            read()
