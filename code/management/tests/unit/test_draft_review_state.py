"""The Releases page's draft review: what it asks the server for and what it then shows."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest

MINE = {
    "id": "a" * 32,
    "mine": True,
    "author": "Ada Example",
    "items": 2,
    "savedAt": "2026-12-26T08:00:00Z",
}
VIEW = {"version": "v" * 32, "operation": "synthetic-operation", "liveEtag": '"etag-one"'}
DETAIL = f"/draft/v1/drafts/{MINE['id']}"


def change(key: str, *, overlap: bool = False) -> dict:
    return {
        "key": key,
        "kind": "Agent",
        "title": key,
        "summary": "Changed",
        "added": 1,
        "removed": 0,
        "lines": [{"kind": "added", "old": None, "new": 1, "text": f"Line of {key}"}],
        "overlap": overlap,
    }


def opened(*keys: str, **values) -> dict:
    return {
        "state": "open",
        "draft": MINE,
        "base": 3,
        "live": 3,
        "outdated": False,
        "changes": [change(key) for key in keys],
        "overlapUnavailable": False,
        "history": [{"action": "Saved", "at": "2026-12-26T08:00:00Z"}],
        "more": False,
    } | values


async def drain(events) -> list:
    return [update async for update in events]


class Page:
    """The state with the page's other states replaced and a scripted server."""

    def __init__(self, monkeypatch, *, host: bool = True) -> None:
        from management_app.state import drafts
        from management_app.state.configuration_editor import ConfigurationEditorState
        from management_app.state.draft_review import DraftReviewState
        from management_app.state.drafts import DraftState
        from management_app.state.releases import ReleasesState
        from management_app.state.settings import SettingsState

        self.answers = {"/draft/v1/drafts": {"drafts": [MINE]}, "/draft/v1": VIEW}
        self.requests: list[tuple[str, str]] = []
        self.commands: list[dict] = []
        self.put = (200, {})
        self.during = lambda path: None

        async def request(sid, token, method, *, path, graph=None):
            self.requests.append((method, path))
            if method == "PUT":
                self.commands.append(graph)
                status, body = self.put
                return httpx.Response(status, json=body, request=httpx.Request(method, "http://t"))
            self.during(path)
            body = self.answers.get(path)
            return httpx.Response(
                200 if body is not None else 503,
                json=body or {},
                request=httpx.Request(method, "http://t"),
            )

        services = SimpleNamespace(
            request=request, guard=SimpleNamespace(authorize=lambda sid, token: None)
        )
        monkeypatch.setattr(drafts, "personal_drafts", lambda services: host)
        self.studio = SimpleNamespace(dirty=False, busy=False)
        self.settings = SimpleNamespace(dirty=False, busy=False, _services=lambda: services)
        self.releases = SimpleNamespace(selected="revision-live", comparing=True)
        states = {
            ConfigurationEditorState: self.studio,
            SettingsState: self.settings,
            ReleasesState: self.releases,
        }

        async def get_state(state, owner):
            return self.drafts if owner is DraftState else states[owner]

        monkeypatch.setattr(DraftState, "get_state", get_state)
        monkeypatch.setattr(DraftReviewState, "get_state", get_state)
        self.drafts = DraftState(_reflex_internal_init=True)
        self.state = DraftReviewState(_reflex_internal_init=True)

    def open(self, *keys: str, **values) -> None:
        self.answers[DETAIL] = opened(*keys, **values)
        asyncio.run(drain(self.state.load()))
        asyncio.run(drain(self.state.open(MINE["id"])))

    def discard(self, target: str) -> list:
        return asyncio.run(drain(self.state.discard(target)))


@pytest.fixture
def review(monkeypatch):
    return Page(monkeypatch)


def test_opening_a_draft_shows_its_changes_and_leaves_the_revision(review):
    review.answers[DETAIL] = opened("agents:one", "agents:two", outdated=True, live=4)
    asyncio.run(drain(review.state.load()))
    # Live stays selected until the user picks the draft.
    assert review.releases.selected == "revision-live" and not review.state.selected
    asyncio.run(drain(review.state.open(MINE["id"])))
    assert review.releases.selected == "" and not review.releases.comparing
    assert [row["key"] for row in review.state.changes] == ["agents:one", "agents:two"]
    # Only the selected change's lines go to the browser.
    assert "lines" not in review.state.changes[0]
    assert review.state.lines[0]["text"] == "Line of agents:one"
    review.state.select_change("agents:two")
    assert review.state.lines[0]["text"] == "Line of agents:two"
    assert "R3" in review.state.moved and "R4" in review.state.moved


def test_a_late_answer_never_replaces_the_current_selection(review):
    def closes(path: str) -> None:
        if path == DETAIL:
            review.state.selected = "b" * 32

    review.during = closes
    review.open("agents:one")
    assert review.state.changes == [] and review.state.draft == {} and review.state.ended == ""


@pytest.mark.parametrize("outcome", ["published", "discarded", "gone"])
def test_an_ended_draft_says_so_and_shows_no_content(review, outcome):
    review.open("agents:one")
    review.answers |= {DETAIL: {"state": outcome}, "/draft/v1/drafts": {"drafts": []}}
    asyncio.run(drain(review.state.refresh()))
    assert outcome in review.state.ended or outcome == "gone"
    assert review.state.ended and review.state.rows == []
    # The page hides the draft's content and actions by this value.
    assert review.state.live == ""
    assert review.state.draft == {} and review.state.changes == [] and review.state.lines == []


def test_failed_drafts_offer_a_retry_that_keeps_the_open_draft(review):
    review.open("agents:one")
    good = dict(review.answers)
    review.answers.clear()
    asyncio.run(drain(review.state.refresh()))
    assert review.state.error and review.state.detail_error and review.state.draft == {}
    review.answers |= good
    asyncio.run(drain(review.state.refresh()))
    assert not review.state.error and not review.state.detail_error
    assert review.state.draft["id"] == MINE["id"]


def test_discard_sends_the_version_that_was_on_screen(review):
    review.open("agents:one", "agents:two")
    review.answers["/draft/v1"] = VIEW | {"version": "w" * 32}
    review.answers[DETAIL] = opened("agents:two")
    review.discard("agents:one")
    assert review.commands == [
        VIEW | {"action": "discard", "target": "agents:one", "confirm": "agents:one"}
    ]
    assert [row["key"] for row in review.state.changes] == ["agents:two"]
    assert review.state.status == "Change discarded."


def test_a_stale_discard_changes_nothing_and_shows_the_current_draft(review):
    review.open("agents:one")
    review.put = (409, {"code": "configuration_conflict"})
    review.answers[DETAIL] = opened("agents:one", "agents:two")
    review.discard("all")
    assert "Nothing was discarded" in review.state.status
    assert len(review.state.changes) == 2


def test_unsaved_edits_stop_a_discard(review):
    review.open("agents:one")
    for editor in (review.studio, review.settings):
        editor.dirty = True
        review.discard("agents:one")
        assert "unsaved edits" in review.state.status and review.commands == []
        editor.dirty = False


def test_a_change_that_is_not_shown_is_not_discarded(review):
    review.open("agents:one")
    review.discard("agents:unknown")
    assert review.commands == []


def test_events_without_the_draft_host_send_no_request(monkeypatch):
    review = Page(monkeypatch, host=False)
    asyncio.run(drain(review.state.load()))
    asyncio.run(drain(review.state.open(MINE["id"])))
    asyncio.run(drain(review.state.refresh()))
    asyncio.run(drain(review.state.show_more()))
    review.discard("all")
    assert review.requests == []
    assert review.state.rows == [] and review.state.draft == {}
