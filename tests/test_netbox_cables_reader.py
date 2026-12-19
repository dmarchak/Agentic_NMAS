"""The netbox-cables reader (C3166; modules/readers/netbox_cables.py) and the network model a
page draws from what it holds (`network_model.held_cables`, `model_for(..., held=True)`).

Diagnose…'s card and Diagnose… for a device Mercury cannot reach drew the network model, whose
NetBox cables were read on the request whenever the process's copy was older than the
network's refresh interval: the page waited on NetBox. The walk in tests/test_no_page_waits.py
holds only local networks, so it could not see it. Here, on tests/test_network_model_cables.py's
lab (the list Lab on NetBox, NetBox's REAL captured cables answered by a stand-in session that
counts its GETs), the reader reads them, and both pages, drawn after it, ask NetBox nothing.

Counted, never timed: NetBox's GETs.
"""
import pytest

from modules import network_model as NM
from modules import reader_job
from modules.readers import netbox_cables as R
from tests.test_device_v2 import lab  # noqa: F401 (the fixture under `cabled`)
from tests.test_network_model_cables import _capture, cabled  # noqa: F401 (the fixture)

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")


def _read() -> dict:
    return reader_job.run_once(R.READER, announce=None)


def _with_r5(cabled):  # noqa: F811
    """r5 in NetBox's inventory with nothing committed: intent gives it no link, and NetBox's
    cables 9 (r3's Gi2) and 11 (r4's Gi2) make it one hop from each."""
    cabled["inventory"].append({"hostname": "r5", "ip": "2001:db8::39",
                                "_netbox_id": cabled["ids"]["r5"], "role": "router",
                                "device_type": "cisco_xe"})
    NM.forget()


class TestTheReader:
    def test_a_netbox_network_is_read_and_held(self, cabled):  # noqa: F811
        doc = _read()
        assert doc["last_attempt"]["ok"], doc["last_attempt"]
        assert cabled["netbox"].gets, "the reader asked NetBox"
        got = NM.held_cables("Lab")
        assert (got["state"], got["count"], got["refresh_error"]) == (
            "read", len(_capture()["results"]), "")

    def test_a_local_network_is_not_asked(self, cabled):  # noqa: F811
        from modules.inventory import source_config
        source_config.save("Lab", {"source": "local"})
        doc = _read()
        assert doc["last_good"]["value"] == {"networks": {}}
        assert cabled["netbox"].gets == []
        assert NM.held_cables("Lab") == NM.no_cables("Lab")

    def test_nothing_held_yet_is_said_and_asks_nothing(self, cabled):  # noqa: F811
        got = NM.held_cables("Lab")
        assert (got["state"], got["digest"]) == ("could not read", "reading")
        assert "has not read Lab's cables yet" in got["why"]
        assert cabled["netbox"].gets == []

    def test_a_failed_read_keeps_the_last_good_cables_and_says_why(self, cabled):  # noqa: F811
        _read()
        good = NM.held_cables("Lab")["digest"]
        cabled["netbox"].status = 500
        doc = _read()
        assert doc["last_attempt"]["ok"] is False
        assert "HTTP 500" in doc["last_attempt"]["error"], doc["last_attempt"]
        got = NM.held_cables("Lab")
        assert (got["state"], got["digest"]) == ("read", good), "the last good cables kept"
        assert "HTTP 500" in got["refresh_error"], got["refresh_error"]

    def test_mercury_s_netbox_writes_wake_it(self):
        from modules import reader_wakes
        assert reader_wakes.WOKEN_BY[R.NAME] == ("netbox", "inventory", "settings")


