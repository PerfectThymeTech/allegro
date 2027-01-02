"""The AI review of the selected agent's prompt on the Instructions tab.

The review lives only here, until the page is left. None of its texts is stored or logged.
"""

import json
from copy import deepcopy
from typing import Any, Final, TypedDict

import reflex as rx
from reflex.event import EventSpec

from management_app.adapters.judge_client import JudgeFailed
from management_app.models.evaluation import EvaluationRefused
from management_app.services.evaluation import Actor
from management_app.services.prompt_review import PromptReviews
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.editor_draft import Document
from management_app.state.evaluation_page import actor_of, app_state
from management_app.state.judge_try import REFUSED

START: Final = "prompt-review-start"
REVIEWING: Final = "Reviewing the prompt… You can go on editing."
REVIEW_REFUSED: Final = {
    "capacity_unavailable": REFUSED["busy"],
    "time_limit": "The review took longer than 30 seconds. Try again.",
    "limit_reached": REFUSED["limit_reached"],
    "too_long": "The texts that this agent receives are too long for a review.",
    "unusable_answer": "The model gave no usable review. Try again.",
    "unavailable": REFUSED["unavailable"],
}


class Card(TypedDict):
    id: str
    important: bool
    title: str
    reason: str
    description: bool
    passage: str
    new_text: str


class View(TypedDict):
    # Why no review can start, and whether one runs.
    off: str
    running: bool
    message: str
    problem: str
    summary: str
    cards: list[Card]


def _refused(error: Exception) -> str:
    if isinstance(error, EvaluationRefused) and error.problems:
        labels = ", ".join(label for label, _ in error.problems)
        return f"Nothing was sent. This seems to contain a secret: {labels}. Remove it first."
    code = error.code if isinstance(error, (EvaluationRefused, JudgeFailed)) else ""
    return REVIEW_REFUSED.get(code, REVIEW_REFUSED["unavailable"])


def _service() -> PromptReviews | None:
    return getattr(app_state(), "prompt_reviews", None)


def _allowed(session: Any) -> tuple[PromptReviews, Actor]:
    """The service and the editor, checked before the review and after it."""
    actor, service = actor_of(app_state(), session, mutation=True), _service()
    if service is None:
        raise EvaluationRefused("unavailable")
    return service, actor


def _focus(identifier: str, *, lost: bool = False) -> EventSpec:
    """Move the focus. With `lost`, only if the control that had it is gone."""
    unless = "document.activeElement !== document.body || " if lost else ""
    find = f"document.getElementById({json.dumps(identifier)})?.focus()"
    return rx.call_script(f"requestAnimationFrame(() => {{ {unless}{find} }})")


class PromptReviewState(Editor):
    _reviewed_agent: str = ""
    _reviewed_draft: str = ""
    _running: bool = False
    _message: str = ""
    _problem: str = ""
    _summary: str = ""
    _suggestions: list[dict[str, Any]] = []
    # A late answer for an earlier click, a cancelled review or an earlier visit changes nothing.
    _review_number: int = 0

    def _agent(self) -> Document | None:
        """The selected agent with its unsaved edits, only for an editor."""
        if not self.authorized or self._draft is None:
            return None
        agents = self._draft.graph["agents"]
        return next((a for a in agents if a["agentId"] == self.selected_agent_id), None)

    def _reviewed(self) -> Document | None:
        """The agent of the review while it is selected, in the draft that was open at the click."""
        agent = self._agent()
        if agent is None or self._draft is None or self._draft._identity != self._reviewed_draft:
            return None
        return agent if agent["agentId"] == self._reviewed_agent else None

    def _renew(self, message: str = "", *, running: bool = False) -> None:
        """Forget the review before, for the selected agent."""
        self._review_number += 1
        self._reviewed_agent = self.selected_agent_id
        self._reviewed_draft = self._draft._identity if self._draft else ""
        self._running, self._message, self._problem = running, message, ""
        self._summary, self._suggestions = "", []

    @rx.event
    def leave_review(self) -> None:
        if service := _service():
            service.cancel(self.router.session.client_token)
        self._renew()

    @rx.event
    def cancel_review(self) -> EventSpec | None:
        if not self._running:
            return None
        self.leave_review()
        self._message = "Review cancelled."
        return _focus(START)

    # In the background, so that the editor can go on typing.
    @rx.event(background=True)
    async def review_prompt(self) -> Any:
        """Ask for one review of the draft as it is now."""
        async with self:
            agent = self._agent()
            if agent is None or self._draft is None or not agent["prompt"].strip():
                return None
            if self._running and self._reviewed():
                return None
            self._renew(REVIEWING, running=True)
            number, session = self._review_number, self.router.session
            page, agent_id = session.client_token, self.selected_agent_id
            graph, settings = deepcopy(self._draft.graph), deepcopy(self._settings)
        review, problem = None, ""
        try:
            service, actor = _allowed(session)
            review = await service.review(actor, page, graph, settings, agent_id)
        except Exception as error:
            problem = _refused(error)
        async with self:
            if number != self._review_number:
                return None
            self._running, self._message, self._problem = False, "", problem
            try:
                _allowed(session)
            except Exception:
                # Who lost access sees nothing any more.
                self._renew()
                return None
            if review is not None:
                self._suggestions = [
                    item | {"id": f"prompt-review-{number}-{index}"}
                    for index, item in enumerate(review["suggestions"])
                ]
                self._summary = review["summary"]
                count = len(self._suggestions)
                self._message = f"Review finished: {count or 'no'} suggestion{'s'[: count != 1]}."
            return _focus(START, lost=True)

    @rx.var(cache=False)
    def review(self) -> View:
        agent, reviewed = self._agent(), self._reviewed() is not None
        off = ""
        if agent is not None and _service() is None:
            off = "Reviews need the AI judges, which aren't set up here."
        elif agent is not None and not agent["prompt"].strip():
            off = "Write a prompt first."
        return {
            "off": off,
            "running": reviewed and self._running,
            "message": self._message if reviewed else "",
            "problem": self._problem if reviewed else "",
            "summary": self._summary if reviewed else "",
            "cards": [self._card(item) for item in self._suggestions] if reviewed else [],
        }

    def _card(self, item: dict[str, Any]) -> Card:
        return {
            "id": item["id"],
            "important": item["important"],
            "title": item["title"],
            "reason": item["reason"],
            "description": item["field"] == "description",
            "passage": item["passage"],
            "new_text": item["newText"],
        }
