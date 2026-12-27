"""What an approval covers, what ends it, and that a refused reason is never repeated."""

from datetime import UTC, datetime, timedelta

import pytest

from management_app.services import release_approval as rules

NOW = datetime(2030, 1, 1, tzinfo=UTC)
OPERATION = "2030-01-01-" + "a" * 32
GRAPH = {"agents": [{"prompt": "One"}]}
CONTENT = rules.content_digest("d1", "revision-1", '"live"', GRAPH)


def approval(state):
    request = rules.requested(OPERATION, NOW, CONTENT)
    if state == "requested":
        return request
    if state == "ended":
        return rules.after_change(request, "0" * 64, updated=False)
    decision = "approve" if state == "approved" else "reject"
    return rules.decided(request, decision, "Mara", NOW, "" if decision == "approve" else "Why")


@pytest.mark.parametrize("updated", [False, True], ids=["edit", "update"])
@pytest.mark.parametrize("state", ["requested", "approved"])
def test_a_change_ends_an_open_request_and_an_approval(state, updated):
    before = approval(state)
    after = rules.after_change(before, "0" * 64, updated=updated)
    assert after.state == "ended"
    assert after.ended.what == ("request" if state == "requested" else "approval")
    assert after.ended.by == ("update" if updated else "edit")


@pytest.mark.parametrize("state", ["rejected", "ended"])
def test_a_change_leaves_a_rejection_and_an_ended_request(state):
    before = approval(state)
    assert rules.after_change(before, "0" * 64, updated=True) is before


def test_the_same_content_ends_nothing():
    before = approval("approved")
    assert rules.after_change(before, CONTENT, updated=False) is before


def test_the_digest_covers_draft_base_and_content():
    others = {
        rules.content_digest("d2", "revision-1", '"live"', GRAPH),
        rules.content_digest("d1", "revision-2", '"live"', GRAPH),
        rules.content_digest("d1", "revision-1", '"next"', GRAPH),
        rules.content_digest("d1", "revision-1", '"live"', {"agents": [{"prompt": "Two"}]}),
    }
    assert len(others | {CONTENT}) == 5


def test_a_status_offers_the_decision_only_when_told_to():
    assert rules.status(None) == {"required": True, "state": "none"}
    request = approval("requested")
    assert not {"request", "operation"} & rules.status(request).keys()
    offered = rules.status(request, operation="2030-01-01-" + "b" * 32)
    assert offered["request"] == OPERATION and offered["operation"].endswith("b")
    assert rules.status(approval("rejected"))["reason"] == "Why"
    assert "Why" not in repr(approval("rejected"))


@pytest.mark.parametrize("approve", [False, True], ids=["request", "approval"])
def test_a_lost_approval_names_who_approved_and_when(approve):
    before, decision = approval("requested"), NOW + timedelta(hours=2)
    if approve:
        before = rules.decided(before, "approve", "Mara", decision, "")
    shown = rules.described(rules.status(rules.after_change(before, "0" * 64, updated=False)))
    assert shown["state"] == "ended" and shown["who"] == ("Mara" if approve else "")
    assert datetime.fromisoformat(shown["at"]) == (decision if approve else NOW)


def test_an_approval_can_only_be_required_with_a_role():
    with pytest.raises(ValueError, match="approval_needs_role"):
        rules.ApprovalPolicy(required=True)
