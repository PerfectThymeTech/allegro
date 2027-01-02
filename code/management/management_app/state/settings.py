"""Settings page state: its own draft holding only `conversationSettings`.

Publishing sends the loaded active revision with only `conversationSettings` replaced, under that
revision's ETag, so unpublished graph edits never travel with it. A conflict keeps the draft and
names the newer revision. The voice catalog, defaults and limits come from the runtime status; if
the runtime cannot be reached the values are shown read-only.
"""

import asyncio
import copy
from collections.abc import AsyncIterator, Container, Iterable
from typing import Any, cast
from uuid import uuid4

import reflex as rx
from fastapi import FastAPI
from reflex.event import EventHandler, EventSpec
from reflex_base.registry import RegistrationContext

from management_app.api.configuration import CONFIRMATION_HEADER
from management_app.api.voice_samples import clips
from management_app.models.configuration import BRAND_SETTINGS
from management_app.services import default_prompts
from management_app.services.ai_introduction import (
    DEFAULT_WORDS,
    WORDS_LIMIT,
    says_ai,
    valid_words,
)
from management_app.services.brand_voice import words_that_fit
from management_app.services.configuration_validation import GRAPH_FIELDS, INTRODUCTION_UNCLEAR
from management_app.services.issue_wording import SENTENCES, sentences
from management_app.services.voice_choice import DEFAULT_LANGUAGE, own_voice
from management_app.state.editor_draft import (
    DRAFT_UNAVAILABLE,
    EditorServices,
    forget_parameter,
    personal_drafts,
)
from management_app.state.status import StatusState

Document = dict[str, Any]
IDLE_RANGE = (30, 120)
# What both settings pages say after the range (feature 584).
IDLE_HELP = (
    "For voice calls. After this long without a word, Allegro asks whether the caller is still "
    "there. It ends the call after the same time again."
)


def voice_label(voice: Document, default: str) -> str:
    """`Quartz — English (Australian), feminine`, with `(default)` on the default voice."""
    label = f"{voice['name']} \u2014 {voice['language']}"
    if voice.get("accent"):
        label += f" ({voice['accent']})"
    if voice.get("presentation"):
        label += f", {str(voice['presentation']).lower()}"
    if voice["id"] == default:
        label += " (default)"
    return label


def voice_groups(voices: list[Document], default: str) -> list[Document]:
    """The catalog grouped by language, in catalog order."""
    groups: dict[str, list[dict[str, str]]] = {}
    for voice in voices:
        groups.setdefault(str(voice["language"]), []).append(
            {"id": str(voice["id"]), "label": voice_label(voice, default)}
        )
    return [{"language": language, "voices": rows} for language, rows in groups.items()]


def voice_cards(voices: list[Document], default: str, samples: Container[str]) -> list[Document]:
    """The catalog as cards; `details` names only the accent and presentation the catalog knows.

    `samples` holds the voices that have a clip.
    """
    return [
        {
            "id": str(voice["id"]),
            "name": str(voice["name"]),
            "language": str(voice["language"]),
            "details": ", ".join(
                str(voice[key]) for key in ("accent", "presentation") if voice.get(key)
            ),
            "default": voice["id"] == default,
            "sample": voice["id"] in samples,
        }
        for voice in voices
    ]


def whole_number(text: str) -> int | None:
    """The whole number typed, or `None`; Python refuses to convert extremely long digits."""
    text = text.strip()
    try:
        return int(text) if text.isdecimal() else None
    except ValueError:
        return None


def check(values: dict[str, str], voices: set[str], max_tokens: int) -> dict[str, str]:
    """Field errors naming the allowed range; empty when every value is allowed."""
    errors: dict[str, str] = {}
    if values["voice"] not in voices:
        errors["voice"] = "Choose a voice from the list."
    for field, low, high in (
        ("maxOutputTokens", 1, max_tokens),
        ("idleTimeoutSeconds", *IDLE_RANGE),
    ):
        value = whole_number(values[field])
        if value is None or not low <= value <= high:
            errors[field] = f"Integer, {low} to {high}."
    return errors


def chosen(values: dict[str, str], defaults: Document) -> Document:
    """`conversationSettings` with only the values that differ from the environment defaults."""
    settings: Document = {}
    if values["voice"] != defaults["voice"]:
        settings["voice"] = values["voice"]
    for field in ("maxOutputTokens", "idleTimeoutSeconds"):
        if int(values[field]) != int(defaults[field]):
            settings[field] = int(values[field])
    return settings


# The editable 2.2.0 texts in page order: (field, section, label).
TEXT_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("voiceInstructions", "Voice", "Voice conversation instructions"),
    ("voicePlatformRules", "Voice", "Voice platform rules"),
    ("voiceGlobalPrompt", "Voice", "Voice global prompt"),
    ("textPlatformRules", "Text", "Text platform rules"),
    ("textGlobalPrompt", "Text", "Text global prompt"),
)


