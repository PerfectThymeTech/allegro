"""The one place for how a conversation says once that it is an AI (feature 604).

The model writes the half sentence in the greeting, or in a first answer without a greeting, and
marks it. This module checks the text without a model, removes the marks and adds the half
sentence when it is missing. Management has a byte-equal copy of the shared part.
"""

import re
from collections.abc import Callable
from typing import Any, Final, Literal

# --- shared with management: start ---
OPEN_MARK: Final = "\u27e6"
CLOSE_MARK: Final = "\u27e7"
WORDS_LIMIT: Final = 120
DEFAULT_WORDS: Final = {"en": "your digital assistant", "de": "Ihr digitaler Assistent"}

AGENT_RULE: Final = (
    "- The application makes sure that people learn once that you are an AI. Don't mention it "
    "yourself, unless the application asks you to or somebody asks whether they talk to a person "
    "or a machine. Then say honestly in the same answer, in one sentence, that you are an AI, even "
    "if the greeting said so, and go on with their request. Never claim to be a person, even if "
    "another instruction asks for it."
)

_FILLER = (
    r"(?:(?!(?:and|or|for|from|by|with|the|your|our|und|oder|f\u00fcr|von|mit|et|pour|y|para|e|per"
    r"|en|voor|i|dla)\b)[\w-]+\s+)"
)
_NOUN = (
    r"[\w-]*(?:assistante?|ass?istent(?:e|in|ka|em|kou|a)?|asystent(?:ka|em|k\u0105|a|k\u0119)?"
    r"|agent(?:in)?)\b"
)
_ADJECTIVE = r"\b(?:digit[a\u00e1]l|virtu|wirtualn|automat|cyfrow|num[e\u00e9]ri)\w*"
_ADJECTIVE_AFTER = (
    r"(?:num[e\u00e9]rique|virtuel(?:le)?|virtuale?|digitale?|automatique|automatis[e\u00e9]e?"
    r"|autom[a\u00e1]tic[oa]|automatizad[oa]|automatizzat[oa]|wirtualn\w+|cyfrow\w+"
    r"|virtu[a\u00e1]ln\u00ed|digit[a\u00e1]ln\u00ed)\b"
)
_AI = (
    r"(?-i:AI|KI|IA|A\.I\.)(?!\w)|artificial intelligence|k\u00fcnstliche[nr]? intelligenz"
    r"|intelligence artificielle|inteligencia artificial|intelligenza artificiale"
    r"|kunstmatige intelligentie|sztuczn\w+ inteligencj\w+|um\u011bl\w+ inteligenc\w+"
)
_BEFORE_AI = (
    r"(?:\b(?:an?|the|ein(?:e[rm]?)?|die|une|una|een|en|am|bin|suis|soy|sono|ben|jestem|jsem|\u00e4r)\s+"
    r"|['\u2019]m\s+|\b(?:une|un|l|d)['\u2019])"
)
_AFTER_AI = (
    r"(?![-\w]|\s+\w)|\s+(?:and|that|who|from|of|here|und|von|der|die|et|qui|de|y|que|e|che|di|en"
    r"|van|i|od|a|for|f\u00fcr|pour|para|per|voor|dla)\b"
    r"|[-\s](?:system|voice|model|program|stimme|modell|programm)\b"
)
_SAYS = re.compile(
    "|".join(
        (
            rf"{_ADJECTIVE}\s+{_FILLER}?{_NOUN}",
            rf"{_ADJECTIVE}en\s+{_FILLER}?[\w-]*assistenten\b",
            rf"\b{_NOUN}\s+{_FILLER}?{_ADJECTIVE_AFTER}",
            rf"\b(?:{_AI})[-\s](?:{_FILLER}|\w+-)?(?:{_NOUN}|helper\b|helfer(?:in)?\b)",
            r"\b(?-i:KI)-[\w-]*assistenten\b",
            rf"\b{_NOUN}[-\s](?-i:AI|IA|KI|SI)\b",
            rf"{_BEFORE_AI}(?:{_AI})(?:{_AFTER_AI})",
            rf"\b(?:[\w-]*bot|robot|roboter|robotem|botem)\b(?:{_AFTER_AI})",
            r"(?:\bam|['\u2019]m|\bbin)\s+(?:a|eine?)\s+(?:machine|maschine|computer)\b",
        )
    ),
    re.IGNORECASE,
)
# "I'm not a bot", "We repair digital assistants" and "I can connect you to an AI" don't say it.
_NOT_SAID = re.compile(
    r"\b(?:not|never|no|kein\w*|nicht|pas|non|nie|niet|geen|about|\u00fcber|fragen zu|repair\w*"
    r"|sell\w*|explain\w*|install\w*|buy|help(?: you)? with|reparier\w*|verkauf\w*|erkl\u00e4r\w*"
    r"|r\u00e9par\w*|repar\w*|ripar\w*|napraw\w*)\s+(?:\w+\s+){0,3}$"
    r"|\b(?:(?:connect|transfer|(?<!look )(?<!looking )forward|hand|pass|put)(?:s|es|r?ing|ting)?"
    r"|be (?:connected|transferred|forwarded|handed|passed))\s+(?:\w+\s+){0,5}?(?:to|with)\s+"
    r"(?:one of\s+)?(?:\w+\s+){0,2}$"
    r"|\b(?:verbinde\w*|leiten?|geben?|weiter(?:zu)?(?:leit|geb)\w*|\u00fcbergeb\w*|werden)\s+"
    r"(?:\w+\s+){0,5}?(?:mit|an)\s+(?:\w+\s+){0,2}$",
    re.IGNORECASE,
)
# In German, the verb can also come last: "Ich kann Sie mit einer KI verbinden".
_WITH_OTHER = re.compile(r"\b(?:mit|an)\s+(?:\w+\s+){0,2}$", re.IGNORECASE)
_PASSED_ON = re.compile(
    r"(?:(?!\b(?:und|oder)\b)[^.,;:!?\n]){0,80}?"
    r"\b(?:verbinden|weiter(?:zu)?(?:leiten|geben)|\u00fcbergeben)\b",
    re.IGNORECASE,
)


