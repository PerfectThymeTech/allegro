"""Settings page shaping: voice labels and groups, range checks, and what gets published."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest
from reflex.istate.data import RouterData

from management_app.page_registry import LEGACY, V2
from management_app.services.brand_voice import STYLE_EXAMPLES
from management_app.services.default_prompts import SHIPPED
from management_app.state.settings import (
    SECTION_FIELDS,
    SECTION_LABELS,
    SETTING_LABELS,
    SettingsState,
    check,
    chosen,
    voice_groups,
    voice_label,
)
from management_app.state.status import StatusState

VOICES = [
    {"id": "marin", "name": "Marin", "language": "English", "accent": None, "presentation": None},
    {
        "id": "quartz",
        "name": "Quartz",
        "language": "English",
        "accent": "Australian",
        "presentation": "Feminine",
    },
    {
        "id": "nuri",
        "name": "Nuri",
        "language": "German",
        "accent": None,
        "presentation": "Feminine",
    },
]
DEFAULTS = {"voice": "marin", "maxOutputTokens": 1024, "idleTimeoutSeconds": 120}


def test_voice_labels_name_language_accent_presentation_and_default() -> None:
    assert voice_label(VOICES[0], "marin") == "Marin \u2014 English (default)"
    assert voice_label(VOICES[1], "marin") == "Quartz \u2014 English (Australian), feminine"
    assert voice_label(VOICES[2], "marin") == "Nuri \u2014 German, feminine"


def test_voices_are_grouped_by_language_in_catalog_order() -> None:
    groups = voice_groups(VOICES, "marin")
    assert [group["language"] for group in groups] == ["English", "German"]
    assert [voice["id"] for voice in groups[0]["voices"]] == ["marin", "quartz"]


def test_out_of_range_values_name_the_allowed_range() -> None:
    voices = {"marin", "quartz"}
    good = {"voice": "quartz", "maxOutputTokens": "800", "idleTimeoutSeconds": "60"}
    assert check(good, voices, 1024) == {}
    assert check(good | {"idleTimeoutSeconds": "20"}, voices, 1024) == {
        "idleTimeoutSeconds": "Integer, 30 to 120."
    }
    assert check(good | {"idleTimeoutSeconds": "121"}, voices, 1024)["idleTimeoutSeconds"]
    assert check(good | {"maxOutputTokens": "1025"}, voices, 1024) == {
        "maxOutputTokens": "Integer, 1 to 1024."
    }
    assert check(good | {"maxOutputTokens": "8.5"}, voices, 1024)["maxOutputTokens"]
    assert check(good | {"maxOutputTokens": "0"}, voices, 1024)["maxOutputTokens"]
    assert check(good | {"voice": "cove"}, voices, 1024) == {
        "voice": "Choose a voice from the list."
    }


def test_digits_that_are_no_number_are_refused_without_breaking_the_shared_state() -> None:
    """Both Settings pages compute the slider value from what is typed."""
    for text in ("\u00b2", "9" * 5000):
        typed = {"voice": "quartz", "maxOutputTokens": text, "idleTimeoutSeconds": text}
        assert set(check(typed, {"quartz"}, 1024)) == {"maxOutputTokens", "idleTimeoutSeconds"}
        assert changes({}, maxOutputTokens=text) == {"maxOutputTokens"}
    state = SettingsState(_reflex_internal_init=True, read_only=False)
    state.idle = "60"
    assert state.idle_seconds == 60
    state.idle = "00030"
    assert state.idle_seconds == 30
    for text in ("", "\u00b2", "1.5", "121", "9" * 5000):
        state.idle = text
        assert state.idle_seconds == 0


def test_only_values_that_differ_from_the_defaults_are_published() -> None:
    same = {"voice": "marin", "maxOutputTokens": "1024", "idleTimeoutSeconds": "120"}
    assert chosen(same, DEFAULTS) == {}
    assert chosen(same | {"voice": "quartz", "idleTimeoutSeconds": "60"}, DEFAULTS) == {
        "voice": "quartz",
        "idleTimeoutSeconds": 60,
    }


def test_text_boxes_show_stored_values_or_the_shipped_defaults() -> None:
    from management_app.services import default_prompts
    from management_app.state.settings import TEXT_FIELDS, shown_texts, text_overrides

    overrides = text_overrides({"voice": "marin", "textGlobalPrompt": "Synthetic global"})
    assert [field for field, _section, _label in TEXT_FIELDS] == list(overrides)
    assert overrides["textGlobalPrompt"] == "Synthetic global"
    assert overrides["voiceInstructions"] is None
    shown = shown_texts(overrides)
    assert shown["voiceInstructions"] == default_prompts.VOICE_INSTRUCTIONS
    assert shown["textGlobalPrompt"] == "Synthetic global"
    assert {section for _field, section, _label in TEXT_FIELDS} == {"Voice", "Text"}


def test_restore_default_removes_the_stored_value_and_other_fields_stay() -> None:
    from management_app.state.settings import publishable, text_overrides

    stored = {"textGlobalPrompt": "Synthetic global", "quietHandover": False}
    overrides = text_overrides(stored) | {"textGlobalPrompt": None, "voiceGlobalPrompt": ""}
    assert publishable(overrides, stored) == {"quietHandover": False, "voiceGlobalPrompt": ""}
    # A draft without any 2.2.0 text publishes none, so the stored schema version stays.
    assert publishable(text_overrides({}), {}) == {}


def test_changed_platform_rules_or_voice_instructions_need_the_confirmation() -> None:
    from management_app.state.settings import needs_confirmation, text_overrides

    stored = {"voicePlatformRules": "Synthetic rules"}
    overrides = text_overrides(stored)
    assert not needs_confirmation(overrides, stored)
    assert not needs_confirmation(overrides | {"textGlobalPrompt": "Changed"}, stored)
    assert needs_confirmation(overrides | {"voicePlatformRules": None}, stored)
    assert needs_confirmation(overrides | {"voiceInstructions": "Changed"}, stored)
    assert needs_confirmation(overrides | {"textPlatformRules": ""}, stored)


def test_text_limits_are_checked_before_publishing() -> None:
    from management_app.state.settings import text_errors, text_overrides

    overrides = text_overrides({})
    assert text_errors(overrides) == {}
    assert text_errors(overrides | {"voiceInstructions": ""}) == {
        "voiceInstructions": "1 to 12288 bytes."
    }
    assert text_errors(overrides | {"textPlatformRules": ""}) == {}
    assert text_errors(overrides | {"textGlobalPrompt": "x" * 8193}) == {
        "textGlobalPrompt": "At most 8192 bytes."
    }


def test_quiet_handover_switch_is_on_by_default_and_stores_only_a_choice() -> None:
    from management_app.state.settings import stored_quiet, with_quiet

    # Absent means on: the switch shows on and nothing is stored.
    assert stored_quiet({}) is None and (stored_quiet({}) is not False)
    assert stored_quiet({"quietHandover": False}) is False
    assert stored_quiet({"quietHandover": "false"}) is None
    # Switching off stores false; Restore default removes the field again.
    assert with_quiet({"voice": "marin"}, False) == {"voice": "marin", "quietHandover": False}
    assert with_quiet({"voice": "marin", "quietHandover": False}, None) == {"voice": "marin"}
    assert with_quiet({}, True) == {"quietHandover": True}


def test_voice_cards_show_only_known_details_and_mark_the_default_and_the_samples() -> None:
    from management_app.state.settings import voice_cards

    cards = voice_cards(VOICES, "marin", {"quartz", "retired"})
    assert [(card["id"], card["details"], card["default"], card["sample"]) for card in cards] == [
        ("marin", "", True, False),
        ("quartz", "Australian, Feminine", False, True),
        ("nuri", "Feminine", False, False),
    ]


def changes(stored: dict, defaults: dict = DEFAULTS, **edits: object) -> set[str]:
    """The settings marked as changed after editing what the page loaded from `stored`."""
    from management_app.state.settings import (
        brand_settings,
        changed_fields,
        stored_brand,
        stored_quiet,
        text_overrides,
    )

    languages = {key: stored.get(key) for key in ("expectedLanguage", "languageVoices")}
    fields = ("voice", "maxOutputTokens", "idleTimeoutSeconds")
    values = {field: str(stored.get(field, defaults[field])) for field in fields}
    texts = text_overrides(stored)
    marks = changed_fields(
        values | {key: str(edits[key]) for key in fields if key in edits},
        texts | {key: edits[key] for key in texts if key in edits},
        edits.get("quietHandover", stored_quiet(stored)),
        bool(edits.get("announceAgentChanges", stored.get("announceAgentChanges"))),
        {key: edits.get(key, value) for key, value in languages.items()},
        edits.get("aiIntroduction", stored.get("aiIntroduction", "")),
        brand_settings(*stored_brand(stored | edits)),
        stored,
        defaults,
    )
    assert len(marks) == 15
    return {field for field, changed in marks.items() if changed}


def test_a_setting_is_changed_until_it_is_back_to_its_live_value() -> None:
    stored = {"voice": "quartz", "textGlobalPrompt": "Live", "quietHandover": False}
    assert changes(stored) == set()
    assert changes({"voice": "cove"}) == set()
    assert changes(stored, voice="marin", idleTimeoutSeconds=60) == {
        "voice",
        "idleTimeoutSeconds",
    }
    assert changes(stored, voice="quartz", idleTimeoutSeconds=120) == set()
    assert changes(stored, maxOutputTokens=" 01024", idleTimeoutSeconds="0120") == set()
    assert changes(stored, textGlobalPrompt=None, voicePlatformRules="") == {
        "textGlobalPrompt",
        "voicePlatformRules",
    }
    assert changes({}, quietHandover=True, textGlobalPrompt=SHIPPED["textGlobalPrompt"]) == set()
    assert changes(stored, quietHandover=None, announceAgentChanges=True) == {
        "quietHandover",
        "announceAgentChanges",
    }
    german = {"expectedLanguage": "German", "languageVoices": {"German": "nuri"}}
    assert changes(german) == set()
    assert changes({}, **german) == {"expectedLanguage", "languageVoices"}
    assert changes(german, languageVoices=None) == {"languageVoices"}
    assert changes({"expectedLanguage": "English"}, expectedLanguage=None) == set()
    assert changes({}, aiIntroduction=" your digital assistant ") == set()
    own = {"aiIntroduction": "your chatbot"}
    assert changes(own) == changes(own, aiIntroduction="your chatbot ") == set()
    assert changes(own, aiIntroduction="") == {"aiIntroduction"}


def test_unknown_defaults_are_never_a_change() -> None:
    unknown = {"voice": "", "maxOutputTokens": "", "idleTimeoutSeconds": ""}
    assert changes({}, unknown) == set()
    assert changes({"idleTimeoutSeconds": 60}, unknown) == set()


def test_a_refusal_opens_the_first_section_with_an_error() -> None:
    from management_app.state.settings import section_with_error

    assert section_with_error({"textGlobalPrompt": "Too long."}) == "text"
    assert section_with_error({"maxOutputTokens": "No.", "voicePlatformRules": "No."}) == "voice"
    assert section_with_error({}) == ""


def mock_settings_load(monkeypatch, stored):
    runtime = {
        "defaults": DEFAULTS,
        "limits": {"maxOutputTokens": 1024},
        "supportedVoices": VOICES,
        "text": {"endpointHost": "fixture.invalid", "deployment": "text"},
        "voice": {"model": "voice", "region": "test"},
    }
    status = {"status": runtime}

    async def get(_state, path):
        if path == "/v2/configuration":
            return httpx.Response(200, json={"conversationSettings": stored}, headers={"ETag": "1"})
        assert path == "/v1/status"
        return httpx.Response(200, json=status)

    monkeypatch.setattr(SettingsState, "_get", get)
    monkeypatch.setattr(SettingsState, "_services", lambda _state: None)
    monkeypatch.setattr("management_app.state.settings.personal_drafts", lambda _services: False)
    return status


async def drain(events) -> None:
    async for _ in events:
        pass


def test_only_v2_channels_route_entry_resets_the_section_and_keeps_the_draft(monkeypatch) -> None:
    mock_settings_load(monkeypatch, {})
    state = SettingsState(_reflex_internal_init=True)
    channels_entry = next(page.bind(V2)[1] for page in V2.pages if page.route == "/channels")
    legacy_entry = next(page.bind(LEGACY)[1] for page in LEGACY.pages if page.route == "/settings")

    async def scenario() -> None:
        await drain(channels_entry.fn(state))
        SettingsState.set_section.fn(state, "text")
        SettingsState.set_max_tokens.fn(state, "512")
        await drain(SettingsState.reload.fn(state))
        assert state.section == "text"
        await drain(legacy_entry.fn(state))
        assert state.section == "text"
        await drain(channels_entry.fn(state))
        assert state.section == "voice"
        assert state.max_tokens == "512" and state.dirty

    asyncio.run(scenario())


def test_channels_opens_at_the_section_of_its_address_and_keeps_the_draft(monkeypatch) -> None:
    mock_settings_load(monkeypatch, {})
    state = SettingsState(_reflex_internal_init=True)

    async def enter(query: str) -> list:
        state.router = RouterData.from_router_data(
            {"pathname": "/channels", "asPath": "/channels" + query}
        )
        return [event async for event in SettingsState.enter_channels.fn(state) if event]

    async def scenario() -> None:
        await enter("")
        SettingsState.set_max_tokens.fn(state, "512")
        for section in SECTION_FIELDS:
            *health, cleanup = await enter("?section=" + section)
            assert health == ([StatusState.load] if section == "service" else [])
            assert state.section == section
            assert "history.replaceState" in str(cleanup.args)
            assert section in str(cleanup.args)
        assert len(await enter("?section=telephony")) == 1
        assert state.section == "voice"
        await enter("?section=text")
        assert await enter("?section=") == []
        assert state.section == "voice"
        assert state.max_tokens == "512" and state.dirty

    asyncio.run(scenario())


def mock_publication(monkeypatch, state, configuration_graph, responses) -> list[dict]:
    """Publishes from the loaded page; returns the graphs that were sent."""
    sent: list[dict] = []

    async def request(_session, _token, _method, *, graph, **_options):
        sent.append(graph)
        status, body = responses.pop(0) if responses else (200, graph | {"revisionNumber": 2})
        return httpx.Response(status, json=body, headers={"ETag": "2"})

    monkeypatch.setattr(SettingsState, "_services", lambda _state: SimpleNamespace(request=request))
    state._revision = {
        **configuration_graph,
        "conversationSettings": state._revision["conversationSettings"],
    }
    return sent


def test_own_words_are_published_and_the_default_words_are_not_stored(
    monkeypatch, configuration_graph
) -> None:
    mock_settings_load(monkeypatch, {"aiIntroduction": "your chatbot"})
    state = SettingsState(_reflex_internal_init=True)

    async def scenario() -> None:
        await drain(SettingsState.load.fn(state))
        assert state.introduction == "your chatbot" and not state.introduction_default
        sent = mock_publication(monkeypatch, state, configuration_graph, [])

        async def stored(words: str) -> object:
            SettingsState.set_introduction.fn(state, words)
            assert state.dirty
            await drain(SettingsState.publish.fn(state))
            assert not state.field_errors and not state.changed["aiIntroduction"]
            return (sent[-1].get("conversationSettings") or {}).get("aiIntroduction")

        own = "your virtual concierge assistant"
        assert await stored(f" {own} ") == own == state.introduction
        for default in ("", "  ", "your digital assistant", "Ihr digitaler Assistent"):
            assert await stored(default) is None
            assert state.introduction == "" and state.introduction_default

        await stored(own)
        reset = state.reset_id
        SettingsState.restore_introduction.fn(state)
        assert state.introduction_default and state.reset_id == reset + 1
        assert state.changed["aiIntroduction"] and state.changed_sections["introduction"]
        await drain(SettingsState.publish.fn(state))
        assert "aiIntroduction" not in (sent[-1].get("conversationSettings") or {})

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("words", "message"),
    [
        ("your friendly helper", "Say clearly that it is an AI"),
        ("your AI \u27e6assistant\u27e7", "One line of 1 to 120 characters"),
        ("your AI assistant" + "!" * 104, "One line of 1 to 120 characters"),
    ],
)
def test_unusable_own_words_are_refused_at_their_field(
    monkeypatch, configuration_graph, words, message
) -> None:
    mock_settings_load(monkeypatch, {})
    state = SettingsState(_reflex_internal_init=True)

    async def scenario() -> None:
        await drain(SettingsState.load.fn(state))
        sent = mock_publication(monkeypatch, state, configuration_graph, [])
        SettingsState.set_introduction.fn(state, words)
        await drain(SettingsState.publish.fn(state))
        assert state.field_errors["aiIntroduction"].startswith(message)
        assert state.section == "introduction"
        assert state.introduction == words and not sent

    asyncio.run(scenario())


def test_a_refusal_by_the_server_reaches_the_introduction(monkeypatch, configuration_graph) -> None:
    mock_settings_load(monkeypatch, {})
    state = SettingsState(_reflex_internal_init=True)
    issue = {"path": "conversationSettings.aiIntroduction", "code": "introduction_unclear"}
    refusal = {"code": "introduction_unclear", "errors": [issue]}

    async def scenario() -> None:
        await drain(SettingsState.load.fn(state))
        mock_publication(monkeypatch, state, configuration_graph, [(422, refusal)])
        SettingsState.set_introduction.fn(state, "your chatbot")
        await drain(SettingsState.publish.fn(state))
        assert state.field_errors["aiIntroduction"].startswith("Say clearly that it is an AI")
        assert state.section == "introduction"

    asyncio.run(scenario())


NUVIA = {"word": "Nuvia", "sayAs": "NOO-vee-ah"}
DUTCH = {"word": "Gouda", "sayAs": "HOW-da", "language": "Dutch"}


def test_words_are_kept_as_typed_and_published_without_empty_rows(
    monkeypatch, configuration_graph
) -> None:
    mock_settings_load(monkeypatch, {"pronunciations": [DUTCH]})
    state = SettingsState(_reflex_internal_init=True)

    async def scenario() -> None:
        await drain(SettingsState.load.fn(state))
        sent = mock_publication(monkeypatch, state, configuration_graph, [])
        # The catalog of the fixture has no Dutch, but the entry keeps its language.
        assert "Dutch" not in state.languages and "Dutch" in state.word_languages
        SettingsState.add_word.fn(state)
        empty = state.pronunciations[1]["key"]
        assert state.focused_word == empty and not state.changed["pronunciations"]
        SettingsState.add_word.fn(state)
        added = state.pronunciations[2]["key"]
        SettingsState.set_word.fn(state, added, "word", " Nuvia ")
        SettingsState.set_word.fn(state, added, "sayAs", "NOO-vee-ah")
        assert state.changed["pronunciations"] and state.dirty
        await drain(SettingsState.publish.fn(state))
        assert sent[-1]["conversationSettings"] == {"pronunciations": [DUTCH, NUVIA]}
        assert [row["word"] for row in state.pronunciations] == ["Gouda", "Nuvia"]
        assert not state.changed["pronunciations"] and not state.dirty

        # A removed key is never used again.
        for row in list(state.pronunciations):
            await drain(SettingsState.remove_word.fn(state, row["key"]))
        SettingsState.add_word.fn(state)
        assert state.pronunciations[0]["key"] not in {empty, added}
        await drain(SettingsState.publish.fn(state))
        assert "pronunciations" not in (sent[-1].get("conversationSettings") or {})

    asyncio.run(scenario())


def test_a_refused_word_is_named_by_its_row_and_nothing_typed_is_lost(
    monkeypatch, configuration_graph
) -> None:
    mock_settings_load(monkeypatch, {"pronunciations": [NUVIA]})
    state = SettingsState(_reflex_internal_init=True)
    issue = {
        "path": "conversationSettings.pronunciations[1].sayAs",
        "code": "configuration_invalid",
        "rule_id": "brand_entry",
    }
    refusal = {"code": "configuration_invalid", "errors": [issue]}

    async def scenario() -> None:
        await drain(SettingsState.load.fn(state))
        mock_publication(monkeypatch, state, configuration_graph, [(422, refusal)])
        SettingsState.set_section.fn(state, "text")
        SettingsState.add_word.fn(state)
        SettingsState.add_word.fn(state)
        SettingsState.set_word.fn(state, state.pronunciations[2]["key"], "word", "Brisa")
        await drain(SettingsState.publish.fn(state))
        # The empty row between them is gone, so the number is the one on the page.
        assert [row["word"] for row in state.pronunciations] == ["Nuvia", "Brisa"]
        assert "ntry 2" in state.field_errors["pronunciations"]
        assert state.section == "voice" and state.dirty

    asyncio.run(scenario())


def test_a_style_is_written_or_taken_from_an_example_and_published(
    monkeypatch, configuration_graph
) -> None:
    mock_settings_load(monkeypatch, {"speakingStyle": "Calm."})
    state = SettingsState(_reflex_internal_init=True)

    async def scenario() -> None:
        await drain(SettingsState.load.fn(state))
        sent = mock_publication(monkeypatch, state, configuration_graph, [])
        assert (state.speaking_style, state.style_length) == ("Calm.", 5)
        shown = state.reset_id
        SettingsState.set_speaking_style.fn(state, "  Warm,  clear\n\n calm. ")
        # Typing never replaces the text in the field; an example does.
        assert (state.style_length, state.reset_id, state.dirty) == (18, shown, True)
        await drain(SettingsState.publish.fn(state))
        for example in STYLE_EXAMPLES:
            shown = state.reset_id
            SettingsState.set_speaking_style.fn(state, example, True)
            assert (state.speaking_style, state.reset_id) == (example, shown + 1)
        SettingsState.set_speaking_style.fn(state, " ")
        await drain(SettingsState.publish.fn(state))
        assert sent[0]["conversationSettings"]["speakingStyle"] == "Warm,  clear calm."
        assert "conversationSettings" not in sent[1]

    asyncio.run(scenario())


def test_a_long_voice_text_leaves_room_for_fewer_words(monkeypatch) -> None:
    mock_settings_load(monkeypatch, {"pronunciations": [NUVIA]})
    state = SettingsState(_reflex_internal_init=True)

    async def scenario() -> None:
        await drain(SettingsState.load.fn(state))
        assert state.word_limit == 50
        state._overrides = state._overrides | {"voiceInstructions": "x" * 8000}
        limit = state.word_limit
        assert 1 < limit < 50
        for _ in range(60):
            SettingsState.add_word.fn(state)
        assert len(state.pronunciations) == limit

    asyncio.run(scenario())


def test_every_section_and_editable_setting_has_a_name() -> None:
    assert list(SECTION_LABELS) == list(SECTION_FIELDS)
    fields = [field for section in SECTION_FIELDS.values() for field in section]
    assert list(SETTING_LABELS) == fields
    assert all(name.strip() for name in (*SECTION_LABELS.values(), *SETTING_LABELS.values()))


def test_only_v2_channels_looks_for_voice_samples(monkeypatch) -> None:
    mock_settings_load(monkeypatch, {})
    lookups = []
    monkeypatch.setattr(
        "management_app.state.settings.clips", lambda: lookups.append("clips") or {"quartz": None}
    )

    async def lookups_after_each_load(registry, route) -> list[int]:
        """Entry, Retry and the Reload button, on the state of one console."""
        entry = next(page.bind(registry)[1] for page in registry.pages if page.route == route)
        state, counts = SettingsState(_reflex_internal_init=True), []
        lookups.clear()
        for event in (entry, SettingsState.load, SettingsState.reload):
            await drain(event.fn(state))
            assert not state.error
            shown = [card["id"] for card in state.voices if card["sample"]]
            assert shown == (["quartz"] if registry is V2 else [])
            counts.append(len(lookups))
        return counts

    assert asyncio.run(lookups_after_each_load(LEGACY, "/settings")) == [0, 0, 0]
    assert asyncio.run(lookups_after_each_load(V2, "/channels")) == [1, 2, 3]


def test_channels_stays_editable_when_the_sample_folder_cannot_be_listed(
    monkeypatch, tmp_path
) -> None:
    from management_app.api.voice_samples import clips

    mock_settings_load(monkeypatch, {})
    folder = tmp_path / "voice_samples"

    monkeypatch.setattr("management_app.state.settings.clips", lambda: clips(folder))
    state = SettingsState(_reflex_internal_init=True)
    channels_entry = next(page.bind(V2)[1] for page in V2.pages if page.route == "/channels")

    folder.mkdir()
    clip = folder / "quartz.wav"
    clip.touch()
    asyncio.run(drain(channels_entry.fn(state)))
    assert [card["id"] for card in state.voices if card["sample"]] == ["quartz"]

    clip.unlink()
    folder.rmdir()
    # A file in place of the directory causes a scan error regardless of permissions.
    folder.touch()
    asyncio.run(drain(channels_entry.fn(state)))
    assert not state.error and not state.read_only
    assert [card["id"] for card in state.voices] == [voice["id"] for voice in VOICES]
    assert not any(card["sample"] for card in state.voices)
    SettingsState.set_voice.fn(state, "quartz")
    assert state.voice == "quartz" and state.dirty


@pytest.mark.parametrize(
    ("stored", "outage"),
    [
        ({}, ("unknown", 0, "unknown")),
        (
            {"voice": "quartz", "idleTimeoutSeconds": 60, "maxOutputTokens": 512},
            ("quartz", 60, "512"),
        ),
    ],
)
def test_read_only_channels_show_only_stored_service_values_without_losing_draft(
    monkeypatch, stored, outage
) -> None:
    status = mock_settings_load(monkeypatch, stored)
    runtime = status["status"]
    state = SettingsState(_reflex_internal_init=True)

    async def scenario() -> None:
        await drain(SettingsState.enter_channels.fn(state))
        SettingsState.set_text.fn(state, "voiceGlobalPrompt", "Unpublished prompt")
        if stored:
            SettingsState.set_voice.fn(state, "nuri")
            SettingsState.set_idle.fn(state, "75")
            SettingsState.set_max_tokens.fn(state, "700")
        status["status"] = None
        await drain(SettingsState.enter_channels.fn(state))
        assert state.read_only
        assert (state.voice_name, state.idle_seconds) == outage[:2]
        assert state.reply_limit == outage[2]
        assert not state.changed["voice"]
        assert not state.changed["idleTimeoutSeconds"]
        assert not state.changed["maxOutputTokens"]
        assert not state.changed_sections["text"]
        assert state.texts["voiceGlobalPrompt"] == "Unpublished prompt"
        assert state.changed["voiceGlobalPrompt"]
        assert state.dirty

        status["status"] = runtime
        await drain(SettingsState.enter_channels.fn(state))
        assert not state.read_only
        assert state.voice_name == ("Nuri" if stored else "Marin")
        assert state.idle_seconds == (75 if stored else 120)
        assert state.reply_limit == ("700" if stored else "1024")
        assert state.changed["voice"] == bool(stored)
        assert state.changed["idleTimeoutSeconds"] == bool(stored)
        assert state.changed["maxOutputTokens"] == bool(stored)
        assert state.changed_sections["text"] == bool(stored)
        assert state.texts["voiceGlobalPrompt"] == "Unpublished prompt"

    asyncio.run(scenario())


def test_the_fitting_voice_of_a_language_is_its_own_while_the_catalog_has_it() -> None:
    from management_app.services.voice_choice import fitting_voice, own_voice

    settings = {"voice": "quartz", "languageVoices": {"German": "nuri", "French": "retired"}}
    assert own_voice(settings["languageVoices"], "German", VOICES) == VOICES[2]
    assert own_voice(settings["languageVoices"], "French", VOICES) is None
    for language, voice in {"German": "nuri", "French": "quartz", "English": "quartz"}.items():
        assert fitting_voice(settings, language, VOICES, "marin") == voice
    assert fitting_voice({}, "German", VOICES, "marin") == "marin"
    # The general voice counts only while the catalog has it, too.
    gone = settings | {"voice": "vesper"}
    for language, voice in {"German": "nuri", "French": "marin", "English": "marin"}.items():
        assert fitting_voice(gone, language, VOICES, "marin") == voice


def test_a_voice_for_a_language_is_saved_removed_and_restored(monkeypatch) -> None:
    """Every publication replaces both settings and keeps those that this page doesn't show."""
    stored = {"voice": "quartz", "laterSetting": 1}
    mock_settings_load(monkeypatch, stored)
    sent = []

    class Services:
        async def request(self, *_args, graph, **_options):
            sent.append(graph.get("conversationSettings"))
            return httpx.Response(200, json=graph, headers={"ETag": str(len(sent) + 1)})

    monkeypatch.setattr(SettingsState, "_services", lambda _state: Services())
    state = SettingsState(_reflex_internal_init=True)

    async def publish(settings: dict) -> None:
        assert state.dirty and state.changed_sections["voice"]
        await drain(SettingsState.publish.fn(state))
        assert sent[-1] == settings, state.message
        assert not state.dirty and not any(state.changed.values())

    async def scenario() -> None:
        await drain(SettingsState.enter_channels.fn(state))
        assert state.expected_language == "English"
        assert [(row["language"], row["choice"]) for row in state.language_rows] == [
            ("English", ""),
            ("German", ""),
        ]
        assert [voice["id"] for voice in state.language_rows[1]["voices"]] == ["nuri"]
        assert not state.dirty and not any(state.changed.values())

        SettingsState.set_language_voice.fn(state, "German", "nuri")
        assert state.changed["languageVoices"] and not state.changed["expectedLanguage"]
        assert state.language_rows[1]["choice"] == "nuri"
        await publish(stored | {"languageVoices": {"German": "nuri"}})

        SettingsState.set_expected_language.fn(state, "German")
        await publish(stored | {"expectedLanguage": "German", "languageVoices": {"German": "nuri"}})
        assert state.expected_language == "German"

        # An edit survives another visit, and going back to the live value removes its mark.
        SettingsState.set_language_voice.fn(state, "German", "")
        await drain(SettingsState.enter_channels.fn(state))
        assert state.language_rows[1]["choice"] == "" and state.changed["languageVoices"]
        SettingsState.set_language_voice.fn(state, "German", "nuri")
        assert not state.changed["languageVoices"]

        SettingsState.set_language_voice.fn(state, "German", "")
        SettingsState.set_expected_language.fn(state, "English")
        await publish(stored)

    asyncio.run(scenario())


