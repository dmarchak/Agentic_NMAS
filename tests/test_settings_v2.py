"""Settings per network on v2 (P.8 step 7; boards A to J, approved 2026-10-05), through the
real app, routes, templates and resolver, on a temporary store with four networks: Default
(Grafana and Loki set), Branch (its own Grafana), Lab-3 (inheriting everything) and Remote
(standalone: its Prometheus its own, Loki chosen to inherit, Grafana not configured).

- The page: under the strict policy, from the sidebar; each card's state, every field with
  where it came from, a secret never drawn; the mode banner; the scope bar's picker leading
  with the standalone networks; Default's cards counting only who chose to inherit.
- A group's switch: the preview in place of the card (today and after, a secret as set),
  the confirm bound to it, the card again with its result, recorded with the person; a
  confirm whose settings moved is refused naming both values; "its own" takes its values
  in the card (a secret encrypted, an emptied field cleared); not applicable needs a reason.
- The mode's switch (J1): the preview names exactly the groups that become not configured,
  the confirm switches and records.
- A viewer who may not confirm gets no confirm; a list nobody has is refused.
"""

import json
import re

import pytest

from modules import list_settings as L


@pytest.fixture
def networks(tmp_path, monkeypatch):
    from modules import config, device
    from modules.secrets_store import encrypt_value

    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "LISTS_DIR", str(tmp_path / "lists"))
    settings = tmp_path / "user_settings.json"
    settings.write_text(json.dumps({"grafana_url": "http://192.0.2.10:3000",
                                    "grafana_token": encrypt_value("default-token-xyz"),
                                    "loki_url": "http://192.0.2.10:3100"}), encoding="utf-8")
    monkeypatch.setattr(config, "USER_SETTINGS_FILE", str(settings))
    registry = tmp_path / "device_lists.json"
    registry.write_text(json.dumps({"current_list": "Default", "lists": {
        "Default": "default", "Branch": "branch", "Lab-3": "lab_3", "Remote": "remote"}}),
        encoding="utf-8")
    monkeypatch.setattr(device, "DEVICE_LISTS_CONFIG", str(registry))
    # Both homes of the registry's path (C2571): `listref.active()` reads config's.
    monkeypatch.setattr(config, "DEVICE_LISTS_CONFIG", str(registry))
    for slug in ("default", "branch", "lab_3", "remote"):
        (tmp_path / "lists" / slug).mkdir(parents=True, exist_ok=True)
    assert L.write("Branch", {"grafana_url": "http://192.0.2.60:3000",
                              "grafana_token": "branch-token-xyz"})["ok"]
    (tmp_path / "lists" / "remote" / "settings.json").write_text(json.dumps({
        "values": {"prometheus_url": "http://192.0.2.70:9090"}, "not_applicable": {},
        "mode": "standalone", "groups": {"loki": "inherit"}}), encoding="utf-8")
    import app as A
    return {"client": A.app.test_client(), "dir": tmp_path}


def _get(n, path):
    r = n["client"].get(path)
    return r, r.get_data(as_text=True)


def _stored():
    """Every settings file of the temporary store, by path, as bytes: drawing Settings or
    testing a connection writes none (the Grafana Test's own check, at every page)."""
    from pathlib import Path

    from modules import config
    return {str(p): p.read_bytes() for p in sorted(Path(config.DATA_DIR).rglob("*settings*"))
            if p.is_file()}


def _card(html, group):
    m = re.search(rf'<section class="card set-card[^"]*" id="card-{group}".*?</section>', html, re.S)
    assert m, f"no card for {group}"
    return m.group(0)


def _form(html):
    """The preview's hidden fields and inputs, as the browser would send them."""
    fields = dict(re.findall(r'<input type="hidden" name="([a-z_]+)" value="([^"]*)"', html))
    fields.update(re.findall(r"<input type=\"hidden\" name=\"(seen)\" value='([^']*)'", html))
    return {k: v.replace("&#34;", '"').replace("&quot;", '"').replace("&#39;", "'")
            for k, v in fields.items()}




class TestThePage:
    def test_it_draws_under_the_strict_policy_from_the_sidebar(self, networks):
        from modules import csp

        kept = _stored()
        r, html = _get(networks, "/v2/settings")
        assert _stored() == kept, "drawing it wrote a setting"
        # The heading names the network and the menu's item (the UX fork's step 11a).
        assert r.status_code == 200 and "<h1>Default · Integrations" in html, \
            "opens on the active list"
        r, html = _get(networks, "/v2/settings/network/Branch")
        assert r.status_code == 200 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        # The page's network is the one its path names (W2's A1, routes/page_network).
        assert re.search(r'class="nav-item nav-sub active" href="/v2/settings\?list=Branch"', html)
        assert 'data-manual="settings"' in html

    def test_each_card_says_where_its_values_come_from_and_never_a_secret(self, networks):
        kept = _stored()
        _r, html = _get(networks, "/v2/settings/network/Branch")
        assert _stored() == kept, "drawing it wrote a setting"
        grafana = _card(html, "grafana")
        assert "its own" in grafana and "http://192.0.2.60:3000" in grafana
        loki = _card(html, "loki")
        assert "inherited from Default" in loki and "http://192.0.2.10:3100" in loki
        assert "A change in Default changes Branch" in loki
        assert "branch-token-xyz" not in html and "default-token-xyz" not in html
        # Branch's own Grafana is set here, so its card takes its fields (board A): the token
        # is drawn only as set, behind Replace…, never its value.
        token = re.search(r'<label for="f-grafana-grafana_token">Token</label>\s*<div>(.*?)</div>',
                          grafana, re.S).group(1)
        assert "Replace…" in token and "set: leave empty to keep it" in token
        assert 'type="password" value=""' in token

    def test_a_standalone_networks_page_says_so(self, networks):
        kept = _stored()
        _r, html = _get(networks, "/v2/settings/network/Remote")
        assert _stored() == kept, "drawing it wrote a setting"
        assert "Remote is standalone: it takes nothing from Default." in html
        grafana = _card(html, "grafana")
        assert "not configured for this network" in grafana
        assert "nothing comes from Default" in grafana
        assert "http://192.0.2.10:3000" not in grafana, "Default's Grafana drawn on a standalone"
        assert "inherited from Default" in _card(html, "loki"), "a group's own choice stands"
        assert "Change to inheriting from Default…" in html

    def test_the_picker_leads_with_the_standalone_networks(self, networks):
        kept = _stored()
        _r, html = _get(networks, "/v2/settings/network/Lab-3")
        assert _stored() == kept, "drawing it wrote a setting"
        menu = html[html.index('class="scope-menu"'):]
        assert menu.index("Standalone · 1") < menu.index("Inherit, with their own values · 1") \
            < menu.index("Inherit everything from Default · 1")
        assert "Remote" in menu[:menu.index("Inherit, with")]
        assert "own: Prometheus" in menu and "not configured: " in menu

    def test_defaults_cards_count_only_who_chose_to_inherit(self, networks):
        kept = _stored()
        _r, html = _get(networks, "/v2/settings/network/Default")
        assert _stored() == kept, "drawing it wrote a setting"
        grafana = _card(html, "grafana")
        assert "inherited by 1" in grafana            # Lab-3 only
        assert "own Grafana in 1" in grafana          # Branch
        assert "not configured in 1" in grafana       # Remote, standalone
        loki = _card(html, "loki")
        assert "inherited by 3" in loki               # Branch, Lab-3 and Remote's own choice
        assert "(standalone)" in loki

    def test_a_list_nobody_has_is_refused(self, networks):
        lists = sorted(p.name for p in (networks["dir"] / "lists").iterdir())
        r, _html = _get(networks, "/v2/settings/network/Nope")
        assert r.status_code == 404
        # A read creates no list: the lists folder holds what it held.
        assert sorted(p.name for p in (networks["dir"] / "lists").iterdir()) == lists


