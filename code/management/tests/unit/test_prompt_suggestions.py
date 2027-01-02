"""The review on the Instructions tab: when it shows, and what becomes of a late answer."""

import asyncio
from types import SimpleNamespace

import pytest

from management_app.adapters.judge_client import JudgeFailed
from management_app.models.evaluation import EvaluationRefused
from management_app.state import prompt_review as module
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.prompt_review import REVIEW_REFUSED, REVIEWING, PromptReviewState
from tests.unit.test_inspector_state import edit, opened, run  # noqa: F401 -- shared fixture
from tests.unit.test_studio_toolbar import Background

PAGE = "made-up-page"
EDITOR, TESTER = SimpleNamespace(editor=True), SimpleNamespace(editor=False)
ALPHA, PEER = "agent-alpha", "agent-peer"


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
    assert [(c["passage"], c["important"], c["description"]) for c in view["cards"]] == [
        ("B", True, False),
        ("A", False, True),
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