def test_choices_stay_and_are_named_while_the_catalog_cannot_be_read(monkeypatch) -> None:
    stored = {"expectedLanguage": "German", "languageVoices": {"German": "nuri", "French": "old"}}
    status = mock_settings_load(monkeypatch, stored)
    runtime, status["status"] = status["status"], None
    state = SettingsState(_reflex_internal_init=True)

    def rows() -> list[tuple]:
        return [
            (row["language"], row["choice"], [voice["label"] for voice in row["voices"]])
            for row in state.language_rows
        ]

    async def scenario() -> None:
        await drain(SettingsState.enter_channels.fn(state))
        assert state.read_only
        assert rows() == [("German", "nuri", ["nuri"]), ("French", "old", ["old"])]
        assert "German" in state.languages and not any(state.changed.values())
        status["status"] = runtime
        await drain(SettingsState.enter_channels.fn(state))
        assert rows() == [
            ("English", "", ["Marin", "Quartz \u00b7 Australian, Feminine"]),
            ("German", "nuri", ["Nuri \u00b7 Feminine"]),
            ("French", "old", ["old"]),
        ]
        assert not any(state.changed.values())

    asyncio.run(scenario())


def test_channels_names_a_missing_voice_until_another_choice(monkeypatch) -> None:
    """A gone voice, one whose language is gone too, and an expected language that is gone."""
    stored = {
        "expectedLanguage": "French",
        "languageVoices": {"English": "vesper", "German": "nuri", "French": "brise"},
    }
    status = mock_settings_load(monkeypatch, stored)
    runtime, status["status"] = status["status"], None
    state = SettingsState(_reflex_internal_init=True)

    def notices() -> dict[str, str]:
        return {row["language"]: row["notice"] for row in state.language_rows if row["notice"]}

    def gone(voice: str, language: str, instead: str) -> str:
        return (
            f"The voice {voice} for {language} is no longer offered. "
            f"Calls that start in {language} use {instead} instead."
        )

    async def scenario() -> None:
        # A catalog that can't be read doesn't say that a voice is gone.
        await drain(SettingsState.enter_channels.fn(state))
        assert notices() == {} and state.language_notice == ""
        status["status"] = runtime
        await drain(SettingsState.enter_channels.fn(state))
        assert notices() == {
            "English": gone("vesper", "English", "Marin"),
            "French": gone("brise", "French", "Marin"),
        }
        assert state.language_notice == (
            "The voice catalog no longer has French. "
            "Calls still greet in French, with the voice Marin."
        )
        assert not state.dirty and not any(state.changed.values())

        SettingsState.set_voice.fn(state, "quartz")
        assert notices()["English"] == gone("vesper", "English", "Quartz")
        SettingsState.set_language_voice.fn(state, "English", "marin")
        SettingsState.set_language_voice.fn(state, "French", "")
        assert notices() == {}
        # The row stays until the change is published, so that the keyboard keeps its place.
        assert [row["language"] for row in state.language_rows] == ["English", "German", "French"]
        for language in ("German", "English"):
            SettingsState.set_expected_language.fn(state, language)
            assert state.language_notice == ""

    asyncio.run(scenario())


