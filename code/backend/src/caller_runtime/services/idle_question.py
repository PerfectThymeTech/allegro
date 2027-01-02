"""The one question before a silent voice call ends (feature 584).

When the idle limit is reached, the runtime first has GPT-Live ask whether the caller is still
there and goes on listening. Only when the caller stays silent for another idle limit does the
goodbye come (`session_end.py`). A caller who asked for a moment gets at least 60 seconds before
the question: the caller's last turn, such as "One moment", or Allegro's own answer, such as
"Take your time", says so (feature 713). The question is an application constant that GPT-Live
says in the conversation's language: no caller or model text reaches it.
"""

import re
from datetime import datetime, timedelta
from typing import Final, Literal

QUESTION: Final = (
    "The caller has not said anything for a while. Ask whether they are still there. Say it in "
    "one short sentence, in the language of the conversation, and then wait for their answer."
)
QUESTION_SEND_SECONDS: Final = 1.0
MOMENT: Final = timedelta(seconds=60)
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


def asks_for_a_moment(pieces: list[str]) -> bool:
    """Whether a turn of the caller has a listed phrase.

    A transcript can split a word, and its pieces can lack the space between two sentences.
    """
    turns = (_plain("".join(pieces)), _plain(" ".join(pieces)))
    return any(phrase in turn for phrase in _CALLER_PHRASES for turn in turns)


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
        # The caller's last turn: what they said since Allegro last spoke.
        self._turn: list[str] = []
        # When Allegro began each piece since that turn: the connection's number and the start on
        # its clock.
        self._spoke: list[tuple[int, float]] = []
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
        still holds. Only what Allegro began to say before these words ended is over. The words
        begin a new turn if Allegro began to speak before they began; otherwise they go on with
        the last one, also after a pause.
        """
        self._speech()
        self.asked = False
        self._words = [
            piece for piece in self._words if generation == self._generation and piece[0] >= end_ms
        ]
        began = (generation, start_ms)
        if any(spoke < began for spoke in self._spoke):
            self._turn = []
            self._spoke = [spoke for spoke in self._spoke if spoke >= began]
        self._turn.append(words)

    def request(self) -> None:
        """A request came, maybe before its words: a question that isn't sent yet is withheld.

        Only remarks fill the wait, and the next silence gets a question of its own.
        """
        if not self.sent:
            self.asked = False

    def clear(self) -> None:
        """Forget the words of both at the end of the call."""
        self._words.clear()
        self._turn.clear()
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
        ) or asks_for_a_moment(self._turn)
        if self.moment and not over:
            self._waiting = True
            return "wait"
        self._waiting = False
        self.asked, self.sent = True, False
        return "ask"
