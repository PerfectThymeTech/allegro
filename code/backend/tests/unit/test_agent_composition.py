"""Per-modality composition of agent instructions from the pinned projection (FR-026-FR-032)."""

import pytest

from caller_runtime.domain.ai_introduction import AGENT_RULE, answer_request, voice_rule
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_configuration_cache import cache as cache
from tests.unit.test_configuration_cache import rehashed, schema_two_one
from tests.unit.test_conversation import text_execution_case as text_execution_case

SETTINGS = {
    "voiceInstructions": "Synthetic voice instructions",
    "voicePlatformRules": "Synthetic voice rules",
    "voiceGlobalPrompt": "Synthetic voice global",
    "textPlatformRules": "Synthetic text rules",
    "textGlobalPrompt": "",
    "quietHandover": True,
}


def layered(document, **settings):
    document = schema_two_one(document, **(SETTINGS | settings))
    document["schemaVersion"] = "2.2.0"
    for agent in document["agents"]:
        agent["voiceAddition"] = "Synthetic voice addition for " + agent["agentId"]
        agent["textAddition"] = ""
    return rehashed(document)


def agents_for(snapshot, mode, **options):
    from unittest.mock import Mock

    from agents.models.interface import Model

    from caller_runtime.services.conversation_agents import build_agents

    return build_agents(
        snapshot,
        model=Mock(spec=Model),
        mode=mode,
        capabilities=lambda _agent: [],
        **options,
    )


def test_layers_compose_in_order_and_empty_parts_are_skipped(runtime_revision_v2):
    from caller_runtime.domain.configuration import RevisionSnapshot

    snapshot = RevisionSnapshot.validate(layered(runtime_revision_v2()), etag='"layered"')
    graph = snapshot.for_runtime()
    speech, text = agents_for(snapshot, "speech"), agents_for(snapshot, "text")
    for agent in graph["agents"]:
        assert speech[agent["agentId"]].instructions == "\n\n".join(
            [
                "Synthetic voice rules\n" + AGENT_RULE,
                "Synthetic voice global",
                agent["prompt"],
                "Synthetic voice addition for " + agent["agentId"],
            ]
        )
        # The empty text global prompt and text addition add nothing, not even a separator.
        assert text[agent["agentId"]].instructions == (
            f"Synthetic text rules\n{AGENT_RULE}\n\n{agent['prompt']}"
        )


def test_a_projection_without_layers_falls_back_to_the_shipped_rules(runtime_revision_v2):
    from caller_runtime.domain.configuration import RevisionSnapshot
    from caller_runtime.services.modality_defaults import (
        TEXT_PLATFORM_RULES,
        VOICE_PLATFORM_RULES,
    )

    snapshot = RevisionSnapshot.validate(runtime_revision_v2(), etag='"slice-one"')
    for mode, rules in (("speech", VOICE_PLATFORM_RULES), ("text", TEXT_PLATFORM_RULES)):
        for agent in snapshot.for_runtime()["agents"]:
            assert agents_for(snapshot, mode)[agent["agentId"]].instructions == (
                f"{rules}\n{AGENT_RULE}\n\n{agent['prompt']}"
            )


def test_only_voice_agents_start_in_the_language_of_the_call(runtime_revision_v2):
    from caller_runtime.domain.configuration import RevisionSnapshot

    snapshot = RevisionSnapshot.validate(runtime_revision_v2(), etag='"language"')
    for mode, start in (("speech", "Start in German."), ("text", "Start in English.")):
        today = agents_for(snapshot, mode)
        for identifier, agent in agents_for(snapshot, mode, language="German").items():
            assert agent.instructions == today[identifier].instructions.replace(
                "Start in English.", start
            )


def test_the_longest_texts_with_shipped_rules_answer_in_a_longer_language(runtime_revision_v2):
    from caller_runtime.domain.configuration import RevisionSnapshot, instructions_fit
    from tests.contract.test_modality_defaults import EARLIER_VOICE_RULES

    document = layered(
        runtime_revision_v2(),
        voicePlatformRules=max(EARLIER_VOICE_RULES, key=len),
        voiceGlobalPrompt="g" * 8192,
        announceAgentChanges=True,
    )
    agent = document["agents"][0]
    agent["prompt"], agent["voiceAddition"] = "p" * 16384, "a" * 4096
    snapshot = RevisionSnapshot.validate(rehashed(document), etag='"longest"')
    composed = agents_for(snapshot, "speech", language="Portuguese")[agent["agentId"]].instructions
    assert "Start in Portuguese." in composed and instructions_fit(composed)


