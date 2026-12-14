"""Fixed-dimension evaluation metrics, spans and structured events without request data."""

import json
import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from enum import StrEnum
from time import monotonic
from uuid import uuid4

from opentelemetry import metrics, trace

LOGGER = logging.getLogger("evaluation")


def correlation_id(value: str | None) -> str:
    if value and re.fullmatch(
        r"[a-fA-F0-9]{32}|[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}", value
    ):
        return value
    return uuid4().hex


class Signal(StrEnum):
    SATURATION = "saturation"
    BACKLOG = "backlog.seconds"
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

    def failure(self, dependency: str) -> None:
        if dependency not in {"store", "audit", "blob", "model", "privacy"}:
            dependency = "other"
        self.failures.add(1, {"dependency": dependency})

    @contextmanager
    def request(self, correlation: str) -> Iterator[trace.Span]:
        start = monotonic()
        with self.tracer.start_as_current_span(
            "evaluation.request", record_exception=False, set_status_on_exception=False
        ) as span:
            span.set_attribute("correlation_id", correlation)
            yield span
            self.duration.record(monotonic() - start)

    def finish(self, span: trace.Span, correlation: str, status: int) -> None:
        outcome = "success" if status < 400 else "denied" if status < 500 else "failure"
        span.set_attribute("outcome", outcome)
        if status >= 500:
            span.set_status(trace.StatusCode.ERROR)
        level = logging.ERROR if status >= 500 else logging.INFO
        event = {
            "timestamp": datetime.now(UTC).isoformat(),
            "severity": logging.getLevelName(level),
            "service": "evaluation",
            "environment": self.environment,
            "event": "evaluation.request",
            "outcome": outcome,
            "correlation_id": correlation,
        }
        context = span.get_span_context()
        if context.is_valid:
            event["trace_id"] = trace.format_trace_id(context.trace_id)
        LOGGER.log(level, json.dumps(event))
