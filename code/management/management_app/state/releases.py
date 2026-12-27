"""Releases page state: the published revisions, read through the revision history API.

`/releases?revision=<number>` selects that revision.
"""

import re
from collections.abc import AsyncIterator
from typing import Any

import reflex as rx
from fastapi import FastAPI
from reflex_base.registry import RegistrationContext

from management_app.state.editor_draft import EditorServices, forget_parameter

Document = dict[str, Any]
COMPARE_BUTTON = "releases-compare"
LINKED_PAGES = 10


class ReleasesState(rx.State):
    revisions: list[Document] = []
    more: bool = False
    loading: bool = False
    error: str = ""
    more_loading: bool = False
    more_error: str = ""
    selected: str = ""
    # Why the revision of the address isn't selected.
    missing: str = ""
    first_loaded: str = ""
    revision: Document = {}
    # The whole release note of the selected revision.
    note: str = ""
    against: str = ""
    changes: list[Document] = []
    selected_change: str = ""
    lines: list[Document] = []
    detail_loading: bool = False
    detail_error: str = ""
    comparing: bool = False
    older: Document = {}
    newer: Document = {}
    _next: int = 0
    # Every change with its lines. Only the selected change's lines go to the browser.
    _changes: list[Document] = []

    async def _get(self, path: str) -> Document:
        api = RegistrationContext.ensure_context().app.api_transformer
        services = getattr(getattr(api, "state", None), "editor_services", None)
        if not isinstance(api, FastAPI) or not isinstance(services, EditorServices):
            raise RuntimeError("releases_unavailable")
        response = await services.request(
            self.router.session.session_id, self.router.session.client_token, "GET", path=path
        )
        if response.status_code != 200:
            raise ValueError("releases_unavailable")
        body: Document = response.json()
        return body

    def _add(self, page: Document) -> None:
        # A publication or a moved live pointer can bring back a row that is already listed.
        listed = {row["id"] for row in self.revisions}
        new = [row for row in page["revisions"] if row["id"] not in listed]
        self.first_loaded = new[0]["id"] if listed and new else ""
        self.revisions = [*self.revisions, *new]
        self._next = page["next"] or 0
        self.more = self._next > 0

    async def _linked(self, link: str) -> Document:
        """The revision with this number, from further pages if needed. Else empty."""
        number = int(link) if re.fullmatch(r"[1-9][0-9]{0,8}", link) else None
        for page in range(LINKED_PAGES):
            for row in self.revisions:
                if row["number"] == number:
                    return row
            # Further pages have only lower numbers.
            if number is None or number >= self._next or page == LINKED_PAGES - 1:
                break
            self._add(await self._get(f"/v2/revisions?before={self._next}"))
        self.missing = (
            f"{f'R{number}' if number else 'The linked revision'} isn't in the list. "
            "The live revision is selected."
        )
        return {}

    @rx.event
    async def load(self) -> AsyncIterator[Any]:
        self.loading, self.error, self.more_error, self.missing = True, "", "", ""
        self.revisions, self.more, self.selected = [], False, ""
        self.comparing = False
        yield
        try:
            self._add(await self._get("/v2/revisions"))
            link = self.router.url.query_parameters.get("revision", "")
            row = (await self._linked(link) if link else {}) or self.revisions[0]
            self.first_loaded = ""
            # Not as its own event: that could run after a draft was opened and replace it.
            yield self.select(row["id"])
            if link:
                yield forget_parameter("/releases", "revision", link)
        except Exception:
            self.error = "Releases unavailable"
        finally:
            self.loading = False

    @rx.event
    async def load_more(self) -> AsyncIterator[None]:
        self.more_loading, self.more_error = True, ""
        yield
        try:
            self._add(await self._get(f"/v2/revisions?before={self._next}"))
        except Exception:
            self.more_error = "More revisions couldn't be loaded"
        finally:
            self.more_loading = False

    def _listed(self, revision_id: str) -> Document:
        return next((row for row in self.revisions if row["id"] == revision_id), {})

    @rx.event
    def select(self, revision_id: str) -> Any:
        self.comparing = False
        self.selected = revision_id
        self.revision = self._listed(revision_id)
        self.detail_loading = True
        return ReleasesState.load_changes

    @rx.event
    def compare(self) -> Any:
        if len(self.revisions) < 2:
            return None
        self.newer, self.older = self.revisions[:2]
        self.comparing = self.detail_loading = True
        return ReleasesState.load_changes

    @rx.event
    def close_comparison(self) -> Any:
        self.comparing = False
        if not self.selected:
            # A draft was open before the comparison.
            return rx.set_focus(COMPARE_BUTTON)
        self.detail_loading = True
        return [rx.set_focus(COMPARE_BUTTON), ReleasesState.load_changes]

    @rx.event
    def pick_older(self, revision_id: str) -> Any:
        self.older, self.detail_loading = self._listed(revision_id), True
        return ReleasesState.load_changes

    @rx.event
    def pick_newer(self, revision_id: str) -> Any:
        self.newer, self.detail_loading = self._listed(revision_id), True
        return ReleasesState.load_changes

    @rx.event
    async def load_changes(self) -> AsyncIterator[None]:
        self.detail_loading, self.detail_error = True, ""
        self._show([], "")
        self.note = ""
        if self.older == self.newer if self.comparing else not self.selected:
            self.detail_loading = False
            return
        yield
        path = f"/v2/revisions/{self.selected}/changes"
        if self.comparing:
            path = f"/v2/revisions/{self.newer['id']}/changes?against={self.older['id']}"
        try:
            body = await self._get(path)
            against = body["against"]
            self.note = "" if self.comparing else body["revision"].get("note", "")
            self._show(body["changes"], f"R{against['number']}" if against else "")
        except Exception:
            self.detail_error = "Changes unavailable"
        finally:
            self.detail_loading = False

    def _show(self, changes: list[Document], against: str) -> None:
        self._changes, self.against = changes, against
        self.changes = [
            {key: value for key, value in change.items() if key != "lines"} | {"key": str(index)}
            for index, change in enumerate(changes)
        ]
        self._select_change("0" if changes else "")

    def _select_change(self, key: str) -> None:
        self.selected_change = key
        self.lines = self._changes[int(key)]["lines"] if key else []

    @rx.event
    def select_change(self, key: str) -> None:
        if any(change["key"] == key for change in self.changes):
            self._select_change(key)
