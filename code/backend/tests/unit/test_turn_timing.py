"""The turn collector: exact sums, limits, interruption and the voice service's timeline."""

import json

import pytest

from caller_runtime.services.turn_timing import MAX_BYTES, MAX_PHASES, MAX_SOUNDS, TurnTiming


class Clock:
    now = 100.0

    def __call__(self):
        return self.now

    def at(self, seconds):
        self.now = 100.0 + seconds


@pytest.fixture
def clock():
    return Clock()


def collector(clock, mode="speech", timed=None):
    logged = []
    timing = TurnTiming(
        mode,
        log=lambda outcome, reason, **values: logged.append((outcome, reason, values)),
        timed=timed,
    )
    timing.clock, timing.asked = clock, True
    return timing, logged


def words(timing, clock, start_ms, end_ms, *, arrives):
    clock.at(arrives)
    timing.caller_words(start_ms, end_ms, generation=1)


def audio(timing, clock, received, sent=None):
    clock.at(received)
    frame = timing.audio_received()
    clock.at(received if sent is None else sent)
    timing.audio_sent(frame)


def delegate(timing, clock, at, offset_ms, task="one"):
    clock.at(at)
    timing.delegated(task, offset_ms=offset_ms, arrived=clock(), generation=1)


def answer(timing, clock, at, task="one"):
    clock.at(at)
    timing.handed_over(task)


def main(event):
    return [
        (phase["kind"], phase["startMs"], phase["durationMs"])
        for phase in event["phases"]
        if phase["kind"] not in {"agent", "tool"}
    ]


def test_text_turn_adds_up_and_nests_tools_in_their_agent(clock):
    timing, logged = collector(clock, "text")
    timing.text_received(clock())
    clock.at(0.1004)
    timing.accepted("text-1")
    clock.at(0.2006)
    timing.step("text-1", "routing")
    clock.at(0.4)
    timing.reply("text-1")  # Text before a handover isn't the reply.
    clock.at(0.5)
    timing.step("text-1", "billing")
    clock.at(0.9)
    timing.tool("text-1", "invoice-lookup", clock() - 0.3, completed=False)
    clock.at(1.0)
    timing.step("text-1", "billing")
    clock.at(1.3)
    timing.reply("text-1")
    clock.at(1.7004)
    timing.completed("text-1")

    (event,) = timing.take()
    assert timing.take() == []
    assert [(p["kind"], p["id"], p["startMs"], p["durationMs"]) for p in event["phases"]] == [
        ("received", None, 0, 100),
        ("delegated", None, 100, 101),
        ("agent", "routing", 201, 299),
        ("agent", "billing", 500, 800),
        ("tool", "invoice-lookup", 600, 300),
        ("reply", None, 1300, 400),
    ]
    assert [p["ok"] for p in event["phases"]] == [None, None, None, None, False, None]
    assert event["totalMs"] == 1700
    assert "firstSoundMs" not in event
    assert event["messageId"] == "text-1" and event["delegated"] is True
    assert sum(p["durationMs"] for p in event["phases"] if p["kind"] != "tool") == 1700
    assert logged == [
        (
            "success",
            "completed",
            {
                "turn_seconds": 1.7,
                "delegated": True,
                "estimated": False,
                "start_seconds": 0.201,
                "agents_seconds": 1.099,
                "answer_seconds": 0.4,
                "handover": False,
            },
        )
    ]


@pytest.mark.parametrize("reply_started", [False, True], ids=["before-delta", "after-delta"])
def test_failed_text_turn_logs_only_the_phases_that_started(clock, reply_started):
    timing, logged = collector(clock, "text")
    timing.text_received(clock())
    clock.at(0.1)
    timing.accepted("text-1")
    clock.at(0.2)
    timing.step("text-1", "routing")
    if reply_started:
        clock.at(0.8)
        timing.reply("text-1")  # The first text.delta.
    clock.at(1.2)
    timing.failed("text-1")

    assert timing.take() == []
    ((outcome, reason, values),) = logged
    assert (outcome, reason) == ("failure", "failed")
    assert values["turn_seconds"] == 1.2
    assert values["start_seconds"] == 0.2
    assert values["agents_seconds"] == (0.6 if reply_started else 1.0)
    assert values["answer_seconds"] == (0.4 if reply_started else 0.0)