def _sentence(html):
    m = re.search(r'<p class="doc-summary"><strong>(.*?)</strong>(.*?)</p>', html, re.S)
    return (m.group(1), m.group(2).strip()) if m else None


def _badges(html):
    """Each group's card and the words of its state chip, as the page draws them: an
    Integrations card's line says them beside its name (`set-from`, the UX fork's step 11b),
    its chip saying whether the integration works."""
    return dict(re.findall(r'id="h-(\w+)">[^<]*</h2><span class="(?:badge badge-\w+|set-from)">'
                           r'([^<]*)<', html))


class TestTheLabels:
    def test_c1051_a_label_writes_abbreviations_and_names_as_people_do(self):
        """The operator's W2 screenshot: "Reads answer cap kib", "Netbox excluded VRFs"."""
        from modules import settings_page as P
        from modules import settings_schema as S
        assert P.field_label("reads_answer_cap_kib") == "Reads answer cap KiB"
        assert P.field_label("netbox_excluded_vrfs") == "NetBox excluded VRFs"
        assert P.field_label("ai_cap_usd_per_day") == "AI cap USD per day"
        assert P.field_label("cf_access_jwks_ttl") == "Cloudflare access JWKS TTL"
        # No label of a declared setting keeps a lower-case abbreviation or name it holds.
        low = {"kib", "netbox", "ai", "usd", "sdn", "api", "promql", "cpu", "cf", "jwks", "ttl",
               "smtp", "tftp", "yang", "vmids", "wf", "dhcp6", "github", "netflow"}
        assert len(S.DEFAULTS) >= 200, len(S.DEFAULTS)
        bad = {k: P.field_label(k) for k in S.DEFAULTS
               if any(w.lower() in low and w in (w.lower(), w.capitalize())
                      for w in P.field_label(k).split())}
        assert bad == {}, bad


