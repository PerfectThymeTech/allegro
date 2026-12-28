"""A small correction of the system clock doesn't turn the clock of test sessions back."""

import math
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from caller_runtime.clock import SteadyClock
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import signed_test_permit as signed_test_permit

START = datetime(2026, 10, 30, tzinfo=UTC)


@pytest.mark.parametrize(
    ("skew", "readings", "given", "refusals"),
    [
        pytest.param(1, [(10, 0), (15, 5)], [10, 15], 0, id="no-step"),
        pytest.param(
            1,
            [(10, 0), (9.5, 0), (9.75, 0.25), (10.5, 1)],
            [10, 10, 10, 10.5],
            0,
            id="small-step-holds-until-caught-up",
        ),
        pytest.param(1, [(10, 0), (9, 0)], [10, 10], 0, id="exactly-the-skew"),
        pytest.param(1, [(10, 0), (8.75, 0), (9, 0.25)], [10, 8.75, 9], 1, id="larger-step"),
        pytest.param(
            1, [(10, 0), (9.25, 0), (8.5, 0)], [10, 10, 8.5], 1, id="small-steps-that-add-up"
        ),
        pytest.param(
            1,
            [(10, 0), (9.25, 0), (10.25, 1), (9.5, 1)],
            [10, 10, 10.25, 10.25],
            0,
            id="small-steps-after-catching-up",
        ),
        pytest.param(1, [(10, 0), (11.5, 0), (12, 0.5)], [10, 11.5, 12], 1, id="jump-ahead"),
        pytest.param(
            1, [(10, 5), (10, 4.75), (10.25, 5)], [10, 10, 10.25], 1, id="elapsed-time-goes-back"
        ),
        pytest.param(
            1, [(10, 0), (10, math.nan), (10, 0), (9.5, 0)], [10, 10, 10, 10], 1, id="no-tick"
        ),
        pytest.param(1, [(10, math.inf), (10, 0)], [10, 10], 1, id="no-first-tick"),
        pytest.param(0, [(10, 0), (9.5, 0)], [10, 9.5], 1, id="no-skew-allowed"),
    ],
)
def test_the_clock_holds_through_small_steps_and_reports_each_refused_one(
    skew, readings, given, refusals
):
    now, ticks = zip(*readings, strict=True)
    system, elapsed, refused = iter(now), iter(ticks), []
    clock = SteadyClock(
        lambda: START + timedelta(seconds=next(system)),
        lambda: next(elapsed),
        skew,
        lambda: refused.append(True),
    )
    assert [(clock() - START).total_seconds() for _ in readings] == given
    assert len(refused) == refusals


@pytest.mark.parametrize(("step", "refused"), [(0.9, False), (1.5, True)])
def test_the_runtime_logs_only_a_refused_step(
    reviewed_runtime_options, signed_test_permit, step, refused
):
    from caller_runtime.composition import ConversationRuntime, RuntimeOptions
    from caller_runtime.observability import Telemetry

    public, _, clock, _ = signed_test_permit
    offset = 0.0
    runtime = ConversationRuntime(
        options=RuntimeOptions(**(reviewed_runtime_options | {"max_clock_skew_seconds": 1})),
        owner_id="runtime-fixture-owner",
        container_factory=AsyncMock(),
        credential_factory=AsyncMock(),
        workload_identity=SimpleNamespace(require_runtime=AsyncMock()),
        verification_keys={"manager-fixture-key": public},
        utc_now=lambda: clock.utc_now() - timedelta(seconds=offset),
        monotonic=clock.monotonic,
    )
    runtime._telemetry = Telemetry("caller-runtime", "live")
    try:
        before = runtime._utc_now()
        offset = step
        assert (runtime._utc_now() < before) is refused
        runtime._utc_now()
        events = [
            (event["event"], event["severity"], event["error_code"], "kind" in event)
            for event in runtime._telemetry.events
        ]
        assert events == [("test.clock.refused", "WARNING", "clock_unavailable", False)] * refused
    finally:
        runtime._telemetry.close()
