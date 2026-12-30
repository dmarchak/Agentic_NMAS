"""C493 (the operator, 2026-10-05): Needs attention under Default showed another network's
device rows without naming the network, so tw-ztp-a's heartbeat and not-monitored rows read as
Default's. With C488's Needs attention half: one cause (a device whose committed configuration
has no heartbeat) is ONE row, the not-monitored one.

On two real networks (Default, and Branch made through the real create path, C931), each
holding a device, through the real page (`/v2/attention`):

- every row naming a device names each device's network in its meta line, from the row's own
  source where it says (job health's coverage rows), else from every network's inventory
  (reachability); a name two networks hold is said as either, never guessed;
- each "Open <device>" button and each row's action address keeps its device's network
  (``list=``), so following it never lands in the active network;
- a network's page lists its own rows, and each other network's are one line (C2335);
- Grafana's heartbeat floor naming a device known not to be monitored for its heartbeat is
  folded into that device's not-monitored row, and keeps standing for a device it alone names.
"""

import html as _html
import re
import time

import pytest

from tests.test_network_born_a_repository import _create, store  # noqa: F401 (the fixture)

HOST_A, HOST_B = "r1", "tw-ztp-a"


def _device(host, address):
    return {"hostname": host, "ip": address, "device_type": "cisco_ios", "role": "router",
            "username": "u", "password": "enc-a", "secret": "enc-b"}


@pytest.fixture
def two(store):  # noqa: F811
    """Default holds r1; Branch, created on v2, holds tw-ztp-a. Default stays active."""
    from modules import device
    from modules.nsot import listref

    _create(store, "Branch")
    device.write_devices_csv([_device(HOST_A, "192.0.2.11")], listref.resolve("Default").csv_path)
    device.write_devices_csv([_device(HOST_B, "192.0.2.12")], listref.resolve("Branch").csv_path)
    assert listref.active().name == "Default"
    return store


def _coverage_rows():
    """The real monitoring-coverage check over both networks' real inventories: neither device
    has a committed golden, and the network uses Loki, so each lacks syslog and its heartbeat."""
    from modules import monitoring_coverage as M

    return M.rows(get=lambda k, d="": {"loki_url": "http://192.0.2.5:3100"}.get(k, d),
                  golden=lambda ref, host: "", keeper={}, record=False,
                  profile=lambda ref, dev: {"profile": False, "applies": set(),
                                            "excluded": {}, "error": ""})


def _grafana(rules=()):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return {"state": "ok", "doc": {"last_good": {"value_at": now, "value": {
        "rules": list(rules), "instances": [], "counts": {}}}}}


def _reachability(*hosts):
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    devs = {h: {"hostname": h, "address": f"192.0.2.{20 + i}", "answering": False,
                "since": now, "consecutive_misses": 3, "threshold": 3, "claim": "TCP 22"}
            for i, h in enumerate(hosts)}
    return {"state": "ok", "doc": {"last_good": {"value_at": now, "value": {
        "devices": devs, "counts": {"not_answering": len(hosts)}}}}}


def _page(client, monkeypatch, *sources, network="Default"):
    """*network*'s own page (C2335: it lists that network's rows), with every row held."""
    from modules import attention

    monkeypatch.setattr(attention, "SOURCES", tuple(sources))
    r = client.get(f"/v2/attention?list={network}")
    assert r.status_code == 200, r.get_data(as_text=True)[:400]
    text = _html.unescape(r.get_data(as_text=True))
    return text, attention.needs_attention(sources=list(sources))


def _article(text, row_id):
    # Board NA-R (2026-11-02): a row is a <details>, its one line and its body inside it; R5's
    # card marks after its key (becced07: data-card, data-card-details).
    m = re.search(r'<details class="att[^"]*" data-attention-row="' + re.escape(row_id)
                  + r'" data-keep="[^"]*"[^>]*>.*?</details>', text, re.S)
    assert m, f"no row {row_id!r} on the page"
    return re.sub(r"\s+", " ", m.group(0))


