"""Observe real ASGI responses and exported telemetry, not exception strings."""

import asyncio
import json
import logging
from datetime import timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from evaluation.api import create_app
from evaluation.audit import Action, Journal
from evaluation.observability import Signal, Telemetry
from tests.doubles import Cosmos

SENTINEL = "synthetic-private-instructions"


def test_redaction_correlation_and_dependency_failure(
    settings, clock, cosmos, audit, assertion, caplog
):
    spans = InMemorySpanExporter()
    tracer = TracerProvider()
    tracer.add_span_processor(SimpleSpanProcessor(spans))
    reader = InMemoryMetricReader()
    meter = MeterProvider(metric_readers=[reader])
    telemetry = Telemetry(settings.environment, tracer.get_tracer("test"), meter.get_meter("test"))
    caplog.set_level(logging.INFO, logger="evaluation")
    app = create_app(settings, cosmos, Cosmos(), audit, clock.now, telemetry=telemetry)
    correlation = uuid4().hex

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://evaluation"
        ) as client:
            target = "/v1/callers"
            raw = json.dumps({SENTINEL: SENTINEL}).encode()
            for failure in (False, True):
                if failure:
                    cosmos.fail_next("commit", TimeoutError(SENTINEL))
                token = assertion("POST", target, raw)
                response = await client.post(
                    target,
                    content=raw,
                    headers={
                        "Authorization": "Bearer " + token,
                        "X-Correlation-ID": correlation,
                        "Idempotency-Key": uuid4().hex,
                        "Content-Type": "application/json",
                    },
                )
                assert response.status_code == (503 if failure else 422)
                assert response.headers["cache-control"] == "no-store"
                assert response.headers["x-correlation-id"] == correlation
                assert set(response.json()) == {"code", "path", "correlationId"}
                assert response.json()["correlationId"] == correlation
                assert SENTINEL not in response.text
            audit.fail_next("append", TimeoutError(SENTINEL))
            response = await client.get(target, headers={"X-Correlation-ID": "bad/" + SENTINEL})
            assert response.status_code == 503
            assert SENTINEL not in response.text

    asyncio.run(run())
    events = [json.loads(r.message) for r in caplog.records if r.name == "evaluation"]
    assert any(
        e["correlation_id"] == correlation and e["event"] == "evaluation.request" for e in events
    )
    assert all(
        {"service", "environment", "outcome", "timestamp", "severity", "trace_id"} <= e.keys()
        for e in events
    )
    assert any(e["correlationId"] == correlation for e in audit.events.values())
    exported = [s.to_json() for s in spans.get_finished_spans()]
    assert exported and correlation in str(exported)
    metrics = reader.get_metrics_data().to_json()
    assert "evaluation.request.duration" in metrics
    assert "evaluation.dependency.failures" in metrics
    assert SENTINEL not in str((caplog.text, exported, audit.events, metrics))


def test_recover_persisted_intent_across_midnight(clock, cosmos, audit):
    async def run():
        monitor = Telemetry("tests")
        journal = Journal("org", cosmos, audit, clock.now, monitor)
        event = journal.intent("editor", "correlation", Action.CREATE, "datasets", "d", "v1")
        cosmos.fail_next("delete", TimeoutError())
        with pytest.raises(TimeoutError):
            await journal.record("audit:create", event)
        clock.advance(timedelta(days=1))
        await Journal("org", cosmos, audit, clock.now, monitor).drain()
        assert audit.events == {"audit:create": event}
        assert event["time"].startswith("2026-01-01")
        assert not cosmos.records

    asyncio.run(run())


def test_alert_signals_have_fixed_dimensions():
    reader = InMemoryMetricReader()
    meter = MeterProvider(metric_readers=[reader])
    monitor = Telemetry("tests", meter=meter.get_meter("test"))
    for signal in Signal:
        monitor.signals[signal].record(1)
    monitor.failure(SENTINEL)
    output = reader.get_metrics_data().to_json()
    for dimension in (
        "saturation",
        "purge.late",
        "purge.failure",
        "purge.heartbeat",
        "dependency.failures",
    ):
        assert "evaluation." + dimension in output
    assert SENTINEL not in output
    assert "backlog.seconds" not in output
    assert "model" not in output and "privacy" not in output


def test_readiness_fails_closed_without_disclosing_details(settings, cosmos, audit, clock):
    probes = {name: AsyncMock(return_value=True) for name in ("store", "audit", "blob")}
    app = create_app(settings, cosmos, Cosmos(), audit, clock.now, probes=probes)

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://evaluation"
        ) as client:
            assert (await client.get("/readyz")).status_code == 200
            probes["audit"].side_effect = TimeoutError(SENTINEL)
            response = await client.get("/readyz")
            assert response.status_code == 503
            assert SENTINEL not in response.text
            assert (await client.get("/healthz")).status_code == 200

    asyncio.run(run())


def test_missing_readiness_dependency_is_not_success(settings, cosmos, audit, clock):
    app = create_app(settings, cosmos, Cosmos(), audit, clock.now)

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://evaluation"
        ) as client:
            assert (await client.get("/readyz")).status_code == 503
            assert (await client.get("/healthz")).json() == {"status": "ok"}

    asyncio.run(run())
