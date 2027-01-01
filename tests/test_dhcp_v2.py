"""SOURCE OF TRUTH › DHCP on v2 (C529 step 1, board A), through the real routes and templates,
drawing the DHCP reader's value built from the lab's Kea answers (tests/fixtures/kea/, through
tests/test_dhcp_reader's FakeKea). What board A draws (docs/fidelity/dhcp.md compares it region
by region; this checks what each region holds):

- the sidebar's DHCP opens the page, under SOURCE OF TRUTH after NetBox;
- the header names the network; the counts and the read (each family, Kea's version);
- Subnets: each as Kea runs it, pools, lease times and "the same as Kea's global", in use of
  the pool's size, ZTP's subnet named;
- Leases: grouped by subnet, collapsed unless flagged or asked; search and the board's filters
  showing a subset and saying so; an identity holding several leases flagged; a device in the
  inventory linked; "As the host holds it" never blank;
- Reservations: what each does now (planted: the lab's Kea had none);
- Exclusions: what Kea cannot do and when Mercury's arrive;
- a family Kea did not answer: drawn as last read with its error; never read: not drawn as none;
- no read stored, an unreadable store, Kea not configured: each its own words.
"""

import copy
import json
import os
import re

import pytest

from modules import reader_job
from modules.readers import dhcp as D
from tests.test_dhcp_reader import FakeKea


def _value(**kw):
    return D.read("Lab", kea=kw.pop("kea", FakeKea()), clock=lambda: 1791680000,
                  previous=kw.pop("previous", {}), ztp_ids=[255])


def _store(value, ok=True, error=""):
    path = reader_job.store_path("dhcp")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    doc = {"last_attempt": {"at": "2026-10-11T01:38:20Z", "ok": ok, "error": error}}
    if value is not None:
        doc["last_good"] = {"value": value, "value_at": "2026-10-11T01:38:20Z"}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    return path


@pytest.fixture
def web(tmp_path, monkeypatch):
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    # C1181: Lab sets its own Kea, so it owns the Kea its page changes (a network inheriting
    # Kea is refused its changes: tests/test_kea_owner.py).
    lab_settings = tmp_path / "lists" / "lab"
    lab_settings.mkdir(parents=True)
    (lab_settings / "settings.json").write_text(
        json.dumps({"values": {"kea_url": "http://192.0.2.53:8000"}}), encoding="utf-8")
    monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path / "lists"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.dhcp_page._devices", lambda name: {})
    # The network's store, as Logs' tests do: Kea's group resolves to the plain store here.
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: reader_job.read_cached(name))
    path = _store(_value())
    import app as A
    yield {"client": A.app.test_client(), "path": path, "monkeypatch": monkeypatch}
    if os.path.exists(path):
        os.remove(path)


def _get(web, query=""):
    return web["client"].get(f"/v2/dhcp/view?list=Lab{query}").get_data(as_text=True)


def kea_never_asked(monkeypatch):
    """A list that records every use of a Kea client: a page draws from the DHCP readers'
    stored reads and asks Kea nothing itself (CLAUDE.md, no page load waits on a source).
    Shared with tests/test_onboard_discovered_v2.py."""
    asked = []

    class _Kea:
        def __init__(self, *a, **k):
            asked.append("constructed")

        def __getattr__(self, name):
            asked.append(name)
            raise AssertionError(f"the page asked Kea {name}")
    monkeypatch.setattr("modules.integrations.kea.KeaIntegration", _Kea)
    return asked


def _kept(path):
    """The DHCP reader's stored document at *path*, as (path, its bytes)."""
    with open(path, "rb") as fh:
        return path, fh.read()


def _row(html, prefix):
    """One subnet's line and its panel: a `<details>` per subnet (the UX fork's step 12c,
    board dhcp-bars), found by its prefix."""
    m = re.search(r'<details class="dh-subrow"[^>]*data-subnet="' + re.escape(prefix)
                  + r'".*?</details>', html, re.S)
    assert m, f"no line for {prefix}"
    return m.group(0)


def _summary(html, prefix):
    """The subnet's one line, its panel left out."""
    row = _row(html, prefix)
    return row[:row.index("</summary>")]


def test_the_sidebar_opens_it_under_source_of_truth(web):
    # Premise corrected (C4452, docs/UX_FORK.md): DHCP is the first page of Services, the
    # network services Mercury drives, drawn beneath it before SDN; it is the current item.
    asked = kea_never_asked(web["monkeypatch"])
    html = web["client"].get("/v2/dhcp?list=Lab").get_data(as_text=True)
    assert asked == [], "the page asked Kea as it drew"
    side = html[html.index('aria-label="Main"'):html.index("</nav>")]
    assert side.index(">Services<") < side.index(">DHCP<") < side.index(">SDN<")
    assert re.search(r'class="nav-item nav-sub active" href="/v2/dhcp\?list=Lab" '
                     r'aria-current="page"><span>DHCP</span>', side)
    assert "not built yet" not in side
    assert 'hx-trigger="nmas:dhcp from:body"' in html


def test_the_header_counts_and_the_read(web):
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web)
    assert asked == [], "the header's counts are the reader's, never a live ask"
    assert "network: Lab" in html and "/v2/help/dhcp" in html
    assert re.search(r"<strong>6</strong> subnets <span class=\"faint\">\(3 IPv4 incl\. ZTP, "
                     r"3 IPv6\)</span>", html)
    assert "<strong>9</strong> active leases" in html
    assert "<strong>0</strong> reservations" in html
    assert re.search(r'<span class="mono">dhcp4</span> and <span class="mono">dhcp6</span>, '
                     r"Kea 2\.4\.1\) by the DHCP reader", html)


def test_subnets_as_kea_runs_them(web):
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web)
    assert asked == [], "the page asked Kea as it drew"
    assert "10.10.10.100 – 10.10.10.200" in html and "2001:db8:30::/64" in html
    # The lab's lease times are set once, globally (measured): never "inherited".
    assert html.count("the same as Kea's global") == 6 and "inherited" not in html
    assert "365 d · – · 182.5 d · 319.4 d" in html          # IPv4: no preferred lifetime
    assert "365 d · 365 d · 182.5 d · 319.4 d" in html
    assert '<dd class="faint small">Kea id 10</dd>' in _row(html, "10.10.10.0/24")
    assert "2 of 101 in use" in _summary(html, "10.10.10.0/24")  # .100 to .200 inclusive
    assert re.search(r"10\.255\.0\.0/24 <span[^>]*>ZTP</span>", html)
    assert "no pool: ZTP answers only its reservations" in html and "0 asking" in html
    # C3467: an exclusion's source in words, its stored key on hover only.
    web["monkeypatch"].setattr("modules.dhcp_exclusions.read_committed", lambda name: {
        "exclusions": [{"family": "IPv4", "subnet": 10, "range": "192.0.2.150 - 192.0.2.160",
                        "reason": "a test rig", "source": "manual", "by": "p",
                        "at": "2026-10-07T00:00:00Z"}], "pools": {}})
    html = _get(web, "&tab=exc")
    assert '<span title="manual">added by a person</span>' in html, html


