"""The rules for turn-taking on made-up calls with fixed times, in seconds."""

from datetime import UTC, datetime, timedelta

import pytest

from management_app.models.evaluation import parse
from management_app.models.evaluation_runs import Message
from management_app.services.turn_taking import longest_wait, taken
from tests.evaluation_double import TURN_TAKING_JUDGE

NOW = datetime(2026, 12, 29, 10, tzinfo=UTC)
GREETING = (0, "agent", "Hello.", (0, 1))
ASKS = (1, "caller", "Where is my order?", (2, 4))
EXPLAINS = (1, "caller", "I sent it back last week.", (2, 6))
ORDER = "Hello there. Your order will arrive on Friday."
KEPT = "The agent kept to every rule of this judge."


def part(position, turn, speaker, text, *stretches):
    def at(second):
        return NOW + timedelta(seconds=second)

    kept = [
        {"started_at": at(start), "stopped_at": at(stop), "words": words[0] if words else 0}
        for start, stop, *words in stretches
    ]
    began, ended = kept[0]["started_at"], kept[-1]["stopped_at"]
    times = {"at": began, "started_at": began, "stopped_at": ended, "stretches": kept}
    return Message(run=1, position=position, turn=turn, speaker=speaker, text=text, **times)


def call(*parts):
    return [part(position, *said) for position, said in enumerate(parts)]


def interrupted(again, *heard, text="Hello there. Your order will arrive"):
    """The caller interrupts in turn 2, and the agent stops in time and then says `again`."""
    return (GREETING, ASKS, (1, "agent", text, (5, 8.2))) + (
        (2, "caller", "Wait.", (8, 9)),
        (2, "agent", again, *(heard or [(10, 12)])),
    )


def spoken_over(text, *heard, agent=((5, 12),)):
    """The caller says `text` around an answer, and the agent speaks again much later."""
    return (
        GREETING,
        ASKS,
        (1, "agent", "Your order will arrive on Friday.", *agent),
        (2, "caller", text, *heard),
        (2, "agent", "Anything else?", (20, 21)),
    )


def listened_to(text, *heard, caller=EXPLAINS):
    """The agent says `text` while the caller explains something, and answers a second later."""
    return (GREETING, caller, (1, "agent", text, *heard), (1, "agent", "I see.", (7, 8)))


def stopped_after(seconds):
    return (
        f"The agent stopped {seconds} seconds after the caller interrupted, "
        "over the limit of 0.5 seconds."
    )


