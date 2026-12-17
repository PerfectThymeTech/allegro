"""Fixed-dimension evaluation metrics, spans and structured events without request data."""

import json
import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from enum import StrEnum
from time import monotonic
from uuid import uuid4

from opentelemetry import metrics, trace

LOGGER = logging.getLogger("evaluation")
_correlation = ContextVar("evaluation_correlation", default="")


def correlation_id(value: str | None) -> str:
    if value and re.fullmatch(
        r"[a-fA-F0-9]{32}|[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}", value
    ):
        return value
    return uuid4().hex


class Signal(StrEnum):
    SATURATION = "saturation"
    PURGE_LATE = "purge.late"
    PURGE_FAILURE = "purge.failure"
    HEARTBEAT = "purge.heartbeat"


class Telemetry:
    def __init__(
        self,
        environment: str,
        tracer: trace.Tracer | None = None,
        meter: metrics.Meter | None = None,
    ) -> None:
        self.environment = environment
        self.tracer = tracer or trace.get_tracer("evaluation")
        meter = meter or metrics.get_meter("evaluation")
        self.duration = meter.create_histogram("evaluation.request.duration", unit="s")
        self.failures = meter.create_counter("evaluation.dependency.failures")
        self.signals = {signal: meter.create_histogram("evaluation." + signal) for signal in Signal}

    def event(self, name: str, outcome: str, value: float = 1) -> None:
        level = logging.ERROR if outcome == "failure" else logging.INFO
        event = {
            "timestamp": datetime.now(UTC).isoformat(),
            "severity": logging.getLevelName(level),
            "service": "evaluation",
            "environment": self.environment,
            "event": "evaluation." + name,
            "outcome": outcome,
            "correlation_id": _correlation.get() or uuid4().hex,
            "value": value,
        }
        context = trace.get_current_span().get_span_context()
        if context.is_valid:
            event["trace_id"] = trace.format_trace_id(context.trace_id)
        LOGGER.log(level, json.dumps(event))

    def signal(self, signal: Signal, value: float = 1) -> None:
        self.signals[signal].record(value)
        failed = signal in {Signal.PURGE_FAILURE, Signal.PURGE_LATE}
        self.event(signal, "failure" if failed else "success", value)

    def failure(self, dependency: str) -> None:
        if dependency not in {"store", "audit", "blob"}:
            dependency = "other"
        self.failures.add(1, {"dependency": dependency})
        self.event("dependency." + dependency, "failure")

    @contextmanager
    def request(self, correlation: str) -> Iterator[trace.Span]:
        start = monotonic()
        with (
            _correlation.set(correlation),
            self.tracer.start_as_current_span(
                "evaluation.request", record_exception=False, set_status_on_exception=False
            ) as span,
        ):
            span.set_attribute("correlation_id", correlation)
            yield span
            elapsed = monotonic() - start
            self.duration.record(elapsed)
            self.event("duration", "success", elapsed)

    def finish(self, span: trace.Span, correlation: str, status: int) -> None:
        outcome = "success" if status < 400 else "denied" if status < 500 else "failure"
        span.set_attribute("outcome", outcome)
        if status >= 500:
            span.set_status(trace.StatusCode.ERROR)
        self.event("request", outcome)
