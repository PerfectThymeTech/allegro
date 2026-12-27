"""The approval on Releases: when the owner may ask, and what a decision sends and then shows."""

import asyncio

import httpx
import pytest

from tests.unit.test_draft_review_state import MINE, THEIRS, VIEW, drain, opened
from tests.unit.test_release_card_state import Card, checked

THEIR_DETAIL = f"/draft/v1/drafts/{THEIRS['id']}"
TICKET = {"request": "r" * 32, "operation": "synthetic-decision"}


def approval(state: str, **values) -> dict:
    return {"approval": {"required": True, "state": state, **values}}


DECIDED = {"decidedBy": "Grace Example", "decidedAt": "2026-12-27T08:00:00Z"}


class Approval(Card):
    def review(self, **values) -> None:
        """Open a colleague's draft whose approval this user may decide."""
        self.answers["/draft/v1/drafts"] = {"drafts": [THEIRS]}
        self.answers["/v2/revisions"] = {"revisions": self.releases.revisions, "next": None}
        self.theirs(**(values or approval("requested", **TICKET)))
        asyncio.run(drain(self.state.load()))
        asyncio.run(drain(self.state.open(THEIRS["id"])))

    def theirs(self, **values) -> None:
        self.answers[THEIR_DETAIL] = opened("agents:one", draft=THEIRS, **values)

    def request(self) -> list:
        return asyncio.run(drain(self.approval.request_review()))

    def decide(self, decision: str) -> list:
        return asyncio.run(drain(self.approval.decide(decision)))


@pytest.fixture
def page(monkeypatch):
    return Approval(monkeypatch)


def test_without_the_setting_no_approval_is_needed_and_none_can_be_requested(page):
    page.start()
    assert page.state.approval["state"] == "free" and page.card.reason == ""
    page.request()
    assert page.commands == []


def test_a_draft_needs_the_approval_before_it_can_be_published(page):
    page.start(**approval("none"))
    assert page.card.reason == "An approval is needed first."
    page.publish()
    assert page.commands == []
    page.start(**approval("approved", **DECIDED))
    assert page.card.reason == "" and page.state.approval["who"] == "Grace Example"


@pytest.mark.parametrize(
    "values",
    [
        {"blockers": [{"path": "agents[0].prompt", "rule_id": "enabled_prompt"}]},
        {"updateRequired": True},
        approval("requested"),
        approval("approved", **DECIDED),
    ],
)
def test_a_review_cannot_be_requested_now_and_the_button_says_why(page, values):
    page.start(**(approval("none") | values))
    assert page.card.request_reason
    page.request()
    assert page.commands == []


def test_unsaved_edits_stop_a_request(page):
    page.studio.dirty = True
    page.start(**approval("none"))
    assert "unsaved" in page.card.request_reason
    page.request()
    assert page.commands == []


def test_a_request_is_sent_once_with_the_checked_version(page):
    page.start(**approval("none"))
    assert page.card.request_reason == ""
    page.answers["/draft/v1/review"] = checked(**approval("requested"))
    page.request()
    assert page.commands == [VIEW | {"action": "request-review"}]
    assert page.card.status == "Review requested." and page.card.request_reason
    assert page.state.approval["state"] == "requested"


@pytest.mark.parametrize("answer", [(409, {}), httpx.ReadTimeout("synthetic")])
def test_an_unclear_request_is_read_and_not_sent_again(page, answer):
    page.start(**approval("none"))
    page.put = answer
    page.answers["/draft/v1/review"] = checked(**approval("requested"))
    page.request()
    assert len(page.commands) == 1 and page.card.refusal
    assert page.state.approval["state"] == "requested"


def test_only_a_draft_that_the_server_lets_them_decide_has_the_actions(page):
    page.review(**approval("requested"))
    assert not page.state.can_decide
    page.decide("approve")
    assert page.commands == []
    page.review()
    assert page.state.can_decide


def test_a_rejection_sends_the_reason_and_shows_the_result(page):
    page.review()
    page.approval.ask(True)
    page.approval.write_reason("Too long.", 1, page.approval.reason_reset)
    page.theirs(**approval("rejected", reason="Too long.", **DECIDED))
    page.decide("reject")
    assert page.commands == [{"decision": "reject", "reason": "Too long.", **TICKET}]
    assert not page.approval.asking and page.approval.reason == ""
    assert not page.state.can_decide and page.state.approval["reason"] == "Too long."


def test_a_refused_reason_keeps_the_dialog_and_the_text(page):
    page.review()
    page.approval.ask(True)
    page.approval.write_reason("x" * 501, 1, page.approval.reason_reset)
    page.decide("reject")
    assert page.commands == [] and page.approval.reason_long
    page.approval.write_reason("Refused text", 2, page.approval.reason_reset)
    page.put = (422, {"errors": []})
    page.decide("reject")
    assert page.approval.asking and page.approval.reason == "Refused text"
    assert page.approval.refusal and page.state.can_decide


@pytest.mark.parametrize("answer", [(409, {}), (403, {}), httpx.ReadTimeout("synthetic")])
def test_the_second_approver_sees_the_result_of_the_first(page, answer):
    page.review()
    page.put = answer
    page.theirs(**approval("approved", **DECIDED))
    page.decide("reject")
    assert len(page.commands) == 1 and page.approval.refusal
    assert page.state.approval["who"] == "Grace Example" and not page.state.can_decide


def test_a_reason_is_dropped_with_the_draft_it_was_written_for(page):
    page.review()
    page.approval.write_reason("For this draft", 1, page.approval.reason_reset)
    page.answers["/draft/v1/drafts"] = {"drafts": [MINE, THEIRS]}
    page.start(**approval("none"))
    assert page.approval.reason == "" and not page.state.can_decide


@pytest.mark.parametrize("listed", [True, False])
def test_a_notification_opens_its_draft_or_says_that_it_ended(page, monkeypatch, listed):
    page.review()
    monkeypatch.setattr(type(page.state), "_linked", lambda state: THEIRS["id"])
    if not listed:
        page.answers["/draft/v1/drafts"] = {"drafts": []}
        page.answers[THEIR_DETAIL] = {"state": "published", "revision": 4}
    asyncio.run(drain(page.state.load()))
    assert page.state.selected == THEIRS["id"]
    assert bool(page.state.changes) is listed and bool(page.state.ended) is not listed


def test_a_waiting_draft_says_so_in_the_list(page):
    page.answers["/draft/v1/drafts"] = {"drafts": [THEIRS | {"state": "requested"}]}
    asyncio.run(drain(page.state.load()))
    assert "Waiting for approval" in page.state.rows[0]["count"]