def test_channels_names_the_missing_general_voice_and_the_voice_that_calls_use(monkeypatch) -> None:
    stored = {
        "voice": "vesper",
        "expectedLanguage": "German",
        "languageVoices": {"English": "brise"},
    }
    status = mock_settings_load(monkeypatch, stored)
    runtime, status["status"] = status["status"], None
    state = SettingsState(_reflex_internal_init=True)
    missing = (
        "The voice vesper is no longer offered. Calls that would use it start with Marin instead. "
        "Choose another voice."
    )

    def english() -> str:
        return next(row["notice"] for row in state.language_rows if row["language"] == "English")

    async def scenario() -> None:
        # A catalog that can't be read doesn't say that a voice is gone.
        await drain(SettingsState.enter_channels.fn(state))
        assert state.read_only and state.voice_notice == "" and english() == ""
        status["status"] = runtime | {"supportedVoices": VOICES[:2]}
        await drain(SettingsState.enter_channels.fn(state))
        assert state.voice_notice == missing and state.voice_name == "vesper"
        # Where the voice of a language is missing too, calls use the default one as well.
        assert english().endswith("Calls that start in English use Marin instead.")
        assert state.language_notice.endswith("with the voice Marin.")
        assert not state.dirty and not any(state.changed.values())

        SettingsState.set_voice.fn(state, "quartz")
        assert state.voice_notice == "" and state.voice_name == "Quartz"
        assert english().endswith("Calls that start in English use Quartz instead.")
        SettingsState.set_voice.fn(state, "")
        assert state.voice_notice == ""

    asyncio.run(scenario())