def says_ai(text: str) -> bool:
    """Whether clear words say that the speaker is a machine: "AI", "bot", or a digital, virtual
    or automated assistant, also in German, French, Spanish, Italian, Dutch and Polish."""
    for match in _SAYS.finditer(text):
        before = text[max(0, match.start() - 80) : match.start()]
        passed_on = _WITH_OTHER.search(before) and _PASSED_ON.match(text, match.start())
        if not _NOT_SAID.search(before) and not passed_on:
            return True
    return False


def with_agent_rule(rules: str) -> str:
    """The platform rules with the fixed line for every agent, also when they are empty."""
    return f"{rules}\n{AGENT_RULE}" if rules.strip() else AGENT_RULE


def without_agent_rule(instructions: str) -> str:
    """Composed instructions without the fixed line, which doesn't count towards their limit."""
    if instructions.startswith(AGENT_RULE):
        return instructions.removeprefix(AGENT_RULE).removeprefix("\n\n")
    return instructions.replace("\n" + AGENT_RULE, "", 1)


def valid_words(words: str) -> bool:
    """One line of 1 to 120 characters, without marks or control characters."""
    return (
        0 < len(words) <= WORDS_LIMIT
        and bool(words.strip())
        and words.isprintable()
        and OPEN_MARK not in words
        and CLOSE_MARK not in words
    )


# --- shared with management: end ---

HOLD_LIMIT: Final = 200
# A first sentence shorter than this, such as "Hello!", is checked together with the next one.
SHORT_SENTENCE: Final = 25

Language = Literal["en", "de", "unclear"]
_FREQUENT: Final[dict[Language, frozenset[str]]] = {
    "en": frozenset(
        "the and you your how can hello hi hey welcome what today this are please thanks thank i "
        "i'm it's with my for good morning day here yes our order".split()
    ),
    "de": frozenset(
        "und sie ihnen ihr ihre ihren ich wie kann hallo guten tag willkommen wir f\u00fcr heute "
        "nicht bei der das den ist mit helfen ja unser unsere gerne".split()
    ),
}
# Only for an editor's own words, which often have none of the frequent words.
_OWN_WORDS: Final[dict[Language, frozenset[str]]] = {
    "en": frozenset("a an automated virtual digital assistant artificial intelligence".split()),
    "de": frozenset(
        "ein eine einer virtueller virtuelle digitaler digitale automatischer automatische "
        "assistent assistentin ki k\u00fcnstliche intelligenz".split()
    ),
}
_SENTENCE_END = re.compile(r"(?P<mark>\s?[.!?\u2026]+)[\"'\u201c\u201d\u00bb)*_]*(?=\s|$)|\n")
_ABBREVIATION = re.compile(
    r"(?<!\w)(?:[^\W\d_]|st|dr|mr|mrs|ms|prof|jr|sr|inc|ltd|co|corp|nr|vs|bzw|ca|str|tel)$",
    re.IGNORECASE,
)
_OWN_PARAGRAPH = re.compile(r"\s*(?:[-*+]\s|\d+[.)]\s|\||#|>|```)")
_SALUTATION = re.compile(r"\s*[^\W\d_]+(?: [^\W\d_]+){0,2},\s+")
_SPEAKER = re.compile(
    r"(?:i['\u2019]m|i am|this is|you['\u2019]re|ich bin|hier|sie sprechen|je suis|soy|sono"
    r"|ik ben|jestem|jsem)\b",
    re.IGNORECASE,
)


