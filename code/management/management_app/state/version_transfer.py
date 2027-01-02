"""Move a published version between environments as a file, on Releases."""

import base64
from collections.abc import AsyncIterator
from contextlib import suppress
from typing import Any, Final
from urllib.parse import urlencode

import httpx
import reflex as rx

from management_app.services.issue_wording import sentences
from management_app.services.version_file import FILE_LIMIT
from management_app.state.draft_review import DraftReviewState
from management_app.state.editor_draft import Document
from management_app.state.release_card import counted
from management_app.state.releases import ReleasesState

NOT_INCLUDED: Final = (
    "Export gives one file without callers, datasets, judges, recordings and the settings of Azure."
)
# By status; 0 is every other failure.
EXPORT_ERRORS: Final = {
    **dict.fromkeys((401, 403), "Your access has ended, so there is no file. Sign in again."),
    413: "This version is too large for a file.",
    422: "This version can't be exported, because it may contain a secret.",
    0: "Export isn't available at the moment. There is no file. Try again.",
}
IMPORT: Final = "import-version"
FILE: Final = "import-version-file"
RESULT: Final = "import-version-result"
DAMAGED: Final = "This file is damaged or isn't an exported version."
TOO_LARGE: Final = "This file is too large."
NEWER: Final = "This file comes from a newer console. Update this environment first."
UNCHECKED: Final = "This file can't be checked at the moment. Try again in a minute."
CHANGED: Final = "This file was changed after the export. Check the changes before you go on."
NOTHING: Final = "Nothing would change. The content is the same as live."
UNSAVED: Final = "Save or reload unsaved edits before using this version."


def _refusal(response: httpx.Response) -> str:
    """Why the server refused to check the file, in one sentence."""
    if response.status_code != 422:
        return TOO_LARGE if response.status_code == 413 else UNCHECKED
    issues = response.json()["errors"]
    known = {"file_damaged": DAMAGED, "file_newer": NEWER}
    return known.get(issues[0]["code"]) or sentences(issues)[0]


class VersionTransferState(rx.State):
    exporting: bool = False
    export_problem: str = ""
    # The version that the problem is about.
    export_of: str = ""

    @rx.event
    async def export(self) -> AsyncIterator[Any]:
        identifier = (await self.get_state(ReleasesState)).selected
        if self.exporting or not identifier:
            return
        self.exporting, self.export_problem, self.export_of = True, "", identifier
        yield
        try:
            review = await self.get_state(DraftReviewState)
            found = await review._get("/draft/v1/export?" + urlencode({"revision": identifier}))
            yield rx.download(
                data=found["file"], filename=found["name"], mime_type="application/json"
            )
        except httpx.HTTPStatusError as error:
            self.export_problem = EXPORT_ERRORS.get(error.response.status_code, EXPORT_ERRORS[0])
        except Exception:
            self.export_problem = EXPORT_ERRORS[0]
        self.exporting = False

    # The import is open. Its phase is "checking", "result", "refused" or, without a file, "".
    importing: bool = False
    phase: str = ""
    sentence: str = ""
    by_hand: bool = False
    # What is missing in this environment, and which values of it stay.
    here: list[str] = []
    _data: bytes = b""
    _next: tuple[int, int] | None = None
    # The command that makes the checked file the draft, if it changes something, and its version.
    _checked: tuple[Document, str] | None = None

    async def _drop(self, phase: str = "", sentence: str = "") -> None:
        """Forget the file and its result."""
        self.phase, self.sentence, self.by_hand, self.here = phase, sentence, False, []
        self._data, self._next, self._checked = b"", None, None
        releases = await self.get_state(ReleasesState)
        if self.importing and not releases.selected and not releases.comparing:
            releases.note = ""
            releases._show([], "")

    @rx.event
    async def open_import(self) -> None:
        releases = await self.get_state(ReleasesState)
        self.importing, releases.selected, releases.comparing = True, "", False
        await self._drop()

    @rx.event
    async def leave_import(self) -> None:
        """The card is gone. Closing a comparison then shows the newest version or the draft."""
        await self._drop()
        self.importing = False
        releases = await self.get_state(ReleasesState)
        if releases.comparing and not (await self.get_state(DraftReviewState)).selected:
            releases.revision = releases.revisions[0]
            releases.selected = releases.revision["id"]

    @rx.event
    async def cancel_import(self) -> Any:
        await self.leave_import()
        newest = (await self.get_state(ReleasesState)).revisions[0]["id"]
        return [ReleasesState.select(newest), rx.set_focus(IMPORT)]

    @rx.event
    async def refuse_file(self, too_large: bool) -> Any:
        """The browser can't send the chosen file."""
        await self._drop("refused", TOO_LARGE if too_large else DAMAGED)
        return rx.set_focus(RESULT)

    @rx.event
    async def receive_file(
        self, file: int, position: int, last: bool, piece: str
    ) -> AsyncIterator[Any]:
        """Take the next piece of a file; the first one replaces an earlier file."""
        if not self.importing or (position and (file, position) != self._next):
            return
        if not position:
            await self._drop("checking", "Checking the file\u2026")
        try:
            review = await self.get_state(DraftReviewState)
            drafts, services = await review._host()
            drafts._current(services)
            self._data += base64.b64decode(piece, validate=True)
            self._next = (file, position + 1)
            refusal = TOO_LARGE
            if len(self._data) <= FILE_LIMIT:
                if not last:
                    return
                yield
                refusal = await self._check(review, self._data.decode())
        except ValueError:
            refusal = DAMAGED
        except Exception:
            refusal = UNCHECKED
        if refusal:
            await self._drop("refused", refusal)
        yield rx.set_focus(RESULT)

    async def _check(self, review: DraftReviewState, text: str) -> str:
        """Show what the file would change, or return why it's refused."""
        with suppress(Exception):
            # The server knows the voices of this environment only after its status was read.
            await review._get("/v1/status")
        response = await review._put("/draft/v1/import", {"file": text})
        drafts, services = await review._host()
        drafts._current(services)
        if response.status_code != 200:
            return _refusal(response)
        body = response.json()
        if body["blockers"]:
            return str(body["blockers"][0])
        await self._drop("result", NOTHING)
        self.by_hand, self.here = body["changedByHand"], body["missing"] + body["environmentValues"]
        if changes := body["changes"]:
            label = f"{body['environment']}, R{body['revisionNumber']}"
            self.sentence = f"From {label}. {counted(len(changes), 'change')} compared with live."
            command = {key: body[key] for key in ("result", "version", "operation", "liveEtag")}
            self._checked = command | {"file": text, "replace": body["draft"]}, label
        releases = await self.get_state(ReleasesState)
        releases.note = body["note"]
        releases._show(changes, "live" if changes else "")
        return ""

    @rx.event
    async def use(self) -> Any:
        """Make the checked file the user's draft, or ask first if there is a draft."""
        review = await self.get_state(DraftReviewState)
        if not self._checked or review.busy:
            return None
        if await review._unsaved():
            self.sentence = UNSAVED
            return rx.set_focus(RESULT)
        review._pending, review.refused = self._checked, ""
        review.asking = self._checked[0]["replace"]
        return None if review.asking else DraftReviewState.confirm_load
