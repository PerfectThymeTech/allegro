"""Counts the failures of each model, so that new conversations avoid a broken one."""

from collections.abc import Callable
from time import monotonic
from typing import Literal

from caller_runtime.observability import Telemetry

ModelName = Literal["strong", "fast", "voice", "other_voice"]
SECONDS = 60


class ModelHealth:
    def __init__(
        self, telemetry: Telemetry | None = None, clock: Callable[[], float] = monotonic
    ) -> None:
        self._telemetry, self._clock = telemetry, clock
        self._failures: dict[ModelName, list[float]] = {}
        # The broken models, and until when new conversations avoid them.
        self._broken: dict[ModelName, float] = {}

    def count(self, model: ModelName, worked: bool, mode: str) -> None:
        """Count one voice start, or one text request that was answered or not."""
        now = self._clock()
        if worked:
            self._failures.pop(model, None)
            self._broken.pop(model, None)
        elif model in self._broken:
            self._broken[model] = now + SECONDS
        else:
            recent = [at for at in self._failures.get(model, []) if now - at <= SECONDS]
            self._failures[model] = [*recent, now]
            if len(recent) == 2:
                self._broken[model] = now + SECONDS
                if self._telemetry is not None:
                    self._telemetry.diagnostic("test.model.broken", mode=mode, code=model)
                    self._telemetry.event("test.alert", "failure", mode=mode, reason="model_broken")

    def avoided(self, *pair: ModelName) -> ModelName | None:
        """The model of this pair that a new conversation tries last."""
        broken = [model for model in pair if model in self._broken]
        now = self._clock()
        if len(broken) != 1 or now < self._broken[broken[0]]:
            return broken[0] if len(broken) == 1 else None
        # This conversation tries it again, and the next ones wait for the result.
        self._broken[broken[0]] = now + SECONDS
        return None

    def replaced(self, mode: str, code: str, error: BaseException | None = None) -> None:
        """Log that another model took the place of this one, and why."""
        if self._telemetry is not None:
            name = type(error).__name__ if error else None
            self._telemetry.diagnostic("test.model.replaced", mode=mode, error=name, code=code)
