"""One spoken call against a made-up runtime and a clock that jumps."""

import asyncio
import struct
from datetime import timedelta
from itertools import cycle
from types import SimpleNamespace

import pytest

from management_app.adapters.caller_voice_client import Side, Words, samples_of
from management_app.models.evaluation import CallLimits, TurnTakingJudge
from management_app.models.evaluation_runs import Message
from management_app.services.caller_background import noise_steps
from management_app.services.evaluation_talk import Ended, Talk, Talks
from management_app.services.turn_taking import longest_wait, taken
from management_app.services.voice_conversation import Speaker, VoiceCall, mixed
from tests.evaluation_double import TURN_TAKING_JUDGE
from tests.integration.test_evaluation_runs import NOW, play
from tests.unit.test_turn_timing import PLANTED, spoken
from tests.voice_double import LOUD, QUIET, Voices


def played(script):
    """Play (steps, sound, words or agents) for one side; its parts.

    Text alone is said when it arrives.
    """
    speaker, step, found = Speaker("agent", "one", 0.0), 0, []
    for steps, pcm, said in script:
        now = step * 0.02
        said = [
            (kind, Words(value, now, now + 0.1) if (kind, type(value)) == ("words", str) else value)
            for kind, value in said
        ]
        for _ in range(steps):
            if part := speaker.step(step * 0.02, 1, said, pcm):
                found.append(part)
            said, step = [], step + 1
    return found


def parts_of(script):
    return [
        (part.agent, round(part.started * 50), round(part.stopped * 50), part.text)
        for part in played(script)
    ]


def words(text):
    return [("words", text)]


@pytest.mark.parametrize(
    ("script", "parts"),
    [
        # A short pause doesn't end a part, and its times are those of the sound.
        (
            [
                (10, QUIET, []),
                (20, LOUD, words("A")),
                (40, QUIET, []),
                (5, LOUD, words("B")),
                (60, QUIET, []),
            ],
            [("one", 10, 75, "AB")],
        ),
        # Words before their sound and words after it change no time.
        (
            [(10, QUIET, words("A")), (20, LOUD, []), (60, QUIET, words("B"))],
            [("one", 10, 30, "AB")],
        ),
        # Words that nobody heard within a second don't join a later part.
        ([(80, QUIET, words("A")), (20, LOUD, []), (60, QUIET, [])], [("one", 80, 100, "")]),
        # Another agent starts a part at the next short pause.
        (
            [
                (20, LOUD, words("A")),
                (20, QUIET, [("agent", "two"), ("words", "B")]),
                (20, LOUD, []),
                (60, QUIET, []),
            ],
            [("one", 0, 20, "A"), ("two", 40, 60, "B")],
        ),
        # Without a pause nothing is lost.
        (
            [
                (20, LOUD, words("A")),
                (20, LOUD, [("agent", "two"), ("words", "B")]),
                (60, QUIET, []),
            ],
            [("one", 0, 40, "AB")],
        ),
    ],
)
def test_sound_becomes_parts_with_words_times_and_one_agent(script, parts):
    assert parts_of(script) == parts


@pytest.mark.parametrize(
    ("pause", "during", "stretches"),
    [
        # A gap between two words doesn't split a stretch, and 0.3 seconds do.
        (14, [], [(10, 49, 0)]),
        (15, [], [(10, 30, 0), (45, 50, 2)]),
        # Words that come in the pause belong to the sound after it.
        (20, words(" It"), [(10, 30, 0), (50, 55, 2)]),
    ],
)
def test_a_pause_splits_a_part_into_stretches_with_the_words_before_each(pause, during, stretches):
    script = [
        (10, QUIET, words("Your ")),
        (20, LOUD, words("card.")),
        (pause, QUIET, during),
        (5, LOUD, words(" comes")),
        (60, QUIET, []),
    ]
    (part,) = played(script)
    assert [
        (round(heard.started * 50), round(heard.stopped * 50), part.words_before(heard))
        for heard in part.stretches
    ] == stretches