def _meta(article):
    """The Details line's words: the line as drawn, less its Run the check again control,
    which is first in its source and pinned to the line's right since C3401 (the operator,
    2026-11-13: "The button never moves"), so the line's words begin after it."""
    line = re.search(r'<p class="att-meta">(.*?)</p>', article).group(1)
    start = line.find('<span class="att-recheck')
    if start < 0:
        return line
    depth = 0
    for tag in re.finditer(r"<(/?)span\b[^>]*>", line[start:]):
        depth += -1 if tag.group(1) else 1
        if depth == 0:
            return line[:start] + line[start + tag.end():]
    raise AssertionError(f"the control's span never closes: {line[start:][:300]}")


class TestEveryDeviceRowNamesItsNetwork:
    def test_each_networks_not_monitored_row_names_its_own_network(self, two, monkeypatch):
        from modules import attention

        rows = _coverage_rows()
        text, page = _page(two["client"], monkeypatch,
                           lambda: attention.job_health_source(health=lambda: {"jobs": rows}))
        a = _article(text, f"job_health:monitoring:{HOST_A}")
        there, _ = _page(two["client"], monkeypatch, network="Branch",
                         *[lambda: attention.job_health_source(health=lambda: {"jobs": rows})])
        # A network other than Default names itself in the row's id (C972).
        b = _article(there, f"job_health:monitoring:Branch:{HOST_B}")
        assert _meta(a).startswith(f"{HOST_A} in Default "), _meta(a)
        assert _meta(b).startswith(f"{HOST_B} in Branch "), _meta(b)
        # The device's own button opens it in its own network.
        assert f'/v2/device/{HOST_B}?list=Branch">Open {HOST_B}' in b, b
        assert f'/v2/device/{HOST_A}?list=Default">Open {HOST_A}' in a, a
        # Its action (Propose the network's profile) is the network's, named.
        assert "Propose Branch&#39;s monitoring profile" in b or "Propose Branch's" in b

    def test_a_row_across_two_networks_names_each_devices_network(self, two, monkeypatch):
        """Reachability says no network: each device is placed from the inventories."""
        from modules import attention

        text, page = _page(two["client"], monkeypatch,
                           lambda: attention.reachability_source(_reachability(HOST_A, HOST_B)))
        row = next(r for r in page["rows"] if r["source"] == "reachability")
        assert row["networks"] == {HOST_A: ["Default"], HOST_B: ["Branch"]}
        meta = _meta(_article(text, "reachability:not-answering"))
        assert meta.startswith(f"{HOST_A} (Default), {HOST_B} (Branch) "), meta

    def test_a_name_two_networks_hold_is_said_as_either_and_opens_in_neither(
            self, two, monkeypatch):
        from modules import attention, device
        from modules.nsot import listref

        device.write_devices_csv([_device(HOST_B, "192.0.2.12"), _device(HOST_A, "192.0.2.13")],
                                 listref.resolve("Branch").csv_path)
        text, _page_ = _page(two["client"], monkeypatch,
                             lambda: attention.reachability_source(_reachability(HOST_A)))
        art = _article(text, "reachability:not-answering")
        assert _meta(art).startswith(f"{HOST_A} (Branch or Default) "), _meta(art)
        # The row picks neither: its button opens r1 in the PAGE's network, as every request a
        # page makes does (W2's A1, routes/page_network); this page is Default's.
        assert f'/v2/device/{HOST_A}?list=Default">Open {HOST_A}' in art, art

    def test_the_sources_own_network_decides_a_name_two_networks_hold(self, two, monkeypatch):
        """Coverage knows which network's r1 it judged: the row says that one, never "either"."""
        from modules import attention, device
        from modules import monitoring_coverage as M
        from modules import prometheus_targets as P
        from modules.nsot import listref

        device.write_devices_csv([_device(HOST_B, "192.0.2.12"), _device(HOST_A, "192.0.2.13")],
                                 listref.resolve("Branch").csv_path)
        rows = M.rows(devices=[(ref, d) for ref, d in P.inventory(["Branch"])
                               if d["hostname"] == HOST_A],
                      get=lambda k, d="": {"loki_url": "http://192.0.2.5:3100"}.get(k, d),
                      golden=lambda ref, host: "", keeper={}, record=False,
                      profile=lambda ref, dev: {"profile": False, "applies": set(),
                                                "excluded": {}, "error": ""})
        text, _p = _page(two["client"], monkeypatch,
                         lambda: attention.job_health_source(health=lambda: {"jobs": rows}),
                         network="Branch")
        art = _article(text, f"job_health:monitoring:Branch:{HOST_A}")
        assert _meta(art).startswith(f"{HOST_A} in Branch "), _meta(art)
        assert f'/v2/device/{HOST_A}?list=Branch">Open {HOST_A}' in art, art

    def test_a_row_whose_action_is_an_address_keeps_its_network(self, two, monkeypatch):
        """An approval names its device's History tab: the address carries the network."""
        from modules import attention

        item = {"id": "a1", "action_type": "update_golden_config", "device_hostname": HOST_A,
                "description": "drift on r1", "context": "", "created_ts": time.time()}
        text, page = _page(two["client"], monkeypatch,
                           lambda: attention.approvals_source(read=lambda: ([item], "")))
        row = next(r for r in page["rows"] if r["source"] == "approvals")
        assert row["action"]["href"] == f"/v2/device/{HOST_A}?tab=history&list=Default"
        assert _meta(_article(text, "approvals:a1")).startswith(f"{HOST_A} in Default ")