def test_delegated_voice_turn_counts_from_the_voice_timeline(clock):
    timing, _ = collector(clock)
    # The words arrive 2 s late; the delegation has the least delay and places the timeline.
    words(timing, clock, 1000, 2000, arrives=4.0)
    delegate(timing, clock, 5.0, offset_ms=4500)
    clock.at(5.1)
    timing.step("one", "billing")
    answer(timing, clock, 6.0)
    audio(timing, clock, 6.4, sent=6.5)
    (event,) = timing.take()
    assert main(event) == [
        ("end_of_turn", 0, 2500),
        ("agents", 2500, 1000),
        ("speech_starts", 3500, 500),
    ]
    assert event["totalMs"] == 4000 and event["estimated"] is False
    assert [p["kind"] for p in event["phases"]] == [
        "end_of_turn",
        "agents",
        "agent",
        "speech_starts",
    ]


@pytest.mark.parametrize(
    ("spoken", "arrives"), [(None, 0), ((900, 1400), 2.0)], ids=["no-words", "stops-after"]
)
def test_unknown_or_late_end_of_sentence_counts_from_the_delegation(clock, spoken, arrives):
    timing, _ = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    if spoken:
        words(timing, clock, *spoken, arrives=arrives)
    answer(timing, clock, 2.0)
    audio(timing, clock, 2.5)
    (event,) = timing.take()
    assert main(event)[0] == ("end_of_turn", 0, 0)
    assert event["estimated"] is True and event["totalMs"] == 1500


@pytest.mark.parametrize("handed", [False, True])
def test_words_after_the_delegation_interrupt_once(clock, handed):
    timing, logged = collector(clock)
    words(timing, clock, 0, 800, arrives=0.9)
    delegate(timing, clock, 1.0, offset_ms=1000)
    words(timing, clock, 900, 950, arrives=1.1)  # Began before the delegation: same turn.
    assert timing.take() == []
    if handed:
        answer(timing, clock, 1.5)
    words(timing, clock, 1600, 1900, arrives=2.0)
    (event,) = timing.take()
    assert event["interrupted"] is True and event["totalMs"] is None
    assert "speech_starts" not in [p["kind"] for p in event["phases"]]
    assert [entry[:2] for entry in logged] == [("success", "interrupted")]
    # The old answer never answers the new words.
    if not handed:
        answer(timing, clock, 2.5)
    audio(timing, clock, 3.0)
    words(timing, clock, 3500, 3600, arrives=3.7)
    timing.finish()
    assert timing.take() == [] and len(logged) == 1


def test_new_delegation_interrupts_and_old_work_is_ignored(clock):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    delegate(timing, clock, 2.0, offset_ms=2000, task="two")
    timing.step("one", "old-agent")
    timing.failed("one")
    answer(timing, clock, 3.0, task="two")
    audio(timing, clock, 3.5)
    first, second = timing.take()
    assert first["interrupted"] is True and second["interrupted"] is False
    assert not any(p["kind"] == "agent" for p in second["phases"])
    assert [entry[1] for entry in logged] == ["interrupted", "completed"]


def test_speech_already_playing_is_not_the_answer(clock):
    timing, _ = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    audio(timing, clock, 1.95)
    answer(timing, clock, 2.0)
    audio(timing, clock, 2.05)  # The remark is still being spoken.
    assert timing.take() == []
    audio(timing, clock, 2.3)
    (event,) = timing.take()
    assert main(event)[-1] == ("speech_starts", 1000, 300)
    # Without a pause, the first audible frame counts, but as an estimate.
    words(timing, clock, 3000, 3100, arrives=3.2)
    delegate(timing, clock, 3.5, offset_ms=3500, task="two")
    audio(timing, clock, 3.95)
    answer(timing, clock, 4.0, task="two")
    audio(timing, clock, 4.05)
    timing.finish()
    (event,) = timing.take()
    assert main(event)[-1][2] == 50 and event["estimated"] is True


