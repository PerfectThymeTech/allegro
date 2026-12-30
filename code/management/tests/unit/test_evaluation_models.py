"""Formats and limits of made-up callers, datasets and judges."""

import copy
import json
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from management_app.models.evaluation import EvaluationRefused, dump, parse, summary
from management_app.models.evaluation_runs import CallerItem, CallerTry, Message, Run, TryItem
from tests.evaluation_double import (
    CALLER,
    DATASET,
    HANDOVER_JUDGE,
    JUDGE,
    SPEECH_JUDGE,
    TOOL_USE_JUDGE,
    TURN_TAKING_JUDGE,
)

NOW = datetime(2026, 12, 29, 10, tzinfo=UTC)


def changed(document, path, value):
    result = copy.deepcopy(document)
    target = result
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = value
    return result


def refusal(kind, document):
    with pytest.raises(EvaluationRefused, match="^invalid$") as caught:
        parse(kind, document)
    return caught.value.problems


@pytest.mark.parametrize(
    ("kind", "document"),
    [
        ("caller", CALLER),
        ("dataset", DATASET),
        ("judge", JUDGE),
        ("judge", HANDOVER_JUDGE),
        ("judge", TOOL_USE_JUDGE),
        ("judge", SPEECH_JUDGE),
        ("judge", TURN_TAKING_JUDGE),
    ],
)
def test_each_kind_keeps_its_fields_and_lists_leave_out_long_text(kind, document):
    content = parse(kind, document)
    assert content.model_dump(mode="json", by_alias=True, exclude_none=True) == document
    short = summary(content)
    assert short.items() <= document.items()
    assert short.keys() == document.keys() - {"instructions", "rubric", "cases"}


@pytest.mark.parametrize(
    "field",
    [{"gate": True}, {"channels": "both"}, {"appliesTo": "datasets"}, {"scale": "pass_fail"}],
)
def test_the_speech_judge_has_fixed_settings(field):
    ((path, code),) = refusal("judge", SPEECH_JUDGE | field)
    assert (path, code) == (next(iter(field)), "not_allowed")


CASE = DATASET["cases"][0]


@pytest.mark.parametrize(
    ("kind", "document", "path", "allowed", "refused", "code"),
    [
        ("caller", CALLER, ("name",), "n" * 128, "n" * 129, "too_long"),
        ("caller", CALLER, ("name",), "n", "  ", "too_short"),
        ("caller", CALLER, ("persona", "mood"), "m" * 200, "m" * 201, "too_long"),
        ("caller", CALLER, ("persona", "language"), "German", "de-DE", "invalid"),
        ("caller", CALLER, ("persona", "language"), "German", None, "invalid"),
        ("caller", CALLER, ("instructions",), "é" * 2048, "é" * 2048 + "x", "too_long"),
        ("caller", CALLER, ("limits", "minutes"), 10, 11, "out_of_range"),
        ("caller", CALLER, ("limits", "turns"), 1, 0, "out_of_range"),
        ("caller", CALLER, ("successCriteria",), ["c"] * 10, ["c"] * 11, "too_long"),
        ("caller", CALLER, ("judges",), CALLER["judges"], [], "too_short"),
        ("caller", CALLER, ("judges",), CALLER["judges"], CALLER["judges"] * 2, "duplicate"),
        ("dataset", DATASET, ("cases",), [CASE] * 200, [CASE] * 201, "too_long"),
        ("dataset", DATASET, ("cases", 0, "turns"), ["t"] * 50, ["t"] * 51, "too_long"),
        ("dataset", DATASET, ("cases", 0, "expectedOutcome"), "o" * 1000, "o" * 1001, "too_long"),
        ("dataset", DATASET, ("madeUp",), True, False, "not_allowed"),
        ("judge", JUDGE, ("rubric",), "r" * 8192, "r" * 8193, "too_long"),
        ("judge", JUDGE, ("gateThreshold",), 80, 79, "out_of_range"),
        ("judge", JUDGE, ("gateThreshold",), 100, 101, "out_of_range"),
        ("judge", HANDOVER_JUDGE, ("maxHandovers",), 10, 11, "out_of_range"),
        ("judge", TURN_TAKING_JUDGE, ("answerMs",), 30_000, 30_100, "out_of_range"),
        ("judge", TURN_TAKING_JUDGE, ("stopMs",), 100, 0, "out_of_range"),
        ("judge", TURN_TAKING_JUDGE, ("overlapMs",), 200, 250, "invalid"),
        ("judge", TURN_TAKING_JUDGE, ("scale",), "pass_fail", "one_to_five", "not_allowed"),
        ("judge", TURN_TAKING_JUDGE, ("appliesTo",), "callers", "both", "not_allowed"),
        ("judge", TURN_TAKING_JUDGE, ("channels",), "voice", "both", "not_allowed"),
    ],
)
def test_a_value_beyond_its_limit_is_refused(kind, document, path, allowed, refused, code):
    parse(kind, changed(document, path, allowed))
    field = ".".join(map(str, path))
    assert refusal(kind, changed(document, path, refused)) == ((field, code),)