def _about(network, key, level="warning"):
    """A source's row about *network* that names no device: the SDN loop's own shape, its
    network in its operands (`attention.sdn_loop_source`)."""
    from modules import attention

    return attention.row(
        source="sdn_loop", kind="auto_tripped", key=key, level=level,
        what=f"Mercury turned SDN AUTO off ({key})", cause="a limit was reached",
        operands={"network": network} if network else {},
        action={"label": "Read what AUTO did", "href": "/v2/sdn/responses"})


def _source(*rows):
    from modules import attention

    return lambda: attention.source_result("sdn_loop", "The SDN loop", read_at=0, took_ms=0,
                                           rows=list(rows), checked=f"{len(rows)} row(s)")


def _elsewhere(text):
    """Each other network's line, its words as read, by the network it names."""
    return {m.group(1): re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(2))).strip()
            for m in re.finditer(r'<li [^>]*data-elsewhere="([^"]*)">(.*?)</li>', text, re.S)}


class TestANetworksPageListsItsOwnRows:
    """C2335 (the operator, 2026-11-03): Default listed a controller problem it has none of."""

    def test_another_networks_rows_are_one_line_that_opens_them(self, two, monkeypatch):
        rows = [_about("Branch", "one"), _about("Branch", "two", "danger"), _about("Default", "own")]
        text, _ = _page(two["client"], monkeypatch, _source(*rows))
        assert re.findall(r'data-attention-row="([^"]+)"', text) == ["sdn_loop:own"]
        assert _elsewhere(text) == {"Branch": "2 items on Branch · 1 critical · Open Branch"}
        assert "<strong>1 item</strong>" in text
        # The line's link is Branch's own page, which lists both, and Default's as a line.
        link = re.search(r'data-elsewhere="Branch">.*?href="([^"]+)"', text, re.S).group(1)
        page = two["client"].get(link)
        there = _html.unescape(page.get_data(as_text=True))
        assert page.status_code == 200
        listed = re.findall(r'data-attention-row="([^"]+)"', there)
        assert sorted(x for x in listed if not x.startswith("alike:")) == [    # in their group
            "sdn_loop:one", "sdn_loop:two"]
        assert _elsewhere(there) == {"Default": "1 item on Default · Open Default"}

    def test_a_row_that_names_no_network_stays_on_every_networks_page(self, two, monkeypatch):
        """A row is never left out for being unplaced."""
        for network in ("Default", "Branch"):
            text, _ = _page(two["client"], monkeypatch, _source(_about("", "unplaced")),
                            network=network)
            assert 'data-attention-row="sdn_loop:unplaced"' in text
            assert _elsewhere(text) == {}

    def test_a_row_about_both_networks_is_on_both_pages(self, two, monkeypatch):
        from modules import attention

        for network in ("Default", "Branch"):
            text, _ = _page(two["client"], monkeypatch, lambda: attention.reachability_source(
                _reachability(HOST_A, HOST_B)), network=network)
            assert 'data-attention-row="reachability:not-answering"' in text
            assert _elsewhere(text) == {}

    def test_with_items_elsewhere_alone_nothing_is_said_of_this_network_only(
            self, two, monkeypatch):
        """"Nothing needs attention" would be untrue of the installation."""
        text, _ = _page(two["client"], monkeypatch, _source(_about("Branch", "one", "danger")))
        assert "Nothing on Default needs attention" in text
        assert "Nothing needs attention" not in text
        assert "none reports anything a person must do on Default." in text
        assert "anything a person must do." not in text
        assert "1 critical" in _elsewhere(text)["Branch"]

    def test_a_row_naming_no_device_says_its_network(self, two, monkeypatch):
        text, _ = _page(two["client"], monkeypatch, _source(_about("Branch", "one")),
                        network="Branch")
        assert _meta(_article(text, "sdn_loop:one")).strip().startswith("on Branch ·")

    def test_the_sidebars_count_is_still_every_networks(self, two, monkeypatch):
        from modules import attention_store

        _page(two["client"], monkeypatch,
              _source(_about("Branch", "one", "danger"), _about("Default", "own")))
        badge = attention_store.badge("Default")
        assert (badge["n"], badge["level"]) == (2, "danger")


