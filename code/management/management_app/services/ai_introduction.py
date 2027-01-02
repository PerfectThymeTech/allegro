"""The words with which Allegro says that it is an AI, and the fixed line for its agents.

The runtime puts them into conversations (`caller_runtime/domain/ai_introduction.py`). Here they
check an editor's own words and show the line in the Studio. The shared part is a byte-equal copy;
a contract test in the runtime fails when the two drift apart (feature 604).
"""

import re
from typing import Final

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