def test_a_refusal_never_repeats_what_was_sent():
    private = "synthetic-private-text"
    assert refusal("judge", HANDOVER_JUDGE | {"rubric": private}) == (("", "unknown"),)
    assert refusal("judge", TOOL_USE_JUDGE | {"model": private}) == (("", "unknown"),)
    assert refusal("judge", JUDGE | {"type": private}) == (("type", "not_allowed"),)
    assert refusal("judge", {"name": private}) == (("type", "missing"),)
    assert refusal("caller", changed(CALLER, ("limits", private), 1)) == (("limits", "unknown"),)
    assert refusal("caller", private) == (("", "invalid"),)
    with pytest.raises(EvaluationRefused) as caught:
        parse("caller", CALLER | {"channel": private})
    assert private not in repr(caught.value) + str(caught.value.__cause__)


def test_a_threshold_is_always_stored():
    document = {key: value for key, value in JUDGE.items() if key != "gateThreshold"}
    assert parse("judge", document).gate_threshold == 95


def test_only_a_judge_that_ignores_failed_calls_says_so():
    # Judges stored before the switch existed count failed calls, and stay as they are.
    assert parse("judge", TOOL_USE_JUDGE).failed_calls_fail is True
    assert dump(parse("judge", TOOL_USE_JUDGE | {"failedCallsFail": True})) == TOOL_USE_JUDGE
    ignoring = TOOL_USE_JUDGE | {"failedCallsFail": False}
    assert dump(parse("judge", ignoring)) == ignoring


def test_only_a_caller_with_a_language_says_so():
    assert dump(parse("caller", CALLER)) == CALLER
    german = changed(CALLER, ("persona", "language"), "German")
    assert dump(parse("caller", german)) == german


def test_only_a_call_says_its_channel_so_older_items_keep_their_form():
    caller = {"id": f"caller-{5:032x}", "version": 1}
    text = CallerItem.model_validate({"position": 0, "simulatedCaller": caller})
    stored = text.model_dump(mode="json", by_alias=True)
    assert "channel" not in stored and CallerItem.model_validate(stored) == text
    call = CallerItem.model_validate(stored | {"channel": "voice"})
    assert call.model_dump(mode="json", by_alias=True) == stored | {"channel": "voice"}


TIME = {
    "turn": 1,
    "answerMs": 8400,
    "firstSoundMs": 1900,
    "handover": True,
    "estimated": False,
}


