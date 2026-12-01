"""Prompt v11: the toolbar assistant investigates as a senior network engineer (C4416, C4410; the
operator, 2026-12-01: "This assistant needs to be smarter and more able to investigate like a
real network engineer would"). The press asks v11; it states the method a model is held to by
its words (a hypothesis, both ends of a link, both address families, intent beside state, every
unknown address resolved, no network-wide claim without reads covering it, a change designed as
one plan of intent-edit and intent-deploy), reads of any device of the network with no count,
and keeps every line v10 held that this change did not replace. No provider is reached.
"""
from modules.ai import assistant, prompts


def _text(version):
    return prompts.load("assistant", version)["text"]


def test_the_press_asks_v11_on_schema_v7():
    from modules.ai import schemas
    assert assistant.PROMPT == ("assistant", 11)
    assert assistant.loop_feature([]).first == (assistant.PROMPT,
                                                schemas.REGISTRY[("assistant", 7)])


def test_v11_states_the_engineer_s_method():
    text = " ".join(_text(11).split())
    for words in ("State a hypothesis", "Read both ends of a link",
                  "Read both address families wherever the device runs IPv6",
                  "Read a protocol's configuration (the device's intent) and its state",
                  "Resolve every next hop, peer or address you meet",
                  'Never claim a fact about the whole network ("only"',
                  "unless your reads cover the whole of it",
                  '"routing.ospf.1.settings"', '"intent-deploy"',
                  "Never answer a change with \"the manual doesn't cover this\""):
        assert words in text, words


def test_v11_reads_any_device_of_the_network_with_no_count():
    text = " ".join(_text(11).split())
    assert '"network_devices", every device of the network\'s inventory' in text
    assert "as many as you need" in text and "there is no limit on reads" in text
    assert "arguments; at most 3" not in text, "v10's three reads a pass are gone"
    assert "Ask for a read only of a device in" not in text


def test_v11_keeps_every_other_line_of_v10():
    """Every v10 line is in v11 but those v11 replaced: the looking_at devices line, the
    Investigate first bullet and the two read-scope bullets."""
    v10, v11 = _text(10).splitlines(), set(_text(11).splitlines())
    gone = [ln for ln in v10 if ln not in v11]
    replaced = ("devices", "Investigate first", "question names", "History, logs",
                "found, citing", "Ask for a read only", "about that device", "to do something",
                "at most 3", "(one line on", "for none when", "empty. Never")
    assert all(any(w in ln for w in replaced) for ln in gone), gone
    assert len(gone) == 13, gone


def test_the_read_set_says_any_device_and_as_many_reads():
    said = assistant.read_set()
    assert "of any device of the network in looking_at's network_devices" in said
    assert "as many reads, and as many rounds of them, as the question needs" in said