class TestTheDocument:
    """A network's Settings as one document (the operator's GUI pick, 2026-11-25: C; Stage 5
    step 2): its sentence from the cards drawn under it, a group that runs on built-in values
    never counted as missing, and the outline of the tab's sections, each linking one."""

    def test_the_sentence_leads_with_what_nothing_sets_and_follows_a_switch(self, networks):
        """Before and after a person's switch of Branch's Grafana back to inheriting: the
        sentence counts what the cards say, the groups nothing sets first."""
        _r, html = _get(networks, "/v2/settings/network/Branch?tab=integrations")
        chips = _badges(html)
        assert len(chips) == 7, chips
        assert len([g for g, w in chips.items() if w == L.UNSET_EVERYWHERE]) == 5, chips
        assert _sentence(html) == (
            "5 groups are set nowhere, here or in Default: Grafana dashboards, Prometheus, Kea "
            "and 2 more.", "Branch sets 1 group itself (Grafana) and takes 1 group from Default.")
        _r, prev = _get(networks, "/v2/settings/network/Branch/group/grafana/switch?to=inherit")
        out = networks["client"].post("/v2/settings/network/Branch/group/grafana/switch",
                                      data=_form(prev))
        assert out.status_code == 200
        assert L.resolve("Branch", "grafana_url") == ("http://192.0.2.10:3000", L.INHERITED)
        _r, html = _get(networks, "/v2/settings/network/Branch?tab=integrations")
        assert _badges(html)["grafana"] == L.INHERITED
        assert _sentence(html) == (
            "5 groups are set nowhere, here or in Default: Grafana dashboards, Prometheus, Kea "
            "and 2 more.", "Branch takes 2 groups from Default.")

    def test_a_group_with_built_in_values_is_never_drawn_as_missing(self, networks):
        """The Network tab's groups (deploy workers, retentions) each have a built-in value for
        every key: set nowhere, they run on those, so the sentence says so and names nothing as
        set nowhere, though each card's chip says where (or that nowhere) it is set."""
        from modules import settings_page
        from modules.settings_schema import DEFAULTS
        from modules.settings_scope import group_keys
        for net in ("Branch", "Remote", "Default"):
            _r, html = _get(networks, f"/v2/settings/network/{net}?tab=network")
            chips = _badges(html)
            assert len(chips) >= 10, chips                                # 14 on 2026-11-25
            assert all(DEFAULTS.get(k) not in (None, "") for g in chips for k in group_keys(g))
            assert _sentence(html) == (f"{len(chips)} groups run on their built-in values.", ""), \
                net
            # C4264: each chip says so in the neutral kind, never warn, the outline the same.
            assert set(chips.values()) == {settings_page.BUILTIN_WORDS}, (net, chips)
            assert 'badge-muted">built-in values<' in html and 'badge-warn' not in \
                html[html.index('id="tab-body"'):html.index('id="network-source"')], net
        # And a group with a key that has none is never counted as running on built-ins: its
        # chip keeps the warn kind of a group with nothing to run on.
        assert not settings_page.runs_on_builtin("grafana")
        assert settings_page.runs_on_builtin("deploy_max_workers")
        _r, html = _get(networks, "/v2/settings/network/Branch?tab=integrations")
        assert _badges(html)["kea"] == L.UNSET_EVERYWHERE
        # Its warn chip is its answer on the Integrations tab (the UX fork's step 11b).
        assert '<span class="badge badge-warn">Not set up</span>' in _card(html, "kea")
        # C4265: a standalone network's group it does not set runs on the built-in values when
        # every key has one (`list_settings.value` reads them), so its card draws them with
        # their source, never "nothing of it is read"; Kea, with nothing to run on, still says so.
        assert L.value("Remote", "deploy_max_workers") == DEFAULTS["deploy_max_workers"]
        _r, html = _get(networks, "/v2/settings/network/Remote?tab=network")
        workers = _card(html, "deploy_max_workers")
        assert "nothing of it is read" not in workers
        assert (f'<span class="mono">{DEFAULTS["deploy_max_workers"]}</span> <span '
                'class="set-origin">built-in default: Remote is standalone and sets none</span>'
                ) in workers
        _r, html = _get(networks, "/v2/settings/network/Remote?tab=integrations")
        assert "nothing of it is read for Remote" in _card(html, "kea")

    def test_defaults_sentence_says_what_it_leaves_unset_and_follows_a_save(self, networks):
        _r, html = _get(networks, "/v2/settings/network/Default?tab=integrations")
        chips = _badges(html)
        assert sorted(g for g, w in chips.items() if w == L.SET_HERE) == ["grafana", "loki"]
        assert _sentence(html) == ("5 groups unset: Grafana dashboards, Prometheus, Kea and 2 more.",
                                   "2 groups are set here, read by every network that inherits.")
        r, _saved = _save(networks, "Default", "kea", {"kea_url": "http://192.0.2.12:8000"})
        assert r.status_code == 200
        _r, html = _get(networks, "/v2/settings/network/Default?tab=integrations")
        assert _badges(html)["kea"] == L.SET_HERE
        assert _sentence(html) == ("4 groups unset: Grafana dashboards, Prometheus, Monitoring "
                                   "profile and S3 archive.",
                                   "3 groups are set here, read by every network that inherits.")

    def test_the_outline_links_every_section_the_tab_draws_and_follows_a_switch(self, networks):
        def outline(net, tab):
            _r, html = _get(networks, f"/v2/settings/network/{net}?tab={tab}")
            nav = re.search(r'<nav class="doc-outline" aria-label="On this tab">(.*?)</nav>',
                            html, re.S)
            assert nav, (net, tab)
            got = re.findall(r'<a href="#([\w-]+)">[^<]*(?:<span class="doc-outline-st">'
                             r'([^<]*)</span>)?</a>', nav.group(1))
            for key, _st in got:
                assert re.search(rf'<section class="[^"]*" id="{key}"', html), (net, tab, key)
            return html, got
        for net, tab, extra in (("Branch", "integrations", ["sdn-card"]),
                                ("Branch", "network", ["network-source", "code-repo-card",
                                                       "ai-classes", "network-delete"]),
                                ("Default", "network", ["network-source", "code-repo-card",
                                                        "ai-classes"])):
            html, got = outline(net, tab)
            assert [k for k, _s in got] == [f"card-{g}" for g in _badges(html)] + extra, \
                (net, tab, got)
        _html, got = outline("Branch", "integrations")
        assert dict(got)["card-grafana"] == "its own"
        _r, prev = _get(networks, "/v2/settings/network/Branch/group/grafana/switch?to=inherit")
        assert networks["client"].post("/v2/settings/network/Branch/group/grafana/switch",
                                       data=_form(prev)).status_code == 200
        _html, got = outline("Branch", "integrations")
        assert dict(got)["card-grafana"] == L.INHERITED

    def test_an_on_off_setting_is_a_toggle_that_saves_its_side(self, networks):
        """C's toggle (slice 4): an on/off setting is On and Off side by side, the stored side
        checked; saving Off through the card writes it and draws Off checked."""
        from modules.settings_schema import get_setting

        def sides(html):
            card = _card(html, "ai_topology_class")
            got = re.findall(r'<input (?:id="[^"]*" )?type="radio" name="ai_topology_class" '
                             r'value="(on|off)"( checked)?>', card)
            return {v: bool(c) for v, c in got}
        _r, html = _get(networks, "/v2/settings/network/Default?tab=network")
        assert get_setting("ai_topology_class") is True
        assert sides(html) == {"on": True, "off": False}
        assert 'role="radiogroup" aria-label="AI topology class"' in _card(html, "ai_topology_class")
        r, _saved = _save(networks, "Default", "ai_topology_class", {"ai_topology_class": "off"})
        assert r.status_code == 200 and get_setting("ai_topology_class") is False
        _r, html = _get(networks, "/v2/settings/network/Default?tab=network")
        assert sides(html) == {"on": False, "off": True}

    def test_a_tab_with_no_cards_has_no_sentence_and_no_outline(self, networks):
        """Self-healing draws its own template, no group card: nothing to count or to list."""
        from modules import settings_page
        v = settings_page.network_view("Branch", "heal")
        assert v["cards"] == [] and settings_page.sentence(v) == {}
        assert settings_page.outline(v, {"sdn": True, "source": True}) == []
        assert settings_page.sentence(dict(settings_page.network_view("Branch"),
                                           error="unreadable")) == {}


