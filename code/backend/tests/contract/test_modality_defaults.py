import ast
import hashlib
import runpy
from itertools import product
from pathlib import Path

import pytest

from caller_runtime.domain import ai_introduction
from caller_runtime.domain.configuration import compose_instructions
from caller_runtime.domain.voice_commands import for_model
from caller_runtime.services import modality_defaults

MANAGEMENT = Path(__file__).resolve().parents[3] / "management"
MANAGEMENT_DEFAULTS = MANAGEMENT / "management_app" / "services" / "default_prompts.py"
# The earlier shipped voice texts as they were, named after their day. Never correct them.
EARLIER_VOICE_TEXTS = tuple(
    path.read_text(encoding="utf-8").removesuffix("\n")
    for path in sorted((Path(__file__).parents[1] / "fixtures/shipped_voice_texts").glob("*.txt"))
)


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
        "PROGRESS_RULES",
        "HANDOVER_RULES",
        "ANNOUNCE_RULE",
        "NO_PROGRESS_RULE",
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


def test_only_the_text_rules_ask_for_progress_reports():
    voice, text = modality_defaults.VOICE_PLATFORM_RULES, modality_defaults.TEXT_PLATFORM_RULES
    ending = "\n\n" + modality_defaults.HANDOVER_RULES
    assert text.endswith("\n\n" + modality_defaults.PROGRESS_RULES + ending)
    assert voice.endswith("offer the best next step." + ending)
    assert "report_progress" in text and "progress" not in voice.lower()


ASKS = "Call `report_progress` before each tool."


@pytest.mark.parametrize("place", ["PlatformRules", "GlobalPrompt", "prompt", "Addition", None])
@pytest.mark.parametrize("mode", ["speech", "text"])
def test_a_stored_text_that_asks_for_reports_is_answered_in_voice_only(mode, place):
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
    if mode == "speech" and place is not None:
        rules += "\n" + modality_defaults.NO_PROGRESS_RULE
    rules += "\n" + ai_introduction.AGENT_RULE
    assert composed.startswith(rules + "\n\n")
    assert composed.count(modality_defaults.NO_PROGRESS_RULE) == rules.count(
        modality_defaults.NO_PROGRESS_RULE
    )


# The voice rules as shipped before feature 582, which a published version can still store.
SHIPPED_BEFORE = modality_defaults.VOICE_PLATFORM_RULES.replace(
    modality_defaults.HANDOVER_RULES,
    modality_defaults.PROGRESS_RULES + "\n\n" + modality_defaults.HANDOVER_RULES,
)
STORED = (
    {},
    {"announceAgentChanges": True},
    {"voicePlatformRules": SHIPPED_BEFORE},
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
