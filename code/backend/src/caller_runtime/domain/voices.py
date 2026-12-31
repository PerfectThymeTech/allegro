"""Reviewed GPT-Live voice catalog; the only voices settings may select.

Source: "Managing GPT-Live sessions, Voice options"
(https://developers.openai.com/api/docs/guides/live-conversations#voice-options), checked on
2026-11-11, plus the service default `marin`. The Realtime voices (`alloy`, `ash`, `ballad`,
`coral`, `echo`, `sage`, `shimmer`, `verse`, `cedar`) are not in the GPT-Live table and stay out.
The table names no model, so the same voices apply to every GPT-Live model.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final, Literal

Presentation = Literal["Feminine", "Masculine"]


@dataclass(frozen=True, slots=True)
class Voice:
    id: str
    name: str
    language: str
    accent: str | None
    presentation: Presentation | None

    def as_json(self) -> dict[str, str | None]:
        return {
            "id": self.id,
            "name": self.name,
            "language": self.language,
            "accent": self.accent,
            "presentation": self.presentation,
        }


DEFAULT_VOICE: Final = "marin"
DEFAULT_LANGUAGE: Final = "English"

CATALOG: Final[tuple[Voice, ...]] = (
    Voice("marin", "Marin", "English", None, None),
    Voice("quartz", "Quartz", "English", "Australian", "Feminine"),
    Voice("ripple", "Ripple", "English", "Australian", "Masculine"),
    Voice("vesper", "Vesper", "English", "British", "Masculine"),
    Voice("willow", "Willow", "English", "Irish", "Feminine"),
    Voice("stone", "Stone", "English", "Irish", "Masculine"),
    Voice("gleam", "Gleam", "English", "North American", "Feminine"),
    Voice("meridian", "Meridian", "English", "North American", "Masculine"),
    Voice("beacon", "Beacon", "English", "Filipino", "Masculine"),
    Voice("delta", "Delta", "English", "Southern U.S.", "Feminine"),
    Voice("cinder", "Cinder", "English", "Southern U.S.", "Masculine"),
    Voice("bossa", "Bossa", "Portuguese", "Brazilian", "Feminine"),
    Voice("tempo", "Tempo", "Portuguese", "Brazilian", "Masculine"),
    Voice("nuri", "Nuri", "German", None, "Feminine"),
    Voice("juni", "Juni", "German", None, "Feminine"),
    Voice("flitz", "Flitz", "German", None, "Masculine"),
    Voice("brise", "Brise", "French", None, "Feminine"),
    Voice("sillage", "Sillage", "French", None, "Masculine"),
    Voice("nira", "Nira", "Hindi", None, "Feminine"),
    Voice("harema", "Harema", "Japanese", None, "Feminine"),
    Voice("shida", "Shida", "Japanese", None, "Masculine"),
    Voice("noeul", "Noeul", "Korean", None, "Feminine"),
)


def voice_ids() -> frozenset[str]:
    return frozenset(entry.id for entry in CATALOG)


def call_voice(
    settings: Mapping[str, Any],
    *,
    named: str | None = None,
    picked: str | None,
    otherwise: str,
) -> tuple[str, str]:
    """The language and the voice that a call starts with (feature 606). The language is the one
    that the start names, then the expected one. A picked voice wins, then the voice of the
    language and the general voice, each while the catalog has it, then the environment default."""
    language: str = named or settings.get("expectedLanguage") or DEFAULT_LANGUAGE
    offered = voice_ids()
    chosen = (settings.get("languageVoices") or {}).get(language), settings.get("voice")
    fitting = next((voice for voice in chosen if voice in offered), otherwise)
    return language, picked or fitting