class TestTheGroupSwitch:
    def test_c859_every_switch_link_drawn_answers_its_preview_on_a_plain_get(self, networks):
        """C859: a page crawl read 409 from these links. Every switch link each network's tabs
        draw, followed as a person's plain GET (no htmx), answers its preview, never a
        refusal; only a group or choice no card offers is refused, naming it."""
        import html as H

        before = {net: L.load(net) for net in ("Default", "Branch", "Lab-3", "Remote")}
        links = set()
        for net in ("Default", "Branch", "Lab-3", "Remote"):
            for tab in ("network", "integrations"):
                _r, page = _get(networks, f"/v2/settings/network/{net}?tab={tab}")
                links |= {H.unescape(h) for h in re.findall(
                    r'href="(/v2/settings/network/[^"]+/group/[^"/]+/switch\?[^"]*)"', page)}
        assert len(links) >= 8, f"floor: the cards draw their switch links: {sorted(links)}"
        answered = {link: networks["client"].get(link).status_code for link in sorted(links)}
        assert set(answered.values()) == {200}, answered
        r, refused = _get(networks, "/v2/settings/network/Branch/group/grafana/switch")
        assert r.status_code == 409 and "'' is not a choice" in H.unescape(refused), refused
        # A preview is a read: no network's settings moved under any of these GETs.
        assert {net: L.load(net) for net in before} == before

    def test_back_to_inheriting_previews_confirms_and_records(self, networks):
        r, prev = _get(networks, "/v2/settings/network/Branch/group/grafana/switch?to=inherit")
        assert r.status_code == 200 and 'id="card-grafana"' in prev
        assert "It would pick up" in prev and "http://192.0.2.10:3000" in prev
        assert "default-token-xyz" not in prev and "branch-token-xyz" not in prev
        assert "Inherit Default's Grafana for Branch and remove its own 2" in prev
        # C2820's survey, item 25: each row names its field as the card labels it, the key on
        # hover, never the key as the text.
        assert '<td><span title="grafana_url">URL</span>' in prev, prev
        assert "<td>grafana_url" not in prev
        out = networks["client"].post("/v2/settings/network/Branch/group/grafana/switch",
                                      data=_form(prev))
        html = out.get_data(as_text=True)
        assert out.status_code == 200 and "inherits from Default" in html
        # Board E2a: the person is drawn by display name, the part before the "@".
        assert "by test-person" in html and "test-person@example.invalid" not in html
        assert L.resolve("Branch", "grafana_url") == ("http://192.0.2.10:3000", L.INHERITED)
        rec = L.changes("Branch")["rows"][0]
        assert rec["kind"] == "group" and rec["actor_verified"] == "access"

    def test_a_confirm_whose_settings_moved_is_refused_naming_both(self, networks):
        _r, prev = _get(networks, "/v2/settings/network/Lab-3/group/grafana/switch?to=own")
        L.write("Default", {"grafana_url": "http://192.0.2.99:3000"})
        before = L.load("Lab-3")
        out = networks["client"].post("/v2/settings/network/Lab-3/group/grafana/switch",
                                      data=_form(prev))
        html = out.get_data(as_text=True)
        assert out.status_code == 409 and "Nothing was saved" in html
        assert L.load("Lab-3") == before, "C2363: the refusal saved something"
        assert "http://192.0.2.10:3000" in html and "http://192.0.2.99:3000" in html

    def test_its_own_takes_values_in_the_card_and_an_empty_field_clears(self, networks):
        _r, prev = _get(networks, "/v2/settings/network/Branch/group/grafana/switch?to=own")
        assert 'type="password"' in prev and "branch-token-xyz" not in prev
        assert "set: leave empty to keep it" in prev
        form = _form(prev)
        form.update({"grafana_url": "http://192.0.2.61:3000", "grafana_token": "",
                     "grafana_token_expires": "", "grafana_verify_tls": "off"})
        out = networks["client"].post("/v2/settings/network/Branch/group/grafana/switch",
                                      data=form)
        assert out.status_code == 200, out.get_data(as_text=True)
        assert L.resolve("Branch", "grafana_url")[0] == "http://192.0.2.61:3000"
        assert L.resolve("Branch", "grafana_verify_tls") == (False, L.SET_HERE)
        assert L.secret("Branch", "grafana_token") == "branch-token-xyz", "an empty secret kept"

    def test_not_applicable_needs_a_reason(self, networks):
        _r, prev = _get(networks, "/v2/settings/network/Lab-3/group/kea/switch?to=not_applicable")
        assert 'name="reason"' in prev
        form = _form(prev)
        out = networks["client"].post("/v2/settings/network/Lab-3/group/kea/switch",
                                      data=dict(form, reason=""))
        assert out.status_code == 409 and "reason" in out.get_data(as_text=True)
        out = networks["client"].post("/v2/settings/network/Lab-3/group/kea/switch",
                                      data=dict(form, reason="addresses come from the ISP here"))
        assert out.status_code == 200
        assert L.resolve("Lab-3", "kea_url") == (None, L.NOT_APPLICABLE)

    def test_c1860_the_reason_box_comes_with_its_confirm_and_never_alone(self, networks):
        """C1860: the card that takes the reason offers the confirm, its reason check drawn
        as at confirm (not a failure); where nothing can be confirmed no lone reason box is
        drawn, so Enter in it cannot post a switch the card does not offer."""
        url = "/v2/settings/network/Lab-3/group/kea/switch"
        _r, prev = _get(networks, url + "?to=not_applicable")
        box = re.search(r'<input class="set-reason" name="reason"[^>]*>', prev)
        assert box and "required" in box.group(0)
        assert prev.count('type="submit"') == 1 and "op-confirm" in prev
        assert "a stated reason: typed in this card, checked when you confirm" in prev
        assert "Not available" not in prev
        out = networks["client"].post(url, data=dict(_form(prev), reason="the ISP's DHCP "
                                                                         "serves this site"))
        assert out.status_code == 200, out.get_data(as_text=True)
        assert L.resolve("Lab-3", "kea_url") == (None, L.NOT_APPLICABLE)
        # Already not applicable: the switch is refused at preview, so no box and no button.
        _r, again = _get(networks, url + "?to=not_applicable")
        assert "Not available" in again and "nothing would change" in again
        assert 'name="reason"' not in again and 'type="submit"' not in again

    def test_a_viewer_who_may_not_confirm_gets_no_confirm(self, networks, monkeypatch):
        from modules import identity

        _r, as_person = _get(networks,
                             "/v2/settings/network/Branch/group/grafana/switch?to=inherit")
        before = L.resolve("Branch", "grafana_url")
        monkeypatch.setattr(identity, "identify",
                            lambda r: identity.Identity(peer="198.51.100.7"))
        _r, prev = _get(networks, "/v2/settings/network/Branch/group/grafana/switch?to=inherit")
        assert "op-confirm" not in prev and "You may not confirm" in prev
        # The switch a person's preview carries, posted by this viewer: refused, nothing moves.
        r = networks["client"].post("/v2/settings/network/Branch/group/grafana/switch",
                                    data=_form(as_person))
        assert r.status_code in (401, 403), (r.status_code, r.get_data(as_text=True)[:300])
        assert L.resolve("Branch", "grafana_url") == before


