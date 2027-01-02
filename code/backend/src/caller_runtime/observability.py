"""Runtime telemetry: spans and events limited to fixed, content-free metadata.

Operation names, event names, outcomes and attribute values come from closed sets, so an unknown
name or an arbitrary attribute is rejected before a span starts. Correlation ids are bounded opaque
values; credential-like prefixes are replaced. Spans and events are kept in memory (512 each) with
no network exporter, trace context propagates only `traceparent`, and an optional alert sink
receives a detached copy of `test.alert` events. Conversation text, audio, prompts and tool data
never enter it.
"""

import asyncio
import hashlib
import json
import logging
import math
import re
import time
from collections import deque
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from threading import Lock, RLock
from typing import get_args
from uuid import uuid4

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.trace.status import Status, StatusCode

from caller_runtime.domain.judging import RefusalCode
from caller_runtime.domain.speech import Difference
from caller_runtime.metrics import ROUTE_PATHS, RuntimeMetrics

RECORD_REASONS = {
    "conversation_record.write": frozenset({"written", "failed", "dropped"}),
    "conversation_record.read": frozenset(
        {"read", "invalid", "denied", "not_found", "unavailable"}
    ),
    "conversation_record.summary": frozenset({"written", "failed"}),
    "evaluation.judge": frozenset({"judged", *get_args(RefusalCode)}),
    "evaluation.listen": frozenset({"judged", *get_args(RefusalCode)}),
    "evaluation.caller_turn": frozenset({"written", *get_args(RefusalCode)}),
    "evaluation.written_caller": frozenset({"written", *get_args(RefusalCode)}),
    "evaluation.prompt_review": frozenset({"reviewed", *get_args(RefusalCode)}),
    "evaluation.speech": frozenset({"spoken", *get_args(RefusalCode)}),
    "evaluation.caller_voice": frozenset(
        {"stopped", "time_limit", "disconnected", "refused", "failed"}
    ),
}

