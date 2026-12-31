"""The reviewed GPT-Live voice catalog is unique, bounded and excludes the Realtime-only voices."""

import re

import pytest


def test_catalog_ids_are_unique_bounded_and_default_is_marin():
    from caller_runtime.domain.voices import CATALOG, DEFAULT_VOICE, voice_ids

    ids = [entry.id for entry in CATALOG]
    assert len(ids) == len(set(ids)) == 22
    assert all(re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", identifier) for identifier in ids)
    assert DEFAULT_VOICE == "marin" and DEFAULT_VOICE in voice_ids()
    assert isinstance(CATALOG, tuple)


def test_each_entry_has_display_fields():
    from caller_runtime.domain.voices import CATALOG

    for entry in CATALOG:
        row = entry.as_json()
        assert set(row) == {"id", "name", "language", "accent", "presentation"}
        assert row["name"] and row["language"]
        assert row["accent"] is None or isinstance(row["accent"], str)
        assert row["presentation"] in {"Feminine", "Masculine", None}


@pytest.mark.parametrize(
    "voice", ["alloy", "ash", "ballad", "coral", "echo", "sage", "shimmer", "verse", "cedar"]
)
def test_realtime_only_voices_are_not_offered(voice):
    from caller_runtime.domain.voices import voice_ids

    assert voice not in voice_ids()


def test_entries_are_immutable():
    from dataclasses import FrozenInstanceError

    from caller_runtime.domain.voices import CATALOG

    with pytest.raises(FrozenInstanceError):
        CATALOG[0].id = "changed"  # type: ignore[misc]


GERMAN = {"expectedLanguage": "German", "languageVoices": {"German": "nuri"}}


@pytest.mark.parametrize(
    ("settings", "picked", "expected"),
    [
        ({}, None, ("English", "alloy")),
        ({"voice": "quartz"}, None, ("English", "quartz")),
        (GERMAN | {"voice": "quartz"}, None, ("German", "nuri")),
        ({"voice": "quartz", "languageVoices": {"German": "nuri"}}, None, ("English", "quartz")),
        ({"languageVoices": {"English": "willow"}}, None, ("English", "willow")),
        (GERMAN | {"voice": "quartz"}, "ripple", ("German", "ripple")),
        (
            {"voice": "quartz", "expectedLanguage": "German", "languageVoices": {"German": "gone"}},
            None,
            ("German", "quartz"),
        ),
        (
            {"expectedLanguage": "Klingon", "languageVoices": {"Klingon": "gone"}},
            None,
            ("Klingon", "alloy"),
        ),
        ({"voice": "gone"}, None, ("English", "alloy")),
        (GERMAN | {"voice": "gone"}, None, ("German", "nuri")),
        (GERMAN | {"voice": "gone", "expectedLanguage": "French"}, None, ("French", "alloy")),
        (
            {"voice": "gone", "expectedLanguage": "German", "languageVoices": {"German": "lost"}},
            None,
            ("German", "alloy"),
        ),
        ({"voice": "gone"}, "ripple", ("English", "ripple")),
    ],
    ids=[
        "no choice",
        "one voice",
        "German with a German voice",
        "English with a German voice",
        "English with its own voice",
        "a picked voice",
        "a voice that left the catalog",
        "a language that left the catalog",
        "a general voice that left the catalog",
        "a language voice instead of a missing general one",
        "a language without a voice and a missing general one",
        "both voices left the catalog",
        "a picked voice instead of a missing general one",
    ],
)
def test_a_call_starts_with_the_voice_of_its_language(settings, picked, expected):
    from caller_runtime.domain.voices import call_voice

    assert call_voice(settings, picked=picked, otherwise="alloy") == expected