def test_a_subnet_is_a_line_with_a_bar_of_its_pool_in_use(web):
    """The UX fork's step 12c (board dhcp-bars): a subnet's line answers how full it is, a bar
    of its pools' addresses in use (its fill the share of 100) and the same count in words;
    red and "full" only when every pool address is leased; ZTP's subnet, no pool, no bar."""
    value = _value()
    _subnet(value, "10.10.20.0/24")["pools"] = ["10.10.20.100-10.10.20.100"]   # its 1 lease
    _subnet(value, "2001:db8:10::/64")["pools"] = ["2001:db8:10::100-2001:db8:10::104"]  # 4 of 5
    kept = _kept(_store(value))
    html = _get(web)
    assert _kept(kept[0]) == kept          # drawn from the held value; the page wrote nothing
    line = _summary(html, "10.10.10.0/24")
    assert 'class="dh-bar-fill" x="0" y="0" width="1.98"' in line, line      # 2 of 101
    assert "dh-full" not in line and '<span class="dh-used">2 of 101 in use</span>' in line
    full = _summary(html, "10.10.20.0/24")
    assert 'class="dh-bar dh-full"' in full and 'class="dh-bar-fill" x="0" y="0" width="100"' in full, \
        full
    assert '<span class="dh-used dh-full-words">1 of 1: full</span>' in full, full
    assert html.count("dh-full-words") == 1 and len(re.findall(r'class="dh-bar[" ]', html)) == 5
    assert "dh-bar" not in _summary(html, "10.255.0.0/24")
    assert "Red only when the pool is full" in html
    nearly = _summary(html, "2001:db8:10::/64")                # 80%: not red until full
    assert "dh-full" not in nearly and '<span class="dh-used">4 of 5 in use</span>' in nearly
    one = _summary(html, "2001:db8:20::/64")    # 1 of 257 is 0.39%: drawn at 1%, still seen
    assert 'class="dh-bar-fill" x="0" y="0" width="1"' in one, one


def test_the_holder_every_subnet_shares_is_said_once(web):
    """Board dhcp-bars: who holds the subnets, when every one shares it, is said once, by the
    note under the list, and in no panel; when they differ, each panel says its own."""
    value = _value()
    for fam in ("dhcp4", "dhcp6"):
        value["families"][fam]["held"] = {str(x["id"]): "mercury"
                                          for x in value["families"][fam]["subnets"]}
    kept = _kept(_store(value))
    html = _get(web)
    assert _kept(kept[0]) == kept          # drawn from the held value; the page wrote nothing
    assert html.count("Every subnet is Mercury") == 1 and "<dt>Held by</dt>" not in html
    value["families"]["dhcp4"]["held"]["20"] = "kea-file"
    _store(value)
    html = _get(web)
    assert "Every subnet is Mercury" not in html and html.count("<dt>Held by</dt>") == 6
    assert "Kea&#39;s own file" in _row(html, "10.10.20.0/24")


def _e19(svc, result):
    """The capture as Kea answers after E19's host step (a minimal edit: the fixed timers gone
    from the global level and every subnet, the computed shares set, the classes added)."""
    from modules import dhcp_lifetimes as LT
    family = "IPv4" if svc == "dhcp4" else "IPv6"
    entry = result[0] if isinstance(result, list) else result
    root = entry["arguments"]["Dhcp4" if family == "IPv4" else "Dhcp6"]
    for scope in [root] + list(root.get(LT.SUBNET_KEYS[family]) or []):
        for key in ("renew-timer", "rebind-timer"):
            scope.pop(key, None)
        scope.update({"calculate-tee-times": True, "t1-percent": 0.5, "t2-percent": 0.8})
    root["client-classes"] = list(root.get("client-classes") or []) + [LT.reserved_class(family)]
    return result


def test_computed_timers_and_the_classes_lifetimes_are_said(web):
    """E19: once Kea computes renew and rebind, the cell says the shares, never a blank; the
    note under the table names each lifetime class and whom it serves."""
    _store(_value(kea=FakeKea(plant=_e19)))
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web)
    assert asked == [], "the page asked Kea as it drew"
    assert "365 d · – · renew at 50% · rebind at 80% of each lease" in html
    assert "365 d · 365 d · renew at 50% · rebind at 80% of each lease" in html
    assert "182.5 d" not in html
    note = html[html.index("data-lifetime-classes"):]
    note = note[:note.index("</p>")]
    assert ("<span class=\"mono\">mercury-reserved</span> (IPv4, every client with a "
            "reservation, in every subnet) 7 d") in note
    assert ("<span class=\"mono\">mercury-reserved</span> (IPv6, every client with a "
            "reservation, in every subnet) 7 d · preferred 3.5 d") in note


def test_no_lifetime_class_draws_no_note(web):
    asked = kea_never_asked(web["monkeypatch"])
    assert "data-lifetime-classes" not in _get(web)
    assert asked == [], "the page asked Kea as it drew"


def _subnet(value, prefix):
    """The reader value's subnet *prefix* (wherever the families keep it)."""
    stack = [value]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("prefix") == prefix and "pools" in x:
                return x
            stack.extend(x.values())
        elif isinstance(x, list):
            stack.extend(x)
    raise AssertionError(f"no subnet {prefix} in the value")


def test_a_pool_s_description_is_drawn_under_its_range(web):
    """C709 (board C revised): what a pool is for, under its range; none, nothing drawn."""
    value = _value()
    _subnet(value, "10.10.10.0/24")["pool_notes"] = ["lab hosts, VLAN 10"]
    _store(value)
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web)
    assert asked == [], "the page asked Kea as it drew"
    assert ('10.10.10.100 – 10.10.10.200<br><span class="dh-pool-note">lab hosts, VLAN 10'
            '</span>') in html, html[html.find("10.10.10.100"):][:300]
    assert html.count('class="dh-pool-note"') == 1


def test_a_pool_mercury_holds_without_a_description_says_how_to_add_one(web):
    """Board C: a pool with none, on a subnet Mercury writes, says Edit… adds one; a subnet in
    Kea's own file (no Edit…) says nothing."""
    value = _value()
    value["families"]["dhcp4"]["held"] = {"10": "mercury", "20": "kea-file"}
    _subnet(value, "10.10.10.0/24")["pool_notes"] = [""]
    _store(value)
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web)
    assert asked == [], "the page asked Kea as it drew"
    assert ('10.10.10.100 – 10.10.10.200<br><span class="dh-pool-note faint">no description: '
            'Edit… adds one</span>') in html, html[html.find("10.10.10.100"):][:300]
    assert html.count("no description: Edit… adds one") == 1


def test_the_reader_says_what_each_pool_is_for():
    """Its description in Kea's user-context, else its client class's words (ZTP's discovery
    pools), else nothing."""
    from modules.dhcp_discovery import ANY, PNP
    assert D.pool_note({"pool": "a - b", "user-context": {"description": "lab hosts"}}) == \
        "lab hosts"
    assert D.pool_note({"pool": "a - b", "client-class": PNP}) == \
        "discovery: Cisco PnP (vendor class ciscopnp)"
    assert D.pool_note({"pool": "a - b", "client-class": ANY}) == "discovery: any other vendor"
    assert D.pool_note({"pool": "a - b", "client-class": "voip"}) == "for clients of class voip"
    assert D.pool_note({"pool": "a - b"}) == ""


