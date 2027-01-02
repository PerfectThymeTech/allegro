"""The AI review of the selected agent's prompt on the Instructions tab.

The review lives only here, until the page is left. None of its texts is stored or logged.
"""

import json
from copy import deepcopy
from typing import Any, Final, TypedDict, cast

import reflex as rx
from reflex.event import EventHandler, EventSpec

from management_app.adapters.judge_client import JudgeFailed
from management_app.models.configuration import DESCRIPTION_LIMIT, PROMPT_LIMIT
from management_app.models.evaluation import EvaluationRefused
from management_app.services.evaluation import Actor
from management_app.services.prompt_review import PromptReviews
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.editor_draft import Document
from management_app.state.evaluation_page import actor_of, app_state
from management_app.state.judge_try import REFUSED

START: Final = "prompt-review-start"
SUMMARY: Final = "prompt-review-summary"
REVIEWING: Final = "Reviewing the prompt… You can go on editing."
REVIEW_REFUSED: Final = {
    "capacity_unavailable": REFUSED["busy"],
    "time_limit": "The review took longer than 30 seconds. Try again.",
    "limit_reached": REFUSED["limit_reached"],
    "too_long": "The texts that this agent receives are too long for a review.",
    "unusable_answer": "The model gave no usable review. Try again.",
    "unavailable": REFUSED["unavailable"],
}

LIMITS: Final = {"prompt": PROMPT_LIMIT, "description": DESCRIPTION_LIMIT}
OVER_LIMIT: Final = "The text would be over the limit of the field."
SECRET: Final = "With this change, the text seems to contain a secret. Remove it first."
# Why a suggestion can't be applied or undone: its text is gone, or there more than once.
NOT_APPLICABLE: Final = (
    "This no longer fits: the text has changed.",
    "This passage is there more than once, so its place isn't clear.",
)
NOT_UNDOABLE: Final = (
    "The new text isn't there any more, so it can't be undone here.",
    "The new text is there more than once, so it can't be undone here.",
)
CHANGED_SINCE: Final = "The text has changed since, so this can't be undone here."


class View(TypedDict):
    # Why no review can start, and whether one runs.
    off: str
    running: bool
    message: str
    problem: str
    summary: str
    # The suggestions, with the reason `off` why one can't be applied or undone now.
    cards: list[dict[str, Any]]
    applied: bool
    applicable: bool


def _refused(error: Exception) -> str:
    if isinstance(error, EvaluationRefused) and error.problems:
        labels = ", ".join(label for label, _ in error.problems)
        return f"Nothing was sent. This seems to contain a secret: {labels}. Remove it first."
    code = error.code if isinstance(error, (EvaluationRefused, JudgeFailed)) else ""
    return REVIEW_REFUSED.get(code, REVIEW_REFUSED["unavailable"])


def _times(part: str, text: str) -> int:
    """How often the part is in the text, with 2 for more than once. Hits may overlap."""
    first = text.find(part) if part or not text else -1
    return 0 if first < 0 else 1 + (bool(part) and text.find(part, first + 1) >= 0)


def _change(item: dict[str, Any], text: str) -> tuple[str, str]:
    """The field after **Apply** or **Undo**, and why this isn't possible."""
    old, new, off = item["passage"], item["newText"], NOT_APPLICABLE
    if item["applied"]:
        if not new:
            same = text == item["before"].replace(old, "", 1)
            return item["before"], "" if same else CHANGED_SINCE
        old, new, off = new, old, NOT_UNDOABLE
    if (times := _times(old, text)) != 1:
        return text, off[times > 0]
    changed = text.replace(old, new, 1)
    if item["applied"]:
        return changed, ""
    if len(changed.encode()) > LIMITS[item["field"]]:
        return text, OVER_LIMIT
    service = _service()
    return changed, SECRET if service is None or service.has_secret(changed) else ""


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
    # The draft and the agent of the review.
    _reviewed_key: tuple[str, str] = ("", "")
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
        return self._agent() if self._key() == self._reviewed_key else None

    def _key(self) -> tuple[str, str]:
        return (self._draft._identity if self._draft else "", self.selected_agent_id)

    def _renew(self, message: str = "", *, running: bool = False) -> None:
        """Forget the review before, for the selected agent."""
        self._review_number += 1
        self._reviewed_key = self._key()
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
                # A pre-defined agent has no description, and its tab doesn't show one.
                described = agent["role"] == "ordinary"
                self._suggestions = [
                    item | {"id": f"prompt-review-{number}-{index}", "applied": False, "before": ""}
                    for index, item in enumerate(review["suggestions"])
                    if described or item["field"] == "prompt"
                ]
                self._summary = review["summary"]
                count = len(self._suggestions)
                self._message = f"Review finished: {count or 'no'} suggestion{'s'[: count != 1]}."
            return _focus(START, lost=True)

    def _items(self) -> list[dict[str, Any]]:
        return self._suggestions if self._reviewed() else []

    def _item(self, identifier: str) -> dict[str, Any] | None:
        return next((item for item in self._items() if item["id"] == identifier), None)

    def _text(self, item: dict[str, Any]) -> str:
        return (self._reviewed() or {}).get(item["field"]) or ""

    def _take(self, item: dict[str, Any]) -> str:
        """Apply or undo one suggestion in the draft as it is now, or say why not."""
        changed, off = _change(item, text := self._text(item))
        if not off:
            edit = cast(EventHandler, Editor.edit_agent).fn
            edit(self, self.selected_agent_id, item["field"], changed)
            off = self.error
        if not off:
            item |= {"applied": not item["applied"], "before": text}
        return off

    @rx.event
    def take_suggestion(self, identifier: str, undo: bool) -> None:
        item = self._item(identifier)
        # A second click on a button that has changed since does nothing.
        if item is not None and item["applied"] == undo:
            words = f"{'Undone' if undo else 'Applied'}: {item['title']}"
            self._message = self._take(item) or words

    @rx.event
    def apply_all(self) -> EventSpec | None:
        items = [item for item in self._items() if not item["applied"]]
        if not items:
            return None
        # One after the other, each against the draft as the one before left it.
        refused = [item for item in items if self._take(item)]
        self._message = f"Applied {len(items) - len(refused)} of {len(items)} suggestions."
        return _focus(SUMMARY)

    @rx.event
    def dismiss_suggestion(self, identifier: str) -> EventSpec | None:
        if (item := self._item(identifier)) is None:
            return None
        index = self._suggestions.index(item)
        self._message = f"Dismissed: {item['title']}"
        del self._suggestions[index]
        rest = self._suggestions[index:]
        return _focus(rest[0]["id"] if rest else SUMMARY)

    @rx.event
    def change_new_text(self, identifier: str, text: str) -> None:
        if (item := self._item(identifier)) and not item["applied"]:
            item["newText"] = text

    @rx.var(cache=False)
    def review(self) -> View:
        agent, reviewed = self._agent(), self._reviewed()
        cards = [item | {"off": _change(item, self._text(item))[1]} for item in self._items()]
        off = ""
        if agent is not None and _service() is None:
            off = "Reviews need the AI judges, which aren't set up here."
        elif agent is not None and not agent["prompt"].strip():
            off = "Write a prompt first."
        return {
            "off": off,
            "running": bool(reviewed) and self._running,
            "message": self._message if reviewed else "",
            "problem": self._problem if reviewed else "",
            "summary": self._summary if reviewed else "",
            "cards": cards,
            "applied": any(card["applied"] for card in cards),
            "applicable": any(not (card["applied"] or card["off"]) for card in cards),
        }