def test_a_draft_with_the_missing_published_voice_has_the_notice(monkeypatch) -> None:
    mock_settings_load(monkeypatch, {"voice": "vesper"})
    state = SettingsState(_reflex_internal_init=True)

    async def scenario() -> None:
        await drain(SettingsState.enter_channels.fn(state))
        SettingsState.set_max_tokens.fn(state, "512")
        await drain(SettingsState.enter_channels.fn(state))
        assert state.dirty and state.voice_notice.startswith("The voice vesper is no longer")

    asyncio.run(scenario())


def test_a_missing_published_voice_does_not_stop_another_change(monkeypatch) -> None:
    mock_settings_load(monkeypatch, {"voice": "vesper"})
    sent = []

    class Services:
        async def request(self, *_args, **options):
            sent.append(options["graph"]["conversationSettings"])
            return httpx.Response(422, json={"errors": []})

    monkeypatch.setattr(SettingsState, "_services", lambda _state: Services())
    state = SettingsState(_reflex_internal_init=True)

    async def scenario() -> None:
        await drain(SettingsState.enter_channels.fn(state))
        SettingsState.set_max_tokens.fn(state, "512")
        await drain(SettingsState.publish.fn(state))
        assert "voice" not in state.field_errors
        assert sent[0]["voice"] == "vesper" and sent[0]["maxOutputTokens"] == 512
        # Another voice that isn't offered is still stopped before it is sent.
        SettingsState.set_voice.fn(state, "brise")
        await drain(SettingsState.publish.fn(state))
        assert state.field_errors["voice"] and len(sent) == 1

    asyncio.run(scenario())