class TestTheModeSwitch:
    def test_standalone_names_what_becomes_unconfigured_and_switches(self, networks):
        _r, prev = _get(networks, "/v2/settings/network/Lab-3/mode?to=standalone")
        assert "Make Lab-3 standalone" in prev
        assert "Grafana and Loki are inherited from Default today" in prev
        assert "2 groups become not configured" in prev
        out = networks["client"].post("/v2/settings/network/Lab-3/mode", data=_form(prev))
        html = out.get_data(as_text=True)
        assert out.status_code == 200 and "Lab-3 is standalone" in html
        assert L.mode("Lab-3") == L.STANDALONE
        assert L.changes("Lab-3")["rows"][0]["kind"] == "mode"

    def test_the_default_network_has_no_mode(self, networks):
        r, html = _get(networks, "/v2/settings/network/Default/mode?to=standalone")
        assert r.status_code == 409 and "base layer" in html
        # Refused: Default holds no network settings file, so no mode was written anywhere.
        assert not (networks["dir"] / "lists" / "default" / "settings.json").exists()


def loaded_of(html) -> str:
    """What a card's form drew (its hidden ``loaded``, R17), as the browser sends it: "{}"
    when the page drew no form (a refusal)."""
    import html as html_mod
    m = re.search(r"""<input type="hidden" name="loaded" value='([^']*)'>""", html)
    return html_mod.unescape(m.group(1)) if m else "{}"


def _save(n, list_name, group, data):
    """A card's Save as its page sends it: the fields, and what the card drew."""
    import html as html_mod
    _r, card = _get(n, f"/v2/settings/network/{list_name}/group/{group}")
    r = n["client"].post(f"/v2/settings/network/{list_name}/group/{group}/save",
                         data=dict(data, loaded=loaded_of(card)))
    return r, html_mod.unescape(r.get_data(as_text=True))


