"""Which voice a language gets: its own while the catalog has it, otherwise the usual one.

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
    own = own_voice(settings.get("languageVoices") or {}, language, catalog)
    return str(own["id"]) if own else str(settings.get("voice") or default)
