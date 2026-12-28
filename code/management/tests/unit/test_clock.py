"""A small correction of the system clock doesn't turn the clock of test sessions back."""

import math
from datetime import UTC, datetime, timedelta

import pytest

from management_app.clock import SteadyClock
from tests.contract.test_browser_tests import permit_signer as permit_signer
from tests.unit.test_security import signing_key as signing_key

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


def test_a_ticket_issued_during_a_small_step_is_valid(permit_signer, monkeypatch):
    signer, permit, system, _ = permit_signer
    clock = SteadyClock(lambda: system[0], lambda: 0.0, 1, lambda: pytest.fail("step refused"))
    monkeypatch.setattr(signer, "_utc_now", clock)
    assert clock() == permit.issued_at
    system[0] -= timedelta(seconds=0.9)
    assert permit == signer.verify(
        signer.sign(permit),
        management_session_digest=permit.management_session_digest,
        tenant_id=permit.tenant_id,
        actor_id=permit.actor_id,
    )
