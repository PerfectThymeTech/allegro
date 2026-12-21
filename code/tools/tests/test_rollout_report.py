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


@pytest.mark.parametrize(
    ("name", "passed", "seconds"),
    [
        ("healthy", True, 0),
        ("recovered", True, 300),
        ("no-history", True, 0),
        ("stale", False, 300),
        ("pull-failed", False, 300),
        ("partial", False, 0),
        ("denied", False, 0),
        ("later-failure", False, 0),
    ],
)
def test_offline_results_keep_health_traffic_and_later_failure_distinct(
    report, name, passed, seconds
):
    case = report.make_case(name)
    result = report.evaluate(case)
    assert result.passed is passed
    assert result.binding == case.binding
    assert result.observed == case.binding.start + timedelta(seconds=seconds)
    assert result.later_failure is (name == "later-failure")
    assert result.health_ok is (name != "pull-failed")
    assert result.images_ok is (name in ("healthy", "recovered", "no-history", "later-failure"))
    assert set(result.capture.latest) == set(result.capture.images) == set(report.APPS)
    runtime, management = (result.capture.images[key] for key in report.APPS)
    (recipient,) = management.recipients
    assert (recipient.weight, recipient.image) == (100, case.binding.management)
    if name in ("partial", "denied"):
        assert result.failures == {"runtime": "denied" if name == "denied" else "incomplete"}
        assert not runtime.recipients and runtime.zero_weight_count is None
        return
    assert (
        runtime.zero_weight_count
        == management.zero_weight_count
        == (0 if name == "no-history" else 1)
    )
    first, second = runtime.recipients
    assert (first.weight, second.weight) == (99, 1)
    assert first.image == case.binding.runtime
    assert second.image == (report.OLD_IMAGE if name == "stale" else case.binding.runtime)
    if name == "stale":
        assert second.reasons == ("image_mismatch",)
    if name == "pull-failed":
        assert result.capture.latest["runtime"].reason == "ErrImagePull"
        assert not first.healthy and "ErrImagePull" in first.reasons


def test_wrong_run_is_not_attributed_to_the_reviewed_candidate(report, monkeypatch):
    monkeypatch.setattr(report.checker, "revisions_healthy", lambda _: pytest.fail("unbound"))
    result = report.evaluate(report.make_case("wrong-run"))
    assert not result.passed and result.failures == {"case": "binding_invalid"}
    assert result.binding is result.observed is result.later_failure is None
    assert not result.capture.images and not result.capture.latest


def test_health_and_image_retries_share_one_context_and_one_deadline(report, monkeypatch):
    case = report.make_case("recovered")
    app = report.APPS["runtime"]
    named = app + "/revisions/runtime--1"
    for seconds in range(0, 290, 10):
        case.samples[seconds, named].body["properties"]["healthState"] = "Unhealthy"
    contexts = []
    reads = []
    health, images = report.checker.revisions_healthy, report.checker.images_running
    arm = report.Replay.arm

    def record_read(self, path, version):
        reads.append((self.clock(), path))
        return arm(self, path, version)

    def check_health(context):
        contexts.append(context)
        return health(context)

    def check_images(context):
        assert contexts == [context] and contexts[0] is context
        assert context.clock() == 290 and context.rollout_deadline == 300
        return images(context)

    monkeypatch.setattr(report.Replay, "arm", record_read)
    monkeypatch.setattr(report.checker, "revisions_healthy", check_health)
    monkeypatch.setattr(report.checker, "images_running", check_images)
    result = report.evaluate(case)
    assert result.passed
    assert [t for t, path in reads if path == report.PAGE_TWO] == [290, 300]
    assert [t for t, path in reads if path == report.APPS["management"] + "/revisions"] == [290]
    assert result.observed == case.binding.start + timedelta(seconds=300)


@pytest.mark.parametrize("key", ["runtime", "management"])
def test_wrong_template_is_terminal_without_traffic_reads(report, key):
    case = report.make_case("healthy")
    path = report.APPS[key]
    container = case.samples[0, path].body["properties"]["template"]["containers"][0]
    container["image"] = container["image"].replace("allegro", "unreviewed")
    del case.samples[0, path + "/revisions"]
    result = report.evaluate(case)
    assert not result.passed and not result.images_ok
    assert result.observed == case.binding.start
    assert result.capture.images[key].template_matches is False
    assert not result.capture.images[key].recipients
    assert "incomplete" not in result.failures.values()


