"""The voice session's busy/listening state and the idle clock it keeps (feature 008, US2, R8)."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

START = datetime(2026, 10, 30, tzinfo=UTC)


class Case:
    """A listening state on a controlled clock; renewals restart a 30 s idle limit."""

    def __init__(self, idle_seconds=30.0):
        from caller_runtime.services.listening import ListeningState

        self.seconds = 0.0
        self.idle = timedelta(seconds=idle_seconds)
        self.renewals = []
        self.pending = 0
        self.working = False
        self.closing = False

        async def renew():
            if self.closing:
                return None
            self.renewals.append(self.seconds)
            return self.utc() + self.idle

        self.state = ListeningState(
            renew=renew,
            idle_deadline=START + self.idle,
            pending_bytes=lambda: self.pending,
            working=lambda: self.working,
            clock=lambda: self.seconds,
        )

    def utc(self):
        return START + timedelta(seconds=self.seconds)

    def advance(self, seconds):
        self.seconds += seconds

    def step(self):
        asyncio.run(self.state.step())


@pytest.mark.parametrize("cause", ["delegation", "output", "playback", "greeting"])
def test_the_session_is_busy_while_the_caller_is_not_expected_to_respond(cause):
    case = Case()
    assert case.state.listening
    if cause == "delegation":
        case.working = True
    elif cause == "output":
        case.state.output()
    elif cause == "playback":
        case.pending = 960
    else:
        case.state.producing(True)
    assert case.state.busy and not case.state.listening
    case.advance(0.49)
    assert case.state.busy
    if cause == "delegation":
        case.working = False
    elif cause == "output":
        # Output counts for 0.5 s after it arrived.
        case.advance(0.01)
    elif cause == "playback":
        case.pending = 0
    else:
        case.state.producing(False)
    assert case.state.listening


def test_greeting_and_goodbye_production_nest():
    case = Case()
    case.state.producing(True)
    case.state.producing(True)
    case.state.producing(False)
    assert case.state.busy
    case.state.producing(False)
    # An extra end never makes the count negative.
    case.state.producing(False)
    assert case.state.listening
    case.state.producing(True)
    assert case.state.busy


def test_busy_to_listening_renews_and_busy_renews_every_ten_seconds():
    case = Case()
    case.step()
    assert case.renewals == []
    case.working = True
    case.step()
    assert case.renewals == []
    for _ in range(80):
        case.advance(0.25)
        case.step()
    # 20 s of work: renewed at 10 s and 20 s.
    assert case.renewals == [10.0, 20.0]
    case.working = False
    case.advance(0.25)
    case.step()
    assert case.renewals == [10.0, 20.0, 20.25]
    assert case.state.idle_deadline == case.utc() + case.idle
    # Listening: no further renewals; the idle clock runs.
    for _ in range(40):
        case.advance(0.25)
        case.step()
    assert len(case.renewals) == 3


def test_a_long_wait_and_answer_never_reach_the_idle_limit():
    from caller_runtime.services.session_end import INACTIVITY_LEAD

    case = Case(idle_seconds=30)
    # The caller asks at 0 s; a 30 s wait, then a 10 s spoken answer, then the caller listens.
    case.working = True
    while case.seconds < 40:
        if case.seconds >= 30:
            case.working = False
            case.state.output()
        case.step()
        idle_limit = case.state.idle_deadline - INACTIVITY_LEAD
        assert case.utc() < idle_limit, case.seconds
        assert case.state.busy
        case.advance(0.25)
    for _ in range(4):
        case.step()
        case.advance(0.25)
    assert case.state.listening
    # The last renewal came when the answer ended: the caller has a full 30 s to respond.
    assert case.state.idle_deadline >= START + timedelta(seconds=70)


def test_renewals_stop_once_the_session_is_closing():
    case = Case()
    case.working = True
    case.advance(10)
    case.closing = True
    case.step()
    deadline = case.state.idle_deadline
    case.advance(10)
    case.step()
    case.working = False
    case.advance(1)
    case.step()
    assert case.renewals == [] and case.state.idle_deadline == deadline


def test_caller_speech_renewals_move_the_deadline_only_forward():
    case = Case()
    later = START + timedelta(seconds=45)
    case.state.renewed(later)
    assert case.state.idle_deadline == later
    case.state.renewed(START + timedelta(seconds=40))
    assert case.state.idle_deadline == later


def test_run_steps_until_the_session_stops_even_after_closing_began():
    from caller_runtime.services import listening

    case = Case()

    async def scenario():
        stopped = asyncio.Event()
        task = asyncio.create_task(case.state.run(stopped))
        case.state.stop()
        # A closing session's state task keeps waiting: its end would read as the session's end.
        await asyncio.sleep(listening.STEP_SECONDS * 2)
        assert not task.done()
        stopped.set()
        await asyncio.wait_for(task, timeout=listening.STEP_SECONDS * 4)

    asyncio.run(scenario())
    assert listening.OUTPUT_QUIET_SECONDS == 0.5 and listening.RENEW_EVERY_SECONDS == 10.0