def _s1_intent():
    """Intent's facts from s1's committed host_vars (tests/fixtures/committed/s1.yml): the SVIs
    for VLANs 10, 20 and 30 with their VRRP addresses, relays and RA flags."""
    import yaml
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "committed",
                           "s1.yml"), encoding="utf-8") as fh:
        return D.facts_from({"s1": yaml.safe_load(fh)})


def test_board_c_s_columns_gateway_against_intent_dns_and_who_holds_it(web):
    value = _value()
    value["intent"] = dict(_s1_intent(), error="")
    value["families"]["dhcp4"]["held"] = {"10": "mercury", "20": "mercury", "255": "ztp"}
    _store(value)
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web)
    assert asked == [], "the page asked Kea as it drew"
    row10 = _row(html, "10.10.10.0/24")
    assert '<span class="mono">10.10.10.1</span>' in row10 and "matches intent" in row10
    assert 'title="intent: s1 Vlan10"' in row10
    assert "10.255.0.10" in row10 and "Mercury" in row10
    ztp = _row(html, "10.255.0.0/24")
    assert "none, by design (D4)" in ztp
    assert "ZTP&#39;s posture" in ztp or "ZTP's posture" in ztp
    v6 = _row(html, "2001:db8:10::/64")
    assert "from the routers&#39; RAs" in v6 or "from the routers' RAs" in v6
    assert "s1 Vlan10: M set, O set" in v6 and "2001:db8:255::10" in v6


def test_a_gateway_that_differs_from_intent_says_both():
    from modules import dhcp_page as P
    sub = {"family": "IPv4", "prefix": "10.10.20.0/24", "options": {"routers": "10.10.20.254"},
           "global_options": {}}
    gw = P.gateway(sub, _s1_intent())
    assert gw["state"] == "differs" and gw["words"] == "intent says 10.10.20.1"
    gw = P.gateway(dict(sub, options={}), _s1_intent())
    assert gw["state"] == "missing" and "Kea offers none; intent says 10.10.20.1" in gw["words"]
    gw = P.gateway(dict(sub, prefix="10.10.40.0/24"), _s1_intent())
    assert gw["state"] == "none" and "no interface in intent is on it" in gw["words"]


RELAYED_ZTP = "198.51.100.0/29"


class _RelayedKea(FakeKea):
    """The captured Kea with a subnet Mercury's Add wrote for ZTP behind a relay (C1346's
    declaration, written here by its literal words), and an IPv6 subnet carrying the same mark;
    each planted as a copy of the captured subnet 10 with its id, prefix, relay and pool
    edited. Subnet 40 holds onboarding's one reservation (edge1) and two leases: edge1's on its
    reserved address, and another client's from the pool."""

    MAC, OTHER = "aa:bb:cc:00:04:02", "aa:bb:cc:00:04:03"

    @staticmethod
    def _plant(svc, result):
        conf = result[0]["arguments"]["Dhcp4" if svc == "dhcp4" else "Dhcp6"]
        key = "subnet4" if svc == "dhcp4" else "subnet6"
        sub = copy.deepcopy(conf[key][0])
        if svc == "dhcp4":
            sub.update({"id": 40, "subnet": RELAYED_ZTP,
                        "relay": {"ip-addresses": ["198.51.100.1"]}, "option-data": [],
                        "pools": [{"option-data": [], "pool": "198.51.100.3-198.51.100.6"}],
                        "reservations": [{"hw-address": _RelayedKea.MAC,
                                          "ip-address": "198.51.100.2", "hostname": "edge1"}]})
        else:
            sub.update({"id": 40, "subnet": "2001:db8:40::/64",
                        "relay": {"ip-addresses": ["2001:db8:40::1"]}, "reservations": []})
        sub["user-context"] = {"mercury-ztp": "relayed"}
        conf[key].append(sub)
        return result

    def __init__(self):
        super().__init__(plant=self._plant)

    def command(self, cmd, svc):
        got = super().command(cmd, svc)
        if cmd == "lease4-get-all":
            got = copy.deepcopy(got)
            entry = got["result"][0] if isinstance(got["result"], list) else got["result"]
            leases = entry["arguments"]["leases"]
            for mac, address in ((self.MAC, "198.51.100.2"), (self.OTHER, "198.51.100.3")):
                lease = copy.deepcopy(leases[0])
                lease.update({"hw-address": mac, "client-id": "01:" + mac,
                              "ip-address": address, "subnet-id": 40})
                leases.append(lease)
        return got


@pytest.fixture
def relayed(web, tmp_path):
    """The page fed the reader's value over `_RelayedKea`, with Kea's main files including
    Mercury's subnet files (the host step run), so the reader's own `held_by` says who holds
    each subnet."""
    from modules import dhcp_reservations as R
    from modules import dhcp_subnets as S

    mains = {}
    for family, key in (("IPv4", "subnet4"), ("IPv6", "subnet6")):
        main = tmp_path / f"kea-{key}.conf"
        main.write_text('{ "Dhcp": { "%s": <?include "%s"?> } }\n'
                        % (key, S.subnets_file(str(main), family)))
        mains[family] = str(main)
    web["monkeypatch"].setattr(R, "main_config", lambda ln, fam: mains[fam])
    _store(_value(kea=_RelayedKea()))
    return web


def test_a_relayed_ztp_subnet_mercury_holds_draws_edit_and_remove(relayed):
    """C1377: the subnet Mercury's Add wrote for ZTP behind a relay is Mercury's (Edit… and
    Remove…), still marked ZTP; the directly attached ZTP subnet is still ZTP's posture."""
    asked = kea_never_asked(relayed["monkeypatch"])
    html = _get(relayed)
    assert asked == [], "who holds a subnet was asked of Kea"
    row = _row(html, RELAYED_ZTP)
    assert re.search(re.escape(RELAYED_ZTP) + r" <span[^>]*>ZTP</span>", row), row[:300]
    assert '<dd class="small">Mercury</dd>' in row, row
    assert f'aria-label="Edit {RELAYED_ZTP}"' in row and f'aria-label="Remove {RELAYED_ZTP}"' in row
    direct = _row(html, "10.255.0.0/24")
    assert "ZTP&#39;s posture" in direct and "Edit…" not in direct and "Remove…" not in direct


def test_a_relayed_ztp_subnet_s_leases_are_said_by_what_they_are(relayed):
    """C1377: Discovered lists only clients the discovery classes match (giaddr 0, no
    reservation), never a relayed one: a relayed ZTP subnet's leases are its reserved ones and
    the others, never "asking"; the directly attached ZTP subnet keeps its words."""
    asked = kea_never_asked(relayed["monkeypatch"])
    html = _get(relayed)
    assert asked == [], "the page asked Kea as it drew"
    row = _row(html, RELAYED_ZTP)
    assert '<span class="dh-used">1 reserved, 1 other</span>' in row, row
    assert "asking" not in row
    assert "asking" in _row(html, "10.255.0.0/24")
    lea = _get(relayed, "&tab=lea")
    group = re.search(r'data-keep="dh-dhcp4-40".*?</details>', lea, re.S).group(0)
    summary = group[:group.index("</summary>")]
    assert ", ZTP behind a relay" in summary and "2 leases, 1 reserved" in summary, summary
    assert "asking" not in group and "Discovered" not in group
    assert group.count(">reserved</span>") == 1, group
    direct = re.search(r'data-keep="dh-dhcp4-255".*?</summary>', lea, re.S).group(0)
    assert "asking: onboarding's Discovered list" in direct, direct


