"""Management-owned metadata telemetry; no content fields or network exporters.

`Telemetry` keeps the latest 512 spans and 512 events in memory and tracks the test-console
lifecycle. Operations, modes, phases and reasons come from the fixed sets below, so a caller
cannot invent attribute names or values or smuggle content into them. Correlation ids are
accepted only in a narrow safe shape (`sanitize_correlation_id`) and are otherwise replaced. An
optional alert sink receives a fixed-shape alert on repeated dependency failures or high latency.
"""

import asyncio
import hashlib
import json
import logging
import math
import re
import time
from collections import deque
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from threading import Lock, RLock
from uuid import uuid4

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.trace.status import Status, StatusCode

from management_app.metrics import CLIP_ROUTES, RECORDING_ROUTES
from management_app.page_registry import RELEASE, Registry

TEST_OPERATIONS = frozenset(
    {
        "test.admission",
        "test.session",
        "test.work",
        "test.cleanup",
        "test.relay",
        "test.latency",
        "test.alert",
    }
)
TEST_MEASUREMENTS = {
    "test.latency": frozenset(
        {"backend_first_text_seconds", "relay_seconds", "admission_seconds", "cleanup_seconds"}
    )
}
TEST_MODES = frozenset({"text", "speech"})
# Warning-level events about a test: class names and WebSocket close codes, never content.
DIAGNOSTICS = {
    "test.clock.refused": frozenset(),
    "test.relay.failure": frozenset({"received_close", "sent_close", "browser_close"}),
    "test.turn_timing.dropped": frozenset(),
}
DIAGNOSTIC_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
LIBRARY_LOGGERS = ("azure", "httpx", "httpcore")
# These two could write a key of a tool into the log: a server's own words, and an event's values.
KEY_LOGGERS = ("httpx2", "httpcore2")
PAGE_EVENTS_LOGGER = "reflex_base.event.processor.event_processor"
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
        "latency_high",
    }
)
OPERATIONS = (
    frozenset(
        {
            "http.request",
            "probe.receive",
            "sdk.trace",
            "sdk.span",
            "capability.execute",
            "configuration.refresh",
            "configuration.publish",
        }
    )
    | TEST_OPERATIONS
)
RECORDING_ACTIONS = {
    "recording.played": {"play", "peaks"},
    "recording.deleted": {"delete", "expired"},
    "recording.run_deleted": {"pending", "delete_run"},
    "recording.run_check": {"complete"},
    "recording.sweep": {"complete"},
}
RECORDING_FAILURES = {
    "not_found",
    "invalid_request",
    "invalid_range",
    "overload",
    "storage_unavailable",
    "audit_unavailable",
    "interrupted",
    "conflict",
    "timeout",
    "corrupt",
}
EVENTS = (
    frozenset({"startup", "shutdown", "request", "probe", "failure", "configuration", "live.read"})
    | {"notification", "evaluation.clip_cleanup", "tool_key.audit"}
    | TEST_OPERATIONS
    | frozenset(RECORDING_ACTIONS)
)
PAGES = frozenset({"login", *RELEASE.routes})
RULES = frozenset(
    {
        "default_community",
        "default_connection",
        "predefined_agent",
        "entry_agent",
        "handover_scope",
        "reserved_name",
    }
)
REACHABILITY = frozenset({"reachable", "unreachable", "unknown"})
# Frontend events: every field and value comes from these closed sets (contract ui-shell.md).
UI_EVENTS: dict[str, dict[str, frozenset[str]]] = {
    "ui.page_view": {
        "page": PAGES,
        "outcome": frozenset({"shown", "login", "no_access", "role_required"}),
    },
    "auth.sign_in": {
        "outcome": frozenset({"success", "failure"}),
        "reason": frozenset({"none", "invalid_response", "unavailable", "capacity"}),
    },
    "auth.session_extend": {"outcome": frozenset({"success", "failure"})},
    "configuration.rule_refused": {
        "outcome": frozenset({"refused"}),
        "rule": RULES,
        "item_kind": frozenset({"community", "agent", "connection", "handover", "tool"}),
    },
    "status.check": {
        "outcome": frozenset({"success", "failure"}),
        "text": REACHABILITY,
        "voice": REACHABILITY,
    },
    "overview.kpis": {
        "range": frozenset({"1h", "24h", "7d"}),
        "outcome": frozenset({"success", "failure"}),
        "duration": frozenset({"under_1s", "1s_to_5s", "over_5s"}),
    },
    "overview.traffic": {
        "range": frozenset({"1h", "24h", "7d"}),
        "outcome": frozenset({"success", "failure"}),
        "duration": frozenset({"under_1s", "1s_to_5s", "over_5s"}),
    },
    "reflex_event_refused": {"outcome": frozenset({"failure"})},
    "browser_error_reported": {"outcome": frozenset({"failure"})},
}
CONVERSATION_FILTERS = frozenset(
    {"channel", "outcome", "community", "revision", "agent", "tool", "id", "time"}
)
INSIGHT_RULES = frozenset({"interruptions", "moves"})
VALUES = {
    "http.method": frozenset({"GET", "HEAD", "POST", "PUT", "DELETE", "WEBSOCKET"}),
    "http.route": RECORDING_ROUTES
    | CLIP_ROUTES
    | frozenset(
        {
            "/healthz",
            "/readyz",
            "/v2/configuration",
            "/v2/runtime/configuration",
            "/v2/runtime/test-revisions/{id}",
            "/v1/console/tickets",
            "/v1/console/sessions",
            "/v1/console/caller-calls/{number}/audio",
            "unmatched",
        }
    ),
    "outcome": frozenset({"success", "failure"}),
    "test.mode": TEST_MODES,
    "test.phase": TEST_PHASES,
    "test.reason": TEST_REASONS,
}


