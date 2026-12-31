import ast
import asyncio
import hashlib
import json
import runpy
from itertools import product
from pathlib import Path

import pytest

from caller_runtime.composition import LIVE_DELEGATION_SUFFIX, live_instructions
from caller_runtime.domain import ai_introduction
from caller_runtime.domain.configuration import RevisionSnapshot, compose_instructions
from caller_runtime.domain.voice_commands import for_model
from caller_runtime.services import modality_defaults
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_agent_composition import layered
from tests.unit.test_conversation import text_execution_case as text_execution_case

MANAGEMENT = Path(__file__).resolve().parents[3] / "management"
MANAGEMENT_DEFAULTS = MANAGEMENT / "management_app" / "services" / "default_prompts.py"


def shipped_before(folder: str) -> tuple[str, ...]:
    return tuple(
        path.read_text(encoding="utf-8").removesuffix("\n")
        for path in sorted((Path(__file__).parents[1] / "fixtures" / folder).glob("*.txt"))
    )


# The earlier shipped voice texts as they were, named after their day. Never correct them.
EARLIER_VOICE_TEXTS = shipped_before("shipped_voice_texts")
EARLIER_VOICE_RULES = shipped_before("shipped_voice_rules")
# Only the section about progress reports, which the voice rules had too before feature 582.
(PROGRESS_SECTION,) = shipped_before("shipped_text_rules")


@pytest.fixture(autouse=True)
def management_imports(monkeypatch):
    # The defaults import the shared part about being an AI from their own application.
    monkeypatch.syspath_prepend(str(MANAGEMENT))


def test_the_words_the_check_and_the_line_about_being_an_ai_are_the_same_in_both_applications():
    def shared(path):
        start, end = (f"# --- shared with management: {edge} ---\n" for edge in ("start", "end"))
        before, found, rest = path.read_text(encoding="utf-8").partition(start)
        part, closed, _after = rest.partition(end)
        assert found and closed, path
        return part

    runtime = shared(Path(ai_introduction.__file__))
    assert "AGENT_RULE" in runtime and "def says_ai" in runtime
    assert shared(MANAGEMENT_DEFAULTS.with_name("ai_introduction.py")) == runtime


def test_runtime_copies_are_byte_equal_to_the_management_defaults():
    management = runpy.run_path(str(MANAGEMENT_DEFAULTS))
    for name in (
        "LANGUAGE_RULE",
        "VOICE_INSTRUCTIONS",
        "VOICE_PLATFORM_RULES",
        "TEXT_PLATFORM_RULES",
        "HANDOVER_RULES",
        "ANNOUNCE_RULE",
        "NO_PROGRESS_RULE",
        "NO_PROGRESS_TEXT_RULE",
    ):
        assert getattr(modality_defaults, name).encode("utf-8") == management[name].encode(
            "utf-8"
        ), name


def test_exactly_the_shipped_voice_texts_count_as_shipped():
    # A published version keeps its text, so a new one needs its hash here and the replaced one as
    # a fixture.
    texts = (*EARLIER_VOICE_TEXTS, modality_defaults.VOICE_INSTRUCTIONS)
    assert len(texts) >= 4
    assert modality_defaults.SHIPPED_VOICE_HASHES == tuple(
        hashlib.sha256(text.encode("utf-8")).hexdigest() for text in texts
    )


def test_the_shipped_voice_text_is_not_longer_than_the_one_it_replaced():
    replaced = EARLIER_VOICE_TEXTS[-1]
    assert len(modality_defaults.VOICE_INSTRUCTIONS.encode()) <= len(replaced.encode())


def test_exactly_the_shipped_voice_rules_count_as_shipped():
    texts = (*EARLIER_VOICE_RULES, modality_defaults.VOICE_PLATFORM_RULES)
    assert len(texts) >= 4
    assert modality_defaults.SHIPPED_VOICE_RULES_HASHES == tuple(
        hashlib.sha256(text.encode("utf-8")).hexdigest() for text in texts
    )


START = "Start in English."


@pytest.mark.parametrize("announce", [False, True])
@pytest.mark.parametrize("language", ["English", "German"])
@pytest.mark.parametrize("rules", [*EARLIER_VOICE_RULES, modality_defaults.VOICE_PLATFORM_RULES])
def test_shipped_voice_rules_start_in_the_language_of_the_call(rules, language, announce):
    graph = {
        "conversationSettings": {"voicePlatformRules": rules, "announceAgentChanges": announce}
    }
    # The sentence in a text of the author stays, also next to shipped rules.
    agent = {"prompt": "Own prompt. " + START}
    today = compose_instructions(graph, agent, "speech")
    assert today.count(START) == 2
    assert compose_instructions(graph, agent, "speech", language) == today.replace(
        START, f"Start in {language}.", 1
    )
    own = {"conversationSettings": {"voicePlatformRules": rules + " "}}
    assert compose_instructions(own, agent, "speech", language) == compose_instructions(
        own, agent, "speech"
    )


