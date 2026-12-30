import ast
import hashlib
import runpy
from itertools import product
from pathlib import Path

import pytest

from caller_runtime.domain.configuration import compose_instructions
from caller_runtime.domain.voice_commands import for_model
from caller_runtime.services import modality_defaults

MANAGEMENT_DEFAULTS = (
    Path(__file__).resolve().parents[3]
    / "management"
    / "management_app"
    / "services"
    / "default_prompts.py"
)


def test_runtime_copies_are_byte_equal_to_the_management_defaults():
    management = runpy.run_path(str(MANAGEMENT_DEFAULTS))
    for name in (
        "VOICE_INSTRUCTIONS",
        "VOICE_PLATFORM_RULES",
        "TEXT_PLATFORM_RULES",
        "PROGRESS_RULES",
        "HANDOVER_RULES",
        "ANNOUNCE_RULE",
    ):
        assert getattr(modality_defaults, name).encode("utf-8") == management[name].encode(
            "utf-8"
        ), name


def test_the_current_voice_text_counts_as_shipped():
    # Add the hash of a new text and keep the old ones: a published version keeps its text.
    current = hashlib.sha256(modality_defaults.VOICE_INSTRUCTIONS.encode("utf-8")).hexdigest()
    assert current in modality_defaults.SHIPPED_VOICE_HASHES
    assert len(modality_defaults.SHIPPED_VOICE_HASHES) >= 3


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


def test_both_platform_rules_end_with_the_progress_and_handover_rules():
    for rules in (modality_defaults.VOICE_PLATFORM_RULES, modality_defaults.TEXT_PLATFORM_RULES):
        assert rules.endswith(
            "\n\n" + modality_defaults.PROGRESS_RULES + "\n\n" + modality_defaults.HANDOVER_RULES
        )
        assert "report_progress" in rules and "Handover rules:" in rules


STORED = (
    {},
    {"announceAgentChanges": True},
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