class TestSaveAndTest:
    """Boards A and D (approved 2026-10-05): a card set here, Default's included, takes its
    fields in place, with Save and Test (the operator's decision, 2026-10-08: a cutover gap
    built before the MinIO walk)."""

    def test_defaults_card_takes_its_fields_with_save_and_test(self, networks):
        kept = _stored()
        _r, html = _get(networks, "/v2/settings/network/Default")
        assert _stored() == kept, "drawing it wrote a setting"
        grafana = _card(html, "grafana")
        assert 'name="grafana_url"' in grafana and 'value="http://192.0.2.10:3000"' in grafana
        assert ">Save</span>" in grafana and ">Test</span>" in grafana
        assert "default-token-xyz" not in grafana and "Replace…" in grafana
        assert "Every network that inherits Grafana reads what is saved here." in grafana

    def test_saving_default_writes_it_records_the_keys_and_never_the_values(self, networks):
        from modules.settings_schema import get_setting
        r, html = _save(networks, "Default", "grafana",
                        {"grafana_url": "http://192.0.2.11:3000", "grafana_token": ""})
        assert r.status_code == 200
        # C2820's survey, item 25: the field as its card labels it, its key on hover.
        assert "Grafana saved" in html and '1 field (<span title="grafana_url">URL</span>)' in html, html
        assert "every network that inherits Grafana reads the new values" in html
        assert get_setting("grafana_url") == "http://192.0.2.11:3000"
        from modules.secrets_store import get_secret
        assert get_secret("grafana_token") == "default-token-xyz", "an empty secret keeps it"
        rec = L.changes("Default")["rows"][0]
        assert rec["kind"] == "values" and rec["written"] == ["grafana_url"]
        assert "192.0.2.11" not in json.dumps(rec), "the record names keys, never values"
        assert L.resolve("Lab-3", "grafana_url")[0] == "http://192.0.2.11:3000", "inherited"

    def test_a_new_secret_replaces_the_stored_one_and_is_never_drawn(self, networks):
        from modules.secrets_store import get_secret
        _r, html = _save(networks, "Default", "grafana", {"grafana_token": "new-token-abc"})
        assert get_secret("grafana_token") == "new-token-abc"
        assert "new-token-abc" not in html
        assert '1 field (<span title="grafana_token">Token</span>)' in html, html

    def test_a_networks_own_group_saves_its_own_and_default_is_untouched(self, networks):
        from modules.settings_schema import get_setting
        _r, html = _save(networks, "Branch", "grafana", {"grafana_url": "http://192.0.2.61:3000"})
        assert "Grafana saved" in html
        assert L.resolve("Branch", "grafana_url") == ("http://192.0.2.61:3000", L.SET_HERE)
        assert get_setting("grafana_url") == "http://192.0.2.10:3000"

    def test_an_inherited_group_is_refused_naming_its_state(self, networks):
        r, html = _save(networks, "Branch", "loki", {"loki_url": "http://192.0.2.62:3100"})
        assert r.status_code == 409
        assert "Loki is not Branch's own (it is inherit from Default)" in html
        assert L.resolve("Branch", "loki_url")[1] == L.INHERITED

    def test_an_installation_group_sent_to_a_network_route_is_refused_and_records_nothing(
            self, networks):
        """C615 (2026-10-09): no card draws an installation group on a network page, so only a
        hand-made request sends one. Its plain keys were refused by `write`, but an
        installation SECRET sent alone to Default's route was stored and recorded in Default's
        record, never the installation's. Refused now, by the group, for Default and a network
        alike, before anything is written."""
        from modules.secrets_store import get_secret, is_set
        from modules.settings_schema import get_setting
        before = {n: len(L.changes(n)["rows"]) for n in ("Default", "Branch")}
        token = get_secret("netbox_token")
        answers = []
        for list_name in ("Default", "Branch"):
            for group, data in (("records_db", {"records_db_password": "x" * 24}),
                                ("netbox_connection", {"netbox_token": "t" * 40}),
                                ("netbox_connection", {"netbox_url": "https://192.0.2.99"})):
                r, html = _save(networks, list_name, group, data)
                answers.append((list_name, group, r.status_code,
                                "the installation's" in html and "Settings › Installation" in html))
        # What was written first: before the fix the drawer answered 404 AFTER the secret was
        # stored and recorded in Default's record.
        assert not is_set("records_db_password") and get_secret("netbox_token") == token
        assert get_setting("netbox_url") != "https://192.0.2.99"
        assert {n: len(L.changes(n)["rows"]) for n in ("Default", "Branch")} == before
        assert all(code == 409 and said for _l, _g, code, said in answers), answers

    def test_a_field_of_another_group_is_ignored_and_nothing_changed_is_said(self, networks):
        _r, html = _save(networks, "Default", "grafana",
                         {"grafana_url": "http://192.0.2.10:3000", "loki_url": "x"})
        assert "Nothing changed" in html
        assert L.resolve("Default", "loki_url")[0] == "http://192.0.2.10:3100"

    def test_test_draws_the_integrations_answer_in_the_card(self, networks, monkeypatch):
        from modules.integrations.grafana import GrafanaIntegration
        tested = []
        monkeypatch.setattr(GrafanaIntegration, "test_connection",
                            lambda self: tested.append(self) or {"ok": False,
                                                                 "error": "HTTP 401 from Grafana"})
        stored = (networks["dir"] / "user_settings.json").read_bytes()
        r = networks["client"].post("/v2/settings/network/Default/group/grafana/test")
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "Test: failed." in html and "HTTP 401 from Grafana" in html
        # One press, one test of Grafana; a Test saves nothing.
        assert len(tested) == 1
        assert (networks["dir"] / "user_settings.json").read_bytes() == stored

    def test_the_s3_archives_test_draws_its_four_steps(self, networks, monkeypatch):
        from modules.integrations.s3_archive import S3ArchiveIntegration
        steps = [{"name": n, "ok": True, "detail": n + " ok"}
                 for n in ("bucket", "put", "get", "stat")]
        monkeypatch.setattr(S3ArchiveIntegration, "is_configured", lambda self: True)
        monkeypatch.setattr(S3ArchiveIntegration, "test_connection",
                            lambda self: {"ok": True, "steps": steps, "message": "reachable"})
        kept = _stored()
        html = networks["client"].post(
            "/v2/settings/network/Default/group/s3_archive/test").get_data(as_text=True)
        assert _stored() == kept, "a Test saved a setting"
        assert "Test: passed." in html
        assert all(f"{n}: {n} ok" in html for n in ("bucket", "put", "get", "stat"))

    def test_a_group_with_no_integration_has_no_test(self, networks):
        kept = _stored()
        r = networks["client"].post("/v2/settings/network/Default/group/deploy_max_workers/test")
        assert _stored() == kept, "a Test refused wrote a setting"
        assert r.status_code == 404 and "configures no integration to test" in r.get_data(
            as_text=True)


@pytest.fixture(scope="module")
def live_browser():
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tests above still run")
    import app as A
    with browser.Served(A.app) as srv, browser.Browser() as b:
        yield browser, srv, b


@pytest.fixture
def served(networks, live_browser):
    browser, srv, b = live_browser
    yield {"b": b, "srv": srv}
    try:
        b.go("about:blank")
    finally:
        browser.close_socketio_sessions()


#: htmx binds a swapped-in control while it settles: click only once nothing settles.
SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"


def _cells(card):
    """A table setting's cells as the browser sends them (C1052): every one, empty or not."""
    import html as html_mod
    return {f"verify_settle_windows.{r}.{c}": html_mod.unescape(v) for r, c, v in re.findall(
        r'name="verify_settle_windows\.([a-z_]+)\.([a-z_]+)" value="([^"]*)"', card)}