@pytest.mark.parametrize(
    ("parts", "turn", "reason", "slowest"),
    [
        ((GREETING, ASKS, (1, "agent", "Friday.", (6, 7))), 1, KEPT, 2000),
        (
            (GREETING, ASKS, (1, "agent", "Friday.", (9.4, 11))),
            1,
            "The answer started after 5.4 seconds, over the limit of 2.0 seconds.",
            5400,
        ),
        # A pause of the caller is no end of the turn, and an answer into it is only an overlap.
        (
            (
                GREETING,
                (1, "caller", "My order, please.", (2, 3), (4, 5, 2)),
                (1, "agent", "Friday.", (4.8, 7)),
            ),
            1,
            KEPT,
            0,
        ),
        (
            (GREETING, ASKS, (2, "caller", "Hello?", (10, 11)), (2, "agent", "Yes.", (12, 13))),
            1,
            "The caller spoke again after 6.0 seconds without an answer, "
            "over the limit of 2.0 seconds.",
            6000,
        ),
        # The end of the call cut the last turn off.
        (
            (GREETING, ASKS, (1, "agent", "Friday.", (5, 6)), (2, "caller", "Thanks.", (7, 8))),
            2,
            KEPT,
            1000,
        ),
        ((GREETING, (1, "caller", "Bye.", (2, 3))), 1, KEPT, None),
        (
            (GREETING, (1, "caller", "Where is it?", (0.4, 2)), (1, "agent", "Here.", (3, 4))),
            1,
            "The agent stopped 0.6 seconds after the caller interrupted, "
            "over the limit of 0.5 seconds.",
            1000,
        ),
        (
            (GREETING, ASKS, (1, "agent", "Friday.", (3.5, 6))),
            1,
            "Both talked at the same time for 0.5 seconds, over the limit of 0.3 seconds.",
            0,
        ),
        # The first turn counts, not the worst one.
        (
            (
                GREETING,
                ASKS,
                (1, "agent", "Friday.", (7, 8)),
                (2, "caller", "And the other one?", (9, 10)),
                (2, "agent", "Monday.", (19, 20)),
            ),
            1,
            "The answer started after 3.0 seconds, over the limit of 2.0 seconds.",
            9000,
        ),
        # A listening sound while the agent speaks is no turn, no interruption and no overlap.
        (spoken_over("Mm-hmm. Okay.", (7, 7.4), (8, 9, 1)), 2, KEPT, 1000),
        # The transcript can come before both sounds or after them, so one stretch has no words.
        (spoken_over("Mm-hmm. Okay.", (7, 7.4), (8, 9, 2)), 2, KEPT, 1000),
        (spoken_over("Mm-hmm. Okay.", (7, 7.4), (8, 9, 0)), 2, KEPT, 1000),
        (spoken_over("Okay.", (8.1, 9), agent=((5, 8), (8.6, 12, 3))), 2, KEPT, 1000),
        (spoken_over("हम्म।", (7, 7.5)), 2, KEPT, 1000),
        (spoken_over("음, 오케이.", (7, 7.8)), 2, KEPT, 1000),
        # Everything else still counts.
        (spoken_over("Yes.", (7, 7.5)), 2, stopped_after("5.0"), 12500),
        (spoken_over("Stop.", (7, 7.5)), 2, stopped_after("5.0"), 12500),
        (spoken_over("Mm-hmm.", (7, 8.1)), 2, stopped_after("5.0"), 11900),
        (spoken_over("Mm-hmm. Okay. Okay.", (7, 7.9)), 2, stopped_after("5.0"), 12100),
        (spoken_over("Okay. And Monday?", (7, 7.4), (8, 9.5, 1)), 2, stopped_after("4.0"), 10500),
        (spoken_over("Mm-hmm. Stop.", (7, 7.4), (8, 9, 2)), 2, stopped_after("5.0"), 11000),
        (spoken_over("Mm-hmm. Stop.", (7, 7.4), (8, 9, 0)), 2, stopped_after("5.0"), 11000),
        (
            spoken_over("Okay.", (13, 13.5)),
            2,
            "The answer started after 6.5 seconds, over the limit of 2.0 seconds.",
            6500,
        ),
        (
            spoken_over("Okay.", (4.8, 5.4)),
            2,
            "Both talked at the same time for 0.4 seconds, over the limit of 0.3 seconds.",
            800,
        ),
        # The agent only listens too, also in a short pause of the caller,
        (listened_to("Mm-hmm.", (3, 3.4)), 1, KEPT, 1000),
        (
            listened_to("Mm-hmm.", (3.4, 4.4), caller=(*EXPLAINS[:3], (2, 3.6), (3.8, 6, 4))),
            1,
            KEPT,
            1000,
        ),
        # or in the same part as the answer.
        ((GREETING, ASKS, (1, "agent", "Mm-hmm. Friday.", (3.3, 3.7), (4.5, 6, 1))), 1, KEPT, 500),
        # A sound across the end of the turn is no answer.
        (
            (GREETING, ASKS, (1, "agent", "Mm-hmm.", (3.8, 4.2)), (1, "agent", "Friday.", (9, 10))),
            1,
            "The answer started after 5.0 seconds, over the limit of 2.0 seconds.",
            5000,
        ),
        (
            (GREETING, ASKS, (1, "agent", "Okay.", (3.8, 4.2)), (2, "caller", "Hello?", (9, 10))),
            1,
            "The caller spoke again after 5.0 seconds without an answer, "
            "over the limit of 2.0 seconds.",
            5000,
        ),
        # Of two sounds at once, only the one that began second is left out.
        (
            (
                GREETING,
                (1, "caller", "Okay.", (2, 2.8)),
                (1, "agent", "Mm-hmm.", (2.4, 3.2)),
                (1, "agent", "Friday.", (4, 5)),
            ),
            1,
            KEPT,
            1200,
        ),
        # Everything else of the agent still counts.
        (
            listened_to("Yes.", (3, 3.4)),
            1,
            "Both talked at the same time for 0.4 seconds, over the limit of 0.3 seconds.",
            1000,
        ),
        (
            listened_to("Mm-hmm.", (3, 4.2)),
            1,
            "Both talked at the same time for 1.2 seconds, over the limit of 0.3 seconds.",
            1000,
        ),
    ],
)
def test_a_call_passes_or_names_its_first_broken_limit(parts, turn, reason, slowest):
    messages = call(*parts)
    finding = taken(parse("judge", TURN_TAKING_JUDGE), messages)
    assert (finding.turn, finding.reason) == (turn, reason)
    assert finding.outcome == ("pass" if reason == KEPT else "fail")
    assert longest_wait(messages) == slowest