@pytest.mark.parametrize("key", ["runtime", "management"])
@pytest.mark.parametrize("unhealthy", ["same", "other"])
@pytest.mark.parametrize("change", [None, "repository", "reference"])
def test_health_retry_cannot_clear_an_earlier_wrong_template(report, key, unhealthy, change):
    case = report.make_case("healthy")
    app = report.APPS[key]
    retried = key if unhealthy == "same" else ({*report.APPS} - {key}).pop()
    named = f"{report.APPS[retried]}/revisions/{retried}--1"
    case.samples[0, named].body["properties"]["healthState"] = "Unhealthy"
    container = case.samples[0, app].body["properties"]["template"]["containers"][0]
    expected = container["image"]
    if change == "repository":
        container["image"] = expected.replace("allegro", "unreviewed")
    elif change == "reference":
        container["image"] = expected[:-1] + "9"

    result = report.evaluate(case)
    text, status = report.render("healthy", result)
    # The shared deadline is not extended; only the health wait elapsed.
    assert result.observed == case.binding.start + timedelta(seconds=10)
    other = "management | M1" if key == "runtime" else "runtime | R2"
    assert f"| {other} |" in text
    if change is None:
        assert result.passed and status == 0
        return
    assert not result.passed and not result.images_ok and status == 1
    assert f"{key} template: `image_mismatch`" in text
    assert f"| {key} |" not in text and container["image"] not in text
    assert f"{key}: expected `{expected}`; serving unavailable" in text
    assert result.capture.images[key].template_matches is False
    assert not result.capture.images[key].recipients


@pytest.mark.parametrize(
    ("change", "reason"),
    [({"active": False}, "inactive"), ({"healthState": "Unhealthy"}, "unhealthy")],
)
def test_unhealthy_or_inactive_later_page_cannot_pass(report, change, reason):
    case = report.make_case("healthy")
    row = case.samples[0, report.PAGE_TWO].body["value"][0]
    row["properties"].update(change)
    named = report.APPS["runtime"] + "/revisions/" + row["name"]
    case.samples[0, named].body["properties"].update(change)
    result = report.evaluate(case)
    assert not result.passed and result.health_ok and not result.images_ok
    assert reason in result.capture.images["runtime"].recipients[1].reasons


def test_wrong_serving_repository_or_digest_fails_even_when_template_matches(report):
    case = report.make_case("healthy")
    for (_, path), sample in case.samples.items():
        if path == report.PAGE_TWO:
            container = sample.body["value"][0]["properties"]["template"]["containers"][0]
            container["image"] = "ghcr.io/private/runtime:v2.0.0"
        if path == report.APPS["management"] + "/revisions":
            container = sample.body["value"][0]["properties"]["template"]["containers"][0]
            container["image"] = case.binding.management[:-1] + "a"
        if path == report.APPS["management"] + "/revisions/management--1":
            container = sample.body["properties"]["template"]["containers"][0]
            container["image"] = case.binding.management[:-1] + "a"
    result = report.evaluate(case)
    assert not result.passed and not result.images_ok
    for evidence in result.capture.images.values():
        assert evidence.template_matches
        assert "image_mismatch" in evidence.recipients[-1].reasons
        assert evidence.recipients[-1].image is None
    assert "ghcr.io/private" not in repr(result)


@pytest.mark.parametrize(
    "problem", ["cycle", "duplicate", "off-target", "missing", "total", "bool"]
)
def test_invalid_pagination_or_weight_discards_partial_recipients(report, problem):
    case = report.make_case("recovered")
    page = case.samples[0, report.PAGE_TWO].body
    if problem == "cycle":
        page["nextLink"] = report.checker.ARM + report.PAGE_TWO
    elif problem == "duplicate":
        page["value"][0]["name"] = "runtime--1"
    elif problem == "off-target":
        page["nextLink"] = "https://private.invalid/another-page"
    elif problem == "missing":
        del case.samples[10, report.PAGE_TWO]
    else:
        page["value"][0]["properties"]["trafficWeight"] = True if problem == "bool" else 2
    result = report.evaluate(case)
    assert not result.passed and not result.images_ok
    evidence = result.capture.images["runtime"]
    assert not evidence.recipients and evidence.zero_weight_count is None
    assert result.observed == case.binding.start + timedelta(
        seconds=10 if problem == "missing" else 0
    )


