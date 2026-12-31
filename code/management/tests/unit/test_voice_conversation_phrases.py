"""Words wait for their sound, phrase by phrase, so each stands where it is heard."""

import asyncio

import pytest

from management_app.adapters.caller_voice_client import Words
from management_app.services.voice_conversation import Speaker
from tests.integration.test_evaluation_runs import play
from tests.unit.test_voice_conversation import call, parts_of, played
from tests.voice_double import LOUD, QUIET, Voices


def said(text, start, end):
    return ("words", Words(text, start, end))


TO_TWO = ("agent", "two")
CHECK = said("I'll check.", 1.0, 1.6)
INVOICE = said("Invoice thirty,", 2.8, 3.4)
FORTY = said(" forty is due.", 3.4, 4.0)


@pytest.mark.parametrize("early", [10, 20, 40])
@pytest.mark.parametrize(
    ("before", "after", "agent"),
    [([], [], "one"), ([TO_TWO], [], "two"), ([], [TO_TWO], "two")],
    ids=["one agent", "change before the words", "change after the words"],
)
def test_early_words_wait_for_their_sound(early, before, after, agent):
    script = [
        (30, LOUD, [CHECK]),
        (60 - early, QUIET, []),
        (early - 5, QUIET, [*before, INVOICE]),
        (5, QUIET, after),
        (60, LOUD, [FORTY]),
        (60, QUIET, []),
    ]
    assert parts_of(script) == [
        ("one", 0, 30, "I'll check."),
        (agent, 90, 150, "Invoice thirty, forty is due."),
    ]


@pytest.mark.parametrize(
    ("script", "parts"),
    [
        pytest.param(
            [
                (30, LOUD, []),
                (20, QUIET, [CHECK]),
                (40, QUIET, []),
                (50, LOUD, []),
                (10, LOUD, [INVOICE, FORTY]),
                (60, QUIET, []),
            ],
            [(0, 30, "I'll check."), (90, 150, "Invoice thirty, forty is due.")],
            id="words after their sound",
        ),
        pytest.param(
            [
                (30, LOUD, [CHECK, INVOICE, FORTY, said("Anything else?", 5.2, 5.8)]),
                (55, QUIET, []),
                (60, LOUD, []),
                (55, QUIET, []),
                (30, LOUD, []),
                (60, QUIET, []),
            ],
            [
                (0, 30, "I'll check."),
                (85, 145, "Invoice thirty, forty is due."),
                (200, 230, "Anything else?"),
            ],
            id="three sentences far ahead",
        ),
        pytest.param(
            [
                (30, LOUD, [INVOICE, said(" forty is due.", 3.8, 4.4), said("Bye.", 5.6, 6.0)]),
                (20, QUIET, []),
                (30, LOUD, []),
                (55, QUIET, []),
                (20, LOUD, []),
                (60, QUIET, []),
            ],
            [(0, 80, "Invoice thirty, forty is due."), (135, 155, "Bye.")],
            id="a pause inside a sentence, in the words and the sound",
        ),
        pytest.param(
            [
                (30, LOUD, [INVOICE, said(" forty is due.", 3.4, 4.2), said("Bye.", 5.4, 5.8)]),
                (20, QUIET, []),
                (40, LOUD, []),
                (55, QUIET, []),
                (20, LOUD, []),
                (60, QUIET, []),
            ],
            [(0, 90, "Invoice thirty, forty is due."), (145, 165, "Bye.")],
            id="a pause inside a sentence, only in the sound",
        ),
        pytest.param(
            [
                (30, LOUD, [INVOICE]),
                (30, LOUD, [said(" forty is due.", 9.0, 9.6)]),
                (55, QUIET, []),
                (20, LOUD, [said("Bye.", 10.8, 11.2)]),
                (60, QUIET, []),
            ],
            [(0, 60, "Invoice thirty, forty is due."), (115, 135, "Bye.")],
            id="the clock jumps forward",
        ),
        pytest.param(
            [
                (30, LOUD, [INVOICE]),
                (30, LOUD, [said(" forty is due.", 0.2, 0.8)]),
                (55, QUIET, []),
                (20, LOUD, [said("Bye.", 2.0, 2.4)]),
                (60, QUIET, []),
            ],
            [(0, 60, "Invoice thirty, forty is due."), (115, 135, "Bye.")],
            id="the clock jumps back",
        ),
        pytest.param(
            [
                (30, LOUD, [INVOICE, said(" forty is due.", 9.0, 10.2), said("Bye.", 11.4, 11.8)]),
                (60, LOUD, []),
                (55, QUIET, []),
                (20, LOUD, []),
                (60, QUIET, []),
            ],
            [(0, 90, "Invoice thirty, forty is due."), (145, 165, "Bye.")],
            id="the clock jumps while the sound goes on",
        ),
        pytest.param(
            [
                (30, LOUD, [said("Invoice", 2.8, 4.0), said(" thirty.", 2.8, 4.0)]),
                (30, LOUD, []),
                (60, QUIET, []),
            ],
            [(0, 60, "Invoice thirty.")],
            id="a long text in pieces with one time",
        ),
        pytest.param(
            [
                (30, LOUD, [CHECK]),
                (60, QUIET, [INVOICE, FORTY]),
                (45, QUIET, []),
                (30, LOUD, [said("Anything else?", 5.2, 5.8)]),
                (60, QUIET, []),
            ],
            [(0, 30, "I'll check."), (135, 165, "Anything else?")],
            id="words that are never heard",
        ),
    ],
)
def test_each_word_stands_where_it_is_heard(script, parts):
    assert parts_of(script) == [("one", *part) for part in parts]


