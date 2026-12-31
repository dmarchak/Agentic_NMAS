"""Declare a planned restart… on the device page (C1361, board docs/boards/planned-restart.html).

Before it, no v2 control declared a planned-restart window but the device's own Reload: a
person restarting a device another way (a power cycle, a console reload, a rebuild) had only
the host's script or the API. The card declares a window over the device starting now through
`restarts.declare`, the API's own path (one code path: the API's refusals are the card's), ends
the window holding the device with a reason, and sends nothing to the device.
"""

import re

import pytest

from tests.test_device_capture_v2 import lab  # noqa: F401 (the fixture)

FAR = [("core2", "Gi2"), ("access3", "Gi1")]


@pytest.fixture(autouse=True)
def own_records(tmp_path, monkeypatch):
    """The planned windows in the test's own folder (C1864), never the session's store."""
    monkeypatch.setattr("modules.restarts._data", lambda name: str(tmp_path / name))


@pytest.fixture
def far(monkeypatch):
    """r2's links' far ends as committed intent gives them."""
    from modules import neighbours
    monkeypatch.setattr(neighbours, "restart_far_ends", lambda network, devices: (list(FAR), ""))


def _rows():
    from modules import restarts
    return restarts.planned_rows()


def _form(card):
    """What the card's declare form sends as drawn: its hidden fields and the length checked."""
    form = card.split('hx-post="/v2/planned-restarts/declared', 1)[1].split("</form>", 1)[0]
    sent = dict(re.findall(r'type="hidden" name="(\w+)" value="([^"]*)"', form))
    sent["minutes"] = re.search(r'name="minutes" value="(\d+)" checked', form).group(1)
    return sent


def test_the_menu_row_opens_the_card_and_it_names_the_far_ends(lab, far):  # noqa: F811
    c = lab["client"]
    menu = c.get("/v2/device/r2/actions?tab=overview").get_data(as_text=True)
    assert 'hx-get="/v2/device/r2/planned-restart?back=overview' in menu
    assert "Declare a planned restart…" in menu
    # After Reload…, as the board's artboard A draws it.
    assert menu.index("Reload…") < menu.index("Declare a planned restart…")
    r = c.get("/v2/device/r2/planned-restart?back=overview")
    card = r.get_data(as_text=True)
    assert r.status_code == 200 and "Declare a planned restart of r2" in card
    assert "core2 (Gi2), access3 (Gi1)" in card and "Nothing is sent to r2" in card
    assert "Declare the window" in card and "Declaring…" in card
    assert [m for m in re.findall(r'name="minutes" value="(\d+)"', card)] == \
        ["15", "30", "60", "120", "240"]
    assert _form(card) == {"list": "Lab", "device": "r2", "back": "overview", "minutes": "30"}
    page = c.get("/v2/device/r2?op=planned_restart").get_data(as_text=True)
    assert "Declare a planned restart of r2" in page
    assert _rows() == [], "opening the card recorded a window"


def test_declared_through_the_apis_path_the_answer_in_place(lab, far, monkeypatch):  # noqa: F811
    from modules import restarts
    calls = []
    real = restarts.declare
    monkeypatch.setattr(restarts, "declare", lambda *a, **k: calls.append(k) or real(*a, **k))
    c = lab["client"]
    sent = _form(c.get("/v2/device/r2/planned-restart?back=overview").get_data(as_text=True))
    r = c.post("/v2/planned-restarts/declared",
               data=dict(sent, why="power supply swap", new_host_keys="1"))
    html = r.get_data(as_text=True)
    assert r.status_code == 200, html[:600]
    (row,) = _rows()
    assert row["devices"] == ["r2"] and row["list"] == "Lab" and row["via"] == "device page"
    assert row["why"] == "power supply swap" and row["new_host_keys"] is True
    assert row["expected"]["far_ends"] == [{"device": "access3", "interface": "Gi1"},
                                           {"device": "core2", "interface": "Gi2"}]
    span = restarts._epoch(row["until"]) - restarts._epoch(row["from"])
    assert span == 30 * 60, span
    assert calls and calls[0]["via"] == "device page", "the card did not take restarts.declare"
    assert "Declared: r2, and the far ends access3 (Gi1), core2 (Gi2), until" in html
    assert 'because "power supply swap"' in html
    # The person by display name, as every record names one on a v2 screen (C3715), never the
    # address recorded.
    from modules import display_names
    assert "@" in row["by"] and row["by"] not in html, "the card drew the recorded address"
    assert f'by {display_names.shown(row["by"])}, because' in html
    # The silence said either way (Grafana is not configured here).
    assert "Grafana is not configured for this network" in html


