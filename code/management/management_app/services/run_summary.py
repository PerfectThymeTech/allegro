"""What passed in a run: one decision from its stored results, for every page that shows it."""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Literal

from management_app.models.answer_limits import AnswerLimits
from management_app.models.evaluation import EvaluationDamaged, Judge, SpeechJudge
from management_app.models.evaluation_runs import CallerItem, JudgeRef, Run, RunItem
from management_app.models.judging import Result, misfit
from management_app.services.answer_times import LimitResult, judged_by

PASSING_SCORE = 4

Standing = Literal["passed", "failed", "error", "no_verdict", "cancelled", "open"]
RunVerdict = Literal["cancelled", "stopped", "scoring", "no_verdict", "failed", "passed"]


@dataclass(frozen=True, slots=True)
class ConversationSummary:
    """How a conversation counts and, if a judge decided that, which one and why."""

    position: int
    # The simulated caller; a dataset case has none.
    caller: str | None
    standing: Standing
    judge: str | None = None
    reason: str | None = field(default=None, repr=False)
    judged_by: JudgeRef | None = None
    # The first advisory judge that failed it, if no judge that can block did, and why.
    advised_by: str | None = None
    advice: str | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class JudgeSummary:
    """The conversations that one judge counts. An error counts, but not as passed."""

    id: str
    version: int
    name: str
    gate: bool
    threshold: int
    passed: int
    errors: int
    counted: int

    @property
    def percentage(self) -> int | None:
        """Rounded down, so a rate below the threshold never looks as if it reached it."""
        return self.passed * 100 // self.counted if self.counted else None

    @property
    def below(self) -> bool:
        return self.passed * 100 < self.threshold * self.counted


@dataclass(frozen=True, slots=True)
class RunSummary:
    """The verdict is None while the run goes on."""

    verdict: RunVerdict | None
    # Whether every score is there.
    scored: bool
    conversations: list[ConversationSummary]
    judges: list[JudgeSummary]
    # The conversations of each simulated caller that passed, and those that ended and have a
    # judge that can block. The others can't get a verdict, so they are in no such count.
    callers: dict[str, tuple[int, int]]
    # The same for all dataset cases, and for the conversations of all callers.
    cases: tuple[int, int] = (0, 0)
    called: tuple[int, int] = (0, 0)
    # The same for each version of a dataset.
    datasets: dict[tuple[str, int], tuple[int, int]] = field(default_factory=dict)
    # The limits for the time to the answer that applied to the run, and how it kept each.
    applied: AnswerLimits | None = None
    limits: list[LimitResult] = field(default_factory=list)

    @property
    def late(self) -> list[LimitResult]:
        """The missed limits that block a release."""
        if self.applied is None or not self.applied.blocks:
            return []
        return [limit for limit in self.limits if limit.state == "missed"]

    @property
    def unchecked(self) -> bool:
        """Whether a limit that blocks a release couldn't be checked."""
        blocks = self.applied is not None and self.applied.blocks
        return blocks and any(limit.state == "open" for limit in self.limits)

    @property
    def gates(self) -> list[JudgeSummary]:
        """The judges that can block a release and scored a conversation."""
        return [judge for judge in self.judges if judge.gate and judge.counted]

    @property
    def below(self) -> list[JudgeSummary]:
        return [judge for judge in self.gates if judge.below]

    @property
    def share(self) -> tuple[int, int]:
        """The same for all conversations."""
        return self.cases[0] + self.called[0], self.cases[1] + self.called[1]

    @property
    def failures(self) -> list[ConversationSummary]:
        """The conversations that a judge failed, also if it only advises."""
        return [
            found for found in self.conversations if found.standing == "failed" or found.advised_by
        ]

    def count(self, standing: Standing) -> int:
        return sum(found.standing == standing for found in self.conversations)


def passes(result: Result) -> bool:
    return result.outcome == "pass" or (result.score or 0) >= PASSING_SCORE


