"""Marks for sounds never reach the written conversation (feature 674, FR-007)."""

import pytest

from caller_runtime.domain.sound_marks import HELD_LIMIT, SOUNDS, SoundMarks

CASES = [
    ("[lip smack] Lemme check that.", "Lemme check that."),
    ("Okay. [Sighs] Let's see.", "Okay. Let's see."),
    ("Okay.[SIGHS] Let's see.", "Okay. Let's see."),
    ("[Lip-Smack] Sure.", "Sure."),
    ("[sigh] [cough] Yes.", "Yes."),
    ("So [laughs][coughs] yes.", "So yes."),
    ("Bye. [chuckles]", "Bye. "),
    ("[cough]", ""),
    # Everything else stays as it was.
    ("[inaudible] order", "[inaudible] order"),
    ("[background music] Hello", "[background music] Hello"),
    ("[clicks the link] and [click", "[clicks the link] and "),
    ("a [[sigh] b", "a [ b"),
    ("Press [ now, then ] or [] again.", "Press [ now, then ] or [] again."),
    ("I sigh, cough and (laugh).", "I sigh, cough and (laugh)."),
    ("Zwei  Wörter\n", "Zwei  Wörter\n"),
]


@pytest.mark.parametrize(("spoken", "written"), CASES)
def test_only_known_marks_go_however_the_words_are_split(spoken, written):
    assert SoundMarks().feed(spoken) == written
    for first in range(len(spoken) + 1):
        for second in range(first, len(spoken) + 1):
            marks = SoundMarks()
            pieces = (spoken[:first], spoken[first:second], spoken[second:])
            assert "".join(map(marks.feed, pieces)) == written
    marks = SoundMarks()
    assert "".join(map(marks.feed, spoken)) == written


@pytest.mark.parametrize("sound", sorted(SOUNDS))
def test_every_known_mark_goes(sound):
    assert SoundMarks().feed(f"Well, [{sound}] yes.") == "Well, yes."


def test_words_go_out_at_once_and_an_open_bracket_waits_only_while_it_can_be_a_mark():
    marks = SoundMarks()
    assert marks.feed("Hello [") == "Hello "
    assert marks.feed("lip ") == ""
    assert marks.feed("balm] is here") == "[lip balm] is here"
    assert marks.feed(" and [background nois") == " and "
    assert marks.feed("") == ""
    assert marks.feed("y") == "[background noisy"
    longest = "[" + max(SOUNDS, key=len)
    assert marks.feed(longest) == "" and len(longest) == HELD_LIMIT
    assert marks.feed("!") == longest + "!"