TEST_OPERATIONS = frozenset(
    {
        "test.admission",
        "test.session",
        "test.work",
        "test.cleanup",
        "test.relay",
        "test.delegation",
        "test.denial",
        "test.usage",
        "test.latency",
        "test.alert",
        "test.greeting",
        "test.speech_parts",
        "test.delivery",
        "test.progress",
        "test.handover",
        "test.history",
        "test.slot",
        "test.check",
        "test.session.end",
        "test.wait",
        "test.idle.question",
        "test.turn",
        "test.model.request",
        "test.routing.offer",
        "test.switch",
    }
)
TEST_MEASUREMENTS = {
    **{name: frozenset({"latency_ms"}) for name in RECORD_REASONS},
    "test.usage": frozenset(
        {
            "voice_seconds_snapshot",
            "voice_seconds_final",
            "input_tokens",
            "output_tokens",
            "reasoning_tokens",
        }
    ),
    "test.latency": frozenset(
        {
            "backend_first_text_seconds",
            "work_seconds",
            "cleanup_seconds",
            "admission_seconds",
            "handover_seconds",
            "transcription_wait_seconds",
        }
    ),
    "test.greeting": frozenset({"greeting_seconds"}),
    "test.speech_parts": frozenset({"parts", "dropped_parts"}),
    "test.slot": frozenset({"slot_release_seconds"}),
    "test.session.end": frozenset({"goodbye_seconds"}),
    "test.wait": frozenset({"wait_seconds"}),
    "test.turn": frozenset({"turn_seconds"}),
    "test.routing.offer": frozenset({"agents_left_out"}),
    "test.switch": frozenset({"switch_seconds"}),
    "history.store": frozenset({"store_seconds"}),
    "status.probe": frozenset({"text_probe_seconds", "voice_probe_seconds"}),
}
TEST_MODES = frozenset({"text", "speech"})
# Warning-level events that name why a test failed: class and fixed code names, bounded timings.
DIAGNOSTICS = {
    "test.clock.refused": frozenset(),
    "test.admission.failure": frozenset(),
    "test.live.failure": frozenset(),
    "test.live.second_attempt": frozenset(),
    "test.model.failure": frozenset(),
    "test.model.replaced": frozenset(),
    "test.model.broken": frozenset(),
    "test.work.failure": frozenset(),
    "test.session.failure": frozenset({"since_played_ms", "since_client_ms", "pending_bytes"}),
    "test.speech.unobserved": frozenset({"end_ms", "since_first_frame_ms", "since_last_frame_ms"}),
}
DIAGNOSTIC_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
LIBRARY_LOGGERS = ("azure", "httpx", "httpcore", "uvicorn.access")
TEST_PHASES = frozenset({"starting", "ready", "active", "ending", "terminal", "cleanup_pending"})
TEST_REASONS = frozenset(
    {
        "ready",
        "stopped",
        "denied",
        "unavailable",
        "deadline",
        "idle_expired",
        "lifetime_expired",
        "auth_expired",
        "cleanup_pending",
        "protocol_error",
        "revoked",
        "stale_owner",
        "stale_generation",
        "invalid_input",
        "quota",
        "cleanup_uncertain",
        "dependency_failures",
        "model_broken",
        "service_unavailable",
        "latency_high",
        "fallback",
        "skipped",
        "still_working",
        "waiting_for_input",
        "completed",
        "failed",
        "cancellation_confirmed",
        "fallback_line",
        "caller_spoke",
        "no_words",
        "newer_request",
        "rate_limited",
        "stale",
        "applied",
        "refused_graph",
        "refused_stale",
        "refused_budget",
        "refused_step_limit",
        "condensed",
        "limit",
        "limited",
        "recovered",
        "ended",
        "released",
        "unconfirmed",
        "inactivity",
        "time_limit",
        "other",
        "asked",
        "answer",
        "cancelled",
        "budget",
        "closing",
        "interrupted",
    }
)
ROLES = frozenset({"welcome", "routing", "goodbye", "ordinary"})
# How a request of an agent to its text model ended, and whether that counts as a success.
MODEL_REQUEST_ENDS = {
    "ready": "success",
    "interrupted": "success",
    "unavailable": "failure",
    "deadline": "failure",
}
HANDOVER_PATHS = frozenset({"peer", "direct", "routing", "lifecycle"})
HISTORY_RANGES = frozenset({"<16", "16-64", "64-128", "128-192", ">=192"})
# Why a test's slot had to be released (feature 008, FR-029) and who released it.
SLOT_FAILURES = frozenset(
    {
        "live_start",
        "live_connection",
        "live_unconfirmed",
        "model",
        "state_store",
        "browser",
        "restart",
        "cleanup",
        "other",
    }
)
CHECK_CAUSES = frozenset({"state_slow", "state_refused", "sign_in_unavailable"})
SLOT_RELEASERS = frozenset({"close", "sweep_fenced", "sweep_owner"})
UNCONFIRMED_SETS = frozenset({"live", "model", "live+model"})
GOODBYES = frozenset({"delivered", "fallback", "not_delivered"})
WAIT_REMARKS = frozenset(str(count) for count in range(11))
# Closed, content-free fields per event; `bool` marks a yes/no field, `float` a number of
# seconds or percent from 0 to 600 (FR-018) and `int` a whole number.
TEST_FIELDS: dict[str, dict[str, frozenset[str] | type[bool] | type[float] | type[int]]] = {
    "conversation_record.summary": {"question_tokens": int, "answer_tokens": int},
    "evaluation.caller_voice": {
        "turns": float,
        "second_attempts": float,
        "silent_turns": float,
        "longest_start_seconds": float,
        "refusal": frozenset(get_args(RefusalCode)),
        "cause": SLOT_FAILURES | {"caller_silent", "caller_failed"},
    },
    "test.check": {"cause": CHECK_CAUSES, "check_seconds": float},
    "test.handover": {"source_role": ROLES, "destination_role": ROLES, "path": HANDOVER_PATHS},
    "test.delegation": {
        "first_role": ROLES,
        "handled_role": ROLES,
        "handed_on": bool,
        "untranscribed": bool,
        "transcript_gap_seconds": float,
    },
    "evaluation.judge": {"judge": frozenset({"model", "correct_handover", "tool_use", "unknown"})},
    "evaluation.speech": {"difference": frozenset(get_args(Difference))},
    "test.history": {"history_kib": HISTORY_RANGES},
    "test.latency": {"path": HANDOVER_PATHS},
    "test.slot": {"failure": SLOT_FAILURES, "unconfirmed": bool, "by": SLOT_RELEASERS},
    "test.cleanup": {"unconfirmed": UNCONFIRMED_SETS},
    "test.session.end": {"goodbye": GOODBYES, "cancelled_wait": bool},
    "test.idle.question": {"moment": bool},
    "test.wait": {"remarks": WAIT_REMARKS, "first_remark_seconds": float},
    "test.turn": {
        "delegated": bool,
        "estimated": bool,
        "start_seconds": float,
        "agents_seconds": float,
        "answer_seconds": float,
        "handover": bool,
        "early": bool,
        "written_seconds": float,
        "rest_wait_seconds": float,
        "pause_seconds": float,
    },
    "test.model.request": {
        "role": ROLES,
        "model": frozenset({"strong", "fast", "strong_for_fast"}),
        "first": bool,
        "connection_reused": bool,
        "request_seconds": float,
        "input_tokens": int,
        "cached_tokens": int,
    },
    "runtime.load": {
        "conversations": int,
        "processor_percent": float,
        "processor_limit_known": bool,
        "memory_mib": int,
        "longest_delay_seconds": float,
    },
}
OPERATIONS = (
    frozenset(
        {
            "http.request",
            "probe.receive",
            "sdk.trace",
            "sdk.span",
            "configuration.refresh",
            "configuration.publish",
        }
    )
    | TEST_OPERATIONS
    | frozenset(RECORD_REASONS)
)
RECORDING_REASONS = {
    ("recording.started", "success"): {"accepted"},
    ("recording.refused", "failure"): {
        "disabled",
        "environment",
        "origin",
        "source",
        "invalid_request",
        "capacity",
    },
    ("recording.recovered", "success"): {"storage_timeout", "storage_unavailable"},
    ("recording.finished", "success"): {"complete", "empty"},
    ("recording.failed", "failure"): {
        "storage_timeout",
        "storage_unavailable",
        "collision",
        "codec",
        "queue_full",
        "duration_limit",
        "size_limit",
        "disconnect",
        "cancelled",
        "drain",
        "model_failure",
    },
}
RECORDING_EVENTS = frozenset(name for name, _ in RECORDING_REASONS)
EVENTS = (
    frozenset(
        {
            "startup",
            "shutdown",
            "request",
            "probe",
            "failure",
            "configuration",
            "history.store",
            "status.probe",
            "runtime.load",
        }
    )
    | TEST_OPERATIONS
    | frozenset(RECORD_REASONS)
    | RECORDING_EVENTS
)
VALUES = {
    "http.method": frozenset({"GET", "HEAD", "POST", "PUT", "WEBSOCKET"}),
    "http.route": frozenset(
        {
            *ROUTE_PATHS,
            "/v2/runtime/configuration",
            "/v2/runtime/test-revisions/{id}",
            "unmatched",
        }
    ),
    "outcome": frozenset({"success", "failure"}),
    "test.kind": frozenset({"text", "voice"}),
    "test.phase": TEST_PHASES,
    "test.reason": TEST_REASONS,
}


