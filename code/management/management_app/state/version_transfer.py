"""Move a published version between environments as a file, on Releases."""

from collections.abc import AsyncIterator
from typing import Any, Final
from urllib.parse import urlencode

import httpx
import reflex as rx

from management_app.state.draft_review import DraftReviewState
from management_app.state.releases import ReleasesState

NOT_INCLUDED: Final = (
    "Export gives one file without callers, datasets, judges, recordings and the settings of Azure."
)
# By status; 0 is every other failure.
EXPORT_ERRORS: Final = {
    401: "Your access has ended, so there is no file. Sign in again.",
    403: "Your access has ended, so there is no file. Sign in again.",
    413: "This version is too large for a file.",
    422: "This version can't be exported, because it may contain a secret.",
    0: "Export isn't available at the moment. There is no file. Try again.",
}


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
            path = "/draft/v1/export?" + urlencode({"revision": identifier})
            found = await review._get(path)
            yield rx.download(
                data=found["file"], filename=found["name"], mime_type="application/json"
            )
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            self.export_problem = EXPORT_ERRORS.get(status, EXPORT_ERRORS[0])
        except Exception:
            self.export_problem = EXPORT_ERRORS[0]
        self.exporting = False