@pytest.mark.parametrize(
    "problem", ["missing", "denied", "malformed", "conflict", "wrong-name", "running-state"]
)
def test_invalid_named_evidence_cannot_be_hidden_by_a_later_healthy_sample(report, problem):
    case = report.make_case("healthy")
    path = report.APPS["runtime"] + "/revisions/runtime--1"
    sample = case.samples[0, path]
    if problem == "missing":
        del case.samples[0, path]
    elif problem == "denied":
        case.samples[0, path] = replace(sample, body=None)
    elif problem == "malformed":
        del sample.body["properties"]["healthState"]
    elif problem == "conflict":
        sample.body["properties"]["trafficWeight"] = 100
    elif problem == "running-state":
        sample.body["properties"]["runningState"] = "not-a-valid-running-state"
    else:
        sample.body["name"] = "runtime--0"
    result = report.evaluate(case)
    assert not result.passed
    assert result.failures["runtime"] == {"missing": "incomplete", "denied": "denied"}.get(
        problem, "invalid_evidence"
    )
    assert not result.capture.images["runtime"].recipients


@pytest.mark.parametrize(
    ("weight", "valid"), [(-1, False), (0, True), (100, True), (101, False), (True, False)]
)
def test_named_weight_is_validated_before_health_retry(report, weight, valid):
    case = report.make_case("healthy")
    path = report.APPS["runtime"] + "/revisions/runtime--1"
    case.samples[0, path].body["properties"].update(healthState="Unhealthy", trafficWeight=weight)

    result = report.evaluate(case)
    text, status = report.render("healthy", result)
    assert result.passed is valid
    if valid:
        assert status == 0 and result.observed == case.binding.start + timedelta(seconds=10)
    else:
        assert status == 1 and "runtime: `invalid_evidence`" in text
        assert not result.capture.images["runtime"].recipients


def test_named_completion_conflict_is_not_a_new_rollout_sample(report):
    case = report.make_case("healthy")
    listed = case.samples[0, report.PAGE_TWO].body["value"][0]["properties"]
    del listed["active"]
    named = report.APPS["runtime"] + "/revisions/runtime--2"
    case.samples[0, named].body["properties"]["trafficWeight"] = 2
    result = report.evaluate(case)
    assert not result.passed and result.failures == {"runtime": "invalid_evidence"}
    assert not result.capture.images["runtime"].recipients


@pytest.mark.parametrize(
    ("named_detail", "valid"), [("CrashLoopBackOff", False), ("ErrImagePull", True)]
)
def test_named_failure_detail_conflict_cannot_recover(report, named_detail, valid):
    case = report.make_case("recovered")
    listed = case.samples[0, report.PAGE_TWO].body["value"][0]["properties"]
    del listed["active"]
    failed = {"healthState": "Unhealthy", "runningState": "Failed"}
    listed.update(failed, runningStateDetails="ErrImagePull")
    named = report.APPS["runtime"] + "/revisions/runtime--2"
    case.samples[0, named].body["properties"].update(failed, runningStateDetails=named_detail)
    result = report.evaluate(case)
    assert result.passed is valid
    if not valid:
        assert result.failures == {"runtime": "invalid_evidence"}
        assert not result.capture.images["runtime"].recipients


def test_complete_first_page_does_not_excuse_missing_continuation(report):
    case = report.make_case("partial")
    collection = report.APPS["runtime"] + "/revisions"
    case.samples[0, collection].body["value"][0]["properties"]["trafficWeight"] = 100
    case.samples[0, collection + "/runtime--1"].body["properties"]["trafficWeight"] = 100
    result = report.evaluate(case)
    assert not result.passed and result.failures == {"runtime": "incomplete"}
    assert not result.capture.images["runtime"].recipients


