"""The waiting times of the Overview card and of one conversation."""

import pytest

from management_app.services.audible_latency import card, conversation

pytestmark = pytest.mark.quick


def counts(turns=0, p50=1200, p95=1900, p99=2600, voice=5):
    timed = {"turns": turns, "estimated": 0, "p50Ms": p50, "p95Ms": p95, "p99Ms": p99}
    return {
        "byChannel": {"text": 3} | ({"voice": voice} if voice else {}),
        "latency": {"audible": timed if turns else None, "reply": None},
    }


def texts(shown):
    return [row["text"] for row in shown["percentiles"]]


@pytest.mark.parametrize(
    ("current", "explanation"),
    [
        (counts(0, voice=0), "No voice calls in this period"),
        (counts(0), "Needs at least 20 voice turns"),
        (counts(19), "Needs at least 20 voice turns"),
    ],
)
def test_too_few_turns_show_no_value_and_say_why(current, explanation):
    shown = card(current, counts(100))
    assert (shown["value"], shown["explanation"]) == ("—", explanation)
    assert shown["amount"] == shown["direction"] == "" and shown["percentiles"] == []


@pytest.mark.parametrize("turns", [20, 99])
def test_only_p99_waits_for_a_hundred_turns(turns):
    shown = card(counts(turns), counts(20))
    assert shown["value"] == "1.9 s"
    assert texts(shown) == ["p50 1.2 s", "p95 1.9 s", "p99 — · needs at least 100 voice turns"]
    assert shown["percentiles"][2] | {"text": ""} == {"text": "", "percent": 0, "above": False}
    # The hidden p99 of 2.6 s must not stretch the scale either.
    assert shown["marker"] == 100


def test_all_percentiles_share_one_scale_with_the_target():
    shown = card(counts(100), counts(20))
    assert texts(shown) == ["p50 1.2 s", "p95 1.9 s", "p99 2.6 s · above target"]
    assert [row["above"] for row in shown["percentiles"]] == [False, False, True]
    assert [row["percent"] for row in shown["percentiles"]] == pytest.approx(
        [100 * 1.2 / 2.6, 100 * 1.9 / 2.6, 100]
    )
    assert shown["marker"] == pytest.approx(100 * 2 / 2.6)


def test_only_a_value_above_the_target_is_marked():
    marks = [row["above"] for row in card(counts(100, 1999, 2000, 2001), counts())["percentiles"]]
    assert marks == [False, False, True]


@pytest.mark.parametrize(
    ("before", "expected"),
    [
        (counts(0), ("", "No earlier data", "")),
        (counts(19), ("", "No earlier data", "")),
        (counts(20, p95=2200), ("down", "0.3 s", "better")),
        (counts(20, p95=1600), ("up", "0.3 s", "worse")),
        (counts(20, p95=1950), ("down", "0.1 s", "better")),
        (counts(20, p95=1949), ("", "No change", "")),
        (counts(20, p95=1851), ("", "No change", "")),
    ],
)
def test_a_shorter_wait_is_better_and_a_rounded_zero_is_no_change(before, expected):
    shown = card(counts(100), before)
    assert (shown["direction"], shown["amount"], shown["judgement"]) == expected


@pytest.mark.parametrize("missing", [0, 1])
def test_a_missing_latency_in_either_answer_is_no_card(missing):
    answers = [counts(100), counts(100)]
    del answers[missing]["latency"]
    assert card(*answers) is None


@pytest.mark.parametrize(
    ("latency", "expected"),
    [
        (None, ("—", False)),
        ({"audible": None, "reply": {"p95Ms": 9000}}, ("—", False)),
        ({"audible": {"turns": 1, "p95Ms": 2000}, "reply": None}, ("2.0 s", False)),
        ({"audible": {"turns": 1, "p95Ms": 2600}, "reply": None}, ("2.6 s", True)),
    ],
)
def test_one_conversation_needs_no_minimum_of_turns(latency, expected):
    assert conversation(latency) == expected