async def call(
    voices,
    *,
    turns=3,
    minutes=5,
    setting="None",
    background="Quiet",
    keep=None,
    go_on=None,
    watch=None,
    telemetry=None,
    held_calls=None,
):
    """Hold a call; what was kept, and how it ended. `held_calls` gets the call itself."""
    loop, kept = asyncio.get_running_loop(), []

    def clock():
        return NOW + timedelta(seconds=loop.time())

    async def nothing():
        pass

    async def stored(turn, speaker, agent, text, stretches):
        await asyncio.sleep(0.1)
        times = stretches[0].started_at, stretches[-1].stopped_at
        begun, ended = ((moment - NOW).total_seconds() for moment in times)
        kept.append((turn, speaker, agent, text, begun, ended))

    talks = Talks(None, clock, issuer="made-up", audience="made-up", tenant_id="made-up")
    client = voices.client(clock, telemetry)
    side = talks.permit(
        "evaluation-voice-caller", "simulated_caller", mode="speech", described="0" * 64
    )
    talk = Talk(talks.permit("evaluation-1", "simulated_caller", mode="speech"))
    talk.deadline = loop.time() + minutes * 60
    async with client.open(side, "{}") as speaking, client.open(talk.permit) as answering:
        held = VoiceCall(
            SimpleNamespace(
                limits=CallLimits(minutes=minutes, turns=turns),
                persona=SimpleNamespace(interruptions=setting, background=background),
            ),
            talk,
            speaking,
            answering,
            clock=clock,
            keep=keep or stored,
            go_on=go_on or nothing,
            watch=watch or nothing,
            closing={"agent-goodbye"},
        )
        if held_calls is not None:
            held_calls.append(held)
        try:
            ending = await held.hold()
        except Ended as end:
            ending = end.reason or end.state
    await asyncio.sleep(1)
    assert all(session.closed_at is not None for session in voices.sessions)
    return kept, ending


def test_both_sides_speak_in_turns_with_exact_times():
    async def scenario():
        voices = Voices([("go_on", "A card"), ("goal_reached", "Thanks")], ["Ordered"])
        kept, ending = await call(voices)
        assert ending == "goal_reached"
        assert [said[:4] for said in kept] == [
            (0, "agent", "agent-welcome", "Hello"),
            (1, "caller", None, "A card"),
            (1, "agent", "agent-cards", "Ordered"),
            (2, "caller", None, "Thanks"),
        ]
        assert all(ended - begun == pytest.approx(1, abs=0.05) for *_, begun, ended in kept)
        assert [turn["heard"] for turn in voices.asked] == [["Hello"], ["Ordered"]]
        # Allegro hears the caller up to its last words, so it says nothing after them.
        assert voices.allegro.heard == 50
        assert voices.caller.played == 100 and voices.allegro.played == 100

    play(scenario)


def test_a_pause_stays_as_it_was_and_silence_from_before_delays_nothing():
    async def answer(allegro):
        # Silence of 20 seconds arrives at once, as after a slow moment.
        for _ in range(1000):
            allegro.sound(QUIET)
        await allegro.say("One")
        await allegro.say("", 0.8, QUIET)
        await allegro.say(" two")

    async def scenario():
        voices = Voices([("go_on", "A card")], [answer])
        kept, _ = await call(voices, turns=1)
        greeting, card, answered = kept
        assert answered[3] == "One two"
        assert answered[5] - answered[4] == pytest.approx(2.8, abs=0.1)
        # The caller waits for a pause, and its words come half a second after it asked for them.
        assert card[4] - greeting[5] < 2
        assert answered[4] - card[5] < 1.5

    play(scenario)


async def goodbye(allegro):
    allegro.put("agent.changed", agentId="agent-goodbye", communityId=None)
    await allegro.say("Bye")


async def cut_goodbye(allegro):
    await allegro.say("Bye")
    await asyncio.sleep(0.1)
    allegro.put("ended", code="ended_by_server")


async def goodbye_at_the_limit(allegro):
    await allegro.say("Bye")
    await asyncio.sleep(0.5)
    allegro.put("ended", code="time_limit")


def ends(code):
    async def end(allegro):
        allegro.put("ended", code=code)

    return end


def fails(allegro):
    async def fail():
        allegro.put("error", code="internal_error")

    return fail()