class _ReservedOnZtpKea(FakeKea):
    """The captured Kea with onboarding's reservation planted on the directly attached ZTP
    subnet (255), and that device's lease on its reserved address: a copy of a captured lease,
    its client and address edited."""

    MAC, ADDRESS = "aa:bb:cc:00:04:09", "10.255.0.59"

    @staticmethod
    def _plant(svc, result):
        if svc == "dhcp4":
            conf = result[0]["arguments"]["Dhcp4"]
            sub = next(s for s in conf["subnet4"] if s["id"] == 255)
            sub["reservations"] = list(sub.get("reservations") or []) + [
                {"hw-address": _ReservedOnZtpKea.MAC, "ip-address": _ReservedOnZtpKea.ADDRESS,
                 "hostname": "edge1"}]
        return result

    def __init__(self):
        super().__init__(plant=self._plant)

    def command(self, cmd, svc):
        got = super().command(cmd, svc)
        if cmd == "lease4-get-all":
            got = copy.deepcopy(got)
            entry = got["result"][0] if isinstance(got["result"], list) else got["result"]
            lease = copy.deepcopy(entry["arguments"]["leases"][0])
            lease.update({"hw-address": self.MAC, "client-id": "01:" + self.MAC,
                          "ip-address": self.ADDRESS, "subnet-id": 255, "state": 0})
            entry["arguments"]["leases"].append(lease)
        return got


def test_c1381_a_reserved_onboarding_device_on_the_ztp_subnet_is_never_counted_asking(web):
    """C1381: the directly attached ZTP subnet's count and its Leases group say a lease a
    reservation names for its client as reserved; only the others are asking (Discovered lists
    no reserved client)."""
    _store(_value())
    before = re.search(r'<span class="dh-used">(\d+) asking</span>',
                       _row(_get(web), "10.255.0.0/24"))
    assert before, _row(_get(web), "10.255.0.0/24")[:600]
    _store(_value(kea=_ReservedOnZtpKea()))
    row = _row(_get(web), "10.255.0.0/24")
    assert (f'<span class="dh-used">1 reserved, {before.group(1)} asking</span>') in row, row
    lea = _get(web, "&tab=lea")
    summary = re.search(r'data-keep="dh-dhcp4-255".*?</summary>', lea, re.S).group(0)
    assert re.search(r"1 reserved, \d+ asking: onboarding's Discovered list", summary), summary
    # The page model the words are drawn from: subnet 255 holds one reserved active lease,
    # and its asking count is every other active lease there.
    from modules import dhcp_page
    model = dhcp_page.view("Lab", {})
    (ztp,) = [x for x in model["subnets"] if x["id"] == 255 and x["svc"] == "dhcp4"]
    assert ztp["used_reserved"] == 1 and ztp["used"] - 1 == int(before.group(1)), ztp


def test_an_ipv6_subnet_carrying_the_mark_is_not_drawn_as_ztp(relayed):
    """IPv6's twin: ZTP is IPv4 only (C1245), so the same mark on a DHCPv6 subnet is a plain
    subnet of Mercury's."""
    asked = kea_never_asked(relayed["monkeypatch"])
    html = _get(relayed)
    assert asked == [], "the page asked Kea as it drew"
    row = _row(html, "2001:db8:40::/64")
    assert "ZTP" not in row and "reserved," not in row and "asking" not in row
    assert 'aria-label="Edit 2001:db8:40::/64"' in row


def test_intent_s_facts_read_from_committed_host_vars():
    f = _s1_intent()
    assert [e["gateway"] for e in f["IPv4"]["10.10.10.0/24"]] == [["10.10.10.1"]]
    assert f["IPv4"]["10.10.10.0/24"][0]["relays"] == ["10.255.0.10"]
    assert f["IPv6"]["2001:db8:30::/64"][0]["managed"] is True
    assert "10.10.30.0/24" not in f["IPv4"], "VLAN 30 is IPv6-only"


def test_leases_grouped_collapsed_and_flagged(web):
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web, "&tab=lea")
    assert asked == [], "the page asked Kea as it drew"
    groups = re.findall(r'<details class="dh-grp"[^>]*>', html)
    assert len(groups) == 6
    # IPv6 subnet 10: four leases, three to one DUID (h1's drift, board A), so it opens.
    opened = [g for g in groups if " open" in g]
    assert len(opened) == 1 and 'data-keep="dh-dhcp6-10"' in opened[0]
    assert "3 share one DUID" in html
    # Board A: one client's leases together, "the same DUID" after the first, the drift said
    # once beside them, the DUID-LL read for the MAC it was made from.
    assert html.count("<strong>3 addresses for one client.</strong>") == 1
    assert html.count("the same DUID") == 2
    assert "DUID 00:03:00:01:aa:c1:ab:99:f6:e2 <span class=\"faint\">(DUID-LL, from MAC " \
           "aa:c1:ab:99:f6:e2)</span>" in html
    six = re.search(r'data-keep="dh-dhcp6-10".*?</details>', html, re.S).group(0)
    addresses = re.findall(r'<td class="mono dh-addr">([^<]+)</td>', six)
    assert addresses == ["2001:db8:10::101", "2001:db8:10::105", "2001:db8:10::107",
                         "2001:db8:10::103"]
    assert "not readable: a host the tool does not reach" in html
    # C681: each IPv6 lease's IAID, from Kea's lease data (the captured lease6-get-all), and
    # the drift's cause said: h1 asked with a new IAID each time.
    with open(os.path.join(os.path.dirname(__file__), "fixtures", "kea",
                           "dhcp6-lease6-get-all.json"), encoding="utf-8") as fh:
        raw = json.load(fh)
    raw = raw[0] if isinstance(raw, list) else raw
    for lease in raw["arguments"]["leases"]:
        assert f">IAID {lease['iaid']}</span>" in html, lease["ip-address"]
    assert "with a new IAID each time (3 different)" in six
    assert "keeps using it whatever Kea's lease says" in six


def test_a_filter_or_a_search_shows_a_subset_and_says_so(web):
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web, "&tab=lea&show=shared")
    assert "Showing 3 of 9 leases, sharing an identity." in html and "Show all" in html
    html = _get(web, "&tab=lea&q=10.10.20.101")
    assert "Showing 1 of 9 leases matching 10.10.20.101." in html
    assert "10.10.20.101" in html and "10.10.10.100" not in html
    assert asked == [], "a filter or a search asked Kea"