class TestOneCauseIsOneRow:
    def test_the_heartbeat_floor_folds_into_the_not_monitored_row(self, two, monkeypatch):
        """C488's Needs attention half: no heartbeat configured, so no rule, is one row."""
        from modules import attention

        rows = _coverage_rows()
        text, page = _page(two["client"], monkeypatch,
                           lambda: attention.job_health_source(health=lambda: {"jobs": rows}),
                           lambda: attention.grafana_source(_grafana()))
        assert not [r for r in page["rows"] if r["kind"] == "heartbeat-floor"], \
            "the floor stood as a second row about the same cause"
        mine = [r for r in page["rows"] if r["id"].startswith("job_health:monitoring:")]
        assert any(x["what"].endswith("have no heartbeat rule Grafana shows")
                   for r in mine for x in r["attached"]), mine
        assert len(page["rows"]) == 2, [r["id"] for r in page["rows"]]

    def test_the_floor_still_stands_for_a_device_it_alone_names(self, two, monkeypatch):
        """Only the device known not monitored leaves the floor: r1 is monitored (a golden with
        the heartbeat and logging), has no rule, and stays named."""
        from modules import attention

        rows = [r for r in _coverage_rows() if r["device"] == HOST_B]
        text, page = _page(two["client"], monkeypatch,
                           lambda: attention.job_health_source(health=lambda: {"jobs": rows}),
                           lambda: attention.grafana_source(_grafana()))
        floor = [r for r in page["rows"] if r["kind"] == "heartbeat-floor"]
        assert len(floor) == 1 and floor[0]["devices"] == [HOST_A], floor
        assert f"Not counted here: {HOST_B}" in floor[0]["cause"], floor[0]["cause"]
        assert floor[0]["networks"] == {HOST_A: ["Default"]}