class TestTheDiagnosePagesAskNoSource:
    def test_unreachable_opens_on_a_neighbour_only_the_held_cables_give(self, cabled):  # noqa: F811
        from modules.heal import diagnose_page as P
        _with_r5(cabled)
        _read()
        cabled["netbox"].gets.clear()
        NM.forget()
        to = P.unreachable("Lab", "r5")
        assert (to["host"], to["args"]) == ("r3", {"runbook": "cant_reach", "to": ""}), to
        assert cabled["netbox"].gets == [], "the page asked NetBox"

    def test_the_card_asks_netbox_nothing(self, cabled):  # noqa: F811
        from modules.heal import diagnose_page as P
        _read()
        cabled["netbox"].gets.clear()
        NM.forget()
        c = P.card("Lab", "r3", "overview", {})
        assert c["error"] == "" and c["options"], c
        assert cabled["netbox"].gets == [], "the card asked NetBox"

    def test_both_routes_ask_netbox_nothing(self, cabled):  # noqa: F811
        _with_r5(cabled)
        _read()
        cabled["netbox"].gets.clear()
        NM.forget()
        client = cabled["client"]
        r = client.get("/v2/device/r5/diagnose/unreachable?list=Lab")
        assert r.status_code == 302, r.status_code
        assert r.headers["Location"].startswith("/v2/device/r3?list=Lab&op=diagnose"), \
            r.headers["Location"]
        assert client.get("/v2/device/r3/diagnose?back=overview&list=Lab").status_code == 200
        assert cabled["netbox"].gets == [], "a page load asked NetBox"

    def test_before_the_first_read_no_neighbour_says_the_cables_are_not_read(
            self, cabled):  # noqa: F811
        from modules.heal import diagnose_page as P
        _with_r5(cabled)
        to = P.unreachable("Lab", "r5")
        assert to["host"] == "r5" and to["args"] == {}, to
        assert "NetBox's cables are not read" in to["words"], to["words"]
        assert "has not read Lab's cables yet" in to["words"], to["words"]
        assert cabled["netbox"].gets == []


class TestAPersonsRequestAsksNoSource:
    """C1875: Explain, a question in words, an intent draft's neighbours and a pack rebuilt
    from the alert history build the model in a person's request, and the first in each refresh
    interval read NetBox's cables there. r5's one link to r3 and r4 is NetBox's alone, so each
    answer naming them shows the held cables were used, not left out."""

    @staticmethod
    def _explain():
        from modules.ai import explain
        return explain.topology({"network": "Lab", "device": "r5", "sections": []},
                                held=True)["yaml"]

    @staticmethod
    def _question():
        from modules.ai import nl_query
        return nl_query.network_context("Lab", "metrics")["summary"]

    @staticmethod
    def _draft():
        from modules.ai import intent_names
        return repr(intent_names.neighbours_of("Lab", "r5"))

    @staticmethod
    def _rebuilt():
        got = NM.capture("Lab", "r5", hops=1, observe=False)
        return repr([got["nodes"][d]["name"] for d in got["reached"]])

    @pytest.mark.parametrize("asked", ["_explain", "_question", "_draft", "_rebuilt"])
    def test_it_is_answered_from_the_held_cables(self, cabled, asked):  # noqa: F811
        _with_r5(cabled)
        _read()
        cabled["netbox"].gets.clear()
        NM.forget()
        said = getattr(self, asked)()
        assert "r3" in said and "r4" in said, said
        assert cabled["netbox"].gets == [], "a person's request asked NetBox"

    def test_explain_s_press_is_the_held_one(self, cabled, monkeypatch):  # noqa: F811
        """The press itself, up to the request it would send (no call is made)."""
        from modules import evidence_pack as EP
        from modules.ai import explain
        _with_r5(cabled)
        _read()
        cabled["netbox"].gets.clear()
        NM.forget()
        monkeypatch.setattr(EP, "intact", lambda pack: True)
        got = explain._prepare_pack({"id": "p1", "network": "Lab", "device": "r5",
                                     "rule": "planted", "sections": []},
                                    actor="t", trigger={}, prompt=explain.PROMPT)
        assert "done" not in got and "r3" in repr(got["data"]), got
        assert cabled["netbox"].gets == [], "the press asked NetBox"

    def test_a_heal_s_capture_still_reads_netbox(self, cabled):  # noqa: F811
        """Control: held answers never decide a heal."""
        _with_r5(cabled)
        NM.capture("Lab", "r5", hops=1)
        assert cabled["netbox"].gets, "the capture as an alert fires reads the cables"