def test_the_default_language_has_no_notice_when_the_catalog_lacks_it(monkeypatch) -> None:
    status = mock_settings_load(monkeypatch, {})
    status["status"] = status["status"] | {"supportedVoices": VOICES[2:]}
    state = SettingsState(_reflex_internal_init=True)
    asyncio.run(drain(SettingsState.enter_channels.fn(state)))
    assert state.shown_language == "English" and state.language_notice == ""


def test_a_refused_voice_for_a_language_is_shown_at_its_setting(monkeypatch) -> None:
    mock_settings_load(monkeypatch, {})

    class Services:
        async def request(self, *_args, **_options):
            path = "conversationSettings.languageVoices.German"
            return httpx.Response(422, json={"errors": [{"path": path, "code": "invalid"}]})

    monkeypatch.setattr(SettingsState, "_services", lambda _state: Services())
    state = SettingsState(_reflex_internal_init=True)

    async def scenario() -> None:
        await drain(SettingsState.enter_channels.fn(state))
        SettingsState.set_language_voice.fn(state, "German", "nuri")
        SettingsState.set_section.fn(state, "text")
        await drain(SettingsState.publish.fn(state))
        assert state.field_errors == {"languageVoices": "The voice for German is not allowed."}
        assert state.section == "voice"
        assert state.language_voices == {"German": "nuri"} and state.dirty

    asyncio.run(scenario())