@pytest.mark.parametrize(
    ("remarks", "first"),
    [
        # Each remark is received and sent; the caller stops at 1 s, the answer is sent at 9.4 s.
        ([], 8400),
        ([(2.8, 2.9)], 1900),
        ([(2.8, 2.9), (5.0, 5.1), (7.0, 7.1)], 1900),
        # It began before the caller stopped, so only the next one is a first sound.
        ([(0.5, 0.6)], 8400),
        ([(0.5, 0.6), (0.65, 0.7), (4.0, 4.1)], 3100),
        # It arrived while the caller spoke, but was heard afterwards.
        ([(0.9, 1.3)], 300),
        # It was held back and never sent.
        ([(3.0, None)], 8400),
    ],
    ids=["none", "one", "several", "before", "over-the-end", "held", "never-sent"],
)
def test_the_first_sound_is_a_remark_or_the_answer(clock, remarks, first):
    timing, _ = collector(clock)
    for received, sent in (remark for remark in remarks if remark[0] < 0.8):
        audio(timing, clock, received, sent=sent)
    clock.at(0.9)
    overlapping = timing.audio_received() if remarks[:1] == [(0.9, 1.3)] else None
    words(timing, clock, 0, 1000, arrives=1.0)
    delegate(timing, clock, 1.2, offset_ms=1200)
    if overlapping is not None:
        clock.at(1.3)
        timing.audio_sent(overlapping)
    for received, sent in (remark for remark in remarks if remark[0] > 1.2):
        clock.at(received)
        frame = timing.audio_received()
        if sent is not None:
            clock.at(sent)
            timing.audio_sent(frame)
    answer(timing, clock, 9.0)
    audio(timing, clock, 9.3, sent=9.4)
    (event,) = timing.take()
    assert (event["firstSoundMs"], event["totalMs"]) == (first, 8400)


def test_the_first_sound_of_each_turn_is_its_own(clock):
    timing, _ = collector(clock)
    # An interrupted turn has none, also after a remark.
    words(timing, clock, 0, 1000, arrives=1.0)
    delegate(timing, clock, 1.2, offset_ms=1200)
    audio(timing, clock, 2.0)
    words(timing, clock, 3000, 4000, arrives=4.0)
    # The next turn is answered without the agents, and its remark isn't that of the first one.
    audio(timing, clock, 4.8)
    words(timing, clock, 6000, 7000, arrives=7.0)
    delegate(timing, clock, 7.1, offset_ms=7100, task="two")
    audio(timing, clock, 7.6)
    answer(timing, clock, 8.0, task="two")
    audio(timing, clock, 8.5)
    assert [(event["firstSoundMs"], event["totalMs"]) for event in timing.take()] == [
        (None, None),
        (800, 800),
        (600, 1500),
    ]


def test_more_lines_than_are_kept_before_a_turn_leave_its_first_sound_right(clock):
    timing, _ = collector(clock)
    words(timing, clock, 0, 100, arrives=0.1)
    for index in range(MAX_SOUNDS + 10):
        audio(timing, clock, 1 + index / 2)
    assert len(timing._sounds) == MAX_SOUNDS
    words(timing, clock, 59000, 60000, arrives=60.0)
    delegate(timing, clock, 60.2, offset_ms=60200)
    audio(timing, clock, 61.0)
    answer(timing, clock, 62.0)
    audio(timing, clock, 63.0)
    event = timing.take()[-1]
    assert (event["firstSoundMs"], event["totalMs"]) == (1000, 3000)
    timing.finish()
    assert not timing._sounds


def test_undelegated_turn_ends_when_the_caller_speaks_again(clock):
    timing, logged = collector(clock)
    words(timing, clock, 0, 1000, arrives=1.0)
    audio(timing, clock, 1.6, sent=1.7)
    words(timing, clock, 1000, 1200, arrives=1.9)  # Late words of the same sentence.
    assert timing.take() == [] and logged == []
    words(timing, clock, 3000, 3300, arrives=3.4)
    (event,) = timing.take()
    assert event["delegated"] is False and event["estimated"] is False
    assert main(event) == [("end_of_turn", 0, 400), ("speech_starts", 400, 100)]
    assert event["totalMs"] == 500
    assert event["limits"]["usedMs"] == event["limits"]["usedSteps"] == 0
    # The new words had no answer, so ending the test adds nothing.
    timing.finish()
    assert timing.take() == [] and len(logged) == 1