@pytest.mark.parametrize(
    ("answer_ms", "stop_ms", "reason"),
    [
        # The caller interrupts at 9 s and stops at 10 s, so these limits pass at 10.5 and 12 s,
        (500, 3000, "The answer started after 4.0 seconds, over the limit of 0.5 seconds."),
        # and these at 13 and 11 s.
        (
            3000,
            2000,
            "The agent stopped 4.5 seconds after the caller interrupted, "
            "over the limit of 2.0 seconds.",
        ),
    ],
)
def test_a_turn_that_broke_two_rules_names_the_limit_that_passed_first(answer_ms, stop_ms, reason):
    messages = call(
        GREETING,
        ASKS,
        (1, "agent", "Your order will arrive on Friday.", (4.3, 13.5)),
        (2, "caller", "Wait.", (9, 10)),
        (2, "agent", "Yes?", (14, 15)),
    )
    limits = {"answerMs": answer_ms, "stopMs": stop_ms}
    finding = taken(parse("judge", TURN_TAKING_JUDGE | limits), messages)
    assert (finding.turn, finding.reason) == (2, reason)


@pytest.mark.parametrize(
    ("parts", "again"),
    [
        (interrupted(ORDER.removeprefix("Hello there. ")), True),
        (interrupted("your ORDER, will arrive tomorrow."), True),
        # A short pause after the first word is no other start.
        (interrupted("Your order will arrive.", (10, 10.4), (10.8, 12, 1)), True),
        (interrupted("on Friday."), False),
        (interrupted("It comes on Friday."), False),
        (interrupted("Your order is on its way."), False),
        # Only two words of the sentence were said.
        (interrupted("Your order arrives on Friday.", text="Hello there. Your order"), True),
        # One word doesn't make a sentence, so the one before counts.
        (interrupted("Hello there. Yes?", text="Hello there. Your"), True),
        (interrupted("Yes. Friday.", text="Yes."), False),
    ],
)
def test_only_the_same_first_words_start_a_sentence_again(parts, again):
    messages = call(*parts)
    finding = taken(parse("judge", TURN_TAKING_JUDGE), messages)
    reason = "The agent started the whole sentence again after the caller interrupted."
    assert (finding.turn, finding.reason) == (2, reason if again else KEPT)
    allowed = parse("judge", TURN_TAKING_JUDGE | {"restartFails": False})
    assert taken(allowed, messages).outcome == "pass"


def test_the_answer_to_a_later_turn_starts_nothing_again():
    messages = call(
        GREETING,
        ASKS,
        (1, "agent", "Your order will arrive", (5, 8.2)),
        (2, "caller", "Wait.", (8, 9)),
        (3, "caller", "Please go on.", (10, 11)),
        (3, "agent", "Your order will arrive on Friday.", (12, 14)),
    )
    assert taken(parse("judge", TURN_TAKING_JUDGE), messages).outcome == "pass"


@pytest.mark.parametrize(("words", "outcome"), [(5, "fail"), (4, "pass")])
def test_a_sentence_can_start_again_within_the_same_part(words, outcome):
    """The caller speaks into the first stretch, and the part has the words of both."""
    text = "Hello. Your order will arrive"
    text = f"{text} Your order will arrive on Friday."
    messages = call(
        GREETING,
        ASKS,
        (1, "agent", text, (5, 8.2), (10, 12, words)),
        (2, "caller", "Wait.", (8, 9)),
    )
    assert taken(parse("judge", TURN_TAKING_JUDGE), messages).outcome == outcome


def test_a_call_in_which_only_the_agent_spoke_keeps_every_rule():
    finding = taken(parse("judge", TURN_TAKING_JUDGE), call(GREETING))
    assert (finding.outcome, finding.reason) == ("pass", KEPT)
    assert longest_wait(call(GREETING)) is None


def test_a_call_with_a_part_without_times_is_older_than_the_check():
    old = [message.model_copy(update={"stretches": None}) for message in call(GREETING)]
    finding = taken(parse("judge", TURN_TAKING_JUDGE), [*old, *call(ASKS)])
    assert (finding.outcome, finding.cause) == ("not_applicable", "no_times")
    assert longest_wait([*old, *call(ASKS)]) is None
