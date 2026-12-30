"""The words with which each voice model is told to hand work to the backend (issue 586)."""

import pytest

from caller_runtime.domain.voice_commands import for_model

COMMAND = "Generate <|SpawnThinking|>"
NO_COMMAND = "Do not generate <|SpawnThinking|>"


@pytest.mark.parametrize(
    ("text", "later"),
    [
        (f"For facts, {COMMAND} at once.", "For facts, Delegate to the backend at once."),
        (f"{NO_COMMAND}. Stay silent.", "Do not delegate. Stay silent."),
        (
            f"{NO_COMMAND} now.\n{COMMAND} later. {COMMAND}.",
            "Do not delegate now.\nDelegate to the backend later. Delegate to the backend.",
        ),
        ("Speak in short sentences. Grüße 👋", "Speak in short sentences. Grüße 👋"),
        ("", ""),
    ],
)
def test_each_model_gets_its_words_and_everything_else_stays(text, later):
    assert for_model(text, "gpt-live-1") == text
    assert for_model(text, "gpt-live-1.1") == for_model(text, "gpt-live-1.2") == later