@pytest.mark.parametrize(
    ("lines", "answer", "limits", "ending", "last"),
    [
        ([("gave_up", "")], "One", {}, "gave_up", "Hello"),
        ([], "One", {"turns": 1}, "turn_limit", "One"),
        ([], goodbye, {}, "ended_by_agents", "Bye"),
        ([], cut_goodbye, {}, "ended_by_agents", "Bye"),
        ([], goodbye_at_the_limit, {}, "time_limit", "Bye"),
        ([], ends("inactivity"), {}, "ended_by_agents", None),
        ([], ends("time_limit"), {}, "time_limit", None),
        ([], ends("stopped"), {}, "conversation_broke", None),
        ([], fails, {}, "conversation_broke", None),
        ([], "One", {"minutes": 1, "turns": 50}, "time_limit", None),
    ],
)
def test_the_first_ending_wins(lines, answer, limits, ending, last):
    async def scenario():
        kept, ended = await call(Voices(lines, [answer]), **limits)
        assert ended == ending
        if last is not None:
            assert kept[-1][3] == last
        if last == "Bye":
            assert kept[-1][2] == "agent-goodbye"

    play(scenario)


@pytest.mark.parametrize(
    ("message", "ending"),
    [
        (
            {"kind": "error", "code": "upstream_unavailable", "reason": "caller_failed"},
            "caller_failed",
        ),
        (
            {"kind": "error", "code": "upstream_unavailable", "reason": "caller_silent"},
            "caller_silent",
        ),
        ({"kind": "error", "code": "internal_error"}, "conversation_broke"),
        ({"kind": "ended", "code": "time_limit"}, "time_limit"),
        ({"kind": "ended", "code": "stopped"}, "conversation_broke"),
    ],
)
def test_the_caller_side_can_end_the_call(message, ending):
    async def scenario():
        voices = Voices()

        async def reply(_):
            voices.caller.put(**message)

        voices.reply = reply
        assert (await call(voices))[1] == ending

    play(scenario)


@pytest.mark.parametrize("heard", [False, True])
@pytest.mark.parametrize(
    ("message", "reason", "counts"),
    [
        ({"kind": "error", "code": "internal_error"}, "conversation_broke", True),
        ({"kind": "ended", "code": "stopped"}, "conversation_broke", True),
        (
            {"kind": "error", "code": "upstream_unavailable", "reason": "caller_silent"},
            "caller_silent",
            True,
        ),
        (
            {"kind": "error", "code": "upstream_unavailable", "reason": "caller_failed"},
            "caller_failed",
            True,
        ),
        ({"kind": "ended", "code": "time_limit"}, "time_limit", False),
    ],
)
def test_an_ending_of_the_caller_side_says_whether_nobody_was_heard(message, reason, counts, heard):
    async def scenario():
        voices, held, greet = Voices(), [], Voices.greet

        async def greeting():
            if heard:
                await greet(voices)
            voices.caller.put(**message)

        voices.greet = greeting
        assert (await call(voices, held_calls=held))[1] == reason
        ended = held[0]._over.exception()
        assert (ended.reason, ended.before_words) == (reason, counts and not heard)

    play(scenario)


def test_one_sound_counts_as_heard_while_the_call_waits_for_room_to_send(monkeypatch):
    async def scenario():
        voices, held, hear = Voices(), [], Side.hear

        async def one_sound():
            await asyncio.sleep(0.5)
            voices.allegro.sound()

        async def waits(side, pcm):
            if side._quiet == 0:
                # This sound was just played. The caller's side breaks before it can be sent on.
                voices.caller.put("error", code="internal_error")
                await asyncio.Event().wait()
            await hear(side, pcm)

        voices.greet = one_sound
        monkeypatch.setattr(Side, "hear", waits)
        assert (await call(voices, held_calls=held))[1] == "conversation_broke"
        assert not held[0]._over.exception().before_words

    play(scenario)


@pytest.mark.parametrize(("reported", "ending"), [(False, "goal_reached"), (True, "caller_silent")])
def test_a_silent_goodbye_waits_for_the_second_attempt(reported, ending):
    async def scenario():
        voices, decided = Voices(), []

        async def reply(turn):
            voices.caller.put("turn", id=turn["id"], next="goal_reached", interruptNext=False)
            decided.append(asyncio.get_running_loop().time())
            if reported:
                await asyncio.sleep(8)
                voices.caller.put("error", code="upstream_unavailable", reason="caller_silent")

        voices.reply = reply
        kept, ended = await call(voices)
        assert ended == ending
        assert [said[3] for said in kept] == ["Hello"]
        waited = voices.caller.closed_at - decided[0]
        assert waited == pytest.approx(8 if reported else 10, abs=0.2)

    play(scenario)


