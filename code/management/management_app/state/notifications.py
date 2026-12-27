"""The bell's list for the signed-in person, read at most once a minute.

Reflex keeps this state while the person goes from page to page, so a new page, a tab that is
shown again and the timer can all ask, and only the time of the last read decides.
"""

import time
from typing import TypedDict

import reflex as rx
from fastapi import FastAPI, HTTPException
from reflex_base.registry import RegistrationContext

from management_app.state.editor_draft import Document, EditorServices

READ_SECONDS = 60


class Row(TypedDict):
    id: str
    title: str
    detail: str
    icon: str
    at: str
    href: str
    unread: bool


def _services() -> EditorServices:
    api = RegistrationContext.ensure_context().app.api_transformer
    services = getattr(getattr(api, "state", None), "editor_services", None)
    if not isinstance(api, FastAPI) or not isinstance(services, EditorServices):
        raise RuntimeError("notifications_unavailable")
    return services


class NotificationsState(rx.State):
    rows: list[Row] = []
    unread: int = 0
    loaded: bool = False
    error: str = ""
    _person: str = ""
    _read_at: float = 0
    # Counts the requests, so that only the answer to the latest one is shown.
    _asked: int = 0

    @rx.event(background=True)
    async def refresh(self) -> None:
        async with self:
            if time.time() - self._read_at < READ_SECONDS:
                return
        await _read(self)

    @rx.event(background=True)
    async def retry(self) -> None:
        async with self:
            self.error = ""
        await _read(self)

    @rx.event(background=True)
    async def open_row(self, row_id: str) -> None:
        async with self:
            new = [row["id"] for row in self.rows if row["unread"] and row["id"] == row_id]
        await _mark(self, new)

    @rx.event(background=True)
    async def mark_all(self) -> None:
        async with self:
            new = [row["id"] for row in self.rows if row["unread"]]
        await _mark(self, new)


def _clear(page: NotificationsState, person: str = "") -> None:
    page.rows, page.unread, page.loaded, page.error, page._person = [], 0, False, "", person


def _signed_in(page: NotificationsState, services: EditorServices) -> str:
    try:
        session = page.router.session
        return services.guard.authorize(session.session_id, session.client_token)
    except HTTPException:
        return ""


async def _read(page: NotificationsState) -> None:
    await _request(page, "GET", "/v2/notifications", None, "Notifications couldn't be loaded")


async def _mark(page: NotificationsState, ids: list[str]) -> None:
    if ids:
        path = "/v2/notifications/read"
        await _request(page, "PUT", path, {"ids": ids}, "Couldn't mark as read")


async def _request(
    page: NotificationsState, method: str, path: str, body: Document | None, failure: str
) -> None:
    """Both requests answer with the whole list, so marking counts as a read too."""
    services = _services()
    async with page:
        session, person = page.router.session, _signed_in(page, services)
        if person != page._person:
            _clear(page, person)
            if body is not None:
                return
        if not person:
            return
        page._asked += 1
        page._read_at = time.time()
        asked = page._asked
    status, answer = 0, None
    try:
        response = await services.request(
            session.session_id, session.client_token, method, path=path, graph=body
        )
        status = response.status_code
        answer = response.json() if status == 200 else None
    except Exception:  # noqa: S110  (the panel says that it failed)
        pass
    async with page:
        if page._asked != asked:
            return
        if status in (401, 403) or _signed_in(page, services) != person:
            _clear(page)
        elif answer is None:
            page.error = failure
        else:
            page.rows, page.unread = answer["notifications"], answer["unread"]
            page.loaded, page.error = True, ""