@pytest.mark.parametrize("kind", [CallerItem, TryItem])
def test_an_ended_call_keeps_the_times_to_its_answers_and_an_older_one_its_form(kind):
    caller = {"id": f"caller-{'c' * 32}", "version": 1}
    older = {"position": 0, "simulatedCaller": caller, "channel": "voice", "caller": "eval-1"}
    older |= {"state": "finished", "ending": "goal_reached", "endedAt": NOW, "startedAt": NOW}
    stored = kind.model_validate(older).model_dump(by_alias=True)
    assert not {"answers", "untimed"} & stored.keys()
    assert kind.model_validate(stored).answers is None

    for answers, untimed in [([TIME], 1), ([], 50), ([TIME] * 100, 0)]:
        timed = older | {"answers": answers, "untimed": untimed}
        assert kind.model_validate(timed).model_dump(by_alias=True)["answers"] == answers
    unknown = {name: value for name, value in TIME.items() if name != "firstSoundMs"}
    kind.model_validate(older | {"answers": [unknown], "untimed": 0})
    for wrong in [
        {"answers": [TIME]},
        {"untimed": 1},
        {"answers": [TIME] * 101, "untimed": 0},
        {"answers": [TIME], "untimed": 51},
        {"answers": [TIME], "untimed": 0, "channel": None},
        {"answers": [TIME], "untimed": 0, "endedAt": None},
        *(
            {"answers": [TIME | changes], "untimed": 0}
            for changes in [
                {"turn": 0},
                {"turn": 51},
                {"answerMs": 3_600_001},
                {"answerMs": -1},
                {"answerMs": 1.5},
                {"firstSoundMs": 8401},
                {"firstSoundMs": -1},
                {"handover": None},
                {"words": "Planted"},
            ]
        ),
    ]:
        with pytest.raises(ValidationError):
            kind.model_validate(older | wrong)


def test_a_part_of_a_call_keeps_its_stretches_and_an_older_one_its_form():
    def part(*stretches):
        kept = [
            {
                "startedAt": NOW + timedelta(seconds=start),
                "stoppedAt": NOW + timedelta(seconds=stop),
                "words": words,
            }
            for start, stop, words in stretches
        ]
        return old | {"stretches": kept}

    old = {"run": 1, "position": 0, "turn": 1, "speaker": "agent", "text": "On Friday."}
    times = {"at": NOW, "startedAt": NOW, "stoppedAt": NOW + timedelta(seconds=4)}
    assert "stretches" not in dump(Message.model_validate(old | {"at": NOW}))
    old |= times
    assert "stretches" not in dump(Message.model_validate(old))
    kept = Message.model_validate(part((0, 1, 0), (2, 4, 2)))
    assert [stretch["words"] for stretch in dump(kept)["stretches"]] == [0, 2]
    for wrong in (
        [],
        [(0, 3, 0)],
        [(1, 4, 0)],
        [(0, 2, 0), (1, 4, 1)],
        [(0, 1, 1), (2, 4, 0)],
        [(0, 1, 1), (2, 4, 2)],
        [(0, 1, 0), (2, 4, 3)],
    ):
        with pytest.raises(ValidationError):
            Message.model_validate(part(*wrong))
    without = {key: value for key, value in part((0, 4, 0)).items() if key not in times}
    with pytest.raises(ValidationError):
        Message.model_validate(without | {"at": NOW})


SCORED = {
    "id": "run-1",
    "number": 1,
    "state": "finished",
    "revisionId": "made-up-revision",
    "revisionNumber": 4,
    "datasets": [{"id": f"dataset-{1:032x}", "version": 1}],
    "judges": [{"id": f"judge-{1:032x}", "version": 1}],
    "startedAt": NOW,
    "endedAt": NOW,
    "judgedAt": NOW,
    "startedBy": "made-up-editor-id",
    "startedByName": "Made-up Editor",
    "purpose": "quality",
    "counts": {"waiting": 0, "running": 0, "finished": 1, "failed": 0, "cancelled": 0},
    "items": [
        {"position": 0, "datasetId": f"dataset-{1:032x}", "datasetVersion": 1, "case": 0}
        | {"state": "finished"}
    ],
}
FIGURES = {"passRate": 90, "responseMs": 1900, "voiceTurns": 20}


def test_only_a_run_with_numbers_says_so_and_older_runs_keep_their_form():
    older = Run.model_validate(SCORED)
    assert "figures" not in older.model_dump(mode="json", by_alias=True)
    run = Run.model_validate(SCORED | {"figures": FIGURES})
    assert run.model_dump(mode="json", by_alias=True)["figures"] == FIGURES


