"""Coverage of the Datasets page: how many cases each scenario has per source, and the gaps.

The numbers are read in the background, so the rest of the page never waits for them. Only the
answer to the newest read is shown, and only while the person may still read datasets.
"""

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

import reflex as rx

from management_app.services.evaluation import Actor, EvaluationService, ItemView

MAX_SCENARIOS = 50
MAX_NAMED = 3
MAX_SUGGESTIONS = 50
# What the sentence calls the cases of each source, in the order of the columns.
CASES = {
    "synthetic": "synthetic cases",
    "simulated_callers": "simulated callers",
    "chats": "chats",
}


def _spellings(scenarios: Mapping[str, Sequence[str]]) -> dict[str, str]:
    """The shown spelling of each scenario: the most common one, else the first in the alphabet."""
    found: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for names in scenarios.values():
        for name in names:
            found[name.casefold()][name] += 1
    return {key: min(names, key=lambda name: (-names[name], name)) for key, names in found.items()}


def _named(names: Sequence[str]) -> str:
    *first, last = names[:MAX_NAMED]
    more = len(names) - MAX_NAMED
    if more > 0:
        first, last = [*first, last], f"{more} more"
    return f"{', '.join(first)} and {last}" if first else last


def _sentence(rows: Sequence[tuple[str, list[int]]]) -> str:
    gaps = [
        f"no {cases} for {_named(names)}"
        for column, cases in enumerate(CASES.values())
        if (names := [name for name, counts in rows if not counts[column]])
    ]
    if not gaps:
        return "Every scenario has cases from every source."
    return f"N{'; '.join(gaps)[1:]}."


def _coverage(datasets: Mapping[str, Any], scenarios: Mapping[str, Sequence[str]]) -> Any:
    """What the card shows, or nothing without cases."""
    spellings, columns = _spellings(scenarios), list(CASES)
    counted: defaultdict[str, list[int]] = defaultdict(lambda: [0] * len(columns))
    for item_id, names in scenarios.items():
        if not datasets[item_id]["judges"]:
            for name in names:
                counted[name.casefold()][columns.index(datasets[item_id]["source"])] += 1
    if not counted:
        return {}
    rows = [(spellings[key], counted[key]) for key in sorted(counted)]
    # Sorting keeps the alphabetical order of scenarios with equally many gaps.
    most = sorted(rows, key=lambda row: -row[1].count(0))[:MAX_SCENARIOS]
    shown = [row for row in rows if row in most]
    gaps = sum(counts.count(0) for _, counts in rows)
    return {
        "scenarios": [name for name, _ in shown],
        "counts": [counts for _, counts in shown],
        "gaps": f"{gaps} gap{'' if gaps == 1 else 's'}" if gaps else "",
        "more": len(rows) - len(shown),
        "sentence": _sentence(rows),
    }


class DatasetsCoverage(rx.State, mixin=True):
    coverage: dict[str, Any] = {}
    coverage_loading: bool = False
    coverage_error: str = ""
    # The listed datasets with cases, whose coverage is shown or being read.
    _covered: dict[str, Any] = {}
    # The shown spelling of each scenario, by its name in lower case.
    _known_scenarios: dict[str, str] = {}
    _coverage_read: int = 0
    _coverage_due: bool = False

    if TYPE_CHECKING:

        def _actor(self, *, mutation: bool = False) -> Actor: ...
        def _evaluation(self) -> EvaluationService | None: ...
        def _refused(self, error: Exception) -> bool: ...

        form: dict[str, Any]

    @rx.var
    def scenario_suggestions(self) -> list[str]:
        """The known scenarios that contain the text typed in the case form."""
        if "scenario" not in self.form:
            return []
        typed = self.form["scenario"].strip().casefold()
        known = sorted(self._known_scenarios.items())
        return [name for key, name in known if typed in key][:MAX_SUGGESTIONS]

    def _known_scenario(self, typed: str) -> str:
        """The shown spelling of a known scenario, else the typed text."""
        return self._known_scenarios.get(typed.strip().casefold(), typed)

    def _clear_coverage(self) -> None:
        """Forget the numbers, and the answer that is still on its way."""
        self._coverage_read += 1
        self.coverage, self.coverage_error = {}, ""
        self._covered, self._known_scenarios = {}, {}
        self.coverage_loading = self._coverage_due = False

    def _expect_coverage(self, items: Sequence[ItemView]) -> None:
        """Let the next `load_coverage` read again if the listed cases changed."""
        listed = {
            item.id: {
                "version": item.version,
                "source": item.summary["source"],
                "judges": item.summary["intendedUse"] == "judges",
            }
            for item in items
            if item.cases
        }
        if listed != self._covered or self.coverage_error:
            known = self._known_scenarios if listed else {}
            self._clear_coverage()
            # The names stay in use until the next answer.
            self._covered, self._known_scenarios = listed, known
            self.coverage_loading = self._coverage_due = bool(listed)

    @rx.event(background=True)
    async def load_coverage(self) -> None:
        async with self:
            if not (self._coverage_due or self.coverage_error):
                return
            self._coverage_read += 1
            self._coverage_due, self.coverage_loading, self.coverage_error = False, True, ""
            newest = self._coverage_read
            versions = {item_id: row["version"] for item_id, row in self._covered.items()}
            try:
                actor, service = self._actor(), self._evaluation()
            except Exception as error:
                self._coverage_failed(error)
                return
        found, failed = {}, None
        try:
            if service is None:
                raise RuntimeError("datasets_unavailable")
            found = await service.scenarios(actor, versions)
        except Exception as error:
            failed = error
        async with self:
            if newest != self._coverage_read:
                return
            try:
                self._actor()
                if failed is not None:
                    raise failed
                self.coverage = _coverage(self._covered, found)
                self._known_scenarios = _spellings(found)
                self.coverage_loading = False
            except Exception as error:
                self._coverage_failed(error)

    def _coverage_failed(self, error: Exception) -> None:
        if not self._refused(error):
            self.coverage_loading, self._known_scenarios = False, {}
            self.coverage_error = "The coverage can't be read right now."