def _recording_fields(name: str, outcome: str, fields: Mapping[str, str | int]) -> dict[str, str]:
    if name == "recording.run_check":
        if outcome == "failure" and not fields:
            return {}
        stalled = fields.get("stalled")
        if (
            outcome != "success"
            or set(fields) != {"stalled"}
            or type(stalled) is not int
            or stalled not in (0, 1)
        ):
            raise ValueError("unsafe_recording_field")
        return {"stalled": str(stalled)}
    if name == "recording.sweep":
        lag = fields.get("lag_seconds")
        if set(fields) != {"lag_seconds"} or type(lag) is not int or not 0 <= lag < 2**31:
            raise ValueError("unsafe_recording_field")
        return {"lag_seconds": str(lag)}
    run = name == "recording.run_deleted"
    target = "run" if run else "recording"
    key = f"{target}_id"
    safe = {}
    # A denied request may have no valid locator. Never echo a supplied path.
    if key in fields or outcome == "success":
        identifier = fields.get(key)
        pattern = r"[0-9a-f]{32}" if run else r"(?:t|r_[0-9a-f]{32})_[0-9a-f]{32}"
        if not isinstance(identifier, str) or not re.fullmatch(pattern, identifier):
            raise ValueError("unsafe_recording_field")
        safe[f"{target}_ref"] = hashlib.sha256(identifier.encode()).hexdigest()
    limits = {"deleted_count": 2**31 - 1, "owner_pending": 1, "progress": 1} if run else {}
    if name == "recording.played":
        limits = {"duration_ms": 600_000, "size_bytes": 96 * 1024**2}
    for field, item in fields.items():
        if field == key:
            continue
        if type(item) is not int or not 0 <= item <= limits.get(field, -1):
            raise ValueError("unsafe_recording_field")
        safe[field] = str(item)
    return safe


def _live_fields(outcome: str, fields: Mapping[str, str | int]) -> dict[str, str]:
    counts = {"total", "voice", "text"} if outcome == "success" else set()
    if set(fields) != {"duration_ms"} | counts or any(
        type(item) is not int or not 0 <= item < 2**31 for item in fields.values()
    ):
        raise ValueError("unsafe_live_field")
    return {field: str(item) for field, item in fields.items()}


def sanitize_correlation_id(value: str | None) -> str:
    if value and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        # Secret-shaped prefixes (API key, access key, JWT) are refused so a secret pasted
        # into a header can never be echoed into telemetry.
        if not value.startswith(("sk-", "AKIA", "eyJ")):
            return value
    return uuid4().hex


DRAFT_REQUEST_REASONS = frozenset({"pending", "backlog", "conflict", "denied", "overload"})
DRAFT_PASS_REASONS = frozenset(
    {
        "overrun",
        "at_risk",
        "unavailable",
        "priority_unavailable",
        "teardown_clean",
        "teardown_pending",
        "teardown_unknown",
    }
)
DRAFT_COUNT_LIMIT = 24


