"""The published revisions that changed the selected agent, read through the agent history API."""

from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import reflex as rx
from fastapi import FastAPI
from reflex.istate.data import SessionData
from reflex_base.registry import RegistrationContext

from management_app.state.editor_draft import Document, EditorServices


async def _read(session: SessionData, agent_id: str, query: str = "") -> Document:
    api = RegistrationContext.ensure_context().app.api_transformer
    services = getattr(getattr(api, "state", None), "editor_services", None)
    if not isinstance(api, FastAPI) or not isinstance(services, EditorServices):
        raise RuntimeError("history_unavailable")
    path = f"/v2/agents/{quote(agent_id, safe='')}/revisions{query}"
    response = await services.request(session.session_id, session.client_token, "GET", path=path)
    if response.status_code != 200:
        raise ValueError("history_unavailable")
    body: Document = response.json()
    return body


def _row(entry: Document) -> dict[str, Any]:
    changed = datetime.fromisoformat(entry["publishedAt"]).astimezone(UTC)
    return {
        "revision": f"R{entry['number']}",
        "date": f"{changed:%Y-%m-%d %H:%M} UTC",
        "author": entry["author"] or "Author not recorded",
        "created": entry["created"],
    }


class AgentHistoryState(rx.State):
    agent_id: str = ""
    rows: list[dict[str, Any]] = []
    # The index of the first row that Show older added, which takes the focus.
    added: int = 0
    more: bool = False
    loading: bool = False
    failed: bool = False
    more_loading: bool = False
    more_failed: bool = False
    _next: int = 0
    # Only the answer to the latest request is shown.
    _request: int = 0

    def _add(self, page: Document) -> None:
        self.added = len(self.rows)
        self.rows = [*self.rows, *map(_row, page["revisions"])]
        self._next = page["next"] or 0
        self.more = self._next > 0

    # In the background, so that a slow history can't hold up the editor.
    @rx.event(background=True)
    async def load(self, agent_id: str) -> None:
        async with self:
            self._request += 1
            request, session = self._request, self.router.session
            self.agent_id, self.rows, self.added, self.more = agent_id, [], 0, False
            self.loading, self.failed, self._next = True, False, 0
            self.more_loading = self.more_failed = False
        try:
            page = await _read(session, agent_id)
        except Exception:
            page = None
        async with self:
            if request != self._request:
                return
            self.loading, self.failed = False, page is None
            if page is not None:
                self._add(page)

    @rx.event(background=True)
    async def show_older(self) -> None:
        async with self:
            if self.loading or self.more_loading or not self._next:
                return
            request, session = self._request, self.router.session
            agent_id, before = self.agent_id, self._next
            self.more_loading, self.more_failed = True, False
        try:
            page = await _read(session, agent_id, f"?before={before}")
        except Exception:
            page = None
        async with self:
            if request != self._request:
                return
            self.more_loading, self.more_failed = False, page is None
            if page is not None:
                self._add(page)