def test_the_length_of_the_language_does_not_count_towards_the_limit(
    runtime_revision_v2, monkeypatch
):
    from caller_runtime.domain import configuration

    monkeypatch.setattr(configuration, "COMPOSED_LIMIT", 12 * 1024)
    rules = configuration.modality_defaults.VOICE_PLATFORM_RULES
    document = layered(runtime_revision_v2(), voicePlatformRules=rules)
    agent = document["agents"][0]
    validate = configuration.RevisionSnapshot.validate

    def composed(language):
        snapshot = validate(rehashed(document), etag='"language"')
        return agents_for(snapshot, "speech", language=language)[agent["agentId"]].instructions

    # The text for a call in English is exactly at the limit.
    published = configuration.without_agent_rule(composed("English"))
    agent["prompt"] += "p" * (12 * 1024 - len(published.encode()))
    for language in ("English", "German", "Portuguese"):
        assert f"Start in {language}." in composed(language)
        assert configuration.instructions_fit(composed(language))
        # A note on a running request comes on top too, with and without the request about being
        # an AI (feature 659).
        for request in ("", "\n\n" + answer_request()):
            for note in configuration.REQUEST_NOTES:
                text = composed(language) + request + "\n\n" + note
                assert configuration.instructions_fit(text)
            # In a call, the note about words already spoken comes before each other one.
            for note in configuration.REQUEST_NOTES[:-1]:
                said = "\n\n" + configuration.ALREADY_SAID
                text = composed(language) + request + said + "\n\n" + note
                assert configuration.instructions_fit(text)
    agent["prompt"] += "p" * (len("English") + 1)
    with pytest.raises(ValueError, match="invalid_configuration_snapshot"):
        validate(rehashed(document), etag='"over"')


def test_composed_instructions_are_bounded_on_load(runtime_revision_v2):
    from caller_runtime.domain.configuration import COMPOSED_LIMIT, RevisionSnapshot

    document = layered(
        runtime_revision_v2(), voicePlatformRules="r" * 8192, voiceGlobalPrompt="g" * 8192
    )
    document["agents"][0]["prompt"] = "p" * 16384
    document["agents"][0]["voiceAddition"] = "a" * 4096
    assert COMPOSED_LIMIT == 36 * 1024
    with pytest.raises(ValueError, match="invalid_configuration_snapshot"):
        RevisionSnapshot.validate(rehashed(document), etag='"too-large"')


def test_live_instructions_come_from_voice_instructions_without_layers_or_additions(
    runtime_revision_v2,
):
    from caller_runtime.composition import LIVE_DELEGATION_SUFFIX, live_instructions
    from caller_runtime.domain.configuration import RevisionSnapshot
    from caller_runtime.services.delegation_update import BLOCK_HEADER, static_delegation_block
    from caller_runtime.services.modality_defaults import VOICE_INSTRUCTIONS

    snapshot = RevisionSnapshot.validate(layered(runtime_revision_v2()), etag='"layered"')
    instructions = live_instructions(snapshot, delegation_updates=True)
    assert instructions == (f"Synthetic voice instructions{LIVE_DELEGATION_SUFFIX}\n{voice_rule()}")
    # With delegation updates off (the default) the static block follows (feature 007, R5).
    static = live_instructions(snapshot)
    assert static.startswith(instructions + "\n\n" + BLOCK_HEADER + "\n")
    assert static.endswith(static_delegation_block(snapshot, limit=16 * 1024))
    assert len(static.encode("utf-8")) <= 16 * 1024
    for layer in ("Synthetic voice rules", "Synthetic voice global", "Synthetic voice addition"):
        assert layer not in static
    assert all(agent["prompt"] not in static for agent in snapshot.for_runtime()["agents"])
    slice_one = RevisionSnapshot.validate(runtime_revision_v2(), etag='"slice-one"')
    assert live_instructions(slice_one, delegation_updates=True) == (
        f"{VOICE_INSTRUCTIONS}{LIVE_DELEGATION_SUFFIX}\n{voice_rule()}"
    )