def test_a_device_in_the_inventory_is_linked_and_its_own_lease_pending(web):
    """Planted: a lease's hostname as a device of the network (the lab's hosts are not)."""
    first = _value()["families"]["dhcp4"]["leases"][0]
    web["monkeypatch"].setattr("modules.dhcp_page._devices", lambda name: {"r9": "Lab"})
    value = _value()
    value["families"]["dhcp4"]["leases"][0]["hostname"] = "r9"
    _store(value)
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web, f"&tab=lea&q={first['address']}")
    assert asked == [], "the device's lease was asked of Kea"
    assert '<a href="/v2/device/r9?list=Lab">r9</a>' in html
    assert "pending: reading the device’s own lease is designed, not built" in html



def test_c1236_a_device_of_a_network_sharing_the_kea_is_linked_to_its_own_network(web):
    """C1236: the owner's page matches a lease against the devices of every network whose Kea
    it is, so a device of an inheriting network is linked to its own network's page, named
    beside it, never "not in the inventory"."""
    first = _value()["families"]["dhcp4"]["leases"][0]
    web["monkeypatch"].setattr("modules.dhcp_page._devices", lambda name: {"edge1": "Branch"})
    value = _value()
    value["families"]["dhcp4"]["leases"][0]["hostname"] = "edge1"
    _store(value)
    from flask import render_template

    import app as A
    from modules import dhcp_page
    g = dhcp_page.view("Lab", {"tab": "lea", "q": first["address"]})
    rows = [r for grp in g["groups"] for r in grp["rows"]]
    assert [(r["device"], r["device_list"]) for r in rows] == [("edge1", "Branch")], rows
    with A.app.test_request_context("/v2/dhcp/view?list=Lab"):
        html = render_template("v2/_dhcp_view.html", g=g)
    assert '<a href="/v2/device/edge1?list=Branch">edge1</a> <span class="faint">(Branch)</span>' \
        in html, html
    assert "not in the inventory" not in html


@pytest.mark.parametrize("own", ["Lab", "Branch"])
def test_c1236_the_page_reads_every_network_whose_kea_it_is(monkeypatch, own):
    """C1236: `_devices` names each device of every network whose Kea owner is the page's
    own, with its network; a network with a Kea of its own, or whose settings cannot be read,
    is left out; a name two networks share is the page's own network's."""
    from modules import dhcp_page, list_settings
    owners = {"Lab": "Lab", "Branch": "Lab", "Own": "Own"}

    def owner(name):
        if name == "Broken":
            raise list_settings.ListSettingsUnreadable("unreadable")
        return owners[name], ""

    monkeypatch.setattr(list_settings, "kea_owner", owner)
    monkeypatch.setattr("modules.readers.adjacencies.lists", lambda: [
        ("Lab", None, ["edge1", "both"]), ("Branch", None, ["edge2", "both"]),
        ("Own", None, ["edge3"]), ("Broken", None, ["edge4"])])
    assert dhcp_page._devices(own) == {"edge1": "Lab", "edge2": "Branch", "both": own}

def test_reservations_say_what_each_does_now(web):
    """Planted (the lab's Kea had none at the capture): h1's reservation in use; h2's waiting
    for a MAC no client asks with while a client named h2 holds a pool address (board A's
    unmatched h2); one nobody has asked for."""
    leases = {l["address"]: l for l in _value()["families"]["dhcp4"]["leases"]}

    def plant(svc, result):
        conf = result[0]["arguments"]["Dhcp4" if svc == "dhcp4" else "Dhcp6"]
        if svc == "dhcp4":
            conf["subnet4"][0]["reservations"] = [
                {"hw-address": leases["10.10.10.100"]["mac"], "ip-address": "10.10.10.100",
                 "hostname": "h1"},
                {"hw-address": "aa:c1:ab:00:00:99", "ip-address": "10.10.10.150",
                 "hostname": "h9"}]
            conf["subnet4"][1]["reservations"] = [
                {"hw-address": "aa:c1:ab:3e:11:00", "ip-address": "10.10.20.110",
                 "hostname": "h2"}]
        return result
    value = _value(kea=FakeKea(plant=plant))
    value["families"]["dhcp4"]["leases"] = [
        dict(l, hostname="h2") if l["address"] == "10.10.20.101" else l
        for l in value["families"]["dhcp4"]["leases"]]
    _store(value)
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web, "&tab=res")
    assert asked == [], "the page asked Kea as it drew"
    assert "in use by it" in html and "no request yet" in html
    assert ("no client has asked with this MAC; a client named h2 asked as "
            f"{leases['10.10.20.101']['mac']} and was given 10.10.20.101 from the pool") in html
    head = _get(web)
    assert "1 reservation unmatched" in head
    leases_tab = _get(web, "&tab=lea")
    assert "1 from the pool where a reservation exists" in leases_tab
    # C2091: the row that is one is marked too, and only it.
    row = next(r for r in leases_tab.split("<tr") if "10.10.20.101" in r and "<td" in r)
    assert "from the pool where a reservation exists" in row, row
    assert leases_tab.count("from the pool where a reservation exists") == 2


def test_reservations_kea_holds_outside_a_subnet_are_drawn(web):
    """C660: a global reservation drawn and counted, used only where a subnet turns the global
    ones on; a subnet whose reservations Kea ignores says so; a hosts database named."""
    from tests.test_dhcp_reader import plant_elsewhere
    _store(_value(kea=FakeKea(plant=plant_elsewhere)))
    head = _get(web)
    assert "<strong>1</strong> reservation<" in head
    assert "IPv4 (dhcp4) also keeps reservations in a hosts database (postgresql).</strong>" \
           in head and "only the configuration's" in head
    assert "10.10.20.0/24 <span class=\"faint\">in floor-2</span>" in head
    html = _get(web, "&tab=res")
    assert "IPv4, Kea's global level" in html and "no request yet" in html

    def off(svc, result):
        result = plant_elsewhere(svc, result)
        conf = result[0]["arguments"]["Dhcp4" if svc == "dhcp4" else "Dhcp6"]
        if svc == "dhcp4":
            conf["shared-networks"][0]["reservations-global"] = False
            conf["subnet4"][0]["reservations-in-subnet"] = False
            conf["subnet4"][0]["reservations"] = [{"hw-address": "aa:c1:ab:00:00:99",
                                                   "ip-address": "10.10.10.150"}]
        return result
    _store(_value(kea=FakeKea(plant=off)))
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web, "&tab=res")
    assert "Kea does not use it: reservations-global is off in every subnet" in html
    assert "Kea does not use it: reservations-in-subnet is off for this subnet" in html
    assert "2 reservations Kea does not use" in _get(web)
    assert asked == [], "the reservations Kea holds elsewhere were asked of Kea"


def test_exclusions_say_what_kea_cannot_do(web):
    """Board D's tab with nothing recorded: no conflict in the lab (its SVIs sit below the
    pools), nothing excluded, Add an exclusion…, and what Kea cannot do."""
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web, "&tab=exc")
    assert asked == [], "the page asked Kea as it drew"
    assert "Kea has no excluded-address setting" in html and "Nothing is excluded." in html
    assert "None found: no static address committed intent assigns" in html
    assert ">Add an exclusion…</a>" in html