def test_a_caller_that_waits_decides_again_after_an_answer_or_silence():
    async def scenario():
        voices = Voices([("wait", ""), ("wait", ""), ("goal_reached", "")])
        kept, ending = await call(voices, turns=1)
        assert ending == "goal_reached"
        assert [turn["heard"] for turn in voices.asked] == [["Hello"], [], []]
        assert len(kept) == 1

    play(scenario)


def test_a_long_answer_keeps_both_sides_alive():
    async def scenario():
        async def long(allegro):
            await allegro.say("Long", 60)

        voices = Voices([("go_on", "Tell me"), ("goal_reached", "")], [long])
        kept, ending = await call(voices)
        assert ending == "goal_reached"
        assert kept[-1][5] - kept[-1][4] == pytest.approx(60, abs=0.1)
        for session in voices.sessions:
            pings = [sent for sent in session.controls if sent["type"] == "ping"]
            assert len(pings) >= 20

    play(scenario)


def test_words_before_their_sound_change_no_time():
    async def scenario():
        voices = Voices([("goal_reached", "")])
        voices.greeting = None

        async def greet():
            await asyncio.sleep(0.5)
            voices.allegro.words("All of ")
            voices.allegro.words("it")
            # As much as the runtime sends ahead.
            for _ in range(25):
                voices.allegro.sound()

        voices.greet = greet
        kept, _ = await call(voices)
        assert kept[0][3] == "All of it"
        assert kept[0][5] - kept[0][4] == pytest.approx(0.5, abs=0.03)

    play(scenario)


def test_slow_storage_does_not_delay_the_sound_and_no_room_ends_the_call():
    async def scenario():
        stored = []

        async def slow(*said):
            await asyncio.sleep(4)
            stored.append(said)

        voices = Voices([("goal_reached", "Thanks")])
        assert (await call(voices, keep=slow))[1] == "goal_reached"
        assert len(stored) == 2
        greeting, thanks = (said[4] for said in stored)
        assert (thanks[0].started_at - greeting[-1].stopped_at).total_seconds() < 3

        voices = Voices()
        voices.credit_until = 20
        assert (await call(voices))[1] == "conversation_broke"

    play(scenario)


def test_nothing_is_kept_after_another_instance_ended_the_call():
    async def scenario():
        async def ended():
            if asyncio.get_running_loop().time() > 3:
                raise Ended("cancelled")

        kept, ending = await call(Voices(), watch=ended)
        assert ending == "cancelled"
        assert [said[3] for said in kept] == ["Hello"]

    play(scenario)


def test_what_an_interruption_cut_off_is_not_kept():
    async def scenario():
        voices = Voices([("goal_reached", "")])

        async def greet():
            voices.allegro.words("Heard")
            for _ in range(25):
                voices.allegro.sound()
            voices.allegro.words(" and not heard")
            await asyncio.sleep(0.2)
            voices.allegro.interrupted()

        voices.greet = greet
        kept, _ = await call(voices)
        assert kept[0][3] == "Heard"
        assert kept[0][5] - kept[0][4] == pytest.approx(0.2, abs=0.03)

    play(scenario)


def test_after_a_slow_moment_the_times_are_still_those_of_the_sound():
    async def scenario():
        voices = Voices([("goal_reached", "")])

        async def greet():
            for _ in range(25):
                voices.allegro.sound()
            await asyncio.sleep(0.2)
            # The app does nothing for 0.6 seconds, of which it catches up 0.1.
            asyncio.get_running_loop().seconds += 0.6
            voices.allegro.words("Hello")

        voices.greet = greet
        kept, _ = await call(voices)
        assert kept[0][5] - kept[0][4] == pytest.approx(1.0, abs=0.05)
        assert voices.allegro.played == 25

    play(scenario)