def test_undelegated_wait_is_never_negative(clock):
    timing, _ = collector(clock)
    words(timing, clock, 0, 1000, arrives=1.0)
    audio(timing, clock, 1.3)
    words(timing, clock, 1200, 1800, arrives=1.9)
    timing.finish()
    (event,) = timing.take()
    assert main(event)[0] == ("end_of_turn", 0, 0)
    assert event["estimated"] is True and event["totalMs"] == 0


def test_remark_before_a_delegation_is_dropped_unless_words_came_between(clock):
    timing, logged = collector(clock)
    words(timing, clock, 0, 1000, arrives=1.0)
    audio(timing, clock, 1.5)
    delegate(timing, clock, 3.0, offset_ms=3000)
    assert timing.take() == []
    # Words spoken between the answer and the delegation make the answer its own turn.
    words(timing, clock, 2000, 2600, arrives=3.2)
    (spoken,) = timing.take()
    assert spoken["delegated"] is False and spoken["totalMs"] == 500
    answer(timing, clock, 4.0)
    audio(timing, clock, 4.5)
    (event,) = timing.take()
    assert event["delegated"] is True and main(event)[0] == ("end_of_turn", 0, 400)
    assert len(logged) == 2


def test_new_voice_connection_starts_a_new_timeline(clock):
    timing, _ = collector(clock)
    words(timing, clock, 60000, 61000, arrives=61.0)
    clock.at(62.0)
    timing.delegated("one", offset_ms=500, arrived=clock(), generation=2)
    answer(timing, clock, 63.0)
    audio(timing, clock, 63.5)
    (event,) = timing.take()
    assert event["estimated"] is True and event["totalMs"] == 1500


def test_first_answer_audio_on_new_voice_connection_does_not_need_a_pause(clock):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    answer(timing, clock, 1.5)
    audio(timing, clock, 2.0)
    assert len(timing.take()) == 1

    clock.at(2.05)
    timing.caller_words(0, 40, generation=2)
    clock.at(2.08)
    timing.delegated("two", offset_ms=70, arrived=clock(), generation=2)
    answer(timing, clock, 2.1, task="two")
    audio(timing, clock, 2.15, sent=2.16)

    (event,) = timing.take()
    assert event["interrupted"] is False and event["estimated"] is False
    assert main(event)[-1] == ("speech_starts", 50, 60)
    assert [entry[:2] for entry in logged] == [("success", "completed"), ("success", "completed")]


@pytest.mark.parametrize("handed", [False, True], ids=["work-failed", "client-left"])
def test_failed_turn_is_logged_with_its_time_so_far_and_sends_nothing(clock, handed):
    timing, logged = collector(clock)
    words(timing, clock, 0, 1000, arrives=1.0)
    delegate(timing, clock, 1.5, offset_ms=1500)
    if handed:
        answer(timing, clock, 2.5)
    clock.at(3.5)
    if not handed:
        timing.failed("one")
    timing.finish()
    assert timing.take() == []
    ((outcome, reason, values),) = logged
    assert (outcome, reason) == ("failure", "failed")
    assert values["turn_seconds"] == 2.5
    assert values["start_seconds"] == 0.5
    assert values["agents_seconds"] == (1.0 if handed else 2.0)
    assert values["answer_seconds"] == (1.0 if handed else 0.0)


@pytest.mark.parametrize("arrival", ["before-fallback", "late", "after-fallback"])
def test_fallback_audio_is_not_the_answer_to_the_next_words(clock, arrival):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    clock.at(2.0)
    timing.failed("one")
    clock.at(2.1)
    timing.handed_over("one", fallback=True)
    if arrival == "before-fallback":
        words(timing, clock, 2200, 2400, arrives=2.4)
    audio(timing, clock, 2.5, sent=2.6)
    if arrival != "before-fallback":
        start, end = (2200, 2400) if arrival == "late" else (2700, 2800)
        words(timing, clock, start, end, arrives=2.8)
    audio(timing, clock, 3.0, sent=3.1)  # The actual undelegated answer.
    timing.finish()

    (event,) = timing.take()
    assert event["delegated"] is False
    expected = 200 if arrival == "after-fallback" else 600
    assert main(event) == [
        ("end_of_turn", 0, expected),
        ("speech_starts", expected, 100),
    ]
    assert [entry[:2] for entry in logged] == [("failure", "failed"), ("success", "completed")]