def test_a_family_not_answered_is_drawn_as_last_read_with_its_error(web):
    asked = kea_never_asked(web["monkeypatch"])
    good = _value()
    _store(_value(kea=FakeKea(fail={("dhcp6", "lease6-get-all")}), previous=good))
    kept = _kept(web["path"])
    html = _get(web)
    # Drawn from the reader's stored read, left as it was: Kea is not asked again here.
    assert asked == [] and _kept(web["path"]) == kept
    assert "IPv6 (dhcp6) could not be read:</strong> Kea&#39;s dhcp6 could not be asked " \
           "(lease6-get-all)" in html and "Drawn below as last read" in html
    _store(_value(kea=FakeKea(fail={("dhcp6", "config-get")})))
    html = _get(web)
    assert "Nothing of IPv6 has been read yet" in html
    assert "<strong>3</strong> subnets <span class=\"faint\">(3 IPv4 incl. ZTP, 0 IPv6)" in html


@pytest.mark.parametrize("value,words", [
    (None, "The DHCP server has not been read yet"),
    ({"configured": False}, "Kea is not configured for this network"),
])
def test_each_state_has_its_words(web, value, words):
    _store(value)
    asked = kea_never_asked(web["monkeypatch"])
    assert words in _get(web)
    assert asked == [], "the page asked Kea as it drew"


@pytest.mark.parametrize("tab", ["sub", "lea", "res", "exc"])
def test_the_counts_and_each_tab_are_sections_with_no_box(web, tab):
    """Stage 5 step 6 (the same layout pattern): the counts with their tabs, and each tab's
    table, are sections the stylesheet draws with no box, as the device tabs and SDN's; a
    change's card opened in place keeps its own. Drawing writes nothing."""
    with open(web["path"], "rb") as fh:
        kept = fh.read()
    html = _get(web, f"&tab={tab}")
    drawn = re.findall(r'<section class="card (dh-sum|dh-sec)"( aria-label(?:ledby)?="[^"]+")?',
                       html)
    assert ("dh-sum", ' aria-label="Summary"') in drawn, drawn
    assert any(k == "dh-sec" and a.startswith(" aria-labelledby=") for k, a in drawn), drawn
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "static", "css", "nmas-v2.css"), encoding="utf-8") as fh:
        css = fh.read()
    rule = re.search(r"#dhcp > \.card\.dh-sum, #dhcp > \.card\.dh-sec\[aria-labelledby\] "
                     r"\{([^}]*)\}", css)
    assert rule and "background: none" in rule.group(1) and "border: 0" in rule.group(1)
    with open(web["path"], "rb") as fh:
        assert fh.read() == kept, "drawing it wrote nothing"


@pytest.mark.parametrize("tab,words", [("", "Subnets"), ("sub", "Subnets"), ("lea", "Leases"),
                                       ("res", "Reservations"), ("exc", "Exclusions")])
def test_the_title_names_the_open_view(web, tab, words):
    """Stage 5 step 6, the survey's DHCP views line ("name the open view in the title"): the
    heading names the tab drawn, as SDN's do ("DHCP · Leases"), and a tab pressed redraws it;
    with nothing read there is no view to name. Drawing writes nothing."""
    with open(web["path"], "rb") as fh:
        kept = fh.read()
    html = _get(web, f"&tab={tab}" if tab else "")
    assert re.search(rf"<h1>DHCP · {words} <", html), html[:1500]
    assert re.search(rf'<a class="tab on" [^>]*aria-pressed="true"[^>]*>{words}', html), words
    with open(web["path"], "rb") as fh:
        assert fh.read() == kept, "drawing it wrote nothing"
    _store(None)
    assert re.search(r"<h1>DHCP <", _get(web, f"&tab={tab}" if tab else "")), "no view to name"


def test_with_nothing_to_draw_its_sentence_says_why_under_the_title(web):
    """Stage 5 step 6, the survey's DHCP line ("two banners, no sentence"): never read, or with
    no Kea, the page's answer is one sentence under its title (`doc-summary`), with where to
    set Kea as a link, and no box says it again."""
    path = _store(None)
    html = _get(web)
    said = re.search(r'<p class="doc-summary dh-said" data-said>(.*?)</p>', html, re.S)
    assert said and said.start() > html.index("</h1>"), "the sentence under the title"
    assert said.group(1).startswith("The DHCP server has not been read yet. Mercury reads it "
                                    "every 5 minutes, and this fills itself when it has.")
    assert "notice-warn" not in html and "notice-muted" not in html
    _store({"configured": False})
    with open(path, "rb") as fh:
        kept = fh.read()
    html = _get(web)
    from modules import dhcp_page
    why = dhcp_page.view("Lab", {})["why"]
    said = re.search(r'<p class="doc-summary dh-said" data-said>(.*?)</p>', html, re.S)
    assert said and said.group(1).startswith(f"The DHCP server can't be shown: {why}. Set its "
                                             "Kea in <a href="), said
    assert "data-set-integration>Settings › Lab › Integrations</a>" in said.group(1)
    assert "notice-warn" not in html and "there is no DHCP server to read here" not in html
    with open(path, "rb") as fh:
        assert fh.read() == kept, "drawing it wrote nothing"


def test_an_unreadable_store_draws_nothing(web):
    with open(web["path"], "w", encoding="utf-8") as fh:
        fh.write("{not json")
    html = _get(web)
    assert "What Mercury last read of the DHCP server cannot be read" in html \
        and "<table" not in html
    # The read leaves the torn store as it found it, never rewritten or emptied.
    with open(web["path"], encoding="utf-8") as fh:
        assert fh.read() == "{not json"


# ---- Board B (C529 step 2): a reservation's add, change and remove, in place of the tab.

from tests.test_dhcp_reservations import FakeKea as KeaFiles, kea_dir  # noqa: E402,F401


@pytest.fixture
def board_b(web, kea_dir, monkeypatch):  # noqa: F811 (the fixture imported above)
    """The page with Kea as captured and each subnet's file of Mercury's (the host step run),
    Kea's own check passing, and the record kept here instead of committed."""
    from modules import dhcp_reservations as R
    from modules.nsot import ztp
    kea = KeaFiles(kea_dir["files"])
    monkeypatch.setattr("modules.integrations.kea.KeaIntegration", lambda **kw: kea)
    monkeypatch.setattr(ztp, "_run_kea_test", lambda path, program="kea-dhcp4": (True, "ok"))
    recorded = []
    monkeypatch.setattr(R, "record_commit", lambda list_name, p, actor, reason:
                        recorded.append((p["subject"], actor, reason)) or
                        {"ok": True, "commit": "5e7b21c0"})
    return dict(web, kea=kea, files=kea_dir["files"], recorded=recorded)


ADD = {"list": "Lab", "op": "add", "where": "IPv4:20", "key": "hw-address",
       "identity": "aa:c1:ab:5d:20:9e", "address": "10.10.20.150", "hostname": "h5"}


def _files(web):
    """Every subnet's reservations file of Mercury's, by path, as bytes."""
    return {path: open(path, "rb").read() for path in web["files"].values()}


def _wrote_nothing(web, before):
    """A form or a preview: no file of Kea's written, nothing recorded, and nothing sent to
    Kea but reads (its configuration, its leases)."""
    assert _files(web) == before, "a file of Kea's was written"
    assert web["recorded"] == [], web["recorded"]
    assert [c for c, _svc in web["kea"].sent if not c.endswith("-get") and
            not c.endswith("-get-all")] == [], web["kea"].sent