def test_failed_latest_at_zero_does_not_invalidate_diagnostic_image_match(report):
    case = report.make_case("pull-failed")
    collection = report.APPS["runtime"] + "/revisions"
    latest, other = case.samples[300, collection].body["value"]
    latest["properties"]["trafficWeight"] = 0
    case.samples[300, collection + "/runtime--1"].body["properties"]["trafficWeight"] = 0
    other["properties"]["trafficWeight"] = 99
    result = report.evaluate(case)
    assert not result.passed and not result.health_ok and result.images_ok
    assert result.capture.latest["runtime"].reason == "ErrImagePull"
    assert [row.weight for row in result.capture.images["runtime"].recipients] == [99, 1]


@pytest.mark.parametrize(("detail", "code"), [("ErrImagePull", "pull_failed"), (None, "unhealthy")])
def test_final_retry_preserves_failed_latest_at_zero(report, detail, code):
    case = report.make_case("recovered")
    collection = report.APPS["runtime"] + "/revisions"
    latest, other = case.samples[300, collection].body["value"]
    latest["properties"].update(trafficWeight=0, healthState="Unhealthy", runningState="Failed")
    if detail:
        latest["properties"]["runningStateDetails"] = detail
    other["properties"]["trafficWeight"] = 99
    del case.samples[300, collection + "/runtime--1"]

    result = report.evaluate(case)
    text, status = report.render("recovered", result)
    assert status == 1 and f"runtime latest: `{code}`" in text
    assert not result.passed and not result.health_ok and result.images_ok
    assert result.observed == case.binding.start + timedelta(seconds=300)
    assert text.count("| runtime |") == 2
    pin = case.binding.runtime
    for label, share in (("R1", 99), ("R2", 1)):
        assert f"| runtime | {label} | `{pin}` | `{pin}` | {share}% | yes | healthy |" in text


def test_registry_case_equivalence_keeps_a_reviewed_public_reference(report):
    case = report.make_case("healthy")
    row = case.samples[0, report.PAGE_TWO].body["value"][0]
    image = case.binding.runtime.replace("ghcr.io", "GHCR.IO")
    row["properties"]["template"]["containers"][0]["image"] = image
    result = report.evaluate(case)
    assert result.passed
    assert result.capture.images["runtime"].recipients[1].image == case.binding.runtime


def test_malformed_app_during_health_polling_cannot_be_retried_away(report):
    case = report.make_case("healthy")
    app = report.APPS["runtime"]
    del case.samples[0, app].body["properties"]["template"]
    named = app + "/revisions/runtime--1"
    case.samples[0, named].body["properties"]["healthState"] = "Unhealthy"
    result = report.evaluate(case)
    assert not result.passed and result.failures == {"runtime": "invalid_evidence"}


def test_replay_rejects_non_rollout_operations(report):
    replay = report.Replay(report.make_case("healthy"))
    with pytest.raises(NotImplementedError):
        replay.token("resource")
    with pytest.raises(NotImplementedError):
        replay.graph("/path")
    with pytest.raises(NotImplementedError):
        replay.arm_post(report.APPS["runtime"], report.VERSION, {})


MARKER = "private-marker|`<script>\n::warning::"


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--case"],
        ["healthy"],
        ["--case", MARKER],
        ["--case=healthy"],
        ["--case", "healthy", "--case", "stale"],
        ["--case", "healthy", MARKER],
        ["--target", "healthy"],
        ["--case", "../../private"],
        ["--help"],
    ],
)
def test_cli_rejects_non_fixed_arguments_without_echoing_or_reading(
    report, args, capsys, caplog, monkeypatch
):
    monkeypatch.setattr(report, "make_case", lambda _: pytest.fail("unexpected replay"))
    assert report.main(args) == 2
    assert capsys.readouterr() == ("", "Usage: rollout_report.py --case NAME\n")
    assert not caplog.records