def test_fallback_audio_does_not_complete_a_new_delegation(clock):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    clock.at(2.0)
    timing.failed("one")
    clock.at(2.1)
    timing.handed_over("one", fallback=True)
    words(timing, clock, 2200, 2400, arrives=2.4)
    delegate(timing, clock, 2.5, offset_ms=2500, task="two")
    answer(timing, clock, 2.7, task="two")
    audio(timing, clock, 2.8)
    audio(timing, clock, 2.9)
    assert timing.take() == []

    audio(timing, clock, 3.2)
    (event,) = timing.take()
    assert event["delegated"] is True
    assert main(event)[-1] == ("speech_starts", 300, 500)
    assert [entry[:2] for entry in logged] == [
        ("failure", "failed"),
        ("success", "completed"),
    ]


def test_fallback_without_a_leading_pause_does_not_hide_the_next_answer(clock):
    timing, logged = collector(clock)
    words(timing, clock, 0, 800, arrives=0.8)
    delegate(timing, clock, 1.0, offset_ms=1000)
    audio(timing, clock, 1.9)  # Wait remark.
    clock.at(1.95)
    timing.failed("one")
    timing.handed_over("one", fallback=True)
    audio(timing, clock, 2.0)
    audio(timing, clock, 2.1)
    assert timing.take() == []

    words(timing, clock, 2300, 2450, arrives=2.45)
    delegate(timing, clock, 2.5, offset_ms=2500, task="two")
    answer(timing, clock, 2.7, task="two")
    audio(timing, clock, 2.9, sent=3.0)

    (event,) = timing.take()
    assert event["delegated"] is True and event["interrupted"] is False
    assert main(event)[-1] == ("speech_starts", 250, 300)
    timing.finish()
    assert timing.take() == []
    assert [entry[:2] for entry in logged] == [("failure", "failed"), ("success", "completed")]


def test_later_parts_of_a_heard_answer_do_not_hide_the_next_answer(clock):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    answer(timing, clock, 1.5)
    audio(timing, clock, 2.0)
    assert len(timing.take()) == 1
    answer(timing, clock, 2.05)  # The second part continues the first one without a pause.
    audio(timing, clock, 2.1)
    audio(timing, clock, 2.2)

    words(timing, clock, 3000, 3300, arrives=3.3)
    audio(timing, clock, 3.7)
    timing.finish()
    (event,) = timing.take()
    assert event["delegated"] is False and event["totalMs"] == 400
    assert [entry[1] for entry in logged] == ["completed", "completed"]


def test_an_answer_interrupted_before_it_was_sent_does_not_hide_the_next_answer(clock):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    answer(timing, clock, 1.5)
    clock.at(2.0)
    timing.audio_received()  # The first audio waits behind earlier output.
    words(timing, clock, 2050, 2150, arrives=2.15)
    audio(timing, clock, 2.18)  # The interrupted answer goes on without a pause.

    audio(timing, clock, 2.6)
    timing.finish()
    interrupted, answered = timing.take()
    assert interrupted["interrupted"] is True
    assert answered["delegated"] is False and answered["totalMs"] == 450
    assert [entry[1] for entry in logged] == ["interrupted", "completed"]


def test_every_late_part_of_an_interrupted_answer_is_old_speech(clock):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    words(timing, clock, 1500, 1800, arrives=1.8)
    for part in (2.0, 4.0):
        answer(timing, clock, part)
        audio(timing, clock, part + 0.5)
        audio(timing, clock, part + 0.6)
    timing.finish()
    assert len(timing.take()) == 1 and [entry[1] for entry in logged] == ["interrupted"]


def test_a_late_answer_does_not_answer_words_after_a_newer_delegation(clock):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    delegate(timing, clock, 2.0, offset_ms=2000, task="two")
    answer(timing, clock, 2.5)
    words(timing, clock, 2600, 2700, arrives=2.7)
    audio(timing, clock, 3.0)  # The answer to the first delegation.
    timing.finish()
    assert len(timing.take()) == 2
    assert [entry[1] for entry in logged] == ["interrupted", "interrupted"]


