"""Untrusted delivery notices and best-effort local timing."""

import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures/ci_delivery"


def response(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def observe(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "scripts"))
    import ci_observe

    return ci_observe


@pytest.fixture
def notice():
    return response("annotations_by_check")["3011"][0]


def test_round_trip_uses_only_single_line_allowlisted_fields(observe, notice):
    payload = json.loads(notice["message"])
    encoded = observe.encode(payload)
    assert len(encoded.encode()) <= observe.MAX_BYTES and "\n" not in encoded
    assert observe.decode([{"title": "unrelated"}, dict(notice, message=encoded)]) == payload
    assert observe.decode([]) is None
    assert observe.decode([notice, notice]) is None
    assert observe.decode([dict(notice, title="delivery-v2")]) is None
    assert observe.decode([dict(notice, annotation_level="warning")]) is None


@pytest.mark.parametrize(
    "message",
    [
        None,
        [],
        "{",
        "[]",
        "null",
        "{" * 1000,
        " " * 65536,
        '{"run":103,',
        '{"phases":[],',
        '{"extra":"private",',
    ],
)
def test_rejects_malformed_or_duplicate_fields(observe, notice, message):
    if isinstance(message, str) and message.endswith(","):
        message += notice["message"][1:]
    assert observe.decode([dict(notice, message=message)]) is None


def test_rejects_wire_only_violations(observe, notice):
    text = notice["message"]
    for message in (
        " " * observe.MAX_BYTES + text,
        text + "\n",
        text.replace("30000", "NaN"),
        text.replace("30000", "Infinity"),
        text.replace('"passed":12', '"passed":0,"passed":12'),
    ):
        assert observe.decode([dict(notice, message=message)]) is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("run", 0),
        ("attempt", True),
        ("job", "../private"),
        ("os", "private"),
        ("event", "private"),
        ("action", "ready_for_review"),
        ("draft", 1),
        ("tested", "xyz"),
        ("tested", "3" * 40),
        ("head", "g" * 40),
        ("base", "1" * 39),
        ("cache", "hit\n"),
        ("cache", []),
        ("phases", {}),
        ("shadow", {"path": "private"}),
        ("phases.unknown", "private"),
        ("phases.id", "private"),
        ("phases.outcome", "private"),
        ("phases.ordinal", 0),
        ("phases.elapsed_ms", -1),
        ("phases.elapsed_ms", 1.0),
        ("phases.failed", True),
        ("phases.skipped", -1),
        ("phases.passed", 10**30),
    ],
)
def test_rejects_untrusted_values_on_both_sides(observe, notice, field, value, capsys):
    payload = json.loads(notice["message"])
    if field.startswith("phases."):
        payload["phases"][0][field.split(".")[1]] = value
    else:
        payload[field] = value
    assert observe.decode([dict(notice, message=json.dumps(payload))]) is None
    assert not observe.emit(payload)
    assert capsys.readouterr() == ("", "")


def test_rejects_partial_counts_duplicate_invocations_and_unbounded_lists(observe, notice):
    payload = json.loads(notice["message"])
    phase = payload["phases"][0]
    for phases in (
        [phase, phase],
        [{k: v for k, v in phase.items() if k != "failed"}],
        [dict(phase, ordinal=i + 1) for i in range(observe.MAX_PHASES + 1)],
    ):
        assert not observe.emit(dict(payload, phases=phases))


def test_monotonic_phase_counts_and_failed_command_are_preserved(observe, notice):
    clock = iter([100, 4000100, 5000100, 6000100])
    recorder = observe.Recorder(clock=lambda: next(clock))
    with recorder.phase("test") as counts:
        counts.update(passed=3, failed=0, skipped=1)
    with pytest.raises(SystemExit) as error, recorder.phase("test"):
        raise SystemExit(7)
    assert error.value.code == 7
    assert recorder.phases == [
        {
            "id": "test",
            "ordinal": 1,
            "elapsed_ms": 4,
            "outcome": "success",
            "passed": 3,
            "failed": 0,
            "skipped": 1,
        },
        {"id": "test", "ordinal": 2, "elapsed_ms": 1, "outcome": "failure"},
    ]
    written = []
    payload = dict(json.loads(notice["message"]), phases=recorder.phases)
    assert observe.emit(payload, write=written.append)
    assert written == ["::notice title=delivery-v1::" + observe.encode(payload)]


def test_clock_and_write_failures_do_not_change_work_or_leak_input(observe, notice, capsys):
    def broken(*args):
        raise OSError("private")

    recorder = observe.Recorder(clock=broken)
    with recorder.phase("test") as counts:
        counts.update(passed=1)
    with pytest.raises(RuntimeError, match="original"), recorder.phase("test"):
        raise RuntimeError("original")
    assert recorder.phases == []
    assert not observe.emit(json.loads(notice["message"]), write=broken)
    assert capsys.readouterr() == ("", "")


