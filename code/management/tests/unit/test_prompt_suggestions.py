"""The review on the Instructions tab: when it shows, and what its cards do to the draft."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from management_app.adapters.judge_client import JudgeFailed
from management_app.models.configuration import DESCRIPTION_LIMIT, PROMPT_LIMIT
from management_app.models.evaluation import EvaluationRefused
from management_app.services.secret_detection import SecretDetector
from management_app.state import prompt_review as module
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.prompt_review import (
    CHANGED_SINCE,
    NOT_APPLICABLE,
    NOT_UNDOABLE,
    OVER_LIMIT,
    REVIEW_REFUSED,
    REVIEWING,
    SECRET,
    PromptReviewState,
)
from tests.unit.test_inspector_state import opened, run  # noqa: F401 -- shared fixture
from tests.unit.test_studio_toolbar import Background

PAGE = "made-up-page"
EDITOR, TESTER = SimpleNamespace(editor=True), SimpleNamespace(editor=False)
ALPHA, PEER = "agent-alpha", "agent-peer"
CONTRACTS = Path(__file__).parents[3] / "contracts"
POLICY = json.loads((CONTRACTS / "secret-detection-policy.json").read_text())
KEY, VALUE = "Password", "=" + "made-up-hunter-22"  # pragma: allowlist secret
GONE, TWICE = NOT_APPLICABLE
UNDO_GONE, UNDO_TWICE = NOT_UNDOABLE


def suggestion(passage="Old", new_text="New", *, field="prompt", important=True) -> dict:
    words = {"title": f"About {passage}", "reason": "A caller may be lost."}
    return words | {
        "important": important,
        "field": field,
        "passage": passage,
        "newText": new_text,
    }


class Desk:
    """The tab of one editor, and a service that answers when a test says so."""

    def __init__(self, monkeypatch, opened, **options) -> None:  # noqa: F811
        self.actor, self.asked, self.cancelled = EDITOR, [], []
        self.app = SimpleNamespace(prompt_reviews=self)
        self.detector = SecretDetector(POLICY, frozenset())
        monkeypatch.setattr(module, "app_state", lambda: self.app)
        monkeypatch.setattr(module, "actor_of", self.actor_of)
        session = SimpleNamespace(session_id="made-up-session", client_token=PAGE)
        monkeypatch.setattr(
            PromptReviewState, "router", SimpleNamespace(session=session), raising=False
        )
        self.editor = opened(**options).parent_state
        self.state = self.editor.get_substate([PromptReviewState.get_name()])
        self.editor.selected_agent_id = ALPHA

    def actor_of(self, *_, mutation):
        if not self.actor.editor:
            raise EvaluationRefused("forbidden")
        return self.actor

    async def review(self, _actor, page, graph, settings, agent_id):
        assert page == PAGE
        answer = asyncio.get_running_loop().create_future()
        self.asked.append((agent_id, graph, answer))
        self.arrived.set()
        return await answer

    def cancel(self, page):
        assert page == PAGE
        self.cancelled.append(page)

    def has_secret(self, text):
        return bool(self.detector.text(text, ""))

    def click(self):
        return asyncio.ensure_future(PromptReviewState.review_prompt.fn(Background(self.state)))

    async def started(self):
        """Choose the button, and go on once the service is asked."""
        self.arrived = asyncio.Event()
        task = self.click()
        await asyncio.wait_for(self.arrived.wait(), 5)
        return task

    async def reviewed(self, *items, summary="One point."):
        task = await self.started()
        self.asked[-1][2].set_result({"summary": summary, "suggestions": list(items)})
        return await task

    def write(self, text, agent=ALPHA, field="prompt"):
        Editor.edit_agent.fn(self.editor, agent, field, text)

    def agent(self, identifier=ALPHA):
        return next(a for a in self.editor._draft.graph["agents"] if a["agentId"] == identifier)

    def text(self, field="prompt"):
        return self.agent().get(field, "")

    def open(self, text, *items, field="prompt"):
        """The field holds the text, and its review the suggestions."""
        self.write(text, field=field)
        asyncio.run(self.reviewed(*items))

    def take(self, index=0, *, undo=False):
        identifier = self.view["cards"][index]["id"]
        PromptReviewState.take_suggestion.fn(self.state, identifier, undo)
        return self.view["message"]

    def undo(self, index=0):
        return self.take(index, undo=True)

    def retype(self, text, index=0):
        identifier = self.view["cards"][index]["id"]
        PromptReviewState.change_new_text.fn(self.state, identifier, text)

    def apply_all(self):
        return PromptReviewState.apply_all.fn(self.state)

    def dismiss(self, index):
        identifier = self.view["cards"][index]["id"]
        return str(PromptReviewState.dismiss_suggestion.fn(self.state, identifier))

    def offs(self):
        return [card["off"] for card in self.view["cards"]]

    @property
    def view(self):
        return self.state.review

    def empty(self):
        view = self.view
        return not (view["running"] or view["summary"] or view["cards"] or view["problem"])


@pytest.fixture
def desk(monkeypatch, opened):  # noqa: F811
    return Desk(monkeypatch, opened)


def test_a_review_shows_its_summary_and_cards_in_their_order(desk):
    async def journey():
        desk.write("Unsaved words.")
        task = await desk.started()
        assert desk.view["running"] and desk.view["message"] == REVIEWING
        agent_id, graph, answer = desk.asked[0]
        sent = next(a for a in graph["agents"] if a["agentId"] == agent_id)
        assert agent_id == ALPHA and sent["prompt"] == "Unsaved words."
        # The editor goes on typing; what was sent stays as it was.
        desk.write("More words.")
        assert sent["prompt"] == "Unsaved words." and desk.view["running"]
        items = [suggestion("B"), suggestion("A", important=False, field="description")]
        answer.set_result({"summary": "Two points.", "suggestions": items})
        await task

    asyncio.run(journey())
    view = desk.view
    assert (view["running"], view["problem"], view["summary"]) == (False, "", "Two points.")
    assert view["message"] == "Review finished: 2 suggestions."
    assert [(c["passage"], c["important"], c["field"]) for c in view["cards"]] == [
        ("B", True, "prompt"),
        ("A", False, "description"),
    ]


@pytest.mark.parametrize(("count", "words"), [(0, "no suggestions"), (1, "1 suggestion")])
def test_the_end_is_announced_with_the_number_of_suggestions(desk, count, words):
    asyncio.run(desk.reviewed(*[suggestion()] * count))
    assert desk.view["message"] == f"Review finished: {words}."


def test_a_second_click_while_a_review_runs_asks_nothing(desk):
    async def journey():
        first = await desk.started()
        await desk.click()
        assert len(desk.asked) == 1 and desk.view["running"]
        desk.asked[0][2].set_result({"summary": "Fine.", "suggestions": []})
        await first

    asyncio.run(journey())
    assert desk.view["summary"] == "Fine."


@pytest.mark.parametrize("change", ["cancel", "leave", "load", "delete", "role"])
def test_a_late_answer_shows_nothing(desk, change):
    async def journey():
        task = await desk.started()
        if change == "cancel":
            assert "prompt-review-start" in str(PromptReviewState.cancel_review.fn(desk.state))
            assert desk.view["message"] == "Review cancelled." and desk.cancelled
        elif change == "leave":
            PromptReviewState.leave_review.fn(desk.state)
            assert desk.view["message"] == "" and desk.cancelled
        elif change == "load":
            async for _update in Editor.load.fn(desk.editor):
                pass
        elif change == "delete":
            desk.editor._draft.graph["agents"].remove(desk.agent())
        else:
            desk.actor = TESTER
        desk.asked[0][2].set_result({"summary": "Late.", "suggestions": [suggestion()]})
        await task

    asyncio.run(journey())
    desk.editor.selected_agent_id = ALPHA
    assert desk.empty()


def test_another_agent_hides_the_review_and_a_newer_click_replaces_it(desk):
    asyncio.run(desk.reviewed(suggestion()))
    desk.editor.selected_agent_id = PEER
    assert desk.empty() and desk.view["message"] == ""
    desk.editor.selected_agent_id = ALPHA
    assert desk.view["summary"] == "One point."

    async def journey():
        first = await desk.started()
        desk.editor.selected_agent_id = PEER
        second = await desk.started()
        desk.asked[1][2].set_result({"summary": "Of Alpha.", "suggestions": []})
        await first
        assert desk.view["running"] and not desk.view["summary"]
        desk.asked[2][2].set_result({"summary": "Of Peer.", "suggestions": []})
        await second

    asyncio.run(journey())
    assert desk.view["summary"] == "Of Peer."
    desk.editor.selected_agent_id = ALPHA
    assert desk.empty()


def test_saving_keeps_the_review(monkeypatch, opened):  # noqa: F811
    desk = Desk(monkeypatch, opened)
    desk.write("Changed words.")
    asyncio.run(desk.reviewed(suggestion()))
    run(desk.editor, "save")
    assert not desk.editor.dirty and desk.view["summary"] == "One point."


@pytest.mark.parametrize("text", ["", " \n"])
def test_an_empty_prompt_has_no_review(desk, text):
    desk.agent()["prompt"] = text
    assert desk.view["off"] == "Write a prompt first."
    asyncio.run(PromptReviewState.review_prompt.fn(Background(desk.state)))
    assert not desk.asked


def test_without_the_judges_the_button_says_why_it_is_off(desk):
    del desk.app.prompt_reviews
    assert "aren't set up" in desk.view["off"]
    asyncio.run(PromptReviewState.review_prompt.fn(Background(desk.state)))
    assert desk.view["off"] and not desk.asked


@pytest.mark.parametrize(
    ("error", "sentence"),
    [
        (EvaluationRefused("time_limit"), REVIEW_REFUSED["time_limit"]),
        (EvaluationRefused("limit_reached"), REVIEW_REFUSED["limit_reached"]),
        (JudgeFailed("unusable_answer"), REVIEW_REFUSED["unusable_answer"]),
        (JudgeFailed("too_long"), REVIEW_REFUSED["too_long"]),
        (JudgeFailed("unheard_of"), REVIEW_REFUSED["unavailable"]),
        (RuntimeError("made-up private words"), REVIEW_REFUSED["unavailable"]),
        (
            EvaluationRefused("invalid", (("Agent prompt", "secret"), ("Tools", "secret"))),
            "Nothing was sent. This seems to contain a secret: Agent prompt, Tools. "
            "Remove it first.",
        ),
    ],
)
def test_a_failure_is_one_plain_sentence_and_the_text_stays(desk, error, sentence):
    async def journey():
        task = await desk.started()
        desk.asked[0][2].set_exception(error)
        await task

    before = dict(desk.agent())
    asyncio.run(journey())
    assert desk.view["problem"] == sentence and not desk.view["running"]
    assert not desk.view["cards"] and desk.agent() == before and not desk.editor.dirty


@pytest.mark.parametrize("field", ["prompt", "description"])
@pytest.mark.parametrize(
    ("text", "passage", "new_text", "off", "after"),
    [
        ("One. Old. Two.", "Old.", "New.", "", "One. New. Two."),
        ("One. Old. Two.", " Old.", "", "", "One. Two."),
        ("New. Old.", "Old.", "New.", "", "New. New."),
        ("Old. Old.", "Old.", "New.", TWICE, None),
        ("x aaa x", "aa", "b", TWICE, None),
        ("Something else.", "Old.", "New.", GONE, None),
        ("old.", "Old.", "New.", GONE, None),
        ("Words.", "", "New.", GONE, None),
        (KEY + " Old", " Old", VALUE, SECRET, None),
    ],
)
def test_apply_replaces_exactly_this_passage_or_says_why_not(
    desk, field, text, passage, new_text, off, after
):
    desk.open(text, suggestion(passage, new_text, field=field), field=field)
    assert desk.offs() == [off] and desk.view["applicable"] == (not off)
    other = desk.text("description" if field == "prompt" else "prompt")
    message = desk.take()
    assert message == (off or f"Applied: About {passage}")
    assert desk.text(field) == (text if after is None else after)
    assert desk.text("description" if field == "prompt" else "prompt") == other
    assert desk.view["cards"][0]["applied"] == desk.view["applied"] == (after is not None)


def test_an_agent_without_a_description_gets_no_suggestion_for_it(desk):
    desk.agent()["role"] = "welcome"
    asyncio.run(desk.reviewed(suggestion("", "About fees.", field="description"), suggestion()))
    assert [card["field"] for card in desk.view["cards"]] == ["prompt"]
    assert desk.view["message"] == "Review finished: 1 suggestion."


def test_an_empty_description_is_filled_and_emptied_again(desk):
    desk.open("", suggestion("", "About fees.", field="description"), field="description")
    desk.take()
    assert desk.text("description") == "About fees."
    desk.undo()
    assert "description" not in desk.agent()


@pytest.mark.parametrize(
    ("field", "limit"), [("prompt", PROMPT_LIMIT), ("description", DESCRIPTION_LIMIT)]
)
def test_the_limit_of_the_field_counts_after_an_edit_on_the_card(desk, field, limit):
    desk.open("ab", suggestion("b", "ü" * (limit // 2), field=field), field=field)
    assert desk.offs() == [OVER_LIMIT]
    desk.retype("ü" * (limit // 2 - 1) + "b")
    assert desk.offs() == [""]
    desk.retype(" " + KEY + VALUE)
    assert desk.offs() == [SECRET] and desk.take() == SECRET and desk.text(field) == "ab"
    desk.retype("c")
    desk.take()
    assert desk.text(field) == "ac"


@pytest.mark.parametrize("new_text", ["New.", ""])
@pytest.mark.parametrize("field", ["prompt", "description"])
def test_undo_gives_back_the_exact_text(desk, field, new_text):
    text = " One.\n\nOld. Two.\n"
    desk.open(text, suggestion("Old.", new_text, field=field), field=field)
    for _round in range(2):
        desk.take()
        assert desk.text(field) == text.replace("Old.", new_text)
        assert desk.undo() == "Undone: About Old."
        assert desk.text(field) == text and not desk.view["applied"]


def test_undo_keeps_what_was_typed_elsewhere(desk):
    desk.open("One. Old.", suggestion("Old.", "New."))
    desk.take()
    desk.write("First. One. New. Last.")
    desk.undo()
    assert desk.text() == "First. One. Old. Last."


@pytest.mark.parametrize(
    ("new_text", "typed", "off"),
    [
        ("New.", "One. Newer.", UNDO_GONE),
        ("New.", "One. New. New.", UNDO_TWICE),
        ("", "One. Two", CHANGED_SINCE),
    ],
)
def test_undo_is_off_until_its_text_is_back(desk, new_text, typed, off):
    desk.open("One. Old.", suggestion("Old.", new_text))
    desk.take()
    applied = desk.text()
    desk.write(typed)
    assert desk.offs() == [off] and desk.undo() == off and desk.text() == typed
    assert desk.view["cards"][0]["applied"]
    desk.write(applied)
    assert desk.offs() == [""]
    desk.undo()
    assert desk.text() == "One. Old."


def test_undo_is_off_when_the_new_text_was_already_there(desk):
    desk.open("New. Old.", suggestion("Old.", "New."))
    desk.take()
    assert desk.offs() == [UNDO_TWICE]


def test_restore_default_needs_no_rule_of_its_own(monkeypatch, opened):  # noqa: F811
    desk = Desk(monkeypatch, opened)
    desk.editor.selected_agent_id = "agent-routing"
    desk.write("Old.", agent="agent-routing")
    asyncio.run(desk.reviewed(suggestion("Old.", "New.")))
    desk.take()
    Editor.restore_default_prompt.fn(desk.editor, "agent-routing")
    default = desk.agent("agent-routing")["prompt"]
    assert desk.offs() == [UNDO_GONE]
    desk.undo()
    assert desk.agent("agent-routing")["prompt"] == default


def test_an_applied_text_stays_and_a_late_click_changes_nothing(desk):
    desk.open("Old.", suggestion("Old.", "New."))
    desk.undo()
    assert desk.text() == "Old." and not desk.view["applied"]
    desk.take()
    desk.retype("Other.")
    desk.take()
    assert desk.text() == desk.view["cards"][0]["newText"] == "New."
    PromptReviewState.take_suggestion.fn(desk.state, "unknown", True)
    PromptReviewState.change_new_text.fn(desk.state, "unknown", "Other.")
    assert PromptReviewState.dismiss_suggestion.fn(desk.state, "unknown") is None
    assert desk.text() == "New." and len(desk.view["cards"]) == 1


def test_apply_all_goes_from_top_to_bottom_over_the_changed_draft(desk):
    desk.open(
        KEY + " One two three. End.",
        suggestion("One two", "1 2"),
        suggestion("two three", "2 3"),
        suggestion(" 1 2", VALUE),
        suggestion("End.", "1 2"),
        suggestion("Missing", "New"),
    )
    assert desk.offs() == ["", "", GONE, "", GONE] and desk.view["applicable"]
    assert module.SUMMARY in str(desk.apply_all())
    # The second overlaps with the first, and the third would make a secret.
    assert desk.text() == KEY + " 1 2 three. 1 2"
    assert desk.view["message"] == "Applied 2 of 5 suggestions."
    assert desk.offs() == [UNDO_TWICE, GONE, TWICE, UNDO_TWICE, GONE]
    assert not desk.view["applicable"]


def test_apply_all_checks_the_secret_again_after_the_one_before(desk):
    desk.open(KEY + " a. b", suggestion(" a", ""), suggestion(". b", VALUE))
    assert desk.offs() == ["", ""]
    desk.apply_all()
    assert desk.text() == KEY + ". b" and desk.offs() == ["", SECRET]


def test_apply_all_leaves_out_what_is_applied_and_ends_with_nothing_to_do(desk):
    desk.open("A. B.", suggestion("A.", "1."), suggestion("B.", "2."))
    desk.take()
    desk.apply_all()
    assert desk.text() == "1. 2." and desk.view["message"] == "Applied 1 of 1 suggestions."
    assert desk.apply_all() is None


def test_dismiss_removes_the_card_and_moves_the_focus_on(desk):
    desk.open("A. B.", suggestion("A.", "1."), suggestion("B.", "2."))
    following = desk.view["cards"][1]["id"]
    assert following in desk.dismiss(0)
    assert desk.view["message"] == "Dismissed: About A."
    assert [card["passage"] for card in desk.view["cards"]] == ["B."]
    assert module.SUMMARY in desk.dismiss(0)
    assert not desk.view["cards"] and desk.view["summary"] and desk.text() == "A. B."


def test_another_agent_or_a_lost_role_keeps_its_text(desk):
    desk.open("Old", suggestion())
    identifier = desk.view["cards"][0]["id"]
    desk.write("Old", agent=PEER)
    desk.editor.selected_agent_id = PEER
    PromptReviewState.take_suggestion.fn(desk.state, identifier, False)
    assert desk.apply_all() is None
    assert desk.text() == desk.agent(PEER)["prompt"] == "Old"
    desk.editor.selected_agent_id = ALPHA
    desk.editor.authorized = False
    PromptReviewState.take_suggestion.fn(desk.state, identifier, False)
    assert desk.apply_all() is None and desk.text() == "Old"


def test_an_applied_suggestion_is_an_unsaved_edit_and_nothing_else(monkeypatch, opened):  # noqa: F811
    desk = Desk(monkeypatch, opened)
    desk.write("Old")
    run(desk.editor, "save")
    asyncio.run(desk.reviewed(suggestion()))
    assert not desk.editor.dirty
    saved = vars(desk.editor._services()).copy()
    desk.take()
    assert desk.editor.dirty and desk.text() == "New"
    assert vars(desk.editor._services()) == saved