@pytest.mark.parametrize("model", ["gpt-live-1", "gpt-live-1.1"])
@pytest.mark.parametrize("language", ["English", "German"])
@pytest.mark.parametrize("text", [*EARLIER_VOICE_TEXTS, modality_defaults.VOICE_INSTRUCTIONS])
def test_a_shipped_voice_text_starts_in_the_language_of_the_call(
    runtime_revision_v2, text, language, model
):
    def sent(stored, **options):
        document = layered(runtime_revision_v2(), voiceInstructions=stored)
        snapshot = RevisionSnapshot.validate(document, etag='"language"')
        return live_instructions(snapshot, live_model=model, **options)

    today = sent(text)
    assert today.count(START) == 1 and today.startswith(for_model(text, model))
    assert sent(text, language=language) == today.replace(START, f"Start in {language}.")
    own = "Own text. " + START
    assert sent(own, language=language).startswith(own + LIVE_DELEGATION_SUFFIX)


def test_no_text_of_the_runtime_keeps_the_command_with_a_later_model():
    source = Path(modality_defaults.__file__).resolve().parents[1]
    texts = [
        node.value
        for path in source.rglob("*.py")
        if path.name != "voice_commands.py"
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        if "SpawnThinking" in node.value
    ]
    assert len(texts) >= 3
    for text in texts:
        for model in ("gpt-live-1.1", "gpt-live-1.2"):
            assert "SpawnThinking" not in for_model(text, model), text


def test_the_shipped_voice_prompt_asks_for_no_waiting_sound():
    # Feature 008, P4 on int (research R11): the sentence gave no sound, and its sharper version
    # stopped GPT-Live from hearing the caller, so it was removed (FR-026).
    assert not hasattr(modality_defaults, "WAITING_SOUND_RULE")
    assert modality_defaults.VOICE_INSTRUCTIONS.endswith("offer to try again.")
    for text in (modality_defaults.VOICE_INSTRUCTIONS, modality_defaults.VOICE_PLATFORM_RULES):
        assert "waiting sound" not in text.lower()
        assert "background sound" not in text.lower()


def test_no_shipped_rules_ask_for_progress_reports():
    voice, text = modality_defaults.VOICE_PLATFORM_RULES, modality_defaults.TEXT_PLATFORM_RULES
    ending = "\n\n" + modality_defaults.HANDOVER_RULES
    # An agent in text says in its answer what it needs and what failed (feature 660, FR-003).
    assert text.endswith(
        "\n- If you need something from the user, ask for it in your answer and end with that "
        "question. If something failed, say so in your answer." + ending
    )
    assert voice.endswith("offer the best next step." + ending)
    for mode, rules in (("speech", voice), ("text", text)):
        assert "progress" not in rules.lower()
        composed = compose_instructions({}, {"prompt": "Own"}, mode)
        assert composed == f"{rules}\n{ai_introduction.AGENT_RULE}\n\nOwn"


ASKS = "Call `report_progress` before each tool."


@pytest.mark.parametrize("place", ["PlatformRules", "GlobalPrompt", "prompt", "Addition", None])
@pytest.mark.parametrize("mode", ["speech", "text"])
def test_a_stored_text_that_asks_for_reports_is_answered_once_for_its_channel(mode, place):
    prefix = "voice" if mode == "speech" else "text"
    settings = {prefix + "PlatformRules": "Stored rules", "announceAgentChanges": True}
    agent = {"prompt": "Synthetic prompt"}
    if place == "prompt":
        agent["prompt"] = ASKS
    elif place == "Addition":
        agent[prefix + place] = ASKS
    elif place is not None:
        settings[prefix + place] = ASKS
    composed = compose_instructions({"conversationSettings": settings}, agent, mode)
    rules = settings[prefix + "PlatformRules"] + "\n" + modality_defaults.ANNOUNCE_RULE
    if place is not None:
        rules += "\n" + (
            modality_defaults.NO_PROGRESS_RULE
            if mode == "speech"
            else modality_defaults.NO_PROGRESS_TEXT_RULE
        )
    rules += "\n" + ai_introduction.AGENT_RULE
    assert composed.startswith(rules + "\n\n")
    assert composed.count("There are no progress updates in") == int(place is not None)


