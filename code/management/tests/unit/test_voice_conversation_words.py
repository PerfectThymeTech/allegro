"""The words of the next sentence arrive while the message before is still open.

This file reproduces issue 673, and its evidence is bound to it. Other cases of the words are in
`test_voice_conversation_phrases.py`.
"""

import asyncio

import pytest

from tests.integration.test_evaluation_runs import play
from tests.unit.test_voice_conversation import call
from tests.voice_double import Voices


@pytest.mark.parametrize("follows", [None, "agent-billing"])
def test_words_of_the_next_sentence_start_the_next_message(follows):
    async def answer(allegro):
        def words(text, start, end):
            allegro.put(
                "transcript.delta", speaker="assistant", fragment=text, start_ms=start, end_ms=end
            )

        words("I'll check.", 1000, 1600)
        await allegro.say("", 0.6)
        await asyncio.sleep(0.2)
        if follows:
            allegro.put("agent.changed", agentId=follows, communityId=None)
        await asyncio.sleep(0.6)
        # The sound of this sentence starts 0.4 seconds later, 1.2 seconds after the one before.
        words("Invoice thirty,", 2800, 3400)
        await asyncio.sleep(0.4)
        words(" forty is due.", 3400, 4000)
        await allegro.say("", 1.2)

    async def scenario():
        voices = Voices([("go_on", "What do I owe?")], [answer])
        kept, _ = await call(voices, turns=1)
        assert [said[2:4] for said in kept if said[:2] == (1, "agent")] == [
            ("agent-cards", "I'll check."),
            (follows or "agent-cards", "Invoice thirty, forty is due."),
        ]

    play(scenario)