OKAY = said("Okay.", 1.0, 1.6)
DUE = said("It is due.", 1.6, 2.2)


@pytest.mark.parametrize(
    ("script", "parts"),
    [
        pytest.param(
            [
                (25, LOUD, [OKAY]),
                (5, LOUD, [TO_TWO, said("It is due.", 1.7, 2.3)]),
                (5, QUIET, []),
                (30, LOUD, []),
                (60, QUIET, []),
            ],
            [("one", 0, 30, "Okay."), ("two", 35, 65, "It is due.")],
            id="after 0.1 seconds",
        ),
        pytest.param(
            [
                (25, LOUD, [OKAY]),
                (15, LOUD, [TO_TWO, DUE]),
                (20, LOUD, [said(" Today.", 2.2, 2.6)]),
                (20, LOUD, []),
                (60, QUIET, []),
            ],
            [("one", 0, 30, "Okay."), ("two", 30, 80, "It is due. Today.")],
            id="at once",
        ),
        pytest.param(
            [
                (25, LOUD, [OKAY]),
                (60, LOUD, [TO_TWO, said("It is due.", 2.2, 2.8)]),
                (60, QUIET, []),
            ],
            [("one", 0, 55, "Okay."), ("two", 55, 85, "It is due.")],
            id="a gap only in the times of the words",
        ),
        pytest.param(
            [
                (25, LOUD, [OKAY]),
                (60, LOUD, [TO_TWO, said("It is due.", 0.2, 0.8)]),
                (60, QUIET, []),
            ],
            [("one", 0, 55, "Okay."), ("two", 55, 85, "It is due.")],
            id="the clock jumps back at the change",
        ),
        pytest.param(
            [
                (5, LOUD, []),
                (10, LOUD, [TO_TWO, said("Okay.", 1.0, 1.4)]),
                (35, LOUD, [said(" Let me check that.", 1.4, 2.0)]),
                (20, QUIET, []),
                (30, LOUD, [said("It is due.", 2.4, 3.0)]),
                (60, QUIET, []),
            ],
            [("one", 0, 50, "Okay. Let me check that."), ("two", 70, 100, "It is due.")],
            id="two sentences of the first agent stay together",
        ),
        pytest.param(
            [
                (25, LOUD, [said("One moment", 1.0, 1.6)]),
                (35, LOUD, [TO_TWO, DUE]),
                (20, QUIET, []),
                (30, LOUD, [said("Bye.", 2.6, 3.2)]),
                (60, QUIET, []),
            ],
            [("one", 0, 60, "One momentIt is due."), ("two", 80, 110, "Bye.")],
            id="no complete sentence before the words",
        ),
        pytest.param(
            [
                (5, LOUD, [OKAY]),
                (25, LOUD, [TO_TWO]),
                (20, QUIET, []),
                (30, LOUD, [said("I'll check.", 2.0, 2.6)]),
                (60, QUIET, []),
            ],
            [("one", 0, 30, "Okay."), ("two", 50, 80, "I'll check.")],
            id="a second sentence of the first agent after a pause",
        ),
    ],
)
def test_a_new_agent_starts_a_message_with_its_first_words(script, parts):
    assert parts_of(script) == parts


GOOD = said("Good.", 9.0, 9.4)


