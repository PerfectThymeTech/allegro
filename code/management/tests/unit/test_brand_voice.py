"""The brand's pronunciation list and speaking style: how many words fit (feature 733)."""

import pytest

from management_app.services.brand_voice import (
    ENTRY_BYTES,
    ROOM,
    STYLE_EXAMPLES,
    repeated,
    room_left,
    words_that_fit,
)
from management_app.services.default_prompts import TEXT_LIMITS, VOICE_INSTRUCTIONS

FULL = {"word": "w" * 40, "sayAs": "s" * 60}
JAPANESE = {"word": "ア" * 40, "sayAs": "ア" * 60, "language": "Japanese"}
LONGEST_VOICE = "v" * TEXT_LIMITS["voiceInstructions"][1]


def test_the_numbers_are_those_of_the_runtime():
    """`tests/unit/test_brand_voice.py` of the runtime measures its real texts against them."""
    assert (ROOM, ENTRY_BYTES) == (16_384 - 4_098 - 1_400 - 700, 112)


@pytest.mark.parametrize(
    ("settings", "words"),
    [
        ({}, 50),
        ({"speakingStyle": "s" * 300}, 50),
        ({"pronunciations": [FULL] * 50, "speakingStyle": "s" * 300}, 50),
        # A short entry counts as a full one, so the number doesn't move while someone types.
        ({"pronunciations": [{"word": "A", "sayAs": "ay"}] * 12}, 50),
        # Without room for one full entry, no further one fits; never a number below zero.
        ({"voiceInstructions": "v" * (ROOM - ENTRY_BYTES)}, 1),
        ({"voiceInstructions": "v" * (ROOM - ENTRY_BYTES + 1)}, 0),
        ({"voiceInstructions": "v" * (ROOM + 1)}, 0),
        ({"voiceInstructions": "v" * (ROOM - 3 * ENTRY_BYTES), "pronunciations": [FULL]}, 3),
    ],
)
def test_how_many_words_fit(settings, words):
    assert words_that_fit(settings) == words


def test_japanese_words_take_their_real_size():
    """Each takes 3 bytes a letter, so fewer than 50 fit."""
    left = ROOM - len(VOICE_INSTRUCTIONS.encode())
    assert room_left({"pronunciations": [JAPANESE]}) == left - 312
    assert words_that_fit({"pronunciations": [JAPANESE] * 20}) == min(
        50, 20 + (left - 20 * 312) // 112
    )
    quoted = {"word": '"' * 40, "sayAs": "\\" * 60}
    assert room_left({"pronunciations": [quoted]}) == left - 212


def test_only_the_same_word_for_the_same_language_is_repeated():
    entries = [
        {"word": "Nuvia", "sayAs": "a"},
        {"word": "Nuvia", "sayAs": "b", "language": "German"},
        {"word": "NUVIA", "sayAs": "c"},
        {"word": "nuvia", "sayAs": "d", "language": "German"},
        {"word": "Nuvia", "sayAs": "e", "language": "French"},
    ]
    assert repeated(entries) == [2, 3]


def test_the_examples_are_the_agreed_ones_and_can_be_saved(validator, configuration_graph):
    """The texts of FR-005."""
    assert STYLE_EXAMPLES == (
        "Warm and calm, in short sentences.",
        "Friendly and lively, like a helpful colleague.",
        "Formal and precise, without small talk.",
    )
    for text in STYLE_EXAMPLES:
        configuration_graph["conversationSettings"] = {"speakingStyle": text}
        assert validator.validate(configuration_graph) == []


def test_a_voice_text_at_its_own_limit_leaves_a_number(validator, configuration_graph):
    """Without both settings, nothing about such a text changes (FR-015)."""
    configuration_graph["conversationSettings"] = {"voiceInstructions": LONGEST_VOICE}
    assert validator.validate(configuration_graph) == []
    fits = words_that_fit({"voiceInstructions": LONGEST_VOICE})
    full = [FULL | {"word": f"{number:02}" + "w" * 38} for number in range(fits + 1)]
    for count, rules in ((fits, []), (fits + 1, ["brand_room"])):
        configuration_graph["conversationSettings"]["pronunciations"] = full[:count]
        if not count:
            continue
        found = validator.validate(configuration_graph)
        assert [error["rule_id"] for error in found] == rules
