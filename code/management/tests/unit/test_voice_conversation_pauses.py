"""Spoken calls in which one side pauses and then goes on.

`test_voice_conversation.py` reproduces a bug, and its evidence is bound to that file.
"""

import asyncio

import pytest

from management_app.models.evaluation import TurnTakingJudge
from management_app.models.evaluation_runs import Message
from management_app.services.turn_taking import longest_wait, taken
from tests.evaluation_double import TURN_TAKING_JUDGE
from tests.integration.test_evaluation_runs import play
from tests.unit.test_voice_conversation import call
from tests.voice_double import QUIET, Voices


def test_the_caller_listens_when_the_agent_goes_on_twice():
    async def scenario():
        voices = Voices([("go_on", "Are you there?")] * 2 + [("go_on", "Good.")])
        voices.breath = 0.5
        parts = ["I'll check that.", "Yes, it's covered.", "It's free, too."]

        async def greet():
            await voices.allegro.say(parts[0])
            for pause, text in zip((1.7, 1.3), parts[1:], strict=True):
                await asyncio.sleep(pause)
                await voices.allegro.say(text)

        voices.greet = greet
        kept, ending = await call(voices, turns=1)
        assert [said[:4] for said in kept] == [
            *[(0, "agent", "agent-welcome", text) for text in parts],
            (1, "caller", None, "Good."),
            (1, "agent", "agent-welcome", "An answer"),
        ]
        assert ending == "turn_limit" and voices.dropped == ["turn-1", "turn-2"]
        # Each part is told once, so the last decision knows all three.
        assert [turn["heard"] for turn in voices.asked][:3] == [[text] for text in parts]

    play(scenario)


@pytest.mark.parametrize("pause", [0.3, 0.9])
@pytest.mark.parametrize(
    ("text", "outcome"),
    [
        ("Mm-hmm. Okay.", "pass"),
        ("Mm-hmm. Stop.", "fail"),
    ],
)
def test_words_that_arrive_before_two_sounds_count_for_both(pause, text, outcome):
    async def scenario():
        messages = []

        async def keep(turn, speaker, agent, text, stretches):
            start, stop = stretches[0].started_at, stretches[-1].stopped_at
            messages.append(
                Message(
                    run=1,
                    position=len(messages),
                    turn=turn,
                    speaker=speaker,
                    text=text,
                    at=start,
                    started_at=start,
                    stopped_at=stop,
                    stretches=stretches,
                )
            )

        voices = Voices([("go_on", "A card")], [lambda allegro: allegro.say("It comes", 8), None])
        first = voices.reply

        async def reply(turn):
            if turn["id"] != "turn-2":
                await first(turn)
                return
            voices.caller.put("turn", id=turn["id"], next="go_on", interruptNext=False)
            await voices.caller.say(text, 0.4)
            await voices.caller.say("", pause, QUIET)
            await voices.caller.say("", 0.4)

        voices.reply = reply
        await call(voices, setting="Often", keep=keep)
        (listens,) = [said for said in messages if said.text == text]
        assert [heard.words for heard in listens.stretches] == [0, 2]
        found = taken(TurnTakingJudge.model_validate(TURN_TAKING_JUDGE), messages)
        assert found.outcome == outcome
        # Real words wait from their second sound, and nothing answers them before the next turn.
        (then,) = [said for said in messages if (said.turn, said.speaker) == (3, "caller")]
        unanswered = (then.started_at - listens.stopped_at).total_seconds() * 1000
        slowest = 500 if outcome == "pass" else unanswered
        assert unanswered > 5000
        assert longest_wait(messages) == pytest.approx(slowest, abs=100)

    play(scenario)