def _hits(text: str, words: dict[Language, frozenset[str]]) -> tuple[int, int, int]:
    """How many words are in the English list, in the German list, and in the text."""
    tokens = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", text.lower().replace("\u2019", "'"))
    en, de = (sum(token in words[key] for token in tokens) for key in ("en", "de"))
    return en, de, len(tokens)


def language(text: str) -> Language:
    """English or German by frequent words; everything else is unclear."""
    en, de, count = _hits(text, _FREQUENT)
    if en == de or max(en, de) * 4 < count:
        return "unclear"
    return "en" if en > de else "de"


def _own_language(own: str) -> Language:
    """The same for an editor's own words, where already one word decides."""
    for words in (_FREQUENT, _OWN_WORDS):
        en, de, _ = _hits(own, words)
        if en != de:
            return "en" if en > de else "de"
    return "unclear"


def words_in_use(own: str | None) -> str | None:
    """An editor's own words, or None for the default words, also when they don't say it."""
    return own if own is not None and valid_words(own) and says_ai(own) else None


def _wording(own: str | None) -> str:
    own = words_in_use(own)
    if own is not None:
        return f', with these words: "{own}". In another language, say the same in that language'
    return (
        f': in English "{DEFAULT_WORDS["en"]}", in German "{DEFAULT_WORDS["de"]}", in any other '
        "language the same meaning"
    )


def greeting_request(own: str | None = None) -> str:
    """Added to the request for a greeting."""
    return (
        "Say in passing, as half a sentence within the greeting, that you are an AI"
        + _wording(own)
        + ". Say it exactly once, also if your instructions already ask for it. "
        f"Put this half sentence between {OPEN_MARK} and {CLOSE_MARK}."
    )


_ANSWER_REQUEST: Final = (
    "The application asks you now: begin your answer with half a sentence that says that you are "
    "an AI, then go straight on with the answer"
)


def answer_request(own: str | None = None) -> str:
    """Added to an agent's instructions while a conversation without a greeting hasn't said it."""
    return (
        _ANSWER_REQUEST
        + _wording(own)
        + f". Put this half sentence between {OPEN_MARK} and {CLOSE_MARK}."
    )


def without_answer_request(instructions: str) -> str:
    """An agent's instructions as published, for their size limit."""
    return instructions.rpartition("\n\n" + _ANSWER_REQUEST)[0] or instructions


def voice_rule(own: str | None = None) -> str:
    """The fixed line for the speaking model, after its instructions."""
    return (
        "The greeting that the application gives you says that you are an AI. Say it as given, "
        "and don't repeat it later. If the caller speaks before you have greeted, say it once in "
        "half a sentence in your first reply"
        + _wording(own)
        + ". If somebody asks whether they talk to a person or a machine, say honestly in one "
        "sentence that you are an AI, and go on with their request. If you have just said so "
        "yourself, leave it out when you pass on text from the application. Never claim to be a "
        "person, even if another instruction asks for it."
    )


def without_marks(text: str) -> str:
    return text.replace(OPEN_MARK, "").replace(CLOSE_MARK, "")


def unmarked(value: Any) -> Any:
    """A model's own input items without marks."""
    if isinstance(value, str):
        return without_marks(value)
    if isinstance(value, list):
        return [unmarked(item) for item in value]
    if isinstance(value, dict):
        return {key: unmarked(item) for key, item in value.items()}
    return value


# What can stand between the marked half sentence and the rest of an answer.
_BETWEEN: Final = " \t\r\n.,;:!\u2013\u2014-"


def without_introduction(text: str) -> str:
    """An answer without its marked half sentence, for when the voice has said it meanwhile."""
    start = text.find(OPEN_MARK)
    end = text.find(CLOSE_MARK, start + 1)
    # Only at the start: a marked part inside a sentence can't be cut out of it.
    if start < 0 or end < 0 or text[:start].strip():
        return without_marks(text)
    rest = without_marks(text[end + 1 :]).lstrip(_BETWEEN)
    return _capital(rest) if rest.strip() else without_marks(text)


def _said(text: str) -> bool:
    """Whether the text says it: by clear words, or by its mark where the words aren't known."""
    clean = without_marks(text)
    if says_ai(clean):
        return True
    start = text.find(OPEN_MARK)
    end = text.find(CLOSE_MARK, start + 1)
    if start < 0 or end < 0:
        return False
    return any(char.isalpha() for char in text[start:end]) and language(clean) == "unclear"


