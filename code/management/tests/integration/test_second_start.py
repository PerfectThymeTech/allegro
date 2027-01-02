"""When a run starts a call once more, and when it doesn't.

These tests extend the one in `test_voice_calls.py` that shows the lost call.
"""

import asyncio

import pytest
from websockets.exceptions import ConnectionClosedError

from management_app.services.quality_runs import QualityOverview
from management_app.services.run_reading import conversation_of, latest_of
from management_app.services.run_target import Target
from management_app.state import caller_runs
from management_app.state import quality as quality_page
from tests.evaluation_double import JUDGE
from tests.integration.test_evaluation_runs import EDITOR, play
from tests.integration.test_voice_calls import (
    Calls,
    Judged,
    lost,
    quality,
    recording_of,
    with_recordings,
)


async def heard(calls, side):
    """Until this side of the current call is heard."""
    while not getattr(calls.voices, side).played:  # noqa: ASYNC110
        await asyncio.sleep(0.01)


async def after_the_greeting_began(calls):
    await heard(calls, "allegro")
    await lost("caller")(calls)


async def after_an_unfinished_word(calls):
    await asyncio.sleep(0.1)
    calls.voices.allegro.words("Hel")
    calls.voices.allegro.sound()
    # Its sound has arrived, but wasn't played yet.
    calls.voices.caller.waiting.put_nowait(ConnectionClosedError(None, None))
    calls.voices.caller.ended = True


async def after_the_caller_began(calls):
    calls.voices.greeting = ""
    await heard(calls, "caller")
    await lost("caller")(calls)


async def lost_without_a_free_place(calls):
    """Allegro's side ends, but the runtime couldn't give its place back."""
    calls.voices.silent = True
    await lost("caller")(calls)
    await asyncio.sleep(0.1)
    calls.voices.allegro.put("ended", code="stopped", cleanupStatus="pending")


async def lost_and_cancelled(calls):
    await lost("caller")(calls)
    while not calls.run()["items"][0].get("startedTwice"):  # noqa: ASYNC110
        await asyncio.sleep(0)
    await calls.service.cancel(EDITOR, 1)


async def lost_and_full(calls):
    await lost("caller")(calls)
    calls.voices.refusals["allegro"] = "capacity_unavailable"
    calls.voices.work(free_again(calls))


async def free_again(calls):
    await calls.until(lambda: len(calls.voices.sessions) == 4)
    await calls.until(lambda: calls.item()[0] == "waiting")
    calls.voices.refusals.clear()


@pytest.mark.parametrize(
    ("moments", "starts", "result"),
    [
        ([lost("caller")] * 2, 2, ("failed", "conversation_broke")),
        ([lost("caller"), lost("allegro")], 2, ("failed", "conversation_broke")),
        ([after_the_greeting_began], 1, ("failed", "conversation_broke")),
        ([after_an_unfinished_word], 1, ("failed", "conversation_broke")),
        ([after_the_caller_began], 1, ("failed", "conversation_broke")),
        ([lost("allegro")], 1, ("failed", "conversation_broke")),
        ([lost("caller", "allegro")], 1, ("failed", "conversation_broke")),
        ([lost("allegro", "caller")], 1, ("failed", "conversation_broke")),
        ([lost_without_a_free_place], 1, ("failed", "conversation_broke")),
        ([lost_and_cancelled], 1, ("cancelled", None)),
        ([lost_and_full], 2, ("finished", None)),
    ],
)
def test_only_a_caller_that_breaks_before_the_first_word_is_started_again(moments, starts, result):
    async def scenario():
        calls = Calls([("goal_reached", "Thanks")])
        calls.losing(*moments)
        await calls.begun(voices=1)
        async with calls.working():
            await calls.ended()
        assert (calls.item(), calls.starts) == (result, starts)
        assert calls.free() == 3

    play(scenario)


def test_a_restart_of_the_app_gives_a_call_no_third_start():
    async def scenario():
        calls = Calls([("goal_reached", "Thanks")])
        calls.losing(*[lost("caller")] * 2)
        await calls.begun(voices=1)
        async with calls.working():
            while not calls.run()["items"][0].get("startedTwice"):  # noqa: ASYNC110
                await asyncio.sleep(0.01)
        assert (calls.item(), calls.starts) == (("waiting", None), 1)
        waiting = calls.run()["items"][0]
        assert {waiting[name] for name in ("conversationId", "startedAt", "caller")} == {None}
        async with calls.working():
            assert await calls.ended() == ("finished", None)
        assert (calls.item(), calls.starts) == (("failed", "conversation_broke"), 2)

    play(scenario)


def test_a_greeting_during_the_end_of_the_first_call_changes_nothing_and_only_the_second_is_kept():
    async def greeted_at_the_end(calls):
        calls.voices.silent = True
        await lost("caller")(calls)
        await calls.voices.allegro.say("Hello", 0.5)
        calls.voices.silent = False
        calls.voices.allegro.put("ended", code="stopped")

    async def scenario():
        calls = with_recordings(Calls([("goal_reached", "Thanks")]))
        ids = iter("ab")
        calls.voices.recording = lambda claim: {
            "active": True,
            "id": f"r_{claim['runId']}_{next(ids) * 32}",
        }
        calls.losing(greeted_at_the_end)
        await quality(calls, voices=1, record=True)
        async with calls.working():
            assert await calls.ended() == ("finished", None)
        assert (calls.item(), calls.starts) == (("finished", None), 2)
        assert recording_of(calls, 0) == f"r_{calls.run()['recordings']}_{'b' * 32}"
        shown = await conversation_of(calls.service, (await calls.store.run(1))[0], 0)
        assert [one.text for one in shown.messages] == ["Hello", "Thanks"]

    play(scenario)


@pytest.mark.parametrize(
    ("moments", "line"),
    [
        ([], ""),
        ([lost("allegro")], "1 error"),
        ([lost("caller")], "Started twice: Lost card"),
        ([lost("caller")] * 2, "1 error · Started twice: Lost card"),
        ([lost("caller")] * 4, "2 errors · Started twice: Lost card, New card"),
        ([lost_and_cancelled], "2 cancelled"),
    ],
)
def test_the_result_names_the_calls_that_were_started_twice_on_both_pages(moments, line):
    async def scenario():
        calls = Judged([("goal_reached", "Thanks")] * 2)
        calls.losing(*moments)
        judges = [await calls.add_judge(1, JUDGE | {"gate": True})]
        for digit, name in ((40, "Lost card"), (41, "New card")):
            await calls.add_voice(digit=digit, name=name, judges=judges)
        await quality(calls, voices=0)
        async with calls.working(), calls.scoring():
            await calls.judged()
        latest = await latest_of(calls.service, (await calls.store.run(1))[0], None)
        assert caller_runs._shown(latest)["beside"] == line
        shown = quality_page._numbers(overview(latest))
        beside = " · ".join(text for text in ("1 call at a time", line) if text)
        assert shown.get("beside") == (None if "cancelled" in line else beside)
        # A call with one start is stored as before, so an older run reads the same.
        marked = ["startedTwice" in item for item in calls.run()["items"]]
        assert sum(marked) == line.count("card") + ("cancelled" in line)

    play(scenario)


def overview(latest):
    live = Target("live", "made-up", 1)
    return QualityOverview(live, None, live, None, None, None, latest, False, [])
