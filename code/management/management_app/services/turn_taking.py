"""How an agent took its turns in a call.

Fixed rules decide from the times when each side was heard.
A sentence of a finding never quotes the call.
"""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise

from management_app.models.evaluation import TurnTakingJudge
from management_app.models.evaluation_runs import Message, Stretch
from management_app.models.judging import Finding

# So many first words of a sentence tell whether it starts again.
FIRST_WORDS = 4
# Sounds of a side that only listens, for the languages of the voices. None answers a question.
LISTENING_SOUNDS = (
    "mm mmm hm hmm hmmm mhm mhmm mm-hm mm-hmm uh-huh ah ahh aha oh ohh ok okay "
    "uhum aham hum mmh हम्म ओके ふーん へえ オーケー オッケー 음 아 오케이"
)
LISTENING_WORDS, LISTENING_TIME = 2, timedelta(seconds=1)


@dataclass(frozen=True, slots=True)
class _Heard:
    """One stretch with its words, and those of its part up to its end and from its start."""

    turn: int
    start: datetime
    stop: datetime
    words: str
    said: str
    says: str


@dataclass(frozen=True, slots=True)
class _Wait:
    turn: int
    since: datetime
    milliseconds: int
    answered: bool


def _whole(message: Message) -> list[Stretch]:
    """A part of an older call as one stretch, if it has times."""
    if message.started_at is None or message.stopped_at is None:
        return []
    return [Stretch(started_at=message.started_at, stopped_at=message.stopped_at, words=0)]


def _heard(messages: Sequence[Message], speaker: str) -> list[_Heard]:
    found = []
    for message in messages:
        if message.speaker != speaker:
            continue
        words, stretches = message.text.split(), message.stretches or _whole(message)
        if not stretches:
            continue
        ends = [stretch.words for stretch in stretches[1:]] + [len(words)]
        found += [
            _Heard(
                message.turn,
                stretch.started_at,
                stretch.stopped_at,
                " ".join(words[stretch.words : end]),
                " ".join(words[:end]),
                " ".join(words[stretch.words :]),
            )
            for stretch, end in zip(stretches, ends, strict=True)
        ]
    return sorted(found, key=lambda stretch: stretch.start)


def _milliseconds(span: timedelta) -> int:
    """To a tenth of a second, as a finding says it, so that both agree about a limit."""
    return max(0, round(span / timedelta(milliseconds=100))) * 100


def _seconds(milliseconds: int) -> str:
    return f"{milliseconds / 1000:.1f} seconds"


def _waits(callers: list[_Heard], agents: list[_Heard]) -> Iterator[_Wait]:
    """How long the caller waited in each turn. The end of the call can cut the last one off."""
    turns: dict[int, tuple[datetime, datetime]] = {}
    for said in callers:
        start, stop = turns.get(said.turn, (said.start, said.stop))
        turns[said.turn] = start, max(stop, said.stop)
    following = [start for start, _ in list(turns.values())[1:]] + [None]
    # Without a word of the caller there is no turn to wait in.
    for (turn, (start, stop)), after in zip(turns.items(), following, strict=False):
        answers = (
            answer.start
            for answer in agents
            if answer.start >= start
            and answer.stop > stop
            and (after is None or answer.start < after)
        )
        until = next(answers, None)
        if end := until or after:
            yield _Wait(turn, stop, _milliseconds(end - stop), until is not None)


def _words(text: str) -> list[str]:
    words = (re.sub(r"[\W_]+", "", word).casefold() for word in text.split())
    return [word for word in words if word]


_LISTENING = frozenset(_words(LISTENING_SOUNDS))


def spoken(messages: Sequence[Message], speaker: str) -> list[_Heard]:
    """What one side said, without its sounds of listening while the other side spoke."""
    # A short pause within a part doesn't end it, so the other side still speaks then.
    parts = [
        (message.stretches[0].started_at, message.stretches[-1].stopped_at)
        for message in messages
        if message.speaker != speaker and message.stretches
    ]

    def only_listens(said: _Heard) -> bool:
        # The transcript doesn't come in step with the sound, so a stretch can have no words of its
        # own. Then all words of its part decide.
        words = _words(said.words) or _words(f"{said.said} {said.says}")
        return (
            said.stop - said.start <= LISTENING_TIME
            and 0 < len(words) <= LISTENING_WORDS
            and _LISTENING.issuperset(words)
            and any(start < said.start < stop for start, stop in parts)
        )

    return [said for said in _heard(messages, speaker) if not only_listens(said)]


def _starts_again(before: _Heard, after: _Heard) -> bool:
    """Whether the first words of the interrupted sentence come again."""
    sentences = map(_words, re.split(r"(?<=[.!?])\s+", before.said))
    long_enough = [sentence for sentence in sentences if len(sentence) > 1]
    first = long_enough[-1][:FIRST_WORDS] if long_enough else []
    return bool(first) and _words(after.says)[: len(first)] == first


def _broken(
    judge: TurnTakingJudge, callers: list[_Heard], agents: list[_Heard]
) -> Iterator[tuple[int, datetime, str]]:
    """Each broken rule with its turn, when its limit was passed and a sentence."""

    def over(
        turn: int, since: datetime, milliseconds: int, limit: int, sentence: str
    ) -> Iterator[tuple[int, datetime, str]]:
        if milliseconds > limit:
            reason = f"{sentence.format(_seconds(milliseconds))}, over the limit of"
            yield turn, since + timedelta(milliseconds=limit), f"{reason} {_seconds(limit)}."

    for wait in _waits(callers, agents):
        sentence = (
            "The answer started after {}"
            if wait.answered
            else "The caller spoke again after {} without an answer"
        )
        yield from over(wait.turn, wait.since, wait.milliseconds, judge.answer_ms, sentence)
    following = dict(pairwise(agents))
    for said in callers:
        for answer in agents:
            if answer.start < said.start < answer.stop:
                late = _milliseconds(answer.stop - said.start)
                sentence = "The agent stopped {} after the caller interrupted"
                yield from over(said.turn, said.start, late, judge.stop_ms, sentence)
                after = following.get(answer)
                # What answers a later turn of the caller starts nothing again.
                if after and after.turn > said.turn:
                    after = None
                if judge.restart_fails and after and _starts_again(answer, after):
                    yield (
                        said.turn,
                        after.start,
                        "The agent started the whole sentence again after the caller interrupted.",
                    )
            elif said.start <= answer.start < said.stop:
                both = _milliseconds(min(said.stop, answer.stop) - answer.start)
                sentence = "Both talked at the same time for {}"
                yield from over(said.turn, answer.start, both, judge.overlap_ms, sentence)


def _measured(messages: Sequence[Message]) -> bool:
    return bool(messages) and all(message.stretches for message in messages)


def longest_wait(messages: Sequence[Message]) -> int | None:
    """The slowest answer of a call in milliseconds, if it was measured and has one."""
    if not _measured(messages):
        return None
    waits = _waits(spoken(messages, "caller"), spoken(messages, "agent"))
    return max((wait.milliseconds for wait in waits), default=None)


def taken(judge: TurnTakingJudge, messages: Sequence[Message]) -> Finding:
    """Pass or Fail for the parts of a call. A fail names the first turn that broke a rule."""
    if not _measured(messages):
        return Finding(outcome="not_applicable", cause="no_times")
    broken = _broken(judge, spoken(messages, "caller"), spoken(messages, "agent"))
    if first := min(broken, default=None):
        return Finding(outcome="fail", turn=first[0], reason=first[2])
    last = max(message.turn for message in messages)
    return Finding(outcome="pass", turn=last, reason="The agent kept to every rule of this judge.")
