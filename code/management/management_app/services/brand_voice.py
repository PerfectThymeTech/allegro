"""The brand's pronunciation list and speaking style: limits, examples and room (feature 733)."""

import json
from collections.abc import Mapping, Sequence
from typing import Any, Final

from management_app.services.default_prompts import VOICE_INSTRUCTIONS

WORD_LIMIT: Final = 40
SAY_AS_LIMIT: Final = 60
ENTRY_LIMIT: Final = 50
STYLE_LIMIT: Final = 300
# One line that neither starts nor ends with a space. Joiners are fine: Hindi needs them.
LINE: Final = (
    r"^[^\s\x00-\x1f\x7f-\x9f]([^\x00-\x1f\x7f-\x9f\u2028\u2029]*[^\s\x00-\x1f\x7f-\x9f])?$"
)
STYLE_EXAMPLES: Final = (
    "Warm and calm, in short sentences.",
    "Friendly and lively, like a helpful colleague.",
    "Formal and precise, without small talk.",
)
# The voice model takes 16 KiB. The list of the agents, the fixed rules and the sentences around
# both settings keep their full room; a test of the runtime compares these numbers with its texts.
ROOM: Final = 16 * 1024 - 4098 - 1400 - 700
ENTRY_BYTES: Final = WORD_LIMIT + SAY_AS_LIMIT + 12


def _size(text: str) -> int:
    return len(text.encode("utf-8"))


def room_left(settings: Mapping[str, Any]) -> int:
    """The bytes left for more words; below zero, the texts don't fit."""
    left = ROOM - _size(settings.get("voiceInstructions") or VOICE_INSTRUCTIONS)
    left -= _size(settings.get("speakingStyle") or "")
    for entry in settings.get("pronunciations") or []:
        # As the runtime writes it: a quotation mark takes two bytes.
        texts = json.dumps(entry["word"] + entry["sayAs"], ensure_ascii=False)
        left -= max(ENTRY_BYTES, _size(texts) - 2 + 12)
    return left


def words_that_fit(settings: Mapping[str, Any]) -> int:
    """How many words the list can have, if each new one is as long as it may be."""
    words = len(settings.get("pronunciations") or []) + room_left(settings) // ENTRY_BYTES
    return max(0, min(ENTRY_LIMIT, words))


def repeated(entries: Sequence[Mapping[str, Any]]) -> list[int]:
    """The entries whose word stands before them already, for the same language."""
    keys = [(entry["word"].casefold(), entry.get("language")) for entry in entries]
    return [index for index, key in enumerate(keys) if key in keys[:index]]
