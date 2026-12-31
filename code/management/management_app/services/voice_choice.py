"""Which voice a language gets: its own, otherwise the general one, each while the catalog has it,
otherwise the default one.

The runtime decides the same at the start of a call (`call_voice` in `domain/voices.py`).
"""

from collections.abc import Iterable, Mapping
from typing import Any, Final

DEFAULT_LANGUAGE: Final = "English"


def own_voice(
    choices: Mapping[str, str], language: str, catalog: Iterable[Mapping[str, Any]]
) -> Mapping[str, Any] | None:
    """The catalog entry of the voice chosen for `language`, or `None` without an offered one."""
    chosen = choices.get(language)
    return next((voice for voice in catalog if voice["id"] == chosen), None)


def fitting_voice(
    settings: Mapping[str, Any],
    language: str,
    catalog: Iterable[Mapping[str, Any]],
    default: str,
) -> str:
    """The id of the voice that a call in `language` starts with."""
    offered = {voice["id"] for voice in catalog}
    chosen = (settings.get("languageVoices") or {}).get(language), settings.get("voice")
    return next((str(voice) for voice in chosen if voice in offered), default)
