"""The approval on Releases: the owner asks for it, and an approver decides.

The server decides who may do what. A decision names the request that was on screen, and an
answer that never came is read, not sent again.
"""

from collections.abc import AsyncIterator
from typing import Any

import reflex as rx

from management_app.services.configuration_publication import plain_note
from management_app.services.issue_wording import sentences
from management_app.services.release_approval import REASON_LIMIT
from management_app.state.draft_review import DRAFTS, STATUS, DraftReviewState
from management_app.state.drafts import DraftState
from management_app.state.editor_draft import Document
from management_app.state.release_card import Refused, ReleaseCardState

DECISION = "approval-result"
OUTCOMES = {"approve": "You approved this draft.", "reject": "You rejected this draft."}
KEPT = "Your decision wasn't saved."


class ReleaseApprovalState(rx.State):
    busy: bool = False
    asking: bool = False
    # Why the last decision did nothing, or that its result isn't known.
    refusal: str = ""
    status: str = ""
    # Only on this page, for one draft, until the rejection is sent.
    reason: str = ""
    reason_edit: int = 0
    reason_reset: int = 0

    @rx.var
    def reason_count(self) -> str:
        return f"{len(plain_note(self.reason))} of {REASON_LIMIT} characters"

    @rx.var
    def reason_long(self) -> bool:
        return len(plain_note(self.reason)) > REASON_LIMIT

    def _drop(self) -> None:
        self.asking, self.refusal, self.status = False, "", ""
        self.reason, self.reason_edit = "", 0
        self.reason_reset += 1

    @rx.event
    def write_reason(self, text: str, edit_id: int, reset_id: int) -> None:
        if reset_id == self.reason_reset:
            self.reason, self.reason_edit = text, edit_id

    @rx.event
    def ask(self, asking: bool) -> None:
        if not self.busy:
            self.asking, self.refusal, self.status = asking, "", ""

    @rx.event
    async def request_review(self) -> AsyncIterator[Any]:
        """Ask for the approval of the checked draft."""
        review = await self.get_state(DraftReviewState)
        card = await self.get_state(ReleaseCardState)
        if (
            card.busy
            or not card._versions
            or card.request_reason
            or review.approval["state"] == "free"
            or not (review.own and review.live)
        ):
            return
        card.busy, card.refusal, card.status = True, "", ""
        yield
        try:
            response = await card._send({"action": "request-review"})
            code = response.status_code
            body = response.json() if code in (413, 422) else {}
        except Refused:
            card._refuse()
            return
        except Exception:
            code, body = 0, {}
        if code == 200:
            await review._read_rows()
            await review._read()
            await card._check(review)
            card.status, card.busy = "Review requested.", False
            yield DraftState.refresh
            return
        if code == 409:
            message = "Your draft or live changed. No review was requested. Look at the new check."
        elif code in (413, 422):
            message = card._why("No review was requested.", body)
        else:
            message = ""
        async for event in card._again(review, message, "sent for review"):
            yield event

    @rx.event
    async def decide(self, decision: str) -> AsyncIterator[Any]:
        """Approve or reject the content on screen."""
        review = await self.get_state(DraftReviewState)
        if self.busy or not review.can_decide or decision not in OUTCOMES:
            return
        command: Document = {"decision": decision, **review._ticket}
        if decision == "reject":
            if self.reason_long:
                return
            if reason := plain_note(self.reason):
                command["reason"] = reason
        self.busy, self.refusal, self.status = True, "", ""
        yield
        try:
            _drafts, services = await review._host()
            session = self.router.session
            response = await services.request(
                session.session_id,
                session.client_token,
                "PUT",
                path=f"{DRAFTS}/{review.selected}/decision",
                graph=command,
            )
            code = response.status_code
            body = response.json() if code == 422 else {}
        except Exception:
            code, body = 0, {}
        if code == 422:
            # The request is still open, so the dialog and its text stay.
            self.refusal = " ".join([KEPT, *sentences(body.get("errors", []))])
            self.busy = False
            return
        await review._read_rows()
        await review._read()
        self._drop()
        if code == 200:
            self.status = OUTCOMES[decision]
        elif code in (401, 403):
            self.refusal = f"{KEPT} You aren't allowed to decide about this draft."
        elif code == 409:
            self.refusal = f"{KEPT} Someone else decided first, or the draft changed."
        else:
            self.refusal = (
                "It isn't known whether your decision was saved. This is what is saved now. "
                "Nothing is sent again by itself."
            )
        self.busy = False
        if not review.live:
            review.status = self.status or self.refusal
        # The buttons that started this are gone.
        yield rx.set_focus(DECISION if review.live else STATUS)