@pytest.mark.parametrize("order", ["words-first", "late-words", "before-the-interruption"])
def test_a_remark_for_an_interrupted_turn_is_not_the_answer_to_the_next_words(clock, order):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    if order == "before-the-interruption":
        clock.at(1.9)
        timing.other_line()
    words(timing, clock, 1500, 1800, arrives=2.0)
    if order != "before-the-interruption":
        clock.at(2.1)
        timing.other_line()
    audio(timing, clock, 2.5)
    audio(timing, clock, 2.6)
    if order == "late-words":
        words(timing, clock, 1900, 2300, arrives=2.7)
    assert len(timing.take()) == 1 and len(logged) == 1

    audio(timing, clock, 3.0)  # The actual undelegated answer.
    timing.finish()
    (event,) = timing.take()
    assert event["delegated"] is False
    assert event["totalMs"] == (700 if order == "late-words" else 1200)


def test_a_remark_that_was_never_spoken_does_not_hide_the_answer(clock):
    timing, _ = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    timing.other_line()
    answer(timing, clock, 2.0)
    audio(timing, clock, 2.5)
    (event,) = timing.take()
    assert event["interrupted"] is False and event["totalMs"] == 1500


@pytest.mark.parametrize("arrives", [0.7, 1.2])
def test_the_greeting_is_not_the_answer_to_words_that_overlap_it(clock, arrives):
    timing, logged = collector(clock)
    clock.at(0.5)
    timing.other_line()
    for moment in sorted([0.8, 0.9, 1.0, arrives]):
        if moment == arrives:
            words(timing, clock, 500, arrives * 1000, arrives=arrives)
        else:
            audio(timing, clock, moment)
    audio(timing, clock, 1.9)  # A real answer counts as before.
    timing.finish()
    (event,) = timing.take()
    assert event["delegated"] is False and len(logged) == 1
    assert event["totalMs"] == round((1.9 - arrives) * 1000)


def test_largest_turn_keeps_its_agents_and_stays_within_the_limits(clock):
    timing, _ = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    agents = [str(index) + "a" * 127 for index in range(8)]
    for index, agent in enumerate(agents):
        clock.at(2.0 + index)
        timing.step("one", agent)
        timing.tool("one", "t" * 128, clock(), completed=True)
        timing.handover("one", agent, "b" * 128, "refused_step_limit")
    answer(timing, clock, 11.0)
    audio(timing, clock, 11.5)
    (event,) = timing.take()
    size = len(json.dumps(event, separators=(",", ":")).encode())
    assert size <= MAX_BYTES and len(event["phases"]) <= MAX_PHASES
    assert event["truncated"] is True
    assert event["firstSoundMs"] == event["totalMs"]
    assert [p["id"] for p in event["phases"] if p["kind"] == "agent"] == agents
    assert len(main(event)) == 3 and event["totalMs"] == 10500


def test_a_client_that_did_not_ask_gets_only_the_log_entry(clock):
    timing, logged = collector(clock, "text")
    timing.asked = False
    timing.text_received(clock())
    timing.accepted("text-1")
    timing.completed("text-1")
    assert timing.take() == [] and [entry[1] for entry in logged] == ["completed"]


@pytest.mark.parametrize("asked", [True, False])
def test_only_completed_turns_are_counted_whether_or_not_the_client_asked(clock, asked):
    counted = []
    timing, logged = collector(clock, timed=lambda *turn: counted.append(turn))
    timing.asked = asked
    delegate(timing, clock, 1.0, offset_ms=1000)  # Without known words: estimated.
    answer(timing, clock, 2.0)
    audio(timing, clock, 2.5)
    words(timing, clock, 3000, 4000, arrives=4.0)
    delegate(timing, clock, 4.5, offset_ms=4500, task="two")
    words(timing, clock, 4600, 4800, arrives=4.8)  # Interrupts the delegated turn.
    audio(timing, clock, 5.5)  # Answers the new words.
    delegate(timing, clock, 9.0, offset_ms=9000, task="three")
    timing.failed("three")
    timing.finish()
    reasons = [reason for _, reason, _ in logged]
    assert "interrupted" in reasons and reasons[-1] == "failed"
    assert counted == [
        (round(values["turn_seconds"] * 1000), values["estimated"])
        for _, reason, values in logged
        if reason == "completed"
    ]
    assert counted[0] == (1500, True)


