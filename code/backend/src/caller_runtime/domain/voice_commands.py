"""The words that tell a voice model to hand work to the backend: one place for every model.

The runtime's texts are written for `gpt-live-1`. The later models know the same commands by other
words. Use `for_model` only for a text of the runtime, never for one that an author wrote.
"""

from typing import Final, Literal

type LiveModel = Literal["gpt-live-1", "gpt-live-1.1", "gpt-live-1.2"]

LIVE_MODEL: Final = "gpt-live-1"
# The words of `gpt-live-1` and those of the later models.
WORDS: Final = (
    ("Do not generate <|SpawnThinking|>", "Do not delegate"),
    ("Generate <|SpawnThinking|>", "Delegate to the backend"),
)


def for_model(text: str, model: LiveModel) -> str:
    """The text with the words that this model understands."""
    if model == LIVE_MODEL:
        return text
    for first, later in WORDS:
        text = text.replace(first, later)
    return text