def long(text, seconds=4):
    """An answer that stops once it hears the caller, as Allegro does."""

    async def answer(allegro):
        heard = allegro.heard
        allegro.words(text)
        for _ in range(round(seconds * 50)):
            if allegro.heard > heard + 10:
                allegro.interrupted()
                return
            await allegro.say("", 0.02)

    return answer


@pytest.mark.parametrize(
    ("then", "result"),
    [
        ("Your new card comes on Monday.", ("fail", 2)),
        ("It comes on Monday.", ("pass", 3)),
    ],
)
def test_the_times_of_a_call_show_a_sentence_that_starts_again(then, result):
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

        answers = [long("Your new card comes on Monday."), long(then), "Goodbye"]
        voices = Voices([("go_on", "A card")] * 3, answers)
        assert (await call(voices, setting="Often", keep=keep))[1] == "turn_limit"
        found = taken(TurnTakingJudge.model_validate(TURN_TAKING_JUDGE), messages)
        assert (found.outcome, found.turn) == result
        assert ("whole sentence again" in found.reason) == (found.outcome == "fail")
        # Allegro answers half a second after the caller.
        assert longest_wait(messages) == pytest.approx(500, abs=100)

    play(scenario)


ONCE = "Once, during amounts"


@pytest.mark.parametrize(
    ("setting", "answers", "interrupted"),
    [
        ("None", [long("It costs 42 euros")], []),
        # At the first number after the greeting, and only once.
        (ONCE, [long("It costs 42 euros"), long("Again 42")], [1]),
        # A number can be written as a word, so the third answer is interrupted without one.
        (ONCE, [long("It costs forty euros")], [2]),
        ("Often", [long("An answer")], [1, 3]),
        # Allegro finishes first, so the next answer is tried.
        ("Often", [long("Short", 1.6), long("An answer")], [2, 4]),
        (ONCE, [long("It costs 42 euros", 0.3), long("Or 43")], [2]),
        # The model decides about the answer that follows.
        ("Only when bored", [long("An answer")], [1, 2]),
    ],
)
def test_the_caller_interrupts_as_its_setting_says(setting, answers, interrupted):
    async def scenario():
        voices = Voices(answers=answers)
        voices.greeting = "Hello, line 1"
        voices.interrupts = [True, True, False, False]
        kept, ending = await call(voices, turns=5, setting=setting)
        assert ending == "turn_limit"
        begun = {said[0]: said[4] for said in kept if said[1] == "caller"}
        agents = [said for said in kept if said[1] == "agent"]
        # The times alone show it: the caller begins before the agent stops.
        assert [turn for turn, *_, ended in agents if begun.get(turn + 1, 999) < ended] == (
            interrupted
        )
        # What the caller heard is told once, whole or up to the interruption.
        assert [turn["heard"] for turn in voices.asked] == [[said[3]] for said in agents]
        during = [n for n, turn in enumerate(voices.asked) if turn["interrupting"]]
        assert set(interrupted) <= set(during)

    play(scenario)


@pytest.mark.parametrize(
    ("pause", "then"),
    [
        # The caller is asked after 1 second, its words arrive after 1.5, and it is heard after 2.
        (1.3, "go_on"),
        (1.7, "go_on"),
        (1.7, "goal_reached"),
    ],
)
def test_the_caller_listens_when_the_agent_goes_on_first(pause, then):
    async def scenario():
        voices = Voices([(then, "Are you there?"), ("go_on", "Good.")])
        voices.breath = 0.5

        async def greet():
            await voices.allegro.say("I'll check that.")
            await asyncio.sleep(pause)
            await voices.allegro.say("Yes, it's covered.")

        voices.greet = greet
        kept, ending = await call(voices, turns=1)
        assert [said[:4] for said in kept] == [
            (0, "agent", "agent-welcome", "I'll check that."),
            (0, "agent", "agent-welcome", "Yes, it's covered."),
            (1, "caller", None, "Good."),
            (1, "agent", "agent-welcome", "An answer"),
        ]
        assert ending == "turn_limit" and voices.dropped == ["turn-1"]
        assert [turn["heard"] for turn in voices.asked] == [[said[3]] for said in kept if said[2]]

    play(scenario)


