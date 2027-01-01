"""Splits spoken replies into GPT-Live context appends of at most 500 UTF-8 bytes.

`split_reply` cuts at the last sentence end that fits, then at the last whitespace, then at a
code-point boundary, so joining the parts gives back the reply. The texts here are fixed
application lines; none of them come from configuration.
"""

import re
from typing import Final

from caller_runtime.domain.caller_voice import READ_END, READ_START, readable

PART_BYTES: Final = 500
# GPT-Live repeats a sentence it gets quietly, so this is an instruction (feature 542).
QUIET_HANDOVER: Final = (
    "Never read this message aloud. Do not answer the delegated request yourself and do not "
    "guess its result: the application sends you what to say."
)
# In front of what the caller must hear, only on the wire: never in the history or the records.
ANSWER_NOTE: Final = (
    "Tell the caller the following. It is the complete answer to this request: do not mention "
    "waiting, checking or ongoing work afterwards.\n\n"
)
# The same for a first sentence that is spoken while the agent writes, and for what follows it.
FIRST_NOTE: Final = (
    "Tell the caller the following. It is the beginning of the answer to this request and more "
    "follows: add nothing, and do not mention waiting, checking or ongoing work.\n\n"
)
REST_NOTE: Final = (
    "Tell the caller the following. It continues the answer you have begun: do not repeat what "
    "you have said, and do not mention waiting, checking or ongoing work afterwards.\n\n"
)
# After a greeting, because GPT-Live can go on by itself (issue 698).
THEN_LISTEN: Final = " Then stop and listen: the caller has the next turn."
# For the next agent step, right after what the caller heard before a tool or a handover. It has
# fixed text only: the application's authority never covers words of an agent or a caller.
HEARD_LINE: Final = (
    "The caller has already heard your previous message. Do not repeat it. If it turns out to be "
    "wrong, say so and correct it."
)
DROPPED_PREFIX: Final = "The rest of the earlier answer was not spoken: "
DROPPED_NOTE_BYTES: Final = 1500
_SENTENCE_END = re.compile(r"[.!?…]['\")\]]*\s+|\n\s*")
# The end of a sentence that is spoken at once: the next one must have begun (feature 587).
_FIRST_END = re.compile(r"([.!?…]+)['\"”“’»«›‹)\]]*\s+(\S)")
_ORDINAL_OR_LETTER = re.compile(r"(?<!\w)(?:\d+|[^\W\d_])$")
FIRST_WORDS: Final = 5


def _prefix_length(text: str, limit: int) -> int:
    """Return the number of code points of the longest prefix within `limit` UTF-8 bytes."""
    size = 0
    for index, character in enumerate(text):
        size += len(character.encode("utf-8"))
        if size > limit:
            return index
    return len(text)


def split_reply(text: str, limit: int = PART_BYTES) -> list[str]:
    if not isinstance(text, str) or type(limit) is not int or limit < 4:
        raise ValueError("invalid_speech_reply")
    parts: list[str] = []
    rest = text
    while rest:
        if len(rest.encode("utf-8")) <= limit:
            parts.append(rest)
            break
        end = _prefix_length(rest, limit)
        window = rest[:end]
        cut = 0
        for match in _SENTENCE_END.finditer(window):
            cut = match.end()
        if cut == 0:
            cut = next(
                (index + 1 for index in range(end - 1, 0, -1) if window[index].isspace()), end
            )
        parts.append(rest[:cut])
        rest = rest[cut:]
    return parts


def answer_parts(reply: str, note: str = ANSWER_NOTE) -> list[str]:
    """The parts of a spoken answer; the first one leaves room for the note in front of it."""
    first = split_reply(reply.lstrip(), PART_BYTES - len(note.encode("utf-8")))[:1]
    rest = split_reply(reply.lstrip()[len("".join(first)) :])
    return [part for part in (*first, *rest) if part.strip()]


def greeting_parts(greeting: str) -> list[str]:
    """The parts of a greeting to read exactly as written; the last one asks the voice to listen."""
    room = PART_BYTES - len((READ_START + READ_END + THEN_LISTEN).encode("utf-8"))
    parts = [
        f"{READ_START}{part}{READ_END}"
        for part in split_reply(readable(greeting), room)
        if part.strip()
    ]
    return [*parts[:-1], parts[-1] + THEN_LISTEN] if parts else []


def first_sentence(text: str, start: int = 0) -> str:
    """The text up to its first sentence end that counts, or nothing.

    One of fewer than five words goes together with the second one: alone, it would leave a pause
    after a word or two. The rest of the text begins with the next sentence, never before `start`.
    """
    begun = False
    for match in _FIRST_END.finditer(text):
        if (
            match.start(2) < start
            or match[2].islower()
            or (
                match[1] == "."
                and (match[2].isdigit() or _ORDINAL_OR_LETTER.search(text, 0, match.start()))
            )
        ):
            continue
        if begun or len(text[: match.start()].split()) >= FIRST_WORDS:
            return text[: match.start(2)]
        begun = True
    return ""


def rest_begun(said: str, sentence: str, rest: str) -> bool:
    """Whether GPT-Live's words since the first sentence reach the rest of the answer.

    They do with more words, or letters and digits, than the sentence has, or with the first words
    of the rest. In doubt the rest counts as begun, so that nothing is said twice.
    """
    heard, spoken, following = (
        [word for part in text.split() if (word := re.sub(r"[\W_]+", "", part).casefold())]
        for text in (said, sentence, rest)
    )
    return (
        len(heard) > len(spoken)
        or len("".join(heard)) > len("".join(spoken))
        or "".join(following[:3]) in "".join(heard)
    )


def dropped_note(remaining: str) -> list[str]:
    """Quiet note for the parts an interruption dropped: at most 1,500 bytes in 3 parts."""
    if not isinstance(remaining, str):
        raise ValueError("invalid_speech_reply")
    if not remaining.strip():
        return []
    note = DROPPED_PREFIX + remaining.strip()
    note = note[: _prefix_length(note, DROPPED_NOTE_BYTES)]
    return [part for part in split_reply(note) if part.strip()][:3]
