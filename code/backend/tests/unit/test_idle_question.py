"""When a silent caller is asked whether they are still there (feature 584)."""

from datetime import UTC, datetime, timedelta

import pytest

from caller_runtime.services.idle_question import QUESTION, IdleQuestion, grants_a_moment

START = datetime(2026, 1, 1, tzinfo=UTC)


class Call:
    """A silent call whose idle limit is renewed when the question asks for it."""

    def __init__(self, limit: int) -> None:
        self.question = IdleQuestion()
        self.limit = limit
        self.now = 0
        self.renewed = 0

    def allegro(self, words: str, *, start_ms: float = 1000, generation: int = 1) -> None:
        self.question.allegro(words, generation=generation, start_ms=start_ms)
        self.renewed = self.now

    def caller(self, *, end_ms: float = 5000, generation: int = 1) -> None:
        self.question.caller(generation=generation, end_ms=end_ms)
        self.renewed = self.now

    def silence(self, seconds: int, *, listening: bool = True) -> list[tuple[str, int]]:
        """Look once per second; what happens, and after how many seconds of this silence."""
        steps = []
        start = self.now
        for self.now in range(start, start + seconds + 1):
            if not listening:
                self.renewed = self.now
            step = self.question.look(
                START + timedelta(seconds=self.now),
                listening=listening,
                reached=listening and self.now >= self.renewed + self.limit - 3,
            )
            if step in ("ask", "wait"):
                self.renewed = self.now
            if step in ("ask", "goodbye"):
                steps.append((step, self.now - start))
            if step == "goodbye":
                break
        return steps


def test_the_question_comes_once_before_the_goodbye():
    call = Call(30)
    call.allegro("Your bill is 20 euros.")
    assert call.silence(200) == [("ask", 27), ("goodbye", 54)]


def test_an_answer_leads_to_a_new_question_in_the_next_silence():
    call = Call(30)
    assert call.silence(30) == [("ask", 27)]
    call.caller()
    assert call.silence(200) == [("ask", 27), ("goodbye", 54)]


@pytest.mark.parametrize(
    ("sent", "steps"), [(False, [("ask", 27), ("goodbye", 54)]), (True, [("goodbye", 27)])]
)
def test_a_request_withholds_only_a_question_that_is_not_sent_yet(sent, steps):
    call = Call(30)
    assert call.silence(27) == [("ask", 27)]
    call.question.sent = sent
    call.question.request()
    assert call.question.asked is sent
    call.silence(10, listening=False)
    assert call.silence(200) == steps


@pytest.mark.parametrize(
    "words",
    [
        "No problem. Take your time.",
        "Take all the time you need.",
        "No rush at all!",
        "There's no hurry.",
        "Tell me when you're ready.",
        "Whenever you\u2019re ready.",
        "Tell me when you have it.",
        "Go on once you have it.",
        "I'm here when you've got it.",
        "I'm here once you\u2019ve got it.",
        "Sure, I'll wait.",
        "Sure, I\u2019ll wait.",
        "Lassen Sie sich Zeit.",
        "Lass dir Zeit!",
        "Nehmen Sie sich ruhig Zeit.",
        "Sie haben so viel Zeit, wie Sie brauchen.",
        "Keine Eile.",
        "Kein Stress, ich bin da.",
        "Suchen Sie in Ruhe.",
        "Gut, ich warte.",
        "Melden Sie sich, wenn Sie soweit sind.",
        "Melden Sie sich, wenn Sie so weit sind.",
        "Sag mir, wenn du soweit bist.",
        "Sag mir, wenn du so weit bist.",
        "TAKE YOUR,  time",
    ],
)
def test_allegros_answer_shows_that_the_caller_asked_for_a_moment(words):
    assert grants_a_moment(words)


@pytest.mark.parametrize(
    "words",
    [
        "",
        "No problem.",
        "No problem. Go ahead. I'm right here.",
        "One moment please, I'm checking.",
        "Einen Moment bitte, ich prüfe das.",
        "Please mistake your times.",
        "Zeitgleich wartet er.",
    ],
)
def test_other_words_do_not(words):
    assert not grants_a_moment(words)


@pytest.mark.parametrize(("limit", "asked"), [(30, 60), (45, 60), (120, 117)])
def test_a_requested_moment_lasts_at_least_60_seconds_and_the_idle_limit(limit, asked):
    call = Call(limit)
    call.allegro("Take yo")
    call.allegro("ur time.")
    assert call.silence(300) == [("ask", asked), ("goodbye", asked + limit - 3)]
    assert call.question.moment


def test_the_60_seconds_start_again_after_words_and_work():
    call = Call(30)
    call.allegro("Take your time.")
    assert call.silence(40) == []
    call.allegro(" I'm here.")
    assert call.silence(50) == []
    assert call.silence(20, listening=False) == []
    assert call.silence(65) == [("ask", 60)]


@pytest.mark.parametrize(
    ("end_ms", "generation", "asked"),
    [
        # "One moment" itself, which arrives after Allegro's answer to it.
        (900, 1, 60),
        # The caller goes on after "Take your time".
        (2500, 1, 27),
        # A new connection of GPT-Live starts its clock at zero.
        (900, 2, 27),
    ],
)
def test_words_of_the_caller_end_the_moment_unless_they_came_before_it(end_ms, generation, asked):
    call = Call(30)
    call.allegro("Take your time.", start_ms=1000)
    call.caller(end_ms=end_ms, generation=generation)
    assert call.silence(70)[0] == ("ask", asked)
    assert call.question.moment is (asked == 60)


def test_late_words_of_the_caller_keep_the_new_answer():
    call = Call(30)
    assert call.silence(27) == [("ask", 27)]
    call.allegro("Are you still there?", start_ms=30000)
    call.allegro("Take your time.", start_ms=36000)
    # "One moment", said between the two, arrives after both.
    call.caller(end_ms=34000)
    assert call.silence(70)[0] == ("ask", 60)
    assert call.question.moment


def test_words_of_a_new_connection_start_afresh():
    call = Call(30)
    call.allegro("Take your time.", start_ms=9000)
    call.allegro("Hello again.", start_ms=100, generation=2)
    assert call.silence(30) == [("ask", 27)]


def test_a_phrase_in_the_question_itself_gives_no_further_moment():
    call = Call(30)
    assert call.silence(27) == [("ask", 27)]
    call.allegro("Are you still there? Take your time.")
    assert call.silence(200) == [("goodbye", 27)]


def test_the_question_is_a_fixed_text_for_the_language_of_the_conversation():
    assert "still there" in QUESTION and "in the language of the conversation" in QUESTION