# The voice rules as shipped before feature 582, which a published version can still store.
SHIPPED_BEFORE = modality_defaults.VOICE_PLATFORM_RULES.replace(
    modality_defaults.HANDOVER_RULES,
    PROGRESS_SECTION + "\n\n" + modality_defaults.HANDOVER_RULES,
)
# The same for the text rules before feature 660.
TEXT_SHIPPED_BEFORE = modality_defaults.TEXT_PLATFORM_RULES.replace(
    modality_defaults.HANDOVER_RULES,
    PROGRESS_SECTION + "\n\n" + modality_defaults.HANDOVER_RULES,
)
STORED = (
    {},
    {"announceAgentChanges": True},
    {"voicePlatformRules": SHIPPED_BEFORE},
    {"textPlatformRules": TEXT_SHIPPED_BEFORE},
    {
        "voicePlatformRules": "Voice rules für alle",
        "voiceGlobalPrompt": " \n ",
        "textPlatformRules": "",
        "textGlobalPrompt": "Text prompt 你好",
        "announceAgentChanges": True,
    },
)
AGENTS = (
    {"prompt": "Synthetic prompt"},
    {"prompt": "Grüße 👋\n", "voiceAddition": "Spoken é", "textAddition": "Written 你好"},
    {"prompt": " \n ", "voiceAddition": "", "textAddition": " "},
    {"prompt": ASKS},
)


@pytest.mark.parametrize("mode", ["speech", "text"])
def test_the_studio_shows_and_counts_exactly_what_the_runtime_composes(mode):
    management = runpy.run_path(str(MANAGEMENT_DEFAULTS))
    for stored, agent in product(STORED, AGENTS):
        # Management sends the runtime every setting resolved.
        graph = {"conversationSettings": management["resolve_settings"](stored)}
        shown = management["compose"](stored, agent, mode)
        received = compose_instructions(graph, agent, mode)
        assert shown == received
        assert len(shown.encode()) == len(received.encode())
        layers = management["layers"](stored, agent, mode)
        assert "\n\n".join(text for text in layers.values() if text.strip()) == received


OLD_VERSION = {"voicePlatformRules": SHIPPED_BEFORE, "textPlatformRules": TEXT_SHIPPED_BEFORE}


@pytest.mark.parametrize("runtime_revision_v2", [OLD_VERSION], indirect=True)
def test_a_version_with_the_earlier_text_rules_still_answers_in_text(text_execution_case):
    setup, emit, messages, requests, _controls, _entered, _release, adapter = text_execution_case

    async def scenario():
        controller = await setup()
        await controller.submit_text("text-old-version", "Synthetic order request")
        assert await controller.process_next(emit=emit)
        assert messages[-1]["type"] == "text.completed" and len(requests) == 1
        line = "\n" + modality_defaults.NO_PROGRESS_TEXT_RULE + "\n"
        assert requests[0]["instructions"].startswith(TEXT_SHIPPED_BEFORE + line)
        assert "report_progress" not in json.dumps(requests[0]["tools"])
        await controller.close()
        await adapter.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("runtime_revision_v2", [OLD_VERSION], indirect=True)
def test_a_version_with_the_earlier_text_rules_still_answers_in_voice(
    live_case, text_execution_case
):
    from caller_runtime.services.conversation import ConversationExecutor
    from caller_runtime.services.conversation_policy import ConversationPolicy

    service, _repository, clock, socket, opened = live_case
    _setup, emit, _messages, requests, controls, _entered, _release, adapter = text_execution_case
    controls["reply"] = "Synthetic spoken answer"

    async def scenario():
        original, segment = await opened()
        slot = await service.check_output(original.session_id, original.owner_epoch, generation=1)
        policy = ConversationPolicy(
            slot=slot, snapshot=service.configuration.pin(), admission=service
        )
        controller = ConversationExecutor(
            policy=policy, text_adapter=adapter, utc_now=clock.utc_now
        )
        delegation = {"id": "delegation-old-version", "type": "delegation", "target": "client"}
        created = {
            "type": "session.delegation.created",
            "delegation": delegation,
            "offset_ms": 10,
        }
        event = segment.protocol.accept(json.dumps(created))
        await controller.submit_delegation(segment, event, task_text="Synthetic order request")
        assert await controller.process_next(emit=emit)
        spoken = [e for e in socket.sent if e["type"] == "session.commentary.append"]
        assert spoken[-1]["content"].endswith("Synthetic spoken answer") and len(requests) == 1
        line = "\n" + modality_defaults.NO_PROGRESS_RULE + "\n"
        assert requests[0]["instructions"].startswith(SHIPPED_BEFORE + line)
        await segment.close()
        await controller.close()
        await adapter.close()

    asyncio.run(scenario())