def text_overrides(stored: Document) -> dict[str, str | None]:
    """The stored value of each text, or `None` when the shipped default applies."""
    return {
        field: stored[field] if isinstance(stored.get(field), str) else None
        for field, _section, _label in TEXT_FIELDS
    }


def shown_texts(overrides: dict[str, str | None]) -> dict[str, str]:
    """What each text box shows: the stored value, or the shipped default."""
    return {
        field: value if value is not None else str(default_prompts.SHIPPED[field])
        for field, value in overrides.items()
    }


def text_errors(overrides: dict[str, str | None]) -> dict[str, str]:
    """Byte limit errors for the texts that would be stored."""
    errors: dict[str, str] = {}
    for field, value in overrides.items():
        if value is None:
            continue
        low, high = default_prompts.TEXT_LIMITS[field]
        size = len(value.encode("utf-8"))
        if size > high or size < low or (low and not value.strip()):
            errors[field] = f"{low} to {high} bytes." if low else f"At most {high} bytes."
    return errors


def publishable(overrides: dict[str, str | None], stored: Document) -> Document:
    """The stored settings with the texts replaced; a restored text is removed (absent)."""
    kept = {key: value for key, value in stored.items() if key not in dict(overrides)}
    return kept | {field: value for field, value in overrides.items() if value is not None}


def stored_quiet(stored: Document) -> bool | None:
    """The stored `quietHandover`, or `None` when absent (the default, on)."""
    value = stored.get("quietHandover")
    return value if isinstance(value, bool) else None


def with_quiet(settings: Document, quiet: bool | None) -> Document:
    """Settings with `quietHandover` stored, or removed when it is back to the default."""
    rest = {key: value for key, value in settings.items() if key != "quietHandover"}
    return rest if quiet is None else rest | {"quietHandover": quiet}


def with_announce(settings: Document, announce: bool) -> Document:
    """Settings with `announceAgentChanges: true`, or without it when off, the default (2.3.0)."""
    rest = {key: value for key, value in settings.items() if key != "announceAgentChanges"}
    return (rest | {"announceAgentChanges": True}) if announce else rest


LANGUAGE_SETTINGS = ("expectedLanguage", "languageVoices")


def language_settings(expected: str, voices: dict[str, str]) -> Document:
    """Both language settings; one that chooses nothing is `None` and isn't stored."""
    return {
        "expectedLanguage": expected if expected != DEFAULT_LANGUAGE else None,
        "languageVoices": dict(voices) or None,
    }


def stored_languages(stored: Document) -> tuple[str, dict[str, str]]:
    """The expected language and the voices for single languages that the settings hold."""
    return (
        str(stored.get("expectedLanguage") or DEFAULT_LANGUAGE),
        dict(stored.get("languageVoices") or {}),
    )


def word_row(entry: Document) -> dict[str, str]:
    """One entry of the pronunciation list with a key of its own, which opens new text fields."""
    texts = {name: entry.get(name) or "" for name in ("word", "sayAs", "language")}
    return {"key": uuid4().hex, **texts}


def one_line(style: str) -> str:
    """A pasted text of several lines as one; everything inside a line stays."""
    return " ".join(line.strip() for line in style.splitlines() if line.strip())


def brand_settings(rows: list[dict[str, str]], style: str) -> Document:
    """Both as they are stored: one that says nothing is `None`, and empty rows don't count."""
    entries = []
    for row in rows:
        entry = {"word": row["word"].strip(), "sayAs": row["sayAs"].strip()}
        if any(entry.values()):
            entries.append(entry | ({"language": row["language"]} if row["language"] else {}))
    return {"pronunciations": entries or None, "speakingStyle": one_line(style) or None}


def stored_brand(stored: Document) -> tuple[list[dict[str, str]], str]:
    rows = [word_row(entry) for entry in stored.get("pronunciations") or []]
    return rows, stored.get("speakingStyle") or ""


def language_rows(
    catalog: list[Document], choices: dict[str, str], live: Iterable[str], otherwise: str
) -> list[Document]:
    """One row per language, in catalog order, then those that only `live` or `choices` has.

    A chosen voice that isn't offered for its language stays in the list, so that it is named, and
    a notice says that calls use the voice `otherwise`. The languages with a `live` choice stay
    until the next publication, so that removing a choice doesn't remove its row at once.
    """
    rows = []
    languages = (str(voice["language"]) for voice in catalog)
    for language in dict.fromkeys([*languages, *live, *choices]):
        choice, own = choices.get(language, ""), own_voice(choices, language, catalog)
        voices = [
            {
                "id": voice["id"],
                "label": " \u00b7 ".join(filter(None, (voice["name"], voice["details"]))),
            }
            for voice in catalog
            if voice["language"] == language
        ]
        name = str(own["name"]) if own else choice
        if choice and choice not in {voice["id"] for voice in voices}:
            voices.append({"id": choice, "label": name})
        rows.append(
            {
                "language": language,
                "choice": choice,
                "voices": voices,
                "name": name,
                "offered": own is not None,
                "notice": (
                    f"The voice {choice} for {language} is no longer offered. "
                    f"Calls that start in {language} use {otherwise} instead."
                    if catalog and choice and own is None
                    else ""
                ),
                "sample": own is not None and own["sample"],
            }
        )
    return rows