def test_last_words_in_the_middle_of_an_answer_do_not_stop_it():
    async def scenario():
        voices = Voices(
            [("go_on", "Tell me"), ("goal_reached", "Thanks")],
            [lambda allegro: allegro.say("A long answer", 20)],
        )
        kept, ending = await call(voices, setting="Often")
        assert ending == "goal_reached" and voices.allegro.heard == 50
        *_, thanks, answer = kept
        assert (thanks[3], answer[3]) == ("Thanks", "A long answer")
        # It is kept as far as it was heard.
        assert answer[4] < thanks[4] < thanks[5] < answer[5] < answer[4] + 10

    play(scenario)


async def says_much(side):
    await side.say("Long", 120)


async def fails_midway(side):
    await side.say("Long")
    side.put("error", code="internal_error")


async def goodbye_with_sound_left(side):
    side.words("Bye")
    for _ in range(25):
        side.sound()
    await asyncio.sleep(0.2)
    side.put("ended", code="ended_by_server")


@pytest.mark.parametrize(
    ("side", "speaks", "ending", "last"),
    [
        ("allegro", says_much, "time_limit", (1, "agent", "agent-cards", "Long")),
        ("caller", says_much, "time_limit", (1, "caller", None, "Long")),
        (
            "allegro",
            goodbye_with_sound_left,
            "ended_by_agents",
            (1, "agent", "agent-goodbye", "Bye"),
        ),
        ("allegro", fails_midway, "conversation_broke", (1, "caller", None, "More")),
        ("caller", fails_midway, "conversation_broke", (0, "agent", "agent-welcome", "Hello")),
    ],
)
def test_a_normal_end_keeps_the_open_part_as_far_as_it_was_heard(side, speaks, ending, last):
    async def scenario():
        voices = Voices(answers=[speaks])

        async def reply(turn):
            voices.caller.put("turn", id=turn["id"], next="go_on", interruptNext=False)
            await speaks(voices.caller)

        if side == "caller":
            voices.reply = reply
        kept, ended = await call(voices, minutes=1)
        assert (ended, kept[-1][:4]) == (ending, last)
        if ending == "time_limit":
            assert kept[-1][5] == pytest.approx(60, abs=0.1)
        if last[3] == "Bye":
            assert kept[-1][5] - kept[-1][4] == pytest.approx(0.2, abs=0.05)

    play(scenario)


def test_what_allegro_says_in_spite_of_an_interruption_is_told_once():
    async def scenario():
        async def goes_on(allegro):
            await allegro.say("First", 2)
            await allegro.say(" and last", 3)

        lines = [("go_on", "More"), ("go_on", "Wait"), ("goal_reached", "Thanks")]
        voices = Voices(lines, [goes_on, None])
        kept, _ = await call(voices, setting="Often")
        assert kept[3][:4] == (1, "agent", "agent-cards", "First and last")
        assert [turn["heard"] for turn in voices.asked][1:3] == [["First"], ["and last"]]

    play(scenario)


@pytest.mark.parametrize("background", ["Train, light noise", "Street", "Busy office"])
@pytest.mark.parametrize(
    ("lines", "answer", "options", "ending"),
    [
        ([("go_on", "A card"), ("goal_reached", "Thanks")], "Ordered", {}, "goal_reached"),
        ([], long("An answer"), {"turns": 5, "setting": "Often"}, "turn_limit"),
        ([("wait", "")] * 9, "One", {"minutes": 1}, "time_limit"),
        ([], ends("inactivity"), {}, "ended_by_agents"),
    ],
)
def test_noise_changes_only_what_allegro_hears(background, lines, answer, options, ending):
    def held(background):
        voices, found = Voices(lines, [answer]), []

        async def scenario():
            found.append(await call(voices, background=background, **options))

        play(scenario)
        return *found, voices.asked, voices.allegro.received

    *quiet, clean = held("Quiet")
    *noisy, heard = held(background)
    assert noisy == quiet and quiet[0][1] == ending
    # The noise is there for the whole call, also in silence and during the last words.
    steps = zip(clean, cycle(noise_steps(background)), strict=False)
    assert heard == [mixed(voice, noise) for voice, noise in steps]


