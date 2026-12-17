"""A rating uses the pinned scale and never overwrites its predecessor."""

import pytest

from evaluation.validation import Refusal

pytestmark = pytest.mark.quick
BASE = {
    "judgeId": "judge",
    "judgeVersion": "v1",
    "criterion": "accuracy",
    "target": {"datasetId": "ds", "version": "v3", "caseId": "case"},
}


def save(clock, body, scale="pass_fail", previous=None):
    from evaluation.ratings import make_rating, validate_input

    validate_input(body)
    return make_rating(body, scale, "tester", clock.now(), previous)


@pytest.mark.parametrize(
    "scale,value",
    [("pass_fail", {"verdict": v}) for v in ("pass", "fail")]
    + [("one_to_five", {"score": n}) for n in range(1, 6)],
)
def test_server_fields_and_exact_scale(clock, scale, value):
    body = BASE | value
    rating = save(clock, body, scale)
    assert rating["id"]
    assert rating == body | {"id": rating["id"], "rater": "tester", "time": clock.now().isoformat()}


@pytest.mark.parametrize(
    "scale,value",
    [
        ("pass_fail", {}),
        ("pass_fail", {"verdict": "unsure"}),
        ("pass_fail", {"score": 3}),
        ("one_to_five", {"verdict": "pass"}),
        ("one_to_five", {"verdict": "pass", "score": 5}),
        ("unknown", {"score": 5}),
    ]
    + [("one_to_five", {"score": n}) for n in (0, 6, True, 1.0, "1", None)],
)
def test_invalid_rating_has_a_fixed_code(clock, scale, value):
    with pytest.raises(Refusal) as refused:
        save(clock, BASE | value, scale)
    assert (refused.value.status, refused.value.code) == (422, "invalid_rating")


@pytest.mark.parametrize(
    "field,value",
    [
        ("rater", "someone"),
        ("id", "forged"),
        ("time", "today"),
        ("criterion", " "),
        ("judgeVersion", "latest"),
        ("target", {"itemId": "item"}),
        ("target", BASE["target"] | {"runId": "run", "itemId": "item"}),
        ("target", {"runId": "run", "itemId": "item", "classification": "none"}),
    ],
)
def test_reject_forged_fields_and_invalid_references(clock, field, value):
    with pytest.raises(Refusal):
        save(clock, BASE | {"verdict": "pass", field: value})


def test_correction_is_a_new_record(clock):
    first = save(clock, BASE | {"verdict": "fail"})
    change = BASE | {"verdict": "pass", "supersedes": first["id"]}
    corrected = save(clock, change, previous=first)
    assert first["verdict"] == "fail" and "supersedes" not in first
    assert corrected["verdict"] == "pass"
    assert corrected["id"] != corrected["supersedes"] == first["id"]


@pytest.mark.parametrize(
    "difference",
    [
        {"rater": "other"},
        {"criterion": "other"},
        {"target": BASE["target"] | {"version": "v4"}},
        {"id": "other"},
        None,
    ],
)
def test_correction_requires_matching_predecessor(clock, difference):
    first = save(clock, BASE | {"verdict": "fail"})
    previous = first | difference if difference else None
    with pytest.raises(Refusal) as refused:
        save(clock, BASE | {"verdict": "pass", "supersedes": first["id"]}, previous=previous)
    assert (refused.value.code, refused.value.path) == ("invalid_rating", "supersedes")