def stored_words(stored: Document) -> str:
    """The stored `aiIntroduction`; empty when absent (the default words)."""
    value = stored.get("aiIntroduction")
    return value if isinstance(value, str) else ""


def own_words(text: str) -> str | None:
    """The editor's words for "your digital assistant"; `None` when the default words apply."""
    words = text.strip()
    return words if words and words not in DEFAULT_WORDS.values() else None


def with_introduction(settings: Document, words: str | None) -> Document:
    """Settings with own words for `aiIntroduction`, or without it for the default words (2.4.0)."""
    rest = {key: value for key, value in settings.items() if key != "aiIntroduction"}
    return rest if words is None else rest | {"aiIntroduction": words}


def introduction_errors(words: str | None) -> dict[str, str]:
    """Why own words cannot be stored: their form, or that they don't say that it is an AI."""
    if words is None:
        return {}
    if not valid_words(words):
        form = f"One line of 1 to {WORDS_LIMIT} characters, without \u27e6 or \u27e7."
        return {"aiIntroduction": form}
    return {} if says_ai(words) else {"aiIntroduction": SENTENCES[INTRODUCTION_UNCLEAR]}


def needs_confirmation(overrides: dict[str, str | None], stored: Document) -> bool:
    """Platform rules or voice instructions differ from the active revision (FR-030, FR-037)."""
    return any(
        overrides.get(field) != (stored.get(field) if isinstance(stored.get(field), str) else None)
        for field in default_prompts.CONFIRMED_SETTINGS
    )


# The sections of the Console v2 Channels page and the settings each one holds.
SECTION_FIELDS: dict[str, tuple[str, ...]] = {
    "voice": (
        "voice",
        "pronunciations",
        "speakingStyle",
        "expectedLanguage",
        "languageVoices",
        "idleTimeoutSeconds",
        "quietHandover",
        "voiceInstructions",
        "voicePlatformRules",
        "voiceGlobalPrompt",
    ),
    "text": ("maxOutputTokens", "textPlatformRules", "textGlobalPrompt"),
    "handovers": ("announceAgentChanges",),
    "introduction": ("aiIntroduction",),
    "service": (),
}
# The names the Channels page and the "Jump to" dialog show for them.
SECTION_LABELS = {
    "voice": "Voice",
    "text": "Text",
    "handovers": "Handovers",
    "introduction": "Introduction",
    "service": "Service",
}
SETTING_LABELS = {
    "voice": "Voice",
    "pronunciations": "Pronunciation",
    "speakingStyle": "Speaking style",
    "expectedLanguage": "Expected language",
    "languageVoices": "Voices for single languages",
    "idleTimeoutSeconds": "Idle timeout",
    "quietHandover": "Quiet update on delegation",
    "voiceInstructions": "Frontend model instructions",
    "voicePlatformRules": "Voice platform rules",
    "voiceGlobalPrompt": "Voice global prompt",
    "maxOutputTokens": "Reply length limit",
    "textPlatformRules": "Text platform rules",
    "textGlobalPrompt": "Text global prompt",
    "announceAgentChanges": "Announce agent changes",
    "aiIntroduction": "Introduction as an AI",
}
ALL_LANGUAGES = "All"
ADD_WORD = "channels-add-word"
# What both pages say about the introduction as an AI (feature 604).
INTRODUCTION_FIXED = (
    "Every conversation says once at the start that Allegro is an AI. It can't be switched off."
)
INTRODUCTION_HONEST = (
    "A rule for honest answers is always added: when somebody asks whether they talk to a person "
    "or a machine, Allegro says that it is an AI."
)
INTRODUCTION_HELP = (
    f"Your own words, in one line of at most {WORDS_LIMIT} characters. "
    "Leave it empty to use the default words."
)
INTRODUCTION_DEFAULTS = (
    f'Default words: "{DEFAULT_WORDS["en"]}" in English, "{DEFAULT_WORDS["de"]}" in German.'
)
INTRODUCTION_OWN = f"Own words, in place of the defaults. {INTRODUCTION_DEFAULTS}"


def section_with_error(errors: dict[str, str]) -> str:
    """The first section holding a refused setting; empty when there is none."""
    return next(
        (name for name, fields in SECTION_FIELDS.items() if any(f in errors for f in fields)), ""
    )