def _card(web, **args):
    from urllib.parse import urlencode
    return web["client"].get("/v2/dhcp/reservation?" + urlencode(args))


def test_the_tab_offers_add_and_each_row_edit_and_remove(web):
    """Board A's controls: Add a reservation… on the tab; Edit… and Remove… on each row but
    ZTP's (onboarding's) and the global level's (Kea's own file)."""
    from tests.test_dhcp_reader import plant_elsewhere

    def plant(svc, result):
        result = plant_elsewhere(svc, result)
        conf = result[0]["arguments"]["Dhcp4" if svc == "dhcp4" else "Dhcp6"]
        if svc == "dhcp4":
            conf["subnet4"][0]["reservations"] = [{"hw-address": "aa:c1:ab:00:00:99",
                                                   "ip-address": "10.10.10.150", "hostname": "h9"}]
        return result
    _store(_value(kea=FakeKea(plant=plant)))
    asked = kea_never_asked(web["monkeypatch"])
    html = _get(web, "&tab=res")
    assert asked == [], "the page asked Kea as it drew"
    assert ">Add a reservation…</a>" in html and "Kea's file, by hand" in html
    assert html.count(">Edit…</a>") == html.count(">Remove…</a>") == 1
    edit = re.search(r"href=\"([^\"]*op=edit[^\"]*)\"", html).group(1)
    from urllib.parse import parse_qs, urlsplit
    q = {k: v[0] for k, v in parse_qs(urlsplit(edit.replace("&amp;", "&")).query).items()}
    assert q["was"] == "hw-address=aa:c1:ab:00:00:99" and q["subnet"] == "10" and q["family"] == "IPv4"
    assert "/v2/help/dhcp-reservation" in html
    # C1042: the Reservations header is a `space-between` row, and its button and How… were
    # two items of it, so the button sat in the middle. They are one item (`op-act`), so the
    # header holds two: the heading at the left, the actions at the right, as every page's.
    # C4738: that one item is also the card's list head (`how-head`, no style of its own), so
    # its one link stands alone when no button is drawn.
    head = re.search(r'<div class="dh-sec-hd">(.*?)</div>', html, re.S).group(1).strip()
    two = re.fullmatch(r'<h2 id="dh-res-h">Reservations</h2>\s*'
                       r'<span class="op-act(?: how-head)?">(.*)</span>',
                       head, re.S)
    assert two, head
    assert "</span>" not in two.group(1), ("one item: nothing closes before the How… link", head)
    assert ">Add a reservation…</a>" in two.group(1) and "/v2/help/dhcp-reservation" in two.group(1)


def test_the_form_offers_every_subnet_but_ztp_s(board_b):
    before = _files(board_b)
    html = _card(board_b, list="Lab", op="add").get_data(as_text=True)
    _wrote_nothing(board_b, before)
    assert 'id="dh-op"' in html and "Reserve an address" in html
    subnets = re.findall(r'<option value="(IPv[46]:\d+)"', html)
    assert subnets == ["IPv4:10", "IPv4:20", "IPv6:10", "IPv6:20", "IPv6:30"]
    assert "hash" not in re.findall(r'name="(\w+)"', html)


def test_the_preview_draws_the_change_its_checks_and_its_hash(board_b):
    before = _files(board_b)
    html = _card(board_b, **ADD).get_data(as_text=True)
    _wrote_nothing(board_b, before)
    assert "Reserve an address on 10.10.20.0/24" in html
    assert "+ reservation h5: hw-address aa:c1:ab:5d:20:9e, " \
           "address 10.10.20.150" in html
    assert "inside its pool, so no other client may be given it while reserved" in html
    assert "at confirm" in html and re.search(r'name="hash" value="[0-9a-f]{64}"', html)
    assert 'name="reason"' in html and "Reserve 10.10.20.150 for h5" in html


def test_a_refused_preview_names_both_operands_and_offers_no_confirm(board_b):
    html = _card(board_b, **dict(ADD, address="10.10.20.101")).get_data(as_text=True)
    assert "Not reserved: 10.10.20.101 is leased to another client." in html
    # C3290: when the lease ends, by the one clock (the viewer's zone, its UTC on the hover).
    assert re.search(r'until <time class="clock" datetime="\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"'
                     r'[^>]*>[^<]+</time>\. Read just now', html), \
        html[html.find("Not reserved"):][:600]
    assert 'name="hash"' not in html
    # The reservation confirmed anyway: refused, naming the lease, and nothing is written.
    r = board_b["client"].post("/v2/dhcp/reservation?list=Lab", data=dict(
        ADD, address="10.10.20.101", hash="0" * 64, reason="printer"))
    assert r.status_code == 409 and "leased to another client" in r.get_data(as_text=True)
    assert open(board_b["files"][("dhcp4", 20)], encoding="utf-8").read() == "[]\n"


@pytest.mark.real_identity
def test_the_confirm_needs_a_verified_person(board_b):
    p = _card(board_b, **ADD).get_data(as_text=True)
    h = re.search(r'name="hash" value="([0-9a-f]{64})"', p).group(1)
    r = board_b["client"].post("/v2/dhcp/reservation?list=Lab", data=dict(ADD, hash=h, reason="printer"))
    assert r.status_code in (401, 403)
    assert open(board_b["files"][("dhcp4", 20)], encoding="utf-8").read() == "[]\n"


def test_the_confirm_writes_reads_back_and_records_in_place(board_b, monkeypatch):
    import types
    from modules import identity
    who = types.SimpleNamespace(actor="operator@example.invalid", kind="person",
                                peer="192.0.2.5", is_identified=True)
    monkeypatch.setattr(identity, "require", lambda *a, **k: (who, None))
    monkeypatch.setattr(identity, "request_actor", lambda: who.actor)
    p = _card(board_b, **ADD).get_data(as_text=True)
    h = re.search(r'name="hash" value="([0-9a-f]{64})"', p).group(1)
    r = board_b["client"].post("/v2/dhcp/reservation?list=Lab",
                               data=dict(ADD, hash=h, reason="h5 is the printer"))
    html = r.get_data(as_text=True)
    assert r.status_code == 200, html
    assert "h5's reservation added" in html
    assert "exactly the change shown" in html
    # Board E2a: the card names the commit's actor by display name; the commit's own trailer
    # (asserted below, in what was recorded) keeps the identity.
    assert "5e7b21c" in html and "Actor: operator, Source: dhcp" in html
    assert "operator@example.invalid" not in html
    assert board_b["recorded"] == [("dhcp: h5 reserved 10.10.20.150 by MAC aa:c1:ab:5d:20:9e",
                                    "operator@example.invalid", "h5 is the printer")]
    assert json.load(open(board_b["files"][("dhcp4", 20)], encoding="utf-8")) == [
        {"hw-address": "aa:c1:ab:5d:20:9e", "ip-address": "10.10.20.150", "hostname": "h5"}]
    # A second confirm of the same preview: the file moved, so nothing is written again.
    again = board_b["client"].post("/v2/dhcp/reservation?list=Lab",
                                   data=dict(ADD, hash=h, reason="twice")).get_data(as_text=True)
    assert "Nothing was changed" in again



