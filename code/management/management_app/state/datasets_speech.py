"""Generated speech on the Datasets page: what to make, how many cases that is, and the progress.

The service decides what may start. The number in the dialog comes from the same rules, and a start
sends it along, so that nobody makes another number of cases than the page showed.
"""

import copy
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

import reflex as rx
from pydantic import ValidationError

from management_app.models.evaluation import EvaluationRefused, is_text_channel, parse
from management_app.models.evaluation_speech import (
    JOB_CASES,
    NOISES,
    SPEEDS,
    VOICES,
    Difference,
    SpeechChoice,
    SpeechJob,
    SpeechReason,
)
from management_app.services.evaluation import Actor
from management_app.services.evaluation_speech import EvaluationSpeech, Offer, offered

NO_MODEL = "Speech can't be generated here, because this environment has no model for speech."
NO_STORAGE = "Speech can't be generated here, because this environment can't store audio."
SPEECH_DIALOGS = {"speech": "generate-speech", "variants": "make-variants"}
OPTIONS: dict[str, tuple[str, ...]] = {"voices": VOICES, "speeds": SPEEDS, "noises": NOISES}
NO_CASES = {
    "speech": "This dataset has no text cases.",
    "variants": "This dataset has no spoken cases to vary.",
}
UNREAD = "The progress of the generated speech can't be read right now."
KEPT = "No case was added, and no clip was kept."
# With all clips, another instance can still save the version during a deployment.
UNSURE = "Usually no case was added. Check the newest version before you start again."
REASONS: dict[SpeechReason, str] = {
    "unusable_answer": "The model twice didn't say exactly the text of a case.",
    "refused": "The request for speech or the new version was refused.",
    "unavailable": "The model for speech couldn't be reached for 10 minutes.",
    "too_long": "The speech of a case is longer than 10 minutes.",
    "too_large": "The dataset would get too large.",
    "archived": "The dataset was archived in the meantime.",
    "conflict": "Someone else kept changing the dataset.",
    "time_limit": "It took longer than 18 hours.",
    "interrupted": "The app was restarted in the meantime.",
}
DIFFERENCES: dict[Difference, str] = {
    "more_words": "It said more words.",
    "fewer_words": "It said fewer words.",
    "number": "It said another number.",
    "other_words": "It said other words.",
}


def _cases(number: int) -> str:
    return f"{number} new case{'' if number == 1 else 's'}"


def _sentence(job: SpeechJob) -> str:
    """Why a job added nothing. It never quotes a case."""
    if job.state not in ("failed", "cancelled"):
        return ""
    parts = ["Generating speech was canceled."]
    if job.reason:
        parts = ["Generating speech failed.", REASONS[job.reason]]
    if job.difference:
        parts.append(DIFFERENCES[job.difference])
    if len(job.clips) == job.total:
        return " ".join([*parts, UNSURE])
    return " ".join([*parts, KEPT if job.settled else "Its clips are being removed."])


def _offer_text(kind: str, offer: Offer) -> str:
    """How many cases a start makes, or why it can't start."""
    if offer.problem == "no_cases":
        return NO_CASES[kind]
    if offer.problem == "too_many_variants":
        if not offer.possible:
            return "These choices leave no new variant for every case. Choose something else, too."
        return (
            f"These choices allow at most {offer.possible} per case. "
            "Choose fewer variants, or more voices, speeds or noises."
        )
    if offer.problem == "too_many":
        return f"This would make {_cases(offer.cases)}. A dataset holds at most {JOB_CASES}."
    if offer.problem == "too_long":
        return "The speech of one case would be longer than 10 minutes, so it can't be saved."
    minutes = f"{offer.minutes} spoken minute{'' if offer.minutes == 1 else 's'}"
    return f"This makes {_cases(offer.cases)}, about {minutes}."


