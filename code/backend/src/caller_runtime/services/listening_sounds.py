"""Sounds of a caller who only listens: they don't drop the rest of an answer (feature 587)."""

import re

# The console knows the same sounds (`turn_taking.py`); `code/contracts/listening_vectors.py` keeps
# both lists the same.
LISTENING_SOUNDS = (
    "mm mmm hm hmm hmmm mhm mhmm mm-hm mm-hmm uh-huh ah ahh aha oh ohh ok okay "
    "uhum aham hum mmh हम्म ओके ふーん へえ オーケー オッケー 음 아 오케이"
)
LISTENING_WORDS, LISTENING_MS = 2, 1000
# A longer pause between two pieces of the transcript starts something new.
PAUSE_MS = 500


def _words(text: str) -> list[str]:
    words = (re.sub(r"[\W_]+", "", word).casefold() for word in text.split())
    return [word for word in words if word]


_LISTENING = frozenset(_words(LISTENING_SOUNDS))


class CallerSounds:
    """What the caller says without a pause, joined from the pieces of the transcript."""

    def __init__(self) -> None:
        self._text = ""
        self._start = self._end = 0.0

    def only_listens(self, text: str, start_ms: float, end_ms: float) -> bool:
        """Add a piece; whether everything since the last pause is only a listening sound."""
        if not self._text or start_ms - self._end > PAUSE_MS:
            self._text, self._start, self._end = "", start_ms, end_ms
        self._text += text
        self._end = max(self._end, end_ms)
        words = _words(self._text)
        return (
            self._end - self._start <= LISTENING_MS
            and 0 < len(words) <= LISTENING_WORDS
            and _LISTENING.issuperset(words)
        )