def changed_fields(
    values: dict[str, str],
    overrides: dict[str, str | None],
    quiet: bool | None,
    announce: bool,
    languages: Document,
    introduction: str,
    brand: Document,
    stored: Document,
    defaults: Document,
) -> dict[str, bool]:
    """Whether each setting differs from what is live: the stored value, or else the default.

    A setting whose live value is unknown (the service is unreachable) never counts as changed.
    """
    marks = {}
    for field, value in values.items():
        live = str(stored.get(field, defaults.get(field, "")))
        same = value == live if field == "voice" else whole_number(value) == whole_number(live)
        marks[field] = live != "" and not same
    shown, live_texts = shown_texts(overrides), shown_texts(text_overrides(stored))
    marks |= {field: shown[field] != live_texts[field] for field in shown}
    marks["quietHandover"] = (quiet is not False) != (stored_quiet(stored) is not False)
    marks["announceAgentChanges"] = announce != (stored.get("announceAgentChanges") is True)
    live_languages = language_settings(*stored_languages(stored))
    marks |= {field: languages[field] != live_languages[field] for field in LANGUAGE_SETTINGS}
    marks["aiIntroduction"] = own_words(introduction) != own_words(stored_words(stored))
    live_brand = brand_settings(*stored_brand(stored))
    marks |= {field: brand[field] != live_brand[field] for field in BRAND_SETTINGS}
    return marks