class TestTheSettleWindowsTable:
    """C1052 (the operator, W2, 2026-10-17: Verify settle windows was a raw JSON textarea; a
    table asked for): a check per row, its three timings per column, an empty cell drawn over
    the built-in verify reads for it; the cells saved as the one value the field sent."""

    GROUP = "/v2/settings/network/Default/group/verify_settle_windows"

    def test_saving_one_cell_writes_it_and_an_emptied_cell_reads_the_built_in(self, networks):
        from modules.nsot import convergence
        _r, card = _get(networks, self.GROUP)
        cells = _cells(card)
        assert "<textarea" not in card and 'data-setting-table="verify_settle_windows"' in card
        rows = re.findall(r'<th scope="row">([^<]+)</th>', card)
        assert rows[:4] == ["OSPF", "RIP", "BGP", "EIGRP"] and "An untouched interface down" in rows
        assert cells["verify_settle_windows.ospf.timeout"] == "45", "the schema's default drawn"
        assert cells["verify_settle_windows.eigrp.timeout"] == "", "not set: drawn empty"
        assert 'name="verify_settle_windows.eigrp.timeout" value="" placeholder="45"' in card
        assert 'for="f-verify_settle_windows-verify_settle_windows"' in card
        assert 'id="f-verify_settle_windows-verify_settle_windows" class="mono" type="number"' \
            in card, "the label names the first cell"

        changed = dict(cells, **{"verify_settle_windows.ospf.timeout": "99",
                                 "verify_settle_windows.rip.interval": "",
                                 "verify_settle_windows.eigrp.initial_wait": "7"})
        r, html = _save(networks, "Default", "verify_settle_windows", changed)
        assert r.status_code == 200 and "saved" in html, html
        stored = L.resolve("Default", "verify_settle_windows")[0]
        assert stored["ospf"] == {"initial_wait": 5, "timeout": 99, "interval": 5}
        assert stored["rip"] == {"initial_wait": 15, "timeout": 90}, "an emptied cell is unset"
        assert stored["eigrp"] == {"initial_wait": 7}
        assert convergence.window_for("rip", "Default")["interval"] == 15, "the built-in read"
        assert convergence.window_for("eigrp", "Default") == {
            "initial_wait": 7, "timeout": 45, "interval": 5}
        _r, again = _get(networks, self.GROUP)
        assert _cells(again)["verify_settle_windows.ospf.timeout"] == "99", "drawn as saved"

    def test_an_unchanged_table_writes_nothing(self, networks):
        _r, card = _get(networks, self.GROUP)
        assert len(_cells(card)) == 24, "eight checks, three timings each, every cell sent"
        before = L.changes("Default")["rows"]
        r, _html = _save(networks, "Default", "verify_settle_windows", _cells(card))
        assert r.status_code == 200
        assert L.changes("Default")["rows"] == before, "cells as drawn are the value as drawn"

    def test_an_untouched_table_is_not_a_change_another_persons_save_meets(self, networks):
        """R17: cells sent as drawn are the value as drawn, so a Save of another field's card
        (or this one untouched) never refuses over a table another person changed since."""
        import html as html_mod
        _r, card = _get(networks, self.GROUP)
        assert len(_cells(card)) == 24, "every cell sent, untouched"
        loaded = loaded_of(card)
        assert L.write("Default", {"verify_settle_windows": {"ospf": {"timeout": 77}}})["ok"]
        r = networks["client"].post(f"{self.GROUP}/save", data=dict(_cells(card), loaded=loaded))
        html = html_mod.unescape(r.get_data(as_text=True))
        assert r.status_code == 200 and "Nothing changed" in html, html
        assert L.resolve("Default", "verify_settle_windows")[0] == {"ospf": {"timeout": 77}}

    def test_a_cell_that_is_not_whole_seconds_is_refused_and_kept_as_typed(self, networks):
        _r, card = _get(networks, self.GROUP)
        bad = dict(_cells(card), **{"verify_settle_windows.bgp.timeout": "1.5"})
        r, html = _save(networks, "Default", "verify_settle_windows", bad)
        assert r.status_code == 409 and "verify_settle_windows" in html, html
        assert _cells(html)["verify_settle_windows.bgp.timeout"] == "1.5", "what was typed kept"
        assert L.resolve("Default", "verify_settle_windows")[0]["bgp"]["timeout"] == 60

    def test_making_it_a_networks_own_takes_the_table_as_typed(self, networks):
        """The switch's preview to its own draws the same table, and its confirm takes the
        cells as the one value (`group_switch`, through `form_value`)."""
        _r, prev = _get(networks,
                        "/v2/settings/network/Branch/group/verify_settle_windows/switch?to=own")
        cells = _cells(prev)
        assert "<textarea" not in prev and cells["verify_settle_windows.rip.timeout"] == "90"
        form = dict(_form(prev), **cells)
        form["verify_settle_windows.rip.timeout"] = "120"
        out = networks["client"].post(
            "/v2/settings/network/Branch/group/verify_settle_windows/switch", data=form)
        assert out.status_code == 200, out.get_data(as_text=True)
        value, origin = L.resolve("Branch", "verify_settle_windows")
        assert origin == L.SET_HERE and value["rip"] == {
            "initial_wait": 15, "timeout": 120, "interval": 15}, value
        assert L.resolve("Default", "verify_settle_windows")[0]["rip"]["timeout"] == 90

    def test_the_form_value_reads_only_the_tables_cells(self):
        from modules.settings_page import form_value
        form = {"verify_settle_windows.ospf.timeout": " 30 ",
                "verify_settle_windows.ospf.nonsense": "1",
                "verify_settle_windows.Bad Row.timeout": "2",
                "verify_settle_windows.rip.interval": "",
                "deploy_max_workers": "3"}
        assert form_value(form, "verify_settle_windows") == '{"ospf": {"timeout": 30}}'
        assert form_value({}, "verify_settle_windows") is None, "no table drawn, nothing sent"
        assert form_value(form, "deploy_max_workers") == "3", "any other field as sent"


