"""What the voice is told about the brand: how it speaks and how names are said (feature 733)."""

import json
from collections.abc import Mapping
from typing import Any, Final

STYLE: Final = (
    "# Style of the brand\nSpeak like this: {}\n"
    "It decides your tone, also where the text above names another one. It changes no rule: still "
    "stop when the caller interrupts, delegate as described and say that you are an AI."
)
NAMES: Final = (
    "# Names\nSay these names as written in simple letters, with the stress on the part in "
    "capitals. Never spell them out or explain them:\n"
)


def brand_block(settings: Mapping[str, Any], language: str) -> str:
    """The style, then the names for this language and those for all; empty without either."""
    names: dict[str, str] = {}
    for wanted in (language, None):
        for entry in settings.get("pronunciations", []):
            if entry.get("language") == wanted:
                word, said = (
                    json.dumps(entry[key], ensure_ascii=False) for key in ("word", "sayAs")
                )
                names.setdefault(word.casefold(), f"- {word}: {said}")
    style = settings.get("speakingStyle")
    parts = [STYLE.format(style)] if style else []
    return "\n\n".join(parts + ([NAMES + "\n".join(names.values())] if names else []))
