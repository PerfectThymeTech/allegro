"""What needs attention: when each item appears, who sees it, and what a failed check changes."""

import pytest

from management_app.services.attention import (
    OFF,
    QUALITY,
    REACHABILITY,
    VOICE,
    Card,
    Check,
    FailedQuality,
    Unreachable,
    card,
    checked,
)

EDITOR, TESTER, BOTH = ["studio"], ["overview"], ["studio", "test"]


def status(called, *, checked_at="2026-12-10T10:00:00Z", reachable=True, outcome="success"):
    return {
        "runtime": {"reachable": reachable, "checkedAt": checked_at},
        "status": {"voice": {"lastCallAt": called, "lastCallOutcome": outcome}},
    }


@pytest.mark.parametrize(
    ("names", "title", "detail"),
    [
        (["Billing"], "1 community can't be reached", "Billing · Live"),
        (
            ["A", "Unnamed community", "C"],
            "3 communities can't be reached",
            "A, Unnamed community, C · Live",
        ),
        (list("ABCDE"), "5 communities can't be reached", "A, B, C and 2 more · Live"),
    ],
)
def test_unreachable_communities_are_counted_and_at_most_three_are_named(names, title, detail):
    item = checked(REACHABILITY, Unreachable(tuple(names), "Live")).item
    assert (item["title"], item["detail"]) == (title, detail)


def test_reachable_communities_need_no_attention():
    assert checked(REACHABILITY, Unreachable((), "Live")) == Check(True)


@pytest.mark.parametrize(
    ("called", "outcome", "title"),
    [
        ("2026-12-07T10:00:01Z", "success", None),
        ("2026-12-07T10:00:00Z", "success", "No voice call for 3 days"),
        ("2026-12-07T10:00:01Z", "failure", None),
        (None, None, "No voice call yet"),
    ],
)
def test_a_voice_call_is_missing_after_72_hours_or_when_there_was_none(called, outcome, title):
    check = checked(VOICE, status(called, outcome=outcome))
    assert (check.answered, check.item and check.item["title"]) == (True, title)


@pytest.mark.parametrize(
    "found",
    [
        None,
        status("not-a-time"),
        status("2026-12-07T10:00:00Z", checked_at=""),
        status(None, reachable=False),
        {"runtime": {"reachable": True}},
    ],
)
def test_without_a_usable_status_the_voice_check_has_failed(found):
    assert checked(VOICE, found) == Check(problem="failed")


def test_a_person_sees_only_items_whose_page_they_may_open():
    checks = {
        VOICE: checked(VOICE, status(None)),
        REACHABILITY: checked(REACHABILITY, Unreachable(("Billing",), "Live")),
    }
    assert [item["key"] for item in card(BOTH, checks).items] == [REACHABILITY, VOICE]
    assert [item["key"] for item in card(EDITOR, checks).items] == [REACHABILITY]
    assert card(TESTER, checks) == card(TESTER, {}) == Card([])


def test_a_missing_answer_is_said_and_never_hides_the_others():
    found = checked(REACHABILITY, Unreachable(("Billing",), "Live"))
    failed = Check(problem="failed")
    assert card(BOTH, {REACHABILITY: found}) == Card([], loading=True)
    assert card(BOTH, {REACHABILITY: found, VOICE: failed}) == Card([found.item], incomplete=True)
    assert card(BOTH, {REACHABILITY: failed, VOICE: failed}).error == "Checks unavailable"
    earlier = found._replace(problem="late")
    assert card(EDITOR, {REACHABILITY: earlier}) == Card([found.item], incomplete=True)


@pytest.mark.parametrize(
    ("failed", "title", "detail"),
    [
        (FailedQuality(live="R13"), "The live version fails the gate", "R13"),
        (FailedQuality(draft="R14"), "Your draft fails the gate", "Draft R14"),
        (
            FailedQuality("R13", "R14"),
            "The live version and your draft fail the gate",
            "R13 · Draft R14",
        ),
    ],
)
def test_one_line_names_what_fails_the_gate(failed, title, detail):
    item = checked(QUALITY, failed).item
    assert (item["title"], item["detail"], item["key"]) == (title, detail, QUALITY)
    assert checked(QUALITY, FailedQuality()).item is None


def test_a_host_without_evaluation_has_no_quality_check():
    assert card(["quality"], {QUALITY: OFF}) == Card([])