class DatasetsSpeech(rx.State, mixin=True):
    # "ready", or why speech can't be generated here; empty until that is known.
    speech_model: str = ""
    speech_chosen: dict[str, list[str]] = {}
    speech_per_case: int = 1
    speech_reset: int = 0
    # The last job, of the dataset that it names.
    speech_job: dict[str, Any] = {}
    speech_cancelling: bool = False

    if TYPE_CHECKING:
        selected: str
        dialog: str
        details: dict[str, Any]
        form: dict[str, str]
        edits: dict[str, int]
        problems: dict[str, str]
        notice: str
        result: str
        result_id: int
        older: int
        saving: bool
        can_create: bool
        focus_id: str
        _dataset_id: str
        _starts_from: int
        _base: dict[str, Any]
        _content: dict[str, Any]

        def _actor(self, *, mutation: bool = False) -> Actor: ...
        def _app(self) -> Any: ...
        def _changeable(self) -> bool: ...
        def _close(self) -> None: ...
        def _open(self, dialog: str, dataset_id: str, starts_from: int, opener: str) -> None: ...
        def _refused(self, error: Exception) -> bool: ...
        async def _show_latest(self, dataset_id: str) -> None: ...

    def _speech(self) -> EvaluationSpeech | None:
        service = getattr(self._app(), "evaluation_speech", None)
        return service if isinstance(service, EvaluationSpeech) else None

    def _show_job(self, job: SpeechJob | None) -> None:
        self.speech_job = (
            {}
            if job is None
            else {
                "dataset": job.dataset.id,
                "number": job.number,
                "open": job.ended_at is None,
                "follows": not job.settled,
                "progress": f"{len(job.clips)} of {job.total}",
                "percent": 100 * len(job.clips) / job.total,
                "sentence": _sentence(job),
            }
        )

    @rx.event
    async def load_speech(self) -> AsyncIterator[Any]:
        """Read whether the model is there and how far the last job of the dataset is."""
        dataset_id, before = self.selected, self.speech_job
        if not dataset_id:
            return
        try:
            actor, service = self._actor(), self._speech()
            if not before.get("open"):
                if service is None:
                    self.speech_model = NO_STORAGE
                else:
                    self.speech_model = "ready" if await service.available() else NO_MODEL
            job = await service.last(actor, dataset_id) if service else None
        except Exception as error:
            if not self._refused(error):
                self.notice = UNREAD
            return
        if self.notice == UNREAD:
            self.notice = ""
        self._show_job(job)
        watched = before.get("open") and before["dataset"] == dataset_id
        if job is None or not watched or job.state != "finished":
            return
        self.result_id += 1
        self.result = f"{_cases(job.total)} added in one new version."
        if not self.older:
            await self._show_latest(dataset_id)
            yield type(self).load_coverage  # type: ignore[attr-defined]

    @rx.var(cache=False)
    def speech_missing(self) -> dict[str, str]:
        """For each dialog, why this dataset has nothing for it; empty if it has."""
        cases = self._content.get("cases", [])
        fitting = {
            "speech": any(is_text_channel(case.get("channel")) for case in cases),
            "variants": any("clip" in case and "variant" not in case for case in cases),
        }
        return {kind: "" if fitting[kind] else reason for kind, reason in NO_CASES.items()}

    @rx.event
    def open_speech(self, kind: str) -> None:
        if kind not in SPEECH_DIALOGS or not self._changeable() or self.speech_model != "ready":
            return
        if self.speech_missing[kind]:
            return
        self._open(kind, self.selected, self.details["version"], SPEECH_DIALOGS[kind])
        self.speech_chosen = {
            "voices": [VOICES[0]],
            "speeds": ["normal"],
            "noises": ["No noise"],
        }
        self.speech_per_case, self.speech_reset = 1, self.speech_reset + 1
        self.form, self.edits = {"accent": ""}, {"accent": 0}

    @rx.event
    def choose_speech(self, group: str, option: str, chosen: bool) -> None:
        if group in self.speech_chosen and option in OPTIONS[group]:
            before = self.speech_chosen[group]
            now = [
                known
                for known in OPTIONS[group]
                if (chosen if known == option else known in before)
            ]
            self.speech_chosen = self.speech_chosen | {group: now}

    @rx.event
    def count_variants(self, value: int, _edit_id: int = 0, reset_id: int = 0) -> None:
        if reset_id == self.speech_reset and 1 <= value <= JOB_CASES:
            self.speech_per_case = value

    def _speech_choice(self) -> tuple[SpeechChoice | None, Offer | None, str]:
        """What the dialog shows: the choices, what they make, and that or the reason as text."""
        for group, chosen in self.speech_chosen.items():
            if not chosen:
                return None, None, f"Choose at least one {group.removesuffix('s')}."
        try:
            choice = SpeechChoice.model_validate(
                {
                    "kind": self.dialog,
                    "accent": self.form["accent"].strip() or None,
                    "perCase": self.speech_per_case,
                }
                | {group: list(chosen) for group, chosen in self.speech_chosen.items()}
            )
        except ValidationError:
            return None, None, "Use at most 200 characters for the accent."
        dataset: Any = parse("dataset", copy.deepcopy(self._base))
        offer = offered(dataset, choice)
        return choice, offer, _offer_text(self.dialog, offer)

    @rx.var(cache=False)
    def speech_offer(self) -> dict[str, Any]:
        if self.dialog not in SPEECH_DIALOGS:
            return {"text": "", "ready": False}
        _, offer, text = self._speech_choice()
        return {"text": text, "ready": offer is not None and not offer.problem}

    @rx.event
    async def start_speech(self) -> AsyncIterator[Any]:
        if self.dialog not in SPEECH_DIALOGS or self.saving:
            return
        choice, offer, _ = self._speech_choice()
        if choice is None or offer is None or offer.problem:
            return
        self.saving, self.notice, self.problems = True, "", {}
        yield
        try:
            actor, service = self._actor(mutation=True), self._speech()
            if service is None:
                raise EvaluationRefused("unavailable", (("speech", "no_model"),))
            dataset = self._dataset_id, self._starts_from
            self._show_job(await service.start(actor, dataset, choice, total=offer.cases))
            self._close()
            self.focus_id = "dataset-cases"
        except EvaluationRefused as error:
            await self._explain_refusal(error)
            if self.notice and not self.dialog:
                yield type(self).load_speech
        except Exception as error:
            if not self._refused(error):
                self.notice = "It's unclear whether this has started. Close this and look."
        finally:
            self.saving = False

    async def _explain_refusal(self, error: EvaluationRefused) -> None:
        problems = dict(error.problems)
        if problems.get("accent"):
            self.problems = {"accent": "This looks like a password or key. Use made-up text."}
        elif problems.get("speech"):
            self.notice = self.speech_model = NO_MODEL
        elif problems.get("job"):
            self._close()
            self.focus_id = "dataset-cases"
            self.notice = "Nothing was started, because this dataset has a job already."
        elif error.code == "conflict":
            await self._show_latest(self._dataset_id)
            if self.details:
                self._starts_from, self._base = self.details["version"], self._content
            self.notice = (
                "Nothing was started, because someone else changed this dataset in the meantime. "
                "Check the number of new cases and start again."
            )
        elif error.code == "limit_reached":
            self.notice = "Nothing was started, because too many jobs are waiting. Try again later."
        elif error.code == "forbidden":
            self.notice = "Nothing was started. Only editors can generate speech."
        elif error.code == "unavailable":
            self.notice = "It's unclear whether this has started. Close this and look."
        else:
            self.notice = "Nothing was started. Close this and look at the dataset again."

    @rx.event
    async def cancel_speech(self) -> AsyncIterator[Any]:
        if not self.speech_job.get("open") or self.speech_cancelling:
            return
        self.speech_cancelling, self.notice = True, ""
        yield
        try:
            actor, service = self._actor(mutation=True), self._speech()
            if service is None:
                raise RuntimeError("datasets_unavailable")
            await service.cancel(actor, self.speech_job["number"])
        except Exception as error:
            if isinstance(error, EvaluationRefused) and error.code == "forbidden":
                self.notice = "Nothing was canceled. Only editors can do that."
            elif not self._refused(error):
                self.notice = "It's unclear whether this was canceled. Try again."
        finally:
            self.speech_cancelling = False
        # It may have saved its cases just before.
        yield type(self).load_speech
        yield rx.set_focus("dataset-cases")