def test_a_completed_text_turn_is_counted_and_a_failed_one_is_not(clock):
    counted = []
    for outcome in ("completed", "failed"):
        clock.at(0)
        timing, _ = collector(clock, "text", timed=lambda *turn: counted.append(turn))
        timing.text_received(clock())
        timing.accepted("text-1")
        clock.at(1.2)
        getattr(timing, outcome)("text-1")
        timing.finish()
    assert counted == [(1200, False)]


def test_an_early_answer_counts_from_its_first_word_and_shows_the_pause(clock):
    """Feature 587 (FR-012, SC-004): the first sentence is spoken while the agent writes."""
    timing, logged = collector(clock)
    words(timing, clock, 0, 800, arrives=0.9)
    delegate(timing, clock, 1.0, offset_ms=1000)
    timing.other_line()  # A remark that is still unspoken gives way to the answer.
    timing.handover("one", "routing", "billing", "applied")
    clock.at(2.0)
    timing.handed_over("one", early=True)
    audio(timing, clock, 2.5)
    audio(timing, clock, 3.0)
    assert not logged and not timing.take()  # The agent still writes.
    clock.at(3.1)
    timing.handed_over("one", early=True)  # A long first sentence has several parts.
    audio(timing, clock, 3.4)
    clock.at(3.5)
    timing.written("one")
    answer(timing, clock, 3.6)
    assert not logged and not timing.take()
    clock.at(4.1)
    timing.rest_begun("one")
    audio(timing, clock, 4.15)
    ((outcome, reason, values),) = logged
    assert (outcome, reason) == ("success", "completed")
    assert values == {
        "turn_seconds": 1.7,
        "delegated": True,
        "estimated": False,
        "start_seconds": 0.2,
        "agents_seconds": 1.0,
        "answer_seconds": 0.5,
        "handover": True,
        "early": True,
        "written_seconds": 2.7,
        "rest_wait_seconds": 0.1,
        "pause_seconds": 0.75,
    }
    (event,) = timing.take()
    assert (event["firstSoundMs"], event["totalMs"]) == (1700, 1700)
    answer(timing, clock, 4.2)
    audio(timing, clock, 5.0)
    timing.finish()
    assert len(logged) == 1 and not timing.take()


def test_a_complete_answer_shows_when_it_was_written(clock):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    timing.handover("one", "routing", "billing", "refused_graph")
    clock.at(2.0)
    timing.written("one")
    answer(timing, clock, 2.1)
    audio(timing, clock, 2.5)
    ((_, reason, values),) = logged
    assert reason == "completed" and values["turn_seconds"] == 1.5
    assert values["written_seconds"] == 1.0 and "pause_seconds" not in values
    assert (values["handover"], values["early"]) == (False, False)


def test_a_sentence_before_a_tool_or_a_handover_is_not_the_answer(clock):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    clock.at(1.5)
    timing.handed_over("one", early=True)
    audio(timing, clock, 2.0)
    clock.at(2.5)
    timing.taken_back("one")
    timing.other_line()
    audio(timing, clock, 3.0)  # A remark during the new wait.
    clock.at(4.0)
    timing.written("one")
    answer(timing, clock, 4.0)
    audio(timing, clock, 4.5)
    ((_, reason, values),) = logged
    assert reason == "completed" and values["turn_seconds"] == 3.5
    assert values["early"] is False and values["written_seconds"] == 3.0
    assert values["agents_seconds"] == 3.0
    (event,) = timing.take()
    # The sentence before the tool was the first thing the caller heard.
    assert (event["firstSoundMs"], event["totalMs"]) == (1000, 3500)