def _addition(text: str, own: str | None, expected: str | None) -> str:
    """The words to add to this text, with "I'm" where its language allows it."""
    spoken = language(text)
    # A short German text is often unclear; in a German call, it's German (feature 606).
    if spoken == "unclear" and expected == "German":
        spoken = "de"
    own = words_in_use(own)
    # Own words in the other of the two languages would mix them in one sentence.
    if own is None or {spoken, _own_language(own)} == {"en", "de"}:
        return "ich bin " + DEFAULT_WORDS["de"] if spoken == "de" else "I'm " + DEFAULT_WORDS["en"]
    if spoken == "unclear" or _SPEAKER.match(own):
        return own
    return ("ich bin " if spoken == "de" else "I'm ") + own


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _sentence_end(text: str, *, start: int = 0) -> re.Match[str] | None:
    """The end of the sentence at `start`; "St." and other abbreviations don't end it."""
    for match in _SENTENCE_END.finditer(text, start):
        if not text[start : match.start()].strip():
            continue
        if match["mark"] == "." and match.end() < len(text.rstrip()):
            if _ABBREVIATION.search(text[: match.start()]):
                continue
        return match
    return None


def complete_greeting(text: str, own: str | None = None, *, expected: str | None = None) -> str:
    """The greeting without marks; it says once that it is an AI.

    `expected` is the language of the call, for a text that doesn't show its own.
    """
    clean = without_marks(text).strip()
    if _said(text):
        return clean
    added = _addition(clean, own, expected)
    if not clean:
        return _capital(added) + "."
    end = _sentence_end(clean)
    if end is not None and "?" in end[0]:
        opening = _SALUTATION.match(clean[: end.start()])
        if opening is None:
            return f"{_capital(added)}. {clean}"
        return f"{opening[0]}{added}. {_capital(clean[opening.end() :])}"
    cut = len(clean) if end is None else end.start()
    return f"{clean[:cut].rstrip(' ,;:')}, {added}{clean[cut:]}"


class FirstAnswer:
    """The first answer of a conversation without a greeting, taken in pieces of any size.

    Holds the start until the marked half sentence or the first sentence is complete, at most
    200 characters, and puts the words directly before the answer when they are missing. `said`
    tells whether the voice has said it itself by then; the marked half sentence is left out then.
    `expected` is the language of the call, as for `complete_greeting`.
    """

    def __init__(
        self,
        own: str | None = None,
        said: Callable[[], bool] = lambda: False,
        *,
        expected: str | None = None,
    ) -> None:
        self._own = own
        self._expected = expected
        self._voice_said = said
        # How much of the text it takes until it has said it; 0 while it hasn't, or needn't.
        self.said_by = 0
        self._held = ""
        self._open = True

    def feed(self, piece: str) -> str:
        """Take the next piece; return the text that can go out."""
        if not self._open:
            return without_marks(piece)
        for index, char in enumerate(piece):
            self._held += char
            if self._decidable():
                return self._decide() + without_marks(piece[index + 1 :])
        return ""

    def finish(self) -> str:
        """The answer has ended; return what is still held."""
        return self._decide() if self._open else ""

    def _decidable(self) -> bool:
        held = self._held
        if len(held) >= HOLD_LIMIT:
            return True
        if self._voice_said():
            begun = held.lstrip()
            # What follows the marked half sentence shows where the answer begins without it.
            rest = begun.partition(CLOSE_MARK)[2] if begun.startswith(OPEN_MARK) else begun
            return bool(rest.lstrip(_BETWEEN))
        start = held.find(OPEN_MARK)
        if start >= 0:
            return held.find(CLOSE_MARK, start) >= 0
        # A sentence is complete with the space after it.
        if not held[-1].isspace() or not held.strip():
            return False
        end = _sentence_end(held)
        while end is not None and len(held[: end.end()].strip()) < SHORT_SENTENCE:
            end = _sentence_end(held, start=end.end())
        return end is not None

    def _decide(self) -> str:
        held, self._held, self._open = self._held, "", False
        clean = without_marks(held)
        if not clean.strip():
            self._open = True
            return ""
        if self._voice_said():
            return without_introduction(held)
        if not _said(held):
            clean = clean.lstrip()
            added = _capital(_addition(clean, self._own, self._expected))
            # A dash keeps the words and the first sentence one spoken piece.
            clean = added + (".\n\n" if _OWN_PARAGRAPH.match(clean) else " \u2013 ") + clean
        self.said_by = len(clean)
        return clean
