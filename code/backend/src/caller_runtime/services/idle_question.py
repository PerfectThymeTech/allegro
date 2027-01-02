"""The one question before a silent voice call ends (feature 584).

When the idle limit is reached, the runtime first has GPT-Live ask whether the caller is still
there and goes on listening. Only when the caller stays silent for another idle limit does the
goodbye come (`session_end.py`). A caller who asked for a moment gets at least 60 seconds before
the question: the caller's last turn, such as "One moment", or Allegro's own answer, such as
"Take your time", says so (feature 713). The question is an application constant that GPT-Live
says in the conversation's language: no caller or model text reaches it.
"""

import re
from collections import deque
from datetime import datetime, timedelta
from typing import Final, Literal

QUESTION: Final = (
    "The caller has not said anything for a while. Ask whether they are still there. Say it in "
    "one short sentence, in the language of the conversation, and then wait for their answer."
)
QUESTION_SEND_SECONDS: Final = 1.0
MOMENT: Final = timedelta(seconds=60)
# A pause of the caller that separates two words, also when the transcript has no space there.
WORD_PAUSE_MS: Final = 300
# Pieces kept of each side, at least 20 seconds of steady speech. In a long call, older ones go.
KEPT_PIECES: Final = 100
# Allegro's words when the caller asked for a moment.
MOMENT_PHRASES: Final = (
    "take your time",
    "time you need",
    "no rush",
    "no hurry",
    "when you're ready",
    "whenever you're ready",
    "when you have it",
    "once you have it",
    "when you've got it",
    "once you've got it",
    "I'll wait",
    "sich Zeit",
    "dir Zeit",
    "ruhig Zeit",
    "so viel Zeit",
    "keine Eile",
    "kein Stress",
    "in Ruhe",
    "ich warte",
    "soweit sind",
    "so weit sind",
    "soweit bist",
    "so weit bist",
)
# The caller's own words for it. "Moment" alone would match "at the moment", and callers also use
# "nachsehen" and "nachschauen" to ask Allegro. A caller without a phrase of either list gets the
# question at the idle limit.
CALLER_MOMENT_PHRASES: Final = (
    "one moment",
    "just a moment",
    "give me a moment",
    "one second",
    "just a second",
    "give me a second",
    "one sec",
    "just a sec",
    "just a minute",
    "give me a minute",
    "hold on",
    "hang on",
    "bear with me",
    "let me look",
    "let me find",
    "let me check",
    "I have to look",
    "I need to look",
    "einen Moment",
    "kleinen Moment",
    "Moment bitte",
    "Moment mal",
    "einen Augenblick",
    "Augenblick bitte",
    "eine Sekunde",
    "Sekunde bitte",
    "mir eine Minute",
    "ich schaue nach",
    "ich schau nach",
    "ich schaue mal nach",
    "ich schau mal nach",
    "ich sehe nach",
    "ich sehe mal nach",
    "ich muss nachsehen",
    "ich muss nachschauen",
    "muss ich nachsehen",
    "muss ich nachschauen",
    "ich suche",
)
Step = Literal["ask", "wait", "goodbye"]


def _plain(text: str) -> str:
    """Whole words only: no upper case, no punctuation, and "you're" as "youre"."""
    words = re.sub(r"['\u2019\u2018\u02bc`]", "", text.casefold())
    return f" {' '.join(re.findall(r'\w+', words))} "


_PHRASES: Final = tuple(_plain(phrase) for phrase in MOMENT_PHRASES)
_CALLER_PHRASES: Final = tuple(_plain(phrase) for phrase in CALLER_MOMENT_PHRASES)


def grants_a_moment(text: str) -> bool:
    plain = _plain(text)
    return any(phrase in plain for phrase in _PHRASES)


def asks_for_a_moment(text: str) -> bool:
    plain = _plain(text)
    return any(phrase in plain for phrase in _CALLER_PHRASES)


class IdleQuestion:
    """What a voice call does about a silent caller."""

    def __init__(self) -> None:
        self.asked = False
        # The last question went to GPT-Live.
        self.sent = False
        # The caller of the last question had asked for a moment.
        self.moment = False
        # Allegro's words since the caller last spoke, each piece with its start on the clock of
        # the GPT-Live connection `_generation`.
        self._words: list[tuple[float, str]] = []
        self._generation: int | None = None
        # The caller's words in the order they arrived. Each piece has its begin, which is the
        # connection's number and the start on its clock, and its end on that clock.
        self._heard: deque[tuple[tuple[int, float], float, str]] = deque(maxlen=KEPT_PIECES)
        # When Allegro began each piece.
        self._spoke: deque[tuple[int, float]] = deque(maxlen=KEPT_PIECES)
        self._quiet_since: datetime | None = None
        self._waiting = False

    def allegro(self, words: str, *, generation: int, start_ms: float) -> None:
        self._speech()
        if generation != self._generation:
            self._words, self._generation = [], generation
        self._words.append((start_ms, words))
        self._spoke.append((generation, start_ms))

    def caller(self, words: str, *, generation: int, start_ms: float, end_ms: float) -> None:
        """Counted words of the caller: the next silence gets a question of its own.

        The transcript lags: "One moment" can arrive after Allegro's "Take your time", which then
        still holds. Only what Allegro began to say before these words ended is over.
        """
        self._speech()
        self.asked = False
        self._words = [
            piece for piece in self._words if generation == self._generation and piece[0] >= end_ms
        ]
        self._heard.append(((generation, start_ms), end_ms, words))

    def _last_turn(self) -> str:
        """What the caller said since Allegro last spoke, in the order it was spoken.

        Transcripts can arrive in any order. Words that the caller began after Allegro began to
        speak are a new turn; a pause alone doesn't begin one.
        """
        heard = sorted(self._heard, key=lambda piece: piece[0])
        if not heard:
            return ""
        newest = heard[-1][0]
        spoke = max((began for began in self._spoke if began < newest), default=(-1, 0.0))
        text = ""
        ended = newest
        for (generation, start_ms), end_ms, words in heard:
            if (generation, start_ms) <= spoke:
                continue
            if generation != ended[0] or start_ms - ended[1] >= WORD_PAUSE_MS:
                text += " "
            text += words
            ended = (generation, end_ms)
        return text

    def request(self) -> None:
        """A request came, maybe before its words: a question that isn't sent yet is withheld.

        Only remarks fill the wait, and the next silence gets a question of its own.
        """
        if not self.sent:
            self.asked = False

    def clear(self) -> None:
        """Forget the words of both at the end of the call."""
        self._words.clear()
        self._heard.clear()
        self._spoke.clear()

    def _speech(self) -> None:
        self._quiet_since = None
        self._waiting = False

    def look(self, now: datetime, *, listening: bool, reached: bool) -> Step | None:
        """The next step, or None. `reached`: the idle limit passed while the caller could speak.

        "wait": renew the idle limit, the moment isn't over. A question counts as asked from here
        on, so a call also ends when it can't be sent.
        """
        if not (listening or reached):
            self._speech()
            return None
        self._quiet_since = self._quiet_since or now
        over = now - self._quiet_since >= MOMENT
        if not reached and not (self._waiting and over):
            return None
        if self.asked:
            return "goodbye"
        self.moment = grants_a_moment(
            "".join(words for _start, words in self._words)
        ) or asks_for_a_moment(self._last_turn())
        if self.moment and not over:
            self._waiting = True
            return "wait"
        self._waiting = False
        self.asked, self.sent = True, False
        return "ask"
