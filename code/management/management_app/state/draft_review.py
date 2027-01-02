"""Draft review on the Releases page of the disposable editor host.

The server decides who may read and who may change a draft. This state only keeps what is on
screen, and discards or loads with the version that was read before it.
"""

import re
from collections.abc import AsyncIterator
from typing import Any

import reflex as rx

from management_app.services.draft_review import HISTORY_MAX, HISTORY_SIZE
from management_app.services.issue_wording import after_discard, sentences
from management_app.services.release_approval import BLANK, described
from management_app.state.configuration_editor import ConfigurationEditorState
from management_app.state.drafts import DraftState
from management_app.state.editor_draft import (
    DRAFT_UNAVAILABLE,
    Document,
    EditorServices,
    forget_parameter,
)
from management_app.state.releases import ReleasesState
from management_app.state.settings import SettingsState

STATUS = "draft-review-status"
DRAFT = "draft-review"
LOAD = "draft-review-load"
PAGE = "caller-content"
NO_AUTHOR = "Author not recorded"
DRAFTS = "/draft/v1/drafts"
ENDED = {
    "published": "This draft was published.",
    "discarded": "This draft was discarded.",
    "gone": "This draft is no longer available.",
}


def _ended(body: Document, *, own: bool) -> str:
    number = body.get("revision")
    if number is None:
        return ENDED[body["state"]]
    return f"{'Your' if own else 'This'} draft was published as R{number}."


def _refusal(issues: list[Document]) -> str:
    if any(issue["code"] == "revision_matches_live" for issue in issues):
        return "Nothing to load. This revision has the same content as live."
    if not issues:
        return "This revision couldn't be read. Nothing was loaded."
    return (
        "This revision doesn't pass today's validation. Nothing was loaded. "
        f"{' '.join(sentences(issues))}"
    )