class SettingsState(rx.State):
    loading: bool = False
    error: str = ""
    read_only: bool = True
    busy: bool = False
    voice: str = ""
    max_tokens: str = ""
    idle: str = ""
    field_errors: dict[str, str] = {}
    message: str = ""
    conflict: str = ""
    groups: list[Document] = []
    # The Channels page: voice cards, the language they are filtered by and the open section.
    voices: list[Document] = []
    voice_language: str = ALL_LANGUAGES
    section: str = "voice"
    # Rises when the controls must take the server value instead of what was typed.
    reset_id: int = 0
    max_tokens_limit: int = 0
    environment: list[dict[str, str]] = []
    # Unpublished edits; a page load keeps them and their starting revision.
    dirty: bool = False
    notice_revision: int = 0
    # The modality texts as shown, and whether each one is the shipped default.
    texts: dict[str, str] = {}
    defaulted: dict[str, bool] = {}
    confirm_open: bool = False
    # The quiet update on delegation: shown on when the stored value is absent (FR-017).
    quiet_handover: bool = True
    quiet_default: bool = True
    # "Announce agent changes" (feature 007, FR-026): off, and absent, by default.
    announce_changes: bool = False
    # The language a call starts in, and the voices chosen for single languages (feature 606).
    expected_language: str = DEFAULT_LANGUAGE
    language_voices: dict[str, str] = {}
    # Own words for the introduction as an AI (feature 604): empty while the default words apply.
    introduction: str = ""
    # The pronunciation list and the speaking style of the brand (feature 733). The focused row is
    # the one that the editor just added.
    pronunciations: list[dict[str, str]] = []
    speaking_style: str = ""
    focused_word: str = ""
    _quiet: bool | None = None
    _overrides: dict[str, str | None] = {}
    _revision: Document = {}
    _etag: str = ""
    _defaults: Document = {}
    # Set by the v2 Channels page, the only one with voice samples; Retry and reload keep it.
    _find_samples: bool = False

    def _services(self) -> EditorServices:
        api = RegistrationContext.ensure_context().app.api_transformer
        services = getattr(getattr(api, "state", None), "editor_services", None)
        if not isinstance(api, FastAPI) or not isinstance(services, EditorServices):
            raise RuntimeError("settings_unavailable")
        return services

    async def _get(self, path: str) -> Any:
        return await self._services().request(
            self.router.session.session_id, self.router.session.client_token, "GET", path=path
        )

    @rx.var
    def tokens_note(self) -> str:
        limit = self.max_tokens_limit or "the service limit"
        return (
            f"Integer, 1 to {limit}. Applies to text replies and delegated work, "
            "not to spoken output."
        )

    @rx.var
    def text_bytes(self) -> dict[str, str]:
        """`<used> of <limit> bytes` for each text box."""
        return {
            field: f"{len(value.encode('utf-8'))} of {default_prompts.TEXT_LIMITS[field][1]} bytes"
            for field, value in self.texts.items()
            if field in default_prompts.TEXT_LIMITS
        }

    @rx.var
    def voice_languages(self) -> list[str]:
        return [ALL_LANGUAGES, *dict.fromkeys(str(voice["language"]) for voice in self.voices)]

    @rx.var
    def voice_summary(self) -> str:
        """`24 voices in 8 languages`."""
        languages = len({voice["language"] for voice in self.voices})
        return (
            f"{len(self.voices)} {'voice' if len(self.voices) == 1 else 'voices'} in "
            f"{languages} {'language' if languages == 1 else 'languages'}"
        )

    def _channel_value(self, field: str, draft: str) -> str:
        if not self.read_only:
            return draft
        return str((self._revision.get("conversationSettings") or {}).get(field, ""))

    @rx.var
    def voice_name(self) -> str:
        """The chosen voice, named by its ID when the catalog does not hold it."""
        voice = self._channel_value("voice", self.voice)
        names = {voice["id"]: voice["name"] for voice in self.voices}
        return str(names.get(voice, voice)) or "unknown"

    def _languages(self) -> tuple[str, dict[str, str]]:
        if not self.read_only:
            return self.expected_language, dict(self.language_voices)
        return stored_languages(self._revision.get("conversationSettings") or {})

    @rx.var
    def shown_language(self) -> str:
        return self._languages()[0]

    @rx.var
    def languages(self) -> list[str]:
        """The languages of the catalog; the default and the chosen one can always be selected."""
        catalog = (str(voice["language"]) for voice in self.voices)
        return list(dict.fromkeys([*catalog, DEFAULT_LANGUAGE, self._languages()[0]]))

    @rx.var
    def word_languages(self) -> list[str]:
        """The languages for an entry, with those that the catalog no longer has."""
        used = (row["language"] for row in self.pronunciations if row["language"])
        return list(dict.fromkeys([*self.languages, *used]))

    @rx.var
    def style_length(self) -> int:
        return len(one_line(self.speaking_style))

    @rx.var
    def word_limit(self) -> int:
        """How many words fit beside the voice text and the style as they are on the page."""
        texts = {"voiceInstructions": self._overrides.get("voiceInstructions")}
        return words_that_fit(texts | brand_settings(self.pronunciations, self.speaking_style))

    def _otherwise(self) -> str:
        """The name of the voice that calls use without one for their language: the chosen one, or
        the default one when the catalog no longer has the chosen one."""
        names = {str(voice["id"]): str(voice["name"]) for voice in self.voices}
        voice = self._channel_value("voice", self.voice)
        if not names or voice in names:
            return self.voice_name
        default = str(self._defaults.get("voice", ""))
        return names.get(default, default)

    @rx.var
    def voice_notice(self) -> str:
        """Says that the catalog no longer has the chosen voice; empty while it can't be read."""
        voice = self._channel_value("voice", self.voice)
        offered = {voice["id"] for voice in self.voices}
        if not offered or not voice or voice in offered or voice == self._defaults.get("voice"):
            return ""
        return (
            f"The voice {voice} is no longer offered. Calls that would use it start with "
            f"{self._otherwise()} instead. Choose another voice."
        )

    @rx.var
    def language_rows(self) -> list[Document]:
        live = stored_languages(self._revision.get("conversationSettings") or {})[1]
        return language_rows(self.voices, self._languages()[1], live, self._otherwise())

    @rx.var
    def language_notice(self) -> str:
        """Says that the catalog no longer has the expected language."""
        language, choices = self._languages()
        offered = {voice["language"] for voice in self.voices}
        if not offered or language in offered or language == DEFAULT_LANGUAGE:
            return ""
        own = own_voice(choices, language, self.voices)
        return (
            f"The voice catalog no longer has {language}. Calls still greet in {language}, "
            f"with the voice {own['name'] if own else self._otherwise()}."
        )

    @rx.var
    def idle_seconds(self) -> int:
        """The idle timeout for the slider; 0 while it is unknown."""
        value = whole_number(self._channel_value("idleTimeoutSeconds", self.idle))
        return value if value is not None and IDLE_RANGE[0] <= value <= IDLE_RANGE[1] else 0

    @rx.var
    def reply_limit(self) -> str:
        value = self._channel_value("maxOutputTokens", self.max_tokens)
        return "unknown" if self.read_only and not value else value

    @rx.var
    def introduction_default(self) -> bool:
        return own_words(self.introduction) is None

    @rx.var
    def changed(self) -> dict[str, bool]:
        """Which displayed settings differ from the live revision."""
        return changed_fields(
            {
                "voice": self._channel_value("voice", self.voice),
                "maxOutputTokens": self._channel_value("maxOutputTokens", self.max_tokens),
                "idleTimeoutSeconds": self._channel_value("idleTimeoutSeconds", self.idle),
            },
            self._overrides,
            self._quiet,
            self.announce_changes,
            language_settings(*self._languages()),
            self.introduction,
            brand_settings(self.pronunciations, self.speaking_style),
            self._revision.get("conversationSettings") or {},
            self._defaults,
        )

    @rx.var
    def changed_sections(self) -> dict[str, bool]:
        return {
            name: any(self.changed.get(field, False) for field in fields)
            for name, fields in SECTION_FIELDS.items()
        }

    def _show_errors(self, errors: dict[str, str]) -> None:
        self.field_errors = errors
        self.section = section_with_error(errors) or self.section

    def _show_texts(self) -> None:
        self.texts = shown_texts(self._overrides)
        self.defaulted = {field: value is None for field, value in self._overrides.items()}
        self.quiet_handover = self._quiet is not False
        self.quiet_default = self._quiet is None

    @rx.event
    async def enter_channels(self) -> AsyncIterator[EventHandler | EventSpec | None]:
        """Load the v2 page at the `section` of its address, or else at Voice.

        Service also needs its health, which its menu button loads when a user opens it there.
        """
        section = self.router.url.query_parameters.get("section", "")
        self.section = section if section in SECTION_FIELDS else "voice"
        self._find_samples = True
        async for _update in cast(EventHandler, SettingsState.load).fn(self):
            yield None
        if section == "service":
            yield cast(EventHandler, StatusState.load)
        if section:
            yield forget_parameter("/channels", "section", section)

    @rx.event
    async def load(self) -> AsyncIterator[None]:
        self.loading, self.error, self.message, self.conflict = True, "", "", ""
        self.field_errors = {}
        yield
        try:
            keep = self.dirty and bool(self._revision)
            personal = personal_drafts(self._services())
            revision = await self._get("/draft/v1" if personal else "/v2/configuration")
            if revision.status_code != 200:
                raise ValueError("configuration_unavailable")
            status = await self._get("/v1/status")
            if status.status_code != 200:
                raise ValueError("status_unavailable")
            samples: Container[str] = ()
            if self._find_samples:
                try:
                    samples = await asyncio.to_thread(clips)
                except OSError:
                    # Keep Channels editable and show that the samples are unavailable.
                    samples = ()
            saved = None
            if personal:
                from management_app.state.drafts import DraftState

                saved = await self.get_state(DraftState)
                # Authorization may end during an await: recheck it before retaining anything.
                self._services().guard.authorize(
                    self.router.session.session_id, self.router.session.client_token
                )
            if not keep:
                self._revision = revision.json()
                if saved is not None:
                    self._revision = saved._remember("settings", self._revision)
                self._etag = revision.headers["ETag"]
                self.notice_revision = 0
            runtime = status.json().get("status")
            current = self._revision.get("conversationSettings") or {}
            if isinstance(runtime, dict):
                defaults = runtime["defaults"]
                self.read_only = False
                self.groups = voice_groups(runtime["supportedVoices"], defaults["voice"])
                self.voices = voice_cards(runtime["supportedVoices"], defaults["voice"], samples)
                self.max_tokens_limit = int(runtime["limits"]["maxOutputTokens"])
                self.environment = [
                    {"label": "Foundry service", "value": runtime["text"]["endpointHost"]},
                    {"label": "Text model deployment", "value": runtime["text"]["deployment"]},
                    {"label": "Voice model deployment", "value": runtime["voice"]["model"]},
                    {"label": "Voice region", "value": runtime["voice"]["region"]},
                ]
            else:
                defaults = {"voice": "", "maxOutputTokens": "", "idleTimeoutSeconds": ""}
                self.read_only = True
                self.groups, self.environment, self.max_tokens_limit = [], [], 0
                self.voices = []
            if self.voice_language not in {voice["language"] for voice in self.voices}:
                self.voice_language = ALL_LANGUAGES
            self._defaults = dict(defaults)
            if not keep:
                self.voice = str(current.get("voice", defaults["voice"]))
                self.max_tokens = str(current.get("maxOutputTokens", defaults["maxOutputTokens"]))
                self.idle = str(current.get("idleTimeoutSeconds", defaults["idleTimeoutSeconds"]))
                self._overrides = text_overrides(current)
                self._quiet = stored_quiet(current)
                self.announce_changes = current.get("announceAgentChanges") is True
                self.expected_language, self.language_voices = stored_languages(current)
                self.introduction = stored_words(current)
                self.pronunciations, self.speaking_style = stored_brand(current)
            self._show_texts()
            self.reset_id += 1
        except Exception:
            self._revision, self._etag, self.dirty = {}, "", False
            self.error = "Settings unavailable"
        finally:
            self.loading = False

    @rx.event
    def set_section(self, value: str) -> None:
        if value in SECTION_FIELDS:
            self.section, self.focused_word = value, ""

    @rx.event
    def set_voice_language(self, value: str) -> None:
        self.voice_language = value

    @rx.event
    def set_voice(self, value: str) -> None:
        self.voice, self.message, self.dirty = value, "", True

    @rx.event
    def set_expected_language(self, value: str) -> None:
        self.expected_language, self.message, self.dirty = value, "", True

    @rx.event
    def set_language_voice(self, language: str, value: str) -> None:
        """The voice for one language; an empty value goes back to the voice used otherwise."""
        others = {key: voice for key, voice in self.language_voices.items() if key != language}
        self.language_voices = others | ({language: value} if value else {})
        self.message, self.dirty = "", True

    @rx.event
    def set_max_tokens(self, value: str) -> None:
        self.max_tokens, self.message, self.dirty = value, "", True

    @rx.event
    def set_idle(self, value: str) -> None:
        self.idle, self.message, self.dirty = value, "", True

    @rx.event
    def set_text(self, field: str, value: str) -> None:
        if field not in self._overrides:
            return
        self._overrides = self._overrides | {field: value}
        self._show_texts()
        self.message, self.dirty = "", True

    @rx.event
    def restore_text(self, field: str) -> None:
        """Back to the shipped default: the field is removed from the published settings."""
        if field not in self._overrides:
            return
        self._overrides = self._overrides | {field: None}
        self._show_texts()
        self.reset_id += 1
        self.message, self.dirty = "", True

    @rx.event
    def set_quiet_handover(self, value: bool) -> None:
        self._quiet = bool(value)
        self._show_texts()
        self.message, self.dirty = "", True

    @rx.event
    def restore_quiet_handover(self) -> None:
        self._quiet = None
        self._show_texts()
        self.message, self.dirty = "", True

    @rx.event
    def set_announce_changes(self, value: bool) -> None:
        self.announce_changes = bool(value)
        self.message, self.dirty = "", True

    @rx.event
    def set_introduction(self, value: str) -> None:
        self.introduction, self.message, self.dirty = value, "", True

    @rx.event
    def restore_introduction(self) -> None:
        """Back to the default words: the field is removed from the published settings."""
        self.introduction, self.message, self.dirty = "", "", True
        self.reset_id += 1

    @rx.event
    def set_speaking_style(self, value: str, example: bool = False) -> None:
        """What was typed, or an example, which also has to fill the field."""
        self.speaking_style, self.message, self.dirty = value, "", True
        self.reset_id += example

    @rx.event
    def add_word(self) -> None:
        if not self.read_only and len(self.pronunciations) < self.word_limit:
            row = word_row({})
            self.pronunciations = [*self.pronunciations, row]
            self.focused_word, self.message, self.dirty = row["key"], "", True

    @rx.event
    def set_word(self, key: str, field: str, value: str) -> None:
        if field in {"word", "sayAs", "language"}:
            self.pronunciations = [
                row | {field: value} if row["key"] == key else row for row in self.pronunciations
            ]
            self.message, self.dirty = "", True

    @rx.event
    async def remove_word(self, key: str) -> AsyncIterator[EventSpec | None]:
        self.pronunciations = [row for row in self.pronunciations if row["key"] != key]
        self.focused_word, self.message, self.dirty = "", "", True
        # In a full list, the button can only take the focus after this update.
        yield None
        yield rx.set_focus(ADD_WORD)

    @rx.event
    def cancel_confirmation(self) -> None:
        self.confirm_open = False

    @rx.event
    async def publish_confirmed(self) -> AsyncIterator[None]:
        self.confirm_open = False
        async for _update in self._publish(confirmed=True):
            yield

    @rx.event
    async def publish(self) -> AsyncIterator[None]:
        async for _update in self._publish(confirmed=False):
            yield

    async def _publish(self, *, confirmed: bool) -> AsyncIterator[None]:
        if self.busy or self.read_only or not self._revision:
            return
        values = {
            "voice": self.voice,
            "maxOutputTokens": self.max_tokens,
            "idleTimeoutSeconds": self.idle,
        }
        stored = self._revision.get("conversationSettings") or {}
        # Without empty rows, a refusal counts the entries as the page shows them.
        self.pronunciations = [
            row for row in self.pronunciations if (row["word"] + row["sayAs"]).strip()
        ]
        # The voice that the settings already have doesn't stand in the way of another change.
        voices = {row["id"] for group in self.groups for row in group["voices"]}
        voices.add(stored.get("voice"))
        self._show_errors(
            check(values, voices, self.max_tokens_limit)
            | text_errors(self._overrides)
            | introduction_errors(own_words(self.introduction))
        )
        self.message, self.conflict = "", ""
        if self.field_errors:
            return
        personal = personal_drafts(self._services())
        if not personal and not confirmed and needs_confirmation(self._overrides, stored):
            # "This can break voice or text behavior. Publish anyway?"
            self.confirm_open = True
            return
        graph = {
            key: copy.deepcopy(value)
            for key, value in self._revision.items()
            if key in GRAPH_FIELDS and key != "conversationSettings"
        }
        # The server writes 2.2.0 or later only when such a field remains; otherwise the
        # stored version.
        graph["schemaVersion"] = self._revision.get("schemaVersion", "2.1.0")
        others = {
            key: value
            for key, value in stored.items()
            if key not in {*values, *LANGUAGE_SETTINGS, *BRAND_SETTINGS}
        }
        chosen_here = language_settings(self.expected_language, self.language_voices)
        chosen_here |= brand_settings(self.pronunciations, self.speaking_style)
        others |= {key: value for key, value in chosen_here.items() if value is not None}
        settings = with_announce(
            with_quiet(
                chosen(values, self._defaults) | publishable(self._overrides, others), self._quiet
            ),
            self.announce_changes,
        )
        settings = with_introduction(settings, own_words(self.introduction))
        if settings:
            graph["conversationSettings"] = settings
        if personal:
            from management_app.state.drafts import DraftState

            saved = await self.get_state(DraftState)
            graph = saved._save("settings", conversationSettings=settings)
            submitted = self._inputs()
        self.busy = True
        yield
        try:
            response = await self._services().request(
                self.router.session.session_id,
                self.router.session.client_token,
                "PUT",
                graph=graph,
                path="/draft/v1" if personal else "/v2/configuration",
                etag=self._etag,
                headers={CONFIRMATION_HEADER: "confirmed"} if confirmed else None,
            )
            if personal:
                # Authorization may end during the save: recheck it before using the response.
                self._services().guard.authorize(
                    self.router.session.session_id, self.router.session.client_token
                )
            if response.status_code == 200:
                self._revision = response.json()
                self._etag = response.headers["ETag"]
                if personal:
                    self._revision = saved._remember("settings", self._revision)
                    if self._inputs() != submitted:
                        self.message = "Newer edits are unsaved."
                        return
                self.dirty, self.notice_revision = False, 0
                self._overrides = text_overrides(self._revision.get("conversationSettings") or {})
                self._quiet = stored_quiet(self._revision.get("conversationSettings") or {})
                self.announce_changes = (self._revision.get("conversationSettings") or {}).get(
                    "announceAgentChanges"
                ) is True
                self.expected_language, self.language_voices = stored_languages(
                    self._revision.get("conversationSettings") or {}
                )
                self.introduction = stored_words(self._revision.get("conversationSettings") or {})
                self.pronunciations, self.speaking_style = stored_brand(
                    self._revision.get("conversationSettings") or {}
                )
                self._show_texts()
                self.reset_id += 1
                self.message = (
                    "Draft saved"
                    if personal
                    else (
                        f"Published revision {self._revision.get('revisionNumber', '')}. "
                        "The settings apply to conversations started from now on; "
                        "running conversations keep their values."
                    )
                )
                if personal and response.headers.get("X-Audit-Status") == "pending":
                    self.message += "; audit pending"
            elif response.status_code == 409:
                if personal:
                    self.conflict = (
                        "Draft changed. Reload to replace unsaved settings with the saved draft."
                    )
                    return
                current = await self._get("/v2/configuration")
                number = current.json().get("revisionNumber", "") if current.is_success else ""
                self.conflict = (
                    f"Revision {number} was published meanwhile. "
                    "Your settings are kept; reload to publish them on top of it."
                )
            elif personal and response.status_code == 503:
                self.message = DRAFT_UNAVAILABLE
            else:
                refused = dict(self.field_errors)
                for item in response.json().get("errors", []):
                    path, _, field = str(item.get("path", "")).rpartition(".")
                    where = str(item.get("path"))
                    brand = next((key for key in BRAND_SETTINGS if key in where), "")
                    if brand:
                        refused.setdefault(brand, sentences([item])[0])
                        continue
                    if path.endswith(".languageVoices"):
                        refused["languageVoices"] = f"The voice for {field} is not allowed."
                    if item.get("code") == INTRODUCTION_UNCLEAR:
                        refused["aiIntroduction"] = SENTENCES[INTRODUCTION_UNCLEAR]
                    elif field in {*values, *self._overrides, *LANGUAGE_SETTINGS, "aiIntroduction"}:
                        refused[field] = (
                            "This text is too long."
                            if item.get("code") == "configuration_text_too_large"
                            else "This value is not allowed."
                        )
                self._show_errors(refused)
                self.message = (
                    "Save refused. Check your settings." if personal else "Publishing refused."
                )
        except Exception:
            self.message = (
                "Save unavailable. Unsaved settings retained."
                if personal
                else "Publishing unavailable. Your settings are kept."
            )
        finally:
            self.busy = False

    def _inputs(self) -> tuple[Any, ...]:
        return (
            self.voice,
            self.max_tokens,
            self.idle,
            dict(self._overrides),
            self._quiet,
            self.announce_changes,
            self.expected_language,
            dict(self.language_voices),
            self.introduction,
            brand_settings(self.pronunciations, self.speaking_style),
        )

    @rx.event
    async def check_revision(self) -> None:
        """Background check for a newer publication; the settings draft stays as it is."""
        if not self._revision:
            return
        try:
            response = await self._get("/v2/configuration")
            if response.status_code != 200:
                return
            number = int(response.json().get("revisionNumber", 0))
            if response.headers.get("ETag") != self._etag and number > int(
                self._revision.get("revisionNumber", 0)
            ):
                self.notice_revision = number
        except Exception:
            return

    @rx.event
    async def reload(self) -> AsyncIterator[None]:
        """Take the newer revision: keep unpublished settings, refresh unchanged ones."""
        self.notice_revision = 0
        if personal_drafts(self._services()):
            self.dirty = False
        if self.dirty:
            await cast(EventHandler, SettingsState.rebase).fn(self)
            return
        async for _update in cast(EventHandler, SettingsState.load).fn(self):
            yield

    @rx.event
    async def rebase(self) -> None:
        """Take the newer active revision as the base and keep the settings being edited."""
        try:
            revision = await self._get("/v2/configuration")
            if revision.status_code != 200:
                raise ValueError("configuration_unavailable")
            self._revision, self._etag = revision.json(), revision.headers["ETag"]
            self.conflict, self.notice_revision = "", 0
        except Exception:
            self.message = "Reload unavailable. Your settings are kept."