@pytest.mark.parametrize("background", ["Quiet", "Street, loud"])
def test_other_backgrounds_leave_the_sound_as_it_is(background):
    async def scenario():
        voices = Voices([("go_on", "A card"), ("goal_reached", "Thanks")])
        await call(voices, background=background)
        assert set(voices.allegro.received) == {LOUD, QUIET, bytes(960)}

    play(scenario)


def test_a_voice_that_is_too_loud_with_the_noise_is_limited():
    async def scenario():
        voices, loudest = Voices([("goal_reached", "")]), struct.pack("<h", 32767) * 480
        voices.greet = lambda: voices.caller.say("Hello", 1, loudest)
        await call(voices, background="Street")
        spoken = [
            samples_of(pcm) for pcm in voices.allegro.received if max(samples_of(pcm)) > 20000
        ]
        assert len(spoken) == 50
        assert all(min(samples) > 20000 for samples in spoken)

    play(scenario)


def times(allegro, *timings):
    for timing in timings:
        allegro.put("turn.timing", timing=timing)


async def timed_call(voices, **options):
    """Hold a call; the turn, answer and first sound of each time, and the turns without one."""
    held = []
    _, ending = await call(voices, held_calls=held, **options)
    found = [(turn, time.total_ms, time.first_sound_ms) for turn, time in held[0].times]
    return found, held[0].untimed, ending


def test_an_answer_after_a_handover_belongs_to_the_turn_in_which_it_was_heard():
    async def scenario():
        async def after_a_remark(allegro):
            await allegro.say("One moment")
            await asyncio.sleep(3)
            allegro.sound()
            times(allegro, spoken(totalMs=8400, firstSoundMs=1900))
            await allegro.say("Your card is on its way")

        async def at_once(allegro):
            allegro.sound()
            times(allegro, spoken(totalMs=900))
            await allegro.say("Yes")

        lines = [("go_on", "A card"), ("wait", ""), ("go_on", "Sure?"), ("goal_reached", "Bye")]
        voices = Voices(lines, [after_a_remark, at_once])
        # An older runtime doesn't tell the first sound.
        assert await timed_call(voices) == ([(1, 8400, 1900), (2, 900, None)], 0, "goal_reached")

    play(scenario)


def test_an_answer_without_a_handover_belongs_to_the_turn_before():
    first, last = (spoken(delegated=False, totalMs=ms, firstSoundMs=ms) for ms in (700, 800))

    async def scenario():
        async def second(allegro):
            # The runtime tells it when it hears the next words, some time before its answer.
            times(allegro, first)
            await asyncio.sleep(0.2)
            await allegro.say("Two")

        voices = Voices([("go_on", "A"), ("go_on", "B"), ("goal_reached", "Bye")], ["One", second])
        voices.last_times = [last]
        assert await timed_call(voices) == ([(1, 700, 700), (2, 800, 800)], 0, "goal_reached")
        # A second stop would be one too many.
        assert [sent["type"] for sent in voices.allegro.controls].count("stop") == 1

    play(scenario)


def test_an_answer_right_after_a_remark_belongs_to_the_turn_before_too():
    guess = spoken(estimated=True, totalMs=2000, firstSoundMs=500)

    async def scenario():
        async def second(allegro):
            times(allegro, guess)
            await asyncio.sleep(0.2)
            allegro.sound()
            times(allegro, spoken(totalMs=600, firstSoundMs=600))
            await allegro.say("Two")

        voices = Voices([("go_on", "A"), ("go_on", "B")], ["One moment. One", second])
        found, untimed, _ = await timed_call(voices, turns=2)
        assert (found, untimed) == ([(1, 2000, 500), (2, 600, 600)], 0)

    play(scenario)


def test_a_time_that_comes_while_the_caller_interrupts_belongs_to_the_answer_before():
    guess = spoken(estimated=True, totalMs=2000, firstSoundMs=500)

    async def scenario():
        async def first(allegro):
            allegro.words("One moment. One")
            heard = allegro.heard
            while allegro.heard == heard:
                await allegro.say("", 0.02)
            # The caller speaks, and the rest of the answer is still heard for a moment.
            await allegro.say("", 0.2)
            times(allegro, guess)
            await allegro.say("", 0.2)

        async def second(allegro):
            allegro.sound()
            times(allegro, spoken(totalMs=600, firstSoundMs=600))
            await allegro.say("Two")

        voices = Voices([("go_on", "A"), ("go_on", "B")], [first, second])
        found, untimed, _ = await timed_call(voices, turns=2, setting="Often")
        assert (found, untimed) == ([(1, 2000, 500), (2, 600, 600)], 0)

    play(scenario)