def summarize(
    run: Run, results: Iterable[Result], versions: Mapping[tuple[str, int], Judge]
) -> RunSummary:
    """Count the results of a run. `versions` has the judges by ID and version."""
    found = {(result.item, result.judge.id): result for result in results}
    # A run without any judge has no scores to wait for.
    judged = run.judges is not None or run.callers is not None
    scored = run.ended_at is not None and (run.judged_at is not None or not judged)

    def judge(ref: JudgeRef) -> Judge:
        if (ref.id, ref.version) not in versions:
            raise EvaluationDamaged
        return versions[ref.id, ref.version]

    def scores(item: RunItem | CallerItem) -> list[tuple[JudgeRef, Judge, Result | None]]:
        """The judges that apply to this conversation, each with its result if there is one."""
        listed = [
            (ref, judge(ref), found.get((item.position, ref.id))) for ref in run.judges_of(item)
        ]
        caller = isinstance(item, CallerItem)
        spoken = isinstance(item, CallerItem) and item.channel == "voice"
        return [
            (ref, version, result)
            for ref, version, result in listed
            if misfit(version, caller=caller, spoken=spoken) is None
            and (result is None or result.outcome != "not_applicable")
        ]

    def conversation(item: RunItem | CallerItem) -> ConversationSummary:
        caller = item.simulated_caller.id if isinstance(item, CallerItem) else None

        def counts_as(
            standing: Standing,
            ref: JudgeRef | None = None,
            version: Judge | None = None,
            result: Result | None = None,
        ) -> ConversationSummary:
            name = version.name if version else None
            reason = result.reason if result else None
            return ConversationSummary(item.position, caller, standing, name, reason, ref)

        if item.state == "cancelled":
            return counts_as("cancelled")
        if item.state == "failed":
            return counts_as("error")
        gates = [found for found in scores(item) if found[1].gate]
        for ref, version, result in gates:
            if result and result.outcome != "error" and not passes(result):
                return counts_as("failed", ref, version, result)
        for ref, version, result in gates:
            if result.outcome == "error" if result else scored:
                return counts_as("error", ref, version, result)
        if item.state != "finished" or any(result is None for *_, result in gates):
            return counts_as("open")
        return counts_as("passed" if gates else "no_verdict")

    def advised(item: RunItem | CallerItem) -> ConversationSummary:
        shown = conversation(item)
        if shown.standing == "failed":
            return shown
        for _, version, result in scores(item):
            if version.gate or result is None or result.outcome == "error" or passes(result):
                continue
            return replace(shown, advised_by=version.name, advice=result.reason)
        return shown

    passed: Counter[tuple[str, int]] = Counter()
    errors: Counter[tuple[str, int]] = Counter()
    counted: Counter[tuple[str, int]] = Counter()
    for item in run.items:
        if item.state not in {"finished", "failed"}:
            continue
        for ref, _, result in scores(item):
            key = ref.id, ref.version
            if result is None and item.state == "finished" and not scored:
                continue
            counted[key] += 1
            if result is None or result.outcome == "error":
                errors[key] += 1
            elif passes(result):
                passed[key] += 1
    refs = [ref for caller in run.callers or [] for ref in caller.judges] + (run.judges or [])
    judges = [
        JudgeSummary(
            ref.id,
            ref.version,
            version.name,
            version.gate,
            0 if isinstance(version, SpeechJudge) else version.gate_threshold,
            passed[ref.id, ref.version],
            errors[ref.id, ref.version],
            counted[ref.id, ref.version],
        )
        for ref in {(ref.id, ref.version): ref for ref in refs}.values()
        for version in [judge(ref)]
    ]
    conversations = [advised(item) for item in run.items]
    decided = {
        item.position
        for item in run.items
        if item.state in {"finished", "failed"}
        and any(version.gate for _, version, _ in scores(item))
    }

    def share(found: Iterable[ConversationSummary]) -> tuple[int, int]:
        listed = [shown for shown in found if shown.position in decided]
        return sum(shown.standing == "passed" for shown in listed), len(listed)

    callers = {
        caller.id: share(shown for shown in conversations if shown.caller == caller.id)
        for caller in run.callers or []
    }
    counts = RunSummary(
        None,
        scored,
        conversations,
        judges,
        callers,
        cases=share(shown for shown in conversations if shown.caller is None),
        called=share(shown for shown in conversations if shown.caller is not None),
        datasets={
            (ref.id, ref.version): share(
                shown
                for shown, item in zip(conversations, run.items, strict=True)
                if isinstance(item, RunItem)
                and (item.dataset_id, item.dataset_version) == (ref.id, ref.version)
            )
            for ref in run.datasets
        },
        applied=run.limits,
        limits=judged_by(run.limits, run.figures.answers if run.figures else None),
    )
    return replace(counts, verdict=_verdict(run, counts))


def _verdict(run: Run, counts: RunSummary) -> RunVerdict | None:
    if run.ended_at is None:
        return None
    if run.state == "cancelled" or run.state == "stopped":
        return run.state
    if not counts.scored:
        return "scoring"
    if counts.late or counts.below:
        return "failed"
    # Limits that are kept don't say whether the answers were right.
    return "passed" if counts.gates else "no_verdict"
