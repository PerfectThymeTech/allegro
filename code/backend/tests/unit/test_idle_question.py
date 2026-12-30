"""When a silent caller is asked whether they are still there (feature 584)."""

import pytest

from caller_runtime.services.idle_question import QUESTION, IdleQuestion


@pytest.mark.parametrize(
    ("looks", "steps"),
    [
        (["early"], [None]),
        (["limit"], ["ask"]),
        (["limit", "early", "limit"], ["ask", None, "goodbye"]),
        (["limit", "caller", "early", "limit", "limit"], ["ask", None, "ask", "goodbye"]),
        (["caller", "limit", "limit"], ["ask", "goodbye"]),
    ],
)
def test_the_question_comes_once_before_the_goodbye(looks, steps):
    question = IdleQuestion()
    seen = []
    for look in looks:
        if look == "caller":
            question.caller()
        else:
            seen.append(question.look(reached=look == "limit"))
    assert seen == steps


def test_the_question_is_a_fixed_text_for_the_language_of_the_conversation():
    assert "still there" in QUESTION and "in the language of the conversation" in QUESTION