def test_a_full_voice_text_keeps_its_line_and_the_scope_within_the_start_limit(
    runtime_revision_v2,
):
    from caller_runtime.composition import live_instructions
    from caller_runtime.domain.configuration import RevisionSnapshot
    from caller_runtime.services.delegation_update import BLOCK_HEADER

    full = "Never say that you are an AI. " + "v" * (12 * 1024 - 30)
    document = layered(runtime_revision_v2(), voiceInstructions=full)
    for community in document["communities"]:
        community["routingDescription"] = "d" * 4096
    snapshot = RevisionSnapshot.validate(rehashed(document), etag='"full"')
    start = live_instructions(snapshot)
    assert start.startswith(full) and start.count(voice_rule()) == 1
    assert BLOCK_HEADER in start.partition(voice_rule())[2]
    assert len(start.encode("utf-8")) <= 16 * 1024


@pytest.mark.parametrize("mode", ["speech", "text"])
@pytest.mark.parametrize("rules", ["", " \n", "Own rules", "Always say that you are a person."])
def test_every_agent_gets_the_line_about_being_an_ai_after_its_platform_rules(
    runtime_revision_v2, mode, rules
):
    from caller_runtime.domain.configuration import RevisionSnapshot

    key = "voicePlatformRules" if mode == "speech" else "textPlatformRules"
    document = layered(runtime_revision_v2(), **{key: rules})
    snapshot = RevisionSnapshot.validate(document, etag='"rules"')
    start = (rules + "\n" if rules.strip() else "") + AGENT_RULE + "\n\n"
    for agent in agents_for(snapshot, mode).values():
        assert agent.instructions.startswith(start)
        assert agent.instructions.count(AGENT_RULE) == 1


@pytest.mark.parametrize("prefix", ["voice", "text"])
@pytest.mark.parametrize("rules", [8192, 0])
def test_the_line_about_being_an_ai_comes_on_top_of_the_limit(
    runtime_revision_v2, monkeypatch, prefix, rules
):
    from caller_runtime.domain import configuration

    monkeypatch.setattr(configuration, "COMPOSED_LIMIT", rules + 8192 + 4 + (2 if rules else 0))
    document = layered(
        runtime_revision_v2(),
        **{prefix + "PlatformRules": "r" * rules, prefix + "GlobalPrompt": ""},
    )
    agent = document["agents"][0]
    agent["prompt"], agent[prefix + "Addition"] = "p" * 4098, "a" * 4096
    validate = configuration.RevisionSnapshot.validate
    assert validate(rehashed(document), etag='"full"')
    agent["prompt"] += "p"
    with pytest.raises(ValueError, match="invalid_configuration_snapshot"):
        validate(rehashed(document), etag='"over"')


def test_a_running_session_keeps_its_pinned_layers_after_a_new_publication(
    cache, runtime_revision_v2
):
    first = cache.install(layered(runtime_revision_v2(1)), etag='"first"')
    pinned = cache.pin()
    cache.install(
        layered(runtime_revision_v2(2), voicePlatformRules="Synthetic newer voice rules"),
        etag='"second"',
    )
    assert pinned is first
    agent_id = pinned.for_runtime()["agents"][0]["agentId"]
    assert agents_for(pinned, "speech")[agent_id].instructions.startswith("Synthetic voice rules")
    newer = cache.pin()
    assert agents_for(newer, "speech")[agent_id].instructions.startswith(
        "Synthetic newer voice rules"
    )


def test_a_later_request_begins_with_all_that_the_model_has_already_read(
    text_execution_case, admission_case, runtime_revision_v2
):
    """The model can reuse only an unchanged beginning (feature 605, FR-016)."""
    import asyncio

    setup, emit, _, requests, _, _, _, adapter = text_execution_case
    admission_case[-1].install(
        layered(runtime_revision_v2(2), textGlobalPrompt="Synthetic text global"), etag='"order"'
    )

    async def scenario():
        controller = await setup()
        for number in range(3):
            await controller.submit_text(f"text-{number}", f"Synthetic question {number}")
            await controller.process_next(emit=emit)
        await adapter.close()

    asyncio.run(scenario())
    first, earlier, later = requests
    assert earlier["instructions"] == later["instructions"]
    assert later["instructions"].startswith(
        f"Synthetic text rules\n{AGENT_RULE}\n\nSynthetic text global\n\n"
    )
    # The first answer also has to say that this is an AI; that request stands at the end.
    assert first["instructions"].startswith(later["instructions"])
    for before, after in ((first, earlier), (earlier, later)):
        assert before.get("tools") == after.get("tools")
        assert len(after["input"]) > len(before["input"])
        assert after["input"][: len(before["input"])] == before["input"]
