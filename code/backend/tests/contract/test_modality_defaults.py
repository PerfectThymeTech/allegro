import runpy
from pathlib import Path

from caller_runtime.services import modality_defaults

MANAGEMENT_DEFAULTS = (
    Path(__file__).resolve().parents[3]
    / "management"
    / "management_app"
    / "services"
    / "default_prompts.py"
)
# Research R11: the only source of the waiting sound is this sentence in GPT-Live's prompt.
WAITING_SOUND = (
    "Waiting sound: from the moment you hand a request to the application until its result "
    "arrives, keep a background sound going whenever you are not speaking: the soft but clearly "
    "audible sound of steady keyboard typing, like someone looking up the answer. Start it right "
    "after the handover and resume it after each remark. Never say words, syllables or the name "
    "of the sound while making it. Stop it at once when the caller speaks or the result arrives."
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
        "WAITING_SOUND_RULE",
    ):
        assert getattr(modality_defaults, name).encode("utf-8") == management[name].encode(
            "utf-8"
        ), name


def test_the_shipped_voice_prompt_asks_gpt_live_for_the_waiting_sound():
    # Feature 008 (FR-026, FR-027): one sentence in the existing GPT-Live prompt, no setting.
    assert modality_defaults.WAITING_SOUND_RULE == WAITING_SOUND
    assert modality_defaults.VOICE_INSTRUCTIONS.endswith("\n- " + WAITING_SOUND)
    assert modality_defaults.VOICE_INSTRUCTIONS.count("Waiting sound:") == 1
    # The text agents write words only; their rules do not mention the sound.
    for rules in (modality_defaults.VOICE_PLATFORM_RULES, modality_defaults.TEXT_PLATFORM_RULES):
        assert "Waiting sound" not in rules


def test_both_platform_rules_end_with_the_progress_and_handover_rules():
    for rules in (modality_defaults.VOICE_PLATFORM_RULES, modality_defaults.TEXT_PLATFORM_RULES):
        assert rules.endswith(
            "\n\n" + modality_defaults.PROGRESS_RULES + "\n\n" + modality_defaults.HANDOVER_RULES
        )
        assert "report_progress" in rules and "Handover rules:" in rules
