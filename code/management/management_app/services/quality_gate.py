"""Whether the result of the Quality page allows a publish. What passed is decided elsewhere."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from management_app.services.evaluation_runs import EvaluationRuns
from management_app.services.quality_result import (
    QualityResult,
    QualityState,
    TestedDraft,
    result_of,
)

READ_SECONDS: Final = 5
UNAVAILABLE: Final = "quality_unavailable"
REFUSALS: Final[dict[QualityState, str]] = {
    "none": "quality_not_run",
    "going_on": "quality_pending",
    "scoring": "quality_pending",
    "damaged": "quality_damaged",
    "outdated": "quality_outdated",
    "failed": "quality_failed",
    "no_verdict": "quality_no_verdict",
}


@dataclass(frozen=True, slots=True)
class QualityGate:
    """Where the runs are, and whether this environment requires a result that passed."""

    # A function, because the runs are composed after the drafts.
    runs: Callable[[], EvaluationRuns]
    required: bool = False

    async def result(self, draft: TestedDraft) -> QualityResult | None:
        """The result, or None if it can't be read now. A slow storage never holds up a publish."""
        try:
            async with asyncio.timeout(READ_SECONDS):
                return await result_of(self.runs(), draft)
        except Exception:
            return None


def told(result: QualityResult | None, *, required: bool) -> dict[str, Any]:
    """What the check of a draft says about its result, without anything of the run itself."""
    if result is None:
        return {"state": "unavailable", "required": required}
    answer: dict[str, Any] = {"state": result.state, "required": required}
    if result.share:
        answer["passed"], answer["total"] = result.share
    if result.stopped:
        answer["reason"] = result.stopped
    if result.unchecked:
        answer["limitsUnchecked"] = True
    return answer


def refusal(result: QualityResult | None) -> str | None:
    """Why this result doesn't allow a publish, as a fixed code. Only "passed" allows it."""
    if result is None:
        return UNAVAILABLE
    return None if result.state == "passed" else REFUSALS[result.state]
