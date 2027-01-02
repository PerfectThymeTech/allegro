"""The alarms for dependencies and models match the lines that this application really logs."""

import runpy
from pathlib import Path

import pytest

from caller_runtime.observability import Telemetry
from caller_runtime.services.model_health import ModelHealth

ALARM = runpy.run_path(str(Path(__file__).parents[3] / "contracts/alert_query.py"))
QUERY = ALARM["alert_query"]("dependency-failures")
MODELS = ALARM["alert_query"]("model-failures")


@pytest.fixture
def telemetry():
    telemetry = Telemetry("caller-runtime", "live")
    yield telemetry
    telemetry.close()


def test_repeated_dependency_failures_match_the_alarm(telemetry, caplog):
    for _ in range(3):
        telemetry.event("test.work", "failure", mode="text", reason="unavailable")

    assert '"reason_code": "dependency_failures"' in caplog.messages[-1]
    assert ALARM["count"](QUERY, caplog.messages) == 1
    assert ALARM["count"](MODELS, caplog.messages) == 0


def test_a_broken_model_and_an_end_without_a_model_match_the_alarm(telemetry, caplog):
    health = ModelHealth(telemetry)
    for failures, matches in ((1, 0), (2, 0), (3, 1)):
        health.count("voice", False, "speech")
        assert ALARM["count"](MODELS, caplog.messages) == matches, failures

    telemetry.event("test.alert", "failure", mode="text", reason="service_unavailable")

    assert ALARM["count"](MODELS, caplog.messages) == 2
    assert ALARM["count"](QUERY, caplog.messages) == 0


@pytest.mark.parametrize(
    ("event", "outcome", "reason"),
    [
        ("test.work", "failure", "unavailable"),
        ("test.work", "success", "ready"),
        ("test.alert", "failure", "cleanup_uncertain"),
        ("test.alert", "failure", "latency_high"),
    ],
)
def test_other_events_do_not_match_the_alarm(telemetry, caplog, event, outcome, reason):
    telemetry.event(event, outcome, mode="text", reason=reason)

    assert len(caplog.messages) == 1
    assert ALARM["count"](QUERY, caplog.messages) == 0
    assert ALARM["count"](MODELS, caplog.messages) == 0


def test_an_unknown_step_is_an_error():
    query = QUERY.replace(" | summarize", " | where Log_s contains 'x' | summarize")

    with pytest.raises(ValueError, match="unsupported_condition"):
        ALARM["count"](query, [])