@pytest.mark.parametrize("data,field,words", [
    ({"minutes": "30", "why": "  "}, "why", "a planned window says why"),
    ({"minutes": "45", "why": "power supply swap"}, "minutes", "is not one of 15 min"),
])
def test_a_refusal_about_a_field_is_drawn_at_it_and_records_nothing(lab, far, data, field,  # noqa: F811
                                                                    words):
    r = lab["client"].post("/v2/planned-restarts/declared",
                           data=dict(data, list="Lab", device="r2", back="overview"))
    html = r.get_data(as_text=True)
    assert r.status_code == 409 and words in html, html[:600]
    assert f'id="pr-{field}-err" role="alert"' in html
    assert _rows() == []


def test_the_records_own_refusal_is_the_cards(lab, monkeypatch):  # noqa: F811
    """Intent that cannot be read: the far ends cannot be told, so nothing is recorded, in the
    words the API answers with."""
    from modules import neighbours
    monkeypatch.setattr(neighbours, "restart_far_ends",
                        lambda network, devices: (None, "host_vars/r5.yml did not parse"))
    r = lab["client"].post("/v2/planned-restarts/declared", data={
        "list": "Lab", "device": "r2", "back": "overview", "minutes": "30",
        "why": "power supply swap"})
    html = r.get_data(as_text=True)
    assert r.status_code == 409
    assert ("Not declared: committed intent of Lab could not be read (host_vars/r5.yml did not "
            "parse), so the far ends of r2&#39;s links cannot be told") in html
    assert 'value="power supply swap"' in html, "the reason typed was not kept"
    assert _rows() == []


def test_a_window_holding_the_device_leads_the_card_and_ends_with_a_reason(lab, far):  # noqa: F811
    from modules import restarts
    c = lab["client"]
    c.post("/v2/planned-restarts/declared", data={
        "list": "Lab", "device": "r2", "back": "overview", "minutes": "60",
        "why": "power supply swap"})
    (row,) = _rows()
    card = c.get("/v2/device/r2/planned-restart?back=overview").get_data(as_text=True)
    assert "A window holds r2 until" in card and 'because "power supply swap"' in card
    from modules import display_names
    assert f'declared by {display_names.shown(row["by"])} (device page)' in card
    assert row["by"] not in card, "the card drew the recorded address"
    assert "End the window now" in card and "Declare the window" in card
    wid = re.search(r'name="window" value="([0-9a-f]+)"', card).group(1)
    assert wid == restarts.window_id(row)
    refused = c.post("/v2/planned-restarts/ended", data={
        "list": "Lab", "device": "r2", "back": "overview", "window": wid, "why": ""})
    assert refused.status_code == 409 and 'id="pr-end-why-err"' in refused.get_data(as_text=True)
    assert restarts.ends() == {}
    r = c.post("/v2/planned-restarts/ended", data={
        "list": "Lab", "device": "r2", "back": "overview", "window": wid,
        "why": "the swap is done"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Ended at" in html, html[:600]
    assert wid in restarts.ends()
    assert "A window holds r2" not in html
    again = c.post("/v2/planned-restarts/ended", data={
        "list": "Lab", "device": "r2", "back": "overview", "window": wid,
        "why": "the swap is done"})
    assert again.status_code == 409 and "Couldn't end the window" in \
        again.get_data(as_text=True)
