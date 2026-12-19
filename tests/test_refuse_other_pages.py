"""C2522: the check that a change comes from Mercury's own pages is turned on from Settings ›
Installation › Access and identity, by a press the check itself would pass, and never off.

Through the real app: the press, the setting it writes and the next write it refuses."""

import pytest

from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

TAB = "/v2/settings/installation?tab=access"
PRESS = "/v2/settings/installation/access/own-pages"
OWN = {"Origin": "http://localhost", "Sec-Fetch-Site": "same-origin"}
BUTTON = 'op-idle">Refuse changes from other pages<'


@pytest.fixture
def page(networks, monkeypatch):  # noqa: F811
    """Mercury answers on port 80 here, the port of the test client's own address."""
    from modules import config
    monkeypatch.setattr(config, "FLASK_PORT", 80)
    return networks["client"]


def _on():
    from modules import request_origin
    return request_origin.same_origin_required()


def _press(client, headers, **kw):
    r = client.post(PRESS, headers=dict(headers, **{"HX-Request": "true"}), **kw)
    return r, r.get_data(as_text=True)


def test_the_press_turns_it_on_and_the_next_write_from_elsewhere_is_refused(page):
    from modules.installation_settings import changes
    assert BUTTON in page.get(TAB).get_data(as_text=True) and not _on()
    r, html = _press(page, OWN)
    assert r.status_code == 200 and _on(), html[:2000]
    assert "a change that does not come from" in html and BUTTON not in html
    assert r.headers["X-NMAS-Invalidates"] == "posture,settings"
    (row,) = changes(kinds=("own_pages",))["rows"]
    assert row["to"] is True and row["actor_verified"] and row["actor"]
    other = page.post(PRESS, headers={"Origin": "https://elsewhere.example"})
    assert other.status_code == 403 and "elsewhere.example" in other.get_json()["error"]
    assert page.get(TAB).status_code == 200, "reading is never affected"


@pytest.mark.parametrize("headers, words", [
    ({"Origin": "https://mercury.example", "Sec-Fetch-Site": "same-origin"},
     "a write from Origin"),
    ({"Origin": "http://[2001:db8::9]"}, "2001:db8::9"),
    ({}, "carrying none of Origin, Referer and Sec-Fetch-Site"),
])
def test_a_press_the_check_would_refuse_changes_nothing_and_says_why(page, headers, words):
    r, html = _press(page, headers)
    assert r.status_code == 409 and "Not turned on:" in html and words in html, html[:3000]
    assert "this press would itself be refused once the check is on" in html
    assert not _on() and BUTTON in html


def test_behind_a_proxy_the_address_people_open_it_by_lets_the_press_through(page):
    from modules.settings_schema import write_settings
    proxied = {"Origin": "https://mercury.example", "Sec-Fetch-Site": "same-origin"}
    assert _press(page, proxied)[0].status_code == 409
    write_settings({"notify_link_base": "https://mercury.example"}, actor="test")
    r, html = _press(page, proxied)
    assert r.status_code == 200 and _on(), html[:2000]


def test_a_page_whose_live_connection_would_be_refused_is_told_so(page, monkeypatch):
    """A forwarded port: the write is from its own address, the live connection is not on
    Mercury's port."""
    from modules import config
    monkeypatch.setattr(config, "FLASK_PORT", 5000)
    r, html = _press(page, OWN)
    assert r.status_code == 409 and "live connection" in html and not _on(), html[:3000]


def test_only_a_holder_of_the_admin_right_turns_it_on(page):
    from modules.settings_schema import write_settings
    write_settings({"access_rights": {"admin": ["alex@example.invalid"]}}, actor="test")
    r, html = _press(page, OWN)
    assert r.status_code == 409 and "admin" in html and not _on(), html[:3000]


def test_no_press_turns_it_off(page):
    assert _press(page, OWN)[0].status_code == 200
    r, html = _press(page, OWN, data={"require_same_origin_writes": "", "to": "off"})
    assert r.status_code == 409 and "refused already" in html and _on()