def test_an_add_with_no_pool_says_so_never_the_form_again(web):
    """C1436 (Lab 8 step 5.1): Add a subnet's Preview with a prefix and no pool drew the form
    again, byte for byte, and nothing on the page moved (the browser then got 304s). It now
    answers in the card's refusal, naming the prefix and the missing pool, and plans nothing."""
    from modules import dhcp_subnets as S
    planned = []
    web["monkeypatch"].setattr(S, "plan", lambda *a, **k: planned.append(a) or {"ok": True})
    query = {"list": "Lab", "op": "add", "family": "IPv4", "prefix": "192.0.2.4/30", "ztp": "1",
             "pool": ""}
    html = web["client"].get("/v2/dhcp/subnet", query_string=query,
                             headers={"HX-Request": "true"}).get_data(as_text=True)
    assert "a new subnet needs a pool to hand out, and 192.0.2.4/30 has none" in html
    assert planned == [], "nothing is planned without a pool"
    form = web["client"].get("/v2/dhcp/subnet", query_string={"list": "Lab", "op": "add"},
                             headers={"HX-Request": "true"}).get_data(as_text=True)
    assert html != form, "the answer is not the empty form drawn again"


def test_a_removal_s_failed_release_is_its_own_step_on_the_result(web):
    """C1600: Remove… pressed; the subnet goes and one lease stays in Kea. The stepper draws
    the release as the step that failed, after the five that were done, and the card's first
    words say the subnet is removed."""
    from modules import dhcp_subnets as S
    from modules import preview_confirm
    asked = []
    held = [{"address": "192.0.2.9", "identity": "02:00:00:00:00:09"}]
    web["monkeypatch"].setattr(S, "apply_edit", lambda name, form, h, **kw: asked.append(
        (form.get("op"), h)) or {
        "ok": False, "at": "leases", "outcome": "removed", "commit": "abc", "rolled_back": "",
        "error": "the subnet is removed, and its leases were not all released: planted",
        "released": [], "plan": {"ok": True, "held": held, "op": "remove"}})

    def press():
        return web["client"].post("/v2/dhcp/subnet", data={
            "list": "Lab", "op": "remove", "family": "IPv4", "id": "10", "ack": "1",
            "hash": "h1", "reason": "retired"},
            headers={"HX-Request": "true"}).get_data(as_text=True)
    html = press()
    assert asked == [("remove", "h1")]
    assert "Leases released" in html and "not all released: planted" in html
    assert "The subnet is removed and recorded; not every lease in it is released." in html
    # Every lease released: 20 are named on the result, the rest counted.
    web["monkeypatch"].setattr(S, "apply_edit", lambda *a, **kw: {
        "ok": True, "at": "leases", "outcome": "removed", "commit": "abc", "error": "",
        "released": [f"released 192.0.2.{n}" for n in range(1, 24)],
        "plan": {"ok": True, "held": held, "op": "remove", "subject": "dhcp"}})
    html = press()
    assert "released 192.0.2.1; released 192.0.2.2;" in html
    assert "released 192.0.2.20; and 3 more, each in its record." in html
    assert "192.0.2.21" not in html


def test_c1209_an_edit_that_changes_nothing_is_said_plainly_never_red(board_b):
    """C1209 (the operator, W4): an Edit whose values the reservation already holds was drawn
    as a red refusal, "Not reserved". Nothing to change is its own state: the plan says so
    (`unchanged`), and the card draws it plainly, no danger class and no alert, with no
    confirm offered."""
    from urllib.parse import urlencode

    import app as A
    from modules import dhcp_reservations as R
    from routes import dhcp_v2
    from tests.test_dhcp_reservations import TestEditAndRemove, _with

    h2 = TestEditAndRemove.H2
    _with(board_b, "IPv4", 20, [h2])
    q = {"list": "Lab", "op": "edit", "family": "IPv4", "subnet": "20", "key": "hw-address",
         "identity": h2["hw-address"], "address": h2["ip-address"], "hostname": "h2",
         "was": f"hw-address={h2['hw-address']}"}
    p = R.plan("Lab", q, kea=board_b["kea"])
    assert not p["ok"] and p["unchanged"] is True, p["refused"]
    assert p["refused"] == "Nothing to change: the reservation already holds these values"
    with A.app.test_request_context("/v2/dhcp/reservation?" + urlencode(q),
                                    headers={"HX-Request": "true"}):
        got = dhcp_v2.reservation_preview()
    html = (got[0] if isinstance(got, tuple) else got).get_data(as_text=True)
    card = re.search(r'<section class="op-card[^"]*" id="dh-op"', html).group(0)
    assert "op-danger" not in card, card
    assert "<h3>Nothing to change</h3>" in html and "Not reserved" not in html
    assert "the reservation already holds these values." in html
    assert 'name="hash"' not in html, "nothing to confirm"


def test_c1209_an_edit_says_the_dns_and_options_it_keeps(board_b):
    """C1209's last part (the operator, W4: "Edit shows DNS blank though Kea holds it"): the
    form edits the identity, the address and the hostname; what the reservation holds beyond
    them (its DNS servers, other options, classes) is kept as it is, and the preview says so
    under Not done, never leaving it unsaid. IPv6's resolver option is named the same way."""
    from urllib.parse import urlencode

    import app as A
    from modules import dhcp_reservations as R
    from routes import dhcp_v2
    from tests.test_dhcp_reservations import TestEditAndRemove, _with

    h2 = dict(TestEditAndRemove.H2, **{
        "option-data": [{"name": "domain-name-servers", "data": "192.0.2.53, 192.0.2.54"},
                        {"name": "domain-name", "data": "lab.example"}],
        "client-classes": ["printers"]})
    _with(board_b, "IPv4", 20, [h2])
    q = {"list": "Lab", "op": "edit", "family": "IPv4", "subnet": "20", "key": "hw-address",
         "identity": h2["hw-address"], "address": h2["ip-address"], "hostname": "h2b",
         "was": f"hw-address={h2['hw-address']}"}
    p = R.plan("Lab", q, kea=board_b["kea"])
    assert p["ok"], p.get("refused")
    kept = [n for n in p["not_done"] if n.startswith("Kept as the reservation holds them")]
    assert kept == ["Kept as the reservation holds them (this form does not change them): "
                    "DNS servers 192.0.2.53, 192.0.2.54; option domain-name lab.example; "
                    "classes printers"], p["not_done"]
    assert p["after"]["option-data"] == h2["option-data"]
    with A.app.test_request_context("/v2/dhcp/reservation?" + urlencode(q),
                                    headers={"HX-Request": "true"}):
        got = dhcp_v2.reservation_preview()
    html = (got[0] if isinstance(got, tuple) else got).get_data(as_text=True)
    assert "DNS servers 192.0.2.53, 192.0.2.54" in html
    assert R.kept_words({"duid": "00:01", "ip-addresses": ["2001:db8::101"],
                         "option-data": [{"name": "dns-servers", "data": "2001:db8::53"}]}) == \
        ["DNS servers 2001:db8::53"]
    assert R.kept_words({"hw-address": "aa:bb:cc:dd:ee:ff", "ip-address": "192.0.2.9"}) == []