def test_report_groups_recipients_and_labels_the_stale_share(report):
    case = report.make_case("stale")
    text, status = report.render("stale", report.evaluate(case))
    assert status == 1
    header = "| App | Revision | Expected image | Serving image | Traffic | Active | Health |"
    headline, comparison = text.split(header)
    assert headline.startswith("# Synthetic rollout: FAIL")
    assert "Case: `stale`" in headline and f"Candidate: `{case.binding.candidate}`" in headline
    assert "Run: 229 (attempt 2)" in headline and "2026-01-01T00:05:00Z" in headline
    rows, rest = comparison.split("## History")
    runtime, management = case.binding.runtime, case.binding.management
    assert rows.strip().splitlines()[1:] == [
        f"| runtime | R1 | `{runtime}` | `{runtime}` | 99% | yes | healthy |",
        f"| runtime | R2 | `{runtime}` | `{report.OLD_IMAGE}` | 1% | yes | healthy |",
        f"| management | M1 | `{management}` | `{management}` | 100% | yes | healthy |",
    ]
    assert (
        rest.index("## Skipped probes")
        < rest.index("## Reason codes")
        < rest.index("## Next steps")
    )
    assert "runtime R2: `image_mismatch`" in rest


@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("healthy", None),
        ("recovered", None),
        ("no-history", None),
        ("stale", "image_mismatch"),
        ("pull-failed", "pull_failed"),
        ("partial", "incomplete"),
        ("denied", "denied"),
        ("wrong-run", "binding_invalid"),
        ("later-failure", "later_failure"),
    ],
)
def test_cli_output_and_exit_codes(report, name, code, capsys, caplog):
    assert report.main(["--case", name]) == (1 if code else 0)
    text, err = capsys.readouterr()
    assert not err and not caplog.records
    assert text.startswith("# Synthetic rollout: " + ("FAIL" if code else "PASS"))
    assert "Functional checks: not run" in text and "Private probes: not run" in text
    assert all(value not in text for value in ("runtime--", "management--", "/subscriptions/"))
    reasons, steps = text.split("## Reason codes")[1].split("## Next steps")
    if code:
        assert f"`{code}`" in reasons and f"`{code}`: {report.ACTIONS[code]}" in steps
    if name == "wrong-run":
        assert report.Binding(name).candidate not in text
        assert "Run: unavailable" in text and "ghcr.io" not in text
    elif name in ("partial", "denied"):
        assert "| runtime |" not in text and "| management | M1 |" in text
        assert f"runtime: expected `{report.Binding(name).runtime}`; serving unavailable" in text
        assert "runtime: unknown" in text
    elif name == "no-history":
        assert "runtime: unknown" in text and "management: unknown" in text
    else:
        assert "runtime: 0%" in text and "management: 0%" in text
    if name in ("healthy", "recovered", "later-failure"):
        assert text.count("| runtime |") == 2 and report.OLD_IMAGE not in text
    if name == "later-failure":
        assert text.index("Later check: FAILED") < text.index("Candidate:")
        assert "image_mismatch" not in text


@pytest.mark.parametrize("reason", ["inactive", "unhealthy", "invalid_evidence"])
def test_recipient_or_app_failure_has_a_fixed_action(report, reason):
    case = report.make_case("healthy")
    page = case.samples[0, report.PAGE_TWO].body
    if reason == "invalid_evidence":
        page["value"] = MARKER
    else:
        fields = {"active": False} if reason == "inactive" else {"healthState": "Unhealthy"}
        page["value"][0]["properties"].update(fields)
        named = report.APPS["runtime"] + "/revisions/runtime--2"
        case.samples[0, named].body["properties"].update(fields)
    text, status = report.render("healthy", report.evaluate(case))
    assert status == 1 and MARKER not in text
    assert f"`{reason}`: {report.ACTIONS[reason]}" in text


