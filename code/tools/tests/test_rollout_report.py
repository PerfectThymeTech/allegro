"""Offline contracts for binding and replaying synthetic rollout evidence."""

import os
import socket
import subprocess
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import httpx
import pytest


@pytest.fixture
def report(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import check_environment as checker

    def forbidden(*args, **kwargs):
        pytest.fail("offline replay attempted external access")

    get_variable = type(os.environ).__getitem__

    def checked_variable(environment, key):
        if key.startswith(("AZURE_", "ARM_", "ACTIONS_ID_TOKEN_")):
            forbidden()
        return get_variable(environment, key)

    monkeypatch.setattr(type(os.environ), "__getitem__", checked_variable)
    for target, names in (
        (checker, ("CliAccess", "load_files", "run_checks", "functional_journey")),
        (subprocess, ("Popen",)),
        (socket, ("create_connection", "getaddrinfo")),
        (socket.socket, ("connect",)),
        (httpx, ("Client",)),
        (os, ("getenv",)),
        (Path, ("read_text", "read_bytes")),
    ):
        for name in names:
            monkeypatch.setattr(target, name, forbidden)

    import rollout_report

    return rollout_report


def test_fixed_cases_use_only_their_own_synthetic_reads(report):
    assert set(report.CASES) == {
        "healthy",
        "recovered",
        "no-history",
        "stale",
        "pull-failed",
        "partial",
        "denied",
        "wrong-run",
        "later-failure",
    }
    for name in report.CASES:
        case = report.make_case(name)
        assert case.later_failure is (name == "later-failure")
        if name == "wrong-run":
            with pytest.raises(ValueError, match="^binding_invalid$"):
                report.Replay(case)
            continue
        replay = report.Replay(case)
        assert replay.clock() == 0
        for path in report.APPS.values():
            app = replay.arm(path, report.VERSION)
            app.clear()
            assert replay.arm(path, report.VERSION)["properties"]
        replay.sleep(300)
        assert replay.clock() == 300
        assert replay.arm(report.APPS["runtime"], report.VERSION)["properties"]
        with pytest.raises(ValueError):
            replay.sleep(1)
        with pytest.raises(ValueError):
            replay.sleep(-1)


def test_replay_cannot_read_a_replaced_or_earlier_sample(report):
    case = report.make_case("healthy")
    replay = report.Replay(case)
    path = report.APPS["runtime"]
    case.samples[0, path] = case.samples[0, report.PAGE_TWO]
    assert "properties" in replay.arm(path, report.VERSION)
    replay.sleep(0.5)
    with pytest.raises(LookupError, match="^incomplete$"):
        replay.arm(path, report.VERSION)


@pytest.mark.parametrize("name", [None, "", "https://invalid.example", "../../private", "healthy "])
def test_only_named_cases_are_available(report, name):
    with pytest.raises(ValueError, match="^binding_invalid$"):
        report.make_case(name)


@pytest.mark.parametrize(
    "change",
    [
        {"name": "stale"},
        {"candidate": "f" * 40},
        {"run": 999},
        {"run": 229.0},
        {"attempt": 1},
        {"attempt": 3},
        {"runtime": "ghcr.io/perfectthymetech/allegro/runtime:v1.0.0"},
        {"management": None},
        {"start": None},
    ],
)
def test_rejects_changed_case_and_mixed_named_or_paged_reads(report, change):
    case = report.make_case("healthy")
    other = replace(case.binding, **change)
    with pytest.raises(ValueError, match="^binding_invalid$"):
        report.Replay(replace(case, binding=other))
    for path in (report.PAGE_TWO, report.APPS["management"] + "/revisions/management--1"):
        key = (0, path)
        sample = replace(case.samples[key], binding=other)
        with pytest.raises(ValueError, match="^binding_invalid$"):
            report.Replay(replace(case, samples={**case.samples, key: sample}))


@pytest.mark.parametrize("seconds", [-1, 0, 9, 301])
def test_sample_time_must_match_its_simulated_instant(report, seconds):
    case = report.make_case("recovered")
    key = (10, report.PAGE_TWO)
    case.samples[key] = replace(
        case.samples[key], observed=case.binding.start + timedelta(seconds=seconds)
    )
    with pytest.raises(ValueError, match="^binding_invalid$"):
        report.Replay(case)


def test_missing_or_misattributed_evidence_cannot_be_replayed(report):
    case = report.make_case("healthy")
    for change in ({"binding": None}, {"later_failure": None}, {"samples": {}}):
        with pytest.raises(ValueError, match="^binding_invalid$"):
            report.Replay(replace(case, **change))
    case.samples[0, report.PAGE_TWO] = case.samples[0, report.APPS["management"]]
    with pytest.raises(ValueError, match="^binding_invalid$"):
        report.Replay(case)


def test_missing_or_denied_reads_never_fall_back(report):
    for name, reason in (("partial", "incomplete"), ("denied", "denied")):
        replay = report.Replay(report.make_case(name))
        with pytest.raises(LookupError, match=f"^{reason}$"):
            replay.arm(report.PAGE_TWO, report.VERSION)
        assert replay.failures == {"runtime": reason}
    replay = report.Replay(report.make_case("healthy"))
    with pytest.raises(LookupError):
        replay.arm("https://private.invalid", report.VERSION)
    with pytest.raises(LookupError):
        replay.arm(report.APPS["runtime"], "other-version")
