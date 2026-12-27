"""The audio clip in the case form of the Datasets page.

The browser sends the file to the server itself and names here only the clip's ID. What belongs to
the clip is read from the storage, so that a changed page can't make it up.
"""

from typing import TYPE_CHECKING, Any

import reflex as rx

from management_app.models.evaluation import EvaluationRefused
from management_app.services.evaluation import Actor, EvaluationService

SENDING = "Wait until the clip is sent."
UNUSABLE = "This clip is gone or too old. Choose the file again."
NO_ANSWER = "The clip can't be used right now. Choose the file again."


def clip_length(clip: dict[str, Any] | None) -> str:
    """Minutes and seconds, or nothing without a clip."""
    if clip is None:
        return ""
    minutes, seconds = divmod(max(1, round(clip["durationMs"] / 1000)), 60)
    return f"{minutes}:{seconds:02}"


class DatasetsAudio(rx.State, mixin=True):
    audio_available: bool = False
    clip_sending: bool = False
    clip_length: str = ""
    _clip: dict[str, Any] | None = None

    if TYPE_CHECKING:
        dialog: str
        problems: dict[str, str]
        saving: bool
        unclear: bool

        def _actor(self, *, mutation: bool = False) -> Actor: ...
        def _evaluation(self) -> EvaluationService | None: ...
        def _refused(self, error: Exception) -> bool: ...

    def _drop_clip(self) -> None:
        self._clip, self.clip_length, self.clip_sending = None, "", False

    def _forget_clip_problem(self) -> None:
        self.problems = {key: text for key, text in self.problems.items() if key != "clip"}

    def _can_change_clip(self) -> bool:
        return self.dialog == "case" and not self.unclear and not self.saving

    @rx.event
    def expect_clip(self) -> None:
        """A file was chosen: it replaces the earlier clip, and saving waits for it."""
        if self._can_change_clip():
            self._drop_clip()
            self.clip_sending = True
            self._forget_clip_problem()

    @rx.event
    async def use_clip(self, clip_id: str) -> None:
        """The file is sent; without an ID it was refused, and the field says why."""
        if not self.clip_sending:
            return
        self.clip_sending = False
        self._forget_clip_problem()
        if not clip_id:
            return
        try:
            service = self._evaluation()
            clip = await service.clip(self._actor(), clip_id) if service else None
            if clip is None:
                raise EvaluationRefused("not_found")
            self._clip, self.clip_length = clip, clip_length(clip)
        except Exception as error:
            if not self._refused(error):
                self.problems = self.problems | {"clip": NO_ANSWER}

    @rx.event
    def remove_clip(self) -> Any:
        if not self._can_change_clip():
            return None
        self._drop_clip()
        self._forget_clip_problem()
        return rx.set_focus("dataset-clip")