class DraftReviewState(rx.State):
    rows: list[Document] = []
    list_loading: bool = True
    error: str = ""
    selected: str = ""
    # Whether the selected draft is the user's own. A colleague's draft offers no action.
    own: bool = False
    draft: Document = {}
    live: str = ""
    moved: str = ""
    overlap: str = ""
    changes: list[Document] = []
    selected_change: str = ""
    lines: list[Document] = []
    history: list[Document] = []
    more: bool = False
    # The approval in words, and whether this user may decide about it now.
    approval: dict[str, str] = BLANK
    can_decide: bool = False
    ended: str = ""
    status: str = ""
    # The live revision that was selected because the user discarded their whole draft.
    discarded: str = ""
    # Why live isn't selected yet after a discard. The page offers to read the list again.
    unread: str = ""
    # The revision that was selected because the user published it, and what that means.
    published: str = ""
    outcome: str = ""
    loading: bool = False
    detail_error: str = ""
    history_error: str = ""
    busy: bool = False
    asking: bool = False
    # Why nothing was loaded, and the revision it's about.
    refusal: str = ""
    refused: str = ""
    # Every change with its lines. Only the selected change's lines go to the browser.
    _changes: list[Document] = []
    # What discarding needs, read before the changes: a later edit makes it stale.
    _view: Document = {}
    # The saved draft and its changes: they name the items of a refused discard.
    _saved: Document = {}
    # What a decision needs: the request that was on screen and an operation.
    _ticket: Document = {}
    # The load command and displayed revision number awaiting confirmation.
    _pending: tuple[Document, str] | None = None
    # The top bar asked for the user's draft before the page was open.
    _wanted: bool = False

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
                row
                | {
                    "name": "My draft" if row["mine"] else row["author"] or NO_AUTHOR,
                    "count": f"{row['items']} change"
                    + ("" if row["items"] == 1 else "s")
                    + (" · Waiting for approval" if row.get("state") == "requested" else ""),
                }
                for row in drafts
            ]
        except Exception:
            self.rows, self.error = [], "Drafts unavailable"

    async def _read_revisions(self) -> bool:
        """Correct the list's live revision after a publication, and keep the selection."""
        releases = await self.get_state(ReleasesState)
        try:
            page = await self._get("/v2/revisions")
        except Exception:
            # The list stays as it was. Show live revision reads it again, with a retry.
            return False
        if not releases.revisions or page["revisions"][0]["id"] != releases.revisions[0]["id"]:
            releases.revisions, releases.error = [], ""
            releases._add(page)
            releases.revision = releases._listed(releases.selected) or releases.revision
        return True

    def _clear(self) -> None:
        self.draft, self._view, self._saved, self._changes = {}, {}, {}, []
        self.changes, self.lines, self.history = [], [], []
        self.selected_change = self.live = self.moved = self.overlap = self.ended = ""
        self.unread = ""
        self.approval, self._ticket, self.can_decide = BLANK, {}, False
        self.more, self.history_error = False, ""

    async def _read(self) -> None:
        """Show the selected draft as it is now; a late answer for another one is dropped."""
        draft_id, change = self.selected, self.selected_change
        if not draft_id:
            return
        try:
            # The answer describes the user's own draft, so it's no use for a colleague's.
            view = await self._get("/draft/v1") if self.own else {}
            body = await self._get(f"{DRAFTS}/{draft_id}")
            if self.selected != draft_id:
                return
            self._clear()
            self.detail_error = ""
            if body["state"] != "open":
                self.ended = _ended(body, own=self.own)
                return
            self._show(body)
            if self.own:
                self._view = {key: view[key] for key in ("version", "operation", "liveEtag")}
                self._saved = {key: view.get(key) for key in ("graph", "changes", "note")}
            self.select_change(change)
        except Exception:
            if self.selected == draft_id:
                self._clear()
                self.detail_error = "Draft unavailable"

    def _show(self, body: Document) -> None:
        self.draft = body["draft"] | {"author": body["draft"]["author"] or NO_AUTHOR}
        self.live = f"R{body['live']}"
        approval = body.get("approval")
        self.approval = described(approval)
        if approval and "request" in approval and not self.own:
            self._ticket = {key: approval[key] for key in ("request", "operation")}
            self.can_decide = True
        if body["outdated"]:
            self.moved = (
                f"Live moved on. This draft is based on R{body['base']} and live is now "
                f"{self.live}. The changes below compare with {self.live}."
            )
        if body["overlapUnavailable"]:
            self.overlap = "Couldn't check whether another draft changes the same items."
        # The other draft of a colleague's item may be the user's own.
        other = "A colleague's draft" if self.own else "Another draft"
        self._changes = [
            row | {"summary": f"{row['summary']} · {other} also changes this"}
            if row["overlap"]
            else row
            for row in body["changes"]
        ]
        self.changes = [
            {key: value for key, value in row.items() if key != "lines"} for row in self._changes
        ]
        if self._changes:
            self.select_change(self._changes[0]["key"])
        self.history, self.more = body["history"], body["more"]

    @rx.event
    async def load(self) -> AsyncIterator[Any]:
        """List the drafts when the page opens. Without a link, live stays selected."""
        from management_app.state.release_card import ReleaseCardState

        wanted, self._wanted = self._wanted, False
        self.selected = self.status = self.detail_error = self.refusal = self.discarded = ""
        self.published = self.outcome = ""
        self.asking, self._pending = False, None
        self._clear()
        (await self.get_state(ReleaseCardState))._drop_note()
        self.error, self.list_loading = "", True
        yield
        await self._read_rows()
        self.list_loading = False
        if wanted:
            async for event in self._open_mine():
                yield event
        elif (linked := self._linked()) and not self.error:
            async for event in self._open_linked(linked):
                yield event

    def _linked(self) -> str:
        """The draft that a notification links to."""
        linked = str(self.router.url.query_parameters.get("draft", ""))
        return linked if re.fullmatch("[0-9a-f]{32}", linked) else ""

    async def _open_linked(self, draft_id: str) -> AsyncIterator[Any]:
        row = next((row for row in self.rows if row["id"] == draft_id), None)
        if row is not None:
            async for event in self._open(row):
                yield event
        else:
            # Not listed any more: the answer says how the draft ended.
            await self._select(draft_id, own=False)
            await self._read()
        yield forget_parameter("/releases", "draft", draft_id)
        yield rx.set_focus(DRAFT)

    async def _select(self, draft_id: str, *, own: bool) -> None:
        from management_app.state.release_approval import ReleaseApprovalState
        from management_app.state.version_transfer import VersionTransferState

        (await self.get_state(ReleaseApprovalState))._drop()
        (await self.get_state(VersionTransferState)).importing = False
        releases = await self.get_state(ReleasesState)
        releases.selected, releases.comparing = "", False
        self.selected, self.own = draft_id, own
        self.status = self.detail_error = self.refusal = self.discarded = ""
        self.published = self.outcome = ""
        self._clear()

    @rx.event
    async def open(self, draft_id: str) -> AsyncIterator[Any]:
        async for event in self._open(next((r for r in self.rows if r["id"] == draft_id), None)):
            yield event

    async def _open(self, row: Document | None) -> AsyncIterator[Any]:
        from management_app.state.release_card import ReleaseCardState

        if row is None:
            return
        await self._select(row["id"], own=row["mine"])
        self.loading = True
        yield
        await self._read()
        self.loading = False
        if self.own:
            yield ReleaseCardState.check

    async def _open_mine(self) -> AsyncIterator[Any]:
        async for event in self._open(next((row for row in self.rows if row["mine"]), None)):
            yield event
        # The button may be gone or on the page that was left.
        yield rx.set_focus(DRAFT if self.selected else PAGE)

    @rx.event
    async def open_mine(self) -> AsyncIterator[Any]:
        """Show the user's draft from the top bar while the page is already open."""
        await self._read_rows()
        async for event in self._open_mine():
            yield event

    @rx.event
    async def refresh(self) -> AsyncIterator[Any]:
        from management_app.state.release_card import ReleaseCardState

        self.busy, self.status = True, ""
        yield
        await self._read_rows()
        await self._read()
        await self._read_revisions()
        self.busy = False
        if self.own:
            yield ReleaseCardState.check

    @rx.event
    def select_change(self, key: str) -> None:
        for change in self._changes:
            if change["key"] == key:
                self.selected_change, self.lines = key, change["lines"]

    @rx.event
    async def show_more(self) -> AsyncIterator[None]:
        draft_id = self.selected
        size = len(self.history)
        if not self.draft or size >= HISTORY_MAX:
            return
        limit = min(size + HISTORY_SIZE, HISTORY_MAX)
        self.busy, self.history_error = True, ""
        yield
        try:
            body = await self._get(f"{DRAFTS}/{draft_id}?history={limit}")
            if self.selected == draft_id:
                if body["state"] == "open":
                    self.history = body["history"]
                    self.more = body["more"] and len(self.history) < HISTORY_MAX
                else:
                    self._clear()
                    self.ended = _ended(body, own=self.own)
        except Exception:
            self.history_error = "Older history couldn't be loaded"
        self.busy = False

    @rx.event
    def show_live(self) -> Any:
        """Leave an ended draft. The list may have a new live revision."""
        return [ReleasesState.load, rx.set_focus(PAGE)]

    async def _put(self, path: str, command: Document) -> Any:
        _drafts, services = await self._host()
        session = self.router.session
        return await services.request(
            session.session_id, session.client_token, "PUT", path=path, graph=command
        )

    async def _unsaved(self) -> bool:
        studio = await self.get_state(ConfigurationEditorState)
        settings = await self.get_state(SettingsState)
        return studio.dirty or studio.busy or settings.dirty or settings.busy

    def _without(self, target: str) -> Document | None:
        """The draft as a refused discard would have left it; unknown for the whole draft."""
        change = next((row for row in self._saved["changes"] if row.get("key") == target), None)
        return after_discard(self._saved["graph"], change) if change else None

    @rx.event
    async def discard(self, target: str) -> AsyncIterator[Any]:
        """Discard one change or, with `all`, the whole draft, after the page's confirmation."""
        from management_app.state.release_card import ReleaseCardState

        if not self._view or (
            target != "all" and not any(row["key"] == target for row in self.changes)
        ):
            return
        if await self._unsaved():
            self.status = "Save or reload unsaved edits before discarding."
            return
        self.busy, self.status = True, ""
        yield
        done = False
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
            done = response.status_code == 200
            if done:
                status = "Draft discarded." if target == "all" else "Change discarded."
            elif response.status_code == 409:
                status = "The draft or live changed. Nothing was discarded. Check the changes."
            elif response.status_code == 422:
                status = "Nothing was discarded, because the draft wouldn't pass validation."
                reasons = " ".join(
                    sentences(response.json().get("errors", []), self._without(target))
                )
                if reasons:
                    status += f" {reasons}"
            elif response.status_code == 503:
                status = DRAFT_UNAVAILABLE
            else:
                status = "Discard refused. Check dependent changes."
        except Exception:
            status = "Discard unavailable. Refresh to check the draft."
        await self._read_rows()
        await self._read()
        self.status, self.busy = "" if self.ended else status, False
        # Discarding the last change ends the draft too.
        if done and (target == "all" or self.ended == ENDED["discarded"]):
            async for event in self._select_live():
                yield event
        yield DraftState.refresh
        if self.own:
            yield ReleaseCardState.check
        if not self.changes:
            # The button that opened the confirmation is gone.
            yield rx.set_focus(STATUS)

    async def _select_live(self) -> AsyncIterator[Any]:
        """After a discard. Without a fresh list, what it calls live may be an old revision."""
        if await self._read_revisions():
            await self._select("", own=False)
            releases = await self.get_state(ReleasesState)
            self.discarded = releases.revisions[0]["id"]
            yield releases.select(self.discarded)
        else:
            self._clear()
            self.detail_error, self.ended = "", ENDED["discarded"]
            self.unread = "The revision list couldn't be read"

    @rx.event
    async def select_live(self) -> AsyncIterator[Any]:
        """Read the revision list again after a discard."""
        if not self.unread or self.busy:
            return
        self.busy = True
        yield
        async for event in self._select_live():
            yield event
        self.busy = False
        yield rx.set_focus(STATUS)

    @rx.event
    async def ask_load(self, revision_id: str) -> AsyncIterator[Any]:
        """Load an earlier revision into the user's draft, or ask first if there is a draft."""
        releases = await self.get_state(ReleasesState)
        revision = releases.revision
        if (
            self.busy
            or releases.selected != revision_id
            or revision.get("id") != revision_id
            or revision["live"]
        ):
            return
        label = f"R{revision['number']}"
        self.refused, self.refusal = revision_id, ""
        if await self._unsaved():
            self.refusal = "Save or reload unsaved edits before loading a revision."
            return
        self.busy = True
        yield
        try:
            view = await self._get("/draft/v1")
        except Exception:
            self.refusal, self.busy = "Draft unavailable. Nothing was loaded. Try again.", False
            return
        command = {key: view[key] for key in ("version", "operation", "liveEtag")}
        command |= {"action": "load", "revision": revision_id, "replace": bool(view["changes"])}
        if view["changes"]:
            self._pending, self.asking, self.busy = (command, label), True, False
            return
        async for event in self._load(command, label):
            yield event

    @rx.event
    def cancel_load(self, _open: bool) -> None:
        self.asking, self._pending = False, None

    @rx.event
    async def confirm_load(self) -> AsyncIterator[Any]:
        pending, self._pending, self.asking = self._pending, None, False
        if pending is None:
            return
        self.busy = True
        yield
        async for event in self._load(*pending):
            yield event

    async def _load(self, command: Document, label: str) -> AsyncIterator[Any]:
        """Replace the user's draft with an earlier revision or an imported file."""
        from management_app.state.release_card import ReleaseCardState
        from management_app.state.version_transfer import RESULT, VersionTransferState

        imported = "file" in command
        refusal = ""
        try:
            path = "/draft/v1/import" if imported else "/draft/v1"
            response = await self._put(path, command)
            if response.status_code == 409:
                refusal = "Your draft or live changed. Nothing was loaded. Try again."
            elif response.status_code == 503:
                refusal = DRAFT_UNAVAILABLE
            elif response.status_code == 422:
                refusal = _refusal(response.json().get("errors", []))
            else:
                response.raise_for_status()
        except Exception:
            refusal = "Outcome unknown. Reload the page to check your draft."
        await self._read_rows()
        mine = next((row["id"] for row in self.rows if row["mine"]), "")
        if not refusal and not mine:
            refusal = "Loaded, but your draft can't be shown now. Reload the page."
        if refusal:
            self.refusal, self.busy = refusal, False
            if imported:
                await (await self.get_state(VersionTransferState))._drop("refused", refusal)
                yield rx.set_focus(RESULT)
            yield DraftState.refresh
            return
        await self._select(mine, own=True)
        await self._read()
        if imported:
            # The note of the file is suggested, also if the draft had another note before.
            (await self.get_state(ReleaseCardState))._drop_note()
        self.status, self.busy = f"{label} loaded into your draft. Live is unchanged.", False
        yield DraftState.refresh
        yield ReleaseCardState.check
        # The button that started this is gone.
        yield rx.set_focus(STATUS)
