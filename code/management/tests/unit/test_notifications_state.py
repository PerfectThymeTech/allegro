"""The bell's page state: when it reads, and which answer may be shown."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException

from management_app.components.configuration_graph import Interval
from management_app.components.notifications import CHECK_SECONDS, notification_bell
from management_app.state import notifications as module
from management_app.state.notifications import NotificationsState


def listed(*unread: bool) -> dict:
    """A list whose first row is the newest."""
    rows = [
        {
            "id": f"revision-published:revision-{number}",
            "title": f"R{number} published",
            "detail": "Published by Kim Lee",
            "icon": "i-release",
            "at": "2026-12-27T09:30:00Z",
            "href": f"/releases?revision={number}",
            "unread": new,
        }
        for number, new in zip(range(len(unread), 0, -1), unread, strict=True)
    ]
    return {"notifications": rows, "unread": sum(unread)}


class Page:
    """The state behind the lock that Reflex gives a background event."""

    def __init__(self):
        state = NotificationsState(_reflex_internal_init=True)
        session = SimpleNamespace(session_id="sid", client_token="token")
        self.__dict__.update(state=state, router=SimpleNamespace(session=session))

    def __getattr__(self, name):
        return getattr(self.state, name)

    def __setattr__(self, name, value):
        setattr(self.state, name, value)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def run(self, handler, *arguments):
        return asyncio.run(handler.fn(self, *arguments))

    def new(self):
        return [row["unread"] for row in self.rows]


class Console:
    """Answers the bell's requests. `during` runs while a request is on its way."""

    def __init__(self):
        self.asked, self.now, self.person = [], 1000.0, "person-1"
        self.answer, self.status, self.during = listed(True, True), 200, None
        self.guard = SimpleNamespace(authorize=self.authorize)

    def authorize(self, sid, token):
        assert (sid, token) == ("sid", "token")
        if self.person is None:
            raise HTTPException(401)
        return self.person

    async def request(self, _sid, _token, method, *, path, graph=None):
        self.asked.append((method, path, *([graph["ids"]] if graph else [])))
        answer, during, self.during = self.answer, self.during, None
        if during:
            await during()
        return httpx.Response(self.status, json=answer)


READ = ("GET", "/v2/notifications")


@pytest.fixture
def console(monkeypatch):
    double = Console()
    monkeypatch.setattr(module, "_services", lambda: double)
    monkeypatch.setattr(module.time, "time", lambda: double.now)
    return double


def test_it_reads_only_when_the_last_read_is_a_minute_old(console):
    page = Page()
    page.run(NotificationsState.refresh)
    assert (page.unread, page.new(), page.loaded) == (2, [True, True], True)
    console.now += 59
    page.run(NotificationsState.refresh)
    assert console.asked == [READ]
    console.now += 1
    console.answer = listed(True, True, True)
    page.run(NotificationsState.refresh)
    assert console.asked == [READ, READ] and page.unread == 3


def test_a_failed_read_keeps_the_last_number_and_retry_reads_at_once(console):
    page = Page()
    page.run(NotificationsState.refresh)
    console.now, console.status = console.now + 60, 503
    page.run(NotificationsState.refresh)
    assert page.unread == 2 and page.error == "Notifications couldn't be loaded"
    console.status = 200
    page.run(NotificationsState.retry)
    assert len(console.asked) == 3 and page.error == ""


def test_marking_sends_only_the_unread_rows_and_shows_the_new_list(console):
    page = Page()
    console.answer = listed(True, False, True)
    page.run(NotificationsState.refresh)
    console.answer = listed(False, False, True)
    page.run(NotificationsState.open_row, "revision-published:revision-3")
    page.run(NotificationsState.open_row, "revision-published:revision-2")
    assert page.new() == [False, False, True]
    console.answer = listed(False, False, False)
    page.run(NotificationsState.mark_all)
    page.run(NotificationsState.mark_all)
    path = "/v2/notifications/read"
    assert console.asked[1:] == [
        ("PUT", path, ["revision-published:revision-3"]),
        ("PUT", path, ["revision-published:revision-1"]),
    ]
    assert page.unread == 0


def test_a_failed_mark_leaves_the_row_unread_and_says_so(console):
    page = Page()
    page.run(NotificationsState.refresh)
    console.status = 503
    page.run(NotificationsState.mark_all)
    assert page.new() == [True, True] and page.error == "Couldn't mark as read"


def test_an_answer_that_a_later_one_overtook_is_dropped(console):
    page = Page()
    page.run(NotificationsState.refresh)
    console.now += 60

    async def mark():
        console.answer = listed(False, False)
        await NotificationsState.mark_all.fn(page)

    console.during = mark
    page.run(NotificationsState.refresh)
    assert page.new() == [False, False]


def test_the_list_of_another_person_is_dropped(console):
    page = Page()
    page.run(NotificationsState.refresh)

    async def switch():
        console.person = "person-2"

    console.now, console.during = console.now + 60, switch
    console.answer = listed(True, True, True)
    page.run(NotificationsState.refresh)
    assert (page.rows, page.unread, page.loaded) == ([], 0, False)


@pytest.mark.parametrize("status", [401, 403])
def test_someone_who_lost_the_access_keeps_no_list(console, status):
    page = Page()
    page.run(NotificationsState.refresh)
    console.now, console.status = console.now + 60, status
    page.run(NotificationsState.refresh)
    assert (page.rows, page.unread) == ([], 0)


def test_an_ended_sign_in_sends_no_more_requests(console):
    page = Page()
    page.run(NotificationsState.refresh)
    console.person = None
    for handler in (NotificationsState.refresh, NotificationsState.retry):
        console.now += 60
        page.run(handler)
    assert console.asked == [READ] and page.rows == []


def test_a_hidden_tab_has_no_timer_and_a_row_is_a_plain_link_like_the_sidebar():
    timer, bell = notification_bell().children[-2:]
    assert isinstance(timer, Interval)
    assert str(timer.visible_only) == "true" and str(timer.seconds) == str(CHECK_SECONDS)
    assert "if (!document.hidden) onAsk()" in "".join(bell.add_custom_code())
    # The router's own link: no question about unsaved work, and no full page load.
    rendered = str(bell.render())
    assert "ReactRouterLink" in rendered and "caller-leave" not in rendered