@pytest.mark.parametrize(
    ("script", "caller_speaks_at", "parts"),
    [
        pytest.param(
            [(30, LOUD, [CHECK, INVOICE]), (55, QUIET, []), (20, LOUD, [GOOD])],
            0.4,
            [("one", 0, 30, "I'll check."), ("one", 85, 105, "Good.")],
            id="a later message",
        ),
        pytest.param(
            [(30, LOUD, [CHECK, INVOICE]), (20, QUIET, []), (20, LOUD, [TO_TWO, GOOD])],
            0.4,
            [("one", 0, 30, "I'll check."), ("two", 50, 70, "Good.")],
            id="another agent",
        ),
        pytest.param(
            [(45, LOUD, [CHECK, INVOICE]), (55, QUIET, []), (20, LOUD, [GOOD])],
            0.4,
            [("one", 0, 45, "I'll check."), ("one", 100, 120, "Good.")],
            id="the message that broke off",
        ),
        pytest.param(
            [(20, LOUD, [CHECK, INVOICE]), (5, QUIET, []), (50, QUIET, [GOOD]), (20, LOUD, [])],
            0.3,
            [("one", 0, 20, "I'll check."), ("one", 75, 95, "Good.")],
            id="words that arrive after the sound stopped are kept",
        ),
        pytest.param(
            [(30, LOUD, [CHECK, INVOICE]), (55, QUIET, []), (30, LOUD, [])],
            0.9,
            [("one", 0, 30, "I'll check."), ("one", 85, 115, "Invoice thirty,")],
            id="a caller who speaks after the message doesn't interrupt it",
        ),
    ],
)
def test_an_interruption_forgets_the_phrases_that_still_wait(script, caller_speaks_at, parts):
    speaker, step, found = Speaker("agent", "one", 0.0), 0, []
    for steps, pcm, arrived in [*script, (60, QUIET, [])]:
        for _ in range(steps):
            now = step * 0.02
            turn = 2 if now >= caller_speaks_at else 1
            spoke_at = caller_speaks_at if turn == 2 else 0.0
            if part := speaker.step(now, turn, arrived, pcm, spoke_at):
                found.append(part)
            step, arrived = step + 1, []
    assert [
        (part.agent, round(part.started * 50), round(part.stopped * 50), part.text)
        for part in found
    ] == parts


def test_the_caller_is_not_told_what_it_interrupted_before_it_was_heard():
    async def scenario():
        async def answer(allegro):
            start, heard = round(asyncio.get_running_loop().time() * 1000), allegro.heard
            for text, begins, ends in [
                ("I'll check that.", 0, 4000),
                ("Forty is due.", 5000, 6000),
            ]:
                allegro.put(
                    "transcript.delta",
                    speaker="assistant",
                    fragment=text,
                    start_ms=start + begins,
                    end_ms=start + ends,
                )
            while allegro.heard <= heard + 10:
                await allegro.say("", 0.02)
            allegro.interrupted()

        async def other_agent(allegro):
            allegro.put("agent.changed", agentId="agent-billing", communityId=None)
            await allegro.say("Go ahead.")

        voices = Voices([("go_on", "More"), ("go_on", "Wait")], [answer, other_agent])
        kept, _ = await call(voices, turns=2, setting="Often")
        assert [message[1:4] for message in kept][1:] == [
            ("caller", None, "More"),
            ("agent", "agent-cards", "I'll check that."),
            ("caller", None, "Wait"),
            ("agent", "agent-billing", "Go ahead."),
        ]
        assert [turn["heard"] for turn in voices.asked][1:] == [
            ["I'll check that."],
            ["Go ahead."],
        ]

    play(scenario)


def test_a_stretch_counts_only_the_words_before_its_own():
    script = [
        (10, QUIET, [CHECK]),
        (30, LOUD, [said("It is", 2.0, 2.3), said(" due.", 2.3, 2.6)]),
        (20, QUIET, []),
        (30, LOUD, []),
        (60, QUIET, []),
    ]
    (part,) = played(script)
    assert part.text == "I'll check.It is due."
    assert [part.words_before(heard) for heard in part.stretches] == [0, 2]


def test_the_caller_who_speaks_twice_has_its_early_words_in_the_second_message():
    async def scenario():
        voices = Voices([("goal_reached", "")])

        async def reply(turn):
            caller = voices.caller
            caller.put("turn", id=turn["id"], next="go_on", interruptNext=False)
            await caller.say("My card.", 0.6)
            await asyncio.sleep(0.8)
            caller.words("It is lost.", 0.6)
            await asyncio.sleep(0.4)
            await caller.say("", 0.6)

        # Allegro answers only after both.
        voices.reply, voices.hears = reply, lambda: None
        kept, _ = await call(voices, turns=1, minutes=1)
        assert [message[1:4] for message in kept][1:3] == [
            ("caller", None, "My card."),
            ("caller", None, "It is lost."),
        ]

    play(scenario)