def test_failed_final_clock_and_invalid_counts_are_discarded(observe):
    times = iter([1, 2, 3])
    recorder = observe.Recorder(clock=lambda: next(times))
    with recorder.phase("test") as counts:
        counts.update(passed=2, failed=0, skipped=-1)
    with pytest.raises(RuntimeError, match="original"), recorder.phase("test"):
        raise RuntimeError("original")
    assert recorder.phases == []


def test_oversized_encoding_and_incompatible_phase_do_not_emit(observe, notice):
    payload = json.loads(notice["message"])
    phase = payload["phases"][0]
    payload["phases"] = [
        dict(phase, ordinal=i + 1, passed=10**9, skipped=10**9, failed=10**9, outcome="failure")
        for i in range(observe.MAX_PHASES)
    ]
    with pytest.raises(ValueError, match="Oversized"):
        observe.encode(payload)
    assert not observe.emit(dict(payload, phases=[dict(phase, id="terraform")]))


def joined(number, annotations, **options):
    import ci_delivery

    raw = next(r for r in response("runs")["workflow_runs"] if r["id"] == number)
    jobs = options.pop("jobs", response("jobs_by_attempt")[f"{number}/1"]["jobs"])
    return ci_delivery.normalize_run(
        raw, {1: jobs}, repository="example/fixture", annotations=annotations, **options
    )


def test_check_bound_identity_separates_draft_ready_and_nested_steps(observe):
    annotations = {int(k): v for k, v in response("annotations_by_check").items()}
    draft, ready = (joined(n, annotations) for n in (103, 104))
    assert draft.tested == ready.tested == "4" * 40
    assert draft.head == ready.head == "3" * 40
    assert draft.draft is True and draft.action == "opened" and draft.event_class == "pr-draft"
    assert ready.draft is False and ready.event_class == "pr-ready"
    assert ready.action == "ready_for_review" and ready.candidate_reason is None
    assert draft.attempts[1].jobs[3011].cache == "hit"
    assert draft.attempts[1].jobs[3012].cache == "unknown"
    ubuntu = joined(101, annotations).attempts[1].jobs[1011]
    assert ubuntu.steps[1].elapsed_ms == 900000
    assert ubuntu.phases[0]["passed"] == 12 and ubuntu.execution_s == 1036
    assert ubuntu.cache == "miss" and ubuntu.observation_reason is None


@pytest.mark.parametrize(
    "change",
    [
        {"run": 104},
        {"attempt": 2},
        {"os": "windows-2022"},
        {"job": "images"},
        {"head": "9" * 40},
        {"base": "8" * 40},
        {"tested": "7" * 40},
        {"event": "merge_group", "action": "checks_requested"},
    ],
)
def test_reject_mismatches_without_dropping_provider_facts(observe, notice, change):
    notice["message"] = json.dumps(json.loads(notice["message"]) | change)
    run = joined(103, {3011: [notice]}, tested="4" * 40)
    job = run.attempts[1].jobs[3011]
    assert job.observation_reason == "invalid" and job.phases == []
    assert job.cache == "unknown" and job.execution_s == 60 and job.conclusion == "success"
    assert run.draft is None and run.tested == "4" * 40


def test_wrong_check_id_and_duplicate_notices_cannot_supply_candidate(observe, notice):
    for annotations in ({3012: [notice]}, {3011: [notice, notice]}):
        run = joined(103, annotations)
        assert run.tested is None and run.draft is None
        assert run.attempts[1].jobs[3011].phases == []


@pytest.mark.parametrize("duplicate_check", [True, False])
def test_conflicting_check_or_candidate_identity_rejects_both(observe, notice, duplicate_check):
    jobs = response("jobs_by_attempt")["103/1"]["jobs"]
    url = jobs[0]["check_run_url"]
    jobs[1]["check_run_url"] = url if duplicate_check else url.replace("3011", "3012")
    other = dict(json.loads(notice["message"]), os="windows-2022", tested="9" * 40)
    annotations = {3011: [notice], 3012: [dict(notice, message=json.dumps(other))]}
    run = joined(103, annotations, jobs=jobs)
    assert run.tested is None and run.draft is None
    for job_id in (3011, 3012):
        job = run.attempts[1].jobs[job_id]
        assert job.observation_reason == "invalid" and job.cache == "unknown"
        assert job.execution_s == 60


def test_check_id_is_not_the_job_id_and_foreign_urls_are_ignored(observe, notice):
    jobs = response("jobs_by_attempt")["103/1"]["jobs"]
    jobs[0]["check_run_url"] = "https://api.github.com/repos/example/fixture/check-runs/600"
    assert joined(103, {600: [notice]}, jobs=jobs).draft is True
    jobs[0]["check_run_url"] = "https://api.github.com/repos/other/fixture/check-runs/600"
    assert joined(103, {600: [notice]}, jobs=jobs).draft is None