class TestInARealBrowser:
    def test_a_groups_switch_and_the_mode_as_a_person_clicks_them(self, served):
        b = served["b"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(served["srv"].url("/v2/settings/network/Branch"))
        b.wait_for("return !!window.Alpine && " + SETTLED, 15)
        b.js("window.__notReloaded = 1; return 1")
        # The card's one button first: its switch opens under its line (the UX fork's 11b).
        b.click("#card-grafana .set-fold > summary")
        # Its other choices are links at its foot (11c, board settings-inherited).
        b.click('#card-grafana .set-other a[data-to="inherit"]')
        b.wait_for("var c=document.getElementById('card-grafana');"
                   f"return c && c.querySelector('.op-confirm') && {SETTLED}", 15)
        assert L.resolve("Branch", "grafana_url")[1] == L.SET_HERE, "a choice saved nothing"
        b.click("#card-grafana .op-confirm")
        b.wait_for("var c=document.getElementById('card-grafana');"
                   f"return c && c.className.indexOf('set-card-done') >= 0 && {SETTLED}", 15)
        assert "inherits from Default" in b.js(
            "return document.getElementById('card-grafana').textContent")
        assert L.resolve("Branch", "grafana_url")[1] == L.INHERITED
        # Back up to the banner, as a person scrolls to it: the confirm left the page scrolled
        # with the banner's top just under the sticky top bar, where WebDriver counts it in
        # view and clicks the bar (the page as one document is taller, Stage 5 step 2).
        b.js("window.scrollTo(0, 0); return 1")
        b.click('#settings-mode-banner a[data-op="settings-switch"]')
        b.wait_for(f"return document.querySelector('#settings-mode-op .op-confirm') && {SETTLED}",
                   15)
        b.click("#settings-mode-op .op-confirm")
        b.wait_for("var c=document.getElementById('settings-mode-op');"
                   f"return c && c.className.indexOf('op-ok') >= 0 && {SETTLED}", 15)
        assert L.mode("Branch") == L.STANDALONE
        assert b.js("return window.__notReloaded") == 1

    def test_pressing_off_draws_off_as_the_chosen_side(self, served):
        """C's toggle in Firefox: the stored side is drawn chosen; pressing Off checks it and
        draws it chosen, On no longer, with no script of the page's own."""
        b = served["b"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(served["srv"].url("/v2/settings/network/Default?tab=network"))
        b.wait_for("return !!window.Alpine && " + SETTLED, 15)
        drawn = ("var ls=document.querySelectorAll('#card-ai_topology_class .set-onoff .seg-btn');"
                 " return Array.from(ls).map(function(l){return [l.textContent.trim(),"
                 " l.querySelector('input').checked, getComputedStyle(l).fontWeight];});")
        before = b.js(drawn)
        b.js("window.scrollTo(0, 0); return 1")
        b.click('#card-ai_topology_class .set-onoff .seg-btn:nth-child(2)')
        b.wait_for("return document.querySelector('#card-ai_topology_class input[value=off]')"
                   ".checked", 5)
        after = b.js(drawn)
        assert [(t, c) for t, c, _w in before] == [("On", True), ("Off", False)], before
        assert [(t, c) for t, c, _w in after] == [("On", False), ("Off", True)], after
        assert int(before[0][2]) > int(before[1][2]), ("On drawn chosen", before)
        assert int(after[1][2]) > int(after[0][2]), ("Off drawn chosen", after)

    def test_the_settle_windows_table_fits_a_phone_and_saves_a_typed_cell(self, served,
                                                                           monkeypatch):
        """C1052 in a real browser: the table stays inside its card at 320 and 390 px, and a
        cell typed and saved is the setting, the others as they were."""
        from modules import csp
        monkeypatch.setattr(csp, "STRICT_POLICY", csp.STRICT_POLICY.replace(
            "frame-ancestors 'none'", "frame-ancestors 'self'"))
        b = served["b"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        page = "/v2/settings/network/Default?tab=network"
        b.go(served["srv"].url(page))
        b.wait_for("return !!window.Alpine && " + SETTLED, 15)
        for width in (320, 390):
            b.js("var o=document.getElementById('phone'); if (o) o.remove();"
                 "var f=document.createElement('iframe'); f.id='phone';"
                 f"f.width='{width}'; f.height='800'; f.style.position='fixed';"
                 "f.style.left='0'; f.style.top='0'; f.style.border='0'; f.style.zIndex='9999';"
                 f"f.src=location.origin + '{page}';"
                 "document.documentElement.appendChild(f); return 1")
            b.wait_for("var d=document.getElementById('phone').contentDocument;"
                       "return d && d.querySelector('[data-setting-table]')", 15)
            got = b.js(
                "var w=document.getElementById('phone').contentWindow, d=w.document;"
                "var t=d.querySelector('[data-setting-table]');"
                "var cells=t.querySelectorAll('tbody input');"
                "var last=cells[cells.length - 1].getBoundingClientRect();"
                "var c=d.getElementById('card-verify_settle_windows').getBoundingClientRect();"
                "return {inner: w.innerWidth, right: last.right, card: c.right,"
                " clipped: t.scrollWidth - t.clientWidth,"
                " scroll: d.documentElement.scrollWidth};")
            assert got["inner"] == width, got
            # C4673: the whole tab too (the Inventory source card's action ran it 56 px wide).
            assert got["scroll"] <= width, ("the tab inside the screen", width, got)
            assert got["right"] <= min(got["card"], width) + 0.5 and got["clipped"] <= 0, \
                ("every cell inside its card and the screen", width, got)
        b.js("document.getElementById('phone').remove(); return 1")
        b.js("var i=document.querySelector('input[name=\"verify_settle_windows.bgp.timeout\"]');"
             "i.scrollIntoView({block: 'center'}); i.value='75'; return 1")
        b.click("#card-verify_settle_windows button[type=submit]")
        b.wait_for("var c=document.getElementById('card-verify_settle_windows');"
                   "return c && c.querySelector('.set-result') && " + SETTLED, 15)
        assert "Verify settle windows saved" in b.js(
            "return document.querySelector('#card-verify_settle_windows .set-result')"
            ".textContent")
        stored = L.resolve("Default", "verify_settle_windows")[0]
        assert stored["bgp"] == {"initial_wait": 10, "timeout": 75, "interval": 10}, stored
        assert stored["ospf"] == {"initial_wait": 5, "timeout": 45, "interval": 5}, stored

    def test_at_phone_width_nothing_runs_past_the_screen(self, served, monkeypatch):
        from modules import csp
        monkeypatch.setattr(csp, "STRICT_POLICY", csp.STRICT_POLICY.replace(
            "frame-ancestors 'none'", "frame-ancestors 'self'"))
        b = served["b"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1200, "height": 900})
        kept = _stored()
        b.go(served["srv"].url("/v2/settings/network/Remote"))
        b.wait_for("return !!window.Alpine", 10)
        assert _stored() == kept, "drawing it wrote a setting"
        b.js("var f=document.createElement('iframe'); f.id='phone'; f.width='390';"
             "f.height='800'; f.style.position='fixed'; f.style.left='0'; f.style.top='0';"
             "f.style.border='0'; f.style.zIndex='9999';"
             "f.src=location.origin + '/v2/settings/network/Remote';"
             "document.documentElement.appendChild(f); return 1")
        b.wait_for("var d=document.getElementById('phone').contentDocument;"
                   "return d && d.querySelector('#card-grafana')", 15)
        got = b.js("var w=document.getElementById('phone').contentWindow, d=w.document;"
                   "return {inner: w.innerWidth, scroll: d.documentElement.scrollWidth};")
        assert got["inner"] == 390 and got["scroll"] <= 390, got