def draft_alert(reason: str, correlation: str | None = None, *, count: int | None = None) -> None:
    """Report draft audit outcomes without request fields, target IDs or exception data.

    Per-receipt reasons keep a random correlation ID. Pass and teardown reasons carry none and
    may carry only a count from 0 to 24; `teardown_clean` is the one success event.
    """
    if reason not in DRAFT_REQUEST_REASONS | DRAFT_PASS_REASONS:
        raise ValueError("unsafe_draft_reason")
    counted = reason in {"at_risk", "teardown_pending"}
    if (count is not None or counted) and (
        not counted or type(count) is not int or not 0 <= count <= DRAFT_COUNT_LIMIT
    ):
        raise ValueError("unsafe_draft_count")
    if reason in DRAFT_PASS_REASONS and correlation is not None:
        raise ValueError("unsafe_draft_correlation")
    success = reason == "teardown_clean"
    context = trace.get_current_span().get_span_context()
    event: dict[str, object] = {
        "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "severity": "INFO" if success else "ERROR",
        "service": "management",
        "environment": "local",
        "event": "draft.audit",
        "outcome": "success" if success else "failure",
        "reason_code": reason,
    }
    if reason in DRAFT_REQUEST_REASONS:
        event["correlation_id"] = sanitize_correlation_id(correlation)
    if count is not None:
        event["count"] = count
    event |= {
        "trace_id": format(context.trace_id, "032x") if context.is_valid else "",
        "span_id": format(context.span_id, "016x") if context.is_valid else "",
    }
    logger = logging.getLogger("management.events")
    (logger.info if success else logger.error)(json.dumps(event))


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


def _without_event_values(record: logging.LogRecord) -> bool:
    if str(record.msg).startswith("Error processing event queue entry"):
        error = record.exc_info[0] if record.exc_info else None
        record.msg = f"Error processing event queue entry: {error and error.__name__}"
        record.args = record.exc_info = record.exc_text = None
    return True


def keep_keys_out_of_logs() -> None:
    """Start with the keys of tools only, so that the log stays as it is without them."""
    for library in KEY_LOGGERS:
        logging.getLogger(library).setLevel(logging.WARNING)
    logging.getLogger(PAGE_EVENTS_LOGGER).addFilter(_without_event_values)