def _recording_fields(name: str, fields: Mapping[str, str | bool | float]) -> dict[str, str]:
    if name == "recording.refused":
        if fields:
            raise ValueError("unsafe_recording_field")
        return {}
    identifier = fields.get("recording_id")
    if not isinstance(identifier, str) or not re.fullmatch(
        r"(?:t|r_[0-9a-f]{32})_[0-9a-f]{32}", identifier
    ):
        raise ValueError("unsafe_recording_field")
    safe = {"recording_ref": hashlib.sha256(identifier.encode()).hexdigest()}
    limits = {"duration_ms": 600_000, "size_bytes": 96 * 1024**2, "frame_count": 28_800_000}
    for key, item in fields.items():
        if key == "recording_id":
            continue
        if (
            name == "recording.started"
            or type(item) is not int
            or not 0 <= item <= limits.get(key, -1)
        ):
            raise ValueError("unsafe_recording_field")
        safe[key] = str(item)
    return safe


def sanitize_correlation_id(value: str | None) -> str:
    if value and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        # Callers sometimes paste keys or tokens into headers; never echo those into telemetry.
        if not value.startswith(("sk-", "AKIA", "eyJ")):
            return value
    return uuid4().hex


def slot_failure(code: object) -> str:
    """The closed failure category of a test that ended with this internal code."""
    if not isinstance(code, str):
        return "other"
    if code in {"browser_disconnected", "browser_silent", "client_cancelled"}:
        return "browser"
    if code in {"live_closure_unverified"}:
        return "live_unconfirmed"
    if code in {"live_unavailable", "live_context_unavailable", "speech_transition_unavailable"}:
        return "live_connection"
    if code.startswith("live_"):
        return "live_start"
    if code in {
        "model_unavailable",
        "model_output_limit",
        "model_identity_unavailable",
        "work_deadline_exceeded",
    }:
        return "model"
    if code in {"authority_unavailable", "authority_conflict", "history_unavailable"}:
        return "state_store"
    if code == "test_runtime_unavailable":
        return "restart"
    return "other"