@pytest.mark.parametrize(
    "fields",
    [
        {"figures": FIGURES | {"voiceTurns": 19}},
        {"figures": FIGURES | {"responseMs": None}},
        {"figures": FIGURES, "judgedAt": None},
        {"figures": FIGURES, "purpose": None},
        {"figures": FIGURES, "state": "cancelled"},
    ],
)
def test_numbers_that_dont_fit_the_run_are_damage(fields):
    with pytest.raises(ValueError, match="invalid_run_figures"):
        Run.model_validate(SCORED | fields)


OWN, OTHER = "a" * 32, "b" * 32


def one_call(*, recordings=None, **item):
    """One call of a caller as it is stored."""
    fields = {} if recordings is None else {"recordings": recordings}
    at = datetime(2026, 1, 1, tzinfo=UTC)
    call = {
        "simulatedCaller": {"id": "caller-" + "0" * 32, "version": 1},
        "startedAt": at,
        "caller": "made-up-place",
        "channel": "voice",
    }
    return {
        "id": "try-1",
        "number": 1,
        "revisionId": "made-up-revision",
        "revisionNumber": 1,
        "startedAt": at,
        "startedBy": "made-up-editor-id",
        "startedByName": "Made-up Editor",
        "activeAt": at,
        "counts": {"waiting": 0, "running": 1, "finished": 0, "failed": 0, "cancelled": 0},
        "items": [call | item],
    } | fields


def test_a_call_names_only_a_recording_of_its_own():
    for fields in ({}, {"recordings": OWN}):
        stored = CallerTry.model_validate(one_call(**fields)).model_dump(mode="json", by_alias=True)
        assert stored.get("recordings") == fields.get("recordings")
        assert "recording" not in stored["items"][0]
    call = CallerTry.model_validate(one_call(recordings=OWN, recording=f"r_{OWN}_{OTHER}"))
    assert call.item.recording == f"r_{OWN}_{OTHER}"
    for damaged in (
        {"recording": f"r_{OWN}_{OTHER}"},
        {"recordings": OTHER, "recording": f"r_{OWN}_{OTHER}"},
        {"recordings": OWN, "recording": f"t_{OWN}"},
        {"recordings": "1"},
        {"recordings": OWN, "channel": None},
    ):
        with pytest.raises(ValidationError):
            CallerTry.model_validate(one_call(**damaged))
    with pytest.raises(ValidationError):
        call.changed(recordings=OTHER)


def test_a_run_names_only_recordings_of_its_own_calls():
    caller = {"id": f"caller-{5:032x}", "version": 1}
    names = [caller | {"name": "Made-up caller", "judges": SCORED["judges"]}]

    def run(*items, **fields):
        done = {"simulatedCaller": caller, "state": "finished", "ending": "gave_up"}
        items = [done | {"position": place} | item for place, item in enumerate(items)]
        counts = SCORED["counts"] | {"finished": len(items)}
        return SCORED | {"callers": names, "items": items, "counts": counts} | fields

    call, own = {"channel": "voice"}, {"recording": f"r_{OWN}_{OTHER}"}
    before = Run.model_validate(run({}, call)).model_dump(mode="json", by_alias=True)
    assert "recordings" not in before
    assert not any("recording" in item for item in before["items"])
    recorded = Run.model_validate(run({}, call | own, call, recordings=OWN))
    stored = recorded.model_dump(mode="json", by_alias=True)
    assert stored["recordings"] == OWN
    assert [item.get("recording") for item in stored["items"]] == [None, own["recording"], None]
    assert Run.model_validate_json(json.dumps(stored)) == recorded
    for damaged in (
        run({}, call | own),
        run({}, call | own, recordings=OTHER),
        run(own, call, recordings=OWN),
        run({}, recordings=OWN),
        run({}, call, recordings=OWN, purpose=None),
        run({}, call, recordings="1"),
        run({}, call | {"recording": f"t_{OWN}"}, recordings=OWN),
        SCORED | {"recordings": OWN},
    ):
        with pytest.raises(ValidationError):
            Run.model_validate(damaged)