@pytest.mark.parametrize("problem", ["ignored", "binding", "private-image", "exception"])
def test_cli_never_discloses_untrusted_observations_or_failures(
    report, problem, monkeypatch, capsys, caplog
):
    case = report.make_case("healthy")
    for (_, path), sample in case.samples.items():
        sample.body["settings"] = MARKER
        if path == report.PAGE_TWO:
            row = sample.body["value"][0]
            row["name"] = "runtime--private-marker"
            row["properties"]["runningStateDetails"] = MARKER
            if problem == "private-image":
                container = row["properties"]["template"]["containers"][0]
                container["image"] = "ghcr.io/private-marker/runtime:internal"
    if problem == "binding":
        case = replace(case, binding=replace(case.binding, candidate=MARKER))

    def fixture(_):
        if problem == "exception":
            raise RuntimeError(MARKER)
        return case

    monkeypatch.setattr(report, "make_case", fixture)
    assert report.main(["--case", "healthy"]) == (0 if problem == "ignored" else 1)
    text, err = capsys.readouterr()
    assert not err and not caplog.records
    assert "private-marker" not in text and "<script>" not in text
    if problem == "private-image":
        assert "| unavailable | 1% |" in text and "image_mismatch" in text
    if problem == "exception":
        assert "invalid_evidence" in text and "Traceback" not in text
        assert "Case: `healthy`" in text and "Private probes: not run" in text


@pytest.mark.parametrize("field", ["image", "weight", "active", "healthy", "reasons"])
def test_renderer_withholds_unsafe_fields_even_from_a_passing_result(report, field):
    result = report.evaluate(report.make_case("healthy"))
    rows = result.capture.images["runtime"].recipients
    rows[0] = replace(rows[0], **{field: (MARKER,) if field == "reasons" else MARKER})
    text, status = report.render("healthy", result)
    assert status == 1 and "invalid_evidence" in text and "private-marker" not in text


@pytest.mark.parametrize("field", ["binding", "time", "history", "failure", "later"])
def test_renderer_rejects_untrusted_metadata_and_diagnostics(report, field):
    result = report.evaluate(report.make_case("healthy"))
    if field == "binding":
        result.binding = replace(result.binding, candidate=MARKER)
    elif field == "time":
        result.observed = MARKER
    elif field == "history":
        result.capture.images["runtime"].zero_weight_count = MARKER
    elif field == "failure":
        result.failures["runtime"] = MARKER
    else:
        result.later_failure = None
    text, status = report.render("healthy", result)
    assert status == 1 and text.startswith("# Synthetic rollout: FAIL")
    assert "private-marker" not in text
    if field in ("binding", "time", "later"):
        assert "binding_invalid" in text and "| runtime |" not in text
    if field == "failure":
        assert "runtime: expected" in text and "runtime: unknown" in text


def test_template_mismatch_does_not_supply_a_serving_image(report):
    case = report.make_case("healthy")
    app = case.samples[0, report.APPS["runtime"]].body
    app["properties"]["template"]["containers"][0]["image"] = report.OLD_IMAGE
    text, status = report.render("healthy", report.evaluate(case))
    assert status == 1 and "runtime template: `image_mismatch`" in text
    assert "| runtime |" not in text and report.OLD_IMAGE not in text
    assert f"runtime: expected `{case.binding.runtime}`; serving unavailable" in text


@pytest.mark.parametrize("field", ["active", "healthy", "image"])
def test_inconsistent_success_cannot_print_a_passing_headline(report, field):
    result = report.evaluate(report.make_case("healthy"))
    rows = result.capture.images["runtime"].recipients
    rows[0] = replace(rows[0], **{field: report.OLD_IMAGE if field == "image" else False})
    text, status = report.render("healthy", result)
    assert status == 1 and text.startswith("# Synthetic rollout: FAIL")
    assert "runtime R1: `invalid_evidence`" in text


@pytest.mark.parametrize("change", ["unlisted-latest", "no-health"])
def test_final_latest_revision_needs_current_explicit_health(report, change):
    case = report.make_case("recovered")
    app = report.APPS["runtime"]
    if change == "unlisted-latest":
        case.samples[300, app].body["properties"]["latestRevisionName"] = "runtime--3"
    else:
        row = case.samples[300, report.APPS["runtime"] + "/revisions"].body["value"][0]
        row["name"] = "runtime--3"
        row["properties"]["trafficWeight"] = 0
        del row["properties"]["healthState"]
        case.samples[300, app].body["properties"]["latestRevisionName"] = "runtime--3"
    result = report.evaluate(case)
    assert not result.passed
    assert report.render("recovered", result)[1] == 1