class MemoryExporter(SpanExporter):
    def __init__(self) -> None:
        self._spans: deque[ReadableSpan] = deque(maxlen=512)
        self._lock = Lock()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        with self._lock:
            self._spans.extend(spans)
        return SpanExportResult.SUCCESS

    def snapshot(self) -> tuple[ReadableSpan, ...]:
        with self._lock:
            return tuple(self._spans)

    def shutdown(self) -> None:
        with self._lock:
            self._spans.clear()


class Telemetry:
    def __init__(
        self,
        service: str,
        mode: str,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        alert_sink: Callable[[dict[str, str]], None] | None = None,
        metrics: RuntimeMetrics | None = None,
    ) -> None:
        if service not in {"caller-runtime", "management"} or mode not in {"local", "live"}:
            raise ValueError("invalid_telemetry_identity")
        self.service = service
        self.mode = mode
        self.metrics = metrics
        self._exporter = MemoryExporter()
        self._provider = TracerProvider(
            resource=Resource(
                {
                    "service.name": service,
                    "deployment.environment.name": mode,
                }
            )
        )
        self._provider.add_span_processor(SimpleSpanProcessor(self._exporter))
        self._tracer = self._provider.get_tracer(service)
        self._propagator = TraceContextTextMapPropagator()
        self._events: deque[dict[str, str]] = deque(maxlen=512)
        self._event_lock = Lock()
        self._closed = False
        self._alert_clock, self._alert_sink = monotonic, alert_sink
        self._alert_tick: float | None = None
        self._alert_lock = RLock()
        self._dependency_failures: dict[str, deque[float]] = {
            mode: deque(maxlen=3) for mode in TEST_MODES
        }
        self._response_samples: dict[str, deque[tuple[float, float]]] = {
            mode: deque(maxlen=512) for mode in TEST_MODES
        }
        self._pending_cleanup: dict[str, tuple[float, str]] = {}
        self._cleanup_notified: set[str] = set()
        self._cleanup_timers: dict[str, asyncio.TimerHandle] = {}
        self._alerted: dict[tuple[str, str], float] = {}
        logging.basicConfig(level=logging.INFO, format="%(message)s")
        # Library request lines (Azure SDK, httpx, access log) are unstructured; keep warnings.
        for library in LIBRARY_LOGGERS:
            logging.getLogger(library).setLevel(logging.WARNING)
        self._logger = logging.getLogger(f"{service}.events")
        self._logger.setLevel(logging.INFO)

    @property
    def spans(self) -> tuple[ReadableSpan, ...]:
        return self._exporter.snapshot()

    @property
    def events(self) -> tuple[dict[str, str], ...]:
        with self._event_lock:
            return tuple(dict(event) for event in self._events)

    @contextmanager
    def span(
        self,
        operation: str,
        attributes: Mapping[str, str | int] | None = None,
        *,
        headers: Mapping[str, str] | None = None,
    ) -> Iterator[None]:
        if operation not in OPERATIONS:
            raise ValueError("unsafe_trace_operation")
        safe = dict(attributes or {})
        for key, value in safe.items():
            if key == "http.status_code" and type(value) is int and 100 <= value <= 599:
                continue
            if key not in VALUES or not isinstance(value, str) or value not in VALUES[key]:
                raise ValueError("unsafe_trace_attribute")
        if self._closed:
            yield
            return
        context = (
            self._propagator.extract({"traceparent": headers.get("traceparent", "")})
            if headers is not None
            else None
        )
        with self._tracer.start_as_current_span(
            operation,
            context=context,
            attributes=safe,
            record_exception=False,
            set_status_on_exception=False,
        ) as current:
            try:
                yield
            except BaseException:
                current.set_status(Status(StatusCode.ERROR))
                raise

    def headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        self._propagator.inject(headers)
        return {key: value for key, value in headers.items() if key == "traceparent"}

    def record_event(
        self,
        operation: str,
        reason: str,
        seconds: float,
        *,
        correlation_id: str | None,
        traceparent: str | None = None,
        fields: Mapping[str, int] | None = None,
    ) -> None:
        """A worker restores only the source traceparent, never the request context."""
        name = f"conversation_record.{operation}"
        if name not in RECORD_REASONS or reason not in RECORD_REASONS[name]:
            raise ValueError("unsafe_record_metadata")
        # A failed summary is no failure of the record store.
        if self.metrics and operation != "summary":
            with suppress(Exception):
                self.metrics.record_duration(operation, seconds)
                if reason in {"failed", "unavailable"}:
                    self.metrics.dependency_failure("record_store", "unavailable")
        with (
            suppress(Exception),
            self.span(
                name, headers={"traceparent": traceparent} if traceparent is not None else None
            ),
        ):
            self.event(
                name,
                "success" if reason in {"written", "read"} else "failure",
                correlation_id=correlation_id,
                reason=reason,
                measurement="latency_ms",
                value=seconds * 1000,
                fields=fields,
            )

    def event(
        self,
        name: str,
        outcome: str,
        *,
        correlation_id: str | None = None,
        mode: str | None = None,
        reason: str | None = None,
        measurement: str | None = None,
        value: int | float | None = None,
        fields: Mapping[str, str | bool | float] | None = None,
    ) -> None:
        if name not in EVENTS:
            raise ValueError("unsafe_event_name")
        if outcome not in {"success", "failure"}:
            raise ValueError("unsafe_event_outcome")
        recording_fields = {}
        if name in RECORD_REASONS:
            if (
                mode is not None
                or reason not in RECORD_REASONS[name]
                or measurement != "latency_ms"
            ):
                raise ValueError("unsafe_record_metadata")
        elif name in RECORDING_EVENTS:
            if mode is not None or reason not in RECORDING_REASONS.get((name, outcome), set()):
                raise ValueError("unsafe_recording_metadata")
            recording_fields = _recording_fields(name, fields or {})
            fields = None
        elif name in TEST_OPERATIONS:
            if (
                mode is None
                or reason is None
                or mode not in TEST_MODES
                or reason not in TEST_REASONS
                or name == "test.model.request"
                and MODEL_REQUEST_ENDS.get(reason) != outcome
            ):
                raise ValueError("unsafe_test_metadata")
        elif mode is not None or reason is not None:
            raise ValueError("unsafe_test_metadata")
        if measurement is not None:
            if (
                measurement not in TEST_MEASUREMENTS.get(name, frozenset())
                or value is None
                or type(value) not in (int, float)
                or not math.isfinite(value)
                or not 0 <= value <= (600 if name == "test.latency" else 2**31)
                or measurement.endswith("_tokens")
                and type(value) is not int
                or measurement == "agents_left_out"
                and (type(value) is not int or not 0 <= value <= 200)
            ):
                raise ValueError("unsafe_test_measurement")
        elif value is not None:
            raise ValueError("unsafe_test_measurement")
        allowed = TEST_FIELDS.get(name, {})
        for key, item in (fields or {}).items():
            accepted = allowed.get(key)
            if accepted is None:
                raise ValueError("unsafe_test_field")
            if accepted is bool:
                safe = type(item) is bool
            elif accepted is int:
                safe = type(item) is int and 0 <= item <= 2**31
            elif accepted is float:
                safe = (
                    isinstance(item, (int, float))
                    and not isinstance(item, bool)
                    and math.isfinite(item)
                    and 0 <= item <= 600
                )
            else:
                safe = (
                    isinstance(item, str) and isinstance(accepted, frozenset) and item in accepted
                )
            if not safe:
                raise ValueError("unsafe_test_field")
        if self._closed:
            return
        context = trace.get_current_span().get_span_context()
        event = {
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "severity": "ERROR" if outcome == "failure" else "INFO",
            "service": self.service,
            "environment": self.mode,
            "event": name,
            "outcome": outcome,
            "correlation_id": sanitize_correlation_id(correlation_id),
            "trace_id": format(context.trace_id, "032x") if context.is_valid else "",
            "span_id": format(context.span_id, "016x") if context.is_valid else "",
        }
        if mode is not None:
            event["kind"] = "voice" if mode == "speech" else "text"
        if reason is not None:
            event["reason_code"] = reason
        event.update(recording_fields)
        for key, item in (fields or {}).items():
            event[key] = ("true" if item else "false") if type(item) is bool else str(item)
        if measurement is not None:
            event["measurement"] = measurement
            event["value"] = str(value)
        with self._event_lock:
            self._events.append(event)
        self._logger.log(logging.ERROR if outcome == "failure" else logging.INFO, json.dumps(event))
        if name == "test.alert":
            if self._alert_sink is not None:
                try:
                    self._alert_sink(dict(event))
                except Exception:
                    pass
        elif name in TEST_OPERATIONS and mode is not None:
            self._observe_test(event, mode, measurement, value)

    def diagnostic(
        self,
        name: str,
        *,
        mode: str | None = None,
        outcome: str = "failure",
        correlation_id: str | None = None,
        error: str | None = None,
        code: object = None,
        numbers: Mapping[str, int | None] | None = None,
    ) -> None:
        """Record why a test failed; an error or code outside the closed shape is dropped."""
        allowed = DIAGNOSTICS.get(name)
        # A refused clock step belongs to no session, so it alone has no mode.
        unscoped = name == "test.clock.refused"
        if allowed is None or (mode is not None if unscoped else mode not in TEST_MODES):
            raise ValueError("unsafe_diagnostic")
        # Only a voice start that needed its second attempt can still have worked.
        if outcome != "failure" and (outcome, name) != ("success", "test.live.second_attempt"):
            raise ValueError("unsafe_diagnostic")
        values = dict(numbers or {})
        if not values.keys() <= allowed or any(
            value is not None and (type(value) is not int or not -(2**31) <= value <= 2**31)
            for value in values.values()
        ):
            raise ValueError("unsafe_diagnostic")
        if self._closed:
            return
        context = trace.get_current_span().get_span_context()
        event = {
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "severity": "WARNING",
            "service": self.service,
            "environment": self.mode,
            "event": name,
            "outcome": outcome,
            "correlation_id": sanitize_correlation_id(correlation_id),
            "trace_id": format(context.trace_id, "032x") if context.is_valid else "",
            "span_id": format(context.span_id, "016x") if context.is_valid else "",
        }
        if mode is not None:
            event["kind"] = "voice" if mode == "speech" else "text"
        for field, value in (("error_class", error), ("error_code", code)):
            if isinstance(value, str) and DIAGNOSTIC_NAME.fullmatch(value):
                event[field] = value
        event.update({key: str(value) for key, value in values.items() if value is not None})
        with self._event_lock:
            self._events.append(event)
        self._logger.warning(json.dumps(event))

    def _alert_now(self) -> float:
        now = self._alert_clock()
        if (
            type(now) not in (int, float)
            or not math.isfinite(now)
            or now < 0
            or self._alert_tick is not None
            and now < self._alert_tick
        ):
            raise ValueError("invalid_test_alert_clock")
        self._alert_tick = now
        return now

    def _test_alert(self, reason: str, mode: str, correlation: str, now: float) -> None:
        key = reason, mode
        interval = 60 if reason == "dependency_failures" else 300
        if reason != "cleanup_uncertain" and now - self._alerted.get(key, -math.inf) < interval:
            return
        self._alerted[key] = now
        self.event("test.alert", "failure", mode=mode, reason=reason, correlation_id=correlation)

    def poll_alerts(self) -> None:
        if self._closed:
            return
        with self._alert_lock:
            now = self._alert_now()
            for correlation, (started, mode) in tuple(self._pending_cleanup.items()):
                if now - started > 10 and correlation not in self._cleanup_notified:
                    self._cleanup_notified.add(correlation)
                    timer = self._cleanup_timers.pop(correlation, None)
                    if timer is not None:
                        timer.cancel()
                    self._test_alert("cleanup_uncertain", mode, correlation, now)

    def _observe_test(
        self, event: dict[str, str], mode: str, measurement: str | None, value: int | float | None
    ) -> None:
        with self._alert_lock:
            now = self._alert_now()
            name, correlation = event["event"], event["correlation_id"]
            if name in {"test.admission", "test.work", "test.relay"}:
                failures = self._dependency_failures[mode]
                if event["outcome"] == "success":
                    failures.clear()
                elif event.get("reason_code") == "unavailable":
                    failures.append(now)
                    if len(failures) == 3 and now - failures[0] <= 60:
                        self._test_alert("dependency_failures", mode, correlation, now)
            if measurement == "backend_first_text_seconds" and value is not None:
                samples = self._response_samples[mode]
                samples.append((now, float(value)))
                while samples and now - samples[0][0] > 300:
                    samples.popleft()
                if len(samples) >= 20:
                    ordered = sorted(sample for _time, sample in samples)
                    if ordered[math.ceil(len(ordered) * 0.95) - 1] > 2:
                        self._test_alert("latency_high", mode, correlation, now)
            if name == "test.cleanup" and event["outcome"] == "success":
                self._pending_cleanup.pop(correlation, None)
                self._cleanup_notified.discard(correlation)
                timer = self._cleanup_timers.pop(correlation, None)
                if timer is not None:
                    timer.cancel()
            elif (
                event.get("reason_code") == "cleanup_pending"
                and correlation not in self._pending_cleanup
            ):
                if len(self._pending_cleanup) < 5:
                    elapsed = (
                        float(value)
                        if measurement == "cleanup_seconds" and value is not None
                        else 0
                    )
                    self._pending_cleanup[correlation] = now - elapsed, mode
                    try:
                        self._cleanup_timers[correlation] = asyncio.get_running_loop().call_later(
                            max(0.001, 10.001 - elapsed), self.poll_alerts
                        )
                    except RuntimeError:
                        pass
            if (
                measurement == "cleanup_seconds"
                and value is not None
                and correlation in self._pending_cleanup
            ):
                started, pending_mode = self._pending_cleanup[correlation]
                earliest = min(started, now - float(value))
                self._pending_cleanup[correlation] = earliest, pending_mode
                if earliest < started:
                    timer = self._cleanup_timers.pop(correlation, None)
                    if timer is not None:
                        timer.cancel()
                    try:
                        self._cleanup_timers[correlation] = asyncio.get_running_loop().call_later(
                            max(0.001, 10.001 - (now - earliest)), self.poll_alerts
                        )
                    except RuntimeError:
                        pass
            self.poll_alerts()

    def model_usage(
        self,
        *,
        mode: str,
        input_tokens: int | None,
        output_tokens: int | None,
        reasoning_tokens: int | None = None,
    ) -> None:
        if type(input_tokens) is not int or input_tokens <= 0 or type(output_tokens) is not int:
            self.event("test.usage", "failure", mode=mode, reason="unavailable")
            return
        self.event(
            "test.usage",
            "success",
            mode=mode,
            reason="ready",
            measurement="input_tokens",
            value=input_tokens,
        )
        self.event(
            "test.usage",
            "success",
            mode=mode,
            reason="ready",
            measurement="output_tokens",
            value=output_tokens,
        )
        if type(reasoning_tokens) is int and reasoning_tokens >= 0:
            self.event(
                "test.usage",
                "success",
                mode=mode,
                reason="ready",
                measurement="reasoning_tokens",
                value=reasoning_tokens,
            )

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            for timer in self._cleanup_timers.values():
                timer.cancel()
            self._cleanup_timers.clear()
            self._pending_cleanup.clear()
            self._cleanup_notified.clear()
            self._provider.shutdown()
            with self._event_lock:
                self._events.clear()
