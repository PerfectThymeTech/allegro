"""Sounds of a caller who only listens, as both applications must know them (feature 587).

The runtime doesn't drop the rest of an answer because of one, and the console doesn't count it as
an interruption. `LISTENS` and `SPEAKS` hold what the caller says in one stretch, with its length
in milliseconds.
"""

SOUNDS = (
    "mm mmm hm hmm hmmm mhm mhmm mm-hm mm-hmm uh-huh ah ahh aha oh ohh ok okay "
    "uhum aham hum mmh हम्म ओके ふーん へえ オーケー オッケー 음 아 오케이"
)
WORDS, MILLISECONDS = 2, 1000
LISTENS = [
    ("Okay.", 300),
    ("Mm-hmm", 1000),
    ("mm HMM", 600),
    ("Oh, okay!", 700),
    ("ओके", 300),
    ("オーケー", 300),
    ("오케이", 300),
]
SPEAKS = [
    ("Stop.", 300),
    ("No", 300),
    ("Yes", 300),
    ("Okay, stop", 700),
    ("Okay okay okay", 900),
    ("Okay", 1100),
    ("Ohne Rechnung", 600),
    ("?", 300),
    ("", 300),
]