class Telemetry:
    def __init__(
        self,
        service: str,
        mode: str,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        alert_sink: Callable[[dict[str, str]], None] | None = None,
        registry: Registry = RELEASE,
    ) -> None:
        if service not in {"caller-runtime", "management"} or mode not in {"local", "live"}:
            raise ValueError("invalid_telemetry_identity")
        self.service = service
        self.mode = mode
        self._page_view = {
            **UI_EVENTS["ui.page_view"],
            "page": frozenset({"login", *registry.routes}),
        }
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
        # Library request lines (Azure SDK headers, httpx) are unstructured; keep their warnings.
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
        fields: Mapping[str, str | int] | None = None,
    ) -> None:
        if name not in EVENTS:
            raise ValueError("unsafe_event_name")
        if outcome not in {"success", "failure"}:
            raise ValueError("unsafe_event_outcome")
        safe_fields = {}
        if name in RECORDING_ACTIONS:
            reasons = RECORDING_ACTIONS[name] if outcome == "success" else RECORDING_FAILURES
            if mode is not None or reason not in reasons:
                raise ValueError("unsafe_recording_metadata")
            safe_fields = _recording_fields(name, outcome, fields or {})
        elif name == "live.read" and mode is None and reason is None:
            safe_fields = _live_fields(outcome, fields or {})
        elif (name, outcome, mode, reason) == ("notification", "failure", None, None):
            safe_fields = _live_fields(outcome, fields or {})
        elif (name, outcome, mode, reason) == (
            *("tool_key.audit", "failure", None),
            "dependency_unavailable",
        ):
            safe_fields = {key: str(value) for key, value in (fields or {}).items()}
            if safe_fields.keys() != {"server_id"} or not re.fullmatch(
                r"mcp-[0-9a-f]{32}", safe_fields["server_id"]
            ):
                raise ValueError("unsafe_key_field")
        elif fields is not None:
            raise ValueError("unsafe_recording_field")
        elif name in TEST_OPERATIONS:
            if (
                mode is None
                or reason is None
                or mode not in TEST_MODES
                or reason not in TEST_REASONS
            ):
                raise ValueError("unsafe_test_metadata")
        elif mode is not None or reason is not None:
            raise ValueError("unsafe_test_metadata")
        if measurement is not None:
            if (
                measurement not in TEST_MEASUREMENTS.get(name, frozenset())
                or type(value) not in (int, float)
                or value is None
                or not math.isfinite(value)
                or not 0 <= value <= 600
            ):
                raise ValueError("unsafe_test_measurement")
        elif value is not None:
            raise ValueError("unsafe_test_measurement")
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
            event["mode"] = mode
        if reason is not None:
            event["reason_code"] = reason
        event.update(safe_fields)
        if measurement is not None:
            event["measurement"], event["value"] = measurement, str(value)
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

    def record(self, name: str, **fields: str) -> None:
        """A frontend event whose every field and value is from `UI_EVENTS`; no content."""
        allowed = self._page_view if name == "ui.page_view" else UI_EVENTS.get(name)
        if allowed is None or fields.keys() != allowed.keys():
            raise ValueError("unsafe_event_name")
        if any(value not in allowed[key] for key, value in fields.items()):
            raise ValueError("unsafe_event_value")
        if self._closed:
            return
        context = trace.get_current_span().get_span_context()
        event = {
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "severity": "WARNING" if fields["outcome"] == "failure" else "INFO",
            "service": self.service,
            "environment": self.mode,
            "event": name,
            "correlation_id": sanitize_correlation_id(None),
            "trace_id": format(context.trace_id, "032x") if context.is_valid else "",
            "span_id": format(context.span_id, "016x") if context.is_valid else "",
        } | fields
        with self._event_lock:
            self._events.append(event)
        self._logger.log(
            logging.WARNING if fields["outcome"] == "failure" else logging.INFO, json.dumps(event)
        )

    def conversations_read(
        self, *, outcome: str, seconds: float, rows: int | None, filters: Collection[str]
    ) -> None:
        """One read for the Conversations page: how it went, never which conversations."""
        if (
            rows is not None and (type(rows) is not int or not 0 <= rows <= 100)
        ) or not CONVERSATION_FILTERS.issuperset(filters):
            raise ValueError("unsafe_conversations_read")
        fields = {"filters": ",".join(sorted(filters))}
        if rows is not None:
            fields["rows"] = str(rows)
        self._conversation_event("conversations.read", outcome, seconds, fields)

    def conversation_detail(self, *, outcome: str, seconds: float) -> None:
        """One read of a single conversation: how it went, never which one."""
        self._conversation_event("conversations.detail", outcome, seconds, {})

    def conversations_export(self, *, outcome: str, seconds: float, count: int | None) -> None:
        """One export: how it went and how many conversations, never which or by which filters."""
        if count is not None and (type(count) is not int or not 1 <= count <= 1000):
            raise ValueError("unsafe_conversations_export")
        fields = {} if count is None else {"count": str(count)}
        self._conversation_event("conversations.export", outcome, seconds, fields)

    def conversations_insights(
        self, *, rule: str, outcome: str, seconds: float, findings: int
    ) -> None:
        """One rule over many conversations: how it went and how much it found, never what."""
        if rule not in INSIGHT_RULES or type(findings) is not int or findings < 0:
            raise ValueError("unsafe_conversations_insights")
        fields = {"rule": rule, "findings": str(findings)}
        self._conversation_event(
            "conversations.insights", outcome, seconds, fields, {"success", "failure", "skipped"}
        )

    def _conversation_event(
        self,
        name: str,
        outcome: str,
        seconds: float,
        fields: dict[str, str],
        outcomes: Collection[str] = ("success", "failure"),
    ) -> None:
        if outcome not in outcomes or not math.isfinite(seconds) or not 0 <= seconds <= 600:
            raise ValueError("unsafe_conversations_read")
        if self._closed:
            return
        context = trace.get_current_span().get_span_context()
        event = {
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "severity": "WARNING" if outcome == "failure" else "INFO",
            "service": self.service,
            "environment": self.mode,
            "event": name,
            "outcome": outcome,
            "duration_ms": str(round(seconds * 1000)),
            "correlation_id": sanitize_correlation_id(None),
            "trace_id": format(context.trace_id, "032x") if context.is_valid else "",
            "span_id": format(context.span_id, "016x") if context.is_valid else "",
        } | fields
        with self._event_lock:
            self._events.append(event)
        self._logger.log(
            logging.WARNING if outcome == "failure" else logging.INFO, json.dumps(event)
        )

    def diagnostic(
        self,
        name: str,
        *,
        mode: str | None = None,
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
            "outcome": "failure",
            "correlation_id": sanitize_correlation_id(correlation_id),
            "trace_id": format(context.trace_id, "032x") if context.is_valid else "",
            "span_id": format(context.span_id, "016x") if context.is_valid else "",
        }
        if mode is not None:
            event["mode"] = mode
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