def test_a_time_without_a_fitting_turn_is_left_out():
    async def scenario():
        voices = Voices([("go_on", "A card"), ("goal_reached", "Bye")])

        async def greet():
            times(voices.allegro, spoken(), spoken(delegated=False))
            await voices.allegro.say("Hello")

        async def interrupted(allegro):
            await allegro.say("One")
            times(allegro, spoken(interrupted=True, totalMs=None, firstSoundMs=None))

        voices.greet, voices.answers = greet, [interrupted]
        # The last words before a hang-up aren't heard, so they don't wait for an answer.
        assert await timed_call(voices) == ([], 1, "goal_reached")

    play(scenario)


def test_an_interruption_keeps_the_time_of_the_answer_that_it_cuts_off():
    async def scenario():
        async def long(allegro):
            allegro.sound()
            times(allegro, spoken(totalMs=900, firstSoundMs=900))
            allegro.interrupted()
            await allegro.say("Your card")

        voices = Voices([("go_on", "A card"), ("goal_reached", "")], [long])
        assert (await timed_call(voices))[:2] == ([(1, 900, 900)], 0)

    play(scenario)


def test_the_end_waits_at_most_a_second_for_the_last_time():
    async def scenario():
        loop, voices = asyncio.get_running_loop(), Voices([("go_on", "A card")])
        voices.silent = True
        over = []

        async def kept(turn, speaker, *_):
            over.append(loop.time())

        found, untimed, ending = await timed_call(voices, turns=1, keep=kept)
        assert (found, untimed, ending) == ([], 1, "turn_limit")
        # The caller is asked once more, half a second, and `call` looks a second after the end.
        assert loop.time() - over[-1] == pytest.approx(2.5, abs=0.2)

    play(scenario)


def test_a_call_that_broke_waits_for_no_time():
    async def scenario():
        voices = Voices(answers=[fails])
        assert (await timed_call(voices))[2] == "conversation_broke"
        assert [sent["type"] for sent in voices.allegro.controls].count("stop") <= 1

    play(scenario)


@pytest.mark.parametrize(
    "fields",
    [
        {"timing": spoken(transcript=PLANTED)},
        {"timing": spoken(totalMs=1, firstSoundMs=2)},
        {"timing": PLANTED},
        {"timing": spoken(), "words": PLANTED},
        {"timing": spoken(), "generation": 2},
        {"timing": spoken(), "generation": True},
        {},
    ],
)
def test_a_wrong_time_is_logged_without_its_values_and_the_call_goes_on(fields):
    dropped = []
    telemetry = SimpleNamespace(diagnostic=lambda name, **said: dropped.append((name, said)))

    async def scenario():
        async def answer(allegro):
            await allegro.say("One")
            allegro.put("turn.timing", **fields)

        voices = Voices([("go_on", "A card"), ("goal_reached", "")], [answer])
        assert await timed_call(voices, telemetry=telemetry) == ([], 1, "goal_reached")

    play(scenario)
    ((name, said),) = dropped
    assert name == "test.turn_timing.dropped" and said["mode"] == "speech"
    assert said.keys() == {"mode", "correlation_id"} and PLANTED not in str(said)


def test_only_the_side_of_the_agents_asks_for_times():
    dropped = []
    telemetry = SimpleNamespace(diagnostic=lambda *_, **__: dropped.append(1))

    async def scenario():
        voices = Voices([("go_on", "A card"), ("goal_reached", "")])
        reply = voices.reply

        async def unasked(turn):
            times(voices.caller, spoken())
            await reply(turn)

        voices.reply = unasked
        assert (await timed_call(voices, telemetry=telemetry))[0] == []
        assert voices.allegro.start["settings"] == {"turnTiming": True}
        assert "settings" not in voices.caller.start

    play(scenario)
    assert not dropped
