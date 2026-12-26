"""Draft review on the Releases page of the disposable editor host.

The server decides who may read and who may change a draft. This state only keeps what is on
screen, and discards with the version that was read before it.
"""

from collections.abc import AsyncIterator
from typing import Any

import reflex as rx

from management_app.state.configuration_editor import ConfigurationEditorState
from management_app.state.drafts import DraftState
from management_app.state.editor_draft import DRAFT_UNAVAILABLE, Document, EditorServices
from management_app.state.releases import ReleasesState
from management_app.state.settings import SettingsState

STATUS = "draft-review-status"
PAGE = "caller-content"
DRAFTS = "/draft/v1/drafts"
ENDED = {
    "published": "This draft was published.",
    "discarded": "This draft was discarded.",
    "gone": "This draft is no longer available.",
}


class DraftReviewState(rx.State):
    rows: list[Document] = []
    error: str = ""
    selected: str = ""
    draft: Document = {}
    live: str = ""
    moved: str = ""
    overlap: str = ""
    changes: list[Document] = []
    selected_change: str = ""
    lines: list[Document] = []
    history: list[Document] = []
    more: bool = False
    ended: str = ""
    status: str = ""
    loading: bool = False
    detail_error: str = ""
    history_error: str = ""
    busy: bool = False
    # Every change with its lines. Only the selected change's lines go to the browser.
    _changes: list[Document] = []
    # What discarding needs, read before the changes: a later edit makes it stale.
    _view: Document = {}

    async def _host(self) -> tuple[DraftState, EditorServices]:
        drafts = await self.get_state(DraftState)
        return drafts, await drafts._services()

    async def _get(self, path: str) -> Document:
        drafts, services = await self._host()
        session = self.router.session
        response = await services.request(
            session.session_id, session.client_token, "GET", path=path
        )
        response.raise_for_status()
        drafts._current(services)
        body: Document = response.json()
        return body

    async def _read_rows(self) -> None:
        self.error = ""
        try:
            drafts = (await self._get(DRAFTS))["drafts"]
            self.rows = [
                row | {"count": f"{row['items']} change" + ("" if row["items"] == 1 else "s")}
                for row in drafts
                if row["mine"]
            ]
        except Exception:
            self.rows, self.error = [], "Drafts unavailable"

    def _clear(self) -> None:
        self.draft, self._view, self._changes = {}, {}, []
        self.changes, self.lines, self.history = [], [], []
        self.selected_change = self.live = self.moved = self.overlap = self.ended = ""
        self.more, self.history_error = False, ""

    async def _read(self) -> None:
        """Show the selected draft as it is now; a late answer for another one is dropped."""
        draft_id, change = self.selected, self.selected_change
        if not draft_id:
            return
        try:
            view = await self._get("/draft/v1")
            body = await self._get(f"{DRAFTS}/{draft_id}")
            if self.selected != draft_id:
                return
            self._clear()
            self.detail_error = ""
            if body["state"] != "open":
                self.ended = ENDED[body["state"]]
                return
            self._show(body)
            self._view = {key: view[key] for key in ("version", "operation", "liveEtag")}
            self.select_change(change)
        except Exception:
            if self.selected == draft_id:
                self._clear()
                self.detail_error = "Draft unavailable"

    def _show(self, body: Document) -> None:
        self.draft = body["draft"]
        self.live = f"R{body['live']}"
        if body["outdated"]:
            self.moved = (
                f"Live moved on. This draft is based on R{body['base']} and live is now "
                f"{self.live}. The changes below compare with {self.live}."
            )
        shared = ", ".join(row["title"] for row in body["changes"] if row["overlap"])
        if shared:
            self.overlap = f"A colleague's draft also changes: {shared}."
        elif body["overlapUnavailable"]:
            self.overlap = "Couldn't check whether a colleague's draft changes the same items."
        self._changes = body["changes"]
        self.changes = [
            {key: value for key, value in row.items() if key != "lines"} for row in self._changes
        ]
        if self._changes:
            self.select_change(self._changes[0]["key"])
        self.history, self.more = body["history"], body["more"]

    @rx.event
    async def load(self) -> AsyncIterator[None]:
        """List the drafts when the page opens. The live revision stays selected."""
        self.selected = self.status = self.detail_error = ""
        self._clear()
        yield
        await self._read_rows()

    @rx.event
    async def open(self, draft_id: str) -> AsyncIterator[None]:
        if not any(row["id"] == draft_id for row in self.rows):
            return
        releases = await self.get_state(ReleasesState)
        releases.selected, releases.comparing = "", False
        self.selected, self.status, self.detail_error = draft_id, "", ""
        self._clear()
        self.loading = True
        yield
        await self._read()
        self.loading = False

    @rx.event
    async def refresh(self) -> AsyncIterator[None]:
        self.busy, self.status = True, ""
        yield
        await self._read_rows()
        await self._read()
        self.busy = False

    @rx.event
    def select_change(self, key: str) -> None:
        for change in self._changes:
            if change["key"] == key:
                self.selected_change, self.lines = key, change["lines"]

    @rx.event
    async def show_more(self) -> AsyncIterator[None]:
        draft_id = self.selected
        if not self.draft:
            return
        self.busy, self.history_error = True, ""
        yield
        try:
            body = await self._get(f"{DRAFTS}/{draft_id}?history={len(self.history)}")
            if self.selected == draft_id:
                if body["state"] == "open":
                    # An action since the last read moves the entries along by one.
                    new = [entry for entry in body["history"] if entry not in self.history]
                    self.history, self.more = [*self.history, *new], body["more"]
                else:
                    self._clear()
                    self.ended = ENDED[body["state"]]
        except Exception:
            self.history_error = "Older history couldn't be loaded"
        self.busy = False

    @rx.event
    def show_live(self) -> Any:
        """Leave an ended draft. The list may have a new live revision."""
        return [ReleasesState.load, rx.set_focus(PAGE)]

    @rx.event
    async def discard(self, target: str) -> AsyncIterator[Any]:
        """Discard one change or, with `all`, the whole draft, after the page's confirmation."""
        if not self._view or (
            target != "all" and not any(row["key"] == target for row in self.changes)
        ):
            return
        studio = await self.get_state(ConfigurationEditorState)
        settings = await self.get_state(SettingsState)
        if studio.dirty or studio.busy or settings.dirty or settings.busy:
            self.status = "Save or reload unsaved edits before discarding."
            return
        self.busy, self.status = True, ""
        yield
        try:
            _drafts, services = await self._host()
            session = self.router.session
            response = await services.request(
                session.session_id,
                session.client_token,
                "PUT",
                path="/draft/v1",
                graph=self._view | {"action": "discard", "target": target, "confirm": target},
            )
            if response.status_code == 200:
                status = "Draft discarded." if target == "all" else "Change discarded."
            elif response.status_code == 409:
                status = "The draft or live changed. Nothing was discarded. Check the changes."
            elif response.status_code == 503:
                status = DRAFT_UNAVAILABLE
            else:
                status = "Discard refused. Check dependent changes."
        except Exception:
            status = "Discard unavailable. Refresh to check the draft."
        await self._read_rows()
        await self._read()
        self.status, self.busy = "" if self.ended else status, False
        yield DraftState.refresh
        if not self.changes:
            # The button that opened the confirmation is gone.
            yield rx.set_focus(STATUS)
