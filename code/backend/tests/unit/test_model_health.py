"""The runtime counts the failures of its models and avoids a broken one (issue 740)."""

import pytest

from caller_runtime.observability import Telemetry
from caller_runtime.services.model_health import ModelHealth


class Health(ModelHealth):
    """The counts with a clock that the test sets."""

    def __init__(self):
        self.now = 1000.0
        self.telemetry = Telemetry("caller-runtime", "local")
        super().__init__(self.telemetry, lambda: self.now)

    def fail(self, model, *seconds):
        for after in seconds:
            self.now += after
            self.count(model, False, "text")

    def logged(self):
        return [
            (event["event"], event.get("error_code") or event.get("reason_code"))
            for event in self.telemetry.events
        ]


@pytest.fixture
def health():
    health = Health()
    yield health
    health.telemetry.close()


BROKEN = [("test.model.broken", "strong"), ("test.alert", "model_broken")]


@pytest.mark.parametrize(
    "seconds, broken",
    [([0, 0], False), ([0, 30, 30], True), ([0, 30, 31], False), ([0, 30, 31, 0], True)],
)
def test_three_failures_within_a_minute_break_a_model_once(health, seconds, broken):
    health.fail("strong", *seconds)
    assert health.logged() == (BROKEN if broken else [])
    assert health.avoided("strong", "fast") is broken


def test_a_success_starts_the_count_again_and_repairs_the_model(health):
    health.fail("strong", 0, 0)
    health.count("strong", True, "text")
    health.fail("strong", 0, 0)
    assert not health.avoided("strong", "fast")
    health.fail("strong", 0)
    assert health.avoided("strong", "fast")
    health.count("strong", True, "text")
    assert not health.avoided("strong", "fast")
    health.fail("strong", 0, 0)
    assert health.logged().count(BROKEN[0]) == 1


def test_one_conversation_tries_the_model_again_after_a_minute(health):
    health.fail("strong", 0, 0, 0)
    health.now += 59
    assert health.avoided("strong", "fast")
    health.now += 1
    # One conversation tries it, and the others wait for its result or another minute.
    assert not health.avoided("strong", "fast")
    assert health.avoided("strong", "fast")
    health.now += 60
    assert not health.avoided("strong", "fast")


def test_a_failure_of_a_broken_model_starts_the_minute_again_without_an_alarm(health):
    health.fail("strong", 0, 0, 0, 59)
    health.now += 59
    assert health.avoided("strong", "fast")
    health.now += 1
    assert not health.avoided("strong", "fast")
    assert health.logged() == BROKEN


def test_each_model_has_its_own_count_and_two_broken_ones_keep_their_order(health):
    for model in ("strong", "fast", "voice"):
        health.fail(model, 0, 0)
    assert health.logged() == []
    health.fail("strong", 0)
    assert health.avoided("strong", "fast")
    assert not health.avoided("voice", "other_voice")
    health.fail("fast", 0)
    assert not health.avoided("strong", "fast") and not health.avoided("fast", "strong")


def test_who_wants_the_other_model_leaves_the_next_try_to_others(health):
    health.fail("fast", 0, 0, 0)
    health.now += 60
    assert not health.avoided("strong", "fast")
    assert not health.avoided("fast", "strong")
    assert health.avoided("fast", "strong")