@pytest.mark.parametrize("end", ["interruption", "delegation", "failure", "end of the call"])
@pytest.mark.parametrize("state", ["writes", "written", "written and heard"])
def test_an_early_answer_counts_only_when_it_was_written_and_heard(clock, end, state):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    clock.at(1.5)
    timing.handed_over("one", early=True)
    if state != "written":
        audio(timing, clock, 2.0)
    if state != "writes":
        clock.at(2.5)
        timing.written("one")
    if end == "interruption":
        words(timing, clock, 2700, 2900, arrives=3.0)
    elif end == "delegation":
        delegate(timing, clock, 3.0, offset_ms=3000, task="two")
    else:
        clock.at(3.0)
        if end == "failure":
            timing.handed_over("one", fallback=True)
            timing.failed("one")
        else:
            timing.finish()
    ((_, reason, values),) = logged
    ended = "interrupted" if end in {"interruption", "delegation"} else "failed"
    done = state == "written and heard"
    assert reason == ("completed" if done else ended)
    assert values["turn_seconds"] == (1.0 if done else 2.0) and values["early"] is True
    assert ("written_seconds" in values) == (state != "writes") and "pause_seconds" not in values
    events = timing.take()
    assert [event["totalMs"] for event in events] == (
        [1000] if done else [None] if ended == "interrupted" else []
    )
    # What the old request still does isn't an answer to anything.
    timing.taken_back("one")
    timing.written("one")
    if end == "delegation":
        answer(timing, clock, 4.0, task="two")
        audio(timing, clock, 4.5)
        assert [entry[1] for entry in logged] == [reason, "completed"]
    else:
        timing.finish()
        assert len(logged) == 1


def test_an_early_answer_after_other_speech_without_a_pause_is_an_estimate(clock):
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    audio(timing, clock, 1.95)
    clock.at(2.0)
    timing.handed_over("one", early=True)
    audio(timing, clock, 2.05)
    clock.at(2.1)
    timing.written("one")
    answer(timing, clock, 2.1)
    audio(timing, clock, 2.15)  # The first sentence goes on.
    assert not logged
    timing.rest_begun("one")
    audio(timing, clock, 2.65)
    ((_, reason, values),) = logged
    assert reason == "completed" and values["estimated"] is True
    assert values["turn_seconds"] == 1.05 and values["pause_seconds"] == 0.5
    assert values["rest_wait_seconds"] == 0


@pytest.mark.parametrize("noticed", ["before its sound", "after its sound"])
@pytest.mark.parametrize("given", ["early", "late"])
def test_a_breath_inside_the_first_sentence_is_not_the_pause(clock, given, noticed):
    """Issue 675 (SC-005): the pause is the silence before the rest, however early it was given."""
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    clock.at(2.0)
    timing.handed_over("one", early=True)
    clock.at(2.1)
    timing.written("one")
    audio(timing, clock, 2.5)
    if given == "early":
        answer(timing, clock, 2.6)
    audio(timing, clock, 2.8)  # After a breath, the first sentence goes on.
    audio(timing, clock, 2.9)
    if given == "late":
        answer(timing, clock, 3.5)
    timing.rest_begun("another")
    if noticed == "before its sound":
        clock.at(4.3)
        timing.rest_begun("one")
    audio(timing, clock, 4.4)
    if noticed == "after its sound":
        assert not logged
        timing.rest_begun("one")
        audio(timing, clock, 4.45)
    ((_, reason, values),) = logged
    assert (reason, values["turn_seconds"], values["pause_seconds"]) == ("completed", 1.5, 1.5)
    assert values["rest_wait_seconds"] == (0.5 if given == "early" else 1.4)


@pytest.mark.parametrize("attempts", [0, 1, 2])
def test_the_wait_of_the_rest_ends_when_it_is_given_first(clock, attempts):
    """Issue 675 (FR-008): a second attempt doesn't change it, and without a rest there is none."""
    timing, logged = collector(clock)
    delegate(timing, clock, 1.0, offset_ms=1000)
    clock.at(2.0)
    timing.handed_over("one", early=True)
    audio(timing, clock, 2.5)
    clock.at(3.0)
    timing.written("one")
    for attempt in range(attempts):
        answer(timing, clock, 3.25 + attempt)
    clock.at(6.0)
    timing.finish()
    ((_, reason, values),) = logged
    assert reason == "completed" and "pause_seconds" not in values
    assert values.get("rest_wait_seconds") == (0.25 if attempts else None)
